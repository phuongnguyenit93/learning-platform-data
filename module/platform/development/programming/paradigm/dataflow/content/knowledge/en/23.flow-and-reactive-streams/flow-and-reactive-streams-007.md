# SubmissionPublisher, Executor, and Per-Subscriber Buffers

In the Java Flow API, **SubmissionPublisher** is a built-in JDK publisher for emitting data asynchronously to multiple subscribers. It accepts an **Executor** to execute subscriber callbacks and maintains an independent buffer for each subscriber. This combination decouples producers from consumers, absorbs short bursts, and applies backpressure when receivers process slowly.

However, three mechanisms must be understood separately:

- **Demand** indicates how many items a subscriber is ready to receive via **Subscription.request(n)**.
- **Subscriber buffer** holds items already submitted that the subscriber has not yet consumed.
- **Executor** determines which threads run callbacks and whether dispatch capacity is sufficient.

Setting a large buffer does not make a subscriber process faster. Increasing thread count does not replace demand either. If a producer emits data sustainably faster than consumers, the system still needs throttling, rejection, or durable storage.

This lesson belongs to the **Flow and Reactive Streams** chapter of the **DATAFLOW_PROGRAMMING** module. The content focuses on configuring SubmissionPublisher, choosing an Executor, understanding per-subscriber buffers, choosing between submit and offer, and handling slow subscribers in a pipeline.

## 1. Flow API in Java

Since Java 9, java.util.concurrent.Flow provides interfaces matching the Reactive Streams model:

| Interface | Role |
| --- | --- |
| Flow.Publisher<T> | Emits items of type T to subscribers |
| Flow.Subscriber<T> | Receives subscription, items, errors, and completion signals |
| Flow.Subscription | Controls demand and cancellation |
| Flow.Processor<T,R> | Acts as both subscriber of T and publisher of R |

Basic signal flow:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    P->>S: onSubscribe(subscription)
    S->>P: request(n)
    P->>S: onNext(item) x up to n
    S->>P: request(m)
    P->>S: onNext(item) x up to m
    P->>S: onComplete() or onError(error)
```

A subscriber may receive at most the number of items it has requested and not yet consumed. A publisher may emit fewer than current demand if data is not yet available.

### Why Is Demand Needed?

Suppose a source produces 10,000 events/second, while a subscriber processes only 2,000 events/second. If the publisher emits everything without throttling, waiting data accumulates in memory or executor queues.

Reactive Streams allow the subscriber to request the number of items it has capacity to process. As capacity frees up, the subscriber can request more. Demand is a dataflow control contract, not a thread count or CPU core count.

## 2. Subscriber and Subscription Contract

A subscriber receives four kinds of callbacks:

- **onSubscribe(subscription):** publisher provides the subscription; subscriber decides to request or cancel.
- **onNext(item):** receives an item according to demand.
- **onError(error):** terminates due to an error.
- **onComplete():** publisher completes normally.

### Important Rules

1. onSubscribe is invoked before other signal callbacks.
2. onNext may only be emitted within remaining demand.
3. onError or onComplete are terminal signals; no further onNext is emitted afterward.
4. cancel() asks the publisher to stop sending data for that subscription.
5. request(n) must use a positive number; invalid requests lead to error handling per the Reactive Streams contract.
6. Callbacks for the same subscriber must be serialized; the publisher does not invoke signals concurrently for the same subscriber.

### Subscribers Must Decide When to Request More

If a subscriber calls request(Long.MAX_VALUE), it expresses unbounded demand. This is convenient for consumers that can always accept data, though it can cause buffers and downstream work to grow if callbacks are actually slow or forward into another queue.

For controlled workloads, request in small batches or request the next item only after finishing the current item.

## 3. What Is SubmissionPublisher?

SubmissionPublisher<T> is an implementation of Flow.Publisher<T> and AutoCloseable. It supports:

- Multiple registered subscribers simultaneously;
- Emitting items asynchronously via an Executor;
- A separate buffer per subscriber;
- Demand/backpressure through Flow.Subscription;
- Two primary emission methods: submit and offer;
- Normal closing or exceptional termination;
- Inspecting basic metrics on subscribers, demand, and lag.

### Broadcast, Not Competing Consumers

When three subscribers A, B, and C are registered, each submitted item is delivered to all three subscribers. This is fan-out/broadcast. It does not split items so each item reaches only one consumer like a competing-consumer queue.

```mermaid
flowchart TD
    P["SubmissionPublisher"] --> BA["Buffer for subscriber A"]
    P --> BB["Buffer for subscriber B"]
    P --> BC["Buffer for subscriber C"]
    BA --> A["Subscriber A"]
    BB --> B["Subscriber B"]
    BC --> C["Subscriber C"]
