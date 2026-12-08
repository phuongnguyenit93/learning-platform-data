# Coordinating Logs, Checkpoints, and Transaction Recovery

## 1. Why do databases need logs and recovery?

A database management system must preserve a consistent state even if a process terminates abruptly, a server loses power, the operating system crashes, or a storage device fails. A transaction may have updated multiple data pages in memory without writing all of those pages to disk before the failure occurs.

If the system simply wrote directly to data pages and hoped every operation completed in the proper order, the database could end up in a partially updated state: one row written while a related row was not, or a transaction reporting success before its data became durable.

Many DBMSs use **Write-Ahead Logging (WAL)** to write change descriptions to a log before writing the corresponding data pages. When a failure occurs, the engine uses the log and checkpoint metadata to determine which changes must be replayed and which must be undone.

Three components work together:

- **Transaction log / WAL:** records changes and transaction states in a recoverable order.
- **Checkpoint:** records a recovery point and ensures part of the required state is flushed to storage, so recovery does not always have to scan the log from the beginning.
- **Crash recovery:** uses checkpoints, logs, and metadata to bring the database to a valid state, preserving committed transactions per durability policy and removing effects of uncommitted transactions.

WAL, checkpoints, and backups serve different roles. WAL restores consistency after crashes; checkpoints shorten recovery scope; backups provide copies for restoring after widespread data loss or corruption.

## 2. Write-Ahead Logging (WAL)

### 2.1. Core idea

WAL applies the rule: **write log records first, write data pages later**. When a transaction modifies a page, the engine creates a log record describing the change. Each log record is assigned a position in the log, commonly called a **Log Sequence Number (LSN)** or an equivalent sequence identifier.

Before a data page containing a modification can be durably written to a data file, the log record describing that change must be durably persisted up to the corresponding position. Thus, if the machine crashes mid-page-write, recovery still holds enough information to reconstruct the correct state.

General rule:

1. A transaction makes changes in the buffer/cache.
2. The engine creates a log record describing the change.
3. The log record is appended to the WAL buffer.
4. When durability must be guaranteed, the log is flushed to storage.
5. Dirty data pages can be written to data files after the required log records are durable.

WAL does not require all data pages to be written immediately when a transaction commits. This is crucial: a durable log allows deferring data page writes while still guaranteeing recoverability.

### 2.2. Write-ahead rule

For a data page with page LSN $L$, the engine must ensure the log is durable at least up to $L$ before that page is durably written to the data file.

This rule can be expressed as:

\[
durable\_log\_position \ge page\_LSN
\]

This is a conceptual expression. Engines may use various structures and flush mechanisms, provided they preserve the equivalent ordering constraint.

If a data page is written before its corresponding log and power fails, the page may contain changes for which the WAL lacks sufficient recovery info. That violates the WAL guarantee.

### 2.3. What does a log record contain?

Depending on the engine and recovery algorithm, a log record may contain:

- Transaction ID.
- LSN or sequence number.
- Page ID, record ID, or modified object.
- Operation type.
- Before/after images, or enough information to reconstruct them.
- Link to the previous log record of the same transaction.
- Commit/abort markers or recovery metadata.

Not every WAL stores the original SQL statement. Many engines log page/record-level details or logical operations. Recovery typically reconstructs storage state from log records rather than simply re-running client SQL statements.

### 2.4. WAL buffer and durable logs

Logs may be batched in a RAM buffer before flushing. A transaction is confirmed successful only when its commit record reaches the durability level promised by the engine/configuration.

Distinguish:

- **Appended:** log record added to the log buffer.
- **Written:** data sent to the file or OS I/O layer.
- **Flushed/durable:** data requested to be persisted durably per OS and storage semantics.
- **Applied:** change reflected in a data page or readable state.

A commit can be durable even though data pages are not yet written to data files, provided the WAL suffices to recover that transaction. Conversely, logs sitting only in RAM can be lost on power loss.

### 2.5. WAL and commit ordering

