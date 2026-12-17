# Validating Diagrams with Sample Data and Edge Cases

An Entity–Relationship Diagram (**ERD**) can look very clean: entities have clear names, lines do not cross, and every table has a key. Yet a neat diagram **does not prove the model accurately reflects business reality**.

Suppose a training system has entities **Student**, **Course Section**, and the **Enrollment** association. The diagram allows a student to enroll in many sections. What happens if a student has not enrolled in any section yet? Can two students enroll in the same section? Can someone re-enroll after cancelling? What if a section has capacity 2 and 3 enrollment requests arrive simultaneously?

To answer these questions, we must **validate the model using purposeful sample data and edge cases**, rather than just reading entity names or counting relationship lines. This lesson shows how to turn business rules into test data, expected outcomes, and SQL constraints—while exposing what diagrams and foreign keys **do not enforce automatically**.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Distinguish **diagram checks** at conceptual, relational schema, and real data-testing levels.
- Confirm **cardinality**, **optionality**, and **1:N / N:M** relationships using concrete sample rows.
- Design **small datasets that cover normal, boundary, invalid, and historical cases**.
- Build a **rule → test data → expected outcome → enforcement mechanism** matrix.
- Test primary keys, foreign keys, `UNIQUE`, `NOT NULL`, and `CHECK`, separating single-row constraint errors from multi-row business rules.
- Read SQL outputs to detect orphan entities, missing links, duplicate data, overbooking, or schemas incapable of storing history.
- Know when to revise the ERD, when to add constraints, transactions, concurrency tests, or operational policies.

## 2. What Does "Validating" an Entity Model Mean?

A sound entity model must consistently answer at least four groups of questions:

1. **Which objects exist?** How does a "Section" differ from a "Course"? Is an "Enrollment" a pure link or an entity with its own lifecycle?
2. **How do objects relate?** Can a course have zero sections, one section, or many sections? Must an enrollment point to exactly one student and one section?
3. **Which values and counts are valid?** Can codes repeat? Can a section lack an instructor? What is the minimum capacity?
4. **What happens over time and on errors?** Does cancelling delete the record? Does re-enrolling count as a new attempt? Can two concurrent actions exceed capacity?

**Validation** here means testing the model against business scenarios and evidence from sample data. It complements **structural verification** such as "the Mermaid diagram renders" or "`CREATE TABLE` runs without syntax errors."

| Check Level | What It Answers | Evidence |
|---|---|---|
| **Conceptual** | Do entity names, links, and mandatory rules reflect the real business world? | Scenarios confirmed by domain users; ERD and rule descriptions. |
| **Logical** | Do keys, cardinalities, junction tables, and dependencies represent relationships accurately? | Sample tables, test matrix, counterexample cases. |
| **Physical / DBMS** | Does the DBMS actually reject bad data and allow valid data? | SQL DDL, test `INSERT`/`UPDATE` statements, constraints, reconciliation queries. |
| **Operational / Concurrency** | Under concurrent requests, batch imports, or historical edits, does correctness hold? | Integration tests, transaction tests, contention tests, logs, and data-quality reports. |

Not every business rule can be expressed via an ERD line or a `CHECK` constraint. Validation must clarify **the boundaries of each mechanism**.

## 3. Running Example: Managing Course Section Enrollments

Initial system requirements:

- **Course** represents a subject, e.g., "Databases". A course may have zero sections opened in the current term or many sections.
- **Section** is a specific offering of a course. Each section belongs to **exactly one course**, has start date, end date, and positive capacity.
- **Instructor** may not be assigned yet. A section has **zero or one** lead instructor; an instructor can teach **zero or many** sections.
- **Student** may have zero enrollments yet, or enroll in many sections.
- **Enrollment** links **exactly one student with exactly one section**, carrying an enrollment timestamp and status `CONFIRMED`, `WAITLISTED`, or `CANCELLED`.
- Under the initial rule, **each student–section pair has at most one enrollment record**. If cancelling and re-enrolling, the app updates that record's status. Later, if every individual enrollment/cancellation attempt must be preserved separately, the design must be revisited.

The capacity rule in this version is **the count of `CONFIRMED` enrollments does not exceed the section's `capacity`**. `WAITLISTED` and `CANCELLED` enrollments do not occupy seats; this rule must be confirmed with the business owner before implementation.

### 3.1. Proposed ERD

```mermaid
erDiagram
    COURSE ||--o{ SECTION : "opens"
    INSTRUCTOR o|--o{ SECTION : "teaches"
    STUDENT ||--o{ ENROLLMENT : "enrolls"
    SECTION ||--o{ ENROLLMENT : "receives"

    COURSE {
        bigint course_id PK
        string course_code UK
        string title
    }
    INSTRUCTOR {
        bigint instructor_id PK
        string full_name
    }
    STUDENT {
        bigint student_id PK
        string student_code UK
        string full_name
    }
    SECTION {
        bigint section_id PK
        bigint course_id FK
        bigint instructor_id FK
        int capacity
        date start_date
        date end_date
    }
    ENROLLMENT {
        bigint student_id PK,FK
        bigint section_id PK,FK
        datetime registered_at
        string status
    }
```

