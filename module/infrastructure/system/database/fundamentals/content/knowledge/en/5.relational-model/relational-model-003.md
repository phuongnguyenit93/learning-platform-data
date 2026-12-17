# Database Schema and Database State at a Point in Time

> **Chapter:** Relational Model  
> **Module:** DATABASE_FUNDAMENTALS

An online learning platform stores students, courses, and enrollments. At 9:00 AM, student An has completed 40% of the SQL course; by 10:00 AM, An has reached 60% and enrolled in another course. The **structure of the tables** may stay the same, while the **contents of the tables** have changed.

Two concepts accurately describe that phenomenon:

- **Database schema:** the description of the structure and rules that data must follow.
- **Database state/instance:** the set of data values existing at a point in time, according to a defined observation.

This is foundational knowledge of the relational model. It also connects directly to keys, integrity constraints, normalization, SQL, transactions, concurrency, indexes, and data operations in the DATABASE_FUNDAMENTALS module.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **relation schema**, **relation instance**, **database schema**, and **database state**.
2. Read schema notation such as `enrollments(student_id, course_id, status, progress_pct)`.
3. Illustrate in SQL the difference between changing **data rows** and changing **table structure**.
4. Explain how keys, data types, foreign keys, and constraints define a **valid state**.
5. Understand why, under concurrent transactions, "state at a point in time" also depends on the isolation level and how data is read.
6. Recognize the role of schemas in application development, structural migrations, and data governance.

## 1. One Perspective: Blueprint and Filled-In Data

Think of a course registration form. The form contains pre-printed boxes for "Student ID," "Course ID," "Enrollment Date," and "Status." The **blank template and filling rules** are like the schema; the **specific filled-out forms** are like the current data.

Similarly, in a relational database management system (RDBMS):

| Question | Schema | Data state |
|---|---|---|
| **What does it describe?** | Table names, columns, types, relationships, keys, and constraints | The actual rows/values currently stored in the tables |
| **Example** | `students(student_id, full_name)` | `('HV01', 'An')`, `('HV02', 'Bình')` |
| **When does it change?** | When design changes: adding tables/columns, changing types, constraints… | When inserting, updating, or deleting data; can change very frequently |
| **Primary impact** | Changes the data contract that programs rely on | Changes query results and business state |
| **Are there validity limits?** | Defines what is accepted | Must satisfy applicable constraints if it is a valid state |

A schema is usually more stable than live data, yet **not immutable**. The data state can change continuously, yet **cannot change arbitrarily**: values must still obey the schema and business rules.

### Distinguishing Three More Terms

- **Data model:** the system of concepts used to represent data. For instance, the relational model is based on relations composed of tuples and attributes.
- **Schema:** a concrete design built under the chosen model. For instance, `students(student_id, full_name)` and primary key `student_id`.
- **Database Management System (DBMS):** software that stores and processes data according to the schema, such as PostgreSQL, MySQL, SQLite.

The word "schema" in PostgreSQL also refers to a **namespace**, such as `public`, containing SQL objects. In this lesson, "database schema" means the **logical description of structure and constraints**, broader than the name of a namespace.

## 2. Relation Schema

In relational theory, a **relation schema** defines the name of a single relation along with its **attributes** and the **domains** each attribute can take. When implemented in SQL, it is typically expressed as table structure, column types, and constraints.

Example:

```text
STUDENTS(student_id, full_name)
COURSES(course_id, title)
ENROLLMENTS(student_id, course_id, enrolled_at, status, progress_pct)
```

The notation `STUDENTS(student_id, full_name)` states the structure of **one relation**. It does not tell us how many students exist or who they are. We also need to specify value types/domains and validity conditions:

| Relation | Attribute | Example domain/constraint |
|---|---|---|
| `STUDENTS` | `student_id` | Student ID, required and unique |
| `STUDENTS` | `full_name` | Text, required |
| `COURSES` | `course_id` | Course ID, required and unique |
| `COURSES` | `title` | Text, required |
| `ENROLLMENTS` | `student_id`, `course_id` | Unique ID pair; references existing student and course |
| `ENROLLMENTS` | `progress_pct` | Integer from 0 to 100 |
| `ENROLLMENTS` | `status` | One of `ACTIVE`, `COMPLETED`, or `CANCELLED` |

