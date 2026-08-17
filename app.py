from flask import Flask, render_template, jsonify, request
import sqlite3
from datetime import datetime
import os

app = Flask(__name__)

# Use the database whose schema matches all templates:
# products: quantity, reorder_level, price
# orders: customer, product, quantity, total, status, created_at
DATABASE = os.path.join(app.root_path, "database.db")


# ============================================================
# DATABASE
# ============================================================

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def fetch_products(cursor):
    cursor.execute("""
        SELECT
            id,
            name,
            category,
            sku,
            quantity,
            reorder_level,
            price,
            location,
            created_at
        FROM products
        ORDER BY id DESC
    """)
    return [dict(row) for row in cursor.fetchall()]


def fetch_orders(cursor):
    cursor.execute("""
        SELECT
            id,
            customer,
            product,
            quantity,
            total,
            status,
            created_at
        FROM orders
        ORDER BY id DESC
    """)
    return [dict(row) for row in cursor.fetchall()]


# ============================================================
# DASHBOARD
# ============================================================

@app.route("/")
def dashboard():
    try:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) AS total FROM products")
        total_products = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM products
            WHERE quantity <= COALESCE(reorder_level, 20)
        """)
        low_stock = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM products
            WHERE quantity <= 5
        """)
        critical_stock = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM orders")
        total_orders = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM orders
            WHERE status = 'Pending'
        """)
        pending_orders = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM orders
            WHERE status = 'Processing'
        """)
        processing_orders = cursor.fetchone()["total"]

        today = datetime.now().strftime("%Y-%m-%d")
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM orders
            WHERE status = 'Completed'
              AND DATE(created_at) = ?
        """, (today,))
        today_shipments = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COALESCE(SUM(quantity), 0) AS total_stock
            FROM products
        """)
        total_stock = cursor.fetchone()["total_stock"]

        capacity_reference = 2000
        warehouse_capacity = min(
            100,
            round((total_stock / capacity_reference) * 100)
        )

        cursor.execute("""
            SELECT name, quantity, reorder_level
            FROM products
            WHERE quantity <= COALESCE(reorder_level, 20)
            ORDER BY quantity ASC
            LIMIT 3
        """)
        alerts = [dict(row) for row in cursor.fetchall()]

        conn.close()

        stats = {
            "total_products": total_products,
            "low_stock": low_stock,
            "critical_stock": critical_stock,
            "total_orders": total_orders,
            "pending_orders": pending_orders,
            "processing_orders": processing_orders,
            "warehouse_capacity": warehouse_capacity,
            "today_shipments": today_shipments,
            "total_stock": total_stock,
            "alerts": alerts,
            "rack_count": 10,
            "zone_count": 4
        }

    except Exception as e:
        print("Dashboard database error:", e)
        stats = {
            "total_products": 0,
            "low_stock": 0,
            "critical_stock": 0,
            "total_orders": 0,
            "pending_orders": 0,
            "processing_orders": 0,
            "warehouse_capacity": 0,
            "today_shipments": 0,
            "total_stock": 0,
            "alerts": [],
            "rack_count": 10,
            "zone_count": 4
        }

    return render_template("index.html", stats=stats)


# ============================================================
# PAGES
# ============================================================

@app.route("/inventory")
def inventory():
    return render_template("inventory.html")


@app.route("/orders")
def orders():
    return render_template("orders.html")


@app.route("/ai")
def ai():
    return render_template("ai.html")


@app.route("/analytics")
def analytics():
    return render_template("analytics.html")


@app.route("/warehouse3d")
def warehouse3d():
    try:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM products
            WHERE quantity <= COALESCE(reorder_level, 20)
        """)
        low_stock = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT COALESCE(SUM(quantity), 0) AS total_stock
            FROM products
        """)
        total_stock = cursor.fetchone()["total_stock"]

        conn.close()

        capacity = min(100, round((total_stock / 2000) * 100))

    except Exception:
        low_stock = 0
        total_stock = 0
        capacity = 0

    return render_template(
        "warehouse3d.html",
        low_stock=low_stock,
        total_stock=total_stock,
        warehouse_capacity=capacity,
        rack_count=10,
        zone_count=4
    )


