# Observable and Flowable: Differences in Backpressure Support

In **REACTIVE_PROGRAMMING**, we process asynchronous data streams using the `Publisher–Subscriber` contract, backpressure mechanisms, and libraries such as Project Reactor. In RxJava, the two common data types for representing a multi-element stream are **`Observable<T>`** and **`Flowable<T>`**. Both can emit zero or more elements, but they differ in their data consumption contract: `Flowable` supports Reactive Streams backpressure, whereas `Observable` has no `request(n)` demand protocol.

This difference determines how a consumer behaves when a source emits faster than it can consume. Choosing the right source type helps control the amount of pending data, avoid memory accumulation, and cleanly connect RxJava with Reactor or other Reactive Streams libraries.

## 1. The Core Difference

`Observable` uses RxJava's Observer protocol. The Observer receives `onNext`, `onError`, and `onComplete`, and can unsubscribe via a `Disposable`. The Observer does not send the number of elements it wants to receive upstream.

`Flowable` implements the `org.reactivestreams.Publisher` interface. The Subscriber receives a `Subscription` via `onSubscribe`, and can then request data using `request(n)` and cancel using `cancel()`. The Publisher must honor demand and not emit `onNext` beyond the remaining requested count.

| Characteristic | `Observable<T>` | `Flowable<T>` |
|---|---|---|
| Protocol | RxJava Observer | Reactive Streams `Publisher–Subscriber` |
| Registration | `Observer` receives `Disposable` | `Subscriber` receives `Subscription` |
| Data requests | No `request(n)` | Has `request(n)` |
| Backpressure | Not supported at the protocol level | Supported per the Reactive Streams contract |
| Unsubscribing | `Disposable.dispose()` | `Subscription.cancel()` or RxJava's corresponding dispose API |
| Common sources | UI events, callbacks, event streams without demand | Data needing throttling, demand-driven sources, Reactive Streams integration |

Both `Observable` and `Flowable` can be cold or hot; cold/hot is a property of when and how the source emits data, not another name for having or lacking backpressure. A cold `Observable` still has no `request(n)`, and a hot `Flowable` still has to define how to handle an external source that cannot slow down.

## 2. How Does Backpressure Work With Flowable?

When a Subscriber subscribes, the Publisher provides a `Subscription`. The Subscriber can start with zero demand and then request more elements when ready:

```text
Subscriber                         Flowable
    |                                  |
    |--------- subscribe ------------>|
    |<-------- onSubscribe ------------|
    |                                  |
    |---------- request(2) ----------->|
    |<----------- onNext(A) -----------|
    |<----------- onNext(B) -----------|
    |                                  |
    |---- done processing, request(1)->|
    |<----------- onNext(C) -----------|
```

If the Subscriber has not requested more data, the Flowable must not emit additional `onNext` signals for that subscription. When the consumer finishes processing and has capacity to receive more, it sends a new request.

For example, `Flowable.range` can emit according to exact demand:

```java
Flowable<Integer> numbers = Flowable.range(1, 5);

TestSubscriber<Integer> subscriber = new TestSubscriber<>(0L);
numbers.subscribe(subscriber);

subscriber.assertNoValues();

subscriber.requestMore(2);
subscriber.assertValues(1, 2);

subscriber.requestMore(3);
subscriber.assertValues(1, 2, 3, 4, 5);
subscriber.assertComplete();
```

`TestSubscriber` starts with zero demand. The first two elements are emitted only after `requestMore(2)`; the remaining three elements are emitted after the next request. This is a direct way to test that the source honors demand.

Backpressure throttles the number of elements permitted to be emitted, not the rate of elements per second. If you need to limit requests over time, you still need a rate limiter or appropriate time-throttling operators.

## 3. Observable Has No Demand to Throttle Upstream

With `Observable`, the Observer subscribes and receives elements as the source emits them. There is no `request(n)` API for the Observer to say it is only ready to receive two more elements.

```java
Observable<Integer> numbers = Observable.range(1, 5);

numbers.subscribe(
    value -> System.out.println("received: " + value),
    error -> System.err.println("failed: " + error),
    () -> System.out.println("completed")
);
```

