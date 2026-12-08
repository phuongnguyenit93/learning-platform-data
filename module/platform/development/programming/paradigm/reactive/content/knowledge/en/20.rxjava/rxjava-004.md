# Subject and Processor: Emitting Data and Forwarding Signals

In the **RxJava** chapter of the `REACTIVE_PROGRAMMING` module, we learn how to organize asynchronous event streams under the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. When integrating callbacks, event listeners, or an externally pushed data source, an application sometimes needs an object that both receives data from a producer and broadcasts it to multiple consumers. RxJava provides two common type groups for this need: **Subject** and **Processor**.

Subject belongs to the `Observable`/`Observer` model: it receives signals as an Observer and emits signals as an Observable. Processor belongs to the `Flowable`/Reactive Streams model: it receives signals as a Subscriber and emits signals as a Publisher, thereby participating in the backpressure contract. The two groups have similar usage patterns but differ in their consumption protocol. Choosing the right type helps an application control demand, handle terminal signals, and avoid errors when multiple threads emit data concurrently.

## 1. Subject as a Bridge Between Observer and Observable

In RxJava, `Subject<T>` is both an `Observable<T>` and an `Observer<T>`. A producer can call `onNext`, `onError`, or `onComplete` on a Subject; consumers can subscribe to receive those signals.

```java
import io.reactivex.rxjava3.subjects.PublishSubject;
import io.reactivex.rxjava3.subjects.Subject;

Subject<String> events = PublishSubject.<String>create();

events.subscribe(
    value -> System.out.println("Received: " + value),
    error -> System.err.println("Error: " + error.getMessage()),
    () -> System.out.println("Source completed")
);

events.onNext("ORDER_CREATED");
events.onNext("ORDER_PAID");
events.onComplete();
```

`PublishSubject` emits new elements to currently subscribed Observers. A subscriber registering after an event has already been emitted will not receive past events. A Subject is a hot source: calling `onNext` can emit immediately to current Observers without waiting for a new subscription to start the source.

A Subject can also receive data from another Observable because it implements `Observer`:

```java
Observable<Event> upstream = eventSource.readEvents();
Subject<Event> bridge = PublishSubject.create();

upstream.subscribe(bridge);
bridge.subscribe(this::handleEvent);
```

In the example, `bridge` receives signals from `upstream` and emits them to Observers subscribed to the bridge. If you need to receive events from the very beginning, set up the necessary Observers before the hot source starts emitting to avoid missing early signals.

## 2. Subject Types and Replay Policies

RxJava provides several Subject implementations. They differ mainly in how they handle late subscribers:

| Type | Data a new subscriber receives | Suitable use cases |
|---|---|---|
| `PublishSubject` | Only elements emitted after subscribing | Event bus, live notifications |
| `BehaviorSubject` | Most recent value, followed by new elements | Current state such as UI selection or device status |
| `ReplaySubject` | Stored history according to the replay policy | Event caching or replaying part of history |
| `AsyncSubject` | Only the final element when the source completes successfully | Sharing the final result of a finite computation |

Example of `BehaviorSubject` retaining the latest value:

```java
BehaviorSubject<String> connectionState =
    BehaviorSubject.createDefault("DISCONNECTED");

connectionState.onNext("CONNECTING");
connectionState.onNext("CONNECTED");

connectionState.subscribe(state ->
    System.out.println("Current state: " + state)
);
```

An Observer subscribing later receives `CONNECTED` and then continues receiving subsequent updates. Therefore, `BehaviorSubject` fits when consumers need the latest state.

`ReplaySubject` can bound the number of retained elements:

```java
ReplaySubject<Event> recentEvents = ReplaySubject.createWithSize(100);
```

A late subscriber receives elements still within the replay limit. Do not use unbounded replay for long-lived streams if history can grow continuously, because retained elements occupy memory.

`AsyncSubject` emits only the final value upon receiving `onComplete`. If the source terminates with `onError`, subscribers receive the error instead of the final value. This fits the final outcome of a finite source, not an event stream needing continuous updates.

