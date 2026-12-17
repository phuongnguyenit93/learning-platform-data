# Distinguishing General Standards from Product-Specific Features and Terminology

In technical documentation, you may encounter claims like "all SQL is the same," "`LIMIT` is standard SQL," "`schema` is the same as `database`," or "switching from MySQL to PostgreSQL only requires changing the connection string." Such statements easily cause confusion because **general concepts**, **technical standards**, and **specific Database Management System (DBMS) implementations** do not completely overlap.

This lesson belongs to the **Database Management Systems** chapter of **DATABASE_FUNDAMENTALS**. Its goal is to build accurate habits for reading documentation and choosing technology before diving deeper into tables, keys, basic SQL, normalization, transactions, concurrency, indexes, connectivity, and data operations.

After this lesson, learners will be able to:

- Identify shared database concepts and distinguish them from syntax or mechanisms specific to individual DBMSs.
- Recognize common differences in SQL, data types, identifiers, pagination, transactions, constraints, indexes, and object naming.
- Evaluate compatibility between DBMSs based on **version, configuration, drivers, and actual requirements**, rather than feature names alone.
- Write technical descriptions clear enough for others to understand exactly which system is used and what behavior is expected.

## 1. Three Layers to Distinguish When Reading DBMS Documentation

| Layer | Question to Answer | Example |
| --- | --- | --- |
| **General concepts and principles** | What problem is the data system solving? | Tables, primary keys, foreign keys, consistency, transactions, indexes, queries, authorization. |
| **Common standards and interfaces** | What rules, languages, or contracts do multiple systems share? | The SQL standard (ISO/IEC 9075), `SELECT`, `JOIN`, `GROUP BY` syntax; connectivity APIs like JDBC/ODBC. |
| **Product implementation** | What does a specific DBMS support, under what name/syntax, and under what conditions? | PostgreSQL uses `RETURNING`; SQL Server uses `OUTPUT`; MySQL has `ON DUPLICATE KEY UPDATE`. |

For example, **transactions** are a general concept: multiple data changes may need to succeed or fail as one unit. Yet how transactions start, default isolation levels, locking behavior, and whether DDL statements can be rolled back can differ across PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite.

Features with the same name do not necessarily behave identically. Conversely, two systems with different names or syntax may still satisfy the same requirement.

> **Principle:** To conclude "system A supports feature X," specify **which DBMS A is, which version, which configuration or storage engine, and what exact behavior X must exhibit**.

## 2. What Is the SQL Standard—and What Does It Not Guarantee?

**SQL** (Structured Query Language) is the language for querying and manipulating relational data. The **ISO/IEC 9075** standard defines SQL syntax, semantics, and many feature sets. SQL is often informally called "ANSI SQL," though that label does not specify the exact standard edition or which parts are supported.

Familiar commands or constructs across many relational DBMSs include:

- **Querying:** `SELECT`, `FROM`, `WHERE`, `JOIN`, `GROUP BY`, `HAVING`, `ORDER BY`.
- **Data modification:** `INSERT`, `UPDATE`, `DELETE`.
- **Data definition:** `CREATE TABLE`, `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, `CHECK`.
- **Expressions:** `CASE`, `COALESCE`, comparison operators, `IS NULL` checks.

For example, given properly defined tables, the following query expresses a common request in relatively portable SQL:

```sql
SELECT c.customer_id,
       COUNT(o.order_id) AS total_orders
FROM customers AS c
LEFT JOIN orders AS o
       ON o.customer_id = c.customer_id
