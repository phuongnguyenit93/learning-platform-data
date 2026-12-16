# Model for Storing by Appending Change Records

An append-only log is a storage model in which an application writes changes as new records at the end of the log. Committed records are not modified in place; if historical data needs to be adjusted, the application appends a new record describing the change or a compensation. The current state is reconstructed by replaying the records in order.

This model fits file-based persistent data storage because writes are primarily appends, change history is preserved, and state can be recovered by replaying the log. However, append-only does not by itself guarantee that a single write is atomic, does not handle multiple writers automatically, and does not make bytes durable after a power loss. The application still needs record framing, sequences, checksums, locking, force, recovery, and a snapshot/retention policy.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, an append-only log can be used for event logs, change history, durable queues, or small state stores. This lesson explains how to design a log that can be replayed, detect incomplete writes, and remain consistent across multiple runs.

## 1. The Idea Behind an Append-Only Log

Instead of overwriting the current state, each change is appended as a record:

~~~text
Initial:
  account-42 has balance 100

Records:
  1. AccountOpened(account-42, 100)
  2. MoneyDeposited(account-42, 30)
  3. MoneyWithdrawn(account-42, 20)

State after replay:
  account-42 has balance 110
~~~

The log stores the events that occurred. The current state is the result of sequentially applying those events. If the application needs to correct a past transaction, it writes an adjustment record or a compensating record rather than modifying the bytes of the old record.

Key characteristics:

- **Append-only:** new records are written at the end of the log or into a new segment.
- **Ordered history:** each record has a deterministic sequence or position.
- **Replayable:** readers can rebuild state by applying records in order.
- **Verifiable:** framing, sequences, and checksums help detect corrupted or missing records.
- **Segmentable:** long logs are split into segments to bound file size and simplify archiving.

Append-only is a way of organizing data. It is not synonymous with full event sourcing: event sourcing also requires a domain event model, versioning rules, event processing, and read-model management. A simple append-only log file can be just a technical change log.

## 2. Comparing State Overwriting and Change Appending

| Criterion | State Overwriting | Append-Only Log |
|---|---|---|
| Write approach | Replaces the current content | Appends a record at the end |
| History | Usually keeps only the latest state | Retains recorded changes |
| Recovery | Requires backups or previous copies | Can replay the committed log |
| Writing a small change | May require rewriting the entire file | Usually writes only the new record |
| Reading current state | Reads the snapshot directly | Replays or uses a snapshot/index |
| Storage size | Can remain relatively stable | Grows continuously with the number of records |
| Modifying old data | In-place update | Appends an adjustment/compensating record |
| Maintenance | Replaces the snapshot | Requires segments, snapshots, and retention |

Append-only typically simplifies the write path and preserves history, but increases replay cost if there is no snapshot. Real-world systems often combine logs with snapshots or rebuildable indexes.

## 3. Records Must Have Explicit Framing

You cannot simply concatenate arbitrary payloads and expect a reader to know the boundaries. A binary log needs record framing rules. Common options:

- Delimiter: each record ends with a special character or byte sequence; the payload must escape the delimiter.
- Length prefix: the header contains the byte length of the following record.
- Fixed-size: every record has the exact same number of bytes.

For logs containing binary payloads or variable-length data, a length prefix is usually easy to apply. For example:

~~~text
+-------------+-------------+--------------+----------+----------+
| length      | sequence    | timestamp    | type     | payload  |
| 4 bytes     | 8 bytes     | 8 bytes      | 2 bytes  | N bytes  |
+-------------+-------------+--------------+----------+----------+
| CRC32C: 4 bytes at the end of the record                   |
+------------------------------------------------------------+
~~~

The format must specify:

1. The byte order of multi-byte fields, for example big-endian.
2. The unit of length (bytes) and whether it includes the length field itself.
3. The maximum limit for a single record.
4. The format version and record type.
5. The byte range protected by the checksum.
6. The rule for handling EOF when the header or payload is incomplete.

