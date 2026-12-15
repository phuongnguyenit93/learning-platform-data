# Observing Estimated Lag and Demand with SubmissionPublisher

## 1. What Monitoring Metrics Does SubmissionPublisher Provide?

`SubmissionPublisher<T>` is an implementation of `Flow.Publisher<T>`, introduced in Java 9. The publisher delivers items asynchronously to subscribers via an `Executor`. Each subscriber has its own buffer, because producers and consumers can process data at different speeds.

When operating a publisher, you often need to know:

- How many subscribers are currently registered?
- How many items have been submitted but not yet consumed by the slowest subscriber?
- How much demand have subscribers requested that the producer has not yet satisfied?

Java 9 provides two estimation methods intended for observation:

- `estimateMaximumLag()`: estimates the largest number of items published but not yet consumed across current subscribers.
- `estimateMinimumDemand()`: estimates the smallest demand requested by subscribers via `request(n)` that the producer has not yet fulfilled, across current subscribers.

These two values complement each other: lag looks at data waiting to be consumed; demand looks at how many items subscribers still allow the publisher to deliver.

## 2. estimateMaximumLag: Observing Queued Data

Signature:

```java
public int estimateMaximumLag()
```

The method returns an estimate of the largest number of items produced/submitted but not yet consumed across all current subscribers.

For example, if there are three subscribers with estimated backlogs of 2, 0, and 7 items respectively, maximum lag reflects the largest level of about 7 items, not the total backlog of 9 items.

How to read the metric:

- Low and steady values usually indicate consumers are keeping up with the producer.
- Steadily rising values may signal one or more slow consumers, an under-provisioned executor, or a producer rate exceeding consumption rate.
- High but decreasing values can indicate consumers are draining accumulated backlog.
- A value of 0 does not prove the entire system has zero latency; it is only an estimated backlog snapshot as defined by the API at read time.

`estimateMaximumLag()` measures item counts, not time. A backlog of 20 items might be processed in a few milliseconds or several seconds depending on work size and consumer speed. Therefore, never call this value latency measured in time.

## 3. estimateMinimumDemand: Observing Remaining Demand

Signature:

```java
public long estimateMinimumDemand()
```

The method returns an estimate of the smallest number of items that subscribers have requested via `Flow.Subscription.request(n)` but the publisher has not yet submitted to satisfy that demand.

This is the minimum across subscribers, not the sum of demand across all subscribers:

- If subscriber A has 8 remaining demand and subscriber B has 3 remaining demand, minimum demand reflects about 3.
- If one subscriber has no remaining demand, minimum demand may be 0 even if other subscribers still have demand.
- If there are no subscribers, the method returns 0.

Example with one subscriber:

```java
subscription.request(5);
long demand = publisher.estimateMinimumDemand();
```

Right after the request is recorded and before the producer submits items, the demand estimate may be 5. As the producer submits items to satisfy part of the demand, the value can decrease. Because this is a concurrent estimate, do not require a snapshot to match the exact arithmetic your application just performed.

Minimum demand is useful for detecting subscribers that stop requesting items or whose remaining demand is running low. It is not processing throughput, not the count of free buffer slots, and not the count of successfully processed items.

## 4. Distinguishing Lag, Demand, Buffer, and Latency

| Metric | Meaning | Unit |
|---|---|---|
| `estimateMaximumLag()` | Estimated maximum backlog among subscribers | Items |
| `estimateMinimumDemand()` | Minimum remaining unfulfilled demand | Items |
| `getNumberOfSubscribers()` | Current number of subscribers | Subscribers |
| `getMaxBufferCapacity()` | Maximum buffer capacity per subscriber | Items |
| Self-measured queue wait time | Time from publish until subscriber receives item | Time |
| Self-measured processing time | Time subscriber spends processing one item | Time |

Each subscriber has its own buffer. Therefore, a single slow subscriber can raise maximum lag and put pressure on publishing operations even while remaining subscribers keep up quickly.

Do not infer latency solely from buffer capacity or demand. Buffer is a storage limit; demand is the item count a subscriber permits receiving; lag is the amount of unconsumed data. These three concepts are related, not interchangeable.

## 5. Other Subscriber Monitoring Methods

In addition to the two estimation metrics, `SubmissionPublisher` provides helpful methods:

- `hasSubscribers()`: checks whether the publisher currently has any subscribers.
- `getNumberOfSubscribers()`: gets the current subscriber count.
- `getSubscribers()`: gets a list of current subscribers for monitoring and tracking.
- `isSubscribed(subscriber)`: checks whether a specific subscriber is still subscribed.
- `getMaxBufferCapacity()`: gets the maximum buffer capacity per subscriber.
- `isClosed()` and `getClosedException()`: observe the publisher's closed state.