Suppose T1 updates an account and commits. The engine writes a change log record and a commit record. When commit is confirmed, the log must be durable per system policy.

    Transaction T1
         |
         v
    Create change log record
         |
         v
    Append commit record
         |
         v
    Flush WAL through commit LSN
         |
         v
    Acknowledge COMMIT to client
         |
         v
    Data page may be written later

The diagram depicts a common durability policy. Some systems permit weaker configurations, such as asynchronous commit; clients may receive an ACK before the commit record is flushed, risking loss of recently confirmed transactions on crash.

## 3. Log Sequence Number (LSN)

### 3.1. What is an LSN?

An LSN identifies the position or order of a log record in the WAL. It helps the engine answer:

- Which log record precedes which?
- Up to which change does a page reflect?
- How far has the WAL been flushed?
- Up to which position has a follower or archive received logs?
- Where must recovery begin scanning?

LSNs usually increase monotonically across the log stream, though exact formats may be byte offsets, segment/offset pairs, or other structures.

### 3.2. Page LSN

A data page can store a **page LSN** indicating the last log record applied to that page.

When recovery replays a log record $L$ onto a page:

- If the page LSN is already greater than or equal to $L$, the change may already be reflected and does not need to be redone again.
- If the page LSN is less than $L$, recovery may need to redo the change per the engine's algorithm.

Checking page LSNs makes redo idempotent in appropriate models: replaying the log does not misapply an already reflected operation.

### 3.3. Log positions to distinguish

A system may track:

- **Current/end LSN:** current tip of the log.
- **Written LSN:** position sent to write.
- **Flushed LSN:** position durably flushed.
- **Checkpoint LSN:** checkpoint milestone used during recovery.
- **Replay/apply LSN:** position applied by a replica or engine.

Do not conflate a single "log position" metric for every purpose. For instance, a replica having received logs up to LSN X does not mean logs are flushed or applied up to X.

## 4. Buffer pool and dirty pages

### 4.1. Buffer pool

Databases typically keep active pages in RAM via a **buffer pool** or dedicated page cache. When a transaction reads a page, the engine loads it from storage into the buffer. When a transaction modifies a page, that page becomes a **dirty page** because its RAM contents differ from the version written to the data file.

Dirty pages may be written to storage by a background writer, page cleaner, checkpoint process, or when the buffer needs free frames.

### 4.2. Why not write every page immediately on commit?

Writing pages immediately after every operation generates many small random I/Os, increases write amplification, and slows transactions. WAL allows batching log writes and deferring page writes while maintaining recoverability.

A transaction can commit once its commit record is durable in the WAL even if its dirty pages remain in RAM. On crash, redo replays changes from the WAL.

### 4.3. Dirty page table

Some recovery algorithms maintain metadata on currently dirty pages and the earliest LSN that might require redo per page. In ARIES, this conceptual structure is called the **Dirty Page Table (DPT)**.

The DPT helps recovery determine which log records might need redo. Checkpoints can save or update dirty page info so recovery avoids scanning and processing the entire WAL.

## 5. What is a checkpoint?

### 5.1. Purpose of checkpoints

A **checkpoint** is a recovery milestone recorded in metadata/logs indicating the engine reached a known point in writing and transaction management. It reduces how much log must be analyzed during crash recovery.

Without checkpoints, recovery might have to scan vast amounts of logs back to database initialization or a distant point. Checkpoints provide a sensible starting point closer to current state.

Checkpoints typically coordinate:

- Flushing required logs.
- Writing a portion of dirty pages to data files.
- Recording metadata on active transactions and dirty pages.
- Writing a checkpoint record or updating a checkpoint pointer.
- Enabling determination of which old logs are no longer needed for crash recovery, if unused elsewhere.

### 5.2. A checkpoint is not a backup

A checkpoint is not an independent copy of the entire database. It is insufficient to recover if data files are deleted, storage fails completely, or destructive changes were committed durably.