These attributes carry **business semantics**. For instance, `progress_pct = 60` means 60% progress, not 60 study hours. If the system redefines "progress" from percentage of lessons completed to percentage of watch time, the meaning of the data has changed even though the SQL type remains an integer.

### Degree and Cardinality of a Relation

Two properties are commonly described in relational theory:

- **Degree/arity:** the number of attributes of a relation. `STUDENTS(student_id, full_name)` has degree **2**.
- **Cardinality:** the number of tuples currently present in an instance of the relation. If the `students` table currently holds two students, the cardinality at that time is **2**.

In introductory lessons, you can think of an **attribute** as corresponding to a **column**, and a **tuple** as corresponding to a **row**. However, a theoretical relation is a **set of tuples**, with no natural row order and no two completely identical tuples. Practical SQL uses **multiset (bag) semantics** in many query operations and can produce duplicate rows unless `DISTINCT` is used. `NULL` values and SQL specifics also make implementations differ slightly from the pure mathematical model.

**Note:** do not mistake the number of rows returned by a `SELECT` statement for the "degree" of a relation. The row count is the cardinality of the **result**; the column count is the degree of that result.

## 3. Relation Instance and Database State

A **relation instance** is the set of tuples belonging to **one relation** at the time under consideration. We can denote `r_t(R)` as the instance of the relation with schema `R` at time `t`.

A **database instance/state** is broader: it is the collection of instances of **all relations** in the database at time `t`. If the system has three relations `STUDENTS`, `COURSES`, and `ENROLLMENTS`, the state consists of the data in all three, together with the linking conditions between them.

Example:

- `R_students` is the relation schema `STUDENTS(student_id, full_name)`.
- `r_t(R_students)` holds the students stored at time `t`.
- `DB_t = {r_t(STUDENTS), r_t(COURSES), r_t(ENROLLMENTS)}` is a simplified notation for a **database state**.

That is the **logical state**. The DBMS also manages indexes, storage pages, transaction logs, and various operational metadata; they do not become business rows of the three tables merely by existing at that time.

### State Can Change While Schema Remains Unchanged

```mermaid
flowchart TB
    S["Stable schema: STUDENTS, COURSES, ENROLLMENTS + constraints"]
    S --> T0["State t0: HV01 studying KH10 (40%)"]
    S --> T1["State t1: HV01 studying KH10 (60%), added KH20"]
    T0 -->|"Valid UPDATE and INSERT"| T1
```

Each state is a **conceptual snapshot** of the data at an observation point. Two states can differ in row count, column values, or both. They still conform to **the same schema** if no design change occurred between the two points in time.

## 4. Complete SQL Example: Schema Stays Fixed, Data Evolves

We will create an illustrative database for a learning platform. The example uses PostgreSQL-compatible syntax with three tables: `students`, `courses`, and `enrollments`.

### 4.1. Declaring the Schema with DDL

**DDL (Data Definition Language)** is the group of statements that define or alter data structures, commonly including `CREATE TABLE`, `ALTER TABLE`, and `DROP TABLE`.

```sql
CREATE TABLE students (
    student_id VARCHAR(10) PRIMARY KEY,
    full_name  VARCHAR(100) NOT NULL
);

CREATE TABLE courses (
    course_id VARCHAR(10) PRIMARY KEY,
    title     VARCHAR(150) NOT NULL
);

CREATE TABLE enrollments (
    student_id   VARCHAR(10) NOT NULL
                 REFERENCES students(student_id),
    course_id    VARCHAR(10) NOT NULL
                 REFERENCES courses(course_id),
    enrolled_at  DATE NOT NULL,
    status       VARCHAR(20) NOT NULL
                 CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED')),
    progress_pct SMALLINT NOT NULL DEFAULT 0
                 CHECK (progress_pct BETWEEN 0 AND 100),
    PRIMARY KEY (student_id, course_id)
);
```

