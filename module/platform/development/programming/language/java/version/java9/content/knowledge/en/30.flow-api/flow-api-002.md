# Roles of Publisher, Subscriber, Subscription, and Processor

Java 9 introduces the Flow API in `java.util.concurrent.Flow` to build asynchronous data-streaming pipelines using the publish–subscribe model. The four core roles are `Publisher`, `Subscriber`, `Subscription`, and `Processor`. They coordinate to publish data, receive data, control the amount of data requested, and transform data between stages.

The key aspect of Flow is **backpressure**: a Subscriber signals in advance how many items it is ready to receive via `Subscription.request(n)`. The Publisher must respect that demand rather than pushing data infinitely into a slow Subscriber.

## Objectives

- Understand the responsibilities of the four interfaces in `Flow`.
- Grasp the registration sequence and signal lifecycle of a Subscriber.
- Use `Subscription.request()` and `cancel()` to control data flow.
- Explain demand and backpressure.
- Understand Processor as a Subscriber on input and a Publisher on output.
- Use `SubmissionPublisher` to create an asynchronous Publisher in Java 9.
- Recognize how to handle errors, completion, unsubscription, and pipeline resources.

## 1. What Is the Flow API?

`Flow` is a class containing nested interfaces in the `java.util.concurrent` package. The API is designed for asynchronous data transfer between a Publisher and Subscriber, featuring a mechanism where the Subscriber requests data to control the receiving rate.

| Interface | Role |
| --- | --- |
| `Flow.Publisher<T>` | Source emitting items of type `T` to registered Subscribers |
| `Flow.Subscriber<T>` | Receives subscription, items, errors, and completion signals |
| `Flow.Subscription` | Connects a Publisher with a Subscriber; controls demand and cancellation |
| `Flow.Processor<T,R>` | Both a Subscriber receiving `T` and a Publisher emitting `R` |

The Flow API is designed according to the same data-throttling model as Reactive Streams. The JDK interfaces belong to the `java.util.concurrent.Flow` package; if integrating with libraries using `org.reactivestreams` types, compatible adapters are required instead of passing interfaces from different packages directly.

## 2. Publisher: Where Data Is Emitted

`Flow.Publisher<T>` represents a data source that Subscribers can register with. The interface has the primary method:

~~~java
void subscribe(Flow.Subscriber<? super T> subscriber);
~~~

Publisher accepts a Subscriber and establishes a dedicated subscription for that relationship. A Publisher can support multiple Subscribers; each Subscriber has its own Subscription and demand.

Example of a string source:

~~~java
SubmissionPublisher<String> publisher = new SubmissionPublisher<>();
publisher.subscribe(subscriber);
publisher.submit("hello");
publisher.close();
~~~

The snippet uses `SubmissionPublisher`, a built-in implementation in JDK 9. `submit()` emits items to registered Subscribers; `close()` signals that the source is finished and submitted items should be processed before the completion signal.

### 2.1. Publisher Must Respect Demand

Publisher must not send more `onNext()` items than the quantity the Subscriber has requested. If a Subscriber has requested one item, the Publisher may send at most one item for that Subscription until additional demand arrives.

A Publisher may emit the same logical item to multiple Subscribers, but how many items each Subscriber receives depends on its Subscription and the Publisher's policy.

### 2.2. Publisher Must Serialize Signals

For a given Subscriber, the signals `onSubscribe`, `onNext`, `onError`, and `onComplete` must follow the ordering of the Flow contract. Do not emit callbacks concurrently to the same Subscriber in a way that forces the Subscriber to handle two competing signals.

## 3. Subscriber: Where Data Is Received

`Flow.Subscriber<T>` defines four callbacks:

~~~java
public interface Subscriber<T> {
    void onSubscribe(Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}
~~~

### 3.1. onSubscribe

Publisher calls `onSubscribe()` to pass the Subscription to the Subscriber. This is the first signal of a registration. The Subscriber usually stores the Subscription and calls `request(n)` to begin receiving data:

~~~java
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1);
}
~~~

