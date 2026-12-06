# Roles of Publisher, Subscriber, Subscription, and Processor

In reactive programming, data typically passes through an asynchronous processing chain: an event source, one or more transformation steps, and then a consuming component. This chain needs a uniform protocol so both ends know when data can be sent, when more should be sent, when the stream ends, and how to cancel running work.

Reactive Streams defines that protocol using four core abstractions: `Publisher`, `Subscriber`, `Subscription`, and `Processor`. Understanding each component's responsibilities helps us read Reactor pipelines, control backpressure, and design stable RSocket streams.

## 1. Where Does Reactive Streams Sit in Reactive Architecture?

Reactive Streams is a specification for asynchronous stream processing with non-blocking backpressure. The specification provides interfaces in the `org.reactivestreams` package; it does not dictate which thread a library must use, whether it runs over TCP or WebSocket, or how data-processing algorithms must be implemented.

In the Java ecosystem:

- Project Reactor provides `Mono<T>` and `Flux<T>`. Both are `Publisher<T>`.
- Spring WebFlux and Spring Boot use these reactive types to connect HTTP or messaging processing steps without blocking a thread per I/O operation.
- RSocket Java uses `Publisher`, `Mono`, and `Flux` in its request-response, fire-and-forget, request-stream, and request-channel APIs.

Java 9 also has corresponding interfaces in `java.util.concurrent.Flow`. They share the same ideas and basic contract, but are distinct Java types from `org.reactivestreams`; when combining libraries, check which types a specific API expects or use an appropriate adapter.

The key point is that Reactive Streams describes how components coordinate with one another. It does not mean one dedicated thread per publisher, nor does it guarantee that every piece of code in a pipeline runs in parallel automatically.

## 2. The Four Components and Their Responsibilities

### 2.1. Publisher: The Data Source

`Publisher<T>` represents a source capable of emitting elements of type `T` to a subscriber. The interface has a single method:

```java
public interface Publisher<T> {
    void subscribe(Subscriber<? super T> subscriber);
}
```

A publisher accepts a `Subscriber` when the subscriber subscribes. Then the publisher establishes a `Subscription` and emits signals according to the protocol. The data source can be:

- An existing set of values, such as a list of results.
- An asynchronous I/O operation such as querying a database or calling another service.
- A continuous event stream such as notifications, stock prices, or telemetry.
- Data received from an RSocket stream or channel.

A publisher does not necessarily emit data immediately upon creation. With a *cold publisher*, work typically begins when a subscriber subscribes; each subscriber can trigger a separate execution. With a *hot publisher*, the source may emit independently of subscribers, so a late-subscribing subscriber may miss prior events. Cold or hot is a characteristic of how a publisher is implemented, not two different interfaces.

### 2.2. Subscriber: The Receiver and Signal Handler

`Subscriber<T>` receives signals from a publisher through four callbacks:

```java
public interface Subscriber<T> {
    void onSubscribe(Subscription subscription);
    void onNext(T item);
    void onError(Throwable error);
    void onComplete();
}
```

Meaning of each callback:

- `onSubscribe`: receives the subscription that controls the stream. The subscriber typically calls `request(n)` here to allow the publisher to emit data.
- `onNext`: receives one element. This callback can be invoked multiple times, but the element count must comply with the requested demand.
- `onError`: notifies that the stream terminated due to an error. This is a terminal signal and must not be followed by `onNext` or `onComplete`.
- `onComplete`: notifies that the publisher has finished emitting. This is also a terminal signal.

A subscriber must receive `onSubscribe` before any other signal. Thereafter, the publisher may emit zero or more `onNext` signals, and then terminate with exactly one of `onError` or `onComplete`. A stream can terminate immediately with `onError` or `onComplete` without any `onNext`.

A subscriber should process `onNext` quickly and avoid blocking the signal-emitting thread. If processing work is time-consuming, regulate demand or offload the processing step to an appropriate Reactor scheduler. Do not spawn a thread per element to bypass backpressure; that approach easily causes queues to grow uncontrollably.

### 2.3. Subscription: The Demand and Cancellation Control Channel

`Subscription` is the control link between a specific publisher and a specific subscriber:

```java
public interface Subscription {
    void request(long n);
    void cancel();
}
```

The two methods serve different roles:

- `request(n)` signals that the subscriber is able to receive up to `n` more elements. This is how the subscriber regulates the data emission rate.
- `cancel()` requests stopping the current subscription and releasing associated resources when possible.

Demand is cumulative across `request` calls. For example, calling `request(2)` and then `request(3)` allows the publisher to emit up to five elements in total if no other demand exists. `request(Long.MAX_VALUE)` represents unbounded demand under the protocol.

