# Streaming Requests and Responses and Bounding In-Memory Data

## 1. Why Must HTTP Bodies Have Memory Limits?

HTTP requests and responses can carry payloads ranging from a few bytes to multiple gigabytes. If an application reads the entire body into a byte array or `String` before processing, required memory scales with payload size. When many large requests run concurrently, the heap can spike, causing continuous GC, allocation failures, or `OutOfMemoryError`.

Streaming processes data in small pieces. Instead of holding the whole body on the heap, the application reads one chunk, processes or writes it to a sink, and continues. This keeps application memory largely bounded by buffer size, parser state, and concurrent operation count.

Streaming does not automatically guarantee bounded memory. If the application pushes chunks into an unbounded queue, accumulates everything into a `ByteArrayOutputStream`, retains all parsed objects, or lets concurrent requests grow unbounded, data still accumulates in memory.

Within module `RUNTIME_RESOURCE_MANAGEMENT`, HTTP clients must be managed alongside heap/off-heap memory, sockets, connection pools, file descriptors, threads, and temporary disk space. This lesson focuses on streaming request uploads and response downloads, choosing `BodyPublisher`/`BodyHandler`, bounding actual byte counts, backpressure, memory budgets, timeouts, cancellation, retries, and cleanup.

## 2. How Do Full Buffering and Streaming Differ?

A simple approach reads the entire response into a byte array:

    HttpResponse<byte[]> response =
        client.send(request, HttpResponse.BodyHandlers.ofByteArray());

`BodyHandlers.ofByteArray()` accumulates the entire body before returning the response. `ofString()` also materializes the content in memory, often allocating additional `String` objects and incurring character-decoding overhead.

This works well when payloads are small, clearly bounded, and require random/full access. It is dangerous when response size is uncontrolled.

Streaming reads chunk by chunk:

    HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        byte[] buffer = new byte[8192];
        int count;
        while ((count = body.read(buffer)) != -1) {
            processChunk(buffer, count);
        }
    }

Memory for the example buffer is roughly 8 KiB plus parser state and application objects. A 10 MB or 2 GB payload does not need to reside on the heap all at once, provided `processChunk` does not accumulate data unboundedly.

### 2.1. Streaming Is a Pipeline

A pipeline can be visualized as:

    Socket / TLS
        |
        v
    HTTP client transport buffers
        |
        v
    Bounded application buffer
        |
        v
    Parser / transform
        |
        v
    File, database, or downstream sink

Each layer may have its own buffers. Bounding only the application-layer buffer is insufficient if the HTTP client, decompressor, parser, or sink also accumulates data without limits.

### 2.2. Streaming Does Not Mean Zero Memory

The HTTP client still needs buffers for sockets, TLS, protocol framing, headers, and body chunks. Parsers may hold state; TLS may use native buffers; direct `ByteBuffer`s may reside off-heap.

The goal is to set clear limits on every part and keep total memory within budget as concurrency rises.

## 3. Request-Response Lifecycle and Body Ownership

An HTTP exchange consists of these main steps:

1. Create the request and body publisher.
2. Client acquires a connection or opens a new one.
3. Send request headers and body.
4. Receive response headers and status.
5. Body handler/subscriber receives the response body.
6. Application reads, processes, writes, or discards the body.
7. Body is consumed/cancelled/closed; client completes or releases the stream and may reuse the connection per implementation.
8. Request/response state and temporary resources are reclaimed.

The response body is a lifecycle-bound resource. If an application obtains an `InputStream` and fails to read or close it, the connection/stream can remain held and the pool loses capacity. Under HTTP/2, an incomplete stream can also hold stream-level flow-control state even while other streams share the TCP connection.

Define clear owners:
- The method creating the request owns the request-side source if it opens files/streams.
- The component receiving the response owns the response body and must consume or close it.
- Async callbacks own resources until completion/cancellation is confirmed.
- A caller timeout does not automatically prove the transport operation has stopped.

### 3.1. Close Response Bodies Even on Error Statuses

HTTP 4xx/5xx responses still have bodies. If an application only closes bodies on 2xx statuses, errors can hold connections or streams open.

Read a small, bounded amount of error information, or close the body without consuming all of it. Never read an unbounded error body merely to log it.

## 4. Streaming Request Bodies with BodyPublisher

