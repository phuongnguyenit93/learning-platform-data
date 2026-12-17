# Permanent Tables, Temporary Tables, and Data Lifetimes

When a sales system saves an order, that record must persist after the SQL statement finishes, after `COMMIT`, and after the application disconnects. Conversely, when an application computes intermediate revenue totals to export a report, it may only need an intermediate table **for a single session** or **for a single transaction**; keeping that intermediate table forever creates unnecessary data and administrative overhead.

This is a key distinction between a **permanent table** and a **temporary table** in a relational database management system (**RDBMS**). Properly understanding “temporary” goes beyond knowing the `CREATE TEMP TABLE` syntax—it requires understanding **how long the table object exists**, **whether data remains after `COMMIT`**, **which sessions can see the data**, and **what happens when the application uses a connection pool**.

This lesson belongs to the **Schema Objects** chapter of the **DATABASE_FUNDAMENTALS** module. Hands-on SQL examples use **PostgreSQL**; other systems such as SQL Server, MySQL, Oracle, and SQLite have different rules for temporary tables. This lesson clearly distinguishes PostgreSQL-specific behaviors from general concepts to avoid misapplication.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain permanent and temporary tables in terms of **table definition**, **data**, **access scope**, and **lifecycle**.
2. Distinguish a **connection session** from a **transaction** and an individual **statement**.
3. Predict whether data in permanent and temporary tables survives `COMMIT`, `ROLLBACK`, and session disconnection.
4. Practice the three PostgreSQL modes: `ON COMMIT PRESERVE ROWS`, `ON COMMIT DELETE ROWS`, and `ON COMMIT DROP`.
5. Create temporary tables from `SELECT`; use intermediate tables for multi-step queries, adding indexes or constraints when needed.
6. Distinguish temporary tables from **CTEs**, **derived tables**, **views**, **materialized views**, and **UNLOGGED tables**.
7. Identify risks related to **connection pooling**, table name shadowing, storage resources, permissions, and consistency.
8. Choose the appropriate object type based on storage and operational requirements rather than assuming “it is faster.”

## 2. A Table Is a Schema Object

In SQL, `CREATE TABLE` creates a **table object** with a name, columns, data types, and constraints. A table can contain rows or be empty, yet the **table definition** and the **stored rows** are two separate aspects.

Example of a permanent table:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);
```

Here:

- **Definition (schema/metadata):** the table named `customers` has `customer_id`, `full_name`, and a primary key.
- **Data (rows):** rows added via `INSERT`.
- **Access privileges:** which SQL roles can `SELECT`, `INSERT`, `UPDATE`, or `DELETE`.
- **Lifecycle:** the table persists across sessions and transactions until an administrative action alters or drops it.

A **schema** can also mean a **namespace** in an RDBMS, such as `public` in PostgreSQL. Do not confuse “schema” referring to the column structure of a table with the database namespace object; the word can be used in either sense depending on context.

## 3. Three Time Scopes: Statement, Transaction, and Session

To understand temporary tables, you need to separate these units:

| Unit | When does it start? | When does it end? | Example |
|---|---|---|---|
| **SQL statement** | When a SQL statement is executed | When the SQL statement completes or errors | A `SELECT` or `UPDATE` |
| **Transaction** | `BEGIN` or system autocommit | `COMMIT` or `ROLLBACK` | Updating order status and writing a log together |
| **Session** | When a database connection is established | When the physical connection session ends | A PostgreSQL connection from an application |

In PostgreSQL, if the application enables **autocommit**, each standalone statement typically runs in its own transaction and is committed upon success. With an explicit transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE order_id = 1001;

INSERT INTO audit_log (event_type)
VALUES ('order-1001-paid');

COMMIT;
```

Both the `UPDATE` and `INSERT` statements belong to **a single transaction**. This example only illustrates transaction scope; the `orders` and `audit_log` tables are not created here.

One **session** can contain **multiple transactions**. Ending a transaction **does not mean** ending the session. Conversely, when a physical connection is closed, there is no longer a session to retain temporary objects tied to that session.

```mermaid
flowchart LR
    S["Session A"] --> T1["Transaction 1"]
    S --> T2["Transaction 2"]
    S --> T3["Transaction 3"]
    T1 --> C1["COMMIT"]
    T2 --> R2["ROLLBACK"]
    T3 --> C3["COMMIT"]
```

Temporary tables can be configured to persist across **multiple transactions within a session** or only until the end of the **current transaction**, depending on how they are created and the RDBMS. That is why the word “temporary” alone cannot tell you the exact moment of removal.

## 4. Permanent Tables

A **permanent table** is a table whose definition and data are managed as a durable part of the database. It does not disappear when the creating session disconnects or after a `COMMIT`.

Example:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0)
);

INSERT INTO products (product_id, product_name, unit_price)
VALUES (501, 'Bàn phím', 350000);

COMMIT;
```

In an autocommit-enabled environment, `INSERT` may already be committed at the end of the statement; an explicit `COMMIT` when no transaction is open may be unnecessary. For clear hands-on practice, you can wrap `INSERT` inside `BEGIN ... COMMIT`.

After the **current session disconnects** and another session connects to the same database, if the user has appropriate privileges, the row `(501, 'Bàn phím', 350000)` can still be queried. The database is designed to preserve committed data across sessions and, according to the DBMS's recovery/durability mechanisms, across normal restarts.

Do not describe permanent tables as “immutable”:

- Data can be modified via `INSERT`, `UPDATE`, `DELETE`, and `TRUNCATE`.
- Structure can be modified via `ALTER TABLE`, or the object dropped via `DROP TABLE` with proper privileges.
- Uncommitted changes can be rolled back via `ROLLBACK`.
- Power loss, disk failure, durability settings, and backup strategies still affect data safety.

**Persistent** means **its lifecycle is not tied to a single connection session**, not that it can never be deleted.

## 5. What Is a Temporary Table?

A **temporary table** is a table provided by the RDBMS to store intermediate data with a **limited lifetime and visibility scope**, typically **one session** or **one transaction**.

Example in PostgreSQL:

```sql
CREATE TEMP TABLE temp_product_ids (
    product_id BIGINT PRIMARY KEY
);

