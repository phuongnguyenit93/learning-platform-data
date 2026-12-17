# Relational Model: Tables, Relationships, and Constraints

A course management system needs to know **who the students are**, **which courses are open**, and **which student enrolled in which course**. Putting all information into one large table easily leads to duplicated data, difficult updates, and weak control over validity. The **relational data model** provides a way to organize information into structured relations, connect them with keys, and protect integrity with constraints.

This lesson belongs to the **Data Models** chapter in **DATABASE_FUNDAMENTALS**. It serves as the foundation for learning table and key design, normalization, writing SQL, understanding transactions, concurrent access, indexes, as well as choosing and operating database management systems (DBMS).

After this lesson, you will be able to:

- Explain **relation**, **table**, **row**, **column**, and **schema**.
- Identify primary keys, candidate keys, foreign keys, and three common relationship types: **1–1, 1–N, N–N**.
- Design constraints to protect data against invalid values, duplicate records, and nonexistent links.
- Read SQL schemas, query data from multiple tables, and point out limits of declarative constraints.

## 1. What Is the Relational Model?

The relational model, proposed by E. F. Codd, represents data using **relations**. Mathematically, a relation is a **set of tuples**, where each tuple assigns values to defined **attributes**. In SQL databases, this concept is most closely implemented using **tables, rows, and columns**.

| Relational Model Term | Common SQL Term | Meaning |
| --- | --- | --- |
| Relation | Table | A collection of data sharing the same attribute structure. |
| Attribute | Column | A stored characteristic, e.g., `email` or `course_id`. |
| Tuple | Row / Record | A specific object or event, e.g., one student. |
| Domain | Data type and constraints | Set of valid values for an attribute, e.g., positive integers. |
| Schema | Definitions of tables, columns, keys, constraints | Specifies **what structure the data must have**. |
| Data instance | Current rows in a table | Shows **what the data currently holds** at a given time. |

For instance, the `students` table has three attributes `student_id`, `full_name`, `email`:

| student_id | full_name | email |
| ---: | --- | --- |
| 1 | An | an@example.edu |
| 2 | Bình | binh@example.edu |
| 3 | Chi | chi@example.edu |

The table above shows an **illustrative data state**. Meanwhile, the rule "`student_id` is an integer and unique; `email` is required and non-duplicate" belongs to the **schema**.

Three points should be distinguished between the theoretical relational model and practical SQL systems:

1. **A mathematical relation is a set**, so there are no identical duplicate tuples. In SQL, the result of a `SELECT` statement can contain duplicate rows; to remove duplicates you can use `DISTINCT`. Tables should have keys to identify records according to the design intent.
2. **Rows in a relation have no inherent order**. Never rely on insertion order or on-disk order; when ordered output is needed, use `ORDER BY`.
3. **SQL's `NULL` is not an ordinary value in the pure relational model**. SQL uses `NULL` to represent missing or unknown values, along with three-valued logic. Nullable columns must be designed carefully.

Thus, "relation" here means more than "links between tables." **Each table itself is modeled as a relation**, while connections between objects are typically expressed via keys and data-combining operations.

## 2. How to Split Entities into Tables

In our online learning platform example, we need to manage three kinds of information:

- **Students (`students`):** each person has an ID, name, and email.
- **Courses (`courses`):** each course has a code, title, and maximum seats.
- **Enrollments (`enrollments`):** shows which student enrolled in which course, when, and with what status.

You should not stuff a list of courses into a single cell of the students table like `"SQL101,DB201"`. That makes searching, checking whether a course exists, and updating each enrollment's status difficult.

A minimal representation can be:

**Table `students`**

| student_id | full_name | email |
| ---: | --- | --- |
| 1 | An | an@example.edu |
| 2 | Bình | binh@example.edu |

**Table `courses`**

| course_id | code | title |
| ---: | --- | --- |
| 10 | SQL101 | SQL nhập môn |
| 20 | DB201 | Thiết kế cơ sở dữ liệu |

**Table `enrollments`**

| student_id | course_id | status |
| ---: | ---: | --- |
| 1 | 10 | active |
| 1 | 20 | active |
| 2 | 10 | cancelled |

These numeric IDs are for illustration only and do not imply the DBMS must generate consecutive ID sequences.

