# Java Flow and Connecting to the Reactive Streams Ecosystem

Since Java 9, the JDK provides the `java.util.concurrent.Flow` API to describe reactive communication between a data emitter and a data receiver. This API contains the concepts `Publisher`, `Subscriber`, `Subscription`, and `Processor`, corresponding to the components in the Reactive Streams specification. Thanks to this contract similarity, a Java application can connect code using Flow with libraries using Reactive Streams, such as Project Reactor.

This topic belongs to the **Reactive Streams** chapter of REACTIVE_PROGRAMMING. The module focuses on reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and the backpressure mechanism of Reactive Streams; then practices Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. Understanding Java Flow's place helps integrate the JDK's standard API with libraries offering richer stream processing capabilities.

## What Is Java Flow?

`java.util.concurrent.Flow` was added in Java 9. It is a set of interfaces describing a data emission and consumption protocol with backpressure. Flow provides the following nested types:

| Type in Java Flow | Role |
|---|---|
| `Flow.Publisher<T>` | Emits elements of type `T` to registered Subscribers |
| `Flow.Subscriber<T>` | Receives subscription, data, and terminal signals from a Publisher |
| `Flow.Subscription` | Control bridge between Subscriber and Publisher; supports `request(n)` and `cancel()` |
| `Flow.Processor<T, R>` | Both a Subscriber receiving `T` and a Publisher emitting `R` |

These interfaces specify the communication contract. They do not provide a full operator suite like `map`, `filter`, `flatMap`, `retry`, or `window`. The JDK includes `SubmissionPublisher<T>` as a built-in Publisher implementation, though applications commonly combine Flow with reactive libraries to build larger pipelines.

## Relationship Between Java Flow and Reactive Streams

Reactive Streams is a specification and interface set independent of the JDK, widely used across the Java ecosystem. Java Flow brought corresponding interfaces into the JDK with the same communication model and backpressure semantics. The corresponding type pairs are:

| Java Flow (`java.util.concurrent`) | Reactive Streams (`org.reactivestreams`) |
|---|---|
| `Flow.Publisher<T>` | `Publisher<T>` |
| `Flow.Subscriber<T>` | `Subscriber<T>` |
| `Flow.Subscription` | `Subscription` |
| `Flow.Processor<T, R>` | `Processor<T, R>` |

The two interface groups have matching shapes and rules, yet belong to two different packages and are two separate Java types. A `Flow.Publisher<T>` is not automatically treated as an `org.reactivestreams.Publisher<T>`. Therefore, you cannot always pass a Flow object directly into `Flux.from(...)`, because `Flux.from` accepts a Reactive Streams Publisher. You need an adapter to translate the protocol at the boundary.

This difference mainly lies in the API types published by libraries. The essential concepts remain identical: the Subscriber receives `onSubscribe`, issues `request(n)`, receives `onNext`, and may eventually receive `onComplete` or `onError`. The Subscriber can cancel via `cancel`. Bridging from Flow to Reactive Streams preserves the meaning of demand, cancellation, and terminal signals when the adapter is implemented properly.

## Signal Contract in Java Flow

A custom Subscriber needs to understand the subscription lifecycle clearly:

1. The Publisher calls `onSubscribe(subscription)` to provide a Subscription.
2. The Subscriber calls `subscription.request(n)` to request data. There is no default demand if the Subscriber has not requested any.
3. The Publisher emits at most the requested number of elements via `onNext(item)`.
4. The Publisher ends with `onComplete()` on normal completion or `onError(error)` on failure.
5. The Subscriber can call `cancel()` to request stopping reception of further data.

Signals on a subscription must be serialized. The Publisher must not call `onNext` before `onSubscribe`, emit `null`, emit beyond demand, or continue emitting data after a terminal signal. If the Subscriber calls `request(n)` with non-positive `n`, a contract-compliant Publisher must signal an error per Flow rules. Cancellation is a request from the Subscriber; do not wait for `onComplete` as confirmation of a `cancel` call.

A Subscriber should be ready to receive signals immediately after handling `onSubscribe`, because the Publisher can emit synchronously when demand is requested. A common safe pattern is storing the Subscription and then calling `request` inside `onSubscribe`:

```java
import java.util.concurrent.Flow;

class LoggingSubscriber<T> implements Flow.Subscriber<T> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        System.out.println("Received: " + item);
        subscription.request(1);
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
```

The Subscriber above requests one element at the start and requests one more element after processing each element. This is demand-driven item-by-item consumption. In real applications, consider when to call `request` so it reflects processing capacity; if processing asynchronously, do not request unbounded elements and dump everything into an unbounded queue.

## `SubmissionPublisher`: Built-in Publisher in the JDK

`SubmissionPublisher<T>` is a `Flow.Publisher<T>` implementation in the JDK. It supports asynchronous data emission using an `Executor`, manages an individual buffer per Subscriber, and respects demand when delivering elements to Subscribers. The default constructor uses the common ForkJoinPool and a default buffer capacity; applications can specify an executor and buffer limit when creating the publisher.

