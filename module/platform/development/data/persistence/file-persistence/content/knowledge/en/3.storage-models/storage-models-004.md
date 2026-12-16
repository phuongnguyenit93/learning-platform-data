# Choosing Replace Writes, In-Place Updates, and Append-Only Writes

When persisting data with files in Java, an important decision is how to modify existing content. An application can create a complete new version and replace the old file, edit a byte region directly inside the file, or preserve existing data and write new records at the end of the file. These three approaches are called **replace writes**, **in-place updates**, and **append-only writes**, respectively.

Each approach has distinct characteristics regarding speed, recoverability, complexity, and multi-process coordination. Choosing the right model helps the application avoid corrupting data mid-write while meeting read, update, and crash-recovery needs. Within file-based persistence in Java, common APIs include Path, Files, FileChannel, and FileLock.

## 1. Three Data Write Models

### Replace Writes: Create a New Version Then Publish

With replace writes, the application does not modify the active file directly. Instead, it creates a temporary file, writes the entire new state into it, validates and syncs the content, and then renames the temporary file to the target file.

For example, **data/settings.json** holds the current configuration. When a user updates multiple settings, the application creates **settings.json.tmp**, writes the full new configuration, and replaces the main file after writing finishes.

Typical workflow:

1. Create parent directories if needed and create a unique temporary file in the same directory as the target file.
2. Write the full new content to the temporary file; handle the write loop until the ByteBuffer is completely consumed.
3. Call FileChannel.force(true) to ask the OS to flush file content and metadata to the storage device.
4. Close the write channel, then request renaming the temporary file to the target file using ATOMIC_MOVE.
5. If publishing fails, keep the main file intact and handle the temporary file per cleanup or investigation policy.

The advantage of this model is that readers usually see a complete version: the old version before the rename and the new version after the rename. It fits moderate-sized state files, configurations, indexes, or snapshots where each update can regenerate the whole file.

In return, every write must create and rewrite the entire file. For very large files or frequent updates to a small field, I/O and temporary storage costs can be high. The application also needs enough space to hold both the old file and the temporary version simultaneously.

### In-Place Updates: Modify Existing Byte Regions Directly

With in-place updates, the application opens the existing file and writes at a specific byte position. Other regions of the file remain untouched. This is useful when the file structure allows fast record positioning, such as a table with fixed-size slots or an index file.

Suppose each record occupies 128 bytes and the n-th record starts at position n times 128. The application can compute the offset and use FileChannel to write just that region without recreating the entire file.

The advantage is writing only the changed data, saving I/O when files are large and structured for random access. However, this model is sensitive to mid-operation failures: if the process stops after writing only part of a record, the region may contain a mix of old and new bytes.

To use it safely, clearly define:

- How offsets and record sizes are calculated; avoid arbitrarily changing lengths without free-space management or indexing mechanisms.
- Locking rules so two threads or two processes do not edit the same region concurrently.
- How corrupted records are detected, such as version numbers, lengths, checksums, or generation numbers.
- How to recover if a write only partially completes; a write-ahead log, alternating dual records, or copy-on-write may be needed.

In-place updates typically suit file structures with stable positions and random-access needs. They are not automatically safe simply because a write call returned successfully.

### Append-Only Writes: Keep Old Records and Add New Records

With append-only writes, the application never modifies previously written records. Every change is represented as a new record at the end of the file. On read, the application processes records sequentially to reconstruct current state or locate needed events.

For example, instead of editing an account balance in a single file, the application can record deposit, withdrawal, and adjustment events into **data/account-events.log**. The balance is calculated by applying events in order.

Advantages of this model:

- Writes are usually simple and sequential; no need to shift existing records.
- Change history is preserved, supporting auditing and state reconstruction.
- Can evolve into a transaction log, event log, or write-ahead log.
- When a failure happens at the end of the file, the application can detect a missing or incomplete trailing record if the format has record framing and integrity checks.