GROUP BY c.customer_id
HAVING COUNT(o.order_id) >= 2
ORDER BY c.customer_id;
```

This query finds customers with at least two orders. `LEFT JOIN` retains customers with no orders so grouping is defined, while the `HAVING` filter excludes them from the final output. Replacing `LEFT JOIN` with `INNER JOIN` produces the same result for customers with at least two orders in this example.

However, **having a standard does not mean all DBMSs implement everything identically**:

1. The SQL standard spans multiple parts, editions, and optional feature packages; products implement different subsets.
2. DBMSs offer non-standard extensions to solve practical needs.
3. Similar-looking syntax can differ on `NULL` handling, type casting, string comparisons, timestamp precision, or locking behavior.
4. Drivers and ORMs also impose their own conventions for parameter binding, result retrieval, and type mapping.
5. NoSQL systems such as MongoDB are under no obligation to use SQL or SQL's table model.

Therefore, "writing standard SQL" is a **useful goal for reducing lock-in**, not a guarantee of running unchanged on every DBMS.

## 3. Object Naming: Database, Schema, and Collection Are Not Always Equivalent

DBMSs organize and name data objects across different hierarchy levels.

| DBMS | Common Hierarchy | Key Takeaway |
| --- | --- | --- |
| **PostgreSQL** | Cluster/instance → database → schema → table | One database contains multiple schemas; apps normally connect to one database and access schemas per privileges. |
| **MySQL** | Server → database/schema → table | In MySQL, `DATABASE` and `SCHEMA` are generally two names for the same namespace. |
| **SQL Server** | Instance → database → schema (e.g., `dbo`) → table | Objects can take the form `database.schema.table`; a schema is a namespace inside a database. |
| **Oracle Database** | Database with container/pluggable architecture depending on deployment → schemas and objects | Schemas are tied to object-owning users; the database concept does not map one-to-one with a MySQL "schema." |
| **SQLite** | Connection to a database typically stored in a file → table/index | Embedded DBMS; uses names like `main`, `temp`, and databases attached via `ATTACH`. |
| **MongoDB** | Deployment → database → collection → document | Documents are not simply "SQL rows"; data follows its own model and query mechanics. |

Example of the same idea—"an orders table in the sales group"—expressed differently:

```sql
-- PostgreSQL / SQL Server: table inside schema sales
SELECT * FROM sales.orders;

-- MySQL: table inside database (also called schema) shop
SELECT * FROM shop.orders;
```

These two statements merely **illustrate valid object naming in each system**, without claiming `sales` and `shop` play the exact same role in every DBMS.

Accordingly, technical documentation should state "PostgreSQL database `shop`, schema `sales`, table `orders`" or "MySQL database `shop`, table `orders`" rather than vaguely writing "the sales schema" without naming the product.

## 4. Common SQL Syntax Differences

### 4.1. Limiting and Paginating Results

Suppose we want the next 10 orders after the first 20, ordered by `order_id`:

**PostgreSQL, MySQL, SQLite:**

```sql
SELECT order_id, amount
FROM orders
ORDER BY order_id
LIMIT 10 OFFSET 20;
```

**SQL Server (syntax supported since SQL Server 2012):**

```sql
SELECT order_id, amount
FROM orders
ORDER BY order_id
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
```

**Oracle Database (pagination syntax supported since Oracle 12c):**

```sql
SELECT order_id, amount
FROM orders
ORDER BY order_id
OFFSET 20 ROWS FETCH NEXT 10 ROWS ONLY;
```

Here, `LIMIT` is familiar syntax in several systems, whereas `OFFSET ... FETCH` is closer to the pagination form described in the SQL standard; **never assume every product accepts both forms**.

Always include `ORDER BY` when stable output is needed. Choose sort columns **sufficient to make ordering deterministic**—for example, adding the primary key when `created_at` may have ties. Offset pagination can also skip or duplicate rows if data changes between page fetches; for continuously changing streams, *keyset pagination* may be required.

### 4.2. Auto-Generating Identifier Keys

DBMSs all provide ways to auto-generate numeric keys, yet their declarations differ:

```sql
-- PostgreSQL (modern versions)
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);
```

```sql
-- MySQL
CREATE TABLE products (
    product_id BIGINT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);
```

```sql
-- SQL Server
CREATE TABLE products (
    product_id BIGINT IDENTITY(1, 1) PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);
```

```sql
-- SQLite: INTEGER PRIMARY KEY aliases rowid
CREATE TABLE products (
    product_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);
