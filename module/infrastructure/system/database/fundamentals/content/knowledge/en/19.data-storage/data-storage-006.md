# Write-Ahead Logging (WAL), Transaction Commits, and Recoverability

A banking application reports **“Transfer successful”** after a customer transfers 2,000,000 VND. A few milliseconds later, the server loses power. Upon restart, the system must ensure the acknowledged transaction remains intact: the source account has been debited, the destination account has been credited, and the ledger contains the corresponding transfer record.

An online store needs the exact same certainty: when the DBMS returns success after a `COMMIT`, what has actually been written to storage? Have all table data pages been written out? If the server stops abruptly mid-write, how does the DBMS recover?

A core mechanism answering these questions is **Write-Ahead Logging (WAL)**. The DBMS writes the information needed for recovery to a log before writing the corresponding data pages to data files. When a transaction commits, the system must ensure the log records required for recovery reach durable storage according to the DBMS's configuration and commit contract.

This lesson belongs to the **Data Storage** chapter of the `DATABASE_FUNDAMENTALS` module. It covers the write-ahead rule, commit lifecycles, checkpoints, crash recovery, fsync, group commit, backups, point-in-time recovery, and differences across PostgreSQL, MySQL InnoDB, SQL Server, SQLite, and Oracle.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain WAL and the rule of **writing log records before writing data pages**.
- Distinguish in-memory buffers, data pages, WAL records, commit records, and checkpoints.
- Describe the conditions under which a DBMS acknowledges a transaction commit and the meaning of durability.
- Explain crash recovery, redo, undo, transaction logs, and why uncommitted data is never treated as a confirmed transaction.
- Distinguish WAL/redo logs from undo logs, binary logs, transaction logs, archive logs, and backups.
- Identify the roles of `fsync`/flushing, OS caches, storage controllers, and durability settings.
- Understand group commit, synchronous replication, and the limits of commit acknowledgment.
- Explain checkpoints, WAL archiving, and Point-in-Time Recovery (PITR).
- Compare how common DBMSs implement logging and recovery.
- Establish procedures for monitoring log space, fault testing, backups, and recovery.

## 2. What Is WAL and Why Must Logs Be Written Ahead?

### 2.1. Data Pages Are Not Necessarily Written Immediately on UPDATE

When an application runs:

```sql
UPDATE accounts
SET balance = balance - 2000000
WHERE account_id = 10;
```

the DBMS generally does not need to write the entire table data page out to storage before returning the statement result. It can:

1. Read the data page into memory.
2. Modify the record in the buffer cache.
3. Mark the page as a **dirty page** (modified in memory but not yet written to data files).
4. Write recovery metadata to the log per engine rules.
5. Flush data pages to storage later at an appropriate time, such as during a checkpoint or when reclaiming buffer frames.

This reduces random I/O and lets the DBMS batch multiple updates. However, if the server loses power before dirty pages are flushed, the DBMS still needs enough information to recover committed transactions.

### 2.2. The Write-Ahead Rule

Core principle:

> **A log record describing a change must be persisted durably before the data page containing that change is allowed to be written to persistent storage.**

This is the **write-ahead rule**. The log holds the information needed for the DBMS to replay (redo) or process changes after a crash.

A data page may not have been written yet, while its corresponding log records have already been flushed. If the server crashes, the DBMS uses the log to reconstruct committed state.

```mermaid
flowchart TD
    A["Application issues UPDATE"] --> B["DBMS modifies page in buffer cache"]
    B --> C["Create WAL / transaction log record"]
    C --> D["Flush log up to required LSN"]
    D --> E["COMMIT can be acknowledged per config"]
    B --> F["Dirty page awaits write"]
    F --> G["Checkpoint / background writer"]
    G --> H["Write data pages to storage"]
    H --> I["Old WAL reused only when no longer needed for recovery/replication"]
```

This diagram shows the conceptual flow. Exact ordering, flush timing, and buffer management depend on the DBMS.

### 2.3. What Does WAL Typically Record?

Logs can contain information such as:

- Transaction ID or operation identifier.
- Location of the change within a data page/file.
- Before/after images or operation descriptions sufficient for recovery.
- Commit/abort records.
- Structural and metadata changes.
- Sequence/LSN values identifying log order and position.

Not all DBMSs write the exact same record format. Some engines log physical page changes; some combine logical and physical metadata; some use separate undo logs or journals.

**WAL is not necessarily a full copy of every row after every UPDATE.** It is a log format tailored to the engine's recovery goals.

## 3. From Statement to COMMIT: What Steps Does a Transaction Pass Through?

Consider a funds transfer transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 2000000
WHERE account_id = 10
  AND balance >= 2000000;

UPDATE accounts
SET balance = balance + 2000000
WHERE account_id = 20;

INSERT INTO transfers (
    transfer_id, from_account_id, to_account_id, amount, status
)
VALUES (
    7001, 10, 20, 2000000, 'COMPLETED'
);

COMMIT;
```

This SQL snippet is a conceptual example; an application must verify rows affected on the source account, ensure the destination account exists, use a unique transaction identifier, and ensure all three changes belong to the same transaction.

### 3.1. Conceptual Lifecycle

1. **BEGIN:** DBMS initializes transaction context and tracks changes.
2. **Reads/writes:** affected pages are read and modified in buffers; the engine generates required log records.
3. **COMMIT:** DBMS appends a commit record to the log.
4. **Flush:** the log is flushed durably up to the required position per durability policy.
5. **ACK:** DBMS/driver returns commit acknowledgment to the client.
6. **Checkpoint/background write:** dirty pages are gradually written out to data files.
7. **Recycle/truncate/archive:** older log segments are reused or reclaimed only when no longer needed for crash recovery, backups, replication, or other consumers.

Key point: **an acknowledged COMMIT does not necessarily mean all data pages have been written to data files**. With WAL, durable log records can suffice to recover committed changes after a crash.

### 3.2. Commit Records and LSNs

Many DBMSs use a monotonic position in the log to track progress. In PostgreSQL, this position is the **LSN (Log Sequence Number)**. A transaction commit corresponds to a specific WAL position.

Conceptually:

```text
LSN 1000: transaction starts modifying data
LSN 1040: source account updated
LSN 1080: destination account updated
LSN 1120: transfer inserted
LSN 1160: commit record
              |
              +-- WAL flushed up to required position
              +-- DBMS can acknowledge commit per config
