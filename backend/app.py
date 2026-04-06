import os
import time

import pymssql
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# Azure SQL connection settings (pass via environment variables)
DB_SERVER = os.environ.get("DB_SERVER", "your-server.database.windows.net")
DB_NAME = os.environ.get("DB_NAME", "appdb")
DB_USER = os.environ.get("DB_USER", "appuser")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "apppass")


def get_connection():
    return pymssql.connect(
        server=DB_SERVER,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        tds_version="7.3",
    )


def wait_for_db(retries=15, delay=3):
    """Wait until the Azure SQL database is reachable."""
    for attempt in range(1, retries + 1):
        try:
            conn = get_connection()
            conn.close()
            print("Database is ready.")
            return
        except pymssql.Error as e:
            print(f"Waiting for database... attempt {attempt}/{retries} ({e})")
            time.sleep(delay)
    raise RuntimeError("Could not connect to Azure SQL database after multiple retries.")


def init_db():
    """Create the entries table if it doesn't exist."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        IF NOT EXISTS (
            SELECT * FROM INFORMATION_SCHEMA.TABLES
            WHERE TABLE_NAME = 'entries'
        )
        CREATE TABLE entries (
            id INT IDENTITY(1,1) PRIMARY KEY,
            title NVARCHAR(200) NOT NULL,
            content NVARCHAR(MAX) NOT NULL,
            created_at DATETIME2 DEFAULT GETDATE()
        )
        """
    )
    conn.commit()
    cursor.close()
    conn.close()


# ── API routes ───────────────────────────────────────────────


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})


@app.route("/api/entries", methods=["GET"])
def get_entries():
    """Return the 5 most recent entries."""
    conn = get_connection()
    cursor = conn.cursor(as_dict=True)
    cursor.execute(
        "SELECT TOP 5 id, title, content, created_at FROM entries ORDER BY created_at DESC"
    )
    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    # Convert datetime to string for JSON serialization
    for row in rows:
        row["created_at"] = row["created_at"].strftime("%Y-%m-%d %H:%M:%S")

    return jsonify(rows)


@app.route("/api/entries", methods=["POST"])
def add_entry():
    """Add a new entry."""
    data = request.get_json()
    title = (data or {}).get("title", "").strip()
    content = (data or {}).get("content", "").strip()

    if not title or not content:
        return jsonify({"error": "Title and content are required."}), 400

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO entries (title, content) VALUES (%s, %s)", (title, content)
    )
    conn.commit()
    cursor.execute("SELECT SCOPE_IDENTITY()")
    entry_id = cursor.fetchone()[0]
    cursor.close()
    conn.close()

    return jsonify({"id": int(entry_id), "message": "Entry created."}), 201


# ── Startup ──────────────────────────────────────────────────

if __name__ == "__main__":
    wait_for_db()
    init_db()
    app.run(host="0.0.0.0", port=5000)
