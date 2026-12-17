# Streaming, Chunking, and Avoiding Buffering Entire Payloads in Memory

## Why Does Streaming Matter for Runtime Resources?

A 2 GiB file does not require 2 GiB of heap to copy, upload, or process. If an application reads the entire file into a `byte[]`, creates another copy for parsing, and builds an output buffer, a single request can retain several times the original data size. When many requests run concurrently, heap grows with total payload size and can trigger GC pressure or `OutOfMemoryError`.

Streaming processes data in small increments. The application reads one chunk, processes or forwards that chunk, and reuses the buffer for the next portion. Required memory depends mainly on chunk size, retained buffer count, and concurrency rather than total file size.

**Chunking** splits streams into finite units; **streaming** keeps pipelines moving without holding the whole payload; **backpressure** slows or pauses producers when consumers cannot keep pace. These three mechanisms work together to bound memory and load.

## 1. Comparing Full Buffering and Streaming

### 1.1. Buffering Entire Data

Example of an approach prone to memory pressure:

```java
byte[] content = inputStream.readAllBytes();
process(content);
```

`readAllBytes()` allocates an array sized to the entire input. If `process()` makes copies, decompresses, or deserializes into an object graph, heap consumption grows even larger. A single huge payload can also exceed array or heap limits before processing even begins.

### 1.2. Chunked Streaming

```java
byte[] buffer = new byte[64 * 1024];
int count;
while ((count = inputStream.read(buffer)) != -1) {
    process(buffer, 0, count);
}
```

The application keeps only one 64 KiB buffer for this loop. `process()` must finish using `buffer[0..count)` before the next read, since the next read can overwrite old contents.

If chunks must be handed off to async tasks, never enqueue the same mutable buffer and immediately read the next chunk into it. Transfer buffer ownership, copy only the required bytes, or use a buffer pool/reference counting with explicit retain/release rules.

### 1.3. Pipeline Visualization

```mermaid
flowchart LR
    A[Input source] --> B[Bounded read buffer]
    B --> C[Transform / validate]
    C --> D[Bounded output buffer]
    D --> E[Destination]
    E -. slow consumer .-> F[Backpressure]
    F -. throttle reads .-> B
```

When the destination slows down, the pipeline must stop reading input or keep pending chunks inside a finite queue. If queues are unbounded, step-by-step streaming can still accumulate the entire payload in the queue and end up consuming as much memory as full buffering.

## 2. Estimating Memory Budgets by Chunk Size and Concurrency

### 2.1. Basic Formula

Suppose each operation uses `k` buffers, each buffer has capacity `B` bytes, and `N` operations run concurrently:

\[
M_{buffers}=N\times k\times B
\]

This accounts for payload buffers. Actual total memory also includes object/header overhead, queue nodes, metadata, parser state, TLS/network buffers, transform copies, direct/native memory, and data retained downstream.

Example: 80 concurrent requests, each holding two 64 KiB buffers:

\[
80\times 2\times 64\ KiB=10\ MiB
\]

Raising chunk size to 1 MiB at the same concurrency and buffer count jumps payload buffers to 160 MiB. Thus, chunk size and concurrency must be designed together.

### 2.2. Queues Are Also Part of the Memory Budget

If producer and consumer are decoupled by a queue of `Q` slots, each holding one `B`-byte chunk:

\[
M_{queue}\approx Q\times B
\]

Approximate total:

\[
M_{stream}\approx N\times(k\times B+Q\times B)+M_{overhead}
\]

If each request has its own queue, multiply queue budget by concurrency. If multiple requests share one queue, calculate shared capacity and fairness across producers.

### 2.3. Leave Headroom

Never set the buffer budget equal to total heap or container memory. Leave headroom for other allocations, GC, request metadata, caches, thread stacks, direct buffers, native memory, and load spikes. Measure both heap and process/container RSS; direct buffers are not fully reflected in heap usage.

## 3. Choosing Chunk Size

Too small a chunk size increases read/write calls, callbacks, syscalls, or scheduling overhead. Too large a chunk size raises concurrent retained memory, latency before processing starts, and wasted work discarded on cancellation.

