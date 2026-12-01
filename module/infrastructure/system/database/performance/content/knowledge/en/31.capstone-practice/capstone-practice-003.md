# Designing a Composite Index and Measuring Its Impact on Both Reads and Writes

A composite index can make read queries significantly faster when its columns match filter conditions, sort order, and how the application accesses data. However, every new index also consumes storage space and must be maintained during INSERT, UPDATE, or DELETE operations. If you only measure read queries, you might choose a design that lowers SELECT p95 while degrading write throughput, increasing WAL, consuming cache, and lengthening maintenance times. This practical lesson walks through the entire process: identifying the query pattern, choosing column order, creating the composite index, measuring the baseline, re-measuring both reads and writes, and deciding whether to keep the index.

This lesson belongs to the **Capstone Practice** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module trains database performance optimization methods based on load measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL improvement, identifying transaction contention, I/O and memory bottlenecks, and verifying results after tuning. In this lesson, designing a composite index is treated as a change that must be verified using a representative workload, execution plans, latency, throughput, I/O, write overhead, and result correctness.

## 1. Objectives and Completion Criteria

Suppose a retail application frequently displays a customer's order history. The `orders` table has tens of millions of records. The query needs to filter by customer and status, bound by a time range, sort newest first, and return only a small page.

The goal is to design an appropriate composite index for this query and then answer four questions:

1. Is the read query actually faster? What is the improvement in p50, p95, p99, and throughput?
2. Did the execution plan change in the expected direction? Did logical reads, physical reads, rows scanned, and sort work decrease?
3. How are INSERT, UPDATE, and DELETE affected? How do WAL/redo, page splits, index size, write latency, and throughput change?
4. Do the read benefits sufficiently outweigh the write, storage, and maintenance costs to retain the index for the overall workload?

A change is only considered successful when business results remain correct, target queries meet their SLOs, and the overall workload stays within resource limits without degrading other critical flows.

## 2. Data Model and Target Query

Suppose the table has the following general structure:

```sql
CREATE TABLE orders (
    order_id      BIGINT PRIMARY KEY,
    customer_id   BIGINT NOT NULL,
    status        VARCHAR(20) NOT NULL,
    created_at    TIMESTAMP NOT NULL,
    total_amount  DECIMAL(14, 2) NOT NULL,
    note          VARCHAR(500)
);
```

Workload assumptions:

- The table has around 30 million orders.
- A customer can have anywhere from a few orders to thousands of orders.
- `status` has a small number of distinct values, e.g., `NEW`, `PAID`, `SHIPPED`, `CANCELLED`.
- Most history queries look up a specific customer, filter on a single status, and retrieve the newest orders.
- INSERTs occur continuously; `status` is UPDATEd as orders transition through states.
- `created_at` is nearly immutable after order creation.
- The application only needs `order_id`, `created_at`, and `total_amount` for the list screen.

Representative query:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
  AND status = :status
  AND created_at >= :from_time
  AND created_at < :to_time
