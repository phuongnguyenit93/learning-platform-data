# Temporary Tables and Connection or Transaction Scope

In SQL, a **temporary table** is a table used for intermediate data during processing—such as holding a list of IDs to check, staging report data, or breaking a complex transformation into multiple steps. What matters most is **what scope the temporary table lives in, when its data is cleared, and which tool actually holds the database connection**.

Despite sharing the word "temporary," database management systems (DBMSs) follow very different rules: PostgreSQL temporary tables are typically tied to a **connection session** with configurable **COMMIT** behavior; MySQL ties temporary tables to a session; SQL Server distinguishes local and global temporary tables; and Oracle has a temporary table type whose **table definition persists permanently while each session's data is temporary**.

This lesson uses **PostgreSQL** as the primary practice environment to clearly explain the two scopes—**connection (session)** and **transaction**—and then compares them with other DBMSs.

## 1. What is a temporary table and how does it differ from a regular table?

A regular table stores data so multiple sessions can access it according to system permissions and transaction rules. For example, a `customers` table stores official customer records; when an application closes its connection, the table remains.

A temporary table holds intermediate results or data for short-lived work. In PostgreSQL, you can create one with:

```sql
CREATE TEMPORARY TABLE lesson_numbers (
    number_value INTEGER NOT NULL
);
```

The keyword `TEMPORARY` can be shortened to `TEMP`:

```sql
CREATE TEMP TABLE lesson_numbers_short (
    number_value INTEGER NOT NULL
);
```

In PostgreSQL, these newly created tables are **private to the current session**. When that session ends, the system automatically drops its temporary tables and their data. Never think of "temporary table" as simply "data kept only in RAM": PostgreSQL can still use memory and disk to process, store, and manage temporary tables.

| Property | Regular table in PostgreSQL | PostgreSQL temporary table |
|---|---|---|
| Creation statement | `CREATE TABLE` | `CREATE TEMP TABLE` |
| Table definition | Persists until altered or dropped | Normally exists only within the creating session |
| Data | Persisted per transactions, backups, and system policies | Session-scoped intermediate data, with configurable `COMMIT` handling |
| Accessibility from other sessions | Yes, if granted privileges and visible under transaction rules | Other sessions cannot access the creating session's temporary table |
| Table namespace | Lives in a regular schema | Lives in a session-private temporary schema |
| Typical purpose | Official business data | Intermediate step in computation or data processing |

**Distinguish "temporary" from "unimportant":** a temporary table is still a full SQL object with columns, data types, constraints, and optional indexes. Using the wrong transaction or connection can make data vanish before the task needs it.

## 2. Session, transaction, and statement: three distinct scopes

Before using temporary tables, separate three concepts:

- **Statement:** a single SQL command such as `SELECT`, `INSERT`, or `CREATE TABLE`.
- **Transaction:** a unit of work ending with `COMMIT` or `ROLLBACK`. In PostgreSQL, it can start explicitly with `BEGIN`.
- **Session/connection:** an active communication session between a client and the DBMS. In this lesson, "connection" refers to a **physical connection to the DBMS**; an application using a connection pool may borrow and return that connection many times.

One session can execute **multiple sequential transactions**:

```text
Session A (physical connection remains open)
│
├─ Transaction T1: BEGIN → SQL → COMMIT
│
├─ Transaction T2: BEGIN → SQL → ROLLBACK
│
├─ Transaction T3: BEGIN → SQL → COMMIT
│
└─ Close connection
```

A **session-scoped** temporary table can survive into T2 and T3 after T1 `COMMIT`s. A temporary table configured to **delete rows on transaction end** retains its table definition yet holds zero rows after `COMMIT`. A temporary table configured to **drop the table on COMMIT** no longer exists in the next transaction.

Three questions distinguish these states:

1. **Does the table still exist?** Can you run `SELECT` against that table name?
2. **Does the data in the table remain?** A table may still exist yet return 0 rows.
3. **Which session owns the table?** Another connection cannot see a temporary table even while the creating session is actively using it.

## 3. Creating and using temporary tables in PostgreSQL

### 3.1. Creating and operating like a regular table

Suppose you want to stage a list of order IDs for checks during practice:

```sql
CREATE TEMP TABLE lesson_order_stage (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO lesson_order_stage (order_id, customer_id, amount)
VALUES
    (101, 1, 200000.00),
    (102, 1, 150000.00),
    (103, 2, 500000.00);

SELECT *
FROM lesson_order_stage
ORDER BY order_id;
```

`SELECT` returns the three inserted rows. You can use `WHERE`, `JOIN`, `GROUP BY`, or update rows in a temporary table just like a regular table:

```sql
SELECT
    customer_id,
    COUNT(*) AS number_of_orders,
    SUM(amount) AS total_amount
FROM lesson_order_stage
GROUP BY customer_id
ORDER BY customer_id;
```

Example totals per customer: customer 1 has two orders totaling 350000; customer 2 has one order totaling 500000.

