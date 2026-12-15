# submit, When It Blocks, and the Impact of Slow Receivers

`SubmissionPublisher<T>` is a `Flow.Publisher<T>` implementation introduced in Java 9. It accepts items from a producer, temporarily stores them in each subscriber's private buffer, and delivers `onNext` asynchronously via an Executor.

The `submit(item)` method enforces a data-retention policy: it waits until there are sufficient buffer resources to deliver the item to current subscribers. Consequently, when a subscriber consumes slowly and its buffer fills up, the thread calling `submit` can block. A single slow subscriber can throttle the producer even when other subscribers are processing smoothly.

This article focuses on when `submit` blocks, how buffers and demand interact, the impact of slow subscribers, when to use `offer` to bound wait time or allow drops, and how to test that behavior.

## 1. How Does SubmissionPublisher Deliver Data?

A `SubmissionPublisher<T>` coordinates three components:

- **Producer:** calls `submit(item)` or `offer(item, ...)` to send items.
- **SubmissionPublisher:** manages the subscriber list, per-subscriber buffers, and the Executor used for delivery.
- **Subscriber:** receives `onNext(item)` according to demand granted via `Flow.Subscription.request(n)`.

High-level processing flow:

~~~text
Producer
   |
   | submit(item)
   v
SubmissionPublisher
   |
   +---- Subscriber A's buffer ----> Executor ----> onNext(item)
   |
   +---- Subscriber B's buffer ----> Executor ----> onNext(item)
   |
   +---- Subscriber C's buffer ----> Executor ----> onNext(item)
~~~

Calling `submit` does not mean the `onNext` callback runs immediately on the producer's thread. SubmissionPublisher dispatches callbacks asynchronously through the configured Executor.

Each subscriber has an independent buffer. The buffer absorbs temporary differences between emission rate and consumption rate. Demand governs how many items the publisher is allowed to deliver; the buffer stores items waiting to be delivered or consumed.

## 2. Under What Circumstances Does submit(item) Block?

Signature:

~~~java
int submit(T item);
~~~

`submit` delivers the item to each current subscriber. If a subscription's buffer no longer has resources to accept the item, the method waits until space becomes available. The API specifies this as *uninterruptible* waiting; the method has no timeout parameter or drop policy.

Three cases can be distinguished:

1. **Buffers have space:** the item is placed into the respective buffers, callbacks are scheduled asynchronously, and `submit` typically returns quickly.
2. **A buffer is full:** `submit` must wait for resources for that subscription. The producer blocks until the subscriber consumes items, cancels the subscription, or another condition makes resources available.
3. **No current subscribers:** no subscriber buffer needs to receive the item; `submit` returns 0, and the item is not stored for replay to subscribers that register later.

As long as resources for any current subscription are unavailable, the submit call may have to wait. If a subscriber remains subscribed without requesting or consuming items, its buffer can fill up and cause the producer to wait indefinitely. `submit` does not automatically evict slow subscribers, nor does it drop items to proceed.

## 3. Why Does a Slow Subscriber Affect the Producer?

Suppose a publisher has two subscribers:

- Subscriber A processes quickly and frequently requests more items.
- Subscriber B processes slowly, or temporarily stops requesting more items.

Each subscriber has its own buffer. Initially, the producer can still push items into both buffers. Subscriber A can receive and process its items while B still holds pending items.

Once B's buffer is full, the next `submit` call needs space for B. The producer blocks on that call, so it cannot continue sending new items to A via subsequent submissions. This is how a slow subscriber applies backpressure upstream to the emission source.

~~~text
Producer ---- submit(1) ----> A: buffer / fast processing
                   \--------> B: buffer / slow processing

Producer ---- submit(2) ----> A: keeps receiving
                   \--------> B: buffer full

Producer ---- submit(3) ----> WAITING for space in B
                              |
                              +-- A may have finished processing,
                                  yet the producer is still waiting
~~~

