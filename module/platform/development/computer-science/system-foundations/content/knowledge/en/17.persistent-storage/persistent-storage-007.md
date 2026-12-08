# Write-Ahead Logging, Checkpoints, and Crash Recovery

A database management system may have modified data in memory without yet writing data pages down to storage when a server loses power or a process terminates abruptly. To guarantee that confirmed transactions are not lost and incomplete transactions leave no partial state, the system needs a recoverable mechanism for recording changes. **Write-ahead logging (WAL)** solves this by writing change descriptions to a durable log before writing the corresponding data pages. On restart, the system reads the log to redo necessary changes and undo uncommitted ones.

WAL is typically paired with **checkpoints**, which bound the amount of log that must be examined during recovery. A checkpoint records a recovery point and recovery metadata; it does not replace backups, nor does it mean all running transactions have finished. A sound WAL design must define the write order of logs and data pages, when commits are acknowledged, how data is flushed to devices, how partial writes are handled, and how recovery proceeds after each failure type.

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects persistent storage with caching, filesystems, storage devices, transactions, and system reliability. We will trace log sequence numbers (LSN), `pageLSN`, the write-ahead rule, commits, checkpoints, analysis/redo/undo phases, group commit, torn-page protection, and point-in-time recovery.

## 1. The Problem: Data in RAM Is Not Yet Durable

Databases typically keep many data pages in an in-RAM buffer pool. When a transaction updates a record, the engine can modify the page in the buffer pool and mark it dirty. Writing dirty pages down to data files may occur later, scheduled by a background writer or checkpoint mechanism.

For example, a transaction transfers 100 units from account A to account B:

1. Read pages holding balances A and B.
2. Subtract 100 from A in the buffer pool.
3. Add 100 to B in the buffer pool.
4. Record the transaction commit.
5. Return success to the client.
6. Data pages may be written to files at a later time.

If the system loses power after step 5 but before step 6, the client received confirmation yet data files may not reflect the changes. Without a durable log, committed transactions could vanish after restart.

Another issue arises if page A was written to disk while page B was not. After a crash, the state might reflect money deducted from A without being added to B. The database must recover to restore data to a consistent state per transaction rules.

WAL separates two tasks:

- **Writing logs:** recording change descriptions sequentially in a recoverable format.
- **Writing data pages:** flushing modified pages to primary files, which can happen lazily later.

As a result, the system does not need to synchronously write every data page before acknowledging commit. It only needs to ensure the log is durable per the WAL rule.

## 2. What Is Write-Ahead Logging?

**Write-ahead logging** means writing the log before writing the data the log describes. Before a dirty page is written to storage, all log records needed to recover that page's state must be durably written up to at least the corresponding LSN.

Core rule:

> A log record describing a change must be durably persisted before the data page containing that change is durably written.

For transactions requiring durability guarantees, the commit record must also be flushed durably before the database confirms commit success to the client, per the configured durability contract.

WAL enables a database to:

- Append sequentially to the log, often more efficient than scattered writes to data pages.
- Defer data page writes while retaining recoverability.
- Redo committed changes after a crash.
- Undo uncommitted changes if they already reached data files.
- Bound recovery time via checkpoints.

WAL is a protocol governing write ordering and durability, not merely a text log file. Logs are usually binary structures containing headers, record types, transaction IDs, LSNs, checksums, and payloads.

## 3. Common Components

| Component | Role |
|---|---|
| Transaction manager | Tracks transaction states, commit/abort |
| Log manager | Creates records, assigns LSNs, buffers and flushes logs |
| Buffer pool | Holds data pages in RAM |
| Page writer | Writes dirty pages down to data files |
| Checkpoint manager | Creates checkpoints and coordinates page flushing |
| Recovery manager | Analyzes logs and recovers after crashes |
| Storage layer | Executes writes, flushes, and device synchronization |

High-level data flow:

~~~text
Transaction
    |
    v
Update data page in buffer pool -----> Dirty page
    |
    v
Create WAL record
    |
    v
