# Transaction Size, Ingestion Rate, and Pressure on Replicas

An ingestion stream can write very quickly to the primary server yet still slow down the overall system if transactions are too large, logs grow rapidly, or replicas cannot keep up. Conversely, splitting every write into tiny transactions generates excessive commits, round trips, and log synchronization overhead. Optimizing the write path therefore requires balancing three factors: **transaction size**, **data ingestion rate**, and **replica log receipt and apply capacity**.

In database performance tuning, row count per batch is not an isolated target. Measure log bytes generated, lock hold duration, commit duration, replica apply rate, read query latency, and error recovery behavior. A well-chosen batch is large enough to amortize overhead, small enough to bound rollbacks and lock durations, and paced so log generation does not exceed the sustainable capacity of the replication pipeline.

This lesson explains the relationship among transaction size, bulk loads, logs, and replication lag; how to choose batch sizes; how to run batched ingestion with safe checkpoints and retries; which metrics to monitor on primary and replicas; and a workflow for benchmarking and rate throttling.

## 1. Three Quantities to Optimize Together

### 1.1. Transaction Size

Transaction size can be measured in multiple ways:

- Rows inserted, updated, or deleted.
- Total bytes of changed data.
- Bytes of WAL, redo log, or transaction log generated.
- Elapsed time from `BEGIN` to `COMMIT`.
- Number of pages, index entries, and objects modified.
- Number of locks or resources held throughout the transaction.

Two transactions both writing 10,000 rows can carry vastly different costs. Rows with large JSON payloads, many indexes, triggers, or foreign keys generate far more log volume and I/O than a narrow integer table.

### 1.2. Data Ingestion Rate

Ingestion throughput can be expressed as:

- Rows/second: rows written per second.
- Bytes/second: incoming data volume per second.
- Commits/second: completed transactions per second.
- Log bytes/second: WAL, redo, or transaction log generated per second.

Rows/second is useful when comparing identically structured batches. When payloads or index counts vary, log bytes/second and I/O usually reflect actual pressure better.

### 1.3. Replica Catch-Up Capacity

Replicas must receive, store, and apply changes emitted by the primary. Depending on architecture, they receive a WAL stream, binlog, transaction log, or redo records, write the log to disk, and apply changes to data.

If the primary generates logs faster than a replica can process them over a sustained period, a backlog builds up. This backlog is commonly called replication lag, though you must distinguish:

- **Transport/send lag:** logs have not finished transmitting to the replica.
- **Receive/flush lag:** the replica received logs but has not durably flushed all of them.
- **Apply/replay lag:** logs are received, yet the replica has not finished applying them to readable data state.

A system can show low send lag while suffering high apply lag. Looking at a single aggregate lag figure can hide the true bottleneck.

## 2. Why Both Overly Small and Overly Large Transactions Are Costly

### 2.1. Overly Small Transactions

If every transaction writes only a few rows, the system pays per-transaction overhead for each:

- Opening and closing the transaction.
- Sending `COMMIT` over the network.
- Flushing or syncing logs per durability policy.
- Executing constraint checks, triggers, and bookkeeping.
- Writing metadata and updating transaction state.
- Emitting many small log messages or groups for replication.

On workloads with noticeable commit latency, many tiny transactions cap throughput even when total rows written stays constant. If the application sends individual `INSERT` statements over the network, round trips can become the bottleneck.

### 2.2. Overly Large Transactions

A long-running transaction modifying too many rows can:

- Hold row locks, key locks, or synchronization primitives longer.
- Increase blocking of concurrent read/write queries and deadlock risk.
- Generate massive WAL/redo/transaction log volume.
- Strain the buffer pool, memory, checkpoints, and I/O.
- Make rollbacks slow if a failure occurs near the end.
- Pin older data versions longer in MVCC engines.
- Create one huge unit of work that replicas must process or commit along transaction boundaries.
- Lengthen crash recovery and complicate finding a clean resume point.

A giant transaction may write quickly in an isolated run yet degrade system-wide p95/p99 when running alongside normal read/write traffic.

### 2.3. Transaction Size Is Not Just Row Count

When picking batch size, consider row width and total change volume. Updating a single small column on a heavily indexed table can generate hefty logs because every affected index must be maintained. Deleting a parent row can trigger checks or cascades across many child rows. Triggers can write additional data to other tables.