A slow subscriber does not necessarily slow down the fast subscriber's callback directly. The primary effect is that it can block the producer, slowing down the entire emission source so the fast subscriber stops receiving new items that the producer cannot yet submit.

If a producer has multiple threads submitting concurrently, several threads can end up blocked on `submit` calls at the same time. This reduces the number of threads available for other work and can create cascading delays across the application.

## 4. Buffers, Demand, and Consumption Rate

Buffers and demand address two related but distinct concerns:

- **Demand:** the subscriber indicates how many more items it is ready to receive via `request(n)`.
- **Buffer:** where SubmissionPublisher temporarily stores items waiting to be delivered to the subscriber.

Example where a subscriber requests only one item:

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1);
}
~~~

After receiving one item, if the subscriber does not request more, the publisher cannot continue delivering subsequent items to that subscriber. Subsequent items sent by the producer may sit in the buffer until the subscriber requests more.

If the producer keeps sending faster than the subscriber consumes, the buffer fills up. When the buffer reaches its limit, `submit` waits for resources. Therefore, increasing the buffer only helps absorb short bursts; it does not solve a sustained rate mismatch. If the producer's average rate consistently exceeds consumption capacity, the buffer will still fill up eventually.

### Choosing Buffer Capacity

You can configure the Executor and maximum capacity per subscriber:

~~~java
ExecutorService deliveryExecutor = Executors.newFixedThreadPool(2);

SubmissionPublisher<Event> publisher =
    new SubmissionPublisher<>(deliveryExecutor, 256);
~~~

The capacity parameter is the maximum limit for each subscriber's buffer. The implemented capacity may be rounded up to a power of two or capped according to the implementation's limits. `getMaxBufferCapacity()` returns the actual enforced capacity.

When choosing capacity, consider:

- Producer rate and actual consumption rate.
- Average size of an item.
- Burst length the application needs to absorb.
- Current and expected subscriber counts.
- Memory available for all buffers combined.
- Desired behavior when buffers fill: wait, controlled drop, or throttling at the producer layer.

Increasing capacity can reduce how often the producer waits during bursts, at the cost of higher potential memory usage and items waiting longer.

## 5. What Value Does submit Return?

`submit(item)` returns an integer representing the estimated maximum lag across current subscribers after submitting the item:

~~~java
int estimatedLag = publisher.submit(event);
System.out.println("estimated lag=" + estimatedLag);
~~~

Lag is the number of items submitted but not yet consumed by a subscriber. The return value is:

- At least 1 if there are subscribers, because it includes the item just submitted.
- Equal to 0 if there are no subscribers.
- An estimate, which can change immediately as subscribers continue receiving items.

Do not interpret the return value as the number of blocked subscribers, the blocking duration, or the number of dropped items. `submit` does not drop items under normal policy; if resources are unavailable, it waits.

You can observe further with:

~~~java
int lag = publisher.estimateMaximumLag();
long demand = publisher.estimateMinimumDemand();
~~~

These two methods also return estimates for monitoring. They can become stale right after being read and are not synchronization tools. Do not use them to conclude that a subsequent `submit` call is guaranteed not to block.

## 6. When to Use offer Instead of submit?

If the producer cannot wait indefinitely, SubmissionPublisher provides `offer` overloads. They allow you to apply a policy when a subscriber's buffer cannot accept more items.

### Non-waiting offer

~~~java
int result = publisher.offer(event, (subscriber, droppedItem) -> {
    System.err.println("Dropped event: " + droppedItem);
    return false;
});
~~~

This overload attempts to deliver the item to subscribers. If a subscriber lacks resources, the item may be dropped for that subscriber. The `onDrop` handler, if provided, receives the subscriber and the dropped item:

- Returning `true`: requests a single retry.
- Returning `false`: accepts the drop for that subscriber.

The return value takes two forms:

- Non-negative: estimated maximum lag.
- Negative: a negated count representing the number of failed/dropped deliveries.

