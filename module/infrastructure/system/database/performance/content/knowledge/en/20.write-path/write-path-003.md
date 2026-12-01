# Group Commit and the Impact of Concurrent Write Sessions

## Why Does the Number of Write Sessions Affect Commit Performance?

When a transaction writes data and requests `COMMIT`, the DBMS must ensure that the information needed to recover the transaction is durably recorded according to the active durability policy. In databases using write-ahead logging (WAL) or a transaction log, the corresponding log records must be written and flushed to storage before the system acknowledges the commit under normal synchronous mode.

A log flush incurs a certain latency. If every transaction had to wait for its own dedicated flush, that cost would cap write workload throughput, especially when each transaction modifies very little data. Group commit is a mechanism that lets multiple transactions share a single log flush when their commits arrive close together. Rather than triggering a separate flush per transaction, the DBMS can batch ready commit records into one log flush and acknowledge them only after the required log data is durable.

The number of concurrent write sessions affects how well commit groups form. With only a single session, few commits arrive simultaneously so the opportunity to batch is low. As session count grows, more transactions wait to commit within the same window and a single flush can serve more transactions. However, increasing concurrency does not yield unlimited gains: lock contention, latch contention, CPU, memory, log queues, and I/O can become new bottlenecks. Individual transaction latency can also climb as queues lengthen.

In database performance tuning, distinguish three goals:

- **Throughput:** the number of transactions or commits completed per unit of time.
- **Commit latency:** the time from when the application sends `COMMIT` until it receives acknowledgement.
- **Durability:** the guarantee that an acknowledged transaction survives failures per the DBMS configuration.

Group commit can raise throughput by sharing flush overhead while preserving the configured durability policy. Tuning write concurrency should be grounded in workload measurement, execution plans, log statistics, wait events, and storage behavior—never simply increase connections and assume the system is faster.

## Write-Ahead Log and the Path of a Write Transaction

### Why Is a Transaction Log Needed?

The DBMS must support crash recovery, rollbacks, and consistency. Rather than immediately writing every modified data page to its final location before commit, many DBMSs record a description of changes in a log under the write-ahead logging principle.

The fundamental rule is that required log records must be durably written before the corresponding data pages are written to primary storage. Thus, after a failure, the DBMS can read the log to redo committed changes or undo uncommitted changes depending on engine architecture and recovery state.

Common concepts:

- **WAL / transaction log:** a sequence of records describing changes and information needed for recovery.
- **Log buffer:** a memory region holding log records before they are written to log files.
- **Log flush:** writing the log buffer or ready log records to durable storage.
- **Durable commit:** a commit acknowledged only after the required log reaches the durability level mandated by configuration.
- **Checkpoint:** a recovery point that reduces redo work; checkpoints do not replace log flushes at commit.
- **Log sequence number (LSN) or equivalent log position:** a sequential position identifying log progress; exact naming and details vary by engine.

Logs are typically written sequentially or into sequential log regions. This design lets the database write logs more efficiently than scattering immediate writes across individual data pages. Even so, commit speed still depends on flush latency, log size, batching degree, concurrent transactions, and device capabilities.

### Generalized Commit Path

A write transaction generally goes through the following steps:

1. The application sends an `INSERT`, `UPDATE`, or `DELETE` statement.
2. The DBMS checks constraints, locks, and isolation rules, and applies logical changes.
3. Changes and recovery metadata are generated as log records in the log buffer.
4. The application sends `COMMIT`.
5. The DBMS determines the log position that must be durable for the transaction.
6. A log flush executes, potentially batching log records from multiple waiting transactions.
7. Once the flush satisfies the durability policy, the DBMS marks the transaction committed and returns acknowledgement to the application.

Diagram:

~~~mermaid
flowchart TD
    A[Application sends DML] --> B[Check locks and apply changes]
    B --> C[Create log record in log buffer]
    C --> D[Application sends COMMIT]
    D --> E[Enqueue commit for flush]
    E --> F{Other commits ready?}
    F -->|Yes| G[Batch logs from multiple transactions]
    F -->|No| H[Flush log for current group]
    G --> H
    H --> I{Flush meets durability?}
    I -->|Yes| J[Acknowledge eligible commits]
    I -->|No| K[Keep waiting or report error]
