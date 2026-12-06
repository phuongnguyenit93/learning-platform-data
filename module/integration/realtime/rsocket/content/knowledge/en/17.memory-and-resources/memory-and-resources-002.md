# Reference Counting and Payload Ownership Across Calls

RSocket Java transmits payloads using Netty buffers. These buffers may reside off-heap and be reused through pooling. Consequently, the lifecycle of a `Payload` does not depend solely on Java's garbage collector: the application needs to understand who owns the payload, when an extra reference may be retained, and when a reference must be released.

In the `INTEGRATION_REALTIME_RSOCKET` module, proper `Payload` management is especially critical when using zero-copy, asynchronous processing, or passing data across multiple layers. An early `release()` can cause other code to read an already-freed buffer; a missing `release()` can hold native memory longer than necessary. This article traces ownership across RSocket calls and shows how to manage `retain()`/`release()` safely.

## 1. Why Does Payload Need Reference Counting?

`io.rsocket.Payload` contains the data and metadata portions of an RSocket message. In RSocket Java, payloads are typically built on Netty's reference-counted buffers. `Payload` provides operations such as:

- `refCnt()` reads the current reference count.
- `retain()` increments the reference count by one.
- `retain(n)` increments the reference count by `n`.
- `release()` decrements the reference count by one.
- `release(n)` decrements the reference count by `n`.
- `touch(hint)` records additional hints to help detect leaked buffers.

A newly created payload usually starts with one reference. When the count reaches `0`, the backing buffer resources can be freed or returned to the allocator for reuse.

```text
Create Payload
  refCnt = 1
      |
      | retain()
      v
  refCnt = 2
      |
      | release()  (first owner finishes)
      v
  refCnt = 1
      |
      | release()  (second owner finishes)
      v
  refCnt = 0  ---> release resources
```

Reference counting is useful when buffers are passed through multiple layers without copying data. The garbage collector does not automatically know when a pooled/direct buffer can be returned to the allocator; `release()` provides an explicit lifecycle signal.

## 2. Retain and Release Rules

Tie each reference to a specific owner. The owner must ensure its reference is released exactly once when the payload is no longer used.

| Operation | refCnt Change | Responsibility |
|---|---:|---|
| Create a new payload | Usually starts at `1` | Creator owns the initial reference. |
| `retain()` | `+1` | Caller assumes an additional release responsibility. |
| `release()` | `-1` | Owner finishes using its reference. |
| Transfer ownership | Does not necessarily change refCnt | Receiver assumes responsibility; sender does not continue accessing or releasing the transferred reference. |
| Copy data | Creates an independent memory region | Copy creator manages the new memory lifecycle. |

For example, a payload has `refCnt = 1`. If a layer calls `retain()`, the count becomes `2`. Two owners must release their two respective references. If released only once, the buffer still holds one reference and is not freed. If released three times, the final release exceeds the remaining reference count and can cause `IllegalReferenceCountException`.

`refCnt()` is useful for debugging and writing tests, but it should not be used as a synchronization mechanism or to decide whether another thread still has access. Calling `retain()`/`release()` also does not make the entire `Payload` object thread-safe for concurrent reads/writes. Specifically, `DefaultPayload` in RSocket Java 1.1.5 is documented as not thread-safe.

## 3. PayloadDecoder Determines How Inbound Payloads Are Managed

This is the most important point when working with RSocket Java. Both `RSocketConnector` on the client side and `RSocketServer` on the server side allow configuring `PayloadDecoder` to construct `Payload` instances from inbound frames.

| Decoder | How Payload Is Created | Must Application Release Inbound Payload? |
|---|---|---|
| `PayloadDecoder.DEFAULT` | Data and metadata are copied independently from the frame buffer. | No need to track/release inbound payloads under the default decoder contract. |
| `PayloadDecoder.ZERO_COPY` | Data and metadata are retained slices of the original frame buffer. | Yes. The application must release the payload when finished using it. |

The default decoder favors simplicity. Zero-copy avoids data copying and can reduce allocations/latency, but buffer lifecycle responsibility shifts to application code. Do not enable zero-copy merely for the sake of optimization; establish clear ownership conventions and leak tests first.

