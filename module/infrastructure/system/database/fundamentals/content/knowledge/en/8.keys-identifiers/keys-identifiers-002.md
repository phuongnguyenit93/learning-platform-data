# Single-Column and Composite Keys: How to Uniquely Identify a Row

In a database table, how do we distinguish two rows accurately? Why does a `student_id` column identify a student, yet fall short of identifying **a single course enrollment**? And when two columns together produce a unique value, what must the database management system check?

This lesson belongs to the **Keys and Identifiers** chapter of the **DATABASE_FUNDAMENTALS** module, helping learners understand how to use a **single-column key** and a **composite key** to identify a row in the relational model; and understand the corresponding SQL constraints and their relationship to foreign keys, normalization, indexes, and safe data design.

> **Core idea:** Uniqueness is always defined **within the scope of a table and according to business rules**. A single-column key identifies rows using **one column**; a composite key identifies rows using a **combination of two or more columns**. For a composite key, individual component columns are not required to be unique on their own.

## 1. Why Does Every Row Need a Reliable Identifier?

Consider a table storing student information:

| student_id | full_name | email |
|---:|---|---|
| 101 | An | an@example.edu |
| 102 | Bình | binh@example.edu |
| 103 | An | an2@example.edu |

If we use `full_name` to search for a row, the name "An" is not enough to determine which student is meant. If we use `student_id` and guarantee that each code is distinct, we can accurately identify the row to read, update, or link to another table.

A **key** is a set of attributes/columns used to identify rows according to defined rules. In SQL, keys and related constraints allow the relational database management system (**RDBMS**) to enforce uniqueness and integrity directly at the database layer, even when multiple applications write concurrently.

Three points must be distinguished:

1. **Appearing unique in sample data** is not enough to conclude something is a key: having no duplicates today does not mean there will be none tomorrow.
2. **Business rules** determine which attributes must distinguish rows; for example, a student ID is unique within one university, but may overlap between two different universities.
3. **RDBMS constraints** such as `PRIMARY KEY` and `UNIQUE` protect those rules as data changes.

**"Single-column key"** ("khóa đơn") in this lesson means *a key consisting of one column*, not "an order's key" in a sales domain.

## 2. Single-Column Key: One Column Is Enough

A **single-column key** uses exactly **one attribute** to identify each row. For example, `student_id`:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name  VARCHAR(100) NOT NULL,
    email      VARCHAR(255)
);
```

Here, `student_id` is a **single-column primary key**:

- Two rows cannot share the same `student_id`.
- No row can have `student_id IS NULL`.
- A row can be looked up or referenced by a single unique value, such as `101`.

`PRIMARY KEY` expresses both **uniqueness and non-NULL** constraints. A SQL table has **only one PRIMARY KEY constraint**, though it can have multiple `UNIQUE` constraints to protect other identifiers.

A single-column key does not have to be an auto-incrementing integer. An ISO code, account code, identification number, UUID, or business code can serve as a single-column key if it satisfies uniqueness, stability, and controllability requirements. An auto-generated column **does not become a key** without the necessary constraint.

### When a Single-Column Key Has Business Meaning

For example, a book management system has an `isbn13` column. If the rule is that **each row represents a book edition identified by ISBN-13**, `isbn13` can be a single-column key. But if each row represents **a physical copy** of a book in a library, multiple copies share the same ISBN; a dedicated copy code or an appropriate column combination is needed. Which column serves as a key depends on **what entity a row represents**, not just the column name.

## 3. Composite Key: The Combination of Columns Is Unique

Suppose the `enrollments` table records student course registrations:

| student_id | course_id | enrolled_at |
|---:|---|---|
| 101 | DB101 | 2026-09-01 |
| 101 | SQL201 | 2026-09-02 |
| 102 | DB101 | 2026-09-01 |

Observations:

- `student_id` is **not unique**: student 101 can take multiple courses.
- `course_id` is **not unique**: course DB101 can have multiple students.
- The combination **(student_id, course_id)** can be unique **if the rule is that each student has only one enrollment record per course**.

A **composite key** is a key made up of **two or more columns** evaluated **together**. In this example, the composite primary key is `PRIMARY KEY (student_id, course_id)`.

```sql
CREATE TABLE enrollments (
    student_id  BIGINT NOT NULL,
    course_id   VARCHAR(20) NOT NULL,
    enrolled_at DATE NOT NULL,
    PRIMARY KEY (student_id, course_id)
);
```

The RDBMS ensures each **pair** `(student_id, course_id)` is unique. It **does not** require all `student_id` values to be different, nor does it require all `course_id` values to be different.

The two pairs `(101, 'DB101')` and `(101, 'SQL201')` are **distinct** even though the first component is identical. Conversely, inserting `(101, 'DB101')` again violates the primary key even if `enrolled_at` has a different value.

### Illustrating the Structure of a Many-to-Many Relationship

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "enrolls in"
    COURSES ||--o{ ENROLLMENTS : "has enrollment"
    STUDENTS {
        bigint student_id PK
        varchar full_name
    }
    COURSES {
        varchar course_id PK
        varchar title
    }
    ENROLLMENTS {
        bigint student_id PK,FK
        varchar course_id PK,FK
        date enrolled_at
    }
```

