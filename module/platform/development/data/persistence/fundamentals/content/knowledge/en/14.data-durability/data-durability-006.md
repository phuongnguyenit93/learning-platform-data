# Checkpoints and Log-Based Recovery

In the **Data Durability** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, the central question is: **why can a database acknowledge `COMMIT` even before writing every modified data page to table files, and how does it restore a consistent state after a process or server failure?** Two mechanisms that commonly cooperate to solve this are **Write-Ahead Logging** (WAL) and **checkpoints**.

For a Java application’s persistence layer, understanding WAL and checkpoints explains transaction durability, database restart times, the differences among `COMMIT`, `flush`, backups, and point-in-time recovery, as well as write performance trade-offs. This lesson presents the general principles of transactional DBMSs and then uses **PostgreSQL** as a concrete example. Details in MySQL/InnoDB, SQL Server, or Oracle may differ and should not be assumed identical to PostgreSQL.

## 1. Why Writing Data to Disk Is Not Simple

A database usually does not modify table data files on disk directly on every `UPDATE`. It uses a **buffer pool/shared buffers** to hold data *pages* in memory. When modifying a row, the database may update a page in RAM, making it a **dirty page**: its in-memory contents are newer than what sits in the data file.

If every table page had to be written and synced to disk before every `COMMIT`, small transactions could wait on multiple random I/O operations. Databases need a way to record changes quickly in memory while still recovering data if RAM is lost.

Consider updating two accounts in one transaction:

```sql
BEGIN;
UPDATE accounts SET balance = balance - 100 WHERE id = 1;
UPDATE accounts SET balance = balance + 100 WHERE id = 2;
COMMIT;
```

Pages holding the two accounts may be written out to data files **at different times**. If the process stops midway, post-recovery state must never retain only the debit or only the credit of a committed transaction.

### 1.1. Three State Layers to Distinguish

| Component | What does it hold? | Can it be lost if process/OS fails? |
| --- | --- | --- |
| Database RAM buffer/cache | Data pages currently read or modified | Yes |
| Transaction log / WAL on storage | Info sufficient to recover changes per DB mechanics | Unsynced portions not yet durable can be lost |
| Data files on storage | Table/index pages written over time | Can lag behind committed state, or suffer partial page writes |

In particular, **writing into operating system buffers** does not necessarily mean data is durable across power loss. Durability also depends on `fsync`/I/O synchronization, storage devices, RAID/cache settings, filesystems, and power-loss protection.

## 2. Write-Ahead Logging: Logging Before Data Pages

**WAL** is the principle: **log information required to recover a change must be durably written before the data page carrying that change is durably written**. In other words, before the database allows a dirty page to update durable storage, it must ensure the necessary WAL records have reached a durable point.

When a transaction updates data, the DB generates WAL records carrying recovery information. Depending on the DB, records may express changes at the page level, operation level, or specialized structure level—not necessarily the verbatim SQL sent by the application.

```mermaid
flowchart TD
    A["Java app sends UPDATE"] --> B["DB modifies page in RAM"]
    B --> C["DB creates WAL record"]
    C --> D["WAL buffer"]
    D --> E["WAL written/synced durably"]
    E --> F["COMMIT acknowledged per durability config"]
    E --> G["Dirty page may be written to data file"]
    G --> H["Checkpoint / background page writes"]
```

This diagram expresses **durability constraints**, without imposing a strict total order on all background work. The database may interleave work and write pages before or after commit acknowledgement, provided WAL rules are upheld. For example, an uncommitted transaction can still cause some data pages to hit disk; recovery must prevent uncommitted changes from becoming confirmed business data.

### 2.1. Log Sequence Number (LSN)

Many DBMSs assign an order/position to WAL records; in PostgreSQL, this position is represented as an **LSN** (*Log Sequence Number*), typically formatted like `0/16B6A20`. An LSN identifies a spot in the WAL stream, tracking how far WAL has been written and where recovery must start.

Illustrative example (LSN placeholders are for explanation only, not real logs):

