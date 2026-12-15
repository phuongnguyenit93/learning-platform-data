# Building a Data-Transforming Processor with Java Flow

Java 9 introduced `java.util.concurrent.Flow`, the standard API for building demand-controlled asynchronous data streams. A `Flow.Processor<T, R>` is an intermediate component that both receives items of type `T` as a subscriber and emits items of type `R` as a publisher. Processors are commonly used to transform, filter, validate, normalize, or group data before passing it to the next stage.

For example, a source emitting integers can pass through a processor to convert each number into a string, and then on to a subscriber that logs or stores it. When a subscriber processes slowly, the processor must coordinate demand and buffering so it does not keep accepting data indefinitely.

## 1. The Role of a Processor in Flow

`Flow.Processor<T, R>` extends both `Flow.Subscriber<T>` and `Flow.Publisher<R>`. Therefore, a processor has two sides:

- **Upstream:** the publisher supplying input items `T`; the processor receives `onSubscribe`, `onNext`, `onError`, and `onComplete`.
- **Downstream:** subscribers registering with the processor to receive output items `R`; the processor manages emitting signals per the publisher contract.

```text
Source Publisher<T>
       |
       | onSubscribe / onNext / onError / onComplete
       v
Flow.Processor<T, R>
       |
       | subscribe / onSubscribe / onNext / terminal signal
       v
Downstream Subscriber<R>
```

Example pipeline:

```text
Publisher<Integer>
       |
       v
Processor<Integer, String>
       |  converts 42 to "value-42"
       v
Subscriber<String>
```

A processor does not necessarily run on its own thread. It is a protocol component; whether execution is synchronous or asynchronous depends on the publisher, executor, buffers, and how the processor is implemented.

## 2. The Contract of the Four Subscriber Signals

Because a processor is also a subscriber, it must properly handle all four callbacks:

| Callback | Responsibility in Processor |
| --- | --- |
| `onSubscribe(subscription)` | Store the upstream subscription and begin requesting items according to processing capacity. |
| `onNext(item)` | Transform or process one input item and emit the result downstream. |
| `onError(error)` | Terminate the output stream with the corresponding error. |
| `onComplete()` | Normally terminate the output stream after processing received items. |

Signal ordering follows the Flow protocol: `onSubscribe` arrives before items; `onError` or `onComplete` is the terminal signal; no `onNext` may be emitted after a terminal signal. Signals for the same subscription must be serialized.

The processor must retain the upstream subscription so it can call `request(n)` when ready for more items or `cancel()` when it cannot continue.

## 3. Designing a Data-Transforming Processor

A mapping processor typically has three parts:

1. A transformation function from `T` to `R`, such as `Function<T, R>`.
2. An upstream subscription to throttle incoming item counts.
3. A downstream publisher to emit transformed items.

For a one-to-one transformation, a simple strategy is to request one item from upstream, transform and emit that item, and only then request the next item. If outputs go into a bounded buffer, a full buffer slows down accepting inputs.

For instance, a processor can extend `SubmissionPublisher<R>` to get a built-in asynchronous publisher with per-subscriber buffers while implementing `Flow.Processor<T, R>` to receive upstream data.

```java
final class MappingProcessor<T, R>
        extends SubmissionPublisher<R>
        implements Flow.Processor<T, R> {
    // mapper, upstream subscription and callbacks
}
```

`SubmissionPublisher` by itself is a `Flow.Publisher`, not a `Flow.Processor`. Implementing `Processor` here combines a buffered publisher with the subscriber role for the input source.

## 4. Combining `SubmissionPublisher` to Emit Results

`SubmissionPublisher<T>` is the built-in JDK implementation available since Java 9. It emits data asynchronously via an `Executor` and maintains an independent buffer for each subscriber.

Common constructor:

```java
new SubmissionPublisher<T>(executor, maxBufferCapacity)
```

- `executor` determines where subscriber callbacks run.
- `maxBufferCapacity` sets the buffer limit per subscriber; the JDK may round capacity according to its implementation.
- `submit(item)` delivers the item to current subscribers. If a subscriber's buffer is full, the call may wait until space becomes available.
- `offer(item, onDrop)` allows a non-waiting policy with a drop handler; items may be dropped when subscribers cannot keep up.

For data that must not be lost, `submit` is straightforward because it applies backpressure by slowing down the producer when buffers fill. If using `offer` and allowing drops, you must record data loss and ensure it aligns with business rules.

## 5. Backpressure Between Upstream and Downstream

