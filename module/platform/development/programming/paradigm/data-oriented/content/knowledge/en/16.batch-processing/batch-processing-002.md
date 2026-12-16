# Choosing Batch Size by Memory, Latency, and Call Overhead

A learning service receives progress events from thousands of learners. If it writes **one event at a time** to the database, every call pays a fixed cost: preparing the statement, sending the request, receiving the response, or syncing to storage. If it accumulates **too many events** before calling, the call count drops, but the first event in the batch waits longer; the batch also consumes more RAM, may overflow caches, or increases latency when failures occur.

In **Data Oriented Programming (DOP)**, *batch processing* is a way of organizing work to apply the same transformation across explicitly represented data elements. **Batch size** is not simply a constant where "bigger is faster." It is a trade-off balancing:

- **Fixed per-call overhead**.
- **Memory and the batch's working set**.
- **Fill/wait latency**.
- **Processing time, queue delay, and downstream system limits**.
- **Correctness**, ordering, retryability, and transaction constraints.

This lesson belongs to the **Batch Processing** chapter in the **DATA_ORIENTED_PROGRAMMING** module. We will build a cost model, calculate limits, implement a Java 17 batcher with two size/byte thresholds and a time threshold, and learn how to measure on real workloads. The same principles apply to database bulk inserts, logging systems, network transmission, SoA array processing, ECS, and SIMD.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why processing multiple elements in one call can reduce overhead.
2. Distinguish **batch size by item count**, **by bytes**, **by time**, and **number of concurrent in-flight batches**.
3. Build a simple quantitative model for call cost, throughput, and batch fill wait time.
4. Compute **batch size bounds from a memory budget** and in-flight batch count.
5. Explain the trade-off between average throughput and P95/P99 latency.
6. Design flush mechanisms based on count, bytes, and time, along with backpressure when downstream is slow.
7. Write Java 17 code demonstrating a bounded batcher and verify batch emission results.
8. Identify the impact of locality, SoA, ECS, SIMD, GC, retries, ordering, and transactions.
9. Propose a benchmarking workflow and choose batch sizes suited to real SLAs.

## 2. What Is Batch Processing Really?

Suppose 10,000 events need to be persisted:

**Per-item processing:**

```text
event 1   -> call -> response
event 2   -> call -> response
...
event 10000 -> call -> response

Call count: 10,000
```

**Batch processing 100 events at a time:**

```text
events 1..100   -> batch call -> response
events 101..200 -> batch call -> response
...
events 9901..10000 -> batch call -> response

Call count: 100
```

If every call incurs overhead independent of event count, fewer calls can yield significant savings. However, batching only helps when **the target API genuinely supports batch processing** and fixed work can be shared. A Java loop that collects 100 items and still calls the database 100 times internally will not necessarily reduce network overhead.

### 2.1. Three Places Where Batching Can Happen

| Where to batch | Example | Overhead that can be reduced |
| --- | --- | --- |
| Application side | Scanning a 256-element primitive array in one pass | Loop orchestration, task creation, data access |
| API/I/O boundary | Sending 200 events in one request | Request/response, network round-trip, setup |
| Storage side | Bulk insert or write batch | Transaction/prepare cost, write optimization |

Do not conflate them. Application-level batching does not guarantee the backend executes atomically, and backend batching does not guarantee the JVM will auto-vectorize.

### 2.2. How Big Is a Batch?

There are multiple metrics:

- **Item count:** at most 100 records/batch.
- **Payload bytes:** at most 2 MiB of content/batch.
- **Max wait:** the first item waits no longer than 50 ms before a flush is triggered.
- **In-flight batches:** at most 4 batches handed to downstream and not yet completed.
- **In-flight items/bytes:** total data concurrently held outside the batcher.

A batch of 100 100-byte records is very different from a batch of 100 5-MiB records. Thus a "100 records/batch" policy usually needs a **byte cap**.

## 3. Fixed Cost and Per-Item Cost

Using a simple model:

\[
T_{\text{batch}}(B) = F + Bc
\]

Where:

- \(B\): number of elements in a batch.
- \(F\): fixed cost of **one call**.
- \(c\): average processing cost of **one element** in the linear model.

Without queueing or contention, the average cost per element is:

\[
T_{\text{item}}(B)=\frac{F}{B}+c
\]

As \(B\) grows, the \(F/B\) term shrinks. That is the fundamental reason batching can increase throughput.

### 3.1. Numerical Example

Suppose a call costs **0.8 ms fixed** and processing each event costs **0.04 ms**. These are purely hypothetical numbers to practice the math.

| Batch size \(B\) | Total time for 1 batch | Average cost/item |
| ---: | ---: | ---: |
| 1 | 0.84 ms | 0.840 ms |
| 4 | 0.96 ms | 0.240 ms |
| 16 | 1.44 ms | 0.090 ms |
| 64 | 3.36 ms | 0.0525 ms |
| 256 | 11.04 ms | 0.043125 ms |

Observations:

- From 1 to 16 elements: substantial overhead savings.
- From 64 to 256: cost/item still drops, but marginal gains diminish.
- **Total time per batch** increases with larger batches; items inside may wait longer to be processed.
- The table omits fill wait, queueing, errors, payload limits, cache, and GC.

### 3.2. Ideal Throughput of a Single Worker

If a worker processes sequentially and always has enough data:

\[
\mu(B)=\frac{B}{F+Bc}
\]

The unit is items per time unit of \(F\) and \(c\). With millisecond measurements:

\[
\mu_{\mathrm{items/s}}(B)
=\frac{1000B}{F_{\mathrm{ms}}+Bc_{\mathrm{ms}}}
\]

This is the **ideal service capacity of the model**, not guaranteed throughput of a real system. If the database bottlenecks, the network throttles payloads, or lock contention appears, \(c\) is no longer constant.

### 3.3. When the Linear Model Breaks Down

For large \(B\), a more realistic model may be:

\[
T_{\text{batch}}(B)=F+Bc+P_{\text{memory}}(B)
+P_{\text{contention}}(B)+P_{\text{other}}(B)
\]

