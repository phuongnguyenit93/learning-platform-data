# Backpressure Strategies When Converting Observable to Flowable

In the **RxJava** chapter, this lesson addresses the situation where an `Observable` source emits data faster than a subscriber can process it. `Observable` has no Reactive Streams demand mechanism, whereas `Flowable` lets a subscriber request a number of elements via `request(n)`. When converting between the two source types, the application must choose how to handle incoming elements while downstream is not yet ready to receive more.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guide states: “Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure mechanisms. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem.” In RxJava, backpressure strategies determine which data is retained, dropped, replaced, or turned into an error when an adapter brings an `Observable` source into the `Flowable` world.

The examples use RxJava 3 APIs with package `io.reactivex.rxjava3`. For RxJava 2, the corresponding package names begin with `io.reactivex`; use one library version consistently within a project.

## 1. Why Does Observable Need a Backpressure Strategy?

`Observable<T>` emits `onNext`, `onError`, and `onComplete` signals, but subscribers do not send demand to request a specific number of elements. The source can continue emitting at its own pace.

`Flowable<T>` implements the Reactive Streams contract. After receiving a `Subscription`, the subscriber calls `request(n)` to declare how many elements it wants to receive. The Publisher must honor demand and not emit beyond the requested amount.

The difference becomes critical when the producer is faster than the consumer. For example, a sensor might emit 20,000 samples per second while a screen can only refresh 30 times per second. If every sample is kept in an unbounded queue, memory can grow continuously. If samples are dropped arbitrarily, analytics data can lose accuracy.

```mermaid
flowchart LR
    A["Observable<br/>Fast producer"] --> B["Adapter<br/>toFlowable(strategy)"]
    B --> C["Flowable<br/>manages demand"]
    C --> D["Subscriber<br/>request(n), slow processing"]
    B --> E["Policy when demand is lacking"]
    E --> F["Buffer / Drop / Latest / Error"]
```

A backpressure strategy is a business decision about how to behave when downstream cannot yet accept more. There is no single best strategy for every source; the choice depends on whether the application needs to keep every event, only needs the newest state, or needs to detect overload immediately.

## 2. Converting Observable to Flowable

RxJava provides `toFlowable(BackpressureStrategy)` to convert an `Observable` into a `Flowable` and specify how the adapter handles elements when downstream lacks demand.

```java
Observable<Integer> source =
    Observable.range(1, 5);

Flowable<Integer> flow =
    source.toFlowable(BackpressureStrategy.BUFFER);
```

After conversion, downstream works with a `Flowable` and can control demand. The chosen strategy determines what the adapter does with elements emitted by the source Observable while there is no matching demand.

The five main strategies:

| Strategy | Behavior when downstream cannot keep up | Main trade-off |
|---|---|---|
| `BUFFER` | Holds pending elements in a queue | Can consume significant memory |
| `DROP` | Drops elements that cannot be forwarded immediately | Can lose events |
| `LATEST` | Keeps the newest pending element, replacing older pending ones | Loses intermediate values |
| `ERROR` | Emits `MissingBackpressureException` | Signals overload early |
| `MISSING` | Applies no policy at the adapter | Must handle backpressure explicitly downstream |

Choose the strategy right at the conversion boundary so readers of the pipeline clearly see the policy applied to a non-demand-aware source.

## 3. BUFFER: Retaining Elements Until Downstream Requests

`BackpressureStrategy.BUFFER` places unconsumed elements into a queue. When the subscriber generates demand, elements are forwarded in the order received.

```java
Flowable<SensorReading> readings =
    sensor.readings()
        .toFlowable(BackpressureStrategy.BUFFER);

readings
    .observeOn(Schedulers.computation())
    .subscribe(this::analyze, this::reportError);
```

This strategy fits when every single event is meaningful and the application accepts storing them in memory until the consumer processes them. However, `BUFFER` in `toFlowable` uses an unbounded queue. If the producer is persistently faster than the consumer, the queue can grow until memory is exhausted.

Do not choose `BUFFER` simply out of a desire “not to lose data” without calculating emission rate, how long the consumer can lag, per-element size, and memory budget. An in-RAM queue also does not guarantee data survives an unexpected process shutdown.

### Bounding the queue after using MISSING

