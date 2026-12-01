# High I/O: Distinguishing Data Scans, Random Access, and Background Writes

In the **Troubleshooting** chapter of the **DATABASE_PERFORMANCE** module, high I/O is a signal to trace the data path—not a conclusion that disks are failing or need immediate hardware upgrades. A database can read many pages due to table scans, execute massive numbers of random index lookups, write logs on commit, flush dirty pages during checkpoints, create temporary files when sorts/hashes spill, or run background tasks such as vacuum, purge, backups, and index maintenance. These activities generate distinct I/O patterns and demand different fixes.

To identify the cause, combine execution plans, logical/physical reads, file statistics, and database wait events with OS/storage IOPS, throughput, request size, queue depth, and latency. A query may read many pages yet serve most of them from the buffer pool; a device with high throughput may be serving a sequential backup; a workload with high IOPS but low MB/s may be issuing many small random lookups. Always measure within the same time window and on the exact target volume before concluding.

## 1. How Does High I/O Manifest?

High I/O can show up in several forms:

- Read throughput spikes when queries scan tables/indexes or backups read data files.
- Read IOPS spikes while throughput stays modest when queries fetch small, scattered pages.
- Write throughput spikes during checkpoints, bulk loads, index rebuilds, or batch DML writing many pages.
- Log flush latency rises when committing transactions must wait for WAL/redo/transaction logs to persist durably.
- I/O queue depth and p95/p99 latency climb even when throughput stays flat, indicating requests are queuing at a storage layer.
- Temp I/O grows when sorts, hash joins, aggregates, or other queries lack memory and spill to disk.
- Periodic I/O spikes occur when backups, autovacuum, purge, checkpoints, or maintenance jobs run.

Not all high I/O is an incident. A full scan can be optimal for a query needing most of a table; backups must read data; checkpoints must flush dirty pages for recovery. The problem to solve is unnecessary I/O, I/O exceeding sustainable capacity, or background I/O causing foreground workloads to miss SLOs.

### 1.1. Distinguish Key Metrics

| Metric | Meaning | Question it helps answer |
|---|---|---|
| IOPS | Completed read/write requests per second | How many operations is the device handling? |
| Throughput | Data read/written per second, typically MB/s | How large is the total data transfer rate? |
| I/O latency | Time to complete one request | How long does a single read/write wait? |
| Queue depth | Requests currently waiting or in flight | How many I/Os are contending for the resource? |
| Request size | Average request size or size distribution | How much data does each operation transfer? |
| Logical reads | Pages read by the database from buffer/cache | How many logical pages did the query access? |
| Physical reads | Pages fetched from storage beneath the DB buffer | How many cache misses triggered lower-layer I/O? |
| Log flush | Log writes to confirm commits or support recovery | How long do commits wait on the log path? |

IOPS and throughput relate approximately via request size:

\[
Throughput \approx IOPS \times AverageRequestSize
\]

For example, 10,000 IOPS with an 8 KiB average request equals roughly 78 MiB/s. The same 10,000 IOPS at 64 KiB requests equals roughly 625 MiB/s. Thus, high IOPS does not automatically imply high throughput; read both alongside request size and latency.

### 1.2. Read Over Time Intervals

Most database and OS statistics are cumulative counters since startup or reset. Raw totals do not show current rates. Capture two samples separated by a known interval and compute the delta:

\[
Rate = \frac{Counter_{t2} - Counter_{t1}}{t2 - t1}
\]

For example, page reads increasing by 120,000 over 60 seconds equals 2,000 pages/second in that window. Record sample timestamps, uptime, resets, and units. Never compare raw cumulative counters directly across servers with different uptimes.

## 2. Three I/O Patterns to Separate

### 2.1. Sequential Data Scans

Sequential scanning/reading accesses a large region of data, usually in contiguous or nearby page/block order. Examples:

- Table scans when predicates are not selective enough or the table is small.
- Index range scans reading many consecutive leaf pages.
- Summary reports scanning most of a partition.
- Backups, exports, or consistency checks reading data files.
- Maintenance tasks traversing whole tables or indexes.

Common signs:

- Relatively high read throughput.
- Larger average request sizes due to read-ahead or request coalescing.
- High page read counts scaling with table size or query range.
- Elevated CPU from filtering, joining, aggregating, or decompressing data.
- Sustained I/O throughout the scan duration.

Not every scan is strictly sequential at the device layer. Heap/table fragmentation, partitions, parallel workers, filesystems, caches, and the storage stack can split or interleave requests. Seeing a sequential scan in a plan does not guarantee every physical I/O is sequential; cross-check the plan with device metrics.

### 2.2. Random Access

Random access reads many scattered pages. Examples:

- Point lookups via a B-tree index followed by heap/table row fetches.
- Nested-loop joins issuing repeated lookups for each outer row.
- Queries fetching many non-contiguous keys.
- Index lookups across a working set larger than the buffer pool.
- Multi-tenant workloads or scattered key access.

Common signs:

- High IOPS while MB/s throughput remains moderate or low.
- Typically small request sizes, depending on page size and storage stack.
- Cache misses drive physical reads; the same query runs fast on a warm cache and slow on a cold cache.
- Per-request latency and queuing noticeably impact p95/p99.
- Many tiny lookups accumulate huge total page reads.

SSDs eliminate mechanical seek latency compared to HDDs, yet random I/O still consumes IOPS, queues, CPU, and controller capacity. If a query reads millions of random pages, upgrading to SSDs alone may not suffice; reduce lookups or change the access path.

### 2.3. Background and Batch Writes

Background writes are write operations not necessarily emitted directly by a single foreground request's DML. Examples:

- Checkpoints flushing dirty data pages.
- Vacuum/purge reclaiming or recycling old row versions.
- Background writers flushing pages from the buffer pool.
- Index rebuilds/reorganizations and statistics maintenance.
- Backup snapshot metadata, archive logs, or log shipping.
- Bulk loads, ETL, retention deletes, and batch updates.
- Temp files written by sort/hash spills.

Common signs:

- Periodic or steady rises in write IOPS/throughput.
- Rising log generation, WAL/redo, or transaction log volume.
- Checkpoints, vacuum, purge, backups, or maintenance jobs coinciding with I/O spikes.
- Rising data write latency, log flush latency, or replication lag.
- Foreground workloads slowing down without adding logical reads.

Background writes may be essential work. Identify which process generates the writes, whether it can be throttled or rescheduled, and whether it is saturating the log or data volume.

## 3. Separate Large Scans from Random Lookups via Execution Plans

Execution plans show which access path the database intends to take—or actually took. Use actual execution plans when the environment permits, since estimated plans reflect only optimizer predictions.

### 3.1. Scan Indicators

Common operators:

- `Seq Scan` in PostgreSQL.
- `Table Scan` or `Clustered Index Scan` in SQL Server.
- `TABLE ACCESS FULL` in Oracle.
- Table scan in MySQL `EXPLAIN`.

Scans are not automatically bad. If a query needs 60–90% of rows, sequential reads can be cheaper than millions of index lookups. Inspect:

- Actual rows/pages read.
- Rows returned after filtering.
- Ratio of rows returned to rows scanned.
- Whether predicates can be pushed down to storage or the access path.
- Whether partition pruning or a suitable index applies.
- Whether the query reads unnecessary columns.
- Whether the scan causes cache churn or starves other workloads.

If a scan reads 10 million rows to return 100, check predicates, statistics, data types, functions on columns, and indexes. If a report legitimately needs 8 million of 10 million rows, a scan may be the right choice.

### 3.2. Random Lookup Indicators

Common operators:

- `Index Seek`/`Key Lookup` in SQL Server.
- `Index Scan`/`Index Only Scan`/`Bitmap Heap Scan` in PostgreSQL.
- `INDEX RANGE SCAN` paired with `TABLE ACCESS BY INDEX ROWID` in Oracle.
- `ref`, `eq_ref`, `range`, or index lookups in MySQL.

Pay attention to node execution count (*loops*), rows per loop, and total buffers/pages read. An `Index Seek` that looks cheap once becomes very costly when invoked 500,000 times inside a nested loop.

For example, fetching 5,000 orders and looking up the customer for each:

```sql
SELECT o.id, c.name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.created_at >= :from_time;
```

If the plan picks a nested loop and looks up `customers` for each order, it can generate thousands of page accesses. That works well when order count is small and the customer index/table is warm in cache; if actual rows far exceed estimates, a hash join or another access path may perform much better.

### 3.3. Read Loop Counts and Actual Rows

In a plan, do not look only at node type. Check:

- Estimated rows vs. actual rows.
- Loops or executions per node.
- Per-node buffers/page reads if reported by the engine.
- Rows removed by filters.
- Heap/table fetches after index access.
- Sort/hash spills and temp reads/writes.

A node reading 20 pages once is trivial. A node reading 20 pages across 100,000 loops performs 2 million page accesses. Always multiply work by loop count.

## 4. Separate Logical Reads from Physical Reads

Databases manage data through buffer pools or page caches. A logical read is a page access through the engine's cache layer; a physical read is a fetch from storage beneath the database buffer. Exact names and counters vary by engine.

### 4.1. High Logical Reads, Low Physical Reads

This indicates the query touches many pages, but most are served from memory. The query can still be slow due to CPU, latches, memory bandwidth, or sheer operation count, yet storage is unlikely to be the direct bottleneck.

