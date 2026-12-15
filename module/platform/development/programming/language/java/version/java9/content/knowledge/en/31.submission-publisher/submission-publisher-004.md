# offer, Timeouts, and Drop Policies in SubmissionPublisher

## 1. Context: Why Is offer Needed?

SubmissionPublisher is the built-in Flow.Publisher implementation available since Java 9. The publisher accepts items from producers, stores them in each Subscriber's private buffer, and delivers callbacks asynchronously via an Executor.

Producers and Subscribers can run at different speeds. If a Subscriber processes slowly, its buffer can fill up. SubmissionPublisher offers three submission methods with distinct policies:

- submit(item): waits until buffer resources become available. This is the simple choice when you do not want to drop items.
- offer(item, onDrop): attempts to send immediately; if the buffer cannot accept the item, invokes the handler and can retry once.
- offer(item, timeout, unit, onDrop): waits for resources for a bounded time; if the timeout expires or the calling thread is interrupted, invokes the handler and can retry once.

offer lets producers control how to react when buffers are full. It is particularly useful for telemetry, frequent state updates, monitoring data, or streams where the application has an explicit data-loss handling policy.

Key reminder: offer controls placing items into the Subscriber's buffer. It does not wait for the Subscriber to finish processing onNext, nor is it a business acknowledgment that the receiver completed its work.

## 2. Independent Buffers per Subscriber

SubmissionPublisher maintains an independent buffer for each Subscriber. A slow Subscriber can fill its own buffer while other Subscribers continue receiving items.

For example:

- Subscriber A processes quickly, so its buffer has space.
- Subscriber B processes slowly and does not request more items, so its buffer fills up.
- The producer calls offer(item, onDrop).
- A may receive the item, while B may experience a drop if there is no room and the handler does not request a successful retry.

Therefore, a single offer call does not necessarily produce the same outcome for all Subscribers. If one Subscriber experiences a drop, the return value is negative even though other Subscribers received the item.

Do not interpret a negative result as meaning the item was not delivered to anyone. If business logic requires all Subscribers to receive the exact same events, you must design appropriate acknowledgment, persistence, and replay mechanisms; offer does not provide an all-or-nothing broadcast transaction.

Buffer capacity is the maximum limit per Subscriber. The implementation may round the requested capacity up to a power of two or cap it at the maximum supported capacity. Treat the buffer parameter as a configuration bound rather than relying on an internal number outside the API contract.

## 3. offer(item, onDrop): Immediate Attempt and Drop Handling

Simple overload:

~~~java
int status = publisher.offer(item, (subscriber, droppedItem) -> {
    recordDrop(subscriber, droppedItem);
    return false;
});
~~~

The method attempts to deliver the item to current Subscribers. If a Subscriber's buffer cannot accept the item due to resource limits, the onDrop handler is called with two arguments:

- subscriber: the Subscriber that did not receive the item on that attempt.
- droppedItem: the item being submitted that was not accepted into that Subscriber's buffer.

The handler returns a boolean:

- false: accept the drop for this Subscriber; do not retry.
- true: ask SubmissionPublisher to retry sending the item once for that Subscriber.

This overload does not wait a period of time for buffer space. It fits when the producer needs fast responsiveness and the application accepts dropping items under the chosen policy.

The handler executes as part of the offer call. Keep the handler concise: record metrics, rate-limited logs, or decide whether to retry. Do not perform slow work inside the handler. While the handler is running, other method calls on the same SubmissionPublisher from other threads are blocked.

## 4. offer with Timeout: Waiting for Buffer Space for a Bounded Time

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

The method waits for resources for Subscriptions that lack buffer space, up to the specified timeout and unit. When time expires or the calling thread is interrupted, the handler is invoked. If the handler returns true, the item is retried once.

Parameters:

| Parameter | Meaning |
|---|---|
| item | Non-null item to deliver |
| timeout | Maximum wait duration |
| unit | Time unit, such as MILLISECONDS or SECONDS |
| onDrop | Handler deciding whether to drop the item or request a single retry |

The timeout here is how long the producer waits for buffer resources. It is not a processing deadline for the Subscriber. An item may be accepted into the buffer within the timeout while the onNext callback runs only afterward.