If you need to configure capacity and full-queue behavior yourself, use `MISSING` at the adapter and then apply a bounded backpressure operator on the Flowable:

```java
Flowable<SensorReading> boundedReadings =
    sensor.readings()
        .toFlowable(BackpressureStrategy.MISSING)
        .onBackpressureBuffer(
            1024,
            () -> metrics.incrementBufferOverflow(),
            BackpressureOverflowStrategy.ERROR
        );
```

The queue holds at most 1,024 pending elements as configured. When the limit is exceeded, the overflow callback fires and the `ERROR` policy terminates the stream with an overload error. This lets the system detect when it can no longer retain more data instead of growing memory indefinitely.

If business logic allows dropping old or new data when the queue is full, you can choose `DROP_OLDEST` or `DROP_LATEST` per the API semantics of the version in use. Record the number of discarded elements so operations can detect data loss.

If the requirement is durable storage of every event, consider a broker, persistent log, or bounded persistent queue with acknowledgments. In-memory buffering is only one part of a strategy, not a replacement for durable storage.

## 4. DROP: Discarding Elements When Consumer Is Not Ready

`BackpressureStrategy.DROP` discards elements emitted while downstream has no demand to receive them. New elements are not queued.

```java
Flowable<MousePosition> positions =
    mouseEvents()
        .toFlowable(BackpressureStrategy.DROP);

positions.subscribe(this::updatePointer, this::reportError);
```

For pointer positions, some intermediate events may be unnecessary. If the UI has not finished handling an earlier position, dropping an older position can be acceptable because a subsequent event will provide a newer position.

You can observe dropped elements with the `onBackpressureDrop` operator when using the `MISSING` strategy:

```java
Flowable<Event> visibleEvents =
    eventSource()
        .toFlowable(BackpressureStrategy.MISSING)
        .onBackpressureDrop(dropped ->
            metrics.recordDroppedEvent(dropped.type())
        );
```

The callback receives the dropped element, allowing controlled metrics or logging. Avoid logging full sensitive payloads; usually only event type, counts, and correlation IDs are needed.

DROP fits data that may be skipped by business rules, such as UI updates, pointer positions, or intermediate status signals. Do not use it for transactions, payment commands, or audit events if every event must be processed.

## 5. LATEST: Keeping Only the Most Recent Pending State

`BackpressureStrategy.LATEST` keeps the newest element while downstream lacks demand. If additional elements arrive before the consumer is ready, the pending value is replaced by the newer one.

```java
Flowable<Temperature> currentTemperature =
    temperatureSensor.readings()
        .toFlowable(BackpressureStrategy.LATEST);

currentTemperature
    .observeOn(Schedulers.computation())
    .subscribe(this::refreshDashboard);
```

A dashboard usually cares about the current temperature more than every intermediate sample. When the consumer is busy, keeping the newest value lets the screen update with near-current state on the next demand.

`LATEST` differs from `DROP`:

- `DROP` discards elements arriving while downstream has not caught up.
- `LATEST` replaces the pending element with the newest element, so after a busy period the consumer still has one value to receive.

This strategy does not keep history. If downstream needs to compute averages, detect peaks, or analyze fluctuation sequences, dropping intermediate samples can alter results. Determine whether the data represents replaceable state or events requiring full processing.

## 6. ERROR: Signaling an Error When Demand Cannot Be Met

`BackpressureStrategy.ERROR` raises an error when the source emits an element while downstream lacks matching demand. The adapter emits `MissingBackpressureException` to indicate the stream cannot continue under the backpressure contract.

```java
Flowable<Command> commands =
    legacyCommandSource()
        .toFlowable(BackpressureStrategy.ERROR);
```

This strategy fits when a lagging consumer must be detected immediately and the application layer can handle the overload condition. For instance, a command-processing system can reject new requests, return an overload status, or trigger load shedding upstream.

ERROR does not slow the producer down on its own. It makes the problem visible through an error signal. If upper layers immediately retry without backoff or load shedding, the system can create even more pressure.

Upon receiving `MissingBackpressureException`, examine producer rate, demand, queues, and downstream processing stages. Do not catch and ignore the error as if data had been processed successfully.

## 7. MISSING: Deferring the Policy to a Downstream Operator

