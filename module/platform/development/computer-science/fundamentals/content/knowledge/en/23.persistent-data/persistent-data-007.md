# Querying, Filtering, Joining, Grouping, and Aggregating Data

A learning platform stores students, courses, lessons, enrollments, completion status, and submissions in a database. Administrators ask: **how many students are in each course?**, **which learners have not completed any lesson yet?**, **what is the average score across graded attempts only?**, **which courses have zero enrollments?**, and **why did one report count double the number of students?**. Answering those questions takes more than durable storage—it requires **semantically accurate queries**.

In relational databases, SQL provides core operations:

- **Projecting and computing columns:** `SELECT`, expressions, and aliases.
- **Filtering rows:** `WHERE`, comparisons, boolean logic, ranges, and `NULL` handling.
- **Combining tables:** `JOIN` on keys, relationships, and join predicates.
- **Grouping:** `GROUP BY` forming groups per key values.
- **Aggregating:** `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, and conditional aggregates.
- **Filtering groups:** `HAVING`, distinct from row-level `WHERE`.

These operations correspond directly to computer science ideas: **sets and multisets (*bags*)**, mappings, relations, filtering, reduction, algorithm correctness, complexity, and data structures. They also connect to how a DBMS manages **storage pages, indexes, execution plans, transactions, and access control**.

This lesson belongs to the **Persistent Data** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. Primary examples use SQL close to **PostgreSQL**, while flagging differences across PostgreSQL, SQLite, MySQL, and other engines. All student names and records are **illustrative sample data**, not real user data.

## Learning Objectives

After this lesson, you can:

1. Read a schema's primary keys, foreign keys, and identify each table's **grain**.
2. Write `SELECT`, `WHERE`, `ORDER BY`, and `DISTINCT`, contrasting **bag semantics** with mathematical sets.
3. Explain the **logical processing order** of an SQL query and the roles of `WHERE`, `GROUP BY`, `HAVING`, and `SELECT`.
4. Use `INNER JOIN`, `LEFT JOIN`, `RIGHT JOIN`, `FULL OUTER JOIN`, `CROSS JOIN`, and self-joins appropriately.
5. Spot distortions caused by **one-to-many**, **many-to-many**, missing `ON` conditions, or joining multiple detail tables directly.
6. Aggregate accurately with `COUNT(*)`, `COUNT(column)`, `COUNT(DISTINCT ...)`, `SUM`, `AVG`, `MIN`, and `MAX` alongside `NULL`.
7. Use `GROUP BY`, `HAVING`, `CASE`, `FILTER`, CTEs, and subqueries to build clear reports.
8. Compute completion rates, averages, and incomplete counts without **double counting** or **division by zero**.
9. Distinguish `WHERE` from `ON` in outer joins, and `NOT EXISTS` from `NOT IN` when `NULL` may appear.
10. Read the basics of **execution plans**, indexes, selectivity, and join/group cost.
11. Understand how isolation, snapshots, parameterized queries, and authorization affect report correctness.
12. Test queries on edge-case data and verify answers by reasoning over keys, row counts, and invariants.

## 1. From Persistent Data to Meaningful Queries

**Persistent data** is stored by mechanisms designed to outlive a single variable or process run under chosen storage/transaction guarantees. SQL does not automatically make every read **globally freshest**; data visibility also depends on transactions, isolation, replication, caches, and system policies.

### 1.1. Tables, Rows, Columns, and Data Types

A table defines **columns** with types/constraints and **rows** holding values. For example:

| student_id | full_name | region |
| ---: | --- | --- |
| 1 | An | Hà Nội |
| 2 | Bình | TP.HCM |
| 3 | Chi | Đà Nẵng |
| 4 | Dũng | TP.HCM |

`student_id` is the logical identifier. `full_name` can collide across learners and is **not a reliable primary key** merely because four sample names happen to differ.

### 1.2. Primary Keys and Foreign Keys

- **Primary key (PK):** uniquely identifies each row under table rules, disallowing null key values.
- **Foreign key (FK):** referential constraint pointing to a matching parent key per DBMS rules.
- **Unique constraint:** forbids duplicate value combinations, with `NULL` semantics varying by DBMS/syntax.
- **Check constraint:** validates a row-level expression on modified rows; watch SQL three-valued logic with `NULL`.

Constraints support **integrity** without replacing all multi-table business rules.

### 1.3. Table Grain

Grain answers: **what does a single row represent?**

| Table | One row represents |
| --- | --- |
| `students` | One student |
| `courses` | One course |
| `lessons` | One lesson belonging to a course |
| `enrollments` | One student–course enrollment link |
| `lesson_progress` | One completed student–lesson pair |
| `submissions` | One submission attempt (multiple allowed per lesson) |

Counting rows on tables of **different grain** answers different questions. This is the foundation for avoiding reports that are "syntactically valid yet semantically wrong."

## 2. Shared Schema Across the Learning Platform

To keep examples consistent, we use a compact six-table schema:

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : registers
    COURSES ||--o{ ENROLLMENTS : has
    COURSES ||--o{ LESSONS : contains
    STUDENTS ||--o{ LESSON_PROGRESS : completes
    LESSONS ||--o{ LESSON_PROGRESS : completed_by
    STUDENTS ||--o{ SUBMISSIONS : submits
    LESSONS ||--o{ SUBMISSIONS : receives
```

### 2.1. Table DDL (PostgreSQL Example)

```sql
CREATE TABLE students (
    student_id INTEGER PRIMARY KEY,
    full_name  TEXT NOT NULL,
    region     TEXT NOT NULL
);

CREATE TABLE courses (
    course_id INTEGER PRIMARY KEY,
    title     TEXT NOT NULL
);

CREATE TABLE lessons (
    lesson_id INTEGER PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(course_id),
    title     TEXT NOT NULL
);

CREATE TABLE enrollments (
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    course_id  INTEGER NOT NULL REFERENCES courses(course_id),
    enrolled_at DATE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);

CREATE TABLE lesson_progress (
    student_id INTEGER NOT NULL REFERENCES students(student_id),
    lesson_id  INTEGER NOT NULL REFERENCES lessons(lesson_id),
    completed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (student_id, lesson_id)
);

CREATE TABLE submissions (
    submission_id INTEGER PRIMARY KEY,
    student_id    INTEGER NOT NULL REFERENCES students(student_id),
    lesson_id     INTEGER NOT NULL REFERENCES lessons(lesson_id),
    submitted_at  TIMESTAMPTZ NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('PENDING', 'GRADED')),
    points        INTEGER CHECK (points BETWEEN 0 AND 10),
    CHECK (
        (status = 'PENDING' AND points IS NULL)
        OR (status = 'GRADED' AND points IS NOT NULL)
    )
);
```

Here `lesson_progress` carries composite PK **`(student_id, lesson_id)`**, representing at most **one active completion record** per student per lesson. By contrast, `submissions` uses its own `submission_id`, permitting **multiple attempts per lesson**.

**Limit of this illustrative schema:** FKs ensure the referenced student and lesson exist, yet **do not enforce that the student enrolled in the course owning that lesson**. If required, enforce it via constraints, transactions, or validation rather than assuming those FKs suffice.

### 2.2. Sample Data

```sql
INSERT INTO students (student_id, full_name, region) VALUES
    (1, 'An',   'Hà Nội'),
    (2, 'Bình', 'TP.HCM'),
    (3, 'Chi',  'Đà Nẵng'),
    (4, 'Dũng', 'TP.HCM');

INSERT INTO courses (course_id, title) VALUES
    (10, 'Python cơ bản'),
    (20, 'SQL nhập môn'),
    (30, 'Thuật toán');

INSERT INTO lessons (lesson_id, course_id, title) VALUES
    (101, 10, 'Biến và kiểu dữ liệu'),
    (102, 10, 'Hàm và tham số'),
    (201, 20, 'SELECT và WHERE'),
    (202, 20, 'JOIN và GROUP BY'),
    (301, 30, 'Độ phức tạp');

INSERT INTO enrollments (student_id, course_id, enrolled_at) VALUES
    (1, 10, DATE '2026-11-01'),
    (1, 20, DATE '2026-11-02'),
    (2, 10, DATE '2026-11-01'),
    (2, 20, DATE '2026-11-03'),
    (3, 20, DATE '2026-11-04'),
    (4, 30, DATE '2026-11-05');

INSERT INTO lesson_progress (student_id, lesson_id, completed_at) VALUES
    (1, 101, TIMESTAMPTZ '2026-11-07 09:00:00+00'),
    (1, 102, TIMESTAMPTZ '2026-11-07 10:00:00+00'),
    (1, 201, TIMESTAMPTZ '2026-11-08 09:00:00+00'),
    (2, 101, TIMESTAMPTZ '2026-11-08 10:00:00+00'),
    (2, 201, TIMESTAMPTZ '2026-11-09 09:00:00+00'),
    (2, 202, TIMESTAMPTZ '2026-11-09 10:00:00+00'),
    (3, 201, TIMESTAMPTZ '2026-11-10 09:00:00+00');

INSERT INTO submissions
    (submission_id, student_id, lesson_id, submitted_at, status, points)
VALUES
    (1001, 1, 101, TIMESTAMPTZ '2026-11-11 09:00:00+00', 'GRADED', 8),
    (1002, 1, 101, TIMESTAMPTZ '2026-11-12 09:00:00+00', 'GRADED', 10),
    (1003, 2, 101, TIMESTAMPTZ '2026-11-11 10:00:00+00', 'GRADED', 7),
    (1004, 2, 201, TIMESTAMPTZ '2026-11-12 10:00:00+00', 'PENDING', NULL),
    (1005, 3, 201, TIMESTAMPTZ '2026-11-13 09:00:00+00', 'GRADED', 9);
```

Subsequent queries **assume these six tables hold this exact dataset** with no concurrent edits during manual tracing. No live SQL execution is needed to follow the reasoning.

### 2.3. Data Summary by Grain

| Table | Row count | Notable detail |
| --- | ---: | --- |
| `students` | 4 | Two learners in TP.HCM |
| `courses` | 3 | Python, SQL, Algorithms |
| `lessons` | 5 | Python 2 lessons, SQL 2 lessons, Algorithms 1 lesson |
| `enrollments` | 6 | An and Bình each enrolled in 2 courses |
| `lesson_progress` | 7 | Dũng has completed zero lessons |
| `submissions` | 5 | An submitted lesson 101 twice; one attempt is pending grading |

## 3. `SELECT`: Projecting Columns and Computing Expressions

`SELECT` specifies the expressions forming output columns:

```sql
SELECT student_id, full_name
FROM students;
```

Output as a **row set**:

| student_id | full_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dũng |

**Without `ORDER BY`, result row order is not guaranteed** by SQL to be stable or PK-ordered, even if a quick test happens to print PK order.