```text
LSN X1: WAL for UPDATE account A
LSN X2: WAL for UPDATE account B
LSN X3: WAL for transaction COMMIT

Data page A was already written; data page B is still dirty in RAM.
```

If the system halts right afterward, WAL durable through `X3` allows the DB to recover the required update for B. **Recoverability does not depend on both table pages having been written to disk before commit.**

In PostgreSQL, `synchronous_commit=on` with proper durability settings normally requires relevant WAL to be synced locally before acknowledging commit; with `synchronous_commit=off`, the application may receive success before the commit record is durable, so recently acknowledged transactions **may be lost after a crash**. Options for syncing to standbys depend on synchronous replication configuration. No single setting should be assumed as a universal promise across all DBs.

### 2.2. What Does WAL Protect Against?

WAL enables a database to recover after a process or server **crash**: restoring properly logged changes, resolving transaction statuses, and re-establishing a consistent state. WAL also enables backups/point-in-time recovery when properly paired with base backups and archived log segments.

WAL does not by itself solve every form of data loss:

- If **both data files and WAL are lost or corrupted** on the same device, local WAL alone cannot rebuild the database.
- If an application runs an accidental `DELETE` and commits legitimately, WAL reflects that operation; normal crash recovery does not "rewind" before committed actions.
- If hardware ignores write-sync requests, durability guarantees can be compromised.
- DB logs do not automatically undo emails, HTTP requests, or events already processed by external systems.

Therefore, WAL must be paired with **backups, restore testing, integrity checks, and incident recovery plans**.

## 3. What Is a Checkpoint?

A **checkpoint** is a recovery milestone created by the database coordinating data page writes and recording metadata needed to **bound the amount of WAL that must be replayed** after a crash. Instead of always re-reading logs since database initialization, the DBMS can start from a recovery position linked to a valid checkpoint.

In many production DBs, a checkpoint does not mean **every transaction pauses** or **all data is written out at a single instant**. Engines can implement **fuzzy checkpoints**: transactions continue running, dirty pages are written gradually, and WAL/checkpoint metadata describe a safe range for recovery.

### 3.1. Why Not Checkpoint After Every SQL Statement?

A checkpoint can generate substantial I/O because the database must write many dirty pages and sync related files. Running checkpoints too often increases write load, competes for I/O with queries, and can generate extra WAL on systems using full-page images. Conversely, checkpointing too rarely increases retained WAL volume and post-crash replay distance.

| Checkpointing too frequently | Checkpointing too infrequently |
| --- | --- |
| Frequent dirty-page write bursts, high I/O pressure | Must retain more WAL due to older recovery anchor |
| Can increase full-page images logged in WAL under relevant settings | Crash replay time can grow longer |
| Diminishing returns when hot pages are repeatedly dirtied | Harder to bound WAL disk usage if write rates surge |
| Can hurt write latency when buffers/storage saturate | Must factor into RTO and disk capacity limits |

Checkpoints are designed to **balance operational write overhead against recovery workload**, rather than maximizing commit speed or minimizing checkpoint counts in isolation.

### 3.2. Distinguishing Checkpoint, Commit, and Flush

| Activity | Purpose | Means every dirty page is in data files? |
| --- | --- | --- |
| Transaction `COMMIT` | Confirms transaction outcome per DB policy | **No** |
| WAL flush | Brings required WAL to durability per config | **No** |
| Writing a dirty page | Moves one modified page from memory to storage | Only that page |
| Checkpoint completion | Marks a guaranteed recovery milestone per DB mechanics | Does not mean pages dirtied while the checkpoint ran are all clean |
| Backup/restore | Creates and applies an independently restorable dataset | Separate workflow, not replaced by checkpoints |

**Common confusion:** `COMMIT` does not wait for all transaction data to reside in table files; and a checkpoint is not a command to "commit all transactions." Uncommitted transactions still follow isolation and their own termination rules.

## 4. Step-by-Step Crash Recovery

Consider an illustrative sequence:

