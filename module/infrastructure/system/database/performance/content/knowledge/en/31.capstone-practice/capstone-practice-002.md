# Reading Execution Plans to Optimize a Filter and Sort Query

## Lesson Objectives

A query with filter conditions and `ORDER BY` frequently appears in listing APIs, admin pages, transaction histories, and reports. The query may return only a few dozen rows, yet the database has to scan millions of rows, read numerous heap pages, build an intermediate result set, and sort it just to obtain the first few rows. To optimize properly, you need to read the execution plan to see what the database is doing, identify the expensive work, and choose an access path aligned with the predicates, sort order, and number of rows to return.

In the **Capstone Practice** chapter of the **DATABASE_PERFORMANCE** module, this lesson walks through reading execution plans to optimize a filter and sort query. The **DATABASE_PERFORMANCE** module trains database performance optimization methods based on load measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL improvement, identifying transaction contention, I/O and memory bottlenecks, and verifying results after tuning. Accordingly, this practical exercise combines SQL, indexes, statistics, execution plans, and benchmarking to prove that a change improves the real workload while preserving business results.

After this lesson, you will be able to:

- Analyze a query with `WHERE`, `ORDER BY`, and `LIMIT`.
- Read key fields in `EXPLAIN` and `EXPLAIN ANALYZE`.
- Identify unnecessary scans, expensive sorts, row misestimates, and repeated heap accesses.
- Design a composite B-tree index matching filter conditions and sort order.
- Evaluate selectivity, column order, sort direction, `INCLUDE`, and partial indexes.
- Verify whether the planner uses the index and whether the query stops early at `LIMIT`.
- Measure the impact on both read queries and the write path before accepting an index.

## 1. Practice Problem

Suppose an e-commerce application has an `orders` table. An API needs to display the 50 most recent orders for a customer, retrieving only orders with status `PAID`:

```sql
SELECT
    order_id,
    created_at,
    total_amount
FROM orders
WHERE customer_id = 4201
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

The application only needs 50 rows, yet the table has tens of millions of orders. If the database scans the entire table, checks every row, and then sorts all matching rows, time and I/O can far exceed the size of the final output.

The optimization goal is to help the database:

1. Jump directly to the data range of the target customer and status.
2. Read data in most-recent-first order if the access path supports it.
3. Stop early once 50 valid rows are found.
4. Access only the necessary columns at a reasonable cost.
5. Avoid increasing write workload and index size beyond the benefit gained.

This is an access path problem. SQL describes the desired result; the execution plan shows how the database chooses to retrieve that result.

## 2. Preparing Data and Understanding Query Requirements

Before reading the plan, you must accurately understand the query and data distribution. Without knowing how many orders a customer has, what proportion have status `PAID`, or how data is distributed over time, it is very easy to choose the wrong index.

### 2.1. Example table structure

```sql
CREATE TABLE orders (
    order_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id bigint NOT NULL,
    status text NOT NULL,
    created_at timestamptz NOT NULL,
    total_amount numeric(14, 2) NOT NULL,
    payment_reference text,
    updated_at timestamptz NOT NULL DEFAULT now()
);
```

Assume the table has these characteristics:

- 40 million rows.
- Many small customers and some large customers with hundreds of thousands of orders.
- Status `PAID` accounts for about 70%, with other statuses making up the remainder.
- Data is inserted continuously; `created_at` generally increases over time.
- The API typically fetches the 20–100 newest rows for a customer.
- Write operations include order INSERTs and status UPDATEs.

These numbers are assumed data for the practical exercise. When applying to a real system, gather actual metrics and preserve important distributions such as customer skew, status ratios, and data recency.

### 2.2. Defining semantics before optimizing

The query must guarantee:

- Returning only orders belonging to the exact `customer_id`.
- Returning only status `PAID`.
- Sorting by `created_at` descending.
- Returning at most 50 rows.
- If multiple orders share the same `created_at`, the order among them is currently unspecified.

If the API requires stable pagination, add a unique key as a tie-breaker:

```sql
ORDER BY created_at DESC, order_id DESC
```

This makes the ordering deterministic among rows with the same timestamp. However, changing the ordering changes the observable semantics of the API; align with product requirements before applying.

### 2.3. Understanding frequency and criticality

Collect call counts, total time, and latency percentiles for the query fingerprint. A 200 ms query called 10,000 times/minute may take higher priority than a 5-second query that runs once a day.

In addition to the target query, determine how many INSERT/UPDATE/DELETE operations per second the table receives. A new index requires write operations to maintain an extra data structure. On a heavily written table, that cost must be factored into the decision.

## 3. Reading EXPLAIN and EXPLAIN ANALYZE

In PostgreSQL, start with `EXPLAIN` to inspect the estimated plan:

```sql
EXPLAIN
SELECT
    order_id,
    created_at,
    total_amount
