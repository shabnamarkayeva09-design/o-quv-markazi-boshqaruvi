import sqlite3
from datetime import date


class CourseManager:
    def __init__(self, db_name: str = "learning_center.db"):
        self.conn = sqlite3.connect(db_name)
        self.conn.execute("PRAGMA foreign_keys = ON;")
        self._create_tables()

    def _create_tables(self) -> None:
        with self.conn:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS courses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL UNIQUE,
                    duration_months INTEGER NOT NULL CHECK(duration_months > 0),
                    monthly_fee REAL NOT NULL CHECK(monthly_fee >= 0),
                    max_students INTEGER NOT NULL CHECK(max_students > 0)
                );

                CREATE TABLE IF NOT EXISTS students (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    full_name TEXT NOT NULL,
                    phone TEXT NOT NULL UNIQUE,
                    joined_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS enrollments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_id INTEGER NOT NULL,
                    course_id INTEGER NOT NULL,
                    enrolled_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active'
                        CHECK(status IN ('active', 'completed', 'cancelled')),
                    UNIQUE(student_id, course_id),
                    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS payments (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    enrollment_id INTEGER NOT NULL,
                    amount REAL NOT NULL CHECK(amount > 0),
                    paid_at TEXT NOT NULL,
                    FOREIGN KEY (enrollment_id) REFERENCES enrollments(id) ON DELETE CASCADE
                );
                """
            )

    def add_course(
        self, title: str, duration_months: int, monthly_fee: float, max_students: int
    ) -> int:
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO courses (title, duration_months, monthly_fee, max_students)
                VALUES (?, ?, ?, ?)
                """,
                (title.strip(), duration_months, monthly_fee, max_students),
            )
            return cur.lastrowid

    def add_student(self, full_name: str, phone: str) -> int:
        today = date.today().isoformat()
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO students (full_name, phone, joined_at)
                VALUES (?, ?, ?)
                """,
                (full_name.strip(), phone.strip(), today),
            )
            return cur.lastrowid

    def enroll_student(self, student_id: int, course_id: int) -> int:
        # Kurs sig'imini tekshirish
        course = self.conn.execute(
            "SELECT max_students FROM courses WHERE id = ?", (course_id,)
        ).fetchone()
        if not course:
            raise ValueError("Bunday kurs topilmadi.")

        active_count = self.conn.execute(
            """
            SELECT COUNT(*) FROM enrollments
            WHERE course_id = ? AND status = 'active'
            """,
            (course_id,),
        ).fetchone()[0]

        if active_count >= course[0]:
            raise ValueError("Kursda bo'sh o'rin qolmagan.")

        today = date.today().isoformat()
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO enrollments (student_id, course_id, enrolled_at, status)
                VALUES (?, ?, ?, 'active')
                """,
                (student_id, course_id, today),
            )
            return cur.lastrowid

    def record_payment(self, enrollment_id: int, amount: float) -> int:
        exists = self.conn.execute(
            "SELECT 1 FROM enrollments WHERE id = ?", (enrollment_id,)
        ).fetchone()
        if not exists:
            raise ValueError("Ro'yxatga olish yozuvi topilmadi.")

        today = date.today().isoformat()
        with self.conn:
            cur = self.conn.execute(
                """
                INSERT INTO payments (enrollment_id, amount, paid_at)
                VALUES (?, ?, ?)
                """,
                (enrollment_id, amount, today),
            )
            return cur.lastrowid

    def course_roster(self, course_id: int) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT
                e.id AS enrollment_id,
                s.full_name,
                s.phone,
                e.status,
                COALESCE(SUM(p.amount), 0) AS total_paid
            FROM enrollments e
            JOIN students s ON s.id = e.student_id
            LEFT JOIN payments p ON p.enrollment_id = e.id
            WHERE e.course_id = ?
            GROUP BY e.id, s.full_name, s.phone, e.status
            ORDER BY s.full_name
            """,
            (course_id,),
        ).fetchall()

        return [
            {
                "enrollment_id": r[0],
                "full_name": r[1],
                "phone": r[2],
                "status": r[3],
                "total_paid": r[4],
            }
            for r in rows
        ]

    def close(self) -> None:
        self.conn.close()


if __name__ == "__main__":
    cm = CourseManager()
    try:
        python_course_id = cm.add_course(
            title="Python Backend",
            duration_months=6,
            monthly_fee=800_000,
            max_students=20,
        )
        s1 = cm.add_student("Aziza Karimova", "+998901234567")
        s2 = cm.add_student("Javohir Toshev", "+998917654321")

        enr1 = cm.enroll_student(s1, python_course_id)
        cm.enroll_student(s2, python_course_id)
        cm.record_payment(enr1, 800_000)

        for item in cm.course_roster(python_course_id):
            print(item)
    finally:
        cm.close()