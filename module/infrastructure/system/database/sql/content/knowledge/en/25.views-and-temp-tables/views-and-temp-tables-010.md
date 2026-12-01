# Choosing CTEs, Views, or Temporary Tables by Reuse Scope

## 1. Same SQL Logic—Why Are There Three Choices?

Suppose the business needs statistics on paid orders in October 2026. Initially, a developer only needs total spend per customer for a single report. Soon more requirements appear:

- A second report page also needs to know which orders are paid.
- A batch job needs to compute **three different reports** from the same intermediate result set in one run.
- Multiple users, services, and connections want to share one **business definition**.
- One report is too expensive to recompute and needs stored results updated on a schedule.

These requirements have different **reuse scopes**. Never turn every subquery into a view automatically, nor create a temporary table for a simple one-off `SELECT`.

The three core tools:

1. **CTE** (*Common Table Expression*) — names an intermediate query/result **within the scope of one SQL statement**.
2. **View** — stores a **query definition** in the database schema so different statements and sessions can reuse it.
3. **Temporary table** — creates **a table holding data with a bounded lifetime**, typically scoped to a connection session or transaction; suitable when results must be reused **across multiple statements** of one task.

Start by asking **"Who needs to reuse what, and for how long?"**, and only then evaluate performance, privileges, updatability, and maintenance cost.

### 1.1. Shortest example for each of the three approaches

**CTE: exists only inside the statement containing `WITH`.**

~~~sql
WITH paid_orders AS (
    SELECT customer_id, total_amount
    FROM orders
    WHERE order_status = 'PAID'
)
SELECT customer_id, SUM(total_amount) AS revenue
FROM paid_orders
GROUP BY customer_id;
~~~

**View: definition lives in the database and is reusable.**

~~~sql
CREATE VIEW v_paid_orders AS
SELECT customer_id, total_amount
FROM orders
WHERE order_status = 'PAID';

SELECT customer_id, SUM(total_amount) AS revenue
FROM v_paid_orders
GROUP BY customer_id;
~~~

**Temporary table: data is materialized in one step and read in subsequent steps.**

~~~sql
CREATE TEMP TABLE tmp_paid_orders AS
SELECT customer_id, total_amount
FROM orders
WHERE order_status = 'PAID';

SELECT customer_id, SUM(total_amount) AS revenue
FROM tmp_paid_orders
GROUP BY customer_id;

-- When done:
DROP TABLE tmp_paid_orders;
~~~

These snippets follow PostgreSQL syntax and assume `orders` already exists. Later sections provide a **complete runnable sample schema**.

### 1.2. Never confuse "reusing SQL" with "reusing computed data"

These are two very different ideas:

- Sharing the **definition** of "what counts as a `PAID` order" across services: typically fits a **view**.
- Sharing **the same computed result set** across multiple `SELECT`s in one job: typically fits a **temporary table**.
- Reusing a named transformation in multiple places **within one SQL statement**: typically fits a **CTE**.

**An ordinary view does not store a row set by itself.** On every `SELECT` against the view, the DBMS executes the view's query logic against data matching the current snapshot/transaction. **A CTE is also not automatically a table computed once and saved.** A **temporary table** genuinely stores rows for its lifetime, though those rows do not auto-sync when base tables change.

## 2. Quick Comparison by Scope

| Criterion | CTE (`WITH`) | Ordinary view | Temporary table |
| --- | --- | --- | --- |
| Lifetime of result name | Single SQL statement | Schema object lasting until altered/dropped | Session or transaction, depending on DBMS/config |
| Reusable within **the same SQL statement** | Yes, multiple references within scope | Yes | Yes |
| Reusable in **the next SQL statement** | No, unless redeclared | Yes | Yes while in the same session and table exists |
| Shared across **other connections** | No shared object | Yes, subject to grants and schema | Usually temp data is not shared across sessions |
| Definition stored in catalog long-term | No | Yes | Short-lived temp object/data; metadata handling varies |
| Stores computed data | Not guaranteed; up to optimizer/engine | No, for ordinary views | Yes |
| Reflects new source data on next read | New SQL statement recomputes | Yes, per snapshot/isolation | No, unless reloaded/updated manually |
| Direct indexes on results | Cannot index a CTE like a table | Cannot index an ordinary view the same way; indexed-view exceptions exist in some DBMSs | Many DBMSs support indexes on temp tables |
| Granting access to shared definition | No separate schema object | Can grant permissions on the view | Access governed by temp/session scope |
| Key strength | Decomposing one query's logic | Shared business contract across queries/apps | Holding an intermediate snapshot across steps |
| Common pitfall | Assuming CTEs survive across statements or always materialize | Assuming views are caches that auto-accelerate queries | Forgetting cleanup, connection pooling, stale data, write cost |

There is no rule saying "CTE is fastest, view is slower, temp table is slowest." **Reuse scope** is the primary criterion of this lesson, followed by execution cost, data volume, privileges, and maintainability.

### 2.1. Lifecycle diagram

~~~text
One SQL statement:
┌───────────────────────────────────────────────────────┐
│ WITH paid_oct AS (...)                                │
│ SELECT ... FROM paid_oct;                             │
│             └── CTE exists only in this statement     │
└───────────────────────────────────────────────────────┘
             Next SELECT statement: paid_oct no longer exists

Multiple SQL statements / multiple connections:
┌───────────────────────────────────────────────────────┐
│ CREATE VIEW v_paid_order_lines AS ...;                │
│ Session A: SELECT ... FROM v_paid_order_lines;        │
│ Session B: SELECT ... FROM v_paid_order_lines;        │
│ Session C: SELECT ... FROM v_paid_order_lines;        │
│ View definition persists until DROP/ALTER per grants. │
└───────────────────────────────────────────────────────┘

One session or one transaction:
┌───────────────────────────────────────────────────────┐
│ Connection A / transaction T                          │
│   CREATE TEMP TABLE tmp_oct AS SELECT ...;            │
│   SELECT ... FROM tmp_oct;                            │
│   UPDATE tmp_oct ...;                                 │
│   SELECT ... FROM tmp_oct;                            │
│   DROP TABLE or COMMIT/close session per config       │
└───────────────────────────────────────────────────────┘
             Connection B normally cannot see A's tmp_oct
~~~

## 3. Sample Dataset: Customer Revenue

Main examples use **PostgreSQL** with `TIMESTAMPTZ`, aggregations, and October 2026 transactions in Vietnam time (`UTC+07:00`).

### 3.1. Customers table

~~~sql
CREATE TABLE customers (
    customer_id   INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL,
    city          VARCHAR(50) NOT NULL
);

INSERT INTO customers (customer_id, customer_name, city)
VALUES
    (1, 'An',   'Ha Noi'),
    (2, 'Binh', 'TP HCM'),
    (3, 'Chi',  'Da Nang'),
    (4, 'Dung', 'TP HCM');
~~~

### 3.2. Orders table

~~~sql
CREATE TABLE orders (
    order_id      INTEGER PRIMARY KEY,
    customer_id   INTEGER NOT NULL
        REFERENCES customers(customer_id),
    ordered_at    TIMESTAMPTZ NOT NULL,
    order_status  VARCHAR(20) NOT NULL,
    total_amount  NUMERIC(12, 2) NOT NULL,

    CONSTRAINT chk_order_status CHECK (
        order_status IN ('PAID', 'PENDING', 'CANCELLED', 'REFUNDED')
    ),
    CONSTRAINT chk_order_amount CHECK (total_amount >= 0)
);

INSERT INTO orders (
    order_id, customer_id, ordered_at, order_status, total_amount
)
VALUES
    (1001, 1, TIMESTAMPTZ '2026-10-01 09:00:00+07', 'PAID',      120.00),
    (1002, 1, TIMESTAMPTZ '2026-10-10 12:00:00+07', 'PAID',       80.00),
    (1003, 1, TIMESTAMPTZ '2026-10-12 10:00:00+07', 'CANCELLED', 300.00),
    (1004, 2, TIMESTAMPTZ '2026-10-04 11:00:00+07', 'PAID',      200.00),
    (1005, 2, TIMESTAMPTZ '2026-10-08 14:00:00+07', 'PAID',       50.00),
    (1006, 2, TIMESTAMPTZ '2026-10-29 09:00:00+07', 'REFUNDED',   70.00),
    (1007, 3, TIMESTAMPTZ '2026-10-05 16:00:00+07', 'PAID',       40.00),
    (1008, 3, TIMESTAMPTZ '2026-11-02 10:00:00+07', 'PAID',       60.00),
    (1009, 4, TIMESTAMPTZ '2026-10-20 10:00:00+07', 'PENDING',    90.00),
    (1010, 4, TIMESTAMPTZ '2026-10-21 17:00:00+07', 'PAID',       90.00);
