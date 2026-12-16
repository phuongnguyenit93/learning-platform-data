# Creating a Processor as a Transformation Node and Connecting Stages

In the Java Flow API, a **Processor** acts as both a **Subscriber** to the preceding stage and a **Publisher** to the subsequent stage. It receives data from upstream, applies a transformation, and emits the results downstream. Therefore, a Processor is the central node for assembling a dataflow graph into multiple stages with explicit data types and responsibilities.

A protocol-compliant Processor does more than merely implement onNext. It must receive a Subscription from upstream, manage demand, propagate onError/onComplete signals, handle cancellation, and avoid emitting more items than downstream has requested. If the transformation is asynchronous, it must also bound the number of concurrent tasks and pending results.

This lesson builds mapping and filtering Processors, connects multiple stages into a pipeline, and explains backpressure across the graph, ordering, errors, and cancellation. The Java 17 example uses Flow.Processor, SubmissionPublisher, and a final subscriber to run a multi-stage pipeline.

## 1. Where Does a Processor Sit in a Dataflow Graph?

A graph can be visualized as follows:

```mermaid
flowchart LR
    S["Source Publisher<Raw>"] --> P1["Normalize Processor"]
    P1 --> P2["Filter Processor"]
    P2 --> P3["Enrich / Map Processor"]
    P3 --> K["Sink Subscriber"]
```

The components have the following roles:

| Component | Role in Flow |
| --- | --- |
| Source | Flow.Publisher<T> emits initial data |
| Processor | Flow.Processor<T,R> receives T and emits R |
| Sink | Flow.Subscriber<R> consumes final data |
| Subscription | Connects a Publisher with a Subscriber, controlling demand/cancellation |

A Processor is a bridge between two contracts:

- Upstream sees the Processor as a Subscriber<T>.
- Downstream sees the Processor as a Publisher<R>.

This allows composing stages without the source needing to know the processors behind it or the sink needing to know the original source.

## 2. Flow Protocol That Must Be Honored

Java provides the interfaces in java.util.concurrent.Flow:

```java
Flow.Publisher<T>
Flow.Subscriber<T>
Flow.Subscription
Flow.Processor<T, R>
```

Flow.Processor<T,R> inherits from both Flow.Subscriber<T> and Flow.Publisher<R>.

### 2.1. Signal Lifecycle

A subscription typically follows this sequence:

1. Subscriber calls publisher.subscribe(subscriber).
2. Publisher calls subscriber.onSubscribe(subscription).
3. Subscriber calls subscription.request(n) to request data.
4. Publisher emits at most the remaining demanded count via onNext(item).
5. Upon completion, publisher calls exactly one terminal signal: onComplete() or onError(error).

The Subscriber can call cancel() to ask to stop receiving data.

### 2.2. Fundamental Rules

- onSubscribe must be sent before onNext, onError, or onComplete.
- request(n) requires n to be greater than 0.
- The Publisher must not emit onNext beyond remaining demand.
- onNext signals must be serialized per contract; do not call concurrently on the same subscriber.
- After onComplete or onError, do not emit further onNext.
- Cancellation asks the publisher to stop emitting data for that subscription.
- null is not a valid item in Flow.

If a subscriber requests 5 items, the publisher may emit at most 5 items not already counted against prior demand. When the subscriber finishes processing, it can request more.

### 2.3. Processor Must Manage Both Sides

```mermaid
flowchart LR
    U["Upstream Publisher"] -->|"Subscription A"| P["Processor"]
    P -->|"Subscription B"| D["Downstream Subscriber"]
    D -. "request / cancel" .-> P
    P -. "request / cancel" .-> U
```

The Processor receives subscription A from upstream in onSubscribe. When downstream subscribes to the Processor, the Processor grants downstream subscription B.

When downstream requests more data, the Processor must use its own capacity to decide how much to request from upstream. When downstream cancels, the Processor must propagate cancellation back to upstream and stop related work where possible.

## 3. Mapping Processor: One Input Produces One Output

A map processor receives T and transforms it into R:

```java
Function<? super T, ? extends R> mapper;
```

Example:

```java
String normalized = raw.trim().toUpperCase(Locale.ROOT);
```

The Processor must handle:

- Storing the subscription from upstream.
- Receiving items in onNext.
- Calling the mapper.
- Emitting outputs to downstream.
- Requesting more inputs when capacity is available.
- If the mapper fails, cancelling upstream and emitting onError.
- When upstream completes, closing the output publisher.

