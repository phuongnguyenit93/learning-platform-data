# Designing Write Acknowledgements Based on the Chosen Durability Level

An append-only log storage system must clearly tell callers how far a record has been persisted. If an API returns "success" immediately after a `write` call, the caller may mistakenly assume the data will survive a power loss. If the API waits for `force` after every single record, latency can rise and throughput can drop significantly.

Therefore, the log-writing service must define **durability levels** and the **meaning of an acknowledgement**. An acknowledgement might mean only that the request was accepted into a queue, data left the Java buffer, the write call finished, or the system requested a file sync. Callers must know exactly what is guaranteed before taking a downstream business action that depends on the record.

This lesson belongs to **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing persistent file storage in Java using `Path`, `Files`, record formats, and directory organization. For an append-only log, you need framing, write ordering, `force`, group commit, handling ambiguous outcomes, and recovery. The goal is to provide acknowledgements matching data requirements, rather than using a single "write succeeded" state for every guarantee level.

Examples use Java 11 or later APIs. The batch example uses `record` syntax introduced in Java 16; on Java 11, `PendingRecord` can be replaced with a `static final` class holding the corresponding fields.

## 1. Why Must Acknowledgement Levels Be Defined?

Suppose a service receives a transaction write request. It writes the payload to the log and returns HTTP 200 or completes a `CompletableFuture`. The caller may treat that response as proof that the transaction was saved. Yet if the data only resides in a Java buffer or the OS page cache, a power failure can wipe it out.

Conversely, waiting for device synchronization on every write can increase latency. Under heavy load, forcing every individual record hurts throughput, whereas multiple records can be synced together in one pass via group commit.

Before designing the API, answer:

- Does the caller need to know the request was accepted or that the data was persisted?
- Is losing the most recent records acceptable if the process crashes?
- Is data loss acceptable if the OS crashes or the machine loses power?
- Must the record be guaranteed committed before sending a business response?
- Can multiple records be batched and synced together?
- If `force` returns an error or the client times out, how do you determine whether the record committed?

A well-designed API communicates the acknowledgement level directly in method names, result types, or contract documentation. Never use the word "durable" if you only called `write` or `flush`.

## 2. Distinguishing write, flush, close, and force

Data written to a file passes through several layers. With character streams, data may pass through character buffers, charset encoders, byte buffers, Java APIs, the OS page cache, filesystem, drivers, and storage hardware.

| Operation | Meaning | What Is Not Guaranteed |
|---|---|---|
| Enqueuing request | Service accepted responsibility per queue policy | Data may not yet be written to the file |
| `write` completes | Bytes were transferred via the write API per contract | Does not prove bytes reached stable storage |
| `flush` | Flushes buffers of the relevant Java stream layers | Not equivalent to `fsync` |
| `close` | Completes and releases stream/channel; buffered writers usually flush remaining bytes | Does not implicitly guarantee physical sync |
| `FileChannel.force` | Requests syncing file updates per API contract | Still depends on provider, filesystem, drivers, and hardware |
| `FileDescriptor.sync` | Requests syncing modified data and attributes of the file descriptor | Does not replace transactions, backups, or recovery |
| Transaction commit | Application publishes an aligned logical completion state | Requires explicit commit markers and sync ordering |

With `FileChannel`, `force(boolean metaData)` requests syncing file updates. `force(false)` requests syncing file content; metadata may also be synced if needed to read the content back. `force(true)` requests syncing both file content and metadata.

The strongest guarantee of `force` applies to files on local storage devices per the Java contract. Remote files do not share the same guarantee. Additionally, hardware, firmware, or controllers can maintain their own caches and behaviors. Thus, `force` is a crucial API boundary, not a platform-independent promise that no device can ever lose data.

## 3. Defining Acknowledgement Levels

An append-only log service can define the following levels. Level names are application conventions; document the exact condition required to reach each level.

| Level | Suggested Name | Acknowledgement Condition | Remaining Risk |
|---|---|---|---|
| A0 | ACCEPTED | Request passed basic validation and entered internal queue | Can be lost if process dies before worker writes |
| A1 | WRITTEN | Entire frame written via file API; buffer fully consumed | May still reside only in OS cache |
| A2 | JAVA_FLUSHED | Relevant Java buffers have been flushed/closed | Device sync not guaranteed |
| A3 | FILE_SYNCED | `force` or `sync` completed successfully on the file | Still subject to provider, filesystem, controller, and device behavior |
| A4 | COMMITTED | Record written, synced per policy, and required commit markers/metadata published | Must understand directory sync limits and deployment environment |

