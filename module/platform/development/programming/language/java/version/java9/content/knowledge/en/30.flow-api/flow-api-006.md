# Positive Request Rule and Demand Accumulation in Java Flow

The Java Flow API models asynchronous data streams in the Reactive Streams style. A Subscriber does not receive data arbitrarily at the Publisher's pace; it controls how many items it is ready to receive through `Flow.Subscription.request(long n)`. The core rule is that **each request must have a positive count and multiple requests accumulate into unfulfilled demand**.

Understanding demand properly avoids two common errors: requesting too little and stalling pipeline progress, or requesting too much and forcing the publisher to produce/buffer data beyond the subscriber's processing capacity. This article focuses on the current contract of `java.util.concurrent.Flow` in Java 9+, how to manage demand, and how to test using `SubmissionPublisher`.

## 1. Three Components Related to Demand

The Flow API resides in the `java.util.concurrent` package and has four main interfaces:

- `Flow.Publisher<T>`: emits items to registered subscribers.
- `Flow.Subscriber<T>`: receives subscription, items, errors, or completion signals.
- `Flow.Subscription`: links a subscriber with a publisher; provides `request(n)` and `cancel()`.
- `Flow.Processor<T,R>`: both a subscriber to an upstream publisher and a publisher to downstream.

Each time a subscriber registers, the publisher calls `onSubscribe(subscription)` to grant a separate subscription. The subscriber uses that subscription to control its own demand. If there are three subscribers, each has independent demand; subscriber A's requests do not add to subscriber B's demand.

A subscription has two control operations:

~~~java
subscription.request(n);
subscription.cancel();
~~~

`request(n)` notifies that the subscriber wants to receive up to n additional items. `cancel()` requests termination of the subscription. There is no method to "retract n previously requested items"; once a request signal has been issued, the subscriber cannot reduce that demand by sending a negative number or requesting 0.

## 2. Request Must Be a Positive Number

Per the Flow/Reactive Streams contract, `request(long n)` is valid only when `n > 0`.

~~~java
subscription.request(1);   // valid
subscription.request(32);  // valid
subscription.request(0);   // invalid
subscription.request(-1);  // invalid
~~~

If a subscriber calls `request` with a non-positive n, the publisher must report an error via `onError(new IllegalArgumentException(...))` and terminate the subscription according to Reactive Streams rules. Do not use `request(0)` as a "pause" command, and do not use negative numbers to decrement demand.

To temporarily stop requesting more data, the subscriber simply refrains from calling `request` further. Previously sent demand remains valid and the publisher can still emit items within that remaining demand. To stop receiving data altogether, call `cancel()`.

### Why Isn't request(0) a Pause?

Suppose a subscriber has called `request(10)` but has only received 4 items. There are 6 unfulfilled units of demand remaining. Calling `request(0)` does not erase those 6 units; it is an invalid request and must be reported as an error. If you only want small batches, choose an appropriate count upfront and only grant more demand after finishing a batch.

## 3. Multiple Requests Accumulate

Demand is the number of items currently still allowed to be emitted. Each positive request increases unfulfilled demand; a new request does not overwrite old requests.

For example, suppose the subscriber calls:

~~~java
subscription.request(2);
subscription.request(3);
~~~

If the publisher has not emitted any items between the two calls, total demand is 5. The publisher can emit up to five `onNext` calls under this demand, unless the publisher completes or errors earlier.

The rule can be described with a demand variable:

~~~text
outstandingDemand = outstandingDemand + n
outstandingDemand = outstandingDemand - 1  // after each onNext
~~~

Example progression:

| Event | Remaining Demand |
| --- | ---: |
| Initial | 0 |
| request(2) | 2 |
| request(3) | 5 |
| Publisher emits 1st onNext | 4 |
| Publisher emits 2nd onNext | 3 |
| Publisher emits 3rd onNext | 2 |
| Publisher emits 4th onNext | 1 |
| Publisher emits 5th onNext | 0 |

If the publisher emits 2 items after `request(2)`, demand returns to 0. When the subscriber calls `request(3)`, demand rises to 3 and three more items can be received.

**Key point:** `request(n)` is the amount *added to* demand, not the total number of items the subscriber wants to receive since the start of the subscription.