```

Each subscriber has its own processing speed and demand. One slow subscriber can fill its own buffer even while the remaining two subscribers process quickly.

### Publisher Does Not Replay History

SubmissionPublisher is not an event store. New subscribers receive items emitted after registration per the publisher's semantics; it does not automatically replay prior history. If replay, retention, or independent consumer offsets are needed, use a durable broker/log or a publisher built on replayable storage.

## 4. Architecture: Buffers, Demand, and Executor

A helpful perspective separates the data path and the execution path:

```mermaid
flowchart LR
    PR["Producer"] --> SP["SubmissionPublisher"]
    SP --> A["Subscriber A buffer"]
    SP --> B["Subscriber B buffer"]
    A --> EA["Executor dispatch"]
    B --> EB["Executor dispatch"]
    EA --> SA["Subscriber A callback"]
    EB --> SB["Subscriber B callback"]
    SA -->|request more| SP
    SB -->|request more| SP
```

The conceptual diagram above shows buffers belonging to subscribers, while the executor runs callbacks. In actual implementations, one executor may be shared across multiple subscribers; each subscriber does not necessarily have its own executor.

### Three Different Bounds

| Component | What Does It Bound? | What Can It Not Bound? |
| --- | --- | --- |
| Subscriber buffer | Items waiting for a subscriber | Callback processing duration |
| Subscription demand | Additional items publisher is allowed to emit | Number of execution threads |
| Executor/thread pool | Concurrent callbacks/tasks and where they run | Items producers try to submit if other buffers/queues are unbounded |

If the executor has its own queue, total buffering also includes that queue. A system with a 128-item subscriber buffer but an unbounded executor queue can still accumulate work at the executor.

## 5. Dedicated Buffer per Subscriber

SubmissionPublisher creates a buffer for each subscriber. Its constructor accepts maxBufferCapacity; this value is the requested maximum capacity for each subscriber buffer. The JDK may adjust internal capacity per implementation constraints; use `getMaxBufferCapacity()` to inspect the capacity reported by the publisher and do not treat it as an exact byte budget.

Example:

```java
Executor executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<Event> publisher =
    new SubmissionPublisher<>(executor, 64);
```

With three subscribers, there are three independent subscriber buffers, each with the corresponding configured capacity. If each event averages 2 KB, three full buffers can hold roughly 3 × 64 × 2 KB of payload, excluding object overhead, references, queue metadata, and downstream data.

### Buffer Full When a Subscriber Is Slow

A subscriber can be slow because of:

- Heavy CPU processing;
- Blocking API/database calls inside onNext;
- Only requesting more after a large batch;
- Executor saturation;
- A downstream consumer whose own queue is full.

When a subscriber's buffer is full, the publisher must apply the emission method's semantics: submit can wait for capacity; offer can drop the item for the full subscriber or invoke the drop handler.

### Too Small vs. Too Large Buffers

| Configuration | Consequence |
| --- | --- |
| Too small | Producers easily block or offer easily drops during bursts |
| Too large | Increases memory, queue wait, and risk of items expiring past deadlines |
| Appropriate | Absorbs short bursts within chosen latency and memory limits |

A buffer is a cushion for temporary speed mismatches. It cannot make a consumer's long-term throughput exceed its actual processing rate.

### Estimating Buffer by Burst

Suppose a subscriber can process 4,000 items/second, and the producer has a burst of 6,000 items/second lasting 100 ms. Accumulated difference is approximately:

\[
buffer\ needed \approx (6000 - 4000) \times 0.1 = 200\ items
\]

This is an idealized estimate for a single burst. When sizing capacity, also consider repeated bursts, service-time variance, demand batches, memory budgets, and queues at other stages.

## 6. Executor Running Subscriber Callbacks

SubmissionPublisher's constructor accepts an Executor:

```java
Executor executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<String> publisher =
    new SubmissionPublisher<>(executor, 128);
