# Principle of Logging Before Modifying Original Data

A business operation may need to update multiple files at once. For example, an application writes a record to a data file, updates an index, increments a sequence in metadata, and replaces a manifest pointing to a new generation. If the process stops between writes, some files may contain the new version while the remaining files are still at the old version. Upon restart, the application cannot inspect individual files in isolation to tell whether the transaction completed.

**Write-ahead logging (WAL)** solves this problem by writing a description of the changes into a log before modifying original data. The log is written sequentially with clear record boundaries. Only after the required log entries are durably synchronized is the application permitted to write the corresponding changes to data files. If a crash occurs, recovery reads the log to determine which transactions committed and reapplies or undoes changes according to the protocol.

This rule is commonly called the **write-ahead rule**: the log record describing a change must be durable before the data page or original file containing that change is written out. A WAL enables consistent recovery, though by itself it does not provide atomicity. The application still must define transaction boundaries, commit markers, write ordering, locking, and recovery procedures.

## 1. Why Log Before Writing Original Data?

Suppose a balance transfer transaction between two accounts must modify two files:

~~~text
accounts/A.dat: balance = 100
accounts/B.dat: balance = 50

Transaction:
  A decreases by 20
  B increases by 20

Desired outcome:
  A = 80
  B = 70
~~~

If the application writes A first and crashes before writing B, the on-disk state becomes A=80, B=50. The transaction was only half applied.

A WAL writes the intent or information needed for recovery beforehand:

~~~text
wal.log:
  BEGIN txn-42
  UPDATE A: old=100, new=80
  UPDATE B: old=50,  new=70
  COMMIT txn-42
~~~

After the log has been forced per durability policy, the application writes the data files. If a crash happens while updating A or B, recovery reads the WAL to finish the changes of committed transactions.

It is not always necessary to store both old and new values. The required information depends on the recovery strategy:

- **Redo log:** stores new data or operations sufficient to reapply changes.
- **Undo log:** stores old data or information sufficient to restore the state prior to the transaction.
- **Undo/redo log:** stores both before and after information to support both recovery directions.

For a small file store, a redo log is often simpler to implement if every operation can be replayed idempotently and data files are updated following a well-defined protocol.

## 2. The Write-Ahead Rule and Force Ordering

The most important rule:

> Never write a change to original data before the log containing the information needed to recover that change has been successfully forced.

A basic redo WAL sequence:

1. Acquire write locks for the transaction or affected data region.
2. Generate a unique transaction ID and sequence.
3. Write the log records describing the changes.
4. Write the commit record to the WAL.
5. Call `force` on the WAL to request durability for the log and commit record.
6. Write the data files and indexes per transaction contents.
7. Force the data files according to durability policy.
8. Mark the transaction checkpointed or eligible for log reclamation when conditions allow.
9. Release locks and return the outcome to the caller per the chosen contract.

~~~mermaid
flowchart TD
    A["Begin transaction"] --> B["Write WAL records"]
    B --> C["Write COMMIT record"]
    C --> D["Force WAL"]
    D --> E{"Force succeeded?"}
    E -->|No| F["Do not modify data files; transaction unconfirmed"]
    E -->|Yes| G["Write data files"]
    G --> H["Force data files"]
    H --> I["Checkpoint / update metadata"]
    I --> J["Complete transaction"]
~~~

If the system writes data files before forcing the WAL, a crash can leave new data on disk without log records to recover or validate it. Recovery then cannot tell whether to keep or undo that data.

The general write-ahead rule requires that a log record describing a change be durable before the data page containing that change is written out. The sequence above uses a simpler and stricter redo-only variant: do not apply any changes to data files until `COMMIT` is forced. A storage engine using a policy that allows writing pages of uncommitted transactions (steal) must force sufficient undo information before the page is written; recovery then must undo uncommitted transactions. Do not mix two protocols without clearly defining ordering and required log contents.

### Force vs. Flush

- `flush` typically pushes data out of Java stream buffers to the underlying layer.
- `FileChannel.force` requests the provider to synchronize file contents and metadata according to system capabilities.
- Calling `force` on the WAL does not automatically force the data files.
- Calling `force` on a file does not automatically guarantee newly created directory entries or renames are durable across all filesystems.
- Atomic move and `force` solve different problems: atomic visibility and durability.

The final guarantee depends on the operating system, filesystem, device, hardware cache, and provider. Applications must clearly state their threat model: surviving process crashes, OS crashes, or power loss.

