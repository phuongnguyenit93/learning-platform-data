# Publish-Subscribe Data Stream Model with Java Flow

## Objective

Java 9 adds the **Flow API** in the `java.util.concurrent` package to model asynchronous data publishing and subscription. This API is based on the Reactive Streams model: one side publishes data, one or more sides subscribe to receive it, and the receiving side controls the amount of data it is ready to process through the **backpressure** mechanism.

The Flow API defines four main components:

- **Publisher<T>** publishes items of type T.
- **Subscriber<T>** subscribes to receive and process items.
- **Subscription** connects a Publisher with a Subscriber, while carrying operations for requesting data and canceling the subscription.
- **Processor<T,R>** is both a Subscriber<T> and a Publisher<R>, used for intermediate data processing.

Java also provides **SubmissionPublisher<T>**, a built-in Publisher implementation that supports per-subscriber buffering and delivers data via an Executor.

## 1. Why Is the Publisher–Subscriber Model Needed?

In a data processing stream, the data producer and the data consumer often operate at different speeds. If the publisher sends faster than the subscriber can process, data can accumulate in memory or overload the system.

The Publisher–Subscriber model separates the two roles:

- Publisher is responsible for publishing data when new data is available.
- Subscriber is responsible for subscribing and processing data.
- Subscription allows the Subscriber to signal the amount of data it is ready to receive.

The Subscriber does not have to receive all data immediately. It can request one item at a time or a batch of items when ready. This throttling mechanism is called **backpressure**.

The Flow API also decouples data publishing from specific processing logic. The Publisher does not need to know whether the Subscriber will store the data, log it, update the UI, or forward it to another pipeline.

## 2. Four Core Components

The types are declared inside the **Flow** class:

```java
Flow.Publisher<T>
Flow.Subscriber<T>
Flow.Subscription
Flow.Processor<T, R>
```

### Publisher<T>

Publisher is the source that emits data. The interface has the method:

```java
void subscribe(Flow.Subscriber<? super T> subscriber);
```

When a Subscriber calls `subscribe()`, the Publisher begins establishing a subscription relationship. The Publisher must not arbitrarily send items before notifying the Subscriber of the Subscription.

A Publisher can have multiple Subscribers. Each Subscriber has its own Subscription, so the amount of data requested by each Subscriber can differ.

### Subscriber<T>

Subscriber receives signals from the Publisher through four callbacks:

```java
public interface Subscriber<T> {
    void onSubscribe(Flow.Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}
```

Meaning:

- **onSubscribe(subscription)** is called when the subscription is established. The Subscriber keeps the Subscription and calls `request()` to demand data.
- **onNext(item)** receives an item. The Publisher may only emit a number of items not exceeding the amount the Subscriber has requested.
- **onError(error)** notifies that the stream has terminated due to an error.
- **onComplete()** notifies that the stream has completed normally.

`onError()` and `onComplete()` are terminal signals. Once either has been sent, the Publisher must not send further `onNext()` or another terminal signal to that Subscriber.

### Subscription

Subscription represents the relationship between a specific Publisher and a specific Subscriber. It has two methods:

```java
public interface Subscription {
    void request(long n);
    void cancel();
}
```

**request(n)** signals that the Subscriber is ready to receive up to n additional items. The value n must be positive. If n is non-positive, the Publisher must report an `IllegalArgumentException` error via `onError()` according to the Flow contract.

**cancel()** signals that the Subscriber no longer wishes to receive data from that Subscription. After cancellation, the Publisher should stop sending data to the Subscriber. However, a signal already scheduled or in progress may create a race at the time of cancellation; one should not rely on `cancel` to retract a callback that has already started.

`request(Long.MAX_VALUE)` can be called to indicate effectively unbounded demand. If load control is desired, the Subscriber should request a quantity suited to its processing capacity rather than always requesting unboundedly.

### Processor<T,R>

Processor combines two roles:

```java
public interface Processor<T, R>
        extends Flow.Subscriber<T>, Flow.Publisher<R> {
}
```

It receives data of type T from an upstream Publisher, processes or transforms the data, and then publishes data of type R to a downstream Subscriber.