```text
09:00  Checkpoint C0 completes; DB records safe redo position R0
09:02  T1 updates order A and COMMITs; WAL commit is durable
09:03  Some pages modified by T1 have not yet been written to data files
09:04  T2 updates order B without COMMITting yet
09:05  Database crashes; all RAM buffers disappear
09:06  Database restarts, locates valid checkpoint, and replays WAL
```

After restart, the goals are:

- **Committed changes from T1** remain effective, even if data files before the crash still held older versions.
- **Uncommitted changes from T2** must not appear as a completed transaction in user-visible results.
- Data structures, indexes, and metadata are brought to a consistent state per the DB’s recovery mechanics.

```mermaid
flowchart TD
    A["Crash: RAM state lost"] --> B["Read valid checkpoint metadata"]
    B --> C["Determine WAL position to replay from"]
    C --> D["Read WAL and apply required changes"]
    D --> E["Restore transaction statuses / visibility"]
    E --> F["Complete recovery per DB rules"]
    F --> G["Open for serving queries"]
```

In PostgreSQL, when crash recovery is needed, startup reads checkpoint info from the control file, uses the corresponding **redo location**, and reads WAL to recover data/metadata. WAL records include mechanisms to avoid misapplying changes already reflected on a page. A page can carry an LSN indicating how far it has been updated, helping replay recognize when a modification need not be repeated.

### 4.1. “Redo” and “Undo” Do Not Mean the Same Thing in Every Database

In transaction-system theory, crash recovery is often described via two goals:

- **Redo:** reconstruct updates needed that are not yet fully present on durable pages.
- **Undo:** remove or nullify effects of uncommitted transactions.

Classic recovery algorithms like **ARIES** separate *analysis → redo → undo* phases using transaction tables, dirty page tables, and specific log records. This is a useful model for understanding **general principles**, but **one must not infer that PostgreSQL implements ARIES verbatim**.

PostgreSQL pairs WAL with **MVCC** (controlling visibility of individual row versions). During crash recovery, it can replay physical changes, including changes created by uncommitted transactions. Post-recovery, uncommitted transactions are not marked committed, so their row versions **do not become valid visible data** under MVCC rules; cleanup is handled afterward. Hence, claiming "PostgreSQL sequentially scans WAL and reverses uncommitted updates via an ARIES-style undo log" is inaccurate.

### 4.2. Checkpoints Reduce Replay Work

Suppose 10 million changes occurred since a database was created. If every restart had to replay the entire historical log, recovery times would be huge. A checkpoint establishes a milestone certifying data pages were pushed out to storage as needed; recovery can begin from an **appropriate redo pointer**, rather than record #1 of the database’s lifetime.

One cannot naively assume replay always starts **after** the "checkpoint complete" record in WAL. With concurrent checkpoints, the redo pointer may lie **earlier than the checkpoint record itself**, because pages or operations starting before checkpoint completion still need WAL to finish recovery.

## 5. What If the Server Crashes Mid-Checkpoint?

This scenario illustrates why a checkpoint is not simply "save an instant snapshot."

```text
Checkpoint C1 begins
   ├─ writes part of dirty pages
   ├─ continues writing remaining pages
   ├─ new transactions keep writing WAL and modifying data
   └─ server crashes before C1 finishes
```

The database must rely on the **previous validly completed checkpoint** or metadata/WAL confirmed safe by its recovery protocol. It must never treat an incomplete checkpoint as a guaranteed anchor merely because some data pages were written.

Conversely, pages already written during an incomplete checkpoint do not necessarily have to be rewritten after the crash. WAL and page version info enable the DBMS to decide which redo steps actually need applying.

### 5.1. Fuzzy Checkpoints and Pages Dirtied During a Checkpoint

A checkpoint can start while page P is dirty, and while writing P, another transaction modifies P or page Q. The checkpoint milestone can still finish per DB rules **without freezing write activity**. Changes newer than the guaranteed milestone remain protected by WAL and can be replayed if not yet reflected in data files.

Thus, monitoring charts showing a successful checkpoint alongside dirty buffers immediately afterward **do not prove the checkpoint is broken**.