| Mechanism | Primary goal | Scope |
|---|---|---|
| WAL | Record change history for recovery | Ordered stream of changes |
| Checkpoint | Establish milestone to shorten crash recovery | State and metadata at a milestone |
| Backup | Hold data copy for restoration | Full database or selected dataset |
| Archive log | Retain logs beyond active rotation | Log chain for PITR/replicas/restore |

### 5.3. Checkpoints and consistency

Checkpoints must maintain consistency between logs and pages. An engine cannot simply write a new checkpoint pointer and delete older logs if pages still depend on those logs or recovery metadata is incomplete.

Exact conditions depend on the algorithm. The general rule is never to recycle or delete logs still needed for redo, undo, replica catch-up, or point-in-time recovery.

## 6. Fuzzy checkpoints and consistent checkpoints

### 6.1. Quiescent checkpoints

A conceptually simple checkpoint pauses new transactions or waits for active transactions to finish, flushes required pages, and writes the checkpoint. This yields an easy-to-explain state but can lower throughput or cause pauses.

### 6.2. Fuzzy checkpoints

Many engines use **fuzzy checkpoints** to avoid halting all activity. While a checkpoint runs:

- Transactions can continue starting or committing.
- Pages can still be modified.
- Background writers can continue writing pages.
- The checkpoint records metadata about active transactions and dirty pages at a logical point in time.

Because operations continue concurrently, not all pages are flushed at the same instant. Recovery uses checkpoint metadata and WAL records to handle changes occurring around the checkpoint milestone.

### 6.3. Checkpoint records

A checkpoint record or equivalent metadata may store:

- The checkpoint's LSN.
- Active transactions.
- Transaction states and associated log positions.
- Dirty page table or pages needing redo.
- Flushed log milestones.
- Engine-specific metadata.

In fuzzy checkpoints, a transaction may start before a checkpoint and commit after it. Recovery must recognize that transaction remains relevant rather than treating the checkpoint as a boundary where all transactions finished.

### 6.4. Checkpoints do not necessarily flush every page

Some engines flush enough dirty pages during checkpoints to satisfy recovery policies; others use checkpoints primarily to record metadata and pace background flushing. The term "checkpoint" does not guarantee every dirty page was written at one instant in every DBMS.

Read your engine's exact semantics: whether checkpoints sync data pages to storage or only write a log/metadata marker, whether they can cause I/O spikes, and how far old logs are retained.

## 7. Crash recovery: REDO and UNDO

### 7.1. Why are two directions needed?

At a crash, a database may contain two groups of transactions:

- Transactions that committed, yet some of their data pages were not written to storage. Their changes need **REDO** so committed transactions appear after recovery.
- Transactions that were uncommitted at crash time, yet some of their changes reached data pages. Their changes need **UNDO** so they do not appear as committed data.

This is why many recovery algorithms require both redo and undo. Other engines use different designs, such as copy-on-write or versioned storage, yet still achieve the equivalent outcome: preserving committed state and discarding uncommitted state.

### 7.2. REDO

REDO replays logged changes onto data pages when needed. It handles cases where the commit record was durable but the data page was not flushed before the crash.

Example:

1. T1 updates balance from 1,000 to 900.
2. T1's commit record is flushed.
3. The data page remains in the buffer pool.
4. Machine crashes.
5. On restart, recovery reads the WAL and redoes T1's update.

The state after recovery remains 900, matching the confirmed commit.

### 7.3. UNDO

UNDO reverses changes of uncommitted transactions. If a transaction modified a page and that page was written to the data file before the crash, recovery must restore the pre-change value or perform an equivalent compensation.

Example:

1. T2 updates balance from 500 to 300.
2. T2 has not committed.
3. The dirty page containing 300 gets written to the data file.
4. Machine crashes.
5. Recovery identifies T2 as uncommitted and undoes the change.

The result returns to 500 per the previously committed state.

### 7.4. The commit record is the critical boundary

A transaction is considered committed in the log once its commit record is recorded per engine semantics. Recovery cannot inspect data pages alone to decide whether a transaction committed, because data pages can be flushed before commit or remain unflushed after commit.