### 3.1. Column Aliases (`AS`)

```sql
SELECT
    student_id AS id,
    full_name AS name
FROM students;
```

`AS` renames columns **in the query output**, never altering stored table column names.

### 3.2. Expressions in `SELECT`

```sql
SELECT
    submission_id,
    points,
    points * 10 AS score_percent
FROM submissions
WHERE status = 'GRADED';
```

Because `points` spans 0–10, `points * 10` yields a percentage under an **illustrative convention**—simply an expression transformation, not a claim that real grading always uses a 10-point scale.

### 3.3. Downsides of `SELECT *`

`SELECT *` is handy for quick exploration on tiny tables, yet in APIs/production it can:

- Transfer more bytes than needed.
- Accidentally expose sensitive columns added in later migrations.
- Break callers relying on positional column counts or order.
- Defeat index-only scans depending on the DBMS.

For durable queries, **list explicit columns** paired with authorization checks.

## 4. SQL Operates on Multisets (*Bags*), Not Always Sets

Mathematically, a set has no duplicate elements. Standard SQL `SELECT` outputs can contain **duplicate rows** whenever multiple source rows project to identical values.

```sql
SELECT region
FROM students;
```

This returns four rows where `TP.HCM` appears **twice** because Bình and Dũng share that region.

### 4.1. `DISTINCT` Deduplicates Selected Output Tuples

```sql
SELECT DISTINCT region
FROM students
ORDER BY region;
```

Result has three distinct regions. `DISTINCT` applies across the **entire tuple of `SELECT` expressions**, not individual columns when multiple columns are selected.

### 4.2. `DISTINCT` Does Not Repair a Broken `JOIN`

If a bad join multiplies rows, slapping `DISTINCT` on top **masks the symptom** without fixing the underlying relationship—especially when `SUM` or `AVG` already inflated.

Whenever duplicates surprise you, check:

1. What is the intended grain of one output row?
2. Which key identifies an output row?
3. Is the join one-to-one, one-to-many, or many-to-many?
4. Are duplicates legitimate domain events (multiple attempts) or an unintended join fan-out?

### 4.3. `UNION` vs. `UNION ALL`

```sql
SELECT student_id FROM enrollments WHERE course_id = 10
UNION
SELECT student_id FROM enrollments WHERE course_id = 20;
```

`UNION` deduplicates combined rows; `UNION ALL` preserves all rows from both branches. On our sample data, `UNION` returns `{1, 2, 3}`, whereas `UNION ALL` returns `{1, 2, 1, 2, 3}` as a bag (order unguaranteed).

When duplicates are wanted or guaranteed impossible, `UNION ALL` avoids deduplication work—only use it when **aligned with business semantics**.

## 5. `WHERE`: Filtering Rows Before Grouping

`WHERE` keeps rows matching a logical predicate:

```sql
SELECT student_id, full_name
FROM students
WHERE region = 'TP.HCM'
ORDER BY student_id;
```

| student_id | full_name |
| ---: | --- |
| 2 | Bình |
| 4 | Dũng |

### 5.1. Comparisons and Boolean Logic

```sql
SELECT submission_id, student_id, points
FROM submissions
WHERE status = 'GRADED'
  AND points >= 8
ORDER BY submission_id;
```

Matching submissions have scores **8, 10, 9** (IDs 1001, 1002, 1005).

`AND` requires both conditions; `OR` requires at least one; `NOT` negates under SQL's three-valued logic.

### 5.2. Use Parentheses When Combining `AND` and `OR`

```sql
SELECT submission_id, status, points
FROM submissions
WHERE (status = 'GRADED' AND points >= 9)
   OR (status = 'PENDING');
```

Omitting parentheses makes conditions harder to read and brittle during edits. `AND` binds tighter than `OR` normally; **parentheses make intent unmistakable**.

### 5.3. `IN` and `BETWEEN`

```sql
SELECT student_id, full_name
FROM students
WHERE region IN ('Hà Nội', 'Đà Nẵng');
```

`IN` tests set/relation membership per SQL semantics. `BETWEEN a AND b` is **inclusive of both endpoints** in standard comparisons:

```sql
SELECT submission_id, points
FROM submissions
WHERE points BETWEEN 8 AND 10;
```

With datetimes, "inclusive end day" `BETWEEN` causes notorious bugs when values carry **hours/minutes/seconds**; prefer **half-open intervals** shown below.

### 5.4. `LIKE` and Wildcards

```sql
SELECT full_name
FROM students
WHERE full_name LIKE 'B%';
```

`%` matches any sequence of characters; `_` matches a single character under `LIKE`. Case sensitivity and index usage depend on DBMS, collation, and config. PostgreSQL's `ILIKE` is a case-insensitive extension, **not universal SQL syntax**.

## 6. `NULL` and Three-Valued Logic

In SQL, `NULL` represents **missing/unknown contextually**—never zero, empty string, or `FALSE`.

### 6.1. Never Compare `NULL` Using `=`

**Wrong for finding ungraded attempts:**

```sql
SELECT submission_id
FROM submissions
WHERE points = NULL;
```

Comparing anything to `NULL` yields **UNKNOWN**, so zero rows pass `WHERE`.

**Correct:**

```sql
SELECT submission_id
FROM submissions
WHERE points IS NULL;
```

On sample data, returns **1004**.

### 6.2. Three Truth Values: `TRUE`, `FALSE`, `UNKNOWN`

| Expression | Result |
| --- | --- |
| `5 = 5` | TRUE |
| `5 = 6` | FALSE |
| `5 = NULL` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `NOT UNKNOWN` | UNKNOWN |
| `TRUE AND UNKNOWN` | UNKNOWN |
| `FALSE AND UNKNOWN` | FALSE |
| `TRUE OR UNKNOWN` | TRUE |

`WHERE` retains rows evaluating strictly to **TRUE**, filtering out both **FALSE** and **UNKNOWN**.

### 6.3. Use `COALESCE` Judiciously

```sql
SELECT
    submission_id,
    COALESCE(points, 0) AS points_for_display
FROM submissions;
```

`COALESCE` returns the first non-null value, displaying pending submissions as `0`. If readers mistake `0` for an actual graded score of zero, the report misleads.

For ungraded work, it is usually cleaner to **keep `NULL` and render "not yet graded"**, substituting `0` only if business rules explicitly demand it.

### 6.4. `NULL` in Grouping and Uniqueness

`GROUP BY` and `DISTINCT` group `NULL`s together via specialized equality/grouping rules different from predicate `NULL = NULL`. Never assume `=` rules explain `GROUP BY` or `DISTINCT`.

## 7. Filtering Dates and Timestamps Properly

Suppose a query wants submissions on **November 12, 2026** in a chosen timezone. Writing `submitted_at = DATE '2026-11-12'` fails when timestamps include time-of-day.

### 7.1. Half-Open Intervals

```sql
SELECT submission_id, submitted_at
FROM submissions
WHERE submitted_at >= TIMESTAMPTZ '2026-11-12 00:00:00+00'
  AND submitted_at <  TIMESTAMPTZ '2026-11-13 00:00:00+00'
ORDER BY submitted_at, submission_id;
```

Sample output: **1002 and 1004**.

`[start, end)` includes the start instant and **excludes the end instant**, catching fractional seconds up to midnight cleanly.

### 7.2. Business Dates Depend on Timezones

The interval above defines a **UTC day**, not Vietnam local time. Reporting "Nov 12 in Ho Chi Minh City" means computing boundaries in `Asia/Ho_Chi_Minh` and converting to instants.

Never silently rely on the app server's local OS timezone when serving multi-region users.

### 7.3. Avoid Wrapping Indexed Columns in Functions Unnecessarily

```sql
-- Watch performance on indexed timestamp columns:
WHERE DATE(submitted_at) = DATE '2026-11-12'
```

Wrapping `submitted_at` can depend on **session timezone** for `TIMESTAMPTZ` casts and block standard B-tree range scans unless an expression index matches. Direct range bounds are both clearer and **index-friendly** (though planners still weigh selectivity/cost).

## 8. `ORDER BY` and Stable Pagination

`ORDER BY` defines output ordering:

```sql
SELECT submission_id, student_id, submitted_at
FROM submissions
ORDER BY submitted_at DESC, submission_id DESC;
```

Adding a unique secondary sort key breaks ties cleanly. Without one, rows sharing `submitted_at` can shuffle across runs.

### 8.1. `ASC` and `DESC`

- `ASC`: ascending.
- `DESC`: descending.
- Where `NULL` sorts depends on DBMS and optional `NULLS FIRST` / `NULLS LAST` clauses.

### 8.2. `LIMIT`/`OFFSET`

```sql
SELECT submission_id, submitted_at
FROM submissions
ORDER BY submitted_at DESC, submission_id DESC
LIMIT 2 OFFSET 0;
```

PostgreSQL and many DBMSs use `LIMIT` and `OFFSET`; standard SQL `FETCH FIRST` syntax varies by engine.

### 8.3. Large Offsets Can Be Costly

The DB still typically scans and discards `OFFSET` rows before returning the requested page. For deep pagination, consider **keyset pagination** along the sort key:

```sql
-- Next page after received cursor (submitted_at, submission_id).
SELECT submission_id, student_id, submitted_at
FROM submissions
WHERE (submitted_at, submission_id)
    < (TIMESTAMPTZ '2026-11-12 09:00:00+00', 1002)
ORDER BY submitted_at DESC, submission_id DESC
LIMIT 2;
```

Row-value tuple comparisons use PostgreSQL syntax suited here to **non-null** descending keys. Other DBMSs express equivalent inequality predicates per dialect.

**Both OFFSET and keyset pagination remain affected by concurrent inserts/deletes**; keyset avoids duplicate shifts on inserts yet is not a cross-request snapshot isolation lock.

## 9. Logical Evaluation Order of an SQL Query

The order clauses are **written** differs from the **logical** order used to reason about results:

```sql
SELECT
    c.course_id,
    COUNT(e.student_id) AS students_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
WHERE c.course_id >= 10
GROUP BY c.course_id
HAVING COUNT(e.student_id) >= 1
ORDER BY students_count DESC, c.course_id
LIMIT 10;
```

Logical flow:

```mermaid
flowchart TD
    A["FROM / JOIN / ON"] --> B["WHERE: filter rows"]
    B --> C["GROUP BY: form groups"]
    C --> D["HAVING: filter groups"]
    D --> E["SELECT: expressions, aggregates, aliases"]
    E --> F["DISTINCT if present"]
    F --> G["ORDER BY"]
    G --> H["OFFSET / LIMIT, FETCH"]
```

**This is a semantic reasoning model**, not a mandate that the physical engine execute sequentially in that order. Optimizers push predicates down, reorder joins, and exploit indexes as long as logical semantics stay preserved.

### 9.1. `WHERE` Cannot Filter Aggregates

