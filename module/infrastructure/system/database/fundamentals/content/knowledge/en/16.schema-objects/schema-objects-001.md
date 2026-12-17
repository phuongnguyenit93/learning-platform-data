# Database, catalog, and schema: naming organization and DBMS differences

> **Chapter:** Schema Objects  
> **Module:** DATABASE_FUNDAMENTALS

A development team managing an online learning platform has the tables `students`, `courses`, and `enrollments`. When adding a reporting system, they want an object also named `students` that exposes only a few columns. Can the two objects coexist? What does the name `learning.academy.students` mean? Are `database`, `catalog`, and `schema` three different names for the same thing?

The answer depends on the **database management system (DBMS)**. In some systems, a `schema` is a namespace located **inside a database**. In others, `CREATE SCHEMA` is nearly synonymous with `CREATE DATABASE`. The term **catalog** can refer either to a **SQL naming hierarchy level** or to **system metadata tables**, depending on the context.

This lesson helps you understand **SQL object naming scopes**, avoid confusing a logical schema with a namespace, and read table names accurately when working with PostgreSQL, MySQL, SQL Server, Oracle Database, or SQLite. This knowledge connects directly to table organization, keys and constraints, SQL fundamentals, concurrency, indexing, authorization, and data integration in the **DATABASE_FUNDAMENTALS** module.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **database**, **catalog**, and **schema** conceptually and across common DBMSs.
2. Explain how object names are resolved by **namespace** and why objects with the same name can exist in different scopes.
3. Create multiple schemas in a PostgreSQL database; create tables, foreign keys, and views using **fully qualified names**.
4. Use `current_database()`, `current_schema()`, `search_path`, and `information_schema` to identify which object is being accessed.
5. Recognize differences in naming conventions across **PostgreSQL**, **MySQL**, **SQL Server**, **Oracle Database**, and **SQLite**.
6. Explain why a schema is an **organization and authorization tool**, but does not by itself replace data isolation, security, or physical design.
7. Choose a naming strategy and namespace layout suitable for applications, reporting, and schema evolution.

## 1. Three Concepts to Keep Separate

### 1.1. Database: the data scope managed by a DBMS

A **database** is typically a collection of stored objects and data managed by a DBMS within a defined scope. A database can contain tables, views, indexes, and many other objects; details regarding transaction scope, permissions, and access methods depend on the product.

Example on PostgreSQL:

```text
PostgreSQL server / cluster
├── learning_db
│   ├── academy schema
│   └── reporting schema
└── maintenance_db
```

`learning_db` and `maintenance_db` are two databases within the same **PostgreSQL cluster** (a single installation cluster with shared resources such as cluster-wide roles). Each database has its own schemas.

**Note:** In PostgreSQL, a connection works with **one database at a time**. Standard SQL queries cannot directly join tables across two PostgreSQL databases by writing `other_db.schema.table`; cross-database access requires a separate mechanism or a different connection.

### 1.2. Schema: a namespace and group of objects

In many relational systems, a **schema** is a **namespace**: a container for table names, views, functions, and other objects.

Example within the same `learning_db`:

```text
academy.students
academy.courses
academy.enrollments

reporting.students
reporting.student_courses
```

The two objects `academy.students` and `reporting.students` can coexist because their **qualified names differ**. However, that does not mean they are the same table, hold the same data, or synchronize automatically.

A schema also commonly serves as an **organizational and authorization boundary**: a development team can let an analytics service read views in `reporting` without granting full privileges on operational tables in `academy`.

### 1.3. Catalog: a term with multiple meanings

In the **SQL standard identifier model**, an object can be described using the structure:

```text
catalog.schema.object
```

Here, **catalog** is an organizational level above schema. However, not every DBMS allows typing that exact three-part structure when accessing a table.

Additionally, the term **system catalog** usually refers to the set of metadata managed by the DBMS, such as tables describing tables, columns, keys, data types, or owners. In PostgreSQL, the `pg_catalog` schema is where many system metadata objects reside.

**Distinguishing the two usages:**

| Term | Meaning | Example |
|---|---|---|
| **Catalog in SQL naming** | Naming scope above schema in the hierarchical model | The `table_catalog` column of `information_schema.tables` |
| **System catalog / metadata catalog** | Tables/views describing structures and objects managed by the DBMS | `pg_catalog.pg_class`, `pg_catalog.pg_namespace` in PostgreSQL |
| **Schema named `pg_catalog`** | A schema **named `pg_catalog`** containing many system objects | `pg_catalog.pg_namespace` |

Therefore, seeing the word `catalog` alone is not enough to infer whether it refers to **another database** or **a metadata management system**.

