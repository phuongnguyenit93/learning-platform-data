# Discrete Events and Time-Varying Values

Functional Reactive Programming (FRP) describes how data and computations change over time. A system can receive discrete events such as button clicks, order creation, or new sensor readings, while simultaneously maintaining values that always carry meaning at the current moment, such as order status, latest temperature, or account balance. These two concepts are related but not identical: an event is a single occurrence, whereas a time-varying value describes state or a result at different points in time.

In Java Reactive Programming, Reactor provides Mono and Flux to represent asynchronous results and signal sequences. Flux is commonly used for a stream of events or state updates. However, Flux itself is not a state cell that always holds the current value. If a consumer subscribes late and needs to know the latest state, the application must define how to produce a snapshot, accumulate state, or replay the most recent value. Understanding this boundary helps design predictable pipelines and avoid confusing event history with current state.

## 1. A Discrete Event Is a Single Occurrence

An event represents something that happened at a point in time. Examples:

- A user clicks a form submit button.
- An order transitions to a paid state.
- A sensor sends a new measurement.
- A message is received from a broker.
- A request completes or fails.

Each event typically carries data describing what happened, possibly along with an identifier, timestamp, and source. Events are usually treated as immutable facts: if an order has been created, subsequent changes to the order's current state do not turn the past OrderCreated event into a different event.

In Reactor, a sequence of events can be represented with Flux:

~~~java
record OrderCreated(String orderId, Instant occurredAt) {}

Flux<OrderCreated> orderEvents = eventSource.orderCreated();
~~~

Each element emitted by the publisher is a distinct occurrence. A Flux can emit zero elements, a finite number of elements, or continue emitting over a long period. Signals are consumed in the order emitted by the publisher; if the source has multiple producers or concurrent processing, that order does not necessarily match business chronological order unless the source guarantees it.

Discrete events typically suit questions such as:

- What happened?
- Which event comes next?
- How many times was an action performed?
- Is there an event that should trigger a workflow?

An event stream does not automatically tell you the current state of an entity. If a consumer only subscribes from the current time onward, it may miss events emitted earlier. If it needs to reconstruct state from the beginning, the consumer needs complete history, an initial snapshot, or a replay-capable source.

## 2. A Time-Varying Value Describes State

A time-varying value describes a quantity that can change over time. Examples:

- The current temperature of a device.
- The current balance of an account.
- The remaining inventory quantity in a warehouse.
- The current status of an order.
- The current speed of a vehicle.

Unlike an event, state typically answers the question "what is the current value?". It can be updated by multiple past events. For instance, an account balance state is formed from an initial balance and credit/debit transactions.

In classical FRP, some literature distinguishes:

- **Event:** a set of discrete occurrences at specific points in time.
- **Behavior or Signal:** a value defined over time; in a mathematical model, it can be viewed as a function from time to value.

Modern libraries do not use completely uniform terminology. In Reactor, Flux represents a sequence of discrete signals. A Flux emitting temperature snapshots can be used to model updates to a time-varying value, but it does not inherently provide a synchronous read of the current value at any point in time, nor does it interpolate values between emissions. If an application considers the last value to remain in effect until a new update arrives, that is a state rule defined by the application.

Example of a temperature source emitting snapshots:

~~~java
record Temperature(double celsius, Instant measuredAt) {}

Flux<Temperature> temperatureUpdates = sensor.temperatureReadings();
~~~

Each element is an update. A consumer can retain the most recent value to display the current temperature. However, if a consumer subscribes after the source has already emitted many elements, it only receives data according to the publisher's semantics. For a new consumer to receive the latest snapshot immediately upon subscription, the source must support replay or the application must read the snapshot from a state store.

## 3. Do Not Confuse an Event Stream with a State Stream

An event stream and a state stream can both use Flux, yet represent different meanings.

| Criterion | Event Stream | State Update Stream |
| --- | --- | --- |
| Meaning of each element | Something that just happened | A snapshot or new value |
| Examples | OrderPaid, ButtonClicked, PaymentFailed | OrderState, CurrentTemperature, AccountBalance |
| Can elements be dropped? | Usually not, if full history is required | Intermediate snapshots may be dropped if only the latest value is needed |
| Late consumer | May need history replay or an offset | Usually needs the current snapshot or replay of the latest value |
| Accumulation | Uses events to build state | The new value is already the post-update state |

