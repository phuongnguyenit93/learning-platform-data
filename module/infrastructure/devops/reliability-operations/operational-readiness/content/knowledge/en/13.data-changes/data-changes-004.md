# Estimating Duration, Locks, and Generated Load During Migrations

Data or schema migrations can directly affect services serving production traffic. A statement updating several million records may finish in seconds in a test environment yet run for hours when data volume is larger, indexes differ, or concurrent traffic creates contention. A DDL operation can wait on metadata locks; a batch update can generate heavy transaction logs, lag replicas, or exhaust connection pools. Therefore, before deploying, you must estimate execution duration, understand the locks acquired, and define the load budget the migration is permitted to consume.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, safe migration preparation is part of assessing operational readiness before production. The module focuses on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; thus, a migration plan must show that the service continues meeting critical demand while data changes, can pause and resume, and has handling paths if duration or impact exceeds expectations. The Operational Readiness Review (ORR) must inspect calculations, benchmark results, concurrency limits, observability plans, and rollback/forward-fix decisions.

No single duration or lock level applies across all databases. Behavior depends on the database engine and version, storage, schema, indexes, isolation level, statement, transaction size, replication topology, concurrent workload, and configuration. The examples below provide a planning methodology; exact semantics must be verified on the actual production platform before approval.

## 1. Define the Migration Scope Before Estimating

First, describe precisely what the migration changes and why. "Run data update script" is not enough to evaluate risk.

### 1.1. Classifying the Change

| Migration Type | Examples | Impacts to Assess |
|---|---|---|
| Schema DDL | Adding columns, changing types, creating indexes, altering constraints | Metadata/table locks, table rewrites, catalog work, disk, and replication |
| Data backfill | Computing and populating values for legacy records | Row locks, transaction logs, CPU, I/O, cache, and replication lag |
| Data transformation | Normalizing statuses, encoding/reformatting, splitting tables | CPU, read/write amplification, consistency, and data correctness |
| Data cleanup | Deleting expired records, merging duplicates, fixing orphans | Locks, vacuum/purge/undo, log volume, and query impact |
| Index/constraint build | Creating indexes or validating constraints | I/O, CPU, lock phases, disk space, and query plans |
| Partition operation | Creating, attaching, detaching, or moving partitions | Metadata locks, catalog work, indexes/constraints, and cutover timing |
| Cross-system migration | Moving data to a new service/store | Network, dual-write, ordering, reconciliation, and cutover |

A single release may contain multiple change types. Split them into steps that can be observed and paused independently instead of bundling them into one giant transaction or deployment window.

### 1.2. Gathering Inputs

An input profile should include:

- Database engine, version, topology, storage class, and relevant configuration.
- Affected tables, partitions, columns, indexes, constraints, triggers, and foreign keys.
- Row counts, data sizes, index sizes, and current growth rates.
- Value distribution: nulls, statuses, data lengths, and fraction of records needing changes.
- Query workload on the table during normal and peak hours.
- Connections, transaction rates, CPU, I/O, baseline lock waits, and baseline replication lag.
- Overlapping jobs, batch runs, backups, vacuum/purge, or maintenance tasks.
- Downtime constraints, acceptable disruption levels, and business deadlines.
- Rollback, forward-fix, and restore capabilities along with expected recovery time.

Counting total rows alone is insufficient. A 20-million-row table may have only 2 million rows requiring updates; conversely, a smaller table with large indexes, complex foreign keys, or heavy write traffic may be harder to migrate. Use statistics collected close to deployment and record the collection timestamp.

### 1.3. Mapping Impact Scope

Trace application flows using the tables or columns being altered. Identify dependent APIs, workers, reports, replica readers, CDC consumers, ETL pipelines, dashboards, and external systems. When changing column semantics, locate both readers and writers—not just the service owning the database.

Document:

- Target tables/partitions and record subsets.
- Indexes, constraints, and triggers that may execute.
- Queries/transactions sharing the same resources.
- Owning services and teams.
- Affected regions/replicas and data consumers.
- Stop conditions if SLIs or capacity breach thresholds.

## 2. Estimating Migration Duration

Duration estimates must be grounded in actual workload volume and throughput measured under production-like conditions. A simple division is a starting point, not a time commitment.

### 2.1. Estimating from Record Count and Throughput

For row-based migrations, you can start with:

\[
T_{base}=\frac{N}{R_{effective}}
\]

Where:

- `N` is the number of records actually requiring processing.
- `R_effective` is the measured sustained throughput in records/second.
- `T_base` is the theoretical base processing time in seconds.

For example, suppose 18 million records need backfilling. A benchmark on an equivalent data copy shows the job sustains 6,000 records/second while keeping service latency within thresholds. Base duration is:

\[
18.000.000/6.000=3.000\text{ seconds}\approx50\text{ minutes}
\]

This is not yet the final migration window. You must add initialization, prechecks, pause/resume intervals, batch commits, retries, replication catch-up, validation, and cutover phases. Throughput can also drop when data distributions differ, caches are cold, or production traffic increases.

### 2.2. Using Effective Throughput Rather Than Peak Speed

`R_effective` should be the throughput sustainable within approved resource budgets, not the highest peak observed during a short benchmark burst. Measure over a window long enough to capture checkpoints, commits, log flushes, index maintenance, and load fluctuations.

For a migration with multiple sequential stages:

\[
T_{total}=T_{prepare}+T_{scan}+T_{transform}+T_{write}+T_{validate}+T_{catchup}+T_{cutover}
\]

Some stages may overlap, but do not subtract durations arbitrarily. Document dependencies between stages and identify the critical path. If validation only starts after backfill completes, add their durations; if an index build runs concurrently and competes for I/O, throughput of both tasks may drop.

### 2.3. Batch-Based Calculations

With batch size `B`, the approximate number of batches is:

\[
K=\left\lceil\frac{N}{B}\right\rceil
\]

If each batch takes an average of `t_batch` seconds, base batch time is:

\[
T_{batch}=K\times t_{batch}
\]

For example, 2,400,000 records with a batch size of 4,000 records and an average batch time of 1.8 seconds yields 600 batches, or 1,080 seconds (18 minutes) of base runtime. The plan must add inter-batch pauses, retries, commit overhead, checkpointing, and validation.

Larger batches reduce commit frequency but lengthen transactions, hold locks longer, produce larger log bursts, and increase rollback cost. Smaller batches shorten lock holds and simplify pause/resume, but increase overhead, round trips, and commits. Choose batch size through testing, not habit.

### 2.4. Estimating from Data Size and I/O

If a migration reads `D_read` bytes and writes `D_write` bytes, effective I/O throughput is constrained by storage, index updates, logs, and active workloads. A rough lower bound is:

\[
T_{io}\geq\frac{D_{read}+D_{write}+D_{log}}{BW_{effective}}
\]

Where `BW_effective` is the effective bandwidth available to the migration after subtracting usage by other workloads. This formula only provides a rough bound; random I/O, `fsync`, page splits, index maintenance, and write amplification can make actual runtime substantially longer.

For index-creation DDL, input data size is not the sole factor. Consider column count, key width, sort/build strategy, partition count, concurrent writes, and temporary disk space. Rely on benchmarks executed over similar data distributions.

### 2.5. Incorporating Uncertainty into Estimates

Do not report a single number when inputs carry uncertainty. Define three scenarios:

| Scenario | Assumptions | How to Use |
|---|---|---|
| Optimistic | Data, caches, and load match favorable benchmark conditions | Best-case reference; never use as sole commitment |
| Expected | Representative load and data distribution with typical overhead | Basis for scheduling |
| Conservative | Peak traffic, degraded throughput, retries/catch-up, and larger headroom | Basis for window sizing, deadlines, and stop conditions |

Record data sources, benchmark timestamps, sample sizes, variance, and buffers. If the migration has a hard deadline, define a stop/rollback decision point before the safe window expires.

## 3. Understanding Lock Types and Their Impact

Locks coordinate concurrent access to protect data or metadata. Not every migration locks an entire table, yet "online" never guarantees zero locking.

### 3.1. Common Lock Types

| Lock Type | Purpose | Potential Impact |
|---|---|---|
| Row/record lock | Protects rows being updated or deleted | Other transactions modifying the same rows must wait or deadlock |
| Page lock | Protects a data page in certain engines/operations | Other rows sharing the same page may be affected depending on engine |
| Table lock | Protects part or all of a table | Other DML/DDL may be blocked depending on lock mode |
| Metadata lock | Protects metadata/schema objects | DDL may wait on active transactions using the table; new queries may queue behind it |
| Predicate/range lock | Protects conditions or ranges per isolation/engine | May block inserts/updates in range and increase deadlocks |
| Advisory/application lock | Application-defined logical synchronization | Can block workflows if lock scope or timeout is poorly chosen |
| Schema/catalog lock | Protects metadata structures | Can impact DDL, query planning, or catalog operations |

Lock names, granularity, and semantics differ across PostgreSQL, MySQL/InnoDB, SQL Server, Oracle, and distributed stores. An engine may use MVCC for reads yet still require locks for writes or DDL. Always check documentation and observe the exact engine/version, isolation level, and statement to be executed.

### 3.2. Lock Duration and Lock Waits

