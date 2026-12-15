# Choosing an Executor and Buffer Capacity for `SubmissionPublisher`

`SubmissionPublisher<T>` is an implementation of `Flow.Publisher<T>` introduced in Java 9. The publisher delivers items asynchronously to `Flow.Subscriber` instances according to the Flow API demand mechanism. When configuring the publisher, two critical decisions are the executor that runs subscriber callbacks and the buffer capacity allocated per subscriber.

The executor determines which threads run callbacks and the level of isolation between subscribers. The buffer determines how many items the publisher can hold while waiting for a subscriber to consume them. These two configurations are related, but they represent different limits: increasing the buffer does not make the executor process faster, and adding more workers does not fix a subscriber that consistently requests data slower than the publishing rate.

## 1. How Does `SubmissionPublisher` Organize Delivery?

The publisher accepts items via `submit()` or `offer()` and distributes them asynchronously to current subscribers. Each subscriber has its own buffer. A subscriber only receives items once it has requested demand through `Flow.Subscription.request(n)`.

The data flow can be visualized as follows:

```text
Producer
   | submit(item) / offer(item)
   v
SubmissionPublisher
   |                         |
   v                         v
Subscriber A's buffer     Subscriber B's buffer
   |                         |
   v                         v
Executor runs callbacks   Executor runs callbacks
   |                         |
   v                         v
onNext(item)              onNext(item)
```

The buffer is a staging area for items accepted by the publisher that the subscriber has not yet consumed. Demand is not buffer capacity: demand indicates how many items the subscriber is ready to receive; the buffer limits how many items can wait to be delivered to that subscriber.

A subscriber can request one item at a time, a finite batch, or virtually unlimited items using `request(Long.MAX_VALUE)`. If the subscriber does not request more items, newly submitted items remain in the buffer until the buffer fills up.

## 2. Choosing an Executor

The constructor lets you specify an executor:

```java
SubmissionPublisher<T> publisher =
        new SubmissionPublisher<>(executor, maxBufferCapacity);
```

The executor runs tasks that deliver signals to subscribers, such as `onNext`, `onError`, and `onComplete`. Because callbacks can run asynchronously, the producer should not assume `submit()` will invoke `onNext()` immediately on the submitting thread.

The default constructor uses `ForkJoinPool.commonPool()` and the default buffer capacity from `Flow.defaultBufferSize()`. This is a convenient choice for short, non-blocking callbacks under moderate load. When callbacks perform blocking I/O, long-running work, or require isolation from other JVM work, consider passing a dedicated executor.

### Executor for Short, CPU-Bound Callbacks

For callbacks that perform small transformations, fast computations, or in-memory state updates, a pool with a bounded number of workers is usually easy to control. You can start with a worker count close to the number of available CPUs and then measure throughput and latency under realistic load.

Do not increase thread counts simply because you see buffers growing. If the work is primarily CPU-bound, too many workers can increase context switching and resource contention.

### Executor for Callbacks with Blocking I/O

If `onNext()` reads files, calls network services, or waits on a database, the processing thread can be held while waiting on I/O. Using a dedicated executor isolates those callbacks from the common pool or compute pools.

Never let a callback block waiting on another task that requires the same executor. For example, if all workers are running `onNext()` and call `Future.get()` to wait for tasks submitted to that same pool, the awaited tasks may have no workers left to run. This is a form of thread starvation.

Keep callbacks short whenever possible. If further processing is needed on another executor, design a bounded handoff and still control demand; do not request more items right after merely placing work onto another queue if the goal is for backpressure to reflect actual processing time.

### The Executor Must Be Able to Accept Tasks

A dedicated executor should have explicit policies for worker count, queue, and rejection. An unbounded queue can grow forever when the submission rate exceeds delivery capacity. A queue that is too small can reject tasks during bursts.

`SubmissionPublisher` maintains its own per-subscriber buffers, whereas a `ThreadPoolExecutor`'s queue is the executor's task queue. Do not add these two numbers together into a combined capacity or treat them as interchangeable. If the executor becomes saturated and rejects delivery tasks, signal delivery to subscribers may fail to complete as expected; test the rejection behavior of your actual configuration.

