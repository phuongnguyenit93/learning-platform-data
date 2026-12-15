# Implementing a Publisher with Per-Subscriber Buffers

`SubmissionPublisher<T>` is an implementation of `Flow.Publisher<T>` provided in Java 9. It emits items asynchronously to Subscribers through an `Executor` and maintains **an independent buffer for each Subscriber**. As a result, each Subscriber can consume data at its own pace within the limits of its buffer.

This design allows producers and consumers to temporarily operate at different speeds. However, if a Subscriber is slow enough that its individual buffer fills up, the Publisher's publishing policy determines whether the producer must wait or drop items for that Subscriber. The two primary options are `submit()` and `offer()`.

## Objectives

- Initialize `SubmissionPublisher` with an Executor and a maximum buffer capacity per Subscriber.
- Understand how individual buffers are created and expanded.
- Distinguish between buffer capacity, demand, and lag.
- Choose `submit()` or `offer()` based on zero-data-loss requirements or bounded publishing time.
- Handle the drop handler, retries, and return values of `offer()`.
- Monitor Subscribers, demand, and lag using the monitoring APIs.
- Manage errors, closing the Publisher, and the Executor lifecycle.
- Verify behavior when one Subscriber is slow while another Subscriber continues processing quickly.

## 1. SubmissionPublisher in the Flow API

`SubmissionPublisher<T>` implements `Flow.Publisher<T>` and `AutoCloseable`. The Publisher accepts non-null items and delivers them asynchronously to current Subscribers in submission order, unless an item is dropped or an error occurs.

~~~text
Producer
   | submit(item) / offer(item)
   v
SubmissionPublisher<T>
   |
   +---- Subscriber A's private buffer ----> Executor ----> onNext(item)
   |
   +---- Subscriber B's private buffer ----> Executor ----> onNext(item)
   |
   +---- Subscriber C's private buffer ----> Executor ----> onNext(item)
~~~

The key distinction is that the Publisher does not use a single shared queue for all Subscribers. Each Subscriber has its own buffer to hold items waiting to be delivered to it.

For example, Subscriber A may process quickly and its buffer is usually empty, while Subscriber B processes slowly and B's buffer is nearly full. The state of the two buffers is managed independently.

## 2. Initializing the Publisher and Configuring Capacity

A Publisher can be created using the default constructor:

~~~java
SubmissionPublisher<String> publisher = new SubmissionPublisher<>();
~~~

The default constructor uses `ForkJoinPool.commonPool()` for asynchronous delivery and `Flow.defaultBufferSize()` as the maximum capacity per Subscriber.

When you need control over resources and buffering, pass an Executor along with the desired capacity:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<String> publisher = new SubmissionPublisher<>(
    executor, 256
);
~~~

This constructor sets the maximum capacity for each Subscriber's buffer. There is a third overload that accepts a `BiConsumer<Subscriber, Throwable>` to handle exceptions thrown when a Subscriber fails in `onNext()`.

~~~java
SubmissionPublisher<String> publisher = new SubmissionPublisher<>(
    executor,
    256,
    (subscriber, error) -> logSubscriberFailure(subscriber, error)
);
~~~

The capacity value must be greater than `0`. `getMaxBufferCapacity()` returns the actual capacity enforced by the implementation. The actual capacity may be rounded up to a power of two or capped by the maximum supported by the implementation.

### 2.1. Buffers Are Created on Demand

The buffer for a Subscriber is created when first needed and may expand incrementally up to the configured maximum capacity. This means configuring a maximum capacity does not necessarily cause the Publisher to allocate the full capacity upfront for every Subscriber upon initialization.

When there are many Subscribers, total memory usage can grow with the number of Subscribers and the amount of data queued in each buffer. If items are large, you must account for actual byte size rather than just item count.

### 2.2. Reading the Actual Capacity

~~~java
int actualCapacity = publisher.getMaxBufferCapacity();
System.out.println("per-subscriber capacity: " + actualCapacity);
~~~

Do not assume that passing `100` to the constructor means `getMaxBufferCapacity()` will necessarily return `100`. Read the actual value if your algorithm needs to know the enforced buffer limit.

## 3. Buffer, Demand, and Lag Are Three Different Concepts

These three concepts are related, but they are not interchangeable:

| Concept | Meaning | Controlled By |
| --- | --- | --- |
| Buffer capacity | Maximum number of items that can wait in a Subscriber's buffer | `SubmissionPublisher` constructor |
| Demand | Number of items a Subscriber has requested but not yet received | `Subscription.request(n)` |
| Lag | Estimated number of items submitted but not yet consumed by the Subscriber | Producer and consumer rates |