## 3. Subject Has No Backpressure

Subject emits under the `Observable` model, with no `Subscription.request(n)`. An Observer cannot request a specific number of elements or tell the Subject its consumption rate. If the producer emits faster than the consumer processes, the Subject does not automatically throttle emissions based on demand.

This can be acceptable for lightweight event streams with a controlled frequency and fast consumers. For streams that can emit large bursts, consider:

- Placing limits or queues at the ingestion layer before calling `onNext`.
- Moving data into a pipeline with explicit buffer/drop policies.
- Using `Flowable` and Processor if backpressure compliance is required.
- Monitoring emission rate, processing latency, and dropped event counts.

Do not assume that `observeOn` turns a Subject into a backpressure-enabled source. `observeOn` shifts callbacks to another scheduler and can use an internal queue, but Observable still has no downstream request protocol to throttle the producer.

## 4. Subject and Thread Safety When Multiple Threads Emit Signals

A Subject's signal-emitting methods such as `onNext`, `onError`, and `onComplete` must not be called concurrently from multiple threads. ReactiveX requires signals to be serialized. If multiple callbacks or threads can emit into a Subject at the same time, use the `toSerialized()` wrapper:

```java
Subject<Event> eventBus = PublishSubject.<Event>create()
    .toSerialized();

eventBus.onNext(new Event("A"));
```

The serialized wrapper serializes signal emission calls, including reentrant emissions. It protects the signal contract when producers contend, but it does not make business logic inside producers thread-safe and does not automatically rate-limit emissions.

Keep a reference to the serialized Subject and emit only through that reference. If part of the code still calls the original Subject directly, that emission path can bypass serialization.

## 5. Processor as a Bridge Between Subscriber and Publisher

In RxJava 3, `FlowableProcessor<T>` is a type that is both a `Flowable<T>` and implements the role of `org.reactivestreams.Processor<T, T>`. It receives signals from an upstream Subscriber and publishes data to downstream Subscribers. Unlike Subject, the downstream side of a Processor uses `Subscription` and demand.

```java
import io.reactivex.rxjava3.processors.FlowableProcessor;
import io.reactivex.rxjava3.processors.PublishProcessor;

FlowableProcessor<Event> processor = PublishProcessor.create();

processor.subscribe(event -> handleEvent(event));

processor.onNext(new Event("ORDER_CREATED"));
processor.onComplete();
```

`PublishProcessor` emits new elements to currently subscribed Subscribers. Because it is a `Flowable`, Subscribers must request data using `request(n)`. A Processor can receive data from another Publisher:

```java
Flowable<Event> upstream = eventSource.readFlowable();
FlowableProcessor<Event> processor = PublishProcessor.create();

upstream.subscribe(processor);
processor.subscribe(this::handleEvent);
```

Here, the Processor sits between upstream and downstream. It receives `onSubscribe`, `onNext`, `onError`, and `onComplete` from upstream, while providing a Publisher for Subscribers that register with it.

## 6. Types of Processor

Common Processors have replay policies corresponding to familiar Subjects:

| Processor | Replay policy | Notes |
|---|---|---|
| `PublishProcessor` | Emits only new elements to current Subscribers | Does not retain history for late Subscribers |
| `BehaviorProcessor` | Emits the most recent value and new elements | Fits current state; needs an initial value if state is needed immediately |
| `ReplayProcessor` | Replays history according to configuration | Needs replay bounds to control memory |
| `AsyncProcessor` | Emits the final element when upstream completes | Intended for the final result of a finite source |

Example of a Processor holding the most recent connection state:

```java
BehaviorProcessor<String> state =
    BehaviorProcessor.createDefault("DISCONNECTED");

state.onNext("CONNECTED");

state.subscribe(value -> System.out.println("State: " + value));
```

