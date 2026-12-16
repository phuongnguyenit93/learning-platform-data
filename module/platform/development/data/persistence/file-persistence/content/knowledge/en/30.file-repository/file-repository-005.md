# Implementing an Append-Only Journal Repository with a Single Writer

A file repository where multiple threads modify the same file needs a clear coordination rule. If each thread opens its own channel, reads the current size, and writes at the end of the file, two writers can pick the same offset, records can interleave, or sequence numbers can duplicate. Locking code blocks with `synchronized` also fails to coordinate multiple processes opening the same store.

A controllable organization is the **single-writer journal**: all write requests enter a bounded queue; only a single writer owns the channel and appends records to the end of the journal. The writer assigns sequence numbers in processing order, writes framed records with length and checksum, and forces data according to the durability policy. Readers never write to the journal; they read projections or replay the journal to reconstruct state.

This lesson builds that model with Java NIO. It progresses from record framing, writer queues, appending, and forcing to recovery, snapshots, inter-process coordination, operations, and testing. The goal is to establish the exact commit order, the limits of a single writer, and the state an application may expose after each write.

Examples use Java 17 or later; `CRC32C` requires Java 9 and `record` requires Java 16. Replace `record` with standard classes if the project targets an earlier source level.

## 1. Why Is a Single Writer Needed?

Suppose multiple requests append concurrently to a journal:

~~~text
Thread A: size = 4096 ── writes record A at offset 4096
Thread B: size = 4096 ── writes record B at offset 4096
                              |
                              v
                     records overwritten/interleaved
~~~

A `FileChannel`'s internal position does not automatically make a multi-write record atomic. If each writer tracks positions independently or opens separate channels, the application must solve races, partial writes, sequence ordering, and forcing across multiple places.

Single-writer turns this into an ordered pipeline:

~~~text
Request threads
      |
      v
Bounded command queue
      |
      v
Single writer thread
      |
      +--> assign sequence
      +--> encode record
      +--> append bytes
      +--> force according to policy
      +--> update in-memory projection
      +--> complete caller futures
      |
      v
Append-only journal
~~~

Requests can still arrive concurrently. The queue determines the order in which the writer accepts commands; the writer is the sole component modifying the journal and sequence. Consequently, offset control, record boundaries, group commit, and write error handling stay centralized in one place.

Single-writer does not mean the application processes only one request at a time. Multiple producers can prepare commands in parallel; only the journal commit phase is serialized.

## 2. Choosing Journal Boundaries

A journal typically records accepted events or mutations:

| Component | Role |
|---|---|
| Command | State-change request from the application |
| Event/record | Representation of an accepted change |
| Journal | Sequential source of committed records |
| Sequence | Monotonically increasing order within a store |
| Projection/index | State reconstructed from the journal |
| Snapshot | Checkpoint to reduce replay time |

Do not write domain objects using Java native serialization. Translate commands into explicitly schema-versioned events, encode them as bytes, and write them in a versioned format. Events should be self-contained enough to replay independently of the original request.

Event example:

~~~java
import java.util.UUID;