INSERT INTO temp_product_ids (product_id)
VALUES (501), (502);
```

These rows are intended for intermediate work in the **current session**. Another PostgreSQL connection cannot directly query this session's temporary table as a shared table. When the session ends, the temporary table object is removed by default.

**Key points:**

- “Temporary” does not necessarily mean “the data lives in RAM.”
- “Temporary” does not mean “the data is deleted right after every statement.”
- “Temporary” does not mean “a temporary variable in application memory.”
- A temporary table still has a **name, columns, data types, rows, constraints, and potentially indexes**.
- The exact lifecycle depends on the RDBMS and the `ON COMMIT` clause or equivalent mechanism.

In PostgreSQL, two sessions can both create a temporary table named `temp_product_ids`, and each session gets **its own separate object**.

## 6. Comparing Permanent Tables and Temporary Tables

| Criterion | Permanent table | PostgreSQL temporary table |
|---|---|---|
| Basic syntax | `CREATE TABLE` | `CREATE TEMP TABLE` or `CREATE TEMPORARY TABLE` |
| Table definition | Persists until altered/dropped | Persists until **end of session** by default, unless `ON COMMIT DROP` |
| Data after `COMMIT` | Committed rows remain | **Depends on `ON COMMIT`**: preserve rows, delete rows, or drop table |
| Data after creating session ends | Remains, if committed and not deleted | Table and data are gone |
| Visibility scope | Sessions with appropriate privileges | Private to the creating session |
| Shared across multiple sessions | Possible | Not used as a shared table across sessions |
| Keys/constraints/indexes | Supported per table type and RDBMS | Supports many constraints and indexes; varies by RDBMS |
| Typical roles | Official transactions, catalogs, history | Intermediate results, per-session staging, multi-step reporting |
| Backup/recovery | Part of durable storage mechanisms | Not expected to exist after the session ends |
| Connection pool | Typically independent of the creating session | Requires strict management of physical sessions and cleanup |

The comparison table describes **PostgreSQL** in the last column. SQL Server, MySQL, Oracle, and SQLite may differ in naming, scope, or transaction-end behavior.

## 7. PostgreSQL: Three ON COMMIT Modes

In PostgreSQL, `ON COMMIT` controls the behavior of a **temporary table at transaction commit time**.

| Mode | Behavior at `COMMIT` | Does table object remain? | Do committed rows remain? |
|---|---|---|---|
| `ON COMMIT PRESERVE ROWS` | Keeps data | Yes, until end of session | **Yes** |
| `ON COMMIT DELETE ROWS` | Deletes all rows of the temporary table | Yes, until end of session | **No** |
| `ON COMMIT DROP` | Drops the temporary table object itself | **No** | No |

**PostgreSQL default:** `ON COMMIT PRESERVE ROWS` if no mode is specified.

The following three standalone examples illustrate each behavior. For convenient practice, run the commands within the **same PostgreSQL session** and use distinct temporary table names for each test.

### 7.1. PRESERVE ROWS: retain rows across multiple transactions in the same session

```sql
CREATE TEMP TABLE temp_preserved (
    value INTEGER NOT NULL
) ON COMMIT PRESERVE ROWS;

BEGIN;
INSERT INTO temp_preserved (value) VALUES (10), (20);
COMMIT;

-- Still in the connection session that created the table.
SELECT * FROM temp_preserved ORDER BY value;
```

Result:

| value |
|---:|
| 10 |
| 20 |

`COMMIT` ends the transaction, but **does not end the session**. Therefore, `temp_preserved` still exists and contains the two committed rows. If you run a new transaction in the **same session**, you can still read or modify those two rows.

Once the physical session ends, this temporary table **no longer exists for subsequent sessions to read**.

### 7.2. DELETE ROWS: keep the table, delete all rows at transaction end

```sql
CREATE TEMP TABLE temp_cleared (
    value INTEGER NOT NULL
) ON COMMIT DELETE ROWS;

BEGIN;
INSERT INTO temp_cleared (value) VALUES (30), (40);

-- Inside the transaction: two rows exist.
SELECT COUNT(*) AS count_before_commit FROM temp_cleared;

COMMIT;

-- The table still exists, but is now empty.
SELECT COUNT(*) AS count_after_commit FROM temp_cleared;
```

Logical result:

| Point in time | Row count |
|---|---:|
| Before `COMMIT` | 2 |
| After `COMMIT` | 0 |

This mode is suitable when you want to keep the **temporary table structure** for use across multiple transactions in the same session, while each transaction starts with **empty data** after the previous commit.

**Note on autocommit:** If you create a table with `ON COMMIT DELETE ROWS` and run standalone `INSERT` statements without an enclosing `BEGIN ... COMMIT`, each successful `INSERT` can commit immediately and the rows will be deleted before the next `SELECT` runs. To inspect data during processing, you must understand transaction boundaries.

### 7.3. DROP: drop the table object immediately on commit

```sql
BEGIN;

CREATE TEMP TABLE temp_dropped (
    value INTEGER NOT NULL
) ON COMMIT DROP;

INSERT INTO temp_dropped (value) VALUES (50);

-- The table exists inside the transaction.
SELECT * FROM temp_dropped;

COMMIT;

-- From here on, temp_dropped is dropped; the following query will error.
-- SELECT * FROM temp_dropped;
```

In this mode, both **the definition and the data** are removed on `COMMIT`.

**Important practical warning:** With autocommit enabled, creating an `ON COMMIT DROP` table as a standalone `CREATE TEMP TABLE` statement causes the table to be dropped **at the very end of the CREATE statement's transaction**. Always start with `BEGIN` and end with `COMMIT` after finishing the work.

### 7.4. DROP is not DELETE ROWS

These two statements are **different**:

```sql
CREATE TEMP TABLE temp_a (id INTEGER) ON COMMIT DELETE ROWS;
CREATE TEMP TABLE temp_b (id INTEGER) ON COMMIT DROP;
```

`temp_a` keeps its definition (but is empty after commit), whereas `temp_b` disappears after commit. If the application tries to `INSERT` into `temp_b` in a later transaction without recreating it, it will hit a **table does not exist** error.

### 7.5. What happens on ROLLBACK?

`ROLLBACK` undoes changes in an uncommitted transaction according to PostgreSQL transaction rules. Example:

```sql
CREATE TEMP TABLE temp_rollback_demo (
    value INTEGER NOT NULL
) ON COMMIT PRESERVE ROWS;

