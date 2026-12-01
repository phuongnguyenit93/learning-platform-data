# High CPU: Distinguishing Computation, Planning, and Too Many Small Queries

High database CPU can stem from a single query performing heavy computation, the optimizer parsing and planning too many distinct SQL statements, or the application sending thousands of small queries whose per-call overhead adds up. These three scenarios have different signatures and require different fixes. Adding indexes, enlarging connection pools, or scaling CPU without identifying the category can consume more resources without improving throughput.

Within **DATABASE_PERFORMANCE**, database performance optimization must be grounded in workload measurements, execution plans, statistics, and data access mechanics. When CPU is high, pinpoint where CPU is spent: inside execution operators, inside parse/plan/compile, or across high-frequency small calls. At the same time, distinguish database CPU from application CPU, I/O wait time, locks, and network delays.

This lesson explains how to diagnose high CPU by symptoms, rank queries by total cost and per-call cost, analyze execution plans, spot N+1 and chatty SQL, improve statistics/indexes, control parallelism and concurrency, and run before/after measurements on PostgreSQL, MySQL InnoDB, and SQL Server.

## 1. What Does High CPU Mean?

High CPU indicates one or more cores are spending heavy cycles on computation. In a database, that work can include:

- Parsing, validating, and rewriting SQL statements.
- Planning queries, estimating cardinality, and choosing access paths.
- Executing scans, joins, sorts, hashes, aggregates, and expressions.
- Evaluating predicates, type conversions, JSON parsing, regex, or functions.
- Maintaining indexes, transaction metadata, and concurrency control.
- Encryption/decryption, compression, checksums, or configured data processing.
- Coordinating workers, parallel queries, and memory management.

A query can burn substantial CPU even without reading much from disk. For example, a regex query over millions of strings already resident in the buffer cache can consume high CPU with very few physical reads.

Conversely, a slow query is not necessarily CPU-bound. If a query spends most of its time waiting on storage, locks, network, or a connection pool, adding CPU may not help.

### Distinguish CPU Time from Elapsed Time

- **CPU time:** total CPU cycles actively spent processing.
- **Elapsed time:** wall-clock time from start to finish.
- **Wait time:** time spent waiting for resources or other events.
- **Queue time:** time spent waiting for a worker, connection, or execution slot.

For example, one SQL statement takes 5 seconds elapsed but uses only 300 ms of CPU while waiting on a lock. Another takes 800 ms elapsed and nearly 780 ms of CPU. The second statement is far more likely to be CPU-bound.

For parallel queries, total CPU time can exceed elapsed time because multiple workers use CPU simultaneously. Therefore, do not compare these two numbers as if they should always be equal.

## 2. Three Root-Cause Categories to Separate

| Category | Common symptoms | Diagnostic question |
|---|---|---|
| Execution CPU | A few queries have high CPU; large scans/joins/sorts/aggregates | Which operators are doing heavy computation? |
| Planning CPU | Many distinct SQL texts; rising parse/compile/plan counts and plan ratio | Are there too many SQL shapes or complex plans? |
| Too many small queries | Very high call counts; each call is fast, yet total CPU is large | Is there N+1, chatty application behavior, or missing batching? |

All three categories can appear together. An ORM application might emit thousands of tiny SELECTs; each query might get a separate plan due to embedded literals; and some queries might evaluate unnecessary expressions. In that case, execution, planning, and call volume all contribute.

### Do Not Look Only at Total Host CPU

Total host CPU can be consumed by an application server, backup agent, antivirus, compression, monitoring, or other processes. Identify which process and container are consuming CPU, then correlate with database activity.

If host CPU is high while the database process is low, investigate non-database workloads or CPU limits/virtualization. If the database process is high, break it down further by query, scheduler, threads, and engine metrics.

## 3. Separate CPU Bottlenecks from I/O, Locks, and Memory Pressure

Before tuning SQL, determine whether the database is actively burning CPU or waiting.

### CPU-Bound Signs

- Database process or container uses nearly all allocated CPU.
- Many sessions are actively executing with comparatively low I/O or lock wait time.
- Throughput gains stall when adding workers.
- Per-query CPU time is high.
- Query latency rises alongside CPU utilization.
- Runnable queues or scheduler pressure increase.

### I/O-Bound Signs

- Query elapsed time is high while CPU time is low.
- Physical read/write latency increases.
- Wait events tied to data files, page reads, log flushes, or temp I/O rise.
- Storage queue depth and latency increase together.
- CPU may remain largely idle while queries wait.

### Lock-Bound Signs

- Sessions wait on locks, latches, or other transactions.
- Query elapsed time rises without a matching rise in CPU.
- One long transaction blocks many sessions.
- Deadlocks or lock timeouts increase.

### Memory-Bound or Spill Signs

