# Transaction Logs, WAL or Redo, and the Commit Process

When an application writes data, the DBMS does not necessarily write every modified data page immediately to the table files. The database system must guarantee that transactions can be recovered after a process failure, power loss, or restart. To achieve this, the DBMS records change information in a transaction log before the corresponding data pages are durably written. This mechanism is commonly described by the Write-Ahead Logging (WAL) principle; many database engines refer to the recovery log as the redo log or transaction log.

The commit process is the point at which the DBMS confirms that a transaction is complete according to the configured durability level. With synchronous commit mode, the DBMS typically must ensure that the required log records, including the commit record, have been flushed to durable storage before returning success to the application. Data pages may still reside in the buffer cache and be written out later. This is why log writes and log flushes can determine the latency of a transaction even when the table update operation itself is very small.

In the **Write Path** chapter, this lesson explains the role of the transaction log, WAL/redo, and the commit process toward the goal of the **DATABASE_PERFORMANCE** module: developing a database performance optimization methodology grounded in workload measurement, execution plans, statistics, and data access mechanisms. We will trace the path of a transaction, distinguish logs from data pages, understand group commit and checkpoints, identify I/O bottlenecks, and verify changes with real measurements.

## Learning Objectives

After this lesson, you will be able to:

- Explain why a DBMS writes to the log before writing modified data pages.
- Distinguish between transaction log, WAL, redo log, undo log, binary log, and audit logs.
- Describe the main steps from `UPDATE`/`INSERT` to commit acknowledgement.
- Understand the commit record, log sequence number (LSN), and log flush requirements.
- Distinguish commit durability from whether data pages have been written to table files.
- Explain group commit, checkpoints, and crash recovery.
- Identify how PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle organize logs conceptually.
- Read log write, log flush, wait, checkpoint, and replication metrics to locate bottlenecks.
- Evaluate the impact of transaction size, commit frequency, storage latency, and durability settings.
- Design before/after benchmarks while preserving data durability requirements.

## 1. What Problem Does the Transaction Log Solve?

A transaction can update multiple rows or multiple data pages. If the system crashes mid-way, the DBMS must determine which changes were committed and which changes need to be undone or discarded.

Consider a money transfer transaction:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE account_id = 10;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 20;

COMMIT;
~~~

Both updates must be treated as a single atomic unit. If the server stops after the first `UPDATE` statement but before the transaction commits, during recovery the DBMS must not leave account 10 debited while account 20 has not been credited. If the commit was durably acknowledged before the server stopped, the DBMS must be able to recover the outcome of the entire transaction, even if some data pages were never written to the table files.

The transaction log provides the evidence and information required for recovery. Depending on the DBMS architecture, the log may contain redo information, undo information, or record formats serving both goals. The DBMS uses the log sequence, transaction state, and checkpoints to decide which parts need to be replayed or undone.

### 1.1. The Log Is Not a Copy of the Data Files

A transaction log typically records changes in a format optimized for sequential appending. It does not necessarily store full rows like a complete copy of a table. A log record may describe a page, location, transaction, operation, or the data needed to reconstruct the change.

Data files and log files serve different purposes:

- **Data files:** store data and index pages in a state managed by the DBMS.
- **Transaction log/WAL/redo:** store the change history needed for recovery and, depending on the system, replication.
- **Undo information:** supports rollbacks or consistent versioned reads in engines with a separate undo mechanism.
- **Binary/logical change log:** may describe changes at a logical level for replication, CDC, or system integration.
- **Audit log:** records who did what for auditing purposes; it does not replace the transaction log by default.

A transaction can increase log bytes by more than the amount of data the application sends in because the DBMS also writes metadata, index changes, page information, and recovery information.

### 1.2. WAL Is the Write-Ahead Principle

WAL stands for Write-Ahead Logging. The core rule is that a log record describing a change must be durably written before the data page containing that change is written to durable storage.

For example, a table page in the buffer cache is modified. The DBMS associates log information with that change. Before writing the page to the data file, the system must ensure that the required log portion has been flushed. That way, if the data page is partially written or the server stops abruptly, the DBMS can use the log to recover.

This rule allows the DBMS to return commit without synchronously writing every data page of the transaction at commit time. Instead, the log is flushed according to durability requirements, and data pages are written later on the schedule of the buffer manager and checkpoints.

## 2. The Path of a Write Transaction

A write transaction generally goes through the following conceptual steps. Internal details vary by DBMS, but this model helps show where latency arises.