Investigation steps:

- Check if the plan scans too many pages.
- Inspect logical reads per call and total call count.
- Review filters, joins, cardinality estimates, and indexes.
- Measure CPU time, latch/waits, and memory bandwidth.

### 4.2. Rising Physical Reads

Rising physical reads signal cache misses triggering reads from lower layers. Determine whether those pages belong to data files, indexes, temp files, or other files; which volume actually receives the requests; and whether OS/controller caches absorb part of them.

Investigation steps:

- Compare buffer cache hit ratio and physical reads by query/workload.
- Compare working set size against available RAM.
- Check whether multiple scans or random lookups run concurrently.
- Cross-reference OS IOPS, throughput, latency, and queue depth.
- Check for concurrent backups, maintenance, or query spills.

### 4.3. Warm Caches Can Hide Bottlenecks

Repeating the same test query warms caches. Physical reads plunge and latency looks far rosier than in production when the real working set is huge or caches face contention. Benchmarks must state cache state, warm-up, and data size clearly. Do not flush production caches to run a cold-cache test; use a test environment or datasets larger than memory.

## 5. Inspect I/O Patterns at the OS Layer

### 5.1. Linux: `iostat`

A standard command from `sysstat`:

```bash
iostat -xz 1
```

Key columns typically include:

- `r/s`, `w/s`: read/write requests per second.
- `rkB/s`, `wkB/s`: read/write throughput.
- `r_await`, `w_await`: average wait time for read/write requests.
- `rareq-sz`, `wareq-sz`: average read/write request size.
- `aqu-sz`: average queue size as defined by `sysstat`.
- `%util`: percentage of time the device was considered busy during the interval.

Suggested interpretation:

| Observed pattern | Initial hypothesis | What to verify |
|---|---|---|
| High `rkB/s`, moderate `r/s`, large requests | Scan or read-ahead | Execution plans, backup/scan jobs, files being read |
| High `r/s`, low/moderate `rkB/s`, small requests | Random lookups or many small page reads | Loops, index lookups, cache misses, working set |
| High `wkB/s` and rising `w/s` | Checkpoints, batch DML, rebuilds, or bulk loads | WAL/redo, dirty pages, maintenance jobs |
| Rising `w_await`, flat throughput | Write queue or backend saturation | Log/data volumes, fsync, queues, and storage limits |
| Rising queue depth with `r_await`/`w_await` | Requests queuing for storage | Right device? Shared backend? Burst limits? |

On NVMe and multi-queue devices, `%util` near 100% does not by itself prove saturation. Read it together with latency, throughput, queue depth, IOPS, and device/backend limits.

### 5.2. Identify Processes Generating I/O

Process-level inspection tools include:

```bash
pidstat -d 1
```

or:

```bash
sudo iotop -oPa
```

These help spot processes with heavy reads/writes during the sample window. However, databases use multiple worker processes, asynchronous I/O, or kernel threads; process accounting does not always map 1:1 to a query. Correlate timestamps, PIDs, database sessions, and scheduled jobs where possible.

### 5.3. Identify Real Volumes and Underlying Devices

Before concluding which volume is saturated, trace the storage mapping:

```bash
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
```

A mount point may sit atop LVM, RAID, device-mapper, SAN, or cloud block volumes. Multiple logical volumes can share a single physical device or storage pool. Measuring only one partition without checking parent/backend devices can misjudge contention.

### 5.4. Windows

On Windows, Performance Monitor tracks:

- `Disk Reads/sec`, `Disk Writes/sec`.
- `Disk Read Bytes/sec`, `Disk Write Bytes/sec`.
- `Avg. Disk sec/Read`, `Avg. Disk sec/Write`.
- `Avg. Disk Queue Length` and `Current Disk Queue Length`.
- Process I/O bytes and I/O operations if available.

Measure on the exact volume/device instance and align timestamps with database metrics. On virtualized volumes or cloud disks, guest counters do not always reveal backend throttling.

## 6. Analyze I/O by Workload Type

### 6.1. Large Full Scans or Range Scans

Symptoms:

- Scan nodes in the execution plan.
- Logical/physical reads scale with table or partition pages.
- Read throughput and request size increase.
- Query duration grows when scans compete for storage or cache.

Checks:

1. Does the query truly need most of the data?
2. Is a selective predicate blocked from using an index by casts, functions, or mismatched types?
3. Do statistics reflect the current data distribution?
4. Is partition pruning or a suitable index available?
5. Is the query reading extra columns or materializing huge intermediates?
6. Can summaries, materialized views, or columnstores serve analytical workloads?

