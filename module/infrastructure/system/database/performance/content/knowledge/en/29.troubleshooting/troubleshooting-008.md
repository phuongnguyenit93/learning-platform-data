# p99 Latency Spikes During Checkpoints, Maintenance, or Traffic Bursts

A database system can maintain a fairly low average latency while still causing a subset of requests to become unusually slow. For example, p50 may remain at 35 ms while p99 jumps from 180 ms to 2.5 seconds. This pattern frequently appears when a checkpoint flushes many dirty pages to storage, a maintenance job competes for CPU or I/O, or a sudden traffic burst pushes queuing and concurrency beyond capacity.

In DATABASE_PERFORMANCE, diagnosing p99 latency spikes requires combining workload measurements, execution plans, statistics, and data access mechanics. Never jump to conclusions solely because a checkpoint or maintenance task ran at the same time as the incident. Determine which layer slowed down requests, which resource saturated, which sessions waited, which queries consumed resources, and which event started first. A checkpoint may be the direct cause, an amplifier of an existing storage bottleneck, or merely a coincidence alongside a query plan regression.

This lesson explains how to read tail latency, separate checkpoints from maintenance and traffic spikes, gather evidence across PostgreSQL, MySQL InnoDB, SQL Server, and Oracle, mitigate impact, and verify full system recovery.

## 1. Understand p99 and Tail Latency

p99 is the latency threshold at or below which 99% of measured requests complete; the remaining 1% take longer. Tail latency captures the slow end of the latency distribution. In systems handling thousands or millions of requests, 1% affects a substantial number of users.

Example over a window of 100,000 requests:

| Metric | Before incident | During incident |
|---|---:|---:|
| p50 | 28 ms | 34 ms |
| p95 | 90 ms | 420 ms |
| p99 | 180 ms | 2,500 ms |
| p99.9 | 350 ms | 6,000 ms |

In this example, most requests stay relatively fast while a small subset slows down dramatically. Looking only at the mean obscures this impact.

### 1.1. Why Does p99 Climb Before p50?

When a system starts running low on headroom, requests that hit queues, cache misses, lock waits, or slow I/O get delayed, while other requests still finish quickly. As a result, p99 can spike sharply while p50 barely moves.

Common causes include:

- Page reads waiting on storage while a checkpoint writes data.
- Reporting queries consuming memory grants, CPU, or I/O and stalling transactional queries.
- Long transactions holding locks that block requests touching the same rows.
- Connection pools filling during bursts so requests wait before SQL is even sent.
- Queries switching to scans or spilling sorts only for specific parameter buckets.
- Queuing in the application, database workers, or storage delaying subsets of requests.

### 1.2. Never Average Percentiles

Do not average per-pod or per-minute p99 values to estimate system-wide p99. Percentiles are not linearly additive. Merge raw histograms or underlying observations using matching buckets and time units, then recompute the percentile.

When comparing periods, keep consistent:

- Window length and bucket widths.
- Definitions of success, timeout, and canceled requests.
- Endpoint groups or query fingerprints.
- Load models and latency instrumentation points.
- Time units and outlier handling rules.

If you measure only successful requests, timed-out requests vanish from the distribution and make p99 look artificially healthy. Always report error and timeout rates alongside latency.

### 1.3. Separate Latency Components

Total request duration can consist of:

1. Waiting on application threads or queues.
2. Waiting to acquire a connection from the pool.
3. Sending SQL over the network.
4. Waiting for database scheduling and execution.
5. Waiting on locks, latches, CPU, memory, or I/O.
6. Reading the result set and transferring data back to the app.
7. Post-processing results and returning the response.

If p99 spikes in pool acquisition, tweaking checkpoints is unlikely to address the direct cause. If SQL execution time rises alongside physical read latency, investigate storage and the database. Per-request tracing or query-fingerprint metrics separate these layers.

## 2. Distinguish Three Scenarios Driving p99 Spikes

| Scenario | Key signs | Common contention sources |
|---|---|---|
| Checkpoint | Dirty pages flushed in waves; rising write I/O or log/checkpoint activity | Storage bandwidth, IOPS, buffer pool, logs, and background writers |
| Maintenance | Active vacuum, index rebuild, statistics, backup, purge, or compaction jobs | CPU, I/O, temp space, logs, locks, and memory |
| Traffic spike | Offered load or concurrency rises rapidly | CPU, workers, connections, locks, cache, queues, and storage |

These scenarios can overlap. For instance, a write spike builds dirty pages, forcing heavier checkpoints; a concurrent maintenance scan saturates storage; transactional p99 surges as a result.

### 2.1. What Is a Checkpoint?