The Subscriber can call `cancel()` immediately inside `onSubscribe()` if it does not want to continue receiving data.

### 3.2. onNext

Publisher calls `onNext(item)` to deliver an item. The number of calls must stay within the limit of requested demand.

~~~java
public void onNext(String item) {
    process(item);
    subscription.request(1);
}
~~~

The example above requests one more item after finishing processing the current item. This is a simple way to express a Subscriber that only wants to process one item at a time.

### 3.3. onError

`onError(throwable)` notifies that the Publisher or pipeline has terminated due to an error. This is a terminal signal: after `onError()`, the Subscriber must not receive further `onNext()` or another terminal signal for the same Subscription.

The Subscriber should log the error, release resources it owns, and finalize its processing state.

### 3.4. onComplete

`onComplete()` notifies that the Publisher has finished emitting data normally. This is also a terminal signal. After `onComplete()`, no new items are sent to that Subscriber.

`onError()` and `onComplete()` are mutually exclusive termination outcomes; a Subscription has only one terminal signal.

## 4. Subscription: Controlling Demand and Cancellation

`Flow.Subscription` links a Subscriber with a Publisher. It has two methods:

~~~java
void request(long n);
void cancel();
~~~

### 4.1. request(n)

`request(n)` notifies that the Subscriber wants to receive up to `n` additional items. Publisher uses demand to regulate the amount of data emitted.

| Call | Meaning |
| --- | --- |
| `request(1)` | Request one additional item |
| `request(10)` | Request up to ten additional items |
| `request(Long.MAX_VALUE)` | Request a very large demand, commonly used as an effectively unbounded mode |

The value `n` must be greater than `0`. If a Subscriber calls `request(n)` with `n <= 0`, the Subscription must report an error according to the Flow contract, typically by emitting `onError(new IllegalArgumentException(...))`.

Demand accumulates across multiple calls to `request()`. Publisher must avoid overflow when adding demand; `Long.MAX_VALUE` is used to represent effectively unbounded demand.

### 4.2. cancel()

`cancel()` notifies that the Subscriber is no longer interested in data from this Subscription. After cancellation, the Publisher should stop emitting data to that Subscriber and release related resources when possible.

Cancellation is a data-flow control request; it does not necessarily halt all ongoing internal work immediately. Subscriber should not rely on an already-running callback being interrupted mid-execution.

### 4.3. Subscription Is Per-Subscriber

If a Publisher has three Subscribers, typically each Subscriber receives a separate Subscription. One Subscriber may request one item, another may request one hundred items, and the third may cancel its subscription. The Publisher needs to manage demand and state for each relationship independently.

## 5. Processor: Receiving and Emitting Data

`Flow.Processor<T,R>` extends both `Flow.Subscriber<T>` and `Flow.Publisher<R>`. A Processor sits between two stages of a pipeline:

~~~text
Publisher<T> -> Processor<T,R> -> Subscriber<R>
~~~

Processor receives input data of type `T`, processes or transforms it, and then emits output data of type `R`.

Common use cases:

- Converting data types.
- Normalizing or sanitizing data.
- Filtering items by condition.
- Splitting or combining data.
- Buffering data or creating a processing boundary between two stages.

For example, a Processor can receive lowercase strings and emit uppercase strings. On input, it receives a `Subscription` from the upstream Publisher. On output, it provides Subscriptions to downstream Subscribers.

### 5.1. Processor Must Manage Both Sides

Because Processor participates in two relationships, it needs to handle:

- `onSubscribe()` from upstream and deciding when to request input data.
- `onNext()` to transform or process items.
- Demand from downstream to avoid producing data faster than it can be consumed.
- `cancel()` and errors to avoid continuing work with no consumer left.
- `onError()` and `onComplete()` to propagate terminal signals downstream.