## 2. Naming Hierarchy and Logical Model

A general way to view this, **following multi-level SQL notation**, is:

```mermaid
flowchart TD
    C["Catalog / catalog scope"]
    C --> S1["Schema academy"]
    C --> S2["Schema reporting"]
    S1 --> T1["students: table"]
    S1 --> T2["courses: table"]
    S1 --> T3["enrollments: table"]
    S2 --> V1["students: view"]
    S2 --> V2["student_courses: view"]
```

The diagram above is a **naming organization model**; it does not claim that every DBMS implements an exact three-level syntax in `SELECT` statements.

### Different layers not to confuse

| Layer | Question asked | Example |
|---|---|---|
| **Server / instance / cluster** | Which databases does a DBMS process/cluster serve? | A PostgreSQL cluster |
| **Database** | Which database is the connection working with? | `learning_db` |
| **Catalog in SQL context** | Which catalog scope does the name belong to? | `table_catalog = 'learning_db'` on PostgreSQL |
| **Schema** | Which namespace inside the database does the object belong to? | `academy` |
| **Object** | Which table, view, or object is being referenced? | `students` |
| **Column** | Which attribute of the table/view is being accessed? | `student_code` |

A **named schema** is not synonymous with a **logical schema** in the sense of the entire data structure design. When people talk about “designing a database schema,” they may mean all tables, relationships, keys, and constraints. When writing `CREATE SCHEMA academy`, we are **creating a namespace named `academy`** in a DBMS that supports that organization.

### Example of the same name referring to different objects

```text
academy.students         -- source table storing student data
reporting.students       -- view displaying students for reporting
```

A statement like `SELECT * FROM students` is **ambiguous** if both exist and names are searched across multiple schemas. The DBMS will use the **name resolution context** such as the default schema, search path, or current user.

A statement like `SELECT * FROM academy.students` expresses the intent more clearly for PostgreSQL.

## 3. PostgreSQL Hands-On Example: One Database, Two Schemas

Assume you are **connected to the `learning_db` database** and the account has privileges to create schemas, tables, and views. The examples in this section are designed for a fresh test database; do not run them verbatim on a system that already has objects with the same names.

### 3.1. Create two schemas

```sql
CREATE SCHEMA academy;
CREATE SCHEMA reporting;
```

These two statements create **namespaces**; they do not yet create the `students` table or any student data.

### 3.2. Define operational tables in academy

```sql
CREATE TABLE academy.students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_code VARCHAR(24) NOT NULL UNIQUE,
    full_name VARCHAR(150) NOT NULL
              CHECK (BTRIM(full_name) <> ''),
    joined_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE academy.courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR(24) NOT NULL UNIQUE,
    title VARCHAR(150) NOT NULL
);

CREATE TABLE academy.enrollments (
    student_id BIGINT NOT NULL
        REFERENCES academy.students(student_id),
    course_id BIGINT NOT NULL
        REFERENCES academy.courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, course_id)
);
```

Notable points:

- `academy.students` is a table in the `academy` schema.
- `academy.courses` and `academy.enrollments` also belong to that schema.
- Foreign keys reference the **qualified name** of the target table.
- `PRIMARY KEY`, `UNIQUE`, `CHECK`, and `NOT NULL` are enforced by the DBMS according to each constraint type's rules.
- `course_code` is a course code, not a schema name; `student_code` is a student code, not a database name.

Here, **schemas group objects**, while keys and constraints protect data within and between tables. The two concepts do not replace each other.

### 3.3. Insert sample data

```sql
INSERT INTO academy.students (student_code, full_name)
VALUES
    ('HV001', 'An'),
    ('HV002', 'Bình');

INSERT INTO academy.courses (course_code, title)
VALUES
    ('SQL101', 'SQL căn bản'),
    ('DB201', 'Thiết kế dữ liệu');

INSERT INTO academy.enrollments (student_id, course_id)
SELECT s.student_id, c.course_id
FROM academy.students AS s
CROSS JOIN academy.courses AS c
WHERE s.student_code = 'HV001'
  AND c.course_code = 'SQL101';
```

The `INSERT ... SELECT` statement retrieves technical identifiers from the tables rather than assuming `student_id` always starts at 1 or increments without gaps.

### 3.4. Create a view in the reporting schema

```sql
CREATE VIEW reporting.student_courses AS
SELECT
    s.student_code,
    s.full_name,
    c.course_code,
    c.title,
    e.enrolled_at
FROM academy.enrollments AS e
JOIN academy.students AS s
    ON s.student_id = e.student_id
JOIN academy.courses AS c
    ON c.course_id = e.course_id;
```

Query:

```sql
SELECT student_code, full_name, course_code, title
FROM reporting.student_courses
ORDER BY student_code, course_code;
```

With the sample data, the result has one row: **HV001 — An — SQL101 — SQL căn bản**.

`reporting.student_courses` is a **view**, not a copy of the `academy.enrollments` table in this example. An ordinary view stores the **query definition**, and the results are produced when read according to the DBMS mechanism.

### 3.5. Create two objects with the same name in two schemas

We can create a view in `reporting` also named `students`:

```sql
CREATE VIEW reporting.students AS
SELECT student_id, student_code, full_name
FROM academy.students;
```

Now both of the following names are valid:

```sql
SELECT student_code, full_name
FROM academy.students;

SELECT student_code, full_name
FROM reporting.students;
```

The result of the selected columns in this example may look the same, but the underlying objects executed are different: one is a **source table**, and the other is a **view**. That is why the simple name `students` can exist in both schemas.

**Do not assume that two objects with the same name must have the same type or the same data.** If the view has a filter, the returned rows may also differ from the source table.

## 4. Qualified Names, Unqualified Names, and search_path in PostgreSQL

### 4.1. Schema-qualified names

In PostgreSQL, the two-part form commonly used to reference a table is:

```text
schema_name.table_name
```

Example:

```sql
SELECT *
FROM academy.students;
```

This syntax clearly identifies the object even when the connection has multiple schemas in its search path.

### 4.2. search_path: where does the DBMS look for unqualified names?

In PostgreSQL, the `SHOW search_path` command shows the schema search path configuration of the current session:

```sql
SHOW search_path;

SELECT
    current_database() AS database_name,
    current_schema() AS current_schema_name;
```

`current_database()` returns the **current database**. `current_schema()` returns the first valid schema in the search path for creating/looking up unqualified names in PostgreSQL's context; **it is not the list of all accessible schemas**.

Suppose a session is allowed to search in `reporting` and `academy`:

```sql
SET search_path TO reporting, academy;

SELECT student_code, full_name
FROM students;
-- 'students' resolves to reporting.students in this example.
```

If we reverse the order:

```sql
SET search_path TO academy, reporting;

SELECT student_code, full_name
FROM students;
-- 'students' resolves to academy.students in this example.

RESET search_path;
```

Which object gets selected depends on the **schema order** and whether a matching object exists/is found in the name resolution scope.

**Safety note:** Changing `search_path` is not a privilege-granting mechanism. Moreover, placing a schema where untrusted users can create objects into the search path can introduce risks to resolving table, function, or operator names. In application code and schema migrations, prefer **schema-qualified names** for critical objects; do not rely on an implicit `search_path` configuration.

### 4.3. Can a three-part name always be used?

In standard SQL, a three-part name can mean `catalog.schema.object`. **On PostgreSQL**, querying a table in another database using `other_database.academy.students` **is not supported as standard cross-database access**.

The following example is only to point out syntax that **should not be used as a cross-database access path in PostgreSQL**:

```sql
-- DO NOT USE to query another database on PostgreSQL:
-- SELECT * FROM other_database.academy.students;
```

If you need data from another database, choose an explicit solution such as **another connection**, a **foreign data wrapper (FDW)**, or the **dblink** extension when appropriate for your version, privileges, and architecture. Do not assume every product interprets `database.schema.table` the same way.

## 5. Naming, Quoting, and Case Sensitivity

In SQL, object names such as `students`, `academy`, or `student_code` are called **identifiers**. They are distinct from string literals such as `'HV001'`.

### 5.1. PostgreSQL folds unquoted names to lowercase

The following statements create/query the same name `academy.students` if no conflicting object exists:

```sql
SELECT student_code FROM academy.students;
SELECT student_code FROM ACADEMY.STUDENTS;
```

PostgreSQL folds **unquoted** identifiers to lowercase during resolution. However, double quotes preserve exact uppercase/lowercase:

```sql
-- Suppose someone creates an object with the exact name "Students":
CREATE TABLE academy."Students" (
    demo_id INTEGER PRIMARY KEY
);

-- These are TWO DIFFERENT objects:
SELECT student_code FROM academy.students;
SELECT demo_id FROM academy."Students";
```

`academy.students` and `academy."Students"` are two different names in PostgreSQL. If an object is created with quoted uppercase letters or spaces, subsequent queries generally must use the exact quotes and casing.

### 5.2. Single quotes vs. double quotes

| Notation | Typical meaning |
|---|---|
| `'HV001'` | Text string literal |
| `"Students"` | Quoted identifier, preserving exact casing |
| `academy.students` | Unquoted schema name and object name |
| `academy."Students"` | Unquoted schema, table with exact name `Students` |