Risk depends not only on lock type, but also on hold duration and the queue of waiting transactions. A transaction updating a few rows while holding a lock across a network call or operator prompt can block traffic longer than a large fast batch.

Monitor:

- Elapsed time from lock acquisition to commit/rollback.
- Number of waiting sessions and age of the longest lock wait.
- Blocking sessions and blocked sessions.
- Deadlock count and victim transactions.
- Transaction age and `idle-in-transaction` sessions.
- Lock timeouts and statement timeouts.
- Query latency of affected workloads.

If a migration creates a blocker chain, new queries can queue behind it even when they do not directly conflict on the same rows. Therefore, monitor wait queues and query latency—not just active locks held.

### 3.3. DDL and Metadata Locks

Some DDL operations require strong locks or metadata locks during specific phases. DDL can wait behind long-running transactions touching the table; while waiting, the queued DDL request can cause incoming queries to pile up behind it. Operations advertised as online/concurrent often still require brief lock phases or impose special preconditions.

Before executing DDL, verify:

- Lock modes per phase and when locks are acquired.
- Which transactions might hold metadata/table locks for a long time.
- Whether the operation rewrites/copies the table or builds an index.
- Whether concurrent DML is allowed during the build.
- Timeout, cancellation, and failure cleanup behavior.
- Impact on replicas, CDC, backups, and schema-dependent apps.

Do not rely on option names like `ONLINE`, `CONCURRENTLY`, or `INSTANT` without verifying version limits, table types, index types, constraints, and fallback behaviors. An operation may be online for one change type yet take a strong lock for another.

## 4. Transaction Size, Isolation, and Deadlocks

### 4.1. Long Transactions

Long transactions hold row locks, metadata locks, or snapshots for extended periods; they increase version retention, undo/WAL pressure, and impede vacuum/purge/cleanup depending on the engine. If a transaction rolls back after modifying large volumes, rollback duration itself can be substantial.

For large backfills, prefer batched transactions where semantics allow. Committing each batch releases locks and bounds rollback work. However, batching alters atomicity: the system observes partial migration states. Applications must remain compatible with transitional data.

### 4.2. Isolation Levels

Isolation levels govern which read/write anomalies are prevented and what locking/versioning mechanisms are used. Never lower isolation merely to speed up a migration. Before changing isolation, verify business invariants, read/write patterns, and impacts on application transactions.

A migration that reads and then updates can encounter concurrent modifications between the two steps. Use snapshots/version checks, guarded update predicates, or suitable transaction isolation to prevent overwriting newer data. With optimistic concurrency, treat conflicts as expected outcomes rather than retrying infinitely.

### 4.3. Deadlocks

Deadlocks happen when transactions hold resources needed by each other in a cycle. A migration running multiple workers that lock rows in a different order than the application can raise deadlock rates.

Reduce risk by:

- Locking keys in a consistent order, such as primary key order.
- Keeping transactions short and update scopes small.
- Avoiding network calls or external waits inside open transactions.
- Bounding migration concurrency.
- Catching and classifying deadlocks; retrying rolled-back transactions with backoff/jitter if idempotent.
- Monitoring deadlock rates and affected workloads.

Do not treat successful deadlock retries as proof that the migration is safe if deadlock frequency climbs steadily or user queries suffer.

## 5. Accounting for Indirect Load Beyond the Primary Statement

Migrations generate substantial secondary work beyond reading and writing target records.

| Load Source | Mechanism | Signals to Monitor |
|---|---|---|
| CPU | Transformations, sorting, index builds, checksums, compression | CPU utilization, run queue, throttling |
| Storage reads | Table/index scans, sorts, lookups, validation | Read IOPS, throughput, latency, cache hit ratio |
| Storage writes | Row updates, page splits, index maintenance, temp files | Write IOPS, fsync latency, disk queue, free space |
| Transaction logs | WAL/binlog/redo/undo or equivalent logs | Log generation rate, log disk usage, flush latency |
| Replication/CDC | Shipping logs and applying changes on replicas/consumers | Replication lag, apply rate, slot/log retention |
| Network | Data transfer across clients, replicas, or external systems | Bandwidth, retransmits, connection saturation |
| Memory/cache | Buffer pool, sort/hash memory, page cache, app heap | Memory pressure, cache eviction, GC, temp spills |
| Lock manager | Lock acquisition, wait queues, deadlock detection | Lock waits, blocked sessions, deadlocks |
| Application | Connection pools, threads, retries, queues | Pool wait, thread queue, rejected tasks, retry rate |
| Downstream | CDC consumers, search indexes, analytics, event handlers | Consumer lag, queue age, processing failures |

A backfill can finish fast on the primary while generating enough logs to put replicas hours behind. An index build may barely block DML yet saturate I/O and spike query latency. Capacity reviews must cover indirect effects.

