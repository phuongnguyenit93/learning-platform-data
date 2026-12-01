# Database, Catalog, Schema, and Namespaces

When opening an SQL practice tool, you often have to choose a **server**, a **database**, and sometimes a **schema** before writing `SELECT`. These names are not completely interchangeable. They describe organizational layers and how the database management system (DBMS) locates the exact table, view, or other object referenced by a statement.

This lesson helps you read names like `practice.students` and `training_lab.practice.students` properly, know where a statement is executing, avoid creating tables in the wrong place, and understand why the same `SELECT * FROM students` query can return different results between two sessions.

## 1. Starting from a Practice Scenario

Suppose an SQL server serves multiple study groups. Both groups have a table named `students`:

```text
DBMS Server
└── Database: training_lab
    ├── Schema: class_a
    │   └── Table: students
    └── Schema: class_b
        └── Table: students
```

If you explicitly write `class_a.students` and `class_b.students`, the DBMS knows exactly which table you want to read. If you only write `students`, the DBMS applies its **name resolution rules**: default schema, search path, active database, or user context.

That is why you must distinguish two things:

- **Data organization**: which database/schema does a table belong to?
- **Name resolution**: when SQL only specifies an unqualified name, where does the DBMS look up the object?

## 2. Four Core Concepts

### 2.1. Database

A **database** is a unit of data managed by the DBMS. Depending on the DBMS, a database may serve as a boundary for connections, administration, backups, permissions, or storage organization. Inside a database, there are typically tables, views, indexes, constraints, and supporting objects.

For example, `training_lab` is a database for practice, while `sales_prod` is the database of a sales application. These two names refer to different data environments; whether a single connection can query across both databases depends on the DBMS.

Do not assume that every schema is a separate database, or that two schemas in the same database are always isolated like two independent databases.

### 2.2. Catalog

In the **SQL standard** naming model, a *catalog* is the layer that contains schemas. Therefore, a fully qualified name is often described in the form:

```text
catalog.schema.object
   │       │      └── Table, view, or SQL object
   │       └───────── Logical name grouping
   └───────────────── Container layer for schemas in the standard model
```

In specific DBMS implementations, the word *catalog* is also used to refer to the **metadata repository**: lists of tables, columns, data types, access privileges, and so on. This easily causes confusion:

- **Catalog in a three-part name** is an identifier layer in the SQL standard model.
- **System catalog** refers to internal tables/views recording information about objects and DBMS configuration.
- In PostgreSQL, `pg_catalog` **is the name of a system schema**, not the name of the connected database.

Therefore, you cannot just see the word `catalog` and assume that every DBMS has a `CREATE CATALOG` statement or allows cross-database queries using three-part names.

### 2.3. Schema

A **schema** is an organizational and naming space for SQL objects. You can use schemas to separate objects by group, function, or access permissions:

```text
training_lab
├── practice
│   ├── students
│   └── enrollments
└── reporting
    ├── students_summary
    └── enrollments_by_month
```

In a database that supports multiple schemas, `practice.students` and `reporting.students` can be two distinct tables. Conversely, within the same schema, you cannot freely create multiple objects with conflicting names; rules for sharing names also depend on object type and DBMS.

The word *schema* also appears in the phrase **database schema** to mean the entire data structure design: tables, columns, relationships, and constraints. This is the broader sense of the word, distinct from **a named schema** such as `practice` in PostgreSQL or SQL Server.

### 2.4. Namespace

A **namespace** is the scope within which a name is resolved or must be unique according to specific rules. A schema often acts as the namespace for tables/views, though not every type of object shares the same naming scope.

For example, a column name `id` only has meaning in the context of a table or query expression. Two different tables can each have an `id` column. Similarly, `class_a.students` and `class_b.students` share the same trailing name but reside in different namespaces.

A **qualified name** includes information about the namespace, while an **unqualified name** relies on the DBMS using the current context to locate the object.

## 3. How Different DBMSs Organize Names

