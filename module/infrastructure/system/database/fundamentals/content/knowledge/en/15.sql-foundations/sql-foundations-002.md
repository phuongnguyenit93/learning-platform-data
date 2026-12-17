# Command Groups: Definition, Querying, Manipulation, Access Control, and Transactions

> **Chapter:** SQL Foundations  
> **Module:** DATABASE_FUNDAMENTALS

An online learning platform needs to **create student and course tables**, **find enrolled courses**, **record new enrollments**, **specify who may view or edit data**, and **ensure enrolling and reserving a seat succeed or fail together**. Those tasks can all involve SQL, yet they do not belong to the same command group.

SQL (**Structured Query Language**) is the language used to describe structure, read and modify data, manage part of access privileges, and control transactions in a relational database management system (RDBMS). For ease of learning, documentation commonly divides SQL into five groups: **DDL, DQL, DML, DCL, and TCL**.

These groups are a **common pedagogical classification**, not a rigid boundary applied identically by every management system. For example, `SELECT` is sometimes grouped into DML in a broad sense, and some administrative operations may be referred to under other group names. What matters is understanding **what a statement does, which structure or data it affects, who is allowed to run it, and whether it needs a transaction**.

This lesson uses **PostgreSQL** syntax for illustration. MySQL, SQL Server, SQLite, Oracle, and other DBMSs may differ in syntax, permissions, autocommit behavior, and support for specific commands.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish the functions and representative examples of **DDL, DQL, DML, DCL, and TCL**.
2. Create and alter tables with `CREATE` and `ALTER`; understand the effects and risks of `DROP` and `TRUNCATE`.
3. Write `SELECT` with `WHERE`, `JOIN`, `GROUP BY`, `HAVING`, `ORDER BY`, and `LIMIT`.
4. Insert, update, and delete data with `INSERT`, `UPDATE`, and `DELETE`; use `RETURNING` and handle conflicts in PostgreSQL.
5. Explain `GRANT`, `REVOKE`, roles, and the **principle of least privilege**.
6. Use `BEGIN`, `COMMIT`, `ROLLBACK`, and `SAVEPOINT` to control operations within a transaction.
7. Recognize practical issues regarding `NULL`, constraints, concurrency, dangerous statements, and differences across DBMSs.

## 1. Big Picture of the Five Command Groups

| Group | Full Name | Main Purpose | Typical Commands |
|---|---|---|---|
| **DDL** | Data Definition Language | Define and modify data structures/objects | `CREATE`, `ALTER`, `DROP`, `TRUNCATE` (classification varies by reference) |
| **DQL** | Data Query Language | Query, combine, filter, and aggregate data | `SELECT` |
| **DML** | Data Manipulation Language | Insert, update, and delete data in tables | `INSERT`, `UPDATE`, `DELETE`, `MERGE` in supporting DBMSs |
| **DCL** | Data Control Language | Grant and revoke access privileges on data objects | `GRANT`, `REVOKE` |
| **TCL** | Transaction Control Language | Define transaction boundaries and control points | `BEGIN`/`START TRANSACTION`, `COMMIT`, `ROLLBACK`, `SAVEPOINT` |

A simple diagram:

```mermaid
flowchart TD
    SQL["SQL"]
    SQL --> DDL["DDL\nDefine structure"]
    SQL --> DQL["DQL\nRead and query"]
    SQL --> DML["DML\nModify data"]
    SQL --> DCL["DCL\nGrant/revoke privileges"]
    SQL --> TCL["TCL\nControl transactions"]
    DDL --> SCHEMA["Tables, columns, constraints, indexes"]
    DQL --> RESULT["Query results"]
    DML --> ROWS["Data rows"]
    DCL --> ACCESS["Access privileges"]
    TCL --> TX["Commit or rollback"]
```

Mapping to the online learning platform example:

- **DDL:** create the `students` and `enrollments` tables.
- **DQL:** list students taking the SQL course.
- **DML:** insert a new enrollment.
- **DCL:** grant a reporting account read-only access to the necessary tables.
- **TCL:** when enrolling, both decrement remaining seats and insert the enrollment record as **one transaction**.

### Classify by Purpose, Not Just by SQL Keyword Usage

A normal `SELECT` statement reads data, whereas `SELECT ... FOR UPDATE` also acquires row locks to coordinate writes. A `CREATE TABLE` changes the schema, yet can be executed inside a transaction in PostgreSQL. An `INSERT ... RETURNING` both modifies data and returns a result.

Therefore, **DDL/DQL/DML/DCL/TCL provide orientation**, while actual execution behavior, locking, and permissions depend on the DBMS and transaction context.

## 2. Practice Dataset Used Throughout

Suppose the system manages:

