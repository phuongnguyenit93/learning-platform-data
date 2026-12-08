# Reactive Streams

## Publisher: Role of Emitting Data and Accepting Subscriptions

In the **REACTIVE_PROGRAMMING** module, we learn how to structure applications around asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams. We will practice with `Mono`, `Flux`, combining operators, schedulers, error handling, and pipeline testing in the Java ecosystem. To understand how a stream starts operating, you first need to grasp the role of the **Publisher**: the component that supplies data signals and accepts subscription requests from a Subscriber.

A Publisher defines a subscription entry point for consumers. When a Subscriber calls `subscribe`, the Publisher establishes an exchange session via a `Subscription`. This session lets the Subscriber express demand with `request(n)` and cancel data reception with `cancel()`. The Publisher is responsible for emitting signals according to the contract, respecting received demand, and terminating with a completion or error signal.

A Publisher is not synonymous with a data stream that is already running the moment the object is created. In Reactor, a `Flux<T>` or `Mono<T>` can describe a data source and processing steps; subscribing is what starts the process corresponding to that source type. Understanding this boundary helps you accurately predict when queries run, events fire, and side effects occur.

### Learning Objectives

After this lesson, you will be able to:

- Explain the role and primary contract of `Publisher<T>` in Reactive Streams.
- Read the `subscribe(Subscriber<? super T>)` signature and understand the generic relationship between Publisher and Subscriber.
- Describe the subscription sequence from calling `subscribe` to `onSubscribe`, demand, and data signals.
- Distinguish Publisher, Subscription, and Subscriber by each component's responsibilities.
- Recognize cold, hot, finite, and infinite Publishers across different usage scenarios.
- Understand how Reactor's `Mono` and `Flux` embody the Publisher contract.
- Write a simple Subscriber to observe the subscription and data-requesting process.

## 1. Publisher as the Data Supply Point in the Protocol

Reactive Streams is a specification for asynchronous communication between a data emitter and a data consumer. The specification standardizes the roles and how they exchange signals so that different libraries can interoperate.

The Publisher is the data-providing side. It may pull elements from a collection, read from a database, receive events from a message broker, generate values over time, or combine results from other Publishers. A Publisher exposes a method for a Subscriber to subscribe to signals.

The core API in `org.reactivestreams` looks like this:

~~~java
public interface Publisher<T> {
    void subscribe(Subscriber<? super T> subscriber);
}
~~~

Meaning of the signature:

- `T` is the element type that the Publisher can emit.
- `Subscriber<? super T>` allows registering a Subscriber that can consume type `T` or a supertype of `T`.
- `subscribe` accepts a Subscriber to establish a communication session. The Publisher will deliver a Subscription via `onSubscribe` before emitting other signals.

For example, a Publisher emitting `OrderEvent` can accept a Subscriber handling `OrderEvent`, or a Subscriber accepting a common supertype like `DomainEvent` if the type relationship matches. This generic rule keeps the API flexible while preserving compile-time type safety.

In Reactor, both `Flux<T>` and `Mono<T>` implement the Publisher contract. `Flux<T>` represents 0 to many elements, while `Mono<T>` represents at most one element or an empty completion. Both can be used anywhere a Publisher matching the element type is required.

## 2. What Is a Publisher Responsible For?

A Publisher is not merely a holder of a list of values. It is responsible for establishing and maintaining the protocol with each Subscriber.

### Accepting Subscriptions

Upon receiving a `subscribe(subscriber)` call, the Publisher creates or connects an appropriate subscription session. The Publisher must call `onSubscribe(subscription)` on the Subscriber before sending `onNext`, `onError`, or `onComplete`.

The `onSubscribe` call provides the Subscriber with a `Subscription` object. That is the dedicated control channel for this subscription session. The Subscriber uses it to request more elements or cancel the session.

Accepting a subscription does not necessarily mean the Publisher has read all the data or finished its work. It simply establishes the relationship so both sides can begin exchanging signals under the protocol.

### Emitting Data Signals According to Demand

After subscription, a Publisher must not arbitrarily emit more elements than the demand requested by the Subscriber. If a Subscriber calls `request(5)`, the Publisher may emit at most five elements via `onNext` for that Subscription, unless the stream terminates early with `onComplete` or `onError`.

This rule is the foundation of backpressure. The consumer reports its capacity to receive; the emitter adjusts data volume according to demand. The Publisher must track demand and ensure it does not emit beyond the requested number of elements.

### Completing or Signaling Errors

A stream can end normally with `onComplete()`, or end due to an error with `onError(Throwable)`. Once a terminal signal has been emitted, the Publisher must not emit any further elements or another terminal signal on the same Subscription.

