# Publisher, Subscriber, Subscription, and Processor

## 1. What Problem Do Reactive Streams Solve?

In **Dataflow Programming**, data typically flows from a source through multiple operators to a sink. When a source emits data faster than downstream can process it, queues can grow continuously, consuming memory and increasing latency. A stream system needs a mechanism for a consumer to tell a producer how many items it is ready to receive.

**Reactive Streams** define an asynchronous protocol with backpressure. The four core roles are:

- **Publisher:** emits items.
- **Subscriber:** receives items.
- **Subscription:** connects a Subscriber with a Publisher and controls demand/cancellation.
- **Processor:** acts as both a Subscriber to upstream and a Publisher to downstream.

Java provides the corresponding interfaces in the **java.util.concurrent.Flow** package since Java 9. The Flow API is based on the Reactive Streams model and allows libraries, connectors, or runtimes to interoperate under a common protocol.

```mermaid
flowchart LR
    P["Publisher"] -->|"onSubscribe(subscription)"| S["Subscriber"]
    S -->|"request(n) / cancel()"| U["Subscription"]
    U -. "controls demand" .-> P
    P -->|"onNext / onError / onComplete"| S
    P2["Upstream Publisher"] --> PR["Processor"]
    PR --> P3["Downstream Subscriber"]
```

Backpressure allows the emission rate to be throttled according to the consumer's demand. It does not automatically make every operator faster; it helps the system maintain resource bounds and propagate pressure back toward the source.

## 2. Four Components in the Java Flow API

| Component | Interface | Responsibility |
| --- | --- | --- |
| Publisher | Flow.Publisher<T> | Registers Subscribers and emits signals. |
| Subscriber | Flow.Subscriber<T> | Receives subscription, items, errors, or completion signals. |
| Subscription | Flow.Subscription | Receives request(n) and cancel from the Subscriber. |
| Processor | Flow.Processor<T,R> | Receives T from upstream and emits R to downstream. |

These interfaces define the protocol. They do not provide a full suite of operators such as map, filter, merge, window, or retry. To get those operators, you can use a Reactive Streams library or build a contract-compliant implementation yourself.

## 3. Publisher: the Data Emitter

A Publisher is where a Subscriber registers to receive data:

```java
public interface Flow.Publisher<T> {
    void subscribe(Flow.Subscriber<? super T> subscriber);
}
```

A Publisher is responsible for:

- Accepting registrations from Subscribers.
- Creating the corresponding Subscription for that registration.
- Calling onSubscribe before any other signals of the subscription.
- Emitting onNext only within the requested demand.
- Terminating with onComplete or onError.
- Honoring cancellation.

### 3.1. A Publisher Can Have Multiple Subscribers

Each call to subscribe creates a separate subscription relationship. Subscribers can have different consumption speeds and different demand. The Publisher must define broadcast, multicast, or item distribution semantics across subscribers according to the implementation's contract.

Do not assume every Publisher broadcasts the same items to every Subscriber. Some sources are unicast; some are multicast; some have load-sharing semantics. Read the contract of the specific implementation.

### 3.2. Cold and Hot Publishers

This is a common way to describe behavior in reactive libraries:

- **Cold:** each Subscriber can receive a separate stream starting from the beginning, for example reading a new file for each subscription.
- **Hot:** data is emitted over time independently of individual Subscribers; a late Subscriber may miss already-emitted items.

Cold/hot are not two separate methods on Flow.Publisher. They are semantics of the implementation/source. When designing a graph, clearly determine whether data is replayed or only emitted live.

## 4. Subscriber: the Data Receiver

A Subscriber has four callbacks:

```java
public interface Flow.Subscriber<T> {
    void onSubscribe(Flow.Subscription subscription);
    void onNext(T item);
    void onError(Throwable throwable);
    void onComplete();
}
```

Meanings:

| Callback | When is it called? | What the Subscriber typically does |
| --- | --- | --- |
| onSubscribe | When the Publisher accepts the subscription. | Stores the Subscription and calls request(n). |
| onNext | When an item is emitted according to demand. | Processes the item and requests more if needed. |
| onError | When the stream terminates due to an error. | Records the error, releases resources. |
| onComplete | When the Publisher finishes normally. | Flushes results and closes resources. |

### 4.1. onSubscribe Is Where Demand Begins

A Subscriber typically stores the subscription and requests the first batch:

```java
subscription.request(32);
```

The number 32 means the Subscriber is allowing the Publisher to emit up to 32 unconsumed items according to demand. After processing enough items, the Subscriber can request more.

