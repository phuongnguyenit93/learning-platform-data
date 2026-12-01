# Durability, Disk Synchronization, and Transaction Commit Cost

## 1. Why Can COMMIT Be Slow Even After the Statements Have Finished Running?

A transaction may execute `INSERT`, `UPDATE`, or `DELETE` statements very quickly in memory, yet `COMMIT` still takes several milliseconds or longer. The cause typically lies in the write path: the DBMS must ensure the information needed to recover the transaction is safely written to the transaction log, and it may have to wait for the storage device to acknowledge a flush, wait for other transactions in a group flush, or wait for a replica depending on synchronous configuration.

Durability is the "D" in ACID. When the DBMS acknowledges that a transaction has committed according to its configured guarantee level, that transaction must be recoverable after a failure within the system's protection scope. This does not mean every data page has already been written to the data files at `COMMIT` time. Many DBMSs use write-ahead logging (WAL) or a redo log mechanism: durably writing log information first while data pages can be written out later.

In database performance tuning, you must understand the boundary between log writes, log flushes, data page writes, checkpoints, and transaction acknowledgement. If you simply disable synchronization to reduce commit time, the application can lose recently acknowledged transactions when the server or operating system crashes. If synchronization is overly strict or storage cannot keep up, commit latency and throughput can degrade under load.

This lesson covers the path of a write transaction, WAL/redo logs, dirty pages, flush/fsync, group commit, checkpoints, replica synchronization, and the factors that govern commit latency. Specific details and setting names differ across PostgreSQL, SQL Server, MySQL/InnoDB, and other engines; consult version-specific documentation before changing production settings.

## 2. Durability in ACID and What a COMMIT Acknowledgement Means

ACID consists of four properties:

- **Atomicity:** changes in a transaction are applied as a single unit; on rollback, the system does not leave partial business changes behind.
- **Consistency:** a transaction transitions data from one valid state to another valid state according to constraints and application rules.
- **Isolation:** concurrent transactions observe and affect one another according to the chosen isolation level.
- **Durability:** once a commit is acknowledged per configuration, committed changes can be recovered after failures within the system's protection scope.

Applications usually treat a successful `COMMIT` response as a signal that they can notify the user, emit an event, or proceed to the next step. Therefore, the guarantee behind a commit acknowledgement is part of the contract between the database and the application.

If the DBMS acknowledges commit before the log is durably stored, a crash immediately afterward can lose a transaction the application already considered confirmed. If the system only waits for durable log storage on the primary without waiting for replicas, the transaction may survive a primary process crash but might not exist on a newly promoted replica. These two boundaries must be clearly distinguished when designing RPO (Recovery Point Objective) and failover strategies.

### 2.1. A Successful Commit Does Not Mean Data Pages Are on Disk

In a WAL-based system, when a transaction updates a row, the data page is usually modified in the buffer pool first. A page that has been modified but not yet written to the data file is called a dirty page. The DBMS creates log records describing the change and ensures the corresponding log is durably flushed before the data page is allowed to be written to storage.

Consequently, when commit returns success:

1. The required log records and commit record have reached the configured durability boundary.
2. The corresponding data pages may still reside only in the buffer pool.
3. A checkpoint or background writer will write dirty pages to the data files later.
4. If a crash occurs before dirty pages are written, recovery uses the log to redo committed changes and handle uncommitted transactions according to engine mechanics.

This is why WAL can guarantee durability while avoiding synchronous writes of all data pages on every commit. Logs are generally more sequential and smaller than the total size of all affected data pages, making the commit path more efficient.

### 2.2. The Scope of "Durable"

Durability is always tied to a failure model and trusted storage layers. Ask whether the system protects against:

- Database process crash while the host stays up.
- Operating system or kernel crash.
- Sudden power loss.
- Storage device or controller failure.
- Loss of an entire node or availability zone.
- Simultaneous loss of both primary and replica in a single incident.

A successful flush to the operating system page cache does not necessarily equate to data resting on non-volatile media. The database relies on the contract across the OS, drivers, controllers, and devices regarding flush commands, write barriers, FUA, or power-protected caches. If a device reports completion while data still sits in unprotected volatile cache, actual durability may be weaker than the database assumes.

Thus, optimizing commits is not merely adjusting a database parameter. You must verify that the storage stack genuinely honors flush semantics and provides appropriate cache protection.

## 3. Generalized Write Path of a Transaction

A typical write path in a DBMS using WAL/redo logs can be pictured as follows:

```text
Application sends INSERT / UPDATE / DELETE
                 |
                 v
       Database processes transaction
                 |
        +--------+---------+
        |                  |
        v                  v
   Modify buffer page  Create log record
   (dirty page)        in log buffer
        |                  |
        |                  v
        |           Write log to OS/storage
        |                  |
        |                  v
        |            Flush / durable
        |                  |
        |                  v
        |          Commit acknowledged
        |                  |
        v                  v
 Background writer / checkpoint writes data page
                 |
                 v
           Durable data file
```