```sql
-- Semantically invalid for the intent:
SELECT course_id, COUNT(*) AS n
FROM enrollments
WHERE COUNT(*) >= 2
GROUP BY course_id;
```

`WHERE` filters **input rows** prior to grouping; `COUNT(*) >= 2` belongs in **`HAVING`** after grouping.

### 9.2. Aliases and Scope

In many SQL dialects, `SELECT` alias `n` works in `ORDER BY`, cannot be referenced in `WHERE`, and may or may not work in `HAVING` depending on name-resolution rules.

Using **CTEs or subqueries** clarifies filtering on computed metrics cleanly.

### 9.3. Physical Order Is Chosen by the Optimizer

A physical `JOIN` may execute as a **nested-loop**, **hash join**, or **merge join**; `GROUP BY` may use **hash aggregate** or **sort aggregate**. None guarantees output ordering without `ORDER BY`.

## 10. `INNER JOIN`: Matching Rows That Satisfy a Condition

`INNER JOIN` pairs rows satisfying the `ON` predicate:

```sql
SELECT
    e.student_id,
    s.full_name,
    e.course_id,
    c.title AS course_title
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
ORDER BY e.student_id, e.course_id;
```

Result:

| student_id | full_name | course_id | course_title |
| ---: | --- | ---: | --- |
| 1 | An | 10 | Python cơ bản |
| 1 | An | 20 | SQL nhập môn |
| 2 | Bình | 10 | Python cơ bản |
| 2 | Bình | 20 | SQL nhập môn |
| 3 | Chi | 20 | SQL nhập môn |
| 4 | Dũng | 30 | Thuật toán |

### 10.1. `ON` Expresses the Relationship

`ON s.student_id = e.student_id` matches rows belonging to the **same student**. Omitting or miswriting it generates Cartesian blowups pairing unrelated rows.

### 10.2. Foreign Keys and `JOIN` Are Not the Same Concept

FKs are **storage constraints**; `JOIN` is a **query operation**. SQL lets you join on arbitrary columns, yet joining along true key links avoids mistakenly pairing homonymous students.

### 10.3. `INNER JOIN` Drops Unmatched Rows

If a course has zero enrollments, `courses INNER JOIN enrollments` **drops that course**. To report courses with 0 students, use `LEFT JOIN`.

## 11. Join Cardinality: One-to-One, One-to-Many, Many-to-Many

Suppose table A has `m` rows and B has `n` rows. An unfiltered `CROSS JOIN` produces `m × n` pairs. Key-based inner joins produce rows proportional to **matching multiplicity per key**.

### 11.1. One-to-One

If each student has at most one profile keyed by `student_id`, joining keeps **at most one profile row** per student.

### 11.2. One-to-Many

One student can hold multiple enrollments, progress rows, or submissions:

```sql
SELECT s.student_id, s.full_name, e.course_id
FROM students AS s
JOIN enrollments AS e
    ON e.student_id = s.student_id;
```

**An and Bình appear twice.** That is not a DB bug—it reflects one learner having two enrollments.

### 11.3. Many-to-Many via a Junction Table

Students take many courses and courses have many students. `enrollments` stores **one row per pair** with a composite PK.

Never store comma-separated course IDs `"10,20,30"` inside `students` and split strings per query—that breaks foreign keys and complicates relational queries.

### 11.4. Estimating Row Multiplication

If a learner has 3 enrollments and 4 submissions, joining both detail tables directly **solely on `student_id`** produces `3 × 4 = 12` rows for that one learner from only 7 source rows.

This **fan-out multiplication** is one of the commonest bugs in analytical SQL reports.

## 12. `LEFT JOIN`: Preserving Unmatched Left Rows

`LEFT [OUTER] JOIN` keeps every row from the left side, filling missing right-side columns with `NULL`:

```sql
SELECT
    c.course_id,
    c.title,
    e.student_id
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
ORDER BY c.course_id, e.student_id;
```

| course_id | title | student_id |
| ---: | --- | ---: |
| 10 | Python cơ bản | 1 |
| 10 | Python cơ bản | 2 |
| 20 | SQL nhập môn | 1 |
| 20 | SQL nhập môn | 2 |
| 20 | SQL nhập môn | 3 |
| 30 | Thuật toán | 4 |

In our **current sample data**, all three courses have enrollments. Imagine adding an empty course:

```sql
-- Hypothetical extension, no need to execute:
-- INSERT INTO courses (course_id, title)
-- VALUES (40, 'Mạng máy tính');
```

Then `LEFT JOIN` returns course 40 with `e.student_id = NULL`, whereas an inner join hides it completely.

### 12.1. Counting Students per Course Including Empty Courses

```sql
SELECT
    c.course_id,
    c.title,
    COUNT(e.student_id) AS enrolled_students
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.title
ORDER BY c.course_id;
```

| course_id | title | enrolled_students |
| ---: | --- | ---: |
| 10 | Python cơ bản | 2 |
| 20 | SQL nhập môn | 3 |
| 30 | Thuật toán | 1 |

With course 40 added, it appears with **0** students because `COUNT(e.student_id)` skips `NULL` in unmatched rows, unlike `COUNT(*)`.

### 12.2. Why `COUNT(*)` on `LEFT JOIN` Misleads

```sql
SELECT c.course_id, COUNT(*) AS count_rows
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id;
```

For an empty course, `LEFT JOIN` emits **one** NULL-padded row. `COUNT(*)` counts that result row as `1`, not `0`.

**Rule:** Clarify whether you count **joined result rows** or **non-null right-side identifiers**.

## 13. `ON` vs. `WHERE` Differ Critically in Outer Joins

This subtle bug slips past overly clean test datasets easily.

### 13.1. Filtering the Right Side in `WHERE` Breaks Preservation

```sql
SELECT c.course_id, c.title, e.student_id
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
WHERE e.student_id = 1;
```

Only rows where `e.student_id = 1` survive `WHERE`. Unmatched courses have `e.student_id = NULL` and get dropped—turning the result into an **effective inner join** here.

### 13.2. Put Right-Side Conditions in `ON` to Keep All Left Rows

```sql
SELECT c.course_id, c.title, e.student_id
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
   AND e.student_id = 1
ORDER BY c.course_id;
```

| course_id | title | student_id |
| ---: | --- | ---: |
| 10 | Python cơ bản | 1 |
| 20 | SQL nhập môn | 1 |
| 30 | Thuật toán | NULL |

This answers **"list every course and show whether An is enrolled,"** distinct from **"list only courses An enrolled in."**

### 13.3. Filtering the Left Side Still Belongs in `WHERE`

```sql
SELECT c.course_id, c.title, e.student_id
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
WHERE c.course_id >= 20;
```

This filters **left-side courses** (`course_id < 20` removed entirely), which matches the goal cleanly—not an outer-join mistake.

### 13.4. There Is No Blanket Rule "Put Everything in `ON`"

Place predicates by meaning:

- `ON` decides **which row pairs match** during the join.
- `WHERE` decides **which result rows survive**.

In `INNER JOIN`, many predicates move between `ON` and `WHERE` equivalently. In **outer joins**, moving predicates changes which unmatched rows survive.

## 14. `RIGHT JOIN`, `FULL OUTER JOIN`, and `CROSS JOIN`

### 14.1. `RIGHT JOIN`

`RIGHT JOIN` preserves all rows of the **right-side table**, usually equivalent to swapping table order and writing `LEFT JOIN`:

```sql
SELECT c.course_id, c.title, e.student_id
FROM enrollments AS e
RIGHT JOIN courses AS c
    ON c.course_id = e.course_id;
```

Consistent `LEFT JOIN` phrasing across a codebase is typically easier to read than mixing `LEFT` and `RIGHT` arbitrarily.

### 14.2. `FULL OUTER JOIN`

`FULL OUTER JOIN` keeps matched pairs plus unmatched rows from **both sides** (NULL-padded on the missing side):

```sql
SELECT a.student_id AS left_id, b.student_id AS right_id
FROM (
    SELECT student_id FROM enrollments WHERE course_id = 10
) AS a
FULL OUTER JOIN (
    SELECT student_id FROM enrollments WHERE course_id = 20
) AS b
    ON a.student_id = b.student_id
ORDER BY COALESCE(a.student_id, b.student_id);
```

Result:

| left_id (Python) | right_id (SQL) |
| ---: | ---: |
| 1 | 1 |
| 2 | 2 |
| NULL | 3 |

Students 1 and 2 take both; student 3 takes only SQL; Dũng appears in neither input set.

**Portability:** PostgreSQL supports `FULL OUTER JOIN`; older versions of some engines like SQLite lacked full outer join variants—check version docs.

### 14.3. `CROSS JOIN`

`CROSS JOIN` emits the Cartesian product of both sets:

```sql
SELECT s.student_id, c.course_id
FROM students AS s
CROSS JOIN courses AS c
ORDER BY s.student_id, c.course_id;
```

With 4 students and 3 courses, **12 pairs** emerge—handy for building completeness matrices, yet dangerous if triggered accidentally by missing join keys on huge tables.

### 14.4. Self-Join

Joining a table to **itself** via two aliases:

```sql
SELECT
    a.full_name AS student_a,
    b.full_name AS student_b,
    a.region
FROM students AS a
JOIN students AS b
    ON a.region = b.region
   AND a.student_id < b.student_id;
```

Returns **Bình–Dũng** in `TP.HCM`. `a.student_id < b.student_id` eliminates self-pairs and symmetric reversed duplicates when unique unordered pairs are desired.

## 15. `EXISTS` and `NOT EXISTS`: Testing Existence Without Multiplying Rows

When asking **"is there at least one?"**, `EXISTS` expresses intent directly without `JOIN` + `DISTINCT`:

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
      AND e.course_id = 20
)
ORDER BY s.student_id;
```

Result: **An, Bình, Chi**. The correlated subquery links via `s.student_id`.

### 15.1. Semi-Join Semantics

`EXISTS` checks **whether any match exists**, never duplicating student rows across multiple matches. Optimizers can execute it as a **semi-join** or another equivalent strategy.

### 15.2. Anti-Join: Finding Unmatched Rows

```sql
SELECT s.student_id, s.full_name
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson_progress AS p
    WHERE p.student_id = s.student_id
)
ORDER BY s.student_id;
```

Result: **Dũng**, who has zero completed lessons.

### 15.3. `LEFT JOIN / IS NULL` Pattern

```sql
SELECT s.student_id, s.full_name
FROM students AS s
LEFT JOIN lesson_progress AS p
    ON p.student_id = s.student_id
