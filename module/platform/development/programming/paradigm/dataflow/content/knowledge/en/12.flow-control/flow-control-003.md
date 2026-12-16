# Backpressure and Demand Signaling

## Lesson Objectives

In **Dataflow Programming**, data flows through multiple processing nodes. If a source emits faster than downstream can process, data accumulates in queues, buffers, or intermediate memory regions. When backlog grows continuously, the system can suffer increased latency, exhaust memory, and eventually lose availability.

**Backpressure** is a mechanism for downstream to communicate its capacity to accept data to upstream, helping regulate the volume of data emitted into the pipeline. A common approach is **demand signaling**: the subscriber requests a number of items, and the publisher only emits within the limit of unfulfilled demand.

After this lesson, the learner will be able to:

- Explain why producer and consumer rates must be coordinated.
- Distinguish backpressure, bounded queues, rate limiting, and load shedding.
- Describe item-count demand, credits, and transmission windows.
- Understand the rules for `request(n)`, `onNext`, `onError`, `onComplete`, and `cancel` in Reactive Streams.
- Design backpressure across multiple stages, buffers, fan-out, and asynchronous boundaries.
- Choose policies when downstream is slow or a queue is full.
- Implement Java 17 Flow/`SubmissionPublisher` examples and test load, backlog, and cancellation.

## 1. Why does a pipeline need flow control?

A simple pipeline:

~~~mermaid
flowchart LR
    S["Source<br/>1,000 events/s"] --> P["Transform"]
    P --> Q["Buffer / Queue"]
    Q --> K["Sink<br/>600 events/s"]
~~~

If the source emits 1,000 events/second while the sink only processes 600 events/second, an average of 400 events/second remain unprocessed. Without a throttling or data-shedding mechanism:

\[
\text{backlog growth} = \lambda_{\text{in}} - \mu_{\text{out}}
\]

In the example:

~~~text
λ_in  = 1,000 events/s
μ_out =   600 events/s
growth =  400 events/s

After 60 seconds:
backlog grows by about 400 × 60 = 24,000 events
~~~

A larger queue only delays when it fills up. It does not fix a situation where the source continuously emits faster than consumption capacity.

### Consequences of uncontrolled backlog

- **Memory pressure:** the queue retains more and more objects and payloads.
- **Increased latency:** events wait longer before reaching processing steps.
- **GC overhead:** many long-lived objects increase garbage collection pressure.
- **Timeouts and retries:** requests expire, callers retry, and load increases further.
- **Failure amplification:** one slow sink causes multiple preceding stages to stall.
- **Data loss:** the system may OOM, drop, or reject events when resources run out.

Backpressure helps a pipeline adjust its rate to its acceptance capacity. The goal is to keep pending work within manageable limits while preserving data according to the contract.

## 2. Backpressure, demand, and bounded queues

Three related yet distinct concepts:

| Concept | Role | Example |
|---|---|---|
| **Bounded queue** | Caps the number of items or bytes that can wait | A FIFO holding at most 500 tokens |
| **Backpressure** | Coordinates upstream and downstream speeds | A slow consumer causes the producer to slow emission |
| **Demand signaling** | How acceptance capacity is expressed | Subscriber calls `request(32)` |

A bounded queue is a resource limit. When full, it can block the producer, reject, drop, or spill to another storage tier. Backpressure is a coordination mechanism so that filling up does not unexpectedly turn into data loss or memory exhaustion.

### Push and pull

**Push-based:** the producer actively pushes data. The consumer must accept it or maintain a buffer to absorb the arrival rate.

**Pull-based:** the consumer actively requests the next item. The producer only creates/emits data when requested.

~~~mermaid
flowchart LR
    subgraph Push
      P1["Producer"] -->|"pushes continuously"| C1["Consumer"]
    end
    subgraph Pull
      C2["Consumer"] -->|"request / pull"| P2["Producer"]
      P2 -->|"emits within demand limit"| C2
    end
~~~

Reactive Streams still sends data signals in the publisher → subscriber direction (`onNext`), but the subscriber sends demand upstream via `request(n)`. This is a protocol coordinating push and pull.

### Backpressure is not synonymous with rate limiting

| Mechanism | Limits by | Purpose |
|---|---|---|
| Backpressure | Downstream's demand/acceptance capacity | Avoid sending more than the consumer can handle |
| Rate limiting | Rate over time | E.g., at most 100 requests/second per quota |
| Concurrency limiting | Number of concurrently active tasks | E.g., at most 20 in-flight requests |
| Load shedding | Dropping or rejecting load under overload | Protect the system from exceeding thresholds |
| Buffering | Temporarily storing early-arriving data | Absorb short bursts |

