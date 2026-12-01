# VACUUM, Autovacuum, and the Impact of Long-Running Transactions in PostgreSQL

PostgreSQL uses MVCC (Multi-Version Concurrency Control) to allow multiple transactions to read and write data concurrently. When a row is `UPDATE`d or `DELETE`d, PostgreSQL typically retains the old row version for a period so transactions holding an appropriate snapshot still see consistent data. Versions that are no longer needed are called dead tuples. If left uncollected, they bloat tables and indexes, increase I/O, reduce cache efficiency, and force queries to read more pages.

`VACUUM` is the mechanism for reclaiming reusable space and managing the transaction ID lifecycle. Autovacuum automatically triggers `VACUUM` and `ANALYZE` according to configured thresholds. Long-running transactions, old snapshots, replication slots, or standby feedback can prevent `VACUUM` from removing certain row versions, causing dead tuples to accumulate even while autovacuum is running.

In the **Data Maintenance** chapter of the **DATABASE_PERFORMANCE** module, this lesson guides you in understanding `VACUUM` and autovacuum, identifying the impact of long-running transactions, and resolving cases where vacuum falls behind. The **DATABASE_PERFORMANCE** module trains a database performance optimization methodology based on workload measurement, execution plans, statistics, and data access mechanisms; its content covers index design, SQL tuning, identifying transaction contention, I/O and memory bottlenecks, and post-tuning verification. Therefore, data maintenance should be evaluated using dead tuple metrics, transaction ID age, temp and I/O usage, query plans, and concurrent load.

## 1. How Does MVCC Create Row Versions?

PostgreSQL does not overwrite every row in place on `UPDATE`. Each row stores transaction ID metadata indicating when a version was created and invalidated. When a transaction updates a row, PostgreSQL normally creates a new version; the old version physically remains until no snapshot can possibly need to read it.

For example, a row with `quantity = 10` is updated to `quantity = 8`:

1. Transaction A reads the old version under its snapshot.
2. Transaction B updates the row and creates a new version with `quantity = 8`.
3. Transaction B commits.
4. Transaction A may still need to see the `quantity = 10` version if A's snapshot began before the change.
5. Once every snapshot that could see the old version has ended, the old version becomes eligible for `VACUUM` reclamation.

`DELETE` also marks the row version as logically deleted. The row does not necessarily disappear immediately from the data file; it can only be physically removed once no transaction needs to see it.

This mechanism reduces reader/writer blocking, at the cost of maintenance work. Tables with high `UPDATE`/`DELETE` rates frequently generate many old versions. If `VACUUM` cannot reclaim them fast enough, the number of pages read increases even when the active logical row count stays constant.

## 2. Dead Tuples, Bloat, and Reusable Space

A dead tuple is a row version no longer needed by any valid snapshot. Bloat is excess space caused by old versions, data distribution, index updates, and other storage factors that make a table or index larger than necessary.

Distinguish between:

- **Dead tuples:** old row versions eligible for `VACUUM` processing once past the snapshot horizon.
- **Free space:** empty space within pages that PostgreSQL can reuse for future `INSERT`/`UPDATE` operations.
- **Bloat:** excess storage overhead that increases footprint and pages needing to be read.
- **File size:** size of the file on the filesystem, not equivalent to the bytes holding live rows.

Regular `VACUUM` marks reclaimed space for PostgreSQL to reuse. It does not usually shrink the table file on the filesystem. Under certain conditions, `VACUUM` can truncate empty pages at the end of a relation, though you should not rely on that to shrink the whole file.

If a large amount of space must be returned to the operating system, a rewrite operation such as `VACUUM FULL` or an appropriate restructuring tool may be required. These operations incur I/O cost, require temporary disk space, and can hold longer access locks.

## 3. What Does VACUUM Do?

Regular `VACUUM` performs several related tasks:

- Finds and removes row versions no longer needed according to the snapshot horizon.
- Marks free space in the heap as reusable.
- Cleans up index entries pointing to dead row versions when conditions permit.
- Updates the visibility map to support index-only scans.
- Freezes sufficiently old transaction IDs per policy to prevent wraparound.
- Updates related maintenance metadata.