## 3. WAL Records Need Enough Information for Recovery

A WAL should have clear framing so the parser can distinguish complete records from a partially written tail. A record may contain:

| Field | Meaning |
|---|---|
| Magic | Identifies log type |
| Format version | WAL format version |
| Record length | Size of the entire record or payload |
| Transaction ID | Groups records belonging to the same transaction |
| Log sequence number (LSN) | Unique ordering of the record |
| Record type | `BEGIN`, `UPDATE`, `COMMIT`, `ABORT`, `CHECKPOINT` |
| Target file ID | Modified file or logical object |
| Offset/key | Data location or key |
| Before image | Value prior to change if undo is needed |
| After image | Value after change if redo is needed |
| Checksum | Detects corrupted records |
| Frame footer | Confirms the record frame was completely written |
| COMMIT record (separate record type) | Marks the transaction as committed per protocol |

Not every WAL needs every field. For example, a redo log may only need an after image; a page-based log may use page ID and page image; an operation log may store a command and its arguments. What matters is that recovery has sufficient information to identify transactions and reconstruct state.

### Transaction ID and LSN

Transaction ID identifies the transaction. LSN defines record ordering in the WAL. The two concepts are not identical:

- One transaction can produce multiple LSNs.
- Multiple transactions can interleave records in the WAL if the system permits concurrency.
- A commit record has its own LSN and marks the boundary deciding that the transaction committed.
- A data file or page can store the last applied LSN so recovery avoids redundant redos.

LSNs must increase monotonically within a log or partition. If the log is split into segments, segment metadata must identify the first LSN and last LSN so recovery chains them in proper order.

### Illustrative Text WAL Example

~~~text
BEGIN|txn-42|lsn=100
PUT|txn-42|lsn=101|file=A.dat|key=balance|after=80
PUT|txn-42|lsn=102|file=B.dat|key=balance|after=70
COMMIT|txn-42|lsn=103
~~~

This is a logical illustration, not a production format. Production logs require a defined encoding, escaping or binary framing, record length limits, checksums, and schema compatibility rules.

## 4. The Commit Record Is the Transaction Boundary

A transaction is considered committed only when recovery can verify a complete and durable commit record per the protocol.

For example, the WAL contains:

~~~text
BEGIN txn-42
UPDATE A
UPDATE B
COMMIT txn-42
~~~

If a crash happens before the commit record is completely written or forced, recovery treats the transaction as uncommitted. Under a redo-only protocol, data files were not yet allowed to receive that transaction's changes. If a transaction could have written data before commit under another protocol, an undo log is required to recover.

If a crash happens after the commit record was forced but before data files were updated, recovery redoes the transaction to completion.

If a crash happens while writing data files after commit, recovery checks the LSN/version of each file or record and redoes unapplied portions.

### Commit Acknowledgement

When the API returns success to the caller must be explicitly defined:

- If the API promises durability, return success only after the commit record is forced.
- If the API only promises data was accepted into a buffer, clearly document that crash loss is possible.
- If data files are written asynchronously after WAL commit, the caller can receive success before all data files are updated, provided recovery can redo from the WAL.
- Never return success before the commit record is durable if the contract requires transactions to survive crashes.

A WAL allows faster commits than forcing every data file when a redo protocol is properly designed: force the log first, and data pages can be written later. However, the log must be retained until all changes depending on it are durable or safely checkpointed.

## 5. Redo, Undo, and Choosing a Recovery Strategy

### Redo Logging

A redo log stores the information needed to reapply changes. Recovery only redoes transactions that have a valid commit record.

Example:

~~~text
WAL:
  UPDATE A: new=80
  UPDATE B: new=70
  COMMIT txn-42
~~~

If the data files still contain A=100, B=50, recovery writes A=80 and B=70. If A is already 80 while B is still 50, recovery only needs to complete B or idempotently rewrite A=80.

Redo-only fits when the application guarantees data files are updated only after log commit and applied state can be identified.

### Undo Logging

An undo log stores pre-change information. When an uncommitted transaction has modified data files, recovery uses before images to restore the old state.

~~~text
WAL:
  UPDATE A: old=100
  UPDATE B: old=50
~~~

If a crash occurs before commit, recovery restores A=100 and B=50. Undo logs must be forced before overwriting original data to ensure undo information is always available.

### Undo/Redo Logging

An undo/redo log stores both before images and after images. Recovery can:

- Redo committed transactions whose data was not completely written.
- Undo uncommitted transactions that partially wrote data.
- Handle cases where data files contain partial changes from multiple transactions.

