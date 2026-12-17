# Mapping Many-to-Many Relationships with Junction Tables

A student can enroll in many courses, and a course can have many students. If we only create two tables `students` and `courses`, where do we place the enrollment relationship? Putting `course_id` in the students table conveniently represents only **one** course per person; putting `student_id` in the courses table represents only **one** student per course. Storing a comma-separated list of IDs in a single column may look convenient, but makes querying, foreign key checking, duplicate prevention, and updating difficult.

In the relational model, the standard design for representing a **many-to-many (M:N)** relationship is creating a **junction table**: each row in this table records *one pair of entities participating in the relationship*. A junction table is also called an *associative table*, *bridge table*, or, when the relationship carries multiple attributes and its own meaning, an *associative entity*.

This lesson belongs to the **Relational Design** chapter of **DATABASE_FUNDAMENTALS**. We will move from business requirements and ER diagrams to tables, keys, integrity constraints, and SQL queries; then examine normalization, transactions, concurrent access, indexes, and trade-offs in database connectivity and operations. The practical SQL snippets use **PostgreSQL**. M:N principles apply across relational DBMSs, though syntax for table creation, indexes, UPSERT, and error codes may vary.

## 1. Recognizing Many-to-Many Relationships from Business Rules

**Cardinality** describes how many entities on one side can relate to a single entity on the other side.

In the student–course example:

- For **one student**, there can be **many courses** they have enrolled in.
- For **one course**, there can be **many students** enrolled.
- A newly registered student may have **not enrolled in any course yet**.
- A new course may have **no students yet**.

Conceptual notation:

```text
STUDENT (0..N)  <---- enrolls in ---->  (0..N) COURSE
```

Here `0..N` allows each side to participate in zero to many links. **M:N does not automatically mean every student must take at least one course, or every course must have at least one student.** Minimum bounds of 0 or 1 must be determined separately per business rules.

### 1.1. Distinguishing 1:1, 1:N, and M:N

| Relationship Type | Example | Condition to Recognize | Common Relational Mapping |
| --- | --- | --- | --- |
| **1:1** | Each profile has at most one dedicated config | One side links to at most one of the other side and vice versa | Foreign key with `UNIQUE` or shared primary key, per optionality |
| **1:N** | A customer has many orders; each order belongs to one customer | Each child record points to only one parent record | FK column in the N-side table |
| **M:N** | A student takes many courses; each course has many students | Both sides can connect to multiple records on the other side | **Junction table** carrying at least two foreign keys |

The crucial question is **"at most how many other objects can one object relate to?"**, not how many records happen to exist today. A class having only one student today does not make the relationship 1:1 if requirements allow multiple students tomorrow.

### 1.2. M:N Examples Beyond Student–Course

- **Products – categories:** one product can belong to multiple categories; one category contains many products.
- **Users – roles:** one user can hold multiple roles; one role is granted to many users.
- **Authors – books:** one book can have multiple authors; one author writes multiple books.
- **Doctors – shifts:** one doctor works many shifts; one shift can have multiple doctors.
- **Employees – projects:** an employee participates in multiple projects; a project has multiple employees.

You can use tables such as `product_categories`, `user_roles`, `book_authors`, or `project_members`. The common pattern is that **each junction row represents one specific link**, while the objects on both sides keep their own tables.

## 2. A Junction Table Turns One M:N into Two 1:N Relationships

