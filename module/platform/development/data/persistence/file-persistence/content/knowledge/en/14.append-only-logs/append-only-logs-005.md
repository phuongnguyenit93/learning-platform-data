# Writing a Complete Record and Marking Valid Boundaries

## 1. Why a Single Append Does Not Guarantee a Complete Record

In an append-only log data store, an application appends new records to the end of a file. This avoids rewriting all existing data after each update, supports sequential recovery, and can improve throughput when batching multiple records.

However, a single `write()` call does not guarantee that the entire record was written at once. `FileChannel.write(ByteBuffer)` may write fewer bytes than remaining in the buffer. The application must loop until the buffer is completely consumed.

Even if the write loop finishes, the process can still be interrupted mid-way while writing the header, payload, checksum, or trailing marker. The file may then contain a partial trailing record. If a reader treats every byte from start to EOF as valid data, it can misread the incomplete portion as a complete record.

A log format must answer three questions:

1. At which byte does a record begin?
2. How many bytes long is the record, and is its content intact?
3. What signal proves the record was completely written according to the format?

This topic focuses on writing a complete record and marking valid boundaries. It is the foundation for building an append-only log that can be scanned, verified, and recovered after a failure.

## 2. Record Boundaries Must Be Explicitly Represented

Do not assume each `write()` call corresponds to one record. One record may require multiple writes and multiple reads. A file is merely a contiguous sequence of bytes; the application must define framing to establish boundaries.

A common structure:

~~~text
+----------+---------+----------+----------------+----------+-------------+
| Magic    | Version | Sequence | Payload length | Payload | Checksum    |
+----------+---------+----------+----------------+----------+-------------+
                                                               |
                                                               v
                                                        Commit marker
~~~

Components:

- **Magic:** byte sequence or number identifying the log format.
- **Version:** version of the record structure.
- **Sequence:** monotonically increasing number to detect duplicates, gaps, or ordering errors.
- **Payload length:** byte count of the content section.
- **Payload:** encoded or serialized business data.
- **Checksum:** detects corruption or unintended alterations.
- **Commit marker:** format-defined end marker, appearing only after the payload and checksum.

A commit marker does not make the write operation atomic. It is a framing component allowing readers to recognize whether a record is structurally complete. If the process stops before writing the complete marker, the reader can detect that the last record is incomplete.

Checksums and commit markers are also not anti-tampering authentication mechanisms. If protection against intentional data modification is required, a MAC or digital signature with proper key management is needed.

## 3. Choosing a Concrete Record Format

The example in this lesson uses a binary format with big-endian byte order:

| Field | Size | Meaning |
| --- | ---: | --- |
| Magic | 4 bytes | Identifies the file format |
| Version | 2 bytes | Record version |
| Flags | 2 bytes | Extension flags; currently 0 |
| Sequence | 8 bytes | Record sequence number |
| Payload length | 4 bytes | Length of payload in bytes |
| Payload | N bytes | Record content |
| CRC32C | 4 bytes | Checksum of version, flags, sequence, length, and payload |
| Commit marker | 4 bytes | Constant indicating a completely terminated record |

The header has a fixed size of 20 bytes. The trailer is 8 bytes. Total record size is:

\[
recordSize = 20 + payloadLength + 8
\]

The format must enforce a maximum payload limit. Without a limit, a corrupted or malicious length could cause the reader to allocate an enormous buffer, exhausting the heap.

The example uses a 16 MiB limit for payloads. This is an application choice, not a mandatory Java limit.

## 4. Rules for Considering a Record Valid

A reader accepts a record only when all of the following conditions hold:

1. Enough bytes exist for the fixed header.
2. Magic matches the format.
3. Version is supported.
4. Flags are within the defined set of values.
5. Sequence is valid and increases according to log policy.
6. Payload length is non-negative and within limits.
7. The file has enough remaining bytes for the entire payload and trailer.
8. Recomputed CRC32C matches the stored checksum.
9. Commit marker matches the specified value.

If bytes run out before completing the header or payload, that may be a truncated last record. If the header, checksum, or marker is invalid within a record that has sufficient length, treat it as a data error requiring investigation; do not automatically skip it and continue reading the next record.

For an append-only log, readers normally scan sequentially from the start. The next valid record starts immediately after the previous valid record. There is no safe way to locate the next boundary merely by searching for the magic bytes inside payloads, because payloads can contain the same byte sequence.