`VACUUM` does not replace `ANALYZE`. `ANALYZE` collects data distribution statistics so the optimizer can estimate cardinality and select query plans. `VACUUM` and `ANALYZE` serve different purposes, though they can be run together using the `ANALYZE` option.

Example:

~~~sql
VACUUM (VERBOSE, ANALYZE) public.orders;
~~~

This command runs `VACUUM` and gathers table statistics. `VACUUM` is a maintenance command that must run outside a normal transaction block; do not place it inside an application-opened transaction expecting it to execute like standard DML.

## 4. Regular VACUUM vs. VACUUM FULL

| Characteristic | Regular VACUUM | VACUUM FULL |
|---|---|---|
| Goal | Reclaim dead tuples and enable space reuse | Rewrite table to compact the file |
| Filesystem size | Usually unchanged, aside from possible tail truncation | Can drop significantly after rewrite |
| Locking | Allows normal reads/writes to continue with compatible lock modes | Requires an `ACCESS EXCLUSIVE` lock on the table |
| Temporary space | Usually lower, depending on operation | Needs extra space for the rewritten copy |
| Operational impact | Can run periodically and concurrently with workloads | Can block access and generate heavy I/O |

Do not use `VACUUM FULL` as a routine operation to replace autovacuum. It can disrupt workloads, requires sufficient disk space for the rewritten copy, and holds a strong lock for its duration.

If bloat grows severe enough to require a rewrite, schedule a maintenance window or use a suitable online tool, estimate space needs, monitor replica lag, and prepare an operational/rollback plan. External restructuring tools have their own privilege, version, and locking requirements; test them first in a similar environment.

## 5. How Does Autovacuum Work?

Autovacuum is a background subsystem consisting of a launcher and workers. The launcher checks databases periodically, identifies tables needing `VACUUM` or `ANALYZE`, and spawns workers within configured limits.

Autovacuum can automatically:

- `VACUUM` tables with enough dead tuples or new rows exceeding thresholds.
- `ANALYZE` tables when data modifications exceed statistics thresholds.
- Freeze old transaction IDs to protect the system against transaction ID wraparound.
- Process individual tables based on statistics and global or per-table settings.

Autovacuum does not run continuously on every table. It uses thresholds to avoid scanning unneeded tables too often. A rarely modified table may go a long time without vacuuming; a table with heavy `UPDATE`/`DELETE` activity needs more frequent vacuuming.

The fact that autovacuum runs does not guarantee it can clean up every dead tuple. If an old snapshot persists, `VACUUM` must retain versions that could still be visible. If workers are insufficient, vacuum runs take too long, or the table generates dead data faster than cleanup, dead tuples can still accumulate.

## 6. VACUUM and ANALYZE Trigger Thresholds

For `UPDATE`/`DELETE`, the `VACUUM` threshold is generally calculated with the formula:

~~~text
vacuum_threshold =
    autovacuum_vacuum_threshold
    + autovacuum_vacuum_scale_factor * reltuples
~~~

Where:

- `autovacuum_vacuum_threshold` is the absolute threshold.
- `autovacuum_vacuum_scale_factor` is the fraction of the estimated table size.
- `reltuples` is the estimated row count in relation statistics.

The `ANALYZE` threshold typically takes the form:

~~~text
analyze_threshold =
    autovacuum_analyze_threshold
    + autovacuum_analyze_scale_factor * reltuples
~~~

PostgreSQL versions also include an `INSERT`-based `VACUUM` threshold to maintain tables with heavy inserts and few `UPDATE`/`DELETE`s. Parameter names and behavior should be checked against your running version.

Illustrative example: a 100-million-row table with a vacuum scale factor of 0.2 may require roughly 20 million dead tuples plus the absolute threshold before qualifying under normal rules. On large tables, default ratios can cause autovacuum to trigger too late for operational goals.

Custom storage parameters can be set for tables with special workloads:

~~~sql
ALTER TABLE public.orders SET (
    autovacuum_vacuum_scale_factor = 0.02,
    autovacuum_vacuum_threshold = 5000,
    autovacuum_analyze_scale_factor = 0.01,
    autovacuum_analyze_threshold = 2000
);
~~~

These values are only examples illustrating how to lower thresholds. Do not copy them directly into production. Base values on modification rates, table size, vacuum duration, I/O capacity, and concurrency levels.

## 7. Key Autovacuum Parameters

