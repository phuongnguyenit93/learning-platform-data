# Source Creation

## Creating Sources from Callbacks and Event Listeners

In the **REACTIVE_PROGRAMMING** module, we learn how to structure applications around asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Reactor provides `Mono` and `Flux` to describe data sources, compose operators, control schedulers, handle errors, and test pipelines. In practice, many Java libraries do not return Publishers; they provide callback-based APIs or event listener registration. We need an adapter layer to bring those APIs into reactive pipelines.

Reactor provides `Mono.create` and `Flux.create` to create Publishers from callbacks, along with `Flux.push` for sources emitting from a single thread. When adapting an event API into a Publisher, we must manage listener lifecycles, translate error and completion signals, handle cancellation, and choose a policy when the source emits faster than the Subscriber can consume. Neglecting these details can cause an adapter to leak listeners, drop events, or grow memory without bound.

### Learning objectives

After this lesson, you will be able to:

- Adapt a single-result callback API into a `Mono` and a multi-element event API into a `Flux`.
- Distinguish `Mono.create`, `Flux.create`, `Flux.push`, and `Flux.generate`.
- Register and unregister listeners according to the subscription lifecycle.
- Translate callbacks into `onNext`, `onError`, and `onComplete` according to the rules.
- Choose an overflow policy suited to the source's throttling capability and the data's semantics.
- Use demand, cancellation, and schedulers properly when wrapping callback APIs.
- Test adapters using Reactor Test and a simulated event source.

## 1. Why Do Callback APIs Need an Adapter?

Many traditional Java APIs use callbacks to report outcomes:

~~~java
legacyClient.fetchCustomer(
    customerId,
    customer -> handleCustomer(customer),
    error -> handleError(error)
);
~~~

Other APIs register listeners to receive multiple events:

~~~java
eventBus.addListener(event -> handleEvent(event));
~~~

These APIs can work asynchronously, yet they do not participate directly in the Reactive Streams contract. We cannot naturally compose them with `map`, `flatMap`, `timeout`, `retry`, or `StepVerifier` without first converting them into a Publisher.

A reactive adapter forms the boundary between the two models:

~~~mermaid
flowchart LR
    A[Callback or listener API] --> B[Reactor Adapter]
    B --> C[Mono or Flux]
    C --> D[Processing operators]
    D --> E[Subscriber]
    E -. demand / cancel .-> C
~~~

The adapter is responsible for translating library callbacks into Reactive Streams signals. Once converted, business steps can be composed in the same pipeline and controlled through the subscription.

Importantly, an adapter does not automatically turn a source that lacks backpressure into one that can be throttled. If an external library keeps emitting events regardless of whether the Subscriber has demand, the adapter must choose whether to buffer, drop elements, keep the latest element, or signal an error on overload.

## 2. Choosing the Right Source-Creation API

Reactor offers several APIs for creating Publishers from callbacks or generators:

| API | Source shape | How it works | Suitable use cases |
|---|---|---|---|
| `Mono.create` | 0 or 1 result | Callback completes with a value or an error | Asynchronous APIs returning a single result |
| `Flux.create` | 0 to many elements | Callbacks can emit multiple signals, including from multiple threads | Listener or callback APIs emitting multiple events |
| `Flux.push` | 0 to many elements | Callbacks emit from a single thread | Callback sources guaranteed to emit from only one thread |
| `Flux.generate` | 0 to many elements | Synchronous function generates one signal at a time on demand | Sequential, stateful generation not driven by async callbacks |

### Mono.create for single-result callbacks

Suppose a legacy library provides an API to fetch a customer record:

~~~java
interface Cancellable {
    void cancel();
}

interface LegacyCustomerClient {
    Cancellable fetch(
        String id,
        Consumer<Customer> onSuccess,
        Consumer<Throwable> onFailure
    );
}
~~~

This can be adapted into a `Mono<Customer>`:

~~~java
Mono<Customer> findCustomer(String id) {
    return Mono.create(sink ->
        legacyClient.fetch(
            id,
            sink::success,
            sink::error
        )
    );
}
~~~

`Mono.create` provides a `MonoSink`. The success callback calls `success(value)`; the error callback calls `error(error)`. If the API completes without a value, you can call `success()` to emit an empty Mono.

For APIs that might invoke the success callback multiple times due to internal retries or programming bugs, ensure only one result is accepted. `Mono` emits at most one element and one terminal signal. Do not assume a callback library obeys that rule if its contract does not explicitly state it.

