# Temporary Tables, Intermediate Tables, and Materialized Results

Suppose an analytics team must generate daily sales reports from millions of orders. A multi-step query may filter paid orders, aggregate by region, validate imported data, and join several other tables. There are at least three distinct needs:

- **I only want to keep results for this session** to process further and discard when the session ends?
- **I want to store an intermediate dataset reusable** across multiple ETL steps, multiple sessions, or for debugging errors?
- **I want to pre-store the output of an expensive query** so subsequent reads skip recomputation, accepting that results may not reflect the latest updates?

Those needs lead to **temporary tables**, **intermediate/staging tables**, and **materialized results**, typically implemented using **materialized views** or **persisted summary tables**.

This **Database SQL → Views and Intermediate Tables** lesson clearly distinguishes **lifetime scope**, **data freshness**, **read/write cost**, **transactions**, **access permissions**, and **maintenance** across each option. Main examples use **PostgreSQL**; the final sections compare MySQL, SQL Server, Oracle, and SQLite.

## 1. Concept Map: Where Are Query Results Held?

Look at this diagram:

~~~text
Base table: ORDERS
       |
       +--> SELECT ... FROM (subquery) ...   --> Output of one statement
       |
       +--> WITH filtered AS (...) SELECT    --> CTE within one statement
       |
       +--> CREATE TEMP TABLE ... AS SELECT  --> Session-scoped temp table
       |
       +--> CREATE TABLE ... AS SELECT       --> Persistent table; must manage
       |                                         updates/deletes/rebuilds
       |
       +--> CREATE VIEW ... AS SELECT        --> Saved query definition;
       |                                         reads live data per snapshot
       |
       +--> CREATE MATERIALIZED VIEW ...     --> Stored query results;
                                                 requires REFRESH to update
~~~

Key distinction: **"intermediate" describes a pipeline role**, **"temporary" describes object lifetime**, and **"materialized" describes storing results as physical data**. These concepts are not mutually exclusive:

- A **temporary** table can hold **intermediate** data.
- A **permanent** table can also serve as an intermediate table in an ETL pipeline.
- A materialized view holds **physically stored results**, yet does not automatically have a short lifetime like a temp table.
- A CTE may be **temporarily materialized by the optimizer inside an execution plan**, but that is **not a persistent materialized view**.

### 1.1. Quick comparison

| Structure | Stored as a reusable data object? | Typical lifetime scope | Auto-updates when base tables change? |
| --- | --- | --- | --- |
| **Derived table**: subquery in `FROM` | Does not create a named table in schema | Single statement | Evaluated under current statement's snapshot/rules |
| **CTE**: `WITH ... AS (...)` | Does not create a permanent table | Single statement | Same execution scope as statement |
| **Ordinary VIEW** | Stores **query definition** | Exists until `DROP`ped | On query, reflects base data per applicable snapshot |
| **TEMP TABLE** | Yes, holds temp-table data | Session or shorter via `ON COMMIT` | **No**; temp-table data must be loaded/edited explicitly |
| **Permanent intermediate table** | Yes | Until deleted/overwritten by pipeline | **No**; ETL or app must maintain it |
| **MATERIALIZED VIEW** | Yes, stores query results | Exists until `DROP`ped | In PostgreSQL **no**; requires `REFRESH MATERIALIZED VIEW` |

**No single option is always best.** If you only need to name a query step, a CTE is usually simpler. If you need multiple SQL steps in one session with temp indexes, a `TEMP TABLE` may fit. If reports run repeatedly across sessions, consider summary tables or materialized views paired with a **refresh policy**.

## 2. Shared Sample Dataset for This Lesson

We use an orders table throughout. In a **dedicated practice PostgreSQL database**, run this script **once** if `lab_v319_orders` does not exist yet:

~~~sql
CREATE TABLE lab_v319_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id VARCHAR(12) NOT NULL,
    order_date DATE NOT NULL,
    region VARCHAR(10) NOT NULL
        CHECK (region IN ('NORTH', 'SOUTH')),
    gross_amount NUMERIC(12, 2) NOT NULL
        CHECK (gross_amount >= 0),
    order_status VARCHAR(12) NOT NULL
        CHECK (order_status IN ('PAID', 'CANCELLED', 'REFUNDED'))
);

INSERT INTO lab_v319_orders
    (order_id, customer_id, order_date, region, gross_amount, order_status)
VALUES
    (1001, 'C001', DATE '2026-09-02', 'NORTH', 120000.00, 'PAID'),
    (1002, 'C002', DATE '2026-09-05', 'SOUTH',  80000.00, 'PAID'),
    (1003, 'C001', DATE '2026-09-12', 'NORTH', 200000.00, 'PAID'),
    (1004, 'C003', DATE '2026-09-15', 'SOUTH',  50000.00, 'CANCELLED'),
    (1005, 'C004', DATE '2026-09-29', 'NORTH',  90000.00, 'PAID'),
    (1006, 'C001', DATE '2026-10-03', 'NORTH', 150000.00, 'PAID'),
    (1007, 'C002', DATE '2026-10-05', 'SOUTH',  60000.00, 'PAID'),
    (1008, 'C003', DATE '2026-10-11', 'SOUTH', 110000.00, 'PAID'),
    (1009, 'C004', DATE '2026-10-18', 'NORTH',  40000.00, 'REFUNDED'),
    (1010, 'C002', DATE '2026-10-20', 'SOUTH',  70000.00, 'PAID'),
    (1011, 'C003', DATE '2026-10-27', 'NORTH', 130000.00, 'PAID'),
    (1012, 'C001', DATE '2026-11-04', 'NORTH',  95000.00, 'PAID');
~~~

Verify the data:

~~~sql
SELECT order_id, order_date, region, gross_amount, order_status
FROM lab_v319_orders
ORDER BY order_date, order_id;
~~~

The table has **12 orders**: **10 `PAID`**, **1 `CANCELLED`**, and **1 `REFUNDED`**. When calculating revenue in this lesson, include only `order_status = 'PAID'`.

### 2.1. Baseline aggregate results for reconciliation

~~~sql
SELECT
    date_trunc('month', order_date)::date AS month_start,
    region,
    COUNT(*) AS paid_orders,
    SUM(gross_amount) AS paid_revenue
FROM lab_v319_orders
WHERE order_status = 'PAID'
GROUP BY date_trunc('month', order_date)::date, region
ORDER BY month_start, region;
~~~

Initial output:

| month_start | region | paid_orders | paid_revenue |
| --- | --- | ---: | ---: |
| 2026-09-01 | NORTH | 3 | 410000.00 |
| 2026-09-01 | SOUTH | 1 | 80000.00 |
| 2026-10-01 | NORTH | 2 | 280000.00 |
| 2026-10-01 | SOUTH | 3 | 240000.00 |
| 2026-11-01 | NORTH | 1 | 95000.00 |

For instance, October `SOUTH` has three `PAID` orders: **60000 + 110000 + 70000 = 240000**. `REFUNDED` order 1009 is excluded from `NORTH`. Total `PAID` revenue across all three months is **1105000.00**.

The temp table, view, and materialized view examples below all build on this table; the difference lies in **how results are held**, not in the revenue formula itself.

## 3. No Table Needed Yet: Derived Tables and CTEs

An "intermediate step" in SQL logic **does not have to become a physical table**.

### 3.1. Derived table: subquery in FROM

~~~sql
SELECT
    x.region,
    COUNT(*) AS paid_order_count,
    SUM(x.gross_amount) AS total_paid
FROM (
    SELECT region, gross_amount
    FROM lab_v319_orders
    WHERE order_status = 'PAID'
      AND order_date >= DATE '2026-10-01'
      AND order_date < DATE '2026-11-01'
) AS x
GROUP BY x.region
ORDER BY x.region;
~~~

Result:

| region | paid_order_count | total_paid |
| --- | ---: | ---: |
| NORTH | 2 | 280000.00 |
| SOUTH | 3 | 240000.00 |

`x` is **the alias of the subquery result** within the current SQL statement. It does not create a table `x` in the schema and cannot be queried by another connection via `SELECT * FROM x`.

### 3.2. CTE: naming an intermediate step within one statement

~~~sql
WITH paid_october AS (
    SELECT order_id, region, gross_amount
    FROM lab_v319_orders
    WHERE order_status = 'PAID'
      AND order_date >= DATE '2026-10-01'
      AND order_date < DATE '2026-11-01'
)
SELECT
    region,
    COUNT(*) AS paid_order_count,
    SUM(gross_amount) AS total_paid
FROM paid_october
GROUP BY region
ORDER BY region;
~~~

The output matches the derived table above. CTEs give queries **clear structure**, especially across multiple named steps:

~~~sql
WITH paid_october AS (
    SELECT order_id, customer_id, region, gross_amount
    FROM lab_v319_orders
    WHERE order_status = 'PAID'
      AND order_date >= DATE '2026-10-01'
      AND order_date < DATE '2026-11-01'
),
by_customer AS (
    SELECT
        customer_id,
        SUM(gross_amount) AS total_amount
    FROM paid_october
    GROUP BY customer_id
)
SELECT customer_id, total_amount
FROM by_customer
WHERE total_amount >= 100000
ORDER BY total_amount DESC, customer_id;
~~~

With the October sample data, **C001 = 150000**, **C003 = 240000** (110000 + 130000), and **C002 = 130000** (60000 + 70000); all three meet the threshold and are returned in descending total order.

### 3.3. A CTE is not automatically a stored table

In PostgreSQL, the optimizer may **inline a CTE into the parent query** or treat it as a temporary materialization fence depending on structure, reference count, and query properties. **CTEs never create tables reusable across multiple statements.**

PostgreSQL 12+ lets you hint certain cases using:

