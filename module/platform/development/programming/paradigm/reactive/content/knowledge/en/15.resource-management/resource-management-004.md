# Handling Completion, Errors, and Cancellation Separately

A reactive pipeline can terminate in multiple ways: the source emits all data and completes, a processing step emits an error, or the consumer no longer needs the result and cancels the subscription. All three cases end the consumption lifecycle, yet their business meanings and the actions required upon termination can differ. For example, a transaction may commit on completion and roll back on error or cancellation; a metric counter needs to record the termination type; a file or connection must be closed regardless of which branch the pipeline takes.

In Reactor, hooks such as **doOnComplete**, **doOnError**, **doOnCancel**, and **doFinally** let you observe each termination type. When you need to manage resources bound to a subscription, **using** and **usingWhen** provide a more suitable structure for acquiring and releasing resources. Choosing the right tool prevents resource leaks, avoids treating cancellation as an error, and keeps cleanup operations from corrupting pipeline signals.

## 1. Three Ways of Ending Have Different Meanings

Reactive Streams has two terminal signals traveling from publisher to subscriber:

- **onComplete:** the publisher finishes normally with no further elements to emit.
- **onError(error):** the publisher terminates due to an error.

Cancellation flows in the opposite direction. The subscriber calls **cancel()** on the Subscription to request that data emission stop. Cancellation is not a terminal signal sent by the publisher to the subscriber; the subscriber has already requested to stop consuming and therefore does not receive onComplete just because it cancelled.

| Case | Who initiates it? | Signal or action | Typical handling required |
| --- | --- | --- | --- |
| Completion | Publisher | onComplete | Record success, commit transaction, close resource |
| Error | Publisher | onError(error) | Log error, roll back, release resource |
| Cancellation | Subscriber or downstream operator | cancel() propagated upstream | Stop stoppable work, roll back if appropriate, remove listener, close resource |

The three cases are mutually exclusive for a single subscription. After onComplete or onError, the publisher must not emit any further data. When a subscription is cancelled, the publisher must honor the request and stop emitting further signals to that subscriber. However, cancellation may arrive while a callback is running or an I/O operation has already been dispatched; it does not guarantee instantaneous interruption of in-progress work.

## 2. Dedicated Hooks for Each Termination Type

Reactor provides lifecycle-observation operators. They help log events, update metrics, or trigger lightweight actions tied to a specific signal.

| Operator | When invoked | Not invoked when |
| --- | --- | --- |
| doOnComplete | Publisher emits onComplete | Error or cancellation |
| doOnSuccess on Mono | Mono finishes successfully, with a value or empty | Error or cancellation |
| doOnError | Publisher emits onError | Normal completion or cancellation |
| doOnCancel | Subscription receives a cancellation request | Normal completion or error |
| doOnTerminate | Before onComplete or onError is forwarded downstream | Cancellation |
| doAfterTerminate | After onComplete or onError has been forwarded downstream | Cancellation |
| doFinally | After complete, error, or cancel | Does not miss any of these three termination types |

Example observing each branch separately:

~~~java
Flux<OrderEvent> observed = orderEvents
    .doOnComplete(() -> metrics.increment("orders.stream.completed"))
    .doOnError(error -> log.error("Order stream failed", error))
    .doOnCancel(() -> metrics.increment("orders.stream.cancelled"))
    .doFinally(signal -> log.debug("Order stream ended: {}", signal));
~~~

doOnComplete records only normal completion. doOnError receives the exception to log or classify the failure. doOnCancel observes only cancellation requests. doFinally receives a SignalType indicating whether it ended via ON_COMPLETE, ON_ERROR, or CANCEL.

Hooks are placed at a specific position in the pipeline and observe signals at that position. Hook ordering therefore matters. An operator upstream of take(1) can observe upstream cancellation, whereas an operator downstream of take(1) observes downstream completion:

~~~java
Flux<Long> result = Flux.interval(Duration.ofMillis(100))
    .doFinally(signal -> log.info("Upstream: {}", signal))
    .take(1)
    .doFinally(signal -> log.info("Downstream: {}", signal));
~~~

