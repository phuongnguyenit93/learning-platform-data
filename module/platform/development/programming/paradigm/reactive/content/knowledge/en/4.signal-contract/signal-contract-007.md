# Cancelling a Subscription While Data or Signals Are Being Emitted

In Reactive Streams, a subscriber can stop receiving data by calling `cancel()` on its `Subscription`. In Reactor, the corresponding operation is typically performed via `Disposable.dispose()` or operators that automatically cancel the source such as `take`. Cancellation can occur when a user leaves a screen, an HTTP client closes the connection, the result is no longer needed, or another branch of execution has rendered the current work redundant.

Cancellation is part of the lifecycle contract, not a data signal. `cancel()` flows from the subscriber toward the publisher to request stopping emission; `onNext`, `onError`, and `onComplete` flow from the publisher to the subscriber. Therefore, cancellation differs from normal completion and differs from an error. Nor does it guarantee that an operation already sent to an external system can be rolled back. When designing a pipeline, determine who owns the subscription, which components cancellation propagates through, which resources must be released, and how to handle results arriving mid-flight.

## 1. Cancellation in the Reactive Streams lifecycle

After a subscriber subscribes, the publisher supplies a `Subscription`. The subscriber uses the subscription to request data with `request(n)` and can call `cancel()` when it no longer wants more elements. These two operations serve distinct purposes:

- `request(n)` regulates how many additional elements the subscriber wants to receive.
- `cancel()` requests ending consumption on that subscription.

The diagram below illustrates signal directions:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    participant Sub as Subscription
    P->>S: onSubscribe(subscription)
    S->>Sub: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    S->>Sub: cancel()
    Note over P: Stops emitting once cancellation is processed
```

`cancel()` is not a callback that the publisher sends back to the subscriber. Nor does the subscriber receive `onComplete` merely because it called cancel. It is a cancellation request propagated backward to the source. The publisher must honor cancellation and eventually stop emitting signals for that subscription, though stopping may not be instantaneous if a signal or piece of work started before the cancel request arrived.

In a system with multiple operators, cancellation generally propagates from downstream backward through the operator chain to upstream. Each operator may need to cancel the main source, inner publishers, or pending tasks. How effectively cancellation propagates depends on how the operators and data source implement the protocol.

## 2. Cancelling while data is being emitted

A common source of confusion is a subscriber calling `cancel()` while processing `onNext`. For example, a callback receives an order and discovers the user has closed the screen. The subscriber can request cancellation right inside the callback:

```java
Flux.range(1, 10)
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            request(1);
        }

        @Override
        protected void hookOnNext(Integer value) {
            process(value);

            if (value == 3) {
                cancel();
                return;
            }

            request(1);
        }
    });
```

The subscriber requests elements one by one. After processing value `3`, it calls `cancel()` and requests no more elements. The publisher is instructed to stop emitting further data for this subscription.

Cancellation is not equivalent to interrupting the current Java thread. If `process(value)` is running when another thread calls cancel, calling cancel does not forcibly abort that Java code. The currently executing callback must finish on its own; blocking work or external tasks stop only if the underlying API supports cancellation or has its own timeout/interruption mechanism. Therefore, do not rely on cancellation to cut across processing code that has no state-checking points.

### Races can occur between signals and cancellation

Publisher and subscriber may execute on different threads. When an `onNext` signal has already been emitted or is moving through a queue, a cancel request may arrive almost simultaneously. The subscriber must be designed to safely handle results arriving right around cancellation:

- Do not assume `cancel()` interrupts an already running callback.
- Do not perform non-repeatable side effects solely assuming cancel always arrives before the next signal.
- If a result arrives after the screen or request has ended, check lifecycle state before updating associated objects.
- Use immutable data or appropriate synchronization if cancellation and callbacks access shared mutable state.

Signals for a subscription are serialized under the Reactive Streams contract, but cancellation can be invoked from another thread and race with work in progress. Handling late results must still be accounted for in application logic.

## 3. Cancelling a subscription in Reactor

When using `subscribe` overloads, Reactor returns a `Disposable`. The caller can retain this handle and call `dispose()` when the consumer's lifecycle ends:

```java
Disposable subscription = eventSource
    .subscribe(
        event -> updateView(event),
        error -> showError(error)
    );