This approach is more flexible but more complex in record format, LSNs, transaction states, and recovery ordering.

### Choosing a Strategy

| Strategy | WAL Stores | Primary Condition | Complexity |
|---|---|---|---|
| Redo-only | After image or redoable operation | Data written only after log commit | Lower |
| Undo-only | Before image | Must undo uncommitted changes | Medium |
| Undo/redo | Before and after images | Must manage both recovery directions | Higher |

For a simple file store, redo-only with immutable generations or copy-on-write data files can eliminate the need for undo. For in-place updates across multiple files, undo/redo may be necessary to restore a consistent state.

## 6. Writing the WAL With FileChannel

A binary WAL should use record framing, length limits, and checksums. The example below illustrates appending bytes to the end of the log and forcing the contents:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendAndForce(Path walPath, byte[] encodedRecord)
        throws IOException {

    Path parent = walPath.toAbsolutePath().normalize().getParent();
    if (parent != null) {
        Files.createDirectories(parent);
    }

    try (FileChannel channel = FileChannel.open(
            walPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        // Caller must hold the exclusive WAL lock throughout the append operation.
        channel.position(channel.size());

        ByteBuffer buffer = ByteBuffer.wrap(encodedRecord);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }
}
~~~

This method only illustrates the append operation. In production systems, the WAL channel is usually kept open to avoid open/close overhead per record, and the writer must serialize LSN assignment together with appending. If multiple threads write concurrently, an in-JVM lock or a single writer thread must wrap both sequence assignment and frame writing. If multiple processes write, a stable inter-process lock is required.

Never allow two writers to read `channel.size()`, set position to EOF, and write without locking. Both could pick the same offset or interleave bytes of two frames.

### Writing Complete Frames

If a record consists of header, payload, checksum, and footer, serialize it into a buffer or write parts in a fixed order. The write helper must handle partial writes:

~~~java
static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            Thread.onSpinWait();
        }
    }
}
~~~

In production, avoid infinite spinning if a provider repeatedly returns `0`; use a bounded retry strategy or an appropriate blocking API. `FileChannel` on regular files normally makes progress, though code should still define clear error-handling and interruption policies.

A multi-record transaction must write `BEGIN`, `UPDATE` records, and `COMMIT` in the specified format. If a crash happens mid-frame, recovery accepts only complete records. If the commit record is incomplete or not forced, the transaction is not confirmed committed.

## 7. Applying Original Data After WAL Is Durable

Once the commit record is forced, the application can apply after images to data files. For each target, identify:

- File path or logical file ID.
- Offset or key to update.
- LSN of the change.
- After image content.
- Safe write mechanism: in-place write with recovery, or create a new file and atomically replace.

One way to redo safely is storing the applied LSN in the metadata of each page or record. When replaying a log record whose LSN is less than or equal to the applied LSN, recovery knows the change has already been applied and can skip it.

~~~java
static boolean shouldApply(long recordLsn, long appliedLsn) {
    return recordLsn > appliedLsn;
}
~~~

This is only the comparison rule. The `appliedLsn` value must be stored alongside the data consistently. If data bytes are written while `appliedLsn` is not yet written, redo may run again; hence redo operations must be idempotent or data and LSN must be updated as a recoverable unit.

### Redo Must Be Idempotent

An idempotent redo operation can run multiple times without altering the final outcome after the first run. For example:

- Write an absolute after image: set balance to 80.
- Avoid relative additions: add `-20` on every replay.

If recovery replays a `-20` addition after a crash, the balance could become 60. If it writes the absolute value 80, replaying again keeps it 80.

When a log stores relative operations such as increments, a sequence/applied marker is required to guarantee the operation applies only once. Never assume every callback or business operation is inherently idempotent.

### Writing and Syncing Individual Files

For in-place updates, `FileChannel` can write an after image at an offset. Example:

~~~java
static void writeAt(FileChannel channel, long offset, byte[] bytes)
        throws IOException {

    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    long position = offset;

    while (buffer.hasRemaining()) {
        int written = channel.write(buffer, position);
        if (written == 0) {
            Thread.onSpinWait();
            continue;
        }
        position = Math.addExact(position, written);
    }

    channel.force(true);
}
~~~

If a transaction updates multiple files, forcing each file after writing can incur I/O cost but simplifies durability. Forces can be batched or grouped with commits if the logging and checkpointing protocol is properly designed. Never report durable completion while required changes have not met the durability contract.