If a scan is justified, optimize parallelism, read-ahead, partitioning, and scheduling to protect other workloads. Do not add indexes solely to eliminate every table scan; indexes carry storage and write penalties.

### 6.2. Heavy Random Lookups

Symptoms:

- High IOPS, small request sizes, and rising cache misses.
- Nested loops or index lookups with high loop counts in the plan.
- Heavy key lookups, heap fetches, or rowid lookups.
- High query latency despite modest total MB read.

Checks:

1. How many times does the lookup node execute?
2. Can you use a set-based join instead of row-by-row lookups?
3. Does the index cover the returned columns?
4. Can outer-side rows be filtered down before joining?
5. Are statistics misestimating cardinality?
6. Does the working set exceed the buffer pool or suffer cache churn?

For example, instead of issuing a detail query per order in an application loop, evaluate a key-list query or proper join. Note that giant `IN` lists also hit parameter limits and can yield poor plans; batch with measured sizes.

### 6.3. Background Writes from Checkpoints

Checkpoints flush dirty pages to data files. When dirty page volume is large or checkpoints occur aggressively, write I/O climbs and can contend with foreground queries.

Checks:

- Checkpoint timestamps aligned with write throughput and latency.
- WAL/redo/log generation rate.
- Dirty page counts, checkpoint duration, and write queue depth.
- Whether data files share backend storage with logs, temp, or backups.
- Whether checkpoints are forced too frequently by configuration or log pressure.

Do not disable checkpoints to reduce I/O. Balance checkpoint pacing, recovery time objectives, log generation, and storage capacity per engine guidelines.

### 6.4. Background Writes from Vacuum, Purge, or Version Cleanup

MVCC engines reclaim old row versions once no transaction needs them. Cleanup reads and writes pages, generating background I/O. If cleanup falls behind DML, table bloat or undo history accumulates and makes subsequent workloads spend even more I/O.

Inspect long-running transactions, `idle in transaction` sessions, dead tuples/history list length/version stores, DML rates, and cleanup workers. Do not disable vacuum/purge for short-term I/O relief; resolve why cleanup is slow or blocked.

### 6.5. Background Writes from Index Maintenance and Bulk Loads

Index rebuilds read source data, sort keys, write new index pages, and can generate heavy logs. Bulk loads write large numbers of data/index pages. Both raise write throughput and temp I/O while running.

Inspect job history, targeted tables/indexes, parallelism, temp usage, log generation, and locks. Rebuild only when proven by fragmentation, page density, or access-path performance issues—not on blind fixed schedules across all indexes.

### 6.6. Temp I/O from Sort/Hash Spills

When memory grants or work areas fall short, sorts and hashes spill to temporary storage. Signs include rising temp reads/writes, spill warnings in execution plans, large sort/hash operators, and rising latency.

Inspect estimated vs. actual rows, memory grants, cardinality, sort orders, join strategies, and columns carried in intermediate results. More memory can help, but if bad joins or late filters inflate intermediate sets, fix the plan/SQL first.

## 7. Database-Layer Measurement: PostgreSQL

PostgreSQL exposes statistics by database, table, query, and I/O depending on version.

### 7.1. Query Statistics

When `pg_stat_statements` is installed and enabled, find block-heavy queries:

```sql
SELECT queryid,
       calls,
       total_exec_time,
       mean_exec_time,
       shared_blks_hit,
       shared_blks_read,
       shared_blks_dirtied,
       shared_blks_written,
       temp_blks_read,
       temp_blks_written,
       rows,
       query
FROM pg_stat_statements
ORDER BY shared_blks_read DESC
LIMIT 20;
```

`shared_blks_read` counts blocks pulled into shared buffers from lower layers per PostgreSQL's accounting; it does not necessarily equal direct physical NAND reads because the OS or storage cache may serve them. `shared_blks_hit` tracks blocks already found in shared buffers. `temp_blks_*` highlights queries using temporary blocks. These are cumulative counters; compare deltas between two snapshots to get rates in your window.

### 7.2. Actual Plans and Buffers

In a safe environment, run:

```sql
EXPLAIN (ANALYZE, BUFFERS, WAL, SETTINGS)
SELECT ...;
```

`ANALYZE` executes the SQL statement. Do not run it casually on DML or massive queries in production; `EXPLAIN ANALYZE` on write statements actually modifies data. `BUFFERS` reports shared/local/temp block hits/reads/dirtied/written; `WAL` reports WAL stats for supported operations. Check actual rows, loops, and buffers per node.

### 7.3. I/O Statistics by Operation Type

On PostgreSQL 16+, `pg_stat_io` breaks down I/O by backend type, object, and context:

```sql
SELECT backend_type,
       object,
       context,
       reads,
       read_time,
       writes,
       write_time,
       writebacks,
       writeback_time,
       extends,
       fsyncs,
       fsync_time
FROM pg_stat_io
ORDER BY backend_type, object, context;
```

Timing columns are populated only when appropriate I/O timing tracking is enabled; specific columns and semantics vary across versions. `pg_stat_io` is not a complete physical byte counter and does not replace OS metrics. Take deltas and correlate with `iostat`.

### 7.4. Observe Vacuum and Checkpoints

Check table activity:

```sql
SELECT relname,
       n_live_tup,
       n_dead_tup,
       last_autovacuum,
       autovacuum_count,
       last_autoanalyze,
       autoanalyze_count
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 20;
```

Checkpoints and WAL appear in version-appropriate views such as `pg_stat_bgwriter` or `pg_stat_checkpointer` on newer releases. View and column names have evolved across PostgreSQL versions; verify your exact version's catalog schema before building fixed dashboards.

## 8. Database-Layer Measurement: MySQL/InnoDB

### 8.1. Performance Schema by Table

When Performance Schema is enabled, inspect per-table I/O waits:

```sql
SELECT OBJECT_SCHEMA,
       OBJECT_NAME,
       COUNT_READ,
       SUM_TIMER_READ,
       COUNT_WRITE,
       SUM_TIMER_WRITE,
       COUNT_FETCH,
       COUNT_INSERT,
       COUNT_UPDATE,
       COUNT_DELETE
FROM performance_schema.table_io_waits_summary_by_table
WHERE OBJECT_SCHEMA IS NOT NULL
ORDER BY SUM_TIMER_READ + SUM_TIMER_WRITE DESC
LIMIT 20;
```

Performance Schema timers in summary tables are typically recorded in picoseconds; check version documentation for unit conversion and counter semantics. These track instrumented wait statistics at the database layer, not physical device request counts.

### 8.2. File I/O

Inspect file-level I/O stats:

```sql
SELECT FILE_NAME,
       EVENT_NAME,
       COUNT_READ,
       SUM_NUMBER_OF_BYTES_READ,
       SUM_TIMER_READ,
       COUNT_WRITE,
       SUM_NUMBER_OF_BYTES_WRITE,
       SUM_TIMER_WRITE
FROM performance_schema.file_summary_by_instance
ORDER BY SUM_TIMER_READ + SUM_TIMER_WRITE DESC
LIMIT 20;
```

This view highlights files with high read/write wait times. Group files into data, redo, undo, temp, and logs to see which subsystem drives I/O. Take deltas since counters are cumulative.

### 8.3. InnoDB Status and Buffer Pool

`SHOW ENGINE INNODB STATUS` exposes I/O threads, pending reads/writes, buffer pool activity, checkpoints, logs, and transactions:

```sql
SHOW ENGINE INNODB STATUS\G
```

Read alongside global status variables such as buffer pool read requests/reads, data reads/writes, log waits, and checkpoint age depending on version. High logical reads do not mean the disk saw the same request count; compare buffer pool hits against OS metrics.

### 8.4. Execution Plans

Use `EXPLAIN ANALYZE` on supported versions to gather actual execution details; remember it executes the statement. Inspect access types, estimated/actual rows, loops, filesorts, temporary tables, and join order. A nested loop with high loop counts can drive massive random lookups even when each lookup uses an index.

## 9. Database-Layer Measurement: SQL Server

### 9.1. Query Statistics and Plans

Query Store or DMVs help rank queries by logical/physical reads and duration. Example using `sys.dm_exec_query_stats`:

```sql
SELECT TOP (20)
       qs.execution_count,
       qs.total_logical_reads,
       qs.total_physical_reads,
       qs.total_logical_writes,
       qs.total_worker_time,
       qs.total_elapsed_time,
       st.text
FROM sys.dm_exec_query_stats AS qs
CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) AS st
ORDER BY qs.total_physical_reads DESC;
```

DMVs hold counters for plans currently in cache and reset on eviction or instance restart. Compute deltas and account for high execution counts; total physical reads alone do not reveal per-call latency.

### 9.2. File I/O Latency

```sql
SELECT DB_NAME(vfs.database_id) AS database_name,
       mf.type_desc,
       mf.physical_name,
       vfs.num_of_reads,
       vfs.num_of_writes,
       vfs.io_stall_read_ms,
       vfs.io_stall_write_ms,
       vfs.num_of_bytes_read,
       vfs.num_of_bytes_written
FROM sys.dm_io_virtual_file_stats(NULL, NULL) AS vfs
JOIN sys.master_files AS mf
  ON mf.database_id = vfs.database_id
 AND mf.file_id = vfs.file_id
ORDER BY vfs.io_stall_read_ms + vfs.io_stall_write_ms DESC;
```