Avoid blindly picking `CallerRunsPolicy`. That policy can cause the thread calling `submit()` to execute the rejected task, unexpectedly forcing the producer to run subscriber callbacks and block on subscriber work. Choose a rejection policy based on latency requirements, calling threads, and how the application handles overload.

## 3. Choosing Buffer Capacity

The `maxBufferCapacity` constructor parameter is the maximum buffer capacity **per subscriber**. It is not a shared total capacity for the entire publisher.

```java
SubmissionPublisher<Integer> publisher =
        new SubmissionPublisher<>(executor, 3);

System.out.println(publisher.getMaxBufferCapacity());
```

The requested capacity is rounded up to the nearest power of two. Therefore, requesting `3` results in an actual capacity of `4`; use `getMaxBufferCapacity()` to inspect the value the publisher uses. Capacity must be positive.

A larger buffer absorbs bursts better and reduces how often the producer must wait or drop items. In return, each subscriber may retain references to more unconsumed items, increasing memory usage and potentially keeping objects alive longer. A large buffer can also mask a slow subscriber for a while, allowing latency to accumulate before the issue becomes visible.

A smaller buffer limits memory usage and surfaces pressure from slow subscribers earlier. The producer may have to wait more frequently when using `submit()`, or handle drops when using `offer()`.

### Estimating Memory

With `S` subscribers, actual capacity `C`, and average reference/item size `M`, the amount of data held across buffers can be roughly estimated as `S × C × M`, plus overhead for the buffers, subscribers, and executor. This is only an estimate: the publisher holds references to objects and does not necessarily create independent copies of each item per subscriber.

For example, a capacity of 256 with 100 subscribers can hold up to roughly 25,600 queued item slots across all buffers, excluding overhead and the executor's queue. If items contain large objects or retain large object graphs, the memory impact can be much higher than just the reference size.

## 4. Demand, Slow Subscribers, and Backpressure

A subscriber controls its receive rate through its subscription:

```java
subscription.request(1);
```

In this example, the subscriber requests only one more item after processing the current one. This keeps demand closely aligned with actual processing capacity. Calling `request(Long.MAX_VALUE)` signals that the subscriber is ready to receive every item the publisher can deliver; that does not mean callbacks actually run infinitely fast or that buffering is unnecessary.

Because each subscriber has its own buffer, consumption rates can vary across subscribers. A slow subscriber will fill its own buffer first. With multiple subscribers, you must decide whether the publisher should wait for the slow subscriber or accept dropping items for that subscriber.

Backpressure is only effective if the producer respects overload signals. If the producer keeps generating and buffering data in another unbounded queue, `SubmissionPublisher`'s buffers cannot protect the rest of the application from memory growth.

## 5. `submit()` or `offer()`?

`submit(item)` sends the item to current subscribers. When a subscriber's buffer has no room left, the call can block until space becomes available. This wait is uninterruptible while resources are unavailable; if the thread is interrupted while waiting, the interrupt status is restored before the method returns. Therefore, do not call `submit()` on an event loop or latency-sensitive thread if a subscriber might be slow.

The method returns an estimate of the maximum lag (number of items submitted but not yet consumed) among current subscribers. This is an observational metric, not a synchronous guarantee about the state of all subscribers.

`offer(item, onDrop)` attempts to send without waiting indefinitely. If a subscriber's buffer is full, the item can be dropped for that subscriber and the `onDrop` callback is invoked for the application to handle. A timed overload is available to wait on the buffer for a bounded duration before deciding to drop the item.

The return value of `offer()` is a lag estimate; a negative value indicates the item was dropped for at least one subscriber. Read the result and design an explicit drop policy—such as recording metrics, counting drops, discarding stale data, or asking the producer to slow down.

| API | Behavior When Subscriber Runs Out of Space | When Appropriate |
| --- | --- | --- |
| `submit(item)` | May block until space is available | Zero data loss required and producer can wait |
| `offer(item, onDrop)` | Attempts send, handles drops via callback | Must avoid unbounded blocking and have a drop policy |
| `offer(item, timeout, unit, onDrop)` | Waits up to a bound, then handles drops | An explicit maximum wait time is acceptable |

