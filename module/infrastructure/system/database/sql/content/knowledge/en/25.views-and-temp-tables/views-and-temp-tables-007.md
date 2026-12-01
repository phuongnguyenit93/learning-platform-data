# Materialized Views and Differences from Ordinary Views

An aggregate query may have to scan millions of transactions, join multiple tables, and recompute revenue every time a user opens a dashboard. To make the SQL reusable, you can create a **view**. Yet if the query itself is slow, naming it with `CREATE VIEW` does not automatically make it run faster: each time an ordinary view is queried, the DBMS still must compute results from source data according to its execution plan.

Another option is a **materialized view**: the DBMS **physically stores the query's result rows** so subsequent reads can use the precomputed output. In return, those stored results can become **stale** when base tables change, requiring a **refresh** workflow.

This lesson belongs to the **Views and Intermediate Tables** chapter of Database SQL. The main examples use **PostgreSQL** and clearly distinguish four concepts:

1. **Ordinary view:** stores a **query definition**, not a separate persistent copy of result rows.
2. **Materialized view:** stores **both the definition and the result data** as of the most recent creation or refresh.
3. **Intermediate / summary table:** stores data as a regular table actively maintained by an application or pipeline.
4. **Refresh:** recomputes materialized data from sources; does not imply automatic immediate updates on every `INSERT`/`UPDATE`/`DELETE` to base tables.

To observe the difference firsthand, we will create both objects returning the same columns, modify the orders table, and compare what each object displays **before and after `REFRESH`**.

## 1. What Is an Ordinary View?

An ordinary view (*virtual view*) is a **named database object** defined by a `SELECT` query.

Example:

```sql
CREATE VIEW v_paid_orders AS
SELECT order_id, shop_id, placed_on, amount
FROM orders
WHERE status = 'paid';
```

You can then query it:

```sql
SELECT *
FROM v_paid_orders
WHERE shop_id = 10;
```

Key point: in PostgreSQL, an ordinary view **does not hold a pre-saved copy of all `SELECT` rows**. When querying the view, the DBMS combines the view definition with the outer query to fetch matching data from underlying tables/objects.

### 1.1. A view is not a new table

A `CREATE VIEW` statement primarily stores **query logic** and metadata. It is not:

```sql
CREATE TABLE paid_orders_copy AS
SELECT ...
```

`CREATE TABLE ... AS SELECT` creates a physical table holding data as of execution time. An ordinary view is not a one-time result copy like that.

### 1.2. When base tables change, an ordinary view sees changes right away

Suppose the view selects orders with `status = 'paid'`. Once a transaction updates an order from `pending` to `paid` and **commits**, new `SELECT`s from the view see that order according to the reader's transaction isolation rules.

There is no separate `REFRESH VIEW` command to "update data" in a PostgreSQL ordinary view; the view is always evaluated against source data visible to the running query.

**Note:** "right away" here means according to the **transaction snapshot**. A `REPEATABLE READ` transaction opened before the writer committed continues seeing its earlier snapshot. That does not mean the view caches stale data; that is transaction isolation.

### 1.3. Why are ordinary views still so useful?

Views help:

- **Name a reusable query** shared in many places.
- **Centralize business logic**, such as filtering only `paid` orders.
- **Hide complexity** of joins, expressions, and filters.
- **Provide a stable data interface** for reporting apps.
- **Control exposed columns** and pair with permissions when security is configured properly.

However, a view does not magically turn a heavy aggregation into a lightweight query. Performance still depends on base-table indexes, execution plans, data volume, and filter selectivity.

## 2. What Is a Materialized View?

A materialized view also has a defining `SELECT` query. The big difference is that **its `SELECT` results are physically stored as rows** inside the materialized view itself.

In PostgreSQL:

```sql
CREATE MATERIALIZED VIEW mv_paid_daily AS
SELECT
    shop_id,
    placed_on,
    COUNT(*) AS paid_orders,
    SUM(amount) AS revenue
FROM orders
WHERE status = 'paid'
GROUP BY shop_id, placed_on
WITH DATA;
```

`WITH DATA` populates result rows immediately upon creation. Afterward:

```sql
SELECT *
FROM mv_paid_daily
ORDER BY placed_on, shop_id;
```

reads **those stored rows**, without re-running the entire source aggregation on every `SELECT`.

Diagram:

```text
ORDINARY VIEW
┌───────────────┐        ┌────────────────────────────┐
│ orders table  │ ─────► │ v_paid_daily               │
│ keeps changing│        │ Stores SELECT logic        │
└───────────────┘        │ New query reads sources    │
                         │ per query snapshot         │
                         └────────────────────────────┘

MATERIALIZED VIEW
┌───────────────┐  CREATE / REFRESH  ┌───────────────────┐
│ orders table  │ ─────────────────► │ mv_paid_daily     │
│ keeps changing│                    │ Stores result rows│
└───────────────┘                    └───────────────────┘
                                             │
                                      Faster SELECT on
                                      some workloads,
                                      but can be stale
```

A materialized view is a trade-off between:

- **Precomputation cost** and storage footprint.
- **Read query speed** over pre-aggregated data.
- **Data freshness** between refreshes.
- **Operational cost and complexity of refreshing**.

### 2.1. A materialized view is not an auto-TTL cache

In core PostgreSQL, `CREATE MATERIALIZED VIEW` neither sets up an automatic refresh schedule nor refreshes automatically when base tables change. You must call `REFRESH MATERIALIZED VIEW` or build an external job to trigger it.

Some other DBMSs offer automatic, scheduled, or incremental refresh mechanisms; those are **engine-specific features**, not universal defaults of every materialized view.

### 2.2. Materialized data can be indexed

Because a PostgreSQL materialized view stores physical rows, you can create indexes on its output columns to accelerate common read queries.

Conversely, you cannot create a physical index directly on a PostgreSQL **ordinary view** as if it had its own rows; you index the base tables, or use a materialized view / summary table where appropriate.

## 3. Core Comparison Table

| Criterion | Ordinary view | Materialized view (PostgreSQL) |
| --- | --- | --- |
| Stores `SELECT` definition | Yes | Yes |
| Stores its own physical result rows | No | Yes |
| Sees source changes on next query | Per transaction snapshot, live | Only after an appropriate refresh |
| Requires `REFRESH` to update stored results | No | Yes |
| Storage for result rows | No separate row set | Yes, can be large |
| Can create indexes directly on results | Not like a physical table | Yes |
| Query speed | Depends on base query and optimizer | Can be fast when reading precomputed rows |
| Data update overhead | No separate refresh step | Requires recomputing and maintaining indexes |
| Can contain complex JOINs/aggregates | Yes | Yes |
| Automatically speeds up every query | No | No |
| Direct `INSERT` into the object | Some simple views allow it; aggregate views usually do not | Cannot directly update materialized views with regular DML |
| Best fit | Shared logic needing current source results | Heavy reports where policy tolerates lag |

Never conclude a materialized view is always better than a view: if users require the **latest values after every commit**, or if base queries are already fast via indexes, a materialized view merely adds storage and operational overhead.

## 4. Preparing the PostgreSQL Test Database

In PostgreSQL, a materialized view stores data similarly to a persistent physical relation. To keep access and refresh examples stable across multiple statements or sessions, we use **regular tables in a dedicated schema** rather than `TEMP TABLE`s.

**Run only in a learning/sandbox database.** The statements below create a new schema `demo_mv_317`. Never run in production if that schema name is already used for anything else.

### 4.1. Creating the schema and two source tables

```sql
CREATE SCHEMA demo_mv_317;

CREATE TABLE demo_mv_317.shops (
    shop_id INTEGER PRIMARY KEY,
    shop_name TEXT NOT NULL UNIQUE
);

CREATE TABLE demo_mv_317.orders (
    order_id INTEGER PRIMARY KEY,
    shop_id INTEGER NOT NULL
        REFERENCES demo_mv_317.shops (shop_id),
    placed_on DATE NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('paid', 'pending', 'cancelled')),
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0)
);
```

Each `orders` row represents **one order**, already holding its order total `amount`. If a system stores line items in `order_items`, never `JOIN` in a way that multiplies `orders.amount` and inflates revenue.

### 4.2. Inserting two shops and ten orders

```sql
INSERT INTO demo_mv_317.shops (shop_id, shop_name)
VALUES
    (10, 'North Store'),
    (20, 'South Store');

INSERT INTO demo_mv_317.orders
    (order_id, shop_id, placed_on, status, amount)
VALUES
    ( 1, 10, DATE '2025-08-01', 'paid',      100),
    ( 2, 10, DATE '2025-08-01', 'paid',       50),
    ( 3, 20, DATE '2025-08-01', 'paid',       80),
    ( 4, 10, DATE '2025-08-02', 'paid',       70),
    ( 5, 20, DATE '2025-08-02', 'pending',   120),
    ( 6, 20, DATE '2025-08-03', 'paid',       40),
    ( 7, 10, DATE '2025-08-03', 'cancelled',  60),
    ( 8, 20, DATE '2025-08-03', 'paid',       90),
    ( 9, 10, DATE '2025-08-04', 'paid',       30),
    (10, 20, DATE '2025-08-04', 'paid',       45);
```