The source emits elements according to its own semantics; the consumer does not throttle the source with demand. If downstream is slow due to blocking processing or an asynchronous boundary with a queue, data may have to wait in that queue. When the arrival rate stays higher than the processing rate, the amount of queued data can grow and cause memory pressure.

This does not mean every `Observable` automatically creates an unbounded queue. How much data is retained depends on the specific source, operators, and schedulers. What is certain is that the `Observable` protocol does not provide backpressure to ask upstream to reduce emissions.

For UI events, receiving every intermediate change is sometimes unnecessary. Operators like `debounce`, `sample`, or `throttleFirst` can reduce the number of events based on business semantics. These are event filtering or sampling; they do not add a `request(n)` protocol to `Observable`.

## 4. Choosing Observable or Flowable?

Choose a type based on source characteristics and data requirements:

| Situation | Usually suitable choice | Reason |
|---|---|---|
| UI events or callbacks at a moderate rate | `Observable` | Simple Observer API, usually no per-element demand needed |
| Large data needing consumer throttling | `Flowable` | Subscriber can request elements according to processing capacity |
| Source already implements Reactive Streams | `Flowable` | Connects directly via `Publisher` |
| Continuous push source that cannot slow down | `Flowable` with an appropriate overflow policy or `Observable` with filtering/sampling | Must explicitly decide whether to keep, drop, keep latest, or error |
| Processing needs to keep every element and can throttle the source | `Flowable` | Demand can propagate back to a backpressure-capable source |
| Only latest state is needed, intermediate values can be dropped | `Observable` with `sample`/`debounce` or `Flowable` with `onBackpressureLatest` | Choose based on protocol and source semantics |

Do not convert every `Observable` to `Flowable` just to change the data type name. If the source cannot throttle, the adapter must choose a policy when the consumer cannot keep up. Converting the type does not create backpressure capability in an external device, callback, or API.

## 5. Converting Non-Backpressured Sources to Flowable

RxJava provides `BackpressureStrategy` when creating a Flowable from a push source or converting an `Observable` to a `Flowable`. This strategy defines what happens when the source emits faster than downstream demand.

| Strategy | Behavior | When to consider |
|---|---|---|
| `BUFFER` | Keeps unconsumed elements in a buffer; the buffer can grow large | Only when load is bounded or explicit memory controls exist |
| `DROP` | Drops new elements when there is no demand | Data loss is acceptable, such as telemetry or secondary samples |
| `LATEST` | Keeps the latest value, replacing an older pending value | Current state matters more than intermediate history |
| `ERROR` | Signals `MissingBackpressureException` when unable to emit per demand | Want to detect overload explicitly and let the application handle it |
| `MISSING` | Applies no buffer/drop/error strategy at this source | When placing a backpressure-aware policy at a suitable downstream step |

Example of converting an `Observable` to a `Flowable` with a policy that drops new elements when downstream has not caught up:

```java
Flowable<SensorReading> readings = sensorObservable
    .toFlowable(BackpressureStrategy.DROP);
```

With `DROP`, elements arriving while downstream has no demand can be discarded. This is a business choice: the consumer will not receive every measurement. If every sample must be stored, a drop strategy is inappropriate.

### Unbounded buffers can hide overload

```java
Flowable<Event> buffered = eventObservable
    .toFlowable(BackpressureStrategy.BUFFER);
```

`BUFFER` holds elements until downstream requests and processes them. If the source emits faster than the consumer for an extended period, the queue grows with the load and can exhaust memory. Buffers only absorb short bursts; they do not fix a sustained capacity mismatch.

### LATEST for state data

```java
Flowable<Position> latestPosition = positionObservable
    .toFlowable(BackpressureStrategy.LATEST);
```

If the consumer is busy, this strategy keeps the latest value and discards older values that are replaced. It fits cases where the UI or an algorithm only needs the most recent position. Do not use it for transactional commands or events requiring full auditing.

### ERROR to reject overload explicitly

```java
Flowable<Event> checked = eventObservable
    .toFlowable(BackpressureStrategy.ERROR);
```