`ENROLLMENTS` is a junction table between the two tables. Each column in the composite key can simultaneously be a foreign key to another table, but the **identifying role** (primary key) and **referencing role** (foreign key) are two distinct properties.

### Quick Comparison Table

| Criterion | Single-Column Key | Composite Key |
|---|---|---|
| Number of columns | 1 | 2 or more |
| Uniqueness condition | Single column value cannot repeat | **Combination** of column values cannot repeat |
| Example | `students(student_id)` | `enrollments(student_id, course_id)` |
| Individual component duplication | Not applicable | **Allowed**, provided the full combination differs |
| Primary key syntax | `PRIMARY KEY (student_id)` | `PRIMARY KEY (student_id, course_id)` |
| Reference from child table | FK typically has one column | FK must match the column combination of the referenced key |
| When appropriate | One stable code suffices to distinguish rows | Identification depends simultaneously on multiple attributes |

## 4. SQL Practice: Creating Single-Column Keys, Composite Keys, and Checking Duplicates

The statements below use standard SQL syntax suitable for running in **PostgreSQL** on an empty practice database. Other DBMSs may differ in error messages and some syntax details.

### Step 1: Create Three Fully Constrained Tables

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name  VARCHAR(100) NOT NULL
);

CREATE TABLE courses (
    course_id VARCHAR(20) PRIMARY KEY,
    title     VARCHAR(150) NOT NULL
);

CREATE TABLE enrollments (
    student_id  BIGINT NOT NULL,
    course_id   VARCHAR(20) NOT NULL,
    enrolled_at DATE NOT NULL,
    grade       VARCHAR(2),
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(student_id),
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
);
```

Explanation:

- `students.student_id` and `courses.course_id` are **single-column primary keys**.
- `enrollments(student_id, course_id)` is a **composite primary key**.
- Two separate foreign keys on `enrollments` ensure that the referenced student and course already exist.
- Because this is a `PRIMARY KEY`, both `student_id` and `course_id` cannot be `NULL`; writing `NOT NULL` explicitly makes the intent clearer without changing that behavior.

### Step 2: Insert Valid Data

```sql
INSERT INTO students (student_id, full_name)
VALUES (101, 'An'), (102, 'Bình');

INSERT INTO courses (course_id, title)
VALUES ('DB101', 'Cơ sở dữ liệu'), ('SQL201', 'SQL cơ bản');

INSERT INTO enrollments (student_id, course_id, enrolled_at)
VALUES
    (101, 'DB101', DATE '2026-09-01'),
    (101, 'SQL201', DATE '2026-09-02'),
    (102, 'DB101', DATE '2026-09-01');
```

All rows above are valid: `student_id = 101` repeats, and `course_id = 'DB101'` also repeats, yet **no primary key pair is duplicated**.

### Step 3: Query by Both Key Components

```sql
SELECT student_id, course_id, enrolled_at
FROM enrollments
WHERE student_id = 101
  AND course_id = 'DB101';
