
from flask import Flask, render_template, request, redirect, flash, session
from dotenv import load_dotenv
from werkzeug.security import check_password_hash
from datetime import datetime
import sqlite3
import os
import re

# Load environment variables
load_dotenv()

app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
ADMIN_PASSWORD_HASH = os.getenv("ADMIN_PASSWORD_HASH")

# Production security settings
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "False").lower() == "true"
)

if not app.secret_key or not ADMIN_USERNAME or not ADMIN_PASSWORD_HASH:
    raise ValueError("Missing admin configuration in .env file.")


# Database connection
def get_db_connection():
    conn = sqlite3.connect("portfolio.db")
    conn.row_factory = sqlite3.Row
    return conn


# Create and update database
def create_table():
    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            subject TEXT,
            message TEXT NOT NULL,
            created_at TEXT
        )
    """)

    columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(messages)").fetchall()
    ]

    if "subject" not in columns:
        conn.execute("ALTER TABLE messages ADD COLUMN subject TEXT")

    if "created_at" not in columns:
        conn.execute("ALTER TABLE messages ADD COLUMN created_at TEXT")

    # Give older messages a timestamp if they don't have one
    conn.execute("""
        UPDATE messages
        SET created_at = ?
        WHERE created_at IS NULL
    """, (datetime.now().astimezone().isoformat(timespec="seconds"),))

    conn.commit()
    conn.close()


# Homepage
@app.route("/")
def home():
    return render_template("index.html")


# Contact form
@app.route("/contact", methods=["POST"])
def contact():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()
    subject = request.form.get("subject", "").strip()
    message = request.form.get("message", "").strip()

    if not name or not email or not message:
        flash("Please fill in all required fields.", "error")
        return redirect("/#contact")

    if len(name) > 100 or len(email) > 254:
        flash("Name or email is too long.", "error")
        return redirect("/#contact")

    if len(subject) > 150 or len(message) > 5000:
        flash("Subject or message is too long.", "error")
        return redirect("/#contact")

    email_pattern = r"^[\w.+-]+@[\w-]+\.[\w.-]+$"

    if not re.match(email_pattern, email):
        flash("Please enter a valid email address.", "error")
        return redirect("/#contact")

    conn = get_db_connection()

    try:
        conn.execute("""
            INSERT INTO messages
            (name, email, subject, message, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            name,
            email,
            subject,
            message,
            datetime.now().astimezone().isoformat(timespec="seconds")
        ))

        conn.commit()
        flash("Your message has been sent successfully!", "success")

    except sqlite3.Error:
        flash("Unable to send your message. Please try again.", "error")

    finally:
        conn.close()

    return redirect("/#contact")


# Admin login
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        if (
            username == ADMIN_USERNAME
            and check_password_hash(ADMIN_PASSWORD_HASH, password)
        ):
            session.clear()
            session["admin_logged_in"] = True
            flash("Login successful!", "success")
            return redirect("/admin")

        flash("Invalid username or password!", "error")

    return render_template("login.html")


# Admin dashboard with search
@app.route("/admin")
def admin():
    if not session.get("admin_logged_in"):
        flash("Please login to access the dashboard.", "error")
        return redirect("/login")

    search = request.args.get("search", "").strip()

    conn = get_db_connection()

    total_messages = conn.execute(
        "SELECT COUNT(*) FROM messages"
    ).fetchone()[0]

    if search:
        messages = conn.execute("""
            SELECT * FROM messages
            WHERE name LIKE ?
               OR email LIKE ?
               OR subject LIKE ?
            ORDER BY id DESC
        """, (
            f"%{search}%",
            f"%{search}%",
            f"%{search}%"
        )).fetchall()
    else:
        messages = conn.execute(
            "SELECT * FROM messages ORDER BY id DESC"
        ).fetchall()

    conn.close()

    return render_template(
        "admin.html",
        messages=messages,
        total_messages=total_messages,
        search=search
    )


# Delete message
@app.route("/delete/<int:message_id>", methods=["POST"])
def delete_message(message_id):
    if not session.get("admin_logged_in"):
        flash("Please login to access the dashboard.", "error")
        return redirect("/login")

    conn = get_db_connection()

    cursor = conn.execute(
        "DELETE FROM messages WHERE id = ?",
        (message_id,)
    )

    conn.commit()
    conn.close()

    if cursor.rowcount:
        flash("Message deleted successfully!", "success")
    else:
        flash("Message was not found.", "error")

    return redirect("/admin")


# Admin logout
@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have logged out successfully!", "success")
    return redirect("/login")


# Run application
if __name__ == "__main__":
    create_table()

    app.run(
        host="127.0.0.1",
        port=int(os.getenv("PORT", 5000)),
        debug=os.getenv("FLASK_DEBUG", "False").lower() == "true"
    )