Logged transaction state is essential to distinguish REDO from UNDO.

### 7.5. Classifying situations at crash time

| State before crash | Result under durability policy | Recovery work potentially needed |
|---|---|---|
| No commit record | Transaction uncommitted | Undo changes that leaked to data pages or discard uncommitted versions |
| Commit record durable, data page not durable | Transaction committed | Redo to bring changes onto data pages |
| Commit record and data page both durable | Transaction committed | Check page/log; usually no page redo needed if page already reflects newer LSN |
| Client got ACK but commit record not durable | Only possible if policy allows async/relaxed commit or storage breaks guarantees | Transaction may vanish after crash; this is a risk of that configuration |

Conceptual log example:

~~~text
LSN 100  BEGIN T1
LSN 110  UPDATE T1, page 7, balance: 1000 -> 900
LSN 120  COMMIT T1
LSN 130  BEGIN T2
LSN 140  UPDATE T2, page 9, balance: 500 -> 300
          -- crash before COMMIT T2
~~~

T1 is a committed transaction; T2 is an incomplete transaction. Recovery must ensure T1's result is preserved and T2's effect does not appear as committed data. Under ARIES, redo may replay history including T2's change and then undo T2 in the next phase; another engine may organize recovery differently while achieving the equivalent logical state.

## 8. ARIES: a representative recovery model

ARIES (Algorithms for Recovery and Isolation Exploiting Semantics) is a well-known recovery algorithm using WAL, page LSNs, compensation log records, and three phases: Analysis, Redo, and Undo. Not every database implements ARIES verbatim, yet the model explains how an engine recovers.

### 8.1. Analysis phase

Analysis starts from the nearest checkpoint and scans forward through the log to rebuild:

- Which transactions were still active at the crash.
- Which transactions committed or aborted.
- Which dirty pages might need redo.
- The earliest LSN that might need redo (`recLSN`) for each dirty page.

The outputs are the transaction table and dirty page table used by subsequent phases.

### 8.2. Redo phase

Redo begins at the earliest LSN potentially needing redo, typically derived from `recLSN` in the dirty page table.

For each eligible log record, recovery inspects the page LSN and redo conditions. If the page already reflects that change, it is not reapplied. Otherwise, recovery replays the change.

Redo may replay some changes of transactions that will ultimately be undone. This is a key trait of ARIES: repeating history restores page state first before undoing incomplete transactions.

### 8.3. Undo phase

Undo handles remaining loser/incomplete transactions after the crash. The engine follows each transaction's log chain backward to reverse changes.

When undoing a log record, ARIES may write a **Compensation Log Record (CLR)**. A CLR records that an undo action was performed so that if another crash occurs during recovery, the system can resume recovery without wrongly undoing the same change twice.

### 8.4. Three-phase diagram

    Crash detected
          |
          v
       ANALYSIS
    Rebuild transaction table
    Rebuild dirty page table
          |
          v
         REDO
    Repeat history as needed
    Restore page state
          |
          v
         UNDO
    Roll back incomplete transactions
          |
          v
    Database available

This is the ARIES model at a conceptual level. Exact log scanning, `recLSN`, `pageLSN`, CLRs, and transaction handling depend on the implementation.

## 9. How do checkpoints shorten recovery?

Suppose a WAL has LSNs from 1 to 1,000,000. The most recent checkpoint indicates recovery does not need to analyze the entire history starting at LSN 1; recovery can begin from a closer log position and use metadata to identify relevant pages and transactions.

Checkpoints help by:

- Reducing the amount of log to scan.
- Shortening database restart time.
- Allowing old logs to be reclaimed when no longer depended upon.
- Reducing time spent identifying dirty pages and active transactions.

However, checkpointing too frequently can generate heavy I/O and cause workload jitter. Checkpointing too rarely can accumulate large WAL volumes and lengthen recovery.

The goal is balancing checkpoint write load, WAL size, recovery time, and workload latency.

## 10. Group commit and durability

### 10.1. Cost of flushing logs