Databases typically modify pages in memory first, mark them dirty, and later flush them to data files via write-back. A checkpoint ensures required changes are persisted to storage to bound crash recovery work and uphold durability per engine design.

A checkpoint is neither a backup nor simply flushing the entire database every time. Exact mechanics, intervals, write pacing, and transaction-log coordination vary by DBMS.

Aggressive checkpoints or heavy write workloads creating dirty pages too fast can trigger write I/O bursts. When storage lacks headroom, foreground page reads end up waiting behind writes in the same device queue.

### 2.2. What Are Maintenance Jobs?

Maintenance can include:

- Index rebuilds or reorganizations.
- `VACUUM`, `ANALYZE`, or row-version cleanup.
- Gathering optimizer statistics.
- Backups, snapshots, or exports.
- Purging old data and partition maintenance.
- Compaction, table optimization, or segment maintenance.
- Materialized view refreshes and ETL jobs.

Some tasks are read-heavy, others write-heavy, and others generate massive logs or take metadata locks. Job name alone does not prove impact; inspect actual resource usage and waits.

### 2.3. What Is a Traffic Spike?

A traffic spike is a sharp jump in incoming requests or transactions compared to baseline. When arrival rate exceeds the throughput the database can complete, backlogs form. Connections stay held longer, pools fill, workers saturate, and tail latency climbs.

Spikes also trigger downstream background work: heavy `INSERT`s generate dirty pages, logs grow rapidly, cache misses rise, and autovacuum/cleanup builds a backlog. Thus, a spike is never just "more requests"—it alters checkpoint and maintenance behavior too.

## 3. Collect Evidence Before Changing Configuration

When p99 spikes, establish one unified timeline first:

- When p99 began rising and when it returned to normal.
- Offered load, completed throughput, and concurrency.
- Checkpoint start/end times, backups, maintenance jobs, and deployments.
- Active, idle, and pending connection counts.
- CPU, memory, IOPS, throughput, and storage latency.
- Query duration, physical/logical reads, and execution plans.
- Lock waits, latch waits, transaction ages, and deadlocks.
- Log generation, flush latency, and replication lag.

Synchronize clocks across applications, databases, and monitoring tools. Skewed timestamps distort correlation and lead investigations down the wrong path.

### 3.1. Use Deltas Instead of Cumulative Counters Alone

Many database counters accumulate since instance startup or the last stats reset. A large cumulative number does not reveal whether activity is fast or slow right now.

Take two samples at `t1` and `t2`:

\[
\text{rate} = \frac{\text{counter}_{t2}-\text{counter}_{t1}}{t2-t1}
\]

For example, if physical reads rose by 120,000 over 60 seconds, the average rate in that window is 2,000 reads/second. Compare rates before, during, and after the event.

Never compare counters across restarts or stats resets without accounting for the reset. Record uptime and stats reset timestamps.

### 3.2. Break Down by Endpoint and Query Fingerprint

Service-wide p99 can spike because of one rare yet very slow endpoint. Break down by:

- Endpoint, operation, or transaction type.
- Query fingerprint and execution plan.
- Tenant or data segment if skew exists.
- Read/write path and datasource.
- Replica or database node.

Avoid tagging metrics with high-cardinality or sensitive parameter values. Use query fingerprints and controlled trace IDs instead.

### 3.3. Check Load Generators and Clients

If tests or monitoring measure from the client side, verify clients themselves are not the bottleneck. Saturated load-generator CPU, exhausted sockets, slow DNS, or full thread pools inflate observed latency even when the database has plenty of headroom.

Compare server-side query duration against end-to-end latency. If server query time stays flat while request latency climbs, investigate the network, pool wait, and application layers.

## 4. Diagnose Checkpoints and I/O

### 4.1. Signs Checkpoints Are Creating Pressure

Signs can include:

- Periodic spikes in write IOPS or write throughput.
- Rising storage latency and queue depth during checkpoints.
- Growing dirty page counts or pages queued for flushing.
- Read queries slowing down with unchanged SQL because reads and writes share storage.
- Lengthening log flush or checkpoint durations.
- Sawtooth p99 patterns peaking around checkpoint intervals.

Time correlation is initial evidence, not proof of causation. Confirm that write I/O is actually contending for the resource needed by slow queries.

### 4.2. Read Read Latency and Write Latency Separately

If write latency spikes while read latency stays flat, pressure may sit in the log or write path. If both read and write latency climb together, the shared storage device or volume may be saturated. If storage latency remains low while queries are slow, check CPU, locks, memory, and plans.

Measure per file or volume whenever possible. Data files, transaction logs, temp files, and backup targets often sit on separate devices with distinct characteristics.

