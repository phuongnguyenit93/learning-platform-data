# Batching, Prefetching, and Buffer Sizing

In a dataflow pipeline, data production rates and downstream processing rates rarely match at every instant. A producer may emit a large burst in a few seconds, while a consumer processes more steadily. Some systems also call databases or network services repeatedly; processing items one by one makes call overhead, serialization, transactions, and scheduling take up a significant share of cost.

Three techniques commonly used in flow control are **batching**, **prefetching**, and **buffering**. They are related, yet solve different problems:

- **Batching** groups multiple items into a single processing unit to reduce overhead or leverage downstream batch processing.
- **Prefetch** requests or fetches a number of items ahead of time so downstream has data ready continuously, reducing idle gaps between fetches.
- **Buffer** holds items waiting to be processed or forwarded; buffer size bounds how much data can exist concurrently in that queue.

This lesson belongs to the **Flow Control** chapter of the **DATAFLOW_PROGRAMMING** module. The goal is to choose batch size, prefetch count, and buffer capacity based on throughput, latency, memory, and processing contracts, while ensuring backpressure is not defeated by unbounded queues.

## 1. Distinguishing batching, prefetching, and buffering

Consider a pipeline that reads events from a source, transforms them, and writes them to a database:

```mermaid
flowchart LR
    S["Source"] --> P["Prefetch"]
    P --> Q1["Input buffer"]
    Q1 --> B["Batcher"]
    B --> Q2["Batch buffer"]
    Q2 --> W["Processing worker"]
    W --> D["Database / Sink"]
```

Each component plays a distinct role:

| Technique | Question it answers | Example |
| --- | --- | --- |
| Batching | How many items are processed at once? | Write 100 records in one batch |
| Prefetch | How many items should be requested/fetched ahead? | Subscriber requests 64 items ahead |
| Buffering | At most how many waiting items can be held? | Queue holds at most 500 events |

**Batch size is not buffer capacity.** A batch size of 100 means one processing step groups up to 100 items. A buffer capacity of 500 means the queue can hold up to 500 waiting items. A system can process batches of 100 items with a buffer holding 5 batches, or batches of 20 items while a buffer holds only 10 items.

**Prefetch is not a buffer either.** Prefetch is a policy for requesting or fetching data ahead; prefetched items generally must reside in some buffer or in-flight state, yet prefetch limits and buffer limits can differ. A library may configure prefetch per operator, per subscription, or per partition.

## 2. Batching: why process multiple items at once?

Suppose a worker writes data to a database. Each call incurs a fixed cost of 4 ms, plus 0.2 ms per record. Writing record by record:

\[
T_1 = 4 + 0.2 = 4.2\ \text{ms}
\]

Ideal capacity is roughly 238 records/second. Writing a batch of 20 records in one call:

\[
T_{20} = 4 + 20 \times 0.2 = 8\ \text{ms}
\]

Batch capacity is 125 batches/second, equivalent to:

\[
125 \times 20 = 2500\ \text{records/s}
\]

This is an illustrative model where fixed cost is amortized across the batch with no other bottlenecks. Actual gains depend on the database, protocol, payload size, transactions, locks, and concurrency.

### Types of batching

- **Size-based batching:** flushes when the batch reaches a maximum item count.
- **Time-based batching:** flushes after waiting a set duration, even if the batch is not full.
- **Size-or-time batching:** flushes when either condition hits: enough items or wait timeout expires.
- **Byte-based batching:** flushes when total payload size reaches a byte threshold, suited for variable-size items.
- **Windowed batching:** groups items by time window or key, then emits batches on triggers.

In online systems, size-or-time is often useful: batches grow large enough to cut overhead under high load, yet still flush after a maximum wait under low load.

### Why bound the wait time?

If you flush only upon reaching 100 items while the source emits just 5 items per second, a batch takes nearly 20 seconds to fill. That inflates latency and keeps data in memory longer. With a 100 ms timeout, the system sends smaller batches under light load.

### Formula for estimating batch accumulation time

Assume items arrive steadily at an average rate of \(\lambda\) items/second and a batch requires \(B\) items. The time to collect a full batch, measured from the first item, is approximately:

\[
T_{\text{fill}} \approx \frac{B-1}{\lambda}
\]

For example, with \(B=50\) and \(\lambda=1000\) items/second:

\[
T_{\text{fill}} \approx \frac{49}{1000}=49\ \text{ms}
\]