~~~text
Application sends INSERT / UPDATE / DELETE
                |
                v
        DBMS checks permissions,
        constraints, and locks
                |
                v
        Read page into buffer
        and modify page in RAM
                |
                v
        Create log record in
        log/WAL buffer
                |
                v
        Application requests COMMIT
                |
                v
        Write commit record and
        flush log up to commit LSN
                |
                v
        Acknowledge COMMIT to application
                |
                v
        Data page is written to
        data file later
        by background writer/checkpoint
~~~

This is a generalized flow. Some engines generate log records interleaved with page modifications; some have multiple log layers or synchronize with a binary log. Do not interpret the diagram as the exact internal instruction order for every product.

### 2.1. Reading and Modifying Pages in the Buffer Pool

The DBMS typically reads the page containing the target row into the buffer pool if the page is not already present. The engine checks locks, visibility, constraints, and necessary conditions, then modifies the row version or page structure.

A page that has been modified in memory but has not yet been written to the data file is called a dirty page. Dirty pages can remain in the buffer cache for some time. The DBMS does not need to write them out immediately on every `UPDATE`.

### 2.2. Creating Log Records

When data changes, the DBMS creates log records describing the change in the engine's format. A log record may include a transaction identifier, page identifier, LSN, redo/undo information, or data required for recovery.

Log records are typically placed into a log buffer in RAM before being written to the log file. Batching multiple records in the buffer helps reduce the number of small I/O operations.

### 2.3. COMMIT and the Commit Record

When the application issues `COMMIT`, the DBMS identifies the log records belonging to the transaction and generates a record marking the transaction as committed. Some systems must also coordinate with other logs or replication.

In synchronous durability mode, the DBMS should not return success until the log has been durably flushed up to the required position. This position is typically represented by an LSN or an equivalent sequence.

### 2.4. Commit Acknowledgement

Once the durability condition is satisfied, the DBMS sends a success response back to the application. The application can then continue processing or confirm the business operation to the user.

If configuration allows delayed/asynchronous commit, the response may occur earlier than when the log is actually flushed. This reduces latency but creates a window in which a transaction already reported as successful can still be lost if the system suffers a severe failure. You must clearly understand the configuration and risk level before using it.

### 2.5. Data Pages Are Written Later

After commit, dirty pages can be written to data files by a background writer, page cleaner, or checkpoint. When the DBMS recovers after a crash, the log is used to bring pages back to a consistent state.

Therefore, **a durable commit** does not mean **every data page of the transaction has already been written to the table files**. This is an intentional design property of WAL.

## 3. The Write-Ahead Rule and Log Sequence Numbers

### 3.1. Log Sequence Number

Many DBMSs use a monotonically increasing log sequence number to locate write progress. SQL Server calls it the Log Sequence Number (LSN); PostgreSQL uses the WAL position; other engines have an equivalent sequence or offset.

A data page can track the most recent LSN associated with changes to that page. Before flushing that page, the DBMS must ensure the log has been flushed at least up to the required position. This is how the write-ahead rule is enforced.

LSNs help the DBMS:

- Determine how far the log has been written.
- Compare page state against the log during recovery.
- Establish checkpoint boundaries.
- Track replication or backup progress in systems that support it.
- Detect whether the log records required for a page have been flushed.

Not all DBMSs expose the exact same type of LSN or representation. The conceptual meaning is log ordering and recovery point.

### 3.2. Why Are Logs Usually Written Sequentially?

Logs are typically designed to append in change order. Sequential writes can utilize storage throughput much more efficiently than many random writes to scattered data pages.

A single transaction may modify multiple pages at different locations in the data files, yet log records can be grouped and written in an ordered stream. This allows commit to wait only for the log flush instead of waiting for each individual data page.

However, log writes can still become a bottleneck if storage has high flush latency, insufficient throughput, excessive queue depth, or many transactions contending on the same log stream.

### 3.3. Log Buffer and Flushing

The log buffer holds new records in RAM before writing them to the log file. The DBMS flushes the log when needed, for example:

- A transaction needs to commit with synchronous durability.
- The log buffer is nearly full.
- A background process needs to free buffer space.
- A checkpoint or maintenance mechanism requires the log to advance to a position.
- Replication/archiving requires the log to be written.

A small transaction may generate very few log bytes yet still have to wait for a flush. Therefore, commit latency does not scale linearly with the number of updated rows. Storage flush latency and group commit often have a major impact.

## 4. Commit, Durability, and Synchronization Levels

### 4.1. What Does a Durable Commit Mean?