- Sorts or hashes spill to temporary storage.
- Memory grants or work memory are insufficient.
- Page evictions and cache churn rise.
- GC or memory pressure in the application layer holds connections open longer.
- CPU may rise due to multi-pass hashes/sorts or reprocessing data.

A system can be constrained by both CPU and I/O at the same time. Read wait events, execution plans, and host metrics over the exact same interval; avoid concluding from a single dashboard.

## 4. Measure CPU at the Right Scopes

Measure at least four layers:

1. **Host/VM:** per-core CPU utilization, run queue, context switches, CPU steal, or throttling.
2. **Database process/container:** CPU time, quotas, memory, and thread counts.
3. **Database scheduler/session:** active, runnable, waiting sessions, and parallel workers.
4. **Query fingerprint:** total CPU, average CPU, call count, elapsed time, rows, and logical I/O if exposed by the engine.

### Total CPU vs. Per-Query CPU

High total CPU can come from one heavyweight query or millions of tiny queries. Rank by both:

- Total CPU or total cost in the observation window: finds the largest system-wide contributors.
- Average CPU per call: finds queries expensive on each execution.

If a query uses 20 ms of CPU per call and runs 100,000 times, total CPU is roughly 2,000 seconds. Another query using 2 seconds per call but running only 10 times totals roughly 20 seconds. A small query can be the top CPU consumer purely through frequency.

### Normalize by Fingerprint

Group structurally identical SQL statements into fingerprints or digests, ignoring literal values to see total calls and aggregate cost. Then split by parameter or tenant when investigating differing data distributions.

Do not blindly lump every query into one fingerprint if parameter differences produce different plans or cardinalities. Use fingerprints to locate groups, then analyze representative parameter buckets.

## 5. Total Cost, Average Cost, and Call Frequency

For a given query shape, you can approximate total CPU contribution:

~~~text
Total CPU ≈ call count × average CPU per call
~~~

If only elapsed time is available rather than CPU time, the formula still ranks cumulative execution duration, but do not label it as CPU. A query waiting long on I/O or locks can top elapsed rankings without topping CPU rankings.

Inspect these together:

- Calls / executions.
- Total CPU or worker time if available.
- Average CPU per execution.
- Total elapsed and average elapsed time.
- Rows returned and rows examined.
- Logical reads/buffers.
- Sort/hash/temp metrics.
- Plan count or compile/plan time if available.

### Classification Example

| Query | Calls | Average CPU | Estimated Total CPU |
|---|---:|---:|---:|
| Status lookup | 200,000 | 0.4 ms | 80 seconds |
| Summary report | 20 | 1,500 ms | 30 seconds |
| Customer search | 5,000 | 8 ms | 40 seconds |

The status lookup has tiny per-call cost yet the highest total CPU. The summary report is expensive per call but runs infrequently. Their optimizations differ: reduce call counts or batch queries in the first case; inspect plans, scans, and aggregates in the second.

## 6. Execution CPU: Read Execution Plans for Expensive Operators

An execution plan describes how the database retrieves data and processes steps. When CPU is high, look for operators processing many rows, executing many loops, or performing heavy computation.

Operators to watch closely:

- Large Table/Sequential Scans.
- Nested Loops whose inner side executes too many times.
- Hash Joins or Hash Aggregates over large data sets.
- Large Sorts, `DISTINCT`, or Window Functions.
- Expressions, functions, or type conversions evaluated over many rows.
- Repeated scalar or correlated subqueries.
- Partition scans not pruned as expected.
- Parallel plans spawning excessive workers and coordination overhead.

Do not declare an operator expensive by name alone. Inspect actual rows, loops, CPU/elapsed time, buffers, spills, and input/output row counts.

### Estimated Rows vs. Actual Rows

The optimizer picks plans from estimates. If estimated rows is 100 while actual rows is 5 million, it may pick a Nested Loop or allocate inadequate memory. Cardinality errors often drive high CPU by triggering excessive lookups, joins, or sorts.

Find nodes with wide gaps between estimated and actual rows, especially early in the plan. Check statistics, histograms, correlations, predicates, and parameter distributions.

### Loops Multiply Cost

A node running once over 1 million rows has a different cost profile than a node running 1 million times looking up a few rows each time. In a Nested Loop, the inner node can have very high loop counts. Multiply loop count by rows and per-loop cost to gauge true scale.

## 7. Planning CPU: Parse, Optimize, and Compile

A database must process SQL before running it. Depending on the engine, this includes parsing, name resolution, rewrite/normalization, permission checks, cardinality estimation, join ordering, index selection, and plan generation.

Planning CPU can rise when:

- The application sends too many distinct SQL strings.
- Literal values are concatenated directly into SQL text.
- Queries contain many joins or complex expressions.
- Query generators emit unnecessary variants.
- Prepared statements are repeatedly created and discarded.
- The plan cache suffers churn or low reuse.
- Schema/statistics changes trigger invalidation or recompilation.
- High partition counts force the planner to evaluate many objects.

### Parse/Plan Time vs. Execution Time

A statement may take a couple milliseconds to plan and hundreds of milliseconds to run. At tens of thousands of SQL statements per second, even a few milliseconds of planning becomes significant CPU overhead.

Conversely, a complex SQL statement may burn heavy planning CPU while running only once. Look at total planning time and plan counts, not execution time alone.

### Stable SQL Text

Use bind parameters / `PreparedStatement` to keep SQL structure stable. This helps drivers or databases reuse statements and reduce SQL text proliferation. Exact mechanics depend on driver and engine; not every `PreparedStatement` creates a server-side prepared plan or reuses a single plan by default.

### Plan Caching Is Not Always Beneficial

A shared plan may not suit all parameter values when data distribution is heavily skewed. For example, a small tenant has a few hundred rows while a large tenant has tens of millions. A plan good for one may hurt the other.

Measure planning CPU alongside runtime across parameter buckets. When separate plans are needed, use engine-supported parameter-sensitive plan features or controlled tuning validated by benchmarks; avoid concatenating literals haphazardly and creating unbounded plan variants.

## 8. Too Many Small Queries: Why Does Total CPU Grow Large?

A tiny query may take only a few hundred microseconds of CPU. Yet if the application executes it hundreds of thousands of times, the database repeats command intake, session checks, binding, execution, result delivery, and stats tracking every time.

Costs can include:

- Parse/plan if statements are not reused.
- Permission and metadata lookups.
- Index/heap page reads and predicate evaluation.
- ResultSet/cursor setup and data serialization.
- Network protocol handling and round trips.
- Transaction, lock, and statement state management.
- Log writes if each statement is its own write transaction.

Network round trips primarily inflate elapsed time and concurrency; not every millisecond of network transit burns database CPU. Still, high statement volume increases per-statement CPU overhead and active session count.

### N+1 Queries

N+1 is a classic ORM pattern:

1. The first query fetches a list of 500 orders.
2. For each order, the application runs another query to fetch the customer or line items.
3. Total queries become 1 + 500 or more.

Even if each query is tiny and looks fast individually, total call count, parse/execute overhead, and round trips become huge.

Example of N+1:

~~~java
List<Order> orders = orderRepository.findRecentOrders();

for (Order order : orders) {
    Customer customer = customerRepository.findById(order.customerId());
    order.setCustomer(customer);
}
~~~

This can be replaced with a join or a batch query fetching all needed customers for the key set, depending on the data model:

~~~sql
SELECT
    o.order_id,
    o.created_at,
    c.customer_id,
    c.customer_name
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.created_at >= ?;
~~~

Or use two batched queries: fetch `orders`, collect `customer_id` values, then query `customers` with an `IN`/array parameter and map in the application. Pick the approach matching cardinality and data volume.

### Chatty SQL

A chatty application sends many small statements sequentially:

~~~text
Request
  |
  +--> SELECT account
  |
  +--> SELECT settings
  |
  +--> SELECT permissions
  |
  +--> SELECT preferences
  |
  +--> UPDATE last_seen
  |
  +--> INSERT audit row
~~~

If statements are independent, consolidate them with joins, batching, stored procedures, or a single targeted projection query. If later statements depend on earlier results, consider cutting round trips or moving cohesive logic closer to the database where appropriate.

Do not merge everything into one giant query if doing so complicates cardinality, memory, or plans. The goal is lower total cost, not minimizing SQL statement count at any price.

## 9. Spot Excessive Queries from the ORM or Application Layer

Signs include:

- Queries/second spike without a matching rise in API requests.
- Multiple SQL statements with the same fingerprint repeat per entity.
- Tiny queries returning one or a few rows have huge call counts.
- Connection acquisition and network round trips consume a large share of request time.
- ORM lazy loading fires inside loops.
- SQL logs show the same query called back-to-back with different keys.
- Multiple single-row `UPDATE` statements could be batched.
- One API request emits dozens or hundreds of database spans.

### Use Traces to Link Queries to Requests

Attach trace/correlation IDs to requests and database spans. A trace containing 1,000 small database spans signals N+1 or chatty SQL. Combine this with query fingerprints to identify repeated statements.

Do not log raw sensitive bind values. Use fingerprints, parameter types, row counts, and policy-compliant masked metadata.

### Measure Query Count per Request

Track query count per request across p50/p95/p99. If an endpoint normally runs 5 queries but p95 runs 200, inspect conditional branches or abnormal lazy loading.