WHERE p.student_id IS NULL;
```

Here `p.student_id` is **NOT NULL**, so a null right-side column signals no match—semantically equivalent to `NOT EXISTS`. With extra predicates or nullable columns, `NOT EXISTS` is usually **clearer**.

### 15.4. The `NOT IN` and `NULL` Trap

Suppose a subquery returns `(1, NULL)`. Testing `s.student_id = 4`:

```sql
-- Unexpected empty output due to NULL in the set:
SELECT 4
WHERE 4 NOT IN (1, NULL);
```

`4 <> 1` is TRUE yet `4 <> NULL` is UNKNOWN, making `TRUE AND UNKNOWN = UNKNOWN`; `WHERE` discards the row. Thus **`NOT IN` silently returns zero rows whenever the right-hand list contains `NULL`**. `NOT EXISTS` avoids this trap cleanly.

**Not every `NOT IN` is wrong:** if the subquery column is guaranteed `NOT NULL` under matching semantics, it works—verify data and constraints carefully.

## 16. Aggregate Functions: `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`

Aggregates collapse **many input rows** into one value per group or overall query.

```sql
SELECT
    COUNT(*) AS submission_rows,
    COUNT(points) AS graded_points,
    SUM(points) AS points_sum,
    AVG(points) AS points_avg,
    MIN(points) AS min_points,
    MAX(points) AS max_points
FROM submissions;
```

Sample output:

| submission_rows | graded_points | points_sum | points_avg | min_points | max_points |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 5 | 4 | 34 | 8.5 | 7 | 10 |

### 16.1. `COUNT(*)` vs. `COUNT(column)`

- `COUNT(*)`: counts **every input row**, even rows with null columns.
- `COUNT(points)`: counts rows where **`points IS NOT NULL`**.
- `COUNT(DISTINCT points)`: counts **distinct non-null values** of `points`.

```sql
SELECT COUNT(DISTINCT points) AS distinct_scores
FROM submissions;
```

Non-null values are 8, 10, 7, 9 → **4**.

### 16.2. `SUM` and `AVG` Ignore `NULL`

Submission 1004's `NULL` score **enters neither `SUM` nor `AVG`'s denominator**, giving `AVG(points) = 34 / 4 = 8.5` rather than `34 / 5`.

For "average across graded work," this is ideal; substituting `0` for `NULL` changes the metric's meaning.

### 16.3. Aggregating Empty Input Sets

With zero matching rows:

- `COUNT(*)` and `COUNT(column)` return **0**.
- `SUM`, `AVG`, `MIN`, and `MAX` normally return **NULL**, not 0.

```sql
SELECT
    COUNT(*) AS n,
    SUM(points) AS s,
    AVG(points) AS a
FROM submissions
WHERE submission_id < 0;
```

Logical result: `n = 0`, `s = NULL`, `a = NULL`.

### 16.4. Global Aggregation vs. Grouped Aggregation

Without `GROUP BY`, an aggregate-only query returns **one global row** even on empty input. With `GROUP BY`, zero input rows yield **zero output groups**.

### 16.5. Numeric Types and Overflow

On integer columns, `SUM` and `AVG` return types varying by DBMS (e.g., `BIGINT` or `NUMERIC` in PostgreSQL). Check division, rounding, and overflow rules for real workloads; never assume `AVG` returns exact floating point identically everywhere.

## 17. `GROUP BY`: Forming Groups by Key Values

`GROUP BY` clusters rows sharing grouping-expression values to compute per-group metrics.

```sql
SELECT
    course_id,
    COUNT(*) AS enrolled_students
FROM enrollments
GROUP BY course_id
ORDER BY course_id;
```

| course_id | enrolled_students |
| ---: | ---: |
| 10 | 2 |
| 20 | 3 |
| 30 | 1 |

### 17.1. One Row per Group

Six `enrollments` rows collapse into **three group rows**, one per `course_id`.

### 17.2. Never Select Arbitrary Ungrouped Columns

```sql
-- Invalid under standard strict grouping semantics:
SELECT course_id, student_id, COUNT(*)
FROM enrollments
GROUP BY course_id;
```

A course has many students—which `student_id` could it possibly return? In strict SQL, `SELECT` expressions must appear in `GROUP BY`, inside aggregates, or be functionally dependent on the `GROUP BY` primary key (supported by PostgreSQL in specific PK cases, disallowed or non-deterministic elsewhere). **Never rely on loose engines picking an arbitrary row** in correctness-critical reports.

### 17.3. Grouping by Multiple Columns

```sql
SELECT
    student_id,
    course_id,
    COUNT(*) AS enrollment_count
FROM enrollments
GROUP BY student_id, course_id
ORDER BY student_id, course_id;
```

Because `(student_id, course_id)` is PK, every group has `COUNT(*)=1`. This reminds us **`GROUP BY` is unneeded** when grouping already matches the table's unique key.

### 17.4. Grouping by Region

```sql
SELECT region, COUNT(*) AS students_count
FROM students
GROUP BY region
ORDER BY region;
```

Output: Hà Nội 1, Đà Nẵng 1, TP.HCM 2.

### 17.5. Pick the Aggregation Grain Before Writing SQL

To count **people**, group/count students or enrollments per course. To count **attempts**, count `submissions`. To count **completed lessons**, count `lesson_progress`. Without explicit grain, `GROUP BY` yields plausible-looking numbers for the wrong KPI.

## 18. `HAVING` Filters Groups; `WHERE` Filters Rows

Requirement: "Courses with at least two students."

```sql
SELECT course_id, COUNT(*) AS enrolled_students
FROM enrollments
GROUP BY course_id
HAVING COUNT(*) >= 2
ORDER BY course_id;
```

Output: courses **10 (2)** and **20 (3)**.

### 18.1. Why `HAVING`?

`COUNT(*)` exists **only after grouping**. Placing `COUNT(*) >= 2` in `WHERE` fails because `WHERE` runs before grouping.

### 18.2. Combining `WHERE` and `HAVING`

```sql
SELECT
    course_id,
    COUNT(*) AS enrolled_in_november
FROM enrollments
WHERE enrolled_at >= DATE '2026-11-01'
  AND enrolled_at <  DATE '2026-12-01'
GROUP BY course_id
HAVING COUNT(*) >= 2
ORDER BY course_id;
```

`WHERE` narrows down to **November enrollments** before grouping; `HAVING` then keeps **courses with at least two** among those November rows. Sample output remains 10 and 20.

### 18.3. Filter Non-Aggregates in `WHERE` Where Possible

If restricting to `course_id >= 20`, place that predicate in `WHERE` before grouping. Optimizers may push simple predicates down from `HAVING` when equivalent, yet writing filters in **their true logical phase** aids readability and verification.

### 18.4. `HAVING` on Global Aggregates

Queries without `GROUP BY` can still apply `HAVING` to the single global group, though beginners should start with explicit **`GROUP BY` → `HAVING`** to avoid confusing row and group filters.

## 19. Conditional Aggregation with `CASE` and `FILTER`

A report can count total submissions, graded submissions, and pending submissions in one pass.

### 19.1. Portable `CASE` Pattern

```sql
SELECT
    student_id,
    COUNT(*) AS total_submissions,
    SUM(CASE WHEN status = 'GRADED' THEN 1 ELSE 0 END)
        AS graded_submissions,
    SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END)
        AS pending_submissions
FROM submissions
GROUP BY student_id
ORDER BY student_id;
```

| student_id | total_submissions | graded_submissions | pending_submissions |
| ---: | ---: | ---: | ---: |
| 1 | 2 | 2 | 0 |
| 2 | 2 | 1 | 1 |
| 3 | 1 | 1 | 0 |

Dũng has zero submissions and **does not appear**. To include Dũng with zeros, start from `students` and `LEFT JOIN` pre-aggregated counts.

### 19.2. PostgreSQL `FILTER` Clause

```sql
SELECT
    student_id,
    COUNT(*) AS total_submissions,
    COUNT(*) FILTER (WHERE status = 'GRADED') AS graded_submissions,
    COUNT(*) FILTER (WHERE status = 'PENDING') AS pending_submissions
FROM submissions
GROUP BY student_id
ORDER BY student_id;
```

`FILTER` attaches a condition directly **to each aggregate function**. Syntax support varies by DBMS/version; `SUM(CASE ...)` is more widely portable.

### 19.3. `COUNT(CASE WHEN ...)`

```sql
SELECT
    COUNT(CASE WHEN status = 'GRADED' THEN 1 END) AS graded_count,
    COUNT(CASE WHEN status = 'PENDING' THEN 1 END) AS pending_count
FROM submissions;
```

Non-matching rows yield `NULL` when `ELSE` is omitted, and `COUNT(expression)` skips `NULL`. Result: **4 graded, 1 pending**.

### 19.4. Never Treat `COUNT(condition)` as a Universal `TRUE` Counter

```sql
-- Likely wrong for the intent:
SELECT COUNT(status = 'GRADED')
FROM submissions;
```

Boolean expressions evaluate to `TRUE` or `FALSE`—**both non-null**—so `COUNT` counts both `TRUE` and `FALSE` in DBMSs with native booleans. Always use `CASE` or `FILTER`.

### 19.5. Multiple KPIs in One Pass

Conditional aggregation avoids scanning once per status when all metrics share one grain. Still keep **input rows free of accidental join multiplication**, or every KPI inflates together.

## 20. `COUNT(DISTINCT ...)` and Attempts vs. People

An submitted lesson 101 twice yet remains **one student**.

```sql
SELECT
    COUNT(*) AS submission_count,
    COUNT(DISTINCT student_id) AS students_submitted,
    COUNT(DISTINCT lesson_id) AS distinct_lessons
FROM submissions;
```

Result:

| submission_count | students_submitted | distinct_lessons |
| ---: | ---: | ---: |
| 5 | 3 | 2 |

### 20.1. Do Not Use `DISTINCT` as a Substitute for Metric Definitions

To count **graded attempts**, `COUNT(*)` on `GRADED` rows gives 4. To count **distinct students with at least one graded attempt**, `COUNT(DISTINCT student_id)` gives 3. Both answer **two distinct business questions**.

### 20.2. `DISTINCT` Has Resource Cost

Deduplication typically uses hashing or sorting proportional to input cardinality and distribution. Never sprinkle `DISTINCT` everywhere "just in case."

### 20.3. `DISTINCT` Across Multiple Columns

```sql
SELECT DISTINCT student_id, lesson_id
FROM submissions
ORDER BY student_id, lesson_id;
```

Returns **4 unique pairs**:

```text
(1,101), (2,101), (2,201), (3,201)
```

This differs from counting distinct values per column separately. Multi-column `COUNT(DISTINCT col1, col2)` syntax varies across DBMSs; counting rows from a `DISTINCT` subquery is clearer and more portable.

## 21. Course Completion-Rate Reporting

This report trips people up easily: **courses have many lessons**, **students take many courses**, and **students complete many lessons**.

### 21.1. Define the Formula First

For student `s` and course `c` having `L_c` lessons:

\[
\operatorname{rate}(s,c) =
\begin{cases}
 \dfrac{\operatorname{completed}(s,c)}{L_c}, & L_c>0,\\
 \text{NULL / not applicable}, & L_c=0.
\end{cases}
\]

Here `completed(s, c)` counts **lessons in course `c`** completed by student `s`. Because `lesson_progress` enforces PK `(student_id, lesson_id)`, each lesson counts at most once.

### 21.2. Counting Lessons per Course

```sql
SELECT
    c.course_id,
    c.title,
    COUNT(l.lesson_id) AS total_lessons