When no longer needed, you can explicitly drop the table inside **the creating session**:

```sql
DROP TABLE lesson_order_stage;
```

If you do not `DROP` it, PostgreSQL removes the temporary table automatically when the creating session ends. When re-running examples in the same session, the old table may still exist, so drop it explicitly or use a fresh name for each practice run. Never run an unchecked `DROP TABLE` on an important database, because if no temporary table exists, that name could resolve to a regular table.

### 3.2. Creating a temporary table from query results

When you need to persist intermediate query results, PostgreSQL supports `CREATE TEMP TABLE ... AS SELECT`:

```sql
CREATE TEMP TABLE lesson_customer_totals AS
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM (
    VALUES
        (1, 200000.00::NUMERIC),
        (1, 150000.00::NUMERIC),
        (2, 500000.00::NUMERIC)
) AS orders(customer_id, amount)
GROUP BY customer_id;

SELECT *
FROM lesson_customer_totals
ORDER BY customer_id;
```

This is a **self-contained** example requiring no other business tables: `VALUES` supplies three input rows inline. PostgreSQL determines the temporary table's output columns from the `SELECT` list.

Another option in PostgreSQL is `SELECT ... INTO TEMP TABLE`, though `CREATE TEMP TABLE ... AS SELECT` usually communicates intent more clearly. **Do not confuse** this with `SELECT ... INTO` in procedural languages or SQL Server's `SELECT INTO`: meanings vary by context and DBMS.

### 3.3. Schema housing temporary tables

PostgreSQL creates a **dedicated temporary schema** for each session that uses temporary tables, typically named internally like `pg_temp_N`. Normally you query using just the table name:

```sql
SELECT *
FROM lesson_customer_totals;
```

In PostgreSQL, a temporary table can **shadow** a regular table of the same name in unqualified queries. For instance, if the session has a temporary table `reports` and the database also has a regular table `public.reports`, then:

```sql
SELECT * FROM reports;        -- May resolve to the temporary table.
SELECT * FROM public.reports; -- Explicitly targets the regular table in public.
```

Those two `SELECT` statements can read completely different tables. When mixing temporary and business tables in SQL, use recognizable temporary names such as `tmp_report_rows` or `lesson_...` and schema-qualify regular tables when needed.

PostgreSQL temporary tables have their own internal schema; **do not try to create a temporary table directly inside a regular schema like `public`**. Whenever an application reads or writes an important regular table, schema-qualifying its name reduces the risk of hitting the wrong object.

## 4. Connection-scoped temporary tables: two sessions do not share data

Open **two independent PostgreSQL connections** to the same database, called Session A and Session B. You can open two `psql` terminals or two separate connections in a GUI.

### Session A

```sql
CREATE TEMP TABLE lesson_session_scope (
    item_id INTEGER NOT NULL,
    note TEXT
);

INSERT INTO lesson_session_scope (item_id, note)
VALUES (1, 'Belongs only to Session A');

SELECT *
FROM lesson_session_scope;
```

Session A sees the inserted row.

### Session B

```sql
SELECT *
FROM lesson_session_scope;
```

If no regular table with that name exists in the database, Session B receives an error similar to:

```text
ERROR: relation "lesson_session_scope" does not exist
```

Reason: Session B **cannot access temporary tables created in Session A**. Even if Session A `COMMIT`s, A's temporary table never becomes shared.

Session B can create **its own temporary table with the exact same name**:

```sql
CREATE TEMP TABLE lesson_session_scope (
    item_id INTEGER NOT NULL,
    note TEXT
);

INSERT INTO lesson_session_scope (item_id, note)
VALUES (2, 'Belongs only to Session B');

SELECT *
FROM lesson_session_scope;
```

Now both sessions use the name `lesson_session_scope`, yet each sees **its own private data**.

### What happens when one session closes?

Suppose you completely close Connection A. PostgreSQL automatically drops A's temporary table. Connection B retains its temporary table and data as long as B stays alive and its transaction/temporary-table settings allow it.

**Closing a SQL editor tab does not always close the DBMS connection.** A GUI tool may keep the connection pooled; an application using a connection pool may return the connection to the pool without closing it. When testing temporary table lifecycles, verify the **actual database session**, not just UI tabs or screens.

## 5. PostgreSQL: ON COMMIT determines what happens at transaction end

PostgreSQL supports three modes for temporary tables:

```sql
CREATE TEMP TABLE table_name (
    -- Columns ...
)
ON COMMIT PRESERVE ROWS;
```

```sql
CREATE TEMP TABLE table_name (
    -- Columns ...
)
ON COMMIT DELETE ROWS;
```

```sql
CREATE TEMP TABLE table_name (
    -- Columns ...
)
ON COMMIT DROP;
```