Timed offer can still block the calling thread for up to the configured duration. Do not call it on a UI thread or responsive event loop if the timeout could cause stalls.

If timeout is 0, the method spends no time waiting for resources; the handler can still be invoked when the item cannot be delivered.

## 5. Distinguishing Timeout from Interrupt in the Drop Handler

Timed offer can also stop waiting when the calling thread is interrupted. The handler can distinguish an interrupt from a timeout by checking the current thread's interrupt status:

~~~java
int status = publisher.offer(
    item,
    1,
    TimeUnit.SECONDS,
    (subscriber, droppedItem) -> {
        if (Thread.currentThread().isInterrupted()) {
            recordInterruptedOffer(subscriber, droppedItem);
            return false;
        }

        recordTimedOutOffer(subscriber, droppedItem);
        return false;
    }
);
~~~

If the thread was interrupted, you should not retry by default. Follow the cancellation policy of the running task, record the cause, and let the calling layer decide whether to continue publishing.

The handler does not receive a dedicated enum indicating timeout vs. interrupt. If you need to distinguish them, inspect the thread's interrupt status at the time the handler runs.

Do not use offer's timeout as a substitute for interruption or cancellation. The timeout bounds buffer waiting; an interrupt expresses a request to stop or cancel the calling thread's work.

## 6. Returning true from the Handler Retries Only Once

Returning true does not mean SubmissionPublisher will keep trying until it succeeds. It requests only a single retry after the handler handles the drop condition.

~~~java
int status = publisher.offer(
    item,
    100,
    TimeUnit.MILLISECONDS,
    (subscriber, droppedItem) -> {
        recordDrop(subscriber, droppedItem);

        if (Thread.currentThread().isInterrupted()) {
            return false;
        }

        return true;
    }
);
~~~

If the retry still finds no room in the buffer, the item can still be dropped. The handler is not called in an infinite loop for the same offer call.

Only return true when there is a reasonable basis that a retry can succeed, such as an external condition having just been resolved. Do not blindly return true for every drop, because it does not turn a full buffer into an unbounded buffer.

The handler may be called for multiple Subscribers within a single offer call if multiple buffers cannot accept the item. Each invocation supplies the corresponding Subscriber and item. Count metrics per drop rather than assuming a single item produces at most one handler callback.

## 7. Meaning of the Return Value

Both offer overloads return an int with two interpretations:

- Negative value: the negated return value is the number of failed deliveries to Subscribers (drop count).
- Non-negative value: estimated maximum lag, i.e., items submitted but not yet consumed, among current Subscribers.

For example:

~~~java
int status = publisher.offer(item, onDrop);

if (status < 0) {
    int droppedCount = -status;
    System.out.println("Dropped for subscribers: " + droppedCount);
} else {
    int estimatedMaxLag = status;
    System.out.println("Estimated maximum lag: " + estimatedMaxLag);
}
~~~

If there are Subscribers, the minimum non-negative lag value is 1 to account for the item just submitted; if there are no Subscribers, it may be 0.

The lag value is only an estimate at the moment of observation, not an exact synchronization metric for ordering or locking resources. Use it for monitoring, dashboards, and trend-based load adjustment; do not use it as confirmation that all Subscribers have finished processing the item.

A negative result also does not mean the entire delivery failed. Some Subscribers may have received the item while others experienced a drop.

## 8. Comparing submit and the Two offer Overloads

| Method | When Buffer Is Full | Can Wait? | Has Drop Handler? |
|---|---|---|---|
| submit(item) | Waits for buffer resources | Yes, blocks uninterruptibly without cancellation by interrupt | No |
| offer(item, onDrop) | Calls handler immediately when unable to deliver | Does not wait for buffer space | Yes |
| offer(item, timeout, unit, onDrop) | Waits up to timeout, then calls handler | Yes, but bounded | Yes |

submit is easy to use when losing items is not allowed, though it blocks the producer without interruptible cancellation while waiting. Avoid calling submit on UI threads, event loops, or multi-request threads if full buffers could stall the system.

Non-timed offer fits when fast response is needed and items may be dropped. Timed offer is the middle ground: wait briefly to reduce drops, then apply a drop or retry policy.