public record BalanceCredited(
        UUID operationId,
        String accountId,
        long amountMinorUnits) {
    public BalanceCredited {
        if (operationId == null || accountId == null || accountId.isBlank()) {
            throw new IllegalArgumentException("Missing event identity");
        }
        if (amountMinorUnits <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}
~~~

`operationId` supports idempotency when callers resend requests after timeouts. `sequence` is assigned by the writer, never chosen by producers. Never use timestamps as commit order because clocks can skew or two events can share the same timestamp.

## 3. Define the Durability Contract Before Writing Code

An append can reach different confirmation levels:

| Level | When Is Success Returned? | What Can Callers Assume? |
|---|---|---|
| Queued | Command entered queue | Writer may not have written anything yet |
| Written | Bytes passed to channel | Data may still sit in page cache |
| Forced | Force completed per provider | OS/provider was asked to flush data durably |
| Replicated | Backend/replica confirmed per protocol | Designed node/backend fault protection |

Never label `Queued` or `Written` a durable commit. If the repository contract states "success means the record is durable per policy," complete the future only after the corresponding force succeeds.

`FileChannel.force(true)` requests forcing file contents and metadata; `force(false)` may omit non-essential metadata. Neither is a universal guarantee that every filesystem, controller, network mount, or device survives every kind of power loss. Verify the target backend and document its limits.

When creating a journal for the first time, forcing file contents may not make the file's entry in its parent directory durable on all platforms. If the contract requires surviving power loss immediately after initial creation, verify how the OS/provider supports forcing directory metadata; Java NIO has no single portable API applicable uniformly to all filesystems.

## 4. Record Framing: The Journal Must Locate Its Own Boundaries

Do not concatenate arbitrary payloads without framing. During recovery, the reader needs to know each record's byte length, version, and sequence.

A simple format:

~~~text
+----------+---------+--------+----------+----------+---------+----------+
| Magic(4) | Ver(1)  | Type(1)| Flags(2) | Length(4)| Seq(8)  | Payload  |
+----------+---------+--------+----------+----------+---------+----------+
| CRC32C(4)                                                         |
+-------------------------------------------------------------------+
~~~

Fields in the example:

| Field | Size | Meaning |
|---|---:|---|
| Magic | 4 bytes | Identifies a journal record |
| Version | 1 byte | Format version |
| Type | 1 byte | Event type |
| Flags | 2 bytes | Defined flags; currently must be 0 |
| Payload length | 4 bytes | Payload byte count, bounded by configuration |
| Sequence | 8 bytes | Monotonically increasing sequence number |
| Payload | N bytes | Encoded content |
| CRC32C | 4 bytes | Detects accidental corruption |

This example uses big-endian byte order. The CRC must cover the entire header and payload, excluding the CRC field itself. When changing layout, increment the format version and provide a compatible reader or migration.

Checksums detect accidental corruption; they do not authenticate senders. If an attacker can alter the journal and recompute the CRC, use a MAC/HMAC or signature with separately managed keys.

## 5. Encoding a Size-Bounded Record

The codec must validate the payload before allocating a buffer. Never trust a length read from a file; it may be corrupted or intentionally huge.

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

final class JournalCodec {
    static final int MAGIC = 0x4A4E4C31; // JNL1
    static final byte VERSION = 1;
    static final int HEADER_BYTES = 20;
    static final int CRC_BYTES = Integer.BYTES;
    static final int MAX_PAYLOAD_BYTES = 4 * 1024 * 1024;

    byte[] encode(byte type, long sequence, byte[] payload) {
        if (sequence <= 0) {
            throw new IllegalArgumentException("Sequence must be positive");
        }
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Payload is too large");
        }

        ByteBuffer buffer = ByteBuffer.allocate(
            HEADER_BYTES + payload.length + CRC_BYTES
        ).order(ByteOrder.BIG_ENDIAN);

        buffer.putInt(MAGIC);
        buffer.put(VERSION);
        buffer.put(type);
        buffer.putShort((short) 0); // reserved flags
        buffer.putInt(payload.length);
        buffer.putLong(sequence);
        buffer.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(buffer.array(), 0, HEADER_BYTES + payload.length);
        buffer.putInt((int) crc.getValue());
        return buffer.array();
    }
}
~~~

The header here is 20 bytes: `4 + 1 + 1 + 2 + 4 + 8`. Maximum record size is header + payload limit + CRC. When decoding, validate magic, version, flags, length, sequence, and CRC before converting the payload into an event.

For large payloads, the entire record need not reside in the heap. You can stream the payload into buffers/channels while preserving length, checksum, and record boundaries. Enforce clear bounds so a corrupted record cannot trigger arbitrary allocations.

## 6. One Writer Owns the Channel and Sequence

The append channel should be opened once by the writer and closed on store shutdown. Never let producers open channels directly:

~~~java
FileChannel channel = FileChannel.open(
    journalPath,
    StandardOpenOption.CREATE,
    StandardOpenOption.READ,
    StandardOpenOption.WRITE);
channel.position(channel.size());
~~~

When the writer has sole ownership, it manages the current position and next sequence. After recovery, the next sequence must equal the last valid sequence plus one. With segments, sequences must continue seamlessly across segments.

Opening with `READ` helps when the same channel performs scan/recovery before the writer starts. Alternatively, use a separate channel for recovery and close it before starting the writer. Never let other readers alter the writer channel's position.

Do not treat `APPEND` as a substitute for a protocol. Append semantics and write atomicity depend on the provider; multi-part records still require a single writer, framing, and recovery.

## 7. Writing Complete Bytes and Handling Partial Writes

`FileChannel.write` may write fewer bytes than remain in the buffer. Always loop until the buffer drains:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

final class ChannelWrites {
    static void writeFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {
        int zeroProgress = 0;
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                if (++zeroProgress > 100) {
                    throw new IOException("Channel made no write progress");
                }
                Thread.onSpinWait();
            } else {
                zeroProgress = 0;
            }
        }
    }
}
~~~

