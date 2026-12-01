# Memory Overflow, Large Temp Areas, and Storage Exhaustion

An analytical query may need to sort millions of rows, build a hash table for a `JOIN` or `GROUP BY`, materialize intermediate result sets, and write temporary data during execution. If in-memory work space is insufficient, the database can push part of that intermediate data to temporary storage. This mechanism is commonly called **spill to disk**. Spilling lets the query finish, yet can raise I/O, latency, and required storage capacity.

When multiple queries spill simultaneously, temporary space can expand rapidly and hit limits. If a filesystem, volume, or quota runs out of space, queries can fail, transactions can abort, background tasks can fail, or the entire database service can be impacted. Sometimes the root cause starts with one query suffering a bad cardinality estimate; other times, each query is reasonable individually while excessive concurrency pushes aggregate memory and temp demand past system capacity.

This lesson belongs to the **Troubleshooting** chapter of the **DATABASE_PERFORMANCE** module. The module teaches database performance tuning grounded in workload measurement, execution plans, statistics, and data access mechanics—covering index design, SQL improvements, transaction contention, I/O and memory bottlenecks, and post-change verification. Investigating memory overflow and storage exhaustion therefore requires combining execution plans, query statistics, memory usage, temp I/O, concurrency, and actual remaining capacity.

## 1. Distinguish Four Related Phenomena

Incidents are often lumped together as "out of memory" or "out of disk," but should be separated:

| Phenomenon | What happens | Common symptoms |
| --- | --- | --- |
| Memory pressure | The database or OS lacks free memory for the workload | Memory grant waits, shrinking cache, paging, OOM, or degraded performance |
| Operator spill | Sort, hash join, hash aggregate, or another operator cannot fit all intermediate data in its memory grant/work area | Spill warnings, pass counts, rising temp bytes/reads/writes |
| Temp-space pressure | Queries, temporary tables, version stores, or background tasks consume temp space faster than it is freed | Rising temp usage, falling free temp, allocation waits, or out-of-space errors |
| Storage capacity exhaustion | A filesystem, volume, quota, or service tier has no allocatable space left | Free disk near 0, file growth failures, database unable to write files |

An operator spill can occur while plenty of disk space remains. Conversely, a filesystem can fill up from logs, backups, or data files without any query spilling. Temp-space pressure can also hit one dedicated tablespace or volume while other volumes remain empty.

Diagnosis must answer three questions:

1. Which component is consuming memory or storage?
2. Did demand rise because of a single query, concurrency, or data growth?
3. Does the limit lie in memory, database temp space, volume, filesystem, or service quota?

## 2. Why Do Databases Need Work Areas and Temp Space?

Databases use memory for data page caches, metadata, sessions, execution contexts, and operator work areas. Several operations must hold intermediate sets:

- Sorts for `ORDER BY`, `DISTINCT`, or merge operations.
- Hash joins building a hash table from one input side.
- Hash aggregates grouping keys and computing aggregations.
- Window functions requiring sorting or partitioning.
- Materialization, spools, or temporary results for reusing intermediate rows.
- Temporary tables created by applications or stored procedures.

If an intermediate set exceeds allocated memory, the engine can partition or chunk it, write portions to temporary storage, and read them back to continue. For hash joins, execution may switch from in-memory to Grace/hash partitioning or multi-pass. For sorts, data splits into sorted runs that are later merged.

~~~text
Query
   |
   v
Sort / Hash / Aggregate
   |
   +---- Data fits memory grant -----> Process in RAM
   |
   +---- Data exceeds work memory ---> Write partitions/runs to TEMP
                                          |
                                          v
                                      Read back and merge
                                          |
                                          v
                                      Query result
~~~

Spilling is not always a logic bug. A massive query may legitimately need temp space even when well designed. Performance trouble arises when spills are excessive, frequent, concurrent, or compete with I/O from other workloads.

## 3. Memory Grants and Work Areas

Many database engines estimate memory needed for a query or operator from its execution plan, cardinality, row width, group counts, and configuration. Allocated workspace may be called a memory grant, work area, or an equivalent term.

### 3.1. Memory Estimates Depend on Data

A hash aggregate needs memory roughly proportional to distinct group count and per-group state size. A sort must hold rows and sort keys. A hash join needs hash structures, keys, payloads, and overhead.

A simple conceptual estimate:

\[
M_{\text{needed}} \approx N \times (S_{\text{row}} + S_{\text{overhead}})
\]

Where:

- `N` is the number of rows held in the work area.
- `S_row` is the data size needed per row.
- `S_overhead` is overhead for sort/hash structures, pointers, buckets, and metadata.

This is only a conceptual model. Engines may use alternative algorithms, compression, staged allocation, or partitioned processing.

### 3.2. Misestimated Cardinality

When the optimizer underpredicts row count, it may grant less memory than actually required. For instance, stale statistics predict 1,000 rows for a filter that actually returns 2 million. The sort or hash operator spills.

Overestimation also hurts: the optimizer requests an oversized memory grant, forcing other queries to wait even though the running query leaves most of its grant unused.

Compare estimated rows against actual rows at each operator—especially at the inputs of sorts, hash joins, and aggregates.

### 3.3. Concurrency Multiplies Aggregate Demand

A query may fit comfortably in memory when run alone. When 30 copies run concurrently, total memory grants or work areas can exceed the budget.

\[
M_{\text{total}} \approx \sum_{i=1}^{C} M_i + M_{\text{shared}} + M_{\text{engine}}
\]

Here `C` is the count of concurrent queries, `M_i` is the work area of query `i`, and the remaining terms cover shared memory and engine overhead. This is a rough sizing model; actual allocation mechanics vary by product.

Never treat a parameter like `work_mem` or per-query memory grant as a server-wide total cap. One query can contain multiple memory-consuming operators, multiple parallel workers, and many concurrent sessions.

## 4. Identify Spills in Execution Plans

Check sort, hash, aggregate, window, and materialize operators to see whether they use temporary storage. Warning names vary by DBMS:

- Sort spill or external sort.
- Hash warning, hash bailout, or multi-pass partitioning.
- Spill level, spill count, or spilled bytes.
- Temp read/write, workfile, or worktable activity.
- One-pass or multi-pass work area.

Read actual execution plans rather than estimated plans whenever the environment permits. Actual plans expose real cardinality, operator loop counts, and rows flowing through each step.

### 4.1. Questions to Answer

1. Which operator is spilling?
2. Is spilling confined to one query or happening across many?
3. How many bytes or pages are written to and read from temp?
4. How many actual rows did the operator receive vs. what the optimizer estimated?
5. Is data skew overloading a single worker or partition?
6. At what concurrency level do spills appear?
7. Did query duration grow mainly in CPU, memory grant waits, or temp I/O?

### 4.2. Do Not Conclude from One Metric Alone

Rising temp bytes can come from temporary tables, sort/hash spills, version stores, index builds, or maintenance jobs. Low free memory can also reflect normal OS/DB cache utilization. Correlate metrics with queries, sessions, operators, and incident timestamps.

## 5. Separate Query Work Memory from Database Cache

The buffer cache keeps accessed data pages in RAM to avoid physical I/O. Query work areas hold intermediate execution state while operators run. Their roles differ:

- Enlarging the buffer cache cuts disk reads when the working set is reused.
- Enlarging work areas cuts sort/hash spills.
- Growing one memory pool shrinks the budget remaining for the other when total RAM is fixed.

If a query spills due to a tiny memory grant, expanding the buffer cache will not stop the spill. Conversely, if a query reads millions of pages due to a missing index, enlarging work areas will not eliminate logical reads.

Identify the exact pool, workspace, or allocator used by the operator before tuning memory settings.

## 6. Which Activities Grow Temp Space?

Temp-space consumption comes from multiple sources:

| Source | Examples | Signals to check |
| --- | --- | --- |
| Sort/hash spills | `ORDER BY`, hash joins, `GROUP BY` | Spill warnings, workfiles, temp reads/writes |
| Temporary tables | Application or stored-procedure temp tables | Temp table counts, session allocations |
| Materialization | CTEs/materialized intermediates or spools | Plan operators, temp allocations |
| Version store | Row versions for snapshots, online operations, or similar features | Version store usage, long transactions |
| Index build/rebuild | Sorting keys to build indexes | Temp usage spikes during maintenance |
| Backup/restore/staging | Intermediate files or staging areas | Job-aligned I/O and capacity |
| Replication/maintenance | Internal engine tasks | Jobs, sessions, and service metrics |

Never blame every temp spike on one slow query. Inspect allocation sources and lifetimes for each category of temporary data.