Do not use single quotes to refer to table names in standard SQL syntax. MySQL commonly uses **backticks** for identifiers, while SQL Server may use **square brackets** or double quotes depending on configuration. Quoting syntax is one of the differences that cause errors when porting SQL between DBMSs.

### 5.3. Naming conventions should be predictable

For PostgreSQL, a pragmatic convention is:

- Use **lowercase and underscores** for table/schema/column names, e.g., `academy`, `student_profiles`, `created_at`.
- Avoid unnecessary SQL keywords in object names.
- Use names that clearly express the **business scope**.
- Use a consistent convention for singular or plural nouns.
- When querying critical objects, write schema-qualified names such as `academy.students`.

Good naming conventions reduce errors and help with schema reviews and migrations; they do not replace keys, constraints, or authorization.

## 6. Exploring Databases and Schemas via Metadata

The DBMS provides information sources about existing objects. This is useful when you do not yet know which schema a table resides in, what views are named, or which objects the current privileges allow you to see.

### 6.1. INFORMATION_SCHEMA: the SQL-standard metadata layer

Many DBMSs provide **`information_schema`** with views describing tables, columns, or constraints according to the SQL model.

PostgreSQL example:

```sql
SELECT
    table_catalog,
    table_schema,
    table_name,
    table_type
FROM information_schema.tables
WHERE table_schema IN ('academy', 'reporting')
ORDER BY table_schema, table_name;
```

Common columns:

- `table_catalog`: catalog name as represented by the DBMS; in PostgreSQL, this is typically the **current database**.
- `table_schema`: name of the schema containing the table/view.
- `table_name`: name of the object.
- `table_type`: type of the object within that view's framework, e.g., base table or view.

`information_schema` typically limits objects to those the user **is allowed to see**; the returned list can vary by account and DBMS. It also does not cover every product-specific detail.

### 6.2. Listing schemas

```sql
SELECT
    schema_name,
    schema_owner
FROM information_schema.schemata
WHERE schema_name IN ('academy', 'reporting')
ORDER BY schema_name;
```

In PostgreSQL, `information_schema.schemata` shows schemas matching the session's scope/visibility. This is a source for discovering **namespaces**, not a command to create or drop objects.

### 6.3. PostgreSQL's own system catalog

PostgreSQL also has tables and views in the `pg_catalog` schema:

```sql
SELECT nspname AS schema_name
FROM pg_catalog.pg_namespace
WHERE nspname IN ('academy', 'reporting')
ORDER BY nspname;
```

Here:

- `pg_catalog` is the **name of a system schema**.
- `pg_namespace` is the **catalog table** describing namespaces.
- `nspname` is the schema name attribute in that metadata table.

Product-specific catalogs can provide deeper detail than `information_schema`, but they depend more heavily on the DBMS structure and version. Do not directly modify system catalog tables as a way to manage schemas; use **supported DDL and administrative interfaces**.

### 6.4. Do not confuse metadata with business data

`information_schema.tables` describes **tables and views**; it does not contain the list of students in `academy.students`.

- Want to inspect structure? Query `information_schema` or system catalogs.
- Want to view students? Query `academy.students`.
- Want to change structure? Use appropriate DDL, such as `ALTER TABLE`.
- Want to update student information? Use DML, such as `UPDATE`, with appropriate privileges and constraints.

## 7. Comparing Popular DBMSs

From here onward, treat each product as **a specific naming model** rather than forcing one structure onto all of them.

| DBMS | Typical database–schema relationship | Commonly used table name | Common point of confusion |
|---|---|---|---|
| **PostgreSQL** | Cluster contains databases; each database contains multiple schemas | `academy.students` | Database name does not enable direct cross-database access via three-part names |
| **MySQL** | `DATABASE` and `SCHEMA` are nearly equivalent terms | `learning_db.students` | `CREATE SCHEMA` does not create an independent sub-namespace like PostgreSQL |
| **SQL Server** | Instance contains databases; each database has multiple schemas | `learning_db.academy.students` or `academy.students` in the current database | “Catalog” in metadata usually corresponds to the database name |
| **Oracle Database** | Schema is tightly coupled to a database user; may have CDB/PDB multitenant architecture | `ACADEMY.STUDENTS` under standard identifiers | Schema is not a namespace completely independent of the owning account |
| **SQLite** | A connection has `main`, `temp`, and names of `ATTACH`ed databases | `main.students` or `alias.students` | No PostgreSQL-style `CREATE SCHEMA`; “schema name” usually refers to an attached database name |

The comparison table is an **introductory model** and does not replace detailed documentation on versions, privileges, and specialized features.