The zero-progress limit keeps the writer from spinning forever if the provider stops advancing. For slow storage, add metrics and higher-level timeout policies rather than an infinite retry loop inside the helper.

The writer must write a record contiguously in order, never moving to the next record until the current one finishes. If a write fails mid-record, stop the writer and transition the store to a failed/unavailable state. Never keep appending new records behind an indeterminate tail.

## 8. Bounded Queues Provide Backpressure

An unbounded queue can grow heap usage indefinitely when storage is slower than request rates. Use a bounded queue:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;

record AppendCommand(byte type, byte[] payload,
                     CompletableFuture<Long> completion) {}

final class WriterQueue {
    private final BlockingQueue<AppendCommand> queue =
        new ArrayBlockingQueue<>(1024);

    CompletableFuture<Long> submit(byte type, byte[] payload)
            throws InterruptedException {
        CompletableFuture<Long> result = new CompletableFuture<>();
        queue.put(new AppendCommand(type, payload.clone(), result));
        return result;
    }

    AppendCommand take() throws InterruptedException {
        return queue.take();
    }
}
~~~

`put` applies backpressure by blocking when the queue is full. Applications may choose `offer(timeout)` to return a `StorageBusyException` instead of blocking indefinitely. Queue capacity must reflect command sizes and heap budgets, not just item count.

Clone payloads upon command submission so producers cannot mutate byte arrays afterward. For event objects, serialize into immutable bytes prior to enqueuing or transfer ownership explicitly.

Producers must never assign sequences. Sequences are assigned only when the writer dequeues a command and determines append order. This ensures journal order matches the single writer's commit order.

## 9. Writer Loop and Future Completion Timing

Logical writer loop:

~~~java
while (accepting || !queue.isEmpty()) {
    AppendCommand command = queue.take();
    long sequence = nextSequence;
    if (sequence <= 0 || sequence == Long.MAX_VALUE) {
        throw new IllegalStateException("Journal sequence space is exhausted");
    }
    byte[] record = codec.encode(command.type(), sequence, command.payload());
    writeFully(channel, ByteBuffer.wrap(record));
    channel.force(false);
    nextSequence = sequence + 1;
    applyToProjection(command, sequence);
    command.completion().complete(sequence);
}
~~~

This skeleton illustrates ordering; production code must handle shutdown sentinels, interruption, exceptions, queue draining, and fatal writer states. `nextSequence` advances only after the record is forced. If write/force fails, the writer must halt rather than trying to reuse the sequence in the same process; recovery will re-establish the sequence from the journal.

Critically, futures complete only after forcing and after the projection updates according to the chosen policy.