~~~sql
WITH paid_october AS MATERIALIZED (
    SELECT order_id, region, gross_amount
    FROM lab_v319_orders
    WHERE order_status = 'PAID'
      AND order_date >= DATE '2026-10-01'
      AND order_date < DATE '2026-11-01'
)
SELECT region, SUM(gross_amount) AS revenue
FROM paid_october
GROUP BY region;
~~~

and:

~~~sql
WITH paid_october AS NOT MATERIALIZED (
    SELECT order_id, region, gross_amount
    FROM lab_v319_orders
    WHERE order_status = 'PAID'
      AND order_date >= DATE '2026-10-01'
      AND order_date < DATE '2026-11-01'
)
SELECT region, SUM(gross_amount) AS revenue
FROM paid_october
GROUP BY region;
~~~

`MATERIALIZED` is a hint for **how to evaluate the CTE within one statement**; `NOT MATERIALIZED` lets the planner fold/optimize it into the parent query where eligible. Never think `WITH ... MATERIALIZED` creates a `MATERIALIZED VIEW`, persistent table, or cross-transaction cache. Exceptions apply for recursive CTEs, side-effecting expressions, or volatile functions; use these hints only when you understand the execution plan.

### 3.4. When is a CTE all you need?

Use a derived table or CTE when:

- The intermediate result is consumed within **a single SQL statement**.
- You do not need custom indexes or subsequent DML edits on the intermediate result.
- You want a readable query with simple dependency management optimized as a whole.

Never create a temp table or materialized view just because a query has **two nested `SELECT` levels**. The need to persist data comes from **lifetime, reuse, and cost**.

## 4. Temporary Tables: CREATE TEMP TABLE

In PostgreSQL:

~~~sql
CREATE TEMP TABLE ten_bang_tam (
    cot_1 kieu_du_lieu,
    cot_2 kieu_du_lieu
);
~~~

or create a temporary table directly from a query:

~~~sql
CREATE TEMP TABLE ten_bang_tam AS
SELECT ...
FROM ...;
~~~

`TEMP` is shorthand for `TEMPORARY`. Typical PostgreSQL traits:

1. Temp tables are **session-scoped**; other sessions cannot see your temp objects.
2. A temp table is a real **table supporting `SELECT`, `INSERT`, `UPDATE`, `DELETE`**, and custom indexes.
3. PostgreSQL's default keeps both table and rows across `COMMIT` within the session (`ON COMMIT PRESERVE ROWS`).
4. When the session ends, temp tables are cleaned up—or earlier if configured with `ON COMMIT DROP`.
5. Contents are **captured at load time**; changes to source tables **do not auto-update the `TEMP TABLE`**.

### 4.1. Creating a temp table of October PAID orders

Inside a test PostgreSQL connection:

~~~sql
CREATE TEMP TABLE lab_v319_tmp_oct_paid AS
SELECT
    order_id,
    customer_id,
    order_date,
    region,
    gross_amount
FROM lab_v319_orders
WHERE order_status = 'PAID'
  AND order_date >= DATE '2026-10-01'
  AND order_date < DATE '2026-11-01';
~~~

After the statement succeeds, the temp table holds **5 rows**:

| order_id | customer_id | region | gross_amount |
| ---: | --- | --- | ---: |
| 1006 | C001 | NORTH | 150000.00 |
| 1007 | C002 | SOUTH | 60000.00 |
| 1008 | C003 | SOUTH | 110000.00 |
| 1010 | C002 | SOUTH | 70000.00 |
| 1011 | C003 | NORTH | 130000.00 |

Row order **is not guaranteed** merely because `CREATE TEMP TABLE AS` read sources in some order. For deterministic output, always add `ORDER BY` on `SELECT`s reading the temp table:

~~~sql
SELECT order_id, region, gross_amount
FROM lab_v319_tmp_oct_paid
ORDER BY order_id;
~~~

### 4.2. Reusing across multiple SQL statements in the same session

~~~sql
SELECT region, COUNT(*) AS order_count, SUM(gross_amount) AS revenue
FROM lab_v319_tmp_oct_paid
GROUP BY region
ORDER BY region;
~~~

~~~sql
SELECT
    customer_id,
    SUM(gross_amount) AS amount_by_customer
FROM lab_v319_tmp_oct_paid
GROUP BY customer_id
ORDER BY amount_by_customer DESC, customer_id;
~~~

Instead of repeating status/date filters in every statement, we **loaded the filtered subset once into a named table**. That pays off when many subsequent steps share the exact same input set.

Still, there is overhead: creating the table, writing rows to temporary storage, and possibly gathering stats or building indexes. For small sets or single-use queries, CTEs are cleaner and avoid unnecessary intermediate writes.

### 4.3. Temp tables can be modified independently

~~~sql
BEGIN;

UPDATE lab_v319_tmp_oct_paid
SET gross_amount = gross_amount + 1000
WHERE order_id = 1007;

SELECT order_id, gross_amount
FROM lab_v319_tmp_oct_paid
WHERE order_id = 1007;

ROLLBACK;
~~~

Inside the transaction, the temp table shows `61000` for order 1007. `ROLLBACK` undoes the temp edit back to **60000**. The base table `lab_v319_orders` **is unaffected** by `UPDATE`s on the temp table.

**A temp table populated via `SELECT` is not a "live edit window" into the base table.** It is a separate dataset; writing changes back requires an explicit `UPDATE`/`MERGE` with proper keys and predicates.

### 4.4. Cleaning up the temp table practice

When finished with the temp table, inside **the same session that created it**, run:

~~~sql
DROP TABLE lab_v319_tmp_oct_paid;
~~~

Never say a temp table "vanishes after each statement": PostgreSQL retains it until session end unless `ON COMMIT` specifies otherwise. Re-running `CREATE TEMP TABLE lab_v319_tmp_oct_paid` in the same session while it still exists raises a duplicate-name error.

## 5. Three ON COMMIT Policies for PostgreSQL TEMP TABLEs

PostgreSQL supports:

~~~sql
ON COMMIT PRESERVE ROWS
ON COMMIT DELETE ROWS
ON COMMIT DROP
~~~

These answer: **when a transaction commits, what happens to the temporary table and its rows?**

| Policy | Table survives `COMMIT`? | Rows survive `COMMIT`? |
| --- | --- | --- |
| `PRESERVE ROWS` | **Yes**, in the session | **Yes**; PostgreSQL's default |
| `DELETE ROWS` | **Yes**, in the session | **No**, rows are deleted at commit |
| `DROP` | **No** | No table remains to query |

Do not confuse **transaction** with **session**. One session can run many transactions. `COMMIT` ends a transaction, whereas the connection/session remains open.

### 5.1. PRESERVE ROWS: keeping data across COMMIT

Standalone example, run once in a session:

~~~sql
BEGIN;

CREATE TEMP TABLE lab_v319_tmp_preserve (
    id INTEGER PRIMARY KEY,
    note TEXT
) ON COMMIT PRESERVE ROWS;

INSERT INTO lab_v319_tmp_preserve (id, note)
VALUES (1, 'Persists after COMMIT');

COMMIT;

SELECT id, note
FROM lab_v319_tmp_preserve;
~~~

The final `SELECT` returns one row because both table and rows persist **within the current session**. When done:

~~~sql
DROP TABLE lab_v319_tmp_preserve;
~~~

### 5.2. DELETE ROWS: emptying the table on COMMIT

~~~sql
BEGIN;

CREATE TEMP TABLE lab_v319_tmp_delete (
    id INTEGER PRIMARY KEY,
    note TEXT
) ON COMMIT DELETE ROWS;

INSERT INTO lab_v319_tmp_delete (id, note)
VALUES (1, 'Exists only within transaction');

SELECT COUNT(*) AS rows_before_commit
FROM lab_v319_tmp_delete;

COMMIT;

SELECT COUNT(*) AS rows_after_commit
FROM lab_v319_tmp_delete;
~~~

`rows_before_commit = 1`; `rows_after_commit = 0`. **The table persists**, while its rows are cleared at commit. Clean up:

~~~sql
DROP TABLE lab_v319_tmp_delete;
~~~

This policy is useful for **per-transaction scratch workspaces**, yet if an application accidentally autocommits right after `INSERT`, rows vanish **before the next SQL statement can read them**. Always know your client's transaction mode.

### 5.3. DROP: dropping the temp table on COMMIT

~~~sql
BEGIN;

CREATE TEMP TABLE lab_v319_tmp_drop (
    id INTEGER PRIMARY KEY,
    note TEXT
) ON COMMIT DROP;

INSERT INTO lab_v319_tmp_drop (id, note)
VALUES (1, 'Used only in this transaction');

SELECT * FROM lab_v319_tmp_drop;

COMMIT;
~~~

After `COMMIT`, `lab_v319_tmp_drop` no longer exists in the session. A subsequent `SELECT` naming it **raises a table-does-not-exist error**, so do not place that query in the block as if it succeeds.

### 5.4. Does ROLLBACK behave like COMMIT?

**No.** `ON COMMIT` defines behavior at **`COMMIT`**. `ROLLBACK` undoes changes performed inside the transaction. If the temp table **was created inside the transaction and that transaction rolls back**, the table creation itself is rolled back: the table disappears, because DDL in PostgreSQL is transactional.

If the temp table existed **before the transaction**, `INSERT`/`UPDATE` changes inside the transaction roll back while the table itself remains alive for its lifetime.

Distinguish clearly:

~~~text
CREATE TEMP TABLE inside transaction A
  + COMMIT + ON COMMIT PRESERVE ROWS -> table kept, rows kept
  + COMMIT + ON COMMIT DELETE ROWS   -> table kept, rows deleted
  + COMMIT + ON COMMIT DROP          -> table dropped
  + ROLLBACK A                       -> table creation undone
~~~

## 6. Session Scope: Can Two Connections See Each Other's Temp Tables?

Suppose **session A** created:

~~~sql
CREATE TEMP TABLE lab_v319_tmp_private AS
SELECT order_id, gross_amount
FROM lab_v319_orders
WHERE order_id IN (1001, 1002);
~~~

Inside **session A**:

~~~sql
SELECT COUNT(*) FROM lab_v319_tmp_private;
~~~

returns **2**.

However, in a truly independent **session B**:

~~~sql
-- Run in session B: A's temp table is not shared.
SELECT COUNT(*) FROM lab_v319_tmp_private;
~~~

**cannot access A's temp table**. Unless B has its own permanent or temp table with that name, the query raises relation-does-not-exist. Different sessions can create **temp tables with identical names** in their own temp namespaces without sharing data.

### 6.1. Caution with connection pools

In web apps, one logical user request may check out **connection A** for step 1 and **connection B** for step 2 from a connection pool. Temp tables are bound to the **physical database session/connection**, not the logged-in app user.

Therefore:

- Never design workflows expecting a temp table to survive across HTTP requests unless pinning the exact database session.
- A connection returned to the pool may still hold `PRESERVE ROWS` temp tables unless reset cleanly, risking stale data or name-collision errors in future requests.
- Never use a `TEMP TABLE` to pass data between two workers holding separate connections.

When multiple sessions must see shared intermediate results, use a **batch-keyed permanent table** or a **materialized view** with proper permissions and lifecycle rules.

### 6.2. Temp tables can shadow permanent table names

In PostgreSQL, temp tables live in a dedicated temporary schema. Unqualified table references can resolve to a temp table of the same name **before** a permanent table, depending on object search rules.

For example, if `public.orders` exists and you create a temp table named `orders`, `SELECT * FROM orders` in that session stops reading `public.orders` as readers might assume.

Best practices:

- Use distinctive temp names like `tmp_paid_orders`.
- Schema-qualify permanent references like `public.orders` when you must be certain you hit the permanent table.
- Never name temp tables identically to core application tables.

## 7. Indexes and Statistics on Temporary Tables

A temp table is a real session table, so you can build **indexes** and run `ANALYZE`:

~~~sql
CREATE TEMP TABLE lab_v319_tmp_for_index AS
SELECT
    order_id,
    customer_id,
    region,
    gross_amount
FROM lab_v319_orders
WHERE order_status = 'PAID';

CREATE INDEX lab_v319_tmp_customer_idx
ON lab_v319_tmp_for_index (customer_id);

ANALYZE lab_v319_tmp_for_index;

SELECT customer_id, SUM(gross_amount) AS total_paid
FROM lab_v319_tmp_for_index
WHERE customer_id = 'C001'
GROUP BY customer_id;
~~~

On the sample data, C001 has `PAID` orders 1001, 1003, 1006, and 1012, totaling **565000.00**. The temp table has 10 `PAID` rows.

### 7.1. Temporary indexes do not always speed things up

With only ten rows, the optimizer chooses a cheap sequential scan. The cost of **building the index and loading rows** can exceed any read savings.

Consider temp indexes only when:

- The temp table is sizable.
- Multiple downstream queries filter or join on those columns.
- Query savings outweigh index build cost.

For large temp tables in PostgreSQL, running `ANALYZE` after loading gives the planner accurate statistics. Background autovacuum/autoanalyze daemons **do not maintain user-session temp tables the way they maintain permanent tables**, so never assume temp-table stats are fresh automatically.

Clean up:

~~~sql
DROP TABLE lab_v319_tmp_for_index;
~~~

### 7.2. CTAS does not copy base-table keys or indexes

`CREATE TEMP TABLE ... AS SELECT ...` copies **result rows and inferred column types**—it does not copy `PRIMARY KEY`, `UNIQUE`, `CHECK`, triggers, or indexes from the source table.

To enforce unique `order_id` in the temp table, declare or add the constraint explicitly:

~~~sql
CREATE TEMP TABLE lab_v319_tmp_unique AS
SELECT order_id, customer_id
FROM lab_v319_orders
WHERE order_status = 'PAID';

ALTER TABLE lab_v319_tmp_unique
ADD PRIMARY KEY (order_id);

DROP TABLE lab_v319_tmp_unique;
~~~

Never rely on `order_id` happening to be unique at load time as proof that **subsequent `INSERT`s into the temp table enforce uniqueness** without an explicit constraint.

## 8. Long-Lived Intermediate Tables: Staging and ETL

**Intermediate table** describes a role in a data pipeline:

- **Staging:** holds raw inputs from CSVs, APIs, or external systems for validation before loading into core business tables.
- **Work table:** holds rows processed across multiple steps or jobs.
- **Normalized/summary table:** stores cleaned or aggregated datasets reused by users/reports.
- **Quarantine/error table:** stores invalid rows for triage, auditing, and replay.

If an object must survive across sessions and days, use a **permanent table** with batch keys, cleanup policies, and access controls. Never call it a "temporary table" just because it serves a temporary stage in a pipeline.

### 8.1. Creating a batch-keyed staging table

Example partner order import where incoming values may have invalid numbers or dates, so we store **raw text values**:

~~~sql
CREATE TABLE lab_v319_import_stage (
    batch_id INTEGER NOT NULL,
    row_no INTEGER NOT NULL,
    external_order_code VARCHAR(30),
    raw_amount VARCHAR(30),
    raw_region VARCHAR(20),
    loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (batch_id, row_no)
);

INSERT INTO lab_v319_import_stage (
    batch_id, row_no, external_order_code, raw_amount, raw_region
)
VALUES
    (42, 1, 'EXT-001', '125000.00', 'NORTH'),
    (42, 2, 'EXT-002', '85000.00',  'SOUTH'),
    (42, 3, 'EXT-002', '85000.00',  'SOUTH'),
    (42, 4, 'EXT-003', 'abc',       'NORTH'),
    (42, 5, 'EXT-004', '-3000',     'SOUTH'),
    (42, 6, NULL,      '45000',    'NORTH'),
    (42, 7, 'EXT-005', '70000.00', 'WEST');
~~~

This is a **permanent table**. Other authorized sessions can query `batch_id = 42` once the import transaction commits; data does not vanish when the loader session disconnects.

### 8.2. Validating formats before casting types

In PostgreSQL, an example flagging valid numeric formats:

~~~sql
SELECT
    row_no,
    external_order_code,
    raw_amount,
    CASE
        WHEN raw_amount ~ '^[0-9]+(\.[0-9]{1,2})?$'
            THEN 'VALID_AMOUNT_FORMAT'
        ELSE 'INVALID_AMOUNT_FORMAT'
    END AS amount_check
FROM lab_v319_import_stage
WHERE batch_id = 42
ORDER BY row_no;
~~~

In the sample rows, `abc` and `-3000` fail under our **example rule accepting only non-negative numbers with up to two decimal places**. That is only a string-format check—it does **not** yet prove values fit target numeric bounds or all financial rules.

You can validate order code and region together:

~~~sql
SELECT
    row_no,
    external_order_code,
    CASE
        WHEN external_order_code IS NULL
            THEN 'MISSING_ORDER_CODE'
        WHEN raw_region NOT IN ('NORTH', 'SOUTH')
            THEN 'INVALID_REGION'
        WHEN raw_amount !~ '^[0-9]+(\.[0-9]{1,2})?$'
            THEN 'INVALID_AMOUNT'
        ELSE 'FORMAT_OK'
    END AS validation_status
FROM lab_v319_import_stage
WHERE batch_id = 42
ORDER BY row_no;
~~~

Note: both `EXT-002` rows (rows 2 and 3) get `FORMAT_OK` **yet still duplicate the order code**. Duplicate detection is a separate check.

### 8.3. Detecting duplicate rows within the same batch

~~~sql
SELECT
    batch_id,
    external_order_code,
    COUNT(*) AS source_rows
FROM lab_v319_import_stage
WHERE batch_id = 42
  AND external_order_code IS NOT NULL
GROUP BY batch_id, external_order_code
HAVING COUNT(*) > 1
ORDER BY external_order_code;
~~~

This returns **EXT-002** with `source_rows = 2`.

**Never run `SELECT DISTINCT *` assuming you solved all conflicts.** Two rows sharing a business key with different amounts or statuses must be resolved by source precedence, version, effective date, or manual review—not arbitrary deduplication.

### 8.4. Why staging tables usually need batch_id

`batch_id` lets you:

- Load multiple batches without mixing rows.
- Track batch status (pending / processing / done / failed).
- Re-run a specific batch without wiping other batches.
- Reconcile input counts, valid counts, and error counts.
- Keep raw provenance for debugging incidents.

**Staging tables are not reporting caches.** They hold **unvalidated** rows; granting read access to them as canonical business data causes serious confusion.

### 8.5. Staging data lifecycle

The table persists across `COMMIT`s. Rows persist until cleaned by `DELETE`/`TRUNCATE`, partitioning/archival policies, or retention jobs. Example:

~~~sql
-- Delete only one batch when policy permits.
-- DO NOT RUN if audit retention is required.
DELETE FROM lab_v319_import_stage
WHERE batch_id = 42;
~~~

`TRUNCATE lab_v319_import_stage` wipes **every row** in the table, not just batch 42. Never use `TRUNCATE` to clean one batch inside a shared table.

## 9. CREATE TABLE AS: Creating an Intermediate Table from Query Results

In PostgreSQL:

~~~sql
CREATE TABLE new_table AS
SELECT ...
FROM ...;
~~~

`CREATE TABLE AS` (CTAS) creates **a new table holding query results as of execution time**. Without `TEMP`, the new object is a **permanent table** subject to current schema and privilege rules.

### 9.1. Snapshotting October sales into a table

~~~sql
CREATE TABLE lab_v319_oct_snapshot AS
SELECT
    region,
    COUNT(*)::integer AS paid_orders,
    SUM(gross_amount) AS paid_revenue
FROM lab_v319_orders
WHERE order_status = 'PAID'
  AND order_date >= DATE '2026-10-01'
  AND order_date < DATE '2026-11-01'
