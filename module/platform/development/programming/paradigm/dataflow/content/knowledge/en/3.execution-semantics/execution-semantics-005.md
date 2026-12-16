# Proactive Data Transfer (Push) and On-Demand Retrieval (Pull)

In dataflow programming, graph nodes exchange data across directed edges. Yet knowing **data flows from node A to node B** is still not enough to understand how the system executes: who decides when data moves, whose pace dictates emission rate, and what happens when B is slower than A?

Two common organizations are:

- **Push:** the source proactively emits data or notifications to the receiver whenever results are ready. The receiver reacts to incoming data.
- **Pull:** the receiver proactively requests or fetches the next piece of data when it is ready to process it.

In practice, there is also **demand-regulated push**: the receiver subscribes and signals how many elements it can accept; the source proactively emits elements within that bound. Reactive Streams uses this model. Therefore, never equate an API having `onNext()` with "uncontrolled push," or equate `request(n)` with synchronously calling `next()`.

This lesson belongs to the **Execution Semantics** chapter of the `DATAFLOW_PROGRAMMING` module. Understanding push and pull helps design pipelines, stream joins, scheduling, backpressure, distributed data transfer, and choose between `CompletableFuture` and Reactive Streams.

## 1. Same Edge, Two Ways to Control Data Flow

Suppose task `P` reads sensor events and `C` writes each event to a data store:

```mermaid
flowchart LR
    P["P: Event source"] -->|"Event"| C["C: Process and write"]
```

The graph indicates **dependency/data transfer direction**. It does not specify whether `P` calls a callback on `C`, or `C` calls `poll()` to fetch events from `P`.

To specify execution semantics, three questions must be answered:

1. **Who initiates element transfer?** Does the producer emit first, or does the consumer request first?
2. **What if the consumer is not ready?** Block the source, wait in a buffer, throttle, drop data, or raise an error?
3. **When is emitting allowed to continue?** As soon as the producer creates data, after a new pull call, or after receiving more `demand`?

These choices directly affect **latency**, **throughput**, **in-flight element count**, and **memory**.

## 2. Push: The Source Proactively Emits Data

In the push model, the producer does not wait for the consumer to call and fetch each element via a pull protocol. When data is ready, the producer can actively send it to a callback, subscriber, queue, or another receiver.

```mermaid
sequenceDiagram
    participant P as Producer
    participant C as Consumer
    Note over P: Produce element A
    P->>C: onNext(A) / send A
    Note over P: Produce element B
    P->>C: onNext(B) / send B
    Note over C: Process received elements
```

This diagram illustrates **pure source-driven push**, without showing load-throttling mechanisms. Depending on the technology, sending may be a synchronous call on the same stack, an async event, or a queue write.

### Advantages

- **Fast reaction to events:** the producer can notify as soon as data appears, without waiting for the next polling cycle.
- **Natural for event-emitting sources:** UI events, state changes, network notifications, and many streaming pipelines are naturally expressed with callbacks or subscriptions.
- **Easy to compose detect → transform → forward stages:** each operator receives an element and produces output for the next operator.

### Limitations

Push **does not automatically guarantee** the consumer keeps up with data. If the producer emits faster, the system must provide buffering, blocking, throttling, or overload handling. A callback returning quickly does not mean the underlying work is complete, especially if it merely offloads more tasks onto an executor.

Push is also not synonymous with **multithreading**: synchronously invoking `listener.onEvent(event)` is still push in terms of control direction, even when producer and consumer run on the same thread.

### Simple Example: Source Pushing into a Callback

```java
import java.util.List;
import java.util.function.Consumer;

public class PushCallbackDemo {
    static void emitEvents(Consumer<String> receiver) {
        for (String event : List.of("A", "B", "C")) {
            receiver.accept(event); // Source proactively sends.
        }
    }

    public static void main(String[] args) {
        emitEvents(event -> System.out.println("Received: " + event));
    }
}
```

