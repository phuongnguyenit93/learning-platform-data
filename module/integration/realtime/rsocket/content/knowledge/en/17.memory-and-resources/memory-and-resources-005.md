# Releasing Payloads on Error, Cancellation, or Item Discard

In RSocket Java, a payload can hold data residing off the JVM heap through Netty `ByteBuf`. This approach reduces copying and boosts performance, but memory is not reclaimed solely by the garbage collector. The application must manage the payload lifecycle properly: release when done, retain references during asynchronous processing, and clean up items discarded before reaching the consumer.

Common errors take two opposite forms. If `release()` is forgotten, direct/off-heap memory remains held and can cause memory leaks or direct memory exhaustion. If `release()` is called too early or multiple times, the application may hit `IllegalReferenceCountException`, read data after the buffer has been freed, or corrupt running processing.

## 1. Why Does Payload Need to Be Released?

`io.rsocket.Payload` in RSocket Java implements `ReferenceCounted`. A payload can hold memory regions for data and metadata. The reference count indicates how many ownerships are currently holding that memory.

Three key operations:

- `retain()`: increments the reference count when an additional ownership must be held.
- `release()`: decrements the reference count when an ownership finishes using it. When the count reaches 0, memory is reclaimed or returned to the pool.
- `refCnt()`: observes the reference count for diagnostics in tests or debugging; do not use it as an ownership synchronization mechanism across multiple threads.

Simple example:

```java
Payload payload = DefaultPayload.create("sensor=temperature;value=28.5");

try {
    System.out.println(payload.getDataUtf8());
} finally {
    payload.release();
}
```

`finally` ensures the payload is released even if reading or processing throws an exception. Do not access `payload`, `payload.data()`, or `payload.getData()` after releasing all ownerships.

## 2. Distinguishing PayloadDecoder.DEFAULT and ZERO_COPY

This is the most important distinction when deciding whether you need to manually release payloads received from RSocket.

| Decoder | How Inbound Payload Is Created | Release Responsibility |
| --- | --- | --- |
| `PayloadDecoder.DEFAULT` | Copies data and metadata into memory independent of the inbound frame | RSocket Java specifies there is no need to track and release payloads received under the default mode |
| `PayloadDecoder.ZERO_COPY` | Data and metadata are retained slices of the original `ByteBuf` | Application must release the payload once finished using it |

Example enabling zero-copy on the client:

```java
RSocketConnector connector = RSocketConnector.create()
        .payloadDecoder(PayloadDecoder.ZERO_COPY);
```

And on the server:

```java
RSocketServer server = RSocketServer.create(acceptor)
        .payloadDecoder(PayloadDecoder.ZERO_COPY);
```

Zero-copy reduces allocations and data copying, but shifts buffer lifecycle responsibility to the payload-consuming code. If the application does not yet have clear ownership rules for every success, error, cancellation, and discard path, use the default decoder.

Note: `Payload` still exposes `retain()` and `release()` APIs even when using the default decoder. The difference here is that payloads received by the default decoder have already been copied and RSocket Java does not require the application to track and release them like `ZERO_COPY` retained slices.

## 3. Identifying Who Owns the Payload

Before adding `release()`, identify which component owns the payload. An easy-to-follow rule is that every created ownership must have exactly one corresponding release.

| Scenario | Practical Rule |
| --- | --- |
| Receiving raw `Payload` with `ZERO_COPY` | Consumer is responsible for releasing after processing finishes |
| Receiving raw `Payload` with `DEFAULT` | No need to release to reclaim the original frame buffer per RSocket Java guidance |
| Creating a payload and passing it into an `RSocket` send API | Let the RSocket runtime consume the payload; do not release concurrently while the runtime is still encoding/sending |
| Payload filtered or dropped before sending/consuming | The component that owned the payload must release it |
| Keeping a payload across an asynchronous boundary | Keep ownership until the task truly stops reading the buffer; call `retain()` if creating an additional independent ownership |
| Using a `ByteBuf` slice or `ByteBuffer` view from a payload | Views do not create copies; do not use after the payload or original buffer has been released |