None of the methods inherently guarantee that all Subscribers have finished processing data. submit only waits for buffer resources to submit the item; it does not wait for onNext callbacks to complete.

## 9. Choosing a Drop Policy by Data Kind

No single drop policy fits every application. The decision depends on what the item represents.

### High-Frequency Telemetry and Metrics

If losing a few samples is acceptable, you can use offer and count drops. Keep aggregate metrics for submitted items, drop counts, and lag to identify which Subscriber is falling behind.

Do not log every dropped item under heavy load because logging can add further pressure to the system. Use counters, sampling, or periodic aggregated logs instead.

### Latest State

For data representing current state, older items may matter less than newer ones. The application can store the latest state outside the Publisher and re-emit when possible. offer's handler only decides whether to retry once; it does not provide an API to selectively evict older items from a Subscriber's buffer.

If you need a drop-oldest policy or want to coalesce multiple updates into one, build a separate buffering/coalescing layer in front of the Publisher or use a data structure suited to the domain.

### Business Events That Must Not Be Lost

Events such as payments, order changes, or critical commands should not be silently dropped. Consider:

- Using submit if waiting at the producer is acceptable.
- Persisting events into a durable queue before publishing.
- Retrying at the producer layer with bounds and backoff.
- Tracking business-level processing acknowledgments if you need to know the Subscriber finished.

offer is not a durable storage mechanism and does not replace processing acknowledgments.

## 10. Handlers Must Be Short and Safe

The drop handler runs during offer. While the handler is executing, other method calls on the same SubmissionPublisher from other threads are blocked. Therefore:

- Do not call slow network services or databases.
- Do not wait indefinitely inside the handler.
- Do not call back into publish methods on the same Publisher.
- Do not hold application locks for long or wait on another thread that needs to call the Publisher.
- Do not throw exceptions arbitrarily; exceptions from the handler propagate out of offer.
- Do not assume the handler runs only once per item; multiple Subscribers may be dropped independently.

Example of a concise handler:

~~~java
AtomicLong droppedItems = new AtomicLong();

int status = publisher.offer(
    item,
    50,
    TimeUnit.MILLISECONDS,
    (subscriber, droppedItem) -> {
        droppedItems.incrementAndGet();
        return false;
    }
);
~~~

If complex processing is needed, the handler should record the event into a separate bounded metrics queue and let another worker handle it later.

## 11. Errors and Limits to Handle

Notable cases:

- IllegalStateException: the Publisher is closed and no longer accepts new items.
- NullPointerException: the item or a required argument is null.
- RejectedExecutionException: the Executor rejected the task notifying the Subscriber.
- Exceptions from onDrop: propagated out of the offer call.

If the Executor rejects a task while notifying Subscribers, an exception may be thrown and not every Subscriber may have received the item. Do not assume an offer call is atomic when Executor failures occur.

SubmissionPublisher can be shared across multiple producers. Manage the Executor and Publisher lifecycles explicitly; close the Publisher before terminating the Executor so terminal signals still have a chance to be scheduled.

close() emits onComplete and disallows further publishing. When close() returns, Subscribers have not necessarily finished running onComplete. If the application must wait for Subscribers to finish, use a latch or a separate terminal confirmation mechanism.

## 12. Complete Example: Full Buffer and Timed offer Dropping an Item

The example creates a Subscriber that does not request data. The first item is placed into the buffer; the second item must wait up to 50 ms. When the buffer remains full, the drop handler records the dropped item and returns false.