Therefore, measure both row count and log bytes for sample batches. If row sizes vary across inputs, a fixed 5,000-row batch may produce a small transaction in one run and a massive transaction in another.

## 3. Relationship Between Log Generation Rate and Replication Lag

Log backlog growth can be modeled simply:

**Backlog growth rate ≈ primary log generation rate − replica apply rate.**

If the primary generates 80 MB of log per second while the replica applies 60 MB per second under the same conditions, the backlog grows by roughly 20 MB per second. If that gap persists, the replica falls steadily further behind.

When the primary pauses or slows down, the replica can catch up provided its apply rate exceeds incoming new log generation. Approximate catch-up time depends on the current backlog divided by the replica's spare apply headroom:

\[
T_{catchup}\approx\frac{B}{R_{apply}-R_{new}}
\]

Here `B` is the log backlog, `R_apply` is the apply rate, and `R_new` is the ongoing rate of new log generation. This formula is an approximation: logs may be compressed, contain huge transactions, vary by operation mix, and replicas remain subject to I/O, CPU, checkpoints, or read-query conflicts.

Example:

- Current backlog: 12 GB.
- Replica apply capacity: 120 MB/s.
- Ongoing primary generation: 80 MB/s.
- Spare headroom: 40 MB/s.

Theoretical catch-up time is roughly 12 GB divided by 40 MB/s, or around 5 minutes if rates remain steady with no other interference. If `R_apply` does not exceed `R_new`, the replica cannot catch up while the primary continues running at that pace.

Keep in mind that accelerating primary ingestion does not always increase useful system-wide throughput. If the replica is the slowest link, pushing harder simply inflates backlog and read staleness.

## 4. How Large Transactions Impact Replicas

Replicas typically receive log records in the order required by the replication system. How they apply changes depends on technology:

- Physical/log shipping transmits and replays changes at the log or page-record level.
- Logical replication typically streams logical changes per table and transaction.
- Some systems support parallel apply while still respecting ordering constraints, conflicts, and commit boundaries.

A massive transaction generates large log volume and stretches processing time before replica state reflects the changes. Under logical apply, a single transaction spanning many rows can demand heavy replica work and run into worker limits, transaction ordering constraints, or conflicts.

### 4.1. Large Transactions and Replica Reads

Applications reading from replicas may observe data lagging behind the primary. For reports or status screens, this causes:

- Newly written rows not yet appearing when immediately queried on a replica.
- Stale balances or status displays.
- Reports reflecting partial new data if different tables or transactions apply at different times.
- Elevated read latency during bulk loads.

If business logic demands read-after-write consistency, applications can route reads to the primary temporarily, use mechanisms to wait for a replica to reach a target log position where supported, or route by session consistency. Never assume replicas update instantaneously.

### 4.2. Large Transactions and Apply Limits

Some replication engines apply independent transactions in parallel, yet dependent or conflicting transactions must wait. A giant transaction can occupy an apply worker or apply resources longer, stalling subsequent changes behind it.

Splitting one large job into smaller transactions lets replicas apply chunks sooner, though it changes job atomicity. If business logic requires all data to appear simultaneously, use staging and a controlled publish/merge step rather than committing partial chunks directly into live tables.

## 5. Choosing Batch Size From Measurements

No fixed row count fits every table. Choose batch size based on row width, indexes, commit speed, lock duration, log generation, and replica capacity.

### 5.1. Start With Small, Controlled Batches

A practical strategy is picking a modest starting batch, measuring duration and log volume, and scaling up gradually. For instance, test 500, 1,000, 2,000, and 5,000 rows if data and environment permit. These levels are illustrative starting points, not universal recommendations.

At each level, record:

- Row count and input bytes.
- Elapsed time from transaction start to commit.
- Rows/second and log bytes/second.
- Retries, deadlocks, or lock waits.
- CPU, memory, I/O, and log flush latency.
- Replica send/receive/apply lag.
- Latency of concurrent read and write queries.

### 5.2. Use Both Row Limits and Time Limits

Row-count-only batch limits can be unsafe when payload sizes fluctuate. Stop a batch when any of these limits is reached:

- Maximum row count reached.
- Estimated byte limit reached.
- Maximum transaction elapsed time reached.
- Allowed log or backlog threshold reached.

For example, a job might commit every 2,000 rows or after 2 seconds of transaction time, whichever comes first. Calibrate actual thresholds from measurements and system targets.

### 5.3. Never Optimize for Peak Raw Speed Alone

Larger batches may lift single-threaded benchmark throughput while causing:

- Higher p99 commit latency.
- Sustained growth in replica apply lag.
- More lock waits and deadlocks.
- Slowed OLTP queries due to I/O or cache pressure.
- Expensive rollbacks and retries.

Pick a batch size that achieves sustainable throughput while keeping replica lag and co-located query latency within acceptable bounds.

## 6. Bulk Loads and Ingestion Methods

When loading large volumes, using the DBMS's bulk load mechanisms is usually far more efficient than sending individual `INSERT` statements. Bulk tools cut round trips, batch work, and optimize the write path.

| DBMS | Common Mechanisms | Key Things to Check |
|---|---|---|
| PostgreSQL | `COPY FROM`, `INSERT ... SELECT`, multi-row `INSERT` | WAL, triggers/constraints, index maintenance, transaction size, and replication slots |
| MySQL/InnoDB | `LOAD DATA`, multi-row `INSERT`, `INSERT ... SELECT` | Redo/undo, binlog, autocommit, secondary indexes, and replica apply |
| SQL Server | `BULK INSERT`, `bcp`, `SqlBulkCopy` | Recovery model, minimal logging prerequisites, lock behavior, transaction log, and Availability Groups |
| Oracle | SQL*Loader, direct-path insert, `INSERT ... SELECT` | Direct-path restrictions, redo/undo policy, indexes, constraints, and Data Guard apply |

Bulk load does not mean zero logging or skipping constraints. Logging levels, atomicity, locking, and replication depend on mode, version, recovery configuration, and operation type.

### 6.1. PostgreSQL COPY

Example streaming or file load:

~~~sql
COPY staging_events (event_id, tenant_id, occurred_at, event_type)
FROM STDIN
WITH (FORMAT csv, HEADER true);
~~~

`COPY` generally slashes overhead compared to individual `INSERT`s. Loading directly into a table tracked by logical/physical replication still generates WAL and affects replicas. Measure WAL generation, replication lag, and slot disk retention.

### 6.2. MySQL LOAD DATA

`LOAD DATA` loads many rows more efficiently than single `INSERT`s. Check transaction configuration, autocommit, binlog format, index maintenance, and replica apply capacity. Disabling `unique_checks` or `foreign_key_checks` should only occur when a verified validation and post-load reconciliation workflow exists; never treat it as a default trick.

### 6.3. SQL Server Bulk Loads

`BULK INSERT`, `bcp`, or `SqlBulkCopy` can speed up ingestion. Minimal logging eligibility depends on recovery model, `TABLOCK`, table layout, indexes, and other rules. Never assume every bulk load is minimally logged or spares the transaction log. Monitor log reuse, log backups, and replica/Availability Group queues.

### 6.4. Oracle Direct-Path Loads

SQL*Loader or direct-path inserts use a different write path from conventional inserts. Redo, undo, constraint, trigger, and Data Guard behavior depend on mode and settings. Check version documentation before selecting `NOLOGGING` or reduced-logging options; reducing logging can impair recoverability and standby databases.

## 7. Batching While Preserving Correctness

Splitting a large transaction into smaller transactions bounds resource holds, but alters business semantics. If batch 1 commits and batch 2 fails, batch 1's data is already persisted.

Before splitting into batches, establish:

- Must the entire job be strictly atomic?
- Is partial data visibility acceptable during ingestion?
- How do you detect whether a batch already committed?
- How do you retry if the connection drops right after commit before the application receives acknowledgement?
- How do you prevent duplicate writes on retry?
- How do you recover or compensate if a later batch fails?

### 7.1. Key-Based Checkpointing

A job can record the last successfully processed key. For example, loading by ascending `event_id` ranges:

~~~sql
INSERT INTO target_events (event_id, tenant_id, occurred_at, event_type)
SELECT event_id, tenant_id, occurred_at, event_type
FROM staging_events
WHERE event_id > :last_committed_id
  AND event_id <= :batch_end_id
