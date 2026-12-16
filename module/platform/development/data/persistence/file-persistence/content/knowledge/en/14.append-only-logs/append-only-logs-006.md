# Handling Multiple Writers Without Assuming Every Append Is Atomic

## Lesson Objectives

An append-only log is often shared by multiple threads or multiple processes. Each writer wants to append a record to the end of the file without modifying preceding records. Appending may look simple, yet a single `write` call is not implicitly equivalent to an atomic transaction. A writer can write partially, multiple write calls can interleave, a process can stop mid-record, and two processes can compute the same end-of-file position and overwrite each other.

In the DATA_PERSISTENCE_FILE_PERSISTENCE module, append-only logs are commonly used for audits, journals, events, checkpoints, or change histories. If multiple writers do not coordinate, the file can end up with interleaved record bytes, lost records, out-of-order sequences, or an incomplete tail. The application must explicitly define who is allowed to write, how append operations are serialized, how record boundaries are verified, and how recovery works after a crash.

This lesson covers:

- Why an append cannot be assumed atomic by default.
- Differences between appending within one JVM and appending across multiple processes.
- Single-writer, in-JVM locking, and inter-process `FileLock`.
- Record framing using magic, version, length, and checksum.
- How to write a complete frame and sync data.
- How to handle sequences, retries, and ambiguous write outcomes.
- Recovering an incomplete tail and distinguishing mid-file errors.
- Throughput options such as queues, group commit, and segments.
- How to test concurrency, crashes, and recovery.

Java examples in this lesson use Java 11 or later.

## 1. Append Does Not Mean Atomic Record

An append operation only describes the intent to write bytes at the end of a file. It does not by itself define record boundaries, guarantee that a multi-byte record appears completely, or coordinate independent writers.

For example, two writers write concurrently:

~~~text
Writer A: [HEADER-A][PAYLOAD-A][CRC-A]
Writer B: [HEADER-B][PAYLOAD-B][CRC-B]
~~~

If the writes are split and interleaved, the file can become:

~~~text
[HEADER-A][HEADER-B][PAYLOAD-A][PAYLOAD-B][CRC-A][CRC-B]
~~~

The reader can no longer tell which bytes belong to which record.

Three issues must be separated:

- **Append position:** when does the writer determine the end-of-file offset?
- **Non-interleaving:** can bytes from one record be interrupted by another writer?
- **Durability:** when is data synced sufficiently for the application to acknowledge success?

A solution that addresses only the append position does not necessarily solve the other two issues.

## 2. APPEND Behavior Is System-Dependent

Java NIO provides `StandardOpenOption.APPEND` to open a file in append mode. When using this mode, write operations are directed toward the end of the file. However, the Java documentation explicitly notes that whether positioning to the end and writing bytes occur as a single atomic operation is system-dependent and not guaranteed to be portable.

Even if a single `write` call on a specific operating system behaves as an atomic append up to a certain size, an application should never generalize that into a guarantee for:

- Multiple `write` calls forming a single record.
- Multiple `FileChannel`s or multiple processes.
- Files on network filesystems.
- Buffering at the `Writer` or library layer.
- Records larger than the platform's atomic write limit.
- Crashes or power loss mid-write.

Never rely on the assumption that a single `write` call writes the entire `ByteBuffer`. `FileChannel.write` can write fewer bytes than remaining; the caller must keep writing until the buffer is exhausted.

## 3. Multiple Writers in the Same JVM

Threads within the same JVM can share a `FileChannel` or open multiple channels to the same path. Synchronizing a method on an object only protects threads sharing that exact object.

For example:

~~~java
synchronized void append(byte[] record) throws IOException {
    channel.write(ByteBuffer.wrap(record));
}
~~~

This coordinates only threads calling the same instance. If another class opens its own channel and writes directly, the instance monitor does not protect that operation.

Similarly, two repository instances with two separate `ReentrantLock`s do not coordinate with each other even if they point to the same file.

Determine the sharing scope:

| Approach | Protected Scope |
|---|---|
| `synchronized` on an instance | Threads sharing the same instance |
| `static synchronized` or static lock | Threads within the same class loader/JVM |
| Shared `ReentrantLock` | Threads receiving the same lock object |
| `FileLock` | Processes adhering to the same file-locking protocol |
| Single writer thread | Requests submitted through the same writer queue |

If the application has multiple instances, use a shared `LockManager` keyed by log path or a single writer service.

## 4. Multiple Processes Writing to One File

In-JVM locks cannot prevent another process from writing to the same file. An application might have two instances, a batch job, or a maintenance tool appending to the log simultaneously.

Dangerous scenario:

1. Process A reads the file size as 10,000 bytes.
2. Process B also reads the file size as 10,000 bytes.
3. A writes a record at offset 10,000.
4. B also writes at offset 10,000.
5. One writer's data can overwrite or interleave with the other's.

With multiple processes, an OS-level coordination mechanism or a single-writer architecture is needed. `FileLock` is an option in Java NIO, provided you understand its advisory nature, lock scope, and filesystem behavior.

## 5. Choosing a Writer Model

There are three common models.

| Model | How It Works | Suitable When |
|---|---|---|
| Single writer thread | All requests enqueue records into one queue; only one thread writes the log | Multiple threads in one JVM |
| Shared lock | Each writer acquires the same JVM lock and `FileLock` before appending | Multiple processes access the log |
| Per-writer segment | Each writer writes to its own segment file; readers merge via metadata | High throughput where merging is acceptable |

A single writer is usually the easiest to control within one process. It centralizes record ordering, sequences, buffering, flushing, and error handling in one place.

A shared lock can be simpler when multiple processes must share one log, though it increases wait times and requires every writer to obey the same protocol.

Per-writer segments reduce contention on a single file. In exchange, the system needs a manifest, segment naming rules, merge ordering, and cleanup.

No model guarantees durability on its own. Even with a single writer, framing, checksums, `force`, and recovery are still required.

## 6. Single-Writer Queue

Within a JVM, request threads can push payloads into a `BlockingQueue`. One writer thread pulls items, builds frames, and writes sequentially.

~~~text
Request threads
   |    |    |
   v    v    v
+------------------+
| BlockingQueue    |
+------------------+
          |
          v
+------------------+
| Single writer    |
| assign sequence  |
| encode frame     |
| append + force   |
+------------------+
          |
          v
      append.log
~~~

Advantages:

- Only one thread operates on the log.
- Record ordering is determined at the writer.
- Individual requests do not need to acquire multiple locks.
- Multiple records can be batched into a single `force`.
- Easy to apply backpressure when the queue is full.

Specify when a request is acknowledged:

- Acknowledge on enqueue: confirms only request receipt, not durability.
- Acknowledge after write: data has been handed to the channel, not guaranteed durable across power loss.
- Acknowledge after force: stronger confirmation within provider and hardware capabilities.
- Acknowledge after group commit: all requests in the batch are acknowledged after the batch `force` succeeds.

The queue must have bounded capacity. An unbounded queue can cause the heap to grow continuously when request rate exceeds write rate. When the queue is full, the application must block, reject, or apply bounded backpressure.

## 7. In-JVM Lock and FileLock

If multiple processes write concurrently, a protocol typically has two lock layers:

1. A JVM lock to coordinate threads within the same process.
2. A `FileLock` on a stable lock file to coordinate across processes.

The acquisition order must be consistent. For example:

~~~text
JVM ReentrantLock
        |
        v
OS FileLock
        |
        v
Read current log size
        |
        v
Write complete frame
        |
        v
force(true)
        |
        v
Release FileLock
        |
        v
Release JVM lock
~~~

Every writer must acquire locks in the exact same order. If one code path acquires `FileLock` first and waits for the JVM lock while another acquires the JVM lock first and waits for `FileLock`, the two layers can deadlock.

`FileLock` is typically advisory on many operating systems: only processes obeying the protocol coordinate. Locking capability and semantics on network filesystems can differ from local filesystems. Test in your deployment environment.

## 8. Using a Separate Lock File

Use a stable lock file alongside the log:

~~~text
logs/
  events.log
  events.log.lock
~~~