Log buffer -> WAL file -> durable storage
                              |
                              | WAL durable before page flush
                              v
                       Data file page
~~~

The exact ordering between updating the buffer page and creating the log record depends on implementation. What is mandatory is that the corresponding log must be guaranteed durable before the data page is allowed to be written to storage.

## 4. Log Records, LSN, and pageLSN

Each log record describes a recovery event, such as transaction start, page modification, commit/abort, compensation records during undo, checkpoints, or metadata updates.

An **LSN (Log Sequence Number)** is the ordering identifier of a record in the log. LSNs usually increase monotonically as log records are generated, letting the engine determine which record came before or after another. An LSN can be a byte offset, a segment/offset pair, or a logical sequence number; not all databases use the same format.

Example:

~~~text
LSN 100  BEGIN T1
LSN 110  UPDATE T1, page P7, old=A, new=B
LSN 120  UPDATE T1, page P9, old=C, new=D
LSN 130  COMMIT T1
~~~

In many ARIES-style WAL designs, each data page carries a **pageLSN**, recording the LSN of the most recent log record applied to that page. If page P7 has `pageLSN = 110`, the page reflects the change at LSN 110 or a newer state per engine rules.

When recovery redoes a record with LSN \(r\) for page P:

- If P's `pageLSN` is less than \(r\), the change may not yet be reflected on the page and needs redo.
- If P's `pageLSN` is greater than or equal to \(r\), the page already reflects that record or a newer state, so this redo record can be skipped.

This is the general principle. Engines must also handle page identity, generations, checksums, special record types, and storage-format-specific rules. `pageLSN` prevents recovery from blindly reapplying changes multiple times.

## 5. The WAL Rule When Writing Data Pages

Suppose a dirty page has `pageLSN` equal to 500. Before that page is written to the data file, the log manager must ensure the log has been flushed through at least LSN 500.

General sequence:

1. Transaction modifies page in the buffer pool.
2. Engine generates WAL record with LSN 500.
3. Page is marked dirty and `pageLSN` is updated.
4. Page writer wants to flush the page to the data file.
5. Page writer asks the log manager to flush the log through LSN 500.
6. Only after the flush completes may the page writer write the page.

~~~mermaid
sequenceDiagram
    participant T as Transaction
    participant B as Buffer pool
    participant L as Log manager
    participant S as Storage
    T->>B: Modify page P
    T->>L: Create log record LSN 500
    L-->>T: Return LSN 500
    B->>B: Mark dirty, pageLSN=500
    B->>L: Request flush through LSN 500
    L->>S: Write WAL and sync
    S-->>L: WAL durable
    L-->>B: Allow page flush
    B->>S: Write data page P
~~~

If the data page were written before the WAL, a crash could leave new data on disk without the corresponding recovery log. Recovery would lack enough information to bring the database to a consistent state. This is precisely what WAL prevents.

## 6. Commit and Durability

When a transaction commits, the database must ensure the log holds all information needed to recover that transaction. Under standard WAL:

1. Write the transaction's modification log records.
2. Write the commit record.
3. Flush the WAL through the commit record per the configured durability mode.
4. Once the flush succeeds, acknowledge commit to the client.

Data pages do not need to be written to data files before returning commit. If a crash happens immediately after the client receives success, recovery will redo changes from the WAL.

If a crash happens before the commit record is flushed, the database cannot confirm the transaction committed durably. During recovery, the transaction may be treated as uncommitted and undone if its changes had reached data files.

A client may face uncertainty over whether a commit succeeded: the connection drops before receiving a response while the server may have flushed the commit record. This is an **ambiguous commit outcome**. Applications must design safe retries using transaction IDs, idempotency keys, or transaction status queries rather than blindly re-issuing operations.

Some databases allow asynchronous commit modes or reduced flushing to trade durability for lower latency. In that case, the server may report success before the log is secured on durable storage. Power loss can lose recently confirmed transactions even though the database still recovers structural consistency. Always check the durability contract of the active configuration.