The list returned by `getSubscribers()` is strictly for monitoring and tracking. Do not invoke `Flow.Subscriber` methods on elements obtained from that list. Requesting demand or cancelling a subscription must go through the `Flow.Subscription` the subscriber received in `onSubscribe`.

These methods provide a snapshot of state at call time. Subscribers may subscribe or cancel while the program is observing, so handle counts changing between two reads.

## 6. Lag Is Not Latency: Measuring Delivery Time Yourself

`SubmissionPublisher` does not provide a method returning latency in milliseconds or nanoseconds. If you need to measure the time from publishing until a subscriber receives an item, attach a timestamp to the data.

Use `System.nanoTime()` to measure elapsed time within the same JVM:

```java
final class TimedItem<T> {
    final T value;
    final long publishedAtNanos;

    TimedItem(T value, long publishedAtNanos) {
        this.value = value;
        this.publishedAtNanos = publishedAtNanos;
    }
}

// Producer side:
publisher.submit(new TimedItem<>(value, System.nanoTime()));

// Inside Flow.Subscriber.onNext:
long queueDelayNanos =
        System.nanoTime() - item.publishedAtNanos;
```

You can also measure processing time:

```java
long startedAt = System.nanoTime();
process(item.value);
long processingNanos = System.nanoTime() - startedAt;
```

The two metrics mean different things:

- Queue delay: elapsed time from when the producer stamped the item until the subscriber begins receiving/processing it.
- Processing time: time the subscriber spends executing the item's processing logic.

If you need to assess service quality, collect histograms or p50/p95/p99 percentiles rather than looking only at averages. For items traversing multiple stages, you can attach timestamps at each stage to separate wait time from processing time.

`System.nanoTime()` is for measuring elapsed duration, not wall-clock time. Do not store it as an absolute timestamp for comparisons across machines or across JVM restarts.

## 7. Using Metrics to Detect Producer-Consumer Imbalance

You can combine the two estimates to interpret system health:

| Maximum Lag | Minimum Demand | Possible Interpretation |
|---|---|---|
| Low | High | Subscribers still have demand and backlog is small; publisher may be emitting faster than consumption pace without much accumulation yet |
| High, rising steadily | Low or 0 | At least one subscriber may be slow or not requesting more items |
| High | High | Demand remains, yet producer has created many unconsumed items; check processing speed and work size |
| Low | Low or 0 | Subscribers may be finishing requested items and have not requested more yet; not necessarily an error |
| Fluctuating wildly | Fluctuating wildly | Unstable load or scheduling; observe over time windows |

These are signals for investigation, not definitive conclusions. Sample at an appropriate interval, store with timestamps, and correlate with publish rate, processed item counts, processing duration, and drop counts.

A single snapshot is rarely enough to conclude a consumer is slow. Trends over time are more valuable: lag rising across multiple consecutive intervals deserves more attention than a brief spike.

## 8. Relationship to submit, offer, and Backpressure

`SubmissionPublisher` supports two primary publishing policies:

### submit(item)

`submit(item)` delivers the item to current subscribers and can block uninterruptibly when a subscriber's buffer lacks resources. The method returns the estimated maximum lag after publishing. If there are subscribers, the result includes the newly submitted item and is at least 1; if there are no subscribers, the result is 0.

```java
int lag = publisher.submit(item);
```

### offer(item, onDrop)

`offer` attempts to publish without waiting indefinitely when buffers saturate. If delivery cannot proceed for some subscribers, the drop handler is called; the handler can request a single retry.

Return value meaning:

- Negative: number of dropped deliveries expressed as a negative integer.
- Non-negative: estimated maximum lag.

The timed overload lets you wait for resources for a bounded duration before invoking the drop handler. Choose the policy based on data requirements:

- Data must not be lost: consider `submit` and accept backpressure/blocking.
- Data can be skipped or superseded: consider `offer` with a drop handler and track drop counts.
- Need bounded wait time: use the timed `offer` overload and clearly define timeout behavior.

Do not use `estimateMaximumLag()` to implement a check like "if lag is low then submit, if lag is high then stop." The estimate can become stale immediately after being read; other producers or subscribers can alter state before the action runs. Use `submit`/`offer` policies and Flow demand directly to regulate data flow.

## 9. Runnable Java Example: Observing Demand and Lag Under Control