### 4.2. onNext Should Be Concise

onNext can be invoked on a thread chosen by the Publisher/runtime. Do not assume it is the caller's thread or a fixed thread. If processing blocks for a long time, the Subscriber can slow down the signal flow and affect other subscribers depending on the implementation.

If work needs to be offloaded to another executor, design the buffer and demand accordingly. Offloading every item into an unbounded queue defeats the benefit of backpressure.

### 4.3. onError and onComplete Are Terminal Signals

A subscription terminates with exactly one of the two terminal signals:

- onError(Throwable) when the stream fails.
- onComplete() when the Publisher completes normally.

After a terminal signal, the Publisher must not continue emitting items for that subscription. The Subscriber should treat a terminal signal as the point where the processing lifecycle ends.

## 5. Subscription: Controlling Demand and Cancellation

A Subscription connects a Publisher with a specific Subscriber:

```java
public interface Flow.Subscription {
    void request(long n);
    void cancel();
}
```

Two main operations:

- request(n): tells the Publisher how many additional items the Subscriber is ready to receive.
- cancel(): cancels the subscription and tells the Publisher to stop emitting data for that Subscriber.

### 5.1. Demand Is Cumulative

If a Subscriber calls request(10), then request(5), total unfulfilled demand is 15, minus any items already emitted. The Publisher must not emit beyond the remaining demand.

Demand can grow up to Long.MAX_VALUE, which is commonly interpreted as effectively unbounded demand. However, an unbounded request does not mean the system can store infinite data; buffers and downstream still need bounds.

### 5.2. request Must Be Positive

Requesting with n less than or equal to 0 violates the protocol. A compliant Publisher must signal an error to the subscription, typically via onError with IllegalArgumentException.

A Subscriber should not use request(0) to "pause". When it does not want more items yet, it simply refrains from requesting more; when it wants to stop permanently, it calls cancel().

### 5.3. cancel Is Best Effort

After cancel, the Publisher should try to stop emitting data for the subscription. However, a callback or item being emitted at the time of cancellation may already have started. Do not use cancellation as a rollback for side effects already executed.

Cancellation should be propagated down to the source, network request, or active resource if the implementation supports it.

## 6. Signal Protocol and Valid Ordering

A typical subscription follows this sequence:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant S as Subscriber
    S->>P: subscribe(subscriber)
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    S->>P: request(2)
    P-->>S: onNext(item 3)
    P-->>S: onNext(item 4)
    P-->>S: onComplete()
```

Principles to remember:

- onSubscribe must arrive before onNext, onError, or onComplete.
- Do not emit onNext beyond demand.
- Signals for the same subscription must be serialized; do not call multiple onNext concurrently on the same Subscriber.
- onError and onComplete are terminal; do not emit further signals afterward.
- onNext must not pass null.
- After cancel, the Publisher should not continue emitting signals.

The Publisher may emit signals synchronously while handling request(n), or schedule asynchronous emission. A Subscriber should not assume request always merely updates a counter and callbacks will arrive later.

## 7. How Does Backpressure Work?

Suppose a source can emit 100,000 items/second while a sink only processes 10,000 items/second. If the source keeps emitting and the system merely pushes items into a queue, the queue will grow until memory is exhausted or latency becomes unacceptable.

With backpressure, the Subscriber only requests the number of items it is capable of accepting. When its buffer is nearly full or processing is not yet finished, it defers the next request.

```mermaid
flowchart LR
    S["Source"] --> P["Publisher"]
    P --> Q["Bounded buffer"]
    Q --> C["Subscriber / Consumer"]
    C -->|"request(n)"| P
    C -->|"slow processing"| Q
