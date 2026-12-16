# Distinguishing Recovery by Redo vs. Undo

## Lesson Objectives

A multi-file transaction may update several data files, indexes, manifests, or metadata files. For example, transferring funds may modify two account files and a history file; updating an object may write a content file and update a lookup index. If the process stops between writes, only part of the changes may remain on disk.

To recover properly, the system must know which changes must be kept and which must be discarded. The two fundamental mechanisms are:

- **Redo (reapply):** read the recorded change information from the log and reapply it to bring data to the intended state.
- **Undo (roll back):** use pre-change state information to restore data to its prior state.

Redo and undo address opposite directions of recovery. Redo reconstructs changes that must exist; undo removes changes that did not commit. A system can use one mechanism alone if its write protocol fits, or combine both to support in-place updates and crash recovery.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, these techniques must work together with `Path`, `Files`, `FileChannel`, inter-process locking, atomic writes, checksums, `force`, backups, and fault testing. This lesson focuses on choosing protocols and write ordering so multiple files reach a consistent state together.

This lesson covers:

- Transaction states and durable commit points.
- Log structures with transaction IDs, LSNs, before-images, and after-images.
- Redo logging, undo logging, and undo/redo logging.
- Write-ahead logging (WAL) and `force` ordering.
- Recovery when crashing before, during, and after commit.
- Idempotency of redo/undo operations.
- Multi-file recovery, checkpoints, and log truncation.
- `FileChannel`-level Java implementations.
- Testing crashes, partial writes, retries, and restores.

The Java examples use Java 11 or later.

## 1. The Problem: A Multi-File Transaction Stops Midway

Suppose an application transfers 100 units from account A to account B. Data is stored in two files:

~~~text
accounts/
  A.dat
  B.dat
~~~

Initial state:

~~~text
A.balance = 500
B.balance = 200
~~~

The transaction should produce:

~~~text
A.balance = 400
B.balance = 300
~~~

If the application writes `A.dat` first and crashes before writing `B.dat`, on-disk data may become:

~~~text
A.balance = 400
B.balance = 200
~~~

This is an inconsistent state: money was deducted from A without being credited to B.

A transaction manager must log enough information so that upon restart it can decide:

- Did the transaction commit?
- If committed, which changes are missing and must be reapplied?
- If uncommitted, which changes touched files and must be undone?
- If recovery itself crashes midway, can the next recovery run safely again?

## 2. How Do Redo and Undo Differ?

Suppose a record has a pre-value of 500 and a post-value of 400.

~~~text
Before image: 500
After image:  400
~~~

Redo applies the after-image:

~~~text
current value := 400
~~~

Undo applies the before-image:

~~~text
current value := 500
~~~

You can summarize:

| Mechanism | Action | Goal |
|---|---|---|
| Redo | Reapply changes | Ensure changes that must be kept appear in files |
| Undo | Restore pre-change state | Remove changes from uncommitted transactions |

Redo typically needs an after-image or a replayable operation. Undo typically needs a before-image or equivalent inverse information.

If the log stores both before-images and after-images, the system can support both directions.

## 3. Transactions Have Explicit States

A multi-file transaction can move through these states:

~~~text
NEW
 |
 v
ACTIVE
 |
 +---- error ----> ABORTING ----> ABORTED
 |
 v
COMMITTING
 |
 v
COMMITTED
~~~

Meanings:

- `ACTIVE`: transaction is producing changes.
- `COMMITTING`: transaction has started the commit procedure but lacks durable proof of commit.
- `COMMITTED`: commit record has been forced per the durability contract.
- `ABORTING`: recovery or the application is rolling back.
- `ABORTED`: undo is complete and the abort state is recorded.

Never infer a transaction committed simply because some files have new values. The decisive milestone is a valid, durable commit record in the transaction log, or an equivalent commit pointer defined by the protocol.

## 4. The Log Is the Source of Truth for Recovery

The transaction log stores the order of changes and transaction states. A log record typically includes:

| Field | Role |
|---|---|
| `LSN` | Log Sequence Number, global ordering of the record |
| `transactionId` | Transaction owning the change |
| `prevLSN` | Previous record of the same transaction |
| `type` | `BEGIN`, `UPDATE`, `COMMIT`, `ABORT`, `CLR`, etc. |
| `fileId` | Data file identifier |
| `offset/key` | Location or key to update |
| `beforeImage` | Bytes or value before the change |
| `afterImage` | Bytes or value after the change |
| `checksum` | Detects truncated or corrupted log records |

LSNs must increase monotonically within a log generation. Transaction IDs must be unique within the scope recovery can encounter. Never use arbitrary paths from log records to open files; `fileId` must map through a trusted registry under the data root.

## 5. Before-Image and After-Image

The before-image is the data before the update. It supports undo.

The after-image is the data after the update. It supports redo.

Example balance change:

~~~text
UPDATE
  txId: TX-104
  lsn: 820
  fileId: account-A
  offset: 0
  before: 500
  after: 400
~~~

If the transaction did not commit and the file already holds 400, recovery can undo by writing back 500.

If the transaction committed while the file still holds 500, recovery can redo by writing 400.

For record-based files, an image can be an entire record or a precisely defined byte slice. If logging deltas only, ensure both inversion and replay transformations have strict rules, especially under concurrent updates.

## 6. Redo Logging: Reapplying Committed Changes

In pure redo logging, the application writes after-images to the log first. Primary data files are not updated before commit. Once the commit record is durable, the application applies the after-images to data files.

Example:

~~~text
1. Append BEGIN TX-104
2. Append UPDATE A: after=400
3. Append UPDATE B: after=300
4. Force log
5. Append COMMIT TX-104
6. Force log
7. Apply after-image to A.dat
8. Apply after-image to B.dat
9. Force data files
~~~

If a crash occurs after step 6 before finishing A and B, recovery sees `COMMIT` and redoes any missing after-images.

If a crash occurs before `COMMIT` is forced, the transaction is uncommitted; a redo-only protocol does not apply those after-images.

Critical condition: in a redo-only deferred-update protocol, uncommitted changes must never be written to primary data files. If the application has written uncommitted data to files, redo-only cannot remove it; undo or copy-on-write isolation is needed.

## 7. Undo Logging: Rolling Back Uncommitted Changes

In pure undo logging, the application persists before-images before writing new data onto primary files.

Example:

~~~text
1. Append BEGIN TX-104
2. Append UPDATE A: before=500
3. Force log
4. Write A.dat = 400
5. Append UPDATE B: before=200
6. Force log
7. Write B.dat = 300
8. Force A.dat and B.dat
9. Append COMMIT TX-104
10. Force log
~~~

In this simple undo-only protocol, every modified data file must be forced before the commit record is written and forced. Once the commit record is durable, the new data is already durable; therefore recovery does not need to redo committed transactions.

If a crash occurs before commit, recovery reads the before-images and restores the files to their pre-transaction values.

In return, forcing all data files before commit can slow down commits. Undo-only is usually unsuitable when commit confirmation must happen before data pages are forced.

## 8. Undo/Redo Logging: Combining Both Directions

Undo/redo logging records both before-images and after-images. It lets the system update files in place before commit while still able to redo necessary changes and undo uncommitted transactions.

A typical protocol:

~~~text
1. Append BEGIN
2. Append UPDATE with before-image + after-image
3. Force log record before writing data file
4. Apply after-image to data file
5. Force data files before or after commit per policy
6. Append COMMIT
7. Force commit record
8. Return success to caller
~~~

WAL guarantees the log contains sufficient information before data files can record the corresponding change.

During recovery, an ARIES-style design redoes required log updates to reconstruct recorded history, then undoes uncommitted transactions. This supports steal/no-force: data from uncommitted transactions may already be on disk, and data from committed transactions may not yet be on disk.

This approach is more flexible but more complex: it requires page/record LSNs, `prevLSN`, undo chains, compensation log records, and checkpoints.

## 9. Comparing the Three Protocols

| Characteristic | Redo-Only | Undo-Only | Undo/Redo |
|---|---|---|---|
| Required log | After-image | Before-image | Both before and after |
| Write data before commit | No (deferred update) | Possible | Possible |
| Force log before data write | Log with after-image durable before apply | Before-image durable before data write | Update log durable before data write |
| Must commit wait for data file force? | No, if redo log and commit record are forced | Yes, in simple undo-only protocol | Not necessarily, if recovery can redo |
| Recovering committed transaction | Redo | No redo needed if data forced before commit | Redo as needed |
| Recovering uncommitted transaction | Ignore uncommitted after-images | Undo | Undo after redo |
| Complexity | Low to medium | Low to medium | Higher |

