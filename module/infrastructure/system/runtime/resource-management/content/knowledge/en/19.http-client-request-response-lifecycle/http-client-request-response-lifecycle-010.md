# Slow Clients, Large Responses, and Buffer Pressure

## 1. Why Can Large Responses Exhaust Memory?

An HTTP client normally receives data through sockets, transport buffers, and body handlers before passing it to application logic. If the response is collected entirely into a `byte[]`, `String`, or object graph before processing, the response size becomes the amount of data retained on the heap for every active request.

When multiple concurrent requests receive large responses simultaneously, memory scales with the product of concurrency and data size. For example, 40 responses each 8 MB in size already equal about 320 MB of raw payload if all are held in memory; actual usage can be even higher due to intermediate buffers, data copies, character strings, and objects allocated during JSON/XML parsing.

A slow-reading client can also hold response bodies, sockets, or HTTP/2 streams open longer. If the application keeps accepting new requests without capping active bodies being processed, retained buffers, busy connections, and pending tasks can climb continuously.

To manage this situation, control three factors simultaneously: **maximum body size**, **number of in-flight operations**, and **data consumption rate**. Streaming avoids retaining whole responses on the heap; backpressure and admission control keep queued data bounded.

## 2. Buffers Live Across Multiple Layers

A response can pass through several storage regions before the application finishes handling it:

1. Kernel receive buffer of the TCP socket.
2. Internal HTTP client/transport and TLS buffers.
3. Buffers provided by the body handler or reactive publisher.
4. Buffers allocated by the application when copying or merging chunks.
5. Objects/arrays/strings created by parsers from response contents.
6. Queues holding chunks, responses, or tasks waiting for consumers.

Not every layer retains the entire response. Some clients use pooled or direct memory buffers; some body handlers collect the whole body; some pipelines create extra copies. Consequently, heap consumption cannot be inferred from `Content-Length` alone.

### 2.1. Memory Multiplies via Copies

The following patterns create multiple copies or representations of the same data:

- `BodyHandlers.ofByteArray()` holds the whole body in one byte array.
- `BodyHandlers.ofString()` holds the whole content as a `String`.
- `InputStream.readAllBytes()` collects the entire stream into a new array.
- `ByteArrayOutputStream.toByteArray()` allocates a new output array in addition to its internal buffer.
- Parsing JSON/XML into an object tree can allocate far more objects and metadata than raw bytes.
- Converting `byte[]` to `String` and re-serializing can keep multiple representations alive at once.

For instance, a 10 MB JSON response does not mean the parser needs only 10 MB of extra heap. The object tree can occupy multiples of the payload size due to object headers, references, collections, and strings. The multiplier depends on structure, JVM, parser, and encoding.

### 2.2. Buffers Are Not Always on the Heap

TLS, sockets, and HTTP implementations may use native/direct memory or OS-managed buffers. Heap may look steady while container memory climbs due to direct memory, native allocations, thread stacks, or page cache. When investigating, inspect heap, direct buffers, process RSS, and container memory together.

## 3. Estimating a Memory Budget for Responses

An approximate budgeting model:

\[
M_{peak} \approx C \times (B_{transport} + B_{app} + B_{parse}) + Q \times B_{queued} + M_{shared}
\]

Where:

- `C`: number of responses concurrently being received or processed.
- `B_transport`: transport/TLS buffers held per operation.
- `B_app`: application buffers used to copy or process chunks.
- `B_parse`: memory for `String`s/object trees if parsing content.
- `Q`: number of chunks/tasks/responses waiting in queues.
- `B_queued`: average data held per queue entry.
- `M_shared`: caches, client state, connection pools, and shared structures.

This is a budgeting model, not an exact formula for every client. Measure real heap/direct memory and apply conservative limits.

If bodies are fully buffered, a simple estimate is:

\[
M_{body} \approx C \times S \times A
\]

`S` is maximum body size and `A` is the amplification factor from copying/parsing. `A` is not constant; measure it per format and code path. For example, 30 requests concurrently buffering 12 MB bodies already need 360 MB for raw payloads alone, excluding parsers and other buffers.

This budget must fit inside heap/container limits while leaving headroom for GC, other requests, threads, native memory, and shutdown operations.

## 4. Why Do Fully Buffering Response Handlers Cause Pressure?

