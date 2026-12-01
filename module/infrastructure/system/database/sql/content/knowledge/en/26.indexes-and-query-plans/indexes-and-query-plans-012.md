# The Boundary Between Effective SQL Authoring and Deep Performance Administration

When a SQL query runs slowly, the knee-jerk reaction is often "add an index," "rewrite the `JOIN`," or "bump database settings." Yet those three actions belong to **three distinct problem layers**:

- **Effective SQL authoring**: express the business logic accurately, fetch the right amount of data, avoid duplicating rows, write index-friendly predicates and sort orders, and choose the right result shape.
- **Understanding indexes and execution plans**: know what access paths the database offers, read key signals from `EXPLAIN`, and explain why a query reads too many rows or performs an expensive sort.
- **Deep performance administration**: investigate global workload, statistics skew, lock contention, I/O, memory, WAL, vacuum/bloat, replication, server tuning, partitioning, resource contention, plan stability, and operational strategy.

This lesson belongs to **Database SQL → Indexes and Query Plans → The Boundary Between Effective SQL Authoring and Deep Performance Administration**. Its goal is to help SQL authors know **what to tackle first**, read signals to decide the right direction, recognize **when to partner with DBAs/SREs**, and know **when not to touch a live multi-tenant database unilaterally**.

Primary examples use **PostgreSQL**. Engines such as MySQL, SQL Server, Oracle, and SQLite have different tools, index types, and optimizer mechanics; diagnostic principles apply broadly, but **never copy raw syntax or performance thresholds blindly across products**.

> A fast SQL query that returns wrong answers **is not a successful optimization**. Every performance change must preserve semantics, access controls, consistency, and the application's data contract first.

---

## 1. SQL Performance Is More Than a Single SELECT Duration

An application request typically traverses multiple stages:

```text
User
   │
   ▼
API / ORM / business logic
   │  time building parameters, waiting for connection
   ▼
Connection pool
   │  time waiting for connection, open transactions
   ▼
Database
   ├─ parse / plan
   ├─ lock wait / I/O wait / resource wait
   ├─ table or index read
   ├─ JOIN / FILTER / SORT / AGGREGATE
   └─ send rows
   │
   ▼
Application reads rows, maps objects, processes result
   │
   ▼
Serialize JSON / network transfer / render
```

If an API call takes 1,500 ms while `EXPLAIN ANALYZE` shows the database executing the query in roughly 30 ms in a test environment, you cannot conclude that adding an index alone will fix all 1,500 ms.

Conversely, a query running in 5 ms on a laptop with 100 records may take many seconds against real datasets of millions of rows under concurrent load.

### Three Meanings of "Slow"

| Issue | Example | Usually Appropriate Layer |
| --- | --- | --- |
| **Query doing redundant work** | Fetching entire order history and filtering to 10 orders in Java | Fix SQL / application code |
| **Unsuitable access path** | Filtering customers by a frequent key without a matching index | Plan analysis + index design, DDL review |
| **System-level bottleneck** | Many normal queries stuck waiting on I/O or locks together | Workload/config/transaction investigation, DBA/SRE |

Never guess the root cause solely from the symptom "the API is slow."

## 2. Mental Model: correctness → workload → plan → system

A practical diagnostic sequence:

```text
1. SEMANTICS
   Does the query return the right rows, columns, and unit of data?
                     │
                     ▼
2. WORKLOAD
   Where is it slow, for how long, on which parameters, how often per second?
                     │
                     ▼
3. PLAN
   How does the optimizer estimate rows and choose scans/joins/sorts?
                     │
                     ▼
4. SYSTEM
   Lock waits, I/O, CPU, memory, statistics, bloat, replication?
                     │
                     ▼
5. TEST AND ROLL OUT
   Is the improvement reproducible and safe for all other queries?
```

**Principle:** start with what you can specify and measure yourself; escalate to system administration only when evidence points beyond the shape or scope of an individual SQL statement.

### You Don't Always Need All Five Steps

If a query runs `SELECT *` and returns 500,000 rows when the UI only renders 20, fix it immediately once the API contract is confirmed. No `shared_buffers` tuning is needed.

If every query suddenly slows down at the exact same moment, dissecting a single `SELECT` before checking a system-wide I/O or lock incident wastes valuable time.

---

## 3. Two Scopes of Responsibility: the SQL Query vs. the Database Service

| Scope | SQL Author Typically Owns Directly | Collaborate with DBA / SRE / System Owner |
| --- | --- | --- |
| Correct JOIN keys, filters, `GROUP BY` | Yes | When tied to schema design or permissions |
| Exact columns, row counts, sort order | Yes | Usually not needed |
| Eliminating ORM N+1 queries | Yes | May need help measuring workload impact |
| Reading basic `EXPLAIN`, checking estimates | Can run in safe environments | Needs help if system stats or privileges are restricted |
| Proposing workload-driven indexes | Yes | **Review before running DDL on production** |
| Running `CREATE INDEX CONCURRENTLY` on huge tables | Never run ad hoc | Requires rollout, monitoring, and rollback plan |
| Tuning autovacuum, checkpoints, WAL, memory | Not a default SQL-level fix | Primarily DBA / SRE / Platform |
| Analyzing bloat, I/O saturation, lock chains | Can supply query evidence | Specialized, affects multiple workloads |
| Table partitioning or major schema migrations | Supplies query requirements | Joint design and coordinated rollout |
| Defining SLOs and measuring p95/p99 | Together with product/API owner | Requires system-wide observability |
| Changing isolation / transaction policies | Must understand business semantics | Requires concurrency and constraint review |

This boundary is **not a rigid job-title wall**. Developers can be strong at databases, and DBAs rewrite SQL too. What separates the layers is **blast radius**: does a change affect only your query, or can it reshape behavior across a shared system?

---

## 4. Correct Semantics Come Before Optimization

Suppose an API needs total paid revenue per customer. A JOIN can multiply rows if joined at the wrong level:

```sql
-- LIKELY WRONG: if an order has multiple line items,
-- the order total is repeated for each item row.
SELECT
    o.customer_id,
    SUM(o.total_amount) AS revenue
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY o.customer_id;
```

If order 101 has three items, `o.total_amount` gets summed three times.

Someone noticing inflated numbers might try:

```sql
SUM(DISTINCT o.total_amount)
```

yet that can also be wrong: two legitimate orders both totaling 100 get counted only once.

### The Right Approach

1. Define the **grain**: one row in `orders` represents **one order**; one row in `order_items` represents **one line item**.
2. If `orders.total_amount` already exists and you want totals per customer, query `orders` directly without joining `order_items`.
3. If recalculating from line items, aggregate to `order_id` first before summing per customer.
4. Check rules for orders without items, refunds, taxes/VAT, and discounts.

Only after verifying those steps should you measure performance. **A wrong query can easily run faster simply because it skips or mangles the intended data.**

## 5. PostgreSQL Practice Dataset

The examples below use small tables so you can **understand semantics and query plans clearly**. On tiny tables, PostgreSQL may legitimately pick a `Seq Scan` even when indexes exist; that is **not a bug**.

Use a dedicated test database/schema. The following DDL and DML are **not for production**.

### 5.1. Customers Table

```sql
CREATE TABLE lab_customers_333 (
    customer_id INTEGER PRIMARY KEY,
    email       TEXT NOT NULL UNIQUE,
    customer_name TEXT NOT NULL,
    active      BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO lab_customers_333 (
    customer_id, email, customer_name, active
)
VALUES
    (1, 'an@example.test',   'An',   TRUE),
    (2, 'binh@example.test', 'Bình', TRUE),
    (3, 'chi@example.test',  'Chi',  FALSE),
    (4, 'dung@example.test', 'Dũng', TRUE);
```

### 5.2. Orders Table

```sql
CREATE TABLE lab_orders_333 (
    order_id     INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL
                 REFERENCES lab_customers_333(customer_id),
    placed_at    TIMESTAMPTZ NOT NULL,
    status       TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO lab_orders_333 (
    order_id, customer_id, placed_at, status, total_amount
)
VALUES
    (101, 1, TIMESTAMPTZ '2026-07-01 09:00:00+00', 'PAID',      100.00),
    (102, 1, TIMESTAMPTZ '2026-07-02 10:00:00+00', 'PAID',      180.00),
    (103, 1, TIMESTAMPTZ '2026-07-02 10:00:00+00', 'DRAFT',      50.00),
    (104, 2, TIMESTAMPTZ '2026-07-02 11:00:00+00', 'PAID',       80.00),
    (105, 2, TIMESTAMPTZ '2026-07-03 08:00:00+00', 'REFUNDED',   90.00),
    (106, 2, TIMESTAMPTZ '2026-07-03 09:00:00+00', 'PAID',       40.00),
    (107, 3, TIMESTAMPTZ '2026-07-03 10:00:00+00', 'PAID',      120.00),
    (108, 3, TIMESTAMPTZ '2026-07-04 10:00:00+00', 'DRAFT',      75.00),
    (109, 1, TIMESTAMPTZ '2026-07-04 11:00:00+00', 'PAID',       60.00),
    (110, 4, TIMESTAMPTZ '2026-07-04 12:00:00+00', 'PAID',       30.00),
    (111, 1, TIMESTAMPTZ '2026-07-04 12:00:00+00', 'PAID',       25.00),
    (112, 4, TIMESTAMPTZ '2026-07-05 13:00:00+00', 'CANCELLED',  20.00);

SELECT order_id, customer_id, placed_at, status, total_amount
FROM lab_orders_333
ORDER BY order_id;
```

There are **12 orders** across various statuses. Customer 1 has orders 101, 102, 103, 109, and 111; order **103** is `DRAFT` and does not count toward paid revenue.

### 5.3. Order Items Table

```sql
CREATE TABLE lab_order_items_333 (
    order_id   INTEGER NOT NULL
               REFERENCES lab_orders_333(order_id),
    line_no    INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    quantity   INTEGER NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    PRIMARY KEY (order_id, line_no)
);

INSERT INTO lab_order_items_333 (
    order_id, line_no, product_id, quantity, unit_price
)
VALUES
    (101, 1, 501, 1,  60.00),
    (101, 2, 502, 2,  20.00),
    (102, 1, 503, 1, 180.00),
    (103, 1, 501, 1,  50.00),
    (104, 1, 504, 1,  80.00),
    (105, 1, 505, 1,  90.00),
    (106, 1, 502, 2,  20.00),
    (107, 1, 506, 1, 120.00),
    (108, 1, 507, 1,  75.00),
    (109, 1, 501, 1,  60.00),
    (110, 1, 502, 1,  30.00),
    (111, 1, 504, 1,  25.00),
    (112, 1, 502, 1,  20.00);
```

