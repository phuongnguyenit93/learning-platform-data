# PayloadDecoder and the Trade-off Between Copying and Zero-Copy

When RSocket Java receives a frame, the library must turn the frame's data and metadata into a **Payload** object for the application to read or process. This step can either create an independent copy of the data or create buffer slices sharing memory with the incoming frame. These two approaches are selected via **PayloadDecoder**.

By default, RSocket Java uses **PayloadDecoder.DEFAULT**: data and metadata are copied into independent memory regions, making the data lifecycle easy to manage. **PayloadDecoder.ZERO_COPY** creates retained slices on the Netty **ByteBuf**, reducing copy operations but requiring the application to track ownership and call **release()** at the right time.

Zero-copy can reduce allocations, memory bandwidth, and latency on the receive path. In exchange, reference-count management errors can cause memory leaks or access to already-freed memory. Therefore, deciding which decoder to use should be based on workload, ability to control Payload lifecycles, and actual measurements.

## 1. What Does PayloadDecoder Do?

RSocket transmits binary frames. When receiving a frame, the implementation must separate the data and metadata portions, then construct a Payload object for the handler or requester to use.

**PayloadDecoder** sits at the boundary between the received frame and the application's Payload. It determines how data/metadata are created from the ByteBuf containing the frame:

- **DEFAULT:** copies data and metadata into regions independent of the frame's ByteBuf.
- **ZERO_COPY:** creates retained slices pointing into the original ByteBuf's memory, avoiding copying data/metadata bytes during the Payload decoding step.

Understand the scope accurately: configuring PayloadDecoder controls how **inbound Payloads** are created from received frames. It does not turn on an end-to-end zero-copy mode across every application layer, nor does it guarantee that serializers, JSON decoders, TLS, transports, or downstream libraries will not make copies.

A simple path:

~~~mermaid
flowchart TD
    A[ByteBuf containing RSocket frame] --> B[PayloadDecoder]
    B --> C{Decoder mode}
    C -->|DEFAULT| D[Copy data and metadata]
    C -->|ZERO_COPY| E[Retained slice sharing memory]
    D --> F[Payload for handler]
    E --> F
    F --> G[Application reads, decodes, or processes]
    G --> H[Release per ownership]
~~~

Each side of RSocket configures the decoder for the data **it receives**. If both client and server want to use zero-copy when receiving Payloads, both sides must be configured separately.

## 2. DEFAULT: Copying to Simplify Lifecycle

With PayloadDecoder.DEFAULT, RSocket Java creates independent copies of data and metadata from the frame's ByteBuf. Once the Payload is created, it no longer depends on the lifecycle of the original received frame buffer.

The main advantage is clearer ownership:

- The application can read the Payload without keeping the original frame ByteBuf alive.
- Payload data is not invalidated simply because the inbound frame buffer is released.
- There is no need to track and manually call release() on the Payload just because the decoder is in DEFAULT mode.
- Passing data through asynchronous processing steps is easier to manage.

The cost is copying data and metadata. Under high throughput or large binary payloads, this cost can increase allocations, GC pressure, memory bandwidth, and latency.

DEFAULT is usually the sensible starting point for new applications, small payloads, moderate traffic, or pipelines with many asynchronous steps where buffer ownership is hard to control.

## 3. ZERO_COPY: Using Retained ByteBuf Slices

With PayloadDecoder.ZERO_COPY, data and metadata are represented as retained slices of the ByteBuf containing the frame. The slice shares its backing memory with the original buffer; the decoder does not need to copy every byte of each payload segment.

Benefits become noticeable when:

- Large binary payloads are processed directly on the ByteBuf.
- The application forwards data without converting to Strings or byte arrays.
- Payload receive frequency is high and allocation/copying becomes a bottleneck.
- The pipeline can clearly manage when a Payload has finished being consumed.

However, the shared memory must remain alive for as long as the slice is used. For this reason, RSocket Java creates a **retained slice**: this operation holds an extra reference to the memory. When the application finishes using the Payload, it must release the reference it owns.