JDK `HttpClient` provides several convenient `BodyHandler`s:

| Body handler | How Body Is Received | Appropriate When |
|---|---|---|
| `ofString()` | Collects body into a `String` | Small content with bounded size |
| `ofByteArray()` | Collects body into a `byte[]` | Small binary payloads needing full access |
| `ofInputStream()` | Returns an `InputStream` for incremental reading | Large bodies requiring sequential streaming |
| `ofFile(path)` | Writes body to a file | Large downloads without keeping all on the heap |
| `ofPublisher()` | Returns a `Flow.Publisher<List<ByteBuffer>>` | Pipelines needing demand/backpressure control |

`ofString()` and `ofByteArray()` are convenient, yet do not impose a body size limit automatically. If a server returns an unexpectedly large payload or a faulty response loops, the application can allocate excessive memory before getting a chance to check.

Never rely on `Content-Length` as the sole limit. The header may be absent on streaming/chunked bodies; with compressed content, the declared length may reflect compressed bytes rather than decompressed size. Count actual bytes while consuming the body and enforce limits on the exact representation being protected.

## 5. Streaming Responses with InputStream

With `BodyHandlers.ofInputStream()`, the application receives a stream and reads chunk by chunk. Only a fixed buffer—such as 16 KB or 64 KB—is needed rather than holding the entire response on the heap.

```java
long copyWithLimit(InputStream input, OutputStream output, long maxBytes)
        throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must not be negative");
    }

    byte[] buffer = new byte[16 * 1024];
    long total = 0;
    int count;

    while ((count = input.read(buffer)) != -1) {
        if (total > maxBytes - count) {
            throw new IOException("Response body exceeds configured limit");
        }
        output.write(buffer, 0, count);
        total += count;
    }

    return total;
}
```

This function holds only a fixed buffer and rejects when actual bytes exceed the limit. In production code, check the limit before writing an exceeding chunk so output files never grow past policy.

### 5.1. Downloading Large Responses to Temporary Files

```java
Path download(HttpClient client, URI uri, Path target, long maxBytes)
        throws IOException, InterruptedException {
    if (maxBytes <= 0) {
        throw new IllegalArgumentException("maxBytes must be positive");
    }

    Path absoluteTarget = target.toAbsolutePath();
    Path parent = absoluteTarget.getParent();
    Path temp = Files.createTempFile(parent, "download-", ".part");
    boolean published = false;

    try {
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(30))
                .GET()
                .build();

        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream body = response.body()) {
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new IOException("Unexpected status: " + response.statusCode());
            }

            OptionalLong declared = response.headers()
                    .firstValueAsLong("Content-Length");
            if (declared.isPresent() && declared.getAsLong() > maxBytes) {
                throw new IOException("Declared response size exceeds limit");
            }

            try (OutputStream output = Files.newOutputStream(temp)) {
                copyWithLimit(body, output, maxBytes);
            }
        }

        try {
            Files.move(temp, absoluteTarget,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException unsupported) {
            Files.move(temp, absoluteTarget, StandardCopyOption.REPLACE_EXISTING);
        }

        published = true;
        return absoluteTarget;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
```

The example demonstrates streaming a body to a file and publishing it only after download completes. `Content-Length` is checked for early rejection if present, while `copyWithLimit()` still counts actual bytes because the header may be missing or insufficient to protect all layers. The fallback move lacks atomicity guarantees; if atomicity is mandatory, handle filesystems lacking `ATOMIC_MOVE` per policy rather than falling back silently.

`target` must reside within an application directory with controlled write permissions; in production, validate parent directories, permissions, and quotas. Check status and close the response body even when status is unsuccessful. If a snippet of error body is needed for diagnostics, read only a small bounded byte count before closing.

### 5.2. Limits After Decompression

If an HTTP/client layer or the application auto-decompresses `gzip`/`br`, count both pre-decompression and post-decompression bytes. A tiny wire payload can expand into enormous data. Encoded-byte limits protect network/storage; decoded-byte limits protect heap/parsers. Never trust `Content-Length` as the decompressed size.

## 6. Writing Responses Directly to Files with BodyHandlers.ofFile

With JDK `HttpClient`, `BodyHandlers.ofFile(path)` writes the body to a file instead of collecting it all onto the heap:

```java
HttpResponse<Path> response = client.send(
        request,
        HttpResponse.BodyHandlers.ofFile(tempPath));
```

This is a good option when saving large payloads. However, `ofFile()` does not replace capacity-control policies: verify status, temp storage quotas, file size after download, and clean up the file if the operation fails. When you must abort immediately upon exceeding a threshold, use a byte-counting body subscriber/handler or stream through a controlled wrapper as in the previous example.

Write to a temporary file on the same filesystem as the final file and rename upon completion. Never allow consumers to read `.part` files while actively written. Clean up temp files on response error, timeout, cancellation, or service shutdown.

## 7. Backpressure: Request Data Only When the Consumer Is Ready

Backpressure is the mechanism allowing a consumer to tell a producer how much more data it can accept. If the producer emits faster than the consumer processes, the system must throttle emission, hold a bounded amount of queued data, or reject new work.

In HTTP, pressure can propagate across layers:

1. The application reads the next chunk only after processing the current chunk.
2. Body publishers emit more items only per subscriber demand.
3. HTTP/2 flow control limits in-flight data on streams/connections.
4. TCP receive windows and socket buffers influence peer send rates.

Not every API automatically propagates backpressure from the application consumer back to the network. A body handler may buffer data before delivering it to the application. Understand the client library contract and pick APIs that let you control retained data.

### 7.1. JDK HttpClient Flow API

`BodyHandlers.ofPublisher()` returns a `Flow.Publisher<List<ByteBuffer>>`. The subscriber receives a subscription and calls `request(n)` to demand the next items. The subscriber should only request more once it has processed or safely handed off current data.

```java
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1); // Start with one item.
}

public void onNext(List<ByteBuffer> buffers) {
    try {
        consume(buffers);     // Process the current chunk.
        subscription.request(1); // Request more only after finishing processing.
    } catch (Throwable failure) {
        subscription.cancel();
        signalFailure(failure);
    }
}
```

This is an illustrative skeleton, not a complete subscriber. Real code must handle `onError()`, `onComplete()`, cancellation state, and thread safety. If `consume()` writes to disk or runs slow parsing, do not unexpectedly block callback/event threads; you can hand chunks off to a separate worker provided the queue is bounded and you request the next item only when the queue has capacity.

Never call `request(Long.MAX_VALUE)` and push all chunks into an unbounded queue. Doing so eliminates backpressure benefits and moves pressure from sockets onto the heap.

### 7.2. Queues Must Be Bounded

If the network producer and disk/parser consumer run on separate executors, the connecting queue must have an explicit capacity. When the queue fills:

- Stop requesting further chunks from the publisher.
- Pause reading if the API supports it.
- Wait for the consumer to free capacity within a deadline.
- Or cancel/reject the operation if it cannot continue safely.

Never use unbounded queues to "avoid blocking". Unbounded queues only delay out-of-memory failures and inflate latency beforehand.

## 8. Bounding Concurrency and In-Flight Responses

Streaming cuts per-response memory, yet does not make concurrent requests infinite. Each response still holds sockets/streams, transport buffers, request state, and some application memory.

A semaphore can cap concurrent bodies being consumed:

```java
final class DownloadService {
    private final HttpClient client;
    private final Semaphore inFlight = new Semaphore(24, true);

    DownloadService(HttpClient client) {
        this.client = client;
    }

    long download(URI uri, OutputStream target)
            throws IOException, InterruptedException {
        if (!inFlight.tryAcquire(2, TimeUnit.SECONDS)) {
            throw new IOException("Download capacity is busy");
        }
        try {
            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofSeconds(30))
                    .GET()
                    .build();

            HttpResponse<InputStream> response = client.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream body = response.body()) {
                if (response.statusCode() < 200 || response.statusCode() >= 300) {
                    throw new IOException("Unexpected status: " + response.statusCode());
                }
                return copyWithLimit(body, target, 50L * 1024 * 1024);
            }
        } finally {
            inFlight.release();
        }
    }
}
```

The permit is held from before sending the request until the body is consumed or closed. Do not return the permit right when response headers arrive, because the body stream may stay open and still hold the socket/stream slot. The example uses 2 seconds as an illustrative admission wait; production code should calculate remaining time from an overall deadline rather than granting a fresh independent timeout. The example assumes `target` has caller-managed lifecycle and capacity limits; production code must ensure `target` is not unexpectedly shared for concurrent writes.