From an M:N link between `students` and `courses`, create a third table `enrollments`:

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "enrolls via"
    COURSES ||--o{ ENROLLMENTS : "is enrolled via"
    STUDENTS {
        bigint student_id PK
        string full_name
        string email
    }
    COURSES {
        bigint course_id PK
        string course_code
        string course_title
    }
    ENROLLMENTS {
        bigint student_id PK
        bigint course_id PK
        datetime enrolled_at
        string status
        decimal grade_percent
    }
```

In the diagram, `student_id` and `course_id` in `ENROLLMENTS` together form a **composite primary key**. Each column is simultaneously a **foreign key (FK)** referencing its corresponding table. Marking both attributes as `PK` in the diagram means *the two columns combine into one key*, not that each column individually is an independent primary key.

Another view:

```text
students
student_id | full_name
-----------+----------
1          | An
2          | Bình
3          | Chi

courses
course_id | course_title
----------+------------------
10        | SQL cơ bản
20        | Mô hình dữ liệu
30        | Giao dịch và khóa
40        | Chỉ mục cơ sở dữ liệu

enrollments
student_id | course_id | status
-----------+-----------+----------
1          | 10        | active
1          | 20        | completed
2          | 10        | completed
2          | 30        | active
```

This represents:

- An takes courses 10 and 20.
- Bình takes courses 10 and 30.
- Chi is currently enrolled in no courses.
- Course 40 currently has no students.
- Course 10 has both An and Bình.

**There is no need to copy student names or course titles into each enrollment row**. Those names have their own source of truth and can be fetched via `JOIN` when reading. The junction table only needs to record the link identifiers and attributes *belonging to that relationship itself*.

### 2.1. What Does One Junction Row Mean?

Row `(student_id = 1, course_id = 10)` means: **student 1 has an enrollment relationship with course 10** under the model being examined.

Two independent foreign keys protect two facts:

1. Student 1 must exist in `students`.
2. Course 10 must exist in `courses`.

The composite primary key protects a third fact: **no two junction rows can duplicate the exact same student–course pair**.

However, the primary key does not automatically check whether the student meets prerequisites, whether seats remain, or whether the student has paid. Those conditions are **additional business rules**.

## 3. Why Not Put an ID List in a Single Column?

An error-prone design:

```text
students(
    student_id,
    full_name,
    course_ids = "10,20,30"
)
```

or:

```text
students(
    student_id,
    course_1,
    course_2,
    course_3
)
```

These approaches can cause:

- **Hard quantity limits:** when a fourth course appears, what column do you add?
- **Hard referential checking:** the DBMS cannot apply normal `FOREIGN KEY` constraints to *individual IDs inside a delimited string*.
- **Hard searching and aggregation:** filtering strictly for ID 10 can accidentally match ID 110 if string matching is careless.
- **Hard per-relationship updates:** requires string/array manipulation; easy to create duplicates or drop other elements.
- **Unnormalized repeating data:** storing enrollment date and status per course forces awkward embedded structures.
- **Concurrency issues:** two requests adding different courses can overwrite the entire list under unsafe read–modify–write handling.

DBMS `ARRAY` or JSON types can store lists and support some queries. That **does not automatically make them wrong**; for certain cases of reading/writing a small list as a whole, they can be a reasonable physical choice. However, when you need foreign keys, per-pair uniqueness, relationship-specific attributes, and per-link operations, **a junction table is the standard and easier-to-constrain relational mapping**.

## 4. Creating the Three Tables in PostgreSQL

The example set below assumes a practice environment without conflicting table names. We name primary keys consistently, use `NOT NULL` for required attributes, and `CHECK` for status/grade.

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name  TEXT NOT NULL
               CHECK (btrim(full_name) <> ''),
    email      TEXT UNIQUE
);

CREATE TABLE courses (
    course_id    BIGINT PRIMARY KEY,
    course_code  TEXT NOT NULL UNIQUE,
    course_title TEXT NOT NULL
                 CHECK (btrim(course_title) <> '')
);

CREATE TABLE enrollments (
    student_id    BIGINT NOT NULL,
    course_id     BIGINT NOT NULL,
    enrolled_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status        TEXT NOT NULL DEFAULT 'active'
                  CHECK (status IN ('active', 'completed', 'cancelled')),
    grade_percent NUMERIC(5, 2)
                  CHECK (grade_percent BETWEEN 0 AND 100),

    CONSTRAINT pk_enrollments
        PRIMARY KEY (student_id, course_id),

    CONSTRAINT fk_enrollments_student
        FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_enrollments_course
        FOREIGN KEY (course_id)
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,

    CONSTRAINT completed_requires_grade
        CHECK (status <> 'completed' OR grade_percent IS NOT NULL)
);
```

**Structure explanation:**

| Component | Why Needed? |
| --- | --- |
| `students.student_id PRIMARY KEY` | Identifies each student; prevents duplicates and `NULL` |
| `courses.course_id PRIMARY KEY` | Identifies each course |
| `enrollments.student_id` and `course_id` | Two foreign keys describing both ends of the relationship |
| `PRIMARY KEY (student_id, course_id)` | Each student enrolls in each course **at most one row** in the current model |
| `enrolled_at DEFAULT CURRENT_TIMESTAMP` | Date and time the enrollment is recorded when not explicitly provided |
| `status` | Status of **the enrollment**, not a global status of the student or course |
| `grade_percent` | Grade of **the student in that specific course** |
| `completed_requires_grade` | If status is `completed`, grade cannot be missing |
| `ON DELETE RESTRICT` | Prevents deleting a student/course while referencing enrollment records exist |

The example chooses `ON DELETE RESTRICT` assuming we want to **protect academic history**; it is not the right default policy for every business. A system needing automatic deletion of links can consider `ON DELETE CASCADE`, with impact evaluation discussed later.

### 4.1. Why Does the Grade Live in the Junction Table?

`grade_percent` does not belong to **the student in general**: An might score 90 in course A but 70 in course B. Nor does it belong to **the course in general**: different students get different grades in the same course.

Thus, the grade depends on **the `(student, course)` pair**, or on **a specific enrollment attempt** if retakes are allowed. This is an attribute of the **relationship**. Similarly:

- `joined_at` of a user in a group.
- `assigned_at` of an employee on a project.
- `quantity` of a product in an order (when the junction table describes order lines).
- `sort_order` of a product within a category.

When a relationship has multiple states and its own attributes, we often call it an **associative entity**: a business object identified or recognized through the relationship of two other entities.

### 4.2. What Does the Grade Rule Guarantee?

The constraint:

```sql
CHECK (status <> 'completed' OR grade_percent IS NOT NULL)
```

requires a grade to exist when the course is completed. Because `status` is `NOT NULL` and takes only one of three values, the rule does not evaluate to `UNKNOWN` due to a missing status.

However, the constraint **does not forbid** an `active` row from having a non-`NULL` `grade_percent`, such as a provisional grade. If the business strictly forbids any grade while still studying, a stronger constraint is needed. **Do not invent rules not present in the requirements.**

## 5. Loading Sample Data and Checking Links

```sql
INSERT INTO students (student_id, full_name, email) VALUES
    (1, 'An',   'an@example.test'),
    (2, 'Bình', 'binh@example.test'),
    (3, 'Chi',  NULL);

INSERT INTO courses (course_id, course_code, course_title) VALUES
    (10, 'SQL-BASE',  'SQL cơ bản'),
    (20, 'DATA-MOD',  'Mô hình dữ liệu'),
    (30, 'DB-TX',     'Giao dịch và khóa'),
    (40, 'DB-INDEX',  'Chỉ mục cơ sở dữ liệu');

INSERT INTO enrollments (
    student_id, course_id, status, grade_percent
) VALUES
    (1, 10, 'active',    NULL),
    (1, 20, 'completed', 90.00),
    (2, 10, 'completed', 85.00),
    (2, 30, 'active',    NULL);
```

This gives **3 students, 4 courses, and 4 enrollment relationships**. There are not `3 × 4 = 12` enrollments: 12 is the number of **possible pairs** if every person enrolled in every course, whereas only 4 pairs actually exist here.

### 5.1. Querying the Junction Table Directly

```sql
SELECT student_id, course_id, status, grade_percent
FROM enrollments
ORDER BY student_id, course_id;
```

| `student_id` | `course_id` | `status` | `grade_percent` |
| ---: | ---: | --- | ---: |
| 1 | 10 | active | `NULL` |
| 1 | 20 | completed | 90.00 |
| 2 | 10 | completed | 85.00 |
| 2 | 30 | active | `NULL` |

These key pairs protect the links; descriptive names live in the first two tables and are fetched only when needed.

### 5.2. Querying with Student Names and Course Titles

```sql
SELECT
    s.full_name,
    c.course_title,
    e.status,
    e.grade_percent
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
ORDER BY e.student_id, e.course_id;
```

Result:

| Student | Course | Status | Grade |
| --- | --- | --- | ---: |
| An | SQL cơ bản | active | `NULL` |
| An | Mô hình dữ liệu | completed | 90.00 |
| Bình | SQL cơ bản | completed | 85.00 |
| Bình | Giao dịch và khóa | active | `NULL` |

The query traversal path is **`students → enrollments → courses`**. SQL does not need a special JOIN syntax for "many-to-many"; two joins based on foreign keys suffice.

## 6. Common Queries on M:N Relationships

### 6.1. Courses Taken by a Student

```sql
SELECT c.course_id, c.course_title, e.status
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.student_id = 1
ORDER BY c.course_id;
```

Result: An has `SQL cơ bản` and `Mô hình dữ liệu`. In queries of this type, `student_id` is a key filter condition and relates directly to key/index choice.

### 6.2. Students Enrolled in a Course

```sql
SELECT s.student_id, s.full_name, e.status
FROM enrollments AS e
JOIN students AS s ON s.student_id = e.student_id
WHERE e.course_id = 10
ORDER BY s.student_id;
```

Result: An and Bình both belong to `SQL cơ bản`.

### 6.3. Counting Enrolled Courses, Including Students with Zero Enrollments

```sql
SELECT
    s.student_id,
    s.full_name,
    COUNT(e.course_id) AS enrollment_count
FROM students AS s
LEFT JOIN enrollments AS e
    ON e.student_id = s.student_id
GROUP BY s.student_id, s.full_name
ORDER BY s.student_id;
```

| Student | `enrollment_count` |
| --- | ---: |
| An | 2 |
| Bình | 2 |
| Chi | 0 |

Use **`LEFT JOIN`** because we want to keep Chi even with no rows in `enrollments`. Use `COUNT(e.course_id)`, not `COUNT(*)`: a student with no enrollments still produces **one empty joined row** after `LEFT JOIN`, and `COUNT(*)` would count that row as 1.

### 6.4. Counting Students per Course, Including Courses with No One

```sql
SELECT
    c.course_id,
    c.course_title,
    COUNT(e.student_id) AS student_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.course_title
ORDER BY c.course_id;
```

| Course | `student_count` |
| --- | ---: |
| SQL cơ bản | 2 |
| Mô hình dữ liệu | 1 |
| Giao dịch và khóa | 1 |
| Chỉ mục cơ sở dữ liệu | 0 |

Here we count **junction records**. Because the composite key prevents repeating the same student–course pair, each student is counted at most once per course in the current model.

### 6.5. Counting Only Active Enrollments

If you still want to show courses **with zero `active` enrollments**, place the filter condition inside the `ON` clause of `LEFT JOIN`:

```sql
SELECT
    c.course_id,
    c.course_title,
    COUNT(e.student_id) AS active_students
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
   AND e.status = 'active'
GROUP BY c.course_id, c.course_title
ORDER BY c.course_id;
```

Result: course 10 has 1 `active` (An); course 20 has 0; course 30 has 1 (Bình); course 40 has 0.

If `AND e.status = 'active'` in `ON` is replaced with `WHERE e.status = 'active'`, courses without matching rows can be **filtered out of the result** because the `WHERE` condition on the empty joined side evaluates to `UNKNOWN`, not `TRUE`. This is a common `LEFT JOIN` mistake.

### 6.6. Students Not Enrolled in a Specific Course

You can use `NOT EXISTS`:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.course_id = 10
)
ORDER BY s.student_id;
```

Result: **Chi**. An and Bình already have junction rows linked to course 10.

Case of having **no enrollments at all**:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
)
ORDER BY s.student_id;
```

