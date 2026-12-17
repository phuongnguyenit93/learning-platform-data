# Observing Execution Plans and Proposing Evidence-Based Indexes

## 1. Practice Objectives

A multi-tenant retail platform is experiencing slowness on the screen listing recently paid orders for a store. The development team proposes adding a composite index on the orders table. Before changing the schema, the database engineer must prove which query is slow, what the current execution plan is doing, where the new index will help, and whether its write/storage costs are acceptable.

This practical exercise guides learners through an end-to-end workflow:

1. Create a test database with synthetic data of defined scale and distribution.
2. Run queries representative of the workload.
3. Read execution plans via `EXPLAIN` and `EXPLAIN (ANALYZE, BUFFERS)`.
4. Formulate hypotheses about bottlenecks based on actual rows, filters, sorts, and buffers.
5. Propose indexes aligned with filter predicates, result ordering, and query prefixes.
6. Re-measure after creating the index and compare evidence.
7. Check impact on other queries, storage size, and maintenance costs.
8. Write an evidence-based decision: create, keep, revise, or reject the index.

This lesson belongs to the **Integrated Exercises** chapter of **DATABASE_FUNDAMENTALS**. The curriculum builds foundations in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, core SQL, transactions, concurrency, indexing, and principles of choosing, connecting, and operating data warehouses. This lab connects those topics: the data model determines keys and relationships; SQL expresses the workload; indexes affect access paths; statistics and the optimizer pick plans; transactions and writes bear index maintenance costs; synthetic data enables reproducible testing.

Upon completion, learners will be able to:

- Distinguish an estimated plan from an actual execution plan.
- Explain `Seq Scan`, `Index Scan`, `Index Only Scan`, `Bitmap Scan`, `Sort`, `Limit`, and `Join` nodes.
- Read `estimated rows`, `actual rows`, `loops`, `Rows Removed by Filter`, and `BUFFERS`.
- Identify equality conditions, range conditions, leftmost prefixes, and `ORDER BY` ordering.
- Propose composite or partial indexes tailored to concrete queries.
- Recognize when an index cannot serve a query missing its leading column.
- Evaluate indexes across read speed, storage footprint, and write overhead.
- Present an engineering decision backed by metrics, assumptions, and limitations.

All statements use **PostgreSQL**. Exact timings and node choices depend on PostgreSQL version, hardware, configuration, cache state, statistics, and data; plans shown here represent patterns to observe rather than rigid outputs that must match line-for-line.

---

## 2. Scenario and Target Workload

A multi-tenant retail platform has tables for customers, products, orders, and order items. The system has three query requirements:

| Code | Requirement | Filters and Ordering |
| --- | --- | --- |
| Q1 | Screen listing a tenant's latest paid orders | tenant equality, status equality, time since cutoff, `ORDER BY` time descending, `LIMIT` |
| Q2 | Order history for a customer within a tenant | tenant equality, customer equality, `ORDER BY` time descending, `LIMIT` |
| Q3 | System-wide report of orders by status and time | status equality, time range, no `tenant_id` |

Q1 is the query reported as slow. Q2 and Q3 represent related workload queries that must be checked to avoid creating an index that optimizes one screen while wasting space without helping—or hurting—the rest.

### 2.1. Initial Hypotheses

Before viewing plans, record testable hypotheses:

- The `orders` table contains many rows.
- Q1 filters by tenant, status, and timestamp.
- If it is sequentially scanning and sorting many rows, an index with a matching prefix and timestamp order can reduce rows read and eliminate the sort step.
- Since Q3 lacks `tenant_id`, an index leading with `tenant_id` may not serve Q3 well.
- Every additional index increases `INSERT`/`UPDATE`/`DELETE` cost and storage footprint.

These are only hypotheses. Do not create indexes yet. First collect baseline plans and measurements.

---

## 3. Setting Up the PostgreSQL Test Environment

### 3.1. Prerequisites and Scope

You need PostgreSQL and privileges to create schemas, tables, data, and indexes in a test database. This lab uses standard PostgreSQL features; the `INCLUDE` clause requires PostgreSQL 11 or later.

Run schema creation/cleanup strictly inside the designated test database. `DROP SCHEMA ... CASCADE` below deletes every object inside that schema.

### 3.2. Creating the Schema and Tables

Connect `psql` to your test database and create the schema:

~~~sql
DROP SCHEMA IF EXISTS lab_index CASCADE;
CREATE SCHEMA lab_index;
~~~

Create the customers table:

~~~sql
CREATE TABLE lab_index.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fixture_customer_no BIGINT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    email TEXT NOT NULL,
    full_name TEXT NOT NULL,
    UNIQUE (tenant_id, customer_id),
    UNIQUE (tenant_id, email)
);
~~~

Create the products table:

~~~sql
CREATE TABLE lab_index.products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fixture_product_no INTEGER NOT NULL UNIQUE,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0)
);
~~~

Create the orders table:

