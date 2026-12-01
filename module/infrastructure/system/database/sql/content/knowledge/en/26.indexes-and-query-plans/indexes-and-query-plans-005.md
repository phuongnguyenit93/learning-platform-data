# Reading Query Plans with EXPLAIN and Equivalent Tools

## 1. Why Can a Correct SQL Query Run Very Slowly?

Two queries can return the **exact same result** while consuming vastly different resources:

```sql
SELECT
    order_id,
    customer_id,
    total_amount
FROM plan_orders
WHERE customer_id = 42;
```

A DBMS can:

- Read nearly the **entire table**, checking each row for `customer_id = 42`.
- Traverse an **index** to find just customer 42's rows, then fetch the needed data.
- Use an index covering the requested columns to reduce table accesses.
- Choose another plan because the table is small, statistics are stale, data is skewed, or buffer cache contents differ.

SQL syntax declares **what you want**, without dictating step-by-step **how** the database must execute it. DBMSs generally include a **query optimizer** that selects an **execution plan**.

When investigating a slow query, the useful question is not only:

> "Did we create an index?"

but rather:

> "How does the database actually plan to read the data, how many rows does it estimate, how many rows did it actually process, and which step consumes the most time or I/O?"

PostgreSQL's `EXPLAIN` command and equivalent tools in MySQL, SQL Server, SQLite, and Oracle help answer those questions.

**Lesson objective:** Learn to read plans from basic nodes, distinguish estimated cost from actual metrics, recognize scan/join/sort/aggregate operators, spot estimation errors, and evaluate index effectiveness with evidence.

---

## 2. What Is an Execution Plan?

An **execution plan** describes the operations a database intends to perform—or actually performs—to execute a SQL statement.

Example query:

```sql
SELECT
    c.region,
    COUNT(*) AS paid_orders
FROM plan_orders AS o
JOIN plan_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
GROUP BY c.region;
```

The optimizer might construct a tree like:

```text
Aggregate: count orders by region
    └── Join: join orders with customers
            ├── Scan plan_orders and filter PAID
            └── Scan plan_customers
```

Each component is called a **plan node** or **operator**. Nodes form a tree. **Reading from child nodes up to parent nodes** helps trace how data flows through each stage.

### 2.1. Plans Do Not Follow SQL Writing Order

You write:

```sql
SELECT ...
FROM ...
JOIN ...
WHERE ...
GROUP BY ...
ORDER BY ...;
```

yet the optimizer can:

- Push filter conditions down into the table scan step.
- Choose to read table A before table B or vice versa.
- Pick `Hash Join` instead of `Nested Loop`.
- Use an index for both lookup and sorting.
- Combine operations when transformation rules permit.

**Do not infer performance merely from the textual order of clauses** in a query.

### 2.2. A Plan Is a Strategy, Not a Permanent Guarantee

The exact same SQL can produce different plans when:

- Row counts grow.
- Data distributions shift.
- Indexes are added or dropped.
- `ANALYZE` statistics change.
- Query parameters change.
- Memory or cost settings change.
- DBMS/optimizer versions change.
- Queries are prepared and switch between generic and custom plans by parameter.

Therefore, `EXPLAIN` outputs in this lesson are marked **illustrative**, not exact stdout guaranteed to match on every machine.

## 3. How Do EXPLAIN and EXPLAIN ANALYZE Differ?

In PostgreSQL:

```sql
EXPLAIN
SELECT *
FROM plan_orders
WHERE customer_id = 42;
```

returns the **estimated plan**, usually **without executing the explained query**.

Whereas:

```sql
EXPLAIN ANALYZE
SELECT *
FROM plan_orders
WHERE customer_id = 42;
```

**executes the query** and records measured metrics such as elapsed time, actual row counts, and node loop counts.

| PostgreSQL Statement | Query Executed? | Includes Actual Timing/Rows? | When to Use? |
| --- | --- | --- | --- |
| `EXPLAIN SELECT ...` | Usually does not execute the explained SELECT | No | Inspecting predicted plans relatively safely |
| `EXPLAIN (ANALYZE) SELECT ...` | **Yes** | Yes | Investigating real execution performance |
| `EXPLAIN (ANALYZE, BUFFERS) SELECT ...` | **Yes** | Yes, plus buffer stats | Investigating CPU/I/O and page accesses |
| `EXPLAIN (FORMAT JSON) SELECT ...` | Does not execute the explained SELECT | No | Capturing structured output for tools |
| `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) SELECT ...` | **Yes** | Yes | Structured analysis with real measurements |

### 3.1. Critical Warning for Data-Modifying Statements

`EXPLAIN ANALYZE` **actually runs DML** in PostgreSQL.

For example:

```sql
EXPLAIN ANALYZE
DELETE FROM plan_orders
WHERE status = 'CANCELLED';
```

does not merely "preview the DELETE plan"—the DELETE statement actually executes. Without a rolled-back transaction, you will lose data.

When you only want the estimated plan:

```sql
EXPLAIN
DELETE FROM plan_orders
WHERE status = 'CANCELLED';
```

In a test environment, when you genuinely must measure DML:

```sql
BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
UPDATE plan_orders
SET status = 'PAID'
WHERE order_id = 123;

ROLLBACK;
```

**Do not assume ROLLBACK undoes every external side effect.** Triggers may interact outside the database, sequences advance, and the command still consumes resources and locks while running.

---

## 4. Creating a PostgreSQL Sample Dataset to Read Plans

Queries on a 6-row table usually pick sequential scans because opening an index is not worthwhile. To observe varied plan choices, our sample dataset uses **60,000 orders** and **5,000 customers** in a learning database.

> The commands below target PostgreSQL; run only in a **test schema/database**, never against production tables.

### 4.1. Customers Table

```sql
CREATE TABLE plan_customers (
    customer_id INTEGER PRIMARY KEY,
    region TEXT NOT NULL
);

INSERT INTO plan_customers (customer_id, region)
SELECT
    g,
    CASE
        WHEN g % 4 = 0 THEN 'HCM'
        WHEN g % 4 = 1 THEN 'HANOI'
        WHEN g % 4 = 2 THEN 'DANANG'
        ELSE 'OTHER'
    END
FROM generate_series(1, 5000) AS g;
```

### 4.2. Orders Table

```sql
CREATE TABLE plan_orders (
    order_id BIGINT PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES plan_customers(customer_id),
    ordered_at TIMESTAMP NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    total_amount NUMERIC(12, 2) NOT NULL
        CHECK (total_amount >= 0)
);
```

Load deterministic synthetic data:

```sql
INSERT INTO plan_orders (
    order_id, customer_id, ordered_at,
    status, total_amount
)
SELECT
    g,
    ((g - 1) % 5000) + 1,
    TIMESTAMP '2026-01-01 00:00:00'
        + ((g * 37) % 180) * INTERVAL '1 day'
        + (g % 86400) * INTERVAL '1 second',
    CASE
        WHEN g % 10 < 6 THEN 'PAID'
        WHEN g % 10 < 8 THEN 'NEW'
        ELSE 'CANCELLED'
    END,
    ((g % 2000) + 1)::NUMERIC(12, 2)
FROM generate_series(1, 60000) AS g;
```

Properties of the generated dataset:

- Each customer gets exactly **12 orders** because `60000 / 5000 = 12`.
- There are **36,000 PAID**, **12,000 NEW**, and **12,000 CANCELLED** orders.
- Order timestamps span 180 days starting from 2026-01-01.
- `customer_id` and `status` are correlated because both derive deterministically from `g`. This helps discuss statistics skew, though it does not represent all production distributions.

### 4.3. Updating Statistics After Loading

```sql
ANALYZE plan_customers;
ANALYZE plan_orders;
```

`ANALYZE` gathers statistics used by PostgreSQL to estimate row counts and costs. It is **not** a statement that runs test queries. Do not wait on auto-analyze immediately after loading demo data.

Verify counts:

```sql
SELECT
    COUNT(*) AS orders,
    COUNT(DISTINCT customer_id) AS customers,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders
FROM plan_orders;
```

Expected counts from the generated dataset:

| orders | customers | paid_orders |
| ---: | ---: | ---: |
| 60,000 | 5,000 | 36,000 |

### 4.4. Why Use a Moderately Large Dataset?

If a table has only 7 rows, reading the whole table is faster than opening an index. Seeing `Seq Scan` there is not evidence of a "broken index".

Even with 60,000 rows, the optimizer can pick different plans depending on version and environment. Using this dataset helps observe patterns rather than forcing one mandatory plan.

## 5. Reading the Top of a PostgreSQL Plan

Run before creating a secondary index on `customer_id`:

```sql
EXPLAIN
SELECT
    order_id,
    customer_id,
    total_amount
FROM plan_orders
WHERE customer_id = 42;
```

An **illustrative** plan (exact `cost/rows/width` numbers vary by environment):

```text
Seq Scan on plan_orders
  (cost=0.00..1400.00 rows=12 width=24)
  Filter: (customer_id = 42)
```

Let's read each piece.

### 5.1. Seq Scan on plan_orders

`Seq Scan` is a **sequential scan**: the engine reads table pages sequentially and checks the filter condition.

It is not inherently bad:

- On small tables, Seq Scan is usually sensible.
- If a query fetches 60% of the table, sequential reading can beat repeated index + heap lookups.
- Without a fitting index, it may be the best available path.

### 5.2. cost=0.00..1400.00

These two numbers are the **estimated startup cost and total cost** of the node according to the optimizer's cost model.

- `0.00`: startup cost in the illustrative example.
- `1400.00`: estimated total cost of the node to complete its described work.

Units are **not milliseconds** and not raw bytes read. Costs depend on parameters like `seq_page_cost`, `random_page_cost`, `cpu_tuple_cost`, and PostgreSQL's internal cost model.

### 5.3. rows=12

The optimizer **estimates** the node will emit roughly 12 rows for that condition. This is not the actual row count until you run `ANALYZE` via `EXPLAIN ANALYZE`.

### 5.4. width=24

`width` is the **estimated average width of one output row** from the node, in bytes according to the planner model. It is **not** the full table size or exact network payload size.

### 5.5. Filter: (customer_id = 42)

The engine retrieves rows using the chosen scan path and then evaluates the filter predicate at the node.

Distinguish clearly when reading plans:

- `Filter`: condition checked inside/after the scan node.
- `Index Cond`: condition used to bound the access range via a suitable index.
- `Recheck Cond`: condition re-evaluated when processing rows from a bitmap or similar lossy access path.

These labels reveal **whether an index is actually being leveraged for filtering**.

---

## 6. Reading a Plan as a Tree: Bottom-Up

Hypothetical example:

```text
Aggregate
  -> Hash Join
       Hash Cond: (o.customer_id = c.customer_id)
       -> Seq Scan on plan_orders o
            Filter: (status = 'PAID')
       -> Hash
            -> Seq Scan on plan_customers c
```

Read in logical data-flow order:

1. `Seq Scan on plan_customers` reads customer rows.
2. `Hash` builds a hash table from customer rows.
3. `Seq Scan on plan_orders` reads orders and filters `PAID`.
4. `Hash Join` joins both streams on `customer_id`.
5. `Aggregate` aggregates the joined data.

**Indentation and arrows show parent–child relationships**; never inspect only the top node and blame it for the entire slowdown.

### 6.1. The Root Node Is Usually the Final Operation

The topmost node represents the final operation the query needs: `Aggregate`, `Sort`, `Limit`, `Hash Join`, or `Seq Scan`.

However, the root node's cost **already includes the work of child nodes in the cost model**; do not sum every node's cost to compute total query cost.

### 6.2. Actual Execution Order Is More Complex Than a Strict Pipeline

A `Hash Join` usually builds the hash table from one input first, whereas a `Nested Loop` may invoke its inner node repeatedly.

Thus "reading bottom-up" is a way to **follow data flow**, not a claim that the engine finishes every leaf node completely before starting any parent node.

### 6.3. Parent Nodes Can Preserve or Alter Row Counts

- `Filter` reduces rows.
- `Join` can increase or decrease rows.
- `Aggregate` usually reduces rows, unless grouping into many distinct buckets.
- `Sort` reorders rows without changing row count.
- `Limit` stops after the requested count when the plan permits.

Tracking **estimated vs. actual row counts across each node** is the single most valuable skill in plan analysis.

## 7. EXPLAIN ANALYZE: Measured Execution Metrics

Run:

```sql
EXPLAIN (ANALYZE)
SELECT
    order_id,
    customer_id,
    total_amount
FROM plan_orders
WHERE customer_id = 42;
```

An **illustrative** output:

```text
Seq Scan on plan_orders
  (cost=0.00..1400.00 rows=12 width=24)
  (actual time=0.040..4.300 rows=12 loops=1)
  Filter: (customer_id = 42)
  Rows Removed by Filter: 59988
Planning Time: 0.120 ms
Execution Time: 4.350 ms
```

Actual numbers **depend on hardware, cache, statistics, and chosen plan**, so do not expect exact matches when running locally.

### 7.1. actual time=0.040..4.300

These are measured node timings in **milliseconds**, representing:

- Time until the first row is emitted by the node.
- Time until the node completes its work.

Values on a node with `loops > 1` are reported as **per-loop averages** in PostgreSQL; always read them together with `loops`.

### 7.2. rows=12

This is the **actual average number of rows emitted per loop** of the node, distinct from the estimated `rows` inside the `cost` section.

Comparing:

```text
estimated rows=12
actual rows=12
```

shows the estimate is very accurate here. In real queries, discrepancies can be much larger.

### 7.3. loops=1

The node executed once.

If `loops=1000`, the node was invoked many times, commonly on the inner side of a `Nested Loop`.

A node averaging only `0.02 ms` yet running `50,000` times can still dominate total runtime.

### 7.4. Rows Removed by Filter

The node scanned many rows and kept only a small subset.

In the example: out of 60,000 orders, customer 42 has 12 orders, so **59,988 rows** were discarded by this filter.

This can be a strong hint to look for an index, though you must still weigh **total time, I/O, and selectivity** rather than treating discarded rows as the sole criterion.

### 7.5. Planning Time and Execution Time

- `Planning Time`: reported query planning duration.
- `Execution Time`: execution duration measured by PostgreSQL `EXPLAIN ANALYZE`.

These do not equal total **user-perceived latency**: network transit, round trips, row serialization, application mapping, connection pool waits, UI rendering, and external work occur outside this measurement.

## 8. Numbers Frequently Misread

| Field | What It Really Is | What It Is Not |
| --- | --- | --- |
| `cost` | Planner cost-model unit | Actual milliseconds |
| Estimated `rows` | Optimizer's predicted row count | Guaranteed row count |
| Actual `rows` | Average rows per loop of that node | Always the sum across all loops |
| `width` | Estimated bytes per output row | Total result size |
| `loops` | Number of times the node executed | Rows per transaction |
| `Rows Removed by Filter` | Rows rejected by that node's filter per stats | Total rows rejected across every branch of the query |
| `Execution Time` | Server measurement of the explained query run | End-to-end UI latency |
| `shared hit` | Buffer found in PostgreSQL shared buffer cache | Proof that zero RAM/memory was used |
| `shared read` | Buffer read into PostgreSQL shared buffer cache | Guaranteed physical disk read |

### 8.1. rows × loops: A Useful Approximation

Suppose:

```text
Index Scan on plan_orders
  (actual time=0.015..0.040 rows=3 loops=500)
```

Estimated total rows emitted by the node across all iterations:

\[
3 \times 500 \approx 1500\ \text{rows}.
\]

Because `rows` can be rounded as an average, multiplying gives a **useful approximation**, not always exact to the single row.

### 8.2. Be Even More Careful with actual time × loops

If a node averages 0.040 ms across 500 loops, total time spent inside that node is roughly 20 ms. However:

- Node timing can **include child-node work**.
- Nodes can nest inside one another.
- Parallel plans run workers concurrently.
- Timing instrumentation adds measurement overhead.
- You cannot mechanically add all node times to obtain `Execution Time`.

Use multiplication to **spot heavily invoked nodes**, not to claim exact millisecond totals per sub-step.

---

## 9. Sequential Scan: When Is It a Problem?

`Seq Scan` reads the whole table. It is often appropriate when:

- The table is small.
- The filter is unselective.
- The query reads most rows.
- Index traversal + scattered heap fetches cost more than sequential reading.
- Statistics indicate little benefit from an index.

Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM plan_orders
WHERE status = 'PAID';
```

Because `PAID` accounts for about **60%** of orders, PostgreSQL may pick `Seq Scan` or other paths.

### 9.1. Do Not Optimize Just to Make Seq Scan Disappear

Some engineers treat "seeing Seq Scan in a plan" as a bug and keep adding indexes until `Index Scan` appears.

In reality, an index path can be **slower** for queries returning many rows, especially with scattered heap reads.

Conclude only after checking:

- What percentage of the table does the filter select?
- Execution Time.
- Buffers hit/read.
- Can an index path avoid heap fetches?
- Table size, statistics, cache state, and consistency across multiple runs.

### 9.2. A Rational Seq Scan Can Still Be a Business Bottleneck

If a report scans a massive table every minute, even if the optimizer picks Seq Scan accurately under its cost model, the workload may still require:

- Summary tables / materialized views.
- Partitioning.
- Different indexes or filters.
- Caching or changing analytics patterns.
- Redesigning frequently polled queries.

Reading plans reveals **where resources are going**, not merely how to coerce the optimizer into picking another operator.

## 10. Creating an Index and Comparing Plans Before/After

Query:

```sql
SELECT order_id, customer_id, total_amount
FROM plan_orders
WHERE customer_id = 42;
```

`plan_orders` has a primary key on `order_id`, and **no declared index on `customer_id` yet**.

Create a suitable index:

```sql
CREATE INDEX plan_orders_customer_idx
ON plan_orders(customer_id);

ANALYZE plan_orders;
```

Measure:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, total_amount
FROM plan_orders
WHERE customer_id = 42;
```

The plan may switch to:

```text
Bitmap Heap Scan on plan_orders
  Recheck Cond: (customer_id = 42)
  -> Bitmap Index Scan on plan_orders_customer_idx
       Index Cond: (customer_id = 42)
```

or:

```text
Index Scan using plan_orders_customer_idx on plan_orders
  Index Cond: (customer_id = 42)
```

The optimizer chooses its path based on cost estimates and data state.

### 10.1. Observations to Record

| Before Index | After Index |
| --- | --- |
| Table scan node type | Table scan node type |
| Estimated rows | Estimated rows |
| Actual rows | Actual rows |
| Rows Removed by Filter | Rows Removed by Filter |
| Buffers shared hit/read | Buffers shared hit/read |
| Execution Time | Execution Time |
| Planning Time | Planning Time |

Do not declare an index effective solely because its name appears in the plan; verify **timings and I/O across repeated runs**.

### 10.2. Indexes Also Have Costs

- Consume storage space.
- Add work to INSERT/UPDATE/DELETE.
- Can raise VACUUM/maintenance overhead.
- Unjustified if rarely used by the workload.
- Can duplicate functionality of existing indexes.

Create indexes only after identifying target queries/workloads to optimize—never index every column blindly.

---

## 11. Index Scan, Index Only Scan, and Bitmap Scan

These three node families are easily confused.

### 11.1. Index Scan

```text
Index Scan using plan_orders_customer_idx on plan_orders
  Index Cond: (customer_id = 42)
```

The engine traverses the index to find matching entries. If the query needs columns not stored in the index, it fetches **the heap/base table** for the missing columns.

### 11.2. Index Only Scan

Example:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT COUNT(*)
FROM plan_orders
WHERE customer_id = 42;
```

An index on `customer_id` may suffice for both the filter and row count. PostgreSQL might choose:

```text
Aggregate
  -> Index Only Scan using plan_orders_customer_idx
       Index Cond: (customer_id = 42)
       Heap Fetches: 0
```

This is **illustrative** output. `Heap Fetches` is not always 0: PostgreSQL still checks the **visibility map** and MVCC to see whether row visibility can be confirmed solely from index/metadata.

### 11.3. Bitmap Index Scan + Bitmap Heap Scan

```text
Bitmap Heap Scan on plan_orders
  Recheck Cond: (customer_id = 42)
  -> Bitmap Index Scan on plan_orders_customer_idx
       Index Cond: (customer_id = 42)
```

Bitmap access suits moderate-sized result sets, collecting page/row locations first and then visiting the heap in page order—often more efficient than random per-tuple lookups.

### 11.4. Bitmaps Can Combine Multiple Indexes

For example, a condition:

```sql
WHERE customer_id = 42
  AND status = 'PAID'
