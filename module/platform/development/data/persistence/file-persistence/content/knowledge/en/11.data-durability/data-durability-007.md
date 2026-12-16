# Designing Write Acknowledgement Timing for Callers

When an application writes data to a file, a "write succeeded" response can carry multiple meanings. The request may just have been placed in a queue, bytes may have left Java buffers, data may have been accepted by the operating system, or content may have been requested to synchronize to the storage device. For file replacement operations, the new data must also be published under the official name. If an API returns success too early relative to the guarantee the caller expects, a subsequent failure can lose data even though the caller received a success response.

Therefore, durable storage design must define an **acknowledgement point**: the exact step at which the system is permitted to reply that the operation succeeded. This point must align with business-acceptable data loss, latency cost, crash recovery behavior, and caller retry semantics.

For a file-based storage system in Java, distinguish at least three concepts:

- **Accepted:** the system has received the request and may have placed it in a processing queue.
- **Written:** the write API has accepted the bytes; if the application uses Java buffers, bytes have also been pushed out of those buffers.
- **Durable:** the system has requested data synchronization per the chosen contract—typically via `FileChannel.force()` or `FileDescriptor.sync()`—and has completed any required publication steps.

An API may legitimately return `ACCEPTED` early, yet it must never present that state as `DURABLE`. Callers must know which kind of acknowledgement they receive so they can decide whether to delete the source copy, notify customers, mark an order saved, or retry.

## Why Acknowledgement Timing Matters

Suppose an application receives a balance update request, writes a record to `account.log`, and returns HTTP 200. If the response is sent right after `OutputStream.write()` while the data still resides only in Java buffers or the OS page cache, a sudden power loss can wipe out the record. The caller believes the transaction completed, while the data never achieved the promised durability level.

Another example is a file upload service. The application writes content to `upload.tmp`, calls `flush()`, renames to `document.pdf`, and returns success. `flush()` only pushes data out of Java buffers; it does not guarantee content was durably stored. If the workflow requires data survival after power loss, a synchronization step and directory metadata durability after rename must be accounted for.

Acknowledgement timing directly impacts:

- **Business correctness:** callers may rely on the acknowledgement to perform irreversible downstream steps.
- **Recoverability:** after a crash, the application must determine which requests committed and which must be retried.
- **Latency:** syncing to a device is normally slower than writing to buffers.
- **Throughput:** syncing after every record can be expensive; group commit can amortize one `force` across many records.
- **Cross-component consistency:** indexes, manifests, logs, and data files must be published in a defined order.

## Write Layers and Acknowledgement Milestones

A write can pass through several layers. The names below describe a conceptual model; real details depend on the API, operating system, and hardware.

```text
Caller
  |
  | 1. send request
  v
Application queue / memory
  |
  | 2. serialize and call write
  v
Java buffer (if any)
  |
  | 3. flush / channel write
  v
OS page cache
  |
  | 4. force / sync
  v
Storage device
  |
  | 5. publish name / sync metadata when needed
  v
Caller receives ACK per contract
```

| Milestone | What Has Happened | What Is Not Yet Guaranteed |
|---|---|---|
| Request accepted | Application received request or enqueued it | Zero bytes may have been written to disk yet |
| Serialized | Data turned into bytes in memory | Bytes have not necessarily been passed to the OS |
| `write()` completed | Write API accepted the reported byte count | Does not mean data is durable across power loss |
| `flush()` completed | Stream buffer pushed to underlying layer | Not equivalent to `fsync`/`force` |
| `force(false)` completed | File content sync requested per API contract | Unrelated metadata may not have been requested to sync |
| `force(true)` completed | File content and metadata sync requested | Rename/directory durability and hardware compliance still depend on platform |
| Atomic publish completed | New name published atomically within supporting file system scope | Does not automatically ensure directory metadata survives power loss |
| Durable ACK sent | Caller receives response after defined steps | Response may still be lost despite commit; caller needs safe retry |

Not every application needs to acknowledge at the final milestone. Telemetry logs may tolerate losing a small window on crash; payment transactions or user-confirmed data usually require stronger guarantees. What matters is that the API honestly reports what it actually did.

## Distinguishing `write()`, `flush()`, and `force()`

### `write()`

