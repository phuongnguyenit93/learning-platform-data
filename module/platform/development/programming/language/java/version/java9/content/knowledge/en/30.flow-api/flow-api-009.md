# Relationship Between Subscription and the Execution Engine

In Java's Flow API, a subscriber registering to receive data and the subscriber's callbacks being executed are two related parts with distinct responsibilities. `Publisher.subscribe(Subscriber)` establishes the reception relationship and initiates the `onSubscribe`/`Subscription.request(n)` protocol. The execution engine (executor), if used by the implementation, decides where callback tasks run and under what scheduling policy.

Distinguishing these two prevents false assumptions that calling `subscribe` always creates a new thread, that `request(n)` runs callbacks synchronously on its own, or that every Flow implementation must use an executor. Flow defines the signal-exchange and backpressure protocol; how signal delivery is implemented belongs to the specific publisher.

## 1. Components of the Flow API

The Flow API was introduced in Java 9, located in `java.util.concurrent`. The four core components are:

| Component | Role |
|---|---|
| `Flow.Publisher<T>` | Source emitting items of type T and allowing subscribers to register |
| `Flow.Subscriber<T>` | Component receiving `onSubscribe`, `onNext`, `onError`, `onComplete` signals |
| `Flow.Subscription` | Control relationship between publisher and one subscriber; provides `request(n)` and `cancel()` |
| `Flow.Processor<T,R>` | Both a subscriber receiving T and a publisher emitting R; often used as an intermediate stage |

A subscriber does not call `onNext` directly to pull data. It registers with a publisher, receives a subscription, and requests how many items it wants to receive. The publisher is responsible for emitting signals per the protocol.

Structural example:

```java
publisher.subscribe(subscriber);
```

This call takes a `Subscriber` to register. The `subscribe` method has a `void` return type; the subscription is passed to the subscriber through the `onSubscribe(Subscription)` callback, not returned directly from `subscribe`.

## 2. How Does Registration Establish the Reception Relationship?

The typical protocol starts in this order:

1. The application calls `publisher.subscribe(subscriber)`.
2. The publisher creates or sets up a subscription for that subscriber.
3. The publisher calls `subscriber.onSubscribe(subscription)`.
4. The subscriber stores the subscription and calls `request(n)` to express demand.
5. The publisher emits up to the requested number of items via `onNext(item)`.
6. When the source finishes or encounters a terminal error, the publisher sends `onComplete()` or `onError(error)`.

`onSubscribe` must arrive before other signals of that subscription. The publisher must not send `onNext` before the subscriber receives the subscription. The subscriber can request data immediately inside `onSubscribe` or later when the application is ready.

`subscribe` only establishes the relationship and starts the protocol. It does not mean data has finished processing, does not automatically request infinite items, and does not guarantee callbacks run on the thread calling `subscribe`.

A subscriber typically receives only items emitted by the publisher after registration, depending on the publisher's behavior. Do not assume a publisher retains history to replay for late subscribers; if replay is needed, choose an implementation supporting it or manage history yourself.

## 3. Subscription and Backpressure Are Not the Executor

`Flow.Subscription` controls data demand. Two primary methods:

```java
public interface Subscription {
    void request(long n);
    void cancel();
}
```

- `request(n)` signals that the subscriber wants to receive up to n additional items.
- `cancel()` signals that the subscriber no longer wants to receive further signals.

`n` must be positive. Invalid requests (0 or negative) violate the Flow contract; the publisher must terminate the subscription with an error signal per Flow rules. To indicate unbounded demand, `Long.MAX_VALUE` can be used.

Backpressure answers the question **how many items the publisher is permitted to send**. The executor answers the question **which mechanism and thread run the tasks**. The two mechanisms are independent:

| Question | Responsible Component |
|---|---|
| Has the subscriber registered? | `Publisher.subscribe` and subscription state |
| How many items is the subscriber requesting? | `Subscription.request(n)` |
| Did the subscriber cancel further reception? | `Subscription.cancel()` |
| Which thread are callbacks scheduled on? | Publisher implementation and the executor it uses |
| How many callbacks can run concurrently? | Executor together with the publisher's signal serialization rules |