```

If separate indexes exist on both columns, the optimizer can combine them with `BitmapAnd`; for `OR`, it can use `BitmapOr` where appropriate.

Do not create two separate indexes hoping `BitmapAnd` will always beat **one composite index**. Effectiveness depends on selectivity and workload.

### 11.5. Recheck Cond Is Not Automatically an Error

`Recheck Cond` can appear inside `Bitmap Heap Scan`. When a bitmap degrades under memory pressure (*lossy bitmap*) or an access method requires rechecking, some rows may be discarded after reading the heap.

Inspect `Rows Removed by Index Recheck` if it appears, along with `work_mem` and access patterns, rather than treating every `Recheck Cond` as abnormal.

## 12. Distinguishing Index Cond and Filter

Suppose you have an index:

```sql
CREATE INDEX plan_orders_customer_date_idx
ON plan_orders(customer_id, ordered_at);
```

Query:

```sql
EXPLAIN
SELECT *
FROM plan_orders
WHERE customer_id = 42
  AND ordered_at >= TIMESTAMP '2026-05-01'
  AND total_amount > 500;
```

An illustrative plan:

```text
Index Scan using plan_orders_customer_date_idx
  on plan_orders
  Index Cond: (
      (customer_id = 42)
      AND (ordered_at >= '2026-05-01'::timestamp)
  )
  Filter: (total_amount > 500)
```

Meaning:

- `Index Cond`: bounds the lookup using index columns.
- `Filter`: checks `total_amount` on rows retrieved by the node.
- If the residual filter discards nearly every candidate found, evaluate whether another index or query shape would be more efficient.

### 12.1. Not Every Filter Needs Another Index

If the index already narrows 60,000 rows down to 2 rows, filtering `total_amount` afterward is practically free. Adding another index solely to turn `Filter` into `Index Cond` will not necessarily improve performance.

### 12.2. Composite Index Column Order Matters

With index:

```sql
CREATE INDEX ...
ON plan_orders(customer_id, ordered_at);
```

`customer_id = ?` plus a date range fits well. Yet filtering solely on `ordered_at` without `customer_id` behaves very differently.

There is no rule that "multi-column indexes are always better" or "column order doesn't matter".

## 13. ORDER BY and LIMIT: Indexes Can Avoid Sort

A common query:

```sql
SELECT
    order_id,
    ordered_at,
    total_amount
FROM plan_orders
WHERE customer_id = 42
ORDER BY ordered_at DESC, order_id DESC
LIMIT 5;
```

With only a single-column `customer_id` index, the database fetches the customer's orders and then runs **Sort**.

Create an index matching both filter and order:

```sql
CREATE INDEX plan_orders_customer_recent_idx
ON plan_orders (
    customer_id,
    ordered_at DESC,
    order_id DESC
);
```

Inspect:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id,
    ordered_at,
    total_amount
FROM plan_orders
WHERE customer_id = 42
ORDER BY ordered_at DESC, order_id DESC
LIMIT 5;
```

You may see an `Index Scan` providing ordered rows and a `Limit` stopping after five rows, with no separate `Sort` node.

### 13.1. No Sort Does Not Mean Zero Cost

An index may already be ordered appropriately, yet the engine still reads entries/rows, and the index incurs storage and maintenance costs.

### 13.2. ORDER BY Must Be Deterministic for Stable Pagination

Only writing:

```sql
ORDER BY ordered_at DESC
```

does not determine the relative order of two orders sharing the same `ordered_at`. For pagination, add a unique tie-breaker key such as `order_id DESC` to prevent unstable ordering among ties.

### 13.3. LIMIT Can Change the Plan

When only the top five rows are needed, the optimizer may favor an access path that produces early rows quickly. The same SQL without `LIMIT` may choose a different scan and sort strategy.

Never use a plan without `LIMIT` as a proxy for the plan with `LIMIT`.

---

## 14. Sort: Spotting Sorts and Disk Spills

An illustrative PostgreSQL plan fragment:

```text
Sort
  Sort Key: ordered_at DESC
  Sort Method: quicksort  Memory: 2100kB
  -> Seq Scan on plan_orders
```

Meaning:

- `Sort Key`: columns/expressions and sort directions.
- `Sort Method`: algorithm used during execution.
- `Memory`: memory reported for that operation.

If available memory is insufficient, you may see:

```text
Sort Method: external merge  Disk: 24000kB
```

This indicates a **sort spilling to temporary disk files**, usually worth investigating if sorting accounts for significant time or I/O.

### 14.1. work_mem Is Not a Global Database Memory Cap

In PostgreSQL, `work_mem` governs whether sort/hash operations stay in RAM. However, it can be allocated independently by **multiple nodes, multiple parallel workers, and multiple concurrent queries**.

Raising `work_mem` aggressively system-wide risks excessive RAM consumption.

### 14.2. How to Address Expensive Sorts

Depending on the case:

- Use an index matching `WHERE` + `ORDER BY`.
- Reduce input rows before sorting when semantically valid.
- Paginate properly.
- Remove unnecessary `DISTINCT`/`ORDER BY` clauses.
- Tune memory cautiously with testing under concurrent load.

Do not raise memory simply because you spot `Sort`: sorting a few hundred rows is completely normal.

### 14.3. Top-N and Sort

With `ORDER BY ... LIMIT N`, PostgreSQL can use a bounded top-N algorithm instead of sorting everything conventionally; `EXPLAIN ANALYZE` may display `top-N heapsort`.

Still, returning only N rows **does not mean** the database reads only N input rows; without an ordered access path, it may still inspect huge numbers of rows to identify the top N.

## 15. DISTINCT, GROUP BY, Aggregate, and HashAggregate

Query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    customer_id,
    COUNT(*) AS paid_order_count
FROM plan_orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

A plan might contain:

```text
HashAggregate
  Group Key: customer_id
  -> Seq Scan on plan_orders
       Filter: (status = 'PAID')
```

Or:

```text
GroupAggregate
  Group Key: customer_id
  -> Sort
       Sort Key: customer_id
       -> ...
```

### 15.1. HashAggregate

Builds a hash table to aggregate by group key. Effective when the number and size of groups fit well.

In `EXPLAIN ANALYZE`, you may see `Batches`, `Memory Usage`, and `Disk Usage` depending on version, settings, and whether aggregation spills from memory.

### 15.2. GroupAggregate

Typically leverages pre-sorted inputs or a `Sort` node. If rows arrive from an index in matching group order, a separate sort can be avoided.

### 15.3. COUNT(DISTINCT) Can Cost More Than COUNT(*)

`COUNT(DISTINCT customer_id)` must deduplicate the counted key. Execution may use sorting, hashing, or other techniques depending on the plan.

Never **drop DISTINCT just to save time** if the business logic requires unique customer counts. To optimize, pre-aggregate at the proper grain, materialize intermediate aggregates, or adjust the data model.

### 15.4. Group Count Estimates Matter

If the optimizer expects 10 groups when 100,000 actually exist, hash/sort costs and memory usage can diverge sharply from expectations.

Comparing estimated vs. actual rows on aggregate nodes along with memory usage helps catch this.

---

## 16. JOIN: Three Algorithm Families to Recognize

Three common types in PostgreSQL:

1. **Nested Loop Join**.
2. **Hash Join**.
3. **Merge Join**.

None is universally fastest in every scenario.

| Algorithm | Idea | Often Suitable When |
| --- | --- | --- |
| Nested Loop | For each outer row, probe matching inner rows | One side has few rows; inner side has an efficient index seek |
| Hash Join | Hash one side and probe with the other | Equality joins, moderately large datasets, sufficient memory |
| Merge Join | Read both sides in join-key order | Inputs are already sorted usefully or sorting cost is modest |

### 16.1. Nested Loop Is Not Inherently Bad

Example:

```text
Nested Loop
  -> Index Scan on plan_customers
       Index Cond: (customer_id = 42)
  -> Index Scan on plan_orders
       Index Cond: (customer_id = 42)
```

If the outer side has just one customer and the inner side probes via an index, this can be blazingly fast.

### 16.2. Nested Loop Becomes Problematic When Inner Loops Explode

Illustrative example:

```text
Nested Loop
  -> Seq Scan on plan_customers
       (actual rows=5000 loops=1)
  -> Index Scan on plan_orders
       (actual rows=12 loops=5000)
```

That is roughly **5,000 index probes**. This may still be fine, yet if each probe reads many heap pages or applies expensive filters, total I/O and duration can climb steeply.

Always **check `loops`** before concluding.

### 16.3. Hash Join

Example:

```text
Hash Join
  Hash Cond: (o.customer_id = c.customer_id)
  -> Seq Scan on plan_orders o
  -> Hash
       -> Seq Scan on plan_customers c
```

`Hash` builds the hash table for one side of the join. `Hash Cond` shows the join key.

If memory runs short, hash joins split into multiple batches and spill to temp files. `Batches` and buffer/temp stats help spot this.

### 16.4. Merge Join

Example:

```text
Merge Join
  Merge Cond: (o.customer_id = c.customer_id)
  -> Index Scan on plan_orders o
  -> Index Scan on plan_customers c
```

Both inputs must share compatible ordering. If not already sorted, the engine may insert `Sort` nodes.

A `Merge Join` has nothing to do with the SQL `MERGE INTO` statement; it is a **join execution algorithm**, completely distinct from DML MERGE.

## 17. Reading a JOIN Plan with Filter and Aggregate

Query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    c.region,
    COUNT(*) AS paid_orders,
    SUM(o.total_amount) AS revenue
FROM plan_orders AS o
JOIN plan_customers AS c
    ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
  AND o.ordered_at >= TIMESTAMP '2026-05-01'
GROUP BY c.region
ORDER BY revenue DESC;
```

A **structural illustration**, not predicting exact cost or time:

```text
Sort
  Sort Key: (sum(o.total_amount)) DESC
  -> HashAggregate
       Group Key: c.region
       -> Hash Join
            Hash Cond: (o.customer_id = c.customer_id)
            -> Seq Scan on plan_orders o
                 Filter: (
                   status = 'PAID'
                   AND ordered_at >= '2026-05-01'
                 )
            -> Hash
                 -> Seq Scan on plan_customers c