### 3.1. Using SubmissionPublisher as the Output Side

SubmissionPublisher<T> is a built-in implementation of Flow.Publisher<T>. We can extend it to handle the output side while implementing Flow.Processor<I,O> for the input side.

```java
final class MapProcessor<T, R>
        extends SubmissionPublisher<R>
        implements Flow.Processor<T, R> {

    private final Function<? super T, ? extends R> mapper;
    private final AtomicReference<Flow.Subscription> upstream =
            new AtomicReference<>();
    private final AtomicBoolean terminated = new AtomicBoolean();

    MapProcessor(
            Executor executor,
            int bufferCapacity,
            Function<? super T, ? extends R> mapper) {
        super(executor, bufferCapacity);
        this.mapper = Objects.requireNonNull(mapper);
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        if (terminated.get()
                || !upstream.compareAndSet(null, subscription)) {
            subscription.cancel();
            return;
        }
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        if (terminated.get()) {
            return;
        }

        Flow.Subscription current = upstream.get();
        try {
            R output = Objects.requireNonNull(
                    mapper.apply(item),
                    "mapper must not return null");

            // submit may wait when this publisher's buffer is full.
            submit(output);

            // Request the next input only after the output was accepted.
            if (!terminated.get() && current != null) {
                current.request(1);
            }
        } catch (RuntimeException error) {
            if (current != null) {
                current.cancel();
            }
            if (terminated.compareAndSet(false, true)) {
                closeExceptionally(error);
            }
        }
    }

    @Override
    public void onError(Throwable error) {
        if (terminated.compareAndSet(false, true)) {
            closeExceptionally(error);
        }
    }

    @Override
    public void onComplete() {
        if (terminated.compareAndSet(false, true)) {
            close();
        }
    }
}
```

This is a simple mapping Processor with a single upstream subscription. SubmissionPublisher manages subscriptions and demand on the output side; the Processor class manages the upstream subscription and requests one input at a time.

### 3.2. Why Request Only One Input?

The Processor requests one item at a time:

1. Upstream emits one input.
2. Processor transforms the input.
3. Processor calls submit(output).
4. Once the output is accepted into SubmissionPublisher's buffer, the Processor requests the next input.

If the output buffer is full, submit can wait. At that point, the Processor does not request a new input, applying backpressure toward upstream. Completing submit only means the output was accepted into the publisher buffer; it does not mean the sink has processed or durably written the output.

This is a simple way to limit how many inputs the Processor accepts itself. It does not mean the whole graph has only one item in existence: each SubmissionPublisher has its own buffer and stages can be processing different items.

### 3.3. Limitations of the Map Processor Example

The class above is suitable for learning how to wire a finite graph, but it is not yet a complete production Reactive Streams implementation:

- SubmissionPublisher.submit can block the calling thread when the buffer is full.
- Downstream must subscribe before upstream starts emitting; SubmissionPublisher does not retain items for late subscribers.
- Cancellation from the final subscriber is not automatically wired back through every processor in this demo class.
- The mapper runs synchronously inside upstream's onNext callback.
- The Processor illustrates a single upstream subscription; a separate design is needed if multiple upstreams are required.

In a production runtime, manage demand and cancellation throughout the graph, have bounded in-flight limits for async mapping, and avoid blocking a small shared executor across all stages.

## 4. Filter Processor: One Input May Produce No Output

A filter processor emits only items matching a predicate. If an item is dropped, it must still continue reading from upstream to find subsequent outputs satisfying downstream demand.

```java
final class FilterProcessor<T>
        extends SubmissionPublisher<T>
        implements Flow.Processor<T, T> {

    private final Predicate<? super T> predicate;
    private final AtomicReference<Flow.Subscription> upstream =
            new AtomicReference<>();
    private final AtomicBoolean terminated = new AtomicBoolean();

    FilterProcessor(
            Executor executor,
            int bufferCapacity,
            Predicate<? super T> predicate) {
        super(executor, bufferCapacity);
        this.predicate = Objects.requireNonNull(predicate);
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        if (terminated.get()
                || !upstream.compareAndSet(null, subscription)) {
            subscription.cancel();
            return;
        }
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        if (terminated.get()) {
            return;
        }

        Flow.Subscription current = upstream.get();
        try {
            if (predicate.test(item)) {
                submit(item);
            }

            // Also request another input when the current one was filtered out.
            if (!terminated.get() && current != null) {
                current.request(1);
            }
        } catch (RuntimeException error) {
            if (current != null) {
                current.cancel();
            }
            if (terminated.compareAndSet(false, true)) {
                closeExceptionally(error);
            }
        }
    }

    @Override
    public void onError(Throwable error) {
        if (terminated.compareAndSet(false, true)) {
            closeExceptionally(error);
        }
    }

    @Override
    public void onComplete() {
        if (terminated.compareAndSet(false, true)) {
            close();
        }
    }
}
```

