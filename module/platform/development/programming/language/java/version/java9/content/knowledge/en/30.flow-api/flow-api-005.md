# Demand Throttling and Backpressure Control with `Flow`

Java 9 introduces `java.util.concurrent.Flow`, a standard set of interfaces for describing asynchronous data streams following the Reactive Streams model. The core principle is that **the subscriber proactively signals how much data it is ready to receive** via `Subscription.request(n)`. The publisher must respect that demand, enabling a slow consumer to throttle the data emission rate and prevent queues from growing unboundedly.

This mechanism is called *backpressure*. It establishes a coordination protocol between producer and consumer: the subscriber signals demand, the publisher emits within the demand limit, and the subscriber processes items and requests more when ready.

## 1. Why Is Backpressure Needed?

Suppose a publisher reads millions of records from a data source and sends them to a subscriber to write to a database. If the publisher emits faster than the subscriber can write, pending data will accumulate. An unbounded queue can exhaust the heap; a bounded queue without an overflow policy can lose data or hang the producer.

Backpressure lets the consumer control the emission rate. Instead of the publisher pushing data continuously, the subscriber requests only the number of items it can process:

```java
subscription.request(10);
```

This call indicates that the subscriber wants to receive up to 10 more items. Once processing completes and it is ready for more, the subscriber can call `request` again.

Backpressure does not make a task run faster by itself. It coordinates speed and the amount of pending data, helping the system maintain resource limits when producer and consumer operate at different speeds.

## 2. Four Interfaces in `java.util.concurrent.Flow`

`Flow` provides four main interfaces:

| Interface | Role |
| --- | --- |
| `Flow.Publisher<T>` | Source emitting items of type `T` to registered subscribers. |
| `Flow.Subscriber<T>` | Consumer receiving subscription, data, error, or completion signals. |
| `Flow.Subscription` | Control channel between publisher and subscriber: request data or cancel subscription. |
| `Flow.Processor<T, R>` | Component that is both a subscriber of `T` and a publisher of `R`; commonly used to transform or intermediate a data stream. |

Basic relationship:

```text
Publisher<T>
    | subscribe
    v
Subscriber<T>
    ^
    | onSubscribe(Subscription)
    |
Subscription
    | request(n) / cancel()
    v
Publisher<T>
```

Publisher creates a separate subscription for each subscriber. Thus each subscriber can have its own demand and consumption rate.

## 3. Signal Lifecycle of a Subscriber

A typical subscription follows this sequence:

1. Subscriber calls `publisher.subscribe(subscriber)`.
2. Publisher calls `subscriber.onSubscribe(subscription)` to provide the control channel.
3. Subscriber stores the subscription and calls `request(n)` with `n > 0` when ready to receive data.
4. Publisher calls `onNext(item)` up to the remaining demand.
5. Subscriber processes data and requests more, or calls `cancel()` if it no longer needs data.
6. When the source completes normally, publisher calls `onComplete()`; on error, publisher calls `onError(error)`.

`onSubscribe` must arrive before data or terminal signals. `onError` and `onComplete` are terminal signals: a subscription does not continue emitting `onNext` after sending a terminal signal.

`onNext` is a data signal. Signal calls for a subscription must be serialized under the Flow contract; a subscriber should not have to process multiple concurrent `onNext` calls for the same subscription.

## 4. How Does `request(n)` Throttle Demand?

`Flow.Subscription` has two methods:

```java
public interface Subscription {
    void request(long n);
    void cancel();
}
```

`request(n)` asks the publisher to emit up to `n` additional items according to the subscription's accumulated demand.

- `n` must be positive.
- Calls to `request` accumulate onto remaining demand.
- Publisher must not emit `onNext` beyond requested demand.
- `Long.MAX_VALUE` can be used to signify unbounded demand.
- Requesting `0` or a negative number violates the protocol; a Flow-compliant publisher reports an error with `IllegalArgumentException` via `onError`.

Example of a subscriber requesting one item at a time:

```java
public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(1);
}

public void onNext(Item item) {
    process(item);
    subscription.request(1);
}
```

Subscriber only requests the next item after processing the current item. This makes it easy to control in-flight work, but produces many `request` calls if throughput is high.

### Batched Requests

For data requiring high throughput, the subscriber can request in batches:

```java
private static final int BATCH_SIZE = 64;
private int processed;

public void onSubscribe(Flow.Subscription subscription) {
    this.subscription = subscription;
    subscription.request(BATCH_SIZE);
}

public void onNext(Item item) {
    process(item);
    if (++processed == BATCH_SIZE) {
        processed = 0;
        subscription.request(BATCH_SIZE);
    }
}
```

The subscriber pre-requests 64 items and replenishes another 64 after finishing the batch. This reduces the number of `request` calls, while allowing the publisher to have up to one batch of pending demand.

Choose batch size based on processing capacity and memory limits. Too large a batch can increase pending data; too small a batch can increase coordination overhead.

## 5. Demand Does Not Mean Byte Count

Flow counts demand by the **number of items** emitted, not by byte count or memory size. An item can be tiny or huge.

For instance, `request(100)` allows receiving up to 100 objects; if each object holds a 20 MB image, the requested data volume can still be enormous. For variable-sized items, the application needs additional limits on item size, buffers, or in-flight bytes.

To protect memory, you can combine:

- Limiting the number of requested items.
- Limiting the size of each item.
- Limiting the number of bytes in internal buffers or queues.
- Not retaining references to processed items.
- Releasing resources attached to an item after processing completes.

Item-level backpressure is one part of load control; it does not replace designing memory bounds.

## 6. `cancel()` and Ending a Subscription

`cancel()` tells the publisher that the subscriber does not want to receive more data:

```java
subscription.cancel();
```

Publisher should stop emitting data for the canceled subscription and release related resources where possible. Subscribers typically cancel when:

- The user leaves the screen or closes a session.
- The needed number of items has been received.
- Processing cannot continue.
- An internal processing step fails and the stream cannot recover.

`cancel()` is not an undo mechanism for side effects that have already occurred. Data processed or written downstream prior to cancellation remains. In an asynchronous environment, a signal already in flight at cancellation time must also be accounted for in the design.

`onComplete()` indicates the publisher has finished emitting normally; `onError()` indicates the stream terminated due to an error. Subscriber should release resources in both branches.

## 7. Publisher Must Respect Demand

Publisher is responsible for tracking demand and only emitting `onNext` when demand remains. If a publisher emits more items than the subscriber requested, the publisher violates the protocol.

In a custom publisher implementation, handle carefully:

1. Demand can be requested multiple times and must accumulate.
2. Adding demand must avoid `long` overflow; when exceeding the limit, it can saturate at `Long.MAX_VALUE`.
3. Multiple `request` calls can arrive from different threads.
4. Do not emit `onNext` concurrently to the same subscriber.
5. `cancel` must prevent further emissions when possible.
6. `onError` or `onComplete` must be sent only once and terminate the subscription.
7. Do not invoke subscriber callbacks inside locks that could cause deadlock or block control operations.

A simple publisher can use an atomic demand counter, a bounded queue, and a serialized drain loop. Production publishers must pay special attention to races between `request`, `cancel`, emission, and terminal signals.

## 8. `SubmissionPublisher` — Built-in Publisher in the JDK

Java 9 provides `SubmissionPublisher<T>`, an implementation of `Flow.Publisher<T>`. It emits data asynchronously through an `Executor` and maintains a separate buffer for each subscriber.

Example creating a publisher with a custom executor and a requested buffer capacity of 16:

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
SubmissionPublisher<String> publisher =
    new SubmissionPublisher<>(executor, 16);