```

### 17.1. Questions to Ask at Each Node

**Seq Scan orders:** Does it read far too many orders compared to rows surviving the filter? Would a status/date index help?

**Seq Scan customers:** Is the customers table small? Is reading all of it to build the hash table reasonable?

**Hash Join:** Do estimated rows and actual rows diverge sharply? Are there multiple batches or temp spills?

**HashAggregate:** How many groups exist? Only four regions? Is memory sufficient?

**Sort:** If sorting only four regions, is it worth optimizing?

Do not waste time tuning a `Sort` node sorting four rows when the real cost lies in scanning tens of thousands of orders.

### 17.2. Look from Unselective Scans to Resource-Heavy Nodes

For reporting queries, typical areas to investigate are:

- Too many rows read prior to filtering.
- Joins causing row multiplication.
- Misestimated join cardinalities.
- Aggregating huge intermediate datasets.
- Sort/hash spills.
- Queries executed far too frequently.

### 17.3. LEFT JOIN and WHERE Placement

Never move a condition from `ON` to `WHERE` on a `LEFT JOIN` assuming it will make the plan faster. When the right table can produce `NULL`s, moving the filter can **change semantics** into an inner join.

Optimization must preserve exact semantics, not merely produce a "prettier" plan.

---

## 18. Cardinality Misestimation: Row Count Errors Are a Key Clue

**Cardinality** is the number of rows in an intermediate set or final result.

Illustrative plan:

```text
Nested Loop  (cost=... rows=5 ...)
  (actual time=... rows=80000 loops=1)
```

If the optimizer predicts **5** rows when **80,000** actually arrive, Nested Loop may no longer be appropriate.

Common causes include:

- Stale statistics.
- Skewed data distributions.
- Correlated columns treated as independent by the optimizer.
- Expressions/functions preventing statistics usage.
- Joins lacking constraints or uniqueness metadata.
- Query parameters causing a generic plan estimate to mismatch specific values.

### 18.1. Estimate/Actual Ratio

A practical diagnostic check:

\[
\text{estimation ratio} =
\frac{\max(\text{estimated rows},\ \text{actual rows})}
     {\max(1,\ \min(\text{estimated rows},\ \text{actual rows}))}.
\]

This is simply a **diagnostic metric defined by the analyst** to spot discrepancies quickly—not a standard field printed by PostgreSQL.

If estimated is 100 and actual is 10,000, the discrepancy is roughly **100x**.

### 18.2. Find Where the Discrepancy Begins

Do not inspect only the root node. Walk down the tree:

1. Does the mismatch already start at `Seq Scan` after filtering?
2. Or are scans accurate while a `Join` multiplies rows unexpectedly?
3. Or does `GROUP BY` have far more groups than predicted?
4. Does a rare/special parameter value skew estimates away from reality?

Where the discrepancy **starts** is usually more informative than where it peaks at the top of the tree.

### 18.3. Why Do Row Estimate Errors Cause Slow Plans?

Cardinality drives decisions on:

- Index scan vs. sequential scan.
- Nested loop vs. hash/merge join.
- Join build/probe table order.
- Whether to sort.
- Memory grants for hashes/sorts.
- Whether to launch parallel workers.

Inaccurate statistics can push the optimizer into a terrible execution strategy even when the SQL logic is completely sound.

## 19. ANALYZE: Refreshing Statistics Without Modifying Data

PostgreSQL:

```sql
ANALYZE plan_orders;
```

collects data statistics for the optimizer.

After bulk loading data, updating large batches, or shifting distributions, stale statistics can make estimates inaccurate.

### 19.1. Inspecting Column-Level Statistics

```sql
SELECT
    schemaname,
    tablename,
    attname,
    null_frac,
    n_distinct,
    most_common_vals
FROM pg_stats
WHERE tablename = 'plan_orders'
  AND attname IN ('customer_id', 'status', 'ordered_at');
```

`most_common_vals` displays frequent values when statistics have collected them, not a complete list of all values.

### 19.2. ANALYZE Does Not Guarantee Your Desired Plan

Better statistics give the optimizer better information, yet:

- An index may still not help.
- Cost/selectivity may still favor Seq Scan.
- Multi-column correlations may not be captured by single-column stats.
- Configuration settings and query shapes still influence plans.

Never run `ANALYZE` and declare optimization done; always **re-measure the plan and runtime**.

### 19.3. Raising Statistics Targets When Needed

PostgreSQL lets you tune the statistics target per column, for example:

```sql
ALTER TABLE plan_orders
ALTER COLUMN status
SET STATISTICS 500;

ANALYZE plan_orders;
```

Higher targets can improve estimates for some workloads while increasing collection/storage overhead. Do not set huge targets indiscriminately on every column.

### 19.4. Extended Statistics for Correlated Columns

When filters combine correlated columns, PostgreSQL offers `CREATE STATISTICS` for appropriate extended statistics objects.

Illustrative example:

```sql
CREATE STATISTICS plan_orders_customer_status_stats
    (dependencies, mcv)
ON customer_id, status
FROM plan_orders;

ANALYZE plan_orders;
```

Our sample dataset correlates `customer_id` and `status`. Extended statistics **can improve certain combined selectivity estimates** within PostgreSQL's supported scope; they do not automatically fix every multi-table join misestimation.

---

## 20. Sargability: Writing Predicates So Indexes Can Help

A predicate is called *sargable* when it can be evaluated efficiently by a suitable access structure, such as a range predicate on an indexed column.

### 20.1. Filtering by Timestamp Range

Less friendly to a standard index on `ordered_at`:

```sql
SELECT *
FROM plan_orders
WHERE DATE(ordered_at) = DATE '2026-05-01';
```

Half-open interval form:

```sql
SELECT *
FROM plan_orders
WHERE ordered_at >= TIMESTAMP '2026-05-01 00:00:00'
  AND ordered_at <  TIMESTAMP '2026-05-02 00:00:00';
```

With index:

```sql
CREATE INDEX plan_orders_ordered_at_idx
ON plan_orders(ordered_at);
```

the optimizer can use the date bounds directly as an `Index Cond`.

### 20.2. Why Avoid DATE(column) Here?

Applying a function to every column value can prevent a standard B-tree index on raw `ordered_at` from serving a simple range scan.

However, PostgreSQL supports **expression indexes**:

```sql
CREATE INDEX plan_orders_order_day_idx
ON plan_orders ((ordered_at::DATE));
```

under suitable conditions. So the accurate takeaway is not "every function in WHERE forbids indexes", but rather **query expressions must align with the designed index and operator class**.

### 20.3. Do Not Drop CASTs at the Cost of Timezone Semantics

If `ordered_at` is `TIMESTAMPTZ`, calendar-day conversion depends on timezone. Agree on the business timezone before comparing, rather than blindly dropping `DATE(...)` and shifting day boundaries.

### 20.4. LIKE and Indexes

`LIKE 'ABC%'` can leverage suitable indexes/operator classes/collations.

`LIKE '%ABC%'` cannot typically be optimized by standard B-trees like prefix searches; PostgreSQL offers alternatives such as trigram indexes (`pg_trgm`) when the workload demands it.

Never claim "LIKE always scans the table" or "adding any B-tree makes all LIKE queries fast".

## 21. Partial Indexes, Covering Indexes, and Composite Indexes

When reading plans, the goal is not merely having an index, but having **an index matching the query's predicates and output columns**.

### 21.1. Partial Indexes

If most queries only care about `PAID` orders:

```sql
CREATE INDEX plan_orders_paid_recent_idx
ON plan_orders(ordered_at DESC)
WHERE status = 'PAID';
```

Only rows matching the predicate are maintained inside the index.

A query:

```sql
SELECT order_id, ordered_at
FROM plan_orders
WHERE status = 'PAID'
  AND ordered_at >= TIMESTAMP '2026-05-01';
```

can leverage this index when the planner proves the query predicate implies the index predicate.

**Note:** With parameterized prepared statements and generic plans, the database may be unable to prove the predicate for arbitrary parameter values. Whether a partial index is chosen also depends on query shape and planning mode.

### 21.2. INCLUDE for Carrying Payload Columns

PostgreSQL:

```sql
CREATE INDEX plan_orders_customer_cover_idx
ON plan_orders(customer_id)
INCLUDE (total_amount, ordered_at);
```

Columns in `INCLUDE` can satisfy SELECT without fetching them from the heap, **yet do not guarantee an Index Only Scan**. MVCC visibility and query conditions still matter.

### 21.3. Composite Indexes

```sql
CREATE INDEX plan_orders_status_date_customer_idx
ON plan_orders(status, ordered_at, customer_id);
```

may fit an equality status condition plus a date range, depending on the query.

Still, adding wide composite indexes can:

- Consume storage space.
- Increase write overhead.
- Offer little value to queries lacking the leading prefix columns.
- Overlap with existing indexes.

Use `EXPLAIN` to test against a **real query workload**, rather than judging an index by column count.

---

## 22. BUFFERS: Inspecting Page Access Activity

PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM plan_orders
WHERE customer_id = 42;
```

A node may print:

```text
Buffers: shared hit=120 read=8
```

This reports **PostgreSQL buffer activity**, invaluable for I/O analysis.

### 22.1. shared hit

The requested buffer was already in PostgreSQL's shared buffer cache.

It does **not** mean "zero resource cost": CPU work, memory access, and other overhead still occur.

### 22.2. shared read

The buffer had to be read into PostgreSQL's shared buffer cache. That page might already sit in the **OS filesystem cache**, so `read` counts do not correspond 1-to-1 with physical disk reads.

### 22.3. shared dirtied and written

Where applicable, the plan may report buffers dirtied or written according to instrumentation rules.

Do not see `written=0` and conclude a DML statement causes no persistent disk writes; WAL writes, checkpoints, and dirty buffer flushing operate on their own schedules.

### 22.4. temp read/written

If sorting or hashing needs temporary files, PostgreSQL may report:

```text
Buffers: temp read=... written=...
```

Combined with `Sort Method: external merge` or hash batching, this signals insufficient memory for intermediate operations.

### 22.5. Parent Node Buffers Can Include Child Work

Buffer counts on parent nodes are **cumulative** over their subtrees. Never add `shared hit` across every node to get total query buffers—you will double-count.

Use these figures to **pinpoint which subtree generates heavy buffer activity**.

## 23. I/O Timing, WAL, and Other PostgreSQL Options

