import sqlite3
from flask import Flask, request, render_template_string, redirect, url_for

app = Flask(__name__)

DATABASE = "courses.db"

# ==========================================
# 1. COURSE INFORMATION
# ==========================================

COURSES = [
    {
        "id": "CS101",
        "name": "Programming Fundamentals",
        "description": "Introduction to programming concepts, variables, loops, and functions.",
        "semester": 1,
        "prerequisites": []
    },
    {
        "id": "CS102",
        "name": "Object Oriented Programming",
        "description": "Classes, objects, inheritance, encapsulation, and polymorphism.",
        "semester": 2,
        "prerequisites": ["CS101"]
    },
    {
        "id": "CS201",
        "name": "Data Structures",
        "description": "Arrays, linked lists, stacks, queues, trees, and graphs.",
        "semester": 3,
        "prerequisites": ["CS102"]
    },
    {
        "id": "CS202",
        "name": "Database Management Systems",
        "description": "Relational database concepts, normalization, SQL, and transactions.",
        "semester": 3,
        "prerequisites": ["CS101"]
    },
    {
        "id": "CS301",
        "name": "Design and Analysis of Algorithms",
        "description": "Algorithm design paradigms, sorting, dynamic programming, and complexity.",
        "semester": 4,
        "prerequisites": ["CS201"]
    },
    {
        "id": "CS302",
        "name": "Software Engineering",
        "description": "SDLC models, agile methodology, testing, and project management.",
        "semester": 4,
        "prerequisites": ["CS102"]
    },
    {
        "id": "CS401",
        "name": "Machine Learning",
        "description": "Supervised and unsupervised learning, regression, and neural networks.",
        "semester": 5,
        "prerequisites": ["CS201", "CS202"]
    },
    {
        "id": "CS402",
        "name": "Web Development",
        "description": "Full-stack frontend and backend web application architecture.",
        "semester": 5,
        "prerequisites": ["CS102", "CS202"]
    },
    {
        "id": "CS403",
        "name": "Artificial Intelligence",
        "description": "Search algorithms, knowledge representation, reasoning, and agents.",
        "semester": 6,
        "prerequisites": ["CS201"]
    },
    {
        "id": "CS404",
        "name": "Cloud Computing",
        "description": "Virtualization, distributed storage, containers, and cloud deployment.",
        "semester": 6,
        "prerequisites": ["CS202"]
    }
]

COURSE_LOOKUP = {course["id"]: course for course in COURSES}


# ==========================================
# 2. DATABASE CONNECTION & INITIALIZATION
# ==========================================

def connect_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def initialize_database():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS courses (
            course_id TEXT PRIMARY KEY,
            course_name TEXT NOT NULL,
            description TEXT NOT NULL,
            semester INTEGER DEFAULT 1
        )
    """)

    columns = [
        row["name"]
        for row in cursor.execute("PRAGMA table_info(courses)").fetchall()
    ]

    if "semester" not in columns:
        cursor.execute("""
            ALTER TABLE courses
            ADD COLUMN semester INTEGER DEFAULT 1
        """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS prerequisites (
            course_id TEXT,
            prerequisite_id TEXT,
            PRIMARY KEY (course_id, prerequisite_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS student_courses (
            student_name TEXT,
            course_id TEXT,
            PRIMARY KEY (student_name, course_id)
        )
    """)

    for course in COURSES:
        cursor.execute("""
            INSERT INTO courses (course_id, course_name, description, semester)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(course_id) DO UPDATE SET
                course_name = excluded.course_name,
                description = excluded.description,
                semester = excluded.semester
        """, (
            course["id"],
            course["name"],
            course["description"],
            course["semester"]
        ))

        for prerequisite in course["prerequisites"]:
            cursor.execute("""
                INSERT OR IGNORE INTO prerequisites (course_id, prerequisite_id)
                VALUES (?, ?)
            """, (course["id"], prerequisite))

    conn.commit()
    conn.close()


# ==========================================
# 3. COURSE & ELIGIBILITY LOGIC
# ==========================================