## 8. WAL Guarantees Recovery, Not Necessarily Atomic Multi-File Visibility for Readers

Suppose a transaction updates `A.dat` and `B.dat`. The WAL commit has been forced. The application writes `A.dat` successfully and then writes `B.dat`. If another reader reads right then, it can observe new A and old B.

The WAL lets recovery complete B after a crash, yet does not automatically prevent running readers from observing intermediate states.

Distinguish:

| Guarantee | Does WAL Provide It Automatically? | Additional Mechanism |
|---|---|---|
| Sufficient info to redo after crash | Yes, if log and protocol are sound | WAL framing, force, recovery |
| Uncommitted transactions are not redone | Yes, via commit marker | Transaction state in log |
| Readers never see partial multi-file updates | Not necessarily | Reader/writer locks or generation pointers |
| Data file and index always match on read | Not automatically | Shared snapshot/version or locking |
| Data survives power loss | Depends on force and filesystem | Platform-specific durability protocol |

### Approach 1: Lock Readers During Apply

Readers acquire shared/read locks before reading all related files. Writers acquire exclusive locks while applying the transaction. Readers then cannot interleave between writes.

This works for small workloads or short transactions. Both readers and writers must obey the same protocol. If readers hold locks too long, writers block.

### Approach 2: Immutable Generations and a Manifest Pointer

An often easier-to-control approach is creating a new generation containing all updated files:

1. Read the current generation.
2. Create a temporary generation directory.
3. Copy or create the new data files and new index.
4. Force and validate each file.
5. Write a manifest describing the entire generation.
6. Force the manifest.
7. Atomically move the temporary generation to its official name if needed.
8. Replace the current manifest via atomic move.
9. Readers read the current manifest once and use that generation for all files.

The commit visibility point is when the current manifest is replaced. Old readers continue using the old generation; new readers select the new generation. Old files are deleted only after retention/lease expiration.

If the durability contract covers creating or renaming directory entries, verify directory sync capabilities on the deployment platform. Java NIO does not provide a portable directory-force API across all providers; forcing child files and atomically moving a pointer do not by themselves prove that every new filename survives power loss on every filesystem.

~~~mermaid
flowchart TD
    A["WAL commit durable"] --> B["Create temp generation"]
    B --> C["Write data A, data B, and index"]
    C --> D["Force and validate all files"]
    D --> E["Write generation manifest"]
    E --> F["Atomic replace current pointer"]
    F --> G["New readers use new generation"]
    F --> H["Old readers continue using old generation"]
~~~

A generation pointer lets readers observe a consistent versioned file set. A WAL may still be necessary to recover transactions or track commits, but the two mechanisms have distinct roles: the WAL logs changes and supports redo; the pointer publishes a multi-file snapshot.

## 9. Crash Recovery

Recovery typically has two logical phases:

1. **Analysis:** read the WAL, identify which transactions committed, which are incomplete, the last valid LSN, and the nearest checkpoint.
2. **Redo/Undo:** reapply committed changes not yet durable in data files; roll back uncommitted transaction changes if the protocol allowed writing them to original data.

With a redo-only protocol, writers do not modify data prior to WAL commit. Uncommitted transactions then have no data changes to undo; recovery simply redoes transactions with valid commit records.

### Transaction States in the WAL

| Record | Recovery Meaning |
|---|---|
| `BEGIN` | Transaction started |
| `UPDATE` | Change requiring redo/undo |
| `COMMIT` | Transaction committed if record is complete and durable |
| `ABORT` | Transaction canceled per protocol |
| `CHECKPOINT` | Verified recovery milestone |
| `END` | Transaction no longer needs tracking in the active set, if defined by protocol |

A transaction with `BEGIN` and `UPDATE` but no `COMMIT` is uncommitted. Under redo-only, ignore its `UPDATE` records. Under undo/redo, undo them if already applied to data files.

### Crash Matrix

| Crash Point | State After Restart | Recovery |
|---|---|---|
| Before writing WAL | No transaction records | Nothing to redo |
| While writing `UPDATE` | WAL has partial frame | Discard incomplete tail; transaction uncommitted |
| After `UPDATE`, before `COMMIT` | Log records exist without commit | Skip redo; undo if data was modified per protocol |
| While writing `COMMIT` | Incomplete commit frame | Treat transaction as uncommitted |
| After appending `COMMIT`, before `force` | Commit record may survive or be lost after crash | Recovery verifies WAL; redo if valid commit exists, otherwise treat as uncommitted; caller retries with same transaction ID |
| After forcing `COMMIT`, before data write | Transaction committed, old data | Redo all changes |
| While writing file A or B | Partial new data, remainder old | Redo unapplied changes |
| After data write, before checkpoint | Data may be new, WAL still intact | Idempotent redo or skip via applied LSN |
| During checkpoint | Checkpoint may be uncommitted | Use older checkpoint or scan WAL from safe point |