Example enabling zero-copy on the client:

```java
RSocketConnector connector = RSocketConnector.create()
    .payloadDecoder(PayloadDecoder.ZERO_COPY);

Mono<RSocket> socket = connector.connect(transport);
```

Example enabling zero-copy on the server:

```java
RSocketServer server = RSocketServer.create(socketAcceptor)
    .payloadDecoder(PayloadDecoder.ZERO_COPY);

Mono<CloseableChannel> bound = server.bind(transport);
```

Both sides configure their decoder independently. Enabling zero-copy on the client does not automatically enable zero-copy on the server. If only one side uses zero-copy, code on that side must manage its inbound payloads according to the corresponding rules.

## 4. Ownership Across RSocket Boundaries

With low-level RSocket APIs, distinguish between payloads the application sends and payloads the application receives:

| Location | Role of Payload | How to Manage |
|---|---|---|
| Client passing request into `requestResponse`, `fireAndForget`, `requestStream`, or `requestChannel` | Outbound request payload | Treat the RSocket call as the handoff point transferring the payload to the outbound implementation; do not continue modifying, reading, or releasing the same reference after transfer. |
| Server receiving `Payload` in responder method | Inbound request payload | With `ZERO_COPY`, handler releases after processing or transferring ownership; with `DEFAULT`, the decoder already made a copy and does not require manual release. |
| Server returning `Payload` in response publisher | Outbound response payload | When returning the payload to the RSocket runtime, transfer ownership to the sending layer; do not release further after returning. |
| Client receiving `Payload` from `Mono<Payload>` or `Flux<Payload>` | Inbound response payload | With `ZERO_COPY`, subscriber releases each payload after processing; with `DEFAULT`, manual release is not required. |
| Spring converting payload to DTO via codec | Decoded data at application layer | Let Spring manage internal buffers; do not call `release()` on normal DTOs. |

Ownership transfer rules in low-level APIs must be applied consistently with the RSocket Java version in use. Do not keep an outbound reference for use after calling RSocket; if the data is needed in multiple places, create a copy or `retain()` before transferring one reference.

## 5. Client Receiving Responses: Release After Reading

When a client uses low-level APIs with `PayloadDecoder.ZERO_COPY` enabled, each received response payload must be released after extracting its data.

```java
Mono<String> reply = socket
    .requestResponse(DefaultPayload.create("ping"))
    .map(response -> {
        try {
            return response.getDataUtf8();
        } finally {
            response.release();
        }
    });
```

`getDataUtf8()` produces a `String` independent of the payload buffer, so the string can be returned out of the callback and the payload released. If code only extracts a `ByteBuf` or `ByteBuffer` view from the payload, check the following section on views and buffer lifetimes.

With Request-Stream, each element must be released:

```java
Flux<String> messages = socket
    .requestStream(DefaultPayload.create("watch"))
    .map(payload -> {
        try {
            return payload.getDataUtf8();
        } finally {
            payload.release();
        }
    });
```

The snippet above illustrates the case where the inbound decoder is `ZERO_COPY`. Each payload in the `Flux` has its own lifecycle; do not release only the last item or wait until the entire stream ends to release all payloads once they have already been processed.

If the same payload must be used by multiple asynchronous consumers, create separate ownership for each consumer via `retain()` or copy the data. Do not emit the same `Payload` instance to multiple places and let multiple places release the same reference.

## 6. Server Receiving Requests and Returning Responses

With the raw responder API, when using `ZERO_COPY`, the handler receives an inbound `Payload` and must release it after reading. A newly created response payload is transferred to the RSocket runtime when emitted by the publisher.

```java
@Override
public Mono<Payload> requestResponse(Payload request) {
    return Mono.fromSupplier(request::getDataUtf8)
        .map(text -> DefaultPayload.create("echo: " + text))
        .doFinally(signal -> request.release());
}
```