### 5.2. Torn Pages and Full-Page Images

Storage devices may not write an entire database page atomically. On power loss mid-write, a page can become **torn**: part old content, part new content.

PostgreSQL has the `full_page_writes` option. When enabled, after each checkpoint, **the first time a page is modified and requires WAL**, the system can record a full-page image in the WAL. This enables restoring the page if a data-file write was cut short. That is one reason overly frequent checkpoints can inflate WAL volume, though other operations also affect size.

Do not turn off `full_page_writes` merely to shrink WAL without carefully evaluating data risk and storage capabilities. Similarly, `fsync=off` can corrupt data after power loss and is not a safe default for production systems.

## 6. Checkpoints in PostgreSQL

This section focuses on PostgreSQL. Parameter and view names vary across versions; verify against the running version in real deployments.

### 6.1. What Triggers a Checkpoint?

PostgreSQL can perform a checkpoint when:

- The interval specified by `checkpoint_timeout` elapses.
- WAL volume approaches the threshold influenced by `max_wal_size`. This is a **soft** threshold, not a guarantee that the WAL directory never exceeds that value.
- An explicit checkpoint is requested or an administrative/server lifecycle event requires a consistent milestone.

`checkpoint_completion_target` controls how **spread out checkpoint work is** over the expected interval to avoid I/O spikes. Lengthening checkpoint intervals does not always improve performance: WAL is kept longer, consuming space and potentially lengthening recovery time.

Example read-only configuration checks (inspection only, no parameter changes):

```sql
SHOW checkpoint_timeout;
SHOW max_wal_size;
SHOW min_wal_size;
SHOW checkpoint_completion_target;
SHOW full_page_writes;
SHOW fsync;
SHOW synchronous_commit;
```

These parameters relate to one another, yet **do not mean the same thing**:

| Parameter | Primary effect | Notes |
| --- | --- | --- |
| `checkpoint_timeout` | Maximum time interval between timed checkpoints | WAL thresholds or other events may trigger sooner |
| `max_wal_size` | Checkpoint pacing target under WAL pressure | Soft target; retention for replication/archiving can grow directory larger |
| `checkpoint_completion_target` | Spreads checkpoint I/O across target window | Does not replace evaluating disk speed and latency |
| `full_page_writes` | Logs full page images to protect against torn pages | Impacts WAL generation volume |
| `fsync` | Requests durable write synchronization | Disabling can cause data loss or corruption on crash |
| `synchronous_commit` | Wait policy for durability/sync before reporting commit | Does not mean all data is flushed into table files |

### 6.2. Inspecting WAL Positions and Recovery Status

On a PostgreSQL primary, with appropriate privileges:

```sql
SELECT pg_current_wal_lsn();
SELECT pg_is_in_recovery();
```

`pg_current_wal_lsn()` reports the current WAL write position on the primary, **not a promise that all data or all WAL up to that point is durably synced**. `pg_is_in_recovery()` shows whether the server is in recovery mode (also useful when checking standbys).

PostgreSQL exposes checkpoint info via system functions/views, such as:

```sql
-- Requires appropriate permissions; exact columns depend on version:
SELECT checkpoint_lsn, redo_lsn, checkpoint_time
FROM pg_control_checkpoint();
```

`checkpoint_lsn` and `redo_lsn` mean different things: the checkpoint record sits at one position, while recovery may need to begin from an **earlier** redo position. This clearly illustrates why checkpoints do not simply truncate WAL starting right at `checkpoint_lsn`.

In PostgreSQL **17 and later**, `pg_stat_checkpointer` reports checkpoint activity statistics; earlier versions put related fields in `pg_stat_bgwriter`. Do not run a query copied from another version and interpret a missing column as "checkpoints are broken."

```sql
-- PostgreSQL 17+:
SELECT *
FROM pg_stat_checkpointer;
```

Key metrics to watch include timed vs. requested checkpoints, write and sync durations, buffers written, and correlation with WAL generation rates and query latency. Read counters **over intervals** rather than jumping to conclusions about current load from cumulative totals.