Never decide a transaction committed merely by seeing a `COMMIT` string in a read buffer. The commit record must have a complete frame, valid checksum, and satisfy the durability contract. If a crash occurs before `force` finishes, commit durability may not be guaranteed.

## 10. Scanning the WAL and Classifying the Tail

A WAL requires clear framing such as magic, version, length, LSN, transaction ID, record type, and checksum. Recovery scans from a verified checkpoint or the start of the log:

- Complete frame, valid checksum: feed into transaction analysis.
- EOF mid-header or mid-final-payload: incomplete tail; stop at the offset of the last valid record.
- Complete header with invalid magic/version/length: corruption.
- Full-length frame with invalid checksum: corruption; do not auto-truncate just because it sits at the end of the file.
- Duplicate LSN or invalid LSN jump: log ordering error or corruption.

If the WAL ends with a partial `COMMIT` frame, the transaction is not considered committed. Recovery may truncate the incomplete tail after holding an exclusive writer lock. If a full-length frame fails checksum verification, preserve the original file for investigation or restore from backup.

Never hunt forward for the next magic bytes to skip a corrupted mid-log record. Doing so could cause recovery to drop an `UPDATE` while still accepting a subsequent `COMMIT`, resulting in corrupted state.

## 11. Checkpointing and Reclaiming the WAL

Without checkpoints, recovery may have to scan the WAL from the very beginning on every startup. As logs grow over time, startup latency and disk usage increase. A checkpoint records that a portion of state has been applied and made durable, letting recovery start from a more recent point.

A safe checkpoint must identify:

- The LSN fully applied to data files.
- That corresponding data files or generations have been forced per durability policy.
- Metadata/manifest describing the checkpoint state has been written and forced.
- Active transactions and snapshots still requiring logs from an earlier LSN.
- Which WAL segments must still be kept for redo, undo, or replication.

### Simple Checkpoint Sequence

For systems that can pause writers during checkpointing:

1. Prevent new transactions from starting or acquire a checkpoint lock.
2. Wait for in-flight writes to finish per protocol.
3. Write remaining dirty data files up to the checkpoint LSN.
4. Force all relevant data files.
5. Write checkpoint metadata to a temporary file.
6. Force the metadata file.
7. Atomically move to publish checkpoint metadata.
8. Only after the checkpoint is verified, consider reclaiming old WAL segments.
9. Release the checkpoint lock.

If checkpoint metadata is published before data files are durable, recovery could skip needed log records while original data has not yet been written. That ordering breaks the write-ahead guarantee.

### Never Delete the WAL Just Because Data Files Were Written

A WAL segment can be reclaimed only when every consumer of it has finished:

- All changes in the segment are applied and forced.
- A checkpoint confirms the new LSN milestone is durable.
- No active transaction needs older records for undo or redo.
- No snapshot, replica, backup, or consumer requires logs from the older LSN.
- The segment does not belong to a transaction currently undergoing recovery.

If a transaction began at LSN 100 and is still open, some protocols must keep logs from LSN 100 even if the checkpoint has advanced to 200. Similarly, a replica that has acknowledged only up to LSN 180 may require segments containing LSNs past 180.

### Generation Checkpoints

Under an immutable generation model, a checkpoint can be a manifest pointing to a complete generation:

~~~text
checkpoint:
  generationId = gen-0042
  appliedLsn = 98214
  dataFiles = [...]
  indexFiles = [...]
  checksums = ...
~~~

Once the generation is forced and the manifest is safely published, recovery can load that generation and replay the WAL from `appliedLsn + 1`. Old WAL segments are deleted only when all transaction, snapshot, and replication policies allow.

## 12. Synchronizing Multiple Writers and Assigning LSNs

A WAL is an ordered sequence. If multiple threads write concurrently, the application must ensure records do not interleave and LSNs are not duplicated.

A simple design uses a single WAL writer thread receiving requests via a queue:

~~~text
worker threads
   | transaction records
   v
bounded queue
   |
   v
single WAL writer
   | assign LSN
   | serialize record
   | append sequentially
   | batch force
   v