For outbound payloads, create a new payload for each request or each subscription. Do not share a single `DefaultPayload` across multiple concurrent requests; the `DefaultPayload` implementation is not thread-safe. Once a payload has been passed to a send API, do not manually release it right after the call or in a callback running concurrently with encoding.

For high-level APIs like Spring `RSocketRequester` and codecs mapping Java objects to payloads, let the framework manage payloads internally. The application only needs to manage them directly when receiving or creating raw `Payload`/`ByteBuf` instances where ownership belongs to its own code.

## 4. Releasing Immediately After Synchronous Processing

If you only need to read the content and convert it into a heap data type such as `String`, `byte[]`, or an independent DTO, read/copy the data and release the payload within the same `try/finally` block.

```java
private static String decodeAndRelease(Payload payload) {
    try {
        return payload.getDataUtf8();
    } finally {
        payload.release();
    }
}
```

Applied to a stream receiving raw payloads in `ZERO_COPY` mode:

```java
Flux<String> messages = socket
        .requestStream(DefaultPayload.create("subscribe:sensors"))
        .map(MyPayloadDecoder::decodeAndRelease);
```

`getDataUtf8()` creates an independent `String`, so once the method returns, the string no longer depends on the payload's buffer. If both data and metadata must be read, read/copy both before releasing.

Example copying to `byte[]`:

```java
private static byte[] copyDataAndRelease(Payload payload) {
    try {
        ByteBuffer source = payload.getData();
        byte[] copy = new byte[source.remaining()];
        source.get(copy);
        return copy;
    } finally {
        payload.release();
    }
}
```

Do not return a `ByteBuffer` view or `ByteBuf` slice out of this method and immediately release the payload. The view could still point to reclaimed memory. If a downstream consumer needs the original buffer, transfer ownership or retain properly rather than merely returning a view.

## 5. Holding Payloads During Asynchronous Processing

A common mistake is releasing a payload as soon as the `onNext` callback finishes, while a database operation, file I/O, or another scheduler is still reading the `ByteBuf`.

If an asynchronous processing publisher can express the entire duration of payload usage, use `Mono.using` to bind cleanup to the task's lifecycle:

```java
Flux<StoredReading> stored = socket
        .requestStream(DefaultPayload.create("subscribe:sensors"))
        .map(OwnedPayload::new)
        .flatMap(owned -> Mono.using(
                () -> owned,
                resource -> Mono.defer(() -> sensorService.store(resource.payload())),
                OwnedPayload::releaseOnce
        ), 8)
        .doOnDiscard(OwnedPayload.class, OwnedPayload::releaseOnce);
```

This example applies when using `PayloadDecoder.ZERO_COPY` and `sensorService.store` only completes after finishing reading the required data/metadata. In the example, the service borrows the payload for reading and does not release it itself; `Mono.using` retains ownership and calls cleanup when the inner publisher completes, errors, or is cancelled. `doOnDiscard` handles wrappers still sitting in the queue that are dropped before the inner publisher starts. Concurrency is capped at 8 to avoid holding too many payloads at once. `OwnedPayload` is defined in the next section.

If the underlying task does not stop reading the buffer immediately upon cancellation, do not release the buffer while the task may still access it. Coordinate cancellation of the background task and only release once the task has stopped using the data. If the task requires independent ownership, call `retain()` before handoff and release exactly once in that task's completion or cancellation callback.

When a worker outside the pipeline needs to hold a payload separately, `retain()` before handoff and let the worker release that ownership via a callback that runs only after the last read. Illustrative contract example:

```java
Payload backgroundReference = payload.retain();
try {
    backgroundWorker.submit(
            backgroundReference,
            backgroundReference::release
    ); // Worker invokes callback after stopping buffer reads, even if task fails/cancels.
} catch (RuntimeException error) {
    backgroundReference.release(); // submit failed before taking ownership.
    throw error;
} finally {
    payload.release(); // End handler's initial ownership.
}
```