The result is also Chi. `NOT EXISTS` queries directly express "no link exists," rather than fabricating dummy `NULL` rows in the junction table.

### 6.7. Students Taking at Least Two Courses

```sql
SELECT e.student_id, COUNT(*) AS course_count
FROM enrollments AS e
GROUP BY e.student_id
HAVING COUNT(*) >= 2
ORDER BY e.student_id;
```

Result: students 1 and 2, with 2 courses each. If counting only `active` status, add `WHERE e.status = 'active'` before `GROUP BY`; do not treat cancelled and active enrollments as carrying the same statistical meaning.

## 7. Choosing a Primary Key: Composite Key or Surrogate Key?

There are two common ways to identify junction rows.

### 7.1. Option A — Composite Primary Key of Two Foreign Keys

The approach already used:

```sql
PRIMARY KEY (student_id, course_id)
```

**Advantages:**

- Directly expresses the rule "at most one link per student–course."
- No extra ID column needed just to identify a pair.
- PostgreSQL creates a suitable index for the primary key constraint.
- Querying by the full key pair or by the `student_id` prefix is usually efficient.

**Trade-offs:**

- If another table needs to reference an enrollment, it must carry **two corresponding FK columns**.
- If the business allows **multiple retake attempts for the same course**, the simple pair is no longer enough to identify each attempt.
- If "enrollment" becomes an entity with a complex lifecycle, an independent stable key can be more convenient.

Use a composite key when the linked pair is **truly unique across time and model scope**, and multiple versions of the same pair are not needed.

### 7.2. Option B — Surrogate Key and Pairwise Unique Constraint

An alternative design:

```sql
-- An ALTERNATIVE option, not an extra enrollments table
-- to add alongside the initial model.
CREATE TABLE enrollments_with_id (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id    BIGINT NOT NULL REFERENCES students(student_id),
    course_id     BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_enrollment_pair
        UNIQUE (student_id, course_id)
);
```

`enrollment_id` is a **surrogate key**; `UNIQUE (student_id, course_id)` still protects the business rule "no duplicate pairs."

**Mistake to avoid:** adding `enrollment_id PRIMARY KEY` and then **dropping `UNIQUE (student_id, course_id)`** when the rule still requires one enrollment per pair. Without pairwise uniqueness, the DBMS could accept:

```text
enrollment_id | student_id | course_id
--------------+------------+----------
100           | 1          | 10
101           | 1          | 10
```

Two rows have different IDs yet describe the exact same link, making statistics and status checks error-prone.

### 7.3. Comparing the Two Options

| Criterion | Composite PK `(student_id, course_id)` | Surrogate PK `enrollment_id` + Pairwise `UNIQUE` |
| --- | --- | --- |
| Prevents duplicate linked pairs | Yes, directly via PK | Yes, via additional `UNIQUE` |
| Requires extra ID column | No | Yes |
| Other tables referencing junction row | Carry two FK columns | Can carry one `enrollment_id` |
| Expresses business rule | Directly inside PK | Inside unique key |
| Transitioning to multiple enrollments per course | Must add attempt identifier component | Must adjust unique scope per attempt |
| Index/write cost | Depends on keys and workload | Usually requires PK index **and** pairwise unique index |

**There is no single answer for every application.** The deciding factors are **the business identity of the relationship**, how other tables reference it, and history retention needs.

## 8. When Retakes Are Allowed: Multiple Executions of a Link

The `enrollments` model with `PRIMARY KEY (student_id, course_id)` allows only **one row per pair**. If a student retakes the same course across two terms, the business requirements differ: we must distinguish **attempts**.

You can use an `enrollment_attempts` table:

```sql
CREATE TABLE enrollment_attempts (
    attempt_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id   BIGINT NOT NULL REFERENCES students(student_id),
    course_id    BIGINT NOT NULL REFERENCES courses(course_id),
    attempt_no   INTEGER NOT NULL CHECK (attempt_no > 0),
    started_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status       TEXT NOT NULL
                 CHECK (status IN ('active', 'completed', 'cancelled')),

    CONSTRAINT uq_attempt_per_pair
        UNIQUE (student_id, course_id, attempt_no)
);
```

Then you can have:

| `attempt_id` | `student_id` | `course_id` | `attempt_no` | `status` |
| ---: | ---: | ---: | ---: | --- |
| 1 | 1 | 10 | 1 | completed |
| 2 | 1 | 10 | 2 | active |

Both rows belong to **the same student–course pair** yet are **two different attempts**. `attempt_id` identifies the specific attempt, while `UNIQUE (student_id, course_id, attempt_no)` prevents duplicate attempt numbers within the same pair.

If the business requires **at most one `active` attempt per pair at a time**, PostgreSQL can add a partial unique index:

```sql
CREATE UNIQUE INDEX ux_one_active_attempt_per_pair
ON enrollment_attempts (student_id, course_id)
WHERE status = 'active';
```

This is **PostgreSQL syntax**. Not every DBMS supports partial/filtered unique indexes in the same way. This index prevents two `active` rows for the same pair, though it **does not dictate** valid transitions between `active`, `completed`, and `cancelled`; business workflows must still handle transactions and conflict errors.

### 8.1. Current Relationship vs. Link Events Do Not Always Coincide

"User has the administrator role" is a **currently effective relationship**. "On which date the user was granted the role, on which date it was revoked, how many times it was re-granted" is the **event history / validity periods** of the relationship.

The two types of questions require different models:

- **Does a current link exist?** A pairwise unique `user_roles(user_id, role_id)` table may suffice.
- **Need grant–revoke history?** You need version/validity-period rows or an event table; keys and constraints must reflect time, not just the pair.

Similarly, "has the student ever taken this course" and "does the student currently have an active attempt" should not be collapsed into a single boolean flag if auditing is required.

## 9. Foreign Keys, Data Deletion, and Historical Meaning

The two foreign keys in the junction table prevent "orphan" relationships: a `student_id` or `course_id` that does not exist in the target table.

Several examples to predict, commented out because they trigger errors on the sample data:

```sql
-- FK error: student_id 999 does not exist.
-- INSERT INTO enrollments (student_id, course_id)
-- VALUES (999, 10);

-- FK error: course_id 999 does not exist.
-- INSERT INTO enrollments (student_id, course_id)
-- VALUES (1, 999);

-- PK error: pair (1, 10) already exists.
-- INSERT INTO enrollments (student_id, course_id)
-- VALUES (1, 10);

-- NOT NULL error: missing one side's key.
-- INSERT INTO enrollments (student_id, course_id)
-- VALUES (1, NULL);
```

### 9.1. `ON DELETE RESTRICT`, `CASCADE`, and `SET NULL`

| FK Policy | When Deleting Parent Entity | May Be Appropriate When |
| --- | --- | --- |
| `RESTRICT` or policy blocking deletion while referenced | Rejects deletion if junction rows still point to it | History must be preserved or links must be handled first |
| `CASCADE` | Automatically deletes referencing junction rows per FK rules | The link has no value after the parent entity is deleted |
| `SET NULL` | Sets FK on child row to `NULL` when parent is deleted | Optional relationship designed to allow a missing FK |

In `enrollments` with a composite primary key and two `NOT NULL` FKs, **`ON DELETE SET NULL` is usually unsuitable**: trying to delete a parent would attempt to set a primary key component to `NULL`, conflicting with its mandatory/primary key nature.

If enrollment history has audit value, physically deleting students or courses is a sensitive decision. You can use `archived`/`inactive` states, separate historical data, anonymize per data protection policies, or use conditional deletion workflows. **Soft delete does not automatically make FKs recognize "inactive"**: FKs still treat the parent row as existing in data, so rules like "forbid enrolling in closed courses" require additional checks.

### 9.2. `ON DELETE CASCADE` Is Not Always Dangerous, but Must Be Intentional

For a link such as `article_tags(article_id, tag_id)`, when an article is deleted, deleting tag assignments without deleting `tags` entities may be reasonable. In that case, `CASCADE` from `articles` to `article_tags` is convenient.

Conversely, if the junction relationship holds exam scores, fee payment history, or events that must be retained, automatic deletion can destroy important trails. Choose deletion behavior by **actual data lifecycle**, not out of habit always picking one option.

## 10. Adding, Modifying, and Removing Links

### 10.1. Adding a New Enrollment

