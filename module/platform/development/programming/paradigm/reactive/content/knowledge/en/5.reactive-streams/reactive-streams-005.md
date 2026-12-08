# Processor: Intermediate Role That Both Receives and Emits Data

In the `REACTIVE_PROGRAMMING` module, we learn how to organize asynchronous event streams under the Publisher–Subscriber contract and Reactive Streams backpressure mechanism, while practicing `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem. A notable component in this contract is the **Processor**: an object standing between both sides of a stream, both receiving data from upstream as a `Subscriber` and supplying data to downstream as a `Publisher`.

A Processor is useful when you need a processing boundary capable of receiving an input stream, applying custom policies, and emitting an output stream. Because it participates in both sides of the protocol, a Processor must manage signal lifecycles and backpressure on both input and output. Simply implementing the two method sets is not enough; the component must also preserve the Reactive Streams contract.

## 1. What Is a Processor?

In the Reactive Streams library, the `org.reactivestreams.Processor<T, R>` interface is defined by combining both roles:

```java
public interface Processor<T, R>
        extends Subscriber<T>, Publisher<R> {
}
```

- `T` is the data type the Processor receives from upstream.
- `R` is the data type the Processor emits to downstream.
- The `Subscriber<T>` side allows upstream to invoke `onSubscribe`, `onNext`, `onError`, and `onComplete` on the Processor.
- The `Publisher<R>` side allows downstream to subscribe to the Processor and receive a `Subscription` along with output signals.

For example, a Processor might receive an `Order`, check the order status, and emit an `OrderSummary`. Input and output data may be the same type or different types; the interface does not mandate a specific transformation.

```mermaid
flowchart LR
    U[Upstream Publisher T] -->|subscribe and input signals| P[Processor T, R]
    P -->|output signals| D[Downstream Subscriber R]
    D -.->|request and cancel| P
    P -.->|request and cancel| U
```

A Processor is a protocol bridge, not a generic name for all operators. An operator like `map` also sits between a source and a subscriber in a pipeline, but its API is usually represented as a new Publisher composed from the preceding Publisher. A Processor exposes both `Subscriber` and `Publisher` roles simultaneously on the same object.

## 2. Two Sides of the Subscription Lifecycle

A Processor participates in two separate subscription relationships. Upstream subscribes the Processor as a subscriber; downstream subscribes to the Processor as a publisher.

```java
import org.reactivestreams.Processor;
import org.reactivestreams.Publisher;
import org.reactivestreams.Subscriber;