`submit` here is a hypothetical worker API: upon successful acceptance, it is responsible for invoking the callback exactly once after it stops accessing the payload; if it rejects synchronously, it does not take ownership. Do not replace this callback with the subscriber's `doFinally` if cancellation does not guarantee the worker has stopped reading the buffer. If the worker cannot stop or signal when it actually stops, copy the data to the heap before submitting it.

## 6. Releasing Filtered or Discarded Payloads

In Reactor, an item may be discarded without reaching the final subscriber. Examples:

- `filter` rejects items not matching a condition.
- `skip` drops initial items.
- `onBackpressureDrop` drops items when the consumer cannot keep up.
- Prefetching operators hold items in a queue and must drop them when downstream cancels or upstream errors.

For objects needing cleanup like retained `Payload`, Reactor provides `doOnDiscard`. This hook is locally scoped and visible only to upstream operators that support discard. Therefore, place the hook after operators that may discard items needing cleanup. Reactor requires discard hooks to be idempotent because the same object may pass through multiple cleanup paths; direct `release()` is not idempotent by itself, so the example below wraps ownership with an `AtomicBoolean`.

A small ownership class enabling safe single release:

```java
final class OwnedPayload {
    private final Payload payload;
    private final AtomicBoolean released = new AtomicBoolean();

    OwnedPayload(Payload payload) {
        this.payload = payload;
    }

    Payload payload() {
        // Access only while the wrapper still holds ownership.
        return payload;
    }

    String readUtf8AndRelease() {
        try {
            return payload.getDataUtf8();
        } finally {
            releaseOnce();
        }
    }

    void releaseOnce() {
        if (released.compareAndSet(false, true)) {
            payload.release();
        }
    }
}
```

Using the wrapper in a pipeline:

```java
Flux<String> messages = socket
        .requestStream(DefaultPayload.create("subscribe:sensors"))
        .map(OwnedPayload::new)
        .filter(item -> isRelevant(item.payload()))
        .publishOn(Schedulers.parallel(), 16)
        .map(OwnedPayload::readUtf8AndRelease)
        .doOnDiscard(OwnedPayload.class, OwnedPayload::releaseOnce);
```

If `filter` rejects an item, `doOnDiscard` releases that wrapper. If `publishOn` prefetched payloads but gets cancelled before emitting downstream, discard-supporting operators can forward retained items to the hook. If `readUtf8AndRelease` throws an error while reading, `finally` releases the item currently being processed. `releaseOnce()` prevents the same wrapper from being released twice when multiple cleanup paths trigger.

Do not assume every operator supports discard. Check the *Discard Support* section in the Javadoc of the operator you use. Some operators have dedicated drop callbacks; in that case, use that callback to release dropped items.

Example with `onBackpressureDrop`:

```java
Flux<OwnedPayload> bounded = source
        .map(OwnedPayload::new)
        .onBackpressureDrop(OwnedPayload::releaseOnce);
```

The drop callback is invoked for items discarded under the operator's policy. If the pipeline also has other prefetch/filter operators, `doOnDiscard` is still needed in the right position for those discard-supporting operators.

## 7. Cleanup When the Pipeline Errors

When an operator throws an error while processing `onNext`, there are two groups of resources to consider:

1. The current item actively being processed by the operator.
2. Other items sitting in queues or buffers waiting to be processed.

`doOnDiscard` primarily handles the second group when upstream operators support discard. It does not replace cleanup for the current item if the `map` function, predicate, or callback processing that item throws an exception.

For the current item, use `try/finally` like `readUtf8AndRelease()` above, or use a scope like `Mono.using` to clean up when the inner publisher terminates. For items waiting in queues, combine with `doOnDiscard` so operators can release them when an error stops the pipeline.

Reactor also has global hooks:

- `Hooks.onOperatorError`: handles errors occurring inside operators; if the item causing the error needs cleanup, the hook can receive that item.
- `Hooks.onNextDropped`: handles late items arriving from a Publisher violating the spec, such as emitting `onNext` after `onError` or `onComplete`.