| Mode | On `COMMIT` | Does table definition remain? | Does data remain? | Best suited when |
|---|---|---|---|---|
| `ON COMMIT PRESERVE ROWS` | Retains committed data | Yes, until session end or `DROP` | Yes | Intermediate data used across multiple transactions in one session |
| `ON COMMIT DELETE ROWS` | Deletes all rows in the temporary table | Yes, until session end or `DROP` | No, cleared after commit | Reusing the table structure per transaction |
| `ON COMMIT DROP` | Drops the temporary table | No, gone after commit | No | Table is only needed within one transaction |

In **PostgreSQL**, the default mode when `ON COMMIT` is omitted is **`PRESERVE ROWS`**. Do not assume the same default in Oracle or other DBMSs.

### 5.1. PRESERVE ROWS: committed data stays intact

Run inside **a single PostgreSQL session**, in exact order:

```sql
CREATE TEMP TABLE lesson_preserve (
    item_id INTEGER PRIMARY KEY,
    note TEXT
) ON COMMIT PRESERVE ROWS;

INSERT INTO lesson_preserve (item_id, note)
VALUES (1, 'Preserved across COMMIT');

BEGIN;

INSERT INTO lesson_preserve (item_id, note)
VALUES (2, 'Will be rolled back');

ROLLBACK;

SELECT item_id, note
FROM lesson_preserve
ORDER BY item_id;
```

The final result contains only `item_id = 1` when statements outside `BEGIN ... ROLLBACK` run under normal auto-commit.

Explanation:

1. The first `INSERT` was committed by the client's auto-commit transaction.
2. The second `INSERT` happened inside an explicit transaction.
3. `ROLLBACK` undid the second insert.
4. The table still exists in the session and still holds the first row.

**`PRESERVE ROWS` does not mean ignoring `ROLLBACK`.** It only specifies that the temporary table does not clear committed rows when a transaction commits. Uncommitted changes still follow transaction rules.

### 5.2. DELETE ROWS: table stays, rows are cleared on COMMIT

```sql
BEGIN;

CREATE TEMP TABLE lesson_delete_rows (
    item_id INTEGER
) ON COMMIT DELETE ROWS;

INSERT INTO lesson_delete_rows (item_id)
VALUES (1), (2), (3);

SELECT COUNT(*) AS count_before_commit
FROM lesson_delete_rows;
-- Inside the current transaction: 3.

COMMIT;

SELECT COUNT(*) AS count_after_commit
FROM lesson_delete_rows;
-- After COMMIT: 0.
```

Key point: after `COMMIT`, **table `lesson_delete_rows` still exists**, but with zero rows. You can start a new transaction, insert new rows, and reuse the table's column structure:

```sql
BEGIN;

INSERT INTO lesson_delete_rows (item_id)
VALUES (4);

SELECT * FROM lesson_delete_rows;

COMMIT;
-- After this COMMIT, row 4 is also cleared.
```

**Warning with auto-commit mode:** if every SQL statement runs in its own auto-committed transaction, an `INSERT` immediately commits and its rows vanish **before the next `SELECT` runs**. When running multiple statements over `ON COMMIT DELETE ROWS` data, wrap the entire sequence in `BEGIN ... COMMIT`.

### 5.3. DROP: end of transaction ends the table

```sql
BEGIN;

CREATE TEMP TABLE lesson_drop_at_commit (
    item_id INTEGER
) ON COMMIT DROP;

INSERT INTO lesson_drop_at_commit (item_id)
VALUES (10), (20);

SELECT COUNT(*) AS count_during_transaction
FROM lesson_drop_at_commit;
-- Inside the current transaction: 2.

COMMIT;
```

After `COMMIT`, the table has been dropped; attempting to run:

```sql
SELECT *
FROM lesson_drop_at_commit;
```

raises "relation does not exist," unless another table with that name is visible via `search_path`.

To check without raising an error in PostgreSQL, use:

```sql
SELECT to_regclass('pg_temp.lesson_drop_at_commit') AS temp_table_after_commit;
```

When no matching temporary table exists in the session, the result is `NULL`.

**Important:** if you create an `ON COMMIT DROP` table in auto-commit mode without opening `BEGIN`, the `CREATE TEMP TABLE` statement creates and immediately drops the table when that single statement commits. Therefore, `ON COMMIT DROP` must be wrapped in an explicit transaction whenever subsequent statements need to insert or read rows.

### 5.4. Comparing table and data lifespans

```text
One open PostgreSQL session:
        BEGIN                  COMMIT            BEGIN          COMMIT
          |                      |                 |               |
----------+----------------------+-----------------+---------------+----> time

PRESERVE   [ table + data   ]----[ table + data continue existing ]---->
DELETE     [ table + data   ]----[ table exists, 0 rows ]--[ insert ]--[ 0 rows ]
DROP       [ table + data   ]----[ table gone ]
                                                                |
                                                   End of session:
                                          all remaining temp tables dropped
```

This diagram shows behavior on a **successful commit**. If a transaction `ROLLBACK`s, the outcome depends on where the table was created and which operations were previously committed.

## 6. ROLLBACK, DDL, and temporary tables: distinct from ON COMMIT

