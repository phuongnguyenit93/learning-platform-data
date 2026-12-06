# Managing Connections, Long-Lived Subscriptions, and Shared Resources

RSocket typically keeps connections open so multiple interactions can share a single TCP or WebSocket session. Realtime streams can stay active for long periods, while large payloads can generate many buffers and fragments before being processed by the application. Without proper lifecycle management for connections, subscriptions, Payloads, and ByteBufs, applications easily suffer memory leaks, retain resources after clients disconnect, or experience memory spikes when receive rates exceed processing rates.

This lesson focuses on resource management in RSocket Java: sharing connections, cleaning up long-lived subscriptions, understanding Netty ByteBuf reference counting, releasing Payloads on time, and bounding memory when transmitting large data. The content applies to RSocket over TCP or WebSocket, reactive interactions, and client/server implementations in Java and Spring Boot.

After this lesson, you will be able to:

- Distinguish the lifecycles of connections, interactions, subscriptions, Payloads, and ByteBufs.
- Understand Netty's reference counting and retain/release rules.
- Handle received Payloads without leaking or accessing freed buffers.
- Split large data into bounded chunks.
- Distinguish protocol-layer fragmentation from application-layer chunking.
- Bound buffers, concurrency, and prefetch to control memory.
- Clean up long-lived subscriptions on completion, error, cancellation, or application shutdown.

## 1. Resource Layers in an RSocket Connection

An RSocket connection can serve multiple concurrent interactions. Each interaction can in turn create its own subscriptions and payloads. When transmitting large data, payloads may reference memory regions managed by Netty.

At least five resource layers should be distinguished:

| Resource | Lifecycle | Example |
|---|---|---|
| Transport connection | From when the network connection opens until it closes | TCP channel or WebSocket session |
| RSocket session | From successful SETUP until the session closes | RSocket instance |
| Interaction | From opening the request until complete, error, or cancel | request-stream |
| Subscription | From subscribe until terminal signal or cancel | Flux watching realtime prices |
| Payload/ByteBuf | Per decoder and ownership contract; with zero-copy, until reference count reaches 0 | Data and metadata of a frame |

~~~mermaid
flowchart TD
    A[Transport connection] --> B[RSocket session]
    B --> C1[Request-response]
    B --> C2[Long-lived request-stream]
    B --> C3[Request-channel]
    C2 --> D[Reactive subscription]
    C3 --> E[Reactive subscription]
    D --> F[Payload]
    E --> G[Payload]
    F --> H[Netty ByteBuf data/metadata]
    G --> H
    H --> I[release when ownership ends]
~~~

Closing one subscription does not necessarily close the entire RSocket connection. Conversely, closing the connection can terminate many interactions on that connection. Releasing a Payload also does not mean the connection or subscription has ended.

A good design clearly specifies who owns each resource and what event ends its lifecycle.

## 2. RSocket and Netty Use Reference-Counted Buffers

RSocket Java relies on Netty for data transmission. Netty uses reference counting for many objects such as ByteBuf to reduce memory allocations and copying.

A reference-counted ByteBuf:

- When created, the buffer usually starts with a reference count of 1.
- retain() increments the reference count when a component needs to hold the buffer longer than the current ownership.
- release() decrements the reference count.
- When the reference count reaches 0, the memory is returned to the allocator or pool for reuse.
- Accessing a buffer after its reference count reaches 0 can throw IllegalReferenceCountException or cause invalid behavior.

~~~mermaid
flowchart TD
    A[Allocate ByteBuf] --> B[refCnt = 1]
    B --> C{Need another owner?}
    C -->|Yes| D[retain]
    D --> E[refCnt = 2]
    C -->|No| F[Use buffer]
    E --> G[Owner A releases]
    G --> H[refCnt = 1]
    H --> I[Owner B releases]
    F --> J[release]
    I --> K[refCnt = 0]
    J --> K
    K --> L[Memory returned to allocator]
~~~

Reference counting does not automatically know whether data processing has finished. Applications must follow the ownership contract of the API from which the buffer was received.

### retain and release must balance

If retain() is called once, there must be a corresponding release() for the additionally held reference. Do not release more times than retained, and do not release a buffer while another component still holds ownership.

Example:

~~~java
ByteBuf retained = source.retainedDuplicate();