## 5. Preparing the Payload Before Writing

Complete payload encoding before starting to append. For example, a payload might be UTF-8 JSON, a serialized DTO, or a custom binary format.

~~~java
import java.nio.charset.StandardCharsets;

byte[] payload = "{\"event\":\"ORDER_CREATED\","
        .concat("\"orderId\":\"A-1024\"}")
        .getBytes(StandardCharsets.UTF_8);
~~~

In practice, explicitly specify the charset and schema of the payload. If using UTF-8 JSON, `length` must be the byte count after encoding, not the number of Java characters. A single Unicode character can occupy multiple UTF-8 bytes.

Building the payload before acquiring the lock also reduces critical section hold time. However, if the payload depends on a sequence assigned inside the lock, assign the sequence and finish framing in a consistent order.

## 6. Encoding a Record with ByteBuffer

The following example constructs a buffer containing the entire record. CRC32C (available since Java 9) is computed over `version`, `flags`, `sequence`, `length`, and `payload`; `magic` and `commit marker` are checked separately.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

final class LogRecordCodec {
    static final int MAGIC = 0x464C4F47; // "FLOG"
    static final short VERSION = 1;
    static final int COMMIT_MARKER = 0x434F4D54; // "COMT"

    static final int HEADER_BYTES = 20;
    static final int TRAILER_BYTES = 8;
    static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;

    static ByteBuffer encode(long sequence, byte[] payload)
            throws IOException {

        if (sequence < 0) {
            throw new IOException("Invalid sequence");
        }
        if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IOException("Invalid or oversized payload");
        }

        final int totalBytes;
        try {
            totalBytes = Math.addExact(
                    Math.addExact(HEADER_BYTES, payload.length),
                    TRAILER_BYTES);
        } catch (ArithmeticException e) {
            throw new IOException("Record size overflow", e);
        }

        ByteBuffer record = ByteBuffer.allocate(totalBytes)
                .order(ByteOrder.BIG_ENDIAN);

        record.putInt(MAGIC);
        record.putShort(VERSION);
        record.putShort((short) 0); // Flags not yet defined.
        record.putLong(sequence);
        record.putInt(payload.length);
        record.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(
                record.array(),
                Integer.BYTES,
                HEADER_BYTES - Integer.BYTES + payload.length);

        record.putInt((int) crc.getValue());
        record.putInt(COMMIT_MARKER);
        record.flip();

        return record;
    }
}
~~~

The buffer is built completely in memory before writing. This lets the application know the exact record length and avoid starting an append before the payload is ready.

For very large payloads, do not allocate a single buffer holding the entire record. Fixed-size buffers can be used to write in chunks, provided the exact same framing, checksum, and commit ordering are preserved. Every partial write must still be handled.

## 7. Writing a ByteBuffer Completely

`FileChannel.write()` returns the actual number of bytes written. If the buffer still has remaining data, you must keep calling it:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {

    int zeroWrites = 0;

    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);

        if (written == 0) {
            if (++zeroWrites > 16) {
                throw new IOException("No progress while writing record");
            }
            Thread.yield();
            continue;
        }

        zeroWrites = 0;
    }
}
~~~

With `FileChannel` on regular files, writes usually make progress. Nevertheless, the loop must check `hasRemaining()` so it never assumes a single write consumes the entire buffer.

The `zeroWrites` limit in the example is a defensive guard to prevent an infinite loop if the provider repeatedly writes zero bytes. This is not an I/O error retry mechanism: an actual `IOException` must still be propagated to the caller.

Do not increment the offset by the initial buffer size. Only `buffer.position()` and the returned byte counts reflect what was actually written.

## 8. Appending Records Under a Single Writer

The append example below assumes the caller already holds an exclusive lock on the data store and only one writer is writing to the log. In multi-threaded/multi-process systems, the critical section must enclose reading the end size, setting position, writing the entire record, and calling `force`.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static long appendRecord(
        FileChannel log,
        long sequence,
        byte[] payload) throws IOException {

    ByteBuffer record = LogRecordCodec.encode(sequence, payload);
    int recordBytes = record.remaining();

    long startOffset = log.size();
    log.position(startOffset);

    writeFully(log, record);

    // Sync log content and metadata before confirming durable.
    log.force(true);

    return startOffset + recordBytes;
}
~~~

Points to maintain:

- The channel must be opened with `WRITE` permission.
- No other writer may append outside the same locking protocol.
- Computing `startOffset` and writing the record must happen inside the same critical section.
- Confirm the record is durable only after `force` returns normally.
- If `write` or `force` fails, the end-of-file state may be indeterminate; recovery must run before the next append.

Example of opening the channel:

~~~java
FileChannel log = FileChannel.open(
        logPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE);
~~~

If the log already exists and its containing directory was durably created earlier, `force(true)` syncs the file's content and metadata within provider capabilities. If this is the initial creation of the log and it must survive power loss, the filename entry in the parent directory is separate metadata; a platform-appropriate directory sync mechanism is needed after file creation. Java SE does not provide a portable directory fsync guarantee across all providers.

Inter-process locking requires a separate stable lock file if the log is shared by multiple processes. Do not lock the log file directly and then replace that very file via atomic move, because the lock may stay attached to the old file object.

## 9. Why Must the Commit Marker Be Written After the Payload and Checksum?

The commit marker sits at the end of the record. The write order is:

~~~text
Header
   |
   v
Payload
   |
   v
Checksum
   |
   v
Commit marker
~~~

If the process stops while writing the payload, the file may lack part of the payload or trailer. Checking `length` allows the reader to detect that the file does not have enough bytes.

If the process stops before the marker is completely written, the reader will not accept the record. If the marker exists but the payload was altered, the checksum detects the error.

Do not write the marker first and the payload afterward. Doing so could let a reader see the end signal before the required data has been completely written.

Nor does a commit marker replace `force()`. A record with complete bytes, checksum, and marker may be visible in the page cache without having been requested to sync to the storage device. Therefore, distinguish:

- **Structurally complete:** the record has all fields, a valid checksum, and a valid marker when read.
- **Durable:** the necessary `force` call completed per the platform contract.
- **Acknowledged:** the caller received confirmation according to the application's commit policy.

## 10. Reading the Header with Positional Reads

Readers must read the exact number of header bytes before interpreting `length`. `read(buffer, position)` can be used to avoid mutating the channel's current position:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static boolean readFullyAt(
        FileChannel channel,
        ByteBuffer buffer,
        long position) throws IOException {

    int zeroReads = 0;

    while (buffer.hasRemaining()) {
        int read = channel.read(buffer, position);

        if (read < 0) {
            return false;
        }

        if (read == 0) {
            if (++zeroReads > 16) {
                throw new IOException("No progress while reading log");
            }
            Thread.yield();
            continue;
        }

        position += read;
        zeroReads = 0;
    }

    return true;
}
~~~

The method returns `false` if EOF occurs before the buffer is full. Callers must distinguish EOF at a record boundary from EOF in the middle of a header or payload.

When reading a file actively being updated by a writer, a reader may observe a temporary EOF because the last record has not finished writing. An online reader should wait for the next update or coordinate via locks/sequences. Never truncate the log simply because a reader sees an incomplete record while a writer is still active.

## 11. Scanning the Log and Verifying Each Boundary

A scan algorithm should:

1. Start at offset 0.
2. Read the complete fixed header.
3. Validate magic, version, flags, and length.
4. Compute total record size using safe `long` arithmetic.
5. Verify the file still has enough bytes for the payload and trailer.
6. Read the payload, checksum, and marker.
7. Recompute CRC32C.
8. Verify the sequence increases per the rules.
9. Only after all checks succeed, advance the offset to the next record.

Compute total size using `long` to avoid overflow:

\[
recordEnd = offset + HEADER\_BYTES + payloadLength + TRAILER\_BYTES
\]

Before using `recordEnd`, verify that `payloadLength` is within bounds and `recordEnd` does not exceed the current file size.

You can avoid addition overflow by computing record size in `long` and comparing against remaining bytes:

~~~java
long remaining = fileSize - offset;
long recordBytes = (long) HEADER_BYTES + payloadLength + TRAILER_BYTES;
if (recordBytes > remaining) {
    // Last record does not yet have enough bytes for payload or trailer.
}
~~~

Never allocate a buffer based on `length` before checking bounds. If the header is corrupted and `length` is huge, immediate allocation can trigger `OutOfMemoryError`.

## 12. Distinguishing an Incomplete Log Tail from Corrupted Data

Not every scan error can be handled by trimming the tail. Distinguish:

| Condition | Handling |
|---|---|
| EOF before enough bytes for the fixed header at end of file | Can be treated as a truncated trailing header |
| Valid header, but file lacks enough payload/trailer bytes per length | Can be treated as an incomplete last record |
| Invalid magic or version | Report format error or corruption; do not search for the next magic inside payload |
| Negative or out-of-bounds length | Reject record and investigate data |
| Enough record bytes, but wrong checksum | Treat as corruption or bad record; do not silently accept |
| Wrong commit marker despite full length | Treat as invalid/corrupted record and require explicit recovery policy |
| Duplicate or decreasing sequence | Detect ordering error or duplicate write |

A trailing record with an invalid checksum could be caused by a crash or by device failure. Looking at the checksum alone is not enough to prove the cause. A safe policy is to halt the scan, preserve evidence, and require controlled recovery rather than automatically discarding data.

If the format has a separate durably persisted checkpoint or durable sequence, it can be used to establish confirmed commit boundaries. However, the checkpoint must also have its own durability protocol and must never be updated before the data it confirms.

## 13. Recovering a Truncated Tail

If the scan definitively determines that only the end of the file lacks bytes relative to a valid header or length, the application may truncate the tail back to the offset of the last valid record. This must occur while holding an exclusive lock with no active writer running.

~~~java
static void truncateIncompleteTail(
        FileChannel log,
        long lastValidOffset) throws IOException {

    if (lastValidOffset < 0 || lastValidOffset > log.size()) {
        throw new IOException("Invalid recovery offset");
    }

    log.truncate(lastValidOffset);
    log.force(true);
}
~~~

Do not call this function simply because an online reader did not yet see enough bytes. Before truncating, ensure the writer has stopped or the log region is exclusively held.

After truncating, `force(true)` requests syncing file content and size metadata. If `force` fails, do not report recovery as complete.

For records with full length but bad checksums or bad markers, do not automatically truncate without an explicit policy. Save a copy for investigation, compare against backups/checkpoints, and decide recovery based on business requirements.

## 14. What Errors Do Sequence Numbers Help Detect?

Monotonically increasing sequences help readers detect:

- Duplicate records written due to caller retries after missing an acknowledgement.
- Missing records due to data loss or incomplete recovery.
- Out-of-order records.
- Log segments assembled from incompatible generations.

Example:

~~~text
Sequence: 41
Sequence: 42
Sequence: 43
Sequence: 43  <- duplicate
Sequence: 45  <- missing 44
~~~

Sequences do not prevent duplicate writes on their own. The writer must assign sequences under the same locking protocol and persist assignment state consistently. Callers should send an idempotency key if a request can be retried after an ambiguous commit error.

Do not reuse a sequence merely because the previous `force` threw an error. The record may have been completely written and even survive a restart even though the caller never received confirmation. Recovery must scan the log before assigning the next sequence.

## 15. What to Do When a Write or Force Fails

There are two distinct failure windows:

**Write fails mid-record**

- Part of the header or payload may have been written.
- The end-of-file offset may lie mid-record.
- Do not append a new record directly after the incomplete portion.
- Hold the lock, inspect state, and run recovery/truncation per policy.

**Force fails after write completes**

- The buffer may have been handed down to the OS.
- Part or all of the data may have reached the device.
- The application has no confirmation of successful durability.
- The caller must not receive a durable ACK.
- Recovery must scan to identify structurally valid records before retrying.

Do not automatically rewrite the entire record at the end of the log without scanning first. Doing so can create duplicate records or leave an invalid segment between two records.

If the application needs safe retries, store a business ID or idempotency key in the payload and define rules to detect already-present records.

## 16. Writing Batches While Preserving Individual Record Boundaries

A batch can contain multiple consecutive records:

~~~text
[Record 100][Record 101][Record 102][Record 103]
                         |
                         v
                     force(true)
                         |
                         v
              confirm batch durable
~~~

Each record must still have its own framing. If a crash happens mid-batch, scanning can accept the complete records at the beginning of the batch and detect the truncated final record.

However, if business requirements demand the entire batch be an atomic transaction, per-record framing is not enough. You need a batch header/trailer, transaction ID, or batch-wide commit record. Readers apply the batch only after seeing the batch commit marker and verifying all member records.

Define the contract clearly:

- Per-record commit: complete records are accepted independently.
- Per-batch commit: records in the batch take effect only when the batch marker is valid.
- Per-batch force: records are synced together, which does not automatically make the batch an atomic transaction.