```

LSN is a concept for log position; format and inspection differ across DBMSs. **Never use LSNs as global transaction sequence numbers across independent servers.**

## 4. What Does a Successful COMMIT Mean?

### 4.1. Atomicity and Durability Are Related but Distinct Properties

ACID comprises:

- **Atomicity:** changes inside a transaction are treated as an all-or-nothing unit; if a transaction fails before committing, the DBMS does not allow partial changes to become confirmed state.
- **Consistency:** a valid transaction moves data from one rule-compliant state to another rule-compliant state.
- **Isolation:** concurrent transactions are coordinated according to the chosen isolation level.
- **Durability:** committed changes survive failures per the DBMS's durability contract and storage configuration.

WAL specifically supports **durability and recovery**, working alongside other mechanisms to uphold atomicity.

### 4.2. What Is Expected After Receiving Commit Acknowledgment?

With full local durability configured, when the DBMS reports commit success, the transaction's required log records have been flushed to a storage layer the DBMS trusts to be persistent. After a restart, crash recovery can restore that transaction even if some data pages had not been written out.

However, interpret this contract against actual configuration:

- Are options enabled that allow acknowledging commit before flushing logs?
- Does the storage device actually honor flush commands?
- Is any hardware write cache protected against power loss?
- Is confirmation required from a replica?
- Did the acknowledgment come from the DBMS itself or from a proxy/driver returning early?

**“Commit succeeded” is only meaningful within the guarantees of the configured DBMS and infrastructure.**

### 4.3. COMMIT ACK Does Not Mean Backed Up

A durable commit on the primary server does not automatically create an independent backup. If the disk fails completely, both data and logs on that drive may be lost.

- **Local durability:** preserves commits across crashes within the limits of local storage.
- **Replication:** ships data/logs to another node to maintain an operational copy.
- **Backup:** creates an independent copy for restoration after data loss or to return to a prior point in time.
- **Archive logs/WAL archives:** retain continuous log streams to recover or replay up to a desired point.

These mechanisms complement one another.

## 5. Flush, `fsync`, and the Persistent Storage Layer

### 5.1. Data Traverses Multiple Layers Before Reaching Media

A write request may pass through:

```mermaid
flowchart TD
    A["DBMS buffer / WAL buffer"] --> B["write system call"]
    B --> C["OS page cache"]
    C --> D["Filesystem / block layer"]
    D --> E["Storage controller / device cache"]
    E --> F["SSD / HDD / persistent media"]
```

When an application calls `write`, data may only have been copied into the OS cache. To request durable persistence, the DBMS invokes flush primitives such as `fsync`, `fdatasync`, or platform equivalents.

A flush call instructs lower layers to push data down to storage regarded as stable. However, **if firmware, controllers, or storage devices falsely report flush completion**, the DBMS cannot independently guarantee data survives power loss.

### 5.2. What Is `fsync`?

`fsync` is an OS system call requesting synchronization of file modifications to persistent storage under the OS/filesystem contract. DBMSs rely on `fsync` or equivalents to enforce durability.

Risks to understand:

- Devices with volatile write caches lacking power-loss protection.
- Controllers reporting completion before data is truly durable due to misconfiguration or faulty hardware.
- Filesystems or virtualization layers with differing flush semantics.
- Network storage needing end-to-end flush semantics.
- I/O errors during flush must be monitored; never ignore them while claiming full durability.

### 5.3. Never Disable `fsync` to “Speed Up” Production

Some DBMSs allow weakening or disabling synchronous log flushes. While this can boost benchmark numbers, it creates a data-loss window or corruption risk on OS/hardware failures.

PostgreSQL example:

```sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
```

`fsync = off` weakens crash-safety guarantees; **never disable it in production** merely to boost throughput. If testing raw speed, use reproducible non-production environments and document that production durability guarantees do not apply.

`full_page_writes` in PostgreSQL protects against certain torn-page scenarios after checkpoints by writing full page images to WAL when needed. It is a complementary safeguard, not a substitute for `fsync` or backups.

## 6. Crash Recovery: What Does the DBMS Do After an Abrupt Stop?

### 6.1. Why Is Recovery Needed?

Suppose the DBMS modified pages in buffers without flushing all of them to data files, and power fails. On restart, data files may contain:

- Some changes from committed transactions.
- Some un-updated pages.
- Pages written at different points in time.
- Changes from uncommitted transactions that happened to be written to data pages.

The DBMS must reconstruct a consistent state using its logs and transaction mechanisms.

### 6.2. Redo and Undo

Two common terms:

- **Redo:** replaying necessary changes to bring data to the state recorded in the log.
- **Undo:** rolling back/removing changes made by uncommitted transactions per engine rules.

Some recovery architectures analyze logs first, identify transactions active at the time of the crash, and perform redo/undo accordingly. The ARIES algorithm is a famous model with Analysis, Redo, and Undo phases; not all DBMSs implement ARIES verbatim.

### 6.3. Recovery Does Not Mean Replaying Every Application SQL Statement

The DBMS does not simply replay HTTP requests or re-execute every SQL statement in application order. Logs capture low-level engine metadata sufficient to restore structural and transactional state.

Example:

```text
Before crash:
  T1: updates A
  T1: commits
  T2: updates B
  T2: uncommitted
  Server crashes