INSERT INTO temp_rollback_demo (value) VALUES (100);

BEGIN;

INSERT INTO temp_rollback_demo (value) VALUES (200);

SELECT * FROM temp_rollback_demo ORDER BY value;
-- Inside the transaction, both 100 and 200 are present.

ROLLBACK;

SELECT * FROM temp_rollback_demo ORDER BY value;
-- After rollback, only 100 remains.
```

Here, the table was created and populated with row 100 **before** starting the demonstration transaction; row 200 was inserted inside the rolled-back transaction, so it does not exist afterward.

If you create **the temporary table object itself inside a transaction** and then `ROLLBACK` that transaction, PostgreSQL also undoes the `CREATE TEMP TABLE` operation. Do not equate `ROLLBACK` with `ON COMMIT DELETE ROWS` or `ON COMMIT DROP`: `ON COMMIT` modes govern behavior **upon committing a transaction**, and do not replace rollback mechanics.

## 8. Visualizing Table and Row Lifecycles

In summary:

```mermaid
sequenceDiagram
    participant A as Session A
    participant DB as PostgreSQL
    participant B as Session B
    A->>DB: CREATE TEMP TABLE t (ON COMMIT PRESERVE ROWS)
    A->>DB: BEGIN; INSERT INTO t; COMMIT;
    A->>DB: SELECT FROM t
    DB-->>A: Returns committed rows
    B->>DB: SELECT FROM t
    DB-->>B: Session A's temp table t does not exist in B's scope
    A->>DB: Physical connection closes
    Note over DB: Session A's temp table t is dropped
```

The diagram above uses PostgreSQL's default mode. With `ON COMMIT DELETE ROWS`, rows are deleted on `COMMIT`; with `ON COMMIT DROP`, the entire table is dropped on `COMMIT`.

### Persistent data vs. session-scoped data

```text
PERMANENT TABLE
CREATE TABLE -> INSERT -> COMMIT -> session closes -> new session can SELECT

TEMP TABLE (PRESERVE ROWS)
CREATE TEMP  -> INSERT -> COMMIT -> same session can SELECT
                                      -> session closes -> table is gone

TEMP TABLE (DELETE ROWS)
CREATE TEMP  -> INSERT -> COMMIT -> table remains, rows are deleted

TEMP TABLE (DROP)
BEGIN -> CREATE TEMP -> INSERT -> COMMIT -> table no longer exists
```

This is the core mental model of this lesson: **when a row ceases to exist depends not only on the data type, but also on the object storing it and session/transaction boundaries**.

## 9. Hands-On: Permanent Sales Data and Temporary Tables for Reporting

In this section, we create **persistent** source data and then use a temporary table to process intermediate results. Commands use PostgreSQL and assume the practice database **does not already contain `customers`, `orders`, and `order_items`**.

### 9.1. Create permanent tables

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    ordered_on DATE NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Primary keys and foreign keys protect uniqueness and referential integrity. Permanent tables serve as the **authoritative data source** for orders, not merely an intermediate scratch area.

### 9.2. Insert source data

```sql
INSERT INTO customers (customer_id, full_name)
VALUES
    (101, 'An'),
    (102, 'Bình'),
    (103, 'Chi');

INSERT INTO orders (order_id, customer_id, ordered_on, status)
VALUES
    (1001, 101, DATE '2026-12-01', 'PAID'),
    (1002, 101, DATE '2026-12-02', 'NEW'),
    (1003, 102, DATE '2026-12-03', 'PAID');

INSERT INTO order_items
    (order_id, line_no, quantity, unit_price)
VALUES
    (1001, 1, 2, 125000),
    (1001, 2, 1,  80000),
    (1002, 1, 3,  20000),
    (1003, 1, 1, 250000);
```

Order totals from line items:

| Order | Status | Line-item total |
|---:|---|---:|
| 1001 | PAID | 330.000 |
| 1002 | NEW | 60.000 |
| 1003 | PAID | 250.000 |

Customer 101 (An) has one paid order totaling **330.000**; customer 102 (Bình) has one paid order totaling **250.000**; customer 103 (Chi) has no orders yet.

### 9.3. Create a temporary table from SELECT results

Suppose a reporting session only needs totals for **paid orders**. In PostgreSQL, you can write:

```sql
CREATE TEMP TABLE temp_paid_order_totals
ON COMMIT PRESERVE ROWS
AS
SELECT
    o.order_id,
    o.customer_id,
    SUM(i.quantity * i.unit_price)::NUMERIC(14, 2)
        AS order_amount
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY o.order_id, o.customer_id;
```

The temporary table holds the computed results:

| order_id | customer_id | order_amount |
|---:|---:|---:|
| 1001 | 101 | 330000.00 |
| 1003 | 102 | 250000.00 |

`temp_paid_order_totals` is visible **only within the session that created it**. It does not modify `orders` or `order_items`.

Once created, you can reuse these results for subsequent reporting steps in the same session, such as total spending per customer:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(t.order_id) AS paid_order_count,
    COALESCE(SUM(t.order_amount), 0)::NUMERIC(14, 2)
        AS paid_amount
FROM customers AS c
LEFT JOIN temp_paid_order_totals AS t
    ON t.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Result:

| customer_id | full_name | paid_order_count | paid_amount |
|---:|---|---:|---:|
| 101 | An | 1 | 330000.00 |
| 102 | Bình | 1 | 250000.00 |
| 103 | Chi | 0 | 0.00 |

### 9.4. Why use a TEMP TABLE instead of querying directly?

If an intermediate aggregated result is reused **multiple times within the same session**, or needs an index added before further processing, a temporary table may be appropriate. However, if the result is needed **only once**, a `WITH` query or simple subquery may be easier to manage.

Temporary tables incur extra work: creating the object, writing data, sometimes indexing, and cleanup. **Do not assume a temporary table is automatically faster than a `JOIN` or CTE**; actual benefit depends on data volume, reuse frequency, and execution plans.

### 9.5. Temporary tables created with AS SELECT do not automatically copy all constraints

`CREATE TEMP TABLE ... AS SELECT ...` creates columns from the query output, but **do not assume primary keys, foreign keys, indexes, or triggers from source tables are copied** to the temporary table.

If you need to guarantee that `order_id` appears only once in the temporary table, you can add an appropriate constraint:

```sql
ALTER TABLE temp_paid_order_totals
ADD CONSTRAINT temp_paid_order_totals_pk
PRIMARY KEY (order_id);
```

This constraint matches a query grouped by `order_id` and the sample data. If actual results had two rows with the same `order_id`, adding the PK would fail. Understand the result structure before adding constraints rather than adding PKs out of habit.

### 9.6. Source changes do not automatically update temporary data

Suppose after creating `temp_paid_order_totals`, a session with privileges updates order 1002's `orders.status` to `PAID`:

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = 1002;
```