I/O syncing and transaction boundaries are two separate properties.

## 17. Multiple Writers Need a Shared Append Protocol

If two threads or two processes both compute EOF and then write, both may pick the same offset. One writer may overwrite or interleave with the other depending on how the channel was opened and the filesystem.

Choose one of these models:

- A single writer receiving requests via a queue.
- An in-JVM lock combined with `FileLock` on a stable lock file.
- A region-locking protocol with explicitly defined offsets and ordering.

The critical section must enclose:

1. Reading size or determining the append offset.
2. Assigning the sequence.
3. Writing the complete header, payload, checksum, and marker.
4. Calling `force` per the commit policy.
5. Updating the durable sequence state.

If only the `write` is locked without locking sequence assignment or offset calculation, two writers can still produce duplicate or out-of-order records.

## 18. Testing Complete Records and Valid Boundaries

A test suite should cover:

| Scenario | What to Verify |
| --- | --- |
| Empty payload | Record has length 0, yet still has header, checksum, and marker |
| UTF-8 payload with multi-byte characters | Length is calculated in bytes, not character count |
| Payload at maximum limit | Accepted and read back accurately |
| Oversized payload | Rejected before allocating a large buffer |
| Partial `write()` | Loop continues writing until buffer is exhausted |
| Crash mid-header | Scan detects truncated header tail |
| Crash mid-payload | Scan detects missing bytes per length |
| Crash before commit marker | Last record is not accepted |
| Invalid checksum | Reports corruption, never silently skipped |
| Invalid marker | Record is invalid |
| Duplicate or decreasing sequence | Detects ordering error |
| Force failure | Does not send durable ACK |
| Two concurrent writers | No overlapping offsets or sequences |
| Mid-batch crash | Recovers according to record or batch policy |
| Tail truncation | Trims only the identified incomplete tail under an exclusive lock |

There should be unit tests for the codec and scanner using byte arrays/temp files, alongside integration tests with `FileChannel`. You can create fixtures by truncating files at every byte offset across the header, payload, checksum, and marker to verify the scanner always locates the exact last valid boundary.

Process-kill tests verify process crashes, but do not prove data survives power loss. Durability requires dedicated tests on the target filesystem and hardware environment.

## 19. Append and Recovery Procedure

An implementation workflow can use the following steps:

1. Encode payload and check size limits.
2. Acquire the writer lock per the data store protocol.
3. Scan or use verified state to determine the next offset and sequence.
4. Build the buffer containing header, payload, checksum, and commit marker.
5. Position the channel at EOF under the exclusive lock.
6. Write in a loop until the buffer is exhausted.
7. Call `force` per durability policy.
8. Only after `force` succeeds, confirm durability to the caller.
9. If write/force fails, mark the log as needing recovery and stop further appends.
10. During recovery, scan from the beginning to the last valid record, distinguishing an incomplete tail from corruption.
11. Truncate the tail only when proven safe, holding an exclusive lock, and call `force` after truncating.
12. Assign the next sequence based on the recovered log.

## 20. Pre-Production Checklist

| Question | Required Outcome |
| --- | --- |
| Is framing defined? | Explicit header, length, payload, checksum, and marker |
| Is there a payload limit? | Length is validated before allocation |
| Are version and sequence included? | Format and ordering can be verified |
| Are partial writes handled? | Loops until buffer is exhausted |
| Is marker written after payload/checksum? | Reader accepts only structurally complete records |
| Which fields does checksum cover? | Fixed, well-defined scope |
| Does reader check for sufficient bytes? | Never reads a record past EOF |
| How is an incomplete tail handled? | Recovery runs under an exclusive lock |
| Is corruption distinguished from a truncated tail? | Corrupted data is never silently skipped |
| When is `force` called? | Durable ACK only after successful `force` |
| How are multiple writers coordinated? | Single writer or locking protocol |
| Can retries create duplicates? | Sequence/idempotency keys in place |
| Do batches have separate transactions? | Batch markers if atomic batches are required |
| Tested truncating file at every position? | Scanner finds exact valid boundary |

A reliable append-only log must self-describe record boundaries via framing, verify lengths and checksums, and use a commit marker to identify structurally complete records. When writers handle partial writes, acknowledge only after the chosen durability milestone, and recovery distinguishes truncated tails from corruption, the system can recover in a controlled manner without mistaking partial bytes for valid data.