`BackpressureStrategy.MISSING` adds no handling for elements exceeding demand at the conversion boundary. It is useful when you want to apply a specific backpressure operator after converting to Flowable.

```java
Flowable<Metric> metrics =
    metricObservable()
        .toFlowable(BackpressureStrategy.MISSING)
        .onBackpressureLatest();
```

In this example, the adapter picks no policy; `onBackpressureLatest()` retains the latest value downstream. You can substitute `onBackpressureDrop()`, `onBackpressureBuffer(...)`, or `onBackpressureError()` as needed.

Do not let a Flowable using MISSING pass straight to a consumer without understanding upstream and downstream behavior. MISSING does not mean the source is regulated by demand. It delegates policy selection to the rest of the pipeline.

## 8. Backpressure Operators Once You Have a Flowable

In addition to `toFlowable` strategies, RxJava has Flowable operators for choosing how to handle downstream falling behind:

| Operator | Behavior |
|---|---|
| `onBackpressureBuffer()` | Buffers pending elements; default unbounded overload must be used cautiously |
| `onBackpressureBuffer(capacity, ...)` | Sets buffer limit and overflow policy |
| `onBackpressureDrop()` | Drops elements that cannot be forwarded |
| `onBackpressureLatest()` | Keeps the newest pending element |
| `onBackpressureError()` | Emits an error when upstream exceeds intake capacity |

Example applying a drop policy and observing dropped elements:

```java
Flowable<ClickEvent> clicks =
    clickObservable()
        .toFlowable(BackpressureStrategy.MISSING)
        .onBackpressureDrop(event ->
            metrics.incrementDroppedClicks()
        );
```

Example of a capacity-bounded buffer that errors when full:

```java
Flowable<AuditEvent> auditEvents =
    auditObservable()
        .toFlowable(BackpressureStrategy.MISSING)
        .onBackpressureBuffer(
            512,
            () -> log.error("Audit buffer overflow"),
            BackpressureOverflowStrategy.ERROR
        );
```

Choosing a downstream operator makes the policy explicit, but it does not change the underlying property of the Observable source: it does not receive demand to slow down emission. When the producer can be rate-controlled, a better solution may be asking upstream to pause, throttling in the adapter, or using a Flowable source from the start.

## 9. observeOn and Prefetch Do Not Replace a Backpressure Strategy

`observeOn` shifts downstream processing onto another scheduler and uses an internal buffer to decouple emission rate from processing rate. On Flowable, this operator honors demand and uses prefetching to request a batch of elements ahead. The buffer size parameter tunes how many elements are fetched ahead.

```java
Flowable<Event> events =
    eventObservable()
        .toFlowable(BackpressureStrategy.LATEST)
        .observeOn(Schedulers.computation(), false, 128)
        .map(this::transform)
        .onBackpressureDrop();
```

In the example, the Observable source is converted with the LATEST policy; `observeOn` moves the downstream step to the computation scheduler and uses a prefetch of 128. `observeOn` does not make the original Observable source support demand. The policy at the conversion boundary must still be chosen based on data semantics.

Do not stack multiple queues without understanding total capacity. The adapter, `onBackpressureBuffer`, and `observeOn` can all retain pending data. When combining them, calculate the total elements that can reside in memory and define how the application responds when load rises.

## 10. Choosing a Strategy by Data Meaning

Start with the question: if the consumer is slow, which data is allowed to be lost?

| Data type | Usually suitable strategy | Reason |
|---|---|---|
| Latest state of a sensor or dashboard | `LATEST` | New values supersede old state |
| Skippable UI events | `DROP` | No need to process every intermediate update |
| Data needing temporary buffering during short bursts | Bounded `BUFFER` | Accepts queuing within a defined budget |
| Commands where overload must be reported explicitly | `ERROR` | Neither silently drops nor buffers indefinitely |
| Need to pick a specific downstream operator | `MISSING` combined with a backpressure operator | Policy is placed explicitly at the processing step |

A few practical guidelines:

- If every event must be processed, prefer a demand-regulatable source or a durable queuing mechanism.
- If using an in-RAM buffer, set a maximum capacity, overflow metrics, and full-buffer behavior.
- If data only represents current state, LATEST is usually better than storing every stale state.
- If dropping data is acceptable, record the dropped count to monitor processing quality.
- If choosing ERROR, have a purposeful error-handling layer; infinite retry is not a solution for overload.