## 7. Signs a Filesystem or Volume Is Running Out of Space

Common signs:

- Free space drops continuously while workloads run.
- Temp files or transaction logs grow rapidly.
- Auto-growth fails or repeatedly expands files.
- The database throws errors on file writes, file expansion, or quota limits.
- Backups, index builds, sorts, or batch jobs fail.
- Latency rises as storage nears full, hits throughput caps, or expands files.
- One volume fills completely while other volumes remain mostly free.

Filesystem free space does not always equal space usable by the database. User/project quotas, max file size limits, service-tier limits, isolated storage pools, or cloud provider policies may apply.

### 7.1. OS-Layer Checks

On Linux, common diagnostic commands include:

~~~bash
df -h
df -i
lsblk
du -xhd1 /path/to/database-or-temp
iostat -xz 1
vmstat 1
free -h
~~~

Meaning:

- `df -h`: used and available filesystem capacity.
- `df -i`: remaining inodes; a filesystem cannot create new files even with free bytes if inodes are exhausted.
- `lsblk`: block devices and mount points.
- `du`: directory space usage; choose the right path and verify permissions.
- `iostat`: device utilization, queue depth, and latency.
- `vmstat`/`free`: memory, swap, and system activity.

These commands are Linux examples. On Windows or managed services, use OS tooling and platform-provided metrics. Never manually delete database, temp, or log files to free space.

### 7.2. Identify the Right Volumes

Map out where each file category lives:

- Data files.
- Transaction logs / WAL / redo.
- Temp files or temp tablespaces.
- Backups and archive logs.
- Staging/export files.
- System files and application logs.

If data, logs, and temp share one volume, a surge in logging or backups can starve temp of space. If volumes are separated, inspect each volume individually plus aggregate instance/cloud-service caps.

## 8. Time-Ordered Investigation Workflow

When a memory/temp/disk alert fires, preserve timestamps and follow this order:

1. **Define scope:** which database, instance, node, filesystem, volume, or service tier is affected?
2. **Capture symptoms:** exact errors, start time, failing queries/jobs, latency, and load level.
3. **Snapshot current metrics:** free memory, memory grants/work areas, temp usage, disk free, IOPS, throughput, latency, and queues.
4. **Locate top consumers:** identify sessions, SQL IDs, query hashes, or jobs holding large allocations.
5. **Read execution plans:** inspect sort/hash spills, estimated/actual rows, join fanout, and temp operators.
6. **Check concurrency:** concurrent queries, pending memory grants, active transactions, and pool usage.
7. **Check background tasks:** backups, index builds, ETL, vacuum, replication, or batch jobs.
8. **Check physical capacity:** file growth, filesystems, inodes, quotas, and service limits.
9. **Pinpoint root cause:** query plan, statistics, data skew, concurrency, configuration, or capacity.
10. **Apply controlled fixes:** adjust queries, indexes, memory, concurrency, or storage backed by evidence.
11. **Re-measure:** confirm spills, temp peaks, disk free, latency, and business outputs.

If capacity is nearly exhausted and service outage is imminent, prioritize protecting write availability and recovery per operational runbooks. Expanding a volume or raising quotas can provide emergency relief, yet you must still find what drove the growth.

## 9. PostgreSQL: Temp Files, `work_mem`, and Temporary Tablespaces

PostgreSQL writes temporary files when sorts, hashes, or certain operators cannot hold all intermediate data in memory. Useful metrics and parameters:

- `pg_stat_database.temp_files` and `temp_bytes`: temp file counts and total temp bytes per database.
- `pg_stat_statements.temp_blks_read` and `temp_blks_written`: per-statement temp blocks if supported by extension/version.
- `log_temp_files`: logs temporary files exceeding a configured threshold.
- `work_mem`: base memory cap per operation such as sort or hash.
- `hash_mem_multiplier`: multiplier applied to hash operations on supported versions.
- `temp_file_limit`: per-process temporary file size cap per PostgreSQL rules.
- `temp_tablespaces`: locations for temporary files.

### 9.1. Inspect Per-Database Temp Statistics

~~~sql
SELECT
    datname,
    temp_files,
    temp_bytes,
    stats_reset
FROM pg_stat_database
ORDER BY temp_bytes DESC;
~~~

These are cumulative counters since the last stats reset. Capture two samples over time to compute deltas instead of comparing raw totals across databases with different reset timestamps.

