# Identifying Table Scans, Index Access, JOINs, and Sorts

Two SQL statements returning the exact same result set can run at vastly different speeds. One reads the entire table sequentially; another traverses an index to fetch a few rows. A `JOIN` may execute by looping key lookups, building an in-memory hash table, or merging two pre-sorted streams. An `ORDER BY` sometimes requires sorting hundreds of thousands of rows, yet other times simply reads an index already in order.

What decides this is not the `SELECT` command itself, but the **execution plan** chosen by the database management system.

The lesson **"Identifying Table Scans, Index Access, JOINs, and Sorts"** belongs to the **Indexes and Query Plans** chapter of the **Database SQL** module. Its goal is to read a PostgreSQL plan and answer:

1. **How is data read?** Sequential table scan (`Seq Scan`), index access (`Index Scan`, `Index Only Scan`), or bitmap access (`Bitmap Heap Scan`)?
2. **How are two inputs joined?** `Nested Loop`, `Hash Join`, or `Merge Join`?
3. **How is result ordering produced?** Already supplied by an index, requiring `Sort`, `Incremental Sort`, or `top-N` for `LIMIT`?
4. **Where is the real cost?** Which node reads too many rows, loops too many times, discards rows via `Filter`, waits on I/O, or consumes memory/disk for sorting and hashing?
5. **When should you add/adjust an index or rewrite a query?** Grounded in observed data, rather than assuming "Seq Scan is wrong" or "having an index is fast".

Examples primarily use **PostgreSQL**. Node names (`Seq Scan`, `Bitmap Heap Scan`, `Hash Join`, etc.) and `EXPLAIN` syntax belong to PostgreSQL; the underlying concepts of scanning, seeking, joining, and sorting apply broadly, while exact plan names and optimizer details differ across DBMSs.

> **Opening principle:** `EXPLAIN` is **the optimizer's estimate**, whereas `EXPLAIN ANALYZE` is **a measurement of one real run**. To understand a plan, read **from the leaf source nodes upward**, trace rows flowing through each node, and compare estimates against actuals.

## 1. From SQL Statement to Execution Plan

Consider the query:

```sql
SELECT
    c.region,
    COUNT(*) AS order_count,
    SUM(o.amount) AS total_amount
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
GROUP BY c.region
ORDER BY total_amount DESC;
```

Logically, we need to filter `PAID` orders, join customers to get regions, group by region, and sort by total amount. Yet SQL **does not explicitly dictate**:

- Whether to read `orders` first or `customers` first.
- Whether to use an index on `status` or scan all of `orders`.
- Whether to use a hash join or nested loop.
- Whether to use hash aggregation or sort/group aggregation.
- Whether ordering comes from an index or a separate sort step.

PostgreSQL uses its **planner/optimizer** to pick a plan from table statistics, indexes, predicates, cardinalities, configuration settings, and its cost model.

### 1.1. An Illustrative Plan Diagram

```text
Sort (ORDER BY total_amount DESC)
  └─ HashAggregate (GROUP BY region)
       └─ Hash Join (c.customer_id = o.customer_id)
            ├─ Seq Scan on orders
            │    Filter: (status = 'PAID')
            └─ Hash
                 └─ Seq Scan on customers
```

This is only **a diagram of one possible plan**, not a mandatory plan. Depending on data and indexes, PostgreSQL might pick `Index Scan`, `HashAggregate`, `GroupAggregate`, `Nested Loop`, `Merge Join`, or parallel nodes.

### 1.2. Reading Order of a Plan

Tree plans place the outermost node at the top, with child inputs indented below:

```text
Parent node
  └─ Child node
       └─ Leaf node reading table/index
```

To understand how rows are produced, trace **leaf nodes → parent nodes → final result**. To see what final ordering the query emits, inspect nodes **near the root**.

**Do not confuse the tree display order with a rigid sequential pipeline.** Nodes like hash join, sort, and aggregate may consume all or part of an input before emitting rows, while other nodes stream rows incrementally. The optimizer can also execute work in parallel.

## 2. Two Essential Commands: `EXPLAIN` and `EXPLAIN ANALYZE`

### 2.1. `EXPLAIN`: View the Estimated Plan

```sql
EXPLAIN
SELECT *
FROM orders
WHERE order_id = 123;
```

PostgreSQL outputs the **estimated plan** and cost/row estimates. For `SELECT`, plain `EXPLAIN` **does not run the full query to fetch data**, so it does not measure real execution time.

### 2.2. `EXPLAIN (ANALYZE, BUFFERS)`: Execute and Measure

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM orders
WHERE order_id = 123;
```

`ANALYZE` causes the query **to actually execute**, providing real metrics such as `actual time`, `rows`, and `loops`; `BUFFERS` reports block/buffer activity as tracked by PostgreSQL.

Do not read `EXPLAIN ANALYZE` as an absolute benchmark: timings are influenced by cache state, system load, run count, concurrency, and statistics freshness.

### 2.3. Special Warning for Write Statements

```sql
EXPLAIN (ANALYZE)
UPDATE orders SET status = 'PAID'
WHERE order_id = 123;
```

**This command actually executes the `UPDATE`**, not a simulation. With `INSERT`, `UPDATE`, `DELETE`, or `MERGE`, `EXPLAIN ANALYZE` can modify data.

When you need to measure a DML statement in a test environment, wrap it:

```sql
BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
UPDATE plan_lab_orders
SET amount = amount + 1
WHERE order_id = 123;

ROLLBACK;
```

`ROLLBACK` reverts normal transactional data changes in the example, yet does not undo **external side effects** such as HTTP calls/emails triggered by triggers or apps, and sequences obey their own rules. Avoid running DML measurements on production without evaluating impact.

### 2.4. Common Options

| Syntax | Meaning |
|---|---|
| `EXPLAIN SELECT ...` | Estimated plan |
| `EXPLAIN (ANALYZE) SELECT ...` | Executes and reports actual runtime metrics |
| `EXPLAIN (ANALYZE, BUFFERS)` | Adds supported buffer/I/O activity metrics |
| `EXPLAIN (VERBOSE)` | Adds column/expression detail and extra internal info |
| `EXPLAIN (COSTS OFF)` | Hides estimated costs to focus on plan structure |
| `EXPLAIN (FORMAT JSON)` | Returns machine-readable JSON for analysis tools |
| `EXPLAIN (SETTINGS)` | Shows planner settings differing from defaults |
| `EXPLAIN (ANALYZE, TIMING OFF)` | Executes really while skipping per-node timing overhead when instrumentation overhead is high |

**Field names and extra details can vary by PostgreSQL version**; read the plan produced by the exact environment you use.

## 3. A Practice Dataset Large Enough to Observe Plans

The plans below use **temporary** tables in PostgreSQL to avoid risking real data. A sizable row count gives the planner reason to consider varied scan and join methods.

### 3.1. Creating the Tables

```sql
CREATE TEMP TABLE plan_lab_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name TEXT NOT NULL,
    region TEXT NOT NULL,
    customer_tier TEXT NOT NULL
);

CREATE TEMP TABLE plan_lab_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES plan_lab_customers(customer_id),
    ordered_at TIMESTAMP NOT NULL,
    status TEXT NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0)
);
```

### 3.2. Generating Reproducible Data

```sql
INSERT INTO plan_lab_customers
    (customer_id, customer_name, region, customer_tier)
SELECT
    g,
    'Customer ' || g,
    CASE g % 4
        WHEN 0 THEN 'North'
        WHEN 1 THEN 'South'
        WHEN 2 THEN 'East'
        ELSE 'West'
    END,
    CASE WHEN g % 10 = 0 THEN 'VIP' ELSE 'STANDARD' END
FROM generate_series(1, 10000) AS s(g);

INSERT INTO plan_lab_orders
    (order_id, customer_id, ordered_at, status, amount)
SELECT
    g::bigint,
    (g % 10000) + 1,
    TIMESTAMP '2026-01-01 00:00:00'
        + (g % 365) * INTERVAL '1 day'
        + (g % 24) * INTERVAL '1 hour',
    CASE
        WHEN g % 10 < 7 THEN 'PAID'
        WHEN g % 10 < 9 THEN 'PENDING'
        ELSE 'CANCELLED'
    END,
    (100 + (g % 900))::numeric(12, 2)
FROM generate_series(1, 120000) AS s(g);
```

The dataset has **10,000 customers** and **120,000 orders**. `status` follows an illustrative distribution: roughly 70% `PAID`, 20% `PENDING`, 10% `CANCELLED`.

Timestamps span across 2026. This is synthetic data—**do not use it to infer real-world sales distributions**.

### 3.3. Adding Indexes

```sql
CREATE INDEX idx_plan_orders_customer_date
    ON plan_lab_orders (customer_id, ordered_at DESC);

CREATE INDEX idx_plan_orders_status_date
    ON plan_lab_orders (status, ordered_at DESC);

CREATE INDEX idx_plan_orders_date
    ON plan_lab_orders (ordered_at);

CREATE INDEX idx_plan_customers_region
    ON plan_lab_customers (region);