### 4.3. Frequent Checkpoints vs. Prolonged Checkpoints

Overly frequent checkpoints generate repeated write waves and raise write amplification. Checkpoints that run too slowly or are throttled too aggressively allow dirty pages to pile up, lengthen crash recovery windows, or push toward log limits depending on the engine.

Never stretch checkpoint intervals solely to lower p99. That can increase log replay work after a crash, create larger flush bursts later, or risk running out of log space. Assess checkpoint duration, dirty pages, log generation, storage capacity, recovery objectives, and storage throughput before tuning.

## 5. Diagnose Maintenance Workloads

### 5.1. Index Rebuilds or Reorganizations

Rebuilds read existing structures, sort entries, build new structures, and write heavy data and logs. They consume CPU, memory grants, temp space, and I/O. Online rebuilds reduce certain blocking modes, yet still consume resources and acquire locks during specific phases.

Check:

- Which job is running and which tables/indexes are targeted?
- Page count and index size?
- Read/write IOPS, log generation, and temp usage?
- Are there blocking chains or schema/metadata locks?
- Did p99 rise strictly during the job window?
- Can concurrency be capped or work split by partition/index?

### 5.2. `VACUUM` and Cleanup

In PostgreSQL, `VACUUM` reclaims dead tuple versions per visibility rules for space reuse. `VACUUM` can read many pages and generate I/O; autovacuum runs concurrently with workloads. `VACUUM FULL` rewrites tables and takes far stronger locks than standard `VACUUM`.

In InnoDB, purge threads clean obsolete undo versions. Long transactions pin old read views, preventing purge from reclaiming versions. In SQL Server and Oracle, version store/undo cleanup mechanisms are likewise impacted by long-running transactions or snapshots.

Never disable cleanup simply because maintenance creates I/O. If cleanup falls behind, table bloat, undo/history lists, or the version store grow and trigger worse outages later.

### 5.3. Statistics Collection

`ANALYZE`, `UPDATE STATISTICS`, or `DBMS_STATS` sample data using CPU and I/O. Once statistics update, the optimizer may switch execution plans. If p99 spikes right after a statistics job, distinguish whether:

- The statistics job directly caused resource contention.
- New statistics shifted cardinality estimates and caused a plan regression.
- Both occurred simultaneously.

Compare pre/post plans, estimated rows, and actual rows. Avoid hastily forcing plans or reverting statistics before identifying impacted queries and safe rollback paths.

### 5.4. Backups, Snapshots, and ETL

Backups read massive numbers of data pages and compete for read bandwidth. Snapshots may trigger copy-on-write or storage-layer overhead; ETL scans sources and writes large batches. Inspect source reads, destination writes, network paths, and storage queues.

If backups push p99 up, review scheduling, read throttling, compression CPU, network throughput, and backup target isolation. Offload backups to replicas or storage snapshots when consistency and backup policies permit.

## 6. Diagnose Traffic Spikes and Queuing

### 6.1. Offered Load vs. Completed Throughput

When requests arrive faster than the database completes them, queues grow. End-to-end latency includes queuing time, so p99 can spike well before CPU hits 100%.

Monitor:

- Offered request rate.
- Completed transaction/request rate.
- Requests currently queued.
- Pool pending counts and acquire latency.
- Database active sessions and worker queues.
- Timeouts, rejections, and retries.

If completed throughput plateaus while offered load keeps climbing, a layer has hit its capacity limit.

### 6.2. Connection Pool Saturation

When queries slow down, connections stay checked out longer. Active pool usage nears maximum and incoming requests queue. Pool timeouts can occur even when the database shows few running queries if connections are held inside the app or `idle in transaction`.

Check usage duration, leak detection, transaction age, and stack traces. Do not enlarge pools immediately while the database is CPU/I/O-saturated; bigger pools just push more queries into server-side queues.

### 6.3. Retry Storms

When requests time out, clients often retry. Without backoff and jitter, an initial spike creates fresh traffic right as the database struggles. Load amplifies in a loop and prolongs the incident.

Bound retries, enforce exponential backoff with jitter, pass idempotency keys, and enforce end-to-end deadlines. Do not retry validation errors or persistent query timeouts without confirming recoverability.

### 6.4. Hot Keys and Lock Contention

Spikes can drive many transactions to update one row, account, inventory record, or index page simultaneously. Lock waits or latch contention surge even while overall CPU and I/O have headroom.

Find blocking chains, transaction ages, hot rows, and query fingerprints. Mitigations include shrinking critical sections, sharding updates, batching carefully, or using business-appropriate counter/shard models.