No protocol is automatically best. Choose based on latency targets, log volume, in-place update needs, and operational complexity capacity.

## 10. Write-Ahead Logging (WAL)

WAL is a rule about durability ordering:

**The log record describing a change must be forced before the data file containing that change is forced.**

If a log record with LSN 820 updates an offset in `A.dat`, the page/file region containing that change must not be durably written before the log up to LSN 820 is durable.

A common invariant:

~~~text
dataFile.pageLSN = N
    implies
durableLogLSN >= N
~~~

If a data file holds a newer LSN than the durable log, recovery may not know what to redo or undo.

WAL does not mean forcing the log after every byte. Multiple log records can be batched and forced together, provided data files are never forced past an LSN whose corresponding log record is not yet durable.

## 11. Commit Ordering and ACK

Callers should receive success confirmation only after the commit record has been forced according to the durability contract.

With redo logging:

~~~text
UPDATE records -> force log -> COMMIT -> force log -> ACK
                                             |
                                             +--> data files can be flushed later
~~~

With undo-only:

~~~text
before-images -> force log
             -> write data files
             -> force all changed files
             -> COMMIT -> force log -> ACK
~~~

With undo/redo WAL:

~~~text
update records (before + after) -> force log before data writes
                                -> apply data updates
                                -> COMMIT -> force log -> ACK
~~~

If the process crashes after forcing the commit record but before sending the response, the caller may not know whether the transaction committed. This is an ambiguous outcome. Use a transaction ID or idempotency key so the caller can query status or retry without creating duplicate transactions.

## 12. How Does Redo-Only Recovery Work?

Recovery scans the log, identifies which transactions have a valid `COMMIT`, and applies the after-images of committed transactions.

~~~text
Log:
  BEGIN T1
  UPDATE T1 A: 500 -> 400
  UPDATE T1 B: 200 -> 300
  COMMIT T1
  BEGIN T2
  UPDATE T2 C: 700 -> 650
  -- crash

Recovery:
  T1 committed  -> REDO A=400, B=300
  T2 uncommitted -> IGNORE its after-images
~~~

This is deferred update: primary data files are updated only from committed transactions. If T2 accidentally wrote `C=650` before crashing, the redo-only assumption is violated and T2's data will not automatically revert to 700.

## 13. How Does Undo-Only Recovery Work?

Recovery identifies transactions without a valid `COMMIT` and applies before-images in reverse order.

~~~text
Log:
  BEGIN T1
  UPDATE T1 A: before=500
  UPDATE T1 B: before=200
  COMMIT T1
  BEGIN T2
  UPDATE T2 C: before=700
  UPDATE T2 D: before=900
  -- crash

Recovery:
  T1 committed -> keep data as written and forced before commit
  T2 active    -> UNDO D=900, then UNDO C=700
~~~

Undo runs in reverse order because later updates may depend on states created by earlier updates. For example, if the same file offset is modified multiple times within one transaction, undoing in reverse write order restores the exact state progression.

## 14. Undo/Redo Recovery: Analysis, Redo, Then Undo

An ARIES-style recovery is typically divided into phases:

1. **Analysis:** read the checkpoint and log to identify active transactions, commit states, and relevant LSNs.
2. **Redo:** replay necessary changes to reconstruct logged history, including some changes from uncommitted transactions.
3. **Undo:** roll back uncommitted transactions in reverse order, writing compensation log records so recovery can resume if it crashes again.

Diagram:

~~~text
Log + checkpoint
       |
       v
   ANALYSIS
       |
       v
     REDO
       |
       v
     UNDO
       |
       v
Recovery complete
       |
       v
Open store for normal traffic
~~~

Redo-before-undo matters when data from uncommitted transactions may already have been written to files. Recovery first restores exact log history and only then removes uncommitted transactions.

A simpler implementation may not need full ARIES, but must clearly specify its invariants and corresponding recovery ordering.

## 15. Crash Examples and Recovery Decisions