`request` must accept a positive number. Calling it with `0` or a negative number violates the protocol and the publisher must terminate the subscription with an `IllegalArgumentException`. When `cancel()` is called, the publisher needs to stop emitting data and reclaim resources; stopping may not happen instantaneously if signals or operations are already in flight.

Each subscription creates a separate subscription relationship. Therefore, two subscribers subscribed to the same publisher can have different demand and cancellation times.

### 2.4. Processor: Both Receiver and Emitter

`Processor<T, R>` combines both roles: it is a subscriber to an input stream of type `T`, and simultaneously a publisher of an output stream of type `R`.

```java
public interface Processor<T, R>
        extends Subscriber<T>, Publisher<R> {
}
```

A processor is often used as a bridge between two streams. It can transform data types, filter elements, group items, validate data, or apply a business rule before emitting results to downstream subscribers.

Example of a processing flow with processor semantics:

```text
Publisher<Order> -> validate order -> calculate fee -> Publisher<Invoice>
```

A processor must coordinate both sides of backpressure. It receives data from upstream according to the demand it has requested, and emits data downstream only when downstream has sufficient demand. A processor may need to maintain state or a buffer to bridge the two processing paces; therefore, implementing a processor yourself requires strict compliance with the full protocol.

In typical Reactor applications, we usually compose operators such as `map`, `filter`, `flatMap`, `buffer`, or `publishOn` rather than implementing the `Processor` interface directly. Operators form intermediate steps in the pipeline and handle demand coordination. An operator like `map` performs a processor-like transformation conceptually, but that does not necessarily mean it is itself an implementation of the `Processor` interface.

### 2.5. Quick Comparison

| Component | Role | Question It Answers |
| --- | --- | --- |
| `Publisher<T>` | Emits data | Which elements can be provided? |
| `Subscriber<T>` | Receives and processes signals | Who receives the data and handles the result? |
| `Subscription` | Controls demand and cancellation | How many more elements does the subscriber want? |
| `Processor<T, R>` | Receives input and emits output | How are two streams connected and transformed? |

## 3. Lifecycle of a Subscription

A Reactive Streams flow typically proceeds in the following order:

1. The subscriber calls `publisher.subscribe(subscriber)`.
2. The publisher calls `subscriber.onSubscribe(subscription)` to hand control to the subscriber.
3. The subscriber calls `subscription.request(n)` to signal demand.
4. The publisher emits at most the remaining requested elements via `onNext` calls.
5. When it has more capacity to receive, the subscriber can call `request(n)` again.
6. The stream terminates with `onComplete` or `onError`; the subscriber can also call `cancel` before that point.

The diagram below illustrates how demand flows from the subscriber toward the publisher:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    participant C as Subscription
    S->>P: subscribe(subscriber)
    P->>S: onSubscribe(subscription)
    S->>C: request(2)
    C->>P: propagate demand for 2 elements
    P-->>S: onNext(A)
    P-->>S: onNext(B)
    S->>C: request(1)
    C->>P: propagate demand for 1 element
    P-->>S: onNext(C)
    P-->>S: onComplete()
```

Some rules to remember:

- The publisher must not emit more `onNext` signals than the total demand the subscriber has requested.
- Signals for a single subscription must be serialized: a subscriber must not receive two overlapping signal calls.
- `onError` and `onComplete` are terminal signals. After either signal, the subscription must not emit more elements.
- `cancel` is a cancellation request. Applications should not assume all in-flight work disappears at the exact instant the method is called.
- A subscriber can request more data immediately inside `onSubscribe` or after processing an element inside `onNext`.

## 4. Backpressure: Why Is Subscription Important?

Suppose a service emits 10,000 events per second while a subscriber can process only 500 events per second. If the publisher keeps emitting without regard to receiving capacity, the system can build up queues, increase latency, and eventually run out of memory.

Backpressure allows the subscriber to express receiving capacity via `request(n)`. A protocol-compliant publisher will not emit beyond the available demand. When the subscriber finishes processing a portion of data, it requests more to continue the stream.

However, backpressure does not automatically slow down every external data source. If an adapter connects to a callback API or a source without a throttling mechanism, the library must choose a conversion strategy such as buffering, dropping, keeping the latest element, or failing with an error. Each strategy affects latency and data completeness differently. Choose the strategy based on business requirements instead of assuming buffering is always safe.

For example, with telemetry, dropping old samples when a consumer is overloaded might be acceptable; with financial transactions or state-update commands, losing events may be unacceptable. Backpressure helps components coordinate, but it does not replace decisions about overload policies.

## 5. Viewing These Roles Through Project Reactor

In Reactor, `Mono<T>` represents a publisher that emits at most one element and then terminates; `Flux<T>` represents a publisher that emits zero to many elements. They implement Reactive Streams `Publisher`, so they can be connected via operators and subscribers.

```java
Flux<Integer> numbers = Flux.range(1, 5);

