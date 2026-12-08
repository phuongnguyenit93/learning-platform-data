# Decompression Bombs and Post-Decompression Data Limits

## 1. Problem: Small Payload on the Wire, Massive Data in Memory

In the **Protocol Protection** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module, securing an asynchronous client/server does not stop at TLS, authentication, or wire frame size limits. A compressed payload can be small while traveling over TCP, HTTP, or WebSocket yet **expand enormously when decompressed**. If an application trusts that "the request is only a few kilobytes" and decompresses freely, an attacker can exhaust CPU, memory, processing time, and stall other Channels.

For example: a client sends a 32 KiB compressed body containing repeating data sequences. After decompression, the body can grow to tens of MiB or more, depending on content and algorithm. If the server allocates output based on an unverified size or keeps decompressing until the stream ends, a small amount of traffic can still put heavy pressure on the heap and garbage collector. This is the **decompression bomb** attack class, often called a *zip bomb* when referring to archive files, yet also appearing in gzip, deflate, and compression-enabled protocol streams.

On Netty, the blast radius widens because one **EventLoop** can serve many Channels. If a handler decompresses or parses large data directly on the EventLoop, just one slow request increases latency for many other connections.

After this lesson, you will be able to:

1. Distinguish compressed size, decompressed size, and CPU cost of a request.
2. Enforce limits **before, during, and after** decompression, even when there is no reliable Content-Length.
3. Arrange Netty handlers/codecs to avoid unbounded allocations and avoid blocking the EventLoop.
4. Handle oversize inputs, corrupted data, and overload with clear responses and zero ByteBuf leaks.
5. Test bombs with controlled generated payloads and monitor DoS indicators.

## 2. How Does a Decompression Bomb Work?

A repeating string, runs of zero bytes, repetitive structured data, or archive files with multiple nested layers can achieve very high compression ratios. A typical decompressor does not know the application's memory budget: it keeps generating output until completion or error.

| Property | Symbol | Meaning |
| --- | --- | --- |
| Wire received size | C | Total actual compressed payload bytes received; not necessarily equal to declared Content-Length |
| Decompressed size | D | Total actual output bytes produced by the decoder; can differ greatly from C |
| Expansion ratio | R = D / C | Meaningful only when C > 0; large values signal the need to constrain |
| Decompression cost | CPU/time | Depends on data, algorithm, implementation, and current load |
| Memory usage | M | Includes input buffer, output buffer, decoder state, parsed objects, and concurrent requests |

Suppose a server allows a compressed body up to 64 KiB without capping output. An 8 KiB payload decompressing to 8 MiB already has an expansion ratio of about 1,024x. If 200 similar requests are processed concurrently, theoretical output arrays alone could reach roughly 1.6 GiB—not counting decoders, parse trees, Netty backlogs, and business objects.

Bombs do not require massive output in a single read. Attackers can send **many moderate requests**, many archive entries, or nested compression layers to accumulate cost. Beyond heap exhaustion, systems can suffer **CPU saturation, GC pauses, rising executor wait times, exhausted downstream pools, and EventLoop starvation**.

Things you must not assume:

- HTTP **Content-Length** typically describes bytes of the transmitted representation; when Content-Encoding: gzip is present, it does not tell you D.
- **TCP frame, WebSocket frame, or HTTP chunk limits** only bound one data unit at that respective layer and do not guarantee a bound on the **decompressed message**.
- Gzip **CRC/checksum** detects data corruption, not whether a payload is safe or trustworthy.
- A **low compression ratio** does not guarantee low CPU cost, especially with multiple processing layers, complex parsers, or concurrent requests.
- TLS protects the transport; TLS does **not** solve data limits at the application compression layer.

## 3. Setting Multiple Independent Limits

No single maxFrameLength value protects the entire processing path. Define multiple budgets, ideally tailored by endpoint, payload type, principal, and system capacity.