A new Subscriber receives the latest state value per `BehaviorProcessor`'s policy, while still being subject to Flowable demand rules. Do not confuse replaying the latest state with replaying the entire history; those are two different policies.

## 7. Backpressure and Behavior When Downstream Does Not Request Data

Processor belongs to the `Flowable` model, so downstream can control the number of emitted elements via `request(n)`. However, each implementation has its own policy when the producer emits data while a Subscriber has no demand.

For example, `PublishProcessor` does not maintain a separate queue per Subscriber. If a Subscriber has not requested data and the Processor emits a new element, that Subscriber can receive `MissingBackpressureException` and terminate. Other Subscribers that have demand can continue according to their subscription state.

Explicit demand can be illustrated using `TestSubscriber`:

```java
FlowableProcessor<Integer> processor = PublishProcessor.create();
TestSubscriber<Integer> subscriber = new TestSubscriber<>(0L);

processor.subscribe(subscriber);

subscriber.request(1);
processor.onNext(10);

subscriber.assertValue(10);

processor.onComplete();
subscriber.assertComplete();
```

The Subscriber starts with zero demand. After requesting one element, it receives `10`. Then the Processor emits the completion signal. If the producer emits when there is no demand, behavior depends on the Processor implementation and overflow policy; test the exact Processor type you use.

If a downstream Subscriber processes slowly, you can place a buffer on that consumption branch after the Processor:

```java
processor
    .onBackpressureBuffer(256)
    .subscribe(slowSubscriber);
```

The buffer on this downstream branch receives demand from the slow Subscriber and can request data from the Processor while holding up to 256 pending elements for that Subscriber. When the limit is exceeded, this branch terminates with an overflow error. You can choose a drop strategy if the business allows losing elements. If multiple Subscribers have different speeds, each branch needs an appropriate policy; a buffer on one branch does not automatically protect other branches. Unbounded buffers risk continuous memory growth and should not be used as the default overload handler.

## 8. Serializing Processor Signals

Like Subject, a Processor's signal-receiving methods must not be called concurrently if the implementation requires serialized signals. RxJava provides `toSerialized()` to create a serializing wrapper:

```java
FlowableProcessor<Event> eventProcessor =
    PublishProcessor.<Event>create().toSerialized();
```

Producers can emit via `eventProcessor.onNext(...)` from multiple threads while signals are serialized through the wrapper. This protects signal ordering at the Processor boundary; actual ordering among contending producers still depends on when they invoke the wrapper. If business ordering must follow a sequence number or event time, sort or coordinate explicitly instead of relying on lock acquisition order across threads.

Serialization also does not replace backpressure. It ensures signals do not overlap in violation of the contract, but it does not create Subscriber demand and does not solve slow downstream consumption.

## 9. Terminal Signals and Lifecycle

Both Subject and Processor follow the terminal signal lifecycle:

- `onComplete()` terminates the source successfully.
- `onError(Throwable)` terminates the source with an error.
- After a terminal signal, no more `onNext` or other terminal signals may be emitted for the same source.
- `null` must not be emitted via `onNext`; Reactive Streams and RxJava do not accept `null` as an element.

With Subject, an Observer receives a `Disposable` on subscribe and can dispose to stop receiving signals. With Processor, a Subscriber receives a `Subscription` and can `cancel()`; the Processor must apply the appropriate policy toward upstream. If a Processor has multiple Subscribers, one Subscriber canceling does not necessarily mean the entire Processor terminates.

Subject/Processor are stateful objects that may be referenced by many components. Clearly define who owns the right to call `onComplete` or `onError`, when the source is closed, and which component is responsible for releasing the upstream subscription. Avoid letting multiple components independently terminate a shared event bus.

## 10. Subject, Processor, and Standard Operators

Not every data transformation needs a Subject or Processor. For a pipeline transforming one source into another, prefer pure operators:

```java
Flowable<OrderView> views = orders
    .filter(Order::isPaid)
    .map(OrderView::from);
```

