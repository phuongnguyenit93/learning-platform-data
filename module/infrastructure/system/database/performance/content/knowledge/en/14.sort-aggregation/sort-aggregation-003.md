# Sort Memory, Temporary Data, and Disk Spill Indicators

## Learning Objectives

After this lesson, you will be able to:

- Explain how a database engine allocates memory for sorting, grouping, and operators that require a workspace.
- Distinguish between temporary data created by design and an operator spilling intermediate data from RAM to disk (spill).
- Identify signs of sort or hash spills through execution plans, statistics, logs, and I/O activity.
- Pinpoint root causes such as cardinality misestimates, oversized intermediate datasets, wide rows, missing indexes, or concurrency pressure.
- Choose measures to reduce memory usage and temporary I/O without causing RAM exhaustion when multiple queries run concurrently.

## 1. Why Does Sorting Require Memory?

Database queries frequently need to sort results for `ORDER BY`, pagination, ranking, deduplication, or to serve certain types of JOINs and aggregations. The engine may have to hold sort keys along with row information in a workspace to compare and reorder data.

Example:

```sql
SELECT order_id, customer_id, created_at, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC;
```

If an access path already delivers rows in `created_at DESC` order, the DBMS can read in index order and avoid a separate sort step. If no suitable access path exists, the DBMS typically must fetch qualifying rows and then sort them.

Sort memory (or sort workspace) is the memory area dedicated to that operation. It holds the data or structures representing the data to be sorted. The required size depends on:

- Input row count.
- Row width or the size of sort keys and row pointers.
- Number of columns and expressions used for sorting.
- The chosen algorithm, such as full sort versus top-N sort.
- Number of concurrent sort/hash operations and how the DBMS allocates memory.

When the intermediate dataset fits within the memory budget, the operation can complete in RAM. When it exceeds the budget, the DBMS may write processed data chunks to temporary storage and read them back later to continue.

## 2. Temporary Data and Spills Are Distinct Concepts

Temporary data is intermediate data generated during query execution. It can be used for sorting, hashing, materialization, internal temporary tables, window functions, or other processing steps.

A spill (spilling to disk) occurs when an operator needs more memory than it was granted or allowed to use, forcing it to offload part of its intermediate data to temporary storage. Depending on the DBMS, this data may reside in temporary files, a temporary tablespace, or `tempdb`.

Not every use of temporary data is an incident:

- A query may intentionally create a temporary table or materialize a result set by design.
- A large sort may use external merge sort as a valid execution strategy when the dataset does not fit in RAM.
- A hash join or hash aggregate may partition data into multiple batches and process them sequentially.
- Some queries require temporary files even when the server has plenty of free RAM, due to memory grant limits, workspace configuration, or concurrency pressure.

What requires investigation is whether temporary data introduces latency, I/O, storage consumption, or resource contention exceeding targets. Simply seeing temporary files is insufficient to conclude a query is poorly optimized.

## 3. How Does External Sort Work?

When data does not fit in memory, an external sort algorithm typically divides the data into chunks:

1. Read a chunk of data into RAM and sort it.
2. Write the sorted chunk as a run to a temporary file.
3. Repeat until the entire input has been converted into runs.
4. Read the runs and merge them in order, potentially across multiple merge passes.
5. Return the sorted results and release the temporary data.

```text
Input data
      |
      v
Split into chunks that fit in memory
      |
      v
Sort each chunk in RAM
      |
      v
Write sorted runs to temporary files
      |
      v
Merge runs in order
      |
      v
Sorted result
```

External sort enables processing datasets larger than RAM, but incurs extra cost for writing and reading temporary files, coordinating merges, and potentially multiple I/O passes. If temporary storage is slow or many queries spill simultaneously, latency can spike sharply.

### Full Sort and Top-N Sort

With an unbounded `ORDER BY`, the DBMS may need to sort the entire result set. If the query includes `LIMIT`, the DBMS may pick a top-N algorithm that keeps only the best candidates in memory instead of maintaining the full ordering.