Writers lock the entire region of `events.log.lock`. Once locked, the writer opens `events.log`, reads the current size, and writes the record.

All processes must configure the exact same canonicalized lock path. Two different paths caused by symbolic links, mount aliases, or mismatched configs can create two separate lock files supposedly protecting the same log. Never let requests choose the lock path.

Do not delete the lock file after unlocking. If process A still holds a lock on the old file object while process B deletes and creates a new file with the same name, process C may lock the new file object. Then A and C believe they share the same lock path while actually locking two different objects.

The lock file must remain stable throughout the store's lifecycle. Directory permissions must prevent untrusted actors from replacing or deleting it.

## 9. FileLock Does Not Replace In-JVM Locks

`FileLock` has several important properties:

- Locks are bound to a byte range of a file.
- Locks can be held across processes as supported by the OS.
- Locks are typically released when the channel closes or the process exits.
- Two overlapping lock regions within the same JVM can throw `OverlappingFileLockException` rather than making the second thread wait.
- Advisory/mandatory behavior and filesystem semantics are platform-dependent.

Therefore, if multiple threads in the same JVM request the same `FileLock` region, a shared JVM lock must queue them first. Otherwise, threads may encounter `OverlappingFileLockException`.

Example opening a lock channel:

~~~java
try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock ignored = lockChannel.lock()) {

    // Perform appends only inside this locked region.
}
~~~

Every process must use the exact same lock path and corresponding lock region. If one writer writes directly without acquiring `FileLock`, the protocol no longer protects the log.

## 10. Defining Record Boundaries with Framing

An append-only log should not simply concatenate JSON strings or text lines without rules to detect truncated records. Readers need to know where a record starts, how long its payload is, and how to detect corrupted data.

A binary frame can include:

~~~text
+----------+---------+------------+---------+-------------+
| Magic    | Version | Length     | Payload | CRC32C      |
| 4 bytes  | 2 bytes | 4 bytes    | N bytes | 4 bytes     |
+----------+---------+------------+---------+-------------+
~~~

Meaning:

- Magic identifies the log type and helps detect misalignment.
- Version specifies how to interpret the header and payload.
- Length specifies the exact payload byte count.
- Payload holds the serialized record.
- CRC32C detects truncated records or unintended alterations.

The format must specify byte order, maximum payload limit, checksum calculation, and how unsupported versions are handled. Do not rely on the machine's default charset; if the payload is text, encode it as UTF-8.

## 11. Creating Frames with CRC32C in Java

The following example builds a frame with a fixed header and CRC32C checksum. The CRC is computed over `magic`, `version`, `length`, and `payload`, excluding the final CRC field itself.

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

final class LogFrame {
    static final int MAGIC = 0x4A4C4F47;
    static final short VERSION = 1;
    static final int HEADER_BYTES = 10;
    static final int TRAILER_BYTES = 4;
    static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;

    static byte[] encode(byte[] payload) {
        if (payload == null) {
            throw new IllegalArgumentException("Payload must not be null");
        }
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Payload exceeds limit");
        }

        int totalBytes = Math.addExact(
            HEADER_BYTES + TRAILER_BYTES,
            payload.length
        );

        ByteBuffer buffer = ByteBuffer.allocate(totalBytes)
            .order(ByteOrder.BIG_ENDIAN);

        buffer.putInt(MAGIC);
        buffer.putShort(VERSION);
        buffer.putInt(payload.length);
        buffer.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(buffer.array(), 0, buffer.position());
        buffer.putInt((int) crc.getValue());

        return buffer.array();
    }

    private LogFrame() {
    }
}
~~~

CRC32C is a checksum for detecting accidental corruption, not an authentication signature against attackers. If protection against intentional tampering is required, use an HMAC or digital signature with separately managed keys.

Payloads should be serialized deterministically. If serializing the same record twice produces different bytes due to field ordering or unstable charsets, the checksum will still be valid for each write, but comparison or deduplication becomes harder.

## 12. Writing a ByteBuffer Completely

Never assume one `FileChannel.write` call consumes the entire buffer. Loop until no bytes remain in the buffer:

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