In this diagram, `UK` indicates a business unique key; diagram labels are illustrative and do not replace `UNIQUE` declarations in the DBMS. `instructor_id` allows `NULL`. For **INSTRUCTOR–SECTION**, `o|` on the instructor side means each section has **0 or 1** instructor; `o{` on the section side means each instructor can lead **0 or many** sections.

### 3.2. Reading Cardinalities in the Right Direction

A frequent mistake is seeing "1:N" without specifying **which object is counted from which side**.

| Relationship | From One Record on the Left | From One Record on the Right |
|---|---|---|
| Course – Section | A course has **0..N sections**. | A section belongs to **exactly 1 course**. |
| Instructor – Section | An instructor teaches **0..N sections**. | A section has **0..1 lead instructor**. |
| Student – Enrollment | A student has **0..N enrollments**. | An enrollment belongs to **exactly 1 student**. |
| Section – Enrollment | A section has **0..N enrollments**. | An enrollment belongs to **exactly 1 section**. |

**Student–Section** is logically **N:M**, implemented via the associative entity `Enrollment`. The link record holds not only two foreign keys, but also its own attributes such as enrollment timestamp and status.

Note: this diagram expresses **the possibility of multiple enrollments**, yet cannot express "at most 2 `CONFIRMED` enrollments when `capacity = 2`." That is a **row-count and status-dependent rule** requiring separate checks.

## 4. Preparing a SQL Schema for Validation

Below is an illustrative schema using standard relational SQL syntax. Literals like `DATE 'YYYY-MM-DD'` and `TIMESTAMP 'YYYY-MM-DD HH:MM:SS'` work in PostgreSQL and several other DBMSs; date/time literals, `CHECK` behavior, constraints, and transactions should be adapted to your actual DBMS.

### 4.1. Core Entity Tables

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_code VARCHAR(20) NOT NULL UNIQUE,
    title VARCHAR(150) NOT NULL
);

CREATE TABLE instructors (
    instructor_id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    student_code VARCHAR(20) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL
);
```

Primary keys `course_id`, `instructor_id`, and `student_id` are technical identifiers; `course_code` and `student_code` remain unique per business rules. This avoids using person names or course titles—which can collide—as keys.

### 4.2. Sections and Enrollments

```sql
CREATE TABLE sections (
    section_id BIGINT PRIMARY KEY,
    course_id BIGINT NOT NULL,
    instructor_id BIGINT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    CHECK (start_date <= end_date),
    FOREIGN KEY (course_id) REFERENCES courses(course_id),
    FOREIGN KEY (instructor_id) REFERENCES instructors(instructor_id)
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    section_id BIGINT NOT NULL,
    registered_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('CONFIRMED', 'WAITLISTED', 'CANCELLED')),
    PRIMARY KEY (student_id, section_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (section_id) REFERENCES sections(section_id)
);
```

Implications to understand:

- `sections.course_id NOT NULL` + foreign key guarantees every section points to an existing course.
- `sections.instructor_id` allows `NULL`; if an instructor ID is provided, the foreign key requires that instructor to exist.
- Composite primary key `(student_id, section_id)` prevents repeating the same student–section pair.
- `CHECK (capacity > 0)` blocks zero or negative capacities.
- `CHECK (start_date <= end_date)` blocks end dates earlier than start dates.
- `CHECK` on `status` blocks unlisted statuses.
- **Nothing in this SQL yet** stops `CONFIRMED` enrollments from exceeding `capacity`, nor prevents overlapping schedules for the same student.

An ERD and `CREATE TABLE` statements are merely a **design hypothesis**. The next step is feeding concrete data to test that hypothesis.

## 5. Building a Small, Purposeful Sample Dataset

Do not just create a few "happy" records with random data. A good dataset deliberately includes **zero-link cases, single-link cases, multi-link cases, optional nulls, differing statuses, and boundary values**.

### 5.1. Entity Data

**Courses**

| course_id | course_code | title |
|---:|---|---|
| 10 | CSDL | Databases |
| 20 | MANG | Computer Networks |
| 30 | AI | Intro to AI |

**Students**

| student_id | student_code | full_name |
|---:|---|---|
| 101 | SV101 | Nguyễn An |
| 102 | SV102 | Trần Bình |
| 103 | SV103 | Lê Chi |

**Instructors**

| instructor_id | full_name |
|---:|---|
| 501 | Ms. Hương |
| 502 | Mr. Nam |

**Sections**

| section_id | course_id | instructor_id | capacity | start_date | end_date |
|---:|---:|---:|---:|---|---|
| 1001 | 10 | 501 | 2 | 2027-01-10 | 2027-03-10 |
| 1002 | 10 | `NULL` | 1 | 2027-03-11 | 2027-05-11 |
| 2001 | 20 | 501 | 3 | 2027-01-12 | 2027-03-12 |

**Enrollments**

| student_id | section_id | status | registered_at |
|---:|---:|---|---|
| 101 | 1001 | CONFIRMED | 2026-12-20 09:00:00 |
| 102 | 1001 | CONFIRMED | 2026-12-20 10:00:00 |
| 101 | 2001 | CONFIRMED | 2026-12-21 08:00:00 |
| 102 | 2001 | CANCELLED | 2026-12-21 08:30:00 |

The dataset includes several **intentional test points**:

- Course `30` **has no sections opened yet**.
- Student `103` **has not enrolled in any section**.
- Instructor `502` **is not assigned to any section**.
- Section `1002` **has no instructor** and **no students**.
- Instructor `501` teaches **two sections**.
- Student `101` has **two enrollments**.
- Section `1001` has **two confirmed students**, **exactly at capacity 2**.
- A cancelled enrollment exists to test `CANCELLED` status while **not occupying a seat**.

### 5.2. Data Loading Statements

```sql
INSERT INTO courses (course_id, course_code, title)
VALUES
    (10, 'CSDL', 'Databases'),
    (20, 'MANG', 'Computer Networks'),
    (30, 'AI', 'Intro to AI');