// Call when the component no longer needs events.
subscription.dispose();
```

`dispose()` requests cancellation of the subscription associated with that disposable. It fits long-lived event streams managed directly by a component, such as a screen listener or a background task tied to a session. The component must hold the handle in the proper lifecycle scope and call dispose when no longer in use.

Avoid creating a subscription inside a method and losing the `Disposable` if the work can run indefinitely. In that case, the application has no explicit handle left to cancel it. For a reactive endpoint managed by Spring WebFlux, controllers normally return `Mono` or `Flux` so the framework owns the subscription and ties cancellation to the request lifecycle; do not manually subscribe inside a controller/service to launch an orphaned stream.

### Using BaseSubscriber for conditional cancellation

`BaseSubscriber` lets you control demand and cancellation directly inside the subscriber:

```java
Flux.range(1, 100)
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            request(1);
        }

        @Override
        protected void hookOnNext(Integer value) {
            if (!shouldContinue(value)) {
                cancel();
                return;
            }

            process(value);
            request(1);
        }
    });
```

The example requests the next element only while the condition holds. Once the condition is no longer true, the subscriber cancels the subscription and requests no more. In production code, determine the ordering between checking the condition and executing side effects: if you must check before processing, place the check before `process` as shown. If processing work can fail, define how errors are propagated and cleaned up.

## 4. Operators that proactively cancel upstream

The application does not always have to call `dispose()` manually. Certain operators know when they have enough data and proactively cancel the upstream publisher.

| Operator or situation | Cancellation-related behavior |
| --- | --- |
| `take(n)` | After receiving at most `n` elements, downstream completes and the operator cancels upstream if the source is still active |
| `next()` | Converts a `Flux` into a `Mono` taking the first element; once an element is received, upstream no longer needs to emit |
| `timeout(...)` | When the deadline expires, the operator cancels the pending source and emits a timeout error or switches to a fallback publisher |
| `switchMap(...)` | When a new source value arrives, the previous inner publisher is cancelled to switch to the new inner publisher |
| Downstream cancellation of `flatMap` | Requests cancellation of the outer source and any active inner publishers |

Example of `take` limiting consumed elements:

```java
Flux.range(1, 100)
    .doOnCancel(() -> log("Upstream received cancel request"))
    .take(3)
    .subscribe(System.out::println);
```

The subscriber receives `1`, `2`, `3`. Then `take(3)` completes downstream and cancels upstream because the remaining elements are not needed. This limits work directly within the pipeline without keeping an external `Disposable` solely to count elements.

With `switchMap`, cancelling the old inner publisher is part of the semantics of switching to newer data. This is useful for autocomplete search: each time the user types a new character, search results from the previous query are no longer needed. However, if the inner publisher already sent a request to a server, cancelling the client-side subscription does not guarantee the server has stopped processing that request.

## 5. How does cancellation propagate through a pipeline?

A pipeline may consist of a source, multiple operators, and inner publishers:

```text
Source -> map -> flatMap -> filter -> Subscriber
```

When the final subscriber calls cancel, the cancellation request travels from downstream back to upstream. `filter` forwards the cancel request upstream; `flatMap` must stop receiving source elements and cancel active inner publishers; other operators clear internal queues or resources as appropriate.

With `flatMap`, multiple inner publishers may be running concurrently. Cancelling the downstream subscription requests stopping all associated branches. Still, an inner task that has already called a blocking library or sent an outbound message may continue if that library does not support cancellation. Distinguish between:

- **Reactive subscription cancellation:** stopping signal consumption through the subscription.
- **Internal task cancellation:** stopping computations, timers, or futures if the source has a corresponding mechanism.
- **I/O cancellation:** closing or aborting requests/responses at the client if the client supports it.
- **Side-effect reversal:** undoing changes that already occurred in external systems; cancellation by itself does not perform this.

A cancel request may propagate through multiple layers, yet its final effectiveness depends on each adapter. When integrating an HTTP client, database driver, or message broker, read its cancellation semantics and verify with tests rather than assuming every external operation can be aborted.

## 6. Cancellation differs from onComplete and onError

The three termination modes below have different meanings:

| Case | Who initiates? | Signal observed at downstream subscriber |
| --- | --- | --- |
| Normal completion | Publisher | `onComplete` |
| Error termination | Publisher | `onError(error)` |
| Cancellation | Subscriber or downstream operator | No `onComplete`/`onError` solely due to cancellation |

If a subscriber calls cancel, it should not wait for a completion callback or error callback to learn that it has cancelled. In Reactor, you can observe cancellation using hooks such as `doOnCancel` or `doFinally`.

```java
Flux<Long> ticks = Flux.interval(Duration.ofMillis(250))
    .doOnCancel(() -> log("Received cancel request"))
    .doFinally(signal -> log("Ended with: " + signal));