~~~sql
CREATE TABLE lab_index.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    fixture_order_no BIGINT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    customer_id BIGINT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES lab_index.customers(tenant_id, customer_id)
);
~~~

Create the order items table:

~~~sql
CREATE TABLE lab_index.order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES lab_index.orders(order_id),
    product_id BIGINT NOT NULL
        REFERENCES lab_index.products(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    UNIQUE (order_id, product_id)
);
~~~

Model constraints:

- Primary keys identify rows.
- Unique keys keep fixture data deterministic.
- Composite foreign key ensures orders reference customers within the same tenant.
- Foreign keys on `order_items` ensure orders and products exist.
- Check constraints restrict status, quantity, and monetary amounts.

Primary keys and unique constraints automatically create their backing indexes. At baseline, no secondary indexes exist on the filter columns of `orders`, allowing us to observe candidate indexes' effects cleanly.

### 3.3. Loading 20,000 Customers

Each tenant has 200 customers. Data uses synthetic emails in the `example.test` domain:

~~~sql
INSERT INTO lab_index.customers
    (fixture_customer_no, tenant_id, email, full_name)
SELECT
    n,
    ((n - 1) / 200) + 1,
    format('customer-%s@example.test', n),
    format('Customer %s', n)
FROM generate_series(1, 20000) AS gs(n);
~~~

### 3.4. Loading 500 Products

~~~sql
INSERT INTO lab_index.products
    (fixture_product_no, sku, product_name, current_price)
SELECT
    n,
    format('SKU-%s', n),
    format('Product %s', n),
    (10000 + (n * 137))::NUMERIC(12, 2)
FROM generate_series(1, 500) AS gs(n);
~~~

### 3.5. Loading 500,000 Orders

Data is generated deterministically for reproducibility:

- Roughly 60% of orders belong to tenant `1`; the rest are distributed across other tenants.
- `PAID` accounts for ~70%, `PENDING` ~20%, and `CANCELLED` ~10%.
- Creation timestamps span 365 days backward from a fixed anchor.
- Each order links to a customer belonging to the same tenant.

~~~sql
INSERT INTO lab_index.orders
    (fixture_order_no, tenant_id, customer_id, status, created_at, total_amount)
SELECT
    n,
    x.tenant_id,
    c.customer_id,
    CASE
        WHEN ((((n - 1) / 10) * 7) % 10) < 7 THEN 'PAID'
        WHEN ((((n - 1) / 10) * 7) % 10) < 9 THEN 'PENDING'
        ELSE 'CANCELLED'
    END,
    TIMESTAMPTZ '2026-12-15 00:00:00+00'
        - (n % 365) * INTERVAL '1 day'
        - (n % 86400) * INTERVAL '1 second',
    (10000 + (n % 500000))::NUMERIC(14, 2)
FROM generate_series(1, 500000) AS gs(n)
CROSS JOIN LATERAL (
    SELECT CASE
        WHEN (n % 10) < 6 THEN 1
        ELSE ((n % 99) + 2)
    END AS tenant_id
) AS x
JOIN lab_index.customers AS c
  ON c.fixture_customer_no =
      ((x.tenant_id - 1) * 200) + ((n - 1) % 200) + 1;
~~~

A fixed timestamp anchor makes results reproducible across runs. Using `NOW()` would shift which rows fall inside a 30-day window depending on when the exercise is run.

### 3.6. Loading Two Line Items per Order

~~~sql
INSERT INTO lab_index.order_items
    (order_id, product_id, quantity, unit_price)
SELECT
    o.order_id,
    p.product_id,
    1 + ((o.fixture_order_no + g.line_no) % 5)::INTEGER,
    p.current_price
FROM lab_index.orders AS o
CROSS JOIN generate_series(1, 2) AS g(line_no)
JOIN lab_index.products AS p
  ON p.fixture_product_no =
      ((o.fixture_order_no + g.line_no - 1) % 500) + 1;
~~~

The dataset now holds roughly 20,000 customers, 500 products, 500,000 orders, and 1,000,000 order items. This scale is sufficient to observe different scan choices on many lab machines, though it does not represent every production workload.

### 3.7. Verifying Row Counts and Updating Statistics

~~~sql
SELECT 'customers' AS table_name, COUNT(*) AS row_count
FROM lab_index.customers
UNION ALL
SELECT 'products', COUNT(*) FROM lab_index.products
UNION ALL
SELECT 'orders', COUNT(*) FROM lab_index.orders
UNION ALL
SELECT 'order_items', COUNT(*) FROM lab_index.order_items
ORDER BY table_name;
~~~

Verify tenant and status distribution to confirm all target segments exist:

~~~sql
SELECT tenant_id, status, COUNT(*) AS order_count
FROM lab_index.orders
GROUP BY tenant_id, status
ORDER BY tenant_id, status;
~~~

Update optimizer statistics:

~~~sql
ANALYZE lab_index.customers;
ANALYZE lab_index.products;
ANALYZE lab_index.orders;
ANALYZE lab_index.order_items;
~~~

After bulk loading, run `VACUUM (ANALYZE)` to update the visibility map and statistics. `VACUUM` must execute outside a normal transaction block:

~~~sql
VACUUM (ANALYZE) lab_index.orders;
~~~

---

## 4. Defining Queries to Measure

### 4.1. Q1 — Latest Paid Orders for a Tenant

This is the primary query:

~~~sql
SELECT
    order_id,
    customer_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

Analyzing query shape:

- Equality: `tenant_id = 1` and `status = 'PAID'`.
- Range: `created_at >= ...`.
- Ordering: `created_at DESC, order_id DESC`.
- Limit: return only 50 rows.

An initial candidate index could be:

~~~sql
(tenant_id, status, created_at DESC, order_id DESC)
~~~

The two equality columns form the prefix; the timestamp column bounds the range and supplies sort order; `order_id` breaks ties for deterministic ordering when multiple orders share a timestamp.

### 4.2. Q2 — Customer Order History

~~~sql
SELECT
    order_id,
    status,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND customer_id = (
      SELECT customer_id
      FROM lab_index.customers
      WHERE fixture_customer_no = 101
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
~~~

This query has an equality prefix on `tenant_id` and `customer_id`, followed by descending timestamp order. A candidate index could be:

~~~sql
(tenant_id, customer_id, created_at DESC, order_id DESC)
~~~

Q1's index will not necessarily serve Q2 well because Q1's second column is `status` whereas Q2 filters on `customer_id`.

### 4.3. Q3 — System-Wide Status Report

~~~sql
SELECT
    order_id,
    tenant_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 100;
~~~

Q3 lacks a `tenant_id` filter. Therefore, Q1's index leading with `tenant_id` lacks a matching leftmost prefix for this query.

You could test an index leading with `status` or a partial index, though you must measure selectivity and storage cost. `PAID` accounts for a large fraction of the dataset, so a `PAID`-only index may save little space. Never create an index merely because a column appears in `WHERE`.

### 4.4. Recording Workload Before Optimization

| Query | Expected Frequency | Target Latency | Priority |
| --- | --- | --- | --- |
| Q1 | Every time order list opens | e.g., under 100 ms | High |
| Q2 | Every time customer history opens | e.g., under 100 ms | High |
| Q3 | Periodic reporting | Per reporting SLA | Medium |

These figures are exercise assumptions. In production, gather frequencies and latency targets from logs and monitoring rather than guessing.

## 5. Reading Estimated Plans with `EXPLAIN`

### 5.1. Running `EXPLAIN`

~~~sql
EXPLAIN
SELECT
    order_id,
    customer_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

`EXPLAIN` displays the plan the optimizer estimates it will choose. It does not execute the `SELECT` to measure real execution time.

### 5.2. Nodes You May Encounter

| Node | Meaning |
| --- | --- |
| `Seq Scan` | Reads table pages sequentially and evaluates predicates |
| `Index Scan` | Traverses index and fetches matching tuples from the heap |
| `Index Only Scan` | Reads columns from the index; visibility map determines whether heap fetches are needed |
| `Bitmap Index Scan` | Collects matching tuple locations from the index into a bitmap |
| `Bitmap Heap Scan` | Reads heap pages ordered by the bitmap, reducing random I/O when many rows match |
| `Sort` | Sorts output according to `ORDER BY` |
| `Incremental Sort` | Completes sorting when input is already partially ordered |
| `Limit` | Stops once the requested row count is produced |
| `Nested Loop` | For each outer row, searches for matching inner rows |
| `Hash Join` | Builds a hash table from one input and probes it with the other |
| `Merge Join` | Merges two inputs already sorted on the join key |

Having multiple nodes in a plan does not automatically mean it is slow. Identify which node processes the most rows, touches the most buffers, or consumes most of the execution time.

### 5.3. Reading Cost and Estimated Rows

Example output shape:

~~~text
Limit  (cost=... rows=50 width=...)
  ->  Sort  (cost=... rows=... width=...)
        Sort Key: created_at DESC, order_id DESC
        ->  Seq Scan on orders
              (cost=... rows=... width=...)
              Filter: (...)
~~~

Fields:

- `cost=startup..total`: relative cost units used by the optimizer to compare plans, not milliseconds.
- `rows`: estimated rows this node will emit.
- `width`: estimated average row width in bytes.
- `Filter`: condition applied after the node reads candidate tuples.

Never convert `cost` directly into wall-clock milliseconds. Cost is meaningful only within PostgreSQL's estimation model and current configuration.

---

## 6. Measuring Actual Execution with `EXPLAIN ANALYZE`

### 6.1. Running with `BUFFERS`

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    order_id,
    customer_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

`ANALYZE` runs the query and records actual timings and row counts. `BUFFERS` reports pages served from shared buffers versus pages read in. `VERBOSE` adds detailed column and node metadata.

For `SELECT` queries in test environments, this provides direct observation. Never run `EXPLAIN ANALYZE` on a write statement in production just to inspect its plan: it actually executes the write. When measuring DML in test environments, understand trigger, sequence, external side-effect, and transaction implications before rolling back.

### 6.2. Key Metrics

| Metric | How to Read | Question |
| --- | --- | --- |
| `Planning Time` | Time spent planning | How long did the optimizer take to select a plan? |
| `Execution Time` | Actual execution duration | How long did this run take? |
| `actual rows` | Rows actually emitted by the node | Is it close to `estimated rows`? |
| `loops` | Number of times the node executed | Did an inner join node execute repeatedly? |
| `Rows Removed by Filter` | Rows discarded by filter | Were many candidates read only to be discarded? |
| `Buffers: shared hit` | Pages already in shared buffers | High cache hit activity? |
| `Buffers: shared read` | Pages loaded into shared buffers | Storage read pressure? |
| `Sort Method` | Sort algorithm and disk spill info | Did sorting consume excessive memory or temp I/O? |
| `Heap Fetches` | Heap lookups during `Index Only Scan` | Are enough pages marked all-visible in visibility map? |

Single-run timings vary with warm/cold caches, machine load, concurrent sessions, and I/O. Run multiple iterations under consistent conditions and record the median or an appropriate percentile; never treat the single fastest run as conclusive.

`shared read` means PostgreSQL had to load the block into shared buffers; that block might still come from the OS page cache rather than physical disk I/O. Furthermore, `Execution Time` excludes the time needed to transmit the full result set over the network to the client.

### 6.3. Estimated Rows Diverging from Actual Rows

When `estimated rows` differs sharply from `actual rows`, the optimizer can choose a poor plan. For instance, it might expect a handful of rows when tens of thousands match, or expect most of the table to match when only a few rows do.

Check statistics:

~~~sql
ANALYZE lab_index.orders;
~~~

If data is skewed or multiple columns are correlated, raising statistics targets or adding extended statistics may be warranted once the root cause is confirmed. Never rush to add an index when stale or inaccurate statistics are the real problem.

### 6.4. Distinguishing `Index Cond` and `Filter`

Example:

~~~text
Index Scan using idx_orders_tenant_status on orders
  Index Cond: (tenant_id = 1)
  Filter: (status = 'PAID')
  Rows Removed by Filter: ...
~~~

- `Index Cond` is the predicate evaluated during index traversal.
- `Filter` is evaluated on candidate rows afterward.
- `Rows Removed by Filter` helps reveal whether the index returns far too many candidates.

With multi-column indexes, trailing column filters can sometimes be checked directly within index entries without touching the heap; never infer behavior solely from node names or a single line of output. Read the complete plan alongside buffers, rows, and heap fetches.

---

## 7. Baseline: Capturing Evidence Before Creating Indexes

Run Q1, Q2, and Q3 with `EXPLAIN (ANALYZE, BUFFERS, VERBOSE)`. Record:

| Metric | Q1 | Q2 | Q3 |
| --- | --- | --- | --- |
| Primary `orders` scan node | Record from plan | Record from plan | Record from plan |
| Estimated rows | Record number | Record number | Record number |
| Actual rows | Record number | Record number | Record number |
| Rows Removed by Filter | Record number | Record number | Record number |
| Sort node/method | Yes/no and method | Yes/no and method | Yes/no and method |
| Shared hit/read | Record counts | Record counts | Record counts |
| Execution Time | Record ms | Record ms | Record ms |

### 7.1. Baseline Analysis Questions

1. Does Q1 perform a `Seq Scan` on `orders`?
2. How many rows are examined vs. returned?
3. Does `Sort` process significantly more than 50 rows?
4. Does Q2 scan many orders before locating the customer's rows?
5. Can Q3 use any existing index? Is there a matching leading prefix?
6. Are `estimated rows` close to `actual rows`?
7. Is the main bottleneck table scanning, filtering, sorting, or joining?

A `Seq Scan` is not guaranteed in every environment. If the optimizer picks a different plan due to statistics or configuration, explain the observed plan instead of forcing results to match an example.

---

## 8. Proposing an Index for Q1

### 8.1. Deriving from Query Predicates

Q1 has two leading equality filters, a range filter on `created_at`, and descending ordering on `created_at`/`order_id`. Candidate index:

~~~sql
CREATE INDEX idx_orders_tenant_status_recent
ON lab_index.orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
~~~

Column ordering reflects intent:

1. `tenant_id`: narrows to the tenant.
2. `status`: narrows to the status slice within that tenant.
3. `created_at`: bounds the time window and supplies newest-first order.
4. `order_id`: tie-breaker for deterministic ordering when timestamps match.

This is a candidate index tailored to Q1, not a universal rule for all `orders` queries.

### 8.2. `INCLUDE` Columns Needed Only for Projection

Q1 also returns `customer_id` and `total_amount`. Consider:

~~~sql
CREATE INDEX idx_orders_tenant_status_recent_cover
ON lab_index.orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
)
INCLUDE (customer_id, total_amount);
~~~