If the API returns a handle to cancel the request, wire that handle to cancellation:

~~~java
Mono<Customer> findCustomer(String id) {
    return Mono.create(sink -> {
        Cancellable request = legacyClient.fetch(
            id,
            sink::success,
            sink::error
        );

        sink.onCancel(request::cancel);
    });
}
~~~

The example assumes `fetch` returns a `Cancellable` object with a `cancel()` method. When the Subscriber cancels before the callback completes, Reactor invokes the registered cancellation callback. If the library does not support cancellation, the adapter cannot stop the work on the library side; it can only stop forwarding results to the Subscriber.

### Flux.create for multi-event listeners

For APIs emitting multiple events, we need `Flux.create`:

~~~java
Flux<OrderEvent> orderEvents() {
    return Flux.create(sink -> {
        EventListener listener = sink::next;

        sink.onDispose(() ->
            eventSource.removeListener(listener)
        );

        eventSource.addListener(listener);
    });
}
~~~

The example illustrates the idea: on subscription, the adapter registers a listener; each callback invokes `sink.next(event)`; when the subscription terminates or is cancelled, the listener is removed from the source.

In production code, retain the exact same listener instance for unregistration and register cleanup before the source could synchronously fire a callback. A more complete example:

~~~java
Flux<OrderEvent> orderEvents() {
    return Flux.create(sink -> {
        AtomicBoolean active = new AtomicBoolean(true);

        EventListener listener = event -> {
            if (active.get()) {
                sink.next(event);
            }
        };

        sink.onDispose(() -> {
            active.set(false);
            eventSource.removeListener(listener);
        });

        try {
            eventSource.addListener(listener);
        } catch (RuntimeException error) {
            sink.error(error);
        }
    }, FluxSink.OverflowStrategy.LATEST);
}
~~~

Here:

- The listener emits only while the adapter remains active.
- `onDispose` is called when the stream completes, errors, or is cancelled; the callback clears the active flag and removes the listener.
- If listener registration throws an exception, the adapter turns the error into `onError`.
- `LATEST` keeps the newest value when downstream cannot keep up; intermediate values may be skipped.

This is a suitable choice for continuously updated state where only the latest value matters, such as current cursor position or temperature shown on a dashboard. Do not use this policy for transactions, commands, or audit events that must all be processed.

## 3. Managing Listener Lifecycle

A listener adapter must handle both registration time and unregistration time. If each subscription registers a listener without removing it when the subscription ends, the old listener continues receiving events, holds references to unused objects, and can cause memory leaks.

There are two lifecycle callbacks to distinguish:

- `sink.onCancel(...)` runs when the Subscriber cancels the subscription.
- `sink.onDispose(...)` runs when the subscription terminates due to complete, error, or cancel.

If resources must be cleaned up in all termination paths, `onDispose` is usually the right place. If an action only makes sense when the Subscriber actively cancels, use `onCancel`. Both can be registered, but avoid running cleanup twice if the operation is not idempotent.

~~~java
Flux<SensorEvent> sensorEvents() {
    return Flux.create(sink -> {
        SensorListener listener = sink::next;

        sink.onCancel(() -> {
            metrics.incrementCancelledSubscriptions();
            sensor.removeListener(listener);
        });

        sink.onDispose(() -> {
            metrics.incrementDisposedSubscriptions();
        });

        sensor.addListener(listener);
    });
}
~~~

This example uses the cancel callback to remove the listener and the dispose callback to record termination. In practice, consider both complete and error paths: if the source can self-complete or signal an error, the listener must also be removed in those cases. Placing shared cleanup in `onDispose` is usually easier to guarantee:

~~~java
sink.onDispose(() -> sensor.removeListener(listener));
~~~

If `removeListener` might be called multiple times, design it to be idempotent or guard it with a state flag. Also handle partial registration failures, such as when a source stores the listener and then throws an error.

### One listener per subscription or a shared listener?

The `Flux.create` callback above is invoked for each subscription. Thus, if three Subscribers subscribe, the adapter may create three separate listeners on the source. That is reasonable when each Subscriber needs an independent registration.

If opening a sensor connection is expensive and multiple Subscribers need the same physical source, consider sharing the Publisher at the appropriate layer with `share()` or managing a single shared listener. When sharing, determine who owns the connection and when it is closed. Do not use a global listener without a clear lifecycle policy.