Not every application needs every level. A diagnostic logger may accept A0 or A1. A journal supporting business recovery may require A3 or A4 before returning confirmation.

A2 is a useful intermediate milestone only when the write path includes Java stream buffering like `BufferedOutputStream` or `BufferedWriter`. With `FileChannel` writing `ByteBuffer` directly, there is no Java stream buffer to flush; describe state using channel writes and `force` instead.

Also distinguish **visibility** from durability. Another process can read data from the page cache before it is durable. The fact that a reader sees a record does not prove the record reached A3.

### 3.1. The Acknowledgement Contract Must Specify What Is Protected

When acknowledging a record, clearly state:

- Which record ID or sequence number reached the acknowledgement level.
- Which acknowledgement level was reached.
- Whether the acknowledgement applies to a single record or an entire batch.
- If writing fails, whether the outcome is `FAILED` or `UNKNOWN`.
- Whether the caller can retry directly or must query state first.
- Whether the acknowledgement includes metadata needed to locate the record after a restart.

For instance, a result object can carry sequence number, transaction ID, durability level, and completion timestamp. Avoid returning a bare `boolean` if callers need to distinguish "not written", "written but unsynced", and "indeterminate outcome".

## 4. Designing Frames for an Append-Only Log

An append-only log usually stores multiple consecutive records in one file. To acknowledge and recover accurately, each record needs explicit boundaries.

A simple frame might look like:

~~~text
+----------+---------+----------+-------------+----------+
| Magic    | Version | Length   | Sequence ID | Payload  |
+----------+---------+----------+-------------+----------+
| 4 bytes  | 2 bytes | 4 bytes  | 8 bytes     | N bytes  |
+----------+---------+----------+-------------+----------+
| Checksum |
+----------+
~~~

Typical field roles:

- **Magic:** identifies the log type and detects wrong files.
- **Version:** defines frame structure.
- **Length:** byte count of payload or total data section per convention.
- **Sequence ID:** record order in the log.
- **Transaction ID:** identifies the operation for safe retries.
- **Payload:** business content or event.
- **Checksum:** detects truncated frames or unintended byte changes.

Specify byte order, encoding, length limits, checksum calculation, and handling of unsupported versions. Never use Java character count for payload length when payloads are UTF-8 encoded; length must be the actual byte count.

`Length` must be validated before allocating buffers. If a header declares a multi-gigabyte payload while the application limit is a few megabytes, the reader must reject it instead of blindly allocating based on input data.

CRC32C is suitable for detecting accidental corruption in frames. Checksums do not authenticate origin: if someone modifying the file can update both payload and checksum, an HMAC or digital signature with separately managed keys is needed.

## 5. Writing a Complete Frame Before Acknowledging

A single `FileChannel.write` call does not necessarily consume the whole `ByteBuffer`. The application must continue writing until the buffer is empty. Never acknowledge `WRITTEN` when only part of a frame has been written.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);

        if (written < 0) {
            throw new IOException("Channel ended while writing");
        }
        if (written == 0) {
            throw new IOException("Write made no progress");
        }
    }
}
~~~

This helper treats a zero-progress write on a blocking-mode file channel as an error to avoid an infinite busy loop. In concrete designs, verify provider behavior and apply an appropriate error-handling strategy.