`OutputStream.write()` or `FileChannel.write()` transfers bytes through the write API. On a channel, a single `write(ByteBuffer)` call may write fewer bytes than remain in the buffer; the caller must loop until the buffer is exhausted. When the method returns, it only indicates how many bytes were written per the API contract; it does not confirm data was synced to storage and will survive power loss.

### `flush()`

`flush()` on `BufferedOutputStream`, `BufferedWriter`, or similar streams pushes data out of Java-layer buffers. It is typically required for bytes to reach the underlying stream/channel, but it does not ask the operating system to sync content down to the storage device.

Closing a stream must also not be used as a durability guarantee if the application contract requires surviving power loss. `close()` releases resources and may flush buffers, yet does not replace explicit synchronization.

### `FileChannel.force()`

`FileChannel.force(boolean metaData)` requests that file updates be written to the storage device per Java semantics:

- `force(false)` requests syncing file content; metadata not required to recover content may not be requested to sync.
- `force(true)` requests syncing both file content and file metadata.

For files on local storage devices, the API is designed to provide a stronger sync request than `flush()`. However, final guarantees depend on the OS, file system, controller, device cache, and provider. For files on remote storage or non-local providers, you cannot infer the same physical guarantee merely from calling `force()`.

### `FileDescriptor.sync()`

When using `RandomAccessFile`, you can call `file.getFD().sync()` to request syncing updates on the file descriptor. This is standard when working with `RandomAccessFile` or `FileOutputStream`. It does not turn a sequence of multiple writes into an atomic transaction.

### `rwd` and `rws` Modes of `RandomAccessFile`

`RandomAccessFile` supports synchronous modes:

| Mode | Meaning |
|---|---|
| `r` | Read-only |
| `rw` | Normal read and write |
| `rwd` | Read/write; content updates are requested to sync synchronously to storage device |
| `rws` | Read/write; content and metadata updates are requested to sync synchronously |

Synchronous modes can increase per-write latency. They still do not replace journals, checksums, or commit protocols if a record spans multiple fields and may be interrupted mid-way.

## Defining an ACK Contract for Callers

Before writing code, define which status the API returns. A clear design can use three levels:

| Response Status | Contract | What Can the Caller Do? |
|---|---|---|
| `ACCEPTED` | Request accepted into the system for asynchronous processing | Keep status pending; must not treat data as durable |
| `WRITTEN` | Bytes written to file via write API, not necessarily forced | May show write progress; must still accept loss risk on crash |
| `DURABLE` | Synchronization and commit steps per policy have completed | May treat operation as having reached committed durability level |

Status names are examples; what matters is precise definition in API documentation. Avoid returning a single boolean `success=true` when the system has multiple distinct success levels.

A durable response should also return a transaction ID or sequence number so callers can query status if the response is lost. Example:

```json
{
  "requestId": "req-7f2a",
  "recordId": "order-1042",
  "sequence": 9182,
  "status": "DURABLE"
}
```

If the API is asynchronous, it can return `202 Accepted` with an operation ID first; the caller polls status until the operation reaches `DURABLE`. Upon completion, the future or callback must also specify which milestone it represents: after serialize, after write, or after force and publish.

## Choosing the ACK Point by Data Type

No single ACK level fits all workloads. Start from the consequences if data is lost after the caller receives a response.

| Data Type | Typically Suitable ACK Level | Rationale |
|---|---|---|
| Regenerable debug logs | `ACCEPTED` or `WRITTEN` | Can tolerate losing some lines on crash |
| Metrics/telemetry | `ACCEPTED` or group commit | Prioritizes throughput; small loss window is acceptable |
| Rebuildable cache | `WRITTEN` or `DURABLE` depending on rebuild cost | Losing cache does not lose canonical source data |
| Newly uploaded user file | `DURABLE` after verify and publish | Caller can delete staging copy or confirm completion to user |
| Orders or business transactions | `DURABLE` after log/data commit per protocol | Caller can trigger irreversible business steps |
| Active configuration or manifest | `DURABLE` after force and publish | Restart must see either valid old or valid new version |

If an operation spans multiple related files, never ACK `DURABLE` after forcing only one file. Define a shared commit point—such as writing immutable generation files and then publishing a single manifest.

## Sequential Appending: ACK After `force()`