This is a conceptual diagram. Internal ordering, log buffers, commit records, flush queues, and page-writing mechanisms vary across engines. The unifying idea of WAL is that log records describing a change must be durably saved before the data page containing that change is written to its primary storage location.

### 3.1. Main Steps

1. **Receive write command:** the database parses SQL, checks permissions, data types, and constraints, and identifies pages to read/modify.
2. **Modify pages in memory:** data is updated in the buffer pool; the page becomes dirty. Necessary locks or latches are held according to concurrency control.
3. **Generate log records:** the engine produces enough information to redo, undo, or recover the change per its design. Log records may describe row changes, indexes, metadata, and transaction boundaries.
4. **Write commit record:** when the application requests commit, the engine writes transaction confirmation information into the log stream.
5. **Flush log:** the log is pushed through cache layers to the durability boundary required by configuration. Commit may have to wait until the transaction's log position is flushed.
6. **Return result:** after meeting commit conditions, the database returns success to the application.
7. **Write data pages later:** a background writer or checkpoint writes dirty pages to data files based on schedule and buffer pressure.

Some engines use undo logs, redo logs, or a combination of multiple log types. Not every engine implements the exact byte-level flow above, but you should clearly distinguish log durability from when data pages are written.

### 3.2. Log Sequence Numbers and Flush Boundaries

In many DBMSs, log records have a sequential position such as a log sequence number (LSN) or equivalent offset. A transaction can be acknowledged once the log has been flushed at least up to the required position of its commit record.

If transaction T's log records end at LSN 10500 and its commit record is at LSN 10620, the engine must ensure the log is durable up to the required position covering the commit record before returning acknowledgement under synchronous local durability. That flush may simultaneously cover logs from multiple preceding transactions.

LSN is a specific term in certain engines; names and position management vary. What matters is that commit depends on the durable log boundary, not necessarily on all data pages having been written.

## 4. WAL, Redo Logs, and Recoverability

### 4.1. Write-Ahead Logging

WAL is the principle of writing logs before writing the data pages containing the changes. If a data page were written before its required log, a crash could leave the data file with a new state while the log lacked enough information to recover consistently.

The rule generally has two parts:

- Before writing a dirty page to storage, the log records needed to recover that page must be flushed up to the required position.
- Before acknowledging commit in synchronous durability mode, the commit record and required log records must reach the durability level specified by configuration.

WAL enables the database to defer data page writes, coalesce multiple modifications to the same page, and write logs sequentially. In return, the system must manage logs, checkpoints, and recovery properly.

### 4.2. Redo and Undo During Recovery

After a crash, the engine inspects the log and data state to restore the database to a consistent state. Common concepts:

- **Redo:** reapplying necessary changes recorded in the log when the data pages were not fully written before the crash.
- **Undo:** removing or reversing changes from uncommitted transactions if the engine uses an undo mechanism in recovery.
- **Analysis/recovery scan:** identifying transactions, pages, and log records to process; exact algorithms vary by engine.

A committed transaction whose commit log record is durable can be redone after a crash, even if its data pages were never written prior to the incident. Uncommitted transactions must not appear as completed after recovery; the engine restores the appropriate state.

### 4.3. Logs Do Not Replace Backups

A transaction log/WAL enables crash recovery and supports point-in-time recovery when combined with backups and the required log chain. It is not an independent backup for every failure scenario. If data files, logs, and backups are all lost or destroyed together, recovery may still be impossible.

Maintain backups, test restore capability, protect log archives, and rehearse recovery procedures. Commit durability on a primary does not replace backups, replication, or disaster recovery.

## 5. Buffer Pool, Dirty Pages, and Background Writer

### 5.1. Buffer Pool

The buffer pool is the memory area the database uses to cache data and index pages. When a transaction modifies a page, the change is usually applied in the buffer pool before being written to data files. That page becomes a dirty page.

Keeping pages in memory allows multiple transactions to read/write the same page without hitting storage every time. It also lets the database batch multiple changes to the same page before writing it out. However, if too many dirty pages accumulate, checkpoints or background writers must write a large volume of data, creating I/O pressure and increasing workload latency.

### 5.2. Why Not Write Every Data Page at COMMIT?

A single transaction can modify many pages. Having to synchronously write all of those pages before returning commit would make latency depend on page count, storage layout, indexes, and write order. WAL allows committing by flushing only the log; data page writes happen later on a more optimal schedule.

This does not mean dirty pages can stay in RAM indefinitely. The database must write them before buffers need to be evicted/reused or per checkpoint policy, while adhering to WAL ordering rules.

### 5.3. Buffer Pressure and Writeback