ORDER BY created_at DESC
LIMIT 50;
```

This is the query pattern for designing the index. Before creating an index, confirm that this query occurs frequently enough, accounts for significant latency, and truly sits on a critical processing path. Do not create an index merely because an SQL query looks reasonable on paper.

## 3. Gathering Workload Information Before Designing

Indexes are designed for the workload, not just the table structure. Gather:

- Common SELECT/UPDATE/DELETE statements running against the table.
- Predicates, JOIN keys, GROUP BY, and ORDER BY clauses of each query pattern.
- Call frequency and total time consumed by each query fingerprint.
- Rows returned, estimated rows, and actual rows read.
- Value distributions, selectivity, and column correlations.
- Ratio of INSERT/UPDATE/DELETE to SELECT.
- Frequently updated columns.
- Existing indexes and their usage levels.
- Latency/throughput requirements for each business flow.

Do not let a single slowest query represent the entire table. An index might improve a rare query while adding overhead to every write. Prioritize by total workload impact.

### 3.1. Frequency and total time

A 500 ms query running once a day may be less important than an 8 ms query running 50,000 times per minute. Look at average latency, percentiles, call counts, and total time consumed together.

### 3.2. Distribution and selectivity

Selectivity describes the fraction of rows retained by a predicate. The predicate `customer_id = ?` might retain 0.001% of rows, whereas `status = 'PAID'` might retain 60%. However, averages do not reflect all values: large customers or common statuses can have very different cardinalities.

Inspect histograms, most-common values, data skew, and correlations. The optimizer needs accurate statistics to estimate row counts and choose among index scan, bitmap scan, or table scan.

### 3.3. Identifying frequently written columns

If `status` changes often, placing `status` in the key of a composite index means index entries must be maintained whenever status changes. If `total_amount` is in the INCLUDE/covering part, updating the amount may also require updating the index depending on the DBMS. Factor the update frequency of these columns into the cost evaluation.

## 4. Principles for Choosing Column Order in a Composite Index

A composite B-tree index is ordered according to the declared column sequence. For an index `(a, b, c)`, entries are sorted by `a`, then by `b` within the same `a` value, then by `c` within the same `(a, b)` pair. This ordering determines the ability to locate a contiguous range in the index.

### 4.1. Leftmost prefix

With an index `(customer_id, status, created_at)`, queries can leverage prefixes such as:

- `customer_id = ?`
- `customer_id = ? AND status = ?`
- `customer_id = ? AND status = ? AND created_at >= ?`

A query filtering only `status = ?` generally cannot use this index to locate a narrow range by `status` efficiently because the leading column `customer_id` is unconstrained. Some DBMSs have skip scan or other strategies, but you should not assume them by default.

Leftmost prefix does not mean every query using a prefix is fast. If the prefix matches most of the table, the optimizer may pick a table scan; if the index does not cover needed columns, the engine may have to perform many base table lookups.

### 4.2. Equality, range, and ordering

A useful starting rule for B-trees is:

1. Place columns with frequent equality conditions first.
2. Place range columns after equality columns.
3. Consider the ORDER BY column so the index can return rows in the desired order.
4. Put output-only columns in INCLUDE if the DBMS supports it and maintenance costs are acceptable.

This is a starting point, not a rigid formula. Ordering among equality columns should be based on the query patterns to support, leftmost prefixes, data distribution, partitioning, and reusability across other queries. A high-cardinality column does not always have to go first if critical queries frequently filter on another column.

### 4.3. Applying to the target query

The query has:

- Equality: `customer_id = :customer_id`.
- Equality: `status = :status`.
- Range: `created_at >= :from_time AND created_at < :to_time`.
- Ordering: `ORDER BY created_at DESC`.

A candidate index is:

```text
(customer_id, status, created_at DESC)
```

The two equality columns come first, and the range/order timestamp column follows. When a customer has many orders, the index can locate the slice for that customer and status and then traverse in chronological order to retrieve matching rows.

### 4.4. Impact of range predicates

Once an index uses a range column, subsequent columns generally cannot further narrow down a single contiguous range in the same way equality columns before the range do. A DBMS may still use them for index conditions, filtering, or ordering depending on the engine, but you should not assume every column after a range reduces scanned entries.

For example, an index `(customer_id, created_at, status)` can locate the customer and time range, but `status` sits after the range. If status is an important condition that filters out most entries in that range, `(customer_id, status, created_at)` is typically a better fit for the stated query.

## 5. Designing a Controlled Covering Index

The query returns `order_id`, `created_at`, and `total_amount`. If the index includes these columns, the DBMS can avoid reading the base table for some or all of the results.

In PostgreSQL, illustrative syntax is:

```sql
CREATE INDEX CONCURRENTLY idx_orders_customer_status_created
ON orders (customer_id, status, created_at DESC)
INCLUDE (order_id, total_amount);
```

`INCLUDE` is PostgreSQL syntax, and some other DBMSs have similar mechanisms with different syntax/semantics. On other database systems, use the corresponding syntax; never copy the statement verbatim mechanically.

### 5.1. Key columns vs. included columns

- **Key columns** participate in the index sort order and can be used for seeking/ranging/ordering.
- **Included columns** are stored at the leaf level so results can be returned without reading the base table, without participating in the B-tree key order.

Do not put every SELECT column into the key. Output columns not needed for locating or sorting can often go into INCLUDE if supported by the DBMS.

### 5.2. Cost of INCLUDE

Included columns still enlarge the index. When an included column's value changes, the DBMS may need to update the index entry. Wide columns like JSON/text can bloat the index and increase I/O. Only add small, frequently needed columns with measurable benefit.

### 5.3. Conditional index-only scans

Having all required columns in the index does not guarantee every read skips the base table completely. Some DBMSs still need to check row visibility or status. PostgreSQL may require heap fetches when the visibility map has not marked pages all-visible. Inspect the actual plan and heap fetch count, rather than relying solely on the `Index Only Scan` label.

## 6. Do Other Queries Benefit?

Composite indexes are usually built for a family of query patterns. Review related queries to avoid optimizing one query at the expense of degrading others.

| Query pattern | Usability of index `(customer_id, status, created_at)` |
|---|---|
| Filter `customer_id` | Can use leading prefix |
| Filter `customer_id` and `status` | Can use first two columns |
| Filter customer, status, and `created_at` range | Matches the full key |
| Filter `status` only | Usually ineffective due to missing leading column |
| Filter customer and `created_at` range without status | May have to process multiple statuses before reaching `created_at`; needs measurement |
| Filter customer and sort all orders by `created_at` regardless of status | This index does not necessarily return global `created_at` order because `status` sits in between |

If a history query needs all statuses:

```sql
SELECT order_id, status, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC
LIMIT 50;
```

an index `(customer_id, created_at DESC)` may be a better fit. A second index might be needed if this query is critical, though every new index adds write and storage costs. Justify it against the overall workload before adding.

## 7. Designs to Consider Beyond Composite B-trees

### 7.1. Partial/filtered index

If queries usually only target a small subset of statuses, a partial index can be smaller than a full-table index. PostgreSQL example:

```sql
CREATE INDEX CONCURRENTLY idx_orders_open_customer_created
ON orders (customer_id, created_at DESC)
INCLUDE (order_id, total_amount)
WHERE status IN ('NEW', 'PAID');
```

A partial index is only useful when the query predicate is compatible with the index condition and the optimizer can prove it. If the query uses generic parameters or different expressions, usability may be restricted depending on the DBMS and plan mode. A partial index also requires maintenance when rows enter or leave the predicate condition.

### 7.2. Expression/function-based index

If a query filters by an expression such as `LOWER(email)`, consider an expression index if supported by the DBMS. However, the index must match the expression, collation, and semantics. Do not create an expression index to compensate for a predicate that could simply be rewritten to be sargable if that resolves the issue.

### 7.3. Unique composite index

If business logic requires a combination of columns to be unique, a unique composite index both enforces the constraint and supports queries. Clarify NULL semantics and collation, as DBMSs have differing rules. Never use a unique index solely for optimization if the data does not satisfy uniqueness.

### 7.4. Indexes on partitioned tables

For partitioned tables, understand whether indexes are local/partitioned or global depending on the DBMS. Queries with predicates on the partition key can prune partitions before using per-partition indexes. Composite indexes must align with both the partitioning strategy and query predicates. DDL and indexing capabilities on partitioned tables vary across DBMSs.

## 8. Measuring the Baseline Before Creating the Index

You cannot conclude an index is good without knowing the pre-change state. First, freeze the benchmark configuration and record:

- DBMS version, driver, and operating system.
- CPU, RAM, storage, network, and topology.
- Row counts, table size, index sizes, and data distribution.
- Statistics/histograms and their last updated timestamps.
- Query mix, representative parameters, and concurrency.
- Warm/cold cache state.
- Transaction mix and commit frequency.
- p50, p95, p99, throughput, error rate, and timeouts.
- Logical reads, physical reads, rows scanned, and rows returned.
- CPU, I/O latency, WAL/redo, lock waits, and checkpoints/flushes.

### 8.1. Saving the execution plan

In PostgreSQL, you can capture the actual plan for a SELECT:

```sql
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42001
  AND status = 'PAID'
  AND created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-01 00:00:00'
