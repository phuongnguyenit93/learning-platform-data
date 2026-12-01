# Setting Resource Budgets and Scheduling Maintenance Jobs

## Learning Objectives

After this lesson, you can:

- Classify data maintenance tasks by goal, priority, and consumed resources.
- Budget CPU, memory, I/O, logs, temp space, connections, and lock durations for maintenance tasks.
- Select execution windows based on real workloads, SLAs, and conflicts with backups, ETL, business batches, or checkpoints.
- Throttle jobs using concurrency limits, batch sizes, rate limits, pause/resume, and stop thresholds.
- Design tailored maintenance schedules for PostgreSQL, MySQL/InnoDB, and SQL Server reflecting each DBMS's mechanics.
- Measure impact before, during, and after maintenance to confirm the system still meets performance targets.

## 1. Data Maintenance Is Part of Performance Operations

In the **Data Maintenance** chapter, this lesson focuses on setting resource budgets and scheduling maintenance work. Within the scope of `DATABASE_PERFORMANCE`, maintenance sustains long-term performance through updating statistics, cleaning up deleted data, addressing fragmentation, rebuilding indexes, managing partitions, checking integrity, and running backups.

These tasks require CPU, RAM, I/O, transaction logs/WAL, temp space, and sometimes locks or metadata locks. Run at the wrong time or without consumption limits, they compete with business queries, raise p95/p99, cause lock waits, slow commits, or push storage to its ceiling.

The goal is not finishing every task as fast as possible. The goal is keeping data and index states healthy within resource budgets while the system continues serving its primary workload.

## 2. Common Maintenance Tasks

| Task | Purpose | Typically Consumed Resources |
|---|---|---|
| Updating statistics | Help the optimizer estimate cardinality and choose suitable execution plans | CPU, sample data reads, I/O, metadata |
| Vacuum/purge/cleanup | Reclaim or reuse space from deleted versions/rows | CPU, data page reads/writes, WAL/redo, background I/O |
| Rebuild/reorganize index | Restore index structure, fix page splits or fragmentation | CPU, RAM, reads/writes, logs, temp space, and locks |
| Deleting expired data | Enforce storage footprint and retention policies | Logs/WAL, I/O, locks, replication bandwidth |
| Partition attach/detach/drop | Manage data lifecycles by range or group | Metadata locks, catalogs, indexes, and storage metadata |
| Backup/restore validation | Safeguard recoverability | Data reads, backup writes, network, and compression/encryption CPU |
| Integrity checks | Detect structural or data errors | Heavy page reads, CPU, and I/O |
| Data reload or sync | Load fresh data into tables/staging | CPU, logs, index maintenance, I/O, and network |

Not every task needs a fixed manual schedule. Some work runs automatically inside the DBMS, such as autovacuum, purging, or checkpoints; DBAs should monitor backlogs and tune thresholds rather than adding redundant manual jobs.

## 3. Why Must You Set a Resource Budget?

A server may have spare CPU while storage is saturated. A task may use little I/O while consuming heavy RAM and forcing query sorts/hashes to spill. An index rebuild might finish fast while generating massive logs that leave replicas lagging. Therefore, maintenance budgets must consider multiple resources simultaneously.

Limits to examine:

- **CPU:** average and peak usage, CPU quotas/throttling, parallel workers, and CPU left for business queries.
- **Memory:** buffer pool, query workspace, maintenance memory, sessions, kernel, and headroom to avoid OOM or memory pressure.
- **I/O:** IOPS, throughput, latency, and queue depth separately for data, logs, temp, and backups.
- **Transaction log/WAL/redo:** log generation rate, free space, log backups, and replica apply capacity.
- **Temp space:** sort files, worktables, index builds, and intermediate data.
- **Locks/concurrency:** rows or ranges locked, lock hold duration, and risk of blocking online transactions.
- **Network:** bandwidth for backups, replication, cross-zone traffic, or data sync.
- **Connections/workers:** available sessions, background workers, job slots, and thread pools.

Budgets should be set per resource. Never rely on a single CPU cap to declare a maintenance job safe.

## 4. Deriving Budgets From Business Workloads