Java `HttpClient` provides several body publishers:

| Publisher | How It Works | When Appropriate |
|---|---|---|
| `ofString()` | Creates body from an in-memory `String` | Small, already-available text payloads |
| `ofByteArray()` | Emits an existing byte array | Small, size-bounded payloads |
| `ofFile()` | Reads the body from a file | Large file uploads |
| `ofInputStream()` | Obtains a stream from a `Supplier` | Sequentially read data sources |
| `noBody()` | No body | `GET` or bodyless requests |

File upload example:

    HttpRequest request = HttpRequest.newBuilder(uri)
        .header("Content-Type", "application/octet-stream")
        .POST(HttpRequest.BodyPublishers.ofFile(path))
        .build();

`ofFile()` lets the client read the file as a stream instead of requiring the application to load the entire file into a byte array before sending.

### 4.1. BodyPublisher from InputStream

When the source is not a static file, a supplier can be used:

    HttpRequest.BodyPublisher publisher =
        HttpRequest.BodyPublishers.ofInputStream(() -> {
            try {
                return Files.newInputStream(path);
            } catch (IOException error) {
                throw new UncheckedIOException(error);
            }
        });

The supplier must provide a fresh stream for each subscription if the publisher may be subscribed to again. Never return the same `InputStream` already read to EOF for a retry send.

Check the contract of your HTTP client regarding closing streams supplied by the supplier and handling cancellation. With custom publishers, the owner must close the source on completion, error, or cancellation.

### 4.2. Request Body Repeatability and Retries

A request body read from a file can be recreated by opening the file again. A one-shot stream from a socket, pipe, or generator may not be replayable.

If a client retry or redirect needs to re-subscribe to the publisher, the source must be able to reproduce equivalent content. Otherwise, a retry may send an empty or truncated body.

Do not retry requests with side effects merely because the body is repeatable. An idempotency key or business semantics allowing resends is required.

### 4.3. Content-Length and Streaming

If the publisher knows the body length, it can advertise the content length. If the length is unknown beforehand, the protocol and client select appropriate framing.

HTTP/1.1 can use chunked transfer coding when body length is unknown in advance. HTTP/2 uses `DATA` frames and flow control, not HTTP/1.1 chunked transfer coding. Never force a fabricated `Content-Length` to enable streaming; declaring more or fewer bytes than actual data can fail or hang the request.

## 5. Streaming Responses with BodyHandler

Java `HttpClient` provides common body handlers:

| BodyHandler | Result | Memory Characteristics |
|---|---|---|
| `ofByteArray()` | `byte[]` | Accumulates the entire body on the heap |
| `BodyHandlers.ofString()` | `String` | Accumulates and decodes the entire body |
| `ofInputStream()` | `InputStream` | Application reads incrementally |
| `ofFile(path)` | `Path` | Writes body to file |
| `BodyHandlers.ofPublisher()` | Publisher of buffers | Consumer controls demand |

### 5.1. ofInputStream()

Handling pattern:

    HttpResponse<InputStream> response =
        client.send(request, HttpResponse.BodyHandlers.ofInputStream());

    try (InputStream body = response.body()) {
        if (response.statusCode() >= 400) {
            readBoundedErrorBody(body, 16 * 1024);
            return;
        }

        streamToSink(body, output);
    }

This `BodyHandler` allows the response to return once the body stream is ready per the client contract. The application must read or close the stream. Do not keep the `InputStream` in a cache or return it to a caller without defining who closes it.

### 5.2. ofFile()

When large responses must be saved to disk:

    HttpResponse<Path> response =
        client.send(
            request,
            HttpResponse.BodyHandlers.ofFile(temporaryPath)
        );

The client writes the body to the file. The heap does not need to hold the full payload, though disk usage, FDs, permissions, temp-file cleanup, and capacity limits still require management.

For data requiring safe publication, write to a temporary file, check status and size/checksum, and move it to the target per policy. On error responses or write failures, delete the temp file in `finally`.

### 5.3. ofPublisher()

`ofPublisher()` provides a `Flow.Publisher` for the response body. The subscriber receives data in chunks and controls how many chunks to receive next via `Subscription.request(n)`.

