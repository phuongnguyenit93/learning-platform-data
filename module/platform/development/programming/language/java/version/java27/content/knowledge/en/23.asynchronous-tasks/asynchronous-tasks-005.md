# Flow, Publisher, Subscriber, and Backpressure

When building an asynchronous system, an event stream can be produced faster than a receiver can process it: a notification service emits thousands of events per second while a data writer handles only a few hundred. If data is pushed without bounds, queues grow, latency spikes, and memory runs out. Conversely, blocking the entire system indiscriminately reduces throughput or creates bottlenecks.

**Backpressure** is the mechanism by which a consumer signals **how many items it is still able to receive**, allowing the producer to control further delivery.

In Java 27, the `java.util.concurrent` package provides **`Flow`**, the standard demand-driven publish–subscribe model scoped per subscription. The four core interfaces are:

- `Flow.Publisher<T>`: source emitting items of type `T`.
- `Flow.Subscriber<T>`: consumer receiving items and lifecycle signals.
- `Flow.Subscription`: link between publisher and subscriber accepting `request(n)` or `cancel()`.
- `Flow.Processor<T,R>`: acts both as a subscriber receiving `T` and a publisher emitting `R`.

`SubmissionPublisher<T>` is a built-in implementation for publishing data asynchronously, maintaining an independent buffer per subscriber. This API has been available since Java 9 and remains officially supported in Java 27; the examples below **do not use preview features or deprecated APIs**.

## 1. The problem: producer faster than consumer

Suppose an order-management system receives data:

```text
Producer: 1,000 events / second
Consumer:   100 events / second
Delta:      900 events / second accumulating without throttling
```

A queue growing by 900 items per second accumulates roughly 54,000 items in just one minute. This is an illustrative calculation; in real systems, item size and storage layout also determine memory consumption.

There are several strategies:

| Strategy | Behavior | When to consider |
|---|---|---|
| Slow down or pause producer | Producer waits until capacity exists | No data loss allowed and producer can slow down |
| Bounded buffer | Absorbs temporary rate mismatches | Bursty load within resource bounds |
| Policy-based dropping | Drops certain items under overload | Loss-tolerant events, such as non-critical telemetry |
| Persist to durable queue | Retains data across crashes and restarts | Requires retries, durability, or distribution |
| Reject/throttle incoming requests | Caps accepted workload | Downstream is already saturated |

`Flow` provides a **demand-throttling protocol**; it does not automatically provide persistence, retries, cross-network acknowledgments, or *exactly-once* processing. Those requirements must be designed at the business layer or with an appropriate storage system.

## 2. Four roles in Flow

```mermaid
flowchart LR
    P["Publisher<T>"] -->|"onSubscribe(subscription)"| S["Subscriber<T>"]
    P -->|"onNext(item) when demand exists"| S
    P -->|"onComplete / onError"| S
    S -->|"request(n), cancel()"| SUB["Subscription"]
    SUB -. "Throttles publisher" .-> P
```

This is a conceptual diagram. `Subscription` is normally provided by the publisher and represents **one specific subscription relationship**, not a global counter shared across all subscribers.

### Flow.Publisher<T>

The `Publisher` interface has one primary method:

```java
void subscribe(Flow.Subscriber<? super T> subscriber);
```

When a subscription is accepted, the publisher notifies the subscriber via `onSubscribe(subscription)`. A publisher may support a single subscriber or multiple subscribers depending on its implementation contract. The `Publisher` name alone does not tell you whether it replays past data, shares a stream, or creates a fresh stream per subscription.

### Flow.Subscriber<T>

A subscriber receives four callback methods:

```java
void onSubscribe(Flow.Subscription subscription);
void onNext(T item);
void onError(Throwable error);
void onComplete();
```

For a valid subscription:

1. `onSubscribe` is delivered before any other signal.
2. `onNext` delivers data items **only when valid demand exists**.
3. Upon normal completion, the subscriber receives `onComplete`.
4. Upon an unrecoverable publisher/subscription protocol error, the subscriber receives `onError`.
5. `onError` and `onComplete` are **mutually exclusive terminal signals**; no further `onNext` arrives on that subscription after a terminal signal.

Callbacks for **a single subscription** are invoked sequentially without overlapping. However, two distinct subscriptions may execute concurrently on different threads: never assume unsynchronized shared mutable state is safe across subscriptions.

### Flow.Subscription

```java
void request(long n);
void cancel();
```