These mechanisms can work together. Backpressure does not automatically ensure a service respects a per-minute API quota; rate limiting also does not automatically ensure queues have bounded memory.

## 3. Item-count demand signaling

In Reactive Streams, a subscriber sends demand via:

~~~java
subscription.request(n);
~~~

`n` is the number of additional items the subscriber is ready to receive. The publisher must not emit more `onNext` signals than total unfulfilled demand.

Example:

~~~text
Subscriber: request(3)
Publisher:  onNext(A)
            onNext(B)
            onNext(C)
            // Demand exhausted; cannot emit D yet.

Subscriber: request(2)
Publisher:  onNext(D)
            onNext(E)
~~~

New demand is added to remaining demand. If the subscriber requested 3, received 1 item, and then called `request(2)`, total remaining demand becomes 4.

### Important rules

- `request(n)` must have `n > 0`. Zero or negative values violate the protocol and lead to `onError` per the contract.
- Cumulative demand is capped to avoid overflow; `Long.MAX_VALUE` is commonly used to represent unbounded demand.
- The publisher only emits `onNext` within the demand it has received.
- Signals to a subscriber on the same subscription must be serialized; never invoke `onNext` concurrently on the same subscriber.
- `onError` and `onComplete` are terminal signals. After a terminal signal, the subscription emits no further `onNext`.
- `cancel()` notifies the publisher that the subscriber no longer wants data; the publisher should stop emitting and release resources when possible.

A subscriber that does not call `request` creates no initial demand; the publisher must not emit items on its own simply because data is available.

### Item-count demand differs from byte-based demand

`request(100)` means requesting at most 100 items, not at most 100 KiB. If one item can hold a 20 MiB image, count-based demand can still create heavy memory pressure.

With variable payloads, you should combine:

- Per-item size limits.
- In-flight item count limits.
- Total buffer byte limits or weighted credits.
- Passing references to stored objects instead of keeping large payloads in RAM, when appropriate.

## 4. How demand propagates backward through a pipeline

A pipeline has multiple stages:

~~~mermaid
flowchart LR
    S["Source"] --> A["Map"]
    A --> B["Async transform"]
    B --> C["Buffer"]
    C --> D["Subscriber / Sink"]
    D -.->|"request / demand"| C
    C -.->|"throttles upstream"| B
    B -.->|"throttles upstream"| A
    A -.->|"throttles upstream"| S
~~~

When the sink needs more data, demand propagates through operators back toward the source. Each stage must respect demand, the items it currently holds, and its internal buffers/prefetch.

### A synchronous stage

With a synchronous one-in, one-out map:

~~~text
1 input token -> 1 output token
~~~

Demand for one output generally corresponds to demand for one input, provided there is no filtering, buffering, or cardinality-changing transformation.

### Stages that change cardinality

| Operator | Input/output relationship | Impact on demand |
|---|---|---|
| `map` | One in, one out | Roughly 1:1 demand propagation |
| `filter` | One in, may produce none out | May need to pull extra inputs to satisfy one output |
| `flatMap` | One input can produce many async outputs | Must manage concurrency and inner stream demand |
| `buffer(n)` | Groups n inputs into one batch | One output batch corresponds to multiple inputs |
| `window(n)` | Splits stream into groups/windows | Must manage each window's subscription and buffer |
| `take(n)` | Emits at most n items | Cancels upstream once count is reached |
| `reduce` | Many inputs produce one result | Usually must consume the whole source or reach termination |

You cannot always pass `request(n)` unchanged through every operator. A stage must translate demand according to its transformation's contract.

### Prefetch and async boundaries

An async operator often requests a batch of items ahead of time to keep workers busy, called **prefetch**. This increases throughput under latency, but creates extra buffers and in-flight data.

For example, downstream only needs one result right now, yet an async stage has already prefetched 64 items. The system may be holding data across:

- Operator buffers.
- Currently running tasks.
- Worker waiting queues.
- Publisher/subscriber buffers.

Therefore, evaluating backpressure must account for **all buffer boundaries**, not just the visible queue at the end of the pipeline.

## 5. Bounded buffering and overload policies

A finite buffer absorbs short bursts. When full, the system must have a clearly defined policy.

