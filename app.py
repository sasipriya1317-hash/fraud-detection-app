from flask import Flask, render_template, request, redirect, session
import sqlite3, random
from datetime import datetime

app = Flask(__name__)
app.secret_key = "secret123"

# ---------------- SQLITE ----------------
def db():
    conn = sqlite3.connect("fraud.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = db()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(
        account TEXT PRIMARY KEY,
        phone TEXT,
        name TEXT,
        balance INTEGER,
        blocked INTEGER DEFAULT 0,
        card_number TEXT,
        expiry TEXT,
        cvv TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS transactions(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        time TEXT,
        account TEXT,
        phone TEXT,
        amount INTEGER,
        location TEXT,
        device TEXT,
        status TEXT
    )
    """)

    conn.commit()
    conn.close()

# ---------------- OTP ----------------
def otp():
    return str(random.randint(100000,999999))

# ---------------- HOME ----------------
@app.route("/")
def index():
    return render_template("index.html", tab="user")

# ---------------- REGISTER ----------------
@app.route("/register")
def register():
    return render_template("register.html")

@app.route("/register-user", methods=["POST"])
def register_user():
    conn = db()
    cur = conn.cursor()

    cur.execute("""
    INSERT INTO users(account,phone,name,balance,card_number,expiry,cvv)
    VALUES(?,?,?,?,?,?,?)
    """,(
        request.form["account"],
        request.form["phone"],
        request.form["name"],
        request.form["balance"],
        request.form["card"],
        request.form["expiry"],
        request.form["cvv"]
    ))

    conn.commit()
    conn.close()

    return redirect("/")

# ---------------- USER LOGIN ----------------
@app.route("/user/send-otp", methods=["POST"])
def send():
    acc = request.form["account"]
    phone = request.form["phone"]

    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE account=? AND phone=?", (acc,phone))
    user = cur.fetchone()
    conn.close()

    if not user:
        return render_template("index.html", tab="user", msg="User not found")

    o = otp()
    session["otp"] = o
    session["acc"] = acc

    return render_template("index.html", tab="user", show_user_otp=True, otp=o)

@app.route("/user/verify-otp", methods=["POST"])
def verify():
    if request.form["otp"] != session.get("otp"):
        return render_template("index.html", tab="user", msg="Wrong OTP")

    return redirect("/dashboard")

# ---------------- USER DASHBOARD ----------------
@app.route("/dashboard")
def dash():

    if not session.get("acc"):
        return redirect("/")   # 🔥 protection

    acc = session.get("acc")

    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE account=?", (acc,))
    user = cur.fetchone()
    conn.close()

    return render_template("user_dashboard.html",
        name=user["name"],
        balance=user["balance"],
        phone=user["phone"],
        masked="XXXX"+acc[-4:]
    )

# ---------------- TRANSACTION ----------------
@app.route("/user/amount", methods=["GET","POST"])
def amount():

    if not session.get("acc"):
        return redirect("/")

    acc = session.get("acc")

    conn = db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE account=?", (acc,))
    user = cur.fetchone()

    if request.method == "GET":
        return render_template("user_amount.html",
            name=user["name"],
            balance=user["balance"]
        )

    amt = int(request.form["amount"])
    status = "FRAUD" if amt >= 50000 else "SAFE"

    cur.execute("""
    INSERT INTO transactions(time,account,phone,amount,location,device,status)
    VALUES(?,?,?,?,?,?,?)
    """,(datetime.now(), acc, user["phone"], amt, "India", "Browser", status))

    if status == "SAFE":
        new_bal = user["balance"] - amt
        cur.execute("UPDATE users SET balance=? WHERE account=?",
                    (new_bal, acc))

    conn.commit()
    conn.close()

    return redirect("/dashboard")

# ---------------- ADMIN ----------------
@app.route("/admin/send-otp", methods=["POST"])
def admin_send():

    if request.form["admin_id"]!="admin" or request.form["password"]!="1234":
        return render_template("index.html", tab="admin", msg="Wrong credentials")

    o = otp()
    session["admin_otp"] = o
    session["admin_verified"] = False

    return render_template("index.html", tab="admin", show_admin_otp=True, otp=o)

@app.route("/admin/verify-otp", methods=["POST"])
def admin_verify():

    if request.form["otp"] != session.get("admin_otp"):
        return render_template("index.html", tab="admin", msg="Wrong OTP")

    session["admin_verified"] = True
    return redirect("/admin/dashboard")

@app.route("/admin/dashboard")
def admin_dash():

    if not session.get("admin_verified"):
        return redirect("/")

    conn = db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM transactions")
    tx = cur.fetchall()

    cur.execute("SELECT * FROM users")
    users = cur.fetchall()

    conn.close()

    # 🔥 KPI FIX
    total = len(tx)
    safe = len([t for t in tx if t["status"] == "SAFE"])
    fraud = len([t for t in tx if t["status"] == "FRAUD"])
    fraud_rate = (fraud/total*100) if total > 0 else 0

    return render_template("admin_dashboard.html",
        transactions=tx,
        users=users,
        user_count=len(users),
        kpis={
            "total": total,
            "safe": safe,
            "fraud": fraud,
            "fraud_rate": round(fraud_rate,2)
        }
    )

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ---------------- RUN ----------------
if __name__ == "__main__":
    init_db()
    app.run(debug=True)