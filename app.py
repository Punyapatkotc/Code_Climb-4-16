import os
import sqlite3
from flask import Flask, g, jsonify, request, session, render_template
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-me")  # ค่าจริงอยู่ใน .env ไม่ขึ้น GitHub
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
DB_PATH = os.environ.get("DB_PATH", "data.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, pw_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS levels(id INTEGER PRIMARY KEY, tier TEXT NOT NULL, title TEXT NOT NULL, prompt TEXT NOT NULL, answer TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS progress(user_id INTEGER, level_id INTEGER, attempts INTEGER DEFAULT 0, passed INTEGER DEFAULT 0, PRIMARY KEY(user_id, level_id));
"""

# (tier, title, โค้ดที่ให้ดู, เฉลย — หลายคำตอบคั่นด้วย ||)
LEVELS = [
    ("easy", "ต่อข้อความ", 'print("Hi" + "!")', "Hi!"),
    ("easy", "ตัวแปร", "x = 3\ny = 4\nprint(x * y)", "12"),
    ("easy", "หารปัดเศษ", "print(10 // 3)", "3"),
    ("mid", "ลูป", 'for i in range(3):\n    print(i, end=" ")', "0 1 2"),
    ("mid", "ลิสต์", "nums = [4, 1, 7]\nprint(max(nums) - min(nums))", "6"),
    ("mid", "ฟังก์ชันซ้อน", "def f(n):\n    return n * 2\nprint(f(f(3)))", "12"),
    ("hard", "List comprehension", "print([n * n for n in range(5) if n % 2 == 0])", "[0, 4, 16]"),
    ("hard", "Recursion", "def fact(n):\n    return 1 if n <= 1 else n * fact(n - 1)\nprint(fact(5))", "120"),
    ("hard", "สตริงขั้นสูง", 's = "banana"\nprint(s.count("an"), s[::-1])', "2 ananab"),
]


def init_db():
    con = sqlite3.connect(DB_PATH)
    con.executescript(SCHEMA)
    if not con.execute("SELECT 1 FROM levels").fetchone():
        con.executemany(
            "INSERT INTO levels(tier,title,prompt,answer) VALUES(?,?,?,?)", LEVELS
        )
    con.commit()
    con.close()


# ---------- ชั้นซ่อนฐานข้อมูล: โค้ดส่วนอื่นแตะ DB ผ่านฟังก์ชันพวกนี้เท่านั้น ----------
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_):
    con = g.pop("db", None)
    if con:
        con.close()


def level_state(uid):
    """รายการเลเวลของผู้ใช้ — ไม่เคย SELECT คอลัมน์ answer ออกมาเลย"""
    passed = {
        r["level_id"]
        for r in db().execute(
            "SELECT level_id FROM progress WHERE user_id=? AND passed=1", (uid,)
        )
    }
    rows, unlocked = [], True
    for r in db().execute("SELECT id,tier,title,prompt FROM levels ORDER BY id"):
        rows.append(
            dict(
                id=r["id"], tier=r["tier"], title=r["title"],
                passed=r["id"] in passed, unlocked=unlocked,
                prompt=r["prompt"] if unlocked else None,
            )
        )
        unlocked = r["id"] in passed  # ผ่านเลเวลนี้ ถึงจะเปิดเลเวลถัดไป
    return rows


def norm(s):
    return "".join(str(s).split()).lower()


# ---------- API ----------
@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/register")
def register():
    d = request.get_json(silent=True) or {}
    u, p = str(d.get("username", "")).strip(), str(d.get("password", ""))
    if len(u) < 3 or len(p) < 6:
        return jsonify(error="ชื่อผู้ใช้อย่างน้อย 3 ตัว และรหัสผ่านอย่างน้อย 6 ตัว"), 400
    try:
        cur = db().execute(
            "INSERT INTO users(username,pw_hash) VALUES(?,?)",
            (u, generate_password_hash(p)),  # เก็บเฉพาะค่าแฮช ไม่เก็บรหัสผ่านจริง
        )
        db().commit()
    except sqlite3.IntegrityError:
        return jsonify(error="ชื่อนี้มีคนใช้แล้ว"), 409
    session["uid"] = cur.lastrowid
    return jsonify(ok=True)


@app.post("/api/login")
def login():
    d = request.get_json(silent=True) or {}
    r = db().execute(
        "SELECT id,pw_hash FROM users WHERE username=?", (str(d.get("username", "")).strip(),)
    ).fetchone()
    if not r or not check_password_hash(r["pw_hash"], str(d.get("password", ""))):
        return jsonify(error="ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง"), 401
    session["uid"] = r["id"]
    return jsonify(ok=True)


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(ok=True)


@app.get("/api/levels")
def levels():
    uid = session.get("uid")
    if not uid:
        return jsonify(error="กรุณาเข้าสู่ระบบ"), 401
    return jsonify(level_state(uid))


@app.post("/api/submit")
def submit():
    uid = session.get("uid")
    if not uid:
        return jsonify(error="กรุณาเข้าสู่ระบบ"), 401
    d = request.get_json(silent=True) or {}
    lv = next((l for l in level_state(uid) if l["id"] == d.get("level_id")), None)
    if not lv or not lv["unlocked"]:
        return jsonify(error="เลเวลนี้ยังล็อกอยู่"), 403
    ans = db().execute("SELECT answer FROM levels WHERE id=?", (lv["id"],)).fetchone()["answer"]
    correct = norm(d.get("answer", "")) in [norm(a) for a in ans.split("||")]  # ตรวจฝั่งเซิร์ฟเวอร์เท่านั้น
    db().execute(
        "INSERT INTO progress(user_id,level_id,attempts,passed) VALUES(?,?,1,?) "
        "ON CONFLICT(user_id,level_id) DO UPDATE SET attempts=attempts+1, passed=MAX(passed,excluded.passed)",
        (uid, lv["id"], int(correct)),
    )
    db().commit()
    return jsonify(correct=correct)


init_db()
if __name__ == "__main__":
    app.run(debug=False)