```

Subscriber still controls the received data volume with `request(n)`. Buffers allow the publisher to temporarily hold submitted items while the subscriber has not yet requested or cannot keep up.

### `submit` and `offer`

`submit(item)` emits an item to current subscribers. If a subscriber's buffer is full, `submit` may wait until space is available. Therefore, the producer may block when a consumer processes slowly.

`offer(...)` provides a non-blocking-style emission attempt and lets you define how to handle cases where a subscriber cannot accept an item, such as dropping the item via a drop handler. When using a drop policy, the application must explicitly document and accept the possibility of data loss.

Choose emission mode based on system requirements:

| Method | Behavior When Subscriber Is Slow | Appropriate When |
| --- | --- | --- |
| `submit` | May block producer when buffer is full | Data must be kept and producer can wait |
| `offer` with drop handler | May drop item when no space, per handler policy | Controlled data loss is acceptable, such as telemetry or latest-state updates |

Do not call `submit` on the sole executor thread needed to run the subscriber to drain the buffer. If the producer blocks that thread while the subscriber cannot be scheduled, the application can deadlock. Separate producer threads from the subscriber-processing executor when using a bounded-buffer publisher.

### Multiple Subscribers

Each subscriber has its own buffer and demand. A fast subscriber can receive data steadily while another requests slowly. However, when using `submit`, a slow subscriber can force the producer to wait because the publisher needs space for existing subscribers.

`estimateMaximumLag()` and `estimateMinimumDemand()` provide useful estimation metrics for observing load. These are estimates and should not be used as exact synchronization primitives or race-free guarantees.

## 9. Backpressure Handling Strategies

Flow defines the demand protocol, without enforcing a single buffering policy. Applications must choose a strategy suited to the meaning of their data:

### Slowing Down the Producer

Subscriber requests in small batches or publisher only reads the next source item when demand remains. Suitable for pausable sources such as file reading, paginated queries, or on-demand work generation.

### Bounded Buffer

Publisher holds a maximum amount of data. When the buffer is full, producer blocks, pauses reading, or signals an error. Good choice when data must be retained and the source can be throttled.

### Policy-Based Dropping

For telemetry or continuous status updates, old data or new data can be dropped, or only the most recent value retained. The policy must match business semantics; do not apply to transactions or events that must not be lost.

### Coalescing or Sampling

Multiple events can be merged into an aggregated update, or sampled periodically. This reduces load but changes data granularity.

### Temporary Storage

If the producer cannot stop and data must not be lost, write to a log or durable queue and consume gradually. Storage capacity, retries, ordering, and acknowledgment mechanisms must be accounted for.

No single strategy fits every stream. Decide clearly whether the system prioritizes keeping all data, low latency, state freshness, or continuing when consumers are slow.

## 10. `Processor` and Multi-Stage Backpressure

`Flow.Processor<T, R>` both receives data of type `T` and emits data of type `R`. For example, a processor can filter, transform, validate, or group data.

```text
Source Publisher
      |
      v
Transform Processor
      |
      v
Final Subscriber
```

Backpressure must propagate through the entire chain. When the final subscriber requests little data, the processor should not continue pulling unbounded data from the input publisher. The processor must balance downstream demand with pending work and its own processing capacity.

A processor with an internal buffer must bound that buffer. Forwarding unbounded demand upstream loses backpressure right at the processor and allows queues to grow without bound.

For multi-stage pipelines, clearly define:

- Which stage propagates demand back upstream.
- Which stage has buffers and their maximum capacity.
- Which stage can pause the producer.
- When buffers are full, whether to wait, drop, coalesce, or fail.
- When the final subscriber cancels or errors, how upstream subscriptions are canceled.

## 11. Complete Example: Subscriber Requesting One Item at a Time

The following program uses `SubmissionPublisher<Integer>` with buffer capacity 1 and a dedicated executor. The subscriber requests only one item in `onSubscribe`, processes it in `onNext`, and then requests the next item.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class Main {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newSingleThreadExecutor(
            task -> new Thread(task, "flow-worker"));
        CountDownLatch completed = new CountDownLatch(1);
        AtomicInteger received = new AtomicInteger();
        AtomicReference<Throwable> failure = new AtomicReference<>();

        try {
            try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(executor, 1)) {
                publisher.subscribe(new Flow.Subscriber<Integer>() {
                    private Flow.Subscription subscription;

                    @Override
                    public void onSubscribe(Flow.Subscription subscription) {
                        this.subscription = subscription;
                        subscription.request(1);
                    }

                    @Override
                    public void onNext(Integer item) {
                        System.out.println("received: " + item);
                        received.incrementAndGet();
                        subscription.request(1);
                    }

                    @Override
                    public void onError(Throwable error) {
                        failure.set(error);
                        completed.countDown();
                    }

                    @Override
                    public void onComplete() {
                        System.out.println("completed: " + received.get());
                        completed.countDown();
                    }
                });

                for (int item = 1; item <= 5; item++) {
                    publisher.submit(item);
                }
            }

            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("subscriber did not complete");
            }
            if (failure.get() != null) {
                throw new AssertionError("publisher failed", failure.get());
            }
            if (received.get() != 5) {
                throw new AssertionError("expected 5 items, got " + received.get());
            }
        } finally {
            executor.shutdownNow();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new AssertionError("executor did not terminate");
            }
        }
    }
}
```