### 6.3. Manual `CHECKPOINT` Command

PostgreSQL offers the command:

```sql
CHECKPOINT;
```

This is an administrative command that triggers write and sync work, normally requiring elevated privileges. It is useful in lab environments or certain maintenance tasks, but **should not be invoked after every transaction or batch in a Java application**: checkpointing carries I/O overhead and does not replace `COMMIT`.

The `pg_switch_wal()` function for switching WAL segments (when permitted) **is not a checkpoint command**. Both serve different purposes, though they may appear together in backup/archiving workflows.

## 7. Crash Recovery Differs from Backup Restore and PITR

When a database restarts after a crash **and necessary local data files and WAL remain intact**, it performs **crash recovery** from local state and logs. This differs from losing the whole disk, severe data-file corruption, or wanting to roll back before a mistaken business action.

| Scenario | Goal | What is required |
| --- | --- | --- |
| DB process killed / server lost power, storage intact | Restore consistent transaction state prior to crash | Data files + required WAL/metadata remain available and durable |
| Data and WAL disks corrupted/lost | Restore service from an independent data copy | Valid backup, WAL archive if required by backup method, restore runbook |
| Operator accidentally ran `DELETE` and committed | Return to a moment before the mistake | Backup + continuous WAL chain and point-in-time recovery (if configured and within retention) |
| Need a copy for testing or host migration | Build a system from backed-up data | Base backup or logical backup suited to the goal |
| Primary fails, standby exists | Fail service over to replica | Replication/failover design, sync lag, and potential data-loss assessment |

**A checkpoint is not a backup.** It helps the database mark a recovery anchor on the active files; if the file set is lost, the checkpoint anchor is lost too. Likewise, keeping WAL without a matching base backup cannot restore a database whose data files are completely gone.

### 7.1. Concept of Point-in-Time Recovery (PITR)

**PITR** restores a database to a supported timestamp or WAL position, typically through:

1. A **recoverable consistent base backup** with its metadata.
2. A **continuous WAL sequence** sufficient to bridge from the backup to the recovery target, kept via archiving/retention policies.
3. A restore environment and configuration instructing PostgreSQL to fetch archived WAL and replay to the target milestone.
4. Verification of results, timeline/target handling, and procedures to resume serving traffic.

```mermaid
flowchart LR
    A["Base backup at T0"] --> B["Replay WAL T0 → T1"]
    B --> C["Replay WAL T1 → T2"]
    C --> D["Stop at target time"]
    D --> E["Verify recovered data"]
```

For example, a backup was taken on the 20th; on the 22nd an erroneous update committed at 14:05. If sufficient WAL segments from the backup until before 14:05 were archived and PITR is properly configured, a database instance can be restored to right before the erroneous action took effect. Target selection must rely on **actual commit timestamps and WAL order**, not merely when the client sent the SQL.

PostgreSQL recovery commands/configuration files vary by version, backup tool, and environment; this is a **separate operational workflow**, not running `ROLLBACK` on a live database to undo a transaction committed yesterday.

### 7.2. WAL Archiving and Log Retention Limits

In PostgreSQL, inspect related settings:

```sql
SHOW wal_level;
SHOW archive_mode;
SHOW max_wal_size;

-- If permitted to query stats views:
SELECT * FROM pg_stat_archiver;
SELECT * FROM pg_stat_wal;
```

`archive_mode` combined with a proper archive mechanism preserves completed WAL segments for backups/PITR. Having `archive_mode` enabled **does not automatically ensure** archiving works smoothly; monitor successful archives, failures, age of unarchived segments, and readability of archived files.

Old WAL can be recycled/removed only once no longer needed for crash recovery **and** all other retention constraints are met. Streaming replication, replication slots, archiving, or slow standbys can force the primary to hold WAL longer than expected. Hence, `max_wal_size` is not a hard cap on `pg_wal` directory size. Running out of disk due to retained WAL can stall normal database writes even while checkpoints run normally.