Helpful options:

```sql
EXPLAIN (
    ANALYZE,
    BUFFERS,
    VERBOSE,
    SETTINGS,
    WAL,
    SUMMARY
)
SELECT *
FROM plan_orders
WHERE customer_id = 42;
```

### 23.1. VERBOSE

Displays extra details such as each node's output column list and schema/alias names in some cases. Useful when plans involve many similarly named tables or columns.

### 23.2. SETTINGS

Shows planner-relevant configuration parameters differing from defaults per PostgreSQL rules.

It is not a complete dump of **every** server setting.

### 23.3. WAL

**Write-Ahead Log** metrics can help when explaining DML statements or queries generating WAL where supported.

A normal `SELECT` does not imply significant WAL activity. Do not assume `WAL` is always meaningful for read-only queries.

### 23.4. I/O Timings

PostgreSQL offers I/O timing settings such as `track_io_timing`, depending on version and permissions.

When enabled, plans can report read/write I/O durations. Detailed timing can add measurement overhead, so follow your system's operational guidelines.

### 23.5. FORMAT JSON/YAML/XML

PostgreSQL can emit structured formats:

```sql
EXPLAIN (FORMAT JSON)
SELECT *
FROM plan_orders
WHERE customer_id = 42;
```

JSON format is convenient for saving plans, automated diffing, or visual plan viewers. Never write fragile parsers relying on whitespace indentation in text output if tooling needs stability.

### 23.6. EXPLAIN Output Can Contain Sensitive Data

A plan including SQL parameters or literals can expose search values, sensitive table names, or schema details. Before sharing plans in tickets or public chats, redact or mask sensitive values while keeping structural details intact.

---

## 24. Parallel Query: Why Do Gather and Gather Merge Appear?

For sufficiently large queries in supporting environments, PostgreSQL can pick parallel plans.

Illustrative example:

```text
Finalize Aggregate
  -> Gather
       Workers Planned: 2
       Workers Launched: 2
       -> Partial Aggregate
            -> Parallel Seq Scan on plan_orders
```

Nodes:

- `Parallel Seq Scan`: multiple workers scan data in parallel.
- `Partial Aggregate`: each worker computes partial aggregates.
- `Gather`: collects rows from workers back to the leader process.
- `Finalize Aggregate`: combines partial aggregates.
- `Gather Merge`: collects parallel streams while preserving sort order where applicable.

### 24.1. Parallel Does Not Always Mean Faster

Parallelism has overhead:

- Spawning and coordinating workers.
- Passing and merging tuples.
- CPU and memory pressure.
- I/O contention.
- Parallel-safety limits on functions/expressions.

Small queries can actually slow down if forced parallel.

### 24.2. Workers Planned vs. Workers Launched

The optimizer may plan for 2 workers, yet at runtime fewer workers may launch due to system resource caps. Inspect both numbers whenever they appear.

### 24.3. Be Careful Summing Worker Times

Workers run **concurrently**, so summing individual worker times cannot be compared directly to overall query wall-clock time. Read parallel plans and profiles according to parallel execution semantics.

## 25. JIT Compilation and Execution Plans

Certain PostgreSQL versions/configurations may display a `JIT` section in `EXPLAIN ANALYZE` when JIT compilation triggers.

JIT can accelerate CPU-heavy expressions yet carries **compilation overhead**. Short queries may see no net gain.

If JIT time stands out:

1. Check whether the query is expression/CPU-intensive.
2. Check execution frequency and data size.
3. Compare against total `Execution Time`.
4. Test options in a staging environment—never disable JIT globally from a single plan.

Not every DBMS prints JIT metrics like PostgreSQL, and not every plan invokes JIT.

---

## 26. LIMIT, OFFSET, and Why "Just Fetch 20 Rows" Isn't Always Cheap

Query:

```sql
SELECT order_id, ordered_at
FROM plan_orders
ORDER BY ordered_at DESC
LIMIT 20 OFFSET 50000;
```

May have to locate and walk the **first 50,020 rows** in order before discarding 50,000 of them.

Even with an index supporting the sort order, a very deep `OFFSET` can still be expensive.

### 26.1. Observing in the Plan

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at
FROM plan_orders
ORDER BY ordered_at DESC
LIMIT 20 OFFSET 50000;
```

Inspect the child node below `Limit`: it may emit far more than 20 rows to feed the skipped offset.

### 26.2. Keyset Pagination

If the app navigates to the next page using ordered keys:

```sql
SELECT order_id, ordered_at
FROM plan_orders
WHERE (ordered_at, order_id)
      < (TIMESTAMP '2026-05-10 12:00:00', 40000)
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20;
```

with index:

```sql
CREATE INDEX plan_orders_cursor_idx
ON plan_orders(ordered_at DESC, order_id DESC);
```

can avoid skipping tens of thousands of rows like deep `OFFSET`, provided pagination contracts and filters match.

### 26.3. Keyset Does Not Equal a Fixed Snapshot

When rows are inserted or modified between page fetches, keyset pagination navigates steadily by key yet **does not freeze the entire list** at one point-in-time snapshot. If strict point-in-time report consistency is required, address isolation/snapshots separately.

## 27. Subqueries, CTEs, and Execution Plans

CTEs often make SQL easier to read:

```sql
WITH paid_orders AS (
    SELECT *
    FROM plan_orders
    WHERE status = 'PAID'
)
SELECT customer_id, COUNT(*)
FROM paid_orders
GROUP BY customer_id;
```

However, do not assume:

> "CTEs always create temporary tables and the database always executes CTEs first."

In modern PostgreSQL, a non-recursive, side-effect-free SELECT CTE can be **inlined/folded** in many cases, depending on reference count and conditions.

### 27.1. MATERIALIZED and NOT MATERIALIZED

PostgreSQL supports:

```sql
WITH paid_orders AS MATERIALIZED (
    SELECT *
    FROM plan_orders
    WHERE status = 'PAID'
)
SELECT COUNT(*)
FROM paid_orders;
```

and where appropriate:

```sql
WITH paid_orders AS NOT MATERIALIZED (
    SELECT *
    FROM plan_orders
    WHERE status = 'PAID'
)
SELECT COUNT(*)
FROM paid_orders;
```

These control optimization folding and CTE result sharing—they are not magic keywords to "force things faster".

### 27.2. Read the Plan Instead of Guessing About CTEs

Use `EXPLAIN` to check:

- Is there a `CTE Scan`?
- Where are filter predicates pushed down?
- Is there substantial materialization overhead?
- Is the CTE row count excessive?

A clean-looking CTE is not automatically cheap; a long CTE is not automatically slow.

### 27.3. Subqueries Can Be Transformed

The optimizer can rewrite `EXISTS` into a semi-join, push predicates into subqueries, or reorder joins when semantics allow. Never conclude "SQL with a subquery runs row-by-row" without reading the plan.

---

## 28. Controlled Before/After Optimization Experiments

When investigating a slow query, never change five things at once and lose track of which change helped.

### Step 1: Lock Down the Real Query

Record:

- Exact SQL and concrete parameters.
- Expected result row count.
- DBMS and version.
- Current index and statistics state.
- Data and load in the test environment.

### Step 2: Capture a Baseline

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, total_amount
FROM plan_orders
WHERE customer_id = 42;
```

Record the plan, execution time, buffers, and actual rows.

### Step 3: State a Hypothesis

Example:

> "Seq Scan is reading 60,000 orders to return 12 orders for one customer; an index on customer_id should reduce pages read."

### Step 4: Make Exactly One Change

```sql
CREATE INDEX plan_orders_customer_test_idx
ON plan_orders(customer_id);
```

If a similar index already exists, do not duplicate it.

### Step 5: Re-Measure

Re-run with the **exact same parameters**, comparing:

- How did the plan change?
- Is total runtime faster across multiple runs?
- How did shared hit/read change?
- Did write workloads suffer extra overhead?

### Step 6: Evaluate System-Wide Impact

An index that speeds up SELECT can slow down bulk INSERTs or consume storage. Balance against the whole workload, not a single isolated query.

### 28.1. Why Run Multiple Times?

The first run may hit cold buffers/cache, while later runs hit warm cache. Background load, CPU scheduling, and I/O jitter also cause timing variance.

Take multiple measurements under comparable conditions and look at trends. Never claim a 5% improvement if the gap is smaller than normal variance.

### 28.2. Avoid Focusing Solely on Execution Time

A query might finish faster on a warm cache yet touch more pages, adding I/O pressure for concurrent workloads. Measure buffers, CPU where available, concurrency, and execution frequency.

---

## 29. SQL Server: Estimated Execution Plan and Actual Execution Plan

SQL Server provides mature execution-plan tooling in SQL Server Management Studio (SSMS).

Common workflows in SSMS:

- **Display Estimated Execution Plan** (typically Ctrl+L): retrieves the estimated plan without executing the selected query.
- **Include Actual Execution Plan** (typically Ctrl+M, then Execute): executes the query and shows runtime plan details.
- Query DMVs and Query Store when inspecting historical workloads.

### 29.1. Corresponding Operators

| SQL Server Operator | Rough PostgreSQL Equivalent |
| --- | --- |
| Table Scan | Heap table scan |
| Clustered Index Scan | Scan of the clustered index structure |
| Clustered Index Seek | Key seek on the clustered index |
| Index Seek | Key seek on a nonclustered index |
| Key Lookup | Base-table/clustered-index lookup for missing columns after an index seek |
| Nested Loops | Nested Loop Join |
| Hash Match | Hash Join or hash aggregate depending on context |
| Merge Join | Merge Join |
| Sort | Sort |
| Stream Aggregate | Aggregate over pre-sorted input |
| Hash Match (Aggregate) | Hash-based aggregate |
| Parallelism | Data exchange across parallel workers |

**Do not treat operators across two engines as identical in every detail.** SQL Server has distinct clustered index, key lookup, and execution properties.

### 29.2. Estimated Rows vs. Actual Rows

In an actual plan, inspect estimated vs. actual rows per operator. Large discrepancies can lead to:

- Suboptimal join choice.
- Under- or over-allocated memory grants.
- Repeated key lookups.
- Sort/hash spills.

The same diagnostic principles apply as in PostgreSQL, despite different UI and optimizer internals.

### 29.3. Estimated Subtree Cost Is Not Real Time

