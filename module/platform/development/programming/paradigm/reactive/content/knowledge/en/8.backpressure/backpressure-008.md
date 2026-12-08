# Dropping Elements, Keeping the Latest, or Terminating with an Error

In a reactive pipeline, the source's emission rate can exceed the Subscriber's processing rate. Reactive Streams addresses this mismatch through backpressure: the Subscriber signals demand via `Subscription.request(n)`, while the Publisher and operators coordinate to emit data according to that demand. However, there are hot event sources or external integration sources that cannot slow down at the Subscriber's request. In such cases, the pipeline needs an explicit policy for elements arriving while downstream is unready.

This lesson belongs to the **Backpressure** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches thinking in asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. In Project Reactor, three common policies are `onBackpressureDrop`, `onBackpressureLatest`, and `onBackpressureError`.

## When downstream has no demand

A Subscriber does not necessarily request elements immediately upon subscribing. It may process one element, perform time-consuming work, and only then call `request(1)` to receive the next element. Meanwhile, the source may keep emitting events.

Imagine a system receiving temperature readings every millisecond while a screen updates only once per second. Keeping every reading for sequential processing can make data stale before it is displayed. If the goal is showing the current temperature, keeping only the newest reading may be more useful than processing the entire history. Conversely, for payment events, dropping an event can corrupt business state.

The three policies below handle the lack of downstream demand in different ways:

| Policy | When an element arrives without downstream request | Result |
|---|---|---|
| `onBackpressureDrop()` | Discards the newly arriving element | The stream continues; dropped elements are never re-emitted |
| `onBackpressureLatest()` | Retains the newest element, replacing any previously pending element | When downstream requests, it receives the latest retained value |
| `onBackpressureError()` | Signals an error when an element arrives without demand | The stream terminates with an error instead of silently dropping elements |

These policies are typically useful with `Flux`, since `Flux` can emit many elements over time. `Mono` emits at most one element, so it rarely encounters an accumulation of unconsumed elements.

## An important point: these operators do not slow the source down

In Reactor, the `onBackpressure...` operators actively request unboundedly (`Long.MAX_VALUE`) from upstream and then apply their policy when downstream lacks demand. Thus, they manage overload at a pipeline boundary; they do not create a throttling mechanism to make the source emit more slowly.

~~~mermaid
flowchart LR
    A["Event source"] -->|"unbounded request"| B["onBackpressure..."]
    B --> C{"Does downstream have demand?"}
    C -->|"Yes"| D["Forward element"]
    C -->|"No"| E["Drop / Latest / Error"]
    D --> F["Subscriber"]
    E --> F
~~~

This creates a practical distinction:

- If the source honors backpressure and can be throttled, prefer designing appropriate demand so excessive data is not generated in the first place.
- If the source cannot be throttled—such as device callbacks, hot event streams, or adapters receiving messages from external systems—choose a policy for handling elements arriving while downstream is unready.
- If data must not be lost, merely picking a backpressure operator is not enough. Consider bounded buffers, durable storage, message acknowledgements, or source replay mechanisms.

## Dropping elements with onBackpressureDrop

`onBackpressureDrop()` discards each element arriving while downstream has no demand. When downstream requests again, new elements continue to be forwarded normally. The operator does not retain a pending element to emit later, so dropped data never reappears.

~~~java
Flux<Metric> displayMetrics = incomingMetrics
    .onBackpressureDrop();
~~~

This policy fits when losing some samples does not invalidate the application's goal, for example:

- High-frequency telemetry data where a few samples do not affect overall trends.
- Cursor movement or UI position events where older positions quickly lose relevance.
- Transient status updates where the application only needs to keep processing newer values.

Reactor also allows observing dropped elements via a callback:

~~~java
AtomicLong droppedCount = new AtomicLong();

Flux<Metric> displayMetrics = incomingMetrics
    .onBackpressureDrop(metric -> droppedCount.incrementAndGet());
~~~

This callback is useful for counting dropped elements, recording operational metrics, or performing lightweight observation. Do not perform blocking work or heavy processing inside the callback, as it runs on the emitting thread and can stall the source.

`onBackpressureDrop` does not mean dropping every element. While downstream has demand, elements are forwarded normally. Only elements arriving when no demand remains are dropped.

## Keeping the newest element with onBackpressureLatest

`onBackpressureLatest()` keeps at most one pending element: each newly arriving element replaces the older unconsumed one. When downstream requests more, the latest retained value is forwarded.

~~~java
Flux<Temperature> latestTemperature = incomingTemperatures
    .onBackpressureLatest();
~~~

Suppose downstream has not requested any elements while the source emits `21`, `22`, `23` in sequence. The operator does not accumulate all three values. It retains `23`; when downstream requests one element, the Subscriber receives `23`.

This policy fits data representing **current state**, such as:

- The latest temperature or humidity of a sensor.
- The current position value of a device.
- The latest progress status on a dashboard.
- The newest measurement value where intermediate samples do not have to be processed.

Do not use `onBackpressureLatest()` for an event log that must preserve every transition. For example, the sequence `ORDER_CREATED`, `PAYMENT_ACCEPTED`, `ORDER_SHIPPED` describes distinct events. If the Subscriber is slow and receives only the final event, it may not know the earlier steps occurred.

Distinguish between "latest state" and "every event that occurred." If the business requirement is synchronizing current state, replacing stale values can make sense. If the requirement is auditing, billing, or running side effects per event, replacement loses essential information.

## Terminating with an error via onBackpressureError