try {
    processAsync(retained);
} catch (Throwable error) {
    retained.release();
    throw error;
}
~~~

This example illustrates creating a view with an incremented reference count before handing it off to another task. The receiving task must take responsibility for releasing it exactly once upon completion. In production code, also handle cases where the task is cancelled or fails to be scheduled so release is not missed.

If data is only needed after current processing completes, retaining is usually unnecessary. Decode or copy into an independent data type and release the original buffer.

## 3. Payload Is Also a Reference-Counted Resource

RSocket Java represents a message's data and metadata with Payload. How Payload holds memory depends on the PayloadDecoder configured by the receiving endpoint.

RSocket Java offers two primary choices:

| Decoder | How Data/Metadata Are Created | Must Application Track Release? |
|---|---|---|
| PayloadDecoder.DEFAULT | Independent copy from frame buffer | No need to manage reference count of the original frame |
| PayloadDecoder.ZERO_COPY | Retained slice on frame buffer | Yes; must release Payload once processing finishes |

DEFAULT is the default configuration. It is easier to use because data and metadata are copied, requiring no manual tracking or releasing. ZERO_COPY reduces copying and can lower latency, but shifts buffer lifecycle responsibility to the application.

Example enabling zero-copy on the client side:

~~~java
RSocketConnector connector = RSocketConnector.create()
    .payloadDecoder(PayloadDecoder.ZERO_COPY);
~~~

If ZERO_COPY is not enabled, do not mechanically apply the release examples below to every Payload. Check the decoder and ownership contract of the endpoint receiving the data.

When receiving Payloads from low-level RSocket APIs with PayloadDecoder.ZERO_COPY:

1. Read data and metadata while the payload is still valid.
2. Convert data into an independent object or copy into independently owned memory if needed long-term.
3. Call release() exactly once when the application finishes processing the payload.
4. If transferring ownership to another component, explicitly agree on which side is responsible for releasing.

Example reading a response:

~~~java
// Assumes the receiving endpoint configured PayloadDecoder.ZERO_COPY.
Mono<OrderView> order =
    socket.requestResponse(requestPayload)
        .map(payload -> {
            try {
                return decodeOrder(payload.getData());
            } finally {
                payload.release();
            }
        });
~~~

decodeOrder must create an OrderView independent of the ByteBuf. If the returned object still retains a slice or reference to the original buffer, releasing in finally will invalidate that data.

With request-stream, each payload must be released, not just the last payload:

~~~java
// Assumes the receiving endpoint configured PayloadDecoder.ZERO_COPY.
Flux<Event> events =
    socket.requestStream(requestPayload)
        .map(payload -> {
            try {
                return decodeEvent(payload.getData());
            } finally {
                payload.release();
            }
        });
~~~

If using Spring RSocketRequester and receiving decoded DTOs, the framework manages Payloads at the conversion layer. Do not manually release ByteBufs inside DTOs if the DTO does not own a ByteBuf. If using low-level RSocket APIs or custom codecs, carefully read the ownership contract of the API, PayloadDecoder, and codec in use.

### Avoid skipping release on errors in ZERO_COPY mode

With ZERO_COPY, place release in finally to ensure the buffer is freed even if the decoder throws an exception:

~~~java
Event decodeAndRelease(Payload payload) {
    try {
        return decodeEvent(payload.getData());
    } finally {
        payload.release();
    }
}
~~~

Do not write code that only releases after successful decoding:

~~~java
// Unsafe if decodeEvent throws an exception.
Event event = decodeEvent(payload.getData());
payload.release();
return event;
~~~

If the decoder fails, the second snippet skips release and can leak the buffer.

## 4. Ownership Rules When Sending Payloads

When sending Payloads via RSocket APIs such as requestResponse, fireAndForget, requestStream, or requestChannel, follow the API's ownership contract. In RSocket Java's send APIs, the payload is transferred to the RSocket layer for sending; the caller should not continue using or manually re-releasing the payload after transferring ownership, unless the API/implementation documentation specifies a different contract.

Create a new payload per subscription if the pipeline may execute multiple times:

~~~java
Mono<OrderView> getOrder(RSocket socket, byte[] encodedRequest) {
    return Mono.defer(() -> {
        Payload request = DefaultPayload.create(
            Unpooled.copiedBuffer(encodedRequest)
        );

        return socket.requestResponse(request)
            .map(response -> {
                try {
                    return decodeOrder(response.getData());
                } finally {
                    response.release();
                }
            });
    });
}
~~~

