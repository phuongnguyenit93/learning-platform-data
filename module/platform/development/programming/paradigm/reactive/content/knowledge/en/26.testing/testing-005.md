# Testing Unsubscription and Resource Cleanup

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` manage asynchronous data under the `Publisher–Subscriber` contract. A Subscriber can cancel a `Subscription` when it no longer needs data—for instance, a user closes a page, an HTTP request times out, or an operator such as `take` has received enough elements. Cancellation is a normal part of the reactive lifecycle, so pipelines must release listeners, timers, connections, file handles, buffers, and background work when a subscription ends this way.

Tests that verify only emitted values and `onComplete`/`onError` are not enough. A pipeline might return the right data yet still leave subscriptions open, hold onto resources, or keep running work after the caller has gone away. This lesson explains how to test cancellation signals, verify they propagate upstream, and ensure cleanup runs properly across completion, error, and cancel paths.

## 1. Cancellation Is a Separate Control Signal

In Reactive Streams, a Subscriber cancels by calling `Subscription.cancel()`. After cancellation, the Publisher is expected to stop emitting signals for that subscription and release associated resources if possible.

Cancellation differs from the other two termination paths:

| Signal | Who Initiates? | Meaning | Does Subscriber Receive a Terminal Signal? |
|---|---|---|---|
| `onComplete` | Publisher | Source completed normally | Yes |
| `onError` | Publisher | Source terminated due to error | Yes |
| `cancel()` | Subscriber | Downstream no longer needs data | No `onComplete` or `onError` solely due to cancel |

Cancellation is a cooperative request. A contract-compliant Publisher stops emitting data after receiving cancel, though a blocking task or external API might not stop instantaneously. Therefore, test both that the cancel signal propagates and the actual behavior of the underlying resource or task.

Cancellation also does not mean rolling back an already committed side effect. If the server has already written to a database before the client cancels the request, a cancelled subscription cannot automatically undo that transaction. Business rollback requires a separate transaction or compensating action.

## 2. Situations That Commonly Trigger Cancellation

Cancellation can arise in many normal scenarios:

- An HTTP client closes the connection or a user leaves the page.
- `timeout` expires and cancels upstream.
- `take(n)` has received the required number of elements.
- `takeUntil` receives a stop signal.
- A subscriber explicitly calls `dispose()` on a Reactor `Disposable` or RxJava adapter.
- An upstream pipeline cancels because demand vanished or another branch decided the outcome.
- The application shuts down while streams are still active.

For example, `take(3)` needs only three elements:

```java
Flux<Long> firstThree = Flux.interval(Duration.ofMillis(100))
    .take(3);
```

After receiving the third element, `take` completes downstream and cancels the upstream subscription. The interval source does not need to keep emitting remaining ticks for that subscription.

## 3. Observing Cancellation with doOnCancel and doFinally

Reactor provides lifecycle observation callbacks:

```java
Flux<Event> events = eventSource()
    .doOnCancel(() -> metrics.increment("events.cancelled"))
    .doFinally(signal -> log.info("Event stream ended: {}", signal));
```

`doOnCancel` runs only when the subscription is cancelled. `doFinally` runs after the stream ends via completion, error, or cancellation; the `SignalType` parameter indicates the termination kind.

| Operator | Complete | Error | Cancel | Purpose |
|---|---:|---:|---:|---|
| `doOnComplete` | Yes | No | No | Observe normal completion |
| `doOnError` | No | Yes | No | Observe errors |
| `doOnCancel` | No | No | Yes | Observe cancellation requests |
| `doFinally` | Yes | Yes | Yes | Record every termination path |

Do not use `doOnComplete` as the sole cleanup callback if a resource must also close on error or cancel. `doFinally` suits short, synchronous cleanup such as stopping a timer or recording metrics. For resources with asynchronous close APIs, use `usingWhen` so Reactor manages the cleanup Publisher.

## 4. Testing Cancellation with StepVerifier

`StepVerifier` has a `thenCancel()` step to cancel the subscription at a chosen point. You can combine it with a counter to confirm the callback runs:

```java
AtomicInteger cancelCount = new AtomicInteger();
AtomicReference<SignalType> finalSignal = new AtomicReference<>();

Flux<Long> source = Flux.interval(Duration.ofMillis(100))
    .doOnCancel(cancelCount::incrementAndGet)
    .doFinally(finalSignal::set);