- **Students**: each student has a unique email.
- **Courses**: each course has a unique code and a count of remaining seats.
- **Enrollments**: a student enrolls at most once in a course in this illustrative model; an enrollment has a status.

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "enrolls in"
    COURSES ||--o{ ENROLLMENTS : "receives"
    STUDENTS {
        bigint student_id PK
        varchar full_name
        varchar email UK
    }
    COURSES {
        bigint course_id PK
        varchar course_code UK
        integer seats_remaining
    }
    ENROLLMENTS {
        bigint enrollment_id PK
        bigint student_id FK
        bigint course_id FK
        varchar status
    }
```

The examples below are presented in the order: **create structure → insert sample data → read → modify → grant permissions → transactions**. To test in practice, use a **practice database**; never run write/delete commands verbatim in a production environment.

## 3. DDL — Defining and Modifying Data Structures

**DDL (Data Definition Language)** describes the structure that data must conform to. In a relational database, these are objects such as tables, columns, data types, keys, constraints, views, and indexes.

### 3.1. CREATE TABLE: Creating Tables and Declaring Constraints

```sql
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
        CHECK (BTRIM(full_name) <> ''),
    email VARCHAR(200) NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR(24) NOT NULL UNIQUE,
    title VARCHAR(150) NOT NULL,
    seats_remaining INTEGER NOT NULL DEFAULT 0
        CHECK (seats_remaining >= 0)
);

CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(12) NOT NULL DEFAULT 'ACTIVE'
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    CONSTRAINT uq_student_course UNIQUE (student_id, course_id)
);
```

In this DDL:

| Component | Function |
|---|---|
| `CREATE TABLE` | Creates a table object |
| `BIGINT`, `VARCHAR`, `INTEGER`, `TIMESTAMPTZ` | Selects data types |
| `GENERATED ALWAYS AS IDENTITY` | Lets the DBMS assign a technical ID number |
| `PRIMARY KEY` | Identifies a row, unique and non-`NULL` |
| `NOT NULL` | Requires the column to have a value |
| `UNIQUE` | Protects values/value combinations against duplication per DBMS rules |
| `REFERENCES` | Creates a foreign key requiring the referenced row to exist |
| `CHECK` | Validates a condition on values/rows |
| `DEFAULT` | Default value on insert when no value is supplied for the column |

For example, `seats_remaining` must be a **non-negative** integer. `UNIQUE(student_id, course_id)` forbids a student from having two enrollment rows for the same course. **Creating a table does not mean the table already has data**: if no rows have been inserted yet, the table may be completely empty.

### 3.2. ALTER TABLE: Modifying an Existing Schema

Suppose the product needs to store a description for each course:

```sql
ALTER TABLE courses
ADD COLUMN description TEXT;
```

The `courses` table now has an added `description` column. With the design above, existing rows receive `NULL` for the new column if no value has been populated yet. This is a **schema change**; previously existing rows remain.

Constraints can be added or designs adjusted as needed:

```sql
ALTER TABLE courses
ADD CONSTRAINT ck_course_code_nonblank
CHECK (BTRIM(course_code) <> '');
```

However, in a system that already has data, adding a constraint can **fail if existing rows violate it**, or affect lock duration and write load. You must check data, applications, and deployment plans before changing a schema.

### 3.3. CREATE INDEX: Supporting Queries

```sql
CREATE INDEX idx_enrollments_course_status
ON enrollments (course_id, status);
```

An index can help queries filtering by `course_id` and `status` under suitable conditions. It **does not change business enrollment counts**. In return, an index consumes storage and increases the cost of some write operations.

Do not create indexes out of habit. Measure queries and inspect plans with `EXPLAIN` before choosing columns and column order.

### 3.4. DROP and TRUNCATE: Commands Requiring Special Caution

```sql
-- DANGEROUS EXAMPLE ONLY, DO NOT RUN ON DATA TO KEEP:
DROP TABLE enrollments;

-- Delete all rows of a table while keeping the table structure:
TRUNCATE TABLE enrollments;
```

- `DROP TABLE` removes the **table object**, its structure, and its data. Dependent constraints may block the operation or lead to further consequences if options like `CASCADE` are used.
- `TRUNCATE` clears rows in a table, typically differing from `DELETE` in execution mechanism, locking, triggers, and filtering capability. There is no `WHERE` clause like `DELETE`.
- `TRUNCATE` is often grouped with DDL in introductory materials, though classification and transactional behavior vary among DBMSs.
- In PostgreSQL, most ordinary DDL can be inside a transaction and rolled back, including `TRUNCATE`. **Do not infer that every DBMS or every DDL statement shares the same rollback capability.**

**Safety principle:** only experiment on a practice database; before deploying a truly destructive command, verify the target object, privileges, backups, dependencies, and recovery plan.

### DDL Is Not Limited to Tables

Statements such as `CREATE VIEW`, `CREATE INDEX`, `CREATE SCHEMA`, or other object modifications also fall under data definition in common terminology. Features and syntax may differ among management systems.

## 4. Creating Sample Data to Illustrate DML and DQL

After creating the three tables in section 3, insert the data used throughout the lesson:

```sql
INSERT INTO students (full_name, email)
VALUES
    ('An',   'an@example.test'),
    ('Bình', 'binh@example.test');

INSERT INTO courses (course_code, title, seats_remaining)
VALUES
    ('SQL101', 'SQL căn bản',       1),
    ('DB201',  'Thiết kế dữ liệu',  2);
```

In this lesson, assume course `SQL101` already has An enrolled beforehand and **one seat remains**; `DB201` has no enrollees yet and has two seats remaining.

Add An's initial enrollment without **guessing auto-generated IDs**:

```sql
INSERT INTO enrollments (student_id, course_id, status)
SELECT s.student_id, c.course_id, 'ACTIVE'
FROM students AS s
CROSS JOIN courses AS c
WHERE s.email = 'an@example.test'
  AND c.course_code = 'SQL101';