ORDER BY created_at DESC
LIMIT 50;
```

`EXPLAIN ANALYZE` executes the query. Run it only in benchmark environments or within authorized scopes. For DML, it actually performs the modification; never run it arbitrarily against production data.

Record:

- Scan type: Seq Scan, Index Scan, Bitmap Scan, or equivalent.
- Estimated rows and actual rows.
- `Rows Removed by Filter` if present.
- Shared/local/temp buffers hit/read/dirtied/written.
- Sort method, memory, and disk spill.
- Actual time and loop counts.
- Heap fetches if using index-only scan.

Other DBMSs have equivalent tools such as actual execution plans, logical reads, query profiles, or statement statistics. Use the measurement method appropriate to your DBMS.

### 8.2. Measuring query fingerprints rather than single runs

If there are many `customer_id` values, measure a parameter set covering small, medium, and large customers. An index might be blazingly fast for a customer with 20 orders yet much slower for one with 500,000 orders. Measure latency distributions across parameters to spot skew and parameter-sensitive plans.

## 9. Creating the Index and Updating Statistics

Once you have a baseline, create the candidate index in the benchmark environment.

PostgreSQL example:

```sql
CREATE INDEX CONCURRENTLY idx_orders_customer_status_created
ON orders (customer_id, status, created_at DESC)
INCLUDE (order_id, total_amount);