Compare query count against returned entity count. A nearly linear relationship between entities returned and extra queries usually indicates N+1.

## 10. Reduce Call Counts While Preserving Semantics

Common techniques:

### Intentional Joins and Projections

Fetch related data in one query when relationships and cardinality fit. Select only needed columns to avoid transferring redundant data.

### Batch Lookups

Collect lookup keys and fetch them in one `IN`, array, or table-valued parameter query depending on the engine. Cap list sizes to stay within bind limits and avoid poor plans.

### Batch Writes

Use `PreparedStatement` batching, multi-row inserts, or bulk APIs. Choose batch sizes based on commit cost, lock duration, log throughput, and memory.

### Fetch Size and Streaming

When reading many rows, tune driver fetch size or cursors to avoid one round trip per row while avoiding loading the entire result into heap memory. Fetch size is a hint whose exact behavior depends on the driver.

### Cache Slow-Changing Data

Cache metadata or reference data if consistency policy allows. Caching reduces database calls, but requires TTLs, invalidation, and stale-data controls.

### Materialize or Precompute

For frequently repeated aggregations, consider summary tables, materialized views, or cached results. Weigh refresh overhead, staleness tolerance, and write amplification.

## 11. Compute-Heavy Queries: Scans, Filters, and Expressions

CPU rises when the database inspects too many rows or evaluates expressions row by row.

For example:

~~~sql
SELECT order_id
FROM orders
WHERE LOWER(email) = LOWER(?);
~~~

Without an expression index or equivalent strategy, the database may evaluate `LOWER` across many rows. The fix depends on collation, data normalization, and search requirements.

Patterns to review:

- Functions applied to columns in `WHERE`.
- `CAST`/`CONVERT` on indexed columns.
- `LIKE` with a leading wildcard.
- Regex or full-text expressions over large sets.
- Repeated JSON extraction per row.
- UDFs or scalar functions invoked across millions of rows.
- `OR` conditions hindering index path selection.
- Non-selective predicates or late-applied filters.

### SARGability

Predicates capable of leveraging an index to narrow a data range are often called SARGable. Non-SARGable predicates can force the database to evaluate expressions over many rows.

Date-filtering example:

~~~sql
-- May prevent range seek on the created_at index
WHERE DATE(created_at) = ?

-- Use a half-open range on the raw column
WHERE created_at >= ?
  AND created_at < ?;
~~~

The second form usually enables an index range seek if index and parameter types align. Account carefully for timezones and day boundaries.

### Implicit Conversions

If a column is `BIGINT` and the application binds a `VARCHAR`, the database may apply an implicit conversion. If the conversion wraps the column or changes collation, an index seek may be bypassed.

Bind matching types and inspect plans or engine conversion warnings. Do not try fixing conversions by adding indexes before understanding the mismatch.

## 12. CPU-Intensive Sorts, Hashes, Joins, and Aggregates

### Sorts

`ORDER BY`, `DISTINCT`, window functions, and merge joins may require sorting large datasets. When inputs are large or unordered, sorting burns CPU and memory; if it spills, it adds temp I/O.

Cut cost by filtering earlier, narrowing row width, limiting rows, or adding an index supporting the sort order when overall gains outweigh write cost.

### Hash Joins and Hash Aggregates

A hash join builds a hash table from one side and probes it with the other. A hash aggregate groups rows by key. If inputs are large, group counts are high, or memory grants are insufficient, CPU and temp I/O rise.

Inspect build/probe row counts, estimated vs. actual cardinality, memory grants, spills, and multi-pass counts.

### Nested Loops

Nested Loops shine when the outer input is small and the inner side has an efficient index. If the outer input is large and the inner side repeatedly scans or performs excessive lookups, CPU can skyrocket.

### `DISTINCT` and `GROUP BY`

`DISTINCT`/`GROUP BY` can force a sort or hash. If input rows are already unique on the key or can be aggregated earlier, adjust query shape. Never strip `DISTINCT` if it enforces deduplication semantics.

## 13. Statistics and Cardinality Estimation

The optimizer relies on statistics to estimate row counts and value distributions. Stale or coarse statistics can lead to CPU-heavy plans.

Check:

- Last analyze/update statistics time.
- Estimated rows vs. actual rows.
- Histograms and selectivity.
- Data skew by tenant/status/time.
- Correlation across multiple columns.
- Representative parameter values.
- Partition-level vs. global statistics per engine.

### Refresh Statistics After Major Changes

Bulk loads, large deletes, backfills, or distribution shifts can make statistics unrepresentative. Updating statistics/analyzing can help the optimizer select a better plan.

Do not run analyze continuously without cause. Collecting statistics also consumes CPU and I/O; schedule thoughtfully and monitor outcomes.

### Extended and Multi-Column Statistics