The dataset has **10 orders**:

- **8 `paid` orders**.
- **1 `pending` order** (ID 5), not counted in paid revenue.
- **1 `cancelled` order** (ID 7), not counted in paid revenue.

### 4.3. Computing source revenue before creating views

```sql
SELECT
    shop_id,
    placed_on,
    COUNT(*) AS paid_orders,
    SUM(amount) AS paid_revenue
FROM demo_mv_317.orders
WHERE status = 'paid'
GROUP BY shop_id, placed_on
ORDER BY placed_on, shop_id;
```

Result:

| Date | Shop | Paid orders | Paid revenue |
| --- | ---: | ---: | ---: |
| 2025-08-01 | 10 | 2 | 150 |
| 2025-08-01 | 20 | 1 | 80 |
| 2025-08-02 | 10 | 1 | 70 |
| 2025-08-03 | 20 | 2 | 130 |
| 2025-08-04 | 10 | 1 | 30 |
| 2025-08-04 | 20 | 1 | 45 |

Total paid revenue is:

```text
150 + 80 + 70 + 130 + 30 + 45 = 505
```

Cross-check with another query:

```sql
SELECT
    COUNT(*) AS paid_order_count,
    SUM(amount) AS total_paid_revenue
FROM demo_mv_317.orders
WHERE status = 'paid';
```

Result: `paid_order_count = 8` and `total_paid_revenue = 505.00`.

On August 2, shop 20 has only a `pending` order, so it has **no paid-revenue row**. On August 3, shop 10 has only a `cancelled` order, so it also has **no row**. That is normal `GROUP BY` behavior over a filtered set, not a view bug.

## 5. Creating an Ordinary View for Daily Shop Reporting

```sql
CREATE VIEW demo_mv_317.v_daily_paid_sales AS
SELECT
    o.placed_on,
    o.shop_id,
    COUNT(*) AS paid_orders,
    SUM(o.amount) AS paid_revenue
FROM demo_mv_317.orders AS o
WHERE o.status = 'paid'
GROUP BY o.placed_on, o.shop_id;
```

This view encapsulates the rule:

> Each output row represents a **date–shop pair with at least one paid order**; `paid_orders` is the count of paid orders and `paid_revenue` is the sum of their `amount`.

Query it like a table in `SELECT`:

```sql
SELECT
    placed_on,
    shop_id,
    paid_orders,
    paid_revenue
FROM demo_mv_317.v_daily_paid_sales
ORDER BY placed_on, shop_id;
```

This produces the six rows from Section 4.3.

### 5.1. Adding filters when querying the view

```sql
SELECT *
FROM demo_mv_317.v_daily_paid_sales
WHERE shop_id = 10
  AND placed_on >= DATE '2025-08-01'
  AND placed_on <  DATE '2025-08-05'
ORDER BY placed_on;
```

Result:

| Date | Shop | Paid orders | Paid revenue |
| --- | ---: | ---: | ---: |
| 2025-08-01 | 10 | 2 | 150 |
| 2025-08-02 | 10 | 1 | 70 |
| 2025-08-04 | 10 | 1 | 30 |

The outer `WHERE` lets callers scope their report. The PostgreSQL optimizer can push eligible predicates down into the view query, depending on safety and the execution plan. Having a view does not mean the engine must always compute all shops/dates before filtering.

### 5.2. When to use an ordinary view

Use an ordinary view when:

- You need a **shared logic source** referenced by multiple queries.
- Source changes should appear immediately in new reads per isolation rules.
- The underlying query is reasonably fast or well-indexed on base tables.
- You want to update SQL logic in one place without duplicating data.
- Callers need to filter freely on source fields without storing endless pre-sliced variants.

**Never name a view `v_...` and assume its data is cached.** In PostgreSQL, `CREATE VIEW` does not pre-store those six rows.

## 6. Creating a Materialized View from the Same Logic

We can repeat the SQL or reference the ordinary view we just created:

```sql
CREATE MATERIALIZED VIEW demo_mv_317.mv_daily_paid_sales AS
SELECT
    placed_on,
    shop_id,
    paid_orders,
    paid_revenue
FROM demo_mv_317.v_daily_paid_sales
WITH DATA;
```

Here, the materialized view evaluates the ordinary view at creation time and stores the physical rows.

### 6.1. Comparing initial results

```sql
SELECT *
FROM demo_mv_317.v_daily_paid_sales
ORDER BY placed_on, shop_id;

SELECT *
FROM demo_mv_317.mv_daily_paid_sales
ORDER BY placed_on, shop_id;
```

Immediately after `WITH DATA`, both queries return the **exact same six rows**, because source data has not changed between steps.

Yet the two objects work differently:

- `v_daily_paid_sales` evaluates the source query against the statement snapshot.
- `mv_daily_paid_sales` reads the six rows **materialized** at creation time.

### 6.2. Creating a materialized view directly without an ordinary view

```sql
CREATE MATERIALIZED VIEW demo_mv_317.mv_daily_paid_direct AS
SELECT
    placed_on,
    shop_id,
    COUNT(*) AS paid_orders,
    SUM(amount) AS paid_revenue
FROM demo_mv_317.orders
WHERE status = 'paid'
GROUP BY placed_on, shop_id
WITH DATA;
```

This is a **second materialized view**, purely illustrating the direct form and not needed for later comparisons. You may skip running this if you prefer keeping only one materialized view in the lab.

Building on an ordinary view promotes **logic sharing**; defining directly reduces dependency layers. Neither makes the materialized view auto-update.

## 7. Key Experiment: Base Table Changes, Two Views Diverge

Now insert another paid order into an existing date/shop:

```sql
INSERT INTO demo_mv_317.orders
    (order_id, shop_id, placed_on, status, amount)
VALUES
    (11, 10, DATE '2025-08-01', 'paid', 25);
```

Once the `INSERT` commits (under standard autocommit, it commits immediately), August 1 revenue for shop 10 rises from **150** to **175**, and paid orders rise from 2 to 3.

### 7.1. Ordinary view returns the new result

```sql
SELECT placed_on, shop_id, paid_orders, paid_revenue
FROM demo_mv_317.v_daily_paid_sales
WHERE placed_on = DATE '2025-08-01'
  AND shop_id = 10;
```

Result:

| Date | Shop | Paid orders | Paid revenue |
| --- | ---: | ---: | ---: |
| 2025-08-01 | 10 | 3 | 175 |

Because the ordinary view reads committed source data under the current snapshot, it sees the new order.

### 7.2. Materialized view still returns the old stored result

```sql
SELECT placed_on, shop_id, paid_orders, paid_revenue
FROM demo_mv_317.mv_daily_paid_sales
WHERE placed_on = DATE '2025-08-01'
  AND shop_id = 10;
```

Result:

| Date | Shop | Paid orders | Paid revenue |
| --- | ---: | ---: | ---: |
| 2025-08-01 | 10 | 2 | 150 |

**This is not an aggregation bug**: the materialized view still holds the snapshot from when it was last built. It has not been refreshed.

### 7.3. Comparing totals across all dates/shops

```sql
SELECT SUM(paid_revenue) AS live_revenue
FROM demo_mv_317.v_daily_paid_sales;

SELECT SUM(paid_revenue) AS stored_revenue
FROM demo_mv_317.mv_daily_paid_sales;
```

Immediately after the change:

```text
ordinary view     → 530
materialized view → 505
difference        → 25
```

Math:

```text
Initial source         = 505
New order              =  25
Current source         = 530
Materialized view      = 505 (not yet refreshed)
```

If two queries run in separate transactions while another writer keeps modifying data, timing can affect comparisons. For this experiment, keep source data steady while reading so you observe clearly.

## 8. Updating Stored Data with REFRESH MATERIALIZED VIEW

To synchronize materialized results with the current source query:

```sql
REFRESH MATERIALIZED VIEW demo_mv_317.mv_daily_paid_sales;
```

Then:

```sql
SELECT *
FROM demo_mv_317.mv_daily_paid_sales
WHERE placed_on = DATE '2025-08-01'
  AND shop_id = 10;
```

Now the materialized view returns:

```text
paid_orders  = 3
paid_revenue = 175
```

Total materialized revenue is **530**, matching the ordinary view while no further source writes happen.

### 8.1. What does REFRESH do?

In PostgreSQL, `REFRESH MATERIALIZED VIEW` re-executes the materialized view's defining query to replace the stored result set with fresh results.

`REFRESH`:

- **Does not modify** base-table rows.
- **Does not require** rewriting `CREATE MATERIALIZED VIEW`.
- **Does not run automatically** when base tables receive `INSERT`/`UPDATE`/`DELETE`.
- **Can consume substantial resources** if the source aggregation is large.
- Should not be assumed to be a general incremental algorithm updating only changed groups; core PostgreSQL normally re-evaluates the defining query.