### 9.2. Find Statements Generating Temp I/O

When `pg_stat_statements` is installed and enabled, inspect statements with heavy temp blocks:

~~~sql
SELECT
    queryid,
    calls,
    rows,
    temp_blks_read,
    temp_blks_written,
    total_exec_time,
    query
FROM pg_stat_statements
ORDER BY temp_blks_written DESC
LIMIT 20;
~~~

Column names and access permissions depend on PostgreSQL version, extension version, and configuration. Query text may be normalized or truncated. Pair `queryid` with log timestamps to correlate.

### 9.3. Tune `work_mem` Safely

`work_mem` is not a server-wide memory cap. One query can run multiple sort/hash nodes; parallel queries spawn multiple workers; many sessions run concurrently. Raising `work_mem` aggressively at the global level risks memory pressure or OOM kills.

Prioritize:

- Shrinking rows entering sorts/hashes via proper filters and joins.
- Updating statistics so the optimizer estimates accurately.
- Checking whether indexes can satisfy `ORDER BY` or filter predicates.
- Testing `work_mem` adjustments at session or transaction scope after modeling concurrency.
- Monitoring temp bytes and memory under representative load.

`SET LOCAL` inside a transaction limits the setting to a controlled task, though you must ensure connection pooling never leaks session-level settings into subsequent requests.

## 10. SQL Server: Memory Grants, Spills, and `tempdb`

SQL Server allocates memory grants for operators such as sorts and hashes. When grants fall short, operators spill to `tempdb`. `tempdb` also serves temporary tables, table variables, the version store, and internal objects.

Signals to monitor:

- `Memory Grants Pending` and `Memory Grants Outstanding`.
- Sort/hash spill warnings in actual execution plans.
- Spill level, spilled data size, or per-query `tempdb` usage where exposed by version.
- `RESOURCE_SEMAPHORE`-related waits.
- `tempdb` data/log file usage and growth rate.
- Version store usage when workloads use row versioning.

### 10.1. Inspect Page Allocation in `tempdb`

~~~sql
USE tempdb;

SELECT
    total_page_count,
    unallocated_extent_page_count,
    version_store_reserved_page_count,
    user_object_reserved_page_count,
    internal_object_reserved_page_count
FROM sys.dm_db_file_space_usage;
~~~

Columns report page counts. Multiply by SQL Server's page size to convert to bytes. This view provides a file-level summary; correlate with sessions/tasks and the version store to trace what is driving growth.

### 10.2. Find Sessions Using Heavy `tempdb` Space

~~~sql
SELECT
    session_id,
    user_objects_alloc_page_count,
    user_objects_dealloc_page_count,
    internal_objects_alloc_page_count,
    internal_objects_dealloc_page_count
FROM sys.dm_db_session_space_usage
ORDER BY
    (user_objects_alloc_page_count - user_objects_dealloc_page_count
     + internal_objects_alloc_page_count - internal_objects_dealloc_page_count) DESC;
~~~

Counters track cumulative pages allocated/deallocated over a session's lifetime. For active tasks, also query `sys.dm_db_task_space_usage` and join with session requests, SQL text, and plan handles. DMV permissions depend on SQL Server version and server privileges.

### 10.3. Cut Spills and Protect `tempdb`

- Compare estimated rows against actual rows.
- Check statistics, parameter sensitivity, and plan regressions.
- Trim rows before sorts/hashes using earlier filters and tighter projections.
- Check whether indexes can support ordering or join keys.
- Check whether memory grants are starved or inflated.
- Cap concurrency of heavy reports or batch jobs.
- Inspect `tempdb` data files, growth settings, volume capacity, and latency.
- Investigate the version store when snapshot transactions stay open long.

Never raise memory grants or add RAM based on a single isolated query without assessing impact on concurrent requests.

## 11. MySQL InnoDB: Internal Temporary Tables and Temp Space

MySQL can create internal temporary tables for certain `GROUP BY`, `DISTINCT`, `UNION`, derived table, or intermediate operations. Depending on version and configuration, internal temp tables reside in memory or spill to on-disk storage.

Useful signals:

- `Created_tmp_tables` and `Created_tmp_disk_tables`.
- Performance Schema instrumentation for temporary tables or file I/O when enabled.
- Temporary file sizes and the InnoDB temporary tablespace.
- `tmp_table_size`, `max_heap_table_size`, and TempTable parameters depending on version.
- Disk free space, I/O latency, and file growth rate.