If forcing fails, never report success for the command. The writer must stop accepting commands, mark the store unavailable, and let recovery determine which records actually exist. Some bytes may have reached storage even when `force` errors; callers must never safely assume "not committed."

If the projection update fails after the journal has been forced, the journal still contains the event. Flag the projection for rebuild or halt the store; never delete a committed record merely to make in-memory state look consistent.

## 10. Group Commit to Amortize Force Costs

Forcing after every record can be expensive. The writer can batch records:

1. Take the first record.
2. Drain up to N additional records or wait for a short interval.
3. Assign consecutive sequences and append all records.
4. Call `force` once.
5. Apply events to the projection in order.
6. Complete futures for the entire batch.

~~~text
queue: [A] [B] [C] [D]
          |
          v
writer append A,B,C,D
          |
          v
      force once
          |
          v
ack A,B,C,D
~~~

Group commit increases throughput by amortizing force overhead across multiple records. In exchange, the first request in a batch may wait for the batching window. Cap record count, total bytes, and wait time.

If a batch append partially succeeds and `force` fails, all commands in the batch have uncertain outcomes. Do not guess and partially ack them. Recovery using framing/checksums determines which complete records are replayed; idempotency keys allow callers to retry safely.

## 11. Repository-Layer Append API

The repository can return the committed sequence:

~~~java
import java.util.concurrent.CompletionStage;

public interface EventJournal {
    CompletionStage<Long> append(byte eventType, byte[] encodedEvent);
}
~~~

Caller:

~~~java
long sequence = journal.append(EVENT_CREDITED, payload)
    .toCompletableFuture()
    .get();
~~~

In a web server, avoid blocking request threads indefinitely. Return a `CompletionStage`, enforce timeouts at the application boundary, and map queue saturation to transient errors. A timeout does not prove the record failed to commit: the writer may have finished forcing while the response failed to reach the caller.

To handle retries, store an operation ID in the payload or maintain an event deduplication index rebuilt from the journal. If an operation ID already committed, return the previous sequence/result. Idempotency state must share the same durability boundary as events so they never drift apart.

## 12. Recovery: Scanning from Start or Snapshot

When opening the store:

1. Acquire the exclusive writer lock.
2. Read the manifest and snapshot if present.
3. Verify snapshot checksum/version and sequence checkpoint.
4. Open the corresponding journal/segments.
5. Scan each record by length.
6. Verify magic, version, flags, sequence, length limits, and checksum.
7. Replay records after the checkpoint into the projection.
8. Determine the next sequence.
9. Only after recovery completes, start the writer and signal readiness.

Replay must be deterministic. The same snapshot and event sequence must yield the same projection. Never call external APIs, read current wall-clock time, or generate random UUIDs inside a replay reducer.

When journals grow long, snapshots reduce the records to read. A snapshot does not replace the journal; it is a checkpoint of state built from the journal.

## 13. Distinguishing Incomplete Tails from Corruption

Recovery must classify errors by location and record structure:

| Situation | Typical Handling |
|---|---|
| EOF before full header | Incomplete tail record |
| Full header but incomplete payload/checksum | Incomplete tail record |
| Invalid magic mid-file | Corruption; halt recovery |
| Duplicate or skipped sequence | Corruption/protocol violation |
| Length exceeds limits | Corruption; do not allocate from length |
| Complete record bytes but invalid CRC | Corruption; never silently skip |
| Unsupported version | Incompatible format; needs compatible reader/migration |

A final record cut short by a process crash can be truncated back to the record's start offset if policy confirms it as an incomplete tail. Conversely, a bad CRC on a full-length record may indicate bit rot or tampering; never automatically delete it simply because it sits at the end of the file.

Before truncating, record the offset and recovery reason in logs/metrics or quarantine files per policy. For critical data, capture a forensic copy/snapshot before modifying the tail. Recovery must never silently hide corruption.

## 14. Scanning Headers and Verifying Records

The following snippet illustrates bounded header reading:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