`doFinally` runs when the publisher terminates with complete, error, or cancel, so the request is released even when processing fails or the requester cancels. This example assumes the server uses `PayloadDecoder.ZERO_COPY`. With `PayloadDecoder.DEFAULT`, releasing the inbound request is not required.

The response `DefaultPayload` is returned from the handler. Do not add `doFinally(response::release)` on the server side after emitting the response, because ownership of the outbound response has already been transferred to the RSocket runtime to encode and send the frame.

With Fire-and-Forget, the handler must also keep the inbound payload alive long enough to process it:

```java
@Override
public Mono<Void> fireAndForget(Payload request) {
    return Mono.fromRunnable(() -> telemetryService.accept(
            request.getDataUtf8()
        ))
        .doFinally(signal -> request.release());
}
```

In this example, the service receives a `String` copied out of the payload. If the service needs to keep the `Payload` intact for asynchronous processing, retain ownership via `retain()` or transfer ownership to the publisher/service under a clear contract.

## 7. Request-Channel: Each Payload Has Its Own Lifecycle

Request-Channel receives a payload publisher from the requester and returns a payload publisher back. When the server enables zero-copy, each inbound payload emitted from the input publisher must be released after decoding. Each new response payload is transferred to the RSocket runtime.

```java
@Override
public Flux<Payload> requestChannel(Publisher<Payload> inbound) {
    Flux<ClientCommand> commands = Flux.from(inbound)
        .map(payload -> {
            try {
                return decodeCommand(payload.getDataUtf8());
            } finally {
                payload.release();
            }
        });

    return commands
        .concatMap(command -> deviceService.apply(command))
        .map(state -> DefaultPayload.create(encodeState(state)));
}
```

This example assumes the inbound decoder is `ZERO_COPY`. `map` converts the data into an independent `ClientCommand` and releases the payload right after decoding. `concatMap` preserves command processing order; resulting payloads are newly created and transferred to the RSocket runtime. If `decodeCommand` returns an object that still directly references the payload's `ByteBuf`, it cannot be released here immediately; copy the data or hold a retained reference until the object is no longer used.

On the client side, the request publisher should create a new payload for each command:

```java
Flux<Payload> outbound = commandSource.commands()
    .map(command -> DefaultPayload.create(encodeCommand(command)));

Flux<String> updates = socket.requestChannel(outbound)
    .map(payload -> {
        try {
            return payload.getDataUtf8();
        } finally {
            payload.release(); // inbound ZERO_COPY response
        }
    });
```

Do not reuse the same `Payload` across multiple emissions. Once a payload has been emitted to RSocket, consider that reference transferred to the implementation. If you need to replay the same data to another subscriber, create a new payload from copied data or keep a separate reference using `retain()` aligned with the lifecycle.

### 7.1. Payloads Dropped from Queues on Cancellation or Overflow

Some Reactor operators may prefetch, buffer, or drop items when downstream cancels, on error, or when an overflow policy applies. With inbound `ZERO_COPY`, payloads already placed in a queue that have not yet passed through the processing `map` must also be released if discarded.

You can register a discard hook downstream of operators that may retain/drop items:

```java
Flux<Payload> queued = Flux.from(inbound)
    .publishOn(Schedulers.parallel(), 32)
    .doOnDiscard(Payload.class, Payload::release);

Flux<ClientCommand> commands = queued.map(payload -> {
    try {
        return decodeCommand(payload.getDataUtf8());
    } finally {
        payload.release();
    }
});
```

`map` releases payloads that are processed; `doOnDiscard` handles items discarded by upstream operators before reaching `map`. Only install a discard hook when the pipeline has operators supporting discard and the payload still belongs to the pipeline's ownership at the moment of discard. Do not add duplicate hooks that cause the same payload to be released twice. Check the discard semantics of each Reactor operator you use.

## 8. ByteBuf and ByteBuffer Extracted from Payload

`Payload` can expose data/metadata as a `ByteBuf` or `ByteBuffer`. These values may be views over memory managed by the payload, not necessarily independent copies.