# ============================================================
# API — PRODUCTS
# ============================================================

@app.route("/api/products", methods=["GET"])
def api_products():
    try:
        conn = get_db()
        products = fetch_products(conn.cursor())
        conn.close()
        return jsonify(products)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/products", methods=["POST"])
def create_product():
    try:
        data = request.get_json(silent=True) or {}

        name = str(data.get("name", "")).strip()
        category = str(data.get("category", "")).strip()
        sku = str(data.get("sku", "")).strip()
        quantity = int(data.get("quantity", 0))
        reorder_level = int(data.get("reorder_level", 20))
        price = float(data.get("price", 0))
        location = str(data.get("location", "")).strip()

        if not name or not category or not sku or not location:
            return jsonify({"message": "All product fields are required"}), 400

        if quantity < 0 or reorder_level < 0 or price < 0:
            return jsonify({"message": "Quantity, reorder level and price cannot be negative"}), 400

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id FROM products WHERE sku = ?", (sku,))
        if cursor.fetchone():
            conn.close()
            return jsonify({"message": "SKU already exists"}), 400

        cursor.execute("""
            INSERT INTO products
            (name, category, sku, quantity, reorder_level, price, location, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            name,
            category,
            sku,
            quantity,
            reorder_level,
            price,
            location,
            datetime.now().isoformat()
        ))

        conn.commit()
        conn.close()

        return jsonify({
            "success": True,
            "message": "Product created successfully"
        }), 201

    except ValueError:
        return jsonify({"message": "Quantity, reorder level and price must be valid numbers"}), 400
    except Exception as e:
        return jsonify({"message": str(e)}), 500


@app.route("/api/products/<int:product_id>", methods=["PUT"])
def update_product(product_id):
    try:
        data = request.get_json(silent=True) or {}

        name = str(data.get("name", "")).strip()
        category = str(data.get("category", "")).strip()
        sku = str(data.get("sku", "")).strip()
        quantity = int(data.get("quantity", 0))
        reorder_level = int(data.get("reorder_level", 20))
        price = float(data.get("price", 0))
        location = str(data.get("location", "")).strip()

        if not name or not category or not sku or not location:
            return jsonify({"message": "All product fields are required"}), 400

        if quantity < 0 or reorder_level < 0 or price < 0:
            return jsonify({"message": "Quantity, reorder level and price cannot be negative"}), 400

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id
            FROM products
            WHERE sku = ? AND id != ?
        """, (sku, product_id))

        if cursor.fetchone():
            conn.close()
            return jsonify({"message": "SKU already exists"}), 400

        cursor.execute("""
            UPDATE products
            SET name = ?,
                category = ?,
                sku = ?,
                quantity = ?,
                reorder_level = ?,
                price = ?,
                location = ?
            WHERE id = ?
        """, (
            name,
            category,
            sku,
            quantity,
            reorder_level,
            price,
            location,
            product_id
        ))

        if cursor.rowcount == 0:
            conn.close()
            return jsonify({"message": "Product not found"}), 404

        conn.commit()
        conn.close()

        return jsonify({
            "success": True,
            "message": "Product updated successfully"
        })

    except ValueError:
        return jsonify({"message": "Quantity, reorder level and price must be valid numbers"}), 400
    except Exception as e:
        return jsonify({"message": str(e)}), 500


@app.route("/api/products/<int:product_id>", methods=["DELETE"])
def delete_product(product_id):
    try:
        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("SELECT id, name FROM products WHERE id = ?", (product_id,))
        product = cursor.fetchone()

        if not product:
            conn.close()
            return jsonify({"message": "Product not found"}), 404

        cursor.execute("DELETE FROM products WHERE id = ?", (product_id,))
        conn.commit()
        conn.close()

        return jsonify({
            "success": True,
            "message": "Product deleted successfully"
        })

    except Exception as e:
        return jsonify({"message": str(e)}), 500


# ============================================================
# API — ORDERS
# ============================================================

@app.route("/api/orders", methods=["GET"])
def api_orders():
    try:
        conn = get_db()
        orders = fetch_orders(conn.cursor())
        conn.close()
        return jsonify(orders)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/orders", methods=["POST"])