final class JournalScanner {
    static final int HEADER_BYTES = 20;
    static final int CRC_BYTES = 4;
    static final int MAX_PAYLOAD = 4 * 1024 * 1024;

    static ByteBuffer readHeader(FileChannel channel, long offset)
            throws IOException {
        ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
            .order(ByteOrder.BIG_ENDIAN);
        long size = channel.size();
        if (size - offset < HEADER_BYTES) {
            throw new EOFException("Incomplete tail header");
        }

        long position = offset;
        int zeroProgress = 0;
        while (header.hasRemaining()) {
            int count = channel.read(header, position);
            if (count < 0) {
                throw new EOFException("Incomplete tail header");
            }
            if (count == 0) {
                if (++zeroProgress > 100) {
                    throw new IOException("Channel made no read progress");
                }
                Thread.onSpinWait();
                continue;
            }
            zeroProgress = 0;
            position += count;
        }
        header.flip();
        return header;
    }

    static int checkedPayloadLength(ByteBuffer header) throws IOException {
        header.position(8);
        int length = header.getInt();
        if (length < 0 || length > MAX_PAYLOAD) {
            throw new IOException("Invalid journal payload length");
        }
        return length;
    }
}
~~~

This covers only header reading; a complete scanner must also read the full payload and CRC, verify monotonically increasing sequences, verify checksums, and distinguish tail EOF from I/O errors. In production, positional read loops also need zero-progress limits to avoid infinite spinning.

Never use `Files.readAllBytes` on an entire large journal. Scan sequentially with bounded buffers or read one record at a time by offset.

## 15. Controlled Truncation of Incomplete Tails

If the scanner confirms the final record lacks a full header or payload/CRC, it can truncate back to the record start offset:

~~~java
channel.truncate(recordStartOffset);
channel.position(recordStartOffset);
channel.force(true);
~~~

Perform this only when:

- The store is opened exclusively.
- The offset lies cleanly on the previous record's boundary.
- The error is classified as an incomplete tail, not a checksum mismatch on a full record.
- Recovery policy permits automatically discarding uncommitted tails.
- Bytes truncated are recorded in logs and metrics.

If the journal uses segments or manifests, update associated metadata under the same protocol. Never truncate while another writer is active.

## 16. Snapshots and Checkpoints

Replaying millions of records slows startup. A snapshot saves the projection at a specific sequence:

~~~text
snapshot:
  storeId
  formatVersion
  lastAppliedSequence
  payload
  checksum
~~~

Creating a snapshot:

1. Capture the projection at a committed sequence.
2. Encode the snapshot with version and checksum.
3. Write a temp file in the same directory as the snapshot target.
4. Force the temp file.
5. Publish using verified atomic replacement.
6. Durably update the manifest/checkpoint.
7. Only afterward consider compacting or deleting old segments.

If snapshots are taken while the writer continues appending, enforce a sequence barrier. A snapshot must never include partial events beyond its checkpoint. Copy an immutable projection at sequence K while letting the writer continue appending from K+1 onward.

Never delete journal segments before the new snapshot and manifest are verified. On a crash between snapshot publication and manifest update, recovery must deterministically choose the old or new snapshot per protocol.

## 17. Segment Rotation for Large Journals

A single journal can grow indefinitely. Segment rotation splits the log into append-only files:

~~~text
journal/
  segment-000000000001.log
  segment-000000010001.log
  segment-000000020001.log
  manifest
  snapshot.bin
~~~

The manifest tracks active segments, start/end sequences, format version, and snapshot checkpoint. On rotation:

1. Force the current segment.
2. Close the segment.
3. Create a new segment starting at the next sequence.
4. Force the new file/header and directory metadata where supported by the platform.
5. Update the manifest using safe replacement.
6. Continue appending to the new segment.

Never rename or delete the active segment while the writer uses it. Closed segments are immutable and can be checksummed, backed up, or compacted once checkpoints advance past them.