Before allocating resources to maintenance, measure primary workload demand during key time windows and load scenarios.

A practical budgeting method:

1. Measure CPU, memory, IOPS, throughput, log generation, and network during normal peak hours.
2. Record p95/p99 latency, throughput, and wait events for critical queries.
3. Define headroom reserved for bursts, failovers, background tasks, and data fluctuations.
4. Calculate remaining resources available for maintenance.
5. Set per-job limits and total concurrent job caps.
6. Dry-run under representative load, then adjust budgets from observed metrics.

Remaining budget per resource can be expressed as:

```text
Maintenance budget
  = actual capacity
  - foreground demand at target load
  - operational and safety headroom
```

Illustrative example: if a volume sustains 8,000 IOPS, business workloads need 5,000 IOPS at peak, and 1,000 IOPS are reserved as headroom, the theoretical budget left for maintenance is roughly 2,000 IOPS. This is only an initial budgeting model; also factor in latency, I/O type, queue depth, and separate log/data limits.

Do not take low average utilization and hand all remaining capacity to maintenance. Workloads have short peaks, bursts, and latency sensitivities. Headroom must derive from SLOs and empirical data.

## 5. CPU and Parallelism Budgets

Index rebuilds, integrity checks, compression, sorting, and some statistics operations can be CPU-intensive. Parallelism speeds completion while increasing contention with business queries.

When budgeting CPU, inspect:

- Physical cores/vCPUs allocated to the database.
- CPU quotas or throttling if running inside containers.
- Baseline CPU from query workloads, replication, backups, and agents.
- How many maintenance workers may run concurrently.
- Per-job parallelism caps.

Avoid running multiple highly parallel index rebuilds simultaneously on the same database without checking total worker count. For instance, four jobs each spawning up to four workers can demand up to 16 workers, before counting queries and background tasks.

Capping parallelism trims CPU spikes at the cost of longer runtimes. Pick levels where total system throughput and business p95/p99 remain within targets.

## 6. Memory Budgets

Maintenance tasks allocate memory for sorting, hashing, index builds, integrity checks, or internal buffers. When multiple jobs run together, total memory demand can far exceed any single job.

Budgets must account for:

- Shared database memory such as buffer pools/`shared_buffers`.
- Per-session or per-worker private memory.
- Maintenance memory per operation.
- Query memory grants for business workloads.
- Filesystem cache, kernel, agents, and sidecars.
- Headroom for peaks and failover events.

Do not raise maintenance memory simply because one index build runs slowly. If increasing per-job memory, multiply by max concurrent jobs and verify allocation limits across the full process/container.

When memory pressure climbs, consider reducing concurrent jobs, lowering parallelism, or splitting work into batches before raising memory limits. If tasks may spill to temp, check temp I/O and free capacity too.

## 7. I/O, Log, and Temp Space Budgets

I/O is often the primary bottleneck for maintenance. Index rebuilds read old structures, sort keys, and write new structures. Backups read many data pages and write to storage/network. Cleanups read and update pages. These tasks contend on the same storage devices as business queries.

Separate by I/O type:

- **Data I/O:** reading and writing tables, indexes, and partitions.
- **Log I/O:** writing WAL/redo/transaction logs and log backups.
- **Temp I/O:** sorts, hashes, worktables, and intermediate files.
- **Backup I/O:** reading data and writing to backup targets.
- **Replication I/O:** shipping logs or changes to replicas.

Set limits on both IOPS and MiB/s. Small-I/O workloads can saturate IOPS before bandwidth; sequential backups can saturate throughput first.

Never let jobs exhaust log or temp space. A maintenance job can spike transaction log growth; if log backups or replicas fall behind, log space can fill to the point of halting writes.

## 8. Lock Budgets and Impact on Online Queries

Runtime is not the only metric that matters. A 10-minute job holding a metadata lock that blocks DDL or other queries can be far more dangerous than a low-impact one-hour job.

Evaluate:

- Lock modes and lock scope.
- Whether concurrent reads/writes are allowed during execution.
- Whether schema/metadata locks are needed at start or finish.
- Whether a transaction holds locks across the entire job.
- Whether work can be split into batched commits.
- Risks of lock escalation or blocking chains.