### 7.1. PostgreSQL: a database contains multiple schemas

In PostgreSQL:

```text
learning_db
  ├── academy.students
  └── reporting.students
```

Two `students` objects in different schemas can coexist side by side. Users connect to `learning_db` and query using `schema.table`.

To query across multiple PostgreSQL databases, you must choose a dedicated integration mechanism such as FDW/dblink or a connection service. Data in different schemas **within the same database** can be joined directly if privileges allow.

### 7.2. MySQL: DATABASE and SCHEMA are usually synonymous

In MySQL, the statements:

```sql
CREATE DATABASE learning_db;

-- MySQL treats CREATE SCHEMA almost as an alias for CREATE DATABASE.
CREATE SCHEMA reporting_db;
```

create **two databases**, not two child schemas inside `learning_db` as in the PostgreSQL model.

Table names take the common form:

```sql
SELECT *
FROM learning_db.students;
```

Here, `learning_db` is the **database name**. Two-part naming looks similar to `academy.students` on PostgreSQL, but the **semantic layer is different**.

MySQL can access tables across multiple databases on the same server using `database.table` if privileges allow. The default selected database can be changed with `USE learning_db;`. Transaction support across specific objects also depends on the storage engine and setup, and should not be inferred solely from the database name.

### 7.3. SQL Server: database and schema are distinct naming levels

In SQL Server, a typical three-part name is:

```sql
SELECT *
FROM LearningDB.academy.Students;
```

It is interpreted in the order **database.schema.object**. When already in the right database, you can use:

```sql
SELECT *
FROM academy.Students;
```

SQL Server commonly uses the `dbo` schema for many objects, though the default schema depends on user configuration and how the application creates objects.

Some contexts also support a **four-part name** `server.database.schema.object` when accessing objects on a linked server. This is neither universally supported across DBMSs nor recommended for all transactions.

### 7.4. Oracle Database: schema is tied to a user

In Oracle, a schema is tied to a **database user**, and objects are typically qualified as:

```sql
SELECT *
FROM HR.EMPLOYEES;
```

`HR` is the owner/schema of `EMPLOYEES` in the familiar example. Oracle's `CREATE SCHEMA` concept is **not equivalent** to creating an independent namespace like `CREATE SCHEMA academy` in PostgreSQL; creating users and granting privileges is part of how schemas are organized.

In Oracle multitenant deployments, there are also **container databases (CDB)** and **pluggable databases (PDB)**. This is an additional architectural layer and should not be simplistically equated with a schema.

Oracle can use **synonyms** to provide alternative names for objects, so accessing an unqualified name does not immediately reveal the owning schema. Check metadata and privileges to verify the actual object.

### 7.5. SQLite: main, temp, and ATTACH

In SQLite, data typically resides in a database file, but a connection can use:

- `main`: the primary database of the connection.
- `temp`: scope for temporary objects.
- User-defined names for databases attached with `ATTACH DATABASE`.

Example:

```sql
ATTACH DATABASE 'reports.sqlite' AS reports;

SELECT *
FROM reports.students;
```

This example **assumes the file already contains a `students` table**. `reports` is the name of the database attached to the connection, **not a child schema** in the PostgreSQL sense. SQLite does not provide `CREATE SCHEMA reporting` with PostgreSQL-like schema namespace semantics.

Attached database files can participate in transactions on the same connection under certain conditions, but atomicity across multiple files and crash scenarios depends on journaling configuration and how connections are managed. Do not infer guarantees merely from being attached via `ATTACH`.

## 8. Cross-System Object Name Comparison Table

The same idea—“the students table in the academy business group”—can be written differently:

| Product | Illustrative name | Explanation |
|---|---|---|
| PostgreSQL | `academy.students` | Schema `academy`, table `students` in the current database |
| MySQL | `learning_db.students` | Database `learning_db`, table `students` |
| SQL Server | `LearningDB.academy.Students` | Database, schema, then table |
| Oracle Database | `ACADEMY.STUDENTS` | User/schema, then table |
| SQLite | `main.students` | Primary database attached to the connection, table `students` |

You cannot copy every SQL statement with object names verbatim from PostgreSQL to MySQL or SQL Server and expect it to retain the exact same meaning.

### Distinguishing syntax and behavior

Even when two DBMSs both support `CREATE TABLE` or `SELECT`, they may still differ in:

- Identifier quoting and case-sensitivity rules.
- How default schemas/databases are chosen.
- Privileges required to create schemas and access tables.
- Cross-database referencing capabilities.
- Data types, identity generation, foreign keys, and DDL transactions.
- Views, temporary tables, indexes, and metadata.
- Character sets, collations, and name comparisons.

