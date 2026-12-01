# Checkpoints, Background Writes, and Latency Spikes

## Learning Objectives

A database management system can process transactions quickly most of the time yet periodically experience latency spikes: multiple `INSERT` or `UPDATE` statements slow down together, commit times jump, write I/O surges, and p95/p99 degrade. One prime candidate to inspect is checkpoints and how the DBMS writes modified data pages to storage.

In the **Write Path** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains the relationship among WAL, dirty pages, checkpoints, the background writer, and latency spikes. The **DATABASE_PERFORMANCE** module teaches database performance optimization based on workload measurement, execution plans, statistics, and data access mechanics; it covers index design, SQL improvement, identifying transaction contention, I/O and memory bottlenecks, and verifying results after tuning. Accordingly, addressing checkpoints requires combining write metrics, flush/sync timings, WAL metrics, buffer state, and application latency rather than blindly raising a single parameter.

After this lesson, you will be able to:

- Distinguish WAL, dirty pages, checkpoints, the background writer, and commit-time flushes.
- Explain why checkpoints can generate heavy write load and increase latency.
- Identify the effects of overly frequent checkpoints, full-page images, and WAL volume.
- Distinguish I/O caused by the checkpointer from I/O caused by backends, the WAL writer, autovacuum, or applications.
- Monitor checkpoints, WAL, and I/O using PostgreSQL logs and statistics views.
- Tune checkpoints and background writes using empirical data while accounting for WAL disk usage and recovery time.
- Design before/after measurements to verify that latency has stabilized under representative read/write load.

## 1. The Write Path in PostgreSQL

To understand checkpoints, first distinguish the two types of data written during updates: **WAL (Write-Ahead Log)** and **data pages**.

When a transaction modifies a row, PostgreSQL normally updates the corresponding page in memory inside shared buffers. A modified page is called a **dirty page**. At the same time, the DBMS creates a WAL record describing the change needed to recover or replay the operation.

The write-ahead rule requires the relevant WAL to be durably written before the corresponding data page is written to the data file. When a transaction commits in standard synchronous mode, PostgreSQL must ensure the transaction's WAL has been flushed to storage before acknowledging commit success. Data pages can be written out later.

```text
Application sends UPDATE
        |
        v
Modify page in shared buffers
        |
        +------> Page becomes a dirty page
        |
        v
Create WAL record in WAL buffers
        |
        v
Flush WAL per commit requirements
        |
        v
Acknowledge COMMIT per durability policy
        |
        v
Data page is written to data files later
        by background writer / checkpointer / backend
```

The diagram is a generalized model. Specific details depend on statement type, commit settings, replication synchronization, and how the OS/storage handles durable writes.

### 1.1. WAL and Data Pages Serve Different Roles

| Component | What Does It Contain? | Purpose |
|---|---|---|
| WAL | Records describing changes and recovery metadata | Ensures crash recovery; supports replication and PITR when configured |
| Shared buffers | Data pages currently cached in memory | Reduces read I/O and is where backends apply page changes |
| Dirty page | Page in shared buffers modified but not yet written to data file | Must be written to storage via checkpoint/background write mechanisms |
| Data files | Persistent table and index data pages | Stores data state on storage devices |
| Checkpoint | Recovery milestone recorded after required writes complete | Bounds the amount of WAL to replay during crash recovery |

WAL is not an instant synchronous mirror of every data page. A transaction can already be committed and acknowledged after its WAL is flushed while the modified data page remains dirty in memory. If the server crashes before the page is written, PostgreSQL uses WAL to recover the required state.

### 1.2. Commit Latency Differs From Checkpoint Latency

Commit duration primarily depends on WAL being written and durably synced, especially when `synchronous_commit` is enabled. Checkpoints primarily coordinate writing dirty data pages and establishing recovery milestones. The two activities interact via I/O and WAL, but they are not identical.