void connect(
        Publisher<Event> upstream,
        Processor<Event, Event> processor,
        Subscriber<Event> downstream) {

    processor.subscribe(downstream);
    upstream.subscribe(processor);
}
```

The snippet illustrates how the interface roles are wired together; `processor` here is an already-built implementation. Subscribing downstream first allows the Processor to set up its receiving side before upstream begins emitting data. An implementation must still handle callback ordering properly per the contract and must not assume upstream will always emit immediately after `subscribe`.

The main steps proceed as follows:

1. Downstream calls `processor.subscribe(downstream)`. The Processor must provide the subscriber with a `Subscription` so the subscriber can request data or cancel.
2. Upstream calls `upstream.subscribe(processor)`. Upstream passes its `Subscription` to the Processor via `onSubscribe`.
3. The Processor decides how much data to request from upstream based on downstream demand and internal acceptance capacity.
4. Upon receiving `onNext(T)`, the Processor can transform, filter, validate, or forward data and emit `onNext(R)` downstream.
5. When upstream emits `onError` or `onComplete`, the Processor propagates the appropriate terminal signal downstream according to its policy.

The two sides have two distinct subscription objects: the subscription upstream hands to the Processor and the subscription the Processor hands to downstream. The Processor is responsible for linking demand and cancellation between both sides. You should not treat these two subscriptions as the same object or assume every `request` call can be forwarded verbatim across the boundary.

## 3. A Processor Must Uphold the Signal Contract

Because it is both a Subscriber and a Publisher, a Processor must respect the rules on both ends:

- Subscriber side: accept `onSubscribe` from upstream, do not process data before having a valid subscription, and do not request data after canceling or terminating.
- Publisher side: each downstream subscriber must receive `onSubscribe` before data or terminal signals; only emit `onNext` when corresponding demand exists.
- `onError` and `onComplete` signals are terminal signals. After either signal, emit no further `onNext` or a second terminal signal for the same subscription.
- Signals on a subscription must be serialized. The Processor must not concurrently invoke `onNext` and `onComplete` on the same subscriber in a way that violates signal ordering.
- When downstream cancels the subscription, the Processor must stop emitting data to that subscriber and apply the appropriate upstream cancellation policy.

A Processor does not automatically become thread-safe simply by implementing the Reactive Streams interface. Safety under concurrent thread calls, signal serialization, and internal state protection depend on the implementation. If upstream can call concurrently or data arrives from multiple sources, the Processor must handle that situation explicitly.

## 4. How Does Backpressure Flow Through a Processor?

Backpressure is the hardest part of designing a Processor. Downstream sends `request(n)` to the subscription provided by the Processor. The Processor must translate that demand into an upstream request strategy while accounting for elements pending processing or sitting in a buffer.

In the case of a simple one-to-one transformation, the Processor can request from upstream according to the amount of data downstream needs, provided no elements are buffered and the transformation does not change element count. However, many processing operations do not have a one-to-one relationship:

| Processing Type | Input-to-Output Relationship | What the Processor Must Account For |
|---|---|---|
| `map` | One input produces one output | Can maintain nearly one-to-one demand if no other buffer exists |
| `filter` | One input may produce no output | May need to request more upstream to satisfy output demand |
| Expanding one element into many | One input produces many outputs | Must bound pending outputs and manage remaining demand |
| Grouping or aggregating | Many inputs produce one output | May need to accumulate data before emitting while bounding memory |

For instance, downstream requests one element. If the Processor filters out three input elements before the fourth passes the condition, the Processor may need to request additional upstream data to produce one output element. Conversely, if one input element expands into one thousand output elements, the Processor cannot emit all thousand when downstream only requested one.

A buffered Processor must clearly define:

- Buffer capacity and how to limit the amount of data requested from upstream.
- Behavior when the buffer is full: stop requesting upstream, signal an error, drop elements according to policy, or use another defined mechanism.
- How remaining demand is calculated after emitting data.
- What happens when downstream cancels the subscription while data remains in the buffer.

There is no single buffer policy suitable for every application. Unbounded buffers can mask slow downstream processing and cause continuous memory growth. Drop policies can lose business data. Signaling an error when full may suit systems that must preserve data and fail explicitly. Choose based on the requirements of the data flow.

```mermaid
flowchart TD
    A[Downstream request n] --> B[Processor calculates demand and buffer]
    B --> C{Can accept more?}
    C -->|Yes| D[Request upstream appropriately]
    C -->|No| E[Hold demand, stop requesting, or apply full policy]
    D --> F[Receive onNext from upstream]
    F --> G[Transform or filter]
    G --> H{Output demand exists?}
    H -->|Yes| I[Emit onNext downstream]
    H -->|Not yet| J[Hold in bounded buffer]
    J --> B
    I --> B
```

The diagram describes high-level responsibilities. The exact algorithm depends on the transformation, subscriber count, and buffer structure of the implementation.

## 5. Error, Completion, and Cancellation Signals

A Processor must decide how to forward terminal signals between both sides while ensuring each downstream subscription has a valid lifecycle.

**Error from upstream.** When upstream calls `onError(error)`, the Processor typically forwards that error downstream via `onError(error)`. If the Processor has custom error handling, it can map or replace the error according to its published contract. After downstream receives the terminal error signal, emit no further elements for that subscription.

**Completion from upstream.** When upstream calls `onComplete()`, the Processor may flush any validly accumulated data and then send `onComplete` downstream. This order matters: do not signal completion before finishing emission of elements the implementation committed to emit.

**Cancellation from downstream.** When a subscriber cancels the subscription, the Processor needs to stop emitting data to that subscriber. If there is only one downstream subscriber, cancellation usually leads to canceling upstream to avoid continuing work with no consumer left. If multiple subscribers are supported, the policy can be more complex: one subscriber canceling does not necessarily mean all subscribers canceled. The implementation must clearly specify upstream stopping conditions.

**Internal errors.** If a transformation inside the Processor fails, the Processor must terminate the corresponding path with `onError`, release resources, and avoid emitting further data afterward. Do not let an exception escape from a callback expecting upstream or downstream to automatically interpret it as an error signal.

## 6. How Many Downstreams Can a Processor Serve?

The `Publisher` interface allows an object to be subscribed to by multiple subscribers, but that does not mean every Processor implementation supports multiple subscribers. This is an implementation design decision.

| Support Mode | Common Behavior | What Must Be Documented |
|---|---|---|
| Unicast | Accepts only one downstream subscriber | How registering a second subscriber is handled |
| Multicast | Emits data to multiple active subscribers | How demand across subscribers is coordinated |
| Replay | Late subscribers can receive part of prior data | History limits, retention duration, and capacity |

With multicast, each subscriber has its own demand. A Processor cannot simply take each subscriber's `request(n)` and sum them all into the upstream request count without considering the emission policy. If one subscriber is slower than others, the implementation must decide whether to wait for the slow subscriber, buffer separately, drop data for that subscriber, or terminate its subscription. These choices directly affect latency, memory, and data completeness.

Therefore, when using an existing Processor, carefully read its unicast/multicast, replay, buffer, and cancellation policies. Do not infer these capabilities solely from the `Processor` interface name.

## 7. Processor in Reactor Applications

When programming with Reactor, most ordinary stream transformations should be expressed using `Flux` or `Mono` operators. For example, filtering paid orders and converting them into summaries can be written directly:

```java
Flux<OrderSummary> summaries = orders
    .filter(Order::isPaid)
    .map(OrderSummary::from);