### 11.1. Inspect Temporary Table Counters

~~~sql
SHOW GLOBAL STATUS
WHERE Variable_name IN (
    'Created_tmp_tables',
    'Created_tmp_disk_tables'
);
~~~

These are cumulative counters. Compute deltas over a time window and divide by query or transaction counts to evaluate trends. Not every on-disk temporary table indicates an error; certain queries legitimately require intermediate disk storage.

### 11.2. Adjust Memory Limits Carefully

Different MySQL versions implement internal temporary tables differently. Parameters such as `tmp_table_size`, `max_heap_table_size`, `temptable_max_ram`, and `temptable_max_mmap` do not share identical scopes and are not interchangeable. Consult documentation for your exact version before changing them.

Raising per-table memory caps while many queries run concurrently can push total memory past safe limits. Account for concurrent temp table counts, data sizes, and instance-wide RAM usage.

### 11.3. Optimize Queries

- Trim columns and rows before `GROUP BY` or `DISTINCT`.
- Check for indexes supporting filter predicates and access order.
- Avoid unnecessary massive derived results.
- Measure sort, join, and aggregation costs on realistic data.
- Inspect plans using `EXPLAIN` and version-appropriate analysis tools.

## 12. Oracle: PGA Work Areas and `TEMP` Tablespaces

Oracle uses the PGA for work areas of sorts, hash joins, bitmap operations, and other operators. When work areas are insufficient, operations run one-pass or multi-pass using the `TEMP` tablespace.

Key concepts:

- PGA: private memory per server process/session, holding work areas and other structures.
- SGA: shared instance memory.
- Automatic workarea sizing: manages work areas based on settings and load.
- `TEMP` tablespace: stores temporary segments when operations exceed PGA or applications create temp segments.

### 12.1. Inspect Active Work Areas

~~~sql
SELECT
    sid,
    sql_id,
    operation_type,
    actual_mem_used,
    max_mem_used,
    number_passes,
    tempseg_size
FROM v$sql_workarea_active
ORDER BY tempseg_size DESC NULLS LAST;
~~~

Views and columns depend on Oracle version and privileges. `number_passes` greater than 0 indicates extra passes beyond memory; `tempseg_size` identifies operations actively using `TEMP`.

### 12.2. Inspect Sessions Consuming `TEMP`

~~~sql
SELECT
    username,
    session_addr,
    session_num,
    sql_id,
    tablespace,
    segtype,
    blocks
FROM v$tempseg_usage
ORDER BY blocks DESC;
~~~

Join with `V$SESSION` on session address to enrich with serial number, machine, program, and status. Note that this view reflects only current allocations; finished queries release segments and disappear from the view.

### 12.3. Tune PGA and `TEMP`

- Check PGA target/limit, workarea policy, and actual consumption.
- Identify queries running one-pass or multi-pass due to tight work areas.
- Compare cardinality estimates against actual rows.
- Trim intermediate data and inspect execution plans.
- Cap concurrency of heavy reports.
- Verify `TEMP` tablespace capacity, autoextend behavior, and file limits.

Never increase `PGA_AGGREGATE_TARGET` or PGA limits based on a single session. Budget RAM across the whole instance and co-located processes.

## 13. Find Queries Driving Memory Overflow or Temp Growth

Queries worth investigating typically show one or more traits:

- Sorts or hashes processing far more rows than expected.
- Estimated rows diverging sharply from actual rows.
- Joins causing high fanout from non-unique keys or missing join predicates.
- `GROUP BY` over huge numbers of distinct groups.
- `DISTINCT` discarding very few duplicates relative to input size.
- `SELECT` fetching wide columns or unnecessary LOBs.
- Queries running parallel with many workers.
- Multiple sessions running the same heavy query at peak hours.

### 13.1. Check Cardinality and Statistics

Stale statistics or missing histograms mislead the optimizer on data distributions. On skewed columns, a dominant value can return orders of magnitude more rows than a typical value.

Check:

- Last statistics update time.
- Estimated rows and distinct value counts.
- Histograms or distribution stats where supported.
- Parameter-sensitive plans.
- Correlations across multiple filter columns.
- Rapid data growth since the last stats collection.

After refreshing statistics, compare actual plans and runtimes across multiple parameter values. Never assume fresh statistics always yield a better plan if histograms or sampling remain unrepresentative.