Disposable subscription = ticks.subscribe(this::handleTick);

// When the consumer lifecycle ends:
subscription.dispose();
```

`doOnCancel` observes only the cancellation branch. `doFinally` observes termination due to completion, error, or cancellation; `SignalType.CANCEL` indicates the pipeline ended due to cancellation. If you only need to release resources across all termination cases, `doFinally` may be suitable. If cleanup depends on the termination type, inspect `SignalType` or use an appropriate resource-management abstraction.

## 7. Releasing resources on cancellation

Cancellation is operationally meaningful when it helps release resources: closing files, connections, cursors, listeners, timers, or buffers. Do not assume every source automatically frees business resources properly; place cleanup where the resource is owned.

### Using `using` for synchronous resources

`Flux.using` manages a resource tied to a subscription. A supplier creates the resource, a function builds a publisher using the resource, and a cleanup consumer releases the resource when the stream terminates or is cancelled:

```java
Flux<Row> rows = Flux.using(
    connectionFactory::open,
    connection -> connection.readRows(),
    Connection::close
);
```

The example assumes `open`, `readRows`, and `close` are illustrative APIs. Each subscription owns the resource created for that subscription; cleanup is invoked when the publisher terminates or the subscription is cancelled according to `using` semantics. If cleanup is blocking, place it at an appropriate execution boundary so it does not block an event-loop thread.

### Asynchronous cleanup with `usingWhen`

If closing the resource is itself asynchronous, Reactor provides `usingWhen`. This abstraction lets you define cleanup publishers for completion, error, and cancellation branches. This is important for resources that must be released over I/O, such as reactive sessions or transactions. Asynchronous cleanup must be designed to complete and handle cleanup errors; do not assume cancelling the main stream will automatically wait on arbitrary cleanup work unless the application defines it.

### Choosing the right observation hook

| Hook | Use when | Limitations |
| --- | --- | --- |
| `doOnCancel` | Logging, metrics, or lightweight actions specifically for cancellation | Does not run on normal completion or error |
| `doFinally` | Recording all termination types: cancel, complete, error | Actions inside the hook should be short; do not use it to replace complex async cleanup |
| `using` | Owning a synchronous resource tied to a subscription | Cleanup is synchronous; watch out if closing is blocking |
| `usingWhen` | Owning a resource with reactive/async cleanup | Must define cleanup per termination type and handle cleanup errors |

Some operators may discard elements that were already prefetched or buffered when cancellation occurs. If discarded elements also own resources, consider the corresponding discard hook, such as `doOnDiscard`, and verify whether the operators in use support discard hooks. Not every cancelled element is automatically cleaned up the way the application intends.

## 8. Cancellation is not rollback

This boundary is especially important when a pipeline calls external services. Suppose an application sends a payment request and the client closes the connection before receiving the response. Cancellation can stop waiting for or consuming the response on the client, yet the server may have already received and processed the payment. Not receiving a response does not prove that the transaction did not happen.

For operations with side effects such as payments, order creation, sending emails, or writing data:

- Use an idempotency key or unique request ID if the API supports it.
- Have a status-query or reconciliation mechanism when the outcome is uncertain.
- Distinguish client-side timeout/cancellation from server-side processing state.
- Do not automatically retry a non-idempotent operation merely because the subscriber cancelled or received no response.
- If reversal is required, design explicit compensating business logic or transactions; `cancel()` does not replace that mechanism.

Cancellation is a request to stop consuming and can help abort work that is still abortable. It is not a distributed rollback command and cannot undo a side effect already accepted by another system.

## 9. Backpressure and cancellation solve two different problems

Backpressure regulates the rate of receiving data; cancellation terminates consumption. Both mechanisms can be used together, but neither can substitute for the other.

| Need | Appropriate mechanism |
| --- | --- |
| Consumer only wants a few more elements | Call `request(n)` |
| Consumer is slow and needs to limit in-flight data | Demand/backpressure with an appropriate buffer policy |
| Consumer already has enough data | Cancel upstream, e.g. via `take(n)` |
| Client disconnected or result is no longer needed | Cancellation/dispose |
| Source does not support demand | Adapter needs bounded buffer, drop/latest, or overload policy |

If a consumer is slow yet still needs all data, cancellation does not solve the problem; demand throttling or buffer/flow-control design is required. If a consumer no longer needs any data at all, continuing to request fewer elements keeps the source running unnecessarily; at that point, cancellation is needed.

## 10. Testing cancellation

Tests should verify both downstream behavior and that the cancellation request reaches the source. Reactor Test provides `StepVerifier.thenCancel()` to end a subscription via cancellation. It can be combined with virtual time when the source uses timers:

```java
AtomicBoolean cancelled = new AtomicBoolean();

StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1))
            .doOnCancel(() -> cancelled.set(true)))
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(0L)
    .thenCancel()
    .verify();

assertTrue(cancelled.get());
```

The example verifies that the source observes cancellation after the subscriber receives the first element. `withVirtualTime` allows testing timers without waiting a real second. In a project, import Reactor Test and your assertion library accordingly.

Beyond this basic test, check the following scenarios:

1. Cancelling before the source emits its first element.
2. Cancelling after one or more `onNext` signals.
3. Cancelling while an active callback is executing.
4. Downstream cancellation of `flatMap` while multiple inner publishers are active.
5. Whether `take(n)` or `timeout` cancels upstream as expected.
6. Resources are released on cancel, complete, and error.
7. Late results arriving after cancellation are safely ignored at the application layer.
8. Whether cancelling HTTP or database operations actually reaches the client/driver, and whether server-side side effects could already have occurred.

Do not use `Thread.sleep` to guess that cancellation has happened. Use `StepVerifier`, observation flags, fake publishers, or `doOnCancel` hooks to assert the event. For real I/O integrations, tests should verify the behavior of the adapter and target system within what is observable.

## 11. Workflow for designing cancellation in a pipeline

When building a long-lived or I/O-bound pipeline, clarify the following points before implementation:

| Design question | Decision required |
| --- | --- |
| Who owns the subscription? | Framework, caller, UI component, or background service? |
| When is the result no longer needed? | Client disconnects, user leaves screen, enough data received, or another branch fails |
| Who calls cancel/dispose? | Subscription owner or a terminating operator |
| Which components does cancellation pass through? | Operators, inner publishers, adapters, I/O clients, and sources |
| Which resources need cleanup? | Files, connections, cursors, listeners, timers, buffers, or sessions |
| Is cleanup blocking? | Choose the right execution boundary; never block the event-loop |
| Are there external side effects? | Define idempotency, status checks, and compensating business logic |
| How are late results handled? | Safely ignore, check lifecycle state, or persist state for reconciliation |
| Has it been tested? | Test cancel before/after onNext, races, cleanup, and adapters |

For long-lived event streams, hold the `Disposable` on the object that actually owns the lifecycle and dispose it when that object terminates. For reactive requests, return the publisher so the framework manages the subscription. For pipelines that self-terminate after a fixed amount of data, prefer operators such as `take`. For callback sources, ensure the adapter binds cancellation to listener removal or task cancellation if the source API supports it.

## 12. Common mistakes

- **Treating cancel as complete:** cancellation does not emit `onComplete` to the subscriber.
- **Expecting an error callback after cancelling:** cancel is a request to stop consuming, not a terminal error.
- **Assuming an in-flight callback is immediately interrupted:** `cancel()` does not automatically interrupt the current thread.
- **Not handling late results:** in-flight signals or work already started can race with a cancel request; the application layer must guard lifecycle state.
- **Not propagating cancellation to inner publishers:** with `flatMap` or custom adapters, verify cancellation of inner branches and their resources.
- **Losing the `Disposable`:** a long-lived stream can keep running after the component no longer needs data.
- **Running cleanup only in onComplete:** if the subscriber cancels or the pipeline errors, resource cleanup must still run.
- **Using `doOnCancel` for all cleanup:** this hook does not run on complete/error; consider `doFinally`, `using`, or `usingWhen` depending on resource type.
- **Assuming cancel rolls back a remote request:** the server may have already executed side effects before the client cancelled.
- **Confusing backpressure with cancellation:** demand regulates pace; cancellation stops consumption.
- **Not testing races and adapter cancellation:** mock publisher behavior can differ from real HTTP clients, drivers, or brokers.

Cancellation allows a reactive pipeline to stop consuming when results are no longer needed and creates an opportunity to release resources. To use it properly, understand `cancel` propagation direction, cooperative stopping, races with in-flight signals, and the limits of external I/O operations. By combining clear ownership, proper cleanup, side-effect policies, and cancellation tests, Java applications can manage publisher–subscriber lifecycles more safely.