The downside is that the file grows over time. Reading the current state may require replaying many records; thus systems often need snapshots, indexes, or compaction. Append-only writes also do not automatically make each record atomic or durable: a write can be interrupted mid-record, and multiple processes can interleave data without a coordination protocol.

## 2. Comparison and Suitable Scenarios

| Criterion | Replace Writes | In-Place Updates | Append-Only Writes |
|---|---|---|---|
| Modification method | Write new version then rename | Write at existing offset | Append record at the end |
| Old data | Replaced after successful publish | Unupdated regions stay intact | Preserved |
| Access pattern | Full snapshot | Random access | Sequential, historical |
| Write cost | May rewrite the whole file | May write only a small region | Usually appends only new data |
| Main risk | Publishing new version and managing temp files | Partially written records or conflicts | Incomplete trailing record, unbounded file growth |
| Common recovery | Keep old copy or backup snapshot | Journal, checksums, alternating records | Scan frames, handle incomplete tail, replay |
| Examples | Config, state snapshots | Fixed slots, indexes | Event logs, journals, transaction history |

An application can combine all three models. For instance, it appends new events to a journal, periodically creates snapshots using replace writes, and uses an in-place updated index for fast record lookup. At startup, it loads the snapshot and replays events after the snapshot's sequence number.

Do not decide based solely on file size. Consider update frequency, size of changed data, history retention requirements, read speed, number of concurrent writers, recoverability, and the deployment filesystem.

## 3. Replace Writes in Java with Path, Files, and FileChannel

The example below writes content to a temporary file in the same directory, calls force(true), and requests an atomic rename:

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
    Path parent = absoluteTarget.getParent();
    if (parent == null) {
        throw new IOException("Target path has no parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(
            parent, "new-" + absoluteTarget.getFileName(), ".pending");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
                "Filesystem does not support atomic rename", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Creating the temporary file in the same directory increases the likelihood that temp and target reside on the same filesystem, a key condition for atomic renames to be supported. Giving the temporary file a unique name prevents two writes from sharing the same intermediate file.

One thing to verify on the target environment: when using ATOMIC_MOVE while the target exists, replacement behavior depends on the filesystem provider. REPLACE_EXISTING does not turn every filesystem into an atomic replacement mechanism with identical semantics. If the platform does not support the required operation, the application must have a clear policy: fail explicitly, use a new versioned name alongside a separately published manifest/pointer, or accept a tested fallback with lower guarantees.

force(true) requests syncing file contents and metadata. It does not create an absolute guarantee against all hardware failures, storage controller behavior, or OS configurations. Syncing directory metadata after rename also has no portable unified Java API across platforms. Thus, distinguish rename atomicity from full-workflow durability across power loss.

If data is critical, also retain a previous snapshot or a checksummed backup. Backups must be taken from a consistent state; copying a file while a process modifies it can produce an incomplete copy.

## 4. In-Place Updates and Region Locking

The following example updates a fixed-length slot in an existing file. It locks the entire file so cooperating processes following the same protocol do not write concurrently, writes at the given offset, and calls force:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void overwriteFixedSlot(
        Path file, long offset, byte[] record) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
        try (FileLock lock = channel.lock()) {
            long size = channel.size();
            if (offset < 0 || record.length > size
                    || offset > size - record.length) {
                throw new IOException("Slot is outside file bounds");
            }

            ByteBuffer buffer = ByteBuffer.wrap(record);
            long position = offset;
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer, position);
                if (written == 0) {
                    continue;
                }
                position += written;
            }
            channel.force(true);
        }
    }
}
~~~

This example assumes the file already exists and the slot matches record length. In real applications, verify slot size, format, checksum, and version before writing. If updates depend on prior values, reading, computing, and writing must all occur inside the same lock scope to prevent lost updates.