### 13.2. Check Join Fanout

If one left-hand row matches many right-hand rows, intermediate row counts explode. For example, a join missing a tenant or timestamp predicate can multiply rows unexpectedly.

Count rows before and after each join, verifying keys and expected cardinality. For one-to-many relationships, check whether the query truly needs all child rows or only `EXISTS`, pre-aggregation, or a single representative row.

### 13.3. Check Projections and Row Width

`SELECT *` or fetching unused columns inflates data read, transferred, sorted, or hashed. When rows carry large JSON, text, XML, or LOB payloads, overhead becomes severe.

Select only needed columns, and avoid carrying large payloads through sorts/hashes when you can process keys/metadata first and fetch payloads afterward.

## 14. Cut Spills Through SQL and Plan Improvements

Prioritize shrinking intermediate data before adding memory.

### 14.1. Filter Early

Push selective filters earlier into the query or sub-branches to shrink inputs to joins, sorts, and aggregates. Optimizers often push predicates automatically; inspect the plan rather than assuming SQL clause position dictates execution order.

### 14.2. Project Only Needed Columns

~~~sql
-- Avoid passing unnecessary columns through operators
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE created_at >= DATE '2026-01-01'
GROUP BY customer_id;
~~~

If the query only needs `customer_id` and `amount`, do not pull descriptions, JSON blobs, or wide payloads.

### 14.3. Pre-Aggregate Before Joining When Semantically Valid

If a detail table holds huge row counts while the query only needs sums per `order_id`, aggregate first and join afterward. Verify the transformation preserves exact semantics—especially with `NULL`s, `DISTINCT`, and filter conditions.

### 14.4. Use Targeted Indexes

Indexes can reduce rows examined, satisfy filters and `ORDER BY`, or speed key joins. Still, indexes are no automatic cure:

- Wide indexes increase write cost and storage.
- Misaligned indexes fail to avoid sorts.
- Queries returning most of a table may still prefer scans.
- Adding an index can shift optimizer plan choices; always check the actual plan.

### 14.5. Batch or Keyset-Paginate

A huge query can be split into smaller batches over a stable key to cap working-set size per step. Keyset pagination avoids deep `OFFSET` costs and shrinks intermediate workspace compared to re-scanning from the start.

Note that batching may read different snapshots across batches. If point-in-time report consistency is required, use snapshots, watermarks, or suitable data patterns.

### 14.6. Handle Heavy Groups and Skew

One key with massive row counts can bottleneck a single worker or hash partition. For associative aggregations, use partial aggregation or salting followed by a final merge. For `DISTINCT`, medians, or percentiles, use semantically valid state-merging algorithms—never blindly sum intermediate numbers.

## 15. Tune Memory and Concurrency Safely

After shrinking intermediate data and verifying estimates, memory tuning may still be warranted. Apply narrow-scope changes and measure impact.

### Principles

- Identify whether the memory belongs to an operator, session, process, or instance.
- Account for concurrent operations and parallel workers.
- Preserve headroom for the OS, buffer cache, connections/sessions, and background tasks.
- Test changes at session, workload class, or query scope where supported.
- Monitor grant waits, spilled bytes, peak memory, and OOM errors.
- Revert to defaults if gains do not justify added risk.

### Cap Concurrency

If one report requires a large work area, running 20 simultaneously can exhaust RAM and `TEMP`. Options include:

- Capping maximum concurrent heavy reports.
- Routing reports through a bounded queue.
- Scheduling heavy batches in off-peak windows.
- Isolating analytical workloads from OLTP where architecture supports it.
- Enforcing resource groups or workload management policies.

Limiting concurrency may lengthen queue wait before a job starts, yet protects critical transaction latency and prevents temp exhaustion.

## 16. Budget Temporary Storage Capacity

Size `TEMP` capacity for peak concurrent usage—not average usage.

A capacity planning model:

\[
T_{\text{required}} \geq
\sum_{i=1}^{C} T_i + T_{\text{background}} + T_{\text{reserve}}
\]

Where:

- `T_i` is peak temp usage per concurrent workload.
- `C` is the maximum number of concurrent workloads.
- `T_background` covers the version store, index builds, maintenance, and background tasks.
- `T_reserve` provides buffer for spikes and data growth.

