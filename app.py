import os
import uuid
import sqlite3
from datetime import datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "alzyada_school_secret_2026")
DB_NAME = "database.db"


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()

    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL,
        is_active INTEGER DEFAULT 1
    )''')

    user_cols = [col[1] for col in c.execute("PRAGMA table_info(users)").fetchall()]
    if "is_active" not in user_cols:
        c.execute("ALTER TABLE users ADD COLUMN is_active INTEGER DEFAULT 1")

    c.execute('''CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        grade_name TEXT NOT NULL,
        section TEXT NOT NULL,
        qr_token TEXT UNIQUE NOT NULL,
        total_fees REAL DEFAULT 1500.0
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        receipt_no TEXT UNIQUE NOT NULL,
        student_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        payment_method TEXT NOT NULL,
        payment_date TEXT NOT NULL,
        received_by TEXT NOT NULL,
        FOREIGN KEY (student_id) REFERENCES students(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS grades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        subject TEXT NOT NULL,
        score REAL NOT NULL,
        UNIQUE(student_id, subject),
        FOREIGN KEY (student_id) REFERENCES students(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        status TEXT NOT NULL,
        notes TEXT,
        FOREIGN KEY (student_id) REFERENCES students(id)
    )''')

    c.execute('''CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        grade_scope TEXT DEFAULT 'جميع الصفوف'
    )''')

    if c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        users = [
            ("مدير المدرسة", "admin", generate_password_hash("1234"), "admin", 1),
            ("أمين الخزينة", "finance", generate_password_hash("1234"), "finance", 1),
            ("أ. محمد (معلم)", "teacher", generate_password_hash("1234"), "teacher", 1),
        ]
        c.executemany(
            "INSERT INTO users (full_name, username, password, role, is_active) VALUES (?, ?, ?, ?, ?)",
            users,
        )

    if c.execute("SELECT COUNT(*) FROM subjects").fetchone()[0] == 0:
        default_subjects = [
            ("الرياضيات", "جميع الصفوف"),
            ("اللغة العربية", "جميع الصفوف"),
            ("العلوم", "جميع الصفوف"),
            ("اللغة الإنجليزية", "جميع الصفوف"),
            ("التربية الإسلامية", "جميع الصفوف"),
        ]
        c.executemany("INSERT INTO subjects (name, grade_scope) VALUES (?, ?)", default_subjects)

    if c.execute("SELECT COUNT(*) FROM students").fetchone()[0] == 0:
        sample_students = [
            ("أحمد سالم المبروك", "السادس الأساسي", "أ", str(uuid.uuid4())[:12], 1500.0),
            ("فاطمة علي الزليطني", "السادس الأساسي", "أ", str(uuid.uuid4())[:12], 1500.0),
            ("عمر خالد الورفلي", "الخامس الأساسي", "ب", str(uuid.uuid4())[:12], 1400.0),
            ("مريم إبراهيم المصراتي", "الرابع الأساسي", "أ", str(uuid.uuid4())[:12], 1300.0),
        ]
        c.executemany(
            "INSERT INTO students (full_name, grade_name, section, qr_token, total_fees) VALUES (?, ?, ?, ?, ?)",
            sample_students,
        )

        c.execute(
            "INSERT INTO payments (receipt_no, student_id, amount, payment_method, payment_date, received_by) VALUES (?, ?, ?, ?, ?, ?)",
            ("REC-2026-0001", 1, 1000.0, "نقدي", "2026-09-15", "أمين الخزينة"),
        )
        c.execute(
            "INSERT INTO payments (receipt_no, student_id, amount, payment_method, payment_date, received_by) VALUES (?, ?, ?, ?, ?, ?)",
            ("REC-2026-0002", 2, 1500.0, "بطاقة مصرفية", "2026-09-18", "أمين الخزينة"),
        )

        subjects = ["الرياضيات", "اللغة العربية", "العلوم", "اللغة الإنجليزية"]
        for s_id in range(1, 5):
            for idx, subj in enumerate(subjects):
                score = min(100, 75 + (s_id * 5) - (idx * 4))
                c.execute(
                    "INSERT INTO grades (student_id, subject, score) VALUES (?, ?, ?)",
                    (s_id, subj, score),
                )

    conn.commit()
    conn.close()


def login_required(roles=None):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                return redirect(url_for("login"))
            if roles and session.get("role") not in roles:
                flash("ليس لديك صلاحية للوصول إلى هذه الصفحة.", "error")
                return redirect(url_for("dashboard"))
            return f(*args, **kwargs)

        return decorated_function

    return decorator


@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            if not user["is_active"]:
                flash("تم إيقاف هذا الحساب بسبب الاستغناء عن الموظف أو تعطيله.", "error")
                return render_template("login.html")
            session["user_id"] = user["id"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))
        flash("اسم المستخدم أو كلمة المرور غير صحيحة", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required()
def dashboard():
    role = session.get("role")
    if role == "finance":
        return redirect(url_for("finance"))
    elif role == "teacher":
        return redirect(url_for("teacher"))
    return redirect(url_for("admin"))


# 1. لوحة الإدارة وتقرير ضمان الجودة + تعديل بيانات الطلبة
@app.route("/admin", methods=["GET", "POST"])
@login_required(roles=["admin"])
def admin():
    conn = get_db()
    if request.method == "POST":
        action = request.form.get("action", "add_student")

        if action == "add_student":
            full_name = request.form.get("full_name", "").strip()
            grade_name = request.form.get("grade_name", "").strip()
            section = request.form.get("section", "").strip()
            total_fees = float(request.form.get("total_fees", 1500))
            qr_token = str(uuid.uuid4())[:12]
            conn.execute(
                "INSERT INTO students (full_name, grade_name, section, qr_token, total_fees) VALUES (?, ?, ?, ?, ?)",
                (full_name, grade_name, section, qr_token, total_fees),
            )
            conn.commit()
            flash("تم تسجيل الطالب وتوليد رمز QR الخاص به بنجاح", "success")

        elif action == "edit_student":
            student_id = int(request.form.get("student_id"))
            full_name = request.form.get("full_name", "").strip()
            grade_name = request.form.get("grade_name", "").strip()
            section = request.form.get("section", "").strip()
            total_fees = float(request.form.get("total_fees", 1500))
            conn.execute(
                "UPDATE students SET full_name = ?, grade_name = ?, section = ?, total_fees = ? WHERE id = ?",
                (full_name, grade_name, section, total_fees, student_id),
            )
            conn.commit()
            flash("تم تحديث بيانات الطالب والرسوم الدراسية بنجاح", "success")

    students = conn.execute("SELECT * FROM students ORDER BY id DESC").fetchall()
    grades = conn.execute("SELECT score FROM grades").fetchall()

    dist = {"متميز": 0, "جيد جداً": 0, "جيد": 0, "ضعيف": 0}
    for g in grades:
        s = g["score"]
        if s >= 85:
            dist["متميز"] += 1
        elif s >= 75:
            dist["جيد جداً"] += 1
        elif s >= 60:
            dist["جيد"] += 1
        else:
            dist["ضعيف"] += 1

    total_paid = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM payments").fetchone()[0]
    total_req = conn.execute("SELECT COALESCE(SUM(total_fees), 0) FROM students").fetchone()[0]
    conn.close()

    return render_template(
        "admin.html",
        students=students,
        dist=dist,
        total_paid=total_paid,
        total_req=total_req,
    )


# 1-أ. إدارة المواد الدراسية، المعلمين، وموظفي المالية (إضافة + تعديل + حذف)
@app.route("/staff-subjects", methods=["GET", "POST"])
@login_required(roles=["admin"])
def staff_subjects():
    conn = get_db()
    if request.method == "POST":
        action = request.form.get("action")

        if action == "add_subject":
            subj_name = request.form.get("subject_name", "").strip()
            grade_scope = request.form.get("grade_scope", "جميع الصفوف").strip()
            if subj_name:
                try:
                    conn.execute(
                        "INSERT INTO subjects (name, grade_scope) VALUES (?, ?)",
                        (subj_name, grade_scope),
                    )
                    conn.commit()
                    flash(f"تم إدراج المادة الدراسية: {subj_name}", "success")
                except sqlite3.IntegrityError:
                    flash("هذه المادة مسجلة مسبقاً.", "error")

        elif action == "edit_subject":
            subj_id = int(request.form.get("subject_id"))
            subj_name = request.form.get("subject_name", "").strip()
            grade_scope = request.form.get("grade_scope", "جميع الصفوف").strip()
            if subj_name:
                try:
                    conn.execute(
                        "UPDATE subjects SET name = ?, grade_scope = ? WHERE id = ?",
                        (subj_name, grade_scope, subj_id),
                    )
                    conn.commit()
                    flash("تم تعديل بيانات المادة الدراسية.", "success")
                except sqlite3.IntegrityError:
                    flash("اسم المادة موجود مسبقاً.", "error")

        elif action == "delete_subject":
            subj_id = int(request.form.get("subject_id"))
            conn.execute("DELETE FROM subjects WHERE id = ?", (subj_id,))
            conn.commit()
            flash("تم حذف المادة الدراسية.", "success")

        elif action == "add_staff":
            full_name = request.form.get("full_name", "").strip()
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "").strip()
            role = request.form.get("role", "teacher").strip()
            if role not in ["teacher", "finance"]:
                role = "teacher"
            if full_name and username and password:
                try:
                    conn.execute(
                        "INSERT INTO users (full_name, username, password, role, is_active) VALUES (?, ?, ?, ?, 1)",
                        (full_name, username, generate_password_hash(password), role),
                    )
                    conn.commit()
                    role_ar = "معلم" if role == "teacher" else "موظف مالية"
                    flash(f"تم إدراج حساب ({role_ar}): {full_name}", "success")
                except sqlite3.IntegrityError:
                    flash("اسم المستخدم مستخدم مسبقاً، اختر اسماً آخر.", "error")

        elif action == "edit_staff":
            user_id = int(request.form.get("user_id"))
            full_name = request.form.get("full_name", "").strip()
            role = request.form.get("role", "teacher").strip()
            new_password = request.form.get("new_password", "").strip()
            if role not in ["teacher", "finance"]:
                role = "teacher"
            if full_name:
                if new_password:
                    conn.execute(
                        "UPDATE users SET full_name = ?, role = ?, password = ? WHERE id = ? AND role != 'admin'",
                        (full_name, role, generate_password_hash(new_password), user_id),
                    )
                else:
                    conn.execute(
                        "UPDATE users SET full_name = ?, role = ? WHERE id = ? AND role != 'admin'",
                        (full_name, role, user_id),
                    )
                conn.commit()
                flash("تم تعديل بيانات الموظف بنجاح.", "success")

        elif action == "remove_staff":
            user_id = int(request.form.get("user_id"))
            target_user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if not target_user:
                flash("الموظف غير موجود.", "error")
            elif target_user["role"] == "admin":
                flash("لا يمكن إزالة حساب المدير الرئيسي من هنا.", "error")
            else:
                conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
                conn.commit()
                flash(f"تمت إزالة حساب الموظف ({target_user['full_name']}) لانتهاء خدماته.", "success")

    subjects = conn.execute("SELECT * FROM subjects ORDER BY id ASC").fetchall()
    staff_members = conn.execute(
        "SELECT id, full_name, username, role, is_active FROM users WHERE role != 'admin' ORDER BY role, id DESC"
    ).fetchall()
    conn.close()

    return render_template("staff_subjects.html", subjects=subjects, staff_members=staff_members)


# 2. الإدارة المالية وإصدار الإيصالات + تعديل وحذف الإيصالات
@app.route("/finance", methods=["GET", "POST"])
@login_required(roles=["admin", "finance"])
def finance():
    conn = get_db()
    if request.method == "POST":
        action = request.form.get("action", "add_payment")

        if action == "add_payment":
            student_id = int(request.form.get("student_id"))
            amount = float(request.form.get("amount"))
            method = request.form.get("payment_method")

            count = conn.execute("SELECT COUNT(*) FROM payments").fetchone()[0] + 1
            receipt_no = f"REC-2026-{count:04d}"
            today = datetime.now().strftime("%Y-%m-%d")

            conn.execute(
                "INSERT INTO payments (receipt_no, student_id, amount, payment_method, payment_date, received_by) VALUES (?, ?, ?, ?, ?, ?)",
                (receipt_no, student_id, amount, method, today, session["full_name"]),
            )
            conn.commit()
            flash(f"تم إصدار الإيصال المالي رقم {receipt_no} بنجاح", "success")

        elif action == "edit_payment":
            payment_id = int(request.form.get("payment_id"))
            student_id = int(request.form.get("student_id"))
            amount = float(request.form.get("amount"))
            method = request.form.get("payment_method")

            receipt = conn.execute("SELECT receipt_no FROM payments WHERE id = ?", (payment_id,)).fetchone()
            conn.execute(
                "UPDATE payments SET student_id = ?, amount = ?, payment_method = ? WHERE id = ?",
                (student_id, amount, method, payment_id),
            )
            conn.commit()
            if receipt:
                flash(f"تم تعديل الإيصال المالي رقم {receipt['receipt_no']} وتحديث المبالغ.", "success")
            else:
                flash("تم تعديل الإيصال المالي بنجاح.", "success")

        elif action == "delete_payment":
            payment_id = int(request.form.get("payment_id"))
            receipt = conn.execute("SELECT receipt_no FROM payments WHERE id = ?", (payment_id,)).fetchone()
            conn.execute("DELETE FROM payments WHERE id = ?", (payment_id,))
            conn.commit()
            if receipt:
                flash(f"تم حذف الإيصال المالي رقم {receipt['receipt_no']} وتحديث المبالغ.", "success")
            else:
                flash("تم حذف الإيصال المالي.", "success")

    students_finance = conn.execute('''
        SELECT s.*, COALESCE(SUM(p.amount), 0) as paid
        FROM students s
        LEFT JOIN payments p ON s.id = p.student_id
        GROUP BY s.id
    ''').fetchall()

    payments = conn.execute('''
        SELECT p.*, s.full_name as student_name
        FROM payments p
        JOIN students s ON p.student_id = s.id
        ORDER BY p.id DESC
    ''').fetchall()
    conn.close()
    return render_template("finance.html", students=students_finance, payments=payments)


# 3. واجهة المعلم (الرصد والتعديل وإدراج المادة تلقائياً والغياب)
@app.route("/teacher", methods=["GET", "POST"])
@login_required(roles=["admin", "teacher"])
def teacher():
    conn = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        student_id = int(request.form.get("student_id"))
        if action == "grade":
            subject = request.form.get("subject", "").strip()
            score = float(request.form.get("score"))
            if subject:
                conn.execute(
                    "INSERT OR IGNORE INTO subjects (name, grade_scope) VALUES (?, ?)",
                    (subject, "جميع الصفوف"),
                )
                conn.execute('''
                    INSERT INTO grades (student_id, subject, score) VALUES (?, ?, ?)
                    ON CONFLICT(student_id, subject) DO UPDATE SET score=excluded.score
                ''', (student_id, subject, score))
                flash("تم حفظ/تعديل الدرجة وإدراج المادة فوراً", "success")
        elif action == "attendance":
            status = request.form.get("status")
            notes = request.form.get("notes", "")
            today = datetime.now().strftime("%Y-%m-%d")
            conn.execute(
                "INSERT INTO attendance (student_id, date, status, notes) VALUES (?, ?, ?, ?)",
                (student_id, today, status, notes),
            )
            flash("تم تسجيل حالة الحضور/الغياب بنجاح", "success")
        conn.commit()

    students = conn.execute("SELECT * FROM students").fetchall()
    subjects = conn.execute("SELECT * FROM subjects ORDER BY id ASC").fetchall()
    conn.close()
    return render_template("teacher.html", students=students, subjects=subjects)


# 4. كروت دخول الطلبة مع QR Code
@app.route("/cards")
@login_required(roles=["admin"])
def cards():
    conn = get_db()
    students = conn.execute("SELECT * FROM students").fetchall()
    conn.close()
    return render_template("cards.html", students=students)


# 5. بوابة ولي الأمر
@app.route("/parent/<qr_token>")
def parent_portal(qr_token):
    conn = get_db()
    student = conn.execute("SELECT * FROM students WHERE qr_token = ?", (qr_token,)).fetchone()
    if not student:
        conn.close()
        return "رمز الطالب غير صحيح أو غير مسجل في المنظومة", 404

    payments = conn.execute(
        "SELECT * FROM payments WHERE student_id = ? ORDER BY id DESC",
        (student["id"],),
    ).fetchall()
    total_paid = sum(p["amount"] for p in payments)
    remaining = max(0, student["total_fees"] - total_paid)
    percent_paid = round((total_paid / student["total_fees"]) * 100) if student["total_fees"] > 0 else 100

    grades = conn.execute("SELECT * FROM grades WHERE student_id = ?", (student["id"],)).fetchall()
    attendance = conn.execute(
        "SELECT * FROM attendance WHERE student_id = ? ORDER BY id DESC LIMIT 10",
        (student["id"],),
    ).fetchall()
    conn.close()

    return render_template(
        "parent.html",
        student=student,
        payments=payments,
        total_paid=total_paid,
        remaining=remaining,
        percent_paid=percent_paid,
        grades=grades,
        attendance=attendance,
    )


init_db()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)