```

Both primary keys already create appropriate indexes per PostgreSQL mechanics; we add these indexes to illustrate access by customer, status, and timestamp.

### 3.4. Updating Statistics

```sql
ANALYZE plan_lab_customers;
ANALYZE plan_lab_orders;
```

`ANALYZE` equips the planner with up-to-date distribution and size statistics. PostgreSQL temporary tables are not auto-analyzed by background autovacuum workers from other sessions the way regular tables are; after bulk-loading temporary tables, run `ANALYZE` explicitly.

### 3.5. Verifying Logical Sizes

```sql
SELECT COUNT(*) AS customers_count
FROM plan_lab_customers;

SELECT COUNT(*) AS orders_count
FROM plan_lab_orders;

SELECT status, COUNT(*) AS orders_count
FROM plan_lab_orders
GROUP BY status
ORDER BY status;
```

These counts help you **understand the practice data**, rather than acting as a "content quality test". When running examples, PostgreSQL may pick different plans depending on version, configuration, and system state; that is normal and part of the learning process.

## 4. Reading a Plan Line: `cost`, `rows`, `width`

A hypothetical node might look like:

```text
Seq Scan on plan_lab_orders
  (cost=0.00..2400.00 rows=84000 width=32)
  Filter: (status = 'PAID'::text)
```

**These are illustrative numbers, not fixed actual output from the dataset.**

### 4.1. `cost=startup..total`

`cost=0.00..2400.00` is the **estimated cost in the planner's internal units**, not milliseconds.

- **Startup cost:** estimated work before the node can emit its first row.
- **Total cost:** estimated work for the node to emit **all** expected rows.

Nodes like `Sort` must read and sort inputs before emitting the first row, giving them a sizable startup cost. An `Index Scan` fetching one key usually has a tiny startup cost.

**Never read `cost=2400` as 2,400 ms**.

### 4.2. `rows`

`rows=84000` is the **number of rows the planner predicts this node will emit**, not the base table's raw row count. If the node has a `Filter`, the estimated row count is **after applying Filter**.

Estimates can be wrong due to:

- Stale statistics.
- Skewed distributions.
- Correlated columns assumed independent by the planner.
- Functions/expressions hard to estimate.
- Joins on unevenly distributed keys.

Row misestimation at one node can trigger poor JOIN, sort, or index decisions at parent nodes above it.

### 4.3. `width`

`width=32` is the **estimated average width of one output row**, in bytes. It influences memory estimates and data-transfer costs between nodes.

`SELECT *` produces much wider rows than:

```sql
SELECT order_id, customer_id
FROM plan_lab_orders;
```

Still, selecting fewer columns does not automatically guarantee an index-only scan; it also depends on whether an index covers those columns and MVCC visibility state.

## 5. Reading Actual Timing and Row Counts

With `EXPLAIN (ANALYZE)`, a plan may display:

```text
Index Scan using plan_lab_orders_pkey on plan_lab_orders
  (cost=0.42..8.44 rows=1 width=...)
  (actual time=0.025..0.027 rows=1 loops=1)
  Index Cond: (order_id = 123)
```

Numeric values here **are strictly illustrative**.

| Field | How to Read |
|---|---|
| `actual time=a..b` | Average actual time to emit the first row and complete the node per invocation, in ms |
| `rows=x` | Average actual rows emitted by the node per invocation, as reported by EXPLAIN |
| `loops=n` | How many times the node executed |
| `Planning Time` | Time spent planning |
| `Execution Time` | Total statement execution time measured by PostgreSQL |
| `Rows Removed by Filter` | Rows rejected by the node's filter, typically reported as per-loop average when multiple loops occur |

### 5.1. The `loops` Trap

Suppose the inner node of a nested loop reports:

```text
Index Scan ...
  (actual time=0.015..0.016 rows=1 loops=10000)
```

Do not think the node ran 0.016 ms **total**. It was invoked roughly **10,000 times**, averaging one row each time.

A rough estimate of total node work must multiply **per-loop time/cost × loops**, while avoiding mechanically adding parent and child times since parent times normally include child work.

### 5.2. Comparing `estimated rows` and `actual rows`

```text
Estimate: rows=100
Actual:   rows=100000 loops=1
```

A discrepancy of three orders of magnitude is a signal to investigate, because the planner may have chosen a nested loop or undersized hash memory for actual data volume.

Still, not every mismatch is a performance problem:

- Estimated `rows=1` vs. actual 2 rarely matters on tiny queries.
- A query stopped early by `LIMIT` may stop the node before emitting all rows.
- A node with `loops=1000` must compare rows **per loop** or properly totaled, never comparing a single `actual rows` blindly.

## 6. `Seq Scan`: Sequential Table Scan

**Sequential Scan** reads table data pages sequentially across the relation, checking predicates and emitting matching rows.

Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, amount
FROM plan_lab_orders
WHERE amount >= 100;
```

In our sample data, every `amount` is at least 100 and **no index exists on `amount`**. The plan may be:

```text
Seq Scan on plan_lab_orders
  Filter: (amount >= 100::numeric)
```

### 6.1. Why Is a Full Table Scan Not Always Bad?

If a query needs **most rows** in the table:

- Reading pages contiguously is very efficient.
- An index scan would probe huge numbers of index entries and revisit scattered heap pages.
- Index traversal + base-table lookups can cost more than a sequential scan.

Hence, `Seq Scan` is a **rational strategy** when fetching most of the table or when the table is tiny.

### 6.2. `Filter` in `Seq Scan`

```text
Seq Scan on plan_lab_orders
  Filter: (status = 'PAID'::text)
  Rows Removed by Filter: ...
```

`Filter` is the condition evaluated as the node scans rows. `Rows Removed by Filter` reveals the rejection ratio.

For example, with 120,000 rows, 84,000 `PAID`, and 36,000 non-`PAID`, a `Seq Scan` filtering `PAID` reads all 120,000 rows and discards roughly 36,000.

You cannot decide to add an index solely from discarded row counts. Weigh **selectivity ratio**, table size, required columns, result ordering, index write overhead, and query frequency.

### 6.3. `Parallel Seq Scan`

On sufficiently large tables when the planner picks parallelism, you may see:

```text
Gather
  └─ Parallel Seq Scan on big_table
       Filter: (...)
```

`Parallel Seq Scan` means multiple worker processes scan slices of the table in parallel. `Gather` collects their results. Seeing `Parallel` does not guarantee linear speedup with worker count; spawning overhead, tuple passing, synchronization, and I/O/CPU limits apply.

## 7. `Index Scan`: Accessing Data via Index

B-tree indexes fit many equality (`=`), range (`<`, `>`, `BETWEEN`), and key-order queries, depending on index structure and predicates.

Example fetching one order by primary key:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, ordered_at, status, amount
FROM plan_lab_orders
WHERE order_id = 123;
```

The plan will typically pick:

```text
Index Scan using plan_lab_orders_pkey on plan_lab_orders
  Index Cond: (order_id = 123)
```

### 7.1. `Index Cond` and `Filter` Differ

Example:

```sql
EXPLAIN
SELECT *
FROM plan_lab_orders
WHERE customer_id = 77
  AND amount > 800;
```

Because we have `(customer_id, ordered_at DESC)` without `amount`, one possible plan is:

```text
Index Scan using idx_plan_orders_customer_date
  Index Cond: (customer_id = 77)
  Filter: (amount > 800)
```

`Index Cond` indicates the condition used to **bound which index entries are scanned**; `Filter` is the extra condition checked on fetched rows.

If `customer_id=77` has only a dozen orders, filtering `amount` after the index lookup is very reasonable. If `customer_id=77` has millions of orders, evaluate a different index or query design.

### 7.2. `Index Scan` Usually Reads the Heap

Indexes do not necessarily hold every returned column. When the query requests `amount` while the index only holds `(customer_id, ordered_at)`, PostgreSQL uses the index to locate rows and reads row data from the **heap**.

That is why **an index scan is not automatically cheap**: many scattered lookups on the table can incur more I/O than one sequential scan.

### 7.3. An Eligible Index Might Still Be Skipped by the Planner

```sql
EXPLAIN
SELECT *
FROM plan_lab_orders
WHERE status = 'PAID';
```

Even with index `(status, ordered_at DESC)`, because `PAID` covers ~70% of the table, the planner **may** prefer a sequential scan.

**Having an index does not force the DBMS to use it.**

## 8. `Index Only Scan`: Reading Primarily from the Index

A query may request only columns already stored in the index:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, ordered_at
FROM plan_lab_orders
WHERE customer_id = 77
ORDER BY ordered_at DESC;
```

Index:

```sql
(customer_id, ordered_at DESC)
```

contains both requested columns. The planner may choose `Index Only Scan`.

### 8.1. Why Does "Only" Still Show `Heap Fetches`?

PostgreSQL uses **MVCC** and must confirm whether a row is visible to the query's snapshot. The visibility map tracks heap pages whose tuples are all visible under appropriate conditions.

Thus `Index Only Scan` can print:

```text
Index Only Scan ...
  Heap Fetches: 120
```

This means PostgreSQL still visited the heap several times to confirm visibility; `Index Only Scan` **does not guarantee `Heap Fetches = 0`**.

On newly populated temporary tables, visibility state may differ from properly vacuumed regular tables. This lesson does not require a fixed `Heap Fetches` value.

### 8.2. Covering Indexes and `INCLUDE`

PostgreSQL lets you attach read-only payload columns via `INCLUDE` on supported index types:

```sql
CREATE INDEX idx_plan_orders_customer_cover
    ON plan_lab_orders (customer_id)
    INCLUDE (amount, status);
```

