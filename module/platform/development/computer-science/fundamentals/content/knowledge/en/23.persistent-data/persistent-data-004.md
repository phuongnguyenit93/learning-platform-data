# The Relational Model: Tables, Rows, Columns, Keys, and Constraints

## 1. Why Does Persistent Data Need Structure?

A learning platform can store information about **students**, **courses**, and **enrollments**. Initially we might write everything into a plain text file:

~~~text
ST001 | Nguyễn An   | CS101 | Cơ sở khoa học máy tính | 8.5
ST002 | Trần Bình   | CS101 | Cơ sở khoa học máy tính | 9.0
ST001 | Nguyễn An   | OS201 | Hệ điều hành           | 7.5
~~~

This approach is easy to eyeball, yet it raises immediate questions:

- If a student changes their name, how many lines must be edited?
- If two students share the same name, how do we tell which line belongs to whom?
- Can someone enroll in a course that **does not yet exist**?
- What happens if a score of **12.5** is entered on a 0–10 scale?
- Can we add a course that has **no enrollments yet**?
- When two write requests arrive concurrently, how is data kept consistent?
- After shutting down the program, does the information still persist and remain queryable?

The **relational model** provides a way to organize data into structured **relations**, defining **attributes**, **keys**, and **constraints**. A relational database paired with a database management system (DBMS) helps maintain that structure as programs store, update, and query data.

This lesson belongs to the **Persistent Data** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. It connects mathematical concepts of sets, predicate logic, and relations to how programs organize data, data structures, operating systems, storage, APIs, and databases in real-world problems.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Explain **relations, tuples, attributes, domains, schemas, and instances**.
2. Distinguish the mathematical relational model from SQL's use of **tables and rows**.
3. Identify **candidate keys, superkeys, primary keys, alternate keys, natural keys, and composite keys**.
4. Understand **foreign keys** and referential integrity.
5. Apply **NOT NULL, UNIQUE, PRIMARY KEY, FOREIGN KEY, CHECK, DEFAULT** in their proper roles.
6. Design **one-to-one, one-to-many, and many-to-many** relationships.
7. Recognize **NULL**, three-valued logic, and SQL pitfalls.
8. Model student–course–enrollment data using SQL statements.
9. Explain why normalization reduces **data redundancy and update anomalies**.
10. Distinguish logical constraints, physical indexes, transactions, and application-layer validation.
11. Propose a process for designing, testing, and evolving a database schema.

### 1.2. Scope of Examples

Complete SQL examples in this lesson target **PostgreSQL**, using syntax such as `BIGSERIAL`, `TIMESTAMPTZ`, and `RETURNING`. Many concepts appear in standard SQL and other DBMSs as well, though exact syntax, `NULL` rules, `CHECK` behavior, referential actions, indexes, and transactions vary by system or version.

**Never assume every PostgreSQL snippet runs verbatim on SQLite, MySQL, SQL Server, or Oracle.** In real deployments, consult the documentation of your specific DBMS.

## 2. The Relational Model: From Sets to Tables

In the classic relational model, a **relation** can be viewed as a set of **tuples** over defined **attributes**.

Example relation `Students`:

| student_id | student_code | full_name |
| --- | --- | --- |
| 1 | ST001 | Nguyễn An |
| 2 | ST002 | Trần Bình |
| 3 | ST003 | Lê Chi |

In simple terms:

- **Relation:** the collection `Students`.
- **Attributes:** `student_id`, `student_code`, `full_name`.
- **Tuple:** one complete row, such as `(1, "ST001", "Nguyễn An")`.
- **Domain:** the set of valid values for each attribute; e.g., student codes are strings matching institutional rules.
- **Schema:** definition of the relation name, attributes, domains/types, and constraints.

### 2.1. Symbolic Notation

A relation schema can be written:

\[
Students(student\_id,\ student\_code,\ full\_name).
\]

A relation at a specific point in time is a set of tuples conforming to the schema. In mathematical notation:

\[
Students\subseteq D_{id}\times D_{code}\times D_{name}.
\]

Here each `D` denotes the corresponding domain. This highlights that every tuple must carry domain-valid attributes and obey defined constraints.

### 2.2. Crucial Differences from SQL Tables

A **mathematical relation is a set**, so it contains no two identical tuples and has no inherent row ordering. **SQL tables and query results** typically follow **bag/multiset semantics**, meaning duplicate rows can appear unless constrained or filtered with `DISTINCT`.

For example:

~~~sql
SELECT course_id
FROM enrollments;
~~~

This can return multiple identical `course_id` rows because many students enroll in the same course. That is normal SQL behavior, not a modeling bug.

To get distinct `course_id` values:

~~~sql
SELECT DISTINCT course_id
FROM enrollments;
~~~

### 2.3. Row Order Is Not Guaranteed

When viewing a table in a GUI tool, data may look sorted by ascending ID. Yet an SQL query **does not guarantee row order** without `ORDER BY`.

~~~sql
SELECT student_code, full_name
FROM students
ORDER BY student_code;
~~~

Having an index or primary key on a table **does not substitute** for `ORDER BY` when an application requires ordered results.

### 2.4. Column Names vs. Column Positions

The logical model relies on the meaning of **named attributes**; applications should not blindly rely on "column 3 is email." In SQL, query results do carry a **column order** matching the `SELECT` list, which is distinct from row ordering.

Avoid relying on `SELECT *` in API contracts and long-lived schemas: adding a column later can return unexpected data or alter result shapes.

## 3. Schema vs. Instance

A **schema** describes what **can** exist and which rules it must satisfy. An **instance** is the dataset **currently existing** at a point in time.

Simple schema example:

~~~text
Student:
  student_id: integer, non-NULL, unique
  student_code: string, non-NULL, unique
  full_name: string, non-NULL
~~~

At time A:

~~~text
(1, ST001, Nguyễn An)
(2, ST002, Trần Bình)
~~~

At time B, after adding a student:

~~~text
(1, ST001, Nguyễn An)
(2, ST002, Trần Bình)
(3, ST003, Lê Chi)
~~~

**The schema stayed unchanged** here; **the instance changed** because another tuple was added.

### 3.1. Relational Schema vs. DBMS Schema Namespace

In PostgreSQL, the word `schema` also refers to a **namespace** containing tables, views, functions, etc.—for instance `public.students`. Distinguish:

- **Relational schema:** logical definition of a relation's structure.
- **PostgreSQL schema namespace:** DBMS-level grouping of object names.

Both meanings relate yet are not strictly synonymous.

### 3.2. DDL and DML

- **DDL (Data Definition Language):** defines or alters structure, e.g., `CREATE TABLE`, `ALTER TABLE`.
- **DML (Data Manipulation Language):** manipulates data, e.g., `INSERT`, `UPDATE`, `DELETE`, often discussed alongside `SELECT` queries.

An application can run millions of DML statements without touching the schema. Conversely, a DDL change may need a migration plan if existing rows must satisfy new constraints.

## 4. Tables, Rows, Columns, and Business Meaning

A relational table in a DBMS typically represents **one entity type** or **a relationship among entities**.

Examples:

- `students`: students.
- `courses`: courses.
- `enrollments`: the relationship of a student enrolling in a course.

### 4.1. Meaningful Naming

~~~text
students
  student_id
  student_code
  full_name
  email

courses
  course_id
  course_code
  title

enrollments
  student_id
  course_id
  enrolled_at
  status
  score
~~~

One **row** in `students` represents one student; one **row** in `enrollments` represents an enrollment event or state for **one student–course pair** per design rules.

Never create a catch-all `data` table full of unrelated columns merely because everything can be stuffed into text.

### 4.2. Attributes Need Explicit Semantics

A column named `date` fails to specify birth date, enrollment date, or completion date. Names like `registered_at` and `completed_at` clearly express distinct events.

Specify **units** and **rules** for values: is `score` 0–10 or 0–100, `duration` seconds or milliseconds, `amount` VND or USD?

### 4.3. Columns Should Not Mix Multiple Meanings

A `contact` column holding an email in one row, a phone number in another, and a street address in a third complicates validation and queries. Split attributes cleanly or model contact types explicitly.

If using JSON for variable data, you must still specify which integrity rules the application or DB enforces. **Adding a JSON column does not make key, correctness, or range requirements disappear.**

## 5. Domains, Data Types, and Atomicity

In the relational model, an attribute draws values from an appropriate **domain**. DBMSs use **data types** and constraints to approximate part of that domain.

| Attribute | Illustrative SQL type | Additional rules |
| --- | --- | --- |
| `student_id` | `BIGINT` | Primary key, non-negative by convention if desired |
| `student_code` | `VARCHAR(30)` | Non-NULL, unique |
| `full_name` | `VARCHAR(200)` | Non-NULL, disallow blank strings |
| `email` | `TEXT` | Non-NULL, format validation per requirements |
| `enrolled_at` | `TIMESTAMPTZ` | Enrollment timestamp |
| `score` | `NUMERIC(4,2)` | Nullable; if present, in [0, 10] |
| `status` | `TEXT` | One of the permitted status values |

### 5.1. Data Types Cannot Express Every Rule

`NUMERIC(4,2)` bounds storage precision, **not that scores lie between 0 and 10**. Add `CHECK (score BETWEEN 0 AND 10)` per contract.

`VARCHAR(30)` bounds length by type rules, yet **cannot verify** that student codes start with `ST` or genuinely belong to that person.

### 5.2. Atomicity Depends on Perspective

In normalization, **1NF** is commonly taught as each cell holding a single atomic value from its domain rather than packing a multi-value list into one cell.

For example, a `course_codes` column containing:

~~~text
"CS101,OS201,DB301"
~~~

is awkward when enforcing foreign keys against `courses` or finding everyone enrolled in a course. A separate `enrollments` table expresses many-to-many relationships cleanly.

However, "atomic" is **relative to the domain and required operations**. An address can be treated as a single string if an app only displays it, yet should be decomposed if queried by province or postal code.

### 5.3. Pick Data Types Based on Operations

- Integers for IDs/counts where appropriate.
- `NUMERIC` for grades/money needing exact decimal arithmetic.
- `TIMESTAMPTZ` for instants in PostgreSQL's timezone-aware representation.
- `DATE` for calendar dates without time-of-day.
- `BOOLEAN` for true/false conditions needing no extra states.

Avoid storing everything as `TEXT` and parsing in application code: the DB loses domain checks, numeric ordering, and query optimizations.

## 6. Keys: Identifying a Row Unambiguously

A **key** uniquely identifies tuples/rows under defined rules.

Suppose:

| student_id | student_code | full_name |
| --- | --- | --- |
| 1 | ST001 | Nguyễn An |
| 2 | ST002 | Nguyễn An |
| 3 | ST003 | Trần Bình |

`full_name` is **not** a reliable identifier because two students can share the same name. Both `student_id` and `student_code` can carry uniqueness constraints.

### 6.1. Superkey

A **superkey** is any set of attributes capable of uniquely identifying every tuple across all valid relation states.

If `student_id` is unique, these sets:

~~~text
{student_id}
{student_id, full_name}
{student_id, student_code}
~~~

are all superkeys. Sets with redundant attributes are **not minimal**.

### 6.2. Candidate Key

A **candidate key** is a **minimal superkey**: removing any attribute from the set destroys the uniqueness guarantee under the given constraints.

If both `student_id` and `student_code` are unique and non-NULL:

~~~text
{student_id}   : candidate key
{student_code} : candidate key
~~~

The set `{student_id, full_name}` is not minimal, so it is not a candidate key here.

