# Implementing Repeatable (Idempotent) Recovery

## Lesson Objectives

Crash recovery rarely executes under ideal conditions. A process can stop while reading logs, writing a file, updating an index, undoing a transaction, or publishing a checkpoint. Even the recovery process itself can crash. Upon restart, the system must continue without corrupting data further.

A reliable recovery procedure must be safely re-runnable multiple times. If a step already completed prior to a crash, subsequent runs must recognize that state or re-execute the exact same operation with no additional effect. If a step completed only partially, recovery must detect what is valid and bring data to a deterministic state.

In **DATA_PERSISTENCE_FILE_PERSISTENCE**, this ties directly to transaction logs, LSNs, before-images, after-images, `FileChannel`, atomic writes, `force`, checksums, inter-process locking, checkpoints, and backups. A file write may suffer partial writes; an append may be repeated; a rename may have occurred even though the caller never received a response.

This lesson covers:

- Concepts of idempotency and replayable recovery.
- Why recovery itself can crash and must self-recover.
- Redo, undo, and compensation log records (CLR).
- LSN, `pageLSN`, and version guards to prevent duplicate application.
- Repeatable absolute file writes, appends, truncates, renames, and deletes.
- WAL, `force`, and durability ordering.
- Recovery phases, checkpoints, and recovery progress.
- Store locking throughout recovery.
- Java patterns for writing images, replacing files, and checking state.
- Testing repeated crashes at every write and force point.

Java examples in this lesson use Java 11 or higher.

## 1. Why Can Recovery Itself Crash?

Suppose transaction T1 committed and needs to redo two files:

~~~text
A.dat: 500 -> 400
B.dat: 200 -> 300
~~~

Recovery runs:

1. Write `A.dat = 400`.
2. Process crashes before writing `B.dat`.
3. Application restarts.
4. Recovery sees T1 still needs redo.

If the second run writes `A.dat = 400` again, the outcome remains accurate. However, if redo was implemented as `balance = balance - 100`, the second run subtracts another 100 and corrupts the data.

The same issue occurs during undo. Recovery may restore one file and crash before writing another. The next run must know which undo operations already finished or repeat them safely.

Therefore, never assume recovery runs only once. The design must tolerate:

- Crash before starting recovery.
- Crash between two file operations.
- Crash between a partial write and `force`.
- Crash after `force` but before writing a progress marker.
- Crash while writing a CLR or checkpoint.
- Crash after updating data but before returning status to the caller.
- Multiple consecutive restarts against the same log.

## 2. What Is Idempotent?

An operation is idempotent if executing it once or many times leaves the system in the exact same final state.

For an absolute assignment:

~~~text
balance := 400
~~~

Executed once or ten times, balance remains 400.

For a relative transformation:

~~~text
balance := balance - 100
~~~

Executed twice, it subtracts 200. This operation is not idempotent.

| Operation | Can Be Idempotent? | Condition |
|---|---|---|
| Write absolute after-image | Yes | Writes to the right file generation and offset |
| Write absolute before-image | Yes | Must not overwrite newer valid updates |
| Add/subtract a delta | Not by default | Needs LSN guard or deduplication |
| Create directory | Yes | Accepts existing directory and verifies type |
| Write temp file with random name | Not automatically | Needs job ID and cleanup rules |
| Replace pointer with same contents | Yes by state | Must verify pointer and generation |
| Append a record | No | Needs operation ID or LSN deduplication |
| Truncate to fixed length | Yes | Exclusive file lock and no new writer |
| Delete file | Yes regarding absence | Must verify the exact generation being deleted |

Idempotency does not mean an operation never throws errors. It means if an operation completed yet the process crashed before recording it, running it again will not alter the correct outcome.

## 3. Replayable Recovery vs Idempotent Operations

Replayable recovery is a procedure capable of re-reading logs and resuming after a crash. Idempotency is a property of each individual replayed operation.

The two concepts relate yet differ:

- Recovery is replayable because logs explicitly record how far operations progressed.
- Recovery is idempotent because every operation can repeat without knowing exactly which byte the previous attempt stopped on.
- Well-designed systems combine both: logs/progress determine what work remains, and idempotent operations make repetition safe.

Never rely solely on an in-memory `recoveryDone` flag. Process crashes wipe that variable. Required state must be stored durably or be reconstructible from logs and files.