When columns are correlated, assuming independence causes cardinality errors. Some engines support multi-column or expression statistics. Use them when plans show systematic misestimates on queries filtering multiple correlated columns.

## 14. Indexes Can Reduce CPU—or Increase CPU

A well-matched index reduces rows read and predicates evaluated. However, every extra index adds maintenance overhead on `INSERT`/`UPDATE`/`DELETE`, grows storage, and increases cache pressure.

Before adding an index, identify:

- Which query fingerprints will benefit.
- Which predicates and `ORDER BY` clauses need support.
- Estimated vs. actual row counts.
- Selectivity of leading columns.
- Whether the index avoids a sort or table lookup.
- Write overhead, storage, and cache footprint.
- Whether redundant indexes already exist.

### Indexes Do Not Replace Query Design

If a query needs 70% of a table's rows, a scan can be cheaper than index lookups plus heap fetches. If a query returns 5 rows by scanning 10 million, the right index can sharply cut CPU and I/O.

### Covering Indexes

An index holding all queried columns can avoid heap/table lookups in some engines. Yet wide indexes grow size, cache footprint, and write cost. Add `INCLUDE` or covering columns only when workload evidence proves the net benefit.

### Partial/Filtered Indexes

If queries consistently target a small subset of rows, a partial or filtered index stays smaller and more selective. Query predicates must align with the index filter and engine support.

## 15. Parallelism: Accelerating a Query or Overloading CPU?

Parallel queries split work across multiple workers. That can cut elapsed time for a large query while raising total CPU consumption or competing with other queries.

For example, a scan/aggregate query might use 8 workers. If 20 such queries run concurrently, the database may face a surge of runnable workers and CPU scheduling overhead.

### When Parallelism Helps

- Analytical queries reading large data volumes.
- Operators that partition cleanly across workers.
- Ample CPU and memory bandwidth headroom.
- Interactive OLTP workloads remain protected.
- Total throughput improves and p95/p99 stays acceptable.

### When Parallelism Hurts

- Many heavy queries execute concurrently.
- Small queries spawn unnecessary parallel workers.
- Worker coordination and data exchange overhead dominate.
- CPU is already saturated.
- Memory grants multiply per worker.
- Reporting workloads starve OLTP of CPU.

### Tune by Workload

Parallelism can be capped globally, per query, or per workload group depending on the engine. SQL Server provides `MAXDOP` and cost threshold settings; PostgreSQL offers parallel worker settings; MySQL parallelism depends on engine/feature and version. Never copy tuning values blindly across engines.

Benchmark mixed workloads, not a single isolated query. The target is system-wide throughput and tail latency, not one query's best elapsed time.

## 16. Planning CPU and Proliferating SQL Texts

If an application builds SQL by concatenating literals:

~~~java
String sql = "SELECT balance FROM accounts WHERE account_id = " + accountId;
~~~

Each `accountId` can generate a distinct SQL text. Depending on the engine, this increases parsing/compiling, lowers plan reuse, or churns caches.

Use bind parameters:

~~~java
String sql = "SELECT balance FROM accounts WHERE account_id = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, accountId);
    // execute
}
~~~

This keeps SQL shape consistent and protects input values. Still, server-side preparation and plan reuse depend on driver and database behavior. If parameters are heavily skewed, one shared plan may not suit every value.

### Query Generators and Variant Explosion

ORMs can generate varying SQL due to:

- Changing predicate order.
- Variable-length `IN` lists.
- Screen-dependent column projections.
- Dynamic table or schema names.
- Embedded literal values.
- Optional predicates added or omitted.

Check fingerprint counts and plan counts. Standardize SQL shapes where sensible, without forcing disparate cases into one convoluted query that yields a poor plan.

## 17. PostgreSQL: Finding High-Cost Queries

When `pg_stat_statements` is installed and enabled, you can inspect calls, execution times, rows, and buffer stats by query fingerprint.

~~~sql
SELECT
    queryid,
    calls,
    round(total_exec_time::numeric, 2) AS total_exec_ms,
    round(mean_exec_time::numeric, 3) AS mean_exec_ms,
    rows,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_written,
    left(query, 160) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
~~~

**Note:** `total_exec_time` and `mean_exec_time` measure elapsed execution time, not pure CPU time. They are valuable for ranking time-consuming database queries, but pair them with wait events and host metrics to confirm CPU usage. With `track_planning` enabled, `pg_stat_statements` also reports planning time—likewise measured wall time rather than exact CPU cycles.

### Inspect Active Sessions

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS elapsed,
    left(query, 160) AS query_sample
FROM pg_stat_activity
WHERE state = 'active'
ORDER BY query_start;
~~~

An active session with no `wait_event` may be burning CPU, though you should cross-check process CPU and profiling rather than treating the state as a direct CPU measurement.