Order 101 has two line items; every other order in the sample has one. We deliberately keep `orders.total_amount` as the authoritative order figure while using `items` to demonstrate **row duplication** risk.

### 5.4. Existing Indexes

When you declare `PRIMARY KEY` or `UNIQUE`, PostgreSQL automatically creates backing indexes:

- `lab_customers_333(customer_id)`: primary key.
- `lab_customers_333(email)`: unique index.
- `lab_orders_333(order_id)`: primary key.
- `lab_order_items_333(order_id, line_no)`: composite primary key.

**Do not recreate an identical index simply because you forgot one already exists.** Even when an index exists, it is not automatically suited to the filter or sort order of your specific query.

---

## 6. First SQL-Level Optimization: Fetch Only What You Truly Need

Suppose the UI needs order ID, timestamp, and total amount, yet the query reads:

```sql
SELECT *
FROM lab_orders_333
WHERE customer_id = 1;
```

When real tables hold large JSON blobs, shipping addresses, notes, and dozens of extra columns, `SELECT *` can:

- Transfer more bytes from database to application.
- Waste CPU on unnecessary serialization/deserialization.
- Inflate ORM memory and network usage.
- Prevent index-only plans because extra non-indexed columns must be fetched from the heap.
- Make the API contract fragile whenever schema columns are added.

A cleaner query:

```sql
SELECT order_id, placed_at, total_amount
FROM lab_orders_333
WHERE customer_id = 1
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

Only the needed columns and at most 20 orders are returned.

### Yet SELECT * Is Not Always Wrong

For quick ad-hoc data inspection, or when an API genuinely requires every column, `SELECT *` can be reasonable. The real issue is **mismatch between what is needed and what is fetched**, not the asterisk itself making queries slow.

### LIMIT Does Not Replace ORDER BY

```sql
SELECT order_id FROM lab_orders_333 LIMIT 5;
```

does not define **which five orders** to return. The database can return different rows whenever access plans shift.

To request "the 5 latest orders," specify explicitly:

```sql
SELECT order_id, placed_at
FROM lab_orders_333
ORDER BY placed_at DESC, order_id DESC
LIMIT 5;
```

`order_id` breaks ties when orders share the same `placed_at`, making the order deterministic.

---

## 7. Index-Friendly Predicates: Avoid Accidentally Wrapping Columns

A common mistake is transforming a timestamp column into text or a standalone date before comparing:

```sql
-- PostgreSQL: intuitive, yet may fail to leverage
-- a B-tree index on placed_at for range searches.
SELECT order_id
FROM lab_orders_333
WHERE (placed_at AT TIME ZONE 'UTC')::DATE
      = DATE '2026-07-02';
```

That expression transforms **each row's column value**. A standard B-tree index on `placed_at` generally cannot serve a range lookup on the transformed expression directly unless the planner can rewrite it or an expression index matches it.

Writing a **half-open range** is usually clearer and cleaner:

```sql
SELECT order_id
FROM lab_orders_333
WHERE placed_at >= TIMESTAMPTZ '2026-07-02 00:00:00+00'
  AND placed_at <  TIMESTAMPTZ '2026-07-03 00:00:00+00';
```

Advantages:

- Compatible with B-tree range scans on `placed_at`.
- Independent of millisecond/microsecond precision at end-of-day.
- Avoids brittle `23:59:59.999...` bounds that drop fractional seconds.
- Clearly expresses "from the start of the day up to before the start of the next day."

### What Is SARGability?

In SQL practice, a predicate is called **sargable** (*Search ARGument-able*) when its form lets the optimizer leverage an index/search structure directly instead of evaluating an expression over huge numbers of rows.

Keep in mind:

- Being sargable **does not guarantee** the optimizer picks an index; it also weighs table size, selectivity, I/O cost, and statistics confidence.
- Not being sargable for index A **does not mean** no index can help—an **expression index** or specialized index might fit.
- Rewriting for sargability must preserve **time bounds and `NULL` semantics**, not just syntax.

### Timezone Is Part of Semantics

If a report defines a day in **Vietnam time** rather than UTC, construct the bounds in Vietnam time and convert to exact instants. Never copy `'2026-07-02 00:00:00+00'` as local midnight while forgetting the offset.

For timezones observing daylight saving time (DST), a local calendar day may not equal 24 hours. The safe approach is computing **two consecutive local midnights in the business timezone**, rather than blindly adding 86,400 seconds everywhere.

## 8. Type Conversions and Functions on Filter Columns

Certain predicates prevent ordinary indexes from helping effectively.

### 8.1. Casting a Numeric Column to Text

```sql
-- Suboptimal example when customer_id is INTEGER:
WHERE customer_id::TEXT = '101'
```

Compare in the **native type** instead:

```sql
WHERE customer_id = 101
```

If application code passes `customer_id` via JDBC, bind the parameter as **the matching numeric type** rather than converting the table column to text to match a string input.

### 8.2. Case-Insensitive Email Matching

```sql
SELECT customer_id
FROM lab_customers_333
WHERE LOWER(email) = LOWER('An@Example.Test');
```

This carries different semantics from `email = 'An@Example.Test'` when case-insensitive matching is required. To optimize in PostgreSQL, you can consider an **expression index**:

```sql
-- Run in a sandbox database only.
CREATE INDEX lab_customers_333_email_lower_idx
ON lab_customers_333 (LOWER(email));
```

Note carefully:

- This index only serves **that specific expression**, not arbitrary functions over `email`.
- Even with the index created, the planner may pick `Seq Scan` on a tiny table.
- Extra indexes add write overhead and storage footprint.
- If business rules require case-insensitive email uniqueness, design proper **unique constraints, canonicalization, or collations**—not just a non-unique query index.

### 8.3. Searching for Arbitrary Substrings

```sql
WHERE customer_name ILIKE '%an%'
```

A standard B-tree index is poorly suited for substring matching with a leading `%`. PostgreSQL offers options like `pg_trgm` with GIN/GiST indexes for certain text-search patterns, when extensions and system requirements allow.

At that point it becomes a **physical schema design proposal**, requiring evaluation of selectivity, write cost, search language rules, and deployment privileges. Never install extensions or create production indexes unilaterally just because one `ILIKE` query is slow.

---

## 9. Join on True Relationships and Avoid Row Duplication

One major cause of slow queries is JOINs producing far more intermediate rows than needed.

### A JOIN That Corrupts Revenue Totals

```sql
SELECT c.customer_id,
       SUM(o.total_amount) AS paid_revenue
FROM lab_customers_333 AS c
JOIN lab_orders_333 AS o
  ON o.customer_id = c.customer_id
JOIN lab_order_items_333 AS i
  ON i.order_id = o.order_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Customer 1's order 101 has two items, so `o.total_amount = 100` gets doubled. Customer 1's reported revenue is **wrong**.

### Rewriting at the Proper Grain

If revenue is the sum of `orders.total_amount`:

```sql
SELECT
    o.customer_id,
    SUM(o.total_amount) AS paid_revenue
FROM lab_orders_333 AS o
WHERE o.status = 'PAID'
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

Result:

| customer_id | paid_revenue |
| ---: | ---: |
| 1 | 365.00 |
| 2 | 120.00 |
| 3 | 120.00 |
| 4 | 30.00 |

Customer 1: `100 + 180 + 60 + 25 = 365`. Customer 2: `80 + 40 = 120`. Only `PAID` orders are included.

### If Customer Name Is Needed Too

```sql
SELECT c.customer_id,
       c.customer_name,
       x.paid_revenue
FROM (
    SELECT customer_id,
           SUM(total_amount) AS paid_revenue
    FROM lab_orders_333
    WHERE status = 'PAID'
    GROUP BY customer_id
) AS x
JOIN lab_customers_333 AS c
  ON c.customer_id = x.customer_id
ORDER BY c.customer_id;
```

Aggregating by customer first yields at most one row per `customer_id` before joining `customers`. In this case, it keeps the grain clear and avoids multiplying rows.

**Never assume "JOIN is always slower than a subquery" or vice versa.** Optimizers transform equivalent expressions freely. The primary win here is **correct semantics and purposeful intermediate row sets**.

## 10. Use EXISTS When Only Related Row Existence Matters

Suppose you want customers who have **at least one `PAID` order**.

A suboptimal form:

```sql
SELECT DISTINCT c.customer_id, c.customer_name
FROM lab_customers_333 AS c
JOIN lab_orders_333 AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

It generates joined rows for every matching order and then has to deduplicate customers.