def get_courses():
    conn = connect_db()
    courses = conn.execute("""
        SELECT * FROM courses ORDER BY semester, course_id
    """).fetchall()

    result = []
    for course in courses:
        prerequisites = conn.execute("""
            SELECT prerequisite_id
            FROM prerequisites
            WHERE course_id = ?
        """, (course["course_id"],)).fetchall()

        result.append({
            "id": course["course_id"],
            "name": course["course_name"],
            "description": course["description"],
            "semester": course["semester"],
            "prerequisites": [row["prerequisite_id"] for row in prerequisites]
        })

    conn.close()
    return result


def get_all_missing_prerequisites(course_id, completed, lookup):
    """Recursively finds direct and indirect missing prerequisites in order."""
    visited = set()
    missing_ordered = []

    def dfs(cid):
        for prereq_id in lookup[cid]["prerequisites"]:
            if prereq_id not in visited:
                visited.add(prereq_id)
                dfs(prereq_id)
                if prereq_id not in completed:
                    missing_ordered.append(lookup[prereq_id])

    dfs(course_id)
    return missing_ordered


def check_all_courses_status(courses, completed):
    """Categorizes all uncompleted courses into eligible vs locked."""
    lookup = {c["id"]: c for c in courses}
    eligible_courses = []
    locked_courses = []

    for course in courses:
        if course["id"] in completed:
            continue

        direct_missing = [
            lookup[p] for p in course["prerequisites"] if p not in completed
        ]

        if not direct_missing:
            eligible_courses.append(course)
        else:
            locked_courses.append({
                "course": course,
                "missing": direct_missing
            })

    return eligible_courses, locked_courses


def check_target_eligibility(course_id, completed, courses):
    lookup = {c["id"]: c for c in courses}
    course = lookup[course_id]

    if course_id in completed:
        return {
            "status": "completed",
            "course": course,
            "direct_missing": [],
            "full_chain_missing": []
        }

    direct_missing = [
        lookup[p] for p in course["prerequisites"] if p not in completed
    ]
    full_chain_missing = get_all_missing_prerequisites(course_id, completed, lookup)

    if not direct_missing:
        return {
            "status": "eligible",
            "course": course,
            "direct_missing": [],
            "full_chain_missing": []
        }

    return {
        "status": "ineligible",
        "course": course,
        "direct_missing": direct_missing,
        "full_chain_missing": full_chain_missing
    }


# ==========================================
# 4. STUDENT PROGRESS PERSISTENCE
# ==========================================