After recovery:
  T1: committed changes preserved (redone if needed)
  T2: uncommitted changes do not become confirmed state
```

Implementation details vary: InnoDB uses redo and undo logs; SQL Server uses its transaction log for redo/undo; PostgreSQL replays WAL and uses transaction/MVCC state to determine visibility; SQLite recovers via rollback journal or WAL mode; Oracle uses redo and undo.

### 6.4. Not Every Engine Has an Identical “Undo Log” File

WAL is the write-ahead logging principle, yet recovery architectures differ. Some engines have a separate undo log; some record sufficient info inside a unified transaction log; some use rollback journals.

When studying redo/undo, distinguish:

- **Common goal:** after a crash, preserve committed transactions and eliminate uncommitted effects per contract.
- **Specific mechanisms:** log formats, undo records, page versions, transaction status tables, journals, and recovery algorithms of each DBMS.

## 7. Checkpoints: Shortening Recovery Work

### 7.1. What Is a Checkpoint?

While a DBMS runs, WAL keeps growing. If every crash required replaying logs from the dawn of database history, recovery times would become unacceptably long.

A **checkpoint** is a milestone where the DBMS records data/log synchronization progress and ensures required pages prior to that point are processed per engine rules. After a checkpoint, recovery can generally begin from a much more recent position rather than scanning the entire log history from database creation.

A checkpoint does not necessarily write every database page in a single instant. Many engines spread checkpoint writes over time via background processes and pacing policies.

### 7.2. How Do Checkpoints and WAL Relate?

- WAL records changes in log order.
- Dirty pages are flushed to data files progressively.
- Checkpoints confirm progress and establish recovery starting points.
- Older log segments can only be recycled once no longer needed for crash recovery, replication, backups, logical decoding, or other consumers.

Checkpoints that run too frequently can spike I/O and add write load. Checkpoints spaced too far apart can increase post-crash replay time and require keeping more WAL on disk.

### 7.3. A Checkpoint Is Not a Backup

A checkpoint does not create an independent copy of the database. If data files are deleted or storage devices fail, a checkpoint cannot substitute for a backup.

In PostgreSQL, checkpoints can be observed via statistics and settings; avoid issuing manual `CHECKPOINT` commands repeatedly simply because WAL size increases. Let automatic mechanisms operate as designed and tune based on metrics.

## 8. Group Commit: Multiple Transactions Sharing One Flush

### 8.1. Why Can Log Flushes Be Costly?

Flushing to persistent storage has far higher latency than CPU operations or memory writes. If every single transaction waited for its own isolated flush, commit throughput would be bottlenecked by device flush latency.

**Group commit** allows multiple transactions whose commit records arrive close together to share a single log flush. Once the log is flushed past all of their commit records, the DBMS can acknowledge multiple transactions together.

```mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant T2 as Transaction 2
    participant T3 as Transaction 3
    participant L as WAL / Log
    T1->>L: Append commit record
    T2->>L: Append commit record
    T3->>L: Append commit record
    L->>L: Single flush covers multiple commits
    L-->>T1: Commit acknowledged
    L-->>T2: Commit acknowledged
    L-->>T3: Commit acknowledged