```sql
INSERT INTO enrollments (student_id, course_id)
VALUES (3, 40)
RETURNING student_id, course_id, status, enrolled_at;
```

This adds the Chi–Database Indexes relationship, with default `status = 'active'` and default `enrolled_at` timestamp.

**If using the sample dataset for subsequent exercises**, do not run this before computing the counts described in Section 6, or remember that the counts have changed. You can test safely inside a transaction and roll back:

```sql
BEGIN;

INSERT INTO enrollments (student_id, course_id)
VALUES (3, 40);

SELECT student_id, course_id
FROM enrollments
WHERE student_id = 3;

ROLLBACK;
```

After `ROLLBACK`, the table returns to the initial sample state, provided no independent changes occurred.

### 10.2. Changing the Status of a Relationship

```sql
BEGIN;

UPDATE enrollments
SET status = 'completed',
    grade_percent = 93.00
WHERE student_id = 1
  AND course_id = 10;

SELECT student_id, course_id, status, grade_percent
FROM enrollments
WHERE student_id = 1 AND course_id = 10;

ROLLBACK;
```

This updates two columns **of the relationship**, without modifying `students` or `courses`. The `completed_requires_grade` constraint requires completed courses to have a grade; status and grade can be updated simultaneously in one statement.

### 10.3. Removing a Link

```sql
BEGIN;

DELETE FROM enrollments
WHERE student_id = 1 AND course_id = 10;

SELECT student_id, course_id
FROM enrollments
WHERE student_id = 1 AND course_id = 10;

ROLLBACK;
```

`DELETE` on the junction table only deletes **this link**, not student 1 or course 10. If the business requires cancellation history, consider updating `status = 'cancelled'` or an event model instead of physical deletion.

### 10.4. Distinguishing "No Link" from "Cancelled Link"

A student who has never enrolled in course 10 has **no row** `(student_id, course_id)` in `enrollments`. A student who enrolled and then cancelled can still have **a row with `status = 'cancelled'`**. These are two different states:

| Situation | Representation in a Status-History Model |
| --- | --- |
| Never enrolled | No junction row |
| Currently studying | `active` row exists |
| Completed | `completed` row and grade exist |
| Cancelled | `cancelled` row exists |

If you delete the row to "cancel," you lose the ability to distinguish "never enrolled" from "enrolled then cancelled" unless another event source exists. Choosing `DELETE` vs. `UPDATE` depends on history retention requirements.

## 11. Preventing Duplicate Enrollments Under Concurrent Requests

Suppose two requests arrive simultaneously to enroll An in course 10.

An application-only check might proceed as follows:

1. Request A asks "does pair (1,10) exist yet?" and sees no (assuming the table does not have the pair yet).
2. Request B also asks and sees no.
3. Both A and B try to insert.

Without a uniqueness constraint in the DBMS, two duplicate records can be created. This is a **race condition** caused by non-atomic check-then-write logic in the application layer.

A composite primary key or `UNIQUE (student_id, course_id)` protects against this even when multiple connections write concurrently. One request may be rejected or wait on the other transaction; **the application must handle conflict errors properly**, rather than treating a prior check as a guarantee.

### 11.1. `ON CONFLICT DO NOTHING` for Idempotent Enrollment Requests

In PostgreSQL, if the rule is "if the pair already exists, do not create it again," you can write:

```sql
INSERT INTO enrollments (student_id, course_id)
VALUES (1, 10)
ON CONFLICT (student_id, course_id) DO NOTHING
RETURNING student_id, course_id;
```

Because the sample already contains `(1,10)`, `RETURNING` yields **0 rows**; no duplicate enrollment is created. When the pair does not yet exist and FKs are valid, the statement can insert and return the new row.

**Do not confuse `DO NOTHING` with "business enrollment definitely succeeded."** It only indicates no conflict error was raised for the handled constraint; the existing pair might be in `cancelled` status. If the user wants to **re-enroll**, you must design a workflow to update status, reactivate, or create a new attempt based on retake rules.

### 11.2. Cross-Row Invariants Require Additional Mechanisms

A primary key only prevents **duplicate pairs**; it does not enforce the limit "at most 30 active students per course." If two requests both see one seat left and both insert, both can succeed without coordination.

One implementation pattern is **a transaction locking the course row** to serialize operations affecting capacity for that course:

```text
BEGIN
  Lock courses[course_id] row to synchronize seat-taking operations.
  Count active enrollments and check quota.
  If seats remain and the student is eligible:
      insert/update an enrollments row.
  If ineligible:
      reject and rollback.
COMMIT
```

This is a **conceptual flow**, not immediately runnable SQL. It is only safe if **all write paths that increase seat usage follow the same locking/rule mechanism**, with proper error handling and transactions. Real systems may also use seat counters with conditional updates, stronger isolation levels, or dedicated booking mechanisms. A regular `CHECK` on a single junction-table row cannot count other rows.

## 12. Indexes for Both Query Directions on a Junction Table

Because both sides may look up related lists, two query groups commonly appear:

- **By student:** "Which courses is An taking?" uses `WHERE student_id = 1`.
- **By course:** "Who is in the SQL cơ bản course?" uses `WHERE course_id = 10`.

In PostgreSQL, `PRIMARY KEY (student_id, course_id)` creates a **B-tree index** in that column order. It is typically helpful for conditions filtering on `student_id` or the full key pair, but **not inherently optimal for every query filtering only on `course_id`**.

An additional index often worth considering:

```sql
CREATE INDEX idx_enrollments_course_student
ON enrollments (course_id, student_id);
```

With this index, queries looking up students by course can locate matching junction rows by `course_id` and retrieve `student_id` to join to the students table.

### 12.1. Why Not Automatically Add Every Possible Index?

| Index | Targeted Queries | Trade-offs |
| --- | --- | --- |
| PK `(student_id, course_id)` | Pair lookup, listing courses by student | Created automatically by PK declaration |
| `(course_id, student_id)` | Listing students by course, FK checks from course side | Extra storage and update overhead |
| `(course_id, status)` | Counting/filtering students by course and status | Only worth considering if workload requires it |
| `(student_id, status)` | Querying a student's active courses | Can help certain queries, not always needed |