In SSMS, operator "cost" percentages are based on **relative estimated cost**. Never conclude "an operator showing 80% cost definitely takes 80% of actual runtime".

Use runtime statistics, actual rows, reads, CPU, and duration to identify root causes.

## 30. SQL Server: SHOWPLAN_XML and STATISTICS IO/TIME

To view the estimated plan as XML:

```sql
SET SHOWPLAN_XML ON;
GO

SELECT
    order_id,
    customer_id,
    amount
FROM dbo.orders
WHERE customer_id = 42;
GO

SET SHOWPLAN_XML OFF;
GO
```

This example targets **SSMS/sqlcmd**; `GO` is a **client batch separator**, not a T-SQL statement understood natively by JDBC.

With `SHOWPLAN_XML ON`, SQL Server returns the plan instead of executing the query in eligible batches.

### 30.1. STATISTICS IO

```sql
SET STATISTICS IO ON;

SELECT
    order_id,
    customer_id,
    amount
FROM dbo.orders
WHERE customer_id = 42;

SET STATISTICS IO OFF;
```

`STATISTICS IO` output reports logical reads, physical reads, and related metrics per table/object.

### 30.2. STATISTICS TIME

```sql
SET STATISTICS TIME ON;

SELECT
    order_id,
    customer_id,
    amount
FROM dbo.orders
WHERE customer_id = 42;

SET STATISTICS TIME OFF;
```

Useful for viewing CPU and elapsed time metrics in appropriate contexts.

### 30.3. Combining with Actual Execution Plan

For thorough investigation:

1. Capture the actual execution plan.
2. Compare estimated vs. actual rows per operator.
3. Inspect index seeks/scans and key lookups.
4. Inspect memory grants, spills, and warnings.
5. Check `STATISTICS IO` and `STATISTICS TIME`.
6. Check parameter values/plan cache if behavior varies by parameter.

### 30.4. Parameter Sniffing and the Plan Cache

A stored procedure can be compiled and optimized for the parameter values passed on initial compilation. With skewed data, a cached plan may fly for one parameter while crawling for another.

Do not rush to add indexes just because one stored procedure run was slow: inspect cached plans, actual parameters, and data skew.

---

## 31. MySQL: Traditional Tabular EXPLAIN

MySQL supports:

```sql
EXPLAIN
SELECT
    order_id,
    customer_id,
    amount
FROM orders
WHERE customer_id = 42;
```

A tabular `EXPLAIN` output commonly contains columns such as:

| Column | Meaning |
| --- | --- |
| `id` | Identifier of the SELECT component in the plan |
| `select_type` | SELECT type in MySQL's representation |
| `table` | Table/source being processed |
| `type` | Access type, e.g., `ALL`, `range`, `ref`, `eq_ref`, `const` |
| `possible_keys` | Candidate indexes considered |
| `key` | Chosen index, if any |
| `key_len` | Index key length used as reported by MySQL |
| `ref` | Column/constant matched against the key |
| `rows` | Estimated rows examined at that step |
| `filtered` | Estimated percentage surviving after filter conditions |
| `Extra` | Additional notes, e.g., filtering, sorting, temp tables, index coverage |

### 31.1. type=ALL

Usually indicates a full table scan; conceptually close to `Seq Scan` though details differ from PostgreSQL.

### 31.2. type=ref / eq_ref

Usually indicates index lookup matching a constant or join column. `eq_ref` typically corresponds to unique/primary key lookups where appropriate.

### 31.3. type=range

Usually indicates reading one or more index ranges, for instance:

```sql
WHERE ordered_at >= '2026-05-01'
  AND ordered_at < '2026-06-01'
```

when a suitable index exists and the optimizer chooses it.

### 31.4. possible_keys Differs from key

An index appearing in `possible_keys` **does not mean the optimizer used it**. Check `key` and the described access path.

### 31.5. Extra: Using filesort

`Using filesort` indicates MySQL is using a sorting algorithm outside a matching index order. **It does not automatically mean sorting occurred on disk**; it is MySQL's internal mechanism name and may run entirely in memory.

`Using temporary` is similarly a signal to inspect query structure and intermediate processing, not automatic proof of an error.

## 32. MySQL: FORMAT=JSON and EXPLAIN ANALYZE

MySQL can output JSON:

```sql
EXPLAIN FORMAT=JSON
SELECT
    order_id,
    customer_id,
    amount
FROM orders
WHERE customer_id = 42;
```

In MySQL **8.0.18 and newer**, `EXPLAIN ANALYZE` for supported statements **executes the query** and reports runtime metrics, usually in a tree representation.

```sql
EXPLAIN ANALYZE
SELECT
    order_id,
    customer_id,
    amount
FROM orders
WHERE customer_id = 42;
```

Illustrative output excerpt:

```text
-> Index lookup on orders using idx_customer
   (customer_id=42)
   (cost=... rows=...)
   (actual time=... rows=... loops=...)
```

### 32.1. EXPLAIN ANALYZE Does Not Merely "Explain"

It **runs the query** to measure it. Do not apply keywords or rules blindly to `UPDATE`/`DELETE` across MySQL versions without checking documentation for supported statements.

### 32.2. Interpret Fields Using MySQL Semantics

Although outputs show `cost`, `rows`, `actual time`, and `loops` conceptually resembling PostgreSQL, the optimizer's cost calculations and instrumentation mechanics **differ**. Never compare "cost 100 in PostgreSQL" directly against "cost 100 in MySQL".

### 32.3. MariaDB Does Not Mirror Every MySQL Syntax

MariaDB has execution-analysis commands like `ANALYZE FORMAT=JSON SELECT ...` depending on version, yet syntax and output structure differ from MySQL.

If working with both, consult each product's exact documentation; do not assume `EXPLAIN ANALYZE` is a uniform cross-engine interface.

---

## 33. SQLite: EXPLAIN QUERY PLAN

SQLite provides a relatively concise plan view:

```sql
EXPLAIN QUERY PLAN
SELECT
    order_id,
    customer_id,
    amount
FROM orders
WHERE customer_id = 42;
```

Rows typically include a `detail` description, illustratively:

```text
SCAN orders
```

or when a suitable index exists:

```text
SEARCH orders USING INDEX idx_orders_customer
  (customer_id=?)
```

### 33.1. SCAN and SEARCH

- `SCAN`: generally reads a dataset sequentially.
- `SEARCH`: generally locates rows by predicate via a matching index/access path.

Note that `SCAN` can also appear when SQLite **scans an index**, not exclusively when scanning a base table.

### 33.2. USE TEMP B-TREE FOR ORDER BY

If a query needs sorting without leveraging index order, SQLite may report:

```text
USE TEMP B-TREE FOR ORDER BY
```

That signals a reason to inspect `ORDER BY`, indexes, and result size.

Similar notes may appear for `GROUP BY`/`DISTINCT` when temporary structures are needed.

### 33.3. EXPLAIN Differs from EXPLAIN QUERY PLAN

SQLite's:

```sql
EXPLAIN
SELECT ...
```

outputs **SQLite virtual machine opcodes**, far lower-level and completely different from a high-level plan tree.

To start reading index access paths, use:

```sql
EXPLAIN QUERY PLAN
SELECT ...
```

### 33.4. Output Format Is Not a Frozen API

SQLite warns that `EXPLAIN QUERY PLAN` output formatting can change between releases. Do not build brittle long-term parsers matching exact description strings without compatibility handling.

### 33.5. SQLite Statistics

`ANALYZE` and mechanisms like `PRAGMA optimize` by version help equip the optimizer with useful statistics. Do not copy PostgreSQL's `ANALYZE plan_orders` and assume all DBMSs share identical metadata rules.

## 34. Oracle: EXPLAIN PLAN and DBMS_XPLAN

Oracle provides:

```sql
EXPLAIN PLAN FOR
SELECT
    order_id,
    customer_id,
    amount
FROM orders
WHERE customer_id = 42;
```

Then display the estimated plan:

```sql
SELECT *
FROM TABLE(DBMS_XPLAN.DISPLAY);
```

Output typically includes columns such as:

- `Id`.
- `Operation`.
- `Name`.
- `Rows`.
- `Bytes`.
- `Cost`.
- Estimated `Time` where present.

### 34.1. EXPLAIN PLAN Is Not Necessarily the Runtime Plan

An estimated plan from `EXPLAIN PLAN` can differ from the plan actually executed, especially when bind peeking, adaptive features, or session settings affect plan selection.

To investigate real queries, Oracle offers facilities to inspect **executed cursors** and runtime metrics.

### 34.2. DBMS_XPLAN.DISPLAY_CURSOR

An Oracle example when appropriate plan statistics gathering is enabled:

```sql
SELECT /*+ gather_plan_statistics */
    order_id,
    customer_id,
    amount
FROM orders
WHERE customer_id = 42;

SELECT *
FROM TABLE(
    DBMS_XPLAN.DISPLAY_CURSOR(
        NULL,
        NULL,
        'ALLSTATS LAST'
    )
);
```

`ALLSTATS LAST` can display columns like **E-Rows** (estimated rows) and **A-Rows** (actual rows) when plan statistics are collected and the matching cursor is selected.

**Operational note:** If other SQL runs in between or the client tool emits implicit statements, default cursor arguments may point to the wrong statement. When certainty is needed, pass the exact `SQL_ID`/child cursor with appropriate privileges.

### 34.3. Notable Indicators

- `TABLE ACCESS FULL`: full table scan.
- `INDEX RANGE SCAN`: index range read.
- `INDEX UNIQUE SCAN`: unique index lookup.
- `NESTED LOOPS`, `HASH JOIN`, `MERGE JOIN`.
- `SORT GROUP BY` or `HASH GROUP BY`.

Operator names differ from PostgreSQL, yet the methodology—checking **estimated rows, actual rows, data access paths, and join strategies**—applies directly.

### 34.4. Oracle Cost Is Also Not Wall-Clock Time

Oracle cost is computed by Oracle's cost model and cannot be compared numerically against PostgreSQL or MySQL costs.

---

## 35. Quick Cross-DBMS Tool Comparison