GROUP BY region;
~~~

Query:

~~~sql
SELECT region, paid_orders, paid_revenue
FROM lab_v319_oct_snapshot
ORDER BY region;
~~~

returns **NORTH: 2 orders, 280000.00**; **SOUTH: 3 orders, 240000.00**.

If `lab_v319_orders` receives new orders later, **the snapshot table does not auto-update**. CTAS creates no live link to the source query; it **snapshots and stores rows**.

### 9.2. Adding constraints/keys to a CTAS table

If each region appears once in the snapshot and will later be updated:

~~~sql
ALTER TABLE lab_v319_oct_snapshot
ADD PRIMARY KEY (region);
~~~

This adds a **new constraint on the snapshot table**, not something auto-copied from sources. When creating tables from aggregates, also verify inferred column types and attributes like `NOT NULL`/`DEFAULT`.

### 9.3. Cleaning up the CTAS example

~~~sql
DROP TABLE lab_v319_oct_snapshot;
~~~

Do not repeatedly drop and recreate the same snapshot table name in production without versioning or replacement controls. If dashboards read it concurrently, `DROP`/`CREATE` causes errors or resets grants/metadata; use controlled sync workflows instead.

## 10. Permanent Summary Tables: Application-Managed Materialized Results

Not every pre-stored result needs `CREATE MATERIALIZED VIEW`. You can build a keyed **summary table** maintained via ETL:

~~~sql
CREATE TABLE lab_v319_monthly_summary (
    month_start DATE NOT NULL,
    region VARCHAR(10) NOT NULL,
    paid_orders BIGINT NOT NULL,
    paid_revenue NUMERIC(14, 2) NOT NULL,
    computed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (month_start, region)
);
~~~

Load numbers as of the current snapshot:

~~~sql
INSERT INTO lab_v319_monthly_summary (
    month_start, region, paid_orders, paid_revenue, computed_at
)
SELECT
    date_trunc('month', order_date)::date AS month_start,
    region,
    COUNT(*) AS paid_orders,
    SUM(gross_amount) AS paid_revenue,
    CURRENT_TIMESTAMP AS computed_at
FROM lab_v319_orders
WHERE order_status = 'PAID'
GROUP BY date_trunc('month', order_date)::date, region;
~~~

Benefits of an explicitly modeled permanent summary table:

- Can define keys, indexes, domain columns, and metadata like `computed_at`, `batch_id`, `source_watermark`.
- Accessible across multiple authorized sessions and applications.
- Supports `INSERT ... ON CONFLICT DO UPDATE` for **partial** refreshes by key, or incremental designs.
- Supports historical retention, partitioning, auditing, and dedicated access policies.

In return, **the application/ETL owns data accuracy and freshness**. A revenue row in a summary table does not auto-update when an order is cancelled, refunded, or edited.

### 10.1. Partial refresh via keyed UPSERT

Example: recompute **October 2026**:

~~~sql
INSERT INTO lab_v319_monthly_summary AS m (
    month_start, region, paid_orders, paid_revenue, computed_at
)
SELECT
    date_trunc('month', order_date)::date,
    region,
    COUNT(*),
    SUM(gross_amount),
    CURRENT_TIMESTAMP
FROM lab_v319_orders
WHERE order_status = 'PAID'
  AND order_date >= DATE '2026-10-01'
  AND order_date < DATE '2026-11-01'
GROUP BY date_trunc('month', order_date)::date, region
ON CONFLICT (month_start, region) DO UPDATE
SET
    paid_orders = EXCLUDED.paid_orders,
    paid_revenue = EXCLUDED.paid_revenue,
    computed_at = EXCLUDED.computed_at;
~~~

Here the summary key is **`(month_start, region)`**, not `order_id`. `EXCLUDED` references the **proposed aggregate row** colliding on an existing key.

**Critical limitation:** this `UPSERT` updates groups **present in the `SELECT` output**, yet **never deletes groups that disappeared** from source data. If a region/month loses all its `PAID` orders, `SELECT` emits no row for that key and the old summary row lingers forever. Design refreshes over the full key scope of the period—for example deleting and recomputing within a transaction, or generating a complete key grid including zero-sum groups.

### 10.2. Full rebuild vs. incremental refresh

| Maintenance style | Concept | Trade-off |
| --- | --- | --- |
| **Full rebuild** | Recompute entire summary table from source | Simple, but expensive and may hold locks |
| **Partition/period rebuild** | Recompute affected months/groups | Must cover all affected keys, including vanished groups |
| **Incremental** | Apply deltas from change events | Fast for small churn, complex for refunds, edits/deletes, and late events |
| **Versioned snapshots** | Build new versioned table and swap read pointer cleanly | Requires managing storage, grants, and cutover timing |

Never confuse a **summary table with `UPSERT`** with an auto-updating materialized view. They serve similar read goals, yet **refresh mechanics and operational responsibilities differ**.

## 11. Ordinary VIEW: Stores Definition, Not Results

Create a view:

~~~sql
CREATE VIEW lab_v319_v_monthly_paid AS
SELECT
    date_trunc('month', order_date)::date AS month_start,
    region,
    COUNT(*) AS paid_orders,
    SUM(gross_amount) AS paid_revenue
FROM lab_v319_orders
WHERE order_status = 'PAID'
GROUP BY date_trunc('month', order_date)::date, region;
~~~

Query the view:

~~~sql
SELECT month_start, region, paid_orders, paid_revenue
FROM lab_v319_v_monthly_paid
ORDER BY month_start, region;
~~~

Output matches the baseline table in Section 2. The difference is that PostgreSQL stores **the view's query definition**; when queried, the engine executes/optimizes that logic against live base data under **the query's snapshot**.

### 11.1. Is a VIEW a copied table?

**No.** Running:

~~~sql
CREATE VIEW lab_v319_v_monthly_paid AS SELECT ...;
~~~

does not freeze five materialized summary rows. If a `PAID` order is modified and committed, the next read of the view under a matching snapshot reflects the new data.

### 11.2. You cannot index a PostgreSQL ordinary view like a table

In PostgreSQL, an ordinary view **has no stored row set** on which to build a B-tree index directly. Optimize **base tables**, filter predicates, and query shapes—or use a **materialized view** if you need stored rows with their own indexes.

Some other engines, notably SQL Server **indexed views**, behave differently; never generalize PostgreSQL limits across every SQL dialect.

## 12. MATERIALIZED VIEW: Physically Stored Query Results

PostgreSQL supports:

~~~sql
CREATE MATERIALIZED VIEW ten_mv AS
SELECT ...
FROM ...
WITH DATA;
~~~

`WITH DATA` computes and populates results at creation time (the default if omitted). `WITH NO DATA` stores the definition unpopulated so the materialized view **cannot be queried** until populated via `REFRESH MATERIALIZED VIEW ... WITH DATA`.

### 12.1. Creating a monthly-regional sales materialized view

~~~sql
CREATE MATERIALIZED VIEW lab_v319_mv_monthly_paid AS
SELECT
    date_trunc('month', order_date)::date AS month_start,
    region,
    COUNT(*) AS paid_orders,
    SUM(gross_amount) AS paid_revenue
FROM lab_v319_orders
WHERE order_status = 'PAID'
GROUP BY date_trunc('month', order_date)::date, region
WITH DATA;
~~~

Read stored results:

~~~sql
SELECT month_start, region, paid_orders, paid_revenue
FROM lab_v319_mv_monthly_paid
ORDER BY month_start, region;
~~~

Right after creation on initial data, the materialized view has **5 rows**:

| month_start | region | paid_orders | paid_revenue |
| --- | --- | ---: | ---: |
| 2026-09-01 | NORTH | 3 | 410000.00 |
| 2026-09-01 | SOUTH | 1 | 80000.00 |
| 2026-10-01 | NORTH | 2 | 280000.00 |
| 2026-10-01 | SOUTH | 3 | 240000.00 |
| 2026-11-01 | NORTH | 1 | 95000.00 |

### 12.2. Why is it called "materialized"?

Query results are **stored physically as rows**. When running `SELECT` on the materialized view, PostgreSQL reads those stored rows without **recomputing the full `GROUP BY` over base tables** on every read.

That benefits:

- Dashboards queried repeatedly throughout the day.
- Expensive multi-table aggregate reports.
- Datasets not requiring transaction-by-transaction immediacy.
- Queries that benefit from **indexes built directly on the materialized view**.

The trade-off is that results **can go stale** and refreshing incurs cost. A PostgreSQL materialized view is not "a faster ordinary view that auto-updates."

## 13. Ordinary VIEW Sees Fresh Data; MATERIALIZED VIEW Keeps Old Data

Test base table, ordinary view, and materialized view side by side once both objects from Sections 11–12 exist with unchanged initial data.

### 13.1. Editing an order inside a test transaction

~~~sql
BEGIN;

UPDATE lab_v319_orders
SET gross_amount = 65000.00
WHERE order_id = 1007
  AND gross_amount = 60000.00;

-- (1) Query live October SOUTH base data directly:
SELECT SUM(gross_amount) AS live_revenue
FROM lab_v319_orders
WHERE order_status = 'PAID'
  AND region = 'SOUTH'
  AND order_date >= DATE '2026-10-01'
  AND order_date < DATE '2026-11-01';

-- (2) Read ordinary VIEW:
SELECT paid_revenue AS view_revenue
FROM lab_v319_v_monthly_paid
WHERE month_start = DATE '2026-10-01'
  AND region = 'SOUTH';

-- (3) Read MATERIALIZED VIEW:
SELECT paid_revenue AS mv_revenue_before_refresh
FROM lab_v319_mv_monthly_paid
WHERE month_start = DATE '2026-10-01'
  AND region = 'SOUTH';

ROLLBACK;
~~~