When using `sendAsync()` with `ofInputStream()`, the future can complete when the response and stream are ready while the body has not yet been fully read. Releasing the permit inside the headers future's `whenComplete()` is premature; hold the permit until the consumer finishes reading/closing the stream or cancellation has cleaned up.

### 8.1. Combining Concurrency with Deadlines

Never wait on a semaphore indefinitely. Create a deadline at the request boundary, calculate the remaining budget, and call `tryAcquire(remaining, NANOSECONDS)`. If acquiring fails before the deadline, return an overload status or place the request in a bounded queue. Do not spawn extra threads solely to wait on permits when the system is already overloaded.

## 9. Distinguishing Slow Clients, Slow Servers, and Slow Consumers

Long request durations do not have a single root cause. Separate the stages:

| Symptom | Signs | Where to Investigate |
|---|---|---|
| Slow connect | High connect duration | DNS, TCP handshake, proxy, TLS, connection pool |
| Slow server response | High Time to First Byte (TTFB) | Server queues, downstream dependencies, business logic |
| Low network throughput | Normal TTFB yet body transfer drags on | Bandwidth, retransmissions, congestion, packet loss |
| Slow consumer | Body arrived yet application reads/parses/writes slowly | CPU, disk throughput, parser, locks, queues, and GC |
| Excessive buffering | Heap/direct memory or queue depth climbs with in-flight bodies | Body handlers, copies, unbounded queues, concurrency |
| Long-held pools | Active/pending rises, idle drops | Unconsumed/unclosed response bodies, long requests, pool capacity |

Measure connect time, TTFB, body transfer duration, and body processing duration separately. Measuring only total request duration makes it hard to tell whether to optimize the network, server, or consumer.

## 10. Large Responses and HTTP/2 Flow Control

HTTP/2 multiplexes multiple streams onto one TCP connection. Each stream and connection has a flow-control window; the receiver controls how much data the sender may transmit before receiving further window updates.

Flow control bounds in-flight data, yet does not replace application-level limits:

- Subscribers may demand data faster than parsing speed.
- Client libraries may buffer internally ahead of the subscriber.
- Many concurrent streams still aggregate buffers and memory.
- One stream with a slow consumer can tie up a stream slot and resources longer.
- Connection-level congestion or failures can affect many streams simultaneously.

Capping in-flight requests, body sizes, and queues remains essential even with HTTP/2. Never assume one multiplexed TCP connection means memory stays flat as concurrency grows.

## 11. Timeouts, Deadlines, and Body Reads

HTTP operations can stall at many phases:

- Waiting for DNS/connect/TLS.
- Waiting for response headers/TTFB.
- Slow or intermittent body reads.
- Slow consumer parsing or output writing.
- Waiting on semaphores, executors, or connection pools.

`connectTimeout` applies only to establishing new connections. Request timeouts depend on client and body handler semantics. With streaming handlers like `ofInputStream()`, callers may receive the response/stream before finishing reading the body; subsequent stream reads require their own deadline or API timeout.

Use an overall deadline based on `System.nanoTime()` and compute remaining budgets per stage. A trickle response may never trip an idle/read timeout if the peer keeps sending tiny chunks. Overall deadlines cap the whole operation's duration.

When a deadline expires, stop the consumer, cancel subscriptions, or close response bodies per client contract. Simply having the caller stop waiting while leaving the stream open retains resources and can exhaust pool capacity.

## 12. Cancellation and Cleanup When Consumers Fall Behind

If a parser, disk write, or downstream consumer fails, do not keep receiving the body just to avoid exceptions. You should:

1. Mark the operation as failed/cancelled.
2. Stop requesting further chunks or cancel the Flow subscription.
3. Close the `InputStream`/response body or channel.
4. Delete temporary files or uncommitted buffers created so far.
5. Return semaphore permits and connection/stream ownership per proper lifecycle.
6. Record the reason and bytes received.

With `CompletableFuture`, cancelling the result future does not automatically prove the body stream closed. If the future already delivered an `HttpResponse<InputStream>`, the caller owns that stream and must close it. With `ofPublisher()`, the subscriber must call `cancel()` when ceasing consumption.

Do not close a shared client to abort a single response if the API offers per-request/body cancellation; doing so disrupts other requests. Cancel only the operation and the resources it owns.