Do not create both the 8.1 and 8.2 indexes simultaneously in the same benchmark. Test one definition at a time; if you created the first index, drop it in the lab environment before testing the `INCLUDE` variant, or use a clean lab schema.

`INCLUDE` columns reside in leaf entries without participating in key ordering or range positioning like key columns. `INCLUDE` can enable an `Index Only Scan` when all required columns exist in the index and the visibility map permits skipping heap fetches.

Avoid stuffing wide columns into `INCLUDE` just to cover every `SELECT`. Oversized indexes consume extra storage, cache memory, and write overhead.

### 8.3. Creating the Index and Updating Statistics

In the lab environment:

~~~sql
CREATE INDEX idx_orders_tenant_status_recent_cover
ON lab_index.orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
)
INCLUDE (customer_id, total_amount);

ANALYZE lab_index.orders;
~~~

In production, to minimize write locking on large tables, PostgreSQL offers `CREATE INDEX CONCURRENTLY`. It cannot run inside a normal transaction block and carries specific operational considerations. Illustrative deployment command:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_status_recent_cover
ON lab_index.orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
)
INCLUDE (customer_id, total_amount);
~~~

This is an illustrative deployment command; never run both `CREATE INDEX` statements for the same index name. If concurrent creation fails, check for an `invalid` index and clean it up before retrying.