Approximate average read latency as `io_stall_read_ms / NULLIF(num_of_reads, 0)` (and similarly for writes), or compute deltas between two snapshots. These are per-file aggregates, not per-request p95/p99 latencies.

### 9.3. Wait Statistics

Waits such as `PAGEIOLATCH_*` point toward page I/O waits; `WRITELOG` points toward log flush waits; `IO_COMPLETION` and related waits tie to I/O operations. Inspect deltas, wait types, queries, and associated files. Never conclude from wait names alone: startup-cumulative waits can reflect past workloads or background tasks.

### 9.4. Actual Execution Plans

Inspect actual rows, logical reads, physical reads, key lookups, scans, spill warnings, memory grants, and operator execution counts. A plan with an `Index Seek` can still be expensive if a key lookup runs repeatedly; a `Clustered Index Scan` can be sensible when most rows are needed.

## 10. Database-Layer Measurement: Oracle

### 10.1. SQL by Buffer Gets and Disk Reads

Where permitted to query dynamic performance views, inspect resource-heavy SQL:

```sql
SELECT sql_id,
       executions,
       buffer_gets,
       disk_reads,
       direct_reads,
       direct_writes,
       elapsed_time,
       cpu_time,
       sql_text
FROM v$sql
ORDER BY disk_reads DESC
FETCH FIRST 20 ROWS ONLY;
```

`BUFFER_GETS` reflects logical buffer accesses; `DISK_READS` and direct I/O counters follow view/version semantics. Counters accumulate per cursor and may age out of the shared pool. Also check executions, rows processed, and average timings.

### 10.2. File I/O

Inspect file stats:

```sql
SELECT file_no,
       filetype_name,
       small_read_megabytes,
       large_read_megabytes,
       small_write_megabytes,
       large_write_megabytes,
       small_read_reqs,
       large_read_reqs,
       small_write_reqs,
       large_write_reqs
FROM v$iostat_file;
```

`V$IOSTAT_FILE` breaks down small/large I/O by file type on supported releases. Combine with `V$FILESTAT`, `V$SYSTEM_EVENT`, `V$IOSTAT_FUNCTION`, or AWR/ASH metrics if licensed. Check exact views and columns for your release/edition.

### 10.3. Wait Events

Waits like `db file sequential read` typically relate to single-block reads (common in index lookups); `db file scattered read` relates to multi-block reads (such as full scans); `direct path read/write` relates to direct I/O, scans, or temporary operations; `log file sync` relates to commits awaiting log flush. These are clues about operation types, not standalone root causes.

Analyze events over time by `SQL_ID`, file, and module/action. Use AWR/ASH only within your permissions and licensing; never assume every Oracle environment permits Diagnostics/Tuning Pack features.

## 11. Identify Background Writes by Origin

When write I/O climbs, distinguish user transaction writes from background processes.

### 11.1. Transaction Log / WAL / Redo

Logs typically show sequential write patterns and commit-latency sensitivity on flushes. Signs:

- Rising commit latency.
- Rising log flush waits or `fsync` times.
- Rising WAL/redo/log bytes per second.
- Growing archive/replication queues if downstream lags.

If the log volume is the bottleneck, read queries may stay fast while write transactions slow down. Check dedicated log devices, group commit, transaction sizes, and log generation rates.

### 11.2. Checkpoints and Background Writers

Checkpoints and background writers flush dirty pages to data files. Signs:

- Periodic surges in data write throughput.
- Rising dirty pages or checkpoint writes.
- Foreground reads/writes slowing down as write queues grow.
- Log/checkpoint metrics shifting simultaneously.

Check checkpoint frequency, pacing, dirty buffers, writeback behavior, and storage headroom. Never disable checkpoints or durability to cut I/O.

### 11.3. Vacuum, Purge, and Version Cleanup

Cleanup reads and writes pages to reclaim obsolete versions. Signs:

- PostgreSQL autovacuum or manual vacuum running on large tables.
- InnoDB purge backlog or growing history list length.
- SQL Server version store cleanup and rising tempdb I/O.
- Oracle undo generation and retention pressure rising.

Correlate with long transactions, `idle in transaction` sessions, DML rates, and dead tuples/undo/version counts. Cleanup raises I/O in the short run while curbing bloat and read cost over the long run.

### 11.4. Backups, Index Rebuilds, and Bulk Loads

Backups generate heavy read throughput; index rebuilds combine reads, sorts/temp I/O, and writes; bulk loads drive heavy write/log/index maintenance. Inspect job schedules, processes, target files, and phase progress. Throttle rates, lower parallelism, split batches, or offload to replicas/isolated volumes when topology truly isolates resources.

## 12. Analyze Temp I/O and Spills