An item may be received by one subscriber while being dropped for another. Therefore, subscribers can observe different sequences of items when a drop policy is used.

### offer with a Finite Timeout

~~~java
int result = publisher.offer(
    event,
    100,
    TimeUnit.MILLISECONDS,
    (subscriber, droppedItem) -> {
        logDrop(subscriber, droppedItem);
        return false;
    }
);
~~~

This overload waits for resources up to the specified timeout. When the timeout expires or the sending thread is interrupted, the handler is invoked if provided; if the handler returns true, the publisher retries once.

This is the choice when an application wants to wait for a bounded duration and then apply a drop policy. A negative return value indicates drops occurred; a non-negative value is the estimated maximum lag.

The handler is called while other SubmissionPublisher method calls from other threads are blocked. Therefore, the handler should be brief, avoid long blocking, and avoid operations that depend on the publisher.

### Choosing a Policy

| Requirement | Appropriate API |
|---|---|
| Must not lose items; producer can wait | `submit(item)` |
| Producer must not wait; items may be dropped | `offer(item, onDrop)` |
| Wait at most a bounded duration, then handle drops | `offer(item, timeout, unit, onDrop)` |
| Mandatory complete data such as orders or financial events | Choose `submit` or durable storage; do not drop arbitrarily |
| Newer updates supersede older ones such as display state | Consider `offer` with an appropriate drop policy |

Do not choose `offer` merely to avoid seeing the producer block if losing data would corrupt business state. Clearly define which items can be dropped, what handles drops, and whether items must be saved for later retry.

## 7. Avoiding Blocking the Wrong Thread

Because `submit` can block, avoid calling it arbitrarily on:

- HTTP request-handling threads that must respond quickly.
- Event loops or UI threads.
- Application task-coordination threads.
- The sole thread in an Executor responsible for running `onNext` callbacks that drain the buffer.

The last case is especially prone to deadlock: if a subscriber callback calls `submit`, and `submit` must wait for the buffer to be drained by another callback queued on that same single-thread Executor, the executor has no thread left to run the draining callback.

A safer organization separates the producer from the callback delivery executor:

~~~java
ExecutorService deliveryExecutor = Executors.newFixedThreadPool(2);
ExecutorService producerExecutor = Executors.newSingleThreadExecutor();

SubmissionPublisher<Event> publisher =
    new SubmissionPublisher<>(deliveryExecutor, 128);

producerExecutor.submit(() -> publisher.submit(nextEvent));
~~~

The producer can block on its own executor while the delivery executor continues running subscriber callbacks. Close the publisher and shut down the executors according to the application lifecycle.

No single thread pool size fits every case. Size executors based on subscriber count, callback weight, emission sources, and expected blocking.

## 8. Monitoring Slow Subscribers

SubmissionPublisher provides several monitoring APIs:

| API | Meaning |
|---|---|
| `getNumberOfSubscribers()` | Current number of subscribers |
| `getSubscribers()` | Subscriber list for observation |
| `isSubscribed(subscriber)` | Check whether a subscriber is subscribed |
| `estimateMaximumLag()` | Estimated maximum lag |
| `estimateMinimumDemand()` | Estimated minimum demand |
| `getMaxBufferCapacity()` | Maximum capacity per subscriber |
| `hasSubscribers()` | Whether there are current subscribers |

You can record lag over time to spot slowly consuming subscribers. However, the API does not provide an exact per-subscriber metric via `estimateMaximumLag()`; it is an aggregate estimate.

If you need to diagnose a specific subscriber, the application can measure processing time inside `onNext`, item counts received, request counts, and subscription state directly. Do not invoke callback methods directly on subscribers retrieved from `getSubscribers()`; that list is for monitoring.

A slow subscriber can be addressed in several ways:

1. Optimize the `onNext` callback or offload heavy work to an appropriate executor.
2. Tune request batching so the subscriber maintains sufficient demand while processing.
3. Increase the buffer if the issue is only short bursts and memory allows.
4. Split data streams or publishers so a slow subscriber does not block producers for other critical streams.
5. Use `offer` if business rules permit drops and a clear handling policy is in place.
6. Cancel the subscriber if it no longer needs the data.

Increasing the buffer does not cure a permanently slow subscriber. You must fix consumption speed, isolate load, or choose an appropriate data policy.

## 9. Closing the Publisher and Handling Errors

`close()` stops accepting new items and delivers the `onComplete()` signal to current subscribers. Signal delivery is asynchronous: when `close()` returns, there is no guarantee that all subscribers have finished their `onComplete()` callbacks. If you need to know when subscribers have finished, wait for that signal using a latch or a dedicated completion mechanism.

`closeExceptionally(error)` terminates the stream with an `onError(error)` signal.

~~~java
publisher.submit(finalEvent);
publisher.close();
~~~

After closing, new calls to `submit` or `offer` throw `IllegalStateException`. Submitted items cannot be null; if null, the API throws `NullPointerException`.

SubmissionPublisher uses an Executor to schedule callbacks. If the Executor rejects a task with `RejectedExecutionException` or throws another RuntimeException/Error during asynchronous notification, the exception is propagated and there is no guarantee every subscriber received that item.

Therefore, the executor must remain active for as long as the publisher emits items. On application shutdown, close the publisher, wait for subscribers to report completion, and only then shut down the delivery executor.

## 10. Runnable Java Example: Full Buffer Causing submit to Block

The example creates a subscriber that intentionally processes slowly. The subscriber initially requests one item and holds the first item's callback with a CountDownLatch. The buffer has a maximum capacity of 1:

1. Submit item 1; the subscriber starts processing and pauses in its callback.
2. Submit item 2; this item occupies the single slot in the buffer.
3. Submit item 3 on another producer thread. The `submit` call must wait because the buffer is full.
4. Release the latch so the subscriber proceeds. Once the subscriber requests and consumes item 2, the buffer has space and submitting item 3 completes.