For blocking file channels, writes normally make progress, yet the loop is still required to handle partial writes. If no progress is made, raise an error so the caller can recover instead of looping indefinitely.

When a record is written using multiple `write` calls, the lock must be held across all of them. Releasing the lock between writing the header and the payload allows another writer to interleave a frame in between.

## 13. Example Append with JVM Lock and FileLock

The example below assumes all threads in the JVM share the same appender instance or the same `ReentrantLock` for that log path. Other processes use the same lock file. Each append builds a complete frame before acquiring the lock; the frame in this example does not carry a global sequence.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class MultiProcessAppender {
    private final Path logPath;
    private final Path lockPath;
    private final ReentrantLock jvmLock;

    MultiProcessAppender(Path logPath, ReentrantLock sharedJvmLock) {
        this.logPath = logPath.toAbsolutePath().normalize();
        this.lockPath = this.logPath.resolveSibling(
            this.logPath.getFileName().toString() + ".lock"
        );
        this.jvmLock = sharedJvmLock;
    }

    void append(byte[] payload) throws IOException, InterruptedException {
        byte[] frame = LogFrame.encode(payload);
        Files.createDirectories(logPath.getParent());

        jvmLock.lockInterruptibly();
        try (FileChannel lockChannel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
             FileLock ignored = lockChannel.lock();
             FileChannel logChannel = FileChannel.open(
                    logPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE)) {

            // Recovery must run under the same lock before appending a new record.
            recoverTail(logChannel);
            logChannel.position(logChannel.size());
            writeFully(logChannel, ByteBuffer.wrap(frame));
            logChannel.force(true);
        } finally {
            jvmLock.unlock();
        }
    }
}
~~~

Key aspects of this example:

- The frame is encoded before acquiring locks since it does not yet depend on a global sequence.
- The JVM lock is acquired before `FileLock` so threads in the same JVM queue up.
- `FileLock` is held from reading the size through writing and forcing.
- The end-of-file position is read after acquiring `FileLock`.
- The log channel is not opened with `TRUNCATE_EXISTING`.
- Locks are released in all cases via `try-with-resources` and `finally`.

`recoverTail` is the routine described in section 19. For simplicity and safety, a baseline implementation can scan the entire log under the lock before each append; this cost grows with log size. Larger systems should segment the log or maintain a verified tail checkpoint to bound the scan range. Never skip recovery after another process's crash just because the current process never saw an `IOException`.

This is a foundational example. Real applications must run tail recovery on startup and after ambiguous write failures before allowing further appends. If the log has a global sequence, the sequence must be assigned under the same lock based on the verified tail or an equivalent commit protocol.

If multiple appender instances in the same JVM use two separate `ReentrantLock`s, `FileLock` may throw `OverlappingFileLockException`. Inject the same lock object per log path or use a centralized `LockManager`. The example also assumes the lock file is not deleted/replaced and all writers obey the protocol.

## 14. Why Must Size Be Read After Acquiring the Lock?

If a writer reads `size` before locking, two writers can both observe the same offset. Therefore, the order must be:

1. Acquire the JVM lock.
2. Acquire `FileLock`.
3. Open or access the log.
4. Read the current `size`.
5. Set `position` to `size`.
6. Write the entire frame.
7. Call `force` if durability is required.
8. Release `FileLock`, then the JVM lock.

Do not keep a cached offset in memory for all appends when multiple processes exist. A cached offset can become stale because another writer or a recovery tool modified the file.

If using `StandardOpenOption.APPEND` together with locking, you still must understand the provider's append behavior. Using `position(size)` after locking keeps the flow explicit, provided every writer follows the same lock protocol.

## 15. Sequences and Commit Ordering

Sequences help readers detect duplicate, missing, or out-of-order records. However, sequences must reflect commit order, not merely request arrival order.

If two threads grab sequences from an `AtomicLong` before acquiring `FileLock`, the thread getting sequence 10 may be delayed while the thread getting sequence 11 writes first. The log will then have non-increasing sequences even though both records are valid.

If a global sequence is required:

- Assign the sequence after acquiring all writer locks.
- Read the next sequence from the verified tail or durable metadata with a commit protocol.
- Never use a per-process `AtomicLong` as a global sequence source.
- Specify how to handle overflow and sequence reuse after a restore.
- If a record was written but the client missed the ack, retries must carry an operation ID for deduplication.

A separate sequence file also requires transactional coordination with the log. Incrementing the sequence file before appending and crashing can leave a gap. Appending first and crashing before updating the sequence file can cause sequence reuse next time. Choose one source of truth or use a manifest/generation with an explicit commit.

## 16. force and When to Acknowledge Success

Finishing writes to `FileChannel` does not mean data will survive power loss. `FileChannel.force(true)` requests the provider to sync file content and metadata within platform capabilities.

For an append-only log:

- If best-effort suffices, you can `force` periodically and accept losing a window of recent records on crash.
- If durable confirmation is required per record, call `force` before returning success.
- If using group commit, acknowledge records in the batch only after the batch `force` completes.
- Hold the lock during writing and forcing so another writer cannot slip in before the previous record reaches the protocol's commit state.

`force(true)` is not a portable guarantee across all directory metadata, hardware caches, or network filesystems. For newly created files, directory entry durability may need platform-specific handling. Define the durability contract according to your actual OS and filesystem.

## 17. Write Failures and Ambiguous Outcomes

Suppose the writer wrote the entire frame, but `force` throws `IOException`. The caller does not know for sure whether the record is durable. Likewise, a process can write successfully and die before sending a response to the request.

This is an ambiguous outcome. Blindly retrying can create duplicate records.

How to handle this:

- Every business operation has a unique operation ID.
- Readers or recovery can detect operation IDs that were already committed.
- Retries use the same operation ID to deduplicate.
- If write/force fails, mark the appender as needing recovery before the next append.
- Do not increment the in-memory sequence and continue without verifying the tail.
- Record the error and ambiguous commit status so callers can query it later.

Business-level exactly-once requires idempotency or deduplication. An append-only file alone does not provide exactly-once semantics for client requests.

## 18. Records Truncated at the End of the File

A crash can happen after writing the header and part of the payload. On startup, the reader sees the final frame lacks enough bytes.

For example:

~~~text
[valid FRAME-1][valid FRAME-2][HEADER-3][partial PAYLOAD-3]
~~~

If the header's length indicates frame 3 needs more bytes yet EOF occurs early, this is an incomplete tail. Recovery can truncate back to the starting offset of frame 3 after verifying all preceding frames.

Do not apply the same handling to a checksum error in the middle of the file. A bad checksum may indicate corruption, bit rot, or hardware failure. Automatically truncating from that point onward can discard many valid subsequent records.

## 19. Recovery Procedure Under an Exclusive Lock

Recovery must use the same locking protocol as writers:

1. Acquire the JVM lock.
2. Acquire the exclusive `FileLock`.
3. Scan the log from offset 0 or a verified checkpoint.
4. Validate magic, version, length, and payload bounds.
5. Identify the last complete frame.
6. If only the tail lacks bytes, truncate back to the last valid frame boundary.
7. Call `force(true)` after truncating.
8. If a checksum fails or a header is invalid mid-log, halt and transition to investigation/quarantine procedures.
9. Update sequence/index state from verified data.
10. Release locks before allowing new writers to proceed.

Never let cleanup or writers run concurrently with recovery. If a writer appends while recovery is calculating offsets, truncation could delete newly written records.

### Error Classification

| State | Action |
|---|---|
| EOF within the final header | Incomplete tail; truncate to start of last frame |
| EOF within the final payload/trailer | Incomplete tail; truncate to start of last frame |
| Invalid CRC32C on the last frame despite full length | Corruption or torn data; preserve evidence and handle per policy |
| Invalid magic/version at any position | Stop scan; do not automatically trim subsequent data |
| Length exceeds bounds | Reject record and investigate |
| Duplicate or decreasing sequence | Protocol violation detected; do not reorder automatically |
| Duplicate operation ID | Deduplicate or flag retry per business rules |

### Code for Recovering an Incomplete Tail