A finite Publisher can emit some number of elements and then complete. An infinite Publisher can keep emitting until the Subscriber cancels or an error occurs. A Publisher can also complete immediately without emitting any elements; this is the empty stream case.

### Respecting Cancellation

A Subscriber may call `cancel()` to signal that it no longer wants to receive data. The Publisher needs to stop or scale back stoppable work, release resources bound to the Subscription, and stop sending signals to the canceled Subscriber.

Cancellation is an asynchronous control signal. It does not guarantee undoing a side effect that has already occurred, such as a write already committed by a database or an HTTP request already processed by a remote service.

## 3. Sequence of Subscription and Signal Emission

A basic exchange session follows this sequence:

~~~mermaid
sequenceDiagram
    participant C as Application Code
    participant P as Publisher
    participant S as Subscriber
    participant U as Subscription
    C->>P: subscribe(S)
    P->>S: onSubscribe(U)
    S->>U: request(2)
    U->>P: update demand
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    S->>U: request(3)
    U->>P: update demand
    P-->>S: onNext(item 3)
    P-->>S: onNext(item 4)
    P-->>S: onNext(item 5)
    P-->>S: onComplete()
~~~

The steps can be explained as follows:

1. Application code calls `publisher.subscribe(subscriber)`.
2. The Publisher sets up a Subscription and calls `subscriber.onSubscribe(subscription)`.
3. The Subscriber decides how much data it is ready to receive via `subscription.request(n)`.
4. The Publisher emits at most the number of elements corresponding to the received demand.
5. The Subscriber can request more, or cancel the Subscription when it no longer needs to receive further data.
6. The Publisher terminates the stream with `onComplete` or `onError` when the termination condition occurs.

In practice, these steps may occur synchronously on the same thread or asynchronously via a scheduler, executor, or event loop. You should not assume that the `subscribe` call always returns before the Subscriber receives the first element. What you must rely on is the signal and demand contract, not a fixed thread execution schedule.

## 4. A Publisher Can Accept Multiple Subscribers

One Publisher can be subscribed to by multiple Subscribers. Each subscription creates a separate Subscription relationship, with independent demand and cancellation.

~~~mermaid
flowchart TD
    P[Publisher]
    P --> U1[Subscription A]
    P --> U2[Subscription B]
    P --> U3[Subscription C]
    U1 --> S1[Subscriber A]
    U2 --> S2[Subscriber B]
    U3 --> S3[Subscriber C]
~~~

For example, the same Publisher subscribed to by two Subscribers:

~~~java
Flux<String> messages = Flux.just("created", "paid", "shipped");

messages.subscribe(value -> log.info("Audit: {}", value));
messages.subscribe(value -> log.info("Metrics: {}", value));
~~~

With a cold source like `Flux.just`, each subscription typically receives an independent execution of the source and sees elements from the beginning. The first Subscriber does not consume away the data for the second Subscriber.

However, this behavior depends on the Publisher type. A hot source may emit events independently of when a Subscriber subscribes. A late Subscriber only receives events from the moment it joins, unless the source supports replay or buffering. Therefore, when designing a source, you must clearly define whether each Subscriber receives an independent stream or observes the same ongoing event stream.

Also note that multiple Subscriptions can mean multiple executions of side effects. If a cold Publisher wraps a database query, two subscriptions may execute two queries. If a Publisher issues a payment command, subscribing twice may trigger two payments. To share a single execution or result, use an appropriate sharing mechanism and understand its lifecycle.

## 5. Cold and Hot Publishers

Two common ways of organizing sources are cold Publishers and hot Publishers.

| Characteristic | Cold Publisher | Hot Publisher |
|---|---|---|
| When emission starts | Typically starts per subscription | Can emit independently of any specific subscription |
| Data received by new Subscriber | Typically starts from the beginning of the source | Typically only receives events from the time of subscription |
| Examples | `Flux.fromIterable(list)`, `Mono.fromCallable(...)` | Events from UI, sensors, or a running broker stream |
| Number of executions | Usually once per subscription | Depends on the source and sharing policy |
| Key concern | Avoiding unintended repeated side effects | Handling late Subscribers and replay/buffer policies |

Example of a cold source:

~~~java
Flux<Integer> cold = Flux.defer(() -> {
    log.info("Create a source for this subscriber");
    return Flux.range(1, 3);
});

cold.subscribe(value -> log.info("A: {}", value));
cold.subscribe(value -> log.info("B: {}", value));
~~~

Each subscription invokes the supplier inside `defer` and creates a new stream. Both A and B receive the values 1 through 3.

With a hot source, events may have already started before a Subscriber subscribes. In Reactor, `Sinks.Many` can be used to illustrate an event source emitted by another component:

~~~java
Sinks.Many<String> sink = Sinks.many().multicast().onBackpressureBuffer();
Flux<String> hot = sink.asFlux();