```

Modern Oracle Database also supports `GENERATED ... AS IDENTITY`, subject to version-specific rules and conditions.

Do not assume these mechanisms behave identically regarding start values, step increments, allocation caching, manual inserts, or behavior when transactions roll back. **Auto-generated keys do not guarantee gapless sequential numbering.** They are for identification; if invoice numbers require legal or business sequencing rules, design a dedicated mechanism.

### 4.3. Insert or Update on Existing Key (Upsert)

Common need: insert a record by key, or update it if the key already exists. Syntax varies widely:

| System | Common Approach |
| --- | --- |
| PostgreSQL | `INSERT ... ON CONFLICT (...) DO UPDATE`. |
| SQLite (versions supporting UPSERT) | `INSERT ... ON CONFLICT (...) DO UPDATE`, though feature details must be checked. |
| MySQL | `INSERT ... ON DUPLICATE KEY UPDATE`. |
| SQL Server | Has `MERGE` as well as `UPDATE`/`INSERT` patterns inside transactions; concurrency and behavior of each approach require care. |
| Oracle Database | Has `MERGE`, with its own matching rules and syntax. |

PostgreSQL example on `inventory(sku PRIMARY KEY, quantity)`:

```sql
INSERT INTO inventory (sku, quantity)
VALUES ('BOOK-01', 5)
ON CONFLICT (sku)
DO UPDATE SET quantity = inventory.quantity + EXCLUDED.quantity;
```

Here `EXCLUDED.quantity` refers to the value from the proposed insert row. Do not copy this query verbatim to MySQL or SQL Server. Moreover, a syntactically valid upsert **is not enough by itself** to guarantee the entire business flow is safe under high concurrency.

### 4.4. Retrieving Newly Generated Keys and Passing Parameters

| Need | Examples by System |
| --- | --- |
| Return values from newly `INSERT`ed row | PostgreSQL: `INSERT ... RETURNING id`; SQL Server: `OUTPUT INSERTED.id`; modern SQLite: `RETURNING`. |
| Fetch auto-generated ID | MySQL has `LAST_INSERT_ID()` scoped per **connection**; other systems provide equivalent interfaces. |
| Pass parameters from application | PostgreSQL drivers may use `$1`; other libraries use `?`, `:name`, or driver-specific syntax. |

PostgreSQL example:

```sql
INSERT INTO customers (email)
VALUES ($1)
RETURNING customer_id;
```

SQL Server example:

```sql
INSERT INTO customers (email)
OUTPUT INSERTED.customer_id
VALUES (@email);
```

`$1` and `@email` are meaningful only within their **respective driver or T-SQL context**. An SQL Server driver library might still require a different placeholder; always check your driver's documentation. In applications, always **bind parameters** rather than concatenating user input directly into SQL strings.

## 5. Data Types with Similar Purpose but Different Semantics

| Need | Illustrative Differences | What to Verify |
| --- | --- | --- |
| **Boolean (true/false)** | PostgreSQL has `BOOLEAN`; SQL Server has `BIT`; MySQL typically aliases `BOOLEAN` to `TINYINT(1)`; SQLite usually stores booleans as integers. | Accepted values, driver mapping, and filter predicates. |
| **Exact monetary amounts** | Many DBMSs offer `DECIMAL(p, s)` / `NUMERIC(p, s)`; SQLite uses dynamic type affinity. | Rounding rules, enforced precision, casting, and limits. |
| **Dates, times, and time zones** | PostgreSQL has `TIMESTAMPTZ`; SQL Server has `DATETIMEOFFSET`; MySQL distinguishes `TIMESTAMP` and `DATETIME`. | Storage/display of time zones, precision, and driver return types. |
| **Unicode strings** | PostgreSQL, MySQL, SQL Server, Oracle, and SQLite differ in string types and collations. | Character set, Unicode normalization, comparison rules, case sensitivity, and sorting. |
| **JSON** | PostgreSQL has `JSON` and `JSONB`; MySQL has `JSON`; SQL Server and SQLite provide JSON functions depending on version/capabilities. | Storage format, indexing, query functions, and validation strictness. |
| **UUID identifiers** | PostgreSQL has a native `UUID` type; other systems may use specialized types, strings, or binary columns. | Storage size, sorting, indexing, and generation strategy. |

For example, a `BOOLEAN` column in MySQL may accept numeric values a developer did not expect unless extra checks are added. Conversely, you should not assume arbitrary numbers in SQLite follow PostgreSQL's strict boolean semantics.

**Design recommendation:** When modeling data, specify **valid domains and business invariants**—such as "non-negative price with two decimal places" or "event timestamp stored as an absolute point in time"—and then select matching types and constraints in the actual DBMS. Never pick a type purely because its name looks familiar.

## 6. Data Constraints: Same Concept, Different Enforcement Levels

Concepts like **primary key**, **foreign key**, **unique**, and **check constraint** are standard in relational systems. Yet you must distinguish three questions:

1. Does the DBMS **accept the syntax** defining the constraint?
2. Does the DBMS **actually enforce and reject violating data**?
3. Is checking **immediate or deferred until transaction commit**, and what happens when referenced records are deleted or updated?

Common relational constraint example:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount DECIMAL(12, 2) NOT NULL,
    CONSTRAINT fk_orders_customer
        FOREIGN KEY (customer_id) REFERENCES customers(customer_id),
    CONSTRAINT ck_amount_nonnegative CHECK (amount >= 0)
);
```