~~~

This is a generalized model. Internal ordering, group formation, number of log writer threads, log writing mechanics, and commit acknowledgement conditions vary across PostgreSQL, SQL Server, MySQL/InnoDB, Oracle, and distributed systems.

### Log Flush vs. Data Page Flush

Synchronous commit typically requires durable log records; it does not mean all modified data pages must be written immediately to data files. Dirty pages can be written later by a background writer, checkpoint, or equivalent mechanism. WAL ensures required logs precede data pages.

Therefore, a transaction can commit quickly even when data pages have not been written to their final locations. On crash, the DBMS uses the log to recover. Do not equate log flushes with checkpoints or data page writes; they are distinct operations and generate distinct wait types.

## How Does Group Commit Work?

### Batching Multiple Commits Into One Flush

Suppose four transactions finish their writes nearly simultaneously. Each has generated log records and requested commit. The DBMS can determine the highest log position requiring flush for the group, write the log once up to that position, and then acknowledge every transaction whose commit record falls inside the durable log range.

Illustrative example:

~~~text
Without grouping:
T1: COMMIT -> flush A -> acknowledge T1
T2: COMMIT -> flush B -> acknowledge T2
T3: COMMIT -> flush C -> acknowledge T3
T4: COMMIT -> flush D -> acknowledge T4

With group commit:
T1: COMMIT ----\
T2: COMMIT -----+-> one log flush -> acknowledge T1, T2, T3, T4
T3: COMMIT -----+
T4: COMMIT ----/
~~~

Group commit reduces the number of flushes required per transaction. It does not eliminate the requirement for durable logging; transactions in the group are still acknowledged only after their corresponding logs satisfy durability conditions.

### Conditions for Forming a Group

Group commit is effective when multiple transactions issue commits closely enough in time to be combined into one flush cycle. This depends on:

- Number of concurrent write sessions.
- Execution duration of DML work prior to commit.
- Dispersion of commit arrival times across sessions.
- Log flush latency.
- How the engine groups commits and wakes up the log writer.
- Log buffer size and log generation pressure.
- CPU scheduling and overall system load.
- I/O queues and device concurrency capabilities.

If transactions take several seconds due to application processing or lock holds, raising connection count will not necessarily align commits together. Conversely, workloads with many short transactions and clustered commits can benefit markedly from group commit.

### Why Can Too-Low Concurrency Cause Low Throughput?

With a single session, each transaction writes a small amount of log and then waits for a flush. Without other commits ready in the same window, transactions cannot easily share flush costs. Increasing to several independent sessions allows transactions to progress interleaved and wait together on a single flush.

For instance, if one flush takes a few milliseconds, having only one transaction waiting means most of commit time is I/O wait. When multiple transactions wait together, a single flush can acknowledge many commits. Total transactions completed per second can increase even if each group's wait time does not shrink proportionally.

### Why Can Excessive Concurrency Slow Down the System?

When session count grows beyond processing capacity, the system may experience:

- Multiple transactions contending on the same rows, pages, index pages, or metadata.
- Increased lock waits and deadlocks.
- Latch or spinlock contention on internal structures.
- Log buffer and log writer turning into hotspots.
- Growing log write queues or storage queues.
- Higher CPU usage from context switching, lock management, and scheduling.
- Connection pool exhaustion, forcing requests to wait before entering the database.
- Transactions holding locks longer while waiting for log flushes.
- Rising p95/p99 commit latency even though overall throughput has saturated.

Thus, the goal is to find the concurrency level that achieves good throughput within latency and resource bounds, not to maximize session count.

## Group Commit vs. Batch Commit

These two concepts are often confused:

- **Group commit:** the DBMS automatically combines commits from multiple independent transactions into a single log flush; each transaction retains its own commit boundary.
- **Batching inside a transaction:** the application executes multiple write statements within one transaction and commits once; multiple changes belong to a single atomicity unit.

Batching example:

~~~sql
BEGIN;