| Chunk size | Advantages | Trade-offs |
|---|---|---|
| 4–8 KiB | Low memory, suits certain small I/O | More calls on large payloads |
| 16–64 KiB | Practical starting point for many streams | Must benchmark per workload |
| 128–256 KiB | Can cut loop iterations/callbacks | Higher memory per operation |
| 1 MiB and above | Can fit specialized bulk transfers | Multiplies memory rapidly with concurrency |

These ranges are starting points, not universal optima. Filesystems, network stacks, TLS, drivers, storage, and frameworks maintain their own buffers. Measure throughput, p95/p99 latency, allocation rates, GC, RSS, and concurrent operation counts.

### 3.1. Do Not Confuse Chunk Size with Max Payload

A 64 KiB chunk only limits each read step. It does not limit total file size. If an endpoint accepts at most 100 MiB, the application must still count total bytes and abort if exceeded.

Enforce limits across multiple layers:

- Max bytes per request/file.
- Max bytes per record/part/frame.
- Max total bytes after decompression or transformation.
- Max chunk/record count if protocols permit unbounded sequences.
- Max stream duration and concurrency.

## 4. Bounded Chunked InputStream Reading

### 4.1. Basic Bounded Copy Loop

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

static long copyBounded(
        InputStream input,
        OutputStream output,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int count;

    while ((count = input.read(buffer)) != -1) {
        if (count > maxBytes - total) {
            throw new IOException("Stream exceeds configured byte limit");
        }

        output.write(buffer, 0, count);
        total += count;
    }

    return total;
}
```

`InputStream.read(byte[])` returns the number of bytes actually read, with no guarantee of filling the buffer. Always use `count`, never the full `buffer.length` when the final chunk holds partial data.

Checking `count > maxBytes - total` avoids adding before comparing, reducing overflow risk on the running total. If the limit is breached, stop reading and let the owner close streams, delete partial outputs, or roll back per operation policy.

### 4.2. Who Closes the Streams?

`copyBounded()` borrows `InputStream` and `OutputStream`; the caller owns and must close them. If a method creates streams internally, it must close the resources it creates. Document ownership in the API so neither caller nor callee assumes the other will close.

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(destination)) {
    copyBounded(input, output, 100L * 1024 * 1024);
}
```

When an exception occurs, try-with-resources still closes both streams. If destination is a temporary file, the caller must also delete the partial file upon failure.

### 4.3. Do Not Accumulate Chunks into Unbounded Collections

The snippet below still buffers the entire payload despite reading in chunks:

```java
List<byte[]> chunks = new ArrayList<>();
while ((count = input.read(buffer)) != -1) {
    chunks.add(Arrays.copyOf(buffer, count));
}
```

Every chunk is copied and retained until the stream ends. Total memory still scales with payload size. If full data must be stored for backward processing, write to file/object storage with quotas or use bounded spill-to-disk instead of holding every chunk on heap.

## 5. ByteBuffer: flip, compact, and Partial I/O

### 5.1. Write-Then-Read Cycle

`ByteBuffer` has `position`, `limit`, and `capacity`. As the producer writes bytes into the buffer, `position` advances. Before the consumer reads, call `flip()` to set `limit` to the written mark and reset `position` to 0.

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024);

if (payload.length > buffer.remaining()) {
    throw new IllegalArgumentException("Payload exceeds this chunk capacity");
}
buffer.put(payload);
buffer.flip();

while (buffer.hasRemaining()) {
    destination.write(buffer);
}

