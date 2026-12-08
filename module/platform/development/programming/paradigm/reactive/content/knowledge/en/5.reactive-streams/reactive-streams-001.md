# Goals and Scope of the Reactive Streams Specification

In the **REACTIVE_PROGRAMMING** module, we learn how to process asynchronous event streams using the `Publisher–Subscriber` contract, backpressure, and tools such as `Mono` and `Flux`. The common foundation of many reactive libraries on the JVM is **Reactive Streams**: a specification that defines how a Publisher emits data, how a Subscriber receives data, and how the Subscriber communicates its demand in advance.

Reactive Streams was created so that asynchronous stream processing libraries can interoperate under a shared contract, especially when a source's emission rate exceeds a consumer's processing capacity. To use it properly, you need to understand what problem the specification solves, which components it prescribes, and which decisions remain up to the library or application.

## 1. The Problem Reactive Streams Solves

Suppose a service reads events from a message broker at 50,000 events per second, while the database write step can only process 5,000 events per second. If the source keeps pushing data to the consumer without a throttling mechanism, unprocessed elements accumulate in memory. Queues can grow continuously, latency increases, and resources are eventually exhausted.

A simple approach is to have the producer wait for the consumer after each element. However, if waiting uses blocking operations across many threads, the system can waste threads, increase context-switching overhead, and reduce scalability. Different libraries may also define data-receiving and throttling APIs in incompatible ways.

Reactive Streams establishes a common contract for asynchronous data exchange oriented around **non-blocking backpressure**. The Subscriber signals the number of elements it is ready to receive; the Publisher must respect that demand. As a result, the consumer can throttle the amount of data entering the pipeline rather than allowing the source to emit without bound.

Reactive Streams does not make an inherently slow processing step faster. It provides a protocol for components to coordinate rates, limit the amount of data permitted to be forwarded, and manage the subscription lifecycle.

## 2. Core Goals

The specification aims at the following goals:

1. **Standardize communication:** define the minimal interfaces and signals so that different Publishers, Subscribers, and libraries can connect with one another.
2. **Support asynchronous streams:** data is transmitted via signals without requiring the consumer to call a blocking read API for each element.
3. **Demand-driven throttling:** the Subscriber requests the number of elements it wants to receive via `request(n)`, helping prevent the producer from emitting beyond the consumer's capacity.
4. **Lifecycle management:** the Subscriber can cancel the subscription with `cancel()`, while the Publisher signals normal completion or error using terminal signals.
5. **Enable interoperability:** a specification-compliant Publisher can connect to a Subscriber complying with the same contract, even if the two come from different libraries.

The goal of the specification is to standardize the **signaling and demand-throttling protocol**. It does not define the entire architecture of a reactive application.

## 3. Four Components in the Contract

Reactive Streams defines four core interfaces in the `org.reactivestreams` package.

| Component | Role | Primary Methods |
|---|---|---|
| `Publisher<T>` | Source capable of emitting elements of type `T` | `subscribe(Subscriber<? super T>)` |
| `Subscriber<T>` | Consumer receiving data and terminal signals | `onSubscribe`, `onNext`, `onError`, `onComplete` |
| `Subscription` | Channel for controlling demand and canceling subscription | `request(long n)`, `cancel()` |
| `Processor<T, R>` | Both receives data as a Subscriber and emits data as a Publisher | Combines both corresponding method groups |

A `Publisher` does not need to know the Subscriber's business logic details. It only needs to comply with the contract when sending signals. A `Subscriber` also does not directly control how the Publisher fetches data; it sends requests through the `Subscription` provided upon subscription.

`Processor<T, R>` is useful when a component sits between two pipeline segments: it receives elements of type `T`, transforms or processes them, and emits elements of type `R`. Higher-level libraries typically provide many operators to perform this work without requiring users to write a Processor themselves.

## 4. Signal Protocol and Basic Ordering

When a Subscriber calls `publisher.subscribe(subscriber)`, the Publisher must provide a `Subscription` via `onSubscribe`. Afterward, the Publisher may send zero or more elements via `onNext`, and then terminate with `onComplete` or `onError`.