Upon receiving one element, take(1) completes downstream and cancels upstream because it needs no further elements. The hook above take may receive CANCEL; the hook below observes ON_COMPLETE. The same pipeline can therefore exhibit two different lifecycle perspectives.

## 3. Distinguishing Observation Hooks from Resource Cleanup

Hooks like doOnComplete, doOnError, doOnCancel, and doFinally are useful for observing or performing lightweight synchronous actions. However, they do not manage resource ownership on their own. If a connection is opened before creating the publisher and closed inside a hook, bugs can occur when the publisher is never subscribed to, is subscribed to multiple times, or is cancelled mid-stream.

Pattern to avoid:

~~~java
Connection connection = connectionFactory.open();

return Flux.from(connection.readRows())
    .doFinally(signal -> connection.close());
~~~

The connection is opened as soon as the method executes, even if the caller never subscribes to the returned publisher. If the publisher is subscribed to multiple times, subscriptions may share the same connection. If cleanup is not properly bound to the resource lifecycle, the connection may be closed too early or never closed.

A useful rule of thumb:

- Use hooks to record signals, update metrics, or run short actions that do not own complex resources.
- Use using when a resource is created synchronously per subscription and cleanup is also synchronous.
- Use usingWhen when resource creation or cleanup is asynchronous, such as reactive sessions or connections.

Do not use doFinally to wait for an asynchronous cleanup operation. The doFinally callback is synchronous and does not return a cleanup publisher for Reactor to compose. If closing the resource requires I/O or awaiting completion, use usingWhen.

## 4. Using doFinally to Observe Every Termination Type

doFinally takes a callback receiving SignalType. It is useful when the same observation action must run after complete, error, and cancel, such as releasing a synchronous permit or recording subscription duration.

~~~java
AtomicLong startedAt = new AtomicLong();

Flux<Result> results = source
    .doOnSubscribe(subscription -> startedAt.set(System.nanoTime()))
    .doFinally(signal -> {
        long elapsed = System.nanoTime() - startedAt.get();
        metrics.record("pipeline.duration.nanos", elapsed);
        metrics.increment("pipeline.termination." + signal.name());
    });
~~~

This snippet illustrates duration and termination-type metrics. For a publisher subscribed to concurrently multiple times, do not use a single shared mutable variable like AtomicLong across all subscriptions because the start timestamp can be overwritten. Keep state per subscription, or use a dedicated context object for each subscription.

doFinally runs after the terminal signal has been forwarded downstream; on cancellation, it runs after the cancellation request has been processed at that operator's position. Therefore, if downstream needs to see updated state before receiving complete/error, choose a pre-terminal hook such as doOnComplete or doOnError as appropriate. If you only need to observe overall termination, doFinally is usually suitable.

doFinally does not replace cleanup that can fail or needs to be asynchronous. A long, blocking, or exception-throwing callback can affect the thread processing signals and make secondary errors hard to observe. Keep hooks short and non-blocking, and use resource-management abstractions for actual open/close work.

## 5. Using using for Synchronous Resources

using binds one resource to one subscription. Reactor invokes the resource supplier to create the resource, invokes the source supplier to create the publisher using the resource, and then invokes cleanup when the publisher completes, errors, or is cancelled.

~~~java
Flux<Row> rows = Flux.using(
    () -> cursorRepository.openCursor(query),
    cursor -> cursor.readRows(),
    Cursor::close
);
~~~

The example assumes openCursor creates a cursor synchronously, readRows returns Flux<Row>, and close releases the cursor synchronously. Each subscription creates a dedicated cursor; cleanup is bound to the lifecycle of the publisher using that cursor.

This solves two problems:

1. The resource is created only when a subscription occurs, rather than being opened as soon as the pipeline is declared.
2. Cleanup is invoked on the complete, error, and cancel paths, so the caller does not have to wire three separate hooks manually.

If creating the cursor can throw an exception, the initialization error is propagated as the subscription's error; the source supplier is not called when there is no resource to use. If synchronous cleanup can block, consider where it executes so it does not block the event loop.

### using Does Not Make Blocking Operations Non-Blocking