hot.subscribe(value -> log.info("Listener A: {}", value));

sink.tryEmitNext("event-1");

hot.subscribe(value -> log.info("Listener B: {}", value));

sink.tryEmitNext("event-2");
~~~

With this multicast configuration, Listener A receives `event-1` and `event-2`; Listener B subscribes after `event-1` was emitted so it only receives `event-2`. The exact policy depends on the chosen Sink type and buffer/replay configuration.

You should not assume cold is always better than hot. Cold is suitable when each Subscriber needs its own computation or source read. Hot is suitable when multiple components need to observe an ongoing event stream. The decision should be based on data semantics, source creation cost, and requirements around missed events.

## 6. Relationship Between Publisher, Subscriber, and Subscription

The three components form the protocol yet carry distinct responsibilities:

| Component | Role | Primary Methods / Actions |
|---|---|---|
| Publisher | Provides the stream and accepts subscriptions | `subscribe(Subscriber)` |
| Subscriber | Receives signals and decides demand | `onSubscribe`, `onNext`, `onError`, `onComplete` |
| Subscription | Controls a single subscription session | `request(n)`, `cancel()` |

The Publisher does not receive `request(n)` directly from the Subscriber via the `Publisher` API. The Subscriber receives a Subscription in `onSubscribe`, then controls demand through that object. This separation allows each Subscriber to have independent demand and cancellation state even when multiple Subscribers share one Publisher.

Subscription API:

~~~java
public interface Subscription {
    void request(long n);
    void cancel();
}
~~~

`request(n)` asks the Publisher to emit at most `n` additional elements for the Subscription. The value `n` must be positive; invalid requests must be handled according to the Reactive Streams contract. Accumulated requests are tracked as remaining demand, which can increase across multiple `request` calls.

`cancel()` tells the Subscriber to stop receiving signals (notifies the Publisher that the Subscriber is stopping reception). Cancellation returns no result and is not a synchronous command guaranteeing that all background activity has stopped at the moment of the call.

## 7. Example of a Subscriber Managing Demand Itself

In Reactor, convenience `subscribe` overloads typically request data automatically so users can focus on processing callbacks. To see the protocol clearly, we can implement a Subscriber using the Reactive Streams API:

~~~java
import org.reactivestreams.Subscriber;
import org.reactivestreams.Subscription;
import reactor.core.publisher.Flux;

final class TwoAtATimeSubscriber<T> implements Subscriber<T> {
    private Subscription subscription;
    private int received;

    @Override
    public void onSubscribe(Subscription subscription) {
        this.subscription = subscription;
        subscription.request(2);
    }

    @Override
    public void onNext(T value) {
        System.out.println("Received: " + value);
        received++;

        if (received % 2 == 0) {
            subscription.request(2);
        }
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed");
    }
}

Flux.range(1, 5)
    .subscribe(new TwoAtATimeSubscriber<>());
~~~

The Subscriber requests the first two elements in `onSubscribe`. After every two elements received, it requests two more elements. The Publisher can emit elements according to demand and terminates once the finite source has emitted all five elements.

The example above focuses on demonstrating the protocol. In real applications, you need to handle Subscriber cancellation, avoid calling `request` after termination, and ensure callbacks are safe under asynchronous signals. You should not arbitrarily call `subscribe()` in the middle of a pipeline being constructed because it creates an independent subscription, detaching that workflow from the outer pipeline's error and cancellation chain.

## 8. Publishers in Reactor: Mono and Flux

Reactor provides two common Publisher types:

- `Mono<T>`: emits at most one element, then completes; or completes empty; or terminates with an error.
- `Flux<T>`: emits zero to many elements, then completes; or terminates with an error.

~~~java
Mono<String> one = Mono.just("hello");

Flux<String> many = Flux.just("alpha", "beta", "gamma");
~~~

Both are Publishers, so they can be passed to operators accepting a Publisher, subscribed to by a Subscriber, or composed into another pipeline.

A Publisher can be created from many sources:

~~~java
Mono<User> fromDatabase = userRepository.findById(userId);

Flux<Event> fromCollection = Flux.fromIterable(events);

Flux<Long> ticks = Flux.interval(Duration.ofSeconds(1));
~~~

The examples have different characteristics:

- `fromDatabase` typically starts the query only upon subscription according to how reactive repositories are implemented.
- `fromCollection` can emit elements sequentially from the collection for each subscription.
- `ticks` is a time-based source and can continue until canceled.

A Publisher can also be created by combining other sources:

~~~java
Flux<Receipt> receipts =
    orderIds
        .flatMap(orderId -> paymentClient.findReceipt(orderId), 16);
~~~