buffer.clear();
```

`clear()` only prepares the buffer for the next write; it does not zero old bytes. For sensitive contents, zero per policy before reuse and only after consumers stop accessing the buffer.

### 5.2. Channel Writes Can Be Partial

Unlike `OutputStream.write(byte[], off, len)`, a single `WritableByteChannel.write(buffer)` can write fewer bytes than remaining. With blocking channels, loop until exhausted:

```java
while (buffer.hasRemaining()) {
    destination.write(buffer);
}
```

With non-blocking channels, `write()` can return `0`. Never busy-loop; register `OP_WRITE` with a `Selector`, wait until the channel is ready, and resume from the current `buffer.position()`.

### 5.3. `compact()` When Unprocessed Bytes Remain

If a parser processes part of a buffer and needs to keep trailing bytes to combine with the next chunk, `compact()` shifts remaining bytes to the beginning of the buffer and sets position right after them for further writes:

```java
buffer.flip();
parseCompleteFrames(buffer);
buffer.compact(); // Retain bytes that do not yet form a complete frame.
```

Do not call `clear()` when leftovers must be kept; `clear()` discards metadata about unprocessed bytes and the next read can overwrite them.

### 5.4. EOF and Partial Reads

`ReadableByteChannel.read(buffer)` may read fewer bytes than requested. On blocking channels, `-1` signals EOF; returning `0` can happen in certain cases/APIs, especially on non-blocking channels. With non-blocking channels, use a selector rather than spinning hot when no data is ready.

If a protocol requires exactly `length` bytes, loop until fulfilled, EOF, or deadline expiration. Never assume one read yields a complete message/frame.

## 6. Backpressure: Do Not Read Faster Than Processing Capacity

### 6.1. What Is Backpressure?

Backpressure regulates producer speed according to consumer capacity. If a network source delivers 100 MiB/s while disk writes at 20 MiB/s, the system must slow down reads or keep pending data within a finite bound.

Without backpressure, queues grow continuously:

\[
Q_{next}=Q_{current}+Produced-Consumed
\]

When production outpaces consumption for long periods, unbounded queues grow until heap/off-heap memory runs out or extreme latency occurs.

### 6.2. Finite Queues

For example, an 8-chunk queue with chunks up to 64 KiB each. The producer blocks in `put()` when the queue is full; the consumer pulls chunks and frees slots. Queued payload memory is capped at roughly 512 KiB, plus overhead and producer/consumer buffers.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.Arrays;

BlockingQueue<byte[]> chunks = new ArrayBlockingQueue<>(8);
byte[] readBuffer = new byte[64 * 1024];

// Producer: copy only bytes read; put blocks when queue is full.
int count = input.read(readBuffer);
if (count > 0) {
    byte[] chunk = Arrays.copyOf(readBuffer, count);
    chunks.put(chunk);
}

// Consumer: take retrieves chunk; slot frees only after dequeue.
byte[] next = chunks.take();
process(next);
```

This core snippet illustrates bounded handoff; production requires EOF signaling, error propagation, cancellation, and explicit ownership per byte array. Never share one mutable array and overwrite it before the consumer finishes.

### 6.3. Natural Backpressure in Synchronous Pipelines

In a synchronous read → process → write loop, the producer reads the next chunk only after the current chunk finishes writing. Read speed is therefore naturally throttled by downstream speed. This is often the simplest approach when stages do not need separate threads.

If parallel pipeline stages are needed, use bounded queues, semaphores, or demand protocols. Every stage must have explicit capacity and stop accepting new work when downstream is full.

### 6.4. Reactive Streams

Reactive Streams uses demand: subscribers request item counts via `request(n)`. Publishers emit at most the demanded items per contract. In Reactor/RxJava or similar frameworks, watch out for operators creating prefetch queues; `publishOn`, `flatMap`, and buffering can retain more items than visible in a single callback.

Set finite concurrency and prefetch values, understand internal operator queues, and avoid `collectList()`/`toList()` on large streams when the goal is bounded memory.

## 7. Limiting Concurrency and Total Memory

Small chunks alone do not guarantee low memory if concurrency is unbounded. For instance, each stream may use only 64 KiB, yet 20,000 open streams can pin substantial buffers, sockets, and contexts.

### 7.1. Admission Control

Before starting a stream, check capacity:

- Max active streams service-wide.
- Max streams per tenant/user.
- Max concurrent uploads/downloads per downstream.
- Max buffer budget or byte-based semaphore.
- Max pending requests and acquire timeout.

When capacity is exhausted, reject early with an appropriate overload/retry-after error or place into a bounded queue. Never create unbounded threads/queues/buffers waiting for capacity.

### 7.2. Weighted Byte Budgets

If streams use varying chunk sizes, stream-count semaphores may not reflect memory. Manage byte permits instead: each stream reserves bytes matching the buffers/queues it will hold and returns them upon release.

For example, a service has a 64 MiB streaming buffer budget. A 1 MiB stream must reserve more permits than a 64 KiB stream. Reservations must be granted atomically, enforce timeouts, and release across all success/error/cancel paths.

