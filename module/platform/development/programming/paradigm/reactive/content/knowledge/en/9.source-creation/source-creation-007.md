# Ingesting Data from Multiple Sources via a Controlled Emitter

A reactive application often needs to ingest events from multiple systems: inventory, payments, shipping, sensors, or callback APIs. Each source may have its own rate, emission pattern, and lifecycle. Connecting all callbacks directly to the same place without managing signal emission can easily lead to thread contention, lost events, unbounded queue growth, or premature stream termination.

In the `REACTIVE_PROGRAMMING` module, learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure while using `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. This lesson focuses on bringing data from multiple sources into a single reactive stream via merging or a controlled emitter, while keeping policies clear for ordering, errors, demand, and lifecycle.

## 1. Two Input Types to Distinguish

Before creating a composite source, determine whether data from the systems is already represented as a `Publisher` or still arrives via traditional callbacks.

- **Sources already exposed as Publishers:** can be combined directly using operators such as `merge`, `concat`, or `mergeSequential`.
- **Callback sources or imperative APIs:** require an adapter to turn callbacks into a `Flux`, or a shared emission point where components actively submit events.

Both approaches can coexist in an application, but they solve different problems. When sources are already `Flux`, prefer composing them with operators. When data arrives from external callbacks, build a controlled bridge to convert callbacks into reactive signals.

## 2. Merging Publishers with `Flux.merge`

If each system already exposes a `Flux<Event>`, `Flux.merge` can subscribe to those sources and emit their elements to a single subscriber as items arrive. Example:

```java
Flux<Event> allEvents = Flux.merge(
    warehouseClient.events(),
    paymentClient.events(),
    deliveryClient.events()
);

allEvents
    .doOnNext(event -> log.info("Received {}", event.type()))
    .subscribe(this::handleEvent, this::handleFailure);
```

`merge` lets sources run concurrently. Elements are forwarded downstream as they arrive, so ordering across sources is not guaranteed. Signals arriving at the common subscriber still follow the sequential contract of Reactive Streams.

Choose the operator based on ordering requirements:

| Operator | How sources are subscribed | Downstream emission order |
|---|---|---|
| `merge` | Subscribes to sources so they run concurrently. | Interleaved by arrival time. |
| `concat` | Subscribes to the next source after the previous source completes. | Emits all of the prior source before the next source. |
| `mergeSequential` | Can subscribe to inner sources concurrently. | Preserves the order in which sources were supplied; early results may wait in a buffer. |

For example, if you need to read data from three files in a fixed order, `concat` may fit. If you need to call three independent services to reduce latency, `merge` is usually better. If you want concurrent execution while emitting results in input order, consider `mergeSequential`.

### Arrival order is not business order

When `merge` combines events from multiple sources, the subscriber receives a sequential stream, but that order reflects the arrival schedule at the merge point. It does not by itself determine which event happened first in business terms.

If order matters, each event should carry metadata for correlation and reconciliation, such as:

- `source`: the system that emitted the event.
- `eventId`: a unique identifier to detect duplicates.
- `sequence`: a source-provided sequence number if supported by the source.
- `occurredAt`: the business timestamp when the event occurred.
- `receivedAt`: the timestamp when the adapter received the event.
- `correlationId`: an identifier linking events belonging to the same workflow.

Do not rely solely on timestamps for sorting if clocks across systems are unsynchronized or time resolution is insufficient. Sequence numbers, aggregate versions, or domain-defined ordering rules are usually more reliable.

## 3. Adapting Callback APIs into `Flux` with `Flux.create`

Many Java libraries emit data via callbacks, listeners, or event handlers. They do not necessarily support `request(n)`. `Flux.create` lets you build a `Flux` from callbacks and choose an overflow policy when a source emits faster than downstream can consume.

Suppose two systems—warehouse and payment—provide listener-registration APIs:

```java
interface Registration {
    void dispose();
}