## 6. Estimating Locks and Load Through Testing

Paper estimates guide initial design; testing on equivalent data and topology reveals real impact.

### 6.1. Preparing the Benchmark Environment

The test environment should resemble production in:

- Engine/version, extensions, and transaction settings.
- Schema, indexes, constraints, triggers, and partitions.
- Row counts, row widths, data distribution, and proportion needing updates.
- Storage class, IOPS/throughput, and memory.
- Replication/CDC topology and retention.
- Application traffic mix and competing queries.
- Connection pools, migration concurrency, and batch sizes.

If production data cannot be copied, generate synthetic data with matching distributions while preserving traits affecting query plans, index selectivity, and row width. Document remaining differences.

### 6.2. Measuring Pre-Migration Baseline

Collect a baseline over a representative window:

- p50/p95/p99 latency and success/error rates of critical APIs.
- Query latency, transaction rate, and active sessions.
- CPU, memory, IOPS, storage latency, and network.
- Connection pool usage and pending acquisitions.
- Lock waits, deadlocks, and long-running transactions.
- Replication lag, WAL/binlog generation, and free disk space.
- CDC/consumer queue lag.

Without a baseline, it is difficult to tell how much overhead the migration adds versus whether the system was already near saturation.

### 6.3. Testing Across Concurrency Levels

Test multiple bounded batch sizes and concurrency levels. For each run, record throughput, p95/p99 latency, lock waits, DB CPU/I/O, log generation, and replication lag. Find the operating region where throughput rises while application SLIs stay within thresholds and dependencies retain headroom.

Never choose concurrency solely for fastest migration completion. If raising workers from 2 to 8 improves throughput by 15% while doubling API p99 and breaching replica lag limits, 8 is unacceptable.

### 6.4. Testing Adverse Conditions

Simulate or verify:

- Application traffic at projected peak.
- A long-running query holding transaction/metadata locks.
- Slow replica apply or paused CDC consumer.
- Low temporary disk space.
- Mid-batch migration cancellation or process restart.
- Deadlocks/serialization conflicts and retries.
- A batch with malformed data or transformation errors.

Tests must have defined scope and stop criteria. Never inject heavy locks or load into live production without approval and safeguards.

## 7. Choosing Migration Strategies That Reduce Locks and Load

### 7.1. Expand-and-Contract

For schema changes that may impact running code, use expand-and-contract:

1. **Expand:** add new structures compatibly with the running application version.
2. **Deploy compatible code:** new application reads/writes compatibly with old and new schemas.
3. **Backfill:** convert legacy data in bounded batches.
4. **Validate:** reconcile counts, values, constraints, and application behavior.
5. **Switch:** shift reads/writes to the new structure via controlled rollout.
6. **Contract:** only once no legacy consumers remain, drop legacy columns/indexes/logic in a separate change.

This strategy reduces downtime needs and eases application rollback, at the cost of a longer dual-schema window. It requires strict management of dual-read/dual-write, synchronization, and deployment ordering.

```mermaid
flowchart LR
    A[Old schema + old code] --> B[Expand schema]
    B --> C[Deploy compatible code]
    C --> D[Backfill in bounded batches]
    D --> E[Validate and reconcile]
    E --> F[Switch reads/writes]
    F --> G[Remove old path]
    G --> H[Contract schema]
```

### 7.2. Keyset Backfill and Checkpointing

Prefer iterating by a stable key, such as an ascending primary key, instead of offset pagination on large, mutating datasets. Keyset pagination avoids large offset scan/skip costs and simplifies resuming from checkpoints.

Each batch should:

- Select a clear ID range.
- Read only the necessary records.
- Apply deterministic, repeatable transformations.
- Write using appropriate version/state predicates.
- Commit a short transaction.
- Persist the checkpoint after successful commit.
- Record counts of rows read, updated, skipped, and failed.

The checkpoint must reflect committed work, not the highest ID read. If the process crashes between commit and checkpoint update, the next run may reprocess the batch; updates must therefore be idempotent or deduplicated.

### 7.3. Throttling and Adaptive Pacing

Limit batch rate or concurrency so the migration uses only spare capacity. Insert inter-batch pauses or adjust dynamically based on system signals:

- If API p99, lock waits, or replica lag exceed thresholds, slow down or pause.
- If the system sustains headroom over an observation window, raise batch rate slightly.
- If deadlocks/timeouts occur or log disk grows rapidly, stop and investigate.
- If downstream lag is not shrinking, do not raise producer throughput.

Adaptive pacing requires clear min/max bounds, hysteresis to avoid oscillation, and an active monitoring owner. Never allow a job to scale concurrency unboundedly from a single metric.