A processor must control both sides. Upstream may emit faster than downstream processes; if the processor receives data unboundedly and places it into an unbounded queue, backpressure disappears and memory can grow without bound.

A simple strategy lets the processor request only one upstream item at a time:

1. In `onSubscribe`, store the subscription and call `request(1)`.
2. In `onNext`, transform the item and call `submit(result)`.
3. Only after `submit` completes, call `request(1)` to receive the next item.

With a bounded output buffer, `submit` can block when downstream has not yet consumed items. During that time the processor does not request new upstream items, propagating pressure back to the source.

This strategy has one initial prefetch item and potentially one item currently being processed. It does not mean downstream demand is forwarded one-for-one numerically to upstream; it uses a bounded buffer and `submit` blocking to throttle the source.

### Choosing Executors to Avoid Deadlock

Do not use the same single-thread executor for both upstream callbacks and downstream callbacks if `onNext` can call `submit` and block when buffers fill. If that same thread needs to run the subscriber to drain the buffer, it cannot perform both tasks and the pipeline can deadlock.

In the complete example, the source publisher uses `sourceExecutor`, while the processor uses `processorExecutor`. When the processor has to wait for buffer space, the downstream executor can still run the subscriber and free buffer space.

## 6. Implementing MappingProcessor

Here is an illustrative implementation that transforms one input item into one output item:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;