`onBackpressureError()` turns an upstream emission made when downstream has no demand into an error. In Reactor, this condition is signaled with `IllegalStateException`. The stream terminates with `onError`, allowing the consumer side to recognize that the pipeline cannot keep up with the emission rate.

~~~java
Flux<Command> commands = incomingCommands
    .onBackpressureError()
    .doOnError(IllegalStateException.class,
        error -> metrics.incrementBackpressureFailures());
~~~

This policy fits when silently dropping or replacing elements is unacceptable and the application wants to detect overload immediately. For instance, if a command-processing pipeline must execute commands sequentially, signaling an error can be safer than dropping commands or keeping only the last one.

However, `onBackpressureError()` does not save the overflowing element for later retry. Once the error occurs, the pipeline has terminated. If reprocessing is needed, the application must have a replayable data source—such as a message broker with offsets, a durable queue, or a retry mechanism that can recover the exact message. Merely adding `retry()` to a hot source without storage does not guarantee recovering the element that triggered the error.

## Choosing a policy by business semantics

The three operators are not three severity levels of the same solution. They represent three different decisions about the value of data:

| Business question | Policy to consider | Reason |
|---|---|---|
| Can some intermediate samples be dropped? | `onBackpressureDrop()` | Keeps the stream going without accumulating elements |
| Is only the latest current value needed? | `onBackpressureLatest()` | Discards stale pending values when new values arrive |
| Is silent data loss unacceptable and must overload be detected? | `onBackpressureError()` | Terminates with an error so the caller handles it explicitly |
| Must every event be processed even when downstream is slow? | Bounded buffer or durable storage | Data must be retained with an explicit full-capacity policy |

For example, a monitoring system can apply different policies to different stream types:

~~~java
Flux<Temperature> temperatureForDashboard =
    sensor.temperatures().onBackpressureLatest();

Flux<PointerPosition> pointerUpdates =
    ui.pointerPositions().onBackpressureDrop();

Flux<PaymentCommand> paymentCommands =
    paymentGateway.commands().onBackpressureError();
~~~

These choices are only valid if they match their respective business contracts. `onBackpressureDrop` does not automatically guarantee statistical accuracy; `onBackpressureLatest` cannot replace an event log; `onBackpressureError` only surfaces overload explicitly and does not recover data on its own.

## Combining with error handling

With `onBackpressureError()`, the error propagates downstream as an `onError` signal. Reactor's error-handling operators can be used to log or translate the error into an outcome matching the application's contract:

~~~java
Flux<CommandResult> results = incomingCommands
    .onBackpressureError()
    .onErrorResume(IllegalStateException.class, error -> {
        auditService.recordOverload(error);
        return Flux.empty();
    });
~~~

This example illustrates turning an overload error into an empty stream after recording the incident. This is appropriate only if the caller accepts ending the current processing without results. For commands that must be executed, hand the information back to a coordinator or a replayable queue rather than treating `Flux.empty()` as successful handling.

Do not use `onErrorResume` to hide backpressure errors without recording them. Doing so makes the system appear to keep running while work may have been skipped. Define clearly who is responsible for recovery, which data gets replayed, and under what conditions processing can resume.

## Testing all three policies with StepVerifier

You can use `TestPublisher` to control emission timing and `StepVerifier` to create a Subscriber that initially requests no elements. The following examples focus on behavior when the source emits while downstream has zero demand.

### Testing drop

~~~java
TestPublisher<Integer> dropSource = TestPublisher.create();

StepVerifier.create(
        dropSource.flux().onBackpressureDrop(), 0)
    .then(() -> dropSource.next(1, 2, 3))
    .then(() -> dropSource.complete())
    .verifyComplete();
~~~

The Subscriber starts with zero demand. The three elements emitted during that period are dropped; the publisher then completes normally without emitting any element to the Subscriber.

### Testing latest

~~~java
TestPublisher<Integer> latestSource = TestPublisher.create();

StepVerifier.create(
        latestSource.flux().onBackpressureLatest(), 0)
    .then(() -> latestSource.next(1, 2, 3))
    .thenRequest(1)
    .expectNext(3)
    .then(() -> latestSource.complete())
    .verifyComplete();
~~~

While demand is 0, values `1` and `2` are replaced by newer values. When the Subscriber requests one element, it receives `3`.

### Testing error

~~~java
TestPublisher<Integer> errorSource = TestPublisher.create();

StepVerifier.create(
        errorSource.flux().onBackpressureError(), 0)
    .then(() -> errorSource.next(1))
    .expectError(IllegalStateException.class)
    .verify();
~~~

The source emits an element while downstream has made no requests. The operator signals an error instead of forwarding the element or silently dropping it.

These tests clarify the differences among the three contracts: drop completes without emitting elements that arrived when there was no demand; latest retains the newest value; error terminates with an error when an element arrives beyond demand. In real application tests, also verify drop callbacks, overload metrics, and business-layer recovery behavior.

## Design principles when downstream is slow

Before choosing an operator, answer these questions:

1. Is the data replaceable state or events that must be processed completely?
2. Does the source support demand-based throttling or does it emit at its own pace?
3. If elements are dropped, does the application need to count, log, or alert on them?
4. If the latest element is kept, are intermediate values truly no longer meaningful?
5. If terminating with an error, which component recovers and can the source replay data?
6. If every element must be preserved, what are the memory bounds and full-buffer policy?

`onBackpressureDrop`, `onBackpressureLatest`, and `onBackpressureError` are policies governing pipeline behavior when downstream cannot keep up with upstream. Choosing the right policy requires understanding what the data represents and the consequences of dropping, replacing, or terminating the stream. Combining that decision with demand management, durable storage, and signal testing allows a reactive application to handle overload deliberately.