With:

```sql
SELECT customer_id, amount, status
FROM plan_lab_orders
WHERE customer_id = 77;
```

the planner gains an index-only option when MVCC state and costs permit. `INCLUDE` does not make those added columns **sort/search keys** with the same role as index key columns. Larger indexes also increase write and maintenance costs.

### 8.3. Distinguishing Index Scan from Index Only Scan

| Property | `Index Scan` | `Index Only Scan` |
|---|---|---|
| Uses index structure for access | Yes | Yes |
| Needs heap for columns absent from index | Often yes | No, output columns are covered by index |
| May need heap for visibility checks | Possibly | Possibly, reported as `Heap Fetches` |
| Always faster than seq scan | No | No |
| Supports B-tree key ordering | Possibly | Possibly |

## 9. `Bitmap Index Scan` and `Bitmap Heap Scan`

When a filter matches **a moderate set of rows**, PostgreSQL can scan the index first to collect tuple locations into a bitmap, then visit the heap in physical page order.

Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, ordered_at, amount
FROM plan_lab_orders
WHERE ordered_at >= TIMESTAMP '2026-12-01'
  AND ordered_at <  TIMESTAMP '2027-01-01';
```

A possible plan:

```text
Bitmap Heap Scan on plan_lab_orders
  Recheck Cond: (ordered_at >= ... AND ordered_at < ...)
  └─ Bitmap Index Scan on idx_plan_orders_date
       Index Cond: (ordered_at >= ... AND ordered_at < ...)
```

### 9.1. Reading Bottom-Up

1. **`Bitmap Index Scan`**: gathers matching tuple locations from the index.
2. **`Bitmap Heap Scan`**: visits the corresponding heap pages, retrieves rows, and re-applies conditions if needed.
3. **Parent node**: feeds results to downstream aggregate/sort/join steps.

Bitmap scans reduce scattered random heap I/O compared to fetching tuple-by-tuple from an index. They excel in moderate-selectivity zones, though they are not universally optimal for every indexed query.

### 9.2. `Recheck Cond` and Lossy Bitmaps

Bitmap plans normally display `Recheck Cond`. A bitmap can track exact tuple offsets or degrade to **lossy** page-level tracking under memory limits.

When a bitmap goes lossy, PostgreSQL must recheck conditions across all tuples on those pages. You may see:

```text
Heap Blocks: exact=... lossy=...
Rows Removed by Index Recheck: ...
```

Do not assume seeing `Recheck Cond` means every row was re-checked. Inspect `exact/lossy` block counts and actual metrics when present.

### 9.3. `BitmapAnd` and `BitmapOr`

When multiple suitable indexes exist, the planner can combine bitmaps:

```text
Bitmap Heap Scan
  └─ BitmapAnd
       ├─ Bitmap Index Scan on idx_a
       └─ Bitmap Index Scan on idx_b
```

or:

```text
Bitmap Heap Scan
  └─ BitmapOr
       ├─ Bitmap Index Scan on idx_a
       └─ Bitmap Index Scan on idx_b
```

`BitmapAnd` corresponds to intersecting conditions; `BitmapOr` corresponds to unioning conditions when chosen by the optimizer. This **does not mean** every `AND` or `OR` uses bitmaps; it is simply one plan option.

## 10. Seeing How Far `Filter` Is Pushed

Compare two queries:

```sql
SELECT order_id, ordered_at
FROM plan_lab_orders
WHERE customer_id = 77
  AND ordered_at >= TIMESTAMP '2026-07-01';
```

```sql
SELECT order_id, ordered_at
FROM plan_lab_orders
WHERE EXTRACT(YEAR FROM ordered_at) = 2026;
```

With index `(customer_id, ordered_at DESC)`, the first has a **leading equality key** and a **range condition on the next key**, making both conditions natural candidates for `Index Cond`.

With `EXTRACT(YEAR FROM ordered_at)`, a regular B-tree index on `ordered_at` cannot easily bound a range directly because the predicate wraps **an expression around the column**.

### 10.1. Writing Half-Open Time Intervals

```sql
WHERE ordered_at >= TIMESTAMP '2026-01-01'
  AND ordered_at <  TIMESTAMP '2027-01-01'
```

is far easier for the planner to match to a range scan on `ordered_at` than:

```sql
WHERE EXTRACT(YEAR FROM ordered_at) = 2026
```

This is a **predicate-writing guideline**, not a promise the planner always picks the index. If the interval selects most of the table, sequential scan can still win.

### 10.2. Expression Indexes

If the application consistently filters by an exact expression:

```sql
CREATE INDEX idx_plan_orders_year
    ON plan_lab_orders ((EXTRACT(YEAR FROM ordered_at)));
```

PostgreSQL can consider the expression index when queries use the matching expression. Check expression immutability, data types, query frequency, and write costs.

With `TIMESTAMPTZ`, year-extraction expressions depending on session timezone may fail expression index immutability requirements unless time semantics are fixed. Do not copy this `TIMESTAMP` index blindly onto `TIMESTAMPTZ` without checking volatility.

## 11. Multi-Column Indexes: Key Order Matters

Sample index:

```sql
CREATE INDEX idx_plan_orders_customer_date
    ON plan_lab_orders (customer_id, ordered_at DESC);
```

It sorts first by `customer_id`, then within each customer by `ordered_at DESC`.

### 11.1. Query Matching the Leading Key

```sql
SELECT order_id, customer_id, ordered_at
FROM plan_lab_orders
WHERE customer_id = 77
ORDER BY ordered_at DESC
LIMIT 10;
```

Index `(customer_id, ordered_at DESC)` both isolates one customer and provides newest-first ordering, avoiding a separate `Sort` in appropriate plans.

### 11.2. Filtering Only by the Second Column

```sql
SELECT order_id, ordered_at
FROM plan_lab_orders
WHERE ordered_at >= TIMESTAMP '2026-12-01';
```

With `(customer_id, ordered_at DESC)`, December rows are scattered across many `customer_id` groups. The planner may prefer a **dedicated `ordered_at` index** or sequential scan. Never say "since `ordered_at` is inside the index, it works just like `INDEX(ordered_at)`".

Newer PostgreSQL versions can use optimizations like skip-scan under favorable conditions, so avoid absolute claims like "without the leading key, an index can never be used". Still, **column order remains a critical design choice**.

### 11.3. Designing Indexes Around Three Factors

When designing indexes for frequent queries, examine:

1. **Filter predicates**: equality vs. range, selectivity.
2. **JOINs**: which columns serve as lookup keys.
3. **ORDER BY / LIMIT**: can the index be read directly in the target order?

An index great for filtering may be poor for sorting. Adding single-column indexes for every column does not always replace a well-designed query-tailored composite index.

## 12. Identifying `Nested Loop Join`

`Nested Loop` joins rows by iterating through an **outer** input and probing matching rows from an **inner** input.

```text
Nested Loop
  ├─ Outer: fetch list of target customers
  └─ Inner: for each customer, find that customer's orders
```

Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    c.customer_id, c.region,
    o.order_id, o.amount
FROM plan_lab_customers AS c
JOIN plan_lab_orders AS o
    ON o.customer_id = c.customer_id
WHERE c.customer_id = 77
ORDER BY o.ordered_at DESC;
```

A likely plan:

```text
Nested Loop
  ├─ Index Scan using plan_lab_customers_pkey on plan_lab_customers c
  │    Index Cond: (customer_id = 77)
  └─ Index Scan using idx_plan_orders_customer_date on plan_lab_orders o
       Index Cond: (customer_id = c.customer_id)
```

**There is no guarantee** PostgreSQL always prints this exact tree; the planner can simplify steps or pick another strategy.

### 12.1. Why Can `Nested Loop` Be Very Fast?

When the outer input has **one or a few rows**, and the inner input has a fast key index, total lookups are tiny.

Example:

```text
1 customer → ~12 orders → returns 12 rows
```

A handful of index probes beats building a hash table over all customers and orders.

### 12.2. Why Can It Be Very Slow?

If the outer side emits **100,000 rows** and the inner side must scan repeatedly:

```text
Nested Loop
  ├─ Seq Scan on large_outer (100000 rows)
  └─ Seq Scan on large_inner (loops=100000)
```

cost explodes enormously. The inner node executes repeatedly for each outer row unless caching/optimization applies.

### 12.3. Signals to Check

- Is `loops` on the inner node huge?
- Does the inner side use `Index Scan`, `Index Only Scan`, `Memoize`, or `Seq Scan`?
- Are there many `Rows Removed by Join Filter`?
- Are outer `actual rows` far higher than estimated?
- Did outer filters shrink the input before joining?

**`Nested Loop` is not a bug in itself.** It is especially effective for keyed lookups with a small outer input.

## 13. Identifying `Hash Join`

`Hash Join` usually fits **equality joins** on two datasets when building a hash table and probing keys is economical.

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.region, COUNT(*) AS order_count
FROM plan_lab_orders AS o
JOIN plan_lab_customers AS c
    ON c.customer_id = o.customer_id
GROUP BY c.region;
```

A likely plan:

```text
HashAggregate
  Group Key: c.region
  └─ Hash Join
       Hash Cond: (o.customer_id = c.customer_id)
       ├─ Seq Scan on plan_lab_orders o
       └─ Hash
            └─ Seq Scan on plan_lab_customers c