`request(n)` adds `n` units of demand, while `cancel()` requests stopping signals. Demand is tracked per subscription, so slow and fast subscribers need not have the same pending item counts.

### Flow.Processor<T,R>

```java
interface Flow.Processor<T, R>
        extends Flow.Subscriber<T>, Flow.Publisher<R> {}
```

A processor can transform, filter, validate, or aggregate data and emit results to downstream subscribers. It must respect **backpressure in both directions**: receiving from upstream and delivering downstream.

## 3. Lifecycle of a subscription

A typical interaction sequence:

```text
Subscriber                        Publisher / Subscription
    |                                        |
    |---- subscribe(subscriber) ------------>|
    |<--- onSubscribe(subscription) ---------|
    |---- request(2) ----------------------->|
    |<--- onNext(event-1) -------------------|
    |<--- onNext(event-2) -------------------|
    |---- request(1) ----------------------->|
    |<--- onNext(event-3) -------------------|
    |<--- onComplete() ----------------------|
```

After `request(2)`, the publisher is permitted to deliver at most **two** data items on that subscription if no prior demand existed. A subsequent `request(1)` adds one more unit of demand.

Distinction between **data signals** and **terminal signals**:

- `onNext(item)` consumes one unit of demand.
- `onComplete()` or `onError(error)` is a terminal signal, not a data item.
- A stream may terminate after fewer items than requested; `request(10)` does not force the publisher to synthesize 10 items.
- In buffered implementations, items may already sit in the buffer without being delivered to `onNext` until demand arrives.

The timeline above illustrates logical ordering, without promising which thread invokes callbacks. `SubmissionPublisher` uses an `Executor` to deliver signals asynchronously.

## 4. Demand: rules for request(n)

`Flow.Subscription.request(long n)` adds to unfulfilled demand.

```java
subscription.request(1);  // Allows one new onNext
subscription.request(4);  // Adds four more units of demand
```

Total generated demand here is 5 before subtracting delivered items. Once a consumer finishes processing an item, it can request more.

### Condition that n must be positive

```java
subscription.request(0);  // Invalid
subscription.request(-1); // Invalid
```

By contract, `n <= 0` triggers an `onError` signal with `IllegalArgumentException`. Do not use `request(0)` as a way to "pause": to temporarily stop receiving items, simply **do not request more demand**, or cancel the subscription if data is no longer needed.

### Demand can be requested in batches

```java
final class BatchSubscriber implements Flow.Subscriber<String> {
    private Flow.Subscription subscription;
    private int remaining;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        this.remaining = 4;
        subscription.request(4);
    }

    @Override
    public void onNext(String item) {
        process(item); // Assumed synchronous business method.
        if (--remaining == 0) {
            remaining = 4;
            subscription.request(4);
        }
    }

    @Override
    public void onError(Throwable error) {
        report(error); // Assumed application method.
    }

    @Override
    public void onComplete() {
        finish(); // Assumed application method.
    }
}
```

The subscriber opens an initial demand window of 4 and requests 4 more after every 4 processed items. This contract lets the publisher know the bound on expected items, though it is **not a fixed end-to-end memory guarantee** if the publisher pre-generates data or other buffering layers exist.

`subscription.request(Long.MAX_VALUE)` may be used to signal effectively unbounded demand. This fits cases where the consumer is fast enough or bounded elsewhere, though it gives up demand throttling at that subscriber layer.

## 5. Backpressure is not the same as a buffer

These two mechanisms are related but distinct:

- **Demand:** number of items requested by a subscriber and not yet delivered.
- **Buffer:** memory holding items accepted by the publisher but not yet delivered or processed.

For example, suppose a publisher has a maximum buffer of 4 items and the subscriber has not yet called `request`:

```text
Publisher tries to emit: E1, E2, E3, E4, E5
Buffer for subscriber: [E1, E2, E3, E4]
Subscriber demand: 0
E5: must wait, be rejected, or dropped per publisher policy
```

When the subscriber calls `request(2)`, the publisher can deliver E1 and E2, freeing space in the buffer. How E5 is handled depends on the publishing API and policy (`submit`, `offer`, timeout, drop handler, etc.).

Do not confuse two different "4"s:

- `request(4)` is the **demand amount**.
- `maxBufferCapacity = 4` is the **intended maximum buffer capacity** per subscriber in `SubmissionPublisher`. Actual capacity may be rounded up per implementation rules.

Thus, `request(n)` does not automatically expand the buffer to `n`; conversely, configuring a large buffer does not mean a subscriber agreed to receive that many `onNext` calls without demand.