Penalty terms can grow due to:

- The working set no longer fitting in cache.
- Intermediate object allocations, buffer copies, and garbage collection.
- The server having to parse/validate large payloads or hold transactions longer.
- One oversized batch blocking other requests.
- Higher retry times after failures.
- The backend splitting the batch internally, reintroducing fixed overhead.

**Do not assume per-item cost always drops as \(B\) increases.** Measure the empirical curve.

## 4. Batching Latency Has Multiple Components

The end-to-end latency of an event can be conceptualized as:

\[
L_{\text{end-to-end}}=
L_{\text{wait-for-batch}}+
L_{\text{queue}}+
L_{\text{service}}+
L_{\text{downstream}}
\]

This is a conceptual decomposition; steps can overlap in an asynchronous pipeline. What matters is that **reducing service time per item does not necessarily reduce single-event latency** if it waits a long time for a batch to fill.

### 4.1. Fill Wait Under Steady Input

Suppose events arrive steadily at rate \(\lambda\) events/second, one event every \(1/\lambda\) seconds. A batcher flushes immediately upon reaching \(B\) items, with no timeout.

The first event waits approximately:

\[
W_{\text{first}}=\frac{B-1}{\lambda}
\]

The last event barely waits to fill. The average fill wait under steady arrivals is:

\[
\overline{W}_{\text{fill}}\approx
\frac{B-1}{2\lambda}
\]

These formulas describe a **steady arrival stream with count-based flushing**, not accurate P99 latency predictions for random, bursty, or sparse event streams.

### 4.2. Example at 200 Events/Second

Steady arrivals with one event every 5 ms.

| B | Approximate first-event wait | Average wait before flush |
| ---: | ---: | ---: |
| 1 | 0 ms | 0 ms |
| 4 | 15 ms | 7.5 ms |
| 16 | 75 ms | 37.5 ms |
| 64 | 315 ms | 157.5 ms |
| 128 | 635 ms | 317.5 ms |

If the end-to-end SLA is **120 ms**, a batch size of 64 may be unsuitable for a steady 200/s stream **if flushing solely by count**. Even though per-item call cost is low, the first event already waited 315 ms just to fill the batch.

### 4.3. Arrival Rate Is Not Constant

In practice, traffic may spike to 2,000 events/s and dip to 2 events/s. Flushing only at 100 events could hold an event for a very long time during low load.

**Common solution:** pair a **time threshold** with count/byte limits. Do not wait at all costs just to hit an ideal batch size.

## 5. Flushing on Three Conditions: Count, Bytes, and Max Wait

A typical policy:

```text
Flush when the first of these conditions occurs:

  bufferedItems >= maxItems
  bufferedBytes >= maxBytes
  oldestItemAge >= maxWait

Additionally:
  flush before adding if the new item would exceed maxBytes.
  flush when closing the source or ending a processing session.
```

Each condition solves a distinct problem:

| Condition | Goal |
| --- | --- |
| `maxItems` | Caps record count; amortizes overhead without unbounded accumulation |
| `maxBytes` | Caps payload/working set; prevents a few large records from overloading |
| `maxWait` | Caps fill wait time during low traffic |
| `flush on close` | Prevents losing tail batches when the source stops |
| `backpressure` | Stops queues/in-flight work from swelling when downstream is slow |

### 5.1. Timeout Is Not the End-to-End SLA

If `maxWait=80 ms`, that only caps **time before starting a flush**, assuming the timer fires on schedule. Afterward there are still:

- Timer scheduling jitter/delay.
- Worker queue waiting.
- Network transmission and downstream processing.
- Retries on failure.
- Potential blocking behind a large in-progress batch.

Budget for the entire path:

```text
End-to-end SLA:          120 ms
Fill-wait budget:         40 ms
Queue budget:             20 ms
Processing budget:        40 ms
Variance reserve:         20 ms
```

These numbers are illustrative. If downstream P99 service time is 90 ms, you cannot simply set a 100 ms timeout and expect P99 end-to-end under 120 ms.

### 5.2. Estimating Batch Size from Arrival Rate

With a relatively steady arrival rate \(\lambda\) and max wait \(\tau\) seconds, the expected number of events arriving within the wait window is approximately:

\[
B_{\text{time}}\approx 1+\lambda\tau
\]

At 200 events/s and \(\tau=0.08\) s:

```text
1 + 200 * 0.08 = about 17 events
```

This is an **estimate of batch fullness**, not a guarantee. In reality, timers, bursts, jitter, and arrival-time calculation make batches smaller or larger.

If `maxItems=256` but timeout normally cuts batches at 17 items, actual batches will stay near 17 in that load regime. That may be **correct latency-oriented behavior**, not broken batching.

## 6. Memory Is a Hard Constraint

A batch consumes memory across several components:

- Input data/payload.
- Collection references and metadata.
- Decoding, serialization, or temporary copy buffers.
- Intermediate and output results.
- Indexes/grouping and aggregation state.
- Data in queued or concurrently executing batches.

Thus **payload `maxBytes` does not necessarily equal the RAM a batch occupies**.

### 6.1. Estimating the Byte Bound

Suppose:

- \(M\): RAM budget for the entire batching pipeline.
- \(M_0\): fixed portion for runtime, queues, and other structures.
- \(m\): average bytes *actually retained* per item, including necessary overhead.
- \(I\): maximum in-flight batches of size \(B\).
- \(M_{\text{temp}}\): temporary/output buffers generated during concurrent processing.

A simple bound:

\[
I\,B\,m+M_0+M_{\text{temp}}\le M
\]

Which yields:

\[
B\le \left\lfloor
\frac{M-M_0-M_{\text{temp}}}{I\,m}
\right\rfloor
\]

This is only an upper bound under a uniform model. If item sizes vary, bytes must be tracked **against real data** rather than relying solely on an average as a safety limit.

### 6.2. Budget Example

Suppose the budget dedicated to payloads and directly attached item buffers is **16 MiB**; there are at most **4 in-flight batches**; estimated retained memory is **2 KiB/item**.