```

At this point:

| Student | Course | Status | Course Seats Remaining |
|---|---|---|---:|
| An | SQL101 | ACTIVE | 1 |
| Bình | Not enrolled yet | — | — |
| — | DB201 | No enrollments yet | 2 |

To simplify the example, `seats_remaining` in the initial data **already represents the remaining seats after An's enrollment**. In a real system, every enroll/cancel flow must keep this seat count consistent via a properly designed transactional workflow. Never insert enrollments and decrement seats across uncontrolled separate write paths.

**Note:** the three `INSERT` statements in this section belong to **DML**, even though they are used to prepare data for queries.

## 5. DQL — Reading, Filtering, Joining, and Aggregating Data

**DQL (Data Query Language)** is typically associated with `SELECT`. It describes **the result to retrieve**, while the DBMS decides the access and processing plan to produce that result.

### 5.1. SELECT: Choosing Columns to Read

```sql
SELECT student_id, full_name, email
FROM students
ORDER BY student_id;
```

`SELECT *` can be useful when exploring data, but for APIs and operational queries you should consider **fetching only the needed columns**. Explicit column selection avoids transmitting unnecessary data and reduces fragility when schemas change.

### 5.2. WHERE: Filtering Rows by Condition

```sql
SELECT course_code, title, seats_remaining
FROM courses
WHERE seats_remaining > 0
ORDER BY course_code;
```

`WHERE` keeps rows whose condition evaluates to **TRUE**. If a condition involves `NULL`, SQL may evaluate it to **UNKNOWN**, and those rows are not kept.

To find absent values:

```sql
SELECT course_code
FROM courses
WHERE description IS NULL;
```

This query only runs after `ALTER TABLE ... ADD COLUMN description` in section 3.2 has been executed. Do not use `WHERE description = NULL`, because ordinary comparisons with `NULL` do not return `TRUE`.

### 5.3. JOIN: Combining Data from Multiple Tables

```sql
SELECT
    s.full_name,
    c.course_code,
    c.title,
    e.status
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
WHERE e.status = 'ACTIVE'
ORDER BY s.full_name, c.course_code;
```

With the initial sample data, the result contains **An – SQL101 – ACTIVE**. `JOIN` matches via foreign keys and primary keys, instead of duplicating student names and course titles in every enrollment row.

`INNER JOIN` keeps only rows with a valid match. `LEFT JOIN` keeps left-side rows even when the right side has no corresponding record.

### 5.4. GROUP BY and HAVING: Grouping and Filtering Groups

Count enrollments for each course, including courses without students:

```sql
SELECT
    c.course_code,
    COUNT(e.enrollment_id) AS enrollment_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.course_code
ORDER BY c.course_code;
```

Initial result:

| course_code | enrollment_count |
|---|---:|
| DB201 | 0 |
| SQL101 | 1 |

**Why use `COUNT(e.enrollment_id)` instead of `COUNT(*)`?** After a `LEFT JOIN`, a course with no enrollments still produces a result row with `e.*` columns as `NULL`. `COUNT(*)` counts that row too and would return 1; `COUNT(e.enrollment_id)` counts only actual enrollments.

Get only courses with **at least one enrollment**:

```sql
SELECT
    c.course_code,
    COUNT(e.enrollment_id) AS enrollment_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.course_code
HAVING COUNT(e.enrollment_id) >= 1;
```

- `WHERE` filters **rows before grouping**, in the logical interpretation of the query.
- `HAVING` filters **groups after aggregation**.

You cannot simply replace `HAVING COUNT(...) >= 1` with `WHERE COUNT(...) >= 1` in an ordinary aggregate query.

### 5.5. ORDER BY and LIMIT: Result Ordering

```sql
SELECT course_code, title
FROM courses
ORDER BY course_code ASC
LIMIT 10;
```

Relational tables do not guarantee a default row order. When paginating, provide a **clear and stable order**, usually adding a unique key when sort columns can have duplicates. `LIMIT` caps the number of returned rows; pagination syntax differs among DBMSs.

### 5.6. Logical Processing Order of SELECT

An easy-to-remember guide for many basic queries:

1. `FROM` and `JOIN`: determine sources and join conditions.
2. `WHERE`: filter rows.
3. `GROUP BY`: form groups.
4. `HAVING`: filter groups.
5. `SELECT`: compute and choose return expressions.
6. `ORDER BY`: sort results.
7. `LIMIT` or corresponding limit mechanism: take the required portion of results.

This is a **logical order for reasoning about results**, not a promise of the physical order executed by the DBMS optimizer. Complex queries add `DISTINCT`, window functions, `UNION`, and many other rules.

### Is SELECT Always a “Read-Only” Operation?

A normal `SELECT` statement does not modify business data. However, `SELECT ... FOR UPDATE` in PostgreSQL can **lock rows** to coordinate updates. Expressions calling functions with side effects or reading special objects also make the concept of “read-only” context-dependent. Do not rely solely on the keyword `SELECT` to determine all permissions and impacts.

## 6. DML — Inserting, Updating, and Deleting Data Rows

**DML (Data Manipulation Language)** changes the data state in tables. DML must normally satisfy data types, keys, `NOT NULL`, `CHECK`, and other constraints declared via DDL.

### 6.1. INSERT: Adding Rows

Example creating a new student:

```sql
INSERT INTO students (full_name, email)
VALUES ('Chi', 'chi@example.test')
RETURNING student_id, full_name, email;
```

`RETURNING` is a very useful PostgreSQL syntax: it returns values of the newly written row, including technical keys assigned by the DBMS. Some DBMSs have similar mechanisms with different syntax.

If you insert an email that already exists, the `UNIQUE(email)` constraint prevents two rows with the same value per DBMS comparison rules. The application must recognize and handle the error rather than creating duplicate profiles intending to clean them up later.

### 6.2. INSERT ... SELECT: Adding from a Query Result

```sql
INSERT INTO enrollments (student_id, course_id, status)
SELECT s.student_id, c.course_id, 'ACTIVE'
FROM students AS s
CROSS JOIN courses AS c
WHERE s.email = 'chi@example.test'
  AND c.course_code = 'DB201'