In PostgreSQL, when creating an FK, the DBMS **does not automatically create indexes for every column on the referencing table side**. The parent table usually already has a PK/unique index on the target key; on the junction table, evaluate indexes by query direction and parent delete/update operations.

Use:

```sql
EXPLAIN
SELECT s.student_id, s.full_name
FROM enrollments AS e
JOIN students AS s ON s.student_id = e.student_id
WHERE e.course_id = 10;
```

to inspect the expected plan. With sample data of only 4 junction rows, the optimizer may choose a **sequential scan** even when an index exists, because scanning a tiny table is cheaper. Do not conclude an index is "useless" based on a few rows; nor should you create indexes wholesale without measuring performance, write frequency, and actual size.

### 12.2. Column Order in a Composite Key Matters

Both `(student_id, course_id)` and `(course_id, student_id)` prevent duplicate pairs, but column order in a B-tree index affects queries filtering by a **leading prefix**. Thus, choosing composite key order can follow the dominant read path; important queries in the reverse direction typically need an extra index.

Do not confuse index column order with the direction of the M:N relationship: **the business relationship does not change**, only the physical access paths differ.

## 13. Junction Tables and Data Normalization

One goal of relational design is keeping each fact in its appropriate place:

- **Student full name** depends on `student_id`: stored in `students`.
- **Course title** depends on `course_id`: stored in `courses`.
- **Enrollment date, status, grade** belong to the student–course association (or attempt): stored in `enrollments`.

If you create one flat table:

```text
student_id | full_name | course_id | course_title | grade_percent
-----------+-----------+-----------+--------------+--------------
1          | An        | 10        | SQL cơ bản   | NULL
1          | An        | 20        | Mô hình ...  | 90
2          | Bình      | 10        | SQL cơ bản   | 85
```

you can run into:

1. **Update anomalies:** renaming the SQL course requires updating every row containing that title.
2. **Insertion anomalies:** cannot create a course without students if every row requires both ends.
3. **Deletion anomalies:** deleting the last enrollment can erase course definition info.
4. **Redundancy:** student name repeats for every enrolled course.

Separating `students`, `courses`, and `enrollments` clarifies data dependencies and avoids many anomaly types per the intuition of **normalization**.

### 13.1. Functional Dependencies in a Single-Enrollment Model

With `PRIMARY KEY (student_id, course_id)`, we expect:

```text
student_id                 → full_name      (in students)
course_id                  → course_title   (in courses)
(student_id, course_id)    → enrolled_at, status, grade_percent
                             (in enrollments)
```

If switching to a model allowing **multiple attempts**, the dependency on the last line **no longer holds** with just two columns: `attempt_id`/`attempt_no` must be added to identify an attempt. Data rules must evolve with business rules, not merely with personal preference for key placement.

### 13.2. Do Not Stuff Out-of-Scope Attributes into the Junction Table

For example, `student_birth_date` does not belong to individual enrollments and should stay in `students`. Conversely, `enrolled_at` has no single meaning in `students` if a learner joins multiple courses on different dates.

A simple test: "If An changes her name, should one row or all enrollment rows be updated?" If many enrollment rows would need updating, data is very likely duplicated in the wrong place.

## 14. Distinguishing M:N from Related Models

### 14.1. M:N Relationships Do Not Always Need Extra Attributes

`article_tags(article_id, tag_id)` may need only two foreign keys and a composite primary key, without `status` or `created_at` if the business does not need them. Do not add fields just out of familiarity with a template.

### 14.2. Self-Referencing M:N Relationships

A user can follow many users and be followed by many users. This is M:N **between rows of the same table**:

```sql
CREATE TABLE app_accounts (
    account_id BIGINT PRIMARY KEY,
    screen_name TEXT NOT NULL
);

CREATE TABLE account_follows (
    follower_id BIGINT NOT NULL
                REFERENCES app_accounts(account_id),
    followed_id BIGINT NOT NULL
                REFERENCES app_accounts(account_id),
    followed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (follower_id, followed_id),
    CHECK (follower_id <> followed_id)
);
```

Both FK columns point to `app_accounts` but hold **different roles**. Swapping them reverses the relationship. `(1,2)` means account 1 follows 2; it does not imply account 2 automatically follows 1 back.

### 14.3. Ternary Relationships Cannot Always Split into Three Independent M:Ns

Suppose the business records "**instructor A teaches course X for student group G**." This may be a **ternary relationship** linking three entities simultaneously. Splitting into three independent M:N tables (`teachers_courses`, `teachers_groups`, `courses_groups`) can produce spurious combinations that were never assigned.

When exact *triples* must be preserved, a table such as `teaching_assignments(teacher_id, course_id, group_id, ...)` with appropriate keys and constraints may be better. There is no rule that every multi-way relationship should decompose into pairwise M:Ns without losing semantics.

### 14.4. A Junction Table Can Become an Independent Business Entity

`enrollments` initially only recorded a pair. As it evolves, it may gain:

- Certificate number and approval status.
- Payment and refund history.
- Multiple exam attempts, component scores.
- Approver, confirmation timestamp.
- State transition and retention rules.

At that point, the model should treat **enrollment** as an entity with its own identity and lifecycle, linked to student and course. The table still bridges both sides, yet **is no longer just a "two-ID-column" table**.

## 15. Applications, APIs, and Many-to-Many Models

An API might return list-shaped data:

```json
{
  "student_id": 1,
  "full_name": "An",
  "courses": [
    {"course_id": 10, "status": "active"},
    {"course_id": 20, "status": "completed"}
  ]
}
```

This **does not mean the database must store a `courses` array inside the `students` row**. The API can join three tables and return JSON. **Storage models and client presentation models can differ.**

Notes when building APIs:

- **Adding a link:** call an operation taking `student_id`, `course_id`, checking permissions and handling key conflicts.
- **Listing links:** read from the junction table with `JOIN` and filter by required status; paginate if lists are long.
- **Removing a link:** distinguish physical deletion from updating `cancelled`/revoking.
- **Bulk additions:** decide whether the whole batch must succeed atomically or partial results are acceptable; use transactions when atomicity is required.
- **Authorization checks:** an FK existing does not mean a student is allowed to self-enroll in every course; access rights and course prerequisites belong in the business/DBMS layer depending on design.

When using an ORM (Object–Relational Mapping), declaring a `many-to-many` relationship may cause the framework to auto-generate a junction table. Always **inspect the actual schema**: are both FKs `NOT NULL`, is there a pairwise `UNIQUE` or PK, what is the delete behavior, is there a reverse-direction index, and does the table have columns for relationship status? Never assume the ORM picked all the right business rules.

## 16. Many-to-Many in Distributed Databases

Junction tables are especially convenient when related tables reside in the same DBMS supporting transactions and FKs. When data is **sharded** across multiple nodes or independent services, the logical link remains M:N, though maintaining integrity becomes harder:

- Students may be sharded by `student_id`, courses by `course_id`.
- Querying "students of course 10" may hit multiple shards if the junction table is distributed by student.
- Global FK constraints or cross-shard transactions are not supported by every DBMS the way a single-node relational DBMS supports them.
- You may need read models/secondary query paths, data synchronization mechanisms, and reconciliation.

**Do not assume every M:N requires sharding or NoSQL.** For most foundational systems, a clear three-table relational model with proper indexes is a sound starting point. Consider distributed architectures only once real metrics on load, volume, latency, and consistency requirements exist.

## 17. Common Design Mistakes

| Confusion | Consequence | Fix |
| --- | --- | --- |
| Putting a unique `course_id` in `students` | A student can conveniently represent only one course | Create `enrollments` for M:N |
| Putting a unique `student_id` in `courses` | A course can have only one student | Use a junction table |
| Storing `"10,20,30"` in one column | Hard FKs, counting, filtering, updating | Store one pair per junction row |
| Having two FKs with no pairwise PK/`UNIQUE` | Duplicate relationships can appear | Composite key or separate ID plus business `UNIQUE` |
| Placing standalone `UNIQUE(student_id)` | Each student can enroll in only one course | Use `UNIQUE(student_id, course_id)` on the pair |
| Placing standalone `UNIQUE(course_id)` | A course can have only one student | Do not constrain each side independently to unique |
| Storing `full_name` and `course_title` in every link | Redundant, prone to drift on renames | Fetch from source tables via `JOIN` |
| Storing `grade_percent` in `students` | A student has multiple grades across courses | Place attributes on the link/attempt |
| Using only `COUNT(*)` after `LEFT JOIN` | Counts unlinked people/courses as 1 | Count a non-`NULL` key of the junction table |
| Putting right-table filters in `WHERE` when empty rows must be kept | Accidentally drops unlinked rows | Put appropriate filter conditions in `ON` |
| Using application existence checks instead of unique keys | Two concurrent requests can write duplicates | Enforce PK/`UNIQUE` in the DBMS |
| Using `ON DELETE CASCADE` everywhere | Can lose important link history | Choose delete policies by lifecycle |
| Using a pairwise PK while needing multiple retakes per course | Cannot store retake history | Add an appropriate attempt/version identifier |
| Thinking FKs alone suffice to enforce seat quotas | FKs do not count other rows | Use transactions/quota coordination |
| Adding indexes to every column | Wastes storage and increases write cost | Measure queries before picking necessary indexes |

## 18. Hands-On Practice: Designing and Querying M:N Relationships

Use the three tables and data from Sections 4–5. Exercises that modify data should run inside a transaction with `ROLLBACK` to preserve the sample state for remaining exercises.

### Exercise 1 — Recognizing M:N

An application has:

- One author writes many books; one book has many authors.
- One meeting room has many bookings over time; each booking uses only one room.
- One employee joins many projects; one project has many employees.

Classify each relationship and propose junction table names for the M:N relationships.

**Hint:** author–book and employee–project are M:N; booking–room as described is N:1 from booking to room. You can choose `book_authors` and `project_members`, while `room_bookings` carries an FK `room_id`.

### Exercise 2 — Designing a Junction Table for Author–Book

Requirement: each author–book has at most one link; must store **author name ordering** on a book. Propose DDL for `authors`, `books`, `book_authors` with a composite key and `author_order` column.

**Hint:** `author_order` belongs to the relationship because the same author can be listed first on one book and second on another. If order cannot repeat within the same book, add appropriate constraints such as `UNIQUE(book_id, author_order)` and `CHECK(author_order > 0)`.

### Exercise 3 — Querying Bình's Courses

Write a `SELECT` retrieving course titles and statuses for `student_id = 2`, sorted by `course_id`.

**Answer:**

```sql
SELECT c.course_title, e.status
FROM enrollments AS e
JOIN courses AS c ON c.course_id = e.course_id
WHERE e.student_id = 2
ORDER BY c.course_id;
```

Result: `SQL cơ bản / completed` and `Giao dịch và khóa / active`.

### Exercise 4 — Counting Links Including Zeroes

Write one query listing **all students** and their course counts; one query listing **all courses** and their enrolled student counts. Explain why `LEFT JOIN` and `COUNT(e.course_id)` or `COUNT(e.student_id)` are required.

**Answer from sample data:** students An = 2, Bình = 2, Chi = 0; course 10 = 2, course 20 = 1, course 30 = 1, course 40 = 0.

### Exercise 5 — Predicting Constraint Errors

Which statements will the DBMS reject and why?

```sql
-- Test each statement in a separate transaction:
INSERT INTO enrollments (student_id, course_id)
VALUES (1, 10);

INSERT INTO enrollments (student_id, course_id)
VALUES (999, 10);

INSERT INTO enrollments (student_id, course_id)
VALUES (1, 999);

INSERT INTO enrollments (student_id, course_id)
VALUES (NULL, 10);
```

**Answer:** statement 1 duplicates the pair PK; statements 2 and 3 violate FKs on the student/course side; statement 4 violates `NOT NULL`/PK. If running multiple failing statements in one PostgreSQL transaction, rollback or use savepoints properly before trying the next statement; the statements above are **independent** test cases, not a continuous execution script.