In a synchronous durability model, when the DBMS returns `COMMIT` success, the log required to recover the transaction must be written through the operating system and storage durability mechanism. Typically, the DBMS uses `fsync` or an equivalent mechanism to request a flush.

If the storage device or hypervisor falsely reports flush completion without actual durability guarantees, durability may be compromised. Therefore, DBMS configuration and storage characteristics must be evaluated together.

### 4.2. Commit Does Not Require Flushing All Data Pages

At commit, the DBMS typically needs to flush the log up to the commit record, not write all modified pages. This reduces latency because the log is written sequentially and can batch multiple transactions.

Data pages are written later according to buffer manager and checkpoint policies. If a crash occurs, recovery replays the necessary changes. This mechanism enables transactions to commit much faster than forcing synchronous writes of every data page.

### 4.3. Synchronous vs. Asynchronous/Delayed Commit

| Mode | General Behavior | Trade-off |
|---|---|---|
| Synchronous commit | Waits for required log to be flushed before acknowledging | Stronger durability, latency depends on log flush |
| Asynchronous/delayed commit | May acknowledge before log is flushed | Lower latency, but recent commits may be lost on crash |
| Synchronous replication | May wait for replica acknowledgement per configuration level | Increases durability across nodes, but latency depends on network and replica |
| Asynchronous replication | Primary does not wait for replica acknowledgement before replying | Lower latency, but replica may lag and lose newest data on failover |

Exact names, scope, and semantics depend on the DBMS. Synchronous commit on the primary does not automatically mean the transaction is durably stored on another replica. Local durability and replication durability must be distinguished.

### 4.4. Do Not Disable Durability for Benchmarks

If you disable `fsync`, reduce flushing, or use delayed commit just to make a benchmark faster, the results no longer reflect the durability configuration the application will actually use. A weaker mode can be used in controlled experiments to measure the relative cost of log flushing, but the conditions must be explicitly documented and those numbers must never be used as production performance commitments.

## 5. Group Commit: Batching Multiple Transactions Into One Flush

### 5.1. How It Works

If multiple transactions commit close together in time, the DBMS can group their log records and commit records and flush them together in a single operation. Once the flush completes, all transactions whose commit records fall within that range can be acknowledged.

Conceptual example:

~~~text
Transaction A ----\
Transaction B -----+--> log buffer --> one durable flush --> acknowledge A, B, C
Transaction C ----/
~~~

Group commit reduces the number of physical flushes per transaction. It is especially useful when multiple concurrent clients are writing and log storage has noticeable flush latency.

### 5.2. Throughput and Latency

Group commit can increase throughput because a single flush serves multiple transactions. However, an individual transaction may wait briefly to be grouped into the next batch. This mechanism balances I/O efficiency and response time.

At very low load, few transactions arrive simultaneously so the batching benefit may be small. At high load, many transactions can share a flush, but if storage is already saturated, latency still increases.

### 5.3. Group Commit Does Not Replace Application-Level Batching

Group commit batches log flushes at the DBMS layer. Application-level batching combines multiple data operations into a single transaction or statement. The two techniques differ:

- Group commit lets multiple independent transactions share one flush.
- Batching transactions reduces commit count and can lower per-row overhead.
- Batches that are too large hold locks longer, increase log volume, and raise rollback cost.
- Transactions that are too small create excessive commits and network round-trips.

Measure batch size and concurrency against your SLA, and avoid lumping an entire workload into one giant transaction.

## 6. Checkpoints and Data Page Writes

### 6.1. What Is a Checkpoint?

A checkpoint is a process in which the DBMS records a recovery point and drives necessary dirty pages down to data files according to engine policy. Checkpoints help bound the amount of log that must be examined during recovery and manage the buffer cache.

A checkpoint is not a `COMMIT`. It does not decide which transactions succeeded at the business layer. Committed transactions are still determined by the log; uncommitted transactions may require undo or be handled according to the recovery mechanism.

### 6.2. Checkpoints and Log Retention

The DBMS cannot discard or reuse arbitrary old log segments if they are still needed for crash recovery, backups, replication, or archiving. Checkpoints and the progress of log-dependent components determine which log regions can be reused or cleaned up.

A lagging replica or a failing archive destination can retain logs longer than expected. The consequence may be growing WAL/redo usage, a full log disk, or disrupted write processing.

### 6.3. Checkpoints That Are Too Frequent or Too Infrequent

Checkpoints that occur too frequently can generate heavy data page writes, increase background I/O, and cause latency jitter. Checkpoints that are too infrequent can force recovery to process much more log and allow too many dirty pages to accumulate.