interface EventSource<T> {
    Registration register(Consumer<? super T> listener);
}
```

You can wire both sources into the same `Flux.create` sink:

```java
Flux<Event> events = Flux.create(sink -> {
    Registration warehouseRegistration =
        warehouseSource.register(sink::next);

    Registration paymentRegistration =
        paymentSource.register(sink::next);

    sink.onDispose(() -> {
        warehouseRegistration.dispose();
        paymentRegistration.dispose();
    });
}, FluxSink.OverflowStrategy.BUFFER);
```

When a subscriber subscribes, callbacks from both systems are wired to the sink. Each callback sends an event via `sink.next`. `Flux.create` supports multiple producers calling the sink from different threads and serializes signals sent downstream to the subscriber according to the reactive contract.

When the subscription is cancelled or the source terminates, `onDispose` unregisters listeners and releases resources. If the adapter opens sockets, registers consumers, or creates timers, close them here to avoid resource leaks.

### Choosing `push` or `create`

Reactor provides two common APIs for creating a `Flux` from callbacks:

- `Flux.push` fits when only a single producer thread calls the sink.
- `Flux.create` fits when multiple producer threads may call the sink.

If the callback API guarantees all events arrive on the same thread, `push` expresses that constraint. If multiple listeners or multiple threads can invoke callbacks concurrently, `create` is the right choice. Do not pick `push` and let multiple threads call the sink, as that violates the API's single-producer assumption.

### Choosing an overflow strategy based on data semantics

External callback sources may not know how much demand the subscriber currently has. Thus, the adapter must decide how to handle items arriving when downstream is not ready.

| Strategy | Behavior | Suitable cases |
|---|---|---|
| `BUFFER` | Holds pending items until demand arrives. | Events must be retained and rate or data volume can be controlled. |
| `DROP` | Drops new items that cannot be forwarded immediately. | Some samples can be dropped without affecting business correctness. |
| `LATEST` | Keeps the latest value, replacing older pending values. | State snapshots such as temperature or current location. |
| `ERROR` | Signals an error when items cannot be accepted. | Overload should surface so higher layers handle it. |
| `IGNORE` | Ignores demand and keeps emitting. | Used only when another mechanism already bounds load and downstream overload risk is accepted. |

`BUFFER` can retain many elements when sources consistently emit faster than processing speed. With infinite sources, an unbounded buffer risks exhausting memory. If you use buffering, set bounds, monitor pending counts, and define overflow behavior. `DROP` and `LATEST` discard data intentionally, so use them only when business rules allow it.

## 4. Using `Sinks.Many` as a Shared Emission Point

In some applications, components do not merely register callbacks—they also need to push events proactively into a shared stream. Reactor provides `Sinks` to create an emitter with an explicit API. `Sinks.Many` can emit multiple elements and expose a `Flux` for subscribers to observe.

Example of a service merging events from warehouse and delivery:

```java
Sinks.Many<OrderEvent> eventBus = Sinks.many()
    .multicast()
    .onBackpressureBuffer();

Flux<OrderEvent> orderEvents = eventBus.asFlux();

orderEvents
    .doOnNext(event -> log.info("{} from {}", event.type(), event.source()))
    .subscribe(this::updateOrderProjection);
```

Adapters can submit events into `eventBus`:

```java
void onWarehouseUpdate(WarehouseUpdate update) {
    publish(new OrderEvent("warehouse", update.orderId(), update));
}

void onDeliveryUpdate(DeliveryUpdate update) {
    publish(new OrderEvent("delivery", update.orderId(), update));
}

void publish(OrderEvent event) {
    Sinks.EmitResult result = eventBus.tryEmitNext(event);
    if (result != Sinks.EmitResult.OK) {
        handleEmitFailure(event, result);
    }
}
```

A shared emitter lets components publish events through a unified API. Subscribers only subscribe once on `orderEvents`, rather than knowing every source callback. However, the application must explicitly define how to handle rejections from the sink.

### Understanding `tryEmitNext` results

`tryEmitNext` returns a `Sinks.EmitResult`, indicating whether the emission was accepted or failed. Common cases to handle:

| Result | Meaning | Handling approach |
|---|---|---|
| `OK` | Element was accepted. | No further action needed. |
| `FAIL_NON_SERIALIZED` | Another emit is racing with the current operation. | Route events through a queue or serialized emitter and retry. |
| `FAIL_OVERFLOW` | Cannot accept due to full buffer or capacity limits. | Apply overload policy: durable storage, reject, bounded retry, or fail with error. |
| `FAIL_ZERO_SUBSCRIBER` | No suitable subscriber exists to receive the event under the sink policy. | Review subscriber lifecycle, replay, or storage queue if events must be retained. |
| `FAIL_TERMINATED` | Sink has already terminated. | Stop emitting; inspect source lifecycle and where terminal signals are managed. |
| `FAIL_CANCELLED` | Sink or associated subscription was cancelled. | Stop sending or create a new source according to lifecycle policy. |

When multiple threads call `tryEmitNext` concurrently, the sink detects contention and may return `FAIL_NON_SERIALIZED`. The event was not accepted in that case; never ignore the result and assume it was emitted successfully.

One approach is funneling all events through an MPSC (*multi-producer, single-consumer*) queue and having a single consumer call `tryEmitNext`:

```text
Warehouse producer ---+
                      |
Payment producer -----+--> MPSC Queue --> Single drain loop --> Sinks.Many
                      |