using manages the resource lifecycle; it does not change the nature of the API. If openCursor, readRows, or close is blocking, the pipeline can still block threads. Isolate all blocking operations at an appropriate boundary, typically with subscribeOn(Schedulers.boundedElastic()) for blocking sources, and avoid running blocking cleanup on the event loop.

## 6. Using usingWhen for Asynchronous Resources

Some resources must be opened or closed via a publisher, such as an R2DBC connection, reactive session, or asynchronous transaction. usingWhen lets you define separate cleanup publishers for three cases:

- asyncComplete: cleanup when the source completes normally.
- asyncError: cleanup when the source emits an error; the callback receives both the resource and the original error.
- asyncCancel: cleanup when the subscription is cancelled.

Example managing a session:

~~~java
Flux<Row> rows = Flux.usingWhen(
    sessionFactory.open(),
    session -> session.query(sql),
    Session::close,
    (session, error) -> session.close(),
    Session::close
);
~~~

The example assumes open() returns Publisher<Session>, query returns a publisher of data rows, and close() returns a publisher that completes when the session closes. Each termination branch uses the corresponding reactive cleanup. In the simple example, all three branches close the session; in a transaction, complete might commit and then close, while error/cancel might roll back and then close.

Transaction example:

~~~java
Flux<Row> rows = Flux.usingWhen(
    connectionFactory.create(),
    connection -> connection.query(sql),
    connection -> connection.commit().then(connection.close()),
    (connection, error) ->
        connection.rollback().then(connection.close()),
    connection ->
        connection.rollback().then(connection.close())
);
~~~

This is an illustrative pattern assuming commit, rollback, and close return completing publishers. In a real application, ensure the connection is still closed if commit or rollback fails; define how cleanup errors combine with the original error, set cleanup timeouts, and add metrics/alerts when resource release fails. Do not let a rollback failure leave a connection behind without closing or reclaiming it.

usingWhen coordinates asynchronous cleanup per termination branch and ties it to the resource lifecycle. Because cleanup may take time, the source's termination signal is coordinated with cleanup according to the operator's semantics. When cancellation occurs, downstream has already requested to stop consuming and thus does not receive a substitute onComplete; the cancellation cleanup branch still needs to run and be tested separately.

## 7. Handling Cleanup Errors

Cleanup is also an operation that can fail. For instance, closing a connection may hit a network error; writing an audit log may fail to reach storage; rolling back may fail because the connection was lost.

When cleanup fails, define a policy:

- If the source completed but cleanup failed, should the application treat the whole operation as failed?
- If the source already failed and cleanup also failed, which error is primary and which is recorded additionally?
- If cancellation occurred, where will a cleanup failure be observed and alerted since downstream no longer receives terminal signals?
- Should cleanup be retried, and is retrying safe/idempotent?
- Is there a timeout mechanism so cleanup does not hang indefinitely?

Do not silently ignore important cleanup errors. With connection pools, failing to close or return a connection can leak slots and exhaust the pool. With transactions, rollback failures must be recorded because data state may be uncertain. Use logging/metrics with a correlation ID to link cleanup errors to the subscription and original business operation.

With usingWhen, cleanup publishers must be designed to complete in bounded time and handle errors explicitly. If you need to preserve the original error alongside the cleanup error, use appropriate error representation or logging rather than accidentally overwriting root-cause details.

## 8. Cancellation Does Not Mean Error

When a consumer calls dispose() or the framework cancels a subscription, doOnCancel and doFinally(CANCEL) can observe the cancellation. doOnError does not run merely because of cancellation; cancellation is not an exception.

~~~java
Disposable subscription = Flux.interval(Duration.ofSeconds(1))
    .doOnCancel(() -> log.info("Consumer no longer needs data"))
    .doFinally(signal -> log.info("Source ended: {}", signal))
    .subscribe(this::handleTick);

// When the component ends its lifecycle:
subscription.dispose();
~~~

For long-lived streams owned by a component itself, keep the Disposable and dispose it when the component no longer needs data. For requests managed by Spring WebFlux, usually return the publisher so the framework propagates cancellation when the client disconnects. Do not manually subscribe inside a service just to start execution, because that detached subscription may outlive the request and no longer be managed by the caller.