DBMSs have self-tuning mechanisms and dedicated parameters. Do not increase or decrease the checkpoint interval based on a single chart. Observe checkpoint duration, write rate, dirty buffers, log generation rate, recovery objectives, and storage throughput.

### 6.4. Checkpoint Spikes

When many dirty pages are written in a short time, storage can contend with log flushes and read queries. Commit latency p95/p99 can increase even when the log volume per transaction has not changed.

If commit latency spikes periodically, correlate checkpoint timestamps, data page writes, storage queue depth, and log flush latency. Determine whether checkpoints are creating I/O pressure or if another background job is running concurrently.

## 7. Crash Recovery: Redo and Undo

### 7.1. Why Is Recovery Needed?

A server can stop unexpectedly at any moment. After restarting, the DBMS must bring the database back to a consistent state, preserving committed transactions durably and removing the effects of uncommitted transactions according to engine semantics.

Recovery typically relies on the log and checkpoints. Conceptually, the DBMS determines the recovery starting point, analyzes transaction/page states, replays necessary changes, and undoes uncommitted changes if the engine architecture requires it.

### 7.2. Redo

Redo reapplies changes recorded in the log when the data pages on disk do not yet fully reflect those changes. For example, a transaction committed and its log flushed, but the updated page was still only in the buffer cache at the time of the crash. During recovery, the DBMS uses redo records to reconstruct the committed state.

Redo ensures that durability does not depend on data pages being synchronously written at commit time.

### 7.3. Undo

Undo reverses changes from uncommitted transactions or transactions that must be rolled back. How undo is stored and applied varies by engine. InnoDB has an undo log; SQL Server uses information in the transaction log for recovery/rollback according to its architecture; Oracle has undo segments for rollback and read consistency. PostgreSQL uses MVCC tuple versions and a cleanup mechanism rather than the traditional undo log model of InnoDB/Oracle.

Therefore, do not assume every DBMS has a separate undo log file or uses the same algorithm. The key takeaway is that atomicity requires the DBMS to eliminate uncommitted effects after recovery.

### 7.4. Recovery Can Slow Down Startup

If checkpoints are far apart, log volume is high, storage is slow, or transactions are long-running, recovery can take significant time. Some engines need to redo many pages and roll back incomplete transactions. This impacts RTO (Recovery Time Objective).

Checkpoint frequency, log generation rate, transaction size, storage performance, and replication/archiving can all affect recovery time. Optimizing commit latency should never undermine the ability to meet committed RTO/RPO targets.

## 8. How Popular DBMSs Organize Logs

Different products use different terminology and architectures. This section helps you recognize concepts when reading documentation and metrics; it does not replace version-specific official documentation.

### 8.1. PostgreSQL: WAL

PostgreSQL writes WAL records describing changes needed for recovery. WAL is written at monotonically increasing positions; a commit record marks transaction completion. In standard synchronous commit mode, PostgreSQL waits for WAL to be flushed up to the required position before returning success.

Related concepts:

- WAL buffers: log buffer region in shared memory.
- WAL writer and backends: components involved in writing WAL.
- WAL flush: writing logs to storage per durability requirements.
- Checkpoint: writing dirty buffers and marking a recovery point.
- `full_page_writes`: mechanism that logs full-page images after a checkpoint under certain conditions to protect against torn pages.
- WAL archiving: saving segments to support point-in-time recovery.
- Streaming replication: sending WAL to standbys.

PostgreSQL does not use a traditional undo log like InnoDB to roll back every `UPDATE`. MVCC stores tuple versions; `VACUUM` cleans up versions that are no longer needed. WAL serves crash recovery and replication, whereas MVCC tuple visibility is a separate part of the architecture.

Parameters that influence durability and performance include `synchronous_commit`, `fsync`, `wal_buffers`, `checkpoint_timeout`, `max_wal_size`, and `archive_mode`. Naming these parameters is not a recommendation to change them; understand their semantics and measure on your running version.

### 8.2. MySQL InnoDB: Redo, Undo, and Binary Log

InnoDB uses the redo log to recover changes at the storage engine layer. The undo log supports rollbacks and consistent reads under MVCC. The MySQL binary log records changes at the server layer for replication and point-in-time recovery in appropriate configurations.

When binary logging is enabled, commit may need to coordinate between InnoDB and the binary log via a two-phase commit mechanism so the two logs do not drift out of sync on crash. Thus, commit latency can be affected by both redo log flush and binary log synchronization.

Commonly referenced settings:

- `innodb_flush_log_at_trx_commit`: controls when the redo log buffer is flushed relative to transactions.
- `sync_binlog`: controls how often the binary log is synchronized to storage.
- `innodb_log_buffer_size`: size of InnoDB's log buffer.
- `innodb_redo_log_capacity`: configured redo log capacity in supported versions.

With `innodb_flush_log_at_trx_commit=1`, InnoDB flushes the redo log on every commit per engine semantics. Value `2` typically writes the log to the OS on each commit and flushes periodically; value `0` writes and flushes periodically. The latter two settings can lose the most recent transactions if the OS or server crashes, depending on the failure type and flush timing. Check version documentation and durability requirements before modifying them.

### 8.3. SQL Server: Transaction Log and LSN

SQL Server uses the transaction log to record changes and support redo/undo during recovery. Log records are positioned by LSN. When a transaction commits with delayed durability disabled, the engine typically must harden the necessary log records before acknowledging commit.

Concepts to recognize:

- Log buffer and log flush.
- LSN and log blocks.
- Virtual Log Files (VLFs) within the transaction log structure.
- Checkpoints and recovery.
- Log backups under the appropriate recovery model.
- Log reuse wait and log truncation.
- Delayed durability.

If the transaction log cannot truncate or reuse space because log backups have not run, or due to replication, availability groups, long-running transactions, or other reasons, the log file can grow. Increasing log capacity alone does not resolve what is holding the log open.

Delayed durability can return commit before the log is hardened, reducing latency at the risk of losing recent transactions on crash. Distinguish it from group commit, and never enable it merely to hit a benchmark number.

### 8.4. Oracle: Redo Log and LGWR

Oracle writes redo entries into the redo log buffer in the SGA. The background process LGWR writes redo to online redo log files. On `COMMIT`, a session typically waits for the corresponding redo to be durably written; the wait event is commonly called `log file sync`, while LGWR may experience waits related to `log file parallel write`.

Oracle also uses undo data for rollbacks and read consistency. Checkpoints coordinate dirty buffer writes and recovery progress. Online redo log groups rotate cyclically; archive logging saves filled redo logs to support recovery and standby databases.

When investigating, distinguish the time a session waits on commit from the time LGWR spends performing I/O. If `log file sync` is high while `log file parallel write` is low, the cause may involve commit scheduling, CPU, or foreground/background coordination rather than just slow storage.

## 9. Transaction Log vs. Binary Log, Replication Log, and Audit Log

Different log types can coexist while serving distinct objectives.

| Log Type | Primary Purpose | Replaces WAL/Redo? |
|---|---|---|
| WAL/redo/transaction log | Crash recovery and storage engine durability | Is the primary engine recovery log |
| Undo log | Rollback and/or consistent reads depending on engine | Does not replace redo |
| Binary log | Server-layer change recording, replication, and PITR in MySQL | Does not replace InnoDB redo |
| Logical replication/change stream | Transmitting logical changes to subscribers or external systems | Does not replace local crash recovery |
| Audit log | Recording activity trails for auditing | Does not replace transaction log |
| Application log | Recording application events and errors | Does not guarantee database transaction durability |

When replication or audit logging is enabled, additional log writes can increase CPU, I/O, and storage consumption. However, do not disable a log required for recovery, replication, or compliance solely to lower commit latency.

## 10. Reading Log Performance Metrics

Metric names and calculation methods vary across DBMSs. Select the corresponding metrics in your system and clearly record units, time intervals, and reset points.

### 10.1. Log Bytes Generated

The amount of log generated per second or per transaction indicates how much log data the write workload is producing. Compare log bytes against rows inserted/updated/deleted to spot changes that increase write amplification.

Updating a single row can generate many log bytes if it modifies multiple indexes, pages, or auxiliary structures. High log bytes are not automatically an error; evaluate them relative to the workload and logical change volume.

### 10.2. Log Flush Latency

Log flush latency measures how long the DBMS waits to durably write the log or the corresponding flush I/O time. This is a critical metric for small transactions with synchronous commits.

Check:

- Mean and p95/p99 latency.
- Flushes per second.
- Bytes per flush.
- Transactions served per flush, if available.
- Storage latency and queue depth.
- Wait time in foreground sessions.

A low mean can hide occasional very slow flushes. Applications sensitive to p99 may still experience slow commits even when the mean looks healthy.

### 10.3. Log Write Throughput and IOPS

Throughput indicates bytes written per second; IOPS indicates the number of I/O operations. A workload with many small flushes can be bottlenecked by latency/IOPS even if total bytes are low. A high-volume log workload can be bottlenecked by bandwidth.