A **restartpoint** on a PostgreSQL standby plays a checkpoint-like role for standby WAL replay recovery, bounded by safe points in the primary’s WAL stream. Do not assume a standby always creates independent checkpoints on the exact same schedule as the primary.

### 7.3. RPO and RTO

Two related yet distinct operational objectives:

- **RPO** (*Recovery Point Objective*): acceptable data loss measured in time for the business. Near-zero RPO demands suitable sync/backup/recovery strategies; faster checkpoints **do not automatically** yield RPO = 0.
- **RTO** (*Recovery Time Objective*): maximum acceptable time to restore service. WAL replay volume, storage speed, database size, and service cutover steps all contribute.

Checkpoints typically influence **crash recovery workload** and thus can affect RTO. RPO also depends on commit durability, replication, backups/archiving, and data-loss policy. A system may restart quickly yet lose recent data, or retain every committed transaction yet require a long recovery window.

## 8. From `Connection.commit()` to Application-Level Guarantees in Java

In Java/JDBC:

```java
try (Connection c = dataSource.getConnection()) {
    c.setAutoCommit(false);
    try {
        updateAccount(c);
        insertBusinessEvent(c);
        c.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            c.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This snippet illustrates a **local transaction boundary**: two writes execute on the same connection and commit together. `updateAccount`/`insertBusinessEvent` are placeholder application methods; the connection comes from a `DataSource` configured so no other transaction is open. `try-with-resources` manages returning the connection, not commit/rollback logic.

The durability point lies in how `commit()` results are interpreted:

| Java-side outcome | What can be concluded? | Considerations |
| --- | --- | --- |
| `commit()` returns normally | DB acknowledged transaction per **active durability policy** | Do not infer all data file pages are checkpointed or written to disk |
| `commit()` throws network/timeout exception | Client is **uncertain** whether commit finished at DB | Do not blindly retry business actions causing side effects |
| `rollback()` succeeds after pre-commit error | Connection’s transaction rolled back per DB/driver | Does not undo external systems or previously committed transactions |
| `rollback()` also fails | Transaction/connection state may be untrustworthy | Keep both original and rollback errors; discard/evict connection via pool rules |

**The durability of `commit()` cannot be deduced from the Java API alone.** It also depends on DB configuration, WAL sync mode, replicas, storage devices, and failure handling. In PostgreSQL, `synchronous_commit=off` can reduce wait time while accepting the risk of losing recent commits on crash. `fsync=off` poses a much graver risk, including unrecoverable corruption, and should not be used just to boost benchmarks in environments needing durability.

### 8.1. Idempotency When the Client Does Not Know Commit Outcome

Suppose an application transfers money from A to B:

1. Java sends two `UPDATE`s and `COMMIT`.
2. DB commits and sends the reply.
3. Network drops before Java receives the reply.
4. Java reports a timeout, yet the DB transaction **may already have succeeded**.

If Java simply repeats the transfer request, money may be transferred **twice**. WAL/checkpoints protect consistency and durability on the DB side, but **cannot automatically solve** delivering commit notifications over a broken network.

A sound design assigns a unique `request_id` to each business operation, backed by a status table/unique constraint recorded inside the same transaction as data updates:

```sql
CREATE TABLE transfer_requests (
    request_id UUID PRIMARY KEY,
    from_account_id BIGINT NOT NULL,
    to_account_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount > 0),
    status VARCHAR(20) NOT NULL
);
```

When receiving the same `request_id` again, the service must **verify identical request parameters** and look up the durable state of the prior attempt instead of performing another update. To prevent two concurrent requests with the same ID from racing, clear unique-key/lock handling and transaction boundaries are needed. Where read replicas lag behind the primary, post-commit-error lookups must account for replication lag; reading from the primary may be necessary to avoid falsely concluding a request does not exist.

That is **business-layer idempotency**. It complements WAL/checkpoints without replacing database transaction guarantees.

## 9. Monitoring Checkpoints and WAL in Operations

Do not tune checkpoints based on assumptions like "more checkpoints means safer" or "less WAL means faster commits." Measure relevant signals first:

| Signal | What to inspect | Analytical action |
| --- | --- | --- |
| Frequent checkpoints driven by WAL volume | `max_wal_size`, WAL write rate, bulk write jobs | Compare timed vs. requested checkpoints and WAL generation rate |
| High checkpoint write/sync times | I/O limits, dirty buffers, storage latency | Correlate checkpoint metrics, disk latency, and query latency in the same window |
| Rapid WAL directory growth | Write rate, slow/failing archiver, replication slots, lagging standby | Identify which component is pinning WAL before changing limits |
| Slow database startup | WAL replay volume, disk throughput, startup/recovery logs | Correlate recovery logs with checkpoint timing and WAL to replay |
| High `COMMIT` latency | WAL flush/sync, storage device, synchronous replication config | Measure commit latency, WAL/replica waits; preserve business durability needs |
| Missing recent transactions after crash | WAL/replication sync policy, storage caches | Audit durability contracts, RPO design, and storage stack |
| Corrupted data/files after crash | `fsync`, `full_page_writes`, hardware, filesystem, backups | Prioritize preserving evidence, verification, and tested restore procedures |

### 9.1. Diagnostic Checklist on PostgreSQL

In environments permitting stats access, start with **read-only** queries:

```sql
SHOW server_version;
SHOW checkpoint_timeout;
SHOW checkpoint_completion_target;
SHOW max_wal_size;
SHOW full_page_writes;
SHOW fsync;
SHOW synchronous_commit;
SHOW archive_mode;