Meaning of the components:

- `PRIMARY KEY` requires the key to distinguish rows and forbids `NULL` values.
- `REFERENCES` creates a **foreign key**, requiring the ID pair in an enrollment to reference an existing student and course.
- `NOT NULL` requires the field to have a value.
- `CHECK` restricts status and progress.
- The composite primary key `(student_id, course_id)` expresses **one enrollment record per student–course pair** in the current model.

`CREATE TABLE` builds the **structure**. Before any insert statements run, the three newly created tables may all be empty: the schema exists while the cardinality of each relation is 0.

### 4.2. Inserting Data to Form Initial State t0

**DML (Data Manipulation Language)** is the group of statements that affect data contents, typically `INSERT`, `UPDATE`, and `DELETE`. In common classifications, `SELECT` belongs to data querying operations (sometimes referred to separately as DQL).

Run the following statements after creating the tables:

```sql
INSERT INTO students (student_id, full_name)
VALUES ('HV01', 'An'), ('HV02', 'Bình');

INSERT INTO courses (course_id, title)
VALUES ('KH10', 'SQL cơ bản'),
       ('KH20', 'Nhập môn cơ sở dữ liệu');

INSERT INTO enrollments
    (student_id, course_id, enrolled_at, status, progress_pct)
VALUES
    ('HV01', 'KH10', DATE '2026-12-10', 'ACTIVE', 40),
    ('HV02', 'KH10', DATE '2026-12-10', 'COMPLETED', 100);
```

At **t0**, the contents of the tables are:

**Relation `students`**

| student_id | full_name |
|---|---|
| HV01 | An |
| HV02 | Bình |

**Relation `courses`**

| course_id | title |
|---|---|
| KH10 | SQL cơ bản |
| KH20 | Nhập môn cơ sở dữ liệu |

**Relation `enrollments`**

| student_id | course_id | enrolled_at | status | progress_pct |
|---|---|---|---|---:|
| HV01 | KH10 | 2026-12-10 | ACTIVE | 40 |
| HV02 | KH10 | 2026-12-10 | COMPLETED | 100 |

The three tables have a total of six data rows, but **do not treat six rows as the cardinality of a single relation**: the individual cardinalities of `students`, `courses`, and `enrollments` are **2, 2, and 2**, respectively.

With this sample data, we can say:

- **`ENROLLMENTS` relation schema:** still consists of five attributes and the declared constraints.
- **`ENROLLMENTS` instance at t0:** has exactly **two** enrollment rows as shown above.
- **Entire database state at t0:** consists of all three corresponding instances, not `enrollments` alone.

### 4.3. Modifying Data to Produce State t1

Suppose An raises progress in course `KH10` from 40% to 60% and also enrolls in course `KH20`. We can combine both changes into one transaction:

```sql
BEGIN;

UPDATE enrollments
SET progress_pct = 60
WHERE student_id = 'HV01' AND course_id = 'KH10';

INSERT INTO enrollments
    (student_id, course_id, enrolled_at, status, progress_pct)
VALUES
    ('HV01', 'KH20', DATE '2026-12-12', 'ACTIVE', 0);

COMMIT;
```

After the transaction **commits successfully**, state `t1` of `enrollments` is:

| student_id | course_id | enrolled_at | status | progress_pct |
|---|---|---|---|---:|
| HV01 | KH10 | 2026-12-10 | ACTIVE | 60 |
| HV01 | KH20 | 2026-12-12 | ACTIVE | 0 |
| HV02 | KH10 | 2026-12-10 | COMPLETED | 100 |

Outcome:

- The schema is **unchanged**: still three tables, same column names, types, and constraints.
- The data **changed**: one progress value went from 40 to 60, and one new enrollment row was added.
- The cardinality of `enrollments` grew from **2 to 3**; `students` and `courses` still have **2 rows** each.
- Every enrollment record still validly references a student and a course; progress remains within the valid range.