```

### 13.1. How It Works

1. One side (selected as the **build side**) is read to construct an in-memory **hash table** on the join key.
2. The other side (*probe side*) is read, hashes each row's join key, and probes for matches.
3. Matched rows flow upward to downstream aggregates/sorts.

In this diagram, `Hash` above `customers` indicates the customers table is the build side. Another query might hash the opposite side.

### 13.2. When Is Hash Join Strong?

- Equality join conditions like `o.customer_id = c.customer_id`.
- Both inputs are large enough that repeated nested loop probes become unattractive.
- The build side fits in memory or processes cleanly in batches.
- Inputs do not need pre-sorting by join key.

### 13.3. `Buckets`, `Batches`, `Memory Usage`

In `EXPLAIN ANALYZE`, the `Hash` node may report:

```text
Buckets: 16384  Batches: 1  Memory Usage: 620kB
```

These are illustrative numbers. Splitting into **multiple batches** usually means the hash table exceeded its memory limit, triggering temp disk writes/reads and raising cost.

Do not conclude "Hash Join always wastes RAM and should be avoided": for large joins, it is often the fastest algorithm.

### 13.4. `Hash Cond` vs. `Join Filter`

```text
Hash Join
  Hash Cond: (o.customer_id = c.customer_id)
  Join Filter: (o.amount > 500)
```

`Hash Cond` matches keys via the hash table. `Join Filter` evaluates extra predicates on joined pairs. Depending on join type, moving predicates between `ON` and `WHERE` can alter semantics (especially with `LEFT JOIN`), not merely performance.

## 14. Identifying `Merge Join`

`Merge Join` joins inputs **already sorted by the join key**. It walks both ordered key streams in lockstep to match equal groups.

```text
Merge Join on customer_id
  ├─ Left input sorted by customer_id
  └─ Right input sorted by customer_id
```

An illustrative plan:

```text
Merge Join
  Merge Cond: (o.customer_id = c.customer_id)
  ├─ Index Scan using idx_plan_orders_customer_date on orders o
  └─ Index Scan using customers_pkey on customers c
```

Or if inputs are not yet sorted:

```text
Merge Join
  Merge Cond: (o.customer_id = c.customer_id)
  ├─ Sort
  │    Sort Key: o.customer_id
  │    └─ Seq Scan on orders o
  └─ Sort
       Sort Key: c.customer_id
       └─ Seq Scan on customers c
```

### 14.1. When Is Merge Join Helpful?

- Two large datasets that can be read in join-key order.
- Suitable indexes supply ordering, or sorting inputs beats other strategies.
- Downstream operators also benefit from the sorted output.

Never assume `Merge Join` is always faster than `Hash Join`; if huge inputs must spill sorts to disk, cost can be high.

### 14.2. `Merge Cond`

```text
Merge Cond: (o.customer_id = c.customer_id)
```

shows the join key aligning both streams. Distinguish it from residual `Join Filter` or child-node `Filter` predicates.

### 14.3. Observing a Merge Join Plan in Practice

In a **practice** session, you can temporarily discourage other join types to inspect a plan:

```sql
BEGIN;

SET LOCAL enable_hashjoin = off;
SET LOCAL enable_nestloop = off;

EXPLAIN
SELECT o.order_id, c.region
FROM plan_lab_orders AS o
JOIN plan_lab_customers AS c
    ON c.customer_id = o.customer_id
ORDER BY o.customer_id;

ROLLBACK;
```

`SET LOCAL` applies only within the current transaction. Disabling join types at the planner level is a **diagnostic/learning technique**, not a production tuning recommendation. PostgreSQL may still pick a "disabled" join if no other valid plan exists; these flags mainly inflate cost penalties rather than acting as absolute bans everywhere.

**A plan forced for study does not represent the database's natural optimal choice.**

## 15. Comparing the Three JOIN Algorithms

| Feature | `Nested Loop` | `Hash Join` | `Merge Join` |
|---|---|---|---|
| Core idea | For each outer row, look up matching inner rows | Build hash on one side, probe from the other | Walk two streams sorted by join key |
| Strongest when | Small outer, indexed inner | Equality join on sizable sets | Pre-sorted inputs or beneficial ordering |
| Plan signals | `Nested Loop` + inner `loops` | `Hash Join`, `Hash`, `Hash Cond` | `Merge Join`, `Merge Cond`, sorted inputs |
| Common risks | Inner executes far too many loops | Large hash build, multiple batches/temp I/O | Heavy sorting or unaligned index order |
| Requires index? | No, though inner index helps tremendously | No | No; indexes can avoid sorts |
| Requires sort? | No | No | Both inputs must provide key order via index or sort |

### 15.1. Do Not Pick a JOIN Solely by Raw Table Row Counts

Customers has 10,000 rows and orders has 120,000 rows. Yet with `WHERE c.customer_id=77`, the outer customer input shrinks to **one row**, making an indexed nested loop ideal.

If aggregating **all orders by region**, all customers and orders must be processed, favoring hash join.

**Data shape after `WHERE`** is what matters, not just raw table sizes.

### 15.2. Bad JOIN Conditions Can Explode Row Counts

```sql
SELECT o.order_id, c.region
FROM plan_lab_orders AS o
JOIN plan_lab_customers AS c
    ON c.region = 'North';
```

This does not join on `customer_id`. Every order pairs with **every North customer**, causing massive row multiplication. The plan might show nested loop, materialize, or other nodes; the core bug is **wrong join logic**, not the join algorithm.

When `actual rows` explodes after a join, check **grain and join keys** before adding indexes.

## 16. `Sort`: Establishing Order When Inputs Are Unsorted

Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, amount
FROM plan_lab_orders
ORDER BY amount DESC
LIMIT 20;
```

Our initial dataset has **no index sorted by `amount`**. A likely plan:

```text
Limit
  └─ Sort
       Sort Key: amount DESC
       Sort Method: top-N heapsort  Memory: ...
       └─ Seq Scan on plan_lab_orders
```

### 16.1. `Sort Key`

```text
Sort Key: amount DESC
```

shows the columns/expressions and directions the node must sort by.

In a plan with multiple `Sort` nodes, not every sort serves the final `ORDER BY`. Sorts can feed:

- `Merge Join`.
- `GroupAggregate`.
- `Unique`/`DISTINCT`.
- Certain `WindowAgg` nodes.
- The query's final `ORDER BY` and `LIMIT`.

Inspect the **parent node** to understand why a sort exists.

### 16.2. `Sort Method`

Common methods reported by PostgreSQL:

| Sort Method | Reading Hint |
|---|---|
| `quicksort` | In-memory sort using quicksort |
| `top-N heapsort` | Tracks top N candidates; commonly appears with `ORDER BY ... LIMIT` |
| `external merge` | Sorting spilled to **temporary disk files** after exceeding memory budget |

Never read `top-N heapsort` as "reads only N source rows". It may still **inspect huge numbers of rows** to identify the top N.

### 16.3. `Memory` and `Disk`

```text
Sort Method: quicksort  Memory: 1200kB
```

reports memory consumed by the sort. If you see:

```text
Sort Method: external merge  Disk: 24576kB
```

temporary disk files were used. This signals checking `work_mem`, sorted input size, ordering indexes, and filter predicates.

**Never raise `work_mem` without limits**: multiple sorts/hashes run concurrently across nodes, connections, and parallel workers, multiplying total RAM usage.

## 17. `ORDER BY` Can Be Satisfied Directly by an Index

Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at
FROM plan_lab_orders
WHERE customer_id = 77
ORDER BY ordered_at DESC
LIMIT 5;
```

With index `(customer_id, ordered_at DESC)`, PostgreSQL can traverse entries in exact order:

```text
Limit
  └─ Index Scan using idx_plan_orders_customer_date
       Index Cond: (customer_id = 77)
```

Here, **no `Sort` is needed** because the scan path already supplies the desired order.

### 17.1. Multi-Column `ORDER BY`

A B-tree index `(customer_id, ordered_at DESC)` is ordered:

```text
customer_id ascending
  └── ordered_at descending within each customer
```

Thus, these two queries can exploit that order differently:

```sql
WHERE customer_id = 77
ORDER BY ordered_at DESC
```

```sql
ORDER BY customer_id, ordered_at DESC
```

Conversely:

```sql
ORDER BY amount DESC, customer_id
```

does not match the customer/date index order and will likely require a sort.

### 17.2. Order Is Never Guaranteed Without `ORDER BY`

Even if a plan happens to use an index and output rows "look sorted", the query:

```sql
SELECT order_id, ordered_at
FROM plan_lab_orders
WHERE customer_id = 77;
```

**has no ordering contract**. If the planner switches to bitmap/seq scan or data shifts, row order can change.

To guarantee newest-first results, write **`ORDER BY ordered_at DESC`**; if deterministic tie-breaking on identical timestamps is needed, add a unique tie-breaker like `order_id DESC`.

## 18. `Incremental Sort`

Sometimes input is already **sorted on a prefix** of the required keys. PostgreSQL can leverage that prefix order and sort only within each prefix group.

Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, amount, order_id
FROM plan_lab_orders
ORDER BY customer_id, amount DESC, order_id
LIMIT 100;
```