Flushing logs may require waiting for storage to finish persisting data. If every small transaction forced its own separate flush, throughput could be capped by flush rate and device latency.

### 10.2. Group commit

**Group commit** batches multiple commit records into a single flush. Multiple transactions can be acknowledged once a single flush covers the commit LSN of all those transactions.

Example:

    T1 commit record ----+
    T2 commit record -----+--> WAL buffer
    T3 commit record ----+          |
                                   v
                               One flush
                                    |
                          Durable through LSN X
                                    |
                          ACK T1, T2, T3

Group commit improves throughput while preserving durability if ACKs are sent only after the flush covers the corresponding commit records.

### 10.3. Synchronous and asynchronous commit

Some systems allow configuring whether commit waits for a WAL flush:

- **Synchronous/durable commit:** the client receives success only after the commit record reaches the promised durability level.
- **Asynchronous commit:** the client may receive success before the commit record is flushed; a crash immediately after ACK can lose recently confirmed transactions.

Exact setting names and guarantees depend on the engine. Understand whether flushing uses `fsync`, Force Unit Access (FUA), or equivalent mechanisms and whether storage actually honors them.

## 11. Torn pages, partial writes, and page protection

### 11.1. Torn pages

A database page can be larger than the atomic write unit of a storage device. If power fails mid-page-write, part of the new page and part of the old page can coexist. This is a **torn page** or partial page write.

Regular WAL records may suffice to redo logical changes, but if the base page is structurally corrupted, the engine needs a way to restore a valid page before redoing changes.

### 11.2. Full-page images

Some systems write a full-page image (FPI) or page image into the WAL at certain points, such as the first modification to a page after a checkpoint. If a torn page is detected, recovery restores the page from the image and then continues redoing subsequent changes.

FPIs increase WAL volume, yet enable page recovery after partial writes. Exact mechanisms and timing depend on the engine.

### 11.3. Doublewrite buffer

Some storage engines use a **doublewrite buffer**: writing pages to a safe staging area first, flushing that area, and then writing pages to their final locations. If a crash occurs while writing to the final location, the engine can retrieve the complete page from the doublewrite area.

This is a different torn-page defense than full-page images in the WAL. Not every engine uses doublewrite; some rely on atomic writes, checksums, FPIs, or other storage mechanisms.

### 11.4. Checksums and corruption detection

Page checksums help detect corrupted pages or read mismatches. Checksums do not repair data automatically; WAL images, backups, replicas, or page repair mechanisms are needed to recover.

A system must distinguish page checksum errors, device faults, log corruption, and application logic bugs because each requires a different recovery procedure.

## 12. WAL segments, retention, and archiving

### 12.1. WAL segments

WALs are commonly split into fixed-size or cyclically managed segments/files. When one segment fills, the engine moves to the next. Old segments are recycled or deleted only when no longer needed for recovery or dependent features.

### 12.2. Why can't logs be deleted immediately after a checkpoint?

A segment may still be needed for:

- Crash recovery from a checkpoint.
- Replicas that have not yet received the log.
- Point-in-time recovery (PITR).
- Running backups requiring a consistent log sequence.
- Replication slots or consumers still holding a read position.
- Recovery of other engine-specific transactions/features.

Thus, a checkpoint does not mean all prior WAL segments can be deleted immediately. The system must account for all consumers and retention policies.

### 12.3. WAL archiving

**WAL archiving** copies completed segments to an independent archive storage location. Combining a base backup with a continuous WAL stream lets the system restore to a specific point in time before an incident.

Archiving should be monitored for:

- Archive speed and backlog.
- Upload or checksum failures.
- Capacity and retention.
- Sequence continuity.
- Accessibility during restore.
- Encryption and access permissions.

If a segment is missing or corrupted, PITR capability can halt right before the gap.

## 13. Point-in-Time Recovery (PITR)

### 13.1. Concept

PITR restores a database from a base backup and replays WAL logs up to a specific timestamp or position, rather than recovering only the latest state.

