
from flask import Flask, render_template, request, jsonify, session
import sqlite3
import os

app = Flask(__name__)
app.secret_key = "equal_paths_demo_change_this"
DB = os.path.join(os.path.dirname(__file__), "equal_paths.db")
ADMIN_PASSWORD = "admin123"


def connect():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    db = connect()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS sports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL
    );

    CREATE TABLE IF NOT EXISTS registrations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_name TEXT NOT NULL,
        institution TEXT NOT NULL,
        class_year TEXT DEFAULT '',
        email TEXT DEFAULT '',
        phone TEXT DEFAULT '',
        sport_id INTEGER,
        experience TEXT DEFAULT '',
        motivation TEXT DEFAULT '',
        gender TEXT DEFAULT 'Prefer not to say',
        score INTEGER DEFAULT 0,
        status TEXT DEFAULT 'Pending'
    );

    CREATE TABLE IF NOT EXISTS opportunities (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        sport_id INTEGER,
        venue TEXT,
        event_date TEXT,
        description TEXT
    );

    CREATE TABLE IF NOT EXISTS allocations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER,
        opportunity_id INTEGER,
        UNIQUE(student_id, opportunity_id)
    );
    """)

    # Add missing columns to existing databases without deleting data.
    columns = {
        r["name"] for r in
        db.execute("PRAGMA table_info(registrations)").fetchall()
    }

    additions = {
        "class_year": "TEXT DEFAULT ''",
        "email": "TEXT DEFAULT ''",
        "phone": "TEXT DEFAULT ''",
        "experience": "TEXT DEFAULT ''",
        "motivation": "TEXT DEFAULT ''",
        "gender": "TEXT DEFAULT 'Prefer not to say'",
        "score": "INTEGER DEFAULT 0",
        "status": "TEXT DEFAULT 'Pending'"
    }

    for name, definition in additions.items():
        if name not in columns:
            db.execute(
                f"ALTER TABLE registrations ADD COLUMN {name} {definition}"
            )

    sports = [
        "Cricket", "Football", "Basketball", "Badminton",
        "Volleyball", "Tennis", "Athletics", "Swimming",
        "Chess", "Kabaddi"
    ]

    for sport in sports:
        db.execute(
            "INSERT OR IGNORE INTO sports(name) VALUES(?)", (sport,)
        )

    db.commit()
    db.close()


def admin_only():
    return session.get("admin") is True


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/admin")
def admin_page():
    return render_template("admin.html")


@app.route("/api/sports")
def sports_list():
    db = connect()
    rows = db.execute("SELECT * FROM sports ORDER BY name").fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    name = data.get("student_name", "").strip()
    institution = data.get("institution", "").strip()
    email = data.get("email", "").strip().lower()
    sport_id = data.get("sport_id", "")
    gender = data.get("gender", "Prefer not to say")

    if not name or not institution or not email or not sport_id:
        return jsonify({
            "error": "Please complete all required fields."
        }), 400

    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({"error": "Please enter a valid email address."}), 400

    allowed_genders = [
        "Girl", "Boy", "Prefer not to say"
    ]

    if gender not in allowed_genders:
        return jsonify({"error": "Please select a valid gender option."}), 400

    db = connect()

    sport = db.execute(
        "SELECT id FROM sports WHERE id=?", (sport_id,)
    ).fetchone()

    if not sport:
        db.close()
        return jsonify({"error": "Please select a valid sport."}), 400

    cur = db.execute("""
        INSERT INTO registrations
        (student_name, institution, class_year, email, phone,
         sport_id, experience, motivation, gender)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        name,
        institution,
        data.get("class_year", ""),
        email,
        data.get("phone", ""),
        sport_id,
        data.get("experience", ""),
        data.get("motivation", ""),
        gender
    ))

    student_id = cur.lastrowid
    db.commit()
    db.close()

    return jsonify({
        "message": "Registration successful!",
        "reference": f"EP-{student_id}"
    })


@app.route("/api/status")
def check_status():
    reference = request.args.get("reference", "").strip().upper()
    email = request.args.get("email", "").strip().lower()

    if not reference.startswith("EP-") or not email:
        return jsonify({
            "error": "Enter your reference and registration email."
        }), 400

    try:
        student_id = int(reference[3:])
    except ValueError:
        return jsonify({"error": "Invalid registration reference."}), 400

    db = connect()
    row = db.execute("""
        SELECT r.student_name, r.institution, r.status,
               s.name AS sport
        FROM registrations r
        LEFT JOIN sports s ON s.id = r.sport_id
        WHERE r.id=? AND LOWER(r.email)=?
    """, (student_id, email)).fetchone()
    db.close()

    if not row:
        return jsonify({
            "error": "No matching application found. Check your reference and email."
        }), 404

    return jsonify(dict(row))