| Limit | Illustrative Example | What It Blocks |
| --- | --- | --- |
| **Max compressed bytes** | 64 KiB/request | Oversized compressed body or input before allocation/decompression |
| **Max decompressed bytes** | 1 MiB/request | Oversized output regardless of compression ratio |
| **Max expansion ratio** | 100:1 | Payloads with abnormal amplification, even before D hits the absolute cap |
| **Max concurrent inflations** | 4 tasks/server instance | Concurrent decompressions consuming CPU/RAM |
| **Max queued inflations** | 32 tasks/server instance | Pending compressed bodies while workers are busy |
| **Deadline / CPU budget** | Depends on SLO | Overly long work, hung requests, or CPU-heavy decoders |
| **Parser limits** | JSON depth, field/list item count, string size | Object explosion after D is already capped |
| **Archive limits** | Entry count, total extracted size, nesting depth | Bombs in ZIP/TAR/multi-file formats and recursion |

These numbers only illustrate how to budget; **they are not universal standards for every service**. For example, text logs can legitimately achieve high compression ratios, so a 100:1 limit might cause false positives. Measure real load, configure per endpoint, and provide clear error/exception handling rather than silently raising limits indefinitely.

A safe check per output chunk:

~~~text
compressedTotal <= MAX_COMPRESSED
decompressedTotal + nextChunk <= MAX_DECOMPRESSED
decompressedTotal + nextChunk <= compressedTotal * MAX_RATIO
activeDecompressions <= MAX_ACTIVE
queuedDecompressions <= MAX_QUEUED
~~~

Avoid integer overflow in additions/multiplications by using long, checking remaining allowance before adding, or using safe division. For streams, ratios measured over the first few bytes can be skewed or noisy; combine ratios with absolute limits and clearly define measurement windows. If a request has **C = 0**, never divide D/C: treat it as empty or malformed input per protocol policy.

**Application order matters greatly:** reject inputs exceeding max compressed bytes as early as possible; the decompressor must bound output bytes as it produces them; downstream parsers continue enforcing their own limits after decompression.

## 4. Placement of Controls in the Netty Pipeline

For gzip-compressed HTTP requests, the processing flow can be arranged as follows:

~~~mermaid
flowchart TD
    A[Socket + TLS / SslHandler] --> B[HttpServerCodec]
    B --> C{Valid headers and encoding?}
    C -- No --> X[Return error and close/exit per policy]
    C -- Yes --> D[Limit actual received compressed bytes]
    D --> E[Admission: room in worker and queue?]
    E -- No --> Y[503 / throttle]
    E -- Yes --> F[Decompress with output, ratio, and time limits]
    F --> G{Within budget?}
    G -- No --> Z[413 / release resources]
    G -- Yes --> H[Parse with limits + validate schema]
    H --> I[Business handler]
    I --> J[Response]
~~~

There are two main implementation styles:

**A. Aggregate bounded compressed body, then offload to a worker.** Suitable when allowed compressed bodies are fairly small. Netty HttpObjectAggregator bounds the body **while still compressed**, then code decompresses chunk by chunk on an executor and checks output byte counts before writing into buffers. Easy to reason about and test, though it holds the whole compressed body in memory and is unsuitable for large uploads.

**B. True streaming.** Count compressed bytes on the inbound stream, decompress incrementally with a decoder capable of bounding output size before allocation, track decompressed bytes, and push data into a bounded incremental parser. This fits large payloads/long streams, though ownership, ordering, and flow control are harder to get right.

A pipeline ordered **HttpContentDecompressor → HttpObjectAggregator** only caps the body after it passes through the decompressor; the decoder may already have allocated substantial output before the aggregator rejects it. Conversely, placing **HttpObjectAggregator before the decompressor** alone bounds C but not D. If designing streaming with separate handlers, protect **both C and D** and consider bounding output directly inside the decompressor. Do not assume adding a "post-decompression counter" handler prevents all prior allocations.

## 5. HTTP Gzip Example with Strict Limits Off the EventLoop

Suppose a demo endpoint accepts only HTTP/1.1 requests with **Content-Encoding: gzip**, up to 64 KiB compressed data, up to 1 MiB decompressed, and at most a 100:1 ratio. The example uses Netty 4.x, standard Java, and a bounded ThreadPoolExecutor. The demo closes the connection after responding and **accepts only one in-flight request per Channel**; when building HTTP keep-alive/pipelining or HTTP/2, handle multiple requests/streams separately.

### 5.1. Pipeline and Application-Level Worker Configuration

~~~java
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final int MAX_COMPRESSED = 64 * 1024;