```

### 7.1. Batch Demand

A Subscriber can request in batches:

1. Request 32 items.
2. Process items.
3. When enough items are processed or remaining demand is low, request 32 more.
4. Repeat until a terminal signal.

Large batches reduce the frequency of demand control calls but can increase the number of items in-flight in the pipeline. Small batches control memory better but can increase overhead.

### 7.2. Backpressure Is Not Synonymous with a Queue

A queue is a way to buffer data. Backpressure is a protocol for regulating demand/capacity. A system can use a bounded queue, request(n), pause/resume, or admission control to implement flow control.

An unbounded queue only masks the speed mismatch for a period of time; it does not solve a producer that is sustainably faster than the consumer.

### 7.3. Backpressure Across Multiple Operators

In a multi-stage graph, if the sink is slow, demand decreases from the sink through intermediate operators back to the source. Each operator must compute output demand and the number of inputs needed to produce that output.

For example, a filter drops 90% of records. If downstream requests 10 outputs, the filter may need to request more than 10 inputs from upstream to find 10 accepted records. This is why a Processor must manage demand according to the operator's semantics.

## 8. Processor: Both Receiver and Emitter

A Processor combines both interfaces:

```java
public interface Flow.Processor<T, R>
        extends Flow.Subscriber<T>, Flow.Publisher<R> {
}
```

A Processor receives T from upstream and emits R to downstream. Examples:

- MapProcessor: changes type or transforms records.
- FilterProcessor: emits only records satisfying a predicate.
- BatchProcessor: groups multiple records into a batch.
- AggregateProcessor: maintains state and emits aggregated results.
- ValidationProcessor: emits valid records and routes errors.

```mermaid
flowchart LR
    U["Upstream Publisher<T>"] -->|"onNext(T)"| PR["Processor<T,R>"]
    PR -->|"onNext(R)"| D["Downstream Subscriber<R>"]
    D -->|"request(n)"| PR
    PR -->|"request(m)"| U
```

A Processor needs to coordinate both sides:

- Receive a Subscription from upstream.
- Provide a Subscription to each downstream Subscriber.
- Translate downstream demand into appropriate upstream demand.
- Transform items, errors, and completion.
- Manage buffers/state if the two sides run at different speeds.

### 8.1. MapProcessor

With a map where one input produces exactly one output, demand can propagate nearly one-to-one: if downstream needs n outputs, the Processor needs at most n inputs, plus any inputs already buffered or being processed.

### 8.2. FilterProcessor

A filter can drop items. To satisfy n outputs, the Processor may have to request more than n inputs. If it requests exactly n and many items are dropped, downstream will not receive its full requested demand.

### 8.3. Batch/Aggregate Processor

A BatchProcessor may need to receive k inputs before emitting one batch. An AggregateProcessor may only emit upon receiving a watermark, timer, or completion. Downstream demand therefore does not necessarily translate into the same upstream demand.

### 8.4. A Processor Can Have Multiple Subscribers

If a Processor broadcasts output to multiple Subscribers, each subscriber has its own demand. The Processor needs to decide a policy when one subscriber is slow: maintain separate buffers, slow down everyone, drop items by policy, or cancel the slow subscriber. This is an important semantic decision, not just a threading detail.

## 9. Implementing a Subscriber with Batch Demand

Example of a Subscriber receiving integers and requesting two more items after every two processed items:

```java
import java.util.concurrent.Flow;