From the three tables above, we can answer: An enrolled in two courses; course `SQL101` has two enrollments, one of which was cancelled. Student names and course titles **do not need to be copied repeatedly** into every row of `enrollments`: when display is needed, queries combine the tables.

## 3. Three Common Relationship Types

**Cardinality** describes how many records on each side can relate to each other. Beyond cardinality, we also need to describe **optionality**: whether a record is allowed to have zero related records.

### 3.1. One-to-Many (1–N)

One student can have **many** enrollments, but each enrollment belongs to **exactly one** student. A course can also have many enrollments, while each enrollment references one course.

Typically, the **foreign key is placed on the many side**:

```text
students (1) ────── (0..N) enrollments
courses  (1) ────── (0..N) enrollments
```

Column `enrollments.student_id` references `students.student_id`; column `enrollments.course_id` references `courses.course_id`. Placing `NOT NULL` on these foreign keys requires every enrollment to belong to a student and a course.

### 3.2. Many-to-Many (N–N)

A student can take many courses; a course can have many students. This is an **N–N relationship between students and courses**.

In relational design, a **junction/association table** `enrollments` is commonly used:

```text
students  (1) ──── (N) enrollments (N) ──── (1) courses
              each row is a student–course pair
```

The junction table can also store attributes of the **relationship**, such as `enrolled_at` and `status`. These attributes belong neither solely to the student nor solely to the course.

### 3.3. One-to-One (1–1)

Suppose each student has **at most one** extended profile `student_profiles`, and each profile belongs to exactly one student. `student_profiles.student_id` can serve as both the **primary key** and a **foreign key** to `students`.

If the extended profile is optional, a student may not have a profile yet. Thus the exact cardinality is: **one student has 0 or 1 profile; one profile belongs to exactly 1 student**.