Example:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = 4201
ORDER BY created_at DESC
LIMIT 20;
```

Top-N can reduce memory and sorting work, but the system may still have to read many rows to identify the 20 newest ones if no suitable index exists. An index on `(customer_id, created_at DESC)` can allow reading the exact key range in order and stopping early.

## 4. Memory for GROUP BY, DISTINCT, and Hashing

Sorting is not the only operator that requires memory. The following queries can generate large intermediate datasets:

```sql
SELECT customer_id, SUM(total_amount)
FROM orders
GROUP BY customer_id;

SELECT DISTINCT customer_id
FROM orders;

SELECT c.customer_id, COUNT(o.order_id)
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
```

For GROUP BY or DISTINCT, the optimizer may choose:

- **Sort-based aggregation:** sort by grouping keys, then aggregate consecutive rows with matching keys.
- **Hash aggregation:** use an in-memory hash table to accumulate results by grouping key.

Hash joins also need memory to hold the hash table for one of the inputs. If the number of groups or hash table size exceeds the budget, the DBMS may spill, split into batches, or switch strategies.

In an execution plan, inspect both sort and hash operators. A query without `ORDER BY` can still spill due to `GROUP BY`, `DISTINCT`, hash joins, window functions, or intermediate materializations.

## 5. Spill Indicators in Execution Plans

The execution plan is usually the most direct diagnostic source. Indicators vary by DBMS and version.

| DBMS | Common Indicators |
| --- | --- |
| PostgreSQL | `Sort Method: external merge` and `Disk` info; temp buffer reads or writes; hash with multiple batches |
| SQL Server | Sort or Hash Match spill warnings in the actual execution plan; memory grant and tempdb usage details |
| MySQL | Increasing `Sort_merge_passes`; increasing internal temporary tables on disk; EXPLAIN/Performance Schema info depending on version |

### PostgreSQL: External Merge Sort

Run the query with `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, created_at, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC;
```

When a sort does not fit in memory, the Sort node details may display output like:

```text
Sort
  Sort Key: created_at DESC
  Sort Method: external merge  Disk: ...
```

`external merge` indicates the sort used an out-of-memory sorting method; `Disk` indicates the amount of temporary data involved as reported by that version. If the sort finishes in RAM, you may see `quicksort` or another method along with memory consumed. `top-N heapsort` indicates the engine maintained only the top candidates when an eligible limit was present.

For hashes, a batch count greater than one indicates data was partitioned into multiple batches rather than held entirely in a single hash table. Inspect the actual plan details and accompanying temp I/O.

### SQL Server: Spill Warnings and Memory Grants

In the actual execution plan, open the properties of Sort or Hash Match operators. Depending on version and tooling, warnings may describe data spilled to tempdb, spill levels, or the amount of data written/read.

A memory grant is the memory workspace reserved for memory-consuming operators in a query. If the grant is smaller than actual demand, sorts or hashes can spill. If the grant is vastly larger than needed, the query holds memory unnecessarily and reduces concurrency for other queries.

Do not look solely at the warning while ignoring context: inspect requested, granted, and used memory, grant wait time, estimated cardinality, and actual rows. A query with a small grant processing few rows may be completely normal.

### MySQL: Sort Merge and On-Disk Temporary Tables

MySQL may use filesort when result order is not supplied by an index. Filesort is the name of the sorting mechanism and does not by itself prove a disk spill occurred. If multiple merge passes are required, the `Sort_merge_passes` metric may increase.

MySQL may also create an internal temporary table for operations like GROUP BY, DISTINCT, or materialization. Some temporary tables may transition from memory to disk when size limits are exceeded or in-memory storage conditions are not met.

Therefore, distinguish carefully among:

- `Using filesort`: a sorting step chosen by the optimizer; does not necessarily mean a spill occurred.
- `Sort_merge_passes`: reflects the number of merge passes in the sort algorithm, useful for tracking sort pressure.
- `Created_tmp_disk_tables`: counts internal temporary tables created on disk at the status scope; not a dedicated counter for every sort spill.

## 6. Monitoring Temp I/O and System-Level Statistics

A single plan shows a single execution. To find queries causing recurring pressure, combine statistics by query fingerprint and over time.

### PostgreSQL

`pg_stat_database` provides aggregated counters for temporary files and bytes per database. Example:

```sql
SELECT
    datname,
    temp_files,
    temp_bytes