INSERT INTO students (student_id, student_code, full_name)
VALUES
    (101, 'SV101', 'Nguyễn An'),
    (102, 'SV102', 'Trần Bình'),
    (103, 'SV103', 'Lê Chi');

INSERT INTO instructors (instructor_id, full_name)
VALUES
    (501, 'Ms. Hương'),
    (502, 'Mr. Nam');

INSERT INTO sections (
    section_id, course_id, instructor_id,
    capacity, start_date, end_date
)
VALUES
    (1001, 10, 501, 2, DATE '2027-01-10', DATE '2027-03-10'),
    (1002, 10, NULL, 1, DATE '2027-03-11', DATE '2027-05-11'),
    (2001, 20, 501, 3, DATE '2027-01-12', DATE '2027-03-12');

INSERT INTO enrollments (
    student_id, section_id, registered_at, status
)
VALUES
    (101, 1001, TIMESTAMP '2026-12-20 09:00:00', 'CONFIRMED'),
    (102, 1001, TIMESTAMP '2026-12-20 10:00:00', 'CONFIRMED'),
    (101, 2001, TIMESTAMP '2026-12-21 08:00:00', 'CONFIRMED'),
    (102, 2001, TIMESTAMP '2026-12-21 08:30:00', 'CANCELLED');
```

**Load this data only into a test database.** IDs and codes are hardcoded for predictable comparison; running twice on the same tables will trigger primary key collisions. In practice, reset the test environment or clean scoped data between runs.

## 6. Validating Cardinality and Optionality with Queries

### 6.1. Verifying a Course Can Have 0, 1, or Many Sections

```sql
SELECT c.course_id,
       c.course_code,
       COUNT(s.section_id) AS section_count
FROM courses AS c
LEFT JOIN sections AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id, c.course_code
ORDER BY c.course_id;
```

**Expected Output:**

| course_id | course_code | section_count |
|---:|---|---:|
| 10 | CSDL | 2 |
| 20 | MANG | 1 |
| 30 | AI | 0 |

`LEFT JOIN` preserves courses with zero sections. `COUNT(s.section_id)` counts **actual matching sections**; writing `COUNT(*)` would count the null-padded row for a sectionless course as 1.

This dataset shows **the design permits** a course without sections. It does not prove every real course should be allowed that; domain owners must confirm whether the minimum is `0` or `1`.

### 6.2. Checking Unassigned Instructors and Sections Without Instructors

```sql
SELECT i.instructor_id,
       i.full_name,
       COUNT(s.section_id) AS section_count
FROM instructors AS i
LEFT JOIN sections AS s
    ON s.instructor_id = i.instructor_id
GROUP BY i.instructor_id, i.full_name
ORDER BY i.instructor_id;
```

Result: instructor `501` teaches 2 sections, instructor `502` teaches 0 sections.

To find sections **with no assigned instructor**:

```sql
SELECT section_id, course_id
FROM sections
WHERE instructor_id IS NULL;
```

Expected output: section `1002`.

Note: `instructor_id IS NULL` means **no instructor ID is set**. If data was corrupted due to missing parent rows while FK checks were disabled, `instructor_id` could be non-`NULL` yet fail to match any instructor. A separate reconciliation query is needed to catch that.

### 6.3. Checking Students with Zero and Multiple Enrollments

```sql
SELECT st.student_id,
       st.student_code,
       COUNT(e.section_id) AS enrollment_count
FROM students AS st
LEFT JOIN enrollments AS e
    ON e.student_id = st.student_id
GROUP BY st.student_id, st.student_code
ORDER BY st.student_id;
```

Result: student `101` has 2 rows, `102` has 2 rows, and `103` has 0 rows. Here **cancelled enrollments** are still counted as enrollment records. To count only confirmed enrollments, move `status = 'CONFIRMED'` into the join `ON` condition or use an appropriate aggregate filter.

```sql
SELECT st.student_id
FROM students AS st
LEFT JOIN enrollments AS e
    ON e.student_id = st.student_id