~~~java
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.Future;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class SubmissionPublisherSubmitExample {
    private static final class SlowSubscriber
            implements Flow.Subscriber<Integer> {
        private final CountDownLatch firstStarted = new CountDownLatch(1);
        private final CountDownLatch releaseFirst = new CountDownLatch(1);
        private final CountDownLatch completed = new CountDownLatch(1);
        private final Queue<Integer> received = new ConcurrentLinkedQueue<>();
        private Flow.Subscription subscription;
        private Throwable error;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Integer item) {
            received.add(item);
            if (item == 1) {
                firstStarted.countDown();
                try {
                    releaseFirst.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    subscription.cancel();
                    return;
                }
            }
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            this.error = error;
            completed.countDown();
        }

        @Override
        public void onComplete() {
            completed.countDown();
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService deliveryExecutor =
            Executors.newSingleThreadExecutor();
        ExecutorService producerExecutor =
            Executors.newSingleThreadExecutor();
        SlowSubscriber subscriber = new SlowSubscriber();
        SubmissionPublisher<Integer> publisher =
            new SubmissionPublisher<>(deliveryExecutor, 1);

        try {
            publisher.subscribe(subscriber);
            publisher.submit(1);

            if (!subscriber.firstStarted.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("First item was not delivered");
            }

            publisher.submit(2);

            CountDownLatch thirdAttemptStarted = new CountDownLatch(1);
            Future<Integer> thirdSubmission = producerExecutor.submit(() -> {
                thirdAttemptStarted.countDown();
                return publisher.submit(3);
            });

            if (!thirdAttemptStarted.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Producer did not start");
            }

            boolean blocked;
            try {
                thirdSubmission.get(200, TimeUnit.MILLISECONDS);
                blocked = false;
            } catch (TimeoutException expected) {
                blocked = true;
            }

            if (!blocked) {
                throw new IllegalStateException("Third submission did not block");
            }

            subscriber.releaseFirst.countDown();
            thirdSubmission.get(5, TimeUnit.SECONDS);
            publisher.close();

            if (!subscriber.completed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscriber did not complete");
            }
            if (subscriber.error != null) {
                throw new IllegalStateException("Subscriber failed",
                    subscriber.error);
            }

            System.out.println(
                "third submit blocked while buffer full=true");
            System.out.println("received=" + subscriber.received);
            System.out.println("publisher closed=" + publisher.isClosed());
        } finally {
            subscriber.releaseFirst.countDown();
            publisher.close();
            producerExecutor.shutdownNow();
            deliveryExecutor.shutdown();
            producerExecutor.awaitTermination(5, TimeUnit.SECONDS);
            deliveryExecutor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

Save in `SubmissionPublisherSubmitExample.java`, compile and run with Java 9 or later:

~~~shell
javac --release 9 -Xlint:all SubmissionPublisherSubmitExample.java
java SubmissionPublisherSubmitExample
~~~

Exact stdout output:

~~~text
third submit blocked while buffer full=true
received=[1, 2, 3]
publisher closed=true
~~~

Explanation:

- The subscriber requests one item. The `onNext(1)` callback starts and waits on the latch, so the callback delivery executor cannot yet process the next item.
- `submit(2)` places the second item into the buffer of capacity 1.
- The producer thread calls `submit(3)`. Because the subscriber's buffer is full, the call cannot finish within 200 ms, and the Future throws TimeoutException for the main thread's wait. The `submit` call itself remains waiting on the producer thread.
- Main releases the latch. The subscriber finishes item 1, requests more, and receives item 2. Once the buffer has space, the producer delivers item 3.
- The publisher is closed after item 3 has been submitted. The subscriber receives all three items and then `onComplete` is called.

The 200 ms timeout in the example is only used to observe that the producer has not finished; it does not cancel the `submit(3)` call. The latch is released to unblock the subscriber and let the producer continue.

## 11. Common Pitfalls

- **Assuming submit never blocks because callbacks run asynchronously:** callbacks are asynchronous, yet the producer can still block when a subscriber's buffer fills up.
- **Assuming only the slow subscriber is affected:** a slow subscriber makes the producer wait; new submissions for other subscribers are also delayed.
- **Increasing the buffer to fix a long-term rate mismatch:** a larger buffer only delays filling up if the producer is consistently faster than the consumer.
- **Calling submit on an event loop or request thread:** when buffers are full, critical threads can be stalled for a long time.
- **Sharing a single-thread executor for blocking producers and callback delivery:** the producer can occupy the thread needed for the subscriber to drain the buffer.
- **Treating the submit return value as the count of slow subscribers:** it is an estimated maximum lag, not a list or count of subscribers.
- **Using estimateMaximumLag to guarantee submit won't block:** monitoring values can be stale as soon as they are read.
- **Using offer while ignoring negative return values:** negative values represent failed/dropped delivery counts; the application must handle dropped data.
- **Assuming all subscribers receive the same items when offer drops:** an item can be received by one subscriber and dropped for another.
- **Shutting down the Executor before the publisher:** callbacks may be rejected while SubmissionPublisher still needs to deliver items.
- **Assuming close() returning means all subscribers have finished:** close signals completion without waiting for all callbacks to finish.
- **Forgetting to close the publisher:** subscribers may never receive `onComplete` and associated resources are not released according to lifecycle.

## 12. Official References

- [SubmissionPublisher — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/SubmissionPublisher.html): contract for `submit`, `offer`, per-subscriber buffers, lag/demand, and publisher lifecycle.
- [Flow — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Flow.html): `Publisher`, `Subscriber`, `Subscription`, and demand rules.
- [JEP 266: More Concurrency Updates](https://openjdk.org/jeps/266): introduces the Flow API and SubmissionPublisher in Java 9.