`COMMIT` confirms a transaction; `ROLLBACK` cancels uncommitted changes in a transaction. They are **not two equivalent ways to "finish and clear a temporary table."**

In PostgreSQL, statements that create or alter temporary tables can participate in transactions. For example:

```sql
BEGIN;

CREATE TEMP TABLE lesson_created_then_rollback (
    item_id INTEGER
);

INSERT INTO lesson_created_then_rollback (item_id)
VALUES (1);

ROLLBACK;

SELECT to_regclass(
    'pg_temp.lesson_created_then_rollback'
) AS table_after_rollback;
```

Because the table was **created inside the rolled-back transaction**, table creation itself is undone. `to_regclass(...)` returns `NULL`.

Another case: the temporary table was created and committed **before** the rolled-back transaction:

```sql
CREATE TEMP TABLE lesson_rollback_rows (
    item_id INTEGER PRIMARY KEY
);

INSERT INTO lesson_rollback_rows (item_id)
VALUES (1);

BEGIN;

INSERT INTO lesson_rollback_rows (item_id)
VALUES (2);

ROLLBACK;

SELECT *
FROM lesson_rollback_rows
ORDER BY item_id;
```

When the initial statements run outside `BEGIN ... ROLLBACK` under auto-commit, the result keeps row `1`. **The table definition still exists** because it was committed before the rolled-back transaction.

With `ON COMMIT DELETE ROWS` or `ON COMMIT DROP`, behavior is governed by "**ON COMMIT**"—do not assume `ROLLBACK` triggers the same commit-time cleanup as `COMMIT`. Always track when the table was created, when rows were inserted, and which transactions were committed.

## 7. Auto-commit and session scope in applications

### 7.1. Auto-commit does not close the session

Many SQL tools default to **auto-commit**: each SQL statement runs independently and commits upon completion. That does not mean the tool closes the connection after each statement.

In PostgreSQL:

```sql
CREATE TEMP TABLE lesson_autocommit (
    value_number INTEGER
);
```

When `ON COMMIT` is omitted, the table defaults to `PRESERVE ROWS`, so it normally remains after `CREATE` auto-commits. You can continue:

```sql
INSERT INTO lesson_autocommit (value_number)
VALUES (5);

SELECT * FROM lesson_autocommit;
```

provided both statements run on **the same connection session**.

### 7.2. Connection pools make "same application" different from "same connection"

Java applications, web APIs, or batch systems commonly use a **connection pool**. Each time the app borrows a `Connection`, it may receive a different physical connection, even within the same request or under the same database account.

```text
Java Application / Web API
        |
        v
     Connection Pool
       /       \
      /         \
Connection A  Connection B
temp_data A   temp_data B
      \         /
       PostgreSQL
```

Example:

1. Task 1 borrows Connection A and creates temporary table `tmp_import_rows`.
2. Task 1 returns Connection A to the pool.
3. Task 2 borrows Connection B and runs `SELECT * FROM tmp_import_rows`.
4. The query on B fails with table not found, because **B is not the session that created the temporary table**.

The reverse failure also happens: the pool hands Connection A to another request and the previous request's temporary table **is still there** if it was never dropped and the physical connection stayed open. That can silently corrupt results or fail with "relation already exists."

**Practical rule:** when relying on session-scoped temporary tables, keep create, insert, read, and cleanup on **the same connection**. Clean up data/objects before returning a connection to the pool per project conventions; never assume `commit()` or `close()` on a pooled connection wrapper closes the underlying DBMS session.

### 7.3. Illustration with JDBC in Java

The snippet below uses PostgreSQL and JDBC. It is **structural demonstration code**, assuming the application already configured `DataSource`, temporary table permissions, and proper error handling.

```java
try (Connection conn = dataSource.getConnection()) {
    conn.setAutoCommit(false);

    try {
        try (Statement statement = conn.createStatement()) {
            statement.execute("""
                CREATE TEMP TABLE tmp_import_ids (
                    item_id INTEGER PRIMARY KEY
                ) ON COMMIT DROP
                """);
        }

        try (PreparedStatement insert = conn.prepareStatement(
                "INSERT INTO tmp_import_ids (item_id) VALUES (?)")) {
            insert.setInt(1, 101);
            insert.executeUpdate();
        }

        try (Statement statement = conn.createStatement();
             ResultSet rows = statement.executeQuery(
                 "SELECT COUNT(*) FROM tmp_import_ids")) {
            if (rows.next()) {
                System.out.println(rows.getLong(1)); // 1
            }
        }

        conn.commit(); // ON COMMIT DROP: temporary table is dropped.
    } catch (SQLException error) {
        conn.rollback();
        throw error;
    } finally {
        conn.setAutoCommit(true);
    }
}
```

All operations use the same `conn` variable, i.e., **one connection for this unit of work**. `setAutoCommit(false)` keeps the `ON COMMIT DROP` table alive across multiple statements until `commit()`. `PreparedStatement` binds parameters instead of interpolating user input into SQL.