```

The result is **exactly one row**, corresponding to the pair `(101, 'DB101')`. Querying by `student_id = 101` alone can return **multiple rows** because that column is not unique in the enrollment table.

### Step 4: Observe a Duplicate Key Error

Run the following statement separately **after the three steps above**:

```sql
-- The pair (101, 'DB101') already exists, so the statement is rejected.
INSERT INTO enrollments (student_id, course_id, enrolled_at)
VALUES (101, 'DB101', DATE '2026-09-20');
```

The RDBMS rejects it for violating `PRIMARY KEY`. Even though the enrollment date differs, **the key consists only of the two columns `student_id` and `course_id`**. Non-key columns do not make this key pair new.

### Step 5: Query Joined with Both Parent Tables

```sql
SELECT
    s.student_id,
    s.full_name,
    c.course_id,
    c.title,
    e.enrolled_at
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
ORDER BY s.student_id, c.course_id;
```

The primary key identifies a row; foreign keys protect links; `JOIN` **reads combined information** from the tables. They have related functions but are not synonymous.

## 5. A Composite Key Must Match the Business Rule

Seeing two columns that appear to form a unique pair does not automatically mean you should choose them as a key. First ask **what each row represents**.

### Case A: Each Student Enrolls Only Once per Course

The rule **one student – one course – at most one row** matches the key:

```sql
PRIMARY KEY (student_id, course_id)
```

### Case B: Students Can Retake a Course Across Semesters

For example, student 101 takes DB101 in `2026-FALL`, then retakes it in `2027-SPRING`. These two rows are **distinct in the business domain**. Here, the `(student_id, course_id)` key from Case A would block a valid enrollment.

If a student can have at most one enrollment in a course per semester, an appropriate key could be:

```sql
-- A different table example, independent of enrollments in section 4.
CREATE TABLE term_enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id  VARCHAR(20) NOT NULL REFERENCES courses(course_id),
    term_code  VARCHAR(20) NOT NULL,
    enrolled_at DATE NOT NULL,
    PRIMARY KEY (student_id, course_id, term_code)
);
```

This is a **three-column composite key**. If the school permits multiple enrollments in the **same semester**, even those three columns are insufficient; you would need an enrollment attempt code or a different identification scheme.

### Case C: An Order Has Multiple Product Line Items

The `order_items` table might use the composite key `(order_id, line_no)`: line number only needs to be unique **within a single order**. If `(order_id, product_id)` were chosen instead, the system could not add **two separate lines of the same product** to one order. Whether that is right or wrong depends on business rules.

**Principle:** Determine the cases that must count as **two distinct rows** first, then pick a key sufficient to distinguish those cases. Do not infer uniqueness from a few sample records.

## 6. Candidate Keys, Primary Keys, Superkeys, and UNIQUE

To choose between a single-column key and a composite key, you must understand the foundational concepts:

| Concept | Meaning | Example |
|---|---|---|
| **Superkey** | An attribute set sufficient to identify a row, possibly containing redundant attributes | `(student_id, course_id, enrolled_at)` in the enrollment table from section 4 |
| **Candidate key** | A **minimal** superkey: removing any attribute loses the uniqueness guarantee | `(student_id, course_id)` under the one-enrollment-per-course rule |
| **Primary key** | One candidate key chosen as the main identifier with the `PRIMARY KEY` constraint | `(student_id, course_id)` |
| **Alternate key** | A candidate key not chosen as the primary key | `email` in a users table, **if** email is guaranteed unique by business rules |
| **Foreign key** | A column or group of columns referencing an eligible key in another table or the same table | `enrollments.student_id` → `students.student_id` |
| **UNIQUE constraint** | Requires a column or combination of columns not to duplicate according to the RDBMS's `NULL` rules | `UNIQUE (tenant_id, username)` |

### What Does "Minimal" Mean?

In the enrollment table, if `(student_id, course_id)` is already unique, adding `enrolled_at` produces the column set `(student_id, course_id, enrolled_at)`, which is also unique. However, the larger set **is not a minimal candidate key**, because dropping `enrolled_at` still distinguishes rows.

Minimal does not mean "fewest bytes" or "smallest number of columns across the entire system." It means **no proper subset of that column set itself suffices to identify a row**.

### How Do PRIMARY KEY and UNIQUE Differ?

`PRIMARY KEY` enforces both uniqueness and **non-NULL** for all components. `UNIQUE` checks for duplicates per the DBMS's rules; when columns allow `NULL`, systems may handle combinations containing `NULL` differently. For instance, PostgreSQL by default allows multiple `NULL` values under a `UNIQUE` constraint, even when only one column in a combination is `NULL`. Therefore, **do not treat a `UNIQUE` combination with nullable components as if it were always a mandatory identifier**.

```sql
CREATE TABLE users (
    user_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    username VARCHAR(100) NOT NULL,
    UNIQUE (tenant_id, username)
);
```

Two layers of rules exist here:

- `user_id` is a **single-column primary key** globally identifying each row.
- `(tenant_id, username)` is a **per-tenant unique combination**: two tenants can use the same `username`, but within one tenant no two rows share the same username.

A table can simultaneously have a **single-column primary key and a composite UNIQUE constraint**. The choice between them is not "use only one or the other."

## 7. Composite Primary Keys and Composite Foreign Keys

A composite key can be referenced by another table using a **foreign key with the same number of columns and matching types**.

For example, in a multi-tenant system (*multi-tenant*): an account number `account_no` is unique only **within a single tenant**, whereas two tenants can both own account number `A001`.

```sql
CREATE TABLE tenant_accounts (
    tenant_id      BIGINT NOT NULL,
    account_no     VARCHAR(20) NOT NULL,
    account_holder VARCHAR(100) NOT NULL,
    PRIMARY KEY (tenant_id, account_no)
);