## 6. SubmissionPublisher: a built-in publisher in Java

`SubmissionPublisher<T>` implements `Flow.Publisher<T>` for asynchronous data publishing.

```java
import java.util.concurrent.SubmissionPublisher;

try (var publisher = new SubmissionPublisher<String>()) {
    // Register subscriber before emitting data.
    publisher.subscribe(subscriber);

    publisher.submit("EVENT-001");
    publisher.submit("EVENT-002");
    publisher.close();
}
```

In this example, `subscriber` is an already-created `Flow.Subscriber<String>`.

Key points to remember:

- `SubmissionPublisher` delivers items to **currently subscribed** subscribers.
- Each subscriber has its own buffer; a slow subscriber can apply backpressure to the publisher depending on the publishing method.
- `submit` publishes to current subscribers and **may block the calling thread** when a subscriber's buffer is full.
- `SubmissionPublisher` does not automatically retain events to replay to later subscribers.
- Never call `submit(null)`; a `null` item throws `NullPointerException`.
- `close()` emits normal completion and prevents further submissions; `closeExceptionally(error)` emits an error signal.
- Callbacks are delivered asynchronously via the `Executor` used by the publisher.

### Explicit Executor and buffer capacity

```java
import java.util.concurrent.Executors;
import java.util.concurrent.SubmissionPublisher;

try (var deliveryExecutor = Executors.newFixedThreadPool(2);
     var publisher = new SubmissionPublisher<String>(
         deliveryExecutor, 16
     )) {
    // Register subscribers and emit data...
}
```

This constructor specifies the executor used **for delivering signals to subscribers** and sets the buffer capacity. Do not assume thread count should equal subscriber count; sizing depends on consumption rate, whether callbacks block for long, and application load.

The no-arg constructor typically uses `ForkJoinPool.commonPool()` and `Flow.defaultBufferSize()`. That default is convenient, though not necessarily optimal for callbacks doing heavy blocking I/O. If consumers perform slow I/O, consider separating processing layers and using an executor with a clear lifecycle.

## 7. Standalone runnable example: two subscribers with different demand

The following program has one publisher and two subscribers:

- The first subscriber processes one item at a time with `request(1)`.
- The second subscriber requests in batches via `request(2)`.
- The producer emits five events.
- `CompletableFuture` acts as a signal verifying **each subscriber truly finished**, rather than assuming `publisher.close()` means all callbacks have completed.