Example of a pipeline:

```text
Publisher<Integer>
       |
       v
Processor<Integer, String>
       |
       v
Subscriber<String>
```

Processor is useful when filtering, transforming, grouping, or applying a business step in the middle of a stream is needed. When implementing a Processor, demand from downstream must be coordinated with the upstream Subscription. Continuously requesting from upstream without controlling downstream consumption capacity can cause the Processor to build up a backlog and defeat the purpose of backpressure.

## 3. Subscription and Data Publishing Lifecycle

A typical Flow stream proceeds in the following order:

1. Subscriber calls `publisher.subscribe(subscriber)`.
2. Publisher calls `subscriber.onSubscribe(subscription)` to hand over the Subscription.
3. Subscriber calls `subscription.request(n)` to request data.
4. Publisher emits up to n items via calls to `onNext(item)`.
5. Subscriber may request additional data during or after processing each item.
6. Upon normal completion, Publisher calls `onComplete()`; on error, Publisher calls `onError(error)`.
7. Subscriber may call `cancel()` before the stream finishes to stop receiving more data.

Publisher must call `onSubscribe()` before data callbacks or terminal signals. Signals for a Subscription must follow the ordering and rules of Flow; Subscriber should not assume callbacks run on the thread that called `subscribe()` or `submit()`, as that depends on the Publisher and Executor.

### Signal Rules to Remember

- Each Subscriber receives a Subscription through `onSubscribe()`.
- Do not send `onNext()` exceeding the number of items the Subscriber has requested.
- Do not send `onNext()` before `onSubscribe()`.
- `onError()` or `onComplete()` terminates the stream; do not emit subsequent signals after a terminal signal.
- Subscriber must handle both error and normal completion cases.
- Subscriber should call `request()` with a positive number; a non-positive request is an error under the Flow contract.

## 4. Backpressure: Subscriber Controls Data Volume

Backpressure is the mechanism that allows the receiving side to control the data publishing rate. Instead of letting the Publisher push data without limit, the Subscriber actively sends demand through `request(n)`.

Example:

```java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1);
}

@Override
public void onNext(Integer item) {
    process(item);
    subscription.request(1);
}
```

The Subscriber initially requests only one item. After finishing processing the current item, it requests one more item. This creates a sequential processing pace matching the Subscriber's capacity.

Some common request strategies:

| Strategy | How It Works | When Appropriate |
|---|---|---|
| One item at a time | Call `request(1)` after each processing step | Sequential processing, each item is resource-intensive |
| Batch request | Call `request(batchSize)` | Batch processing or grouped data writes |
| Unbounded request | Call `request(Long.MAX_VALUE)` | Small streams or Subscriber is guaranteed to have sufficient processing capacity |
| Cancel subscription | Call `cancel()` | No longer need to receive data |

Not every Publisher has the same buffering policy or handling behavior when a Subscriber is slow. Flow defines the contract for exchanging signals and demand; buffering strategies, threading, and overload handling depend on the implementation.

## 5. SubmissionPublisher: Built-in Publisher in the JDK

**SubmissionPublisher<T>** is a Publisher implementation available in Java 9+. It supports:

- Registering multiple Subscribers.
- Delivering items to Subscribers via an **Executor**.
- Per-Subscriber buffering.
- Throttling delivery according to Subscriber demand.
- Closing the Publisher normally or terminating with an error.

Basic initialization:

```java
SubmissionPublisher<String> publisher =
        new SubmissionPublisher<>();
```

The default constructor uses the common ForkJoinPool and the default buffer capacity. A custom Executor and maximum buffer capacity can be passed:

```java
SubmissionPublisher<String> publisher =
        new SubmissionPublisher<>(executor, 256);
```

Some commonly used methods:

| Method | Meaning |
|---|---|
| `subscribe(subscriber)` | Register a Subscriber |
| `submit(item)` | Publish an item to current Subscribers; may block when a Subscriber is slow and the buffer is full |
| `offer(item, ...)` | Attempt to publish an item with a handling policy when the buffer is insufficient |
| `close()` | Close the Publisher and complete the stream normally |
| `closeExceptionally(error)` | Terminate the stream with an error |
| `getNumberOfSubscribers()` | Get the current number of Subscribers |
| `estimateMaximumLag()` | Estimate the maximum lag between published data and data processed by Subscribers |
| `estimateMinimumDemand()` | Estimate the smallest remaining demand among Subscribers |

`submit()` is suitable when the application wants to send data and accepts waiting for buffer resources. For high-load streams, consider the impact of blocking on the publishing thread.

`offer()` has overloads that handle slow Subscribers, such as a timeout and a handler function to decide when an item cannot be accepted. Inspect the return value and choose a drop/retry policy suited to business requirements; never silently assume every `offer` call succeeded in delivering.

`close()` signals that the Publisher will not emit further items and completes after processing already-submitted items according to the Publisher's mechanism. Use `closeExceptionally(error)` if the stream needs to terminate with an error.

## 6. Writing a Subscriber with Backpressure

A Subscriber typically stores the Subscription received in `onSubscribe()` and then requests data according to its demand.

Skeleton example:

```java
import java.util.concurrent.Flow;

public class OneAtATimeSubscriber
        implements Flow.Subscriber<Integer> {

    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(Integer item) {
        process(item);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        handleError(error);
    }

    @Override
    public void onComplete() {
        finish();
    }

    private void process(Integer item) {
        // Process one item.
    }

    private void handleError(Throwable error) {
        // Record or forward the error.
    }

    private void finish() {
        // Release resources after the stream ends.
    }
}
```

This is an illustrative skeleton; the business methods must be provided in a real class. In real applications, a Subscriber also needs to consider:

- If processing an item fails, do not silently ignore the error.
- Do not call `request()` with 0 or a negative number.
- Do not hold resources longer than the Subscription lifecycle.
- Do not let callbacks block for too long if the Publisher uses an Executor with few threads.
- Cancel the Subscription when the application no longer needs data.

## 7. Complete Java Example

The following example uses `SubmissionPublisher` and a Subscriber requesting one item at a time. The direct executor `Runnable::run` is chosen so that stdout ordering is easy to verify; in real asynchronous applications, an Executor matching the system's threading model can be passed.

Create file **FlowPublisherSubscriberDemo.java**:

```java
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class FlowPublisherSubscriberDemo {
    private static final class OneAtATimeSubscriber
            implements Flow.Subscriber<Integer> {
        private Flow.Subscription subscription;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            System.out.println("subscribed");
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            System.out.println("item: " + item);
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            System.out.println("error: "
                    + error.getClass().getSimpleName());
        }

        @Override
        public void onComplete() {
            System.out.println("complete");
        }
    }

    public static void main(String[] args) {
        SubmissionPublisher<Integer> publisher =
                new SubmissionPublisher<>(Runnable::run, 8);
        try {
            publisher.subscribe(new OneAtATimeSubscriber());
            System.out.println("subscribers: "
                    + publisher.getNumberOfSubscribers());

            publisher.submit(10);
            publisher.submit(20);
            publisher.submit(30);
        } finally {
            publisher.close();
        }
    }
}
```

Compile and run on Java 17+:

```bash
javac --release 17 FlowPublisherSubscriberDemo.java
java FlowPublisherSubscriberDemo
```

Exact stdout:

```text
subscribed
subscribers: 1
item: 10
item: 20
item: 30
complete
```

Explanation:

1. Subscriber registers with Publisher.
2. Publisher calls `onSubscribe()` and Subscriber requests one item.
3. Each time `onNext()` receives an item, Subscriber requests one more item.
4. Publisher emits 10, 20, and 30 in sequence.
5. When Publisher closes, Subscriber receives `onComplete()`.

The example uses a direct Executor to simplify verification. When using an asynchronous Executor, callbacks may run on another thread; if the program needs to wait for results, coordinate using a latch, future, or appropriate synchronization mechanism instead of assuming `submit()` has caused all callbacks to finish.

## 8. Combining Multiple Subscribers

