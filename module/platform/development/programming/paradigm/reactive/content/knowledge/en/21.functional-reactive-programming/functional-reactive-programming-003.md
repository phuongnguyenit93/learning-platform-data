# Behavior and Signal: How to Model Time-Varying Values

In the **Functional Reactive** chapter of the `REACTIVE_PROGRAMMING` module, we explore how to model changes over time using asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. When practicing `Mono`, `Flux`, operators, schedulers, and error handling, it is necessary to distinguish two concepts: **Signal** represents an event or a single change occurring at a point in time; **Behavior** represents the current value maintained and updated over time.

These two concepts answer different questions. Signal answers "what just happened?", while Behavior answers "what is the current state?". For example, `TemperatureChanged(28)` is a signal indicating that the sensor just reported 28 degrees; the Behavior `currentTemperature` is the current temperature value after updates have been applied. Keeping this boundary clear allows a pipeline to both retain event history when needed and supply the latest state to the UI or business logic.

## 1. Signal and Behavior Represent Two Perspectives

In the classical FRP model, a Behavior is often described as a value that changes continuously over time and can be sampled at a point in time. An Event or Signal typically describes discrete occurrences, such as a button click, an incoming message, or a change from a sensor. Modern libraries may use the term *Signal* in a broader sense, such as a reactive variable whose current value can be read and which emits notifications when changed.

In this lesson, we use the following practical convention:

- **Signal** is a business domain event with an occurrence time and data describing the event.
- **Behavior** is the current state initialized from a starting value and updated as relevant signals arrive.

| Perspective | Signal | Behavior |
|---|---|---|
| Question | What happened? | What is the current value? |
| Shape | Discrete occurrences | A value that can change over time |
| Examples | `OrderPaid`, `TemperatureChanged`, `ButtonClicked` | Current order status, current temperature, whether a button is on or off |
| Duplicate data | Two events with identical payloads can still be two distinct occurrences | Two updates with the same value may leave the state unchanged |
| Consumers | Audit logs, event handlers, notifications | UI, business decisions, computations based on the latest state |

Signal and Behavior are related: a sequence of signals can produce a sequence of Behavior versions. However, a Behavior does not necessarily retain the full signal history; it usually holds only the current value or a state snapshot.

## 2. Time Model and Current Value

Suppose a counter starts at 0. Each `CounterIncremented(2)` signal increases the value by 2. The signal sequence might be:

```text
timestamp       signal                  Behavior after update
10:00:00        CounterIncremented(2)   value = 2
10:00:01        CounterIncremented(3)   value = 5
10:00:04        CounterIncremented(1)   value = 6
```

Signals are discrete updates. Behavior is the accumulated result after each update. At 10:00:02, the current value is still 5 even though no signal occurred at that exact time.

Conceptually, a Behavior can be described by a function \(B(t)\), returning the value at time \(t\). With discrete signals, state stays stable between two updates and changes when a new signal arrives. This is a model of state over time; it does not mean Reactor continuously re-emits the same value at every instant.

```mermaid
flowchart LR
    A[Signal: +2] --> R[Reducer]
    B[Signal: +3] --> R
    C[Signal: +1] --> R
    I[Initial state: 0] --> R
    R --> S[Behavior: 2, 5, 6]
```

A Behavior needs an initial value or a rule representing an unknown state. If the system has not yet read the current temperature, it should not arbitrarily assign 0 degrees just to have an initial value. Missing data can be represented with `Optional`, a `Loading/Ready/Unavailable` type, or an appropriate domain state.

## 3. Representing Signal and Behavior with Java Types

Create distinct types to separate events from state. Counter example:

```java
import java.time.Instant;

record CounterIncremented(
    long amount,
    Instant occurredAt
) {}

record CounterBehavior(
    long value,
    Instant updatedAt
) {
    CounterBehavior apply(CounterIncremented signal) {
        return new CounterBehavior(
            value + signal.amount(),
            signal.occurredAt()
        );
    }
}
```