If release is forgotten, the memory may not be returned to the allocator or pool even after the application no longer needs the data. If released too early, another component may access a ByteBuf with an exhausted reference count and encounter IllegalReferenceCountException.

ZERO_COPY reduces copying at the Payload creation step, but it does not eliminate all allocations. Payload objects, wrappers, DTO structures, and decoding steps can still allocate new memory.

## 4. Netty ByteBuf Reference Counting

Netty uses reference counting to manage the lifecycle of certain objects, particularly ByteBuf. Basic mechanics:

- A newly created buffer typically starts with a reference count of 1.
- **retain()** increments the reference count.
- **release()** decrements the reference count.
- When the reference count reaches 0, the memory is freed or returned to the allocator/pool for reuse.
- Accessing a buffer after its reference count reaches 0 can throw IllegalReferenceCountException.

Illustrative example:

~~~java
ByteBuf buffer = allocator.directBuffer();
buffer.writeBytes(input);

buffer.retain();  // refCnt: 2

buffer.release(); // refCnt: 1
buffer.release(); // refCnt: 0, memory is returned
~~~

Each retain creates an additional hold on the memory. Each hold must be released exactly once. If two components both need to keep the data, they must hold two valid references; one component must not release on behalf of another component's ownership.

### How Do copy, slice, and retainedSlice Differ?

| Operation | Memory Region | Reference Count | Responsibility |
|---|---|---|---|
| copy() | Allocates new memory, independent content | New buffer has its own lifecycle | Release the copy when done |
| slice() | Shares memory with original buffer | Does not increment reference count | Use only while original buffer is guaranteed alive |
| retainedSlice() | Shares memory with original buffer | Increments reference count | Release slice after use |
| retain() | Does not copy content | Increments reference count of the same buffer | Release the additional reference |

This distinction is critical. A plain slice does not keep the memory alive past the original buffer. If a slice must be passed to another component or used after the current owner finishes, a validly retained reference must exist, such as via retainedSlice() or retain().

Example:

~~~java
ByteBuf source = allocator.directBuffer();
source.writeBytes(input);

ByteBuf independent = source.copy();
ByteBuf shared = source.retainedSlice();

try {
    process(independent);
    process(shared);
} finally {
    independent.release();
    shared.release();
    source.release();
}
~~~

The copy has independent data. The slice shares content with source but has retained an additional reference. This example only illustrates buffer lifecycles; in real code, clearly determine which component receives ownership of each reference.

The example assumes process() reads the buffer synchronously within the call. If process() returns a publisher and reads the buffer later, keep the reference alive until the publisher finishes, as shown in the asynchronous processing example later.

## 5. Differences Between PayloadDecoder.DEFAULT and ZERO_COPY

| Criterion | DEFAULT | ZERO_COPY |
|---|---|---|
| Data/metadata | Independent copy | Retained slice of ByteBuf |
| Byte copy during Payload creation | Yes | Avoids copying at this step |
| Dependence on original frame buffer | No content dependency after copy | Shares backing memory |
| Reference-count tracking | No manual management needed solely due to decoder | Must release Payload upon completion |
| Lifecycle complexity | Low | Higher |
| Risk of forgetting release | Low at decoder step | Can cause leaks |
| Risk of premature release | Lower | Can cause buffer access errors |
| Suitable use cases | Small payloads, typical DTO handling | Large payloads, binary data, pipelines with strict ownership control |

Neither mode is universally faster in all scenarios. For small payloads, the cost of retain/release and lifecycle management may render zero-copy gains negligible. For large payloads and high throughput, avoiding copies can yield clearer improvements.

## 6. Configuring PayloadDecoder in RSocket Java

At the RSocket core layer, decoder configuration is performed on RSocketServer and RSocketConnector.

### Server Configuration

~~~java
RSocketServer server = RSocketServer
    .create(acceptor)
    .payloadDecoder(PayloadDecoder.ZERO_COPY);