### 4.4. Querying to Observe State

```sql
SELECT
    student_id,
    course_id,
    status,
    progress_pct
FROM enrollments
WHERE student_id = 'HV01'
ORDER BY course_id;
```

In state `t1` just described, the result is:

| student_id | course_id | status | progress_pct |
|---|---|---|---:|
| HV01 | KH10 | ACTIVE | 60 |
| HV01 | KH20 | ACTIVE | 0 |

If run at `t0`, the result has only course `KH10` with progress 40. **The same SQL query and the same schema can return different results over time**.

A query result is **a derived set/multiset** computed from the current state. It does not necessarily equate to the entire state of the table or database: here `WHERE` selects only `HV01`'s enrollments and `SELECT` takes only four of the five columns.

## 5. When Does the Schema Change?

Up to this point, every change has been a **data change**. Now suppose the product team wants to store the **completion date** of each enrollment. The `enrollments` structure needs a new field.

```sql
ALTER TABLE enrollments
ADD COLUMN completed_at DATE;
```

This is a **schema change**: the `enrollments` table now has **six attributes** instead of five. Existing rows remain, now with the added `completed_at` column, initially `NULL` if no completion data has been assigned; applications reading the new field must understand what `NULL` means.

Then the completion date can be recorded for an enrollment:

```sql
UPDATE enrollments
SET completed_at = DATE '2026-12-12'
WHERE student_id = 'HV02'
  AND course_id = 'KH10';
```

Order of operations:

1. `ALTER TABLE` **changes the schema** to allow storing the new information.
2. `UPDATE` **changes the data** of a record under the extended schema.

Adding a column is just a simple example. Changing a data type, splitting one table into two, adding a foreign key, or modifying constraints may require **migrating and validating existing data**. In practice, a DDL operation can also cause existing data to receive default values, undergo format conversion, or be rejected if existing data fails to meet a new constraint. Therefore, "DDL changes structure, DML changes data" is a **distinction of primary intent**, not a guarantee that DDL never affects data.

### Comparison Table of DDL, DML, and Queries

| Activity | SQL example | What changes |
|---|---|---|
| Create table | `CREATE TABLE` | Schema |
| Add column | `ALTER TABLE ... ADD COLUMN` | Schema; may affect reading/existing data |
| Insert enrollment | `INSERT` | Data state |
| Update progress | `UPDATE` | Data state |
| Delete a row | `DELETE` | Data state |
| Read data | `SELECT` | Observes results from the state visible to the transaction |
| Add index | `CREATE INDEX` | Physical access structure/metadata, typically leaves logical rows and columns unchanged |

**Adding an index** is not adding a business column. A query can receive the exact same result before and after creating an index, even though execution plan, storage footprint, and update costs differ.

## 6. How Does a Schema Define a Valid State?

A data state is called a **valid/consistent state** when its values satisfy the active constraints. Common constraints in the relational model include:

| Constraint | Meaning | Example in this lesson |
|---|---|---|
| **Domain/data type** | Values must belong to the declared type | `progress_pct` is `SMALLINT` |
| **NOT NULL** | Column must have a value | `full_name` cannot be `NULL` |
| **Primary key** | Every row has a unique, non-`NULL` identifier | `students.student_id` |
| **Foreign key** | Linking values must reference validly | `enrollments.course_id` references `courses` |
| **UNIQUE** | Required value combinations are unique | Student–course pair in `enrollments` is protected by composite primary key |
| **CHECK** | Values must satisfy a condition | Progress from 0 to 100 |
| **Additional business rules** | Enforce conditions beyond simple constraints | Does `COMPLETED` really equate to 100% progress? |

### Examples of Invalid States

The statements below are **standalone examples**; do not run them sequentially expecting success. Under the declared schema, each statement will be rejected unless rules or related data change.