If the filter drops an input, it emits no output, so downstream has not consumed demand. The Processor still requests the next input to look for a matching item. If the predicate keeps the item, submit puts the output into the buffer and the buffer imposes a bound when downstream is slow.

## 5. Connecting Multiple Processors into a Pipeline

When each Processor implements both Publisher and Subscriber, they can be chained using subscribe:

```java
source.subscribe(normalize);
normalize.subscribe(filter);
filter.subscribe(enrich);
enrich.subscribe(sink);
```

Each call creates an edge in the graph:

```mermaid
flowchart LR
    S["SubmissionPublisher<String>"] --> N["MapProcessor<String,String>"]
    N --> F["FilterProcessor<String>"]
    F --> E["MapProcessor<String,String>"]
    E --> K["Subscriber<String>"]
```

Subscription order matters in a finite pipeline. Connect the sink and downstream stages before the source starts submitting data, so the final subscriber is already ready to receive its subscription and request demand.

### 5.1. Example Data Flowing Through Each Stage

Input:

```text
  reactive streams
flow api
  processor
backpressure
x
```

Graph:

1. Normalize: trim and convert to uppercase.
2. Filter: keep strings of length at least 4.
3. Decorate: add prefix FLOW: (fixed string)

Output:

```text
FLOW: REACTIVE STREAMS
FLOW: FLOW API
FLOW: PROCESSOR
FLOW: BACKPRESSURE
```

The item x is dropped by the filter and does not reach the sink.

## 6. Final Subscriber and Demand

The final subscriber requests one item, processes it, and only then requests the next item:

```java
final class PrintSubscriber<T> implements Flow.Subscriber<T> {
    private final CountDownLatch completed;
    private Flow.Subscription subscription;

    PrintSubscriber(CountDownLatch completed) {
        this.completed = completed;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        System.out.println("SINK " + item);
        try {
            Thread.sleep(25); // Simulate a slower consumer.
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            subscription.cancel();
            completed.countDown();
            return;
        }
        subscription.request(1);
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("PIPELINE failed: " + error);
        completed.countDown();
    }

    @Override
    public void onComplete() {
        System.out.println("SINK complete");
        completed.countDown();
    }
}
```

The subscriber only requests more after finishing the current item. This creates explicit demand at the end of the graph.

### 6.1. Demand Propagates Across Stages

With protocol-compliant Processors, demand flows backward from sink to source:

```mermaid
sequenceDiagram
    participant S as Source
    participant P1 as Normalize
    participant P2 as Filter
    participant P3 as Enrich
    participant K as Sink
    K->>P3: request(1)
    P3->>P2: request input
    P2->>P1: request input
    P1->>S: request input
    S-->>P1: onNext(raw)
    P1-->>P2: onNext(normalized)
    P2-->>P3: onNext(if accepted)
    P3-->>K: onNext(enriched)
    K->>P3: request(1) after processing
```

A filter may need to request multiple upstream inputs to produce one downstream output because some inputs are dropped. Consequently, demand on the two sides of a Processor is not always equal.

## 7. Backpressure and Buffers Between Stages

Backpressure prevents upstream from emitting data faster than downstream can accept it. A multi-stage graph needs to control all of:

- Demand requested from upstream.
- Items currently in processing.
- Each publisher's buffer.
- Asynchronous tasks currently in-flight.
- Items waiting to be written at the sink.

### 7.1. SubmissionPublisher Buffer

SubmissionPublisher maintains a separate buffer per subscriber. The constructor takes maxBufferCapacity; the implementation may round actual capacity up to the nearest power of two.

submit(item):

- Sends item to current subscribers.
- Can block the caller when a subscriber buffer reaches its limit.
- Returns the estimated maximum lag across subscribers.

offer(item, ...):