WHERE e.student_id IS NULL;
```

Expected output: `103`. This confirms the model **permits** students without enrollments rather than accidentally dropping unlinked rows.

## 7. Matrix of Valid Data, Invalid Data, and Boundary Cases

A reusable technique is writing a verification table **before** running tests:

| Test ID | Data / Scenario | Expected Outcome | Mechanism to Verify |
|---|---|---|---|
| V01 | Course 30 has 0 sections. | **Accepted.** | Course→Section min cardinality 0. |
| V02 | Student 103 has no enrollments. | **Accepted.** | Student→Enrollment min cardinality 0. |
| V03 | Section 1002 has `instructor_id = NULL`. | **Accepted.** | Instructor link is optional. |
| V04 | Student 101 enrolls in both 1001 and 2001. | **Accepted.** | Student can have many Enrollments. |
| V05 | Two different students enroll in section 1001. | **Accepted.** | Section can have many Enrollments. |
| V06 | Section has `capacity = 1`. | **Accepted.** | Valid lower bound on capacity. |
| E01 | Insert duplicate enrollment `(101,1001)`. | **Rejected.** | Composite primary key. |
| E02 | Insert enrollment for nonexistent student `999`. | **Rejected.** | FK to Student. |
| E03 | Insert enrollment for nonexistent section `9999`. | **Rejected.** | FK to Section. |
| E04 | Create section with `course_id = 999`. | **Rejected.** | FK to Course. |
| E05 | Create section with `instructor_id = 999` (non-`NULL`). | **Rejected.** | FK to Instructor. |
| E06 | Create section with `capacity = 0` or negative. | **Rejected.** | `CHECK (capacity > 0)`. |
| E07 | End date earlier than start date. | **Rejected.** | `CHECK (start_date <= end_date)`. |
| E08 | Enrollment status is `UNKNOWN_STATE`. | **Rejected.** | `CHECK (status IN (...))`. |
| E09 | Two students share the same `student_code`. | **Rejected.** | `UNIQUE` on student code. |
| E10 | Insert enrollment missing `registered_at`. | **Rejected.** | `NOT NULL`. |
| B01 | Exactly `capacity` `CONFIRMED` rows. | **Accepted.** | Equality boundary of capacity rule. |
| B02 | Add 3rd `CONFIRMED` enrollment to capacity-2 section. | **Must reject per business rule.** | Transaction/concurrency logic **not yet in DDL**. |
| B03 | Student cancels then re-enrolls in same section. | **Must align on semantics.** | History and Enrollment key design. |
| B04 | Student enrolls in two overlapping sections. | **Depends on business rule.** | Schedule rule **not yet in DDL**. |

The table clearly highlights **the gap between what current constraints actually block** and what the business expects. An incomplete model can "pass" all FK tests while still failing on capacity or schedule clashes.

### 7.1. Testing a Primary Key Violation

```sql
-- Test in an isolated environment; expect primary key error.
INSERT INTO enrollments (student_id, section_id, registered_at, status)
VALUES (101, 1001, TIMESTAMP '2026-12-22 10:00:00', 'CONFIRMED');
```

Pair `(101,1001)` already exists, so the statement must fail due to `PRIMARY KEY`. If the business **allows multiple enrollments by the same student in the same section**, this failure signals a need to **revise the design**, not casually drop the primary key.

### 7.2. Testing Foreign Key Violations

```sql
-- Student 999 does not exist: expect FK error.
INSERT INTO enrollments (student_id, section_id, registered_at, status)
VALUES (999, 1001, TIMESTAMP '2026-12-22 11:00:00', 'CONFIRMED');

-- Section 9999 does not exist: expect FK error.
INSERT INTO enrollments (student_id, section_id, registered_at, status)
VALUES (101, 9999, TIMESTAMP '2026-12-22 11:30:00', 'CONFIRMED');
```

Run each invalid case in **an independent test**, catch the error, and verify no unintended changes occurred. If the DBMS supports deferred foreign key checks, errors may surface at `COMMIT` rather than at `INSERT`, depending on declaration and configuration.

### 7.3. Testing Lower Bounds and Temporal Conditions

```sql
-- Expect CHECK violation on capacity.
INSERT INTO sections (
    section_id, course_id, instructor_id,
    capacity, start_date, end_date
)
VALUES (3001, 10, NULL, 0, DATE '2027-02-01', DATE '2027-03-01');