If the source emits when downstream lacks sufficient demand, the stream can terminate with `MissingBackpressureException`. The application can log the error, reject the request, or offload data to another storage mechanism. Do not retry immediately without limits, as that can worsen the overload.

## 6. Creating a Flowable From a Push Source With create

When integrating a callback or device yourself, `Flowable.create` requires choosing a `BackpressureStrategy`:

```java
Flowable<Integer> sensorValues = Flowable.create(emitter -> {
    for (int value : readAvailableValues()) {
        if (emitter.isCancelled()) {
            return;
        }
        emitter.onNext(value);
    }
    emitter.onComplete();
}, BackpressureStrategy.ERROR);
```

The example checks cancellation to stop emitting once the Subscriber has canceled. `ERROR` makes it clear if the source attempts to emit beyond demand. For long-lived asynchronous callbacks, register the listener on subscribe and unregister it when the emitter is disposed/canceled, typically via `setCancellable` or `setDisposable`:

```java
Flowable<SensorReading> sensorStream = Flowable.create(emitter -> {
    SensorListener listener = reading -> {
        if (!emitter.isCancelled()) {
            emitter.onNext(reading);
        }
    };

    sensor.register(listener);
    emitter.setCancellable(() -> sensor.unregister(listener));
}, BackpressureStrategy.LATEST);
```

Here, `LATEST` keeps the most recent state when the consumer is slow, while `setCancellable` unregisters the listener when the subscription is canceled. If the business requires storing every event, a bounded queue or durable store and another overflow policy are needed; `LATEST` will lose intermediate values.

Do not run an infinite emission loop on the subscribe thread if it neither checks cancellation nor has a throttling mechanism. Custom sources must respect the lifecycle, release listeners/resources, and choose a strategy matching actual emission behavior.

## 7. Flowable Has Dedicated Backpressure Operators

Besides the strategy at source creation time, `Flowable` has operators to choose how to handle an upstream that cannot keep up with downstream demand:

```java
Flowable<Long> ticks = Flowable.interval(Duration.ofMillis(10))
    .onBackpressureDrop()
    .observeOn(Schedulers.computation(), false, 32)
    .map(this::processTick);
```

`onBackpressureDrop` drops ticks when downstream is not ready. `observeOn` moves downstream processing to the computation scheduler and uses a prefetch of 32. Without `onBackpressureDrop`, a time-based source like `interval` can raise a backpressure error when unable to emit ticks according to demand. Choosing drop means the application accepts discarding some ticks.

You can replace it with `onBackpressureLatest()` if only the latest tick is needed, or a form of `onBackpressureBuffer(...)` if you want to retain data within a specific limit. Clearly define behavior when the buffer is full; do not use an unbounded buffer as a way to postpone handling overload indefinitely.

## 8. Schedulers Do Not Add Backpressure on Their Own

`subscribeOn` and `observeOn` control where execution happens; they do not replace the demand protocol. A queue at a scheduler boundary can absorb some data, but if the source cannot slow down, the queue still risks growing.

With `Observable`, for example:

```java
Observable<Event> events = eventSource()
    .observeOn(Schedulers.computation())
    .map(this::process);
```

`observeOn` moves downstream callbacks to the computation scheduler. The Observer has no `request(n)` to ask the source to pause; the operator's queue can accumulate if the source emits too quickly.

With `Flowable`:

```java
Flowable<Event> events = flowableSource()
    .observeOn(Schedulers.computation(), false, 64)
    .map(this::process);
```

`observeOn` uses prefetch to request data ahead from upstream and propagates demand via the backpressure mechanism. When downstream is slow, requesting additional data can be throttled. However, sources that do not support demand still need a strategy at the conversion boundary.

## 9. Testing the Differences With TestObserver and TestSubscriber

`TestObserver` inspects signals of `Observable`. `TestSubscriber` inspects `Flowable` and allows setting an initial demand.

```java
Observable<Integer> observable = Observable.range(1, 3);

observable.test()
    .assertResult(1, 2, 3);
```

`Observable` emits under the Observer protocol; the test cannot control upstream with `request(n)`.

With `Flowable`, you can verify demand incrementally:

```java
TestSubscriber<Integer> subscriber = new TestSubscriber<>(0L);

Flowable.range(1, 3).subscribe(subscriber);

subscriber.assertNoValues();
subscriber.requestMore(1);
subscriber.assertValues(1);

subscriber.requestMore(2);
subscriber.assertValues(1, 2, 3);
subscriber.assertComplete();
```

To test a drop policy when bridging a push source, you can hold demand at 0 and verify that no values are buffered:

```java
TestSubscriber<Integer> subscriber = new TestSubscriber<>(0L);

Observable.range(1, 5)
    .toFlowable(BackpressureStrategy.DROP)
    .subscribe(subscriber);

subscriber.assertNoValues();
subscriber.requestMore(5);
subscriber.assertNoValues();
subscriber.assertComplete();
```

`Observable.range` emits synchronously on subscribe; because the initial demand is 0 and the strategy is `DROP`, elements emitted while there is no demand are dropped. This test demonstrates that the adapter does not make a push source wait until the consumer requests.

With `BUFFER`, the same scenario can retain elements to emit after demand arrives. However, a small test does not prove a buffer is safe under heavy load; memory limits and overflow policies must be tested at an appropriate scale.

## 10. Integrating RxJava With Reactive Streams and Reactor

`Flowable` implements `org.reactivestreams.Publisher`, so it can connect directly to Reactor:

```java
Flowable<Order> rxOrders = Flowable.fromPublisher(orderPublisher);

Flux<Order> reactorOrders = Flux.from(rxOrders);
```

In the reverse direction, `Flowable.fromPublisher` can accept a `Publisher` such as Reactor's `Flux`:

```java
Flowable<Order> rxOrders = Flowable.fromPublisher(reactorFlux);
```

`Observable` does not implement Reactive Streams `Publisher`, so it must be converted via `toFlowable` with a chosen strategy:

```java
Flux<Event> reactorEvents = Flux.from(
    observableEvents.toFlowable(BackpressureStrategy.LATEST)
);
```

The `LATEST` strategy here is part of the integration contract: Reactor only receives the latest value while downstream cannot keep up. If every event must be retained, choose a different strategy and bound the buffer according to the data requirements.

## 11. Common Misconceptions

| Misconception | Reality |
|---|---|
| `Observable` and `Flowable` only differ in name | `Flowable` has `Subscription.request(n)`; `Observable` has no demand protocol |
| Converting `Observable` to `Flowable` slows down the source | The adapter must choose buffer, drop, latest, error, or missing; push sources may still emit independently |
| `BUFFER` is always safe | Buffers can grow large and exhaust memory if load exceeds capacity for a sustained time |
| `DROP` merely reduces speed | Drop loses elements; make sure the business allows data loss |
| `LATEST` is equivalent to full processing | Intermediate values may be replaced before the consumer receives them |
| `observeOn` solves backpressure | Schedulers change where work runs; only `Flowable` has a demand protocol to throttle upstream |
| Having backpressure means having a rate limit | Demand counts elements, not elements per second |
| Hot sources never support backpressure | Hot/cold and demand support are separate properties; throttling capability depends on the source and adapter |

## 12. Selection Process

Before choosing `Observable` or `Flowable`, answer:

1. Can the source honor demand and slow down its emission rate?
2. Does the consumer need to request data one element or one batch at a time?
3. If the source cannot slow down, is data allowed to be dropped or replaced by the latest value?
4. If every element must be kept, what is the maximum buffer size and what happens when it is full?
5. Does the subscription need to cancel listeners, callbacks, or source resources?
6. When connecting to Reactor or Reactive Streams libraries, does the conversion strategy preserve business semantics?
7. Do tests verify demand, overflow, drop/latest, and cancellation?

Choose `Observable` when the simple Observer protocol satisfies both source and consumer. Choose `Flowable` when producer and consumer need to coordinate via demand or when connecting to Reactive Streams. For push sources that cannot throttle, explicitly decide on buffer, drop, latest, or error at the conversion boundary. That turns the difference between the two data types into a deliberate architectural decision about data retention, latency, and resource bounds.
