from flask import Flask, render_template, request, redirect, session, flash, url_for
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import uuid

app = Flask(__name__)
app.secret_key = "parking_secret_key_123"

# ==========================================================
# DATABASE CONFIGURATION (MySQL)
# ==========================================================
app.config['SQLALCHEMY_DATABASE_URI'] = 'mysql+mysqlconnector://root@localhost/parking_system'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


# ==========================================================
# DATABASE MODELS
# ==========================================================
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    fullname = db.Column(db.String(100))
    username = db.Column(db.String(50), unique=True)
    email = db.Column(db.String(100), unique=True)
    password = db.Column(db.String(100))
    category = db.Column(db.String(20))


class Ticket(db.Model):
    __tablename__ = 'tickets'
    id = db.Column(db.Integer, primary_key=True)
    transaction_no = db.Column(db.String(20))
    username = db.Column(db.String(50))
    plate_number = db.Column(db.String(20))
    vehicle_type = db.Column(db.String(20))
    slot = db.Column(db.Integer)
    entry_time = db.Column(db.DateTime, default=datetime.now)
    exit_time = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), default="Not Paid")
    total_paid = db.Column(db.Float, default=0.0)
    booking_date = db.Column(db.String(50), nullable=True)
    planned_in = db.Column(db.String(50), nullable=True)
    planned_out = db.Column(db.String(50), nullable=True)
    discount_type = db.Column(db.String(20), nullable=True, default="none")


# Initialize Database
with app.app_context():
    db.create_all()
    if not User.query.filter_by(username="admin").first():
        admin = User(fullname="Administrator", username="admin", password="admin123", email="admin@gmail.com",
                     category="Admin")
        staff = User(fullname="Official Staff", username="staff", password="staff123", email="staff@gmail.com",
                     category="Staff")
        db.session.add_all([admin, staff])
        db.session.commit()


# ==========================================================
# AUTHENTICATION
# ==========================================================
@app.route("/")
def landing():
    return redirect(url_for('login'))


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email").strip().lower()
        password = request.form.get("password")
        user = User.query.filter_by(email=email, password=password).first()
        if user:
            session["username"] = user.username
            session["category"] = user.category
            return redirect(url_for(
                "admin_home" if user.category == "Admin" else "staff_home" if user.category == "Staff" else "user_home"))
        flash("Invalid email or password!", "danger")
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email")
        if User.query.filter_by(email=email).first():
            flash("Email already exists!", "danger")
            return redirect(url_for("register"))
        new_user = User(fullname=request.form.get("fullname"), username=request.form.get("username"), email=email,
                        password=request.form.get("password"), category="User")
        db.session.add(new_user)
        db.session.commit()
        flash("Registration successful!", "success")
        return redirect(url_for("login"))
    return render_template("register.html")


# --- UPDATED FORGOT PASSWORD ROUTE FOR DEMO ---
@app.route("/forgot_password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email").strip().lower()
        user = User.query.filter_by(email=email).first()

        if user:
            # INSTANT RESET: Updates DB directly for demo purposes
            user.password = "123456"
            db.session.commit()
            flash("Demo Mode: Password has been reset to 123456", "success")
        else:
            flash("Email not found in our records.", "danger")

        return redirect(url_for("forgot_password"))

    return render_template("forgot_password.html")


# ----------------------------------------------

# ==========================================================
# STAFF & USER WORKFLOWS
# ==========================================================
@app.route("/staff_home")
def staff_home():
    if "username" not in session: return redirect(url_for("login"))
    active = Ticket.query.filter_by(exit_time=None).all()
    return render_template("staff_home.html", avail_car=10 - len([t for t in active if t.vehicle_type == 'car']),
                           avail_moto=10 - len([t for t in active if t.vehicle_type == 'motorcycle']),
                           total_tix=Ticket.query.count(), datetime=datetime)


@app.route("/user_home")
def user_home():
    if "username" not in session: return redirect(url_for("login"))
    return render_template("user_home.html")