-- Expect CHECK violation on dates.
INSERT INTO sections (
    section_id, course_id, instructor_id,
    capacity, start_date, end_date
)
VALUES (3002, 10, NULL, 10, DATE '2027-03-01', DATE '2027-02-01');
```

**`capacity = 0`** must be rejected because the model sets minimum capacity at **1**. **`capacity = 1`** must be allowed. That is **boundary-value testing**, far more effective than testing only 10 or 30.

`start_date <= end_date` means start date **equal to** end date is accepted—a one-day section is valid under the current model. If the business requires sections to span at least two days, the constraint must change; you cannot deduce that just from the names `start_date` and `end_date`.

### 7.4. Transaction Handling When Intentionally Triggering SQL Errors

Never execute a script containing intentional errors and assume subsequent statements run normally. In PostgreSQL, for example, after a SQL error inside a transaction, the transaction enters an aborted state requiring `ROLLBACK` or rolling back to a savepoint before proceeding.

An isolated test pattern:

```sql
-- PostgreSQL: illustrates negative testing inside a transaction.
BEGIN;
SAVEPOINT before_invalid_insert;

-- Expected duplicate-key error:
INSERT INTO enrollments (student_id, section_id, registered_at, status)
VALUES (101, 1001, TIMESTAMP '2026-12-22 10:00:00', 'CONFIRMED');

-- Test runner catches the error, then executes:
ROLLBACK TO SAVEPOINT before_invalid_insert;
ROLLBACK;
```

Your test runner or client must **catch errors cleanly**; some tools abort the entire script on the first error. Error handling and `SAVEPOINT` syntax vary across DBMSs, so the snippet above is not a copy-paste script for every engine.

A negative test passes only when **the expected error type occurs and data remains uncorrupted**. Seeing "SQL threw an error" is not enough: errors from a missing table or dropped connection do not prove a foreign key is working.

## 8. Validating Many-to-Many Relationships and Link Data

### 8.1. Why Must Enrollment Be an Entity?

If the model connected Student directly to Section via an N:M line without a link table, it would be difficult to store **enrollment date** or **status** separately per pair. Creating `Enrollment` gives each link its own data:

```text
Student 101 ── Enrollment(101,1001, CONFIRMED) ── Section 1001
            └─ Enrollment(101,2001, CONFIRMED) ── Section 2001

Student 102 ── Enrollment(102,1001, CONFIRMED) ── Section 1001
            └─ Enrollment(102,2001, CANCELLED) ── Section 2001
```

`status` is an attribute of **the enrollment**, not a fixed property of the student or the section. If a student drops one section while staying in another, the data must represent both statuses independently.

### 8.2. Composite Keys Expose Hidden Business Assumptions

`PRIMARY KEY (student_id, section_id)` asserts: **one student–section pair has at most one enrollment row**.

If the business later requires:

- Student enrolls day 1, cancels day 2, re-enrolls day 3.
- Preserving every status transition for reconciliation.
- Tracking attempt number, actor, and cancellation reason.

then a single `Enrollment` row may **fail to satisfy** history requirements. An alternative design uses `enrollment_id` as key with an `enrollment_events` table, or gives each attempt its own ID alongside a constraint allowing only one active enrollment per pair. "Active" rules and conditional `UNIQUE` enforcement depend on DBMS.

**Counterexample exercise:** ask domain users to sketch the data for cancelling and re-enrolling. If there is no clean place to store both timestamps, revise the model **before building APIs**.

## 9. Edge Cases: `NULL`, Unlinked Rows, and Orphan Records

### 9.1. NULL in Optional Relationships

In `sections.instructor_id`, `NULL` means no instructor assigned yet, making section `1002` valid.

If school policy changes to **every open section must have an instructor**, you do not necessarily jump to `NOT NULL`. You may need a status-dependent rule:

- Sections in `DRAFT` status may lack an instructor.
- Sections in `OPEN` status must have an instructor.

That requires adding a status attribute and matching constraints. A plain `FOREIGN KEY` **does not specify when assignment becomes mandatory**.

### 9.2. Checking Orphan Records on Legacy Imports

When foreign keys are active and data is validated, Enrollment rows pointing to nonexistent students are rejected by the DBMS. However, with **legacy data, staging tables, or periods where checks were disabled**, run reconciliation queries:

```sql
SELECT e.student_id, e.section_id
FROM enrollments AS e
LEFT JOIN students AS st
    ON st.student_id = e.student_id
WHERE st.student_id IS NULL;
```

This query must return **0 rows** on our sample dataset. A similar check using `LEFT JOIN sections` catches nonexistent section IDs.

Do not confuse queries finding **orphan FKs** with queries finding **entities with zero children**:

- "Enrollment references a student missing from `students`" → referential integrity error.
- "Student exists yet has zero enrollments" → completely valid under our ERD.

Both queries can use `LEFT JOIN`, yet **their starting tables and meanings are opposite**.

## 10. Edge Cases: Capacity and Cross-Row Rules

### 10.1. Reconciliation Query for Confirmed Counts

Section `1001` has capacity 2 and currently 2 `CONFIRMED` enrollments. Section `1002` has 0; section `2001` has 1 confirmed and 1 cancelled.

```sql
SELECT s.section_id,
       s.capacity,
       COUNT(e.student_id) AS confirmed_count