### 8.2. When REFRESH starts, which snapshot does it read?

The refresh's source query reads according to DBMS transaction/snapshot rules at the time it begins. If another transaction commits **after the refresh snapshot is taken**, those changes will not appear in the just-completed refresh.

Hence, "refresh just finished" **does not mean** no newer source updates exist. Freshness must be tracked with a clear convention: snapshot timestamp, refresh completion time, source watermark, or an accepted lag window.

### 8.3. Does refreshing multiple times duplicate orders in the MV?

No. A materialized view aggregating by `(placed_on, shop_id)` does not accumulate duplicates across refreshes. If sources are unchanged, running:

```sql
REFRESH MATERIALIZED VIEW demo_mv_317.mv_daily_paid_sales;
REFRESH MATERIALIZED VIEW demo_mv_317.mv_daily_paid_sales;
```

still yields the exact same six rows. It **rebuilds from the source query**, rather than `INSERT`ing onto old results.

## 9. INSERT, UPDATE, and DELETE on Sources All Affect Refreshes

It is not just `INSERT`. Starting from the post-Section-8 state (including order 11), apply three edits:

```sql
-- Update a paid order's amount from 70 to 90:
UPDATE demo_mv_317.orders
SET amount = 90
WHERE order_id = 4;

-- Confirm a pending order as paid:
UPDATE demo_mv_317.orders
SET status = 'paid'
WHERE order_id = 5;

-- Remove a paid record completely from the source:
DELETE FROM demo_mv_317.orders
WHERE order_id = 8;
```

These are illustrative sandbox operations, not real refund or audit-deletion policies. In real systems, physically deleting orders may be disallowed; adjustments or status events are used instead.

### 9.1. New live results

```sql
SELECT *
FROM demo_mv_317.v_daily_paid_sales
ORDER BY placed_on, shop_id;
```

| Date | Shop | Paid orders | Paid revenue |
| --- | ---: | ---: | ---: |
| 2025-08-01 | 10 | 3 | 175 |
| 2025-08-01 | 20 | 1 | 80 |
| 2025-08-02 | 10 | 1 | 90 |
| 2025-08-02 | 20 | 1 | 120 |
| 2025-08-03 | 20 | 1 | 40 |
| 2025-08-04 | 10 | 1 | 30 |
| 2025-08-04 | 20 | 1 | 45 |

Total:

```text
175 + 80 + 90 + 120 + 40 + 30 + 45 = 580
```

Breakdown of the difference:

```text
Refreshed state after order 11   = 530
Order 4 amount 70 -> 90          = +20
Order 5 pending -> paid          = +120
Deleted paid order 8 (amount 90) = -90
Source after changes             = 580
```

### 9.2. Materialized view remains stale before refresh

After modifying the source but **before** calling `REFRESH` again, `mv_daily_paid_sales` still totals **530** with only six groups. Notably, it still lacks the `(2025-08-02, shop 20)` group because that group previously had only a `pending` order.

### 9.3. Refreshing picks up newly emerging groups too

```sql
REFRESH MATERIALIZED VIEW demo_mv_317.mv_daily_paid_sales;

SELECT *
FROM demo_mv_317.mv_daily_paid_sales
ORDER BY placed_on, shop_id;
```

Now there are **seven groups**, totaling 580. `(2025-08-02, shop 20)` appears with revenue 120; `(2025-08-03, shop 20)` drops from 130 to 40.

**Because a materialized view stores query results**, when source edits cause new groups to appear, old groups to vanish, or group totals to change, refreshing reflects all three cases.

## 10. WITH DATA and WITH NO DATA

PostgreSQL lets you create a materialized view **with** or **without** data populated initially.

### 10.1. WITH DATA — create and populate immediately

```sql
CREATE MATERIALIZED VIEW demo_mv_317.mv_shop_totals AS
SELECT
    shop_id,
    COUNT(*) AS paid_orders,
    SUM(amount) AS paid_revenue
FROM demo_mv_317.orders
WHERE status = 'paid'
GROUP BY shop_id
WITH DATA;
```

The object is ready for `SELECT` immediately after creation. On the post-Section-9 dataset:

| shop_id | paid_orders | paid_revenue |
| ---: | ---: | ---: |
| 10 | 5 | 295 |
| 20 | 4 | 285 |

Check: `295 + 285 = 580`, paid orders `5 + 4 = 9`.

### 10.2. WITH NO DATA — create definition, not yet readable

```sql
CREATE MATERIALIZED VIEW demo_mv_317.mv_shop_totals_later AS
SELECT
    shop_id,
    COUNT(*) AS paid_orders,
    SUM(amount) AS paid_revenue
FROM demo_mv_317.orders
WHERE status = 'paid'
GROUP BY shop_id
WITH NO DATA;
```

An **unpopulated** materialized view is not equivalent to a valid empty table. In PostgreSQL, querying an unpopulated materialized view directly raises an error until it is refreshed with data:

```sql
-- Running this now raises an error because the MV is not populated:
SELECT * FROM demo_mv_317.mv_shop_totals_later;
```

To populate it:

```sql
REFRESH MATERIALIZED VIEW demo_mv_317.mv_shop_totals_later;

SELECT *
FROM demo_mv_317.mv_shop_totals_later
ORDER BY shop_id;
```

After refresh, it contains the same two rows as `mv_shop_totals`.

### 10.3. When to use WITH NO DATA?

- When you want to create the schema structure first and populate in a separate deployment step.
- When you want to control the timing of the initial load job.
- To separate fast DDL deployment from heavy initial data generation.

Never hand an unpopulated materialized view to a dashboard expecting it to show 0 rows: PostgreSQL refuses normal reads prior to the first refresh.

### 10.4. REFRESH ... WITH NO DATA

PostgreSQL also supports:

```sql
REFRESH MATERIALIZED VIEW demo_mv_317.mv_shop_totals_later
WITH NO DATA;
```

This discards the populated state so the object can no longer be queried until `REFRESH ... WITH DATA` is run again. It is not a "faster refresh"; understand the consequence of making the data temporarily unreadable.

## 11. Creating Indexes on a Materialized View

Suppose reports regularly filter by `placed_on` and `shop_id`:

```sql
SELECT paid_orders, paid_revenue
FROM demo_mv_317.mv_daily_paid_sales
WHERE placed_on = DATE '2025-08-02'
  AND shop_id = 20;
```

You can add an index:

```sql
CREATE UNIQUE INDEX uq_mv_daily_paid_sales_317
ON demo_mv_317.mv_daily_paid_sales (placed_on, shop_id);
```

Because the defining query uses `GROUP BY placed_on, shop_id`, results contain **at most one row per key pair**. A unique index matches the exact grain of the materialized data.

### 11.1. Two benefits of a unique index

- Accelerates lookups filtering by the key, depending on optimizer and data distribution.
- In PostgreSQL, satisfies a key prerequisite for calling `REFRESH MATERIALIZED VIEW CONCURRENTLY`.

If a materialized view can contain multiple rows with the same `(placed_on, shop_id)`, a unique index on those columns will fail. Never tack on arbitrary technical columns to force uniqueness if the query itself was supposed to have one row per pair.

### 11.2. Indexes are not guaranteed to be used

Our sample tables have only a handful of rows. PostgreSQL may choose a sequential scan even with an index because scanning a tiny relation is cheaper than an index lookup.

At real production scale, indexes help substantially when queries filter on output columns. Still, indexes consume storage and increase build/maintenance cost during refreshes.

### 11.3. Where do indexes go for an ordinary view?

You cannot do this in PostgreSQL:

```sql
-- INTENTIONALLY INVALID: an ordinary view has no physical rows to index.
CREATE INDEX idx_v_paid_sales
ON demo_mv_317.v_daily_paid_sales (placed_on, shop_id);
```

Instead, consider indexing the base table:

```sql
CREATE INDEX idx_orders_paid_date_shop_317
ON demo_mv_317.orders (placed_on, shop_id)
WHERE status = 'paid';
```

Base-table indexes can also help the materialized view's defining query **during refresh**, depending on the execution plan. In PostgreSQL, `CREATE VIEW` adds only a logical layer, never physical row storage to index.

## 12. Standard REFRESH vs. REFRESH CONCURRENTLY

The two primary refresh modes in PostgreSQL:

```sql
REFRESH MATERIALIZED VIEW demo_mv_317.mv_daily_paid_sales;
```

and:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY
    demo_mv_317.mv_daily_paid_sales;