```

This is an operator Publisher–Subscriber pipeline. It produces a new stream from the input stream, and Reactor manages subscriptions and backpressure across operators. This code does not create an `org.reactivestreams.Processor` object.

If the application needs to receive events pushed from an external source and expose them as a Publisher, Reactor offers the `Sinks` API. The following example illustrates an event emission gateway for subscribers:

```java
Sinks.Many<OrderEvent> sink =
    Sinks.many().multicast().onBackpressureBuffer();

Flux<OrderEvent> events = sink.asFlux();

Sinks.EmitResult result = sink.tryEmitNext(orderEvent);
if (result.isFailure()) {
    // Handle emission failure according to application policy.
}
```

`Sinks` provides an API for a producer to actively emit data; `asFlux()` exposes the stream to subscribers. This is a useful pattern for externally pushed event sources, but `Sinks.Many` is not a `Processor`: it does not act as a `Subscriber` to directly receive a subscription and signals from an upstream Publisher. When you need to connect two Publishers via processing steps, prefer Reactor operators. When you need a manual data-emission gateway, consider `Sinks` and choose an emission policy explicitly.

Additionally, do not confuse `org.reactivestreams.Processor` with the JDK's `java.util.concurrent.Flow.Processor`. Both APIs serve similar roles yet use `Publisher`, `Subscriber`, and `Subscription` types from different packages; you cannot directly pass an implementation of one API where the other API is expected without an adapter.

## 8. Testing a Processor

A Processor test should verify both output data and the signal contract. For a concrete `ParsingProcessor` implementation that receives number strings and emits integers, you can use `StepVerifier` following this pattern:

```java
Processor<String, Integer> processor = new ParsingProcessor();

StepVerifier.create(processor)
    .then(() -> Flux.just("12", "7").subscribe(processor))
    .expectNext(12, 7)
    .verifyComplete();
```

In the example, `ParsingProcessor` is an application implementation; its code must guarantee the Reactive Streams rules mentioned earlier. `StepVerifier` subscribes as downstream first, then `then` connects a test upstream. The test verifies that two values are converted and the completion signal arrives properly downstream.

You can test the error path similarly:

```java
Processor<String, Integer> processor = new ParsingProcessor();

StepVerifier.create(processor)
    .then(() -> Flux.just("12", "invalid").subscribe(processor))
    .expectNext(12)
    .expectError(NumberFormatException.class)
    .verify();
```

If the Processor supports backpressure, test with initial demand of zero or one element:

```java
Processor<String, Integer> processor = new ParsingProcessor();

StepVerifier.create(processor, 0)
    .thenRequest(1)
    .then(() -> Flux.just("12", "7").subscribe(processor))
    .expectNext(12)
    .thenCancel()
    .verify();
```

The last test verifies that downstream requests only one element and then cancels. Depending on the implementation, add tests verifying that upstream is canceled when no subscriber needs data, buffers do not exceed limits, signals are not emitted after termination, and multiple subscribers receive data according to the documented policy.

## 9. When Should You Use a Processor?

A Processor is appropriate when the application genuinely needs a component with both sides of the protocol: receiving data as a Subscriber and publishing results as a Publisher. For instance, an adapter might receive callbacks from upstream, apply a custom protocol, and emit a different stream; or a ready-made component might provide a controlled buffer and fan-out policy.

Before writing a Processor yourself, clearly define input/output data types, supported subscriber count, demand policy, buffer capacity, error handling, completion, cancellation, and synchronization. These are parts of the contract that the implementation must uphold.

In ordinary Reactor pipelines, using `map`, `filter`, `flatMap`, `publishOn`, and appropriate operators is usually simpler and lets the library manage most protocol details. Use `Sinks` when you need a manual event-emitting API. Only choose a Processor when you need a single object that is both Subscriber and Publisher and have a clear reason for that boundary.

Understanding the Processor role helps you see backpressure and subscription lifecycles on both sides of an intermediate component. It also helps distinguish three common needs: transforming a stream with operators, receiving pushed data with a sink, and implementing a true Reactive Streams bridge.