```

This diagram illustrates the principle. Exact acknowledgment ordering, batching windows, and flush thresholds vary by engine.

### 8.2. Group Commit Preserves Durability When Properly Configured

Each transaction in the group still has its commit record persisted durably per contract. Group commit reduces flushes per transaction; it does not mean the DBMS skips durability.

Trade-offs can include:

- Higher commit throughput.
- Possible brief wait window to coalesce transactions.
- Commit latency depending on load and flush policy.
- Different behavior when synchronous commit or synchronous replication is configured.

### 8.3. Speeding Up Commits Without Sacrificing Durability

When commits are slow, check:

- Does WAL/log storage suffer high latency?
- Are overly short transactions generating excessive separate commits?
- Is group commit functioning effectively?
- Are transactions holding locks too long?
- Is synchronous replication enabled and adding network wait?
- Do storage devices provide sufficient IOPS and power-protected caches?

Never jump straight to disabling `fsync` or weakening commit durability just to inflate benchmark numbers.

## 9. How Do WAL, Redo Logs, Undo Logs, and Binary Logs Differ?

Similar names can serve distinct purposes.

| Component | Common Purpose | Replaces Backups? |
|---|---|---|
| **WAL** | Ordered change log for crash recovery and related features. | No. |
| **Redo log** | Information to replay recorded changes, typically for crash recovery. | No. |
| **Undo log** | Information to revert uncommitted changes or support consistent reads, depending on engine. | No. |
| **Binary log (MySQL)** | Logical/row change events used for replication and PITR alongside backups. | Not standalone as a full backup. |
| **Transaction log (SQL Server)** | Transaction log for recovery, rollback, log backups, and related features. | No. |
| **Archive log (Oracle)** | Archived copies of filled redo logs in `ARCHIVELOG` mode for recovery/backups/standby. | No. |
| **Rollback journal / WAL file (SQLite)** | Journal mechanism protecting transactions and recovery per journal mode. | No. |

### 9.1. MySQL: Redo Log and Binary Log Are Not the Same

InnoDB uses the **redo log** to recover engine state after a crash. The MySQL **binary log** records change events in the configured format, primarily for replication and PITR.

A transaction can involve both log systems. Redo flush settings and binlog sync settings affect durability, recoverability, and replication differently. Never assume binlogs make redo logs redundant, or vice versa.

### 9.2. Undo Logs Are Not Redo Logs

In InnoDB, undo logs support transaction rollbacks and consistent reads/MVCC. They are not backups, nor are they the sole record used to reconstruct all changes after a crash. Redo logs and undo logs play complementary yet distinct roles.

### 9.3. SQL Server Transaction Log

SQL Server writes its transaction log sequentially. Recovery uses it to redo/undo based on transaction state. **Log backups** under appropriate recovery models preserve the log chain for point-in-time recovery. The `.ldf` file itself is not an independent backup copy.

## 10. PostgreSQL: WAL and Commit Confirmation

PostgreSQL offers a clear example of a WAL-based architecture.

### 10.1. General WAL Flow

- Data changes generate WAL records.
- WAL is written to segments under the `pg_wal` directory.
- On commit, the DBMS flushes WAL up to the required position per `synchronous_commit`.
- Data pages are written later by the background writer or checkpointer.
- After a crash, PostgreSQL replays WAL starting from the appropriate recovery point.

**Never manually edit or delete files in `pg_wal`.** The DBMS manages segment lifecycles; deleting files manually can prevent the database from starting or recovering.

### 10.2. Inspecting Related Configuration

```sql
-- PostgreSQL: inspect selected WAL/durability settings.
SHOW fsync;
SHOW synchronous_commit;
SHOW wal_level;
SHOW full_page_writes;
SHOW max_wal_size;
SHOW checkpoint_timeout;
```

General meanings:

- `fsync`: whether changes are synchronized to persistent storage via OS mechanisms.
- `synchronous_commit`: when commit acknowledgment occurs relative to local WAL flushes and/or replica acknowledgments per mode.
- `wal_level`: how much information is written to WAL to support features like replication or logical decoding.
- `full_page_writes`: writes full page images under required conditions to protect against torn pages.
- `max_wal_size`, `checkpoint_timeout`: influence checkpoint pacing and WAL retention targets; not absolute hard caps in every scenario.

### 10.3. `synchronous_commit`

PostgreSQL supports levels such as `off`, `local`, `remote_write`, `on`, and `remote_apply` (depending on synchronous standby setup).

- `on` typically requires local WAL flush before returning commit success; if synchronous standbys are configured, it also waits for standby acknowledgment per sync rules.
- `local` requires local WAL flush without waiting for synchronous standby acknowledgment.
- `remote_write` and `remote_apply` specify different standby acknowledgment levels.
- `off` allows returning commit success before WAL is durably flushed; recent transactions may be lost on a server crash, although the database still recovers to a consistent state.

Check exact level names and behaviors against your PostgreSQL version, standby config, and failure modes. **Never use `synchronous_commit = off` for data requiring strict commit durability without explicitly accepting the data-loss window.**

### 10.4. Observing WAL Position

Example PostgreSQL inspection functions:

```sql
SELECT pg_current_wal_lsn();
SELECT pg_wal_lsn_diff(
    pg_current_wal_lsn(),
    '0/1000000'
);
```

These illustrate observing log position; replace the sample LSN with a valid LSN from your environment. Available functions and columns in `pg_stat_wal`/related views vary by version.

Do not subtract LSNs across different clusters to claim they are synchronized. To compare primary and standby servers, use the replication lag functions/columns designed for that relationship.

## 11. MySQL InnoDB: Redo, Undo, Doublewrite, and Binary Log

### 11.1. Components

InnoDB typically coordinates:

- **Buffer pool:** caches data pages in memory.
- **Redo log:** records changes needed for crash recovery.
- **Undo log:** supports rollbacks and consistent reads.
- **Doublewrite buffer/feature:** protects against certain torn-page writes, depending on version/configuration.
- **Binary log:** MySQL-level change log supporting replication and PITR.

### 11.2. `innodb_flush_log_at_trx_commit`

You can inspect configuration:

```sql
SHOW VARIABLES LIKE 'innodb_flush_log_at_trx_commit';
SHOW VARIABLES LIKE 'sync_binlog';
```

Common behavior in InnoDB:

| `innodb_flush_log_at_trx_commit` Value | General Behavior | Trade-off |
|---:|---|---|
| `1` | Writes and flushes redo log to storage on every commit (group commit may apply). | Strongest local durability guarantee per device/OS. |
| `2` | Writes log on every commit but flushes periodically, typically about once per second. | Recent transactions can be lost on OS crash/power loss. |
| `0` | Writes and flushes periodically, typically about once per second. | Potentially larger data-loss window; commits do not wait for redo writes as in mode `1`. |

Actual intervals depend on version, flush scheduling, and failure conditions. Do not treat “once per second” as a strict real-time timing guarantee.

`sync_binlog` controls binary log synchronization. When both durability and replication/PITR consistency are needed, evaluate **both redo log and binlog settings** alongside storage configuration. Tuning one variable safely does not automatically secure the whole logging system.

### 11.3. Do Not Confuse Redo Logs with Binlogs

- Redo logs serve InnoDB crash recovery.
- Binary logs serve replication and MySQL-level event replay.
- Undo logs support rollbacks and consistent reads.
- Physical/logical backups combine with binlogs in recovery strategies.

Point-in-time recovery requires a valid backup plus a continuous binlog chain from the backup point to the target time.

## 12. SQL Server: Transaction Logs and Recovery Models

SQL Server uses its transaction log to record modifications. Log writes are ordered, and commits must be hardened in the log per durability settings before acknowledgment under standard modes.

### 12.1. Recovery Models

Three common recovery models:

| Recovery Model | Characteristics | Recoverability |
|---|---|---|
| `SIMPLE` | Log space is managed/reused after checkpoints once no longer needed. | Does not support log backups for PITR like `FULL`. |
| `FULL` | Preserves the log chain and requires regular log backups to control log growth. | Can recover to a point in time within the log chain given full backups and an unbroken log chain. |
| `BULK_LOGGED` | Certain bulk operations are minimally logged under specific conditions. | Has restrictions on point-in-time recovery within log backups containing minimally logged bulk operations. |

Choose the recovery model based on RPO/RTO requirements and backup procedures. Setting `FULL` without taking regular log backups can cause the transaction log to grow continuously.

### 12.2. Inspecting Log Space

Administrative query example:

```sql
-- SQL Server: transaction log space currently used.
SELECT *
FROM sys.dm_db_log_space_usage;
```

Log backups, VLFs, long-running transactions, and checkpoints should be inspected using version-appropriate DMVs/tools. Never use repeated manual log shrinking as a substitute for proper backup scheduling and log sizing.

### 12.3. Log Backups Are Not Copying `.ldf` Files

Under the `FULL` recovery model, log backups are part of the recovery chain. Simply copying an `.ldf` file while the database is running is not a valid backup strategy. Use SQL Server's supported backup/restore mechanisms and verify the log chain.

## 13. SQLite: Rollback Journal and WAL Mode

SQLite is an embedded DBMS with a different architecture from multi-process database servers.

### 13.1. Two Common Journal Modes

- **Rollback journal:** before modifying a database page, SQLite saves original page contents needed for restoration in a journal. Upon commit under this mode, the journal is cleared per rules leaving the database consistent.
- **WAL mode:** modifications are appended to a `-wal` file; readers can keep reading consistent snapshots while a writer appends to WAL. Checkpointing moves committed WAL frames back into the main database file.

Enabling WAL mode:

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = FULL;
PRAGMA journal_mode;
PRAGMA synchronous;
```