```text
Subscriber                         Publisher
    |                                  |
    |------ subscribe(subscriber) ---->|
    |<--------- onSubscribe -----------|
    |                                  |
    |---------- request(2) ----------->|
    |<----------- onNext(A) -----------|
    |<----------- onNext(B) -----------|
    |                                  |
    |------ request(2) --------------->|
    |<----------- onNext(C) -----------|
    |<----------- onNext(D) -----------|
    |<----------- onComplete ----------|
```

The diagram illustrates a Publisher emitting four elements across two demand batches. A Publisher may emit fewer elements than requested, for instance when the source has only one element left and then completes.

Important rules of the protocol include:

- `onSubscribe` must be sent before any `onNext`, `onError`, or `onComplete` signal of that subscription.
- `onNext` may only be emitted within the limit of demand requested by the Subscriber.
- Signals on a subscription must be sent sequentially, without overlapping; the order of emitted elements must be preserved.
- A subscription terminates with `onComplete` or `onError`. After a terminal signal, the Publisher must not send any further signals for that subscription.
- `request(n)` requests `n` additional elements. The value `n` must be greater than 0; invalid requests must be handled according to the contract, where the Publisher signals an error via `onError` with `IllegalArgumentException`.
- `cancel()` asks the Publisher to stop emitting data for the subscription. Cancellation is a control signal, not a completion signal sent to the Subscriber.

`onComplete` and `onError` do not consume element demand. They are terminal signals letting the Subscriber know the stream has ended. A Publisher may also complete immediately without emitting any `onNext`.

## 5. Backpressure: Subscriber Proactively Signals Demand

Backpressure is the most defining part of Reactive Streams. Instead of letting the Publisher push an arbitrary number of elements, the Subscriber announces how many elements it can accept using `Subscription.request(n)`.

For example, when a Subscriber calls `request(10)`, the Publisher is permitted to send at most ten `onNext` signals under the current demand. Once the Subscriber finishes processing and is ready to receive more, it can request the next batch. If the Subscriber has not requested more, the Publisher must not emit beyond the remaining permitted count.

```java
final class BatchSubscriber implements Subscriber<String> {
    private static final int BATCH_SIZE = 10;
    private Subscription subscription;

    @Override
    public void onSubscribe(Subscription subscription) {
        this.subscription = subscription;
        subscription.request(BATCH_SIZE);
    }

    @Override
    public void onNext(String item) {
        process(item);
    }

    // Called by the application when the current batch is processed and it is ready for more.
    void requestNextBatch() {
        subscription.request(BATCH_SIZE);
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed");
    }

    private void process(String item) {
        System.out.println(item);
    }
}
```

The Subscriber above requests ten elements upon subscribing. After the application finishes processing the current batch, it can call `requestNextBatch()` to request ten more elements. In real-world code, you must manage when this method is called and the subscription lifecycle to match the application's processing flow.

`request(Long.MAX_VALUE)` represents unbounded demand. This usage is valid in the protocol, though it diminishes the throttling effect of backpressure on that subscription. Additionally, `request(n)` counts **the number of elements**, not bytes or memory capacity. If individual elements vary greatly in size, the application still needs to consider data size and memory strategy.

Backpressure also does not mean every component has a small buffer or that system-wide memory is always bounded. An implementation may need a buffer to bridge sources with different speeds; buffer size, prefetch strategy, and how to handle non-throttlable sources are implementation decisions. The contract requires not emitting beyond demand, but it does not prescribe a storage policy for every situation.

## 6. Scope Covered by the Specification

Reactive Streams focuses on the boundary between Publisher and Subscriber in an asynchronous data stream. Its scope can be divided into the following areas:

| In Scope | Meaning |
|---|---|
| Exchange interfaces | How a Publisher subscribes a Subscriber and provides a Subscription |
| Signal lifecycle | Ordering of `onSubscribe`, `onNext`, and terminal signals |
| Demand and backpressure | How a Subscriber requests element counts and a Publisher respects demand |
| Cancellation | How a Subscriber requests to stop data emission |
| Interoperability | Rules enabling implementations to communicate via the same contract |

The specification also establishes requirements for signal serialization and validity, allowing both sides to predict how the protocol behaves even under asynchronous processing.

## 7. What Reactive Streams Does Not Specify