RETURNING enrollment_id, student_id, course_id;
```

This is DML using `SELECT` to determine source values. It shows that command groups are not completely isolated “boxes”: DML can contain queries.

**Note on the example:** this operation illustrates syntax and **does not update `seats_remaining`**. When seat count is a business invariant, you must use a transactional workflow synchronizing both changes (see the TCL section) or design seat calculation differently; do not adopt this statement as a complete enrollment feature.

### 6.3. UPDATE: Modifying Matching Rows

```sql
UPDATE students
SET full_name = 'An Nguyễn'
WHERE email = 'an@example.test'
RETURNING student_id, full_name;
```

The `WHERE` condition determines which rows are modified. If `WHERE` is omitted:

```sql
-- DANGEROUS ILLUSTRATION: can change the name of ALL students.
UPDATE students
SET full_name = 'Không xác định';
```

Therefore, when editing real data, you should:

- Check the condition with `SELECT` beforehand if appropriate.
- Verify the expected number of affected rows.
- Use transactions for operations requiring control or rollback capability.
- Consider concurrent updates, especially if the new value is calculated from previously read state.

### 6.4. DELETE: Deleting Rows

```sql
DELETE FROM enrollments
WHERE status = 'CANCELLED'
RETURNING enrollment_id, student_id, course_id;
```

With sample data having no `CANCELLED` enrollments yet, the statement deletes **0 rows**. When deleting real data, consider foreign keys and history-retention policies. Cancelled enrollments may need to be **kept with status `CANCELLED`** instead of deleted, if the system needs auditing.

Do not confuse:

- `DELETE FROM ... WHERE ...`: selects rows to delete by condition.
- `DELETE FROM ...` without `WHERE`: can delete all rows.
- `TRUNCATE TABLE ...`: clears all rows via its own mechanism, does not support `WHERE`.
- `DROP TABLE ...`: removes the entire table object.

### 6.5. UPSERT: Handling Uniqueness Conflicts

PostgreSQL supports `INSERT ... ON CONFLICT`. For example, if a student already has an enrollment for the same course, we want to ignore the duplicate record:

```sql
INSERT INTO enrollments (student_id, course_id, status)
SELECT s.student_id, c.course_id, 'ACTIVE'
FROM students AS s
CROSS JOIN courses AS c
WHERE s.email = 'an@example.test'
  AND c.course_code = 'SQL101'
ON CONFLICT (student_id, course_id) DO NOTHING
RETURNING enrollment_id;
```

Because An is already enrolled in SQL101 in the sample data, the command returns **0 rows**. That **does not mean a new enrollment was just created successfully**; the application must interpret it clearly.

`ON CONFLICT DO UPDATE` can also be used when business rules require updating an existing row. However, **a key conflict does not prove the incoming request's data is right to overwrite with**. You must verify status rules, permissions, and idempotency before updating.

### 6.6. DML and Constraints Are Complementary Layers

For example:

- Inserting an enrollment with a non-existent `student_id` → rejected by the foreign key.
- Inserting two enrollments with the same `(student_id, course_id)` pair → rejected by `UNIQUE`.
- Setting `seats_remaining = -1` → rejected by `CHECK`.
- Updating status to a code outside the declared set → rejected by `CHECK`.

These rules protect certain invariants inside the DBMS. However, `CHECK (seats_remaining >= 0)` **does not by itself guarantee** that decremented seats match every enrollment when two write statements run separately. That is why understanding TCL and concurrency is necessary.

## 7. DCL — Managing Access Privileges

**DCL (Data Control Language)** is used to **grant or revoke privileges** on data objects. The goal is not only to prevent unauthorized access, but also to limit an application bug from affecting data it has no business modifying.

### 7.1. GRANT and REVOKE

Suppose the system has a role used solely for reporting. In PostgreSQL, an administrator or owner with appropriate privileges can set up:

```sql
-- Group role that does not log in directly.
CREATE ROLE reporting_readonly NOLOGIN;

-- Assume tables are in the public schema.
GRANT USAGE ON SCHEMA public TO reporting_readonly;

GRANT SELECT ON TABLE
    students,
    courses,
    enrollments