Synchronous values and durability guarantees depend on journal mode, version, and environment. `FULL` is commonly chosen when strong durability is desired; `NORMAL` can improve throughput in WAL mode while permitting loss of recent transactions on power loss per SQLite's documented contract.

### 13.2. WAL Mode Does Not Support Multiple Concurrent Writers Like a Server DBMS

In WAL mode, multiple readers can execute concurrently with a writer, yet SQLite still allows only **one writer at a time**. Applications with multiple writing threads/processes must manage transactions, busy timeouts, and retries.

### 13.3. Checkpoints and Backups

Checkpointing transfers committed frames from the WAL into the main database file. If the WAL contains un-checkpointed frames, copying only the main database file while active can yield an inconsistent or incomplete copy.

Use the SQLite backup API or supported backup tools; do not arbitrarily copy or separate `-wal` and main files mid-write and expect a consistent backup.

## 14. Oracle Database: Redo, Undo, and Archive Logs

Oracle uses **redo logs** to recover changes and **undo** to support rollbacks, read consistency, and related features.

- **Online redo logs:** redo log groups written by `LGWR` per Oracle mechanisms.
- **Archived redo logs:** in `ARCHIVELOG` mode, filled redo logs are archived for recovery and standby databases.
- **Undo tablespace:** stores undo data managed by Oracle.
- **Checkpoints:** `DBWR` writes dirty buffers progressively, and checkpoint metadata guides recovery.

A database in `NOARCHIVELOG` mode has more limited recovery options than `ARCHIVELOG` when point-in-time recovery after a backup is required. Archive destinations, disk space, backups, and standbys require continuous management.

Do not manually delete archived redo logs before RMAN/backup policies confirm they are no longer needed for recovery or standbys. Use Oracle's backup management tools to preserve log continuity.

## 15. WAL Archiving, Backups, and Point-in-Time Recovery

### 15.1. WAL Is Not a Complete Backup

WAL generally records changes only. If data files are lost without a base backup, WAL alone cannot rebuild the entire database.

A PITR strategy typically requires:

1. A **base backup** taken at a known point.
2. A continuous stream of WAL/archive logs starting from the required position.
3. Metadata/configuration specifying how to recover.
4. An isolated recovery target so live production data is not overwritten before verification.
5. Periodic restore testing.

### 15.2. What Is Point-in-Time Recovery?

PITR lets you restore a database to a specific timestamp or log position prior to an error.

Example: at 14:05 an operator accidentally runs a destructive delete; the mistake is noticed at 14:12. You can:

- Restore the latest base backup onto a separate recovery host/cluster.
- Continuously replay archived logs up to just before 14:05.
- Verify the recovered data.
- Extract or switch required data back to the serving environment via controlled procedures.

PITR does not necessarily restore just one table in isolation. In PostgreSQL, PITR typically recovers the entire cluster/instance from the base backup and WAL; to rescue a single table, restore to a separate environment and export the needed data.

### 15.3. The WAL Chain Must Be Unbroken

A single missing WAL segment can halt log replay short of the desired target. Ensure you:

- Store archives in a location independent from the primary server.
- Monitor archive errors and lag.
- Provision adequate storage capacity and retention.
- Protect access permissions and integrity.
- Verify readability of archived logs.
- Avoid purging logs still needed by backups, standbys, or PITR windows.

### 15.4. PostgreSQL Archiving and Backup Example

Related configuration settings:

```sql
SHOW archive_mode;
SHOW archive_command;
SHOW wal_level;
```

Base backups can be created using `pg_basebackup` with appropriate procedures and privileges. Exact `archive_command` syntax, directory permissions, encryption, monitoring, and retention depend on infrastructure. **Do not simply enable archiving and assume PITR works**; validate with actual base backups, continuous WAL chains, and restore tests.

## 16. Replication and the Meaning of Commit Acknowledgment

### 16.1. Primary Commits, Replica May Lag Behind

In asynchronous replication:

1. Primary writes and flushes logs locally.
2. Primary acknowledges commit to the application.
3. Logs are shipped to replicas afterward.
4. Replicas receive, write, and replay logs on their own schedules.

If the primary is lost right after step 2 before replicas receive the logs, recently acknowledged transactions may be absent on replicas. Failing over to such a replica risks data loss.

This illustrates the gap between **local durability** and **multi-node durability**.