The temporary table `temp_paid_order_totals` **does not automatically re-run its original `SELECT`**. It still holds the snapshot captured when `CREATE TEMP TABLE AS` ran; if fresh numbers are needed, you must **rebuild/synchronize** the temporary table per application rules.

To return the example to its initial state, you can revert it:

```sql
UPDATE orders
SET status = 'NEW'
WHERE order_id = 1002;
```

Do not rely on stale temporary table data for transactional decisions requiring current state without re-verifying against the source.

## 10. Managing Temporary Table Lifecycles Within a Session

### 10.1. How do reading, deleting rows, and dropping the table differ?

These three operations are not synonymous:

```sql
-- Read-only.
SELECT COUNT(*) FROM temp_paid_order_totals;

-- Remove all rows while keeping the table definition.
TRUNCATE TABLE temp_paid_order_totals;

-- Remove the temporary table object itself.
DROP TABLE temp_paid_order_totals;
```

`TRUNCATE` empties the temporary table without removing the object. `DROP TABLE` removes the table name and structure from the session.

**Run these sequentially only if you actually want to remove the sample data.** Once `DROP TABLE` has run, any subsequent query against that table must recreate it or use another name.

### 10.2. Should temporary tables be cleaned up proactively?

In PostgreSQL, temporary tables are automatically dropped by default when the physical session ends. However, if a connection remains open for a long time, temporary tables can continue occupying space and holding names in that session. Therefore, for workflows that run repeatedly on the same connection, consider:

- `DROP TABLE` when no longer needed.
- `TRUNCATE` and reload if you want to reuse the structure.
- `ON COMMIT DELETE ROWS` or `ON COMMIT DROP` when the desired lifecycle is tied to a transaction.
- Naming conventions that avoid collisions and shadowing important tables.

Within a session that already has a temporary table of a given name, running `CREATE TEMP TABLE that_name` again typically raises **relation already exists**. Using `CREATE TEMP TABLE IF NOT EXISTS` does not guarantee that **the existing structure and leftover data match what this run expects**; dropping and recreating explicitly is often clearer.

## 11. Visibility Scope: One Session vs. Another

With permanent tables, other users can read them if granted privileges and subject to transaction isolation levels. With PostgreSQL temporary tables, **the creating connection session owns the temporary table's scope**.

### Illustrating two independent sessions

**Session A:**

```sql
CREATE TEMP TABLE temp_session_note (
    note TEXT
);

INSERT INTO temp_session_note(note)
VALUES ('Chỉ dùng trong phiên A');

SELECT * FROM temp_session_note;
```

**Session B (another PostgreSQL connection):**

```sql
-- If B has not created its own table with the same name, this
-- query cannot see A's temporary table.
SELECT * FROM temp_session_note;
```

Session B **cannot** see Session A's `temp_session_note`. However, B can freely create **its own separate temporary table also named `temp_session_note`** with its own data.

Therefore:

- Temporary tables are not a place to share results across multiple applications or multiple application servers.
- Two sessions can process intermediate data without overwriting each other's temporary tables just because they share the same name.
- Session isolation **does not replace** access control on the underlying permanent source tables.

### A session and a user are not the same concept

One database account can open **multiple sessions**. Each session still has its own temporary table scope. Conversely, a session managed by a connection pool can be reused sequentially for **many application requests**, even when those requests belong to different end users. This is a critical operational issue covered in section 16.

## 12. Where Does PostgreSQL Place Temporary Tables in Namespaces?

PostgreSQL creates a session's temporary tables in a dedicated **temporary schema**, commonly referenced via the `pg_temp` alias in that session. It does not create a shared `public.temp_name`.

One consequence to remember is **name collision**.

Suppose the database already has a permanent table:

```sql
CREATE TABLE public.reports (
    report_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL
);
```

Then in a session:

```sql
CREATE TEMP TABLE reports (
    report_id BIGINT,
    title TEXT
);

INSERT INTO reports VALUES (1, 'Bản nháp riêng phiên');
```

When writing `SELECT * FROM reports` without a schema prefix, PostgreSQL can prioritize the temporary table `reports` during relation name resolution. That causes serious confusion if the SQL author thinks they are querying `public.reports`.

To explicitly refer to the permanent table, use:

```sql
SELECT * FROM public.reports;
```

To explicitly refer to the current session's temporary table:

```sql
SELECT * FROM pg_temp.reports;
```

**Recommendation:** Name temporary tables differently from business tables—for example, starting with `temp_` or `tmp_`—and use explicit schema-qualified names when accessing critical permanent tables.

A temporary table can shadow a permanent table's name within a session, but it **does not delete** the permanent table. Once the temporary table is dropped, an unqualified query resolves back to the permanent table—another reason to avoid reusing names unnecessarily.

## 13. Constraints, Indexes, and Data Types on Temporary Tables

A temporary table is still **a structured relation**, not an arbitrary array.

```sql
CREATE TEMP TABLE temp_validation (
    item_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0)
) ON COMMIT PRESERVE ROWS;

INSERT INTO temp_validation (item_id, quantity, amount)
VALUES (1, 2, 50000);

-- Run separately to observe the CHECK error.
-- INSERT INTO temp_validation VALUES (2, -1, 10000);
```

Here, `PRIMARY KEY`, `NOT NULL`, and `CHECK` still validate inserted rows. Even though the data is session-scoped, **intermediate data itself may need integrity** if it goes through multiple transformation steps.

### 13.1. Can indexes exist on temporary tables?

