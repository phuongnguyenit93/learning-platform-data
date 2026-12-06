# Rules for retain, release, and When a Payload Can No Longer Be Accessed

In RSocket Java, `Payload` is typically built on Netty `ByteBuf` instances. These buffers use **reference counting** to manage memory, especially direct/off-heap memory. Therefore, the lifecycle of a payload does not depend solely on the garbage collector: the application must understand who owns a reference, when to `retain()`, when to `release()`, and when the data is no longer safe to access.

The most important rule is to release exactly the reference you own. A payload handed to the RSocket runtime for sending is managed by the runtime according to the API contract; a payload delivered to responder or subscriber code for processing must be released when finished. If data must be kept longer than the current lifecycle, copy the data into an independent type or retain an extra reference and release that reference at the proper termination point.

## 1. Why Does Payload Need retain/release?

RSocket is designed for asynchronous, high-throughput communication. Netty can reuse direct memory regions to avoid continuous allocation and copying. Consequently, a `ByteBuf` is not necessarily reclaimed when a Java variable loses its reference.

A `Payload` can contain data and metadata regions. These regions typically share the reference-counting mechanism of the underlying buffer. When the reference count reaches `0`, the buffer is freed or returned to the pool; any subsequent read/write operations on a freed buffer are invalid.

| Mechanism | Effect |
|---|---|
| `refCnt()` | Inspects the current reference count of a reference-counted object. |
| `retain()` | Increments the reference count to keep the resource alive longer or create another ownership. |
| `release()` | Decrements the reference count; when it reaches `0`, the resource is freed. |
| `touch()` | Records a hint for leak-detection tools, useful when tracing where the resource was used. |

Simple example:

```java
Payload payload = DefaultPayload.create("hello");

int count = payload.refCnt();       // usually starts at 1
payload.retain();                   // increment by one reference

payload.release();                  // decrement to 1
payload.release();                  // decrement to 0, resource is released
```

This example illustrates reference counting mechanics. In application code, do not call `retain()` or `release()` by guesswork; every increment must have a designated owner responsible for the corresponding decrement.

## 2. Ownership Rules: Who Must Release?

Ownership is the deciding factor when calling APIs. At the `RSocket` layer, a payload can be passed into the runtime for sending, delivered to a responder implementation for processing, or returned to a subscriber. Each handoff point carries its own responsibility.

| Scenario | Who Owns the Payload After the Handoff Point? | Required Action |
|---|---|---|
| Application passes a request `Payload` into `socket.fireAndForget(...)`, `requestResponse(...)`, or `requestStream(...)`. | RSocket runtime takes ownership to send the request. | Do not manually release or access the payload after handoff. |
| Application emits each `Payload` from the input publisher of `requestChannel(...)`. | RSocket runtime takes ownership of each emitted payload. | Create the payload at emission time; do not release again after the runtime receives it. |
| Custom responder receives request payload in an `RSocket` method. | Responder code owns the delivered inbound payload for processing. | Release after reading/decoding; if async use is needed, retain a reference or copy the data. |
| Responder returns `Payload` in a response `Mono` or `Flux`. | RSocket runtime takes ownership to send the response. | Do not release the response payload after returning it to the runtime. |
| Client receives `Payload` from `Mono<Payload>` or `Flux<Payload>`. | Subscriber/caller owns the emitted payload. | Release after decoding; if passing to another component, transfer ownership explicitly. |
| Responder receives each payload from a request-channel input publisher. | Channel processing code owns the received payload. | Release each item after decoding or processing finishes. |

The rules above describe the ownership boundaries of the low-level RSocket API. When using Spring `RSocketRequester` and message codecs, the framework may decode and manage payloads internally; follow the contract of the abstraction you are using and avoid manually releasing a buffer the framework still owns.

## 3. Outbound Requests: Transferring Ownership to RSocket

When invoking an interaction method, the input payload is handed to the RSocket runtime to encode and send. The caller must not keep and read or release the payload as if it still owned it.

```java
Mono<Quote> findQuote(RSocket socket, String symbol) {
    return Mono.defer(() -> {
        Payload request = DefaultPayload.create(symbol);

        // On calling the API, ownership of request is transferred to RSocket.
        return socket.requestResponse(request)
            .map(response -> {
                try {
                    return decodeQuote(response.data());
                } finally {
                    response.release();
                }
            });
    });
}
```

`Mono.defer(...)` creates the payload upon subscription. If a `Payload` is created at pipeline assembly time and the publisher is never subscribed to, the payload may never be handed to the runtime and remain unreleased. Creating the payload inside `defer` ties creation and handoff to execution.

After calling `socket.requestResponse(request)`, do not do the following:

```java
Payload request = DefaultPayload.create("ACME");
Mono<Payload> response = socket.requestResponse(request);

request.release(); // Wrong: the runtime may still be using the payload for sending.
```