Delivery producer ----+
```

Each producer simply enqueues events into a thread-safe queue. A single drain loop pulls one event at a time and calls the sink, serializing emissions at one point. The drain loop must wake up when the queue transitions from empty to non-empty, handle cancellation and errors, and prevent unbounded queue growth.

If you choose direct retries on `FAIL_NON_SERIALIZED`, limit the retry count and duration. Unbounded busy loops burn CPU and worsen contention. For sustained multi-producer load, a queue with a single consumer is usually easier to control.

### Choosing a sink type by subscriber count

`Sinks.Many` has variants suited to different distribution patterns:

| Sink type | Characteristics | When to use |
|---|---|---|
| `unicast()` | Allows only a single subscriber. | One processing pipeline receiving events from multiple producers. |
| `multicast()` | Delivers events to active subscribers under multicast semantics. | Multiple components observing the same live event stream. |
| `replay()` | Stores and replays partial or full history as configured. | Late subscribers needing past events. |

With replay, bound the element count or retention duration when the source may run long-term. Retaining full history on an infinite source can grow memory continuously. With multicast, understand what late subscribers receive and how slow subscribers affect the source.

## 5. Merge with Operators or Use a Shared Sink?

Both approaches can produce a single output stream, but lifecycle ownership and error management differ.

| Criterion | `Flux.merge` | `Flux.create` | `Sinks.Many` |
|---|---|---|---|
| Inputs | Existing `Publisher` instances. | Callbacks or imperative APIs. | Components actively emitting. |
| Start trigger | When a subscriber subscribes to the merged stream. | When a subscriber subscribes and callbacks are attached. | Follows sink lifecycle and subscribers of `asFlux()`. |
| Multiple producers | Each publisher manages its own source. | Supports multiple producers calling the sink. | Detects concurrent emits; emit results must be handled. |
| Cancellation | Cancels child subscriptions per operator lifecycle. | `onDispose` unregisters callbacks and resources. | Application manages sink and subscriptions. |
| History | Does not replay past elements to new subscribers. | Does not retain history beyond source policy. | Can choose multicast or replay. |

If the inputs are already `Flux`, `merge` is usually simpler and lets Reactor manage demand, cancellation, and error signals of child sources. If listeners must be adapted into a `Flux`, use `create` to attach and detach callbacks per subscription. If multiple components need an imperative emit API and multiple subscribers may observe it, `Sinks.Many` is an appropriate option.

Do not create a sink just to replace a simple `merge`. An imperative sink brings responsibility for terminal signals, emit contention, overflow, and lifecycle management. Use it only when the application truly needs an emission point decoupled from downstream subscriptions.

## 6. Managing Errors from Multiple Sources

When combining multiple publishers, define how one source failing affects the remaining sources.

- `Flux.merge` by default propagates an error from one source downstream and cancels the remaining sources.
- `Flux.mergeDelayError` defers emitting errors until sources complete or fail according to the operator's policy.
- If one source's failure should not terminate the whole stream, handle errors locally on that source using `onErrorResume`, record source health, or convert the error into a dedicated event type.

For example, a transient error from a telemetry source can be logged while allowing other sources to continue:

```java
Flux<Event> telemetry = telemetryClient.events()
    .onErrorResume(error -> {
        log.warn("Telemetry source stopped", error);
        return Flux.empty();
    });