PostgreSQL allows creating indexes on temporary tables:

```sql
CREATE INDEX temp_validation_amount_idx
ON temp_validation (amount);
```

This index serves operations on `temp_validation` in the current session and is dropped when the temporary table is dropped. However, building an index consumes time and storage. For a small temporary table read only once, an index may **not be worth the cost**.

### 13.2. Query statistics

PostgreSQL does not automatically maintain temporary tables with **autovacuum** the way it does permanent tables; therefore, for a temporary table holding large amounts of data, after loading substantial rows you may need to run:

```sql
ANALYZE temp_paid_order_totals;
```

to provide statistics to the query planner. Do not run `ANALYZE` just because “every temp table must have it”; its cost and value depend on table size, data distribution, and subsequent queries.

**Important:** The same temporary table can receive different data across runs. Old statistics may not reflect new data after a `TRUNCATE` and reload; when tuning, re-evaluate after major data changes.

### 13.3. Temporary tables do not necessarily reside in RAM

PostgreSQL may use buffers, memory, and disk storage for temporary table operations. The `TEMP TABLE` concept describes **object lifecycle and scope**, not a guarantee that all rows stay in memory.

Additionally, temporary files used by the optimizer to sort or hash-join large datasets are **not** user-created temporary tables from `CREATE TEMP TABLE`. These are two different resources despite sharing the word “temp.”

## 14. Temporary Tables vs. Other Non-Persistent Constructs

### 14.1. Derived table

A subquery in `FROM` creates an intermediate representation **scoped to a single query**:

```sql
SELECT
    t.order_id,
    t.order_amount
FROM (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_amount
    FROM order_items
    GROUP BY order_id
) AS t
WHERE t.order_amount > 100000
ORDER BY t.order_id;
```

`t` is a **derived table alias**. It is not a temporary table that persists after the `SELECT`. A subsequent query cannot run `SELECT * FROM t` because `t` is only a name within the current SQL statement.

### 14.2. Common Table Expression (CTE)

`WITH` names an intermediate result set or query referenced **within one SQL statement**:

```sql
WITH order_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS order_amount
    FROM order_items
    GROUP BY order_id
)
SELECT order_id, order_amount
FROM order_totals
WHERE order_amount >= 100000
ORDER BY order_id;
```

After the statement finishes, `order_totals` **does not become a table object for the session to reuse**. PostgreSQL may inline or materialize a CTE depending on the execution plan, but that **does not make a CTE a named SQL temporary table persisting across statements**.

If results need to be reused across multiple SQL statements, consider a temporary table, view, or another suitable option.

### 14.3. Ordinary VIEW

A `VIEW` stores **a query definition** as a schema object. In PostgreSQL, an ordinary view **does not store a physical copy of result rows like a table**:

```sql
CREATE VIEW paid_orders AS
SELECT order_id, customer_id, ordered_on
FROM orders
WHERE status = 'PAID';
```

`paid_orders` keeps its definition across sessions until altered or dropped, while returned rows reflect querying the underlying sources according to read-time consistency rules. A view differs from a temporary table that **stores an intermediate set of rows**.

### 14.4. MATERIALIZED VIEW

A `MATERIALIZED VIEW` in PostgreSQL stores **query results physically**, enabling reuse and requiring an appropriate refresh mechanism:

```sql
CREATE MATERIALIZED VIEW paid_order_counts AS
SELECT customer_id, COUNT(*) AS paid_order_count
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

When source tables change, PostgreSQL materialized views **do not automatically update on each `INSERT` or `UPDATE`**. You must run:

```sql
REFRESH MATERIALIZED VIEW paid_order_counts;
```

via an appropriate workflow. A materialized view's definition and data have a longer lifecycle than a session temporary table, unless dropped or altered. The primary differences here are **cross-session reusability and refresh responsibility**.

### 14.5. UNLOGGED TABLE in PostgreSQL

PostgreSQL provides `UNLOGGED TABLE`:

```sql
CREATE UNLOGGED TABLE import_staging (
    batch_id BIGINT,
    raw_payload TEXT
);
```

This is a table type that **does not write WAL for data the way permanent tables do** in order to reduce certain write overhead, but it is **not a session-scoped temporary table**. Its definition and data can be accessed across multiple sessions with appropriate privileges.

**Important limitation:** Data in an `UNLOGGED TABLE` does not have the same crash-safety guarantees as permanent tables; PostgreSQL may automatically truncate unlogged table data after a crash recovery or unclean shutdown. Unlogged table contents are also not replicated to standbys via standard streaming replication. Do not use unlogged tables as the sole copy of irrecoverable data.

**Do not equate these three concepts:**
- `TEMP TABLE`: session/transaction-scoped visibility and lifecycle.
- `UNLOGGED TABLE`: changes logging and recovery guarantees, not session-scoped.
- `MATERIALIZED VIEW`: stores query results for reuse, must be refreshed according to rules.

### 14.6. Summary comparison table

| Construct | Named object after statement? | Physical data for reuse? | Typical scope |
|---|---|---|---|
| Permanent table | Yes | Yes | Cross-session, until dropped |
| PostgreSQL temporary table | Yes, if session/`ON COMMIT` retains it | Yes | Session or transaction |
| Derived table | No | Not as an independent named table | Current query |
| CTE | Not as a separate schema object | May materialize internally, not stored as a standalone SQL table | Current query |
| Ordinary `VIEW` | Yes, stores definition | Normally does not store result rows | Cross-session |
| `MATERIALIZED VIEW` | Yes | Yes, requires refresh | Cross-session |
| `UNLOGGED TABLE` | Yes | Yes, but less crash-safe | Cross-session, risk of data loss after crash |

## 15. Concurrent Updates and Consistency of Temporary Data

### 15.1. Isolation from other sessions' temporary tables

Not sharing temporary tables between sessions avoids **direct contention on the same per-session temporary table**. However, if two sessions both read or update the same permanent `orders` table, they are still governed by:

- Transaction isolation levels.
- Locks and write conflicts.
- Referential integrity, `UNIQUE`, `CHECK`, and data constraints.
- Rules governing when queries read committed or changing data.

Temporary tables **do not eliminate** the need for proper transaction management on source data.

### 15.2. Temporary tables can hold stale results

`temp_paid_order_totals` in section 9 stores the query result from when it was created. If `orders` or `order_items` change afterward, the temporary table does not know automatically.

For example, suppose a report uses a temporary table to check whether an order has enough inventory. If a decision relies on temporary cached numbers without re-checking inventory data inside an appropriate transaction, the system can still oversell. **A temporary table is an intermediate storage vehicle; it does not automatically guarantee freshness or business atomicity.**

### 15.3. Does creating a temporary table inside a transaction allow rollback?

In PostgreSQL, creating and modifying temporary tables participates in the DBMS's transaction mechanism. Example:

```sql
BEGIN;