@app.route("/ticketing_stafforig", methods=["GET", "POST"])
def ticketing_stafforig():
    if "username" not in session: return redirect(url_for("login"))
    if request.method == "POST":
        v_type = request.form.get("vehicle_type")
        active = Ticket.query.filter_by(vehicle_type=v_type, exit_time=None).all()
        if len(active) >= 10:
            flash("No slots available!", "danger")
            return redirect(url_for("staff_home"))
        occupied_slots = [t.slot for t in active]
        slot_idx = next(i for i in range(1, 11) if i not in occupied_slots)
        txn_id = f"TXN-{str(uuid.uuid4()).upper()[:6]}"
        new_t = Ticket(transaction_no=txn_id, username=session["username"], plate_number=request.form["plate"],
                       vehicle_type=v_type, slot=slot_idx, status="Not Paid",
                       discount_type=request.form.get("discount_type", "none"))
        db.session.add(new_t)
        db.session.commit()
        return redirect(url_for("ticket", ticket_id=new_t.id))
    return render_template("ticketing_stafforig.html")


@app.route("/ticketing_staff", methods=["GET", "POST"])
def ticketing_staff():
    if "username" not in session: return redirect(url_for("login"))
    if request.method == "POST":
        txn_id = f"TXN-{str(uuid.uuid4()).upper()[:6]}"
        new_t = Ticket(transaction_no=txn_id, username=session["username"], plate_number=request.form["plate"],
                       vehicle_type=request.form.get("vehicle_type"), slot=int(request.form.get("manual_slot") or 1),
                       booking_date=request.form.get("booking_date"), planned_in=request.form.get("time_in"),
                       planned_out=request.form.get("time_out"))
        db.session.add(new_t)
        db.session.commit()
        return redirect(url_for("ticket", ticket_id=new_t.id))
    data = {"plate": request.args.get('plate', ''), "pre_type": request.args.get('pre_type', 'car'),
            "pre_slot": request.args.get('pre_slot', ''), "b_date": request.args.get('b_date', ''),
            "t_in": request.args.get('t_in', ''), "t_out": request.args.get('t_out', '')}
    return render_template("ticketing_staff.html", **data)


# ==========================================================
# ADVANCED SIMULATED PAYMENTS (The New Interaction Logic)
# ==========================================================
@app.route("/transaction", methods=["GET", "POST"])
def transaction_page():
    if "username" not in session: return redirect(url_for("login"))
    search_query = request.args.get('search', '').strip().upper()
    ticket_data = Ticket.query.filter_by(transaction_no=search_query).first()
    balance = max(0, 25.0 - (ticket_data.total_paid if ticket_data else 0))
    return render_template("transaction.html", ticket=ticket_data, balance=balance, search_query=search_query)


@app.route("/process_payment", methods=["POST"])
def process_payment():
    txn_input = request.form.get("transaction_no").strip().upper()
    method = request.form.get("method")
    ticket_data = Ticket.query.filter_by(transaction_no=txn_input).first()

    if not ticket_data:
        flash("Transaction not found!", "danger")
        return redirect(url_for("transaction_page"))

    if method == "cash":
        ticket_data.total_paid = 25.0
        ticket_data.status = "Fully Paid"
        db.session.commit()
        flash(f"Cash Payment for {txn_input} confirmed!", "success")
        return redirect(url_for("transaction_page", search=txn_input))

    elif method == "online":
        return redirect(url_for("gcash_simulate", ticket_id=ticket_data.id))

    return redirect(url_for("transaction_page", search=txn_input))


@app.route("/gcash_simulate/<int:ticket_id>", methods=["GET", "POST"])
def gcash_simulate(ticket_id):
    t_data = Ticket.query.get(ticket_id)
    if not t_data: return redirect(url_for("transaction_page"))

    if request.method == "POST":
        gcash_no = request.form.get("gcash_number")
        t_data.total_paid = 25.0
        t_data.status = "Fully Paid"
        db.session.commit()
        flash(f"GCash Payment via {gcash_no} Successful!", "success")
        return redirect(url_for("transaction_page", search=t_data.transaction_no))

    return render_template("gcash_payment.html", ticket=t_data)


# ==========================================================
# SYSTEM UTILITIES (Original Functions + Reset Logic)
# ==========================================================