~~~

This table covers all filter cases:

- `CANCELLED` is excluded from `PAID` revenue.
- `REFUNDED` is excluded under this lesson's illustrative "`PAID`-only" policy. In real systems, refunds and net revenue may require separate ledgers/logic; this is a **lesson assumption**.
- `PENDING` is excluded.
- Order `1008` is `PAID` but falls **outside October**.
- Two customers in `TP HCM` allow observing city-level aggregation.

### 3.3. Expected baseline results for October

We define October revenue as **the sum of `total_amount` for orders with `PAID` status and `ordered_at` within the half-open interval `[Oct 1, Nov 1)` in `+07:00`**.

| customer_id | Customer | City | October PAID orders | Revenue |
| ---: | --- | --- | ---: | ---: |
| 1 | An | Ha Noi | 2 | 200.00 |
| 2 | Binh | TP HCM | 2 | 250.00 |
| 3 | Chi | Da Nang | 1 | 40.00 |
| 4 | Dung | TP HCM | 1 | 90.00 |

October total: `200 + 250 + 40 + 90 = 580`, across `6` `PAID` orders.

Use a **half-open time interval**:

~~~sql
WHERE ordered_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND ordered_at <  TIMESTAMPTZ '2026-11-01 00:00:00+07'
~~~

Instead of trying `BETWEEN '2026-10-01' AND '2026-10-31 23:59:59'`, this avoids dropping fractional-second timestamps at month-end. If a real system uses a time zone with DST, compute boundaries in local calendar time rather than assuming fixed hours per day/month.

## 4. Choose a CTE When Logic Is Needed Only in One Query

### 4.1. Writing a report with multiple named steps

Requirement: get the **top 3 customers by `PAID` revenue in October**.

~~~sql
WITH paid_october AS (
    SELECT
        o.customer_id,
        c.customer_name,
        c.city,
        o.total_amount
    FROM orders AS o
    JOIN customers AS c
      ON c.customer_id = o.customer_id
    WHERE o.order_status = 'PAID'
      AND o.ordered_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND o.ordered_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
),
customer_totals AS (
    SELECT
        customer_id,
        customer_name,
        city,
        COUNT(*) AS paid_order_count,
        SUM(total_amount) AS revenue
    FROM paid_october
    GROUP BY customer_id, customer_name, city
)
SELECT
    customer_id,
    customer_name,
    paid_order_count,
    revenue
FROM customer_totals
ORDER BY revenue DESC, customer_id
LIMIT 3;
~~~

Result:

| customer_id | customer_name | paid_order_count | revenue |
| ---: | --- | ---: | ---: |
| 2 | Binh | 2 | 250.00 |
| 1 | An | 2 | 200.00 |
| 4 | Dung | 1 | 90.00 |

Here:

1. `paid_october` defines the **filtered source rows** by date and status.
2. `customer_totals` aggregates to **one row per customer**.
3. The final `SELECT` simply picks the top three customers.

This is ideal for writing **a fairly complex query while keeping logical steps clear**. It creates no schema objects and requires neither `CREATE VIEW` nor `CREATE TABLE` privileges—only read access on base tables.

### 4.2. A CTE exists only within the SQL statement containing WITH

Right after that query, running:

~~~sql
-- Error: customer_totals is not an independent table or view.
SELECT *
FROM customer_totals;
~~~

fails to find relation `customer_totals`, unless a real table/view happens to share that name in the schema. The CTE name went out of scope as soon as the previous SQL statement finished.

Even when both statements sit inside one transaction:

~~~sql
BEGIN;

WITH x AS (
    SELECT 1 AS value
)
SELECT value FROM x;

-- x NO LONGER exists in the next statement.
SELECT value FROM x;

ROLLBACK;
~~~

`BEGIN`/`COMMIT` does not extend a CTE's lifetime. **CTE scope is per statement**, not per transaction.

### 4.3. A CTE can be referenced multiple times in the same statement

~~~sql
WITH paid_october AS (
    SELECT order_id, customer_id, total_amount
    FROM orders
    WHERE order_status = 'PAID'
      AND ordered_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND ordered_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
)
SELECT
    (SELECT COUNT(*) FROM paid_october) AS paid_orders,
    (SELECT SUM(total_amount) FROM paid_october) AS revenue;
~~~

Result:

| paid_orders | revenue |
| ---: | ---: |
| 6 | 580.00 |

Both scalar subqueries reference `paid_october` **inside one SQL statement**. This is **name/logic reuse**, not proof that the engine always evaluates the CTE once and caches it.

### 4.4. A CTE is not an intermediate physical table by default

A common misconception:

> Writing `WITH paid_october AS (...)` makes the database create a temp table and `SELECT` from it.

This is **not true as a general rule**. Optimizers across DBMSs can inline a CTE into the outer query, evaluate it once, recompute it, or pick another strategy depending on semantics and plan cost.

In modern PostgreSQL, a read-only CTE without side-effecting functions can be *folded* into the outer query in many cases, while other CTEs are materialized. PostgreSQL supports `MATERIALIZED` and `NOT MATERIALIZED` hints where appropriate, yet neither turns a CTE into a table readable by **another statement**.

PostgreSQL syntax example:

~~~sql
WITH paid_october AS MATERIALIZED (
    SELECT customer_id, total_amount
    FROM orders
    WHERE order_status = 'PAID'
      AND ordered_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND ordered_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
)
SELECT customer_id, SUM(total_amount)
FROM paid_october
GROUP BY customer_id;
~~~

This is an **optimizer hint in PostgreSQL**, not a way to persist results for subsequent queries. Avoid adding `MATERIALIZED` on a hunch; check the execution plan and watch whether it blocks predicate pushdown.

### 4.5. When does a CTE truly fit?

Use a CTE when:

- A report runs as **one `SELECT` statement**.
- You want to separate filtering, joins, aggregations, and window functions into readable steps.
- You reference the same logic multiple times **within the same statement**.
- Logic accepts per-request dynamic parameters on every call.
- You prefer not managing persistent schema objects.

A CTE cannot replace a view when **multiple apps need a single shared canonical definition** without duplicating SQL. Nor can it replace a temp table when **multiple statements need the same precomputed snapshot**.

## 5. Choose a View When Sharing a Definition Across Queries and Sessions

### 5.1. Promoting the "PAID order" rule into a schema object

Suppose three different screens need customers joined with paid orders. Instead of each screen copying:

~~~sql
o.order_status = 'PAID'
~~~

we create a shared view:

~~~sql
CREATE VIEW v_paid_order_lines AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    c.city,
    o.ordered_at,
    o.total_amount
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
~~~

Subsequent queries use the view as a relation source:

~~~sql
SELECT
    customer_id,
    customer_name,
    SUM(total_amount) AS revenue
FROM v_paid_order_lines
WHERE ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
GROUP BY customer_id, customer_name
ORDER BY revenue DESC, customer_id;
~~~

This returns four customers with revenues `250, 200, 90, 40` for Binh, An, Dung, and Chi.

Another report by city:

~~~sql
SELECT
    city,
    COUNT(*) AS paid_orders,
    SUM(total_amount) AS revenue
FROM v_paid_order_lines
WHERE ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
GROUP BY city
ORDER BY revenue DESC, city;
~~~

Result:

| city | paid_orders | revenue |
| --- | ---: | ---: |
| TP HCM | 3 | 340.00 |
| Ha Noi | 2 | 200.00 |
| Da Nang | 1 | 40.00 |

**One view definition** serves multiple SQL statements, multiple reports, and multiple connections—governed by configured privileges.

### 5.2. Why does the view NOT hard-code October?

The view encodes **long-term reusable business logic**: `PAID` status and customer/order columns.

If instead you create:

~~~sql
-- Syntactically valid, but hard-coded to one specific month:
CREATE VIEW v_paid_october_2026 AS
SELECT ...
FROM orders
WHERE order_status = 'PAID'
  AND ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07';
~~~