If commit latency climbs, inspect WAL flushes, WAL device latency, synchronous replication, and durability settings. If many write queries slow down concurrently with a checkpoint that shows large write/sync times, checkpoint I/O may be contending with WAL or data I/O. Looking only at checkpoint timestamps without measuring WAL flushes makes misattribution likely.

## 2. What Is a Checkpoint?

A **checkpoint** is a point in WAL at which PostgreSQL guarantees that all data changes prior to that point have been written to data files according to the checkpoint process. After a checkpoint, during crash recovery, the DBMS can start replaying WAL from a position near the checkpoint rather than processing all WAL since system start.

Checkpoints bound crash recovery work and manage the WAL lifecycle. To perform a checkpoint, PostgreSQL must write the relevant dirty buffers to storage, sync files as required, and then write a checkpoint record into WAL.

### 2.1. What Triggers a Checkpoint?

Automatic checkpoints can be triggered by:

- **Checkpoint timeout:** the maximum time limit between automatic checkpoints has elapsed.
- **WAL pressure:** generated WAL reaches a threshold requiring PostgreSQL to checkpoint so WAL segments can be reused/recycled.
- **Explicit request:** an administrator or operational process invokes `CHECKPOINT`.

In PostgreSQL, two key parameters are:

- `checkpoint_timeout`: maximum time between automatic timeout-driven checkpoints.
- `max_wal_size`: estimated WAL threshold which, when approached or exceeded, can trigger an earlier checkpoint.

`max_wal_size` is not a hard cap on total WAL disk usage. During write bursts, or when WAL is retained by replication slots or slow archiving, actual WAL size can exceed this setting. Checkpoints can also trigger sooner due to WAL pressure.

### 2.2. What Does a Checkpoint Write?

During a checkpoint, the checkpointer processes dirty shared buffers belonging to the checkpoint scope. PostgreSQL must ensure the required WAL has been flushed before writing the corresponding data page. Once required writes and syncs complete, a checkpoint record is written to WAL to mark the recovery point.

A checkpoint does not mean all data across the entire system is rewritten as a full copy, nor is it a backup operation. It is part of durable state management and crash recovery.

### 2.3. A Checkpoint Is Not a Commit Operation

A transaction does not wait for the next checkpoint to commit. Under normal synchronous settings, commit requires the transaction's WAL to be flushed; data pages can be written later. Therefore:

- A slow checkpoint can increase I/O contention and indirectly impact running transactions.
- A transaction can commit slowly due to slow WAL flushes even when no checkpoint is running.
- A system with steady checkpoints can still exhibit high commit latency due to the WAL device, synchronous replicas, or heavy log write load.

When diagnosing, collect checkpoint metrics and WAL flush metrics separately.

## 3. Overly Frequent Checkpoints and Latency Spikes

If checkpoints happen too frequently, PostgreSQL may have to write dirty pages in rapid bursts. When many dirty pages accumulate between checkpoints, the checkpointer can generate heavy write volume over a short period. This write I/O competes with read queries, transaction writes, WAL flushes, autovacuum, and other processes.

Observable symptoms include:

- Periodic spikes in p95/p99 for `INSERT`, `UPDATE`, or `DELETE`.
- Fluctuating write throughput; distinct intervals where the system slows noticeably.
- Rising storage device write latency and queue depth during checkpoints.
- Checkpoint logs showing many buffers written or elevated write/sync durations.
- Rapid WAL generation with frequent checkpoints requested due to hitting `max_wal_size`.

Not every checkpoint causes a spike. If write traffic is low, dirty pages are few, and storage has ample headroom, checkpoints can complete without noticeably affecting application latency.

### 3.1. Timeout-Driven vs. WAL-Pressure Checkpoints

PostgreSQL distinguishes automatic timeout checkpoints from WAL-requested checkpoints. Statistics or logs indicate which type predominates.

If most checkpoints are triggered by WAL pressure, the workload may be generating WAL faster than expected, or `max_wal_size` may be too small relative to write rate and checkpoint duration. If checkpoints are mostly timeout-driven, inspect whether the current interval accumulates a large volume of dirty pages.