`request(n)` does not directly expand the buffer. A Subscriber can request many items, but if it does not consume them fast enough, the buffer can still saturate at its configured limit.

A buffer helps absorb short bursts of data. It does not solve a situation where the producer is consistently faster than the consumer over the long term. When the input rate continuously exceeds the processing rate, the buffer will eventually fill up.

## 4. submit(): Preserving Data by Waiting for the Buffer

`submit(item)` publishes the item to all current Subscribers by invoking `onNext()` asynchronously. If the resources for any Subscription are not yet available, the method blocks uninterruptibly until space becomes available.

~~~java
int estimatedLag = publisher.submit("event-001");
System.out.println("estimated maximum lag: " + estimatedLag);
~~~

`submit()` is the straightforward choice when the producer must not drop items due to a full buffer. In return, the producer may have to wait because of a slow Subscriber.

For example: a Publisher has three Subscribers. A and B process quickly, while C is slow and C's buffer is full. The next call to `submit()` may have to wait for C's resources even though A's and B's buffers still have room.

### 4.1. submit() Can Block the Calling Thread

Do not call `submit()` on an event loop, UI thread, or latency-sensitive thread if Subscribers may be slow. The producer can be held indefinitely while a Subscriber's buffer lacks space.

If the producer must keep making progress, consider `offer()` with an explicit drop/retry policy, or move `submit()` calls to a dedicated producer thread that can afford to wait.

### 4.2. Return Value of submit()

`submit()` returns the estimated maximum lag across current Subscribers: the number of items submitted but not yet consumed. If there are no Subscribers, the result is `0`.

This is an estimate intended for observability. Do not use it as an exact queue size, locking condition, or synchronization signal.

## 5. offer(): Publishing with Potential Drops When Buffers Are Full

`offer(item, onDrop)` attempts to deliver the item to each current Subscriber. If a Subscriber's buffer lacks resources, the item may be dropped for that Subscriber. The handler is invoked so the application can record the drop or decide whether to retry.

~~~java
int status = publisher.offer("event-002", (subscriber, item) -> {
    recordDrop(subscriber, item);
    return false;
});

if (status < 0) {
    System.out.println("number of drops: " + -status);
} else {
    System.out.println("estimated maximum lag: " + status);
}
~~~

### 5.1. Meaning of the offer() Result

`offer()` returns a status integer:

- If negative, its absolute value is the number of failed deliveries due to drops.
- If non-negative, it is the estimated maximum lag among current Subscribers.
- If there are Subscribers and no drops occur, the minimum lag estimate accounts for the item just submitted.
- If there are no Subscribers, the estimate may be `0`.

For example, a result of `-2` indicates two Subscriber deliveries were dropped. Do not interpret `-2` as a generic error code or Publisher exit code.

### 5.2. Drop Handler and Single Retry

The drop handler has type `BiPredicate<Flow.Subscriber<? super T>, ? super T>`. It receives the Subscriber that lacked space and the item being offered.

- Returning `false`: do not retry; the item is dropped for that Subscriber.
- Returning `true`: the Publisher retries sending the item once for that Subscriber.

There is no infinite retry loop. If the single retry still does not succeed, the item may still be dropped.

The handler is invoked while other operations on the same Publisher from other threads may be blocked. Therefore, the handler should be brief, avoid blocking I/O, and avoid complex logic. Typically, it only records metrics/logs, flags the drop, or signals an error according to application policy.

### 5.3. offer() with a Timeout

Timed overload:

~~~java
int status = publisher.offer(
    item,
    100,
    TimeUnit.MILLISECONDS,
    (subscriber, droppedItem) -> {
        recordDrop(subscriber, droppedItem);
        return false;
    }
);
~~~

This overload may wait when a Subscription's resources are unavailable, but only up to the specified timeout or until the calling thread is interrupted. Afterward, the drop handler is called; if the handler returns `true`, the Publisher retries once.

Therefore, timed `offer()` can still block for a bounded duration. If you need an API that does not wait for buffer resources, use the non-timed overload.

### 5.4. An Item May Be Received by One Subscriber and Dropped by Another

Drops happen on a per-Subscriber basis. If A has space while B is full, the Publisher can deliver the item to A and drop it for B. This is an important behavior when designing multi-consumer systems.