| Crash Location | Redo-Only | Undo-Only | Undo/Redo |
|---|---|---|---|
| Before `UPDATE` log | No changes to apply | No changes | No changes |
| After `UPDATE` log, before `COMMIT` | Ignore transaction | Undo if data written | Redo history then undo transaction |
| After forcing `COMMIT`, before data write | Redo committed transaction | Does not happen if protocol forces data before `COMMIT` | Redo if page/file lacks change |
| After partial data write, before `COMMIT` | Deferred-update violation if data written | Undo written portion | Redo history then undo |
| After forcing `COMMIT`, before ACK | Transaction committed; retry must recognize same ID | Transaction committed and data forced | Transaction committed; redo if needed |
| During recovery | Repeating redo must be safe | Repeating undo must be safe | Redo and undo must be resumable from log |

This table assumes log records and commit markers are classified using valid checksums/sequences. A truncated commit record at the tail is not a valid commit.

## 16. Multi-File Transactions Need a Shared Log

If a transaction modifies multiple files, giving each file its own independent log without a coordinator makes it hard to determine whether the transaction committed globally.

Example:

~~~text
store/
  data/
    account-A.dat
    account-B.dat
    transfer-history.dat
  wal/
    transactions.log
  control/
    CURRENT
~~~

A shared transaction log records all update records and a single commit marker. Each update must include `fileId`, `offset/key`, `before/after image`, and `LSN`.

Recovery uses the same transaction ID to identify all files belonging to the transaction. Never treat each individual file write succeeding as a separate commit.

Each file may be opened with its own `FileChannel`, while commit logic remains in a shared transaction coordinator.

## 17. Atomicity and Visibility Are Separate Requirements

Redo/undo guarantees crash recoverability. It does not automatically prevent running readers from observing mid-transaction states.

For instance, a transaction updates `A.dat` and then `B.dat`. An unlocked reader could read new A and old B even though crash recovery could fix things after a crash.

To keep runtime readers from seeing half-applied states, add a visibility mechanism:

- Hold read/write locks for the duration of the transaction.
- Have readers use snapshot generations.
- Use copy-on-write and atomically replace a single manifest.
- Have readers verify commit metadata before accepting a version.
- Use MVCC with transaction visibility rules.

Crash atomicity and runtime isolation across threads/processes are two distinct properties. Designs must address both.

## 18. Choosing the Log Unit: Record, File, or Page

A log can store:

- **Logical operation:** e.g., increment balance by 100 or delete a key.
- **Physical image:** before/after bytes at a specific offset.
- **Page image:** entire page/block.
- **File replacement:** new generation filename and pointer commit.

Logical logs are smaller, but redo/undo must have stable semantics and safely replayable operations. Physical images are easier to apply accurately, though they consume more space and depend on layout. Page images suit page-structured files. File replacement fits copy-on-write or immutable generations.

Choose a log unit consistent with readers and storage formats. Never store byte offsets and change the layout without versioning the protocol.

## 19. Designing Framed Log Records

Do not concatenate plain text lines without boundaries. A binary record might have:

~~~text
+---------+---------+---------+-----------+---------+
| Magic   | Length  | LSN     | Payload   | CRC32C  |
+---------+---------+---------+-----------+---------+
~~~

The payload contains transaction ID, type, file ID, offset, before-image, and after-image.

Readers must verify:

- Magic and format version.
- Non-negative length within bounds.
- Valid and properly ordered LSN.
- Valid transaction ID.
- File ID belongs to an allowed registry.
- Valid checksum.
- Enough bytes for the full record before EOF.

If EOF hits mid-way through the last record, treat it as an incomplete tail and truncate per protocol. If a checksum fails mid-log, halt recovery and preserve evidence; never silently truncate past that point.

## 20. Java: Fully Writing a Log Record

`FileChannel.write` may write fewer bytes than remain in the buffer. A helper must loop until the buffer is exhausted.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written <= 0) {
            throw new IOException("Log write made no progress");
        }
    }
}
~~~

Appending a transaction log record should:

1. Serialize the record with LSN and checksum.
2. Acquire the log writer lock.
3. Seek to end of file after acquiring the lock.
4. Write the entire frame.
5. Force the log if the protocol requires the record to be durable before the next step.
6. Release the lock.