### 3.4. Relationship Diagram

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "enrolls"
    COURSES ||--o{ ENROLLMENTS : "receives"
    STUDENTS ||--o| STUDENT_PROFILES : "may have"

    STUDENTS {
        bigint student_id PK
        varchar email UK
        varchar full_name
    }

    COURSES {
        bigint course_id PK
        varchar code UK
        varchar title
        integer max_seats
    }

    ENROLLMENTS {
        bigint student_id PK,FK
        bigint course_id PK,FK
        timestamptz enrolled_at
        varchar status
    }

    STUDENT_PROFILES {
        bigint student_id PK,FK
        text bio
    }
```

The notation `||` denotes **exactly one** on that side; `o{` means **zero or many**, and `o|` means **zero or one**. This is the business model chosen for the example, not a mandatory rule for all training systems.

> **Note:** A **`JOIN` operation in SQL** is used to retrieve combined data from multiple tables; whereas a **relationship in the schema** is described by keys and constraints. You can `JOIN` two tables even without declaring a foreign key, but then the DBMS will not automatically enforce valid referential relationships through `JOIN` alone.

## 4. Keys That Identify Records and Link Tables

### 4.1. Superkey, Candidate Key, Primary Key

- **Superkey:** a set of attributes sufficient to distinguish all tuples in a relation; may contain redundant attributes.
- **Candidate key:** a **minimal** superkey—removing any attribute from it breaks guaranteed uniqueness.
- **Primary key (PK):** the candidate key chosen as the main identifier for the table; in SQL, PK columns must be **unique** and **non-`NULL`**.
- **Alternate key:** a candidate key not chosen as the PK; in SQL typically expressed using `UNIQUE` plus `NOT NULL` if values must always be present.
- **Surrogate key:** an identifier generated for technical purposes, such as `student_id`; distinct from a **natural key** such as a national ID or business course code.

For example, in `students`, we choose `student_id` as the PK, while `email` is declared `UNIQUE NOT NULL` so no two profiles share the same email under the comparison rules applied by the DBMS. **Not every real-world email is a permanent identifier**: a person can change email addresses, and two different addresses can route to the same inbox. Key choice must match business requirements.

### 4.2. Composite Key

The `enrollments` table in the example chooses a **composite PK** `(student_id, course_id)`. This means:

- Pairs `(1, 10)` and `(1, 20)` can coexist.
- Pair `(1, 10)` cannot appear twice.
- Neither `student_id` nor `course_id` is unique on its own.

This choice expresses the rule: **each student has at most one enrollment record per course**. If the system needs to store multiple re-enrollments in the same course after cancellation, the design may need to change—for instance using `enrollment_id` as the PK and managing history/status with separate rules. Keys are a way to express business requirements, not merely a column for `JOIN`.

### 4.3. Foreign Key

A foreign key (FK) is a set of one or more columns in a child table referencing a matching key in a parent table. In our example:

```text
enrollments.student_id      → students.student_id
enrollments.course_id       → courses.course_id
student_profiles.student_id → students.student_id
```

FKs protect **referential integrity**: you cannot create an enrollment pointing to a nonexistent student or course, within the scope of constraints enforced by the DBMS and permitted policies. An FK **does not have to be unique** in the child table; thus many enrollments can share the same `student_id`. To express 1–1, add `UNIQUE` or make the FK itself the PK.

## 5. What Types of Integrity Constraints Exist?

A constraint is a condition checked to ensure data conforms to the design. Common types:

| Rule Category | Common SQL Mechanism | Example |
| --- | --- | --- |
| **Domain integrity** | Data type, `NOT NULL`, `CHECK` | `max_seats > 0`; `status` belongs to the allowed set of values. |
| **Entity integrity** | `PRIMARY KEY` | No two courses use the same `course_id`. |
| **Business uniqueness** | `UNIQUE` | Course `code` cannot repeat; `email` cannot repeat under chosen rules. |
| **Referential integrity** | `FOREIGN KEY ... REFERENCES` | Each enrollment points to an existing student and course. |
| **Multi-record / complex rules** | Transaction design, conditional updates, possibly triggers or other mechanisms | Number of `active` enrollments does not exceed `max_seats`. |

The first three categories can inspect individual rows or keys, whereas many business rules must inspect **sets of multiple rows**. For example, `CHECK (max_seats > 0)` only ensures the seat limit is positive; it **does not automatically count** enrollments to block exceeding capacity. The system must build write logic that is safe under concurrent access.

An important point about `NULL`: `CHECK (amount >= 0)` **does not exclude `NULL`** because comparison expressions can evaluate to *unknown*. If an amount is mandatory, both `NOT NULL` and `CHECK` are needed.

## 6. Building the Schema in SQL: Practical Example

The following DDL uses **PostgreSQL syntax** to clearly illustrate the ideas. DBMSs such as MySQL, SQL Server, or SQLite have different syntax for key generation and data types, so adjustments are needed when applying them.

```sql
-- 1. Student entity
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name  VARCHAR(120) NOT NULL,
    email      VARCHAR(255) NOT NULL UNIQUE
);

-- 2. Course entity
CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code      VARCHAR(30) NOT NULL UNIQUE,
    title     VARCHAR(200) NOT NULL,
    max_seats INTEGER NOT NULL CHECK (max_seats > 0)
);

-- 3. Junction table between students and courses
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id  BIGINT NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status     VARCHAR(12) NOT NULL DEFAULT 'active',

    CONSTRAINT pk_enrollments
        PRIMARY KEY (student_id, course_id),

    CONSTRAINT fk_enrollments_student
        FOREIGN KEY (student_id)
        REFERENCES students (student_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_enrollments_course
        FOREIGN KEY (course_id)
        REFERENCES courses (course_id)
        ON DELETE RESTRICT,

    CONSTRAINT ck_enrollments_status
        CHECK (status IN ('active', 'cancelled'))
);