If the write workload outpaces the background writer/checkpoint's ability to flush pages, dirty pages grow and the buffer pool can come under pressure. The database may then force foreground processes to write pages to free buffers, causing normally fast queries to stall unexpectedly.

Signs to watch:

- Sustained increase in dirty page/dirty buffer ratio.
- Sharp rise in checkpoint writes or background writes.
- Foreground writes appearing during queries.
- Increased buffer evictions and physical writes.
- Rising storage write latency or queue depth.
- Rapid transaction log/WAL growth or checkpoints firing more frequently than expected.

Increasing the buffer pool size does not automatically solve the issue if storage cannot keep up with writes or checkpoints are misconfigured. Measure dirty page generation rate, writeback rate, and actual I/O capacity.

## 6. Flush, fsync, and Storage Durability

### 6.1. Distinguishing Write and Flush

A write call typically transfers data from the database process to the kernel or the next cache layer. That alone does not prove data rests on non-volatile storage. Flush/fsync asks the operating system to push associated data to a durable state according to the system contract.

Common terms:

- **Write:** sends data down to the next I/O layer; may reach only the OS page cache.
- **Flush:** requests pushing buffered data down to lower layers; exact semantics depend on the API and device.
- **fsync/fdatasync:** APIs requesting synchronization of file contents and, depending on the API, required metadata per OS semantics.
- **Write barrier/FUA:** mechanisms ensuring write ordering or requesting writes bypass volatile cache per device capabilities.
- **Battery-backed/flash-backed write cache:** power-protected cache capable of safely acknowledging writes before data reaches final media.

Exact API names and real guarantees depend on the OS, filesystem, drivers, controllers, and hardware. Never treat a successful `write()` call as proof of a durable commit.

### 6.2. Why Does fsync Latency Affect Commit?

In synchronous durability mode, commit usually has to wait for a log flush. If each flush takes 8 ms, a single transaction can spend nearly that much time on synchronization alone, before accounting for lock waits, CPU, and queueing. If storage latency fluctuates, p99 commit latency can spike sharply even while the average remains low.

Flush latency depends on:

- Storage device, network storage, and the I/O path.
- Concurrency of requests and queue depth.
- Size of log data to write and batching behavior.
- OS, controller, and device caches.
- Filesystem, mount options, virtualization layer, and hypervisor.
- Write barriers, flush commands, and cache protection mechanisms.
- Concurrent I/O load from data files, checkpoints, backups, or other workloads.

If logs and data files share storage or the same saturated queue, checkpoints can slow down commit flushes even when log volume itself is modest. Moving logs and data onto separate devices only helps if it genuinely reduces physical or queue contention; on the same saturated backend pool, splitting file paths may yield no improvement.

### 6.3. Verify the Storage Stack

Before tuning database parameters, confirm that the storage platform properly supports flushing. For devices with volatile write caches, ensure battery/flash-backed caching is healthy or disable unsafe caching according to vendor guidance. Check firmware, controller battery/flash health, hypervisor settings, and network block storage semantics.

Do not disable `fsync`, write barriers, or cache protection to boost benchmark numbers unless you explicitly accept the risk of losing acknowledged transactions. A faster benchmark result may simply reflect data sitting in volatile cache.

## 7. Group Commit: Multiple Transactions Sharing One Flush

### 7.1. Principle

If every transaction had to issue its own flush, workloads with many small transactions would be bottlenecked by flush count and storage latency. Group commit lets multiple transactions participate in a single log flush. Once the log is flushed past the commit records of the group, the database can acknowledge multiple transactions together.

For example, suppose 50 transactions finish writing their log records within a short window. Instead of performing 50 separate syncs, the engine can batch the log and execute a single flush covering all 50 transactions. This lowers flushes per transaction and raises throughput.

### 7.2. Timeline Diagram

```text
Time       ---------------------------------------------------->

Tx A:  write log ---- wait for group -------------- COMMIT returns
Tx B:       write log ---- wait for group --------- COMMIT returns
Tx C:            write log ---- wait for group ---- COMMIT returns
Tx D:                 write log ---- wait for group COMMIT returns
                                  |
                                  v
                          Single log flush
                     covering commit records A-D
```

Transactions do not have to start simultaneously. Earlier transactions may wait a short interval so the group grows larger, allowing many commits to be acknowledged after a single shared flush.

### 7.3. Trade-off Between Throughput and Latency

Group commit generally improves throughput because the cost of a flush is amortized across multiple transactions. However, the first transaction in a group may wait slightly longer for the group to form. An overly long grouping window can raise commit latency, especially p95/p99, even as flush count drops.

Many engines self-tune group commit based on load and scheduling. Some expose delay or batching parameters. Avoid setting large delays just to inflate group size; measure transactions per flush, flush frequency, commit latency, and throughput under realistic workloads.