ANALYZE orders;
```

`CREATE INDEX CONCURRENTLY` reduces write blocking compared to regular index builds in PostgreSQL, though it still consumes I/O/CPU, can wait on transactions, and cannot run inside a transaction block. Syntax and blocking behavior vary across DBMSs. In an isolated benchmark, choose an appropriate index build method; in production, strictly follow your DBMS deployment guidelines.

After creating the index, update or check statistics per DBMS policy. The optimizer may not pick the index if statistics are stale, estimates show a scan is cheaper, or the query does not match key ordering.

Do not drop old indexes immediately just because the new index was created. First verify query plans, correctness, and impact on other queries. Removing old indexes requires a separate evaluation based on usage and dependencies.

## 10. Re-measuring Read Queries

Run the same queries with the same parameter sets, concurrency, duration, and cache protocol as the baseline.

Compare:

| Metric | Baseline | After Index | Interpretation |
|---|---:|---:|---|
| p50 query latency | Measure | Measure | Typical execution time |
| p95 query latency | Measure | Measure | Tail latency for most requests |
| p99 query latency | Measure | Measure | Slowest requests in the percentile |
| Successful QPS/TPS | Measure | Measure | Successful throughput |
| Logical reads | Measure | Measure | Pages/buffers processed |
| Physical reads | Measure | Measure | Actual storage reads during window |
| Rows scanned/visited | Measure | Measure | Volume of rows examined |
| Sort/spill | Measure | Measure | Whether large sorts or temp writes remain |
| CPU/query | Measure | Measure | CPU processing cost |

Do not fill in assumed numbers in reports as if they were measured. The objective is to obtain real measurements from the same environment and cite the measurement source clearly.

### 10.1. Execution plan after indexing

The plan may switch from sequential/table scan to index scan or index-only scan. However, an index scan is not always better than a table scan. If a predicate returns most rows, random lookups across many pages can cost more than a sequential scan. The optimizer is right to ignore an index if cost estimates show a scan is cheaper.

Verify whether the index condition uses the expected columns, how many rows remain filtered, heap/table lookups, and whether sorting is eliminated. A plan using an index that still reads huge numbers of entries or performs random row-by-row fetches can remain slow.

### 10.2. ORDER BY and LIMIT

If the index key order aligns with `ORDER BY`, the DBMS can read in order and stop after collecting 50 matching rows, avoiding sorting the entire result set. ASC/DESC direction, NULL ordering, and collation can affect index usability; many B-trees support backward scans, though details depend on the DBMS.

## 11. Measuring Impact on INSERT

Every INSERT into an indexed table typically has to create entries in every relevant index. Wide composite indexes increase bytes written, page accesses, WAL/redo, and cache pressure.

Measure the same insert workload before and after adding the index:

- Inserts per second.
- p50/p95/p99 INSERT/commit latency.
- WAL/redo bytes and log flush latency.
- CPU and storage write IOPS/latency.
- Index size and storage growth rate.
- Page splits/fragmentation if the DBMS exposes metrics.
- Deadlocks, lock waits, and error rates.

If the application inserts in batches, keep batch size, commit frequency, and transaction boundaries identical. Never compare batch inserts against single-row inserts and attribute the difference to the index.

## 12. Measuring Impact on UPDATE and DELETE

Updating a column participating in an index key may require deleting the old entry and inserting a new entry, or an equivalent operation. Updating `status` means the index `(customer_id, status, created_at)` must maintain the new key position. Updating an INCLUDE column such as `total_amount` may also require index entry updates. DELETEs must mark/remove entries and generate vacuum/cleanup work.

Write workload design should distinguish:

| Write type | Potential impact |
|---|---|
| INSERT new row | Adds entry to composite index; increases WAL/redo and page writes |
| UPDATE `status` | Modifies key column; may require updating index entry |
| UPDATE `total_amount` | If an INCLUDE column, index entry may require updating |
| UPDATE `note` | If not in the index, may avoid updating that index depending on storage/engine |
| DELETE | Removes/marks entry, increasing cleanup and maintenance work |

In PostgreSQL, HOT updates can only occur under specific conditions, including that the update does not require modifying any index. Adding an index on a frequently modified column can reduce opportunities for HOT updates. Other DBMSs have different storage and update mechanisms; rely on DBMS-specific metrics.

### 12.1. Wide indexes increase write amplification

Write amplification occurs when a small logical change causes much more physical write work. Adding an index means an INSERT may write to the base table, multiple indexes, WAL/redo, and associated pages. A wide index increases maintained bytes and can raise checkpoint/flush workloads.

Measure log bytes per written row or per transaction, rather than looking solely at total log bytes when load rates differ.

## 13. Measuring Storage and Maintenance Costs

A new index consumes storage and cache. On large tables, a composite index can occupy many GBs. Measure:

- Total index size.
- Ratio of index size to table size.
- Page count and fill efficiency.
- Daily/weekly growth rate.
- Bloat/fragmentation via DBMS tools.
- Backup/restore and replication overhead.
- Build/rebuild time and maintenance impact.
- Buffer pool cache hits and evictions.

Unused indexes can occupy cache and evict other useful pages. Still, never drop an index based solely on a short measurement window; account for periodic workloads, rare but critical queries, and index dependencies/constraints.

## 14. Designing a Fair A/B Benchmark

To isolate the index's impact, create two comparable configurations:

- **A — Baseline:** initial schema and indexes.
- **B — Candidate:** adding only the composite index under evaluation.

Keep all other conditions identical:

- Same database version, hardware, storage, and network.
- Same dataset, row counts, data distribution, and statistics policy.
- Same query parameters and transaction mix.
- Same client count/offered rate and connection behavior.
- Same warm-up, measurement window, and repetition count.
- Same cache state, or separate cold-cache/warm-cache tests.
- Same background workload, or ensure no background tasks skew one side.

Change only one primary factor per experiment. If you simultaneously change the index, memory settings, pool size, and query text, it becomes hard to tell what caused the result.

### 14.1. Avoiding run-order bias

If A is always run before B, caches, system warmth, checkpoints, or background activity can favor B. Alternate using an A-B-B-A order or run multiple rounds with consistent resets/warm-ups. Never flush caches arbitrarily on shared systems.

### 14.2. Using the same workload mix

Example mix to measure:

| Transaction | Assumed Weight | Objective |
|---|---:|---|
| Order history lookup | 45% | Measure read benefit of the index |
| Order lookup by ID | 20% | Verify whether other queries are affected |
| Order INSERT | 15% | Measure cost of adding index entries |
| Status UPDATE | 15% | Measure key column updates |
| Note UPDATE | 5% | Measure updates to non-indexed columns |

Weights should come from telemetry or realistic load models. Running SELECTs alone cannot determine the impact on the overall workload.

## 15. Analyzing Results Quantitatively

Example report table; cells must be populated from real measurements:

| Metric | A: Baseline | B: Composite Index | Difference |
|---|---:|---:|---:|
| History query p95 | Record measured | Record measured | B vs. A |
| History query p99 | Record measured | Record measured | B vs. A |
| Overall successful TPS | Record measured | Record measured | B vs. A |
| INSERT p95 | Record measured | Record measured | B vs. A |
| UPDATE status p95 | Record measured | Record measured | B vs. A |
| Logical reads/query | Record measured | Record measured | B vs. A |
| WAL bytes/transaction | Record measured | Record measured | B vs. A |
| Index storage | N/A | Record measured | Additional cost |
| Error/deadlock rate | Record measured | Record measured | B vs. A |

Evaluate both percentage changes and absolute values. For instance, a 20% p95 reduction from 1,000 ms to 800 ms may still miss the SLO; a 5% p95 increase from 4 ms to 4.2 ms might be acceptable if write throughput and critical read latencies improve substantially.

### 15.1. Do not add/subtract percentiles

The percentile of total latency does not equal the sum of component percentiles. For component breakdowns, use tracing or per-stage histograms. Compare the p95 of the same transaction between A and B—never add query p95 to commit p95 to infer request p95.

### 15.2. Watch both throughput and latency

Throughput can rise while tail latency worsens if the system pushes more requests into queues. Cap concurrency/offered rate and monitor p95/p99 alongside error rates. Peak TPS is not necessarily the optimal operating point.

## 16. PostgreSQL Example: Concrete Measurement Workflow

This example illustrates how to collect plans and statistics in PostgreSQL. Table/column names and numbers are hypothetical; adapt to your test schema.

### 16.1. Baseline query plan

```sql
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = 42001
  AND status = 'PAID'
  AND created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-01 00:00:00'