## 7. Measure and Diagnose in PostgreSQL

PostgreSQL uses shared buffers, the background writer, and the checkpointer. The checkpointer flushes required dirty buffers to data files during checkpoints. WAL is written separately following write-ahead logging rules.

### 7.1. Inspect Sessions and Wait Events

~~~sql
SELECT
    pid,
    backend_type,
    state,
    wait_event_type,
    wait_event,
    query_start,
    now() - query_start AS query_age,
    pg_blocking_pids(pid) AS blocking_pids,
    query
FROM pg_stat_activity
WHERE state <> 'idle'
ORDER BY query_start;
~~~

Wait types such as `IO`, `Lock`, `LWLock`, or `BufferPin` help classify waits. Wait event names and details vary by version. An active session showing no wait event may be running CPU-bound.

### 7.2. Inspect Checkpoints and I/O

On newer versions, inspect checkpoint metrics in `pg_stat_checkpointer`; older versions expose some metrics in `pg_stat_bgwriter`. `pg_stat_io` on supported versions breaks down I/O by backend, object, and context.

~~~sql
SELECT *
FROM pg_stat_checkpointer;
~~~

~~~sql
SELECT *
FROM pg_stat_bgwriter;
~~~

Query only the views present in your running version. Capture two snapshots to compute deltas for checkpoint counts, buffers written, checkpoint duration, and I/O counters. Enable `log_checkpoints` in an appropriate environment to log durations and buffers written; evaluate log volume overhead before enabling broadly.

### 7.3. Investigate Slow Queries

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, status
FROM orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMP '2026-10-01'
  AND created_at < TIMESTAMP '2026-11-01';
~~~

`EXPLAIN ANALYZE` executes the query, so run it only on safe queries in suitable environments. Compare shared hits/reads, temp reads/writes, actual rows, loops, and per-node timings. If a query reads more pages than baseline, inspect cache state, plan, and data; if read latency rises alongside checkpoints, check storage contention.

### 7.4. Checkpoint Settings to Understand

Common settings to review:

- `checkpoint_timeout`: maximum configured time between checkpoints.
- `max_wal_size`: WAL volume threshold that can trigger an earlier checkpoint when exceeded.
- `checkpoint_completion_target`: target fraction of the checkpoint interval over which writes are spread.
- `max_wal_senders` and replication settings: relate to replication streams rather than direct checkpoint pacing.

Do not raise `max_wal_size` or alter completion targets merely to hide write I/O. Evaluate WAL generation, checkpoint frequency, checkpoint write duration, storage capacity, archive throughput, and recovery objectives. View names and stat locations vary across PostgreSQL versions; verify against your exact version before applying changes.

## 8. Measure and Diagnose in MySQL InnoDB

InnoDB uses the buffer pool, redo log, and page cleaners to manage dirty pages. Checkpointing advances with redo state and flushed pages; if dirty pages or checkpoint age climb faster than flush capacity, the engine throttles or stalls writes.

### 8.1. Inspect InnoDB Status

~~~sql
SHOW ENGINE INNODB STATUS\G
~~~

Sections to inspect:

- `LOG`: checkpoint age, log sequence numbers, and redo activity.
- `BUFFER POOL AND MEMORY`: dirty pages, free pages, and pending reads/writes.
- `TRANSACTIONS`: long transactions, lock waits, and history list length.
- `FILE I/O`: pending I/O and read/write activity.

Output format varies across versions. Take multiple samples spaced apart to observe trends rather than reading a single snapshot.

### 8.2. Status Variables

Track deltas/trends of variables such as:

- `Innodb_buffer_pool_pages_dirty`.
- `Innodb_buffer_pool_pages_flushed`.
- `Innodb_buffer_pool_wait_free`.
- `Innodb_log_waits`.
- `Innodb_os_log_written`.
- `Innodb_data_reads` and `Innodb_data_writes`.

Some variables are cumulative counters while others are gauges; do not interpret every variable as a rate. Compute deltas for counters, and track values and trends over time for gauges. Pair with Performance Schema file I/O summaries to break down by file and event.

### 8.3. Separate Checkpoints from Query Plans

~~~sql
EXPLAIN ANALYZE
SELECT id, status
FROM orders
WHERE tenant_id = 42
  AND created_at >= '2026-10-01'
  AND created_at < '2026-11-01';
~~~

Inspect actual rows, iterator timings, and loop counts. If the plan stayed identical while read duration spiked alongside page flushes and write I/O, suspect storage contention. If the plan changed after `ANALYZE TABLE` or a deployment, investigate cardinality and indexes before tuning checkpoints.

### 8.4. Tune InnoDB Carefully