### 16.2. Synchronous Replication

Synchronous replication can require the primary to wait for replicas to confirm logs were received, flushed, or replayed up to a threshold before acknowledging commit. Exact confirmation tiers vary:

- Received in replica memory.
- Written/flushed to replica persistent storage.
- Replayed and visible to snapshots.

Not all synchronous modes guarantee the replica has already applied the transaction in the same way. Always verify exact DBMS semantics.

### 16.3. Replication Does Not Replace Backups

Replication replicates logical mistakes too:

- An accidental `DELETE` gets replayed onto replicas.
- Ransomware or application bugs can corrupt every synchronized copy.
- Destructive administrative changes propagate across replicas.

Independent backups, retention policies, and PITR allow rolling back prior to errors. You need both replication and backups according to RPO/RTO targets.

## 17. Failure Scenarios and Expected Data States

| Failure Moment | State to Understand | Recovery Direction |
|---|---|---|
| Before transaction writes WAL | No durable change from that operation exists yet. | Transaction cannot be confirmed. |
| After partial WAL write, before commit | No durable commit record exists. | DBMS recovers from logs and excludes uncommitted changes per engine design. |
| Commit record created, not yet flushed | Local durability cannot be claimed. | After crash, transaction may not exist if commit record was not persisted. |
| Commit record flushed, data page unwritten | Transaction committed under local durability settings. | Crash recovery redoes changes from WAL/logs as needed. |
| Commit acknowledged, client response lost | Client does not know outcome; DBMS may have committed. | Query status using operation/idempotency key; never blindly re-issue. |
| Checkpoint mid-write across pages | Some pages written, others not yet written. | WAL/checkpoint metadata restores a consistent state. |
| Primary commits, async replica lags | Primary is locally durable; replica may lack latest transactions. | Evaluate replication lag and failover policies. |
| Complete data volume loss | WAL on the same volume may also be lost. | Restore base backup and archived logs from independent storage. |

Key takeaway: **ACK time, log flush time, data page write time, and replica replay time are four separate milestones**.

## 18. Log Volume, Checkpoints, and Operational Pressure

### 18.1. Why Can WAL Grow Rapidly?

- High data write rates.
- Large transactions modifying many pages.
- Slow checkpoints or slow archiving.
- Lagging replicas.
- Backup/replication slots pinning old logs.
- Stalled logical decoding consumers.
- Long-running transactions holding snapshots or required resources.

In PostgreSQL, replication slots can retain WAL even when archiving and checkpoints progress. In SQL Server, long transactions can block log truncation. In MySQL, binlog retention and redo log sizing must be managed relative to replication/PITR needs.

### 18.2. Never Handle Full Logs by Manually Deleting Files

When logs fill up or volumes run out of space:

- Transactions may fail to commit.
- The database may stop accepting writes.
- Archiving and replication stall.
- Crash recovery or startup may fail if required files are deleted manually.

Diagnose why logs are retained: failing archive commands, orphaned slots, missing log backups, long transactions, slow replicas, or under-provisioned disk. **Never delete WAL, redo, or transaction log files directly via filesystem commands.**

### 18.3. Metrics to Monitor

- WAL/log generation rate over time.
- Log disk space used and available.
- Last successful archive timestamp and archive backlog.
- Checkpoint frequency, duration, and pages written.
- Replica receive/replay lag.
- Longest-running transaction and uncommitted transaction age.
- Flush counts, flush durations, and storage latency.
- I/O errors, `fsync` failures, and hardware alerts.
- Commit/rollback rates and commit latency p50/p95/p99.
- Backup restore readiness and log replay verification.

### 18.4. Do Not Increase Checkpoint Frequency Just to Shrink WAL Without Measuring

Overly frequent checkpoints can cause write spikes and heavy I/O. Overly infrequent checkpoints lengthen recovery and hold more WAL. Tune based on workload, latency, storage throughput, recovery time objectives, and DBMS documentation.

## 19. Designing Backups and Recovery Around RPO/RTO

Two standard objectives:

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time.
- **RTO (Recovery Time Objective):** maximum tolerable time to restore service.

Examples:

| Requirement | Meaning |
|---|---|
| RPO = 0 for acknowledged commits | Requires strict durability contract, verified flush behavior, and potentially synchronous replication depending on failure scope. |
| RPO = 5 minutes | Tolerates losing up to ~5 minutes of data under the defined failure model; verify backups/logs/replication accordingly. |
| RTO = 15 minutes | Restore workflow, standby capacity, bandwidth, and automation must complete within target. |
| RTO = 8 hours | Slower restore procedures may suffice, though actual timing still must be tested. |

Do not infer RPO solely from backup frequency. With nightly base backups and continuous WAL archiving, PITR can bring potential data loss close to the incident point—provided the WAL chain is intact and stored safely.

### 19.1. Practical Backup Workflow

1. Choose backup tools supported by the DBMS.
2. Store backups in a different failure domain from the primary database.
3. Encrypt backups and restrict access privileges.
4. Retain continuous WAL/binlog/transaction/archive logs as required.
5. Verify checksums or manifests per tooling.
6. Monitor backup failures, duration, and storage usage.
7. Test restoring into an isolated environment.
8. Reconcile data after restoration.
9. Record actual restore duration and validate against RTO.
10. Repeat periodically, especially after configuration or version changes.

### 19.2. Backup Job Success Does Not Prove Restore Success

Having a backup file on disk does not guarantee:

- It is readable.
- Required logs exist to reach the target recovery point.
- Encryption keys and configurations are available.
- The DBMS version is compatible.
- Adequate target disk space exists.
- Applications can connect and business data is consistent.

**A tested restore is far stronger operational evidence than a green backup job status.**

## 20. Testing Crash Recovery and Durability

Never pull the power plug on a production server. Use isolated test environments, reproducible data, and controlled fault injection.