ORDER BY event_id;
~~~

After the transaction commits, update the corresponding checkpoint. Checkpoints must be persisted consistently with the batch: if data commits without the checkpoint committing, the next run may replay the batch; if the checkpoint updates before the data, the job may skip records.

A safe approach updates data and the checkpoint inside the same transaction when both live in the same database and commit boundary. If the checkpoint lives in an external system, design idempotency or an appropriate coordination protocol.

### 7.2. Idempotency and Duplicate Prevention

Retries must never produce wrong results. Common techniques:

- Stable unique key on the business key or `event_id`.
- `INSERT ... ON CONFLICT`/`UPSERT` with clear update rules.
- Staging tables tracking `batch_id` and processing state.
- Recording each committed batch under an idempotency key.
- Reconciling row counts and range checksums after ingestion.

Never apply `UPSERT` blindly. If a retry overwrites newer data with older data, valid updates can be lost. Conflict rules must rely on versions, business timestamps, or an authoritative source.

### 7.3. Staging Then Publishing

When readers must see the dataset appear complete, load into staging first, validate data, and transition it to live state via a small publish step. Depending on DBMS, use staging tables, partition exchange/switch, metadata flags, or a final transaction.

Staging does not guarantee atomic publishing automatically. Verify how data moves, indexes, constraints, permissions, and replication behave in your specific DBMS.

## 8. Indexes, Constraints, and Triggers Increase Ingestion Cost

Each written row triggers work beyond writing heap or clustered storage:

- Maintaining each secondary index.
- Checking unique constraints.
- Validating foreign keys.
- Firing triggers.
- Updating materialized views or audit tables.
- Generating WAL/redo/transaction logs for all related changes.

When a table carries many indexes, bulk loads can be limited by index maintenance rather than input reading speed.

### 8.1. Loading Into Staging Then Building Indexes

For new tables or large datasets, loading into staging first and creating indexes afterward can help. Building an index in one pass is often faster than maintaining it row by row during ingestion.

Trade-offs exist:

- While loading, data lacks indexes for querying.
- Building indexes afterward consumes heavy CPU, memory, and I/O.
- Locks or maintenance windows may arise.
- Unique/FK constraints must be validated before publishing.
- Replication must still absorb data changes and potentially DDL/index builds depending on DBMS.

Never drop indexes on a live workload-serving production table just to speed up one load without evaluating dependent queries and rebuild durations.

### 8.2. Load Order and Foreign Keys

With parent-child relationships, loading parent tables before child tables reduces referential errors. If temporarily deferring constraints or using bulk-specific options, run a full referential validation step afterward and understand DBMS limitations.

## 9. Lock Duration and Impact on Live Workloads

Long transactions hold locks longer. Impact depends on isolation level, operation type, and DBMS:

- `UPDATE`/`DELETE` holds row/key locks on modified rows until commit or rollback in many DBMSs.
- DDL or partition operations can acquire broader locks.
- Range scans or predicate locks under certain isolation levels can block concurrent operations.
- Long transactions under MVCC pin old snapshots, delaying old row-version cleanup or vacuum/purge.

When bulk loads run alongside OLTP, measure:

- Lock wait time and blocked sessions.
- Deadlock frequency.
- Transaction age and lock hold duration.
- Query latency of regular read/write workloads.
- Bloat, undo history, or version store growth if applicable.

Batching releases locks after each commit, though concurrent transactions may observe partial progress. Choose commit boundaries to match business semantics.

## 10. Log Pressure, Checkpoints, and Storage Capacity

The primary must write enough logs to satisfy durability and replication. Rapid log growth during bulk loads can cause:

- Expanding log files or WAL segments.
- More frequent checkpoints or write bursts.
- Higher log flush latency.
- Saturated disk bandwidth.
- Log backups or archiving falling behind.
- Growing replication backlogs.
- Unreclaimable logs pinned by replicas, slots, or backups.

Each DBMS manages logs differently:

- PostgreSQL uses WAL; replication slots retain WAL not yet confirmed by consumers, growing `pg_wal` disk usage.
- MySQL uses redo logs for crash recovery and binary logs for replication/PITR—two distinct log streams with different purposes.
- SQL Server uses the transaction log and log backups; Availability Groups track separate send and redo queues.
- Oracle uses redo logs and archive logs; Data Guard tracks transport/apply lag and standby redo processing.