FROM orders
WHERE customer_id = 4201
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

`EXPLAIN` does not execute the query. It shows the plan the planner intends to use based on current statistics and configuration.

To measure actual execution:

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    order_id,
    created_at,
    total_amount
FROM orders
WHERE customer_id = 4201
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

`EXPLAIN ANALYZE` executes the query and adds actual runtime metrics. On production, run it only after evaluating load and impact. For write statements or statements with side effects, use a test environment or a rollbackable transaction, ensuring all side effects stay inside the transaction.

### 3.1. Plan tree structure

A plan typically consists of parent and child nodes. A parent node receives rows from child nodes and performs the next step. For example:

```text
Limit
  -> Sort
       Sort Key: created_at DESC
       -> Seq Scan on orders
            Filter: (customer_id = 4201 AND status = 'PAID')
```

Read from the data-fetching node upward to the processing nodes:

1. `Seq Scan` reads table pages and evaluates the filter condition.
2. `Sort` sorts the rows that pass the filter.
3. `Limit` returns only the first 50 rows after sorting.

This plan may be reasonable for small tables or queries returning a large share of rows. For a table with tens of millions of rows and a 50-row result, scanning and sorting many rows can be wasted work.

### 3.2. Startup cost and total cost

A node typically displays as:

```text
cost=12.50..84500.00 rows=120 width=32
```

- `startup cost`: estimated cost before the node can return its first row.
- `total cost`: estimated cost for the node to complete all output.
- `rows`: number of rows the planner estimates the node will return.
- `width`: estimated average size of each row, in bytes.

Cost is an internal relative unit of the planner, not milliseconds. Use cost to compare alternatives within the same context; do not convert it directly to wall-clock time.

With `LIMIT`, startup cost matters because the application wants the first rows quickly. A plan with a higher total cost but low startup cost can serve `LIMIT` better if it can stop early.

### 3.3. Actual time, rows, and loops

With `ANALYZE`, a node can show:

```text
actual time=0.020..18.400 rows=5000 loops=1
```

- `actual time`: actual elapsed time from node start to node completion; when `loops` is greater than 1, the displayed time and rows are averages per iteration.
- `rows`: actual rows returned by the node per iteration.
- `loops`: number of times the node was executed.

If a node has `actual rows=20 loops=1000`, it returned roughly 20,000 rows cumulatively across invocations. A node executed repeatedly can incur significant total cost even if each individual call is fast.

Compare estimated `rows` against `actual rows`. Large discrepancies can cause the planner to choose an unsuitable scan or join. If the discrepancy appears at a filter node, inspect statistics, skew, and column correlations.

### 3.4. Buffers and I/O

With `BUFFERS`, common fields include:

- `shared hit`: blocks found in PostgreSQL's shared buffers.
- `shared read`: blocks PostgreSQL had to read into shared buffers.
- `shared dirtied` and `shared written`: blocks marked dirty or written during the measured scope.
- `temp read` and `temp written`: temporary file blocks read/written.