Simply implementing `Processor` and calling `submit()` does not automatically create a complete backpressure strategy. A production Processor needs to manage demand, buffering, cancellation, and errors at both ends.

## 6. Backpressure: Subscriber Throttles Publisher Rate

Backpressure is the mechanism for the consumer to inform the publisher of its current receiving capacity. Rather than the Publisher emitting unboundedly and forcing the Subscriber to hold every item in memory, the Subscriber actively requests the amount of data it can process.

Example of a Subscriber requesting one item at a time:

~~~java
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1);
}

public void onNext(String item) {
    process(item);
    subscription.request(1);
}
~~~

Workflow:

1. Subscriber receives the Subscription.
2. Subscriber requests one item.
3. Publisher emits one `onNext()`.
4. Subscriber processes the item.
5. Subscriber requests one more item.
6. The process continues until the Publisher emits a terminal signal or the Subscriber cancels.

### 6.1. Batch Requests

A Subscriber can request a batch instead of one item at a time:

~~~java
subscription.request(100);
~~~

Batch requesting can reduce callback dispatch overhead, but the Subscriber must be able to process and store the corresponding volume of data.

### 6.2. Demand Is Not a Buffer

`request(n)` expresses the number of items the Subscriber is ready to receive; it does not directly allocate memory for the Publisher. A Publisher or Processor may need a buffer to hold data waiting for demand. Buffer size and full-buffer behavior are the responsibility of the implementation.

Do not mechanically call `request(Long.MAX_VALUE)` for every pipeline. If the data source is very large or infinite, a slow Subscriber can cause buffers to grow or stall the system depending on the implementation.

## 7. SubmissionPublisher in JDK 9

`SubmissionPublisher<T>` is an implementation of `Flow.Publisher<T>` added in Java 9. It emits data asynchronously to Subscribers using an `Executor` and manages per-Subscriber buffers.

Key operations:

| API | Purpose |
| --- | --- |
| `subscribe(subscriber)` | Register a Subscriber |
| `submit(item)` | Send an item to Subscribers; may block when a Subscriber's buffer is full |
| `offer(item, onDrop)` | Try sending without waiting for buffer space; allows handling dropped items |
| `close()` | Close the Publisher and signal normal completion after submitted items |
| `closeExceptionally(error)` | Close the Publisher with an error |
| `getNumberOfSubscribers()` | Get the current number of Subscribers |
| `estimateMaximumLag()` | Estimate the maximum lag among Subscribers |

`SubmissionPublisher` is useful when you need an asynchronous buffered Publisher without writing all the scheduling and signal-dispatch mechanics yourself.

### 7.1. submit() and offer()

`submit()` is appropriate when dropping items is not allowed. If a Subscriber is slow and its buffer reaches capacity, the call may have to wait until space becomes available.

`offer()` lets the Publisher attempt to send without blocking in the same way; if the item cannot be placed into the buffer, a drop handler policy decides how to handle it. Using `offer()` means the application must explicitly define whether losing items is acceptable.

Do not use `offer()` if the data represents events that must be fully processed without a durable storage or retry mechanism.

### 7.2. Executor and Asynchrony

`SubmissionPublisher` Subscribers are invoked via an executor. A custom executor can be passed when creating the publisher to control resources and concurrency:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<String> publisher = new SubmissionPublisher<>(
    executor, Flow.defaultBufferSize()
);
~~~

Closing the Publisher does not replace shutting down an executor created and owned by the application. Close the publisher, wait for necessary tasks to finish, and then shut down the executor according to the application lifecycle.

## 8. Complete Example: Publisher → Processor → Subscriber

The example creates a three-stage pipeline:

- `SubmissionPublisher<String>` is the source Publisher.
- `UpperCaseProcessor` receives strings, converts them to uppercase, and forwards them.
- `PrintSubscriber` receives each item and requests one more item after each processing step.

**File:** `FlowRolesDemo.java`