`CounterIncremented` is a signal: it describes an increment and when the event occurred. `CounterBehavior` is state: it holds the current counter value and when the state was updated. The `apply` method creates a new state from the current state and the input signal.

The update function should be pure whenever possible: the same state and the same signal produce the same new state, without writing to a database, sending emails, or mutating global variables. This makes it easy to test, replay event logs, and reason about outcomes. Side effects can be placed in a separate step after the required state has been determined.

In a system that may receive the same event multiple times, signals should carry an identifier such as `eventId`. The reducer or a preceding layer needs an appropriate deduplication policy. If the same increment signal is applied twice, the Behavior will increment twice; `scan` does not automatically know whether two messages have the same meaning or are duplicates redelivered by a broker.

## 4. Creating a Behavior from a Signal Stream with `scan`

Reactor does not have a standard `Behavior<T>` type in Reactive Streams. We can model state versions using `Flux<T>` and the `scan` operator. `scan(initialState, accumulator)` emits the initial state and then emits the new state after each input element.

```java
CounterBehavior initial = new CounterBehavior(
    0,
    Instant.parse("2026-01-01T00:00:00Z")
);

Flux<CounterBehavior> counterBehavior = counterSignals
    .scan(initial, CounterBehavior::apply);
```

If `counterSignals` emits signals incrementing by 2, 3, and 1 respectively, `counterBehavior` emits states 0, 2, 5, and 6. Each element of the Flux is a Behavior version at a step in the processing history.

`scan` differs from `reduce` in that `scan` emits every intermediate state, whereas `reduce` emits only the final accumulated result when the source completes. For infinite streams, `reduce` typically does not emit a result because the source does not complete; `scan` is suited for observing state while the stream remains active.

If only the final state of a finite source is needed, `reduce` or `last` can be used. If continuous current state is needed for a UI or another service, keep the update stream as a Publisher and choose an appropriate sharing policy.

## 5. Sharing Behavior and Replaying the Latest State

If multiple subscribers register to a cold source, each subscription may re-run the source and reducer independently. This can cause duplicate I/O or create independent state sequences. When multiple consumers should observe a single computed Behavior, the state stream can be shared and its latest element cached using `replay(1)`:

```java
ConnectableFlux<CounterBehavior> sharedBehavior = counterSignals
    .scan(initial, CounterBehavior::apply)
    .replay(1);

Disposable connection = sharedBehavior.connect();
Flux<CounterBehavior> behavior = sharedBehavior;
```

`connect()` creates a shared upstream subscription. `replay(1)` retains the latest state so that late subscribers receive the current snapshot before receiving subsequent updates. The first subscriber does not have to trigger the source because the connection is opened explicitly.

A connection has its own lifecycle. When the component owning the Behavior finishes, the connection must be disposed:

```java
connection.dispose();
```

If you want to connect automatically when the first subscriber arrives and disconnect when the last subscriber cancels, consider `replay(1).refCount(1)`. When the upstream is a cold source, reconnecting after all subscribers leave may re-run the source and reinitialize state. Choose the lifecycle policy based on requirements: whether the Behavior lives for the application lifetime, a user session, or only while subscribers are present.

With a hot source, ensure the subscription is established before the first event that must be retained is emitted. `replay(1)` only caches elements after the connection is active; it cannot recover signals missed beforehand.

## 6. Modeling Behavior as an Updatable Current State

When an application needs a place to hold the current state and broadcast it to multiple subscribers, Reactor provides `Sinks`. A `replay().latest()` sink retains the most recent element so late subscribers receive it:

```java
Sinks.Many<CounterBehavior> stateSink =
    Sinks.many().replay().latest();

CounterBehavior initialState = new CounterBehavior(
    0,
    Instant.parse("2026-01-01T00:00:00Z")
);
stateSink.tryEmitNext(initialState);

Flux<CounterBehavior> currentBehavior = stateSink.asFlux();
```

When state changes, the state owner emits the new version:

```java
CounterBehavior nextState = new CounterBehavior(
    5,
    Instant.parse("2026-01-01T00:00:05Z")
);

Sinks.EmitResult result = stateSink.tryEmitNext(nextState);
if (result.isFailure()) {
    // Log and handle emission failure according to application policy.
}
```