This illustrates basic relational SQL; actual enforcement must be verified per product:

- **MySQL:** `CHECK` constraints are enforced starting in MySQL 8.0.16; older versions may parse the syntax without enforcing the condition. Transaction and foreign key support also depend on the storage engine, such as InnoDB.
- **SQLite:** **foreign key** enforcement depends on per-connection settings, typically requiring `PRAGMA foreign_keys = ON`; never assume merely declaring `REFERENCES` enforces it everywhere.
- **PostgreSQL:** enforces strong constraints and supports deferred checking (*deferrable*) on certain constraint types. Do not assume equivalent support in every other system.
- **SQL Server/Oracle:** have their own rules and states regarding constraint management, trust/enabled status, and cascading behavior on changes.

With `CHECK (amount >= 0)`, **`NULL` does not mean negative**: in SQL, expressions involving `NULL` can evaluate to *unknown*. Add `NOT NULL` if business rules disallow missing amounts.

Likewise, how multiple `NULL` values behave in a `UNIQUE` column **is not uniform** across all systems. Never substitute a generic assumption for testing against the target DBMS.

## 7. Transactions, Concurrency, and ACID: Shared Principles, System-Dependent Behavior

**ACID** describes four properties used to evaluate transactions: *Atomicity*, *Consistency*, *Isolation*, and *Durability*. This is a conceptual framework; not every DBMS, storage engine, or runtime mode provides identical guarantees in every situation.

| Question | Differences to Check |
| --- | --- |
| How do transactions start and end? | Many DBMSs use `BEGIN`/`START TRANSACTION`, `COMMIT`, `ROLLBACK`; syntax and autocommit defaults vary. Oracle often starts transactions implicitly on DML; `BEGIN` in PL/SQL denotes a code block. |
| What is the default isolation level? | PostgreSQL defaults to `READ COMMITTED`; MySQL/InnoDB defaults to `REPEATABLE READ`; SQL Server has database-level read-mode options; SQLite has its own locking/transaction semantics. |
| What if two sessions edit the same row? | Systems may use locks, MVCC, conditional updates, or conflict errors; scope and semantics differ. |
| Can DDL statements be rolled back? | Never assume uniform behavior; many systems implicitly commit around DDL commands. |
| Are multi-entity transactions supported? | Verify supported scope, especially across collections, partitions, or external services. |

Example: two customers buying the last unit of an item. Reading `quantity` first and writing "old value minus one" risks **lost updates** or overselling under concurrency. A common technique in relational SQL is a conditional update:

```sql
UPDATE inventory
SET quantity = quantity - 1
WHERE sku = 'BOOK-01'
  AND quantity > 0;
```

The application must **check the updated row count**: if 0, stock may be exhausted or the SKU may not exist. This update and order creation must be coordinated inside a transaction with appropriate retry or error handling. How drivers expose *affected row count* also varies across systems.

In PostgreSQL and MySQL, you may encounter `SELECT ... FOR UPDATE`; SQL Server often uses different locking hints and mechanisms. **Never translate locking queries word-for-word** between DBMSs and assume identical behavior. Test actual contention scenarios under your exact isolation level and configuration.