```

### 12.1. Standard REFRESH

A regular refresh replaces the stored results. While running, it **blocks concurrent `SELECT` queries** trying to read that materialized view due to the lock PostgreSQL acquires.

For tiny materialized views, that lock is brief; for large aggregate reports, consider the impact on active dashboard readers.

### 12.2. REFRESH CONCURRENTLY

`CONCURRENTLY` is designed so refreshing **does not block ordinary `SELECT` queries on the materialized view the way a standard refresh does**. Readers continue reading the existing materialized snapshot while a new result set is computed and applied.

In return, this mode carries specific prerequisites and overhead. Never assume `CONCURRENTLY` means "zero locks, zero resource cost, and every `SELECT` sees live source data immediately."

### 12.3. Prerequisites for CONCURRENTLY in PostgreSQL

For a materialized view to refresh concurrently:

1. The materialized view must **already be populated**.
2. It must have **at least one unique index**.
3. That unique index must be **strictly over output column names**, not an expression index.
4. The index must **cover all rows** (not a partial index with `WHERE`).
5. Multiple refreshes cannot run concurrently against the same materialized view as uncoordinated jobs.

The index from Section 11 meets all requirements:

```sql
CREATE UNIQUE INDEX uq_mv_daily_paid_sales_317
ON demo_mv_317.mv_daily_paid_sales (placed_on, shop_id);
```

Once created and populated:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY
    demo_mv_317.mv_daily_paid_sales;
```

### 12.4. Indexes that do NOT qualify for CONCURRENTLY

A partial unique index:

```sql
-- Does NOT qualify for CONCURRENTLY if this is the only unique index:
CREATE UNIQUE INDEX uq_mv_recent_only_317
ON demo_mv_317.mv_daily_paid_sales (placed_on, shop_id)
WHERE placed_on >= DATE '2025-08-01';
```

This index covers only a subset of rows, failing the full-table uniqueness requirement of `REFRESH ... CONCURRENTLY`.

An expression unique index:

```sql
-- Also does NOT qualify if this is the only unique index:
CREATE UNIQUE INDEX uq_mv_derived_317
ON demo_mv_317.mv_daily_paid_sales (
    (placed_on + 0),
    shop_id
);
```

It indexes an expression rather than bare column names. These snippets only illustrate **disqualifying index types**—do not create them in your test setup.

If a materialized view also has a valid full-column unique index like `uq_mv_daily_paid_sales_317`, having additional partial or expression indexes does not disqualify it.

### 12.5. Can CONCURRENTLY be used with WITH NO DATA?

No. A materialized view created `WITH NO DATA` is **not populated**, so it cannot be refreshed with `CONCURRENTLY`. Run a standard refresh first to populate it, then use `CONCURRENTLY` once a valid unique index exists.

Also, `REFRESH ... CONCURRENTLY` cannot be combined with `WITH NO DATA`.

### 12.6. Read timeline during concurrent refresh

```text
t0: materialized view holds total 530
t1: orders table already holds total 580
t2: REFRESH CONCURRENTLY starts
t3: queries reading the MV continue reading the existing version
t4: refresh finishes, new results become visible
t5: new queries reading the MV see total 580 (if source unchanged)
```

For already-open transactions/snapshots, exact visibility depends on isolation level and start time. The core point is that `CONCURRENTLY` prioritizes **unblocked reads** over forcing callers to wait for the refresh.

## 13. Does Refresh Run Automatically on a Schedule?

In core PostgreSQL, a materialized view **does not watch base-table changes to auto-refresh**. To refresh periodically, build or configure an orchestration mechanism outside `CREATE MATERIALIZED VIEW`:

- An OS or platform job scheduler.
- An ETL/ELT step triggered after data ingestion finishes.
- An application background worker running scheduled tasks.
- A PostgreSQL scheduling extension if installed and managed in your environment.

For example, a job may periodically run:

```sql
REFRESH MATERIALIZED VIEW CONCURRENTLY
    demo_mv_317.mv_daily_paid_sales;
```

according to application policy. **The SQL command itself schedules nothing**; it executes **once when invoked**.

### 13.1. Choosing refresh frequency based on data requirements

Suppose order data updates continuously:

| Dashboard requirement | Suitable approach |
| --- | --- |
| Revenue updated after every commit | Ordinary view or synchronously maintained summary table |
| 5–15 minute lag acceptable | Scheduled materialized view refresh, if cost permits |
| End-of-day reporting | Refresh after end-of-day ingestion/reconciliation completes |
| Prior-month numbers rarely change | Materialized view/summary refreshed when adjustments occur |
| Report must stay consistent across multiple source tables | Refresh after pipeline confirms a consistent watermark |

Never pick a refresh interval by guesswork. A heavy materialized view can take minutes to refresh; if the schedule runs more frequently than the refresh duration, jobs collide or pile up. Monitor duration, source rows, failures, and data age.

### 13.2. Handling refresh failures

A production system must know:

- When did the most recent **successful** refresh finish?
- Is a refresh currently running?
- If the job fails, may dashboards keep showing **stale data**?
- Once staleness exceeds the SLA threshold, does the app warn, refuse, or fall back to live queries?

In PostgreSQL, a failed refresh leaves old data intact rather than producing a new dataset. Never update a `"last_successful_refresh"` timestamp in monitoring **before the refresh actually finishes and commits**.

### 13.3. REFRESH is not automatically incremental

A common false expectation:

> Only order 11 was added, so `REFRESH` will only compute that single order.

In standard PostgreSQL, `REFRESH MATERIALIZED VIEW` re-evaluates the defining query to build the new materialized dataset. While the engine optimizes execution plans and `CONCURRENTLY` diffs old vs. new output rows when applying changes, never claim full incremental maintenance merely from using a materialized view.

If you must update revenue buckets **immediately on every order change** without re-scanning history, consider a **pipeline-maintained summary table** with idempotent insert/update/delete handling and proper transactions. Some other engines support incremental materialized views under specific constraints.

## 14. Data Freshness: Materialized Views Answer a Different Question

A dashboard can ask: "What is shop 10's revenue **right now**?" or "What was shop 10's revenue **as of the latest finalized aggregation**?" Those are different questions.

An ordinary view fits the first question. A materialized view fits the second when your system defines refresh schedules or cutoffs.

### 14.1. Data freshness, as-of time, and refresh time

Distinguish at least three timestamps:

| Timestamp | Meaning |
| --- | --- |
| `source_event_time` | When the business event occurred |
| `source_committed_at` / source watermark | Cutoff up to which source data is ingested/confirmed |
| `last_successful_refresh_at` | When the refresh job completed successfully |

`last_successful_refresh_at` does not prove every event prior to that timestamp had arrived in the source. A transaction that occurred yesterday but ingested after this morning's refresh will be absent from this morning's materialized snapshot.

When sources have **ingestion lag** and multiple streams, pair the refresh timestamp with the **ingested/reconciled source watermark** instead of slapping a "real-time" badge on the UI just because a job ran recently.

### 14.2. A materialized view is not an immutable historical snapshot

If you re-run refresh after backdated edits to last month's transactions, last month's numbers in the materialized view also change.

Therefore, a materialized view does not replace **locked historical reporting snapshots**. To preserve "exact figures published at 18:00 on month-end," build versioned/immutable report snapshots with a dedicated period-close process.

### 14.3. Reconciling source vs. materialized results

After Section 9's final edits and successful refresh:

```sql
SELECT
    (SELECT COUNT(*)
     FROM demo_mv_317.orders
     WHERE status = 'paid') AS source_paid_orders,
    (SELECT SUM(paid_orders)
     FROM demo_mv_317.mv_daily_paid_sales) AS mv_paid_orders,
    (SELECT SUM(amount)
     FROM demo_mv_317.orders
     WHERE status = 'paid') AS source_revenue,
    (SELECT SUM(paid_revenue)
     FROM demo_mv_317.mv_daily_paid_sales) AS mv_revenue;
```

With no concurrent writes in flight:

| `source_paid_orders` | `mv_paid_orders` | `source_revenue` | `mv_revenue` |
| ---: | ---: | ---: | ---: |
| 9 | 9 | 580 | 580 |

This reconciles stored results in a sandbox dataset. In live systems with concurrent writes, reconcile inside a consistent snapshot transaction or against a shared **watermark** so timing differences are not mistaken for materialized-view corruption.

### 14.4. Communicating lag in the UI

A notice such as:

> Data aggregated as of the 08:00 successful update; late-arriving transactions will appear in the next refresh.

is far more accurate than claiming "live data" when querying a periodic materialized view. Base that timestamp on the **actual successful job completion**, not when the user opened the dashboard.

## 15. Choosing the Grain: Materialize by Day–Shop or by Month?

In our example, each row of `mv_daily_paid_sales` is a pair:

```text
(placed_on, shop_id) → paid_orders, paid_revenue
```

This is the materialized view's **grain**. It determines:

- How many rows are stored.
- Which queries the MV can answer.
- The natural key for a unique index.
- Flexibility for downstream slice-and-dice analysis.

### 15.1. Rolling up from day–shop to monthly totals

We can roll up the existing materialized view to monthly revenue:

```sql
SELECT
    DATE_TRUNC('month', placed_on::timestamp)::date AS month_start,
    shop_id,
    SUM(paid_orders) AS paid_orders,
    SUM(paid_revenue) AS paid_revenue
FROM demo_mv_317.mv_daily_paid_sales
GROUP BY
    DATE_TRUNC('month', placed_on::timestamp)::date,
    shop_id
ORDER BY month_start, shop_id;
```

Because day–shop buckets do not overlap and all represent paid orders, summing daily revenue into months is mathematically valid.

In our post-refresh dataset:

| Month | Shop | Paid orders | Paid revenue |
| --- | ---: | ---: | ---: |
| 2025-08 | 10 | 5 | 295 |
| 2025-08 | 20 | 4 | 285 |

### 15.2. You cannot recover days from a monthly grain

If you only materialized **month–shop** rows, a user wanting revenue for August 2 alone cannot recover it from the monthly total.

Too coarse a grain is fast yet loses analytical detail. Too fine a grain approaches base-table size, erasing precomputation gains.

**Choose grain based on the full set of reporting questions**, not just one demo query's speed.

### 15.3. COUNT and SUM roll up cleanly; AVG is trickier

If a daily materialized view stores:

```sql
COUNT(*) AS paid_orders,
SUM(amount) AS paid_revenue,
AVG(amount) AS avg_order_amount
```

the **simple average of daily AVGs** does not generally equal the true overall average, because each day has a different order count.

To compute the true monthly average, calculate:

\[
AVG_{\text{month}}
=
\frac{\sum_{\text{day}} paid\_revenue}
     {\sum_{\text{day}} paid\_orders}
\]

when every order in the count has a non-null amount and the denominator is non-zero.

If `amount` can be `NULL`, the right denominator for `AVG(amount)` is **`COUNT(amount)`**, not `COUNT(*)`. Therefore, materialized views used for downstream averages should store both **sum** and **non-null count** when further rollups are required.

### 15.4. Missing dimensions cannot be filtered later

If users need revenue broken down by `payment_method` while the materialized view stores only `(placed_on, shop_id)`, you cannot derive per-method revenue from day–shop totals.

Options:

- Add `payment_method` to `GROUP BY` and output columns.
- Create another materialized view for that reporting need.
- Query base tables for rare detailed slices.
- Maintain a flexible summary table if updates are complex.

Avoid packing dozens of dimensions into one materialized view "just to support every filter," as row combinations and storage explode rapidly.

## 16. Joining a Materialized View with Live Dimension Data

Our sample materialized view stores `shop_id`, not `shop_name`. We can fetch the latest shop name via a `JOIN` at read time:

```sql
SELECT
    m.placed_on,
    s.shop_name,
    m.paid_orders,
    m.paid_revenue
FROM demo_mv_317.mv_daily_paid_sales AS m
JOIN demo_mv_317.shops AS s
  ON s.shop_id = m.shop_id
ORDER BY m.placed_on, s.shop_name;
```

Suppose we rename a shop:

```sql
UPDATE demo_mv_317.shops
SET shop_name = 'Northern Branch'
WHERE shop_id = 10;
```

A new `SELECT` running the `JOIN` query above immediately sees the **new shop name** per transaction snapshot without refreshing the materialized view, because the name is read **from `shops` at query time**.

Meanwhile, `paid_revenue` remains stale if `orders` changed while the materialized view has not yet refreshed.

### 16.1. What if shop_name is included inside the materialized view?

Example:

```sql
CREATE MATERIALIZED VIEW demo_mv_317.mv_daily_paid_with_name AS
SELECT
    v.placed_on,
    v.shop_id,
    s.shop_name,
    v.paid_orders,
    v.paid_revenue
FROM demo_mv_317.v_daily_paid_sales AS v
JOIN demo_mv_317.shops AS s
  ON s.shop_id = v.shop_id
WITH DATA;
```

Now both revenue and name are stored. If `shops.shop_name` changes again, the materialized name **does not update** until `REFRESH`.

This shows: **every materialized column inherits the materialized view's freshness cycle**, unless read live from another table in the outer query.

### 16.2. Can outer joins multiply materialized rows?

Yes. Joining a materialized view to a dimension table containing **multiple rows per key** multiplies materialized rows.

In our example, `shops.shop_id` is a primary key, so the `JOIN` matches at most one row. If a dimension table stores slowly changing versions over time, join using effective-date predicates guaranteeing **at most one matching record per key and date** rather than summing duplicated revenue.

## 17. Materialized Views and Dates with Zero Transactions

`mv_daily_paid_sales` contains only date–shop pairs with at least one paid order. It does not synthesize rows for:

- August 2, shop 20 before order 5 became `paid`.
- August 3, shop 10 with only a `cancelled` order.
- Days with no orders at all.

If a dashboard requires **every date and every shop**, generate a **date spine** and shop set, then `LEFT JOIN` the aggregated results.

### 17.1. Filling zero-activity days when querying the materialized view

```sql
WITH calendar AS (
    SELECT g.day_ts::date AS placed_on
    FROM generate_series(
        TIMESTAMP '2025-08-01',
        TIMESTAMP '2025-08-04',
        INTERVAL '1 day'
    ) AS g(day_ts)
)
SELECT
    c.placed_on,
    s.shop_id,
    s.shop_name,
    COALESCE(m.paid_orders, 0) AS paid_orders,
    COALESCE(m.paid_revenue, 0) AS paid_revenue
FROM calendar AS c
CROSS JOIN demo_mv_317.shops AS s
LEFT JOIN demo_mv_317.mv_daily_paid_sales AS m
    ON m.placed_on = c.placed_on
   AND m.shop_id = s.shop_id
ORDER BY c.placed_on, s.shop_id;
```

Here, `amount` is `NOT NULL` and only paid orders are summed, so `COALESCE` to 0 when **no paid group exists** is sound. If `amount` could be unknown (`NULL`), distinguish **no transactions** from **transactions with unknown `amount`**; never apply `COALESCE` blindly.

With 4 days and 2 shops, this returns **8 rows**. Using post-Section-9 refreshed data, August 3 for shop 10 is filled with 0 because it had only a cancelled order.

### 17.2. Should you materialize every empty date too?

You can materialize the full date–shop grid, but check the size:

```text
365 days × 10,000 shops = 3,650,000 rows/year
```

If dashboards only query one shop for one week, pre-storing every empty combination wastes storage and slows refreshes.

Often it is better to **materialize sparse aggregates** (only active groups), and build the calendar grid at query/BI time. When fixed zero rows must be materialized, bound the grid to each shop's active lifespan.

### 17.3. Fixed-calendar trap inside a materialized view definition

If a materialized view uses `generate_series` ending at `DATE '2025-08-04'`, refreshing in September **will not generate August 5 onward**. A fixed SQL definition bounds each refresh's date range.

Use a maintained calendar table or dynamic date range matching requirements. Even with `CURRENT_DATE` in the definition, a materialized view picks up the new date boundary **only upon refresh**, not on every `SELECT`.

## 18. Views, Materialized Views, CTEs, Temp Tables, and Summary Tables

These structures are often loosely grouped as "intermediate tables," yet their lifetimes and semantics differ.

| Structure | Stores its own data? | Persists across queries? | What happens when sources change? | Best suited for |
| --- | --- | --- | --- | --- |
| Ordinary view | No physical result set stored | Yes, stores definition | New queries read live sources | Reusing logic, fresh data |
| Materialized view | Yes | Yes | Stored data is stale until refresh | Heavy reports tolerating lag |
| `WITH` CTE | Scoped to a single statement | No | Re-evaluated per statement per optimizer | Structuring steps in one query |
| Temporary table | Yes, session- or transaction-scoped per rules | Yes within temp table lifetime | Does not auto-sync with sources | Multi-step processing in one session |
| Permanent summary table | Yes | Yes | Updated by custom code/ETL/triggers | Controlled incremental updates or custom state |
| Application cache | Outside DB or in app tier | Depends on TTL/strategy | Invalidated/refreshed explicitly | Offloading high-frequency reads |

### 18.1. CTE MATERIALIZED is NOT CREATE MATERIALIZED VIEW

PostgreSQL supports:

```sql
WITH paid AS MATERIALIZED (
    SELECT *
    FROM demo_mv_317.orders
    WHERE status = 'paid'
)
SELECT shop_id, SUM(amount)
FROM paid
GROUP BY shop_id;
```

The `MATERIALIZED` keyword here hints how to execute **one CTE within a single statement**. It **does not create** a persistent materialized view that other SQL queries can read and refresh later.

Do not confuse:

```sql
WITH paid AS MATERIALIZED (...)
```

with:

```sql
CREATE MATERIALIZED VIEW ... AS SELECT ...;
```

### 18.2. Temporary tables do not auto-sync with sources

```sql
CREATE TEMP TABLE tmp_daily_paid AS
SELECT
    placed_on,
    shop_id,
    SUM(amount) AS revenue
FROM demo_mv_317.orders
WHERE status = 'paid'
GROUP BY placed_on, shop_id;
```