The application must decide whether it is acceptable for Subscribers to observe different sets of items. If all consumers must receive the exact same set of events, an arbitrary drop policy cannot be used; you need appropriate durable storage, retry, or consumption acknowledgment mechanisms.

## 6. Per-Subscriber Buffers Do Not Mean Producers Are Unaffected

Per-Subscriber buffers give each Subscriber an independent staging area, yet a slow Subscriber can still affect the producer.

| Publishing Policy | Fast Subscriber | Slow Subscriber, Buffer Full | Producer Behavior |
| --- | --- | --- | --- |
| `submit()` | Can receive items | Needs buffer resources | Producer waits until all necessary deliveries can proceed |
| `offer()` | Can receive items | May be dropped individually | Producer continues per drop/retry policy |
| `offer()` with timeout | Can receive items | Waits up to limit, then drops/retries | Producer waits at most the configured timeout |

This explains why per-Subscriber buffers are not complete isolation. If the application requires that a slow Subscriber never slows down the producer or other consumers, you must choose an appropriate drop policy, split publishers, or introduce a suitable storage/broker layer.

## 7. Monitoring Status and Performance

`SubmissionPublisher` provides several observability APIs:

| API | Meaning |
| --- | --- |
| `getMaxBufferCapacity()` | Actual maximum buffer capacity per Subscriber |
| `getNumberOfSubscribers()` | Current number of Subscribers |
| `hasSubscribers()` | Whether there are any current Subscribers |
| `isSubscribed(subscriber)` | Whether a specific Subscriber is currently subscribed |
| `getSubscribers()` | List of current Subscribers for monitoring/tracking |
| `estimateMaximumLag()` | Estimated maximum number of submitted but unconsumed items |
| `estimateMinimumDemand()` | Estimated minimum unfulfilled demand across Subscribers |
| `isClosed()` | Whether the Publisher is closed and no longer accepts submissions |
| `getClosedException()` | Exception associated with exceptional closure, or `null` if open or closed normally |
| `getExecutor()` | Executor used for asynchronous delivery |

~~~java
System.out.println("subscribers: " + publisher.getNumberOfSubscribers());
System.out.println("max buffer: " + publisher.getMaxBufferCapacity());
System.out.println("maximum lag estimate: " + publisher.estimateMaximumLag());
System.out.println("minimum demand estimate: " + publisher.estimateMinimumDemand());
~~~

### 7.1. These Values Are Estimates

`estimateMaximumLag()` and `estimateMinimumDemand()` are designed for monitoring. Results may be stale or inaccurate at the moment they are read because threads are concurrently publishing and consuming items.

Do not use these values to lock threads, conclude that a buffer definitely has room, or guarantee that a Subscriber has finished processing an item.

### 7.2. getSubscribers() Is for Observation Only

`getSubscribers()` returns the list of current Subscribers for monitoring/tracking. Do not invoke `onNext()`, `onError()`, or other callbacks directly on Subscribers obtained from this list. Let `SubmissionPublisher` manage signal delivery and Subscriptions.

## 8. Managing the Executor and Resources

`SubmissionPublisher` uses an Executor to deliver callbacks to Subscribers. The Executor affects concurrency, latency, and the ability to handle slow Subscribers.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<Event> publisher = new SubmissionPublisher<>(
    executor, Flow.defaultBufferSize()
);
~~~

### 8.1. Choosing an Appropriate Executor

- Use a dedicated pool when you need resource control or want to isolate callbacks from `ForkJoinPool.commonPool()`.
- The thread count should fit the number of Subscribers and the nature of the callbacks.
- Avoid long-blocking `onNext()` callbacks on a pool that is too small; if all workers are occupied, other callbacks may be unable to run.
- Do not create a new Executor per item or per publish call.

### 8.2. Who Shuts Down the Executor?

`SubmissionPublisher.close()` closes the Publisher and emits completion signals; it does not automatically shut down an Executor supplied by the application. If the application created the Executor, the application is responsible for managing the Executor's lifecycle.

Typical sequence:

1. Stop the producer or stop submitting new items.
2. Call `publisher.close()` or `closeExceptionally(error)`.
3. Wait for Subscribers to process the completion signal if the application needs confirmation.
4. Shut down the Executor after the necessary callbacks have completed.

Returning from `close()` does not guarantee that all Subscribers have finished receiving `onComplete()`. If you need to wait, use a `CountDownLatch`, the `CompletableFuture` from `consume()`, or a dedicated acknowledgment mechanism.