### Exercise 6 — Adding an Enrollment Without Duplicates

Write a statement inserting `(1, 10)` without creating duplicate rows when the pair already exists; observe `RETURNING`.

**Hint:** `INSERT ... ON CONFLICT (student_id, course_id) DO NOTHING RETURNING ...`. If the pair has status `cancelled`, explain why "doing nothing" might not fulfill a re-enrollment requirement.

### Exercise 7 — Retake History

Student 1 finishes course 10, then retakes it next year. Design the table to store both attempts and prevent two attempts from both having `attempt_no = 1`. If each pair can have only one `active` attempt, add the control mechanism.

**Hint:** use `attempt_id`, `attempt_no`, and `UNIQUE(student_id, course_id, attempt_no)`; PostgreSQL has a partial unique index for `status = 'active'`.

### Exercise 8 — Status Filter Bug After `LEFT JOIN`

Compare:

```sql
-- A: can drop courses without active enrollments.
SELECT c.course_id, COUNT(e.student_id)
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
WHERE e.status = 'active'
GROUP BY c.course_id
ORDER BY c.course_id;

-- B: keeps courses with 0 active enrollments.
SELECT c.course_id, COUNT(e.student_id)
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
   AND e.status = 'active'
GROUP BY c.course_id
ORDER BY c.course_id;
```

**Answer:** A returns only courses 10 and 30 (1 each); B returns all of 10, 20, 30, 40 with active counts of 1, 0, 1, 0 respectively.

### Exercise 9 — Choosing Indexes

Suppose 80% of queries fetch students by `course_id`, and 20% fetch courses by `student_id`. Given `PRIMARY KEY (student_id, course_id)`, which index should be considered? Why can you not conclude an index will be used from a 4-row dataset alone?

**Hint:** try `(course_id, student_id)` and measure `EXPLAIN`/latency on production-like data. The primary key index already supports many `student_id` queries; plans depend on statistics and scan costs.

### Exercise 10 — Deletion Policy and Protecting History

A school is required to retain grades for 5 years after a student graduates. Should `ON DELETE CASCADE` be placed from `students` to `enrollments`? If an account must lose access while grades must stay, propose how to organize data/status.

**Criteria:** do not equate "locking/deactivating an account" with "deleting history"; use an appropriate retention policy, authorization, and personal data handling, not just changing an FK option.

### Exercise 11 — From Three-Entity Requirement to the Right Table

In an event system: a speaker presents a topic at a specific session. The same speaker and topic can appear in multiple sessions. Why are three pairwise tables `speakers_topics`, `topics_sessions`, `speakers_sessions` insufficient to confirm a specific **triple** was assigned?

**Hint:** you need one table linking all three keys or an identifiable session-assignment entity; three pairwise links can create false triples when joined.

### Exercise 12 — Explaining a Schema Before Deployment

You receive the schema:

```sql
CREATE TABLE project_members (
    project_id BIGINT NOT NULL,
    employee_id BIGINT NOT NULL,
    role_name TEXT NOT NULL,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (project_id, employee_id)
);
```

Point out missing constraints, when `role_name` on the junction table is reasonable, and how to change it if an employee can hold **multiple simultaneous roles in the same project**.

**Hint:** FKs to `projects` and `employees` are needed. With one role per pair, `role_name` can sit on the link. With multiple roles per pair, `(project_id, employee_id)` does not allow multiple rows; define an appropriate role entity/key and prevent duplicate roles.

## 19. Checklist When Mapping M:N Relationships

Before finalizing the schema, answer:

- [ ] Can an entity on side A relate to multiple entities on side B, **and vice versa**?
- [ ] Is the minimum bound on each side 0 or 1? Is there a business requirement for mandatory participation?
- [ ] Does a junction row represent a **currently existing relationship**, an execution attempt, or a historical event?
- [ ] Are there attributes such as start date, status, grade, or role **belonging specifically to the relationship**?
- [ ] Do both FKs match the target tables' key types/scopes and have `NOT NULL` as required?
- [ ] Is a composite primary key enough? If using a surrogate ID, was a business unique key added?
- [ ] Can the same pair repeat across time, versions, or roles? If so, which key identifies each occurrence?
- [ ] Is the deletion policy `RESTRICT`, `CASCADE`, soft delete, or event retention? What is the impact on history?
- [ ] Do important reads traverse A to B, B to A, or aggregate system-wide?
- [ ] Have you evaluated a **reverse-direction** index on the composite key and checked execution plans?
- [ ] Do multi-row limits like quotas or max N links have appropriate **transactions/concurrency control**?
- [ ] Are there tests for zero links, one link, multiple links, duplicate pairs, nonexistent FKs, and concurrent writes?

## 20. Summary

An **M:N** relationship arises when multiple records on the first side can connect to multiple records on the second side. In the relational model, a **junction table** converts this relationship into **two 1:N relationships**: each junction row holds keys referencing one entity on each side.

Four most important principles:

1. **Separate entity information from link information.** Student name in `students`, course title in `courses`, enrollment status/grade in `enrollments`.
2. **Protect integrity with two foreign keys and an appropriate uniqueness rule.** Composite PK `(student_id, course_id)` or surrogate ID plus `UNIQUE` are two common choices for a one-relationship-per-pair model.
3. **Choose keys by business semantics.** When multiple attempts exist, current relationship and history are distinct objects; do not let a composite key block necessary historical data.
4. **Design both read paths and write paths.** `JOIN`, `LEFT JOIN`, `COUNT`, `NOT EXISTS`, bidirectional indexes, transactions, and conflict handling are all parts of an operable M:N mapping.

The decisive question is not "should we add an intermediate table to make three tables?", but rather **"which exact fact does each junction row represent, how is that fact's uniqueness defined, and how does the DBMS protect it when data changes concurrently?"**. Once answered clearly, you can translate an ER diagram into an accurate, queryable, and scalable relational design without unknowingly trading away integrity.