Do not blindly raise `checkpoint_timeout` just because you see frequent checkpoints. If WAL pressure still triggers checkpoints early, a higher timeout will not solve the cause. Measure WAL generation rate, checkpoint duration, storage capacity, and retained WAL volume.

### 3.2. Full-Page Images and Write Amplification

When `full_page_writes` is enabled (the default in standard PostgreSQL configurations), the first time a page is modified after a checkpoint, PostgreSQL can log a full-page image (FPI) to WAL. FPIs allow safe page recovery if a crash occurs mid-page-write and causes a torn write.

Overly frequent checkpoints increase how often a page qualifies to emit an FPI within a given time window. If a workload repeatedly updates the same pages, WAL volume can swell substantially. This increases WAL write I/O, archiving overhead, and replication traffic.

`wal_compression` can shrink some full-page images through compression, trading off CPU consumption. Supported capabilities and algorithms depend on version. Never disable `full_page_writes` to reduce WAL on systems requiring data protection; doing so jeopardizes recovery after storage write failures.

### 3.3. Checkpoints Coinciding With Other I/O Sources

A checkpoint can overlap with:

- Transactions generating WAL at high rates.
- Autovacuum reading/writing tables and indexes.
- Index builds, `REINDEX`, or bulk loads.
- Backups, archiving, or data copies.
- Reporting queries scanning large numbers of pages.
- Lagging replication or archive processes.

Combined competing I/O can exceed device capacity even when each activity looks normal on its own. Inspect job schedules, IOPS, throughput, queue depth, read/write latency, and device utilization—not just PostgreSQL internal stats.

## 4. Checkpointer, Background Writer, and Backend Page Writes

PostgreSQL involves multiple components in writing dirty buffers. Distinguishing their roles explains why writes cluster at certain times or why backends end up performing I/O themselves.

### 4.1. Checkpointer

The checkpointer writes dirty buffers to complete checkpoints. It paces writes toward the checkpoint target duration and syncs required files. If a checkpoint has too many pages to write or storage is slow, checkpoint duration can stretch and compete with workload I/O.

### 4.2. Background Writer

The background writer proactively writes some dirty buffers before they are needed for eviction. Its goal is to help backends find clean buffers when allocating new buffers, reducing the chance a backend has to write a dirty page inside the query execution path.

The background writer does not replace the checkpointer. It cleans buffers based on predicted demand and configuration; the checkpointer remains responsible for completing checkpoints. Writing too aggressively with the background writer can also create wasted I/O if recently written pages are modified again soon after.

### 4.3. Backend Processes

If a backend needs a clean buffer and cannot find one available, the backend may have to write a dirty buffer itself to free space. This puts write I/O directly into the application request path, raising latency for that query.

If metrics show backends frequently writing buffers, check whether the background writer is keeping up, whether the working set is too large, whether cache churn is high, or whether write load spiked. Do not simply ramp up the background writer without evaluating overall I/O impact.

### 4.4. WAL Writer

The WAL writer writes WAL buffers out to WAL files per PostgreSQL's schedule and mechanics. Synchronous commits may demand an immediate WAL flush, so transactions do not necessarily wait on the WAL writer's periodic cycle. The WAL writer and checkpointer are distinct components: one handles WAL, while the other coordinates data page writes for checkpoints.

### 4.5. Comparison Table

| Component | Primary Responsibility | Signals to Inspect |
|---|---|---|
| Checkpointer | Writes dirty buffers and completes checkpoints | Checkpoint count, buffers written, write time, sync time |
| Background writer | Pre-writes some dirty buffers to reduce backend writes | Buffers cleaned, maxwritten stops, background write rate and generated I/O |
| Backend | Executes SQL; may write dirty buffers when clean buffers are needed | Backend writes, buffer allocations, query latency, and cache churn |
| WAL writer | Periodically writes WAL buffers | WAL bytes, WAL write/sync time, and commit latency |
| Autovacuum | Cleans dead tuple versions, updates visibility/statistics, performs maintenance | I/O, CPU, runtime, dead tuples, and workload impact |