| Need | PostgreSQL | MySQL 8+ | SQL Server | SQLite | Oracle |
| --- | --- | --- | --- | --- | --- |
| Estimated plan | `EXPLAIN SELECT` | `EXPLAIN SELECT` | Estimated Execution Plan / `SHOWPLAN_XML` | `EXPLAIN QUERY PLAN` | `EXPLAIN PLAN FOR` |
| Plan with actual stats | `EXPLAIN ANALYZE` | `EXPLAIN ANALYZE` (supported versions) | Actual Execution Plan | No direct built-in equivalent interface | `DBMS_XPLAN.DISPLAY_CURSOR` with runtime stats |
| Structured plan output | `FORMAT JSON` | `FORMAT=JSON` | Showplan XML | EQP table or EXPLAIN opcodes | DBMS_XPLAN / cursor metadata |
| Logical reads / buffers | `BUFFERS` | Engine-specific metrics/tools | `STATISTICS IO` and plan | Separate measurement/profiling tools | Buffer gets via runtime stats |
| CPU / timing | `ANALYZE`, I/O timing where enabled | `EXPLAIN ANALYZE`, Performance Schema | `STATISTICS TIME`, actual plan, Query Store | Timing from app/tool | Runtime stats, SQL Monitor/AWR by license/privileges |
| Optimizer statistics | `ANALYZE` | `ANALYZE TABLE` | Auto/update statistics | `ANALYZE`/`PRAGMA optimize` | `DBMS_STATS` |
| Identifying active index | `Index Scan`/`Index Cond` | `key`/`type` | Index Seek/Scan/Lookup | `SEARCH ... USING INDEX` | INDEX ... SCAN |

**General rule:** You can transfer the skill of **reading plan trees and comparing estimates vs. actuals** across DBMSs, but never mechanically transfer syntax, operator names, or cost units.

## 36. A Good Plan in Staging May Not Be Good in Production

Many factors differ:

- Production tables are thousands of times larger.
- Data is skewed across regions/tenants or includes extreme "whale" customers.
- Indexes differ.
- Statistics differ.
- RAM, storage, CPU, and concurrency differ.
- Query parameters differ.
- Partitioning, RLS, triggers, and computed columns differ.
- Transaction isolation and write workloads differ.

### 36.1. A Rare Parameter vs. a Common Parameter

Production example:

```sql
WHERE tenant_id = :tenant_id
```

If one tenant has 10 rows and another has 10 million rows, those two values may warrant completely different plans.

Measure plans using **representative parameters for each segment**, not just a lightweight test case.

### 36.2. Lesson Indexes Are Not a Recommendation to Create All of Them

This lesson shows many `CREATE INDEX` statements to illustrate possibilities. **Never create all of them on a production table** simply because they appear here.

Select indexes based on workload, read/write balance, storage, and measured results.

### 36.3. Optimizing One Query Can Slow Down Another

For instance, a new index might switch query A to a faster index scan while adding noticeable overhead to bulk INSERTs. Always evaluate the whole system.

---

## 37. Plan Signals Worth Investigating First

| Signal | Potential Cause | Next Step to Inspect |
| --- | --- | --- |
| Large `Seq Scan`, filter drops nearly all rows | Missing suitable index or non-sargable condition | Selectivity, index, sargability, time, and buffers |
| `Index Scan` still reads many heap pages | Unselective index or missing non-key columns | Covering/composite index, selectivity |
| `Index Only Scan` has high `Heap Fetches` | Visibility map / MVCC or recent writes | VACUUM/maintenance, heap fetches |
| Inner side of Nested Loop has huge `loops` | Large outer side, repeated inner probes | Join cardinality, inner index, alternative join algorithm |
| Estimate 10 vs. actual 1,000,000 | Skewed stats, correlation, or query shape | `ANALYZE`, extended stats, parameters |
| Sort shows `external merge Disk` | Sort spill | Input row count, ordering index, `work_mem` |
| Hash shows multiple batches / disk | Hash spill, memory limit | Cardinality, hash input size, memory, and query |
| Large `Rows Removed by Filter` | Reading many candidates then discarding | Predicates and index choice |
| Large `Rows Removed by Index Recheck` | Lossy bitmap / recheck | Bitmap memory, selectivity |
| High `Buffers shared read` | Loading many pages into shared buffers | Warm/cold cache, access path, data volume |
| `Gather` launches fewer `Workers Launched` than planned | Worker pool exhaustion / system load | Configuration, concurrency, resources |
| Large Planning Time relative to Execution Time | Complex planning / query complexity | Query simplification, plan reuse where safe |
| Low server Execution Time yet slow application | Overhead outside server execution | Network, transfer, ORM, client, lock waits, pool |
| Second run fast, first run slow | Cold vs. warm cache | Buffers, reads, repeated measurements |
| `LIMIT 20` yet child reads huge row counts | Sort or deep OFFSET | Ordering index, keyset pagination |

**Evidence-based diagnosis:** These signals are **investigation leads**, not automatic verdicts that the plan is wrong.

## 38. Common Mistakes When Reading EXPLAIN

### 38.1. Treating Cost as Milliseconds

Wrong: "cost=500 means it takes 500 ms."

Right: cost is an **optimizer model unit**; measure actual runtime to know real duration.

### 38.2. Treating Seq Scan as an Absolute Error

Wrong: "The query has a Seq Scan so we must create an index."

Right: sequential scanning can be optimal when reading most of a table or on very small tables.

### 38.3. Looking Only at the Root Node

Wrong: "Aggregate is slow because it's at the top."

Right: inspect child nodes, input row counts, buffers, and which operation actually consumes the work.

### 38.4. Summing Node Timings

Wrong: "Node A took 5 ms and B took 5 ms, so the query took 10 ms."

Right: nodes have parent–child nesting where parent timings include children; parallel execution and loops also invalidate naive addition.

### 38.5. Ignoring loops on Inner Nodes

Wrong: "The node takes only 0.05 ms so it doesn't matter."

Right: if it executes 50,000 loops, inspect total cumulative work.

### 38.6. Running EXPLAIN ANALYZE DELETE on Production "Just to Look"

Wrong: thinking it is read-only; it **executes the DELETE**.

Right: use plain `EXPLAIN` when you do not want execution; measure DML only where authorized and protected.

### 38.7. Skipping Measurement After Adding an Index

Wrong: "Index creation succeeded, so the query is fast now."

Right: compare plans, runtimes, buffers, and overall workload impact.

### 38.8. Forcing Index Usage at Any Cost

Wrong: "Index Seek/Index Scan is always faster than Table Scan."

Right: heavy random I/O, repeated key lookups, and large result fractions can make index paths slower.

### 38.9. Ignoring Estimation Errors

Wrong: "Estimated rows is tiny so Nested Loop must be great."

Right: inspect Actual Rows, especially where joins multiply data.

### 38.10. Comparing Costs Across Different DBMSs

Wrong: "PostgreSQL cost 100 beats MySQL cost 200."

Right: the two cost models are completely different; compare real execution performance under equivalent conditions.

### 38.11. Assuming Existing Indexes Force Optimizer Usage

Wrong: "An index exists yet the plan ignores it, so the optimizer is broken."

Right: the index may not fit, the filter may be too broad, statistics may be off, or scanning may be cheaper.

### 38.12. Concluding from a Single Run

Wrong: "The new version was 2 ms faster on one run, so it's definitely better."

Right: run multiple trials, accounting for cache state, background load, and concurrency.

---

## 39. Guided Practice Exercises

PostgreSQL exercises use `plan_customers` and `plan_orders` from Section 4. Plan output details vary across machines, so exercises focus on **how to read and explain**, rather than demanding verbatim stdout strings.

### Exercise 1. Getting the Estimated Plan

**Task:** Print the plan for finding customer 42's orders without executing the SELECT for timing.

```sql
EXPLAIN
SELECT order_id, total_amount
FROM plan_orders
WHERE customer_id = 42;
```

**Reading hint:** inspect the scan type, estimated `rows`, and `Filter`/`Index Cond`.

### Exercise 2. Measuring Time and Buffers

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, total_amount
FROM plan_orders
WHERE customer_id = 42;
```

**Reading hint:** compare estimated `rows` with `actual rows`, inspect `Execution Time`, and check `shared hit/read`.

### Exercise 3. Customer 42's Order Count

The dataset generates 60,000 orders distributed round-robin across 5,000 customers.

**Answer:** each customer has **12 orders**, so customer 42 has 12 rows before additional status/date filters.

### Exercise 4. 60,000 Rows Scanned to Return 12 Rows

A Seq Scan reads the 60,000-order table and filters `customer_id=42`.

**Question:** roughly how many rows are discarded by the filter?

**Answer:** `60000 - 12 = 59988`, assuming the entire table is scanned without other filters or early-stop optimizations. This illustrates a very selective filter.

### Exercise 5. Choosing an Index for Customer Lookups

```sql
CREATE INDEX plan_orders_customer_practice_idx
ON plan_orders(customer_id);
```

**Hint:** run `EXPLAIN (ANALYZE, BUFFERS)` before and after, comparing `Index Cond`, buffers, and runtime. If you already created a `customer_id` index in an earlier section, avoid duplicating it.

### Exercise 6. Why Didn't Index Scan Appear?

**Question:** you created an index on `status`, yet `WHERE status='PAID'` still uses Seq Scan.

**Answer:** roughly 60% of orders are PAID; the optimizer may estimate Seq Scan as cheaper than index traversal + reading most of the table. Measure rather than assuming a bug automatically.

### Exercise 7. Reading Cost

```text
Index Scan ... (cost=0.29..18.00 rows=12 width=24)
```

**Question:** does 18.00 mean 18 ms?

**Answer:** no. It is total **estimated cost** in PostgreSQL's internal model units.

### Exercise 8. Reading rows and loops

```text
(actual time=0.010..0.020 rows=4 loops=250)
```

**Question:** approximately how many rows did the node emit across all loops?

**Answer:** roughly `4 × 250 = 1000` rows; minor differences can occur because `rows` is a rounded per-loop average.

### Exercise 9. Comparing Estimate and Actual

```text
(cost=... rows=5 ...)
(actual time=... rows=5000 loops=1)
```

**Question:** what should you investigate?

**Answer:** a **1000x** estimation error. Check statistics, data skew, column correlations, predicates, and upstream joins/filters feeding the node.

### Exercise 10. Reading Index Conditions

```text
Index Scan ...
  Index Cond: (customer_id = 42)
  Filter: (total_amount > 500)