Variables such as `innodb_io_capacity`, `innodb_io_capacity_max`, `innodb_max_dirty_pages_pct`, and redo log settings govern how InnoDB flushes pages and advances checkpoints. Exact meanings and behavior evolve across versions.

Setting I/O capacity too high can make background flushing compete with foreground queries; setting it too low lets dirty pages accumulate and trigger sharper stalls later. Change one variable at a time in a test environment while watching dirty pages, checkpoint age, flush rates, storage latency, and p99.

## 9. Measure and Diagnose in SQL Server

SQL Server checkpoints write dirty pages from the buffer pool to data files. Indirect checkpoints and target recovery time govern how the engine paces background writes. Index rebuilds, statistics updates, backups, and `tempdb` workloads can all compete for I/O, CPU, and memory grants.

### 9.1. Inspect Per-File I/O

~~~sql
SELECT
    DB_NAME(vfs.database_id) AS database_name,
    mf.type_desc,
    mf.name AS file_name,
    vfs.num_of_reads,
    vfs.io_stall_read_ms,
    vfs.num_of_writes,
    vfs.io_stall_write_ms,
    vfs.size_on_disk_bytes
FROM sys.dm_io_virtual_file_stats(NULL, NULL) AS vfs
JOIN sys.master_files AS mf
  ON mf.database_id = vfs.database_id
 AND mf.file_id = vfs.file_id
ORDER BY vfs.io_stall_write_ms DESC;
~~~

These values are cumulative counters since startup or stats reset. Take two snapshots and compute average latency per I/O as delta stall divided by delta operations. Never use raw cumulative values to claim storage is slow right now.

### 9.2. Wait Statistics

~~~sql
SELECT TOP (20)
    wait_type,
    waiting_tasks_count,
    wait_time_ms,
    signal_wait_time_ms
FROM sys.dm_os_wait_stats
WHERE wait_type NOT LIKE 'SLEEP%'
ORDER BY wait_time_ms DESC;
~~~

Wait stats are also cumulative counters. Compute deltas across the incident window and filter out benign idle waits. Key groups to check:

- `PAGEIOLATCH_*`: page I/O waits.
- `WRITELOG`: transaction log write/flush waits.
- `IO_COMPLETION`: waiting on I/O completion.
- `RESOURCE_SEMAPHORE`: memory grant waits.
- `LCK_M_*`: lock waits.
- `SOS_SCHEDULER_YIELD`: CPU scheduler yields; read alongside CPU and runnable queues.

Never assign root cause from a wait name alone. One wait can simply be a downstream symptom of another bottleneck.

### 9.3. Inspect Requests, Blocking, and Checkpoints

~~~sql
SELECT
    session_id,
    status,
    command,
    wait_type,
    wait_time,
    blocking_session_id,
    total_elapsed_time,
    cpu_time,
    reads,
    writes,
    logical_reads
FROM sys.dm_exec_requests
WHERE session_id <> @@SPID
ORDER BY total_elapsed_time DESC;
~~~

Combine `sys.dm_os_performance_counters` for version-appropriate checkpoint, page write, and log flush counters. Extended Events can capture checkpoint, blocking, query duration, or maintenance events. Avoid enabling heavy unrestricted traces in production.

### 9.4. Check Maintenance

For index rebuilds, inspect active requests, waits, memory grants, `tempdb`, transaction logs, and blocking. Even online index operations can consume substantial I/O and log space and take locks during certain phases.

For statistics updates, compare pre/post plans and cardinality. Query Store helps locate plan regressions over time. Never flush the entire instance plan cache just to fix one slow query.

## 10. Measure and Diagnose in Oracle Database

Oracle uses DBWR to write dirty buffers, redo logs for recovery, and checkpoints to advance recovery metadata. Backups, index rebuilds, statistics gathering, and analytical workloads can compete for resources with OLTP transactions.

### 10.1. Inspect Session Waits

~~~sql
SELECT
    sid,
    serial#,
    username,
    status,
    event,
    wait_class,
    seconds_in_wait,
    blocking_session,
    sql_id
FROM v$session
WHERE username IS NOT NULL
ORDER BY seconds_in_wait DESC;
~~~

Common events to examine:

- `db file parallel write`: DBWR writing data files.
- `log file parallel write`: LGWR writing redo.
- `log file sync`: foreground sessions waiting for commit redo flush.
- `free buffer waits`: sessions needing free buffers and possibly waiting on DBWR.
- `db file sequential read` and `db file scattered read`: data file read patterns.
- `enq: TX - row lock contention`: row lock waits.

Interpret event names in context of workload and version. For instance, rising `log file sync` may indicate redo latency or high commit rates rather than checkpoints directly.