Several parameters worth understanding:

| Parameter | Role |
|---|---|
| `autovacuum` | Enables/disables the regular autovacuum mechanism |
| `autovacuum_naptime` | Sleep interval between launcher database checks |
| `autovacuum_max_workers` | Maximum number of concurrent autovacuum workers |
| `autovacuum_vacuum_threshold` | Absolute dead tuple threshold |
| `autovacuum_vacuum_scale_factor` | Dead tuple ratio relative to table size |
| `autovacuum_analyze_threshold` | Absolute data modification threshold for `ANALYZE` |
| `autovacuum_analyze_scale_factor` | Data modification ratio relative to table size |
| `autovacuum_vacuum_cost_limit` | Cost budget for vacuum work |
| `autovacuum_vacuum_cost_delay` | Cost-based sleep delay to reduce I/O pressure |
| `autovacuum_work_mem` | Working memory for vacuum workers, if configured separately |

Parameters can be governed by global settings, per-table settings, and PostgreSQL version. A table can override certain thresholds via storage parameters. Not every parameter can be set at the table level.

Increasing `autovacuum_max_workers` helps process multiple tables concurrently, but also raises CPU, I/O, and memory contention. Lowering cost delay speeds up vacuum at the cost of higher storage pressure. Raising cost limit lets workers do more work before pausing. Every adjustment should be measured under real workloads.

## 8. Why Does Autovacuum Fall Behind?

Autovacuum can fall behind for several reasons:

- Tables generate dead tuples faster than vacuum can clear them.
- Tables are huge, making each vacuum cycle take a long time.
- Many tables need vacuuming simultaneously while worker count is limited.
- Cost delay and cost limit throttle workers heavily.
- Slow storage I/O or contention with other queries.
- Long-running transactions hold old snapshots, blocking cleanup of certain versions.
- Replication slots or standby feedback pin the `xmin` horizon.
- DDL or lock conflicts force workers to wait or skip tables.
- Statistics and thresholds do not match the table's modification rate.
- Large indexes make index cleanup time-consuming.

Do not conclude autovacuum is broken merely because `n_dead_tup` rises. Determine whether workers are running, what phase they are in, whether snapshots are blocking them, the dead tuple generation rate, and temp/data I/O throughput.

## 9. How Long-Running Transactions Affect VACUUM

PostgreSQL must keep row versions that an active snapshot can still see. A long-lived transaction or snapshot pushes back the cleanup horizon. `VACUUM` may scan the table but is prohibited from removing tuples still needed by that snapshot.

Common sources include:

- Long-open transactions at an isolation level that holds a snapshot.
- Large read queries or cursors holding a snapshot for an extended time.
- Sessions in the `idle in transaction` state.
- Prepared transactions not yet `COMMIT`ted or `ROLLBACK`ed.
- Logical replication slots holding `xmin` or `catalog_xmin`.
- Standbys with `hot_standby_feedback` enabled sending old `xmin` values to the primary.
- Certain internal processes holding snapshots or transaction horizons.

A long-running transaction does not always pin the same snapshot across all isolation levels. For instance, `READ COMMITTED` takes a fresh snapshot per statement; `REPEATABLE READ` and `SERIALIZABLE` hold a consistent snapshot longer. Therefore, inspect `backend_xmin`, transaction state, and workload type rather than looking solely at `xact_start` duration.

### 9.1. Idle in Transaction

`Idle in transaction` describes a session that started a transaction but is currently not executing any statement. An application might open a transaction, run a `SELECT`, and then wait on a user, make an HTTP call, or run business logic before committing/rolling back.

If the transaction holds an old snapshot, it can prevent `VACUUM` from reclaiming dead tuples. Even when it does not hold a long snapshot in certain cases, a long-open transaction still consumes resources, may hold locks, and poses operational risks.

Applications should:

- Keep transactions short and wrap only database operations requiring atomicity.
- Never make HTTP calls or wait for user input while a transaction is open.
- Close `ResultSet`/`Statement` objects and finish transactions properly.
- Avoid holding cursors or snapshots longer than needed.
- Configure appropriate timeouts for `idle in transaction` sessions.
- Check whether frameworks/ORMs automatically open transactions wrapping entire request flows.

## 10. Inspecting Transactions and Snapshots Holding the Horizon