Never manually delete log files to free disk space. Identify why logs cannot be recycled and resolve it using proper DBMS administrative procedures.

## 11. Measuring Replication Lag Properly

A single time-lag metric rarely captures the full backlog picture. Monitor both log positions and queues:

- Log position or sequence on primary and replicas.
- Unsent log bytes.
- Received but unflushed bytes.
- Flushed but unapplied/unreplayed bytes.
- Send, receive, and apply latencies.
- Log generation rate vs. apply throughput.
- Queue sizes and growth/drain trends over time.

### 11.1. PostgreSQL

Common observation sources:

- `pg_stat_replication`: WAL sender state and standby write/flush/replay positions.
- `pg_replication_slots`: `restart_lsn` and `confirmed_flush_lsn` for each slot; slots can pin WAL needed by consumers.
- `pg_stat_wal` or version-specific WAL metrics.
- `pg_stat_database` and `pg_stat_io` in supported versions for I/O visibility.

`write_lag`, `flush_lag`, and `replay_lag` reflect recent latency across WAL milestones under certain conditions; they do not always equal the time required for a replica to clear an entire backlog. Track LSN distance alongside WAL generation/apply trends.

### 11.2. MySQL

Common sources include `SHOW REPLICA STATUS` and Performance Schema replication tables depending on version. Monitor:

- Source log position and replica executed position.
- Relay log disk usage.
- Replica SQL/applier worker status.
- Worker queues or transaction apply bottlenecks.
- `Seconds_Behind_Source` if available, without treating it as the sole metric.

`Seconds_Behind_Source` can misrepresent the true backlog in several states, notably when replication stops, clocks skew, or a worker is busy applying a huge transaction.

### 11.3. SQL Server

For Always On Availability Groups, monitor log send queue, redo queue, log send rate, and redo rate via the appropriate Dynamic Management Views. A rising send queue indicates logs have not shipped/synced to the secondary; a rising redo queue indicates the secondary received logs faster than it can redo them.

### 11.4. Oracle

For Data Guard, monitor transport lag and apply lag alongside archive/redo apply status. Distinguish logs not yet shipped to standby from logs received but not yet applied.

View and column names vary across versions, privileges, and configurations. Consult official documentation for your running DBMS version.

## 12. Throttling Ingestion Rate (Backpressure)

An ingestion job should be able to slow down or pause when the primary or replicas come under pressure. This is backpressure: adjusting producer speed to match consumer capacity and resource limits.

A straightforward policy might:

- Increase batch size when commits are fast, logs are steady, and replica lag is low.
- Hold batch size steady when target throughput is met and latency stays flat.
- Reduce batch size or worker count when apply lag rises continuously.
- Pause when backlog breaches thresholds, log disk nears capacity, or OLTP queries suffer.
- Resume once replicas catch up and resources return to safe levels.

Example throttling logic:

~~~text
if replica_apply_lag > high_threshold:
    reduce_workers()
    reduce_batch_size()
    wait_for_lag_to_fall()
elif replica_apply_lag < low_threshold
     and primary_resources_are_healthy:
    increase_batch_size_gradually()
else:
    keep_current_rate()
~~~

Thresholds must align with SLOs and real capacity. Use hysteresis or separate high/low thresholds to prevent rapid oscillation. Bound step changes and enforce a tested maximum rate.

If replicas serve critical read traffic, lag thresholds must reflect application data-freshness requirements, not merely remaining log disk space.

## 13. Example: Checkpointed Batch Ingestion

Suppose 10 million events must load from staging into a target table. Each batch selects an ascending `event_id` range, committing data and its checkpoint inside the same transaction.

Illustrative PostgreSQL example:

~~~sql
BEGIN;

INSERT INTO target_events (
    event_id,
    tenant_id,
    occurred_at,
    event_type
)
SELECT
    event_id,
    tenant_id,
    occurred_at,
    event_type
FROM staging_events
WHERE event_id > :last_committed_id
  AND event_id <= :batch_end_id
ORDER BY event_id
ON CONFLICT (event_id) DO NOTHING;

