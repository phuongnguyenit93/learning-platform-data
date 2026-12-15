# Distinguishing the Flow Contract from a Full Reactive Processing Library

## Objectives

After this lesson, you can:

- Explain the role of `java.util.concurrent.Flow` in Java 9.
- Distinguish the Publisher/Subscriber protocol from a reactive framework with rich operators and operational utilities.
- Understand the responsibilities of `Publisher`, `Subscriber`, `Subscription`, and `Processor`.
- Describe demand and backpressure, and distinguish them from buffering or dropping strategies.
- Identify what the JDK provides via `SubmissionPublisher` and what requires a dedicated library.
- Choose between Flow or a reactive library based on real application requirements.

## 1. Flow Is a Communication Contract, Not a Complete Reactive Framework

Java 9 brings the `java.util.concurrent.Flow` API into the JDK. This API defines interfaces so a data-emitting party and a data-consuming party can coordinate under a publish-subscribe model with demand and backpressure.

Flow focuses on the protocol between components. It specifies how to register a subscriber, send signals, request item counts, and cancel a subscription. It does not provide a rich built-in suite of operators to transform, combine, retry, share, or orchestrate every kind of stream.

Three layers must be distinguished:

1. **Flow protocol:** the interfaces and signal rules for publisher and subscriber interaction.
2. **Built-in JDK utilities:** for example `SubmissionPublisher`, an asynchronous buffered publisher supporting demand.
3. **Reactive libraries:** libraries like Project Reactor or RxJava that additionally provide operators, schedulers, error strategies, testing tools, and integration utilities.

Therefore, saying an application uses Flow does not mean the application already has every capability of a reactive framework. Flow provides the communication foundation on which other components can build.

## 2. Four Components of Flow

The main types reside in `java.util.concurrent.Flow`:

| Component | Role |
|---|---|
| `Flow.Publisher<T>` | Allows subscribers to register to receive items of type T |
| `Flow.Subscriber<T>` | Receives subscription, data, and terminal signals |
| `Flow.Subscription` | Represents the subscription relationship; subscriber uses it to request or cancel |
| `Flow.Processor<T, R>` | Both an input subscriber of type T and an output publisher of type R |

### 2.1. Publisher

Publisher exposes the registration method:

~~~java
public interface Publisher<T> {
    void subscribe(Subscriber<? super T> subscriber);
}
~~~

Publisher is responsible for creating subscriptions and sending signals according to the protocol. A publisher can serve multiple subscribers; each subscriber has its own subscription and demand. One subscriber requesting more items does not automatically increase another subscriber's demand.

### 2.2. Subscriber

Subscriber receives four callbacks:

~~~java
public interface Subscriber<T> {
    void onSubscribe(Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}
~~~

The basic sequence is:

1. Publisher calls `onSubscribe` to hand over the subscription.
2. Subscriber calls `request(n)` on the subscription to request data.
3. Publisher sends up to the requested number of items via `onNext`.
4. Upon normal completion, publisher calls `onComplete`; on error, it calls `onError`.

`onError` and `onComplete` are terminal signals. After either of these signals, the subscription does not continue sending `onNext` or a second terminal signal.

### 2.3. Subscription

Subscription provides two operations:

~~~java
public interface Subscription {
    void request(long n);
    void cancel();
}
~~~

- `request(n)` signals that the subscriber is ready to receive up to n additional items.
- `cancel()` asks the publisher to stop emitting data for that subscription.

The value `n` must be positive. Invalid requests must be handled per the Flow contract with an error signal. Multiple `request` calls accumulate demand; publisher must not send beyond total remaining demand.

### 2.4. Processor

Processor combines two roles:

~~~java
public interface Processor<T, R>
        extends Subscriber<T>, Publisher<R> {
}
~~~

A processor can receive data T, transform or filter it, and emit data R. It must coordinate demand on both the input and output sides. Merely implementing the two interfaces does not automatically create a proper throttling mechanism; the processor author still must manage queues, signals, errors, cancellation, and concurrency.

## 3. Demand and Backpressure Are Core Parts of the Contract

In a simple push model, a publisher can emit data faster than a subscriber processes it. That easily leads to unbounded queue growth, increased latency, or out-of-memory errors.

Flow puts demand into the protocol. Subscriber requests the number of items it is ready to receive:

~~~java
subscription.request(1);
~~~

After processing one item, the subscriber can request more:

~~~java
@Override
public void onNext(Integer item) {
    process(item);
    subscription.request(1);
}
~~~

Publisher may send no more items than the requested demand. This is the foundation of backpressure: the emission rate is bound by the demand expressed by the subscriber.

Backpressure does not by itself decide what the application should do when the data source cannot slow down. For example, a sensor or callback from an external system may keep generating events. The application still needs to choose an appropriate policy:

- Hold data in a bounded buffer.
- Slow down or pause the source if the source supports it.
- Drop items under an explicitly defined policy.
- Coalesce multiple events into an aggregated value.
- Reject data or signal an error when limits are exceeded.

Do not treat backpressure as an infinite buffer. Demand controls the number of emitted items per the protocol; storage and handling strategies when a source outpaces a subscriber remain a publisher or application decision.

## 4. Signal Rules That Must Be Respected

When implementing Flow yourself, uphold the following principles:

- Publisher must call `onSubscribe` before subscriber data or completion callbacks.
- Subscriber receives `onNext` only within remaining demand.
- Signals for the same subscription must be serialized; do not invoke multiple `onNext` calls concurrently for the same subscriber.
- After `onError` or `onComplete`, emit no further signals.
- Subscriber may call `cancel()` when no longer interested in data.
- Publisher must handle canceled subscribers or subscriptions.
- Exceptions during processing must be translated into appropriate error signals; do not continue emitting data after a terminal signal.

These rules allow independent implementations to interoperate without knowing each other's internal details. If writing a custom publisher or processor, test scenarios with multiple requests, cancellation, errors, completion, and races across operations.

## 5. What Does the JDK Provide via SubmissionPublisher?

The JDK includes `SubmissionPublisher<T>`, an implementation of `Flow.Publisher<T>`. It supports sending data asynchronously to subscribers using an executor and per-subscriber buffers.

Example creating a publisher:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();
SubmissionPublisher<Integer> publisher =
        new SubmissionPublisher<>(executor, 8);
~~~

Notable operations:

- `subscribe(subscriber)`: registers a subscriber.
- `submit(item)`: sends an item to subscribers; the call may block when a subscriber's buffer is full until space opens.
- `offer(item, ...)`: attempts a non-blocking-style send unlike `submit`; overloads can take a timeout and a handler to decide handling when immediate acceptance fails.
- `close()`: closes the publisher after submitted items, then emits completion signals in order.
- `closeExceptionally(error)`: closes the publisher with an error.

`SubmissionPublisher` is useful when a basic asynchronous publisher in the JDK is needed. It is not a general-purpose reactive operator suite. You still have to write subscribers, processors, or transformation logic yourself if needed.

### 5.1. submit and offer Do Not Share the Same Policy

`submit` is appropriate when the application accepts waiting so the publisher can place items into the buffer. If the subscriber is slow, submitting can block the sending thread.

`offer` is appropriate when the caller needs to attempt sending without blocking like `submit`. If the item cannot be queued, the configured handler can decide to retry or reject the item; data may be dropped depending on the policy the application chooses.

Choose a policy based on data requirements:

- For business data that must not be lost, use durable storage or suitable retry/throttling strategies; do not drop silently.
- For telemetry metrics where partial loss is acceptable, controlled dropping is sometimes reasonable.
- For continuous state data, keeping only the latest value may work if business rules permit.

## 6. Runnable Example: Flow and SubmissionPublisher

The following example uses a dedicated executor so callback ordering is easy to observe. The subscriber requests one item at a time, only requesting the next item after finishing processing.

Create file **FlowContractDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowContractDemo {

    private static final class PrintingSubscriber
            implements Flow.Subscriber<Integer> {

        private final CompletableFuture<Void> completed =
                new CompletableFuture<>();

        private Flow.Subscription subscription;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            System.out.println("subscribed");
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            System.out.println("received: " + item);
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            completed.completeExceptionally(error);
        }

        @Override
        public void onComplete() {
            System.out.println("completed");
            completed.complete(null);
        }

        void awaitCompletion() throws Exception {
            completed.get(5, TimeUnit.SECONDS);
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor(
                task -> new Thread(task, "flow-demo"));

        PrintingSubscriber subscriber = new PrintingSubscriber();

        try {
            try (SubmissionPublisher<Integer> publisher =
                         new SubmissionPublisher<>(executor, 8)) {

                publisher.subscribe(subscriber);

                publisher.submit(10);
                publisher.submit(20);
                publisher.submit(30);
            }

            // Publisher was closed upon exiting try-with-resources.
            subscriber.awaitCompletion();
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Compile and run with Java 17:

~~~bash
javac --release 17 -Xlint:all -d out FlowContractDemo.java
java -cp out FlowContractDemo
~~~

Exact output:

~~~text
subscribed
received: 10
received: 20
received: 30
completed
~~~

Subscriber requests only one item in `onSubscribe`. Only after each `onNext` does it request the next item. Publisher is closed after sending three items; the `onComplete` signal appears after the submitted items.

This example illustrates the protocol and a built-in publisher utility in the JDK. It does not yet provide transformation operators like map/filter/flatMap, retries, merging multiple sources, or complex stream management.

## 7. What Additional Tooling Do Reactive Libraries Provide?

A reactive library typically builds on a compatible publisher/subscriber protocol and provides higher-level APIs. Examples in the current Java ecosystem include Project Reactor and RxJava.

Depending on the library, common capabilities include:

| Capability | Flow in the JDK | Reactive Library |
|---|---|---|
| Subscribe and signal contract | Yes | Yes, or integrated via compatible publishers |
| Demand/backpressure | Built into protocol | Often includes additional strategies and operator support |
| Basic buffered publisher | `SubmissionPublisher` | Many buffer configurations and operators |
| map/filter | Implement yourself or use other components | Built-in operators |
| flatMap/merge/combine | Coordinate publishers yourself | Dedicated operators |
| Retry and error recovery | Build yourself | Typically supported via operators |
| Schedulers and pipeline orchestration | Pick Executor, wire logic manually | Dedicated abstractions and operators |
| Testing publishers/pipelines | Write custom test subscribers | Typically has specialized test utilities |
| Context, replay, hot/cold sources | Design yourself | Library-dependent abstractions and support |

A full library helps describe pipelines declaratively: transforming, filtering, combining, scheduling, and error handling. It also commonly provides testing tools and adapters for other ecosystem components.

However, a library does not eliminate the need to understand backpressure. Operators can allocate buffers, alter demand, or change concurrency; poorly chosen operators still cause large queues, high latency, or data loss.

## 8. How Are Flow and Reactive Streams Related?

Flow was designed with interfaces corresponding to the components in Reactive Streams. Both sets of types share the same protocol goals and can be connected using suitable adapters.

However, their Java types live in different packages:

- JDK: `java.util.concurrent.Flow.Publisher`, `Flow.Subscriber`, `Flow.Subscription`.
- Reactive Streams: interfaces in the `org.reactivestreams` package.

An object implementing `Flow.Publisher` is not automatically an `org.reactivestreams.Publisher`; the compiler treats them as two distinct types. When connecting JDK Flow with a library using Reactive Streams, a compatible adapter or bridge is required.

Do not cast directly or assume the two interfaces are equivalent in the type system. Use official adapters provided by the library or integration module, and check version compatibility.

## 9. When to Choose Flow, When to Choose a Library?

Choose Flow and JDK utilities when:

- You need a standard, lightweight protocol for internal components to exchange data.
- You want to avoid adding dependencies for a simple publisher/subscriber.
- You need direct control over executors, buffers, and emission rules.
- You are building adapters or integrations between components using the Flow protocol.

Consider a reactive library when:

- Pipelines have many map/filter/flatMap steps or combine multiple sources.
- You need retry, timeout, fallback, debounce, windowing, or concurrency control.
- You need schedulers, context propagation, testing tools, and ecosystem integration.
- The team wants high-level reactive abstractions instead of writing operators and orchestration manually.

Also evaluate dependency cost, Java compatibility, team familiarity, backpressure policies, and operational tooling. Do not pick a library just for the "reactive" label; identify the exact operators and behaviors the application genuinely needs.

## 10. Common Pitfalls

### Treating Flow as a Complete Reactive Framework

Flow defines the core protocol. Rich operators and pipeline utilities typically must be implemented manually or obtained from another library.

### Thinking SubmissionPublisher Includes Every Operator

`SubmissionPublisher` is an asynchronous buffered publisher. It does not replace a library offering map/filter/flatMap, retries, and testing tools.

### Ignoring Demand

Publisher must not emit beyond remaining demand. Subscriber needs to request more when ready to receive data.

### Assuming Backpressure Solves Unpausable Sources Automatically

External sources may keep generating events. Applications still need bounded buffers, controlled dropping, coalescing, or durable storage mechanisms.

### Using submit Without Accounting for Blocking

`SubmissionPublisher.submit` can wait when buffers are full. If called from latency-sensitive threads, review executors and submission policies.

### Using offer Without Defining Behavior When an Item Is Rejected

`offer` may fail to place an item into the buffer. Handlers must clearly specify retry or drop; never assume every item was emitted.

### Treating Flow and org.reactivestreams as the Same Type

They share corresponding contracts but belong to different packages and are not assignment-compatible. Adapters are required when bridging the two ecosystems.

### Writing a Custom Processor Without Bidirectional Demand Management

Processor must coordinate input requests, queues, output, cancellation, and error signals. Simply forwarding callbacks without upholding the contract can exceed demand or lose terminal signals.

## 11. Checklist

- [ ] Distinguished Flow protocol, SubmissionPublisher, and reactive libraries.
- [ ] Understood roles of Publisher, Subscriber, Subscription, and Processor.
- [ ] Understood demand as the cap on items a publisher may emit.
- [ ] Defined policy when source outpaces subscriber.
- [ ] Understood SubmissionPublisher has buffers and can block in submit.
- [ ] Defined behavior when offer cannot accept an item.
- [ ] Recognized Flow does not provide a complete reactive operator suite itself.
- [ ] Selected libraries based on genuinely needed operators, schedulers, retries, and tools.
- [ ] Used adapters when bridging Flow with org.reactivestreams.
- [ ] Compiled and ran the example with Java 9+.