The temp table captures results at execution time. Subsequent source changes **do not update `tmp_daily_paid`**.

Unlike a materialized view, a temp table is session-scoped and applications can `INSERT`/`UPDATE` it directly, whereas a materialized view is governed by its `SELECT` definition and refresh commands.

### 18.3. Self-maintained summary tables

Suppose a pipeline manages:

```sql
CREATE TABLE demo_mv_317.daily_paid_summary (
    placed_on DATE NOT NULL,
    shop_id INTEGER NOT NULL,
    paid_orders BIGINT NOT NULL,
    paid_revenue NUMERIC(14, 2) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (placed_on, shop_id)
);
```

A pipeline can update this table upon order inserts/updates/cancellations, but it must handle every edge case:

- Adding a paid order to a date–shop bucket.
- Changing a paid order's amount.
- Transitioning status between `paid` and `pending` in either direction.
- Deleting or moving an order to another date/shop.
- Retries and late-arriving events.
- Concurrent writers updating the same bucket.
- Periodic reconciliation against source tables.

Never naively write `paid_revenue = paid_revenue + EXCLUDED.paid_revenue` on each ingestion batch if events can be replayed; duplicates would double-count revenue. **Self-maintained summary tables demand idempotency and transactional correctness**, not a "free faster materialized view."

## 19. CREATE OR REPLACE VIEW vs. Altering Materialized Views

### 19.1. Modifying an ordinary view

In PostgreSQL, you can run:

```sql
CREATE OR REPLACE VIEW demo_mv_317.v_daily_paid_sales AS
SELECT
    o.placed_on,
    o.shop_id,
    COUNT(*) AS paid_orders,
    SUM(o.amount) AS paid_revenue
FROM demo_mv_317.orders AS o
WHERE o.status = 'paid'
GROUP BY o.placed_on, o.shop_id;
```

This keeps the same definition to illustrate `CREATE OR REPLACE VIEW`. To change column lists, types, or order, PostgreSQL enforces **compatibility rules** on `CREATE OR REPLACE VIEW`; do not assume unrestricted edits like creating from scratch.

Manage application-facing views via migrations that inspect dependent objects.

### 19.2. REFRESH does not alter the SQL definition

To switch from "paid only" to "paid and pending," running:

```sql
REFRESH MATERIALIZED VIEW demo_mv_317.mv_daily_paid_sales;
```

**does not change** the definition from `WHERE status = 'paid'` to anything else. It merely re-runs **the existing definition**.

When `mv_daily_paid_sales` is built on an ordinary view, updating the ordinary view's definition **can affect the next refresh's output** if PostgreSQL permits the edit and dependent objects stay valid. Even then, materialized data stays unchanged until refresh runs.

### 19.3. There is no CREATE OR REPLACE MATERIALIZED VIEW

PostgreSQL has no `CREATE OR REPLACE MATERIALIZED VIEW` equivalent to `CREATE OR REPLACE VIEW`. To alter a materialized view's query structure, deployments typically **recreate the object** or build a new materialized view and cut queries over in a controlled migration.

Account for:

- Other views depending on the old materialized view.
- Recreating indexes/unique indexes on the new object.
- Re-applying access grants.
- Initial population time.
- Impact on active dashboard readers.
- Renaming/versioning and rollback strategy.

Avoid careless `DROP MATERIALIZED VIEW ... CASCADE` in production, as it can delete dependent objects.

## 20. Security and Access Control

Ordinary views help restrict visible columns. Materialized views add another concern: **data has been physically copied into a separate object**.

### 20.1. Reading an MV does not require the same source privileges

If a role is granted `SELECT` on a materialized view, it can read stored rows inside the materialized view even without direct `SELECT` privileges on all base tables in the same way.

Therefore, if base tables hold sensitive data, treat the materialized view as **a data copy requiring its own authorization and auditing**. Never assume base-table row policies re-evaluate per materialized row on every read.

Example grant for a reporting role **already created and managed by the system**:

```sql
-- Role reporting_reader must already exist.
GRANT USAGE ON SCHEMA demo_mv_317 TO reporting_reader;

GRANT SELECT
ON demo_mv_317.mv_daily_paid_sales
TO reporting_reader;
```

This illustrates grant structure and is **not a required lab step** since `reporting_reader` has not been created. Granting `SELECT` on an MV does not grant access to base tables either.

### 20.2. Ordinary views also require proper security setup

PostgreSQL has specific rules for privileges, ownership, security barriers, base-table checks, and `security_invoker` in supported versions.

For example, PostgreSQL 15+ can create a view checked under caller privileges where suitable:

```sql
CREATE VIEW demo_mv_317.v_paid_orders_invoker
WITH (security_invoker = true) AS
SELECT order_id, shop_id, placed_on, amount
FROM demo_mv_317.orders
WHERE status = 'paid';
```

With this option, ensure the caller holds appropriate base-table privileges. Never treat a view as an absolute security boundary just because it omits a column from `SELECT`.

For row-level security, tenant isolation, or sensitive data, design and test permissions on your exact PostgreSQL/DBMS version.

### 20.3. Who is allowed to refresh?

`REFRESH MATERIALIZED VIEW` is an administrative/data-update operation. Who can run it depends on PostgreSQL version, ownership, and specific privileges (e.g., `MAINTAIN` in supporting PostgreSQL versions).

Do not grant refresh privileges to every reporting account just because they need `SELECT`. Use a dedicated service role for refresh jobs with logging and alerting.

### 20.4. Refresh does not erase sensitive traces elsewhere

If personal data is deleted from base tables under a valid request, an unrefreshed materialized view **still retains the old data**—alongside backups, logs, replicas, or app caches.

When policy requires deleting or masking data, include **materialized copies** and refresh/invalidation workflows, not just base-table deletes.

## 21. Performance: Measure Properly Before Materializing

### 21.1. Measuring the ordinary view query

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    placed_on,
    shop_id,
    paid_orders,
    paid_revenue
FROM demo_mv_317.v_daily_paid_sales
WHERE shop_id = 10
ORDER BY placed_on;
```

In PostgreSQL, this reveals the scans, filters, aggregations, or sorts used to compute results. The optimizer may merge view logic into the outer plan.

### 21.2. Measuring the materialized view query

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    placed_on,
    shop_id,
    paid_orders,
    paid_revenue
FROM demo_mv_317.mv_daily_paid_sales
WHERE shop_id = 10
ORDER BY placed_on;
```

This plan scans **the MV's stored rows** directly rather than scanning and aggregating `orders` on every read. On tiny sample tables, the difference is negligible.

`EXPLAIN ANALYZE` executes the query to measure runtime. Both `SELECT` examples are read-only, yet on production systems they still consume CPU/I/O and hold snapshots—use cautiously.

### 21.3. Total cost goes beyond SELECT latency

To evaluate the trade-off, consider at least:

\[
C_{\text{ordinary}}
\approx
Q \times C_{\text{source query}}
\]

\[
C_{\text{materialized}}
\approx
Q \times C_{\text{MV query}}
+
R \times C_{\text{refresh}}
+
C_{\text{storage/ops}}
\]

where:

- `Q` is the number of user queries over a period.
- `R` is the number of refreshes over the same period.
- `C` represents corresponding costs (CPU, I/O, time, resources).

This is an intuitive model, **not an exact optimizer cost formula**. When `Q` is high and source queries are expensive, materializing pays off. When data changes rapidly and `R` must be high, refresh overhead can wipe out the gain.

### 21.4. Churn rate and MV size

Aggregating 100 million orders into 365 × 100 date–shop groups yields a materialized view orders of magnitude smaller than the source. A materialized view storing nearly every detail of 100 million orders remains huge, even with indexes.

Index, refresh, and vacuum/maintenance costs depend on DBMS and design. Choose materialized views because you **identified repeated expensive queries**, not simply because the base table sounds large.

### 21.5. The optimizer does not auto-rewrite base queries to use an MV

In core PostgreSQL, if an application continues running:

```sql
SELECT SUM(amount)
FROM demo_mv_317.orders
WHERE status = 'paid';
```

the engine **does not automatically redirect** this query to `mv_daily_paid_sales` merely because an equivalent materialized view exists. To benefit from an MV, applications must **query the materialized view directly** or route through an access layer.

Some other DBMSs/data warehouses support *query rewrite* using materialized views; never assume PostgreSQL does this without checking.

## 22. Production Deployment and Maintenance

A materialized-view architecture needs more than a `CREATE` statement.

### 22.1. Recommended rollout workflow

1. Identify repeated reporting queries and the required **grain**.
2. Confirm maximum acceptable data staleness.
3. Design the source query/view and verify `WHERE`/`JOIN` logic.
4. Create the materialized view and perform the initial load.
5. Add indexes for query patterns; if using `CONCURRENTLY`, ensure a valid unique index.
6. Configure read and refresh permissions.
7. Schedule refresh jobs on a timer or post-ingestion trigger.
8. Monitor refresh duration, failures, lag, and disk usage.
9. Switch dashboards to the MV only after reconciliation passes and lag meets SLA.
10. Document schema-change, rebuild, and rollback procedures.