Online index operations reduce read/write blocking without being completely lock-free. Start/end phases still require metadata locks; version, edition, and index type govern online capabilities.

Before running, define stop conditions if lock waits or blocking cross thresholds. Never wait for user-facing errors before halting a job.

## 9. Scheduling Around Workloads

Off-peak hours are one factor, but insufficient alone for picking a maintenance window. Account for business cycles and competing tasks:

- Payment batches, reconciliations, payroll, or end-of-period closes.
- ETL, data warehouse loads, and data synchronization.
- Full backups, log backups, and snapshots.
- Replication catch-up or failover drills.
- Checkpoints, vacuums, purges, and automated cleanups.
- Scheduled reports or end-of-day queries.
- Traffic peaks across customer timezones.

A good maintenance window combines low workload demand, coordination around other heavy tasks, adequate on-call staffing, and buffer time for recovery if jobs overrun.

### Use Explicit Timezones in Schedules

Schedule deliberately with clear timezones. For multi-region systems, find off-peak windows from actual traffic curves rather than assuming operations teams' local nighttime.

For regions observing daylight saving time, local schedules shift seasonally. Store operational schedules in UTC or document explicit timezones and transition rules. Avoid double-running or skipping jobs across clock shifts.

### Do Not Stack Every Task Into One Window

If backups, index rebuilds, integrity checks, and purges all kick off at 02:00, they create massive I/O, CPU, and log spikes. Stagger schedules:

1. Run backups or snapshots per design.
2. Check logs/replicas and confirm backup I/O spikes have subsided.
3. Run I/O-heavy maintenance tasks.
4. Run lighter checks or less contentious reports.

Exact sequencing depends on backup, recovery, and product requirements. Some systems require a backup after index rebuilds; some snapshot backups can overlap safely. Verify recovery and retention requirements.

## 10. Classifying Priority and Urgency

Not every maintenance job carries equal priority. Classify them into tiers:

| Level | Examples | Handling |
|---|---|---|
| Urgent | Transaction log nearly full, autovacuum lagging toward XID wraparound risk, storage nearly exhausted | Execute runbook immediately with close monitoring and risk bounds |
| High | Stale statistics causing plan regressions, index/partition growth impacting SLOs | Schedule into an early window, prioritized by query impact |
| Periodic | Routine analyze, normal vacuum/purge, backups, integrity checks | Schedule with resource caps |
| Optional optimization | Index rebuilds with proven fragmentation or page bloat impact | Run only when measurable benefit exists and budget allows |

Never use a standalone fragmentation percentage to justify a rebuild. For many workloads, fragmentation has negligible effect; rebuilding may impose greater log, I/O, and lock costs than benefits.

## 11. Throttling Maintenance With Rate Limits and Concurrency Caps

Rate limits control how fast a task consumes resources. Concurrency limits control how many jobs or workers run simultaneously.

Throttling methods:

- Cap concurrent maintenance jobs.
- Cap parallel workers per job.
- Split work into batches by key range or partition.
- Insert pauses between batches if foreground latency rises.
- Tune I/O priority or cost-based throttling where supported by the DBMS.
- Use queues to serialize jobs contending for the same resource.

### Adaptive Throttling

Instead of a fixed rate, schedulers can adapt based on live metrics:

```text
If p95 latency < target and I/O queue is low:
    gradually increase maintenance rate

If p95 latency breaches threshold or log/IO queue grows:
    reduce rate or pause job

If OOM occurs, logs near full, or replica lag exceeds limit:
    abort job per runbook and alert
```

Thresholds must derive from baselines and SLOs. Apply hysteresis or confirmation windows so jobs do not thrash between pause and resume on brief fluctuations.

## 12. Splitting Work and Resumability

Large tasks should be split by partition, key range, or row batches whenever semantics permit. Batching bounds transaction size, lock duration, log bursts, and rollback overhead.

Example of batch-purging old data:

```sql
DELETE FROM audit_events
WHERE event_id IN (
    SELECT event_id
    FROM audit_events
    WHERE created_at < :retention_cutoff
    ORDER BY event_id
    LIMIT 5000
);
```