INSERT INTO order_items (order_id, product_id, quantity)
VALUES
    (1001, 501, 2),
    (1001, 502, 1),
    (1001, 503, 4);

COMMIT;
~~~

A group commit example might involve three separate sessions, each running its own transaction and sending `COMMIT` close together. The DBMS can batch the logs for all three while still acknowledging three independent transactions.

### Trade-offs of Batching

Batching can reduce commits per row and amortize transaction overhead, but larger transactions can:

- Hold locks longer.
- Increase the log volume generated within a single transaction.
- Increase rollback duration on failure.
- Cause I/O bursts and memory pressure.
- Raise deadlock or blocking risk if multiple rows are updated in different orders.
- Increase latency for the first row in the batch.
- Change atomicity semantics compared to per-row commits.

Batching fits when business logic accepts a group of changes succeeding or failing together. Group commit fits when many independent transactions write concurrently and the engine can share flush costs while keeping transaction boundaries intact.

## Impact of Concurrent Write Sessions

### Relationship Between Concurrency, Throughput, and Latency

At low concurrency, adding sessions usually utilizes CPU, I/O, and group commit better. Once saturation is reached, throughput grows slowly or plateaus. Pushing concurrency further causes queueing and contention that can sharply elevate latency.

A generalized model:

~~~text
Low concurrency:
- Few transactions ready to commit simultaneously
- Low grouping opportunity
- Resources may be underutilized

Appropriate concurrency:
- Many commits share log flushes
- CPU and storage are well utilized
- Throughput increases while latency stays within targets

Excessive concurrency:
- Lock/latch and log queue contention
- Context switching and connection waits
- Throughput plateaus or drops
- p95/p99 commit latency climbs
~~~

There is no universal optimal session count. A workload appending logs sequentially for independent rows behaves differently from a workload updating a few hot rows. Outcomes also depend on storage hardware, transaction size, isolation level, schema, indexes, and durability settings.

### Short Transactions vs. Long Transactions

Short transactions typically generate little log and release locks quickly. With many short transactions, group commit can sharply cut flush cost per transaction.

Long transactions can generate substantial log volume, hold locks and snapshots for long periods, and strain recovery or version stores. They can also block other sessions. Raising concurrency while long transactions are active can degrade throughput.

Measure total `BEGIN`-to-`COMMIT` time, DML execution time, lock wait time, and commit wait time separately. If commit latency is high, determine whether time is spent in DML execution, lock waits, or log flushes.

### Contention on Hot Rows

Suppose thousands of transactions simultaneously update a single counter or account balance row. Even if group commit batches the logs, transactions still serialize or wait on locks for that hot row. Adding sessions only lengthens lock wait queues and context switching.

Possible remedies include:

- Reducing update frequency on the same row by aggregating events or batching updates if business logic permits.
- Sharding counters into multiple buckets and aggregating on read.
- Using a queue or ordered single-writer pipeline for contended resources.
- Shortening transactions and avoiding external service calls while holding locks.
- Standardizing multi-row update ordering to reduce deadlocks.
- Redesigning the data model to eliminate centralized write hotspots.

Do not expect partitioning alone to solve contention on the same row. Partitioning changes where data is stored; it does not eliminate logical conflicts when multiple transactions modify the same entity.

## Durability and Synchronization Settings

### Synchronous Commit

In standard synchronous commit mode, the application receives acknowledgement only after the required log has been flushed to the durability boundary promised by the DBMS. This forms the foundation for crash durability within supported infrastructure and configuration limits.

If a storage device or subsystem reports flush completion without genuinely persisting data across power loss, actual durability depends on controllers, battery-backed caches, filesystems, hypervisors, and storage services. Database settings cannot compensate for a storage layer that breaks the flush contract.

### Asynchronous Commit or Delayed Durability

Some DBMSs allow acknowledging commit before the log is durably flushed. This can lower latency, but creates a window where a transaction the application considers successful can still be lost on system failure.

Conceptual examples:

- PostgreSQL offers different `synchronous_commit` levels, where settings that do not wait for local WAL flush change crash data-loss guarantees; replication-related levels also depend on synchronous standbys.
- SQL Server supports delayed durability in appropriate configurations; commits can be acknowledged before log records are flushed.
- MySQL/InnoDB provides parameters such as `innodb_flush_log_at_trx_commit` and `sync_binlog` affecting redo log and binary log flush cycles.

Exact parameter names and detailed behaviors depend on version, topology, and configuration. Never alter durability merely to speed up benchmarks. Before using asynchronous modes, clearly establish RPO, tolerance for losing acknowledged transactions, recovery procedures, and system-owner sign-off.

### Replication and Commit

In systems with synchronous replication, commits may have to wait for acknowledgement from one or more replicas depending on configuration. Network latency and replica flush capability can then dominate commit latency. Local group commit can still operate, though it cannot remove remote replica acknowledgement wait time.

With asynchronous replication, the application can receive commit acknowledgement before replicas apply the log. This introduces replication lag and can affect read-after-write consistency if the application reads from replicas. Distinguish local durable commit, remote log receipt, and remote apply; they are distinct milestones.

## Measuring Group Commit and Locating Bottlenecks

### Metrics to Collect

To evaluate group commit, measure both logs and workload:

| Category | Metric | Meaning |
|---|---|---|
| Workload | Transactions/sec, commits/sec | Transaction completion rate |
| Workload | Active sessions and waiting sessions | Effective concurrency level |
| Latency | Commit latency p50/p95/p99 | Time waiting for commit acknowledgement |
| Log | Log bytes generated/sec | Log generation rate |
| Log | Flushes/sec and bytes/flush | Flush frequency and average batching |
| Log | Log flush wait/time | Time spent waiting on log writes/flushes |
| Storage | Write latency, IOPS, throughput, queue depth | Device responsiveness |
| Lock | Lock waits, deadlocks, latch/spinlock waits | Concurrency contention |
| CPU | CPU utilization, context switches | Resource usage and scheduling overhead |
| Application | Pool wait, request latency, timeouts | Bottlenecks before and after the database |

A useful reference metric is average committed transactions per flush, which can be estimated from commits and log flushes over the same window if the DBMS provides compatible counters. However, not every flush serves commits exclusively; checkpoints, background writers, or internal flushes can skew the denominator. Use official engine metrics when available and verify definitions before comparing.

### Distinguishing Log Flush Waits From Lock Waits

High commit latency does not automatically mean poor group commit. Inspect wait events or corresponding statistics:

- Waiting on log flush: transactions are ready to commit but wait for logs to be durably written.
- Waiting on locks: transactions cannot proceed because another transaction holds a lock.
- Waiting on latches/spinlocks: contention on internal engine structures.
- Waiting on CPU: runnable work is queued waiting for CPU scheduling.
- Waiting on other I/O: data reads, checkpoints, temp spills, or non-commit storage activity.
- Waiting on network/replication: waiting for remote node acknowledgement or log shipping.

If waits are predominantly lock waits, increasing group commit will not fix the root cause. If waits are log flushes and bytes/flush is low, controlled concurrency testing or inspecting log writer/storage configuration may help.

### Measuring Log Flushes by DBMS

Statistic names differ by product:

- PostgreSQL exposes WAL and database statistics views such as `pg_stat_wal`, `pg_stat_database`, and wait events; exact fields depend on version.
- SQL Server provides DMVs, wait statistics, transaction log counters, and tools like Query Store/Extended Events to analyze log flushes and transactions.
- MySQL/InnoDB exposes status variables, Performance Schema, and metrics covering redo logs, log waits, binary logs, and I/O; exact field names depend on version.

Do not run one monitoring query across different DBMSs assuming identical column names or semantics. Consult version-specific documentation and monitoring tools. When reading delta counters, record start/end timestamps and account for counter resets or restarts.

## Designing Controlled Concurrency Experiments

### Hold the Workload Constant

To find the right write concurrency, build a representative benchmark with:

- The same schema, indexes, and data distribution.
- Comparable transaction sizes and log bytes per transaction.
- The same ratio of `INSERT`/`UPDATE`/`DELETE`.
- The same lock contention level and access pattern.
- The same durability and replication policy.
- Equivalent storage hardware or test environment.
- Consistent warm-up and measurement durations.