Therefore, a logical model design can share the same `Student`, `Course`, and `Enrollment` entities, while implementation scripts must be adapted to the actual DBMS.

## 9. How Does CREATE SCHEMA Differ from CREATE DATABASE?

This is especially important when reading tutorials online: the same keyword can create **very different scopes**.

### 9.1. PostgreSQL

On PostgreSQL, creating a database and creating a schema belong to **two different levels**.

```sql
-- Administrative command: run while connected to another database
-- with an account that has the appropriate CREATEDB privilege.
CREATE DATABASE learning_db;
```

Next, you must **connect to `learning_db` via a client or connection string** before creating schemas:

```sql
CREATE SCHEMA academy;
CREATE SCHEMA reporting;
```

`CREATE DATABASE` cannot run inside an explicit transaction block in PostgreSQL and does not switch a session connected to the old database into a session connected to the new database.

Commands like `\connect learning_db` in **psql** are **psql client commands**, not standard SQL. In applications, selecting a database is typically part of the connection configuration.

### 9.2. MySQL

In MySQL:

```sql
CREATE DATABASE learning_db;
CREATE SCHEMA learning_archive;
```

Both create a **database**. You cannot rely on those two keywords to create a child schema layer underneath `learning_db` as in PostgreSQL.

### 9.3. SQL Server and Oracle

SQL Server supports creating databases and creating schemas within a selected database, with its own syntax and privileges. Oracle ties schemas to users and has its own administrative mechanisms; do not apply PostgreSQL assumptions when provisioning accounts or deploying Oracle objects.

**Practical rule:** Before running `CREATE SCHEMA` from an online example, know **the DBMS, the current database, and the session's privileges**. Just changing the product name can cause the command to create a different kind of object.

## 10. Authorization: Schemas Do Not Automatically Replace Security

Schemas help group objects and manage permissions. However, **putting two tables in two schemas does not automatically isolate them completely**.

### 10.1. USAGE on schema vs. SELECT on table

PostgreSQL example, assuming an administrator has privileges to create roles and grant permissions:

```sql
CREATE ROLE report_reader NOLOGIN;

GRANT USAGE ON SCHEMA reporting TO report_reader;

GRANT SELECT ON
    reporting.students,
    reporting.student_courses
TO report_reader;
```

Two distinct permission layers:

- **`USAGE ON SCHEMA`** allows resolving names / accessing objects within the schema scope according to granted object privileges.
- **`SELECT ON ...`** allows reading the specified tables/views.

Having only `USAGE` does not automatically grant `SELECT` on every table, and having `SELECT` without appropriate `USAGE` may not be enough to access an object by name.

A `NOLOGIN` role cannot log in directly; login users or roles must be granted appropriate membership to exercise this role's privileges.

### 10.2. Permissions on views and source tables

A view in `reporting` may be defined from the `academy.students` table. In PostgreSQL, for **ordinary default views**, permission checks on underlying source relations are typically evaluated against the view owner, without necessarily requiring the reader to have direct `SELECT` privileges on all source tables.

However, behavior can change depending on settings such as **security_invoker**, row-level security, called functions, owner privileges, and DBMS version. Therefore, a view **is not a complete security layer merely by being placed in the reporting schema**. To expose restricted data, you must verify permissions, view columns/conditions, and actual policies.

### 10.3. Avoid search_path containing untrusted schemas

If a role can create objects in a schema that appears early in another application's `search_path`, it may affect object name resolution and even function/operator resolution depending on the scenario.

Common safeguards:

1. Do not grant `CREATE` on schemas trusted by the application to unnecessary users.
2. Use schema-qualified object names in queries, DDL, and sensitive functions.
3. Control `search_path` for sessions and high-privilege code.
4. Review permissions when deploying views, procedures, and extensions.

**A schema is not a security barrier that replaces authorization, RLS, or tenant isolation.** In multi-tenant applications, explicit access policies are needed regardless of whether objects reside in separate schemas or share one schema.

## 11. Do Schemas Make Queries Faster?

**There is no general rule that “adding schemas makes SQL run faster.”** A schema is primarily a tool for **naming and organizing objects**.

For query performance, the important factors are usually:

- Indexes and selectivity of filter predicates.
- Table structure, keys, and data distribution.
- Table size, row count, and optimizer statistics.
- JOINs, GROUP BYs, sorting, and pagination.
- Buffer cache, I/O, server configuration, and concurrency level.

For example, `academy.students` and `reporting.students` may be a table and a view; if the view simply reads `academy.students`, querying through the view does not automatically create a faster copy. A **materialized view** stores refreshed results in PostgreSQL, but it has its own staleness and refresh overhead.