### 8.4. Re-Measuring Q1

Rerun the exact Q1 query using the same measurement method:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    order_id,
    customer_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

Observe:

- Does the plan use the newly created index?
- Does it show `Index Scan` or `Index Only Scan`?
- Does `Index Cond` cover tenant, status, and the timestamp range?
- Did the `Sort` node disappear?
- How did `actual rows`, buffers, and execution time change?
- If `Index Only Scan` appears, how many `Heap Fetches` occurred?

A good outcome typically reduces pages read or rows sorted. Yet if the optimizer still chooses `Seq Scan`, inspect selectivity, statistics, index cost, table size, and execution conditions before declaring the index useless.

### 8.5. Why `LIMIT` Matters

An appropriately ordered index lets PostgreSQL start reading from the top of the matching range and stop once 50 rows are collected. Scanning all candidates and sorting them afterward can force the DBMS to process vastly more rows before returning results.

Even so, `LIMIT` does not guarantee an index is always faster. When filter predicates match a large portion of a small table or most pages reside in cache, `Seq Scan` can still win.

## 9. Proposing an Index for Q2

Q2 filters by tenant and customer, then fetches the newest orders. Q1's index has key order `tenant_id`, `status`, `created_at`; it lacks `customer_id` in the second position. Candidate index for Q2:

~~~sql
CREATE INDEX idx_orders_tenant_customer_recent
ON lab_index.orders (
    tenant_id,
    customer_id,
    created_at DESC,
    order_id DESC
)
INCLUDE (status, total_amount);

ANALYZE lab_index.orders;
~~~

Re-measure Q2 with `EXPLAIN (ANALYZE, BUFFERS)`. Check whether the index narrows cleanly to the tenant/customer and supplies the output sort order.

### 9.1. Why Not Combine Q1 and Q2 into One All-Column Index?

A wide index like:

~~~sql
(tenant_id, status, customer_id, created_at, order_id)
~~~

does not automatically solve both Q1 and Q2. Q2 has no `status` predicate, leaving `customer_id` behind an unconstrained column. B-tree ordering remains lexicographic; trailing columns cannot make up for a skipped prefix column.

Avoid cramming columns from unrelated queries into one wide index. Group workloads by prefix, sort order, and business priority.

### 9.2. Evaluating Index Sharing

Q1 and Q2 indexes both start with `tenant_id`, yet diverge at the second column. Both may be justified if both workloads matter. If one query is rare, maintaining a dedicated index may not pay off.

Decisions must weigh total write and storage costs alongside read latency.

---

## 10. Testing a Query Missing the Leftmost Prefix

Q3 filters by `status` and timestamp without filtering `tenant_id`. Q1's index starts with `tenant_id`, so Q3 generally cannot use it for a contiguous range scan by status.

### 10.1. Reading Q3's Plan After Creating Q1's Index

Rerun:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id,
    tenant_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE status = 'PAID'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '30 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 100;
~~~

Record the plan. If `Seq Scan` is still chosen, that can make complete sense because the query omits `tenant_id` and `PAID` spans most of the table.

### 10.2. Should You Create an Index Leading with `status`?

A candidate index might be:

~~~sql
CREATE INDEX idx_orders_status_recent
ON lab_index.orders (
    status,
    created_at DESC,
    order_id DESC
);
~~~

This index could serve Q3 better since `status` leads and `created_at` follows. Still, weigh the gain against index size, write overhead, and actual selectivity.