The example below uses the `LogFrame` format from section 11 and the `readFully` helper from section 20. It auto-truncates only when EOF proves the final frame lacks enough bytes. Bad headers or CRC mismatches halt recovery to preserve corruption evidence.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.util.zip.CRC32C;

static void recoverTail(FileChannel channel) throws IOException {
    long size = channel.size();
    long offset = 0;

    while (offset < size) {
        long remaining = size - offset;

        if (remaining < LogFrame.HEADER_BYTES) {
            truncateTail(channel, offset);
            return;
        }

        ByteBuffer header = ByteBuffer.allocate(LogFrame.HEADER_BYTES)
            .order(ByteOrder.BIG_ENDIAN);
        if (!readFully(channel, header, offset)) {
            truncateTail(channel, offset);
            return;
        }

        header.flip();
        int magic = header.getInt();
        short version = header.getShort();
        int payloadLength = header.getInt();

        if (magic != LogFrame.MAGIC
                || version != LogFrame.VERSION
                || payloadLength < 0
                || payloadLength > LogFrame.MAX_PAYLOAD_BYTES) {
            throw new IOException("Invalid log header at offset " + offset);
        }

        long frameLength = (long) LogFrame.HEADER_BYTES
            + payloadLength + LogFrame.TRAILER_BYTES;

        if (remaining < frameLength) {
            truncateTail(channel, offset);
            return;
        }

        ByteBuffer frame = ByteBuffer.allocate((int) frameLength);
        if (!readFully(channel, frame, offset)) {
            truncateTail(channel, offset);
            return;
        }

        byte[] bytes = frame.array();
        CRC32C crc = new CRC32C();
        crc.update(bytes, 0, bytes.length - LogFrame.TRAILER_BYTES);

        int storedCrc = ByteBuffer.wrap(
                bytes,
                bytes.length - LogFrame.TRAILER_BYTES,
                LogFrame.TRAILER_BYTES)
            .order(ByteOrder.BIG_ENDIAN)
            .getInt();

        if (storedCrc != (int) crc.getValue()) {
            throw new IOException("CRC32C mismatch at offset " + offset);
        }

        offset += frameLength;
    }
}

static void truncateTail(FileChannel channel, long validEnd)
        throws IOException {
    channel.truncate(validEnd);
    channel.force(true);
}
~~~

This method must run while holding the JVM lock and `FileLock`. It scans the entire file, making it a simple, verifiable baseline; for large logs, use segments or a verified tail checkpoint to avoid rescanning all data before every append. Do not auto-truncate on CRC mismatch, even on the last frame, because that error does not prove the cause was merely a mid-write crash.

## 20. Illustrating Frame Reads by Offset

Readers should use positional reads or manage their own `FileChannel`. The following function reads full bytes at an offset and returns `false` if EOF is reached before the buffer fills:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static boolean readFully(
        FileChannel channel,
        ByteBuffer buffer,
        long offset) throws IOException {

    long position = offset;

    while (buffer.hasRemaining()) {
        int read = channel.read(buffer, position);

        if (read < 0) {
            return false;
        }
        if (read == 0) {
            throw new IOException("Log read made no progress");
        }

        position += read;
    }

    return true;
}
~~~

When scanning:

1. Read the fixed header.
2. Parse `length` after verifying magic and version.
3. Reject negative lengths or lengths exceeding `MAX_PAYLOAD_BYTES`.
4. Compute total frame length using safe arithmetic.
5. Check remaining bytes in the file.
6. Read the full frame and verify CRC.
7. Only after the frame is valid, advance the offset to the next record.

Readers must never allocate buffers based on an unvalidated length. A corrupted length could cause the application to allocate enormous amounts of memory.

## 21. Why Must the Lock Be Held Across the Entire Record?

If a writer locks only to read the offset and releases it before finishing the write, another writer can write to the same position or interleave mid-frame.

If a writer locks each individual `write` call separately, writes from two records can still interleave. Thus, the lock must enclose:

- Determining the append position.
- Assigning the sequence, if any.
- Writing the entire frame.
- Calling `force` per durability contract.
- Updating required commit metadata.