### 10.2. Inspect System Statistics

~~~sql
SELECT name, value
FROM v$sysstat
WHERE name IN (
    'physical reads',
    'physical writes',
    'db block changes',
    'redo size',
    'user commits',
    'user rollbacks'
);
~~~

Take windowed deltas to compute rates. Use AWR/ASH if properly licensed and authorized; those reports help link waits, `SQL_ID`, and timestamps while respecting licensing terms.

### 10.3. Check Checkpoints and Redo

Views such as `V$INSTANCE_RECOVERY`, `V$SYSSTAT`, `V$SYSTEM_EVENT`, and the alert log provide recovery, checkpoint, and wait details. Exact counter names and visibility depend on version. Inspect the alert log for checkpoints, log switches, archive issues, and I/O messages matching p99 spike timestamps.

If `log file sync` rises, check commit frequency, redo write latency, and batching. If `free buffer waits` or DBWR write waits rise, check dirty buffers and data file I/O. Never resize redo logs or change checkpoint frequency based on a single wait event alone.

## 11. Separate Query Regressions from Resource Contention

A query can slow down because its plan changed, or because the underlying resources slowed down under the same plan. Both require different remedies.

### 11.1. Signs of a Query Regression

- A specific query fingerprint increases in latency.
- Execution plan or plan hash changes.
- Estimated rows diverge sharply from actual rows.
- Index seek shifts to scan, or join order/algorithm changes.
- Logical reads, CPU, or intermediate rows jump.
- The slowdown started right after a deploy, statistics update, or schema change.

### 11.2. Signs of Resource Contention

- Multiple unrelated queries slow down in the same window.
- Plans and logical reads stay virtually unchanged.
- Physical read/write latency, waits, or queues rise.
- p99 spikes coincide with checkpoints, backups, maintenance, or bursts.
- Once background load finishes, query latency returns near baseline without plan changes.

### 11.3. Controlled Comparison

Pick a representative query and record:

- Plan, parameters, and actual rows.
- Logical reads, physical reads, and CPU.
- Server execution time and end-to-end latency.
- Cache state and execution timestamp.
- Wait events or wait stats in the same window.

If the query slows while storage is busy and recovers as storage queues drain, that points to resource contention. If it stays slow after resources return to normal and its plan differs from baseline, investigate a plan regression.

## 12. Triage Workflow for p99 Spikes

### Step 1: Confirm Scope

Determine whether p99 jumped across the whole service, one endpoint, one query, one tenant, or one database node. Inspect p50/p95/p99, error rate, and request volume in the window. Ensure percentiles come from valid histograms.

### Step 2: Pinpoint Timing and Correlated Events

Align onset with checkpoints, backups, index maintenance, vacuum, statistics jobs, deployments, failovers, and traffic spikes. Also record event end times and how long p99 took to recover.

### Step 3: Break Down Application Latency

Inspect thread queues, pool acquire wait, network transit, SQL duration, and result fetch. If pool wait rose while SQL duration stayed flat, investigate pool saturation, leaks, or hold times. If SQL duration rose, inspect database metrics.

### Step 4: Find the Saturated Resource

Compare CPU, memory, read/write I/O latency, IOPS, queue depth, log flushes, temp spills, workers, and connections. Use counter deltas and per-file/per-volume breakdowns where possible.

### Step 5: Identify Waiting Sessions and Blockers

Inspect wait types/events, blocking chains, transaction ages, and running queries. Separate lock waits from I/O waits, CPU scheduling, memory grants, and log waits.

### Step 6: Inspect Query Plans

Compare plans, estimated/actual rows, logical/physical reads, and query fingerprints before and after. Do not run heavy queries on production just for `EXPLAIN ANALYZE`; use safe collection paths.

### Step 7: Mitigate Under Control

Prefer capping concurrency, pausing safely stoppable maintenance jobs, rescheduling backups, routing reports to replicas, or shedding offered load. Avoid tweaking multiple database knobs before gathering evidence.

### Step 8: Verify Recovery

Confirm p95/p99, throughput, queues, storage latency, checkpoint/maintenance progress, and replication lag returned to target. Watch long enough to confirm backlogs do not bounce back.

## 13. Mitigations Mapped to Causes

### 13.1. When Checkpoints Cause Write Bursts

- Confirm checkpoint frequency, duration, dirty pages, and storage write latency.
- Check WAL/redo generation and archive/replication throughput.
- Tune pacing or log sizing only after evaluating recovery objectives and storage capacity.
- Isolate data, log, and backup I/O if storage architecture supports it and measurements confirm benefit.
- Cut write amplification by reviewing batch sizes, redundant indexes, and repeated updates.
- Check for cloud/hypervisor storage throttling, snapshots, and IOPS limits.