```

The Executor is used to dispatch signals to subscribers, including onSubscribe, onNext, onError, and onComplete according to the subscription lifecycle.

### Shared Pool or Dedicated Pools?

A shared pool requires managing fewer resources, though slow subscriber callbacks can occupy workers and affect other subscribers. Splitting pools by workload isolates latency, at the cost of more threads, queues, and complexity.

| Executor Type | Advantage | Risk |
| --- | --- | --- |
| ForkJoinPool.commonPool() | No need to create a pool | Contention with other async tasks in the JVM |
| Fixed thread pool | Predictable worker count | Factory's default queue is not bounded |
| Custom ThreadPoolExecutor | Controls workers, queue, and rejection | Saturation/rejection must be designed carefully |
| Direct executor (Runnable::run) | No separate thread pool needed | Callbacks can run directly on submit/subscribe thread and block producer |

### Avoid Blocking Callbacks

onNext should not do long blocking work if the publisher shares an executor. If blocking services must be called, offload that work to an appropriate executor/adapter and bound in-flight operations. However, pushing every item into a new unbounded queue only moves the overload elsewhere.

### Direct Executor Can Eliminate Asynchrony

The Runnable::run executor runs commands immediately on the thread calling execute. When used with SubmissionPublisher, callbacks may run synchronously on the submit/subscribe thread. This is useful for simple tests, though it does not simulate async dispatch and can cause reentrancy or block the producer.

## 7. Configuring SubmissionPublisher

Common constructors:

```java
SubmissionPublisher<Event> defaultPublisher =
    new SubmissionPublisher<>();

SubmissionPublisher<Event> configuredPublisher =
    new SubmissionPublisher<>(executor, 128);

SubmissionPublisher<Event> monitoredPublisher =
    new SubmissionPublisher<>(
        executor,
        128,
        (subscriber, error) ->
            logger.error("Subscriber callback failed", error)
    );
```

Meanings:

- The default constructor uses `ForkJoinPool.commonPool()` and the default buffer capacity from `Flow.defaultBufferSize()`.
- The second constructor lets you specify the executor and maximum buffer capacity.
- The third constructor adds a handler to receive failures when a subscriber callback throws an exception.

SubmissionPublisher does not own the lifecycle of the executor passed in by the caller. Closing the publisher does not shut down a shared executor. The component that created the executor must determine who is responsible for closing the pool.

### Naming Threads

A named thread factory makes callbacks observable in thread dumps and logs:

```java
AtomicInteger sequence = new AtomicInteger();
ThreadFactory factory = task ->
    new Thread(task, "flow-subscriber-" + sequence.incrementAndGet());

ExecutorService executor = Executors.newFixedThreadPool(4, factory);
```

In production, give pools/roles distinct names, manage uncaught exception handlers if needed, and define shutdown procedures.

## 8. Demand and How Subscribers Throttle Rate

Subscribers call request(n) on the subscription to grant additional demand. Each onNext consumes one unit of demand.

### Request One Item at a Time

```java
final class OneAtATimeSubscriber<T> implements Flow.Subscriber<T> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        process(item);
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        finish();
    }
}
```

This is an illustrative skeleton; process, report, and finish belong to the application. Requesting more after finishing limits how many items the subscriber receives before each completion.

### Batch Requests

```java
final class BatchSubscriber<T> implements Flow.Subscriber<T> {
    private static final long BATCH_SIZE = 32;
    private Flow.Subscription subscription;
    private long remaining;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        requestNextBatch();
    }

    @Override
    public void onNext(T item) {
        process(item);
        remaining--;
        if (remaining == 0) {
            requestNextBatch();
        }
    }

    private void requestNextBatch() {
        remaining = BATCH_SIZE;
        subscription.request(BATCH_SIZE);
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        finish();
    }
}
```

Batch demand reduces the frequency of request calls and can increase throughput. However, large batches increase the number of items the publisher is allowed to send before the subscriber grants new demand. Choose batch size based on processing capacity and buffer budgets.

### Demand Is Not Durable Acknowledgment

request(n) only signals capacity to receive more items per Reactive Streams. It does not confirm an item was written to a database or an offset was committed. If delivery guarantees, acks, replay, or exactly-once semantics are needed, design them at the source/sink or use an appropriate broker/transaction.

## 9. submit: Emit Items and Wait for Capacity

The **submit(item)** method sends an item to current subscribers. If one or more subscribers have not finished consuming prior items and a buffer has no space left, submit can block the producer until capacity becomes available. If a subscriber never requests more, the buffer may never drain and the producer can wait indefinitely. Do not call it on an event loop or a coordination thread that must keep running callbacks.

```java
try (SubmissionPublisher<String> publisher =
         new SubmissionPublisher<>(executor, 32)) {
    publisher.subscribe(new PrintSubscriber());

    for (int i = 0; i < 100; i++) {
        int estimatedLag = publisher.submit("event-" + i);
        System.out.println("estimated lag = " + estimatedLag);
    }
}
```

The return value is the estimated maximum lag across current subscribers after that submit call, not a per-subscriber acknowledgment and not the number of bytes in buffers.

### When Is submit Suitable?

- Producers can block safely when downstream lacks capacity;
- Silently dropping items is not allowed;
- Producers run on dedicated threads, not event loops or coordination threads;
- The system accepts producer rate being bounded by the slowest subscriber.

### submit Can Stall Producers

If a producer calls submit on an HTTP request thread, event loop, or a callback of a small executor, waiting for buffers can tie up critical threads. If producers and subscriber callbacks also share a pool, multiple blocked producer threads can leave the executor with no workers for subscribers to drain buffers.

Do not call blocking submit from the very executor threads needed to dispatch subscriber callbacks if that can create a starvation cycle. Use dedicated producer threads, pull sources, or offer with an explicit policy.

### submit Is Not Durable Publishing

Items are only held in memory within publisher and subscriber buffers. If the process crashes, unprocessed items can be lost. For data requiring durability, write to a durable broker/log or storage before acknowledging receipt.

## 10. offer: Attempt Emission and Handle Drops

**offer(item, onDrop)** attempts to place an item into current subscribers' buffers without waiting indefinitely. When a subscriber's buffer cannot accept the item, the drop handler is invoked to decide whether to retry or drop the item for that subscriber.

```java
AtomicLong dropped = new AtomicLong();