If `force` takes too long, contention increases. In that case, consider a single-writer queue or group commit rather than shortening the critical section in a way that breaks consistency.

## 22. Group Commit and Throughput

Group commit bundles multiple records into one batch:

1. The writer thread pulls a batch of requests.
2. Assigns sequences in queue order.
3. Encodes each frame.
4. Concatenates frames into a buffer or writes sequentially.
5. Writes the whole batch.
6. Calls `force` once.
7. Completes all futures in the batch.

The benefit is fewer `force` calls and higher throughput. In exchange, the first request in a batch waits longer for batch assembly. If the process crashes before `force`, unacknowledged records can be lost.

Specify:

- Maximum batch size by bytes and record count.
- Maximum batch collection window.
- Queue capacity and backpressure.
- How mid-batch errors are handled.
- Which futures complete after `force`.
- How recovery handles a partial batch at the end of the file.

Never return a durable ack before the batch `force` completes if the API promises durable data.

## 23. Splitting into Segments Instead of One Unbounded File

When a log grows large, split it into segments:

~~~text
logs/
  segment-000001.log
  segment-000002.log
  segment-000003.log
  CURRENT
  writer.lock
~~~

A new segment is created when the current segment reaches a size threshold or a time policy.

Advantages:

- Recovery only needs to scan the open segment or unsealed segments.
- Backups, archiving, and retention operate on smaller units.
- Bounds individual file sizes.
- Allows independent segments per writer that are merged later.

A manifest or `CURRENT` pointer must identify which segments are sealed and which is active. Do not simply pick the segment with the largest filename if that segment might have been created but not yet committed.

When rotating segments, a protocol is needed to publish the new segment and keep the old one consistent. `FileLock` must still enclose operations modifying segment metadata if multiple processes write.

## 24. Per-Writer Logs and Merging

If a global lock becomes a bottleneck, give each writer or partition its own segments:

~~~text
logs/
  writer-A/
    segment-0001.log
  writer-B/
    segment-0001.log
  writer-C/
    segment-0001.log
~~~

This reduces append contention. However, global ordering across writers is no longer automatic.

If global ordering is needed, sequences must be issued by a coordinator or by timestamps/causal metadata with explicit rules. Timestamps alone do not guarantee commit order due to clock skew and time resolution.

If business logic only requires ordering per partition, you can maintain local sequences per writer and merge by partition when reading.

## 25. Error Control and Observability

A multi-writer append system should measure:

- Active writer and process counts.
- JVM lock wait time.
- `FileLock` wait time.
- Frame write duration.
- `force` duration.
- Partial write or I/O error counts.
- Tail recovery counts.
- Truncated byte counts.
- Checksum mismatch counts.
- Queue depth and backpressured request counts.
- Retry and duplicate operation ID counts.
- Log and segment sizes.

Diagnostic logs should include process ID, thread name, operation ID, segment ID, and offset. Do not log sensitive payloads.

If `FileLock` wait time rises, a writer may be holding the lock too long or a process may be hung. If tail recoveries occur frequently, investigate crashes, hardware errors, or improper shutdown procedures.

## 26. Testing Multiple Writers

Tests must run multiple threads and, if supported by the protocol, multiple processes. Afterward, read the entire log and verify:

- Total record count equals the count of records acknowledged as successful.
- Every frame has valid magic/version/length.
- Every frame's CRC32C matches.
- No extra bytes exist between frames.
- Sequences increase per protocol, if applicable.
- Operation IDs are not duplicated outside policy.
- Decoded payloads match submitted payloads.
- No records have interleaved bytes.

A test checking only line counts or file size is insufficient. The log can have the exact right byte count while records are corrupted and mixed together.

## 27. Testing Crashes and Recovery

Use fault injection to stop writers at various points:

| Stop Point | Expected Verification Outcome |
|---|---|
| Before acquiring lock | No new bytes |
| After acquiring `FileLock`, before write | Lock is released when process dies |
| After partial header | Recovery detects incomplete tail |
| After header and partial payload | Recovery truncates to start of last frame |
| After payload, before CRC | Incomplete frame |
| After full frame, before force | Record may exist, but durability was not acknowledged |
| After force, before response | Retries must deduplicate by operation ID |
| During group commit | Only records in a forced batch are acknowledged |
| During segment rotation | `CURRENT`/manifest must select a valid segment |
| Two processes appending concurrently | No interleaved frames if both follow the lock protocol |