then viewing November requires creating another view or altering the definition. That is a sign **dynamic query parameters** were baked into a rigid schema object improperly.

Recommended rule:

- **View:** holds stable logic shared across months, customers, and reports.
- **`SELECT` on the view:** supplies date, customer, or threshold filters per request.
- **CTE:** further decomposes complex per-report logic on top of the view.

You can combine them:

~~~sql
WITH oct_totals AS (
    SELECT
        customer_id,
        customer_name,
        SUM(total_amount) AS revenue
    FROM v_paid_order_lines
    WHERE ordered_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND ordered_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
    GROUP BY customer_id, customer_name
)
SELECT *
FROM oct_totals
WHERE revenue >= 100
ORDER BY revenue DESC, customer_id;
~~~

Output: Binh `250` and An `200`.

### 5.3. Ordinary views store queries, not row snapshots

An ordinary view **is not a copied result table**. On read, the DBMS uses its definition to retrieve live data per transaction snapshot.

If a new `PAID` order is inserted and committed into `orders`, a new query on the view sees it per active isolation/visibility. You do not call `REFRESH VIEW` for ordinary views.

Conversely, **materialized views** or indexed views have their own storage mechanisms. Never project their traits onto ordinary views; Section 12 distinguishes them clearly.

### 5.4. Views do not automatically improve speed

Example:

~~~sql
SELECT COUNT(*)
FROM v_paid_order_lines
WHERE ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07';
~~~

The DBMS still must read matching data from base tables or leverage their plans/indexes. Having a view **does not mean results are cached or precomputed**.

The optimizer can expand the view definition and push predicates down into base tables in many cases. Yet if the view contains complex aggregations, `DISTINCT`, windows, side-effecting functions, or security barriers, optimization may be restricted depending on DBMS and query shape.

### 5.5. Views are centrally managed data interfaces

Views help when you want to:

- Name a stable business concept like `v_paid_order_lines`.
- Hide `JOIN` details from downstream reports.
- Restrict the column set exposed to a user group.
- Provide a read structure with a clear database-to-app contract.
- Refactor underlying tables later while preserving the view interface and dependencies.

Example exposing only public columns:

~~~sql
CREATE VIEW v_customer_public AS
SELECT
    customer_id,
    customer_name,
    city
FROM customers;
~~~

A view does not need complex math to be valuable. Often its greatest value is **establishing a named, permissioned data interface**.

Still, a view is not an "absolute security wall" by itself. Base-table grants, view ownership, RLS, SQL policies, and direct base-table paths must all be engineered properly; see Section 10.

### 5.6. Managing view lifecycle

In PostgreSQL:

~~~sql
CREATE OR REPLACE VIEW v_paid_order_lines AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    c.city,
    o.ordered_at,
    o.total_amount
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
~~~

`CREATE OR REPLACE VIEW` enforces restrictions on changing existing column names, order, and types in PostgreSQL; never treat it as a free-for-all schema editor without checking client impact. When multiple apps share a view, use **migrations, grants, versioning, and compatibility plans**.

Drop a view only when no dependencies remain:

~~~sql
DROP VIEW v_paid_order_lines;
~~~

Never run `DROP VIEW` casually on shared databases; other queries or views may still depend on it.

## 6. Choose a Temporary Table to Reuse Results Across Multiple Statements in One Task

### 6.1. Problem: compute once, read three reports in the same transaction

Suppose a month-end job must produce:

1. Top 3 customers by revenue.
2. Customers with revenue of 100 or more.
3. Total revenue by city.

All three use **the same aggregated October dataset**. We do not want every `SELECT` repeating the `JOIN` + filter + `GROUP BY`, and the reports need a **consistent intermediate snapshot** within one task. A temporary table is a strong fit.

### 6.2. Creating a temporary table from a SELECT

PostgreSQL example:

~~~sql
BEGIN;

CREATE TEMP TABLE tmp_oct_customer_totals
ON COMMIT DROP
AS
SELECT
    c.customer_id,
    c.customer_name,
    c.city,
    COUNT(*) AS paid_order_count,
    SUM(o.total_amount) AS revenue
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID'
  AND o.ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND o.ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
GROUP BY c.customer_id, c.customer_name, c.city;

SELECT *
FROM tmp_oct_customer_totals
ORDER BY customer_id;

COMMIT;
~~~

Inside the transaction, the temp table holds the four rows from Section 3.3. With PostgreSQL's `ON COMMIT DROP`, **the temp table is dropped on `COMMIT`**, so any `SELECT` in a later statement after `COMMIT` can no longer read `tmp_oct_customer_totals`.

To run all three reports, place them **before `COMMIT`** in the same transaction.

### 6.3. Three queries against the same temporary table

~~~sql
BEGIN;

CREATE TEMP TABLE tmp_oct_customer_totals
ON COMMIT DROP
AS
SELECT
    c.customer_id,
    c.customer_name,
    c.city,
    COUNT(*) AS paid_order_count,
    SUM(o.total_amount) AS revenue
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID'
  AND o.ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND o.ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
GROUP BY c.customer_id, c.customer_name, c.city;

-- Report 1: top 3 customers.
SELECT customer_id, customer_name, revenue
FROM tmp_oct_customer_totals
ORDER BY revenue DESC, customer_id
LIMIT 3;

-- Report 2: customers with revenue at least 100.
SELECT customer_id, customer_name, revenue
FROM tmp_oct_customer_totals
WHERE revenue >= 100
ORDER BY revenue DESC, customer_id;

-- Report 3: totals by city.
SELECT city, SUM(revenue) AS city_revenue
FROM tmp_oct_customer_totals
GROUP BY city
ORDER BY city_revenue DESC, city;

COMMIT;
~~~

Outputs:

**Top 3:** Binh `250`, An `200`, Dung `90`.

**Revenue >= 100:** Binh `250`, An `200`.

**By city:** TP HCM `340`, Ha Noi `200`, Da Nang `40`.

All three read the exact same `tmp_oct_customer_totals` table computed **once**. That is "reusing computed results," which neither an ordinary view nor independent CTEs guarantee automatically.

### 6.4. Temporary tables can be indexed and updated

For large intermediate sets, PostgreSQL lets you add indexes:

~~~sql
CREATE UNIQUE INDEX tmp_oct_customer_totals_uidx
ON tmp_oct_customer_totals (customer_id);

CREATE INDEX tmp_oct_customer_totals_revenue_idx
ON tmp_oct_customer_totals (revenue DESC);

ANALYZE tmp_oct_customer_totals;
~~~

Place these **after creating the temp table and before it is dropped**. In PostgreSQL:

- A unique index on `customer_id` enforces one row per customer when data qualifies.
- An index on `revenue` accelerates large filter/sort queries.
- `ANALYZE` updates planner statistics for the temp table.

On **4 sample rows**, however, indexes are purely illustrative and cost more than they save. Never index every temp table blindly; check row counts, query counts, and execution plans.

You can also update the temp table for intermediate transformations:

~~~sql
UPDATE tmp_oct_customer_totals
SET revenue = revenue * 0.95
WHERE city = 'TP HCM';
~~~

Remember **this edits the intermediate copy**, **not revenue in `orders`**. Name columns and logic clearly so readers never mistake temporary adjustments for source data.

### 6.5. CREATE TEMP TABLE ... AS does not copy all constraints

In PostgreSQL, `CREATE TEMP TABLE ... AS SELECT ...` creates columns and rows from `SELECT`. Never assume it copies:

- Source primary keys or unique constraints;
- Foreign keys;
- Triggers;
- Indexes;
- Column defaults or other schema attributes.

If the temp table needs constraints or indexes, declare or add them explicitly per dialect. Never assume a temp table inherits base-table integrity just because its rows came from `SELECT`.

## 7. Temporary Table Lifecycle: Session, Transaction, and ON COMMIT

This is the single biggest source of bugs when combining temp tables with connection pooling.

### 7.1. PostgreSQL: ON COMMIT PRESERVE ROWS

PostgreSQL's default when creating a temp table without `ON COMMIT` is **keeping rows across `COMMIT`s** until the temp table is dropped or the session closes.

~~~sql
CREATE TEMP TABLE tmp_session_example
ON COMMIT PRESERVE ROWS
AS
SELECT 1 AS n;

BEGIN;
SELECT n FROM tmp_session_example;  -- 1
COMMIT;

-- Still on the same physical connection:
SELECT n FROM tmp_session_example;  -- 1