## 11. Testing Backpressure With TestSubscriber

`TestSubscriber` lets you configure initial demand and request additional elements in tests. This makes it possible to observe adapter policies without generating real-world load.

Example testing BUFFER: the source emits five values, the subscriber initially requests none, and then requests in batches:

```java
TestSubscriber<Integer> buffered = new TestSubscriber<>(0L);

Observable.range(1, 5)
    .toFlowable(BackpressureStrategy.BUFFER)
    .subscribe(buffered);

buffered.assertNoValues();

buffered.request(2);
buffered.assertValues(1, 2);

buffered.request(3);
buffered.assertValues(1, 2, 3, 4, 5);
buffered.assertComplete();
```

Testing LATEST: with zero demand, the source emits five values; then the subscriber requests one element and receives the newest pending value:

```java
TestSubscriber<Integer> latest = new TestSubscriber<>(0L);

Observable.range(1, 5)
    .toFlowable(BackpressureStrategy.LATEST)
    .subscribe(latest);

latest.assertNoValues();

latest.request(1);
latest.assertValue(5);
latest.assertComplete();
```

Testing ERROR: the subscriber has not requested data yet, so the source immediately exceeds demand:

```java
TestSubscriber<Integer> failing = new TestSubscriber<>(0L);

Observable.range(1, 5)
    .toFlowable(BackpressureStrategy.ERROR)
    .subscribe(failing);

failing.assertError(MissingBackpressureException.class);
```

You can test DROP using a callback counting dropped elements:

```java
AtomicInteger dropped = new AtomicInteger();
TestSubscriber<Integer> dropSubscriber = new TestSubscriber<>(0L);

Observable.range(1, 5)
    .toFlowable(BackpressureStrategy.MISSING)
    .onBackpressureDrop(value -> dropped.incrementAndGet())
    .subscribe(dropSubscriber);

dropSubscriber.request(1);
dropSubscriber.assertNoValues();
assertEquals(5, dropped.get());
dropSubscriber.assertComplete();
```

The tests above use finite synchronous sources to clarify behavior at zero demand. With asynchronous or hot sources, control emission timing and synchronize tests so results do not depend on machine speed.

## 12. Common Mistakes When Converting Observable to Flowable

- **Assuming changing the type automatically slows the producer.** `toFlowable` creates a backpressure-handling boundary; the original Observable still receives no demand.
- **Using unbounded BUFFER for infinite streams.** If the producer outpaces the consumer over a long period, the queue can exhaust memory.
- **Using DROP for data that must be audited.** Dropped elements cannot be reprocessed from the buffer.
- **Using LATEST for event sequences needing history.** Intermediate values can be overwritten before the consumer receives them.
- **Using ERROR without handling overload.** `MissingBackpressureException` must be observed and turned into appropriate action.
- **Choosing MISSING and forgetting the downstream operator.** MISSING does not resolve rate mismatches on its own; explicitly specify a handling operator.
- **Thinking observeOn solves all backpressure.** It has its own prefetch and queue, but does not make the source Observable support demand.
- **Creating multiple queues without calculating total memory.** Buffers in the adapter, operators, and schedulers can add up.
- **Not testing with zero demand.** Tests that always request unbounded elements rarely catch policy bugs when consumers are slow.

## 13. Practice Exercise

An application receives two streams from a legacy library. The first stream is temperature readings, where a dashboard only needs the latest value. The second stream is payment events, where every event must be processed and reconciled.

Design the conversions:

1. Convert the temperature stream from Observable to Flowable using an appropriate strategy to retain the latest state.
2. Convert the payment stream using a bounded policy to detect overload; explain why a RAM buffer is not a durable storage solution.
3. Identify when DROP can be used and when dropping events is prohibited.
4. Explain the role of MISSING when wanting to apply `onBackpressureBuffer` or `onBackpressureDrop` downstream.
5. Write tests with `TestSubscriber(0L)` to verify BUFFER, LATEST, and ERROR behavior.
6. Propose metrics to monitor: dropped element count, buffer overflow count, backpressure error count, and processing latency.

After completing this, explain the difference between Flowable demand and Observable emission rate, as well as why a backpressure strategy must reflect the meaning of the data.