Mono.defer creates a fresh Payload for each subscription. This avoids resending the same Payload that already transferred ownership or was freed on an earlier execution.

Do not share a mutable ByteBuf across multiple concurrent requests. If sending the same content to multiple peers, create independent copies or retain separately per ownership and release the exact number of times.

### How do copy, slice, and duplicate differ?

| API | Allocates New Data Region? | Shares Original Memory? | Reference Count |
|---|---|---|---|
| copy() | Yes | No | New buffer has its own lifecycle |
| slice() | No | Yes | Does not auto-increment reference count |
| duplicate() | No | Yes | Does not auto-increment reference count |
| retainedSlice() | No | Yes | Increments reference count |
| retainedDuplicate() | No | Yes | Increments reference count |

slice() and duplicate() create views over the same memory. They do not make data live longer. If the original buffer is released, non-retained views are also no longer safe to access.

Use copy() when independent data is needed or must outlive the original payload's release. Use retainedSlice() or retainedDuplicate() when memory sharing is desired and ownership can be clearly managed on both sides.

## 5. Choosing an Allocator and Avoiding Unnecessary Allocations

Netty supports heap buffers, direct buffers, and pooled allocators. A pooled allocator reuses memory regions to reduce allocation costs, making reference-count management especially critical.

Guidelines:

- Prefer the allocator provided by the transport/framework when possible.
- Do not allocate buffers larger than actually needed.
- Avoid repeatedly copying data between byte[], String, and ByteBuf.
- Only retain buffers when zero-copy or memory sharing is truly needed.
- Do not hold ByteBufs in long-lived caches or collections unless ownership is explicitly designed.
- Measure direct memory and heap memory separately when investigating issues.

Example creating a payload from a byte array with an independent copy:

~~~java
Payload payload = DefaultPayload.create(
    Unpooled.copiedBuffer(fileChunk)
);
~~~

copiedBuffer copies byte[] into a ByteBuf. After creation, modifying the original byte array does not alter payload contents. If wrappedBuffer is used, the ByteBuf may share the original byte array; in that case, do not mutate the array while the payload is being sent.

There is no need to call retain() simply because a buffer comes from a pooled allocator. Increment the reference count when there is an actual additional owner, not "just to be safe."

## 6. Transmitting Large Data: Fragmentation and Chunking

RSocket can fragment a large payload into multiple frames at the protocol layer. The receiver collects fragments to reconstruct the interaction's payload. This mechanism allows payloads to exceed the transport's frame size limit, but does not automatically turn a large message into an unbounded-memory stream.

Distinguish between:

| Mechanism | Scope | Effect |
|---|---|---|
| Fragmentation | Protocol layer | Splits a single payload into smaller frames for transmission |
| Chunking | Application layer | Splits large content into multiple bounded-size messages |
| Request-stream | One request, multiple responses | Streams data incrementally from server |
| Request-channel | Multiple request items and multiple response items | Sends data incrementally and receives feedback while transferring |

If the receiver must reassemble all fragments into a single Payload before the handler runs, memory for the entire large payload must still be reserved. Thus, protocol fragmentation does not replace application-layer chunking when data can be very large.

### When to use fragmentation?

Use fragmentation when a single payload must exceed the allowed frame size and both peers support the configured fragmentation settings. In RSocket Java, `fragment(mtu)` sets the size threshold at which payloads are split into fragments. The receiving side can set `maxInboundPayloadSize` to cap payload size after reassembly:

~~~java
RSocketConnector connector = RSocketConnector.create()
    .fragment(16 * 1024)
    .maxInboundPayloadSize(32 * 1024 * 1024);
~~~

In this example, the sender splits frames larger than 16 KiB into fragments; the receiver rejects reassembled payloads exceeding 32 MiB. `maxInboundPayloadSize` must be greater than or equal to the transport's `maxFrameLength`; if smaller, the connector configuration is invalid. Without setting this limit, RSocket Java defaults to no limit on reassembled payload size at the connector layer.

Choose an MTU/fragment size appropriate for the transport, cap maximum payload size, and test cases where peers lack support or have mismatched configurations.