The snippet assumes Java text blocks (`"""`, Java 15+) and an available `DataSource`. In production code, follow your pool's connection-state reset policies and framework error handling around `rollback()`/`setAutoCommit()`; do not treat this simple snippet as a complete transaction management library.

### 7.4. Transaction pooling and connection proxies

Some database infrastructures use a proxy/pool in **transaction pooling** mode. That mode can assign a different server connection across consecutive transactions even when the client holds the same logical connection. Because PostgreSQL temporary tables belong to the **server-side session**, you cannot assume temporary data survives into the next transaction.

- With `ON COMMIT DROP`, a short lifecycle within **one transaction** is much easier to bound cleanly.
- For temporary tables needing to span **multiple transactions**, verify whether the application truly retains the exact same server session.
- If the infrastructure cannot guarantee session affinity, consider CTEs, subqueries, or regular staging tables keyed by task/job.

Never infer server session identity from a connection variable name or request ID, because poolers can reuse or swap underlying connections.

## 8. Temporary tables and intermediate data: appropriate usage patterns

### 8.1. Multi-step data aggregation

When a large processing job requires multiple query steps, a temporary table lets you **persist intermediate results** for reuse:

```sql
CREATE TEMP TABLE lesson_sales_stage AS
SELECT *
FROM (
    VALUES
        (1, 101, 120000::NUMERIC),
        (2, 102, 95000::NUMERIC),
        (3, 101, 150000::NUMERIC),
        (4, 103, 250000::NUMERIC)
) AS sales(sale_id, customer_id, amount);

SELECT customer_id, SUM(amount) AS total
FROM lesson_sales_stage
GROUP BY customer_id
ORDER BY customer_id;

SELECT COUNT(*) AS large_sale_count
FROM lesson_sales_stage
WHERE amount >= 100000;
```

Creating the table once lets both aggregations read the same intermediate dataset. When the source data is huge and reused across multiple steps, this can help compared to repeating expensive query logic. Still, temporary tables incur creation, write, and object-management overhead.

### 8.2. Indexes on temporary tables

PostgreSQL temporary tables can have indexes:

```sql
CREATE INDEX lesson_sales_stage_customer_idx
    ON lesson_sales_stage (customer_id);

ANALYZE lesson_sales_stage;
```

An index can help queries on a sizable temporary table or repeated joins/lookups, though on a tiny example of a few rows the index overhead is not worthwhile. `ANALYZE` gives the optimizer statistics on PostgreSQL temporary tables; PostgreSQL's autovacuum daemon does not automatically analyze session temporary tables the way it analyzes regular tables.

**Do not assume a temporary table is automatically faster.** Effectiveness depends on row counts, query complexity, indexing, data reuse, and system resources. When performance matters, compare `EXPLAIN` execution plans on the target DBMS.

### 8.3. Preparing a list of IDs for JOIN

A set of IDs needed for repeated filtering or processing can be staged in a temporary table:

```sql
CREATE TEMP TABLE lesson_selected_customers (
    customer_id INTEGER PRIMARY KEY
);

INSERT INTO lesson_selected_customers (customer_id)
VALUES (101), (103), (105);

SELECT *
FROM lesson_selected_customers
ORDER BY customer_id;
```

In a real system, you can join against the official customers table:

```sql
-- Assumes public.customers(customer_id, customer_name) already exists.
SELECT
    c.customer_id,
    c.customer_name
FROM public.customers AS c
JOIN lesson_selected_customers AS s
    ON s.customer_id = c.customer_id;
```

This `JOIN` illustrates using staged temporary data to filter real data. It only runs if your practice database has `public.customers` with matching columns. When handling just a few IDs used once, an inline `VALUES` clause or array parameter can be simpler than creating a temporary table.

## 9. Comparing temporary tables with CTEs, subqueries, and staging tables

Not every intermediate result needs a temporary table.

| Tool | Usage scope | Does data/definition persist past the query? | When to consider |
|---|---|---|---|
| Subquery / derived table | Within one SQL statement | No named intermediate table exists as a separate object | Short logic used in one place only |
| `WITH` CTE | Scope of one SQL statement | Not as an object persisting across statements | Breaking one query into readable steps |
| Regular view | Schema object persisting until dropped | View definition persists; data is queried from source | Reusing query logic across sessions |
| PostgreSQL temporary table | Creating session; data may be affected by `ON COMMIT` | Can span multiple statements/transactions in one session | Multiple processing steps needing persisted reusable intermediate results |
| Regular staging table | Schema object accessible across sessions per grants | Yes, until explicitly cleaned up by application | Multi-session pipelines, independent jobs, sharing across workers |

Example packing the same calculation into **one SQL statement** with a CTE:

```sql
WITH sales_stage AS (
    SELECT *
    FROM (
        VALUES
            (101, 120000::NUMERIC),
            (102, 95000::NUMERIC),
            (101, 150000::NUMERIC)
    ) AS sales(customer_id, amount)
)
SELECT
    customer_id,
    SUM(amount) AS total_amount
FROM sales_stage
GROUP BY customer_id
ORDER BY customer_id;
```