Releasing early can cause the runtime to read an already-freed buffer, leading to `IllegalReferenceCountException`, send failures, or corrupted data.

With `requestStream`, the same principle applies to the single request payload. With `requestChannel`, each payload emitted from the input publisher transfers ownership to the runtime when emitted; avoid pre-allocating a large list of payloads at assembly time when payloads can be created on demand.

## 4. Inbound Requests: Releasing Payloads in the Responder

When implementing a responder directly via `RSocket`, methods receive an inbound `Payload`. Responder code must release the payload after reading or copying the needed data.

```java
@Override
public Mono<Payload> requestResponse(Payload request) {
    QuoteQuery query;
    try {
        query = decodeQuery(request.data());
    } finally {
        request.release();
    }

    return quoteService.find(query)
        .map(quote -> DefaultPayload.create(encodeQuote(quote)));
}
```

In this example, `decodeQuery(...)` creates an independent Java object before the payload is released. The service only holds `QuoteQuery`, not the `ByteBuf` inside the payload. The response payload is newly created and returned to the runtime; the responder does not release that response payload.

When handling request-stream, release the request payload once enough information has been extracted to build the stream:

```java
@Override
public Flux<Payload> requestStream(Payload request) {
    QuoteQuery query;
    try {
        query = decodeQuery(request.data());
    } finally {
        request.release();
    }

    return quoteService.stream(query)
        .map(quote -> DefaultPayload.create(encodeQuote(quote)));
}
```

There is no need to retain the request payload for the entire duration of the stream if the service already has an independent `QuoteQuery`. This frees the buffer early, especially for long-lived streams or high subscriber concurrency.

## 5. Inbound Responses: Releasing Each Received Payload

On the requester side, `requestResponse` returns `Mono<Payload>` and `requestStream` returns `Flux<Payload>`. When a subscriber receives a payload, the subscriber must release it after decoding.

```java
Flux<Quote> quotes = socket
    .requestStream(DefaultPayload.create("ACME"))
    .map(payload -> {
        try {
            return decodeQuote(payload.data());
        } finally {
            payload.release();
        }
    });
```

`finally` guarantees the payload is released even if the decoder throws an exception. After `map`, downstream only receives `Quote`, an independent object that no longer depends on the payload's lifecycle.

With request-response, the same rule applies to the single item:

```java
Mono<Quote> quote = socket
    .requestResponse(DefaultPayload.create("ACME"))
    .map(payload -> {
        try {
            return decodeQuote(payload.data());
        } finally {
            payload.release();
        }
    });
```

Do not simply call `release()` in `doOnNext` and assume all cases are covered. If a decoder throws an error before the hook or a payload is dropped by an operator, an appropriate cleanup strategy is needed for both error and discard paths.

## 6. Payloads in Request-Channel

`requestChannel(Publisher<Payload>)` has two ownership boundaries:

- Payloads emitted by the requester are transferred to the RSocket runtime.
- Payloads emitted by the responder are received by the requester's subscriber and must be released after use.

On the responder side, each payload received from the channel's input publisher must also be released after decoding:

```java
@Override
public Flux<Payload> requestChannel(Publisher<Payload> inbound) {
    Flux<Command> commands = Flux.from(inbound)
        .map(payload -> {
            try {
                return decodeCommand(payload.data());
            } finally {
                payload.release();
            }
        });

    return commandService.handle(commands)
        .map(update -> DefaultPayload.create(encodeUpdate(update)));
}
```

Each element is released immediately after being converted into a `Command`. Response payloads are created separately and transfer ownership to the runtime. If the channel is cancelled, received payloads must be handled properly; for payloads still in queues or discarded by operators, add appropriate cleanup hooks.

On the requester side, payloads can be created per command:

```java
Flux<Payload> outbound = commands
    .map(command -> DefaultPayload.create(encodeCommand(command)));

Flux<Payload> inbound = socket.requestChannel(outbound);
```

Each outbound payload is created when `map` emits an item and transferred to RSocket. Inbound payloads received by the subscriber must be decoded and released similarly to `requestStream`.

## 7. When Can a Payload No Longer Be Accessed?

A payload is no longer valid to access once the reference count of its underlying resource reaches `0`. This can happen after a final `release()` or after the owning component finishes sending and releases it.

Common symptoms:

- Calling `payload.data()` or reading the `ByteBuf` after the payload has been released.
- Accessing a retained slice after that slice itself has been released.
- Using a payload in an asynchronous callback that runs after the original processing scope has ended.
- Storing a payload in a field/cache while the original owning component has already released it.

Netty typically throws `IllegalReferenceCountException` when accessing a freed buffer. However, not all lifecycle bugs manifest immediately; reused memory or bugs that only appear under concurrent load can make debugging harder.