```

**Answer:** the index narrows by `customer_id`; the amount condition is checked as an additional filter on that node. It does not mean the index failed to work.

### Exercise 11. Optimizing ORDER BY LIMIT

**Task:**

```sql
SELECT order_id, ordered_at
FROM plan_orders
WHERE customer_id = 42
ORDER BY ordered_at DESC, order_id DESC
LIMIT 5;
```

**Index suggestion:**

```sql
CREATE INDEX plan_orders_customer_sort_practice_idx
ON plan_orders(
    customer_id,
    ordered_at DESC,
    order_id DESC
);
```

**Answer guideline:** can eliminate a separate Sort node when the optimizer picks the ordered index path.

### Exercise 12. What Is External Merge Disk?

```text
Sort Method: external merge  Disk: 8192kB
```

**Answer:** the sort operation spilled to temporary disk files under sort mechanics, worth investigating if slow. Do not immediately raise `work_mem` globally without testing.

### Exercise 13. Small or Large Nested Loop?

```text
Nested Loop
  -> ... (actual rows=1 loops=1)
  -> Index Scan ... (actual rows=12 loops=1)
```

**Answer:** this example is tiny, so Nested Loop can be completely optimal. Never declare a plan slow from the operator name alone.

### Exercise 14. Nested Loop Invoking Inner Side Too Many Times

```text
Nested Loop
  -> ... (actual rows=100000 loops=1)
  -> Index Scan ... (actual rows=1 loops=100000)
```

**Answer:** roughly 100,000 inner probes occurred. Inspect total I/O, runtime, estimates, pages touched, and whether another join algorithm fits better.

### Exercise 15. Distinguishing Hash Join and HashAggregate

**Answer:** `Hash Join` uses hashing to **join two inputs** on matching keys; `HashAggregate` uses hashing to **aggregate by groups**. Both say Hash, yet they perform completely different roles.

### Exercise 16. DML and EXPLAIN ANALYZE

**Question:** is it safe to run `EXPLAIN ANALYZE DELETE FROM plan_orders` on a real table thinking it only previews the plan?

**Answer:** no. In PostgreSQL, `EXPLAIN ANALYZE` **executes the DELETE**. Use `EXPLAIN DELETE` to preview estimates; measure real execution only in authorized environments with proper transaction safety and awareness of side effects.

### Exercise 17. Choosing an Index for Date Filters

**Task:**

```sql
SELECT COUNT(*)
FROM plan_orders
WHERE ordered_at >= TIMESTAMP '2026-05-01'
  AND ordered_at < TIMESTAMP '2026-06-01';
```

**Hint:** try index `(ordered_at)`; inspect `Index Cond`, rows, and buffers. Do not index every column merely because it appears in WHERE.

### Exercise 18. Why Can DATE(ordered_at) Be Disadvantageous?

**Answer:** a standard B-tree index on `ordered_at` may not be usable as a range index when filtering via `DATE(ordered_at)`. Write a half-open interval or consider an expression index if required by the workload.

### Exercise 19. Index Only Scan with Non-Zero Heap Fetches

**Answer:** PostgreSQL may still visit the heap to verify MVCC visibility when the visibility map does not guarantee all-visible pages. `Index Only Scan` does not promise **0** heap accesses.

### Exercise 20. MySQL Shows possible_keys Yet key Is NULL

**Answer:** MySQL considered candidate indexes yet chose none for that step's access path. Inspect `type`, `rows`, `Extra`, and workload; never assume an index in `possible_keys` was actually used.

### Exercise 21. SQL Server Estimated Cost 90%

**Question:** an operator shows 90% estimated cost. Does it definitely take 90% of query runtime?

**Answer:** no. That is a relative estimate. Inspect actual plans, actual rows, IO/time, spills, and duration.

### Exercise 22. SQLite SCAN vs. SEARCH

**Question:** how does `SEARCH orders USING INDEX ...` differ from `SCAN orders`?

**Answer:** `SEARCH` typically indicates locating rows via predicate/index lookup; `SCAN` scans a dataset sequentially. However, SQLite can scan an index and still label it `SCAN`; read the full detail line.

### Exercise 23. Oracle E-Rows and A-Rows

**Question:** what does `E-Rows=10` vs. `A-Rows=100000` in a runtime plan suggest?

**Answer:** severe cardinality misestimation. Check statistics, bind values, correlations, joins/filters, and the actual runtime plan.

### Exercise 24. Why Is EXPLAIN ANALYZE Faster on the Second Run?

**Answer:** data may now be warm in cache, background load may have shifted, or plan preparation differed. Measure multiple times and watch buffer reads; never conclude from a single run.

### Exercise 25. Reading a Multi-Step Plan

Given the tree:

```text
Sort
  -> HashAggregate
       -> Hash Join
            -> Seq Scan plan_orders
            -> Hash
                 -> Seq Scan plan_customers
```

**Question:** which step counts by group? Which step joins data? Which step sorts results?

**Answer:**

- `HashAggregate`: aggregates by group.
- `Hash Join`: joins orders with customers.
- `Sort`: sorts the final result.
- `Seq Scan`: reads each table.
- `Hash`: builds the hash table for the join input.

To locate where time is spent, inspect **actual time, actual rows, loops, and buffers**, not just operator names.

---

## 40. Field Workflow for a "Slow SQL" Ticket

### Step 1 — Capture the Query and Symptoms

- Exact SQL statement.
- Real parameter values.
- When slowdowns occur.
- Environment and version.
- Returned row counts.
- Are there lock waits, queuing, or network delays?

### Step 2 — Choose Risk-Appropriate Tooling

- PostgreSQL: `EXPLAIN` first; `EXPLAIN (ANALYZE, BUFFERS)` safely on SELECT when authorized.
- SQL Server: Estimated/Actual Execution Plan, `STATISTICS IO/TIME`.
- MySQL: `EXPLAIN`, `FORMAT=JSON`, `EXPLAIN ANALYZE` on supporting versions.
- SQLite: `EXPLAIN QUERY PLAN`.
- Oracle: `EXPLAIN PLAN`, runtime cursor via `DBMS_XPLAN`.

### Step 3 — Find the First Row-Count Discrepancy

Walk from leaf nodes upward:

- Do estimates match actuals?
- Does a join explode row counts?
- Is a filter applied too late?
- Are statistics stale?

### Step 4 — Spot Resource-Intensive Operations

Check for:

- Large scans.
- High loop counts.
- Sort/hash spills.
- Key lookups / heap fetches.
- Buffers and I/O.
- Concurrency / lock waits if reported by DBMS/tooling.

### Step 5 — Propose One Justified Change

Examples:

- A targeted index.
- Sargable predicates.
- Pre-aggregating / fixing grain before joining.
- Updating statistics.
- Avoiding deep OFFSET.
- Controlled aggregation or materialization.
- Rewriting query logic to preserve semantics while shrinking intermediate sets.

### Step 6 — Measure and Verify Results

- Business results remain identical if performing an equivalence optimization.
- Did the plan actually change?
- Did runtime and buffers/reads improve consistently?
- Were writes, concurrency, or storage negatively impacted?
- Is a rollback / revert path ready?

A solid index proposal should state:

> "The query fetches ~12 orders for one customer yet scans 60,000 orders. I propose an index on customer_id, and will re-measure the plan, buffers, and runtime, then assess write overhead."

Instead of:

> "Add an index because EXPLAIN showed Seq Scan."

---

## 41. Checklist Before Concluding from EXPLAIN

| Question | How to Verify |
| --- | --- |
| Did it run the real query or just estimate? | Distinguish `EXPLAIN` from `EXPLAIN ANALYZE` |
| What does the root node do? | Inspect `Limit`, `Sort`, `Aggregate`, `Join`, etc. |
| How are tables accessed? | `Seq Scan`, `Index Scan`, `Bitmap`, or equivalent operators |
| Does the index truly bound the range? | `Index Cond`/`key`/Index Seek, not merely index existence |
| Are estimates accurate? | Estimated rows vs. actual rows |
| Is a node invoked repeatedly? | `loops` or runtime execution count |
| Where are rows discarded? | `Filter`, rows removed |
| Does a join multiply rows excessively? | Input vs. output row counts |
| Do sorts/hashes spill? | Temp buffers, disk, sort/hash details |
| Is I/O heavy? | `BUFFERS`, `STATISTICS IO`, runtime I/O |
| Is slowdown in planning or execution? | Planning Time / Execution Time or equivalent metrics |
| Is parallelism involved? | `Gather`, workers, exchange operators |
| Are statistics current? | `ANALYZE`, stats catalogs, estimate mismatches |
| Does the same SQL run with varied parameters? | Compare plans for rare vs. heavy values |
| Did you measure multiple times? | Warm/cold cache, background load |
| Does the change preserve exact results? | Verify logic and output data before/after |
| Are there risks with actual plans? | Actual plans can execute DML statements |
| Should sensitive data be redacted before sharing? | Sensitive literals/parameters/schema names |

## 42. Summary: Reading Plans to Ask Better Questions

When inspecting an execution plan, follow this chain:

```text
Business SQL
   │
   ▼
EXPLAIN / equivalent tool
   │
   ▼
Operator tree: scan, join, sort, aggregate, limit
   │
   ▼
Estimated rows and cost
   │
   ▼
Actual rows, time, loops, buffers (if measured)
   │
   ▼
Pinpoint misestimations or resource hotspots
   │
   ▼
Evidence-based optimization hypothesis
   │
   ▼
Re-measure + verify correctness + assess full workload
```

Four essential takeaways:

1. **`EXPLAIN` shows what the optimizer plans to do; `EXPLAIN ANALYZE` measures real execution in supporting DBMSs.**
2. **Cost is not milliseconds; estimated rows are not actual rows; high loops can turn a fast inner node into a major cost.**
3. **`Seq Scan` is not inherently bad and `Index Scan` is not inherently good.** Judge access paths by row counts, I/O, runtime, and workload.
4. **Optimization is a measurement discipline.** Read the plan tree, find discrepancies, form a hypothesis, test one change, re-measure, and verify result correctness.

**Conclusion:** Reading execution plans with `EXPLAIN` and equivalent tools bridges the gap between **writing correct SQL** and **operating SQL efficiently**. Instead of guessing whether to add an index, change a JOIN, or raise memory, you can observe exact data access steps, optimizer estimates, actual row counts, loop counts, sort/hash spills, and I/O activity. Reading those signals properly ensures every tuning decision has a clear rationale, before/after measurements, and verification that business results remain intact.