UPDATE load_jobs
SET last_committed_id = :batch_end_id,
    updated_at = CURRENT_TIMESTAMP
WHERE job_id = :job_id;

COMMIT;
~~~

This is a conceptual pattern; adapt parameter syntax and checkpoint tables to your application. When using `ON CONFLICT DO NOTHING`, define rules for duplicate keys carrying differing content. Never blindly assume every conflict represents an identically loaded row.

Workflow:

1. Read the last committed checkpoint.
2. Pick `batch_end_id` bounded by row count, bytes, or elapsed time.
3. Write data and update the checkpoint in the same transaction.
4. Commit.
5. Record rows/s, log bytes, commit latency, and replica lag.
6. Adjust batch size or worker count via backpressure.
7. On job restart, resume from the checkpoint and keep retries idempotent.

If source data lacks a monotonic key or can arrive late, use another stable cursor, a watermark paired with source state, or a batch manifest table. Never use `OFFSET` on an unordered `SELECT` as a checkpoint.

## 14. Reading Load and Latency Under Concurrency

Bulk loads rarely run in isolation. They compete with OLTP workloads for CPU, memory, disk bandwidth, log flushes, buffer cache, and workers.

When increasing loader workers:

- Throughput may rise initially by utilizing multiple CPUs and I/O channels.
- Beyond a point, log devices or data devices saturate.
- More concurrent transactions raise lock contention and memory pressure.
- Replica apply may not parallelize equally.
- Read query and commit p95/p99 may degrade even while job rows/second looks high.

Benchmark with representative background load. A bulk load test on an idle server cannot accurately predict production impact.

### 14.1. Choosing Worker Count

Start with few workers, scale up gradually, and watch throughput alongside queues. When adding workers fails to raise log bytes/s while lock waits or I/O queues grow, extra workers bring no further benefit.

### 14.2. Avoiding Overlapping Batches on the Same Data Region

If workers concurrently modify the same hot keys or partitions, they contend on locks and page latches. Partitioning work by independent key ranges or partitions lowers overlap, provided you avoid skew and preserve constraint order.

### 14.3. Keep Transactions Short During Coordination Steps

Never hold transactions open while reading files, calling APIs, or waiting on other workers. Prepare data outside transactions; keep transactions open strictly for writing data and updating checkpoints.

## 15. Synchronous vs. Asynchronous Replication Differences

### Asynchronous Replication

The primary commits before replicas confirm receipt or application of logs. This shields commit latency from direct replica speed dependencies, yet replicas can lag behind and lose unshipped changes if the primary fails, depending on failover rules.

During bulk loads, primary throughput can easily exceed replica apply capacity. Throttle ingestion so backlogs do not outgrow storage capacity or freshness targets.

### Synchronous Replication

Some configurations require the primary to wait for replicas to acknowledge log receipt or durable flush before committing. This boosts durability and cuts data loss in certain failure modes, while coupling commit latency to network RTT and replica health.

Distinguish log receipt, log flush, and log apply confirmations. A replica confirming a flush has not necessarily finished applying changes for read queries to observe them.

Never switch between synchronous and asynchronous modes merely to speed up ingestion without evaluating RPO, RTO, failover, and freshness requirements. This is a data-durability architecture decision.

## 16. Failure Patterns and Diagnostics

| Symptom | Possible Causes | Next Checks |
|---|---|---|
| Commit latency climbs with large batches | Log flushes, lock duration, checkpoints, or transaction bookkeeping | Measure commit duration, log flush latency, and lock waits |
| Primary writes fast while replica lag climbs | Log generation exceeds apply throughput | Compare log bytes/s against apply rate and backlog trend |
| Log disk usage grows rapidly | WAL/binlog/transaction log retained or unrecycled | Check backups, replication slots, archiving, and log reuse waits |
| Replica receives logs fast yet read data stays stale | Slow apply/redo or huge open transactions | Compare receive/flush position against replay/apply position |
| Throughput stalls when adding workers | I/O, log device, locks, or replica became the ceiling | Measure queue depth, wait events, CPU, and apply workers |
| Retries create duplicate data | Non-idempotent batches or inconsistent checkpoints | Audit unique keys, batch manifests, and commit boundaries |
| Bulk load slows down OLTP | Buffer, CPU, I/O, log flush, or lock contention | Compare OLTP p95/p99 before, during, and after load |
| Prolonged rollbacks | Transaction modifies too many rows | Measure rollback duration and split work along business boundaries if allowed |