WAL supports atomicity and durability, yet exact guarantees depend on configuration, the storage stack, and the failure scope. Consistency also depends on data constraints and transaction logic.

## 7. Flushing Logs vs. Writing to the Page Cache

A successful write call does not necessarily mean data resides on persistent storage media. Data may only have been copied into application buffers, the kernel page cache, a controller cache, or a device cache.

On Unix-like systems:

- `write()` typically confirms only the number of bytes accepted by the kernel.
- `fdatasync()` requests syncing file data and metadata required to retrieve that data.
- `fsync()` requests syncing file data along with necessary file metadata.
- For certain file creation/rename operations, the parent directory must also be synced to ensure filename changes are durable per filesystem contracts.

Exact APIs and semantics vary across operating systems. Databases usually encapsulate flush logic in a storage layer. If a drive or controller reports flush completion before data is genuinely durable, the database cannot compensate for false guarantees from lower layers. Power-loss protection, battery-backed caches, or compliant firmware improve reliability.

## 8. STEAL and FORCE: Two Policies Affecting Recovery

Two design choices commonly describe buffer pool management:

- **STEAL:** the buffer manager may write a dirty page containing uncommitted transaction changes down to data files.
- **NO-STEAL:** pages with uncommitted changes are never written to data files.
- **FORCE:** when a transaction commits, all of its modified pages are forced to data files before acknowledging commit.
- **NO-FORCE:** data pages need not all be flushed at commit time; durable logs suffice for recovery to redo them later.

Many databases choose **STEAL + NO-FORCE** to utilize RAM effectively and keep commits fast. This requires recovery to support both redo and undo:

| Policy | Consequence |
|---|---|
| STEAL | Uncommitted changes may appear in data files; requires UNDO after a crash |
| NO-FORCE | Committed changes may not yet appear in data files; requires REDO after a crash |

Using NO-STEAL can simplify post-crash undo, yet restricts the buffer pool by pinning uncommitted pages in RAM. Using FORCE can slow commits by requiring synchronous writes of many data pages. WAL with redo/undo enables a more flexible design.

## 9. REDO and UNDO

Recovery must answer two questions:

- Which committed changes may not have been written to data files yet? They require **REDO**.
- Which uncommitted changes may already have been written to data files? They require **UNDO**.

REDO reapplies logged changes so the effects of committed transactions appear in the database. In ARIES-style designs, recovery typically redoes required records to reconstruct history up to the crash point, and then undoes uncommitted transactions.

UNDO reverses changes from uncommitted transactions. Logs may store old values, before-images, or sufficient information to generate inverse operations. Some structural records cannot be reversed merely by restoring old values; engines require dedicated record types and algorithms.

Example:

~~~text
T1 BEGIN
T1 UPDATE A: 1000 -> 900
T1 UPDATE B:  500 -> 600
T1 COMMIT

T2 BEGIN
T2 UPDATE C:  200 -> 150
CRASH
~~~

If T1 has a durable commit record, recovery must ensure A=900 and B=600 afterward. Because T2 never committed, its change C=150 must be undone if it had been written to the data page.

## 10. Before-Images, After-Images, and Log Record Types

Logs can store old data (before-image), new data (after-image), or logical/physical operation descriptions. Image choices affect redo/undo capabilities and log size.

| Information Type | Useful For | Example |
|---|---|---|
| Before-image | UNDO | Value prior to update |
| After-image | REDO | New value to rewrite |
| Physical/logical operation | REDO/UNDO per semantics | Byte, slot, record, or logical modification |
| Compensation Log Record (CLR) | Recording completed undo work | Record describing compensating action and next undo position |

A system may use physiological logging: the log describes physical operations within a single page while identifying the page logically. This balances overly verbose physical logging against hard-to-replay logical logging. Not all databases store old/new values in this exact form; record layout is an implementation detail.

## 11. What Is a Checkpoint?

If a database had to read logs from the very beginning of history on every crash, recovery time would grow with total log history. A **checkpoint** creates a recovery point so the engine knows which portion of the log to inspect and what state matters.

A checkpoint may record:

- LSN at checkpoint start or completion.
- List of active transactions.
- List of dirty pages and each page's `recLSN`.
- Metadata required to initiate recovery.
- The oldest log position not yet eligible for reuse.

A checkpoint does not necessarily flush every dirty page immediately. In many engines, checkpoints are fuzzy checkpoints: transactions keep running, pages keep updating, and logs keep growing while checkpointing runs.

Checkpoints differ from backups:

- Checkpoints let recovery start near recent state and bound log processing.
- Backups are copies of data used to restore when data files are lost or corrupted.
- Archived logs/WAL allow replaying changes after a backup, enabling point-in-time recovery.

Checkpoints do not create an independent copy of the database and do not replace backups.

## 12. Fuzzy Checkpoints and the Dirty Page Table

A simple checkpoint could pause writes, flush all dirty pages, and record a single marker. While conceptually simple, this can cause long stalls on large databases.

Fuzzy checkpoints reduce stalls by recording recovery state while the system continues processing transactions. A key ARIES-style structure is the **Dirty Page Table (DPT)**, listing pages that may hold modifications not yet written to data files.

For each dirty page, the DPT can store **recLSN**: the earliest LSN that might need redo for that page. Recovery does not need to redo records earlier than a page's `recLSN` if the on-disk page already reflects them.

| Page | recLSN | Meaning |
|---|---:|---|
| P1 | 120 | Earliest potentially unflushed change starts at LSN 120 |
| P4 | 175 | P4 may need redo starting from LSN 175 |
| P9 | 210 | P9 may need redo starting from LSN 210 |

The starting LSN for redo can be the smallest `recLSN` in the DPT, not necessarily the LSN of the checkpoint record itself.

## 13. Checkpoints Do Not Mean All Transactions Committed

A checkpoint can occur while transactions are still running:

~~~text
LSN 100  BEGIN T1
LSN 110  UPDATE T1, page P1
LSN 120  CHECKPOINT BEGIN
LSN 130  BEGIN T2
LSN 140  UPDATE T2, page P2
LSN 150  CHECKPOINT END (state snapshot)
LSN 160  COMMIT T1
CRASH
~~~

T1 may commit after the checkpoint; T2 may remain uncommitted. Recovery must use transaction and dirty-page state at the checkpoint together with subsequent records to determine needed work. Seeing a checkpoint never implies all prior transactions finished.

Checkpoints shorten log analysis, yet recovery still inspects necessary records after the checkpoint and may need to handle transactions that began before the checkpoint and ended afterward.

## 14. ARIES: Analysis, Redo, and Undo

**ARIES (Algorithms for Recovery and Isolation Exploiting Semantics)** is a well-known recovery algorithm for databases using WAL, STEAL, and NO-FORCE. Many systems use variants or similar principles, though not every database implements original ARIES verbatim.

ARIES describes three main phases:

1. **Analysis:** determines which transactions were active at crash time and which pages may be dirty.
2. **Redo:** replays necessary changes to reconstruct database state up to crash time (repeat history).
3. **Undo:** rolls back uncommitted transactions.

~~~mermaid
flowchart TD
    A["Crash recovery starts"] --> B["Analysis: read checkpoint and log"]
    B --> C["Build Transaction Table and Dirty Page Table"]
    C --> D["Redo: replay needed records"]
    D --> E["Database reconstructs history up to crash"]
    E --> F["Undo: roll back uncommitted transactions"]
    F --> G["Write CLRs and abort/end records"]
    G --> H["Recovery complete, resume service"]
~~~

**Analysis** starts from an appropriate checkpoint and scans forward through the log. It builds the Transaction Table (transaction states and `lastLSN`), the Dirty Page Table (potentially unflushed pages and their `recLSN`), and the LSN bounds needed for redo and undo. Transactions with commit/end records are complete; transactions still active or uncommitted at crash time are loser transactions requiring undo.

**Redo** begins at the earliest required LSN, typically based on the smallest `recLSN` in the DPT. For each redoable record, recovery checks `pageLSN` on the page. If `pageLSN` is less than the record's LSN and the record applies, redo executes; if `pageLSN` is already greater than or equal to the record's LSN, it can be skipped because the page already reflects that change.