StepVerifier.create(source)
    .expectSubscription()
    .expectNext(0L)
    .thenCancel()
    .verify();

assertEquals(1, cancelCount.get());
assertEquals(SignalType.CANCEL, finalSignal.get());
```

The test receives the first tick and then actively cancels. Two assertions verify that cancellation reached the `doOnCancel` placement and that `doFinally` recorded `SignalType.CANCEL`.

If you need to test time, use virtual time instead of `Thread.sleep`:

```java
AtomicInteger cancelCount = new AtomicInteger();

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .doOnCancel(cancelCount::incrementAndGet)
    )
    .expectSubscription()
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(0L)
    .thenCancel()
    .verify();

assertEquals(1, cancelCount.get());
```

The supplier passed to `withVirtualTime` creates the pipeline in a virtual scheduler environment. This keeps the test fast and repeatable while avoiding dependence on test-machine delays.

## 5. Verifying Cancellation Propagates Upstream

An operator or adapter might receive cancellation from downstream yet fail to forward it properly to the source if an integration bug exists. Reactor Test provides `TestPublisher` to inspect subscribe, request, and cancel events.

```java
TestPublisher<Integer> upstream = TestPublisher.create();
AtomicInteger cancelled = new AtomicInteger();

Flux<Integer> pipeline = upstream.flux()
    .doOnCancel(cancelled::incrementAndGet)
    .map(value -> value * 10);

StepVerifier.create(pipeline)
    .expectSubscription()
    .then(() -> upstream.assertWasSubscribed())
    .thenCancel()
    .verify();

upstream.assertCancelled();
assertEquals(1, cancelled.get());
```

`TestPublisher.assertCancelled()` confirms that the test source received cancellation. This is especially helpful when the pipeline contains custom operators, callback adapters, or application-written Publisher wrappers.

With a real external source, verify the equivalent action: the listener was removed, the HTTP request was aborted, the consumer stopped fetching, or the task received a stop signal. `TestPublisher` proves the contract between Publishers in a test; it does not prove that a remote server rolled back or stopped side effects.

## 6. Managing Synchronous Resources with using

When a resource is created per subscription and has a synchronous cleanup operation, use `using` to tie resource lifecycle to the Publisher:

```java
Mono<String> read = Mono.using(
    Resource::open,
    resource -> resource.read(),
    Resource::close
);
```

The supplier creates the resource upon subscription; the second function uses the resource and returns a Publisher; the cleanup function is called when the Publisher terminates or is cancelled. Each subscription gets its own resource scope.

Example testing cleanup on cancel:

```java
AtomicInteger opened = new AtomicInteger();
AtomicInteger closed = new AtomicInteger();

Mono<String> operation = Mono.using(
    () -> {
        opened.incrementAndGet();
        return new Resource();
    },
    resource -> Mono.<String>never(),
    resource -> {
        resource.close();
        closed.incrementAndGet();
    }
);

StepVerifier.create(operation)
    .expectSubscription()
    .thenCancel()
    .verify();

assertEquals(1, opened.get());
assertEquals(1, closed.get());
```

The inner Publisher is `Mono.never()`, so it does not complete or error on its own. The test cancels the subscription and verifies that the resource was opened once and closed once.

If the resource needs to be closed asynchronously, `using` cannot await a cleanup Publisher. In that case, use `usingWhen`.

## 7. Managing Asynchronous Cleanup with usingWhen

`usingWhen` lets you define separate cleanup Publishers for all three termination paths: complete, error, and cancel.

```java
Mono<Result> result = Mono.usingWhen(
    connectionFactory.create(),
    connection -> connection.query(sql),
    connection -> connection.close(),
    (connection, error) ->
        connection.rollback().then(connection.close()),
    connection ->
        connection.rollback().then(connection.close())
);
```

In the example, a connection is acquired per subscription. When the query completes normally, the connection is closed. When the query fails or downstream cancels, the transaction is rolled back and then the connection is closed. The cleanup functions return a `Publisher`, so Reactor can coordinate asynchronous cleanup work.

Example testing cleanup on the cancel path:

```java
AtomicInteger cancelCleanup = new AtomicInteger();

Mono<String> operation = Mono.usingWhen(
    Mono.fromSupplier(Resource::new),
    resource -> Mono.<String>never(),
    resource -> Mono.fromRunnable(resource::close),
    (resource, error) -> Mono.fromRunnable(resource::close),
    resource -> Mono.fromRunnable(() -> {
        resource.close();
        cancelCleanup.incrementAndGet();
    })
);