Within **the same transaction**, the `UPDATE` temporarily raises order 1007 from **60000** to **65000**:

| Source read | October SOUTH revenue |
| --- | ---: |
| Direct sum on `orders` | **245000.00** |
| Ordinary view | **245000.00** |
| Unrefreshed materialized view | **240000.00** |

This demonstrates **data freshness**: within the transaction, `VIEW` computes from the modified base table, whereas `MATERIALIZED VIEW` still holds the previously materialized snapshot. After `ROLLBACK`, `orders` returns to 60000 and the ordinary view returns to 240000.

### 13.2. Refreshing the materialized view

When a source change **commits**, the materialized view keeps old results until refreshed:

~~~sql
REFRESH MATERIALIZED VIEW lab_v319_mv_monthly_paid;
~~~

This recomputes and replaces materialized rows from the defining query. In PostgreSQL, a refresh is a **write operation** on the materialized view, not a read-only `SELECT`.

To **test refresh without keeping changes**, wrap both the source edit and the refresh in a transaction and roll back:

~~~sql
BEGIN;

UPDATE lab_v319_orders
SET gross_amount = 65000.00
WHERE order_id = 1007
  AND gross_amount = 60000.00;

REFRESH MATERIALIZED VIEW lab_v319_mv_monthly_paid;

SELECT paid_revenue
FROM lab_v319_mv_monthly_paid
WHERE month_start = DATE '2026-10-01'
  AND region = 'SOUTH';

ROLLBACK;
~~~

Inside the test transaction, the post-refresh revenue is **245000.00**. Upon `ROLLBACK`, PostgreSQL undoes both the `orders` edit and the refresh performed inside the transaction, restoring everything to its initial state.

**Note:** this transactional DDL/refresh behavior is specific to PostgreSQL. Never assume every SQL dialect executes refresh and DDL transactionally in the same way.

### 13.3. REFRESH does not mean continuous auto-updating

PostgreSQL **does not auto-refresh materialized views after every `INSERT`/`UPDATE`/`DELETE` on base tables** by default. You need a schedule or workflow calling `REFRESH MATERIALIZED VIEW`:

~~~text
09:00   REFRESH MV -> results computed as of refresh snapshot
09:05   INSERT new PAID order into base table
09:06   SELECT from MV -> new order missing
09:10   REFRESH MV -> results recomputed
09:11   SELECT from MV -> reads new snapshot
~~~

Any automatic refresh schedule must come from a configured **job scheduler, application, or orchestration service**; it never happens automatically merely from creating a materialized view.

## 14. REFRESH MATERIALIZED VIEW CONCURRENTLY

In PostgreSQL:

~~~sql
REFRESH MATERIALIZED VIEW lab_v319_mv_monthly_paid;
~~~

is a standard refresh. While running, reads on that materialized view are **blocked by locks**. On dashboards queried by many concurrent users, blocking reads can be disruptive.

PostgreSQL also offers:

~~~sql
REFRESH MATERIALIZED VIEW CONCURRENTLY lab_v319_mv_monthly_paid;
~~~

Its goal is letting **concurrent `SELECT` queries keep reading the materialized view during refresh** under PostgreSQL's concurrency model. It does **not** make refreshes free, lock-free, always faster, or row-by-row real-time.

### 14.1. Unique index requirements

To run `CONCURRENTLY` on a PostgreSQL materialized view, the object must:

1. **Already be populated**.
2. Have at least one qualifying **unique index** referencing **column names only** and covering **all rows**—not an expression unique index or a partial index with `WHERE`.
3. Not already have another refresh running against the **same materialized view** concurrently.

For our sales summary, each `(month_start, region)` pair is unique, so we can create:

~~~sql
CREATE UNIQUE INDEX lab_v319_mv_month_region_uidx
ON lab_v319_mv_monthly_paid (month_start, region);
~~~

And then execute:

~~~sql
REFRESH MATERIALIZED VIEW CONCURRENTLY lab_v319_mv_monthly_paid;
~~~

**Caution:** only create a unique index over columns genuinely **unique under the query's semantics**. If a view can emit multiple rows for the same month/region due to missing grouping dimensions, index creation fails or breaks semantics.

### 14.2. Why expression/partial indexes do not qualify

The following **do not satisfy PostgreSQL's unique-index requirement for concurrent refresh**, even if useful for other queries:

~~~sql
-- Examples of indexes NOT eligible for CONCURRENTLY:
-- CREATE UNIQUE INDEX ... ON mv (month_start) WHERE region = 'NORTH';
-- CREATE UNIQUE INDEX ... ON mv ((date_trunc('year', month_start)));
~~~

A partial index covers only a subset of rows, and an expression index is not a unique index over **plain column names** as required by `REFRESH ... CONCURRENTLY`. Here we index `(month_start, region)` directly with no `WHERE` clause.

### 14.3. WITH NO DATA and the first refresh

If you create:

~~~sql
CREATE MATERIALIZED VIEW lab_v319_mv_unpopulated AS
SELECT order_id, gross_amount
FROM lab_v319_orders
WITH NO DATA;
~~~

the object exists with a definition, yet is **unpopulated**. You cannot query it as a ready MV, nor can you use `CONCURRENTLY` for the **initial load** even if a unique index exists.

How to populate initially:

~~~sql
REFRESH MATERIALIZED VIEW lab_v319_mv_unpopulated WITH DATA;

SELECT COUNT(*) AS rows_in_mv
FROM lab_v319_mv_unpopulated;
~~~

The count is **12** on unmodified sample data. To use concurrent refresh on subsequent runs, create a **suitable unique index**, such as on `order_id`:

~~~sql
CREATE UNIQUE INDEX lab_v319_mv_unpopulated_order_uidx
ON lab_v319_mv_unpopulated (order_id);
~~~

Clean up the example:

~~~sql
DROP MATERIALIZED VIEW lab_v319_mv_unpopulated;
~~~

### 14.4. Practical limits of CONCURRENTLY

- Still **recomputes the full source query** and diffs the new result set.
- Still consumes CPU, I/O, memory, temp files, and locks.
- Often provides no benefit on tiny materialized views or cheap source queries; always benchmark.
- Two concurrent refreshes on **the same MV** cannot run in parallel like two `SELECT`s.
- Row order after refresh is **not guaranteed**; keep `ORDER BY` on outer `SELECT`s.

**Choose `CONCURRENTLY` to avoid blocking readers when needed**, never because the keyword guarantees faster execution.

## 15. Indexes and Queries on Materialized Views

Because PostgreSQL materialized views store their own data, you can index **output columns**:

~~~sql
CREATE INDEX lab_v319_mv_region_idx
ON lab_v319_mv_monthly_paid (region);
~~~

Example:

~~~sql
SELECT
    month_start,
    paid_orders,
    paid_revenue
FROM lab_v319_mv_monthly_paid
WHERE region = 'SOUTH'
ORDER BY month_start;
~~~

On five sample rows, extra indexes bring **no benefit** because the table is tiny. On a multi-million-row materialized view, indexes accelerate selective reads/sorts while adding disk footprint and refresh overhead.

### 15.1. An MV does not speed up every query

Effectiveness depends on:

- How expensive is the source query?
- Does the materialized view dramatically shrink scanned rows/columns?
- Do callers repeatedly query using filters supported by the MV?
- Does the stored **grain** match report requirements?
- Does refresh cost stay smaller than total read savings?

For example, a materialized view **aggregated only by month/region** cannot answer queries needing **per-customer order details**, because `order_id` and `customer_id` were dropped. You cannot reconstruct ten individual `PAID` orders from five summary rows.

### 15.2. Refresh does not preserve physical order

Even if an MV's defining query has `ORDER BY`, PostgreSQL does not guarantee refreshes preserve physical row order or `SELECT` output order. Write:

~~~sql
SELECT month_start, region, paid_revenue
FROM lab_v319_mv_monthly_paid
ORDER BY month_start, region;
~~~

rather than relying on row order right after `CREATE MATERIALIZED VIEW` or `REFRESH`.

## 16. Data Freshness: How Much Lag Is Acceptable?

Consider a revenue dashboard:

| Business requirement | Solution worth considering |
| --- | --- |
| Every query must see latest snapshot/transaction state | Ordinary view or direct source query |
| Hourly updates are sufficient | Materialized view with scheduled refresh |
| Very fast reports backed by an existing ETL pipeline | Permanent summary table managed by batch and watermark |
| Exploratory multi-step processing inside one session | `TEMP TABLE` |
| Multi-step validation, error logging, and batch retries | Permanent staging table |

### 16.1. Freshness and consistency are not identical

A materialized view refreshed at 10:00 is **consistent with one source snapshot**, yet by 10:05 it is **stale** relative to base tables. Conversely, reading multiple base tables across separate statements under `READ COMMITTED` can see **different snapshots** per statement even though the data is very fresh.

Ask explicitly:

1. How many **minutes/hours** of lag can the report tolerate?
2. Must related tables reflect **the exact same point in time**?
3. Should it be "accurate as of end-of-day close," or near real-time?
4. When a refresh fails, how long may the system continue serving an older snapshot?
5. Should the UI display the **refresh/watermark timestamp** so viewers understand data age?

### 16.2. Never treat job runtime as the source data cutoff

A `computed_at` column tells you when results were computed, **not** that all upstream sources had arrived up to that timestamp. In ETL pipelines with asynchronous sources, track **`source_watermark`**, batch versions, event IDs, or close dates to describe coverage.

For PostgreSQL materialized views, if you need to know when a refresh succeeded, maintain a **logging table/process**. Never assume MVs track a built-in `last_refreshed_at` attribute. Adding `CURRENT_TIMESTAMP` inside the MV query during learning exercises only records query execution time, not a production pipeline's source watermark.

## 17. Relationship with Transactions and Concurrency

### 17.1. TEMP TABLEs and rollback