Index `(customer_id, ordered_at DESC)` provides **order by `customer_id`** but not by `amount DESC`. In a fitting plan, PostgreSQL can pick:

```text
Incremental Sort
  Sort Key: customer_id, amount DESC, order_id
  Presorted Key: customer_id
  └─ Index Scan using idx_plan_orders_customer_date
```

Instead of sorting all 120,000 rows in one monolithic block, incremental sort sorts smaller groups per `customer_id`.

### 18.1. Read `Presorted Key`

`Presorted Key: customer_id` shows the prefix order **already supplied by the child node**. `Sort Key` remains the full requested output order.

This helps when prefix groups are small and input ordering is genuinely useful. It does not always beat regular `Sort`; the planner weighs estimated costs.

### 18.2. Why Can a `LIMIT` Query Still Be Slow?

If the planner expects to quickly gather 100 ordered rows yet actually has to read/sort many groups, gains shrink. When encountering unexpected latency, check:

- Row counts flowing through the child node.
- Estimated group counts and group sizes.
- `Full-sort Groups` / `Pre-sorted Groups` when reported by your version.
- Whether an index matching **the full ORDER BY key** makes sense.

Do not reject incremental sort purely because "Sort is bad"; measure real data.

## 19. `LIMIT`: Which Nodes Actually Save Work?

Two queries both have `LIMIT 10`, with very different characteristics:

**A. Fetch top 10 newest orders for one customer from an index**

```sql
SELECT order_id, ordered_at
FROM plan_lab_orders
WHERE customer_id = 77
ORDER BY ordered_at DESC
LIMIT 10;
```

The planner can read a slice of the index and **stop after 10 rows**, provided no blocking node consumes the entire input.

**B. Fetch top 10 orders by highest amount without an amount index**

```sql
SELECT order_id, amount
FROM plan_lab_orders
ORDER BY amount DESC
LIMIT 10;
```

With seq scan + top-N heapsort, the engine must still **read every candidate row** to determine the 10 largest values.

### 19.1. Key Lesson

`LIMIT` only caps **returned rows**, not necessarily **rows read**.

### 19.2. Deep Offsets Also Have Cost

```sql
SELECT order_id, ordered_at
FROM plan_lab_orders
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20 OFFSET 100000;
```

To skip the first 100,000 rows, the engine still walks or counts past them. For deep pagination, consider **keyset pagination** using a deterministic sort key:

```sql
SELECT order_id, ordered_at
FROM plan_lab_orders
WHERE ordered_at < :last_seen_time
   OR (ordered_at = :last_seen_time AND order_id < :last_seen_id)
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20;
```

This example assumes bind parameters and **descending order** on `(ordered_at, order_id)`; for optimal index utilization, the index should match both keys, and the predicate can be expressed concisely via row-value comparison where appropriate.

## 20. `Gather` and `Gather Merge`: Reading Parallel Plans

PostgreSQL can parallelize parts of a plan:

```text
Gather
  Workers Planned: 2
  Workers Launched: 2
  └─ Parallel Seq Scan on large_table
```

`Gather` collects rows from workers and the leader. **Row order is not preserved merely because workers process slices**.

If the plan must gather results **sorted by key** from multiple workers:

```text
Gather Merge
  └─ Sort
       └─ Parallel Seq Scan
```

`Gather Merge` merges multiple **already-sorted** streams to preserve order. This is a key distinction when reading parallel plans with `ORDER BY`.

### 20.1. Worker Statistics

`EXPLAIN ANALYZE` can show planned/launched worker counts and per-worker statistics. If `Workers Planned=4` yet fewer actually launch, system resource pressure may constrain execution and alter actual runtime behavior relative to estimates.

### 20.2. Parallelism Will Not Rescue Broken Join Logic

If a join triggers an unintended Cartesian product or misses a join key, adding workers only processes **wrong** data faster or burns more resources. Verify logical row counts before tuning parallelism.

## 21. `HashAggregate`, `GroupAggregate`, `WindowAgg` in Sorting Contexts

This lesson focuses on scans, JOINs, and sorts, yet you must recognize **intermediate nodes** that impose ordering or memory demands.

### 21.1. HashAggregate

```sql
EXPLAIN
SELECT customer_id, SUM(amount)
FROM plan_lab_orders
GROUP BY customer_id;
```

A likely plan:

```text
HashAggregate
  Group Key: customer_id
  └─ Seq Scan on plan_lab_orders
```

Hash aggregation groups rows using a hash table and generally **does not guarantee output sorted by `customer_id`**.

### 21.2. GroupAggregate

Another option:

```text
GroupAggregate
  Group Key: customer_id
  └─ Sort
       Sort Key: customer_id
       └─ Seq Scan on plan_lab_orders
```

or reading pre-sorted input from an index. `GroupAggregate` consumes a suitably sorted stream to compute group aggregates. Seeing a `Sort` under `GroupAggregate` does not mean the SQL query had a top-level `ORDER BY`.

### 21.3. WindowAgg

```sql
EXPLAIN
SELECT
    order_id,
    customer_id,
    amount,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC, order_id
    ) AS rn
FROM plan_lab_orders;
```

`WindowAgg` requires input sorted by partition and window order keys; hence it frequently appears with `Sort`/`Incremental Sort` or an aligned index scan.

**Reading tip:** When you spot `Sort`, check its **parent node** and **Sort Key** before assuming "it's slow because of the final ORDER BY".

## 22. `Memoize`, `Materialize`, and JOIN Helper Nodes

In real plans, you may see helper nodes between `Nested Loop` and its data source.

### 22.1. Memoize

`Memoize` caches inner lookup results by **parameterized key**, helpful when many outer rows share repeated keys and a nested loop would probe the same inner slice repeatedly.

```text
Nested Loop
  ├─ Seq Scan on orders o
  └─ Memoize
       Cache Key: o.customer_id
       └─ Index Scan on customers c
            Index Cond: (customer_id = o.customer_id)
```

In `EXPLAIN ANALYZE`, you may see `Hits`, `Misses`, `Evictions`, `Overflows`, and `Memory Usage` where supported. `Memoize` can keep nested loop fast even with a large outer input **if keys repeat heavily**.

Do not equate "nested loop with 120,000 loops" with "120,000 physical reads of the customers table" if Memoize has a high cache hit rate.

### 22.2. Materialize

`Materialize` buffers a child node's output in memory/disk for reuse, especially when rescanned repeatedly from above. It is an **execution plan node**, not a `MATERIALIZED VIEW`.

```text
Nested Loop
  ├─ ...
  └─ Materialize
       └─ Seq Scan on small_table
```

Still inspect rows, loops, and memory/disk if reported; a small materialize node can beat rescanning a table repeatedly.

## 23. `Buffers`: Observing Data Reads

With:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...
FROM plan_lab_orders
WHERE order_id = 123;
```

you may see:

```text
Buffers: shared hit=5 read=1
```

or on **temporary tables**:

```text
Buffers: local hit=... read=...
```

These are **formatting examples**, not fixed counts.

### 23.1. Shared, Local, and Temp

| Category | General Meaning |
|---|---|
| `shared` | Buffers for shared database relations |
| `local` | Buffers for session-local temporary relations, like our `TEMP` tables |
| `temp` | Temporary blocks used by execution operators such as sort/hash spills |

**Careful:** "local buffers" from a **`TEMP` table** are not the same as "temp disk blocks" from a **sort/hash spill**.

### 23.2. `hit`, `read`, `dirtied`, `written`

- `hit`: block found already in the buffer pool.
- `read`: block read into the buffer pool from storage; do not equate every read to a physical disk seek because of OS page cache.
- `dirtied`: block modified in buffers.
- `written`: block written per reporting rules.

A node's reported buffer counts normally **include** its child nodes' activity in PostgreSQL, so never sum buffer numbers across parent and child nodes.

### 23.3. Caching Can Make Two Runs Differ

The first run reads many blocks; the second finds them already in buffers or OS cache:

```text
Run 1: many reads, higher time
Run 2: many hits, lower time
```

Never conclude "adding the index made it 10x faster" if comparing an uncontrolled cold-cache run against a warm-cache run.

## 24. Six-Step Guide to Reading a Plan

When faced with a long plan, walk through it in order:

**Step 1 — Confirm SQL and goal.** Does the query want one ID or 80% of the table? Which `ORDER BY`, `LIMIT`, `GROUP BY`, `JOIN` clauses exist?

**Step 2 — Locate leaf scan nodes.** Where do `Seq Scan`, `Index Scan`, `Index Only Scan`, or `Bitmap Index Scan`/`Bitmap Heap Scan` appear?

**Step 3 — Inspect predicates.** Do `Index Cond`, `Filter`, `Hash Cond`, `Merge Cond`, and `Join Filter` match SQL keys and conditions?

**Step 4 — Follow row flow.** Where do estimated and actual rows shrink or grow? Did a join multiply rows, and did aggregates collapse as expected?

**Step 5 — Spot sorts/hashes and memory.** Are there `Sort`, `Incremental Sort`, `Hash`, `HashAggregate`, temp disk spills, or multiple batches?

**Step 6 — Check timing, loops, and buffers.** Which node does the most work? Is the cause data volume, missing indexes, SQL logic, stale stats, or contention?

Diagram example:

```text
Sort  [Sort Key: total DESC]
  └─ HashAggregate [rows: 4 groups]
       └─ Hash Join [rows: 120000 orders]
            ├─ Seq Scan orders [120000 input]
            └─ Hash
                 └─ Seq Scan customers [10000 input]

