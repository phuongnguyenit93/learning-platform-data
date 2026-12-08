# Subscribing to Data and Subscription Lifecycle Ownership

In Reactive Streams, a Publisher describes the data source and a Subscriber is the party that wants to receive data. Calling `subscribe` creates a dedicated subscription instance, represented by `Subscription`. From that moment on, the two sides coordinate data emission, demand regulation, and termination of consumption.

Understanding who owns the subscription lifecycle is crucial when building Java applications. The component that initiates the subscription is usually the place that decides when to start receiving data, how many elements to request, and when the data is no longer needed. Ignoring this ownership can cause the application to create duplicate subscriptions, continue processing after a user leaves a screen, or hold resources longer than necessary.

## 1. subscribe Starts a Subscription

A Publisher can be created before any data is consumed. When a Subscriber calls `subscribe`, the Publisher establishes a subscription relationship and delivers the Subscription through the `onSubscribe` callback.

Basic lifecycle:

~~~mermaid
sequenceDiagram
    participant C as Consuming component
    participant P as Publisher
    participant S as Subscription
    participant R as Subscriber

    C->>P: subscribe(subscriber)
    P->>R: onSubscribe(subscription)
    R->>S: request(n)
    P-->>R: onNext(value)
    R->>S: request(next n)
    P-->>R: onComplete() or onError(error)
~~~

Main steps:

1. The consuming component calls `subscribe` to register the Subscriber with the Publisher.
2. The Publisher calls `onSubscribe(subscription)` to hand the Subscription to the Subscriber.
3. The Subscriber decides how much data it wants to receive via `request(n)`.
4. The Publisher emits elements via `onNext(value)` according to the received demand.
5. The stream ends with `onComplete()` or `onError(error)`, or the Subscriber can cancel via `cancel()`.

Without a Subscriber, a cold Publisher usually has not yet performed any data emission work. Creating a pipeline and subscribing are two distinct moments:

~~~java
import reactor.core.publisher.Flux;

Flux<String> names = repository.findAllNames()
    .filter(name -> !name.isBlank());

// The pipeline has been described, but no Subscriber has subscribed yet.
names.subscribe(name -> log.info("Name: {}", name));
~~~

The final `subscribe` line starts consumption. With a cold source, each subscription can trigger a separate execution.

## 2. Who Owns the Subscription?

A Subscription represents a specific registration between a Publisher and a Subscriber. Each call to `subscribe` creates an independent subscription relationship; the Subscriber receives the corresponding Subscription in `onSubscribe`.

The component that initiates the subscription is usually responsible for managing its lifecycle:

- **Start:** call `subscribe` when receiving data is actually needed.
- **Regulate:** decide on an amount of demand appropriate to the processing capacity.
- **Cancel:** call `cancel` when results are no longer needed, such as when a user closes a screen or a new task replaces an old one.
- **Release:** ensure resources tied to the stream are reclaimed upon completion, error, or cancellation.

The Publisher is responsible for adhering to the protocol and coordinating with the data source. The Subscriber is responsible for processing elements and signaling demand. The Subscription is the object bridging these two responsibilities.

A Publisher can have multiple Subscribers. Each Subscriber has its own Subscription, its own demand, and can cancel independently. Cancelling one subscription does not implicitly cancel other subscriptions consuming the same Publisher.

## 3. Ways to subscribe in Project Reactor

Project Reactor provides several `subscribe` overloads to suit different consumption needs.

| Subscription method | When to use | Return value |
|---|---|---|
| `subscribe()` | Start consumption when individual elements do not need to be processed at the call site. | `Disposable` |
| `subscribe(value -> ...)` | Process each element with a callback. | `Disposable` |
| `subscribe(value -> ..., error -> ...)` | Handle data and errors with separate callbacks. | `Disposable` |
| `subscribe(value -> ..., error -> ..., complete -> ...)` | Need to handle data, errors, and completion. | `Disposable` |
| `subscribe(Subscriber)` | Need to implement Reactive Streams callbacks directly. | Subscription method does not return `Disposable` |

Example using callbacks:

~~~java
import reactor.core.Disposable;
import reactor.core.publisher.Flux;

Disposable handle = Flux.range(1, 5)
    .subscribe(
        value -> log.info("Received {}", value),
        error -> log.error("Stream error", error),
        () -> log.info("Stream completed")
    );
~~~

Reactor's convenience overloads request effectively unbounded demand (`Long.MAX_VALUE`). This is convenient for small streams or when the consumer can handle every emitted element. For large or unbounded sources, consider consumption capacity and backpressure policies instead of receiving all data by default.

When demand control is needed, `BaseSubscriber` can be used:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux<Integer> numbers = Flux.range(1, 100);