| DBMS | Common hierarchy | Table reference example | Key points to remember |
| --- | --- | --- | --- |
| **PostgreSQL** | Server → database → schema → object | `practice.students` | Connects to a specific database; schemas `public` and `pg_catalog` have special roles. You cannot use a three-part name to directly query another database. |
| **MySQL** | Server → database/schema → object | `training_lab.students` | The keywords `DATABASE` and `SCHEMA` are nearly synonymous when creating/selecting table containers; there is no independent schema layer inside a database like in PostgreSQL. |
| **SQL Server** | Server → database → schema → object | `TrainingLab.practice.students` | A database can have multiple schemas; `dbo` is a common schema. You may encounter four-part names when using linked servers. |
| **Oracle Database** | Database → user-owned schema → object | `PRACTICE.STUDENTS` | A schema is tied to an owning database user; creation/management differs from PostgreSQL. |
| **SQLite** | Connection → `main`, `temp`, or `ATTACH`ed database → object | `main.students` | No multi-tier schema mechanism like PostgreSQL; the prefix before the dot usually selects a database attached to the connection. |

The notations in the table are **system-specific examples**, not universal syntax across every DBMS. In particular, SQL Server's `database.schema.table` does not have the same meaning as how PostgreSQL resolves `schema.table`.

### Example: Same Idea, Different Syntax

In **MySQL**:

```sql
CREATE DATABASE IF NOT EXISTS training_lab;
USE training_lab;

CREATE TABLE students (
    student_id INT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

SELECT * FROM training_lab.students;
```

`USE training_lab` changes the default database of the current connection. In MySQL, `CREATE SCHEMA training_lab` is essentially equivalent to `CREATE DATABASE training_lab`.

In **SQL Server**, assuming the `TrainingLab` database already exists and you have the appropriate permissions:

```sql
USE TrainingLab;
GO

CREATE SCHEMA practice;
GO

CREATE TABLE practice.students (
    student_id INT IDENTITY(1,1) PRIMARY KEY,
    full_name NVARCHAR(100) NOT NULL
);

SELECT * FROM TrainingLab.practice.students;
```

`GO` is a batch separator supported by some SQL Server tools, **not a standard SQL statement**. In an application sending statements via a driver, batch submission works differently.

In **SQLite**, you can attach additional database files to a connection:

```sql
ATTACH DATABASE 'lab.sqlite' AS lab;
CREATE TABLE lab.students (student_id INTEGER PRIMARY KEY, full_name TEXT);
SELECT * FROM lab.students;
```

Here `lab` is the name of the database attached via `ATTACH`, not a PostgreSQL schema. Run this example in a practice directory because it creates or opens the `lab.sqlite` file.

## 4. Guided Practice with PostgreSQL

The commands in this section are for **PostgreSQL**. Use a test database where you have been granted `CONNECT` and `CREATE` privileges, such as `training_lab`. You can run them from `psql`, pgAdmin, or another SQL tool connected to the right database. Do not run illustrative DDL on a production database.

### Step 1: Confirm Where You Are

```sql
SELECT
    current_database() AS database_dang_dung,
    current_schema()   AS schema_hien_tai,
    current_user       AS tai_khoan_dang_dung;

SHOW search_path;
```

- `current_database()` shows the database of the current connection.
- `current_schema()` returns the current schema used when creating objects without an explicit schema; the value depends on `search_path` and existing schemas.
- `current_user` identifies the role executing statements.
- `SHOW search_path` shows the path PostgreSQL uses when resolving many object names without a schema prefix.

The value `"$user", public` is a common `search_path` configuration; it does not guarantee every object will always be found in `public`. `$user` is interpreted as the user's name if a matching schema exists and is usable.

### Step 2: Create a Schema and Table Using Qualified Names

```sql
CREATE SCHEMA IF NOT EXISTS practice;

CREATE TABLE practice.students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name  TEXT NOT NULL,
    email      TEXT UNIQUE
);

INSERT INTO practice.students (full_name, email)
VALUES
    ('An Nguyen', 'an@example.test'),
    ('Binh Tran', 'binh@example.test');

SELECT student_id, full_name, email
FROM practice.students
ORDER BY student_id;
```

`practice.students` always specifies the `students` table in the `practice` schema of the **currently connected database**. Using qualified names makes both where a table is created and where it is read explicit.

If you rerun the entire block in an environment where the table already exists, `CREATE TABLE` will report that the object already exists. For practice, run it once on a fresh test database or use a new name/schema.

### Step 3: Inspect the Table List via Metadata

```sql
SELECT table_catalog, table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_schema = 'practice'
ORDER BY table_name;
```

`information_schema` is a set of SQL-standard-based metadata views supported by many DBMSs, although completeness and object visibility vary. In PostgreSQL, the query above lets you inspect:

- `table_catalog`: the name of the database containing the table on the current connection;
- `table_schema`: the schema owning the table, here `practice`;
- `table_name`: the table name, here `students`.

Metadata listings can be affected by access permissions. Not seeing a table in `information_schema` is not enough by itself to conclude the table does not exist.