`shared read` does not necessarily mean a physical disk read; the data may still reside in the OS page cache. Still, rising block reads indicate PostgreSQL had to load more blocks into shared buffers. Cross-reference with storage metrics to determine actual I/O impact.

If a query scans hundreds of thousands of blocks to return 50 rows, that is a signal to review the access path and filter conditions.

### 3.5. Sort method and temp spill

A Sort node can report the sort method, memory used, or disk usage. If the sort does not fit in allocated memory, PostgreSQL may spill intermediate data to temporary files.

Illustrative output example:

```text
Sort Method: external merge  Disk: 18432kB
```

`external merge` indicates the sort spilled to temporary disk files. This can become a bottleneck if the input dataset is large. However, increasing `work_mem` is not always the answer: this memory budget can be allocated per operation within a query and across many concurrent sessions. An appropriate index can eliminate the sort, but only if the read benefit outweighs index maintenance overhead.

## 4. Reading the Initial Plan and Finding Wasted Work

Suppose the initial plan for the sample query has the following simplified shape:

```text
Limit  (cost=... rows=50)
  -> Sort  (cost=... rows=42000)
       Sort Key: created_at DESC
       Sort Method: top-N heapsort
       -> Seq Scan on orders
            (cost=... rows=42000)
            Filter: ((customer_id = 4201) AND (status = 'PAID'))
            Rows Removed by Filter: 39958000
```

This is an illustrative example, not measured output from a specific database.

Observations:

1. `Seq Scan` examines most of the table.
2. Tens of millions of rows are discarded by the filter.
3. Sort receives around 42,000 rows even though only 50 are returned.
4. `top-N heapsort` reduces cost compared to sorting the full result set, but still has to read all input rows to determine the top 50 in order.
5. `LIMIT` cannot stop early because the child node does not supply rows in the desired order.

Ask the question: can we organize an index so the database locates the target customer/status and reads in `created_at DESC` order right from the start? If so, the engine can avoid the wide scan and separate sort.

### 4.1. Sequential scan is not always bad

The planner can reasonably choose a sequential scan when:

- The table is small.
- The predicate selects a large share of rows.
- The query needs many columns.
- Random heap access via an index is more expensive than sequential reading.
- Statistics indicate the result represents a large proportion.

Do not create indexes just to eliminate every `Seq Scan`. The goal is to reduce total workload cost, not force an index scan node into the plan.

### 4.2. Sort does not always need to be eliminated

A sort can be cheap if the input row count is small, the data fits in memory, or the sort serves multiple downstream steps. An index that removes a sort while increasing write cost and storage may not be worthwhile if the query is rare.

Compare runtime and buffers before/after, and measure query frequency. Node names alone do not determine the conclusion.

## 5. Designing a B-tree Index for Filter and Sort

For the query:

```sql
WHERE customer_id = 4201
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50
```

a composite index may be suitable:

```sql
CREATE INDEX idx_orders_customer_status_created
ON orders (customer_id, status, created_at DESC);
```

A B-tree stores keys ordered from left to right. Equality columns placed first narrow down the range; the subsequent timestamp column enables traversing rows within that range in the desired order.

### 5.1. Equality first, range/order next

In many B-tree queries, a useful design order is:

1. Columns compared with equality (`=`) that commonly appear together.
2. Range columns or columns serving the sort order.
3. Additional columns only when there is a clear reason, such as index-only scans or another query pattern.

For example:

```sql
WHERE tenant_id = 7
  AND status = 'OPEN'
  AND created_at >= :from_time
ORDER BY created_at DESC
LIMIT 100
```

An index can start with `(tenant_id, status, created_at DESC)`. The two equality columns define a key region; `created_at` defines the range and ordering within that region.

This is a common design guideline, not a mechanical rule. If another query filters only by `status`, an index starting with `tenant_id` may not support that query well. You must consider the entire workload and selectivity.