### 7.4. Separating Workloads and Execution Timing

You can schedule migrations off-peak, isolate pools/roles, cap connections, or offload reads to replicas/snapshots when semantics permit. However, modifying a replica does not update the primary; if results must be written back, define an explicit apply/cutover strategy. Do not shift heavy load onto read replicas serving critical user queries.

### 7.5. Controlled Index and Constraint Creation

Evaluate engine concurrent/online modes when supported. Verify build phases, lock modes, disk usage, DML concurrency, invalid/failed index cleanup, and replica impact. For constraints, some engines allow adding them unvalidated and validating separately; verify exact semantics on the running engine version.

Do not run multiple large index builds concurrently if they contend for I/O or temporary space. Sequence them according to index dependencies, query plans, and capacity windows.

## 8. Choosing Batch Size and Concurrency

Batch size and worker count are related variables but not interchangeable.

### 8.1. Batch Size

Large batches:

- Lower per-commit overhead and network round trips.
- Can improve throughput when per-row work is light and storage has headroom.
- Increase transaction duration, lock duration, log bursts, and rollback cost.
- Increase memory required for in-flight rows.

Small batches:

- Release locks frequently and make pause/resume easier.
- Reduce wasted work when a batch fails.
- Increase commit frequency, round trips, and coordination overhead.
- Can depress throughput if batches are too tiny.

### 8.2. Concurrency

Raising worker concurrency increases throughput until a resource bottlenecks. Past that point, extra workers primarily add contention, queueing, connection usage, and context switching.

Total concurrency must be summed across all replicas/workers, not just one process. If each worker holds one connection, `workers × replicas` represents potential connection demand. If one worker opens multiple connections or runs parallel statements, calculate based on actual behavior.

### 8.3. Tuning Process

1. Start with low concurrency and a batch size small enough to measure safely.
2. Run against representative data, measuring throughput and SLI impact.
3. Increment one variable at a time.
4. Stop increasing when throughput plateaus or contention/SLIs worsen.
5. Select a setting below the saturation knee to preserve headroom.
6. Re-verify under peak traffic and maximum replica count.

Do not use benchmark settings from a single-node test to size concurrency for a multi-replica production cluster with different storage, replication, or traffic topology.

## 9. Impact of Logs, Replication, and Cleanup

### 9.1. Transaction Logs

Mass updates can generate huge volumes of WAL/binlog/redo/undo. High log generation rates increase disk usage, flush latency, backup duration, and replica apply time. Check log retention, archive throughput, replication slots, or log-retention mechanisms to avoid running out of space.

Never purge logs or shorten retention just to keep a migration running if doing so breaks replication, backups, or recovery. Verify free disk, log generation rates, and stop conditions upfront.

### 9.2. Replication and CDC

Replicas can fall behind due to heavy log volume or apply workers failing to keep pace. Track both byte lag and time lag where offered; time lag alone can fluctuate with traffic patterns. For CDC, monitor offset/LSN/binlog position and consumer lag.

If the application reads from replicas, migrations can degrade freshness SLIs. Throttle backfill, increase apply capacity through verified means, or shift read traffic carefully. Do not cut over to lagging replicas when business logic requires fresh data.

### 9.3. MVCC, Vacuum, and Purge

Massive updates or deletes produce dead row versions or undo history requiring engine cleanup. Long-running transactions block cleanup progress and worsen table/index bloat or undo retention. Plan separate post-migration maintenance/cleanup if needed; never assume storage is reclaimed immediately upon commit.

Schedule vacuum/purge/rebuild accounting for its own load and locks. Avoid stacking multiple heavy maintenance jobs at once.

## 10. Designing Stop Conditions and Resumability

Production migrations must have quantitative stop conditions and resume mechanisms.

### 10.1. Stop Conditions

Example signals that should pause or stop the job:

- Critical API p95/p99 latency breaches threshold for a sustained interval.
- Error rate or timeouts climb past acceptable limits.
- Longest lock wait or blocked session count breaches thresholds.
- Deadlock rate increases continuously.
- DB CPU, I/O latency, or connection usage hits limits.
- Replication/CDC lag exceeds targets or log disk fills toward limits.
- Free disk space or temp space drops below reserve.
- Batch errors or modified row counts diverge from expected ranges.
- User-facing SLIs or data freshness degrade.

Thresholds must come from baselines, SLOs, capacity tests, and system policies. Each stop condition must specify who receives alerts, whether the job pauses automatically or via operator decision, and how to resume once the cause is resolved.

### 10.2. Pause and Resume

Jobs should support:

- Pausing cleanly after the current batch commits.
- Persisting durable checkpoints.
- Displaying the last completed batch and next pending batch.
- Preventing duplicates on resume.
- Verifying config/version has not drifted unexpectedly.
- Allowing reduced batch size or concurrency upon resume.
- Reporting progress and estimated time remaining.

Never kill a process mid-transaction unless required to protect the system. If forced to cancel, verify whether the transaction rolled back or committed and confirm checkpoint state before restarting.

### 10.3. Estimating Time Remaining

With `N_remaining` records left and recent effective throughput `R_recent`:

\[
ETA=\frac{N_{remaining}}{R_{recent}}
\]

Compute throughput over a sufficiently long window rather than just the latest batch when data distributions vary. Present ETA as an estimate with uncertainty and update it as workload or capacity changes.

## 11. Rollback, Forward-Fix, and Application Compatibility

Not every migration has a fast or safe rollback.

### 11.1. Distinguishing Schema and Data Rollback

DDL rollback may require reverse statements, which themselves can take locks or trigger table rewrites. Data rollback may require stored old values, yet records updated by the application after the migration may not revert cleanly.

For long migrations, forward-fix is often more practical than full rollback: patching logic or continuing transformation from the current state. The plan must clarify conditions for choosing rollback, forward-fix, or restore.

### 11.2. Expand-and-Contract Reduces Deployment Risk

Keep the legacy schema functional while the new application deploys and backfill runs. Only remove old columns/constraints after:

- No old instances or consumers remain.
- All data is backfilled and validated.
- Traffic has switched to the new path.
- Dashboards confirm zero legacy schema access.
- Approvals and recovery plans are in place if contraction fails.

### 11.3. Backup and Restore Do Not Replace a Rollback Plan

Backups are vital protection, yet restoring an entire database can incur long downtime and lose valid writes occurring after the snapshot. Verify RPO/RTO, point-in-time recovery capability, restore duration, and post-restore reconciliation procedures. Never cite "we have backups" as sole proof that a migration can be rolled back.

## 12. Example: Backfilling a Status Column

Suppose the `orders` table has 24 million rows, and 7.2 million rows still need `normalized_status` populated. The current application reads `status`; the new version reads the new column when populated and falls back during transition.

### 12.1. Initial Calculations

Benchmarking on a data copy yields:

| Run | Batch Size | Concurrency | Throughput | API p99 | DB/Replica |
|---|---:|---:|---:|---:|---|
| A | 1,000 | 1 | 2,500 rows/s | 310 ms | DB CPU 42%, lag 1 s |
| B | 2,000 | 2 | 5,200 rows/s | 340 ms | DB CPU 55%, lag 3 s |
| C | 4,000 | 4 | 6,000 rows/s | 620 ms | DB CPU 78%, lag 35 s |
| D | 8,000 | 8 | 6,300 rows/s | 1,450 ms | DB CPU 92%, lag 4 min |

Throughput barely improves from C to D while p99 and replica lag worsen dramatically. If the API SLO requires p99 under 700 ms and replica lag under 30 seconds, run D fails. Run B offers a safer starting point; run C would require lower concurrency or rate pacing to keep lag under the threshold.

For 7.2 million rows at 5,200 rows/s, base runtime under B is roughly 1,385 seconds, or 23.1 minutes. The actual plan must add validation, pauses, catch-up, and headroom, sizing a longer window based on the conservative scenario.

### 12.2. Rollout Strategy

1. Add the new column compatibly with the running application.
2. Deploy code capable of reading both columns while writing according to defined rules.
3. Run backfill by primary key range, initially batch size 2,000 and concurrency 2.
4. Commit each batch, persist checkpoint, and monitor p99/DB/replica lag.
5. Pause if a stop condition triggers; resume from checkpoint once capacity stabilizes.
6. Reconcile counts, statuses, and checksums/sample records per rules.
7. Canary the new read path and observe SLIs.
8. Contract the legacy column only in a separate release once no old consumers remain.

This example merely illustrates how to interpret benchmark results. These numbers are not recommended thresholds or settings for any specific database.

## 13. Metrics, Dashboards, and Alerting

Migrations require dedicated dashboards linked to service health dashboards.

| Group | Metrics | Meaning |
|---|---|---|
| Progress | Rows scanned/updated/skipped, batches completed, checkpoint | Actual progress |
| Throughput | Rows/s, batch duration, ETA | Speed and remaining time |
| Locks | Lock waits, blocked sessions, transaction age, deadlocks | Contention impact |
| Database | CPU, active sessions, query latency, IOPS, free disk | Capacity and saturation |
| Log/replication | WAL/binlog rate, replica lag, CDC offset lag | Ability to keep up with changes |
| Application | SLI success/latency, pool waits, timeouts, error rate | User impact |
| Runtime | CPU throttling, memory, GC, threads/queues | Load on worker runtime |
| Safety | Batch failures, row count mismatches, retries, pause count | Job safety |