CREATE TABLE account_events (
    event_id   BIGINT PRIMARY KEY,
    tenant_id  BIGINT NOT NULL,
    account_no VARCHAR(20) NOT NULL,
    event_type VARCHAR(30) NOT NULL,
    FOREIGN KEY (tenant_id, account_no)
        REFERENCES tenant_accounts (tenant_id, account_no)
);
```

In `account_events`, **two columns together form a single reference**. The RDBMS verifies that the combination `(tenant_id, account_no)` exists in `tenant_accounts`.

A correct join query must also use **both conditions**:

```sql
SELECT e.event_id, e.event_type, a.account_holder
FROM account_events AS e
JOIN tenant_accounts AS a
  ON a.tenant_id = e.tenant_id
 AND a.account_no = e.account_no;
```

If you join only on `a.account_no = e.account_no`, an event could match an account **in another tenant** with the same number. In a multi-tenant system, this can be a severe logic bug and cause data leakage without additional controls.

### Notes on Composite Foreign Keys and NULL

In SQL and many DBMSs, a **composite foreign key** can handle `NULL` under default rules that allow a row not to match a referenced record if a foreign key component is `NULL`. For example, SQL `MATCH SIMPLE` typically skips reference checking when **at least one component** is `NULL`. If every event **must** belong to a valid account, declare `NOT NULL` on all referencing columns as shown in the example.

Support for `MATCH FULL` syntax and detailed behavior can vary across products. Do not rely solely on the "foreign key" label to assume how missing values are handled.

### Key Value Changes Affect Dependent Tables

If `tenant_id` or `account_no` is modified in the parent table, child rows may need updating or be rejected depending on the foreign key's `ON UPDATE` behavior. Keys containing **frequently changing** values therefore increase the cost and complexity of data modifications.

In real designs, evaluate key stability and `ON UPDATE`/`ON DELETE` policies before releasing a schema.

## 8. Natural Keys, Surrogate Keys, and Choosing a Composite Key

A **natural key** uses attributes with business meaning, such as `(tenant_id, username)` or `(student_id, course_id)`.

A **surrogate key** is an identifier generated to identify a row rather than convey business data, such as `enrollment_id` or a UUID.

> In Vietnamese, avoid confusing *surrogate key* (system-generated identifying key) with *alternate key* (candidate key not chosen as the primary key). These are two different concepts.

You can replace `PRIMARY KEY (student_id, course_id)` with an `enrollment_id` column, while still preserving the "one enrollment per student per course" rule using a `UNIQUE` constraint.

**Alternative** design example for `enrollments` (do not run simultaneously with the same-named definition in section 4 unless renamed or run in a separate database):

```sql
CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id VARCHAR(20) NOT NULL REFERENCES courses(course_id),
    enrolled_at DATE NOT NULL,
    UNIQUE (student_id, course_id)
);
```

Both designs prevent duplicate records for the same student–course pair, but they choose different primary keys:

| Design Approach | Common Advantages | Costs / Trade-offs |
|---|---|---|
| **PRIMARY KEY (student_id, course_id)** | Directly expresses the identification rule; no extra code needed | Referencing tables may need to store multiple columns; changing a key component is complex |
| **PRIMARY KEY (enrollment_id)** + **UNIQUE (student_id, course_id)** | FKs from other tables can use a single ID; identifier stays stable if business data changes | Requires an extra ID; must still declare `UNIQUE` to block business duplicates |

**A single-column key is not inherently better than a composite key**, and a composite key is not automatically "slow." The choice depends on identification semantics, number of referencing tables, query patterns, column sizes, update frequency, and RDBMS characteristics.

## 9. How Do Composite Keys Relate to Indexes?

In many RDBMSs, declaring a `PRIMARY KEY` creates a unique access structure or index to support duplicate checking. With a composite key, column order often matters for **index usability**, even though it does not change the uniqueness semantics of the combination.

Example:

```sql
PRIMARY KEY (student_id, course_id)
```

In systems using multi-column B-tree indexes like PostgreSQL, this index typically supports queries filtering on the **leading column `student_id`** efficiently, and can support queries filtering on both columns:

```sql
-- Matches the leading prefix of (student_id, course_id).
SELECT *
FROM enrollments
WHERE student_id = 101;