A CTE lets you name an intermediate step, but **does not create a temporary table for subsequent SQL statements to read**. Depending on the DBMS, version, and execution plan, a CTE may be inlined or materialized; avoid claiming CTEs are always faster or slower than temporary tables.

A **regular** staging table can be designed with `job_id`, `created_at`, and a cleanup process—suitable when multiple connections or workers share intermediate results. In return, the application must manage access permissions, per-job data isolation, stale-data cleanup, and storage resources.

## 10. Differences across database management systems

Temporary table syntax and lifecycles **do not follow a single universal standard**. When reading documentation or porting systems, check both **table definition** and **data row scope**.

| DBMS | Syntax / concept | Access and existence scope | Role of transactions |
|---|---|---|---|
| **PostgreSQL** | `CREATE TEMP TABLE` | Session-private table, automatically dropped when session ends | `ON COMMIT PRESERVE ROWS`, `DELETE ROWS`, or `DROP` |
| **MySQL** | `CREATE TEMPORARY TABLE` | Session-scoped temporary table, dropped when connection closes | Lacks PostgreSQL's three `ON COMMIT` modes; different DDL/rollback rules |
| **SQL Server** | `#local_temp` and `##global_temp` | `#` scoped mainly to creating session/scope; `##` visible across sessions | Does not use PostgreSQL `ON COMMIT` syntax; follows T-SQL transaction rules |
| **Oracle** | `GLOBAL TEMPORARY TABLE` | Table definition is a persistent database object; each session sees only its own data | `ON COMMIT DELETE ROWS` or `PRESERVE ROWS` controls row scope |
| **SQLite** | `CREATE TEMP TABLE` | Table lives in the connection's `temp` schema | Follows SQLite transactions, without PostgreSQL's `ON COMMIT DROP/DELETE ROWS` |

### 10.1. MySQL: session-scoped temporary tables

Example in MySQL:

```sql
CREATE TEMPORARY TABLE tmp_customer_ids (
    customer_id INT PRIMARY KEY
);

INSERT INTO tmp_customer_ids (customer_id)
VALUES (1), (2), (3);

SELECT *
FROM tmp_customer_ids;
```

The table is usable only in the **creating session** and is automatically dropped when the session ends. Another session can create a temporary table with the same name without sharing data.

A subtle point in MySQL: `CREATE TEMPORARY TABLE` and `DROP TEMPORARY TABLE` do not trigger an implicit commit like many other DDL statements, yet **creating or dropping a temporary table itself is not rolled back to undo schema state like PostgreSQL transactional DDL**. For temporary tables using a transactional engine like InnoDB, `INSERT/UPDATE/DELETE` row changes participate in transactions.

MySQL also lets a temporary table **shadow** a regular table of the same name within a session. Therefore, avoid ambiguous unqualified table names when working with critical data.

### 10.2. SQL Server: local and global temporary tables

SQL Server typically places temporary tables in `tempdb` and uses name prefixes:

```sql
CREATE TABLE #local_stage (
    item_id INT PRIMARY KEY,
    note NVARCHAR(100)
);

INSERT INTO #local_stage (item_id, note)
VALUES (1, N'Local scope only');

SELECT *
FROM #local_stage;
```

`#local_stage` is a **local** temporary table; visibility also depends on creation scope—for instance, creating it inside a stored procedure causes it to be dropped when that stored procedure exits. When created in a normal interactive session, it typically persists until the session closes or it is dropped.

**Global** temporary tables use `##`:

```sql
CREATE TABLE ##global_stage (
    item_id INT PRIMARY KEY
);
```

`##global_stage` can be accessed by other sessions while it exists, so never assume per-session data isolation. By default in many SQL Server configurations, a global temporary table is dropped when the creating session ends and no active statements are referencing it; certain versions/configurations can alter auto-cleanup. In multi-user systems, watch out for naming collisions and permissions.

**Do not use PostgreSQL's `ON COMMIT DROP` in T-SQL.** When porting scripts to SQL Server, redesign table lifecycles around `#`/`##` scopes, stored procedures, and T-SQL transactions.

### 10.3. Oracle: persistent definition, transaction- or session-scoped data

Oracle provides **global temporary tables (GTT)**. Unlike PostgreSQL, **GLOBAL** here does not mean sessions share rows: multiple sessions share the **table definition**, while each session's data stays private.

Example with **transaction-scoped** data in Oracle:

```sql
CREATE GLOBAL TEMPORARY TABLE work_items_tx (
    item_id NUMBER
) ON COMMIT DELETE ROWS;
```

Or **session-scoped** data:

```sql
CREATE GLOBAL TEMPORARY TABLE work_items_session (
    item_id NUMBER
) ON COMMIT PRESERVE ROWS;
```

With `DELETE ROWS`, Oracle clears a transaction's temporary rows on commit; with `PRESERVE ROWS`, data can remain across transactions within the session. However, **the GTT definition persists** in the database until administratively dropped. `CREATE GLOBAL TEMPORARY TABLE` is not something an application normally runs every time it opens a connection.