For example, a transaction stream might emit:

~~~text
Deposited(100) -> Withdrawn(30) -> Deposited(20)
~~~

These are events. The balance state is computed by applying the events sequentially:

~~~text
100 -> 70 -> 90
~~~

If only the latest value 90 is kept, the application has the current state but no longer has the full history to explain why the balance became 90. If only events are kept, the consumer must have the initial balance and replay the events in the exact order to reconstruct state. A system often needs to decide whether to store both an event log and snapshots.

## 4. Using scan to Turn an Event Stream into a State Stream

A common way to derive state from events is to use the scan operator. Scan maintains an accumulator and emits the accumulated value after each element. With an immutable accumulator, each event produces a new state without mutating the previous state.

Example of a counter updated by increment or decrement events:

~~~java
record CounterEvent(long delta, Instant occurredAt) {}

record CounterState(long value, Instant updatedAt) {
    CounterState apply(CounterEvent event) {
        return new CounterState(
            value + event.delta(),
            event.occurredAt()
        );
    }
}

CounterState initial = new CounterState(0, Instant.EPOCH);

Flux<CounterState> states = counterEvents
    .scan(initial, CounterState::apply);
~~~

If the events have deltas of +1, +1, and -1 respectively, the state sequence includes the initial state followed by states with values 1, 2, and 1. Scan emits intermediate states; consumers can observe how state evolves across each event.

The key point is that apply returns a new CounterState. It does not mutate a shared mutable object. An immutable approach gives each state clear meaning, makes it easy to test, and avoids race conditions when multiple consumers observe the same pipeline.

### Scan vs. reduce

scan emits the accumulator after each element, whereas reduce only emits the final accumulated result when the source completes.

~~~java
Flux<Long> runningTotals = Flux.just(5L, 3L, -2L)
    .scan(0L, Long::sum);

Mono<Long> finalTotal = Flux.just(5L, 3L, -2L)
    .reduce(0L, Long::sum);
~~~

runningTotals emits 0, 5, 8, 6 because scan takes a seed and emits the initial state along with the accumulated values. finalTotal only emits 6 when the source completes. If the source is an infinite stream, reduce will not emit a final result until the source terminates; scan can still emit a new state as each event arrives.

## 5. Combining Latest States

A state value often depends on multiple independent update sources. For instance, an environmental dashboard needs the latest temperature and humidity. Each source emits its own snapshots; whenever either changes, the application needs to produce a combined snapshot from the new value of that source and the most recent value of the other source.

~~~java
Flux<ClimateSnapshot> climate = Flux.combineLatest(
    temperatureUpdates,
    humidityUpdates,
    ClimateSnapshot::new
);
~~~

combineLatest waits for each source to emit at least one value. Thereafter, each time a source emits a new value, the operator combines that new value with the latest value from the remaining sources. This is a way to model composite state.

Do not use zip for this problem if the sources update independently. zip pairs the n-th element of one source with the n-th element of the other. If temperature emits three times while humidity emits once, zip waits for the corresponding humidity elements; combineLatest can produce multiple snapshots using the same most recent humidity value.

If a source has not yet emitted an initial value, combineLatest cannot produce a complete snapshot yet. You can supply a valid initial value, read a snapshot from a state store, or use a publisher guaranteed to emit an initial value. Do not use arbitrary dummy values if they could be mistaken for real measurements.

## 6. Retaining the Latest Value for Late Consumers

A hot source may emit new state before a consumer subscribes. If a new consumer needs to know the current state right at startup, a non-replaying multicast stream may not suffice. Reactor can use a replay sink that retains only the latest value:

~~~java
Sinks.Many<Temperature> stateSink = Sinks.many()
    .replay()
    .latest();

stateSink.tryEmitNext(initialTemperature).orThrow();

Flux<Temperature> currentTemperature = stateSink.asFlux();
~~~

When the application emits a new temperature into the sink, active subscribers receive the update; subscribers registering later can receive the most recent stored value. The example assumes sequential emission by the producer and explicit handling of emission results. In multi-threaded applications, tryEmitNext results such as FAIL_NON_SERIALIZED must be handled, or appropriate serialization/coordination mechanisms must be used.

Replay latest retains a single most recent value, not the entire history. It fits current state, but does not replace an event store or message broker when all events must be replayed. If the sink has not yet received an initial value, a new subscriber still has to wait for the first emission.