DROP TABLE tmp_session_example;
~~~

However, if the application "opens a new connection" or a pool hands out a **different physical connection**, the old session's temp table **will not exist** on the new connection.

### 7.2. PostgreSQL: ON COMMIT DELETE ROWS

~~~sql
CREATE TEMP TABLE tmp_delete_on_commit (
    item_id INTEGER
)
ON COMMIT DELETE ROWS;

BEGIN;
INSERT INTO tmp_delete_on_commit (item_id)
VALUES (1), (2);
SELECT COUNT(*) FROM tmp_delete_on_commit;  -- 2
COMMIT;

-- Same session: table persists, but rows were cleared on COMMIT.
SELECT COUNT(*) FROM tmp_delete_on_commit;  -- 0

DROP TABLE tmp_delete_on_commit;
~~~

Meaning: **the temp object survives in the session**, while rows are cleared whenever a transaction commits.

This is not the universal default across all DBMSs; for Oracle Global Temporary Tables, transaction/session behavior must be declared in Oracle syntax.

### 7.3. PostgreSQL: ON COMMIT DROP

~~~sql
BEGIN;

CREATE TEMP TABLE tmp_drop_on_commit
ON COMMIT DROP
AS
SELECT 1 AS n;

SELECT * FROM tmp_drop_on_commit; -- one row

COMMIT;

-- Table is dropped after COMMIT and cannot be read in the next statement.
~~~

This pattern fits when intermediate results are needed for **exactly one transaction** and you want to avoid leaking temp tables inside pooled sessions.

### 7.4. Never confuse transaction and session

| Event | CTE | PostgreSQL temp `PRESERVE ROWS` | PostgreSQL temp `DELETE ROWS` | PostgreSQL temp `DROP` | Ordinary view |
| --- | --- | --- | --- | --- | --- |
| End of a `SELECT` | CTE name leaves scope | Keeps table and rows | Keeps table and rows | Kept until transaction ends | View persists |
| `COMMIT` | N/A (CTE already ended) | Rows persist | Clears rows, keeps table | Drops table | View persists |
| `ROLLBACK` | No persistent object | Undoes temp edits inside transaction per DBMS rules | Depends on transaction and creation/edit timing | Transactional; table created inside transaction rolls back | View DDL rolls back if transactional |
| Close physical session | N/A | Temp table/rows disappear | Temp table/rows disappear | Temp table disappears | View persists |
| Another session connects | Cannot see old CTE | Cannot see session A's temp table | Cannot see session A's temp table | Cannot see session A's temp table | Accessible per grants |

These rows summarize **PostgreSQL** behavior, not a universal SQL standard across every DBMS. Notably, with connection pools, calling `connection.close()` in Java often **returns the connection to the pool**, leaving the physical session alive.

### 7.5. Temp table names can shadow real tables

In PostgreSQL, the temp schema can take precedence in unqualified name resolution. If you run:

~~~sql
CREATE TEMP TABLE orders (
    order_id INTEGER
);
~~~

then unqualified `SELECT * FROM orders` in the same session resolves to the **temp table**, not the real `orders` table.

Therefore:

- Prefix temp names clearly, e.g., `tmp_`.
- Use schema-qualified names like `public.orders` when you must read the real base table.
- Avoid naming temp tables identically to business tables unless intentional and carefully controlled.

### 7.6. Using connection pools or transaction poolers

One request creates a temp table on connection A, and the next request queries `tmp_x` on connection B—and gets relation-not-found. Conversely, if connection A is reused without dropping the temp table, the next request hits **name collisions** or reads leftover data.

Poolers running in **transaction pooling** mode (such as PgBouncer) can route consecutive transactions to different backend server connections. Session-state temp tables are unsafe across multi-transaction flows through such poolers.

Solutions depending on your problem:

- Wrap creation, usage, and removal inside **one transaction** using `ON COMMIT DROP` in PostgreSQL;
- Pin one physical connection for the entire job when session temp tables are needed;
- Reset/clean up connections cleanly upon return to the pool;
- Or use a persistent work table with `job_id` and TTL rules when sharing across connections/workers.

Never treat a temp table as a multi-user task queue.

## 8. Do New Base-Table Changes Appear in CTEs, Views, and Temp Tables?

### 8.1. A temp table is a loaded row snapshot

Create a temp table of October data inside a transaction, then insert a new `PAID` order for Chi:

~~~sql
BEGIN;

CREATE TEMP TABLE tmp_oct_paid_rows
ON COMMIT DROP
AS
SELECT
    o.order_id,
    o.customer_id,
    o.total_amount
FROM orders AS o
WHERE o.order_status = 'PAID'
  AND o.ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND o.ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07';

-- Before edit: Chi has 40 revenue.
SELECT SUM(total_amount)
FROM tmp_oct_paid_rows
WHERE customer_id = 3;
-- 40

INSERT INTO orders (
    order_id, customer_id, ordered_at,
    order_status, total_amount
)
VALUES (
    1011, 3,
    TIMESTAMPTZ '2026-10-25 10:00:00+07',
    'PAID', 10.00
);

-- Temp table still holds the earlier copied snapshot.
SELECT SUM(total_amount)
FROM tmp_oct_paid_rows
WHERE customer_id = 3;
-- 40

-- Ordinary view reads base tables, seeing uncommitted changes from this transaction:
SELECT SUM(total_amount)
FROM v_paid_order_lines
WHERE customer_id = 3
  AND ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07';
-- 50

ROLLBACK;
~~~

The temp table lacks order `1011` because it captured rows only at `CREATE TEMP TABLE ... AS`. Within the same transaction, the ordinary view sees the newly `INSERT`ed base row. Upon `ROLLBACK`, the insert is undone too.

**Key point:** "Views read live data" does not bypass transaction isolation. Inside a snapshot-isolated transaction like `REPEATABLE READ`, newly committed changes from other transactions remain hidden per visibility rules, whereas **the current transaction's own** changes are visible.

### 8.2. A CTE belongs to its statement's snapshot

Re-running a CTE in a new statement evaluates against data visible in that new statement's snapshot. It does not retain results from the prior run just because the CTE shares a name.

### 8.3. Views are dynamic definitions, not caches

When running two reports at two points in time:

- A view reflects data per each query's snapshot;
- A temp table holds its loaded snapshot until edited/reloaded;
- Two independent CTE queries recompute logic against what each statement sees.

When a report requires **strict cross-query consistency across multiple `SELECT`s**, using an ordinary view alone is not enough. You need an appropriate transaction isolation level or a fixed snapshot/temp table.

### 8.4. Temp snapshots do not replace transaction isolation

`CREATE TEMP ... AS SELECT` copies query results as of creation time. Subsequent base-table edits do not sync to the temp table.

While helpful for consistent multi-step reporting, it does not guarantee **all tables across an entire workflow** were read from one consistent snapshot. If two temp tables are built by two separate `SELECT`s under `READ COMMITTED`, concurrent writes can make them reflect two different instants.

To ensure cross-statement snapshot consistency, combine your choice of CTE/view/temp table with `REPEATABLE READ` isolation or an explicit consistent-read strategy.

## 9. Performance: Do Not Pick Solely by "Which Runs Fastest"

### 9.1. CTEs can often be optimized together with the outer query

In many modern DBMSs, a read-only CTE can be integrated by the optimizer into the overall execution plan—great for structuring logic without creating a physical table.

However:

- A CTE referenced multiple times may be materialized or re-evaluated depending on rules.
- Recursive CTEs follow dedicated evaluation rules.
- CTEs with volatile/side-effecting functions or DML have restrictions.
- Complex or materialized CTEs can block predicate pushdown in some plans.

**Never claim CTEs are always faster than views or temp tables.**

### 9.2. Ordinary views typically expand onto base-table queries

For non-materialized views, the database expands the definition and optimizes jointly with predicates from the calling `SELECT`. Indexes on `orders`, `customers`, and base tables accelerate:

~~~sql
SELECT *
FROM v_paid_order_lines
WHERE ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07';
~~~

Candidate index on `orders`:

~~~sql
CREATE INDEX idx_orders_status_time_customer
ON orders (order_status, ordered_at, customer_id);
~~~

An index helps plans filtering by status and time. On tiny sample tables, sequential scans are cheaper. Weigh write overhead, selectivity, time distribution, and DBMS optimizer behavior.