wal.log
~~~

Benefits:

- A single place determines append ordering.
- No two threads mutate channel position concurrently.
- Multiple commit records can be coalesced into a single `force`.
- Easy to measure queue depth and WAL throughput.

The drawback is that the queue can become a bottleneck. Bound the queue so backpressure propagates to callers instead of growing memory unboundedly.

If using locks instead of a writer thread, lock the entire sequence of assigning the LSN, serializing, appending, and updating transaction state. Locking only the write call allows LSNs and record order to diverge.

### Group Commit

Group commit batches multiple transactions whose records were written into the WAL, then executes one `force`. Every transaction in the group is acknowledged as durable only after that `force` succeeds.

~~~text
append txn-1 records
append txn-2 records
append txn-3 records
          |
          v
       force WAL
          |
          v
ack txn-1, txn-2, txn-3
~~~

Group commit reduces `force` frequency and can raise throughput. Only transactions with complete `COMMIT` records inside the forced batch are acknowledged as durable. However:

- Never acknowledge any transaction in the group before `force` finishes.
- If `force` fails, all transactions in the batch have unknown durability; recovery must read the WAL to classify them.
- Never treat uncommitted transactions as committed just because their `UPDATE` records were appended.
- Bound the batching delay to avoid excessive latency spikes.
- Preserve LSN ordering and transaction state when completing the batch.

### Inter-Process Locking

If multiple processes write to the same WAL, in-JVM locks are insufficient. You can use a `FileLock` on a stable lock file:

- All writers open the exact same lock path.
- Never delete or replace the lock file while a process might hold the lock.
- Hold the lock across the entire operation requiring serialization.
- Account for advisory lock limitations and network filesystem differences.
- Never assume `FileLock` protects against processes violating the protocol.

For a single file store, it is usually simpler to designate one process as the WAL owner while other processes communicate via its API.

## 13. Multi-File Transaction Under a Complete Protocol

A transaction updating multiple files can follow these steps:

~~~text
PREPARE
  create txnId
  acquire transaction and WAL locks
  assign LSN
  serialize all changes

LOG
  append BEGIN
  append UPDATE for file A
  append UPDATE for file B
  append COMMIT
  force WAL

APPLY
  apply after image to A
  force A
  apply after image to B
  force B

COMPLETE
  update applied LSN / checkpoint metadata
  release locks
  return result to caller
~~~

If using immutable generations, the `APPLY` step creates a new generation containing both A and B, then publishes the manifest pointer. If using in-place updates, readers need locks or versioning so they do not observe half-applied files.

### Pseudocode for a Transaction Manager

~~~text
commit(transaction):
    acquire required locks
    txnId = create unique transaction id
    changes = validate and serialize all file changes

    append BEGIN(txnId)
    for each change:
        append UPDATE(txnId, lsn, target, afterImage)
    append COMMIT(txnId)

    force WAL
    // Only from here may the transaction be acknowledged durable.

    try:
        for each change:
            apply idempotently using LSN
        force every modified data file
        mark transaction applied
    catch error:
        mark store as recovery-required
        stop new writes or route them through recovery
        do not discard WAL

    release locks
~~~

This pseudocode assumes WAL appends and transaction state are serialized per protocol. If the transaction manager allows interleaving transactions, recovery must maintain an active transaction table and classify commits per transaction ID.

### Never Discard the WAL After Applying One File

For example, a transaction updates A, B, and an index. After A is forced, B is incomplete and the index is not updated yet. The WAL must still be retained. Only when all changes are confirmed durable or a checkpoint has recorded a consistent generation can related logs be reclaimed.

## 14. Handling Errors and Uncertain Commit Outcomes

An I/O error can occur after the commit record was appended but before the application receives the `force` result. The caller then cannot tell whether the transaction durably committed.

Never assume an `IOException` means the transaction definitely did not commit. Data may have reached storage while the API failed to return confirmation; or only partial data was written.

Safe handling:

1. Attach a stable transaction ID to the business request.
2. If WAL `force` errors, mark the store recovery-required and stop accepting new writes if state cannot be proven.
3. After restart, scan the WAL and determine whether the transaction ID has a valid commit record.
4. If committed, return the committed outcome when the caller retries with the same transaction ID.
5. If uncommitted, allow retry per idempotency policy.
6. Never generate a new transaction that could apply the same effect a second time without checking the old transaction ID.

### Idempotency Keys