`map`, `filter`, `flatMap`, and other operators keep the pipeline in the Publisher–Subscriber model without creating a separate stateful emission point. Subject or Processor fits when you need a manually controlled emission gateway, to bridge external callbacks, or to share a hot source among multiple consumers.

| Need | Usually suitable choice |
|---|---|
| Observable source pushed from callbacks, no backpressure needed | Subject |
| Flowable source pushed from callbacks and needing demand | FlowableProcessor |
| Only transforming data from an existing Publisher | Operators `map`, `filter`, `flatMap`, etc. |
| Sharing the latest state to multiple consumers | `BehaviorSubject` or `BehaviorProcessor` depending on protocol |
| Needing bounded history replay | `ReplaySubject` or `ReplayProcessor` |

## 11. Testing Subject and Processor

RxJava provides `TestObserver` for Observable/Subject and `TestSubscriber` for Flowable/Processor. They help verify values, errors, completion, and demand.

Testing `PublishSubject`:

```java
PublishSubject<Integer> subject = PublishSubject.create();
TestObserver<Integer> observer = subject.test();

subject.onNext(1);
subject.onNext(2);
subject.onComplete();

observer.assertValues(1, 2);
observer.assertComplete();
observer.assertNoErrors();
```

Testing a Processor with zero initial demand:

```java
PublishProcessor<Integer> processor = PublishProcessor.create();
TestSubscriber<Integer> subscriber = processor.test(0L);

subscriber.request(1);
processor.onNext(7);

subscriber.assertValue(7);

processor.onComplete();
subscriber.assertComplete();
subscriber.assertNoErrors();
```

Add tests for late subscribers, error termination, subscription cancellation, concurrent emissions from multiple producers, and downstream lacking demand. For Subject/Processor types with replay, verify the exact number of retained and replayed elements. For Processors with backpressure, also verify overflow behavior according to the implementation.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using Subject when downstream needs backpressure | No request protocol to throttle consumers | Use Flowable/Processor or design a bounded queue |
| Using `PublishSubject` and expecting late subscribers to get history | Events emitted before subscribe are missed | Choose Behavior/Replay if replay is needed |
| Using unbounded Replay for long-lived sources | Memory grows with history | Bound element count or replay time |
| Calling `onNext` concurrently on Subject/Processor | Signals can overlap and violate the contract | Use `toSerialized()` or serialize producers |
| Thinking serialization handles backpressure automatically | Slow consumers can still cause overload | Choose Processor and an appropriate buffer/drop policy |
| Multiple components calling `onComplete` | Source lifecycle becomes unpredictable | Designate a single component that owns termination |
| Using Subject to replace all operators | Adds unnecessary state and coordination points | Prefer operator pipelines when no manual emission gateway is needed |

## 13. Selection and Usage Process

Before introducing a Subject or Processor into an application, determine:

1. **Does the emission source need manual control?** If not, keep the pipeline using standard operators.
2. **Does downstream need backpressure?** Choose Subject for Observable without demand; choose FlowableProcessor when request/cancel protocol is needed.
3. **What should late subscribers receive?** Choose Publish, Behavior, Replay, or Async according to data policy.
4. **Do multiple threads emit signals?** Use `toSerialized()` or an explicit serialization mechanism.
5. **What happens when downstream is slow?** Define demand, buffer, overflow, or drop; do not assume Processor retains every element automatically.
6. **Who owns the lifecycle?** Designate where `onComplete`/`onError` is emitted, manage upstream subscriptions, and dispose/cancel at the right time.
7. **Have late subscribers, errors, and cancellation been tested?** Use `TestObserver` and `TestSubscriber` to verify the contract.

Subject and Processor create a stateful data-emission boundary in an RxJava application. Subject fits the Observable/Observer model without backpressure; Processor fits Flowable/Subscriber/Publisher when demand is needed. When you choose the right replay policy, signal serialization, and lifecycle, they connect external callbacks into a reactive pipeline while preserving predictable and testable behavior.
