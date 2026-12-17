# Data Redundancy and Insertion, Update, or Deletion Anomalies

A training center stores student enrollments in **a single table**. Each row includes student ID, student name, course ID, course title, and tuition fee. When a course has many students, the course title and tuition fee are copied repeatedly across multiple rows.

At first, this design looks convenient: opening one table shows all the information. However, when the center **renames a course**, **opens a course that has no students yet**, or **deletes the last enrollment**, anomalies begin to appear.

These are the three classic design flaws: **update anomaly**, **insertion anomaly**, and **deletion anomaly**. They usually stem from storing **multiple independent facts** in the same relation, forcing one fact to depend on whether data for another fact exists.

This lesson belongs to the **Data Normalization** chapter of **DATABASE_FUNDAMENTALS**. This topic connects directly to the relational model, primary/foreign keys, functional dependencies, SQL, integrity constraints, and transactions. The goal is not to "ban all repeated data," but to **place each fact in its proper place of management to reduce the risk of inconsistency**.

After this lesson, you can:

- Distinguish **harmful data redundancy** from valid repetition of a foreign key value.
- Explain the three types of anomalies using concrete data and SQL operations.
- Infer **functional dependencies** that cause redundancy, distinguishing dependencies on the full key, part of the key, or via an intermediate attribute.
- Split tables following basic normalization steps to store students, courses, and enrollments separately.
- Identify cases where storing copies or precomputed data is intentional and the conditions for managing them safely.
- Build a design review checklist and propose tests for insert, update, and delete operations.

## 1. What is data redundancy?

**Data redundancy** is the condition where the same fact or information derivable from other facts is stored repeatedly in multiple places. The key is identifying **which fact** is being stored multiple times.

In the training system:

- "Student `S01` is named An" is a fact belonging to **the student**.
- "Course `SQL101` is titled Basic SQL" is a fact belonging to **the course**.
- "Student `S01` enrolled in course `SQL101` on Jan 10" is a fact belonging to **the enrollment relationship**.

If every enrollment row stores both `student_name` and `course_title`, the first two facts are copied into every enrollment record.

### Valid data repetition is not necessarily harmful redundancy

Consider an orders table:

| order_id | customer_id |
| ---: | ---: |
| 101 | 7 |
| 102 | 7 |
| 103 | 9 |

`customer_id = 7` appears twice because **one customer has many orders**. This is how a table represents a one-to-many relationship using a foreign key, not a normalization error.

Conversely, if both rows above also store `customer_name = 'An'` and `customer_email = 'an@example.org'` solely to display current details, the application must update multiple records whenever the customer changes their email. This duplication can cause inconsistency.

| Repetition type | Example | Assessment |
| --- | --- | --- |
| Foreign key repetition | Multiple orders have the same `customer_id`. | Usually valid; represents a relationship. |
| Repeating descriptive attributes of a parent table | Each order copies the current `customer_name`. | Needs review for redundancy and update anomalies. |
| Value repetition from `JOIN` | Customer name appears on every order line. | Can be valid because this is a **query result**, not a stored copy. |
| Storing a value **at transaction time** | `unit_price_at_purchase` on an invoice line. | May be necessary to preserve history; not identical to the current price. |
| Storing a controlled aggregate | `daily_sales_total` computed from transactions. | Can be an intentional optimization, but requires synchronization/reconciliation processes. |

**Do not judge a design solely by how many times a string appears.** Ask: "Do the repeated values represent the exact **same fact** that must be kept consistent?"

## 2. Unnormalized illustrative table: students and courses mixed together

Suppose the business rules are:

1. Each student has a unique `student_id` and one current display name.
2. Each course has a unique `course_id`, a current title, and a **current listed tuition fee**.
3. A student may enroll in many courses; a course may have many students.
4. In this simple example, each pair `(student_id, course_id)` has at most **one enrollment**.
5. The `tuition` field in the illustrative table means the **current listed tuition fee of the course**, not a transaction-locked tuition fee per student.

The initial design merges all three types of facts into the `enrollment_flat` table:

| student_id | student_name | course_id | course_title | tuition | enrolled_on |
| --- | --- | --- | --- | ---: | --- |
| S01 | An | SQL101 | Basic SQL | 1.200.000 | 2026-01-10 |
| S01 | An | DB201 | Data Administration | 1.500.000 | 2026-01-12 |
| S02 | Bình | SQL101 | Basic SQL | 1.200.000 | 2026-01-11 |

**Intended primary key:** `(student_id, course_id)`. Each row represents **one enrollment**.

Across the three rows:

- The name **An** repeats because student S01 enrolled in two courses.
- The course title **Basic SQL** and tuition **1.200.000** repeat because course SQL101 has two students.
- `enrolled_on` belongs to **the enrollment** and can differ per pair; this information matches the table's grain.

PostgreSQL SQL example to set up the scenario:

```sql
CREATE TABLE enrollment_flat (
    student_id VARCHAR(12) NOT NULL,
    student_name VARCHAR(120) NOT NULL,
    course_id VARCHAR(12) NOT NULL,
    course_title VARCHAR(200) NOT NULL,
    tuition NUMERIC(12, 2) NOT NULL CHECK (tuition >= 0),
    enrolled_on DATE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);

INSERT INTO enrollment_flat
    (student_id, student_name, course_id, course_title, tuition, enrolled_on)
VALUES
    ('S01', 'An',   'SQL101', 'Basic SQL',           1200000, DATE '2026-01-10'),
    ('S01', 'An',   'DB201',  'Data Administration', 1500000, DATE '2026-01-12'),
    ('S02', 'Bình', 'SQL101', 'Basic SQL',           1200000, DATE '2026-01-11');
```

Note: `PRIMARY KEY(student_id, course_id)` **only guarantees that the enrollment key pair does not duplicate**, not that every row with `course_id = 'SQL101'` records the same `course_title` or `tuition`.

## 3. Update anomaly

An **update anomaly** occurs when changing **one fact** requires modifying **multiple duplicate records**, creating the risk that records describing the same fact end up with different values.

For example, the administrator renames course SQL101 from **Basic SQL** to **Introduction to SQL**.

If a manual operation updates only one row:

```sql
UPDATE enrollment_flat
SET course_title = 'Introduction to SQL'
WHERE student_id = 'S01'
  AND course_id = 'SQL101';
```

Result:

| student_id | course_id | course_title |
| --- | --- | --- |
| S01 | SQL101 | Introduction to SQL |
| S02 | SQL101 | Basic SQL |

**The same course SQL101 now has two different current titles.** The update succeeded in SQL terms, yet violated the business rule that each course has one current title.

A better manual fix on the **merged table** is:

```sql
UPDATE enrollment_flat
SET course_title = 'Introduction to SQL'
WHERE course_id = 'SQL101';
```

However, the design still has issues: every time a course attribute changes, the application must update **all related enrollment rows**. As enrollment counts grow, the number of rows to write increases. If another service writes data without following the same procedure, inconsistency can return.

### Why don't transactions solve the root cause?

An SQL transaction can ensure **all rows are updated together or rolled back**, preventing partial updates. However, a transaction **does not automatically force every program to remember to run the `UPDATE` with the right scope**.

The storage structure still permits multiple differing copies of `course_title`. Normalization aims to reduce the need to update a single fact in multiple places from the start.

### Detecting existing inconsistent data

An illustrative audit query:

```sql
SELECT course_id,
       COUNT(DISTINCT course_title) AS different_titles
FROM enrollment_flat
GROUP BY course_id
HAVING COUNT(DISTINCT course_title) > 1;
```

It finds courses with **multiple distinct non-`NULL` titles** across records. This is a **detection** method, not a constraint that automatically prevents errors. If fields are nullable, `NULL` must be evaluated separately because `COUNT(DISTINCT ...)` ignores missing values.

## 4. Insertion anomaly

An **insertion anomaly** occurs when storing **one valid fact** is forced to wait for another nonexistent fact, or requires inserting dummy data just to satisfy the table structure.

For example, the center decides to open a new course:

```text
course_id    = 'AI301'
course_title = 'Introduction to AI'
tuition      = 1800000
```

Course AI301 **has no enrolled students yet**. However, `enrollment_flat` requires both `student_id` and `course_id` in its composite primary key. A row containing only course information cannot be inserted:

```sql
-- Illustrates an INVALID statement for the current table.
INSERT INTO enrollment_flat
    (student_id, student_name, course_id, course_title, tuition, enrolled_on)
VALUES
    (NULL, NULL, 'AI301', 'Introduction to AI', 1800000, NULL);
```

The statement is rejected because primary key columns and `NOT NULL` columns do not allow missing values.

You should not "solve" this by creating a dummy student `'TEMP'` or a dummy enrollment. Non-existent data misleads reports and other processes. The real issue is that **course information is forced to coexist with enrollment information**.

Another variant: to add student S03 before they choose a course, there is likewise no enrollment row to independently store their name and ID.

**Conclusion:** A flawed design makes the **lifecycles of courses and students** depend on the **lifecycle of enrollments**, even though they are independent entities.

## 5. Deletion anomaly