These two hooks are global in scope, so only install them at the application level when genuinely necessary and filter strictly by resource type. Do not use `onNextDropped` as a substitute for `doOnDiscard`: items rejected by `filter` are normal discards, not invalid signals.

## 8. Cleanup When the Subscriber Cancels

When downstream calls `cancel()`, upstream stops emitting further data per the Reactive Streams contract. However, prefetching operators may still hold un-emitted payloads in their queues. If those payloads are retained slices, they must be released.

`doOnDiscard` can clean up queued items when operators support discard. For a payload currently being processed inside an asynchronous task, that task must have its own cancellation and cleanup mechanism. Do not assume `doFinally` at the end of a pipeline automatically releases every payload that has passed through the stream.

Distinguishing callbacks:

| Callback / Operator | Purpose | Not a Substitute For |
| --- | --- | --- |
| `doOnDiscard` | Cleans up items rejected or drained from queues by upstream discard-supporting operators | Cleaning up the current item being processed that throws an error |
| `doOnCancel` | Reacts when the subscription is cancelled | Releasing individual payloads sitting in buffers |
| `doFinally` | Runs an action on complete, error, or cancel | Tracking ownership of individual elements |
| `onOperatorError` | Global hook for errors in operators, can clean up the faulting item | Normal discards from filter/skip |
| `onNextDropped` | Global hook for out-of-spec late onNext signals | Cleaning up intentionally dropped items |

Example cancelling a stream source when a view closes:

```java
Disposable subscription = messages
        .subscribe(this::render, this::showError);

// When the view closes:
subscription.dispose();
```

`dispose()` cancels the subscription. Payloads sitting in queues must be handled by discard hooks supported by the operators; payloads actively being processed must be cleaned up within that task's scope.

## 9. Avoiding Double-Release and Use-After-Release

Common ownership bugs:

**Releasing twice:** two callbacks both assume they own the payload and both call `release()`. The reference count drops past valid bounds and may throw `IllegalReferenceCountException`.

**Releasing too early:** the payload is released right after creating a `ByteBuffer` view, yet another task still reads that view.

**Forgetting to release on filter:** items are not emitted downstream, so a trailing `doOnNext` block never runs.

**Cleaning up only on complete:** the pipeline ends with error or cancel, so cleanup inside `doOnComplete` is skipped.

**Sharing payloads across multiple subscriptions:** one subscription releases the payload while another subscription is still using it.

To avoid these bugs:

- Explicitly state who receives ownership and who is responsible for releasing at each API boundary.
- Each ownership has a single cleanup path; if sharing a resource, call `retain()` for the extra ownership and release each ownership once.
- Use `try/finally`, `Mono.using`, or an `AtomicBoolean`-backed wrapper to tie cleanup to real lifecycles.
- Do not access `ByteBuf`, `ByteBuffer` views, or `Payload` after the corresponding ownership has been released.
- Do not attach multiple independent hooks directly releasing a single `Payload` without idempotent coordination.
- Do not use `refCnt() > 0` as a synchronization lock; checking then releasing can race with another thread.

`AtomicBoolean` in `OwnedPayload` only prevents cleanup from calling `release()` repeatedly. It does not make reading the `ByteBuf` concurrently with releasing safe; the pipeline must still ensure no task is reading the buffer when `releaseOnce()` runs.

## 10. When Using Spring RSocket and Codecs

With standard usage:

```java
Mono<SensorReading> reading = requester
        .route("sensors.latest")
        .retrieveMono(SensorReading.class);
```

Spring uses encoders/decoders to convert between payloads and domain objects. Consumers receive `SensorReading` and do not directly own raw `Payload` instances, so do not call `release()` on DTOs.

If a controller or custom codec works directly with `Payload`, `ByteBuf`, or a zero-copy decoder, clearly determine who owns the resources and where cleanup lives. In particular, do not extract a `ByteBuffer` view from a payload and hand it off to another executor without retaining the original buffer's reference count.