## 5. How to Smooth Checkpoints

PostgreSQL provides mechanisms to spread checkpoint write work over time rather than trying to flush all dirty pages in one short burst.

### 5.1. checkpoint_completion_target

`checkpoint_completion_target` sets the target completion time as a fraction of the expected checkpoint interval. Higher values spread write I/O more evenly across the interval, reducing the chance of packing all writes into a brief burst.

Modern configurations commonly use high values such as `0.9`, though the right setting must be validated for your version, storage hardware, and workload. Setting it too low can make checkpoints write in sharp bursts; setting it high does not create extra I/O capacity and can let writes drag close to the next checkpoint if storage cannot keep up.

Do not treat `checkpoint_completion_target` as a standalone speedup knob. It regulates pacing; total pages to write and device capacity remain the decisive factors.

### 5.2. max_wal_size and min_wal_size

`max_wal_size` influences the WAL-pressure threshold that triggers checkpoints. Increasing it can reduce WAL-driven checkpoints and limit repeated FPIs on the same pages. In return:

- PostgreSQL may retain more WAL before checkpointing.
- Disk space and archive/replication demands may increase.
- After a crash, more WAL may need to be replayed, lengthening recovery.
- `max_wal_size` is not a hard limit; heavy bursts or WAL retained by slots/archives can still push usage above it.

`min_wal_size` guides the minimum WAL segments kept for reuse, avoiding constant segment creation/deletion under cyclical workloads. It does not directly make checkpoints faster.

Tune these based on peak-hour WAL generation rate, checkpoint duration, disk space, archive throughput, and crash recovery targets.

### 5.3. checkpoint_timeout

`checkpoint_timeout` sets the maximum time between automatic timeout-based checkpoints. Raising it makes time-driven checkpoints less frequent, though if WAL reaches its threshold first, a checkpoint will still be requested early. Lowering it bounds the WAL window needed for recovery at the cost of more frequent checkpoints and FPIs.

Choose the timeout by balancing:

- Write load tolerance and achievable I/O pacing.
- WAL disk capacity and archive/replication throughput.
- Acceptable crash recovery time.
- Workload variability.

Do not pick a value solely to get "fewer checkpoints."

### 5.4. Background Writer Parameters

PostgreSQL exposes parameters such as `bgwriter_lru_maxpages`, `bgwriter_lru_multiplier`, and `bgwriter_flush_after` to control aspects of the background writer and writeback. Exact meanings, defaults, and configurability vary by version.

- Raising background write limits can reduce backend buffer writes, at the cost of higher background writer I/O.
- Writing too early can cause write amplification if pages are dirtied again before checkpoint.
- Batched flushing can help the OS perform writeback more efficiently on some devices, though not all storage stacks behave identically.

Adjust these only when statistics indicate backends are writing many buffers or cache churn is elevating latency. After any change, monitor background I/O, backend writes, checkpoint duration, and application latency.

### 5.5. Never Disable Durability Guarantees to Mask Spikes

Never disable `fsync` or `full_page_writes` to cut I/O on systems needing data protection. Disabling `fsync` risks data loss or corruption after OS/hardware failures; disabling `full_page_writes` increases the risk of unrecoverable torn pages.

`synchronous_commit = off` is a different durability policy choice: PostgreSQL can acknowledge commits before the transaction's WAL is durably flushed. A crash can lose a few recently acknowledged transactions, even though the database still recovers consistently. Consider it only for workloads that can tolerate losing recent commits; it is not a checkpoint fix and is unsuitable for every business case.

## 6. Observing Checkpoints and Background Writes

Diagnosis should combine checkpoint logs, PostgreSQL statistics views, and storage device metrics. Cumulative stats should be compared as deltas across time intervals rather than inspecting raw totals since server start.