### 6.3. Primary Key

Among the candidate keys, the design designates one as the **PRIMARY KEY**. For example:

~~~sql
CREATE TABLE students_minimal (
    student_id BIGINT PRIMARY KEY,
    student_code VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(200) NOT NULL
);
~~~

Here `student_id` is the primary key; `student_code` is another candidate key enforced via `NOT NULL UNIQUE`. In PostgreSQL, a primary key guarantees key components are **non-NULL** and **unique**.

### 6.4. Alternate Key

A candidate key **not chosen as the primary key** is often called an alternate key. Above, `student_code` is an alternate key.

Do not confuse **alternate key** with **surrogate key**: a surrogate key is an artificial key not derived directly from business meaning.

### 6.5. A Key Is Not "Any Column Named `id`"

A column named `id` does not automatically become a key without proper constraints. Conversely, a key can span **multiple columns**, and `student_code` remains a candidate key if governed by domain uniqueness rules.

Column names only hint; **schema constraints enforce**.

## 7. Natural Keys, Surrogate Keys, and Composite Keys

### 7.1. Natural Key

A **natural key** derives from an attribute with business meaning—for instance `student_code` if the school guarantees codes remain unique and stable.

Pros: meaningful when reading data and syncing with business systems. Cons: rules may change, codes might be reassigned, or they may expose sensitive data or lack stability for a primary key.

### 7.2. Surrogate Key

A **surrogate key** is a system-generated identifier, such as an auto-incrementing `student_id` or UUID.

~~~sql
student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY
~~~

This PostgreSQL syntax illustrates ID generation; the column still needs the primary key constraint. Generated IDs **carry no intrinsic business meaning**.

### 7.3. Why Still Put `UNIQUE` on Natural Codes?

If a table uses `student_id` as a surrogate PK, the design **still must** declare `UNIQUE(student_code)` when business rules forbid two students sharing a code.

A surrogate PK enforces uniqueness of the synthetic ID; it **does not prevent** duplicate business attributes without explicit constraints.

### 7.4. Composite Key

An enrollment row can be identified by the **pair** (`student_id`, `course_id`):

~~~sql
PRIMARY KEY (student_id, course_id)
~~~

Meaning: a student has **at most one enrollment per course** in this model.

Examples:

| student_id | course_id | Allowed to coexist? |
| --- | --- | --- |
| 1 | 100 | Yes |
| 1 | 101 | Yes |
| 2 | 100 | Yes |
| 1 | 100 | **No**, duplicate key pair |

Using `UNIQUE(student_id)` alone would fail when one student takes multiple courses. Using `UNIQUE(course_id)` alone would fail when a course has multiple students.

### 7.5. When Business Rules Allow Retakes

If a student can enroll in the **same course multiple times**, that two-column composite key can no longer represent multiple attempts.

Options include:

~~~text
enrollment_id (surrogate primary key)
student_id
course_id
attempt_no
UNIQUE(student_id, course_id, attempt_no)
~~~

Or a three-column composite key where appropriate. **Choose keys from business rules**, not short example snippets.

## 8. Foreign Keys and Referential Integrity

A **foreign key (FK)** declares that values in a child column or column group must **reference an existing matching key value** in a parent table, subject to the DBMS's `NULL` and referential action rules.

Example:

~~~text
students
+------------+----------+
| student_id | name     |
+------------+----------+
| 1          | Nguyễn An|
| 2          | Trần Bình|
+------------+----------+

courses
+-----------+-------+
| course_id | title |
+-----------+-------+
| 100       | CS101 |
| 101       | OS201 |
+-----------+-------+

enrollments
+------------+-----------+
| student_id | course_id |
+------------+-----------+
| 1          | 100       |
| 1          | 101       |
| 2          | 100       |
+------------+-----------+
~~~

In `enrollments`:

- `student_id` references `students.student_id`.
- `course_id` references `courses.course_id`.

Trying to insert `(student_id=999, course_id=100)` when student 999 does not exist must be rejected by the active FK constraint.

### 8.1. Foreign Keys Differ from Primary Keys

- **Primary key:** uniquely identifies one row **inside its own table**.
- **Foreign key:** references a matching row **in another table or the same table**.

An FK value can repeat across many child rows: many students take one course, and one student takes many courses. FKs are not unique by default.

### 8.2. Composite Foreign Keys

If a parent table has key `(country_code, region_code)`, a child table can reference **both**:

~~~sql
FOREIGN KEY (country_code, region_code)
REFERENCES regions(country_code, region_code)
~~~

Referenced parent columns must match a unique key accepted by the DBMS. With nullable composite FKs, the common default `MATCH SIMPLE` skips checking if any child component is `NULL`; consider `NOT NULL` or `MATCH FULL` depending on your DBMS and intended semantics.

### 8.3. Self-Referencing Foreign Keys

A hierarchy like `employees(manager_id)` can place an FK on `manager_id` pointing back to `employees(employee_id)`. The top executive may have `manager_id=NULL` if allowed.

This models a **recursive relationship**, yet the FK only guarantees the referenced manager exists; it **does not prevent management cycles** (A manages B while B manages A) if forbidden by business rules.

### 8.4. Foreign Keys Are Not `JOIN`

An FK is an **integrity constraint**. `JOIN` is a **query operation** combining rows. SQL can join two tables with no declared FK, yet if the domain requires referential integrity, declaring FKs lets the DB reject orphan records at write time.

## 9. Constraints: Data Rules That Must Never Be Violated

A **constraint** is a rule checked by the DBMS when data is inserted or modified, following the timing and contract of each constraint type.

| Constraint | Purpose | Notes |
| --- | --- | --- |
| **NOT NULL** | Disallows `NULL` in column | Does not forbid empty string `''` without an explicit rule |
| **UNIQUE** | Prevents duplicate values or tuples per DB rules | `NULL` handling follows DB-specific rules |
| **PRIMARY KEY** | Uniquely identifies rows, non-NULL | At most one PK per SQL table, though it may be composite |
| **FOREIGN KEY** | Enforces reference to a valid parent row | May define actions when parent rows are deleted/updated |
| **CHECK** | Row-level check condition over supported expressions | In SQL, `UNKNOWN` results may still be accepted |
| **DEFAULT** | Value used when column is omitted or `DEFAULT` specified | **Not** an integrity check |
| **EXCLUDE** (PostgreSQL) | Forbids row pairs violating a declared exclusion relation | Specialized feature for rules beyond `UNIQUE` |

### 9.1. `NOT NULL` Does Not Check String Meaningfulness

~~~sql
full_name VARCHAR(200) NOT NULL
~~~

This forbids `NULL` yet accepts `''` or `'   '`. If whitespace-only names are forbidden:

~~~sql
full_name VARCHAR(200) NOT NULL
    CHECK (length(btrim(full_name)) > 0)
~~~

`btrim` is PostgreSQL-specific. Decide how Unicode whitespace should be handled in real applications; this example strips the whitespace characters handled by `btrim`'s default behavior.

### 9.2. `UNIQUE` and Missing Values

~~~sql
email TEXT NOT NULL UNIQUE
~~~

When emails are required, combining `NOT NULL` and `UNIQUE` expresses two rules clearly:

- Every student must have an email.
- No two rows share the same email **under DB uniqueness comparison rules**.

With only `UNIQUE(email)` allowing `NULL`, PostgreSQL by default **permits multiple rows with `NULL`**. If different behavior is needed, use appropriate features or constraints.

### 9.3. `CHECK` Can Accept `UNKNOWN`

~~~sql
score NUMERIC(4,2)
    CHECK (score BETWEEN 0 AND 10)
~~~

When `score=NULL`, `BETWEEN` evaluates to `UNKNOWN` under SQL three-valued logic; standard `CHECK` constraints **do not reject `UNKNOWN`**. To require a score, add `NOT NULL` or an explicit rule.

### 9.4. `DEFAULT` Does Not Mean Values Are Validated

~~~sql
status TEXT NOT NULL DEFAULT 'enrolled'
~~~

The default applies when `INSERT` omits the column or uses `DEFAULT`. Passing `status='unknown'` **is not blocked** by this declaration. Add `CHECK (status IN (...))` or a lookup table/status model.

### 9.5. Naming Constraints Aids Debugging and Migrations

~~~sql
CONSTRAINT enrollments_score_range
    CHECK (score IS NULL OR score BETWEEN 0 AND 10)
~~~

When the DB raises a violation, named constraints clarify logs by pinpointing which rule failed. Explicit names also simplify future `ALTER TABLE` migrations dropping or altering constraints.

### 9.6. Not Every Business Rule Fits in `CHECK`

"A student's total enrolled credits this term may not exceed 24" spans **multiple rows and tables**. Standard row-level `CHECK` constraints cannot enforce that safely alone.

You may need **transactions, locks, triggers, summary tables, and suitable isolation levels**, or schema redesign turning the rule into an atomic check.

## 10. Complete PostgreSQL Schema for a Learning Platform

We design three tables:

- `students`: students.
- `courses`: courses.
- `enrollments`: enrollment records, **unique per student–course pair**.

**Business rules for this example:**

1. `student_code`, `course_code`, and `email` are unique.
2. Scores range from **0 to 10**, with up to two decimal digits.
3. Enrollment statuses belong to `enrolled`, `completed`, `cancelled`.
4. When `completed`, both `score` and `completed_at` must be non-NULL.
5. When not `completed`, both `score` and `completed_at` must be `NULL`.
6. Prevent deleting a student or course while referenced by `enrollments` in this basic example.

### 10.1. Creating the `students` Table

~~~sql
CREATE TABLE students (
    student_id BIGSERIAL PRIMARY KEY,

    student_code VARCHAR(30) NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    email TEXT NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT students_student_code_unique UNIQUE (student_code),
    CONSTRAINT students_email_unique UNIQUE (email),
    CONSTRAINT students_full_name_not_blank
        CHECK (length(btrim(full_name)) > 0)
);
~~~

**Explanation:**

- `BIGSERIAL` is a convenient PostgreSQL declaration backed by a sequence for defaults; it is not universally identical across all DBMSs.
- `PRIMARY KEY` keeps `student_id` unique and non-NULL.
- `UNIQUE` on `student_code` and `email` enforces their business uniqueness rules.
- `DEFAULT now()` populates registration time when omitted.
- `CHECK` rejects empty/whitespace-only names per function behavior.

**Note:** `TEXT` email uniqueness depends on DB collation/comparison rules; this example **does not assume** full handling of case folding or Unicode normalization. Production systems need explicit email canonicalization and uniqueness policies.

### 10.2. Creating the `courses` Table

~~~sql
CREATE TABLE courses (
    course_id BIGSERIAL PRIMARY KEY,

    course_code VARCHAR(30) NOT NULL,
    title VARCHAR(200) NOT NULL,
    credits SMALLINT NOT NULL,

    CONSTRAINT courses_code_unique UNIQUE (course_code),
    CONSTRAINT courses_title_not_blank
        CHECK (length(btrim(title)) > 0),
    CONSTRAINT courses_credits_range
        CHECK (credits BETWEEN 1 AND 15)
);
~~~

Here `credits` lies in **1..15** for illustration. If your product uses study hours instead of credits, adjust the domain model accordingly.

### 10.3. Creating the `enrollments` Table