If `status = 'PAID'` represents 70% of the table, this index can be sizable and the optimizer might still prefer `Seq Scan` under certain conditions. Never create an index solely because its columns match a `WHERE` clause.

### 10.3. Partial Indexes for Workloads Focused on Uncommon Statuses

If an operations queue frequently views recent `CANCELLED` orders for a tenant, test a partial index:

~~~sql
CREATE INDEX idx_orders_cancelled_tenant_recent
ON lab_index.orders (
    tenant_id,
    created_at DESC,
    order_id DESC
)
INCLUDE (customer_id, total_amount)
WHERE status = 'CANCELLED';
~~~

Corresponding query:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id,
    customer_id,
    created_at,
    total_amount
FROM lab_index.orders
WHERE tenant_id = 1
  AND status = 'CANCELLED'
  AND created_at >=
      TIMESTAMPTZ '2026-12-15 00:00:00+00' - INTERVAL '90 days'
ORDER BY created_at DESC, order_id DESC
LIMIT 100;
~~~

A partial index contains only rows matching its predicate. PostgreSQL uses it only when the optimizer can prove the query's `WHERE` conditions imply the index predicate. The query must explicitly include `status = 'CANCELLED'`.

### 10.4. Do Not Use a Partial Index as a Drop-In Replacement for All Queries

A `CANCELLED` partial index cannot answer `PAID` queries. Nor can it serve queries lacking a status filter, since non-matching rows are absent from the index.

If multiple statuses carry critical workloads, compare a general composite index against specialized partial indexes. Every partial index is still a separate object requiring build, backup, vacuum, and write maintenance.

---

## 11. Fair Before-and-After Comparisons

### 11.1. Keeping Queries and Data Identical

For valid comparisons:

- Keep SQL text, parameters, sort order, and `LIMIT` identical.
- Use the same dataset and schema version.
- Run `ANALYZE` after loading or significantly changing data.
- Run multiple iterations, recording cold-cache and warm-cache runs separately.
- Avoid benchmarking concurrently with heavy background loads.
- Do not force the optimizer to pick an index in your final proof.
- Record PostgreSQL configuration and version for reproducibility.

### 11.2. Never Use `enable_seqscan = off` as Performance Proof

Diagnostic tests sometimes toggle settings to confirm whether an index path is syntactically usable. However, disabling `Seq Scan` alters optimizer selection and does not prove the index path runs faster in production.

Production decisions must rely on plans the optimizer chooses naturally under realistic configuration and representative workloads.

### 11.3. Recording Measurements

| Metric | Before Index | After Index | Notes |
| --- | --- | --- | --- |
| Primary scan node | Fill from output | Fill from output | Which scan was chosen? |
| `Execution Time` | ... ms | ... ms | Compare across multiple runs |
| `Shared hit` | ... | ... | Pages from cache |
| `Shared read` | ... | ... | Pages read in |
| `Actual rows` | ... | ... | Actual row count |
| `Rows Removed by Filter` | ... | ... | Discarded rows |
| `Sort` | Yes/no | Yes/no | Was sorting eliminated? |
| `Heap Fetches` | ... | ... | If `Index Only Scan` occurred |
| `Planning Time` | ... ms | ... ms | Did planning become more complex? |

Never fabricate numbers. Use actual output from your lab environment and state measurement conditions.

### 11.4. Calculating Relative Change

Percentage reduction in execution time can be computed as:

~~~text
Reduction (%) = (Before Time - After Time)
                / Before Time * 100
~~~

If before was `120 ms` and after is `30 ms`, reduction is `75%`. This is purely illustrative; conclusions must rely on actual measurements, run-to-run stability, and target percentile latencies.

If one run appears faster while buffer reads rise or variance spikes, inspect cache effects, concurrency, and test representativeness before drawing conclusions.

---

## 12. Evaluating Storage Footprint and Write Cost

### 12.1. Checking Index Sizes

~~~sql
SELECT
    indexrelname AS index_name,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE schemaname = 'lab_index'
  AND relname = 'orders'
ORDER BY pg_relation_size(indexrelid) DESC;
~~~

Statistic counters are cumulative and resettable. An index showing low `idx_scan` over a short observation window is not automatically useless; it might serve monthly reporting or a rare yet critical workflow.

### 12.2. Counting Indexes and Total Index Footprint

~~~sql
SELECT
    COUNT(*) AS index_count,
    pg_size_pretty(SUM(pg_relation_size(indexrelid))) AS total_index_size
FROM pg_stat_user_indexes
WHERE schemaname = 'lab_index'
  AND relname = 'orders';
~~~

Large index footprints increase storage demand and reduce cache space available for other hot pages.

### 12.3. Indexes Increase Write Cost

Every `INSERT` into `orders` may have to update every index on the table. `UPDATE`s modifying indexed columns update index entries; `DELETE`s maintain index structures as well. Effects include:

- Added write I/O and CPU.
- Increased WAL generation.
- Increased storage footprint.
- Longer build, vacuum, and maintenance cycles.
- Potential loss of HOT updates when indexed columns are modified.
- Overlapping indexes increasing cost with diminishing returns.

Never declare an index beneficial solely because one `SELECT` got faster. Evaluate both read and write workloads.

### 12.4. Checking for Duplicate or Overlapping Indexes

Compare existing indexes:

- Do two indexes share identical key columns and order?
- Do they differ in `ASC`/`DESC` direction, predicate, collation, operator class, or `INCLUDE`?
- Does one index's prefix subsume another?
- Which indexes back `PRIMARY KEY`/`UNIQUE` constraints?
- Which queries actually use each index?

`(tenant_id, status, created_at)` and `(tenant_id, customer_id, created_at)` do not replace one another because their second columns differ. `(tenant_id)` might be subsumed by a composite index in some workloads, though size and actual query usage must still be verified before dropping it.

### 12.5. Never Drop an Index Based Solely on Low `idx_scan`

Before dropping an index, verify:

- Has observation spanned a full business cycle?
- Are there month-end or quarter-end jobs?
- Does the index enforce a `PRIMARY KEY`/`UNIQUE`/constraint?
- Do migrations or batch jobs depend on it?
- Can it be rebuilt within acceptable maintenance windows if needed?
- Were plans verified on corresponding workloads?

Dropping an index is a schema change requiring evidence and a rollback plan.

---

## 13. Diagnosing Unexpected Results

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Index created, yet `Seq Scan` still chosen | Small table, low selectivity, cache, cost estimates | Selectivity, `actual rows`, buffers, statistics |
| `Index Scan` fast first run, slower later | Differing cache/I/O/concurrency | Repeat runs, inspect load and buffers |
| `Index Cond` uses only one column | Next column missing predicate or follows a range | Key order, equality/range, full plan |
| `Sort` remains after `Index Scan` | Index lacks matching order or prefix is unconstrained | `ORDER BY`, sort direction, intervening columns |
| `Index Only Scan` has high `Heap Fetches` | Visibility map lacks all-visible pages | `VACUUM`, update churn, heap fetches |
| `estimated rows` far off from `actual rows` | Stale statistics, skew, correlated columns | `ANALYZE`, statistics target, extended statistics |
| Q1 faster, Q2 unimproved | Q2 needs `customer_id` in prefix | Inspect index leading with tenant/customer |
| Q3 ignores Q1 index | Missing leading `tenant_id` | Alternative prefix index or accept `Seq Scan` |
| Many indexes, slow writes | Write amplification and storage overhead | Measure `INSERT`/`UPDATE` latency, WAL, overlap |
| Partial index ignored | Query does not prove predicate or cost unfavorable | Predicate, plan, and selectivity |

### 13.1. Checking Statistics and Data Distribution

~~~sql
SELECT
    attname,
    n_distinct,
    most_common_vals,
    most_common_freqs,
    histogram_bounds
FROM pg_stats
WHERE schemaname = 'lab_index'
  AND tablename = 'orders'
  AND attname IN ('tenant_id', 'status', 'created_at');
~~~

`pg_stats` exposes a portion of optimizer statistics. When one tenant dominates the dataset, uniform distribution assumptions break down. When multiple columns correlate, extended statistics can improve optimizer estimates; add them only after confirming a concrete estimation mismatch.

### 13.2. Checking Table/Index Usage Counters

~~~sql
SELECT
    relname,
    seq_scan,
    seq_tup_read,
    idx_scan,
    idx_tup_fetch,
    n_live_tup,
    n_dead_tup
FROM pg_stat_user_tables
WHERE schemaname = 'lab_index'
ORDER BY relname;
~~~

These counters do not measure per-query latency. They show table-level access trends and must be interpreted relative to the last stats reset timestamp.

## 14. Integrated Practice Exercises

### Exercise 1 — Reading Baseline Plans

Run Q1 with `EXPLAIN` and `EXPLAIN ANALYZE`.

**Tasks:**

- Identify the node scanning `orders`.
- Record `estimated rows` and `actual rows`.
- Check whether a `Sort` node appears.
- Record `shared hit`/`read` and `Execution Time`.
- Explain which node performs the bulk of the work.

**Deliverable:** A baseline table with real measurements and 3–5 sentences of commentary.

### Exercise 2 — Formulating an Index Hypothesis

From Q1, propose key columns and justify their order.

**Tasks:** Classify each predicate into equality, range, or ordering. Explain why `order_id` follows `created_at`.

**Hint:** `tenant_id` and `status` are equality; `created_at` is range and sort; `order_id` is a tie-breaker.

### Exercise 3 — Measuring the Composite Index

Create the Q1 candidate index, run `ANALYZE`, and re-measure.

**Tasks:** Compare plan, rows, buffers, sort, and timing before vs. after. State clearly whether the optimizer chose the index.