Fragmentation does not reduce total bytes transmitted and can increase buffer overhead due to holding fragments prior to reassembly. Do not use it as a way to bypass request size limits.

### When to use chunking?

For files, images, video, or large binary data, it is usually better to split data into chunks at the application layer. For example, each chunk contains:

~~~java
public record FileChunk(
    String transferId,
    long sequence,
    boolean last,
    byte[] content
) {}
~~~

transferId identifies a transfer, sequence establishes chunk ordering, and last signals the final chunk per the application contract. Checksum, total size, offset, or resume metadata can be added if needed.

Keep chunk size bounded, such as 32 KiB or 64 KiB, and benchmark under realistic load to pick an optimal value. Too-small chunks increase message counts and overhead; too-large chunks raise per-interaction memory and buffering latency.

## 7. Downloading Large Data with Request-Stream

When a client downloads data from a server, the responder can emit chunks via a Flux:

~~~java
@MessageMapping("files.download")
public Flux<FileChunk> download(DownloadRequest request) {
    return fileService.readChunks(
        request.fileId(),
        64 * 1024
    );
}
~~~

The requester receives each chunk:

~~~java
Flux<FileChunk> chunks =
    requester.route("files.download")
        .data(new DownloadRequest(fileId))
        .retrieveFlux(FileChunk.class);
~~~

The application can write each chunk sequentially to a file or storage. Do not collectList() all chunks when a file can be large, as that retains every item in memory before continuing.

A sequential processing pipeline limits the number of chunks in flight:

~~~java
Mono<Void> saveDownload(Flux<FileChunk> chunks) {
    return chunks
        .concatMap(chunk ->
            fileStore.append(
                chunk.transferId(),
                chunk.sequence(),
                chunk.content()
            )
        )
        .then();
}
~~~

concatMap waits for one chunk to finish processing before moving to the next. If storage supports parallel offset writes, flatMap with bounded concurrency and prefetch may be used; ensure ordering or offsets are strictly validated.

## 8. Uploading Large Data with Request-Channel

When a client sends multiple chunks to a server and needs progress updates or results during transfer, request-channel is a suitable model.

A Spring handler can accept a Flux of chunks and return a Flux of status updates:

~~~java
@MessageMapping("files.upload")
public Flux<UploadProgress> upload(Flux<FileChunk> chunks) {
    return uploadService.accept(chunks);
}
~~~

Client side:

~~~java
Flux<UploadProgress> progress =
    requester.route("files.upload")
        .data(chunksToUpload)
        .retrieveFlux(UploadProgress.class);
~~~

The input is a stream of chunks; the output is a stream of progress/results. Client and server can throttle data in both directions according to demand. When the client cancels the subscription, the server must stop writing or release temporary resources per application policy.

If an upload only requires a single final confirmation, a single response or final result message can be designed depending on the API mapping. What matters is not assembling a huge file into a single byte[] or a giant Payload when a chunk stream meets the requirements.

## 9. Bounding Buffers and Backpressure

Backpressure lets subscribers request only as many items as they can process. However, some external sources such as device callbacks, event buses, or non-reactive APIs may emit data without waiting for demand. In such cases, a bounded buffering strategy is needed.

Example using a bounded buffer:

~~~java
Flux<SensorEvent> bounded =
    externalFeed.events()
        .onBackpressureBuffer(
            256,
            dropped -> log.warn(
                "Buffer full; dropped event {}",
                dropped.sequence()
            ),
            BufferOverflowStrategy.DROP_OLDEST
        );
~~~

When the buffer fills, the example drops the oldest item and logs. This is only an illustrative policy; if every event is critical, never silently drop. Use a durable queue or reject/close the stream to preserve data integrity.

Common strategies:

| Strategy | Memory | Trade-off |
|---|---|---|
| Bounded buffer | Bounded | Requires an overflow policy when full |
| Drop latest | Bounded | Discards new data |
| Drop oldest | Bounded | Discards old data |
| Latest | Very small | Retains only the most recent state |
| Sample/throttle | Reduces item count | May skip intermediate updates |
| Persist to disk/broker | Offloads from heap | Increases complexity and I/O |

Never use an unbounded onBackpressureBuffer() for a source capable of continuous emission. If a consumer slows down for an extended period, the queue can exhaust the heap.