### 7.4. Group Commit Does Not Reduce Durability

When a shared flush executes properly in synchronous mode, each transaction in the group is acknowledged only after its commit record lies within the durably flushed log range. Group commit changes how flushes are batched; it does not mean skipping flushes.

## 8. Checkpoints and Their Impact on Commit Latency

### 8.1. What Is a Checkpoint?

A checkpoint is the process of flushing in-memory changes to data files and recording a recovery point in the log. After a checkpoint, recovery generally does not need to replay the entire log from the beginning and can start from an appropriate point near the checkpoint, depending on the engine.

A checkpoint is not a requirement for individual transactions to commit in a WAL system. A commit can already be acknowledged once the log is durable while data pages remain dirty. Checkpoints control dirty page buildup and bound recovery time.

### 8.2. Checkpoints That Are Too Frequent or Too Aggressive

If checkpoints run too often or attempt to write too many pages in a short interval, they can create write bursts, inflate storage queues, and contend with log flushes. Commit latency then rises even when each transaction's log record is small.

If checkpoints are too infrequent, dirty pages and retained WAL can grow, recovery can take longer, and storage may face huge write bursts when a checkpoint finally triggers. Balance among:

- Target recovery time.
- Sequential and random write capabilities of storage.
- WAL/redo log generation rate.
- Dirty page volume and buffer pressure.
- Latency impact on active workloads.

### 8.3. Monitoring Checkpoints

Monitor checkpoint duration, pages written, write rate, checkpoint frequency, WAL/redo volume, log reuse, dirty buffers, and storage latency. If commits slow down on a checkpoint cadence, correlate log flush timestamps with write bursts and queue depth.

Do not disable checkpoints to lower latency. Doing so increases the log needed for recovery, increases memory pressure, and risks disk-space incidents. Tune write pacing, checkpoint intervals, and log capacity per engine recommendations, then re-measure.

## 9. Replica Synchronization and Transaction Acknowledgement Semantics

### 9.1. Local Durability and Remote Durability Are Distinct Boundaries

A primary can acknowledge a transaction once the log is durable on local storage. With asynchronous replication, the log may not yet have been sent to or applied on a replica when the primary returns commit. If the primary is lost completely and a replica is immediately promoted, some recently acknowledged transactions may be missing from that replica.

Synchronous replication adds a remote wait condition. Depending on the system, the primary may wait for the replica to:

- Receive the log into memory or OS buffers.
- Durably flush the log to replica storage.
- Replay the log and make changes visible on the replica.

These levels differ in latency and guarantees. Waiting for a durable replica flush offers stronger protection against primary loss than waiting only for receipt; waiting for replay adds apply time on top.

### 9.2. Synchronous Replication Increases Commit Latency

When commit waits for a replica, latency depends on both the local log flush and remote transmission/flush/replay time. If the replica is distant, network RTT is high, or the replica is busy applying logs, p95/p99 commit latency can rise.

Factors to measure:

- Network RTT, packet loss, and throughput between primary and replica.
- Replication send queue and write/flush/replay lag.
- Log apply rate on the replica.
- Number of replicas required to acknowledge and quorum policy.
- Per-transaction remote acknowledgement wait time.
- Behavior when a replica disconnects or exceeds timeout.

### 9.3. Choosing Sync Levels Based on RPO/RTO

RPO is the maximum acceptable data loss in an incident; RTO is the target time to restore service. Synchronous replication can reduce RPO at the cost of higher latency and dependency on replica availability. Asynchronous replication reduces commit impact but risks losing unshipped log tail during failover.

No single sync level fits every workload. Financial systems, ledgers, or non-reconstructible transactions generally require stricter durability; telemetry or reloadable data may tolerate a small loss window if business rules allow. Decisions must be approved by data owners and system architects.

### 9.4. PostgreSQL: synchronous_commit and Standbys

In PostgreSQL, `synchronous_commit` controls how much WAL acknowledgement is waited for. Under standard configurations:

- `on` waits for local WAL flush; if synchronous standbys are configured, it also waits for remote acknowledgement per sync policy.
- `remote_write` waits for the synchronous standby to write WAL to its OS, though not necessarily flush durably to storage.
- `remote_apply` waits for the standby to replay WAL so changes become visible on the standby.
- `local` waits for local flush but does not wait for synchronous standbys.
- `off` allows commit to return before local WAL is flushed; WAL is still written in the background, creating a small window where recent transactions can be lost on crash.

Check exact names and semantics for your PostgreSQL version and `synchronous_standby_names` configuration. `synchronous_commit=off` does not corrupt database consistency on crash; it relaxes durability for recently acknowledged transactions, which can be lost during an OS or server failure. It should never be enabled simply because a benchmark showed faster commits.

## 10. Common Durability Settings by DBMS