For a simple append-only log, write a complete frame and call `force(true)` before returning `DURABLE`. Frames should carry a length and checksum so startup recovery can detect truncated trailing records.

An example structure:

```text
[length: 4 bytes][payload: N bytes][crc32: 4 bytes]
```

The example below illustrates writing a frame. It uses an in-JVM lock and `FileLock` so cooperating writers do not overwrite the same offset. Every writer in the application must adhere to the same locking protocol.

The example assumes the parent directory already exists and the log file was created via a safe initialization workflow. If this is the initial creation of the log and the contract requires the new filename to survive power loss, account for syncing parent directory metadata; `force(true)` on the file itself does not provide a portable guarantee for the directory entry.

```java
private static final ReentrantLock JVM_LOCK = new ReentrantLock();

static long appendDurable(Path path, byte[] payload) throws IOException {
    if (payload.length > 1_000_000) {
        throw new IllegalArgumentException("Payload too large");
    }

    CRC32 crc = new CRC32();
    crc.update(payload);

    ByteBuffer frame = ByteBuffer.allocate(
        Integer.BYTES + payload.length + Integer.BYTES
    ).order(ByteOrder.BIG_ENDIAN);
    frame.putInt(payload.length);
    frame.put(payload);
    frame.putInt((int) crc.getValue());
    frame.flip();

    JVM_LOCK.lock();
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        long start = channel.size();
        channel.position(start);
        while (frame.hasRemaining()) {
            channel.write(frame);
        }

        channel.force(true);
        return start;
    } finally {
        JVM_LOCK.unlock();
    }
}
```

The caller should only receive `DURABLE` after `appendDurable()` returns normally. The returned offset can locate the frame, though production applications should include a sequence number or request ID inside the payload to recognize retries.

This example is an illustrative baseline, not a complete log engine. On startup, the reader must scan frames, check length, CRC, and EOF. If the final frame is truncated, identify it as an incomplete tail and apply the recovery policy; a bad checksum in the middle of the file should be treated as data corruption requiring investigation rather than silently truncating. Production code must also check for overflow, total size limits, and file permissions.

`FileLock` is typically advisory and coordinates only cooperating processes. `ReentrantLock` in the example handles threads within the same JVM; if multiple writer instances exist, use a shared process-wide lock object or a single writer component. If `FileLock` throws `OverlappingFileLockException`, that signals overlapping lock regions within the same JVM—never ignore it.

## File Replacement: ACK After Publish

For snapshot or configuration files, systems typically write the new version to a temporary file, force it, and move it to the official name. Callers should receive `DURABLE` only after publication completes and necessary metadata synchronization requirements are met.

```text
write temp
    |
    v
force(temp, true)
    |
    v
atomic move temp -> current
    |
    v
sync directory metadata (if supported by platform and required by contract)
    |
    v
ACK DURABLE
```

`ATOMIC_MOVE` protects atomicity of the name change within supporting providers/file systems. It does not guarantee file data was forced and does not sync directory metadata. Java NIO has no uniform portable way to force directories across all platforms. If the contract must survive power loss right after rename, verify platform and provider capabilities, or use an appropriate generation/manifest protocol.

If an application only forces the temporary file and moves it, it can commit that file content was synced per platform capabilities and the new name is published while running. However, never assert the rename is guaranteed to survive every power-loss scenario without syncing directory metadata in a platform-supported manner.

## Uncertainty When the ACK Is Lost

An important scenario: data was forced successfully, yet the process stops or the connection drops before the caller receives the response. The caller sees only a timeout and cannot tell whether the operation committed.

```text
Caller                 Storage service
  |                           |
  |---- write request ------->|
  |                           | append record
  |                           | force(true) succeeds
  |                           | commit is durable
  |<--- response lost --------X process/network fails
  |
  | timeout; caller retries
```

If a retry creates a new record, a single request may be executed twice. Thus, a timeout does not mean failure. The system must support idempotency:

- The caller sends a unique `requestId` for the logical operation.
- `requestId` is persisted in the record or journal alongside the data.
- On retry, the writer checks whether the request ID has already committed.
- If already committed, return the previous outcome without writing another business record.
- If not committed, execute the operation and record the request ID with the commit.