## 4. Distinguishing Desired State from Applied State

Recovery must compare current state against target state.

Example log record:

~~~text
LSN=820
transactionId=T1
fileId=account-A
offset=0
beforeImage=500
afterImage=400
~~~

The redo goal is for the corresponding data region to reflect LSN 820's after-image. Recovery should not blindly rerun subtracting 100; it should determine whether the region is already at version LSN 820.

One approach stores the last applied LSN on each record/page:

~~~text
pageLSN = 819  -> LSN 820 not yet applied
pageLSN = 820  -> LSN 820 already applied
pageLSN = 821  -> data already has a newer update
~~~

Version guards let recovery distinguish stale states from already-updated states.

## 5. LSN and `pageLSN`

LSN (Log Sequence Number) is a monotonically increasing sequence number of log records. `pageLSN` or `recordLSN` records the newest log sequence already applied to a page/record.

Basic redo rules:

1. Read the page/record and verify its checksum.
2. Read the current `pageLSN`.
3. If `pageLSN >= record.LSN`, skip that redo record.
4. If `pageLSN < record.LSN`, apply the after-image.
5. Update `pageLSN` alongside the data image.
6. Write the page according to WAL.

Example:

~~~text
Log record: LSN 820, afterImage = balance 400

Disk pageLSN = 819
  -> apply afterImage
  -> pageLSN = 820

Disk pageLSN = 820
  -> skip, already applied

Disk pageLSN = 825
  -> skip old redo record
~~~

If the page's LSN is greater than the log record, recovery must never overwrite newer data with an old after-image. This rule assumes `pageLSN` and data images belong to one deterministically ordered LSN stream.

## 6. Version Guards Must Be Written Together with Data

Never force a new `pageLSN` separately before the corresponding data image is properly written. If `pageLSN=820` becomes durable while the payload still holds the old value, subsequent recovery skips redo and leaves corrupted data.

Data image, `pageLSN`, and checksum must form a single recoverable update unit. Options include:

- Page writes with checksums and torn-page detection.
- Doublewrite area.
- Shadow pages/file generations.
- Atomic replacement of a complete file.
- Record formats bundling version and checksum inside one frame.

If a system writes solely in-place and a page can experience torn writes, a version guard alone is insufficient. Recovery must detect torn pages and restore from logs or safe copies.

## 7. Redo Using Absolute After-Images

An absolute after-image specifies the desired state at a location:

~~~text
account-A:
  balance = 400
  recordVersion = 820
~~~

Redo executes by writing that exact image if the on-disk version is less than 820.

An operation like "set balance to 400" repeats much more safely than "subtract 100." Yet object identity must still be protected: the file could have been replaced by a new generation, or the offset could belong to a different record after compaction.

Logs need stable identifiers such as:

- File ID and generation ID.
- Record key or page ID.
- Offset and length per format version.
- Expected version and target version.
- Image checksum.

Never open an arbitrary path directly from a log. Map file IDs via a registry confined within the controlled data root.

## 8. Redo Using Logical Operations

Sometimes logs store business operations instead of after-images:

~~~text
INCREMENT_COUNTER(key=orders, delta=1)
~~~

Logical operations can shrink logs, yet they are not naturally idempotent. If recovery reruns, counters can increment multiple times.

Two common solutions:

1. Persist applied operation IDs/LSNs in the same transaction as the data change.
2. Materialize logical operations into deterministic after-images before logging.

Deduplication example:

~~~text
operationId=OP-991
key=orders
delta=1

appliedOperations:
  OP-991 -> applied
~~~

Marking an operation applied and updating the data must be atomic together. Marking first and crashing before the data write causes later runs to skip the missing update. Writing data first and crashing before the marker causes duplicate application.

## 9. Undo Must Also Be Idempotent

Undo uses before-images to restore data to its pre-transaction state. If recovery crashes after undoing some files, the next run may have to undo again.

Example:

~~~text
T1 update:
  A: 500 -> 400
  B: 200 -> 300

Undo:
  A := 500
  B := 200
~~~

Writing `A = 500` a second time yields the same value provided no new transactions are permitted during recovery.

However, absolute undo can destroy newer valid transactions if the system lets writers run concurrently. Hence recovery must lock the store or enforce version/transaction ownership so old undos never overwrite newer data.

## 10. Undo in Reverse Order

A single transaction may update the same data location multiple times:

~~~text
LSN 100: X 10 -> 20
LSN 110: X 20 -> 30
LSN 120: X 30 -> 40
~~~

Undo must proceed in reverse order:

~~~text
LSN 120: X := 30
LSN 110: X := 20
LSN 100: X := 10
~~~

Undoing in ascending order would leave `X` at 30 instead of 10.

Across multiple transactions, undo ordering must also respect transaction dependencies and isolation protocols. Never merely sort all before-images globally by offset and replay them.

## 11. Compensation Log Records (CLR)

In ARIES-style recovery, when undoing an update, the system writes a Compensation Log Record (CLR) describing the undo action performed.

A CLR typically contains:

- The CLR's own LSN.
- Transaction ID.
- Reference to the log record being undone.
- Redo information for the compensation action.
- `undoNextLSN` pointing to where undo should continue.

CLRs are redo-only: if recovery crashes after a CLR is durably logged, the next run redoes the CLR to ensure the undo took effect, then continues from `undoNextLSN`.

WAL ordering matters:

1. Write the CLR to the log.
2. Ensure the CLR is durable before forcing the page/file containing the undo result.
3. Apply the undo action.
4. Write the page/file per protocol.

If a crash happens after forcing the CLR but before writing the page, recovery redoes the CLR. If a crash happens after the page is durably written, the CLR records that the undo completed so the same log record need not be undone again.

## 12. Recovery Phases and Transaction States

A recovery manager typically analyzes logs to identify:

- Committed transactions.
- Uncommitted transactions.
- Last LSN of each transaction.
- Files/pages that may be incompletely written.
- Most recent checkpoint.
- Undo actions still needing completion.

In ARIES-style protocols, recovery has three phases:

~~~text
             WAL + checkpoint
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
             RECOVERY COMPLETE
~~~

Analysis reconstructs the transaction table and dirty page table. Redo restores logged history. Undo reverts uncommitted transactions and writes CLRs so recovery can resume cleanly if another crash occurs.

Smaller protocols may use a simpler journal, yet must still clearly define which state is durable and which operations are safe to repeat.

## 13. Recovery Must Lock the Store Before Starting

Never allow normal writers to run concurrently with recovery unless the protocol explicitly supports it.

A safe startup sequence:

1. Open the stable lock file.
2. Acquire an exclusive recovery lock.
3. Verify `CURRENT`, manifest, and transaction logs.
4. Run analysis/redo/undo.
5. Force required data and recovery metadata.
6. Write checkpoint or recovery-complete marker.
7. Only then allow normal writer and reader traffic.

If a process crashes, the OS releases file locks when the process/channel closes per provider semantics. The new process acquires the lock and reruns recovery from durable state.

Readers may open before recovery completes only if the storage format guarantees an immutable consistent snapshot while recovery runs. Otherwise, block normal traffic until recovery completes.

## 14. Never Rely on an In-Memory Recovery Flag

Unsafe example:

~~~java
if (!recoveryDone) {
    recover();
    recoveryDone = true;
}
~~~

If the process crashes after recovering `A.dat` but before recovering `B.dat`, `recoveryDone` vanishes upon restart. Without durable progress or idempotency, the next run may corrupt state.

Even a durable flag fails if written before data is forced. A `DONE` flag must be written only after all required operations complete and are forced per protocol.

Prefer using:

- Log records and LSNs as progress sources.
- CLRs for each undo step.
- Checksums and commit pointers on checkpoints.
- Recovery epochs or generations.
- Idempotent data operations.

## 15. File Writes Can Be Partial

`FileChannel.write` does not guarantee a single call consumes the entire `ByteBuffer`. A process can also crash between write calls.

For instance, a 100-byte record may have written only 60 bytes prior to a crash. Recovery cannot assume a complete record exists merely because the header appeared.

Records require framing:

~~~text
+---------+---------+----------+---------+----------+
| Magic   | Version | Length   | Payload | CRC32C   |
+---------+---------+----------+---------+----------+
~~~

Recovery verifies:

- Sufficient header bytes.
- Valid magic/version.
- Non-negative length within bounds.
- Sufficient payload/trailer bytes.
- Matching checksum.
- Valid LSN and transaction ID.

EOF inside the final frame may be an incomplete tail. Bad checksums mid-log must be treated as corruption, never silently skipped.

## 16. Java: Writing the Entire `ByteBuffer`