Redo may replay changes even from transactions that will later be undone. This is the **repeat history** principle: first faithfully reconstruct the historical state at crash time, then undo loser transactions.

**Undo** walks backward through each loser transaction's log chain to reverse changes. When undoing a record, ARIES writes a **Compensation Log Record (CLR)** describing the compensating action taken. A CLR includes fields such as `undoNextLSN` so recovery knows which record to undo next if another crash occurs.

CLRs are redo-only: if recovery runs again, it replays recorded compensating actions without undoing a CLR itself. This allows recovery to recover cleanly even if recovery crashes repeatedly.

## 15. Why Are Compensation Log Records Needed?

Suppose T2 updated page P at LSN 200 without committing. Recovery begins undoing T2 and reverses that change. If power drops immediately after undoing in memory/disk before recording durable progress, the next recovery pass would not know whether that undo already ran.

CLRs record compensating actions as part of the WAL:

~~~text
LSN 200  UPDATE T2, page P
LSN 250  CLR T2, undo UPDATE P, undoNextLSN=180
CRASH DURING RECOVERY
~~~

When recovery restarts, it redoes the CLR to ensure the compensating action is reflected, then continues undoing from `undoNextLSN`. CLRs let recovery survive multiple crashes without mistakenly re-reversing an already completed compensation.

This is a key insight of modern recovery: not only do application transactions need WAL, recovery operations themselves must also be durably logged.

## 16. A Complete Recovery Walkthrough

Consider the following log and page states:

~~~text
LSN 10  BEGIN T1
LSN 20  UPDATE T1, P1: balance 1000 -> 900
LSN 30  BEGIN T2
LSN 40  UPDATE T2, P2: stock 20 -> 19
LSN 50  COMMIT T1
LSN 60  UPDATE T2, P3: count 5 -> 4
CRASH
~~~

Assume P1 and P2 were flushed, while P3 was not flushed. T1 has a durable commit record; T2 never committed.

Recovery must:

- Retain T1's change on P1 because T1 committed.
- Undo T2's changes on P2 and P3 because T2 did not commit.
- Skip redoing P1/P2 if their on-disk `pageLSN` already reflects the corresponding records; page P2 must still be undone because that change belongs to T2.
- Write CLRs for each undo operation requiring logging.

After recovery:

| Data | Expected State |
|---|---|
| P1.balance | 900 |
| P2.stock | 20 |
| P3.count | 5 |

T1 is preserved; T2 is completely rolled back. The outcome does not depend on which pages happened to flush before the crash, as long as WAL and recovery metadata followed the protocol.

## 17. Group Commit: Amortizing Log Flush Overhead

If every committing transaction required its own synchronous flush, throughput would be capped by storage latency. **Group commit** allows multiple transactions to wait together and share a single log flush.

Example:

1. T1 writes a commit record at LSN 100.
2. T2 writes a commit record at LSN 110.
3. T3 writes a commit record at LSN 120.
4. The log manager flushes WAL through LSN 120.
5. Once the flush finishes, T1, T2, and T3 can all be acknowledged as committed.

The requirement is that flushing through LSN 120 also persists all preceding records in the log order. Group commit increases throughput by batching multiple commits into one synchronous I/O, though it may add a brief delay to gather a batch.

Larger batches increase throughput at the cost of higher commit latency; smaller batches cut wait times at the cost of more flushes. Systems balance batching according to workload, hardware, and latency targets. Group commit does not alter the WAL rule; it optimizes how flushes execute.

## 18. Checkpoints and Log Reuse

WAL is usually divided into segments or sequential files. Old logs can only be recycled or deleted once guaranteed no longer needed for:

- Crash recovery from the current checkpoint.
- Undoing active transactions.
- Replicas or standbys that have not yet received the logs, if replication is active.
- Backups and point-in-time recovery.
- Other consumers reading the log.