ORDER BY created_at DESC
LIMIT 50;
```

Save the full plan and buffer counters. Run the same query multiple times with representative customer IDs; separate warm-cache and cold-cache runs if required by objectives.

### 16.2. Creating the candidate index

```sql
CREATE INDEX CONCURRENTLY idx_orders_customer_status_created
ON orders (customer_id, status, created_at DESC)
INCLUDE (order_id, total_amount);

ANALYZE orders;
```

Once the index finishes building, rerun the exact same SELECT and parameters. Check whether the planner uses the index, buffer reads/hits, heap fetches, actual rows, and sort nodes.

### 16.3. Viewing index usage and size

PostgreSQL statistics query example:

```sql
SELECT
    indexrelname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
WHERE relname = 'orders'
ORDER BY pg_relation_size(indexrelid) DESC;
```

Counters in `pg_stat_user_indexes` have specific scopes and reset behaviors. Take snapshots before/after the measurement window and compute deltas; low `idx_scan` over a short window does not prove an index is unnecessary.

### 16.4. Viewing workload statements

If `pg_stat_statements` is installed and enabled, you can inspect query fingerprints, calls, and execution time. Example:

```sql
SELECT
    queryid,
    calls,
    mean_exec_time,
    total_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Columns may vary by extension version. Statistics are cumulative counters since reset or initialization; use snapshots/deltas across identical measurement windows. Query text may contain sensitive literals depending on configuration; protect the output.