The helper below loops until the buffer has no remaining bytes:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written <= 0) {
            throw new IOException("Write made no progress");
        }
    }
}
~~~

This helper handles only partial writes within a single execution. It does not solve crashes between calls. Repeatable safe recovery requires framing, checksums, LSN/versions, and a commit protocol.

When appending to logs, hold the writer lock across the entire frame. If the process crashes mid-frame, recovery inspects the tail and truncates to a valid offset before appending further.

## 17. Java: Writing an Image at a Fixed Offset

Writing absolute after-images or before-images is repeatable once file identity, offset, and version are verified.

~~~java
static void writeImage(
        FileChannel channel,
        long offset,
        byte[] image) throws IOException {

    ByteBuffer buffer = ByteBuffer.wrap(image);
    long position = offset;

    while (buffer.hasRemaining()) {
        int written = channel.write(buffer, position);
        if (written <= 0) {
            throw new IOException("Image write made no progress");
        }
        position += written;
    }
}
~~~

If a crash occurs mid-write, recovery can rewrite the entire image at the same offset. However, if records/pages are vulnerable to torn writes, checksums or doublewrite/shadow mechanisms are required to detect incomplete images.

Never call `writeImage` at an old offset if the file generation changed. Verify generation ID and expected version before applying.

## 18. Java: Redo with a Version Guard

Below is pseudocode for records carrying versions and checksums. `readRecord` and `writeRecordAtomically` are helpers implemented by the storage format.

~~~java
void redo(UpdateRecord update) throws IOException {
    StoredRecord current = readRecord(
        update.fileId(),
        update.key()
    );

    if (current.version() >= update.targetVersion()) {
        return;
    }

    if (current.version() != update.expectedVersion()) {
        throw new IOException("Version conflict during redo");
    }

    StoredRecord next = new StoredRecord(
        update.afterImage(),
        update.targetVersion()
    );

    writeRecordAtomically(update.fileId(), update.key(), next);
}
~~~

If `current.version()` equals `targetVersion`, the operation was already applied. If version exceeds `targetVersion`, data moved further ahead; do not overwrite with an older after-image. This condition is safe only when versions increment monotonically on the same record and newer versions subsume older history. If version is lower than `expectedVersion`, log chains or file state may be missing; halt and investigate instead of guessing.

Writing payload, version, and checksum must form a single recoverable unit. Never write version prior to payload.

## 19. Java: Repeatable File Replacement

For small files or immutable generations, create a temporary output, force it, and atomically move it to the target name.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceFile(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path directory = absoluteTarget.getParent();
    if (directory == null) {
        throw new IOException("Target has no parent directory");
    }

    Files.createDirectories(directory);
    Path temporary = Files.createTempFile(directory, "replace-", ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            writeFully(channel, ByteBuffer.wrap(content));
            channel.force(true);
        }

        verifyContent(temporary, content);

        try {
            Files.move(
                temporary,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Provider does not support atomic move", e);
        }

        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temporary);
        }
    }
}
~~~

This snippet creates the temp file in the same directory as `target` so atomic move does not accidentally cross filesystems. It demonstrates writing one complete file. For repeatable safe recovery, targets should tie to explicit generations or digests. If a crash happens after move yet before progress marker, the next run checks the target's hash; if the target already matches, consider the replace step done.

Never treat random temp filenames as proof of commit. Commits should be established by manifests/pointers carrying generation and checksum.

Atomic move and `force` semantics depend on provider, filesystem, and platform. Calling `force(true)` on a file does not automatically guarantee directory entries are durable on every system. Test in the deployment environment.

## 20. File Operations That Can Repeat Safely

### Creating Directories

`Files.createDirectories(path)` can be invoked again when the directory already exists. Still verify the current path is a genuine directory and was not swapped for a symbolic link outside the root.

### Creating Immutable Files

Include generation or content digest in filenames. If the file already exists, verify size and checksum match expected contents. Never overwrite a file with the same name yet different contents.

### Replacing Pointers

Write a temp pointer, force, verify, then atomically replace. When recovery reruns, read the current pointer: if it already references the desired generation with a valid checksum, skip replacing.

### Deleting

`deleteIfExists` can run repeatedly, but is safe only after verifying the file ID/generation is no longer referenced by manifests, readers, or backups. Never delete files merely because their names look old.