StepVerifier.create(operation)
    .expectSubscription()
    .thenCancel()
    .verify();

assertEquals(1, cancelCleanup.get());
```

The example uses synchronous cleanup Publishers to check the cancellation branch. For truly asynchronous cleanup, verify that the cleanup Publisher finishes using an appropriate signal or latch in the test; do not assume calling `cancel()` means remote closing has finished immediately.

## 8. Testing Complete, Error, and Cancel Paths Separately

A proper resource scope needs cleanup across all three cases. You can create three independent tests to avoid mixing up termination paths:

```java
// Complete: cleanup runs when the source completes normally.
StepVerifier.create(resourceOperation(Mono.just("ok")))
    .expectNext("ok")
    .verifyComplete();

// Error: cleanup runs when the source emits an error.
StepVerifier.create(resourceOperation(
        Mono.error(new IllegalStateException("failed"))
    ))
    .expectErrorMessage("failed")
    .verify();

// Cancel: cleanup runs when downstream cancels.
StepVerifier.create(resourceOperation(Mono.never()))
    .expectSubscription()
    .thenCancel()
    .verify();
```

`resourceOperation` in the example is a test factory creating a Publisher with `using` or `usingWhen` and recording cleanup counts. Each test should initialize fresh resources and counters so state is not shared across cases.

Assertions should check:

- The resource was created the expected number of times.
- The corresponding cleanup was called once per resource.
- Complete/error/cancel cleanups did not invoke the wrong branch.
- The original error remains diagnosable even if cleanup also fails.
- No listeners, timers, subscriptions, or connections remain held after the test finishes.

## 9. Testing Elements Discarded on Cancel or Filtering

An element may have been emitted by upstream without reaching the final `doOnNext` of the pipeline. For example, `filter` drops non-matching elements. For resources like pooled buffers, dropped elements must be cleaned up by operators that support discard hooks.

```java
AtomicInteger discarded = new AtomicInteger();

Flux<Integer> values = Flux.range(1, 6)
    .filter(value -> value % 2 == 0)
    .doOnDiscard(Integer.class, value -> discarded.incrementAndGet());

StepVerifier.create(values)
    .expectNext(2, 4, 6)
    .verifyComplete();

assertEquals(3, discarded.get());
```

`doOnDiscard` must be placed downstream of operators that can discard and applies only to operators with discard support. In an application, the callback might call `release()` on a `DataBuffer` or `ByteBuf` if the pipeline owns that element. Do not treat the discard hook as a general callback for every element not observed downstream.

For internal operator queues, cancellation can cause prefetched elements to be discarded. Check the discard support of the specific operator and Reactor version you are using. Do not rely on the assumption that every queue invokes the hook identically.

## 10. Cleanup Must Be Safe Under Races Between Cancel and Terminal Signals

Cancellation can happen close to the moment a source completes or errors. When a terminal signal wins the race, the corresponding cleanup path may be complete/error rather than cancel. Do not write tests based on random timing that expect a specific branch to always run.

Use a test source capable of controlling signals:

```java
TestPublisher<String> source = TestPublisher.create();
AtomicInteger completed = new AtomicInteger();
AtomicInteger cancelled = new AtomicInteger();

Flux<String> pipeline = source.flux()
    .doOnComplete(completed::incrementAndGet)
    .doOnCancel(cancelled::incrementAndGet);

StepVerifier.create(pipeline)
    .then(() -> source.next("value"))
    .expectNext("value")
    .thenCancel()
    .verify();

assertEquals(0, completed.get());
assertEquals(1, cancelled.get());
```

The test actively emits one element and then cancels before the source completes. Thus, the cancellation path is deterministic. Another test can call `source.complete()` to verify the completion branch.

Cleanup should be guarded against releasing the same resource twice if multiple control paths could request cleanup. The best approach remains delegating ownership to a lifecycle mechanism such as `using`/`usingWhen`, rather than manually wiring several independent cleanup callbacks.

## 11. Blocking Resources Do Not Necessarily Stop Immediately on Cancel

Cancelling a subscription cannot force every blocking API to stop instantaneously. A synchronous JDBC call, blocking file read, or legacy library may keep running until the API returns or its own timeout expires.

For instance, moving a blocking call onto bounded elastic prevents blocking the event loop:

```java
Mono<Result> result = Mono.fromCallable(() -> legacyClient.call())
    .subscribeOn(Schedulers.boundedElastic());