**File SubmissionOfferDemo.java:**

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class SubmissionOfferDemo {
    private static final class SlowSubscriber
            implements Flow.Subscriber<Integer> {
        private final CountDownLatch subscribed = new CountDownLatch(1);
        private volatile Flow.Subscription subscription;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscribed.countDown();
        }

        @Override
        public void onNext(Integer item) {
            // Do not request more: the buffer will hold unconsumed items.
        }

        @Override
        public void onError(Throwable error) {
            throw new IllegalStateException(error);
        }

        @Override
        public void onComplete() {
        }

        void cancel() {
            subscription.cancel();
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        SubmissionPublisher<Integer> publisher =
                new SubmissionPublisher<>(executor, 1);
        SlowSubscriber subscriber = new SlowSubscriber();
        AtomicInteger dropped = new AtomicInteger();

        try {
            publisher.subscribe(subscriber);

            if (!subscriber.subscribed.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscriber was not subscribed");
            }

            int first = publisher.offer(
                    1,
                    0,
                    TimeUnit.MILLISECONDS,
                    (target, item) -> {
                        dropped.incrementAndGet();
                        return false;
                    });

            int second = publisher.offer(
                    2,
                    50,
                    TimeUnit.MILLISECONDS,
                    (target, item) -> {
                        dropped.incrementAndGet();
                        return false;
                    });

            System.out.println("first offer accepted: " + (first >= 0));
            System.out.println("second offer reported drops: " + (second < 0));
            System.out.println("second offer drop count: " + -second);
            System.out.println("drop handler calls: " + dropped.get());
        } finally {
            subscriber.cancel();
            publisher.close();
            executor.shutdown();

            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Compile with Java 9 API and run on JDK 17 or later:

~~~bash
javac --release 9 -Xlint:all SubmissionOfferDemo.java
java SubmissionOfferDemo
~~~

Output:

~~~text
first offer accepted: true
second offer reported drops: true
second offer drop count: 1
drop handler calls: 1
~~~

The Subscriber does not call request, so the first item stays in the buffer. The second item has no room; the timed offer waits 50 ms and then invokes the handler. The handler returns false, so the second item is dropped for that Subscriber. At the end of the program, the Subscriber cancels to release the subscription before closing the Publisher and Executor.

The example verifies drop policy at the buffer level. In real applications, choose buffer capacity, timeout, and drop policy based on producer speed, Subscriber processing speed, and data criticality.

## 13. Common Pitfalls

- **Treating offer as non-blocking in all overloads:** the timed overload can block the producer until the timeout expires.
- **Treating timeout as Subscriber processing time:** the timeout only waits for buffer resources, not for onNext to complete.
- **Ignoring negative return values:** negative values indicate drop counts; they must be recorded or handled according to policy.
- **Assuming a negative value means no Subscriber received the item:** some Subscribers may receive it while others experience drops.
- **Assuming returning true from the handler retries indefinitely:** SubmissionPublisher retries only once.
- **Returning true for every drop:** creates extra work without solving a full buffer.
- **Blocking for long inside the handler:** other method calls on the Publisher from other threads are blocked while the handler runs.
- **Using offer for events that must not be lost:** offer is not a durable queue; choose submit or proper persistence/retry.
- **Using submit on an event loop:** full buffers can block critical threads and cause stalls.
- **Using lag estimates as synchronization conditions:** lag and demand are only estimates for monitoring.
- **Not handling Executor rejections:** scheduling failures can leave some Subscribers without the item.
- **Assuming close() waits for all Subscribers to finish processing:** close sends the terminal signal without guaranteeing callbacks have finished when the method returns.

## 14. Choosing the API by Goal

| Goal | API |
|---|---|
| Must not drop items and producer can wait | submit(item) |
| Try sending immediately, drop if buffer is full | offer(item, onDrop) |
| Wait on buffer for a bounded duration | offer(item, timeout, unit, onDrop) |
| Record metrics per dropped Subscriber | onDrop BiPredicate |
| Request exactly one retry | Handler returns true |
| Accept dropping the current item | Handler returns false |
| Check number of drops | Negative offer return value |
| Monitor estimated lag | Non-negative offer return value |
| Close Publisher normally | close() |
| Close Publisher with an error | closeExceptionally(error) |

## 15. Key Takeaways

SubmissionPublisher's offer lets you choose how to handle full Subscriber buffers. The non-timed overload attempts immediate delivery; the timed overload waits for resources within the timeout and invokes onDrop upon expiration or thread interruption. The handler receives the Subscriber and item, returning true to retry once or false to drop. A negative return value is the drop count, while a non-negative value is the estimated maximum lag. Because buffers are independent, an item can be delivered to a fast Subscriber while being dropped for a slow Subscriber. Use submit or a durable queue for events that must not be lost; use offer when a clear drop policy is established.

## 16. References

- [SubmissionPublisher – Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/SubmissionPublisher.html)
- [Flow – Java SE 17 API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Flow.html)