ThreadPoolExecutor inflationPool = new ThreadPoolExecutor(
    4, 4, 0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(32),
    new ThreadPoolExecutor.AbortPolicy()
);

// Inside ChannelInitializer.initChannel(), after SslHandler when using TLS:
ChannelPipeline p = ch.pipeline();
p.addLast("httpCodec", new HttpServerCodec(4096, 8192, 8192));
p.addLast("compressedAggregator",
    new HttpObjectAggregator(MAX_COMPRESSED, true));
p.addLast("gzipGuard", new SafeGzipHandler(inflationPool));

// Pool is created once at server scope and shut down at app stop,
// after stopping incoming connections and draining/canceling remaining tasks.
~~~

In this pipeline, **HttpContentDecompressor is not placed ahead of the aggregator**. The body remains compressed while Netty enforces MAX_COMPRESSED. HttpObjectAggregator can also reject oversized bodies or invalid Expect headers; production pipelines need appropriate exceptionCaught handling to release resources and respond/close connections. For systems that must reject unauthenticated clients before receiving bodies, add header checks, rate limits, and admission before aggregation.

### 5.2. Handler Transferring Owned Data to Workers

The handler copies at most MAX_COMPRESSED bytes and submits to the pool. SimpleChannelInboundHandler auto-releases FullHttpRequest after channelRead0; **never retain the request ByteBuf** for a late-running callback.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.*;
import java.nio.charset.StandardCharsets;
import java.io.IOException;
import java.util.List;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class SafeGzipHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    private static final int MAX_COMPRESSED = 64 * 1024;
    private final Executor inflationPool;
    private boolean inFlight; // Accessed only on the Channel's EventLoop.

    public SafeGzipHandler(Executor inflationPool) {
        this.inflationPool = inflationPool;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, FullHttpRequest req) {
        if (inFlight) {
            replyAndClose(ctx, HttpResponseStatus.TOO_MANY_REQUESTS,
                "{\"error\":\"one_request_at_a_time\"}");
            return;
        }
        if (!req.decoderResult().isSuccess()) {
            replyAndClose(ctx, HttpResponseStatus.BAD_REQUEST,
                "{\"error\":\"invalid_http\"}");
            return;
        }

        List<String> encodings =
            req.headers().getAll(HttpHeaderNames.CONTENT_ENCODING);
        if (encodings.size() != 1 ||
                !"gzip".equalsIgnoreCase(encodings.get(0).trim())) {
            replyAndClose(ctx, HttpResponseStatus.UNSUPPORTED_MEDIA_TYPE,
                "{\"error\":\"gzip_required\"}");
            return;
        }

        int compressedSize = req.content().readableBytes();
        if (compressedSize == 0 || compressedSize > MAX_COMPRESSED) {
            replyAndClose(ctx, HttpResponseStatus.REQUEST_ENTITY_TOO_LARGE,
                "{\"error\":\"compressed_size_limit\"}");
            return;
        }

        // Ownership independent from auto-released FullHttpRequest.
        byte[] compressed = new byte[compressedSize];
        req.content().getBytes(req.content().readerIndex(), compressed);
        inFlight = true;

        try {
            inflationPool.execute(() -> {
                HttpResponseStatus status;
                String json;
                try {
                    byte[] decoded = SafeGzip.inflate(compressed);
                    // Real parsing/business logic also runs on worker,
                    // with its own structural and schema limits.
                    status = HttpResponseStatus.OK;
                    json = "{\"decodedBytes\":" + decoded.length + "}";
                } catch (SafeGzip.LimitExceeded ex) {
                    status = HttpResponseStatus.REQUEST_ENTITY_TOO_LARGE;
                    json = "{\"error\":\"expanded_size_or_ratio_limit\"}";
                } catch (IOException ex) {
                    status = HttpResponseStatus.BAD_REQUEST;
                    json = "{\"error\":\"invalid_gzip\"}";
                } catch (RuntimeException ex) {
                    status = HttpResponseStatus.INTERNAL_SERVER_ERROR;
                    json = "{\"error\":\"processing_failed\"}";
                }

                final HttpResponseStatus resultStatus = status;
                final String resultJson = json;
                try {
                    ctx.channel().eventLoop().execute(() -> {
                        if (!ctx.channel().isActive()) return;
                        replyAndClose(ctx, resultStatus, resultJson);
                    });
                } catch (RejectedExecutionException ignored) {
                    // EventLoop already shut down; cleanup handled via lifecycle.
                }
            });
        } catch (RejectedExecutionException rejected) {
            inFlight = false;
            replyAndClose(ctx, HttpResponseStatus.SERVICE_UNAVAILABLE,
                "{\"error\":\"server_busy\"}");
        }
    }

    private static void replyAndClose(
            ChannelHandlerContext ctx,
            HttpResponseStatus status, String json) {
        byte[] data = json.getBytes(StandardCharsets.UTF_8);
        ByteBuf payload = Unpooled.wrappedBuffer(data);
        FullHttpResponse response = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1, status, payload);
        response.headers().set(HttpHeaderNames.CONTENT_TYPE,
            "application/json; charset=UTF-8");
        response.headers().setInt(
            HttpHeaderNames.CONTENT_LENGTH, payload.readableBytes());
        response.headers().set(
            HttpHeaderNames.CONNECTION, HttpHeaderValues.CLOSE);
        ctx.writeAndFlush(response).addListener(ChannelFutureListener.CLOSE);
    }
}
~~~

