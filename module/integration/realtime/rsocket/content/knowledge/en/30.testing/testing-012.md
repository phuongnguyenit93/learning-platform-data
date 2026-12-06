# Testing Resource Cleanup After Errors, Cancellation, and Connection Close

An RSocket pipeline can terminate in several ways: normal completion, an error, subscriber cancellation, or transport/connection closure while streams are still active. These termination paths are not equivalent. A resource released properly on the completion path can still leak when a publisher errors or when a client disconnects mid-stream.

In reactive Java applications, resources needing cleanup may include reference-counted `ByteBuf`/`Payload` instances, files or channels, database cursors, subscriptions, timers, scheduler tasks, queues, session registry entries, or RSocket connections. Tests must prove each resource is released exactly once when its lifecycle ends, is not released prematurely while downstream still uses it, and leaves no background tasks running after the stream closes.

This article covers modeling ownership, using `using`, `usingWhen`, `doFinally`, and `doOnDiscard`, testing complete/error/cancel paths with Reactor `StepVerifier`, testing `ByteBuf`/`Payload`, and writing integration tests for closing RSocket connections.

## 1. Why Must Every Termination Path Be Tested?

A data stream can end through different signals:

| Termination Path | Signal or Event | Example |
|---|---|---|
| Completion | `onComplete` | Server finishes emitting a bounded request-stream |
| Error | `onError` | Handler fails, codec fails, or downstream database throws an exception |
| Cancellation | `cancel` from subscriber | Client calls `take(1)`, hits a timeout, or user navigates away |
| Connection close | Transport/RSocket closes | TCP reset, WebSocket close, peer shutdown, or server drain |
| Application shutdown | Process lifecycle stops | Spring context closes, service disposes connections and schedulers |

When a subscriber cancels, the publisher does not emit `onComplete` as in normal completion. When a connection closes, streams may see an error or cancellation depending on position and implementation. Consequently, calling `verifyComplete()` alone is not enough to prove cleanup is safe.

Check three properties for every resource type:

1. **No leaks:** once the lifecycle ends, no resource remains held unintentionally.
2. **No premature release:** the resource stays valid for the entire window code is allowed to access it.
3. **No duplicate cleanup:** a single ownership handle is not released/closed multiple times by overlapping branches.

## 2. Mapping Ownership Before Writing Tests

Every resource needs an explicit ownership contract. Three common models are:

- **Own:** the component holds ownership and must release the resource when finished.
- **Borrow:** the component borrows the resource for the duration of a call; it must not release another party's ownership.
- **Transfer:** the component hands ownership to the next component; the receiver becomes responsible for cleanup.

Example with `ByteBuf`:

```mermaid
flowchart TD
    A[Allocate ByteBuf, refCnt = 1] --> B[Component A owns reference]
    B --> C{Hand off to async task?}
    C -->|No| D[Read synchronously]
    D --> E[release exactly once]
    C -->|Yes| F[retain / retainedDuplicate]
    F --> G[Async task owns retained reference]
    G --> H{Complete / Error / Cancel}
    H --> I[release retained reference]
```

For each resource, document:

- Who creates or acquires the resource?
- Does the API transfer ownership to the caller?
- How many references are retained?
- Which branch is responsible for cleanup on complete, error, and cancel?
- Does connection close cancel subscriptions and clear queues?
- Is the resource shared across multiple subscribers?

Never guess ownership from variable names alone. Read the API contracts of Netty, RSocket, Reactor, or the file/database library you use. Especially with raw `Payload`/`ByteBuf`, never release a reference owned by the runtime or another handler.

## 3. Choosing the Right Cleanup Mechanism in Reactor

### 3.1. `using` for Synchronous Resources

`Mono.using` and `Flux.using` fit resources that can be acquired synchronously and cleaned up via a synchronous call such as `close()` or `release()`.

```java
Mono<Result> loadReport() {
    return Mono.using(
        reportStore::openCursor,
        cursor -> cursor.readReport(),
        ReportCursor::close
    );
}
```

Reactor invokes the resource supplier when subscription starts, uses the resource inside the returned publisher, and runs cleanup when the publisher completes, errors, or is cancelled. Because the resource is created per subscription, each subscriber gets an isolated lifecycle.

Do not create a cursor outside `using` and reuse it across multiple subscribers unless the cursor is designed to be shared. Also avoid calling `close()` manually inside both the inner publisher and the cleanup callback for the same ownership.

