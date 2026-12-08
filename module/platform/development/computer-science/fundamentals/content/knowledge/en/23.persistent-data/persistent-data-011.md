# Logs, Backups, Snapshots, and Restore Verification

A learner just finished a quiz, earned 9/10, and saw **"Results saved."** Moments later, the server loses power. On reboot, is the score still there? What if the database disk fails completely? What if the data is intact yet an administrator accidentally deletes an entire course the next day—can the system rewind to right before the deletion? And if a backup sits in archive storage, does that alone prove the system **can actually restore**?

To answer cleanly, separate four mechanisms often lumped under "saving data":

- **Log:** records events, operations, or changes sequentially to support inspection, replay, or recovery, depending on the log type.
- **Checkpoint:** records a processing/storage milestone limiting how much log history must be scanned on startup or recovery.
- **Snapshot:** captures state at a **defined consistency point**; it may represent a database, filesystem, volume, or application state.
- **Backup:** a managed copy of data maintained to **recover** when the primary copy is corrupted, deleted, overwritten, or unavailable.

These mechanisms cooperate, yet they are **not synonyms**. A database write-ahead log supports crash recovery, a volume snapshot can accelerate backup creation, and a backup may pair with archived logs for **point-in-time recovery (PITR)**. Conversely, if a backup sits on the same failing disk or has never been restore-tested, saying "we have backups" lacks evidence.

In the **Persistent Data** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, we connect bits, files, state logic, algorithms, data structures, operating systems, networks, and databases to practical data protection. This lesson focuses on **engineering models and principles** without assuming a single DBMS, cloud provider, or operating system. The Python/SQL snippets specify their illustrative scope clearly and do not substitute for vendor-guaranteed backup and recovery protocols.

**After this lesson, you can:**

1. Distinguish **crash recovery**, **media/disaster recovery**, and **recovering from logical errors**.
2. Explain **write-ahead logging (WAL)**, commit records, redo/undo, and why write/flush ordering matters.
3. Describe how checkpoints trim recovery work and when **old logs must not be deleted**.
4. Distinguish **crash-consistent** from **application-consistent snapshots**, and **snapshots** from **independent backups**.
5. Compare **full, incremental, and differential** backups, **logical vs. physical** formats, and PITR recovery chains.
6. Set **RPO, RTO**, retention targets, backup schedules, and verifiable restore drills.
7. Analyze risks across replication, corruption, ransomware, credential compromise, encryption, and permissions.
8. Design recovery paths for a learning platform spanning a **DB, submission files, object storage, and queues/workers**.

## 1. Data Durability Is a Conditional Promise

In RAM, a variable vanishes when the process restarts or the host reboots:

~~~python
completed_lessons = 12
completed_lessons += 1
~~~

The value `13` in RAM **carries no survival guarantee across power loss**. Keeping it requires persisting the change through a storage mechanism with an explicit **durability** policy.

### 1.1. Three Levels of "Saved"

~~~text
App sets variable / updates memory
                 |
                 v
Sends bytes to OS / DBMS buffer
                 |
                 v
Storage confirms durable milestone per contract
~~~

These levels are **not equivalent**. A file write call returning after copying bytes into the kernel page cache does not guarantee every byte survived power loss on physical media.

### 1.2. Durability Requires Stating the Fault Model

Different failures demand different defenses:

| Failure | Example | What Protects Against It |
| --- | --- | --- |
| Process crash | App killed while OS keeps running | Transactions, journals, and app recovery |
| OS crash / power loss | Volatile RAM/cache lost | Write ordering, flushes, WAL, power-safe storage |
| Disk / volume failure | Device becomes unreadable | Backups on independent infrastructure, redundancy |
| Accidental delete | Bad `DELETE` predicate | Backups/PITR, least privilege, approvals |
| Buggy mass write | Corrupted bulk update | Clean recovery point **before** the bug, validation |
| Attack / ransomware | Primary encrypted or backups deleted | Immutable/air-gapped copies, separation of duties, audits |
| Regional / site outage | Whole zone/site lost | Cross-domain copies, documented failover runbooks |

A DBMS with WAL cannot save data if **the drive holding both data and WAL is destroyed**. Weekly full backups alone cannot recover **every transaction up to the last minute** without log archiving or replication.

### 1.3. Atomicity, Consistency, and Durability

In ACID:

- **Atomicity:** a transaction applies on an **all-or-nothing** basis within its scope.
- **Consistency:** a transaction moves the DB from one constraint-satisfying state to another, assuming valid app logic and constraints.
- **Isolation:** concurrent transactions observe one another according to the selected isolation guarantees.
- **Durability:** once the DBMS acknowledges commit per contract, changes survive the covered failure classes.

Systems may deliberately choose **weaker durability settings** for throughput. Always read **configuration, DBMS guarantees, and storage hardware behavior** rather than assuming "every `COMMIT` survives all disasters."

### 1.4. The Goal Is Not "Zero Loss Under Any Possible Fantasy"

Sound engineering states:

1. **Failure classes** being addressed.
2. **Maximum acceptable data loss** target.
3. **Target recovery duration**.
4. **Prerequisites** needed to restore cleanly.
5. **Verification evidence** proving the procedure works.

No single log, snapshot, or backup option covers every goal at zero cost.

## 2. Four Concepts: Logs, Checkpoints, Snapshots, and Backups

### 2.1. A Log Is a Meaningful Sequence of Records

A conceptual log:

~~~text
LSN 101: Transaction T7 starts
LSN 102: T7 updates lesson row
LSN 103: T7 COMMIT
LSN 104: Transaction T8 starts
LSN 105: T8 updates score
~~~

Records carry identifiers, operation types, recovery payloads, and references per engine structure. These lines illustrate the **conceptual model**, not every DBMS's physical WAL format.

### 2.2. Checkpoints Trim Recovery Scope

A checkpoint might record:

~~~text
Checkpoint C:
  which state has been flushed to suitable storage?
  which transactions remain active?
  which log range is still needed for redo/undo?
~~~

Checkpointing does not always mean **all dirty pages flushed and all transactions closed**. DBMSs implement varied strategies, including **fuzzy checkpoints**.

### 2.3. A Snapshot Represents Point-in-Time State

Illustrative state at 10:00:

~~~text
Courses: 120
Learners: 800
Submissions: 5200
Progress as-of T
~~~

Snapshots may use physical copies, copy-on-write, block reference metadata, logical exports, or engine-specific formats. **Consistency** must be stated clearly: does the snapshot capture a **valid application/DB state**?

### 2.4. A Backup Means Restorability, Not Just a Copy

A useful backup includes:

- Required payloads and dependency chain.
- Location in a failure domain independent of primary data.
- Metadata specifying timestamp and scope.
- Proper permissions, encryption keys, and retention.
- Executable restore procedure.
- Evidence from **restore tests** and data checks.

A `backup.zip` sitting beside the database **is a file copy**, not yet a reliable recovery plan.

### 2.5. Comparison Table

| Mechanism | Primary Goal | Standalone Copy? | Best-Suited Failures |
| --- | --- | --- | --- |
| WAL / transaction log | Record changes for DB crash recovery | Not by default | Process/OS crashes |
| Checkpoint | Shrink log scan/replay range | Not by default | Faster startup recovery |
| Filesystem/volume snapshot | Capture state at time T | Not by default; may share storage | Quick local rollback/clone within scope |
| Full backup | Self-contained restore base | Can be, depending on placement | Primary data loss |
| Incremental backup | Save deltas since prior checkpoint backup | Chain-dependent | Smaller periodic transfers |
| Archived WAL / binlog | Replay logs atop a base backup | Config-dependent | PITR to target timeline/position |
| Replica | Availability/read scaling via replication | Separate copy, yet logic errors propagate | Node failure, failover |

### 2.6. High-Level Picture

~~~text
                Live Active Data
                       |
                Transaction Log
                       |
              +--------+---------+
              |                  |
         Crash recovery     Log archive
              |                  |
       DB resumes running        v
                            Point-in-time restore
                               ^       |
                               |       |
                      Base backup / snapshot
~~~

This illustrates how mechanisms **cooperate**, not a rigid mandatory pipeline for every architecture.

## 3. Classifying Logs: Not Every Log Can Restore a DB

### 3.1. Transaction / Recovery Logs

DBMSs write **WAL / redo / undo logs** to guarantee transactions and crash recovery. These carry strict **storage semantics**, often in compact binary formats.

### 3.2. Application Logs

~~~text
2026-11-29T09:00:00Z INFO learner=L42 action=submit
2026-11-29T09:00:01Z INFO result=accepted
~~~

Application logs serve **observability and diagnostics**. They omit full payloads, lack atomic ordering, and have no redo/undo contract, so they cannot reliably rebuild a database.

### 3.3. Audit Logs

Audit logs record **who did what, when, from where, under which authority**. They require tamper resistance and access control, yet audit entries rarely contain complete row images for full restoration.

### 3.4. Event Logs / Event Sourcing

In event sourcing, the system persists domain events:

~~~text
EnrollmentCreated
LessonCompleted
SubmissionAccepted
ScorePublished
~~~

With clean schemas, ordering, versioning, and replay semantics, **projections/state** can rebuild from event history. Still, event sourcing **is not a DBMS WAL**, and replaying events blindly can re-trigger emails or payments unless handlers distinguish replay mode cleanly.

### 3.5. Change-Data Capture (CDC)

CDC tails database logs/streams to feed downstream systems. It enables **downstream synchronization**, not a full substitute for **base backups and WAL archives** during disaster rebuilds.

### 3.6. Asking the Right Questions

Whenever someone says "it's logged," ask:

1. **What kind** of log is it?
2. Does it capture **enough data** to reconstruct state?
3. Are **ordering and commit boundaries** defined?
4. Is the log **flushed, replicated, or archived** before acknowledging?
5. Does it survive the failure scenario under study?

## 4. Write-Ahead Logging (WAL): Logging Before Data Pages

**Write-ahead logging** requires that **log records necessary to recover a modification reach sufficient durability before the modified data page itself is written out per DBMS rules**.

### 4.1. Why Ordering Matters

Suppose a page holds:

~~~text
lessons_completed = 12
~~~

Transaction `T` increments it to `13`. If the DB writes the updated data page **before** ensuring required log records are durable and power fails right there, recovery sees the new page **without enough log context** to tell which transaction modified it or whether to keep/undo it.

Under WAL, the DBMS orders steps as:

~~~text
1. Create log record describing the change
2. Ensure required log reaches durability ahead of the data page per rules
3. Allow dirty data pages to flush when appropriate
~~~

This **does not mean** every `UPDATE` forces an isolated `fsync`: DBMSs optimize with **buffering, group commits, and controlled flush policies**.

### 4.2. Log Sequence Numbers (LSN)

Many DBMSs assign an **LSN** indicating logical log position. Data pages often carry a **page LSN** tracking recovery progress against the log.

Conceptual model:

~~~text
LSN 101: BEGIN T1
LSN 102: UPDATE T1, counter 12 -> 13
LSN 103: COMMIT T1
~~~

An LSN is **not a wall-clock timestamp**; it tracks log order/offset. Never compare raw LSNs across distinct DBMSs without a defined mapping.

### 4.3. Two Recovery Passes: REDO and UNDO

- **REDO:** reapply committed updates so durable state reflects all kept changes.
- **UNDO:** reverse updates from uncommitted transactions in architectures permitting uncommitted modifications to reach data pages.

Not all DBMSs use **identical undo logs or algorithms**. Engines built on MVCC, append-only storage, or alternative WAL designs differ—separate **textbook models** from concrete engine internals.

### 4.4. WAL Does Not Mean Writing Every Update Identically Twice

Logs can store **physical records, logical records, physiological records**, or other encodings. "Write-ahead" specifies ordering; record format and overhead vary by implementation.

### 4.5. What WAL Solves vs. What It Does Not

WAL recovers crash consistency **when logs and data files remain intact** per DB guarantees.

WAL alone **does not**:

- Rescue data if the sole drive holding both DB and WAL burns out.
- Rewind to yesterday if old log segments were recycled without backups.
- Undo a valid accidental `DELETE` that committed.
- Pull external emails or payment APIs inside the DB transaction.
- Stop an attacker holding permissions to wipe both DB and WAL.

## 5. Commit, Flush, and Crash Survival Ordering

What a confirmed **COMMIT** guarantees depends on the DBMS contract and **durability settings**. Trace how log records and data pages flush.

### 5.1. Three Observed Milestones

~~~text
Update in memory
        |
        v
WAL record created / buffered
        |
        v
Commit record / flush per DBMS policy
        |
        v
Application receives COMMIT success
~~~

Crashes can occur between any steps. Under strict durability configuration, **confirmed commits must not vanish** from covered crashes; both DBMS and storage hardware must perform required syncs/barriers.