CREATE TEMP TABLE temp_created_in_tx (
    value INTEGER
);

INSERT INTO temp_created_in_tx VALUES (1);

ROLLBACK;

-- After ROLLBACK, the CREATE TEMP TABLE itself is also undone.
-- SELECT * FROM temp_created_in_tx; -- will error if no other table with that name exists.
```

Points to distinguish:

- `ROLLBACK` undoes changes **within the current transaction**.
- `ON COMMIT DELETE ROWS`/`DROP` controls behavior **at `COMMIT`**.
- Ending the **session** removes session-bound temporary tables even after many committed transactions.

## 16. Connection Pools: Common Pitfalls with Temporary Tables

Many applications use a **connection pool** to reuse connections to the RDBMS. When an application request “closes a connection” in code, it may simply **return the physical connection to the pool** rather than actually ending the PostgreSQL session.

This creates two opposite risks:

### Risk A: assuming the temporary table disappeared when it still exists

Request 1 creates `temp_user_results` and inserts data into it. After the request finishes, the physical connection is returned to the pool while the session **remains alive**. Request 2 may later be assigned that exact same connection.

If the temporary table used `ON COMMIT PRESERVE ROWS` and was not dropped, Request 2 may encounter:

- The temporary table name already exists.
- Leftover intermediate data from the previous request.
- Risk of leaking data between requests if the application shares a database role and does not sanitize sessions carefully.

Never assume “HTTP request ends = PostgreSQL session ends.”

### Risk B: expecting to reuse a temporary table but getting a different session

Request 1 runs on connection A and creates a temporary table. The next request gets connection B from the pool. B **does not have** A's temporary table, so `SELECT ... FROM temp_user_results` fails with relation not found.

Therefore, temporary tables **are not a place to store web user session state across HTTP requests** unless the application explicitly pins a dedicated physical DB connection with an appropriate lifecycle; ordinarily, another state storage model should be used.

### 16.1. Transaction pooling

Some poolers such as **PgBouncer** offer **transaction pooling** mode, where consecutive transactions of the same logical connection may execute on **different physical PostgreSQL connections**. Keeping a temporary table **across multiple transactions** via `ON COMMIT PRESERVE ROWS` does not fit that assumption.

A safer approach when temporary tables are genuinely needed is to keep **all work depending on the temporary table within one explicit transaction** using `ON COMMIT DROP`, and verify the pooler's limitations and configuration. However, not all session-level object usages are supported across all pooling modes; consult the specific pooler's documentation.

### 16.2. Design tips for pooled applications

- Prefer **CTEs/subqueries** if intermediate results are only needed in a single statement.
- When using temporary tables, explicitly define whether the **lifecycle is transaction-scoped or session-scoped**.
- When using `ON COMMIT DROP`, create and consume the table within **the same explicit transaction**.
- If a temporary table spans more than one transaction, ensure the physical session is pinned for the entire unit of work and cleaned up before reuse.
- Do not put sensitive data in an indefinitely retained session temporary table without cleanup policies and access testing.
- Test actual behavior at the application and pool layers, not just in a standalone SQL console.

## 17. When Should You Use Permanent Tables, Temporary Tables, or CTEs?

### Use a permanent table when

- Data consists of **official records** that must persist across sessions and application restarts.
- Different processes/applications must **share data** with appropriate access controls.
- Long-term constraints, history, backups, auditing, and recovery mechanisms are needed.
- Data drives business decisions such as orders, customers, inventory, and payments.

### Use a temporary table when

- There are **multiple transformation steps** within a single session/transaction.
- A large intermediate set is **reused multiple times** within the same unit of work.
- You need to temporarily add indexes or inspect intermediate structure before proceeding.
- You want to avoid **mixing** per-session intermediate data in a shared table.
- You can clearly control the table lifecycle, cleanup, and connection pool compatibility.

### Use a CTE or derived table when

- Only a **single query** needs the intermediate result.
- You want to express a query in readable logical steps without creating a table object that persists past the statement.
- You do not need to re-query the intermediate result across multiple independent statements.
- You can let the RDBMS optimizer decide how to compute, materialize, or inline it.

### Use a VIEW or MATERIALIZED VIEW when

- You need to **reuse a query definition** across sessions: consider `VIEW`.
- You need to store query results for repeated reads and have a **refresh** strategy: consider `MATERIALIZED VIEW`.
- Multiple users/services need to query a shared derived source rather than per-session private data.

### Quick decision table

| Need | Reasonable initial choice | What to verify |
|---|---|---|
| Store orders durably | Permanent table | PK, FK, transactions, backups |
| Intermediate transformation in one `SELECT` | CTE or subquery | SQL logic, optimizer plan |
| Multiple SQL statements in one session sharing intermediate results | `TEMP TABLE` | Session lifecycle, cleanup and reload |
| Need results only until the end of one transaction | `TEMP TABLE ... ON COMMIT DROP` | `BEGIN ... COMMIT`, pooling |
| Keep table structure across transactions, clear rows each time | `ON COMMIT DELETE ROWS` | Autocommit/pool compatibility |
| Share results across multiple sessions | Permanent table or shared object with explicit lifecycle | Permissions, TTL/deletion, consistency level |
| Query logic reused in many places, always reflecting source data | `VIEW` | Read-time query cost |
| Repeatedly read report, batch-refreshed numbers acceptable | `MATERIALIZED VIEW` | Latency, refresh schedule, reconciliation |

There is no universal rule that **temporary tables are always faster than permanent tables** or **CTEs are always better than temporary tables**. Choose by functionality first, then measure performance when an actual bottleneck exists.

## 18. Performance, Resources, and Administration

### 18.1. Object creation and removal overhead

`CREATE TEMP TABLE` and `DROP TABLE` still perform operations on system metadata. Creating many temporary tables inside query loops can increase object-management overhead, not just data cost.

If a request processes a handful of rows and runs one `SELECT`, creating a temporary table each time can be more expensive than using a CTE or passing parameters properly.

### 18.2. Storage, disk writes, and indexes

A large temporary table can consume significant storage space. Building indexes, running `ORDER BY`, `JOIN`, and updating rows in a temporary table still require resources.

In PostgreSQL, `temp_buffers` is a parameter related to buffers for temporary tables; it **does not mean every temporary table is forced to stay completely in memory**. Parameter tuning must be based on measurement and system administration, not a blanket optimization trick.

### 18.3. Backup and recovery

Committed permanent tables are managed by the system's storage and backup mechanisms. Session temporary tables are designed for intermediate data and should not be the **sole copy of non-reproducible data**.

If an intermediate result must survive crashes or span process runs for operator review, consider a **permanent staging table with batch keys, processing statuses, and retention cleanup policies** rather than relying on a session temporary table.

### 18.4. Authorization

Permanent tables require role-based privileges. In PostgreSQL, creating temporary tables can depend on the `TEMPORARY` privilege on the database; the ability to create temporary tables **does not allow** bypassing access controls on source data.

For example, a user granted permission to create temporary tables but **lacking `SELECT` privilege on `orders`** cannot run `CREATE TEMP TABLE ... AS SELECT * FROM orders` to bypass access control.

When designing ETL pipelines or applications handling sensitive data, check permissions, shared accounts, access logs, and post-run data cleanup.

## 19. Differences Across DBMSs

Do not copy one system's temporary table syntax and behavior to another without checking version documentation.

| DBMS | Common form | Points to note |
|---|---|---|
| **PostgreSQL** | `CREATE TEMP TABLE`; `ON COMMIT PRESERVE ROWS/DELETE ROWS/DROP` | Session-private temp tables; preserves rows across `COMMIT` by default; pooling affects reuse |
| **MySQL** | `CREATE TEMPORARY TABLE` | Session-scoped temp tables; does not default to PostgreSQL's set of `ON COMMIT` modes; check transaction behavior per storage engine |
| **SQL Server** | Local temp tables `#name` and global temp tables `##name` | Scope and lifecycle depend on temp table type, session, and execution context |
| **Oracle** | `GLOBAL TEMPORARY TABLE` with `ON COMMIT DELETE ROWS` or `PRESERVE ROWS` | **Table definition can be persistent**, while data is temporary per transaction/session; differs from PostgreSQL's model |
| **SQLite** | Objects in the temporary schema, can use `CREATE TEMP TABLE` | Scope tied to the SQLite connection, distinct from a client-server RDBMS connection |
| **Other systems** | Product-specific syntax/object types | Check limits on transactions, permissions, locks, indexes, and lifecycles |