FileLock is managed by the OS; whether it is advisory or mandatory depends on the platform. On many systems, other processes must voluntarily follow the locking protocol. Locks do not replace input validation or protect against programs intentionally writing directly. Locking behavior on network filesystems also depends on platform and deployment configuration.

Within the same JVM, overlapping region lock requests may throw OverlappingFileLockException instead of blocking like an ordinary mutex. If multiple threads in the application access the file, coordinate additionally with ReentrantLock or internal synchronization, then use FileLock for inter-process coordination. All writers, read-modify-write operations, and maintenance tasks must follow the same locking protocol.

Locks prevent cooperating operations from overwriting each other, but they do not make a long record write atomic. If a process stops mid-slot write, content may be partially updated. Reduce risk by storing a checksum and generation number in each slot, writing to one of two alternating slots and picking the latest valid copy on read, or writing a journal before modifying primary data.

If records have variable lengths, in-place updates are more complex. Inserting bytes can shift all subsequent records. This requires an index, free list, fixed-size data pages, or switching to append-only writes with compaction.

## 5. Append-Only Writes with Record Framing and Checksums

Never simply append arbitrary strings to the end of a file and hope later reads can split them cleanly. An append-only format needs explicit record boundaries. A simple frame might contain:

~~~text
+----------------+----------------------+----------------+
| Payload length | Payload              | CRC32C         |
| 4 bytes        | N bytes              | 4 bytes        |
+----------------+----------------------+----------------+
~~~

In larger systems, record frames can add a magic number, format version, sequence number, event type, transaction ID, and commit marker. Bounded length detects corrupted data before allocating memory; checksums identify corrupted or truncated payloads.

The following example appends a record with length and CRC32C. CRC32C is available since Java 9; on Java 8, select a compatible algorithm or library:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.CRC32C;

static final int MAX_RECORD_BYTES = 1024 * 1024;

static void appendRecord(Path file, byte[] payload) throws IOException {
    if (payload.length > MAX_RECORD_BYTES) {
        throw new IOException("Record exceeds size limit");
    }

    CRC32C checksum = new CRC32C();
    checksum.update(payload, 0, payload.length);

    ByteBuffer frame = ByteBuffer.allocate(4 + payload.length + 4);
    frame.putInt(payload.length);
    frame.put(payload);
    frame.putInt((int) checksum.getValue());
    frame.flip();

    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        try (FileLock lock = channel.lock()) {
            channel.position(channel.size());
            while (frame.hasRemaining()) {
                channel.write(frame);
            }
            channel.force(true);
        }
    }
}
~~~

The lock is held while reading file size, seeking to the end, and writing the frame. Thus, cooperating processes following the lock do not interleave records in the same region. If the application uses only one writer process, a dedicated writer thread or centralized write queue is often simpler.

A concurrent reader may still observe a partially written record without coordination. Readers must read by frame, verify length and checksum, and accept only complete records; if a consistent snapshot is needed, readers must coordinate locks or bound reads to a confirmed offset. Never assume a single write call always writes the entire buffer.

## 6. Recovering from Interrupted Writes

Each model requires its own recovery strategy:

| Model | Failure Signs | Common Handling |
|---|---|---|
| Replace writes | Leftover temp file, old main file, or new main file | Validate main file; discard or retain temp file for investigation if unpublished; restore from valid snapshot if needed |
| In-place updates | Slot has bad checksum, invalid version, or mismatched data | Read journal to redo/undo; select alternating slot with valid checksum and generation; restore from backup if unrepairable |
| Append-only writes | Trailing frame missing bytes, length out of bounds, or bad checksum | Scan from start, locate last valid offset; handle partially written tail per policy; replay valid records |

For append-only files, recovery can follow these steps:

1. Open the file for reading and take an exclusive lock if file repair is needed.
2. Read headers sequentially, verifying length is non-negative and within bounds.
3. Verify enough bytes remain for payload and checksum.
4. Recompute checksum; if valid, record the end offset of the record.
5. Upon encountering an incomplete tail, stop at the last valid record. Only truncate the tail after confirming it is a partially written final record and policy permits discarding it.
6. If an error occurs in the middle of the file, treat it as serious data corruption; do not silently truncate everything after it, as that can lose many valid transactions.