## 18. Single Writer Within One JVM

One queue and one writer thread ensure a single write stream per process. However, two `EventJournal` instances in the same JVM could accidentally spawn two writers. Enforce a single lifecycle owner per storage root or an in-process registry/lock manager.

Options:

- Instantiate one singleton repository per storage root via dependency injection.
- Keep factories non-public so arbitrary instances cannot be created.
- Use a `ReentrantLock`/registry to detect multiple owners in the same JVM.
- Close the writer on application shutdown and prevent new instances from opening until the previous owner releases its lock.

Do not rely solely on `FileLock` to coordinate threads within the same JVM. File locks have JVM-wide semantics; overlapping locks can throw `OverlappingFileLockException`.

## 19. Single Writer Across Multiple Processes

If multiple JVMs can open the same root, use a stable lock file:

~~~text
store/
  writer.lock
  journal.log
  manifest
~~~

Rules:

- Acquire the lock before recovery and before starting the writer.
- Hold the lock for the writer's entire lifetime.
- Use a stable lock file; never delete and recreate it while another process might be opening it.
- If `tryLock()` returns `null`, another instance owns the writer.
- Catch `OverlappingFileLockException` within the same JVM.
- Release the lock only after the writer stops, channels are forced/closed, and resource cleanup completes.

`FileLock` is typically advisory and filesystem/provider-dependent. Test on the actual backend; never assume locking on NFS/SMB/CSI matches local ext4/NTFS. For multi-node high availability, consider leader election with leases and fencing tokens; leases without fencing allow stale writers to keep writing after network partitions.

Example acquiring an exclusive lock on a stable lock file:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class WriterProcessLock {
    static FileChannel openLockChannel(Path lockPath) throws IOException {
        return FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
    }

    static FileLock acquire(FileChannel channel) throws IOException {
        try {
            FileLock lock = channel.tryLock();
            if (lock == null) {
                throw new IOException("Another process owns the journal writer lock");
            }
            return lock;
        } catch (OverlappingFileLockException alreadyHeldInThisJvm) {
            throw new IOException("Journal writer lock is already held in this JVM",
                alreadyHeldInThisJvm);
        }
    }
}
~~~

The caller keeps both `FileChannel` and `FileLock` open throughout the lifecycle:

~~~java
try (FileChannel lockChannel = WriterProcessLock.openLockChannel(lockPath);
     FileLock lock = WriterProcessLock.acquire(lockChannel)) {
    recoverStore();
    runSingleWriter();
}
~~~

Do not delete the lock file when closing. The lock is held by the open handle; deleting and recreating it allows another process to lock a different inode/file object and break coordination.

## 20. When Is a Single Writer Not Enough?

A single writer suits moderate throughput, a single globally ordered store, and workloads tolerant of commit serialization. Its limits include:

- A single writer thread bounds throughput.
- Each store has one active owner.
- Full queues apply backpressure.
- Writer crashes make the store temporarily unavailable during recovery.
- Multi-host locking depends on shared-filesystem semantics.

If multiple independent writers are needed, partition the journal by key/tenant so each partition has its own writer. Define whether ordering is per-partition or global. If business rules require cross-partition transactions, adopt a coordinator or a different storage engine.

Never add more writers to the same file merely by increasing a thread pool. That changes the protocol, not a configuration knob.

## 21. Handling Writer Errors and Uncertain States

The writer should follow a state machine:

~~~text
STARTING -> RECOVERING -> RUNNING -> STOPPING -> CLOSED
                         |
                         v
                       FAILED
~~~

In `FAILED`:

- Reject new commands.
- Fail pending futures with a clear error.
- Stop writing to the journal.
- Retain journal/segments for recovery.
- Close channels and release locks only after the writer thread stops.
- Emit metrics/alerts carrying storage identity and the last known sequence.

If an error occurs after writing began, callers cannot know whether the record reached storage. Use `operationId` and query the result after recovery. Never retry with a new `operationId` if the business logic requires an exactly-once effect.