### 5.2. Crash Before COMMIT

If a transaction has not committed, recovery must **leave zero partial results visible** per atomicity, using undo, MVCC visibility, or redo rules.

### 5.3. Crash After COMMIT, Before Data Pages Flush

In standard WAL systems, this is **safe**: durable commit/redo log records contain everything needed to **redo** uncommitted page flushes during recovery.

### 5.4. Application Timeout During COMMIT

Clients can lose connections **while the server is committing**. Without a reply, the transaction might be:

- Uncommitted/aborted.
- Mid-commit/flush.
- Committed with a lost response.

This is the network **unknown outcome** problem: query status using a **stable operation/business ID** rather than guessing DB truth from client exception strings.

### 5.5. Storage Hardware Guarantees

Even OS sync calls depend on **filesystem, drivers, device write caches, power-loss protection, and configuration**. Drives that lie about flushes violate upper-layer durability assumptions.

Never claim "`flush()` is enough" or "calling `fsync()` protects against every hardware failure."

### 5.6. Group Commit

DBMSs batch multiple transactions into a **shared log flush**:

~~~text
T1 COMMIT record --+
T2 COMMIT record --+--> single durable log flush batch
T3 COMMIT record --+
~~~

This amortizes expensive durable writes while introducing trade-offs in **latency, throughput, and ACK timing**. Do not confuse group commit with turning durability off.

## 6. Simulating a Crash and Recovery Schedule

Initial state:

\[
\text{counter} = 10.
\]

`T1` adds 2; `T2` adds 5. Assume an engine with REDO/UNDO recovery.

### 6.1. Illustrative Timeline

| LSN | Event | Related Logical State |
| ---: | --- | --- |
| 100 | Base state / checkpoint | `counter=10` |
| 101 | `BEGIN T1` | `T1` active |
| 102 | `UPDATE T1: 10->12` | `T1` modified counter |
| 103 | `COMMIT T1` | `T1` committed |
| 104 | `BEGIN T2` | `T2` active |
| 105 | `UPDATE T2: 12->17` | `T2` uncommitted |
| -- | **CRASH** | Volatile RAM state lost |

After valid recovery:

\[
\text{counter}_{\text{recovered}} = 12.
\]

`T1` persists; `T2` never committed, so its effect must not remain. Real engines execute record-level redo/undo against physical pages rather than "re-running SQL strings."

### 6.2. If `T2` Committed Before Crash

Suppose the log also captured:

~~~text
LSN 106: COMMIT T2
~~~

and durability requirements were met **before crashing**, then recovery yields:

\[
\text{counter}_{\text{recovered}} = 17.
\]

### 6.3. Never Guess Commit Status from Raw Data Pages Alone

Right before crashing, the on-disk data page could hold:

- Still `10`.
- Already `12` from `T1`.
- Even `17` requiring undo in steal-policy engines.

Raw bytes in data files cannot determine **which transactions committed**; recovery logs and metadata decide authoritative state.

### 6.4. Application Invariants

If one transaction updates both a learner's score and progress total, recovery must never **keep the score commit while discarding the counter update** inside a protected transaction.

Crash recovery covers **atomicity/durability**; your SQL logic and constraints still must stay sound.

## 7. Recovery Algorithms: Analysis, Redo, and Undo

Many recovery engines follow three logical phases. A classic textbook architecture is **ARIES** (analysis, redo, undo), though not every DBMS implements ARIES verbatim.

### 7.1. Analysis: Finding the Starting Point

Recovery determines:

- Which transactions were active at crash time?
- Which pages might have been dirty?
- Where is the newest valid checkpoint?
- Which log slice must be scanned?

Engines track structures like **transaction tables, dirty page tables, and checkpoint records**.

### 7.2. Redo: Replaying History

In **repeating-history redo**, recovery replays logged changes to bring pages up to crash-time state—potentially reapplying even uncommitted updates temporarily before the undo pass removes them.

External clients never observe uncommitted intermediates during recovery; internal phases collaborate strictly to uphold atomicity.

### 7.3. Undo: Rolling Back Unfinished Transactions

Transactions lacking commit records are **rolled back/undone** using stored before-images or **compensation log records** per engine design.

### 7.4. Why Redo Must Be Idempotent

Recovery itself can crash mid-way:

~~~text
Crash #1
    |
    v
Recovery: partial redo
    |
    X Crash #2
    |
    v
Recovery runs again
~~~

Re-running recovery must never **apply the same update twice erroneously**. Tracking page LSNs lets recovery skip log records already reflected on a page instead of re-incrementing a counter on every reboot.

### 7.5. Physical Redo vs. Re-Running Business Handlers

**Redo logs** operate inside the storage engine; they do not re-invoke Python functions, HTTP handlers, or email senders. Duplicate HTTP POSTs after client timeouts are a **separate repetition path** requiring application idempotency.

### 7.6. No Single Algorithm Fits Every DBMS

Engines using immutable B-trees / shadow paging behave differently from update-in-place WAL engines. Production recovery must always follow **vendor-documented DBMS recovery tools**, never textbook scripts poked directly at internal log files.

## 8. Checkpoints: Bounding Recovery Work

If logs grow indefinitely, recovery cannot rescan every record since day one. **Checkpoints** establish milestones bounding how much log history startup recovery must inspect.

### 8.1. A Simple Milestone

~~~text
LSN  100 ... 200 ... 300 ... 400 ... 500
              ^                 ^
         checkpoint C         crash
~~~

Recovery can start near checkpoint `C` instead of LSN `100`, **where engine metadata permits**.

### 8.2. Checkpointing Does Not Mean All Transactions Stopped

With **fuzzy checkpoints**, at checkpoint time:

- Active transactions may still be running.
- Some pages may remain dirty in buffers.
- Older log records prior to the checkpoint LSN may still be required.

Checkpoints record **active transaction tables** and dirty page state, so never blindly prune everything older than a checkpoint LSN.

### 8.3. Checkpoints Are Not Snapshots

Two distinct concepts:

- **DBMS checkpoint:** internal optimization bounding dirty pages and recovery logs.
- **Database snapshot:** queryable/cloneable/backup point-in-time representation per API.

Checkpoints do not produce standalone backups; storage snapshots alone may lack **application coordination** needed for consistent recovery.

### 8.4. Checkpoint Frequency Trade-Offs

Infrequent checkpoints lengthen crash recovery. Overly aggressive checkpoints raise:

- Disk flush I/O.
- Lock/latch contention.
- Workload tail latency.
- Storage wear and bandwidth usage.

Balance **runtime overhead, log retention size, and target recovery time** against your real workload.

### 8.5. Log Truncation Must Honor All Dependents

DBMSs may pin older logs for:

- Recovery from the last checkpoint.
- Long-running active transactions.
- Replication slots/consumers.
- Change-data-capture streams.
- Backups and PITR archives.

Manually deleting logs simply because "a checkpoint ran" can destroy **replication and PITR chains**.

### 8.6. Checkpoints in Stream Processing

Stream engines also use "checkpoint" for **operator state plus input offsets**. While related, storage checkpoints differ; persisting state without aligned offsets/output boundaries still risks **dropped or duplicated events** on replay.

## 9. Log Archiving and Recovery Dependency Chains

DBMSs recycle active log files once local crash recovery no longer needs them. Rewinding **far into the past** or rebuilding on a fresh host requires **archiving log segments beyond active rotation**.

### 9.1. Active Logs vs. Archived Logs

~~~text
Active WAL / transaction log
       |
       | archive completed / eligible segments
       v
Archived WAL / log segments
       |
       +-- combine with base backup
             to restore along timeline/position
~~~

Archives must remain **contiguous**, accessible, and paired with integrity metadata.

### 9.2. Having Many Log Files Still Requires Contiguity

Example:

~~~text
Base backup at LSN 100
Archived segments: 101-200, 201-300, 401-500
~~~

Segment **301–400 is missing**. You cannot validly replay sequentially from base to LSN 450 across a broken chain without another authoritative source.

### 9.3. Timelines and Leader Changes

After failovers or PITR restores, DBMSs often branch into new **timelines** of WAL history. Segments with similar names from different timelines do not form a valid contiguous sequence.

Recovery plans must preserve **lineage/timeline metadata**, not dump files by date and concatenate arbitrarily.

### 9.4. Log Retention Depends on RPO and PITR Window

Supporting PITR to any second over the past 7 days requires keeping **compatible base backups plus all archived logs spanning that window**.

"Keeping 7 days of logs" without a **preceding base backup** and chain metadata fails; likewise, a 7-day-old full backup without archived logs cannot recover recent commits.

### 9.5. Monitoring the Archiver

Watch:

- Timestamp of last successfully archived segment.
- Queued segments or upload failures.
- Missing gaps or corrupt segments.
- Abnormal active WAL directory growth.
- Whether retention prematurely deletes logs needed by backups/replicas.
- Whether restore drills actually consume those archived segments.

A nightly backup saying "success" while **log archiving broke 2 days ago** silently breaks PITR.

## 10. OS Buffers, `flush`, `sync`, and Atomic File Replacement

Understanding OS storage interfaces prevents naive durability claims. These are **principles**, not substitutes for testing storage hardware on target platforms.

### 10.1. `write` and the Page Cache

Writing in Python:

~~~python
with open("progress.txt", "w", encoding="utf-8") as f:
    f.write("L42=complete\n")
~~~

moves bytes through runtime buffers into OS caches. Closing the file flushes user-space buffers to the OS, **not guaranteeing survival across power loss** for data or new directory metadata.

### 10.2. `flush` and `fsync` Are Different

In Python:

~~~python
import os

with open("progress.txt", "w", encoding="utf-8") as f:
    f.write("L42=complete\n")
    f.flush()                  # Push Python buffer to OS.
    os.fsync(f.fileno())       # Request OS sync per contract.
~~~

`flush` empties Python's file object buffer. `os.fsync` requests the OS to flush file data/metadata to storage per OS contract; true durability still depends on filesystem, drivers, devices, and write-cache settings.

This **does not create a multi-file or multi-table transaction**.

### 10.3. Overwriting In-Place Can Leave Partial Files

Opening an existing file with `"w"` truncates it before writing new bytes. Crashing mid-write can leave an **empty or torn file**.

### 10.4. Write Temporary File Then Replace

A standard pattern:

~~~text
write new content -> temporary file on same filesystem
flush/sync temporary file
atomic replace/rename per filesystem guarantee
sync directory metadata if platform requires and supports
~~~

Readers observe **either old content or new content**, never half-written bytes on supporting filesystems. Still, **atomic visibility of rename** and **durability across power loss** are distinct properties.

### 10.5. Limited Single-File Python Example

~~~python
import os
import tempfile
from pathlib import Path


def atomic_replace_text(path: Path, text: str) -> None:
    """Illustrates replacing one file; not a DB transaction."""
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)

    temp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=parent,
            prefix=".new-",
            delete=False,
        ) as tmp:
            temp_path = tmp.name
            tmp.write(text)
            tmp.flush()
            os.fsync(tmp.fileno())

        os.replace(temp_path, path)
        temp_path = None
    finally:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass
~~~

This uses `os.replace` on a single file within the same filesystem. **It does not perform directory `fsync`**, so it is not the strongest power-loss-safe template across all filesystems. Directory metadata sync rules and replacement guarantees differ across operating systems and network shares; verify platform guarantees explicitly.

### 10.6. Atomic Replacement Is Not a Multi-File Snapshot

Replacing `users.json` and then `scores.json` still leaves a **window with one new file and one old file**. Multi-file atomicity needs manifests, versions, or storage-level transactions.

### 10.7. Crash Consistency Must Be Tested

Validate behaviors across:

- Torn writes mid-record.
- Crash between data sync and rename.
- Crash after rename before directory sync.
- Storage I/O errors.
- Repeated crashes during recovery restarts.

Never inspect code once and assume "there's an `fsync`, so every edge case works."

## 11. Snapshots: Multiple Consistency Meanings

A **snapshot** exposes data as of a point in time under system-specific guarantees. It applies to:

- Volume/block snapshots.
- Filesystem snapshots.
- Database snapshots / consistent reads.
- VM snapshots.
- Application, search-index, or stream-processor snapshots.

### 11.1. Snapshots Carry Different Consistency Guarantees

Distinguish:

- **Crash-consistent snapshot:** equivalent to storage state **at the instant of sudden power cut** within snapshot guarantees. Databases may still need WAL crash recovery on startup.
- **Application-consistent snapshot:** coordinated with applications/DBs (e.g., quiesce/flush/freeze at clean boundaries) so datasets recover cleanly per contract.
- **Transactionally consistent snapshot:** inside a DBMS, captures committed state under guaranteed transaction/MVCC rules.

Concepts can overlap; **never assume raw volume snapshots are automatically application-consistent**.

### 11.2. DB Snapshots vs. Raw Disk Snapshots