@app.route("/reset_all")
def reset_all_payments():
    if session.get("category") != "Admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("login"))

    # Bulk update all tickets back to unpaid status
    Ticket.query.update({
        Ticket.status: "Not Paid",
        Ticket.total_paid: 0.0
    })
    db.session.commit()

    flash("DATABASE RESET: All payment records cleared.", "warning")
    return redirect(url_for("admin_home"))


@app.route("/customer_data")
def customer_data():
    if "username" not in session: return redirect(url_for("login"))
    search = request.args.get('search', '').strip().upper()
    query = Ticket.query
    if search: query = query.filter((Ticket.plate_number.contains(search)) | (Ticket.transaction_no.contains(search)))
    tickets_list = query.order_by(Ticket.id.desc()).all()
    return render_template("customer_data.html", tickets=tickets_list, income=sum(t.total_paid for t in tickets_list),
                           datetime=datetime)


@app.route("/dashboard")
def admin_dashboard():
    if session.get("category") != "Admin": return redirect(url_for("login"))
    all_tix = Ticket.query.all()
    active_v = Ticket.query.filter_by(exit_time=None).all()
    return render_template("dashboard.html", total=len(all_tix), active=len(active_v),
                           income=sum(t.total_paid for t in all_tix),
                           car_count=len([t for t in active_v if t.vehicle_type == 'car']),
                           moto_count=len([t for t in active_v if t.vehicle_type == 'motorcycle']),
                           recent=all_tix[::-1])


@app.route("/delete_ticket/<int:ticket_id>")
def delete_ticket(ticket_id):
    if session.get("category") != "Admin": return redirect(url_for("customer_data"))
    t_data = Ticket.query.get(ticket_id)
    if t_data: db.session.delete(t_data); db.session.commit()
    return redirect(url_for("customer_data"))


@app.route("/check_slot_status")
def check_slot_status():
    if "username" not in session: return redirect(url_for("login"))
    slot, v_type = request.args.get('slot'), request.args.get('type')
    occupied = Ticket.query.filter_by(slot=slot, vehicle_type=v_type, exit_time=None).first()
    return redirect(url_for('ticket', ticket_id=occupied.id) if occupied else url_for('ticketing_staff', pre_slot=slot,
                                                                                      pre_type=v_type))


@app.route("/user_status")
def user_status():
    if "username" not in session: return redirect(url_for("login"))
    user_ticket = Ticket.query.filter_by(username=session["username"], exit_time=None).order_by(
        Ticket.id.desc()).first()
    if not user_ticket: return redirect(url_for("user_home"))
    start_seconds = int((datetime.now() - user_ticket.entry_time).total_seconds())
    return render_template("space_status.html", ticket=user_ticket, start_seconds=start_seconds)


@app.route("/active_slots_user")
def active_slots_user():
    if "username" not in session: return redirect(url_for("login"))
    active = Ticket.query.filter_by(exit_time=None).all()
    cars, motos = [False] * 10, [False] * 10
    for t in active:
        if t.vehicle_type == 'car' and 1 <= t.slot <= 10: cars[t.slot - 1] = True
        if t.vehicle_type == 'motorcycle' and 1 <= t.slot <= 10: motos[t.slot - 1] = True
    return render_template("active_slots_user.html", car_slots=cars, motorcycle_slots=motos,
                           filter_type=request.args.get('filter_type', 'all'), range=range)


@app.route("/exit_vehicle/<int:ticket_id>")
def exit_vehicle(ticket_id):
    t_data = Ticket.query.get(ticket_id)
    if t_data and not t_data.exit_time:
        t_data.exit_time = datetime.now()
        db.session.commit()
    return redirect(url_for("staff_home" if session.get('category') == 'Staff' else "admin_home"))


@app.route("/ticket/<int:ticket_id>")
def ticket(ticket_id):
    t_data = Ticket.query.get(ticket_id)
    return render_template("ticketing.html", ticket=t_data) if t_data else redirect(url_for("landing"))


@app.route("/admin_home")
def admin_home():
    if session.get("category") != "Admin": return redirect(url_for("login"))
    return render_template("admin_home.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True)