Exactly-once delivery does not emerge automatically from file appends. In practice, systems achieve it through at-least-once requests paired with idempotent command/event application.

## 22. Read Models and Read-After-Write

Readers must never modify the journal. Two patterns exist:

**In-memory projection:** the writer updates the projection after forcing; readers read a consistent snapshot via immutable objects or proper concurrency controls.

**Replay reader:** a separate reader process replays the journal or snapshot. Readers must know the forced and committed high-water mark; never read a tail record being partially written as a committed event.

If the `append` API returns sequence K, read-after-write responses can require the projection to have applied at least K. With asynchronous projections, return the sequence/version so callers can wait or accept eventual consistency.

Never update the projection before commit and expose uncommitted state to callers if the contract promises durable read-after-write.

## 23. Consistent Journal Backups

Copying an actively appended journal without a barrier can produce backups cut mid-record. Backup procedure:

1. Writer forces up to sequence K.
2. Write checkpoint/barrier K.
3. Take a snapshot at K or identify immutable segments to copy.
4. Copy manifest, snapshot, and required segments.
5. Verify checksums and sequence continuity.
6. Write a backup manifest containing store ID, format version, sequence, and timestamp.

When taking live backups via volume snapshots, know whether the snapshot is crash-consistent or application-consistent. Recovery after restore must still run before accepting requests.

Backups must reside in a separate failure domain. Test restores into a separate root, rotate storage identity per policy, and ensure no production writer opens the clone concurrently.

## 24. Graceful Shutdown

When stopping the application:

1. Stop accepting new requests.
2. Transition writer to `STOPPING`.
3. Wait for the queue to drain within a timeout.
4. Force appended records per durability policy.
5. Complete remaining futures or fail them clearly.
6. Close channels.
7. Release the process lock.
8. Mark the store `CLOSED`.

Never release the lock before the writer thread actually terminates. On timeout, never allow a second instance to open the store while the old writer might still be writing. You may terminate the process and let recovery handle it, logging the unclean shutdown state.

## 25. Testing with Temporary Directories and Multiple Producers

Key tests:

| Test | Invariant to Verify |
|---|---|
| Concurrent appends from multiple producers | Unique, contiguous increasing sequences |
| Full queue | Backpressure or timeout per contract |
| Partial write/failpoint | Non-durable records are never acked |
| Force failure | Writer enters `FAILED` and rejects new commands |
| Process crash mid-record | Recovery handles incomplete tail per policy |
| Invalid CRC | Corruption is never silently skipped |
| Snapshot + replay | Projection restores to exact sequence |
| Two JVMs opening same root | Only one writer acquires the lock |
| Shutdown with queued commands | Drains or fails cleanly |
| Backup/restore | Sequences and checksums stay consistent |

Use an isolated `@TempDir` per scenario. Two-JVM tests share one root within that scenario, while separate scenarios never reuse that root.

## 26. Sequence Ordering Test Example

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.IntStream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class SingleWriterJournalTest {
    @Test
    void assignsOneIncreasingSequenceToConcurrentAppends(@TempDir Path root)
            throws Exception {
        try (TestJournal journal = TestJournal.open(root)) {
            ExecutorService pool = Executors.newFixedThreadPool(8);
            try {
                List<Future<Long>> results = new ArrayList<>();
                IntStream.range(0, 100).forEach(i ->
                    results.add(pool.submit(() ->
                        journal.append((byte) 1, new byte[] {(byte) i}))));

                List<Long> sequences = new ArrayList<>();
                for (Future<Long> result : results) {
                    sequences.add(result.get());
                }

                List<Long> sorted = sequences.stream().sorted().toList();
                assertEquals(IntStream.rangeClosed(1, 100)
                    .mapToObj(Integer::longValue).toList(), sorted);
            } finally {
                pool.shutdownNow();
            }
        }
    }
}
~~~