Read direction:
customers/orders → Hash Join → HashAggregate → Sort → output
```

Numbers illustrate scale only, not guaranteed runtime output.

## 25. Case Study 1: Looking Up a Single Order

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, status, amount
FROM plan_lab_orders
WHERE order_id = 34567;
```

### 25.1. What to Expect When Reading

- `WHERE order_id=34567` looks up **one primary key**.
- `plan_lab_orders_pkey` fits directly.
- The plan usually picks `Index Scan` when cost is sensible.
- On unusually tiny tables or unusual environments, another plan may still appear.

**Do not add a new index just because an expected node didn't appear.** First check statistics, configuration, existing indexes, and data size.

### 25.2. When `actual rows=0`

A query can still use an index efficiently even when no matching ID exists. `actual rows=0` does not mean the planner failed; it can simply mean **the key does not exist**.

## 26. Case Study 2: Date-Range Filtering

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at, amount
FROM plan_lab_orders
WHERE ordered_at >= TIMESTAMP '2026-12-25'
  AND ordered_at <  TIMESTAMP '2027-01-01';
```

### 26.1. Plans That Might Appear

- `Index Scan` on `idx_plan_orders_date`.
- `Bitmap Index Scan` + `Bitmap Heap Scan`.
- `Seq Scan` if the planner expects a large fraction of rows or index cost is unfavorable.

There is no rigid rule that "date filters always use an index".

### 26.2. Why Use a Half-Open Interval?

The condition:

```sql
ordered_at >= TIMESTAMP '2026-12-25'
AND ordered_at < TIMESTAMP '2027-01-01'
```

covers every instant from midnight Dec 25 through the end of Dec 31 down to any sub-second fraction, fitting date-range queries cleanly.

## 27. Case Study 3: Joining One Customer vs. Joining All Customers

**Single-customer query:**

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.customer_id, c.region, o.order_id, o.amount
FROM plan_lab_customers AS c
JOIN plan_lab_orders AS o
  ON o.customer_id = c.customer_id
WHERE c.customer_id = 77;
```

**All-customers query:**

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.region, COUNT(*) AS order_count
FROM plan_lab_customers AS c
JOIN plan_lab_orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.region;
```

### 27.1. What to Explain

The first query needs only one customer and their orders. Index lookups paired with nested loop work very well.

The second query reads nearly all orders and customers; hash join and aggregation are natural choices.

This demonstrates that **the exact same JOIN relation can yield completely different plans when predicates change**.

### 27.2. What If the Plan Differs from Your Prediction?

Read `actual rows`, `loops`, and buffers. The goal is not forcing PostgreSQL to pick a specific node, but understanding why the chosen path is effective or ineffective on current data.

## 28. Case Study 4: Index-Backed Top-N vs. Sort-Backed Top-N

**A. Top-N by date for one customer:**

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at
FROM plan_lab_orders
WHERE customer_id = 77
ORDER BY ordered_at DESC
LIMIT 5;
```

**B. Top-N by amount across all orders:**

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, amount
FROM plan_lab_orders
ORDER BY amount DESC, order_id DESC
LIMIT 5;
```

### 28.1. Expected Difference

For A, `(customer_id, ordered_at DESC)` can supply order directly; there may be **no Sort**.

For B, no matching index on `(amount DESC, order_id DESC)` exists initially; the planner will likely choose **seq scan + top-N heapsort**.

**Note:** B includes the tie-breaker `order_id DESC` so ties on `amount` yield deterministic top-N results; in A, if multiple orders share the same `ordered_at`, tied top-5 results could vary. Add `order_id DESC` and consider a matching index when determinism is needed.

## 29. Case Study 5: Changing Indexes to Compare Plans

On the **temporary lesson dataset**, you can try adding an index:

```sql
CREATE INDEX idx_plan_orders_amount_order
    ON plan_lab_orders (amount DESC, order_id DESC);

ANALYZE plan_lab_orders;
```

Then re-run:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, amount
FROM plan_lab_orders
ORDER BY amount DESC, order_id DESC
LIMIT 5;
```

The planner can now walk the index in order, avoiding sorting all candidate rows.

### 29.1. Why Not Index Every `ORDER BY`?

Indexes carry costs:

- Storage footprint.
- Added overhead on `INSERT`, `UPDATE`, `DELETE`.
- Higher maintenance, vacuum, and index-rebuild time.
- Little value when filters are broad or queries fetch many non-indexed columns.

An index is justified by **real workload volume** and end-to-end cost, not merely turning a `Sort` into an `Index Scan` in one example.

### 29.2. Avoid Comparing Two Queries in Different Environments

When comparing plans before/after an index, verify:

- Same SQL and parameters.
- Same data size and distribution.
- Freshly updated statistics.
- Comparable system load and cache state.
- Observations made on the exact same session/schema.

Do not obsess over pinning down one fixed speedup percentage; the goal is **understanding how plan structure changed and why**.

## 30. When Plans Misestimate: Statistics and Correlation

The planner does not know everything about your data. It relies on statistics like value distributions, distinct counts, and selectivity estimates.

### 30.1. Signs of Stale Statistics

Suppose an app bulk-loads millions of `PAID` orders without updating statistics. The planner may still assume old `PAID` ratios or old table sizes and pick a poor strategy.

```sql
ANALYZE plan_lab_orders;
```

refreshes statistics for the lesson's temporary table. In production, autovacuum/autoanalyze handles most regular tables automatically, though heavy ETL loads or special cases may warrant monitoring and tuning.

### 30.2. Correlated Columns

In real systems:

```text
status = 'PAID'
region = 'North'
```

are not necessarily independent. If 95% of North orders are PAID while only 50% of South orders are PAID, an independence model will mispredict row counts after `WHERE`.

PostgreSQL supports **extended statistics** across columns within a single table where appropriate. For example, on `status` and `customer_id`:

```sql
CREATE STATISTICS st_plan_orders_status_customer
    (dependencies, ndistinct, mcv)
ON status, customer_id
FROM plan_lab_orders;

ANALYZE plan_lab_orders;
```

This illustrates an extended statistics mechanism; it does not guarantee the planner uses every statistic for every predicate, and notably **does not solve correlations across separate tables**.

### 30.3. Estimation Also Depends on Parameters

With prepared statements, the planner may pick a **custom plan** for specific parameter values or a reusable **generic plan**. If a column is heavily skewed, the same SQL with different parameters may need different strategies.

Never treat one `EXPLAIN` on a convenient ID value as representing every parameter in production.

## 31. When a JOIN Returns Too Many Rows: Check Cardinality First

A syntactically valid join can cause a data explosion:

```sql
SELECT COUNT(*)
FROM plan_lab_orders AS o
JOIN plan_lab_customers AS c
    ON o.customer_id = c.customer_id;
```

With our sample data and valid FKs, each order matches one customer, producing **120,000 rows**.

Yet if you accidentally joined on `region` when both tables carried a region column, each order would match thousands of customers in that region. That is a completely different bug.

### 31.1. Plan Signals

```text
Hash Join ... actual rows=30000000
  ├─ Seq Scan ... rows=120000
  └─ ...
```

If you expected one row per order and post-join actual rows hit tens of millions, suspect **join keys or grain** first.

### 31.2. Never Use `DISTINCT` to Hide JOIN Bugs

```sql
SELECT DISTINCT o.order_id, ...
```

might collapse duplicated rows, yet:

- Incurs extra `HashAggregate` or `Sort`/`Unique` overhead.
- Does not fix `SUM(amount)` if amounts were already multiplied before deduplication.
- Can accidentally drop legitimately distinct rows sharing the selected columns.

Fix **key relationships and grain** first before using `DISTINCT` intentionally.

## 32. Semi Join, Anti Join, and `EXISTS`

When you only need to check **whether related records exist**, `EXISTS` expresses intent better than joining and applying `DISTINCT`.

```sql
EXPLAIN
SELECT c.customer_id
FROM plan_lab_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM plan_lab_orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

The planner may display:

```text
Hash Semi Join
```

or:

```text
Nested Loop Semi Join
```

Depending on data, the system picks the appropriate variant.

### 32.1. Semi Join

A customer only needs **at least one PAID order** to qualify; returning one row per order is unnecessary. This avoids multiplying customer rows.

### 32.2. Anti Join

```sql
EXPLAIN
SELECT c.customer_id
FROM plan_lab_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM plan_lab_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

The planner may pick `Hash Anti Join`, `Nested Loop Anti Join`, etc., to find customers **with zero orders**.

Never equate `NOT EXISTS` with `NOT IN` universally, because any `NULL` on the right-hand side makes `NOT IN` behave differently under SQL three-valued logic.

## 33. Do Not Confuse Performance Signals with Semantic Bugs

Some common claims:

| Claim | Accurate Understanding |
|---|---|
| "Seq Scan means an index is missing" | Seq Scan can be optimal when reading most of a table or on small tables |
| "Having an index means every query on that column uses it" | Planner decides by cost; column order, selectivity, and returned columns all matter |
| "Index Only Scan never reads the heap" | PostgreSQL may still incur `Heap Fetches` for visibility checks |
| "Bitmap Scan is basically Seq Scan" | Bitmap uses indexes to collect locations, then reads only matching heap pages |
| "Nested Loop is always slow" | Great for small outer + fast inner lookup; inspect `loops` |
| "Hash Join doesn't use an index so it's bad" | Can be optimal for large equality joins |
| "Merge Join always needs two Sort nodes" | Ordering can come from indexes or upstream ordered nodes |
| "Seeing Sort means the query had a final ORDER BY" | Sort can serve merge joins, grouping, windowing, or distinct |
| "LIMIT 10 reads only 10 rows" | Top-N often must scan many source rows |
| "Cost is milliseconds" | It is a planner cost-model unit, not wall-clock time |
| "Actual rows is the total across all loops" | For multi-loop nodes, EXPLAIN reports per-loop average |
| "Buffers read equals guaranteed physical disk reads" | Pages can be served from OS cache; not 1-to-1 physical disk I/O |
| "Sort Method external merge means invalid SQL" | The query is valid, though sorting spilled to temporary disk files |
| "`EXPLAIN ANALYZE UPDATE` only previews" | It executes the real write command |
| "A good plan today stays good forever" | Data distribution, statistics, and parameters change |
| "No View node means the view wasn't executed" | The planner inlines view definitions into the plan tree |
| "A join returning huge row counts means a bad optimizer" | Check join keys and business logic first |

## 34. Workflow for Investigating a Slow Query

When a reporting query degrades from 200 ms to 12 seconds, follow this workflow:

### Step 1 — Define the Situation

Record:

- Exact SQL and real parameters (with sensitive values redacted).
- Expected returned row count.
- Environment, DBMS version, relevant configuration.
- Time of occurrence, system load, data size.

### Step 2 — Capture the Plan

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT ...
FROM ...
WHERE ...;
```

Use `ANALYZE` only when live execution is acceptable; for DML, apply proper safety controls.

### Step 3 — Find Where Data Volume Expands

Trace from leaf nodes:

```text
Scan → Filter → Join → Aggregate → Sort → Limit
```

Which node has unexpectedly high `actual rows`? Did a JOIN explode rows? Is a filter applied too late, discarding huge volumes?

### Step 4 — Compare Estimates vs. Actuals

Do `estimated rows` and `actual rows` diverge sharply? If so, investigate statistics, column correlations, complex predicates, and generic/custom plans.

### Step 5 — Inspect Access Paths

- Is a PK lookup scanning the entire table?
- Is a range filter wrapping a column in a function, blocking direct index use?
- Is an index scan reading too many heap pages?
- Would an ordered index eliminate a sort?

### Step 6 — Inspect JOINs

- Does a nested loop inner node have huge `loops`?
- Does a hash join have multiple `Batches` and temp disk spills?
- Does a merge join sort huge inputs?
- Does a join filter discard large numbers of pairs?

### Step 7 — Inspect SORT / Memory / I/O

- `Sort Method: external merge`?
- High `Disk` / `temp read/write`?
- Is `Sort` serving `ORDER BY` or another operator?
- Can rows be filtered earlier or pre-ordered via index?

### Step 8 — Pick One Justified Change

Examples:

- Add/adjust an index **tailored to critical queries**.
- Rewrite `WHERE` time intervals.
- Fix wrong join keys.
- Pre-aggregate before one-to-many joins.
- Update statistics.
- Reduce returned columns or rows before sorting.
- Adjust configuration after evaluating total resource impact.

### Step 9 — Re-Verify on the Same Data and Document

Do not measure just once. Compare plan structure and runtime metrics under equivalent conditions, while verifying **SQL results remain business-accurate**.

## 35. Practice Exercises

Exercises below use `plan_lab_customers`, `plan_lab_orders`, and the indexes from Section 3. The goal is **identifying and explaining**, not forcing PostgreSQL to emit one exact node. When an exercise gives a **hypothetical plan snippet**, analyze that snippet. When running real SQL, plans may vary by statistics and environment.

### Exercise 1 — Reading a Simple Tree

Read the plan:

```text
Aggregate
  └─ Seq Scan on orders
       Filter: (status = 'PAID')
```

Which node reads data? Which node aggregates? Is this necessarily a bad plan?

### Exercise 2 — Seq Scan or Index Scan?

Two queries:

```sql
SELECT * FROM plan_lab_orders WHERE order_id = 123;
SELECT * FROM plan_lab_orders WHERE amount >= 100;
```

On the lesson dataset, which query suits primary-key index access and which suits scanning most of the table? Why?

### Exercise 3 — `Index Cond` and `Filter`

Explain:

```text
Index Scan using idx_plan_orders_customer_date
  Index Cond: (customer_id = 77)
  Filter: (amount > 800)
```

Which condition narrows the index lookup, and which is checked afterward?

### Exercise 4 — Index Only and Heap Fetches

A plan displays:

```text
Index Only Scan ...
  Heap Fetches: 250
```

Is this contradictory? Why does `Index Only Scan` still visit the heap in PostgreSQL?

### Exercise 5 — Bitmap

State the execution order of:

```text
Bitmap Heap Scan
  Recheck Cond: (ordered_at >= ...)
  └─ Bitmap Index Scan
       Index Cond: (ordered_at >= ...)
```

How does it differ from a regular tuple-by-tuple index scan?

### Exercise 6 — Indexed Yet Unused

PostgreSQL picks `Seq Scan` for `WHERE status='PAID'` despite index `(status, ordered_at DESC)`. The sample data has ~70% `PAID` orders. Explain why that choice can be sensible.

### Exercise 7 — Multi-Column Index

With index `(customer_id, ordered_at DESC)`, which query exploits the index more easily?

```sql
WHERE customer_id = 77
ORDER BY ordered_at DESC
LIMIT 10
```

vs.:

```sql
WHERE ordered_at >= TIMESTAMP '2026-12-01'
ORDER BY ordered_at DESC
```

Why does index key order matter?

### Exercise 8 — Function on Timestamp Column

Compare:

```sql
WHERE EXTRACT(YEAR FROM ordered_at) = 2026
```

with:

```sql
WHERE ordered_at >= TIMESTAMP '2026-01-01'
  AND ordered_at < TIMESTAMP '2027-01-01'
```

Which form can leverage a standard B-tree index on `ordered_at` as a range scan?

### Exercise 9 — Nested Loop

Hypothetical:

```text
Nested Loop
  ├─ Index Scan on customers (rows=1)
  └─ Index Scan on orders (actual rows=12 loops=1)
```

Under what scenario is this an effective plan?

### Exercise 10 — Nested Loop with Many Loops

Hypothetical:

```text
Nested Loop
  ├─ Seq Scan on outer_table (actual rows=100000 loops=1)
  └─ Seq Scan on inner_table (actual rows=1 loops=100000)
```

Identify the risk signals and how to investigate.

### Exercise 11 — Hash Join

Read:

```text
Hash Join
  Hash Cond: (o.customer_id = c.customer_id)
  ├─ Seq Scan on orders o
  └─ Hash
       └─ Seq Scan on customers c
```

Which input builds the hash table in this diagram? Which condition is the hash key?

### Exercise 12 — Hash Batches

A `Hash` node reports `Batches: 16` with temp I/O. What does that suggest? Should you immediately raise `work_mem` server-wide?

### Exercise 13 — Merge Join

Why does `Merge Join` require key-ordered inputs? Where can that ordering come from?

### Exercise 14 — Which JOIN Type?

One query fetches one customer by PK and retrieves their orders. Another aggregates all orders across all customers. Which join type typically fits each case, and why can't you guarantee one from description alone?

### Exercise 15 — Sort

Read:

```text
Sort
  Sort Key: amount DESC
  Sort Method: external merge  Disk: 20480kB
  └─ Seq Scan on orders
```

Did the sort run solely in memory or use temporary disk files? What optimization options exist?

### Exercise 16 — Top-N

```text
Limit
  └─ Sort
       Sort Method: top-N heapsort
       └─ Seq Scan on orders
```

Why doesn't `LIMIT 10` prove only 10 rows were read?

### Exercise 17 — Index-Ordered Sort

With index `(customer_id, ordered_at DESC)`, why can `ORDER BY ordered_at DESC LIMIT 5` for one `customer_id` skip `Sort`?

### Exercise 18 — Incremental Sort

Plan shows:

```text
Incremental Sort
  Sort Key: customer_id, amount DESC
  Presorted Key: customer_id