SELECT * FROM pg_stat_wal;
SELECT * FROM pg_stat_archiver;
```

Once the version is known, inspect the matching checkpoint view:

```sql
-- PostgreSQL 17 and later:
SELECT * FROM pg_stat_checkpointer;

-- PostgreSQL 16 and earlier:
SELECT * FROM pg_stat_bgwriter;
```

These commands depend on granted privileges, and not all `pg_stat_bgwriter` columns share identical meanings across versions. Beyond SQL stats, check database logs, disk I/O, transaction waits, replication lag, and backup repository health. Measure **counter deltas over time intervals**, rather than drawing conclusions from cumulative totals since server start/stats reset.

### 9.2. Things Not to Do Automatically

- Do not call `CHECKPOINT` at the end of every request or JDBC batch.
- Do not set `max_wal_size` very low without assessing checkpoint load and I/O.
- Do not manually delete WAL files in `pg_wal` to free disk space. Address the cause of WAL retention via proper administrative tools.
- Do not disable `fsync` or `full_page_writes` for benchmarks and carry those settings into production.
- Do not treat streaming replication as a backup able to undo user errors: legitimate accidental deletes replicate to standbys.
- Do not claim RPO/RTO targets are met without **testing restores and timing recovery** on production-scale datasets.

## 10. Thought Exercise: Crash Between Two Checkpoints

Suppose a database uses WAL and a durable synchronous commit policy, with the timeline:

| Time | Event | What is definitely durable |
| --- | --- | --- |
| T0 | Checkpoint `C0` completes | Valid recovery anchor of `C0` |
| T1 | Transaction A updates an account and commits successfully | Required WAL records for A are durable per configuration |
| T2 | A page modified by A remains dirty in buffer | Do not assume page was written to data file |
| T3 | Checkpoint `C1` starts and writes several pages | `C1` cannot yet be treated as a completed checkpoint |
| T4 | Transaction B changes order status, uncommitted | B must not be treated as a confirmed transaction |
| T5 | Server crashes while `C1` is still running | RAM lost; WAL/data files on storage remain |
| T6 | Server recovery | Uses valid checkpoint and required WAL to recover |

**Analysis:**

1. **Can A be recovered even if its data page was not flushed?** Yes. Durable WAL provides the basis to replay committed changes when needed.
2. **Can recovery start from an arbitrary point inside `C1`?** No. Recovery must use a DB-validated checkpoint/metadata; an incomplete checkpoint does not establish a trustworthy new anchor.
3. **Should B appear as a committed transaction?** No. The system must ensure uncommitted transaction changes never surface as valid final results after recovery.
4. **Must every WAL record since DB creation be replayed?** Usually not. Checkpoints bound WAL replay using a safe redo pointer.
5. **What if both the data disk and WAL disk are lost?** Checkpoints/WAL on lost drives cannot be used. Available backups, WAL archives if required by the restore method, and a verified restore procedure are needed.

### 10.1. Practice in an Isolated Environment

In a **test** PostgreSQL instance, you can create a simple table:

```sql
CREATE TABLE durability_demo (
    id INTEGER PRIMARY KEY,
    counter INTEGER NOT NULL
);