Compare against storage limits, queue depth, write latency, and other workloads sharing the device. A volume with high throughput but high flush latency can still make commits slow.

### 10.4. Log Buffer Pressure

If the log buffer is too small or log generation spikes suddenly, the DBMS may have to wait for buffer space to be freed or write more frequently. Symptoms can include log buffer waits, frequent flushes, or corresponding DBMS wait events.

Increasing buffer size only helps when buffer pressure is the root cause. If the bottleneck is storage flush latency, a larger buffer will not make durable commits faster.

### 10.5. Checkpoint and Dirty Page Metrics

Monitor checkpoint duration, dirty pages, data page write rate, checkpoint write latency, and log retention. Checkpoints can generate background I/O load that competes with log flushes.

If commit latency rises periodically, correlate checkpoint activity with the storage queue. If log volume grows continuously, check whether a replica, archive process, or long-running transaction is retaining logs.

### 10.6. Wait Events

Wait events show what resource or event a session is waiting on. Common names include:

| DBMS | Example Related Wait/Metric | Investigation Direction |
|---|---|---|
| PostgreSQL | `WALWrite`, `WALSync`, or version-specific WAL wait events | WAL write/flush, storage, contention |
| MySQL InnoDB | Log waits, redo log write/flush metrics | Redo buffer, redo flush, storage |
| SQL Server | `WRITELOG` | Transaction log flush, log volume, storage latency |
| Oracle | `log file sync`, `log file parallel write` | Foreground commit wait and LGWR I/O |

Wait names and categorizations vary by version. High wait time indicates time spent blocked, but does not by itself prove the root cause. Combine it with I/O metrics, transaction patterns, and concurrency load.

## 11. Common Causes of Slow Commits

### 11.1. High Storage Flush Latency

Synchronous commits wait for the log to be flushed. If storage has high or unstable latency, p95/p99 commit latency will rise even when a transaction updates only a single row.

Check durable write latency, queue depth, IOPS, bandwidth, cache policies, and other workloads sharing the storage. Verify that the device and virtualization layer actually honor flush semantics.

### 11.2. Too Many Small Transactions

If an application opens a transaction, writes one row, and commits for every single operation, commits per second can become very high. Every transaction requires coordination and may participate in a flush.

Group commit helps share flushes, but it does not eliminate all overhead. If business logic permits, batching related operations into moderate-sized transactions can reduce commit frequency. Balance this against lock duration, rollback cost, and user-facing latency.

### 11.3. Overly Large or Long-Running Transactions

Large transactions generate substantial log volume, hold locks for a long time, and may retain data versions or required logs longer. On rollback, the engine has to process many changes. A long-running transaction can also block log truncation/reuse in some DBMSs, causing the log file to grow and forcing recovery to process larger rollbacks.

Splitting transactions into batches can reduce lock hold time and rollback size, but changes atomicity semantics. Split only when business requirements allow intermediate states and resume/idempotency mechanisms are in place.

### 11.4. Increased Log Volume From Indexes and Updates

Every index must be maintained when its indexed columns change. Adding many indexes, wide indexes, or frequently updating key columns can increase log bytes and I/O.

Review index count, index width, page splits, updated generated columns, and auxiliary structures. Drop redundant indexes only after verifying workload usage and dependent constraints.

### 11.5. Contention From Checkpoints or Data Writes

Checkpoints, page cleaners, backups, large scans, or batch jobs can contend for storage with log flushes. Measure log latency and data I/O concurrently to distinguish them.

### 11.6. Replication or Synchronous Standby

If commits wait for replica acknowledgement, network latency, replica load, or standby flushing can increase commit latency. Separate local log flush waits from remote acknowledgement waits. Replica lag or network jitter can produce significant tail latency.

### 11.7. Autogrowth and Log File Management

Expanding a log file under heavy load can cause pauses or I/O spikes depending on the DBMS and storage. Appropriate pre-sizing, monitoring free space, and setting alerts help prevent unexpected file growth.

Do not repeatedly shrink a log only to let it autogrow again. Repeated shrink/grow cycles create overhead and can fragment log structures or make operations unpredictable.

## 12. Improving the Write Path While Preserving Durability

### 12.1. Measure Before Changing

Capture a baseline of commit latency, log bytes, flush count, throughput, wait events, storage latency, checkpoints, and replication. Record read/write workloads as well, since write-path optimizations can affect caches and read query I/O.

### 12.2. Shorten Transactions

Keep transactions strictly limited to operations that must be atomic. Avoid making HTTP calls, waiting for user input, or performing long computations while a transaction is open.

