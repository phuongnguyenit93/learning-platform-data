# Designing Task Cancellation and Verifying Resource Cleanup

In the **Hands-on Exercises** chapter, this exercise builds a pipeline with a resource that must be closed and intentionally cancels the subscription at different points. The goal is to verify that resources are released when the stream completes normally, emits an error, or is cancelled by the subscriber. We will practice with `Disposable`, `doOnCancel`, `doFinally`, `usingWhen`, and `StepVerifier`.

This exercise belongs to the **REACTIVE_PROGRAMMING** module. The module guide states: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." The content focuses on subscription lifecycle and resource cleanup in Reactor pipelines, covering cursors, connections, files, response bodies, and asynchronous tasks.

## 1. Resource Model and Three Termination Paths

Suppose a service reads rows from a cursor. The cursor must be closed whether the subscriber reads all rows, encounters an error, or stops receiving midway.

Three termination paths must be checked:

- **Complete:** the source finishes emitting data and sends `onComplete`; normal cleanup runs.
- **Error:** the source emits `onError`; error-path cleanup runs.
- **Cancel:** the subscriber no longer needs data and cancels the subscription; cancellation cleanup must run.

```mermaid
flowchart TD
    A["Open resource"] --> B["Create publisher using resource"]
    B --> C{"How does the subscription end?"}
    C -->|onComplete| D["Cleanup on complete"]
    C -->|onError| E["Cleanup on error"]
    C -->|cancel| F["Cleanup on cancel"]
    D --> G["Resource closed"]
    E --> G
    F --> G
```

Cancellation is not a terminal signal sent down to the subscriber. After a subscriber calls `cancel()`, it does not receive `onComplete` or `onError` to confirm cancellation. Therefore, cleanup must be tied directly to the publisher's lifecycle rather than relying on terminal callbacks at the subscriber side.

## 2. Creating an Observable Resource in the Exercise

To verify cleanup, create a simple resource with a close counter. In a real application, the resource could be a cursor, file handle, session, or buffer-managing object.

```java
import java.util.concurrent.atomic.AtomicInteger;

final class DemoResource {

    private final AtomicInteger closeCount;

    DemoResource(AtomicInteger closeCount) {
        this.closeCount = closeCount;
    }

    String read() {
        return "data";
    }

    void close() {
        closeCount.incrementAndGet();
    }
}
```

The counter lets tests verify cleanup occurred the exact expected number of times. If the same resource is closed twice due to multiple callbacks firing together, the count exceeds one. If the resource is never closed, the count stays zero.

In production, closing must match the resource's contract. Some APIs expose synchronous `close()`; others return a publisher to release asynchronously, such as returning a connection to a pool or closing a session via a reactive client. For asynchronous cleanup, `usingWhen` is the better choice.

## 3. Observing Cancellation with doOnCancel and doFinally

`doOnCancel` runs a callback when the upstream subscription receives a cancel request. `doFinally` observes the final termination signal and receives the corresponding `SignalType`: `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`.

```java
AtomicInteger cancelCount = new AtomicInteger();

Flux<Long> ticks =
    Flux.interval(Duration.ofMillis(100))
        .doOnCancel(cancelCount::incrementAndGet)
        .doFinally(signal ->
            log.info("Pipeline ended with {}", signal)
        );
```

You can subscribe and cancel after a while:

```java
Disposable subscription =
    ticks.subscribe(value -> log.info("tick={}", value));

subscription.dispose();
```

Calling `dispose()` on the `Disposable` returned by `subscribe()` requests subscription cancellation. If the source supports cancellation, it stops emitting and runs its own cleanup. `doOnCancel` fires as cancellation passes through the operator's position; `doFinally` receives `SignalType.CANCEL`.

These two callbacks are useful for observation, metrics, or small synchronous side effects. Do not use them to wait on asynchronous cleanup operations. `doFinally`'s callback does not accept a cleanup publisher for Reactor to await completion; when asynchronous resource release is required, use `usingWhen`.

Also avoid long-running blocking work inside `doOnCancel` or `doFinally`. Cancellation should propagate quickly through the pipeline. If cleanup may wait on I/O, express it as a cleanup publisher.

## 4. Cancelling the Source After Receiving Enough Data

An operator like `take(n)` automatically cancels upstream after receiving the requested number of elements. This is a simple way to simulate a client that does not need the entire stream.

```java
AtomicInteger closeCount = new AtomicInteger();

Flux<Integer> source =
    Flux.using(
        () -> new DemoResource(closeCount),
        resource -> Flux.range(1, 10)
            .map(value -> value),
        DemoResource::close
    );

Flux<Integer> firstThree = source.take(3);
```