### Exercise 4 — Testing `INCLUDE`

Create the variant including `customer_id` and `total_amount` in a clean test schema or after dropping the prior candidate index.

**Tasks:** Compare index size, `Index Only Scan`, and `Heap Fetches`. Explain why `INCLUDE` does not assist searching by `customer_id`.

### Exercise 5 — Query Missing Leading Prefix

Run Q3 when only the index starting with `tenant_id` exists.

**Question:** Why can Q1's index fail to serve Q3 efficiently? Identify the missing prefix.

### Exercise 6 — Proposing an Index for Q2

Create the index starting with `tenant_id` and `customer_id`, then measure Q2.

**Tasks:** Compare before/after plans and explain why Q1's index cannot replace Q2's index.

### Exercise 7 — Partial Index

Create the partial index for `CANCELLED` status and measure the tenant's recent cancelled queue query.

**Tasks:** State the predicate, percentage of rows indexed, index size, and plan. Try removing the `status` predicate from the query and observe the optimizer's choice.

### Exercise 8 — Estimation Mismatches

Find a node where `estimated rows` diverges noticeably from `actual rows`.

**Tasks:** Run `ANALYZE` and compare again. If a gap remains, explain possible data skew or column correlation and suggest how to inspect statistics.

### Exercise 9 — Assessing Write Cost

Record index count and total index size on `orders`.

**Tasks:** Explain why adding indexes can slow `INSERT`/`UPDATE`/`DELETE`. List metrics to monitor in production.

### Exercise 10 — Writing an Engineering Decision

Suppose Q1 latency dropped sharply, Q2 also needs its own index, while Q3 stays on `Seq Scan` as part of a low-priority report.

**Tasks:** Write a decision up to one page covering:

- Which indexes are kept and which workloads they serve.
- Which indexes are rejected and why.
- Baseline vs. post-change metrics supporting the decision.
- Storage and write costs.
- Risks, limitations, and post-deployment monitoring plan.

There is no default answer claiming every query needs an index. Keeping `Seq Scan` for Q3 can be the right engineering call if cost is low and SLAs are still met.

---

## 15. Index Proposal Report Template

Use the template below when presenting results:

| Field | Content to Record |
| --- | --- |
| Workload | Query ID, frequency, SLA |
| Query shape | Equality, range, `JOIN`, `ORDER BY`, `LIMIT` |
| Baseline | Plan nodes, `actual rows`, buffers, sort, latency |
| Observed issue | Scanning too many rows, heavy filtering, large sort, bad estimate |
| Proposed index | Key columns, order, `INCLUDE` or predicate |
| Ordering rationale | Leftmost prefix, equality/range, ordering |
| Post-change result | Plan, `actual rows`, buffers, latency |
| Cost | Index size, write amplification, WAL, maintenance |
| Impact scope | Other queries, migrations, constraints |
| Decision | Create, keep, revise, or reject |
| Monitoring | Metrics, observation window, alert thresholds |

### 15.1. Exercise Evaluation Criteria

| Criterion | Passing Standard |
| --- | --- |
| Query comprehension | Correctly identifies filters and sort requirements |
| Plan reading | Distinguishes estimated/actual, scan types, sorts, and buffers |
| Hypothesis | Identifies bottleneck backed by evidence |
| Index design | Key ordering aligns with prefixes and workload |
| Post-change measurement | Keeps query/data identical for fair comparison |
| Trade-off evaluation | Considers storage, writes, and adjacent queries |
| Decision | States clear rationale, numbers, and limitations |

---

## 16. Key Takeaways

- `EXPLAIN` shows the estimated plan; `EXPLAIN ANALYZE` executes the query and reports actual metrics.
- `BUFFERS`, `actual rows`, `loops`, `Rows Removed by Filter`, `Sort Method`, and `Heap Fetches` pinpoint costly steps.
- Composite indexes must derive from workloads. Equality prefixes, ranges, and `ORDER BY` are the starting point; the leftmost prefix governs which queries can leverage a B-tree structure.
- Having an `ORDER BY` column inside an index does not guarantee ordered output if preceding columns remain unconstrained.
- `INCLUDE` can enable index-only scans yet enlarges the index and does not participate in key ordering.
- Partial indexes help when predicates are explicit and target subsets are selective; queries must prove the predicate condition.
- The optimizer may choose `Seq Scan` even when an index exists. Never force index usage as performance proof.
- Measure multiple runs under consistent conditions; never fabricate metrics or compare runs from different environments.
- Every index adds write overhead, WAL volume, storage, and maintenance cost. Keep only indexes whose benefits are proven against the workload.
- Good engineering decisions document target queries, before/after metrics, costs, and post-deployment monitoring.

By inspecting execution plans and proposing evidence-based indexes, learners connect relational modeling, SQL, statistics, query optimization, concurrency, and database operations—an essential integrated skill for selecting and maintaining indexes in **DATABASE_FUNDAMENTALS**.