FROM pg_stat_database
ORDER BY temp_bytes DESC;
```

These are cumulative counters since the last statistics reset; they do not identify a single query. Compare deltas between two points in time or correlate with query-level statistics.

If `pg_stat_statements` is enabled and the version exposes the corresponding columns, you can rank queries by temporary blocks:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    temp_blks_read,
    temp_blks_written
FROM pg_stat_statements
ORDER BY temp_blks_written DESC
LIMIT 20;
```

`temp_blks_read` and `temp_blks_written` show temporary blocks read/written at the statement statistics level. Combine these with call counts, total time, and mean latency to distinguish a rare but huge query from a small query running continuously.

PostgreSQL also provides the `log_temp_files` parameter to log temporary files exceeding a size threshold. Exact values and configuration depend on version and operational privileges; setting an appropriate threshold helps investigate large temp files without flooding logs.

### SQL Server

You can use actual execution plans to spot spills, memory grant DMVs to observe queries requesting or holding memory, and session/task space usage stats in tempdb to locate sessions generating heavy temporary data.

Example checking active memory grants:

```sql
SELECT
    session_id,
    request_time,
    grant_time,
    requested_memory_kb,
    granted_memory_kb,
    used_memory_kb,
    max_used_memory_kb,
    wait_time_ms
FROM sys.dm_exec_query_memory_grants
ORDER BY requested_memory_kb DESC;
```

This DMV reflects grants active at the moment the DMV is queried. It is not a full history of all spills that have occurred. To investigate historical spills, use Query Store, captured actual plans, or version-appropriate Extended Events, alongside tempdb space usage and I/O.

### MySQL

You can inspect status counters at session or global scope:

```sql
SHOW GLOBAL STATUS LIKE 'Sort_merge_passes';
SHOW GLOBAL STATUS LIKE 'Created_tmp_disk_tables';
SHOW GLOBAL STATUS LIKE 'Created_tmp_tables';
```

To understand the increase caused by a workload, record values before and after the test window. Global counters are affected by all sessions, so to attribute pressure to specific queries, combine Performance Schema statement digests with session-level observations.

## 7. Why Do Sorts or Hashes Spill?

Spills usually result from one or more factors:

### More Input Rows Than Expected

If statistics are stale or incomplete, the optimizer may underestimate row counts. Memory grants or sort/hash strategies chosen from that estimate can be insufficient for the actual data.

For example, the optimizer estimates a query returns only 5,000 orders, whereas it actually returns 2 million rows due to skewed status distribution. The sort receives far less memory than needed.

### Overly Wide Intermediate Rows

A sort may need to hold sort keys plus payload columns required for output. If a query uses `SELECT *` and each row contains JSON, long text, or large payloads, memory and temporary files can bloat rapidly.

Selecting only needed columns, or separating key retrieval first and fetching payloads after limiting row counts, can shrink intermediate data. Ensure any rewrite preserves semantics and does not introduce excessive lookup overhead.

### Missing Ordered Access Path

If an index can deliver rows in the required order, the DBMS can avoid sorting. Missing a suitable index or having mismatched column order can force the engine to sort many rows.

### High Cardinality and Group Counts

GROUP BY across millions of distinct keys may require a very large hash table. DISTINCT over a dataset with high uniqueness likewise tracks extensive state. As group counts grow, memory needed for hash aggregation scales accordingly.

### Concurrent Load and Allocation Limits

Each query may have an individual memory budget, yet total server RAM remains finite. Many concurrent sorts/hashes compete for memory; the DBMS must throttle grants or spill to protect system stability.

### Slow or Contended Temp Storage

Even when spill volume is modest, temporary files placed on slow storage or sharing disks with primary data files can inflate latency. Many queries writing temporary files simultaneously also create I/O queues and bandwidth contention.