Expressing "at least one exists" directly:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM lab_customers_333 AS c
WHERE EXISTS (
    SELECT 1
    FROM lab_orders_333 AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Semantically this is a **semi-join**: we only care whether a match exists, without generating a row for every order.

### EXISTS vs. COUNT(*) > 0

```sql
WHERE (
    SELECT COUNT(*)
    FROM lab_orders_333 AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
) > 0
```

expresses the same existence condition logically, though it reads as counting rather than existence checking. Many execution plans for `EXISTS` can short-circuit as soon as one matching row is found.

Even so, do not claim `EXISTS` is **always** faster than `COUNT(*)`: inspect the optimizer, indexes, statistics, and actual plan.

### Do Not Use DISTINCT to Paper Over a Wrong JOIN

Using `DISTINCT` to erase duplicates from a wrong relationship join can:

- Mask missing key predicates.
- Add sort/hash overhead just to deduplicate.
- Still leave `SUM` totals inflated before `DISTINCT` runs.

Always determine **why each row exists** before reaching for `DISTINCT`.

---

## 11. Filter Early Without Breaking OUTER JOIN Semantics

Moving filters as close to source scans as possible is good practice. Optimizers handle much of this automatically (*predicate pushdown*), yet **not all `WHERE` placements preserve equivalence** alongside a `LEFT JOIN`.

### Keeping All Customers, Even Without PAID Orders

```sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS paid_orders
FROM lab_customers_333 AS c
LEFT JOIN lab_orders_333 AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Putting `o.status = 'PAID'` inside `ON` keeps customers **with zero `PAID` orders**, showing `COUNT(o.order_id) = 0`.

### Moving the Filter to WHERE Changes Results

```sql
SELECT c.customer_id, COUNT(o.order_id)
FROM lab_customers_333 AS c
LEFT JOIN lab_orders_333 AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id;
```

Customers with no orders get `o.status = NULL` after the `LEFT JOIN` and are removed by `WHERE`. The query behaves like an `INNER JOIN` on customers, violating "keep all customers."

**Never "optimize" by pushing predicates down in a way that alters the left/right preservation of an OUTER JOIN.**

## 12. GROUP BY, Pre-Aggregation, and Intermediate Data Costs

An analytics query computes monthly paid revenue per customer:

```sql
SELECT
    customer_id,
    DATE_TRUNC('month', placed_at AT TIME ZONE 'UTC')::DATE
        AS month_start,
    SUM(total_amount) AS total_paid
FROM lab_orders_333
WHERE status = 'PAID'
GROUP BY
    customer_id,
    DATE_TRUNC('month', placed_at AT TIME ZONE 'UTC')::DATE
ORDER BY customer_id, month_start;
```

At scale, `GROUP BY` hashes or sorts can consume significant memory or spill to disk. Yet that alone does not prove you should jump straight to a materialized view.

Ask first:

1. Does the dashboard need **individual transactions** or only **aggregated totals**?
2. Is SQL grouping too fine-grained (e.g., grouping by `order_id` only to sum again in Java)?
3. Is a 1:N join happening before aggregation and bloating intermediate rows?
4. Are status and time filters applied properly before aggregating?
5. Is the same massive source table scanned repeatedly for identical reports?
6. Is some data staleness acceptable to justify caching or summary tables?

### Do Not Assume CTEs Automatically Optimize Execution

`WITH ...` organizes SQL cleanly, yet putting a subquery into a CTE does not guarantee it runs faster. Modern PostgreSQL applies inlining or materialization rules depending on version and how the CTE is referenced.

A materialized CTE can avoid recomputing an expensive subquery in some cases, or block predicate pushdown in others. When performance matters, inspect `EXPLAIN` rather than treating CTEs as an optimization directive.

---

## 13. Pagination: OFFSET vs. Keyset

Suppose a screen shows the 20 latest orders for customer 1.

### Simple OFFSET

```sql
SELECT order_id, placed_at, total_amount
FROM lab_orders_333
WHERE customer_id = 1
ORDER BY placed_at DESC, order_id DESC
LIMIT 20 OFFSET 0;
```

For deep pages such as `OFFSET 100000`, the database may still scan and discard huge numbers of rows before returning 20.

### Keyset Pagination

If the previous page ended at:

```text
placed_at = 2026-07-02 10:00:00+00
order_id  = 102
```

the next page filters against the cursor tuple:

```sql
SELECT order_id, placed_at, total_amount
FROM lab_orders_333
WHERE customer_id = 1
  AND (placed_at, order_id) <
      (
        TIMESTAMPTZ '2026-07-02 10:00:00+00',
        102
      )
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

Under `placed_at DESC, order_id DESC`, "tuple less than cursor" fetches rows **coming next** in sort order, assuming both cursor columns are non-`NULL`.

### Matching Index Shape

```sql
CREATE INDEX lab_orders_333_customer_time_id_idx
ON lab_orders_333 (
    customer_id,
    placed_at DESC,
    order_id DESC
);
```

This index mirrors the query shape: seek by `customer_id`, then walk rows in descending timestamp and ID order.

### Caveats

- Keyset pagination requires **`ORDER BY` with a unique tie-breaker** so cursor order is stable.
- Mixed sort directions or multi-column filters require aligning the cursor expression and index definition carefully.
- If `INSERT`/`UPDATE`/`DELETE` occur between page requests, pages can still shift; keyset avoids skipping overhead and reduces drift, though it does not create a cross-request snapshot.
- Never secretly swap in keyset pagination to drop a "jump to page 500" feature if the UI explicitly requires random page access.

---

## 14. B-Tree Indexes: Know Enough to Propose Smartly Without Indexing Everything

In PostgreSQL, B-trees are the workhorse index for equality checks, ranges, and many `ORDER BY` clauses. Still, index type, column order, and selectivity must fit **concrete workloads**.

### Single-Column Index

```sql
CREATE INDEX lab_orders_333_status_idx
ON lab_orders_333 (status);
```

This can help selective status values, yet if 95% of the table has `status='PAID'`, querying `'PAID'` reads most of the table anyway, so the optimizer often prefers a `Seq Scan`.

### Composite Index

```sql
CREATE INDEX lab_orders_333_customer_status_time_idx
ON lab_orders_333 (
    customer_id,
    status,
    placed_at DESC
);
```

Useful for queries filtering on `customer_id` and `status` and sorting by `placed_at DESC`, depending on projected columns, `ORDER BY`, and statistics.

To preserve deterministic tie-breaking with `order_id DESC`, consider including `order_id DESC` as needed by the workload.

### Column Order Matters

Given `(customer_id, status, placed_at)`:

- Filtering `customer_id = ?` leverages the leading edge of the B-tree.
- Filtering `customer_id = ? AND status = ?` narrows the range further.
- Filtering only `status = ?` often cannot use this index effectively, depending on optimizer capabilities, version, and data distribution.

Never assume a composite index optimizes every column permutation equally.

### Indexes Serving ORDER BY

A B-tree stores keys in sorted order. When filter predicates and sort direction align, the optimizer can avoid or shrink an explicit `Sort`.

Still, if a query selects many non-indexed columns, heap lookups can remain costly. Index design balances **filtering, sorting, returned columns, and matched row count**.

---

## 15. INCLUDE, Partial Indexes, and Expression Indexes: Conditional Tools

### 15.1. Indexes with INCLUDE Columns

PostgreSQL allows appending non-key payload columns:

```sql
CREATE INDEX lab_orders_333_customer_paging_cover_idx
ON lab_orders_333 (
    customer_id,
    placed_at DESC,
    order_id DESC
)
INCLUDE (total_amount);
```

This is an **illustrative alternative**—do not create multiple near-duplicate indexes simultaneously on real tables.

`INCLUDE` lets queries fetch required columns from the index, enabling `Index Only Scan` when the visibility map and plan allow.

**Having all columns in the index does not guarantee an Index Only Scan completely skips the heap**, because PostgreSQL must still verify MVCC tuple visibility via the visibility map.

### 15.2. Partial Indexes

If nearly all critical queries read `PAID` orders sorted by time:

```sql
CREATE INDEX lab_orders_333_paid_time_idx
ON lab_orders_333 (placed_at DESC, order_id DESC)
WHERE status = 'PAID';
```

The index stores only rows matching the predicate, keeping it smaller and helpful whenever the optimizer can prove the query implies `status='PAID'`.

Limitations:

- The query must include a matching predicate so the planner can prove eligibility.
- Parameterization and generic plans can prevent the planner from proving `status = $1` implies `status='PAID'`.
- Queries searching `DRAFT` or `REFUNDED` orders cannot use this index.
- It does not help customer-by-ID lookups designed around different keys.

### 15.3. Expression Indexes

```sql
CREATE INDEX lab_customers_333_lower_email_idx
ON lab_customers_333 (LOWER(email));
```

This supports the `LOWER(email)` predicate discussed in Section 8.

**These three index forms are physical design tools**, not something every SQL author should deploy unilaterally.

### 15.4. Be Careful Creating Overlapping Indexes

In a small sandbox you can create multiple indexes to practice syntax, yet in production avoid stacking overlapping indexes serving nearly identical workloads just to "speed things up." Extra indexes cost:

- Storage and shared buffer cache space.
- Overhead on every `INSERT`, `UPDATE`, and `DELETE`.
- Longer `VACUUM` and maintenance cycles.
- Longer backups, restores, and operational work.
- Migration complexity and harder performance attribution.

When proposing a new index, document **existing indexes**, target workload, old/new plans, and expected write overhead.

---

## 16. Reading EXPLAIN for the Right Purpose

In PostgreSQL:

```sql
EXPLAIN
SELECT order_id, placed_at
FROM lab_orders_333
WHERE customer_id = 1
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

Plain `EXPLAIN` prints the optimizer's **estimated plan**. It does not run the `SELECT` query to compute actual results.

By contrast:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, placed_at
FROM lab_orders_333
WHERE customer_id = 1
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

**actually executes the `SELECT`** and records measured timings, actual row counts, node execution loops, and buffer usage.

### Comparison Table

| Command | Executes Query? | Purpose |
| --- | --- | --- |
| `EXPLAIN SELECT ...` | Does not run `SELECT` to return rows | Inspect estimated plan |
| `EXPLAIN (ANALYZE) SELECT ...` | **Yes** | Measure real execution and compare estimates |
| `EXPLAIN (ANALYZE, BUFFERS) ...` | **Yes** | Add buffer counters for I/O and cache clues |
| `EXPLAIN (FORMAT JSON) ...` | With plain `EXPLAIN`, does not run `SELECT` | Machine-readable plan output |
| `EXPLAIN (ANALYZE, FORMAT JSON) ...` | **Yes** | Measure real execution in structured JSON |

### Special Warning for DML

`EXPLAIN (ANALYZE) UPDATE ...`, `INSERT ...`, or `DELETE ...` **actually executes the write**. Never run it on production just to "peek at the plan" without strict safety controls.

In a practice environment, you can wrap it:

```sql
BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
UPDATE lab_orders_333
SET total_amount = total_amount + 1
WHERE order_id = 101;

ROLLBACK;
```

This rolls back **in-transaction table changes**, yet `ROLLBACK` does not undo **external or non-transactional side effects** such as sequence increments or triggers calling outside services. Use this pattern only in safe test environments when you fully understand the schema and triggers.

**`EXPLAIN ANALYZE` carries measurement overhead**, adding execution time; avoid running it repeatedly on heavy queries during peak production traffic.

---

## 17. Reading Plans Bottom-Up

An **illustrative conceptual plan**, not literal output measured from our tiny table:

```text
Limit                          rows: 20
  └─ Index Scan using idx_customer_recent_orders
       Index Cond: customer_id = 1
       Output: order_id, placed_at, total_amount
```

Read from the access node upward:

1. `Index Scan`: the engine uses the index to locate and traverse matching entries.
2. `Index Cond`: predicate applied directly within the index traversal.
3. `Limit`: stops once enough rows are emitted, when plan and conditions permit early termination.
4. Notice no separate `Sort` node appears—meaning the index already supplies the order matching the full `ORDER BY`.

An alternative plan might be:

```text
Limit
  └─ Sort
       Sort Key: placed_at DESC, order_id DESC
       └─ Seq Scan on lab_orders_333
            Filter: customer_id = 1
```

This is **not inherently bad**. On a 12-row table, scanning sequentially and sorting in memory is cheaper than hopping through an index.

### Common Plan Nodes

| Node | Basic Meaning | Questions to Ask |
| --- | --- | --- |
| `Seq Scan` | Sequential table scan | Is scanning most of the table reasonable here? |
| `Index Scan` | Traverse index then fetch heap tuples | Is the index selective? Are heap fetches excessive? |
| `Index Only Scan` | Read columns from index, check visibility as needed | Is `Heap Fetches` still high? |
| `Bitmap Index Scan` + `Bitmap Heap Scan` | Collect matching row locations, then read heap pages | Does batching pages reduce random I/O vs. plain Index Scan? |
| `Filter` | Discard rows after reading them | Is `Rows Removed by Filter` huge? |
| `Sort` | Sort rows | Is it sorting huge sets or spilling to disk? |
| `Hash` / `Hash Join` | Build hash table to join | Does hash memory overflow into disk batches? |
| `Nested Loop` | Probe inner input per outer row | Are `loops` and per-loop rows large? |
| `Merge Join` | Join two pre-sorted streams | Are sort/scan costs justified? |
| `Aggregate` / `HashAggregate` | Compute aggregates/groups | High group count, memory shortfall, or disk spill? |
| `Gather` / `Gather Merge` | Combine results from parallel workers | Does parallelism actually help this workload? |

Never label node types globally as "good" or "bad." `Hash Join` excels for large equi-joins, while `Nested Loop` can be blazingly fast when the outer input is tiny and the inner side has a sharp index.

---

## 18. Estimated Rows vs. Actual Rows Divergence

A major clue in `EXPLAIN (ANALYZE)` is comparing **estimated rows** against **actual rows**.

Illustrative snippet:

```text
Nested Loop  (estimated rows=10)
  actual rows=800000
  ...
```

If the optimizer expects 10 rows yet execution produces 800,000, it may choose a strategy optimized for 10 rows that collapses at large scale.

### Common Root Causes

- Outdated table/column statistics that no longer represent current data.
- Heavy data skew: one customer has millions of orders while most have a handful.
- Correlated columns treated as statistically independent by default.
- Functions/expressions obscuring selectivity estimation.
- Missing JOIN key components causing row multiplication.
- Generic prepared-statement plans mismatched with skewed parameter values.
- Complex predicates or distributions that default statistics fail to capture.

### Actual Rows and Loops

In PostgreSQL output, when a node executes with `loops > 1`, `actual rows` is reported as **the average per loop**. To approximate total rows emitted by the node, evaluate **both `actual rows` and `loops`**, never `actual rows` in isolation.

Illustrative snippet:

```text
Index Scan ... (actual rows=20 loops=1000)
```

That represents roughly **20,000 cumulative rows** returned by the node, even though each iteration averaged 20.

### Do Not Overreact to Tiny Discrepancies

An estimate of 100 vs. actual 120 rarely causes a bad plan. Look for divergences large enough to **flip join algorithms, join order, or sort/hash memory choices**.

---

## 19. COST, TIME, and BUFFERS: Read Units Accurately

A PostgreSQL `EXPLAIN` snippet may show:

```text
cost=0.00..123.45
rows=1000
width=64
actual time=0.100..5.200
actual rows=980
loops=1
Buffers: shared hit=100 read=10
```

This is a **field-format illustration**, not output from our lab table.

### COST Is Not Milliseconds

`cost=...` uses **the planner's internal relative cost units**, derived from its cost model. Never read `cost=123.45` as "123.45 ms."

### TIME from ANALYZE

`actual time` measures elapsed execution time inside that node; because child node times roll up into parent nodes and vary with `loops`, never sum all node `actual time` numbers blindly to compute wall-clock time.

### BUFFERS

- `shared hit`: blocks already present in PostgreSQL's shared buffer cache.
- `shared read`: blocks read into shared buffers from storage/OS; not every block necessarily equals a physical disk read, since the OS page cache sits underneath.
- `temp read/written`: temporary file I/O, pointing toward sort or hash spills—read in context of node and workload.
- Buffer counters offer **diagnostic clues**, not the complete storage latency breakdown.

### One Measurement Is Not Proof

The first run may be slow on a cold cache and fast on the second run with a warm cache. Results also shift with connection pooling, concurrent load, checkpoints, and background tasks.

Measure repeatedly under realistic conditions and collect **time-series metrics**, rather than declaring victory after one `EXPLAIN ANALYZE` on a laptop.

---

## 20. Seq Scan Is Not the Enemy

A query like:

```sql
SELECT *
FROM lab_orders_333
WHERE status = 'PAID';
```

on a 12-row table will pick `Seq Scan` even with `INDEX(status)` defined. For tiny tables, scanning the heap directly is cheaper than traversing an index and jumping back to the heap.

Even on massive tables, if `status='PAID'` matches 98% of rows and many columns are selected, `Seq Scan` or parallel sequential scanning can be the optimal choice.

### When Is Seq Scan Worth Investigating?

- The query only wants a tiny slice of rows from a massive table.
- A highly selective predicate triggers a `Seq Scan` over millions of rows.
- A suitable index exists, yet the planner misses it or misestimates selectivity.
- Functions or casts on the column prevent using an existing index.
- Production row counts/distributions differ dramatically from test data.

### When Leave It Alone?

- The table is very small.
- The query legitimately reads most of the table.
- Execution is fast and causes no workload pressure.
- An index scan would trigger more expensive random heap fetches than a sequential read.

**The objective is cutting total workload cost and latency—not eradicating the words "Seq Scan" from plans.**

---

## 21. Evaluate Indexes Including Write Cost

Imagine a transaction table absorbing **10,000 inserts per minute** with 12 secondary indexes. Every `INSERT` must update all 12 index structures, adding WAL volume, CPU, I/O, and cache pressure.

Adding an index solely for one rarely run report can:

- Speed up that one `SELECT`.
- Slow down `INSERT`/`UPDATE` latency.
- Consume extra disk space and buffer cache.
- Prolong migrations and backups/restores.
- Increase index maintenance and `VACUUM` overhead.
- Raise resource contention during peak hours.

### Assessing Net Benefit

An index pays off when total gains outweigh total costs **under the real workload**. Check:

- How frequently the target `SELECT` runs.
- Latency and read-resource savings gained.
- Write frequency and mutation patterns on the table.
- Whether an existing index can cover or replace it.
- Side effects on other queries and plans.
- Index size and operational rollout steps.

That is why **index changes on shared databases require review**, even when developers draft exact DDL.

---

## 22. Production Indexes: Why Not to Create Them Hastily

PostgreSQL provides:

```sql
-- Structural example for DBA review:
CREATE INDEX CONCURRENTLY idx_orders_customer_time
ON orders (customer_id, placed_at DESC);
```

`CREATE INDEX CONCURRENTLY` avoids holding heavy write-blocking locks during most of the build, yet it is **neither free nor risk-free**.

Operational considerations:

- Cannot run inside a standard transaction block.
- Takes longer, consumes notable CPU/I/O, and waits on concurrent transactions.
- If aborted or failing, it can leave behind an **`INVALID` index** that requires cleanup.
- Requires a non-conflicting name, free disk headroom, and awareness of replication lag.
- Migration tools often wrap DDL in transactions automatically unless configured otherwise.
- When retiring an index, `DROP INDEX CONCURRENTLY` also carries specific execution constraints.

**Syntactically valid `CREATE INDEX` is not a complete deployment plan.**

In exercises, run DDL only on lab tables. For production, submit evidence-backed proposals through proper review, deployment, and monitoring channels.

---

## 23. When Slowness Isn't an Access Path Issue: Lock Waits

A query with an optimal plan can still stall for 30 seconds if **blocked** by another transaction.

PostgreSQL example:

```text
Transaction A:
  BEGIN;
  UPDATE inventory SET qty=... WHERE sku='A';
  -- not committed yet

Transaction B:
  UPDATE inventory SET qty=... WHERE sku='A';
  -- forced to wait on A's row lock
```

Looking solely at query B's plan, it seeks a single row via its primary key. Adding another index cannot solve **two transactions updating the exact same row concurrently**.

### Signs of Lock Contention

- Queries appear slow in production logs while `EXPLAIN ANALYZE` on an idle replica runs fast.
- Multiple sessions queue behind the same resource.
- Long-running idle-in-transaction or uncommitted transactions.
- Heavy concurrent updates targeting the same "hot" row, such as a global counter.
- Deadlocks or lock-timeout errors.

### Basic PostgreSQL Lock Diagnostics

In environments where you hold monitoring privileges:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY query_start;
```

Columns like `wait_event_type` show what a session is waiting on. Keep in mind:

- `query_age` does not equal pure **CPU runtime**; it includes waiting time.
- Permissions may restrict visibility into other users' queries.
- Never diagnose root cause from a single instantaneous snapshot without history.
- Query text may contain sensitive data; collect and log strictly under security policy.

Investigating blocker chains, deadlock graphs, transaction timeouts, and isolation levels sits in the **DBA/SRE collaboration domain**, well beyond rewriting a single `SELECT`.

---

## 24. Statistics, ANALYZE, and Why Planners Guess Wrong

Before running a query, the optimizer relies on **statistics** summarizing row counts, value distributions, selectivity, distinct counts, correlations, and more.

In PostgreSQL, after loading test data you can run:

```sql
ANALYZE lab_orders_333;
```

This refreshes planner statistics on the lab table—though it is **no magic wand for every slow query**.

### When Might Statistics Be the Culprit?

- A table just received a massive bulk load.
- Value distributions shifted sharply (e.g., `PAID` jumped from 10% to 95%).
- A few outlier customers hold millions of orders while most hold very few.
- New chronological partitions/dates are added continuously beyond existing histogram bounds.
- Strongly correlated multi-column filters defeat single-column independence assumptions.

### Extended Statistics

PostgreSQL offers `CREATE STATISTICS` for multi-column correlation:

```sql
-- Lab example: statistics tracking relationship between customer_id and status.
CREATE STATISTICS lab_orders_333_customer_status_stats
    (dependencies, ndistinct)
ON customer_id, status
FROM lab_orders_333;

ANALYZE lab_orders_333;
```

This helps the planner in certain correlated filter cases, with caveats:

- Not every predicate or JOIN shape benefits.
- Statistics never change query semantics.
- Collecting extra statistics carries overhead and may require target tuning.
- Never attach extended statistics indiscriminately to every column pair on huge tables.

Adjusting `default_statistics_target`, autovacuum/autoanalyze thresholds, or cluster-wide parameters is an **administration task** requiring impact analysis.

---

## 25. Different Plans per Parameter: Data Skew and Prepared Statements

One query can fly for Customer A and crawl for Customer B:

```sql
SELECT order_id, placed_at, total_amount
FROM lab_orders_333
WHERE customer_id = $1
ORDER BY placed_at DESC, order_id DESC
LIMIT 100;
```

In real life:

- Customer A has 5 orders.
- Customer B has 5 million orders.
- Both run the exact same SQL template.

The optimizer may pick different plans depending on the parameter's selectivity. For **prepared statements**, PostgreSQL chooses between **custom plans** and **generic plans** according to version-specific rules.

### Why Does This Matter?

- A plan tuned for typical customers may struggle on outlier customers.
- A cached generic plan might not suit extreme parameter skew.
- Uniformly distributed staging data often hides parameter-sensitive production failures.

### How to Handle It

- Capture sanitized examples of both fast and slow parameter values.
- Compare estimated vs. actual rows and plan shapes safely.
- Evaluate whether an index handles diverse parameter cardinalities cleanly.
- Review version behavior and consult DBAs before changing generic/custom plan policies.

**Never replace all parameters with concatenated string literals just to force a plan.** Parameterized queries protect against SQL injection and support plan management; solve skew through design and measurement without sacrificing security.

---

## 26. N+1 Queries: Usually an Application Problem, Not a Planner Problem

Consider an application loop:

```text
1 query fetches 100 customers
100 sequential queries fetch each customer's orders
→ 101 total database round trips
```

Each small query might take 2 ms, yet cumulative latency includes 101 network round trips, connection hold time, and repeated serialization.

### Reshaping the Query Pattern

Instead of querying once per customer:

```sql
SELECT *
FROM lab_orders_333
WHERE customer_id = :customer_id;
```

fetch a batch for all needed customers:

```sql
SELECT
    order_id, customer_id, placed_at, total_amount
FROM lab_orders_333
WHERE customer_id IN (1, 2, 3, 4)
ORDER BY customer_id, placed_at DESC, order_id DESC;
```

and group orders by `customer_id` in application memory.

### What If You Only Need the Top 3 Orders per Customer?

The `IN (...)` query above pulls **all** orders for those customers—cutting round trips while still over-fetching history.

PostgreSQL can express per-group top-N via `ROW_NUMBER()`:

```sql
WITH ranked AS (
    SELECT
        o.order_id,
        o.customer_id,
        o.placed_at,
        o.total_amount,
        ROW_NUMBER() OVER (
            PARTITION BY o.customer_id
            ORDER BY o.placed_at DESC, o.order_id DESC
        ) AS rn
    FROM lab_orders_333 AS o
    WHERE o.customer_id IN (1, 2, 3, 4)
)
SELECT order_id, customer_id, placed_at, total_amount
FROM ranked
WHERE rn <= 3
ORDER BY customer_id, rn;
```

Or use `LATERAL` with `LIMIT` per customer when index and workload favor it. Neither is universally fastest; the key is **expressing "top N per group" accurately** to avoid both 100 tiny queries and unbounded history dumps.

---

## 27. Operational Issues That Blind SQL Rewrites Cannot Fix

| Symptom | Likely Root Area | Why It Exceeds One SQL Query |
| --- | --- | --- |
| Every query slows down together | CPU/I/O saturation, storage, connection pressure | Needs system telemetry and workload coordination |
| Reads are fast, writes stay slow | WAL, fsync, locks, index write overhead | Requires write-path and config tuning |
| Planner picks bad plans after bulk load | Statistics, autovacuum/analyze cadence | Needs table maintenance scheduling |
| Tables/indexes grow abnormally | Dead tuples, bloat, vacuum lag | Needs retention, long-tx, and maintenance review |
| Read replica shows stale data | Replication lag or heavy replica queries | Primary query may be totally fine |
| Rising deadlocks | Lock acquisition order, long transactions, concurrency | Requires application transaction flow review |
| Mass temp-disk spills | Per-operator memory, concurrent sorts/hashes | Raising global `work_mem` can worsen RAM pressure |
| Connection pool exhaustion | Concurrency spikes, connection leaks, long transactions | System/pool tuning needed, not just indexing |
| Periodic checkpoint spikes | WAL/checkpoint settings, I/O scheduling | Global config touches all workloads |
| Performance swings by hour | Batch jobs, cache churn, autovacuum, backups | Requires time-series correlation |

### Why Not Increase `work_mem` Arbitrarily?

In PostgreSQL, `work_mem` applies **per sort/hash node**, and a single query can spawn multiple nodes across many concurrent sessions. Raising `work_mem` aggressively cluster-wide can trigger memory exhaustion under peak concurrency.

Address temp spills by shrinking intermediate row sets, adding right-sized indexes, or adjusting memory **per session/role** under monitoring—never by cranking a global setting without calculating concurrency limits.

---

## 28. VACUUM, Bloat, and PostgreSQL Specifics

PostgreSQL uses MVCC, meaning obsolete row versions and dead tuples must be reclaimed via `VACUUM` / autovacuum.

Tables under heavy `UPDATE`/`DELETE` churn can suffer maintenance issues:

- Table/index bloat increases the number of pages scanned.
- Unupdated visibility maps block `Index Only Scan` efficiency.
- Long-open transactions pin old row versions and prevent cleanup.
- Default autovacuum thresholds may lag behind high-churn tables.
- Severely bloated indexes may require online maintenance planning.

### What the SQL Author Should Do

- Eliminate needless `UPDATE`s and keep transactions short in application code.
- Ensure `WHERE` predicates target exact keys to avoid accidental bulk writes.
- Report mutated row counts, update/delete rates, and large batch import schedules.
- Provide concrete evidence like `EXPLAIN (BUFFERS)`, row misestimates, and timeout rates.

### What Requires Collaboration

- Tuning per-table autovacuum parameters and maintenance windows.
- Measuring bloat and disk headroom.
- Deciding whether online `REINDEX` or table maintenance is warranted.
- Checking replication slots or idle transactions holding back `VACUUM`.
- Assessing I/O headroom and storage capacity.

Never trigger `VACUUM FULL` or a massive `REINDEX` in production casually just because someone said "bloat"—such commands can acquire heavy locks and require space, maintenance windows, and rollback plans.

---

## 29. Caching, Materialized Views, and Freshness

When many requests repeatedly compute the same heavy aggregation, teams consider:

- Application-level **result caching**.
- Batch-updated **summary tables**.
- **Materialized views**.
- Data-warehouse **pre-aggregation**.
- **Read replicas** to isolate analytical load.

None of these are "just SQL"; each requires settling product and operational questions:

1. **When** is data refreshed?
2. Is **stale data** acceptable, and up to what lag?
3. What handles cache invalidation, and what happens if refresh jobs fail?
4. Do users need **read-your-writes** consistency?
5. Are tenant boundaries and permissions enforced consistently?
6. Do read savings justify storage and refresh overhead?

Switching an API from live orders to a summary table delayed by 5 minutes cuts latency while **changing freshness semantics**. That is a product/architecture decision, not purely "query tuning."

---

## 30. Tail Latency (p95/p99) and Measuring Real Workloads

Fast average runtime does not guarantee good user experience.

Hypothetical distribution:

| Percentile | API Latency |
| --- | ---: |
| p50 | 40 ms |
| p95 | 550 ms |
| p99 | 2,400 ms |

Trimming p50 from 40 ms to 30 ms leaves p99 stuck at 2,400 ms if tail requests stall on locks.

### Metrics Worth Collecting

- Execution rate (calls per minute / QPS).
- p50 / p95 / p99 latencies for both API endpoints and queries.
- Cumulative DB time consumed per normalized query fingerprint.
- Rows returned, bytes sent, and rows scanned.
- Counts of timeouts, deadlocks, and serialization errors.
- Lock waits, buffer hits/reads, I/O latency, and temp spills.
- CPU and memory utilization during slow windows.
- Representative sanitized parameters or data profiles.

### "Slowest Single Query" Isn't Always Priority Number One

A query taking 10 seconds **once per day** often stresses the database far less than a 50 ms query executed **100,000 times per hour**, even though the second looks harmless per call.

Prioritize by **frequency × cost × business impact**, not merely max single-call duration.

---

## 31. PostgreSQL Query Observability Tools

### 31.1. `pg_stat_statements`

When enabled, the `pg_stat_statements` extension aggregates **per-fingerprint execution statistics**, pinpointing queries consuming the most cumulative time or called excessively.

Reference example:

```sql
-- PostgreSQL: run only if pg_stat_statements is
-- configured and your user has the required privileges.
SELECT
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    query
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 10;
```

Available columns and access depend on PostgreSQL version, configuration, and roles. `total_exec_time` tracks recorded database execution time, not API queuing or application processing overhead.

**Never enable extensions or modify `shared_preload_libraries` on production** just to run a diagnostic query—doing so requires special privileges, configuration changes, and often server restarts.

### 31.2. `pg_stat_activity`

`pg_stat_activity` inspects live active sessions and wait events; it excels at catching currently running or blocked queries, though it does not replace historical telemetry.

### 31.3. `EXPLAIN` with `BUFFERS`

`EXPLAIN (ANALYZE, BUFFERS)` is ideal for investigating representative queries in safe environments. Avoid repeatedly reproducing heavy or side-effecting queries during live peak traffic just to measure them.

### 31.4. Slow Query Logs and `auto_explain`

PostgreSQL provides slow-statement logging and `auto_explain` where configured. They capture real plans for hard-to-reproduce incidents while adding overhead and potentially logging sensitive SQL/literals.

Log formatting, sampling rates, retention, and access permissions belong to operational engineering to balance observability with security.

---

## 32. Hypothesis-Driven Investigation of a Slow Query

Suppose a "customer recent orders" endpoint degraded in production from 80 ms to 3 seconds as `orders` grew.

Current SQL:

```sql
SELECT *
FROM orders
WHERE customer_id = :customer_id
ORDER BY placed_at DESC
LIMIT 50 OFFSET 50000;
```

### Hypothesis 1: Over-Fetching Data

`SELECT *` may haul huge unnecessary columns across the network. Verify the API contract; if it only needs `order_id, placed_at, total_amount`, narrow the projection.

### Hypothesis 2: Deep OFFSET

`OFFSET 50000` forces the engine to walk past tens of thousands of rows before returning 50. If the UI supports cursor navigation, evaluate keyset pagination with `ORDER BY placed_at DESC, order_id DESC`.

### Hypothesis 3: Missing or Unaligned Index

An index on `(customer_id, placed_at DESC, order_id DESC)` matches the filter and sort order. Inspect existing indexes, execution plans, and actual row counts before proposing DDL.

### Hypothesis 4: Data Skew

One customer might have 10 million orders while others have 20. The same SQL can warrant different paging strategies or plan investigation under skewed keys—measure with representative parameters.

### Hypothesis 5: System Contention

If plans and DB execution stay fast in isolation yet production spikes at fixed hours, look at I/O saturation, locks, connection pools, batch ETL jobs, and cache eviction.

### Action Sequence

1. Verify exact API output contract.
2. Gather query fingerprint, row counts, representative parameters, call rate, and latency percentiles.
3. Read plans and compare estimated vs. actual rows.
4. Fix clear query-shape flaws first.
5. Submit evidence-backed index proposals for review.
6. Escalate systemic contention to DBA/SRE collaboration.

Do not apply five changes simultaneously, or you will never know which change actually helped—or broke something else.

---

## 33. A Minimal Reproducible Benchmark Protocol

When comparing two query versions, log a structured experiment record:

| Item | What to Record |
| --- | --- |
| DBMS Version | Exact PostgreSQL version and relevant settings |
| SQL Variants | Exact Query A and Query B with sensitive values scrubbed |
| Parameters | Typical, rare, and worst-case slow parameter values |
| Data Scale | Table row counts, key distributions, date spans |
| Indexes | Existing indexes before and after |
| Statistics | Recent `ANALYZE` / autovacuum timestamps if relevant |
| Execution Plan | Key nodes, estimated vs. actual rows, loops |
| Resources | `BUFFERS`, temp I/O, wait events, CPU |
| Correctness | Row counts, control sums, key diffs, `NULL` semantics |
| Timing | Repeated runs across representative workloads |
| Concurrency | Concurrent session/request level |
| Rollout Readiness | Lock risks, disk needs, rollback path |

### Safe Lab Measurement Example

```sql
-- Read-only query against the lesson's lab tables:
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, placed_at, total_amount
FROM lab_orders_333
WHERE customer_id = 1
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

Next, inspect a cursor query shape:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, placed_at, total_amount
FROM lab_orders_333
WHERE customer_id = 1
  AND (placed_at, order_id) <
      (
        TIMESTAMPTZ '2026-07-05 00:00:00+00',
        999999
      )
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

Notice these two queries **do not produce the same output contract** because the second applies a cursor filter; they illustrate two pagination structures, **never a valid apples-to-apples speed comparison**.

A fair benchmark compares **equivalent semantics at the same logical page position** under steady data and sufficient repetitions.

---

## 34. Changes Usually Within the SQL Author's Scope

Start with these steps that require no global database reconfiguration:

| Change | What to Verify |
| --- | --- |
| Drop unused columns | Application/API does not depend on them |
| Fetch needed rows only, add `LIMIT` | Deterministic `ORDER BY` and business contract |
| Rewrite date filters to half-open ranges | Correct timezone, boundaries, precision |
| Fix JOIN predicates and keys | No missing rows or duplicate fanout |
| Use `EXISTS` when only existence matters | No columns needed from the joined side |
| Aggregate at the proper grain | `NULL`, `DISTINCT`, unmatched row behavior |
| Batch N+1 queries | No unbounded history over-fetching or broken per-group limits |
| Replace deep `OFFSET` with keyset pagination | Accurate cursor, tie-breaker key, UI alignment |
| Bind parameters in native types | Matching column types, SQL-injection safety intact |
| Add missing business filters | Does not accidentally drop valid rows |

**Being able to fix the SQL does not mean unilaterally altering shared schemas or indexes.** Request review whenever DDL touches shared or high-traffic tables.

---

## 35. Communicating Infrastructure Proposals Clearly

When escalating to DBA/SRE teams, skip "the database is slow, add RAM" and write a crisp technical brief:

### Example Evidence-Based Proposal

```text
Feature:
  API GET /customers/{id}/orders

Symptom:
  p95 latency rose from 120 ms to 900 ms as the table grew.

Query:
  WHERE customer_id = ?
  ORDER BY placed_at DESC, order_id DESC
  LIMIT 20

Data:
  orders ~40 million rows; skewed customer_id distribution.
  Slow parameter values belong to high-volume customers.

Plan:
  estimated rows are far lower than actual rows.
  Sorting a large intermediate set / reading many pages.

Hypothesis:
  Missing or unused index matching filter + sort order.

Proposal:
  Evaluate index (customer_id, placed_at DESC, order_id DESC).
  Measure p95 change, total I/O, write overhead, and index size.

Risks:
  Table has high write volume; need CREATE INDEX CONCURRENTLY plan,
  replication lag/disk monitoring, and INVALID index handling.
```

These numbers illustrate a **hypothetical scenario**, not measurements from your lab.

### Key Points Every Proposal Should Include

- Which **queries** and **users** are impacted.
- What is **observed evidence** vs. **hypothesis**.
- How improvements will be verified and how to **roll back** if things worsen.
- Other workloads that might be affected.
- Privileges, tools, or maintenance windows required.

A brief like this gets DBA/SRE teams moving far faster than "let's just add an index and see."

---

## 36. Config, Partitioning, and Read Replicas: Crossing into Architecture

### 36.1. Scaling Hardware or Changing Storage

If every query already has a sensible plan yet storage I/O is saturated, adding indexes won't rescue it. Solutions may involve faster storage, isolating workloads, rethinking write paths, or scaling resources.

Still, hardware scaling must never become a long-term Band-Aid for queries scanning millions of unnecessary rows when the SQL itself can be fixed.

### 36.2. Partitioning

A massive `orders` table queried mostly by recent month can benefit from time-based partitioning. Design must check:

- Whether partition pruning predicates match cleanly in queries.
- How primary/unique keys interact with partition keys.
- Partition creation, archival, and retention automation.
- Local index design and performance of cross-partition queries.
- Migration effort and operational complexity.

**Partitioning is not automatically faster.** Queries forced to scan every partition often pay more overhead than an unpartitioned table.

### 36.3. Read Replicas

Routing reports to a read replica relieves primary load, while introducing constraints:

- **Replication lag** exists.
- Freshly committed writes may not appear immediately.
- Heavy analytical queries on a replica can still saturate replica resources.
- Snapshots and roles may differ from the primary.

If a flow requires "create order then view it immediately," you cannot blindly point all `SELECT`s at a lagging replica without consistency safeguards.

### 36.4. Materialized Views and Caches

Faster reads from pre-computed summaries always come with a **freshness contract** and refresh pipeline. That is an architectural product trade-off, not simple SQL tuning.

---

## 37. SQL Server, MySQL, Oracle, and SQLite: Different Toolboxes

### 37.1. MySQL / InnoDB

MySQL offers `EXPLAIN` and, in supported MySQL 8.0 releases, `EXPLAIN ANALYZE` for actual runtime plans, alongside Performance Schema for workload telemetry.

MySQL example:

```sql
EXPLAIN
SELECT order_id
FROM orders
WHERE customer_id = 1
ORDER BY placed_at DESC
LIMIT 20;
```

Never pass PostgreSQL's `EXPLAIN (ANALYZE, BUFFERS)` verbatim assuming MySQL parses identical options.

MySQL's optimizer, clustered primary-key index layout, histograms, and plan formats differ substantially from PostgreSQL. Operations like `ANALYZE TABLE`, invisible indexes, or optimizer switches require checking version and permissions.

### 37.2. SQL Server

SQL Server provides **Estimated/Actual Execution Plans**, `SET STATISTICS IO ON`, `SET STATISTICS TIME ON`, Query Store, and DMVs for deep query troubleshooting.

Example:

```sql
-- SQL Server, in a sandbox database:
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

SELECT order_id, placed_at
FROM dbo.Orders
WHERE customer_id = 1
ORDER BY placed_at DESC;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
```

When reading actual plans, inspect operators, actual vs. estimated rows, logical reads, tempdb spills, waits, and parameter sniffing / plan reuse. Index or query hints are targeted interventions, never a first reflex.

### 37.3. Oracle Database

Oracle provides `EXPLAIN PLAN` and runtime cursor plan tools such as `DBMS_XPLAN.DISPLAY_CURSOR` where privileges and stats allow.

`EXPLAIN PLAN` shows an **estimated plan**, not guaranteed runtime behavior of a specific execution. Actual execution metrics come from cursor runtime statistics depending on settings.

Advanced tools like AWR and ASH often carry strict **licensing** and privilege requirements—never enable or query them outside authorized boundaries.

### 37.4. SQLite

SQLite offers:

```sql
EXPLAIN QUERY PLAN
SELECT order_id
FROM orders
WHERE customer_id = 1;
```

Output shows high-level access paths such as `SCAN` or `SEARCH ... USING INDEX`. SQLite uses its own planner, statistics, and index model, without PostgreSQL nodes like `HashAggregate`.

### 37.5. Cross-DBMS Comparison

| Goal | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Estimated plan | `EXPLAIN` | `EXPLAIN` | Estimated Execution Plan | `EXPLAIN PLAN` | `EXPLAIN QUERY PLAN` |
| Runtime execution plan | `EXPLAIN (ANALYZE)` | `EXPLAIN ANALYZE` (supported versions) | Actual Plan / `STATISTICS` | Cursor runtime plan/stats | SQLite timing/tools |
| Workload capture | `pg_stat_statements` / logs | Performance Schema | Query Store / DMVs | Cursor/monitoring views per permissions | App/profiler telemetry |
| Statistics maintenance | `ANALYZE`, autovacuum | `ANALYZE TABLE` / histograms | Auto/manual `UPDATE STATISTICS` | `DBMS_STATS` | `ANALYZE` / optimizer pragmas |
| Plan influence | Indexes, SQL/schema shape, controlled settings | Optimizer hints / indexes | Query hints, plan guides, Query Store hints | Hints / profiles / SQL Plan Management | Indexes and SQL structure |

**Common thread:** verify semantics first, capture workload evidence, and read execution plans. **Key differences:** exact syntax, statistics internals, concurrency, privileges, and operational blast radius.

---

## 38. The Line Between Reading EXPLAIN and Steering the Optimizer

Knowing `EXPLAIN` equips you to answer:

- Is the query scanning the whole table or seeking via an index?
- Are there huge sorts, massive `Rows Removed by Filter`, or explosive JOINs?
- Do estimated rows deviate wildly from actual rows?
- Which node dominates runtime, loop counts, buffer reads, or temp spills?
- Does the plan behave as expected at realistic data scale?

By contrast, **deep optimizer steering** involves:

- Tuning cost constants or planner GUC parameters.
- Stabilizing plans when distributions shift.
- Managing custom vs. generic plans for prepared statements.
- Crafting statistics policies and extended statistics.
- Using product-specific hints or plan forcing with justification.
- Debugging partition pruning and parallel execution edge cases.
- Balancing index designs across competing workloads.
- Managing optimizer regressions across major version upgrades.

These activities require mastery of **both the target query and the surrounding DBMS platform and version**.

### Avoid Forcing Plans at All Costs

Even if an index scan beats another plan for one parameter today, forcing it globally via hints can turn a temporary fix into a brittle trap as data volume grows or distributions shift.

Use hints only with solid evidence and maintenance ownership—never as a substitute for sound statistics, indexing, and query structure.

---

## 39. Four Scenarios Mapping the Escalation Boundary

### Scenario A: A Report Missing a WHERE Clause

```sql
SELECT order_id, customer_id, total_amount
FROM orders;
```

The application only needed one customer's orders. This is a **SQL/application authoring bug**: add `WHERE customer_id = ?` with proper authorization checks, tight column projection, and `ORDER BY`/`LIMIT`. Don't ask the DBA for more RAM.

### Scenario B: Sound Query Doing a Sequential Scan Across Hundreds of Millions of Rows

```sql
SELECT order_id
FROM orders
WHERE customer_id = ?
ORDER BY placed_at DESC
LIMIT 20;
```

When an index is missing and the plan confirms scanning huge row sets, the SQL author can propose `(customer_id, placed_at DESC, order_id DESC)`, while rolling it out on a huge live table goes through **DDL review and deployment planning**.

### Scenario C: Fast During the Day, Slow During Nightly ETL

The plan stays identical, yet latency surges alongside batch I/O and lock waits. This is **workload and resource contention**. Measure over time and coordinate with operations rather than rewriting `WHERE` clauses or forcing indexes.

### Scenario D: High p99 Driven by Connection Pool Waits

The database records 12 ms query execution, yet requests wait 700 ms for a pool connection. Even if the SQL could be trimmed slightly, the immediate bottleneck sits in pool sizing, transaction lifetimes, concurrency spikes, or leaks—requiring application and infrastructure collaboration.

---

## 40. Common Misconceptions

| Misconception | Why It Is Incomplete or Wrong | Sound Practice |
| --- | --- | --- |
| "Any `Seq Scan` means the query is broken" | Sequential scans often win on small tables or high match fractions | Check selectivity, cost, and actual runtime |
| "Adding an index guarantees speed" | Indexes add lookup/write cost and aren't always chosen | Measure workload and inspect the plan |
| "Index every column appearing in `WHERE`" | Too many indexes slow writes, bloat storage, and overlap | Design around dominant query shapes |
| "Functions in `WHERE` can never use indexes" | Expression indexes and specialized indexes exist | Check semantics and valid access paths |
| "`LIMIT 20` returns the 20 latest records" | Without `ORDER BY`, "latest" is undefined | Sort deterministically with a tie-breaker |
| "`OFFSET 100000` is cheap thanks to `LIMIT 20`" | Engine may walk past and discard 100,000 rows | Consider keyset pagination |
| "JOINs are always slow; rewrite as subqueries" | Optimizers rewrite equivalents; grain matters more | Inspect plans, measure, verify outputs |
| "`DISTINCT` fixes duplicate rows from JOINs" | Masks broken keys and leaves `SUM` inflated | Fix keys and target grain |
| "`EXISTS` always beats `COUNT`" | Depends on planner, indexes, and distributions | Pick right semantics first, benchmark if needed |
| "`Index Only Scan` never touches the heap" | MVCC visibility checks may require heap fetches | Monitor `Heap Fetches` |
| "`COST` means milliseconds" | `COST` is the planner's abstract unit | Read `actual time` instead |
| "`EXPLAIN ANALYZE` only inspects plans safely" | `ANALYZE` executes the statement | Exercise extreme care with DML and side effects |
| "`BUFFERS shared read` always means slow physical disk I/O" | Blocks may be served from OS page cache | Interpret alongside I/O metrics |
| "Raising global `work_mem` always helps" | Concurrent nodes/sessions multiply total RAM use | Measure spills and total memory capacity |
| "Fast in staging guarantees fast in production" | Staging differs in scale, stats, cache, concurrency | Benchmark representative conditions |
| "Lower p50 means users don't see slowness" | p95/p99 tails may still suffer locks or contention | Track latency percentiles |
| "`READ COMMITTED` suits every multi-query report" | Separate queries see different snapshots | Define consistency guarantees explicitly |
| "Read replicas offload traffic with identical freshness" | Replicas lag behind primary writes | Define freshness and read-your-writes rules |
| "Materialized views are always fast and current" | Require refresh cycles and carry write/refresh cost | Track watermarks and freshness SLOs |
| "DBAs should fix every slow query" | Many root causes live in SQL, ORM loops, or APIs | Split by ownership and share evidence |
| "Developers can create production indexes if the SQL works" | Live DDL affects table locks, replication, and peers | Follow DDL review, monitoring, and rollback plans |

---

## 41. Practice Exercises

Exercises 1–14 use `lab_customers_333`, `lab_orders_333`, and `lab_order_items_333` from Section 5. Remaining exercises focus on plans and operational boundaries.

### Exercise 1. Identifying the Problem Layer

An API endpoint takes 1,500 ms, yet the `SELECT` query takes only 20 ms once a connection is acquired. List at least three components outside the `SELECT` itself that could explain the delay, and explain why adding an index may not solve it.

### Exercise 2. Projection and Limit

Write a query returning only `order_id, placed_at, total_amount` for customer 1, ordered newest first by `placed_at` then `order_id` descending, limited to at most three orders.

### Exercise 3. Computing Accurate PAID Revenue

Compute total `total_amount` per `customer_id` for `status='PAID'` only. Why should you not join `lab_order_items_333`?

### Exercise 4. Spotting JOIN Multiplication

Order 101 has two items and `total_amount=100`. If you join `orders` with `items` and compute `SUM(o.total_amount)` per customer, how much does order 101 contribute? Why isn't `SUM(DISTINCT o.total_amount)` a valid general fix?

### Exercise 5. EXISTS

Find customers who have at least one `PAID` order using `EXISTS`, without `JOIN + DISTINCT`.

### Exercise 6. LEFT JOIN and COUNT

Return all customers along with their count of `PAID` orders, including customers with zero `PAID` orders. Where should the `status` predicate go to avoid dropping unmatched customers?

### Exercise 7. Filtering by a UTC Calendar Day

Write a `WHERE` clause selecting orders on **UTC date 2026-07-02** using a half-open interval over `placed_at TIMESTAMPTZ`.

### Exercise 8. Writing a Keyset Query

Fetch up to 20 orders older than cursor `(placed_at='2026-07-02 10:00:00+00', order_id=102)` for customer 1, ordered newest first by timestamp and ID.

### Exercise 9. Proposing an Index

Given a query filtering by `customer_id`, sorting `placed_at DESC, order_id DESC`, with `LIMIT 20`, propose a PostgreSQL index and name one operational risk of creating it on a huge orders table.

### Exercise 10. Seq Scan

A table holds 12 rows; a query on `status='PAID'` uses `Seq Scan` despite an index on `status`. Is that sufficient evidence that the planner made a mistake?

### Exercise 11. EXPLAIN vs. ANALYZE

Contrast `EXPLAIN` with `EXPLAIN (ANALYZE, BUFFERS)`. If you need to check an `UPDATE` query plan on production without executing the update, which form should you start with?

### Exercise 12. Estimated vs. Actual Rows

A plan node estimates 10 rows yet returns 800,000 rows in practice. Name three diagnostic avenues before requesting extra CPU or RAM.

### Exercise 13. Rows and Loops

A node prints `actual rows=20 loops=1000` in PostgreSQL. Why would it be wrong to claim that node processed only 20 rows?

### Exercise 14. Partial Index

Write a partial index for `PAID` orders sorted by `placed_at DESC, order_id DESC`. State one limitation of that index.

### Exercise 15. When Not to Add an Index?

A query reads 98% of a huge table and selects many columns. Why might the planner still choose `Seq Scan` even if an index exists?

### Exercise 16. N+1

An app runs 1 query for 100 customers followed by 100 queries for each customer's orders. Propose at least two ways to cut round trips without over-fetching full history when only the top 3 orders per customer are needed.

### Exercise 17. Lock Waits

A primary-key `UPDATE` has a tiny optimal plan yet takes 30 seconds while another transaction holds an uncommitted lock on the same row. Does this prove a new index is needed? Who should coordinate to resolve it?

### Exercise 18. Write Load and Indexes

Someone proposes adding five new indexes onto a table taking 10,000 inserts/minute to speed up a once-a-day report. What metrics and risks must you gather before approving?

### Exercise 19. Parameter-Dependent Slowness

The same SQL `WHERE customer_id=?` runs fast for a 5-order customer and slowly for a 5-million-order customer. Explain **data skew**, generic vs. custom plan behavior, and a measurement plan.

### Exercise 20. Improving p95 Without Increasing System Risk

An API suffers high p95 from both broad query scans and connection pool waits. Outline a two-layer measurement and remediation plan rather than merely tweaking indexes.

### Exercise 21. Production DDL

Why is `CREATE INDEX CONCURRENTLY` not "risk-free"? Can it execute inside an ordinary transaction block like a plain `CREATE INDEX`?

### Exercise 22. Talking to DBAs/SREs

Draft a concise technical investigation request for a slow query covering: symptom, SQL shape, metrics, estimated vs. actual rows, hypothesis, proposal, and risks.

### Exercise 23. Picking DBMS-Appropriate Tools

Name an execution-plan inspection tool in PostgreSQL, MySQL, SQL Server, Oracle, and SQLite. Why shouldn't you paste `EXPLAIN (ANALYZE, BUFFERS)` blindly across engines?

### Exercise 24. Tuning vs. Architecture Boundary

A dashboard runs 100 times per minute aggregating 100 million events, where 5 minutes of staleness is acceptable. When should you consider materialized views, caching, or pre-aggregation? What contracts beyond `SELECT` speed must be defined?

---

## 42. Solution Hints

### Exercise 1

Possible contributors include:

- Waiting for a connection from the pool.
- ORM firing multiple queries (N+1) with repeated network round trips.
- Mapping many objects and serializing large JSON payloads.
- Contention from locks or batch jobs during real traffic.
- Downstream cache, application logic, or network transfer time.

Measure a **request latency breakdown** before claiming an index will eliminate the 1,500 ms.

### Exercise 2

```sql
SELECT order_id, placed_at, total_amount
FROM lab_orders_333
WHERE customer_id = 1
ORDER BY placed_at DESC, order_id DESC
LIMIT 3;
```

In our lab data, customer 1's three newest orders under this sort are **111, 109, 103**. Since status is not filtered here, `DRAFT` order 103 is included.

### Exercise 3

```sql
SELECT customer_id,
       SUM(total_amount) AS paid_revenue
FROM lab_orders_333
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY customer_id;
```

Results: **1 → 365, 2 → 120, 3 → 120, 4 → 30**. `total_amount` is already at the **per-order** grain, so joining `items` would multiply totals.

### Exercise 4

Order 101 has two items, so `SUM(o.total_amount)` after joining adds **100 twice = 200** for that single order.

`SUM(DISTINCT o.total_amount)` only sums **distinct dollar values**, so two legitimate orders both equal to 100 would lose one contribution. Fix it by aggregating at the right grain and only joining when required.

### Exercise 5

```sql
SELECT c.customer_id, c.customer_name
FROM lab_customers_333 AS c
WHERE EXISTS (
    SELECT 1
    FROM lab_orders_333 AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

In our lab dataset, all four customers have at least one `PAID` order.

### Exercise 6

```sql
SELECT c.customer_id,
       c.customer_name,
       COUNT(o.order_id) AS paid_orders
FROM lab_customers_333 AS c
LEFT JOIN lab_orders_333 AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name
ORDER BY c.customer_id;
```

Place `o.status = 'PAID'` inside **`ON`** so unmatched customers remain; use `COUNT(o.order_id)`, not `COUNT(*)`, to count actual orders after `LEFT JOIN`.

### Exercise 7

```sql
WHERE placed_at >= TIMESTAMPTZ '2026-07-02 00:00:00+00'
  AND placed_at <  TIMESTAMPTZ '2026-07-03 00:00:00+00'
```

This defines a **UTC** day using half-open bounds, handling sub-second timestamps cleanly.

### Exercise 8

```sql
SELECT order_id, placed_at, total_amount
FROM lab_orders_333
WHERE customer_id = 1
  AND (placed_at, order_id) <
      (
        TIMESTAMPTZ '2026-07-02 10:00:00+00',
        102
      )
ORDER BY placed_at DESC, order_id DESC
LIMIT 20;
```

Preserve the exact column sequence and unique tie-breaker so the tuple comparison behaves deterministically.

### Exercise 9

```sql
CREATE INDEX lab_orders_333_customer_recent_idx
ON lab_orders_333 (
    customer_id,
    placed_at DESC,
    order_id DESC
);
```

This aligns with the customer filter and latest-first ordering. On production, evaluate write load, disk usage, existing indexes, DDL duration, locks, and replication lag before rolling out.

### Exercise 10

No. On 12 rows, a `Seq Scan` is nearly free, making a sequential scan a sound optimizer choice over index hops. Measure actual execution time and realistic workloads.

### Exercise 11

`EXPLAIN` returns the estimated plan only. `EXPLAIN (ANALYZE, BUFFERS)` **executes** the SQL and records measured rows, timings, and buffers.

To inspect an `UPDATE` plan **without executing it**, start with plain `EXPLAIN UPDATE ...` (no `ANALYZE`), while also considering privileges and context of any expressions.

### Exercise 12

Three diagnostic paths:

1. Check for stale statistics or skewed distributions.
2. Inspect predicates and JOINs for missing keys or row duplication.
3. Check column correlations, data skew, prepared-plan parameterization, and opaque expressions.

Also inspect downstream plan nodes and system load—never jump straight to "we need more RAM" solely from a row misestimate.

### Exercise 13

`actual rows` represents **average rows per execution loop** when `loops > 1`. `20 × 1000` implies roughly **20,000** cumulative rows emitted by that node, not merely 20.

### Exercise 14

```sql
CREATE INDEX lab_orders_333_paid_recent_idx
ON lab_orders_333 (placed_at DESC, order_id DESC)
WHERE status = 'PAID';
```

It does not cover `DRAFT` orders; queries and parameters must match predicates the planner can prove compatible. Every extra index also adds write and storage cost.

### Exercise 15

Reading 98% of rows and many columns via an index would incur excessive random heap fetches across most pages; sequential scanning is cheaper. Having an index never compels the planner to use it.

### Exercise 16

Two approaches:

- Batch fetch across multiple `customer_id`s and group results in the app.
- Use `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY placed_at DESC, order_id DESC)` and filter `rn <= 3`.

You can also evaluate `LATERAL` top-3 per customer where indexes and workloads suit it. The goal is cutting round trips **without** pulling unbounded order history.

### Exercise 17

No. When a primary-key `UPDATE` stalls waiting on a **row lock**, the index is already optimal. Investigate which transaction holds the lock, transaction lifetimes, lock acquisition ordering, and hot-row contention alongside DBA/SRE or the write-path owners.

### Exercise 18

Measure and assess:

- Frequency and latency target of the report.
- Current index count and total index size.
- Write TPS, `INSERT`/`UPDATE`/`DELETE` latency, WAL/I/O load.
- Fraction of workload helped, plans, and actual buffers.
- Free disk space, DDL runtime, lock/replication lag risk.
- Rollback strategy if the indexes underperform.

Five extra indexes for one daily report can easily impose system-wide write costs far exceeding the read benefit.

### Exercise 19

**Data skew:** row counts vary sharply across customers. A plan ideal for a 5-order customer can fail for a 5-million-order customer.

Compare plans on the same query with representative skewed parameters, estimated vs. actual rows, index usage, generic/custom plan behavior, and p95/p99 under load. Keep safe query parameterization rather than injecting literals hastily just to force plans.

### Exercise 20

Separate the two latency segments:

1. Measure **database execution time**, buffers, and plans; fix wasteful scans and evaluate justified indexes.
2. Measure **pool wait time**, transaction durations, connection counts, N+1 calls, and concurrency; resolve connection leaks, pool limits, or workload bursts.

Verify end-to-end API p95/p99 improvements afterward rather than looking only at milliseconds inside `EXPLAIN`.

### Exercise 21

`CREATE INDEX CONCURRENTLY` still consumes CPU/I/O, uses disk space, waits on concurrent transactions, and can leave an `INVALID` index if interrupted. Moreover, it **cannot run inside a normal transaction block**. Therefore it needs proper migration orchestration, monitoring, and incident recovery—never run ad hoc at peak load.

### Exercise 22

A solid request reads like:

> The endpoint fetching a customer's 20 latest orders degraded in production from ~120 ms to ~900 ms at p95. The table has ~40M rows. Plans on slow parameter values show actual rows far above estimates and heavy sorting. Hypothesis: missing composite index covering `customer_id` + `placed_at`/`order_id` order. Requesting DBA review to evaluate `(customer_id, placed_at DESC, order_id DESC)`, checking p95 impact, actual buffers, and write overhead. Risks include storage headroom, concurrent DDL impact, and replication lag; needs a rollback plan.

Though hypothetical, this covers **symptom → evidence → hypothesis → proposal → risks**.

### Exercise 23

- PostgreSQL: `EXPLAIN` and `EXPLAIN (ANALYZE, BUFFERS)`.
- MySQL: `EXPLAIN` or `EXPLAIN ANALYZE` where supported.
- SQL Server: Estimated/Actual Execution Plans, `SET STATISTICS IO`.
- Oracle: `EXPLAIN PLAN` or `DBMS_XPLAN.DISPLAY_CURSOR` where permitted.
- SQLite: `EXPLAIN QUERY PLAN`.

Syntax and runtime telemetry differ across engines, so PostgreSQL flags cannot simply be pasted verbatim everywhere.

### Exercise 24

When the same heavy aggregation runs frequently and **5 minutes of staleness is acceptable**, materialized views, summary tables, or caches make sense to avoid scanning 100M events repeatedly.

However, you must also specify:

- Refresh cadence/triggers and publication timing.
- `source_watermark` or `as_of` timestamps tracking source-to-view lag.
- Handling updates, deletes, and late-arriving events.
- Atomic swap/publish and retry alerting if refreshes fail.
- Access controls, tenant isolation, and data quality checks.
- Total compute/write/refresh cost and stale-read trade-offs.

That makes it a **system-level design decision**, far beyond rewriting a single `JOIN`.

---

## 43. Decision Checklist for Slow Queries

Instead of opening with "which index should we add?", walk through:

1. **Is the query semantically right?** Correct keys, grain, `NULL`s, `OUTER JOIN`, access scope, and sorting?
2. **How much data does the API actually need?** Any `SELECT *`, N+1 loops, deep `OFFSET`, or over-fetching?
3. **Where is the time actually spent?** API, pool wait, DB execution, network, or serialization?
4. **Which parameters are slow?** Data skew, table growth, or rare edge values?
5. **What does `EXPLAIN` show?** Scans, filters, joins, sorts, `loops`, estimated vs. actual rows, buffer stats?
6. **Which indexes already exist?** Do they satisfy filtering, sorting, and projection?
7. **How will a new index affect writes?** Storage, WAL, migrations, locks, and peer queries?
8. **Are lock waits or system-wide bottlenecks involved?** If so, SQL rewrites alone won't solve it.
9. **Are freshness and consistency semantics preserved?** Caches, materialized views, and replicas are not identical drop-in substitutes.
10. **Can you verify improvement and roll back safely?** Representative workload testing, review, p95/p99 monitoring, and rollback plan?

### Conclusion

**The boundary between effective SQL authoring and deep performance administration rests on scope of evidence and blast radius.** SQL authors own expressing business intent accurately, eliminating wasteful work, applying foundational indexing knowledge, and reading plans well enough to form evidence-based hypotheses. Once remediation touches **global statistics, locking, I/O, memory, WAL, autovacuum, partitioning, replication, major index migrations, or multi-workload resource arbitration**, bring in performance and operations specialists.

Good SQL optimization is not forcing every query onto an index or polishing one `EXPLAIN` output. It is **preserving exact results, measuring the real bottleneck, picking changes proportional to impact, verifying against realistic data, and rolling out safely**.