This estimate assumes steady arrival rates. When traffic is bursty or randomly distributed, actual fill times fluctuate. If the system has deadlines, set `maxWait` and flush on full size **or** timeout expiration.

### Choosing batch size

Larger batches generally reduce per-item overhead, but also:

- Increase wait time to accumulate a full batch;
- Increase memory for payloads and metadata;
- Increase single-batch processing time and transaction/connection hold time;
- Make retries more expensive if the whole batch fails;
- Risk exceeding downstream request-size or transaction limits.

Smaller batches reduce latency and retry blast radius, at the cost of more calls, scheduling overhead, and communication cost. No single batch size is optimal for every workload.

## 3. Prefetch: fetching data ahead to reduce idle time

A consumer takes time to process each item. If it requests the next item only after finishing the current one, the source may spend a round-trip supplying new data. Prefetch lets the consumer request a batch of items ahead of time so data is already available when the consumer is ready.

For example, a subscriber takes 10 ms per item, and the source takes 5 ms to deliver the next item. Requesting one by one after completion yields a cycle time near 15 ms. Requesting multiple items ahead—when processing has no strict sequential dependency—can hide part of that wait time.

### Prefetch does not increase processing capacity on its own

Prefetch can cut idle gaps when the source has latency or when building batches, but it does not make the consumer process faster. If the consumer handles only 1,000 items/second while the source continuously supplies 5,000 items/second, large prefetch merely increases waiting items and latency.

### Prefetch and demand in Reactive Streams

Reactive Streams uses `Subscription.request(n)` for a subscriber to report how many more items it is ready to receive. This is demand by **item count**, not bytes or batches, unless the application explicitly defines each item as a batch.

A subscriber can prefetch 64 items and replenish demand after processing a portion of them. Under asynchronous processing, decide when to replenish demand based on truly in-flight work so you avoid accepting too much when workers are already saturated.

Conceptual example:

```text
prefetch = 64
refillThreshold = 32

onSubscribe:
    request(64)

onNext(item):
    process(item)
    when 32 requested items have been processed:
        request(32)
```

Reactive Streams libraries often expose per-operator prefetch parameters on operators like `flatMap`, `publishOn`, or `concatMap`. Semantics and scope differ across libraries; do not assume one prefetch value bounds the whole pipeline.

### When is prefetch useful?

- The source has significant round-trip latency, such as network or database reads.
- The consumer processes in batches and wants enough items ready to form batches.
- Multiple independent tasks can execute concurrently.
- The source supports demand or cursors/pages for bounded read-ahead.

Prefetch is unhelpful or harmful when payloads are huge, consumers are slow, memory is tight, data carries sequential state, or upstream cannot be throttled.

## 4. Buffers: bounding waiting data

A buffer is temporary storage between producer and consumer. It absorbs short-term rate mismatches, allowing producer and consumer to operate independently within bounds. Buffers cannot fix sustained rate mismatches.

```mermaid
flowchart LR
    P["Producer<br/>800 items/s"] --> Q["Bounded buffer<br/>capacity = 200"]
    Q --> C["Consumer<br/>500 items/s"]
```

In this example, the producer outpaces the consumer by 300 items/second. A 200-item buffer fills in roughly:

\[
T_{\text{full}} \approx \frac{200}{800-500}
 = 0.667\ \text{s}
\]

Without slowing the producer or increasing consumer capacity, the buffer still fills. Raising capacity to 2,000 only extends time-to-full to about 6.67 seconds.

### Bounded vs. unbounded buffers

| Type | Characteristics | When used |
| --- | --- | --- |
| Unbounded buffer | Keeps accepting data when consumer is slow | Only appropriate when data volume and wait time are externally bounded; otherwise risks OOM |
| Bounded buffer | Has a maximum capacity | Used in pipelines needing memory bounds and backpressure/overflow policies |
| Sliding/ring buffer | Retains up to N newest items; old items may be overwritten | Telemetry, observation windows, latest-value data when losing old items is acceptable |
| Disk-backed buffer | Writes waiting items to disk | Absorbs bursts exceeding RAM while accepting I/O latency and cost |

For transactional data or events that must not be lost, overwriting ring buffers are usually unsuitable unless backed by other durable storage. Overflow policies must match data semantics.

### Units of capacity

Capacity can be measured in:

- Item count;
- Batch count;
- Total payload bytes;
- Pending task count;
- In-flight requests or connections.

Item-count limits are easy to configure yet may fail to protect memory when payload sizes vary. For example, 1,000 messages of 1 KB differ drastically from 1,000 messages of 5 MB. For large or skewed payloads, use byte limits or enforce both item-count and byte limits.

## 5. Estimating buffer size

A simple approach estimates data accumulated while the consumer lags behind the producer. Let:

- \(\lambda_{\text{in}}\): incoming item rate;
- \(\lambda_{\text{out}}\): outgoing item rate;
- \(\Delta t\): burst duration or expected consumer slowdown period.

When input rate exceeds output rate over that interval, additional buffer growth is approximately:

\[
\Delta Q \approx
\max(0,\lambda_{\text{in}}-\lambda_{\text{out}})\times\Delta t
\]

For example, the producer hits 1,200 items/second, the consumer processes 900 items/second, and the burst lasts 2 seconds:

\[
\Delta Q \approx (1200-900)\times2=600\ \text{items}
\]

The buffer needs at least 600 extra slots to absorb the burst under this model, excluding pre-existing queue depth, variance, and safety headroom. This is burst-absorption capacity, **not** proof that the pipeline can sustain 1,200 items/second long-term.

### Time-varying queue model

If rates vary over time, waiting item count can be modeled as:

\[
Q(t)=Q(0)+\int_0^t
(\lambda_{\text{in}}(u)-\lambda_{\text{out}}(u))\,du
\]

In practice, queues cannot go negative and have finite capacity. Once full, the system must block, reduce demand, reject, drop, or spill to storage per policy. If long-term average \(\lambda_{\text{in}}>\mu_{\text{out}}\), every finite buffer eventually fills.

### Converting capacity to memory

Rough memory estimate:

\[
M \approx N \times S_{\text{avg}} \times H
\]

Where:

- \(N\) is maximum items in the buffer;
- \(S_{\text{avg}}\) is average payload size;
- \(H\) is an overhead factor for object headers, references, metadata, queue nodes, and runtime structures.

For example, 2,000 items with 4 KB average payload and an assumed 1.5x overhead:

\[
M \approx 2000\times4\ \text{KB}\times1.5
 = 12\ \text{MB}
\]

This is only a rough estimate. Java objects can retain strings, arrays, native buffers, and referenced objects; payloads may have skewed size distributions. When capacity matters, measure actual heap/native memory under representative load and leave headroom for other queues.

### Total memory across multiple stages

More than one buffer exists in a pipeline. With multiple queues:

\[
M_{\text{total}} \approx
\sum_{i=1}^{k} N_i \times S_i \times H_i
\]

A 5,000-item queue at the read stage and a 5,000-item queue at the write stage can coexist. Add batches currently held by workers, in-flight requests, retry queues, and keyed state. Budget the entire pipeline, not just a single queue's capacity.

## 6. Queueing latency and Little's Law

In a stable system, Little's Law relates average items in the system, throughput, and average residence time:

\[
L=\lambda W
\]

Where:

- \(L\) is the average number of items in the system (waiting and/or processing, depending on measurement boundaries);
- \(\lambda\) is average throughput across that boundary;
- \(W\) is average time an item spends in the system.

If throughput is 500 items/second and an average of 1,000 items reside in queue + workers, average residence time is:

\[
W=\frac{L}{\lambda}=\frac{1000}{500}=2\ \text{s}
\]

This shows that enlarging buffers lets a system survive bursts, yet if items sit waiting for long, latency climbs too. A large buffer does not automatically make a system faster; it may just allow more concurrent work to sit idle.

Little's Law applies to stable systems with consistent boundaries. Do not use instantaneous throughput during unbounded queue growth to infer steady-state latency.

## 7. Combining batch size, prefetch, and buffer capacity

These three parameters must be chosen together:

| Parameter | Too small | Too large |
| --- | --- | --- |
| Batch size | Many calls, high overhead, fails to leverage downstream batching | Long wait to fill, higher latency/memory, expensive retries |
| Prefetch | Workers may starve waiting on source | Too many in-flight items, higher memory and queueing latency |
| Buffer capacity | Fills quickly on brief bursts, producer blocks often | Masks bottlenecks, increases latency and memory exhaustion risk |

### A coordinated example

Suppose:

- Consumer handles 1,000 items/second;
- Source has ~20 ms round-trip latency;
- Target batch size is 50 items;
- Average payload is 2 KB;
- System should absorb a 200-item burst over ~0.5 seconds.

An initial configuration to test might be:

- Prefetch around 100 items so data stays ready while the consumer processes a batch;
- Max batch size 50, paired with `maxWait` so low-load items do not stall waiting for a full batch;
- Bounded buffer of ~200–300 items depending on existing in-flight data and memory headroom;
- Limit on concurrently processing batches;
- When the buffer nears full, reduce demand or block the producer.

This is only a **starting point for measurement**, not an optimal setting. At 2 KB per item, 300 items take ~600 KB of payload before overhead; if payloads jump to 200 KB, the same capacity consumes ~60 MB of payload. Recalculate against real size distributions.

### Do not blindly add capacities

If prefetch is 100 items, input queue capacity is 300, a batcher holds 50 items, and 4 workers each process a batch of 50, total items residing in the system already exceed 300. These numbers live in different storage tiers; to bound global memory, sum:

- Prefetched/in-flight upstream elements;
- Queue waiting for the batcher;
- Current batch being assembled;
- Dispatched batches waiting for workers;
- Payloads currently being processed or retried.

## 8. Backpressure and policies when buffers fill

When a buffer hits capacity, the producer needs a clear response. Common policies:

| Policy | Behavior | Appropriate when |
| --- | --- | --- |
| Block / wait | Producer waits until space opens | Producer can be throttled and higher latency is acceptable |
| Propagate demand | Reduce upstream requests | Pipeline supports end-to-end backpressure |
| Reject | Refuse new items | Caller can retry or handle overload |
| Drop newest | Discard newly arriving item | Newer data is less critical or reproducible |
| Drop oldest | Discard oldest item | Only latest state is needed, history loss acceptable |
| Spill to disk | Write waiting items to storage | Need to absorb large bursts and accept I/O/latency |
| Fail stream | Terminate with error | Overload is unrecoverable under the contract |

No policy fits all data types. For financial transactions, dropping is usually unacceptable. For latest-value telemetry, drop-oldest can make sense. For event logs, a durable queue or upstream rejection may be needed to preserve data.

### Backpressure must span layers

If a source is demand-bounded yet a middle operator dumps everything into an unbounded queue, the system can still run out of memory. Likewise, bounding worker threads does not bound waiting tasks.

Identify where each control lives:

- Admission control: whether new requests are accepted;
- Prefetch: how many items are requested ahead from upstream;
- Buffer: maximum waiting items retained;
- Concurrency: how many tasks run concurrently;
- Batch: how many items are processed at once;
- Overflow policy: behavior when capacity is reached.

These limits must align to form an explicit resource budget.

## 9. Java 17 example: bounded queue and batch processing