### 9.3. Temp tables have creation and write overhead

Temp tables help when:

- An **expensive** intermediate result is reused multiple times;
- Multiple SQL statements need **the exact same snapshot**;
- You need indexes/statistics on the intermediate dataset;
- A pipeline needs custom multi-step edits or merges on intermediate rows;
- A massive monolithic query is too hard to optimize or operate.

Yet they incur real costs:

- Executing the source `SELECT` to load;
- Writing temp rows to memory/disk storage per engine;
- Building indexes and running `ANALYZE` if needed;
- Managing lifecycle and cleanup;
- Preventing the optimizer from optimizing **across the two-statement boundary**;
- Risking stale temp data if sources change.

A single-run CTE query can be far faster and simpler than writing millions of rows into a temp table only to `SELECT` from it once.

### 9.4. Reuse count is a factor, not an absolute formula

There is no universal rule saying "reuse twice = create a temp table." Weigh:

- Cost of computing the intermediate set once;
- How many times and how it is reused;
- Size of the intermediate output;
- Whether per-report filters can push down to base tables;
- Cost of creating, indexing, and dropping the temp table;
- Benefit of indexing intermediate data;
- Consistency requirements;
- Temp-space contention when concurrent jobs run.

If three reports filter three different months, materializing **the entire** history into a temp table can perform far worse than running three selective indexed queries.

### 9.5. Measure with execution plans

PostgreSQL:

~~~sql
EXPLAIN
WITH paid_october AS (
    SELECT *
    FROM orders
    WHERE order_status = 'PAID'
      AND ordered_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND ordered_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
)
SELECT customer_id, SUM(total_amount)
FROM paid_october
GROUP BY customer_id;
~~~

For `SELECT` queries on test data, `EXPLAIN (ANALYZE, BUFFERS)` measures real runtime. Remember `ANALYZE` **actually executes the statement**, so DML modifies data—use a controlled transaction/test DB for `CREATE TEMP TABLE AS` or `INSERT`/`UPDATE`.

Watch scans, sort/hash aggregates, actual row counts, temp I/O spills, intermediate write cost, source scan counts, and statistics—never judge by line count of SQL alone.

## 10. Permissions, Security, and View Governance

### 10.1. Views are schema objects with their own grants

When an app/reporting team needs canonical definitions without direct access to every base table, views participate in the privilege model.

Conceptual PostgreSQL example:

~~~sql
-- Run by an admin after the role exists and privileges are planned:
GRANT SELECT ON v_paid_order_lines TO report_reader;
~~~

`report_reader` is a **hypothetical** role not created in our sample dataset. Run this only in an environment where the role exists and security policies are verified.

In PostgreSQL, ordinary views check base-table access as the **view owner** by default in most cases; PostgreSQL 15+ adds `security_invoker` to check base tables as the caller. Interactions with Row-Level Security (RLS) must be designed and tested per version:

~~~sql
-- PostgreSQL 15+ syntax example; do not apply blindly to every view.
CREATE VIEW v_paid_order_lines_invoker
WITH (security_invoker = true)
AS
SELECT
    order_id,
    customer_id,
    total_amount
FROM orders
WHERE order_status = 'PAID';
~~~

Never assume "`GRANT SELECT` on a view is automatically secure" in any engine. Verify:

- Do users still have direct read access on base tables?
- Does the view expose sensitive columns or other tenants?
- Do RLS policies apply under the owner/caller as intended?
- Could functions or expressions leak data via errors or optimizer pushdown?
- Can users create shadowing objects in `search_path`?

### 10.2. Views are not security barriers by default

PostgreSQL offers `security_barrier` for specific security-filtering views. Not every ordinary view acts as an absolute barrier against data leakage through query expressions. When relying on views in security policies, review engine docs, grants, RLS, and direct base-table paths.

Similarly, a view with `WHERE tenant_id = 10` is only a static tenant-10 filter; it is not a general multi-tenant security model when many tenants exist and users can access base tables.

### 10.3. Temporary tables still require care for sensitive data

Temp tables do not share rows across sessions, yet they can still hold PII, financial data, or sensitive records. Watch:

- Temp-space storage location and limits;
- DBA/admin visibility and permissions;
- Leftover data in pooled physical connections;
- Logging/APM tools recording SQL or data;
- Cleanup after errors or aborted transactions;
- Excluding unnecessary sensitive columns from temp tables.

The word "temporary" **does not mean automatically encrypted, securely wiped immediately, or unobservable**.

### 10.4. CTEs create no grantable object

A CTE runs under the enclosing query's read/write privileges. It creates no schema object for `GRANT SELECT ON cte_name`. When your goal is **governing a shared access interface**, views fit far better.

## 11. Parameterization and Change Control

### 11.1. CTEs can accept per-request parameters

JDBC/PostgreSQL example:

~~~sql
WITH paid_in_range AS (
    SELECT
        customer_id,
        total_amount
    FROM orders
    WHERE order_status = 'PAID'
      AND ordered_at >= ?
      AND ordered_at < ?
)
SELECT
    customer_id,
    SUM(total_amount) AS revenue
FROM paid_in_range
GROUP BY customer_id;
~~~

The two `?` placeholders are **start and end timestamp** parameters bound cleanly by the driver. Because CTEs live inside each query invocation, they work naturally with dynamic parameters.

### 11.2. Ordinary views do not accept parameters like functions

Ordinary views have no standard syntax like:

~~~sql
-- NOT standard parameterized CREATE VIEW syntax:
CREATE VIEW v_paid_orders(start_date, end_date) AS ...
~~~

An optional column list in `CREATE VIEW` **is column naming, not input parameters**. To filter by date, apply `WHERE` when querying the view, or use a **table-valued function / stored function** if your DBMS supports it and requirements demand it.

### 11.3. Temp tables can materialize one job's parameterized slice

Suppose a job runs for a reporting period:

~~~sql
CREATE TEMP TABLE tmp_job_orders AS
SELECT *
FROM orders
WHERE order_status = 'PAID'
  AND ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07';
~~~

If a second job runs for November, it loads **November's slice** into its own session/job temp table. A temp table never re-evaluates its contents just because a read query supplies different parameters.

### 11.4. Views require versioning and migrations like APIs

When multiple systems depend on a view, renaming columns or changing revenue formulas can break numerous dashboards. Manage changes via migrations, dependency audits, and versioned interfaces when needed.

One strategy is creating `v_paid_order_lines_v2` for breaking changes so consumers migrate smoothly. Never stuff per-request custom logic into one giant view and keep modifying its definition constantly.

## 12. Where Do Materialized Views and Persistent Summary Tables Fit?

The three main options do not cover every case.

### 12.1. Materialized views: persisted results shared across sessions

When an aggregate report serves **many users**, recomputing on every read is too costly, and bounded staleness is acceptable, consider a **materialized view**.

PostgreSQL:

~~~sql
CREATE MATERIALIZED VIEW mv_paid_revenue_by_month AS
SELECT
    DATE_TRUNC(
        'month',
        o.ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::DATE AS month_local,
    o.customer_id,
    COUNT(*) AS paid_order_count,
    SUM(o.total_amount) AS revenue
FROM orders AS o
WHERE o.order_status = 'PAID'
GROUP BY
    DATE_TRUNC(
        'month',
        o.ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::DATE,
    o.customer_id;
~~~

Query:

~~~sql
SELECT customer_id, paid_order_count, revenue
FROM mv_paid_revenue_by_month
WHERE month_local = DATE '2026-10-01'
ORDER BY revenue DESC, customer_id;
~~~

Returns 250, 200, 90, 40 once created/refreshed against the sample data.

Compared to ordinary views:

- **Stores result data** readable across many sessions.
- Supports indexes per DBMS capabilities.
- **Does not automatically reflect base-table `INSERT`/`UPDATE`s immediately**.
- Requires a refresh/maintenance workflow.

PostgreSQL:

~~~sql
REFRESH MATERIALIZED VIEW mv_paid_revenue_by_month;
~~~

Additional refresh modes and restrictions vary by version. Never treat `REFRESH MATERIALIZED VIEW` as free; it consumes resources and can impact concurrent reads depending on mode.

### 12.2. Materialized views vs. temporary tables

| Need | Temporary table | Materialized view |
| --- | --- | --- |
| Multiple statements inside one job/session | Great fit | Possible, but excessive schema overhead |
| Multiple sessions/users sharing precomputed data | Outside typical scope | Better fit |
| Point-in-time snapshot for a single job run | Good | Less suitable when results are shared globally |
| Long-lived persisted outputs | No | Yes |
| Long-term refresh, grants, index management | Limited by temp lifetime | Managed as a schema object |
| Auto-cleanup when job ends | Yes | Does not track job lifecycles |

When intermediate data must be shared across **multiple workers**, use a **persistent work table** keyed by `job_id` with status, TTL, and grants rather than a temp table. That also differs from a materialized view, especially when individual rows need edits and job-level auditing.

### 12.3. Indexed views and auto-maintained summaries in other engines

SQL Server provides indexed views under strict rules. Cloud data warehouses offer auto-refreshed materialized views. Never assume every `CREATE VIEW` is materialized, or that PostgreSQL's `CREATE MATERIALIZED VIEW` runs verbatim on MySQL/SQL Server/Oracle.

The core rule remains: **know the result's lifetime and consumers** before picking an object type.

## 13. Differences Across SQL DBMSs

Concepts carry over broadly, yet keywords, temp lifetimes, and optimizer mechanics differ.

### 13.1. PostgreSQL

- `WITH name AS (...) SELECT ...` for statement-scoped CTEs.
- `CREATE VIEW ... AS SELECT ...` for persistent views.
- `CREATE TEMP TABLE ... AS SELECT ...` for session temp tables; `ON COMMIT PRESERVE ROWS`/`DELETE ROWS`/`DROP` govern commit behavior.
- Supports indexes and `ANALYZE` on temp tables.
- Supports `CREATE MATERIALIZED VIEW` and `REFRESH MATERIALIZED VIEW`.
- PostgreSQL 12+ adds `MATERIALIZED`/`NOT MATERIALIZED` hints on eligible CTEs; not equivalent to temp tables.

### 13.2. MySQL 8.x

MySQL 8.0+ supports CTEs, including recursive CTEs in MySQL syntax:

~~~sql
WITH paid_orders AS (
    SELECT customer_id, total_amount
    FROM orders
    WHERE order_status = 'PAID'
)
SELECT customer_id, SUM(total_amount)
FROM paid_orders
GROUP BY customer_id;
~~~

View:

~~~sql
CREATE VIEW v_paid_orders AS
SELECT customer_id, total_amount
FROM orders
WHERE order_status = 'PAID';
~~~

Temporary table:

~~~sql
CREATE TEMPORARY TABLE tmp_paid_orders AS
SELECT customer_id, total_amount
FROM orders
WHERE order_status = 'PAID';
~~~

Notes:

- Uses `CREATE TEMPORARY TABLE` rather than PostgreSQL's `TEMP` keyword alone.
- Temp tables are session-scoped and cleaned up when the connection closes per MySQL rules.
- `CREATE TEMPORARY TABLE` has distinct transaction/rollback rules: never assume creating/dropping temp tables rolls back like PostgreSQL.
- `WITH`, views, and temp tables have different optimizer, grant, and version behaviors from PostgreSQL.
- Standard MySQL lacks a native `CREATE MATERIALIZED VIEW` equivalent to PostgreSQL; use persistent summary tables and refresh jobs instead.

### 13.3. SQL Server

T-SQL supports CTEs, typically preceded by `;WITH` when following another statement in a batch:

~~~sql
;WITH paid_orders AS (
    SELECT customer_id, total_amount
    FROM dbo.orders
    WHERE order_status = 'PAID'
)
SELECT customer_id, SUM(total_amount) AS revenue
FROM paid_orders
GROUP BY customer_id;
~~~

The CTE name applies only to **the single statement immediately following its definition**. Views are schema objects created with `CREATE VIEW`/`CREATE OR ALTER VIEW` per version and batch rules.

Local temporary tables use a `#` prefix:

~~~sql
SELECT customer_id, total_amount
INTO #tmp_paid_orders
FROM dbo.orders
WHERE order_status = 'PAID';

SELECT customer_id, SUM(total_amount) AS revenue
FROM #tmp_paid_orders
GROUP BY customer_id;

DROP TABLE #tmp_paid_orders;
~~~

Specifics:

- Local temp tables `#name` are scoped to session/stored procedure under T-SQL rules.
- SQL Server also has `##global_temp_name` with different visibility semantics; do not equate it with session temp tables.
- Table variables `@name` behave differently from temp tables in optimization and transaction rollback.
- Indexed views exist under strict constraints.
- Never copy PostgreSQL's `ON COMMIT DROP` into SQL Server.

### 13.4. Oracle Database

Oracle supports CTEs via `WITH` and views via `CREATE VIEW`. For "temporary tables," Oracle is known for **Global Temporary Tables (GTT)**:

~~~sql
CREATE GLOBAL TEMPORARY TABLE tmp_paid_orders (
    customer_id  NUMBER,
    total_amount NUMBER(12, 2)
)
ON COMMIT DELETE ROWS;
~~~

Then within a session:

~~~sql
INSERT INTO tmp_paid_orders (
    customer_id, total_amount
)
SELECT customer_id, total_amount
FROM orders
WHERE order_status = 'PAID';
~~~

**Crucial difference:** in an Oracle GTT, **the table definition persists permanently in the schema**, while **the rows inside are private to each session or transaction**. `ON COMMIT DELETE ROWS` clears rows per transaction; `ON COMMIT PRESERVE ROWS` retains them per session. Never treat Oracle `CREATE GLOBAL TEMPORARY TABLE` as "each session creates a brand-new table definition that auto-drops on disconnect" like PostgreSQL.

Oracle also provides private temporary tables in newer versions with a distinct lifecycle. Check the exact temp-table type for your Oracle version.

### 13.5. SQLite

SQLite supports CTEs, views, and connection-scoped `TEMP` tables:

~~~sql
CREATE TEMP TABLE tmp_paid_orders AS
SELECT customer_id, total_amount
FROM orders
WHERE order_status = 'PAID';
~~~

Temp data belongs to the SQLite connection under SQLite's transaction rules. Ordinary views live in the schema, while `TEMP VIEW`s are connection-scoped. SQLite's optimizer and concurrency model differ sharply from PostgreSQL; never copy temp-table tuning patterns intended for large warehouses without benchmarking on SQLite.

### 13.6. Comparison table

| DBMS | CTE | Ordinary view | Typical temporary table | Lifecycle notes |
| --- | --- | --- | --- | --- |
| PostgreSQL | `WITH` | `CREATE VIEW` | `CREATE TEMP TABLE` | Session temp with `ON COMMIT` |
| MySQL 8+ | `WITH` | `CREATE VIEW` | `CREATE TEMPORARY TABLE` | Bound to physical session |
| SQL Server | `;WITH` | `CREATE VIEW` | `#local_temp`, `##global_temp` | Scoped by session/proc and table type |
| Oracle | `WITH` | `CREATE VIEW` | `GLOBAL TEMPORARY TABLE` | Definition can persist long-term; rows are temporary |
| SQLite | `WITH` | `CREATE VIEW` | `CREATE TEMP TABLE` | Connection-scoped `TEMP` |
| DuckDB & analytical engines | Usually CTEs/views | Per engine | Per-engine temp support | Verify exact syntax and lifecycle |

Never substitute this table for your running DBMS's official documentation, especially with connection pools, clusters, or special session modes.

## 14. Decision Tree for Choosing the Right Tool

~~~text
What do you need to reuse?
|
+-- Only one SELECT/UPDATE/INSERT statement?
|      |
|      +-- Need to break up logic for readability?
|             → CTE (WITH)
|
+-- Multiple SQL statements needing the same logic definition?
|      |
|      +-- Multiple sessions / services / users?
|             → Ordinary view
|                  |
|                  +-- Too expensive to recompute, staleness acceptable?
|                         → Consider materialized view / summary table
|
+-- Multiple SQL statements in one job needing the same computed data?
|      |
|      +-- Within a single transaction / physical session?
|             → Temporary table
|
+-- Multiple workers / connections needing the same snapshot?
       → Persistent work table with job_id/TTL or
         materialized/shared staging per requirements,
         DO NOT rely on session temp tables
~~~

This is an **initial decision framework**. Also weigh privileges, DBMS version, compute cost, freshness, locking, row counts, and deployment requirements.

### 14.1. Practical scenarios

| Scenario | Initial choice | Why |
| --- | --- | --- |
| One query for top 10 best-selling products | CTE | Only needs grouping/naming inside one statement |
| Multiple reports sharing one "valid `PAID` order" rule | View | Standardizes shared logic long-term |
| An ETL job filtering, normalizing, reconciling, and exporting three reports from one dataset | Temporary table | Needs to read/edit intermediate results across steps |
| High-traffic dashboard queried every second by thousands with heavy aggregates | Materialized view / summary table | Reuses precomputed data across many sessions |
| A CTE referenced three times inside one `SELECT` | CTE still fits | No need to jump to temp tables solely due to multiple references |
| Filter rule varies per request (date, region) | CTE or `SELECT` from shared view | Parameters live in the query, not hard-coded into a view |
| Intermediate data must be read by a different worker's connection | Job-scoped persistent staging table | Session temp tables are not shared |
| Security report must restrict visible columns | View + proper grants/RLS | Views form part of data-interface governance |
| Task processing millions of rows with repeated joins | Evaluate temp table vs. materialization | Choose only after measuring cost and reuse scope |
| A `SELECT` reading 10 rows | CTE or direct `SELECT` | Temp table overhead is unnecessary |
| Must freeze results as of job start even while base tables mutate | Temp snapshot or persisted job snapshot | Ordinary views re-read base data per query snapshot |

## 15. Common Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Thinking CTEs last until end of transaction | Next statement cannot find the CTE | Use a temp table if multiple statements need it |
| Thinking CTEs always materialize | Misjudging performance and predicate pushdown | Inspect execution plans and optimizer behavior |
| Thinking ordinary views pre-store data | Every `SELECT` may still pay `JOIN`/aggregate costs | Consider materialized views when caching is needed |
| Creating a separate view per month/day | Schema bloat and maintenance pain | Keep logic in a shared view; filter dates in `SELECT` |
| Using a temp table for one small `SELECT` | Unnecessary write and cleanup overhead | Use a CTE or subquery |
| Assuming temp tables share across connections | Other connections cannot see the data | Pin the session or use a job-shared persistent table |
| Forgetting `ON COMMIT DROP` or `DROP` in pools | Name collisions or stale data across pooled sessions | Manage lifecycle explicitly and scope to transactions |
| Thinking PostgreSQL temp tables always clear on `COMMIT` | Rows persist under default `PRESERVE ROWS` | Declare `ON COMMIT` explicitly as needed |
| Applying PostgreSQL temp assumptions to Oracle GTT | Confusing definition lifetime vs. row lifetime | Separate schema metadata from temporary rows |
| Overlooking temp-table shadowing of base tables | Queries accidentally read the temp table | Use `tmp_` prefixes and schema-qualify base tables |
| Thinking temp tables auto-reflect base changes | Reports read stale snapshots | Reload/update explicitly when required |
| Thinking views always see new commits regardless of isolation | Misreading snapshot visibility | Understand MVCC and isolation levels |
| Indexing every temp table | High write/index build overhead | Index only when measured workloads benefit |
| Thinking CTAS preserves source PK/FK/indexes | Expected constraints are missing | Add explicit constraints/indexes if needed |
| Treating a view as the sole security policy | Base tables or RLS may still leak | Design `GRANT`, owner/invoker, and RLS properly |
| Putting `ORDER BY` inside a view/CTE expecting sorted output | Outer queries can reorder rows | Put `ORDER BY` on the outermost `SELECT` |
| Creating temp tables expecting every HTTP request to read them | Pools swap physical connections | Keep within one connection/transaction or use persistent staging |
| Thinking materialized views auto-update immediately | Reports display stale data | Configure refresh jobs and freshness SLAs |
| Copying temp-table syntax verbatim across DBMSs | Syntax or scoping bugs | Verify target dialect and version |
| Choosing tools solely by SQL line count | Hard to maintain or slow | Start from lifetime and reuse scope |

## 16. Practice Exercises

Use `customers` and `orders` from Section 3. Run view/temp snippets in a test database with `CREATE` privileges; to re-run, drop old objects or pick new names. For `ON COMMIT DROP` temp tables, create and read inside the same transaction.

### Exercise 1 — Choosing a CTE for a single report

Requirement: a single `SELECT` computing October `PAID` revenue per customer sorted descending. Which tool fits best?

**Answer:** a CTE fits cleanly to separate filtering and grouping within one statement.

~~~sql
WITH paid_oct AS (
    SELECT customer_id, total_amount
    FROM orders
    WHERE order_status = 'PAID'
      AND ordered_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND ordered_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
)
SELECT customer_id, SUM(total_amount) AS revenue
FROM paid_oct
GROUP BY customer_id
ORDER BY revenue DESC, customer_id;
~~~

Results by ID: `2:250`, `1:200`, `4:90`, `3:40`.

### Exercise 2 — Can a CTE be used in the next statement?

~~~sql
WITH x AS (SELECT 10 AS n)
SELECT n FROM x;

SELECT n FROM x;
~~~

**Answer:** the second statement cannot reference the first statement's CTE `x`. CTE scope is **one statement**. For multi-statement reuse, use a temp table, view, or table.

### Exercise 3 — Reusing a CTE twice in one statement

Count October `PAID` orders and sum revenue in **one SQL statement**.

**Answer:**

~~~sql
WITH paid_oct AS (
    SELECT total_amount
    FROM orders
    WHERE order_status = 'PAID'
      AND ordered_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND ordered_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
)
SELECT
    (SELECT COUNT(*) FROM paid_oct) AS paid_count,
    (SELECT SUM(total_amount) FROM paid_oct) AS revenue;
~~~

Output: `paid_count = 6` and `revenue = 580`. Both reference **the same CTE**, without guaranteeing the engine scans the source only once.

### Exercise 4 — Standardizing shared logic

Three reports across different sessions all need `PAID` orders joined with customer names. Should each copy a CTE or share a view?

**Answer:** a view makes more sense to share one canonical definition:

~~~sql
CREATE VIEW v_paid_order_lines AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    c.city,
    o.ordered_at,
    o.total_amount
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.order_status = 'PAID';
~~~

Reports then `SELECT` from the view and add date, customer, or grouping clauses.

### Exercise 5 — Is a view a cache?

A new `PAID` order commits. Will a subsequent query on an ordinary view see the new order?

**Answer:** yes, once data is visible under the query's transaction/isolation rules. Ordinary views store **definitions**, not frozen row sets. No refresh is needed for ordinary views; materialized views are a separate mechanism.

### Exercise 6 — Dynamic reporting periods

A view is used for October, November, and December. Should you create three separate views with hard-coded dates?

**Answer:** normally no. Use one shared `PAID` view and pass parameterized date bounds in `SELECT`:

~~~sql
SELECT customer_id, SUM(total_amount)
FROM v_paid_order_lines
WHERE ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
GROUP BY customer_id;
~~~

For another month, simply bind different date boundaries.

### Exercise 7 — Three SELECTs over one precomputed set

An ETL job runs three separate aggregations over October data and needs a fixed intermediate result. What should you choose?

**Answer:** a temporary table scoped to the job/transaction, provided all statements share one physical session and DBMS support.

~~~sql
BEGIN;

CREATE TEMP TABLE tmp_oct_totals
ON COMMIT DROP
AS
SELECT
    customer_id,
    SUM(total_amount) AS revenue
FROM orders
WHERE order_status = 'PAID'
  AND ordered_at >=
      TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND ordered_at <
      TIMESTAMPTZ '2026-11-01 00:00:00+07'
GROUP BY customer_id;

SELECT * FROM tmp_oct_totals ORDER BY revenue DESC;
SELECT * FROM tmp_oct_totals WHERE revenue >= 100;
SELECT SUM(revenue) FROM tmp_oct_totals;

COMMIT;
~~~

All three reports share the exact intermediate dataset computed before `COMMIT`.

### Exercise 8 — ON COMMIT DROP

In PostgreSQL:

~~~sql
BEGIN;
CREATE TEMP TABLE tmp_x ON COMMIT DROP AS SELECT 1 AS n;
SELECT * FROM tmp_x;
COMMIT;
SELECT * FROM tmp_x;
~~~

Will the `SELECT` after `COMMIT` succeed?

**Answer:** no, because `ON COMMIT DROP` drops the table at `COMMIT`.

### Exercise 9 — ON COMMIT DELETE ROWS

In PostgreSQL, how does `ON COMMIT DELETE ROWS` differ from `ON COMMIT DROP`?

**Answer:** `DELETE ROWS` keeps the temp table definition in the session while deleting all rows on commit. `DROP` deletes the entire temp table. `PRESERVE ROWS` keeps rows across commits until the table/session ends or rows are modified.

### Exercise 10 — Connection pools

Request A creates `tmp_report` and returns the connection to the pool. Request B checks out another connection and tries `SELECT` from `tmp_report`. Is it guaranteed to succeed?

**Answer:** no. Temp tables belong to a physical session/connection, and Request B may get a different session. Redesign to create/use/drop within one transaction/connection, or use a persistent job table for shared data.

### Exercise 11 — Views vs. temp tables on new data

A temp table copied 6 October `PAID` orders. Another valid `PAID` order is inserted into the base table afterward without reloading the temp table. Does the temp table automatically have 7 rows?

**Answer:** no. The temp table keeps its 6 loaded rows unless manually updated/reloaded. An ordinary view over the base table sees 7 rows in a new query per transaction visibility.

### Exercise 12 — Indexing temp tables

A temp table has four rows and is read twice. Should you create three indexes and run `ANALYZE` solely because the DBMS allows it?

**Answer:** not automatically. Index creation and maintenance would exceed any savings. Reserve temp indexes and stats for large temp tables with repeated joins/filters after measuring workloads.

### Exercise 13 — Does CTAS copy constraints?

~~~sql
CREATE TEMP TABLE tmp_orders AS
SELECT * FROM orders;
~~~

Can you conclude `tmp_orders.order_id` has the same `PRIMARY KEY` and foreign keys as `orders`?

**Answer:** no. `CREATE TABLE AS` does not copy constraints, indexes, or defaults by default. If you need uniqueness or FKs on a temp table, add them explicitly per DBMS features.

### Exercise 14 — SQL Server temp naming

Write conceptual T-SQL storing `PAID` results in a local temp table.

**Answer:**

~~~sql
SELECT customer_id, total_amount
INTO #tmp_paid_orders
FROM dbo.orders
WHERE order_status = 'PAID';

SELECT customer_id, SUM(total_amount) AS revenue
FROM #tmp_paid_orders
GROUP BY customer_id;

DROP TABLE #tmp_paid_orders;
~~~

Never use PostgreSQL's `ON COMMIT DROP` in T-SQL.

### Exercise 15 — Oracle GTT vs. PostgreSQL temp tables

An Oracle GTT is created once in a schema and each session inserts its own rows. When a session ends, is the GTT definition dropped like a PostgreSQL temp table?

**Answer:** no. In an Oracle GTT, **metadata/definition can persist permanently**, while the rows inside are temporary per transaction or session. Distinguish definition lifetime from row lifetime.

### Exercise 16 — Multiple users needing the same computed result table

A dashboard serving thousands of users needs the same heavy aggregate, and hourly updates are acceptable. Choose ordinary view, per-session temp table, or materialized view/summary table?

**Answer:** consider a **materialized view or persistent summary table** refreshed on a controlled schedule. It reuses precomputed data across sessions. Ordinary views recompute; session temp tables cannot be shared across users.

### Exercise 17 — View security

Can you create a tenant-filtered view and be certain other tenants' data can never leak?

**Answer:** no. Audit direct base-table grants, owner vs. invoker, RLS, tenant predicates, query expressions, and DBMS version. Views are **one component of security design**, never the entire policy.

### Exercise 18 — Combining views and CTEs

A system shares `v_paid_order_lines`. A report needs the top 2 customers by October revenue. Write a CTE query reading from the view.

**Answer:**

~~~sql
WITH customer_revenue AS (
    SELECT
        customer_id,
        customer_name,
        SUM(total_amount) AS revenue
    FROM v_paid_order_lines
    WHERE ordered_at >=
          TIMESTAMPTZ '2026-10-01 00:00:00+07'
      AND ordered_at <
          TIMESTAMPTZ '2026-11-01 00:00:00+07'
    GROUP BY customer_id, customer_name
)
SELECT customer_id, customer_name, revenue
FROM customer_revenue
ORDER BY revenue DESC, customer_id
LIMIT 2;
~~~

Output: Binh `250`, An `200`. **The view reuses business rules**, while the CTE structures one specific report query.

### Exercise 19 — Is sorting inside a view enough?

Someone defines a view with `ORDER BY revenue DESC` and the outer query runs `SELECT * FROM view`. Is the final presentation order guaranteed?

**Answer:** never rely on ordering inside a view/CTE as an output contract. For deterministic order, place `ORDER BY` on the **outermost `SELECT`**, including tie-breakers if needed.

### Exercise 20 — One job across multiple workers

Three independent workers, each on its own database connection, need to read shared progress and normalized rows of the same import batch. Should the first worker create a temp table?

**Answer:** usually no. Use a **persistent staging/work table** with `job_id`, constraints, and grants, or a suitable shared store. Session temp tables are not shared worker storage.

### Exercise 21 — Choosing tools across five scenarios

Pick CTE, view, temp table, or materialized view/summary table for:

1. One analytical query with 4 filter/grouping steps.
2. Five dashboards sharing the "paid order" definition.
3. One transaction reading the same intermediate snapshot across 6 `SELECT`s.
4. Hundreds of sessions reading precomputed aggregates tolerating 10-minute lag.
5. One `SELECT` referencing the same named subquery in two branches.

**Suggested answers:** (1) CTE; (2) view; (3) temporary table; (4) materialized view / summary table; (5) CTE. Then benchmark performance and verify DBMS rules, grants, and freshness.

## 17. Design Checklist

Before creating a CTE, view, or temporary table, answer:

1. **Usage scope:** One statement, multiple statements in one session, or multiple sessions?
2. **What is being reused:** A logic definition or precomputed data?
3. **Lifetime:** End of SQL statement, `COMMIT`, session close, or long-term?
4. **Parameters:** Does logic vary per request by date/customer/tenant?
5. **Freshness:** Must queries see the latest changes, or is a snapshot acceptable?
6. **Consistency:** Must multiple SQL statements share one snapshot, or can each read fresh?
7. **Sharing:** Are multiple physical connections, workers, or app servers involved?
8. **Connection pooling:** Session pooling or transaction pooling, cleanup, and reuse risks?
9. **Privileges:** Need shared `SELECT` grants, RLS, or column restrictions?
10. **Maintenance:** Who owns the view? Are migrations and versioning defined?
11. **Sensitive data:** Are you copying unnecessary PII into temporary tables?
12. **Size:** How many rows are in the intermediate set, and how many times is it read?
13. **Performance:** Need indexes, statistics, predicate pushdown, or materialization?
14. **Constraints:** Does CTAS lack unique/foreign keys needed downstream?
15. **Dialect:** How do `ON COMMIT`, `CREATE TEMPORARY`, `#temp`, and Oracle GTT differ?
16. **Cleanup:** Could temp tables linger after errors, rollbacks, or pooled connections?
17. **Sorting:** Does the outermost `SELECT` have `ORDER BY` when deterministic order matters?
18. **Scalability:** If shared across jobs, should you use persistent staging with `job_id`?

## 18. Summary

**CTEs, views, and temporary tables are not merely three equivalent ways to write SQL.** They address different reuse scopes:

- **CTEs:** name and decompose logic **within one SQL statement**. Ideal for making a complex query readable and optimizer-friendly; **they vanish after the statement** and do not create physical tables by default.
- **Ordinary views:** store **persistent query definitions in the schema**, shared across statements, connections, and applications under grants. Ideal for stable business rules, though **they do not cache data by default**.
- **Temporary tables:** store **actual intermediate rows** scoped to a session/transaction, letting multiple SQL statements reuse or modify a snapshot. They require lifecycle, connection, staleness, and write/index-cost management.
- **Materialized views / summary tables:** additional options when **sharing precomputed results across sessions** with explicit refresh and storage policies.

Choose first with two questions: **"At what scope must this result or definition be reused?"** and **"Do readers need fresh data on every read, or the same precomputed intermediate snapshot?"** Only then optimize with indexes, caching, execution plans, transactions, and privileges.

**Rule of thumb:** *one statement → think CTE; multiple consumers sharing one definition → think view; multiple steps in one session needing the same computed snapshot → think temporary table.* Never confuse reuse scope with speed or data freshness.