Cancellation also does not guarantee undoing side effects already sent to another system. If a payment request has reached the server, the client cancelling its wait for the response does not mean the payment rolled back. For operations with side effects, use idempotency keys, status queries, or business compensation workflows.

## 9. The take Operator: Downstream Completes, Upstream Is Cancelled

An easily confused case is a downstream operator completing on its own after receiving enough data. Example:

~~~java
Flux<Long> firstTick = Flux.interval(Duration.ofSeconds(1))
    .doOnCancel(() -> log.info("Interval was cancelled"))
    .take(1)
    .doOnComplete(() -> log.info("Consumer received one tick"));
~~~

After the first element, take(1) emits onComplete downstream and cancels the upstream subscription to prevent subsequent ticks. Consequently, the same stream can observe cancellation on the source side and completion on the consumer side.

This matters for resource management: a resource attached to the source must be released when take cancels upstream, even though the final consumer sees normal completion. using and usingWhen tie cleanup to the source lifecycle rather than relying solely on the terminal signal received by the final subscriber.

## 10. Do Not Use doOnComplete/doOnError to Replace Unified Cleanup

If you close a resource only in doOnComplete, the resource can leak when the publisher emits an error or is cancelled. If you close only in doOnError, the resource leaks on normal completion or cancellation. Repeating the same cleanup call across all three hooks makes it easy to miss a branch or invoke cleanup multiple times when logic grows complex.

Pattern to avoid:

~~~java
return source
    .doOnComplete(resource::close)
    .doOnError(error -> resource.close())
    .doOnCancel(resource::close);
~~~

This pattern also risks close() throwing an exception or running on an inappropriate thread. If the resource is created per subscription, let using or usingWhen manage ownership and cleanup. Use individual hooks only when per-termination-type observation actions are needed.

## 11. Cleaning Up Discarded Elements in the Pipeline

Beyond cleaning up the overall subscription resource, certain operators can discard prefetched or buffered elements when cancellation, filtering, or stream switching occurs. If each element holds its own resource, such as a reference-counted payload buffer or an object needing release, consider the doOnDiscard hook at an appropriate position.

~~~java
Flux<Payload> payloads = source
    .filter(Payload::isValid)
    .doOnDiscard(Payload.class, Payload::release);
~~~

The example assumes Payload has a release() method and operators along the path support the discard hook per Reactor's semantics. doOnDiscard is not a general cleanup mechanism for every object; it only handles elements discarded by supporting operators and notified through the discard mechanism. Check which operators support this hook and avoid releasing an object still owned by another consumer.

## 12. Testing Each Termination Type

A thorough test suite must verify observation and cleanup actions for complete, error, and cancel. StepVerifier lets you drive terminal signals; AtomicBoolean or counters can verify that hooks ran.

### Testing Completion

~~~java
AtomicBoolean completed = new AtomicBoolean();
AtomicReference<SignalType> finalSignal = new AtomicReference<>();

Flux<Integer> source = Flux.just(1, 2)
    .doOnComplete(() -> completed.set(true))
    .doFinally(finalSignal::set);

StepVerifier.create(source)
    .expectNext(1, 2)
    .verifyComplete();

assertTrue(completed.get());
assertEquals(SignalType.ON_COMPLETE, finalSignal.get());
~~~

### Testing Error

~~~java
AtomicBoolean failed = new AtomicBoolean();
AtomicReference<SignalType> finalSignal = new AtomicReference<>();

Flux<Integer> source = Flux.<Integer>error(
        new IllegalStateException("storage unavailable"))
    .doOnError(error -> failed.set(true))
    .doFinally(finalSignal::set);

StepVerifier.create(source)
    .expectError(IllegalStateException.class)
    .verify();

assertTrue(failed.get());
assertEquals(SignalType.ON_ERROR, finalSignal.get());
~~~

### Testing Cancellation

~~~java
AtomicBoolean cancelled = new AtomicBoolean();
AtomicReference<SignalType> finalSignal = new AtomicReference<>();

Flux<Long> source = Flux.interval(Duration.ofSeconds(1))
    .doOnCancel(() -> cancelled.set(true))
    .doFinally(finalSignal::set);