### 5.2. Why column order matters

An index `(customer_id, status, created_at)` can search efficiently when predicates constrain `customer_id` and `status`. If only `status = 'PAID'` is provided, the engine cannot always narrow down a contiguous range as effectively as when the leading key is present.

An index `(created_at, customer_id, status)` prioritizes global chronological order instead. For a query targeting a single customer, the engine might have to read many timestamps and check the customer, unless the planner finds another suitable access path.

Choose column order based on common predicate prefixes, selectivity, and sort requirements. Do not add every permutation because each index increases write and maintenance overhead.

### 5.3. ASC, DESC, and backward scan

B-trees can be traversed forward or backward. For a single column, a default ASC index can usually serve `ORDER BY created_at DESC` via a backward scan.

When sorting across multiple columns with mixed directions, index column order and direction matter more. For instance, `ORDER BY priority ASC, created_at DESC` may require an index declared with matching directions to avoid a sort.

`NULLS FIRST` and `NULLS LAST` also affect ordering. In the example `created_at NOT NULL`, the NULL issue does not arise; for nullable columns, compare the ordering requirement against how the index stores NULLs.

### 5.4. Indexes can enable early stopping with LIMIT

When an index includes the filter and sort columns, the database can:

1. Locate the start of the `(customer_id, status)` range.
2. Traverse in `created_at DESC` order.
3. Check tuples and return valid rows.
4. Stop once 50 rows are found.

This differs from a plan that must scan the entire matching range and sort before knowing the 50 newest rows. Early stopping is a major advantage of an index supporting `ORDER BY ... LIMIT`.

If there are additional predicates not in the index, the engine may have to fetch and discard many heap tuples before collecting 50 rows. In that case, inspect `actual rows`, `heap fetches`, and block reads.

## 6. INCLUDE and Index-Only Scan

The query returns `order_id`, `created_at`, `total_amount`. The current composite index has `customer_id`, `status`, `created_at`, but does not yet contain `order_id` and `total_amount` as values retrievable directly for the output.

PostgreSQL supports `INCLUDE` to add payload columns to leaf pages without making them sort keys:

```sql
CREATE INDEX idx_orders_customer_status_created_cover
ON orders (customer_id, status, created_at DESC)
INCLUDE (order_id, total_amount);
```

This index can support an index-only scan for the sample query because all returned columns are present in the index. However, an index-only scan also depends on the visibility map: PostgreSQL needs to know the corresponding heap pages are all-visible to skip heap visibility checks.

### 6.1. Benefits and costs of a covering index

Benefits:

- Can avoid some heap fetches.
- Reduces random heap access when the visibility map is favorable.
- Can improve repeatedly executed read queries.

Costs:

- Larger index, consuming storage and cache.
- INSERT/UPDATE must maintain index payloads.
- Wide columns reduce the number of entries per leaf page.
- Updating `INCLUDE` columns may require index updates and reduce opportunities for HOT updates.
- The visibility map does not always allow skipping the heap, especially on heavily updated tables.

Do not include every column in `INCLUDE`. Only include columns with measurable benefit and appropriate size.

### 6.2. How to verify an index-only scan

After creating the index, rerun:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id,
    created_at,
    total_amount
FROM orders
WHERE customer_id = 4201
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

Look for an `Index Only Scan` node and the `Heap Fetches` field. Lower `Heap Fetches` means more results are satisfied directly from the index without verifying the heap. Results depend on vacuum state, updates, and the visibility map.

## 7. Partial Index for Stable Conditions

If queries usually only retrieve `PAID` orders, a partial index can be considered:

```sql
CREATE INDEX idx_orders_paid_customer_created
ON orders (customer_id, created_at DESC)
INCLUDE (order_id, total_amount)
WHERE status = 'PAID';
```

The index only holds rows satisfying `status = 'PAID'`, so it can be smaller than an index covering all statuses. It also avoids storing the `status` key in every index entry.