## 4. onNext Consumes Demand; Terminal Signals Do Not

Each time the publisher calls `onNext(item)`, it consumes one unit of demand. The publisher must not emit more items than current total demand.

`onComplete()` and `onError(error)` are terminal signals, not data items, and do not consume demand. Therefore, a publisher can signal completion or error even when the subscriber has not requested any items.

If the publisher finishes its source before exhausting demand, the remaining demand does not create extra items. For example, subscriber calls `request(100)`, while the source has only 3 items; the publisher emits 3 `onNext` calls and then `onComplete`.

Demand only caps the number of `onNext` calls emitted. It does not force the publisher to emit n items, nor guarantee items will be emitted synchronously inside the `request` call.

## 5. Long.MAX_VALUE Signifies Unbounded Demand

Flow uses `long` for the `request` parameter. `Long.MAX_VALUE` can be used to indicate unbounded demand:

~~~java
subscription.request(Long.MAX_VALUE);
~~~

When demand reaches `Long.MAX_VALUE`, the publisher may treat demand as unbounded and skip decrementing the counter after each `onNext`. The subscriber can still cancel to stop receiving data.

Using unbounded demand is suitable only when the subscriber can genuinely process the emission rate or the publisher has suitable limits/buffering. If a subscriber requests `Long.MAX_VALUE` while the publisher keeps producing data faster than processing capacity, backpressure at the subscription boundary is effectively disabled.

Do not use `Long.MAX_VALUE` merely to "avoid calling request repeatedly." For large, infinite, or variable-rate sources, grant demand in batches matching real consumption capacity.

## 6. Avoiding Overflow When Accumulating Demand

A custom publisher must accumulate requests safely. Regular `long` addition can overflow:

~~~java
long demand = currentDemand + n;
~~~

If the sum exceeds `Long.MAX_VALUE`, addition can wrap around to a negative number. Negative demand breaks emission rules and can cause the publisher to stall or emit incorrectly.

The safe way to add is saturating at `Long.MAX_VALUE`:

~~~java
static long addCap(long current, long n) {
    if (n >= Long.MAX_VALUE - current) {
        return Long.MAX_VALUE;
    }
    return current + n;
}
~~~

This function assumes `current` is non-negative and `n` is positive. If current demand is `Long.MAX_VALUE`, the result stays `Long.MAX_VALUE`. If the sum equals exactly `Long.MAX_VALUE`, the result is also `Long.MAX_VALUE`.

If multiple threads can call `request` concurrently, the update must be atomic or protected by an appropriate synchronization mechanism. Being correct in a single thread is insufficient for a multithreaded publisher.

An update pattern with `AtomicLong`:

~~~java
private final AtomicLong requested = new AtomicLong();

void addDemand(long n) {
    if (n <= 0) {
        throw new IllegalArgumentException("n must be positive");
    }

    requested.getAndUpdate(current ->
            current >= Long.MAX_VALUE - n
                    ? Long.MAX_VALUE
                    : current + n);
}
~~~

This snippet demonstrates atomic demand addition. A complete publisher also has to coordinate demand updates with data queues, cancellation, terminal signals, and callback serialization. Do not use the code snippet above alone as a complete Publisher implementation.

## 7. Batched Requests and Replenishment

A subscriber can choose among the following strategies:

### Requesting One Item at a Time

~~~java
@Override
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1);
}

@Override
public void onNext(Item item) {
    process(item);
    subscription.request(1);
}
~~~

This tightly bounds the number of outstanding items. However, every item generates a `request` call; for pipelines with high dispatch overhead, per-item requests can reduce throughput.

### Requesting a Batch

~~~java
subscription.request(32);
~~~

Subscriber permits up to 32 outstanding items. After finishing the group, the subscriber requests another batch. This reduces `request` calls but can increase the amount of data awaiting processing.

### Threshold-Based Replenishment

A subscriber can request a new batch when remaining demand drops below a threshold. For example, if a buffer holds 100 items, the subscriber initially requests 100; once 75 items are processed, it requests 75 more to maintain a steady volume of pending data.

When choosing batch size, consider:

- Memory budget available for pending items.
- Average processing time and variance per item.
- Latency acceptable to the application.
- Overhead of `request` calls and signal forwarding.
- Whether the publisher has a buffer or the data source can pause.

Do not request a batch larger than what the subscriber can safely hold or process.

## 8. Backpressure and Buffer Limits

Backpressure is the mechanism for the consumer to propagate reception capacity back toward the producer. In Flow, `request` is the subscriber's demand signal.

However, `request` does not automatically guarantee the entire system uses little memory. A publisher might receive data from an external source and buffer it before the subscriber requests. If the upstream source cannot pause, the publisher needs a full-buffer policy: block the producer, reject, drop items per policy, or signal an error depending on the API contract.

`SubmissionPublisher` is a standard `Flow.Publisher` implementation with per-subscriber buffers and asynchronous processing support. It allows configuring an executor and limiting buffer capacity:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);
SubmissionPublisher<String> publisher =
        new SubmissionPublisher<>(executor, 64);
~~~

Buffer capacity is not demand. Capacity limits how many items can be buffered; `request` controls how many items the subscriber is permitted to receive. The two concepts are related but do not substitute for one another.

With `SubmissionPublisher.submit(item)`, the producer can block when a subscriber is slow and its buffer is full. `offer(...)` provides a way to attempt sending with a handling policy when unable to buffer immediately, depending on the overload and chosen handler. Read the specific API contract rather than assuming all Publishers share the same buffer policy.

## 9. Cancellation and Remaining Demand

`cancel()` asks the publisher to stop sending data for that subscription:

~~~java
subscription.cancel();
~~~

Cancellation is a terminal operation, not reducing demand to a smaller value. Once canceled, the subscriber cannot resume by calling `request` again; if processing must continue, a new subscription must be established per the publisher's contract.

Cancellation must be idempotent: calling it multiple times must not produce harmful repeated cancellations. Because signals may be processed concurrently, the subscriber must tolerate the possibility that a callback had already begun before cancellation was observed. The publisher must transition toward stopping signal emission for a canceled subscription.

Do not use `cancel` to mean "I finished this batch but still want to receive more." In that case, keep the subscription and only request the next batch when ready.

## 10. Signal Serialization and Concurrent Requests

A publisher can receive requests from multiple threads. Demand updates must be race-safe, and the publisher must obey signal ordering for each subscriber.

The callbacks `onSubscribe`, `onNext`, `onError`, and `onComplete` must be called under Flow's serialization contract. A publisher must not invoke concurrent overlapping `onNext` calls for the same subscriber. This allows the subscriber to update internal state sequentially inside callbacks, though it does not mean the entire application or other subscribers run on a single thread.

Subscriber can call `request` directly inside `onSubscribe` or `onNext`. This is the standard pattern for initial demand and replenishment. The publisher must handle reentrant requests without emitting nested callbacks in a way that violates signal serialization.

If implementing a custom publisher, design a drain loop or equivalent coordination mechanism to merge concurrent requests, emit data per demand, handle cancellation, and send a terminal signal only once. Avoid invoking subscriber callbacks from multiple threads without serialization.

## 11. Complete Example: Two Requests Accumulating to Five

The example below uses `SubmissionPublisher` and a subscriber that requests 2 items, then requests 3 more before the publisher sends data. The subscriber receives a total of 5 items. The program uses latches to ensure both requests have been sent before the producer submits items.

Create file `PositiveDemandDemo.java`:

~~~java
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.Flow;

public class PositiveDemandDemo {
    private static final class RecordingSubscriber
            implements Flow.Subscriber<Integer> {
        private final CountDownLatch subscribed = new CountDownLatch(1);
        private final CountDownLatch completed = new CountDownLatch(1);
        private final List<Integer> received = new CopyOnWriteArrayList<>();
        private final AtomicReference<Throwable> failure = new AtomicReference<>();

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            System.out.println("request(2)");
            subscription.request(2);

            System.out.println("request(3)");
            subscription.request(3);

            subscribed.countDown();
        }

        @Override
        public void onNext(Integer item) {
            received.add(item);
            System.out.println("onNext: " + item);
        }

        @Override
        public void onError(Throwable throwable) {
            failure.set(throwable);
            completed.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("onComplete");
            completed.countDown();
        }