Key alerts include lock waits over threshold, blocked user queries, rising replica lag, log disk filling, p99/error rate degradation, batch failures, or ETA exceeding the approved window. Alerts need owners, severities, dashboards, and runbooks.

Do not display only completion percentage. A migration at 99% may be stuck on critical failing rows; a migration at 20% may already be causing unacceptable impact. Read progress alongside correctness and capacity.

## 14. Runbook When a Migration Slows Down or Causes Contention

The runbook should help responders diagnose whether a migration is slow due to low throughput, lock waits, I/O, logs, replicas, or application impact.

Investigation sequence:

1. Identify migration ID, release, owner, checkpoint, and active batch.
2. Check service SLIs and affected user scope.
3. Compare current throughput against benchmark and approved ETA.
4. Inspect active transactions, lock holders/waiters, deadlocks, and query durations.
5. Check DB CPU, I/O, connections, memory, disk, and transaction logs.
6. Check replica/CDC lag and downstream queues.
7. Review batch size, worker concurrency, retries, and anomalous data.
8. Pause the job at a batch boundary if a stop condition triggers.
9. Record checkpoint, committed batches, and errors needing remediation.
10. Lower concurrency/batch size or reschedule after identifying root cause.
11. Resume per runbook, monitoring SLIs and validation.
12. Document decisions, config adjustments, and post-migration results.

### 14.1. Symptoms and Remediation

| Symptom | Possible Cause | Remediation |
|---|---|---|
| DDL waits long before starting | Older transaction holds metadata lock | Identify blocker, assess transaction, apply approved lock timeout |
| User queries queue up | Migration holds locks or saturates I/O | Pause migration, isolate blocker or resource bottleneck |
| Throughput degrades over time | Cold cache, log flush, replica lag, contention, or harder data | Measure layer by layer, throttle rate, tune batches |
| Deadlocks increase | Conflicting lock ordering, long transactions | Reduce concurrency, stabilize key ordering, bounded retry |
| Replica lag climbs rapidly | Log generation exceeds apply rate | Throttle migration, watch disk/log retention and consumers |
| Disk/temp space drops sharply | Index build, sort, or large logs | Pause before exhausting reserve, assess cleanup and storage |
| API p99 spikes while DB CPU is low | Lock waits, pool waits, or thread contention | Check blockers, pools, thread dumps, and query paths |
| Migration restarts | Missing checkpoints or non-idempotent job | Stop, verify committed state, resume via record ledger |

Never kill a blocker or terminate a session based solely on transaction age. Check its owner, impact, and rollback cost before intervening. A long transaction could be a backup, another migration, or a critical business operation.

## 15. Migration Plan Record

Every production migration should have a reviewable record:

| Field | Contents |
|---|---|
| `migration_id` | Unique identifier |
| Purpose | Reason and expected outcome |
| Owners | Service Owner, DBA/Data Owner, operator, and approver |
| Engine/version | Database engine, version, topology, and storage |
| Scope | Schema/table/partition, row count, and data range |
| Operation | DDL, backfill, cleanup, index/constraint, or transform |
| Compatibility | Application versions allowed in each phase |
| Estimate | Expected/conservative duration, throughput, and assumptions |
| Lock analysis | Lock modes/phases, blocker risk, timeouts, and deadlock handling |
| Capacity budget | CPU, I/O, connection, log, disk, and replication budgets |
| Batch strategy | Batch size, concurrency, pacing, checkpoints, and retries |
| Stop conditions | SLI, lock, lag, disk, and error thresholds |
| Recovery | Pause/resume, rollback, forward-fix, restore, and reconciliation |
| Verification | Row counts, checksums, invariants, query plans, and app tests |
| Evidence | Benchmarks, dashboards, test results, and approvals |

### 15.1. Reference YAML Template

```yaml
migration:
  id: MIG-ORDERS-004
  service: order-service
  owner: "[service owner]"
  database:
    engine: "[engine and version]"
    topology: "[primary/replica topology]"
  operation:
    type: data_backfill
    table: orders
    target_column: normalized_status
    estimated_rows: 7200000
  estimate:
    benchmark_rows_per_second: 5200
    expected_duration: "[measured and reviewed estimate]"
    conservative_duration: "[conservative estimate]"
    assumptions: "[data distribution, traffic and storage assumptions]"
  execution:
    batch_size: 2000
    concurrency: 2
    ordering: primary_key_ascending
    checkpoint: durable_batch_checkpoint
    idempotent: true
  controls:
    max_lock_wait: "[approved threshold]"
    max_replica_lag: "[approved threshold]"
    stop_on_sli_degradation: true
    stop_on_unexpected_row_count: true
  recovery:
    pause_at_batch_boundary: true
    resume_from_checkpoint: true
    strategy: forward_fix_or_approved_rollback
  verification:
    row_count_check: true
    invariant_check: true
    application_canary: true
```