| API | Characteristics | Ownership Notes |
|---|---|---|
| `getDataUtf8()` / `getMetadataUtf8()` | Converts content to `String`. | Independent String; can be used after the payload is released. |
| `getData()` / `getMetadata()` | Returns a `ByteBuffer` view. | Not a copy by default; only use while the payload is alive, or copy if needed longer. |
| `data()` / `metadata()` | Returns the backing `ByteBuf` for data/metadata when available. | Javadoc recommends using `sliceData()`/`sliceMetadata()`; do not mutate original content arbitrarily. |
| `sliceData()` / `sliceMetadata()` | Returns a slice over payload data. | The slice shares memory/ref count; does not automatically create independent ownership. |
| `copy()` on `ByteBuf` | Creates an independent memory region. | The copy creator manages and releases the new buffer if it is reference-counted. |
| `retainedSlice()` | Creates a slice and increments the reference count of the shared memory. | Must release the retained slice separately after use. |

For example, if bytes need to be passed to another layer without coupling that layer to the `Payload` lifecycle, copy them into a `byte[]`:

```java
byte[] detached;
try {
    detached = ByteBufUtil.getBytes(payload.sliceData());
} finally {
    payload.release();
}

return asyncStorage.write(detached);
```

If you want to keep a `ByteBuf` slice past the point when the original payload is released, a retained slice is required:

```java
ByteBuf retainedData = payload.sliceData().retainedSlice();
payload.release();

return asyncStorage.write(retainedData)
    .doFinally(signal -> retainedData.release());
```

In the second example, the retained slice keeps the memory alive after the original payload is released. When the asynchronous operation completes, the slice must be released. If the `asyncStorage.write` API takes ownership of the buffer, adjust the convention so only one side releases; never let both caller and callee release the same reference.

## 9. Retaining When Crossing an Asynchronous Boundary

Suppose a callback receives a payload, but the actual work runs later on another scheduler. If the current callback will release the payload upon returning, the background task needs its own separate reference before the callback returns.

```java
Mono<Result> processAsync(Payload payload) {
    Payload asyncReference = payload.retain();

    return Mono.fromCallable(() -> parseAndProcess(asyncReference))
        .subscribeOn(Schedulers.boundedElastic())
        .doFinally(signal -> asyncReference.release());
}
```

`retain()` creates an additional reference for the asynchronous publisher. The publisher releases its reference on complete, error, or cancel. The original owner remains responsible for releasing the initial reference per its contract. Do not use `retain()` merely to defer release without defining who will release the added reference.

If only small values such as an ID, timestamp, or string are needed, extract/copy those values before switching schedulers. Copying data is often easier to manage than keeping a native buffer alive for a long time.

## 10. Spring RSocket and Codec-Managed Ownership

In Spring applications, `RSocketRequester` and `@MessageMapping` typically work with domain types via `RSocketStrategies` and codecs. For example:

```java
@MessageMapping("orders.status")
public Mono<OrderStatus> status(OrderQuery query) {
    return orderService.findStatus(query.orderId());
}

Mono<OrderStatus> result = requester
    .route("orders.status")
    .data(new OrderQuery(orderId))
    .retrieveMono(OrderStatus.class);
```

At the DTO level such as `OrderQuery` or `OrderStatus`, the application does not call `Payload.release()` because the codec manages payloads/buffers internally and converts them into Java objects. Ownership rules for the raw `Payload` API must not be mechanically applied to DTOs, `String`s, or plain objects.

If you choose to receive/return raw `Payload`, `ByteBuf`, or `DataBuffer`, consult the contract of the specific Spring API and codec in use. Spring's `DataBuffer` can also be reference-counted when backed by Netty; when retaining or passing a DataBuffer across layers, use the corresponding retain/release APIs such as `DataBufferUtils.retain` and `DataBufferUtils.release` per the ownership contract. Do not release a buffer whose ownership has already been transferred by the framework to another component.

## 11. Common Ownership Mistakes