Completing a checkpoint does not automatically permit deleting all logs before that checkpoint. Long-running transactions, unflushed dirty pages, replication slots, or backups may pin an older log position.

If logs are retained too long, storage usage can grow rapidly. Common causes include overly long open transactions, checkpoints falling behind write rates, lagging replication consumers, stalled backups/archiving, or slow page writers/storage.

Deleting logs that are still needed can break recovery or replicas. Log retention must be managed by the database via metadata; never manually delete WAL files actively used by the system.

## 19. Torn Pages and Partial Writes

A data page may span multiple sectors or device operations. If a crash strikes mid-write, the page on storage can hold part old data and part new data. This is a **torn page**.

WAL records may suffice to redo logical changes, yet if the underlying page is physically corrupted, the engine needs a way to reconstruct a valid page. Systems may use:

- **Full-page images/full-page writes:** log the complete page image into WAL on its first modification after a checkpoint or per a similar policy.
- **Page checksums:** detect corrupted or partially written pages.
- **Atomic write support:** leverage device/sector atomic write capabilities where available and guaranteed by the storage contract.
- **Doublewrite buffer:** write pages to a safe staging area first, sync, then write to primary locations; on crash, recover from the intact staging copy.

These techniques incur log space or I/O overhead. Details depend on the database, filesystem, page size, and device. WAL does not replace checksums, backups, replication, or hardware error checking. If both a data page and its required log records are corrupted, recovery may lack enough information to restore.

## 20. WAL vs. Filesystem Journaling

Database WAL and filesystem journaling share the concept of logging metadata/changes before applying them to primary locations, yet their scope and goals differ.

| Aspect | Database WAL | Filesystem Journal |
|---|---|---|
| Target | Database transactions, records, and data pages | Filesystem metadata, occasionally file data |
| Goal | Database atomicity, durability, and recovery | Keep filesystem structure consistent after crashes |
| Transactions | Per SQL/database semantics | Per internal filesystem transactions |
| Redo/undo | Recovers committed transactions and undoes uncommitted ones | Depends on journaling mode; usually focused on metadata consistency |
| Scope | Logical database contents | Filesystem structure and metadata |

A database WAL usually sits atop a filesystem, so both layers may employ journaling or caching. This creates multiple buffering and flush layers; databases must use appropriate sync APIs so they do not rely on false assumptions about filesystem write ordering.

A filesystem journal does not replace a database WAL. Conversely, a database WAL does not protect all filesystem metadata.

## 21. WAL in SQLite and PostgreSQL

Popular DBMSs use WAL with differing implementation details.

### SQLite WAL Mode

In WAL mode, SQLite writes changes into a separate WAL file instead of immediately overwriting the main database file. Readers read a consistent snapshot; writers append frames to the WAL. Checkpointing transfers pages from the WAL back into the database file.

Key concepts:

- The WAL file contains a header and frames.
- Each frame holds a page number, commit/snapshot metadata, and page contents.
- Commits are marked via metadata in the transaction's final frame.
- Checkpointing copies required pages from the WAL back to the database file.
- The WAL file may persist after checkpointing and be reused depending on reader/writer state.

Readers holding open older snapshots can prevent checkpointing from transferring all frames back to the database file. This is one reason a WAL file can grow large even under normal application reads and writes.

### PostgreSQL WAL

PostgreSQL writes WAL records describing changes before corresponding data pages are written to data files. Commit records are flushed per durability settings; background writers and checkpointers flush dirty buffers to data files. WAL also underpins crash recovery, streaming replication, and point-in-time recovery.

Key terms:

- WAL segment: file holding a portion of the log stream.
- Checkpoint: recovery point and dirty-buffer sync per policy.
- Archive: copying completed segments to an archive store.
- LSN: position in the WAL stream.
- Replication slot: retains WAL needed by downstream consumers.

Do not apply SQLite frame specifics to PostgreSQL or vice versa. Both use WAL, yet record layouts, checkpoints, concurrency, and file lifecycles differ.

## 22. Backups and Point-in-Time Recovery (PITR)