final class MappingProcessor<T, R>
        extends SubmissionPublisher<R>
        implements Flow.Processor<T, R> {
    private final Function<? super T, ? extends R> mapper;
    private final AtomicReference<Flow.Subscription> upstream =
        new AtomicReference<>();

    MappingProcessor(
            ExecutorService executor,
            int maxBufferCapacity,
            Function<? super T, ? extends R> mapper) {
        super(executor, maxBufferCapacity);
        this.mapper = mapper;
    }

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        if (!upstream.compareAndSet(null, subscription)) {
            subscription.cancel();
            return;
        }
        subscription.request(1);
    }

    @Override
    public void onNext(T item) {
        try {
            submit(mapper.apply(item));
            upstream.get().request(1);
        } catch (RuntimeException error) {
            upstream.get().cancel();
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

Explanation:

- `mapper` is the transformation function; `Function<? super T, ? extends R>` accepts functions with compatible generic variance.
- `AtomicReference` stores the upstream subscription and prevents accidentally accepting a second subscription. Subsequent subscriptions are cancelled.
- `onSubscribe` requests the first item.
- `onNext` transforms the item, emits the result via `submit`, and only then requests the next item.
- If the mapping function or submit throws a `RuntimeException`, the processor cancels upstream and terminates the output publisher with `closeExceptionally`.
- `onError` forwards the error as a downstream error signal; `onComplete` closes the publisher to emit completion after accepted items.

This is an illustrative processor for a single upstream subscription and a one-to-one transformation. Production applications need explicit policies for downstream cancellation, multiple subscribers, errors during closing, wait timeouts, and executor lifecycle management. With multiple subscribers, one slow subscriber can cause `submit` to wait because that subscriber's buffer fills up.

## 7. Complete Program Running on Java 17

The program below creates a source publisher, connects it through a processor converting integers to strings, and delivers them to a subscriber. The subscriber requests one item at a time. Source and processor use separate executors to avoid blocking a producer on the same thread needed to run the subscriber.

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import java.util.function.Function;

public class Main {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService sourceExecutor = Executors.newSingleThreadExecutor(
            task -> new Thread(task, "source-worker"));
        ExecutorService processorExecutor = Executors.newSingleThreadExecutor(
            task -> new Thread(task, "processor-worker"));
        CountDownLatch completed = new CountDownLatch(1);
        AtomicInteger received = new AtomicInteger();
        AtomicReference<Throwable> failure = new AtomicReference<>();

        MappingProcessor<Integer, String> processor =
            new MappingProcessor<>(processorExecutor, 1, value -> "value-" + value);

        try {
            processor.subscribe(new Flow.Subscriber<String>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    this.subscription = subscription;
                    subscription.request(1);
                }

                @Override
                public void onNext(String item) {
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

            try (SubmissionPublisher<Integer> source =
                     new SubmissionPublisher<>(sourceExecutor, 8)) {
                source.subscribe(processor);
                for (int item = 1; item <= 5; item++) {
                    source.submit(item);
                }
            }

            if (!completed.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("processor pipeline did not complete");
            }
            if (failure.get() != null) {
                throw new AssertionError("processor pipeline failed", failure.get());
            }
            if (received.get() != 5) {
                throw new AssertionError("expected 5 items, got " + received.get());
            }
        } finally {
            processor.close();
            sourceExecutor.shutdown();
            processorExecutor.shutdown();
            if (!sourceExecutor.awaitTermination(5, TimeUnit.SECONDS)
                    || !processorExecutor.awaitTermination(5, TimeUnit.SECONDS)) {
                sourceExecutor.shutdownNow();
                processorExecutor.shutdownNow();
                throw new AssertionError("executors did not terminate");
            }
        }
    }

    private static final class MappingProcessor<T, R>
            extends SubmissionPublisher<R>
            implements Flow.Processor<T, R> {
        private final Function<? super T, ? extends R> mapper;
        private final AtomicReference<Flow.Subscription> upstream =
            new AtomicReference<>();

        MappingProcessor(
                ExecutorService executor,
                int maxBufferCapacity,
                Function<? super T, ? extends R> mapper) {
            super(executor, maxBufferCapacity);
            this.mapper = mapper;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            if (!upstream.compareAndSet(null, subscription)) {
                subscription.cancel();
                return;
            }
            subscription.request(1);
        }

        @Override
        public void onNext(T item) {
            try {
                submit(mapper.apply(item));
                upstream.get().request(1);
            } catch (RuntimeException error) {
                upstream.get().cancel();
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
}
```

Save as `Main.java`, compile and run with JDK 17 or later:

```bash
javac --release 17 -Xlint:all Main.java
java Main
```

Exact stdout:

```text
received: value-1
received: value-2
received: value-3
received: value-4
received: value-5
completed: 5
```

In this example, the subscriber requests one item in `onSubscribe` and requests the next item after each `onNext`. The processor requests another upstream item only after submitting the current result. The output buffer has a requested capacity of 1, so if the subscriber stops requesting, the processor can hold only a bounded amount of data before `submit` must wait.

## 8. Transforming Data Across Various Patterns

Processors are not limited to converting numbers to strings. The same structure applies to many transformations:

### String Normalization

```java
MappingProcessor<String, String> normalize =
    new MappingProcessor<>(executor, 16,
        value -> value == null ? "" : value.trim().toLowerCase(Locale.ROOT));
```

In real applications, clearly define how `null` is handled; `SubmissionPublisher` does not accept null items, so mapper results must not be null.

### Converting DTOs to Events

```java
MappingProcessor<Order, OrderEvent> toEvent =
    new MappingProcessor<>(executor, 16,
        order -> new OrderEvent(order.id(), order.total()));
```

The output type should clearly reflect what downstream needs, avoiding passing entire internal objects when subscribers need only a subset of fields.

### Validation and Transformation

The mapper can check conditions before constructing the output object. If data is invalid, you can throw an exception so the processor ends with `onError`, or design a result type like `ValidationResult<R>` to represent per-item errors without terminating the entire stream.

This decision depends on business logic: whether a single bad record should halt the entire pipeline or simply be flagged and routed to an error-handling branch.

## 9. Filtering and One-to-Many Transformations

The processor in the example above maps one input item to exactly one output item. With a filter, an input item may produce no output. With a one-to-many transformation, one input item may produce multiple output items.

These cases make demand regulation more complex:

- **Filter:** if an item is discarded, downstream has not yet received a corresponding output. The processor may need to request more from upstream to satisfy remaining demand.
- **One-to-many:** a single input item can generate multiple results; the processor must hold unemitted results in a bounded buffer without exceeding downstream demand.
- **Aggregation:** the processor may need multiple inputs before emitting one output; you must decide what to do when the source completes with an incomplete final batch.

You cannot always replace `request(1)` after each `onNext` with the same formula for filtering, flat-mapping, or aggregation. Account for the relationship between input counts, output counts, downstream demand, and buffer size.

## 10. Propagating Errors and Pipeline Cancellation

If upstream calls `onError(error)`, the processor should close the output publisher with `closeExceptionally(error)` so downstream receives `onError`. If upstream calls `onComplete()`, the processor calls `close()` so downstream receives `onComplete` after emitted items.

If the mapper fails in `onNext`, the processor should:

1. Stop requesting new items.
2. Cancel the upstream subscription if the pipeline cannot continue.
3. Close the output publisher using `closeExceptionally(error)`.
4. Record appropriate logs or metrics at the application boundary.

Cancellation must be designed clearly on both sides. `SubmissionPublisher` manages downstream subscribers' subscriptions, yet a custom processor still needs to decide when to cancel upstream—especially when all downstream subscribers have cancelled or when the processor is closed manually.

The illustration above focuses on a single subscriber and a single upstream. A production processor supporting multiple subscribers must track active subscribers, demand, cancellation, and per-branch buffering; when no downstream subscribers remain interested in data, it should usually cancel upstream to avoid wasted work.

## 11. `submit` or `offer` in a Processor?

| Method | When Buffer Is Full | Consequence |
| --- | --- | --- |
| `submit(item)` | May wait until buffer space is available | Preserves data but can block the calling thread |
| `offer(item, onDrop)` | Invokes drop handler and may drop item | Avoids waiting like `submit`, but risks losing data |

For pipelines processing orders, transactions, or mandatory complete events, dropping is usually inappropriate. For telemetry or state needing only the latest value, `offer` can be used with a clearly documented drop policy.

Do not call `submit` on the sole thread needed to run the processor's own subscriber. Separate executors or choose a non-blocking design with bounded queues and explicit demand handling.

## 12. Testing a Processor

Tests should not only verify that the mapping function returns the expected result. Also check protocol and resource behavior:

1. **Basic transformation:** inputs `1, 2, 3` produce the expected outputs per the mapper.
2. **Item-by-item demand:** a subscriber requests `1` and receives at most one item before the next request.
3. **Full buffer:** slow subscriber; verify the processor does not accumulate data unboundedly and the producer is throttled per policy.
4. **Normal completion:** upstream closes; the processor forwards `onComplete` downstream after processed items.
5. **Upstream error:** `onError` is forwarded downstream exactly once.
6. **Mapper failure:** the processor cancels upstream and downstream receives the error.
7. **Cancellation:** subscriber cancels; verify the processor stops or throttles upstream according to the designed policy.
8. **Multiple subscribers:** verify slow subscribers do not cause unexpected behavior for fast subscribers; understand `submit` can be affected by a slow subscriber's buffer.
9. **Executors:** verify callbacks run on the expected executors without sharing a single-thread executor in a deadlocking manner.
10. **Resource closing:** executors are shut down after the pipeline finishes; publishers are closed properly.

For asynchronous tests, use `CountDownLatch`, `CompletableFuture`, or synchronization primitives with timeouts to await completion signals. Avoid `Thread.sleep` to guess when callbacks run.

## 13. Common Pitfalls

1. **Thinking `SubmissionPublisher` is itself a Processor.** It is only a publisher; to transform data, implement `Flow.Processor` or use another processor.
2. **Failing to store the upstream subscription.** The processor cannot request more data or cancel without keeping the subscription.
3. **Requesting `Long.MAX_VALUE` immediately.** This can cause the processor to receive data faster than downstream, growing buffers or blocking `submit` for long periods.
4. **Requesting the next item before handling the current output.** With bounded buffers, requesting too early can increase queued data.
5. **Using unbounded queues.** This eliminates the benefits of backpressure and can let heap usage grow unboundedly.
6. **Sharing the same single-thread executor for upstream and downstream when `submit` may block.** The blocked thread may be the exact thread needed to run the subscriber to free buffer space.
7. **Swallowing exceptions in the mapper.** If an error prevents continuing, translate it into an `onError` signal or represent the error as an output item per contract.
8. **Failing to close the output publisher when upstream completes.** Downstream will never receive the completion signal.
9. **Not handling downstream cancellation.** The processor may keep consuming the source even when no subscribers want data anymore.
10. **Assuming every processor is one-input to one-output.** Filters, flat-maps, and aggregations must manage demand/buffers differently.
11. **Using `offer` without tracking drops.** Dropped data can corrupt business results if unaccounted for.
12. **Not testing multiple subscribers.** One slow subscriber can fill its private buffer and cause `submit` to block.

## 14. Key Takeaways

1. `Flow.Processor<T, R>` is both a subscriber of `T` items and a publisher of `R` items.
2. Processors are commonly used to transform, filter, validate, or aggregate data within a pipeline.
3. `SubmissionPublisher` is available in Java 9; it can be combined with `Flow.Processor` to emit buffered asynchronous data.
4. Retain the upstream subscription to call `request(n)` and `cancel()`.
5. Request more items only when the processor has capacity to handle them; bounded buffers propagate pressure back to the source.
6. `submit` may wait when buffers are full; `offer` allows policy-based drops.
7. Use separate, appropriate executors when `submit` can block, avoiding deadlocks from sharing a single-thread executor.
8. Forward `onError` and `onComplete` from upstream to downstream per contract.
9. Filters, one-to-many, and aggregations require different demand calculations than one-to-one mapping.
10. Test results, demand, buffering, errors, cancellation, multiple subscribers, and executor lifecycles.