`Flux.using` manages a synchronous resource: it creates the resource on subscription and invokes the disposer when the sequence terminates or is cancelled. After `take(3)` receives three elements, it completes downstream and cancels the upstream subscription. The `using` disposer is called to close the resource.

Use `StepVerifier` to verify:

```java
StepVerifier.create(firstThree)
    .expectNext(1, 2, 3)
    .verifyComplete();

assertEquals(1, closeCount.get());
```

This test assumes `DemoResource::close` is synchronous and the resource is created per subscription. `verifyComplete()` confirms downstream completes after three elements; the counter confirms the resource was closed.

`using` suits synchronous cleanup. If opening or closing the resource is asynchronous, use `usingWhen`.

## 5. Using usingWhen for Cleanup on Complete, Error, and Cancel

`usingWhen` accepts a resource-producing publisher, a function using the resource, and separate cleanup functions for the three termination paths. Cleanup is expressed as a publisher so Reactor can manage the lifecycle of the release operation.

The example below simulates an asynchronous cursor:

```java
interface RowCursor {
    Flux<String> rows();
    Mono<Void> closeAsync();
}

interface CursorFactory {
    Mono<RowCursor> open();
}
```

Cursor-reading pipeline:

```java
Flux<String> readRows(CursorFactory factory) {
    return Flux.usingWhen(
        factory.open(),
        RowCursor::rows,
        RowCursor::closeAsync,
        (cursor, error) -> cursor.closeAsync(),
        RowCursor::closeAsync
    );
}
```

The corresponding parameters are:

1. `factory.open()`: publisher that opens and emits the resource.
2. `RowCursor::rows`: publisher that uses the resource to emit data.
3. `RowCursor::closeAsync`: cleanup when the source completes normally.
4. `(cursor, error) -> cursor.closeAsync()`: cleanup when the source emits an error.
5. `RowCursor::closeAsync`: cleanup when downstream cancels.

In this simple example, all three branches call the same close method. Real applications may require distinct cleanup, such as rolling back on error, nacking/returning a message to a queue on cancellation, or committing a cursor position on completion. Cleanup functions should be idempotent if the resource API might be closed from multiple protective paths.

Do not call `closeAsync().subscribe()` inside callbacks. Return the cleanup publisher directly so `usingWhen` manages subscription and errors during release.

## 6. Testing Cleanup on Normal Completion

We use a counter to verify the complete-cleanup branch is invoked:

```java
@Test
void closesResourceAfterComplete() {
    AtomicInteger closeCount = new AtomicInteger();

    Mono<String> result = Mono.usingWhen(
        Mono.fromSupplier(() -> new DemoResource(closeCount)),
        resource -> Mono.just(resource.read()),
        resource -> Mono.fromRunnable(resource::close),
        (resource, error) -> Mono.fromRunnable(resource::close),
        resource -> Mono.fromRunnable(resource::close)
    );

    StepVerifier.create(result)
        .expectNext("data")
        .verifyComplete();

    assertEquals(1, closeCount.get());
}
```

The publisher emits a value and completes. `usingWhen` executes normal cleanup before completing the result stream; the test confirms the resource was closed exactly once.

This is the most basic test. It is insufficient to prove cleanup on error or cancellation, as those two cases follow separate cleanup branches.

## 7. Testing Cleanup When the Source Emits an Error

When the resource-using publisher emits an error, the cleanup function receives both the resource and the error cause. After cleanup, the source error propagates downstream per `usingWhen` semantics.

```java
@Test
void closesResourceAfterError() {
    AtomicInteger closeCount = new AtomicInteger();

    Mono<String> result = Mono.usingWhen(
        Mono.fromSupplier(() -> new DemoResource(closeCount)),
        resource -> Mono.<String>error(
            new IllegalStateException("read failed")
        ),
        resource -> Mono.fromRunnable(resource::close),
        (resource, error) -> Mono.fromRunnable(resource::close),
        resource -> Mono.fromRunnable(resource::close)
    );

    StepVerifier.create(result)
        .expectErrorMessage("read failed")
        .verify();

    assertEquals(1, closeCount.get());
}
```

The test verifies the error-cleanup branch ran and the original error was observed downstream. If cleanup itself emits an error, combined error behavior depends on Reactor semantics and the cleanup type; applications should log cleanup causes so operational details are not lost.

With transactions, the error branch typically requires rolling back or releasing a connection. Do not replace rollback with an arbitrary connection close if the transaction manager owns that resource; let the transaction manager perform cleanup per its contract.