Flux<Event> allEvents = Flux.merge(
    orderClient.events(),
    telemetry,
    deliveryClient.events()
);
```

`onErrorResume` in the example replaces the failed telemetry source with an empty publisher, so the merged stream still receives events from the remaining two sources. This is suitable only when business rules allow continuing without telemetry. For payment or order sources, ignoring errors could leave aggregate state incomplete; define an explicit recovery or error-persistence policy.

With a shared sink, `tryEmitError` is a terminal signal for the stream. Once a sink receives an error or completion, it cannot emit further events. If one child source fails while others must continue, handle the error in that child source's adapter rather than terminating the shared sink immediately.

## 7. Managing Lifecycle and Termination Order

A composite source must know when inputs are registered, when they stop, and who is allowed to send terminal signals.

With `Flux.merge`, the operator tracks completion status of child sources. The merged stream completes when sources complete per operator rules; if an error occurs, behavior depends on the operator and chosen error handling.

With `Flux.create`, callbacks register listeners upon subscription. When a subscriber cancels, `onDispose` unregisters listeners. If callback sources can complete naturally, the adapter must count how many sources have finished and call `sink.complete()` only after all required sources have finished. If a critical source fails, the adapter can call `sink.error(error)` after applying business policy.

With `Sinks.Many`, one lifecycle owner should decide when to call `tryEmitComplete()` or `tryEmitError()`. Do not let each adapter terminate the shared sink independently, because the first source completing would prevent the remaining sources from emitting data. Termination must be coordinated once and consistently.

## 8. Controlling Backpressure and Queues When Merging Sources

When multiple sources emit into one stream, the combined input rate can exceed the subscriber's processing speed. For example, three sources emitting 300 events per second each produce 900 events per second in total. If downstream processes only 500 events per second, queued events can grow by roughly 400 per second during overload.

Consider the following points:

1. **Demand:** if sources support Reactive Streams, let demand propagate upstream and avoid requesting too much data ahead of time.
2. **Prefetch:** limit how many items operators prefetch, especially at `publishOn`, `flatMap`, and asynchronous boundaries.
3. **Overflow:** for callbacks that cannot slow down, choose bounded buffering, drop, latest, or error according to data semantics.
4. **Concurrency:** cap concurrent processing tasks so connections, threads, or downstream resources are not exhausted.
5. **Observability:** measure received events, dropped items, failed emits, queue depth, and processing latency.

An MPSC queue used to serialize emits must also be bounded. If the consumer cannot keep up with producers, that queue becomes an accumulation point. Specify full-queue behavior: reject events, write to durable storage, pause sources if possible, or emit an overload error.

## 9. Testing Composite Sources

For inputs that are already `Publisher`s, `StepVerifier` can verify the element count and terminal signal of the merged stream:

```java
Flux<String> first = Flux.just("warehouse", "warehouse-update");
Flux<String> second = Flux.just("payment", "payment-update");

Flux<String> combined = Flux.merge(first, second);

StepVerifier.create(combined)
    .expectNextCount(4)
    .verifyComplete();
```

The test only asserts four elements and stream completion. Do not assert a strict interleaving order between the two sources when using `merge`, since ordering depends on their emission timing.

For callback adapters or sinks, also test:

- Multiple sources can emit concurrently without overlapping downstream callbacks.
- Every event is either emitted successfully or explicitly accounted for if emit fails.
- Cancelling the subscription detaches all listeners and frees resources.
- A single source error follows the chosen policy and does not inadvertently terminate other sources.
- The terminal signal is sent only once, after required sources stop.
- Buffers or queues handle full conditions properly without silently dropping mandatory events.
- Late subscribers receive the designed live or replay behavior.

When testing contention, let multiple producers emit a known number of events, then verify accepted counts, rejected counts, and absence of concurrent downstream invocations. Do not rely on `Thread.sleep` to assert ordering; use latches, barriers, virtual schedulers, or synchronization primitives to coordinate producer start and finish points.

## 10. Applied Scenario: Merging Order Events

An order-tracking service receives three event types: warehouse packing confirmations, payment gateway transaction confirmations, and carrier transit updates. Each system has its own API and emits events independently.

A design can follow these steps:

1. If clients already return `Flux<OrderEvent>`, combine them with `Flux.merge`.
2. If a client only offers listeners, wrap the listener with `Flux.create` and unregister in `onDispose`.
3. If multiple internal modules must push events into a shared stream, use `Sinks.Many` and inspect emit results.
4. Normalize events into an envelope containing `source`, `eventId`, `orderId`, `sequence`, and receipt time.
5. Bound concurrency when updating projections or calling external services; choose buffer/overflow per event criticality.
6. Handle errors per source and terminate the shared stream only when lifecycle rules require it.

For payment events, do not use `DROP` or `LATEST` since transactions could be lost. Ensure events are stored durably or the source can replay when downstream is disrupted. For vehicle location updates, only the latest location may be needed if full route history is not required; if full route history is required, persist every data point separately.

## 11. Checklist for Multi-Source Ingestion

- Identify whether inputs are already `Publisher`s or still imperative callbacks.
- Choose `merge`, `concat`, or `mergeSequential` based on concurrency and ordering requirements.
- Use `Flux.create` for callbacks that may emit from multiple threads; use `Flux.push` when there is only one producer.
- Use `Sinks.Many` when an imperative emission point for multiple components is needed.
- Check every `Sinks.EmitResult`; never treat failed emits as successes.
- Serialize competing emits via a bounded queue or coordination mechanism.
- Attach source metadata, event identifiers, and business ordering rules.
- Choose an overflow strategy aligned with data criticality and memory bounds.
- Manage listeners, subscriptions, and terminal signals under one clear lifecycle owner.
- Test concurrency, cancellation, per-source errors, full buffers, and late subscribers.

When multiple inputs are merged through a controlled source, the rest of the pipeline only deals with one consistent event stream. A sound design makes clear who emits, who consumes, what ordering is guaranteed, what happens on overload, and when the stream terminates. Those decisions keep `Flux` pipelines compliant with the reactive contract while ingesting data from multiple independent systems.
