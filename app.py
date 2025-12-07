from flask import Flask, render_template, request, redirect, session, flash
from flask_session import Session
from cs50 import SQL
from werkzeug.security import generate_password_hash, check_password_hash
from helpers import login_required
from datetime import date

app = Flask(__name__)

# Configure flash messages
app.secret_key = "supersecretkey"

# Configure session
app.config["SESSION_PERMANENT"] = False
app.config["SESSION_TYPE"] = "filesystem"
Session(app)

# Configure database
db = SQL("sqlite:///lunch.db")


# ------------------------------
# HOME
# ------------------------------
@app.route("/")
@login_required
def index():
    return render_template("index.html")


# ------------------------------
# REGISTER
# ------------------------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        confirmation = request.form.get("confirmation")

        if not username or not password or not confirmation:
            return "Missing fields"

        if password != confirmation:
            return "Passwords do not match"

        hash_pw = generate_password_hash(password)

        try:
            db.execute("INSERT INTO users (username, hash) VALUES (?, ?)",
                       username, hash_pw)
        except:
            return "Username already exists"

        return redirect("/login")

    return render_template("register.html")


# ------------------------------
# LOGIN
# ------------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    session.clear()

    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        rows = db.execute("SELECT * FROM users WHERE username = ?", username)

        if len(rows) != 1 or not check_password_hash(rows[0]["hash"], password):
            return "Invalid username or password"

        session["user_id"] = rows[0]["id"]
        return redirect("/")

    return render_template("login.html")


# ------------------------------
# LOGOUT
# ------------------------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


# ------------------------------
# MENU (Customer sees today’s menu)
# ------------------------------
@app.route("/menu")
@login_required
def menu():
    today = date.today().isoformat()
    items = db.execute("SELECT * FROM menu WHERE available_date = ?", today)
    return render_template("menu.html", items=items)


# ------------------------------
# ORDER (POST Place Order + GET Summary)
# ------------------------------
@app.route("/order", methods=["GET", "POST"])
@login_required
def order():
    today = date.today().isoformat()

    if request.method == "POST":
        items = db.execute("SELECT * FROM menu WHERE available_date = ?", today)
        orders_made = []

        for item in items:
            qty = int(request.form.get(f"quantity_{item['id']}", 0))
            if qty > 0:
                db.execute(
                    "INSERT INTO orders (user_id, menu_id, quantity, ordered_at) VALUES (?, ?, ?, datetime('now'))",
                    session["user_id"], item["id"], qty
                )
                orders_made.append(f"{item['item_name']} x {qty}")

        if not orders_made:
            flash("No items selected!", "warning")
        else:
            flash("Order has been confirmed!", "success")

        return redirect("/menu")

    items = db.execute("SELECT * FROM menu WHERE available_date = ?", today)
    return render_template("menu.html", items=items)

# ------------------------------
# History (Previous Order Details)
# ------------------------------

@app.route("/history")
@login_required
def history():
    history = db.execute("""
        SELECT orders.id, menu.item_name, menu.price, orders.quantity, orders.ordered_at
        FROM orders
        JOIN menu ON orders.menu_id = menu.id
        WHERE orders.user_id = ?
        ORDER BY orders.ordered_at DESC
    """, session["user_id"])

    print("Logged user:", session["user_id"])
    print("History result:", history)

    return render_template("history.html", history=history)

# ------------------------------
# Supplier Login
# ------------------------------

@app.route("/supplier/login", methods=["GET", "POST"])
def supplier_login():
    session.clear()
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        row = db.execute("SELECT * FROM suppliers WHERE username = ?", username)
        if len(row) != 1 or not check_password_hash(row[0]["hash"], password):
            return "Invalid supplier credentials"

        session["supplier_id"] = row[0]["id"]
        return redirect("/supplier/dashboard")

    return render_template("supplier_login.html")

# ------------------------------
# Supplier Registration
# ------------------------------

@app.route("/supplier/register", methods=["GET", "POST"])
def supplier_register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        confirmation = request.form.get("confirmation")

        if not username or not password or not confirmation:
            flash("All fields required!", "warning")
            return redirect("/supplier/register")

        if password != confirmation:
            flash("Passwords do not match!", "danger")
            return redirect("/supplier/register")

        # Check if username exists
        exists = db.execute("SELECT * FROM suppliers WHERE username = ?", username)
        if len(exists) > 0:
            flash("Supplier username already exists!", "danger")
            return redirect("/supplier/register")

        # Insert supplier
        hash_pw = generate_password_hash(password)
        db.execute("INSERT INTO suppliers (username, hash) VALUES (?, ?)",
                   username, hash_pw)

        flash("Supplier registered successfully!", "success")
        return redirect("/supplier/login")

    return render_template("supplier_register.html")

# ------------------------------
# Supplier dashboard
# ------------------------------

@app.route("/supplier/dashboard")
def supplier_dashboard():
    if "supplier_id" not in session:
        return redirect("/supplier/login")

    return render_template("supplier_dashboard.html")

# ------------------------------
# Supplier Menu
# ------------------------------

@app.route("/supplier/menu", methods=["GET", "POST"])
def supplier_menu():
    if "supplier_id" not in session:
        return redirect("/supplier/login")

    if request.method == "POST":
        name = request.form.get("name")
        price = request.form.get("price")
        date = request.form.get("date")

        db.execute("""
            INSERT INTO menu (item_name, price, available_date)
            VALUES (?, ?, ?)
        """, name, price, date)

        return redirect("/supplier/menu")

    items = db.execute("SELECT * FROM menu ORDER BY available_date DESC")
    return render_template("supplier_menu.html", items=items)

# ------------------------------
# Supplier View Orders
# ------------------------------
@app.route("/supplier/orders")
def supplier_orders():
    if "supplier_id" not in session:
        return redirect("/supplier/login")

    orders = db.execute("""
        SELECT orders.id, users.username, menu.item_name, menu.price,
               orders.quantity, orders.ordered_at
        FROM orders
        JOIN users ON orders.user_id = users.id
        JOIN menu ON orders.menu_id = menu.id
        ORDER BY orders.ordered_at DESC
    """)

    return render_template("supplier_orders.html", orders=orders)

# ------------------------------
# RUN
# ------------------------------
if __name__ == "__main__":
    app.run(debug=True)