| Policy | Behavior | Appropriate when | Trade-offs |
|---|---|---|---|
| **Block** | Producer waits until a slot opens | Blocking is safe and every event must be kept | Can cause deadlock or tie up workers |
| **Buffer bounded** | Stores up to limit then signals overflow | Want to absorb bursts within budget | Beyond limit, further handling is still needed |
| **Reject / error** | Signals failure when unable to accept | Caller can retry or route errors | Requires clear contract for unaccepted events |
| **Drop newest** | Discards newly arriving item | Newer data is less critical under overload | Loses latest updates |
| **Drop oldest** | Evicts oldest item | Only care about fresher state | Loses unprocessed history |
| **Keep latest** | Keeps only the newest value | Telemetry/state snapshots | Unsuitable for events requiring completeness |
| **Spill to disk/broker** | Moves backlog to durable storage | Must retain data across long bursts | Increases I/O, latency, operational complexity |

**An unbounded buffer is not backpressure.** It allows upstream to keep emitting while downstream is slow, causing backlog to grow until resources run out.

### Calculating buffer capacity

For a queue with initial occupancy `q0`, roughly steady arrival rate `λ` and departure rate `μ`, and observation time `t`:

\[
q(t) \approx q_0 + \max(0,\lambda-\mu)t
\]

If the queue starts empty, the source emits 900 events/second, and the sink processes 750 events/second for 20 seconds:

~~~text
backlog ≈ (900 - 750) × 20
        = 3,000 events
~~~

This is a simple estimate. Bursts, per-event latency, retries, and consumer variance can push peak occupancy higher.

If each event averages 8 KiB, 3,000 events correspond to about 23.4 MiB of payload (excluding object overhead, queue nodes, metadata, and intermediate copies). Hence you should bound both count and bytes when payloads are large or variable.

### Little's Law

In a stable system:

\[
L = \lambda W
\]

Where:

- `L`: average number of items in the system.
- `λ`: average throughput (items/second).
- `W`: average residence time in the system (seconds).

If a pipeline processes 500 events/second and each event stays in the pipeline an average of 0.4 seconds, the average number of in-flight events is roughly 200. This is an **average value**, not a safe maximum capacity; buffers must account for bursts and variance.

## 6. Reactive Streams and Flow API in Java

Reactive Streams defines an asynchronous, non-blocking protocol with backpressure. In the JDK, `java.util.concurrent.Flow` provides the corresponding interfaces:

| Reactive Streams | Java Flow |
|---|---|
| `Publisher<T>` | `Flow.Publisher<T>` |
| `Subscriber<T>` | `Flow.Subscriber<T>` |
| `Subscription` | `Flow.Subscription` |
| `Processor<T, R>` | `Flow.Processor<T, R>` |

A subscriber typically implements:

~~~java
public void onSubscribe(Flow.Subscription subscription);
public void onNext(T item);
public void onError(Throwable throwable);
public void onComplete();
~~~

### Java 17: subscriber processes one item at a time before requesting more

The following example uses `SubmissionPublisher` with a bounded buffer and a subscriber that requests only one item at a time:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;

public class DemandDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch completed = new CountDownLatch(1);

        try (SubmissionPublisher<Integer> publisher =
                 new SubmissionPublisher<>(executor, 2)) {

            publisher.subscribe(new Flow.Subscriber<>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription subscription) {
                    this.subscription = subscription;
                    subscription.request(1); // Initial demand: one item.
                }

                @Override
                public void onNext(Integer item) {
                    System.out.println("Processing " + item);
                    try {
                        Thread.sleep(200); // Simulate slow consumer.
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        subscription.cancel();
                        completed.countDown();
                        return;
                    }
                    subscription.request(1); // Only request next after processing.
                }

                @Override
                public void onError(Throwable error) {
                    System.err.println("Stream failed: " + error);
                    completed.countDown();
                }

                @Override
                public void onComplete() {
                    System.out.println("Stream completed");
                    completed.countDown();
                }
            });

            for (int value = 1; value <= 5; value++) {
                publisher.submit(value);
                System.out.println("Submitted " + value);
            }

            publisher.close();
            completed.await();
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Run with Java 17:

~~~text
javac DemandDemo.java
java DemandDemo
~~~

The interleaving of `Submitted` and `Processing` lines may vary. The subscriber does not request another item until it finishes processing the current item. `SubmissionPublisher`'s buffer is bounded per subscriber; when full, `submit()` can wait until space opens. Thus the main thread may block temporarily when the producer outpaces the subscriber.