### 20.1. Testing Committed Transactions

1. Create a transaction with a unique identifier.
2. Write changes across multiple tables.
3. Wait for the DBMS to acknowledge `COMMIT`.
4. Terminate the process/VM per an approved test scenario.
5. Restart the DBMS.
6. Verify all committed changes persist consistently.

Never issue forced kills or abrupt stops on hosts carrying irreplaceable data; test in dedicated environments and understand platform caching effects.

### 20.2. Testing Uncommitted Transactions

1. Begin a transaction.
2. Write changes across tables.
3. Do not commit.
4. Trigger a crash in the test environment.
5. Restart.
6. Verify uncommitted changes did not become confirmed data.
7. Reconcile affected tables and constraints.

### 20.3. Testing Lost Commit Acknowledgments

1. Client sends `COMMIT`.
2. DBMS commits.
3. Test proxy severs the connection before the client receives ACK.
4. Client treats outcome as unknown.
5. Client checks status via operation ID/idempotency key.
6. Verify no duplicate side effects occur.

This test separates **DBMS durability** from **client outcome visibility**.

### 20.4. Testing Backup/PITR

- Take a base backup.
- Run a series of transactions with timestamp markers.
- Archive WAL/binlogs/logs per procedure.
- Simulate a logical error after a marker.
- Restore to just before the error.
- Verify row counts, balances, keys, and critical business data.
- Measure total elapsed time from restore start until the application can serve.

### 20.5. Test Matrix

| ID | Test Case | What Must Be Proven |
|---|---|---|
| R01 | Commit, then crash | Confirmed transaction is recovered. |
| R02 | Write without commit, then crash | Uncommitted transaction does not become committed state. |
| R03 | Crash before data pages checkpoint | WAL/logs suffice to recover committed changes. |
| R04 | Lost ACK after commit | Client queries outcome accurately without duplicating operations. |
| R05 | WAL/archive destination full | Alerting fires and issue is resolved cleanly without manual log deletion. |
| R06 | Missing archive log | PITR detects inability to advance past the gap. |
| R07 | Replica lag followed by primary failure | Failover adheres to documented RPO. |
| R08 | Base backup + log restore | Recovers cleanly to the selected point in time. |
| R09 | Storage flush failure | DBMS reports errors rather than falsely confirming durability. |
| R10 | Very long-running transaction | Log retention and checkpoint impact are monitored. |
| R11 | Corrupted backup or missing key | Detected by verification before a real incident occurs. |
| R12 | DBMS upgrade | Backups, WAL/logs, and recovery workflows match the target version. |

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| “COMMIT returning success means all data pages are written to disk.” | WAL/logs may be durable while dirty data pages flush later. |
| “WAL is a database backup.” | WAL records changes for recovery; PITR requires base backups and continuous log chains. |
| “With a replica, backups are unnecessary.” | Logical mistakes replicate too; independent backups with retention are essential. |
| “Checkpoints are when the database gets backed up.” | Checkpoints are recovery/flush milestones, not independent backups. |
| “`fsync` is just a performance toggle.” | It directly governs durability; disabling it risks data loss or corruption after crashes. |
| “WAL only contains committed transactions.” | Logs can record changes from uncommitted transactions; recovery distinguishes states. |
| “Redo and undo are the same log.” | They serve distinct purposes; engine architecture dictates how each is stored. |
| “MySQL redo log and binary log are the same.” | Redo serves InnoDB recovery; binlog serves MySQL replication/PITR. |
| “If logs fill up, just delete old log files.” | Logs may still be needed for recovery/replication; resolve retention causes via DBMS tools. |
| “Synchronous replication always means the replica replayed the transaction.” | ACK can mean received, flushed, or applied; check exact configuration. |
| “A successful backup job is enough.” | You must test restores and reconcile data. |
| “A commit timeout means the transaction rolled back.” | The client may simply lack visibility into a commit that succeeded; check by operation ID. |
| “SQLite WAL allows multiple concurrent writers.” | SQLite still serializes to one writer at a time. |
| “Increasing checkpoint frequency always speeds up recovery for free.” | Overly frequent checkpoints raise I/O and write overhead. |

## 22. WAL and Recoverability Operations Checklist

Before putting a database into production, verify:

1. **Durability contract:** how far does a commit ACK guarantee flushes?
2. **Storage:** do devices, controllers, and filesystems honor flush semantics?
3. **WAL/log configuration:** are durability levels, sizing, checkpoints, and archiving appropriate?
4. **Backups:** do base backups and off-host independent copies exist?
5. **Log chain:** are WAL/binlog/transaction/archive logs continuous with sufficient retention?
6. **Replication:** async or sync; does ACK mean received, flushed, or applied?
7. **Monitoring:** are alerts configured for disk space, archive lag, replication lag, `fsync` errors, and commit latency?
8. **Recovery runbook:** who executes it, with which tools, to which target, and how is it verified?
9. **RPO/RTO:** are targets quantified and empirically tested?
10. **Crash testing:** have committed/uncommitted crashes and lost ACKs been tested?
11. **Security:** logs and backups can contain sensitive data; are permissions and encryption enforced?
12. **Capacity:** is headroom sufficient for log growth, backup storage, archive retention, and restore duration?

### Incident Decision Flow

```mermaid
flowchart TD
    A["Database or application incident"] --> B{"Is DBMS still running?"}
    B -->|"Yes"| C["Inspect transactions, logs, I/O, and locks"]
    B -->|"No"| D["Start per runbook, let DBMS run crash recovery"]
    D --> E{"Recovery completed?"}
    E -->|"No"| F["Preserve logs/data, diagnose; never delete files manually"]
    E -->|"Yes"| G["Reconcile transactions and application state"]
    C --> H{"Data loss or storage corruption?"}
    G --> H
    H -->|"No"| I["Restore service, monitor, and document"]
    H -->|"Yes"| J["Select backup + log chain and PITR target"]
    J --> K["Restore in safe target environment"]
    K --> L["Verify data, keys, totals, and business invariants"]
    L --> M["Cut over service per recovery plan"]
```