FROM sections AS s
LEFT JOIN enrollments AS e
    ON e.section_id = s.section_id
   AND e.status = 'CONFIRMED'
GROUP BY s.section_id, s.capacity
ORDER BY s.section_id;
```

**Expected Output:**

| section_id | capacity | confirmed_count |
|---:|---:|---:|
| 1001 | 2 | 2 |
| 1002 | 1 | 0 |
| 2001 | 3 | 1 |

To find only violating sections:

```sql
SELECT s.section_id,
       s.capacity,
       COUNT(e.student_id) AS confirmed_count
FROM sections AS s
LEFT JOIN enrollments AS e
    ON e.section_id = s.section_id
   AND e.status = 'CONFIRMED'
GROUP BY s.section_id, s.capacity
HAVING COUNT(e.student_id) > s.capacity;
```

On the sample data, the result must be **empty**.

Note carefully: placing `e.status = 'CONFIRMED'` in **`ON`** of the `LEFT JOIN` keeps sections with zero confirmed enrollments. Putting it directly in `WHERE` can **drop zero-enrollment sections**, breaking lower-bound verification.

### 10.2. A Test Showing the Schema Is Not Enough

Suppose we insert student `103` into section `1001` with status `CONFIRMED`. Structurally:

- Student `103` exists.
- Section `1001` exists.
- Pair `(103,1001)` is not a duplicate.
- Status `CONFIRMED` is allowed.

Hence, **the current DDL accepts the row**, even though confirmed count becomes 3, exceeding `capacity = 2`. If tested in a validation environment, **roll back / clean up** test data before continuing.

Conclusion: **the capacity constraint is not yet enforced**. That does not mean FKs or CHECKs are broken; it is a **multi-row rule** that the schema has not encoded.

### 10.3. Why Pre-Insert Checks Fail Under Concurrency

Suppose a section has one seat left. Two enrollment requests arrive simultaneously:

```text
Request A: SELECT COUNT(*) -> 1 seat left
Request B: SELECT COUNT(*) -> 1 seat left
Request A: INSERT CONFIRMED enrollment -> succeeds
Request B: INSERT CONFIRMED enrollment -> succeeds
Outcome: overbooked beyond capacity
```

To enforce the rule, the system needs an appropriate **transaction boundary and concurrency mechanism**. One pattern **serializes seat allocation per section**, e.g., on a DBMS supporting row locks:

```text
BEGIN
  Lock the Section row for the target section.
  Count CONFIRMED enrollments for that section after acquiring the lock.
  If confirmed >= capacity -> reject.
  If seats remain -> insert/update enrollment.
  COMMIT.