To avoid races between concurrent retries, checking the request ID and writing the new record must sit inside the same lock scope or commit protocol. Keeping a request ID map solely in RAM is insufficient because it vanishes on restart.

## Group Commit: Balancing Latency and Throughput

Calling `force(true)` after every record provides a crisp acknowledgement point, but can sharply reduce throughput. Under high request rates, multiple records can be appended to the log and forced once. Once `force` finishes, the writer acknowledges durability for every record in the group.

```text
Request A --+
Request B --+--> append A, B, C --> force(true) --> ACK A, B, C
Request C --+
```

If a batch holds 100 requests, the first caller may wait until the batch fills or the grouping timeout expires. In exchange, one `force` serves many records.

A group commit design must specify:

- Maximum batch size.
- Maximum wait interval before forcing.
- Record sequence ordering.
- When each future/callback completes.
- Behavior when `force` fails.
- Handling when the writer stops before the batch is forced.

Only acknowledge `DURABLE` for records in the batch after `force` returns successfully. If the writer returned `ACCEPTED` earlier, callers must understand the request is still pending and may not yet exist on disk.

If `force` fails, do not acknowledge durability for the batch. Some bytes may still remain in the page cache or device; after restart, readers must rely on framing/checksums/journals to identify complete records. Callers can retry using the same request ID to avoid duplicates.

## Error Handling Before and After the Commit Point

Not every exception means zero data was written. For example, `force()` can fail after part of the data was accepted by the system. Similarly, an error while sending the response after commit does not undo already-durable data.

| Error Timing | Possible State | Response and Recovery Approach |
|---|---|---|
| Before opening file | No data written | Report failure; caller may retry |
| During serialization | No complete frame on file | Do not ACK; log error and release resources |
| During write | Partial frame may exist | Do not ACK durable; recovery inspects tail and checksums |
| After write, before `force` | Bytes may be in OS cache | Report `WRITTEN` only if explicitly defined by API; do not report durable |
| During `force` | Durability outcome may be undetermined | Do not ACK durable; look up by request ID after restart or idempotent retry |
| After `force`, before response | Commit may already be durable | Caller timeout does not prove failure; retry with same request ID |
| After atomic move, before directory sync | Name published while running; survival across power loss depends on platform | Recovery checks manifest/generation; do not overpromise |
| After durable ACK | Caller confirmed per contract | Restart must recover data per committed guarantee |

The hardest case is an undetermined state. When errors occur during or right after `force`, the application cannot always deduce from the exception that zero bytes were persisted. Good designs use request IDs, sequences, journals, and recovery procedures to resolve this ambiguity.

## Recovery and Identifying Committed Records

A log can use sequence numbers and checksums to recognize complete records. On startup:

1. Read the log header and verify `magic`/`version`.
2. Scan frames sequentially.
3. Verify `length` is within bounds.
4. Read the full payload and checksum.
5. Verify checksum and monotonically increasing sequence rules.
6. Determine the last valid boundary.
7. Handle incomplete tails per policy; never silently skip bad checksums in the middle of the log.
8. Rebuild the index and set of committed request IDs.

If every durable ACK was sent only after a successful `force`, every ACKed record must appear in the recovered data within the storage system's contract. Un-ACKed records may still appear if `force` succeeded while the response was lost; callers must query by request ID instead of assuming they do not exist.

When using snapshots and manifests, the manifest should point to a written and verified generation. Publish the manifest only after the generation's data files are forced. With multiple related files, the manifest acts as the logical commit point; recovery selects the generation confirmed by the manifest and cleans up unpublished generations after verifying they are no longer referenced.

## Do Not Acknowledge Durable Before Updating Indexes

Suppose primary data lives in `records.log` and the index lives in `records.idx`. If the writer writes and forces the log, then ACKs durable before updating the index, a caller querying immediately may not find the record. Conversely, if the writer updates the index before the log is durable, the index may point to non-existent data after a crash.

Design options include:

- Treating the log as the source of truth and the index as rebuildable. ACK after forcing the log, then update the index synchronously or asynchronously per read contract.
- Writing both data and index into a new generation, forcing both, then publishing a single manifest.
- Using a journal recording index updates so recovery can replay them.

If indexing can lag, the API must distinguish "record is durable" from "record is indexed and queryable." These two states need not happen simultaneously.