`emitEvents` decides when to invoke `receiver.accept(...)`. This example is **synchronous push**: if the callback is slow, the `accept()` call is slow too and the producer waits on the same thread. If you replace the callback with an unbounded queue and the producer does not wait, the risk of data buildup appears immediately.

## 3. Pull: The Receiver Requests Data When Ready

In the pull model, the consumer decides when to call `next()`, `read()`, `poll()`, or a similar API to receive data.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Producer / data source
    C->>P: next() / poll()
    P-->>C: element A
    Note over C: Finish processing A
    C->>P: next() / poll()
    P-->>C: element B
    Note over C: Finish processing B
```

Here the consumer pulls the next element only when capable of continuing. With a synchronous iterator, calling `next()` may immediately return an already-available value; with a remote source, `poll()` may wait, return empty, or return a batch depending on the API.

### Advantages

- **Consumer controls intake pace:** it can pause requests when busy.
- **Bounds concurrent work at the ingestion layer:** when fetching one element at a time and calling again only after processing finishes, the consumer's active workload is easy to track.
- **Easy to batch and schedule:** workers can `poll(100)` and then process or commit in batches.

### Limitations

- If the source has new events while the consumer hasn't called to fetch them, data may have to **wait** or be stored on the source side.
- Continuous polling when no data exists wastes resources; polling too infrequently increases latency.
- With remote sources, each pull can incur a round trip; batch fetching or allowing multiple in-flight requests can improve throughput.

**Pull also does not solve system-wide pressure on its own.** If an upstream producer continuously generates data, unpulled data still must be retained, blocked, or discarded somewhere. Bounded channels and overload contracts still need to be designed.

### Simple Example: Consumer Pulling from an `Iterator`

```java
import java.util.Iterator;
import java.util.List;

public class PullIteratorDemo {
    public static void main(String[] args) {
        Iterator<String> source =
                List.of("A", "B", "C").iterator();

        while (source.hasNext()) {
            String event = source.next(); // Consumer proactively fetches.
            System.out.println("Processing: " + event);
        }
    }
}
```

`Iterator` is a familiar example of in-process **synchronous pull**. It does not fully represent distributed pull: when reading over a network, you must also define timeouts, batching, retries, offsets, and how data is held before requests arrive.

## 4. Putting Push and Pull Side by Side

| Criterion | Proactive Push | On-Demand Pull |
|---|---|---|
| Party initiating data transfer | Producer | Consumer |
| Typical API | `onEvent(event)`, `onNext(item)` in active emission models | `next()`, `read()`, `poll()` |
| Latency when data arrives | Can be low if channel is ready | Depends on request timing and wait policy |
| Rate control | Needs signals, blocking, buffering, or overload policy | Consumer controls requests; upstream still needs protection |
| Pending element count | Depends on buffers and producer emission | Depends on pull calls, batches, and source storage |
| Common uses | Callbacks, event notifications, source-driven event streaming | Iterators, file readers, cursors, batch polling |
| Common risks | Producer overwhelms consumer | Polling overhead, sparse polling increases latency |

**Neither style is inherently faster by default.** Within the same application, you may use push at signal reception, pull when reading batches, and a demand-request mechanism when streaming over a network.

## 5. Reactive Streams: Pushing Data Within Granted Demand

Reactive Streams combines strengths of both directions: **the consumer grants intake permission** via demand; then **the publisher proactively emits** elements using asynchronous signals. Java provides these interfaces in `java.util.concurrent.Flow`.

Key components:

- `Flow.Publisher<T>`: data source allowing subscribers to register.
- `Flow.Subscriber<T>`: receives `onSubscribe`, `onNext`, `onError`, and `onComplete`.
- `Flow.Subscription`: represents the subscription relationship, providing `request(n)` and `cancel()`.
- `Flow.Processor<T,R>`: acts as both input subscriber and output publisher, used for a transformation stage in a pipeline.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe(subscriber)
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    Note over P: No new demand yet
    S->>P: request(1)
    P->>S: onNext(C)
    P->>S: onComplete() if ended
```