int lag = publisher.offer(
    event,
    (subscriber, item) -> {
        dropped.incrementAndGet();
        return false; // Do not retry; drop for this subscriber.
    }
);

if (lag < 0) {
    System.out.println("At least one subscriber dropped an item");
}
```

A negative return value indicates a drop occurred for at least one subscriber; the return value is an estimate and should not be used as an exact counter for reconciliation. Count drops yourself in the handler and attach metrics per subscriber/workload if needed.

### Drops Are Per Subscriber

The publisher fans out items to multiple subscribers. If subscriber A's buffer is full while B has space, the same offer call can drop the item for A while still delivering it to B. Thus, an item is not necessarily lost for every subscriber when offer reports a drop.

### Drop Handler Returning true or false

- Returning **true** asks offer to retry adding the item for that subscriber; it may be invoked again if the buffer still lacks space.
- Returning **false** accepts dropping the item for that subscriber.

Drop handlers should be fast, non-blocking, and must not call offer recursively on the same publisher. If the handler keeps returning true while the consumer makes no progress, the producer can burn CPU retrying without improving throughput.

### Offer with Timeout

The overload with a timeout allows waiting for capacity for a finite duration:

```java
int lag = publisher.offer(
    event,
    100,
    TimeUnit.MILLISECONDS,
    (subscriber, item) -> false
);

if (lag < 0) {
    recordDrop(event);
}
```

Here the producer can wait up to the configured duration for capacity, then drop according to the handler. Choose the timeout based on the producer's latency budget; do not use a timeout so long that it stalls ingress threads.

### Choosing submit or offer

| Need | Method | What Must Be Handled |
| --- | --- | --- |
| Cannot accept drops and producer can wait | submit | Block time, thread ownership, and shutdown |
| Do not want to block producer | offer(item, onDrop) | Drop metrics and per-subscriber policies |
| Short wait then drop | offer(item, timeout, unit, onDrop) | Timeout, drop counts, and retry policies |
| Need durability/replay | Durable broker first, then publish | Offsets, acknowledgments, and recovery |

Do not pick offer merely because it does not block. If drops lose business events, you need a durable storage or retry policy.

## 11. Slow Subscribers and the Slowest-Consumer Effect

Each subscriber has its own buffer, yet the producer emits items to all current subscribers. When one subscriber does not request or its callback processes slowly, its buffer fills up before fast subscribers.

```mermaid
flowchart TD
    P["Producer"] --> SP["SubmissionPublisher"]
    SP --> FA["Fast subscriber buffer"]
    SP --> SA["Slow subscriber buffer"]
    FA --> F["Fast consumer"]
    SA --> S["Slow consumer"]
    F -->|Consumes quickly| FA
    S -->|Consumes slowly| SA