Save as `Main.java`, compile, and run with JDK 17 or higher:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Exact stdout:

```text
received: 1
received: 2
received: 3
received: 4
received: 5
completed: 5
```

Subscriber requests only one item at a time. Publisher emits asynchronously on `flow-worker`; when the buffer is full, `submit` calls from the `main` thread may wait until the subscriber processes an item and frees space. When the publisher closes, the subscriber receives `onComplete` after submitted items have been processed.

The example demonstrates how `SubmissionPublisher` coordinates demand and buffering. In real applications, the `onNext` callback should process quickly or offload work to a bounded mechanism; do not place long blocking tasks on the dispatch executor if doing so slows down all subscribers sharing that executor.

## 12. Testing and Observing Backpressure

To test a publisher/subscriber, observe emitted item counts, demand, and pending data volume:

1. Subscriber makes no request: verify publisher emits no `onNext`.
2. Subscriber requests `1`: verify at most one item is emitted before the next request.
3. Subscriber requests in batches: verify total items do not exceed total demand.
4. Subscriber requests `Long.MAX_VALUE`: verify the stream can consume continuously until completion.
5. Subscriber calls `cancel`: verify publisher stops emitting subsequent items.
6. Subscriber requests `0` or a negative number: verify protocol error is reported via `onError`.
7. Slow subscriber: verify buffer does not exceed its bound and producer applies the correct block/drop/error policy.
8. Multiple subscribers at different speeds: verify each subscriber's demand and buffer are handled independently.
9. Publisher completes or errors: verify only one terminal signal is sent and resources are released.

With `SubmissionPublisher`, lag/demand estimation methods can help monitor load, combined with application metrics like `onNext` processing duration, producer wait counts, dropped item counts, and subscriber cancellations.

## 13. Common Pitfalls

1. **Not calling `request`.** Subscriber registered without requesting data, leaving publisher with zero demand to emit `onNext`.
2. **Calling `request` with 0 or negative numbers.** This is invalid and must trigger an error per the Flow protocol.
3. **Requesting `Long.MAX_VALUE` out of habit.** This effectively removes subscriber demand throttling; use only when the consumer can truly absorb the full source rate.
4. **Assuming `request(10)` means receiving 10 items immediately.** It is maximum additional demand granted; publisher may emit asynchronously and the source may end early.
5. **Confusing demand with byte capacity.** Flow counts items; the application still needs item-size and total-memory bounds.
6. **Using an unbounded queue behind a subscriber.** Upstream backpressure does not help if the callback pushes every item into an unbounded queue.
7. **Blocking long in `onNext`.** Slow callbacks can stall the dispatch executor and other subscribers sharing that executor.
8. **Calling `submit` on the sole thread needed to drain the buffer.** Producer can block the very thread needed to run the subscriber, causing deadlock.
9. **Dropping data without logging.** Drop policies must be surfaced via metrics, logs, or appropriate state so the application knows data was lost.
10. **Forgetting to cancel upstream in a processor.** Final subscriber stops, yet processor keeps requesting data, causing unnecessary upstream work.
11. **Treating `onComplete` and `onError` as requiring demand.** Terminal signals are not `onNext` items and can be sent when demand is 0.
12. **Using estimated lag metrics as exact synchronization values.** Observation values from `SubmissionPublisher` can change immediately after reading.

## 14. Key Takeaways

1. `Flow` was introduced in Java 9 to standardize demand-aware publisher/subscriber communication.
2. Subscriber receives `Subscription` in `onSubscribe` and calls `request(n)` to demand items.
3. Publisher must not emit more `onNext` calls than remaining demand.
4. Demand accumulates; `Long.MAX_VALUE` can signify unbounded demand.
5. `cancel()` asks the publisher to stop emitting data for the subscriber.
6. `onError` and `onComplete` are terminal signals and do not consume demand.
7. `SubmissionPublisher` provides per-subscriber buffers; `submit` can block when full, while `offer` supports non-blocking attempts and drop policies.
8. Item-count backpressure does not replace byte or memory bounds.
9. In multi-stage pipelines, processors must propagate demand upstream and bound internal buffers.
10. Explicitly choose the policy for slow consumers: slow producer, bounded buffer, drop/coalesce data, or durable storage.