### Truncating

Truncating to a fixed length is repeatable when the file is exclusively locked and protocol proves trailing bytes are an invalid tail. Never truncate a file actively being appended by another writer.

## 21. Appends Are Not Inherently Idempotent

Appending the same record twice produces two records. If recovery does not know whether the previous attempt appended, retries can duplicate events.

Log records should carry a unique operation ID or LSN:

~~~text
operationId=OP-991
transactionId=T1
lsn=820
payload=...
~~~

Readers/recovery maintain the applied LSN position or set of processed operation IDs. During replay, if the LSN/operation ID was already committed, skip it.

For appending to data files, a safer sequence is:

- Hold the writer lock.
- Read the verified tail.
- Check whether the operation ID already exists.
- If absent, append the complete frame.
- Force per durability contract.
- Update rebuildable checkpoints/indexes.

Duplicate checks and appends must share the same critical section. Separating them allows two recovery workers to both see the operation absent and both append it.

## 22. Truncating After a Partial Append

Suppose a log has two valid frames and a truncated third frame:

~~~text
[FRAME-1 valid][FRAME-2 valid][FRAME-3 partial]
~~~

Recovery scans from a verified boundary. If EOF sits inside the final frame, truncate to the starting offset of frame 3 and force the file. Then re-append records if required by the transaction protocol.

If frame 3 has complete length yet a bad checksum, do not assume it is merely a partial append. Preserve corruption evidence and follow quarantine/restore policy.

After truncating, recovery must recompute tail offset and next LSN from the last valid frame. Never reuse a cached pre-crash offset.

## 23. Recovery Progress and Recovery Epochs

Progress metadata can be stored:

~~~text
recoveryEpoch=42
baseCheckpointLSN=700
phase=REDO
lastAppliedLSN=820
manifestGeneration=19
checksum=...
~~~

A recovery epoch identifies a single recovery attempt. Progress markers reduce duplicate work across restarts.

However, markers must never advance ahead of data:

- If the marker claims LSN 820 was applied, the corresponding data must be durable.
- If data is not yet durable, the marker must not be forced.
- When marker and data cannot commit together, use `pageLSN`/version guards or idempotent replay to bridge the gap.

A safe strategy treats progress markers as optimizations. If a marker is missing, recovery can rescan logs and use LSN guards to skip completed work.

## 24. Checkpoints Can Be Published Repeatedly

Checkpoints record recovery state at an LSN. Safe procedure:

1. Create a new checkpoint generation in a temp file.
2. Write required transaction table/dirty file state.
3. Write LSN and manifest generation.
4. Compute checksum.
5. Force checkpoint file.
6. Verify file.
7. Atomically replace checkpoint pointer.
8. Only then consider reclaiming old logs.

If a crash occurs before step 7, the old checkpoint stays in use. If a crash occurs after step 7 but before old logs are deleted, the new checkpoint can be used while old logs remain intact.

Never delete logs before the new checkpoint pointer is durable and every transaction needing old logs has finished.

## 25. Recovery Complete Markers

A `RECOVERY_COMPLETE` marker speeds up startup, yet should never be the sole source of truth.

Markers should contain:

- Recovery epoch.
- Checkpoint LSN or processed log end LSN.
- Manifest generation.
- Digest of recovery metadata.
- Format version.

Before admitting normal traffic, recovery must force the marker after all mandatory data operations are durable.

If a crash occurs after forcing the marker, subsequent startup verifies the marker and associated generations. If the marker is invalid or logs contain newer records, run recovery again.

## 26. Multi-File Recovery for a Single Transaction

Suppose transaction T1 updates `A.dat`, `B.dat`, and `C.dat`. Redo may have written A and B before crashing.

Recovery must not store a flag `T1_redone=true` right after writing A. Crashing before B with that flag durable would cause B to be skipped.

Two approaches:

1. Per-record progress: each update stores an LSN/version alongside the file record; recovery checks each record individually.
2. Transaction completion marker: mark the transaction complete only after all its updates are applied and forced.

Per-record progress is generally more flexible because transactions span multiple files and recovery can stop at any point.

If using transaction-level markers, the order must be: apply all files, force all files, and only then force the completion marker.

## 27. Multi-File Undo and CLRs

For uncommitted transactions, recovery undoes updates in reverse order. After each undo action, write a CLR containing enough information for subsequent runs to recognize that step completed.