## 4. Choosing an Overflow and Backpressure Policy

Reactive Streams uses demand so the Subscriber signals how many elements it is ready to receive. An external callback source may be unaware of this demand and keep calling the listener continuously. `Flux.create` provides overflow policies:

| Policy | Behavior when downstream lacks sufficient demand | Suitable when |
|---|---|---|
| `BUFFER` | Buffers elements waiting to be consumed | Buffer growth is acceptable and resources are bounded elsewhere |
| `DROP` | Drops new elements that cannot be delivered immediately | Elements can be lost without affecting business logic |
| `LATEST` | Keeps only the latest element, replacing older pending ones | Only the latest state is needed |
| `ERROR` | Signals an error when unable to emit according to demand | Overload must be surfaced explicitly for callers to handle |
| `IGNORE` | Ignores downstream demand | Used only when source and consumer are controlled so overload cannot occur |

The default for `Flux.create` is `BUFFER`. The default buffer can grow without bound if the source continuously emits faster than consumption. This delays overload rather than solving it; memory can grow until the application suffers GC pressure or runs out of heap.

Choose the policy according to data semantics:

- Live status dashboards can often use `LATEST`.
- Counters or telemetry can use `DROP` if sample loss is acceptable and dropped-sample metrics are tracked.
- Critical events that must never be lost should be written to a durable queue or replayable storage; an in-memory buffer is not enough to guarantee delivery.
- `ERROR` fits when overload should fail the workflow explicitly rather than silently losing data.
- `IGNORE` can cause downstream to receive more signals than it can handle; use it only when the source is proven bounded or the consumer can sustain the load.

### When the source can accept demand

Some callback APIs can throttle the source, such as a message client supporting requests for more messages. In that case, the adapter can forward demand from the Subscriber to the source using `onRequest`:

~~~java
Flux<Message> messages = Flux.create(sink -> {
    MessageListener listener = sink::next;

    sink.onDispose(() -> client.removeListener(listener));
    sink.onRequest(client::request);

    client.addListener(listener);
}, FluxSink.OverflowStrategy.ERROR);
~~~

The example assumes `client.request(long n)` asks the source to send up to `n` more messages. When the source truly supports demand, forwarding requests limits buffering and coordinates speed between both sides.

If the API does not support throttling, `onRequest` cannot force the source to stop emitting. The adapter must still apply buffer, drop, latest, or error. Do not describe an API lacking a demand mechanism as "backpressure-aware" merely because the output Publisher implements Reactive Streams.

### Bounded buffers

`FluxSink.OverflowStrategy.BUFFER` is the sink's buffering policy and does not take a size parameter. If you need to bound the buffer, explicitly design a bounded queue in the adapter or use a bounded intermediary and handle the full-queue case. When the queue is full, the policy must be a business decision: reject, fail with error, drop by rule, or persist to durable storage.

## 5. How Do Flux.create and Flux.push Differ?

`Flux.create` is appropriate when callbacks can be invoked from multiple threads. Reactor serializes concurrent signals from multiple threads so downstream receives a serialized sequence conforming to the contract.

`Flux.push` is intended for sources emitting from a single thread. It can reduce coordination overhead when the API guarantees that only one thread invokes the callback. If callbacks can run concurrently on multiple threads, do not use `push`; choose `create` or synchronize the source before emitting.

~~~java
Flux<Reading> readingsFromSingleThread() {
    return Flux.push(sink -> {
        SensorCallback callback = reading -> sink.next(reading);

        sink.onDispose(() -> sensor.removeCallback(callback));
        sensor.addCallback(callback);
    }, FluxSink.OverflowStrategy.LATEST);
}
~~~

This example is valid only if `sensor` guarantees the callback is always invoked on a single emitter thread. If the library does not make that guarantee, use `Flux.create`.

`Flux.generate` serves a different purpose: generating synchronous signals, one element at a time, based on state. It is not a tool for wrapping asynchronous listeners:

~~~java
Flux<Integer> sequence =
    Flux.generate(
        () -> 0,
        (state, sink) -> {
            if (state < 3) {
                sink.next(state);
                return state + 1;
            }

            sink.complete();
            return state;
        }
    );
~~~

Each time the generator is called, it emits at most one element or one terminal signal and returns the next state. Use `generate` for sequential generation algorithms, not for registering callbacks from external libraries.