### Limiting concurrency and prefetch

flatMap can run multiple tasks concurrently. Higher concurrency and prefetch mean more items waiting or actively in flight.

~~~java
Flux<StoredChunk> stored =
    chunks.flatMap(
        chunk -> storage.write(chunk),
        4,
        1
    );
~~~

In this example, at most four write operations execute concurrently and prefetch is kept low. Choose values based on storage capacity and chunk size. If ordering is required, use concatMap or validated offset writes.

limitRate can throttle upstream demand into smaller batches. However, it does not replace bounded buffering at external sources that do not respect demand.

## 10. Estimating Memory Before Deployment

A simple way to estimate buffer memory is:

\[
M_{\text{queue}} \approx N_{\text{items}} \times S_{\text{average}}
\]

Where:

- N_items is the maximum number of items that can sit in the queue.
- S_average is the average size of one payload/chunk.

For example, 256 chunks of 64 KiB each require about 16 MiB of raw data for one queue:

\[
256 \times 64 \text{ KiB} = 16 \text{ MiB}
\]

If 20 subscriptions each hold such a queue, raw data can reach roughly 320 MiB, excluding overhead from objects, ByteBufs, metadata, fragments, the allocator, and copies.

An overall estimate should consider:

\[
M_{\text{total}} \approx
M_{\text{connections}} +
M_{\text{in-flight}} +
M_{\text{queues}} +
M_{\text{fragment-assembly}} +
M_{\text{application-copies}}
\]

Not every component lives on the Java heap. Direct ByteBufs can consume native memory. Therefore, track heap, direct memory, active buffer counts, and allocation/release counts.

### Enforce size limits at multiple layers

- Limit data and metadata size per payload.
- Set `maxInboundPayloadSize` on the receiving side and limit total reassembled payload size.
- Limit chunk size at the application layer.
- Limit the number of pending chunks.
- Limit concurrent uploads/downloads.
- Set deadlines per transfer.
- Cap file or object sizes per user/tenant permissions.

Limiting frame size alone is not enough if a large payload can be split across many fragments.

## 11. Managing Long-Lived Subscriptions

A realtime request-stream can remain active for minutes or hours. Subscriptions must terminate when the client leaves the screen, a device stops watching, or the application shuts down.

Use doFinally to observe complete, error, and cancel signals:

~~~java
Flux<PriceUpdate> watch(String symbol) {
    return priceFeed.watch(symbol)
        .doFinally(signal -> {
            log.debug(
                "Price subscription ended: {} ({})",
                symbol,
                signal
            );
        });
}
~~~

If an external source requires explicit registration and deregistration, bind cleanup to the subscription lifecycle. Example using Flux.using:

~~~java
Flux<PriceUpdate> watch(String symbol) {
    return Flux.using(
        () -> priceFeed.openSubscription(symbol),
        subscription -> subscription.events(),
        subscription -> subscription.close()
    );
}
~~~

Flux.using creates the resource upon subscription and invokes cleanup on complete, error, or cancel. For asynchronous cleanup, use usingWhen and supply appropriate cleanup handlers.

Do not rely on doOnComplete as the sole place to close resources. When a subscriber cancels, the complete signal is not sent to the cancelled subscriber; doFinally or using handles cancellation as well.

### Keep Disposable to cancel proactively

If a component subscribes on its own, it must retain the Disposable to stop the subscription when the component's lifecycle ends:

~~~java
private Disposable subscription;

void start(String symbol) {
    subscription = priceClient.watch(symbol)
        .subscribe(
            this::updateView,
            error -> log.warn("Price stream failed", error)
        );
}

void stop() {
    if (subscription != null) {
        subscription.dispose();
    }
}
~~~

In Spring, call dispose inside a shutdown method or bean lifecycle callback. Even better, whenever possible, return the Flux to the caller instead of subscribing internally inside a service so lifecycle is managed in one place.

## 12. Sharing Connections and Resources Across Requests

One RSocket connection can multiplex multiple interactions. Applications should usually manage connections per endpoint and reuse them across requests rather than opening a new connection per operation.

A connection manager needs to:

- Create a connection for an endpoint according to application policy.
- Share RSocket/RSocketRequester across components calling the same endpoint.
- Monitor onClose and handle connection closure.
- Stop issuing new requests when the connection is unavailable.
- Close the connection during application context shutdown.
- Bound the number of connections if the application talks to many endpoints.