This diagram is an orchestration outline only. Real incidents may require halting writes, isolating hosts, preserving evidence, and engaging DBA/storage teams per operational runbooks.

## 23. Scenario Exercises

**Scenario 1 — Commit acknowledged but data page not yet written.** A transaction commits and the DBMS returns success. Power fails before the next checkpoint. Is the data guaranteed lost?

**Hint:** No under standard WAL/durability designs. If required logs flushed durably, crash recovery can redo committed changes even though the data page had not been written.

**Scenario 2 — Power loss before commit record flushes.** An application issues `COMMIT`, and power fails before the commit record reaches durable storage. Can you assume the transaction committed?

**Hint:** No. After recovery, the transaction may not exist as confirmed state. Clients must resolve unknown outcomes using an operation ID/idempotency key.

**Scenario 3 — Dirty page and WAL.** A data page is written to storage while its corresponding WAL record has not been flushed yet. Why does this violate the write-ahead rule?

**Hint:** If a crash occurs, the DBMS may lack sufficient log history to recover or handle the modified page. Required WAL records must precede data page writes.

**Scenario 4 — Checkpoints.** An operations team assumes minute-by-minute checkpoints equal minute-by-minute backups. Is that true?

**Hint:** No. Checkpoints coordinate dirty page writes and recovery points; they do not create independent copies. Backups and archive logs are still required.

**Scenario 5 — PostgreSQL `synchronous_commit`.** A DBA sets `synchronous_commit = off` to cut latency. Can they still claim every acknowledged commit survives power loss?

**Hint:** No. This setting can ACK before WAL flushes; recent transactions can be lost on a crash. Explicitly accept the risk or choose an appropriate durability setting.

**Scenario 6 — MySQL binlog intact while redo log has issues.** Can you ignore redo logs because binary logs still exist?

**Hint:** No. Redo logs and binlogs serve different purposes. InnoDB needs redo logs for crash recovery; binlogs serve replication/PITR through a different mechanism.

**Scenario 7 — SQL Server log growing continuously.** A database is in the `FULL` recovery model without periodic log backups. Why might the transaction log fail to free space as expected?

**Hint:** The log chain must be maintained, and log backups are required for truncation under `FULL` recovery. Establish a log backup schedule rather than repeatedly shrinking to mask symptoms.

**Scenario 8 — SQLite WAL.** An application copies only the main database file while an active `-wal` file exists. Is the copy guaranteed to hold all committed transactions?

**Hint:** No. The WAL may hold committed frames not yet checkpointed into the main file. Use the backup API or consistent backup tooling instead of copying files ad hoc.

**Scenario 9 — Async replica.** The primary acknowledges a commit while a replica lags. The primary fails and the system fails over immediately to the replica. Can the newly acknowledged transaction be lost?

**Hint:** Yes, depending on what log position the replica received/replayed and failover rules. Local durability does not imply replica durability.

**Scenario 10 — Backup job succeeded.** A job reports success, yet restore was never tested. Is that sufficient proof of meeting RTO?

**Hint:** Not yet. Run restore tests, measure actual duration, verify the log chain, encryption keys, versions, and reconcile data.

**Scenario 11 — WAL volume full.** PostgreSQL stops accepting writes because WAL/archives are retained. Should old segments in `pg_wal` be deleted manually?

**Hint:** No. Identify archive failures, replication slots, standby lag, or stalled consumers; use DBMS tools and procedures to release space safely.

**Scenario 12 — `fsync` and device caches.** The DBMS calls flush, yet a storage controller uses a volatile cache and reports completion prematurely. Can the DBMS guarantee data survives power loss?

**Hint:** No, not if hardware violates the flush contract. Use power-protected caches, reliable firmware/controllers, and infrastructure testing.

**Scenario 13 — Crash mid-transfer.** A transaction debits account A but crashes before crediting B. After recovery, what must hold true?

**Hint:** An uncommitted transaction must not leave half-applied state. Recovery must restore a consistent atomic state: either both steps committed or neither became confirmed state.

**Scenario 14 — Group commit.** Three transactions are acknowledged after one shared flush. Is only the final transaction protected?

**Hint:** No. If the flush covered the commit records of all three transactions, each is protected according to the engine's durability rules.

**Scenario 15 — PITR.** You have Monday's base backup and continuous WAL archives through Friday. An accidental delete happened Thursday. Can you recover to right before the delete?

**Hint:** Yes, provided the base backup is valid, WAL is unbroken, and PITR configuration is complete; restore into a separate environment, pick the exact target, and verify results.

## Summary

**WAL is the mechanism of writing log records before data pages**, enabling DBMSs to recover committed changes after unexpected shutdowns. Commit ACK, log flush, data page writes, checkpoints, and replica replay are distinct milestones. Understanding this order explains why committed transactions survive even when modified data pages have not yet flushed to data files.

Recoverability does not depend on WAL alone. It also depends on `fsync` and hardware storage, engine redo/undo designs, checkpoints, durability settings, log archiving, replication, backups, and tested restore procedures. PostgreSQL, MySQL InnoDB, SQL Server, SQLite, and Oracle each have distinct implementations; never swap similarly named settings across engines assuming identical guarantees.

In operations, explicitly define **RPO, RTO, and commit contracts**, monitor log volume and lag, store backups and archives in separate failure domains, and rehearse restores regularly. A trustworthy database is not merely one that returns `COMMIT`; it is one that **preserves what it confirmed and has proven procedures to recover data after failure**.