In non-relational DBMSs, terms like "atomic," "transaction," and "consistency" must also be read in terms of **guarantee scope**. Single-document atomicity, for example, does not automatically imply multi-document transactions.

## 8. Indexes and Query Optimization: Shared Goals, Different Tools

**Indexes** accelerate certain search, sort, or join operations at the cost of extra storage and write overhead. A basic index statement looks similar across many SQL systems:

```sql
CREATE INDEX idx_orders_customer_id
ON orders (customer_id);
```

Yet advanced features and names differ:

| Need | Example Differences |
| --- | --- |
| Filtering on a fixed condition | PostgreSQL has *partial indexes*; SQL Server has *filtered indexes*; syntax should not be assumed identical. |
| Including columns purely for read coverage | SQL Server and PostgreSQL support `INCLUDE` depending on version, though optimizer behavior and limits must be checked. |
| Indexing expressions | PostgreSQL and several others support expression/function-based indexes; capabilities and syntax vary. |
| Storing data in key order | SQL Server distinguishes *clustered/nonclustered indexes*; MySQL/InnoDB has clustered primary keys; these implementations are not identical. |
| Querying documents/JSON | PostgreSQL provides index types like GIN; MongoDB indexes document fields; data structures and queries differ. |
| Inspecting query plans | PostgreSQL/SQLite/MySQL provide variants of `EXPLAIN`; SQL Server provides execution plans and separate tooling. |

Never conclude a query will be fast simply because "an index was created." A DBMS may skip an index when statistics, selectivity, or cost estimates favor a table scan. When switching DBMSs, always re-measure against real data and load.

## 9. Terminology in Drivers, Tools, and Operations

Differences extend beyond SQL. Identical concepts can also change names or behavior across **drivers, ORMs, admin tools, backups, and monitoring**.

| General Concept | Names / Implementations You May See | Questions to Ask |
| --- | --- | --- |
| Connecting to the DBMS | Connection string, DSN, JDBC URL, driver-specific URL | Which server, database, or file does it target? What protocol and TLS settings apply? |
| Object namespace | Database, schema, namespace, collection | Which fully qualified name uniquely identifies a table or document? |
| Auto-generated IDs | Identity, auto-increment, sequence, rowid | When is the ID generated and how is it retrieved? |
| Writing on key conflict | Upsert, merge, on conflict, on duplicate key | Which keys trigger conflict, and how does concurrency behave? |
| Performance inspection | Explain, query plan, execution plan, query profiling | Can you see both estimated costs and actual row counts? |
| Replicas and failover | Replication, replica, primary/secondary, leader/follower | How does syncing work, what is the lag, consistency level, and failover behavior? |
| Backup and recovery | Logical dump, physical backup, snapshot, point-in-time recovery | Can it restore to a desired timestamp; have restores actually been tested? |

Notably, **connection pooling** generally lives in the application/driver or a proxy layer rather than being an identical built-in behavior of every DBMS. Connection string keys, TLS flags, and connection limits must follow the specific driver's documentation.

For **data warehouses**, distinguish familiar SQL syntax from analytics-engine specifics: partitioning, clustering, columnar formats, resource billing, and update semantics can differ sharply from OLTP databases. Two systems both speaking "SQL" do not necessarily share capabilities or execution costs.

## 10. Real-World Scenario: Migrating an Application from PostgreSQL to SQL Server

Suppose a team has a backend running on PostgreSQL and plans to add support for SQL Server. Basic queries like `SELECT` and `JOIN` may stay fairly close, yet the team must review at least the following areas:

| Component | In PostgreSQL | When Supporting SQL Server |
| --- | --- | --- |
| Auto-generated keys | `GENERATED ... AS IDENTITY` or sequence | Adjust to `IDENTITY(1, 1)` or another suitable mechanism. |
| Returning inserted values | `RETURNING` | Switch to `OUTPUT INSERTED...` or equivalent interface. |
| Pagination | `LIMIT ... OFFSET ...` | Use `ORDER BY ... OFFSET ... FETCH NEXT ...`. |
| Boolean type | `BOOLEAN` | Map to `BIT` and verify filter expressions. |
| Conflict handling | `ON CONFLICT` | Design safe SQL Server upserts, accounting for concurrent contention. |
| Transactions and locks | PostgreSQL MVCC and isolation levels | Check isolation/read-mode settings and rewrite DBMS-specific locking clauses. |
| Migrations and raw SQL | PostgreSQL DDL, functions, data types | Maintain dialect-specific migrations or an SQL generation layer. |