FROM courses AS c
LEFT JOIN lessons AS l
    ON l.course_id = c.course_id
GROUP BY c.course_id, c.title
ORDER BY c.course_id;
```

Result: Python 2, SQL 2, Algorithms 1. An empty course gives `COUNT(l.lesson_id) = 0`.

### 21.3. Counting Completed Lessons per Student/Course

```sql
SELECT
    p.student_id,
    l.course_id,
    COUNT(*) AS completed_lessons
FROM lesson_progress AS p
JOIN lessons AS l
    ON l.lesson_id = p.lesson_id
GROUP BY p.student_id, l.course_id
ORDER BY p.student_id, l.course_id;
```

Result:

| student_id | course_id | completed_lessons |
| ---: | ---: | ---: |
| 1 | 10 | 2 |
| 1 | 20 | 1 |
| 2 | 10 | 1 |
| 2 | 20 | 2 |
| 3 | 20 | 1 |

Dũng/course 30 **has zero progress rows**, so `(4, 30)` is absent here; joining back to `enrollments` restores it with `0`.

### 21.4. Joining Pre-Aggregated Subsets

```sql
WITH totals AS (
    SELECT course_id, COUNT(*) AS total_lessons
    FROM lessons
    GROUP BY course_id
),
completed AS (
    SELECT
        p.student_id,
        l.course_id,
        COUNT(*) AS completed_lessons
    FROM lesson_progress AS p
    JOIN lessons AS l
        ON l.lesson_id = p.lesson_id
    GROUP BY p.student_id, l.course_id
)
SELECT
    e.student_id,
    e.course_id,
    COALESCE(t.total_lessons, 0) AS total_lessons,
    COALESCE(d.completed_lessons, 0) AS completed_lessons,
    ROUND(
        100.0 * COALESCE(d.completed_lessons, 0)
        / NULLIF(COALESCE(t.total_lessons, 0), 0),
        1
    ) AS completion_percent
FROM enrollments AS e
LEFT JOIN totals AS t
    ON t.course_id = e.course_id
LEFT JOIN completed AS d
    ON d.course_id = e.course_id
   AND d.student_id = e.student_id
ORDER BY e.student_id, e.course_id;
```

### 21.5. Expected Output

| student_id | course_id | total_lessons | completed_lessons | completion_percent |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 2 | 2 | 100.0 |
| 1 | 20 | 2 | 1 | 50.0 |
| 2 | 10 | 2 | 1 | 50.0 |
| 2 | 20 | 2 | 2 | 100.0 |
| 3 | 20 | 2 | 1 | 50.0 |
| 4 | 30 | 1 | 0 | 0.0 |

### 21.6. Why `NULLIF`?

`NULLIF(x, 0)` returns `NULL` when `x = 0`. A course **with zero lessons** avoids division-by-zero errors and yields `NULL` (not applicable) instead of an arbitrary figure. If UI rules require `0%`, define that explicitly at the display or business tier.

### 21.7. Distinguishing "Completed" from "Enrolled"

Starting `FROM enrollments` limits output to **enrolled pairs**. If learners can complete un-enrolled preview lessons, change source tables and business rules accordingly. Always **define population scope** before writing SQL.

## 22. Joining Multiple Detail Tables: The Fan-Out Trap

Suppose per student we want:

- Enrollment count.
- Submission count.

An intuitive yet **broken** query:

```sql
-- WRONG: two one-to-many tables cross-multiply per student.
SELECT
    s.student_id,
    COUNT(e.course_id) AS enrollment_count,
    COUNT(sub.submission_id) AS submission_count
FROM students AS s
LEFT JOIN enrollments AS e
    ON e.student_id = s.student_id
LEFT JOIN submissions AS sub
    ON sub.student_id = s.student_id
GROUP BY s.student_id
ORDER BY s.student_id;
```

For An:

- `enrollments` has 2 rows.
- `submissions` has 2 rows.
- Joining both on `student_id` generates **2 × 2 = 4 rows**.

The query falsely reports `enrollment_count = 4` and `submission_count = 4` instead of **2 and 2**.

### 22.1. Why `COUNT(DISTINCT ...)` Is Not a General Fix

Here `COUNT(DISTINCT e.course_id)` and `COUNT(DISTINCT sub.submission_id)` happen to rescue **those two distinct-ID counts**. However:

- `SUM(sub.points)` would still double-count across enrollments!
- Putting `DISTINCT` inside `SUM(DISTINCT sub.points)` would wrongly collapse two submissions with identical scores.
- Adding more child tables quickly makes reasoning about grain fragile.

The **clean solution** aggregates each source to the **target grain** first, then joins.

### 22.2. Pre-Aggregating Each Source

```sql
WITH enrollment_counts AS (
    SELECT student_id, COUNT(*) AS enrollment_count
    FROM enrollments
    GROUP BY student_id
),
submission_counts AS (
    SELECT student_id, COUNT(*) AS submission_count
    FROM submissions
    GROUP BY student_id
)
SELECT
    s.student_id,
    s.full_name,
    COALESCE(ec.enrollment_count, 0) AS enrollment_count,
    COALESCE(sc.submission_count, 0) AS submission_count
FROM students AS s
LEFT JOIN enrollment_counts AS ec
    ON ec.student_id = s.student_id
LEFT JOIN submission_counts AS sc
    ON sc.student_id = s.student_id
ORDER BY s.student_id;
```

| student_id | full_name | enrollment_count | submission_count |
| ---: | --- | ---: | ---: |
| 1 | An | 2 | 2 |
| 2 | Bình | 2 | 2 |
| 3 | Chi | 1 | 1 |
| 4 | Dũng | 1 | 0 |

Each CTE holds **at most one row per `student_id`**, so joining to `students` never multiplies counts.

### 22.3. Check Grain Before Every `JOIN`

Annotate every input before joining:

```text
students:             1 row / student_id
enrollment_counts:    0..1 row / student_id
submission_counts:    0..1 row / student_id

JOIN on student_id → still 1 row / student_id
```

This **grain-invariant proof** is far more reliable than tossing in `DISTINCT` until numbers look right.

## 23. Subqueries and CTEs: Breaking Queries into Clear Steps

Multi-stage reports benefit from **subqueries** or **common table expressions (CTEs)** via `WITH`, clarifying intermediate **grain and contracts**.

### 23.1. Subquery in `FROM`

```sql
SELECT
    c.course_id,
    c.title,
    x.enrolled_students
FROM courses AS c
JOIN (
    SELECT course_id, COUNT(*) AS enrolled_students
    FROM enrollments
    GROUP BY course_id
) AS x
    ON x.course_id = c.course_id
ORDER BY c.course_id;
```

Subquery `x` holds **one row per `course_id`** with enrollments. Because of `JOIN`, empty courses are excluded; switch to `LEFT JOIN` + `COALESCE` to retain them.

### 23.2. Logically Equivalent CTE

```sql
WITH counts AS (
    SELECT course_id, COUNT(*) AS enrolled_students
    FROM enrollments
    GROUP BY course_id
)
SELECT
    c.course_id,
    c.title,
    COALESCE(x.enrolled_students, 0) AS enrolled_students
FROM courses AS c
LEFT JOIN counts AS x
    ON x.course_id = c.course_id
ORDER BY c.course_id;
```

CTEs name intermediate **computational steps**, reduce deep nesting, and simplify verification. Still, CTEs **are not automatically materialized** across every DBMS/version and are not guaranteed faster than subqueries; optimizers may inline or materialize as appropriate.

### 23.3. Subquery in `WHERE`

```sql
SELECT student_id, full_name
FROM students
WHERE student_id IN (
    SELECT student_id
    FROM enrollments
    WHERE course_id = 20
)
ORDER BY student_id;
```

Result: An, Bình, Chi. For existence checks—especially multi-column links—`EXISTS` is often clearer.

### 23.4. Scalar Subqueries

```sql
SELECT
    s.student_id,
    s.full_name,
    (
        SELECT COUNT(*)
        FROM enrollments AS e
        WHERE e.student_id = s.student_id
    ) AS courses_enrolled
FROM students AS s
ORDER BY s.student_id;
```

Counts enrolled courses per student cleanly. Modern optimizers may decorrelate scalar subqueries automatically; check execution plans on large datasets rather than assuming "correlated subqueries always loop row-by-row."

### 23.5. Subquery Returning Multiple Rows in a Scalar Position

A scalar subquery must return **at most one row** per SQL rules; returning multiple raises a runtime error. Never slap `LIMIT 1` on blindly without defining **which row matters** and its tie-breaking order.

## 24. Window Functions: Computing Over Groups While Keeping Detail Rows

`GROUP BY` collapses rows into **one row per group**. **Window functions** compute metrics across a related row partition (*window*) while **preserving every detail row**.

### 24.1. Contrasting Both Questions

**`GROUP BY`:** "how many submissions did each student make?"

```sql
SELECT student_id, COUNT(*) AS submissions_count
FROM submissions
GROUP BY student_id
ORDER BY student_id;
```

**Window:** "list each submission alongside that student's total submission count."

```sql
SELECT
    submission_id,
    student_id,
    lesson_id,
    COUNT(*) OVER (PARTITION BY student_id) AS submissions_of_student
FROM submissions
ORDER BY student_id, submission_id;
```

| submission_id | student_id | lesson_id | submissions_of_student |
| ---: | ---: | ---: | ---: |
| 1001 | 1 | 101 | 2 |
| 1002 | 1 | 101 | 2 |
| 1003 | 2 | 101 | 2 |
| 1004 | 2 | 201 | 2 |
| 1005 | 3 | 201 | 1 |

### 24.2. `PARTITION BY` Differs from `GROUP BY`

`PARTITION BY student_id` defines **the window grouping for the function**, without **collapsing output rows**. To emit one row per student, use `GROUP BY` or filter deliberately to one representative row.

### 24.3. Ranking Within Each Group

```sql
SELECT
    submission_id,
    student_id,
    submitted_at,
    ROW_NUMBER() OVER (
        PARTITION BY student_id
        ORDER BY submitted_at DESC, submission_id DESC
    ) AS rn