### 6.1. Enable Checkpoint Logging

In PostgreSQL, `log_checkpoints` logs when checkpoints start and complete. A completion log entry can report buffers written, write time, sync time, and total checkpoint duration. Log formats vary by version.

When reading logs, focus on:

- Checkpoint start and end timestamps.
- Checkpoint reason if logged (timeout or requested).
- Number of buffers written.
- Write time (`write`) and sync time (`sync`).
- Total checkpoint duration.
- Number of WAL segments added, removed, or recycled if reported.

If write time is high, write volume may be large or data write throughput constrained. If sync time is high, the file sync phase may face storage latency or many files needing synchronization. Treat these as investigative clues rather than final conclusions; correlate with device metrics and concurrent workloads.

### 6.2. Version-Specific Checkpoint Statistics

In PostgreSQL 17 and later, checkpoint statistics live in a dedicated view `pg_stat_checkpointer`. Older versions place many checkpoint fields in `pg_stat_bgwriter`. Column names and statistic scopes vary by version, so check documentation for your exact release before building dashboards.

Example queries to inspect the views:

```sql
-- PostgreSQL 17 and later
SELECT *
FROM pg_stat_checkpointer;

-- Inspect background writer statistics
SELECT *
FROM pg_stat_bgwriter;
```

When monitoring over time, take two snapshots and compute deltas for counters such as timed/requested checkpoints, buffers written, write time, and sync time. These fields are cumulative counters since the last stats reset; record `stats_reset` and uptime to interpret them accurately.

### 6.3. Monitoring WAL

`pg_stat_wal` provides WAL-related counters such as record count, full-page image count, WAL bytes, and write/sync times in supported versions. Example:

```sql
SELECT *
FROM pg_stat_wal;
```

Compare deltas in `wal_bytes`, `wal_fpi`, write/sync counts, and corresponding durations over your measurement interval. If WAL jumps sharply alongside more frequent checkpoints, examine bulk loads, multi-page updates, index maintenance, full-page images, and large write transactions.

### 6.4. Monitoring I/O by Backend

In PostgreSQL versions with `pg_stat_io` (PostgreSQL 16 and later), this view lets you observe I/O broken down by backend type, object, and context. You can distinguish activity from client backends, background writer, checkpointer, and other components depending on the dimensions exposed by your version.

```sql
SELECT *
FROM pg_stat_io;
```

Do not compare raw read/write totals across groups without understanding units, counting semantics, and I/O types. Combine with OS or storage-layer metrics: read/write latency, IOPS, throughput, queue depth, utilization, and write cache flushes.

### 6.5. Sampling Statistics Over Time Intervals

An effective observation workflow:

1. Capture a snapshot of `pg_stat_checkpointer` (or `pg_stat_bgwriter` on older versions), `pg_stat_wal`, and `pg_stat_io` if available.
2. Record p50/p95/p99 latency, throughput, CPU, memory, and storage metrics at the same time.
3. Wait through a representative load window, such as 1–5 minutes; do not reset stats solely to compute deltas.
4. Capture a second snapshot and compute counter differences.
5. Align latency spike timestamps against checkpoint logs, WAL rate, and device I/O.
6. Repeat across multiple cycles to separate recurring correlation from random noise.

Summed wait times across multiple sessions can exceed wall-clock elapsed time. Likewise, cumulative counters do not tell you exactly when a spike occurred without periodic snapshots or timestamped logs.

## 7. Distinguishing Causes of Latency Spikes

Checkpoints are only one hypothesis. Compare signals to pinpoint the real component.