```sql
-- Course KH99 does not exist:
INSERT INTO enrollments
    (student_id, course_id, enrolled_at, status, progress_pct)
VALUES
    ('HV01', 'KH99', DATE '2026-12-12', 'ACTIVE', 0);

-- Progress outside 0..100:
UPDATE enrollments
SET progress_pct = 150
WHERE student_id = 'HV01' AND course_id = 'KH10';

-- Pair HV01-KH10 already exists:
INSERT INTO enrollments
    (student_id, course_id, enrolled_at, status, progress_pct)
VALUES
    ('HV01', 'KH10', DATE '2026-12-13', 'ACTIVE', 0);
```

These cases violate the **foreign key**, **CHECK**, and **composite primary key**, respectively. If a statement fails inside a transaction, how the transaction is handled and recovered depends on the DBMS; for instance, PostgreSQL requires handling a transaction that has entered an error state (usually via `ROLLBACK`) before continuing normally.

Note two limitations:

1. **DBMS constraints only check what is declared.** The current schema allows `status = 'COMPLETED'` and `progress_pct = 20`, because no rule links those two fields together. If business rules forbid this, add an appropriate condition or enforce it in the application/transaction.
2. **Some constraints can be deferred until the end of a transaction** in DBMSs that support it. Thus, when referring to a valid state, we are usually considering the state observed under the corresponding consistency rules and constraint-checking timing.

### Cross-Table Constraints Matter More Than Single-Row Checks

Suppose we want to delete `courses.KH10`, while `enrollments` records still reference that course. With PostgreSQL's default foreign key behavior, the delete will be rejected if dependent rows still exist. This protects the state **of the entire database**, not just the `courses` table.

If business logic wants cascading deletes, preserving history, or marking inactive, that must be explicitly decided in the design. Never automatically apply `ON DELETE CASCADE` merely because deleting becomes convenient.

## 7. What Does "At a Point in Time" Mean Under Concurrent Transactions?

In the sequential example above, `t0` and `t1` are easy to picture. But real systems can have multiple connections reading and updating simultaneously. What does someone querying see while someone else's transaction is in progress?

**The answer depends on the DBMS concurrency control mechanism and isolation level.** In DBMSs using Multi-Version Concurrency Control (MVCC), a `SELECT` statement can read a **consistent snapshot** of record versions visible to the transaction; it does not necessarily read every change happening on the server at that instant.

### Example: Reader and Updater

- **Transaction A** starts changing `HV01/KH10` from 40 to 60, **not yet committed**.
- **Transaction B** runs a `SELECT` checking progress.
- Later, Transaction A **commits**, and B runs `SELECT` again.

In PostgreSQL under the default **READ COMMITTED** level:

- Each read query gets its own snapshot as of the start of the statement.
- A standard `SELECT` does not see **uncommitted** updates from another transaction.
- Two consecutive `SELECT` statements in the same transaction can see **two different results** if another transaction committed in between.

Therefore, "state at a point in time" in an actual observation cannot simply be understood as **all rows sitting on disk at exact clock time X**. You must know **which transaction, which statement, and which visibility rules** apply.

### When a Stable Snapshot Is Needed Across Multiple Reads

In PostgreSQL, an example of running a report inside a `REPEATABLE READ` transaction is:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ;

SELECT COUNT(*) AS so_luot_dang_ky
FROM enrollments;

SELECT status, COUNT(*) AS so_luot
FROM enrollments
GROUP BY status;