def create_order():
    try:
        data = request.get_json(silent=True) or {}

        customer = str(data.get("customer", "")).strip()
        product_name = str(data.get("product", "")).strip()
        quantity = int(data.get("quantity", 0))

        if not customer or not product_name or quantity <= 0:
            return jsonify({"message": "Invalid order details"}), 400

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name, quantity, price
            FROM products
            WHERE name = ?
        """, (product_name,))
        product = cursor.fetchone()

        if not product:
            conn.close()
            return jsonify({"message": "Product not found"}), 404

        current_stock = int(product["quantity"])

        if quantity > current_stock:
            conn.close()
            return jsonify({
                "message": f"Only {current_stock} units available"
            }), 400

        total = float(product["price"]) * quantity
        created_at = datetime.now().isoformat()

        cursor.execute("""
            INSERT INTO orders
            (customer, product, quantity, total, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            customer,
            product_name,
            quantity,
            total,
            "Pending",
            created_at
        ))

        cursor.execute("""
            UPDATE products
            SET quantity = quantity - ?
            WHERE id = ?
        """, (quantity, product["id"]))

        conn.commit()
        conn.close()

        return jsonify({
            "success": True,
            "message": "Order created successfully"
        }), 201

    except ValueError:
        return jsonify({"message": "Quantity must be a valid number"}), 400
    except Exception as e:
        return jsonify({"message": str(e)}), 500


# ============================================================
# API — UPDATE ORDER STATUS
# ============================================================