~~~java
import java.util.Locale;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowRolesDemo {
    static final class UpperCaseProcessor extends SubmissionPublisher<String>
            implements Flow.Processor<String, String> {
        private Flow.Subscription upstream;

        UpperCaseProcessor(ExecutorService executor) {
            super(executor, Flow.defaultBufferSize());
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            if (upstream != null) {
                subscription.cancel();
                return;
            }
            upstream = subscription;
            upstream.request(1);
        }

        @Override
        public void onNext(String item) {
            submit(item.toUpperCase(Locale.ROOT));
            upstream.request(1);
        }

        @Override
        public void onError(Throwable throwable) {
            closeExceptionally(throwable);
        }

        @Override
        public void onComplete() {
            close();
        }
    }

    static final class PrintSubscriber implements Flow.Subscriber<String> {
        private final CountDownLatch done;
        private Flow.Subscription subscription;

        PrintSubscriber(CountDownLatch done) {
            this.done = done;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            System.out.println("subscriber ready");
            subscription.request(1);
        }

        @Override
        public void onNext(String item) {
            System.out.println("received: " + item);
            subscription.request(1);
        }

        @Override
        public void onError(Throwable throwable) {
            System.out.println("error: " + throwable.getClass().getSimpleName());
            done.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("completed");
            done.countDown();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        SubmissionPublisher<String> source = new SubmissionPublisher<>(
            executor, Flow.defaultBufferSize()
        );
        UpperCaseProcessor processor = new UpperCaseProcessor(executor);
        CountDownLatch done = new CountDownLatch(1);

        try {
            processor.subscribe(new PrintSubscriber(done));
            source.subscribe(processor);
            source.submit("alpha");
            source.submit("beta");
            source.submit("gamma");
            source.close();

            if (!done.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Flow pipeline timed out");
            }
        } finally {
            source.close();
            processor.close();
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Compile and run with JDK 9 or higher:

~~~text
javac --release 9 FlowRolesDemo.java
java FlowRolesDemo
~~~

Output:

~~~text
subscriber ready
received: ALPHA
received: BETA
received: GAMMA
completed
~~~

### 8.1. Processing Flow Explanation

1. `processor.subscribe(new PrintSubscriber(done))` registers the Subscriber at the Processor's output.
2. `source.subscribe(processor)` registers the Processor as a Subscriber of the source Publisher.
3. When the Processor receives `onSubscribe()`, it requests one item from upstream.
4. When the Processor receives `onNext()`, it converts the string to uppercase and sends it via `SubmissionPublisher.submit()`.
5. The Processor requests one more item upstream after submitting the current item.
6. The Subscriber receives `onSubscribe()` and requests one item. After each `onNext()`, it requests one more item.
7. When the source closes, the Processor receives `onComplete()` and closes its output Publisher. The Subscriber receives `onComplete()`.

The example uses a four-thread executor and `CountDownLatch` to wait for the completion signal. In real systems, choose executor, buffer, and error policies according to actual workload.

### 8.2. Limitations of the Illustrative Processor

The Processor in the example uses `SubmissionPublisher` to manage the downstream buffer and requests upstream one item at a time. `submit()` may block when the downstream buffer is full. This is an educational example illustrating the four roles and demand; a production Processor needs clear design for buffer limits, propagating cancellation upstream, handling transformation exceptions, and policies when subscribers are slow or disappear.

## 9. Signal Rules and Lifecycle

A Subscriber must adhere to the following signal sequence:

~~~text
onSubscribe(subscription)
        |
        v
   request(n) <------------------+
        |                        |
        v                        |
     onNext(item) ---------------+
        |
        +---- onNext(item) ...
        |
        +---- onComplete()
        |
        +---- onError(error)
~~~

Important rules:

- `onSubscribe()` must be called before the remaining callbacks of the registration.
- Publisher only sends items within the limit of demand.
- `onError()` or `onComplete()` ends the Subscription's signal stream.
- After a terminal signal, no more `onNext()` may be sent.
- `request(n)` with `n <= 0` is an invalid request and must lead to error handling per the Flow contract.
- `cancel()` signals that the Subscriber no longer wants to receive more items.
- Signals to the same Subscriber must be serialized; do not require the Subscriber to handle concurrent callbacks.

## 10. Common Pitfalls

| Pitfall | Cause | Remedy |
| --- | --- | --- |
| Publisher emits more items than demand | Not managing the request counter | Track demand and only emit within the requested limit |
| Subscriber forgets to call request | No demand so Publisher has no permission to emit next items | Call `request()` in `onSubscribe()` or after processing an item |
| Calling `request(0)` or negative number | Invalid demand | Only request positive numbers; handle `onError()` |
| Calling `request(Long.MAX_VALUE)` for unbounded sources | Subscriber may receive data faster than processing capacity | Request in appropriately sized batches or one item at a time |
| Processor ignores downstream demand | Can generate data faster than consumption rate | Combine demand, bounded buffers, and upstream requests |
| Not propagating errors downstream | Pipeline may hang forever or lose error root cause | Forward `onError()` and close output publisher exceptionally |
| Not propagating completion | Subscriber does not know pipeline has finished | Call `close()` or emit `onComplete()` per contract |
| Ignoring cancel | Continuing work even though no subscriber needs data | Cancel upstream, stop producing, and release resources |
| Using submit() with very slow subscriber without understanding buffers | `submit` can block when buffer is full | Choose suitable buffer, executor, and backpressure policy |
| Using offer() but ignoring dropped items | Data may be silently lost | Define drop handler, retry, or durable storage |
| Shutting down executor too early | Asynchronous callbacks have not yet executed | Close publisher and await completion before shutting down executor |

## 11. Best Practices

1. Use `Publisher` for the data emission source and `Subscriber` for the consumer.
2. Treat `Subscription` as the control contract between exactly one Publisher and Subscriber.
3. Request demand explicitly with `request(n)`; only use unbounded demand when truly appropriate.
4. Always handle `onError()` and `onComplete()` as terminal signals.
5. Call `cancel()` when the Subscriber no longer needs data.
6. When writing a `Processor`, manage both upstream and downstream demand, buffers, and cancellation.
7. Use `SubmissionPublisher` when you need a built-in asynchronous Publisher implementation in the JDK.
8. Choose `submit()` when you must not drop data and accept backpressure; choose `offer()` only when there is a clear drop policy.
9. Use an executor with a managed lifecycle; do not shut down the executor before callbacks complete.
10. Test success flows, error flows, subscription cancellation, and slow Subscribers.

## 12. Self-Check

- What is `Publisher<T>` responsible for? Emitting items to registered Subscribers.
- What callbacks does `Subscriber<T>` have? `onSubscribe`, `onNext`, `onError`, and `onComplete`.
- What is `Subscription` used for? Requesting additional data with `request(n)` or canceling with `cancel()`.
- Why does a Subscriber need to call `request()`? To signal demand and let the Publisher know how much data it is ready to receive.
- Is `request(0)` valid? No; demand must be a positive number.
- How does `Processor<T,R>` differ from a regular Subscriber? It both receives `T` as a Subscriber and emits `R` as a Publisher.
- What problem does backpressure solve? Throttling the publishing rate to match consumption capacity, limiting receiver overload.
- Can `SubmissionPublisher.submit()` block? Yes, when a slow Subscriber's buffer is full.
- What does `SubmissionPublisher.close()` signal? The source has finished and Subscribers will receive a completion signal after submitted data.
- Does `cancel()` mean immediately halting every running callback? No; it is a request to stop receiving more data and release related work as feasible.

Key takeaway: **Publisher emits data, Subscriber receives data, Subscription controls demand/cancellation, and Processor receives then forwards processed data.** Backpressure is a shared responsibility of the pipeline; every stage needs to respect demand and manage the signal lifecycle.