This is useful when explicit backpressure or reactive pipeline integration is needed. The subscriber must handle `onError`, `onComplete`, and cancellation, while avoiding accumulating chunks in an unbounded collection.

## 6. Bounding Actual Byte Counts

`Content-Length` can be missing, wrong, or describe size at only one transport layer. With chunked transfer or HTTP/2, bodies can arrive without a reliable `Content-Length`.

Always count actual received bytes at the application layer:

    static long copyBounded(
            InputStream input,
            OutputStream output,
            long maxBytes) throws IOException {
        byte[] buffer = new byte[16 * 1024];
        long total = 0;
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("Response body exceeds limit");
            }
            output.write(buffer, 0, count);
            total += count;
        }
        return total;
    }

Checking `count > maxBytes - total` prevents overflowing or exceeding the limit before validating. This helper limits bytes written to the sink; it does not close `input`/`output` itself because ownership belongs to the caller.

### 6.1. Setting Limits by Payload Type

Multiple thresholds may be needed:
- Maximum request body bytes.
- Maximum response body bytes.
- Maximum decoded/decompressed bytes.
- Maximum error body bytes.
- Maximum record, line, or JSON token size.
- Maximum upload size per tenant.
- Maximum temporary disk size.

One global limit across all endpoints may be too small for legitimate uploads or too large for metadata-only endpoints.

### 6.2. Early Checks and Actual Enforcement

If `Content-Length` is present and exceeds the limit, reject before reading the body. However, you still must count actual bytes during streaming because the header is not absolute proof.

For uploads, headers can be checked at ingress, yet the body publisher or server could still emit more bytes. The final reading layer must enforce the hard limit.

## 7. Streaming Parsers: Do Not Re-Buffer the Whole Payload After Reading

Reading a response in chunks only to concatenate every chunk into a `StringBuilder` or `List<byte[]>` is still full buffering.

For large JSON, use a streaming/token-based parser to process fields or records individually. For CSV, read line by line and drop references to each line once processed. For archives, extract one entry at a time into bounded sinks.

Watch out for:
- A single JSON string field can be huge even in a streaming parser.
- An unbounded CSV line can allocate a huge `String`.
- An archive can contain enormous entry counts or total decompressed size.
- The parser can retain an object graph if the application collects all records in a collection.

Cap record sizes, nesting depth, entry counts, and total decoded bytes. Streaming at the network layer does not automatically bound memory at the parsing layer.

## 8. Backpressure and the Flow API

Backpressure is how a consumer informs a producer of the rate at which it can accept data. In the Java Flow API, a `Subscriber` receives a `Subscription` and calls `request(n)` to demand `n` items.

A subscriber should request the next chunk only after the current chunk has been processed or handed off into a bounded queue:

    onSubscribe(subscription):
        store subscription
        subscription.request(1)

    onNext(chunk):
        process chunk into bounded buffer/sink
        once processing finishes:
            subscription.request(1)

    onError(error):
        clean up resources and report failure

    onComplete():
        flush sink and close resources

This pseudocode illustrates the principle. A real implementation must handle cancellation, exceptions in `onNext`, and thread safety per the Flow contract.

### 8.1. Do Not Request Unboundedly and Queue Unboundedly

If a subscriber calls `request(Long.MAX_VALUE)` while downstream is slow, the publisher can push data faster than it can be handled. If the application buffers every item in an unbounded queue, memory grows with payload size and slowdown duration.

Use a bounded queue and request more only when capacity remains. When the queue is full, pause demand; once downstream drains items, resume requesting.

### 8.2. Do Not Block the Event Loop with Heavy Work

If the HTTP client uses an event loop, do not run database queries, blocking file writes, or CPU-intensive transforms directly inside event-loop callbacks. Offload to an executor with a bounded queue and request more data only when downstream is ready.

If the queue fills up, enforce a policy: pause demand, reject, cancel, or shed load. Never use an unbounded executor to hide a slow downstream.

## 9. Computing Memory Budgets by Concurrency

A streaming request normally holds fixed buffers and state. Total memory, however, depends on concurrent requests.

An approximate model:

    M_peak
      ≈ C × (B_transport + B_application + B_parser + M_request_state)
        + Q × B_queued_item
        + M_shared