When using a journal to protect in-place updates, the write-ahead principle is to write recovery info to the journal and sync the journal before writing primary data pages. The journal should carry sequence numbers or transaction IDs to determine which records are committed, applied, and safe to replay. Replay operations must be idempotent or able to detect already-applied transactions to avoid double-applying adjustments.

## 7. Snapshots, Compaction, and Backups

Append-only writes preserve history but cause files to grow continuously. A common pattern is creating periodic snapshots:

- Pick a completed sequence number, such as N.
- Build application state up through record N.
- Write the new snapshot using replace writes and validate the snapshot.
- Only after the snapshot is published and verified recoverable, consider compacting the journal up to the portion after N.
- Retain enough metadata to know which sequence number the snapshot corresponds to and where the journal resumes.

Never delete the journal before the new snapshot is written and verified. If deleted early and the process crashes, the application can lose both history and aggregated state. When readers are active, compaction also needs coordination so readers do not hold offsets into a file that was just replaced or truncated.

Backups are a separate layer of protection. Snapshots speed up startup or reduce journal replay volume; backups recover when files or storage devices are lost, corrupted, or accidentally deleted. A copy on the same drive does not protect against all drive failures. Periodically test backups by restoring, verifying checksums, and confirming the application can read restored data.

## 8. Choosing a Model for a Feature

Start from how the data is used:

- If each update produces a complete, moderately sized state and reads mostly load the full state, replace writes are usually easy to understand and recover.
- If the file is large, records have stable positions and sizes, and the application reads or edits small regions, in-place updates can save I/O—at the cost of investing in locks, checksums, and recovery.
- If you need history, sequential writes, auditing, or change replay, append-only writes usually fit well. You need framing, checksums, recovery rules, and a snapshot/compaction plan.
- If multiple processes write concurrently, define a locking protocol obeyed by all parties or route writes through a single writer. Do not rely on assuming appends or single writes cannot interleave.
- If data is high-value, combine the write model with integrity verification, backups, and fault testing. No write model alone replaces all those protection layers.

Example for an order management application: configuration files can use replace writes; a fixed-slot index can use in-place updates under locks; order creation, payment, and refund events can be appended to a journal. Periodic snapshots speed up state recovery, while independent backups recover from primary data loss.

## 9. Testing Critical Scenarios

Do not test only successful writes. Proactively test:

- **Replace writes:** stop the process before temp write finishes, after force, right before move, and right after move; verify the main file always remains in an identifiable and recoverable state.
- **In-place updates:** inject failure mid-slot write; run two concurrent updaters; test locks, checksums, generations, and recovery.
- **Append-only writes:** stop the process between header, payload, and checksum; verify readers detect the incomplete tail; test bad checksums and invalid lengths.
- **Resources:** test disk full, missing write permissions, directory permission changes, or files deleted while running.
- **Concurrency:** run multiple writers, readers, and compaction tasks; verify no lost records, duplicate sequence numbers, or inconsistent snapshot reads.
- **Recovery:** restore from backup into a clean directory, verify checksums, record counts, and business state after loading.

Testing by throwing IOException in code is helpful but does not fully simulate power loss or OS process termination. For critical data, run crash/restart tests on the target filesystem and deployment environment. Document platform limitations clearly, especially when using network drives, container volumes, or devices with separate write caches.

## Conclusion

Replace writes fit publishing complete states; in-place updates fit editing stable data regions backed by locking, verification, and recovery mechanisms; append-only writes fit preserving history and sequential logging. The right choice depends on how the application reads and modifies data, writer concurrency, recovery requirements, and filesystem characteristics. Combining the right write model with force, locks, checksums, snapshots, and backups keeps data durable when failures occur.