The example in this lesson defines `length` as the number of bytes following the length field, including `sequence`, `timestamp`, `type`, `payload`, and `checksum`. CRC32C is computed over the length prefix and the body preceding the checksum field.

## 4. Sequence Numbers and Record Ordering

Each record should have a monotonically increasing sequence number within the scope of the log or segment. Sequences support:

- Detecting missing or duplicate records.
- Determining the order in which changes are applied.
- Reconciling snapshots with log positions.
- Identifying how far records have been committed.
- Detecting a writer using a stale sequence.

The sequence must be assigned within the same lock scope as the append operation. If two writers both read the last sequence as 100 and then both generate sequence 101, the log may contain duplicate sequences. A single-writer or an inter-process lock can protect the sequence read -> number assignment -> append -> commit chain.

Do not use timestamps as the sole ordering mechanism. System clocks can be adjusted, two records can share the same timestamp, and different machines have clock skew. Timestamps are useful for querying and observability; sequences or offsets are a more stable basis for ordering within a log.

## 5. Checksums and Integrity Verification

A record with a valid length can still contain corrupted bytes. Checksums help detect unintended modifications:

- CRC32C is suitable for detecting accidental data corruption.
- Cryptographic hashes such as SHA-256 can support content identification and record chaining.
- A MAC or digital signature is required if you need to authenticate origin and prevent intentional tampering.

CRC32C is not a security mechanism. An attacker who intentionally modifies the payload can recompute the CRC. If the log is a security boundary or must detect tampering, separate key management and MAC/signature designs are required.

The checksum should cover critical fields such as `length`, `sequence`, `timestamp`, `type`, and `payload`. If only the payload is checksummed, errors in `sequence` or `length` may not be detected properly.

## 6. Example of Encoding a Record

The following example uses Java 9 or later because of `CRC32C`. A record consists of a 4-byte length, 8-byte sequence, 8-byte timestamp, 2-byte type, payload, and 4-byte CRC32C. `length` counts the bytes after the length field.

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

final class LogRecordCodec {
    static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;
    static final int FIXED_BODY_BYTES =
            Long.BYTES + Long.BYTES + Short.BYTES + Integer.BYTES;

    static ByteBuffer encode(
            long sequence,
            long timestampMillis,
            short type,
            byte[] payload) {

        if (sequence <= 0) {
            throw new IllegalArgumentException("sequence must be positive");
        }
        if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("invalid payload");
        }

        int bodyLength = Math.addExact(FIXED_BODY_BYTES, payload.length);
        int frameLength = Math.addExact(Integer.BYTES, bodyLength);
        ByteBuffer frame = ByteBuffer.allocate(frameLength)
                .order(ByteOrder.BIG_ENDIAN);

        frame.putInt(bodyLength);
        frame.putLong(sequence);
        frame.putLong(timestampMillis);
        frame.putShort(type);
        frame.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(frame.array(), 0, frame.position());
        frame.putInt((int) crc.getValue());
        frame.flip();
        return frame;
    }
}
~~~

Using `Math.addExact` detects integer overflow when computing sizes. `MAX_PAYLOAD_BYTES` limits allocation from untrusted data. In a production format, there should be a segment header with a magic number and format version, along with defined valid types and payload decoding rules.

## 7. Appending with FileChannel

`FileChannel.write` does not guarantee that a single call will write the entire `ByteBuffer`. The writer must loop until the buffer is exhausted. A write can also stop due to an I/O error; in that case, the log may have an incomplete trailing record that recovery must detect.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendFrame(Path logPath, ByteBuffer frame, boolean forceEachRecord)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            logPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND)) {

        while (frame.hasRemaining()) {
            int written = channel.write(frame);
            if (written == 0) {
                throw new IOException("Append made no progress");
            }
        }

        if (forceEachRecord) {
            channel.force(true);
        }
    }
}
~~~

This snippet is suitable for illustrating a single writer. In a real application, the channel is typically kept open for the lifetime of the writer to avoid opening/closing on every record. If multiple threads or processes can append concurrently, a locking protocol covering the entire frame write loop is required; bytes from two frames must not interleave.