## 9. Closing the Publisher and Handling Errors

### 9.1. close()

`close()` signals normal completion, delivers `onComplete()` to current Subscribers, and rejects subsequent publish calls. Already submitted items are processed according to demand before the Subscriber receives the terminal signal.

~~~java
publisher.submit(event);
publisher.close();
~~~

After closing, calling `submit()` or `offer()` throws `IllegalStateException`.

### 9.2. closeExceptionally(error)

`closeExceptionally(error)` closes the Publisher with an error and delivers `onError(error)` to Subscribers. Subscribers that subscribe after the Publisher has closed exceptionally also receive the corresponding error signal.

~~~java
publisher.closeExceptionally(new IllegalStateException("source failed"));
~~~

Do not use `closeExceptionally()` merely to report that a single item was dropped if the Publisher can continue operating. A drop is the outcome of a single publish attempt; terminating the entire Publisher is a separate decision.

### 9.3. Exceptions from Subscribers

If a Subscriber throws an exception in `onNext()`, that Subscriber's Subscription is cancelled. The constructor with an exception handler allows the application to be notified of `onNext()` failures before the Subscription is cancelled.

The constructor handler does not replace the Subscriber's responsibility to handle its own errors. Distinguish between callback errors, Executor errors, and producer errors. If the Executor throws `RejectedExecutionException` while the Publisher attempts to schedule a callback, the publish operation may throw an exception and not every Subscriber may have received that item.

### 9.4. consume() for Simple Subscribers

If you only need to run a `Consumer` for each item without implementing all four callbacks yourself, `consume()` provides a concise option:

~~~java
CompletableFuture<Void> consumed = publisher.consume(item -> process(item));
~~~

The Future completes normally when the Publisher emits `onComplete()`, and exceptionally if the Publisher emits an error or the Consumer throws an exception. This is convenient for simple consumers; if you need fine-grained control over demand, cancellation, or state, implement `Subscriber` directly.

## 10. Complete Example: Two Subscribers at Different Speeds

The following example creates a Publisher with a maximum buffer capacity of `1` per Subscriber. The slow Subscriber receives the first item and pauses inside its callback; the fast Subscriber keeps consuming. The second item fills the slow Subscriber's buffer. When submitting the third item with `offer()`, the drop handler records the drop only for the slow Subscriber; the fast Subscriber still receives the item.