| Symptom | Cause to Investigate | Next Evidence to Gather |
|---|---|---|
| Write latency spikes align with checkpoints; checkpoint write/sync drags out | Checkpoint I/O contending with workload | Checkpoint logs, buffers written, storage write latency, and queue depth |
| Slow commits and rising WAL sync time while checkpoints look normal | Slow WAL flush or slow WAL device | `pg_stat_wal`, WAL device latency, synchronous replication, and commit settings |
| Backends write many buffers while executing queries | Background writer not keeping up or cache churn | `pg_stat_bgwriter`, `pg_stat_io`, buffer allocations, and working set |
| WAL bytes surge, requested checkpoints happen often | Write burst, low `max_wal_size` relative to WAL rate, or FPI growth | WAL delta, checkpoint reason, `wal_fpi`, bulk loads/index maintenance |
| Read latency rises alongside growing write queues | Storage saturated by checkpoint writes or another workload | Per-device read/write latency, queue depth, IOPS, and throughput |
| Latency rises while I/O and checkpoints stay flat | CPU, lock contention, plan regression, network, or application | Wait events, `EXPLAIN`, CPU run queue, connection pool, and tracing |
| Long checkpoint duration without application slowdown | Device has headroom or I/O is well smoothed | Compare p95/p99 and storage utilization; do not tune solely for high duration |

In particular, a long total checkpoint duration is not automatically a problem. It may simply mean writes are spread over a wide interval to minimize workload disruption. Treat it as a bottleneck only when correlated with latency spikes, I/O saturation, or throughput drops.

## 8. Example: Diagnosing a Write Latency Spike

Suppose an order-status update API normally has a p95 latency around 25 ms. Every few minutes, p95 jumps to several hundred milliseconds briefly. CPU barely moves, yet write latency on the data volume climbs and logs show checkpoints writing large numbers of buffers.

### Step 1 — Confirm Time Correlation

Collect metrics along the same timeline:

- API p50/p95/p99 and commit duration.
- Write transactions/second and WAL bytes/second.
- Checkpoint start/complete timestamps, buffers written, write time, and sync time.
- Storage write latency, queue depth, and throughput.
- CPU, memory, and I/O of autovacuum and background tasks.

If latency spikes recur in lockstep with checkpoints and rising write queues, checkpoint I/O is a strong hypothesis. If commit latency climbs while checkpoints are idle, investigate WAL flushing and synchronous replication.

### Step 2 — Identify Why Checkpoints Fire Often

Compare timed checkpoints against WAL-requested checkpoints. If requested checkpoints make up a large share, compare WAL generation rate against `max_wal_size`, checkpoint duration, and WAL retained by archiving or replication slots.

If timed checkpoints dominate yet each carries a large dirty-buffer count, review the checkpoint interval and write load distribution. If WAL spikes abnormally, check bulk updates, index maintenance, full-page images, and batch jobs.

### Step 3 — Choose Controlled Adjustments

Depending on the evidence, you might test:

- Increasing `max_wal_size` to reduce WAL-pressure checkpoints if storage has space and recovery objectives permit.
- Adjusting `checkpoint_timeout` if the timeout cycle is too short while verifying WAL does not keep triggering early checkpoints.
- Setting `checkpoint_completion_target` to pace I/O more evenly.
- Tuning the background writer if backends are forced to write many buffers themselves.
- Moving bulk loads or maintenance outside peak hours, or splitting batches to dampen bursts.
- Reviewing indexes and write SQL to avoid modifying unnecessary pages.

Do not change multiple parameters at once. Pick one change backed by a clear hypothesis, record prior values, and prepare a rollback plan.

### Step 4 — Verify

Re-run the same workload and compare:

- API p95/p99 and commit latency.
- Checkpoint frequency, duration, buffers written, and write/sync times.
- WAL bytes and FPI rate.
- Storage latency, queue depth, and throughput.
- Transaction throughput, CPU, and crash recovery time in an appropriate test.

A change is beneficial when it smooths latency variance without pushing WAL/storage past limits, overly extending recovery, or harming replication/archiving.

## 9. Trade-offs When Tuning Checkpoints