Do not use an `INSERT`-only test against an empty table to represent production if production updates indexes, foreign keys, triggers, unique constraints, or hot rows.

### Step Up Concurrency Gradually

Test levels such as 1, 2, 4, 8, 16, 32 sessions or increments appropriate for your system limits. At each step, record:

- Commit throughput.
- p50/p95/p99 commit latency.
- Log flushes/sec and bytes/flush.
- Log flush waits.
- Lock/latch waits and deadlocks.
- CPU, I/O latency, and queue depth.
- Connection pool waits and timeouts.

The optimal level usually sits near where throughput starts to plateau, just before p95/p99 and queues spike steeply. Pick the target according to SLOs, not peak raw throughput alone.

### Repeat Runs and Avoid Noisy Benchmarks

Run each concurrency level long enough to get past warm-up and observe variance. Repeat trials and track caches, checkpoints, backups, and background jobs. Avoid running competing heavy benchmarks on the same storage hardware if you need clean comparisons.

If experiments rapidly grow WAL, transaction logs, or binary logs, monitor free disk space and replication lag. Halt tests at any sign of service degradation or breached operational limits.

## Tuning Write Concurrency and Transaction Size

### Cap Concurrency at the Application Layer

An oversized connection pool can push too many simultaneous transactions into the database. Once throughput saturates, enlarging the pool only adds waiting sessions and resource consumption.

Size pools based on CPU cores, I/O capacity, lock contention, and co-located workloads. Use application-level queues or backpressure to keep concurrent transactions inside the efficient operating zone. Never size the database pool simply to match maximum web server request threads.

### Adjust Transaction Size

Transactions that are too small trigger excessive commits and flushes; transactions that are too large hold locks long, generate huge logs, and extend rollbacks. Find the right batch size through measurement:

- Rows per transaction.
- Log bytes per transaction.
- Commit latency.
- Lock duration.
- Rollback duration on errors.
- Memory usage and log pressure.
- Application retry and idempotency capabilities.

If enlarging batch size raises throughput while pushing p99 or lock durations past SLOs, reduce batch size or split along business boundaries.

### Reduce Unnecessary Log Generation Sensibly

Depending on the DBMS and recovery requirements, the following can reduce log volume or write cost:

- Update only columns that actually changed.
- Avoid rewriting identical values unless triggers or audit events require it.
- Remove redundant indexes on write-heavy tables.
- Use bulk load or dedicated ingestion paths when appropriate.
- Optimize transactions to avoid writing the same data multiple times.
- Control expensive triggers and cascades.

Never disable logging, constraints, or durability just to inflate benchmark numbers without an explicit recovery design. Minimal logging and bulk operations carry specific prerequisites and limitations.

### Place Logs on Suitable Storage

Logs perform sequential writes and are sensitive to flush latency. Separating logs from data files can isolate I/O in some setups, though it does not guarantee a speedup if both share the same underlying device, controller, or cloud volume throttling limits.

Evaluate:

- Synchronous write latency and tail latency.
- IOPS, throughput, and queue depth.
- Write cache protection and durable flush support.
- Volume or storage tier limits.
- Impact of checkpoints, backups, and replication.
- Log capacity and growth rate at peak load.

Do not focus solely on peak sequential throughput specs. Commits are usually far more sensitive to flush latency and p95/p99 stability than maximum write bandwidth.

## Diagnostic Example

An order status API runs many short transactions. Each transaction updates one order and commits immediately. As load increases, throughput plateaus early; p95 commit latency rises while CPU is not saturated.

The team observes:

- Log flush waits account for a large share of total wait time.
- Commits per second rise much less than active session count.
- Log bytes per transaction are small.
- Log flush latency is steady, yet flush count is high.
- Lock waits are low and deadlocks are nearly zero.
- Data file I/O is not the main bottleneck.

The hypothesis is that per-transaction flush overhead dominates. The team steps concurrency up gradually in staging and tracks bytes/flush, commits/sec, and p95. If more transactions are acknowledged per flush and throughput climbs while latency stays within SLO, group commit is effectively amortizing flush cost.