### 7.1. Conditions for a partial index to be used

The planner must prove that the query predicate implies the partial index condition. A query written with `status = 'PAID'` usually matches directly. For a prepared statement with parameter `status = $1`, usability depends on custom/generic plans and whether the predicate can be proven at plan time.

Do not assume a partial index will serve every query accepting an arbitrary status. Test with how the application actually binds parameters.

### 7.2. When a partial index is unsuitable

- The queried status changes frequently and many queries need different statuses.
- The predicate cannot be proven equivalent by the planner.
- The proportion of `PAID` rows is too large, so the index is not significantly smaller.
- Frequent status updates cause rows to be added/removed from the partial index, increasing write cost.

Compare a full composite index and a partial index using real data, including size, read latency, write throughput, and WAL.

## 8. Statistics and Selectivity

The planner relies on statistics to estimate how many rows satisfy a predicate. If estimates are off, it may pick an inappropriate sequential scan, index scan, or bitmap scan.

### 8.1. Updating statistics

```sql
ANALYZE orders;
```

`ANALYZE` samples data to update statistics. After a bulk load, major data distribution changes, or index creation, statistics are not automatically guaranteed to reflect the new workload. Monitor `last_analyze`, `last_autoanalyze`, and statistics reset timestamps.

### 8.2. Selectivity

Selectivity is the fraction of rows satisfying a condition. A predicate selecting 0.01% of rows has high selectivity; a predicate selecting 90% of rows has low selectivity.

An index helps when it avoids reading most of the table. However, for a predicate returning most of the rows, a sequential scan can be cheaper because it reads sequentially and avoids many random heap accesses.

### 8.3. Column correlation

The planner may assume two conditions are independent without appropriate correlation statistics. In reality, `customer_id` and `status` may be correlated: some customers only have certain statuses, or a tenant has a very different status ratio.

PostgreSQL supports extended statistics:

```sql
CREATE STATISTICS st_orders_customer_status
(dependencies, mcv)
ON customer_id, status
FROM orders;

ANALYZE orders;
```

Statistics types such as `dependencies`, `mcv`, or `ndistinct` suit different correlation patterns. Do not create extended statistics for every column combination; first identify estimation errors and the query patterns that need improvement.

### 8.4. Skewed data and parameter sensitivity

If customer A has 20 orders while customer B has 2 million orders, the same query fingerprint may need different plans depending on the parameter. Prepared statements may use custom or generic plans depending on driver, server, and estimated costs.

Test common, rare, small, and large parameters. If a plan is only good for one value, investigate parameter sensitivity before concluding the index is unsuitable.

## 9. Access Paths That May Appear

### 9.1. Seq Scan

Reads the heap sequentially and evaluates filters. Can be suitable for small tables, low-selectivity predicates, or queries needing many rows.

### 9.2. Index Scan

Traverses an index to find matching tuples, then accesses the heap to fetch or verify data. Effective when the index narrows the range and heap accesses are not overly scattered.

### 9.3. Index Only Scan

Fetches required columns from the index if the index covers them and the visibility map permits. Watch `Heap Fetches` to see how much heap access is truly avoided.

### 9.4. Bitmap Index Scan and Bitmap Heap Scan

PostgreSQL can use one or more indexes to build a bitmap of tuple locations, then access the heap in page order. This can be effective when predicates select more rows than a pure index scan handles efficiently while still avoiding a full table scan.

Bitmap heap scans may not preserve the `ORDER BY` order of an index; if there is a Sort node above it, account for the sort cost. With a small `LIMIT`, an index preserving the exact order can be better if it allows early stopping.

### 9.5. Sort node

Sort orders input rows. For small sets, an in-memory sort can be cheap. For large sets, it can spill to disk. `top-N heapsort` optimizes keeping the top N rows in memory, but still must read all input rows to determine which belong in the top N.

The goal is not to eliminate every sort, but to avoid sorting a large dataset when an index can supply the needed order at lower overall cost.