### 10.1. PostgreSQL

PostgreSQL uses WAL. In standard durability configurations, commit waits for WAL flush per `synchronous_commit`. `fsync` and WAL/commit-delay parameters influence guarantees and write batching. Disabling `fsync` raises the risk of data corruption after crashes or power loss; do not use it as a routine optimization.

Key settings to understand:

- `fsync=on` is required for durability within the storage stack's supported model.
- `synchronous_commit` controls local/remote acknowledgement timing.
- `wal_sync_method` selects the platform-dependent WAL sync method.
- `commit_delay` and `commit_siblings` can affect group commit in some workloads; unsuitable values can increase latency.
- `checkpoint_timeout`, `max_wal_size`, and checkpoint settings affect write bursts, WAL retention, and recovery.

Do not copy parameter values between machines with different workloads or storage. Measure WAL write/sync time, transactions per flush, checkpoint stats, and commit latency before and after.

### 10.2. MySQL/InnoDB

InnoDB uses the redo log to recover changes. `innodb_flush_log_at_trx_commit` is a key parameter controlling redo log writes and flushes around commit time. At `1`, InnoDB writes and flushes the log as required for per-commit durability, potentially combining I/O via group commit. Value `2` typically writes the log to the OS on commit and flushes periodically; value `0` writes and flushes periodically rather than at every commit. Both `0` and `2` can lose recent transactions on OS or server crash, depending on the failure and cache layers.

If binary logging is enabled, `sync_binlog` also affects binlog durability. Guarantees between the InnoDB redo log and binary log must be considered together to avoid unexpected recovery or replication states. Verify values and semantics for your MySQL/MariaDB version and storage configuration.

Do not set `innodb_flush_log_at_trx_commit=0` or `2` just to cut latency without evaluating RPO. If the application requires every acknowledged commit to survive crashes, keep the appropriate synchronous mode and optimize storage/group commit instead of skipping flushes.

### 10.3. SQL Server

SQL Server uses the transaction log and log hardening to guarantee commits. Under delayed durability, SQL Server can return commit before log records are flushed; this lowers wait time at the risk of losing recent transactions on failure. Delayed durability can be configured at the database or transaction level depending on version and mode.

The `WRITELOG` wait type usually signals sessions waiting on log flushes, but should be viewed alongside log flush latency, bytes written, flush count, and storage load. If the log file sits on slow storage or many transactions contend on the log, commit latency rises.

Do not enable delayed durability for all transactions just to eliminate `WRITELOG`. Identify which transactions can tolerate losing recent data, how the application handles retries/idempotency, and the impact on HA/DR.

## 11. Factors Governing Commit Latency

Commit latency is the sum of multiple wait intervals, not just `fsync` duration. Common components:

| Component | Description | Signals to Check |
|---|---|---|
| Lock wait | Transaction must wait for locks before committing or completing | Blocking sessions, lock duration, deadlocks |
| Log generation | Generating log records for data and index changes | Log bytes/transaction, transaction size |
| Log buffer pressure | Log buffer or log write pipeline cannot keep up | Log waits, buffer usage, producer/flush rate |
| Flush latency | Waiting for log to be durably stored | fsync/write/sync latency, storage queue |
| Group commit queue | Waiting for group flush or waiting for log position coverage | Transactions per flush, commit delay |
| Remote acknowledgement | Waiting for replica to receive, flush, or replay log | Network RTT, send/flush/replay lag |
| CPU/scheduler | Waiting for CPU, context switches, or workers | CPU saturation, runnable queue, scheduling |
| Checkpoint/I/O contention | Data page writes competing with log writes | Checkpoint bursts, disk queue, write latency |

One transaction might finish all statements quickly yet wait on log flush. Another might spend most of its time in lock waits before even reaching commit. Looking solely at `commit()` API timing is insufficient to identify the root cause.

### 11.1. Transaction Size

Large transactions generate more log records, hold locks longer, and increase rollback/recovery time. However, commit latency does not necessarily scale linearly with row count: log records are written throughout the transaction, group commit can combine transactions, and storage performs batching.

Splitting large transactions into smaller batches can reduce lock duration and log bursts, but increases commit count, round-trip overhead, and the possibility of partial progress between batches. If business logic requires whole-unit atomicity, you cannot arbitrarily split batches without changing semantics.

### 11.2. Writing Many Indexes and Secondary Structures

A single `INSERT` may update the table, primary index, multiple secondary indexes, foreign keys, triggers, materialized structures, and logs. The more indexes exist, the more log volume and random writes can grow. Commit must wait for the log covering all required changes, even though data pages can be written later.

If commit latency grows alongside index count or log bytes, check whether unused indexes, duplicate indexes, or triggers are increasing write amplification. Drop indexes only after verifying read workloads and business constraints.