INSERT INTO durability_demo (id, counter) VALUES (1, 0);

BEGIN;
UPDATE durability_demo SET counter = counter + 1 WHERE id = 1;
COMMIT;

SELECT counter FROM durability_demo WHERE id = 1;
SELECT pg_current_wal_lsn();
```

To study crash recovery, use an isolated environment where you can intentionally terminate the DB process uncleanly, restart it, and inspect recovery logs. **Never induce intentional crashes on live systems serving users.** Before and after the failure, verify committed data remains accurate; inspect startup logs and WAL/checkpoint metrics. One lab experiment does not prove every hardware/power-loss scenario, but demonstrates why the database need not flush all table pages before acknowledging transactions.

To test **backup restoration**, run a separate experiment: take a base backup, verify continuous WAL archiving, pick a PITR target, restore into a separate environment, and confirm data at the target timestamp. Do not mistake restarting cleanly from local data/WAL files for full verification of storage device loss.

## 11. Self-Check Questions

**Question 1.** An application gets success from `Connection.commit()`, yet the page holding modified data is still dirty in RAM. Is the transaction guaranteed to be lost if the server crashes?

**Hint:** No. With appropriate durability settings, related WAL has been durably synced so the page can be replayed after a crash. The outcome depends on commit policy and storage hardware; do not equate commit completion with all data pages having been written.

**Question 2.** Why do checkpoints shorten crash recovery without being a backup mechanism?

**Hint:** They establish a safe anchor and WAL position to limit replay on the current file set, but do not create an independent copy of data when disks/data files are lost.

**Question 3.** Power fails while a checkpoint is partway through writing. Can the new checkpoint be considered complete?

**Hint:** No. Recovery must fall back to validated checkpoints and metadata, such as the previously completed checkpoint.

**Question 4.** Why can't we say PostgreSQL always uses ARIES’s exact three phases ("analysis, redo, undo")?

**Hint:** That is the theoretical model of one recovery algorithm. PostgreSQL pairs WAL with MVCC, handling visibility of uncommitted transactions without necessarily physically undoing every update per the ARIES model.

**Question 5.** If a mistaken `DELETE` committed yesterday, can running `CHECKPOINT` or restarting the database revert it?

**Hint:** No. You need backup restoration and sufficient WAL archives for PITR to before the mistaken commit, or an appropriate business remediation workflow.

**Question 6.** Does setting `synchronous_commit=off` mean the database loses internal consistency on every crash?

**Hint:** Not necessarily. This setting can lose some client-acknowledged commits near crash time, while PostgreSQL still designs recovery to maintain a consistent database state. It is a trade-off on **recent commit durability**, distinct from deliberately disabling core protections like `fsync`.

**Question 7.** Why does a money-transfer app still need an idempotency key despite using WAL, checkpoints, and transactions?

**Hint:** Because the network can drop after the DB commits but before the client receives the outcome. WAL cannot tell the client whether the outcome was confirmed over a broken connection. Unique request identifiers and durable state lookups prevent executing business actions twice.

**Key takeaway:** **WAL makes transactions durable without forcing every data page to sync immediately; checkpoints bound how much log needs replaying on crash; backups and PITR protect against failures local WAL cannot solve.** For Java persistence, understand the guarantee of `commit()`, design idempotency for disconnections, and verify recoverability through realistic operational drills.