### Read Plans

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

Examine actual rows, loops, buffers, sorts, joins, and estimated/actual gaps. `EXPLAIN ANALYZE` executes the query and carries measurement overhead; on write statements, it mutates data. Run it in a safe environment or inside a rollback-capable transaction where appropriate.

To measure per-query CPU in PostgreSQL, use OS-level profilers or specialized extensions such as `pg_stat_kcache` if installed and approved. Do not assume such extensions are available by default.

## 18. MySQL InnoDB: Digests and Statement Analysis

Performance Schema records statement stats by digest. For example:

~~~sql
SELECT
    DIGEST_TEXT,
    COUNT_STAR AS calls,
    ROUND(SUM_TIMER_WAIT / 1000000000000, 2) AS total_seconds,
    ROUND(AVG_TIMER_WAIT / 1000000000000, 6) AS avg_seconds,
    SUM_ROWS_EXAMINED,
    SUM_ROWS_SENT
FROM performance_schema.events_statements_summary_by_digest
ORDER BY SUM_TIMER_WAIT DESC
LIMIT 20;
~~~

`TIMER_WAIT` in Performance Schema is expressed in picoseconds under supported configurations; the division above converts to seconds. These numbers reflect instrumented wait/execution duration, not pure CPU time.

You can use `sys.statement_analysis` when the `sys` schema is installed for easier summary reading. Compare `rows_examined` vs. `rows_sent`, sorted rows, temporary tables, and query counts to spot queries processing excessive data or executing too often.

Per-process/thread CPU requires OS tooling and proper monitoring. Do not infer exact CPU from `TIMER_WAIT`.

Use `EXPLAIN` or `EXPLAIN ANALYZE` depending on version to inspect access paths, actual rows, and iterator timings. Check indexes, join order, rows examined, sorts, and filter expressions.

## 19. SQL Server: CPU Time, Worker Time, and Schedulers

SQL Server provides DMVs to rank queries by worker time. For example:

~~~sql
SELECT TOP (20)
    qs.execution_count,
    qs.total_worker_time / 1000.0 AS total_cpu_ms,
    (qs.total_worker_time / NULLIF(qs.execution_count, 0)) / 1000.0
        AS avg_cpu_ms,
    qs.total_elapsed_time / 1000.0 AS total_elapsed_ms,
    SUBSTRING(
        st.text,
        (qs.statement_start_offset / 2) + 1,
        (
            (CASE qs.statement_end_offset
                WHEN -1 THEN DATALENGTH(st.text)
                ELSE qs.statement_end_offset
             END - qs.statement_start_offset) / 2
        ) + 1
    ) AS statement_text
FROM sys.dm_exec_query_stats AS qs
CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) AS st
ORDER BY qs.total_worker_time DESC;
~~~

`total_worker_time` is cumulative worker CPU time for executions currently in the plan cache; it sums CPU across parallel workers. DMVs reflect only cached plans and counters over their cache lifetime, so sample periodically and account for resets or evictions.

Cross-check with:

- Query Store runtime stats for CPU and duration over specific intervals.
- `sys.dm_os_schedulers` to observe `runnable_tasks_count`.
- Wait statistics to separate `SOS_SCHEDULER_YIELD` from I/O, lock, or memory waits.
- Actual execution plans and `SET STATISTICS TIME, IO ON` in a safe environment.

`SOS_SCHEDULER_YIELD` occurs when a worker yields the scheduler after exhausting its CPU quantum; interpret it in full context rather than as a standalone diagnosis. Query Store and DMVs expose CPU time separately from elapsed time.

## 20. Java Applications: Measuring Query Count and Eliminating N+1

An endpoint returning a list of orders may issue one query for orders plus one customer query per order. To detect this:

- Attach a trace ID to every request.
- Record database span/query count per request.
- Group SQL statements by fingerprint.
- Compare query count against returned entity count.
- Measure connection acquire time, execute time, and `ResultSet` read time.
- Inspect ORM lazy loading and SQL logs in an appropriate environment.

Example batching related lookups:

~~~java
List<Order> orders = orderRepository.findRecentOrders();

Set<Long> customerIds = orders.stream()
    .map(Order::customerId)
    .collect(Collectors.toSet());

Map<Long, Customer> customers =
    customerRepository.findByIds(customerIds).stream()
        .collect(Collectors.toMap(Customer::id, Function.identity()));

for (Order order : orders) {
    order.setCustomer(customers.get(order.customerId()));
}
~~~

This snippet illustrates a batch lookup. The repository can use `IN` placeholders, array parameters, or table-valued parameters depending on the database and driver. Handle empty lists, cap batch sizes, and preserve data ordering/semantics.

Do not enable SQL logging with sensitive values in production. Use fingerprints and masked bind metadata to catch N+1 issues while staying compliant with data policies.