For example, if 4 reporting queries can run concurrently, each peaking at 12 GB temp, background tasks need 10 GB, and you add a 30% safety buffer over base demand:

\[
T_{\text{base}} = 4 \times 12 + 10 = 58\text{ GB}
\]

\[
T_{\text{required}} \approx 58 \times 1.3 = 75.4\text{ GB}
\]

This is a capacity planning example, not a universal recommendation. Base calculations on measured peaks, file growth increments, quotas, log space, and service limits.

### Capacity Is Not I/O Bandwidth

A volume with plenty of free gigabytes can still saturate IOPS, throughput, or latency when multiple queries spill. Conversely, a blazingly fast volume that is too small will still fill up.

Track separately:

- Free bytes and utilization percentage.
- Net growth rate per minute/hour.
- Read/write IOPS and throughput.
- Latency and queue depth.
- File auto-growth events.
- Quotas and volume/service-tier caps.

## 17. Expand Capacity and Respond When Nearly Full

When temp or a filesystem nears exhaustion, options depend on root cause and platform capabilities:

- Expand the volume or quota when demand is legitimate and predictable.
- Resize or add temp files following engine guidelines.
- Move temp to a dedicated volume if architecture allows and aggregate instance limits permit.
- Pause or throttle non-essential jobs per operational procedures.
- Reclaim expired temporary allocations using native database mechanisms.
- Resolve long-running transactions or sessions pinning version/temp space once verified safe.

Never delete active temp files used by the database, never delete transaction logs to free disk space, and never delete data files manually. Such actions can corrupt the database or render the instance unrecoverable.

### Estimate Time to Exhaustion

If current free space is `F` and net growth rate is `G` bytes/second, estimated time until full is:

\[
T_{\text{remaining}} \approx \frac{F}{G}
\]

For example, 90 GB free growing at a net 1.5 GB/minute:

\[
T_{\text{remaining}} \approx 60\text{ minutes}
\]

This calculation holds only when growth is relatively steady. Temp usage often climbs and drops as queries finish; inspect time-series and peak patterns rather than extrapolating from a single short sample.

## 18. Verify After Adjustments

Measure every change under the same workload or a representative profile. Record baseline and post-change metrics:

| Metric | What to confirm |
| --- | --- |
| Actual vs. estimated rows | Did cardinality estimates get closer? |
| Spill count/bytes | Did operator spills drop? |
| Memory grant/work area | Are grants sufficient without excessive waste? |
| Temp peak | Did peak temp usage drop with healthy headroom left? |
| Disk free/growth | Is free space stable and predictable? |
| Temp IOPS/latency | Is storage no longer a bottleneck? |
| Query p50/p95/p99 | Is the query faster under representative load? |
| Concurrency | Does performance hold with multiple queries running together? |
| CPU/cache/I/O | Did the bottleneck shift to another resource? |
| Correctness | Are SQL results and business data still accurate? |

Run both isolated queries and mixed workloads. A change that speeds up one query by inflating its memory peak may cut overall concurrency and destabilize the system.

### Test Edge Cases

- Larger-than-expected data volumes.
- Both common and rare filter parameters.
- Multiple concurrent reports.
- Batches or index builds running alongside OLTP.
- Long transactions growing the version store.
- Temp volume approaching alert thresholds.
- Sudden traffic spikes followed by drops.

Confirm alerts fire well before temp or filesystems run dry. Verify throttling or auto-expansion procedures work as intended.

## 19. Investigation Example: `GROUP BY` Report Rapidly Filling Temp

A revenue aggregation report runs on a large `orders` table. Alone, the query finishes while writing heavy temp data. When six copies run concurrently, temp space fills fast and some queries fail.

~~~sql
SELECT
    customer_id,
    region_id,
    SUM(amount) AS revenue
FROM orders
WHERE order_date >= DATE '2026-01-01'
GROUP BY customer_id, region_id
ORDER BY revenue DESC;
~~~

Investigation workflow:

1. Record free temp space, growth rate, temp I/O, and failure onset time.
2. Identify all six sessions running the SQL and each session's elapsed duration.
3. Read actual plans to inspect rows entering the aggregate, actual group counts, and the post-aggregate sort.
4. Compare estimated vs. actual rows; check statistics and customer/region distribution.
5. Check spilled bytes per query and per-session temp peaks.
6. Check whether `SELECT` needs the entire range or can prune by date partitions.
7. Test shrinking input rows, evaluating indexes, and partial aggregation if valid.
8. Cap concurrent heavy reports to protect OLTP traffic.
9. Recompute temp capacity from max allowed concurrent reports and measured peaks.
10. Re-run the mixed workload and verify temp peak, p95, throughput, and revenue output accuracy.