Mono<CloseableChannel> bound =
    server.bind(TcpServerTransport.create("localhost", 7000));
~~~

### Client Configuration

~~~java
Mono<RSocket> client = RSocketConnector
    .create()
    .payloadDecoder(PayloadDecoder.ZERO_COPY)
    .connect(TcpClientTransport.create("localhost", 7000));
~~~

To use the default, omit the payloadDecoder() call or configure it explicitly:

~~~java
RSocketConnector connector = RSocketConnector
    .create()
    .payloadDecoder(PayloadDecoder.DEFAULT);
~~~

The decoder is configured independently per endpoint because it applies to Payloads received by that endpoint. For example, a client setting ZERO_COPY will manage Payloads received from the server; this configuration does not change how the server decodes Payloads received from the client.

API names and transport bootstrap styles may vary across RSocket Java versions. Verify against the Javadoc for your exact version. When running via Spring Boot auto-configuration, customizing the decoder may require configuring the underlying connector/server depending on the Spring version and how RSocket is initialized.

## 7. Reading a Payload and Releasing It on Time

When using ZERO_COPY and an RSocket-core-level handler directly receives a Payload it owns, release it after the last read. With DEFAULT, RSocket Java creates independent copies and the decoder documentation notes that the application does not need to manually track/release purely due to this decoder mode.

Example converting data into an independent String before calling an async service:

~~~java
// Example for ZERO_COPY in a handler that directly owns the Payload.
Mono<Order> handle(Payload payload) {
    final String orderId;

    try {
        orderId = payload.getDataUtf8();
    } finally {
        payload.release();
    }

    // String is independent of the Payload's ByteBuf.
    return orderService.find(orderId);
}
~~~

getDataUtf8() creates a String for application use. Once the String has been created, the service no longer needs to hold the Payload or underlying ByteBuf. Therefore, the Payload can be released before starting asynchronous processing.

For a stream of Payloads in ZERO_COPY mode, each element must be released after reading:

~~~java
Flux<String> values = socket
    .requestStream(requestPayload)
    .map(payload -> {
        try {
            return payload.getDataUtf8();
        } finally {
            payload.release();
        }
    });
~~~

If release is omitted in ZERO_COPY, each element may hold onto pooled memory. The longer the stream, the greater the amount of retained memory.

The examples above apply to low-level code where the application owns received Payloads. If a Spring handler receives decoded DTOs via @MessageMapping, the framework manages payload conversion; do not call release() on DTOs or free buffers the application does not own.

## 8. When ByteBuf Must Be Held Across Asynchronous Processing

Sometimes a downstream service needs to read the ByteBuf directly after the handler has returned a publisher. In that case, retain an extra reference before the initial ownership ends and release the extra reference when the publisher completes, errors, or is cancelled.

The example below assumes ZERO_COPY, where the handler owns the inbound Payload and uses Mono.using to tie the extra reference's lifecycle to the publisher:

~~~java
Mono<Result> process(Payload payload) {
    return Mono.using(
        () -> {
            ByteBuf data = payload.sliceData().retain();
            payload.release();
            return data;
        },
        data -> downstreamService.process(data),
        ByteBuf::release
    );
}
~~~

Here:

1. When a subscriber subscribes, the code creates a slice and retains it to keep memory alive for the downstream task.
2. The original Payload's reference is released after retaining a reference for the slice.
3. downstreamService processes the ByteBuf while the publisher is active.
4. When the publisher completes, errors, or is cancelled, Mono.using's cleanup releases the ByteBuf reference.

The example assumes the handler owns the inbound Payload and downstreamService only uses the ByteBuf while the publisher is subscribed. If downstream holds the ByteBuf longer than the publisher or hands it to another task, transfer or retain an extra reference for that task and release it at the final point of use.

Do not return a ByteBuf outward and immediately release it in finally if the receiver still needs to read the data. Nor should you retain repeatedly without recording where each reference is released.