-- 4. Extended profile: optional 1-1 relationship
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students (student_id)
        ON DELETE CASCADE,
    bio TEXT
);
```

Explanation of the schema decisions:

1. `PRIMARY KEY` on `students` and `courses` identifies each student and course.
2. `UNIQUE` on `email` and `code` adds business uniqueness rules.
3. Composite PK `(student_id, course_id)` on `enrollments` prevents a student from having two enrollment rows for the same course.
4. Two FKs prevent "orphan" enrollment records pointing to nonexistent students or courses.
5. `CHECK` restricts status and seat count; `NOT NULL` ensures required fields have values.
6. `student_profiles.student_id` is both PK and FK, so each student has **at most one** extended profile.
7. `ON DELETE RESTRICT` on `enrollments` blocks deleting a student or course while referencing enrollments exist. `ON DELETE CASCADE` on `student_profiles` allows the secondary profile to be deleted along with the student, if deleting a student is permitted.

`GENERATED ALWAYS AS IDENTITY` generates IDs automatically in PostgreSQL; you should not assume other systems share the exact same syntax. An auto-generated identifier also **does not guarantee consecutive numbers without gaps**.

### Why Deletion Policies Must Be Chosen Deliberately

Common behaviors when deleting a referenced row:

| Policy | Meaning | Suitable Example |
| --- | --- | --- |
| `RESTRICT` or `NO ACTION` | Blocks or checks deletion that would violate references; check timing can vary by DBMS and constraint type. | Disallow deleting a course if historical enrollment data exists. |
| `CASCADE` | Deletes related dependent rows. | Delete extended profile when deleting a student, if data policy allows. |
| `SET NULL` | Sets the FK in child rows to `NULL`. | Only suitable when the link is **allowed to be absent** and the FK column accepts `NULL`. |
| `SET DEFAULT` | Sets the FK to a default value. | Only suitable if supported by the DBMS and the default value still satisfies the reference. |

Do not assume `CASCADE` is the most convenient default. For orders, loan slips, or financial transactions, cascading deletes can destroy history that must be preserved. Some systems prefer **deactivating, hiding, or archiving** instead of physical deletion.

## 7. Data Operations Showing How Constraints Work

### 7.1. Inserting Valid Data

First create students and courses:

```sql
INSERT INTO students (full_name, email)
VALUES ('An', 'an@example.edu'),
       ('Bình', 'binh@example.edu');

INSERT INTO courses (code, title, max_seats)
VALUES ('SQL101', 'SQL nhập môn', 30),
       ('DB201', 'Thiết kế cơ sở dữ liệu', 20);
```

Then retrieve record IDs via known business keys to create an enrollment:

```sql
INSERT INTO enrollments (student_id, course_id)
SELECT s.student_id, c.course_id
FROM students AS s
CROSS JOIN courses AS c
WHERE s.email = 'an@example.edu'
  AND c.code = 'SQL101';
```

Here `email` and `code` are declared `UNIQUE NOT NULL`, so the query selects at most one pair. If the student or course is not found, `INSERT ... SELECT` inserts zero rows; the application must check the inserted row count to distinguish "not found" from "succeeded."

### 7.2. Three Errors the DBMS Must Block

**Duplicate primary key:** if `(student_id = 1, course_id = 10)` already exists, inserting that same pair again is rejected. The IDs below are illustrative data, assuming they exist:

```sql
-- Assume pair (1, 10) already exists
INSERT INTO enrollments (student_id, course_id)
VALUES (1, 10);
-- PRIMARY KEY violation error when the pair already exists.
```

**Invalid foreign key:** if there is no student with ID `999999`, the following operation violates the FK:

```sql
INSERT INTO enrollments (student_id, course_id)
VALUES (999999, 10);
-- FOREIGN KEY violation error if student 999999 does not exist.
```

**Invalid domain value:**

```sql
INSERT INTO courses (code, title, max_seats)
VALUES ('BAD001', 'Khóa thử nghiệm', -5);
-- CHECK (max_seats > 0) error.
```

These snippets are meant to **explain expected behavior**, not to be run repeatedly in production. Specific error names and codes are determined by the DBMS. Applications should catch constraint errors by driver/DBMS error code to return meaningful messages, such as "You are already enrolled in this course."

## 8. Join Queries: Reading Data Across Multiple Tables

A foreign key does not automatically copy the student's name into `enrollments`. When combined results are needed, use **`JOIN`**.

### 8.1. `INNER JOIN`: Returning Only Matching Records

```sql
SELECT s.full_name,
       c.code,
       c.title,
       e.enrolled_at
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
WHERE e.status = 'active'
ORDER BY s.full_name, c.code;
```

The junction table stores **keys**, and SQL uses those keys to fetch **names** from the corresponding tables. `INNER JOIN` keeps only combinations satisfying the join condition. With enforced and non-`NULL` FKs, valid enrollments reference existing students and courses.

### 8.2. `LEFT JOIN`: Still Listing Students with No Enrollments

If we need the active course count of **all** students, including those with 0 courses:

```sql
SELECT s.student_id,
       s.full_name,
       COUNT(e.course_id) AS active_courses
FROM students AS s
LEFT JOIN enrollments AS e
    ON e.student_id = s.student_id
   AND e.status = 'active'