The example illustrates item-by-item demand. Real applications can request in batches (`request(32)`) to reduce callback overhead, while balancing throughput against in-flight count and memory.

### Batched `request(n)`

~~~java
subscription.request(32);
~~~

The subscriber indicates it can receive up to 32 additional items. Once enough are received and processed, it can request 32 more. Batched demand often improves throughput, though it does not require the publisher to emit all 32 immediately; the publisher may emit fewer if data is not yet ready or the stream completes.

### Cancellation

~~~java
subscription.cancel();
~~~

Cancellation notifies the publisher that the subscriber is no longer interested in data. The publisher should stop sending to that subscriber and free resources where possible. Canceling a subscription does not automatically roll back side effects already performed, nor does it necessarily cancel external tasks already started outside the publisher.

## 7. Reactor: shaping demand and bounding prefetch

Project Reactor provides operators to coordinate demand, prefetch, and buffering. Example:

~~~java
Flux.range(1, 1_000)
    .limitRate(64)
    .publishOn(Schedulers.parallel(), 32)
    .map(this::transform)
    .subscribe(this::store);
~~~

This is a structural example; `transform` and `store` are application functions. `limitRate(64)` splits demand into smaller batches to cap outstanding upstream requests. `publishOn(..., 32)` introduces an async boundary with the specified prefetch for that operator.

`limitRate` is not a per-second quota and does not bound the application's entire memory. `publishOn` has its own buffer; other operators may also maintain internal prefetch or queues.

### Common overflow policies

In Reactor, several common operators include:

| Operator | Meaning |
|---|---|
| `onBackpressureBuffer(maxSize)` | Buffers items when downstream cannot keep up; signals overflow beyond the limit |
| `onBackpressureDrop()` | Drops arriving items while downstream cannot accept per operator policy |
| `onBackpressureLatest()` | Keeps the latest value while downstream is slow |
| `onBackpressureError()` | Signals an error when demand capacity is exceeded |
| `limitRate(n)` | Splits upstream demand into smaller batches |

Choose operators according to data semantics. `onBackpressureDrop` may fit telemetry that does not need every sample, but not transactions requiring reconciliation. A bounded `onBackpressureBuffer` still needs overflow handling; using an unbounded buffer can let backlog grow until memory runs out.

## 8. Backpressure across fan-out and multiple subscribers

One publisher can emit to multiple subscribers:

~~~mermaid
flowchart TD
    P["Publisher"] --> A["Subscriber A<br/>fast"]
    P --> B["Subscriber B<br/>slow"]
    P --> C["Subscriber C<br/>medium"]
~~~

Each subscriber has its own demand and processing speed. A multicast publisher must specify how slow subscribers are handled:

- **Per-subscriber buffer:** retains data for slow subscribers, at a memory cost proportional to subscriber count and backlog.
- **Slowest subscriber controls:** emission rate is limited by the slowest subscriber.
- **Drop for slow subscriber:** protects other subscribers, but that subscriber loses data.
- **Disconnect slow subscriber:** frees resources, though the subscriber must be able to reconnect/replay.
- **Durable broker:** stores data by offset so subscribers consume independently.

Do not assume that because one subscriber requests many items, all other subscribers are ready too. Across multiple branches, demand must be managed per subscription or according to a defined multicast policy.

### Fan-out and memory

With `N` subscribers, each having an average backlog of `B_i` items, total waiting items can approach:

\[
B_{\text{total}} = \sum_{i=1}^{N} B_i
\]

If the publisher keeps a payload copy per subscriber, memory scales with branch count. If it holds a single immutable payload and queues store references, the main payload can be shared, though references, metadata, and object lifetimes still consume memory.

### Fan-in

When multiple upstreams feed one downstream, downstream needs sufficient demand/queueing for the combined input rate. If three upstreams each emit 500 events/second while the sink processes only 900 events/second:

~~~text
λ_total = 500 + 500 + 500 = 1,500 events/s
μ_sink  = 900 events/s
backlog growth ≈ 600 events/s
~~~

Throttling individual upstreams can allocate credits by weights or quotas. Letting one source consume all demand can starve the others.

## 9. Credit-based flow control in distributed systems

Across networks or distributed systems, sender and receiver do not share a call stack. **Credit-based flow control** can be used:

1. The receiver advertises the number of slots or bytes it can accept.
2. The sender transmits only within the credit limit.
3. The receiver consumes data and frees resources.
4. The receiver grants additional credits.