In this example, the subscriber grants a total of **three element permissions**: two from `request(2)` and one from `request(1)`. A compliant publisher must not call `onNext` beyond the granted demand. If items remain at the source while demand is 0, the publisher must wait for more demand or handle source-side data per its own policy.

This is a very easy point to misunderstand:

- `request(1)` is **not equivalent** to a synchronous `next()` call returning an item immediately.
- `request(n)` grants **permission to emit at most n elements**; it does not require the publisher to already have or immediately deliver all n elements.
- The subscriber does not directly pick the exact moment each `onNext` fires; the publisher emits asynchronously within demand bounds.
- `request(n)` is a **protocol-level backpressure** mechanism between publisher and subscriber. It does not guarantee external physical sources stop, nor does it guarantee zero internal buffering.

If a subscriber processes one item and calls `request(1)` only when ready for the next, consumption rate is clearly bounded. If the subscriber requests a large batch upfront, throughput may rise, at the cost of allowing more data to be sent over.

### Is Backpressure Just Pull?

No. **Synchronous pull** is typically driven by data-fetching calls from the consumer. **Backpressure** is the ability to communicate downstream capacity information back upstream so upstream adjusts its pace or volume in flight. `request(n)` expresses backpressure via **demand**, while bounded queues with blocking `put()` calls are another way. Both mechanisms can coexist.

For example, in a pipeline:

```mermaid
flowchart LR
    A["Source A"] --> B["Parse B"]
    B --> C["Validate C"]
    C --> D["Write D"]
    D -.->|"Upstream demand signal"| C
    C -.->|"Throttle upstream"| B
    B -.->|"Throttle upstream"| A
```

Data travels **left to right**, while intake-capacity signals propagate **from downstream back to upstream**. If `D` is slow, backpressure protects the whole line only if stages `C`, `B`, and `A` actually honor this signal. An operator inserting an unbounded queue in the middle can break intended memory limits.

## 6. Java Example: `Flow` Regulating Emission with `request(1)`

The standalone example below uses `SubmissionPublisher` to emit integers and a subscriber receiving them one at a time. The subscriber requests the next item only after finishing the current one.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;