```text
16 MiB = 16 * 1024 * 1024 bytes
2 KiB  = 2 * 1024 bytes

B <= 16 MiB / (4 * 2 KiB)
B <= 2048 items/batch
```

2048 is a **theoretical ceiling from a hypothetical budget**, not a recommended setting. You still must account for API limits, SLAs, wait time, cache sizes, and payload skew. If multiple queues and temporary copies exist, the real budget allows fewer.

### 6.3. Do Not Rely on Averages for Memory Protection

A source may have 99% small 100-byte items and 1% 10-MiB items. Averages can mislead: a 100-item batch could contain several huge items at once.

Include:

- Both `maxItems` and `maxBytes` together.
- A **per-item size cap**; oversized items need a rejection or separate handling policy.
- Queue/in-flight limits by **bytes**, not just count.
- Monitoring of P95/P99 payloads, peak allocations, and live buffer counts.
- Backpressure or disk spill if design permits; never let the heap grow unbounded.

## 7. Cache Locality: Another "Sweet Spot" Beyond RAM

A batch may fit in heap yet exceed the useful cache region for a kernel.

SoA processing example:

```text
xs[]    : double[B]
ys[]    : double[B]
vxs[]   : double[B]
vys[]   : double[B]
```

If a kernel reads/writes four `double` columns, primitive values alone occupy roughly:

\[
W_{\text{raw}}=4\times8\times B=32B\ \text{bytes}
\]

With \(B=4096\), the elements of the four columns occupy about 128 KiB. Yet actual cache-relevant bytes depend on output arrays, metadata, alignment, cache lines, other data, multiple threads, and execution details. This is **not** an exact cache-miss formula.

### 7.1. Batch Size and Tile Size Need Not Be Equal

An API might accept **10,000 records/call** to reduce network overhead, while the CPU processes them internally in **128- or 256-element tiles** to keep the working set small:

```text
Network batch: 10,000 events
      |
      +--> tile 0..127   -> kernel
      +--> tile 128..255 -> kernel
      +--> ...
```

Do not use a single `batchSize` variable for every layer when their goals differ:

- **Transport batch:** reduces call count.
- **Storage batch:** optimizes transactions/writes.
- **Compute tile:** optimizes cache, vectorization, and scheduling.
- **UI refresh batch:** bounds user-visible latency.

A large transport batch can coexist with small compute tiles.

## 8. In-Flight Batches and Queues

If a worker processes slower than the arrival rate, data will accumulate.

Notation:

- \(\lambda\): arrival rate (items/s).
- \(\mu\): sustainable pipeline service rate (items/s).

When \(\lambda > \mu\) continuously, the queue tends to grow over time **regardless of batch size**, unless the system throttles/rejects inputs or adds processing capacity.

### 8.1. Why Increasing Batch Size Does Not Cure Every Overload

Increasing \(B\) can reduce call overhead and increase \(\mu\) up to a point. However:

- Downstream may be I/O- or lock-bound.
- Too many parallel workers can cause database contention.
- Oversized batches can lengthen transaction lock times.
- Memory for queues and pending batches still grows if producers are unthrottled.

**Backpressure** is an essential policy: when downstream cannot keep up, producers must wait, slow down, or the system must apply a published rejection/spill rule. **Never maintain unbounded queues** just to pretend every request is accepted immediately.

### 8.2. Different Kinds of Limits

```text
maxItemsPerBatch = 200
maxBytesPerBatch = 2 MiB
maxInFlight      = 4 batches
maxQueuedBytes   = 16 MiB
maxWait          = 40 ms
```

The first and second limits protect a single batch. `maxInFlight` and `maxQueuedBytes` protect the **overall pipeline**. `maxWait` partially bounds pre-flush latency.

Concurrent systems also require ordering rules and data safety; thresholds alone do not make code thread-safe.

## 9. Demand-Driven Batch Sizing Policy

A practical approach usually combines **three coordinated thresholds**:

```text
B_count = max item count from benchmarks
B_bytes = max bytes from API and memory budget
T_wait  = max fill wait time

Flush on reaching count, bytes, or timeout;
Flush before appending an item that would exceed the byte budget.
```

### 9.1. In What Order Should Limits Be Chosen?

1. **Start with the contract:** how many bytes/items does the target API allow? What is the P99 end-to-end SLA?
2. **Set hard caps:** max item size, max batch bytes, max in-flight batches, queue capacity.
3. **Estimate the latency budget:** reserve time for queue, service, downstream, and retries.
4. **Measure fixed overhead \(F\)** and per-item cost across candidate batch sizes.
5. **Select a batch range** meeting target throughput without violating latency or memory.
6. **Add `maxWait`** so tail batches are not stuck at low load.
7. **Re-measure the full pipeline** under bursts, errors, multiple consumers, and GC.

You do not need a single "globally optimal" number immediately. Test a few candidates like 8, 16, 32, 64, 128, 256 and narrow down via benchmarks.

### 9.2. Decision Table

| Situation | Adjustment worth trying | Must not overlook |
| --- | --- | --- |
| Very high per-call overhead | Increase `maxItems` if budget allows | Fill-wait SLA and max bytes |
| Low load, tail batches wait long | Decrease `maxWait` | More smaller batches |
| Highly variable payloads | Enforce byte cap and per-item cap | Actual RAM and serialization |
| High GC from copying batches | Reuse buffers / reduce copies with control | Ownership; do not let readers keep reused buffers |
| Queue growing continuously | Backpressure, add processing capacity | Raising B alone may not suffice |
| P99 rises with large B | Reduce B/`maxWait`, inspect queue | Service time and retries |
| Kernel loses locality | Split batches into compute tiles | Need not shrink transport batch |
| Many entities of the same kind | Group by processing key | Grouping overhead, business ordering |

## 10. Java 17: Batcher with Count/Bytes/Time Bounds

The following example illustrates a **flush contract** in a runnable, deterministically testable form. It provides:

- `BatchPolicy(maxItems, maxBytes, maxWaitNanos)`.
- Generic `Batcher<T>` for any item type.
- `ToLongFunction<T>` to estimate bytes per item.
- `Consumer<List<T>>` receiving completed batches.
- `LongSupplier` supplying monotonic time for **testing with a fake clock**.
- Flush on item count, bytes, timeout, or close.
- Retention of the pending batch if the sink throws an exception; caller decides retry per contract.

**Scope:** this batcher is **single-threaded**, the sink runs **synchronously**, and the caller must call `tick()` to detect timeouts when no new items arrive. It is **not** an asynchronous network implementation or an exactly-once mechanism.

Save as `BatchSizingDemo.java`; run on Java 17 or newer.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Consumer;
import java.util.function.LongSupplier;
import java.util.function.ToLongFunction;

public final class BatchSizingDemo {
    private BatchSizingDemo() {}

    public record Event(long id, int payloadBytes) {
        public Event {
            if (id <= 0 || payloadBytes <= 0) {
                throw new IllegalArgumentException(
                        "ID and payloadBytes must be positive"
                );
            }
        }
    }

    public record BatchPolicy(
            int maxItems, long maxBytes, long maxWaitNanos
    ) {
        public BatchPolicy {
            if (maxItems <= 0 || maxBytes <= 0
                    || maxWaitNanos <= 0) {
                throw new IllegalArgumentException(
                        "Limits must be positive"
                );
            }
        }
    }

    public static final class Batcher<T> {
        private final BatchPolicy policy;
        private final ToLongFunction<T> estimateBytes;
        private final Consumer<List<T>> sink;
        private final LongSupplier clock;

        private final List<T> pending = new ArrayList<>();
        private long pendingBytes;
        private long firstPendingAtNanos;

        public Batcher(
                BatchPolicy policy,
                ToLongFunction<T> estimateBytes,
                Consumer<List<T>> sink,
                LongSupplier clock
        ) {
            this.policy = Objects.requireNonNull(
                    policy, "policy"
            );
            this.estimateBytes = Objects.requireNonNull(
                    estimateBytes, "estimateBytes"
            );
            this.sink = Objects.requireNonNull(sink, "sink");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        public void add(T item) {
            Objects.requireNonNull(item, "item");
            long itemBytes = estimateBytes.applyAsLong(item);

            if (itemBytes <= 0
                    || itemBytes > policy.maxBytes()) {
                throw new IllegalArgumentException(
                        "Item exceeds batch byte limit"
                );
            }

            long now = clock.getAsLong();
            flushExpired(now);

            // Flush before adding if new item would exceed byte cap.
            if (!pending.isEmpty()
                    && itemBytes > policy.maxBytes()
                            - pendingBytes) {
                flush();
            }

            if (pending.isEmpty()) {
                firstPendingAtNanos = now;
            }

            pending.add(item);
            // No overflow: itemBytes <= maxBytes - pendingBytes.
            pendingBytes += itemBytes;

            if (pending.size() >= policy.maxItems()
                    || pendingBytes >= policy.maxBytes()) {
                flush();
            }
        }

        // Caller/timer must invoke even without new items.
        public void tick() {
            flushExpired(clock.getAsLong());
        }

        private void flushExpired(long now) {
            if (!pending.isEmpty()
                    && now - firstPendingAtNanos
                            >= policy.maxWaitNanos()) {
                flush();
            }
        }

        public void flush() {
            if (pending.isEmpty()) return;

            // Structural list copy; items are referenced.
            List<T> batch = List.copyOf(pending);

            // If sink throws, pending is not cleared.
            sink.accept(batch);

            pending.clear();
            pendingBytes = 0L;
        }

        public void close() {
            flush();
        }

        public int pendingItems() {
            return pending.size();
        }

        public long pendingBytes() {
            return pendingBytes;
        }
    }