~~~sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,

    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    status TEXT NOT NULL DEFAULT 'enrolled',
    score NUMERIC(4,2),
    completed_at TIMESTAMPTZ,

    CONSTRAINT enrollments_pk
        PRIMARY KEY (student_id, course_id),

    CONSTRAINT enrollments_student_fk
        FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE RESTRICT,

    CONSTRAINT enrollments_course_fk
        FOREIGN KEY (course_id)
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,

    CONSTRAINT enrollments_status_allowed
        CHECK (status IN ('enrolled', 'completed', 'cancelled')),

    CONSTRAINT enrollments_score_range
        CHECK (score IS NULL OR score BETWEEN 0 AND 10),

    CONSTRAINT enrollments_completion_consistency
        CHECK (
            (
                status = 'completed'
                AND score IS NOT NULL
                AND completed_at IS NOT NULL
            )
            OR
            (
                status <> 'completed'
                AND score IS NULL
                AND completed_at IS NULL
            )
        )
);
~~~

**Key points:**

- `PRIMARY KEY(student_id, course_id)` prevents duplicate enrollments for the same pair in this design.
- Both FKs prevent references to nonexistent students or courses.
- `status` carries `NOT NULL` and `CHECK` preventing invalid statuses.
- When `completed`, both related columns must hold valid values.
- When `enrolled` or `cancelled`, `score` and `completed_at` are both `NULL`.
- `ON DELETE RESTRICT` forbids deleting parent rows while referenced in this example.
- `NUMERIC(4,2)` plus `CHECK` stores/checks scores under DB rules. If exact input rounding matters, align rounding rules in the application layer too.

### 10.4. How the Tables Connect

~~~text
students                              courses
+---------------------+              +---------------------+
| student_id (PK)     |              | course_id (PK)      |
| student_code (UQ)   |              | course_code (UQ)    |
| full_name           |              | title               |
| email (UQ)          |              | credits             |
+----------+----------+              +----------+----------+
           |                                    |
           | 1                                1 |
           |                                    |
           v N                                N v
       +------------------------------------------+
       |                enrollments               |
       | PK (student_id, course_id)               |
       | FK student_id -> students.student_id     |
       | FK course_id  -> courses.course_id       |
       | status, score, timestamps                |
       +------------------------------------------+
~~~

This models a **many-to-many relationship between students and courses**, implemented via a **junction table** with two one-to-many links.

### 10.5. What Has the Schema Not Guaranteed Yet?

Even with these constraints, the schema above does not verify:

- Whether an API caller is authorized to enter scores for a given student.
- Whether `completed_at` makes sense relative to `enrolled_at`.
- Whether emails have valid formatting or verified ownership.
- Whether two courses duplicate the same curriculum under different `course_code`s.
- Whether concurrent changes satisfy complex cross-row rules.
- Whether retakes or score-edit history need tracking.

**Constraints enforce declared rules; they never replace business requirements analysis.**

## 11. Inserting Data: `INSERT` Must Respect Every Constraint

### 11.1. Creating Two Students

~~~sql
INSERT INTO students (student_code, full_name, email)
VALUES
    ('ST001', 'Nguyễn An', 'an@example.edu'),
    ('ST002', 'Trần Bình', 'binh@example.edu')
RETURNING student_id, student_code;
~~~

`student_id` and `registered_at` receive default values per PostgreSQL declarations.

**Never assume the two IDs are definitely 1 and 2** if the DB saw earlier activity or rolled-back sequences. Sequences can leave gaps and do not measure contiguous row counts.

### 11.2. Creating Two Courses

~~~sql
INSERT INTO courses (course_code, title, credits)
VALUES
    ('CS101', 'Cơ sở khoa học máy tính', 4),
    ('OS201', 'Hệ điều hành', 3)
RETURNING course_id, course_code;
~~~

### 11.3. Enrolling by Business Codes

To avoid guessing `student_id` and `course_id`, look them up by unique business codes:

~~~sql
INSERT INTO enrollments (student_id, course_id)
SELECT s.student_id, c.course_id
FROM students AS s
CROSS JOIN courses AS c
WHERE s.student_code = 'ST001'
  AND c.course_code = 'CS101';
~~~

When both parent records exist, `SELECT` produces one pair and `INSERT` creates an enrollment with `status='enrolled'` and `score=NULL` per defaults/rules.

**Check needed:** if either code is missing, `INSERT ... SELECT` inserts **0 rows with no FK error**. Application code should check rows affected or validate existence explicitly.

### 11.4. Testing Duplicate Insertion

Running the same query again violates:

~~~text
enrollments_pk
PRIMARY KEY (student_id, course_id)
~~~

This error **enforces the "one enrollment per pair" rule**, not a DBMS malfunction.

### 11.5. Testing a Nonexistent FK

~~~sql
-- Assuming no student_id = -100 exists
INSERT INTO enrollments (student_id, course_id)
VALUES (-100, -200);
~~~

On the current schema, this fails because at least one FK is invalid. Never use dummy values like `-100` as real keys. Unless DB contents are verified, treat this as an **expected behavior test**, not an observed output.

### 11.6. Testing Out-of-Range Scores

~~~sql
-- Even if those IDs exist,
-- this remains invalid because score > 10:
INSERT INTO enrollments
    (student_id, course_id, status, score, completed_at)
VALUES
    (1, 1, 'completed', 12.50, now());
~~~

Regardless of whether PK/FK also trigger in a given DB, `12.50` **violates** `enrollments_score_range`. To isolate score-constraint testing, use existing parent IDs for an unused pair. When one statement violates multiple constraints, the DBMS **does not guarantee** which error fires first.

## 12. Updating and Deleting: `UPDATE`/`DELETE` Must Also Preserve Integrity

### 12.1. Marking a Course Completed

~~~sql
UPDATE enrollments AS e
SET
    status = 'completed',
    score = 8.50,
    completed_at = now()
FROM students AS s, courses AS c
WHERE e.student_id = s.student_id
  AND e.course_id = c.course_id
  AND s.student_code = 'ST001'
  AND c.course_code = 'CS101';
~~~

This updates **all related attributes of the row together** in a single `UPDATE`. Setting only `status='completed'` without filling score/timestamp gets rejected by `enrollments_completion_consistency`.

### 12.2. Testing an Invalid Status Transition

~~~sql
UPDATE enrollments
SET status = 'passed'
WHERE student_id = 1 AND course_id = 1;
~~~

If a matching row exists, `'passed'` fails the allowed-status check. If no row matches, 0 rows are affected; **no constraint fires when an UPDATE touches zero rows**.

### 12.3. Deleting a Referenced Student

~~~sql
DELETE FROM students
WHERE student_code = 'ST001';
~~~

While `enrollments` still references the student, `ON DELETE RESTRICT` preserves referential integrity and blocks deletion. If deletion is desired in a design, decide explicitly how dependent enrollments should be handled first.

### 12.4. Deletes and Updates Need Proper Predicates

~~~sql
DELETE FROM enrollments
WHERE student_id = 1
  AND course_id = 1;
~~~

Never run `DELETE FROM enrollments;` in application code unless wiping the **entire** table intentionally. In operations, destructive changes need verified predicates, backups, transactions, and strict permissions.

## 13. Querying Relations with `SELECT` and `JOIN`

### 13.1. Selecting Needed Attributes

~~~sql
SELECT student_code, full_name
FROM students
ORDER BY student_code;
~~~

This is an intuitive **projection** requesting two columns. Remember SQL `SELECT` keeps duplicates by default, whereas relational algebra projection uses set semantics.

### 13.2. Filtering Students with a Predicate

~~~sql
SELECT student_code, full_name
FROM students
WHERE student_code = 'ST001';
~~~

`WHERE` expresses the **selection predicate**. Execution may scan an index or scan the table; the logical query does not dictate the physical algorithm.

### 13.3. Joining Three Tables

~~~sql
SELECT
    s.student_code,
    s.full_name,
    c.course_code,
    c.title,
    e.status,
    e.score
FROM enrollments AS e
JOIN students AS s
  ON s.student_id = e.student_id
JOIN courses AS c
  ON c.course_id = e.course_id
ORDER BY s.student_code, c.course_code;
~~~

`JOIN` connects normalized data across three tables via keys. Because FKs hold, every valid `enrollments` row has matching parents; there is no need to duplicate student names and course titles in every enrollment row.

### 13.4. Counting Enrollments per Course, Including Empty Courses

~~~sql
SELECT
    c.course_code,
    c.title,
    COUNT(e.student_id) AS enrollment_count
FROM courses AS c
LEFT JOIN enrollments AS e
  ON e.course_id = c.course_id
GROUP BY c.course_id, c.course_code, c.title
ORDER BY c.course_code;
~~~

`LEFT JOIN` preserves `courses` with zero enrollments; `COUNT(e.student_id)` counts non-NULL child keys, returning **0** for empty courses. Using `COUNT(*)` with `LEFT JOIN` counts the NULL-padded unmatched row as 1.

### 13.5. Average Score of Completed Courses

~~~sql
SELECT
    c.course_code,
    COUNT(e.student_id) AS completed_count,
    AVG(e.score) AS average_score
FROM courses AS c
LEFT JOIN enrollments AS e
  ON e.course_id = c.course_id
 AND e.status = 'completed'
GROUP BY c.course_id, c.course_code
ORDER BY c.course_code;
~~~

Placing `e.status='completed'` inside **`ON`** keeps courses with zero completions in the result. `AVG` ignores `NULL`; with no eligible scores, the average is typically `NULL` rather than 0.

### 13.6. `JOIN` Does Not Replace Constraints

A valid `JOIN` query runs even if the schema omits FKs, yet orphan rows silently vanish from an **INNER JOIN**, dropping events from reports with zero warnings. Declaring FKs catches bad links at write time.

## 14. One-to-One, One-to-Many, and Many-to-Many Relationships

**Cardinality** describes valid related row counts across entity types.

### 14.1. One-to-Many (1:N)

For example, one `department` has many `employees`, each employee in one department:

~~~text
departments (1) ------ (N) employees
                                |
                         department_id (FK)
~~~

Place FK `department_id` in `employees`, usually `NOT NULL` if every employee must belong to a department.

### 14.2. One-to-One (1:1)

For example, each student has at most one extended profile row:

~~~sql
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id)
        ON DELETE CASCADE,

    bio TEXT,
    avatar_url TEXT
);
~~~

Here `student_id` is both PK of `student_profiles` and FK to `students`. Each student has **at most one profile**, and every profile belongs to an existing student.

This schema **does not force every student to have a profile**—it models **0 or 1 profile per student**. Enforcing "exactly one profile per student" takes extra processes or constraints.

### 14.3. Many-to-Many (N:M)

A student takes many courses and a course has many students. Use a **junction table**:

~~~text
students (1) -- (N) enrollments (N) -- (1) courses
~~~

The junction table can hold attributes belonging to the **relationship itself**, such as `enrolled_at`, `status`, and `score`.

### 14.4. A Single FK Cannot Express Many-to-Many

Adding `course_id` directly to `students` stores only **one** course per student. Adding `course_1, course_2, course_3` caps course counts arbitrarily and complicates constraints and queries. A junction table fits cleanly.

### 14.5. Cardinality vs. Optionality

- `0..1`: optional, at most one.
- `1..1`: mandatory, exactly one.
- `0..N`: zero or many.
- `1..N`: mandatory, at least one.

A `NOT NULL` FK ensures each child **references a parent**, not that every parent has at least one child. Read relationship direction carefully when translating business rules into constraints.

## 15. `NULL` and Three-Valued Logic in SQL

**NULL** denotes missing/unknown/not-applicable information depending on context, never zero or an empty string. SQL comparisons involving `NULL` follow **three-valued logic**:

- `TRUE`.
- `FALSE`.
- `UNKNOWN`.

### 15.1. Never Compare `NULL` Using `=`

~~~sql
-- Incorrect when trying to find rows with NULL score:
SELECT *
FROM enrollments
WHERE score = NULL;
~~~

`score = NULL` evaluates to `UNKNOWN` per SQL rules, and `WHERE` retains only `TRUE` rows.

Correct form:

~~~sql
SELECT *
FROM enrollments
WHERE score IS NULL;
~~~

### 15.2. How `TRUE`, `FALSE`, and `UNKNOWN` Behave

Conceptual examples:

| Expression | Value |
| --- | --- |
| `5 = 5` | TRUE |
| `5 = 7` | FALSE |
| `5 = NULL` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL IS NULL` | TRUE |
| `NOT UNKNOWN` | UNKNOWN |
| `TRUE OR UNKNOWN` | TRUE |
| `FALSE AND UNKNOWN` | FALSE |

### 15.3. `CHECK` and `WHERE` Treat `UNKNOWN` Differently

- `WHERE` filters rows, keeping only those evaluating to `TRUE`.
- `CHECK` in SQL semantics accepts conditions evaluating to **TRUE or UNKNOWN**, rejecting only **FALSE**.

Hence `CHECK(score BETWEEN 0 AND 10)` alone allows `NULL`. Add `NOT NULL` or an explicit non-null rule when required.

### 15.4. `NOT IN` with `NULL` Is a Classic Trap

~~~sql
SELECT student_id
FROM students
WHERE student_id NOT IN (
    SELECT some_nullable_student_id
    FROM other_table
);
~~~

If the subquery returns any `NULL`, `NOT IN` evaluates to `UNKNOWN` for rows you expected to match, returning zero rows unexpectedly.

To test "no matching related row exists," `NOT EXISTS` with a correlated predicate is usually easier to reason about:

~~~sql
SELECT s.student_id
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
);
~~~

This finds students **with no enrollments** safely regardless of nullable columns elsewhere.

## 16. Behavior on Parent Delete or Key Change: `RESTRICT`, `CASCADE`, `SET NULL`

When a parent row is deleted or its referenced key changes, the DB needs rules for child rows.

### 16.1. `RESTRICT` or `NO ACTION`

~~~sql
FOREIGN KEY (course_id)
REFERENCES courses(course_id)
ON DELETE RESTRICT
~~~

If any student is enrolled, deleting the course is blocked.

**`RESTRICT` and `NO ACTION` differ in check timing in some DBMSs and deferred-constraint modes**; never claim they are universally identical.

### 16.2. `CASCADE`

~~~sql
FOREIGN KEY (student_id)
REFERENCES students(student_id)
ON DELETE CASCADE
~~~

Deleting a parent row **deletes dependent child rows**. This fits subordinate data meant to vanish with the parent (like a temporary profile) yet is hazardous for **payment history, grades, or audit logs** that must be retained.

### 16.3. `SET NULL`

~~~sql
manager_id BIGINT NULL
    REFERENCES employees(employee_id)
    ON DELETE SET NULL
~~~

If a manager is deleted, subordinates' `manager_id` becomes `NULL` when permitted. This conflicts if the child column is `NOT NULL`; design consistently.

### 16.4. `ON UPDATE`

FKs can also specify actions when **parent key values change**, e.g., `ON UPDATE CASCADE`. With stable surrogate keys, primary keys rarely change; if using mutable natural keys, think carefully about cascading updates across child tables.

### 16.5. Referential Actions Are Lifecycle Decisions

| Data type | Common policy to evaluate | Checks needed |
| --- | --- | --- |
| Long-lived business records | `RESTRICT`/`NO ACTION`, keep history | Retention, auditing, GDPR/regulatory compliance |
| Purely dependent sub-records | `CASCADE` can fit | Confirm cascading deletion is genuinely desired |
| Optional relationships | `SET NULL` can fit | Meaning of an unlinked state |
| Mutable keys | Explicit `ON UPDATE` | Impact across all FKs and external systems |

No referential action is universally best. Define the **business outcome** before writing DDL.

## 17. Functional Dependencies: Foundation for Reasoning About Keys and Normalization

In relational design, a **functional dependency (FD)** `X → Y` states: in every valid database state, **two rows sharing the same value for X must share the same value for Y**.

Notation:

\[
X\rightarrow Y.
\]

In `students`, if student codes are always unique:

\[
student\_code\rightarrow full\_name,\ email.
\]

This means a given student code determines one name/email at a given time under business rules—**not that names/emails are immutable constants forever**.

### 17.1. FDs Are Semantic Rules, Not Just Current Data

Even if two sample rows happen to differ, deciding `student_code` is a key rests on **business rules**, not merely the absence of duplicates today.

Conversely, even if all students in sample data have distinct names, that **does not prove** `full_name` uniquely identifies a person across all valid states.

### 17.2. Candidate Keys Through the Lens of FDs

An attribute set `K` is a superkey if `K` functionally determines every other attribute in the schema under valid FDs/constraints. It is a candidate key if **no proper subset** of `K` is also a superkey.

For example, `(student_id, course_id)` determines `status, enrolled_at, score` when business rules allow one enrollment per pair.

### 17.3. Partial Dependencies

Consider table:

~~~text
enrollments_bad(
    student_id,
    course_id,
    student_name,
    course_title,
    score
)
~~~

Business FDs:

\[
student\_id\rightarrow student\_name,
\]

\[
course\_id\rightarrow course\_title,
\]

\[
(student\_id,course\_id)\rightarrow score.
\]

Because the table's key is `(student_id, course_id)`, `student_name` depends on only **part** of the key, and `course_title` on the other part. This signals redundant storage and motivates splitting tables.

### 17.4. Transitive Dependencies

In an employee table:

~~~text
employee_id -> department_id
department_id -> department_name
~~~

`employee_id` determines `department_name` **through** `department_id`. Storing `department_name` on every employee row forces bulk updates whenever a department renames.

Normalization separates these dependencies into distinct tables, though intentional denormalization remains valid when backed by consistency mechanisms.

## 18. Three Anomaly Types: Update, Insert, and Delete

Inspect an "all-in-one" table:

| student_id | student_name | course_id | course_title | score |
| --- | --- | --- | --- | --- |
| 1 | Nguyễn An | 10 | CS căn bản | 8.5 |
| 2 | Trần Bình | 10 | CS căn bản | 9.0 |
| 1 | Nguyễn An | 20 | Hệ điều hành | 7.5 |

### 18.1. Update Anomaly

If `course_title` for course 10 changes to "CS Fundamentals," **every enrollment row for course 10** must be updated. Missing even one row leaves `course_id=10` with two conflicting titles.

### 18.2. Insert Anomaly

To add a brand-new course **with no students yet**, there is no enrollment row to place it in. You might be tempted to insert fake/NULL student IDs, complicating schemas and breaking keys.

### 18.3. Delete Anomaly

Deleting the **last enrollment** of course 20—if course data lives nowhere else—destroys the title "Operating Systems" even though the course still exists.

### 18.4. How Separating Tables Solves This

~~~text
students(student_id, student_name, ...)
courses(course_id, course_title, ...)
enrollments(student_id, course_id, score, ...)
~~~

Student names live in one place, course details in one place, and enrollments in the junction table. Renaming a student or course never requires touching every enrollment.

This is a primary motivation for **normalization**: reducing redundancy and anomalies so each fact lives in one authoritative location per design rules.

## 19. 1NF, 2NF, 3NF, and BCNF: Understand Goals Before Memorizing Definitions

**Normal forms** are logical conditions on relation structure, FDs, and keys. At an introductory level, focus on intuition and distinguishing criteria.

### 19.1. First Normal Form (1NF)

As commonly taught at fundamentals level, every row holds the same attributes per schema, with each value drawn from a single-valued domain rather than repeating groups like `course1/course2/course3` or comma-separated lists packed into one cell when relational operations apply per element.

Awkward design:

~~~text
students(student_id, course_code_1, course_code_2, course_code_3)
~~~

If a student takes more than three courses, adding FKs per slot and querying across all enrollments becomes painful.

### 19.2. Second Normal Form (2NF)

Commonly stated: a 1NF relation is in 2NF when every non-prime attribute (outside every candidate key) is **fully functionally dependent on the whole of every candidate key**, not a proper subset of one.

For example, `enrollments_bad` has composite key `(student_id, course_id)` while holding `student_name` dependent only on `student_id` ⇒ a **partial dependency**.

Splitting out `students` and `courses` puts those attributes in their rightful tables.

### 19.3. Third Normal Form (3NF)

FD-based definition: for every non-trivial functional dependency `X→A`, at least one holds:

- `X` is a **superkey**; or
- `A` is a **prime attribute**, i.e., belongs to at least one candidate key.

Intuitively, avoid non-key attributes transitively depending on a key through another non-key attribute.

Example:

~~~text
employees(employee_id, department_id, department_name)
~~~

Since `department_id → department_name` and each employee belongs to one department, split into:

~~~text
departments(department_id, department_name)
employees(employee_id, department_id)
~~~

### 19.4. BCNF

**Boyce–Codd Normal Form (BCNF)** requires that for every non-trivial FD `X→Y`, `X` must be a superkey.

BCNF is **stricter than 3NF**. Relations can satisfy 3NF while violating BCNF, especially with overlapping candidate keys. Never conflate the two definitions.

### 19.5. Normalization Has Trade-Offs

Normalization strengthens **integrity, updatability, and non-redundancy**, though queries may need more `JOIN`s. Analytical pipelines may intentionally denormalize certain columns for read speed, accepting the burden of maintaining consistency.

The right goal is neither "as many tables as possible" nor "one giant table is always faster"—it is matching **semantics, data dependencies, constraints, and workload**.

## 20. Deriving Tables from Business Requirements

Basic design workflow:

1. List the **entities**: students, courses, instructors, programs...
2. Identify **attributes** and valid value domains for each entity.
3. Choose **stable identifiers** and candidate keys.
4. Determine **relationships** and allowed cardinalities.
5. Add **foreign keys** and delete/update actions.
6. Place **relationship attributes** (scores/timestamps) on the relationship table rather than individual entities.
7. Check for **insert/update/delete anomalies** and normalize where appropriate.
8. Separate DB-enforceable constraints from invariants needing transactions/workflows.
9. Test the design against sample data and edge cases.
10. Only then tune indexes, partitioning, and physical storage.

### 20.1. Ask "What Can a Student Do?"

Questions that reshape schemas:

- Can a student change their `student_code`?
- Can one student have multiple emails?
- Can a course run multiple sections/offerings across different terms?
- How many times can a student enroll in one course?
- Does a final score overwrite prior scores, or must grade history be kept?
- Can a cancelled enrollment be reinstated?
- When deleting an account, must grades/audit trails remain?

For instance, if courses run multiple **term offerings**, the structure may become:

~~~text
courses(course_id, ...)
course_offerings(offering_id, course_id, semester, ...)
enrollments(student_id, offering_id, ...)
~~~

Enrollment now binds to a **course offering**, not just the catalog course. That is a semantic shift, not simply adding a column.

### 20.2. State Tables vs. Event/History Tables

Two modeling styles:

- **State table:** one row per student–course pair showing latest state.
- **Event/history table:** one row per event, e.g., `enrolled`, `submitted`, `graded`, `cancelled`.

State tables make querying current state easy. History tables excel for auditing and timelines, yet require deriving current state and handling ordering/duplicates. Both can coexist if kept consistent.

### 20.3. Avoid Timestamps as Primary Keys Without Strong Cause

Two events can fall within the same clock resolution; distributed systems suffer clock skew, retries, and NTP adjustments. A lone timestamp is rarely a reliable global identifier. Use well-defined IDs/keys and business constraints.

## 21. Declarative vs. Cross-Row Constraints

Some invariants live inside a single row:

- `score` in 0..10.
- `credits` in 1..15.
- `status` in an allowed set.

These map naturally to row-level `CHECK` constraints in PostgreSQL.

Other invariants span **multiple rows**:

- A student has at most 5 active course enrollments.
- Total active credits never exceed 24.
- Two sessions for the same student must not overlap in schedule.
- Total enrolled students never exceeds class capacity.

### 21.1. Check-Then-Insert Is Not Concurrency-Safe by Itself

Pseudo-code:

~~~text
if count_enrollments(student) < 5:
    insert_enrollment(student, course)
~~~

If two requests run concurrently:

~~~text
Request A: COUNT = 4
Request B: COUNT = 4
Request A: INSERT => 5
Request B: INSERT => 6
~~~

Both saw "under 5" before writing. Depending on isolation level and schema, this causes a **race condition / write skew**.

### 21.2. Preserving Cross-Row Invariants Properly

Designs may **lock a parent student row or quota row** consistently before checking and inserting, or apply suitable isolation levels and atomic conditional updates.

Conceptual PostgreSQL sketch:

~~~sql
BEGIN;

SELECT student_id
FROM students
WHERE student_id = 42
FOR UPDATE;

-- After locking the student row, check enrollment count,
-- then INSERT if valid; every write path enforcing this rule
-- must obey the same locking protocol.

COMMIT;
~~~

This is **not a complete procedure**: count checks, inserts, error/deadlock retries, and consistent locking across every write path are still required. Any path bypassing the lock can break the invariant.

### 21.3. Prefer Declarative Invariants Whenever Possible

`UNIQUE(student_id, course_id)` prevents duplicates at the DB level even when two requests race on the same pair. That is far stronger than:

~~~text
SELECT ... to check if absent
if absent then INSERT
~~~

under competing transactions. Pre-checks still help UX, yet **never replace `UNIQUE`** as the authoritative guard.

### 21.4. Triggers Carry Pros and Risks

Triggers can update derived data or check conditions hard to express in `CHECK`. Yet triggers can:

- Create hidden side effects invisible in calling SQL.
- Add per-row overhead on bulk writes.
- Require guarding against recursion/cycles.
- Still demand proper concurrency/isolation design.

Never reach for triggers just to avoid analyzing data models and transactions.

## 22. Transactions and ACID: Wrapping Related Changes Together

A **transaction** groups operations so the DB manages them as one consistent unit under a contract.

Example enrollment step:

~~~sql
BEGIN;

INSERT INTO enrollments (student_id, course_id)
VALUES (1, 100);

-- Additional validated business updates may follow
-- according to the schema and domain rules.

COMMIT;
~~~

If any step fails and the transaction rolls back, transaction changes are undone atomically per DB mechanics.

### 22.1. ACID Conceptually

- **Atomicity:** transaction changes commit or roll back as one indivisible unit.
- **Consistency:** transactions transition the DB from one valid state to another **if constraints and business logic are designed properly**. The DB cannot infer undeclared rules.
- **Isolation:** concurrent transactions observe and interact under DBMS isolation rules.
- **Durability:** committed data survives failures within the system's guaranteed scope.

Exact behaviors and failure models depend on DBMS and configuration; never assume every transaction is automatically serializable or every replica updates instantaneously.

### 22.2. Atomicity Differs from Idempotency

Atomicity: one transaction commits or rolls back its unit of work.

Idempotency: re-executing **the same business request** does not duplicate side effects under the contract.

A transaction can commit **twice** if a client retries and no deduplication exists, even though each individual transaction was atomic.

### 22.3. Foreign Keys Inside Transactions

Depending on DBMS and constraint modes, FKs are checked immediately per statement or deferred. In PostgreSQL, certain FKs can be declared `DEFERRABLE` to check at an appropriate point within a transaction.

Never assume "I'll insert the parent later in the transaction" unless constraints are explicitly configured to permit that order.

### 22.4. Commit Does Not Mean All Downstream Systems See the Change

When pairing a primary DB with app caches, read replicas, event streams, or search indexes, committing on the primary DB does not prove downstream copies have updated. Define explicit **consistency models** and event/sync mechanisms as architecture grows.

## 23. Indexes Are Access Structures, Not Logical Keys

An **index** helps a DBMS locate rows efficiently for specific query shapes; it is distinct from a **logical key constraint**.

| Concept | Primary guarantee | Cost / impact |
| --- | --- | --- |
| `PRIMARY KEY` | Unique, non-NULL | PostgreSQL typically creates a unique index to enforce it |
| `UNIQUE` | Unique per SQL/DB rules | PostgreSQL typically creates a unique index |
| `FOREIGN KEY` | Child value matches valid parent | Does not auto-create a child index in PostgreSQL |
| Plain index | Speeds specific lookups/filters/sorts/joins | Adds storage and write/update overhead |
| `CHECK` | Row values satisfy expression | Does not create an index to accelerate `SELECT` |

### 23.1. Having a PK Does Not Make Queries on Every Column Fast

A PK on `student_id` accelerates ID lookups, yet searching by `full_name` may need another index if tables grow large and queries justify it.

### 23.2. Foreign Keys Do Not Auto-Create Child Indexes in PostgreSQL

In our sample schema, `enrollments` has composite PK `(student_id, course_id)`. That PK index helps conditions filtering first on `student_id`. Filtering solely by `course_id`, however, may benefit from a **dedicated index**:

~~~sql
CREATE INDEX enrollments_course_id_idx
ON enrollments (course_id);
~~~

This index speeds up `course_id` queries and FK checks when modifying/deleting parent `courses`, while adding storage and write cost. **Not every index is worth creating**.

### 23.3. Unique Indexes and Business Uniqueness

In PostgreSQL, **expression-based unique indexes** such as `lower(email)` can enforce case-insensitive email uniqueness within an app scope. Yet email canonicalization and Unicode/collation rules are subtle; clarify business rules and DB capabilities first.

### 23.4. Inspecting Query Execution Plans

~~~sql
EXPLAIN
SELECT *
FROM enrollments
WHERE course_id = 100;
~~~

`EXPLAIN` shows PostgreSQL's estimated plan. `EXPLAIN ANALYZE` actually **executes the statement**, so watch out for side effects on modifying queries, permissions, and test vs. production data. On tiny tables, sequential scans may beat indexes legitimately.

### 23.5. Physical Tuning Follows Logical Modeling

A sensible sequence:

1. Get entities, keys, and constraints right first.
2. Write correct queries.
3. Measure workloads and statistics.
4. Add or tune indexes backed by evidence.
5. Check write overhead, disk footprint, and migration impact.

A fast index never fixes a **broken relational design or missing integrity constraints**.

## 24. DB Constraints and Application Checks Complement Each Other

Application code may validate:

~~~python
if not student_code:
    raise ValueError("student_code cannot be empty")
~~~

This gives crisp user-facing errors. Yet **API-only checks fall short** whenever batch scripts, sibling services, job queues, admin consoles, or concurrent requests also write to the DB.

### 24.1. The DB Is the Last Line of Defense for Declarable Invariants

- `NOT NULL` blocks missing mandatory values.
- `UNIQUE` prevents duplicate business keys.
- `FOREIGN KEY` prevents orphan references.
- `CHECK` rejects out-of-domain row values.
- Transactions keep multi-step operations consistent under chosen isolation.

### 24.2. Application Logic Still Carries Vital Responsibilities

- Authorization: who is permitted to change a given student's score?
- Input normalization and friendly error formatting.
- Cross-table or external-system business rules.
- Rate limiting, abuse defense, logging, and observability.
- Cross-service workflows with eventual consistency.

### 24.3. Never Treat Client-Side Validation as Security

JavaScript forms may warn about scores outside 0..10, yet HTTP clients can submit arbitrary requests directly. Server and DB must both enforce contracts.

### 24.4. Avoid Leaking Data Through Error Messages

When a unique constraint fires, return an appropriate error without leaking internal schema details or other users' private records. Saying "email already registered" can leak account existence in certain auth flows; align error messages with your security model.

## 25. Schema Migrations When Data Already Exists

Over time, products add `birth_date` or split out `course_offerings`. You cannot just edit `CREATE TABLE` in docs and expect live production rows to transform magically.

### 25.1. Migrations Are Controlled Changes

A structured plan includes:

1. Audit current schema, live data, and new requirements.
2. Identify existing rows that would violate new constraints.
3. Add new columns/tables/constraints in safe stages.
4. **Backfill** historical rows where needed.
5. Roll out compatible application versions incrementally.
6. Tighten stricter constraints once data is clean.
7. Define monitoring and clear rollback or forward-fix plans.

### 25.2. Adding a Mandatory Column to a Populated Table

Suppose you need a required `country_code` column while old rows lack values:

~~~sql
ALTER TABLE students
ADD COLUMN country_code CHAR(2);
~~~

Initially allow `NULL` for compatible rollouts. After backfilling valid codes and updating writers, tighten the constraint:

~~~sql
ALTER TABLE students
ALTER COLUMN country_code SET NOT NULL;
~~~

This illustrates the **concept**, not a production rollout script. On large tables, lock times, constraint validation phases, replication, and PostgreSQL version features matter; test in staging first.

### 25.3. Changing Key Types Impacts Every FK

Switching a huge table's PK from `student_code` to `student_id` touches child tables, indexes, APIs, events, and integrations referencing the old key. Identifier changes are **data and contract migrations**, not mere column renames.

### 25.4. Old Records Under New Semantics

If scores previously ran 0..100 and now become 0..10, never simply slap on `CHECK(score BETWEEN 0 AND 10)` ignoring existing data. Specify conversion formulas, rounding, grade history, and reporting behavior before shifting value domains.

## 26. Relational Modeling and Persistence in Real Systems

The relational model governs **logical structure** and integrity rules; surviving power loss, crashes, or hardware failures requires **storage engines and transaction logs**.

### 26.1. Valid Rows Can Still Be Uncommitted

Inside an open transaction, an `INSERT` may pass PK/FK/CHECK checks before committing. Whether another transaction sees it depends on isolation rules and transaction status.

### 26.2. Commit Is a Contract Boundary, Not a Naive Disk Offset

DBMSs typically rely on **write-ahead logging (WAL)**, buffer pools, checkpoints, and recovery algorithms to guarantee consistency and durability per configuration.

Never picture `INSERT` writing directly to a fixed disk slot and `COMMIT` simply "closing the file." Engines modify multiple pages, emit log records, and flush storage asynchronously or in coordinated batches.

### 26.3. Backups and Restores Remain Essential Despite Keys and Transactions

PKs, FKs, and ACID cannot protect against valid-but-mistaken deletions, total storage loss, admin blunders, or ransomware. Maintain tested backups, restore drills, and operational safeguards.

### 26.4. Mapping Layers from App Input to Persistence

~~~text
Application input
      |
      v
Validation / Authorization
      |
      v
SQL Transaction
      |
      v
Relational constraints (PK/FK/CHECK/UNIQUE)
      |
      v
DBMS execution (indexes, locks, MVCC...)
      |
      v
WAL / buffer pool / OS / storage
      |
      v
Data durability per contract
~~~

Table/key design sits at the **logical layer**, while indexes, locks, buffers, and WAL belong to **physical execution**. Both matter yet answer different questions.

## 27. Extended Design Case: Offerings, Retakes, and Grade History

A growing learning platform may distinguish:

- **Course (catalog entry):** "Intro to Operating Systems."
- **Offering (scheduled term/section):** "Intro to OS, Term 1 2027."
- **Enrollment:** student A enrolls in that offering.
- **Assessment:** an exam or assignment inside an offering.
- **Submission:** one attempt submitted by a student.
- **Grade:** evaluation result for a submission or overall offering.

With only `courses` and `enrollments(student_id, course_id)`, a student retaking a course next year would collide with the composite key. Clarify **which entity enrollment belongs to**.

### 27.1. Proposed Logical Model

~~~text
courses
  course_id PK
  course_code UQ
  title

course_offerings
  offering_id PK
  course_id FK -> courses
  term_code
  section_code
  UNIQUE(course_id, term_code, section_code)

students
  student_id PK
  student_code UQ

enrollments
  student_id FK -> students
  offering_id FK -> course_offerings
  enrolled_at
  PRIMARY KEY(student_id, offering_id)

assessments
  assessment_id PK
  offering_id FK -> course_offerings
  title

submissions
  submission_id PK
  assessment_id FK -> assessments
  student_id FK -> students
  attempt_no
  submitted_at
  UNIQUE(assessment_id, student_id, attempt_no)
~~~

This is **one modeling option**, not yet a complete constraint set ensuring only students enrolled in an offering can submit to its assessments. Enforcing that cross-table path (`submission → assessment → offering` matching `enrollment`) takes extra composite FKs or transactional checks.

### 27.2. DDL for Course Offerings

~~~sql
CREATE TABLE course_offerings (
    offering_id BIGSERIAL PRIMARY KEY,
    course_id BIGINT NOT NULL
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,
    term_code VARCHAR(20) NOT NULL,
    section_code VARCHAR(20) NOT NULL,

    CONSTRAINT offerings_code_unique
        UNIQUE (course_id, term_code, section_code)
);
~~~

Meaning: one catalog course can open multiple sections across terms, while forbidding duplicate `(course_id, term_code, section_code)` rows.

### 27.3. DDL for Offering Enrollments

~~~sql
CREATE TABLE offering_enrollments (
    student_id BIGINT NOT NULL
        REFERENCES students(student_id)
        ON DELETE RESTRICT,

    offering_id BIGINT NOT NULL
        REFERENCES course_offerings(offering_id)
        ON DELETE RESTRICT,

    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT offering_enrollments_pk
        PRIMARY KEY (student_id, offering_id)
);
~~~

A student can enroll in **two different offerings of the same course** under this PK. If business rules forbid taking two sections of the same course **in the same term**, add an explicit constraint or rule; this two-column PK alone permits it.

### 27.4. Why Not Embed `student_name` and `course_title` in `offering_enrollments`?

Embedding mutable display names on every enrollment invites update anomalies when names or titles change. Keeping FKs to `students` and `course_offerings` keeps authoritative attributes in one place.

If you truly need **exact historical snapshots of names/titles at transaction time**, treat them explicitly as *snapshot/audit* columns with clear rules rather than accidental duplication. Normalization does not forbid deliberate legal/audit snapshots.

### 27.5. Migrations Must Account for Historical Data

Transitioning from `enrollments(student_id, course_id)` to `offering_enrollments(student_id, offering_id)`:

1. Determine which offering each legacy enrollment belongs to.
2. Create matching `course_offerings` rows.
3. Backfill `offering_id` on enrollments.
4. Check FK/UNIQUE integrity and unmapped rows.
5. Roll out compatible application code reading/writing the new schema.
6. Confirm zero lost history or altered grade semantics before dropping legacy structures.

**Altering a data model alters the business contract**, not just a table diagram.

## 28. Testing Constraints with Valid and Invalid Case Tables

Strong designs explicitly state what the DB **must accept** and **must reject**.

### 28.1. Minimum Test Matrix

| Case | Data / operation | Expected outcome |
| --- | --- | --- |
| 1 | Insert student with fresh code and email | Accepted |
| 2 | Insert student with existing `student_code` | Rejected by UNIQUE |
| 3 | Insert student with `full_name=NULL` | Rejected by NOT NULL |
| 4 | Insert student with `full_name='   '` | Rejected by example CHECK |
| 5 | Insert course with `credits=0` | Rejected by CHECK |
| 6 | Insert enrollment with existing student & course | Accepted if new pair |
| 7 | Re-insert identical student/course pair | Rejected by PRIMARY KEY |
| 8 | Insert enrollment referencing missing student | Rejected by FK |
| 9 | Insert enrollment with `status='invalid'` | Rejected by CHECK |
| 10 | Insert `status='completed'` with `score=NULL` | Rejected by consistency CHECK |
| 11 | Insert `status='completed'`, `score=8.5`, timestamp | Accepted if new pair |
| 12 | Insert `score=12.5` | Rejected by score-range CHECK |
| 13 | Delete course still referenced by enrollments | Rejected by RESTRICT |
| 14 | Query `WHERE score = NULL` | Fails to return NULL-score rows as intended |
| 15 | Query `WHERE score IS NULL` | Returns NULL-score rows |
| 16 | `LEFT JOIN` + `COUNT(e.student_id)` on empty course | Returns 0 enrollments |

**Critical precondition:** isolate each failure test so an unrelated rule does not trigger first. To verify the score `CHECK`, insert valid parents for an un-enrolled pair first; never claim "the score CHECK passed testing" if the statement failed on an FK error instead.

### 28.2. Transactions for Experiments

In supportive test setups, wrap experiments in transactions:

~~~sql
BEGIN;

-- Set up fixtures / execute test.
-- Observe DBMS outcomes and error codes.

ROLLBACK;
~~~

In PostgreSQL, once any SQL error occurs inside a plain transaction, the transaction enters an aborted state until rolled back (or rolled back to a `SAVEPOINT`). You cannot run a string of intentional error cases inside one plain transaction expecting subsequent statements to run normally.

Run separate transactions per negative test or use `SAVEPOINT`/`ROLLBACK TO SAVEPOINT`.

### 28.3. DB Constraints Do Not Verify Everything

A DB with flawless PK/FK/UNIQUE rules can still fail business correctness if:

- The app skips authorization checks.
- It records a valid grade under the wrong student.
- It trusts unverified client-supplied scores.
- It updates states at invalid workflow moments.
- Concurrent transactions pass individual checks yet violate a cross-row invariant.
- Commits succeed on the primary before read replicas catch up.

Testing **schema constraints**, **service logic**, **concurrency**, and **durability/recovery** answers four separate classes of questions.

### 28.4. Specify Tests Before Optimizing

Before adding indexes, denormalization, or caches, list:

- Forbidden values.
- Required unique identifiers.
- Required referential links.
- Atomic state transitions.
- Deletable rows and cascade expectations.
- Aggregations/queries that must behave accurately on empty tables.
- Concurrent write races.

That foundation lets you **benchmark performance safely without trading away integrity**.

## 29. Practice Exercises with Answers and Explanations

Exercises use **PostgreSQL** or the relational model introduced above. Several assume `students`, `courses`, and `enrollments` from section 10. Reason through **data validity** before checking the solutions.

### Exercise 1. Are Relations and Tables Identical?

**Prompt:** Can a mathematical relation contain two identical tuples? Can an SQL `SELECT` output contain two identical rows?

**Solution:** A classical relation is a **set**, so no duplicates exist. SQL uses **bag semantics** by default, so `SELECT` without `DISTINCT` can return duplicate rows.

### Exercise 2. Instance or Schema?

**Prompt:** Does inserting a new student into `students` change the schema?

**Solution:** No, if merely running `INSERT` on the existing table. The **instance** changes while the **schema** (columns, types, constraints) remains unchanged.

### Exercise 3. Are Columns Ordered?

**Prompt:** A table defines columns `student_code, full_name`. Is `SELECT full_name, student_code` valid?

**Solution:** Yes. SQL lets queries specify **output column order** in `SELECT`. The logical model identifies attributes by name rather than forcing callers to rely on physical column positions.

### Exercise 4. Row Order

**Prompt:** Can you conclude `SELECT * FROM students` always returns rows sorted by ascending `student_id` because `student_id` is the primary key?

**Solution:** **No.** Without `ORDER BY`, row order is never guaranteed. Specify `ORDER BY student_id` whenever ordering is needed.

### Exercise 5. Superkeys and Candidate Keys

**Prompt:** Given `students(student_id, student_code, full_name)` where both `student_id` and `student_code` are unique and non-NULL, is `{student_id, full_name}` a candidate key?

**Solution:** No, because `{student_id}` alone already guarantees uniqueness, making `{student_id, full_name}` **non-minimal**. It is still a **superkey**.

### Exercise 6. Two Candidate Keys

**Prompt:** If both `student_id` and `student_code` are unique and non-NULL, can a table have two candidate keys? Can it declare two `PRIMARY KEY`s?

**Solution:** A table can have **multiple candidate keys**; each SQL table can have **at most one `PRIMARY KEY` constraint**, though that key may span multiple columns. Unchosen candidate keys are alternate keys.

### Exercise 7. Are People's Names Keys?

**Prompt:** Right now every student in the DB has a distinct name. Should `full_name` become the primary key?

**Solution:** No, unless business rules guarantee names remain unique and unchanging across time. Two students can share a name, and people change names. Keys must hold across **every valid state**, not just current sample rows.

### Exercise 8. Does a Surrogate PK Stop Duplicate Business Codes?

**Prompt:** A table has `student_id BIGSERIAL PRIMARY KEY`. Are two rows both having `student_code='ST001'` blocked automatically?

**Solution:** No, not without another constraint. A synthetic PK guarantees uniqueness of `student_id` only. Add `NOT NULL UNIQUE(student_code)` or a matching domain constraint.

### Exercise 9. Composite Key for Enrollments

**Prompt:** A student takes many courses; each course has many students; each student–course pair occurs at most once. Which key fits the junction table?

**Solution:** `PRIMARY KEY(student_id, course_id)` is a direct choice. Neither column alone is unique, yet the **pair** is unique.

### Exercise 10. Retaking a Course Multiple Times

**Prompt:** If students can retake the same course across terms, does `PRIMARY KEY(student_id, course_id)` still represent all enrollments?

**Solution:** No. Use `offering_id` or `attempt_no` per domain rules—such as `UNIQUE(student_id, course_id, attempt_no)` with a surrogate PK, or `(student_id, offering_id)` if enrollment attaches to scheduled offerings.

### Exercise 11. Is an FK Automatically Unique?

**Prompt:** `enrollments.course_id` has an FK to `courses.course_id`. Can multiple students share the same `course_id`?

**Solution:** Yes. The FK requires the referenced course to **exist**, not that the child column be unique.

### Exercise 12. Orphan Foreign Key Insertion

**Prompt:** `students` contains no `student_id=-1`. Is inserting an enrollment pointing to -1 valid while the FK is active?

**Solution:** No. **`REFERENCES students(student_id)`** blocks orphan references under active constraint rules.

### Exercise 13. One-to-Many Relationship

**Prompt:** Each employee belongs to one department; one department has many employees. Which table holds the FK?

**Solution:** Usually `department_id` sits in `employees`, referencing `departments(department_id)`. Mark it `NOT NULL` if every employee must belong to a department.

### Exercise 14. Optional One-to-One

**Prompt:** `student_profiles.student_id` is both PK and FK to `students.student_id`. Does that force every student to have a profile?

**Solution:** No. It guarantees **every profile belongs to an existing student** and **at most one profile per student**. Some students may have no profile.

### Exercise 15. Many-to-Many and Relationship Attributes

**Prompt:** Should a student's course score live in `students`, `courses`, or `enrollments`?

**Solution:** In **`enrollments`**, because it depends on the **student–course pair**, not solely the student or solely the course. Multiple attempts/assessments would expand the model further.

### Exercise 16. `NOT NULL` and Empty Strings

**Prompt:** Does `full_name TEXT NOT NULL` block `full_name=''` or `full_name='   '`?

**Solution:** No. `NOT NULL` forbids only `NULL`. Add validation or a `CHECK` constraint to reject empty or whitespace-only strings.

### Exercise 17. `CHECK` and `NULL`

**Prompt:** Does `CHECK(score BETWEEN 0 AND 10)` forbid `score=NULL` in PostgreSQL?

**Solution:** No. For `NULL`, the expression evaluates to `UNKNOWN`, and `CHECK` permits `TRUE` or `UNKNOWN`. Add `NOT NULL` or another rule when scores are mandatory.

### Exercise 18. `UNIQUE` and `NULL`

**Prompt:** In PostgreSQL with `email TEXT UNIQUE` and **no `NOT NULL`**, can multiple rows carry `email=NULL` by default?

**Solution:** Yes. PostgreSQL treats distinct `NULL` values as distinct for standard `UNIQUE` constraints by default. Add `NOT NULL` when required, or check version-specific unique options if different `NULL` semantics are wanted.

### Exercise 19. `DEFAULT`

**Prompt:** Does `status TEXT NOT NULL DEFAULT 'enrolled'` stop users from inserting `status='invalid'`?

**Solution:** No. `DEFAULT` supplies a value only when omitted or requested via `DEFAULT`. Add `CHECK(status IN (...))` or an FK to a status lookup table.

### Exercise 20. Status Consistency

**Prompt:** Under section 10's schema, is `status='completed', score=NULL, completed_at=now()` valid?

**Solution:** No. `enrollments_completion_consistency` requires **both score and completion timestamp** when `completed`.

### Exercise 21. Out-of-Range Score

**Prompt:** Does `score=12.50` fit `NUMERIC(4,2)` yet violate the example's score rule?

**Solution:** `NUMERIC(4,2)` can represent 12.50, while `CHECK(score IS NULL OR score BETWEEN 0 AND 10)` forbids values above 10. **Storage type** and **business domain** are distinct constraint layers.

### Exercise 22. Updating Multiple Columns Together

**Prompt:** When transitioning an enrollment to `completed`, why can an `UPDATE` changing only `status` fail?

**Solution:** Because the consistency constraint requires `score` and `completed_at` to become non-NULL simultaneously. Update all related columns in **one `UPDATE` statement or valid workflow** so constraints hold.

### Exercise 23. `RESTRICT` vs. `CASCADE`

**Prompt:** Enrollments reference a course. How does `ON DELETE RESTRICT` differ from `ON DELETE CASCADE`?

**Solution:** `RESTRICT` blocks deleting the referenced parent row; `CASCADE` deletes dependent child rows automatically. Choose based on **data lifecycle and retention**, not deletion convenience.

### Exercise 24. Counting 0 with `LEFT JOIN`

**Prompt:** A course has zero enrollments. Why use `COUNT(e.student_id)` instead of `COUNT(*)` in a `LEFT JOIN` query counting enrollments?

**Solution:** The unmatched parent row still appears padded with `NULL` child columns. `COUNT(e.student_id)` counts only **non-NULL** keys, yielding 0; `COUNT(*)` counts the padded row itself and returns 1.

### Exercise 25. Filtering Child Rows in `LEFT JOIN`

**Prompt:** To retain courses with zero `completed` enrollments, should `e.status='completed'` sit in `ON` or in `WHERE` in a typical `LEFT JOIN`?

**Solution:** Put it **in `ON`** so non-matching courses remain with NULL child columns. Putting `WHERE e.status='completed'` filters out `e.status IS NULL`, turning the query into an effective inner join.

### Exercise 26. Finding `NULL` Rows

**Prompt:** Write a query finding enrollments without a score yet.

**Solution:**

~~~sql
SELECT student_id, course_id, status
FROM enrollments
WHERE score IS NULL;
~~~

Never write `score = NULL`; SQL uses `IS NULL`.

### Exercise 27. `NOT EXISTS`

**Prompt:** Write a query finding students with zero enrollments.

**Solution:**

~~~sql
SELECT s.student_id, s.student_code
FROM students AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM enrollments AS e
    WHERE e.student_id = s.student_id
);
~~~

`NOT EXISTS` tests absence directly without falling into `NOT IN` traps when subqueries yield `NULL`.

### Exercise 28. Counting Enrollments per Course

**Prompt:** Write a query returning each course code and its enrollment count, including empty courses.

**Solution:**

~~~sql
SELECT
    c.course_code,
    COUNT(e.student_id) AS enrollment_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.course_code
ORDER BY c.course_code;
~~~

`LEFT JOIN` preserves empty courses, and `COUNT(e.student_id)` yields 0 when no enrollment row exists.

### Exercise 29. Relations and Ordering

**Prompt:** To view courses in descending order of course code, what clause is needed?

**Solution:**

~~~sql
SELECT course_code, title
FROM courses
ORDER BY course_code DESC;
~~~

For stable pagination, also include unique **tie-breaker columns** in `ORDER BY`.

### Exercise 30. Partial Dependencies

**Prompt:** `registration(student_id, course_id, student_name, course_title, score)` has composite key `(student_id, course_id)`. Which attributes depend only on part of the key?

**Solution:** `student_name` depends on `student_id` and `course_title` depends on `course_id` under business rules; this reveals **partial dependencies** and redundancy, calling for splitting entity tables.

### Exercise 31. Transitive Dependencies

**Prompt:** `employee_id→department_id` and `department_id→department_name`. Why can storing `department_name` on every employee row cause anomalies?

**Solution:** Renaming a department requires updating many employee rows; missing one leaves the same `department_id` carrying conflicting names. Extract a `departments` table referenced by FK.

### Exercise 32. 3NF and BCNF

**Prompt:** Is BCNF stricter than 3NF? Can a relation satisfy 3NF yet fail BCNF?

**Solution:** **Yes.** BCNF requires every determinant `X` in a non-trivial FD `X→Y` to be a superkey; 3NF additionally permits cases where the dependent attribute is a **prime attribute**. Thus a relation can meet 3NF while failing BCNF.

### Exercise 33. Concurrent Check-Then-Insert

**Prompt:** Two transactions both read "student has 4 enrollments" and both insert another enrollment. Do those two queries automatically enforce a "max 5" rule?

**Solution:** No. Both see the stale count and insert, yielding 6 enrollments. Use consistent transaction locking/isolation or atomic conditional updates across all write paths.

### Exercise 34. Transactions and Idempotency

**Prompt:** A request commits its transaction, then its response drops and the client retries. Does transaction atomicity alone prevent duplicate writes?

**Solution:** No. Atomicity is not idempotency. Use business/`request_id` keys, `UNIQUE` constraints, upserts, or idempotent transaction handling per contract.

### Exercise 35. Foreign Keys and Indexes

**Prompt:** PostgreSQL has an FK from `enrollments.course_id` to `courses.course_id`. Does a single-column index on `enrollments(course_id)` appear automatically?

**Solution:** No. An FK enforces referential integrity; PostgreSQL does not auto-create child-side indexes merely because an FK was declared. Evaluate creating one based on query patterns and parent deletes/updates.

### Exercise 36. When Are Migrations Needed?

**Prompt:** A populated `students` table needs `country_code NOT NULL`, while historical rows lack values. Can you simply add a `NOT NULL` column directly with no plan?

**Solution:** Evaluate carefully. Typically add a nullable column first, backfill valid values, update writers, and then set `NOT NULL` once clean. Lock behavior and syntax depend on DBMS/version.

### Exercise 37. Courses and Offerings

**Prompt:** `CS101` runs two classes across two terms, and a student takes both. Does `(student_id, course_id)` suffice to store both enrollments?

**Solution:** No. Model **course_offerings** and attach enrollments to `offering_id`, or use a key distinguishing offerings per domain rules.

### Exercise 38. Deleting a Course with Grade History

**Prompt:** Should you put `ON DELETE CASCADE` on every related table just to make deleting courses easy?

**Solution:** Not blindly. Cascading deletes can destroy grade records, certificates, or audit history. Check retention rules, permissions, archiving, and referential policies per data type.

### Exercise 39. JSON Columns and Relational Integrity

**Prompt:** If a student's enrollments sit inside a JSON array on `students`, do keys and constraints still matter?

**Solution:** **Yes.** JSON suits flexible data, yet it does not automatically verify course codes exist, stay unique, or update safely under concurrent edits. When strong relational queries/constraints matter, a junction table is more natural.

### Exercise 40. Correctness Before Optimization

**Prompt:** One wide denormalized table avoids `JOIN`s yet risks inconsistent course titles on updates. Should you keep it solely because a `SELECT` benchmark ran faster once?

**Solution:** Insufficient evidence. Ensure **modeling and data correctness**, benchmark realistic mixed workloads, and—if denormalizing deliberately—build consistency mechanisms. Fast reads never excuse corrupt data.

## 30. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Mathematical relations and SQL tables are identical." | Classical relations are **sets** of tuples; SQL uses **bag semantics** and `NULL`. |
| "An SQL table cannot contain identical rows." | Without PK/`UNIQUE` constraints, duplicate rows can exist. |
| "Data is stored in the exact order shown on screen." | Query row order is guaranteed only by an explicit `ORDER BY`. |
| "Schema means all current data." | Schema defines structure/constraints; instance is the current dataset. |
| "`TEXT` columns store everything, so types/constraints aren't needed." | Overusing strings sacrifices DB range checks, numeric ordering, and query optimizations. |
| "Any column named `id` is automatically a primary key." | Requires declaring and enforcing PK/`UNIQUE` constraints. |
| "A table has at most one candidate key." | A table can have many candidate keys, though only one `PRIMARY KEY` declaration. |
| "Superkeys and candidate keys are the same." | A candidate key is a **minimal superkey**. |
| "Names are unique in sample data, so `full_name` is a good key." | Keys require guaranteed uniqueness and stability across all valid states. |
| "A surrogate key automatically prevents duplicate business codes." | Add `UNIQUE` on business attributes explicitly when required. |
| "A primary key has only one column." | Keys can be **composite across multiple columns**. |
| "`UNIQUE(student_id)` fits a multi-course enrollment table." | That limits each student to one enrollment total; normally use PK/`UNIQUE` on **(student, course)**. |
| "Foreign keys are always unique in the child table." | FKs enforce parent existence; many child rows can reference one parent. |
| "An FK can reference any arbitrary parent column." | The parent target must be a unique key accepted by the DBMS. |
| "Foreign keys are the same as `JOIN`." | FKs are write-time constraints; `JOIN` is a query operation. |
| "Having an FK forces every parent row to have at least one child." | FKs prevent orphans referencing missing parents; they do not force parents to have children. |
| "`NOT NULL` forbids empty and whitespace-only strings." | It forbids only `NULL`; add `CHECK`/validation for blank strings. |
| "`UNIQUE` always allows at most one `NULL`." | PostgreSQL permits multiple `NULL`s by default; behavior depends on DB and constraint settings. |
| "`CHECK(score BETWEEN 0 AND 10)` forbids `NULL`." | `CHECK` permits `UNKNOWN`; add `NOT NULL` when required. |
| "`DEFAULT status` restricts the column to one allowed value." | `DEFAULT` supplies omitted values; `CHECK`/FK enforces allowed sets. |
| "`score = NULL` finds rows lacking scores." | Use `IS NULL`; equality with `NULL` yields `UNKNOWN`. |
| "`NULL` means 0 or empty string." | `NULL` represents missing/undefined value per SQL semantics, not zero or blank text. |
| "`ON DELETE CASCADE` is always handier than `RESTRICT`." | `CASCADE` can wipe vital history; decide by data lifecycle. |
| "`LEFT JOIN + COUNT(*)` always returns 0 for childless parents." | Unmatched parents still form one NULL-padded row; count `COUNT(non_null_child_key)` instead. |
| "`WHERE` and `ON` are interchangeable for child filters in `LEFT JOIN`." | `WHERE` filters out unmatched parent rows; `ON` preserves `LEFT JOIN` behavior. |
| "Splitting tables always speeds up queries." | Normalization protects integrity and reduces redundancy; performance depends on queries and indexes. |
| "Normalization means adding as many tables as possible." | Base splits on FDs, keys, and real anomalies—never arbitrary fragmentation. |
| "1NF forbids anything except numbers or simple strings." | Atomicity depends on domain and operations; avoid unnormalized repeating groups. |
| "3NF and BCNF are identical." | BCNF strictly requires every non-trivial FD determinant to be a superkey. |
| "`SELECT` then `INSERT` stops duplicate requests." | Races still slip through; enforce `UNIQUE`/transactions inside the DB. |
| "Row-level `CHECK` enforces a 24-credit cross-row cap." | Multi-row invariants need transactions or schema design. |
| "Transactions know all business rules automatically." | DBs enforce only explicitly designed constraints and logic. |
| "ACID gives automatic exactly-once on client retries." | Atomicity does not create cross-request idempotency. |
| "Declaring an FK in PostgreSQL auto-creates a child index." | PostgreSQL does not auto-index child FK columns, though indexing may be worthwhile. |
| "An index is a business key." | Plain indexes are physical query structures; uniqueness requires constraints/unique indexes. |
| "Adding indexes always improves all performance." | Indexes consume disk and slow writes; benchmark workloads. |
| "Client-side validation protects the DB completely." | Other writers or concurrent calls bypass UI forms; DB constraints remain vital. |
| "Adding `NOT NULL` to an existing table needs no migration." | Legacy rows may violate it; plan auditing and backfills. |
| "`COMMIT` updates every read replica and cache instantly." | Replicas and caches have independent consistency models and lag. |
| "PK/FK replace backups." | Constraints never recover valid mistaken deletes, hardware failures, or disasters. |
| "Storing JSON removes key, relationship, and integrity needs." | Storage formats never erase business invariants. |

## 31. Checklist for Relational Design from Real Requirements

Review any new schema against these questions:

1. **What are the entities?** Students, courses, offerings, submissions, events?
2. **Which relationships need dedicated tables?** N:M links or relationships carrying attributes?
3. **Does each table represent one clear kind of fact under your model?**
4. **Does every column have a clear name, meaning, and unit?**
5. **Are domains specified?** Codes, integers, decimals, timestamps, enums?
6. **Do SQL types align with those domains?**
7. **Which columns must be `NOT NULL`?**
8. **Are empty/whitespace-only strings permitted?**
9. **Which attribute sets are superkeys and candidate keys?**
10. **Why was a particular candidate key picked as `PRIMARY KEY`?**
11. **Do other business identifiers need `UNIQUE`?**
12. **Do composite keys reflect the true uniqueness of the relationship?**
13. **Are natural keys stable and privacy-safe?**
14. **Did using a surrogate PK make you forget uniqueness constraints on business codes?**
15. **Are foreign keys declared for all required references?**
16. **Does composite FK / `NULL` handling match optionality?**
17. **Are `0..1`, `1..1`, `0..N`, `1..N` verified in both directions?**
18. **Do `ON DELETE`/`ON UPDATE` match data retention lifecycles?**
19. **Do `CHECK` constraints enforce all single-row domain rules?**
20. **Could any `CHECK` accept `NULL` unintentionally due to `UNKNOWN`?**
21. **Is `DEFAULT` ever confused with validation?**
22. **Do cross-table or cross-row rules need explicit transactions?**
23. **Do any tables hold repeating groups or multi-value columns needing extraction?**
24. **Are there partial or transitive dependencies causing update anomalies?**
25. **Are historical/audit snapshot needs modeled explicitly?**
26. **Did you test for insert, update, and delete anomalies?**
27. **Do grading/enrollment updates need versioning or idempotency?**
28. **Can concurrent operations break cross-row invariants?**
29. **Are transaction isolation levels and locking chosen appropriately?**
30. **Do queries needing stable order include `ORDER BY`?**
31. **Are `LEFT JOIN`, `COUNT`, and `NULL` cases tested on empty tables?**
32. **Do query shapes need extra indexes beyond PK/`UNIQUE`?**
33. **What write/storage overhead do new indexes add?**
34. **Do migrations handle legacy data, backfills, and rollback/forward-fix plans?**
35. **Does application code enforce authorization before mutating rows?**
36. **Are there tests for every constraint and business-error path?**
37. **Are concurrency tests run for racy operations?**
38. **Are backups, restore drills, and storage error monitoring in place?**
39. **Are DBMS version, collations, `NULL` rules, and dialect features documented?**
40. **Have physical optimizations been kept distinct from logical correctness?**

## 32. Core Glossary

| Term | Brief meaning |
| --- | --- |
| **Relational model** | Data model built on relations, attributes, tuples, and constraints |
| **Relation** | Set of tuples conforming to a schema in the classical model |
| **Tuple** | One ordered tuple/row of values across a relation's attributes |
| **Attribute** | Named property of a relation, corresponding to a column |
| **Domain** | Set of permitted values for an attribute per specification |
| **Relation schema** | Definition of relation name, attributes, domains, and constraints |
| **Instance** | Dataset currently stored at a point in time |
| **Table** | SQL structure representing row/column data inside a DBMS |
| **Row** | Single record/tuple inside an SQL table |
| **Column** | Named/typed/constrained attribute slot in a table |
| **Bag semantics** | Multiset results permitting duplicate rows, unlike mathematical sets |
| **SQL** | Declarative language for querying and manipulating relational data per DBMS |
| **DBMS** | Software system managing storage, queries, transactions, and constraints |
| **DDL** | Statements defining or modifying data structures |
| **DML** | Statements manipulating data in common terminology |
| **Constraint** | DB-enforced rule checking data validity |
| **Superkey** | Attribute set uniquely identifying each tuple |
| **Candidate key** | Minimal superkey |
| **Primary key (PK)** | Chosen candidate key identifying rows, non-NULL |
| **Alternate key** | Candidate key not selected as PK |
| **Natural key** | Key formed from attributes with business meaning |
| **Surrogate key** | Generated identifier carrying no direct business meaning |
| **Composite key** | Key spanning two or more attributes |
| **Foreign key (FK)** | Referential constraint from child row to valid parent key |
| **Referential integrity** | Consistency of references across related tables |
| **UNIQUE** | Uniqueness constraint governed by DB comparison rules |
| **NOT NULL** | Constraint disallowing `NULL` values |
| **CHECK** | Row-level logical predicate constraint per DBMS support |
| **DEFAULT** | Value applied when omitted or specified via `DEFAULT` |
| **NULL** | Marker for missing or undefined values in SQL semantics |
| **Three-valued logic** | SQL truth system with `TRUE`, `FALSE`, `UNKNOWN` |
| **Cardinality** | Multiplicity of valid links, e.g., 1:1, 1:N, N:M |
| **Optionality** | Whether links are required or optional: 0..1, 1..1, 0..N, 1..N |
| **Junction table** | Associative table modeling a many-to-many relationship |
| **JOIN** | Operation combining rows from multiple tables on predicates |
| **LEFT JOIN** | Join retaining all left-side rows even without right-side matches |
| **DISTINCT** | Keyword removing duplicate rows in SQL output |
| **WHERE** | Row filtering predicate in queries |
| **GROUP BY** | Grouping rows for aggregation |
| **Functional dependency** | Rule `X→Y` where X determines Y across all valid states |
| **Normalization** | Structuring relations via FDs and keys to reduce redundancy/anomalies |
| **1NF** | First normal form requiring atomic domain values without repeating groups |
| **2NF** | Second normal form eliminating partial dependencies on candidate keys |
| **3NF** | Third normal form based on superkey determinants or prime targets |
| **BCNF** | Stronger normal form requiring every non-trivial FD determinant to be a superkey |
| **Update anomaly** | Having to edit many rows for one fact, risking inconsistency |
| **Insert anomaly** | Inability to record an independent fact without unrelated facts |
| **Delete anomaly** | Deleting one fact accidentally erases another unrelated fact |
| **Transaction** | Group of DB operations managed as one commit/rollback unit |
| **ACID** | Atomicity, Consistency, Isolation, Durability |
| **Isolation level** | Rules governing how concurrent transactions observe/affect each other |
| **MVCC** | Multi-Version Concurrency Control, managing row versions for concurrency |
| **Index** | Physical access structure accelerating queries and enforcing some constraints |
| **Query plan** | Execution strategy chosen by a DBMS for a query |
| **Migration** | Controlled schema/data evolution workflow as systems change |
| **Backfill** | Populating historical rows to satisfy new schema rules |
| **WAL** | Write-ahead logging, recording changes ahead to support recovery |
| **Durability** | Guarantee committed data survives failures within system scope |
| **Idempotency** | Re-executing identical requests without repeating side effects |
| **Denormalization** | Deliberately duplicating/merging data for specific goals while keeping consistency |
| **Primary / replica** | Write-accepting primary and read/standby replica roles per DB architecture |

## 33. Summary: Correct Data Begins with Models and Constraints

The **relational model** organizes data into relations with explicit schemas. In SQL practice, these appear as **tables, rows, and columns**, though remember the distinction between **set-based mathematical relations** and **SQL tables/results that can contain duplicates and `NULL`**.

**Keys** answer "who is this row?": candidate keys express minimal uniqueness; the primary key is the chosen identifier; composite keys identify combinations; surrogate keys provide artificial IDs without replacing uniqueness rules on business codes. **Foreign keys** answer "whom does this row reference?", blocking invalid links.

**Constraints** such as `NOT NULL`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and `CHECK` enforce rules inside the DBMS itself so integrity does not depend solely on one application endpoint. Still, cross-row rules, authorization, concurrency correctness, and failure durability require sound **transactions, APIs, storage, and operations**.

Three crucial practical takeaways:

1. **Model business truths accurately:** students, courses, offerings, and enrollments are distinct concepts; keys and cardinalities must mirror them.
2. **Place constraints where every write path is guarded:** never check only in a UI form and hope races or scripts never happen.
3. **Optimize only after correctness holds:** normalization prevents anomalies; indexes and physical layout speed up queries without ever repairing a semantically broken schema.

Closing principle: **"Each table represents one clear kind of fact; each key identifies what needs identifying; each foreign key links related truths; each constraint protects a condition valid data must always obey."**