## 21. Step-by-Step High-CPU Investigation Workflow

A practical workflow:

1. **Confirm scope:** Is CPU high on the host, VM, container, or database process?
2. **Select the time window:** Pinpoint start time, duration, and overlap with batch jobs, backups, or traffic peaks.
3. **Measure throughput:** QPS/TPS, request rate, session count, and concurrency.
4. **Separate CPU from waits:** Compare CPU time, elapsed time, lock waits, I/O waits, and queues.
5. **Rank fingerprints:** Total CPU (if available), total elapsed, calls, averages, and rows examined.
6. **Classify the cause:** Heavy execution, planning/compile overhead, or too many small queries.
7. **Inspect execution plans:** Estimated/actual rows, loops, access paths, joins, sorts, hashes, and spills.
8. **Check statistics:** Freshness, skew, correlation, and parameter distributions.
9. **Check application traces:** Query count/request, N+1, chatty SQL, batching, and connection hold time.
10. **Check concurrency:** Workers, parallelism, pool sizes, and workload classes.
11. **Apply one hypothesis-driven change:** Reduce rows, reduce calls, improve the plan, or throttle concurrency.
12. **Re-benchmark:** Same data, query mix, concurrency, and cache conditions.
13. **Monitor production:** p95/p99, CPU, throughput, errors, locks, I/O, and write cost.
14. **Document outcomes:** Baseline, change, impact, and rollback criteria.

### Prioritization

Prioritize queries or query groups with the largest aggregate contribution, a clear fix path, and low risk. You do not always start with the highest per-call CPU query if it runs only a few times and does not threaten SLOs.

## 22. Diagnostic Example: CPU Spikes While Every Query Looks Fast

An e-commerce service sees database CPU jump from 35% to 90% after deploying a new application version. API p95 rises from 120 ms to 260 ms. Query logs show numerous `SELECT` statements fetching customers by ID; each query takes under 1 ms.

### Initial Evidence

- Calls to the customer-lookup fingerprint increased 40x.
- Average CPU per call is low.
- Total execution time of this fingerprint tops the chart.
- One request returning 50 orders triggers roughly 51 database queries.
- The database shows no notable increase in I/O latency.
- The lookup execution plan uses an appropriate index seek/lookup.

### Hypothesis

Individual query plans are not the bottleneck. The application introduced an N+1 pattern that multiplied call volume and accumulated parse/execute/protocol overhead.

### Fix and Verification

1. Use a batch lookup to fetch customers for the set of `customer_id`s.
2. Keep the projection limited to required columns.
3. Cap `IN` batch sizes per driver/database limits.
4. Measure query count per request before and after.
5. Compare total CPU, calls, p95/p99, and throughput.
6. Check memory and response payload to ensure no overfetching.

If query count drops from ~51 to 2 and database CPU drops under the same traffic, the hypothesis is supported. If CPU stays high, inspect other queries and planning/compile metrics next.

## 23. Diagnostic Example: One Aggregation Query Saturating CPU

A report calculating 90-day revenue by tenant runs against a large `orders` table. Database CPU spikes sharply whenever the report runs.

### Evidence

- Call count is low, yet per-call CPU and total CPU are both high.
- The plan scans tens of millions of rows.
- Hash Aggregate processes a huge number of groups.
- Estimated rows diverge sharply from actual rows.
- Several predicates wrap the timestamp column in functions.
- Temp spills occur when memory grants run short.

### Remediation Direction

- Rewrite time predicates as half-open ranges on the raw column.
- Inspect statistics and tenant distribution.
- Evaluate indexes aligned with filters and grouping.
- Narrow input columns and rows early.
- Assess incremental aggregation or summary tables.
- Limit reporting concurrency to protect OLTP traffic.
- Benchmark over the same time range with representative tenants.

Do not simply add an index. If the report genuinely reads most of the data, a scan may remain optimal; pre-aggregation or workload isolation may deliver far greater gains.

## 24. Diagnostic Example: Rising Planning CPU

An application constructs SQL text by concatenating literals and generates many filter variations. As traffic grows, database CPU climbs even though average execution time barely changes.

### Evidence

- Distinct query fingerprints or plan cache entries increase.
- Many SQL statements differ only in literals or predicate ordering.
- Planning/compile counts climb.
- Calls spread thinly across many distinct SQL texts.
- Each query processes few rows and executes quickly.

### Remediation Direction

- Use bind parameters for literal values.
- Normalize predicate ordering and SQL shape in the query builder.
- Reuse `PreparedStatement`s within sensible connection scopes.
- Check driver/server-side prepare and statement cache behavior.
- Monitor plan reuse, planning/compile time, and cache memory.
- Segment heavily skewed parameters so shared plans do not cause regressions.