@app.route("/api/orders/<int:order_id>", methods=["PUT"])
def update_order(order_id):
    try:
        data = request.get_json(silent=True) or {}
        new_status = data.get("status")

        allowed_statuses = [
            "Pending",
            "Processing",
            "Completed",
            "Cancelled"
        ]

        if new_status not in allowed_statuses:
            return jsonify({"message": "Invalid status"}), 400

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, product, quantity, status
            FROM orders
            WHERE id = ?
        """, (order_id,))
        order = cursor.fetchone()

        if not order:
            conn.close()
            return jsonify({"message": "Order not found"}), 404

        old_status = order["status"]

        # If an active order is cancelled, return its units to stock.
        if old_status != "Cancelled" and new_status == "Cancelled":
            cursor.execute("""
                UPDATE products
                SET quantity = quantity + ?
                WHERE name = ?
            """, (order["quantity"], order["product"]))

        # If a cancelled order is reopened, reserve its units again.
        elif old_status == "Cancelled" and new_status != "Cancelled":
            cursor.execute("""
                SELECT quantity
                FROM products
                WHERE name = ?
            """, (order["product"],))
            product = cursor.fetchone()

            if not product:
                conn.close()
                return jsonify({"message": "Product no longer exists"}), 400

            if int(product["quantity"]) < int(order["quantity"]):
                conn.close()
                return jsonify({
                    "message": "Not enough stock to reopen this order"
                }), 400

            cursor.execute("""
                UPDATE products
                SET quantity = quantity - ?
                WHERE name = ?
            """, (order["quantity"], order["product"]))

        cursor.execute("""
            UPDATE orders
            SET status = ?
            WHERE id = ?
        """, (new_status, order_id))

        conn.commit()
        conn.close()

        return jsonify({
            "success": True,
            "message": "Order status updated successfully"
        })

    except Exception as e:
        return jsonify({"message": str(e)}), 500


# ============================================================
# AI — WAREHOUSE INTELLIGENCE
# ============================================================

@app.route("/api/ai/insights")
def ai_insights():
    try:
        conn = get_db()
        cursor = conn.cursor()

        products = fetch_products(cursor)
        orders = fetch_orders(cursor)

        conn.close()

        total_products = len(products)

        low_stock_products = []
        critical_products = []
        healthy_products = []

        for product in products:
            stock = int(product.get("quantity") or 0)
            reorder_level = int(product.get("reorder_level") or 20)

            if stock <= 5:
                critical_products.append(product)
            elif stock <= reorder_level:
                low_stock_products.append(product)
            else:
                healthy_products.append(product)

        pending_orders = [
            order for order in orders
            if order.get("status") == "Pending"
        ]

        processing_orders = [
            order for order in orders
            if order.get("status") == "Processing"
        ]

        completed_orders = [
            order for order in orders
            if order.get("status") == "Completed"
        ]

        inventory_value = sum(
            float(product.get("price") or 0)
            * int(product.get("quantity") or 0)
            for product in products
        )

        risk_score = 0

        if total_products:
            risk_score += (
                len(critical_products) / total_products
            ) * 60

            risk_score += (
                len(low_stock_products) / total_products
            ) * 30

        if len(pending_orders) > 20:
            risk_score += 10

        risk_score = min(100, round(risk_score))
        health_score = 100 - risk_score

        if health_score >= 80:
            health = "Excellent"
        elif health_score >= 60:
            health = "Good"
        elif health_score >= 40:
            health = "Moderate"
        else:
            health = "Critical"

        recommendations = []

        for product in critical_products[:5]:
            recommendations.append({
                "type": "critical",
                "title": f"Critical stock: {product['name']}",
                "message": (
                    f"Only {product['quantity']} units remain. "
                    "Immediate replenishment recommended."
                ),
                "product": product["name"],
                "priority": "High"
            })

        for product in low_stock_products[:5]:
            recommendations.append({
                "type": "warning",
                "title": f"Restock recommended: {product['name']}",
                "message": (
                    f"Current stock is {product['quantity']} units. "
                    "Consider placing a replenishment order."
                ),
                "product": product["name"],
                "priority": "Medium"
            })

        if len(pending_orders) > 20:
            recommendations.append({
                "type": "warning",
                "title": "High pending order volume",
                "message": (
                    f"There are currently {len(pending_orders)} "
                    "pending orders requiring attention."
                ),
                "product": "",
                "priority": "Medium"
            })

        if not recommendations:
            recommendations.append({
                "type": "success",
                "title": "Inventory looks healthy",
                "message": "No major inventory risks were detected.",
                "product": "",
                "priority": "Low"
            })

        # Use recorded orders as the demand signal. This keeps the
        # forecast consistent with the same orders shown elsewhere.
        forecasts = []

        for product in products:
            product_name = product.get("name", "Unknown")
            stock = int(product.get("quantity") or 0)

            product_orders = [
                order for order in orders
                if order.get("product") == product_name
                and order.get("status") != "Cancelled"
            ]

            total_sold = sum(
                int(order.get("quantity") or 0)
                for order in product_orders
            )

            # Keep the original simple model, but make the result
            # deterministic and safe when there is no sales history.
            if total_sold > 0:
                estimated_daily = max(
                    1,
                    round(total_sold / max(7, len(product_orders)))
                )
            else:
                estimated_daily = 1

            days_remaining = round(
                stock / estimated_daily,
                1
            )

            if days_remaining <= 3:
                risk = "Critical"
            elif days_remaining <= 7:
                risk = "High"
            elif days_remaining <= 14:
                risk = "Medium"
            else:
                risk = "Low"

            recommended_reorder = max(
                0,
                (estimated_daily * 14) - stock
            )

            forecasts.append({
                "product": product_name,
                "stock": stock,
                "daily_demand": estimated_daily,
                "days_remaining": days_remaining,
                "risk": risk,
                "recommended_reorder": recommended_reorder
            })

        forecasts.sort(key=lambda item: item["days_remaining"])

        return jsonify({
            "success": True,
            "summary": {
                "health_score": health_score,
                "health": health,
                "risk_score": risk_score,
                "total_products": total_products,
                "low_stock": len(low_stock_products),
                "critical_stock": len(critical_products),
                "pending_orders": len(pending_orders),
                "processing_orders": len(processing_orders),
                "completed_orders": len(completed_orders),
                "inventory_value": round(inventory_value, 2)
            },
            "recommendations": recommendations,
            "forecasts": forecasts[:10]
        })

    except Exception as e:
        print("AI insights error:", e)
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500


# ============================================================
# RUN APPLICATION
# ============================================================

if __name__ == "__main__":
    app.run(
        debug=True,
        host="0.0.0.0",
        port=5000
    )