Beyond unit tests, run integration tests launching two separate processes writing to a temporary directory. Test on a filesystem matching production, because `FileLock` and `force` can have platform-specific differences.

## 28. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming `APPEND` is always atomic | Records may interleave or be partially written | Use writer protocol and framing |
| Using `synchronized` on a single instance only | Other instances or processes still write | Use a shared lock or single writer |
| Reading `size` before acquiring the lock | Two writers use the same offset | Read `size` inside the locked region |
| Calling `write` once and assuming all bytes wrote | Partial writes leave incomplete frames | Loop until `ByteBuffer` is exhausted |
| Releasing lock between header and payload | Record gets interleaved by another writer | Hold lock across the entire frame |
| Using `FileLock` without a JVM lock | `OverlappingFileLockException` in the same JVM | Coordinate with a JVM lock first |
| Deleting lock file after unlocking | Processes may lock two different file objects | Keep the lock file stable |
| Assigning sequence before locking | Sequence does not reflect commit order | Assign sequence inside the lock |
| Retrying after `IOException` without deduplication | Duplicate records | Operation IDs and recovery |
| Appending after a corrupted tail | Reader loses framing sync | Run recovery before the next write |
| Truncating on every CRC mismatch | May delete valid data after the corrupted region | Auto-repair only byte-incomplete tails per policy |
| Forcing every record without measuring | Low throughput | Measure and consider group commit |

## 29. Implementation Process

When designing an append-only log with multiple writers, follow this order:

1. Identify all processes and threads that may write to the same log.
2. Choose single writer, shared lock, or per-writer segments.
3. Define record framing with magic, version, length, and checksum.
4. Specify maximum payload size and byte order.
5. Canonicalize the lock path and `FileLock` scope.
6. Use a shared JVM lock for threads within the same process.
7. Acquire `FileLock` before reading size or assigning sequences.
8. Write the complete frame within one critical section.
9. Call `force` per the durability contract before returning a durable ack.
10. Generate operation IDs to handle ambiguous retries.
11. Recover the tail under the same locking protocol before appending again.
12. Never auto-truncate mid-log corruption.
13. Measure contention, `force` latency, and recovery.
14. Test multiple threads, multiple processes, crashes, and restores.
15. If throughput falls short, consider a single-writer queue, group commit, or segments.

## Design Checklist

Before putting an append-only log into operation, confirm:

- Have all writers in the JVM and external processes been identified?
- Do all writers use the exact same protocol?
- Is `APPEND` mistakenly assumed to provide atomic records?
- Does each frame have magic, version, length, and checksum?
- Is `length` bounded before allocating memory?
- Does the writer loop `write` until the buffer is exhausted?
- Is the end-of-file position read after acquiring the lock?
- Do the JVM lock and `FileLock` have a consistent acquisition order?
- Is the lock file kept stable?
- Are sequences assigned inside the lock?
- Does `force` complete before a durable ack?
- Does an `IOException` force the appender to require recovery before the next write?
- Is an incomplete tail distinguished from mid-log corruption?
- Do retries carry an operation ID for deduplication?
- Are multi-process writes and crashes tested on the target filesystem?
- Do queues, group commits, and segments have explicit resource limits?

## Conclusion

Append-only does not mean each write is automatically atomic. Multiple writers must coordinate to determine positions, prevent byte interleaving, assign sequences, and agree on commit timing. Within a single JVM, a single-writer queue or a shared lock object is usually the easiest to control. When multiple processes write concurrently, `FileLock` or a per-writer architecture is required.

Framing with magic, version, length, and checksum enables readers to detect truncated or invalid records. Writers must write the full frame inside one locked region, `force` per the durability contract, and avoid appending after unrecovered errors. Combining operation IDs, tail recovery, multi-process testing, and monitoring of lock/`force` latency preserves the integrity of an append-only log when multiple parties write concurrently.