**File:** `SubmissionPublisherBufferDemo.java`

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class SubmissionPublisherBufferDemo {
    static final class SlowSubscriber implements Flow.Subscriber<String> {
        final List<String> received = Collections.synchronizedList(new ArrayList<String>());
        final CountDownLatch subscribed;
        final CountDownLatch firstEntered;
        final CountDownLatch releaseFirst;
        final CountDownLatch done = new CountDownLatch(1);
        volatile Flow.Subscription subscription;
        volatile Throwable failure;
        volatile boolean completed;

        SlowSubscriber(CountDownLatch subscribed, CountDownLatch firstEntered,
                CountDownLatch releaseFirst) {
            this.subscribed = subscribed;
            this.firstEntered = firstEntered;
            this.releaseFirst = releaseFirst;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
            subscribed.countDown();
        }

        @Override
        public void onNext(String item) {
            received.add(item);
            if ("first".equals(item)) {
                firstEntered.countDown();
                try {
                    releaseFirst.await();
                } catch (InterruptedException exception) {
                    Thread.currentThread().interrupt();
                    subscription.cancel();
                    failure = exception;
                    done.countDown();
                    return;
                }
            }
            subscription.request(1);
        }

        @Override
        public void onError(Throwable throwable) {
            failure = throwable;
            done.countDown();
        }

        @Override
        public void onComplete() {
            completed = true;
            done.countDown();
        }
    }

    static final class FastSubscriber implements Flow.Subscriber<String> {
        final List<String> received = Collections.synchronizedList(new ArrayList<String>());
        final CountDownLatch subscribed;
        final CountDownLatch firstTwo = new CountDownLatch(2);
        final CountDownLatch done = new CountDownLatch(1);
        volatile Throwable failure;
        volatile boolean completed;

        FastSubscriber(CountDownLatch subscribed) {
            this.subscribed = subscribed;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            subscription.request(Long.MAX_VALUE);
            subscribed.countDown();
        }

        @Override
        public void onNext(String item) {
            received.add(item);
            if ("first".equals(item) || "second".equals(item)) {
                firstTwo.countDown();
            }
        }

        @Override
        public void onError(Throwable throwable) {
            failure = throwable;
            done.countDown();
        }

        @Override
        public void onComplete() {
            completed = true;
            done.countDown();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(4);
        SubmissionPublisher<String> publisher = new SubmissionPublisher<>(executor, 1);
        CountDownLatch subscribed = new CountDownLatch(2);
        CountDownLatch slowFirstEntered = new CountDownLatch(1);
        CountDownLatch releaseSlow = new CountDownLatch(1);
        SlowSubscriber slow = new SlowSubscriber(subscribed, slowFirstEntered, releaseSlow);
        FastSubscriber fast = new FastSubscriber(subscribed);
        List<String> dropped = new ArrayList<String>();

        try {
            publisher.subscribe(slow);
            publisher.subscribe(fast);
            if (!subscribed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscribers were not registered");
            }

            publisher.submit("first");
            if (!slowFirstEntered.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Slow subscriber did not start");
            }

            publisher.submit("second");
            if (!fast.firstTwo.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Fast subscriber did not receive first two items");
            }

            int offerStatus = publisher.offer("third", (subscriber, item) -> {
                dropped.add((subscriber == slow ? "slow" : "other") + ":" + item);
                return false;
            });
            if (offerStatus >= 0) {
                throw new IllegalStateException("Expected one subscriber buffer to reject the item");
            }

            publisher.close();
            releaseSlow.countDown();
            if (!slow.done.await(5, TimeUnit.SECONDS)
                    || !fast.done.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscribers did not complete");
            }
            if (slow.failure != null || fast.failure != null
                    || !slow.completed || !fast.completed) {
                throw new IllegalStateException("A subscriber did not complete normally");
            }

            System.out.println("buffer capacity: " + publisher.getMaxBufferCapacity());
            System.out.println("offer status: " + offerStatus);
            System.out.println("dropped for: " + dropped);
            System.out.println("slow received: " + slow.received);
            System.out.println("fast received: " + fast.received);
            System.out.println("slow completed: " + slow.completed);
            System.out.println("fast completed: " + fast.completed);
        } finally {
            releaseSlow.countDown();
            publisher.close();
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Compile and run with JDK 9 or later:

~~~text
javac --release 9 SubmissionPublisherBufferDemo.java
java SubmissionPublisherBufferDemo
~~~

Output:

~~~text
buffer capacity: 1
offer status: -1
dropped for: [slow:third]
slow received: [first, second]
fast received: [first, second, third]
slow completed: true
fast completed: true
~~~

### 10.1. Why Was Only the Slow Subscriber Dropped?

1. Both Subscribers register and receive their Subscriptions.
2. The slow Subscriber requests only one item; upon receiving `first`, it pauses inside `onNext()`.
3. The Publisher submits `second`. The slow Subscriber's buffer holds this item because the Subscriber has not yet requested the next item.
4. The fast Subscriber has already consumed `first` and `second`, so its private buffer still has space.
5. `offer("third", handler)` succeeds for the fast Subscriber, but there is no room in the slow Subscriber's buffer.
6. The handler records `slow:third` and returns `false`, so the Publisher does not retry for the slow Subscriber.
7. Once the slow Subscriber is released, it receives `second`; afterward, both Subscribers receive `onComplete()`.

`offer status: -1` indicates one drop. The example demonstrates that the two Subscribers' buffers are independent and shows how a single publish call can succeed for one Subscriber while being dropped for another.

## 11. Choosing Buffer Capacity and Publishing Policy

There is no single optimal capacity for all systems. Consider:

- The number of concurrent Subscribers.
- The producer rate and the average/peak processing rate of each Subscriber.
- The average and maximum size of a single item.
- The burst length the system needs to absorb.
- The tolerance for drops.
- Memory cost and producer wait time.

A larger buffer can absorb longer bursts, but increases memory consumption and delays the point at which slow consumers are detected. A smaller buffer surfaces backpressure earlier, but can cause `submit()` to wait or `offer()` to drop more frequently.

If the producer is continuously faster than the consumer, increasing the buffer only delays saturation. In that case, you need to throttle the producer, increase processing capacity, shard the load, or persist data to durable storage.

| Requirement | Suitable Policy to Consider |
| --- | --- |
| No events may be lost | `submit()` or durable persistence/retry; accept backpressure |
| Producer must not wait long | Non-timed `offer()` with a drop handler and a clear recovery policy |
| Wait for buffer up to a bounded duration | Timed `offer()` |
| Slow consumer must be isolated | Per-Subscriber buffers with a drop policy, separate Publishers, or an appropriate broker |
| Only overload visibility is needed | Lag/demand estimates and metrics; do not use them as synchronization locks |

## 12. Common Pitfalls

| Pitfall | Cause | Resolution |
| --- | --- | --- |
| Thinking all Subscribers share a single buffer | Misunderstanding SubmissionPublisher's model | Each Subscriber has an independent buffer |
| Thinking per-Subscriber buffers prevent slow Subscribers from affecting the producer | `submit()` needs resources for every current Subscriber | Choose `offer()` or a consumer-isolation policy if drops are acceptable |
| Treating constructor capacity as the Publisher's total buffer | Configured capacity applies per Subscriber | Estimate memory by multiplying by Subscriber count and actual buffer size |
| Thinking `request(n)` automatically increases the buffer | Demand and buffer capacity are separate mechanisms | Configure maximum capacity independently of requests |
| Calling `submit()` on an event loop | `submit()` can block indefinitely when a buffer is full | Move the producer to an appropriate thread or use an offer policy |
| Using `offer()` but ignoring negative return values | Some Subscribers may not have received the item | Check the drop count and execute retry/logging/persistence policies |
| Drop handler returning `true` expecting infinite retries | The API retries only once | Design the handler for a single retry and handle any remaining failure |
| Performing blocking I/O inside the drop handler | Publisher operations from other threads may be blocked while the handler runs | Keep the handler brief and offload heavy work to another executor |
| Using lag estimates as exact queue counts | Values may be stale or imprecise | Use only for monitoring |
| Shutting down the Executor immediately after `close()` | Completion callbacks may not have finished running | Wait for completion before shutting down the Executor |
| Assuming `close()` guarantees all Subscribers have completed when it returns | `close()` does not wait for all callbacks to finish | Use a latch or future to confirm |
| Not handling `RejectedExecutionException` | Executor rejects callbacks and not all Subscribers receive the item | Manage the Executor lifecycle and handle publish failures |

## 13. Practical Rules

1. Use the constructor with an Executor and maximum capacity when resource control is required.
2. Remember that capacity is a per-Subscriber limit; inspect the actual value with `getMaxBufferCapacity()`.
3. Treat the buffer as a burst-absorption area, not a solution for a producer that is permanently faster than consumers.
4. Use `submit()` when drops are unacceptable and the producer can tolerate backpressure.
5. Use `offer()` when you need drop control; always check for negative return values and record affected Subscribers.
6. Return `true` from a drop handler only when a single retry has a chance of succeeding; the API does not retry indefinitely.
7. Keep drop handlers short and non-blocking.
8. Use lag/demand estimates for monitoring, not for synchronization or exact capacity decisions.
9. Manage application-created Executors explicitly; wait for required callbacks to finish before shutting down.
10. Test with fast, slow, failing, and unsubscribing Subscribers to verify buffer policies.

## 14. Self-Check

- How many buffers does `SubmissionPublisher` maintain per Subscriber? Each Subscriber has one independent buffer.
- What does `maxBufferCapacity` in the constructor apply to? Each individual Subscriber's buffer.
- Must the actual capacity equal the number passed to the constructor? No; the implementation may round or cap it, so check with `getMaxBufferCapacity()`.
- What does `submit()` do when a Subscriber has no space left in its buffer? It blocks uninterruptibly until the required resources become available.
- What can `offer()` do when a Subscriber's buffer is full? Drop the item for that Subscriber and invoke the drop handler if provided.
- What does returning `true` from the drop handler mean? Retry delivery exactly once.
- What does a negative `offer()` result indicate? The number of dropped deliveries, negated.
- Do per-Subscriber buffers guarantee a slow Subscriber cannot affect the producer? No; `submit()` can still wait because of a slow Subscriber.
- Is `estimateMaximumLag()` the exact number of items across all buffers? No, it is an estimate intended for monitoring.
- Does `close()` guarantee all `onComplete()` callbacks have finished when the method returns? No; use a completion-waiting mechanism if the application needs confirmation.
- Who shuts down the Executor passed to the constructor? The application that owns that Executor.

Key takeaway: **`SubmissionPublisher` maintains an independent buffer per Subscriber; `submit()` applies backpressure by waiting, while `offer()` enables per-Subscriber drop handling.** Choose capacity, Executor, and publishing policy according to producer/consumer rates and the application's data-integrity requirements.