A **deletion anomaly** occurs when deleting data about **one fact** accidentally destroys data about **an independent fact** that still needs to exist.

In the sample table, only student S01 is enrolled in `DB201`. When the student cancels and the center decides to delete the enrollment row:

```sql
DELETE FROM enrollment_flat
WHERE student_id = 'S01'
  AND course_id = 'DB201';
```

Now **no row remains** containing:

```text
course_id    = 'DB201'
course_title = 'Data Administration'
tuition      = 1500000
```

From a "delete enrollment" operation, the application also erased the fact that "the center offers course DB201." If the program still exists and can open new classes, this is **unwanted data loss**.

Similarly, if student S02 has only one enrollment and that row is deleted, S02's name and ID disappear from `enrollment_flat`, even though the student remains a valid user.

### Does soft delete fix it?

Adding an `is_deleted` or `cancelled_at` column to enrollment rows can help **keep history**, but **does not separate course/student data** from the enrollment record. If read operations only select active enrollments, information about a course with no active enrollments remains difficult to manage. The lifecycle dependency bug persists.

**The structural solution** is to store course and student entities **independently**, and have enrollments reference them.

## 6. Summary of the three anomalies on the same design

| Business operation | Desired action | Why the merged table causes anomalies | Consequence |
| --- | --- | --- | --- |
| **Update** | Rename SQL101. | Course title is copied into every enrollment. | Missed rows → one course has multiple titles. |
| **Insert** | Create course AI301 with no students yet. | Row requires both `student_id` and `course_id`. | Cannot insert or forced to create dummy records. |
| **Delete** | Delete the last enrollment of DB201. | DB201 info exists only in the enrollment row. | Course info is lost even though the course still exists. |

The common root cause is not that SQL lacks a special operator. **Multiple types of facts with distinct lifecycles are placed together in one row whose key represents an enrollment.**

A helpful heuristic: ask "if **no relationship records remain**, does the parent entity still need to exist?". If the answer is "yes" yet the design cannot represent it, you have likely over-merged entities.

## 7. Finding the root cause with functional dependencies

A **functional dependency (FD)** is a relationship between attribute sets: `X → Y` means that in **every valid data state**, two rows with the same `X` value must have the same `Y` value. This is a **business rule**, not a conclusion drawn merely from a few sample rows.

In the merged design, suppose the confirmed rules are:

```text
student_id → student_name
course_id  → course_title, tuition
(student_id, course_id) → enrolled_on
```

Interpretation:

- Student ID determines the student's **current** name.
- Course ID determines the course's **current listed** title and tuition.
- The student–course pair determines the enrollment date, since the example allows one enrollment per pair.

With primary key `(student_id, course_id)`, the columns `student_name`, `course_title`, and `tuition` **do not fully depend on the entire key**:

- `student_name` depends only on `student_id`.
- `course_title` and `tuition` depend only on `course_id`.

This is a **partial dependency** associated with a 2NF violation in the illustrative design. Placing student and course names in the enrollment table causes attributes to be duplicated proportional to the number of enrollment records.

### FDs are not inferred from coincidental duplicate absence

If two rows happen to have different names or both happen to be `'An'`, you cannot conclude `student_name → student_id`. Multiple students can share the same name.

If today each course has one tuition fee, but next year the same course can have different prices per **class offering**, then `course_id → tuition` no longer reflects the business accurately. Then you may need:

```text
offering_id → course_id, tuition_for_offering
```

or a time-based pricing model. **Functional dependencies must be confirmed before deciding to split tables.**

## 8. Normalization: separating facts by what identifies them

**Normalization** is the process of organizing data based on dependencies and keys to reduce redundancy that causes anomalies. In the example:

- **Student** details belong to the `students` table, identified by `student_id`.
- **Course** details belong to the `courses` table, identified by `course_id`.
- **Enrollment** details belong to the `enrollments` table, identified by the pair `(student_id, course_id)`.