Do not force every query onto one generic plan if parameter skew is severe. Measure planning CPU and execution CPU separately before picking a plan-reuse strategy.

## 25. Benchmarks to Confirm CPU Improvements

Benchmarks must preserve comparable conditions.

### Baseline Metrics to Capture

- Database CPU by process/core.
- Query throughput and transaction throughput.
- p50/p95/p99 latency.
- Total CPU or worker time per fingerprint if available.
- Calls and average cost.
- Planning/compile metrics.
- Logical reads, physical reads, rows examined.
- Lock waits, I/O waits, temp spills.
- Connection pool wait and query count/request.
- Write throughput and index maintenance cost.

### Test Scenarios

1. Run steady-state load below capacity.
2. Run controlled bursts.
3. Test small/large and rare/common parameter buckets.
4. Compare isolated queries against a mixed workload.
5. Test realistic concurrency.
6. Test warm cache and controlled cold cache if applicable.
7. Run long enough to observe caching, plan stability, and background tasks.
8. Verify correctness of query results after optimization.

### Success Indicators

- CPU seconds per request or transaction decrease.
- Completed throughput rises or stays steady with lower CPU.
- p95/p99 meets SLO.
- Query count/request drops when fixing N+1.
- Planning/compile cost drops when SQL shapes stabilize.
- Rows examined and logical reads decrease with better access paths.
- Write latency, lock contention, and replication lag do not worsen.

If CPU drops while latency rises or throughput falls, check whether the system was over-throttled or the workload simply shifted to another bottleneck.

## 26. Common Pitfalls

- **Equating elapsed time with CPU time:** queries waiting on locks or I/O can have high elapsed time with low CPU.
- **Watching only total CPU:** hides which process or query is consuming it.
- **Ranking only by average cost:** misses high-frequency small queries.
- **Ranking only by total elapsed time:** mistakes wait time for CPU burn.
- **Adding indexes immediately when CPU rises:** indexes add write CPU and cache footprint.
- **Growing connection pools when CPU is saturated:** more concurrency increases CPU scheduling and contention.
- **Enabling maximum parallelism:** can speed up one query while degrading total CPU and other workloads' p99.
- **Reading only estimated plans:** misses actual rows and loop multipliers.
- **Neglecting statistics:** stale distributions mislead the optimizer into CPU-heavy plans.
- **Assuming `PreparedStatement` always caches plans:** behavior varies by driver and engine.
- **Merging everything into one giant query:** can complicate plans and memory grants.
- **Missing N+1 patterns:** individual small queries look fast while total calls overwhelm CPU.
- **Measuring DB CPU without app CPU:** risks optimizing the wrong layer.
- **Running `EXPLAIN ANALYZE` on production writes:** mutates data and adds load.
- **Changing multiple variables at once:** prevents attributing improvements accurately.
- **Benchmarking only single queries:** misses concurrency contention and mixed workloads.

## 27. High-CPU Investigation Checklist

- Confirm whether high CPU is on the host, VM, container, or database process.
- Check CPU quotas, throttling, and actual allocated cores.
- Record QPS/TPS, concurrency, and incident start time.
- Separate CPU time, elapsed time, queue time, and wait time.
- Rank queries by total CPU, average CPU, and call count.
- Use fingerprints/digests to group SQL shapes.
- Measure planning/compile overhead if exposed by the engine.
- Locate queries with high rows examined, high loops, or heavy operators.
- Compare estimated rows against actual rows.
- Check statistics, data skew, and parameter distributions.
- Check functions on columns, implicit conversions, and non-SARGable predicates.
- Look for sorts/hashes, spills, regex, JSON parsing, and expensive UDFs.
- Inspect parallel workers and runnable queues.
- Count queries per request to uncover N+1 or chatty SQL.
- Check `PreparedStatement` usage, plan reuse, and driver statement caching.
- Measure connection pool wait and connection hold duration.
- Benchmark one change at a time under a representative workload.
- Monitor p95/p99, throughput, CPU/request, and write cost post-change.
- Document baseline, hypothesis, results, and rollback criteria.

## Conclusion

High database CPU must be classified before tuning. Compute-heavy queries demand inspecting execution plans, cardinality, operators, and access paths. Elevated planning CPU requires checking SQL shape counts, parse/compile rates, statement reuse, and plan caches. Too many small queries point to call volume, query counts per request, N+1 patterns, chatty SQL, and batching opportunities.

Separate CPU time from elapsed and wait time, rank by both total cost and per-call cost, and link query fingerprints with execution plans and application traces. Fixing the true root cause lowers CPU per request, boosts throughput, and stabilizes tail latency. Always benchmark changes under mixed workloads to confirm cost did not merely shift to I/O, locks, memory, or the write path.