public final class BatchSubscriber implements Flow.Subscriber<Integer> {
    private Flow.Subscription subscription;
    private int received;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(2);
    }

    @Override
    public void onNext(Integer item) {
        System.out.println("received: " + item);
        received++;

        if (received % 2 == 0) {
            subscription.request(2);
        }
    }

    @Override
    public void onError(Throwable throwable) {
        System.err.println("stream failed: " + throwable);
    }

    @Override
    public void onComplete() {
        System.out.println("stream completed");
    }
}
```

This Subscriber illustrates batch demand. In a real application, you also need to handle cancellation, terminal state, thread safety if state is shared, and avoid letting unexpected exceptions escape from onNext.

Do not request more before having the capacity to accept new items if the goal is to keep buffers small. With asynchronous processing inside onNext, only request more after the corresponding work has completed or has been placed into a controlled bounded buffer.

## 10. SubmissionPublisher in the JDK

Java provides SubmissionPublisher<T> as a convenient Publisher implementation. It delivers items asynchronously to Subscribers via an Executor and uses a bounded buffer per Subscriber.

Key capabilities:

- subscribe(subscriber): registers a subscriber.
- submit(item): emits an item and may block when a buffer needs to wait for space.
- offer(item, onDrop): attempts non-blocking emission according to the overload and drop policy.
- close(): terminates normally.
- closeExceptionally(error): terminates with an error.
- getNumberOfSubscribers() and estimateMaximumLag(): observe approximate state.

### 10.1. submit and offer Differ

submit can block when a buffer is full until space becomes available. This applies backpressure to the thread calling submit, but means that thread can be blocked.

offer allows attempting emission without waiting indefinitely; if an item cannot be retained, the drop policy callback is invoked according to the overload used. The return value must be interpreted according to the API contract, where a negative result indicates that an item was dropped in the corresponding overload.

Do not choose a drop policy arbitrarily. If items are financial transactions or business commands, dropping can lose data. If items are telemetry where sample loss is acceptable, a drop policy may be appropriate.

### 10.2. Buffer Capacity

SubmissionPublisher maintains a buffer per subscriber. Capacity is the requested buffer limit, though the implementation may round it up to an internal suitable power/size. With many subscribers, total memory can grow with the number of subscribers and item size.

### 10.3. Executor

Constructors allow passing an Executor and maximum buffer capacity. If no executor is provided, SubmissionPublisher uses the JDK's default asynchronous execution facility. In server applications, consider a dedicated executor to isolate workloads and control lifecycle.

## 11. Java 17 Example: Publisher and Subscriber with Backpressure

Example using SubmissionPublisher, where the Subscriber requests two items at a time and the publisher emits a finite sequence of numbers.

Save as FlowBatchDemo.java:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public final class FlowBatchDemo {
    static final class BatchSubscriber
            implements Flow.Subscriber<Integer> {
        private final CountDownLatch done;
        private Flow.Subscription subscription;
        private int received;

        BatchSubscriber(CountDownLatch done) {
            this.done = done;
        }

        @Override
        public void onSubscribe(Flow.Subscription subscription) {
            this.subscription = subscription;
            subscription.request(2);
        }

        @Override
        public void onNext(Integer item) {
            System.out.println("received " + item);
            received++;
            if (received % 2 == 0) {
                subscription.request(2);
            }
        }

        @Override
        public void onError(Throwable error) {
            try {
                error.printStackTrace();
            } finally {
                done.countDown();
            }
        }

        @Override
        public void onComplete() {
            try {
                System.out.println("completed after " + received + " items");
            } finally {
                done.countDown();
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CountDownLatch done = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(executor, 8)) {
            publisher.subscribe(new BatchSubscriber(done));

            for (int value = 1; value <= 10; value++) {
                publisher.submit(value);
            }

            publisher.close();

            if (!done.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Subscriber did not finish");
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

The subscriber initially requests two items. After every two received items, it requests two more. The publisher has a bounded buffer of 8; if the subscriber cannot keep up, submit can wait until space is available in the buffer.

### 11.1. Notes on the Example

- SubmissionPublisher dispatches callbacks asynchronously via the executor.
- submit can block; do not call it on an event loop or latency-sensitive thread unless blocking is acceptable.
- CountDownLatch is only used for main to wait for the terminal signal in the example.
- Production requires appropriate timeout/shutdown policies, error reporting, and cancellation.
- Buffer capacity 8 is an example configuration, not an optimal value for all workloads.

## 12. Processor Design: Demand Mapping

A Processor is the hardest part because it must translate demand from downstream to upstream. The formula depends on the operator:

| Processor Type | Input/Output Relationship | Upstream Demand |
| --- | --- | --- |
| Map | 1 input -> 1 output | Nearly 1:1 |
| Filter | 1 input -> 0 or 1 output | May need more than downstream demand |
| FlatMap | 1 input -> 0..N outputs | Must bound concurrency and inner demand |
| Batch(k) | k inputs -> 1 output | Needs enough inputs for a batch |
| Aggregate | N inputs -> 1 or more outputs | Depends on trigger/window/flush |
| Buffer | 1 input -> 1 output after buffering | Needs capacity bounds |

### 12.1. One-to-One Map

If downstream requests 10 and there are no buffered items, a map processor can request 10 from upstream. Upon receiving an input, it maps and emits one output.

### 12.2. Filter

If downstream requests 10 but 8 of the first 10 inputs are dropped, the Processor can only emit 2 outputs. It needs to request more inputs until demand is met, upstream completes, or an error occurs.

### 12.3. FlatMap

One input can create multiple inner publishers. The Processor must manage the number of active inner subscriptions, aggregate demand, and buffers. Unbounded inner concurrency can create thousands of concurrent requests and lose resource control.

### 12.4. Batch

A BatchProcessor receives k items before emitting a List or batch object. If downstream requests one batch, upstream may need demand for k items. If the source terminates while a batch is incomplete, the processor needs a policy: emit the partial final batch, drop the batch, or report an error.

## 13. Threading and Signal Serialization

Reactive Streams allow asynchrony, but signals for a single subscription must be serialized according to the protocol. A Subscriber should not receive two concurrent onNext calls from the same subscription.

Some notes:

- The Publisher decides which thread executes callbacks.
- request(n) may cause the Publisher to emit signals synchronously or schedule them.
- Do not hold a lock when calling request/cancel if callbacks can be invoked reentrantly.
- Do not perform long blocking I/O inside onNext.
- If dispatching to another executor, use a bounded queue and tie demand to available slots.

SubmissionPublisher provides asynchronous dispatch and buffering. A custom implementation must itself guarantee serialization, memory visibility, cancellation, and terminal signals.

## 14. Error Handling and Terminal Signals

When a Publisher encounters an error, it calls onError and the subscription terminates. Do not use onError as an ordinary data item.

If you want to continue processing failed records separately, represent errors as data on a side output or use a result wrapper:

```java
record ProcessingResult<T>(
        T value,
        Throwable error
) {
    static <T> ProcessingResult<T> success(T value) {
        return new ProcessingResult<>(value, null);
    }

    static <T> ProcessingResult<T> failure(Throwable error) {
        return new ProcessingResult<>(null, error);
    }
}
```

Then a failed record can be routed to a DLQ without terminating the entire stream. Distinguish between:

- **Stream failure:** the entire subscription terminates with onError.
- **Record failure:** a single item is invalid, but the stream can continue according to policy.

### 14.1. Do Not Call onError and Then Continue onNext

onError is terminal. After emitting onError, the Publisher must not send further onNext or onComplete signals on that subscription.

### 14.2. Exceptions in Subscriber Callbacks

A Subscriber should catch and handle internal errors inside onNext. If a callback throws an exception, recovery behavior cannot be assumed to mean the Publisher will automatically call onError for the same subscriber; design callbacks not to throw or manage errors according to the implementation contract.

## 15. Cancellation and Resource Lifecycle

Cancellation can originate from:

- A Subscriber no longer needing data.
- A client disconnecting.
- A deadline expiring.
- One branch of a graph failing and policy requiring cancellation of remaining branches.
- Application shutdown.

A Publisher/Processor should release:

- Sockets or broker consumers.
- Database cursors.
- Timers and scheduled tasks.
- Queues/buffers.
- Inner subscriptions.
- Executors/resources that it owns itself.

Do not close a shared executor if the component does not own that executor. Distinguish externally injected resources from resources created by the Publisher itself.

## 16. Connecting Flow with Reactive Streams Libraries

The Flow API and Reactive Streams use the same four-role model, but different packages/types. A library may provide adapters to convert between java.util.concurrent.Flow and the library's Reactive Streams interfaces.

When integrating:

- Check whether the adapter preserves demand and cancellation.
- Check how errors and terminal signals are translated.
- Avoid creating unbounded queues at the adapter boundary.
- Check the null policy.
- Check threading and executors.
- Use the TCK or appropriate contract tests if writing a custom Publisher/Processor.

Simply renaming interfaces is not enough. The adapter must preserve proper protocol semantics.

## 17. Observability for Reactive Streams

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Requested demand | How many items the Subscriber has requested. |
| Emitted items | How many items the Publisher has emitted. |
| Buffered items / lag | Number of items waiting for the subscriber. |
| Processing latency | Time to process each item/batch. |
| Request-to-emission delay | Time from request until receiving an item. |
| Cancel count | Number of cancelled subscriptions. |
| Error count | Number of streams terminated by error. |
| Drop count | Number of items dropped according to policy. |
| Subscriber lag | Which Subscriber is consuming slowly. |

Do not use very high-cardinality customer IDs or event IDs as metric labels. You can use traces/logs for individual events and aggregate metrics by operator, source, or partition.

## 18. Testing Publisher, Subscriber, and Processor

Important test groups:

1. Subscriber receives onSubscribe before onNext.
2. Publisher does not emit beyond demand.
3. Additional requests cause the exact requested count to continue emitting.
4. Request(0) or negative requests lead to a protocol error.
5. Cancel prevents further emissions according to the contract.
6. onError/onComplete appear only once and are terminal.
7. No concurrent onNext on the same subscription.
8. Processor transforms items and demand properly.
9. Slow subscriber does not cause buffers to exceed designed limits.
10. Errors and cancellation propagate across multiple operators.

If implementing a general-purpose Publisher, Subscriber, or Processor yourself, run the corresponding Reactive Streams TCK. For application code using existing implementations, integration tests are still needed for buffers, drop policies, cancellation, and shutdown.

## 19. Common Design Pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Request(Long.MAX_VALUE) for every source | Effectively bypasses demand control on that subscriber. | Request in batches or by capacity. |
| Using unbounded queues between operators | Memory grows unboundedly when downstream is slow. | Bounded buffers and demand propagation. |
| Request(0) to pause | Violates the protocol. | Stop requesting more or cancel. |
| Calling blocking I/O in onNext | Blocks the signal thread and reduces throughput. | Use async I/O or a bounded executor. |
| Filter processor requests exact n inputs | May emit fewer than n outputs. | Replenish demand for dropped items. |
| Not handling upstream cancel | Source keeps consuming resources. | Propagate cancellation and clean up. |
| Calling onError then continuing onNext | Violates terminal semantics. | Terminate the subscription or route errors as data. |
| Using submit on an event loop | Event loop thread may block when buffer is full. | Use non-blocking mechanisms or a dedicated executor. |
| Using offer and ignoring drop results | Undetected data loss. | Measure drops and choose a business policy. |
| Assuming multiple subscribers always receive identical items | Wrong for Publishers with load-sharing/unicast semantics. | Define broadcast/multicast contracts. |
| Closing a shared executor | Breaks other components. | Only close resources you own. |
| Not testing signal ordering | Races and protocol violations are hard to detect. | Contract tests/TCK and concurrency tests. |

## 20. Process for Designing a Flow Pipeline

### Step 1 — Identify Source and Sink

Identify the data source, emission rate, item size, number of subscribers, and replay/broadcast requirements.

### Step 2 — Choose a Publisher Implementation

Use an existing implementation if suitable. If writing your own, comply with signal ordering, demand, cancellation, and terminal semantics.

### Step 3 — Define Subscriber Demand

Choose batch-based or capacity-based requesting. Set limits on items in processing and in-flight async tasks.

### Step 4 — Design the Processor Contract

Document input/output cardinality, state, ordering, error routes, and how demand is translated. For filter/flatMap/batch, compute demand based on required outputs.

### Step 5 — Choose Buffer and Overflow Policy

Choose bounded capacity based on memory budget and latency. Decide whether to block, drop, reject, or fail when the buffer is full.

### Step 6 — Choose Executor and Threading Model

Separate CPU, I/O, and event loops. Avoid blocking inside callbacks and control executor lifecycle.

### Step 7 — Define Errors and Cancellation

Distinguish stream failure from record failure. Specify terminal behavior, retry, DLQ, and resource cleanup.

### Step 8 — Measure and Test

Monitor demand, lag, buffers, latency, drops, errors, and cancellations. Test protocol compliance, slow subscribers, and shutdown.

## 21. Self-Assessment Exercises

**Exercise A — Roles.** Which component emits items, which requests demand, and which both receives and emits?

**Hint:** Publisher emits items; Subscriber calls request on Subscription; Processor is a Subscriber upstream and a Publisher downstream.

**Exercise B — Demand.** A Subscriber calls request(5), then receives 3 items. How much unfulfilled demand remains?

**Hint:** 2 items remain.

**Exercise C — Filter.** Downstream requests 10 outputs, but a filter drops 7 of the first 10 inputs. What must the Processor do?

**Hint:** Continue requesting upstream to find enough outputs, while keeping buffers/concurrency within bounds.

**Exercise D — Terminal signal.** After onError, may a Publisher continue emitting onNext?

**Hint:** No. onError is a terminal signal.

**Exercise E — Buffer.** Why is an unbounded queue not a backpressure solution?

**Hint:** It only postpones the problem; if the producer is consistently faster than the consumer, memory still grows unboundedly.

**Exercise F — SubmissionPublisher.** When can submit block and when can offer drop items?

**Hint:** submit can wait when a buffer has no space left; offer may decline to accept an item and invoke the drop policy depending on the overload used.

**Exercise G — Cancellation.** If a Subscriber calls cancel, can the Publisher roll back side effects already executed?

**Hint:** No. Cancellation stops subsequent processing on a best-effort basis; rollback requires separate transactions/compensation.

**Exercise H — Processor.** Why can a 10-item batch Processor not always pass request(1) directly from downstream as request(1) upstream?

**Hint:** One output batch requires up to 10 inputs, so demand must be converted according to the operator's cardinality.

## 22. Key Takeaways

**A Publisher emits data, a Subscriber receives data, a Subscription controls demand/cancellation, and a Processor combines receiving and emitting roles.** Java's Flow API standardizes this protocol so asynchronous components can coordinate with one another.

Backpressure is implemented through request(n), not by creating unbounded queues. Publishers must honor demand and terminal signals; Subscribers must request according to their capacity to consume; Processors must translate demand according to operator cardinality. During implementation, manage buffers, threading, errors, cancellation, and resource lifecycles as part of the contract.