Example:

~~~text
T1:
  LSN 10: A 500 -> 400
  LSN 11: B 200 -> 300
  LSN 12: C 900 -> 800
  -- crash, no COMMIT

Recovery:
  CLR 20: undo C -> C=900, undoNextLSN=11
  CLR 21: undo B -> B=200, undoNextLSN=10
  -- crash
  CLR 22: undo A -> A=500, undoNextLSN=END
  ABORT T1
~~~

If recovery crashes after CLR 21, the next run redoes forced CLRs and resumes from `undoNextLSN`. Never re-undo operations already covered by a CLR.

## 28. Force Ordering During Recovery

WAL still applies during recovery.

Key invariants:

- Log records describing updates must be durable before corresponding data images are forced.
- CLRs must be durable before pages containing undo results are forced.
- Checkpoints must be durable before old logs are reclaimed.
- `CURRENT`/manifest pointers are published only after target files are forced and verified.
- Completion markers are published only after all required changes are durable.

Never mistake `write()` for durability. `FileChannel.force(true)` asks the provider to sync file contents and metadata per platform capabilities; it does not create multi-file transactions.

## 29. Recovery Locks and Lock Ordering

Recovery normally requires exclusivity because it may rewrite data files, truncate logs, or replace pointers.

A unified locking order:

1. Acquire JVM recovery lock.
2. Acquire OS `FileLock` on stable lock file.
3. Read `CURRENT`/manifest/logs after locking.
4. Run recovery.
5. Force required files.
6. Publish checkpoint/recovery marker.
7. Release `FileLock`.
8. Release JVM lock.

All writer/maintenance processes must follow the exact same order. Never allow one process to hold `FileLock` while waiting for a JVM lock while another acquires them in reverse.

`FileLock` semantics are OS/filesystem-dependent and do not substitute for JVM locks. Within the same JVM, overlapping lock regions throw `OverlappingFileLockException`.

## 30. External Side Effects Cannot Replay Like Files

Recovery must never directly send emails, call payment APIs, or emit events to external systems every time logs replay. Those side effects would fire repeatedly.

Use a transactional outbox:

1. Transaction writes data changes and an outbox record with an event ID.
2. Durably commit the transaction.
3. A worker reads the outbox and dispatches events.
4. Consumers deduplicate by event ID.
5. Outbox marks delivered once acknowledged per protocol.

If the worker crashes after sending yet before marking delivered, the event may be resent. Consumers need idempotency keys or inbox deduplication. Never claim exactly-once delivery unless the external system supports a matching protocol.

## 31. Java: Checking File State Before Replay

Example helper checking target file contents by digest:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

static boolean hasExpectedContent(
        Path path,
        byte[] expected) throws IOException {

    if (!Files.exists(path)) {
        return false;
    }

    byte[] actual = Files.readAllBytes(path);
    return Arrays.equals(sha256(actual), sha256(expected));
}

static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 unavailable in Java runtime", e);
    }
}
~~~

This example suits small files. For large files, compute streaming digests to avoid loading entire files onto the heap. Digests verify content, not file identity, generation, or permissions.

If the target already holds expected content, recovery can treat that write step as complete. If the target holds different content, never overwrite blindly without verifying generation and transaction ownership.

## 32. Crash Matrix: Multi-Crash Recovery

| Crash Point | Possible Durable State | Next Recovery Run |
|---|---|---|
| Before reading logs | No recovery changes | Restart from checkpoint |
| After analysis, before progress marker | Data unchanged | Rerun analysis |
| After redoing one file, before the next | Some files have after-images | Version guard skips already-redone files |
| After write, before force | File contents durability uncertain | Check checksum/version; redo again if needed |
| After force, before marker | Data durable, old marker | Version guard recognizes applied state |
| After CLR force, before undo page write | CLR durable, page not undone | Redo CLR |
| After undo page force, before next CLR | CLR describes completed step | Resume from `undoNextLSN` |
| After checkpoint file force, before pointer replace | Candidate checkpoint | Use old checkpoint |
| After pointer replace, before log cleanup | New checkpoint active, old logs remain | Use new checkpoint, clean up later |
| After completion marker, before startup unlock | Recovery may be finished | Verify marker and generation, then open traffic |

The crash matrix must be validated with fault injection, not solely paper reasoning.

## 33. Testing Repeatable Recovery