@app.route("/api/opportunities")
def public_opportunities():
    db = connect()
    rows = db.execute("""
        SELECT o.id, o.title, o.venue, o.event_date, o.description,
               s.name AS sport
        FROM opportunities o
        LEFT JOIN sports s ON s.id=o.sport_id
        ORDER BY o.event_date
    """).fetchall()
    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/admin/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    if data.get("password") == ADMIN_PASSWORD:
        session["admin"] = True
        return jsonify({"success": True})

    return jsonify({"error": "Incorrect password."}), 401


@app.route("/api/admin/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify({"success": True})


@app.route("/api/admin/stats")
def stats():
    if not admin_only():
        return jsonify({"error": "Please log in."}), 401

    db = connect()

    total = db.execute(
        "SELECT COUNT(*) FROM registrations"
    ).fetchone()[0]

    pending = db.execute(
        "SELECT COUNT(*) FROM registrations WHERE status='Pending'"
    ).fetchone()[0]

    selected = db.execute(
        "SELECT COUNT(*) FROM registrations WHERE status='Selected'"
    ).fetchone()[0]

    events = db.execute(
        "SELECT COUNT(*) FROM opportunities"
    ).fetchone()[0]

    allocations = db.execute(
        "SELECT COUNT(*) FROM allocations"
    ).fetchone()[0]

    sports = db.execute("""
        SELECT s.name, COUNT(r.id) AS total
        FROM sports s
        LEFT JOIN registrations r ON r.sport_id=s.id
        GROUP BY s.id
        ORDER BY total DESC, s.name
    """).fetchall()

    gender_counts = db.execute("""
        SELECT gender, COUNT(*) AS total
        FROM registrations
        GROUP BY gender
    """).fetchall()

    db.close()

    return jsonify({
        "total_students": total,
        "pending": pending,
        "selected": selected,
        "events": events,
        "allocations": allocations,
        "sports": [dict(r) for r in sports],
        "gender_counts": [dict(r) for r in gender_counts]
    })


@app.route("/api/admin/students")
def students():
    if not admin_only():
        return jsonify({"error": "Please log in."}), 401

    db = connect()
    rows = db.execute("""
        SELECT r.id, r.student_name, r.institution, r.class_year,
               r.email, r.phone, r.experience, r.motivation,
               r.gender, r.score, r.status, r.sport_id,
               s.name AS sport
        FROM registrations r
        LEFT JOIN sports s ON s.id=r.sport_id
        ORDER BY r.id DESC
    """).fetchall()
    db.close()

    return jsonify([dict(r) for r in rows])


# NEW: Gender equality analytics report.
@app.route("/api/admin/gender-report")
def gender_report():
    if not admin_only():
        return jsonify({"error": "Please log in."}), 401

    db = connect()

    totals = db.execute("""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN gender='Girl' THEN 1 ELSE 0 END) AS girls,
            SUM(CASE WHEN gender='Boy' THEN 1 ELSE 0 END) AS boys,
            SUM(CASE WHEN gender='Prefer not to say'
                     OR gender IS NULL THEN 1 ELSE 0 END) AS undisclosed
        FROM registrations
    """).fetchone()

    sport_report = db.execute("""
        SELECT
            s.name AS sport,
            SUM(CASE WHEN r.gender='Girl' THEN 1 ELSE 0 END) AS girls,
            SUM(CASE WHEN r.gender='Boy' THEN 1 ELSE 0 END) AS boys,
            SUM(CASE WHEN r.gender='Prefer not to say'
                     OR r.gender IS NULL THEN 1 ELSE 0 END) AS undisclosed,
            COUNT(r.id) AS total
        FROM sports s
        LEFT JOIN registrations r ON r.sport_id=s.id
        GROUP BY s.id
        ORDER BY s.name
    """).fetchall()

    status_report = db.execute("""
        SELECT
            gender,
            SUM(CASE WHEN status='Pending' THEN 1 ELSE 0 END) AS pending,
            SUM(CASE WHEN status='Selected' THEN 1 ELSE 0 END) AS selected,
            SUM(CASE WHEN status='Not Selected' THEN 1 ELSE 0 END) AS not_selected,
            COUNT(*) AS total
        FROM registrations
        GROUP BY gender
        ORDER BY gender
    """).fetchall()

    db.close()

    return jsonify({
        "totals": dict(totals),
        "sports": [dict(r) for r in sport_report],
        "status": [dict(r) for r in status_report]
    })


@app.route("/api/admin/update", methods=["POST"])
def update_student():
    if not admin_only():
        return jsonify({"error": "Please log in."}), 401

    data = request.get_json(silent=True) or {}

    try:
        student_id = int(data.get("student_id"))
        score = int(data.get("score", 0))
    except (ValueError, TypeError):
        return jsonify({
            "error": "Invalid student ID or score."
        }), 400

    status = data.get("status", "Pending")

    if not 0 <= score <= 100:
        return jsonify({
            "error": "Score must be between 0 and 100."
        }), 400

    if status not in ["Pending", "Selected", "Not Selected"]:
        return jsonify({"error": "Invalid status."}), 400

    db = connect()
    cur = db.execute(
        "UPDATE registrations SET score=?, status=? WHERE id=?",
        (score, status, student_id)
    )
    db.commit()
    db.close()

    if cur.rowcount == 0:
        return jsonify({"error": "Student not found."}), 404

    return jsonify({
        "success": True,
        "message": "Student updated."
    })


@app.route("/api/admin/opportunities", methods=["GET", "POST"])
def manage_opportunities():
    if not admin_only():
        return jsonify({"error": "Please log in."}), 401

    db = connect()

    if request.method == "POST":
        data = request.get_json(silent=True) or {}

        title = data.get("title", "").strip()
        sport_id = data.get("sport_id")
        venue = data.get("venue", "").strip()
        event_date = data.get("event_date", "").strip()

        if not title or not sport_id or not venue or not event_date:
            db.close()
            return jsonify({
                "error": "Complete the event details."
            }), 400

        db.execute("""
            INSERT INTO opportunities
            (title, sport_id, venue, event_date, description)
            VALUES (?, ?, ?, ?, ?)
        """, (
            title,
            sport_id,
            venue,
            event_date,
            data.get("description", "").strip()
        ))

        db.commit()
        db.close()

        return jsonify({
            "success": True,
            "message": "Event created."
        })

    rows = db.execute("""
        SELECT o.*, s.name AS sport
        FROM opportunities o
        LEFT JOIN sports s ON s.id=o.sport_id
        ORDER BY o.event_date
    """).fetchall()

    db.close()
    return jsonify([dict(r) for r in rows])


@app.route("/api/admin/allocate", methods=["POST"])
def allocate():
    if not admin_only():
        return jsonify({"error": "Please log in."}), 401

    data = request.get_json(silent=True) or {}

    student_id = data.get("student_id")
    opportunity_id = data.get("opportunity_id")

    db = connect()

    student = db.execute(
        "SELECT sport_id FROM registrations WHERE id=?",
        (student_id,)
    ).fetchone()

    event = db.execute(
        "SELECT sport_id FROM opportunities WHERE id=?",
        (opportunity_id,)
    ).fetchone()

    if not student or not event:
        db.close()
        return jsonify({
            "error": "Student or event not found."
        }), 404

    if student["sport_id"] != event["sport_id"]:
        db.close()
        return jsonify({
            "error": "The student's sport does not match this event."
        }), 400

    try:
        db.execute("""
            INSERT INTO allocations(student_id, opportunity_id)
            VALUES (?, ?)
        """, (student_id, opportunity_id))

        db.commit()

    except sqlite3.IntegrityError:
        db.close()
        return jsonify({
            "error": "This student is already assigned to this event."
        }), 400

    db.close()

    return jsonify({
        "success": True,
        "message": "Opportunity assigned."
    })


@app.route("/api/admin/history")
def history():
    if not admin_only():
        return jsonify({"error": "Please log in."}), 401

    db = connect()

    rows = db.execute("""
        SELECT a.id, r.student_name, r.institution,
               o.title, o.venue, o.event_date, s.name AS sport
        FROM allocations a
        JOIN registrations r ON r.id=a.student_id
        JOIN opportunities o ON o.id=a.opportunity_id
        LEFT JOIN sports s ON s.id=o.sport_id
        ORDER BY a.id DESC
    """).fetchall()

    db.close()
    return jsonify([dict(r) for r in rows])


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