GROUP BY s.student_id, s.full_name
ORDER BY s.student_id;
```

The condition `e.status = 'active'` is placed **inside `ON`**, not `WHERE`, to preserve students who have no `active` enrollments. `COUNT(e.course_id)` returns 0 when there is no matching row because it does not count `NULL` produced by `LEFT JOIN`.

> **Remember:** PK/FK describe data rules; `JOIN` is a query operation that produces results. Foreign keys help the DBMS protect references, but merely declaring FKs does not make every query automatically combine tables.

## 9. `NULL`, Uniqueness, and Easily Missed Limits

### What Does `NULL` Mean?

`NULL` represents missing or unknown data under SQL's handling; it is **not synonymous** with an empty string, `0`, or `false`. For ordinary comparisons:

```sql
-- Correct: find profiles without a bio
SELECT student_id
FROM student_profiles
WHERE bio IS NULL;

-- Incorrect for the intent: = NULL expression does not return TRUE
SELECT student_id
FROM student_profiles
WHERE bio = NULL;
```

In our student–course example, FKs `student_id` and `course_id` are `NOT NULL` because every enrollment must belong to an entity on each side. However, `student_profiles.bio` can be `NULL` because bio text is optional.

### `UNIQUE` and Letter Case

`UNIQUE(email)` does not mean "every email variant reaching the same inbox is treated as duplicate." Results depend on **collation rules, data type, and the DBMS**. For case-insensitive requirements, design explicit email normalization rules and corresponding constraints; do not check only in application code.

Whether multiple `NULL` values are permitted in a `UNIQUE` constraint also **varies across DBMSs and configurations**. If a field is mandatory, use `NOT NULL` to avoid depending on how missing values are handled.

### A Foreign Key May Not Mean "Every Business-Valid Link"

Suppose a student has status `suspended`. An FK only proves the student **exists**, not that the student is **allowed to create new enrollments**. Rules such as "suspended students cannot enroll" must be modeled and enforced with appropriate logic, potentially combined with transactions to prevent data from changing during the check.

## 10. Relations and Data Normalization

Organizing data into separate relations helps reduce **update anomalies**. Consider a poorly designed table:

| student_id | student_name | course_id | course_title | status |
| ---: | --- | ---: | --- | --- |
| 1 | An | 10 | SQL nhập môn | active |
| 1 | An | 20 | Thiết kế cơ sở dữ liệu | active |
| 2 | Bình | 10 | SQL nhập môn | cancelled |

In this table, `student_name` depends on `student_id`, `course_title` depends on `course_id`, while `status` depends on the **pair** `(student_id, course_id)`. Mixing them causes three issues:

- **Update anomaly:** renaming course `SQL101` requires editing every enrollment row for that course.
- **Insertion anomaly:** creating a course with no students yet might force creating a fake enrollment row or leaving mismatched columns blank.
- **Deletion anomaly:** deleting the last enrollment of a course can accidentally erase information about the course itself.

Splitting into `students`, `courses`, and `enrollments` gives every fact a clear place to live. This is the core intuition of **normalization**: organizing attributes by dependency relationships to limit duplication and inconsistency.

At an overview level, you will encounter:

- **1NF:** represent attribute values in a consistent relational structure; avoid storing arbitrary lists inside a single cell just to "save tables."
- **2NF:** with composite keys, non-key attributes should not depend on only **part** of a candidate key.
- **3NF:** avoid non-key attributes transitively depending on a key through another attribute, per the formal definition of normal forms.

Normalization does not mean **every duplicate of data is wrong**. For instance, an order usually needs to store the shipping address at purchase time to preserve history, even if the customer later changes addresses. That is a deliberate business decision; distinguish it from accidental duplication that causes inconsistencies.

## 11. Constraints and Transactions Complement Each Other

`PRIMARY KEY`, `FOREIGN KEY`, and `CHECK` constraints help the DBMS reject many invalid operations **even when the application forgets to check**. But some requirements span multiple steps or multiple rows, for example:

> "Course `SQL101` only has 30 seats. If two students enroll concurrently when only one seat remains, at most one person is accepted."

A schema with `max_seats = 30` and `CHECK (max_seats > 0)` **does not by itself guarantee** enrollments stay at or below 30. If each request reads "currently 29 enrolled" and then inserts, both may think a seat is available.

To enforce safely, choose a transaction strategy suited to the DBMS, such as:

1. Start a transaction.
2. Synchronize decision authority for the same course (row locking, conditional update, or equivalent mechanism).
3. Check remaining seats against the latest state guaranteed by that strategy.
4. Insert or update the enrollment record.
5. `COMMIT` on success; `ROLLBACK` if the condition fails; handle contention/retries as needed.

Another design stores a **remaining-seats counter** and updates it conditionally while keeping the counter consistent with enrollments within the same transaction. The exact solution depends on requirements, isolation levels, and the DBMS.

For simple operations, the application can validate early to return friendly messages, yet **DBMS constraints remain the data protection layer** when multiple writers exist. For rules spanning multiple rows or tables, combine constraints, transactions, and business logic.

## 12. Process for Designing Tables and Relationships for a New Feature

When given a requirement "users can enroll in classes," you can follow a modeling sequence:

1. **Identify entities and events:** students, courses, enrollments. Ask whether an enrollment is a historical event or only current state.
2. **Identify attributes:** student name, email, course code, seat capacity, enrollment timestamp, and status.
3. **Choose candidate keys and PK:** `student_id`, `course_id`; pair `(student_id, course_id)` can be chosen for enrollments if each pair has at most one record.
4. **Determine cardinality and optionality:** a student may not have enrolled in any course yet; each enrollment must belong to an existing student and course.
5. **Define FKs and deletion rules:** prevent orphan records; decide between preserving history and cascading deletes.
6. **Define domain and uniqueness constraints:** `NOT NULL`, `UNIQUE`, `CHECK` for invariants that can be declared.
7. **Check data dependencies:** do not store the course name in every enrollment if that name belongs to the course itself.
8. **Identify multi-row and concurrency rules:** seat limits, re-enrollment conditions, how active learners are counted.
9. **Design expected queries:** lookup student by email, enrollments by course, learner counts; consider indexes based on actual queries and data.
10. **Test boundary data:** duplicate email, duplicate enrollment, nonexistent FK, course cancellation, missing values, two concurrent requests.

For example: composite PK `(student_id, course_id)` typically creates an index that supports filtering by `student_id` well, but may not be optimal for queries filtering solely by `course_id`; depending on the DBMS and query volume, an additional index on `enrollments(course_id)` may be needed. **Constraints** protect correctness; **indexes** primarily aid efficient access. Some constraints are implemented by the DBMS using indexes, yet the two concepts are not identical.

## 13. Self-Practice

**Exercise 1.** A store has many orders; each order belongs to one customer. What relationship is this? Where should the foreign key be placed?

**Hint:** A **1–N** relationship from `customers` to `orders`. Place `orders.customer_id` referencing `customers.customer_id`, with `NOT NULL` if every order must have a customer.

**Exercise 2.** A book can be written by multiple authors, and an author can write multiple books. Can we put `author_ids = '1,2,3'` in one column?

**Hint:** Design a junction table `book_authors(book_id, author_id)`. Declare both columns as FKs, optionally using a composite PK to prevent duplicate book–author pairs. Concatenated ID strings make reference checks and searches difficult.

**Exercise 3.** Table `enrollments` has composite PK `(student_id, course_id)` and an FK from `student_id` to `students`. Can there be two rows with `student_id = 1`?

**Hint:** **Yes**, as long as `course_id` differs. An FK does not make `student_id` unique in the child table; the composite PK only forbids **repeating the entire pair**.

**Exercise 4.** A course has `max_seats = 30` and already has 30 enrolled students. Does `CHECK (max_seats > 0)` automatically block the 31st student?

**Hint:** **No**. `CHECK` only verifies that the seat capacity value is positive. Protecting enrollment limits must account for multi-row data and concurrent writes.

**Exercise 5.** Why might `LEFT JOIN` need a status filter placed inside `ON`?

**Hint:** If the goal is to list even students with 0 `active` courses, placing `e.status = 'active'` in `WHERE` can filter them out of the result. Placing the condition in `ON` preserves rows from `students` even when no matching enrollment record exists.

---

The core of the relational model is: **tables organize facts of the same kind; keys identify records; foreign keys express and protect references; constraints define valid data states**. When these elements are properly combined with business design and transactions, the database becomes easier to understand, easier to query, and more reliable.