This illustrates syntax close to PostgreSQL/MySQL; `LIMIT` inside subqueries and row-locking mechanics vary across DBMSs. Ensure an index supports the predicate and batch ordering. In PostgreSQL, you can use a CTE with `DELETE ... USING`; in SQL Server, use `DELETE TOP (...)` ordered via a CTE.

The application or scheduler loops over batches, commits each group, and records a progress checkpoint. If business rules demand whole-operation atomicity, never split commits arbitrarily; retain transaction boundaries or design a recoverable state-transition workflow.

### Idempotency and Resume

Jobs can stop due to deployments, timeouts, failovers, or budget exhaustion. Design for safe reruns:

- Define batch scope using stable keys.
- Write checkpoints after batches commit successfully.
- Mark batches complete only after database changes commit.
- Use idempotent filter conditions so reruns never corrupt data.
- Detect active batches so two workers never process the same range.
- Log job ID, cutoff time, partition, and rows processed.

Avoid large `OFFSET` values when resuming multi-million-row purges if stable-key keysets can be used; large `OFFSET` scans and discards rows unnecessarily.

## 13. PostgreSQL: Vacuum, Analyze, and Index Maintenance

PostgreSQL uses MVCC; `UPDATE`/`DELETE` creates new row versions or marks old versions obsolete. `VACUUM` reclaims/reuses space and prevents transaction ID wraparound. `ANALYZE` updates optimizer statistics.

Example maintaining a table:

```sql
VACUUM (ANALYZE) orders;
```

Regular `VACUUM` runs concurrently with most reads and writes, yet still consumes I/O and CPU. Operations like `VACUUM FULL` acquire strong locks and rewrite the table; never treat them as equivalent to regular `VACUUM`.

### Monitoring Autovacuum

Metrics to watch:

- Dead tuples and growth rate.
- Latest vacuum/analyze timestamps.
- Running autovacuum workers and backlogs.
- Transaction ID age and wraparound alerts.
- I/O, vacuum cost delay, and completion times.

Autovacuum is vital background maintenance. Disabling autovacuum to spare I/O leads to bloat or wraparound hazards. When autovacuum lags, inspect tables with heavy updates/deletes, trigger thresholds, worker capacity, and I/O budgets.

Parameters such as `autovacuum_vacuum_threshold`, `autovacuum_vacuum_scale_factor`, `autovacuum_analyze_threshold`, `autovacuum_analyze_scale_factor`, `autovacuum_max_workers`, `autovacuum_vacuum_cost_limit`, and `autovacuum_vacuum_cost_delay` can be tuned to workloads. Never raise worker counts or cost limits without checking total I/O capacity.

### Bounded VACUUM Tuning

`vacuum_cost_delay` and `vacuum_cost_limit` throttle vacuum work using a cost model. Proper settings curb I/O contention, whereas overly tight limits prevent vacuum from keeping up with dead tuple generation.

For index builds/rebuilds, PostgreSQL provides `maintenance_work_mem` and `max_parallel_maintenance_workers` to bound resources for certain maintenance operations. Raising them can speed index builds while requiring careful accounting for concurrent memory and CPU.

`CREATE INDEX CONCURRENTLY` reduces write blocking compared to regular index creation in most scenarios, though it involves more work and duration, has specific restrictions, and cannot run inside a transaction block. Monitor progress and clean up `INVALID` indexes if a build fails.

Example:

```sql
CREATE INDEX CONCURRENTLY ix_orders_created_at
    ON orders (created_at);
```

Do not run `REINDEX` or `VACUUM FULL` in bulk on a fixed schedule without evidence of bloat or operational need. These operations can acquire strong locks, require extra temporary space, and drive heavy I/O.

## 14. MySQL/InnoDB: Purge, Analyze, and Optimize

InnoDB uses MVCC and undo logs to support transactions. Purge threads remove obsolete undo versions once no transaction needs them. Long transactions pin old read views, blocking purge progress and driving up history list length.

What to monitor:

- History list length and purge throughput.
- Long-running and long-idle open transactions.
- Buffer pool dirty pages and flushing.
- Redo log checkpoint age or redo pressure.
- I/O capacity and file I/O latency.