In particular, **global temporary table** does not have one uniform meaning across all systems. In Oracle, a `GLOBAL TEMPORARY TABLE` is a **shared definition** with session/transaction-private temporary data; in SQL Server, `##global_temp` has different sharing and cleanup rules. Thus, the word “global” alone is not enough to infer data privacy or persistence.

The PostgreSQL examples in this lesson are not drop-in portable standards. When switching systems, verify both **syntax and semantics**, not just function names.

## 20. Common Errors and Misconceptions

| Misconception or error | Consequence | Correct understanding and fix |
|---|---|---|
| “Temporary tables always disappear after `COMMIT`.” | Wrong prediction of data state | PostgreSQL defaults to `PRESERVE ROWS`; check the `ON COMMIT` mode |
| “Temporary tables always live in RAM.” | Misjudging resource usage | TEMP describes lifecycle/scope, not a guarantee of physical placement |
| “`COMMIT` closes the connection.” | Confusing transaction with session | `COMMIT` only commits the transaction; the session usually remains open |
| “Ending an HTTP request deletes temporary tables.” | Data/table name leaks across connection pools | Distinguish returning a connection to the pool from closing the physical session |
| “Session A's temporary table can be used in Session B.” | Table not found error | PostgreSQL temporary tables are private per session |
| “`ON COMMIT DROP` works across multiple autocommit statements.” | Table vanishes right after `CREATE` | Wrap inside `BEGIN ... COMMIT` |
| “`ON COMMIT DELETE ROWS` drops the table definition too.” | Confusion over why the table name still exists | This mode only empties rows at transaction end |
| “`CREATE TEMP TABLE AS SELECT` copies all source table constraints.” | Intermediate results can be duplicated/invalid | Declare explicit checks if needed |
| “Temporary tables are durable data sources.” | Data lost when session ends | Store important records in permanent tables |
| “Temporary tables are always faster than CTEs.” | Can add overhead instead of benefit | Measure queries; use CTEs for single statements when suitable |
| “Temporary tables do not need indexes or statistics.” | Queries on large intermediate sets can perform poorly | Consider indexes and `ANALYZE` after loading |
| “A temporary table with the same name replaces the permanent table.” | Querying the wrong object or shadowing names | Use distinct names and schema-qualified references |
| “UNLOGGED means TEMP.” | Misunderstanding scope and crash recovery | UNLOGGED is a logging/durability mode, not session scope |
| “Temporary tables update automatically when source tables change.” | Reports use stale data | Recreate/synchronize results when fresh data is required |

## 21. Practice Exercises

### Exercise 1. Predicting a permanent table's lifecycle

In PostgreSQL, a program creates the permanent table `customers`, inserts data, and executes `COMMIT`. It then closes the connection. A second program connects to the same database with `SELECT` privileges.

**Question:** Do the table and data still exist?

**Answer:** **Yes**, provided the table has not been dropped/altered and the data committed successfully. Permanent tables do not depend on the lifecycle of the connection that created them.

### Exercise 2. PRESERVE ROWS

Run within a single session:

```sql
CREATE TEMP TABLE temp_test_a (id INTEGER)
ON COMMIT PRESERVE ROWS;

BEGIN;
INSERT INTO temp_test_a VALUES (1), (2);
COMMIT;

SELECT COUNT(*) FROM temp_test_a;
```