The example below emits three order events. The Subscriber requests one element per receipt and notifies when the stream completes:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class FlowSubmissionExample {
    public static void main(String[] args) throws InterruptedException {
        CountDownLatch finished = new CountDownLatch(1);

        try (SubmissionPublisher<String> publisher =
                 new SubmissionPublisher<>()) {
            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    this.subscription = subscription;
                    subscription.request(1);
                }

                @Override
                public void onNext(String event) {
                    System.out.println("Event: " + event);
                    subscription.request(1);
                }

                @Override
                public void onError(Throwable error) {
                    error.printStackTrace();
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("All events delivered");
                    finished.countDown();
                }
            });

            publisher.submit("ORDER_CREATED");
            publisher.submit("PAYMENT_CONFIRMED");
            publisher.submit("ORDER_SHIPPED");
        }

        finished.await();
    }
}
```

`submit` puts elements into the publisher for distribution to Subscribers. Calling `close()` via try-with-resources signals that the source has ended; previously queued elements are processed before the completion signal. `CountDownLatch` holds the main thread until the Subscriber receives the terminal signal, because `SubmissionPublisher` delivery is asynchronous.

`SubmissionPublisher` maintains a bounded buffer per Subscriber. When a Subscriber is slow or fails to request data, that Subscriber's buffer can fill up. `submit` may block when no space remains; `offer` provides a way to attempt emission with a timeout and a handler when acceptance fails. If a drop strategy is chosen, the application must clearly specify which data may be dropped and monitor drop counts. Do not grow buffers unboundedly to mask a consumer falling behind.

The `close()` and `closeExceptionally(error)` methods terminate the publisher normally or due to an error, respectively. After a publisher closes, new data can no longer be submitted. Manage publisher lifecycle alongside the executor and subscribing components to avoid holding resources longer than necessary.

## Connecting Flow with Project Reactor

Project Reactor uses Reactive Streams interfaces in the `Flux` and `Mono` APIs. When a JDK library provides a `Flow.Publisher`, Reactor offers `JdkFlowAdapter` to convert between the two Publisher types. The adapter resides in Reactor Core's `reactor.adapter` package.

### Converting `Flow.Publisher` to `Flux`

```java
import java.util.concurrent.Flow;
import reactor.adapter.JdkFlowAdapter;
import reactor.core.publisher.Flux;

Flow.Publisher<String> jdkPublisher = obtainFlowPublisher();

Flux<String> events = JdkFlowAdapter.flowPublisherToFlux(jdkPublisher);

events
    .filter(event -> event.startsWith("ORDER_"))
    .map(String::toLowerCase)
    .subscribe(System.out::println);
```

`flowPublisherToFlux` wraps a Flow Publisher into a `Flux` so you can continue using Reactor operators. Reactor's Subscriber is translated by the adapter into the corresponding Flow Subscriber. Demand and cancellation are forwarded across the adapter boundary per contract.

### Converting a Reactor `Publisher` to `Flow.Publisher`

When an external API requires a `Flow.Publisher` type, you can convert a Reactor pipeline to Flow:

```java
import java.util.concurrent.Flow;
import reactor.adapter.JdkFlowAdapter;
import reactor.core.publisher.Flux;

Flux<Integer> pipeline = Flux.just(10, 20, 30)
    .map(value -> value + 1);

Flow.Publisher<Integer> flowPublisher =
    JdkFlowAdapter.publisherToFlowPublisher(pipeline);
```

`flowPublisher` can be passed to components that only understand Java Flow. Processing logic remains described by the Reactor pipeline; the adapter only translates the communication interface. Conversion does not automatically add a scheduler, turn a synchronous source asynchronous, or create parallelism. Execution behavior still depends on the Publisher and operators in the pipeline.

If your project uses another library in the Reactive Streams ecosystem, prefer that library's official adapter or the Flow-compatible adapter provided by Reactive Streams. Avoid writing a custom wrapper that merely forwards callbacks unless you fully handle demand, cancel, terminal signals, and serialization.

## Connecting Flow with Other Java Components

Java Flow fits when you need a reactive contract at the JDK layer without exposing direct framework dependencies in your public API. A library can accept `Flow.Publisher<T>` to consume events; an application implements the source with `SubmissionPublisher` or converts a Reactor pipeline to Flow at the boundary.

For example, a business component can expose a Flow API:

```java
import java.util.concurrent.Flow;