`TestJournal` is a test fixture representing a synchronous append API waiting for durable completion. Production tests must also re-read the journal with an independent scanner and verify every sequence appears exactly once; checking only that futures returned distinct numbers does not prove the bytes on disk are valid.

## 27. Fault Injection and Crash Testing

Insert failpoints at boundaries:

- After creating a segment but before writing the header.
- After part of the header.
- After header but mid-payload.
- After payload but before CRC.
- After writing record but before force.
- After force but before completing future.
- After publishing snapshot but before updating manifest.

Process crash tests should run in a child JVM. The parent creates the store, launches the child, instructs the child to halt at a failpoint, and kills the child. Then reopen the store in a fresh instance and verify recovery.

Never simulate power loss solely by killing the JVM. Process crashes, OS crashes, and power loss are three distinct failure models. Testing force/power-loss requires tools and methods suited to the target filesystem, device, and backend.

## 28. Metrics and Operations

Monitor:

- Queue depth, queue wait time, and rejected/timed-out submissions.
- Append latency, bytes per second, and records per batch.
- Force latency and force failures.
- Last committed sequence and last applied projection sequence.
- Recovery duration, incomplete-tail truncations, and corruption counts.
- Writer state, lock owner/lock wait, and lock acquisition failures.
- Segment size, snapshot age, backup age, and restore drill results.

Logs must omit sensitive payloads. Use operation IDs, sequences, event types, and storage identities to correlate events. Alert when queues stay persistently full, force latency exceeds thresholds, recovery fails to complete, or backups grow stale.

## 29. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Multiple threads writing to channel | Interleaved records, sequence races | Single writer owns the channel |
| Unbounded queue | Heap grows when storage slows | Bounded queue and backpressure |
| Acking immediately after write | Caller assumes data is durable | Ack after force per contract |
| Ignoring partial writes | Truncated records | `writeFully` |
| Unbounded lengths | Heap exhaustion on recovery | Validate before allocating |
| Ignoring bad CRCs | Masks corruption | Fail closed / quarantine |
| Truncating any error at EOF | May erase corrupted committed records | Truncate only incomplete tails per policy |
| Deleting journal before snapshot commit | Loses recovery capability | Ordered snapshot, manifest, and compaction |
| Using `FileLock` on NFS untested | Multiple writers run concurrently | Verify backend or add fencing |
| Retrying with a new `operationId` | Duplicate effects | Durable idempotency keys |

## 30. Checklist Before Using a Single-Writer Journal

- Only one component owns the channel and sequence.
- The queue is bounded with clear backpressure and timeouts.
- Records carry magic, version, type, length, sequence, and checksum.
- Lengths are validated before allocation.
- Partial writes are handled until the buffer empties.
- Futures complete only after the published durability point.
- Force failures halt the writer and mark the store unavailable.
- Recovery distinguishes incomplete tails from corruption.
- Sequence continuity is verified.
- Snapshots follow a checkpoint and publish protocol.
- Journals are never compacted before snapshots/manifests are safe.
- Multi-process locks are held throughout the writer's lifecycle.
- Shared-filesystem lock semantics are verified.
- Idempotency keys resolve uncertain append outcomes.
- Backups have barriers/manifests and restore drills.
- Crash tests cover key failpoints.
- Metrics track queue, force, recovery, and locks.

## Conclusion

A single-writer journal funnels all append operations into a single ordered stream. Producers submit commands through a bounded queue; the writer assigns sequences, encodes records, writes complete bytes, forces per the durability contract, and only then acknowledges and updates projections. Framing and checksums enable recovery to locate record boundaries, detect incomplete tails, and halt on corruption. Snapshots, segment rotation, and backups require ordered checkpoints and manifests. Across multiple processes, the writer lock must cover recovery and the entire lifecycle and be verified on the actual filesystem. This model creates a clear, testable commit point provided the application respects the single-writer boundary and never promises durability beyond its underlying backend.