`TEMP TABLE`s obey PostgreSQL transaction rules. `INSERT`/`UPDATE` on temp tables can roll back. DDL creating a temp table inside a transaction also rolls back on `ROLLBACK`. `ON COMMIT` acts **at commit time**, not by deleting rows after each individual statement.

### 17.2. Permanent staging across multiple sessions

Staging tables can be read and written concurrently by multiple authorized sessions. When two workers touch `batch_id = 42`, they need **batch claiming, unique keys, transactions, and retry handling**—not just a table name.

A batch status column shows whether a batch is `PROCESSING`, `DONE`, or `FAILED`, yet **setting status alone does not stop two workers from racing**. Production designs need conditional updates, row/advisory locks, or job queues.

### 17.3. MV refresh while source data changes

A refresh runs inside a transaction snapshot. When sources mutate continuously, refresh output reflects **the data visible to the refresh query under isolation rules**, not a magical "continuously up-to-the-microsecond sum."

In PostgreSQL, refreshing an MV never modifies base tables; it replaces **stored results inside the MV**. If multiple analytical tables must reflect one consistent reporting version, coordinate **multiple refreshes** within an appropriate orchestration/publication design.

### 17.4. Risk of "full refresh" while readers are active

Full refreshes can be slow, acquire locks, and disrupt reads. In PostgreSQL, `REFRESH ... CONCURRENTLY` keeps reads unblocked where eligible; for self-managed summary tables, another pattern is **loading into a new versioned table/partition and flipping the read pointer cleanly**.

Never run `TRUNCATE` on a table actively queried by dashboards without assessing transaction behavior, locking, privileges, dependencies, and user impact.

## 18. Resource Differences: Temp Tables, Intermediate Tables, and MVs

| Aspect | `TEMP TABLE` | Permanent staging/summary table | `MATERIALIZED VIEW` |
| --- | --- | --- | --- |
| Lifetime/storage | Per session data and lifetime | Persists until deleted/purged by policy | Persists until `DROP`; contents replaced on refresh |
| Creation/load cost | Created/loaded per run or session | Per batch/ETL run | Initial creation and refreshes |
| Repeated reads | Multiple queries in same session | Multiple sessions, multiple jobs | Multiple sessions, multiple queries |
| Indexes | Created on temp table | Designed like regular table | Can be created on PostgreSQL MV |
| Updates when sources change | Does not auto-update | Requires ETL/app updates | `REFRESH` in PostgreSQL |
| Access permissions | Session-private object | Explicit table/schema grants | MV object grants |
| Error monitoring | Poor fit for long-term audits | Ideal for batch logs/quarantine | Monitor refresh runs and lag |
| Multi-worker sharing | No (session-private) | Yes if concurrency is designed | Yes for read workloads |

### 18.1. TEMP TABLE vs. UNLOGGED TABLE in PostgreSQL

PostgreSQL also provides:

~~~sql
CREATE UNLOGGED TABLE ten_bang (
    id INTEGER,
    value NUMERIC
);
~~~

**An `UNLOGGED TABLE` is NOT a `TEMP TABLE`**:

- An `UNLOGGED TABLE` is a **permanent shared object** visible to authorized sessions; it is not dropped when the creating session ends.
- Unlogged tables skip WAL writes for table data, speeding up writes at the cost of **losing crash safety**: they are automatically truncated after a crash or unclean shutdown.
- Unlogged contents are not replicated via standard PostgreSQL streaming replication.

Never convert an important staging table to `UNLOGGED` simply because it sounds "intermediate"; only use it if you explicitly accept **data loss on crash** and non-replication.

### 18.2. "Materialization" in execution plans differs from "MATERIALIZED VIEW"

In `EXPLAIN`, PostgreSQL can show a `Materialize` node or tuplestore/spool step. That is an **internal execution-plan mechanism** buffering intermediate rows for other operators within **the current SQL statement**.

It is **not** a persistent `CREATE MATERIALIZED VIEW ...` object queryable by name. Never read a plan node name and assume the database auto-created a reusable materialized view for future queries.

## 19. Choosing the Right Tool for Each Business Question

### Scenario A — One-off report without persisting results

**Recommendation:** CTE or derived table:

~~~sql
WITH paid AS (
    SELECT region, gross_amount
    FROM lab_v319_orders
    WHERE order_status = 'PAID'
)
SELECT region, SUM(gross_amount) AS revenue
FROM paid
GROUP BY region;
~~~

No need to create a temp table just for a `paid` filter step.

### Scenario B — Same filtered dataset reused across five analyses in one session

**Recommendation:** consider a `TEMP TABLE` after weighing costs:

~~~sql
CREATE TEMP TABLE lab_v319_tmp_reuse AS
SELECT order_id, customer_id, region, gross_amount
FROM lab_v319_orders
WHERE order_status = 'PAID';

SELECT COUNT(*) FROM lab_v319_tmp_reuse;
SELECT region, SUM(gross_amount)
FROM lab_v319_tmp_reuse
GROUP BY region;

DROP TABLE lab_v319_tmp_reuse;
~~~

This shares one loaded snapshot. Remember: if base data changes during the session, `lab_v319_tmp_reuse` **does not pick up changes automatically**.

### Scenario C — Importing API data needing error triage and batch retries

**Recommendation:** permanent staging table with `batch_id`, raw columns, processing status, quarantine/error table, and purge policies. Session-private `TEMP TABLE`s fail when one worker ingests and another validates/approves.

### Scenario D — High-traffic revenue dashboard tolerating 15-minute lag

**Recommendation:** materialized view or persisted summary table refreshed periodically, with failure alerts and freshness badges. PostgreSQL MVs require explicit `REFRESH`; summary tables require rebuild/incremental pipelines.

### Scenario E — Payment system needing exact current balance

**Recommendation:** never base spend decisions on an hourly-refreshed materialized view. For operations requiring **live transactional state**, query operational tables with proper transactions, locking, and constraints.

**Reporting speed and transactional correctness are distinct goals.** A materialized summary works great for dashboards yet is dangerous for authorizing real-time financial operations.

## 20. Differences Across SQL Dialects

Concept names look similar, yet **temp-table scope, row deletion timing, materialized-view syntax, and refresh mechanics** vary widely. Never port PostgreSQL commands verbatim to other engines.

### 20.1. PostgreSQL

Commands practiced here:

~~~sql
CREATE TEMP TABLE tmp AS SELECT ...;
CREATE TEMP TABLE tmp2 (...) ON COMMIT DELETE ROWS;
CREATE TABLE snapshot AS SELECT ...;
CREATE VIEW v AS SELECT ...;
CREATE MATERIALIZED VIEW mv AS SELECT ... WITH DATA;
REFRESH MATERIALIZED VIEW mv;
REFRESH MATERIALIZED VIEW CONCURRENTLY mv;
~~~

In PostgreSQL, materialized views can be indexed on stored data; `CONCURRENTLY` requires a qualifying unique index. Temp tables default to session scope preserving rows across commits.

### 20.2. MySQL

MySQL supports session-scoped `CREATE TEMPORARY TABLE`:

~~~sql
-- Illustrative MySQL; assumes orders table exists.
CREATE TEMPORARY TABLE tmp_paid_orders AS
SELECT order_id, gross_amount
FROM orders
WHERE order_status = 'PAID';

SELECT COUNT(*) FROM tmp_paid_orders;

DROP TEMPORARY TABLE tmp_paid_orders;
~~~

**Do not port PostgreSQL's `ON COMMIT DELETE ROWS`** expecting MySQL `TEMPORARY TABLE`s to empty on commit. Lifetimes and storage-engine transaction rules differ.

Standard MySQL has no native `CREATE MATERIALIZED VIEW` equivalent to PostgreSQL. Precomputed results typically use **permanent summary tables**, scheduled jobs, and explicit source-sync pipelines.

### 20.3. SQL Server

SQL Server uses **local temporary tables** prefixed with `#` and **global temporary tables** prefixed with `##`, each with distinct lifetime and visibility rules. T-SQL example:

~~~sql
-- Illustrative SQL Server/T-SQL:
SELECT order_id, gross_amount
INTO #tmp_paid_orders
FROM dbo.Orders
WHERE order_status = 'PAID';

SELECT COUNT(*) FROM #tmp_paid_orders;

DROP TABLE #tmp_paid_orders;
~~~

SQL Server's `SELECT ... INTO #tmp_paid_orders` creates a table from query results—**not PostgreSQL's `CREATE TEMP TABLE ... AS` syntax**. SQL Server also has **table variables** (`DECLARE @t TABLE (...)`), whose optimizer behavior and transaction scope differ from temp tables; never treat them as identical.

For materialized queries, SQL Server offers **indexed views** under strict constraints (schema binding, eligible query shapes, initial unique clustered index, required `SET` options). These are not syntax equivalents of PostgreSQL's `CREATE MATERIALIZED VIEW ... REFRESH`: indexed-view maintenance runs synchronously with base-table writes and adds write overhead.

### 20.4. Oracle Database

Oracle provides **Global Temporary Tables** (*GTT*). "Global" here refers to **a shared table definition**, not shared **temporary data** across sessions. GTT contents remain private per session or transaction depending on configuration:

~~~sql
-- Illustrative Oracle SQL:
CREATE GLOBAL TEMPORARY TABLE tmp_paid_orders (
    order_id NUMBER,
    gross_amount NUMBER(12,2)
) ON COMMIT DELETE ROWS;
~~~

Or:

~~~sql
CREATE GLOBAL TEMPORARY TABLE tmp_keep_rows (
    order_id NUMBER
) ON COMMIT PRESERVE ROWS;
~~~

With an Oracle GTT, **the table definition persists permanently in the schema**, while rows belong privately to each session or transaction. This **differs** from PostgreSQL `TEMP TABLE`s, where the table object itself is session-scoped. Oracle also offers **private temporary tables** in supporting versions with their own syntax and lifecycle.