StepVerifier.create(source)
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
assertEquals(SignalType.CANCEL, finalSignal.get());
~~~

These examples assume Reactor, Reactor Test, JUnit assertions, and required Java types are imported. Do not use Thread.sleep to wait for cancellation; thenCancel drives cancellation in tests. For timers, use withVirtualTime to test timing without depending on machine speed.

### Testing That using Releases Resources

You can verify cleanup is called on completion, error, and cancellation. Example testing cancellation:

~~~java
AtomicBoolean closed = new AtomicBoolean();

class TestResource {
    void close() {
        closed.set(true);
    }
}

StepVerifier.withVirtualTime(() ->
    Flux.using(
        TestResource::new,
        resource -> Flux.interval(Duration.ofSeconds(1)),
        TestResource::close
    )
)
    .thenCancel()
    .verify();

assertTrue(closed.get());
~~~

The timer source is created inside the withVirtualTime supplier so the virtual scheduler is installed before the publisher creates the timer. The snippet highlights cleanup on cancel; write separate tests for complete and error to verify all three branches. With usingWhen, test that the corresponding cleanup publisher is subscribed to and completes, and also test cleanup failure cases.

## 13. Checklist for Choosing Hooks and Resource Operators

| Need | Tool to consider |
| --- | --- |
| Observe only normal completion | doOnComplete, or doOnSuccess for Mono |
| Observe error with exception | doOnError |
| Observe cancellation request | doOnCancel |
| Observe all termination types | doFinally |
| Action after complete/error, cancel not needed | doAfterTerminate |
| Create and close synchronous resource per subscription | using |
| Create and clean up asynchronous resource | usingWhen |
| Release elements discarded by supporting operators | doOnDiscard |

Before implementing, determine:

1. Who owns the resource and the subscription?
2. Is the resource created at assembly time or at subscribe time?
3. How should cleanup run on complete, error, and cancel?
4. Is cleanup synchronous or asynchronous? Is it blocking?
5. Can cleanup fail, time out, or need retries?
6. Can cancellation arrive while a callback or I/O is executing?
7. Are there discarded elements requiring separate release?
8. Do tests verify all three branches and cleanup failures?

## 14. Common Mistakes

- **Treating cancellation as onError:** cancel is a request from the subscriber, not a terminal exception.
- **Cleaning up only in doOnComplete:** resources can leak on error or cancellation.
- **Cleaning up only in doOnError:** misses normal completion and cancellation.
- **Using doFinally for asynchronous cleanup:** the callback does not return a publisher to await closing; use usingWhen.
- **Opening resources before subscription:** the publisher may never be subscribed to or may be subscribed to multiple times; create resources inside using/usingWhen.
- **Sharing a single mutable resource across multiple subscriptions:** one subscription may close the resource while another is still using it.
- **Assuming dispose interrupts an active callback:** cancellation does not automatically interrupt threads or roll back dispatched I/O.
- **Not checking cleanup errors:** connections or transactions may be left in an unclear state.
- **Confusing downstream complete with upstream complete:** operators like take can complete downstream after cancelling upstream.
- **Using doOnDiscard as cleanup for every object:** only elements discarded via supporting operators are handled by this hook.
- **Blocking the event loop in cleanup:** closing blocking resources on critical threads can stall other requests.

## 15. Key Takeaways for Lifecycle Management

Completion, error, and cancellation are three distinct branches of a subscription lifecycle. doOnComplete, doOnError, and doOnCancel observe each branch individually; doFinally observes all of them and reports the termination type. Hooks are suited for logging, metrics, and lightweight synchronous actions. When resources are created per subscription, using manages synchronous resources while usingWhen manages resources with asynchronous cleanup and lets you define separate complete, error, and cancel branches.

Bind resource ownership to the subscription, release it on every termination path, define how cleanup failures are handled, and test all three branches. In particular, cancellation is not rollback: side effects already sent to external systems require idempotency, reconciliation, or separate compensation mechanisms. A clear lifecycle design ensures Reactor pipelines remain correct when requests complete, encounter errors, or no longer have a consumer needing results.