`ANALYZE TABLE` refreshes optimizer statistics; schedule it after significant data changes or when plans show estimation errors. `OPTIMIZE TABLE` on InnoDB generally performs a table rebuild to reorganize data and refresh statistics, though exact mechanics, online support, and locking depend on version, engine, and table structure.

Example:

```sql
ANALYZE TABLE orders;

OPTIMIZE TABLE orders;
```

Do not run `OPTIMIZE TABLE` periodically on all tables without confirming a genuine reclaim/rebuild need. It can read/write huge volumes, consume extra disk space, and acquire metadata locks during certain phases.

### InnoDB I/O Throttling

`innodb_io_capacity` and `innodb_io_capacity_max` govern background I/O work InnoDB allocates to tasks like flushing and change buffer merging. Values must match actual storage capabilities; setting them too high swells storage queues, while setting them too low lets dirty pages or backlogs accumulate.

Do not treat I/O capacity parameters as hard caps across all queries. They form part of InnoDB's background I/O pacing; continue monitoring volume IOPS, latency, and foreground workloads.

## 15. SQL Server: Statistics, Index Maintenance, and MAXDOP

SQL Server updates statistics automatically, though large workloads or sharp distribution shifts may justify proactive policy-based updates.

Example:

```sql
UPDATE STATISTICS dbo.Orders;
```

Index maintenance can use `REORGANIZE` or `REBUILD` depending on condition and requirements:

```sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders REORGANIZE;

ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
REBUILD WITH (ONLINE = ON, MAXDOP = 2);
```

`REORGANIZE` is generally online and less intrusive, though it can take longer. `REBUILD` recreates the index structure, consuming CPU, I/O, logs, and potentially extra disk space; `ONLINE = ON` depends on version, edition, index type, and specific restrictions.

`MAXDOP` bounds parallelism for the operation. Select it based on CPU budget and concurrent workloads rather than applying one high value across every database.

For supported online index operations, configure `WAIT_AT_LOW_PRIORITY` to limit lock-wait disruption. Exact syntax and capabilities depend on SQL Server version; general example:

```sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
REBUILD WITH (
    ONLINE = ON (
        WAIT_AT_LOW_PRIORITY (
            MAX_DURATION = 5 MINUTES,
            ABORT_AFTER_WAIT = SELF
        )
    ),
    MAXDOP = 2
);
```

Select `ABORT_AFTER_WAIT` policy based on workload and job priorities. Never use `BLOCKERS` or wait indefinitely without a clear runbook and accountable owner.

## 16. Backups and Integrity Checks Also Require Budgets

Backups read huge numbers of data pages and write to storage or network targets. Running alongside index rebuilds or heavy ETL creates bandwidth contention.

To schedule backups:

- Define RPO/RTO and required backup types.
- Measure database read throughput and backup target write throughput.
- Choose compression/encryption fitting the CPU budget.
- Monitor backup duration, bytes transferred, errors, and query latency impact.
- Check whether full, differential/incremental, and log backups overlap.
- Run periodic test restores; a successful backup job does not prove recoverability.

Integrity checks read many pages and can generate heavy I/O. Schedule them separately, cap concurrency, and monitor latency. If structural errors appear, follow DBMS recovery runbooks; never run automatic repair options that risk data loss.

## 17. Managing Schedules and Job Dependencies

A maintenance schedule must document each job, start conditions, budgets, dependencies, timeouts, and recovery steps.

| Job | Start Condition | Conflicts to Avoid | Completion Criteria |
|---|---|---|---|
| Analyze/statistics | After large loads or when statistics go stale | Avoid overlapping duplicate runs on the same table | Statistics refreshed, plans verified |
| Vacuum/purge | Backlog or threshold crossed | Long transactions, backup I/O, batch deletes | Dead tuple/history backlog reduced |
| Index rebuild | Proven fragmentation/bloat or structural change | Peak traffic, log backups, replica apply, temp space | Index valid, query plans and latency verified |
| Retention/purge | Policy retention cutoff reached | Reports, archiving, foreign-key cascades | Correct rows/partitions removed and logs stable |
| Backup | Per RPO and recovery schedule | Rebuilds, integrity scans, heavy ETL | Backup complete and restore test verified |
| Integrity check | Scheduled cadence or after anomalies | Peak I/O, backups, storage maintenance | Results logged and handled per runbook |