public class DemandControlledFlowDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        CompletableFuture<Void> finished = new CompletableFuture<>();

        try {
            try (SubmissionPublisher<Integer> publisher =
                         new SubmissionPublisher<>(executor, 4)) {

                publisher.subscribe(new Flow.Subscriber<Integer>() {
                    private Flow.Subscription subscription;

                    @Override
                    public void onSubscribe(Flow.Subscription s) {
                        subscription = s;
                        s.request(1); // Initially grant permission for one item only.
                    }

                    @Override
                    public void onNext(Integer value) {
                        try {
                            // Simulate a slow consumer.
                            Thread.sleep(80);
                            System.out.println("Processed: " + value);
                            subscription.request(1); // Grant next only after done.
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            subscription.cancel();
                            finished.completeExceptionally(ex);
                        }
                    }

                    @Override
                    public void onError(Throwable error) {
                        finished.completeExceptionally(error);
                    }

                    @Override
                    public void onComplete() {
                        finished.complete(null);
                    }
                });

                for (int i = 1; i <= 10; i++) {
                    publisher.submit(i); // Producer proactively submits data.
                }
                publisher.close(); // Stop submitting, allowing stream completion.
                finished.orTimeout(5, TimeUnit.SECONDS).join();
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Save the code as `DemandControlledFlowDemo.java`, then run `javac DemandControlledFlowDemo.java` and `java DemandControlledFlowDemo` (Java 17 or later). When run successfully, the program prints `Processed: 1` through `Processed: 10` sequentially.

**Reading the semantics:**

1. `publisher.submit(i)` means the source **proactively submits** items; this is the push part.
2. `subscription.request(1)` means the subscriber **grants demand** for at most one new item; this is downstream throttling.
3. `onNext(value)` is called when the publisher has an item and sufficient demand. The subscriber finishes processing before granting more demand.
4. `SubmissionPublisher` has an **internal buffer** (here specified as max capacity 4 per subscriber; actual capacity may be adjusted by the implementation). `submit()` can block when the buffer is full. Therefore, `request(1)` does not mean the producer can only create one item across the whole system.
5. `finished` lets the example wait for `onComplete` or receive an error before exiting.

`SubmissionPublisher` is used here to demonstrate the `Flow` API, **not** as a durable message broker. The example does not provide checkpoints, durable retries, exactly-once delivery, or persistence after application crashes. Real systems also need timeout, cancellation, error, and I/O resource management policies.

## 7. Backpressure: What Happens When Source Is Faster Than Receiver?

Suppose a source generates an average `λ = 600` records/second, while the write step sustains `μ = 400` records/second. If the producer keeps emitting unboundedly without dropping data:

```text
Backlog growth rate ≈ λ - μ = 600 - 400 = 200 records/second.
```

With a bounded buffer of 1,000 records that starts empty, under a constant-rate model:

```text
Time until buffer full ≈ 1,000 / 200 = 5 seconds.
```

| Policy when consumer is slow | Consequence |
|---|---|
| Unbounded buffer | Delays overload but risks exhausting memory and raising latency |
| Bounded buffer + producer waits | Protects memory; can propagate pressure back to source |
| Pull when consumer is ready | Consumer controls intake; source must hold, block, or drop unfetched data |
| `request(n)` in Reactive Streams | Bounds `onNext` emission to demand; upstream must obey rules |
| Drop / sample / latest-only | Fits real-time data where sample loss is acceptable; unsuitable if every event must be saved |
| Add workers / partitions | Increases consumption capacity if work is parallelizable and bottleneck is resolved |

The 5-second figure is purely an illustrative calculation. In reality rates fluctuate, buffers may already hold items, the producer may block, and other stages have queues too. Monitor **arrival rate, processing rate, queue depth, wait time, in-flight count, and end-to-end latency**, rather than looking solely at average throughput.

Increasing buffer size helps absorb brief traffic bursts; it does not resolve sustained rate mismatches. If every event must be kept, the architecture needs reliable storage and mechanisms to slow down sources or scale up processing capacity.

## 8. Scheduling, Joins, and Distribution: What Difference Do Push/Pull Make?

### 8.1. Scheduling and CPU Utilization

In **push**, the source can trigger processing as soon as data is ready. If downstream work is heavy, you must limit how many callbacks/tasks can run concurrently, avoiding spawning an unbounded task per element.

In **pull**, a worker can choose when to fetch a new batch after finishing the previous one. This makes it easy to cap concurrency by poll loops or batch counts, though empty-poll costs and timeouts must be managed to avoid wasting CPU.

In both models, choosing executors and threads only decides where work runs; it **does not replace** defining buffer sizes and concurrency caps.

### 8.2. Fan-in: Joining Multiple Sources

Suppose you need to join **order** data with **payment** data. Two asynchronous streams can deliver elements at different times:

```mermaid
flowchart LR
    O["Order stream"] --> J["Join by orderId"]
    P["Payment stream"] --> J
    J --> R["Joined order"]
```

With push, the join operator receives events from each side and must store state waiting for the missing partner. With pull, the operator can request data from each source, yet still must decide **which source to fetch from first** and how to match elements. Waiting indefinitely on a slow branch can cause the other branch to back up.

Key-matching rules, time windows, timeouts, and late-data handling must be specified separately. Choosing push or pull alone does not solve matching elements correctly.

### 8.3. Distributed Systems

In distributed architectures, push can be a producer sending messages to a broker/consumer; pull can be a consumer polling a broker for batches. Both must address:

- **Acknowledgements/offsets:** receiving data differs from business-level processing success.
- **Retries and idempotency:** does reprocessing produce duplicate side effects?
- **Ordering:** is order guaranteed per partition or globally?
- **Backlog and storage:** when consumers pause, who is responsible for holding data?
- **Timeouts and reconnects:** when the network fails, how do producer/consumer know how far delivery progressed?

A broker supporting consumer polling may still receive data pushed in from upstream. **Push and pull describe a specific communication boundary**, so a full system often has multiple boundaries using different mechanisms.

## 9. Distinguishing `CompletableFuture` from Element Streams

`CompletableFuture<T>` represents **a single result that will complete** in the future. Once ready, dependent steps can be triggered:

```java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(() -> "data")
                .thenApply(value -> value.toUpperCase());

System.out.println(result.join());
```

This exhibits **result-dependency dataflow**: `thenApply` transforms only after the prior future succeeds. However, it is not a protocol for an infinite multi-element stream, lacks a `request(n)` mechanism, and does not throttle how many `supplyAsync` tasks are spawned.

Conversely, `Flow.Publisher<T>` describes a sequence of elements plus completion/error signals; subscribers can request one by one or in batches. If downstream processes elements asynchronously, demand must be coordinated with **actual remaining intake capacity**, rather than calling `request(1)` immediately after tossing work onto an unbounded queue.

A system can use both: `CompletableFuture` for individual I/O operations and Reactive Streams for flows of requests or events passing through multiple stages.

## 10. Choosing the Right Model

When designing an edge in a dataflow graph, identify **the semantics to guarantee** before picking an API.

| Scenario | Often suitable approach | Points to verify |
|---|---|---|
| UI click events or state changes | Push callback/event | Avoid heavy work blocking the UI thread |
| Reading a collection or file in a loop | Pull iterator/reader | Memory usage and per-element processing time |
| Worker reading batches from a broker at its own pace | Batch pull/poll | Poll interval, offsets, retries, backlog |
| Continuous event pipeline needing downstream throttling | Demand-regulated push/backpressure | `request(n)`, buffers, cancellation, errors, executor |
| Computation running only after two results are ready | `CompletableFuture` or DAG task | Dependencies, errors, timeouts, concurrency |
| Telemetry stream allowed to drop stale samples on overload | Push or pull with latest/drop policy | Is data loss truly permitted? |

Several design principles apply across all three approaches (push, pull, demand-regulated push):

1. **Bound pending items:** define capacity and maximum in-flight tasks.
2. **Define data-loss semantics:** when buffers fill, block, retry, drop samples, or fail?
3. **Control sync/async boundaries:** callbacks can block producers, while executors can hide growing queues.
4. **Distinguish stream end from errors:** never treat the absence of new elements as completion.
5. **Measure end-to-end:** high throughput paired with a large queue backlog can still yield unacceptable latency.

## 11. Practice Exercises

An application receives sensor events at an average rate of **900 elements/second** and writes to a database capable of **600 elements/second**. For several minutes the system experiences a load spike; **no data may be lost**.

Answer the following:

1. With pure push where the producer writes to an unbounded queue, at what rate will the backlog grow during this load phase?
2. With a bounded queue of 1,200 slots, initially empty and at constant rates, ideally how long until the queue is full?
3. If the consumer uses `Flow.Subscription.request(1)`, is the publisher allowed to invoke two consecutive `onNext` calls before receiving new demand?
4. Does `request(1)` guarantee the physical sensor source stops emitting when the database slows down?
5. In a system requiring zero data loss, what mechanisms should be defined when downstream is slow for an extended period?

**Suggested Answers:**

1. The backlog grows at roughly `900 - 600 = 300 elements/second`.
2. About `1,200 / 300 = 4 seconds`, excluding variance, buffers at other layers, and coordination overhead.
3. No. A protocol-compliant publisher may only emit up to the granted demand; receiving more requires newly granted requests.
4. No. A physical source may keep generating data; throttling propagation, storage, or overload handling at the source boundary is needed.
5. You must specify bounded buffers and durable storage, source blocking/throttling capability, retries, acknowledgements, concurrency limits, idempotency, and a plan to scale consumer capacity.

### Key Takeaways

**Push** answers "when data is ready, how does the source proactively emit it?". **Pull** answers "when the receiver is ready, how does it fetch the next part?". **Reactive Streams** lets the publisher emit data within the **demand** granted by the subscriber. When designing dataflow streams, explicitly state **who controls transmission pace**, **where data waits**, **what the limits are**, and **how rate mismatches between the two sides are handled**.