Another option is to persist state in a data store and produce a snapshot when a consumer starts. This approach may be suitable when state must survive restarts, needs keyed queries, or requires access control. An in-memory replay sink only lives for the lifetime of the process.

## 7. Transforming State with Pure Functions

FRP encourages describing data through transformation and combination functions rather than mutating hidden state in multiple places. A pure function always produces the same output for the same inputs and causes no external side effects.

Example:

~~~java
Flux<Temperature> fahrenheit = temperatureUpdates
    .map(value -> new Temperature(
        value.celsius() * 9.0 / 5.0 + 32.0,
        value.measuredAt()
    ));
~~~

The temperature conversion depends only on the input element. It does not write to a database, send messages, or mutate shared variables. This makes the mapper easy to test and allows the pipeline to be composed.

A less predictable way is mutating a mutable variable inside the mapper:

~~~java
AtomicLong total = new AtomicLong();

Flux<Long> totals = payments.map(payment ->
    total.addAndGet(payment.amountInCents())
);
~~~

The result depends on subscription order and count. If the pipeline is subscribed to twice, the total variable retains its value from the first subscription; if there are concurrent subscriptions, they mutate the same state together. Use scan with an immutable accumulator when you need a separate state sequence per subscription:

~~~java
Flux<Long> totals = payments
    .scan(0L, (sum, payment) ->
        sum + payment.amountInCents()
    );
~~~

Side effects still have their place in reactive systems, but they should sit at appropriate boundaries with explicit retry, error, and cancellation policies. Do not use a mapper to silently persist data or send requests.

## 8. Time Is Part of the Data

When modeling time-varying values, it is necessary to determine what a timestamp means. An event may contain:

- **Event time:** when the event actually occurred at the source.
- **Arrival time:** when the event arrived at the adapter or application.
- **Processing time:** when the pipeline processed the event.

The three timestamps may differ. For example, a device records a temperature at 10:00:00, loses network connectivity, and sends the data at 10:00:08. If the system groups by processing time, the measurement may be counted in the 10:00:08 window. If business logic requires reporting by measurement time, event time and a late-arrival handling policy are required.

Timer operators such as Flux.interval or window(Duration) operate based on the scheduler and pipeline processing time. They do not automatically understand business timestamps inside events. Reactor provides tools for composing streams and timers, but complex event-time problems involving watermarks, late arrivals, and distributed state may require a dedicated stream-processing engine.

An example of time ticks:

~~~java
Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1));
~~~

Ticks are discrete events emitted periodically by a scheduler. They are not a continuous clock with absolute real-time precision. System load and scheduling can delay processing times; do not use ticks as a replacement for a time source requiring high accuracy or synchronization.

## 9. State Sampling and Data Trade-offs

Not every consumer needs every update. A chart might only need the latest value every 250 milliseconds, while a transaction processor needs every event. Reactor can use sample to emit the most recent value periodically:

~~~java
Flux<Temperature> chartPoints = temperatureUpdates
    .sample(Duration.ofMillis(250));
~~~

Sampling is suitable when the goal is displaying trends or reducing UI update frequency. It can skip intermediate values. If an alert condition appears only briefly between two sample intervals, the system may fail to observe it. For threshold alerts, detect the condition on the full stream before sampling data for display.

We can distinguish:

- Full event stream used for business processing and history storage.
- State stream used for snapshots or current values.
- Sampled stream used for display or approximate analysis.

Do not use a sampled stream as the sole source if the system requires auditing, detecting every state transition, or exact recovery.

## 10. Handling Initial State, Duplicate Updates, and No-Op Changes

A state stream often needs a rule for its initial value. A consumer may subscribe before the source emits for the first time; without a seed or snapshot, it does not yet know the current state. Options include:

- Emitting a valid initial state before updates.
- Reading a snapshot from a database or state store and concatenating it with the update stream.
- Using replay latest if the most recent state is kept in the same process.
- Letting the consumer represent an "unknown" state until the first value arrives.

A source may also emit the same value multiple times. If duplicate updates carry no meaning, distinctUntilChanged() can be used to emit only when the value changes:

~~~java
Flux<Temperature> meaningfulChanges = temperatureUpdates
    .distinctUntilChanged();
~~~