```java
Payload payload = DefaultPayload.create("hello");
payload.release();

String value = payload.data().toString(StandardCharsets.UTF_8);
// Wrong: payload and its underlying ByteBuf may already have been freed.
```

Do not rely on checking `refCnt()` to keep a payload alive before reading it. Between the check and the access, another component can still release the reference. Ownership must be managed through explicit contracts, not point-in-time checks.

## 8. Do Not Hold a ByteBuf View Past the Payload's Lifetime

Accessors such as `payload.data()` and `payload.metadata()` return a `ByteBuf` for reading content. A plain view/slice can share memory and reference count with the payload. Storing a `ByteBuf` in a variable or field therefore does not automatically extend the payload's lifetime.

If data must be kept after releasing the payload, there are two options:

1. **Copy to an independent type:** convert bytes into a `byte[]`, `String`, or decoded Java object. This is usually the simplest and safest option.
2. **Retain a separate reference:** use an appropriate retain operation, such as `retainedSlice()`, and release that view when processing finishes.

Example copying to `byte[]`:

```java
byte[] body;
try {
    body = ByteBufUtil.getBytes(payload.data());
} finally {
    payload.release();
}

return asyncService.process(body);
```

`byte[]` does not depend on the `Payload` lifecycle and can safely be passed to subsequent asynchronous tasks.

Example retaining a slice with its own reference:

```java
ByteBuf retainedData = payload.data().retainedSlice();
payload.release();

return asyncService.process(retainedData)
    .doFinally(signal -> retainedData.release());
```

`retainedSlice()` increments the reference count of the shared memory. Therefore, after releasing the original payload, the slice remains valid. When the task finishes, the slice must be released exactly once. Do not call `retainedData.release()` across multiple branches without coordinating ownership.

## 9. Retaining a Payload Across Asynchronous Boundaries

If an asynchronous task truly needs to read the original payload, the application must retain an additional reference before the original ownership ends. It must then release the retained reference along every termination path: success, error, and cancellation.

```java
Mono<Result> processAsync(Payload payload) {
    payload.retain();
    payload.release(); // ends the handler's initial reference

    try {
        return asyncProcessor.process(payload.data())
            .doFinally(signal -> payload.release());
    } catch (RuntimeException error) {
        payload.release();
        return Mono.error(error);
    }
}
```

The example above illustrates transferring the remaining ownership to an async pipeline: `retain()` adds one reference, `release()` ends the initial reference, and `doFinally` ends the reference retained for the task. The `catch` branch releases the reference if publisher creation throws synchronously. In production code, ensure `asyncProcessor.process(...)` does not retain the `ByteBuf` after the publisher terminates. Whenever possible, decode/copy into an independent object before calling the async task; that approach is easier to control.

Do not use `retain()` to mask unclear ownership. Every extra reference keeps the resource alive longer and must have a definite release point. Without a release point, retaining merely turns a use-after-release into a memory leak.

## 10. Handling Discarded Payloads in Reactor

In a reactive pipeline, an item may never reach the final `map` due to `filter`, `take`, `flatMap`, cancellation, errors, or buffering operators. If that item is a reference-counted `Payload`, ensure discarded payloads are also released.

For Reactor operators supporting discard hooks, `doOnDiscard` can be used:

```java
Flux<Quote> quotes = socket
    .requestStream(DefaultPayload.create("ACME"))
    .filter(this::isRelevantPayload)
    .doOnDiscard(Payload.class, Payload::release)
    .map(payload -> {
        try {
            return decodeQuote(payload.data());
        } finally {
            payload.release();
        }
    });
```

`doOnDiscard` applies only to operators with discard support and must be placed within the appropriate pipeline scope. It does not replace releasing payloads processed in `map`. Do not configure a discard hook that overlaps with another cleanup mechanism releasing the same reference, or double-release will occur. Check the discard semantics of each Reactor operator in use.

If using custom operators or a library without discard support, clearly determine who takes ownership of items when cancellation/error occurs and add cleanup at that boundary.

## 11. Releasing Along Every Termination Path

A payload must be released whether processing succeeds, errors, or is cancelled. For synchronous processing, `try/finally` is a clear pattern:

```java
Quote decodeAndRelease(Payload payload) {
    try {
        return decodeQuote(payload.data());
    } finally {
        payload.release();
    }
}
```

For a publisher created from an inbound payload, cleanup can be attached to the reactive lifecycle:

```java
Mono<Quote> handle(Payload request) {
    QuoteQuery query;
    try {
        query = decodeQuery(request.data());
    } finally {
        request.release();
    }

    return quoteService.find(query);
}
```

In this example, the payload is released before returning the publisher because `QuoteQuery` is already independent. If the publisher still needs to read the payload, retain/copy first and attach release to `doFinally` or an appropriate resource management mechanism.