### 22.2. Refresh jobs need overlap protection

A minute-by-minute job might still be running when the next tick fires. Never let multiple workers pile up concurrent refreshes on the same MV causing lock contention.

Use a scheduler with **overlap prevention**, a queue, or an orchestration lock. On failure, log and retry with bounded backoff to avoid retry storms.

### 22.3. Align refresh timing with source ingestion watermarks

If a store-data pipeline starts at 02:00 and finishes at 02:20, a fixed 02:05 refresh captures incomplete data. Trigger the refresh **after the ingestion pipeline confirms completion**, or once a source watermark passes readiness checks.

A materialized view can be completely transactionally consistent with the database snapshot at 02:05 yet still miss business records not yet loaded. **Transaction consistency and source completeness are not the same thing.**

### 22.4. Refresh time does not replace data age

A refresh finishing at 03:00 does not prove source coverage reaches 03:00. Display and monitor at least:

- Last refresh completion time.
- Covered source-data watermark.
- Current lag against target SLA.
- Consecutive refresh failure count.
- Refresh runtime/cost.

If lag breaches thresholds, the app can badge **stale data**, hide time-sensitive metrics, or fall back to source queries if feasible.

## 23. Differences Across DBMSs

Not every DBMS shares the same `CREATE MATERIALIZED VIEW` syntax or refresh semantics.

| DBMS | Relevant capability | Key notes |
| --- | --- | --- |
| **PostgreSQL** | `CREATE MATERIALIZED VIEW`; `REFRESH`; `REFRESH ... CONCURRENTLY` | No built-in auto-schedule in core; `CONCURRENTLY` needs a qualifying unique index and populated MV |
| **Oracle Database** | Materialized views with multiple refresh policies depending on definition | Can support complete/fast refresh, refresh schedules, or query rewrite in supported cases |
| **SQL Server** | Indexed views (*physically indexed views*) under strict rules | Mechanics, definition limits, and index maintenance costs differ from PostgreSQL MVs |
| **MySQL** | No native PostgreSQL-style `CREATE MATERIALIZED VIEW` in standard MySQL | Typically uses summary tables, schedulers/ETL, or caches |
| **SQLite** | No native materialized view with the same syntax | Uses summary tables or snapshots updated by the application |
| **Cloud data warehouses** | Several offer managed materialized views or dynamic tables | Refresh, query limits, auto-rewrite, and compute billing depend on service/version |

### 23.1. Oracle handles refresh differently from PostgreSQL

Oracle offers specialized materialization capabilities. Features like *fast refresh* or *on commit refresh* have strict prerequisites and limits; never copy PostgreSQL syntax straight to Oracle or assume every Oracle query qualifies for fast refresh.

### 23.2. SQL Server indexed views are not PostgreSQL REFRESH copies

SQL Server materializes a view by creating a unique clustered index when the view meets strict indexed-view rules. Maintaining that index happens alongside base-table writes, creating very different **write overhead** and **data freshness** trade-offs compared to PostgreSQL's periodic `REFRESH MATERIALIZED VIEW`.

Check SQL Server restrictions on `SCHEMABINDING`, aggregates, determinism, and `SET` options—never assume every view can be indexed.

### 23.3. Never choose by feature name alone

Two engines may both say "materialized view" while differing on:

- Permitted `SELECT` syntax.
- Incremental vs. full-only refresh.
- Built-in scheduling or on-commit refresh.
- Concurrent updates, locking, and transactions.
- Index and partitioning support.
- Query rewrite, optimizer behavior, and operational cost.

When porting systems, verify the **semantic contract** before translating syntax.

## 24. Common Mistakes

| Mistake or misconception | Why it is wrong | Correct approach |
| --- | --- | --- |
| "Creating a `VIEW` caches data" | Ordinary views store queries, not separate result sets | Use materialized views/summaries for precomputation |
| "Materialized views always show latest data" | Base-table writes do not auto-refresh PostgreSQL MVs | Schedule refreshes and monitor lag |
| Forgetting `REFRESH` after loading data | Dashboards read stale stored results | Trigger refresh post-pipeline or on schedule |
| Calling `REFRESH CONCURRENTLY` without a unique index | PostgreSQL rejects it | Create a full unique index on output columns |
| Using a partial/expression unique index for `CONCURRENTLY` | Does not satisfy the required unique index rule | Use bare columns, no predicate, covering all rows |
| Using `CONCURRENTLY` on a `WITH NO DATA` MV | MV is unpopulated | Run a normal refresh first |
| Assuming `CONCURRENTLY` has zero locks/cost | Still consumes resources and internal coordination | Measure and manage refresh schedules |
| Relying on row order after `CREATE`/`REFRESH` | `SELECT` order is not guaranteed | Put `ORDER BY` on outer `SELECT`s |
| Summing revenue after a multiplying `JOIN` | Totals get double-counted | Pick the right grain and join keys |
| Materializing monthly when daily filters are needed | Detail is lost | Match grain to reporting needs |
| Averaging daily `AVG`s | Ignores per-day sample weights | Store `SUM` and `COUNT`, compute ratio |
| `COALESCE(SUM(amount), 0)` when amounts can be unknown | Confuses `NULL` with genuine zero | Distinguish empty groups from missing values |
| Assuming refresh completion means all sources arrived | Sources may lag or miss batches | Check source watermarks and reconcile |
| Treating an MV as an immutable month-end snapshot | Refreshes overwrite prior numbers if history changes | Store versioned/locked snapshots if needed |
| Editing an ordinary view expecting its MV to update immediately | MV data is not recomputed automatically | Refresh and verify dependencies |
| Running `CREATE OR REPLACE MATERIALIZED VIEW` | Unsupported in PostgreSQL | Run controlled migration/rebuild |
| Granting `SELECT` on MV without checking sensitive data | MV holds a physical copy with its own permissions | Manage grants, tenant/RLS, and data policies |
| Scheduling refreshes faster than runtime | Refresh jobs contend and queue up | Use non-overlapping scheduler and monitoring |
| Creating an index on a PostgreSQL ordinary view | Ordinary views have no physical row storage | Index base tables or use an MV |
| Querying base tables expecting PG to auto-use an MV | Core PG does not auto-rewrite to MVs | Query the MV directly |
| Comparing a view vs. an MV across concurrent writes | Two queries see different snapshots | Compare at the same snapshot/watermark with steady data |

## 25. Practice Exercises with Answers

These exercises use schema `demo_mv_317` and the source state **after Section 9**, unless another point in time is stated. For questions inspecting pre-refresh data, follow the exact step order from the corresponding section.

### Exercise 1 — Two kinds of views

What is the fundamental difference between `v_daily_paid_sales` and `mv_daily_paid_sales`?

**Answer:** An ordinary view stores the `SELECT` definition and re-queries live sources; a materialized view also stores the result row set from its last creation/refresh, so it can become stale.

### Exercise 2 — Initial revenue figure

Before adding order 11 and Section 9's edits, what was total paid revenue?

**Answer:** **505** across 8 paid orders, from buckets 150, 80, 70, 130, 30, and 45.

### Exercise 3 — Same SELECT, different results before refresh

After inserting order 11 (`paid`, 25) for shop 10 on August 1 without refreshing, what revenue do the ordinary view and MV report for that date?

**Answer:** Ordinary view **175**, materialized view **150**. The difference of 25 equals the new order's amount.

### Exercise 4 — Does REFRESH modify base tables?

Does:

```sql
REFRESH MATERIALIZED VIEW demo_mv_317.mv_daily_paid_sales;
```

insert new orders or update `orders`?

**Answer:** No. It re-runs the defining query and updates data **stored inside the MV**, without modifying base-table rows.

### Exercise 5 — Result after four kinds of changes

After `INSERT` order 11 (+25), raising order 4 (+20), marking order 5 `paid` (+120), and deleting order 8 (−90), what is total paid revenue?

**Answer:** `505 + 25 + 20 + 120 - 90 = 580`. There are 9 paid orders in the source.

### Exercise 6 — Where do newly emerging groups appear?

Before order 5 became `paid`, was there a row for August 2, shop 20 in `v_daily_paid_sales`?

**Answer:** No, because that bucket had only a `pending` order. After becoming `paid`, a new row appears with `paid_orders = 1`, `paid_revenue = 120`; the MV receives this row only after refresh.

### Exercise 7 — Indexing for concurrent refresh

Write the index for grain `(placed_on, shop_id)`:

```sql
CREATE UNIQUE INDEX uq_mv_daily_paid_sales_317
ON demo_mv_317.mv_daily_paid_sales (placed_on, shop_id);
```

**Answer:** This is a non-partial unique index on bare output columns, matching the unique date–shop grain and satisfying `REFRESH ... CONCURRENTLY`.

### Exercise 8 — REFRESH CONCURRENTLY on a newly created WITH NO DATA MV