- Attempts to send without waiting for buffer space.
- Allows specifying behavior when a subscriber cannot keep up, such as dropping the item or retrying per handler.
- If data must not be lost, the handler must have a retention/retry strategy; do not drop arbitrarily.

Finite buffers only absorb speed mismatches temporarily. If the source remains sustainably faster than the sink over the long term, backpressure must slow down the source or data must be written to durable storage.

### 7.2. Be Careful When submit Can Block

If onNext calls submit and submit blocks, the thread handling the upstream callback is also held. If all stages share a single small executor, multiple threads can block together when buffers fill; the subscriber that needs that executor to drain the buffer has no thread left to run. This is thread starvation/deadlock.

Design options:

- Use a separate executor for stages that can block.
- Bound the number of tasks and buffers to prevent load pileups.
- Use offer with an explicit overflow policy if non-blocking handling is possible.
- Use custom Processors that propagate demand directly instead of large buffers.
- Do not perform blocking I/O inside onNext callbacks.

## 8. Asynchronous Transformations in a Processor

A synchronous mapping processor calls the mapper directly in onNext. If an asynchronous API must be called, the mapper can return a CompletionStage<R>:

```java
Function<T, CompletionStage<R>> asyncMapper;
```

However, do not implement it naively like this:

```java
public void onNext(T item) {
    asyncMapper.apply(item).thenAccept(this::submit);
    upstream.request(1);
}
```

This snippet requests the next input immediately and places no bound on running futures. If upstream emits fast, the processor can accumulate millions of futures even with a small output buffer.

### 8.1. Bounding In-Flight Work

```mermaid
flowchart LR
    U["Upstream"] --> A["Bounded admission window"]
    A --> T1["Async task 1"]
    A --> T2["Async task 2"]
    A --> TN["Async task N"]
    T1 --> Q["Bounded output queue"]
    T2 --> Q
    TN --> Q
    Q --> D["Downstream"]
    D -. "capacity released" .-> A
```

For example, limiting to 32 tasks:

- The Processor only requests more inputs when a permit is available.
- Each input acquires one permit.
- When the async transform completes and the output is handed off per contract, the permit is returned.
- When no permits remain, the Processor stops requesting upstream.

Decide when a permit is returned: when the transform finishes, when the output enters the buffer, or when downstream has processed it. Later milestones tighten the bound on outstanding work, though they may reduce throughput.

### 8.2. Ordering During Parallel Processing

Suppose inputs arrive in order A, B, C, while async tasks finish in order B, C, A. If the processor emits outputs as soon as each future completes, downstream receives B, C, A.

If order must be preserved:

- Attach sequence numbers to inputs.
- Store completed results in a reorder buffer.
- Emit only the item with the next expected sequence.
- Bound the reorder buffer so one slow early task cannot grow memory unboundedly.

If global ordering is not required, partition by key and preserve order only within each key.

## 9. Errors and Terminal Signals

A Processor must propagate errors through the graph:

```mermaid
flowchart TD
    P["Processor"] -->|"onNext"| D["Downstream"]
    P -->|"onComplete"| C["Downstream complete"]
    P -->|"onError(error)"| E["Downstream error"]
```

### 9.1. Errors in the Mapper

If the mapper throws an exception:

1. Stop accepting further inputs.
2. Cancel the upstream subscription.
3. Call closeExceptionally(error) or downstream.onError(error).
4. Release resources and abort related tasks where possible.

Do not swallow exceptions and keep emitting data as if the item succeeded.

### 9.2. Errors from Upstream

If upstream calls onError, the Processor must propagate the terminal error downstream. Do not call onComplete after onError.

### 9.3. Complete

When upstream calls onComplete, the Processor has no new inputs. It must:

- Wait for in-flight async tasks if any exist.
- Emit all accepted outputs.
- Flush/commit the sink per graph semantics.
- Only then send onComplete downstream.

An AsyncProcessor that sends onComplete the moment upstream completes while futures are still running will lose outputs.

### 9.4. Cancellation

When downstream cancels:

- The Processor stops requesting from upstream.
- Calls cancel() on the upstream subscription.
- Cancels or marks running async tasks as discarded if the adapter supports it.
- Releases queues and resources.
- Emits no further onNext after cancellation.

Flow cancellation is a cooperative signal. It cannot automatically roll back side effects already sent to an API or database. Operations with side effects need idempotency or compensation.