A request can carry an application-supplied request ID or transaction ID. The WAL records that ID alongside the commit record. When the caller retries after a timeout, the transaction manager looks up the ID:

| Found State | Action |
|---|---|
| Committed and applied | Return saved result |
| Committed but not yet applied | Run redo then return result |
| `BEGIN`/`UPDATE` present without `COMMIT` | Mark uncommitted or undo per protocol |
| Not found | Can start a new transaction |
| Duplicate ID with different payload | Report conflict, do not reuse ID |

Idempotency does not replace the WAL. It prevents request retries from duplicating side effects when callers do not know the prior call's outcome.

## 15. Testing Crash Recovery

WAL tests must simulate crashes at every critical boundary. A test merely asserting that the WAL file exists does not prove a multi-file transaction is recoverable.

Boundaries to inject failures:

- Before `BEGIN`.
- Between header and payload of `UPDATE`.
- After the last `UPDATE` but before `COMMIT`.
- Mid-`COMMIT` record.
- After appending `COMMIT` but before `force`.
- After forcing WAL but before writing the first data file.
- After writing A but before writing B.
- After forcing A but before forcing B.
- After all data files are forced but before checkpoint.
- While writing checkpoint metadata.
- After checkpoint commit but before deleting old WAL.

Outcomes to verify:

| Scenario | Expected Result |
|---|---|
| No valid commit | Transaction does not appear in final state |
| Commit forced, data not written | Recovery redoes all changes |
| Commit forced, only A written | Recovery completes B and index |
| Data written, checkpoint uncommitted | WAL remains sufficient to verify/replay |
| Incomplete checkpoint | Fall back to previous checkpoint |
| WAL has incomplete tail | Stop at last valid record; truncate after locking |
| Full-length WAL frame with bad checksum | Report corruption, keep log for investigation |
| Caller retries with same transaction ID | Change is not applied twice |
| Reader runs concurrently with apply | Lock or generation pointer prevents reading partial state |

### Testing Idempotent Redo Logic

A simple test can apply the same after image twice and verify the result is unchanged:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;

class RedoIdempotencyTest {
    @Test
    void applyingSameAfterImageTwiceKeepsSameValue() {
        Map<String, Long> balances = new HashMap<>();
        balances.put("A", 100L);

        applyAfterImage(balances, "A", 80L);
        applyAfterImage(balances, "A", 80L);

        assertEquals(80L, balances.get("A"));
    }

    private static void applyAfterImage(
            Map<String, Long> state,
            String key,
            long value) {
        state.put(key, value);
    }
}
~~~

This test only checks in-memory after-image semantics. Integration tests using temporary directories and `FileChannel` are needed to verify `force`, truncation, atomic replacement, LSNs, and actual recovery.

### Testing Multi-File Atomic Visibility

If readers must never see new A alongside old B, create two generations:

- Old generation containing A0 and B0.
- New generation containing A1 and B1.
- Current pointer initially pointing to the old generation.
- While building the new generation, readers still select the old generation.
- Only after all files and the manifest are forced does the current pointer switch to the new generation.
- New readers must read both A1 and B1 from the same generation.

Do not test atomicity simply by reading individual files without pinning a generation. Tests must simulate readers reading the pointer once and using that pointer across the entire snapshot.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing data files before WAL is durable | Crash can leave data without recovery log | Force WAL before data writes |
| Treating `UPDATE` record as a committed transaction | Recovery can redo incomplete transactions | Commit only on valid, durable `COMMIT` frame |
| Writing `COMMIT` without forcing WAL | Caller gets success even though commit can be lost on crash | Force before durable acknowledgement |
| Deleting WAL after applying one of multiple files | Remaining files cannot redo after crash | Keep log until all files/checkpoints are safe |
| Redoing via relative addition without applied marker | Repeated replay duplicates effect | Use after images or LSN/idempotency |
| Using timestamps instead of LSNs | Clock skew can invert version ordering | Use monotonically increasing sequences |
| Two writers concurrently writing the same WAL | Frames interleave or LSNs collide | Single writer or lock around full append protocol |
| Recovery scanning while writers append | Offsets and file size mutate during scan | Acquire exclusive recovery lock |
| Truncating any error at end of file | Can delete complete but corrupted records | Only truncate incomplete tails; checksum mismatch is corruption |
| Publishing checkpoint before data files | Recovery can skip needed logs | Force data first, then force and publish checkpoint |
| Assuming WAL gives readers atomic multi-file visibility | Readers can read one new file and one old file | Use read/write locks or generation pointers |
| Deleting segments by file age | Can delete logs still needed by transactions or replicas | Reclaim by checkpoint LSN and retention watermark |