`doFinally` runs when the publisher terminates with complete, error, or cancel. It is suitable for releasing a reference owned by the pipeline. However, it only runs after subscription; do not create and retain resources before subscription expecting `doFinally` to handle the case where the publisher is never subscribed to. Create resources inside `defer` or use a lifecycle-aware resource operator.

## 12. Distinguishing Memory Leaks from Double-Release

Two common bugs have opposite causes:

| Bug | What Happens? | Symptoms |
|---|---|---|
| Memory leak | One or more references are not released. Direct/pooled buffers remain held. | Direct memory grows, Netty leak detector warns, memory does not drop as load rises. |
| Double-release | A reference is released more times than retained/owned. | `IllegalReferenceCountException`, negative refCnt, or buffer access error. |
| Use-after-release | Code reads/writes after the reference count reaches `0`. | `IllegalReferenceCountException` or corrupted data. |
| Premature release | Releasing before the runtime or async task finishes using it. | Intermittent failures under high load or race conditions. |

Do not fix memory leaks by sprinkling `release()` everywhere. First identify who owns the reference. An outbound payload transferred to the runtime must not be released by the caller; an inbound payload owned by a handler must have a single release path.

## 13. Tools for Detecting and Observing Leaks

Netty provides `ResourceLeakDetector` to catch allocated buffers that are not properly released. In development or test environments, checking strictness can be increased via a JVM property:

```text
-Dio.netty.leakDetection.level=advanced
```

Common levels are `disabled`, `simple`, `advanced`, and `paranoid`. Higher detection levels incur more overhead; `paranoid` fits isolated tests and should not be casually enabled in high-load production.

When investigating memory leaks, monitor:

- Direct memory and pooled allocator usage.
- Counts of payloads created, received, emitted, and released by interaction type.
- Netty leak detector warnings and allocation stack traces.
- Whether error, timeout, and cancellation branches execute cleanup.
- Discarded publishers or queues dropped during shutdown.

Do not log full payload data/metadata solely for memory debugging. Payloads may contain tokens, personal data, or sensitive information; logging size, route, and an authorized correlation ID is usually enough to narrow down the issue.

## 14. Testing Payload Lifecycle

Tests should cover both success paths and abnormal termination paths. For test-created payloads, clearly determine whether the test keeps ownership or transfers the payload to the runtime/handler.

Cases to verify:

1. Successful decode followed by exactly one release.
2. Decoder throws an exception, yet the payload is still released via `finally`.
3. Publisher is cancelled before completion and pipeline-held references are released.
4. Payload discarded by a filter/operator has an appropriate cleanup hook.
5. A retained slice remains readable after the original payload is released and is released once the async task finishes.
6. Outbound payload is handed to the runtime, and the caller does not release it a second time.
7. Request-channel receives multiple payloads; each inbound payload is released independently.
8. No payload or ByteBuf is accessed after its reference count reaches `0`.

Example testing a decode method that releases in `finally`:

```java
Payload payload = DefaultPayload.create("ACME");
int initialRefCount = payload.refCnt();

Quote quote = decodeAndRelease(payload);

assertThat(quote.symbol()).isEqualTo("ACME");
assertThat(payload.refCnt()).isEqualTo(initialRefCount - 1);
```

In integration tests, avoid asserting arbitrary internal `refCnt` numbers once ownership has been transferred to the RSocket runtime. Instead, test behavior, enable the leak detector, and verify complete/error/cancel paths terminate without leaving warnings.

## 15. Checklist When Working with Payload

Before merging code that uses `Payload` or `ByteBuf`, answer these questions:

- Who created this payload, and which component currently owns it?
- If passed to an outbound RSocket API, has ownership been transferred to the runtime?
- If received in a responder or subscriber, where does the release happen?
- If decoding throws an error, do `finally` or cleanup hooks still execute?
- If the publisher is cancelled or an item is discarded, is the reference released?
- Is any `ByteBuf` view held past the release of the original payload?
- If data must be kept asynchronously, has it been copied or retained properly?
- Does every retain have exactly one corresponding release?
- Is there any branch releasing the same reference twice?
- Are the leak detector and cancellation/error tests run in appropriate environments?

## Conclusion

`Payload` in RSocket Java is usually backed by a reference-counted `ByteBuf`, so the garbage collector does not replace `retain`/`release` responsibility. When sending requests or responses, payload ownership is transferred to the RSocket runtime; when application code receives a payload to process, it must release it once finished. If data must outlive the payload, copy it into an independent object or retain a separate reference and release it when the task ends. Managing ownership explicitly across every complete, error, cancel, and discard path prevents memory leaks, double-releases, and use-after-release bugs in realtime RSocket applications.