### 7.3. Account for Copies and Transforms

A pipeline may simultaneously retain input buffers, decoded buffers, output buffers, and queued chunks. If transforms build object graphs or copies, multiply by the empirically measured factor. Never count only one source chunk while ignoring TLS, HTTP client, compression, parser, and filesystem buffers.

## 8. Streaming HTTP Uploads and Downloads

### 8.1. Downloading with an InputStream Body Handler

With JDK `HttpClient`, `BodyHandlers.ofInputStream()` processes response bodies as streams instead of buffering a `byte[]`:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;

HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder(URI.create(url)).GET().build();

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body();
     OutputStream file = Files.newOutputStream(destination)) {
    copyBounded(body, file, maxDownloadBytes);
}
```

The response body stream must be consumed or closed to free resources and let the client reuse connections per contract. In production, verify status codes and headers before writing files; write to a temporary file and publish after download completes; delete partial files on error.

### 8.2. Uploading with BodyPublisher

JDK `HttpRequest.BodyPublishers.ofFile(path)` can stream file contents without the application reading the whole file into heap. When building a publisher from an `InputStream`, `BodyPublishers.ofInputStream(Supplier<InputStream>)` requires the supplier to return a fresh stream if resubscribed; never return the same exhausted or closed stream.

Set timeouts/deadlines, cap bytes, and handle cancellation. Do not delete the source file until the publisher confirms the request body no longer needs to read it.

### 8.3. Error Statuses and Error Bodies

When servers return errors, bodies may still contain large payloads. Never automatically read an entire error body into a String for logging. Cap bytes read, truncate log output, and close the body stream. Never log tokens, credentials, or sensitive data.

## 9. Streaming JDBC and File I/O

### 9.1. JDBC ResultSet

For large queries, read `ResultSet` row-by-row or in batches instead of mapping everything into a `List`. `Statement.setFetchSize()` is a driver hint; actual streaming behavior depends on database, driver, and transaction/autocommit settings.

Streaming ResultSets hold connections, statements, and cursors open throughout consumption. If consumers process slowly, connection pool slots remain occupied longer. Consider reading small batches into DTOs, closing cursors/returning connections, and processing batches outside transactions if semantics permit.

### 9.2. File I/O

Use chunked `InputStream`/`OutputStream` or `FileChannel`. For output files, write to a staging file, verify checksum/size, and perform an atomic move if supported by the filesystem. Bound total bytes and clean up partial files on cancellation or failure.

### 9.3. Do Not Let Queues Mask Connection Retention

If a producer reads a `ResultSet` and puts DTOs into a queue, the queue must be bounded. When full, the producer stops reading while still holding the JDBC connection/cursor. That may be acceptable for short batches and small queues; if consumers can stall long-term, split into batches or checkpoint so connections return sooner.

## 10. Chunking for Protocols and Large Records

Chunk boundaries do not necessarily align with message boundaries. One TCP read may return half a frame, one frame, or multiple frames. Parsers must accumulate incomplete pieces in bounded buffers and emit only complete frames.

Set bounds:

- Max frame/record length checked before allocating a buffer from declared length.
- Max total buffered bytes in the parser.
- Max frames waiting for consumers.
- Max nesting/decompression expansion for compressed payloads.
- Deadline awaiting a complete frame.
- Behavior on mid-frame EOF: report truncated input and abort the message.

Never allocate arrays from peer-sent lengths without validation. A huge declared length can trigger allocation spikes or `OutOfMemoryError` even when reading the stream in chunks.

### 10.1. Frame Length Validation Example

```java
static byte[] allocateFrame(int declaredLength, int maxFrameBytes)
        throws IOException {
    if (declaredLength < 0 || declaredLength > maxFrameBytes) {
        throw new IOException("Invalid frame length");
    }
    return new byte[declaredLength];
}
```

In real protocols, you can avoid full-frame array allocations by streaming payloads chunk-by-chunk to consumers. When buffering a full frame is required for checksum verification or random-access parsing, cap frame size and concurrent frame count.

## 11. Cancellation, Timeouts, and Cleanup

Streaming can run long; client disconnects or deadline expirations must halt the pipeline. Cancellation should propagate downstream to upstream:

1. Mark the operation cancelled and stop accepting new chunks.
2. Cancel tasks/futures or subscriptions per API.
3. Close response/input streams and channels owned by the operation.
4. Halt transforms/compression where possible.
5. Close outputs, delete partial files, or roll back destinations.
6. Return buffers/permits once no consumers remain accessing them.
7. Record metrics for processed bytes and termination reason.

Never release buffers or reference-counted objects right when callers invoke cancel if I/O or native callbacks might still access memory. Wait for completion/cancellation confirmation per API contract.

Per-read timeouts do not bound total stream duration. Combine overall deadlines with idle-progress timeouts; a peer dripping one byte periodically can keep a stream alive indefinitely even if no individual read times out.

## 12. Chunk Reference Counting and Ownership

Some networking frameworks use reference-counted buffers, such as Netty `ByteBuf`. When ref count hits 0, buffers can return to allocators/pools for reuse. This cuts allocations while requiring exact ownership.

Basic rules:

- Components receiving buffers must know whether they borrow a reference or own one.
- Components are responsible for releasing owned references exactly once after use.
- When passing buffers to async callbacks/tasks whose lifetimes extend past current scope, retain per contract and release inside the callback.
- Never access buffers after releasing the final reference.
- Never double-release or retain without releasing; both cause failures or leaks.
- Never hold buffers in unbounded queues; active reference counts block allocator reuse and grow off-heap memory.

Illustrative Netty ownership example:

```java
// Handler receives a ByteBuf and uses it synchronously within this scope.
void handle(ByteBuf message) {
    try {
        process(message);
    } finally {
        message.release();
    }
}
```

If the framework specifies the handler does not own the reference or auto-releases after the callback, this snippet does not apply verbatim. Follow the pipeline/framework's exact ownership contract; never release a reference owned by another component.

### 12.1. Transferring Ownership to Async Tasks

If a callback runs after the current handler exits, retain before handoff and release inside the callback upon completion:

```java
ByteBuf retained = message.retain();
try {
    executor.execute(() -> {
        try {
            processAsync(retained);
        } finally {
            retained.release();
        }
    });
} catch (RuntimeException submissionFailure) {
    // Task did not take ownership, so caller must release the retained reference.
    retained.release();
    throw submissionFailure;
}
```

This example assumes the current handler remains responsible for releasing the original reference per framework contract. `retain()` adds an extra reference for the task; the task releases its own reference. If task submission fails before the callback takes ownership, release the retained reference in the error branch.

## 13. Chunk-Based Retries and Resumption

Retrying an entire stream from byte zero wastes network, CPU, and storage. For large files, protocols supporting range/chunk uploads can resume from confirmed offsets.

A resumable design requires:

- Stable chunk indices or byte offsets.
- Per-chunk checksums or overall checksums.
- Upload idempotency keys/session IDs.
- Server acknowledging chunks only after durable persistence per contract.
- Limits on pending chunks and retry counts.
- Expiry/cleanup for abandoned upload sessions.
- Handling duplicate chunks and out-of-order arrivals.

Never retry chunks merely because a client missed a response; the server may have written the chunk already. Use chunk IDs/idempotency and status queries to confirm outcomes before resending.

## 14. Observability for Streaming

Monitor by operation type and downstream dependency, avoiding arbitrary URL or user ID labels:

| Metric | Purpose |
|---|---|
| Active streams | Currently running stream count |
| Bytes read/written | Actual traffic volume |
| Chunk size distribution | Whether chunks match config and workload |
| Buffer bytes in-use | Buffer memory currently held |
| Queue depth/capacity | Backpressure and backlog |
| Producer blocked time | Producer stalls due to slow consumers |
| Consumer processing latency | Identify slow stages |
| Stream duration | Spot streams holding resources too long |
| Cancel/timeout/error counts | Exit paths and failures |
| Partial file cleanup failures | Orphaned temp files after errors |
| Ref count/leak diagnostics | Long-held buffer references if framework-supported |

Combine heap allocation rate, GC pauses, direct buffer pool usage, RSS/container memory, FD count, and network/disk throughput. If heap stays flat while RSS climbs, inspect direct/native buffers, socket buffers, and queues retaining payloads.

## 15. Testing Bounded Streaming

Tests should cover:

1. Payloads smaller than, equal to, and larger than max bytes.
2. Payloads larger than assumed heap budgets that still stream cleanly with bounded buffers.
3. Final chunks shorter than buffer capacity.
4. Channel partial reads/writes and non-blocking writes returning 0.
5. Consumers slower than producers; queues never exceed capacity.
6. Multiple concurrent streams; total buffer bytes remain within budget.
7. Mid-frame EOF and declared lengths exceeding max frame.
8. Client disconnects, timeouts, and mid-chunk cancellations.
9. Destination disk exhaustion or network write failures.
10. Callers attempting to return/release buffers before async tasks finish.
11. Reference count retain/release across success, exception, and submit failures.
12. Retries/resumption with duplicate chunks or lost ACKs.
13. Stream transforms/decompression producing outputs larger than inputs.
14. Load tests measuring throughput, p95/p99 latency, allocations, GC, RSS, and queue depth.

After tests complete, verify no buffer leases/references remain held, queues are drained/cancelled, streams and file handles are closed, partial files are cleaned up, and memory returns to baseline once load stops.

## 16. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| `readAllBytes()` on large payloads | Heap scales with entire payload | Stream in chunks |
| Reading chunks yet collecting all in `List<byte[]>` | Total memory still scales with input | Consume immediately or spill-to-disk with quotas |
| Using `buffer.length` instead of actual bytes read | Writes garbage bytes on final chunk | Use `count` returned by read |
| Single channel write then discarding buffer | Loses unwritten bytes | Loop `hasRemaining()` or use selector |
| Calling `clear()` with unparsed leftover bytes | Loses partial data | Use `compact()` |
| Unbounded queues | Backlog grows to OOM | Bounded queues and backpressure |
| Large chunks with high concurrency | Multiplies memory across streams | Calculate byte budgets and admission control |
| Returning buffers while async I/O runs | Data races and overwritten contents | Hold lease until completion |
| Allocating buffers from unchecked peer lengths | Allocation spikes/OOM | Cap frame/record size prior to allocation |
| Not closing response bodies | Connections and streams stay pinned | Consume/close bodies per owner |
| Per-read timeouts only | Slow-drip streams pin resources indefinitely | Overall deadlines and idle-progress timeouts |
| Mis-releasing reference-counted buffers | Use-after-release or memory leaks | Explicit retain/release ownership |

## 17. Streaming and Chunking Design Checklist

Before shipping a pipeline to production, confirm:

1. Is data processed in chunks without accumulating entire payloads?
2. Is chunk size chosen based on benchmarks and concurrency?
3. Is there an explicit budget formula for total buffer/queue memory?
4. Are max bytes enforced for requests, records, frames, and transformed outputs?
5. Are active streams, pending requests, and per-tenant concurrency bounded?
6. Are queues bounded and do producers respect backpressure?
7. Are partial reads/writes, EOF, and final chunks handled properly?
8. Is buffer ownership clear when transferring to async tasks/callbacks?
9. Does cancellation halt upstream/downstream and clean up promptly?
10. Do response bodies, file streams, channels, and ResultSets have clear closing owners?
11. Do direct/ref-counted buffers have proper lifecycles and release contracts?
12. Do retries/resumption use chunk IDs, checksums, idempotency, and expiry?
13. Do metrics track active streams, bytes, chunk sizes, buffer bytes, queue depth, and cancellations?
14. Have slow consumers, overload, disk full, disconnects, partial I/O, and concurrent streams been tested?

## Conclusion

Streaming makes memory depend on chunk size and retained buffer counts rather than entire payloads, yet works only when pipelines remain bounded. Pick chunk sizes by benchmarking, include buffers and queues under concurrency, cap total bytes/records/frames, and use finite queues with backpressure so producers cannot overrun consumers.

Handle partial reads/writes per contract, preserve unparsed bytes with `compact()`, close streams and channels by ownership, propagate cancellation through the pipeline, and return buffers only once all consumers stop reading. For reference-counted buffers, retain/release strictly once per ownership. Combining memory budgets, admission control, and metrics keeps large streams stable without pulling entire payloads into heap or off-heap memory.