### 11.3. Transaction Logs on Shared Storage

Logs are designed for sequential writes, yet if the storage backend is shared with data files, temp files, backups, or other workloads, queues and latency can climb. A dedicated log volume helps only when it separates actual underlying resources: devices, controllers, queues, or IOPS/throughput limits. Two logical volumes on the same saturated pool may bring no benefit.

## 12. Measuring Durability and Commit Latency

### 12.1. Measuring at the Application Layer

Track statement execution time separately from `COMMIT` call duration. Measure latency by percentiles (p50, p95, p99), not just averages. Also record transactions/second, rows per transaction, bytes written, retries, timeouts, and connection pool wait time.

If the application uses autocommit, every write statement can create a separate transaction; higher commit counts trigger more frequent log flushes. Grouping related operations into sensible transactions can reduce overhead, though overly long transactions hold locks and increase uncommitted log volume. Choose transaction boundaries for business correctness first, then optimize commit count.

### 12.2. Measuring at the Database Layer

Collect engine-appropriate metrics:

- Log bytes generated, log write bytes, and log flush count.
- Log flush/sync latency and flushes per transaction.
- Transaction commits/rollbacks and throughput.
- Log buffer waits, log file waits, or related wait events.
- Dirty pages, buffer writes, checkpoint duration, and checkpoint write rate.
- Storage write latency, IOPS, throughput, and queue depth.
- Replication send/flush/replay lag and remote acknowledgement time.
- Lock waits, deadlocks, transaction age, and blocked sessions.

Common metric/wait examples:

| DBMS | Observable Signals | Initial Interpretation |
|---|---|---|
| PostgreSQL | WAL write/sync statistics, `pg_stat_wal`, `pg_stat_bgwriter` or version-specific checkpoint stats, WAL wait events | Inspect WAL bytes, write/sync time, checkpoints, and replication lag |
| SQL Server | `WRITELOG` wait type, log flush wait/bytes, log file I/O statistics | Inspect sessions waiting on log hardening, log volume latency, and log throughput |
| MySQL/InnoDB | `Innodb_log_waits`, redo log metrics, Performance Schema waits, binary log sync metrics | Inspect log buffer pressure, redo write/flush, and binlog durability |

View and metric names can change across versions. Read definitions and counter reset behavior; compare deltas over a measurement window rather than cumulative totals since startup.

### 12.3. Measuring at the Storage Layer

Correlate database metrics with storage:

- Average and percentile read/write latency.
- IOPS, throughput, and queue depth.
- Flush/FUA latency if exposed by the platform.
- Cache hits and battery/flash-backed cache health.
- Timestamps of checkpoints, backups, or other jobs running.
- Network latency for remote storage.

If the database reports log sync time rising alongside storage write latency, the bottleneck likely sits in the write path. If storage latency looks normal while commits are slow, inspect lock waits, scheduling, group commit, replication acknowledgement, and connection pools.

## 13. Analysis Example: Commit Rising From 3 ms to 40 ms

Suppose a payment service has p50 commit latency of 3 ms, but p99 climbs to 40 ms during peak hours. Transactions/second still grows, yet request timeouts appear. Do not jump to concluding that the disk is failing.

### 13.1. Collecting Data

Measure over the same window:

| Metric | Off-Peak | Peak |
|---|---:|---:|
| Transactions/second | 2,000 | 7,500 |
| p50 commit latency | 3 ms | 5 ms |
| p99 commit latency | 6 ms | 40 ms |
| Log flush latency p95 | 2 ms | 18 ms |
| Transactions per flush | 8 | 24 |
| Log volume/second | 20 MB/s | 95 MB/s |
| Replication flush lag p95 | 1 ms | 12 ms |

These figures are illustrative. They show throughput and group size increasing, while log flush latency and remote flush lag also climb. p50 stays relatively low while p99 spikes, suggesting queueing or storage/replica jitter strongly affects a subset of transactions.

### 13.2. Formulating Hypotheses

1. **Log storage saturation:** log volume sees rising queue depth and write latency at high throughput.
2. **Slow synchronous replica:** commits wait for remote flushes; the replica cannot keep up with flushing or applying.
3. **Checkpoint I/O contention:** write bursts from data files sharing storage slow down log flushes.
4. **Lock waits:** a subset of transactions waits long on locks without shifting p50 much.
5. **Group commit delay:** batching helps throughput while adding wait time to the latency tail.

### 13.3. Testing and Adjusting

- Compare log sync time against storage latency and queue depth.
- Check remote flush/replay lag and synchronous standby health.
- Correlate checkpoint timestamps with p99 spikes.
- Break down wait events for slow transactions to separate lock waits from log flush waits.
- Check log bytes/transaction and whether indexes/triggers increase write amplification.
- Test batch rate limiting or concurrency adjustments to see how queues and p99 respond.
- If storage is the bottleneck, evaluate the log volume, IOPS/latency guarantees, and protected write cache.
- If the replica is the bottleneck, inspect network and flush/apply capacity; change sync modes only after reviewing RPO and failover policy.