Do not call connect() for every event or chunk. Doing so creates excessive handshakes, sockets, keepalive tasks, and transport buffers.

Note that Mono<RSocket> from `connect(transport)` creates a new connection per subscriber unless reconnect or resume is enabled. Therefore, if multiple components subscribe to the same connect Mono, the application may inadvertently open multiple connections. Let a connection manager own one connected session, share the RSocket with callers, and dispose of it when the manager shuts down.

For a shared hot source, define clearly whether new subscribers receive past events or only events from subscription time onward. If using replay/cache, set limits on item count or retention duration. Unbounded cache/replay on long-lived streams can cause memory to grow indefinitely.

Never share a mutable Payload or ByteBuf across subscribers. Sharing decoded immutable objects is typically safer and easier to manage. If zero-copy buffers must be shared, design per-subscriber ownership and ensure every retain has a matching release.

## 13. Cleanup When Uploads/Downloads Are Cancelled or Fail

Large transfers can be interrupted by timeouts, disconnects, or user cancellations. The application must define the state of temporary data:

- Are written chunks retained for resuming?
- Are temporary files deleted when a transfer is cancelled?
- Does state metadata need to be persisted to resume after reconnect?
- How are duplicate or out-of-order chunks detected?
- Who is responsible for closing file handles and releasing buffers?

Example managing temporary files with usingWhen:

~~~java
Mono<UploadReceipt> receiveUpload(Flux<FileChunk> chunks) {
    return Mono.usingWhen(
        uploadStore.createTemporaryUpload(),
        upload -> chunks
            .concatMap(upload::append)
            .then(upload.commit()),
        upload -> upload.close(),
        (upload, error) -> upload.abort(error),
        upload -> upload.abort(
            new CancellationException("Upload cancelled")
        )
    );
}
~~~

This example illustrates cleanup on completion, error, or cancellation. The uploadStore API is an application abstraction; the implementation must ensure abort/close are safe when invoked once per lifecycle.

If business logic requires resume, do not immediately delete temporary data on cancellation. Instead, record transfer state and an expiration timestamp, then sweep abandoned uploads via a time-bounded cleanup job.

## 14. Distinguishing ByteBuf from Spring DataBuffer

When using RSocket Java directly, applications typically work with Payload and Netty ByteBuf. In some Spring pipelines, data may be represented by DataBuffer.

DataBuffer can also be backed by Netty ByteBuf and may require releasing depending on the implementation type. When using Spring Core, use APIs such as DataBufferUtils.release or DataBufferUtils.releaseConsumer according to the pipeline's ownership contract.

Do not assume every byte[] or DTO needs releasing. Only reference-counted resource types or types documented as requiring explicit management need this operation.

Practical rules:

- ByteBuf/Payload at the RSocket Java layer: track retain/release.
- DataBuffer in Spring: track ownership and use DataBufferUtils when required.
- Copied byte[] or String: managed by standard garbage collection.
- DTOs not holding references to original buffers: do not release DTOs.

## 15. Leak Symptoms and How to Observe Them

Common symptoms:

| Symptom | Possible Cause |
|---|---|
| Direct memory grows continuously | ByteBuf/Payload not released |
| IllegalReferenceCountException | Buffer accessed after release or over-released |
| Heap grows with subscription count | Unbounded cache/replay/buffer or retained old subscriptions |
| Many open sockets over time | Repeatedly creating connections without disposing |
| High CPU on large payloads | Repeated copying/serialization or overly fine fragmentation |
| Slow consumer causes memory growth | Large or unbounded queue |
| File handles grow | Upload/download fails to clean up on cancel/error |
| Events still processed after client leaves | Subscription not cancelled or source ignores cancel |

Netty leak detection can be enabled in test environments to uncover forgotten buffers. High detail levels can impose significant overhead, so do not enable the most sensitive level continuously in production without assessing impact.

Metrics to monitor:

- Heap used and direct memory used.
- ByteBuf allocation/release counts if instrumentation is available.
- Connection count and connection lifetime.
- Active interactions/subscriptions count.
- Concurrent uploads/downloads count.
- Queue depth, buffer overflows, and dropped chunks count.
- Payload sizes and transfer durations.
- Cancelled subscriptions and cleanup failures count.