## 10. Sample Query Optimization Workflow

Proceed step by step so results can be attributed accurately to the right change.

### Step 1 — Save the current query and results

Record the SQL, parameter set, result row count, and ordering requirements. Confirm the query fingerprint and call frequency. Save logical results or verification aggregates to check equivalence after changes.

### Step 2 — Collect the baseline

Run a representative workload, measuring p50/p95/p99, throughput, buffers, temp spills, CPU, and I/O. Save the execution plan with `ANALYZE` in a safe environment.

### Step 3 — Read the nodes causing the most work

Look for wide scans, rows removed by filter, large sort inputs, actual row misestimates, high loop counts, and heap fetches. Do not only look at the node with the highest single cost; examine execution counts and total impact.

### Step 4 — Propose an access path

For equality predicates on `customer_id` and `status` followed by sorting on `created_at DESC`, try a composite index:

```sql
CREATE INDEX idx_orders_customer_status_created
ON orders (customer_id, status, created_at DESC);
```

Only try a partial or covering index when there is evidence it significantly reduces size or heap accesses.

### Step 5 — Update statistics when needed

Run `ANALYZE` in a test environment or per production procedures. If estimates are off due to column correlation, consider extended statistics and re-check `actual rows`.

### Step 6 — Rerun the plan

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    order_id,
    created_at,
    total_amount
FROM orders
WHERE customer_id = 4201
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
```

Confirm the new plan uses an appropriate access path, touches fewer blocks, eliminates or shrinks the sort, and allows `LIMIT` to stop early. Test multiple parameter sets to avoid optimizing for just one customer.

### Step 7 — Measure write overhead

Run INSERT/UPDATE/DELETE under representative load. Measure throughput, commit latency, WAL bytes, index size, CPU/I/O, and HOT update ratio if relevant. An index that speeds up reads but pushes the write path past SLA may not be a good choice.

### Step 8 — Test mixed workload

Run the listing query concurrently with ingestion and status updates. Measure p95/p99 for both reads and writes, pool waits, CPU, I/O, and locks. Confirm the benefit does not appear only on an idle database.

### Step 9 — Controlled rollout

Create the index during an appropriate window or use `CREATE INDEX CONCURRENTLY` when minimizing DML blocking is needed and supported by the version. Monitor I/O, WAL, replication lag, and disk space during the build. Have a rollback plan and verify the index is valid before routing traffic.

### Step 10 — Document the decision

Record before/after plans, metrics, parameter sets, index size, write impact, test scope, and rollback conditions. Do not just write "query is faster"; state the exact improvement and accompanying costs.

## 11. Before and After Plan Example

### 11.1. Before an appropriate index

Hypothetical plan:

```text
Limit
  -> Sort
       Sort Key: created_at DESC
       Sort Method: top-N heapsort
       -> Seq Scan on orders
            Filter: (customer_id = 4201 AND status = 'PAID')
            Rows Removed by Filter: 39958000
```

Explanation:

- The database reads most of the table.
- The filter retains a subset of rows.
- Sort must examine all matching rows before knowing the 50 newest.
- `LIMIT` only reduces the rows returned, not significantly reducing the data read.

### 11.2. After creating the composite index

The plan may transform into:

```text
Limit
  -> Index Scan using idx_orders_customer_status_created on orders
       Index Cond: (customer_id = 4201 AND status = 'PAID')