## 6. Bringing Callbacks into Business Pipelines

Once a listener API is adapted into a `Flux`, you can use Reactor operators to process events:

~~~java
Flux<OrderEvent> processedEvents =
    orderEvents()
        .filter(OrderEvent::isRelevant)
        .flatMap(event ->
            orderService.process(event),
            8
        )
        .doOnError(error ->
            log.error("Event processing failed", error)
        );
~~~

`filter` discards irrelevant events. `flatMap` composes the processing Publisher for each event and limits concurrency to at most eight simultaneous subtasks. Errors flow into the resulting pipeline so they can be handled with `onErrorResume`, bounded retry, or another policy.

If sequential processing is required, use `concatMap`:

~~~java
Flux<ProcessedEvent> processedSequentially =
    orderEvents()
        .concatMap(orderService::process);
~~~

This is useful when event ordering matters, though a fast callback source can cause queueing to grow. Choose an appropriate overflow strategy or demand mechanism right at the adapter.

If a callback reports an error, the adapter calls `sink.error(error)`. After an error signal, the stream terminates; later callbacks must not be treated as a new stream. If the source can complete on its own, call `sink.complete()` and remove the listener via the cleanup hook. Do not emit further signals after a terminal signal.

## 7. Threading and Schedulers

External library callbacks are typically invoked on threads managed by that library: an event loop, an I/O thread, or an event-dispatcher thread. `Flux.create` does not automatically shift callbacks onto `Schedulers.parallel()` or `Schedulers.boundedElastic()`.

If downstream steps need to run on a different scheduler, use `publishOn`:

~~~java
Flux<ProcessedEvent> processed =
    orderEvents()
        .publishOn(Schedulers.parallel())
        .map(this::cpuBoundTransform);
~~~

Operators downstream of `publishOn` execute on the chosen scheduler. If subscribing or source setup needs to shift to another scheduler, `subscribeOn` can be used, though subsequent callbacks may still be invoked on whatever thread the external library chooses.

If processing performs blocking work, do not block the event loop or event-dispatcher thread. You can offload the blocking section to `boundedElastic`:

~~~java
Flux<Result> results =
    orderEvents()
        .flatMap(event ->
            Mono.fromCallable(() -> legacyBlockingService.process(event))
                .subscribeOn(Schedulers.boundedElastic()),
            16
        );
~~~

In the example, each blocking task is wrapped in a Mono and executed on the bounded elastic scheduler, while concurrency is capped at 16. Switching schedulers does not replace load limiting or timeouts.

## 8. Handling Cancellation and Resources

When the final Subscriber cancels its subscription, the adapter should stop receiving callbacks if the library supports removing listeners or cancelling requests. Otherwise, the source may keep emitting into a cancelled sink and hold unnecessary resources.

For example, the adapter should remove the listener on dispose:

~~~java
Flux<ConnectionEvent> connectionEvents() {
    return Flux.create(sink -> {
        ConnectionListener listener = sink::next;

        sink.onDispose(() ->
            connection.removeListener(listener)
        );

        connection.addListener(listener);
    }, FluxSink.OverflowStrategy.ERROR);
}
~~~

If the listener was registered successfully, dispose removes it when the subscription completes, errors, or is cancelled. For sources that can self-complete, call `sink.complete()` when no more events remain; the cleanup hook still runs.

Cancellation is not rollback. If a callback has already triggered a write or transaction in a remote system, cancelling the subscription does not guarantee that the side effect is undone. For business operations, idempotency, timeouts, and explicit processing states are required.

You must also define who owns the listener when a Publisher is shared. With a cold Publisher, each subscription typically creates its own listener. With `share()`, multiple Subscribers can share a single upstream listener; the listener is typically removed when the upstream subscription is disposed according to the sharing policy. Write tests to verify listener registration and removal counts.

## 9. Testing Callback Adapters

Adapter tests should cover at least four behaviors: listener registration, event forwarding, error forwarding, and listener removal upon cancellation or termination.

Suppose there is a simple event source:

~~~java
interface EventSource {
    void addListener(Consumer<String> listener);
    void removeListener(Consumer<String> listener);
}
~~~

A test can use a fake source:

~~~java
AtomicReference<Consumer<String>> registered =
    new AtomicReference<>();