If after optimization each report still peaks at 8 GB of `TEMP` and up to six reports may run concurrently, capacity planning must budget for that aggregate peak plus headroom. Never simply add disk space while ignoring concurrency controls.

## 20. Common Mistakes

### Raising Memory Immediately Upon Seeing a Spill

Spills can stem from bad estimates, join fanout, wide rows, or concurrency. Adding memory without fixing root causes can trigger OOMs or slash concurrency.

### Raising `work_mem` or Memory Grants Globally

A single operation can spawn multiple work areas and parallel workers. Calculate total demand at target concurrency before raising global settings.

### Treating Every Temp Allocation as Abnormal

Temporary tables, version stores, index builds, and large sorts legitimately use `TEMP`. Identify the source and lifetime before intervening.

### Watching Only Free Disk Space

A volume can still have plenty of free gigabytes while IOPS, throughput, or latency are saturated. Monitor both capacity and I/O.

### Testing Only Isolated Queries

Outages often appear only when multiple queries or batches overlap. Always test concurrency and mixed workloads.

### Deleting Files to Free Space

Manually removing active database files, temp files, or logs can corrupt data. Use engine administration mechanisms and operational runbooks.

### Ignoring the Version Store and Long Transactions

Old snapshots or long-running transactions retain old row versions and swell temp/version storage even with minimal query spills. Check transaction age and versioning mechanics.

### Expanding Storage Without Checking Growth Rate

Adding capacity only buys time before filling up again if workloads allocate temp faster than it frees. Forecast growth rates and configure early alerts.

## 21. Standard Remediation Workflow

1. Classify the incident: memory pressure, operator spill, temp-space pressure, or storage exhaustion.
2. Identify impacted databases, nodes, volumes, filesystems, and service tiers.
3. Capture errors, timestamps, queries/sessions/jobs, and baseline metrics before changing anything.
4. Locate the largest consumers of temp or memory.
5. Read actual execution plans, estimated/actual rows, spills, and join fanout.
6. Check statistics, data skew, row width, indexes, and filters.
7. Measure concurrency, pending memory grants, transaction age, and background tasks.
8. Check free capacity, inodes, quotas, file growth, IOPS, throughput, and latency.
9. Shrink intermediate data via SQL/plan fixes or valid batching.
10. Tune memory and concurrency within the system-wide budget.
11. Expand temp/storage when demand is valid and sized for peak plus headroom.
12. Verify with single-query and mixed-workload tests, plus correctness checks.
13. Configure alerts on trends, growth rates, and estimated time to exhaustion.

## 22. Key Takeaways

- Memory pressure, operator spills, temp-space pressure, and storage exhaustion are four distinct phenomena.
- Sorts, hash joins, aggregates, and window operations spill when work memory is insufficient.
- Bad cardinality estimates, wide rows, join fanout, and data skew commonly inflate memory/temp demand.
- A query that runs fine alone can still trigger an outage when many copies run concurrently.
- PostgreSQL `work_mem`, SQL Server memory grants/`tempdb`, MySQL internal temp tables, and Oracle PGA/`TEMP` each follow engine-specific rules; verify against your exact version's documentation.
- Temp usage also arises from temporary tables, version stores, index builds, and background tasks.
- Always check actual execution plans and link spills/temp allocations to queries, sessions, and timestamps.
- Shrink intermediate data and fix estimates before raising memory limits.
- Size temp capacity from peak concurrent usage, background tasks, and safety headroom.
- Free disk space does not reflect IOPS, throughput, or latency; track both capacity and I/O.
- Never manually delete database files, active temp files, or transaction logs.
- Re-measure on representative workloads, realistic concurrency, and correctness checks after every adjustment.

Memory overflow and temp growth stem from how queries process data, how the engine allocates work areas, and how much concurrency runs simultaneously. Separating spills from physical disk exhaustion, pinpointing consuming operators and sessions, and correlating execution plans, statistics, temp I/O, and storage growth rates lets operations choose the right fix. Query optimization, concurrency control, memory allocation, and storage sizing work together to preserve stable performance without sacrificing data correctness.