TO reporting_readonly;
```

An existing login account can be granted the group role per system policy:

```sql
-- Illustration: analyst_account must already exist and be validly managed.
GRANT reporting_readonly TO analyst_account;
```

To revoke a directly granted privilege:

```sql
REVOKE SELECT ON TABLE enrollments
FROM reporting_readonly;
```

**Important:**

- `CREATE ROLE` is an operation creating an administrative object (often classified under DDL or administrative commands), whereas `GRANT`/`REVOKE` are classic DCL examples.
- `NOLOGIN` means the group role does not log in directly; privileges can be exercised through role membership when properly granted.
- A privilege `REVOKE`d from one role **is not necessarily completely lost** if the user still receives equivalent privileges from another role, `PUBLIC`, or another mechanism.
- Granting `SELECT` on existing tables **does not automatically grant privileges on every table created in the future**. PostgreSQL provides `ALTER DEFAULT PRIVILEGES` to manage default privileges per creator and schema, if needed.
- Authority to create roles, grant privileges, and manage membership depends on the executing account; these commands may not be runnable by an ordinary application account.

### 7.2. Principle of Least Privilege

| Component | Typical Need | Privileges to Consider |
|---|---|---|
| Reporting service | Read-only access to reporting tables/views | `SELECT` on exact target objects |
| Enrollment service | Read students/courses, create enrollments and reserve seats | Necessary `SELECT`/`INSERT`/`UPDATE` privileges, possibly via controlled procedures |
| Schema migration tool | Modify tables/constraints | Appropriate object-management privileges during deployment |
| Support staff | Look up and edit certain approved fields | Appropriate application roles and DBMS policies |

**Do not use a full database-owner account for every request from the application.** Also note:

- **Schema** privileges and **table** privileges are distinct layers.
- Table access privileges **do not replace** data-scope checks, such as a user only viewing students belonging to their organization; row-level security (RLS) policies and business authorization checks may be needed.
- Credentials must never be embedded verbatim in source code or public documentation.
- Privilege changes on a live system must consider which connections and services depend on those privileges.

### 7.3. REVOKE Is Not Like DELETE

`REVOKE SELECT` **revokes read permission**; it does not delete table data. `DELETE` **deletes data rows**; it does not directly revoke a role's privileges. The two commands serve different purposes and must be distinguished when assessing impact.

## 8. TCL — Controlling Transaction Boundaries

A **transaction** is a unit of operations that must be managed together. TCL commands let you determine when changes become official or are aborted.

Common commands:

| Command | Meaning |
|---|---|
| `BEGIN` or `START TRANSACTION` | Explicitly starts a transaction |
| `COMMIT` | Confirms valid changes in the transaction |
| `ROLLBACK` | Aborts uncommitted changes in the transaction |
| `SAVEPOINT name` | Marks a recovery point inside a transaction |
| `ROLLBACK TO SAVEPOINT name` | Undoes changes after the savepoint, keeping the transaction open |
| `RELEASE SAVEPOINT name` | Removes a savepoint; not equivalent to `COMMIT` for the whole transaction |

### 8.1. A Simple Transaction

Suppose we want to edit a student's display name but are not yet sure whether to keep the change:

```sql
BEGIN;

UPDATE students
SET full_name = 'Bình Trần'
WHERE email = 'binh@example.test';

-- Inside this same transaction, queries can see the change just made.
SELECT full_name
FROM students
WHERE email = 'binh@example.test';

ROLLBACK;
```

Because the final command is `ROLLBACK`, the uncommitted name update is cancelled. If the final command were replaced with `COMMIT` and the transaction succeeded, the change would be confirmed.

In many connection tools, **autocommit** mode automatically commits each standalone statement. When multiple operations need to be **one unit**, explicitly demarcate the transaction instead of assuming the client keeps all statements in the same transaction.

### 8.2. SAVEPOINT: Partial Rollback

```sql
BEGIN;

UPDATE students
SET full_name = 'An Nguyễn'
WHERE email = 'an@example.test';

SAVEPOINT before_optional_change;

UPDATE students
SET full_name = 'An A.'
WHERE email = 'an@example.test';

ROLLBACK TO SAVEPOINT before_optional_change;

COMMIT;
```

After `COMMIT`, the preserved name is **An Nguyễn**, because the `An A.` update occurred **after the savepoint** and was rolled back. A savepoint does not make prior changes permanent; **only `COMMIT` of the whole transaction** confirms changes that were not rolled back.

In PostgreSQL, when a statement raises an error inside a transaction, the error state must be handled appropriately (usually rolling back the transaction, or rolling back to a properly created savepoint). Do not continue executing statements as if the transaction were still normal.

### 8.3. How Does ACID Relate?

Four properties often cited with transactions:

- **Atomicity:** a group of operations is treated as one unit; failures must be handled so partially completed states are not exposed.
- **Consistency:** a transaction must preserve modeled/enforced constraints and invariants; the DBMS does not automatically know undeclared business rules.
- **Isolation:** coordinates concurrent transactions; the isolation level affects observed data and which anomalies can occur.
- **Durability:** committed changes are persisted by the DBMS according to its storage/recovery mechanisms and configured durability settings.

`BEGIN`/`COMMIT` do not replace accurate constraints, lock design, or application error handling and retries.

## 9. Example Coordinating DML + TCL: Enrolling and Reserving a Seat

This case shows why you need to distinguish command groups yet also **combine** them.

### 9.1. The Problem with Separate Writes

Suppose SQL101 has exactly **1 seat** left. When Bình enrolls, the system needs to:

1. Check and decrement `seats_remaining` of `SQL101` from 1 down to 0.
2. Insert a row into `enrollments` for Bình and SQL101.
3. If the student is not found, seats are full, or enrollment is duplicated, **no seat may be lost erroneously**.

Running two independent statements can cause the system to decrement a seat without inserting the enrollment. Two connections checking remaining seats before updating can also hit race conditions.

### 9.2. Using a Transaction and Conditional Update

In PostgreSQL, the following example uses a **data-modifying CTE** and `RETURNING`. The problem assumes each person enrolls in a course at most once, and **every seat-allocation/cancellation path** follows the same seat-management rule.

```sql
BEGIN;