The following example uses `ArrayBlockingQueue` to cap waiting items. The producer adds items only when space exists; the consumer takes the first item and drains additional available items up to the batch size.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class BoundedBatchDemo {
    record Event(long id, byte[] payload) {}

    private static final int BUFFER_CAPACITY = 200;
    private static final int MAX_BATCH_SIZE = 50;

    static void processBatch(List<Event> batch) {
        // Replace with a single batch write to database or sink.
        System.out.println("Processing batch size = " + batch.size());
    }

    public static void main(String[] args) throws InterruptedException {
        ArrayBlockingQueue<Event> queue =
            new ArrayBlockingQueue<>(BUFFER_CAPACITY);
        AtomicBoolean producerDone = new AtomicBoolean(false);
        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Future<?> producer = workers.submit(() -> {
                try {
                    for (long id = 1; id <= 500; id++) {
                        // put blocks when the bounded queue is full.
                        queue.put(new Event(id, new byte[1024]));
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } finally {
                    producerDone.set(true);
                }
            });

            Future<?> consumer = workers.submit(() -> {
                try {
                    while (!producerDone.get() || !queue.isEmpty()) {
                        Event first = queue.poll(100, TimeUnit.MILLISECONDS);
                        if (first == null) {
                            continue;
                        }

                        List<Event> batch = new ArrayList<>(MAX_BATCH_SIZE);
                        batch.add(first);
                        queue.drainTo(batch, MAX_BATCH_SIZE - 1);
                        processBatch(batch);
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });

            try {
                producer.get();
                consumer.get();
            } catch (java.util.concurrent.ExecutionException e) {
                throw new IllegalStateException("Pipeline failed", e.getCause());
            }
        } finally {
            workers.shutdownNow();
        }
    }
}
```

In the example:

1. `ArrayBlockingQueue` bounds the buffer to 200 items.
2. Producer and consumer run concurrently on two separate tasks; `put` blocks the producer when the queue is full, creating backpressure at intake.
3. `drainTo` pulls available items up to a batch size of 50.
4. Batches can be smaller than 50 when the queue lacks enough items; this is size-based opportunistic batching.

The example uses a `producerDone` flag so the consumer knows when the producer finished and the queue has drained. Real systems need cancellation policies, error handling, and proper source shutdown; this example focuses on bounded queues and draining ready items. If flushing by `maxWait` to accumulate more items is needed, the consumer can fetch the first item with `poll(timeout)` and continue `poll(remainingTime)` until the batch fills or the deadline expires.

**Note:** the queue bounds item count, not total bytes. If payload sizes vary, add a byte budget or per-item size limits.

## 10. Reactive Streams example: prefetch and demand replenishment

The subscriber below illustrates requesting a window of items ahead and replenishing demand after each processed batch. To keep in-flight work bounded clearly, the example processes synchronously inside `onNext`; if processing asynchronously, replenish demand only when corresponding work finishes or slots open within the in-flight budget.

```java
import java.util.concurrent.Flow;

public class PrefetchSubscriber implements Flow.Subscriber<String> {
    private static final int PREFETCH = 64;
    private static final int REFILL = 32;

    private Flow.Subscription subscription;
    private int processedSinceRefill;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(PREFETCH);
    }

    @Override
    public void onNext(String item) {
        process(item);
        processedSinceRefill++;

        if (processedSinceRefill == REFILL) {
            processedSinceRefill = 0;
            subscription.request(REFILL);
        }
    }

    private void process(String item) {
        // Synchronous processing so the example has clear work bounds.
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error);
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed");
    }
}
```

The subscriber initially requests 64 items. After processing 32 items, it requests 32 more, maintaining a reserve of demand. This illustrates a **demand window**, not a guarantee that every library holds exactly 64 items in one physical buffer.

In asynchronous pipelines, never call `request(REFILL)` merely because an item arrived in `onNext` if it is still queued for processing. Doing so lets in-flight work grow unboundedly. Tie demand to free execution slots or task completion, and limit inner task concurrency.

## 11. Batch failures, retries, and correctness

Batching changes the unit of retry. If a batch of 100 records fails on write, the system must know:

- Did the entire batch fail or were some records partially written?
- Does the sink support atomic transactions for the batch?
- Can the entire batch be retried without duplicate writes?
- How are failing records (poison records) identified?
- Does the batch need to be split to isolate failing items?

With transactional sinks, you can commit or roll back the entire batch per contract. With non-atomic sinks, part of a batch may have succeeded before failure. On retry, use idempotency keys or upserts by event ID to prevent duplicate side effects.

### Poison batches and isolation strategies

If one schema-invalid item causes the whole batch to fail, retrying the entire batch repeatedly resolves nothing. Strategies include:

- Validate before placing items into a batch;
- Route failing items to a dead-letter stream;
- Bisect the batch to locate failing items (when sink and business rules permit);
- Use smaller batches for risky data types;
- Track per-item status if the sink returns partial results.

Do not automatically discard the whole batch over one bad item if the contract requires preserving valid items.

### Ordering when batches run in parallel

If multiple batches are dispatched concurrently, a later batch can finish before an earlier one. When downstream requires ordering by key or sequence:

- Partition batches by key;
- Allow at most one in-flight batch per key if sequentiality is required;
- Attach sequence/version numbers and enforce checks at the sink;
- Reorder results if only emission order—not committed side-effect order—is required.

Batching and prefetching do not guarantee ordering on their own.

## 12. Monitoring and tuning parameters

Do not measure only aggregate throughput. Observe each layer:

| Metric | What it reveals |
| --- | --- |
| Average / p95 batch size | Whether actual batches reach target size |
| Batch fill ratio | Share of batches flushed by size vs. timeout |
| Batch wait time | How long items wait for a batch to dispatch |
| Prefetch / in-flight count | Items requested or currently being processed |
| Buffer occupancy | Percentage of queue capacity currently used |
| Queue wait time / oldest age | How long data sits waiting |
| Producer/consumer rate | Whether a rate mismatch is sustained |
| Backpressure duration | How long upstream stays throttled |
| Rejection/drop/spill count | How often overflow policies trigger |
| Retries and partial failures | Whether batching is stable and safe on recovery |

Tune in order:

1. Measure throughput, p95/p99 latency, queue occupancy, and payload size under representative load.
2. Identify the true bottleneck: producer, batcher, worker, network, or sink.
3. Start with a small batch size, then increase gradually while observing throughput and latency.
4. Set `maxWait` to bound latency under light load.
5. Choose prefetch large enough to hide round-trip latency without inflating in-flight counts.
6. Set buffer capacity based on bursts to absorb and pipeline-wide memory budgets.
7. Test overflow, retries, ordering, and behavior when downstream slows or stops.

If throughput stops rising while buffers and latency climb, increasing prefetch/buffers may just be stockpiling work. Find and fix the bottleneck instead of adding more capacity.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Confusing batch size with buffer capacity | Loss of control over waiting items | Configure batch, prefetch, and buffer separately |
| Flushing only on full batch | Low load leaves items waiting too long | Add `maxWait` or a time window |
| Excessively large prefetch | High in-flight counts, latency, and memory rise | Tie prefetch to processing capacity and byte budgets |
| Using unbounded queues to avoid blocking producers | Heap grows until OOM | Bounded queues and overflow/backpressure policies |
| Limiting only thread count | Task queue can still grow unboundedly | Bound admission and pending work |
| Item-count buffers with huge payloads | Memory exceeds expectations | Bound bytes and payload sizes |
| Enlarging buffers for sustained rate mismatch | Only delays when queues fill | Throttle intake or raise consumer capacity |
| Non-idempotent full-batch retries | Duplicate side effects | Transactions, idempotency keys, and partial-result tracking |
| Running same-key batches in parallel | Out-of-order updates | Partition by key or serialize per key |
| Ignoring queue age and batch wait | Throughput looks fine while latency climbs | Monitor both throughput and wait times |

## 14. Self-check exercises

**Question 1.** Batch size is 40; buffer capacity is 200. What do these two numbers describe?

*Answer:* One processing step groups up to 40 items; the queue can hold up to 200 waiting items. They are two distinct limits.

**Question 2.** A producer generates 1,500 items/s; a consumer handles 1,000 items/s. If a burst lasts 3 seconds, roughly how many extra items must the buffer absorb?

*Answer:* \((1500-1000)\times3=1500\) items, excluding initial queue occupancy and headroom. If the mismatch persists indefinitely, any finite buffer eventually fills.

**Question 3.** A 100-item batch flushes only when full. The source emits 2 items/s. Roughly how long does it take to assemble a full batch starting from the first item?

*Answer:* \((100-1)/2=49.5\) seconds under steady arrival rates. Consider `maxWait` to cap latency.

**Question 4.** A subscriber prefetches 500 items, yet the consumer processes only 50 items/s. Does large prefetch fix the bottleneck?

*Answer:* No. It may hide some round-trip latency, yet increases in-flight data and wait time. Processing capacity remains 50 items/s.

**Question 5.** A queue holds at most 1,000 items with an average payload of 20 KB. Counting payloads alone, roughly how much memory is needed?

*Answer:* Roughly \(1000\times20\ \text{KB}=20\ \text{MB}\), excluding object/queue overhead and noting actual payloads may exceed average.

**Question 6.** A batch write fails after the sink partially succeeded. Should the entire batch be retried without idempotency?

*Answer:* No. That risks duplicate writes. Use atomic transactions, idempotency keys, upserts, or per-item result tracking/reconciliation.

## Key takeaways

**Batching** determines how many items are processed together; **prefetch** determines how much data is requested/fetched ahead; **buffer capacity** caps waiting data. Larger batches can lower overhead yet increase assembly time and retry cost. Prefetch can hide round-trip latency yet does not raise consumer capacity. Buffers absorb short bursts yet cannot solve sustained rate mismatches.

Choose all three parameters together based on throughput, latency, payload sizes, and pipeline-wide memory budgets. Use bounded queues, bounded demand/concurrency, `maxWait`, and explicit overflow policies; monitor queue age, batch fill, in-flight work, and backpressure. A well-throttled pipeline keeps data within resource limits while meeting system processing and timing contracts.