A DB can serve a **consistent snapshot** for queries or backups while staying online for writes. A storage volume snapshot freezes **block devices** below, unaware of multi-page in-flight DB transactions unless coordinated.

DBMSs often support storage-snapshot backup hooks; always follow the **official coordination protocol**.

### 11.3. Two-File Skewed Snapshot Example

Suppose an app stores:

~~~text
orders.json         contains order #42
payments.json       contains payment for order #42
~~~

Snapshotting the first file at \(t_1\) and the second at \(t_2\) while writes proceed can yield a backup holding **an order without its payment**, or vice versa. Each file being individually intact does not guarantee a **consistent multi-file snapshot**.

### 11.4. Cross-Volume Consistency

If DB data files sit on volume A and WAL sits on volume B, snapshotting A and B at **unaligned times** can yield an unrecoverable backup. Use **consistency groups / coordinated snapshot hooks** or DBMS-native backup tools.

### 11.5. Snapshots Are Tools, Not Full Recovery Plans

Even an application-consistent snapshot stored inside the **same storage array** perishes if the array dies or an admin deletes it. Disaster recovery still demands **copying protected backups to an independent failure domain** and restore-testing them.

## 12. Copy-on-Write, Redirect-on-Write, and Snapshot Costs

Snapshots create quickly because they skip copying every block upfront, often via **copy-on-write (CoW)** or **redirect-on-write**.

### 12.1. Conceptual Copy-on-Write

~~~text
Before snapshot:
  Live volume -> Blocks A, B, C

Create snapshot S:
  S -> A, B, C  (logical references to original blocks)

Write new block B:
  Live volume -> A, B_new, C
  Snapshot S  -> A, B_old, C
~~~

The system preserves **old blocks** for `S` while live traffic sees modified blocks. Real implementations organize blocks and metadata differently.

### 12.2. Snapshot Creation Time

Creating a metadata snapshot in milliseconds does not mean:

- Bytes were transferred to an independent device.
- Storage overhead is zero.
- Heavy write churn remains free.
- Restoring will finish as fast as creating the snapshot.

### 12.3. Snapshot Size Grows with Churn

As live blocks mutate, old versions must be retained. Space consumption grows with **write churn, block granularity, and retention duration**.

Running out of array space from lingering snapshots can halt production writes. Monitor **snapshot growth** and enforce retention limits.

### 12.4. Snapshot Chains and Dependencies

Parent-child snapshot chains may require merging blocks on deletion, and restores traverse a **dependency metadata graph** rather than reading one isolated file.

Never delete underlying snapshot files manually assuming snapshots are "just aliases."

### 12.5. Snapshots vs. Time-to-Restore

Local snapshots accelerate rollbacks inside the same array; when the **entire array fails**, restore speed depends on off-array copies, network throughput, size, and log replay. **Snapshot creation time is not RTO.**

## 13. Application-Boundary Consistent Snapshots

Restoring a whole application requires defining **which data stores are covered and what milestone ties them together**.

### 13.1. Applications Span Diverse Storage Systems

~~~text
Learning platform
  |
  +-- Relational DB: learners, courses, scores
  |
  +-- Object storage: submission files
  |
  +-- Queue: grading jobs
  |
  +-- Search index: search projection
  |
  +-- Cache: sessions or derived state
~~~

A DB snapshot **does not back up object storage**, freeze queues, or capture cache contents.

### 13.2. Authoritative Sources vs. Rebuildable Projections

Classify components:

| Component | Rebuildable? | Backup Consideration |
| --- | --- | --- |
| Committed scores in DB | Usually non-derivable | Mandatory backup/PITR per targets |
| Original submission files | Primary user input assets | Backups, versioning, checksum checks |
| Search index built from DB | Rebuildable if DB intact | Rebuild time impacts RTO |
| Query cache from DB | Usually rebuildable | Requires invalidation/warm-up plan |
| Pending queue jobs | Depends on durable design & replay | Outbox, recovery, ACKs, deduplication |
| App config and secrets | Not always derivable | Encrypted config backups & key recovery |

### 13.3. Quiescing

**Quiescing** brings a system to a clean boundary for snapshotting:

- Pause targeted writes per rules.
- Let active transactions reach clean boundaries.
- Flush required buffers and logs.
- Capture the snapshot boundary.
- Resume normal traffic.

Full downtime is unnecessary when DBMSs support online consistent backups. What matters is following a **formal protocol**, not "stopping services briefly and copying random folders."

### 13.4. Keeping References Valid Between DB and Object Storage

Suppose a DB snapshot contains:

~~~text
submission A-317 -> object key submissions/A-317.bin
~~~

If the object was later overwritten or deleted without object versioning/backups, restoring the DB leaves **dangling references to missing or altered files**.

Protect **matching object versions** or retain referenced objects until all dependent backups expire.

### 13.5. Queues and Commit State

A job flow spans:

1. Enqueue job.
2. Worker picks up job.
3. Worker commits result to DB.
4. Worker ACKs queue.

Snapshotting the DB and queue at unaligned times produces **missed or duplicate jobs**. Rely on **durable outboxes, operation IDs, and idempotent workers** for safe replay.

### 13.6. A Valid DB Snapshot Does Not Mean Ready for Traffic

Post-restore steps often include:

- WAL replay recovery.
- Connection pool initialization.
- Search index rebuilding.
- Re-scanning overdue `PENDING` jobs.
- Verifying object references.
- Cache invalidation/warming.

Mark services **READY** for live requests only after all verification checks pass.

## 14. Full, Incremental, and Differential Backups

Three classic strategies differ in **how much data each run copies** and **what chain restoring requires**.

### 14.1. Full Backups

A **full backup** captures a complete baseline able to restore its defined scope per contract.

~~~text
Sunday: FULL F0
    |
    +-- contains entire backup scope as of F0
~~~

Advantages:

- Clear, self-contained **restore baseline**.
- Shorter dependency chain.

Trade-offs:

- Reads, transfers, and stores the most data.
- Can generate heavy I/O load.

Always define **scope**: a "full DB backup" excludes object storage, configs, and encryption keys unless explicitly included.

### 14.2. Incremental Backups

An **incremental backup** stores changes since the **most recent prior backup** (full or incremental).

~~~text
Day 0: F0 full
Day 1: I1 changes since F0
Day 2: I2 changes since I1
Day 3: I3 changes since I2
~~~

Restoring Day 3 in a simple chain requires:

\[
F_0 + I_1 + I_2 + I_3.
\]

Advantage: smaller transfers and faster backups when daily churn is low.

Trade-off: restores depend on **every link in the chain**; one missing or corrupted increment breaks later points.

### 14.3. Differential Backups

A **differential backup** stores all changes since the **last full baseline**:

~~~text
Day 0: F0 full
Day 1: D1 changes since F0
Day 2: D2 changes since F0
Day 3: D3 changes since F0
~~~

Restoring Day 3 requires:

\[
F_0 + D_3.
\]

Differentials grow larger as days pass since `F0`, in exchange for shorter restore chains than pure incrementals.

### 14.4. Comparison Table

| Criterion | Full | Incremental | Differential |
| --- | --- | --- | --- |
| Data per run | Whole scope | Changes since previous backup | Changes since base full |
| Backup load | Typically highest | Typically smallest on low churn | Grows over days |
| Simple restore dependencies | One full backup | Full + every intermediate increment | Full + latest differential |
| Chain-break risk | Fewest links | Long chains sensitive to missing links | Depends on full + single diff |
| Best suited for | Clean baselines | Minimizing copy overhead | Trading backup size for faster restore |

### 14.5. Incremental Has Multiple Modern Implementations

Modern backup tools use:

- Changed-block tracking.
- File-level deltas.
- Synthetic fulls.
- Incremental-forever deduplicated streams.
- Content-addressed chunk stores.

These can **assemble logical fulls from shared chunks** without shipping full images repeatedly. The table above is a **conceptual model**—check your specific tool's mechanics.

### 14.6. Retention Must Never Break Dependency Chains

If you retain `I3` yet purge `I1` or `I2` in a dependent chain, `I3` becomes **unrestorable**. Pruning policies must traverse the **dependency graph**, never blindly deleting files older than \(N\) days.

### 14.7. Repeated Backup Jobs Reporting "Success" Do Not Prove Restorability

A job status saying "COMPLETED" confirms **the job exited cleanly per tool criteria**, not that:

- Every critical table/file was covered.
- Chains remain unbroken.
- Files are free of corruption.
- Decryption keys still exist.
- Restore meets RTO.

Only **actual restore testing** tests those assumptions.

## 15. Logical vs. Physical Backups

These differ in the **abstraction level captured**.

### 15.1. Logical Backups

A logical backup exports **schemas, rows, logical objects, or DDL/DML statements**:

~~~sql
CREATE TABLE lessons (
    lesson_id VARCHAR(100) PRIMARY KEY,
    title VARCHAR(255) NOT NULL
);

INSERT INTO lessons (lesson_id, title)
VALUES ('CS-101-01', 'Algorithmic thinking');
~~~

This shows **only an excerpt of a logical dump**; real dumps must cover grants, indexes, triggers, functions, metadata, sequences, large objects, collations, and more.

Possible advantages:

- Selective table/subset migration.
- Human-inspectable logical diffing.
- Compatible cross-version upgrades where supported.

Trade-offs:

- Slow export/import on large datasets.
- Does not preserve physical storage layout identically.
- Requires transactionally consistent snapshots while dumping active DBs.

### 15.2. Physical Backups

Physical backups copy **DBMS storage structures** (data files, blocks/pages, and required control files) via supported protocols.

Possible advantages:

- Fast restores for multi-terabyte DBs.
- Preserves physical indexes and internal structures.
- Pairs directly with WAL/archive replay for PITR.

Trade-offs:

- Tightly coupled to DBMS version, binary format, and OS architecture.
- Cannot safely copy live files without official hot-backup APIs/protocols.

### 15.3. Portability Differences

A physical backup from version A or CPU architecture X rarely drops directly onto version B or architecture Y. Conversely, logical dumps do not transfer seamlessly across different SQL vendors because **types, collations, extensions, constraints, and syntax** vary.

### 15.4. Online vs. Offline Backups

- **Offline / cold backup:** taken while the DB is cleanly stopped; easy to reason about, at the cost of downtime.
- **Online / hot backup:** taken while serving live traffic, relying on snapshots/MVCC/WAL coordination.

Online backups typically require **retaining logs generated between backup start and completion** so recovery produces a consistent point. Never copy raw files off a running DB without DBMS-sanctioned hot-backup protocols.

### 15.5. Include Schemas and Environment Context

Restoring a runnable service requires:

- Schemas and migration history.
- Encodings and collations.
- Extensions and stored procedures.
- Roles, users, and grants.
- Compatible DBMS/app software versions.
- Retention/PITR settings.
- Encryption keys and secrets.

**Backing up table rows alone** rarely suffices to **boot the application**.

## 16. Metadata, Manifests, and Integrity Verification

Backups need verifiable **manifests and metadata**, not merely filenames.

### 16.1. Useful Metadata Fields

~~~yaml
backup_id: backup-2026-11-29-0100
type: full
source: learning-db
created_at_utc: 2026-11-29T01:00:00Z
consistency: db-consistent
tool_version: example-version
base_backup_id: null
log_start_position: "example-LSN-100"
log_end_position: "example-LSN-500"
encryption_key_reference: "key-ref-not-secret"
integrity_manifest: "manifest-hash-reference"
~~~

This is an **illustrative manifest**, not a vendor standard. Never store **raw secret keys** inside shared manifests.

### 16.2. What Does a Checksum Prove?

Compute SHA-256 for a file:

\[
h = \operatorname{SHA256}(\text{file bytes}).
\]

After downloading/copying, check:

\[
\operatorname{SHA256}(\text{restored file}) \stackrel{?}{=} h.
\]

A match gives strong evidence of **byte-level integrity relative to `h`**, assuming proper hashing and hash storage.

Checksums **do not prove**:

- The original data was semantically valid.
- The backup captured a consistent transaction boundary.
- An attacker with write access didn't swap both file and hash.
- Decryption keys remain available.

### 16.3. Hashes Require Trusted Provenance

If an attacker modifies both a backup archive and its sidecar `.sha256` file, the forged hash still matches. Defending against active tampering requires **signed manifests / keyed MACs**, strict IAM separation, and immutable storage.

### 16.4. Python Example Checking Copy Checksums

~~~python
import hashlib
from pathlib import Path