**Question:** What is the result?

**Answer:** **2**. `COMMIT` does not delete data under `PRESERVE ROWS`; the table still exists in the current session.

### Exercise 3. DELETE ROWS

```sql
CREATE TEMP TABLE temp_test_b (id INTEGER)
ON COMMIT DELETE ROWS;

BEGIN;
INSERT INTO temp_test_b VALUES (1), (2), (3);
COMMIT;

SELECT COUNT(*) FROM temp_test_b;
```

**Answer:** **0**. The table definition remains, but the data is deleted at the end of the transaction.

### Exercise 4. DROP

```sql
BEGIN;

CREATE TEMP TABLE temp_test_c (id INTEGER)
ON COMMIT DROP;

INSERT INTO temp_test_c VALUES (1);

COMMIT;
```

**Question:** Can you run `SELECT * FROM temp_test_c` after `COMMIT`?

**Answer:** **No**; the table object has been dropped. To use it again, you must recreate it in another transaction.

### Exercise 5. Two independent sessions

Session A runs `CREATE TEMP TABLE temp_x (id INTEGER)` and inserts a row. Session B opens another PostgreSQL connection and creates no tables.

**Question:** Can Session B run `SELECT * FROM temp_x` to read A's data?

**Answer:** **No**. A's temporary table is a session-private object. If B happens to have a permanent table named `temp_x` in another schema, name resolution does not mean B is reading A's temporary table; distinguish the objects clearly.

### Exercise 6. CTE or TEMP TABLE?

A report only needs the aggregated result of `order_items` **once** inside a single `SELECT` statement. The report does not need to reuse the data across multiple statements.

**Question:** Which option should be tried first?

**Answer:** **A CTE or derived table**, because there is no need to create a temporary table object persisting past the statement. Only evaluate a temporary table if repeated computation bottlenecks appear or multiple steps are required.

### Exercise 7. Connection pool

Request A runs `CREATE TEMP TABLE temp_user_results ... ON COMMIT PRESERVE ROWS` and returns the connection to the pool without dropping the table. Request B receives that exact physical connection.

**Question:** What can happen?

**Answer hint:** B may see the leftover temporary table and data; recreating the same name may fail. Clean up sessions, use an appropriate transaction lifecycle, or choose a different intermediate storage approach.

### Exercise 8. Distinguishing SQL objects

Match each object with its description:

1. `VIEW`
2. `MATERIALIZED VIEW`
3. `TEMP TABLE`
4. `UNLOGGED TABLE`

Descriptions:

A. A query definition reusable across sessions, typically without storing result rows separately.

B. Query results stored physically and requiring refresh via an appropriate mechanism.

C. Data/object lifecycle typically bounded by session/transaction.

D. Data less protected by WAL, lacking the same crash-safety level, yet not bounded by session.

**Answer:** **1–A, 2–B, 3–C, 4–D**.

### Exercise 9. Predicting behavior under autocommit

A PostgreSQL application has autocommit enabled and runs separately:

```sql
CREATE TEMP TABLE temp_auto (id INTEGER) ON COMMIT DELETE ROWS;
INSERT INTO temp_auto VALUES (10);
SELECT COUNT(*) FROM temp_auto;
```

**Question:** What will `COUNT(*)` usually return?

**Answer:** **0**. The `INSERT` runs in an automatically committed transaction; `ON COMMIT DELETE ROWS` clears rows immediately on commit. If you need to read the data before it is cleared, use an explicit transaction.

### Exercise 10. ROLLBACK vs. COMMIT

```sql
CREATE TEMP TABLE temp_test_d (id INTEGER)
ON COMMIT PRESERVE ROWS;

INSERT INTO temp_test_d VALUES (1);

BEGIN;
INSERT INTO temp_test_d VALUES (2);
ROLLBACK;

SELECT * FROM temp_test_d ORDER BY id;
```

**Answer:** Only **`id = 1`** remains. `ROLLBACK` undoes row 2 inserted in the aborted transaction; it does not remove rows that existed prior to the transaction.

### Exercise 11. Cleaning up temporary tables

A process runs multiple times within the same session. On the first run, it creates `temp_results`; on the next run, it executes the exact same `CREATE TEMP TABLE temp_results (...)` statement.

**Question:** What is the risk and how should it be handled?

**Answer hint:** A duplicate table name error can occur. Proactively `DROP` when finished, or `TRUNCATE` and reload if keeping the structure; if using `IF NOT EXISTS`, verify that the existing table actually has the expected schema and no stale invalid data.

### Exercise 12. Design scenario

An organization needs to import 10 million verified rows from an external system into the database. The data must remain available after the import session ends so operators can reconcile it over several days, then be deleted once approved.

**Question:** Does a session-scoped temporary table meet this requirement?

**Answer hint:** **No**, if the data must be reused across sessions after the import connection closes. Consider a **permanent staging table** with a `batch_id`, processing status, access permissions, retention/deletion policy, and appropriate backups. Temporary tables can still be used **inside individual processing steps** if needed, but not as the sole storage for a batch awaiting approval.

## 22. Summary

**Permanent tables** are database objects whose lifecycle **does not depend on the session that created them**. Committed data can be accessed by other sessions with appropriate privileges and persists according to storage policies.

**Temporary tables** serve intermediate data with a limited scope. In PostgreSQL, temporary tables are bound to the **session** by default, and behavior on `COMMIT` is controlled by:

- `ON COMMIT PRESERVE ROWS`: preserves both the table and its rows across multiple transactions in the same session.
- `ON COMMIT DELETE ROWS`: keeps the table structure but deletes rows when a transaction commits.
- `ON COMMIT DROP`: drops the table when a transaction commits.

The crucial point is **not to confuse statements, transactions, sessions, and application requests**. A request may use a connection pool; returning a connection to the pool does not necessarily terminate the PostgreSQL session.

When choosing an object, ask: **How long must the data survive? Who needs to read it? Does it need durability, sharing, recovery, or just a short processing pipeline?** Use permanent tables for business records, CTEs for intermediates within a single query, and temporary tables when you genuinely need a named intermediate dataset across multiple operations. Understanding data lifetimes makes systems **safer, less error-prone, and easier to operate**.