If multiple processes write to the log, add a `FileLock` on a stable lock file. Every writer must acquire JVM locks and `FileLock` in the same order.

## 21. Java: Forcing the Log Before Writing Data

The helper below illustrates the WAL rule. The caller must hold the appropriate transaction lock and manage LSN/transaction state.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void appendWalBeforeData(
        FileChannel wal,
        ByteBuffer encodedUpdate) throws IOException {

    wal.position(wal.size());
    writeFully(wal, encodedUpdate);
    wal.force(true);
}
~~~

Only after this helper completes may the corresponding data file be written if the protocol allows in-place updates.

In production, avoid sharing a single `FileChannel` without synchronization. Use a WAL manager coordinating append ordering, LSNs, group commits, and forces. With group commit, a transaction may write data only after a future confirms its LSN is durable.

## 22. Java: Applying After-Images and Before-Images

Simple example writing an image at a known offset:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeImage(
        FileChannel data,
        long offset,
        byte[] image) throws IOException {

    ByteBuffer buffer = ByteBuffer.wrap(image);
    long position = offset;

    while (buffer.hasRemaining()) {
        int written = data.write(buffer, position);
        if (written <= 0) {
            throw new IOException("Data image write made no progress");
        }
        position += written;
    }
}
~~~

Redo calls `writeImage` with the after-image. Undo calls `writeImage` with the before-image.

This method only demonstrates positional writes. Real systems must verify offsets, file identity, record length, version, and checksums before applying. If a file can be replaced, the log must specify generation/file identity to avoid writing into a new file bearing the same name.

## 23. Idempotency: Recovery Can Rerun

Recovery can crash mid-redo or mid-undo. The next startup will encounter the same log records again. Therefore, reapplying the same operation must be safe.

With after-images, writing absolute values is usually straightforward to make idempotent:

~~~text
Redo: balance := 400
~~~

Running twice still yields 400.

A relative operation such as:

~~~text
Redo: balance := balance - 100
~~~

is not idempotent if running twice subtracts 200. To use logical deltas, an LSN/version guard or deduplication is required to recognize already-applied operations.

Similarly, undo writing an absolute before-image can usually be repeated. However, if a later transaction updated the same region, recovery must obey transaction/locking order and avoid overwriting another transaction's valid changes.

## 24. PageLSN or Version Guard

A page or record can store the last applied LSN. When redoing a record with LSN `N`:

- If `pageLSN >= N`, the change is already applied; skip.
- If `pageLSN < N`, apply the after-image and update `pageLSN = N`.

This prevents duplicate redos and supports recovery from checkpoints.

Example:

~~~java
if (page.pageLsn() < logRecord.lsn()) {
    applyAfterImage(page, logRecord.afterImage());
    page.setPageLsn(logRecord.lsn());
    writePage(page);
}
~~~

This is pseudocode: `pageLSN` and the data page must be written under WAL rules. If a new `pageLSN` is forced while the data image is incomplete, version metadata can misreport state. Write the page and checksum as a recoverable unit.

## 25. Reverse-Order Undo and Compensation Log Records

A transaction can update the same file multiple times:

~~~text
T1:
  LSN 10: X 100 -> 90
  LSN 12: X 90 -> 80
  LSN 15: X 80 -> 70
~~~

Undo must go from LSN 15 to 12 to 10:

~~~text
X := 80
X := 90
X := 100
~~~

If recovery crashes after undoing LSN 15, the next run needs to know that part of the undo already finished. A compensation log record (CLR) records the undo action performed and where to resume.

In ARIES designs, a CLR is redo-only: it records that the undo was applied and can be redone if recovery crashes again. A CLR also stores `undoNextLSN` so recovery continues the remaining undos instead of undoing the same step endlessly.

In simpler protocols, an undo progress marker can be written and forced after each step, provided the marker contains enough information for exact resumption.

## 26. Multi-File Transaction: Full Example

Suppose funds are transferred between two accounts and a history entry is recorded.

~~~text
File A: balance 500 -> 400
File B: balance 200 -> 300
File H: append transfer TX-104
~~~

An undo/redo log might record:

~~~text
BEGIN TX-104
UPDATE A before=500 after=400
UPDATE B before=200 after=300
APPEND H beforeLength=1200 afterBytes=...
COMMIT TX-104
~~~

If a crash happens after A is written but before B is written:

- If `TX-104` has not committed, undo A back to 500.
- If `TX-104` has committed, redo B and H using their after-images.
- If recovery crashes while fixing B, the next recovery must recognize LSNs or write absolute images so it does not misapply changes.

For append operation H, the before-image can be the pre-append length and the after-image the appended frame. Undo can truncate back to the old length only if no other transaction appended past that offset. Therefore multi-writer append logs require appropriate locking or sequence/segment ownership.

## 27. Locking and Transaction Ordering

Undo/redo does not resolve conflicts between two concurrent transactions updating the same file. Data locks or optimistic version conflict checks are required.

For example, T1 and T2 both read `balance=500`:

~~~text
T1 computes 450
T2 computes 430
T1 writes 450
T2 writes 430
~~~

Without locks or optimistic version checks, T1's update is lost.

Across multiple files, lock by file ID or key in a global order to avoid deadlocks. Hold locks until commit/abort if the protocol needs strict isolation. Readers can use shared locks or snapshots.

Recovery must also run while normal writers are stopped or blocked by a recovery lock. Never allow new transactions to modify files while redo/undo is scanning the log.

## 28. Checkpoints and Bounding Recovery Time

If logs grow indefinitely, every restart has to scan from the beginning. A checkpoint records a verified recovery state:

- Checkpoint LSN.
- Active transactions.
- Dirty file/page table or files needing inspection.
- Current generation/manifest.
- Which data files are forced up to which LSN.
- Metadata checksum.

Recovery can start from a valid checkpoint and scan subsequent log records. Never delete old logs merely because a checkpoint was created; truncate only when all transactions needing those old logs have finished and all relevant data files are durable per protocol.

The checkpoint itself also requires atomic publication: write a temporary checkpoint, force, verify, and swap the pointer. If a crash happens midway, use the previous checkpoint.

## 29. When Can Log Records Be Deleted?

A log segment may be reclaimed only when it is no longer needed for:

- Redoing committed transactions whose data has not yet been forced.
- Undoing uncommitted transactions.
- Recovering from a checkpoint.
- Active running transactions.
- Backup/restore and replication.
- Retry/idempotency windows if operation IDs are looked up from the log.

With redo-only, never delete after-images of committed transactions before all corresponding data files are forced and a checkpoint confirms they are applied.

With undo-only, never delete before-images while a transaction is uncommitted or rollback is incomplete.

With undo/redo, maintain a low-water mark identifying the oldest LSN potentially needed for redo/undo. Truncate logs based on checkpoints and transaction state, not file age alone.

## 30. Truncated or Corrupted Recovery Logs

When scanning the log:

- EOF mid-way through the final frame: incomplete tail; may truncate to the start of the last frame per policy.
- Bad CRC mid-log: corruption; halt recovery and keep a copy for investigation.
- Duplicate or invalid backward LSN: broken log chain.
- Transaction ID without `BEGIN` per protocol: orphan record, requires classification.
- Incomplete `COMMIT` marker: transaction lacks a valid commit.
- File ID unrecognized by registry: do not open paths from untrusted data.

Never skip a corrupted record mid-log and proceed. Subsequent records may depend on it.

## 31. Backup and Restore With Redo/Undo Logs

A consistent backup must capture a checkpoint or manifest along with the logs required to recover from that snapshot.

A workflow:

1. Select a forced and verified checkpoint.
2. Pin the required data files, manifest, and log segments.
3. Copy data and logs.
4. Write backup metadata including checkpoint LSN and generation.
5. Verify checksums after copying.
6. Restore into a separate root.
7. Run recovery on the restored copy.
8. Sample-read data and verify business invariants.

Never restore data files from one point in time and logs from another without a protocol defining their relationship.

## 32. Crash and Recovery Testing