WAL enables restoring from a backup up to a specific point in time, provided continuous logs exist from the backup through the target point.

A general PITR workflow:

1. Take a consistent base backup of the database.
2. Safely archive WAL segments generated from when the backup started, per database requirements.
3. When recovery is needed, restore the base backup to a new location.
4. Configure the database to replay archived WAL continuously from the backup.
5. Stop replay at the chosen target time, target LSN, or transaction marker.
6. Open the database in the desired recovered state.

~~~mermaid
flowchart LR
    A["Base backup at T0"] --> B["Continuous WAL segments"]
    B --> C["WAL replay"]
    C --> D["Target time / LSN T1"]
    D --> E["Recovered database at T1"]
~~~

PITR cannot recover unarchived or missing logs. A gap in the WAL sequence can prevent replaying past that point. Backups and WAL archives must be verified, stored safely, and periodically restore-tested.

**RPO (Recovery Point Objective)** is the maximum acceptable data loss measured in time. **RTO (Recovery Time Objective)** is the maximum target time to restore service operation. Commit durability, archive frequency, checkpoints, storage speed, log volume, and restore procedures all impact RPO/RTO.

## 23. Crash Scenarios and Expected Outcomes

| Crash Point | Log/Data State | Expected Recovery |
|---|---|---|
| Before any log record | No durable changes recorded | Transaction leaves no changes |
| After update log, before commit | Update records exist without commit | Undo transaction if changes reached pages |
| After commit record, before commit flush | Commit not guaranteed durable | May be treated as uncommitted after crash |
| After durable commit record, before data page flush | WAL has durable commit; page may be stale | Redo to retain committed transaction |
| While writing data page | Page may be new, old, or torn | Use WAL plus page-protection mechanism to recover |
| During checkpoint | Checkpoint may be incomplete | Use prior valid checkpoint and subsequent required logs |
| During undo recovery | Partial undo may have occurred | Use CLRs to redo compensating actions and resume undo |

Crucially, client-visible state and durable state must align with the commit protocol. If a client receives no response, commit outcome may be ambiguous; applications must handle idempotent retries.

## 24. Monitoring WAL and Checkpoints

DBMSs expose statistics or dedicated views for monitoring:

- WAL bytes/segments generated over time.
- Flush and archive rates.
- Requested vs. completed checkpoints and checkpoint duration.
- Dirty pages written during checkpoints.
- WAL retained by replication or backups.
- Checksum, write, or archive errors.
- Duration of last recovery and amount of WAL replayed.

In PostgreSQL, statistics views such as `pg_stat_wal` and `pg_stat_checkpointer` (depending on version) provide insights into WAL and checkpoints. Column names and views vary across versions; consult documentation for the exact major version.

In SQLite, WAL checkpointing can be invoked and observed via appropriate APIs or tools while watching WAL file size. Watch for long-running readers whose snapshots pin needed frames.

Never judge WAL health solely by file size. A large WAL can stem from heavy writes, throttled checkpoints, long-lived readers, or stalled archiving/replication. Combine growth rate, checkpoint progress, lag, and storage capacity.

## 25. Practice: Tracing WAL via a Log Table

Consider these transactions:

~~~text
LSN 10  BEGIN T1
LSN 20  UPDATE T1 P1: X 10 -> 15
LSN 30  BEGIN T2
LSN 40  UPDATE T2 P2: Y 20 -> 25
LSN 50  COMMIT T1
LSN 60  UPDATE T2 P3: Z 30 -> 35
LSN 70  CHECKPOINT
LSN 80  BEGIN T3
LSN 90  UPDATE T3 P4: W 40 -> 45
CRASH
~~~

Assume:

- T1's commit record is durable.
- T2 and T3 did not commit.
- P1 flushed up to `pageLSN` 20.
- P2 flushed up to `pageLSN` 40.
- P3 and P4 did not flush.
- Checkpoint metadata reflects T2 active and associated dirty pages; T3 began after the checkpoint and is discovered when analysis scans forward.

Determine:

1. Which transaction must be preserved?
2. Which transactions must be undone?
3. Which pages need redo consideration?
4. If P2 already has `pageLSN` 40, does recovery need to redo record LSN 40?
5. If a crash occurs while undoing T2, which record helps the next recovery resume properly?

Answer hints:

- T1 committed, so its effects are preserved.
- T2 and T3 did not commit, so they must be undone.
- P1/P2 already reflect their corresponding records per `pageLSN` assumptions; P3/P4 are considered for redo per the DPT and `pageLSN`, though loser transaction changes are ultimately undone.
- Since P2's `pageLSN` equals 40, redoing LSN 40 can be skipped.
- CLRs record compensating actions and `undoNextLSN`, allowing recovery to resume across subsequent crashes.

## 26. Common Design and Operational Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Writing data pages before corresponding WAL is durable | Insufficient log to recover new pages after crash | Enforce WAL rule via `pageLSN` |
| Confirming commit before commit record is durable while claiming full durability | Acknowledged transactions vanish on power loss | Clearly define synchronous/asynchronous commit modes |
| Mistaking checkpoints for backups | No independent copy if data files corrupt | Take base backups and test restores |
| Manually deleting WAL files to free disk space | Can break recovery, archiving, or replication | Rely on database-managed retention/cleanup |
| Ignoring WAL archive gaps | Cannot perform PITR past missing segments | Monitor continuity and verify archives |
| Failing to verify storage flush semantics | Database assumes log is durable while hardware does not guarantee it | Verify filesystem, controller, caches, and power-loss protection |
| Relying on checksums without recovery copies | Detects corrupted pages yet cannot reconstruct data | Combine WAL, full-page protection, backups, and replicas |
| Leaving transactions open too long | Pins old logs, grows WAL retention, blocks checkpoint/vacuum depending on engine | Monitor transaction age and enforce limits |
| Never testing crash recovery | Recovery flaws surface only during real outages | Rehearse crashes and restores in test environments |

## 27. WAL Design and Operations Checklist

- [ ] Do log records have LSNs or stable ordering identifiers?
- [ ] Does every dirty page track metadata sufficient to tell which logs it reflects?
- [ ] Is the WAL flushed before corresponding data pages are written to storage?
- [ ] Are commits acknowledged only per the stated durability contract?
- [ ] Does the storage stack honor flush/barrier commitments accurately?
- [ ] Can recovery redo committed changes and undo uncommitted changes?
- [ ] Are undos logged via CLRs/records to survive crashes during recovery?
- [ ] Do checkpoints record sufficient transaction state and dirty-page metadata?
- [ ] Are old logs recycled only when no recovery/replication/backup consumer needs them?
- [ ] Are mechanisms in place to detect and handle torn pages?
- [ ] Is the WAL archive continuous and actively monitored?
- [ ] Have base backups and PITR been periodically restore-tested?
- [ ] Are group commit and checkpoints tuned for target latency/throughput?
- [ ] Is there a capacity plan for WAL growth, archive lag, and long transactions?

## 28. Connection to Persistent Storage and System Reliability

WAL turns a stream of in-RAM updates into a recoverable change history. LSNs establish log order; `pageLSN` indicates how far a page reflects logs; the WAL rule ensures logs precede data pages; commit flushes mark when transactions become durable under the contract. Checkpoints record recovery state to bound post-crash work.

During a crash, recovery uses checkpoint metadata and logs to analyze transactions/pages, redo necessary changes, and undo uncommitted transactions. CLRs make the undo process itself crash-safe. Group commit amortizes flush costs; full-page images, checksums, or doublewrite buffers address partial page writes; backups and WAL archives extend recoverability to arbitrary points in time.

A durable system requires coordinated behavior across the transaction manager, buffer pool, log manager, kernel, filesystem, controller, and storage device. When assessing durability, ask explicitly **what was acknowledged, which logs are truly durable, which pages flushed, which checkpoints are valid, and which backup/WAL chains remain intact**. Those questions turn WAL theory into an auditable, drill-tested operational discipline.