Subscribers can subscribe to `currentBehavior` to receive the latest state and subsequent updates. `tryEmitNext` returns an `EmitResult`, so emission failures should not be ignored. If multiple threads emit into the same sink, producers must be serialized or an emission API with appropriate contention handling must be used; do not assume every sink automatically serializes all producers.

This sink acts as a state publication point. It does not execute a reducer or validate business rules itself. It can be paired with a pure reducer, an actor, or a single service responsible for updating state.

## 7. Combining Multiple Behaviors to Create Derived State

A UI or business state is often computed from multiple Behaviors. For example, a room's comfort state depends on the current temperature and humidity. `Flux.combineLatest` can be used to combine the latest value from each source:

```java
record RoomComfort(
    BigDecimal temperature,
    BigDecimal humidity,
    String description
) {}

Flux<RoomComfort> comfort = Flux.combineLatest(
    temperatureBehavior,
    humidityBehavior,
    (temperature, humidity) -> new RoomComfort(
        temperature.celsius(),
        humidity.percent(),
        describeComfort(temperature.celsius(), humidity.percent())
    )
);
```

`combineLatest` waits for each source to emit at least one value. Then, whenever a Behavior updates, it combines that source's latest value with the latest value from the other source to create `RoomComfort`. Thus, the derived state always reflects the most recent pair of values observed by the pipeline.

If one source does not yet have an initial value, `combineLatest` cannot emit a combined state yet. This can be solved by loading an initial snapshot before receiving new signals, or by representing the unready state with an explicit data type. Do not use an arbitrary default value if it could lead to wrong business decisions.

A derived Behavior is also an update stream. If downstream only needs the latest state, it can be shared with `replay(1)` as shown earlier. If UI update frequency needs to be reduced, `sample(Duration)` can be used; this operator may skip intermediate states, so use it only when the latest value matters more than every transition.

## 8. Signal, Event Time, and Processing Time

A signal typically has at least two timestamps to distinguish:

- **Event time**: when the event actually occurred at the source, usually included in the payload.
- **Processing time**: when the application receives or processes the event.

These two timestamps can differ due to network latency, queues, retries, or unsynchronized clocks across machines. If the reducer updates `updatedAt` using processing time, the Behavior reflects when the application processed it. If event time is used, the Behavior reflects when the source reported the event occurred. Choose the meaning that fits the business domain.

With out-of-order events, a simple reducer like `scan` applies them in arrival order. If state must be based on event time, sorting within a bounded window, sequence numbers, or a policy to reject stale events is required. An unbounded stream cannot be sorted accurately without rules for maximum lateness or watermarks.

Duplicate signals must also be handled explicitly. With an event log that may deliver at least once, use `eventId` and a deduplication mechanism before the reducer if duplicate events must not be applied twice. If two signals have identical payloads but represent two valid occurrences, they must not be dropped solely because their values are equal.

## 9. Distinguishing FRP Signal from Reactor's `Signal<T>`

In Reactor, `reactor.core.publisher.Signal<T>` is the type representing Reactive Streams protocol signals, such as `onNext`, `onError`, or `onComplete`. It is not synonymous with a domain event like `OrderPaid` or `TemperatureChanged`.

`materialize()` can be used to turn protocol signals into data elements, and `dematerialize()` to restore them:

```java
Flux<Signal<Integer>> protocolSignals = Flux.just(1, 2)
    .materialize();

Flux<Integer> values = protocolSignals.dematerialize();
```

`materialize` is useful when terminal signals themselves need to be observed or handled as data. In the Behavior/Signal model of this lesson, a domain signal is an event type defined by the application. Use clear names such as `OrderPaid`, `CounterIncremented`, or `TemperatureChanged` to avoid confusion with Reactor's `Signal<T>`.

## 10. Errors and Backpressure in the State Model

An error in a pipeline building a Behavior can have two different natures:

- A signal invalid under business rules: the validation result can be represented as data, the reason recorded, and processing continued with subsequent signals.
- Operational or unrecoverable error in the reducer/source: typically becomes `onError` and terminates the subscription producing the Behavior.