EventSource fakeSource = new EventSource() {
    @Override
    public void addListener(Consumer<String> listener) {
        registered.set(listener);
    }

    @Override
    public void removeListener(Consumer<String> listener) {
        registered.compareAndSet(listener, null);
    }
};

Flux<String> events = Flux.create(sink -> {
    Consumer<String> listener = sink::next;
    sink.onDispose(() -> fakeSource.removeListener(listener));
    fakeSource.addListener(listener);
});

StepVerifier.create(events)
    .then(() -> registered.get().accept("created"))
    .expectNext("created")
    .thenCancel()
    .verify();

assertThat(registered.get()).isNull();
~~~

This test verifies that the listener is registered, the event is forwarded as `onNext`, and the listener is removed when the Subscriber cancels. In a complete test suite, add tests for when the source throws an error during registration, when a callback reports an error, when the source completes, and when multiple Subscribers participate.

Specific scenarios worth testing individually:

- Callback fires synchronously inside `addListener`; the cleanup hook must be registered before the callback can run.
- Callback is invoked from multiple threads; the adapter uses `Flux.create` if the source does not guarantee a single thread.
- Subscriber cancels; the listener must be removed and late callbacks must not cause side effects.
- Source emits faster than demand; the overflow policy must produce the expected buffer/drop/latest/error behavior.
- Two independent subscriptions; does the listener registration count match the design?
- Shared Publisher; is the upstream listener opened once and closed at the right time?

## 10. Common Misconceptions

- **`Flux.create` automatically gives a source backpressure:** it provides an overflow policy; a callback source that does not support demand can still emit faster than the consumer.
- **The default buffer is always safe:** buffers can grow without bound and exhaust memory.
- **Removing the listener only on cancel is enough:** the source can also complete or error; use a comprehensive cleanup hook like `onDispose` when needed.
- **`Flux.push` and `Flux.create` are the same:** push is for a single emitter thread; create fits when callbacks may arrive from multiple threads.
- **`Flux.generate` is for wrapping any callback:** generate is a synchronous element-by-element source, whereas asynchronous callbacks need create/push or an appropriate API.
- **Cancellation stops every remote task:** it only sends a cancellation signal; the external library must support cancellation, and side effects that already occurred may not be reversible.
- **Every subscription always shares a single listener:** cold Publishers usually create a separate source per subscription; sharing requires explicit design with share/replay or a component owning the shared source.
- **Callbacks can keep calling the sink after the stream ends:** the adapter should stop emitting after a terminal signal and remove the listener promptly.

## 11. Practice Exercise

A sensor data-reading library provides the API:

~~~java
interface SensorApi {
    void register(Consumer<SensorReading> listener);
    void unregister(Consumer<SensorReading> listener);
}
~~~

Callbacks are invoked from a dedicated I/O thread and can emit thousands of samples per second. A display screen needs only the most recent value, while an analytics service must process every sample within a defined capacity limit.

Design the adapters:

1. Why is `Flux.create` safer than `Flux.push` if the library might later change and invoke callbacks from multiple threads?
2. Write a `Flux<SensorReading>` that registers the listener on subscription and unregisters it on dispose.
3. Which overflow policy should the display screen use, and why?
4. Which policy does the analytics service need if no sample may be lost? Is an unbounded buffer a safe solution?
5. If the sensor API has a `request(long n)` method, which sink callback would you use to wire demand?
6. If the Subscriber cancels, what should happen to the listener and late callbacks?
7. Which tests would you write to verify overflow behavior, cancellation, and multiple subscriptions?

**Hint:** use `Flux.create` with `LATEST` for the branch displaying the latest state. For analytics that cannot lose samples, you need a bounded ingestion mechanism or durable queue and an explicit policy when full. Register cleanup with `onDispose`, and use `onRequest` to forward demand only when the source API genuinely supports throttling.

## Conclusion

`Mono.create` and `Flux.create` bring callback or listener APIs into the Publisher–Subscriber model. The adapter must translate callbacks into the right signal types, manage listeners across the subscription lifecycle, handle errors and cancellation, and choose an overflow policy aligned with data semantics. `Flux.push` fits sources emitting from a single thread; `Flux.generate` is for synchronous element-by-element generation. When you understand the limits of the external source and test registration, demand, overflow, and cleanup, you can integrate traditional Java APIs into Reactor pipelines while keeping resources and behavior under control as load varies.