`pg_stat_activity` provides session state, transaction start time, and snapshot-related details.

Example:

~~~sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    now() - xact_start AS transaction_age,
    backend_xmin,
    wait_event_type,
    wait_event,
    left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Columns to watch:

- `xact_start`: when the current transaction started.
- `state`: `active`, `idle`, `idle in transaction`, or another state.
- `backend_xmin`: the `xmin` held by the backend, if any.
- `wait_event_type`/`wait_event`: wait category and specific wait event.
- `application_name`: helps identify the service or job owning the session.

A high transaction age is a signal to investigate, not proof by itself that the transaction is blocking `VACUUM`. Compare `backend_xmin`, isolation level, queries, cursors, and snapshots. If `backend_xmin` is very old relative to current workloads, track down what is holding the horizon.

## 11. Prepared Transactions Can Also Hold Old Versions

Two-phase commit allows a transaction to enter a `PREPARED` state before being `COMMIT`ted or `ROLLBACK`ed. An abandoned prepared transaction can hold resources and transaction IDs indefinitely.

Check:

~~~sql
SELECT
    gid,
    prepared,
    owner,
    database,
    transaction
FROM pg_prepared_xacts
ORDER BY prepared;
~~~

If a long-lived prepared transaction exists, identify the transaction coordinator and business state before deciding to `COMMIT PREPARED` or `ROLLBACK PREPARED`. Do not automatically roll it back solely due to age; the transaction may be part of a distributed workflow requiring accurate recovery.

## 12. Replication Slots and Hot Standby Feedback

Replication slots retain metadata required for replicas or consumers to keep receiving WAL. Some slots hold `xmin` or `catalog_xmin`, forcing PostgreSQL to preserve row versions or system catalog tuples longer.

Check slots:

~~~sql
SELECT
    slot_name,
    slot_type,
    active,
    xmin,
    catalog_xmin,
    restart_lsn
FROM pg_replication_slots
ORDER BY slot_name;
~~~

If a slot stays inactive for a long time or its consumer stops, WAL can accumulate. For slots carrying `xmin`/`catalog_xmin`, dead tuples or catalog tuples may also go uncollected. Identify the consumer, replication status, and recovery objectives before taking action.

`hot_standby_feedback` lets a standby send `xmin` info back to the primary to avoid query conflicts on the replica. In return, the primary may have to retain old versions longer and accumulate bloat. Disabling it can reduce bloat but may cause standby queries to be canceled due to conflicts. This is a trade-off between replica query stability and primary vacuum effectiveness.

Do not drop replication slots or toggle `hot_standby_feedback` mechanically. First verify whether the slot is still needed, whether the consumer can catch up, the risk of breaking replication continuity, and potential WAL volume.

## 13. VACUUM FREEZE and Transaction ID Wraparound

PostgreSQL uses a finite transaction ID space. To prevent old transaction IDs from being misinterpreted after the counter wraps around, the system must freeze sufficiently old tuples. Frozen tuples no longer depend on old transaction IDs in the usual way to determine visibility.

`VACUUM` performs freezing based on thresholds. Autovacuum also handles anti-wraparound duties and can trigger emergency vacuums when transaction ID age nears the safety limit.

Concepts to monitor:

- `relfrozenxid` of each table.
- `datfrozenxid` of each database.
- `age(relfrozenxid)`, showing the relative age of the freeze milestone.
- `autovacuum_freeze_max_age`, the XID age threshold triggering anti-wraparound vacuum.
- `vacuum_freeze_min_age` and `vacuum_freeze_table_age`, governing freeze behavior.
- Failsafe parameters or related thresholds depending on version.

Wraparound is a more severe risk than ordinary bloat. If freezing does not occur in time, PostgreSQL may be forced to refuse writes to protect data integrity. Do not disable autovacuum to reduce load without an alternative vacuum/freeze plan.

### 13.1. Checking Table XID Age

Example:

~~~sql
SELECT
    c.oid::regclass AS relation_name,
    age(c.relfrozenxid) AS xid_age,
    current_setting('autovacuum_freeze_max_age')::bigint AS freeze_max_age
FROM pg_class AS c
JOIN pg_namespace AS n
  ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'm')
  AND n.nspname NOT IN ('pg_catalog', 'information_schema')