This template only illustrates structure; actual values must come from real benchmarks and policies. Do not treat `idempotent: true` as proof unless the code has been tested on re-execution after a commit or crash.

## 16. Integrating Migration Estimates and Impact into ORR

Reviewers must verify the migration can finish inside the approved window without pushing the service past risk thresholds.

| ORR Question | Evidence to Inspect |
|---|---|
| Are scope and target data counts reliable? | Row counts, sizes, data distributions, and scope queries |
| Is duration estimated from measured throughput? | Benchmark reports, batch timings, expected/conservative ETAs |
| Is lock behavior understood for the engine/version? | Lock analysis, DDL phases, tests with concurrent transactions |
| Are transactions/batches bounded? | Batch design, lock duration, checkpoint and retry tests |
| Does total load fit within the capacity budget? | CPU/I/O/log/disk/connection/replication measurements |
| Are critical workload SLIs protected? | Baselines, stop thresholds, dashboards, and load tests |
| Can it pause/resume safely? | Crash/restart tests, checkpoint and idempotency evidence |
| Are rollback/forward-fix paths feasible? | Recovery plan, compatibility phases, and restore/compensation tests |
| Does validation prove data correctness? | Row counts, checksums, invariants, and reconciliation results |
| Are owners and decision authorities clear? | Approvals, on-call coverage, DBA/Data Owner, and runbooks |

Release-blocking conditions include: unknown DDL lock behavior; projected runtime exceeding the window without a splitting strategy; total log/disk/connection demand exceeding capacity; potential SLI violations without stop controls; or inability to resume/recover partial states. Exceptions require authorized sign-off, mitigations, and an expiration date.

## 17. Common Pitfalls

| Mistake | Consequence | Remedy |
|---|---|---|
| Estimating from row counts without benchmarks | Ignores indexes, logs, I/O, and contention | Measure throughput on equivalent data and topology |
| Committing to peak throughput | Actual runtime overruns the window | Use effective throughput and conservative estimates |
| Running one huge transaction | Long locks, heavy rollbacks, and log growth | Batch with checkpoints where semantics allow |
| Assuming online DDL acquires no locks | DDL waits on metadata or hits strong lock phases | Inspect every phase for the engine/version |
| Raising concurrency on a saturated DB | Deadlocks, lock waits, and p99 climb | Identify bottlenecks and preserve headroom |
| Ignoring replication/CDC | Replicas and downstream consumers fall behind | Set lag budgets and throttle by lag |
| Omitting autoscaling/rollout surges | Total connections and load exceed projections | Count all replicas and migration workers |
| Lacking checkpoints | Crashes force full re-runs or skip rows | Use durable checkpoints and idempotency |
| Untested partial states | Apps misread mixed old/new data | Use expand-and-contract and compatibility tests |
| Relying on backups to claim rollback | Restores are slow and lose newer updates | Separate rollback, forward-fix, and restore; rehearse |
| Missing stop conditions | Migration keeps running past SLI or disk limits | Enforce auto-pause/stop or owner-driven runbook |

## 18. Migration Assessment Completion Criteria

A plan is ready for ORR when:

1. Migration type, schema/data scope, and dependencies are clearly defined.
2. Row counts, data sizes, indexes, constraints, and workload baselines are collected.
3. Duration is estimated from measured throughput with expected and conservative scenarios.
4. Lock modes, lock durations, metadata locks, transactions, and deadlock behavior are verified per engine/version.
5. CPU, I/O, log, disk, memory, connection, and replication loads fit within capacity budgets.
6. Batch size, concurrency, throttling, and checkpointing are tested.
7. Critical workload SLIs/SLOs have stop thresholds and dashboards.
8. Safe pause/resume, idempotency, and partial-progress handling exist.
9. Applications remain compatible with schema/data across phases; expand-and-contract is used where needed.
10. Rollback, forward-fix, restore, and reconciliation are distinguished with proven feasibility.
11. Validation verifies row counts, values, invariants, and consumer/downstream states.
12. Owners, approvers, runbooks, and deployment windows are confirmed.

Estimating duration, locks, and generated load helps teams choose migration strategies aligned with production capacity rather than merely optimizing script runtime. With benchmarks, resource bounds, stop conditions, and clear recovery mechanisms, ORR can evaluate risk on evidence and approve deployments with higher confidence.