~~~mermaid
sequenceDiagram
    participant R as Receiver
    participant S as Sender
    R->>S: CREDIT(100)
    S->>R: DATA 1..100
    Note over R: Process and free buffer
    R->>S: CREDIT(50)
    S->>R: DATA 101..150
~~~

Credits can be measured in messages, bytes, or slots. When message sizes vary widely, byte-based credits bound memory better than message-count credits.

### Sliding window

A protocol may allow at most `W` unacknowledged messages:

~~~text
window size = 4
sent:      1 2 3 4
acknowledged: 1 2
available credits = 2
next send: 5 6
~~~

When the receiver acknowledges two messages, the sender may transmit two more. A larger window boosts throughput over high-latency networks, while increasing in-flight data and required memory.

### Credits must bind to the right scope

In distributed environments, specify:

- Which connection, partition, stream, or subscriber does a credit belong to?
- Are credits granted in bytes, messages, or batches?
- On reconnect, are old credits still valid?
- Does ACK confirm receipt, processing, or durable commit?
- How does the sender handle duplicates/retries?
- If the receiver crashes, where is buffered data recovered from?

If ACK only means "received into RAM", the sender can lose data if the receiver crashes. For critical data, define the commit boundary and use appropriate durable logs/checkpoints.

## 10. Backpressure, concurrency, and ordering

Bounding demand does not automatically guarantee sequential item processing. A stage can receive 32 items and launch 32 asynchronous tasks. If tasks finish out of input order, results may also arrive downstream out of order.

| What to control | Appropriate mechanism |
|---|---|
| Number of requested items | Demand `request(n)` |
| Number of running async tasks | Concurrency limit |
| Number of waiting items | Bounded buffer |
| Output ordering | Ordered operator / sequence number |
| Per-second rate | Rate limiter |
| Duplicates on retry | Idempotency / deduplication |
| Total payload memory | Byte budget / weighted credit |

For example, a demand of 100 lets the publisher emit up to 100 items per the protocol, yet if each item triggers 10 sub-tasks, total downstream calls can exceed 100 unless code limits concurrency.

### An in-flight budget formula

~~~text
in_flight =
    source_prefetch
  + operator_buffers
  + async_tasks
  + sink_queue
  + retry_buffer
~~~

This is an estimation model; some items may appear in multiple regions if references are shared. When sizing memory, avoid double-counting shared payloads while still accounting for metadata and actual copies.

## 11. Observing and diagnosing backpressure

Metrics to monitor:

| Metric | Meaning |
|---|---|
| `requested_total` | Total demand requested |
| `emitted_total` | Items emitted by the publisher |
| `consumed_total` | Items completely processed |
| `in_flight` | Items emitted but not yet finished processing |
| `queue_depth` | Number of waiting items |
| `queue_capacity` | Buffer limit |
| `queue_wait_seconds` | Wait time inside the buffer |
| `processing_seconds` | Processing duration |
| `dropped_total` | Number of dropped items |
| `overflow_total` | Number of times the buffer exceeded its limit |
| `cancelled_subscriptions` | Number of cancelled subscriptions |
| `oldest_pending_age` | Age of the oldest waiting item |

Do not use `eventId` as a metric label if cardinality can grow per event. Use stable dimensions such as stage, operator, subscriber, partition, or outcome; event-level details belong in logs/tracing.

### Distinguishing symptoms

| Symptom | Possible cause | Investigation path |
|---|---|---|
| Queue always full | Consumer slower than source or prefetch too large | Measure in/out rates, processing, and buffers |
| Empty queue yet high latency | Waiting on I/O, scheduler, or dependencies | Inspect traces and processing times |
| Low `request` count | Downstream has not requested more | Check subscriber and demand logic |
| Rising drops | Overflow policy is discarding data | Check rates and business policy |
| One slow subscriber stalls publisher | Multicast governed by the slowest branch | Inspect per-subscriber buffers/demand |
| Memory rises despite small queue | Payloads sit in async tasks or other buffers | Measure all in-flight work and heap |
| Retries rise when sink is slow | Timeouts create repeat load | Limit retries, concurrency, and timeouts |

### Testing backpressure