Save the code below as `FlowDemandDemo.java`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class FlowDemandDemo {

    record Event(int id, String code) {}

    record Result(String subscriberName, List<String> codes) {}

    static final class CollectingSubscriber implements Flow.Subscriber<Event> {
        private final String name;
        private final int batchSize;
        private final List<String> codes = new ArrayList<>();
        private final CompletableFuture<Result> finished =
            new CompletableFuture<>();

        private Flow.Subscription subscription;

        CollectingSubscriber(String name, int batchSize) {
            if (batchSize <= 0) {
                throw new IllegalArgumentException("batchSize must be positive");
            }
            this.name = name;
            this.batchSize = batchSize;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(batchSize);
        }

        @Override
        public void onNext(Event item) {
            codes.add(item.code());

            // Request the next batch only after processing the current batch.
            if (codes.size() % batchSize == 0) {
                subscription.request(batchSize);
            }
        }

        @Override
        public void onError(Throwable error) {
            finished.completeExceptionally(error);
        }

        @Override
        public void onComplete() {
            finished.complete(new Result(name, List.copyOf(codes)));
        }

        CompletableFuture<Result> result() {
            return finished;
        }
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newFixedThreadPool(2);
             var publisher = new SubmissionPublisher<Event>(executor, 8)) {

            var oneByOne = new CollectingSubscriber("one-by-one", 1);
            var batchTwo = new CollectingSubscriber("batch-two", 2);

            publisher.subscribe(oneByOne);
            publisher.subscribe(batchTwo);

            for (int id = 1; id <= 5; id++) {
                publisher.submit(new Event(id, "E-" + id));
            }

            publisher.close(); // Sends completion signal; does not wait for callbacks.

            // Wait for EACH subscriber's onComplete() callback.
            Result first = oneByOne.result().get(5, TimeUnit.SECONDS);
            Result second = batchTwo.result().get(5, TimeUnit.SECONDS);

            System.out.println(first.subscriberName() + ": " + first.codes());
            System.out.println(second.subscriberName() + ": " + second.codes());
        }
    }
}
```

Run with JDK 27:

```shell
javac --release 27 FlowDemandDemo.java
java FlowDemandDemo
```

Expected output:

```text
one-by-one: [E-1, E-2, E-3, E-4, E-5]
batch-two: [E-1, E-2, E-3, E-4, E-5]
```

Both subscribers receive items in **emission order** on their respective subscriptions. Although callbacks for the two subscribers may run on different threads, `List.copyOf(codes)` is created only once `onComplete` arrives. `CompletableFuture.get` gives `main` a synchronization point to read completed results.

Practice notes:

1. `subscribe` is called **before** the producer emits data. This is essential when using `SubmissionPublisher` for non-replayed streams.
2. Each subscriber manages its own `subscription` and `request`; the publisher does not guess processing capacity.
3. Output data is collected into each subscriber's own `ArrayList`, never shared between the two.
4. `onComplete` and `onError` complete the future in two distinct ways.
5. `get(5, TimeUnit.SECONDS)` only limits the caller's wait time. If a real system could hang, add suitable timeout, cancellation, and cleanup strategies.

This is a functional example, not a benchmark, and it does not assert that events were durably written to a database.

## 8. submit and offer: wait or allow data loss?

`SubmissionPublisher` provides two API groups with different overload behavior.

### submit(item): wait for buffer space

```java
int lagEstimate = publisher.submit(event);
```

`submit` publishes an item to each current subscriber and may **block uninterruptibly** when any subscriber's buffer is full. The return value is an **estimate** of maximum queue lag across subscribers, not an ACK that data was durably stored or callbacks finished.

If an application must not drop data, `submit` can fit a clearly bounded processing flow. Still, it does **not** turn the publisher into a durable queue, nor does it offer a built-in timeout while waiting for space.

### offer(item, onDrop): may drop items

```java
int status = publisher.offer(
    event,
    (subscriber, droppedItem) -> {
        System.err.println("Overloaded; dropping event " + droppedItem);
        return false; // Do not retry on this offer attempt.
    }
);

if (status < 0) {
    System.err.println("A subscriber missed the event");
}
```

Here `event` and `publisher` are existing variables of compatible types.

Per the API:

- `offer` attempts to deliver the item, possibly dropping it for **one or more subscribers** if resources are insufficient.
- `onDrop` is invoked when an item cannot be delivered due to resource limits.
- If the handler returns `true`, the implementation **retries once**; success on retry is not guaranteed.
- If it returns `false`, no retry happens during that `offer`.
- A negative return value represents **the number of failed deliveries** (negated); a non-negative result estimates maximum lag.

Never assume dropped items are unimportant. Systems need an explicit policy: discard non-critical telemetry, retry elsewhere, offload to a durable queue, or surface an error to the caller.

### offer with timeout

```java
int status = publisher.offer(
    event,
    200,
    TimeUnit.MILLISECONDS,
    (subscriber, droppedItem) -> false
);
```

This overload waits for resources up to the supplied timeout, or until the calling thread is interrupted, and may then invoke the drop handler. It is useful when producers need to **bound blocking time** caused by a slow subscriber. Retry and durability policies must still be designed separately.

| API | When buffer is full | Can items be lost? | When to use |
|---|---|---|---|
| `submit(item)` | Waits for resources | Not intentionally dropped for full buffer; other errors still possible | No automatic drops allowed and producer may wait |
| `offer(item, onDrop)` | May invoke handler and drop item | Yes | Load shedding via drop policy is acceptable |
| `offer(item, timeout, unit, onDrop)` | Waits up to limit then handles drop | Yes | Need to bound producer wait time |

**Note:** drop handlers should not perform slow or deadlock-prone work. API documentation notes that other publisher calls may block while the handler is executing.

## 9. Multiple subscribers: independent demand and buffers

With a `SubmissionPublisher<T>`, items go to subscribed subscribers, yet **each subscriber has its own buffer and demand**.

```text
                 +--> Subscriber A: request(10), fast processing
Publisher -------|
                 +--> Subscriber B: request(1), slow processing
```

When B has zero demand and B's buffer fills up:

- `submit` can block the producer even though A processes quickly.
- `offer` may drop the item for B while A still receives it.
- A single global `lag` estimate is insufficient to tell how many items each subscriber finished.

Therefore, in broadcast fan-out, decide explicitly **whether the slowest subscriber is allowed to throttle the entire producer**. If downstream consumers have differing service levels, separating publishers or adding dedicated queues/pipelines may be better.

### Hot publishers and late subscription

A standard `SubmissionPublisher` delivers only items **emitted while a subscriber is subscribed**. Latecomers do not automatically receive history.

```java
publisher.submit("before-subscribe");