Oracle also supports **private temporary tables** in supported versions, with their own **definition** lifecycle rules. Never equate private temporary tables, global temporary tables, and PostgreSQL temporary tables solely because they all share the word "temporary."

### 10.4. SQLite: connection-scoped temporary tables

SQLite can create tables in its `temp` schema:

```sql
CREATE TEMP TABLE temp_values (
    value_number INTEGER
);

INSERT INTO temp_values (value_number)
VALUES (10), (20);

SELECT SUM(value_number)
FROM temp_values;
```

This temporary table belongs to the **current SQLite connection** and disappears when the connection closes. Another SQLite connection, even opening the exact same database file, does not share the first connection's `temp_values`. SQLite does not support PostgreSQL's `ON COMMIT DELETE ROWS` or `ON COMMIT DROP` options; committing data operations does not automatically clear connection temporary tables.

## 11. Practical limitations and risks

### 11.1. Temporary tables are not guaranteed to be "lightweight" or "in-RAM"

Temporary tables still consume processing resources. Depending on the DBMS and workload, they may use memory, temporary files, system tablespaces, or logging. Creating excessive temporary tables or holding large datasets in long-lived sessions can strain the system.

If an intermediate result is needed only once, try a subquery or CTE first; if reused multiple times, weigh a temporary table based on real cost.

### 11.2. Creating too many temporary tables has operational cost

Every `CREATE TEMP TABLE` incurs object-creation and metadata-management overhead. An application serving thousands of requests/sec where each request creates several small temporary tables can generate unnecessary catalog churn. Conversely, one well-indexed large temporary table for a heavy batch job can beat a monolithic query. The right choice depends on workload characteristics.

### 11.3. Temporary tables are not a cross-session work-sharing mechanism

If two processes need to **share intermediate data**, session-scoped temporary tables in PostgreSQL/MySQL/SQLite will not work directly. Use a regular staging table with a task key (`job_id`), proper access permissions, and controlled cleanup whenever connections must share data.

### 11.4. Table creation permissions and sensitive data

Database accounts need appropriate privileges to create temporary tables—for example, PostgreSQL manages the `TEMPORARY` privilege on a database. Data inside temporary tables can still be sensitive and must comply with security, logging, access, and resource policies. Never treat "temporary" as an automatic privacy or security guarantee.

### 11.5. Table names and data cleanup

If a temporary table is created and the connection is later reused from a pool, the table may still exist with the same name and stale rows. In PostgreSQL, pick a clear strategy:

- Use `ON COMMIT DROP` if the task fits inside a single transaction.
- Call `DROP TABLE` at the end of the creating session's scope, handling errors and transactions cleanly per application architecture.
- Use distinct names avoiding collisions with business tables, and never assume returning a connection to a pool clears data.
- Check name resolution whenever a temporary table and a regular table could share a name.

Never blindly drop a table "by name" without confirming it actually belongs to the current task's temporary scope.

## 12. Choosing the right lifecycle

You can decide in this order:

1. **Data needed only within a single SQL statement?** Use a subquery or CTE if expressions and purpose allow.
2. **Need to keep data across multiple SQL statements in one transaction?** An `ON COMMIT DROP` temporary table usually fits well in PostgreSQL for automatic cleanup at `COMMIT`.
3. **Need to reuse the table structure per transaction without keeping rows past commit?** Consider `ON COMMIT DELETE ROWS` in PostgreSQL.
4. **Need to preserve results across multiple transactions of the same physical session?** Use `ON COMMIT PRESERVE ROWS` with explicit cleanup; verify no pooler/proxy swaps server sessions.
5. **Need to share across sessions or recover after disconnects?** Consider a regular staging table with lifecycle management instead of a session temporary table.

Every choice depends on the DBMS. The question **"how long does the table exist?"** and **"how long does the data exist?"** can have two different answers.

## 13. Practice exercises

The exercises below use PostgreSQL and require connecting to a practice database. Create tables in the exact sessions specified. Use distinct names or drop created tables if re-running the exercises.

### Exercise 1. Predict data after COMMIT

Run within a single session:

```sql
CREATE TEMP TABLE lesson_task_preserve (
    id INTEGER
) ON COMMIT PRESERVE ROWS;

BEGIN;
INSERT INTO lesson_task_preserve (id) VALUES (1), (2);
COMMIT;

SELECT COUNT(*) AS count_after_commit
FROM lesson_task_preserve;
```

**Question:** What is the result? **Answer:** `2`. The rows were committed and `PRESERVE ROWS` keeps them for the session.

### Exercise 2. Predict data after DELETE ROWS

```sql
BEGIN;

CREATE TEMP TABLE lesson_task_delete (
    id INTEGER
) ON COMMIT DELETE ROWS;

INSERT INTO lesson_task_delete (id)
VALUES (1), (2), (3);

COMMIT;

SELECT COUNT(*) AS count_after_commit
FROM lesson_task_delete;
```