### 3.2. `usingWhen` for Asynchronous Cleanup

Some resources require asynchronous cleanup, such as closing a channel with a remote storage service or returning a connection to a reactive pool. Use `usingWhen` to define separate cleanup handlers for complete, error, and cancel:

```java
Mono<WriteReceipt> writeFile(UploadRequest request) {
    return Mono.usingWhen(
        fileStore.openAsync(request.fileName()),
        channel -> writeChunks(channel, request.chunks()),
        channel -> channel.closeAsync(),
        (channel, error) -> channel.abortAsync(),
        channel -> channel.closeAsync()
    );
}
```

In this example, success closes the channel; errors abort to avoid publishing an incomplete file; cancellation closes the channel and stops pending work. Depending on the storage API, cancel cleanup may need abort rather than normal close.

Cleanup callbacks must return a publisher that completes once cleanup finishes. If cleanup itself can fail, decide how cleanup errors are handled so you neither mask the original failure nor ignore an unreleased resource.

### 3.3. `doFinally` and `doOnCancel`

`doFinally` runs when a sequence ends via complete, error, or cancel. It is useful for stopping timers, decrementing gauges, or releasing a reference owned by the current operator:

```java
Mono<DecodedMessage> decodeAsync(ByteBuf inbound) {
    ByteBuf owned = inbound.retainedDuplicate();

    return Mono.fromCallable(() -> decode(owned))
        .doFinally(signal -> owned.release());
}
```

This example assumes `decode` reads the buffer synchronously and returns an independent object retaining no view into `owned`. `retainedDuplicate()` creates an extra reference for the task; `doFinally` releases that exact reference upon complete/error/cancel.

Compose this publisher directly into a pipeline, such as `inbound.flatMap(this::decodeAsync)`, so the inner publisher gets subscribed to and cleanup runs. Because the retain happens when the method is called, if a caller builds the `Mono` and discards it without subscribing, the retained reference will not be released by `doFinally`. If a publisher might be discarded before subscription, change the contract so the resource is acquired inside a managed lifecycle, or copy data into an independent object right in the callback.

`doOnCancel` runs only when the subscriber cancels. It does not substitute for cleanup on complete or error. Placing `release()` solely in `doOnCancel` leaks buffers on success and error paths.

### 3.4. `doOnDiscard` for Discarded Elements

Some operators discard items during filtering, dropping, overflow, cancellation of prefetch queues, or when downstream stops consuming. When elements are reference-counted, clean up discarded items:

```java
Flux<ByteBuf> accepted = inboundBuffers
    .filter(this::isValid)
    .doOnDiscard(ByteBuf.class, ReferenceCountUtil::safeRelease);
```

Place `doOnDiscard` downstream of discard-capable operators so the hook propagates upstream through context to those operators. This hook only works with operators that support discard hooks; it does not automatically cover every queue or every kind of cancellation.

For operators with dedicated drop callbacks, you can release dropped elements directly in the callback:

```java
Flux<ByteBuf> latest = inboundBuffers
    .onBackpressureDrop(ReferenceCountUtil::safeRelease);
```

Only register cleanup hooks when the pipeline owns the discarded reference. Never release a buffer still used by another subscriber or a reference whose ownership was already transferred.

## 4. Testing Cleanup on Normal Completion

A simple test resource helps verify cleanup executes exactly once:

```java
final class TrackedResource implements AutoCloseable {
    private final AtomicInteger closeCount;

    TrackedResource(AtomicInteger closeCount) {
        this.closeCount = closeCount;
    }

    String read() {
        return "report";
    }

    @Override
    public void close() {
        closeCount.incrementAndGet();
    }
}
```

Completion test:

```java
@Test
void closesResourceAfterCompletion() {
    AtomicInteger closeCount = new AtomicInteger();

    Mono<String> result = Mono.using(
        () -> new TrackedResource(closeCount),
        TrackedResource::read,
        TrackedResource::close
    );

    StepVerifier.create(result)
        .expectNext("report")
        .verifyComplete();

    assertEquals(1, closeCount.get());
}
```

This verifies the resource is acquired per subscription, the value is emitted, and `close` runs once after completion.

## 5. Testing Cleanup When the Publisher Errors

Cleanup must also run when the inner publisher fails. Use `Mono.error` to trigger a controlled failure:

```java
@Test
void closesResourceAfterError() {
    AtomicInteger closeCount = new AtomicInteger();

    Mono<String> result = Mono.using(
        () -> new TrackedResource(closeCount),
        resource -> Mono.error(new IllegalStateException("storage failed")),
        TrackedResource::close
    );

    StepVerifier.create(result)
        .expectErrorMessage("storage failed")
        .verify();

    assertEquals(1, closeCount.get());
}
```

The test must verify both facts: the original error still reaches the subscriber and cleanup runs exactly once. If cleanup itself throws, define your application's policy: log/meter the cleanup error, preserve the original error as primary, or combine errors per Reactor semantics.

Never use `onErrorResume` to return a fake success just to make a test green. The goal is verifying resources clean up while the error signal faithfully reports the failure.

## 6. Testing Cleanup When the Subscriber Cancels

Cancellation is easy to overlook because neither `onComplete` nor `onError` is delivered to the subscriber. Use `Flux.never()` to hold the resource open until the test explicitly cancels:

```java
@Test
void closesResourceAfterCancellation() {
    AtomicInteger closeCount = new AtomicInteger();

    Flux<Long> result = Flux.using(
        () -> new TrackedResource(closeCount),
        resource -> Flux.never(),
        TrackedResource::close
    );

    StepVerifier.create(result)
        .thenCancel()
        .verify();

    assertEquals(1, closeCount.get());
}
```

This proves cleanup is invoked when the subscription cancels. For asynchronous resource cleanup, use `usingWhen` and wait for the cleanup publisher to finish or synchronize with a timed signal/latch; do not read a counter immediately if cleanup is still in flight.

### 6.1. Distinguishing Cancel from Complete

Some operators like `take(1)` emit one item and then cancel upstream. Downstream observes completion emitted by `take`, whereas upstream receives cancellation. When cleanup lives upstream, tests must verify real cancellation behavior rather than looking only at downstream signals.

```java
@Test
void takeCancelsUpstreamAndReleasesResource() {
    AtomicInteger closeCount = new AtomicInteger();

    Flux<Integer> source = Flux.using(
        () -> new TrackedResource(closeCount),
        resource -> Flux.range(1, 100),
        TrackedResource::close
    );

    StepVerifier.create(source.take(1))
        .expectNext(1)
        .verifyComplete();

    assertEquals(1, closeCount.get());
}
```

Downstream completing does not mean upstream ran to the end of the source; `take(1)` cancelled the rest. Upstream resources must still be cleaned up.

## 7. Testing `doFinally` for All Three Signals

`doFinally` receives a `SignalType` distinguishing `ON_COMPLETE`, `ON_ERROR`, and `CANCEL`. You can use a dedicated tracker in tests to confirm the termination path:

```java
AtomicReference<SignalType> terminalSignal = new AtomicReference<>();

Mono<String> result = Mono.just("ok")
    .doFinally(terminalSignal::set);

StepVerifier.create(result)
    .expectNext("ok")
    .verifyComplete();

assertEquals(SignalType.ON_COMPLETE, terminalSignal.get());
```

Write parallel tests with `Mono.error(...)` to verify `ON_ERROR` and `Flux.never()` with `thenCancel()` to verify `CANCEL`. If `doFinally` both updates metrics and releases a resource, make sure tests assert each side effect executes only once.

Do not place cleanup of a shared resource inside per-subscriber `doFinally` if multiple subscribers share that resource. When the first subscriber finishes, the shared resource could be closed while other subscribers are still using it. Shared resources need component-owned lifecycles, reference counting, or dedicated resource management.

## 8. Testing ByteBuf and RSocket Payloads

### 8.1. Checking Reference Counts of Test-Owned ByteBufs

For buffers allocated and owned by the test, you can assert the reference count after cleanup:

```java
@Test
void releasesOwnedByteBufAfterDecode() {
    ByteBuf buffer = Unpooled.buffer();
    buffer.writeByte(42);

    try {
        assertEquals(42, decode(buffer));
    } finally {
        buffer.release();
    }

    assertEquals(0, buffer.refCnt());
}
```

Do not apply this check to buffers owned by the framework or RSocket runtime. If a pipeline receives ownership from upstream, tests must obey that contract and not double-release.

### 8.2. Testing Retained References Across Asynchronous Tasks