**Application notes:** this snippet illustrates a *gzip-only* policy. Typical endpoints may accept **identity** (uncompressed) and **gzip**, yet must decide explicitly for each; never silently treat an unsupported Content-Encoding as identity. If there are multiple Content-Encoding values or nested compression layers, define decoding steps and enforce limits **per step as well as total output**. The demo handler sends one response then closes the Channel; if a pipelining client sends a second request while the first is running, the handler closes to reject it, so this example is not a production HTTP/1.1 pipelining implementation.

### 5.3. Incremental Decompression Checking **Before Writing Output**

SafeGzip.inflate() below is called **only on a worker**. It reads GZIP in 8 KiB chunks, counts actual output, and rejects **before writing a chunk that exceeds budget** into ByteArrayOutputStream. Reading through EOF also allows GZIPInputStream to validate stream structure/checksums.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.zip.GZIPInputStream;

public final class SafeGzip {
    private static final int MAX_EXPANDED = 1024 * 1024;
    private static final long MAX_RATIO = 100L;
    private static final int CHUNK = 8192;

    private SafeGzip() {}

    public static final class LimitExceeded extends IOException {
        public LimitExceeded(String message) {
            super(message);
        }
    }

    public static byte[] inflate(byte[] compressed) throws IOException {
        if (compressed == null || compressed.length == 0 ||
                compressed.length > 64 * 1024) {
            throw new LimitExceeded("Compressed size not allowed");
        }
        long ratioLimit = (long) compressed.length * MAX_RATIO;
        int total = 0;
        byte[] chunk = new byte[CHUNK];

        try (GZIPInputStream gzip = new GZIPInputStream(
                new ByteArrayInputStream(compressed))) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            int n;
            while ((n = gzip.read(chunk)) != -1) {
                if (n == 0) continue;
                long nextTotal = (long) total + n;
                if (nextTotal > MAX_EXPANDED || nextTotal > ratioLimit) {
                    throw new LimitExceeded("Expanded budget exceeded");
                }
                out.write(chunk, 0, n); // Allocate only after check.
                total = (int) nextTotal;
            }
            return out.toByteArray();
        }
    }
}
~~~

The example above caps the output array before growing past the threshold, yet **is not a hard real-time CPU limiter**: each gzip.read() still performs decompression work, and ByteArrayOutputStream can over-allocate capacity due to its growth strategy. Because compressed input is bounded, output is bounded, and workers/queues are bounded, the risk is better contained. For large payloads, use streaming decompression APIs with bounded buffers and tighter output control instead of returning a full byte[].

**Never run gzip.read() on the EventLoop**, even for small inputs. Do not call CompletableFuture.join() on the EventLoop to wait for a worker. Setting a total timeout does not automatically stop a CPU-bound GZIPInputStream.read(): combine input/output budgets, bounded concurrency, deadlines, cancellation where the decoder supports it, and resource isolation for tasks that cannot be safely canceled.

## 6. Why Must Limits Be Placed at Multiple Locations?

A decoder can emit data as multiple messages; checking per-message size is insufficient if the **total size** of one logical request is large. Conversely, a total counter after the decoder can trigger too late if the decoder already allocated a huge buffer in a single call.