Diagram:

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "enrolls in"
    COURSES ||--o{ ENROLLMENTS : "has enrollment"

    STUDENTS {
        varchar student_id PK
        varchar student_name
    }
    COURSES {
        varchar course_id PK
        varchar course_title
        decimal tuition
    }
    ENROLLMENTS {
        varchar student_id PK,FK
        varchar course_id PK,FK
        date enrolled_on
    }
```

A concise notation:

```text
Before:
  enrollment_flat(
    student_id, student_name, course_id,
    course_title, tuition, enrolled_on
  )

After:
  students(student_id, student_name)
  courses(course_id, course_title, tuition)
  enrollments(student_id, course_id, enrolled_on)
```

Foreign keys in `enrollments` **are allowed to repeat**: one student can have many enrollments and one course can have many students. What we eliminate is **copying the current name and tuition into every enrollment record**.

## 9. Implementing the normalized schema in PostgreSQL

Below is a runnable version in an **empty test database**. The new tables are created independently of `enrollment_flat` to compare how data is organized:

```sql
CREATE TABLE students (
    student_id VARCHAR(12) PRIMARY KEY,
    student_name VARCHAR(120) NOT NULL
);

CREATE TABLE courses (
    course_id VARCHAR(12) PRIMARY KEY,
    course_title VARCHAR(200) NOT NULL,
    tuition NUMERIC(12, 2) NOT NULL CHECK (tuition >= 0)
);

CREATE TABLE enrollments (
    student_id VARCHAR(12) NOT NULL
        REFERENCES students(student_id),
    course_id VARCHAR(12) NOT NULL
        REFERENCES courses(course_id),
    enrolled_on DATE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
```

Now we can insert the three types of data independently:

```sql
INSERT INTO students (student_id, student_name)
VALUES ('S01', 'An'), ('S02', 'Bình');

INSERT INTO courses (course_id, course_title, tuition)
VALUES
    ('SQL101', 'Basic SQL',           1200000),
    ('DB201',  'Data Administration', 1500000),
    ('AI301',  'Introduction to AI',  1800000);

INSERT INTO enrollments (student_id, course_id, enrolled_on)
VALUES
    ('S01', 'SQL101', DATE '2026-01-10'),
    ('S01', 'DB201',  DATE '2026-01-12'),
    ('S02', 'SQL101', DATE '2026-01-11');
```

Key point: **course AI301 is stored successfully even without students**. We can also add new students to `students` without needing any rows in `enrollments`.

### Updating one fact in one place

```sql
UPDATE courses
SET course_title = 'Introduction to SQL'
WHERE course_id = 'SQL101';
```

Only the row describing course SQL101 is updated; when queried, all related enrollments see the **latest title** via the `course_id` link.

### Deleting an enrollment without deleting the course

```sql
DELETE FROM enrollments
WHERE student_id = 'S01'
  AND course_id = 'DB201';
```

Course `DB201` **remains in `courses`**. Student `S01` also **remains in `students`**. This accurately reflects that "cancelling or deleting an enrollment" does not implicitly mean "deleting the curriculum" or "deleting the student profile."

### Querying the full combined view

```sql
SELECT e.student_id,
       s.student_name,
       e.course_id,
       c.course_title,
       c.tuition,
       e.enrolled_on
FROM enrollments AS e
JOIN students AS s
  ON s.student_id = e.student_id
JOIN courses AS c
  ON c.course_id = e.course_id
ORDER BY e.student_id, e.course_id;
```

The query result may **repeat** `student_name` or `course_title` across multiple rows, but this is a **joined output for reading**, not an independently stored copy of data inside each enrollment record.

## 10. Why do keys and constraints help, yet not replace normalization?

In the initial `enrollment_flat` table, you can set:

```sql
PRIMARY KEY (student_id, course_id)
```

This constraint protects **one enrollment per pair**. It does not automatically enforce:

```text
course_id = 'SQL101'  ⇒  course_title must be uniform
```

if `course_title` is stored repeatedly across rows. A single-column `UNIQUE(course_id)` is also not a solution: it would **forbid a course from having multiple students**, immediately violating the M:N business relationship.

After splitting the tables:

- `courses.course_id PRIMARY KEY` ensures each course has **one course info row**.
- `students.student_id PRIMARY KEY` ensures each student has **one student info row**.
- `enrollments` has **two FKs** so enrollments cannot point to non-existent courses or students.
- `PRIMARY KEY(student_id, course_id)` preserves the rule of no duplicate pairs in the simple version.

These constraints together with the new table structure **directly express the dependencies** confirmed by the business.

### Deletion rules

FK defaults and `ON DELETE` choices must be designed according to business rules. If a course has enrollments, deleting the row in `courses` can be rejected by the FK; this is referential protection.

Do not put `ON DELETE CASCADE` on every relationship just so `DELETE` succeeds. If deleting a course wipes out all enrollment history without being requested, you introduce another kind of **data loss**.

## 11. From intuition to 1NF, 2NF, and 3NF

**Normal forms** are formal criteria for evaluating relational structure based on attributes and dependencies. This lesson focuses on **anomalies**, so the section below presents an introductory level to show the path from cause to solution.

### 11.1. First Normal Form (1NF)

In introductory teaching, 1NF requires each attribute in a row to hold **one value from a defined domain**, rather than a repeating list with internal structure that needs to be split and processed as multiple independent values.

For example, do not cram:

```text
student_id | phone_numbers
S01        | "090...,091...,092..."
```

if each number needs to be searched, validated, and managed separately. Instead, you can design:

```text
students(student_id, student_name, ...)
student_phones(student_id, phone_number, label, ...)
```

A table with a JSON or array column is **not automatically wrong**; you must evaluate the data model, value domain, and query needs. For the goal of a **normalized relational schema**, independent multi-valued data should generally be modeled as rows with clear keys.

**Note:** The `enrollment_flat` table in section 2 may already satisfy 1NF under this simple interpretation, because each cell holds a single value. That **does not prevent** insertion, update, and deletion anomalies.

### 11.2. Second Normal Form (2NF)

In basic presentation, 2NF eliminates cases where **a non-key attribute depends on a proper subset of a candidate key**, rather than depending fully on the key.

In the example, key `(student_id, course_id)` consists of two attributes; however:

```text
student_id → student_name
course_id  → course_title, tuition
```

Student/course descriptive attributes depend on **part of the key**. Splitting into `students`, `courses`, and `enrollments` removes this anomaly.

If a table only has a single-column candidate key, it has no **non-empty proper subset** of that key in the usual sense, so that specific type of partial dependency does not arise. However, the table **can still** violate 3NF due to transitive dependencies.

### 11.3. Third Normal Form (3NF)

A table can have no partial dependencies yet still store duplicate information because **a non-key attribute depends on another attribute**.

For example:

```text
students_extended(
  student_id,
  student_name,
  department_id,
  department_name
)
```

Suppose:

```text
student_id    → student_name, department_id
department_id → department_name
```

Thus the department name is determined by `department_id`, while the student is determined by `student_id`. If there are many students in the same department, `department_name` is repeated. Renaming a department requires updating many rows; deleting the last student of a department can lose department information.

A better design:

```text
departments(department_id, department_name)
students(student_id, student_name, department_id)
```

**An approximate rule of thumb to start:** attributes describing an entity should depend on **that entity's key**, not belong to another independent entity copied into the table.

**More precisely:** 3NF is defined using functional dependencies and candidate keys: for every non-trivial functional dependency `X → A`, either `X` is a **superkey** or `A` is a **prime attribute** (belonging to at least one candidate key). Therefore, the slogan "no transitive dependencies" is only an introductory heuristic, not a substitute for the formal definition in complex schemas.

### 11.4. BCNF and higher normal forms

**BCNF** places a stricter condition than 3NF: for every non-trivial functional dependency `X → Y`, `X` must be a **superkey**. Higher normal forms also consider multivalued dependencies and other dependency types.

Beginners do not need to memorize the entire hierarchy of normal forms immediately. What matters in this lesson is **identifying facts stored redundantly due to data dependencies**, then checking whether the decomposition preserves all information and business rules.

## 12. Table decomposition is not simply splitting as much as possible

**Decomposition** replaces one relation with multiple smaller relations. A useful decomposition must consider at least two goals:

1. **Lossless join:** the ability to reconstruct the original relation with an appropriate join without generating spurious rows or losing rows, given the confirmed constraints.
2. **Dependency preservation:** important constraints should have a reasonable way to be enforced on the decomposed tables, without requiring overly complex join checks when a better alternative exists.

### Example of lossless join by keys

With:

```text
students(student_id PK, student_name)
courses(course_id PK, course_title, tuition)
enrollments(student_id FK, course_id FK, enrolled_on,
            PK(student_id, course_id))
```

joining `enrollments` with `students` on `student_id` and `courses` on `course_id` can reconstruct the enrollment data stored in the merged table, provided data is migrated properly and key rules are protected.

However, if you split into tables without proper linking identifiers—for example, storing only `student_name` and `course_title` in two separate lists and trying to join on a non-key attribute—you can produce **spurious pairs** that did not exist in the original data.

**Not every column split is good normalization.** Keys and relationships must exist to reconstruct the original facts.

### Do not lose enrollment-specific rules

If each student–course pair only enrolls once, `PRIMARY KEY(student_id, course_id)` expresses it accurately. If a student can cancel and re-enroll and **each attempt must be kept as an event**, the composite key is too restrictive. In that case, you should have:

```text
enrollments(
  enrollment_id PK,
  student_id FK,
  course_id FK,
  status,
  enrolled_at
)
```

along with a constraint for **at most one active enrollment** if required by the business. That is not "poor normalization"; it reflects that the **table's grain** changed from "one student–course pair" to "one enrollment attempt."

## 13. Data redundancy and consistency under concurrent access

Normalization reduces the number of places needed to update a fact, but **does not automatically resolve all concurrency conflicts**.

For example, two requests try to create a student with the same ID simultaneously:

```text
Transaction A: checks S03 does not exist
Transaction B: checks S03 does not exist
Transaction A: INSERT S03
Transaction B: INSERT S03
```

If `students.student_id` is a `PRIMARY KEY`, the DBMS has a mechanism to prevent two rows with the same ID even for nearly simultaneous requests. Checking with `SELECT` before writing **does not replace** the constraint.

However, if the model stores an `active_enrollment_count` counter in `courses` to speed up reporting, multiple concurrent transactions adding/cancelling enrollments must update the counter **accurately and consistently**. When two transactions modify the counter simultaneously, locking, atomic updates, retries, and error handling must be considered.

Design takeaway:

- **Normalization:** reduces copies of the same fact.
- **PK/UNIQUE/FK constraints:** protect declarable integrity conditions.
- **Transactions, isolation levels, and concurrency control:** protect multi-step operations and multi-record invariants.
- **Data reconciliation:** helps detect discrepancies if the system intentionally stores copies/aggregates.

They complement each other rather than completely replacing one another.

## 14. Storing redundant data intentionally: snapshots, caches, and denormalization

**Denormalization** is intentionally adding redundant copies or structures to meet specific requirements, typically query performance, history, or integration. Denormalization is not necessarily wrong, but you must **explicitly state why the copy exists and how it is kept accurate**.

### 14.1. Historical data at transaction time

For example, `products.current_price` is the current list price. `order_items.unit_price_at_purchase` is the **price at the time the customer bought it**.

These two columns can differ without **inconsistency**: they represent **two facts at two points in time**.

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    unit_price_at_purchase NUMERIC(12, 2) NOT NULL
        CHECK (unit_price_at_purchase >= 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

This example focuses only on the price captured at transaction time and does not yet create an `orders` table or FK to orders; for a real deployment, references and lifecycle rules must be completed.

If the current price changes after the transaction, **prices on old invoices must not be updated automatically**.

### 14.2. Aggregates or caches for speedup

A dashboard page might need total daily revenue. Instead of scanning every transaction on each page load, the system can store `daily_sales` built from the source data.

In return, you must decide:

- Which rows are the **source of truth**?
- Is the aggregate computed **by UTC day or local business day**?
- Are late-arriving data, refunds, or cancellations **recomputed**?
- If the pipeline sends an event twice, is it **deduplicated by event ID**?
- What is the **acceptable update latency**?
- Is there a process to **reconcile and rebuild** the aggregate table?

A redundant structure that speeds up reads can still be a good choice if managed with discipline. The difference from redundancy caused by poor design is **having a reason, an owner, and a mechanism to keep it accurate**.

### 14.3. Copying customer name for display is not a valid snapshot

If an orders table copies `customer_name` solely to always display the **current customer name**, that is a copy requiring synchronization whenever the customer's name changes.

If the orders table stores `customer_name_on_invoice` to preserve **the name shown on the document on the sale date**, that is a different historical fact. Name columns and document requirements clearly to distinguish the two purposes.

## 15. Warning signs of anomaly-prone tables

Inspect a new table and ask these questions:

| Sign | Check question |
| --- | --- |
| The same name/price/description repeats heavily | Is this the same attribute of another entity or an event snapshot? |
| Composite primary key, yet many attributes depend on only one component | Is there a partial dependency requiring 2NF review? |
| A non-key column determines the name/attributes of another non-key column | Is there a transitive dependency requiring 3NF review? |
| Cannot add a course/employee without an order/enrollment | Is there an insertion anomaly? |
| Changing one attribute requires editing thousands of records | Is a single fact copied many times? |
| Deleting the last relationship record loses parent entity info | Is there a deletion anomaly? |
| Reports use `DISTINCT` to hide duplicate data | Are duplicates from a valid `JOIN`, duplicate ingestion, or redundant schema storage? |
| Missing PK/FK or FK mismatched with org scope | Can orphan rows or cross-tenant links occur? |
| A `total` column stored alongside its components | Who updates the total, checks invariants, and handles concurrent transactions? |
| Multiple apps update the same descriptive data independently | Who is the source of truth, and are there data contracts and sync mechanisms? |

**Analyze properly before splitting tables:** Some duplicate data is caused by a **row-multiplying query** or a **duplicate event ingestion pipeline**, not normalization. For example, joining orders with line items multiplies the order total when running `SUM(orders.total)`; you need to fix the **query grain**, not necessarily split more tables.

## 16. Testing the design with three business operations

After splitting the tables, use three simple tests:

### Test A — Independent insertion

**Requirement:** add new course `AI301` when there are no students yet.

```sql
INSERT INTO courses (course_id, course_title, tuition)
VALUES ('AI301', 'Introduction to AI', 1800000);
```

If AI301 does not exist yet, the statement succeeds immediately without creating a dummy enrollment. **The `courses` table exists independently** of `enrollments`.

### Test B — Single-source update

**Requirement:** rename course SQL101 to "Introduction to SQL".

```sql
UPDATE courses
SET course_title = 'Introduction to SQL'
WHERE course_id = 'SQL101';
```

The title is stored in only one row of `courses`; when joining to read enrollments, corresponding enrollments receive the same current title.

### Test C — Targeted deletion

**Requirement:** delete S01's enrollment in DB201.

```sql
DELETE FROM enrollments
WHERE student_id = 'S01'
  AND course_id = 'DB201';
```

Then:

```sql
SELECT course_id, course_title
FROM courses
WHERE course_id = 'DB201';
```

Course DB201 still exists, because deleting the link does not delete the course entity. If the application needs to preserve cancellation history, an **`UPDATE status` instead of `DELETE`** may be more appropriate; this depends on the chosen lifecycle model.

### Verifying write consistency

In the normalized schema:

```sql
-- Rejected if S99 does not exist in students.
INSERT INTO enrollments (student_id, course_id, enrolled_on)
VALUES ('S99', 'SQL101', DATE '2026-01-15');
```

The foreign key protects referential integrity. Run each test on a **test database** and be able to roll back/reinitialize data to avoid duplicate insert errors on repeated runs.

## 17. How to explain the problem to teammates and business stakeholders

When proposing normalization, instead of just saying "this table is not in 3NF," express the impact:

> "Right now, every time we add a learner, we copy the course title and tuition fee. If the list price changes, we have to update every enrollment record. If a course has no learners yet, we cannot save that course. If we delete the last enrollment, the course details can disappear. I propose storing course details once in `courses`, student details once in `students`, and storing only the relationship in `enrollments`."

This explanation helps business stakeholders verify **entity independence rules**, while engineers can verify PKs, FKs, and SQL.

An important follow-up question: **Does tuition per enrollment need to remain fixed as of the time the student enrolled?** If yes, the normalized model must add **locked-in tuition** on the enrollment or corresponding billing object. Do not automatically conflate "current listed tuition" with "historical transaction tuition."

## 18. Review process for a table showing signs of redundancy

1. **Specify the grain:** what entity, event, or relationship does each row represent?
2. **List candidate keys:** which columns actually identify a row according to the business?
3. **Confirm functional dependencies:** which columns determine which other columns in all valid states?
4. **Test independent insertion:** can an entity without links be saved?
5. **Test updates:** does changing one fact require updating many rows, and could some be missed?
6. **Test deletions:** does deleting the last event/link lose data about another entity?
7. **Propose decomposition:** move attributes to the table identified by the proper key and connect via FK.
8. **Check lossless join:** can original facts be reconstructed without generating spurious rows?
9. **Check dependencies and constraints:** are PK, FK, `UNIQUE`, `NOT NULL`, `CHECK`, and cross-row rules protected?
10. **Review history and performance needs:** does data require event snapshots or controlled aggregates/caches?
11. **Test concurrent transactions:** can creation, deletion, or counting fail when multiple requests run simultaneously?
12. **Assess legacy data migration:** if repeated values are already inconsistent, which source wins and who confirms the correct value?

### When migrating data from a merged table to normalized tables

A practical migration process should note:

- **Detect inconsistencies first:** if `SQL101` has two different titles in legacy data, a `SELECT DISTINCT course_id, course_title` will produce **two title records** rather than picking the right value automatically.
- **Identify canonical records:** the business team must decide which title/price is correct or build a historical evaluation mechanism.
- **Load parent tables first:** students and courses must exist before loading enrollment FKs, unless using another DBMS-appropriate process.
- **Reconcile row counts and relationships:** total enrollments, student counts, course counts, and reference pairs must be verified.
- **Switch applications and reports:** legacy queries reading the merged table must switch to `JOIN` or views; consider performance testing.
- **Prepare a rollback plan:** do not drop the legacy table before full verification, backups, and transition policies are approved.

This hands-on lesson does not perform an automated migration from the merged table; the steps above explain **why real-world data normalization requires business confirmation**, not just writing three `CREATE TABLE` statements.

## 19. Self-check exercises

### Exercise 1 — Identifying an update anomaly

Table `order_flat(order_id, customer_id, customer_name, product_id, quantity)` has multiple rows for the same customer. A customer changes their name, but only some rows are updated. Which anomaly is this?

**Hint:** **Update anomaly**; the customer's current name is copied across multiple rows. If `customer_id → customer_name` holds per business rules, store the current name in `customers` and reference it via `customer_id`.

### Exercise 2 — Identifying an insertion anomaly

Table `teacher_classes(teacher_id, teacher_name, class_id, class_name)` can only store an instructor when a class exists. The center just hired an instructor not yet assigned to a class. Which anomaly is this?

**Hint:** **Insertion anomaly**. The instructor entity has an independent lifecycle, so a separate `teachers` table is needed, while teaching assignment is a relationship that may not exist yet.

### Exercise 3 — Identifying a deletion anomaly

Table `room_bookings(room_id, room_name, booking_id, start_time)` stores room info on each booking. Deleting a room's last booking erases the room name as well. Which anomaly is this?

**Hint:** **Deletion anomaly**. A room still exists even when it has no bookings; `rooms` and `bookings` should be separated.

### Exercise 4 — Is a repeated foreign key wrong?

Table `orders` has rows `(101, 7)` and `(102, 7)` with `customer_id = 7` in both. Should we split the table just to eliminate the repeated value `7`?

**Hint:** **No**. Repeating an FK expresses that one customer has many orders, which is a valid relationship. The problem is repeating descriptive customer attributes like **current** name/email across multiple orders without a historical reason.

### Exercise 5 — Partial dependencies

Given `enrollment_flat` with PK `(student_id, course_id)`, identify two partial dependencies.

**Hint:** `student_id → student_name` and `course_id → course_title` (and also `course_id → tuition` if tuition is the course's current listed fee).

### Exercise 6 — Why isn't 1NF enough?

Table `enrollment_flat` has a single value per cell, yet still suffers update and deletion anomalies. Is there a contradiction?

**Hint:** **No**. 1NF does not automatically remove all inappropriate dependencies. 2NF/3NF examine other functional dependencies to reduce anomalies.

### Exercise 7 — Transitive dependency

Table `employees(employee_id, name, department_id, department_name)` has `employee_id → department_id` and `department_id → department_name`. If each department has many employees, what should be done?

**Hint:** Split into `departments(department_id, department_name)` and `employees(employee_id, name, department_id)`, linking via FK. That way the department name is updated in one place.

### Exercise 8 — Preserving price history

A product currently costs 180,000 VND, but was sold at 150,000 VND last month. Should `unit_price_at_purchase` be removed from the order line because `products.current_price` already exists?

**Hint:** **Not necessarily; the purchase-time price usually needs to be kept** so invoices and history do not change with the current price. The two values have different temporal meanings.

### Exercise 9 — Checking after table split

You create `students`, `courses`, and `enrollments`. An enrollment references a non-existent ID `S99`. Which constraint should prevent this?

**Hint:** `FOREIGN KEY (student_id) REFERENCES students(student_id)`. The primary key on `enrollments` does not replace this FK.

### Exercise 10 — Does normalization prevent overbooking capacity?

Class `SQL101` has `capacity = 1`. Two students enroll simultaneously when one seat remains. Are splitting tables and adding FKs sufficient to prevent both from succeeding?

**Hint:** **Not yet**. This is an invariant involving **multiple rows and concurrent access**, requiring transactions and an appropriate seat-allocation strategy.

### Exercise 11 — Migration pitfall

Legacy data contains `('SQL101', 'Basic SQL')` and `('SQL101', 'Introduction to SQL')`. Can `SELECT DISTINCT course_id, course_title` decide the official course title?

**Hint:** **No**. `DISTINCT` still returns both pairs without knowing which title is correct. A rule or authorized person is needed to confirm the canonical record.

### Exercise 12 — Column definition changing over time

The center has different tuition fees for different cohort openings of the same curriculum. Is `course_id → tuition` guaranteed to be true?

**Hint:** **Not guaranteed**. If tuition belongs to each class offering, `offering_id → tuition` may hold; if prices change by effective date, the model also needs temporal attributes. Dependencies must be confirmed by business rules before decomposing.

---

**Key takeaway:** Harmful redundancy occurs when **the same fact must be stored and kept consistent in multiple places**. This can cause **updating one place while forgetting others**, **inability to insert an entity without a link**, or **deleting the last link and losing independent information**. Normalization relies on **keys, functional dependencies, and sound decomposition** to store each fact in its proper place of management. However, data with **distinct historical meanings**, controlled aggregates, and concurrency requirements must be designed around real business needs, not handled mechanically by a slogan like "delete every repeated column."