For example, if a subscriber calls `request(1)`, the publisher may only emit one item until additional demand arrives. Using a 20-thread pool does not turn that request into 20 items; conversely, `request(Long.MAX_VALUE)` does not require the publisher to create 20 threads.

Do not use an executor as a substitute for backpressure. Increasing thread counts can increase parallelism, but does not inherently limit the amount of data sent to a subscriber.

## 4. Does the Flow API Require Using an Executor?

No. The interfaces `Flow.Publisher`, `Flow.Subscriber`, `Flow.Subscription`, and `Flow.Processor` describe the protocol. They do not take `Executor` in their method signatures and do not mandate that every publisher create threads or use a thread pool.

A custom publisher can invoke callbacks synchronously on the thread calling its methods, or use an executor, event loop, or another scheduling mechanism. Therefore, when reading an implementation, inspect that implementation's execution policy.

This also means:

- Calling `subscribe` on the `main` thread does not prove `onSubscribe` or `onNext` will run on `main`.
- Callbacks running on another thread do not by themselves prove the subscriber was properly registered or has demand.
- Do not rely on thread names or exact call timing unless the implementation API guarantees it.
- A synchronous publisher may run callbacks directly in the calling thread; an asynchronous publisher may schedule callbacks after the registration method returns.

Flow rules require signals of a subscription to be serialized: `onSubscribe`, `onNext`, `onError`, and `onComplete` must not overlap contrary to contract. However, different subscribers can be processed in parallel if the implementation and executor allow.

## 5. SubmissionPublisher Connects Flow to an Executor

`java.util.concurrent.SubmissionPublisher<T>` is a built-in publisher implementation since Java 9. It delivers items to subscribers asynchronously and uses an `Executor` to run delivery tasks.

An executor can be passed when creating the publisher:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

SubmissionPublisher<String> publisher =
        new SubmissionPublisher<>(executor, 16);
```

In this example:

- `publisher.subscribe(subscriber)` registers the subscriber.
- `SubmissionPublisher` creates a subscription and schedules callbacks via the executor.
- `onSubscribe`, `onNext`, and terminal signals are executed by the configured engine.
- `request(n)` still determines how many items the subscriber is ready to receive.
- A single-thread executor causes callbacks to execute sequentially on the thread managed by the executor; it does not alter demand counts.

The constructor accepts `Executor`, not requiring the specific `ExecutorService` type. An `ExecutorService` is convenient when the application needs to manage pool lifecycle (shutdown, await termination). Another executor can be used if its execution policy fits.

The default constructor of `SubmissionPublisher` uses the implementation's default executor, typically `ForkJoinPool.commonPool()` in standard configurations. If you need control over threads, parallelism, thread naming, or workload isolation, passing an explicit executor is clearer.

## 6. Complete Example: Registering on main, Callbacks Running on Executor

The program below uses `SubmissionPublisher` with a single-thread executor named `flow-delivery`. The subscriber initially requests one item; after each `onNext`, it requests one more item. The example shows that registration, demand, and callback threading are three related yet distinct concerns.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class Main {
    public static void main(String[] args) throws Exception {
        ExecutorService deliveryExecutor =
                Executors.newSingleThreadExecutor(task ->
                        new Thread(task, "flow-delivery"));

        CountDownLatch subscribed = new CountDownLatch(1);
        CountDownLatch completed = new CountDownLatch(1);
        AtomicReference<Throwable> failure = new AtomicReference<>();

        try {
            try (SubmissionPublisher<String> publisher =
                         new SubmissionPublisher<>(deliveryExecutor, 8)) {

                publisher.subscribe(new Flow.Subscriber<>() {
                    private Flow.Subscription subscription;

                    @Override
                    public void onSubscribe(Flow.Subscription subscription) {
                        this.subscription = subscription;
                        System.out.println("onSubscribe thread: "
                                + Thread.currentThread().getName());

                        subscription.request(1);
                        subscribed.countDown();
                    }

                    @Override
                    public void onNext(String item) {
                        System.out.println("onNext " + item + " thread: "
                                + Thread.currentThread().getName());

                        subscription.request(1);
                    }

                    @Override
                    public void onError(Throwable throwable) {
                        failure.set(throwable);
                        System.out.println("onError: "
                                + throwable.getClass().getSimpleName());
                        completed.countDown();
                    }

                    @Override
                    public void onComplete() {
                        System.out.println("onComplete thread: "
                                + Thread.currentThread().getName());
                        completed.countDown();
                    }
                });

                if (!subscribed.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Subscriber was not registered in time");
                }

                System.out.println("submit thread: "
                        + Thread.currentThread().getName());

                publisher.submit("A");
                publisher.submit("B");
                publisher.close();

                if (!completed.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Subscriber did not complete in time");
                }

                if (failure.get() != null) {
                    throw new IllegalStateException(
                            "Publisher failed", failure.get());
                }
            }
        } finally {
            deliveryExecutor.shutdown();

            if (!deliveryExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                deliveryExecutor.shutdownNow();
            }
        }
    }
}
```