## 16. Testing Ownership and Lifecycle

Tests must verify both functional outcomes and resource release.

Key test cases:

| Case | What to Verify |
|---|---|
| Successful decode with ZERO_COPY | Payload is released after decoding |
| Decoder throws exception with ZERO_COPY | finally still releases Payload |
| Using PayloadDecoder.DEFAULT | Data/metadata are copies; no need to manually release original frame buffer |
| Stream emits multiple Payloads with ZERO_COPY | Each Payload is released exactly once |
| Buffer held across async boundary | Proper retain/copy and release matching ownership |
| Client cancels stream | Source stops and cleanup is invoked |
| Upload fails mid-way | Temporary resources aborted or retained per resume policy |
| Payload exceeds maxInboundPayloadSize | Reassembly rejected per configured limit |
| Slow consumer | Queue does not exceed configured limit |
| Multiple subscribers | Mutable buffers not shared with broken ownership |
| Application shutdown | Subscriptions and connections are disposed |

StepVerifier can be used to test cancellation:

~~~java
@Test
void cancellingStreamTriggersCleanup() {
    AtomicBoolean cleaned = new AtomicBoolean();

    Flux<Long> stream = Flux.interval(Duration.ofMillis(10))
        .doFinally(signal -> cleaned.set(true));

    StepVerifier.create(stream)
        .thenAwait(Duration.ofMillis(30))
        .thenCancel()
        .verify();

    assertThat(cleaned).isTrue();
}
~~~

To check reference counts in unit tests, allocate ByteBuf/Payload inside the test, record refCnt before and after running logic, and verify the buffer was released per the ownership contract. Avoid asserting exact refCnt values in production code since implementations may retain internally while sending.

## 17. Resource Design Process for Large Data

When building an upload, download, or realtime stream feature, proceed in order:

1. Identify which connections and interactions are shared and which have independent lifecycles.
2. Choose request-stream or request-channel if data must travel in chunks.
3. Set chunk sizes and overall payload limits.
4. Identify the owner of every Payload, ByteBuf, or DataBuffer.
5. Decode/copy data before releasing if objects must outlive the payload.
6. Use bounded buffers, limit concurrency, and cap prefetch.
7. Bind cleanup to complete, error, cancel, and application shutdown.
8. Define policies for resume, duplicate chunks, and temporary data.
9. Measure heap, direct memory, queue depth, connections, and subscriptions.
10. Test heavy loads, slow consumers, disconnects, and cancellations.

Good resource management starts with defining ownership and lifecycle. When payloads are processed in bounded chunks, buffers are released on time, and subscriptions are cancelled when no longer needed, a long-lived RSocket connection can serve many interactions without uncontrolled memory growth.

## Key Takeaways

- Connections, RSocket sessions, interactions, subscriptions, and Payloads have distinct lifecycles.
- Mono<RSocket> from connect(transport) opens a new connection per subscriber unless reconnect or resume is enabled; a connection manager should purposefully manage and share sessions.
- With PayloadDecoder.ZERO_COPY, Payloads/ByteBufs use retained slices; every retain needs a corresponding release.
- With ZERO_COPY, release Payloads in finally after decoding, even if the decoder fails; DEFAULT makes copies so tracking the original frame buffer is unnecessary.
- slice/duplicate share memory; copy creates an independent data region.
- Fragmentation splits one payload into frames; chunking splits data into multiple application-level messages.
- Large data should be transmitted in chunks and processed sequentially or with bounded concurrency.
- Avoid unbounded buffers, caches, replays, and queues.
- Cleanup must handle complete, error, cancel, and shutdown.
- Monitor both heap and direct memory, alongside connection, subscription, and queue depth metrics.

## References

- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [RSocket Java](https://github.com/rsocket/rsocket-java)
- [RSocket Java — Payload](https://javadoc.io/doc/io.rsocket/rsocket-core/latest/io/rsocket/Payload.html)
- [RSocket Java — RSocketConnector](https://javadoc.io/doc/io.rsocket/rsocket-core/latest/io/rsocket/core/RSocketConnector.html)
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html)
- [Netty — ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
- [Project Reactor Reference Guide](https://projectreactor.io/docs/core/release/reference/)
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html)