numbers.subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        process(value);
        request(1);
    }
});
~~~

This Subscriber requests one element initially and requests the next element after finishing processing the current value. In a real application, `process` needs to complete the consumption operation before calling the next `request(1)` if the goal is to keep at most one element in flight.

## 4. Distinguishing Subscription and Disposable

In Reactive Streams, `Subscription` is the protocol interface passed by the Publisher to the Subscriber. It has two main operations:

- `request(n)`: signal demand to receive more elements.
- `cancel()`: request to stop receiving data.

Project Reactor provides `Disposable` as an abstraction for managing and cancelling subscribed operations. The convenience `subscribe` overloads return a `Disposable` so the caller can proactively cancel:

~~~java
import reactor.core.Disposable;

Disposable subscriptionHandle = eventStream.subscribe(this::handleEvent);

// When the component no longer needs to receive events:
subscriptionHandle.dispose();
~~~

`Disposable` is not a Reactive Streams `Subscription`. It is a Reactor handle; when disposed, Reactor cancels the corresponding consumption. With `BaseSubscriber`, you can call `dispose()` to cancel the subscription that the subscriber manages.

Key points to remember:

- `Subscription` is a protocol interface containing both demand and cancellation.
- `Disposable` is a lifecycle management handle in Reactor focused on cancellation capability.
- `dispose()` represents the intent to cancel consumption; it does not send an `onComplete()` signal as confirmation.
- Do not cast `Disposable` to `Subscription`; the two abstractions have different purposes and contracts.

An example where `Disposable` is appropriate is when a UI component subscribes to an event stream and needs to unsubscribe when the component is closed:

~~~java
import reactor.core.Disposable;

final class DashboardController {
    private Disposable eventSubscription;

    void open() {
        eventSubscription = eventStream.subscribe(this::render);
    }

    void close() {
        if (eventSubscription != null) {
            eventSubscription.dispose();
        }
    }

    private void render(DashboardEvent event) {
        // Update display state.
    }
}
~~~

In a real application, ensure `close()` is called at the proper point in the UI lifecycle. If a new subscription is created on every `open()` without disposing the previous one, the same event may be processed multiple times.

## 5. Cancelling Subscriptions When Data Is No Longer Needed

Cancellation is a normal part of the subscription lifecycle. It is useful when:

- A user closes a screen or leaves a page.
- A new request supersedes an old request.
- A stream only needs a bounded number of elements.
- The application stops a background task.
- A data source is no longer being consumed.

For example, `take(3)` only lets downstream receive three elements. Once satisfied, the operator cancels the upstream subscription and completes the downstream stream:

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> firstThree = Flux.range(1, 100)
    .doOnCancel(() -> log.info("Source received cancellation request"))
    .take(3);

StepVerifier.create(firstThree)
    .expectNext(1, 2, 3)
    .verifyComplete();
~~~

Here, downstream receives three elements and then `onComplete()`. Upstream receives cancellation because no more data needs to be emitted. These are two events on the two sides of the operator.

Subscription cancellation is cooperative. It asks the source to stop emitting and release resources, but an I/O operation already sent down to a driver may not stop physically right away. Actual stopping capability depends on whether the source and driver support cancellation.

Do not expect `onComplete()` after calling `cancel()`. Cancellation is not a terminal signal sent to the Subscriber, and there is no separate cancellation confirmation callback in the Reactive Streams interface.

## 6. Multiple Subscribers and Independent Lifecycles

A Publisher can be subscribed to multiple times. With a cold source, each subscription usually creates a separate execution:

~~~java
import reactor.core.publisher.Mono;

Mono<String> greeting = Mono.fromSupplier(() -> {
    log.info("Creating greeting");
    return "Hello";
});

greeting.subscribe(value -> log.info("Subscriber A: {}", value));
greeting.subscribe(value -> log.info("Subscriber B: {}", value));
~~~

The Supplier can be invoked once per subscription. The two Subscribers receive results from two independent executions.

A hot Publisher can emit events independently of when a Subscriber subscribes. A late-joining Subscriber may miss events emitted earlier. For example, a shared event channel can keep emitting while multiple components subscribe and cancel at different times.

Sharing operators such as `share()` or `publish().refCount()` change how multiple Subscribers share a source. When using sharing, you need to understand the operator's connection and disconnection policies. One Subscriber cancelling does not necessarily stop the shared source if other Subscribers remain; the source may continue while consumers are still present.

Therefore, distinguish between:

- Publisher lifecycle: the source or pipeline may be reusable.
- Individual Subscription lifecycle: each subscription has its own demand and cancellation.
- Shared source lifecycle: may depend on the number of connected Subscribers and the sharing operator's policy.