If an invalid signal causes the reducer to throw an exception, `scan` emits an error and the subscription terminates. For long-lived streams, signals can be checked before entering the reducer:

```java
Flux<CounterIncremented> validSignals = counterSignals
    .filter(signal -> signal.amount() > 0);

Flux<CounterBehavior> behavior = validSignals
    .scan(initial, CounterBehavior::apply);
```

This example drops signals with non-positive increments. If you need to explain why an item was rejected, create a `ValidationResult<CounterIncremented>` and split valid and invalid branches instead of just using `filter`.

Backpressure must also be considered. A slow subscriber may not keep up with every Behavior update. If each signal is a transaction or audit event, every signal must be preserved using an appropriate source and queue. If the Behavior only serves to display the latest state, coalescing or dropping intermediate states may be acceptable as long as the final state remains accurate. `replay(1)` caches one latest value for late subscribers; it does not determine the overflow policy of the entire source or guarantee that every active subscriber keeps up.

Do not use a coalesced state stream in place of an event log when auditing or history reconstruction is required. Persist signals/events in an appropriate store and build the Behavior as a projection that can be recomputed from a snapshot plus subsequent events.

## 11. Testing Signal and Behavior with `StepVerifier`

Because Behavior is produced from signals via a pure reducer, the entire state sequence can be verified deterministically:

```java
CounterBehavior initial = new CounterBehavior(
    0,
    Instant.parse("2026-01-01T00:00:00Z")
);

Flux<CounterIncremented> signals = Flux.just(
    new CounterIncremented(
        2, Instant.parse("2026-01-01T00:00:01Z")
    ),
    new CounterIncremented(
        3, Instant.parse("2026-01-01T00:00:02Z")
    )
);

Flux<CounterBehavior> behavior = signals
    .scan(initial, CounterBehavior::apply);

StepVerifier.create(behavior)
    .expectNext(initial)
    .expectNext(new CounterBehavior(
        2, Instant.parse("2026-01-01T00:00:01Z")
    ))
    .expectNext(new CounterBehavior(
        5, Instant.parse("2026-01-01T00:00:02Z")
    ))
    .verifyComplete();
```

The following test cases should be added:

1. No signals: Behavior emits only the initial state and completes if the source is finite.
2. Consecutive valid signals: each signal produces the expected state.
3. Invalid signal: verify the drop policy or validation outcome.
4. Duplicate signals: verify deduplication by `eventId` if required by business rules.
5. Late subscriber: verify `replay(1)` emits the latest state before subsequent updates.
6. Upstream error: verify the Behavior terminates with `onError` or recovers according to the chosen policy.

For time-dependent logic, use virtual time or fixed timestamps in tests rather than relying on `Instant.now()` and `Thread.sleep`. This makes results reproducible and prevents flaky tests due to machine load.

## 12. Choosing the Right Model

| Need | Suitable Model | Considerations |
|---|---|---|
| Record every occurrence | `Flux<DomainSignal>` | Preserve event ID, event time, and deduplication policy |
| Compute current state from events | `scan(initial, reducer)` | Pure reducer, event ordering, and initial state |
| Multiple subscribers observing one state | `replay(1)` or replay-latest sink | Connection lifecycle and slow-subscriber policy |
| Derive state from multiple current sources | `combineLatest` | Each source needs an initial value |
| Only need the latest value periodically | `sample(Duration)` | Accepts skipping intermediate states |
| Store history and reconstruct state | Event log + snapshot/projection | Behavior does not replace event history |

When designing an FRP pipeline, clearly identify which data is a signal, which data is a Behavior, and who owns the state lifecycle. A Signal describes occurrences of change; a Behavior describes the current result after applying those changes. With Reactor, we can represent signals using `Flux<DomainEvent>`, produce Behavior versions with `scan`, share the latest state via `replay(1)` or `Sinks`, and combine Behaviors using `combineLatest`. This organization lets a pipeline preserve the meaning of events while providing a consistent current state to consumers.