    public static void main(String[] args) {
        AtomicLong nowNanos = new AtomicLong(0L);
        BatchPolicy policy = new BatchPolicy(
                3,
                10L,
                TimeUnit.MILLISECONDS.toNanos(100)
        );

        List<List<Event>> sent = new ArrayList<>();

        Batcher<Event> batcher = new Batcher<>(
                policy,
                Event::payloadBytes,
                sent::add,
                nowNanos::get
        );

        batcher.add(new Event(101, 4));
        batcher.add(new Event(102, 3));
        batcher.add(new Event(103, 2));
        // Reached 3 items => flush [101,102,103].

        batcher.add(new Event(104, 5));
        batcher.add(new Event(105, 6));
        // 5 + 6 > 10 bytes => flush [104], keep [105].

        nowNanos.addAndGet(
                TimeUnit.MILLISECONDS.toNanos(101)
        );
        batcher.tick(); // Flush [105] due to timeout.
        batcher.close(); // Nothing left, so nothing else sent.

        List<Integer> sizes = sent.stream()
                .map(List::size)
                .toList();

        if (!sizes.equals(List.of(3, 1, 1))) {
            throw new AssertionError("Wrong batch split: " + sizes);
        }

        int totalItems = sent.stream()
                .mapToInt(List::size)
                .sum();

        if (totalItems != 5 || batcher.pendingItems() != 0) {
            throw new AssertionError("Lost or leftover items");
        }

        System.out.println("Batch sizes: " + sizes);
        System.out.println("Total items: " + totalItems);
    }
}
```

Expected output:

```text
Batch sizes: [3, 1, 1]
Total items: 5
```

### 10.1. Tracing the Example's Event Stream

| Event | State | Flush reason |
| --- | --- | --- |
| 101 (4 bytes) | Pending 1 item/4 bytes | Threshold not reached |
| 102 (3 bytes) | Pending 2 items/7 bytes | Threshold not reached |
| 103 (2 bytes) | Pending 3 items/9 bytes | Reached `maxItems=3` |
| 104 (5 bytes) | Pending 1 item/5 bytes | Threshold not reached |
| 105 (6 bytes) | Flush 104, keep 105 | Adding would exceed `maxBytes=10` |
| `tick()` after 101 ms | Flush 105 | Exceeded `maxWait=100 ms` |

**Key point:** the final batch must not be forgotten when the source closes. `close()` sends the remainder; it does not emit an empty batch.

### 10.2. Limits of the Byte Model

`Event.payloadBytes()` is an application-declared **payload estimate**, not a measurement of actual object heap bytes. Each `Event` also carries an object header and `ArrayList` references, and `List.copyOf` may allocate a new array for references.

In production, `estimateBytes` should reflect **actual retained buffers**, including serialization, decoding, output, and copies. If a mutable payload changes size after being added, the estimate becomes stale.

### 10.3. Why Use `maxBytes - pendingBytes`?

Checking:

```java
itemBytes > policy.maxBytes() - pendingBytes
```

avoids `pendingBytes + itemBytes`, which could overflow `long` for abnormally large values. The invariant is `0 <= pendingBytes <= maxBytes` and valid items have `0 < itemBytes <= maxBytes`; hence the subtraction is non-negative.

### 10.4. Timeouts Need a Trigger Mechanism

`tick()` is invoked using a fake clock for tests. If no new items arrive and the caller **never calls `tick()`**, the batch stays pending forever even after `maxWait` elapses. In a real application, a scheduler or event loop must trigger timeouts with appropriate precision.

A synchronous sink can also block too long, delaying the timer if both share a thread. Separate handlers for timer, producer, and consumer with proper synchronization and backpressure are needed in that case.

### 10.5. Sink Errors, Retries, and Duplicates

In `flush()`:

```java
sink.accept(batch);
pending.clear();
```

If the sink throws an exception, `pending` remains intact so the caller can retry. However, the backend **may have already received/processed part of the batch before throwing**. Resending the whole batch can create duplicates unless you have:

- Idempotency IDs per event or per batch.
- Transactions or write semantics on the receiver side.
- Confirmation of which elements committed.
- A dead-letter policy for unprocessable items.
- Retry rules with backoff and limits.

**`List.copyOf` only shields the list from API mutation; it does not deep-copy mutable items.** The example uses an `Event` record containing primitives so batches stay stable. If items contain mutable byte arrays, ownership rules or defensive copies are needed to keep payloads from changing mid-flight.

## 11. When Going Asynchronous, Bound the Queues

The example above invokes the sink synchronously: if the sink slows down, the producer blocks directly at `flush()`. That is a simple form of backpressure, though not suitable for every system.

An asynchronous design might consist of:

```text
Producer
   |
   v
Batcher with maxItems/maxBytes/maxWait
   |
   v
Bounded queue (maxQueuedBytes)
   |
   v
Worker pool (maxInFlight)
   |
   v
Database/network sink
```

Bound **total live RAM**:

```text
MemoryLive ≈ memory pending
           + memory queued
           + memory in-flight
           + temporary send/parse buffers
```

When the queue is full, explicit choices include:

- Block or throttle the producer.
- Reject the request with a retryable error.
- Spill temporarily to disk if recovery is designed.
- Drop only when business rules allow and data loss is metered.

**Never silently drop critical learning-progress events** because a queue filled up. Correctness and recoverability matter just as much as performance.

### 11.1. Queue Delay Can Exceed Service Time

Large batches reduce call count, but a worker spending 200 ms on a 10,000-item batch blocks smaller batches queued behind it. In systems requiring ordering, oversized batching causes **head-of-line blocking**.

Moderate batches, partition-key splitting, or multiple workers can help, provided you account for:

- Correct ordering per learner/course.
- Associativity and ordering of reductions.
- Transaction boundaries.
- Write-lock contention on the database.
- In-flight limits and RAM usage.

## 12. Relationship Between Batching, Latency, and Throughput

**Throughput** is the rate of items processed over time. **Latency** is the time a single item takes from arrival to acknowledgment. The two are related, not interchangeable.

Example at low arrival rate:

```text
Only 2 events per second
maxItems = 100
no timeout
```

The batcher takes nearly 50 seconds to collect 100 events under steady arrivals if no other flush triggers. Call overhead per batch may look great, yet the setup is useless for a dashboard requiring 1-second updates.

At high load:

```text
20,000 events per second
maxItems = 100
```

A batch fills in a few milliseconds; the exact same `maxItems` exhibits completely different latency behavior.

**Do not choose a batch size while ignoring arrival rate, load variance, and latency percentiles.**

### 12.1. P99 Differs from the Mean

A configuration can reduce mean time while inflating P99 latency due to:

- Very large batches occasionally triggering GC pauses.
- Unusual payloads causing slow server parsing.
- Retrying entire batches when one item fails.
- Queue buildup during peak hours.
- Delayed flush timers under contention.

When an SLA constrains P99, inspect the end-to-end latency distribution rather than just throughput and average batch size.

## 13. Grouping and Business Boundaries

A batch might receive items **that must not be mixed**:

- Events from different tenants requiring separate authorization.
- Writes targeting two databases/partitions with different transaction boundaries.
- Operations requiring strict ordering for the same learner.
- Commands with different priorities or deadlines.
- Wildly varying data sizes, where one huge item slows down the whole batch.

Batches can be partitioned by:

```text
partitionKey = tenantId or courseId or learnerId
```

Key selection must stem from the contract:

- **Ordering:** must items with the same key run sequentially?
- **Isolation:** may different tenants share a single request?
- **Fairness:** can one busy tenant monopolize the entire queue?
- **Load balance:** can an overly hot partition become a bottleneck?

Batching must never arbitrarily reorder dependent commands. For instance, enrolling and then unenrolling yields different outcomes if reordered.

## 14. Partial Failure: One Bad Item in a Batch

Suppose a batch contains 100 events: 99 valid, one violating the schema.

APIs behave differently:

| Semantics | Behavior | What to prepare |
| --- | --- | --- |
| All-or-nothing | Entire batch rolls back if one item fails | Transactions and pre-validation |
| Partial success | API returns per-item outcomes | Retry only the valid subset, preserve ID mapping |
| Best-effort | Some items accepted without strong guarantees | Clear contract and reconciliation mechanism |
| At-least-once delivery | An item may be delivered again | Idempotency/dedup |
| Exactly-once effect | No duplicate effects per contract | Receiver-side transaction/idempotency; not just the batcher |

### 14.1. One Request Does Not Imply an Atomic Batch

An HTTP request carrying 100 items **does not automatically create a database transaction**. If the server writes 40 items and returns an error, the caller must know whether retrying will duplicate those 40 items.

If the system requires "each progress event counted once," event identifiers and idempotency checks at the **commit point** typically matter more than batch size.

### 14.2. Large Batch Sizes Increase Failure Blast Radius

Retrying a 10,000-item batch consumes more memory, CPU, and network than retrying a 100-item batch. Conversely, tiny batches generate many calls. Thus **error rate and retry granularity** are also variables in choosing batch size.

## 15. Batch Sizing in SoA and SIMD Processing

Suppose a simulation has columns:

```text
xs[], ys[], vxs[], vys[]
```

An update pass:

```java
for (int i = 0; i < count; i++) {
    xs[i] += vxs[i] * dt;
    ys[i] += vys[i] * dt;
}
```

Contiguous arrays can benefit cache and vectorization, yet the item count in an **I/O batch** need not equal the CPU **tile**.

### 15.1. Tiling Inside a Large Batch

```java
int tileSize = 256;

for (int start = 0; start < count; start += tileSize) {
    int end = Math.min(start + tileSize, count);

    for (int i = start; i < end; i++) {
        xs[i] += vxs[i] * dt;
        ys[i] += vys[i] * dt;
    }
}
```

Tiling does not automatically beat a single loop: some compilers and CPUs handle linear loops very well. Benefits become worth testing when each tile enables high data reuse, fuses multiple kernels, or keeps the working set inside cache.

If `count` or `tileSize` approaches `int` limits, `start + tileSize` could overflow. Production systems must bound array lengths/config values or use safe arithmetic; the snippet assumes `count` is a realistic Java array size and `tileSize=256`.

### 15.2. ECS Archetypes and Chunks

In **Entity–Component–System (ECS)**, a system iterates over entities sharing an archetype by chunks. Chunk size is influenced by:

- Number of components read/written.
- Data fragmentation and cache utilization.
- Per-chunk scheduling overhead.
- Number of entities migrating archetypes per frame.
- Work distribution across multiple workers.

Very small chunks increase scheduling overhead; overly large chunks can hurt load balance and inflate working sets. **Choose by measurement**, rather than forcing one chunk size across all archetypes.

### 15.3. SIMD Is Not Free

SIMD processes multiple same-typed values using hardware vector instructions. However, JVM/JIT behavior, data dependencies, bounds checks, conditional branches, and floating-point semantics all affect vectorizability. Never claim a Java loop will auto-vectorize solely because it uses primitive arrays or a batch size divisible by 8.

## 16. Batch Design Can Alter Arithmetic Precision

If batch processing includes a reduction:

```java
double total = 0.0;
for (double value : values) {
    total += value;
}
```

Splitting into groups and summing group totals can change **addition order**. In floating-point arithmetic, addition is not strictly associative, so results can vary slightly.

Mitigations depending on the contract:

- Preserve a deterministic summation order if reproducibility is required.
- Use compensated summation algorithms or appropriate error-reduction strategies.
- Specify a tolerance when comparing floating-point outputs.
- Use controlled integers/decimals for quantities needing exact precision.
- Check for overflow on large integer sums, e.g., `Math.addExact` when overflow must be caught.

**Never change batch/chunk counts while assuming every reduction remains bitwise identical.**

## 17. Adjusting Batch Size Dynamically Under Load

In some systems, a static batch size struggles under sharp load swings.

An adaptive controller might observe:

- `observedArrivalRate`: recent arrival rate.
- `avgBatchFill`: actual items/batch.
- `p95/p99EndToEndLatency`.
- `queueDepth`, `queuedBytes`, `inFlight`.
- `sinkServiceTime`, timeout/error rate.
- `heapUsed`, GC pause, or working set.

Based on these, adjust **within hard limits**:

```text
If queue is light, latency has headroom, call overhead is high:
    consider raising maxItems.

If P99 exceeds target, batch wait is high, or items are large:
    lower maxWait/maxItems or split processing.

If queue grows because sink is bottlenecked:
    engage backpressure; do not merely raise maxItems.

Always keep maxBytes and maxInFlight within hard bounds.
```

### 17.1. Avoiding Configuration Oscillation

If a controller immediately raises batch size when latency is low and abruptly drops it when latency spikes, the system can oscillate continuously. Safeguards include:

- Sufficiently long measurement windows.
- Hysteresis (different thresholds for scaling up vs. down).
- Small incremental steps.
- Min/max bounds.
- Freezing auto-tuning when metrics are insufficient.
- A/B testing or canarying before broad rollout.

Batch-size autotuning is a **control-system problem**; it is not necessarily better than a well-benchmarked static config when workloads are steady.

## 18. Benchmarking: Measure Both Batching and Serving

A benchmark that only runs:

```text
for each item in prebuiltBatch:
    process(item)
```

**fails to measure** batch assembly, allocations/copies, fill waiting, network, backend, or queueing.

Selecting a batch size requires at least two measurement layers.

### 18.1. Kernel/Serializer Microbenchmarks

Measure across candidate sizes:

- Cost of serializing \(B\) items.
- CPU processing cost for \(B\) items.
- Bytes and objects allocated.
- Cache misses/CPU cycles if tooling supports it.
- Effects of SoA, tiling, and vectorization where applicable.

In Java, **JMH** helps control warmup, iterations, and JIT optimizations. Outputs must be consumed; do not take one `System.nanoTime` timing and generalize universally.

### 18.2. End-to-End Macrobenchmarks

Measure with producer, queue, timer, worker, and sink approximating production:

| Parameter | Example values |
| --- | --- |
| Batch sizes | 1, 8, 16, 32, 64, 128, 256 |
| Arrival rate | 50, 200, 2,000, 20,000 items/s |
| Payload size | 128 B, 2 KiB, skewed distribution |
| Max wait | 10, 40, 80 ms |
| Concurrency | 1, 2, 4, 8 in-flight |
| Error rate | 0%, 0.1%, 1% |
| Workload | Steady, bursty, idle gaps |

These numbers are experimental candidates, not universal recommendations. You do not need the entire Cartesian product if expensive; pick representative scenarios and zoom in near performance inflection points.

### 18.3. Essential Metrics to Observe

| Metric | Why it matters |
| --- | --- |
| Throughput items/s | How much useful work the system completes |
| Calls/s | Verifies whether batching truly reduces calls |
| Batch-size distribution | Shows if timeouts/byte caps keep batches small |
| End-to-end P50/P95/P99 | User-facing SLA |
| Fill-wait distribution | Separates fill wait from service time |
| Queue dwell/depth/bytes | Detects overload |
| Sink latency P95/P99 | Checks if downstream degrades at large B |
| Heap peak/allocations/GC | Verifies memory bounds |
| Errors/retries/duplicates | Captures correctness vs. failure amplification trade-offs |
| In-flight/worker utilization | Reveals concurrency and bottlenecks |

If raising B drops calls/s while pushing P99 from 80 ms to 900 ms, the configuration may **fail product goals** despite higher throughput.

## 19. Step-by-Step Configuration Selection Process

Document a decision in 7 steps:

**Step 1 — Write down the contract.** Does data require per-key ordering? Must batches be atomic? Does the API limit request size? At which percentile is the latency SLA defined?

**Step 2 — Measure the unbatched baseline.** Calls/s, latency, throughput, CPU, memory, errors.

**Step 3 — Estimate fixed overhead.** Run small batches to gauge relative fixed cost; avoid treating \(F\) as immutable once the backend saturates.

**Step 4 — Apply hard bounds.** Payload bytes, max item size, in-flight limit, and heap budget; do not pick B exceeding service capacity.

**Step 5 — Choose `maxWait` from the latency budget.** Leave headroom for queue, service, downstream, and jitter. Verify at low load.

**Step 6 — Benchmark a range of `maxItems`.** Compare throughput alongside P99 and peak memory across diverse workloads.

**Step 7 — Test failures and operations.** Retries, idempotency, partial failures, backpressure, shutdown, bursts, and rollback capability.

Pick the configuration that **satisfies all constraints** at reasonable cost, rather than the one peaking in a microbenchmark.

## 20. Complete Decision Example

An event-ingestion system has these parameters:

```text
Average arrival rate:      200 items/s
Peak arrival rate:         2,000 items/s
Payload per item:          ~2 KiB (variable)
Fixed call overhead:       0.8 ms
CPU/item:                  0.04 ms
End-to-end P99 SLA:        120 ms
Target fill-wait budget:   40 ms
Max in-flight:             4 batches
```

Approach:

1. Set a **byte limit** low enough to stay inside the RAM budget and target API limit, rather than relying only on average payload size.
2. Since normal traffic is 200/s, 40 ms typically collects about **9 events** including the first. Thus batches of 64 or 256 items may **never fill** before timeout at normal load.
3. At peak 2,000/s, 40 ms may accumulate about **81 events** if arrivals are relatively steady.
4. Benchmark `maxItems` at 16/32/64, `maxWait=40 ms`, and an independent `maxBytes`; measure real batch-size distributions.
5. Verify P99 including queue and service time; if high, diagnose root cause instead of randomly shrinking B.
6. Bound queue/in-flight work; verify behavior when the sink slows down or returns partial failures.
7. If compute kernels need smaller tiles, decouple **tile size** from **items/request**.

**There is not enough data to claim "64 is optimal."** You still need real payload distributions, backend service times, load variance, retry policies, and peak memory measurements.

## 21. Common Mistakes

**Mistake 1 — Choosing batch size by throughput alone.** Ignoring fill-wait delay and end-to-end P99.

**Mistake 2 — Bounding count without bounding bytes.** A few large items can bloat RAM or breach max request size.

**Mistake 3 — Flushing only when the batch is full.** Under low traffic, tail batches wait arbitrarily long or forever.

**Mistake 4 — Treating timeout as the SLA.** Queue time, downstream processing, and scheduler jitter are omitted.

**Mistake 5 — Confusing max batch bytes with heap consumption.** Copies, metadata, in-flight batches, and outputs also consume RAM.

**Mistake 6 — Blindly increasing B when queues grow.** If the sink is genuinely saturated, apply backpressure or add capacity instead of accumulating infinitely.

**Mistake 7 — Measuring only a prebuilt CPU batch loop.** Omitting serialization, network, queueing, and backend costs.

**Mistake 8 — Assuming a batch API executes atomically.** Partial-failure behavior is dictated by the target API.

**Mistake 9 — Retrying the whole batch without idempotency.** Already-committed items may be re-applied.

**Mistake 10 — Using one size for network batches and CPU tiles.** The two layers optimize against different budgets.

**Mistake 11 — Using mean latency instead of P99.** Some items can wait very long while averages look good.

**Mistake 12 — Failing to test shutdown/tail flushing.** Final events remain stranded in `pending` when the process exits.

**Mistake 13 — Assuming `List.copyOf` deep-copies contents.** Mutable items can be modified after the batch reaches the sink.

**Mistake 14 — Forgetting ordering and isolation.** Mixing tenants or dependent commands can violate business contracts.

**Mistake 15 — Assuming Java SoA and large batches automatically trigger SIMD.** Compiler/JIT behavior and hardware execution must be verified.

## 22. Practice Exercises

### 22.1. Exercise 1 — Compute Fixed Cost by B

A service has \(F=1.2\) ms/call and \(c=0.06\) ms/item.

1. Calculate \(T_{\text{batch}}\) and \(T_{\text{item}}\) for \(B=1,8,32,128\).
2. Compare the per-item cost reduction from 1 to 8 vs. 32 to 128.
3. Why doesn't this table determine the optimal size by itself?
4. What happens if \(c\) rises once payloads exceed cache or the backend bottlenecks?

**Hint:** apply \(T_{\text{batch}}=F+Bc\), \(T_{\text{item}}=F/B+c\). Marginal gains shrink with B while latency and memory may rise.

### 22.2. Exercise 2 — Fill Wait at Low Load

Steady arrival of 100 items/s, flushing at \(B=32\) with no timeout.

1. Roughly how long does the first event wait?
2. Roughly how long is the average pre-flush wait?
3. If the fill-wait SLA is 50 ms, should a count-only policy be kept?
4. If `maxWait=40 ms` is added, roughly what batch size results at this load?

**Hint:** one item every 10 ms yields ~310 ms first-item wait and ~155 ms average wait; `maxWait=40 ms` typically cuts batches around 5 items under steady arrivals and timely timers.

### 22.3. Exercise 3 — Memory Limits

You have 32 MiB for batch data and directly attached buffers, 8 in-flight batches, and 4 KiB retained per item on average. Ignore fixed costs to compute the **upper bound**.

1. What is the maximum items/batch per the model?
2. If 8 MiB must be reserved for temporary buffers, what is the new limit?
3. Why aren't these two numbers final safe settings?
4. If 1% of items are 1 MiB, what extra limit does the policy need?

**Hint:** \(32\text{ MiB}/(8\times4\text{ KiB})=1024\) items; with 8 MiB reserved, 24 MiB remains, giving an upper bound of 768 items. Add a byte cap and check the real payload distribution.

### 22.4. Exercise 4 — Simulating with Java 17

Modify `BatchSizingDemo`:

1. Set `maxItems=4`, `maxBytes=12`, `maxWait=50 ms`.
2. Add events with payloads of 3, 3, 3, 3, 10, and 2 bytes.
3. Record flushes triggered by count/bytes.
4. Advance the clock by 51 ms, call `tick()`, and inspect the tail batch.
5. Also run a case with a single event followed by `close()`.
6. Verify total IDs before and after match, with no duplicates or losses.

**Hint:** distinguish a flush caused by **hitting the byte cap** from a flush triggered **before a new item would exceed the byte cap**.

### 22.5. Exercise 5 — Partial Sink Failure

A batch has IDs `[101, 102, 103, 104]`. The backend committed 101 and 102 before returning an error.

Propose:

- Idempotency IDs and where commit state is stored.
- How to retry if the backend returns the list of succeeded IDs.
- How to retry if the backend only returns a generic error.
- Why keeping `pending` in the batcher is insufficient for exactly-once effect.
- Which error/retry and time-to-recovery metrics to track.

### 22.6. Exercise 6 — P99 and Backpressure

A system receives 4,000 items/s; the sink sustains only 3,000 items/s.

1. After one minute, roughly how many items accumulate if unbounded?
2. Why isn't increasing batch size guaranteed to fix this?
3. Define a `maxQueuedBytes` policy and producer behavior when full.
4. If one tenant sends 80% of traffic, how do you prevent excessive impact on other tenants?
5. Which metrics confirm the system is recovering?

**Hint:** a 1,000 item/s deficit accumulates ~60,000 items after 60 seconds assuming steady rates and before retries.

### 22.7. Exercise 7 — Batches and Compute Tiles

An endpoint receives up to 5,000 records/request; an SoA kernel uses 6 `double` arrays and must scan each block multiple times.

1. Distinguish the transport batch limit from the CPU tile size.
2. Estimate raw primitive data size for 128 and 1,024 entities across 6 columns.
3. Why can't cache hits be inferred solely from raw byte size?
4. Choose several tile sizes to benchmark and explain what to measure.
5. If the JIT does not vectorize, should batch size be increased by default?

**Hint:** \(6\times8\times128=6144\) bytes of primitive values, and 49,152 bytes for 1,024. These numbers exclude other columns, outputs, and cache interference.

## 23. Self-Check Questions

1. How does fixed per-call cost differ from per-item cost?
2. Why does \(F/B\) decrease as B grows while per-batch duration increases?
3. How does sizing by item count differ from sizing by bytes?
4. Why shouldn't you flush only when reaching the full item count?
5. Why doesn't `maxWait` guarantee end-to-end P99 latency?
6. At low arrival rates, how does a large batch affect the first event?
7. How must a memory-budget formula account for in-flight batches?
8. Why is average item size insufficient as a hard limit?
9. How do API batch size and CPU tile size differ in purpose?
10. When queues grow due to a slow sink, how should backpressure behave?
11. Is a batch request automatically all-or-nothing?
12. Why does retrying an entire batch require idempotency?
13. In `BatchSizingDemo`, when must `tick()` be called?
14. Does `List.copyOf` deep-copy mutable items?
15. When summing floats across batches, are results guaranteed bitwise identical?
16. Does ECS chunk size mean the same thing as network batch size?
17. To optimize P99, which latency segments should you measure?
18. When auto-tuning batch size, why are hysteresis and hard limits required?
19. Can you pick the "optimal batch size" from a linear formula without measuring?
20. What metrics would compel you to shrink batch size even while average throughput is rising?

## 24. Summary

**Batch size must be chosen simultaneously along three main axes: call overhead, memory, and latency.** Large batches can amortize per-item fixed overhead, yet they increase fill-wait delay, live data retention, and the risk of one batch blocking other requests or triggering wide retries.

In **Data Oriented Programming**, separate boundaries with distinct goals: **transport batches** to reduce calls, **storage batches** aligned with transactions, and **compute tiles** to optimize locality, cache, and SIMD opportunities. A practical configuration typically pairs **item count, byte count, wait time, and in-flight batch** limits with backpressure and explicit error-handling policies.

To pick an appropriate value, start from business contracts and SLAs, estimate budgets, test a range of sizes, and measure **throughput, P95/P99 latency, fill wait, memory, GC, and downstream latency across the full pipeline**. Keep data ownership clear, avoid uncontrolled shared mutation, and never trade correctness for a few percent of throughput. **The best batch is the one that satisfies system bounds with reasonable measured total cost**, not the one packing the most items.