def save_student_progress(name, completed):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        DELETE FROM student_courses
        WHERE student_name = ?
    """, (name.lower(),))

    for course_id in completed:
        cursor.execute("""
            INSERT INTO student_courses (student_name, course_id)
            VALUES (?, ?)
        """, (name.lower(), course_id))

    conn.commit()
    conn.close()


def load_student_progress(name):
    conn = connect_db()
    records = conn.execute("""
        SELECT course_id
        FROM student_courses
        WHERE student_name = ?
    """, (name.lower(),)).fetchall()
    conn.close()
    return {row["course_id"] for row in records}


# ==========================================
# 5. HTML TEMPLATE & STYLING
# ==========================================

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Course Prerequisite Checker</title>
    <style>
        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
            background: #f1f5f9;
            color: #1e293b;
        }

        header {
            background: linear-gradient(135deg, #172554 0%, #1e3a8a 100%);
            color: white;
            padding: 32px 8%;
        }

        header h1 {
            margin: 0 0 6px;
            font-size: 28px;
        }

        header p {
            margin: 0;
            color: #cbd5e1;
        }

        .container {
            max-width: 1150px;
            margin: 30px auto;
            padding: 0 20px;
        }

        .panel {
            background: white;
            padding: 25px;
            border-radius: 12px;
            margin-bottom: 24px;
            box-shadow: 0 3px 12px rgba(0, 0, 0, 0.05);
        }

        h2 {
            color: #172554;
            margin-top: 0;
            margin-bottom: 12px;
        }

        input[type="text"], select {
            width: 100%;
            padding: 12px 14px;
            margin: 8px 0 16px;
            border: 1px solid #cbd5e1;
            border-radius: 8px;
            font-size: 15px;
            background: #fff;
        }

        input[type="text"]:focus, select:focus {
            outline: none;
            border-color: #2563eb;
            box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15);
        }

        .inline-form {
            display: flex;
            gap: 12px;
            align-items: center;
            flex-wrap: wrap;
        }

        .inline-form input[type="text"] {
            flex: 1;
            min-width: 240px;
            margin: 0;
        }

        .toolbar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
            margin-bottom: 20px;
            padding-bottom: 16px;
            border-bottom: 1px solid #e2e8f0;
        }

        .toolbar-group {
            display: flex;
            gap: 10px;
            align-items: center;
            flex-wrap: wrap;
        }

        .toolbar select {
            width: auto;
            margin: 0;
            padding: 9px 14px;
        }

        .course-grid {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 16px;
            width: 100%;
        }

        @media (max-width: 960px) {
            .course-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
        }

        @media (max-width: 620px) {
            .course-grid {
                grid-template-columns: 1fr;
            }
        }

        .course {
            border: 2px solid #e2e8f0;
            border-radius: 10px;
            padding: 18px;
            background: white;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
            transition: border-color 0.2s, background-color 0.2s;
        }

        .course.is-completed {
            border-color: #86efac;
            background: #f0fdf4;
        }

        .course h3 {
            color: #1d4ed8;
            font-size: 16px;
            margin: 0 0 8px;
        }

        .course p {
            font-size: 13px;
            color: #475569;
            line-height: 1.5;
            margin: 8px 0;
        }

        .checkbox-label {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
            color: #1e293b;
            margin-top: 8px;
        }

        .checkbox-label input {
            width: 17px;
            height: 17px;
            accent-color: #16a34a;
            cursor: pointer;
        }

        .prereq {
            background: #f8fafc;
            border: 1px solid #e2e8f0;
            padding: 10px;
            border-radius: 6px;
            font-size: 12px;
            margin-top: 12px;
            color: #334155;
        }

        button, .btn {
            background: #2563eb;
            color: white;
            border: none;
            padding: 12px 20px;
            border-radius: 8px;
            cursor: pointer;
            font-size: 14px;
            font-weight: 600;
            text-decoration: none;
            display: inline-block;
            transition: background 0.2s;
        }

        button:hover, .btn:hover {
            background: #1d4ed8;
        }

        .btn-secondary {
            background: #e2e8f0;
            color: #1e293b;
        }

        .btn-secondary:hover {
            background: #cbd5e1;
        }

        .btn-outline {
            background: white;
            color: #2563eb;
            border: 1px solid #2563eb;
            padding: 8px 14px;
            font-size: 13px;
        }

        .btn-outline:hover {
            background: #eff6ff;
        }

        .success {
            background: #dcfce7;
            color: #166534;
            border: 1px solid #86efac;
            padding: 20px;
            border-radius: 9px;
        }

        .info-box {
            background: #dbeafe;
            color: #1e40af;
            border: 1px solid #93c5fd;
            padding: 20px;
            border-radius: 9px;
        }

        .failure {
            background: #fee2e2;
            color: #991b1b;
            border: 1px solid #fca5a5;
            padding: 20px;
            border-radius: 9px;
        }

        .alert-banner {
            background: #fef3c7;
            color: #92400e;
            border: 1px solid #fcd34d;
            padding: 14px 18px;
            border-radius: 8px;
            margin-bottom: 20px;
            font-size: 14px;
        }

        .muted {
            color: #64748b;
            font-size: 14px;
        }

        .dashboard-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
            gap: 16px;
            margin-bottom: 22px;
        }

        .stat-card {
            background: #f8fafc;
            padding: 20px;
            border-radius: 10px;
            border: 1px solid #e2e8f0;
        }

        .stat-card h3 {
            color: #64748b;
            font-size: 13px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin: 0 0 10px;
        }

        .stat-card .number {
            font-size: 30px;
            font-weight: bold;
            color: #1d4ed8;
        }

        .progress-track {
            width: 100%;
            height: 12px;
            background: #e2e8f0;
            border-radius: 20px;
            overflow: hidden;
            margin-top: 10px;
        }

        .progress-fill {
            height: 100%;
            background: #16a34a;
            border-radius: 20px;
            transition: width 0.3s ease;
        }

        .semester-label {
            display: inline-block;
            background: #dbeafe;
            color: #1d4ed8;
            padding: 4px 10px;
            border-radius: 20px;
            font-size: 12px;
            font-weight: bold;
        }

        .roadmap-grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
        }

        @media (max-width: 768px) {
            .roadmap-grid {
                grid-template-columns: 1fr;
            }
        }

        .roadmap-list {
            list-style: none;
            padding: 0;
            margin: 0;
        }

        .roadmap-list li {
            padding: 12px;
            border: 1px solid #e2e8f0;
            border-radius: 8px;
            margin-bottom: 10px;
            font-size: 14px;
        }

        .badge-ready {
            background: #dcfce7;
            color: #166534;
            padding: 3px 8px;
            border-radius: 6px;
            font-size: 12px;
            font-weight: bold;
            float: right;
        }

        .badge-locked {
            background: #fee2e2;
            color: #991b1b;
            padding: 3px 8px;
            border-radius: 6px;
            font-size: 12px;
            font-weight: bold;
            float: right;
        }

        footer {
            text-align: center;
            padding: 25px;
            color: #64748b;
            font-size: 14px;
        }
    </style>
</head>
<body>

<header>
    <h1>Course Prerequisite Checker</h1>
    <p>Track completed coursework, save academic progress, and verify course eligibility.</p>
</header>

<div class="container">

    {% if error_message %}
    <div class="alert-banner">
        <strong>Notice:</strong> {{ error_message }}
    </div>
    {% endif %}

    <!-- STUDENT DASHBOARD -->
    <div class="panel">
        <h2>Welcome, {{ student_name if student_name else "Student" }}!</h2>
        <p class="muted">Academic progress overview based on selected or saved courses.</p>

        <div class="dashboard-grid">
            <div class="stat-card">
                <h3>Total Courses</h3>
                <div class="number">{{ stats.total }}</div>
            </div>
            <div class="stat-card">
                <h3>Completed</h3>
                <div class="number" style="color: #16a34a;">{{ stats.completed }}</div>
            </div>
            <div class="stat-card">
                <h3>Remaining</h3>
                <div class="number" style="color: #475569;">{{ stats.remaining }}</div>
            </div>
            <div class="stat-card">
                <h3>Eligible Now</h3>
                <div class="number">{{ stats.eligible }}</div>
            </div>
        </div>

        <div style="display: flex; justify-content: space-between; font-size: 14px;">
            <strong>Overall Curriculum Progress</strong>
            <strong>{{ stats.progress }}% Completed</strong>
        </div>
        <div class="progress-track">
            <div class="progress-fill" style="width: {{ stats.progress }}%;"></div>
        </div>
    </div>

    <!-- LOAD EXISTING STUDENT PROGRESS -->
    <div class="panel">
        <h2>1. Load Saved Progress (Optional)</h2>
        <p class="muted">Returning student? Enter your name to load your previously saved courses.</p>
        <form method="GET" action="/" class="inline-form">
            <input
                type="text"
                name="student_name"
                placeholder="Enter student name to load..."
                value="{{ student_name }}"
                required
            >
            <button type="submit" class="btn-secondary">Load Progress</button>
        </form>
    </div>

    <!-- MAIN FORM: SAVE PROGRESS & CHECK TARGET COURSE -->
    <form method="POST" action="/">
        <div class="panel">
            <h2>2. Student Information & Completed Courses</h2>

            <label for="student_name_post"><strong>Student Name *</strong></label>
            <input
                id="student_name_post"
                type="text"
                name="student_name"
                placeholder="Enter your full name"
                value="{{ student_name }}"
                required
            >

            <div class="toolbar">
                <div class="toolbar-group">
                    <label for="semesterFilter"><strong>Filter by Semester:</strong></label>
                    <select id="semesterFilter" onchange="filterCourses()">
                        <option value="all">All Semesters</option>
                        {% for sem in range(1, 7) %}
                        <option value="{{ sem }}">Semester {{ sem }}</option>
                        {% endfor %}
                    </select>
                </div>

                <div class="toolbar-group">
                    <button type="button" class="btn-outline" onclick="toggleAllVisible(true)">Select Visible</button>
                    <button type="button" class="btn-outline" onclick="toggleAllVisible(false)">Clear All</button>
                </div>
            </div>

            <div class="course-grid">
                {% for course in courses %}
                <div class="course {% if course.id in completed %}is-completed{% endif %}" data-semester="{{ course.semester }}">
                    <div>
                        <span class="semester-label">Semester {{ course.semester }}</span>
                        <h3 style="margin-top: 10px;">{{ course.id }} - {{ course.name }}</h3>
                        <p>{{ course.description }}</p>
                    </div>

                    <div>
                        <label class="checkbox-label">
                            <input
                                type="checkbox"
                                name="completed"
                                value="{{ course.id }}"
                                onchange="updateCardStyle(this)"
                                {% if course.id in completed %}checked{% endif %}
                            >
                            Completed
                        </label>

                        <div class="prereq">
                            <strong>Prerequisites:</strong>
                            {% if course.prerequisites %}
                                {{ course.prerequisites | join(", ") }}
                            {% else %}
                                None
                            {% endif %}
                        </div>
                    </div>
                </div>
                {% endfor %}
            </div>
        </div>

        <div class="panel">
            <h2>3. Check Specific Course Eligibility</h2>
            <label for="target_course"><strong>Select the course you want to enroll in:</strong></label>
            <select id="target_course" name="target_course" required>
                <option value="">-- Select Target Course --</option>
                {% for course in courses %}
                <option value="{{ course.id }}" {% if target == course.id %}selected{% endif %}>
                    {{ course.id }} - {{ course.name }} (Semester {{ course.semester }})
                </option>
                {% endfor %}
            </select>

            <button type="submit">Save Progress & Check Eligibility</button>
        </div>
    </form>

    <!-- SPECIFIC TARGET COURSE RESULT -->
    {% if result %}
    <div class="panel">
        <h2>Eligibility Result for {{ result.course.id }} - {{ result.course.name }}</h2>

        {% if result.status == "completed" %}
            <div class="info-box">
                <h3>✓ Already Completed</h3>
                <p><strong>{{ student_name }}</strong> has already completed <strong>{{ result.course.id }} - {{ result.course.name }}</strong>.</p>
            </div>

        {% elif result.status == "eligible" %}
            <div class="success">
                <h3>✓ Eligible to Enroll!</h3>
                <p>
                    Congratulations <strong>{{ student_name }}</strong>! You have satisfied all prerequisites
                    for <strong>{{ result.course.id }} - {{ result.course.name }}</strong>.
                </p>
            </div>

        {% else %}
            <div class="failure">
                <h3>✗ Not Eligible Yet</h3>
                <p><strong>Immediate missing prerequisite(s):</strong></p>
                <ul>
                    {% for course in result.direct_missing %}
                    <li><strong>{{ course.id }}</strong> - {{ course.name }} (Semester {{ course.semester }})</li>
                    {% endfor %}
                </ul>

                {% if result.full_chain_missing | length > result.direct_missing | length %}
                <p style="margin-top: 14px;"><strong>Full required course sequence needed before enrolling:</strong></p>
                <ol>
                    {% for course in result.full_chain_missing %}
                    <li><strong>{{ course.id }}</strong> - {{ course.name }} (Semester {{ course.semester }})</li>
                    {% endfor %}
                </ol>
                {% endif %}
            </div>
        {% endif %}
    </div>
    {% endif %}

    <!-- AUTOMATIC ELIGIBILITY OVERVIEW -->
    <div class="panel">
        <h2>Course Availability Overview</h2>
        <p class="muted">Live breakdown of courses you can take next versus courses still locked.</p>

        <div class="roadmap-grid">
            <div>
                <h3 style="color: #16a34a;">Eligible Next Courses ({{ eligible_list | length }})</h3>
                {% if eligible_list %}
                <ul class="roadmap-list">
                    {% for course in eligible_list %}
                    <li>
                        <span class="badge-ready">Ready</span>
                        <strong>{{ course.id }} - {{ course.name }}</strong><br>
                        <span class="muted">Semester {{ course.semester }}</span>
                    </li>
                    {% endfor %}
                </ul>
                {% else %}
                <p class="muted">All courses completed!</p>
                {% endif %}
            </div>

            <div>
                <h3 style="color: #dc2626;">Locked Courses ({{ locked_list | length }})</h3>
                {% if locked_list %}
                <ul class="roadmap-list">
                    {% for item in locked_list %}
                    <li>
                        <span class="badge-locked">Locked</span>
                        <strong>{{ item.course.id }} - {{ item.course.name }}</strong><br>
                        <span class="muted">
                            Needs:
                            {% for m in item.missing %}
                                {{ m.id }}{% if not loop.last %}, {% endif %}
                            {% endfor %}
                        </span>
                    </li>
                    {% endfor %}
                </ul>
                {% else %}
                <p class="muted">No locked courses remaining.</p>
                {% endif %}
            </div>
        </div>
    </div>

</div>

<footer>
    Course Prerequisite Checker | Python Flask & SQLite Project
</footer>

<script>
function filterCourses() {
    const selectedSemester = document.getElementById("semesterFilter").value;
    const courseCards = document.querySelectorAll(".course");

    courseCards.forEach(function(card) {
        const courseSemester = card.dataset.semester;
        if (selectedSemester === "all" || courseSemester === selectedSemester) {
            card.style.display = "flex";
        } else {
            card.style.display = "none";
        }
    });
}

function updateCardStyle(checkbox) {
    const card = checkbox.closest(".course");
    if (checkbox.checked) {
        card.classList.add("is-completed");
    } else {
        card.classList.remove("is-completed");
    }
}

function toggleAllVisible(checkState) {
    const courseCards = document.querySelectorAll(".course");
    courseCards.forEach(function(card) {
        if (checkState) {
            if (card.style.display !== "none") {
                const cb = card.querySelector('input[type="checkbox"]');
                cb.checked = true;
                updateCardStyle(cb);
            }
        } else {
            const cb = card.querySelector('input[type="checkbox"]');
            cb.checked = false;
            updateCardStyle(cb);
        }
    });
}
</script>

</body>
</html>
"""