## 10. Broadcast and Work Sharing

A Publisher can have multiple subscribers. With SubmissionPublisher, each subscriber has a buffer and receives a copy of submitted items:

```mermaid
flowchart TD
    P["Publisher"] --> A["Subscriber A"]
    P --> B["Subscriber B"]
    P --> C["Subscriber C"]
```

This is **broadcast/fan-out**, not work sharing. With three subscribers, each subscriber can receive the same event.

If the goal is to assign each event to exactly one worker in a group, you need competing consumers, partitioning, or a broker consumer group. Do not attach multiple subscribers and assume Flow will automatically load-balance between them.

### 10.1. Slow Subscribers

A slow subscriber can fill its own buffer. With submit, the publisher can be blocked by the slowest subscriber. With offer, the application can apply an overflow policy, though lost data must be accounted for.

Therefore, when broadcasting to multiple branches:

- Evaluate which branches are mandatory and which are optional.
- Separate resources or buffers for branches with different latencies.
- Have a clear policy when a branch falls behind.
- Do not let an analytics branch stall a transaction branch if business rules allow decoupling.

## 11. Java 17 Example: Connecting Source, Map, Filter, and Sink

Complete example:

- SubmissionPublisher<String> as the source.
- MapProcessor<String,String> normalizes strings.
- FilterProcessor<String> keeps strings of sufficient length.
- Another MapProcessor<String,String> adds a prefix.
- PrintSubscriber<String> consumes output and requests one item at a time.