**Answer:** `0`. The table still exists, but its rows are cleared upon commit.

### Exercise 3. Predict what happens with DROP

```sql
BEGIN;

CREATE TEMP TABLE lesson_task_drop (
    id INTEGER
) ON COMMIT DROP;

INSERT INTO lesson_task_drop (id)
VALUES (1);

COMMIT;
```

**Question:** What happens if you subsequently run `SELECT * FROM lesson_task_drop;`? **Answer:** the temporary table was dropped on commit, so the query cannot find the temporary table; if another table with the same name exists on the schema search path, name resolution could fall back to that other table. To check specifically for the session's temporary table, inspect `to_regclass('pg_temp.lesson_task_drop')`.

### Exercise 4. Two independent connections

In Session A:

```sql
CREATE TEMP TABLE lesson_task_connection (
    id INTEGER
);

INSERT INTO lesson_task_connection (id)
VALUES (10);
```

Open Session B connected to the same database and run:

```sql
SELECT * FROM lesson_task_connection;
```

**Answer:** B cannot access the temporary table created by A. Unless B has its own regular or temporary table with that name, the system reports relation does not exist. B can create a temporary table with **the exact same name** holding its own private data.

### Exercise 5. Why does SELECT no longer see data after auto-commit?

A student runs:

```sql
CREATE TEMP TABLE lesson_task_autocommit (
    id INTEGER
) ON COMMIT DELETE ROWS;

INSERT INTO lesson_task_autocommit (id)
VALUES (5);

SELECT *
FROM lesson_task_autocommit;
```

Each SQL statement auto-commits individually. **Question:** Why doesn't `SELECT` see row `5`? **Answer:** `INSERT` committed before `SELECT` ran, and `ON COMMIT DELETE ROWS` cleared the row at that commit.

**Fix when the row is needed across multiple statements of one task:**

```sql
BEGIN;

INSERT INTO lesson_task_autocommit (id)
VALUES (5);

SELECT *
FROM lesson_task_autocommit;
-- Sees row 5 while the transaction is still uncommitted.

COMMIT;
-- Afterward, the table still exists with zero rows.
```

### Exercise 6. Choosing the right tool

Consider three scenarios:

1. A reporting query needs to calculate revenue per customer once and does not need to re-read intermediate results.
2. A job needs to build a list of IDs, update/check across five SQL statements, and automatically discard the data on commit.
3. Two workers on two separate connections both need to inspect progress and intermediate data over several hours.

**Suggested answers:**

1. Use a CTE or subquery.
2. In PostgreSQL, use an `ON COMMIT DROP` temporary table on the same connection inside one transaction spanning all five statements.
3. Use a regular staging table with `job_id`, proper permissions, and cleanup; session temporary tables cannot share data between workers.

### Exercise 7. Temporary tables and ROLLBACK

In PostgreSQL:

```sql
BEGIN;

CREATE TEMP TABLE lesson_task_rollback (
    id INTEGER
);

INSERT INTO lesson_task_rollback (id)
VALUES (7);

ROLLBACK;
```

**Question:** Does table `lesson_task_rollback` still exist? **Answer:** No, `CREATE TEMP TABLE` ran inside the rolled-back transaction, so creation of the table object itself was undone. This differs from creating and committing the table first, and then rolling back a subsequent insert.

## 14. Key takeaways

- **Temporary tables serve intermediate data**, yet remain SQL tables with structures, constraints, and management overhead.
- In **PostgreSQL**, temporary tables are primarily bound to the **connection session that created them**. Other sessions cannot access them, even under the same database and user.
- **`ON COMMIT PRESERVE ROWS`** keeps committed rows; **`ON COMMIT DELETE ROWS`** clears rows while keeping the table; **`ON COMMIT DROP`** drops the table itself at commit.
- **`ROLLBACK` differs from `COMMIT`**: uncommitted changes are undone; creating a temporary table inside a PostgreSQL transaction can also be rolled back.
- **Auto-commit ends a transaction, not a session.** An `ON COMMIT DELETE ROWS` table can lose rows between two SQL statements unless wrapped in an explicit transaction.
- **Connection pools can swap physical connections** between processing steps. If relying on session temporary tables, manage connection scope and cleanup carefully.
- **DBMSs differ on temporary tables:** MySQL uses session temporary tables; SQL Server has `#` and `##`; Oracle GTTs have persistent definitions with session/transaction-private data; SQLite uses a per-connection `temp` schema.
- When results are needed inside a single SQL statement, **CTEs/subqueries** are usually simpler. When sharing across sessions is needed, **regular staging tables** fit better.

When designing a workflow with temporary tables, clearly establish three things: **who owns the connection**, **where `COMMIT` or `ROLLBACK` happens**, and **when both the table definition and data must be cleaned up**. That is the foundation for avoiding "table not found," "data vanished after commit," or accidentally reusing stale temporary data from an earlier job.