A Publisher can emit the same data to multiple Subscribers. Each Subscriber has its own Subscription and demand:

```text
                 +--> Subscriber A (request 1)
Publisher -------+
                 +--> Subscriber B (request 10)
```

Subscribers A and B can process the same item at different speeds. Publisher must respect the demand of each Subscription. With SubmissionPublisher, buffers and lag are managed separately per Subscriber; a slow Subscriber can affect `submit` or `offer` according to the Publisher's buffer policy.

When designing for multiple Subscribers:

- Determine which Subscribers must receive every item and which Subscribers may drop data.
- Choose a buffer capacity suited to publishing rate and consumption capacity.
- Monitor lag using SubmissionPublisher's estimation methods.
- Avoid letting a slow callback hold the publishing thread for too long.
- Define the policy when a Subscriber errors or cancels its subscription.

## 9. Flow API vs. Stream API Differences

The names can be confusing, but **java.util.concurrent.Flow** and **java.util.stream.Stream** serve two different models.

| Criterion | **Stream API** | **Flow API** |
|---|---|---|
| Package | `java.util.stream` | `java.util.concurrent` |
| Model | Data processing pipeline | Publisher–Subscriber |
| Activation | Terminal operation pulls the pipeline | Subscriber registers and requests data |
| Backpressure | No demand protocol between steps | Yes, via `Subscription.request(n)` |
| Lifecycle | Typically a finite, single-use pipeline | Can be a long-lived, asynchronous stream |
| Main components | Source, intermediate operation, terminal operation | Publisher, Subscriber, Subscription, Processor |

Use Stream API for processing collections or traversable data sources in a pipeline. Use Flow when communication between a data source and a consumer is needed under an asynchronous, subscription-based model with demand throttling.

Flow API is conceptually compatible with Reactive Streams. Reactive libraries may provide adapters or their own implementations to bridge with Flow; do not assume every Stream or every Publisher can directly substitute for one another.

## 10. Common Pitfalls and How to Avoid Them

1. **Forgetting to call request() in onSubscribe()**: Publisher has no demand to emit items. Request an appropriate count as soon as the Subscription is established.
2. **Unnecessarily requesting unbounded data**: using `Long.MAX_VALUE` can cause Subscriber to receive data faster than it can process. Choose batch or per-item requests when backpressure is needed.
3. **Calling request(0) or requesting a negative number**: this is an invalid request and leads to an error signal under the Flow contract.
4. **Not handling onError()**: asynchronous errors can be missed or fail to reach error management. Always implement this callback.
5. **Not handling onComplete()**: resources or business state may not be finalized on time.
6. **Submitting data after the Publisher has closed**: after `close` or `closeExceptionally`, the Publisher no longer accepts new items due to its terminated lifecycle.
7. **Confusing cancel() with guaranteed stopping of background work**: `cancel` terminates the Subscription's demand; it does not automatically halt all external work the Publisher is performing.
8. **Assuming callbacks always run on the thread calling submit()**: SubmissionPublisher uses an Executor; callbacks may run on another thread. Synchronize shared state properly.
9. **Letting callbacks block for too long**: a slow Subscriber can increase lag and consume buffer space. Consider offloading heavy work to a separate executor while still managing demand.
10. **Treating Flow.Publisher as a concrete implementation**: Publisher is just an interface. Use SubmissionPublisher or an appropriate implementation to actually publish data.
11. **Confusing Flow with Stream API**: Flow has subscriptions and backpressure; Stream has pipelines and terminal operations. Choose according to the data model of the problem.

## Conclusion

The Flow API in Java 9 models data streams using **Publisher**, **Subscriber**, **Subscription**, and **Processor**. A Subscriber registers with a Publisher, receives a Subscription, and controls data volume via `request(n)`. The Publisher sends items with `onNext()` and terminates with `onComplete()` or `onError()`.

**SubmissionPublisher** provides a built-in Publisher in the JDK, supporting multiple Subscribers, Executors, and buffering. When implementing applications, design demand/backpressure carefully, handle terminal signals completely, choose an appropriate executor and buffer policy, and distinguish the Flow API from the Stream API.