| Adjustment | Potential Benefit | Trade-off / Risk |
|---|---|---|
| Increase `max_wal_size` | Fewer WAL-pressure checkpoints; may reduce repeated FPIs | Retains more WAL, needs more disk; crash recovery may take longer |
| Increase `checkpoint_timeout` | Reduces timeout-driven checkpoints | Can accumulate more dirty pages; does not prevent WAL-pressure checkpoints |
| Increase `checkpoint_completion_target` | Spreads checkpoint writes more evenly | I/O spans nearly the full cycle; does not add storage capacity |
| Tune background writer | Reduces backend dirty-buffer writes | Can raise background I/O or write pages prematurely |
| Split large write batches | Reduces bursts and per-batch resource holds | Increases transaction count or total completion time; requires idempotency |
| Drop unnecessary indexes | Reduces pages and WAL updated during writes | Can slow read queries; requires full workload analysis |
| Enable `wal_compression` | Shrinks FPI/WAL size where effective | Increases CPU; savings depend on data and version |

Checkpoint tuning must fit within capacity and recovery plans. If you expand WAL to reduce checkpoint frequency, verify free disk space, archive throughput, replication slots, standby lag, and acceptable crash recovery time.

## 10. Related Settings and Operational Notes

### 10.1. Viewing Current Settings

```sql
SHOW checkpoint_timeout;
SHOW max_wal_size;
SHOW min_wal_size;
SHOW checkpoint_completion_target;
SHOW full_page_writes;
SHOW wal_compression;
SHOW log_checkpoints;
SHOW fsync;
```

Some parameters require a reload or restart depending on version and configuration. Query `pg_settings` to inspect values, configuration sources, context, and `pending_restart`:

```sql
SELECT
    name,
    setting,
    unit,
    context,
    source,
    pending_restart
FROM pg_settings
WHERE name IN (
    'checkpoint_timeout',
    'max_wal_size',
    'min_wal_size',
    'checkpoint_completion_target',
    'full_page_writes',
    'wal_compression',
    'log_checkpoints',
    'fsync'
)
ORDER BY name;
```

### 10.2. Checking Retained WAL

WAL cannot be recycled even after checkpoints finish if replication slots, archiving, or standbys still need older segments. Check:

- Inactive replication slots or large slot lag.
- Slot `restart_lsn` falling far behind.
- Failing `archive_command` or growing archive backlog.
- Standbys that stopped receiving/applying WAL.
- Continuously growing WAL directory disk usage.

Never manually delete WAL segments from the data directory to free space. Resolve the root cause holding WAL via proper replication/archiving procedures; deleting the wrong segment can break recovery or replication.

### 10.3. Manual CHECKPOINT Operations

The `CHECKPOINT` command forces PostgreSQL to execute a checkpoint immediately. It can be useful in deliberate administrative procedures, but calling it repeatedly during peak hours can trigger heavy extra write bursts, elevating I/O and latency.

Do not use `CHECKPOINT` to "flush cache," arbitrarily clean WAL, or fix slow commits. Let the automatic mechanism manage scheduling unless you have a clear operational reason and have assessed its impact.

## 11. Checkpoint Monitoring and Optimization Workflow

**Step 1 — Establish a baseline.** Record checkpoint/WAL configuration, WAL rate, checkpoint count, write/sync times, storage latency, and write workload p95/p99.

**Step 2 — Enable appropriate observability.** Enable `log_checkpoints` per logging policy; collect statistics views matching your PostgreSQL version. Save periodic snapshots.

**Step 3 — Identify spike patterns.** Separate commit latency, checkpoint I/O, backend writes, autovacuum, bulk loads, archive/replication, and storage saturation.

**Step 4 — Find checkpoint triggers.** Compare timed vs. requested checkpoints, WAL generation rate, `max_wal_size`, `checkpoint_timeout`, and retained WAL volume.

**Step 5 — Locate where writes happen.** Use background writer, checkpointer, and per-backend I/O statistics to see which component writes heavily. Correlate with OS and device metrics.

**Step 6 — Pick a single adjustment.** Adjust one setting or workload schedule based on your verified hypothesis. Record old values, blast radius, rollback criteria, and capacity/recovery needs.

