import os, re, sqlite3, secrets
from functools import wraps
from urllib.parse import urlparse
from flask import Flask, g, request, jsonify, render_template, redirect, Response

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
DB = os.environ.get("DB_PATH", os.path.join(app.root_path, "dairy.db"))
PASSWORD = os.environ.get("ADMIN_PASSWORD")
STATUSES = ["new", "confirmed", "delivered", "cancelled"]
KEYS = ["name", "whatsapp", "address", "hours"]

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close(_):
    if "db" in g: g.db.close()

def init():
    db_dir = os.path.dirname(DB)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    with sqlite3.connect(DB) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, unit TEXT, step REAL, rate REAL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, created TEXT DEFAULT (datetime('now','+5 hours','+30 minutes')),
          customer TEXT, phone TEXT, address TEXT, items TEXT, total REAL, status TEXT DEFAULT 'new');
        INSERT OR IGNORE INTO products(id,unit,step) VALUES (1,'litre',0.5),(2,'kg',0.25),(3,'kg',0.25);
        INSERT OR IGNORE INTO settings VALUES ('name','Your Dairy Name'),('whatsapp',''),
          ('address','Shop address goes here'),('hours','Opening hours go here');""")

def shop():
    return {r["key"]: r["value"] for r in db().execute("SELECT * FROM settings")}

def products():
    return [dict(r) for r in db().execute("SELECT * FROM products ORDER BY id")]

@app.get("/")
def home():
    return render_template("index.html", shop=shop(), rates=[p["rate"] for p in products()])

@app.post("/api/orders")
def order():
    d = request.get_json(silent=True)
    if not isinstance(d, dict): return jsonify(error="Invalid order"), 400
    name, phone, addr = (str(d.get(k, "")).strip()[:200] for k in ("name", "phone", "address"))
    if not name or not addr or not re.fullmatch(r"[6-9]\d{9}", phone):
        return jsonify(error="Enter your name, 10-digit mobile number and address"), 400
    qty = d.get("qty")
    names = ["Milk", "Ghee", "Mawa"]
    if not isinstance(qty, list) or len(qty) != 3 or not all(
            type(q) in (int, float) and 0 <= q <= 500 for q in qty) or not any(qty):
        return jsonify(error="Add at least one item"), 400
    rows = products()
    items = ", ".join(f"{n}: {q:g} {p['unit']}" for n, q, p in zip(names, qty, rows) if q)
    priced = all(p["rate"] > 0 for q, p in zip(qty, rows) if q)
    total = round(sum(q * p["rate"] for q, p in zip(qty, rows)), 2) if priced else None
    cur = db().execute("INSERT INTO orders(customer,phone,address,items,total) VALUES (?,?,?,?,?)",
                       (name, phone, addr, items, total))
    db().commit()
    return jsonify(id=cur.lastrowid, items=items, total=total), 201

def owner(f):
    @wraps(f)
    def inner(*a, **k):
        auth = request.authorization
        if not PASSWORD or not auth or not secrets.compare_digest((auth.password or "").encode(), PASSWORD.encode()):
            return Response("Login required", 401, {"WWW-Authenticate": 'Basic realm="Dairy"'})
        if request.method == "POST" and urlparse(request.headers.get("Origin", "")).netloc != request.host:
            return "Blocked", 403
        return f(*a, **k)
    return inner

@app.get("/admin")
@owner
def admin():
    rows = db().execute("SELECT * FROM orders ORDER BY id DESC LIMIT 200").fetchall()
    return render_template("admin.html", orders=rows, shop=shop(), products=products(), statuses=STATUSES)

@app.post("/admin/status/<int:oid>")
@owner
def status(oid):
    s = request.form.get("status")
    if s in STATUSES:
        db().execute("UPDATE orders SET status=? WHERE id=?", (s, oid)); db().commit()
    return redirect("/admin")

@app.post("/admin/settings")
@owner
def settings():
    for k in KEYS:
        db().execute("UPDATE settings SET value=? WHERE key=?", (request.form.get(k, "").strip(), k))
    for p in products():
        try: rate = max(0, float(request.form.get(f"rate{p['id']}", 0)))
        except ValueError: continue
        db().execute("UPDATE products SET rate=? WHERE id=?", (rate, p["id"]))
    db().commit()
    return redirect("/admin")

@app.get("/health")
def health():
    return jsonify(status="ok"), 200

init()
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