## Asynchronous API Design

With a background writer, an API can return results in two stages:

```java
CompletionStage<WriteReceipt> submit(WriteRequest request);
```

The contract must state clearly when the `CompletionStage` completes. If the future completes immediately upon enqueuing, it represents only `ACCEPTED`. If it completes only after `force(true)` and commit, it represents `DURABLE`.

A transparent design can separate two futures:

```java
record WriteReceipt(
    String requestId,
    long sequence,
    WriteStatus status
) {}

enum WriteStatus {
    ACCEPTED,
    WRITTEN,
    DURABLE
}

record PendingWrite(
    CompletionStage<WriteReceipt> accepted,
    CompletionStage<WriteReceipt> durable
) {}
```

`accepted` completes when the queue accepts the request; `durable` completes after the writer has written, forced, and updated commit state per policy. In many APIs, a single `durable` future suffices; what matters is never labeling an early-completing future as "write succeeded" if callers might mistake it for durable data.

If the queue is full or the writer stops, the API must report clear errors. If a caller cancels the future after the writer has begun writing, cancellation does not automatically roll back file operations. The contract should clarify whether cancellation merely stops waiting for the result or actually aborts the operation prior to the commit point.

## Measuring Durable ACK Cost

To pick the right policy, measure:

- Latency from receiving request to `write()` completion.
- Latency from receiving request to `force()` completion.
- Latency from receiving request to publish/manifest commit.
- p50, p95, p99, and p99.9 of durable ACKs.
- Records per `force` when using group commit.
- Pending request count and queue wait duration.
- Failure rates for `write`, `force`, `move`, and directory sync.
- Number of operations requiring recovery after restart.

If `force()` dominates latency, consider group commit, batching records in a log, or revisiting storage architecture. Never drop `force` purely to improve benchmarks when business commitments promise durable data before replying to callers.

## Testing the Acknowledgement Contract

Tests must verify both on-disk content and exact API completion timing:

1. Call write and verify the future does not report `DURABLE` before `force` completes.
2. Inject failures before write, mid-write, before `force`, and during `force`.
3. Terminate the process right after `force` but before sending the response; restart and query by request ID.
4. Drop the response after commit and retry; verify no duplicate business transaction is created.
5. With atomic replace, kill the process before and after the move; verify readers see a valid version per contract.
6. With group commit, verify all records in the batch are ACKed `DURABLE` only after `force` succeeds.
7. With asynchronous indexing, verify the API distinguishes durable from searchable/indexed.
8. Test on the actual deployment file system, since `force`, rename, and metadata durability vary by platform.
9. After every crash test, scan the log, verify checksums, and reconcile ACKed requests against recovered data.

A test that merely asserts a method returns `true` is insufficient. Verify state after shutting down the process and reopening files; for power-loss claims, test in an environment capable of suitable crash/power-loss simulation or verification.

## Workflow for Choosing the Acknowledgement Point

Before implementing, answer:

1. **What does the caller need to know?** Was the request accepted, bytes written, or data durable?
2. **What data loss is acceptable?** A few seconds of telemetry, or zero loss for acknowledged transactions?
3. **Where is the commit point?** After log `force`, after snapshot publish, or after manifest synchronization?
4. **Are multiple files or indexes involved?** Define write ordering and a unified commit point.
5. **If the response is lost, how do retries work?** Use request IDs and idempotent operations.
6. **Can multiple `force` calls be coalesced?** Choose group commit with explicit wait bounds.
7. **What does recovery guarantee?** Every durable-ACKed request must recover; un-ACKed requests might still have committed and must be looked up.
8. **Has it been measured on the real file system?** Measure latency and run crash tests in the deployment environment.

## Conclusion

Write acknowledgement timing is part of the API contract and durability policy. `write()` and `flush()` do not imply data is durable; on local files, `FileChannel.force()` or `FileDescriptor.sync()` provide stronger sync requests, while still requiring attention to atomic publication and directory metadata. Return `DURABLE` only after the defined commit point completes, use request IDs to handle cases where commit succeeds but the response is lost, and test crash recovery. When prioritizing throughput, group commit reduces `force` frequency as long as callers receive ACKs only after their batch truly reaches the committed durability level.