Do not use `synchronous_commit=off`, delayed durability, or looser flush settings as a default fix. Those choices change data guarantees. If the business requires strict durability, address log storage capacity, batching, and replica capacity rather than dropping confirmation conditions.

## 14. Optimizing Commits While Preserving Durability

### 14.1. Reduce Unnecessary Log Records

Audit duplicate or unused indexes, redundant triggers, repeated updates to the same row within one transaction, and SQL statements overwriting identical values. Lowering write amplification reduces WAL/redo bytes, log flush pressure, and checkpoint work.

Never drop an index based on a single query. Evaluate the entire read/write workload, constraints, foreign keys, replication, and uniqueness requirements.

### 14.2. Choose Sensible Transaction Boundaries

Grouping multiple small, business-related operations into one transaction can reduce commits and application flush waits. However, long transactions hold locks longer, increase uncommitted log volume, raise deadlock risk, and make rollbacks expensive.

If a batch has 100 independent records, test an appropriate batch size balancing round trips and lock duration. If all 100 records must be atomic together, do not split the transaction just because commits are slow.

### 14.3. Leverage Natural Group Commit

Workloads with many concurrent short transactions naturally benefit from group commit. Avoid configuring large artificial delays without measuring. Test concurrency across levels and track transactions per flush, throughput, and p99 commit latency.

### 14.4. Balance Checkpoints and Dirty Page Writeback

Tune checkpoints to smooth write bursts while keeping recovery time within targets. Monitor WAL generation rate, dirty pages, checkpoint writes, and storage queues. If checkpoints contend with logs, you may need to pace page writes or separate physical storage resources.

### 14.5. Improve the Log Write Path

Ensure log storage delivers stable latency, sufficient IOPS, and write throughput. Inspect log file preallocation/autogrowth, log size, filesystem, controller cache, and queues. Sudden log file expansion or sharing a storage pool with backups can trigger latency spikes.

### 14.6. Optimize Replication per Business Requirements

If replica synchronization is mandatory, improve network connectivity, flush/apply throughput, and replica placement. If multiple confirmation tiers exist, determine which tier each transaction class requires. Do not downgrade system-wide sync guarantees when only one data subset tolerates a looser RPO.

## 15. Durability, HA, and Failover Readiness

### 15.1. A Durable Commit on Primary Is Not Automatically Durable on Replicas

With asynchronous replication, the primary can acknowledge a transaction before replicas receive the log. If the primary is lost after commit and a replica is promoted, recent transactions may be absent. The application may already have sent emails, emitted notifications, or called external services based on that transaction, leaving the system inconsistent.

With synchronous replication, the primary waits for one or more replicas to acknowledge per policy. This reduces the risk of losing transactions on failover, but can slow down or stall commits if replicas or networks disconnect. Synchronous replication does not automatically protect against all scenarios such as simultaneous node loss, quorum misconfiguration, or shared storage failure.

### 15.2. Designing Around RPO and RTO

Determine:

- Is RPO zero, or can a recent log window be lost?
- What is the RTO to promote a replica and restore traffic?
- How many replicas must acknowledge before commit?
- Which replicas are eligible to act as synchronous standbys?
- What happens when synchronous standbys are unavailable: wait, timeout, or switch modes?
- How are split-brain prevention, fencing, and quorum guaranteed during failover?

Lower RPO typically requires stronger synchronous confirmations and can raise latency. Lower RTO requires healthy replicas, fast log apply, and automated or rehearsed promotion procedures. Never optimize commit latency in isolation while ignoring failover correctness.

### 15.3. Transactional Outbox and Side Effects

If an application must emit events after commit, it can write events into an outbox table within the same transaction and have a worker publish them to a message broker. This aligns database state and event creation at the outbox write boundary, though workers still need idempotency to handle duplicate deliveries.

When using relaxed durability or asynchronous replication, recognize that a database transaction reported as successful can still disappear after a crash/failover within the permitted window. An outbox cannot rescue a lost commit; it only ensures the event shares the same transaction as the data if that transaction survives recovery.

## 16. Slow Commit Investigation Workflow