For streaming, unify the lifecycle of a request:

~~~text
HTTP request headers
  -> start a new per-request budget
  -> each compressed chunk: increment actual input bytes
  -> decompressor: refuse output beyond remaining budget
  -> each expanded chunk: increment expanded bytes
  -> parser: enforce depth, entries and field limits
  -> LastHttpContent / completion: validate final state and release budget
~~~

**Count actual received bytes** rather than trusting Content-Length alone, since Transfer-Encoding: chunked may not declare a length upfront. In HTTP/1.1, bodies are delimited per request; in HTTP/2, logical requests reside on individual streams and many streams can run concurrently over the same connection. Counters must be bound to the right **request/stream**, not a single shared currentRequestBytes variable on the parent TCP Channel.

Reference layout when using Netty HttpContentDecompressor:

~~~text
HttpServerCodec
  -> compressed-byte counter (before decompression)
  -> HttpContentDecompressor
  -> expanded-byte counter (after decompression)
  -> HttpObjectAggregator (post-decompression limit)
  -> business handler
~~~

This layout provides size-checking layers, yet is not enough to claim a **hard allocation cap**: HttpContentDecompressor may produce output before the expanded-byte counter runs. If strict decoder-level memory limits are required, use or build a decompressor supporting a **remaining output budget**, bounded output chunks, and limit checks *inside the decompression loop*, paired with flow control and concurrent-task limits. Do not merely tack a counter onto the end of the pipeline and assume all risk is gone.

In other protocols, tracking must cover the **entire logical message**, not stop at one frame. For example, WebSocket allows splitting one message into an initial frame and continuation frames; with permessage-deflate, limits must count decompressed bytes of the **whole message**. Netty handles compression extensions, yet default settings do not guarantee satisfaction of your application's resource policies.

## 7. ByteBuf, Ownership, and Queue Pressure

Netty uses ByteBuf/ReferenceCounted to manage memory. When offloading decompression to an executor, a severe bug is keeping an inbound ByteBuf after the handler has auto-released it. When the worker reads it, the ByteBuf may already be freed or reused.

Two common ownership models:

1. **Copy a size-bounded byte[]** before offloading, as in SafeGzipHandler. The worker owns its own data, is easy to cancel, and does not depend on FullHttpRequest's lifecycle. The cost is one bounded compressed copy.
2. **retain()/release() with explicit ownership** when zero-copy is genuinely needed. Ensure release on success, error, queue rejection, cancel, and shutdown paths; never access a mutable ByteBuf concurrently across threads without a thread-safety contract.

**Bounding queues is mandatory.** If each request holds 64 KiB of input and 10,000 requests wait for workers, input queues alone can occupy hundreds of MiB. In the example, 4 workers and a max queue of 32 tasks keep retained input from these tasks bounded around 36 × 64 KiB, before counting output of up to 4 workers, decoder state, inbound buffers, and metadata. That is only part of the total budget: Channel counts, pending writes, pipelines, TLS buffers, and other pools must also be accounted for.

Avoid **CallerRunsPolicy** when submitting from the EventLoop: when the pool fills, the EventLoop itself runs decompression. With AbortPolicy, the handler catches RejectedExecutionException and returns server_busy/503 or a controlled rejection. Cap concurrent Channels/requests and enforce per-principal/IP rate limits to stop one client from monopolizing quotas.

When using ChannelConfig.setAutoRead(false) or checking Channel.isWritable(), understand they are **flow control**, not replacements for decompressed byte limits. Stopping reads does not discard data already buffered in kernel/Netty buffers, and write watermarks only reflect outbound pressure at specific points.

## 8. Not Just Gzip: WebSocket, Archives, and Structured Data

### 8.1. WebSocket permessage-deflate

In WebSocket, compression may be negotiated via an extension, and a message can fragment across multiple frames. Capping one compressed frame size does not bound the decompressed size of the **entire message**. You must:

- Check negotiated extensions and server policy; consider disabling compression for unnecessary message types or untrusted clients.
- Limit total compressed and decompressed bytes per logical message across continuation frames.
- Limit concurrent/in-flight messages and message completion time; do not hold fragments indefinitely when a peer sends slowly.
- Note that context takeover can improve compression efficiency while affecting compressor/decompressor state across messages; consider no-context-takeover if appropriate for protocol and security needs.
- Parse text/JSON after decompression with separate limits; validate content and avoid heavy CPU work on the EventLoop.