## 17. Benchmarking and Tuning Workflow

1. **Choose a representative workload.** Define data source, row count, row width, indexes, triggers, constraints, and writer count.
2. **Capture baseline.** Measure rows/s, bytes/s, commits/s, log bytes/s, commit latency, CPU, I/O, memory, and replica lag before loading.
3. **Pick initial batch limits.** Bound batches by rows, bytes, and transaction time.
4. **Scale batch size carefully.** Change one factor at a time while holding data, settings, and background load constant.
5. **Scale workers separately.** After settling on a reasonable batch size, sweep worker counts to find sustainable concurrency.
6. **Monitor replicas.** Track send/receive/flush/apply backlogs, log generation, and apply rates.
7. **Monitor co-located workloads.** Record read/write query p95/p99, lock waits, deadlocks, and resource queues.
8. **Test failure scenarios.** Kill jobs mid-batch, drop connections right after commit, retry, and verify zero lost or duplicate records.
9. **Verify recovery.** Confirm logs, backups, archiving, and replicas continue syncing cleanly; check storage headroom.
10. **Select sustainable settings.** Favor steady throughput where replicas keep pace and other workload SLOs hold.

Repeat measurements under identical conditions. If cache warmth or replica state differs across runs, document the context to avoid invalid comparisons.

## 18. Common Mistakes

- **Maximizing rows/second on primary:** high primary speed can balloon replica lag and degrade read queries.
- **Sizing batches by row count alone:** payload size, indexes, and triggers alter log bytes per row.
- **Wrapping an entire job in one transaction:** rollbacks, locks, and apply backlogs become huge.
- **Committing row by row:** commit overhead and round trips overwhelm actual write work.
- **Using savepoints instead of batch commits:** savepoints do not end transactions, release all locks, or split logs into independent replica transactions.
- **Disabling logging or constraints without verification:** risks recoverability or corrupt data.
- **Adding workers indefinitely:** can simply worsen I/O and lock contention.
- **Relying on a single replication lag metric:** distinguish send, receive, flush, and apply.
- **Treating Seconds_Behind_Source or a single time lag as absolute:** metrics have blind spots and must be read alongside log positions, queues, and applier status.
- **Updating checkpoints independently of data without idempotency:** risks skipping or duplicating records on failure.
- **Splitting transactions without checking atomicity:** readers may see half-loaded inconsistent state.
- **Testing bulk loads on idle systems and deploying straight to production:** ignores production resource contention.

## 19. Operational Checklist

- [ ] Measured batch size by row count, log bytes, and transaction duration.
- [ ] Defined bounds for lock duration, rollback time, and commit latency.
- [ ] Measured rows/s, bytes/s, commits/s, and log bytes/s.
- [ ] Separated send, receive, flush, and apply lag.
- [ ] Monitored log backlog and replica catch-up rate.
- [ ] Checked log retention, archiving, backups, and replication slots/queues.
- [ ] Selected DBMS-appropriate bulk loading and verified logging prerequisites.
- [ ] Evaluated index, constraint, trigger, and foreign-key write costs.
- [ ] Verified where transactions can be split while preserving business semantics.
- [ ] Implemented consistent checkpoints, idempotency, and safe retries.
- [ ] Implemented backpressure to throttle or pause when replicas/resources exceed thresholds.
- [ ] Benchmarked with background load and varying concurrency levels.
- [ ] Checked read/write query p95/p99 latency during ingestion.
- [ ] Tested recovery from mid-batch failures and lost commit responses.
- [ ] Reconciled row counts, unique keys, referential integrity, and checksums post-load.

Transaction size, ingestion rate, and replication lag are three sides of the same write path. Overly small transactions create heavy overhead; overly large transactions inflate lock duration, log volume, rollbacks, and apply time; ingestion faster than replica capacity drives continuous backlog growth. Size batches using time, log-byte, and resource measurements, run checkpointed/idempotent batches when business rules allow, and throttle producers to match replica capacity. A sound configuration maintains steady throughput, keeps read/write latency within SLOs, and preserves clear recoverability across the entire system.