A sound WAL protocol must align writers, readers, recovery, and cleanup. Simply adding a `wal.log` file without defining commits, forces, LSNs, and checkpoints is not enough for durable transactions.

## 17. WAL Operational Policies and Observability

The WAL is critical for recovery, so monitor its state and bound resources:

| Metric | Meaning |
|---|---|
| WAL bytes/segments | Retained log volume |
| Last assigned LSN | Most recently assigned LSN |
| Last forced LSN | Most recently forced LSN |
| Last applied LSN | Most recently applied LSN in data files |
| Checkpoint LSN | Published recovery milestone |
| Oldest active transaction LSN | Oldest log point still needed by an open transaction |
| Oldest reader/replica watermark | Log or version point that must be retained |
| Recovery duration | Scan and redo/undo duration |
| Redo count / undo count | Recovery workload volume |
| Force latency and failures | Durability latency and errors |
| Incomplete tail bytes | Truncated WAL tail detected |
| Corruption count | Structural/checksum errors detected |

Do not log sensitive payloads in application logs. Log transaction ID, LSN, target file ID, record type, offset, timestamp, and error code for investigation.

Set WAL size limits and backpressure policies. If the WAL cannot be reclaimed because checkpointing is stuck, a replica is lagging, or a transaction is hung, alert and reject new writes before exhausting disk space. Never delete old segments just to free space without verifying retention.

### Protecting the WAL

- Set proper permissions on the WAL; it may contain sensitive data or before/after images.
- If tamper detection is needed, use MACs/signatures with separate key management; checksums only catch accidental errors.
- Back up the WAL together with checkpoints and data generations as a consistent snapshot.
- Test restores periodically; an untested backup does not prove recoverability.
- If the WAL is encrypted, recovery must have access to the corresponding keys.
- Version the WAL format and maintain a migration plan so newer application versions can read older logs as long as required.

## 18. Principles to Remember

- A WAL logs descriptions of changes before modifying data files; this is the write-ahead rule.
- The commit record must be complete and forced before the API confirms durability.
- LSN defines log order; transaction ID groups records of the same transaction.
- Redo logs store after images or redoable operations; undo logs store before images.
- Redo should be idempotent or guarded by applied LSN to avoid duplicating effects.
- Forcing the WAL does not force data files; each storage layer needs an explicit durability policy.
- A WAL supports crash recovery, not automatic atomic multi-file visibility for readers.
- Use reader/writer locks or immutable generation pointers to protect multi-file snapshots.
- Truncate only incomplete tails; a full-length frame with a bad checksum is corruption.
- Publish checkpoints only after corresponding data is durable.
- Never reclaim WAL segments still needed for active transactions, snapshots, replicas, or recovery.
- Serialize WAL appends and LSN assignment via a single writer or proper locking.
- Group commit acknowledges transactions only after the batch force succeeds.
- Use stable transaction IDs to handle uncertain commit outcomes and request retries.
- Test crashes at every write, force, apply, and checkpoint boundary.

## Self-Check Exercises

1. Why must the WAL be written before modifying data files?
2. What does the write-ahead rule require regarding `force` ordering?
3. How do `flush` and `FileChannel.force` differ?
4. How do Transaction ID and LSN differ?
5. Why is an `UPDATE` record insufficient to conclude a transaction committed?
6. How do redo-only, undo-only, and undo/redo logs differ in the images they store?
7. Why is redo using after images generally easier to replay safely than relative increments?
8. If a commit record is forced but data files have not been written yet, what must recovery do?
9. Why does a WAL not automatically prevent a reader from seeing new A alongside old B?
10. How do immutable generations and a current pointer provide atomic visibility?
11. When is recovery permitted to truncate the tail of a WAL?
12. Why should a checksum mismatch on a full-length frame not be automatically truncated?
13. What data must a checkpoint force before publishing?
14. What conditions must be satisfied before reclaiming a WAL segment?
15. How does group commit improve throughput and when may acknowledgements be sent?
16. If forcing the WAL returns an error after commit was appended, how should the caller retry?
17. Why must transaction IDs be retained to handle request retries?
18. Which crash points should be simulated in integration tests?

A WAL turns a sequence of multi-file writes into an analyzable and recoverable procedure. To achieve that, the application must log before data, define commit using a durable record, retain logs long enough, and use a separate mechanism so readers observe files as a single consistent version.