| Stop Point | What to Verify |
|---|---|
| Before `BEGIN` | No transaction exists |
| After `BEGIN` | Transaction identified as uncommitted |
| After `UPDATE` log, before data write | Redo/undo decides properly per protocol |
| After partial data write | Undo or redo restores all files completely |
| After forcing log, before `COMMIT` | Transaction remains uncommitted |
| After forcing `COMMIT`, before ACK | Retry with same transaction ID creates no new transaction |
| During redo | Rerunning does not apply deltas twice |
| During undo | Recovery resumes at exact spot |
| After `CLR`, before checkpoint | CLR is redone and undo chain continues |
| During checkpoint | Uses valid old or new checkpoint |
| During log truncation | Logs needed for recovery are not lost |
| After backup restore | Recovery yields a consistent state |

Tests must inspect individual file contents and business invariants, not just verify that the process starts cleanly.

## 33. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling redo a rollback | Recovers in the wrong direction | Redo uses after-image; undo uses before-image |
| Writing data before logging | Violates WAL | Force log before data writes |
| ACKing before forcing commit record | Caller assumes committed, crash loses transaction | ACK after durable commit |
| Using undo-only but committing before forcing data | Committed transaction can lose data | Force all data before commit or use redo |
| Using redo-only while writing uncommitted data | Cannot remove uncommitted changes | Deferred update or add undo |
| Redoing with unguarded increments/decrements | Repeated recovery multiplies changes | Absolute images or LSN/version guards |
| Undoing in wrong order | Fails to restore initial state | Undo in reverse log order |
| Not logging transaction ID/LSN | Cannot separate transactions and order | Use IDs, LSNs, and chains |
| Atomically replacing individual files only | Multiple files can still mix generations | Shared manifest commit pointer or transaction log |
| Letting writers run during recovery | Redo/undo overwrites new updates | Recovery lock before normal traffic |
| Deleting logs too early | Cannot redo/undo after crash | Checkpoints and low-water marks |
| Deleting tombstones or before-images early | Deleted data can resurrect or rollback fails | Retention per snapshots/transactions |

## 34. Protocol Selection Workflow

When designing a multi-file transaction, answer:

1. Are data files updated before commit?
2. Does the caller need an ACK right after durable log commit or only after data force?
3. Can sufficiently large after-images be kept in the log?
4. Is rollback required for partially written transactions?
5. Can readers observe intermediate states?
6. Is there a shared commit pointer across all files?
7. Can recovery run exclusively before opening traffic?
8. Does the log contain enough metadata to resume if recovery crashes again?

Guidelines:

- If new outputs can be written to temporary files and a manifest published atomically, copy-on-write/shadow generations are usually simpler.
- If using deferred updates and applying data only after commit, redo-only can fit well.
- If writing directly before commit while accepting forcing data before the commit marker, undo-only can be simple.
- If steal/no-force and in-place updates are required, undo/redo WAL is more flexible but requires complete recovery design.

## Design Checklist

Before putting a multi-file transaction into production, verify:

- Are transaction states and commit markers defined?
- Does every log record carry a transaction ID and LSN?
- Do before-images and after-images cover the exact byte ranges?
- Is the WAL forced before data files are durably written?
- Does a redo-only protocol prevent uncommitted data from touching primary files?
- Does an undo-only protocol force all data files before commit?
- Is ACK returned only after durable commit?
- Are redo and undo idempotent?
- Does undo proceed in reverse order?
- Are CLRs or undo progress markers present so recovery can resume?
- Does recovery run before normal traffic?
- Do readers have a mechanism to avoid seeing half-transaction states?
- Do checkpointing and log truncation have a clear low-water mark?
- Do backups include all required data, manifests, checkpoints, and logs?
- Are crashes tested at every write, force, commit, and recovery point?

## Conclusion

Redo and undo are two complementary directions of recovery. Redo reapplies after-images to preserve changes that must exist; undo uses before-images to remove changes from uncommitted transactions. Redo-only suits deferred updates, simple undo-only requires forcing data before commit, while undo/redo WAL supports in-place updates and more flexible recovery.

For multi-file transactions, a shared log must describe transaction ID, LSN ordering, target files, and required images. Logs must be durable before data writes under WAL; commit records must be durable before ACK. Recovery must be idempotent, run under exclusive control, and execute redo/undo in the order specified by the protocol.

Finally, crash recoverability does not automatically prevent running readers from observing intermediate states. Combine transaction logs with locks, snapshots, or manifest commit pointers, checkpoints, backups, and fault-injection tests to protect the entire transaction.