**Step 7 — Run representative load.** Include short transactions, write batches, concurrent reads, autovacuum, and replication if present. Never benchmark only an isolated query.

**Step 8 — Re-measure.** Compare latency, throughput, WAL, checkpoints, buffer writes, storage queues, archive/replication lag, and disk usage.

**Step 9 — Evaluate recoverability.** Confirm RTO/RPO targets, WAL capacity, and recovery time remain acceptable. Longer checkpoint intervals may help throughput while extending recovery.

**Step 10 — Document and monitor long-term.** Save settings, results, alert thresholds, and how to recognize recurring spikes. Re-evaluate after data growth or workload shifts.

## 12. Common Misconceptions

- **"Checkpoints are when transactions commit."** Synchronous commits mainly require WAL flushes; checkpoints are data-page write and recovery milestones.
- **"The checkpointer writes all dirty pages."** The background writer and client backends can also write dirty buffers.
- **"The background writer and checkpointer are the same process."** They serve distinct roles and must be observed separately.
- **"Fewer checkpoints are always better."** Overly sparse checkpoints retain more WAL and lengthen crash recovery.
- **"max_wal_size is a hard cap on WAL."** It is a target threshold triggering checkpoints, not a hard cap; slots and archiving can retain WAL beyond it.
- **"Long checkpoint duration automatically hurts the application."** You must prove correlation with latency or storage saturation.
- **"Increasing checkpoint_completion_target reduces total I/O."** It mainly paces writes; total data to write does not vanish.
- **"Raising work_mem fixes checkpoint spikes."** `work_mem` applies to certain sort/hash operations, not dirty data pages needing checkpoints.
- **"Disabling fsync or full_page_writes is a safe optimization."** These protect durability and recoverability; disabling them risks data loss or corruption after crashes.
- **"Slow commits are always caused by checkpoints."** WAL flushes, the WAL device, synchronous replication, and general I/O load can also slow commits.
- **"Old WAL segments can be deleted manually."** Never manually delete PostgreSQL-managed WAL; fix the replication slot, archiving, or standby holding it.

## 13. Checkpoint and Write Latency Diagnostic Checklist

- [ ] Recorded p50/p95/p99, throughput, and spike timestamps.
- [ ] Separated commit latency from checkpoint duration.
- [ ] Collected checkpoint logs: reason, buffers written, write time, and sync time.
- [ ] Compared timeout checkpoints against WAL-pressure checkpoints.
- [ ] Measured WAL bytes, full-page images, and WAL write/sync over time intervals.
- [ ] Inspected checkpointer, background writer, and backend write activity.
- [ ] Correlated PostgreSQL I/O with storage latency, IOPS, throughput, and queue depth.
- [ ] Checked overlapping autovacuum, bulk loads, index maintenance, backups, and replication.
- [ ] Checked for WAL retained by replication slots or archiving.
- [ ] Evaluated WAL disk capacity and crash recovery time before increasing checkpoint intervals/sizes.
- [ ] Changed one factor at a time in a controlled manner with a rollback plan.
- [ ] Benchmarked mixed read/write load and verified stabilized latency after changes.

## Conclusion

Checkpoints allow PostgreSQL to flush dirty data pages and establish recovery milestones, while WAL ensures committed changes can be replayed. The checkpointer, background writer, backends, and WAL writer handle distinct parts of the write path. When checkpoints run too often or dump bursts onto busy storage, I/O contention can trigger latency spikes—though slow commits can also stem from WAL flushes or synchronous replication.

Use checkpoint logs, checkpointer/background writer statistics, WAL metrics, and storage metrics to identify the component driving spikes. Adjust `max_wal_size`, `checkpoint_timeout`, `checkpoint_completion_target`, or background writes only after isolating the cause and accounting for WAL disk usage, archiving, replication, and recovery time. Results count as a success only when latency and throughput stabilize under representative load while durability and recoverability requirements remain satisfied.