FROM submissions
ORDER BY student_id, rn;
```

`ROW_NUMBER` numbers submissions per student newest-first, using `submission_id DESC` as a deterministic tie-breaker.

### 24.4. `RANK` vs. `DENSE_RANK`

When ranking ties:

- `ROW_NUMBER` assigns distinct consecutive numbers by ordering.
- `RANK` gives tied rows equal rank and **skips subsequent ranks**.
- `DENSE_RANK` gives tied rows equal rank **without gaps**.

Always define **tie ordering** and `NULL` placement explicitly.

### 24.5. Window Frames for Running Totals

```sql
SELECT
    student_id,
    submission_id,
    submitted_at,
    COUNT(*) OVER (
        PARTITION BY student_id
        ORDER BY submitted_at, submission_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_submissions
FROM submissions
ORDER BY student_id, submitted_at, submission_id;
```

For An, running counts yield 1 then 2. Specify **`ROWS BETWEEN ...`** explicitly to avoid surprises from default `RANGE` frames when peer timestamps tie.

### 24.6. Window Functions Cannot Appear Directly in `WHERE`

In SQL evaluation order, window functions compute after `WHERE`/`GROUP BY`/`HAVING`. To filter `rn = 1`, wrap in a **CTE or subquery**:

```sql
WITH ranked AS (
    SELECT
        submission_id,
        student_id,
        lesson_id,
        submitted_at,
        ROW_NUMBER() OVER (
            PARTITION BY student_id, lesson_id
            ORDER BY submitted_at DESC, submission_id DESC
        ) AS rn
    FROM submissions
)
SELECT student_id, lesson_id, submission_id, submitted_at
FROM ranked
WHERE rn = 1
ORDER BY student_id, lesson_id;
```

## 25. "Latest Submission" and Avoiding Grain Bugs

Requirement: "for each student–lesson pair, fetch the **latest submission**."

### 25.1. Why `MAX(submitted_at)` Alone Falls Short

```sql
SELECT student_id, lesson_id, MAX(submitted_at) AS latest_at
FROM submissions
GROUP BY student_id, lesson_id;
```

This finds the **latest timestamp**, yet does **not directly yield all columns of that submission row**. Joining back solely on timestamp returns **two rows** whenever two attempts share the same timestamp.

### 25.2. `ROW_NUMBER` with a Tie-Breaker

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY student_id, lesson_id
            ORDER BY submitted_at DESC, submission_id DESC
        ) AS rn
    FROM submissions AS s
)
SELECT
    submission_id,
    student_id,
    lesson_id,
    status,
    points,
    submitted_at
FROM ranked
WHERE rn = 1
ORDER BY student_id, lesson_id;
```

On sample data, the latest attempt for **(An, lesson 101)** is submission **1002** with **10** points.

### 25.3. "Latest" Differs from "Highest Score"

A platform might define official grades as:

- Latest submission, even if pending.
- Highest score among `GRADED` attempts.
- One specific submission selected by an instructor.

You cannot write SQL without choosing the **business rule**. For "latest" by `submitted_at`, include a unique tie-breaker.

### 25.4. PostgreSQL Alternative

PostgreSQL offers `DISTINCT ON` for fetching the first row per group under matching `ORDER BY`. Since it is **non-standard**, `ROW_NUMBER()` is far more portable across engines.

## 26. Daily/Monthly Grouping and Timestamp Pitfalls

Requirement: "count submissions per UTC day."

```sql
SELECT
    (submitted_at AT TIME ZONE 'UTC')::DATE AS submission_day_utc,
    COUNT(*) AS submissions_count
FROM submissions
GROUP BY (submitted_at AT TIME ZONE 'UTC')::DATE
ORDER BY submission_day_utc;
```

Sample output:

| submission_day_utc | submissions_count |
| --- | ---: |
| 2026-11-11 | 2 |
| 2026-11-12 | 2 |
| 2026-11-13 | 1 |

### 26.1. Timezones Are Part of the Contract

"Today" differs across learners worldwide. Global platforms specify:

- UTC days for engineering/auditing.
- Learner's local timezone.
- Organization/school timezone.

Each choice shifts **day buckets** around midnight. Whenever grouping "by day," document the **timezone and calendar rules**.

### 26.2. Expression Grouping Affects Index Usage

`GROUP BY (submitted_at AT TIME ZONE 'UTC')::DATE` evaluates an expression per row. On large tables, consider **filtering date ranges first**, expression indexes, or pre-aggregated summary tables.

Never assume "grouping by date automatically uses the `submitted_at` index at peak speed"—verify the plan and measure.

### 26.3. Empty Days Do Not Auto-Appear with Zero

If zero submissions arrive on Nov 14, `GROUP BY` on `submissions` emits **no row for Nov 14**. Complete charts require generating a **calendar table/series** and `LEFT JOIN`ing aggregated counts onto it.

PostgreSQL's `generate_series` builds date ranges conveniently, though it is an **engine-specific function** rather than universal standard SQL.

## 27. Multi-Level Aggregation: `ROLLUP` and `GROUPING SETS`

A dashboard may need:

- Submission counts per student.
- Grand total across the system.

You can run two queries or use **grouping sets** where supported:

```sql
SELECT
    student_id,
    COUNT(*) AS submissions_count
FROM submissions
GROUP BY GROUPING SETS ((student_id), ());
```

Logically returns student totals (`1: 2, 2: 2, 3: 1`) plus a **grand total row of `5`** with `student_id = NULL`.

### 27.1. Distinguish Real `NULL`s from Subtotal/Total Rows

If a grouping column itself can be `NULL`, checking `student_id IS NULL` cannot tell a real null group from a grand total. Use `GROUPING(...)` where supported to disambiguate.

### 27.2. `ROLLUP`

`ROLLUP(region, status)` generates hierarchical subtotals in supporting engines:

- Groups by `(region, status)`.
- Subtotals per `region`.
- Grand total.

Syntax and support vary across DBMSs. Master **plain `GROUP BY`** solidly before reaching for multi-level extensions.

### 27.3. Averaging Averages Is Wrong

If Region A has 2 scores (8, 10 → avg 9) and Region B has 1 score (7 → avg 7), the **unweighted mean of averages is 8**, whereas the true mean across all 3 scores is `(8 + 10 + 7) / 3 ≈ 8.33`.

When rolling up averages across levels, carry **sums and counts** to compute weighted averages instead of averaging precomputed averages blindly.

## 28. Query Optimization: Execution Plans, Indexes, and Costs

SQL states **what result you want**; the DBMS chooses **how to compute it** from multiple physical strategies.

### 28.1. Common Execution-Plan Operators

| Operator | Conceptual meaning | When typically useful |
| --- | --- | --- |
| **Sequential / Full scan** | Scans most or all table pages | Tiny tables or queries needing most rows |
| **Index scan / seek** | Traverses index to locate keys/rows | Selective filters, join keys, narrow ranges |
| **Nested-loop join** | Probes inner input for each outer row | Small outer input with indexed inner lookup |
| **Hash join** | Builds hash table on one side, probes with the other | Equality joins over sizable sets |
| **Merge join** | Streams two inputs sorted on the join key | Pre-sorted or index-ordered inputs |
| **Hash aggregate** | Groups rows via a hash table | Many groups fitting memory budgets |
| **Sort / Group aggregate** | Sorts then groups by key | Exploiting existing index sort order |
| **Sort / Top-N** | Orders rows for output | `ORDER BY`, limits, rankings |

There is no rule "index scans always beat full scans." Fetching 80% of a table is often cheaper sequentially than chasing random index lookups.

### 28.2. `EXPLAIN` in PostgreSQL

```sql
EXPLAIN
SELECT s.student_id, s.full_name, COUNT(e.course_id)
FROM students AS s
LEFT JOIN enrollments AS e
    ON e.student_id = s.student_id
GROUP BY s.student_id, s.full_name;
```

`EXPLAIN` prints the **estimated plan**. `EXPLAIN ANALYZE` **actually executes the statement** to time steps—be careful with mutating statements or production workloads!

Estimated cost numbers **are not milliseconds**. Read estimated vs. actual row counts, loops, memory spills, and cache state.

### 28.3. Indexes on Join and Filter Keys

Examples:

```sql
CREATE INDEX idx_enrollments_course
    ON enrollments (course_id);

CREATE INDEX idx_submissions_student_time
    ON submissions (student_id, submitted_at DESC, submission_id DESC);

CREATE INDEX idx_submissions_time
    ON submissions (submitted_at);
```

These illustrate **design candidates**, not advice to slap all three onto every production DB. PKs already create corresponding unique indexes in typical DBMSs; every extra index adds **write, memory, and disk cost**.

### 28.4. Composite Indexes and Column Order

Index `(student_id, submitted_at DESC, submission_id DESC)` helps queries **filtering by `student_id` and scanning chronologically**. A query filtering solely on `submitted_at` usually cannot exploit the second column efficiently without `student_id`, depending on engine/plan.

Design indexes around **real workloads, selectivity, sort orders, and join patterns**, not every column blindly.

### 28.5. Sargability: Predicates That Can Use Index Searches

Range predicates directly on a column:

```sql
WHERE submitted_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND submitted_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
```

let optimizers evaluate index range scans directly, unlike wrapping every row value in a function without an expression index. Whether an index actually wins still depends on cardinality and cost.

### 28.6. Bad Row Estimates and Poor Join Plans

Optimizers estimate row counts from **table statistics**. Skewed distributions produce stale estimates and bad plans.

Optimization checklist:

1. Is the query semantically right?
2. Do row counts blow up unexpectedly after any join?
3. Are indexes and statistics fresh and suitable?
4. Do sorts or hashes spill to disk from tight memory?
5. Is the DB bottlenecked on I/O, locks, or CPU?

Never make a query **faster at computing the wrong number** before fixing correctness.

### 28.7. Theoretical vs. Practical Complexity

A naive nested-loop join over sets `m` and `n` inspects up to `O(mn)` pairs. Hash joins often achieve roughly `O(m + n)` expected work on equality joins given enough RAM, trading off memory and hash-spill costs.

Real latency also depends on **page I/O, caches, data skew, parallelism, and indexes**—Big-O shows scaling trends rather than predicting exact production milliseconds.

## 29. Transactions and Report Consistency

Under concurrent writes, two consecutive `SELECT`s can see two different database states.

### 29.1. Two-Step Dashboard Example

```text
Time 1: read total enrollments = 6.
Time 2: a user enrolls in another course and commits.
Time 3: read per-course breakdown; rows sum to 7.
```

Combining both on one dashboard without snapshot isolation makes totals **disagree with details**. That is not an SQL syntax bug—it is **observing two different timestamps**.

### 29.2. Isolation Levels

**READ COMMITTED, REPEATABLE READ, SERIALIZABLE** follow engine-specific rules (e.g., MVCC snapshots vs. locking nuances).

**Never assume identical isolation level names behave identically across DBMSs.** Read your engine's documentation when point-in-time consistency is required.

### 29.3. Read-Only Snapshot Transaction in PostgreSQL

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT COUNT(*) FROM enrollments;

SELECT course_id, COUNT(*)
FROM enrollments
GROUP BY course_id
ORDER BY course_id;

COMMIT;
```

In PostgreSQL, `REPEATABLE READ` uses a consistent MVCC snapshot so both reads observe the same committed instant. This **illustrates requesting snapshot consistency**, not advice to keep long-running read transactions open needlessly in production.

### 29.4. Replicas and Caches Can Lag

Reading dashboards from an asynchronous **read replica** may trail the primary. Starting a transaction on a lagging replica does not fetch un-replicated primary commits.

When **read-after-write** freshness is required, pick an appropriate read route or sync policy rather than tweaking SQL alone.

### 29.5. Long Reports and Snapshot Retention

Long snapshot transactions hold old row versions and resources, adding operational pressure. Pick tight snapshot scopes—or maintain transactionally updated summary tables instead of running massive live joins per page load.

## 30. Query Safety: SQL Injection and Authorization

An accurate query becomes dangerous if built by **concatenating user input directly into SQL strings**.

### 30.1. Unsafe Pattern

```python
# DO NOT USE: untrusted input concatenated into SQL.
student_id = user_input
query = "SELECT * FROM students WHERE student_id = " + student_id
```

Unconstrained `user_input` can alter SQL syntax arbitrarily. Never try fixing SQL injection by manually escaping quotes.

### 30.2. Parameterized Queries

```python
# Example with a Python driver using %s paramstyle such as psycopg;
# cursor is already opened under least-privilege permissions.
cursor.execute(
    """
    SELECT student_id, full_name
    FROM students
    WHERE student_id = %s
    """,
    (student_id,),
)
rows = cursor.fetchall()
```

Drivers pass parameters as **bound values**, separate from SQL syntax. Placeholder syntax varies (`%s`, `?`, `:name`), so match your specific driver.

### 30.3. Placeholders Cannot Substitute Column or Table Names

Value parameters **cannot replace SQL identifiers** like table names or `ASC/DESC`. When letting users choose sort columns, match against a strict **allowlist of valid identifiers** and use driver-provided safe identifier quoting where supported.

### 30.4. UI Filters Are Not Authorization

If an API accepts `student_id` from a browser and queries `submissions`, `WHERE student_id = :requested_id` does not stop a user from passing someone else's ID. Verify **caller identity, permissions, and tenant boundaries** on the backend.

Some DBMSs also offer row-level security; either way, **query correctness** and **caller authorization** are both mandatory contracts.

### 30.5. Resource Limits

Reporting/search APIs need:

- Page-size and total-result caps.
- Request deadlines and statement timeouts.
- Allowlisted filters and sorts.
- Slow-query monitoring and omitting sensitive columns.
- Abuse and rate-limit protections.

Never let one caller trigger a runaway `CROSS JOIN` or unbounded export that starves a shared DB.

## 31. Building a Semantically Accurate Completion Report API

Requirement: "API returns enrolled courses for a student with total lessons, completed lessons, and completion percentage."

### 31.1. Output Data Contract

```json
{
  "student_id": 2,
  "courses": [
    {
      "course_id": 10,
      "total_lessons": 2,
      "completed_lessons": 1,
      "completion_percent": 50.0
    },
    {
      "course_id": 20,
      "total_lessons": 2,
      "completed_lessons": 2,
      "completion_percent": 100.0
    }
  ]
}
```

This is an **illustrative JSON shape** matching section 21's SQL logic, not a live service response.

### 31.2. Business Decisions to Document Explicitly

1. Is the denominator all lessons or only published/unlocked lessons?
2. What counts as "completed" if lessons allow pass/fail retries?
3. If a course has zero lessons, is percentage `NULL` / "N/A" or `0`?
4. Are archived/hidden lessons excluded from the denominator?
5. Should un-enrolled students appear?
6. Must reads reflect **immediate post-commit** state or tolerate slight lag?
7. Are students blocked from viewing other students' course progress?

SQL **cannot guess** these policies. When specs are vague, two valid SQL queries return **two different metrics**.

### 31.3. Never Rely on `GROUP BY` Output Order for Display

Add explicit `ORDER BY c.title, c.course_id` or a defined business ordering. Hash/sort aggregate order in execution plans **is not an API contract**.

### 31.4. Large Datasets: Avoid N+1 Queries

Inefficient pattern:

```text
1 query fetches 100 courses
→ 100 queries count lessons per course
→ 100 queries count completed lessons per course
```

This creates **N+1 (or 2N+1) round-trips**. Depending on workload, set-based CTE aggregations collapse round-trips cleanly. Still verify grain and **benchmark on real data** rather than assuming one massive broken join is automatically faster.

### 31.5. Caching Aggregated Results

Frequently viewed dashboards may cache aggregates, provided you define:

- Cache key dimensions (student, course, role/permissions, version).
- TTL and invalidation on new completions.
- Acceptable bounded staleness.
- Tenant isolation preventing cross-tenant cache leaks.

DB durability and cache freshness are **separate properties**; a fast cached response never proves it reflects the latest commit.

## 32. Workflow for Diagnosing a Broken SQL Report

When a dashboard shows "4 enrollments" for An despite only 2 existing in `enrollments`, diagnose step by step:

### 32.1. State the Exact Metric Definition

Write plainly: "Per student, count **distinct student–course pairs** in `enrollments`." Avoid vague phrasing like "number of courses" if enrollments store multiple historical statuses.

### 32.2. Inspect Source Tables Individually

```sql
SELECT *
FROM enrollments
WHERE student_id = 1
ORDER BY course_id;

SELECT *
FROM submissions
WHERE student_id = 1
ORDER BY submission_id;
```

In our dataset, An has **2 rows** in each table.

### 32.3. Inspect Row Counts After Each `JOIN`

```sql
SELECT
    e.course_id,
    sub.submission_id
FROM enrollments AS e
JOIN submissions AS sub
    ON sub.student_id = e.student_id
WHERE e.student_id = 1
ORDER BY e.course_id, sub.submission_id;
```

Four pairs appear:

```text
(10,1001), (10,1002),
(20,1001), (20,1002)
```

Joining solely on `student_id` paired every submission with every enrollment of An. When computing two independent per-student KPIs, **pre-aggregate each by student first**.

### 32.4. Check Join Types and Predicate Placement

A `LEFT JOIN` with a right-side filter in `WHERE` silently drops unmatched left rows. Verify whether the predicate belongs in `ON` or `WHERE`.

### 32.5. Audit `NULL`s and Counting Rules

- `COUNT(*)` counts NULL-padded unmatched outer-join rows.
- `COUNT(points)` skips ungraded rows.
- `AVG(points)` drops nulls from the denominator.
- `NOT IN` turns `UNKNOWN` if any `NULL` sits on the right-hand side.

### 32.6. Check Timing and Snapshots

If numbers fluctuate inconsistently:

- Are concurrent transactions committing in between?
- Do dashboard sub-queries share a single snapshot?
- Is a read replica or cache lagging?
- Are timezones and date ranges aligned?

### 32.7. Optimize Only After Correctness Holds

Once the root cause is fixed, tune plans, indexes, and benchmarks. **An index never fixes a fan-out join bug** or a wrong denominator.

## 33. Self-Practice Exercises with Suggested Answers

Exercises use **section 2's six tables and sample data** unless noted otherwise. Predict outcomes first, watching **grain, `NULL`, row counts, and ordering**.

### Exercise 1 — Keys and Grain

What does one row in `lesson_progress` represent? Why does PK `(student_id, lesson_id)` help when counting completed lessons?

**Answer:** one completed student–lesson pair in current state. The composite PK prevents duplicate completion rows per pair, ensuring `COUNT(*)` per student/course counts distinct lessons cleanly when other domain rules hold.

### Exercise 2 — `SELECT` and Ordering

Does `SELECT full_name FROM students;` guarantee returning An, Bình, Chi, Dũng in that order? What must you add to sort by ID?

**Answer:** without `ORDER BY`, order is never guaranteed; write:

```sql
SELECT full_name
FROM students
ORDER BY student_id;
```

### Exercise 3 — Multisets and `DISTINCT`

How many rows does `SELECT region FROM students` return? How many does `SELECT DISTINCT region FROM students` return?

**Answer:** 4 rows (`TP.HCM` appears twice); the second returns 3 distinct regions.

### Exercise 4 — Filtering Scores

List IDs of graded submissions scoring at least 8. Write the predicate.

**Answer:**

```sql
SELECT submission_id
FROM submissions
WHERE status = 'GRADED' AND points >= 8
ORDER BY submission_id;
```

Output: **1001, 1002, 1005**.

### Exercise 5 — `AND` and `OR`

Fetch (graded submissions scoring at least 9) **or** (all pending submissions). Why use parentheses?

**Answer:** parentheses clarify the two condition groups:

```sql
WHERE (status = 'GRADED' AND points >= 9)
   OR status = 'PENDING'
```

Matches 1002, 1004, 1005. Never rely on operator precedence memory during future edits.

### Exercise 6 — `NULL`

Why does `WHERE points = NULL` miss submission 1004? What is right?

**Answer:** `= NULL` yields `UNKNOWN`; use `WHERE points IS NULL`.

### Exercise 7 — `COUNT`

Predict `COUNT(*)` and `COUNT(points)` on `submissions`.

**Answer:** 5 and 4; row 1004 has `points=NULL`, excluded from `COUNT(points)`.

### Exercise 8 — `AVG` and Missing Values

Graded submission points are 8, 10, 7, 9. What does `AVG(points)` across `submissions` return?

**Answer:** `(8 + 10 + 7 + 9) / 4 = 8.5`. The null row is excluded from the denominator; substituting 0 changes the metric definition.

### Exercise 9 — Grouping by Course

Write SQL counting enrollments per course and state the numbers.

**Answer:**

```sql
SELECT course_id, COUNT(*) AS n
FROM enrollments
GROUP BY course_id
ORDER BY course_id;
```

Course 10: 2, course 20: 3, course 30: 1.

### Exercise 10 — `HAVING`

Keep only courses with at least 2 students. Why can't `COUNT(*) >= 2` go in `WHERE`?

**Answer:** `WHERE` filters input rows prior to grouping; `HAVING` filters groups afterward. Matching courses: **10 and 20**.

### Exercise 11 — Counting Courses with Zero Students

Suppose empty course 40 is added. Under `courses LEFT JOIN enrollments`, what do `COUNT(*)` and `COUNT(e.student_id)` return for course 40?

**Answer:** `COUNT(*) = 1` (the NULL-padded left row); `COUNT(e.student_id) = 0` (no non-null right match).

### Exercise 12 — `ON` vs. `WHERE`

Show **all courses** alongside student ID **1** if An enrolled, else `NULL`. Where does `e.student_id = 1` belong?

**Answer:** inside the `LEFT JOIN`'s `ON` clause:

```sql
SELECT c.course_id, e.student_id
FROM courses AS c
LEFT JOIN enrollments AS e
    ON c.course_id = e.course_id
   AND e.student_id = 1
ORDER BY c.course_id;
```

Result: `(10, 1), (20, 1), (30, NULL)`. Putting `e.student_id = 1` in `WHERE` drops course 30.

### Exercise 13 — Inner Joins Drop Unmatched Rows

If course 40 has zero enrollments, does it appear in `courses INNER JOIN enrollments`?

**Answer:** no. Inner joins emit only matched pairs.

### Exercise 14 — `FULL OUTER JOIN`

Python students `{1, 2}` and SQL students `{1, 2, 3}`. How many pairs does a full join on ID return?

**Answer:** 3 pairs: `(1, 1), (2, 2), (NULL, 3)`. Dũng sits in neither set and stays absent.

### Exercise 15 — `CROSS JOIN`

With 4 students and 3 courses, how many pairs does a full cross join emit?

**Answer:** `4 × 3 = 12` pairs (the Cartesian product).

### Exercise 16 — Semi-Join

List students with **at least one enrollment in SQL** using `EXISTS`. Output?

**Answer:** An, Bình, Chi. `EXISTS` tests existence without multiplying student rows across matches.

### Exercise 17 — Anti-Join

Find students who have completed zero lessons using `NOT EXISTS`:

```sql
SELECT student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson_progress AS p
    WHERE p.student_id = s.student_id
);
```

**Answer:** `student_id = 4` (Dũng).

### Exercise 18 — `NOT IN` and `NULL`

Why does `SELECT 4 WHERE 4 NOT IN (1, NULL)` fail to return 4?

**Answer:** comparing with `NULL` yields `UNKNOWN`, preventing the predicate from evaluating `TRUE`, so `WHERE` filters out the row. When nulls may appear, use `NOT EXISTS` or handle `NULL`s explicitly.

### Exercise 19 — Fan-Out Multiplication

An has 2 enrollments and 2 submissions. Joining both detail tables directly on `student_id` emits how many rows for An? How do `COUNT(e.course_id)` and `COUNT(submission_id)` break?

**Answer:** `2 × 2 = 4` rows, causing both counts to falsely output 4 instead of 2. Pre-aggregate each source by student before joining.

### Exercise 20 — Completion Rates

From sample data, compute `completed / total` for `(Bình, SQL)`, `(Chi, SQL)`, and `(Dũng, Algorithms)`.

**Answer:** Bình `2/2 = 100%`, Chi `1/2 = 50%`, Dũng `0/1 = 0%`.

### Exercise 21 — Empty Courses

If a new course has zero `lessons`, should completion rate return 100%, 0%, or `NULL`?

**Answer:** define it **by business rule**. Under this lesson's formula, return **`NULL` / not applicable** to avoid dividing by zero rather than inventing 0% or 100%.

### Exercise 22 — Completed Lessons per Course

Group `lesson_progress JOIN lessons` by `course_id` and predict completion counts per course.

**Answer:** Python 3 (An 2, Bình 1); SQL 4 (An 1, Bình 2, Chi 1); Algorithms 0. To show Algorithms with 0, start from `courses`/`lessons` and `LEFT JOIN`.

### Exercise 23 — `DISTINCT`

How do `COUNT(DISTINCT student_id)` and `COUNT(*)` differ on `submissions`?

**Answer:** 3 distinct submitters vs. 5 total submission attempts. Never treat them as interchangeable metrics.

### Exercise 24 — Latest Submission

An has submission 1001 (8 pts, Nov 11) and 1002 (10 pts, Nov 12) for lesson 101. Which ID wins "latest," and why include a tie-breaker?

**Answer:** 1002. When timestamps match, `ORDER BY submitted_at DESC, submission_id DESC` picks one row deterministically.

### Exercise 25 — `GROUP BY` vs. Window Functions

Does `COUNT(*) OVER (PARTITION BY student_id)` collapse An's two submissions into one row?

**Answer:** no. Each submission keeps its own row alongside count 2. Only `GROUP BY student_id` collapses rows into one per student.

### Exercise 26 — Daily Aggregation

On sample data, how many submissions occurred on UTC `2026-11-12`? Must an event at `00:30 UTC` fall on Nov 12 in Vietnam local time?

**Answer:** **2** submissions on UTC Nov 12 (1002 and 1004). Here `00:30 UTC` equals `07:30` the same day in Vietnam UTC+7, yet timestamps near midnight shift days depending on timezone—always define the timezone when bucketing by day.

### Exercise 27 — Half-Open Time Intervals

Write a predicate selecting November 2026 UTC submissions without missing sub-second timestamps at month-end.

**Answer:**

```sql
WHERE submitted_at >= TIMESTAMPTZ '2026-11-01 00:00:00+00'
  AND submitted_at <  TIMESTAMPTZ '2026-12-01 00:00:00+00'