### Schemas and backups

The ability to back up/restore per schema depends on the DBMS and tooling. PostgreSQL supports logical backup options that select specific schemas, but this **does not turn a schema into an independent database regarding WAL, resources, or transaction scope**.

If stronger isolation is needed for recovery, administration, lifecycle, or resources, a **separate database** or a different architecture may be required rather than just adding schemas.

## 12. When to Use One Database with Multiple Schemas vs. Multiple Databases?

There is no single answer. Organizational, operational, and security requirements must be evaluated.

| Need | One database, multiple schemas may fit when | Multiple databases may fit when |
|---|---|---|
| **Business grouping** | Teams share the same DBMS and need direct JOINs and shared transactions | Significant administrative or deployment separation is required |
| **Reporting** | Reporting views read source tables directly in the same database | Analytical warehouse requires independent workload/operational cycles |
| **Authorization** | Permissions need to be managed by namespace and object | Additional administrative, backup, connection, or policy boundaries are needed |
| **Schema migration** | Releases are planned together per database, keeping FK references and JOINs | Systems have independent deployment lifecycles |
| **Resources** | Workloads can reasonably share infrastructure | Stronger resource/fault isolation is evaluated as needed, depending on architecture |
| **Integration** | Direct cross-schema queries are used | APIs, FDWs, ETL/ELT, or separate connections are acceptable |

**Do not conclude that multiple databases always provide absolute resource isolation**: if they remain on the same server or cluster, they can still share CPU, memory, I/O, and some administrative services. Actual isolation depends on configuration and product.

### Practical suggestion

For a learning application with `students`, `courses`, `enrollments`, and a small set of reports, a single PostgreSQL database with `academy` and `reporting` can be a simple starting choice.

If a large analytical data warehouse is later needed separately, the team can move data to another database or system. At that point, synchronization, identifiers, permissions, and data quality must be designed; changing namespaces alone does not solve those problems.

## 13. Common Real-World Mistakes

### 13.1. Unclear schema leads to querying the wrong table

Two tables/views named `students` coexist, and someone writes:

```sql
SELECT COUNT(*) FROM students;
```

With different `search_path` settings, the statement may resolve to different objects. The result is misread as bad data. The fix is to use schema-qualified names or explicitly establish the connection context.

### 13.2. Carrying MySQL syntax into PostgreSQL

A MySQL guide writes:

```sql
CREATE SCHEMA analytics;
```

It typically creates a **database** in MySQL. If executed on PostgreSQL, it creates a **schema in the current database**. Same syntax, different scope.

### 13.3. Confusing database/schema with business keys

`academy.students` is an object name. `student_code = 'HV001'` is a **row value**. A schema does not enforce student code uniqueness; a `UNIQUE(student_code)` constraint handles that rule within the table scope.

### 13.4. Assuming different names mean physically separated data

Two schemas `academy` and `reporting` in the same PostgreSQL database still share the underlying database infrastructure. Placing a table in `reporting` does not automatically move it onto a dedicated reporting server.

### 13.5. Granting USAGE and assuming data access is granted

Having `USAGE` on a schema does not mean having `SELECT` on every table. Likewise, table-level privileges do not automatically replace tenant-level or row-level checks.

### 13.6. Building table names from user input strings

For instance, an application takes a user-supplied schema/table name and concatenates it directly into SQL. Standard parameterized queries only bind **data values**, not arbitrary **SQL identifiers** like schema, table, or column names.

When dynamic schema selection is genuinely needed, use an **allowlist**, quote identifiers properly according to the driver/DBMS, and enforce authorization checks; never concatenate arbitrary untrusted input strings.

## 14. Process for Designing Names and Namespaces for a Project

Before creating tables, a development team can follow this sequence:

1. **Identify the DBMS and version:** what do database/schema/catalog mean in this product?
2. **Define database connections:** which service uses which database; is cross-database access needed?
3. **Group objects:** which schemas are for core operations, reporting, integration, or staging?
4. **Choose naming rules:** lowercase/underscores or another convention; when to require schema-qualified names?
5. **Design keys and constraints:** primary keys, foreign keys, `UNIQUE`, and integrity checks must follow entities rather than relying on schema names.
6. **Design permissions:** which application accounts receive `USAGE`, `SELECT`, `INSERT`, `UPDATE`, or object creation rights?
7. **Control search path / default schema:** does code depend on an implicit namespace?
8. **Prepare migrations:** creating objects, renaming, adding constraints, and assessing impact on views, permissions, and reporting tools.
9. **Test metadata:** query `information_schema` or catalogs to confirm objects reside in the right place.
10. **Review operations:** backups, monitoring, cross-schema dependencies, JOIN capability, and data integration paths.