Temp I/O is often mistaken for source-table I/O. Sort/hash spills can write vast intermediate data to temp volumes even when the query returns only a few rows.

### 12.1. Signs

- Temp file reads/writes spike while a query runs.
- Execution plans report sort/hash spills or warnings.
- Memory grants/`work_mem` fall short of actual cardinality.
- Estimated rows sit far below actual rows.
- Query p95/p99 degrades under high concurrency as concurrent operations compete for memory.

### 12.2. Remediation Steps

1. Inspect the actual plan and identify the spilling operator.
2. Compare estimated vs. actual rows; update statistics if stale.
3. Trim rows and columns before sorting/hashing via earlier filters and narrower projections.
4. Review join order, duplicate rows, and cardinality.
5. Tune memory grants/`work_mem` with concurrency in mind—never raise indefinitely.
6. Measure temp I/O and neighboring workloads after changing settings.

One query might want lots of memory, yet 100 concurrent executions can exceed RAM. Size memory for real concurrency rather than a single isolated plan.

## 13. Build a Symptom-to-Root-Cause Diagnostic Workflow

### 13.1. Step 1: Establish Timing and Scope

Record slow endpoints/queries, start time, duration, databases, hosts, volumes, and active workloads. Compare against a same-hour or same-workload baseline. Check for deployments, batch jobs, backups, maintenance, failovers, or storage changes.

### 13.2. Step 2: Separate Read vs. Write

Read IOPS, write IOPS, read/write throughput, latency, and queue depth per volume. Separate data, log, temp, and backup paths if isolated. If volumes share a backend, identify co-located workloads sharing that pool.

### 13.3. Step 3: Pinpoint I/O-Generating Queries

Pull top SQL by physical reads, logical reads, read/write bytes, temp blocks, elapsed time, and calls. Group by fingerprint and link with application traces. A query with high logical reads and low physical reads behaves very differently from one driving heavy physical reads.

### 13.4. Step 4: Inspect Actual Execution Plans

Check scans, lookups, loops, actual vs. estimated rows, buffers, temp spills, and index usage. Determine whether the query reads many pages because it genuinely needs the data or because the access path is poor.

### 13.5. Step 5: Correlate Background Tasks

Inspect backups, checkpoints, vacuum/purge, index maintenance, statistics jobs, batch loads, archiving, and retention. Align job timestamps with read/write I/O and foreground latency.

### 13.6. Step 6: Confirm the Bottleneck Layer

Reconcile database metrics with OS/device/backend metrics. If the DB shows high physical reads while the device looks idle, OS or storage caches may be serving requests—or the bottleneck lies elsewhere. If the device is busy while tracked queries show few physical reads, another workload or background process is using the volume.

### 13.7. Step 7: Test One Controlled Change

Pick an intervention backed by evidence: query/index tuning, trimming scans, eliminating repeated lookups, batch tuning, throttling maintenance, enlarging caches, or scaling storage. Change only one variable group per test so results can be attributed cleanly.

### 13.8. Step 8: Verify After Adjustment

Compare over the same workload and duration:

- Query counts, logical/physical reads, and rows.
- IOPS, throughput, request size, queue depth, and p95/p99 latency.
- CPU, memory, temp spills, log flushes, and lock waits.
- Application throughput, p95/p99, and error rate.
- Impact on backups, replication, and maintenance windows.

A faster query that sharply increases write amplification or pushes replica lag past thresholds may not be a net win.

## 14. Example 1: High Read IOPS from Nested-Loop Lookups

An endpoint fetches 20,000 transactions joined with account details. OS metrics show high read IOPS, moderate throughput, and small request sizes. Query stats show one fingerprint driving most physical reads.

Actual plan findings:

- Transaction scan returns 20,000 rows.
- Nested loop invokes an index lookup on `accounts` 20,000 times.
- Each lookup potentially reads an index page plus a heap/table page.
- Outer node estimated rows sit many times below actual rows.

Investigation steps:

1. Check statistics on both transactions and accounts tables.
2. Verify join keys have matching indexes and compatible data types.
3. Determine whether the query needs all account columns or only a few.
4. Test a hash join or set-based join when outer row counts are high.
5. Evaluate a covering index if avoiding heap lookups delivers clear gains at an acceptable write cost.
6. Compare physical reads, logical reads, CPU, and p95/p99 before and after.

Never assume nested loops are always bad. When outer rows are few and inner index lookups are selective, a nested loop can be the best plan.

## 15. Example 2: High Read Throughput from a Full-Scanning Report

A 9:00 AM report drives sustained high read throughput on the data volume. OLTP API p99 degrades even though CPU is not saturated. The query plan shows a table scan on a huge history table; the report filters by date range, yet the table lacks time partitioning and predicates do not use indexes effectively.