COMMIT;
```

Reads inside this transaction typically observe the same snapshot of data committed by other transactions (while still seeing changes made by the transaction itself). This is advantageous when **two aggregations must correspond to the same observed state**. Exact rules vary across DBMSs and isolation levels; never assume every database uses identical read semantics.

**Transactions** support atomicity and consistency under applicable conditions. In the Section 4 example of updating progress and adding an enrollment, if both operations must succeed as one business unit, `BEGIN ... COMMIT` prevents exposing a half-updated state if an error occurs. However, application logic must still handle exceptions, conflicts, and retry strategies.

### Current State, Snapshot, and Backup

| Concept | Content |
|---|---|
| **Database state** | Data of the relations at a given point in time, in the logical model |
| **Query/transaction snapshot** | Set of data versions a query/transaction is permitted to see under isolation rules |
| **Backup** | Data and necessary information saved to restore to an identifiable point; typically must combine data, metadata, and appropriate logs |
| **Audit/event log** | Sequence of changes or events recorded for traceability, if the system is designed to store history |

Not every database automatically keeps **all past states** available to query at any time. If auditing or point-in-time reconstruction is needed, you must design appropriate history, backups, or versioning mechanisms; do not confuse querying a current table with possessing its entire history.

## 8. Schema and State in Views, Indexes, and Data Warehouses

### A View Has a Schema; Observed Results Can Change

Example of creating a **view** reading active enrollments:

```sql
CREATE VIEW active_enrollments AS
SELECT student_id, course_id, progress_pct
FROM enrollments
WHERE status = 'ACTIVE';
```

A view definition describes **how to produce a result set**. A standard view in PostgreSQL **does not store fixed result rows on its own**; querying the view later typically reflects the state of the underlying tables visible to the transaction.

At `t0`, the view has one row for `HV01/KH10` with progress 40. At `t1`, the view has two rows for `HV01`, progress 60 and 0. **The view definition did not change, yet the query result of the view changed.**

A **materialized view** is a different case: it stores the result data as of its refresh time, so it may not reflect the latest changes in source tables. You must understand its refresh schedule before treating its output as current state.

### Indexes Do Not Alter Business Data Meaning

Creating an index, for example:

```sql
CREATE INDEX idx_enrollments_status
ON enrollments (status);
```

can help queries filtering by status depending on data size and distribution. An index is an access structure managed by the DBMS. It **does not increase the number of enrollments, change `ACTIVE` to `COMPLETED`, or alter the meaning of the relation schema**.

### Data Warehouses May Hold Periodically Snapshotted States

Transactional systems typically store **the current state needed for business operations**. Analytical data warehouses may store event tables, dimension tables, and **daily/monthly snapshots**. In that case, clearly define:

- The data extraction cutoff and load time.
- Whether "active students" means **unique individuals** or **enrollment records**.
- Whether reports reflect **current state**, **end-of-day snapshot state**, or **change history**.
- How late-arriving data or post-period adjustments are handled.

**A syntactically valid query is not enough to produce accurate information** if the analyst does not know which state was used as the source.

## 9. Why Does Distinguishing Schema from State Matter in Practice?

### In Application Development

An API might commit to returning fields `student_id`, `course_id`, `status`, `progress_pct`. As enrollments grow, **data changes**, yet the application keeps reading against the same contract. When renaming a column or changing how progress is represented, **the schema contract changes** and may require updating application code or providing a compatibility interface.

### In Design and Normalization

A schema repeating course titles across thousands of enrollment rows is prone to update anomalies. Normalization can split out a separate `courses` table; this is a **structural change decision**, typically accompanied by migrating existing state data to the new structure.

### In Software Testing

There are at least two distinct test groups:

| Schema checks | State and operational checks |
|---|---|
| Are all tables, columns, and types present? | Does the sample dataset accurately reflect business rules? |
| Are keys and constraints correct? | Do inserts, updates, and deletes produce valid states? |
| Are schema changes application-compatible? | Do two concurrent transactions cause lost updates or duplicate enrollments? |
| Do indexes match query patterns? | Do queries return results matching the visible state? |

### In Deploying Schema Changes

A safe approach is often **expand → migrate data/application → contract**:

1. Add new structures in a backward-compatible form when possible.
2. Migrate old data and verify record counts, keys, values, and relationships.
3. Switch application read/write paths, protecting transactions occurring during the transition.
4. Drop old structures only when no dependencies remain, and after verifying backup/restore capabilities and business outcomes.

When merely updating ordinary data state, this entire schema-change workflow is unnecessary. Even so, transactions, access permissions, validity, and change history must still be controlled as required.

## 10. Common Confusions

| Wrong or incomplete statement | More accurate understanding |
|---|---|
| "The schema is all the rows in a table." | The schema describes **structure and rules**; rows are the **data instance**. |
| "Adding a student changes the schema." | If tables and rules remain unchanged, `INSERT` only creates a **new data state**. |
| "Every table always has a fixed number of columns and rows." | Column count depends on the active schema; row count changes as data is added/deleted. |
| "If a schema has foreign keys, all updates are valid." | Foreign keys protect only certain referential conditions; there are also types, keys, CHECKs, and other business rules. |
| "Running the same SELECT twice must yield the same result." | Results can differ if the state observed by each query has changed. |
| "Counting SELECT rows measures the entire database size." | Results may be filtered, joined, or aggregated; they do not represent every row in the whole database. |
| "READ COMMITTED keeps the same snapshot throughout a transaction." | In PostgreSQL, each statement under READ COMMITTED can observe a different snapshot. |
| "CREATE INDEX creates extra business data." | An index is an access-support structure, usually leaving logical rows, columns, and business content unchanged. |
| "Once a view is created, displayed data never changes." | Standard views reflect underlying table states when queried; materialized views have their own refresh mechanism. |
| "Having current data means you can inspect any past day's state." | Tracing past states requires history mechanisms, snapshots, backups, or appropriate temporal storage design. |

## 11. Self-Check

**Question 1.** Consider `STUDENTS(student_id, full_name)`. If there are 1,200 rows, what are the degree and cardinality of the current instance?

**Question 2.** When `HV01` progresses from 40 to 60, does the schema or the data state change? Why?

**Question 3.** Give at least three examples of operations that change a relation schema.

**Question 4.** At `t0`, `enrollments` has 2 rows; at `t1`, it has 3 rows. Can we conclude a new column was added to the table?

**Question 5.** Why would updating progress to 150 be rejected in the DDL example? Would `status='COMPLETED'` and `progress_pct=20` be rejected by the current schema?

**Question 6.** A report runs two `SELECT` queries inside a PostgreSQL `READ COMMITTED` transaction. Between the two statements, another user commits a new enrollment. Must the two statements necessarily see the same state?

**Question 7.** When adding the `completed_at` column, what must be considered for existing rows and programs reading the data?

**Question 8.** A view reading `ACTIVE` data returns more rows than yesterday even though its `CREATE VIEW` statement hasn't changed. Explain this phenomenon.

### Suggested Answers

1. **Degree = 2** (two attributes), **cardinality = 1,200** (number of tuples at the observed time).
2. **The data state** changes, because columns, types, keys, and constraints stay intact; only the progress value of one row changes.
3. Examples: `CREATE TABLE`, `ALTER TABLE ... ADD COLUMN`, adding/dropping key constraints, changing column types, `DROP TABLE`. Some changes require data migration.
4. **No.** Changing row counts is a change in instance cardinality, not a change in attribute count.
5. `150` violates `CHECK (progress_pct BETWEEN 0 AND 100)`. The pair `COMPLETED` and `20` **is not yet prohibited** by the DDL, because there is no constraint linking the two fields.
6. **Not necessarily.** In PostgreSQL, READ COMMITTED uses per-statement snapshots; the second query can see the newly committed row.
7. Existing rows may receive `NULL` if no completion date is populated; queries and applications must handle this field, test, and backfill/migrate data if new constraints are needed.
8. **View results** depend on the state of the underlying relations at query time. Adding `ACTIVE` enrollments increases the result even though the view definition is unchanged.

## Key Takeaways

- A **relation schema** defines the relation name, attributes, domains, and constraints; a **relation instance** is the actual tuples at a point in time.
- A **database schema** describes the structure and relationships of the entire database; a **database state** is the actual data in the relations at the time under consideration.
- **DDL** primarily changes structure; **DML** changes content. The practical impact of a schema change may require data conversion.
- **Constraints** help distinguish valid states from invalid states, though they only enforce conditions that have been properly designed or declared.
- Under concurrent transactions, determine the **time and observation method** (snapshot, isolation) before claiming a query reflects the "current state."
- Clearly separating **schema**, **state**, and **history** helps design tables, write SQL, test concurrency, and build reliable reports.