No single choice fits every application. Financial data or critical business events may require waiting or durable persistence instead of dropping. Telemetry or latest-state updates can tolerate controlled drops when stale data no longer matters.

## 6. Configuring Capacity Based on Workload

Do not pick capacity based solely on a default number. Consider:

1. **Burst size:** how many items can the producer emit in a burst while the subscriber has not yet caught up?
2. **Consumption rate:** how many items per second does the subscriber process on average?
3. **Subscriber count:** each subscriber has its own buffer, so total memory scales with subscriber count.
4. **Item size:** large items or items retaining many other objects can consume substantial memory.
5. **Acceptable latency:** a large buffer can hold events longer before the subscriber processes them.
6. **Overload policy:** may the producer block, wait with a timeout, or must it drop items?
7. **Executor capacity:** do callbacks have enough workers and CPU/I/O time to consume the items?

If the long-term producer rate exceeds the consumer rate, any finite buffer will eventually fill up. Increasing capacity only extends the time before pressure appears; you must increase processing capacity, slow down emission, distribute load, or change the overload policy.

## 7. Complete Example: Configuring the Executor and Checking Actual Capacity

The following example uses a `ThreadPoolExecutor` with two workers and a bounded queue. The publisher is requested with capacity 3; the program reads the actual capacity via `getMaxBufferCapacity()`. The subscriber requests one item at a time, records received data, and then requests the next.

Create file `SubmissionPublisherCapacityDemo.java`:

```java
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public class SubmissionPublisherCapacityDemo {
    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2, 2, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(32),
                new ThreadPoolExecutor.AbortPolicy());
        CountDownLatch received = new CountDownLatch(3);
        CountDownLatch completed = new CountDownLatch(1);
        List<Integer> receivedItems = new CopyOnWriteArrayList<>();
        AtomicReference<Throwable> failure = new AtomicReference<>();
        int actualCapacity;
        int subscriberCount;

        try {
            try (SubmissionPublisher<Integer> publisher =
                         new SubmissionPublisher<>(executor, 3)) {
                actualCapacity = publisher.getMaxBufferCapacity();
                publisher.subscribe(new Flow.Subscriber<Integer>() {
                    private Flow.Subscription subscription;

                    @Override
                    public void onSubscribe(Flow.Subscription subscription) {
                        this.subscription = subscription;
                        subscription.request(1);
                    }

                    @Override
                    public void onNext(Integer item) {
                        receivedItems.add(item);
                        received.countDown();
                        subscription.request(1);
                    }

                    @Override
                    public void onError(Throwable throwable) {
                        failure.set(throwable);
                        completed.countDown();
                    }

                    @Override
                    public void onComplete() {
                        completed.countDown();
                    }
                });

                publisher.submit(10);
                publisher.submit(20);
                publisher.submit(30);
                subscriberCount = publisher.getNumberOfSubscribers();
            }

            if (!received.await(2, TimeUnit.SECONDS)
                    || !completed.await(2, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscriber did not complete in time");
            }
            if (failure.get() != null) {
                throw new IllegalStateException("Subscriber failed", failure.get());
            }

            System.out.println("Actual buffer capacity: " + actualCapacity);
            System.out.println("Subscribers before close: " + subscriberCount);
            System.out.println("Received items: " + receivedItems);
            System.out.println("Completed: true");
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Compile and run using JDK 9 or later:

```bash
javac --release 9 -Xlint:all SubmissionPublisherCapacityDemo.java
java SubmissionPublisherCapacityDemo
```

Stdout output:

```text
Actual buffer capacity: 4
Subscribers before close: 1
Received items: [10, 20, 30]
Completed: true
```

The constructor receives capacity `3`, but the publisher reports an actual capacity of `4` because the value is rounded up to a power of two. The subscriber requests one item at a time and receives all three items. When the publisher is closed, the subscriber receives `onComplete()` after the submitted items. The executor is shut down only after the subscriber completes.

The queue of 32 in `ThreadPoolExecutor` is the executor's queue; the capacity of 4 is the subscriber's private buffer. They serve two different purposes and need to be tuned independently.

## 8. Observing and Tuning in Production

`SubmissionPublisher` provides several methods to support observation:

- `getMaxBufferCapacity()` returns the actual maximum capacity per subscriber.
- `getNumberOfSubscribers()` returns the current subscriber count.
- `hasSubscribers()` indicates whether there are currently any subscribers.
- `estimateMaximumLag()` estimates the maximum lag across subscribers.
- `estimateMinimumDemand()` estimates the minimum demand among subscribers.

Lag and demand values are estimates at the time of the call; do not use them as locking checks or conditions guaranteeing that state will not change immediately afterward. They are useful for metrics, logs, and load-tuning decisions.

You should also monitor `offer()` drop counts, time spent blocked in `submit()`, executor queue size, active workers, rejection counts, callback duration, and end-to-end delay from submission to processing. Combine these metrics to identify whether the bottleneck lies in the subscriber, buffer, or executor.

## 9. Closing the Publisher and Managing Executor Lifecycle

`SubmissionPublisher` implements `AutoCloseable`. Use try-with-resources to close the publisher and signal completion to subscribers. `close()` signals normal completion after submitted items; `closeExceptionally(error)` terminates the stream with an error and subscribers receive `onError()` per the Flow contract.

The executor passed to the constructor is supplied by the application, and the application remains responsible for managing that executor's lifecycle. Closing the publisher does not shut down the executor. Wait for subscribers to finish processing and receive `onComplete()` when needed, and only then shut down the executor you own.

Do not shut down the common pool or an executor shared by other components. If multiple publishers share one executor, a higher-level component must manage shutdown so remaining publishers do not lose their ability to deliver.

## 10. Common Configuration Mistakes

- **Mistaking capacity for total capacity:** capacity applies per subscriber; total buffered items scale with the number of subscribers.
- **Only increasing the buffer when consumers are slow:** a larger buffer does not increase throughput and can increase memory/latency.
- **Using the common pool for blocking callbacks:** callbacks can occupy shared workers and slow down unrelated tasks.
- **Using an executor with an unbounded queue:** backlog can grow until memory is exhausted.
- **Ignoring demand:** a subscriber that does not call `request()` will not consume data, causing its buffer to fill up.
- **Calling `submit()` on latency-sensitive threads:** the producer can be blocked by a slow subscriber.
- **Using `offer()` without handling drops:** items may be dropped for one or more subscribers without the application noticing.
- **Shutting down the executor too early:** the publisher may not have finished delivering signals or subscribers may not have received `onComplete()`.
- **Assuming adding workers always solves overload:** if the bottleneck is a database, network, or slow subscriber processing, adding workers can overload the downstream target further.

## 11. Configuration Selection Workflow

1. Measure duration and workload type inside the subscriber: CPU-bound, blocking I/O, or very short callbacks.
2. Select an appropriate executor and explicitly define worker count, queue, thread factory, and rejection policy.
3. Estimate bursts, subscriber count, item size, and how long a consumer may lag behind.
4. Choose `maxBufferCapacity` within memory and latency budgets; verify the actual value using `getMaxBufferCapacity()`.
5. Decide between `submit()` to apply backpressure by waiting or `offer()` to apply a controlled drop policy.
6. Verify that subscribers request items in line with processing progress and that callbacks do not block waiting on work requiring the same executor.
7. Monitor lag, demand, submit duration, executor queue, and drop counts under realistic load.
8. Test slow subscribers, non-requesting subscribers, subscription cancellation, executor saturation, and publisher shutdown.

Choosing the Executor and buffer capacity are two parts of the same load-regulation strategy for `SubmissionPublisher`. The executor must be capable of running callbacks for the right workload type; the buffer must be large enough to absorb bursts while staying within memory and latency bounds. When combined with demand, `submit()`/`offer()`, and proper metrics, the application can clearly control how slow subscribers and overload conditions are handled.