Short transactions typically reduce lock hold time and the risk of long-running transactions. However, if splitting a transaction alters business atomicity, design state tracking, retries, and idempotency first.

### 12.3. Batch Appropriately

Grouping related write operations into batches can reduce round-trips and commit counts. Choose batch sizes based on throughput, lock duration, log volume, and p95/p99 latency.

For example, rather than committing each row independently, an application can insert rows in groups within one transaction if they belong to the same business unit. Do not bundle hundreds of thousands of rows into a single transaction just to lower commit count.

### 12.4. Reduce Unnecessary Log Generation

Consider:

- Dropping redundant indexes after verification.
- Avoiding `UPDATE` on a row when values have not changed.
- Updating only the columns that actually need modification.
- Using bulk loads or dedicated ingestion mechanisms when appropriate.
- Avoiding rewriting the same state repeatedly.
- Reducing unnecessary payloads and auxiliary structures.

Some bulk or minimal-logging operations come with prerequisites and can affect recovery/replication capabilities. Always verify DBMS semantics and documentation before using them.

### 12.5. Ensure Storage Suits Log Workloads

Transaction logs are often more sensitive to flush latency than raw sequential throughput alone. Measure actual storage behavior, verify proper cache/flush policies, ensure sufficient IOPS, and avoid excessive sharing with unrelated workloads.

Separating log and data onto different volumes can help if they contend for I/O, though it may not speed anything up if both share the same backend storage or another bottleneck exists. Benchmark on the actual configuration.

### 12.6. Tune Durability Settings Knowledgeably

Parameters such as `synchronous_commit`, `innodb_flush_log_at_trx_commit`, `sync_binlog`, or delayed durability alter flush timing and durability guarantees. They are not general-purpose performance switches.

Before changing them, clearly establish:
- At most which transactions can be lost in a crash?
- Is there a zero-data-loss requirement or specific RPO?
- Do replicas receive logs durably?
- Are backups and point-in-time recovery still met?
- Who approves the durability change?
- Are appropriate crash/recovery tests and re-measurements in place?

Do not weaken durability if business and operational requirements do not permit it.

## 13. Example: Analyzing Slow Commits in an Ordering System

Suppose an order creation API executes:

~~~sql
BEGIN;

INSERT INTO orders (order_id, customer_id, status, total, created_at)
VALUES (900001, 42, 'PENDING', 250.00, CURRENT_TIMESTAMP);

INSERT INTO order_items (order_id, product_id, quantity, unit_price)
VALUES
    (900001, 101, 2, 75.00),
    (900001, 205, 1, 100.00);

UPDATE inventory
SET available_quantity = available_quantity - 2
WHERE product_id = 101;

COMMIT;
~~~

Suppose the inserts and `UPDATE` complete quickly, yet the time from `COMMIT` to response accounts for most of p95 latency. Do not immediately increase the log buffer. Analyze systematically:

1. Measure total transaction duration from `BEGIN` to `COMMIT` and isolate commit wait time.
2. Collect log bytes and flush count per transaction.
3. Check wait events related to log flushing.
4. Measure storage write latency, IOPS, queue depth, and throughput.
5. Check whether group commit is batching multiple transactions.
6. Check whether checkpoints, backups, log archiving, or replication coincide with the slowdowns.
7. Identify whether indexes and triggers are increasing the number of log records.
8. Benchmark the same transaction at varying concurrency levels.
9. If storage latency is the cause, test an appropriate storage configuration in a test environment.
10. If commit count is too high, test reasonable business-level batching and re-measure lock duration and tail latency.

If metrics show local log flushes are fast while sessions still wait for a remote synchronous replica, the bottleneck lies in replication acknowledgement. If log flushes slow down right during checkpoints, investigate I/O contention. If log bytes per transaction increased after adding an index, evaluate write amplification.

Do not alter durability before defining the RPO requirement and how the application handles potentially lost transactions.

## 14. Benchmarking and Verification Process

### Step 1: Identify Critical Transactions

Select query/transaction fingerprints with high commit latency or total duration, high frequency, or direct business impact. Record transaction size and commit count.

### Step 2: Capture a Baseline

Measure over the same time window:
- Transactions/s and commits/s.
- p50/p95/p99 transaction duration and commit latency.
- Log bytes/s and bytes/transaction.
- Log flushes/s, bytes/flush, and flush latency.
- CPU, memory, storage latency, IOPS, bandwidth, and queue depth.
- Wait events, lock waits, deadlocks, and retries.
- Checkpoints, log archiving, and replication lag.