```

This does not automatically guarantee `legacyClient.call()` can be interrupted when the subscription is cancelled. You need client timeouts/socket timeouts, an interrupt/cancel-aware API if available, or closing the underlying resource according to the library's contract. Do not assume that `doOnCancel` running means the blocking task has stopped.

With reactive HTTP such as WebClient, cancellation can propagate down to the connector to stop reading or abort the request. However, the remote server may have already executed side effects before detecting the disconnect. Client tests should verify that the request is cancelled and local resources are freed; server tests should verify disconnect handling separately.

## 12. Testing Cleanup Failures

Cleanup can also fail: closing a connection returns an error, rollback fails, or deleting a temporary file is denied. Do not silently ignore these errors.

With synchronous cleanup in `using`, if cleanup throws an exception, the error can affect the Publisher's terminal signal. With `usingWhen`, the cleanup Publisher can emit an error; define how to log, record metrics, retry cleanup if safe, or route the resource to a recovery workflow.

Several principles:

- Preserve the primary error cause alongside cleanup failure details for diagnosis.
- Do not retry cleanup operations infinitely.
- Cleanup must have a timeout if it depends on a network or external service.
- Do not mark a resource as released if the close operation has not succeeded.
- Have a mechanism to detect leaked resources or open transactions after tests.

Tests for cleanup failures should verify observable signals according to the semantics of the API in use, rather than checking only that the callback ran. For stateful resources, inspect the actual closed/rolled-back state.

## 13. Cleaning Up Hot-Source Listeners and Callbacks

When wrapping a callback API with `Flux.create` or `Mono.create`, register the listener upon subscription and unregister it upon cancel/dispose:

```java
Flux<SensorReading> readings = Flux.create(sink -> {
    SensorListener listener = sink::next;
    sensor.register(listener);

    sink.onDispose(() -> sensor.unregister(listener));
});
```

`onDispose` runs when the sink is disposed due to cancellation or termination; it is suitable for synchronous listener removal. If unregistration is asynchronous, switch to a resource-cleanup pattern that returns a Publisher or manage the lifecycle at the corresponding integration layer.

Testing the listener:

```java
AtomicInteger registered = new AtomicInteger();
AtomicInteger unregistered = new AtomicInteger();

Flux<SensorReading> readings = Flux.create(sink -> {
    registered.incrementAndGet();
    sink.onDispose(unregistered::incrementAndGet);
});

StepVerifier.create(readings)
    .expectSubscription()
    .thenCancel()
    .verify();

assertEquals(1, registered.get());
assertEquals(1, unregistered.get());
```

In real tests, replace counters with a fake sensor that can verify the exact listener instance was registered and removed. Also test source completion and error cases so listeners are not left behind.

## 14. Checklist for Testing Cancellation and Resource Cleanup

Before considering a pipeline safe, check:

1. Which scenarios trigger cancel: caller, timeout, `take`, disconnect, or shutdown?
2. Does cancellation propagate to the source Publisher or callback adapter?
3. Where are listeners, timers, tasks, connections, and resource scopes closed?
4. Does cleanup run across complete, error, and cancel, or only on one path?
5. Do synchronous resources use `using`, and asynchronous cleanups use `usingWhen` where appropriate?
6. Are elements filtered/dropped/discarded or remaining in queues properly released?
7. Is there any risk of double release or repeated cleanup?
8. Do blocking tasks have their own timeouts or stopping mechanisms?
9. Are cleanup errors observed and handled?
10. Do tests use `StepVerifier`, `TestPublisher`, and virtual time to control signals deterministically?
11. Do tests verify resource state after cancellation, not merely that a callback ran?
12. Are there dedicated tests for races, disconnects, and shutdown while work is active?

Cancellation is a normal termination path of a reactive pipeline and must be tested just like completion and errors. `StepVerifier.thenCancel()` helps actively trigger cancellation; `TestPublisher` verifies cancellation propagation upstream; `doOnCancel` and `doFinally` observe signals; `using` and `usingWhen` tie cleanup to the subscription lifecycle. When you also verify discards, listeners, blocking tasks, and cleanup errors, you can catch resource leaks early and prevent work from continuing after downstream no longer needs data.