### 16.5. Measuring INSERT/UPDATE

In an isolated benchmark database, run the same write generator or script across configurations A and B. Record successful row counts, commit latency, WAL bytes, CPU, I/O, and lock waits. Never run `EXPLAIN ANALYZE` on DML as if it were plan-only; it executes the modification. Never run write benchmark workloads against production data without an approved plan and load controls.

## 17. When Should You NOT Add a Composite Index?

Avoid adding an index if:

- The query is rare and not on a critical SLO path.
- The predicate has low selectivity and a table scan is already cheaper.
- The query only runs on small tables.
- The index duplicates or nearly duplicates an existing index.
- Key columns mutate very frequently and write overhead is high.
- The index pushes storage over budget or evicts the working set from cache.
- Actual queries do not match the leftmost prefix or have incompatible predicates.
- Statistics show the optimizer cannot estimate well and the root cause has not been addressed.
- Analytical workloads suit partition pruning, columnar scans, or summary tables better than B-trees.

If the issue is a query returning most of the table, adding another B-tree will not necessarily help. If the bottleneck is lock contention, CPU, network, or application connection pooling, an index may not solve the primary cause.

## 18. Rollout and Post-Deployment Monitoring

After benchmarking, if the index delivers net positive value, deploy following DBMS-appropriate procedures:

1. Check available disk space, build duration, and required resources.
2. Choose an index build method that minimizes blocking for your DBMS.
3. Monitor build progress, locks, CPU, I/O, WAL/redo, and replication lag.
4. Verify the index is valid/usable after building.
5. Check execution plans of the target query and related queries.
6. Monitor read/write latency, throughput, error rate, and storage post-rollout.
7. Track index usage over a sufficiently representative workload cycle.
8. If side effects exceed thresholds, execute the prepared rollback/drop procedure.

Do not drop old indexes or indexes potentially backing constraints before checking dependencies and periodic workloads. Creating or dropping indexes on large tables can affect I/O, replication, and backups.

## 19. Common Mistakes

- **Choosing columns solely by highest cardinality:** ignoring query patterns, prefixes, and ordering.
- **Putting range columns before equality columns:** can prevent trailing conditions from narrowing the index range.
- **Putting all output columns into the key:** widens the index and raises write cost; consider INCLUDE.
- **Indexing for one query while ignoring the query mix:** can slow down the overall workload.
- **Measuring SELECTs only:** ignoring INSERT/UPDATE/DELETE and write amplification.
- **Comparing A/B with different caches or datasets:** produces unfair results.
- **Looking only at the Index Scan name:** ignoring rows visited, heap fetches, buffers, and actual time.
- **Assuming a new index is always chosen by the optimizer:** the cost model may choose a scan if cheaper.
- **Failing to update/check statistics:** the optimizer may use inaccurate cardinality estimates.
- **Including volatile columns without measuring:** increases maintenance and can reduce update optimizations.
- **Ignoring storage/backup/replication:** new indexes carry ongoing operational costs.
- **Running only once:** easily skewed by cache, checkpoints, and background tasks.
- **Skipping correctness checks:** a fast query returning missing or duplicate rows is still a failure.
- **Using one DBMS's index syntax on another:** INCLUDE, online/concurrent builds, partial indexes, and scan behavior are not uniform.

## 20. Self-Check Exercises

### Exercise 1: Choosing column order

A query frequently filters `tenant_id = ?`, `status = ?`, a `created_at` range, and sorts by `created_at DESC`.

**Question:** Which candidate index is worth trying first?

**Suggested answer:** Start with `(tenant_id, status, created_at DESC)` because the two equality conditions precede the range/order column. Also check whether other queries use the tenant prefix, status distribution, and actual plans. This is a hypothesis to measure, not a universal answer for every workload.

### Exercise 2: Query filtering only on the second column

There is an index `(customer_id, status, created_at)`. A query only has `WHERE status = 'PAID'`.

**Question:** Can you expect this index to jump directly to a narrow range?

**Suggested answer:** Usually no, because the leading column `customer_id` is missing. Some engines have skip scan strategies, but you must check the plan and version. Another index may be needed if the query is critical and write cost is acceptable.

### Exercise 3: Faster reads, slower writes

After adding a composite index, history query p95 drops by 45%, INSERT throughput drops by 8%, status UPDATE p95 rises by 18%, and WAL/transaction increases by 12%.

**Question:** Should you keep the index immediately?