public interface OrderEventSource {
    Flow.Publisher<OrderEvent> events();
}
```

Using JDK interfaces keeps the API signature independent of `Flux` or `Mono`. In the implementation layer, the application can still use Reactor to combine data, handle retries, timeouts, schedulers, and testing. When integrating, agree on who owns the Publisher lifecycle, who is responsible for closing the source, and how errors propagate across the boundary.

Java Flow can also be combined with `CompletableFuture`. However, `CompletableFuture` typically represents a single asynchronous result, whereas Flow represents a sequence that may have multiple elements and demand. Converting a `CompletionStage<T>` into `Mono<T>` usually fits a single result; converting an event source into `Flow.Publisher<T>` fits when multiple elements arrive over time. Choosing types according to data semantics makes APIs clearer.

## When to Use Flow vs. When to Use Reactor?

| Need | Suitable Choice |
|---|---|
| Standard Publisher/Subscriber contract built into the JDK | Java Flow |
| Simple asynchronous Publisher within a JDK application | `SubmissionPublisher` |
| `map`, `filter`, `flatMap`, multi-source composition, retry, and timeout | Reactor `Flux`/`Mono` or an equivalent reactive library |
| Integrating a JDK library using Flow with a Reactor system | `JdkFlowAdapter` |
| Framework-independent public API with Reactor internal implementation | Expose `Flow.Publisher` and convert at the boundary |
| Scheduler control, context, and rich pipeline testing | Reactor and its corresponding testing tools |

Flow does not compete with Reactor at the same abstraction layer. Flow standardizes the protocol at the JDK level; Reactor provides a programming model and toolkit for building pipelines atop the Reactive Streams protocol. Using Flow at cross-library boundaries and Reactor for complex processing is a common combination.

## Points to Watch When Integrating

**Do not confuse semantic equivalence with type compatibility.** The two interface sets share roles yet cannot be passed interchangeably in Java signatures. Always convert via a compatible adapter.

**Do not assume an adapter creates asynchrony.** Converting a synchronous `Flow.Publisher` to `Flux` does not automatically move signal emission to another thread. If you need to switch execution context, use an appropriate Reactor scheduler after conversion.

**Preserve backpressure across boundaries.** The adapter must forward `request(n)` and `cancel`. If the original source is push-only, an explicit buffer or overflow policy is required; an adapter cannot force an external device to stop emitting if the source API does not support demand.

**Manage buffers and executors.** With `SubmissionPublisher`, a full buffer can cause `submit` to block. Choose buffer size, executor, and `offer` policy according to actual load. Avoid using the common pool for long blocking tasks.

**Manage terminal signals and errors.** Errors from a Flow source must flow through `onError`; errors occurring in a Reactor pipeline are translated into terminal signals when exported to Flow. Do not emit errors as data elements unless the domain model intentionally represents errors with a dedicated data type.

**Manage lifecycles.** Canceling a downstream subscription must propagate to the source. When using `SubmissionPublisher`, close the publisher when the source stops emitting and ensure subscribers have a chance to handle terminal signals if the application needs to wait for completion.

**Check the Java version.** `java.util.concurrent.Flow` and `SubmissionPublisher` exist since Java 9. Projects running on Java 8 must use the Reactive Streams interfaces from an external dependency or upgrade the runtime version before using JDK Flow APIs.

## Testing Flow and Reactor Interoperability

When testing an adapter, verify both data and protocol: elements arrive in order, demand propagates, cancel stops the source, and terminal signals translate to the right type. With Reactor pipelines, `StepVerifier` checks results on the `Flux`/`Mono` side; with a Flow Publisher, you can write a test Subscriber recording callbacks and use a latch to await asynchronous signals.

An example testing conversion from Flow to Flux:

```java
import java.util.concurrent.Flow;
import reactor.adapter.JdkFlowAdapter;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flow.Publisher<Integer> flowSource = obtainFlowPublisher();
Flux<Integer> adapted = JdkFlowAdapter.flowPublisherToFlux(flowSource);

StepVerifier.create(adapted)
    .expectNext(1, 2, 3)
    .verifyComplete();
```

`obtainFlowPublisher()` represents a Flow source created in the test, such as `SubmissionPublisher` or a mock Publisher. In asynchronous source tests, deterministically control emission timing and source closure; do not use `Thread.sleep` to guess that callbacks have finished. Use latches, virtual schedulers when appropriate, or test publisher utilities to synchronize expectations.

A thorough adapter test should also include a scenario where the Subscriber cancels after a few elements to verify the source stops, plus a scenario where the source ends with an error to verify errors are not turned into `onComplete`. With `SubmissionPublisher`, you can test slow consumers to verify the buffer/offer policy chosen by the application.

## Self-Check

1. Which Java version introduced Java Flow, and what are the roles of its four core interfaces?
2. Why can't `Flow.Publisher<T>` be passed directly into `Flux.from(...)` even though both APIs share a matching contract?
3. Which methods must a Flow Subscriber call to start receiving data and to request more elements after each processing step?
4. How does `SubmissionPublisher` handle asynchronous emission and per-Subscriber buffering? What can happen when a Subscriber is slow?
5. Does `JdkFlowAdapter` automatically create a new scheduler or turn a synchronous source asynchronous? Explain.
6. When converting a `Flux` into a `Flow.Publisher`, why is it still necessary to test demand, cancel, and terminal signals at the integration boundary?

Once you understand the relationship between Java Flow and Reactive Streams, you can use the JDK's standard API at integration boundaries, convert to `Flux`/`Mono` for pipeline construction, and uphold the demand contract, terminal signals, and subscription lifecycle across the entire system.