The example uses a subscriber that intentionally pauses inside `onNext`. The producer submits just one item so backlog can be observed while the callback has not yet completed. Latches make the timing of reading metrics deterministic instead of depending on consumers running too quickly.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class SubmissionPublisherMetricsDemo {
    private static final class PausingSubscriber
            implements Flow.Subscriber<Integer> {
        private final CountDownLatch subscribed = new CountDownLatch(1);
        private final CountDownLatch itemReceived = new CountDownLatch(1);
        private final CountDownLatch releaseItem = new CountDownLatch(1);
        private final CountDownLatch completed = new CountDownLatch(1);
        private volatile Flow.Subscription subscription;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscribed.countDown();
        }

        @Override
        public void onNext(Integer item) {
            itemReceived.countDown();
            try {
                if (!releaseItem.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "test did not release subscriber");
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }
        }

        @Override
        public void onError(Throwable error) {
            completed.countDown();
        }

        @Override
        public void onComplete() {
            completed.countDown();
        }

        void awaitSubscribed() throws InterruptedException {
            if (!subscribed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("subscriber was not subscribed");
            }
        }

        void request(long count) {
            subscription.request(count);
        }

        void awaitItemReceived() throws InterruptedException {
            if (!itemReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("item was not delivered");
            }
        }

        void releaseItem() {
            releaseItem.countDown();
        }

        void awaitCompleted() throws InterruptedException {
            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("publisher did not complete");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        SubmissionPublisher<Integer> publisher =
                new SubmissionPublisher<>(executor, 8);
        PausingSubscriber subscriber = new PausingSubscriber();

        try {
            publisher.subscribe(subscriber);
            subscriber.awaitSubscribed();
            System.out.println("subscriber count = "
                    + publisher.getNumberOfSubscribers());
            System.out.println("minimum demand before request = "
                    + publisher.estimateMinimumDemand());

            subscriber.request(3);
            System.out.println("minimum demand after request = "
                    + publisher.estimateMinimumDemand());

            int submitLag = publisher.submit(42);
            subscriber.awaitItemReceived();
            System.out.println("submit lag estimate = " + submitLag);
            System.out.println("maximum lag while onNext is blocked = "
                    + publisher.estimateMaximumLag());
            System.out.println("minimum demand while onNext is blocked = "
                    + publisher.estimateMinimumDemand());

            subscriber.releaseItem();
            publisher.close();
            subscriber.awaitCompleted();
        } finally {
            subscriber.releaseItem();
            publisher.close();
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("executor did not terminate");
            }
        }
    }
}
```

Save the source code in `SubmissionPublisherMetricsDemo.java`, compile and run with Java 9 or later:

```bash
javac --release 9 -Xlint:all SubmissionPublisherMetricsDemo.java
java SubmissionPublisherMetricsDemo
```

Output:

```text
subscriber count = 1
minimum demand before request = 0
minimum demand after request = 3
submit lag estimate = 1
maximum lag while onNext is blocked = 1
minimum demand while onNext is blocked = 2
```

The subscriber starts with demand equal to 0. After requesting 3 items, minimum demand is estimated at 3. The producer submits one item and the subscriber enters `onNext`, where the callback is held by the latch. At that moment, one item has not yet been consumed, so maximum lag is 1; remaining demand is estimated at 2.

The example deliberately holds the callback to observe state. In real applications, do not block `onNext` with latches; keep callbacks short, process data appropriately, or offload work to a bounded dedicated executor.

## 10. Limitations to Keep in Mind When Reading Metrics

- **Estimates only:** lag and demand may reflect stale state or not be strictly exact because publisher and subscribers operate concurrently.
- **Monitoring only:** do not use them as locks, synchronization conditions, or guarantees that the next publish call will succeed.
- **Aggregate metrics:** maximum lag is the highest level across subscribers; minimum demand is the lowest level across subscribers. They do not reveal the full individual state of each subscriber.
- **Not time:** lag is measured in items; measuring latency requires timestamps or separate metrics.
- **Independent buffers:** each subscriber has its own buffer; a single slow subscriber can create pressure even while other subscribers keep up.
- **Executor affects delivery:** a thread pool that is too small, congested, or rejecting tasks can delay item delivery to subscribers or cause notification failures.
- **Do not call subscriber methods from getSubscribers():** the returned list is strictly for monitoring/tracking; demand and cancellation go through the subscription.

## 11. Operations Checklist

1. Are subscriber counts and publisher open/closed state being tracked?
2. Is maximum lag rising continuously across multiple samples?
3. Does minimum demand frequently drop to 0 on a publisher with active subscribers?
4. Are queue delay and processing time measured separately with timestamps?
5. Are backlog, buffer capacity, and demand clearly distinguished?
6. Is the publishing policy blocking via `submit` or controlled dropping via `offer`?
7. Are dropped item counts and executor/subscriber errors being recorded?
8. Are estimated metrics avoided for synchronization decisions or correctness guarantees?

`estimateMaximumLag()` and `estimateMinimumDemand()` are useful observability indicators for reactive streams. Use their trends to detect producer-consumer imbalances, and combine them with timestamps and per-subscriber metrics to measure actual latency and decide how to handle backpressure.

## 12. References

- [SubmissionPublisher — Java SE 9 API](https://cr.openjdk.org/~jjg/java-javafx-jdk-docs.OLD/api/java/util/concurrent/SubmissionPublisher.html)
- [SubmissionPublisher — Current Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/SubmissionPublisher.html)
- [Flow — Java SE API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Flow.html)