Here, the result is a new Publisher. The `flatMap` operator takes the source Publisher, subscribes to inner Publishers as input elements arrive, and merges the resulting signals into the output stream. The concurrency limit is 16 active inner Publishers at a time in this example.

### Convenience `subscribe` in Reactor

Reactor provides convenient overloads:

~~~java
Flux.range(1, 3)
    .subscribe(value -> log.info("Value: {}", value));
~~~

The call above registers a Subscriber and uses the convenience overload's automatic data-requesting behavior. It is useful at the entry point of an independent flow, but within business processing chains, you should usually return `Mono` or `Flux` so the caller can compose further operators, manage errors, and decide subscription at the appropriate boundary.

Two ways of using `subscribe` must be distinguished:

~~~java
// Subscribing with a Subscriber per the Reactive Streams contract.
publisher.subscribe(customSubscriber);

// Reactor convenience overload, returning a Disposable.
Disposable disposable = flux.subscribe(value -> process(value));
~~~

`Disposable` in Reactor is a convenience handle for canceling a subscription. It does not replace the `Subscription` type in the Reactive Streams protocol when working directly with a `Subscriber`.

## 9. Publisher Protocol Rules to Uphold

When implementing a Publisher yourself or integrating an external data source, ensure these fundamental rules:

1. Call `onSubscribe` before any other signal to the Subscriber.
2. Do not emit more elements than the remaining demand of the Subscription.
3. `onNext` signals for a Subscription must be serialized, never invoked concurrently in an overlapping manner.
4. A stream ends with at most one `onComplete` or `onError` signal.
5. Do not emit further signals after a terminal signal or after the Subscriber has canceled.
6. Respect cancellation requests and release releasable resources.
7. Do not treat `request(n)` as a time-based rate-limiting mechanism; it represents the number of elements the Subscriber is ready to receive.

A custom Publisher must handle demand synchronization and signal emission carefully. Race conditions between `request`, `cancel`, and source emission can lead to emitting beyond demand, emitting after cancellation, or concurrent signal emission. In most applications, prefer library-tested Publishers and operators rather than building the protocol from scratch.

## 10. Common Misconceptions

- **A Publisher is a collection:** a collection stores pre-existing elements; a Publisher describes or provides a signaling protocol that can be asynchronous and subject to backpressure.
- **Calling `subscribe` means all data is loaded immediately:** subscription establishes an exchange session. The amount of data emitted depends on demand and source characteristics.
- **A Publisher can only accept one Subscriber:** many Publishers support multiple independent subscriptions; what data each Subscriber receives depends on whether the source is cold or hot.
- **A Publisher receives demand by itself:** the Subscriber receives a `Subscription` in `onSubscribe` and calls `request(n)` on that Subscription.
- **`request(10)` means 10 elements per second:** demand is an element count, not a time-based rate.
- **Canceling a subscription undoes executed operations:** cancellation requests stopping stoppable work; it does not reverse already committed side effects.
- **Every Publisher starts emitting from the beginning for a new Subscriber:** a hot source may have already emitted events before the Subscriber subscribed.
- **Calling `subscribe` in every processing function is how you compose a pipeline:** nested subscribes create independent flows, which can break error propagation, backpressure, and cancellation from the outer pipeline.

## 11. Practice Exercise

An application has a Publisher emitting order status events. Two components need to subscribe: one component writes audit logs and one component updates an admin dashboard. The audit component processes slower than the UI component.

Answer the following:

1. What does the Publisher need to do when both Subscribers call `subscribe`?
2. Why does each Subscriber need its own Subscription?
3. If the Publisher is cold, how can both Subscribers receive the same full set of events? If the Publisher is hot and already emitted an event before the second Subscriber subscribed, what can happen?
4. If the audit component only requests `request(1)` while the UI requests `request(20)`, how must the Publisher respect each Subscription's demand?
5. When the UI closes and calls `cancel()`, does the audit component need to be canceled as well? Why?
6. If the audit component cannot keep up with the event rate, what backpressure, buffering, or durable storage policies need to be considered?

**Hint:** two Subscribers have independent demand and cancellation states. For a cold source, each subscription usually gets its own execution. For a hot multicast source, you must explicitly decide the behavior for slow Subscribers and late Subscribers; do not assume every Subscriber automatically receives event history.

## Conclusion

The Publisher is the signal-providing and subscription-accepting point in Reactive Streams. When a Subscriber subscribes, the Publisher establishes a Subscription, emits `onSubscribe`, and coordinates data according to demand until completion, error, or cancellation. `Mono` and `Flux` bring this contract into the Reactor ecosystem, enabling you to build cold or hot sources and combine multiple streams using operators. By understanding Publisher, Subscription, and Subscriber as three distinct responsibilities, you can design clear emission points, control backpressure, and predict behavior when multiple components subscribe simultaneously.