## 9. Common Lifecycle Mistakes

### Forgetting to release

The application reads data and then stores the Payload in a cache or drops it after processing. With ZERO_COPY, the reference count never reaches 0 and pooled memory remains held.

**How to avoid:** release at the final point of consumption; use try/finally for synchronous operations or doFinally/using for asynchronous publishers.

### Releasing too early

A handler releases the Payload and then passes a ByteBuf slice into another publisher. The publisher reads data after the buffer has been returned to the pool.

**How to avoid:** retain a reference before handoff, or copy data to independent memory if usage lifetime cannot be controlled.

### Double release

Two layers both believe they own a reference and both release it. The reference count may drop below 0 or subsequent operations encounter IllegalReferenceCountException.

**How to avoid:** document ownership clearly when passing Payload/ByteBuf across methods; each reference has only one responsible release site.

### Holding a small slice that pins a large buffer

A small slice can still retain a reference to a much larger backing memory region. If the application caches the slice long-term, the backing memory may not be reclaimed even though the needed data is tiny.

**How to avoid:** if a small portion must be kept long-term, consider copying that portion into independent memory and releasing the original slice.

### Dropping items without cleanup

A pipeline can drop, filter, or cancel Payload items before the final processing code is invoked. If those Payloads are reference-counted, ensure dropped items are also released. When using operators with discard support, consider corresponding cleanup hooks and test cancellation/discard paths.

### Passing Payload to another thread without retaining

One thread receives a Payload, submits it to an executor, and returns ownership or finishes processing before the other thread finishes reading. The buffer may be released before the new task uses it.

**How to avoid:** retain when passing usage to another asynchronous task, specify who releases, and release in the final task's finally block.

## 10. Zero-Copy Does Not Mean Zero Allocations

Even when PayloadDecoder.ZERO_COPY avoids copying bytes of data and metadata, the application can still produce many allocations:

- JSON decoders create Strings, numbers, collections, and DTOs.
- Calling getDataUtf8() creates a String from bytes.
- DTO mapping can create new object graphs.
- Compression/decompression, encryption, decryption, or format conversion can create other buffers.
- Reactive operators, queues, and schedulers still allocate management objects.

For instance, if the application always does:

~~~java
String json = payload.getDataUtf8();
OrderRequest request = objectMapper.readValue(json, OrderRequest.class);
~~~

then converting ByteBuf to String and deserializing JSON still creates new data/objects. ZERO_COPY only avoids certain copies at the frame-to-Payload boundary; it does not eliminate the cost of subsequent conversion steps.

To benefit from zero-copy, examine the entire data path. If the application must immediately turn the payload into a String, the benefit may be smaller than processing ByteBuf directly or forwarding payloads without re-decoding.

## 11. Choosing a Mode by Workload Type

| Workload | Initial Choice | Rationale |
|---|---|---|
| Small JSON, typical request-response | DEFAULT | Simple, low lifecycle risk |
| Dashboards with small DTOs and many routes | DEFAULT, measure first | Optimizing ownership usually matters more than a few small copies |
| Large binary transfers | Benchmark ZERO_COPY | Can avoid copying a substantial volume of bytes |
| Payload-forwarding proxy | Benchmark ZERO_COPY | Can keep data in buffer form instead of converting to objects |
| Pipelines with many queues and async handoffs | DEFAULT if ownership is not strictly controlled | Easier to avoid leaks when payloads are retained long |
| Direct ByteBuf processing, clear ownership | ZERO_COPY | Can reduce allocations and memory bandwidth |

A practical workflow:

1. Start with DEFAULT.
2. Measure throughput, p95/p99 latency, allocation rate, GC, and direct memory.
3. Determine whether copying data/metadata is genuinely a bottleneck.
4. Test ZERO_COPY in a representative load environment.
5. Check reference counts, cancellation, error, and discard paths.
6. Compare before/after results and retain the new configuration only when measured gains are significant enough.

