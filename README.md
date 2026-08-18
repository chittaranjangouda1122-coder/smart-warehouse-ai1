# Smart Warehouse AI

A Flask-based smart warehouse management dashboard with inventory tracking, order management, analytics, AI-style inventory insights, and a 3D warehouse view.

## Features

- Warehouse dashboard
- Inventory management
- Order management
- Analytics
- AI inventory insights and demand forecasting
- 3D warehouse visualization
- SQLite database
- Flask backend

## Run locally

```bash
python -m venv venv
```

Windows:

```bash
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Start the application:

```bash
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

## Deploy on Render

This repository includes `render.yaml`. Render can build the project with:

```bash
pip install -r requirements.txt
```

and start it with:

```bash
gunicorn app:app
```

## Project structure

```text
smart-warehouse-ai1/
├── app.py
├── database.db
├── requirements.txt
├── render.yaml
├── README.md
├── .gitignore
└── templates/
    ├── index.html
    ├── inventory.html
    ├── orders.html
    ├── ai.html
    ├── analytics.html
    └── warehouse3d.html
```