PostgreSQL also has internal catalogs such as `pg_catalog.pg_class` and `pg_catalog.pg_namespace`. These serve PostgreSQL-specific details; when you want portable SQL examples across systems, prefer `information_schema` where the DBMS supports it.

## 5. How Are Unqualified Names Resolved?

Consider two PostgreSQL statements:

```sql
SELECT * FROM practice.students; -- explicit schema
SELECT * FROM students;          -- unqualified name, requires resolution
```

In the first statement, `practice.students` explicitly identifies the intended table. In the second statement, PostgreSQL uses `search_path` to look up an object named `students` in order. If no matching object exists in the searchable schemas, the statement may fail with `relation "students" does not exist`.

You can set `search_path` for the **current connection session**:

```sql
SET search_path TO practice, public;

SELECT current_schema();
SELECT * FROM students;

RESET search_path;
```

If the `practice` schema exists and is accessible, `students` will be found there before `public`. `RESET search_path` restores the session setting to its configured default, which is not necessarily always `public`.

PostgreSQL also has rules for searching the `pg_catalog` system schema and temporary schemas; therefore, you should not interpret `search_path` as simple string concatenation. Especially when writing SQL run under multiple accounts or across multiple schemas, using `schema.table` usually makes statements more predictable.

In **SQL Server**, unqualified names are typically resolved using the user's default schema and SQL Server fallback rules, commonly involving `dbo`. In **MySQL**, `USE training_lab` changes the default database for unprefixed table names. Do not apply PostgreSQL's `search_path` rules verbatim to these two systems.

## 6. Two Schemas Can Contain Tables with the Same Name

The following example is specific to PostgreSQL. Run it once in a test database where you have permission to create schemas:

```sql
CREATE SCHEMA lab_a;
CREATE SCHEMA lab_b;

CREATE TABLE lab_a.items (
    id    INTEGER PRIMARY KEY,
    label TEXT NOT NULL
);

CREATE TABLE lab_b.items (
    id    INTEGER PRIMARY KEY,
    label TEXT NOT NULL
);

INSERT INTO lab_a.items (id, label) VALUES (1, 'Data A');
INSERT INTO lab_b.items (id, label) VALUES (1, 'Data B');

SELECT * FROM lab_a.items; -- id = 1, label = 'Data A'
SELECT * FROM lab_b.items; -- id = 1, label = 'Data B'
```

Now swap the search order:

```sql
SET search_path TO lab_b, lab_a;
SELECT * FROM items;       -- reads lab_b.items

SET search_path TO lab_a, lab_b;
SELECT * FROM items;       -- reads lab_a.items

RESET search_path;
```

The two tables are completely independent even though both share the unqualified name `items`. The result changes **because of the name resolution context**, not because the data inside the tables changed. This experiment also shows that an SQL statement without a schema prefix can depend on session configuration.

## 7. Naming Rules: Case Sensitivity, Quotes, and Qualified Names

Table/column/schema names are called **identifiers**; data strings are called **string literals**. These two use quotation marks with different meanings:

```sql
-- PostgreSQL
SELECT full_name FROM practice.students WHERE full_name = 'An Nguyen';
--     ^^^^^^^^^ column     ^^^^^^^^^^^^^^^ table          ^^^^^^^^^^^ data
```

By default, PostgreSQL folds **unquoted identifiers** to lowercase. For example, `Students`, `STUDENTS`, and `students` are all interpreted as `students` unless enclosed in double quotes. However:

```sql
CREATE TABLE practice."Students" (id INTEGER);

SELECT * FROM practice."Students"; -- exact name with uppercase S
SELECT * FROM practice.students;   -- a different name
```

Case-sensitivity rules vary across DBMSs: MySQL also depends on the operating system and table-name configuration, SQL Server usually depends on collation; MySQL commonly uses backticks (`` `name` ``), SQL Server can use `[name]`, while SQL-standard quoted identifiers use double quotes. **Do not assume that quoting styles or casing rules from one system work identically in another.**

In practice exercises, the clearest and least error-prone convention is lowercase `snake_case`, such as `practice.enrollment_records`; avoid spaces and SQL keywords like `order`, `user`, and `select` unless truly necessary.

## 8. How Do Schemas Relate to Permissions?

A schema does more than organize names; it is also a scope for managing permissions. In PostgreSQL, an account may be able to connect to a database yet still lack permission to use a schema or read tables inside it.