Flux<String> messages = numbers
        .filter(number -> number % 2 == 1)
        .map(number -> "event-" + number);
```

In this example, `Flux.range` is the source publisher. `filter` and `map` create intermediate processing steps. When `subscribe` is called, a subscriber registers with the final publisher and Reactor propagates demand through the pipeline.

Convenience overloads such as `subscribe(value -> ...)` fit simple stream consumption. They typically request unbounded data (`Long.MAX_VALUE`). If explicit demand control is needed, `BaseSubscriber` can be used:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 5).subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1); // Initially receive only one element.
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Received: " + value);
        request(1); // Request the next element after processing finishes.
    }

    @Override
    protected void hookOnError(Throwable error) {
        System.err.println("Stream failed: " + error.getMessage());
    }

    @Override
    protected void hookOnComplete() {
        System.out.println("Stream completed");
    }
});
```

The subscriber in the example requests only one element at a time. Only after processing the current element does it request the next one. In real applications, consider processing cost, parallelism, and buffer limits when choosing demand size.

## 6. Relation to RSocket Interaction Models

The RSocket Java API represents interaction models using Reactor or Reactive Streams publishers. Looking at the return type reveals what kind of data stream is being exchanged:

| Interaction Model | Common API Signature | Relation to Reactive Streams |
| --- | --- | --- |
| Request-response | `Mono<Payload>` | A publisher emitting at most one response. |
| Fire-and-forget | `Mono<Void>` | A publisher representing completion of the send operation, emitting no business response. |
| Request-stream | `Flux<Payload>` | A publisher emitting multiple responses; the subscriber regulates demand. |
| Request-channel | Input `Publisher<Payload>`, output `Flux<Payload>` | Both sides exchange a bidirectional stream; each side has its own demand pace. |

For example, a client subscribing to events via request-stream can receive a `Flux<Payload>`. The client chains decoding, filtering, and storage steps into the pipeline. The final subscriber determines the consumption pace via demand; when it no longer cares about the stream, the subscription can be canceled to release related resources.

With request-channel, the client sends an input publisher to the server while simultaneously receiving a response publisher. This clearly shows both directions: the client's input publisher is a data source for the server, while the output flux is a data source for the client. Both sides need to be regulated independently according to each side's processing capacity.

RSocket has protocol-level flow control to transmit stream demand across the connection. At the application layer, `Subscription.request(n)` remains the way a consumer expresses demand to a publisher. Whether running over TCP or WebSocket, the transport handles frame transmission; choosing a transport does not change the fundamental responsibilities of the four Reactive Streams components.

## 7. Testing Demand and Terminal Signals

When writing a reactive pipeline, do not test only the list of output values. You need to test how the publisher reacts to demand, errors, and completion. Reactor provides `StepVerifier` to simulate a subscriber and request data step by step:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.range(1, 5), 0)
        .thenRequest(2)
        .expectNext(1, 2)
        .thenRequest(3)
        .expectNext(3, 4, 5)
        .verifyComplete();
```

The verifier starts with a demand of `0`, requests two elements, asserts the first two elements, and then requests the remaining three elements. The test confirms that the publisher emits only according to requested demand and ends cleanly with `onComplete`.

For a real publisher, you should also test cases such as:

- The subscriber cancels before the source finishes emitting; resources such as sockets, timers, or running queries are cleaned up appropriately.
- The source emits an error; the subscriber receives `onError` and receives no further elements afterward.
- The source is empty; the subscriber receives `onComplete` with no `onNext`.
- The consumer processes slowly; buffers and overload policies keep resource usage within expected bounds.

## 8. Common Misconceptions

**A Publisher is not a thread.** A publisher describes a data source and signal-emission protocol. Which thread executes it depends on the publisher, schedulers, and operators used.

**A Subscription is not a business subscription.** It is the control object for a single Reactive Streams subscription, providing `request` and `cancel`.

**Processor does not mean every operator.** `Processor` is an interface combining `Subscriber` and `Publisher`. A Reactor operator can perform a similar transformation role in a pipeline without directly implementing this interface.

**Reactive does not mean resource management is unnecessary.** Canceled subscriptions, mid-stream errors, or closed RSocket connections all must be handled to release buffers, timers, sockets, and related resources.

**Backpressure is not an infinite queue.** Demand limits how many signals a publisher is allowed to emit. If an external source cannot be throttled, the application still has to pick a buffer, drop, latest, or error policy and test overload behavior.

When reading or designing an RSocket pipeline, trace four questions: which source is the `Publisher`, which component is the `Subscriber`, how are demand and cancellation managed via `Subscription`, and which intermediate step acts as a `Processor`. Answering these four questions identifies where data is produced, where it is consumed, and how the stream maintains a steady pace under changing load.