```java
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;
import java.util.function.Predicate;

public class FlowProcessorPipelineDemo {
    static final class MapProcessor<T, R>
            extends SubmissionPublisher<R>
            implements Flow.Processor<T, R> {

        private final Function<? super T, ? extends R> mapper;
        private final AtomicReference<Flow.Subscription> upstream =
                new AtomicReference<>();
        private final AtomicBoolean terminated = new AtomicBoolean();

        MapProcessor(
                ExecutorService executor,
                int capacity,
                Function<? super T, ? extends R> mapper) {
            super(executor, capacity);
            this.mapper = Objects.requireNonNull(mapper);
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            if (terminated.get()
                    || !upstream.compareAndSet(null, subscription)) {
                subscription.cancel();
                return;
            }
            subscription.request(1);
        }

        @Override
        public void onNext(T item) {
            if (terminated.get()) {
                return;
            }

            Flow.Subscription current = upstream.get();
            try {
                R output = Objects.requireNonNull(
                        mapper.apply(item), "mapper returned null");
                submit(output);
                if (!terminated.get() && current != null) {
                    current.request(1);
                }
            } catch (RuntimeException error) {
                if (current != null) {
                    current.cancel();
                }
                if (terminated.compareAndSet(false, true)) {
                    closeExceptionally(error);
                }
            }
        }

        @Override
        public void onError(Throwable error) {
            if (terminated.compareAndSet(false, true)) {
                closeExceptionally(error);
            }
        }

        @Override
        public void onComplete() {
            if (terminated.compareAndSet(false, true)) {
                close();
            }
        }
    }

    static final class FilterProcessor<T>
            extends SubmissionPublisher<T>
            implements Flow.Processor<T, T> {

        private final Predicate<? super T> predicate;
        private final AtomicReference<Flow.Subscription> upstream =
                new AtomicReference<>();
        private final AtomicBoolean terminated = new AtomicBoolean();

        FilterProcessor(
                ExecutorService executor,
                int capacity,
                Predicate<? super T> predicate) {
            super(executor, capacity);
            this.predicate = Objects.requireNonNull(predicate);
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            if (terminated.get()
                    || !upstream.compareAndSet(null, subscription)) {
                subscription.cancel();
                return;
            }
            subscription.request(1);
        }

        @Override
        public void onNext(T item) {
            if (terminated.get()) {
                return;
            }

            Flow.Subscription current = upstream.get();
            try {
                if (predicate.test(item)) {
                    submit(item);
                }
                if (!terminated.get() && current != null) {
                    current.request(1);
                }
            } catch (RuntimeException error) {
                if (current != null) {
                    current.cancel();
                }
                if (terminated.compareAndSet(false, true)) {
                    closeExceptionally(error);
                }
            }
        }

        @Override
        public void onError(Throwable error) {
            if (terminated.compareAndSet(false, true)) {
                closeExceptionally(error);
            }
        }

        @Override
        public void onComplete() {
            if (terminated.compareAndSet(false, true)) {
                close();
            }
        }
    }

    static final class PrintSubscriber<T> implements Flow.Subscriber<T> {
        private final CountDownLatch completed;
        private Flow.Subscription subscription;

        PrintSubscriber(CountDownLatch completed) {
            this.completed = completed;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(1);
        }

        @Override
        public void onNext(T item) {
            System.out.println("SINK " + item);
            try {
                Thread.sleep(25);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                subscription.cancel();
                completed.countDown();
                return;
            }
            subscription.request(1);
        }

        @Override
        public void onError(Throwable error) {
            System.err.println("PIPELINE failed: " + error);
            completed.countDown();
        }

        @Override
        public void onComplete() {
            System.out.println("SINK complete");
            completed.countDown();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(4);

        try (SubmissionPublisher<String> source =
                     new SubmissionPublisher<>(executor, 8);
             MapProcessor<String, String> normalize =
                     new MapProcessor<>(
                             executor, 8,
                             value -> value.trim().toUpperCase(Locale.ROOT));
             FilterProcessor<String> keepLong =
                     new FilterProcessor<>(
                             executor, 8,
                             value -> value.length() >= 4);
             MapProcessor<String, String> decorate =
                     new MapProcessor<>(
                             executor, 8,
                             value -> "FLOW: " + value)) {

            CountDownLatch completed = new CountDownLatch(1);

            // Connect downstream first, then upstream.
            decorate.subscribe(new PrintSubscriber<>(completed));
            keepLong.subscribe(decorate);
            normalize.subscribe(keepLong);
            source.subscribe(normalize);

            source.submit("  reactive streams  ");
            source.submit("flow api");
            source.submit("  processor  ");
            source.submit("backpressure");
            source.submit("x");
            source.close();

            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Pipeline timed out");
            }
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Save as FlowProcessorPipelineDemo.java, compile, and run on JDK 17+:

```text
javac FlowProcessorPipelineDemo.java
java FlowProcessorPipelineDemo
```

Expected output:

```text
SINK FLOW: REACTIVE STREAMS
SINK FLOW: FLOW API
SINK FLOW: PROCESSOR
SINK FLOW: BACKPRESSURE
SINK complete
```

The stages preserve the source's item ordering in this example. Callback timing and execution threads may vary.

### Analyzing the Example

- SubmissionPublisher emits initial data and buffers up to the configured limit per subscriber.
- MapProcessor normalizes or adds a prefix, while forwarding onError/onComplete to the output publisher.
- FilterProcessor drops items failing the predicate and continues requesting upstream to find the next item.
- PrintSubscriber requests one item, processes it, and only then requests the next item.
- Each processor requests one input at a time; submit provides additional bounding when the output buffer is full.
- Subscribers are wired before source submits to avoid emitting data before the graph is ready.

The example uses a shared executor and submit can block. Under heavy load or with slow subscribers, production systems must evaluate thread starvation; you can separate executors by stage or implement processors that propagate demand directly. The demo also does not propagate cancellation from the final subscriber back through every processor; that is a piece to add in a real runtime.

## 12. Testing a Processor

### Testing Mapping

- Valid inputs produce correct outputs.
- Mapper does not return null.
- Mapper throwing an exception causes downstream to receive onError.
- No output is emitted after a terminal signal.

### Testing Filtering

- Items satisfying the predicate are emitted.
- Items failing the predicate are not emitted.
- Filter continues requesting upstream when items are dropped.
- Source completion still propagates completion even if no items were emitted.

### Testing Demand/Backpressure

- When subscriber requests 1, it receives at most one item before requesting again.
- Processor does not request upstream when no capacity remains.
- Full buffers do not lose data outside defined policy.
- Slow subscribers do not cause queues to grow unboundedly.

### Testing Errors and Cancellation

- Upstream errors propagate downstream.
- Mapper errors cause upstream to be cancelled.
- Downstream cancel causes the source to stop emitting in production implementations.
- Running async tasks are cancelled or marked to discard results if the adapter supports it.
- Completion is emitted only after pending outputs are handled per contract.

## 13. Common Design Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Processor only implements onNext and ignores terminal signals | Graph does not know when it ends or fails | Implement full lifecycle |
| Not storing/cancelling upstream subscription | Cannot control the source | Manage subscriptions and propagate cancel |
| Emitting outputs beyond demand | Violates the Flow protocol | Track demand and emit only when allowed |
| Filter drops item without requesting more | Pipeline stalls despite source having more data | Continue requesting when items are dropped |
| Async transform with unbounded futures | In-flight work and memory grow unboundedly | Bounded admission window |
| submit blocks on a small shared executor | Thread starvation/deadlock | Separate executors or use non-blocking flow control |
| Calling onComplete right on upstream complete while tasks run | Loss of in-flight outputs | Drain in-flight work before terminal signal |
| Confusing broadcast with work sharing | Every subscriber gets a copy instead of sharing work | Use partitioning/consumer groups when competing consumers are needed |
| Not handling mapper returning null | Violates Flow contract | Reject null and signal onError |
| Not checking ordering | Output order scrambles under parallel processing | Sequence numbers and bounded reorder buffers |

## 14. Practice Exercises

### Exercise 1 — Designing a MapProcessor

Create a Processor receiving Integer and emitting String formatted as value=<n>. How should an exception thrown by the mapper be handled?

**Hint:** Cancel the upstream subscription, emit onError to downstream, and emit no further outputs.

### Exercise 2 — Filter and Demand

Suppose a filter propagates demand accurately without prefetching. The subscriber requests 2 outputs. The source emits A, x, B, C in sequence, where x is dropped by the filter. How many inputs minimum must the Processor consume to satisfy demand?

**Hint:** It must keep reading past the dropped item; to produce the two outputs A and B, it must consume at least three inputs. The Processor using SubmissionPublisher in the example may prefetch more until its buffer fills, so that behavior differs from exact demand propagation.

### Exercise 3 — Wiring a Graph

A pipeline consists of parse JSON, validate, enrich, and persist. Determine the input/output types of each Processor and the Sink position.

**Hint:** Each edge should have concrete types, such as Processor<String, RawOrder>, Processor<RawOrder, ValidOrder>, Processor<ValidOrder, EnrichedOrder>, then Sink<EnrichedOrder>.

### Exercise 4 — Async Processor

A processor calls an API taking 200 ms on average. The source emits 5,000 events/s. If each input creates an unbounded future, what happens?

**Hint:** Futures and in-flight requests grow rapidly, consuming memory and potentially exceeding API quotas. Bounded concurrency and demand propagation are needed.

### Exercise 5 — Ordering

Three inputs with sequences 1, 2, 3 complete in order 2, 3, 1. Downstream requires the original order. What mechanism is needed?

**Hint:** Sequence numbers and a bounded reorder buffer; emit only the next expected sequence.

### Exercise 6 — Broadcast

A publisher has two subscribers: billing and analytics. Both receive every event. If you want each event distributed to just one of two workers, can you just add another subscriber?

**Hint:** No. A Flow publisher broadcasts to each subscriber; work sharing requires partitioning or a competing-consumer mechanism.

## 15. Checklist for Creating and Connecting Processors

Before adding a Processor to a graph, determine:

1. What are the Processor's input/output types?
2. Is it map, filter, flat-map, aggregate, or join?
3. Is there one upstream and one downstream, or multiple branches?
4. Is the upstream subscription stored and accepted only once?
5. How is downstream demand translated into upstream requests?
6. Are buffers and in-flight limits finite?
7. Is the mapper synchronous or asynchronous?
8. If async, at what point is a permit returned?
9. Does ordering need to be preserved globally or per key?
10. How are onError, onComplete, and cancellation propagated?
11. Who owns resources and executors?
12. What is the policy for slow subscribers or full buffers?
13. Is broadcast actually desired or is work sharing needed?
14. Are there tests for demand, mapper errors, cancellation, and terminal ordering?

## 16. Summary

Flow.Processor<T,R> is a node that both receives T from upstream and emits R to downstream. To wire stages properly, a Processor must manage subscriptions, demand, data transformation, terminal signals, and cancellation. SubmissionPublisher helps implement the output side with finite buffers; a Processor can combine it with a mapper or predicate to build map/filter nodes.

In multi-stage graphs, demand flows backward from sink to source while data flows forward through each Processor. Filters may need to read multiple inputs to produce one output; async transforms need bounded in-flight work and ordering rules; slow sinks need backpressure instead of unbounded queues.

A solid Flow pipeline does not merely chain subscribe calls. It preserves **protocol correctness, bounded buffering, failure propagation, and cancellation** across the entire graph.