Where:
- `C` is the number of requests/responses processed concurrently.
- `B_transport` is the HTTP/TLS/client buffer.
- `B_application` is the copy/transform buffer.
- `B_parser` is parser state and buffers.
- `Q` is the number of items waiting in queues.
- `B_queued_item` is the average size of each retained queued item.
- `M_shared` covers caches, connection pools, and shared structures.

For instance, 200 requests each holding a 256 KiB application buffer already require about 50 MiB, before counting transport, parser, TLS, object graphs, and queues. If each request buffers a 20 MiB body, total memory will far exceed budget.

### 9.1. Bound Both Concurrency and Buffers

Memory can be reduced by:
- Capping concurrent active exchanges.
- Using small yet effective buffers.
- Capping queue depth.
- Capping concurrent streams being parsed/written.
- Capping requests per tenant or dependency.
- Setting timeouts so state is not held indefinitely.

Shrinking buffer size without capping concurrency can still produce massive aggregate memory usage.

### 9.2. Heap and Off-Heap

`ByteArrayInputStream`, `byte[]`, `String`, and parser objects normally reside on the heap. Direct `ByteBuffer`s, TLS/native buffers, and socket buffers can consume off-heap or kernel memory.

Monitor heap usage, direct buffer pools, process RSS, and container memory. A flat heap does not prove HTTP streaming is free of memory pressure.

## 10. Queues and Admission Control for HTTP Exchanges

An HTTP client may have internal queues, connection pools, pending acquisitions, and in-flight requests. The application may also maintain its own queue before invoking the client.

If producers generate too many async requests, each holds a request object, body source, callback, tracing context, and buffers. Cap concurrency before submitting or before starting the stream.

One pattern:

    Semaphore inFlight = new Semaphore(100);

    if (!inFlight.tryAcquire()) {
        throw new ClientOverloadedException();
    }

    try {
        sendAndConsumeResponse(request);
    } finally {
        inFlight.release();
    }

For async operations, do not release the permit immediately after sending the request. Hold the permit until the response body is consumed/closed or the operation is cancelled and cleanup completes.

If a permit represents a connection, tie it to the connection lifetime; if it represents an exchange, tie it to the request-response lifetime. Define clear semantics so active requests are not confused with socket pool size.

### 10.1. Bounded Queues and Load Shedding

When downstream slows down, bounded queues fill up. Choose a policy:
- Reject new requests early.
- Backpressure the producer.
- Reduce concurrency.
- Admit only priority work.
- Persist jobs into a durable queue if business rules allow.

Never hold large bodies inside waiting queues. If payloads must be queued, store references to files/object storage or stream sources with clear lifecycles rather than full byte arrays.

## 11. Timeouts and Deadlines for Body Streaming

Different timeouts protect different stages:

| Timeout | Protects |
|---|---|
| Connect timeout | Time to establish a connection |
| Response/header timeout | Time waiting for a response per client semantics |
| Body read/inactivity timeout | Interval without receiving bytes |
| Total deadline | Total time from start until body completion |
| Processing deadline | Time to parse/write/process downstream |
| Idle connection timeout | Connection inactivity |

Java `HttpClient` has `connectTimeout` on `HttpClient` and `timeout` on `HttpRequest`. However, with `BodyHandlers.ofInputStream()`, the response may return when the body stream becomes ready before the application finishes reading the body. Do not assume the request timeout always bounds the entire stream consumption phase; verify client/JDK semantics and apply appropriate deadlines/read timeouts for the body-reading phase.

Use an overall deadline based on a monotonic clock, such as `System.nanoTime()`, and pass the remaining time down through layers. Do not add multiple independent timeouts that let total duration exceed the SLA.

### 11.1. Slow Responses and Slow Consumers

A server might trickle one byte every few seconds to keep a request alive indefinitely. Or a slow downstream writing to files/databases prevents the consumer from keeping up.

Configure body inactivity timeouts, total deadlines, and concurrent stream caps. When the consumer is slow, backpressure must stop demand instead of buffering endlessly.

## 12. Cancellation and Cleanup of Streaming Bodies

When a caller cancels a request, both the transport and body sources/sinks must be handled:

- Request upload reading a file: close the source when the publisher is cancelled per API contract.
- Response `InputStream` being read: close the stream and stop the consumer.
- Flow subscription: invoke `cancel()` and clean up buffers/queues.
- Async file sink: wait for the operation to end or cancel per contract, then close the channel.
- Temporary file: delete if unpublished.
- Semaphore permit: release exactly once after the operation no longer holds resources.
- Callbacks: do not continue using buffers/channels after cleanup.

`Future.cancel(true)` or `CompletableFuture.cancel(true)` does not guarantee every HTTP client interrupts threads or stops underlying I/O identically. Use the client's cancellation API, `subscription.cancel()`, close response streams, and apply appropriate timeouts.

### 12.1. Caller Timeout Is Not Body Completion

If the caller times out while the body reader is still running, the response body still has an owner and active resources. Do not release permits, close shared sinks, or delete temporary files before the consumer has stopped.

Use a state machine or completion signal to ensure cleanup runs once and only after the operation ends.

## 13. Retries, Redirects, and Body Replay

Retries generate extra load and may require replaying the body. Before retrying, verify:

- Is the method idempotent?
- Could the server have already processed the request before the connection broke?
- Can the request body be recreated identically?
- Has the old response body been closed?
- Does enough deadline remain?
- Are retry budgets and backoff bounded?

A one-shot `InputStream` cannot replay itself once partially read. For file uploads, open a new stream from the file on each attempt. For dynamically generated data, spool temporarily or use a deterministic generator.

For transaction-creating `POST`s, use an idempotency key or server-side deduplication before retrying. Never retry unboundedly, as overloaded downstreams can trigger retry storms.

## 14. Spooling Large Responses to Temporary Files