Do not choose zero-copy just because the name sounds faster. A pipeline may run faster in a microbenchmark yet suffer memory leaks under long-lived streams or mid-stream consumer cancellation.

## 12. Observing Memory Leaks and Testing

When using ZERO_COPY, monitor both heap and off-heap/direct memory. The heap may stay flat while pooled ByteBufs remain held because reference counts never return to 0.

Signals to watch:

- Direct memory and number of buffers held by the allocator.
- Counts of Payloads received, processed, and released.
- Allocation rate and GC pause times.
- Count of IllegalReferenceCountException.
- Number of cancelled streams and discarded items.
- Payload processing latency and data/metadata sizes.
- Memory growth over time when running long-lived streams.

### Testing Success and Error Handling

A test for code converting a Payload to String should verify the Payload is released whether reading succeeds or throws an error. Use ByteBufPayload or a test Payload suitable for your RSocket Java version and verify the reference count afterward.

### Testing Cancellation

Create a publisher holding a zero-copy Payload, then cancel the subscription mid-way. Verify cleanup executes and the buffer has no leftover references.

### Enabling Leak Detection in Test Environments

Netty provides ResourceLeakDetector to detect cases where reference-counted objects are not released. Detection levels can be raised in test or staging; higher levels incur overhead, so do not leave the heaviest mode enabled indiscriminately in production.

The leak detector helps locate traces but does not replace clear ownership conventions. Test success, error, timeout, cancellation, and discard paths, as leaks frequently appear in less-exercised branches.

## 13. Notes for Spring Boot Integration

In Spring Messaging, handlers typically receive DTOs or types decoded by message converters. Applications do not directly manipulate Payload/ByteBuf in most standard routes; therefore, there is no need to manually release DTOs after processing.

PayloadDecoder belongs to the RSocket core layer. To configure ZERO_COPY in a Spring Boot application, identify the Spring Framework/Spring Boot version and how the application constructs the RSocket server/client. Decoder configuration must be applied to the respective RSocketServer or RSocketConnector. Do not assume a universal configuration property exists across all Spring Boot versions.

If using custom RSocket handlers or receiving Payload directly, verify the ownership contract of the API in use. When passing a Payload through a Reactor pipeline, clearly determine when the handler finishes using it and which component is responsible for releasing it.

## 14. Checklist Before Enabling ZERO_COPY

- Verified the exact RSocket Java version and PayloadDecoder API.
- Measured that copying data/metadata is a significant cost.
- Understood that PayloadDecoder only affects how inbound Payloads are created.
- Clearly defined who owns every Payload and ByteBuf.
- Every retain has a corresponding release.
- No non-retained slices are used past the original buffer's lifetime.
- Payloads are released on success, error, and cancellation.
- Items discarded or dropped from queues are also cleaned up.
- Small slices are not cached if they pin large buffers.
- Long-lived streams and concurrent loads have been tested.
- Direct memory is monitored and leak detection is enabled in test environments.

## 15. Conclusion

PayloadDecoder.DEFAULT copies data and metadata into independent memory, trading extra copy overhead for a simpler lifecycle. PayloadDecoder.ZERO_COPY creates retained ByteBuf slices, avoiding copies at the Payload creation step but requiring reference-count management and timely release.

Zero-copy fits when an application handles large payloads or high throughput, can maintain clear buffer ownership, and shows measured benefits. For typical DTO pipelines or complex asynchronous stages that are hard to control, DEFAULT is usually the safer place to start.

In RSocket Java, optimize based on real metrics: measure allocations, latency, and direct memory; test success/error/cancellation; and enable ZERO_COPY only when Payload lifecycles are fully managed. Eliminating a single copy is meaningless if it introduces memory leaks or access to already-freed buffers.

References:
- [RSocketConnector Javadoc – PayloadDecoder](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocketServer Javadoc – PayloadDecoder](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [Netty – Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html)
- [Netty ByteBuf API – copy, slice, and retainedSlice](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