`StandardOpenOption.APPEND` requests that writes be positioned at the end of the file. However, you should not rely on it as a portable multi-writer protocol for multi-byte frames: atomicity between positioning at the end of the file and writing is system-dependent. Single-writer is a simple way to ensure ordering. If multiple processes exist, use a stable lock file and `FileLock` following the proper protocol.

## 8. Single Writer and Coordinating Multiple Writers

The single-writer model routes all write requests through a single queue:

~~~mermaid
flowchart TD
    A[Business Thread A] --> Q[Write Request Queue]
    B[Business Thread B] --> Q
    C[Business Thread C] --> Q
    Q --> W[Single writer]
    W --> S[Assign sequence]
    S --> E[Encode frame]
    E --> F[Append and force]
    F --> CMT[Confirm commit]
~~~

Benefits:

- No two threads modify the position or append frames to the same channel concurrently.
- Sequences are assigned in a single unique order.
- Multiple records can be batched and forced together once.
- Easy to measure queue depth and commit latency.

The queue must be bounded with a backpressure policy. If the queue is full, the application must block, reject, or throttle incoming commands rather than growing memory unboundedly.

If multiple processes write concurrently, a single-writer within each JVM is not enough. Processes must use the same lock file and inter-process locking, or the architecture must designate a single process as the log owner. The lock must protect determining the end offset, sequence assignment, the entire frame, and commit status.

## 9. File Locking and Append-Only Logs

For multiple processes, use a separate, stable lock file:

~~~text
store/
  events.log
  events.lock
~~~

Writers open and lock `events.lock`, then append to `events.log`. Do not lock `events.log` directly if the log may be rotated or replaced by a new segment; the lock handle may remain attached to the old file object while the path name points to another object.

`FileLock` only coordinates writers that follow the same protocol and has filesystem-dependent semantics. Within the same JVM, use a shared `ReentrantLock` before acquiring `FileLock` to prevent `OverlappingFileLockException`. Do not delete the lock file after releasing it.

## 10. When Is a Record Considered Committed?

Successfully writing bytes through `FileChannel` does not mean the record is durable. You can distinguish the following milestones:

1. **Encoded:** the record has been encoded in memory.
2. **Written:** bytes have been transferred through the channel.
3. **Forced:** `FileChannel.force` has been called according to the durability policy.
4. **Committed:** the application confirms the record belongs to the valid part of the log.
5. **Acknowledged:** the caller is notified that the operation is complete per the contract.

If each record must be acknowledged after data is requested to be synced, the writer can call `force` after every frame. This increases latency and reduces throughput. Another option is group commit: append multiple records, call `force` once, then acknowledge the entire group.

Do not acknowledge the caller as soon as the record enters the queue if the contract states the data is durable. Asynchronous APIs should return a `Future`/`CompletionStage` so callers know when the commit finishes and can receive errors.

`FileChannel.force(false)` requests syncing file content and the metadata needed to read that content back. `force(true)` requests syncing file metadata as well. The choice depends on the filesystem and durability contract. Calling `force` on a file does not automatically sync the directory entry; directory durability requires a platform-specific mechanism.

## 11. Group Commit

Group commit batches multiple records together:

~~~text
Append sequence 101
Append sequence 102
Append sequence 103
force(log)
Acknowledge 101, 102, 103
~~~

The benefit is reducing the number of storage sync calls. In exchange, requests in the batch must wait until the batch is forced. If the process crashes before `force`, that group may not be durable even though `write` returned.

A group commit must track:

- The first and last sequence of the batch.
- The start offset and end offset.
- Which callers are waiting for acknowledgement.
- The `force` result and how to handle a `force` failure.
- How recovery determines which records are valid after a restart.

Do not acknowledge part of a batch if the shared `force` fails unless there is a separate mechanism proving that part was committed. When the outcome of an error is ambiguous, re-read the log and verify sequences/checksums before retrying.

## 12. Replaying the Log to Rebuild State

The reader starts from the beginning of the log or from the latest snapshot, reads each frame, verifies it, and applies the record:

~~~java
for (LogRecord record : recordsInSequence) {
    validateSequence(record);
    validatePayload(record);
    state = apply(state, record);
}
~~~

The `apply` function should be deterministic and independently testable. Given the same snapshot and the same sequence of records, the replay result must be consistent. If record processing depends on the current time, external data, or randomness without storing those values in the record, replay can produce a different state.

The reader must handle schema versions. As payloads evolve over time, older records may still need to be readable. You can store a format version or event version in the record and use corresponding converters. Do not change the meaning of an existing type without a compatibility plan.

## 13. Recovery When the Last Record Is Partially Written

A crash can occur mid-frame during an append. For example, the log ends like this:

~~~text
[valid record 101][valid record 102][length][incomplete payload...]
~~~

Recovery must run when the writer has stopped or under an exclusive lock protecting the same log. If a writer is still appending during the scan, the file size and end offset may change between reads; the reader might misinterpret an actively written frame as a truncated frame.

Recovery scans sequentially from a known offset:

1. Read the complete length prefix.
2. Check that the length is within allowed limits.
3. Read the rest of the frame completely.
4. Recompute the checksum and compare.
5. Check the sequence against the log rules.
6. Record the offset immediately following the last valid record.

If EOF occurs in the middle of the length or payload at the end of the file, the last record is incomplete. The application can truncate the tail back to `validEndOffset` if the append-only format guarantees that preceding records are independent and valid.

If a checksum is wrong or a sequence is anomalous in the middle of the log, do not automatically truncate everything after it and continue as if nothing happened. This could be mid-log corruption, a hardware error, or a writer bug. Quarantine the log, report the error, and follow the backup/recovery policy.

## 14. Example of Scanning and Detecting an Incomplete Tail

The following example demonstrates reading length-prefixed frames with size bounds. The `readAt` method loops to handle partial reads:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static boolean readAt(FileChannel channel, ByteBuffer target, long offset)
        throws IOException {
    while (target.hasRemaining()) {
        int count = channel.read(target, offset + target.position());
        if (count < 0) {
            return false;
        }
        if (count == 0) {
            throw new IOException("Read made no progress at offset " + offset);
        }
    }
    return true;
}

static long findValidEnd(FileChannel channel) throws IOException {
    final int maxBodyLength = 16 * 1024 * 1024 + 22;
    long fileSize = channel.size();
    long offset = 0;

    while (offset < fileSize) {
        ByteBuffer lengthBuffer = ByteBuffer.allocate(Integer.BYTES);
        if (!readAt(channel, lengthBuffer, offset)) {
            break; // Trailing header is truncated.
        }
        lengthBuffer.flip();
        int bodyLength = lengthBuffer.getInt();

        if (bodyLength < 22 || bodyLength > maxBodyLength) {
            throw new IOException("Invalid length at offset " + offset);
        }

        long frameSize = Integer.BYTES + (long) bodyLength;
        if (frameSize > fileSize - offset) {
            break; // Trailing payload lacks enough bytes.
        }

        ByteBuffer body = ByteBuffer.allocate(bodyLength);
        if (!readAt(channel, body, offset + Integer.BYTES)) {
            break;
        }
        body.flip();

        // Remaining steps: decode sequence/type/payload, verify CRC32C,
        // validate sequence, and only then accept the frame.
        validateBody(bodyLength, body);
        offset += frameSize;
    }
    return offset;
}
~~~

`validateBody` is format-dependent: it must compute CRC32C over the specified bytes, check the sequence, and validate the payload. The example only returns the offset after the last valid frame; it does not truncate on its own. Before modifying the file, recovery should keep a backup or log the offset and reason.

If the returned offset is smaller than the file size, the application only truncates the tail while holding an exclusive lock and having determined per policy that it is an incomplete last record. After truncating, call `force` as required to sync the file size change. Do not use this rule to hide mid-log corruption.

## 15. Segment Rotation