## 8. Testing Cleanup When the Subscriber Cancels

Cancellation is easy to overlook because downstream receives no terminal signal. Create a publisher that never emits so the test proactively cancels the subscription:

```java
@Test
void closesResourceAfterCancel() {
    AtomicInteger closeCount = new AtomicInteger();

    Mono<String> result = Mono.usingWhen(
        Mono.fromSupplier(() -> new DemoResource(closeCount)),
        resource -> Mono.<String>never(),
        resource -> Mono.fromRunnable(resource::close),
        (resource, error) -> Mono.fromRunnable(resource::close),
        resource -> Mono.fromRunnable(resource::close)
    );

    StepVerifier.create(result)
        .thenCancel()
        .verify();

    assertEquals(1, closeCount.get());
}
```

When `StepVerifier` cancels the subscription, `usingWhen` invokes the cancellation cleanup branch. Cleanup in this example is `Mono.fromRunnable`, so closing executes synchronously and the counter can be asserted immediately after verify.

If cleanup is asynchronous and takes time to finish, design the test to await a completion signal using a sink or latch with a timeout. Never use `Thread.sleep`, as it does not prove cleanup finished and ties tests to machine speed.

Example verifying cleanup via a sink:

```java
@Test
void observesAsyncCleanupAfterCancel() {
    AtomicBoolean cleaned = new AtomicBoolean();
    Sinks.One<Void> cleanupFinished = Sinks.one();

    Mono<String> result = Mono.usingWhen(
        Mono.just("resource"),
        resource -> Mono.<String>never(),
        resource -> Mono.empty(),
        (resource, error) -> Mono.empty(),
        resource -> Mono.fromRunnable(() -> {
            cleaned.set(true);
            cleanupFinished.tryEmitEmpty();
        })
    );

    StepVerifier.create(result)
        .thenCancel()
        .verify();

    StepVerifier.create(cleanupFinished.asMono())
        .verifyComplete();

    assertTrue(cleaned.get());
}
```

The sink here serves purely as a test synchronization signal. In a real application, the cleanup publisher might return a connection to a pool or close a remote resource. Tests must include an appropriate timeout to avoid hanging indefinitely if cleanup stalls.

## 9. Cancelling via Disposable and Operator-Driven Cancellation

When calling `subscribe()`, Reactor returns a `Disposable`. Calling `dispose()` is how cancellation is requested at the imperative boundary:

```java
AtomicBoolean cancelled = new AtomicBoolean();

Disposable disposable =
    Flux.interval(Duration.ofMillis(50))
        .doOnCancel(() -> cancelled.set(true))
        .subscribe();

disposable.dispose();

assertTrue(cancelled.get());
```

In server applications, you rarely manage `Disposable` per request directly because WebFlux ties the subscription to the HTTP lifecycle. A client disconnect or body cancellation can cause the server to cancel the response publisher. However, cleanup finishes only if the source and adapter honor cancellation.

Operators like `take`, `next`, `timeout`, or downstream cancellation can also cancel upstream:

```java
Flux<Integer> firstTwo =
    Flux.range(1, 100)
        .doOnCancel(() -> log.info("Upstream cancelled"))
        .take(2);
```

After two elements, `take(2)` completes downstream and cancels upstream. If upstream manages a resource with `using` or `usingWhen`, the corresponding cleanup branch is triggered.

## 10. Cancellation Does Not Guarantee Immediate Stop of Blocking Tasks

Cancelling a subscription is a contractual signal for the publisher to stop work. It cannot guarantee an external blocking library stops immediately. For example, a JDBC call or synchronous SDK might not support cancellation while waiting on a socket.

If blocking integration is unavoidable:

- Configure timeouts on the client or driver.
- Isolate the call on a scheduler meant for blocking work.
- Check whether the library supports interrupts or cancellation.
- Close resources in the proper owner and never close a connection actively used by a transaction manager.
- Measure the time between cancellation and actual resource release.

Do not assume `Disposable.dispose()` always interrupts the running thread. Behavior depends on the scheduler, publisher, and underlying API. An already-started task may keep running until the API returns or times out.

## 11. Cleanup for DataBuffer and Resources with Clear Ownership

Some resource types require explicit release. For instance, a `DataBuffer` may be backed by pooled memory. If the application holds or discards buffers outside automatically managed operators, follow ownership and release rules per Spring's API.

When an operator may discard elements, attach appropriate cleanup:

```java
Flux<DataBuffer> buffers =
    source
        .filter(this::isAccepted)
        .doOnDiscard(
            DataBuffer.class,
            DataBufferUtils::release
        );
```

This example illustrates releasing a `DataBuffer` discarded by an operator if the buffer type and hook placement fit the pipeline. Never arbitrarily call release on a buffer still owned or used downstream; double-releasing or using a buffer after release causes severe bugs.

Similarly, with cursors, file handles, pooled connections, or message leases, be clear on who owns the resource, who may close it, and which termination path is responsible for cleanup.

## 12. Comprehensive Exercise: Reading a Stream and Cancelling Midway

Build a mock `CursorFactory` that opens a cursor, emits 10 rows, and counts close calls:

```java
final class TestCursor implements RowCursor {

    private final AtomicInteger closeCount;

    TestCursor(AtomicInteger closeCount) {
        this.closeCount = closeCount;
    }

    @Override
    public Flux<String> rows() {
        return Flux.range(1, 10)
            .map(number -> "row-" + number);
    }

    @Override
    public Mono<Void> closeAsync() {
        return Mono.fromRunnable(closeCount::incrementAndGet);
    }
}
```

Create the factory:

```java
AtomicInteger closeCount = new AtomicInteger();

CursorFactory factory = () ->
    Mono.fromSupplier(() -> new TestCursor(closeCount));
```

Build the pipeline with `usingWhen`:

```java
Flux<String> rows = Flux.usingWhen(
    factory.open(),
    RowCursor::rows,
    RowCursor::closeAsync,
    (cursor, error) -> cursor.closeAsync(),
    RowCursor::closeAsync
);
```

Test a subscriber that receives only two rows and cancels:

```java
StepVerifier.create(rows)
    .expectNext("row-1", "row-2")
    .thenCancel()
    .verify();

assertEquals(1, closeCount.get());
```

After the test runs, verify the cursor was closed exactly once. Repeat the test with a publisher emitting an error mid-stream and with a publisher completing normally to verify all three cleanup branches.

## 13. Common Pitfalls

- **Using only `doOnComplete` to close resources.** This callback does not run when the subscription is cancelled or errors.
- **Expecting `onComplete` after cancellation.** Cancellation does not deliver a terminal signal to the subscriber.
- **Using `doFinally` for asynchronous cleanup.** This callback does not let Reactor await a cleanup publisher.
- **Subscribing manually inside a cleanup callback.** That creates a detached subscription and decouples cleanup from the main publisher's lifecycle.
- **Forgetting the cancel branch in `usingWhen`.** Resources may leak when clients disconnect.
- **Closing a resource multiple times.** Define clear ownership and make cleanup idempotent if required by the resource contract.
- **Assuming cancel interrupts every blocking call.** Verify cancellation support across clients, drivers, and schedulers.
- **Using `Thread.sleep` to await cleanup in tests.** Use a synchronization signal with a timeout to verify cleanup actually completed.
- **Releasing `DataBuffer` with unclear ownership.** Mis-timed release causes use-after-release or double-release bugs.
- **Testing only completion.** Dedicated tests are required for error and cancel paths because they run separate cleanup branches.

## 14. Extension Exercises

Complete the following tasks:

1. Write `TestCursor` with counters for both open and close calls.
2. Use `Flux.usingWhen` to emit 20 rows of data.
3. Use `take(5)` to simulate a consumer needing only five rows; verify the cancel cleanup branch runs.
4. Create a source emitting an error after the seventh row; verify error cleanup runs.
5. Let the source complete normally; verify complete cleanup runs.
6. Replace synchronous cleanup with a delayed publisher and use a sink/latch to verify asynchronous cleanup completes.
7. Call `dispose()` on a `Flux.interval` subscription; observe `SignalType.CANCEL` in `doFinally`.
8. Write `StepVerifier` tests for all three cases: complete, error, and cancel.
9. Verify the resource closes exactly once with no detached secondary subscriptions.
10. Document cancellation limitations if the real resource is a blocking call that cannot stop immediately.

Answer these questions:

- Why is cancellation not equivalent to `onComplete`?
- When should you use `using` versus `usingWhen`?
- Why is `doFinally` suited for observation rather than replacing a cleanup publisher?
- How can you prove a resource is closed after a client cancels a response?
- Why must complete, error, and cancel be tested separately?
- Which blocking tasks may keep running after their subscription has been cancelled?

The exercise is complete when cleanup is verified on all three termination paths, resources are neither leaked nor closed repeatedly, and tests can catch cases where cancellation fails to propagate to the right source.