# ==========================================
# 6. ROUTES
# ==========================================

@app.route("/", methods=["GET", "POST"])
def home():
    courses = get_courses()
    valid_ids = {c["id"] for c in courses}

    student_name = ""
    completed = set()
    target = ""
    result = None
    error_message = None

    if request.method == "POST":
        student_name = request.form.get("student_name", "").strip()
        target = request.form.get("target_course", "").strip()

        raw_completed = set(request.form.getlist("completed"))
        completed = raw_completed.intersection(valid_ids)

        if not student_name:
            error_message = "Please enter your student name."
        elif target not in valid_ids:
            error_message = "Please select a valid target course."
        else:
            save_student_progress(student_name, completed)
            result = check_target_eligibility(target, completed, courses)

    else:
        student_name = request.args.get("student_name", "").strip()
        if student_name:
            completed = load_student_progress(student_name)
            if not completed:
                error_message = f"No saved courses found for '{student_name}'. Select your completed courses below to save."

    eligible_list, locked_list = check_all_courses_status(courses, completed)

    total_courses = len(courses)
    completed_count = len(completed)
    remaining_count = total_courses - completed_count
    progress = round((completed_count / total_courses) * 100) if total_courses > 0 else 0

    stats = {
        "total": total_courses,
        "completed": completed_count,
        "remaining": remaining_count,
        "eligible": len(eligible_list),
        "progress": progress
    }

    return render_template_string(
        HTML,
        courses=courses,
        student_name=student_name,
        completed=completed,
        target=target,
        result=result,
        stats=stats,
        eligible_list=eligible_list,
        locked_list=locked_list,
        error_message=error_message
    )


# ==========================================
# 7. START APPLICATION
# ==========================================

if __name__ == "__main__":
    initialize_database()
    print("=========================================")
    print("Course Prerequisite Checker Running")
    print("Open http://127.0.0.1:5000 in your browser")
    print("=========================================")
    app.run(debug=True)