## 8. Distinguishing Memory-Shortage Spills from Poor Plans

Increasing memory can reduce spills, but does not always fix the underlying cause. Categorize the symptoms:

| Indicator | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Actual rows much higher than estimate | Stale statistics or bad cardinality estimates | Check statistics, histograms, skew, and column correlation |
| Sort processes huge rows when only dozens are needed | Missing index order, filter not pushed down, or LIMIT not leveraged | Inspect access paths, composite indexes, and top-N |
| Sort spills while input rows are wide | Projection fetches too many columns or large payloads | Narrow projection, defer payload fetch, check lookup cost |
| Hash aggregate spills with huge group count | High grouping cardinality | Filter data before GROUP BY, pre-aggregate by partition, or redesign report |
| Spills spike sharply as concurrency increases | Total memory pressure or memory grant contention | Inspect concurrent queries, grant waits, and memory budget settings |
| High temp I/O without a single standout query in plans | Many medium/small queries or background workloads | Aggregate by digest, session, and time window |

Do not treat a single metric like `temp_bytes` or `Sort_merge_passes` as sufficient proof to raise memory limits. Identify the query, operator, row counts, and cost on the real workload.

## 9. Reducing Data Volume to Sort or Group

Before increasing memory, reduce the volume of data fed into the operator.

### Filter Early with Selective Predicates

Place filter predicates where the DBMS can discard rows early. For instance, if you only need orders for one customer within a date range, filter on `customer_id` and `created_at` before sorting instead of sorting all orders.

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = ?
  AND created_at >= ?
ORDER BY created_at DESC
LIMIT 50;
```

A composite index `(customer_id, created_at DESC)` can support both filtering and ordering. Effectiveness depends on data distribution, sort direction, range predicates, and DBMS behavior.

### Narrow Projections

```sql
-- Avoid carrying large payloads through the sort step when unnecessary
SELECT order_id, created_at, payload
FROM events
WHERE event_type = 'payment'
ORDER BY created_at DESC
LIMIT 100;

-- Fetch only columns needed for the listing
SELECT order_id, created_at
FROM events
WHERE event_type = 'payment'
ORDER BY created_at DESC
LIMIT 100;
```

If payloads are needed afterward, they can be fetched for just the 100 selected keys. This two-step approach only pays off when it substantially shrinks wide data through the sort and extra lookup cost is low; measure rather than assume.

### Use Indexes That Supply Order

An index can eliminate a sort when its key order aligns with ORDER BY—including column order, ASC/DESC direction, NULL ordering, and collation. For queries filtering by equality on one column and sorting by another, a composite index is typically worth considering.

Do not create an index solely to eliminate a trivial sort. Indexes add write overhead, storage footprint, and maintenance cost; if the query runs rarely or the small sort fits easily in RAM, the benefit may not justify the cost.

### Leverage LIMIT and Top-N

LIMIT can allow the DBMS to select a top-N sort or stop early when an index supplies order. If a query uses a very large OFFSET, the engine still has to skip many rows. Keyset pagination based on the sort key can reduce work when compatible with pagination semantics.

### Reduce Data Before GROUP BY

When business rules allow, filter by time range, tenant, or status before grouping. You can pre-aggregate data daily/monthly or per partition and then combine results, provided aggregation accuracy and late-arriving data are handled properly.

## 10. Scoping Memory Adjustments Properly

Only after understanding root causes and shrinking intermediate data should you consider tuning sort/hash memory. Remember that an operator's memory limit is not the same as a server-wide memory cap.

### PostgreSQL: work_mem

`work_mem` sets the base memory amount for internal operations such as sorts and hashes before falling back to temporary files. It applies per operation, not as a single budget for the entire query or server. A query with multiple operators and parallel workers can allocate multiples of this budget.

In supported PostgreSQL versions, `hash_mem_multiplier` scales the memory budget for hash operations relative to `work_mem`. Check the configured value and behavior of your running version.

You can test raising `work_mem` locally inside a transaction to measure a specific query:

```sql
BEGIN;
SET LOCAL work_mem = '128MB';

EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, created_at
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC;

COMMIT;
```

`128MB` is purely illustrative, not a universal recommendation. `SET LOCAL` applies only within the current transaction. Avoid raising global `work_mem` arbitrarily, as concurrent sorts/hashes multiply total RAM usage.

### SQL Server: Memory Grants

SQL Server estimates memory needs for operators like Sort and Hash, then requests a memory grant. Inspect:

- Requested memory: amount the query asks for.
- Granted memory: amount actually allocated.
- Used/max used memory: amount actually consumed.
- Grant wait: time spent waiting for memory allocation.
- Spill warning: indication that an operator had to use tempdb.

If the grant is too small, sorts/hashes spill. If the grant is too large, fewer concurrent queries can receive grants and memory grant waits emerge. Inspect statistics, cardinality, actual plans, Query Store, and memory grant feedback features (if supported by your version) before altering server configuration.

### MySQL: Sort Buffer and Temporary Tables

`sort_buffer_size` controls the per-connection/per-operation sort buffer in MySQL. Setting it too high globally can consume large amounts of RAM under high session concurrency.

`tmp_table_size` and related internal temporary table limits affect whether temporary tables remain in memory; exact parameter names, engines, and combined limits vary across versions. In MySQL 8.0, the TempTable engine and `temptable_max_ram` are key factors to inspect.

Distinguish between memory used for filesort and limits on internal temporary tables. Changing a single parameter does not necessarily resolve every type of spill. Measure status counters and memory under concurrent load before and after.

## 11. Temp Storage and I/O Management

When spills are unavoidable, temporary storage must have sufficient capacity and throughput. Monitor:

- Read/write throughput and latency on volumes hosting temp files or tempdb.
- Peak temporary space usage, growth rate, and disk-full risk.
- Number of concurrent queries generating temporary data.
- Queue depth, IOPS, and device latency.
- Retries, temp-file write errors, and impact on business workloads.

Separating temp storage onto dedicated devices can reduce contention with data files or transaction logs in some architectures, though it does not eliminate the inherent cost of spilling. Design must consider IOPS limits, durability, scalability, and how the DBMS utilizes multiple files or tablespaces.

Never delete temporary files actively held by the DBMS or manually move temp directories while the service is running. Relocating tempdb, tablespaces, or temp directories must follow the product's operational procedures.

## 12. Reading Signals Beyond the Execution Plan

Spills often correlate with additional signals:

- p95/p99 latency spikes as large queries or concurrency increase.
- Temp reads/writes rising alongside query latency.
- High I/O on the temp volume even while primary data I/O remains steady.
- Memory grant waits or tempdb contention appearing in SQL Server.
- Rising `temp_files`/`temp_bytes` or `temp_blks_written` in PostgreSQL.
- Rising `Sort_merge_passes` or `Created_tmp_disk_tables` in MySQL.
- CPU spikes from multiple sort/merge passes or hash partitioning.

Correlate these signals within the same time window. For example, rising temp bytes with unchanged p95 latency might simply reflect a background report designed to use external sort; conversely, a small amount of temp I/O on a high-latency device can severely degrade query response times.

## 13. Workflow for Investigating a Spilling Query

1. **Select the query fingerprint.** Identify the spilling query, call count, total duration, and user impact.
2. **Capture the actual execution plan.** Identify which Sort/Hash operator spills, actual rows, batch counts, temp size, and plan position.
3. **Compare estimated vs. actual rows.** Inspect statistics, histograms, skew, column correlation, and parameter types.
4. **Measure intermediate data size.** Check row counts, row width, selected columns, and grouping cardinality.
5. **Check access paths.** Determine whether an index can supply order or filter earlier.
6. **Evaluate concurrency.** Record concurrently executing queries, memory grants, waits, and temp storage pressure.
7. **Test a small change.** Narrow projections, add early filters, adjust indexes, or raise memory locally in a test environment.
8. **Re-run a comparable workload.** Keep data, parameters, cache, duration, and concurrency aligned.
9. **Compare holistically.** Measure p50/p95/p99, throughput, CPU, logical/physical reads, temp I/O, RAM, and impact on other queries.
10. **Monitor post-deployment.** Watch spills, temp storage, memory pressure, and plan regressions across load windows.

## 14. Practical Example: Customer Revenue Report

Suppose a report calculates total revenue per customer for all paid orders:

```sql
SELECT
    customer_id,
    SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