A practical workflow:

1. **List required application behaviors:** unique constraints, order creation transactions, deterministic pagination, concurrency handling, and backups.
2. **Separate portable SQL from vendor-specific code:** flag statements, data types, functions, and tools understood only by PostgreSQL.
3. **Design an appropriate data-access layer:** dialect-aware ORMs can reduce boilerplate, though they do not magically equalize every DBMS feature.
4. **Build separate migrations and representative test data:** test `NULL` values, Unicode, time zones, decimals, foreign keys, and write conflicts.
5. **Test both correctness and performance:** especially concurrency races, rollbacks, pagination, and large-dataset queries.
6. **Verify deployment prerequisites:** versions, accounts, privileges, drivers, configuration, backups, monitoring, and restore capability.

Clear technical documentation should read something like:

> "The service uses a tested PostgreSQL version, generates IDs via identity columns, retrieves inserted IDs with `RETURNING`, paginates using `ORDER BY (created_at, order_id)`, and includes concurrency tests for the inventory deduction flow."

This statement is far more valuable than "the system uses standard SQL" because it specifies **required behavior, chosen mechanisms, and verified scope**.

## 11. Quick Reference: Standard vs. System-Specific

| Statement | Assessment | Explanation |
| --- | --- | --- |
| "Primary keys identify records in a relational table." | **General concept** | Consistent idea across relational DBMSs, even though key creation syntax and ID types differ. |
| "`SELECT`, `JOIN`, `WHERE` are parts of SQL." | **Common standard** | Defined in the SQL standard, though function names, data types, and execution details still vary. |
| "`LIMIT 10` runs on every SQL DBMS." | **False** | SQL Server and Oracle use different pagination syntax. |
| "`schema` means the same thing in MySQL and PostgreSQL." | **False** | In MySQL, schema usually means database; PostgreSQL places schemas inside a database. |
| "Every system accepting `CHECK` rejects invalid values." | **False** | Must verify version, engine, and actual constraint enforcement. |
| "Having transactions makes two buyers on the last item always safe." | **False** | Update logic and concurrency/isolation handling must still be designed properly. |
| "Changing the driver is enough to switch DBMSs." | **Not guaranteed** | DDL, SQL dialects, data types, migrations, transactions, and operations may all require changes. |
| "Indexes make every query faster." | **False** | Benefits depend on query, data, and optimizer; indexes add write and storage overhead. |

## 12. Self-Check for Understanding

**Scenario A.** A document states: "`ON CONFLICT` is standard SQL so it works directly on MySQL." What is wrong with this claim?

**Suggested Answer:** `ON CONFLICT` is upsert syntax used by systems such as PostgreSQL and SQLite, whereas MySQL typically uses `ON DUPLICATE KEY UPDATE`. Always identify the DBMS, version, conflicting keys, and concurrency behavior before deciding.

**Scenario B.** A team defines a `FOREIGN KEY` in SQLite, yet the application still inserts records referencing non-existent customers. What should the team check?

**Suggested Answer:** Beyond table definitions and data, check **per-connection foreign key enforcement settings** (such as `PRAGMA foreign_keys`), the SQLite version, and the application's connection initialization path. Never assume declaring a foreign key means every connection enforces it.

**Scenario C.** Two DBMSs both support `DECIMAL`, `TRANSACTION`, and `INDEX`. Can they be treated as immediately interchangeable?

**Suggested Answer:** Not yet. Compare type semantics, precision, isolation levels, locking, constraint behavior, query costs, drivers, migrations, backups, and workload scalability. **Identical feature names are a starting point for comparison, not proof of compatibility.**

Whenever encountering a new term in DBMS documentation, classify it as: a **general concept**, **part of a common standard or interface**, or a **product-specific feature and name**. Then verify **version, configuration, and testable behavior**. Building this habit makes SQL easier to organize, avoids flawed design assumptions, and reduces risk when selecting or migrating database management systems.