Never disable checkpoints, durability, or data-protecting flushes to lower latency. Never alter log configuration purely for a prettier p99 without evaluating crash recovery.

### 13.2. When Maintenance Competes for Resources

- Schedule outside peak hours and avoid overlapping backups, ETL, or batches.
- Limit concurrent maintenance jobs.
- Chunk rebuilds or cleanups by index, partition, or smaller groups.
- Use online/low-priority modes where supported while understanding their limits.
- Apply resource groups or workload priorities to background jobs.
- Monitor logs, temp space, I/O, and replication lag.
- Abort jobs only when you understand rollback/cleanup state and cancellation cost.

Never disable autovacuum, purge, or cleanup solely because they generate I/O. If throttling is needed, tune deliberately and watch bloat, history lists, dead tuples, or version stores so maintenance debt does not accumulate.

### 13.3. When Traffic Spikes

- Enforce rate limits and admission control.
- Cap concurrency by endpoint and query class.
- Enforce bounded queues and deadline-aligned timeouts.
- Use jittered exponential backoff and cap retries.
- Separate reporting from OLTP.
- Use caching or precomputed summaries where business rules allow.
- Scale application tiers without exceeding database connection budgets or capacity.
- Protect hot keys with contention-aware update designs.

Enlarging connection pools or worker counts without measuring capacity can overload the database even faster.

### 13.4. When a Query Plan Regresses

- Compare pre/post plans and cardinality.
- Check statistics, parameter sensitivity, schema, and indexes.
- Optimize predicates, projections, joins, and data scope.
- Consider indexes or partition pruning backed by workload evidence.
- Use plan forcing or hints only with clear evidence and a retirement plan.
- Benchmark with equivalent data and cache states.

## 14. Integrated Case Study

An order-update API normally has 220 ms p99. At the top of every hour, p99 jumps to 1.8 seconds for about 4 minutes, while p50 rises only from 32 ms to 45 ms. At the same time, a summary report starts and the database flushes many pages to storage.

### 14.1. Observed Data

| Metric | Normal | During p99 spike |
|---|---:|---:|
| Offered load | 800 req/s | 850 req/s |
| Completed throughput | 790 req/s | 805 req/s |
| API p99 | 220 ms | 1,800 ms |
| Database CPU | 55% | 68% |
| Read latency | 2 ms | 14 ms |
| Write latency | 3 ms | 28 ms |
| Pool pending | 0 | 35 |
| Lock waits | Low | Virtually unchanged |
| Checkpoint/write activity | Normal | Clearly elevated |

### 14.2. Reasoning

Offered load rose only slightly, so traffic volume alone does not explain the spike. Lock waits stayed flat while both read and write latency climbed sharply, pointing toward storage contention. Rising pending pool waiters likely stem from connections staying checked out longer while SQL waits on I/O.

The report and checkpoint coincide. Check whether the report triggers a huge scan or spill, whether the checkpoint creates a write burst, whether both hit the same volume, and whether the API's query plan stayed unchanged.

### 14.3. Actions

1. Move the report to a replica or cap report concurrency.
2. Re-measure storage latency and checkpoint activity.
3. If checkpoint write bursts still hurt latency, review pacing, dirty pages, and storage capacity per engine docs.
4. Isolate reporting in its own pool and queue so it cannot starve OLTP connections.
5. Re-run the mixed workload and verify API p99 and report duration.

Do not conclude from the summary table alone that checkpoints are the sole cause. Proof requires inspecting plans, per-volume I/O, and exact event timestamps.

## 15. Verify After Remediation

A change is effective only when it solves the target symptom without introducing new regressions.

Re-measure under identical conditions:

- p50, p95, p99, and p99.9 for key endpoints and queries.
- Offered load and completed throughput.
- Errors, timeouts, retries, and queue depth.
- Pool active/idle/pending counts and acquire latency.
- CPU, memory, read/write IOPS, and storage latency.
- Checkpoint duration, dirty pages, and log generation.
- Maintenance duration, temp usage, and blocking.
- Lock waits, deadlocks, transaction age, and wait events.
- Replication lag and catch-up speed after jobs finish.

Also measure recovery time after the event ends. If p99 drops back to normal while replication lag or log/archive backlogs keep growing, the system is not yet stable.

### 15.1. Before-and-After Comparisons

Keep query mix, data, cache state, concurrency, and measurement window constant. If you changed a maintenance schedule, test over equivalent traffic windows. If you adjusted checkpoint pacing, observe enough full checkpoint cycles to avoid judging from a short sample.