-- Matches both key components.
SELECT *
FROM enrollments
WHERE student_id = 101 AND course_id = 'DB101';
```

A query filtering only by `course_id` **may not leverage the index as effectively**, depending on the RDBMS, optimizer, data distribution, and index scan strategy:

```sql
SELECT *
FROM enrollments
WHERE course_id = 'DB101';
```

If queries filtering by `course_id` are important and frequent, consider:

```sql
CREATE INDEX idx_enrollments_course
ON enrollments (course_id);
```

**Do not add indexes out of habit.** Indexes consume storage and incur maintenance overhead during `INSERT`, `UPDATE`, or `DELETE`. Measure key queries, inspect execution plans (such as `EXPLAIN` in PostgreSQL), and decide based on real data.

Column orders `(student_id, course_id)` and `(course_id, student_id)` express **the exact same uniqueness rule for the value pair**; their effectiveness for specific queries may differ. Foreign keys also **do not always** automatically get an index on the child table, so check your specific DBMS.

## 10. Composite Keys and Data Normalization

Composite keys relate directly to identifying **functional dependencies** and normalization.

For an enrollment table with the rule that each student takes each course at most once:

```text
(student_id, course_id) -> enrolled_at, grade
```

This notation states that a key pair determines the attributes of the **corresponding enrollment**, provided the data is modeled under that rule.

If `student_name` and `course_title` were added to `enrollments`, we would encounter:

```text
student_id -> student_name
course_id  -> course_title
```

Those attributes depend on only **part** of the composite key. When non-key attributes depend partially on a composite candidate key, the design can violate **Second Normal Form (2NF)** under normalization rules. Separating student and course details into `students` and `courses` and linking via foreign keys avoids repeating names across multiple enrollments.

Example anomaly to avoid: a student changes their name, yet the old name remains in some enrollment rows. Splitting tables establishes a single canonical place to store student information.

**Not every table with a composite key violates normalization.** On the contrary, composite keys often naturally represent many-to-many relationships. Achieving 2NF or 3NF requires examining **functional dependencies and attribute semantics**, not simply counting columns in a key.

## 11. Common Design and Query Mistakes

| Mistake / Misconception | Consequence | Resolution |
|---|---|---|
| "Every column of a composite key must be unique." | Misunderstands many-to-many tables; adds constraints blocking valid data | Evaluate the **combination**; allow individual components to repeat |
| "Two columns have no duplicates in sample data, so they must be a key." | Duplicates may appear as business grows | Define business rules and edge cases |
| Using a person's name or a date as an identifier when not unique | May update multiple unintended rows | Choose a key sufficient to distinguish every row |
| Omitting conditions when `JOIN`ing across a composite foreign key | Matches wrong rows; may mix tenant data | Join on **all** referencing columns |
| Using an auto-increment `id` but omitting `UNIQUE` on the business pair | Allows multiple rows with duplicate business meaning | Keep a `UNIQUE` constraint per the rule |
| Using a nullable `UNIQUE` as a mandatory key | May allow "duplicate" records via `NULL` depending on the DBMS | Apply `NOT NULL` or an appropriate rule |
| Choosing a key containing frequently changing columns | Dependent references require update handling | Consider a stable key or surrogate key |
| Concatenating two columns into a single string to "make a key" | Collision-prone, hard to validate and query | Use a real composite key in SQL |
| Assuming composite keys are always faster/slower than single-column keys | Inappropriate optimization | Measure key length, read/write load, indexes, and execution plans |

### Why Shouldn't You Concatenate Strings Instead of Using a Composite Key?

For example, if you concatenate `student_id` and `course_no` without boundary encoding, both combinations `(1, 23)` and `(12, 3)` produce the string `"123"`. Even with a delimiter, issues can arise when data contains that delimiter or when data types and normalization differ.

`PRIMARY KEY (student_id, course_id)` represents **two distinct typed values**, without inventing custom encoding schemes.

## 12. How to Choose Keys in a New Design

You can apply the following process for a table:

1. **Define what a single row means.** Is a row a student, an enrollment, an order line, or an event?
2. **Identify true distinguishing conditions.** List cases where two rows look similar yet must be allowed to coexist.
3. **Find minimal candidate keys.** Is one column enough? Is a pair or triple needed? Are the columns stable?
4. **Choose the primary key.** Select an appropriate single-column or composite key; if using a surrogate key, protect business keys with `UNIQUE` when needed.
5. **Declare constraints.** Use `PRIMARY KEY`, `NOT NULL`, `UNIQUE`, and `FOREIGN KEY` accurately, including composite references.
6. **Review queries and operations.** Assess impact on index size, foreign keys in dependent tables, common queries, and schema evolution.
7. **Test edge cases.** Insert duplicate records, retake the same course in a different term, have two tenants share a local code, change keys, and perform concurrent writes.

The most important question is not "does this table have an ID?", but **"what makes two rows count as two distinct business records, and how is the database enforcing that rule?"**

## 13. Self-Check Exercises

### Exercise 1. Identifying Single-Column and Composite Keys

Given three hypothetical tables:

- `PRODUCTS(product_id, name, price)`: `product_id` is unique across the entire system.
- `ORDER_ITEMS(order_id, line_no, product_id, quantity)`: `line_no` is unique only within one order.
- `USER_ROLES(user_id, role_id, assigned_at)`: each user can be assigned a specific role only once.

**Task:** Propose a primary key for each table.

**Suggested answer:** `PRODUCTS(product_id)` is a single-column key; `ORDER_ITEMS(order_id, line_no)` and `USER_ROLES(user_id, role_id)` are composite keys, based on the given rules.

### Exercise 2. Spotting a Design Flaw

A learning platform allows students to retake a course across multiple semesters, yet the enrollment table uses:

```sql
PRIMARY KEY (student_id, course_id)
```

**Question:** What happens when a student enrolls in the same course again in a later semester? What needs to change?

**Suggested answer:** The subsequent enrollment is blocked even though it is valid. If each student only has one enrollment per course per semester, `(student_id, course_id, term_code)` can be used. If multiple enrollments are allowed within the same semester, individual enrollment attempts must be distinguished further.

### Exercise 3. Checking Unique Combinations

Suppose a table has `PRIMARY KEY (warehouse_id, shelf_no)` and already contains the two pairs `(1, 10)` and `(1, 11)`. Which pair can be inserted without violating the primary key: `(1, 10)`, `(2, 10)`, or `(1, 11)`?

**Answer:** `(2, 10)`, because that new combination has not appeared yet. The other two pairs completely duplicate existing keys.

### Exercise 4. Completing a JOIN Statement

The `tenants_users` table has composite primary key `(tenant_id, user_id)`. The `audit_logs` table has columns `tenant_id`, `user_id`, `event_time`. Join each log entry to the right user:

```sql
SELECT l.event_time, u.display_name
FROM audit_logs AS l
JOIN tenants_users AS u
  ON u.tenant_id = l.tenant_id
 AND u.user_id = l.user_id;