For example, an accidental delete was committed at 14:05. With a prior backup and continuous WAL archiving, you can restore into a separate instance up to 14:04:59 to recover data before the deletion.

### 13.2. General procedure

1. Select a valid base backup prior to the target time.
2. Restore the backup into a separate instance or data directory.
3. Provide the required WAL segments in order.
4. Specify the recovery target: timestamp, transaction/LSN, or marker depending on the engine.
5. Replay logs up to the target.
6. Verify data and integrity.
7. Promote/open the recovered instance per operational procedure.

### 13.3. PITR does not replace backups

WAL archives are useless without a base backup. Conversely, a base backup cannot recover to a post-backup point in time without a continuous WAL chain.

Test restores periodically. An archive job reporting success does not prove the entire log chain and backup can actually be restored.

## 14. Checkpoints and WAL in replication

Replication often uses WAL or an equivalent log stream to ship changes to followers. Positions to monitor may include:

- Log generated by the leader.
- Log sent over the network.
- Log received by the follower.
- Log durably flushed by the follower.
- Log replayed/applied by the follower.

Checkpoints affect retention and recovery start points, but do not imply followers have received or applied logs up to the checkpoint. Replica lag must be measured separately.

A follower disconnected too long may lose required segments due to retention. It may then need a fresh base backup rather than resuming streaming from an old LSN.

WAL archives can also serve PITR and replica bootstrapping, provided retention is long enough and storage is independent.

## 15. Crash recovery scenario

Suppose a database has two transactions:

- T1 updates account A's balance from 1,000 down to 900 and commits durably.
- T2 updates account B's balance from 500 down to 300 without committing.
- Some dirty pages from T1 and T2 were written to the data file.
- The server then loses power.

Upon restart, recovery must:

1. Read the latest checkpoint.
2. Analyze the WAL to identify T1 as committed and T2 as active.
3. Redo necessary changes to ensure T1 is fully reflected.
4. Undo T2's uncommitted changes if they reached durable pages.
5. Finish recovery and open the database for workload.

The final state must preserve A=900 and B=500. Decisions cannot rely solely on disk pages because pages can contain uncommitted changes or miss committed ones.

## 16. Observing and operating WAL, checkpoints, and recovery

### 16.1. WAL metrics

Monitor:

- WAL bytes generated per second.
- Log write/flush latency.
- Flushed LSN and current LSN.
- WAL segment count and disk usage.
- Archive success/failure and archive backlog.
- Replica receive/flush/replay positions.
- Log retention held by backups or replication consumers.

Rapid WAL growth can stem from heavy write workloads, bulk updates, index maintenance, full-page images, or checkpoint policies. Find the root cause rather than endlessly adding disk space.

### 16.2. Checkpoint metrics

Monitor:

- Checkpoints per time interval.
- Checkpoint duration.
- Pages flushed.
- I/O bandwidth and latency during checkpoints.
- Dirty page backlog.
- WAL generated between checkpoints.
- Expected/measured recovery duration on restart.

Too-frequent checkpoints cause I/O spikes; too-infrequent checkpoints lengthen recovery and expand retained WAL volume.

### 16.3. Recovery metrics

Monitor:

- Analysis/redo/undo durations.
- Log records scanned or replayed.
- Transactions rolled back.
- Page checksum/corruption errors.
- Time until the database accepts connections.
- Missing or unreadable WAL segments.

These metrics measure actual RTO rather than relying on theoretical numbers on paper.

### 16.4. Operational alerts

- WAL/archive disk nearing capacity.
- Growing archive backlog or missing segments.
- Abnormally prolonged checkpoints.
- Rising log flush latency.
- Replicas pinning WAL for too long.
- Frequent database restarts or recovery exceeding RTO.
- Page checksum errors or WAL corruption.
- Async commit enabled on workloads requiring strong durability.

## 17. Testing crash recovery

You cannot prove recoverability simply because a database is currently running smoothly. Conduct controlled drills in test environments:

1. Commit a transaction and verify data persists.
2. Start an uncommitted transaction and kill the process abruptly.
3. Generate heavy dirty-page workloads while checkpoints run.
4. Crash after commit record flush but before data page flush.
5. Crash mid-recovery during redo/undo to verify recovery resumes safely.
6. Test WAL archiving and restore to timestamps before and after test edits.
7. Simulate disk full or unavailable archive destinations.
8. Verify checksums and page corruption detection per supported mechanisms.
9. Measure recovery time and compare against RTO/RPO.

Never run crash tests in production without an approved plan, scope, and recovery procedure. Use isolated environments, test snapshots/backups, and verify data outcomes after every scenario.

## 18. Common misconceptions

**"WAL means data pages are written before commit."** No. WAL allows persisting commit records durably before dirty pages are written to data files.

**"Appending a log record makes a transaction durable."** No. The log may still be in RAM or volatile caches. Know which flush milestone precedes commit ACKs.

**"A checkpoint is a backup."** No. Checkpoints only record recovery milestones and coordinate state/logs; they do not replace independent data copies.

**"Checkpoints always flush every dirty page."** No. Fuzzy checkpoints and engine-specific mechanisms may not flush all pages at once.

**"Crash recovery only needs REDO."** Not always. If pages already contain uncommitted transaction changes, recovery needs UNDO or an equivalent mechanism.

**"If a transaction commits, all its pages are in the data files."** No. Commit durability may rely on the WAL while data pages are written later.

**"Old WAL segments can be deleted right after a checkpoint."** No. Replicas, archives, PITR, backups, or other consumers may still need those logs.

**"Checksums repair corrupted pages."** No. Checksums detect corruption; recovery requires WAL images, replicas, backups, or repair mechanisms.

**"Having backups and WAL guarantees restorability."** Only if backups are valid, the WAL chain is continuous, archives are readable, and restore procedures have been tested.

**"After recovery, zero transactions are ever lost."** No. Guarantees depend on commit durability, sync policies, storage hardware, and failure scope. Async commit or storage faults can lose acknowledged transactions under weaker setups.

## 19. Reliability design principles

When operating a WAL-based database:

1. Define the exact durability policy for commits.
2. Enforce the write-ahead ordering rule between logs and data pages.
3. Track LSNs, flush positions, and page states.
4. Choose checkpoint intervals/targets based on workload and RTO.
5. Monitor dirty pages, checkpoint I/O, and WAL growth.
6. Retain WAL long enough for crash recovery, replicas, and PITR.
7. Archive logs to independent storage and monitor continuity.
8. Maintain valid base backups and test restores.
9. Understand the engine's torn-page protection and checksum mechanisms.
10. Practice crash recovery, failovers, and point-in-time restores.
11. Restrict access, encrypt logs/archives, and protect sensitive metadata.
12. Record actual RPO/RTO after every drill.

Reliability does not come from a single parameter. It results from proper write ordering, durable logs, appropriate checkpoints, tested recovery algorithms, and restorable backups.

## 20. Connection to computer system foundations

WAL, checkpoints, and crash recovery connect many system layers:

- **Data representation:** log records encode changes in binary format, LSNs, and transaction metadata.
- **Memory:** buffer pools retain dirty pages; power loss wipes volatile unflushed data.
- **Storage:** write ordering, flushes, `fsync`, atomic writes, and device durability determine reliability.
- **Operating system:** filesystems, page caches, I/O schedulers, and syscalls affect when data reaches media.
- **Concurrency:** transaction states, locks, commit order, redo, and undo govern observable states.
- **Networking and distributed systems:** WAL streaming, archiving, and replica positions govern failover and node recovery.
- **Reliability:** checkpoints, backups, PITR, checksums, RPO, and RTO determine real-world recoverability.

When investigating a database incident, trace the sequence: which log records the transaction created, which LSN reached durability, how far data pages flushed, what the checkpoint recorded, and what recovery redid/undid. This chain of evidence explains why committed data survived, why uncommitted transactions were removed, and why restart time varied with log volume and checkpoints.