Example appending a pre-encoded frame:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long appendFrame(Path log, byte[] frame) throws IOException {
    Path absolute = log.toAbsolutePath().normalize();
    Files.createDirectories(absolute.getParent());

    try (FileChannel channel = FileChannel.open(
            absolute,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        long offset = channel.size();
        channel.position(offset);

        writeFully(channel, ByteBuffer.wrap(frame));
        return offset;
    }
}
~~~

The function above only illustrates writing a complete frame. It assumes a **single writer** or that the caller holds a writer lock enclosing reading `size`, setting `position`, and writing. If multiple writers execute concurrently, two writers could read the same offset or interleave writes. Use a single writer thread/queue, an in-JVM lock, and a sidecar `FileLock` when multiple processes exist.

This function also does not call `force`, so its result represents only an API-level write, not a durable confirmation.

## 6. Acknowledging After Writing and Syncing the File

If the requirement is to acknowledge only after the log content has been requested to sync, call `force` after the entire frame has been written.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long appendAndForce(Path log, byte[] frame) throws IOException {
    Path absolute = log.toAbsolutePath().normalize();
    Files.createDirectories(absolute.getParent());

    try (FileChannel channel = FileChannel.open(
            absolute,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        long offset = channel.size();
        channel.position(offset);

        writeFully(channel, ByteBuffer.wrap(frame));
        channel.force(true);

        return offset;
    }
}
~~~

When the method returns normally, the whole frame was written and the `force(true)` call finished per the channel contract. The service can treat this as the A3 boundary on a verified local filesystem.

Limitations to understand:

- The method assumes a single writer or an active writer lock.
- If the log was newly created, durability of the filename entry in the directory may require platform-specific directory metadata syncing.
- `force(true)` does not automatically give network filesystems the same semantics.
- If `force` throws `IOException`, part or all of the data may still have reached the device; business state may be `UNKNOWN`.
- Closing the channel after `force` releases resources; it does not replace `force`.

Do not return A3 merely because `write` succeeded or because another reader observed the data.

## 7. FileDescriptor.sync When Using OutputStream

If an application uses `FileOutputStream`, flush Java buffers and call `sync`:

~~~java
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void appendAndSync(Path log, byte[] frame) throws IOException {
    try (FileOutputStream output =
            new FileOutputStream(log.toFile(), true)) {
        output.write(frame);
        output.flush();
        output.getFD().sync();
    }
}
~~~

The second constructor argument `append=true` requests appending. However, this example still needs a single-writer or inter-process locking protocol to avoid competing writers. Never assume a single `write` call for an entire frame always yields an intact record against other writers.

`sync()` requests syncing modified data and attributes of the file descriptor. It can throw `SyncFailedException`. If `sync` fails, never return a durable acknowledgement.

For append logs needing fine-grained control over offsets, partial writes, and batching, `FileChannel` generally provides clearer control. Regardless of API, the acknowledgement contract must rest on the actual sync operation that completed.

## 8. Why Not Force After Every Record?

`force` may need to wait for the kernel, filesystem, drivers, and storage device to finish syncing. If you force after every record, the system pays a sync cost per transaction.

For instance, if 1,000 records arrive in a short burst, forcing each record can incur 1,000 waits. If 100 records are batched and forced once, one sync protects the whole batch, provided the application acknowledges those records only after the batch `force` finishes.

This is **group commit**.

Group commit can improve throughput by:

- Combining multiple frames into one or a few writes.
- Reducing the number of `force` calls.
- Reducing user-kernel context switches.
- Utilizing device caching and command queuing.

In exchange, early records in a batch wait for subsequent records or for the batch size/time threshold. Thus, group commit trades off latency for throughput.

## 9. Designing Group Commit

A single writer can receive requests from multiple threads via a queue:

~~~text
Caller A ----\
Caller B -----+--> Queue --> Single writer --> Append frames
Caller C ----/                              |
                                             v
                                      Batch threshold
                                             |
                                             v
                                       force(true)
                                             |
                         +-------------------+------------------+
                         |                   |                  |
                      Ack A               Ack B              Ack C
~~~

A batch can be closed when one of these conditions is met:

- Maximum record count reached.
- Maximum byte count reached.
- Maximum batch collection time elapsed.
- A record requests a higher acknowledgement level.
- The service is shutting down and must flush the final batch.

Bound the queue to create backpressure. If the queue is unbounded and producer rate exceeds write rate, memory can grow endlessly. When the queue is full, the API must block, reject, or return an overload status per contract.

### 9.1. Milestones Within a Batch

A batch should have explicit states:

1. **ENQUEUED:** record accepted into the queue.
2. **ENCODING:** frame being built and validated.
3. **WRITING:** writer writing frames to the log.
4. **WRITTEN:** all bytes of frames in the batch written through the channel.
5. **SYNCING:** writer invoking `force`.
6. **DURABLE:** `force` completed successfully at the required level.
7. **ACKED:** outcome delivered to callers.

Transition records to `DURABLE` only after `force` succeeds. If a caller requires A1, the service may acknowledge after `WRITTEN`; if a caller requires A3, it must wait for `DURABLE`.

Never send an ack upon enqueue if the API promised A3. If the API supports multiple levels, store each caller's requested level with the request and satisfy the highest needed level before completing each future.

## 10. Conceptual Example with Batches and CompletableFuture

The pattern below illustrates batching records and completing futures after `force`. Queue management, shutdown, and retries must be implemented in a real writer service.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.util.List;
import java.util.concurrent.CompletableFuture;

record PendingRecord(
    long sequence,
    byte[] frame,
    CompletableFuture<Long> durableAck
) {}

static void writeBatch(
        FileChannel channel,
        List<PendingRecord> batch) throws IOException {

    for (PendingRecord record : batch) {
        writeFully(channel, ByteBuffer.wrap(record.frame()));
    }

    channel.force(true);

    // Complete acks only after force succeeds.
    for (PendingRecord record : batch) {
        record.durableAck().complete(record.sequence());
    }
}
~~~

This example assumes the channel is exclusively owned by the writer thread and the batch is frozen so producers cannot mutate frames. Real code must handle cases such as:

- Write failing mid-batch.
- `force` failing.
- Future canceled by caller.
- Writer shutting down.
- One record requesting A1 while another requests A3.
- Exceptions when completing callbacks or delivering results.

Never call `complete` before `force` hoping to fix the outcome if `force` fails. Callers may already have performed business actions based on the ack.

## 11. Write and Force Failures: Outcome May Be UNKNOWN

If `write` throws `IOException`, part of the frame may have been written. If `force` throws an error, data may have been partially or fully synced, yet the application lacks contractual confirmation of success.

Do not automatically classify every error as "nothing written". A realistic set of states is:

- **NOT_WRITTEN:** known for certain no bytes were sent to the file.
- **PARTIALLY_WRITTEN:** part of the frame was written.
- **WRITTEN_NOT_SYNCED:** full frame was written, `force` has not succeeded yet.
- **SYNC_UNKNOWN:** `force` was called but returned an error or connection broke, leaving the result indeterminate.
- **DURABLE_ACKED:** `force` completed successfully and ack was emitted per policy.

When the state is `UNKNOWN`, callers must not retry using a new record with a different ID, as that could create duplicate transactions. Use a stable transaction ID/idempotency key to check whether the request already exists in the log.

## 12. Idempotency and Sequence Numbers

A caller may resend a request after a timeout because it does not know whether the server finished writing. If the server committed but the response was lost, retrying can create a duplicate.

To handle this:

- Each business operation carries a stable **idempotency key**.
- Each record has a sequence number or log sequence number (LSN).
- The log can store the transaction ID and business outcome.
- On receiving a retry, the writer looks up committed transaction IDs before writing a new record.
- Callers can query status by transaction ID after a timeout.

Example:

~~~text
Request transaction ID = TX-8F2A
        |
        v
Append record TX-8F2A
        |
        v
force succeeds
        |
        v
Server sends ack
        |
        +---- response lost on network
                    |
                    v
Caller retries TX-8F2A
                    |
                    v
Server looks up log/index
                    |
                    v
Already committed -> return old result, do not append again
~~~

Sequence numbers detect gaps or wrong ordering. However, sequence numbers must be assigned under the same exclusive writer mechanism. Never assign numbers on multiple independent threads assuming append order will match assignment order.

If a transaction ID is missing from the index after a restart, scan the log or rebuild the index from committed records. The index can be treated as an acceleration structure; the log is the primary data source if designed that way.

## 13. Recovering the Log After a Crash

On startup, readers should scan the log frame by frame rather than reading up to EOF and treating every byte as a valid record.

Scan workflow:

1. Read magic and version.
2. Read length, verify bounds.
3. Read full sequence ID, transaction ID, and payload.
4. Read checksum.
5. Recompute checksum and compare.
6. Verify sequence against log rules.
7. Add only valid frames to recovered state.
8. Record the offset of the last valid frame.

If EOF occurs in the middle of the final frame, it may be a crash-truncated tail. The application can locate the last valid offset and apply a tail-truncation policy under the writer lock after saving diagnostic logs or backups as required.

If a checksum fails in the middle of the log, do not automatically truncate everything after it and continue as if nothing happened. That can indicate severe data corruption. Quarantine the log, report an error, and restore from a backup or suitable replica.

A valid final frame does not prove it received an A3 ack. If the application crashed after `force` before sending the ack, the record may be durable while the caller received no response. Idempotency keys allow callers to query or retry without creating duplicates.

## 14. Handling an Incomplete Tail

An append-only log can contain an incomplete trailing frame if the process stopped mid-write. Establish rules to distinguish:

- EOF right at a frame boundary: log ended cleanly.
- EOF mid-header: last frame truncated.
- EOF mid-payload: last frame truncated.
- EOF before checksum: last frame incomplete.
- Checksum mismatch: frame corrupted or invalid format.

When an incomplete tail is detected, do not immediately return scanned data as if the log were completely healthy. The recovery routine must record the condition and repair under an exclusive lock.

If truncating back to the last valid offset:

1. Acquire the writer lock.
2. Confirm no other writer is appending.
3. Preserve a copy or log the error if policy requires.
4. Call `truncate(offset)` on `FileChannel`.
5. Call `force(true)` to request syncing the size change.
6. Rebuild indexes and sequence state.
7. Record that the tail was recovered.

Never truncate while readers or other processes still use the log without a coordination protocol.

## 15. Syncing Content and Metadata

Appending to an existing file updates content and may change file size. `force(false)` requests syncing content; metadata may also be synced if needed for the content. `force(true)` requests syncing both content and metadata.

For newly created logs, beyond file content there is the name entry in the directory. Java NIO provides no uniform way to sync directory metadata across every platform. Thus, if guarantees must survive power loss immediately after creating or renaming a log, identify a directory sync mechanism suited to the target OS and filesystem.

Do not claim a single `force(true)` call on a new file always guarantees the log name exists after every power-loss scenario on every provider. Test in the target environment and document the scope of guarantees.

## 16. Controlled Shutdown

When an append-only log service shuts down normally, handle pending requests:

1. Stop accepting new requests or enter a draining state.
2. Wait for active producers to finish enqueuing.
3. Close the current batch.
4. Write all accepted records per policy.
5. Call `force` if required to meet durable acknowledgement commitments.
6. Complete futures for records that met the required level.
7. Reject or fail records not yet processed.
8. Close `FileChannel` and executors.

Shutdown hooks can assist normal termination requests, yet do not run on every type of crash or kill. Never rely on shutdown hooks to protect data during power loss.

If shutdown has a time limit, explicitly define which records are allowed to remain unwritten. Records previously acknowledged as A3 must honor their published commitment; A0-only records may be lost per the policy communicated to callers.

## 17. Timeouts and Lost Responses

A server may finish `force` successfully while the caller times out before receiving the ack. From the caller's perspective, the status is unknown. This differs from the server returning an error before starting the write.

API design should support:

- Sending an idempotency key with every request.
- Querying status by key.
- Returning the sequence number and durability level achieved.
- Allowing retries with the same key without appending duplicates.
- Distinguishing ack timeouts from actual write failures.
- Never promising that a timeout means the transaction rolled back.

A response can carry states `PENDING`, `WRITTEN`, `DURABLE`, `FAILED`, or `UNKNOWN`. Define state names in the contract; avoid a vague `SUCCESS`/`ERROR` enum for every case.

## 18. Choosing Acknowledgement Levels by Data Type

| Data Type | Suitable Level | Reason |
|---|---|---|
| Reconstructible debug logs | A0 or A1 | Prioritizes throughput; losing most recent logs is acceptable |
| Telemetry and metrics | A1 or batch A3 | Can accept losing a small defined window |
| Audit logs | A3 or A4 | Requires confirmation after sync per policy |
| Financial transactions or critical state | A3/A4 with idempotency and recovery | Must not acknowledge prior to defined durable commit |
| Events used to rebuild state | Group commit A3 | Can batch, yet needs sequences and frame validation |
| Rebuildable caches | A0/A1 | Can prioritize latency over durability |

These are only directional examples. Final levels must come from business requirements, retention rules, recoverability, and hardware characteristics.

Not all audit logs automatically require forcing after every single record. Group commit can be used if callers only receive acks after the batch `force` and batch latency meets requirements.

## 19. Testing the Acknowledgement Contract

Test the exact semantics of each level, not merely that write methods return without throwing exceptions.

| Test | How to Execute | What to Verify |
|---|---|---|
| A0 queue | Enqueue record then stop writer before write | API does not describe A0 as durable data |
| A1 write | Write frame and verify buffer exhausted | Sequence and byte count match |
| A2 flush | Use `BufferedOutputStream`/`Writer` and flush | Java buffers flushed; does not claim `force` |
| A3 force | Write batch then `force(true)` | Durable ack emitted only after `force` succeeds |
| Force failure | Inject `IOException` at `force` | No durable ack emitted; outcome may be `UNKNOWN` |
| Partial write | Use test channel writing partial chunks | Writer continues to end of frame or reports error |
| Crash mid-frame | Kill process while appending | Recovery detects incomplete tail |
| Crash after force before ack | Stop process after force before response | Retry with same idempotency key creates no duplicate |
| Group commit | Submit multiple records in one batch | All durable acks emit only after batch force |
| Full queue | Drive producer load above writer speed | Backpressure or rejection obeys contract |
| Sequence | Submit concurrent requests | Sequences increase in commit order |
| Checksum | Flip bytes in frame | Reader detects error |
| Mid-log corruption | Corrupt a non-trailing frame | Recovery quarantines/errors rather than blindly truncating |
| Shutdown | Stop service with pending batch | Records processed per drain policy |
| Lost response | Server commits while caller times out | Query/retry by transaction ID returns consistent result |

Use separate test processes to simulate kills and crashes. Do not use normal application shutdown to represent power loss. Never run power-loss or hardware-failure tests against live production data stores.

## 20. Observability and Operations

To evaluate acknowledgement behavior, record dedicated metrics:

- Enqueued record count.
- Fully written frame count.
- Successfully forced record count.
- Batch count and average records per batch.
- Queue wait duration.
- Write duration.
- Force duration.
- Latency from enqueue to durable ack.
- Partial write counts, force failures, and `UNKNOWN` outcomes.
- Tail records recovered on startup.
- Duplicate retries by idempotency key.

Never log sensitive payloads into operational logs. Use protected sequence numbers, transaction IDs, and record IDs for tracing.

Monitor p50, p95, and p99 percentiles for durable ack latency. High throughput with high p99 latency can trigger caller timeouts and heavy retries, amplifying load on the system.

## 21. Design Checklist Before Emitting Acks

- Precisely identify whether the caller requires A0, A1, A2, A3, or A4.
- Never label `write` or `flush` as durable.
- Write the entire frame before marking `WRITTEN`.
- Use a single writer or proper lock to protect offsets and append order.
- Validate length, version, sequence, and checksum.
- Call `force` only after all required bytes are written.
- Emit durable acks only after `force` succeeds.
- With group commit, track which batch is protected by each `force`.
- Bound queues and batches to control memory, latency, and backpressure.
- Use transaction IDs so timeouts and retries never produce duplicates.
- Distinguish `FAILED` from `UNKNOWN` when `force` or network returns an error.
- Provide recovery for incomplete trailing frames.
- Never auto-truncate mid-log corruption.
- Check directory metadata requirements if guarantees depend on create/rename.
- Test on the target deployment filesystem and hardware.
- Document guarantees and limits explicitly in the API contract.

## 22. Principles to Uphold in Source Code

- Every write API must specify the exact condition for returning success.
- Separate `accepted`, `written`, `flushed`, `synced`, and `committed` states.
- Never return a durable ack before mandatory `force`/`sync` completes.
- Write all bytes of every frame and handle partial writes.
- Use framing, length limits, sequences, transaction IDs, and checksums.
- Use a single writer or writer locks to protect append ordering.
- Use group commit when balancing latency and throughput.
- Complete futures/callbacks after the milestone requested by the caller.
- When `force` fails, treat the outcome as indeterminate until recovery verifies it.
- Use idempotency keys to handle retries after timeouts or lost responses.
- Recover logs by scanning frames and locating the last valid offset.
- Distinguish truncated tails from mid-log corruption.
- Never confuse data visibility with power-loss durability.
- Never confuse syncing file content with syncing directory metadata.
- Test crashes, shutdowns, group commits, and sync failures in test environments.

Designing write acknowledgements is part of the storage protocol, not merely a return detail of a Java method. When acknowledgement levels are explicitly defined, an append-only log can balance latency and throughput while honoring its promise to callers. A record should be called durable only when the required write and sync steps have completed per policy, and the system provides recovery and retry recognition when outcomes are interrupted.