publisher.subscribe(subscriber);

publisher.submit("after-subscribe");
```

Do not expect the subscriber to receive `"before-subscribe"`. The `Flow.Publisher` interface itself **does not require** every implementation to be "hot"; a custom publisher can create an independent stream per subscriber upon receiving demand. Always check the specific implementation's contract.

If business logic requires history replay, durability across restarts, or resuming from offsets, `SubmissionPublisher` alone is not enough.

## 10. Processor: both Subscriber and Publisher

A `Flow.Processor<T,R>` builds transformation pipelines:

```text
Publisher<String>
       |
       v
Processor<String, String>   (normalizes data)
       |
       v
Subscriber<String>          (records results)
```

The illustrative example below extends `SubmissionPublisher<String>` to reuse downstream publishing mechanics:

```java
import java.util.Locale;
import java.util.concurrent.Executor;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

final class UppercaseProcessor extends SubmissionPublisher<String>
        implements Flow.Processor<String, String> {

    private Flow.Subscription upstream;

    UppercaseProcessor(Executor executor) {
        super(executor, 8);
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        upstream = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(String item) {
        try {
            // submit may wait if downstream has no buffer space.
            submit(item.toUpperCase(Locale.ROOT));
            upstream.request(1);
        } catch (RuntimeException error) {
            upstream.cancel();
            closeExceptionally(error);
        }
    }

    @Override
    public void onError(Throwable error) {
        closeExceptionally(error);
    }

    @Override
    public void onComplete() {
        close();
    }
}
```

This processor:

1. Requests one item from upstream.
2. When `onNext` arrives, uppercases the item.
3. Emits the transformed item downstream via `submit`.
4. Requests the next item only after `submit` returns.
5. Propagates `onError`/`onComplete` downstream.

Subtle note: `submit` returns once the publisher has **accepted/enqueued the item for asynchronous delivery**, not once downstream has finished processing it. A processor may need a deeper demand policy if stricter **end-to-end bounds** than a simple buffer are required.

This snippet is an illustrative processor, not a production implementation for all scenarios. Real systems must guard against duplicate subscriptions, concurrent emissions, bidirectional cancellation, executor dependencies, and downstream subscriber departures, especially while `submit` blocks. It is also good practice to attach **downstream subscribers first** before subscribing the processor upstream if avoiding dropped initial events matters.

## 11. Normal completion, error completion, and subscription cancellation

Three event groups are often confused:

| Event | Who initiates? | Meaning |
|---|---|---|
| `onComplete()` | Publisher | Stream ended normally |
| `onError(Throwable)` | Publisher | Stream/subscription ended with an error |
| `cancel()` | Subscriber via `Subscription` | No longer wishes to receive signals on this subscription |

### close() and closeExceptionally()

```java
publisher.close(); // Normal completion

// Or:
publisher.closeExceptionally(
    new IllegalStateException("Data source unavailable")
);
```

`SubmissionPublisher.close()` informs the publisher to accept no more items and arranges to send `onComplete` to current subscribers. **It does not wait for all subscribers to finish running `onComplete` before returning**. Similarly, `closeExceptionally` triggers error delivery without guaranteeing callbacks have completed when it returns.

If callers need to know when subscribers finish, expose a separate observation mechanism: a `CompletableFuture`, a latch, or an explicit completion contract.

### cancel() is best-effort

```java
subscription.cancel();
```

`cancel` requests stopping delivery to that subscriber, though already-scheduled callbacks may still run. By contract, a cancelled subscription **is not guaranteed to receive `onComplete` or `onError`**. Thus, never build a future that completes only in `onComplete` and assume it will always complete after `cancel`.

A subscriber capable of cancelling proactively should complete its own application-level "cancelled" state rather than holding resources waiting forever for a terminal signal.

### Errors inside onNext

If `Subscriber.onNext` throws an exception, `SubmissionPublisher` may **cancel** that subscription; never assume the subscriber will always receive `onError` afterward to handle the exception its own callback threw.

Therefore, when a subscriber interacts with databases, malformed payloads, or fallible logic, handle errors directly inside `onNext`, report error status to your application's observability layer, and consider cancelling the subscription. Do not treat `onError` as a `catch` block wrapping consumer exceptions.

## 12. Managing lifecycle and results with CompletableFuture

`Flow` models **multiple items over time**, whereas `CompletableFuture<T>` models **a single final result that may arrive later**. The two APIs often complement each other:

```java
final class CountingSubscriber implements Flow.Subscriber<String> {
    private Flow.Subscription subscription;
    private long count;

    private final CompletableFuture<Long> completed =
        new CompletableFuture<>();

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(String item) {
        count++;
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        completed.completeExceptionally(error);
    }

    @Override
    public void onComplete() {
        completed.complete(count);
    }

    CompletableFuture<Long> completed() {
        return completed;
    }
}
```

`count` is updated inside sequential callbacks of **one subscription**, then published via `CompletableFuture.complete`. Callers can use `completed().get(timeout, unit)` to wait and handle failures explicitly.

If a subscriber can cancel itself, extend the completion contract to handle the cancellation path; if a callback fails internally, propagate that error to the future or another error handler to avoid hanging the future forever.

### SubmissionPublisher.consume: the simple case

When a consumer only needs to process each item without writing all four callbacks, `SubmissionPublisher.consume(Consumer)` offers a convenience method:

```java
import java.util.concurrent.SubmissionPublisher;

try (var publisher = new SubmissionPublisher<String>()) {
    var finished = publisher.consume(System.out::println);

    publisher.submit("A");
    publisher.submit("B");
    publisher.close();

    finished.join(); // Wait for consumption to finish or throw an error.
}
```

`consume` returns a `CompletableFuture<Void>` reflecting the consumer's outcome. This is a handy API, though **it does not demonstrate user-controlled per-item demand strategies**. When custom batching, timeouts, cancellation, or specialized backpressure are needed, implement `Flow.Subscriber` with its own contract.

## 13. How Flow differs from Stream, CompletableFuture, and virtual threads

Although they all deal with "data" or "asynchrony," these APIs serve different purposes:

| Tool | Model | Best-suited problem |
|---|---|---|
| `java.util.stream.Stream<T>` | Pull-based data-processing pipeline executed on terminal op | Filtering, transforming, aggregating a data source |
| `CompletableFuture<T>` | Single value or error completing later | Combining results of asynchronous calls |
| `Flow.Publisher<T>` | Multi-item stream over time, demand-throttled | Streaming events or async data with backpressure |
| `Thread` / virtual threads | Task execution unit | Running blocking logic, coordinating work and I/O |
| Bounded queue | Container and producer/consumer coordination | Buffering data and capping waiting items |

For example, a `Stream` can transform an existing `List` with `map`, `filter`, and `collect`. By contrast, `Flow` describes how **a source emits signals over time** and how a subscriber requests and receives them.

Virtual threads can run producers or consumers doing blocking I/O, yet they do not automatically provide the `request(n)` protocol; `Flow` and virtual threads solve **two different problems**. Many applications combine both when architecturally justified.

Do not confuse `java.util.stream.Stream` with `Flow.Publisher` merely because both process sequences of elements. They are not interchangeable by renaming types.

## 14. Flow in the modern HTTP Client

The Java HTTP Client (`java.net.http`) builds request/response data streaming on `Flow` interfaces:

- `HttpRequest.BodyPublisher` extends `Flow.Publisher<ByteBuffer>`.
- `HttpResponse.BodySubscriber<T>` extends `Flow.Subscriber<List<ByteBuffer>>`.

This is a real-world example showing `Flow` is not just for custom event demos. An HTTP body can be huge, requiring byte chunks to be delivered according to consumption demand to reduce memory pressure.

Custom `BodyPublisher` implementations must also obey HTTP Client contracts such as `contentLength()`, handling re-subscriptions on retries, and `ByteBuffer` lifecycles. Do not implement one manually just to send a short string; factories like `HttpRequest.BodyPublishers.ofString(...)` handle simple cases.

If using third-party reactive or streaming frameworks, verify whether they support `Flow` directly or require an adapter. Never assume every library with an interface named `Publisher` is binary-compatible with `Flow.Publisher`.

## 15. Choosing request, buffer, and executor sizes

There is no universal optimal batch size or buffer size for all systems. Choices depend on producer rate, consumer processing time, subscription count, item size, and loss tolerance.

### Batch size: request one by one or in groups?

`request(1)`:

- Easy to observe and establish boundaries after each item.
- Can increase demand-signaling overhead at high throughput.

`request(32)` or `request(64)`:

- Reduces `request` call frequency.
- Allows more items to be in flight simultaneously.
- Requires controlling item size and consumption capacity.

`request(Long.MAX_VALUE)`:

- Signals virtually unbounded demand.
- Fits cases where another pipeline layer bounds resources or the subscriber is truly ready to accept all items.
- Should not be used out of habit when backpressure is the actual goal.

### Buffers and total memory

With `SubmissionPublisher`, each subscriber has its own buffer. A rough estimate:

```text
Total buffer memory ≈ number of subscribers
                    × average buffer occupancy
                    × average size per item
```

That is only a coarse estimate; object overhead, metadata, external containers, and memory retained by callbacks all change real usage. When choosing `maxBufferCapacity`, remember actual capacity may be rounded up.

### Executor

The publisher's executor runs signal-delivery callbacks. When callbacks do long blocking I/O, a small platform pool can hurt multiple subscribers because delivery tasks compete for workers.

Measure and clarify:

- Are callbacks CPU-bound or blocking I/O?
- How many subscribers and publishers share the executor?
- Should heavy processing use a separate executor from signal delivery?
- Are locks or resources held inside `onNext` for too long?
- At application shutdown, who is responsible for closing publishers and executors?

A virtual-thread-based executor can be considered for suitable workloads, though never as an excuse to remove queue, memory, or downstream resource bounds. With `SubmissionPublisher`, always read callback contracts and observe real behavior.

## 16. Common mistakes and fixes

| Mistake | Consequence | Proper practice |
|---|---|---|
| Failing to call `request(n)` after `onSubscribe` | No `onNext` even when publisher has data | Request an appropriate positive count |
| Calling `request(0)` to pause | `onError(IllegalArgumentException)` | Stop requesting more; cancel if no longer needed |
| Always calling `request(Long.MAX_VALUE)` to "start stream" | Loses useful demand bounds | Use batches/windows matching processing speed |
| Using `submit` assuming it never blocks | Producer can stall when buffer fills | Use `offer` with timeout/policy when needed |
| Using `offer` while ignoring return code | Silent data loss for some subscribers | Track drop counts and define a policy |
| Assuming `close()` waits for all callbacks to finish | Reading results too early | Wait for subscriber completion via future/latch |
| Assuming `cancel()` always triggers `onComplete()` | Infinite wait | Manage cancelled state explicitly |
| Letting exceptions escape `onNext` expecting `onError` | Subscription may cancel without expected error hook | Catch and report errors inside callback |
| Increasing buffer endlessly for slow consumers | Out-of-memory risk; masks load problem | Cap buffers and throttle ingress |
| Assuming demand is global across multiple subscribers | One slow subscriber makes behavior unpredictable | Track demand and targets per subscription |
| Subscribing after producer already emitted items | Misses prior items in `SubmissionPublisher` | Subscribe beforehand or use dedicated replay |
| Treating `Flow` as a durable queue | No persistence across crashes/restarts | Use durable storage when required |
| Treating single-subscription sequential callbacks as global single-threading | Data races across subscriptions | Synchronize shared data or isolate state |
| Misconfiguring executor for workload | Slow callbacks stall signal delivery | Match executor, measure load, bound downstream |

### Abnormal conditions to test

1. Publisher closes immediately after `subscribe` before the subscriber sends demand.
2. Subscriber requests fewer items than total emitted.
3. Subscriber cancels after one item.
4. One slow subscriber and one fast subscriber share the same source.
5. Full buffer: `submit` waits or `offer` returns drop codes.
6. Consumer throws an error mid-stream.
7. Producer submits `null` or calls `submit` after `close`.
8. Application exits while subscribers are still unfinished.
9. Executor rejects tasks (`RejectedExecutionException`).
10. Multiple subscriptions or multiple publishers share state.

In asynchronous tests, avoid relying solely on `Thread.sleep` to infer completion; use synchronization signals or explicit futures with finite timeouts.

## 17. Practice exercises

### Exercise 1 — Per-item demand

Write a `Flow.Subscriber<Integer>` that calls `request(1)` in `onSubscribe`, prints each received number in `onNext`, and then calls `request(1)` again. With five values from 1 to 5, explain why the publisher may not invoke `onNext` five times before receiving corresponding demand.

### Exercise 2 — Batched requests

Change the subscriber in Exercise 1 to `request(3)` initially, requesting 3 more after every 3 processed items. With 8 items, explain why the last batch has only two items and when `onComplete` can arrive.

### Exercise 3 — Multiple subscribers

Create two subscribers with batch sizes 1 and 4. Use `SubmissionPublisher` to emit 10 items, wait for both `CompletableFuture`s to finish, and compare received lists. Why is execution order **between** the two subscribers not guaranteed to match even though order **within each** subscriber is preserved?

### Exercise 4 — Choosing an overload policy

A telemetry system tolerates dropping non-critical metrics under overload. Do you choose `submit` or `offer`? What information must be checked or recorded to track dropped volume?

### Exercise 5 — Zero-loss requirement

Payment events must be recoverable after a process crash. Why is `SubmissionPublisher` insufficient for this requirement even when using `submit`?

### Exercise 6 — Cancellation

A subscriber proactively calls `subscription.cancel()` after receiving three items. Can you assume it will immediately receive `onComplete`? If a caller is awaiting a `CompletableFuture`, what extra completion branch is needed?

### Exercise 7 — Processor

Create a `Flow.Processor<String, Integer>` transforming each string into its length. Why must the processor manage `request` from upstream rather than calling `downstream.onNext` unchecked?

### Suggested answers

**1.** `onNext` is delivered only while demand remains. Calling `request(1)` after processing each item maintains a demand of one.

**2.** `request(3)` does not require 3 full items before finishing; the publisher may complete normally when the source ends after delivering allowed items.

**3.** Callbacks per subscription are sequential, but the publisher may schedule tasks/threads independently across subscriptions, leading to non-deterministic interleaving.

**4.** `offer` with an appropriate drop handler or timeout. Monitor negative return counts, drop frequencies, affected subscribers, and business impact.

**5.** `SubmissionPublisher` mainly buffers in memory, not as a durable event log or commit/ack mechanism across restarts. Durable storage plus proper retry/idempotency design is required.

**6.** No; `cancel` is best-effort and need not emit a terminal callback. The application must track cancellation state and complete/cancel the future per its own contract.

**7.** A processor is both an upstream subscriber and a downstream publisher. It must honor demand in both directions and avoid overflowing buffers or violating downstream contracts.

## 18. Summary

`Flow` is Java 27's standard protocol for **asynchronous multi-item streams with demand control**. Its four interfaces—`Publisher`, `Subscriber`, `Subscription`, and `Processor`—cleanly separate emission sources, consumers, demand signaling, and transformation steps.

The core idea of backpressure is that **the subscriber explicitly requests item counts via `request(n)`**, rather than being forced to accept unbounded pushes. `SubmissionPublisher` adds per-subscriber bounded buffers and overload choices via `submit` or `offer`. However, `Flow` does not by itself provide persistence, retries, exactly-once delivery, or guarantees that all subscribers have finished when the publisher calls `close`.

When using `Flow` in projects, choose demand windows, buffer sizes, overload policies, executors, and completion signaling according to business contracts. Above all, test with slow subscribers and asynchronous failures rather than testing only when all items arrive instantaneously.

## References

- [Java SE 27 API — Flow](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Flow.html): flow-controlled components protocol, roles, and demand examples.
- [Java SE 27 API — Flow.Publisher](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Flow.Publisher.html): publisher contract and `subscribe`.
- [Java SE 27 API — Flow.Subscriber](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Flow.Subscriber.html): four callbacks and per-subscription sequential invocation guarantee.
- [Java SE 27 API — Flow.Subscription](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Flow.Subscription.html): `request(n)`, `cancel()`, and demand rules.
- [Java SE 27 API — Flow.Processor](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Flow.Processor.html): combining publisher/subscriber in pipelines.
- [Java SE 27 API — SubmissionPublisher](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/SubmissionPublisher.html): per-subscriber buffers, `submit`, `offer`, `close`, `consume`, and error policies.
- [Java SE 27 API — CompletableFuture](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html): coordinating completion signals and async error handling.
- [Java SE 27 API — HttpRequest.BodyPublisher](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublisher.html): `Flow.Publisher<ByteBuffer>` in HTTP Client.
- [Java SE 27 API — HttpResponse.BodySubscriber](https://docs.oracle.com/en/java/javase/27/docs/api/java.net.http/java/net/http/HttpResponse.BodySubscriber.html): `Flow.Subscriber<List<ByteBuffer>>` in HTTP Client.
- [Reactive Streams — Specification](https://www.reactive-streams.org/): rules for asynchronous stream processing with backpressure with which `Flow` aligns conceptually.