```

This is an illustrative shape. If the index covers the columns and the visibility map is favorable, the plan may use `Index Only Scan`. If there are extra conditions not in the index, a `Filter` may remain and additional tuples must be fetched.

Expected benefits:

- Scans only the key range for the customer and status.
- Entries are already ordered chronologically descending.
- Can stop as soon as 50 rows are reached.
- Avoids sorting a large result set if the plan preserves order.

Do not declare success just because a node changed from `Seq Scan` to `Index Scan`. Compare actual time, buffers, rows, heap fetches, and write load.

### 11.3. Cases where the index is still not used

The planner may continue choosing a sequential scan if:

- The table is small or most rows match the condition.
- Statistics are stale or estimates indicate the index is not beneficial.
- The parameter set returns many rows.
- The predicate does not match an expression/partial index.
- Data types or casts prevent the condition from using the index as expected.
- The cost model reflects that random access is more expensive than a sequential scan.

Do not force the planner by disabling `enable_seqscan` in production. Changing planner settings in a diagnostic environment can help test a hypothesis, but the final decision must rely on natural plans and real workloads.

## 12. Common Index Design Mistakes

### 12.1. Placing the sort column before equality columns without analyzing the query

An index `(created_at, customer_id, status)` can read in chronological order, but does not necessarily narrow down a single customer's range quickly. For queries with equality on the first two columns and sorting by time, `(customer_id, status, created_at)` is usually a better starting point.

### 12.2. Index missing a filter column

If an index only has `(customer_id, created_at)` while `status` is a selective filter, the engine may have to read many entries for the customer and discard non-`PAID` rows. Adding `status` to the key or using a partial index can reduce reads, depending on the workload.

### 12.3. Including too many columns in INCLUDE

A covering index can reduce heap fetches, but increases size, write amplification, and cache pressure. Do not stuff large payloads or rarely needed columns into an index just to achieve `Index Only Scan`.

### 12.4. Ignoring NULLs, collation, and direction

Query sort order must match index order. For nullable columns, `NULLS FIRST/LAST`; for text, collation; for multi-column sorts, ASC/DESC can all affect the ability to skip a sort.

### 12.5. Creating duplicate indexes

Indexes `(customer_id, status, created_at)` and `(customer_id, status)` overlap functionally, but you cannot decide to drop an index based on prefix alone. Check constraints, workload, size, scan counts, and write impact before dropping.

## 13. Pagination and Stable Ordering

Queries using `LIMIT` are often called repeatedly for pagination. At deep pages, `OFFSET` can force the database to read and discard many rows before returning the next page:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 4201
  AND status = 'PAID'
ORDER BY created_at DESC, order_id DESC
LIMIT 50 OFFSET 50000;
```

Keyset pagination uses the values of the last row from the previous page as a cursor:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 4201
  AND status = 'PAID'
  AND (created_at, order_id) <
      (TIMESTAMPTZ '2026-10-15 10:30:00+00', 9000123)
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

A corresponding index could be:

```sql
CREATE INDEX idx_orders_customer_status_created_id
ON orders (customer_id, status, created_at DESC, order_id DESC)
INCLUDE (total_amount);
```

Keyset pagination lets the next-page query start from the last key instead of skipping tens of thousands of rows. Ensure the ordering is unique, handle NULLs properly, and use comparisons matching each column's sort direction. If data changes during pagination, snapshot semantics and result ordering must also be defined.

## 14. Verifying via Benchmark

### 14.1. Comparison conditions

Before and after runs must keep:

- The same snapshot or data with equivalent distributions.
- The same SQL semantics and parameter sets.
- The same concurrency and request mix.
- The same cache conditions, or clearly marked warm/cold runs.
- The same CPU, memory, and storage configuration.
- Multiple repetitions with percentile reporting.

### 14.2. Read metrics

- p50/p95/p99 query and API latencies.
- Calls, total time, and rows per fingerprint.
- Shared buffer hits/reads and heap fetches.
- Sort method, temp reads/writes, and memory.
- CPU time, I/O latency, and throughput.

### 14.3. Write and operational metrics

- INSERT/UPDATE/DELETE throughput.
- Commit latency and WAL generation.
- Index size and storage growth rate.
- HOT update ratio and vacuum activity.
- Replication lag and archive throughput.
- Index build cost and maintenance time.

### 14.4. Acceptance thresholds

Set criteria before running. For example:

- Query p95 drops by a meaningful amount relative to the SLA.
- p99 does not regress on large parameter groups.
- Buffer reads decrease significantly.
- Write throughput does not drop beyond budget.
- Index size stays within storage reserves.
- Mixed workload continues meeting SLA and replication lag limits.

Specific thresholds must be based on system requirements. Do not apply a fixed percentage across every database.

## 15. Common Misconceptions

- **"An index scan is always faster than a sequential scan."** If a predicate returns many rows or the table is small, a sequential scan can be cheaper.
- **"LIMIT 50 means the database only reads 50 rows."** If a sort is required, the engine may need to read the entire matching row set before picking the first 50 rows.
- **"Top-N heapsort is free."** It reduces sort memory, but still must examine the entire input.
- **"Cost is in milliseconds."** Cost is a relative planner unit.
- **"shared read always means a physical disk read."** The block might be in the OS page cache; cross-check storage metrics.
- **"Only look at the plan node names."** You must examine actual rows, loops, buffers, latency, and workload mix.
- **"Equality must always precede range in every index."** This is a common B-tree guideline, but you must evaluate all predicates, sorts, prefix queries, and the workload.
- **"DESC must always be declared in the index."** B-trees can scan backward; multi-column sort directions and NULL ordering are what require close attention.
- **"INCLUDE turns an index into a free covering index."** INCLUDE increases size and write cost; index-only scans also depend on the visibility map.
- **"Partial indexes are used for every prepared statement."** The planner must prove the query predicate implies the index predicate; generic plans may lack enough information.
- **"Statistics only need updating after creating an index."** Statistics reflect data distribution; data changes and skew can cause misestimates.
- **"Forcing the planner to use an index proves the index is good."** A forced plan does not represent the planner's natural decision in production.
- **"A new index only affects the target query."** It affects storage, cache, WAL, INSERT/UPDATE/DELETE, and vacuum.

## 16. Practice Checklist

- [ ] Defined semantics for filters, sorting, limit, and stable ordering.
- [ ] Understood table size, skew, selectivity, and read/write ratio.
- [ ] Saved SQL, parameter sets, and baseline latency/throughput.
- [ ] Executed `EXPLAIN` and `EXPLAIN ANALYZE` in an appropriate environment.
- [ ] Read scan types, sorts, rows, loops, actual time, and buffers.
- [ ] Checked estimated vs. actual rows and statistics freshness.
- [ ] Identified a composite index capable of serving equality predicates and `ORDER BY`.
- [ ] Evaluated ASC/DESC, NULL ordering, collation, and tie-breakers.
- [ ] Considered partial indexes or INCLUDE only when measurable benefits exist.
- [ ] Verified index-only scans and `Heap Fetches` if applicable.
- [ ] Tested multiple parameter sets, including small and large tenants.
- [ ] Measured INSERT/UPDATE/DELETE, WAL, index size, and vacuum after changes.
- [ ] Benchmarked a mixed workload with representative concurrency.
- [ ] Confirmed data results did not change unintentionally.
- [ ] Prepared rollout, monitoring, and rollback plans.

## Conclusion

Optimizing filter and sort queries begins with understanding semantics, data, and workload. Execution plans show how the database scans, filters, sorts, and accesses the heap; `EXPLAIN ANALYZE` with buffers reveals the actual work performed. When a query filters by equality conditions and sorts by time, a composite B-tree index can narrow the range and provide the order needed for `LIMIT` to stop early. Partial indexes and `INCLUDE` can improve efficiency in specific cases, but increase write cost and storage size.

Do not judge success solely because a plan shows `Index Scan` or a single run's time drops. Compare actual rows, loops, buffers, sorts, heap fetches, percentile latencies, and write overhead on a representative workload. Test multiple parameters, mixed workloads, and rollback readiness before deployment. This approach turns adding an index or rewriting SQL into a data-driven decision aligned with overall database performance optimization goals.