```

**Why are both conditions needed?** Because `user_id` can overlap between tenants; omitting `tenant_id` would produce incorrect matches.

### Exercise 5. Designing with a Surrogate Key

The `bookings` table has an auto-generated `booking_id` as its primary key, along with `room_id` and `start_time`. The rule is that a room cannot have two bookings **starting at the same time**.

**Task:** Propose an additional constraint.

**Suggested answer:** `UNIQUE (room_id, start_time)` with both columns `NOT NULL`, alongside `PRIMARY KEY (booking_id)`. Note that this constraint **only forbids identical start times** and does not prevent **overlapping time intervals**; preventing overlapping intervals requires a different mechanism.

## 14. Summary

A **single-column key** identifies a row with one column; a **composite key** uses a combination of multiple columns. Either can serve as a primary key if it meets uniqueness, non-null, and business rule requirements. The most important distinction is **the scope of uniqueness for individual components**: components within a composite key can repeat as long as the full combination differs.

When designing a relational database, determine **which entity or event a row represents**, find **minimal candidate keys**, pick a stable primary key, and add the necessary `UNIQUE`/`FOREIGN KEY` constraints. Properly understanding single-column and composite keys also forms the foundation for designing junction tables, normalizing data, writing accurate `JOIN`s, and choosing appropriate indexes.