Save the code into `Main.java`, compile, and run using JDK 17 or higher:

```bash
javac --release 17 Main.java
java Main
```

Stdout result:

```text
onSubscribe thread: flow-delivery
submit thread: main
onNext A thread: flow-delivery
onNext B thread: flow-delivery
onComplete thread: flow-delivery
```

Analysis:

1. The application calls `subscribe` from the `main` thread. `SubmissionPublisher` dispatches callbacks via the executor, so `onSubscribe` runs on `flow-delivery`.
2. Subscriber calls `request(1)` inside `onSubscribe`. This is a request for the first item, not a request for the executor to create a thread.
3. Main only submits data after the `subscribed` latch confirms the `onSubscribe` callback has run. Items A and B are submitted from the main thread.
4. After processing A, subscriber requests one more item. Similarly, after B it requests again; thus both items are delivered.
5. `close()` informs the publisher not to accept more items and to complete after previously submitted items. `onComplete` is called on the executor.
6. The completion latch lets `main` await the terminal signal before shutting down the executor. Do not shut down the executor too early while the publisher still needs it to run callbacks.

Latches in the example make the test ordering clear. In real applications, pick a coordination mechanism suited to the system's lifecycle and requirements; do not block UI threads or event-loop threads just to wait for callbacks.

## 7. How Does the Executor Affect Delivery?

An executor represents a task execution policy. Depending on the executor type, callbacks can run differently:

| Executor | Characteristics | Suitable Scenarios |
|---|---|---|
| `Executors.newSingleThreadExecutor()` | One thread processes tasks sequentially | Need easily observable execution order, lightweight workload |
| `Executors.newFixedThreadPool(n)` | Up to n worker threads | Multiple subscribers or independent callbacks needing parallel processing |
| `ForkJoinPool.commonPool()` | Shared pool for many tasks across the JVM | Short, divisible workloads that do not require pool isolation |
| Direct executor (`Runnable::run`) | Runs task immediately on the thread calling `execute` | Simple testing or very small tasks; must understand risk of nested callback execution in caller |

`Executor` specifies the `execute(Runnable)` method; the interface does not require implementations to create new threads. A direct executor can run tasks on the calling thread. Thus, merely looking at the `Executor` type cannot tell you whether callbacks are always asynchronous or always run on a separate thread.

With `SubmissionPublisher`, the executor is used to dispatch signals. A multi-thread pool can help process multiple subscribers concurrently, though signals for the same subscriber must still obey ordering and non-overlap. A single-thread pool can cause a slow subscriber to delay other delivery tasks sharing the pool.

### Do Not Block the Delivery Thread

The `onNext` callback should process quickly and return. If a callback blocks for a long time on network access, lock contention, or large file I/O, the executor thread may be unable to serve other subscribers in time. With a single-thread executor, one blocked callback can stall every subscriber using that executor.

If heavy processing must be offloaded to another executor, explicitly define how items are stored, completion ordering, queue bounds, and backpressure. Simply calling `request(Long.MAX_VALUE)` and pushing every item into an unbounded queue can make memory grow continuously if the consumer is slow.

## 8. Multiple Subscribers and Multiple Processors