In a different scenario with the same throughput plateau, lock waits jump sharply because every session updates the same aggregate order-count row. Here, raising concurrency will not help; it just lengthens the lock queue. The team must eliminate the hot write point or batch updates per business design before re-measuring group commit.

Illustrative data table:

| Concurrent Write Sessions | Commits/sec | p95 Commit | Log Flushes/sec | Est. Commits/Flush | Lock Waits |
|---:|---:|---:|---:|---:|---|
| 1 | 180 | 5 ms | 178 | 1.0 | Low |
| 4 | 620 | 7 ms | 300 | 2.1 | Low |
| 8 | 980 | 9 ms | 360 | 2.7 | Low |
| 16 | 1,120 | 18 ms | 410 | 2.7 | Medium |
| 32 | 1,130 | 55 ms | 430 | 2.6 | High |

These numbers merely illustrate how to interpret results. Neither 16 nor 32 should be chosen solely from this table; consider SLOs, CPU, I/O, transaction mix, and consistency across repeated runs. If throughput barely moves from 16 to 32 while p95 triples, 32 sessions is likely just adding queueing.

## Common Mistakes

- **Confusing group commit with batching multiple statements in one transaction:** one batches flushes across independent commits, the other changes transaction boundaries.
- **Assuming group commit skips durability:** required logs must still be flushed per synchronous policy.
- **Increasing connections without limit:** excessive concurrency raises lock/latch contention and queueing.
- **Watching only throughput:** ignoring p95/p99 commit latency and timeouts.
- **Looking only at total commit latency:** failing to separate DML execution, lock waits, and log flush waits.
- **Blaming storage when lock waits dominate:** the bottleneck may be a hot row or long-running transaction.
- **Increasing batch size excessively:** lowers commit count at the expense of prolonged locks and rollbacks.
- **Disabling synchronous durability for benchmarks:** results no longer reflect data protection requirements.
- **Comparing configs with different durability:** mismatched benchmarks cannot support valid conclusions.
- **Ignoring replication:** commits may wait on remote acknowledgements or induce lag depending on topology.
- **Neglecting log capacity checks:** write-load tests can fill up transaction logs or WAL volumes.
- **Relying on a single test run:** caches, checkpoints, and background jobs can skew measurements.

## Group Commit and Concurrency Optimization Checklist

- [ ] Identify the DBMS, version, and active durability policy.
- [ ] Identify synchronous/asynchronous commit and replication requirements.
- [ ] Measure commits/sec, log bytes/sec, flushes/sec, and bytes/flush.
- [ ] Measure p50/p95/p99 commit latency.
- [ ] Separate log flush waits, lock waits, latch waits, CPU waits, and other I/O waits.
- [ ] Determine transaction size and log bytes per transaction.
- [ ] Check for hot rows, hot keys, deadlocks, and long-running transactions.
- [ ] Step concurrency incrementally using equivalent workloads and data.
- [ ] Locate the throughput saturation point before p95/p99 spikes sharply.
- [ ] Tune connection pools and backpressure to match optimal concurrency.
- [ ] Evaluate batch size while preserving atomicity and rollback recoverability.
- [ ] Monitor log capacity, storage latency, and replication lag.
- [ ] Keep durability constant when comparing performance.
- [ ] Repeat measurements and validate read/write behavior alongside other workloads.

## Conclusion

Group commit allows multiple independent transactions to share log flush overhead while keeping their individual commit boundaries. The number of concurrent write sessions influences group formation, yet pushing concurrency too far turns locks, latches, CPU, log queues, and storage queues into bottlenecks. Aim for the balance point between throughput and commit latency rather than maximizing connection count.

Start by measuring log flush waits, bytes/flush, commits/sec, p95/p99 latency, and other waits. Step concurrency incrementally on a representative workload, keep the durability policy unchanged, and verify effects on replication, transaction logs, and co-located read/write traffic. Adjust connection pools, batch sizes, or flush settings only after isolating the true cause and verifying results under comparable conditions.