1. **Measure commit separately.** Collect p50/p95/p99 of commit calls, transaction frequency, and transactions per second.
2. **Classify waits.** Determine whether time is spent in locks, log flushes, remote acknowledgements, CPU scheduling, or connection pools.
3. **Inspect log metrics.** Check log bytes, flush count, sync latency, log buffer waits, and transactions per flush.
4. **Inspect storage metrics.** Correlate latency, queue depth, IOPS, throughput, and device flush semantics.
5. **Inspect checkpoint/buffer metrics.** Check dirty pages, background writes, checkpoint bursts, and foreground writes.
6. **Inspect replication metrics.** Distinguish send, write, flush, and replay lag; determine which level commits wait on.
7. **Inspect the write workload.** Count indexes, triggers, foreign keys, log bytes per transaction, and transaction duration.
8. **Formulate a hypothesis and change one factor.** For example, reduce write amplification, tune batching, fix storage contention, or improve replica capacity.
9. **Re-measure under identical conditions.** Compare p95/p99 commit, throughput, log flushes, I/O, replication lag, and correctness.
10. **Verify durability.** Confirm the updated configuration still meets committed RPO, crash recovery, and failover policies.

## 17. Common Mistakes

- **Assuming COMMIT must write all data pages:** with WAL, commit usually requires durable logs; data pages can be written later.
- **Equating write with durable flush:** a write may only reach page cache; verify `fsync`/flush semantics of the storage stack.
- **Disabling fsync or write barriers for faster benchmarks:** risks losing acknowledged transactions or corrupting data after failures.
- **Lowering durability without updating RPO:** technical changes can violate business commitments and failover procedures.
- **Treating group commit as skipping flushes:** group commit batches transactions into one flush while still waiting for the durability boundary in sync mode.
- **Setting group delay too high:** throughput may rise, but p95/p99 commit latency rises too.
- **Confusing checkpoints with commits:** checkpoints write data pages and shorten recovery; they are not a prerequisite for individual transaction commits.
- **Growing the buffer pool without measuring storage:** may accumulate more dirty pages without increasing writeback capacity.
- **Looking only at average latency:** p99 can be dominated by storage queues, replicas, or checkpoint bursts.
- **Assuming local commit means the replica has the data:** know whether replication is synchronous or asynchronous and its acknowledgement level.
- **Splitting transactions too small:** lowers lock duration but increases commit count and overhead; may break business atomicity.
- **Batching transactions too large:** lowers commit count but holds locks longer, increases log volume, and makes rollbacks costly.
- **Splitting logical volumes on the same saturated backend:** does not relieve actual resource contention.
- **Ignoring binary log/redo coordination:** durability across multiple log streams must be evaluated together.

## 18. Self-Check Exercises

**Exercise 1.** A transaction updates 20 data pages. Why can the database return `COMMIT` success before all 20 pages are written to the data files?

*Hint:* With WAL, the database flushes log records and the commit record to the durability boundary first. Dirty data pages can be written later by a background writer/checkpoint; recovery uses the log to redo changes if a crash occurs.

**Exercise 2.** Storage shows 2 ms write latency, yet p99 log sync latency is 25 ms. Which causes should you check?

*Hint:* Queue depth and tail latency, flush/FUA latency, whether the log volume shares a backend with checkpoints/backups, group commit, virtualization/storage network, controller cache, and whether metrics cover the same measurement scope.

**Exercise 3.** Why can group commit increase throughput while making the first transaction in a group wait longer?

*Hint:* Multiple transactions share one flush; an earlier transaction may wait for the group to form. Flushes per transaction decrease, but batching delay can add latency.

**Exercise 4.** The primary confirms commit after local WAL flush, but replication is asynchronous. What can happen if the primary fails immediately afterward?

*Hint:* The replica may not yet have received or flushed the transaction's log. If that replica is promoted, the recent transaction can be lost even though the application received confirmation from the primary.

**Exercise 5.** A team wants to set `innodb_flush_log_at_trx_commit=2` to reduce commit latency. Which questions must be answered first?

*Hint:* Can the application tolerate losing recent transactions on an OS/server crash? What is the RPO? How is binary log sync configured? Have storage and group commit already been measured and optimized? What are the exact version and configuration semantics?

**Exercise 6.** Commit latency spikes periodically whenever a checkpoint starts. Which metrics will you correlate?

*Hint:* Checkpoint duration/write rate, dirty pages, log flush latency, storage queue depth, data/log volume contention, and p95/p99 commit latency over time.

## 19. Takeaways for Optimization

Transaction durability is typically guaranteed by durably persisting the log before acknowledging commit; data pages can be written out later via background writers and checkpoints. Flush/fsync behavior, group commit, storage caches, and replica acknowledgements determine both when the application receives confirmation and the level of crash protection.

When commits are slow, separate lock waits, log generation, local flushes, group commit, checkpoint contention, and remote acknowledgements. Measure p95/p99 alongside throughput, log bytes, sync latency, storage queues, and replication lag. Optimize log record count, transaction boundaries, group commit, checkpoints, and storage capacity according to the real workload. Only adjust synchronization levels after clearly defining RPO/RTO and accepting the impact on crash recovery/failover; commit speed must never be vaguely traded off against data the application believes was safely saved.