A very useful rule is: **explicitly state “within what scope is this name unique?”** — within a table, schema, database, server, or integration system. This helps separate object names from business codes and technical identifiers.

## 15. Self-Check Exercises

**Question 1.** Distinguish between a database and a schema in PostgreSQL. How many schemas can a database contain?

**Question 2.** Can `academy.students` and `reporting.students` coexist in the same PostgreSQL database? Why?

**Question 3.** Do `catalog` in `table_catalog` and the `pg_catalog` schema in PostgreSQL have the same meaning?

**Question 4.** To read the source students table in the example, which clause identifies the object more clearly: `FROM students` or `FROM academy.students`?

**Question 5.** What effect does `SET search_path TO reporting, academy` have on `SELECT * FROM students` if both schemas contain an object with that name?

**Question 6.** Why are `academy.students` and `academy."Students"` two different names in PostgreSQL?

**Question 7.** Does `CREATE SCHEMA learning_archive` mean the same thing in PostgreSQL and MySQL?

**Question 8.** In SQL Server, which levels does the name `LearningDB.academy.Students` usually consist of?

**Question 9.** In Oracle Database, how is a schema related to a database user? Can `CREATE SCHEMA` be applied identically to PostgreSQL's meaning?

**Question 10.** In SQLite, what does `reports.students` mean after `ATTACH DATABASE 'reports.sqlite' AS reports`?

**Question 11.** Why should `other_database.academy.students` not be used to directly query another PostgreSQL database?

**Question 12.** To list tables and views in the `academy` schema, which metadata source should you query?

**Question 13.** Is granting `USAGE ON SCHEMA reporting` enough for a role to `SELECT` every view in that schema?

**Question 14.** Does creating an additional `reporting` schema automatically make reporting queries faster or isolate them onto a separate server?

**Question 15.** An application lets users enter a schema name and concatenates it into SQL. What is the risk and how should it be controlled?

### Suggested Answers

1. In PostgreSQL, a **database** is the scope a connection works with; a database contains **multiple schemas** used to organize objects and names.
2. **Yes.** `academy` and `reporting` are different namespaces; the two objects have different qualified names.
3. **Not entirely.** `table_catalog` is a metadata attribute in the catalog/schema model; `pg_catalog` is a **schema name** containing many system metadata tables/views.
4. `FROM academy.students` is clearer because it explicitly specifies the namespace.
5. The unqualified name `students` is searched along the path; if matching objects exist in both, `reporting.students` takes precedence in the example.
6. PostgreSQL folds unquoted names to lowercase; double-quoted identifiers preserve exact casing.
7. **No.** PostgreSQL creates a schema inside the current database; MySQL treats `SCHEMA` nearly synonymously with `DATABASE`.
8. **Database → schema → object**.
9. A schema is tied to a **database user**; schema creation and administration do not map one-to-one with PostgreSQL.
10. `reports` is the name of the database attached to the SQLite connection, and `students` is a table inside that database; it is not a PostgreSQL-style child schema.
11. PostgreSQL does not support direct cross-database references that way; you need a separate connection, FDW/dblink, or another integration mechanism.
12. `information_schema.tables`, filtered by `table_schema`; PostgreSQL's own catalogs can be used when specific details are needed.
13. **Not yet.** Appropriate `SELECT` privileges on the views/tables (or through another privilege mechanism) are also required, alongside relevant security conditions.
14. **No.** A schema is a namespace/organizational boundary; performance and physical isolation depend on structure, indexes, and deployment architecture.
15. There is a risk of **SQL injection in the identifier portion**, accessing the wrong object, or exceeding allowed scope. Use an allowlist, proper identifier quoting, and permission checks.

## Key Takeaways

- **Database**, **schema**, and **catalog** can be distinct naming hierarchy levels; their exact meanings depend on the DBMS.
- In **PostgreSQL**, a database contains multiple schemas, and tables are typically accessed as `schema.table`; `pg_catalog` is the schema holding system metadata.
- In **MySQL**, `SCHEMA` is nearly synonymous with `DATABASE`; in **SQL Server**, `database.schema.table` is the common form; **Oracle** ties schemas to users; **SQLite** uses database names like `main`/`temp`/`ATTACH`.
- **search_path / default schema** governs how unqualified names are resolved; use schema-qualified names to avoid accessing the wrong object.
- Schemas support **organization and permission management**, but do not by themselves replace constraints, row-level security, resource separation, transactions, or indexes.
- Choose naming strategies based on the DBMS, entity scope, permissions, portability, and operations; use metadata to verify where objects actually reside.