Oracle supports **materialized views** with rich refresh options such as `COMPLETE`, `FAST`, `ON DEMAND`, or `ON COMMIT` when eligible. **`FAST` refresh** eligibility depends on query structure, materialized view logs, and numerous restrictions; arbitrary queries do not support every refresh mode.

### 20.5. SQLite

SQLite supports temporary tables:

~~~sql
-- Illustrative SQLite; assumes orders table exists.
CREATE TEMP TABLE tmp_paid_orders AS
SELECT order_id, gross_amount
FROM orders
WHERE order_status = 'PAID';

SELECT COUNT(*) FROM tmp_paid_orders;

DROP TABLE tmp_paid_orders;
~~~

`TEMP` tables live in a **connection-bound temporary database**; they are not shared across connections. SQLite supports `VIEW`s and CTEs, without native `CREATE MATERIALIZED VIEW ... REFRESH` like PostgreSQL. Precomputed results typically use **permanent summary tables + refresh jobs** or custom triggers.

### 20.6. Dialect summary table

| DBMS | Temporary tables | Persistent intermediate tables | Materialized results |
| --- | --- | --- | --- |
| **PostgreSQL** | `CREATE TEMP TABLE`; `ON COMMIT` | Regular tables / `CREATE TABLE AS`, batch-keyed staging | Native materialized views, `REFRESH`, optional `CONCURRENTLY` |
| **MySQL** | Session-scoped `CREATE TEMPORARY TABLE` | Regular tables + ETL | Typically app/job-refreshed summary tables |
| **SQL Server** | `#temp`, `##temp`, table variables with distinct rules | Regular tables, `SELECT INTO` | Indexed views under strict rules; unlike PG manual MV refresh |
| **Oracle** | GTT and version-dependent private temp tables | Regular staging/ETL tables | Native materialized views with multiple refresh modes |
| **SQLite** | Connection-scoped `CREATE TEMP TABLE` | Regular tables / `CREATE TABLE AS` | Self-managed summary tables/triggers; no native PG-style MV |

## 21. Performance: Do Not Materialize Just Because a Query Is Long

Think of overall cost as:

~~~text
Direct query cost:
    number of reads * query cost on base tables

Materialization cost:
    initial creation/load cost
  + refresh/maintenance cost
  + storage/index cost
  + number of reads * read cost on stored results
~~~

Materialization makes sense when **repeated-read savings** outweigh **write/refresh/storage costs**, and staleness between refreshes is **acceptable to the business**.

### 21.1. Use EXPLAIN to understand queries

~~~sql
EXPLAIN
SELECT
    date_trunc('month', order_date)::date AS month_start,
    region,
    SUM(gross_amount) AS revenue
FROM lab_v319_orders
WHERE order_status = 'PAID'
GROUP BY date_trunc('month', order_date)::date, region;
~~~

Or:

~~~sql
EXPLAIN
SELECT month_start, region, paid_revenue
FROM lab_v319_mv_monthly_paid
WHERE month_start = DATE '2026-10-01';
~~~

`EXPLAIN` without `ANALYZE` shows only **the estimated plan**. For `SELECT` queries in practice environments, `EXPLAIN ANALYZE` measures actual runtime, though it **executes the query** and consumes real resources on large data. Never run `EXPLAIN ANALYZE` on write/refresh statements over production data thinking it merely analyzes without executing.

### 21.2. Avoid storing overly granular copies

If a dashboard only needs monthly/regional totals, a five-row materialized view suffices for our sample data. Copying every order into another table **adds little aggregation benefit** while inflating storage and dual-maintenance risk.

Conversely, if reports require customer- and order-level drill-down, a monthly/regional MV **lacks the required dimensions**. Design grain before choosing storage.

### 21.3. Avoid unnecessary refreshes

If sources only update after daily close, refreshing every minute is wasteful. If sources update continuously and dashboards tolerate at most 5 minutes of lag, daily refreshes fail requirements.

Base refresh frequency on **freshness SLAs** and compute cost, not personal preference.

## 22. Security, Privileges, and Sensitive Data

Temp tables, staging tables, and materialized views can all **hold copies of sensitive data**. Operational questions to review:

- Does the intermediate object store customer info, identifiers, or protected fields?
- Do roles allowed to read base tables automatically receive access to staging tables or MVs? **Never assume identical privileges**; manage object grants explicitly.
- When creating an MV/summary table, will callers see **aggregated metrics** or **sensitive details**?
- Is there a purge schedule for staging tables past retention?
- When refreshes fail, does the system alert or silently serve stale snapshots without flagging data age?
- Could temp data linger inside pooled connections if sessions are not reset?

A permanent staging table helps auditing, yet retaining raw data indefinitely increases exposure and cost. Access scope, lifetime, and retention are **part of design**, not afterthoughts after `CREATE TABLE`.

## 23. Common Mistakes

| Misconception / practice | Problem | Fix |
| --- | --- | --- |
| "A CTE is a temporary table created in the DB" | CTEs do not create reusable cross-statement schema objects | Use CTEs for one statement; `TEMP TABLE` for multi-statement session reuse |
| "`MATERIALIZED` CTE equals `MATERIALIZED VIEW`" | One is a single-statement execution hint; the other stores persistent results | Distinguish lifetime and refreshability |
| "`TEMP TABLE` vanishes right after `SELECT`" | PostgreSQL keeps it across commits in the session by default | Understand `ON COMMIT` and session scope |
| "`TEMP TABLE` always survives `COMMIT`" | `ON COMMIT DELETE ROWS`/`DROP` behave differently | Choose the right `ON COMMIT` clause |
| Using autocommit with `ON COMMIT DELETE ROWS` then querying next | Rows cleared when insert committed | Wrap in explicit transactions or use `PRESERVE ROWS` |
| Creating `TEMP TABLE` on connection A, reading on connection B | Other sessions cannot see your temp table | Use permanent tables for shared data |
| Forgetting to clean temp tables in pooled connections | Stale tables/data leak across reused sessions | Reset sessions and drop explicitly |
| Naming a `TEMP TABLE` identically to a production table | Shadows the permanent object in unqualified queries | Use distinct names and schema-qualify queries |
| Assuming CTAS copies constraints/indexes | CTAS copies outputs and inferred types, not source DDL constraints | Add keys, indexes, and constraints explicitly |
| Building staging tables without `batch_id` | Mixes batches and breaks retries/audits | Include batch IDs, row keys, and workflow status |
| Using `SELECT DISTINCT *` to "resolve duplicates" | Fails on conflicting values sharing a business key | Deduplicate by key and business precedence rules |
| "Ordinary `VIEW` stores precomputed aggregate rows" | Ordinary views store query definitions only | Use MVs or summary tables to persist rows |
| "`MATERIALIZED VIEW` auto-updates when base tables change" | PostgreSQL MVs require `REFRESH` | Schedule refreshes and monitor lag |
| Creating an MV `WITH NO DATA` and querying immediately | Unpopulated MV raises an error | Run `REFRESH ... WITH DATA` first |
| Running `REFRESH ... CONCURRENTLY` without a qualifying unique index | PostgreSQL rejects it | Create a full-table simple-column unique index |
| Assuming `CONCURRENTLY` is always faster | Still recomputes source, writes, and diffs | Benchmark; use to prevent blocking readers |
| Assuming row order is preserved after `REFRESH` | MVs do not guarantee storage or output order | Use `ORDER BY` on outer `SELECT`s |
| Refreshing summary tables with upsert without deleting vanished keys | Old stale rows linger forever | Refresh full key sets per period/batch |
| Using an hour-stale MV for real-time payment checks | Data is too stale for transactional integrity | Read operational tables inside proper transactions |
| Adding many indexes to tiny temp tables | Index creation outweighs read gains | Measure and index based on actual queries |
| Treating `UNLOGGED` tables as `TEMP` | `UNLOGGED` is shared/persistent yet not crash-safe | Choose based on durability and replication needs |
| Porting PostgreSQL `CREATE MATERIALIZED VIEW` to MySQL/SQLite | Neither offers identical native syntax/feature | Use self-managed summary tables and refresh jobs |
| Confusing Oracle GTT with PostgreSQL `TEMP TABLE` | Oracle GTT shares definition globally, isolates data privately | Follow each dialect's exact rules |

## 24. Practice Exercises with Answers

Exercises use `lab_v319_orders`. Intermediate objects use distinct names to avoid collisions. If re-running a `CREATE TABLE`/`CREATE VIEW` whose object already exists, **clean up only that exercise's object** or use a fresh test database; never run `DROP CASCADE` carelessly on unrelated objects.

### Exercise 1 — Choosing CTE or TEMP TABLE?

**Requirement:** compute October `PAID` revenue by region once. Do you need a `TEMP TABLE`?

**Answer:** no. A CTE suffices:

~~~sql
WITH paid_oct AS (
    SELECT region, gross_amount
    FROM lab_v319_orders
    WHERE order_status = 'PAID'
      AND order_date >= DATE '2026-10-01'
      AND order_date < DATE '2026-11-01'
)
SELECT region, SUM(gross_amount) AS revenue
FROM paid_oct
GROUP BY region
ORDER BY region;
~~~

Results: **NORTH = 280000**, **SOUTH = 240000**. The CTE creates no persistent table.

### Exercise 2 — Creating a TEMP TABLE from a SELECT result

**Requirement:** load September `PAID` orders into `lab_v319_ex_tmp_sep`, then count rows.

**Answer:**

~~~sql
CREATE TEMP TABLE lab_v319_ex_tmp_sep AS
SELECT order_id, region, gross_amount
FROM lab_v319_orders
WHERE order_status = 'PAID'
  AND order_date >= DATE '2026-09-01'
  AND order_date < DATE '2026-10-01';

SELECT COUNT(*) AS paid_sep_orders
FROM lab_v319_ex_tmp_sep;