When large payloads must be saved, stream directly to a temporary file instead of the heap:

    Path temporary = Files.createTempFile(tempDirectory, "download-", ".part");
    boolean published = false;

    try {
        HttpResponse<Path> response =
            client.send(request, HttpResponse.BodyHandlers.ofFile(temporary));

        if (response.statusCode() / 100 != 2) {
            throw new IOException("Unexpected HTTP status");
        }

        long size = Files.size(temporary);
        if (size > maxBytes) {
            throw new IOException("Downloaded file exceeds limit");
        }

        verifyChecksum(temporary);
        Files.move(
            temporary,
            destination,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }

This is an illustrative skeleton. If you need to enforce the byte limit while writing, use a byte-counting `BodySubscriber`/custom sink or check the stream before writing; checking size only after download finishes detects overages only after disk space is already consumed.

### 14.1. Disk Also Needs a Budget

Streaming to files saves heap but increases disk I/O and temporary storage usage. Enforce max bytes per response, total temp-directory quotas, concurrent download limits, cleanup on error/cancel/restart, and a TTL/scavenger for orphan temp files.

Temp files should reside on a filesystem compatible with the destination if atomic moves are needed. Never publish unverified files.

## 15. Payload Limits, Decompression, and Parser Abuse

`Content-Length` is not reliable in all cases. For compressed responses, wire bytes can be vastly smaller than decompressed bytes.

To prevent payload expansion abuse:
- Cap actual bytes after decompression.
- Cap extracted file sizes.
- Cap archive entry counts and total expanded bytes.
- Cap record counts, field lengths, and JSON/XML depth.
- Stop reading immediately upon exceeding limits.
- Never log full error bodies.

If the client auto-decompresses, determine whether the body handler sees compressed or decoded bytes per the library. Enforce limits post-decompression to protect actual heap/disk; wire-byte limits may also be needed to protect the network.

## 16. HTTP/2 Multiplexing and Stream Limits

HTTP/2 can multiplex many logical streams onto one TCP connection. Therefore, concurrent requests do not equal socket/FD counts. One connection can carry many streams, yet each stream still holds state, flow-control windows, request/response buffers, and memory.

Bound concurrent streams per origin/client, active exchanges, per-stream buffers and queues, total connections and sockets, and request/response body lifetimes.

HTTP/2 flow control operates at both connection and stream levels. Consumers failing to read response bodies can stall streams and impact windows; clients/servers must handle cancel/reset properly. Never treat TCP connection count as the sole proxy for HTTP load.

## 17. Observing and Testing Streaming

Useful metrics:

- Request/response body bytes.
- Active streams and cancelled streams.
- Unconsumed/unclosed response bodies.
- Buffer pool usage and direct memory.
- Heap, RSS, and container memory.
- In-flight, pending, and rejected requests.
- Queue depth and admission wait times.
- Time to headers, body duration, and body idle time.
- Throughput and downstream processing rates.
- Count of payloads rejected for exceeding limits.
- Temp disk usage and file cleanup failures.
- Connection pool active/idle/pending and socket counts.

### 17.1. Testing Large Payloads

Use a test server emitting responses larger than the expected heap budget. Verify the client processes in chunks and does not allocate byte arrays/`String`s holding the entire body.

Monitor heap, allocation rate, RSS, and temp disk. Tests should run in an isolated process or against a stable baseline to minimize noise from the JVM and test framework.

### 17.2. Testing Slow Producers and Slow Consumers

- Slow-sending server: verify body idle/total timeouts fire.
- Slow-writing sink: verify backpressure reduces demand.
- Full queue: verify producer pauses/rejects instead of growing memory.
- Failing consumer: verify subscription cancellation, body closure, and permit release.
- Client cancellation: verify server-side request stops per protocol/client behavior.

### 17.3. Testing Cancellation and Retries

Test cancelling before body start, during upload, during download, on sink failure, and when timeouts race with completion. Use latches/barriers instead of sleeps to coordinate milestones.

For retries, verify each attempt obtains a fresh source, previous attempt response bodies close, and idempotency is preserved. Check actual request counts received by the server to catch duplicate retries.

## 18. Common Mistakes

1. Using `ofByteArray()` or `ofString()` for unbounded payloads.
2. Reading via streaming only to collect every chunk into a `List` or `ByteArrayOutputStream`.
3. Failing to close response `InputStream` on 4xx/5xx statuses.
4. Retaining a response body after the caller returns without an owner.
5. Using an unbounded queue between the network and the consumer.
6. Calling `request(Long.MAX_VALUE)` while downstream processes slowly.
7. Offloading callbacks onto an unbounded executor.
8. Trusting `Content-Length` without counting actual bytes.
9. Failing to cap bytes after decompression.
10. Failing to bound concurrency so aggregate buffers exceed the heap budget.
11. Retrying a request with a partially read one-shot `InputStream`.
12. Retrying `POST` without idempotency protection.
13. Assuming `Future.cancel(true)` always stops underlying HTTP I/O.
14. Treating `HttpRequest` timeout as a body read timeout without verifying semantics.
15. Writing temporary files without quotas or cleanup on cancel.
16. Treating HTTP/2 stream count as socket count.
17. Closing a shared channel/sink while another async consumer is still using it.
18. Failing to measure response body duration and unclosed body counts.

## 19. Design and Review Checklist

When implementing HTTP streaming, confirm:

1. Payloads are bounded per endpoint and tenant.
2. Request body publishers do not require holding the whole upload on the heap.
3. Response body handlers are appropriate: byte array/`String` only for small capped payloads.
4. `InputStream`/`Publisher` is consumed or closed/cancelled on all paths.
5. Actual byte counts are checked, even when `Content-Length` is missing.
6. Decoded/decompressed bytes and parser record sizes are capped.
7. Buffer sizes, queue depths, and concurrency fit into a single memory budget.
8. Backpressure reaches the producer or a reject/load-shed policy exists.
9. Event loops do not run heavy blocking/CPU work.
10. Timeouts for connect, headers, body inactivity, total deadline, and processing are distinguished.
11. Cancellation stops operations and cleans up sources/sinks per contract.
12. Permits are released only after body/resource lifecycles end.
13. Retries apply only when method/body replay semantics are safe.
14. Response bodies for both successes and errors are closed.
15. Large payloads spool to temporary files with quotas and cleanup.
16. HTTP/2 stream concurrency is bounded separately from socket counts.
17. Metrics exist for body bytes, active streams, memory, queues, timeouts, and cleanup.
18. Large payloads, slow networks, slow sinks, cancellation, retries, and overload have been tested.

Request-response streaming keeps memory stable when every layer uses finite buffers, concurrent operations are bounded, and consumers control data intake rates. Select publishers/handlers by payload size, count actual bytes, close bodies under clear ownership, and use backpressure instead of unbounded queues. Combining memory budgets with timeouts, cancellation, and retry policies prevents large payloads or slow downstreams from turning HTTP clients into heap exhaustion and resource leaks.