        void awaitSubscription() throws InterruptedException {
            if (!subscribed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("onSubscribe timed out");
            }
        }

        void awaitCompletion() throws InterruptedException {
            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("publisher completion timed out");
            }

            Throwable error = failure.get();
            if (error != null) {
                throw new IllegalStateException("subscriber failed", error);
            }

            if (!received.equals(List.of(1, 2, 3, 4, 5))) {
                throw new AssertionError("Unexpected items: " + received);
            }

            System.out.println("received=" + received.size());
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        SubmissionPublisher<Integer> publisher =
                new SubmissionPublisher<>(executor, 8);
        RecordingSubscriber subscriber = new RecordingSubscriber();

        try {
            publisher.subscribe(subscriber);
            subscriber.awaitSubscription();

            for (int item = 1; item <= 5; item++) {
                publisher.submit(item);
            }
            publisher.close();

            subscriber.awaitCompletion();
        } finally {
            publisher.close();
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
~~~

Compile and run with JDK 17 or higher:

~~~bash
javac --release 17 -Xlint:all PositiveDemandDemo.java
java PositiveDemandDemo
~~~

Exact stdout result:

~~~text
request(2)
request(3)
onNext: 1
onNext: 2
onNext: 3
onNext: 4
onNext: 5
onComplete
received=5
~~~

The two `request` calls happen before the producer submits items. Initial demand is 0, becomes 2 after `request(2)`, and becomes 5 after `request(3)`. Publisher emits five items per demand and then signals completion. If the subscriber had only called `request(2)`, the publisher would only be permitted to emit at most two `onNext` calls until the next request.

The example uses `SubmissionPublisher` to test the contract at the API level. It is not a custom publisher implementation; demand addition, queue draining, saturation, and serialization are handled by the library implementation.

## 12. Common Pitfalls

- **Treating a new request as a replacement value:** requests are added to unfulfilled demand, not overwritten.
- **Calling request(0) to pause:** n must be positive; simply stop requesting more, or cancel if ending.
- **Calling request(-1) to reduce demand:** negative counts are invalid and lead to `onError` per the contract.
- **Forgetting that demand is consumed:** each `onNext` decrements one unit of outstanding demand.
- **Assuming onComplete requires demand:** terminal signals do not consume demand.
- **Requesting Long.MAX_VALUE carelessly:** this amounts to unbounded demand and can remove subscriber backpressure.
- **Adding longs directly:** overflow can turn demand negative; use saturating addition.
- **Using a non-atomic demand variable:** concurrent requests from multiple threads can lose updates.
- **Requesting per item in high-throughput workloads:** can increase overhead; consider batching or threshold replenishment.
- **Confusing buffer capacity with demand:** buffers limit pending data; requests limit how many `onNext` calls can be emitted.
- **Using cancel to end a batch:** cancel ends the subscription; request more when ready if continuing.
- **Assuming request guarantees synchronous emission:** publisher may process asynchronously; do not block waiting for `onNext` inside `request`.
- **Publisher emitting concurrent callbacks:** must serialize signals per subscriber and handle reentrant requests safely.

## 13. Design and Testing Checklist

1. Subscriber only calls `request` with positive n.
2. Demand accumulates across multiple `request` calls.
3. Each `onNext` consumes exactly one unit of demand.
4. `onComplete`/`onError` are not counted as data items.
5. `Long.MAX_VALUE` is handled as unbounded demand.
6. Demand addition does not overflow; results saturate at `Long.MAX_VALUE`.
7. Concurrent requests do not lose updates.
8. Publisher does not emit beyond demand and serializes callbacks.
9. Cancellation is idempotent and stops data emission per the contract.
10. Batch size fits the subscriber's memory, latency, and throughput.
11. Buffer policy is considered separately from demand.
12. Tests verify actually received item counts do not exceed total granted demand.

The positive request and demand accumulation rules form the foundation of backpressure in Flow. Each valid request adds to outstanding demand; each `onNext` consumes one unit; `Long.MAX_VALUE` signifies unbounded demand; non-positive requests are errors. Custom publishers must add demand safely, handle contention, and serialize signals. Subscribers should pick batch sizes matching real processing capacity to balance throughput, latency, and memory.