DROP TABLE lab_v319_ex_tmp_sep;
~~~

Count is **4**. `CANCELLED` order 1004 is excluded.

### Exercise 3 — Does the temp table survive COMMIT?

**Requirement:** predict the state after:

~~~sql
BEGIN;
CREATE TEMP TABLE lab_v319_ex_keep (
    id INTEGER
) ON COMMIT PRESERVE ROWS;
INSERT INTO lab_v319_ex_keep VALUES (1);
COMMIT;
~~~

**Answer:** within the same session, the table persists with **one row**. Once the connection/session ends, the temp table disappears. Clean up with:

~~~sql
DROP TABLE lab_v319_ex_keep;
~~~

### Exercise 4 — Distinguishing DELETE ROWS and DROP

**Question:** for `ON COMMIT DELETE ROWS` vs. `ON COMMIT DROP`, what differs after `COMMIT`?

**Answer:** `DELETE ROWS` keeps **the table object** while **deleting all rows**; `DROP` deletes **the entire table object**. This is PostgreSQL commit-time behavior, distinct from `ROLLBACK` of a transaction that created the table.

### Exercise 5 — Can two sessions share one TEMP TABLE?

**Scenario:** A runs `CREATE TEMP TABLE t AS SELECT ...`; B runs `SELECT * FROM t` without having its own `t`.

**Answer:** **no**. PostgreSQL `TEMP TABLE`s belong to session A and are never shared with B. If two workers must share intermediate data, use a permanent table with batch keys and appropriate grants.

### Exercise 6 — Creating CTAS and reasoning about source updates

**Requirement:** snapshot `PAID` totals by region into a permanent table and explain whether it auto-updates when `orders` changes.

**Answer:**

~~~sql
CREATE TABLE lab_v319_ex_snapshot AS
SELECT region, SUM(gross_amount) AS revenue
FROM lab_v319_orders
WHERE order_status = 'PAID'
GROUP BY region;

SELECT region, revenue
FROM lab_v319_ex_snapshot
ORDER BY region;

DROP TABLE lab_v319_ex_snapshot;
~~~

On initial data, **NORTH = 785000** (410000 + 280000 + 95000) and **SOUTH = 320000** (80000 + 240000). This table **stores results captured at CTAS execution time** and does not auto-update if `orders` changes later.

### Exercise 7 — Designing a multi-batch staging table

**Requirement:** store raw partner data so errors in batch 42 can be inspected and retried the next day. Should you use a `TEMP TABLE` or a permanent staging table? With what key?

**Answer:** a **permanent** staging table, e.g., `lab_v319_import_stage` with **`PRIMARY KEY (batch_id, row_no)`**. It persists across sessions, enabling lineage, row counts, status tracking, and batch retries. Add source validations and business-key duplicate checks before loading core tables.

### Exercise 8 — Finding duplicate import order codes

**Requirement:** in `lab_v319_import_stage`, find order codes appearing more than once in batch 42.

**Answer:**

~~~sql
SELECT external_order_code, COUNT(*) AS occurrences
FROM lab_v319_import_stage
WHERE batch_id = 42
  AND external_order_code IS NOT NULL
GROUP BY external_order_code
HAVING COUNT(*) > 1
ORDER BY external_order_code;
~~~

Result: **EXT-002 = 2**. This checks duplicates **by business key**, rather than discarding identical full rows with `DISTINCT *`.

### Exercise 9 — Ordinary VIEW and fresh data

**Requirement:** create a view of `PAID` sales by region. If a new transaction commits into `orders`, does the view need `REFRESH`?

**Answer:**

~~~sql
CREATE VIEW lab_v319_ex_view AS
SELECT region, SUM(gross_amount) AS revenue
FROM lab_v319_orders
WHERE order_status = 'PAID'
GROUP BY region;

SELECT region, revenue
FROM lab_v319_ex_view
ORDER BY region;

DROP VIEW lab_v319_ex_view;
~~~

PostgreSQL ordinary views **never need `REFRESH`** because they store a query definition and compute over live base data per appropriate snapshot on each read. They store no separate persisted aggregate rows.

### Exercise 10 — Creating a simple materialized view

**Requirement:** create an MV of `PAID` order counts and revenue by region and read it.

**Answer:**

~~~sql
CREATE MATERIALIZED VIEW lab_v319_ex_mv_region AS
SELECT
    region,
    COUNT(*) AS paid_orders,
    SUM(gross_amount) AS revenue
FROM lab_v319_orders
WHERE order_status = 'PAID'
GROUP BY region
WITH DATA;

SELECT region, paid_orders, revenue
FROM lab_v319_ex_mv_region
ORDER BY region;
~~~

Initial output: **NORTH: 6 orders, 785000**; **SOUTH: 4 orders, 320000**. Run `REFRESH MATERIALIZED VIEW` whenever the MV must reflect subsequent source edits.

Clean up:

~~~sql
DROP MATERIALIZED VIEW lab_v319_ex_mv_region;
~~~

### Exercise 11 — Why is WITH NO DATA not yet readable?

**Requirement:** explain `WITH NO DATA` and how to make the MV readable.

**Answer:**

~~~sql
CREATE MATERIALIZED VIEW lab_v319_ex_mv_empty AS
SELECT order_id, gross_amount
FROM lab_v319_orders
WITH NO DATA;

-- MV is not populated yet; cannot SELECT data immediately.
REFRESH MATERIALIZED VIEW lab_v319_ex_mv_empty WITH DATA;

SELECT COUNT(*) AS rows_after_refresh
FROM lab_v319_ex_mv_empty;

DROP MATERIALIZED VIEW lab_v319_ex_mv_empty;
~~~

After `REFRESH ... WITH DATA`, the count is **12** on unmodified sample data. Before initial population, the MV cannot be queried like a populated table.

### Exercise 12 — Prerequisites for REFRESH CONCURRENTLY

**Requirement:** MV `lab_v319_mv_monthly_paid` has one row per `(month_start, region)`. What must be prepared to run `REFRESH ... CONCURRENTLY`?

**Answer:**

~~~sql
CREATE UNIQUE INDEX lab_v319_mv_month_region_uidx
ON lab_v319_mv_monthly_paid (month_start, region);

REFRESH MATERIALIZED VIEW CONCURRENTLY lab_v319_mv_monthly_paid;
~~~

The MV must **already be populated** and have a valid unique index over plain column names covering all rows—not a partial or expression unique index. `CONCURRENTLY` lets readers keep querying during refresh; it does not auto-update data or guarantee faster runtime.

If this index was already created in Section 14, do not re-run `CREATE INDEX` without handling the duplicate object name.

### Exercise 13 — Report tolerating 30-minute lag

**Scenario:** a dashboard tolerates up to 30 minutes of lag, while summing the huge orders table is very expensive.

**Answer:** consider a **materialized view or materialized summary table** refreshed on a schedule (e.g., every 15 minutes if compute allows), tracking successful refreshes and failures. Never mislead dashboard users into thinking figures are real-time. If base queries are fast enough, an ordinary view remains simpler.

### Exercise 14 — Why summary table upserts can miss vanished groups

**Scenario:** a region previously had `PAID` revenue, then refunds left zero `PAID` orders for that period. A job runs only `INSERT ... SELECT GROUP BY ... ON CONFLICT DO UPDATE`.

**Answer:** that group **no longer appears in the `GROUP BY` output**, so no incoming row triggers an update for the old key. The permanent summary table retains **stale** revenue. Refresh over the full key set—delete/zero vanished groups, or rebuild the period inside a transaction.

### Exercise 15 — When should you NOT materialize?

**Scenario:** a small SQL query counting `PAID` orders by region runs once and takes milliseconds. Should you create an MV and refresh job?

**Answer:** normally **no**. A `SELECT` with `GROUP BY` or a CTE is enough. Materialized views add object, privilege, storage, index, refresh, monitoring, and staleness overhead. Introduce them only when repeated-read or stability gains justify the cost.

## 25. Key Takeaways

| Question | Choice / fact to remember |
| --- | --- |
| Need an intermediate step inside one SQL statement? | **CTE** or derived table |
| Need to hold data across multiple SQL statements in one connection? | **`TEMP TABLE`** |
| Need data shared across sessions/jobs with batch auditing? | **Permanent staging/intermediate table** |
| Want a one-time query snapshot saved as a table? | `CREATE TABLE ... AS SELECT` |
| Want to name a query so reads evaluate live base data? | **Ordinary `VIEW`** |
| Want to persist query results for faster repeated reads? | **`MATERIALIZED VIEW`** or summary table |
| PostgreSQL temp table default after commit? | Keeps table and rows (`PRESERVE ROWS`) |
| Temp table keeping rows only until commit? | `ON COMMIT DELETE ROWS` |
| Temp table dropped at commit? | `ON COMMIT DROP` |
| Does a PostgreSQL MV auto-update on source writes? | **No**; requires `REFRESH MATERIALIZED VIEW` |
| Need `SELECT` reads unblocked during MV refresh? | Use `REFRESH ... CONCURRENTLY` with a qualifying unique index |
| Can an MV created `WITH NO DATA` be read immediately? | **No**; populate with `REFRESH ... WITH DATA` |
| Does CTAS copy base-table primary keys/indexes? | **No**; create required constraints/indexes explicitly |
| Do staging tables auto-drop per session? | **No**, if created as permanent tables |
| Do all DBMSs share identical MV/temp syntax? | **No**; always check SQL dialect and version |

**Summary principle:** start from **how long results must persist**, **who must read them**, **acceptable staleness**, **auditability/retryability**, and **build-vs-refresh cost**. Use CTEs for naming single-query steps, `TEMP TABLE`s for session-private intermediate datasets, staging tables for durable multi-step pipelines, and materialized views when repeated-read gains exceed refresh overhead. What matters is not similar-sounding names, but **data lifecycle and ownership of correctness**.