A useful test flow:

1. Create a store with multiple files and a transaction log.
2. Execute a transaction with multiple updates.
3. Choose a fault-injection point.
4. Terminate the process at that point.
5. Restart and run recovery.
6. Terminate recovery again at a different point.
7. Restart again and run recovery.
8. Repeat until recovery finishes.
9. Run recovery one more time to verify state stability.
10. Verify all files, sequences, checksums, and business invariants.

Assertions to include:

- Redo never doubles deltas.
- Undo never reverts committed transactions.
- CLRs are never applied out of order.
- `pageLSN` never exceeds log durable LSN.
- No missing files or mixed generations.
- Recovery complete marker appears only when data is durable.
- Running recovery an additional time produces zero state change.

## 34. Common Design Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Replaying unguarded add/subtract | Values mutate multiple times | Absolute after-images or LSN deduplication |
| Marking complete prior to data force | Recovery skips un-durable data | Force data before marker |
| Writing `pageLSN` separately before payload | Recovery falsely thinks page is updated | Update version and data as one unit |
| Undo without CLR/progress | Recovery repeats or skips undos | CLRs and `undoNextLSN` |
| Re-appending without checking operation ID | Duplicate records | Deduplicate within the same writer lock |
| Renaming without verifying generation | Replaces wrong file | Pointers carry generation and checksum |
| Recovery running alongside writers | Overwrites new updates | Exclusive recovery lock |
| Deleting logs before checkpoint durable | Loses redo/undo info | Checkpoint pointer and low-water mark |
| Deleting old files solely by age | Deletes files used by readers/backups | Leases, pins, and manifest references |
| Firing side effects during replay | Duplicate emails/events | Outbox and consumer deduplication |
| Testing recovery only once | Misses crashes inside recovery | Repeat multi-epoch fault injection |

## 35. Implementation Procedure

When building repeatable recovery:

1. Define transaction log records with LSN and transaction ID.
2. Choose redo-only, undo-only, or undo/redo matching the write protocol.
3. Define before-images, after-images, and file generation identity.
4. Choose version guards/`pageLSN` or CLRs to identify applied steps.
5. Enforce WAL ordering before any data force.
6. Write file operations as absolute updates or keyed by operation IDs.
7. Apply framing, length bounds, and checksums to logs/data.
8. Acquire the recovery lock before modifying data.
9. Execute analysis, redo, and undo per protocol.
10. Record progress/checkpoints only after corresponding data is durable.
11. Publish recovery-complete markers only after all mandatory steps are forced.
12. Retain logs and backups until the low-water mark permits reclamation.
13. Decouple external side effects via outbox/idempotency keys.
14. Test crashes at every write/force/marker point and run recovery repeatedly.

## Design Checklist

Before shipping recovery to production, verify:

- Can every redo operation repeat without duplicating changes?
- Does every undo operation have a before-image and proper reverse ordering?
- Are LSN/version guards or CLRs present to recognize completed steps?
- Are data and `pageLSN`/checksum written as a consistent unit?
- Is WAL forced before data writes/forces?
- Can partial frames and torn pages be detected?
- Does the recovery lock block normal writers?
- Are progress markers written only after data durability?
- Can checkpoint pointers recover if a crash happens mid-publication?
- Are logs truncated only past a safe low-water mark?
- Do appends carry operation IDs/LSNs for deduplication?
- Do file renames/deletes verify generations and references?
- Do external side effects use an outbox or idempotency protocol?
- Are there fault-injection tests for crashes inside recovery itself?
- Does running recovery one more time leave final state unchanged?

## Conclusion

Repeatable crash recovery rests on two pillars: logs rich enough to specify the target state, and operations able to repeat without compounding side effects. Redo with absolute after-images, undo with before-images, LSN/version guards, and CLRs enable recovery to recognize already-completed work. For appends, deltas, and external side effects, operation IDs or deduplication mechanisms are essential.

Durability ordering remains decisive: logs before data per WAL, data before progress markers, outputs before pointer publication, and checkpoints before log truncation. Recovery must run under appropriate locks, verify checksums/generations, and admit normal traffic only once state is consistent.

Finally, test crashes inside recovery itself and re-run multiple times. If a second run alters data further, the protocol is not yet idempotent. When every step has deterministic state, version guards, and durable proof, the system can survive repeated restarts without corrupting data.