WITH target_student AS (
    SELECT student_id
    FROM students
    WHERE email = 'binh@example.test'
),
reserved_seat AS (
    UPDATE courses
    SET seats_remaining = seats_remaining - 1
    WHERE course_code = 'SQL101'
      AND seats_remaining > 0
      AND EXISTS (SELECT 1 FROM target_student)
    RETURNING course_id
)
INSERT INTO enrollments (student_id, course_id, status)
SELECT s.student_id, r.course_id, 'ACTIVE'
FROM target_student AS s
CROSS JOIN reserved_seat AS r
RETURNING enrollment_id, student_id, course_id;

-- APPLICATION MUST CHECK: only COMMIT when exactly one enrollment succeeded.
COMMIT;
```

**Key point:** the `COMMIT` line above illustrates the **success** branch. In a real application, never unconditionally run `COMMIT` regardless of outcome:

- If `INSERT ... RETURNING` creates **1 row**, the transaction may commit when all other business conditions hold.
- If it creates **0 rows**, you must determine the cause (missing student, missing course, no seats left, etc.) and **roll back or handle explicitly**, never reporting success.
- If `UNIQUE(student_id, course_id)` is violated due to duplicate enrollment, the statement may error, requiring `ROLLBACK` of the PostgreSQL transaction. Upon rollback, the uncommitted seat decrement is also undone.
- If two connections try to take the last seat, `UPDATE ... WHERE seats_remaining > 0` is a conditional update on the course row. In PostgreSQL with ordinary row locking and isolation such as `READ COMMITTED`, the condition can be re-evaluated under contention on the same row, preventing both from decrementing seats below zero under this pattern.

**`CHECK(seats_remaining >= 0)` remains helpful but is insufficient alone**: it forbids negative numbers, without proving enrollments and seat counts always match if other write paths bypass the workflow.

### 9.3. Map of Command Groups in the Example

| Component | Primary Group | Effect |
|---|---|---|
| `CREATE TABLE courses` | DDL | Creates `seats_remaining` column and constraint |
| `SELECT student_id ...` | DQL | Finds the student to enroll |
| `UPDATE courses` | DML | Decrements seat count when seats remain |
| `INSERT INTO enrollments` | DML | Creates the enrollment record |
| `BEGIN`, `COMMIT` or `ROLLBACK` | TCL | Combines and confirms/aborts the whole workflow |
| `GRANT` on related tables | DCL | Grants the service privileges to run permitted operations |

This is **coordination among SQL command groups**, not “picking exactly one group” for a business feature.

## 10. TCL and Concurrency: Easy-to-Misunderstand Aspects

### 10.1. Do Two Queries in the Same Transaction Necessarily See the Same Data?

**Not necessarily.** In PostgreSQL at the default **`READ COMMITTED`** level, each statement normally sees a snapshot of data committed at the start of that statement. If another transaction commits between two `SELECT`s, the two results can differ.

At `REPEATABLE READ`, normal queries inside a transaction observe a more stable snapshot with respect to other transactions, while still seeing changes made by the transaction itself. Details of isolation levels and concurrency errors differ across DBMSs.

PostgreSQL syntax example:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS student_count
FROM students;

SELECT COUNT(*) AS enrollment_count
FROM enrollments;

COMMIT;
```

Do not assume a `READ COMMITTED` transaction reads an unchanging snapshot for its entire duration.

### 10.2. Transactions Do Not Make External Operations Atomic

If the application commits an enrollment in PostgreSQL and then sends an email or calls a payment gateway, an SQL `ROLLBACK` **cannot automatically undo an email already sent or an external service transaction**. Such workflows may require:

- Idempotency to avoid duplicate processing.
- Outbox patterns to record outbound messages within the same source transaction.
- Retries and failure-detection mechanisms.
- Compensation workflows when external systems have partially executed.

Do not confuse transaction scope **inside the DBMS** with a distributed transaction spanning every service.

### 10.3. Is DDL Transactional?

In PostgreSQL, many commands like `CREATE TABLE` and `ALTER TABLE` can roll back inside a transaction. However, some administrative operations have special restrictions; for example, `CREATE INDEX CONCURRENTLY` cannot run inside a normal transaction block.

Some other DBMSs perform an **implicit commit** when executing many DDL commands. Therefore, before writing schema migration scripts, check the documentation for **the exact DBMS and version in use**, rather than inferring from a DDL/TCL classification table.

## 11. Results, Affected Row Counts, and SQL Errors