Can you run it immediately?

**Answer:** No. Populate first with a non-concurrent refresh, then use `CONCURRENTLY` once the MV is populated and has a valid unique index.

### Exercise 9 — Is a partial unique index enough?

```sql
CREATE UNIQUE INDEX uq_recent
ON demo_mv_317.mv_daily_paid_sales (placed_on, shop_id)
WHERE placed_on >= DATE '2025-08-01';
```

If this is the only unique index, does it qualify for `CONCURRENTLY`?

**Answer:** No. PostgreSQL requires a unique index covering **all rows**, not a partial index.

### Exercise 10 — Is WITH NO DATA like an empty table?

```sql
CREATE MATERIALIZED VIEW demo_mv_317.mv_empty_start AS
SELECT * FROM demo_mv_317.v_daily_paid_sales
WITH NO DATA;
```

What happens if you `SELECT` from `mv_empty_start` right away?

**Answer:** PostgreSQL reports that the materialized view **has not been populated**, instead of returning 0 rows normally. Run `REFRESH MATERIALIZED VIEW demo_mv_317.mv_empty_start` before reading.

### Exercise 11 — Monthly totals from a daily MV

Compute `SUM(paid_revenue)` by `shop_id` on `mv_daily_paid_sales` after the final refresh. What are the two totals?

**Answer:** Shop 10 **295**, shop 20 **285**; total 580.

### Exercise 12 — Can you slice revenue by payment method?

The MV has only `(placed_on, shop_id, paid_orders, paid_revenue)`. A user wants to filter by `payment_method`, which is absent from the MV. Can this be computed accurately from the current MV?

**Answer:** No. Query the base table or design an MV including `payment_method` in its grain.

### Exercise 13 — Why is AVG(AVG(...)) usually wrong?

Two days have 2 orders totaling 150 and 1 order totaling 90, respectively. Daily averages are 75 and 90. Does `(75 + 90) / 2 = 82.5` equal the true average across all three orders?

**Answer:** No. True overall average = `(150 + 90) / (2 + 1) = 80`. Divide total sum by total non-null count rather than taking an unweighted average of daily averages.

### Exercise 14 — Filling days with no transactions

If on August 3 shop 10 had only a `cancelled` order, why does the daily–shop MV have no row? How do you make a chart display 0?

**Answer:** The defining query has `WHERE status = 'paid'`, producing no group for that shop. Cross-join a date spine with `shops`, `LEFT JOIN` the MV, and `COALESCE` to 0 when policy states no paid orders means 0 revenue.

### Exercise 15 — Does renaming a shop require refreshing the MV?

The MV stores `shop_id`, while the name comes from joining `shops` at `SELECT` time. Does renaming a shop require refreshing the MV to see the new name?

**Answer:** No, because the name is not materialized in this MV. If `shop_name` had been stored inside the MV, a refresh would be required to see the new name.

### Exercise 16 — New source data vs. old reader snapshot

A `REPEATABLE READ` transaction read data before a writer committed. Will a subsequent query on an ordinary view inside that same transaction definitely see the new data?

**Answer:** No. That transaction's snapshot is pinned to its earlier start time. "Ordinary views read live data" means **per the query's snapshot and isolation level**, not bypassing MVCC rules.

### Exercise 17 — Does a materialized view automatically replace base-table queries?

An application keeps running `SELECT SUM(amount) FROM demo_mv_317.orders WHERE status = 'paid'`. Does core PostgreSQL automatically rewrite this query to use the MV?

**Answer:** No. Applications must query the MV directly or use an explicit routing/rewrite layer.

### Exercise 18 — Is a materialized view a permanent month-end archive?

**Answer:** No. `REFRESH` can overwrite prior-month figures if source transactions are adjusted. Immutable period-end numbers require versioned snapshots or a formal period-close table.

### Exercise 19 — Source READ privileges differ from MV privileges

A user lacks read privilege on `orders` yet has `SELECT` on an MV containing order revenue. Can the user read the MV?

**Answer:** Yes, depending on MV grants and related permissions. Never assume base-table grants/RLS are re-evaluated row-by-row on materialized reads. Protect the MV as its own dataset.

### Exercise 20 — When to choose an ordinary view

An API must return inventory immediately after every commit, and the base-table query is already fast. Is a materialized view refreshed every 15 minutes suitable?

**Answer:** Usually no if post-commit freshness is truly required. An ordinary view or direct base query is better, since an MV lags by 15 minutes or more if a refresh fails.

### Exercise 21 — What if a refresh job takes longer than its schedule?

A job triggers every 1 minute, yet refreshing takes 4 minutes. What is the risk?

**Answer:** Refresh runs contend/queue up, adding load and backlog. Use non-overlapping orchestration, track runtime, and choose an appropriate cadence.

### Exercise 22 — Indexing an ordinary view

Is `CREATE INDEX ... ON demo_mv_317.v_daily_paid_sales (...)` valid in PostgreSQL?

**Answer:** No. Standard indexes require a physical relation storing rows; index `orders` or use a materialized view.

### Exercise 23 — Does CTE MATERIALIZED equal a materialized view?

```sql
WITH s AS MATERIALIZED (
    SELECT * FROM demo_mv_317.orders WHERE status = 'paid'
)
SELECT COUNT(*) FROM s;
```

After this statement ends, can you run `REFRESH MATERIALIZED VIEW s`?

**Answer:** No. `MATERIALIZED` on a CTE is an execution hint within one statement; it does not create a persistent materialized view named `s`.

### Exercise 24 — Choosing a solution for end-of-day reports

A report runs frequently throughout the day, base tables hold millions of orders, and business rules allow updates once after the end-of-day pipeline finishes. What should you consider?

**Suggested answer:** A daily/regional materialized view with suitable indexes, refreshed after pipeline completion and watermark checks. If near-real-time incremental updates are ever required, consider a controlled summary table.

## 26. Checklist for Choosing a Materialized View

1. **What is the business question?** Post-commit freshness or an accepted periodic cutoff?
2. **Is the base query genuinely expensive?** Measure on representative data, never guess.
3. **Is an ordinary view sufficient?** Views encapsulate logic without materialization overhead.
4. **What is the materialized grain?** Date–shop, month–shop, or additional dimensions?
5. **Are joins and aggregations protected against row multiplication?**
6. **Can required user filters be satisfied from MV columns?**
7. **Do downstream `SUM`/`COUNT`/`AVG` rollups stay mathematically valid?** Watch `NULL`s and weighted averages.
8. **Is the materialized view populated?** `WITH NO DATA` cannot be queried yet.
9. **Must reads stay unblocked during refresh?** If so, consider `CONCURRENTLY` and its unique-index rules.
10. **Do MV indexes support common read patterns?**
11. **How frequently do sources change?** Refresh after batch loads or on a schedule?
12. **What is the max acceptable lag?** Are as-of/watermark timestamps surfaced?
13. **How are refresh failures handled?** Alerting, retries, stale fallback, or live fallback?
14. **Could multiple refresh jobs overlap?** Use locking/coordination and monitoring.
15. **Are read and refresh privileges separated?** MVs store data copies that must be secured.
16. **Are deleted/redacted records reflected in materialized copies?**
17. **Is there a schema-change and rebuild plan?** Indexes, grants, and dependencies may need recreation.
18. **Do you reconcile source vs. MV against a consistent watermark/snapshot?**
19. **Are storage footprint and refresh compute cost justified?**
20. **Does your DBMS share these exact materialized-view semantics?** Always verify per engine/version.

## 27. Cleaning Up Test Data

When you no longer need the examples, inside the **same sandbox database** where you created the schema:

```sql
DROP SCHEMA demo_mv_317 CASCADE;
```

**Warning:** `CASCADE` drops all dependent objects inside the test schema, including tables, ordinary views, materialized views, and indexes. Run this only when certain `demo_mv_317` was created solely for this lesson and holds no other users' data or objects.

If you plan to keep the data to re-run exercises later, leave it intact. When restarting from scratch, use a clean sandbox database/schema or drop specific sample objects rather than running `DROP ... CASCADE` on shared schemas.

## 28. Summary

**Ordinary views store query logic; materialized views store the precomputed result set from that logic.** This leads to two distinct usage models:

- With an ordinary view, each query evaluates live source data under the current snapshot—ideal for fresh data and reusable logic.
- With a materialized view, queries read stored results—reducing repeated read cost at the expense of managing freshness, refresh schedules, indexes, permissions, storage, and source-change drift.

In PostgreSQL, `REFRESH MATERIALIZED VIEW` updates stored results; `REFRESH MATERIALIZED VIEW CONCURRENTLY` keeps reads unblocked during refreshes provided the MV is populated and has a valid unique index over output columns.

Choose a materialized view when **precomputation savings are proven, the grain fits reporting needs, and staleness is explicitly managed**. When data must always be fresh or metrics require complex event-by-event updates, an ordinary view or a pipeline-maintained summary table is often a better fit.