A publisher can have multiple subscribers. Each subscriber has its own subscription and demand. One subscriber requesting one item does not mean every other subscriber also requested one item.

With `SubmissionPublisher`, each subscriber has its own buffer and delivery. The executor can run tasks for different subscribers on different workers. Even so, signals for each individual subscriber must be serialized per the protocol.

`Flow.Processor<T,R>` can sit between two stages:

```text
Source Publisher
      |
      v
Processor (Subscriber + Publisher)
      |
      v
Final Subscriber
```

Processor receives a subscription from upstream, requests data, processes items, and then emits downstream under its own subscriptions. Thus there are two demand flows:

- Downstream requesting how many items the processor emits.
- Processor requesting how many items upstream provides.

A proper processor needs to balance both sides so it neither pulls data faster than its processing capacity nor emits data beyond downstream demand. The processor implementation's executor (if any) decides where callbacks run; it does not replace demand coordination between upstream and downstream.

## 9. Timing of Registration, Emission, and Completion

When `subscribe` is called matters to the publisher. If data is sent before a subscriber registers, `SubmissionPublisher` is not a history store for late subscribers to automatically replay old items. Register before emitting if subscribers need to receive all newly sent items.

In multithreaded applications, concurrent `subscribe` and `submit` calls must be coordinated according to business requirements. If a subscriber must receive a specific message, enforce clear ordering between registration and submission rather than relying on a race between two threads.

`SubmissionPublisher.close()` closes the publisher normally: the publisher stops accepting more data, finishes delivering previously submitted items, and then sends `onComplete` to subscribers. `closeExceptionally(error)` terminates the publisher with an error and leads to `onError` for subscribers.

`Subscription.cancel()` is a subscriber-side operation: it cancels that subscription. It is not equivalent to `publisher.close()`, because the publisher may still be serving other subscribers.

## 10. Common Pitfalls

- **Assuming subscribe creates a thread:** Flow does not specify that. Only the concrete implementation and executor determine how callbacks execute.
- **Assuming subscribe returns a Subscription:** the method returns `void`; subscriber receives the subscription in `onSubscribe`.
- **Confusing request with scheduling:** `request(n)` expresses demand, not specifying a thread or executor.
- **Confusing executor with backpressure:** a multi-thread pool does not limit how many items a publisher is allowed to emit.
- **Assuming callbacks always run on another thread:** a direct executor can run tasks on the caller.
- **Not requesting demand:** a subscriber that does not request data may receive no `onNext` even after registering.
- **Requesting invalid counts:** request positive numbers only; do not use 0 or negative numbers to pause.
- **Blocking callbacks for too long:** can congest the executor and slow down other subscribers.
- **Shutting down the executor too early:** scheduled callbacks may fail to run if the executor is stopped before the publisher finishes.
- **Testing with only one subscriber:** each subscriber has independent demand, cancellation, and lifecycle.
- **Assuming a processor has only one demand:** a processor must coordinate upstream and downstream demand.
- **Forgetting to close the publisher:** subscribers may never receive a terminal signal if the source is not properly completed or terminated with an error.

## 11. Design Checklist

- Have you chosen the right publisher implementation and understood whether it invokes callbacks synchronously or asynchronously?
- Does the subscriber handle `onSubscribe` and store the subscription?
- Is demand requested item-by-item, in batches, or unboundedly?
- Does the executor fit the callback processing duration and subscriber count?
- Are long blocking operations avoided inside callbacks?
- If using a custom executor, who owns it and when is it shut down?
- Are `onError`, `onComplete`, and `cancel` handled?
- When using a processor, is bidirectional demand coordinated?
- Are buffering and producer/consumer rates controlled?
- Are late registration, slow consumers, publisher closing, and executor shutdown tested?

The Flow API separates the registration and demand-control protocol from the callback execution policy. `subscribe` establishes the relationship, `Subscription.request(n)` controls demand, and an executor participates only when a publisher implementation uses it to schedule tasks. `SubmissionPublisher` is a concrete example of connecting these three parts; understanding each part's role helps design controlled reactive pipelines, avoid thread starvation, and avoid confusing backpressure with concurrency.
