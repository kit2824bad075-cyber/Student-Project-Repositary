from functools import wraps

from flask import Flask, redirect, render_template, request, session, url_for
import pandas as pd
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = "project-atlas-development-key"

USERS = {}
LOGIN_ROLES = {
    "student": "Student",
    "faculty": "Faculty member",
    "hod": "Head of Department",
}

PROJECTS = [
    {"title": "Campus Companion", "description": "A student services portal.", "department": "Computer Science", "year": 2025, "technologies": "Python, Flask, SQL", "domain": "Web Development"},
    {"title": "VisionGuard", "description": "Computer vision for campus safety.", "department": "Artificial Intelligence", "year": 2025, "technologies": "Python, TensorFlow, OpenCV", "domain": "AI & ML"},
    {"title": "Smart Irrigation", "description": "IoT-based irrigation monitoring.", "department": "Electronics", "year": 2024, "technologies": "Arduino, Python, IoT", "domain": "IoT"},
    {"title": "PhishShield", "description": "A machine learning phishing detector.", "department": "Computer Science", "year": 2024, "technologies": "Python, Scikit-learn", "domain": "Cybersecurity"},
    {"title": "Retail Forecast", "description": "Demand forecasting for local stores.", "department": "Data Science", "year": 2025, "technologies": "Python, Pandas, Matplotlib", "domain": "Data Analytics"},
    {"title": "NLP Study Buddy", "description": "Question answering for revision notes.", "department": "Artificial Intelligence", "year": 2025, "technologies": "Python, NLP, Flask", "domain": "AI & ML"},
    {"title": "HealthTrack", "description": "A responsive wellness tracker.", "department": "Information Technology", "year": 2023, "technologies": "JavaScript, HTML, CSS", "domain": "Web Development"},
    {"title": "Air Quality Monitor", "description": "Live air quality readings.", "department": "Electronics", "year": 2023, "technologies": "Arduino, IoT, JavaScript", "domain": "IoT"},
    {"title": "Image Classifier", "description": "Classifies recyclable materials.", "department": "Data Science", "year": 2024, "technologies": "Python, TensorFlow, OpenCV", "domain": "AI & ML"},
    {"title": "Library Network", "description": "Digital lending and discovery.", "department": "Information Technology", "year": 2024, "technologies": "Java, SQL, HTML", "domain": "Web Development"},
    {"title": "Dashboard for Farmers", "description": "Visual crop insights for farmers.", "department": "Data Science", "year": 2025, "technologies": "Python, Pandas, Plotly", "domain": "Data Analytics"},
    {"title": "Secure Login Lab", "description": "Security patterns for student apps.", "department": "Computer Science", "year": 2023, "technologies": "Python, Flask, SQL", "domain": "Cybersecurity"},
]


def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_email" not in session:
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped_view


def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped_view(*args, **kwargs):
            if session.get("user_role") != role:
                return "Faculty access required.", 403
            return view(*args, **kwargs)

        return wrapped_view

    return decorator


def analytics(projects):
    frame = pd.DataFrame(projects)
    if frame.empty:
        return {"total": 0, "domains": {}, "departments": {}, "years": {}, "technologies": {}, "matrix": {}, "trending": [], "emerging": []}
    technologies = frame["technologies"].str.split(", ").explode().value_counts().head(8).to_dict()
    domains = frame["domain"].value_counts().to_dict()
    departments = frame["department"].value_counts().to_dict()
    years = {str(year): count for year, count in frame["year"].value_counts().sort_index().to_dict().items()}
    matrix = frame.pivot_table(index="department", columns="domain", values="title", aggfunc="count", fill_value=0).to_dict()
    domain_scores = frame.groupby("domain")["year"].mean().sort_values(ascending=False)
    trending = list(domains.keys())[:3]
    emerging = [domain for domain in domain_scores.index if domains[domain] <= 2]
    return {"total": len(frame), "domains": domains, "departments": departments, "years": years, "technologies": technologies, "matrix": matrix, "trending": trending, "emerging": emerging}


@app.route("/")
def home():
    return render_template("index.html", project_count=len(PROJECTS))


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", stats=analytics(PROJECTS))


@app.route("/projects")
@login_required
def projects():
    query = request.args.get("q", "").strip().lower()
    department = request.args.get("department", "")
    domain = request.args.get("domain", "")
    filtered = [project for project in PROJECTS if (not query or query in project["title"].lower() or query in project["description"].lower()) and (not department or project["department"] == department) and (not domain or project["domain"] == domain)]
    return render_template("projects.html", projects=filtered, query=query, departments=sorted({p["department"] for p in PROJECTS}), domains=sorted({p["domain"] for p in PROJECTS}), selected_department=department, selected_domain=domain)


@app.route("/upload", methods=["GET", "POST"])
@login_required
@role_required("faculty")
def upload():
    if request.method == "POST":
        year_value = request.form.get("year", "2025").strip()
        try:
            year = int(year_value)
        except ValueError:
            return "Year must be a valid number.", 400

        PROJECTS.append({key: request.form.get(key, "").strip() for key in ("title", "description", "department", "technologies", "domain")} | {"year": year})
        return redirect(url_for("dashboard"))
    return render_template("upload.html")


@app.route("/login", methods=["GET"])
def login():
    return render_template("login.html", login_role="student", roles=LOGIN_ROLES)


@app.route("/login/<role>", methods=["GET", "POST"])
def role_login(role):
    if role not in LOGIN_ROLES:
        return "Login role not found.", 404
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = USERS.get(email)
        if not user or user["role"] != role or not check_password_hash(user["password"], password):
            return render_template("login.html", error=f"Invalid {LOGIN_ROLES[role].lower()} email or password.", login_role=role, roles=LOGIN_ROLES), 401
        session["user_email"] = email
        session["user_name"] = user["name"]
        session["user_role"] = user["role"]
        destination = request.args.get("next") or url_for("dashboard")
        return redirect(destination)
    return render_template("login.html", login_role=role, roles=LOGIN_ROLES)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "student")
        if not name or not email or len(password) < 6 or role not in LOGIN_ROLES:
            return render_template("register.html", error="Enter all fields and a password with at least 6 characters."), 400
        if email in USERS:
            return render_template("register.html", error="An account with that email already exists."), 409
        USERS[email] = {"name": name, "password": generate_password_hash(password), "role": role}
        return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(debug=True)