Illustrative example for an administrator/object owner, assuming the role `learner` already exists:

```sql
GRANT USAGE ON SCHEMA practice TO learner;
GRANT SELECT ON ALL TABLES IN SCHEMA practice TO learner;
```

The two statements have different purposes:

1. `USAGE ON SCHEMA` allows the role to resolve and reference objects inside the schema subject to relevant object privileges.
2. `SELECT ON ALL TABLES IN SCHEMA` grants read permission on eligible tables/views **currently existing** in the schema at the time of granting; it does not automatically grant permission on future tables.

Database connection privileges (`CONNECT`), object creation privileges (`CREATE`), schema privileges, and table privileges are separate layers to examine. Being able to see a table name does not imply permission to `SELECT`, `INSERT`, or `DROP` that table.

In real applications, avoid letting important object names depend on a `search_path` that an untrusted account could alter. When accessing objects across multiple schemas or using high-privilege accounts, qualify schemas explicitly and grant only the required permissions.

## 9. Common Errors in Practice Environments

| Symptom | Possible cause | How to check or resolve |
| --- | --- | --- |
| `relation "students" does not exist` in PostgreSQL | Connected to the wrong database/schema; `search_path` does not include the target schema; identifier was quoted with different casing | Check `current_database()`, `SHOW search_path`, try `practice.students`, and inspect metadata |
| `students` table exists, yet `SELECT` returns unexpected data | Two schemas have tables with the same name, and the unqualified name resolved to the other table | Specify `schema.students` explicitly; check the default schema or `search_path` order |
| `permission denied for schema practice` | Role lacks permission to use the schema | Check the active login role and `USAGE` privilege on the schema |
| Can access the schema, but cannot read tables | Missing table-level privileges | Check `SELECT` on the specific object, not just `USAGE` on the schema |
| Query `other_db.practice.students` cannot read another database in PostgreSQL | PostgreSQL does not support this direct cross-database reference syntax | Connect to the right database; if data from another database is truly needed, study mechanisms like `postgres_fdw` and proper permissions |
| `USE training_lab` fails in PostgreSQL | Using MySQL/SQL Server's database-switching command | Open a new connection to the desired database; in `psql`, use the client command `\connect training_lab` (client command, not SQL) |
| `CREATE SCHEMA` does not behave in MySQL like the PostgreSQL example | MySQL treats database and schema as nearly synonymous | Use `CREATE DATABASE`/`USE` and `database.table` naming |

## 10. Self-Practice Exercises

Complete these in PostgreSQL using a practice database. No real data is needed.

**Exercise 1 — Identify context.** Run `SELECT current_database(), current_schema(), current_user;` and then `SHOW search_path;`. Note which value is the database name, which is the schema name, and which is the search configuration.

**Exercise 2 — Read multi-part names.** Given `training_lab.practice.students`, identify the expected role of each part if it follows SQL Server's `database.schema.table` model. Explain why you cannot simply use that same syntax to query the `training_lab` database from another PostgreSQL database.

**Exercise 3 — Verify namespaces.** Run the `lab_a.items` and `lab_b.items` example from section 6. Before running each `SELECT * FROM items`, predict which table will be read. Then run both qualified queries to compare.

**Exercise 4 — Find tables via metadata.** Use `information_schema.tables` to list tables in schema `lab_a`; replace `lab_a` with `lab_b`. Compare `table_catalog`, `table_schema`, and `table_name`.

**Exercise 5 — Explain an error.** A peer sees `practice.students` in a database management tool, yet `SELECT * FROM students` reports that it does not exist. List at least three things to check before concluding the table was deleted.

### Reference Hints

- **Exercise 2:** `training_lab` is the database, `practice` is the schema, and `students` is the table in SQL Server terminology. PostgreSQL requires connecting to the target database; a three-part name does not grant cross-database querying.
- **Exercise 3:** When `search_path` starts with `lab_b`, the unqualified name selects `lab_b.items`; when it starts with `lab_a`, it selects `lab_a.items`. Qualified names do not change targets because of this ordering.
- **Exercise 4:** Two rows can share `table_name = 'items'` while differing in `table_schema`; `table_catalog` remains the current test database.
- **Exercise 5:** Check the connected database, the schema/search path, identifier casing and quoting, as well as access permissions and metadata visibility.

Whenever you enter a new SQL environment, build the habit of verifying **active DBMS → connected database → default schema or database → name resolution rules** before creating or modifying data. This habit alone prevents many wrong-table, wrong-environment, and permission errors during practice.