Investigation steps:

1. Confirm what percentage of rows the report needs and whether columns/rows can be trimmed.
2. Check predicates for implicit casts or functions blocking index usage.
3. Evaluate date-based indexing and partition pruning for common queries.
4. If the report runs repeatedly, consider summary tables, materialized views, or an analytical replica.
5. Schedule outside peak hours or cap parallelism/throughput if needed.
6. Measure OLTP p99, report duration, I/O queue depth, and cache hit ratio post-change.

If the report genuinely needs nearly the entire table, a sequential scan may remain optimal. The goal shifts to workload isolation and throttling rather than forcing an index.

## 16. Example 3: Periodic Write I/O Spikes from Checkpoints

An order-writing system maintains normal commit latency most of the time, punctuated by spikes every few minutes. During those windows, the data volume sees high write throughput and read queries also slow down. Logs show checkpoints starting after dirty page counts built up.

Investigation steps:

1. Correlate checkpoint timestamps, dirty pages, WAL/redo generation, and write queues.
2. Verify whether data and logs share a single storage pool.
3. Check if batch updates or bulk loads create write bursts right before checkpoints.
4. Evaluate checkpoint pacing, log volume, and sustained storage write capacity.
5. Tune batching, job schedules, or checkpoint parameters per engine documentation.
6. Compare commit p95/p99, checkpoint duration, data write latency, and recovery implications.

Never disable checkpoints or flushing to eliminate spikes. Checkpoints are vital for crash recovery; aim for smoother write pacing and sufficient storage headroom.

## 17. Common Pitfalls

- **Seeing a busy disk and blaming one query:** backups, checkpoints, or unrelated processes may share the volume.
- **Watching only MB/s:** misses IOPS, small request sizes, and random-access latency.
- **Watching only IOPS:** misses request size and whether throughput limits are hit.
- **Equating logical reads with physical I/O:** logical reads can be served entirely from the buffer pool.
- **Assuming table scans are always bad:** scans can win when most of a table is needed.
- **Assuming index seeks are always cheap:** loops executed hundreds of thousands of times generate heavy random I/O.
- **Reading only estimated plans:** estimates can miss actual rows and loops by orders of magnitude.
- **Skipping counter deltas:** cumulative counters hide current-window rates.
- **Ignoring temp I/O:** sort/hash spills can drive heavy I/O even when base-table reads stay modest.
- **Disabling vacuum/purge/checkpoints:** cuts immediate I/O at the price of maintenance debt or impaired recovery.
- **Rebuilding every index on a schedule:** creates extra reads, writes, and logs without proven benefit.
- **Provisioning higher IOPS before checking access paths:** pays higher storage bills to serve avoidable work.
- **Measuring the wrong volume:** multiple logical volumes may share one physical device or cloud backend.
- **Measuring only average latency:** p95/p99 spikes sharply as queues form.
- **Skipping mixed-workload validation:** tuning one query can slow OLTP, replication, or backups.

## 18. High-I/O Diagnostic Checklist

- [ ] Recorded incident timing, impacted databases/hosts/volumes, and active workloads.
- [ ] Separated read I/O, write I/O, log flushes, and temp I/O.
- [ ] Collected windowed deltas for IOPS, throughput, request size, queue depth, and p95/p99 latency.
- [ ] Identified actual underlying devices/backends and co-located shared volumes.
- [ ] Measured logical reads, physical reads, writes, and temp blocks by query/fingerprint.
- [ ] Reviewed actual execution plans, rows, loops, buffers, and spills.
- [ ] Distinguished large sequential scans from repeated random lookups.
- [ ] Checked checkpoints, vacuum/purge, backups, index rebuilds, bulk loads, and batch jobs.
- [ ] Correlated database metrics with OS/storage metrics in the same time window.
- [ ] Checked cache state and working set size.
- [ ] Pinpointed the bottleneck across query, CPU, memory, data volume, log volume, or storage backend.
- [ ] Picked an evidence-backed change and benchmarked before and after.
- [ ] Verified p95/p99, throughput, error rate, and impact on neighboring workloads.
- [ ] Confirmed essential background tasks, durability, backups, and replication still meet requirements.

High I/O must be classified before optimizing. Large scans typically produce substantial read volume and throughput; random lookups drive high IOPS with small requests and frequent page accesses; background writes stem from checkpoints, logs, vacuum/purge, backups, rebuilds, or batch operations. Combining execution plans, logical/physical reads, wait events, and device metrics over the same time window exposes the true load source and guides the right fix. Re-measure the entire workload after changes to ensure lower I/O actually improves latency and throughput rather than shifting the bottleneck elsewhere.