### 8.2. ZIP, Tar, and Attachment Packages

A ZIP can contain thousands of tiny files, huge entries, nested archives, or falsified uncompressedSize metadata. Checking only the input ZIP size and trusting the entry's uncompressedSize field is insufficient. When extracting archives, limit **total actual extracted bytes across all entries**, file count, per-entry size, nesting depth, time, and expansion ratio; reject abnormal entries.

Besides decompression bombs, writing extracted files to disk must prevent **path traversal** (paths escaping the destination directory), symlinks, or colliding filenames. This is an additional defense layer and does not alter resource-limiting principles.

### 8.3. Post-Decompression Parsers Can Also Be Attacked

Even when D <= 1 MiB, JSON/XML/Protobuf or application schemas can create many objects, deep nesting, huge strings, or non-linear processing costs. Enforce depth, element count, string length, collection size, access permissions, and downstream operation limits. Never echo entire malformed payloads into logs or responses.

## 9. Error Handling, Timeouts, and System Observability

| Scenario | Recommended Response | Resources to Clean Up |
| --- | --- | --- |
| Compressed bytes over limit | 413 Payload Too Large (or protocol equivalent) | Release inbound, abort body stream or close Channel per policy |
| Decompressed bytes or ratio over limit | 413 Payload Too Large | Stop decoder early, release held output, stop parsing |
| Corrupted gzip or unsupported encoding | 400 Bad Request / 415 Unsupported Media Type | Close/complete decoder and request state |
| Executor queue full | 503 Service Unavailable / appropriate retryable code | Do not hold tasks outside queue, never run blocking work on EventLoop |
| Deadline expired | Timeout per API contract | Mark request completed once, cancel if possible, drop late results |
| Client disconnected | No response on old Channel | Release ByteBuf, clean timeouts/queues, close trace |

When a worker finishes after a timeout or after the Channel has closed, the callback returning to the EventLoop must check **request generation, pending state, and whether the Channel is still active** before sending a response. Canceling a Future does not guarantee immediately stopping a blocking decoder; worker execution caps and cleanup must exist independently.

Do not log full payload contents to "investigate zip bombs". Log safe fields such as requestId, policy-compliant IP/tenant, encoding, observed C and D, ratio, rejection reason, decode duration, and queued task count. Limit metric label cardinality, and never use raw URL/query or arbitrary user input as labels.

Useful metrics:

- compressed_body_bytes and decompressed_body_bytes histograms;
- expansion_ratio, decompression_duration, and counts exceeding each threshold;
- active_inflations, queued_inflations, rejected_inflations;
- counts of 413/400/415/503 responses;
- event_loop_lag, heap usage, GC pauses, and outbound pending bytes;
- requests canceled or failed after client disconnect.

A DoS attack can drive up queue wait times and event loop lag before OOM occurs. Monitor **both CPU and backlogs** to detect early.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Checking only Content-Length | D is unknown; misses chunked/spoofed metadata | Count actual received bytes and decompressed bytes |
| Configuring only maxChunkSize or WebSocket maxFrameSize | One logical message can still be huge | Enforce per-request/message post-decompression quotas |
| Placing HttpObjectAggregator only before decompressor | Small compressed body, unbounded D | Enforce output budget during decompression |
| Placing counter only after decompressor | Decoder may allocate heavily before counter runs | Bound output inside decoder with finite streaming buffers |
| Running GZIPInputStream.read on EventLoop | All Channels sharing the EventLoop slow down | Offload to bounded pool and process asynchronously |
| Using unbounded queues | Small requests accumulate into OOM | Admission control, queue bounds, rejection |
| Using CallerRunsPolicy | EventLoop runs decompression when workers are full | AbortPolicy or policy that never blocks EventLoop |
| Trusting ZIP metadata as true size | Can be falsified or hide nested bombs | Count actual extracted bytes, bound entries/depth/total |
| Mishandling ByteBuf retain or forgetting release | Use-after-release or direct memory leaks | Copy bounded input or retain/release by ownership |
| Timing out yet continuing to parse/send response | CPU and memory continue being consumed | Deadlines + request state + cancel/drop late results |