Job schedulers should support:

- Dependencies so downstream jobs wait until upstream jobs succeed.
- Mutexes or logical locks preventing duplicate runs of the same job.
- Maximum runtimes and cancellation policies.
- Bounded retries for transient errors.
- Persisting states, checkpoints, and outcomes.
- Alerts when jobs miss windows or backlogs cross thresholds.

## 18. Using Dynamic Maintenance Windows

Fixed maintenance windows are easy to manage but can grow mismatched as traffic shifts. Dynamic maintenance windows allow jobs to run only while resource conditions hold.

Example conditions:

- CPU utilization and CPU pressure remain below thresholds over a sustained interval.
- Storage p95 latency stays below threshold with queue depth headroom.
- Foreground p95/p99 stays within SLO.
- No backups or heavy ETL are active.
- Replica lag stays below limits.
- Transaction log and temp space have ample headroom.

When any condition breaks, the scheduler throttles down or pauses the job. Some database operations cannot safely pause/resume at arbitrary points; verify engine behavior before enabling automated control.

Avoid letting jobs thrash by repeatedly starting and aborting mid-run. Require a stabilization window before starting, hysteresis, and caps on pause cycles to avoid wasted overhead.

## 19. Monitoring Before, During, and After Maintenance

### Before Running

- Record baseline CPU, memory, I/O, logs, temp space, connections, and replication.
- Save p50/p95/p99 and throughput for critical queries.
- Check data/log/temp free space and latest backups.
- Check blockers, long transactions, and other active jobs.
- Confirm privileges, timeouts, online modes, and rollback/recovery plans.

### During Execution

- Track progress, rows/pages processed, and estimated remaining time.
- Monitor CPU, memory, IOPS, throughput, latency, and queue depth.
- Monitor lock waits, blocking chains, deadlocks, and connection waits.
- Monitor log growth, WAL/redo backlogs, temp usage, and replica lag.
- Compare foreground p95/p99 against baseline.
- Throttle, pause, or stop if defined thresholds trigger.

### After Completion

- Confirm the job finished cleanly with no leftover intermediate state.
- Check statistics, index validity, and execution plans of critical queries.
- Confirm vacuum/purge/checkpoint backlogs and replicas returned to normal.
- Inspect log/temp/data capacity and verify temporary files were freed per engine rules.
- Compare p95/p99, throughput, logical reads, and I/O against baseline.
- Record results, settings, duration, and lessons learned for future runs.

## 20. Example: Planning Maintenance for a Large Orders Table

Suppose `orders` grows steadily every day, online queries mainly target recent orders, and month-end reports scan historical data. Required tasks include analyze, vacuum/purge, index maintenance, backups, and retention.

A sample plan:

| Timing | Task | Budget / Condition |
|---|---|---|
| After bulk loads | Analyze table and related indexes | Low-to-moderate CPU, I/O cap, check plans post-update |
| Continuously during day | Background autovacuum/purge | Watch backlogs, engine cost/I/O limits |
| Low-traffic window | Rebuild/reorganize indexes with evidence | One large job per storage group, cap parallelism and log growth |
| Once logs/replicas stabilize | Backups per RPO | Cap network and storage bandwidth, monitor backup duration |
| At retention cutoff | Detach/drop old partitions or batch purge | Check archives, FKs, metadata locks, and restore policy |
| Weekly/monthly | Integrity checks | Stagger away from backups and heavy ETL, watch I/O |

Do not treat this schedule as a mandatory sequence for every platform. If backups must reflect freshly rebuilt indexes or retention requires archiving first, adjust dependencies per recovery and compliance policies.

### Illustrative Stop Thresholds

Suppose SLOs require API p95 under 200 ms and storage write latency p95 under 10 ms. Experimental rules might be:

- Lower maintenance rate if API p95 exceeds 180 ms for 3 consecutive windows.
- Pause job if API p95 stays above 200 ms or lock waits cross thresholds.
- Stop and alert if log headroom drops below safe minimums or replica lag breaches operational limits.
- Resume scaling up only after metrics stabilize below recovery thresholds for a confirmation period.

These numbers are examples only. Production thresholds must come from your organization's SLOs, baselines, capacity, and incident procedures.

## 21. Evaluating Post-Maintenance Benefits and Costs

A completed job does not guarantee improved performance. Measure outcomes against original goals:

| Goal | Required Evidence |
|---|---|
| Better statistics | Estimated rows closer to actual rows, stabler plans, lower latency/reads |
| Vacuum/purge keeping up | Shrinking dead tuple or history backlogs, space reused, safe transaction age |
| Index maintenance | Valid indexes, improved page/fragmentation metrics, lower query reads/latency |
| Retention | Out-of-window data archived/deleted properly, storage and logs back to normal |
| Backups | Backups finished within time/bandwidth budget, restore test passed |
| Integrity checks | Clean result or findings addressed per runbook |

Never compare just a single query. Evaluate the overall workload to confirm the job did not accelerate one report while slowing writes or other queries.

## 22. Common Mistakes

- **Running all jobs in the exact same off-peak slot.** Backups, rebuilds, and integrity scans compound I/O.
- **Allocating 100% of headroom to maintenance.** Systems need reserves for bursts, failovers, and spikes.
- **Capping only CPU.** Jobs can still saturate IOPS, logs, temp space, or network.
- **Running multiple index rebuilds in parallel.** Combined CPU, memory, logs, and temp exceed budgets.
- **Rebuilding indexes on schedule without evidence.** Write and lock costs can outweigh benefits.
- **Disabling autovacuum or purging to reduce I/O.** Backlogs grow, causing bloat or severe operational hazards.
- **Raising maintenance memory without counting concurrency.** Multiple jobs can exhaust RAM.
- **Deleting expired data in one gigantic transaction.** Logs, locks, and rollback costs explode.
- **Lacking progress checkpoints.** Interrupted jobs are hard to resume or risk duplicate processing.
- **Ignoring replica lag.** The primary finishes while replicas fall dangerously behind.
- **Skipping before-and-after measurements.** You cannot tell whether maintenance solved a problem or just burned resources.
- **Assuming online means lock-free.** Online operations still require metadata locks and have version-specific limits.

## 23. Pre-Scheduling Maintenance Checklist

- [ ] Defined goals and required evidence for each job.
- [ ] Measured business workload baselines at peak and in planned windows.
- [ ] Set individual budgets for CPU, memory, IOPS, throughput, logs, temp, and network.
- [ ] Reserved headroom for bursts, failovers, and background tasks.
- [ ] Identified lock modes, blocking risks, and online feasibility.
- [ ] Confirmed jobs do not clash with backups, ETL, batches, or heavy checkpoints.
- [ ] Defined dependencies, concurrency limits, parallelism caps, and maximum runtimes.
- [ ] Configured appropriate rate limits, pause/resume, or batch sizes.
- [ ] Implemented checkpoints, idempotency, and retry/resume rules.
- [ ] Defined SLO-based alert, pause, and stop thresholds.
- [ ] Verified sufficient log, temp, and storage free space.
- [ ] Accounted for replication lag and backup/restore policies.
- [ ] Established before-during-after metrics and an owner to monitor them.
- [ ] Planned outcome verification and schedule updates after measurement.

## Conclusion

Setting resource budgets and scheduling maintenance are essential parts of long-term performance optimization. Evaluate every job across CPU, memory, data/log/temp I/O, network, locks, connections, and replica impact. Derive budgets from workloads and SLOs, preserve headroom, avoid stacking backups, rebuilds, purges, and integrity checks simultaneously, and throttle via concurrency caps, batching, rate limits, and pause/stop triggers. PostgreSQL, MySQL/InnoDB, and SQL Server differ in vacuum, purge, statistics, and index maintenance mechanics; choose the right tools and respect version-specific online limits. Finally, measure before, during, and after to verify backlogs shrink and plans and latencies improve while business workloads remain within target.