def sha256_file(path: Path, chunk_bytes: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            part = stream.read(chunk_bytes)
            if not part:
                break
            digest.update(part)
    return digest.hexdigest()


def copy_matches_expected(path: Path, expected_sha256: str) -> bool:
    return sha256_file(path) == expected_sha256.lower()
~~~

Streaming in chunks avoids loading entire archives into RAM. It **neither creates backups, signs manifests, nor proves DB restorability**. In production, verify manifest signatures and format rules before trusting expected hashes.

### 16.5. Structural Checks vs. Semantic Checks

Beyond byte checksums, restore drills must confirm:

- DB engine starts cleanly without recovery errors.
- Expected tables, schemas, indexes, and constraints exist.
- Foreign keys and object-storage references resolve cleanly.
- Row counts and business invariants reconcile.
- Critical read queries and API smoke flows pass.

**Passing a hash check** checks bytes; **passing business validation** confirms usable meaning.

### 16.6. Record Provenance and Environment Scope

Without knowing **which environment, tenant, and timeline** produced a backup, operators risk restoring staging over production or crossing tenants. Keep crisp provenance metadata while omitting unnecessary secrets.

## 17. Point-in-Time Recovery (PITR): Rewinding Logical Mistakes

Suppose at 15:20 a bad query deletes 10,000 submissions and **COMMITs**. The DB faithfully executed valid SQL, so crash recovery **preserves the committed deletion**. Recovering pre-15:20 state requires **PITR or versioned history**.

### 17.1. Components of PITR

A typical setup needs:

1. A **consistent base backup** taken prior to the incident.
2. A **continuous archived log chain** on the matching timeline from the base backup past the target point.
3. Recovery tooling matching that format.
4. A precise stop target (**timestamp / LSN / restore marker**) supported by the DBMS.
5. Verification against the recovered instance.

### 17.2. Timeline

~~~text
10:00              15:19:59          15:20        16:00
 |--------------------|------------------|-----------|
 Base backup         Safe target        Bad DELETE   Detected
 |<----- archived logs to replay ----->|
~~~

Restoring from the 10:00 base and replaying logs **up to right before the bad `DELETE`** produces a clean pre-incident state.

### 17.3. Timestamp Boundary Risks

Targeting "15:20:00" when good and bad transactions committed within milliseconds exposes ambiguities from clocks, timezones, and inclusive/exclusive cutoff rules.

Whenever possible, stop at a **transaction ID, LSN, or named restore point**, and always **inspect the recovered DB in an isolated environment** before cutover.

### 17.4. Never Blindly Overwrite Production In-Place

A safer incident flow:

~~~text
Detect accidental deletion
   |
   v
Halt further harmful writes if needed per incident plan
   |
   v
Preserve current DB evidence / logs / backups
   |
   v
PITR restore into an isolated side instance
   |
   v
Diff and extract lost rows safely
   |
   v
Apply controlled merge or cutover
~~~

Overwriting live production immediately **destroys legitimate commits made after the incident**. Prefer controlled **data extraction, merging, or planned cutover**.

### 17.5. PITR Does Not Rewind External Systems

If apps sent emails or charged payment gateways between 10:00 and 15:20, rewinding the DB does not **unsend emails or refund cards**. Reconcile external side effects explicitly.

### 17.6. Valid Writes Created After the Incident Point

If the bad `DELETE` hit at 15:20 and 500 valid submissions arrived before discovery at 16:00, rolling the entire live DB back to 15:19 forfeits those 500 valid submissions. Restoring into a **side recovery DB** lets you salvage the deleted 2,000 rows without erasing the 500 newer ones.

### 17.7. PITR Must Actually Be Tested

Do not merely check that `archive/` contains files. Drill:

- Restoring the base backup.
- Replaying archived WAL to a target.
- Verifying a row present before the target exists.
- Verifying a mutation after the target is absent.
- Checking neighboring valid transactions.

## 18. RPO and RTO: Two Distinct Metrics

**Recovery Point Objective (RPO):** the maximum acceptable amount of data loss measured in **time** across defined failure scenarios.

**Recovery Time Objective (RTO):** the target maximum elapsed time to **restore defined services/capabilities** after an incident.

### 18.1. RPO Example

Suppose you run one full backup daily at 00:00 with no WAL archiving or newer copies. If storage fails at 23:50, data loss can approach **23 hours and 50 minutes**, assuming the midnight backup restores cleanly.

Daily backups alone **cannot meet a 5-minute RPO**.

### 18.2. RTO Example

Restoring a 2 TB DB might take:

~~~text
Detection and decision                20 min
Clean infrastructure provisioning     40 min
Downloading backup data               80 min
Log replay and recovery               30 min
Application verification              30 min
Cutover / traffic routing             20 min
--------------------------------------------
Illustrative total                   220 min
~~~

Numbers are **hypothetical**. Overlapping parallel steps alters the critical path compared to simple addition. True RTO covers **detection, provisioning, restore, validation, and cutover**, not file-copy time alone.

### 18.3. RPO and RTO Are Targets, Not Automatic Measurements

- **Target RPO:** lose at most 15 minutes of data.
- **Target RTO:** restore critical service within 2 hours.
- **Measured RPO:** gap between durable recovered point and incident timestamp.
- **Measured RTO:** elapsed duration from incident start until service acceptance checks pass.

Writing "RTO 2 hours" in a doc does not magically achieve it when drills take 6 hours.

### 18.4. Zero-RPO Has Real Cost and Scope

**Zero data loss** requires strict synchronous durability/quorum mechanisms within a specified fault model, trading off higher write latency or reduced availability under partitions.

Achieving RPO = 0 for single-node crashes never guarantees survival under **arbitrary multi-region destruction, attacks, or logic bugs**.

### 18.5. Simple Formula for Periodic Backups

With full backups every \(\Delta\) hours completing cleanly and no log archives, worst-case loss approximates:

\[
\text{RPO}_{\text{worst}} \approx \Delta + \text{backup completion/publication delay}.
\]

Never treat this formula as a guarantee if backups fail, overlap, or miss schedules.

### 18.6. Tiering by Data Criticality

| Data / Function Tier | Typical RPO / RTO Considerations |
| --- | --- |
| Exam scores / critical transactions | Minimal loss; strict restore and reconciliation |
| Published lesson content | Often re-deployable from Git/source artifacts |
| Search indexes | Rebuildable; rebuild duration affects RTO |
| Telemetry / metrics | Small gaps often tolerable per contract |
| DB-derived caches | RPO secondary (rebuildable); cold caches affect post-restore RTO latency |

Do not force uniform RPO/RTO across every tier; match business criticality and fault scenarios.

## 19. Replication, HA, and Backups Serve Different Goals

**Replication** copies changes to standby nodes to improve **availability, read scaling, or node failover**. Yet replication dutifully ships **validly committed human mistakes** too.

### 19.1. Accidental Deletions Propagate to Replicas

~~~text
Primary:
  DELETE FROM submissions;
  COMMIT;
      |
      | replication
      v
Replica:
  Rows deleted immediately following committed change
~~~

A faithful replica **replicates human errors automatically**. Replicas never replace independent **historical backups / PITR**.

### 19.2. Synchronous vs. Asynchronous Replication

- **Synchronous replication:** primary awaits peer/quorum confirmation per contract; guarantees depend on quorum rules, disk sync, and failover handling.
- **Asynchronous replication:** primary ACKs clients before replicas catch up; sudden failover can lose unshipped tail commits.

Never assume "synchronous" guarantees **absolute RPO = 0 under every fault** without checking quorum, fsync, fencing, and failure domains.

### 19.3. Delayed Replicas Are Not Versioned Backups

A time-delayed replica helps catch certain recent mistakes, yet ask:

- What if the bad delete is discovered after the delay expires?
- What if the replica dies in the same site outage?
- What if compromised admin credentials wipe both primary and replica?
- What if silent corruption propagates across replication?

Delayed replicas **complement** backups and PITR; they do not replace them.

### 19.4. Failover and Split Brain

If two nodes simultaneously believe they are primary and accept diverging writes, state **splits/conflicts**. Strong leader election, quorums, and fencing are mandatory to preserve a single authoritative history.

A backup captured from a stale split-brain node preserves the wrong branch.

### 19.5. High Availability (HA) vs. Disaster Recovery (DR)

- **High Availability (HA):** minimizes downtime across routine component faults.
- **Disaster Recovery (DR):** restores operations after major site loss or primary destruction, including backup restores.
- **Backups / PITR:** rewind history or rebuild after corruption or deletion.

Strong HA still needs **backups against logic bugs**; slow 12-hour backup restores alone fail tight HA targets.

## 20. The 3-2-1 Rule and Failure-Domain Isolation

A classic guideline is **3-2-1 backups**:

- At least **3 copies total** (live primary plus backups).
- Across at least **2 distinct storage media/tiers**.
- At least **1 copy offsite** in an independent failure domain.

This is a **design heuristic**, not a security guarantee if all three copies share erasable admin credentials, the same ransomware reach, or one lost encryption key.

### 20.1. Failure Domains

Two drives inside one server burn together. Two servers in one datacenter share power/cooling risks. Two cloud regions under one root account fall together if credentials leak.

Evaluate independence across **hardware, geography, IAM credentials, networking, and operations**—not copy count alone.

### 20.2. Offsite Trade-Offs

Offsite copies protect against site loss while introducing:

- Replication bandwidth and transfer latency.
- Egress and storage costs.
- Longer pull times during restores.
- Cross-region data-residency and access policies.

Test actual RTO over real **offsite restore bandwidth**, including degraded conditions.

### 20.3. Offline / Air-Gapped Copies

Copies **disconnected or unreachable** using production credentials harden defenses against ransomware and accidental wipes. Maintain clear refresh schedules, checksum validation, and key management—"unplugged drive" does not automatically mean "readable."

### 20.4. Immutability and Object Lock

Storage platforms offering **WORM / object lock retention** prevent deleting or mutating objects until expiry per policy. Effectiveness depends on **proper configuration, root/compliance lock modes, and provider contracts**.

Never claim "object versioning stops compromised admins" unless deletion/bypass is provably locked down.

### 20.5. Defending Against Correlated Failures

Compare:

~~~text
Primary DB:         production account
Backup A:           same account / same region
Backup B:           isolated backup account / separate region
~~~

`Backup B` reduces **correlated account/region failures**, though you still must verify IAM boundaries, encryption keys, restore testing, and access during production account lockouts.

### 20.6. 3-2-1 Still Requires Restore Drills

Three copies holding **the same logical corruption** or locked behind a lost KMS key offer false comfort. Pair 3-2-1 with **version history, integrity checks, and regular restore drills**.

## 21. Backup Security: Confidentiality, Integrity, Availability

Backups typically concentrate **more sensitive data than any single screen**, holding all users, scores, PII, and potentially configs/secrets if scoped loosely.

### 21.1. Confidentiality

- Encrypt in transit.
- Encrypt at rest.
- Enforce least-privilege read access.
- Separate key administration from backup storage permissions where practical.
- Never leak plaintext credentials in backup logs or manifests.

### 21.2. Integrity

- Compute and authenticate hashes/signatures/manifests.
- Block unauthorized edits or premature deletions.
- Audit all backup/restore operations.
- Periodically scrub/verify against silent bitrot.
- Restore-test decryption and structural validity.

### 21.3. Availability

Ensure during disasters you can still:

- Reach the backup vault when primary infrastructure is down.
- Fetch full base + incrementals + WAL chains.
- Access required decryption keys.
- Authorize operators/runbooks to execute restores.
- Meet real RTO over backup download paths.

### 21.4. Separate Write Access from Delete Access

Production backup agents need permission to **upload new backups**, rarely permission to **delete old backups**. Role separation and scoped IAM shrink blast radius during compromises.

### 21.5. Encryption Keys Can Become a Single Point of Failure

If backups are encrypted yet KMS keys vanish alongside the production account, backups become **unreadable ciphertext**.

Plans must cover:

- Authorized key backup and recovery paths.
- Emergency decryption break-glass procedures.
- Key rotation compatibility with older backups.
- Testing restores **without relying on live production logins**.

Never hardcode private keys or passwords in docs, logs, or source repositories for convenience.

### 21.6. Ransomware and Targeted Attacks

A severe attack path:

1. Attacker compromises operations credentials.
2. Encrypts primary production stores.
3. Deletes or tampers with reachable backups.
4. Disables monitoring and WAL archiving.

**Immutable/air-gapped backups**, IAM separation, audit logs, and practiced recovery drills improve resilience—only if you verify attackers **cannot assume control over those isolated layers**.

### 21.7. Detecting Backups Tainted by Logic Bugs

If corrupted data entered backups three days ago, restoring yesterday's backup **replays the corruption**. Retain multi-day history, monitor invariants/anomalies, and maintain PITR so you can locate a **clean pre-bug milestone**.

## 22. Retention: Keeping Recovery Points Without Storing Forever

A **retention policy** specifies how long backups, logs, and snapshots remain, under what rules, and how expired data is pruned.

### 22.1. Why Retain Multiple Time Horizons?

Suppose a silent corruption goes unnoticed for **20 days**. A 7-day rolling retention leaves **zero clean backups**.

Illustrative tiered schedule:

~~~text
Daily:    last 14
Weekly:   last 8
Monthly:  last 12
Yearly:   per compliance obligations if any
~~~

Numbers are **illustrative only**. Balance storage cost, legal mandates, and detection lag.

### 22.2. Retention Must Be Dependency-Aware

If incremental `B2` depends on `B1` and base `B0`, deleting `B0` just because "it passed 30 days" renders `B2` **unusable**.

Pruning logic must consult the **full dependency graph**—including base chains, archived WAL, manifests, and key versions.

### 22.3. Align WAL Retention with Base Backups

PITR requires:

\[
\text{valid base backup} + \text{contiguous log chain to target}.
\]

Expiring archived WAL earlier than base backups quietly truncates your usable PITR window below documented policy.

### 22.4. Privacy and Deletion Compliance

Personal data often carries statutory limits on **storage duration, purpose, access, and erasure requests**. Backups must not turn into uncontrolled permanent PII dumps. Design:

- Retention aligned with legal requirements.
- Scoped recovery/tombstone tracking so restoring an older backup **does not resurrect erased personal data** against policy.
- Re-applying deletion/suppression logs after restores.

Legal rules differ across jurisdictions and domains; coordinate retention specifics with legal and data governance teams.

### 22.5. Legal Holds and Special Exceptions

Audits or disputes may require **temporary legal holds** pausing deletion. Enforce explicit approvals, narrow scoping, and auditing rather than turning retention into "keep everything forever."

### 22.6. Safe Pruning Procedures

Naive commands invite disaster:

~~~text
delete all backups older than last Sunday
~~~

Blind age-based deletes shatter incremental chains. Safe pruning should:

1. Compute candidate expired backups.
2. Check the dependency graph.
3. Verify minimum clean restore points remain.
4. Require appropriate permissions/approvals.
5. Emit audit trails and monitor post-prune integrity.

### 22.7. Retention Is Not Backup Schedule

"Hourly backups" specifies **backup cadence**; "keep 90 days" specifies **retention duration**. You can back up hourly and retain 3 days, or back up daily and keep 1 year. Configure both deliberately.

## 23. Cost, Capacity, and Network Limits During Backups

Backups generate heavy I/O workloads competing with live apps for **CPU, disk IOPS, network bandwidth, and DB connections**.

### 23.1. A Transfer-Time Sanity Calculation

Moving **400 GiB** over a sustained **100 MiB/s** link ideally takes:

\[
T = \frac{400 \times 1024\ \text{MiB}}{100\ \text{MiB/s}} = 4096\ \text{s} \approx 68.3\ \text{minutes}.
\]

That counts **raw transfer only**, before compression, checksums, throttling, metadata setup, or WAL replay.

### 23.2. Line Rate Differs from Goodput

A 1 Gbps link rarely sustains 125 MB/s backup throughput due to protocol overhead, congestion, disk bottlenecks, encryption, and throttling.

### 23.3. Data Change Rate Is Pivotal

Full backups of a 2 TB DB take hours; if only 50 GiB mutates daily, incrementals slash copy size. However, encrypted/compressed formats or random block scattering can inflate "changed blocks" beyond naive expectations.

### 23.4. Compression and Deduplication

- **Compression:** shrinks compressible payloads for storage and network.
- **Deduplication:** shares identical chunks across backups to avoid storing duplicates.

Trade-offs:

- Already encrypted or compressed payloads barely compress further.
- Deduplication introduces shared-chunk dependencies across backups.
- Corrupting one shared chunk can impact many restore points.
- Encryption and tenant isolation affect dedupe scope.

### 23.5. Backup Windows

If backups run 01:00–05:00, that **4-hour window** must cover creation, upload, integrity verification, and metadata sync. Overlapping runs cause backlogs and missed RPOs.

### 23.6. Recovery Can Be Slower Than Backup

Restoring often involves:

- Downloading many chunks from offsite vaults.
- Decrypting and decompressing.
- Writing data files back out.
- Replaying archived WAL segments.
- Rebuilding indexes/search state.
- Running app checks.

Thus **backup upload speed is not restore speed**; never claim RTO from upload metrics alone.

### 23.7. Isolating Backup Load

Consider:

- Snapshotting/backing up from supported read replicas.
- Throttling backup I/O bandwidth.
- Scheduling off-peak.
- Isolating worker resources.
- Leveraging storage-provider snapshot hooks.

When backing up from a replica, verify **replication lag, consistency point, timeline, and completeness**; lagging or degraded replicas may not serve every backup goal.

## 24. A Restore Runbook From Backups

A **runbook** documents concrete recovery steps upfront—defining prerequisites, owners, verification queries, decision gates, and stop criteria.

### 24.1. Step 1 — Contain the Incident and Stop Further Damage

Determine:

- Is the failure a crash, media loss, silent corruption, or accidental deletion?
- Are bad writes still executing?
- Are backups, logs, or replicas exposed to ongoing tampering/deletion?
- Must compromised credentials or network paths be locked down immediately?

Never blindly **wipe current live data** right away—it may hold valid post-incident commits or forensic evidence.

### 24.2. Step 2 — Pinpoint the Recovery Target

Example:

~~~text
Incident discovered: 2026-11-29T15:40:00Z
Bad mutation began:  2026-11-29T15:17:00Z
Recovery target:     before bad mutation
~~~

Distinguish **error start time**, **commit timestamp**, and **discovery time**. Choose targets with evidence, never intuition.

### 24.3. Step 3 — Select Backups and Verify Dependency Chains

Confirm:

- Backup ID, scope, and consistency mode.
- DBMS version and environment match.
- Hashes, signatures, and manifests.
- Intact full/differential/incremental chain.
- Continuous archived WAL and matching timeline through the target.
- Accessible decryption keys, IAM roles, and network routes.

Never start restoring only to discover **a missing WAL segment mid-replay**.

### 24.4. Step 4 — Provision an Isolated Recovery Environment

Prefer a **dedicated recovery target** for inspection/extraction, configured with:

- Compatible engine parameters.
- Restricted network egress.
- Outbound email/webhooks disabled.
- Disconnected from production payment/API endpoints.
- Adequate storage and compute headroom.

**Never let a test-restore instance trigger live production side effects.**

### 24.5. Step 5 — Restore and Replay to Target

Follow the DBMS's documented restore sequence:

~~~text
Provision clean instance
      |
      v
Restore base backup
      |
      v
Apply increments / differentials / archived logs
      |
      v
Stop at exact target position / time
      |
      v
Complete DB recovery and structural checks
~~~

Adjust steps to match your actual **vendor documentation** rather than forcing hypothetical commands.

### 24.6. Step 6 — Byte-Level and Structural Verification

Check:

- Backup chain completed without missing/corrupt links.
- Database starts cleanly and accepts reads.
- Schemas, extensions, and roles match.
- Indexes and constraints check clean per engine tools.
- Sample foreign keys and object references resolve.
- Zero unresolved recovery warnings.

### 24.7. Step 7 — Business Validation

For a learning platform:

- Learner `L42` exists with intact roles.
- Attempt `A317` preserves expected content.
- Scores hold valid, non-duplicated entries.
- Submission files match expected checksums.
- No duplicate grading events exist.
- Key read APIs return accurate payloads.

### 24.8. Step 8 — Decide Between Full Cutover vs. Targeted Merge

Two distinct paths:

- **Full cutover** to the instance restored at time `T`: cleaner branch state, at the risk of losing valid writes committed after `T`.
- **Selective extraction/merge** of lost rows back into live production: preserves recent valid transactions, yet adds complexity around foreign keys, constraints, and concurrent writes.

Pick based on blast radius and stakeholder sign-off, not merely whichever restores fastest.

### 24.9. Step 9 — Restore Service and Monitor

Post-cutover checks:

- Update/verify DNS, load balancers, and connection strings.
- Confirm ongoing replication and scheduled backups resume cleanly.
- Monitor job queues and workers.
- Confirm health/readiness endpoints.
- Watch new write error rates and object-storage health.

### 24.10. Step 10 — Record Outcomes and Learn

Log inside the incident record:

~~~text
Incident ID
Recovery target
Backup IDs and log segments used
Step-by-step timings
Measured RPO and RTO
Checks PASS/FAIL
Remaining reconciliation items
Cutover approver
Preventive follow-up actions
~~~

A restore that "seemed to finish" without **verified records and readiness checks** is incomplete.

## 25. Restore Verification: "Backup PASS" Is Not "Restore PASS"

**Restore verification** exercises recovery in a controlled environment to prove archived copies yield **valid data and working services**.

### 25.1. Verification Levels

| Level | What It Tests | Limitations |
| --- | --- | --- |
| Backup job status | Tool exited cleanly | Proves neither readability nor restorability |
| File/object integrity | Byte hashes match manifest | Proves nothing about DB consistency |
| Restore to isolated host | Backup unpacks and starts | May skip app compatibility |
| DB consistency checks | Schemas, indexes, TX state valid | Does not test app workflows |
| App smoke tests | Login, course browse, grade read | Narrow sampling of data/paths |
| Business reconciliation | Row counts, sums, FKs, cross-system diffs | Limited by encoded invariant coverage |
| Full DR drill | End-to-end failover & measured RTO | Resource-heavy; demands strict isolation |

### 25.2. Test Older Backups Too, Not Only Last Night's

Testing solely yesterday's snapshot misses **corruption in a 20-day-old baseline** or gaps breaking older incremental chains.

Sample **multiple ages, backup types, and PITR targets** regularly alongside periodic full drills.

### 25.3. Checksum Tests vs. Semantic Tests

Two questions:

1. **Are the bytes intact?**
2. **Is the meaning business-valid?**

A backup capturing an accidentally wiped table still passes **SHA-256 verification cleanly**. Verify **business invariants** to locate truly clean points.

### 25.4. Cross-Resource Consistency Checks

Example:

~~~text
DB holds 1000 submission references
Object storage holds 998 referenced files
~~~

Investigate whether those 2 missing objects stemmed from **missing backups, restore mistakes, pre-backup deletion bugs, or valid retention purges**—never fudge counts to make numbers look pretty.

### 25.5. Measure User-Visible RTO

A DB booting in 20 minutes means little if APIs fail for another hour awaiting secrets, migrations, DNS, or rebuilt indexes. Measure RTO until **defined user-facing capabilities operate properly**, not just DB process startup.

### 25.6. Make PASS Criteria Explicit

~~~text
Restore selected backup chain: PASS
PITR target reached: PASS
Required DB schema present: PASS
Critical API smoke tests: PASS
Object references verified: PASS
No unexpected production side effect: PASS
Measured RTO <= target: PASS
Measured RPO <= target: PASS
~~~

If any check fails, document the **exact recovery gap** rather than marking "PASS overall."

### 25.7. Emit Actionable Backup Telemetry

Track beyond "backup succeeded":

- Backup age.
- Age of latest archived WAL.
- Restore point coverage window.
- Integrity check status.
- Date of last verified restore drill.
- Measured RPO and RTO.
- Key/KMS/permission readiness.
- Storage growth and retention drift.

### 25.8. Restore Tests Must Guard Against Dangerous Side Effects

A restored DB backup can hold queued outbox rows saying "send confirmation email." Pointing workers at live brokers or mailers from a restore test sends real customer emails!

**Isolate networking, stub external dependencies, or enforce replay-safe flags** before starting workers in any restore test.

## 26. Hands-On Toy Model: Checksummed Append-Only Log

To see concretely how logs drive recovery, let us examine a **small, single-process, key-value `set` model**. It is **not a real DBMS, supports no multi-record transactions, handles no concurrent writers, and is unsuitable for production data**.

### 26.1. Toy Log Specification

Logical record:

~~~json
{
  "seq": 3,
  "operation": "set",
  "key": "L42:lesson-7",
  "value": "completed"
}
~~~

Fields:

- `seq`: monotonically increasing sequence number.
- `operation="set"`: absolute key assignment.
- `key` and `value`: recorded state.
- `sha256` of canonicalized payload bytes.

Recording idempotent `set(key, value)` is safer during simple replay than non-idempotent `increment counter`, because replaying the same assignment does not double-count. Still, multi-version logs and external side effects require strict sequence/checkpoint boundaries.

### 26.2. Encoding Records to Bytes

~~~python
import hashlib
import json


def encode_record(seq: int, key: str, value: str) -> bytes:
    if seq < 1 or not key:
        raise ValueError("Invalid seq or key")

    payload = {
        "seq": seq,
        "operation": "set",
        "key": key,
        "value": value,
    }
    # Deterministic canonical encoding for the toy format.
    payload_bytes = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    envelope = {
        "payload": payload,
        "sha256": hashlib.sha256(payload_bytes).hexdigest(),
    }
    return (
        json.dumps(
            envelope,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        + b"\n"
    )
~~~

JSON Lines serves purely as an **instructional format**, lacking binary DBMS WAL guarantees. The SHA-256 digest detects byte corruption under the canonical serializer, **not unkeyed forgery** since no secret key/signature is involved.

### 26.3. Appending with Flush and Sync

~~~python
import os
from pathlib import Path


def append_record(path: Path, record_bytes: bytes) -> None:
    if not record_bytes.endswith(b"\n"):
        raise ValueError("Record missing newline terminator")

    with path.open("ab") as log:
        log.write(record_bytes)
        log.flush()
        os.fsync(log.fileno())
~~~

Under a **single-writer** contract on compliant storage, this requests durability before returning. Still:

- Crashing **mid-write** can leave a torn final line.
- Concurrent writers would corrupt lines without locking and framing.
- Creating a brand-new file omits **parent directory sync** depending on OS.
- Atomic multi-key mutations are unsupported by a single `set` record.

Never copy these toy functions as a production storage engine.

### 26.4. Replaying Valid Records Only

~~~python
import hashlib
import json
from pathlib import Path


def canonical_payload_bytes(payload: dict) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")


def replay_log(path: Path) -> tuple[dict[str, str], int]:
    state: dict[str, str] = {}
    last_seq = 0

    if not path.exists():
        return state, last_seq

    with path.open("rb") as stream:
        for raw_line in stream:
            if not raw_line.endswith(b"\n"):
                # Fail closed: never treat a truncated tail record as committed.
                raise IOError("Incomplete trailing log record")

            try:
                envelope = json.loads(raw_line.decode("utf-8"))
                payload = envelope["payload"]
                expected_hash = envelope["sha256"]
                actual_hash = hashlib.sha256(
                    canonical_payload_bytes(payload)
                ).hexdigest()

                if expected_hash != actual_hash:
                    raise ValueError("Checksum mismatch")
                if (
                    payload["operation"] != "set"
                    or not isinstance(payload["key"], str)
                    or not isinstance(payload["value"], str)
                    or type(payload["seq"]) is not int
                    or payload["seq"] != last_seq + 1
                ):
                    raise ValueError("Invalid record schema or sequence")
            except (
                UnicodeError,
                json.JSONDecodeError,
                KeyError,
                TypeError,
                ValueError,
            ) as error:
                raise IOError(
                    "Invalid log detected; recovery investigation required"
                ) from error

            state[payload["key"]] = payload["value"]
            last_seq = payload["seq"]

    return state, last_seq
~~~

The reader validates checksums and contiguous sequence numbers before applying **`set`s**. On encountering torn tails or invalid records, it **raises an error rather than skipping silently**. Production engines apply specialized rules for **torn tails, stable prefixes, redo/undo, and commit markers**, so never assume skipping broken records is safe generally.

### 26.5. Running the Toy Model on Sample Data

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as folder:
    log_path = Path(folder) / "progress.log"

    append_record(
        log_path, encode_record(1, "L42:lesson-1", "completed")
    )
    append_record(
        log_path, encode_record(2, "L42:lesson-2", "completed")
    )

    recovered_state, recovered_seq = replay_log(log_path)
    assert recovered_seq == 2
    assert recovered_state == {
        "L42:lesson-1": "completed",
        "L42:lesson-2": "completed",
    }
~~~

This tests log replay in a temporary folder. It illustrates **reconstructing state from a valid log**, not real power-loss hardware verification.

### 26.6. Invariant of the Toy Model

For valid contiguous records \(1, \ldots, n\):

\[
\operatorname{Replay}(L_1, \ldots, L_n)
\]

produces a map containing the **last `set` value per key**, assuming contiguous sequences and no external side effects. Missing record \(i\) halts replay on sequence gap.

### 26.7. Why Is This Not a Full WAL?

It lacks:

- Transaction IDs and commit markers.
- Multi-page redo/undo and dirty page tables.
- Concurrency, crash-safe segment creation, and log rotation.
- Distinguishing uncommitted vs. committed updates.
- Checkpoint recovery metadata.
- Multi-file/multi-volume coordination.
- Complex I/O fault handling.
- Backups, retention, encryption, and replication.

**Key lesson:** model **ordering and replay data** cleanly—not re-inventing a database engine in fifty lines of Python.

## 27. Checkpoints and Snapshots in a Small Application

Replaying from LSN 1 on every startup grows linearly with lifetime history. State snapshots cap replay length.

### 27.1. Snapshot Paired with Sequence Number

~~~json
{
  "last_applied_seq": 1000,
  "state": {
    "L42:lesson-1": "completed",
    "L42:lesson-2": "completed"
  }
}
~~~

On restart:

1. Load valid snapshot at `seq = 1000`.
2. Scan log records starting from **`1001` onward** in contiguous order.
3. Replay in order to bring state current.

### 27.2. The Danger When Snapshots and Logs Live in Separate Files

If code executes:

~~~text
1. Snapshot state through seq=1000
2. Delete old logs through seq=1000
~~~

yet crashes before the snapshot reaches durable storage, deleting old logs destroys **both the snapshot and the logs needed to rebuild**.

Safer conceptual sequence:

~~~text
Write temp snapshot at seq=1000
Validate / fsync snapshot
Atomically publish snapshot per storage API
Verify backup / snapshot reference
Only then consider truncating logs after checking all dependents
~~~

Follow official engine rules rather than ad-hoc scripts in production DBMSs.

### 27.3. Generation Numbers and Manifests

Instead of overwriting one snapshot file in place, write:

~~~text
snapshot-0001000.json
snapshot-0002000.json
manifest-current.json
~~~

Manifests store active sequence, filename, and checksums. Ensure **manifest updates and snapshot writes** preserve safe sync ordering so a manifest never points to an unsynced or partial file.

### 27.4. Checkpoints Must Align with Transaction Boundaries

Suppose one logical update sets two keys:

~~~text
student.L42.score = 9
student.L42.status = "completed"
~~~

A snapshot capturing the new score alongside the old status breaks consistency. Snapshot **at clean transaction boundaries** rather than serializing a live mutable dictionary **while other threads edit it**.

### 27.5. Recovery Complexity

With checkpoint at LSN \(c\) and crash at LSN \(n\), naive replay scales roughly:

\[
O(n - c)
\]

in scanned records, plus loading the snapshot. Real DBMSs add metadata scans, random page I/O, undo passes, and index maintenance.

### 27.6. Old Snapshots Do Not Replace Log Archives

A snapshot at `T` without subsequent logs only recovers to `T`. Achieving tight RPOs between snapshots requires **continuous log archiving or equivalent durable streams**.

## 28. Coordinated Recovery Across DBs, Files, and External Jobs

Even a spotless DB restore leaves the **learning platform inconsistent** if object storage, queues, or payment providers hold state from a different timeline.

### 28.1. Transaction Boundaries

~~~text
DB transaction COMMIT
        |
        +-- insert submission row
        +-- insert outbox event

Object storage:
        +-- original submission file

Queue:
        +-- grading job

Email provider:
        +-- score notification
~~~

A DB rollback never **undeletes external files, recalls queue messages, or pulls back sent emails**.

### 28.2. Safer File Ingestion Flow

A sounder pipeline:

1. Upload payload to a **staging/version-immutable object key**.
2. Verify checksum, size, and authorization.
3. Inside a DB transaction, save the **explicit object version reference** and status.
4. Commit the DB transaction.
5. Publish grading job via **transactional outbox**.

Crashing before DB commit leaves at worst an **orphan staging object** cleaned by lifecycle rules. Crashing between commit and outbox publish retries safely via the outbox and idempotent workers.

### 28.3. Restoring the DB Requires Matching Object Versions

Suppose Day 10's DB backup points to object `V1`, while Day 12 overwrote that key with `V2`. Restoring Day 10's DB and fetching "latest object" pairs the old record with **wrong submission content**.

Prevent this with **explicit version IDs, immutable content keys, checksums, and aligned object retention/backups**.

### 28.4. Rebuilding Queues from Durable State

Queues can lose transient state independently. Keeping an **outbox and operation-state table** in the DB allows safely re-queuing unfinished jobs under **stable IDs** so idempotent workers never double-execute side effects.

Never blindly replay **every historical event** into workers wired to live emailers without replay guards.

### 28.5. External Payment Providers

If the app charged a customer via an external gateway before a crash and the DB rewinds to an earlier backup, the gateway still holds the **completed charge**. Never interpret "missing DB payment row" as "customer wasn't billed."

Query the gateway by **payment operation ID**, reconcile provider statements/ledgers, and repair DB state accurately.

### 28.6. Replay Mode

When rebuilding projections or worker states from event logs, separate modes clearly:

~~~text
REPLAY_MODE:
  rebuild local read state
  do not re-emit external irreversible side effects

LIVE_MODE:
  process live events with idempotency rules
~~~

Deciding **which side effects are safe to re-run** is an explicit architectural rule, not an afterthought boolean flag.

### 28.7. Recovery Must Preserve `UNKNOWN` States

If an operation sat in `PAYMENT_UNKNOWN` pre-crash, keep its **operation ID** across restores so reconciliation resolves true outcome—never coerce unknown states to `FAILED` and double-charge. Here **network timeouts** intersect directly with **persistent data recovery**.

## 29. Case Study: Recovering a Learning Platform After Accidental Deletion

Assume a platform runs:

- Primary relational DB (courses, learners, submissions, scores).
- Object storage holding raw submission binaries.
- Async grading queues and workers.
- Search index rebuilt from DB.
- Nightly full DB backups plus continuous WAL archiving.

### 29.1. Incident Description

On Nov 29 at 14:05, a faulty maintenance script accidentally **deletes 2,000 submission rows** and commits. The mistake is noticed at 14:40. During those 35 minutes, learners submitted **180 valid new submissions**.

~~~text
01:00                   14:05                 14:40
 |-----------------------|---------------------|
Full backup             Bad DELETE            Detected
 |<-------- contiguous archived WAL ---------->|
                          |
              180 valid submissions arrived post-error
~~~

Counts and times are **hypothetical** for illustration.

### 29.2. Why Crash Recovery Cannot Help

The `DELETE` **committed validly** as far as the DBMS knows. Restarting the DB triggers WAL crash recovery, which preserves all committed transactions—**including the unwanted delete**.

Fixing committed logic errors demands **PITR, versioned backups, or controlled compensating merges**.

### 29.3. Why Not Roll Live Production Directly Back to 14:04?

Rewinding live production to 14:04 erases those **180 valid submissions** committed after 14:05 along with enrollments, scores, and profile edits made in between.

Instead, **restore into an isolated recovery DB**, isolate the 2,000 deleted rows, and execute a **controlled merge** into production—carefully respecting foreign keys, triggers, indexes, and newer state transitions.

### 29.4. Preserving Evidence First

Before editing anything:

1. Identify the exact statement and time window of the accidental delete.
2. Snapshot/back up **current live DB state** before attempting merges.
3. Pin archived WAL/backups so retention does not purge evidence during recovery.
4. Revoke or freeze the buggy job/credentials that caused the delete.
5. Record incident ID, approver, and blast radius.

Never "re-run migrations and hope" blindly.

### 29.5. Side-Instance Restore

~~~text
Full backup 01:00
       |
       v
Restore to isolated recovery DB
       |
       v
Replay archived WAL up to right before bad DELETE
       |
       v
Verify row counts and file references
       |
       v
Export deleted rows cleanly
~~~

**Keep email/payment workers disabled** on the side recovery DB.

### 29.6. Identifying Exact Rows to Recover

Compare primary keys between:

- The pre-incident recovery snapshot.
- Current live production.

Restore **specifically the rows wiped by the bad `DELETE`**, avoiding blindly resurrecting rows **legitimately deleted/cancelled** by users after 14:04.

### 29.7. Checking Linked Submission Files

Each restored row references:

~~~text
submission_id: S-917
object_key: submissions/S-917.bin
object_version: V3
sha256: ...
~~~

Restoring DB metadata without verifying object storage yields broken links. Validate **object versions and SHA-256 digests** prior to reconnecting records.

### 29.8. Safe Merging Under Constraints

Merging must handle:

- Foreign keys.
- Unique constraints.
- Submission/grading state consistency.
- Attempt version validity.
- Ongoing live concurrent updates.
- Downstream search/outbox updates post-merge.

Large single transactions risk locks and latency spikes; batched merges require **idempotent markers** so partial runs can resume safely.

### 29.9. Never Spam 2,000 Duplicate Grade Emails

Inserting those 2,000 rows back as fresh `SubmissionCreated` events could blast **2,000 duplicate notifications** or double-grade already-scored items.

Separate:

- Data **restoration**.
- Read-projection **sync** (search indexes).
- **Suppressed** external side effects (emails/billing).

### 29.10. Reconciling the 180 Newer Submissions

Post-merge verification must assert:

\[
\text{Valid current submissions} \supseteq \text{180 valid post-incident submissions},
\]

and restored rows never collided with or overwrote existing IDs.

### 29.11. Business Verification Checklist

- All 2,000 deleted rows recovered per incident scope.
- All 180 post-incident submissions preserved intact.
- Every submission maps to a valid owner.
- Every object reference resolves to the matching version/hash.
- Re-reading jobs creates zero duplicate scores.
- Core APIs (view submission, grades, dashboards) respond accurately.
- Incident audit exposes zero leaked PII.

### 29.12. Measuring Incident RPO and RTO

Even if the side restore finished fast, if diffing, merging, and validation took 4 hours, measure **user-facing RTO** across the whole restoration.

Once all 2,000 deleted rows and 180 newer rows reconcile cleanly, **effective loss on the targeted table** may approach zero, though avoid claiming "RPO = 0 system-wide" without auditing every related store.

### 29.13. What If Logs or Backups Had a Gap?

If archived WAL missed a segment inside the target window, report honestly that **standard PITR cannot reach that target**. Fallback options:

- Older full/incremental snapshots.
- Recovering independent artifacts from versioned object storage or external feeds.
- Lagged replicas caught prior to the delete (if still clean).
- Event-sourcing histories able to rebuild state.
- Authorized user re-submission where necessary.

Never fabricate missing answers or scores without authoritative evidence.

### 29.14. What If Ransomware Struck Instead of an Accident?

When production credentials are compromised:

1. Isolate compromised hosts and accounts.
2. Lock down immutable backups and isolated keys.
3. Determine a verified **clean pre-breach point** and infection scope.
4. Provision clean infrastructure and rotate all credentials/secrets.
5. Restore, scan/verify integrity, and expose networks only once hardened.
6. Monitor closely for re-infection or anomalous activity.

Restoring clean backups onto a **still-compromised host using old credentials** invites immediate re-encryption.

### 29.15. Post-Incident Improvements

- Enforce least privilege and approvals for mass deletes.
- Consider soft deletes and object versioning where justified.
- Continuously alert on backup and WAL archive lag/gaps.
- Drill PITR across varied timestamps/targets.
- Record clear consistency manifests linking DB snapshots and object versions.
- Refine runbooks and run operator game days.
- Profile actual restore timings to eliminate the slowest bottleneck.

### 29.16. Key Takeaway from the Case Study

True recoverability is more than holding a `.sql` or `.tar` file—it requires **unbroken chains, clean targets, safe merge procedures, suppressed duplicate side effects, and business validation**.

## 30. Common Misconceptions

| False Claim | Why It Fails | Accurate Understanding |
| --- | --- | --- |
| "Writing to RAM is durable." | Volatile RAM clears on crash/power loss. | Requires a storage persistence contract. |
| "`write()` returning means power-loss safe." | Bytes often stop in buffers/page cache. | Understand `flush`/`fsync` and hardware caches. |
| "`flush()` equals `fsync()`." | Operates on completely different layers. | Verify OS and runtime sync contracts. |
| "`COMMIT` survives every disaster." | Depends on config, fault model, and media. | Specify durability guarantees and keep backups. |
| "WAL is just application text logging." | WAL encodes ordered engine recovery records. | Separate recovery logs from observability logs. |
| "Audit logs suffice to rebuild the DB." | Usually miss full row states and TX order. | Verify complete state capture before assuming replayability. |
| "Event sourcing equals DBMS WAL." | Different semantics, schemas, and side effects. | Distinguish business event streams from page/storage redo. |
| "Redo re-runs HTTP handlers." | Redo operates inside storage engines. | Never expect storage redo to manage external APIs. |
| "Delete all logs right after checkpoint." | Active TXs, dirty pages, replicas, PITR need them. | Let dependency-aware engine policies manage log pruning. |
| "A checkpoint is a backup." | It is an internal recovery milestone/metadata. | Backups require independent restorable copies. |
| "A snapshot is an isolated full copy." | CoW snapshots often share the live array. | Check physical failure-domain separation. |
| "Volume snapshots are always app-consistent." | Often only crash-consistent without quiesce. | Coordinate DB/app boundaries explicitly. |
| "DB snapshots include submission files." | Object storage is separate infrastructure. | Coordinate backups across all authoritative stores. |
| "Each incremental restores on its own." | Usually requires base + prior incrementals. | Protect the full dependency chain. |
| "Differentials measure delta from yesterday." | Measure cumulative change since last full. | Distinguish differential from incremental chains. |
| "`Full backup` means the entire platform." | Usually covers just one scoped DB/dataset. | Track explicit scope in manifests. |
| "Having backups guarantees restoration." | Corrupt files, broken chains, lost keys happen. | Prove with real restore drills. |
| "Checksum PASS proves valid data." | Checks bytes against expected hash only. | Pair with schema and business invariant checks. |
| "Sidecar `.sha256` stops tampering." | Attackers can forge both archive and hash. | Authenticate manifests, keys, and immutable vaults. |
| "PITR doesn't need a base backup." | Replay requires a matching base snapshot. | Keep base backups plus continuous WAL. |
| "Having WAL lets you hit any timestamp cleanly." | Needs base, unbroken timeline, target semantics. | Test actual PITR stops in isolated runs. |
| "Crash recovery undoes bad committed `DELETE`s." | Crash recovery preserves committed TXs. | Use PITR or compensating merges. |
| "Restoring yesterday loses zero today writes." | Overwrites valid commits since yesterday. | Side-restore and selectively merge where needed. |
| "A replica is a backup." | Accidental deletes and corruption replicate too. | Maintain independent historical versions/PITR. |
| "Sync replication guarantees RPO=0 always." | Quorum, fsync, split-brain, and bugs still apply. | Specify exact fault models. |
| "HA equals DR." | Different failure scales and durations. | Define HA and DR separately with clear RPO/RTO. |
| "RTO equals backup download duration." | Setup, replay, verification, cutover add hours. | Time end-to-end recovery drills. |
| "Nightly full backups hit 5-min RPO." | Nearly 24 hours of commits can vanish. | Add continuous WAL archiving / replication. |
| "3-2-1 under one admin account is safe." | Credential theft wipes all three copies. | Isolate accounts, keys, and immutable locks. |
| "Versioning blocks all deletions forever." | Root/admin deletes and lifecycle rules vary. | Enforce true immutability/compliance locks. |
| "Encrypting backups means job done." | Lost KMS keys turn backups into garbage. | Drill offline/emergency key recovery. |
| "Keep all backups forever for safety." | Violates privacy/legal rules and bloats cost. | Enforce purposeful retention and deletion audits. |
| "Restore drills can leave live workers on." | Re-emits duplicate emails or charges! | Isolate networks and stub side effects during drills. |
| "Restored DB means the app is healthy." | Missing indexes, files, queues, or secrets break it. | Validate entire platform readiness. |
| "Logs replace backups." | Disk loss wipes logs; logs lack base images. | Combine base backups with archived logs. |
| "Newest backup is always best." | May contain undetected silent corruption. | Pick a verified clean point before the flaw. |
| "Restore done means incident over." | Still need reconciliation, audits, postmortems. | Complete post-restore verification and runbook updates. |

### 30.1. How to Challenge a Restore Proposal

When someone proposes "we have a 12:00 snapshot, let's just restore," ask:

1. Is the snapshot **application-consistent**?
2. Does it live in an **independent failure domain** from primary storage?
3. What RPO is acceptable, and what happens to changes from 12:00 onward?
4. Are **archived WALs and timeline history** intact for PITR?
5. Must external **files, queues, configs, and keys** be restored alongside it?
6. Have prior restore drills **verified PASS** on that backup path?
7. Which **external side effects** need post-restore reconciliation?

Until those seven answers hold up, the proposal isn't ready to execute safely.

## 31. Practice Exercises with Guided Solutions

### Exercise 1 — RAM vs. Persistent Data

**Prompt:** `score = 9` sits only in process RAM when the process is killed. Can you guarantee `score` survives reboot?

**Solution Hint:** No. RAM variables lack durability guarantees. Persist through a mechanism with an explicit durability contract, such as a committed DB transaction.

### Exercise 2 — Classifying Failures

**Prompt:** Compare a process crash versus total disk loss. How does a WAL stored on the same DB drive help in each?

**Solution Hint:** WAL aids **crash recovery** when logs and data files stay readable. Total drive loss wipes both DB and WAL, requiring **backups/replicas in an independent failure domain**.

### Exercise 3 — Committed Deletions

**Prompt:** A transaction accidentally deletes 10,000 rows, executes `COMMIT`, and then the DB restarts. Does crash recovery undo that deletion?

**Solution Hint:** No—crash recovery preserves committed transactions per contract. Undoing committed logical mistakes requires PITR, version history, or compensation.

### Exercise 4 — Log Before Data Page

**Prompt:** Why must log records reach durable storage before flushing modified data pages?

**Solution Hint:** If mutated data pages hit disk before recovery logs, a crash leaves pages whose transaction commit/abort state cannot be reconstructed for redo or undo. WAL enforces ordering.

### Exercise 5 — LSN

**Prompt:** Does `LSN 105` necessarily mean 10:05 AM?

**Solution Hint:** No. An LSN tracks logical log position/ordering per DBMS format, not wall-clock timestamps.

### Exercise 6 — REDO and UNDO

**Prompt:** `T1` increments `counter` `10 -> 12` and commits; `T2` increments `12 -> 17` and crashes before commit. What should recovered `counter` equal?

**Solution Hint:** `12`. Keep committed `T1` and ensure uncommitted `T2` leaves no effect.

### Exercise 7 — Crash Post-Commit, Pre-Page-Flush

**Prompt:** Why can a WAL system recover a committed transaction even if modified data pages hadn't flushed yet?

**Solution Hint:** Because durable commit and log records hold enough information to **REDO** the updates onto data pages during startup recovery.

### Exercise 8 — `flush` and `fsync`

**Prompt:** Does Python `file.flush()` guarantee power-loss durability?

**Solution Hint:** No. It flushes user-space Python buffers to the OS; durability requires `fsync`/OS sync mechanisms and compliant filesystem/device hardware.

### Exercise 9 — Atomic Rename

**Prompt:** Does calling `os.replace` turn updating both `scores.json` and `progress.json` into a single atomic transaction?

**Solution Hint:** No. Single-file replacement does not atomically group multiple files. Use versioned manifests or transactional storage.

### Exercise 10 — Torn Tail Records

**Prompt:** Power fails mid-write leaving half a trailing log record. Should recovery treat that half-record as committed?

**Solution Hint:** No. Proper framing, checksums, and commit markers reject incomplete records; the toy model **raises an error** instead of guessing uncommitted fragments are valid.

### Exercise 11 — Distinguishing Logs

**Prompt:** An app log contains `"UPDATE score succeeded"`. Does that suffice to rebuild DB rows, indexes, and constraints cleanly?

**Solution Hint:** Not by default. Application logs drop payloads, sequences, and transaction boundaries. Use DB backups/recovery logs or proper replay-designed event logs.

### Exercise 12 — Checkpoints

**Prompt:** After a fuzzy checkpoint at LSN 200, can you delete all logs prior to 200?

**Solution Hint:** Never blindly. Active transactions, dirty pages, replication slots, and PITR archives may still depend on pre-200 logs; let dependency-aware DBMS retention handle cleanup.

### Exercise 13 — Checkpoint vs. Snapshot

**Prompt:** Is a DBMS checkpoint a standalone backup ready to move onto another machine?

**Solution Hint:** No. It is an internal recovery milestone/metadata; cross-host restoration requires proper backups or snapshots.

### Exercise 14 — Crash-Consistent Snapshots

**Prompt:** A raw volume snapshot runs while the DB writes actively. Is it guaranteed application-consistent?

**Solution Hint:** No. Usually it is only crash-consistent, requiring WAL recovery on mount unless coordinated via official DB quiesce/backup APIs.

### Exercise 15 — DB and Object Storage

**Prompt:** A DB snapshot holds a pointer to file `S17`, which was later deleted from object storage. Can restoring the DB alone bring back `S17`'s bytes?

**Solution Hint:** No. Protect corresponding object versions/backups and audit cross-store references.

### Exercise 16 — Copy-on-Write Snapshots

**Prompt:** A CoW snapshot finishes instantly without copying live data bytes upfront. Is it already stored safely separate from the live disk array?

**Solution Hint:** Not by default. It often shares blocks on the same array and fails with it; replicate backups offsite for disaster recovery.

### Exercise 17 — Full Backup Scope

**Prompt:** Does a full backup of `learning-db` automatically include app secrets and object storage files?

**Solution Hint:** No. "Full" covers only the explicitly selected dataset. Document complete scopes in manifests and runbooks.

### Exercise 18 — Incremental Chains

**Prompt:** You hold `F0`, `I1`, `I2`, `I3`. If `I2` is missing, can a simple incremental chain restore to `I3`?

**Solution Hint:** No, if `I3` builds atop `I2` with no alternate baseline. Simple restore needs `F0 + I1 + I2 + I3`.

### Exercise 19 — Differentials

**Prompt:** You hold `F0` and differentials `D1`, `D2`, `D3` measured from `F0`. Which files are needed to restore `D3`?

**Solution Hint:** Just `F0` and `D3`; `D1` and `D2` are unneeded for that point.

### Exercise 20 — Logical vs. Physical Backups

**Prompt:** How do logical dumps differ from physical backups in abstraction level?

**Solution Hint:** Logical exports schemas/rows/statements; physical copies DBMS storage files/pages. Portability, restore speed, and engine-version coupling differ accordingly.

### Exercise 21 — Manifests

**Prompt:** Why record backup ID, source, UTC timestamp, chains, and key references instead of naming a file `backup.zip`?

**Solution Hint:** Metadata identifies scope, exact timelines, dependency chains, decryption keys, and provenance—filenames alone prove nothing.

### Exercise 22 — SHA-256

**Prompt:** Both backup and restored copy match the manifest's SHA-256 hash. Does that prove the app runs fine after restore?

**Solution Hint:** Not yet. Hashes check byte equivalence, not schemas, transaction consistency, or business invariants.

### Exercise 23 — Tampering with Both Hash and File

**Prompt:** If an attacker replaces both a backup archive and its sidecar checksum file, does the checksum catch the tampering?

**Solution Hint:** No. Protect manifest provenance with signatures/MACs, IAM separation, and immutable vaults.

### Exercise 24 — PITR

**Prompt:** Full backup at 01:00, continuous archived WAL through 16:00, bad delete committed at 14:05. Can PITR recover state right before the delete?

**Solution Hint:** Yes, if supported by the DBMS and if **base backup, unbroken WAL chain, timeline, target, and keys** are valid. Restore to a side environment first before merging/cutting over.

### Exercise 25 — Timestamp PITR

**Prompt:** When good and bad transactions commit around 14:05, what risk does "restore to 14:05" carry?

**Solution Hint:** Clock resolution, timezone errors, or cutoff edge rules can include or exclude the wrong transaction. Prefer transaction IDs, LSNs, or named restore points, and inspect the recovered DB.

### Exercise 26 — PITR and External Side Effects

**Prompt:** Does restoring the DB before a payment API call automatically refund the customer's card?

**Solution Hint:** No. External gateways sit outside DB transactions; query the provider and process compensating refunds cleanly.

### Exercise 27 — RPO on Daily Backups

**Prompt:** Full backup runs once daily at 00:00 with no WAL archiving. Storage dies at 23:30. Roughly how much data can be lost?

**Solution Hint:** Nearly 23 hours and 30 minutes (assuming the 00:00 backup succeeded)—far short of a multi-minute RPO.

### Exercise 28 — Summing Sequential RTO Steps

**Prompt:** Detection 20m, provisioning 40m, restore 80m, log replay 30m, verification 30m, cutover 20m sequentially. Total time?

**Solution Hint:** \(20 + 40 + 80 + 30 + 30 + 20 = 220\) minutes. If tasks parallelize, measure the actual **critical path**.

### Exercise 29 — RPO vs. RTO

**Prompt:** Service resumes in 30 minutes yet 2 hours of recent commits vanished. Identify measured RTO and RPO.

**Solution Hint:** Roughly RTO = 30 minutes, RPO = 2 hours in that event. Fast recovery time does not prevent large data loss.

### Exercise 30 — Replication

**Prompt:** Primary executes a mistaken `DELETE` and replicas apply it. Do replicas act as backups from before the delete?

**Solution Hint:** No. Validly committed mistakes replicate too. Keep independent historical backups/PITR.

### Exercise 31 — Synchronous Replication

**Prompt:** Seeing `"synchronous"` in config—does that guarantee zero data loss across every failure?

**Solution Hint:** No. Evaluate quorum rules, disk `fsync` durability, failover safety, split-brain prevention, and fault models.

### Exercise 32 — 3-2-1

**Prompt:** Three copies on three drives inside one server that catches fire: does this honor 3-2-1 failure isolation?

**Solution Hint:** No—they share a single machine/site failure domain. Keep independent offsite copies with separated access.

### Exercise 33 — Shared Admin Credentials

**Prompt:** Primary DB, same-region backup, and cross-region backup can all be deleted using one admin credential. What risk remains?

**Solution Hint:** **Credential compromise** can wipe all three copies simultaneously; enforce separate accounts, least privilege, and immutable retention.

### Exercise 34 — Encryption Keys

**Prompt:** Backup files remain intact, yet the sole KMS key was deleted. Can you still restore?

**Solution Hint:** No. Maintain safe key recovery policies and drill decryption under emergency credentials.

### Exercise 35 — Chain-Aware Retention

**Prompt:** Why can age-based backup pruning break restores?

**Solution Hint:** Newer incrementals or dedupe pointers depend on older baselines or shared chunks; dropping a dependency breaks later restore points.

### Exercise 36 — Restore Tests and Emails

**Prompt:** Why keep outbound email workers disabled when booting a restored DB for testing?

**Solution Hint:** Unsent historical outbox items can dispatch real duplicate notifications to users. Stub dependencies and isolate networking.

### Exercise 37 — Application Validation

**Prompt:** DB consistency checks pass, yet 200 submission binaries are missing from object storage. Should the restore pass?

**Solution Hint:** No. End-to-end verification must validate **cross-resource references** and application behavior, not just DB tables.

### Exercise 38 — Checkpoint Replay Complexity

**Prompt:** A log holds 1,000,000 records, and a valid snapshot sits at `seq = 990,000`. Under simple forward replay, how many records remain to scan?

**Solution Hint:** \(1{,}000{,}000 - 990{,}000 = 10{,}000\) records, plus reading snapshot state and metadata.

### Exercise 39 — Snapshot/Manifest Ordering on Crash

**Prompt:** A program updates `manifest` to point to `snapshot-2000` before `snapshot-2000` is synced, and power cuts out. What breaks?

**Solution Hint:** The manifest points to a missing or torn file. Write and sync snapshots first, then atomically publish manifest updates per filesystem rules.

### Exercise 40 — Accidental Delete With Concurrent Good Writes

**Prompt:** Bad delete at 14:05, detected at 14:40, with 180 legitimate new submissions committed in between. Should you overwrite production back to 14:04?

**Solution Hint:** Not blindly. Side-restore to a clean pre-error timestamp, isolate lost records, and execute a controlled merge preserving the 180 valid new submissions.

### Exercise 41 — WAL Segment Gaps

**Prompt:** Base backup at LSN 100; archives cover 101–200, 201–300, and 401–500 (missing 301–400). Can continuous PITR replay cleanly to 450?

**Solution Hint:** No. A missing segment breaks continuous replay chains.

### Exercise 42 — Backups Taken from Lagging Replicas

**Prompt:** A backup captures a replica lagging 30 minutes behind the primary. Does it contain every primary commit up to job start time?

**Solution Hint:** No. Check actual **replication LSN/lag** and consistency position of the backup.

### Exercise 43 — Restoring Into a Compromised Host

**Prompt:** Attackers obtained production admin rights and ran ransomware. Restoring clean backups onto the same host with identical credentials risks what?

**Solution Hint:** Immediate re-compromise or re-encryption. Isolate systems, eradicate root causes, rotate all credentials, and restore into clean infrastructure.

### Exercise 44 — Authoritative Sources

**Prompt:** A rewound DB lacks a payment row, yet the payment provider holds a settled transaction. Can you safely charge the user again immediately?

**Solution Hint:** No. Reconcile directly with the provider using stable payment operation IDs before acting; DB rewinds never undo external charges.

### Exercise 45 — What Makes a Strong Restore Drill?

**Prompt:** Team A verifies backup files exist and hashes match; Team B restores to an isolated host, queries records, validates object links, and measures RTO. Whose evidence is stronger?

**Solution Hint:** Team B's—because it verifies **end-to-end recovery execution and business validity** across failure boundaries, though drills still need repeating across ages and scenarios.

## 32. Resilience Design and Recovery Verification Checklist

~~~text
[ ] I distinguish RAM, OS buffers, and durable storage milestones.
[ ] I explicitly state fault models: crash, disk loss, bad deletes, ransomware.
[ ] I understand DBMS atomicity and durability are conditional guarantees.
[ ] I distinguish recovery logs, app logs, audit logs, and event logs.
[ ] I understand WAL requires recovery logs durable ahead of data pages.
[ ] I know LSNs are logical log positions, not wall-clock timestamps.
[ ] I distinguish REDO from UNDO and know redo never replays HTTP handlers.
[ ] I know committed transactions survive crashes even before dirty pages flush.
[ ] I never treat client timeouts as proof a transaction rolled back.
[ ] I know checkpoints bound crash recovery rather than replacing backups.
[ ] I never manually delete logs prior to a checkpoint.
[ ] I monitor WAL archiving lag, gaps, and timeline branches.
[ ] I retain matching base backups plus full WAL chains for PITR windows.
[ ] I distinguish write/flush/fsync from rename and directory metadata sync.
[ ] I never treat single-file atomic replace as a multi-file transaction.
[ ] I distinguish crash-consistent from application-consistent snapshots.
[ ] I never treat CoW snapshots on the same array as independent backups.
[ ] I account for CoW snapshot storage growth under heavy write churn.
[ ] I inventory full scope: DBs, objects, queues, configs, and secrets.
[ ] I coordinate multi-volume snapshots via consistency groups/DB hooks.
[ ] I distinguish full, incremental, and differential backup chains.
[ ] I track every dependency link required for restoration.
[ ] I distinguish logical backups from physical backups.
[ ] I verify online backups use DBMS consistency mechanisms.
[ ] I attach verifiable metadata and manifests to backups.
[ ] I validate manifest hashes/signatures against trusted provenance.
[ ] I never treat checksum PASS as business-correctness PASS.
[ ] I choose exact PITR targets considering timelines, timezones, and LSNs.
[ ] I restore to isolated instances first before merging or cutting over.
[ ] I account for newer valid transactions before rewinding production.
[ ] I set separate RPO and RTO targets and measure both in drills.
[ ] I ensure RTO includes detection, provisioning, restore, checks, and cutover.
[ ] I never rely on replicas as backups against accidental deletes.
[ ] I account for split-brain, replication lag, and sync-replication nuances.
[ ] I store independent copies across separate failure and credential domains.
[ ] I separate backup-write permissions from backup-delete permissions.
[ ] I use immutable/object-lock retention where supported and verified.
[ ] I maintain tested offline/emergency recovery plans for encryption keys/KMS.
[ ] I enforce dependency-aware retention balanced with privacy rules.
[ ] I calculate real network goodput, backup windows, and restore bandwidth.
[ ] I maintain documented runbooks naming owners and decision gates.
[ ] I isolate restore-test environments from production side effects.
[ ] I validate schemas, business invariants, and cross-resource object links.
[ ] I deduplicate replayed queue jobs and events safely.
[ ] I reconcile external side effects explicitly after PITR/restores.
[ ] I sample older backups, incremental chains, and PITR targets in tests.
[ ] I record actual RPO/RTO timings and any FAILs from every restore drill.
[ ] I repeat restore drills regularly instead of trusting backup status emails.
~~~

## 33. Summary: Data Is Protected Only When the Recovery Path Is Proven

**Logs** record state changes to uphold or undo under defined protocols; **WAL** enforces durable ordering so DBMSs recover cleanly after crashes. **Checkpoints** bound crash-recovery scans, while **snapshots** capture point-in-time views under specified consistency models. **Backups** encompass far more than file copies: they unify datasets, metadata, IAM boundaries, keys, and tested procedures to **recover across defined fault scenarios**.

No single tool substitutes for the rest. WAL cannot outlive destroyed single disks, replicas faithfully mirror mistaken deletions, local CoW snapshots perish with their array, and daily full backups never hit five-minute RPOs alone. Recovering from committed logic mistakes requires **PITR or historical extraction**, while multi-system platforms require reconciling **files, queues, and external side effects**. Every choice trades off **RPO, RTO, retention, failure-domain independence, and operational cost**.

The real question is never **"do we have backup files?"**—it is **"for this specific failure, which baseline, log chain, timeline, and keys do we pull, from where, restoring to what verified state, within how many minutes, and backed by what test evidence?"** A plan earns trust only after **real restores, integrity checks, invariant validation, and timed RPO/RTO drills** pass in bounded scenarios—building software systems that **not only store data smoothly in good weather, but recover faithfully when conditions fail**.