ORDER BY revenue DESC;
```

The query may need to read many orders, group by `customer_id`, and then sort the groups by `revenue`. Even with an index on `(status, customer_id)`, the output order by `SUM(revenue)` is not pre-stored in the index because `revenue` is an aggregated value.

To investigate:

1. Check whether the plan uses HashAggregate or Sort + GroupAggregate, and which sort node spills.
2. Check the count of paid orders and distinct customers; if nearly every customer has orders, the group count can be huge.
3. Check intermediate row width; the query only needs `customer_id` and `total_amount`, so avoid carrying extra payload columns.
4. Check statistics on `status` and the distribution of orders per customer.
5. If the report runs frequently, consider summary tables or materialized views updated under appropriate consistency rules.
6. If only the top 100 customers are needed, adding `LIMIT 100` can reduce final sort work; aggregation still processes the input data unless pre-aggregated data or another access strategy exists.

This example demonstrates that adding indexes cannot eliminate every sort. When ordering depends on aggregated results, you may need to shrink the input, use pre-aggregated data, or redesign how the report is served.

## 15. Common Mistakes

- **Raising global memory as soon as a spill is seen.** Total RAM consumption multiplies across operators and concurrent queries, risking severe memory pressure.
- **Treating every temporary file as a bug.** External sort or materialization can be valid execution strategies; measure actual impact.
- **Confusing `Using filesort` with disk spill in MySQL.** Filesort merely indicates a sorting step; check additional counters and metrics.
- **Looking only at total temp bytes.** Cumulative counters do not identify a specific query; take deltas over time and correlate by fingerprint.
- **Ignoring cardinality estimates.** Increasing memory can mask stale statistics while leaving plans inefficient.
- **Allowing `SELECT *` to carry large payloads through sorts.** Wide intermediate rows inflate memory and temporary I/O.
- **Creating an index just to avoid a small sort.** Write and maintenance overhead may outweigh the benefit.
- **Tuning a single query while ignoring concurrency.** Settings that look fine in isolation can exhaust RAM under concurrent sessions.
- **Measuring only elapsed time.** Inspect temp I/O, CPU, memory grants, logical reads, and side effects on other workloads.
- **Skipping correctness checks after rewrites.** Changing filters, pagination, or aggregation can alter semantics even if execution is faster.

## 16. Checklist for Handling Sort Spills

- [ ] Query fingerprint and spilling operator identified.
- [ ] Actual rows, estimated rows, and intermediate data sizes collected.
- [ ] Row width and column projections inspected.
- [ ] Checked whether sort can be avoided via index order.
- [ ] Considered top-N, LIMIT, or keyset pagination where applicable.
- [ ] Statistics, skew, and grouping cardinality checked.
- [ ] Distinguished among sort spill, hash spill, and internal temporary tables.
- [ ] Temp reads/writes and temporary storage device performance monitored.
- [ ] Memory grant/`work_mem`/sort buffer evaluated alongside concurrency.
- [ ] Changes tested under reproducible conditions.
- [ ] Before/after p95/p99, throughput, CPU, RAM, I/O, and error rates measured.
- [ ] Confirmed other queries did not regress due to memory allocation changes.

## Conclusion

Sort memory and hash workspaces enable databases to process ORDER BY, GROUP BY, DISTINCT, and JOIN operations. When intermediate data exceeds memory budgets, the DBMS may spill to temporary files or tempdb, adding I/O and latency. Identify the exact operator using execution plans and statistics, and examine cardinality, row width, access paths, and concurrency. Prioritize reducing the rows and bytes processed and leveraging index order where appropriate before tuning memory within controlled bounds. Validate improvements on representative workloads across latency, throughput, RAM, temp I/O, and impact on neighboring queries.