ORDER BY age(c.relfrozenxid) DESC
LIMIT 30;
~~~

The output helps identify tables with high XID age. Inspect both XID age and vacuum progress, not just the single largest table. Rarely modified tables may still require vacuum freeze even when `n_dead_tup` is low.

## 14. Monitoring Dead Tuples and Vacuum History

`pg_stat_user_tables` provides estimates and vacuum/analyze timestamps:

~~~sql
SELECT
    schemaname,
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze,
    vacuum_count,
    autovacuum_count
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 30;
~~~

Notes:

- `n_live_tup` and `n_dead_tup` are statistical estimates, not exact per-tuple counts at query time.
- `last_autovacuum` indicates the most recent recorded autovacuum.
- `autovacuum_count` shows whether the table is being processed.
- A recent vacuum does not guarantee bloat has been completely resolved.
- Compare trends over time rather than relying on a single snapshot.

To monitor key tables, record these metrics periodically and correlate them with `INSERT`/`UPDATE`/`DELETE` rates. If `n_dead_tup` rises steadily while `autovacuum_count` stays flat, inspect thresholds, workers, and why workers are not processing the table.

## 15. Monitoring Running VACUUM Progress

PostgreSQL provides `pg_stat_progress_vacuum` to observe phases of active vacuums.

~~~sql
SELECT
    p.pid,
    p.relid::regclass AS relation_name,
    p.phase,
    p.heap_blks_total,
    p.heap_blks_scanned,
    p.heap_blks_vacuumed,
    a.query_start,
    now() - a.query_start AS elapsed
FROM pg_stat_progress_vacuum AS p
JOIN pg_stat_activity AS a
  ON a.pid = p.pid
ORDER BY a.query_start;
~~~

These fields show the current phase, how many blocks have been scanned, and how many have been vacuumed. Phase names and columns can vary by version; consult documentation for your version.

If vacuum runs long, inspect table size, indexes, I/O throughput, worker contention, and snapshot horizons. Do not assume a process is hung just because one phase lasts a while; some stages require heavy I/O or index processing.

## 16. Large Tables and Per-Table Autovacuum Tuning

Large tables may require lower scale factors than the defaults so vacuum begins before too many dead tuples build up. For instance, an `orders` table receiving heavy daily `UPDATE`s may need custom thresholds.

~~~sql
ALTER TABLE public.orders SET (
    autovacuum_vacuum_scale_factor = 0.01,
    autovacuum_vacuum_threshold = 10000,
    autovacuum_analyze_scale_factor = 0.005,
    autovacuum_analyze_threshold = 5000
);
~~~

These are illustrative values only. Before applying, estimate dead tuples generated per hour/day, required vacuum runtime, read/write speeds, and I/O headroom available for maintenance.

You can adjust `fillfactor` to leave room for same-page `UPDATE`s and increase HOT update opportunities in suitable workloads. However, lower `fillfactor` increases initial table size and does not resolve old snapshots. Treat it as a deliberate design decision requiring benchmarking.

For partitioned tables, monitor each partition because modification rates and sizes can differ. Autovacuum processes partitions that have their own physical storage; statistics on the partitioned parent should be checked and may require manual `ANALYZE` after significant partition changes, depending on version and structure.

## 17. When Should You Run VACUUM Manually?

Autovacuum should be the standard ongoing maintenance mechanism. Manual `VACUUM` may be appropriate when:

- Following a large `DELETE`/`UPDATE` batch when dead tuples need early reclamation.
- Autovacuum has fallen behind and a critical table needs immediate attention.
- Running `VACUUM ANALYZE` after a bulk load or major data change.
- Controlling maintenance timing within an operational window.
- Proactively freezing according to an anti-wraparound plan.

Example:

~~~sql
VACUUM (VERBOSE, ANALYZE) public.orders;
~~~

Manual `VACUUM` is still bound by the snapshot horizon. If an old transaction still holds tuples, repeating `VACUUM` will not clean up that data. Find the blocker before retrying or adding resources.

`VACUUM` cannot run inside a normal transaction block. When executing from migration frameworks or clients, ensure the tool does not automatically wrap the command in a transaction.

## 18. How to Safely Handle Long-Running Transactions

When a transaction is found holding an old `xmin`:

1. Identify PID, `application_name`, user, database, query, and `xact_start`.
2. Check `state` and `backend_xmin` to confirm whether the session still holds a snapshot.
3. Identify the service or job owning the session.
4. Check whether the transaction holds locks or is waiting on resources.
5. Coordinate with the application owner regarding completion, rollback, or stopping the job.
6. If termination is required, assess data impact and retry behavior first.
7. After the transaction ends, observe whether vacuum advances and dead tuples drop.

`pg_cancel_backend(pid)` requests cancellation of the running statement without necessarily ending the transaction. The session may drop into `idle in transaction` and keep holding resources. `pg_terminate_backend(pid)` ends the session and rolls back any uncommitted transaction, though it can disrupt active requests or jobs.

Do not automatically terminate every long-lived session. A transaction might be a legitimate batch job, a distributed transaction, or a critical administrative task. Identify the owner and impact before intervening.

## 19. Configuring Timeouts to Prevent Long Idle Transactions

PostgreSQL provides `idle_in_transaction_session_timeout` to terminate sessions remaining `idle in transaction` beyond a configured duration. This is a helpful guardrail for applications that occasionally forget to commit or roll back.

For example, configuring it at the role or database level may be safer than server-wide, depending on application compatibility:

~~~sql
ALTER ROLE app_user
SET idle_in_transaction_session_timeout = '2min';
~~~

Illustrative values must be tuned to the workload. Some legitimate workflows may need transactions to pause; an overly low timeout will abort them and trigger retries.

`statement_timeout` caps statement execution duration, not `idle_in_transaction_session_timeout`. `lock_timeout` caps lock wait time. The three timeouts address distinct scenarios.

After configuring timeouts, monitor logs, application errors, and rollback rates. Applications must handle the corresponding `SQLSTATE`, close transactions, and return clean connections to the pool.

## 20. Horizon Holders Beyond Application Transactions

If no obvious long-lived session appears in `pg_stat_activity`, check further:

- Inactive replication slots or stopped consumers.
- Logical replication holding `xmin`/`catalog_xmin`.
- Standbys with `hot_standby_feedback` enabled and lagging replicas.
- Undecided prepared transactions.
- Backups or administrative tools holding long snapshots.
- Extensions or internal background tasks holding snapshots.

Replication slots:

~~~sql
SELECT
    slot_name,
    slot_type,
    active,
    xmin,
    catalog_xmin,
    restart_lsn
FROM pg_replication_slots;
~~~

Prepared transactions:

~~~sql
SELECT gid, prepared, owner, database, transaction
FROM pg_prepared_xacts;
~~~

If a slot is no longer used, dropping it frees WAL retention and the horizon, but prevents the consumer from resuming from the old position. Confirm the consumer is permanently retired or plan reinitialization before dropping.

If standby feedback is holding `xmin`, weigh replica query runtime, lag, and the need to avoid query cancellations. Any configuration change should evaluate impact on both primary and standbys.

## 21. Essential System Views and Observability Sources

| Source | Purpose |
|---|---|
| `pg_stat_activity` | Transactions, snapshots, session states, wait events |
| `pg_stat_user_tables` | Live/dead tuple estimates and vacuum/analyze history |
| `pg_stat_progress_vacuum` | Progress of running `VACUUM` operations |
| `pg_class.relfrozenxid` | Relation freeze milestone |
| `pg_database.datfrozenxid` | Database freeze milestone |
| `pg_replication_slots` | Slots, `xmin`, `catalog_xmin`, and `restart_lsn` |
| `pg_prepared_xacts` | Unfinished `PREPARE`d transactions |
| `pg_stat_database` | Database-level activity statistics |
| Autovacuum logs | Duration, pages processed, dead tuples, and vacuum details if enabled |

Statistics views can be reset or change behavior across versions. Record reset times, logging settings, and PostgreSQL version for accurate comparisons.

## 22. Investigation Workflow When a Table Bloats

A practical workflow:

1. **Identify affected tables:** inspect sizes, growth rates, and slow query fingerprints.
2. **Check dead tuple statistics:** inspect `n_dead_tup`, `last_autovacuum`, and `autovacuum_count`.
3. **Verify whether VACUUM is running:** check `pg_stat_progress_vacuum`, logs, and workers.
4. **Look for old snapshots:** inspect `xact_start`, `backend_xmin`, `idle in transaction`, and prepared transactions.
5. **Check replication horizons:** inspect `xmin`/`catalog_xmin` in replication slots and standby feedback.
6. **Check XID age:** inspect `age(relfrozenxid)`, `age(datfrozenxid)`, and anti-wraparound thresholds.
7. **Evaluate generation rate:** compare `UPDATE`/`DELETE` volume against vacuum processing speed.
8. **Evaluate I/O and workers:** inspect cost delay, worker saturation, storage latency, and index cleanup.
9. **Make targeted changes:** clear horizon blockers, tune per-table thresholds, or adjust workers/cost based on data.
10. **Run vacuum/analyze when appropriate:** do not repeat commands while an old snapshot still blocks cleanup.
11. **Remeasure:** dead tuples, XID age, table/index sizes, I/O, and p95/p99.
12. **Monitor subsequent cycles:** confirm autovacuum sustains steady throughput as data keeps changing.

## 23. Common Mistakes

- **Assuming VACUUM always shrinks files on the filesystem.** Regular `VACUUM` mainly enables space reuse inside the relation.
- **Using VACUUM FULL as a routine task.** It rewrites the table and requires strong locks and extra disk space.
- **Adding workers without checking I/O.** More workers can overload storage.
- **Lowering scale factor for every table.** Small tables, large tables, and varying update rates need tailored thresholds.
- **Looking only at `n_dead_tup`.** It is an estimate and does not fully reflect bloat or horizon issues.
- **Repeating VACUUM while an old snapshot still exists.** `VACUUM` cannot remove tuples still needed by a snapshot.
- **Confusing READ COMMITTED with REPEATABLE READ.** Transaction duration and snapshot retention duration are not always identical.
- **Ignoring replication slots.** Inactive slots can retain WAL and pin `xmin` indefinitely.
- **Terminating sessions without identifying the owner.** You may roll back legitimate work and cause application errors.
- **Disabling autovacuum to reduce I/O.** Bloat and wraparound risk can escalate rapidly.
- **Ignoring freezing when dead tuples are low.** `VACUUM` freeze is also vital for transaction ID safety.
- **Measuring after only a single vacuum.** Monitor across multiple cycles alongside data generation rates.

## 24. Checklist for Operating VACUUM and Autovacuum

- [ ] Understood the table's `INSERT`/`UPDATE`/`DELETE` frequency.
- [ ] Distinguished dead tuples, free space, bloat, and file size.
- [ ] Checked `last_autovacuum`, `autovacuum_count`, and `n_dead_tup`.
- [ ] Verified whether workers are running and whether they are saturated.
- [ ] Checked global and per-table vacuum/analyze thresholds.
- [ ] Measured vacuum duration, I/O, cost delay, and index cleanup.
- [ ] Checked transaction age alongside `backend_xmin`.
- [ ] Audited `idle in transaction` sessions and prepared transactions.
- [ ] Checked replication slot `xmin`/`catalog_xmin` and standby feedback.
- [ ] Tracked `age(relfrozenxid)` and `datfrozenxid` to prevent wraparound.
- [ ] Assessed impact before canceling or terminating sessions.
- [ ] Configured application-appropriate timeouts.
- [ ] Executed `VACUUM`/`ANALYZE` at proper times and outside transaction blocks.
- [ ] Verified partitioned tables and parent/child statistics.
- [ ] Remeasured dead tuples, table/index sizes, I/O, and p95/p99 across multiple cycles.

## 25. Key Principles to Remember

`VACUUM` preserves space reusability and freezes transaction IDs; autovacuum automates this work within configured thresholds and resource limits. Accumulating dead tuples can increase page reads and bloat, yet `VACUUM` may only remove row versions no longer visible to any valid snapshot.

Long-running transactions, `idle in transaction` sessions, prepared transactions, replication slots, and hot standby feedback can pin an old cleanup horizon. When vacuum falls behind, inspect `backend_xmin`, transaction age, slots, worker progress, and data modification rates before adding resources or running `VACUUM FULL`. Tune per-table thresholds, workers, and cost parameters based on measurements; monitor bloat, XID age, I/O, and p95/p99 together. The goal is steady maintenance, avoiding wraparound, and sustaining predictable performance across the data lifecycle.