**Suggested answer:** You cannot conclude from a single query alone. Compare read/write ratios, per-flow SLOs, total throughput, operational costs, and storage requirements. If the history query is the critical path, the trade-off may be acceptable; if status UPDATE sits on the main transaction path and breaches its SLO, test a narrower design or a different index.

### Exercise 4: INCLUDE or key?

A query filters on `customer_id`, `status`, and `created_at`, but only returns `total_amount` and `order_id`.

**Question:** Must the two output columns be key columns?

**Suggested answer:** No. If the DBMS supports it, place them in INCLUDE to enable covering/index-only access without participating in key ordering. Still measure size and UPDATE costs if those columns change.

### Exercise 5: New index is not chosen

After creating the index, the execution plan still uses a sequential/table scan.

**Question:** What should you check before forcing the optimizer to use the index?

**Suggested answer:** Check query predicates and data types, leftmost prefix, selectivity, row estimates, statistics, actual rows returned, random lookup cost, and cache. A scan may genuinely be cheaper if the query reads most of the table. Never force a plan before understanding the cause.

### Exercise 6: Read metrics improve, p99 stays flat

Logical reads drop sharply after indexing, yet end-to-end p99 barely moves.

**Question:** Which components should be investigated?

**Suggested answer:** Pool waits, network, lock waits, queueing, application CPU, result serialization, cache misses at other layers, and skewed parameters. Measure query execution separately alongside end-to-end traces to locate the remaining bottleneck.

## 21. Capstone Report Template

Document results with a concise report thorough enough for others to reproduce:

```text
Experiment name:
Objective/SLO:
DBMS and version:
Hardware/storage/network:
Schema/table size/row count:
Existing indexes:
Query fingerprint and query parameters:
Transaction mix:
Concurrency/offered rate:
Dataset distribution/hot keys:
Warm-up and measurement duration:
Number of runs:

Candidate index:
DDL and build method:
Index size:

Result A - baseline:
  Read p50/p95/p99, QPS/TPS, logical/physical reads
  Insert/update/delete throughput and latency
  WAL/redo, CPU, I/O, lock waits, error rate

Result B - candidate:
  Read p50/p95/p99, QPS/TPS, logical/physical reads
  Insert/update/delete throughput and latency
  WAL/redo, CPU, I/O, lock waits, error rate

Before/after execution plans:
Correctness checks:
Trade-offs:
Decision: keep / modify / drop index
Rationale and post-rollout monitoring thresholds:
```

## 22. Practice Checklist

- [ ] Identified query pattern and rationale for indexing via workload/telemetry.
- [ ] Gathered related queries and read/write weights.
- [ ] Checked cardinality, selectivity, skew, and correlation.
- [ ] Identified equality, range, join, and ordering predicates.
- [ ] Selected key order based on leftmost prefix and query mix.
- [ ] Considered covering/INCLUDE without overly widening the index.
- [ ] Checked existing indexes to avoid duplication.
- [ ] Saved baseline plans, p50/p95/p99, throughput, reads, and resource metrics.
- [ ] Created candidate index in an appropriate environment and updated statistics.
- [ ] Verified the query optimizer uses the index beneficially.
- [ ] Re-measured SELECT with the same data, parameters, concurrency, and cache protocol.
- [ ] Measured INSERT, UPDATE, DELETE, and commit latency.
- [ ] Measured WAL/redo, index size, CPU, I/O, lock waits, and replication impact.
- [ ] Verified correctness, duplicates, NULLs, and boundary conditions.
- [ ] Repeated benchmarks and archived raw outputs/DDL/plans.
- [ ] Decided to keep, modify, or drop the index based on the overall workload.
- [ ] Prepared rollout, monitoring, and rollback plans suitable for the DBMS.

Designing a composite index begins with real query patterns and condition ordering: equality, range, ordering, and returned columns. A composite index can reduce scans, sorts, and lookups for read queries, while increasing storage and write maintenance overhead—especially when key or INCLUDE columns change frequently. Measure the baseline, build a single candidate, inspect execution plans, benchmark both SELECT and INSERT/UPDATE/DELETE under identical conditions, and decide based on SLOs and the overall workload rather than a single latency number.