```

Explain `Presorted Key` and how it differs from a full sort.

### Exercise 19 — Cost

Suppose a plan says `cost=0.42..8.44 rows=1 width=48`. Can `8.44` be read as 8.44 ms? What do `rows` and `width` mean?

### Exercise 20 — Actual Rows and Loops

A node reports:

```text
actual time=0.02..0.04 rows=2 loops=5000
```

Approximately how many total rows were emitted? Why can't you say the node took only 0.04 ms total?

### Exercise 21 — Buffers

Explain the differences among `shared hit`, `shared read`, `local hit`, and `temp read`. Which buffer category primarily applies to our lesson's `TEMP` tables?

### Exercise 22 — Large Row Estimate Mismatch

Planner estimated `rows=50`, actual `rows=500000`. List at least four causes and steps to check before forcing a join algorithm.

### Exercise 23 — Cardinality After JOIN

A query is expected to return one row per order, yet the plan shows row counts jumping 100x after a join. Besides indexes, what should you check first?

### Exercise 24 — `EXPLAIN ANALYZE` on DML

Why is running `EXPLAIN (ANALYZE)` on `DELETE` dangerous in production? Describe safe testing practices in an authorized environment.

### Exercise 25 — Semi Join

You only want customers **who have at least one PAID order**, not every individual order. What logical advantage does `EXISTS`/semi join offer over joining then `DISTINCT`?

### Exercise 26 — Parallel

Distinguish `Gather` and `Gather Merge`. When output order must be preserved, should you assume `Gather` preserves order automatically?

### Exercise 27 — Deep Pagination

Why can `LIMIT 20 OFFSET 100000` be slow even though it returns 20 rows? Describe a deterministic-key pagination alternative.

### Exercise 28 — Reading a Complete Plan

Given:

```text
Sort
  Sort Key: (sum(o.amount)) DESC
  └─ HashAggregate
       Group Key: c.region
       └─ Hash Join
            Hash Cond: (o.customer_id = c.customer_id)
            ├─ Seq Scan on orders o
            │    Filter: (status = 'PAID')
            └─ Hash
                 └─ Seq Scan on customers c
```

Describe data flow from source tables to final result and explain why `Sort` sits at the root.

<details>
<summary>Answer Hints and Solutions</summary>

**Exercise 1:** `Seq Scan` reads the table and filters `PAID`; `Aggregate` computes the aggregate over surviving rows. Seq scan is not inherently bad when most of the table is needed or the table is small.

**Exercise 2:** `order_id=123` matches PK access, typically `Index Scan`. `amount>=100` matches nearly the entire sample dataset while `amount` has no initial index; seq scan makes sense.

**Exercise 3:** `customer_id=77` is `Index Cond`, bounding which index entries are probed. `amount>800` is `Filter`, checked afterward on retrieved rows.

**Exercise 4:** No contradiction. The index covers the needed columns, yet PostgreSQL may still visit the heap to check MVCC tuple visibility when the visibility map does not cover all pages.

**Exercise 5:** `Bitmap Index Scan` collects matching locations, `Bitmap Heap Scan` reads the corresponding heap pages and rechecks if needed. A regular index scan walks the index and fetches heap tuples individually, often with more scattered I/O.

**Exercise 6:** `PAID` accounts for ~70%, meaning most rows must be retrieved. Sequential heap page reads can beat repeated index lookups + heap fetches. It also depends on columns returned, ordering, and cache.

**Exercise 7:** The first fixes the leading `customer_id` key and orders by the next key, fitting cleanly. The second filters only by `ordered_at`, where dates sit scattered under many customers; a dedicated `ordered_at` index usually fits better. Never claim a multi-column index is impossible to use without the leading key.

**Exercise 8:** A half-open interval directly on `ordered_at` can leverage an index range scan much more readily than `EXTRACT(YEAR FROM ordered_at)=2026`. The planner may still pick seq scan if the range is too broad.

**Exercise 9:** When fetching one customer and a handful of orders, PK customer lookup + customer-indexed order lookup is cheap; nested loop with few inner loops performs great.

**Exercise 10:** An inner `Seq Scan` running 100,000 loops signals massive repeated work. Check join keys, outer estimates, inner indexes, filters, and hash/merge join options—never just force a plan blindly.

**Exercise 11:** `customers` is read to build `Hash`; the hash key is `customer_id`. `orders` is the probe side here.

**Exercise 12:** The hash table split into multiple batches, likely exceeding memory limits and causing temp I/O. Check actual rows, width, `work_mem`/`hash_mem_multiplier`, concurrency, and whether data can be filtered earlier; never raise server-wide settings without budgeting memory.

**Exercise 13:** Merge join walks two key-sorted streams to match rows. Ordering can come from index scans, sort nodes, or child nodes already maintaining compatible order.

**Exercise 14:** One customer usually fits nested loop + indexed lookup. Full-dataset aggregation usually fits hash join or merge join. Actual selection depends on statistics, indexes, costs, memory, predicates, and planner rules.

**Exercise 15:** `external merge` and `Disk` show the sort used temporary disk files. Consider filtering earlier, narrowing width/rows, adding an ordering index, paginating, or tuning `work_mem` carefully.

**Exercise 16:** Top-N heapsort tracks the best candidates while scanning, yet must inspect many or all eligible rows to find the top 10 if no ordered index scan exists.

**Exercise 17:** Once `customer_id` is pinned, the index's `ordered_at DESC` order already matches `ORDER BY`. PostgreSQL can read the first entries and stop after 5 rows, skipping a separate sort node.

**Exercise 18:** Input is already sorted by `customer_id`; incremental sort only needs to sort the remaining keys within each customer group instead of sorting all rows as one block.

**Exercise 19:** No. `cost` is an internal planner unit. `rows=1` is estimated output rows for the node; `width=48` is estimated average row width in bytes.

**Exercise 20:** Roughly `2 * 5000 = 10000` rows across all loops, noting EXPLAIN reports rounded per-loop averages. `0.04 ms` is the average completion time **per loop**; factor in 5,000 loops and parent/child timing overlap.

**Exercise 21:** `shared hit` is a shared-relation block found in shared buffers; `shared read` is a block read into shared buffers; `local hit` is a temporary-table block found in local buffers; `temp read` is a block read from execution temp files such as sort spills. `TEMP` tables primarily use `local` buffers.

**Exercise 22:** Stale stats, skew, column correlations, hard-to-estimate expressions, parameter values/generic plans, complex post-join filters... Check `ANALYZE`, actual distributions, predicates, generic/custom plans, and test controlled changes.

**Exercise 23:** Check whether join keys are right, 1-to-1 vs. 1-to-many relationships, duplicate keys in source data, missing `ON` conditions, and whether grain changed. Fix logic before adding indexes or `DISTINCT`.

**Exercise 24:** `ANALYZE` executes the real `DELETE`. Test only in authorized environments using transactions and rollback, while checking triggers and external side effects; never assume rollback undoes emails or API calls.

**Exercise 25:** `EXISTS` expresses "at least one related row exists" without multiplying customers by order counts. Semi joins can stop searching once a match is found, avoiding wide joins followed by unnecessary `DISTINCT`.

**Exercise 26:** `Gather` collects rows from workers without preserving order; `Gather Merge` merges ordered worker streams to preserve key order.

**Exercise 27:** The engine generally must walk or identify all rows prior to a large offset. Keyset pagination uses deterministic sort keys like `(ordered_at DESC, order_id DESC)` and a "less than last seen cursor" predicate with a matching index.

**Exercise 28:** `Seq Scan orders` filters `PAID`, `Seq Scan customers` feeds `Hash`, `Hash Join` joins orders with regions, `HashAggregate` computes per-region SUMs, and `Sort` orders groups by descending total. `Sort` at the root serves `ORDER BY SUM(o.amount) DESC`, not the join.

</details>

## 36. Plan Analysis Notes Template

When sharing findings with teammates, instead of pasting only an EXPLAIN screenshot, include concise notes:

```text
Query:
  Fetch 20 newest orders for customer_id=77.

Expected result:
  At most 20 rows, ordered by ordered_at DESC and order_id DESC.

Plan:
  Index Scan on (customer_id, ordered_at DESC), then ...
  Is Sort present? How many rows does Limit read?

Observations:
  actual rows, loops, buffers, execution time.
  Do estimated rows diverge?

Assessment:
  Are scan/join/sort nodes appropriate or processing excess data?

Proposed change:
  Index, WHERE predicate, ORDER BY, column list, statistics...

Verification:
  Business results remain correct; re-compare plan and runtime under similar conditions.
```

Never write "slow because of Hash Join" without pinpointing **which data volume, estimation error, or I/O activity** made the hash join expensive.

## 37. Summary

The ability to **identify table scans, index access, JOINs, and sorts** starts with reading the execution plan tree and explaining **how rows flow through each node**:

```text
Scan / Index Access
        ↓
Filter / Index Cond
        ↓
JOIN: Nested Loop / Hash Join / Merge Join
        ↓
Aggregate / Window
        ↓
Sort / Incremental Sort / Index order
        ↓
Limit / Result
```

Remember five principles:

1. **`Seq Scan` is not a bug**, and **having an index does not force using it**. Cost depends on fraction of rows read, table size, and heap I/O.
2. **`Index Scan`, `Index Only Scan`, and `Bitmap Heap Scan` have distinct properties**. Read `Index Cond`, `Filter`, `Heap Fetches`, and exact/lossy bitmaps to understand each access path.
3. **JOINs must be evaluated by actual row counts and loop counts**. Nested loop fits small lookups; hash join often fits large sets; merge join leverages sorted data. No single algorithm always wins.
4. **`Sort` appears for many reasons**. Inspect `Sort Key`, `Sort Method`, `Disk/Memory`, parent nodes, and index ordering; `LIMIT` does not guarantee reading few rows.
5. **`EXPLAIN ANALYZE` is evidence of one run, not eternal truth**. Compare estimates against actuals, check `loops`/buffers, understand data distributions, and re-verify after changes.

Once you can look at a long plan and state clearly **which table is scanned, which condition uses an index, whether joins hash or loop lookups, whether sorts spill to disk, and why actual rows differ from estimates**, you have the foundation to tune SQL using evidence instead of guesswork.