### Step 3: Formulate Hypotheses

For example:
- High flush latency due to storage.
- High flush count due to overly small transactions.
- High log bytes due to indexes or unnecessary updates.
- Commits waiting on a synchronous replica.
- Checkpoints causing I/O spikes.
- Log buffer pressure due to write bursts.

Each hypothesis must be tied to observable metrics and a specific time window.

### Step 4: Change One Factor at a Time

Test batch size, transaction duration, index set, storage class, or relevant parameters in a controlled environment. Do not change multiple factors simultaneously if you need to know what drove the improvement.

### Step 5: Keep the Same Durability Level

Before/after benchmarks must use identical commit and replication semantics when evaluating application or storage changes. If intentionally testing a different durability setting, separate the results into a distinct scenario and explicitly document the risk.

### Step 6: Run Representative Load

Use read/write ratios, transaction mixes, data volumes, and concurrency close to production. Run long enough to observe group commit, checkpoints, and background tasks. Measure p95/p99, not just the mean.

### Step 7: Verify Correctness and Recovery

Confirm that transactions remain atomic, constraints are not violated, replication/backups still function, and recovery meets targets. For durability changes, explicitly test crash scenarios under a safe testing procedure.

### Step 8: Monitor After Deployment

Monitor commit latency, log growth, free disk space, checkpoints, replication lag, errors, and recovery health. Save the baseline and rollback plan.

## 15. Common Misconceptions

**COMMIT means all data pages have been written to table files.** Typically a durable commit requires a log flush; data pages can be written later.

**WAL, redo log, and binary log are the same thing.** WAL is a principle; the redo/transaction log serves engine recovery; binary logs or logical logs can serve replication and PITR.

**Increasing the log buffer always makes commits faster.** If the bottleneck is storage flush latency, a larger buffer does not eliminate the required flush.

**Group commit breaks durability.** Group commit can still preserve synchronous durability; multiple transactions share one flush. It is different from delayed commit.

**A checkpoint commits all transactions.** Checkpoints manage dirty pages and recovery; transaction state is determined by the log and commit records.

**Increasing log file size speeds up commits.** Larger capacity can reduce autogrowth or retain more log history, but it does not by itself lower the latency of each flush.

**Disabling fsync is a safe optimization.** Disabling flush guarantees can cause data loss or corruption on failure. Do not use it as a default production optimization.

**A single log wait event proves storage is broken.** A wait shows what sessions are waiting on; correlate with storage, group commit, CPU, checkpoints, and replication.

**Higher commits/s always means a faster application.** Throughput can rise while p99 latency degrades or lock contention grows. Both must be examined.

## 16. WAL/Redo and Commit Investigation Checklist

- [ ] Have you identified the target transaction/query fingerprint to improve?
- [ ] Have you distinguished recovery logs, undo logs, binary/logical logs, and audit logs?
- [ ] Have you identified the active commit durability mode?
- [ ] Have you measured p50/p95/p99 commit latency?
- [ ] Have you measured log bytes/s, bytes/transaction, and flushes/s?
- [ ] Have you measured log flush latency and storage queue depth?
- [ ] Have you checked log buffer pressure and wait events?
- [ ] Have you checked group commit and transactions per flush if metrics exist?
- [ ] Have you correlated checkpoints with data page writes and commit latency?
- [ ] Have you checked log growth, archiving, backups, and replication lag?
- [ ] Have you checked indexes, triggers, and write amplification?
- [ ] Have you measured transaction size, duration, lock waits, and batch size?
- [ ] Have you benchmarked the same workload and durability level before and after?
- [ ] Have you assessed data loss risk and RPO before changing durability settings?
- [ ] Have you verified recovery and the rollback plan?

## Conclusion

Transaction logs, WAL, and redo are the foundation enabling a DBMS to guarantee that transactions can be recovered after a failure. The write-ahead principle requires necessary log records to be written before data pages; synchronous commits typically wait for the log to flush up to the commit record before acknowledging success. Dirty pages can be written later by a background writer or checkpoint. Group commit lets multiple transactions share a single flush, while redo/undo and checkpoints coordinate to recover a consistent database.

Commit performance depends on flush latency, log volume, group commit, transaction size, storage queues, checkpoints, replication, and durability settings. Measure both commit latency and throughput, correlate wait events with actual I/O, keep durability consistent when benchmarking, and make one evidence-backed change at a time. Write-path optimization is meaningful when it reduces cost while still meeting the system's atomicity, durability, replication, backup, and recovery goals.