```java
Mono<String> decodeOnWorker(ByteBuf inbound) {
    ByteBuf owned = inbound.retainedDuplicate();

    return Mono.fromCallable(() -> decodeToString(owned))
        .subscribeOn(Schedulers.boundedElastic())
        .doFinally(signal -> owned.release());
}
```

Tests must verify:

- The result is decoded before the retained reference is released.
- The reference is released when the callable completes.
- The reference is released when the callable throws an exception.
- The reference is released if the subscription cancels before the task finishes.
- No callback accesses `owned` after cleanup.

In this example, `decodeOnWorker` retains immediately upon invocation. Call it from an operator like `flatMap`/`concatMap` so the inner publisher is subscribed to; if code can construct and discard the publisher, add cleanup for unused references or copy/defer based on the source buffer's actual lifetime.

For races between an active task and cancellation, ensure cleanup runs only after the task stops accessing the buffer. The publisher's `doFinally` must enclose the task's actual lifetime; if an external task cannot be cancelled or continues running after cancel, coordinate stopping the task before releasing the buffer.

### 8.3. Payloads in the Raw RSocket API vs. Spring DTOs

RSocket `Payload` is a reference-counted resource. When a handler receives raw `Payload`, check the API contract to determine ownership. If the API transfers ownership to the handler, release the payload once data/metadata have been copied into independent objects:

```java
String decodePayload(Payload payload) {
    try {
        return payload.getDataUtf8();
    } finally {
        payload.release();
    }
}
```

This is right only when the handler owns the received reference. Never release if the contract states the runtime or another component will release it. Never return a `ByteBuf` view pointing into the payload and then immediately release the payload; the view may become invalid.

With Spring `@MessageMapping` receiving decoded DTOs, the application does not directly own the codec's internal `Payload`/`ByteBuf`. Never call release on DTOs. Test reference-count ownership directly only when using raw RSocket/Netty APIs or creating reference-counted buffers yourself.

### 8.4. Testing Discarded Elements

When a pipeline filters or drops items, tests should verify discarded buffers are released:

```java
@Test
void releasesDiscardedBuffer() {
    ByteBuf accepted = Unpooled.buffer().writeByte(1);
    ByteBuf discarded = Unpooled.buffer().writeByte(0);

    Flux<ByteBuf> source = Flux.just(accepted, discarded)
        .filter(buffer -> buffer.getByte(0) == 1)
        .doOnDiscard(ByteBuf.class, ReferenceCountUtil::safeRelease);

    StepVerifier.create(source)
        .assertNext(buffer -> {
            assertEquals(1, buffer.getByte(0));
            buffer.release();
        })
        .verifyComplete();

    assertEquals(0, accepted.refCnt());
    assertEquals(0, discarded.refCnt());
}
```

This test assumes the source transfers ownership of both buffers to the pipeline. The emitted branch is released by the test; the filtered-out branch is released by `doOnDiscard`. If the source or another operator has its own cleanup, adjust the fixture so every reference has exactly one owner.

## 9. Testing RSocket Connection Close While Streams Are Active

An integration test must prove that closing a connection terminates active streams and cleans up connection-bound resources. Resources typically checked include:

- Active subscriptions on client and server.
- Queues/prefetch buffers holding unprocessed payloads.
- Connection-bound timers, heartbeats, and retry tasks.
- Registry entries mapping clients/sessions to requesters.
- Files/channels or cursors opened for the stream.
- Application-retained reference-counted payloads/buffers.

Test model:

```mermaid
sequenceDiagram
    participant T as Test
    participant C as RSocket Client
    participant S as RSocket Server
    participant R as Resource Tracker
    T->>S: Start test server
    T->>C: Connect and open stream
    C->>S: REQUEST_STREAM
    S->>R: Acquire resource
    S-->>C: PAYLOAD ...
    T->>C: Close/dispose connection
    C--xS: Transport closed
    S->>R: Cancel stream and cleanup
    R-->>T: closeCount = 1, activeStreams = 0
```

In an actual fixture, use TCP transport on a dynamic port or an appropriate test transport, open a long-lived stream, wait until the server confirms resource acquisition, and then close the connection. Wait with a timeout for cleanup to finish and assert that the resource tracker returns to an empty state.

Do not verify only that the client receives an error. Verify that the server received cancellation/connection close and cleaned up server-side resources. If a stream was detached from the connection via a manual `subscribe()` without tracking its `Disposable`, connection close may fail to cancel the application work as expected.