A statement executing without raising an error **does not necessarily achieve the business goal**.

| Situation | What Might Have Happened | What the Application Must Do |
|---|---|---|
| `SELECT` returns 0 rows | No data matches the condition | Distinguish “not found” from system error |
| `UPDATE ... WHERE ...` affects 0 rows | No matching rows, version mismatch, or status changed | Check expectations, possibly re-read |
| `DELETE ... WHERE ...` affects 0 rows | No rows to delete | Do not report successful deletion if existence was expected |
| `INSERT ... ON CONFLICT DO NOTHING` returns 0 rows | Skipped due to conflict or empty `SELECT` source | Check result and reason |
| `INSERT` violates FK/UNIQUE | DBMS rejected operation | Handle error, roll back transaction appropriately |
| `COMMIT` fails due to conflict or deferred constraint | Transaction did not confirm as expected | Recognize error and decide retry/recovery |

PostgreSQL's `RETURNING` and affected-row counts from drivers are useful tools, but must be interpreted against **business invariants**. For instance, for an enrollment operation, “0 rows inserted” does not mean “enrollment completed”.

### Error Codes and Exceptions

PostgreSQL uses SQL state codes (SQLSTATE) to categorize errors such as uniqueness violations, foreign key violations, or serialization failures. Applications should **catch structured error codes/types** whenever possible instead of parsing localized error message strings. Internal technical messages and user-facing messages should be kept separate.

## 12. Avoiding SQL Injection and Unsafe Manipulation Statements

Knowing command groups is not enough to ensure safety. When an application builds SQL from user data, it must use **parameterized queries** instead of direct string concatenation.

Example presented in **pseudocode**, because placeholder syntax depends on the driver:

```text
WRONG:
sql = "SELECT * FROM students WHERE email = '" + userInput + "'"

RIGHT IN PRINCIPLE:
sql = "SELECT student_id, full_name FROM students WHERE email = ?"
database.execute(sql, parameters = [userInput])
```

Benefit: input values are treated as **data**, not concatenated directly into SQL syntax. For certain dynamic structural parts like **table names or column names**, value placeholders usually cannot be used directly; use an allowlist and the driver/DBMS identifier-quoting mechanism.

Other safe habits:

- Grant only necessary privileges to application accounts.
- For `UPDATE`/`DELETE`, verify `WHERE` and expected row counts.
- Enforce constraints in the DBMS, not only in the UI.
- Use transactions when multiple steps must be consistent.
- Never run `DROP`, `TRUNCATE`, or bulk data operations without a verification/recovery plan.
- Never put passwords or secret keys into SQL examples, application logs, or source commits.

## 13. Common Misconceptions

| Misconception | More Accurate Understanding |
|---|---|
| “SQL is only for SELECT.” | SQL also defines structure, modifies data, manages privileges, and controls transactions. |
| “DDL inserts data into tables.” | DDL primarily defines/alters structure; `INSERT` is DML for adding rows. |
| “DQL is a mandatory label in every DBMS.” | DQL is a common teaching classification; many sources include `SELECT` in DML broadly. |
| “DML cannot contain SELECT.” | `INSERT ... SELECT` and many DML expressions can use query results. |
| “SELECT never acquires locks or has side effects.” | `SELECT ... FOR UPDATE` can lock rows; behavior also depends on expressions/functions. |
| “`WHERE column = NULL` finds NULL values.” | Use `IS NULL`; normal comparisons with `NULL` return UNKNOWN. |
| “`COUNT(*)` after LEFT JOIN is always the right-table row count.” | It counts padded unmatched rows; use `COUNT(right_table_non_NULL_key)` to count real records. |
| “`UPDATE` without WHERE only edits the first row.” | It can modify **all** rows. |
| “`DEFAULT 0` automatically turns explicit `NULL` into 0.” | No; explicit `NULL` can still violate `NOT NULL`. |
| “GRANTing to a role gives everyone access.” | Privileges depend on membership, schema/object grants, and effective inheritance paths. |
| “REVOKE deletes rows the user could view.” | REVOKE revokes privileges; it does not delete data. |
| “COMMIT and ROLLBACK are two similar ways to finish.” | COMMIT confirms changes; ROLLBACK aborts uncommitted changes. |
| “With BEGIN/COMMIT, constraints aren't needed.” | Transactions don't automatically know business rules; locks, CHECK, FK, UNIQUE, and proper logic are still needed. |
| “Every DDL statement can roll back on every DBMS.” | Implicit commit rules and transactional DDL support differ across management systems. |
| “An SQL statement returning 0 rows means it succeeded.” | No rows may have matched; verify postconditions and business outcomes. |

## 14. Process for Choosing Command Groups When Solving a Requirement

When receiving a new requirement, you can ask questions in sequence:

| Question | Typical Direction |
|---|---|
| **Is the data structure sufficient yet?** | DDL: create/alter tables, keys, constraints, indexes |
| **What data needs to be viewed?** | DQL: `SELECT`, filtering, JOIN, aggregation |
| **Which rows need to be added/updated/deleted?** | DML: `INSERT`, `UPDATE`, `DELETE` |
| **Which accounts are allowed to operate?** | DCL: `GRANT`, `REVOKE`, roles |
| **Must the changes succeed or fail together?** | TCL: `BEGIN`, `COMMIT`, `ROLLBACK` |
| **Can two requests arrive simultaneously?** | Consider transactions, locks, unique constraints, isolation levels, and retries |
| **How will the result be verified?** | `RETURNING`, affected row counts, verification `SELECT`, constraint testing |