| Mistake | Cause | Consequence |
|---|---|---|
| Memory leak | Failing to release an inbound zero-copy payload or retained slice. | Direct memory grows, Netty reports leaks, application may exhaust native memory. |
| Double release | Two layers both think they own a reference and both release it. | `IllegalReferenceCountException` or premature buffer deallocation. |
| Use-after-release | Async task reads the payload after the previous owner already released it. | Error accessing a freed buffer, typically `IllegalReferenceCountException`. |
| Retain without release | Incrementing refCnt without a corresponding cleanup. | Buffer stays alive even with no remaining consumers. |
| Release before publisher finishes | Releasing payload immediately after constructing an async publisher. | Task reading the payload fails because backing memory has been returned. |
| Reusing one Payload across multiple sends | One instance is emitted multiple times or released by multiple subscribers. | Race condition, double release, or invalid data. |
| Releasing every Payload regardless of decoder | Applying zero-copy rules to the default decoder and high-level codec layer. | Violates the ownership contract of the implementation/framework. |

A helpful rule: at each boundary, explicitly document one of three states—**retains ownership**, **borrows for bounded-duration read**, or **transfers ownership**. If concurrent sharing is needed, create an additional reference or a copy and assign clear release responsibility for each part.

## 12. Testing and Memory Leak Detection

Tests should cover both success and error paths:

1. Create a payload, inspect initial `refCnt()`, and verify the final release brings the count to `0`.
2. With zero-copy, receive a response and verify each payload is released after decoding.
3. Have a handler throw an exception; verify `doFinally`/cleanup still releases the inbound payload.
4. Cancel a Request-Stream or Request-Channel mid-flight; verify received payloads are released and retained references are cleaned up.
5. Hold a retained slice across an asynchronous task; verify the slice is readable before cleanup and released after cleanup.
6. Test multiple consumers; verify each consumer has its own ownership or receives a copy.
7. Run load tests with Netty leak detection to catch unreleased buffers.

Detailed leak detection can be enabled in test environments:

```text
-Dio.netty.leakDetection.level=advanced
```

When deeper tracing is needed, try `paranoid` in a short test, as this level carries higher overhead. `touch("route=telemetry.live")` can add hints to leak reports. Avoid leaving the heaviest mode enabled continuously in production without evaluating overhead.

Simple test example for a test-created payload:

```java
Payload payload = DefaultPayload.create("hello");
assertThat(payload.refCnt()).isEqualTo(1);

payload.release();

assertThat(payload.refCnt()).isZero();
```

This test verifies the lifecycle of a single payload; it does not replace integration tests over an RSocket transport, where the decoder, fragmentation, cancellation, and asynchronous publishers all participate in buffer management.

## 13. Checklist Before Enabling ZERO_COPY

- Explicitly identify which decoder is enabled on the client and server.
- Document who releases inbound payloads in each handler.
- With `Flux<Payload>`, release each item after processing.
- With outbound payloads, transfer ownership exactly once and never reuse the same instance.
- If needed after a callback, choose `retain()` or copy the data.
- Every complete, error, and cancel branch has cleanup.
- Do not hold `ByteBuf`/`ByteBuffer` views after the original payload is released, unless retained or copied.
- Enable Netty leak detection in tests and monitor direct memory under load.
- With Spring codecs, distinguish decoded objects from raw `Payload`/`DataBuffer`.

## 14. Conclusion

`Payload` has a lifecycle tied to the reference count of its underlying buffer. `retain()` creates an additional ownership; each ownership must be released exactly once. In RSocket Java, the default decoder copies inbound data and does not require manual application release, whereas `PayloadDecoder.ZERO_COPY` uses retained slices so the application must release the payload once finished. Define ownership at every call, transfer ownership explicitly when sending/receiving, copy or retain when crossing asynchronous boundaries, and test both errors and cancellation to prevent leaks and double releases.

References:

- [RSocket Java 1.1.5 — RSocketConnector and PayloadDecoder](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java 1.1.5 — RSocketServer and PayloadDecoder](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java 1.1.5 — DefaultPayload](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/util/DefaultPayload.html)
- [RSocket Java — README and Zero Copy Guide](https://github.com/rsocket/rsocket-java)
- [Netty — ReferenceCounted API](https://netty.io/4.1/api/io/netty/util/ReferenceCounted.html)