## 11. Testing with EmbeddedChannel and Integration Tests

**EmbeddedChannel** is suitable for testing pipelines, error classification, and ByteBuf ownership at the handler level. For code offloading to a real executor, use a controllable fake executor or latch/Future to verify when callbacks return to the EventLoop; use EmbeddedChannel's runPendingTasks() when appropriate. Never rely primarily on Thread.sleep() for correctness.

Key test cases:

1. **Normal payload:** small gzip, D below both max output and max ratio; OK response, accurate body.
2. **Limit C:** compressed body over 64 KiB or Transfer-Encoding: chunked growing past max; rejected before worker decompression.
3. **Limit D:** small compressed gzip expanding over 1 MiB; decoder stops before writing chunk beyond threshold.
4. **Ratio limit:** highly compressible body with D under 1 MiB yet exceeding 100:1; error returned per policy.
5. **Exact boundary:** D equal to limit accepted; D 1 byte over rejected.
6. **Corrupted data:** bad gzip header, wrong CRC, stream missing footer, empty payload; appropriate error returned without leaking internal exceptions.
7. **Unsupported encoding:** identity or nested encodings on gzip-only endpoint; returns 415 without misdecoding.
8. **Full pool:** active workers and queue occupied; new tasks rejected, EventLoop stays responsive, no CallerRunsPolicy execution.
9. **Disconnect/timeout:** client closes while worker is inflating; no late response written, no indefinitely held buffers/tracing spans.
10. **Multiple concurrent requests:** global inflight cap respected; no OOM from queues or live outputs.
11. **Fragmented WebSocket:** total D of one message exceeds limit even when each frame is small; continuation frames not bypassed.
12. **Nested archives and deep parsers:** total extracted bytes, entry count, nesting, and parser depth limits all operate independently.

To generate test data, compress repeated characters or zero bytes in memory **at known sizes inside an isolated test environment** and verify rejection without creating massive bomb files on disk. Final performance tests need a real server, many Channels, and measurements of heap/direct memory, CPU, and EventLoop latency to evaluate recovery under load.

### Scenario Exercise

A Netty server receives HTTP POST requests carrying gzipped JSON for batch product import. Business requirements allow at most 128 KiB compressed data, 2 MiB decompressed data, and 20 concurrent decompression tasks; clients may open multiple connections.

Design the request ingestion flow so that:

- Every compressed byte is counted, including HTTP chunked and requests without Content-Length;
- Gzip output is bounded **while the decoder is producing data**;
- JSON parsing limits depth, item count, and string length;
- Worker pool and queue have global caps; the EventLoop never calls gzip.read();
- Handling exists for client disconnect, full queue, corrupted gzip, and output over limit;
- Metrics track C, D, expansion ratio, decompression time, rejections, and event loop lag.

**Passing criteria:** valid requests are processed; payloads exceeding any threshold are blocked in a controlled manner; no decompression branch runs on the EventLoop; every ByteBuf and task has an explicit lifecycle; concurrency tests do not create unbounded queues or outputs.

## 12. Production Readiness Checklist

- Identified all decompression points: HTTP, WebSocket extensions, custom codecs, attachments, nested archives?
- Compressed byte limits based on **actual received data**, independent of Content-Length?
- Limits on decompressed bytes, expansion ratio, and output allocation **before exceeding thresholds**?
- Total message limits across multiple HTTP chunks/WebSocket continuation frames?
- CPU-heavy decoders run on executors with bounded concurrency/queues?
- Timeouts, cancellation, and cleanup when requests fail, are rejected, or Channels close?
- Limits on JSON/XML/schemas and archive file counts/depth after decompression?
- Proper ByteBuf reference-counting management, avoiding passing auto-released buffers to workers?
- Appropriate 400/413/415/503 responses, structured logging, and no sensitive payload leakage?
- Tested valid, exact-boundary, oversized, extreme-ratio, malformed, full-queue, and multi-Channel concurrent traffic?

For Netty, defending against decompression bombs requires coordinating **input limits, decoder-level output limits, concurrency cost limits, and business parser controls**. Moving decompression off the EventLoop protects network responsiveness; resource budgets and boundary tests determine whether a compressed payload can exhaust the system.