```

This pattern is safe only when **every flow changing seat counts** (enroll, cancel, transfer, change capacity) follows a consistent coordination protocol, and DBMS locking/isolation guarantees match assumptions. Alternatives include **conditional atomic counter updates**, or suitable isolation levels paired with retries; each carries its own costs and risks.

Never conclude "the ERD is complete because we have `capacity INTEGER CHECK (capacity > 0)`." That constraint **only validates that declared capacity is positive**, not that enrollment counts stay within capacity.

## 11. Edge Cases: Time, History, and Changing Rules

### 11.1. Start Date and End Date

With `CHECK (start_date <= end_date)`:

| start_date | end_date | Expectation |
|---|---|---|
| 2027-01-10 | 2027-03-10 | Valid. |
| 2027-01-10 | 2027-01-10 | Valid under current rule. |
| 2027-03-10 | 2027-01-10 | Rejected. |
| `NULL` | 2027-03-10 | Rejected by `NOT NULL`. |

If the business requires a section to span at least one **full** day or at least 10 meetings, `start_date`/`end_date` alone cannot verify that. You may need **class meetings (`SessionMeeting`)** and dedicated validation rules.

### 11.2. Schedule Conflicts Cannot Always Be Expressed with Foreign Keys

Student `101` is enrolled in both `1001` and `2001`; their date ranges **overlap**. That can be completely valid because overlapping term dates do not mean **individual class session times** collide.

If the school forbids enrolling in two sections whose **sessions meet at the same time**, you must model meeting days/times and sessions rather than guessing from `start_date`/`end_date`. You then test interval overlap edge cases, including:

- Two sessions **touching at the boundary** (one ends at 10:00, next begins at 10:00): allowed or not?
- Partially overlapping sessions.
- Sessions crossing midnight or shifting across time zones.
- Schedules changing after students have already enrolled.

This validation reveals **missing entities/attributes**, not just missing SQL queries.

### 11.3. Data Deletion and Retaining History

Ask: "Can a student with enrollment history be deleted?" Under default DBMS FK behavior, deleting a student referenced by Enrollment rows is blocked unless another action is configured.

Business options:

- **Reject deletion** if history must be preserved.
- **Soft delete** on the Student entity.
- **Controlled anonymization or archival** satisfying applicable regulations.
- **Cascade delete** only when the business owner confirms losing child records is valid.

No single option fits every system. Testing "delete a student with many enrollments" is a **mandatory edge-case discussion** before choosing `ON DELETE CASCADE` or other FK actions.

## 12. Validating Models with Counterexample Thinking

To uncover gaps, do not ask only "can the model store standard data?" Try posing requirements that the current design **cannot represent** or **misrepresents**.

### 12.1. Four Useful Categories of Counterexamples

| Category | Test Questions | Typical Modeling Flaws Exposed |
|---|---|---|
| **Multiplicity** | Zero children? One? Two? One million? | Confusing 0..N with 1..N; hardcoding fixed limits with repeating columns. |
| **Optionality** | Can instructor be missing? Can an instructor have no sections? | Misplaced `NOT NULL`; mandatory rule in business yet nullable in schema. |
| **Identity** | Two entities with the same name? Code changes? Re-creating a cancelled link? | Using names as keys, missing candidate keys, inability to retain multiple occurrences. |
| **Time & Concurrency** | Two simultaneous requests? Schedule edits? Is old data still valid? | Missing transaction rules, history, effective timestamps, or contention safeguards. |

### 12.2. Questions to Ask Domain Stakeholders

For the training domain, ask specifically:

- Can a course go unscheduled for an entire term?
- Can a section be published before an instructor is assigned? If so, what is the deadline?
- Can a student enroll in the same section twice in the same term? If cancelling and re-enrolling, how many historical records must be kept?
- Do `WAITLISTED` entries occupy seats? When promoted to `CONFIRMED`, how is the seat claimed?
- Once full, are admin overrides permitted? If so, where are approver, reason, and timestamp stored?
- Can a section change its course, instructor, reduce capacity, or shift schedules after students have enrolled?
- When a student withdraws from school, is their account deleted, and what academic history must remain?

Document answers as **testable rules with expected outcomes**, not informal personal notes.

## 13. Running a Repeatable Validation Loop

Good validation is an **iterative loop** across design, sample data, and domain feedback:

```mermaid
flowchart TD
    A["Lock business rules"] --> B["Draw ERD and determine cardinalities"]
    B --> C["Translate into schema and constraints"]
    C --> D["Create purposeful sample dataset"]
    D --> E["Run valid, invalid, and boundary cases"]
    E --> F{"Do results match requirements?"}
    F -->|"No"| G["Diagnose: wrong ERD, missing constraint, or missing transaction control"]
    G --> B
    F -->|"Yes"| H["Test history, concurrency, migrations, and integration"]
    H --> I["Save test suite for regression"]