In real operations, a single feature may require **all five groups**: creating schema, querying data, modifying data, granting permissions, and closing transactions properly.

## 15. Self-Check Exercises

**Question 1.** Classify `CREATE TABLE`, `SELECT`, `UPDATE`, `GRANT`, and `COMMIT` into the five corresponding command groups.

**Question 2.** Why does `CREATE TABLE enrollments (...)` not mean the table already contains enrollments?

**Question 3.** Does `ALTER TABLE courses ADD COLUMN description TEXT` change the schema or row data state? What value might existing rows get in the new column?

**Question 4.** Why should `SELECT` retrieving student names and enrolled courses use `JOIN`, rather than duplicating names inside `enrollments`?

**Question 5.** A `LEFT JOIN` query counts enrollments for each course. Why should you use `COUNT(e.enrollment_id)` instead of `COUNT(*)`?

**Question 6.** To get courses with at least five enrollments, should you filter with `WHERE` or `HAVING COUNT(...) >= 5`?

**Question 7.** What can `UPDATE students SET full_name = 'A'` without `WHERE` cause?

**Question 8.** `INSERT ... ON CONFLICT DO NOTHING RETURNING enrollment_id` returns 0 rows. Can you report “just created a new enrollment”?

**Question 9.** State the differences among `DELETE FROM enrollments WHERE ...`, `TRUNCATE enrollments`, and `DROP TABLE enrollments`.

**Question 10.** A read-only role is granted `GRANT SELECT` but not `GRANT INSERT`. Can a user in that role insert students just because they can view the table?

**Question 11.** Does `REVOKE SELECT ON students FROM reporting_readonly` delete student data?

**Question 12.** After `BEGIN`, an update succeeds, but the transaction calls `ROLLBACK`. Do the uncommitted changes remain?

**Question 13.** Two processes simultaneously try to take the last seat for course SQL101. Why is `SELECT seats_remaining` first and then `UPDATE` unsafe? What might the fix be?

**Question 14.** When inserting an enrollment and decrementing remaining seats belong to one business operation, what happens if decrementing seats succeeds while inserting the enrollment fails? How does TCL help?

**Question 15.** Why shouldn't you concatenate a user's email string directly into an SQL `SELECT`? What mechanism should be used?

**Question 16.** A script runs `CREATE TABLE` followed by `ROLLBACK`. Can you assume the table definitely disappears on every DBMS? Why?

### Suggested Answers

1. `CREATE TABLE` → **DDL**; `SELECT` → **DQL**; `UPDATE` → **DML**; `GRANT` → **DCL**; `COMMIT` → **TCL**.
2. Because DDL creates **structure and constraints**; data must be inserted via DML or loaded from another source.
3. Changes **the schema**; existing rows can get `NULL` in `description` under a nullable, default-free declaration.
4. Because authoritative names live in `students`/`courses`; foreign keys allow combining on read, reducing redundancy and update anomalies.
5. Because `COUNT(*)` also counts unmatched rows padded by LEFT JOIN; `COUNT(e.enrollment_id)` only counts actual enrollments.
6. Use **`HAVING COUNT(...) >= 5`** to filter results by each group's count.
7. It can update **every row** in the table, not just one student.
8. **No.** 0 rows indicates no new enrollment was inserted; you must distinguish conflict from missing source data.
9. `DELETE ... WHERE` deletes matching rows; `TRUNCATE` clears table rows via its own mechanism without `WHERE`; `DROP` removes the table object.
10. **Not via SELECT privilege alone.** Write privileges or another authorized mechanism by design are required.
11. **No.** It revokes the granted privilege, without deleting rows.
12. **No.** `ROLLBACK` aborts uncommitted changes in the transaction.
13. Both processes can read the old seat count; use conditional **`UPDATE ... WHERE seats_remaining > 0`**, check affected row counts, and protect within an appropriate transaction.
14. If handled separately, a seat can be lost erroneously. Combine both operations into one transaction so they **commit together** or **roll back on failure**.
15. Because of **SQL injection** risk and quoting bugs. Use **parameterized queries**, never concatenating data strings into SQL syntax.
16. **No.** Transactional DDL / implicit commit behavior varies by DBMS and command type; you must check the management system in use.

## Key Takeaways

- **DDL** designs structure; **DQL** queries; **DML** modifies rows; **DCL** manages privileges; **TCL** controls transactions.
- **Classification is a learning aid**, not a substitute for understanding each command's behavior on a specific DBMS.
- Reading properly requires understanding `JOIN`, `WHERE`, `GROUP BY`, `HAVING`, `NULL`, and result ordering; writing properly requires knowing `INSERT`, `UPDATE`, `DELETE`, `RETURNING`, keys, and constraints.
- **Least privilege** limits the impact of mistakes and unauthorized access; `GRANT`/`REVOKE` are not data-row operations.
- **Transactions and concurrency** protect multi-step changes; always check affected row counts and handle errors so you never report false success.
- In real deployments, use **parameterized queries, permission checks, schema-change planning, and recovery plans**.