```

With submit, a slow buffer can make the producer wait for capacity, affecting overall emission speed. With offer, the publisher can drop for the slow subscriber while fast subscribers keep receiving items.

### Choosing Semantics per Subscriber

| Subscriber | Can Drop? | Suggested Handling |
| --- | --- | --- |
| Audit/business events | Usually no | Durable log or separate publisher with retention policy |
| Real-time dashboard | May be allowed | Offer/drop with metrics, keep latest data if suitable |
| Alerting | Depends on severity | Sufficient buffer, durable handoff, or fail clearly on overload |
| Analytics sampling | Can sample | Drop/sample under observable policies |
| Storage sink | Usually no | Backpressure, retry budgets, and durable offsets |

If two subscribers have very different SLAs, split them into two pipelines or two downstream publishers from a durable source. A slow dashboard subscriber should not stall critical transaction persistence if semantics and architecture allow isolation.

### Separating Subscribers Does Not Eliminate Fan-Out Cost

Each new subscriber adds another buffer and callback stream. Many subscribers increase memory, dispatch tasks, and processing counts. If multiple subscribers need the same expensive transformation, consider creating a shared upstream stage and fanning out the result, or materializing the result in an appropriate place.

## 12. Subscriber Callbacks and Error Handling

Subscribers must handle the full lifecycle, especially errors inside onNext:

```java
final class LoggingSubscriber<T> implements Flow.Subscriber<T> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(16);
    }

    @Override
    public void onNext(T item) {
        try {
            process(item);
        } catch (RuntimeException error) {
            subscription.cancel();
            report(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        report(error);
    }

    @Override
    public void onComplete() {
        flush();
    }
}
```

This is a skeleton; how further requests are issued must tie into actual processing completion. If processing synchronously and the subscriber wants to maintain a batch of 16, request more after finishing the batch. If the callback itself throws an exception outward, SubmissionPublisher invokes the exception handler configured on the publisher and the subscription may be cancelled; do not rely on onError definitely being invoked to handle exceptions thrown by the subscriber callback itself.

### Handler for Callback Failures

A constructor can accept a handler of type BiConsumer<Subscriber<? super T>, Throwable>. The handler helps log and count subscriber callback failures:

```java
BiConsumer<Flow.Subscriber<? super Event>, Throwable> handler =
    (subscriber, error) -> {
        callbackFailures.increment();
        logger.error("Subscriber callback failed: {}", subscriber, error);
    };

SubmissionPublisher<Event> publisher =
    new SubmissionPublisher<>(executor, 128, handler);
```

The handler does not replace the subscriber handling business errors itself. It is for exceptions escaping callbacks. Avoid throwing new exceptions from the handler or doing blocking work inside it.

### Publisher Errors and Subscriber Errors

- Producer hits a business error before submit: handle in the producer, without necessarily closing the publisher.
- Publisher must end the stream due to a terminal error: call closeExceptionally(error).
- Subscriber fails processing a single item: can record it, cancel the subscription, or apply its own policy.
- Subscriber callback throws an exception: SubmissionPublisher's exception handler receives the callback failure per implementation contract.

Do not call closeExceptionally for a single bad item if other items can still be processed and the publisher should stay alive.

## 13. Closing the Publisher and Terminating the Stream

SubmissionPublisher supports:

- **close():** stops accepting new items, delivers already-submitted items per lifecycle, then emits onComplete to subscribers.
- **closeExceptionally(error):** terminates the publisher with an error and notifies subscribers via onError.

After the publisher closes, do not submit/offer new items. Terminal callbacks may still be dispatched asynchronously after close is called; close returning does not mean every subscriber has finished processing at that moment.

### Lifecycle Example

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
SubmissionPublisher<Event> publisher =
    new SubmissionPublisher<>(executor, 128);

try {
    publisher.subscribe(subscriber);
    publisher.submit(firstEvent);
    publisher.submit(secondEvent);
} catch (RuntimeException error) {
    publisher.closeExceptionally(error);
    throw error;
} finally {
    if (!publisher.isClosed()) {
        publisher.close();
    }
    if (!publisher.awaitTermination(5, TimeUnit.SECONDS)) {
        System.err.println("Publisher did not terminate in time");
    }
    executor.shutdown();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
}
```

This snippet illustrates only the basic ordering. In a real application, stop producers first, call close, wait for publisher/subscribers to complete within a deadline, and only then shut down the executor used by the publisher. If closeExceptionally was already called, there is no need to send a normal close afterward.

### Await Termination

SubmissionPublisher provides status inspection methods such as isClosed, isTerminated, awaitTermination, and getClosedException. awaitTermination can be used in a shutdown coordinator to wait for the publisher to finish, with a timeout and interrupt handling.

### Separate Ownership of Publisher and Executor

If an executor is shared by multiple publishers or application components, the publisher only closes its own data stream. The executor owner is responsible for shutting down the pool after all shared components have stopped.

## 14. Complete Java 17 Example

The following example creates a publisher with buffer capacity 16 per subscriber, uses an explicit executor, and has a subscriber request one item after finishing the previous item.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class SubmissionPublisherDemo {
    record Event(int id, String payload) {}

    static final class PrintSubscriber implements Flow.Subscriber<Event> {
        private Flow.Subscription subscription;

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(Event event) {
            System.out.printf(
                "%s received %s%n",
                Thread.currentThread().getName(),
                event
            );
            process(event);
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            error.printStackTrace();
        }

        @Override
        public void onComplete() {
            System.out.println("subscriber completed");
        }

        private static void process(Event event) {
            // Replace with application processing.
        }
    }

    public static void main(String[] args) throws InterruptedException {
        AtomicInteger sequence = new AtomicInteger();
        ThreadFactory factory = task ->
            new Thread(task, "flow-worker-" + sequence.incrementAndGet());
        ExecutorService executor = Executors.newFixedThreadPool(2, factory);

        SubmissionPublisher<Event> publisher =
            new SubmissionPublisher<>(executor, 16);

        try {
            publisher.subscribe(new PrintSubscriber());

            for (int i = 0; i < 100; i++) {
                int lag = publisher.submit(new Event(i, "payload-" + i));
                System.out.println("estimated lag = " + lag);
            }
        } finally {
            publisher.close();
            if (!publisher.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Publisher did not terminate in time");
            }
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

The example above is a self-contained compilable Java 17 file. The subscriber only requests the next item after process finishes, so demand reflects sequential processing capacity. The producer can block in submit if the subscriber buffer fills.

Note: Executors.newFixedThreadPool uses a work queue without a bounded capacity. This example clearly illustrates the API and lifecycle, though in production you must account for the executor queue too. A bounded subscriber buffer does not automatically make every queue layer in the application bounded.

### If the Subscriber Processes Asynchronously

If onNext merely submits work to another executor and requests immediately, demand only limits how many callbacks are handed off, not how many downstream operations remain unfinished. In that case, use a semaphore/bulkhead or a subscriber adapter that requests more only when operations actually complete.

## 15. Example: offer with Drop Policy for Slow Subscribers

For telemetry data where partial loss is acceptable, producers can choose offer and record drop counts:

```java
AtomicLong dropped = new AtomicLong();

int lag = publisher.offer(
    metric,
    (subscriber, item) -> {
        dropped.incrementAndGet();
        return false;
    }
);

if (lag < 0) {
    logger.warn("Metric dropped for at least one subscriber");
}
```

The drop handler is called with the subscriber whose buffer could not accept the item. Return false to drop the item for that subscriber. Other subscribers can still receive the item if their buffers have space.

For critical data, a drop policy must be replaced with backpressure, a durable queue, or explicit failure. Do not use offer and ignore negative results.

### Controlled Offer Retry

Returning true from the drop handler requests a retry. Only do so when the consumer is likely to free capacity soon and retries are bounded:

```java
int lag = publisher.offer(
    event,
    50,
    TimeUnit.MILLISECONDS,
    (subscriber, item) -> shouldRetryOnce(subscriber)
);
```

The drop handler may be invoked multiple times during retries. If policy requires retrying at most once, track attempts appropriately; do not create an infinite retry loop. Under heavy load, use thread-safe counters/policies and avoid blocking the handler.

## 16. Observing SubmissionPublisher

SubmissionPublisher provides useful estimation/inspection methods:

| Method | Information |
| --- | --- |
| getNumberOfSubscribers() | Current number of subscribers |
| getMaxBufferCapacity() | Maximum capacity of each subscriber buffer per publisher |
| estimateMaximumLag() | Estimated maximum lag across subscribers |
| estimateMinimumDemand() | Estimated minimum demand across subscribers |
| hasSubscribers() | Whether any subscribers are registered |
| isClosed() | Whether the publisher is closed |
| isTerminated() | Whether the publisher has fully terminated |
| getClosedException() | Error used to close the publisher abnormally, if any |

Estimate values are approximate and may change immediately after reading due to concurrent publisher/subscriber activity. Do not use them as exact accounting figures or for correctness decisions requiring atomic snapshots.

### Metrics to Record Yourself

- Submit and offer counts;
- Submit block count and block duration;
- Drop count by subscriber and reason;
- onNext, onError, and onComplete callback counts;
- Callback duration and callback failures;
- Demand/prefetch per subscriber;
- Estimated subscriber buffer lag;
- Executor active count, queue size, completed tasks, and rejections;
- Current subscriber count and subscription lifetime.

### Do Not Use Subscriber Objects as Metric Labels

Subscriber objects can create high cardinality or lack stable identifiers. Assign explicit subscriber IDs/roles in adapters and use finite labels such as analytics, audit, dashboard, or sink.

## 17. Executor Queue Is a Second Buffer

SubmissionPublisher has a buffer per subscriber, yet callback dispatch also needs an Executor. If the executor uses a ThreadPoolExecutor with its own queue, the system has another buffering layer:

```mermaid
flowchart LR
    P["SubmissionPublisher"] --> B["Per-subscriber buffer"]
    B --> Q["Executor work queue"]
    Q --> W["Executor worker"]
    W --> C["Subscriber callback"]
```

Therefore, total memory budget is not just the subscriber buffers:

\[
total\ buffered\ work \approx
\sum subscriber\ buffers + executor\ queue + downstream\ queues
\]

This is an estimation model, not an exact byte formula. Account for payload size, object overhead, and the number of queues at each stage.

### Fixed Thread Pools Have Unbounded Queues

Executors.newFixedThreadPool(n) bounds the number of workers, but uses a work queue with very large capacity. If dispatch tasks are submitted faster than workers execute them, that queue can still accumulate.

If a bounded executor is needed, design the ThreadPoolExecutor, queue capacity, and rejection policy alongside how SubmissionPublisher dispatches callbacks. Rejection can break the dispatch path or subscriber lifecycle; do not pick AbortPolicy/CallerRunsPolicy mechanically. Test overload on the exact JDK/runtime and real workloads.

### CallerRunsPolicy Has Trade-Offs

CallerRunsPolicy can make the task-submitting thread execute the callback when the pool is overloaded. That creates feedback by slowing down the submitter, though callbacks can run on the producer thread and cause blocking/reentrancy. Use it only if the caller thread is allowed to run subscriber callbacks and semantics have been tested.

### Avoid Deadlocks from Shared Pools

If producers block in submit on a pool while subscriber callbacks need workers from that same pool to drain buffers, a small pool can starve. Separate producers from the dispatch pool or use offer/pull-source backpressure so dispatch workers are never blocked.

## 18. Integrating SubmissionPublisher into a Pipeline

SubmissionPublisher works well as a bridge between Java producers and a group of asynchronous consumers within the same process:

```mermaid
flowchart LR
    S["Source adapter"] --> P["SubmissionPublisher"]
    P --> V["Validation subscriber"]
    P --> A["Analytics subscriber"]
    V --> DB["Database sink"]
    A --> M["Metrics sink"]
```

### Using as Internal Fan-Out

One source can emit events to multiple branches: validation, analytics, notification, or monitoring. Each branch has its own demand and buffer. Decide which branch is allowed to backpressure the entire producer and which branches are allowed to drop.

### Using with Processors

Flow.Processor can receive items from upstream, transform them, and emit downstream. When building a processor, forward demand and cancellation properly; do not simply call unbounded submit on a SubmissionPublisher because that can introduce new queues and lose end-to-end backpressure across the graph.

### When to Use a Broker Instead of SubmissionPublisher?

| Requirement | SubmissionPublisher | Durable Broker/Log |
| --- | --- | --- |
| Fan-out within a single JVM | Suitable | May be too heavy |
| Async callbacks and demand | Built-in Flow API | Depends on client/connector |
| Replay after restart | No built-in retention | Has retention/offsets |
| Time-independent consumers | Unsuitable if subscriber did not exist at emission | Suitable |
| Cross-process distribution | No | Yes |
| Durable acknowledgment | Not provided out of the box | Usually has ack/commit mechanisms |
| In-process backpressure | Has demand and buffers | Depends on broker/client |

SubmissionPublisher is an in-process tool. It does not replace a message broker when durability, replay, partition ownership, or cross-process communication is required.

## 19. Common Design Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Treating SubmissionPublisher as an event store | New subscribers cannot replay history | Use a durable log if replay is needed |
| Treating fan-out as competing consumers | Every subscriber gets items, increasing processing cost | Choose broadcast or work queue per semantics |
| Overly large buffers | Memory and queue wait increase | Size capacity by burst, latency, and payload |
| Bounding only subscriber buffers | Executor/downstream queues can still grow | Account for all buffering layers |
| Subscriber requests Long.MAX_VALUE yet processes slowly | Demand does not reflect true downstream capacity | Request by batch/processing completion |
| onNext calls long blocking I/O | Dispatch executor gets tied up | Separate I/O stages and bound in-flight work |
| Using submit on an event loop | Event loop can block | Offer/pull/pause or dedicated producer thread |
| Using offer and ignoring negative lag | Unobserved data loss | Drop counters, alerts, and explicit policies |
| Drop handler retries infinitely | CPU spins while buffer stays full | Bounded retries or return false |
| Direct executor in production | Callbacks run on caller thread | Use appropriate dispatch executor |
| Bounded executor without testing rejection | Callback dispatch may be rejected | Test saturation and design rejection handling |
| Shutting down executor right after close | Terminal callbacks have not finished running | Close, await publisher, then shut down executor |
| Using closeExceptionally for a single item failure | Entire stream terminates | Handle item errors separately if stream continues |
| Not monitoring slow subscribers | One branch stalls the publisher | Lag/demand metrics and workload isolation |

## 20. Testing Buffers and Backpressure

Tests should simulate fast subscribers, slow subscribers, and non-requesting subscribers:

| Scenario | What to Verify |
| --- | --- |
| One subscriber requesting item by item | Never emits beyond demand |
| Subscriber requesting in batches | Batches are honored and replenished on time |
| Subscriber not requesting | Buffer grows up to limit; submit/offer follow semantics |
| One slow subscriber, one fast subscriber | Different lag/demand; offer drops only the slow branch |
| submit when buffer is full | Producer waits for capacity without blocking critical threads |
| offer when buffer is full | Drop handler is called and drop metric increments |
| close with pending items | Submitted items are handled per lifecycle before terminal signal |
| closeExceptionally | Subscribers receive terminal error |
| Subscriber callback throws exception | Exception handler logs and subscription follows contract |
| Executor saturation | Rejection/dispatch behavior is tested |
| Cancel subscription | Subscriber receives no more items after cancellation takes effect |

### Checking Demand

Use a test subscriber that tracks received count and requested count. Before each new request, verify received count has not exceeded allocated demand. Run tests across multiple submits and multiple subscribers.

### Checking Per-Subscriber Drops

Create two subscribers: A continuously requests, B does not request. Emit multiple items with offer. Verify A continues receiving items while the drop handler is called for B when B's buffer fills. Do not check only offer's return value; record drops per subscriber inside the handler.

### Checking Shutdown

After close, wait for awaitTermination within a timeout. Verify onComplete/onError is received exactly once per lifecycle and the executor stays alive until callbacks finish.

## 21. Self-Check Exercises

**Question 1.** SubmissionPublisher has three subscribers. Does each subscriber receive the same items, or does the publisher split items into three groups?

*Answer:* Each current subscriber receives the same items via broadcast/fan-out. This is not a competing-consumer queue.

**Question 2.** A subscriber does not call request. What happens when its buffer fills?

*Answer:* submit can wait for capacity; offer can invoke the drop handler and discard the item for that subscriber. Other subscribers have their own buffers.

**Question 3.** Why is bounding maxBufferCapacity insufficient to bound total memory?

*Answer:* The executor may have its own work queue; subscriber callbacks can create downstream queues/requests. All buffering layers must be accounted for.

**Question 4.** When should you use submit vs. offer?

*Answer:* Use submit when producers can block safely and drops are unwanted; use offer when non-blocking/timeout control is needed with an explicit drop policy.

**Question 5.** Why should you avoid using a direct executor for subscriber callbacks in production?

*Answer:* Callbacks can run directly on the producer/subscribe thread, losing asynchrony, blocking callers, and causing reentrancy.

**Question 6.** Is it safe to close the publisher and immediately shut down the executor?

*Answer:* Not necessarily. onNext/onComplete/onError callbacks may still be dispatching. Wait for the publisher to terminate before shutting down the executor it uses.

## Key Takeaways

SubmissionPublisher emits data in broadcast fashion and maintains a separate buffer for each subscriber. Subscription demand controls how many items the publisher may emit; the Executor dispatches callbacks; buffers absorb temporary speed mismatches. These three components have distinct roles and cannot replace one another.

Choose submit when producers can wait for capacity; choose offer when a measured drop/timeout policy is defined. Monitor subscriber lag, minimum demand, callback duration, drop counts, and executor queues. When one subscriber is slow, decide whether that branch is permitted to slow down the producer or needs isolation. Close the publisher, wait for callbacks to finish, and only then shut down the executor. For durability, replay, or cross-process delivery, use an appropriate broker/log instead of treating SubmissionPublisher as a message store.