## 13. Compressed Responses and Post-Decompression Limits

Compression shrinks wire bytes yet can spike CPU and memory during decompression. A small compressed response can expand into huge data (a decompression bomb).

Enforce limits at appropriate layers:

- Maximum encoded bytes to control network and incoming bytes.
- Maximum decoded bytes to control data after decompression.
- Maximum record/object counts to bound parsers and collections.
- Maximum nesting/depth or complexity when formats allow deep nesting.
- CPU/deadline budgets for decompression and parsing.

Never check only `Content-Length`: it may be absent, reflect only the encoded representation, or ignore expansion after transforms. Place byte counters after decoders if the goal is capping decoded bytes.

## 14. Size Limits and Response Validation

Before processing the body, check metadata that enables early rejection:

- Is the status code within the accepted set?
- Does `Content-Type` match the expected format?
- Does `Content-Length` (if present) exceed the limit?
- Is `Content-Encoding` supported and covered by a decompression policy?
- Is this endpoint permitted to return large payloads?

Then still count actual bytes while reading. Never allocate arrays sized by `Content-Length` from untrusted servers. If a response exceeds limits, cancel/close the body and record an error; do not keep buffering just to "finish reading" unless policy allows it.

For error bodies, usually only a short snippet is needed for logging or diagnostics. Cap bytes read and strip tokens, personal info, or sensitive data before logging.

## 15. Never Let Queues Turn into Unbounded Buffers

A system can stream from sockets yet still run out of heap if it pushes every chunk onto an unbounded queue for later processing.

Unsafe architecture example:

```text
HTTP response -> fast read -> unbounded queue -> slow parser
```

The queue holds chunks until the parser catches up; if the producer stays faster for long, heap climbs with accumulated data.

Bounded architecture:

```mermaid
flowchart LR
    A[HTTP body publisher] --> B[Bounded queue: 2 chunks]
    B --> C[Single/limited consumer]
    C --> D[Parser or file writer]
    C --> E[Release capacity]
    E -. demand .-> A
```

When the queue is full, the consumer has not freed capacity, so the publisher receives no demand for further chunks. If the producer cannot be backpressured, the application must reject/cancel the operation or spool to quota-bounded intermediate storage.

Cap both queue entry count and max bytes per entry. A queue capacity of 10 means little if each entry can hold a 100 MB response.

## 16. Spill-to-Disk and Storage Budgets

If responses exceed what the heap can hold, stream to temporary files or object storage instead of buffering everything. However, spill-to-disk shifts pressure from heap to disk space, IOPS, inodes, and file descriptors.

A spill policy requires:

- Dedicated temp root with strict access permissions.
- Byte quotas and concurrent file limits.
- Unique filenames tied to operation/job IDs.
- Cleanup on success, error, timeout, cancellation, and shutdown.
- A janitor to sweep orphan files after crashes via lease/age policies.
- Caps on open files and concurrent writers.
- Atomic publication if another consumer reads the output.

Never treat disk as infinite memory. When storage quotas near exhaustion, admission control must reject new downloads before the whole service runs out of room for logs or operational files.

## 17. Metrics to Detect Buffer Pressure

Track metrics per request/route with bounded cardinality:

| Metric | Meaning |
|---|---|
| `http_in_flight_requests` | Requests currently executing |
| `http_active_response_bodies` | Response bodies currently open/unconsumed |
| `http_response_bytes` | Body bytes received |
| `http_response_size` | Distribution of response sizes |
| `http_ttfb` | Time from send to first byte/headers per measurement definition |
| `http_body_read_duration` | Time spent reading body |
| `http_body_processing_duration` | Time spent parsing/writing/consuming body |
| `http_body_limit_rejected_total` | Responses rejected for exceeding limits |
| `http_body_cancelled_total` | Bodies cancelled before completion |
| `http_queue_depth` | Chunks/tasks waiting for consumers |
| `http_queue_bytes` | Total bytes retained in queues |
| `http_buffered_bytes` | Bytes currently buffered by the application, if measurable |
| `http_pool_active` / `http_pool_pending` | Connections in use and requests waiting on the pool |
| `http_read_timeout_total` | Count of body read timeouts |

Correlate heap used/committed, allocation rate, GC pauses, direct buffer usage, process RSS, container memory, free disk, and file descriptors. No single metric suffices to identify which layer is under pressure.