### 9.1. Tracking Connection Lifecycle

Where `RSocket` is owned, observe the close signal and clean up registries/subscriptions bound to the connection:

```java
Disposable watchConnection(
        RSocket socket,
        String connectionKey,
        ConnectionRegistry registry) {

    return socket.onClose()
        .doFinally(signal -> registry.remove(connectionKey))
        .subscribe();
}
```

This is an illustrative example; the component managing the socket must retain and dispose that subscription alongside its own lifecycle. If `onClose()` is already composed into another lifecycle publisher, do not create an extra untracked subscription solely to observe it.

When the application closes a connection intentionally, stop accepting new work, cancel dependent streams, clean up resources per policy, and dispose the socket. When the peer closes unexpectedly, execute the same cleanup path while recording the transport reason for diagnostics.

## 10. Testing Cleanup on Timeout and Retry

Timeouts are typically implemented by operators that cancel upstream and emit a timeout error downstream. Upstream resources must clean up under cancellation or error semantics depending on operator placement.

```java
Mono<Result> result = Mono.using(
    resourceFactory::open,
    resource -> remoteCall(resource),
    Resource::close
).timeout(Duration.ofSeconds(2));
```

Tests must verify the timeout fires, upstream is cancelled, and the resource closes exactly once. When retries create fresh subscriptions, each attempt may acquire a new resource; tests must verify the prior attempt's resource cleaned up before or in accordance with retry semantics before the next attempt proceeds.

Do not place `using` outside a publisher that materializes a shared resource across all retries unless the resource is designed for reuse. Acquisition should normally sit inside `defer` or a resource operator so every subscription owns its own lifecycle.

## 11. TestPublisher, PublisherProbe, and StepVerifier

Reactor provides utilities to drive signals and verify whether publishers were subscribed to or cancelled:

- `StepVerifier`: verifies items, errors, completion, demand, and cancellation.
- `TestPublisher`: controls when next/error/complete signals fire, useful for races and cleanup.
- `PublisherProbe`: verifies which publisher branches were subscribed to, requested, or cancelled.
- `withVirtualTime`: tests timeouts/retries/backoff without real wall-clock waiting.

Example checking cancellation propagation to the source:

```java
@Test
void propagatesCancellationToSource() {
    PublisherProbe<Integer> probe = PublisherProbe.of(Flux.never());

    StepVerifier.create(probe.flux())
        .thenCancel()
        .verify();

    probe.assertWasSubscribed();
    probe.assertWasCancelled();
}
```

With real resources, pair probes with `using`/`usingWhen` and a tracker counting acquires and closes. Do not assert only that the publisher was cancelled; assert that the resource actually cleaned up.

## 12. Resource Lifecycle Test Matrix

Build a matrix covering resource types and termination paths:

| Resource | Complete | Error | Cancel | Connection Close | Shutdown |
|---|---|---|---|---|---|
| App-owned ByteBuf/Payload | Release reference | Release reference | Release retained reference and discard queue | Stop stream then release remaining references | Release all references owned by component |
| File/channel | Close/commit per policy | Abort/close | Cancel I/O and close | Stop I/O, close, and retain/delete partial data per policy | Flush/close with deadline |
| Database cursor | Close | Close/rollback if needed | Cancel query and close | Cancel subscription, close cursor | Close cursors before pool shutdown |
| Timer/retry task | Dispose when no longer needed | Dispose | Dispose | Dispose connection-bound tasks | Dispose scheduler/task groups |
| Subscription | Natural terminal | Error terminal | Propagate cancel | Cancel dependent streams | Dispose service-owned subscriptions |
| Connection registry | Retain until close | Remove on setup/handler error per policy | Remove when owner disposes | Remove matching connection | Clear after drain |
| Queue/buffer | Drain or clear | Clear remaining items | Release discarded items | Clear/terminate queue | Bounded drain then release |

This matrix is a design checklist; exact behavior depends on business contracts. For instance, a cancelled file upload might retain partial data for resumption or delete it immediately, but tests must enforce the chosen policy.

## 13. Race Conditions to Reproduce

Cleanup can run concurrently with `onNext`, errors, timeouts, or connection closure. Add dedicated tests for these scenarios:

1. Connection closes right as a consumer is decoding a retained `ByteBuf`.
2. Timeout fires at the same moment downstream receives a response.
3. Subscriber cancels while an async file write is in progress.
4. An error occurs after some chunks have already been written to storage.
5. Two cleanup branches attempt to close the same resource simultaneously.
6. Server shuts down while a request-channel stream still has outstanding payloads.
7. A queue overflows at the same time the consumer cancels.
8. A retry begins before the previous attempt's cleanup finishes.

Use `AtomicBoolean` or idempotent close guards when multiple callbacks can request cleanup of a resource, but never use flags to paper over a broken ownership model. For async cleanup, `usingWhen` generally aligns publisher completion with cleanup completion.

## 14. Detecting Leaks in Tests

In addition to cleanup counters, you can raise Netty's leak detector level in tests:

```text
-Dio.netty.leakDetection.level=paranoid
```

`PARANOID` carries high overhead; enable it only in tests or focused investigations. You can use `ADVANCED` when access records are needed at lower cost. Leak detection relies on sampling and GC, so a single test run with no leak logs does not guarantee leak-free code.

Combine multiple checks:

- Acquire and release counters balance after tests.
- `refCnt()` equals 0 on test-owned buffers after cleanup.
- Active stream/connection registries return to 0.
- Timers and scheduler tasks are disposed.
- Queue depth/bytes return to 0 or the defined post-termination state.
- Zero `IllegalReferenceCountException` or Netty leak reports occur.
- Memory does not climb across many repeated test cycles.

Do not call `System.gc()` repeatedly or rely on instantaneous heap usage as your sole assertion. Pooled allocators keep freed memory chunks for reuse; verifying ownership counters and trends over many cycles is far more reliable.

## 15. RSocket Integration Test Checklist

- [ ] Client and server establish a real connection using the target transport.
- [ ] Open a request-stream or request-channel with a tracked resource.
- [ ] Completion test verifies cleanup runs once on both peers.
- [ ] Handler error test verifies error propagation and cleanup execution.
- [ ] Client cancel test verifies upstream/server stops work.
- [ ] Server/peer close test exercises closing connections while streams are active.
- [ ] Timeout and retry tests leave no leaked resources from prior attempts.
- [ ] Discarded/dropped buffer tests release reference-counted elements.
- [ ] Async task tests never access buffers after release.
- [ ] Connection registries, timers, and subscriptions are cleared on disconnect.
- [ ] Shutdown tests enforce a deadline and leave no infinite background tasks.
- [ ] Appropriate leak detector level is enabled and logs are checked after repeated iterations.

## 16. Investigation Workflow When Tests Catch Unreleased Resources

1. Identify the resource and where it is acquired/allocated.
2. Read the API ownership contract and trace every retain/release or open/close.
3. Determine whether the test ends via complete, error, cancel, or connection close.
4. Check whether cleanup operators sit at the right subscription and resource lifetime scope.
5. Check discard hooks for elements removed from queues or operators.
6. Check whether async tasks continue running after cancellation.
7. Verify connection close actually cancels subscriptions and disposes timers/registries.
8. Add a reproducing test before fixing code.
9. Fix cleanup at the owner responsible for the resource; avoid scattering release/close across multiple layers.
10. Re-run the full complete/error/cancel/disconnect matrix and repeat under load.

If you hit `IllegalReferenceCountException`, locate the double-release or use-after-release instead of blindly adding `safeRelease()`. If you see a leak report, trace allocation and access records to find the unreleased branch. A bug may appear only under load due to a race between cancellation and an async callback; keep test concurrency small enough to reproduce while maintaining deterministic assertions.

## 17. Conclusion

Resource cleanup testing must cover every termination path of reactive streams: complete, error, cancel, and connection close. `using` fits synchronous resources, `usingWhen` fits asynchronous cleanup, `doFinally` observes all three terminal signals, and `doOnDiscard` handles elements dropped by operators. For `ByteBuf`/`Payload`, ownership and reference counts must be explicit; retain only when extending lifetime, and ensure every created reference has a matching release.

`StepVerifier` verifies signals and cancellation; `TestPublisher`/`PublisherProbe` drive and observe subscriptions; RSocket integration tests verify that connection close genuinely stops streams and cleans up on both peers. A solid test suite proves resources are released exactly once, never freed too early, and leave zero lingering tasks, queues, or registry entries after connections close.