### 15.2. Confirm Correctness and Durability

Never trade away durability or consistency for lower p99. After changes, verify:

- Commits remain durably persisted per configured requirements.
- No data is lost and essential cleanup still runs.
- Replicas and backups continue operating properly.
- Transactions do not roll back unexpectedly.
- Reports still meet freshness and snapshot policies.
- Maintenance jobs complete within allowed windows.

## 16. Design Alerts and Runbooks

### 16.1. Alert on SLOs and Causal Signals

Configure alerts for:

- p99 breaching SLO over a sufficiently long window with adequate sample counts.
- Rising error/timeout rates.
- Pool pending counts or acquire p95 breaching thresholds.
- Rising storage read/write latency and queue depth.
- Abnormal checkpoint duration or dirty-page backlogs.
- Rising lock waits, deadlocks, or transaction ages.
- Replication lag or log backlogs exceeding targets.

Avoid alerting on raw cumulative counters or brief p99 blips with tiny sample sizes. Pair user-facing symptoms with resource-level signals.

### 16.2. Minimum Runbook Contents

- p50/p95/p99 dashboards per endpoint and query.
- Checkpoint, backup, and maintenance schedules.
- Queries to identify blocking sessions and resource-heavy SQL.
- Instructions to inspect I/O by data, log, and temp volume.
- Safe thresholds for pausing or throttling background jobs.
- Owners authorized to approve database changes.
- Stop and rollback criteria.
- Criteria confirming p99, queues, and replication have recovered.

Never auto-kill every long-running session. Checkpoints, rollbacks, or internal cleanups may need to finish to preserve consistency. Before aborting any query or maintenance job, identify its type, transaction state, and rollback cost.

## 17. Common Pitfalls

- **Blaming checkpoints purely on time overlap:** prove impact via I/O, waits, and query timings.
- **Watching only CPU:** storage, logs, locks, memory grants, or pools can be the real bottleneck.
- **Watching only average latency:** p99 can skyrocket while averages barely budge.
- **Averaging p99 across instances:** compute percentiles properly from merged histograms or raw samples.
- **Treating cumulative counters as current rates:** compute windowed deltas and track reset timestamps.
- **Growing connection pools when the database is saturated:** pushes extra load onto the DB and deepens queues.
- **Disabling checkpoints or cleanup:** creates crash-recovery risk, table bloat, or larger backlogs.
- **Running rebuilds, backups, and ETL during peak hours:** forces background work to fight OLTP traffic.
- **Canceling maintenance without checking rollback cost:** can trigger heavy rollback I/O and delay recovery.
- **Raising timeouts to mask p99:** holds connections longer and swells queues.
- **Skipping plan checks after statistics updates:** misses newly introduced plan regressions.
- **Ignoring recovery time:** the spike may pass while backlogs linger.
- **Changing multiple settings at once:** makes it impossible to tell which knob produced the improvement.

## 18. Checklist for Diagnosing p99 Spikes

- [ ] Verified p99 using valid histograms and adequate sample sizes.
- [ ] Inspected p50, p95, p99, p99.9 alongside error/timeout rates.
- [ ] Broken down latency across application, pool, network, and database layers.
- [ ] Correlated timestamps with checkpoints, maintenance, backups, deployments, and traffic spikes.
- [ ] Computed counter deltas instead of reading cumulative totals alone.
- [ ] Measured CPU, memory, IOPS, read/write latency, and storage queue depth.
- [ ] Inspected dirty pages, checkpoint duration, log generation, and flush latency.
- [ ] Checked maintenance jobs, temp usage, blocking, and replication lag.
- [ ] Checked active/idle/pending connections and transaction ages.
- [ ] Inspected wait events/types, blocking chains, and deadlocks.
- [ ] Compared execution plans, estimated/actual rows, and logical/physical reads.
- [ ] Separated query plan regressions from resource contention.
- [ ] Selected evidence-backed mitigations mapped to the verified cause.
- [ ] Preserved durability, consistency, and required cleanup.
- [ ] Re-measured p99, throughput, queues, and recovery time under comparable conditions.
- [ ] Updated alerts and runbooks after resolution.

p99 spikes during checkpoints, maintenance, or traffic bursts signal that a subset of requests is waiting abnormally long. Pinpoint which layer delayed those requests, which resource faced contention, and which events align chronologically with the spike. Combining percentiles, counter deltas, wait events, execution plans, and per-file I/O separates checkpoint pressure, maintenance contention, traffic spikes, and query regressions. Tune only from evidence, then re-measure SLOs, throughput, queues, and recovery time to confirm stability.