Avoid labels with full URLs, user IDs, request IDs, or connection IDs. Use bounded-cardinality route templates, downstream names, and status classes.

## 18. Testing Slow Clients and Large Responses

A useful test suite simulates both slow producers and slow consumers:

1. Server sends a body exceeding the limit; client must reject and close the body.
2. Server omits `Content-Length`; client still enforces limits by actual bytes.
3. Server sends chunked bodies slowly; overall deadline must terminate the operation.
4. Consumer writes to disk slowly; queue depth/bytes stay bounded and backpressure propagates properly.
5. Many concurrent large responses; heap/direct memory stay within budget.
6. Compressed bodies with huge decoded sizes; decoded-byte limit triggers.
7. Consumer throws an exception mid-body; streams/subscriptions and temp files clean up.
8. Caller cancels after headers arrive yet before reading finishes; response body closes.
9. Queue fills; system pauses demand or rejects rather than accumulating further.
10. Disk quota fills; downloads fail safely and temp files clean up.
11. Multiple HTTP/2 streams; in-flight and memory limits still hold.
12. Soak tests catch bodies, buffers, temp files, or tasks lingering after requests end.

Use a test server capable of controlling chunk sizes, chunk delays, content lengths, content encodings, and disconnects. Do not test only with one large file over localhost, because fast networking and fast consumers can mask backpressure bugs.

## 19. Common Mistakes

- **Using `ofByteArray()` for unbounded responses:** pulls entire body into the heap. Use streaming or file handlers.
- **Using `readAllBytes()` then parsing:** allocates large arrays and object graphs. Read in chunks or use streaming parsers.
- **Trusting `Content-Length`:** header may be absent or reflect compressed bytes. Count actual bytes.
- **Not bounding decoded size:** small compressed payloads expand massively. Cap after decompression.
- **Submitting unbounded requests:** each response retains buffers/connections. Use semaphores and bounded queues.
- **Releasing permits upon receiving headers:** body remains open. Hold permits until the body is consumed/closed.
- **Pushing chunks onto unbounded queues:** streaming at ingress yet buffering in the middle. Bound both entries and bytes.
- **Blocking callbacks/event loops with disk I/O:** slows other requests. Use bounded workers and matching demand.
- **Timeouts only on connect:** bodies can stream endlessly or past deadlines. Maintain total deadlines and body read policies.
- **Cancelling futures without closing bodies:** streams/sockets stay held. Cancel subscriptions or close response bodies.
- **Logging full error bodies:** allocates extra memory and risks exposing sensitive data. Read only a bounded snippet.
- **Spilling to disk without quotas:** turns OOM into disk full. Bound bytes, files, and concurrency.

## 20. Implementation Checklist

- Has a body handler matching response sizes been selected?
- Are large responses streamed rather than collected into `byte[]`/`String`?
- Are maximum encoded bytes and decoded bytes enforced?
- Is `Content-Length` checked early while still counting actual bytes?
- Are concurrent open/in-flight response bodies capped?
- Are permits held until bodies are consumed or closed?
- Are queues bounded by both entry count and total bytes?
- Do publishers receive demand only while consumers have capacity?
- Do body reads/processing enforce overall deadlines and cancellation?
- Do all status codes, errors, timeouts, and cancellations close the body?
- Do temp files have quotas, cleanup, and a janitor?
- Are metrics collected for response size, TTFB, body duration, queue bytes, heap/direct memory, and pool pending?
- Have slow servers, slow consumers, compressed payloads, disconnects, and concurrent large responses been tested?

## 21. Conclusion

Slow clients and large responses create pressure when data arrives faster than the application consumes it, or when too many responses are retained concurrently. Buffers can reside in transport, TLS, body handlers, queues, and parser object graphs; inspecting only heap or `Content-Length` is insufficient to evaluate the full budget.

Favor streaming, count actual bytes, bound both encoded and decoded sizes, keep queues bounded, apply backpressure, and cap in-flight bodies. For large payloads, spill-to-disk requires quotas and cleanup; for streaming bodies, hold permits until consumption/closing finishes. Measure TTFB, body transfer, processing duration, queue bytes, heap/direct memory, and pool pressure separately. These limits prevent large responses from causing unbounded memory, socket, connection pool, or storage growth when consumers slow down.