## 11. Testing and Detecting Memory Leaks

A test verifying only data output is insufficient. Cleanup branches must also be tested:

| Scenario | What to Verify |
| --- | --- |
| Successful processing | Zero-copy payload is released after reading |
| Decoder throws exception | Current payload is still released via `finally` |
| `filter` rejects item | Discard hook releases rejected payload |
| Downstream cancels while queue still has items | Items in discard-supporting operators are released |
| Inner async publisher errors | `Mono.using` runs cleanup |
| Inner async publisher is cancelled | Cleanup runs once the task no longer accesses the buffer |
| `onBackpressureDrop` drops item | Drop callback releases payload |
| Two cleanup paths see one wrapper | `releaseOnce()` releases only once |
| DEFAULT decoder | No unnecessary manual releases added |

Netty leak detection can be set to strict mode in tests:

```text
ResourceLeakDetector.setLevel(ResourceLeakDetector.Level.PARANOID);
```

`PARANOID` has high overhead and suits tests or leak investigation environments rather than long-term production settings. Combine it with cancel/error tests involving prefetched payloads to uncover missing cleanup paths.

Example testing that an item rejected by `filter` is released:

```java
Payload raw = DefaultPayload.create("discard-me");
OwnedPayload owned = new OwnedPayload(raw);

StepVerifier.create(Flux.just(owned)
        .filter(item -> false)
        .doOnDiscard(OwnedPayload.class, OwnedPayload::releaseOnce))
        .verifyComplete();

assertThat(raw.refCnt()).isZero();
```

The test requires a static import of `Assertions.assertThat`. You can also add a test with `publishOn` prefetching items and then cancel before the queue drains to verify remaining items are cleaned up.

When directly testing a payload created and owned by the test itself, you can inspect `refCnt()` after cleanup. Do not call `getData()`, `data()`, or `getMetadata()` once the reference count reaches 0.

## 12. Implementation Checklist

- [ ] Identify whether the configured decoder is `DEFAULT` or `ZERO_COPY`.
- [ ] With `ZERO_COPY`, clearly document ownership of each raw `Payload`.
- [ ] Release payloads after synchronous processing via `try/finally`.
- [ ] For asynchronous processing, keep the payload alive until the task stops accessing the buffer.
- [ ] Use `retain()` when transferring an additional ownership and release that ownership once.
- [ ] Place `doOnDiscard` after upstream operators that may discard payloads.
- [ ] Use dedicated drop callbacks for operators like `onBackpressureDrop`.
- [ ] Clean up the current item when a transform throws an error; do not rely solely on discard hooks.
- [ ] Clean up prefetched items on cancel/error when operators support discard.
- [ ] Do not confuse `doFinally` or `doOnCancel` with per-payload cleanup.
- [ ] Avoid double-release, use-after-release, and unsafe payload sharing across subscriptions.
- [ ] Test success, error, cancel, filter, overflow, and zero-copy leaks.

Proper payload management is ownership management, not sprinkling `release()` everywhere. Clearly establish who holds the buffer, when the final read completes, and which operators may drop elements. When those rules are expressed via `try/finally`, `retain/release`, `using`, and properly positioned discard hooks, RSocket can leverage zero-copy while safely freeing resources on error, cancellation, or drop.

## References

- [RSocket Java — Zero Copy](https://github.com/rsocket/rsocket-java#zero-copy)
- [RSocket Java 1.1.5 — RSocketConnector](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketConnector.html)
- [RSocket Java 1.1.5 — RSocketServer](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/core/RSocketServer.html)
- [RSocket Java 1.1.5 — DefaultPayload](https://javadoc.io/static/io.rsocket/rsocket-core/1.1.5/io/rsocket/util/DefaultPayload.html)
- [Project Reactor — Dealing with Objects that Need Cleanup](https://projectreactor.io/docs/core/release/reference/advancedFeatures/cleanup.html)