The operator compares using the data type's default equality or a supplied comparator. With a record, equality usually checks all record components. If data has different timestamps but the same measured value, full-record equality may still consider them different. If you only want to compare temperature, provide an appropriate key selector or comparator.

Do not filter out duplicate updates if each emission still represents an event needing auditing, a heartbeat, or confirmation that the source is still active. This decision depends on the meaning of the data.

## 11. Testing Event and State Streams

Reactor Test provides StepVerifier to verify order, values, and terminal signals. For an event sequence transformed into state via scan:

~~~java
CounterState initial = new CounterState(0, Instant.EPOCH);

Flux<CounterState> states = Flux.just(
        new CounterEvent(1, Instant.parse("2026-01-01T00:00:01Z")),
        new CounterEvent(1, Instant.parse("2026-01-01T00:00:02Z")),
        new CounterEvent(-1, Instant.parse("2026-01-01T00:00:03Z"))
    )
    .scan(initial, CounterState::apply);

StepVerifier.create(states)
    .expectNext(initial)
    .expectNextMatches(state -> state.value() == 1)
    .expectNextMatches(state -> state.value() == 2)
    .expectNextMatches(state -> state.value() == 1)
    .verifyComplete();
~~~

The test verifies the initial state and the state after each event. If you do not want to emit the initial seed to consumers, the first element can be skipped via an explicit step, though you must ensure those semantics fit new subscribers.

For time-based sources, use virtual time instead of waiting with Thread.sleep:

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1)).take(3)
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
~~~

Tests should cover:

1. No events and the initial state.
2. One event producing one state update.
3. Multiple events applied in the correct order.
4. Error events or invalid data handled according to policy.
5. Late subscribers receiving a snapshot or only new updates, depending on the contract.
6. Duplicate values retained or deduplicated as required.
7. Sampling not missing critical alert conditions because alerts are checked on the full stream.
8. Cancellation stopping the source and releasing listeners when the source API supports it.

## 12. Common Mistakes

- **Treating every event as the current state:** an event describes what happened; you must accumulate or read a snapshot to obtain state.
- **Treating Flux as an always-readable value cell:** Flux is a publisher emitting signals; late subscribers may not receive previous values.
- **Using zip for independently updating state sources:** zip pairs by position, whereas combineLatest pairs the most recent values.
- **Using combineLatest for event history that must be complete:** the operator only keeps the latest value from each source to form a snapshot and does not replace an event log.
- **Using scan with a shared mutable accumulator:** multiple subscriptions may share and mutate the same state; prefer an immutable accumulator.
- **Using reduce on an infinite stream when continuous updates are needed:** reduce only emits when the source completes; scan emits state after each element.
- **Sampling before detecting alerts:** may miss brief state transitions; detect conditions on the full stream first.
- **Confusing processing time with event time:** pipeline timers do not automatically classify by business timestamps.
- **Using replay latest instead of durable history storage:** in-memory replay only keeps values for the process lifetime and does not guarantee recovery of all events after a restart.
- **Ignoring initial state:** combineLatest may emit nothing until every source has its first value.
- **Putting side effects in map or scan:** transformations become hard to test and may repeat when subscribed to multiple times.

## 13. Choosing a Data Model

Before building a pipeline, identify what the data represents:

| Question | Model to Consider |
| --- | --- |
| Is each element an occurrence whose history must be kept? | Event stream |
| Is each element a new snapshot of a state? | State update stream |
| Is state computed from multiple prior events? | Event stream combined with scan and an immutable accumulator |
| Does a new consumer need the current value immediately? | Snapshot, replay latest, or state store |
| Need to combine the latest state from multiple sources? | combineLatest |
| Only need a periodic sample for a chart? | sample after processing critical conditions |
| Need to process by event occurrence time and late events? | Event-time model with timestamps and an explicit late-event policy |
| Need full replay after a restart? | Event store or broker with retention and offsets |

FRP helps describe relationships among events, state, and transformations over time. In Reactor, Flux serves as the foundation for representing sequences of discrete signals; scan can convert events into a state sequence; combineLatest produces snapshots from the latest states; replay latest helps late consumers receive the most recent value; and sample reduces update frequency when business requirements allow. These tools do not automatically turn a stream into durable state or a continuous signal. Explicitly define whether data is an event or state, which timestamp is meaningful, what late consumers need, and whether updates may be dropped. When the data contract is well defined, reactive pipelines become easier to compose, test, and operate.