A single log can grow indefinitely, causing replay, backup, and recovery times to grow longer and longer. Segment rotation splits the log into multiple files bounded by size or sequence range:

~~~text
logs/
  segment-000001.log
  segment-000002.log
  segment-000003.log
  active.log
  manifest.json
~~~

When a segment reaches its limit:

1. Finish writing the current record.
2. Force the segment per policy.
3. Close the segment and mark the final generation/sequence.
4. Create a new segment with an appropriate header and version.
5. Update the manifest or commit marker per protocol.
6. Only after the new segment is published does the writer switch to writing to it.

Segment names should be unique and never reused. Closed segments should be immutable so readers, backups, and checksums can rely on stable contents.

## 16. Manifest and Consistency During Rotation

A manifest can record the list of committed segments along with their sequence ranges:

~~~json
{
  "generation": 8,
  "segments": [
    {"name": "segment-000001.log", "firstSequence": 1, "lastSequence": 500},
    {"name": "segment-000002.log", "firstSequence": 501, "lastSequence": 920}
  ],
  "active": "segment-000003.log"
}
~~~

The manifest is critical metadata. If the manifest points to a segment that was not forced or does not exist after a crash, the reader may fail to start. A publication order must be defined:

- Write and force the new segment/header.
- Publish the new manifest using a safe replacement procedure.
- Sync the namespace within platform capabilities if the durability policy requires it.
- Only clean up obsolete data after the new manifest is committed.

If the manifest can be reconstructed by scanning the directory and reading segment headers, treat it as a derived index and design a rebuild path. If the manifest is the sole source of truth identifying valid segments, back it up and verify it as core data.

## 17. Snapshots and Compaction

Replaying the entire log from the beginning can become slow as the record count grows. A snapshot stores the state built up to a sequence N:

~~~text
snapshot-N.dat  = state after applying records 1..N
log segment     = records from N+1 onward
~~~

On startup, the application loads snapshot N and replays the portion of the log with sequences greater than N. The snapshot must include the checkpoint sequence, schema version, and checksum to establish the exact boundary.

A safe snapshot procedure:

1. Choose a committed checkpoint N.
2. Build a temporary snapshot from the state corresponding to N.
3. Write, verify checksums, and force the snapshot.
4. Publish the new snapshot using an atomic move or appropriate commit protocol.
5. Update the manifest to reference snapshot N.
6. Delete old segments only after the new manifest is committed and recovery no longer needs them.

If a crash occurs before the manifest update step, the new snapshot may simply be an orphan file; the old snapshot and log must still be sufficient to recover. If logs are deleted before the snapshot is durably published, data can be lost.

Compaction can merge multiple segments or discard records already covered by a snapshot. Perform it only after verifying the snapshot, manifest, backups, and that readers are no longer using the old segments.

## 18. Idempotency and Retries

A caller may resend a request if it receives no response due to a timeout, even if the record was actually appended and committed. If a retry creates an identical new record, the business operation may be applied twice.

Ways to handle this:

- Attach a unique idempotency key to each business command.
- Store the key in the record or index and reject already-processed keys.
- Use sequence/generation so the caller can look up the commit outcome.
- Design compensating events when old records cannot be deleted or modified.

You cannot infer that an operation did not commit just because the caller received an `IOException`. The error can happen after the bytes were written or after publication. When the state is unknown, recovery must check the log and idempotency key before retrying.

## 19. Append-Only Does Not Mean Never Deleting

During active operation, committed records are not modified in place. However, logs can be archived, compacted, or have old segments deleted according to a retention policy once snapshots/backups are sufficient for recovery.

If business data needs to be deleted, you can append a tombstone or deletion event. A tombstone represents a logically deleted state; it does not immediately erase old bytes from the log. If physical deletion or retention regulations apply, controlled compaction and an appropriate backup process are required.

## 20. Testing an Append-Only Log

Tests should cover:

1. Appending one record and multiple records; replay produces the exact state.
2. Sequences increase continuously without duplicates or out-of-order entries.
3. Empty payload, maximum allowed payload, and oversized payload.
4. Length prefix truncated at every byte position.
5. Truncated trailing payload.
6. Invalid checksum at the last record and in the middle of the log.
7. Process termination before/after write, force, and publish.
8. Multiple threads appending through a single-writer queue.
9. Multiple processes appending with a stable lock file.
10. Group commit failures and retries after an ambiguous commit outcome.
11. Segment rotation at exact record boundaries.
12. Missing, stale manifest or manifest pointing to a nonexistent segment.
13. Snapshot and compaction crashes at every step.
14. Replay from a snapshot yields the same result as replaying the full log.
15. Idempotency keys preventing duplicate processing on caller retries.
16. Backing up/restoring a group of segments and verifying checksums.

Crash tests should create controlled partial-write states or stop the process at deterministic hooks. Killing a process does not fully simulate power loss; if power-loss guarantees are needed, test on the target filesystem and storage device.

## 21. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Concatenating payloads without framing | Reader cannot find record boundaries | Use delimiter, length prefix, or fixed-size |
| Using timestamps as the sole ordering | Duplicates or reversed order when clock changes | Use sequence/offset |
| Not bounding length | Corrupted header can cause huge allocations | Validate length before allocation |
| Assuming one write writes the entire frame | Record may miss bytes | Loop until buffer is exhausted |
| Multiple writers using APPEND without locking | Frames may interleave or sequences duplicate | Single writer or lock covering the frame |
| Acknowledging caller before force | Caller assumes data is durable before meeting policy | Acknowledge after commit/group force |
| Truncating everything after a checksum error | Can hide mid-log corruption | Only trim tail after proving last record is incomplete |
| Deleting segments before snapshot/manifest commit | Insufficient data left to replay | Commit snapshot and manifest before retention |
| Non-idempotent retries | A business command is applied twice | Idempotency key and commit status check |
| Assuming append-only needs no backup | Log can still be corrupted or deleted | Backup, checksum, and restore tests |

## 22. Design Checklist

- [ ] Define record framing and byte order.
- [ ] Include format version, record type, and payload limits.
- [ ] Calculate length in bytes, not character count.
- [ ] Use monotonically increasing sequences within the defined scope.
- [ ] Checksum covers length and critical fields.
- [ ] Handle partial writes and do not assume a single write is complete.
- [ ] Choose a single-writer or locking protocol for multiple writers.
- [ ] Distinguish written, forced, committed, and acknowledged.
- [ ] Choose per-record force or group commit based on durability/latency.
- [ ] Recovery scans frames, sequences, and checksums before accepting the log.
- [ ] Run recovery when the writer is stopped or under an exclusive lock; do not scan/truncate concurrently with appends.
- [ ] Truncate only an incomplete tail according to an explicit policy.
- [ ] Use segment rotation and a manifest with generation.
- [ ] Create a snapshot before compacting or deleting old segments.
- [ ] Design idempotency for caller retries.
- [ ] Back up and run restore tests periodically.

## 23. Self-Check

1. How does an append-only log store changes and how is the current state produced?
2. Why does a record need a length prefix or delimiter?
3. What issues do sequence numbers help detect?
4. How does CRC32C differ from a MAC or digital signature?
5. Why does a single `FileChannel.write` call not necessarily write the entire `ByteBuffer`?
6. How does group commit improve throughput and what is the trade-off?
7. When is recovery allowed to truncate the log tail?
8. Why must mid-log corruption be handled differently from a truncated tail?
9. In what order must manifests and snapshots be published before deleting old segments?
10. How does an idempotency key help when a caller retries after an error with an ambiguous commit outcome?

An append-only log preserves change history by appending records, making replay and update-progress verification straightforward. To make this model reliable, every record must have framing, a sequence, and a checksum; the writer must handle partial writes, lock the right scope, and acknowledge after the chosen commit milestone. Recovery must distinguish an incomplete tail from mid-log corruption, while segments, manifests, and snapshots must be published in a recoverable order. When these rules are tested alongside backups and idempotent retries, an append-only log becomes a solid foundation for file storage with history and recoverability.