```

Never use `2026-11-30 23:59:59` as an inclusive endpoint.

### Exercise 28 — Execution Plans

Why might a DB pick a sequential scan despite an index existing on `submitted_at`?

**Answer:** the query may match most rows, the table may be tiny, statistics/selectivity may favor sequential reads, or random index/heap I/O costs more. Indexes never force planner choice; inspect `EXPLAIN` and measure.

### Exercise 29 — Snapshots

A dashboard executes two `SELECT`s with a concurrent commit in between. Why might the grand total disagree with the sum of group rows?

**Answer:** the two queries observed **two different database states**. Use consistent snapshot isolation or a materialized summary when cross-panel consistency matters.

### Exercise 30 — SQL Injection and Authorization

An API concatenates `student_id` from the URL directly into an SQL string. Name two issues to fix.

**Answer:** (1) use **parameterized queries** separating values from SQL syntax to prevent injection; (2) enforce backend **authorization** checking the caller may view that student rather than trusting URL IDs.

### Exercise 31 — Summary Report Case Study

Requirement: "per student, show enrolled course count, completed lesson count, and submission count." Structure the SQL so An's row never multiplies.

**Hint:** create three separate CTEs grouped by `student_id` from `enrollments`, `lesson_progress`, and `submissions` (each at most 1 row per student); `LEFT JOIN` all three onto `students` with `COALESCE` defaulting missing counts to 0.

### Exercise 32 — Average of Averages

Group A scores (8, 10); Group B scores (7). What is the true mean of all three scores, and can you compute `(AVG(A) + AVG(B)) / 2`?

**Answer:** `25 / 3 ≈ 8.33`; averaging 9 and 7 yields 8, which is **wrong**. When combining subgroup averages, weight by non-null item counts.

## 34. Checklist for Writing Queries and Data Reports

1. **Business question:** are we counting people, enrollments, lessons, or submissions?
2. **Grain:** what does one row represent in each source table and in the final output?
3. **Keys:** are PKs, FKs, unique constraints, and FDs clear?
4. **Population scope:** which learners/lessons/courses qualify, under which time bounds and permissions?
5. **`SELECT`:** selecting only needed columns and expressions?
6. **`WHERE`:** accurate row filters with explicit `AND`/`OR` parentheses?
7. **`NULL`:** using `IS NULL`, keeping missing data distinct from zero?
8. **Time bounds:** half-open intervals, explicit timezones, and clear reporting dates?
9. **`JOIN`:** right join keys and clear 1:1 / 1:N understanding?
10. **Outer joins:** which side stays preserved, and do filters belong in `ON` or `WHERE`?
11. **Fan-out:** are two child detail tables joined directly on the same key, multiplying counts?
12. **`COUNT`:** counting all rows, non-null columns, or distinct identifiers?
13. **`GROUP BY`:** do grouping keys match the intended metric grain?
14. **`HAVING`:** are aggregate conditions placed in `HAVING` rather than `WHERE`?
15. **`SUM`/`AVG`:** correct denominators and handling of nulls/ungraded rows?
16. **Division by zero:** how are rates defined when denominators equal zero?
17. **CTEs/subqueries:** how many rows per join key can each intermediate produce?
18. **Window functions:** should detail rows remain, or was one row per group wanted?
19. **"Latest":** deterministic tie-breakers defined, and kept distinct from "best"?
20. **`DISTINCT`:** hiding a broken join/grain instead of fixing it?
21. **`ORDER BY`:** stable ordering with unique tie-breakers for display and pagination?
22. **Page size:** API limits enforced alongside offset vs. keyset pagination?
23. **Performance:** indexes, selectivity, cardinality, join methods, and aggregate plans reviewed?
24. **Consistency:** metrics sharing one snapshot and acceptable replication/cache lag?
25. **Security:** parameterized queries, authorization checks, and tenant isolation enforced?
26. **Testing:** tested zero, null, duplicate, one-to-many, empty-group, and midnight-boundary cases?
27. **Observability:** measured query duration, actual rows, CPU/I/O/lock waits under realistic load?
28. **Interpretation:** metric definitions, units, timestamps, completeness, and cache policies documented?

## 35. Summary: From a Data Question to Accurate, Trustworthy Queries

In relational databases, `SELECT` computes output expressions, `WHERE` filters rows, `JOIN` combines relations, `GROUP BY` forms groups, `COUNT`/`SUM`/`AVG`/`MIN`/`MAX` aggregate metrics, and `HAVING` filters groups. `DISTINCT` deduplicates output tuples, and `ORDER BY` guarantees stable ordering.

**The biggest reporting hazards are rarely syntax errors.** Syntactically valid queries at the wrong grain double-count enrollments; `COUNT(*)` on outer joins turns empty groups into `1`; `AVG(points)` excludes `NULL` unlike substituting `0`; `NOT IN` hits `UNKNOWN` traps; daily groupings shift across timezones; and unsynchronized reads observe inconsistent snapshots.

Follow a reliable sequence: **define the metric → determine grain and keys → filter rows → join cleanly → group and aggregate properly → test edge cases → sort and bound output → measure and tune**. Whenever combining multiple one-to-many child tables, pre-aggregating each source to the **target grain** before joining keeps logic clear and verifiable.

Execution plans, indexes, and optimizers deliver speed without guaranteeing correctness. Transactions, snapshots, and replication govern **when data is observed**; parameterized queries and backend authorization govern **who can see what**. Great reports don't just run fast and print numbers—they carry clear **metric semantics, data boundaries, consistency, and access control**.

**Remember:** **filter rows with `WHERE`; combine with `JOIN ... ON`; group with `GROUP BY`; aggregate with `COUNT/SUM/AVG`; filter groups with `HAVING`**. Always keep **rows distinct from entities**, **`COUNT(*)` from `COUNT(column)`**, **`NULL` from `0`**, **`LEFT JOIN` from `INNER JOIN`**, and **logical evaluation order from physical execution plans**. Before asking "is this SQL fast?", prove **it measures the right thing**.