```

Practical steps:

1. **Write rules as testable assertions.** E.g., "Each Section belongs to one Course", "A Student may have 0 Enrollments".
2. **Draft the ERD and map tables/keys.** Document directions, `NULL` rules, uniqueness pairs, and identifier scopes.
3. **Create minimal fixtures.** Use fixed IDs, deliberately including unlinked rows, multi-link rows, `NULL`s, alternate statuses, and boundary values.
4. **Write positive tests.** Valid cases must succeed and queries return expected rows.
5. **Write negative tests.** Invalid cases must fail specifically due to the right FK/PK/`CHECK`/`UNIQUE`, not just any SQL error.
6. **Reconcile rules lacking direct constraints.** Use violation-detection queries and application/transaction tests, especially for capacity, schedules, and history.
7. **Test concurrency and error flows.** Two concurrent enrollments; timeout at `COMMIT`; request retries; editing capacity while learners are enrolled.
8. **Test data evolution.** Deleting/changing keys, migrating legacy data, tightening an optional rule to mandatory while preserving integrity.
9. **Package regression tests.** Whenever the ERD or migrations change, re-run existing cases and add new counterexamples.

### 13.1. Do Not Rely Only on Manual Checks

Sample datasets and SQL checks can become automated **integration tests** in your CI pipeline. Each test should define:

- **Given:** existing rows and active constraints.
- **When:** insert, update, delete, or query executed.
- **Then:** success, exact error type, row count, row content, or post-`ROLLBACK` state.
- **Evidence:** SQLSTATE/error code, query output, affected row counts, and post-test reconciliation.

Keep tests **isolated and repeatable** via a test database, transaction rollback, dedicated test schemas, or recreated environments. Never let an intentional invalid-insert test corrupt fixtures for later tests.

### 13.2. Classifying Failures to Fix the Right Layer

| Test Outcome | Possible Cause | Fix |
|---|---|---|
| Valid data rejected by FK/`NOT NULL`. | Wrong optionality direction or wrong write order. | Review rules; adjust ERD/column or fix transaction write order. |
| Duplicate data accepted. | Missing `UNIQUE` or wrong key scope. | Identify candidate key and add the proper constraint. |
| Data satisfies column checks yet violates business rules. | Cross-row rule unenforced. | Add transactions, coordination logic, triggers, or redesign. |
| Cannot store a second enrollment after cancellation. | Model only keeps one current link row. | Clarify history needs; add event/attempt entities. |
| Unlinked test fixtures vanish from reports. | `INNER JOIN` or filter dropped 0-link rows. | Use `LEFT JOIN` / `NOT EXISTS` and count the right linked column. |
| Wrong results under concurrent requests. | Race condition or insufficient isolation/locking. | Test and fix transaction boundaries, conflict handling, and retries. |

## 14. Self-Check Exercises

**Scenario 1 — Optional Relationship.** The diagram says a section has **0 or 1 instructor**, yet `sections.instructor_id` was declared `NOT NULL`. Which test case catches the mismatch?

**Hint:** create a section without an instructor. Business rules say it should succeed, yet the schema rejects it; reconcile and fix either column optionality or the business spec.

**Scenario 2 — Counting Links with LEFT JOIN.** A course has no sections. Why might `COUNT(*)` in a `LEFT JOIN` query return 1 while `COUNT(s.section_id)` returns 0?

**Hint:** `LEFT JOIN` emits a row for the sectionless course with `NULL`s on the `sections` side; `COUNT(*)` counts rows, whereas `COUNT(s.section_id)` ignores `NULL`.

**Scenario 3 — N:M Relationship.** A student takes three sections, and each section has many students. Should we add `section_1`, `section_2`, `section_3` columns to `students`?

**Hint:** no. An `enrollments` table links the two entities cleanly for variable counts, storing status and timestamp per enrollment.

**Scenario 4 — Duplicate Pair.** Two `enrollments` rows share `student_id = 101` and `section_id = 1001`. Under the current model, what error occurs?

**Hint:** composite primary key violation. If the business truly needs multiple enrollments per pair, adopt a controlled history model rather than dropping constraints arbitrarily.

**Scenario 5 — Capacity.** Section 1001 has `capacity = 2` and currently 2 `CONFIRMED` rows. When inserting a third `CONFIRMED` row with a valid student and non-duplicate key pair, does `CHECK (capacity > 0)` stop it?

**Hint:** no. That `CHECK` only verifies **capacity is positive**, without counting `Enrollment` rows. Enforce capacity via concurrency-safe transactions.

**Scenario 6 — Cancel and Re-Enroll.** The business owner wants reports on **every enrollment, cancellation, and re-enrollment**. Does a single `Enrollment` row holding only current status suffice?

**Hint:** insufficient. Model events or individual attempts, defining the link to current state and an active-only uniqueness rule.

**Scenario 7 — Orphan Records.** A query `enrollments LEFT JOIN students` finds a student ID with no match. Should this be called a "student with no enrollments"?

**Hint:** no. That is an enrollment referencing a nonexistent student—an integrity error; "student with no enrollments" is a row in `students` with no matching row in `enrollments`.

**Scenario 8 — Date Boundary.** A section has `start_date = end_date`. `CHECK (start_date <= end_date)` accepts it. Is that wrong?

**Hint:** not enough info to call it wrong. Under the current rule, one-day sections are allowed. If at least two days are required, update the requirement and constraint accordingly.

**Scenario 9 — Instructor Teaching Two Sections.** Table `sections` uses `instructor_id` as FK; one instructor teaches two sections. Should `UNIQUE(instructor_id)` be added?

**Hint:** no. `UNIQUE` would forbid an instructor from being referenced by multiple sections, turning 1:N into a 1:1 cap across non-`NULL` values.

**Scenario 10 — Race Condition.** Two people register for the last seat; both run `SELECT COUNT(*)` and see 1 seat left. Why is testing single requests sequentially insufficient?

**Hint:** under parallel execution, both can pass the check before writing. Concurrency tests and proper synchronization/transactions are needed, not just static fixture checks.

**Scenario 11 — Deleting Data.** A student completed many courses. A user requests removing the student from active lists. Should `ON DELETE CASCADE` wipe all Enrollments?

**Hint:** cannot decide without asking about academic history, retention mandates, and deletion rules. Inactive status or protected historical structures may be needed.

**Scenario 12 — Negative Test Failing for the Wrong Reason.** A test expects PK to block a duplicate enrollment, yet SQL fails because `enrollments` table was never created. Does the test pass?

**Hint:** no. Verify **the exact expected constraint error**, confirm schema and fixtures are set up, and check post-test data state.

## Summary

**Validating diagrams with sample data and edge cases** turns an ERD from a pleasant-looking drawing into a model **capable of surviving concrete scenarios**. Test not just normal rows, but **0, 1, and many links; `NULL`s; duplicate keys; missing references; boundary values; cancel/re-enroll; history deletion; and concurrent writes**.

Good sample data pairs with **domain-confirmed expected outcomes**, testable SQL constraints, reconciliation queries, and regression tests. Rules like foreign keys and uniqueness can be enforced directly by the DBMS; cross-row, temporal, or multi-transaction rules require additional design and coordination.

The guiding principle is: **do not ask only "can the ERD draw this situation?"—ask "what data proves it right, what data breaks it, and what mechanism truly prevents invalid states from being saved?"** That is the foundation for moving from entity modeling to reliable tables, keys, integrity constraints, SQL, transactions, and database operations.