1. Slow down the consumer in a controlled way and verify the source throttles or the queue stops at its limit.
2. Set a very small buffer to verify overflow behavior.
3. Inject a burst then restore consumer speed, measuring backlog drain time.
4. Cancel a subscription mid-stream and verify the publisher releases resources.
5. Add fast and slow subscribers to observe fan-out policy behavior.
6. Generate mixed small/large payloads to test byte-based limits.
7. Simulate sink errors and retries to verify no events are lost or duplicated.
8. Verify ordering and correlation IDs under concurrent task execution.

Do not rely on `Thread.sleep()` as proof of a fixed concurrency order. Use latches, test publishers, or virtual schedulers to control emission and consumption timing.

## 12. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using an unbounded buffer "not to lose data" | Backlog grows until memory runs out | Bounded buffer, demand, and durable spill |
| Never calling `request(n)` | Subscriber receives no data | Initialize demand and replenish after processing |
| Calling `request(Long.MAX_VALUE)` at every stage | Effectively disables demand control | Choose bounded batch/prefetch sizes |
| Confusing request count with byte budget | Large payloads can still exhaust RAM | Weighted credit or payload size limits |
| Using drop for transactions needing completeness | Silent event loss | Reject/backpressure/durable queue |
| Bounding only the final queue | Operator/async task buffers still bloat | Measure and bound every boundary |
| One slow subscriber stalls all branches | Fan-out lacks isolation | Per-subscriber buffer/quota or policy |
| Unbounded retries under overload | Retry storm and growing backlog | Retry budget, backoff, jitter, concurrency limit |
| Treating `cancel` as rollback | Already-executed side effects persist | Transactions/idempotency/compensation |
| Treating backpressure as rate limiting | Time-based quotas still violated | Combine with token bucket or rate limiter |

## 13. Applied exercises

### Exercise 1 — Calculate backlog

A source emits 1,500 events/second; a sink processes 1,100 events/second. The queue starts empty. Calculate how much backlog grows after 45 seconds without backpressure or drops.

**Hint:** rate difference is 400 events/second; backlog grows by about 400 × 45 = 18,000 events.

### Exercise 2 — Batched demand

A subscriber calls `request(5)`, receives 2 items, and then calls `request(3)`. How many more items can the publisher emit before needing additional demand? Explain why demand accumulates.

**Hint:** after 2 items, 3 remain; requesting 3 more yields total demand of 6. The publisher can emit up to 6 more items if data is available and the subscription has not terminated.

### Exercise 3 — Count vs. bytes

A subscriber requests 100 items. Each item can range from 1 KiB to 10 MiB. Why is requesting 100 insufficient to guarantee memory bounds? Propose a contract bounding both count and bytes.

### Exercise 4 — Choose an overflow policy

Propose a buffer-full policy for: (a) payment transactions, (b) temperature telemetry needing only the latest value, (c) audit logs that must be kept in full. Explain why drop-oldest only fits certain data types.

### Exercise 5 — Fan-out with a slow subscriber

A publisher emits to three subscribers, one of which is much slower. Compare per-subscriber buffers, slowest-subscriber controls, dropping, and a durable broker. When must ordering be preserved per subscriber?

### Exercise 6 — Credit-based flow control

A receiver grants 64 credits, one credit per message. The sender transmits 48 messages, and the receiver processes and acknowledges 32 messages. Calculate remaining credits under a simple window model and how many additional messages the sender can send. If payload sizes vary, how should the model change?

**Hint:** 16 unused credits remain; after ACKing 32 messages, the receiver can grant 32 more credits. Total new sending allowance is 48 messages if new credits add to the 16 remaining credits. With variable payloads, use byte credits or weighted credits.

### Pre-production pipeline checklist

- Does the source receive demand or credits from downstream?
- Does each operator translate demand accurately for its input/output cardinality?
- Are prefetch, queues, and async tasks bounded?
- Are both item counts and bytes bounded when payloads vary?
- Is the queue-full policy explicitly block, reject, drop, latest, or spill?
- Does the policy match data semantics and reconciliation requirements?
- Does fan-out manage demand separately per subscriber?
- Can retries and cancellation create duplicates or partial side effects?
- Do metrics track demand, in-flight count, queue depth, latency, overflow, and drops?
- When a consumer slows down or stops, does the pipeline recover and drain backlog within an acceptable time?

Backpressure is effective when **acceptance capacity is propagated back to the data source**, buffers are bounded, and every stage honors the same contract. Demand signaling, bounded queues, concurrency limits, and rate limits solve different parts of the problem; combining them properly keeps pipeline throughput stable, bounds latency, and protects memory under changing loads.