Understanding the boundaries of the specification is just as important as understanding its interfaces. Reactive Streams does not decide the following matters for an application or framework:

- **Scheduling and threads:** the specification does not require a Publisher to run on a dedicated thread, nor does it prescribe which thread pool or scheduler is used. Signals may be emitted synchronously or asynchronously, provided the contract is respected.
- **Buffering and prefetching strategies:** the specification does not choose queue sizes, prefetch counts, or specific storage policies for each implementation.
- **Transport protocols:** the specification does not define HTTP, TCP, message brokers, or how data is serialized over a network.
- **Storage and durability:** it does not guarantee that data is written to a database, persisted for replay, or survives process termination.
- **Delivery semantics:** it does not itself provide at-most-once, at-least-once, or exactly-once guarantees for business logic or distributed systems.
- **Business error handling and recovery:** it defines the protocol's error signal, but does not decide how many times to retry, what fallback to use, or which errors are considered recoverable.
- **Non-blocking nature of application code:** the protocol supports non-blocking backpressure, yet callbacks written by the application can still perform blocking operations if the author does not control them.

The specification also does not require every external data source to support throttling. When integrating a source that does not support backpressure, the adapter or framework must choose an appropriate integration strategy; if an unbounded buffer is chosen, the risk of memory growth remains.

## 8. Reactive Streams in the Java Ecosystem

Reactive Streams provides a contract at the interface level. Libraries build higher-level APIs and operators so developers can construct pipelines more easily.

In Project Reactor:

- `Flux<T>` represents a Publisher capable of emitting zero to many elements.
- `Mono<T>` represents a Publisher capable of emitting at most one element.
- Both `Flux` and `Mono` can be used wherever an `org.reactivestreams.Publisher` is required.
- Operators such as `map`, `filter`, `flatMap`, `take`, and `onErrorResume` describe transformation or flow-control steps at the library level.

For example, you can accept a Publisher conforming to the common contract and turn it into a Reactor pipeline:

```java
Publisher<Order> orderPublisher = orderSource();

Flux<Order> orders = Flux.from(orderPublisher);

Flux<String> orderIds = orders
    .filter(Order::isValid)
    .map(Order::getId);
```

`Flux.from` allows Reactor to work with a compatible Publisher. Then we use Reactor operators to express business processing. Specific operators, schedulers, and prefetch policies belong to Reactor's API and implementation, not new components of the Reactive Streams specification.

For example, `subscribeOn` and `publishOn` control execution context in Reactor. `limitRate` adjusts how Reactor splits upstream demand. These are useful tools when building pipelines, but should not be confused with the methods defined by the four core interfaces of Reactive Streams.

Implementations may provide a Technology Compatibility Kit (TCK) to verify contract compliance. The TCK helps verify an implementation's protocol compliance; it does not replace business logic, performance, or whole-application behavior testing.

## 9. When Should You Care About the Specification?

You should understand Reactive Streams when:

- Connecting a Publisher from one library to a Subscriber or pipeline from another library.
- Handling a data source faster than the consumer and needing to control how many elements are allowed downstream.
- Building your own adapter, Publisher, Subscriber, or Processor.
- Investigating bugs related to request, cancel, terminal signals, or a source emitting beyond demand.
- Distinguishing protocol rules from utilities specific to Reactor or the framework you are using.

If you only use `Flux` and `Mono` at the business level, you do not need to implement the four interfaces yourself. Even so, understanding the underlying contract helps predict why a pipeline does not emit data without demand, why `take` can cancel a source, and why a non-completing source can keep a subscription open.

## 10. Checklist for Reading a Reactive Streams Pipeline

When examining a pipeline, answer the following in order:

1. Which Publisher produces the data and which Subscriber consumes it?
2. Where is the Subscription created and what is the initial demand?
3. Which operators or components request more data, and is there any prefetching or buffering?
4. What condition causes the subscription to be canceled?
5. Does the stream end with `onComplete` or `onError`, and where are errors handled?
6. How are schedulers and blocking operations controlled in the implementation being used?

Once you can answer these questions, you can distinguish what is guaranteed by Reactive Streams from behavior decided by Reactor and the application. That is the foundation for designing asynchronous pipelines with controlled demand, managed subscription lifecycles, and safe coordination across components in the Java ecosystem.