## 7. Releasing Resources When a Stream Ends

A subscription may hold connections, cursors, file handles, or other resources. Resources must be released when the source completes, errors, or is cancelled.

For synchronous resources, Reactor provides `using`:

~~~java
import reactor.core.publisher.Flux;

Flux<String> lines = Flux.using(
    () -> openBufferedReader(path),
    reader -> readLines(reader),
    reader -> closeQuietly(reader)
);
~~~

The resource factory function runs only when there is a subscription. Reactor invokes the cleanup function when the stream terminates or is cancelled. This approach fits resources with synchronous release operations.

If the cleanup operation is also asynchronous, `usingWhen` can be used to describe the resource-creating Publisher, the resource-using Publisher, and the corresponding cleanup Publishers:

~~~java
import reactor.core.publisher.Mono;

Mono<Result> result = Mono.usingWhen(
    connectionFactory.create(),
    connection -> query(connection),
    connection -> connection.close(),
    (connection, error) -> connection.rollback().then(connection.close()),
    connection -> connection.close()
);
~~~

This example illustrates the three cleanup paths: completion, error, and cancellation. Adjust it according to the actual connection API; on error, rolling back before closing the connection may be appropriate. `usingWhen` ties asynchronous cleanup to the Publisher lifecycle instead of managing it manually across scattered callbacks.

Hooks like `doFinally`, `doOnCancel`, `doOnComplete`, and `doOnError` are useful for observing the lifecycle. However, when guaranteed resource closure is required, use resource management mechanisms such as `using` or `usingWhen` suited to the resource type.

## 8. Avoiding Nested Subscriptions in the Business Layer

A common design mistake is calling `subscribe()` inside a business method and returning `void` or a value that does not reflect the asynchronous outcome:

~~~java
void sendWelcomeEmail(User user) {
    emailClient.send(user.email())
        .subscribe();
}
~~~

This creates a subscription whose result, error, or lifecycle the caller cannot manage. If the caller needs to know when sending finishes, compose the Publisher and return it to the caller:

~~~java
Mono<Void> sendWelcomeEmail(User user) {
    return emailClient.send(user.email());
}
~~~

The caller decides when to subscribe and can compose this operation with other steps:

~~~java
Mono<Void> register(User user) {
    return userRepository.save(user)
        .flatMap(saved -> sendWelcomeEmail(saved));
}
~~~

In a Spring WebFlux application, controllers typically return `Mono` or `Flux` so the framework subscribes and manages consumption at the HTTP boundary. In a desktop application or UI component, a controller may subscribe itself, but should retain the `Disposable` and dispose of it when the component ends.

The practical principle is to let the lifecycle-owning component decide when to start and end a subscription. Business layers should return Publishers so callers can compose pipelines, handle errors, and manage cancellation at the proper boundary.

## 9. Testing Subscription Lifecycle

`StepVerifier` can verify data, terminal signals, and cancellation. Example testing a stream that completes normally:

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void subscriptionReceivesDataAndCompletes() {
    StepVerifier.create(Flux.just("A", "B"))
        .expectNext("A", "B")
        .verifyComplete();
}
~~~

Verifying that the source receives cancellation when downstream takes only two elements:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void takeCancelsSourceAfterTwoElements() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Flux<Integer> source = Flux.range(1, 10)
        .doOnCancel(() -> cancelled.set(true));

    StepVerifier.create(source.take(2))
        .expectNext(1, 2)
        .verifyComplete();

    assertTrue(cancelled.get());
}
~~~

Verifying that a `Disposable` can cancel an unbounded stream:

~~~java
import org.junit.jupiter.api.Test;
import java.util.concurrent.atomic.AtomicBoolean;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void disposeCancelsSubscription() {
    AtomicBoolean cancelled = new AtomicBoolean();

    Disposable handle = Flux.<Long>never()
        .doOnCancel(() -> cancelled.set(true))
        .subscribe();

    handle.dispose();

    assertTrue(cancelled.get());
}
~~~

These tests verify three different aspects: the Subscriber receives the expected data, a limiting operator cancels upstream on time, and the handle returned by `subscribe` can terminate consumption.

When testing asynchronous code or pipelines with schedulers, virtual time can be used to avoid real-time waiting. For resources, add tests verifying that cleanup runs on all three paths: completion, error, and cancellation.

Subscription lifecycle ownership is part of reactive application design. When you know which component starts the subscription, which component controls demand, and which component is responsible for cancellation, you can avoid duplicate subscriptions, limit work that is no longer needed, and release resources on time. This is the foundation for composing Mono, Flux, and Reactor operators into pipelines with clear lifecycles in Java.
