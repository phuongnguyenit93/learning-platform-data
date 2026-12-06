# Demand-Driven Flow Control (Backpressure)

## 1. Why Do Data Processing Pipelines Need Backpressure?

In the **DATA_PROCESSING** module, pipelines may read sources from collections, files, JDBC, APIs, or message brokers; then normalize, filter, transform, group, join, and aggregate using Java Collections and the Stream API, or run as batch, streaming, and distributed jobs. Those stages do not necessarily run at the same speed.

Suppose a producer emits **8,000 events/second**, while the sink durably writes only **3,000 events/second**. If the producer keeps pushing data into memory regardless of capacity, pending events grow by roughly **5,000/second**. A queue with 50,000 slots can fill in about **10 seconds** if load stays constant and other factors are ignored. The application can then spike RAM usage, spend excessive time in GC, suffer higher latency, reject requests, or even run out of memory.

**Backpressure (demand-driven flow control)** is a mechanism for a **downstream** component to signal its remaining intake capacity **upstream**, preventing more data from entering than can be safely processed or buffered. The signal can take the form of **requested counts (demand/credits)**, remaining slot counts, in-flight execution limits, pause/resume states, or a rate the source must obey.

Key point: backpressure **does not increase sink processing power**. It limits how much work enters an overloaded system, shifts pressure back toward the source, or transitions to another explicitly contracted strategy.

### 1.1. Learning Objectives

After this lesson, learners can:

1. Identify scenarios where producers outpace consumers and predict the consequences of unbounded queues.
2. Distinguish **backpressure**, **buffering**, **rate limiting**, **throttling**, **load shedding**, and **retries**.
3. Describe downstream → upstream demand/credits mechanics.
4. Estimate queue limits, in-flight record counts, and memory budgets when multiple workers run concurrently.
5. Intentionally use Java 17 **`Flow.Publisher`, `Flow.Subscriber`, `Flow.Subscription.request(n)`**, and `SubmissionPublisher`.
6. Distinguish in-RAM processing signals from durably committed sinks and checkpointed sources.
7. Design backpressure for file/JDBC batches, API calls, Kafka/event streaming, and distributed pipelines.
8. Measure, test, and tune backpressure under large payloads, hot keys, timeouts, retries, and late events.

### 1.2. A Scenario to Distinguish

~~~text
Event source
  8,000 records/s
        |
        v
Parse + normalize (12,000/s)
        |
        v
Join + aggregate (7,000/s)
        |
        v
Database sink (3,000/s)    <- bottleneck
~~~

Adding threads to the parsing step does not help the database exceed 3,000 records/s; it may only put more pressure on queues. To stabilize the system long term, bring admitted work close to sustainable capacity, increase capacity at the bottleneck, or apply an authorized storage/routing/shedding strategy.

## 2. Backpressure Is Not Just a Bigger Buffer

| Mechanism | Problem Solved | Important Limitation |
|---|---|---|
| **Backpressure** | Downstream announces intake capacity; upstream adjusts sending | Works only if the signal reaches a point that can slow down |
| **Bounded buffering** | Absorbs short bursts within RAM/disk limits | Once full, still needs handling; creates no extra throughput |
| **Rate limiting** | Caps producer/client speed by quota | A fixed rate can still be too high when the sink degrades |
| **Throttling** | Slows down when load/quota conditions hit | Can use rate limits or backpressure; needs clear signals |
| **Load shedding** | Proactively drops/rejects work by priority | Can lose data/work without a supporting contract |
| **Retry/backoff** | Retries transient failures | Without in-flight limits, can trigger retry storms |
| **Circuit breaker** | Stops calling an unhealthy or persistently overloaded target | Does not store deferred work on its own |
| **Spill-to-disk** | Shifts pressure from RAM to external storage | Requires quotas, retention, durability, and recovery |
| **Scale out** | Increases capacity by adding workers/partitions | Does not fix hard database/lock/hot-key ceilings |

If a producer can pause, backpressure is generally preferable to dropping. If the source is a physical device that cannot stop, combine a **bounded buffer with an overflow mechanism**: durable persistence, error responses, device rate control, or approved priority shedding.

### 2.1. “Pushing Faster” Can Slow the System Down

More in-flight tasks mean higher memory usage, more context switches, lock contention, and competing requests at the sink. Deep queues raise **p99 latency** even before average throughput drops. During database timeouts, retrying all tasks simultaneously can overload the database even further.

**The goal is not keeping queues perpetually at 0.** A finite amount of buffering leverages bursts and hides brief latency jitters. The goal is **stable queues, latency within SLO, memory within budget, and zero lost or duplicated results**.

## 3. Backpressure Travels Opposite to Data Flow

Data typically flows from upstream to downstream. Demand signals travel the opposite way:

~~~mermaid
flowchart LR
    A["Source / Producer"] -->|"Data events"| B["Parse / Transform"]
    B -->|"Data events"| C["Join / Aggregate"]
    C -->|"Writes"| D["Sink / DB"]
    D -.->|"Capacity / ACK / credits"| C
    C -.->|"Request / pause / credits"| B
    B -.->|"Request / bounded read"| A
~~~

Mechanisms include:

- **Pull:** consumer calls `next()` or queries more data only when capacity remains.
- **Demand/credits:** subscriber requests `n` items; publisher does not emit `onNext` beyond granted demand.
- **Queue capacity:** upstream blocks, waits for space, or times out when queues are full.
- **Bounded in-flight:** at most `k` requests awaiting responses.
- **Broker coordination:** consumer slows/pauses fetches; broker retains backlog within retention/quotas.
- **Explicit flow control:** protocols using windows/credits or load feedback.

Not every system propagates throttling signals all the way to the **physical source**. For example, pausing a Kafka consumer raises **consumer lag** while Kafka producers continue writing to the broker. That shifts backlog onto the broker instead of consumer memory; check retention, quotas, and catch-up capacity.

### 3.1. Credit-Based Cycle

~~~text
Subscriber has capacity for 4 items:
    request(4) --------------------> Publisher

Publisher sends at most 4 onNext calls per demand:
    onNext(e1), onNext(e2), onNext(e3), onNext(e4)

Subscriber finishes processing 2 items:
    request(2) --------------------> Publisher

Publisher is again allowed to send within granted demand.
~~~

In Reactive Streams / Java Flow demand models, demand is **the count allowed to be emitted to the subscriber**; the publisher may still hold a **bounded internal buffer**, and the subscriber may process asynchronously. Never assume `request(n)` automatically guarantees **n records were durably written**.

### 3.2. Request Does Not Mean Business Acknowledgement

- `request(1)` says: “I permit receiving one more item.”
- `onNext(event)` says: “The item has been delivered to the subscriber.”
- `sink.commit(event)` says: “The item has been durably written by the sink per contract.”
- `checkpoint(sourcePosition)` says: “Source progress up to that position is confirmed under the recovery protocol.”

A subscriber might request more after **finishing in-RAM processing**, while database side effects remain uncommitted. Committing offsets too early risks data loss on crashes; committing late risks replays, requiring idempotency to avoid duplicate processing.

## 4. Rate Models and Queue Growth

Let:

- \(\lambda\): average work arrival rate (records/s).
- \(\mu\): sustainable processing rate (records/s).
- \(Q(t)\): pending backlog at time \(t\).

In a simple model, when **\(\lambda > \mu\)** without regulation, backlog grows roughly as:

\[
\frac{dQ}{dt} \approx \lambda-\mu.
\]

If \(\lambda=8,000/s\), \(\mu=3,000/s\), and the mismatch holds for 10 seconds:

\[
\Delta Q \approx (8,000-3,000)\times10=50,000\text{ records}.
\]

This is a constant-rate approximation; in reality, arrival bursts, retries, serialization overhead, GC, and varying record complexity cause rates to fluctuate.

### 4.1. Little's Law and Latency

For a **steady-state** system over an observation window, Little's Law states:

\[
L = \lambda_{\mathrm{completed}}\times W,
\]

where \(L\) is the average number of work items in the system, \(\lambda_{\mathrm{completed}}\) is average completion throughput, and \(W\) is average time spent in the system.

If completion throughput is 1,000 records/s and average end-to-end time is 0.4 seconds:

\[
L \approx 1,000\times0.4=400\text{ records}.
\]

This is not a formula for predicting **p99 latency** from in-flight counts. Never plug \(W_{\mathrm{p99}}\) in place of mean \(W\) and claim it as exact Little's Law; tail latency must be measured separately.

### 4.2. Buffer Budgeting by Worker Count

Given:

- `M_buffers`: remaining budget for buffers after subtracting baseline state/heap and headroom.
- `P`: number of batches processing concurrently.
- `Q`: number of batches allowed to wait in bounded queues.
- `B`: records per batch.
- `s`: memory reserved per record, including objects and overhead.

Estimate:

\[
M_{\mathrm{peakBuffer}}\approx (P+Q)\times B\times s.
\]

For instance, `P=4`, `Q=4`, `B=1,000`, `s=8 KiB` yields a budget of roughly **62.5 MiB** solely for record buffers, excluding baseline heap, window state, serialization, network buffers, or native memory. If `Q` is unbounded, total memory can grow infinitely even if `B` is tiny.

**Do not bound only by record count.** Payloads can range from bytes to many MB. With large JSONs, combine `maxRecords`, `maxSerializedBytes`, `maxWait`, and `maxInflight`.

### 4.3. Early Warning Signs of Queue Growth

Early symptoms:

- Queue depth climbs steadily and does not drop after bursts.
- Time spent in queue exceeds latency SLOs.
- P95/p99 sink latency rises; request timeouts and retries climb.
- GC pauses, heap/RSS, or state bytes increase.
- Consumer lag / watermark lag grows, checkpoints slow down.
- Committed throughput stops increasing even when concurrency rises.

Backpressure should trigger **before** OOM, not only once queues hit 100% full.

## 5. Java 17: Flow API and Demand

Java 17 provides the `java.util.concurrent.Flow` interfaces:

| Component | Responsibility |
|---|---|
| `Flow.Publisher<T>` | Registers subscribers and emits signals |
| `Flow.Subscriber<T>` | Receives `onSubscribe`, `onNext`, `onError`, `onComplete` |
| `Flow.Subscription` | Allows `request(n)` or `cancel()` |
| `Flow.Processor<T,R>` | Both subscriber and publisher to chain stages |
| `SubmissionPublisher<T>` | A publisher implementation with buffer and executor |

Flow follows demand rules: `request(n)` with `n > 0` adds demand; `onNext` must not exceed granted demand; invalid `request` calls can terminate the subscription with an error; `cancel` terminates demand on the subscription.

Note: `Flow` is an asynchronous communication interface; **it does not automatically implement** database transactions, state snapshots, commit logs, or end-to-end exactly-once. The `Subscriber` must determine when work is sufficiently complete to request more.

### 5.1. Why request(Long.MAX_VALUE) Is Not Fine-Grained Backpressure

If a subscriber calls `request(Long.MAX_VALUE)`, it allows the publisher to emit a virtually unlimited amount of items under demand. This is convenient when the subscriber's contract supports unbounded consumption, but it imposes no limit on **in-flight items** through demand. Even if a particular publisher keeps a bounded internal buffer, never rely on unbounded requests to control RAM when downstream is slow.

### 5.2. Calling request(1) After Processing

A subscriber can start with `request(1)` and request the next item only after finishing the previous one. That keeps demand small and easy to understand for sequential processing. It **does not guarantee the entire pipeline holds only one record in memory**, because publishers may pre-buffer and other stages have their own queues.

If processing \(k\) tasks concurrently, combine demand/credits with semaphores/in-flight tracking. However, ordering, error handling, and per-partition checkpoints require explicit design beyond simply calling `request(k)`.

## 6. Runnable Java 17 Example: Slow Subscriber and Finite Buffer

This example uses `SubmissionPublisher<Integer>` with a small buffer; the subscriber requests **one** element at a time only after finishing the previous one. The producer submits from the main thread while the subscriber runs on a separate executor. When the publisher's buffer fills, `submit` can **block** instead of accumulating unbounded data.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class FlowBackpressureExample {

    public static void main(String[] args) throws Exception {
        ExecutorService delivery = Executors.newFixedThreadPool(1);
        CountDownLatch completed = new CountDownLatch(1);
        AtomicInteger consumed = new AtomicInteger();
        AtomicReference<Throwable> failure =
            new AtomicReference<>();

        try {
            try (SubmissionPublisher<Integer> publisher =
                     new SubmissionPublisher<>(delivery, 4)) {

                publisher.subscribe(new Flow.Subscriber<>() {
                    private Flow.Subscription subscription;

                    @Override
                    public void onSubscribe(
                            Flow.Subscription value) {
                        subscription = value;
                        subscription.request(1);
                    }

                    @Override
                    public void onNext(Integer value) {
                        try {
                            // Simulate a slow downstream stage.
                            Thread.sleep(25);
                            consumed.incrementAndGet();

                            // Request more only after finishing processing.
                            subscription.request(1);
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                            failure.compareAndSet(null, ex);
                            subscription.cancel();
                            completed.countDown();
                        }
                    }

                    @Override
                    public void onError(Throwable throwable) {
                        failure.compareAndSet(null, throwable);
                        completed.countDown();
                    }

                    @Override
                    public void onComplete() {
                        completed.countDown();
                    }
                });

                long started = System.nanoTime();

                // submit can block the main thread when the subscriber's
                // buffer has no remaining space.
                for (int i = 1; i <= 20; i++) {
                    publisher.submit(i);
                }

                long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - started);
                System.out.println(
                    "Submitting took ms=" + elapsedMs);
            }

            // Publisher is closed; wait for subscriber to receive onComplete
            // after previously emitted items.
            if (!completed.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Subscriber did not complete");
            }

            if (failure.get() != null) {
                throw new IllegalStateException(
                    "Subscriber failed", failure.get());
            }

            System.out.println(consumed.get()); // 20
        } finally {
            delivery.shutdown();
            if (!delivery.awaitTermination(3, TimeUnit.SECONDS)) {
                delivery.shutdownNow();
            }
        }
    }
}
~~~

### 6.1. Why Does This Example Demonstrate Backpressure?

- The publisher has a **bounded internal buffer**. Argument `4` is the requested maximum buffer capacity; the implementation may round actual capacity, so do not treat it as an **absolute RAM cap**.
- The subscriber grants only **one initial demand**, then calls `request(1)` after each item completes.
- Producer and consumer run independently; the producer does not accumulate unbounded unconsumed events.
- When the subscriber is slow and the buffer reaches capacity, `SubmissionPublisher.submit` can block until space opens.
- The `Submitting took` duration depends on environment and thread scheduling; **there is no fixed millisecond value to assert**.

Using `Thread.sleep` only simulates a slow downstream stage; it is not a production throttling strategy. In a real system, granting more demand should tie to a **meaningful completion point**, such as confirmed data writes, while still protecting durable commits/checkpoints separately.

### 6.2. What Happens With offer?

`SubmissionPublisher` also offers `offer` with handling when the buffer has no space. It can time out, invoke a drop handler, or discard items depending on the overload policy; this differs from `submit`, which blocks when full.

**Never use silent offer/drop for financial data.** If load shedding is allowed, record counts, reasons, `eventId`/`reasonCode`, and confirm the data-loss policy. For zero-loss data, the source must pause or persist elsewhere when it cannot push more.

### 6.3. Code Limitations

This example is **in-memory flow control** and lacks:

- Queues durable across restarts.
- Source offsets and checkpoints.
- Database transactions.
- Dedup/idempotency.
- Key-based partitioning and order preservation.
- Protection against event loss when the process is killed.
- Retry / poison-record protection.
- Payload byte or state-store memory tracking.

If the subscriber cancels or the publisher closes improperly, in-RAM `consumed` counts do not prove side effects were durably written. This code works for studying demand, not directly for processing payment transactions.

### 6.4. Flow Details to Keep in Mind

- A publisher can have **multiple subscribers**: each subscription has its own demand and buffer; a slow subscriber can affect publisher throughput depending on the implementation.
- `onNext` should not run very long blocking work on a shared thread serving multiple subscribers if it stalls the executor.
- `cancel()` does not guarantee pending data has flushed.
- `onError` is a terminal subscription signal; never emit `onNext` afterward.
- When writing a custom `Publisher`, handle concurrency, request reentrancy, demand overflow/saturation, nulls, cancellation, terminal signals, and proper signal ordering.
- **Standard Java Stream API** is not a demand-driven reactive stream. `stream().toList()` can materialize all results and pressure memory.

## 7. Java Collections and Bounded Queues

Beyond Flow, Java offers primitives to bound producer–consumer flows:

- `ArrayBlockingQueue<T>`: fixed capacity; `put` blocks when full and `take` blocks when empty.
- `LinkedBlockingQueue<T>(capacity)`: accepts explicit capacity; **do not** accidentally use the effectively unbounded constructor per application logic.
- `Semaphore`: bounds in-flight tasks/requests.
- `ThreadPoolExecutor` with bounded `BlockingQueue`: controls threads and queue depth, with a rejection policy.
- `ExecutorCompletionService`: collects task results, though it does not cap submissions itself.
- `Flow.Subscription.request(n)`: demand signal for Flow-compliant publishers.

`ArrayBlockingQueue` example:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

// Buffer at most 100 events in JVM.
BlockingQueue<String> queue =
    new ArrayBlockingQueue<>(100);

// Producer: when full, put blocks until space frees.
// Reading/blocking must run on a thread that can wait safely.
queue.put("event-1");

// Consumer: takes one event from queue.
String event = queue.take();
~~~

This is an illustrative snippet, not a full job. `queue.put` blocks the producer **inside the JVM**, but does not propagate limits to external devices/brokers, is not durable, and does not solve consumer crashes between `take` and sink write.

### 7.1. Avoid Unbounded Queues in Executors

~~~java
// Design should consider bounding the queue:
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    4, 4,
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(200),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
~~~

This snippet assumes `import java.util.concurrent.*`. With `CallerRunsPolicy`, when the executor and queue are full, tasks can run on the submitting thread, **slowing upstream**. However, if the source thread is an event loop that must not block, this policy can drop heartbeats or violate latency. If the executor is already shut down, `CallerRunsPolicy` silently drops tasks instead of running them; design the lifecycle and check explicitly rather than treating it as a default lossless solution.

### 7.2. When to Use offer(timeout)?

~~~java
boolean accepted =
    queue.offer(event, 200, TimeUnit.MILLISECONDS);
if (!accepted) {
    // Do not silently drop the event.
    // Pause source, return retryable error, or durable spill.
}
~~~

`offer(timeout)` does not magically turn a queue into durable storage. If `accepted=false`, the caller **still owns responsibility** for handling the record and source checkpoint; do not commit the offset as if it succeeded.

## 8. Bounded Concurrency With Semaphores

When calling an asynchronous API/database, limit the number of requests awaiting results, not just batch size. A `Semaphore(maxInflight)` helps:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

Semaphore permits = new Semaphore(8);

// Illustrative code: must acquire before issuing async request.
if (!permits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
    throw new IllegalStateException(
        "No downstream capacity; retry upstream safely");
}

try {
    CompletableFuture<Void> writeFuture =
        writeToSinkAsync(event); // Assumed application API

    // Release permit once async result is handled,
    // including failure completions.
    writeFuture.whenComplete((ignored, failure) -> {
        permits.release();
        // Record success/error and checkpoint separately
        // per source-sink contract.
    });
} catch (RuntimeException ex) {
    permits.release();
    throw ex;
}
~~~

This is an **illustrative design snippet**, not a standalone program because `writeToSinkAsync` and `event` belong to the application. Each acquire must release exactly once. Add timeouts/lifecycles for hung futures, handle callback errors, and distinguish **future completion** from **durable commit**. If an async API returns a completed future while the sink only queued it internally, releasing the permit too early can exceed real capacity.

### 8.1. In-Flight Across Tiers Must Be Summed

With 4 workers, each issuing 8 requests, and each request holding 500 records, **16,000 records may be in-flight** at the sink, excluding source buffers, retry queues, and state. Picking `8` permits does not enforce a cluster-wide limit across multiple JVMs; you need cluster quotas / per-node capacity and an overall strategy.

### 8.2. Little's Law for Choosing Initial Concurrency

For a sink with 100 ms average latency and a target throughput of 200 requests/s, the required average in-flight requests are roughly:

\[
L \approx 200\times0.1=20\ \text{requests}.
\]

This is a starting point **for load testing** in steady state, not a guarantee that 20 is optimal. Test limits of 8, 16, 24, and 32 and inspect committed throughput, p95/p99 latency, queue depth, and errors. Pushing concurrency too high can cause sink contention and make it slower.

## 9. Backpressure in Batch Pipelines

Batches are finite data, yet can still be too large for RAM. With 10 million transactions, never call `Files.readAllLines()` and `stream().toList()` before chunking.

Design approaches:

1. Read via **cursor/iterator/fetch size** with bounded memory.
2. Split into batches by `maxRecords` and `maxBytes`.
3. Bound in-flight and queued batches.
4. Send to the sink only when capacity exists; do not pile up unboundedly in an executor.
5. Commit output and checkpoint source after durable processing.
6. When the sink slows, **throttle reading** or pause fetching so RAM pressure does not keep rising.

### 9.1. JDBC Fetch Size Is Not Write Batch Size

`Statement.setFetchSize(n)` is a driver hint for reading; cursor/buffering behavior depends on the database and config. It does not automatically bound processing or write batches. A pipeline can fetch 500 rows, transform in batches of 1,000, and write JDBC batches of 250 — provided every buffer and concurrency level is bounded.

For mutable databases, use a reproducible snapshot/range; slow reading must not drift the snapshot into a later source state if the contract requires consistency.

### 9.2. Do Not Equate Batch Size With Backpressure

Larger batch sizes reduce round-trips but increase RAM, transaction duration, retry cost, and latency. Backpressure requires **feedback on downstream capacity**, not merely setting `batchSize=1,000`. If the sink has zero remaining capacity, a 1,000-record batch still has to wait or be durably staged.

### 9.3. Batch Retries Can Create Secondary Pressure

If 100 batches time out simultaneously and retry at once, in-flight requests spike. Bound **retry concurrency**, use exponential backoff with jitter, distinguish transient errors from permanent data errors, and never dump all failed batches into an unbounded queue.

**Backpressure + retries** must share the same resource budget, rather than treating retries as “free work” outside limits.

## 10. Backpressure With Streaming and Message Brokers

In streaming, sources can usually replay from a log position. When downstream overloads, consumers can slow reads; backlog accumulates at the broker or upstream storage instead of bloating worker RAM.

### 10.1. Three Queue Layers in a Stream

~~~text
Broker log (retention/quota)
       |
       v
Consumer fetch/poll buffer
       |
       v
Transform/window state + queue
       |
       v
Sink in-flight requests + DB backlog
~~~

“Enabling backpressure on one queue” does not stabilize all remaining layers automatically. Check:

- Does the broker have enough retention/quota when consumers slow down?
- Does the consumer have fetch buffers or prefetching still holding data?
- Do stateful operators accumulate keyed/window state outside record queues?
- Are retry queues sitting outside limits?
- Does the sink bound connection pools, write batches, transactions, and max in-flight?

### 10.2. Kafka Consumer: Pause/Resume and Commit Progress

Reference architecture:

~~~text
poll records
  -> enqueue into per-partition bounded buffer
  -> workers process
  -> durable sink commit
  -> update contiguous completed positions
  -> commit offsets per partition
~~~

When buffers exceed a high watermark, the consumer can **pause the relevant partitions**; when buffers drop below a low watermark, **resume**. Two thresholds prevent constant pause/resume flapping.

However, note:

- `pause` in a Kafka consumer controls **consumer fetching** per partition; it does not tell external producers to stop writing to the broker.
- You must still keep the `poll` loop running and maintain heartbeats/liveness per consumer group APIs and configs. Do not block the consumer thread with a long `put` that causes rebalance loss.
- Consumer APIs enforce **thread ownership**; do not arbitrarily call `pause`, `resume`, or `commit` from worker threads.
- One poll batch can span multiple partitions; checkpoints/offsets must track **contiguous completed positions per partition**, not a single batch-wide `maxOffset`.
- `max.poll.records` bounds records returned per poll, **not** client-wide memory budgets or a promise the sink will keep up.
- After a rebalance, old tasks must be canceled or fenced via generation/fencing to prevent late side effects.

### 10.3. When Consumers Stay Slow Too Long

If producers still write 8,000/s while the sink handles 3,000/s, broker backlog grows at ~5,000/s. This is a big improvement over consumer OOM, yet **not a sustainable solution** if retained data hits retention/quota before sink capacity increases.

Monitor `consumer_lag`, `oldest_unprocessed_age`, `retention_headroom`, and **catch-up time**. If the consumer runs at 10,000/s after fixing the sink, draining a 1-million-record backlog takes time; capacity must exceed arrival rate significantly to catch up.

### 10.4. Watermarks and Late Data

Backpressure lengthens how long records wait, but **event time must never change** to processing time. An old `eventTime` processed late may still belong to an earlier window semantically.

Depending on the engine, watermark propagation/holding during backpressure or idle sources varies. Check:

- Does the watermark advance past unprocessed in-flight data?
- Are window state and allowed lateness set appropriately?
- Do late events require corrections or side outputs?
- After restarts, are state snapshots and source positions consistent?

Never use backpressure as an excuse to drop late data from financial aggregations.

## 11. HTTP APIs, 429, Timeouts, and Throttled Retries

When calling HTTP/gRPC, downstream can signal overload via:

- HTTP `429 Too Many Requests`.
- HTTP `503 Service Unavailable`.
- Timeouts or rising response latency.
- Quota headers or `Retry-After` when supported by contract.
- Business payload fields specifying limits or request sizes.

A 429 response is usually a **signal to slow down or defer traffic**, not an invitation to immediately retry 100 times in parallel.

### 11.1. Safe Sending Flow

1. Acquire a permit from `maxInflight`.
2. Check `maxItems`, `maxRequestBytes`, and timeout.
3. Send the request with an **idempotency key** if it causes side effects.
4. On success, verify commit status per API and release the permit.
5. On retryable responses, honor valid `Retry-After` if applicable, combined with backoff/jitter and attempt limits.
6. On permanent data errors, quarantine the record per contract instead of retrying forever.
7. On timeouts with unknown commit outcome, **reconcile** by key or transaction ledger if the API supports it.
8. Checkpoint the source only after required outputs and error branches are durably handled.

### 11.2. Retry Storms and Retry Budgets

Suppose a source sends 2,000 requests/s and 20% time out. If every failed request retries immediately without limits, actual attempts surge and the target can collapse. Bound retry rates/in-flight counts, add jitter, and lower concurrency when throttling appears.

An illustrative policy:

~~~text
maxInflight = 16
maxRetries = 4
retryBackoff = bounded exponential + jitter
maxQueueAge = 30 seconds
onPermanentFailure = quarantine
onCapacityExceeded = pause upstream / retryable error
~~~

This is an **example policy**, not an optimal default. Too small a `maxQueueAge` can cause business failures for zero-loss events; use durable spooling instead of dropping.

### 11.3. Separate Overload Errors From Data Errors

HTTP 429/503 may call for backoff; schema errors, unsupported currencies, or missing keys rarely resolve by retrying the same payload. Do not let “one poisoned record” continually hold permits and block healthy events.

## 12. Backpressure for Stateful Operators

Processing pipelines have more than record queues. **Deduplication**, **grouping**, **joins**, **sorting**, and **windowing** can hold massive state even when queues are short.

### 12.1. Grouping and High-Cardinality Keys

If using:

~~~java
Map<String, List<Payment>> byCustomer =
    payments.stream().collect(
        Collectors.groupingBy(Payment::customerId));
~~~

each group retains all payments for that customer. Growing data grows RAM linearly with records, and queue backpressure does not solve **state growth**.

If only count/sum is needed, maintain per-key partial aggregates instead of full `List`s. With huge key cardinality, use durable state stores / external aggregation, spilling, or proper partitioning. The snippet assumes `Payment` and `payments` already exist in the application.

### 12.2. Joins Need Data From Both Sides

In event-time stream–stream joins, a fast side can accumulate state waiting for the other side. Pausing only the fast side without considering watermarks, TTLs, and state retention can still miss matches or bloat RAM.

You need to:

- Choose join windows / state TTLs based on business semantics.
- Throttle each input independently to prevent starvation.
- Handle out-of-order and late data.
- Bound state key counts and per-key state sizes.
- Track `state_bytes`, `state_entries`, `join_wait_age`, `watermark_lag`.

### 12.3. Sorting and Top-K

Sorting an entire unbounded stream by holding all records in RAM is infeasible even if backpressure blocks the source. For large batches, use external sort/merge with spilling; for streams, use bounded windows or stateful top-K.

### 12.4. Hot Keys and Fairness

One customer generating 50% of all events can overload one partition while other partitions sit idle. Adding workers globally does not solve **a single key requiring sequential processing**.

Consider pre-aggregation, mergeable sharding, splitting stateless steps ahead of keyed state, per-key throttling, or improved partitioning. However, altering keys/partitioning can impact ordering and idempotency and must follow the contract.

## 13. Workflow, ACK, Checkpoints, and Exactly-Once

Flow control and **recovery correctness** are related but do not replace each other.

### 13.1. Distinct Milestones

~~~text
RECEIVED          -> record entered consumer buffer
PROCESSED_IN_RAM  -> temporary normalize/validate/aggregate finished
SINK_STAGED       -> target may have only received, not committed
SINK_COMMITTED    -> result durable per contract
SOURCE_CHECKPOINT -> source position safely confirmed
~~~

If source offsets commit as soon as events enter the queue, worker crashes can **lose** records sitting in RAM. If the sink commits before source checkpointing fails, replays occur, requiring **idempotency**.

### 13.2. When Should Backpressure Pair With ACKs?

A credit-based protocol may **return credits** only after downstream work completes per contract. In other systems, credits only mean workers can accept more in RAM while durable ACKs occur later. Specify explicitly:

- Are credits returned on **dequeue**, **transformation completed**, or **sink commit**?
- If returned early, how many items remain in-flight outside the queue?
- On worker crash, which records replay and which already have side effects?
- Must dedup/transaction IDs persist across restarts?
- On task timeout, is the permit released once while the remote request might still be running?

Never write that `request(1)` or `queue.take()` guarantees end-to-end exactly-once.

### 13.3. A Crash Timeline

~~~text
t0  Consumer reads offset 100
t1  Queue has space, record admitted
t2  Worker sends UPDATE/INSERT to sink
t3  Sink commits successfully
t4  Consumer crashes before source commit
t5  Broker replays offset 100
~~~

A correct design must not produce a second business effect at t5. Use idempotency keys, transactional sinks, outboxes, or ledgers. Backpressure protects runtime memory, **not** this replay case by itself.

### 13.4. When the Sink Lacks Transactions

Use **idempotent upserts** keyed by business/event ID alongside output versions and conflict detection. For financial records, never execute `total = total + amount` without an event-level guard; replay will double-count.

If a multi-record batch returns partial success, identify which records committed and retry the rest or replay the whole batch idempotently. Do not mark an entire batch done merely because an API returned HTTP 200 without per-item confirmation per contract.

## 14. Strategies When Downstream Cannot Accept More

When queues fill or permits run out, the system **must decide**, not merely “retry” infinitely.

| Situation | Strategy | Conditions / Risks |
|---|---|---|
| Pausable source | Block/pause upstream | Don't stall event loops/heartbeats; preserve liveness |
| Error-capable source | Fail fast with retryable code | Caller must handle retry/backoff |
| Durable broker source | Reduce fetches to hold backlog at broker | Monitor retention and consumer lag |
| Non-pausable source | Bounded spool-to-disk | Needs quota/retention/checksum/recovery |
| Loss-tolerant telemetry | Priority drop or sampling | Business-approved, measure dropped |
| High-priority events | Reserved capacity / priority queue | Prevent starvation of lower-priority traffic |
| Temporary sink outage | Circuit breaker + bounded retries | Needs durable queue if zero-loss |
| Demand persistently exceeds capacity | Scale, partition, or fix bottleneck | Backpressure regulates; it creates no capacity |

### 14.1. Fail Fast Can Beat Deep Queues

For synchronous APIs requiring 200 ms responses, queuing requests for 30 seconds is already an **SLA violation** even if processing eventually succeeds. Returning 429/503 with an appropriate retry-after can be better, provided the caller contract permits retries without duplicate side effects.

### 14.2. Dropping Must Be a Transparent Decision

If load shedding is enabled:

- Define droppable event types and priority levels.
- Record reason codes, counts, rates, and load sources.
- Never report success or commit offsets when mandatory records remain unprocessed.
- Isolate best-effort telemetry from financial transactions.
- Provide audit/repair paths if data still matters for final reports.

“Reduced RAM via unmeasured drops” is never a backpressure success.

## 15. Backpressure Across Multiple Stages and Machines

A distributed pipeline may contain multiple queues:

~~~mermaid
flowchart TD
    A["Producer"] --> B["Broker partitions"]
    B --> C["Decode + Validate"]
    C --> D["Keyed Join / Window"]
    D --> E["Batch Sink Buffer"]
    E --> F["Database"]
    F -.->|"Capacity / slow writes"| E
    E -.->|"Bounded demand"| D
    D -.->|"Credits / queue capacity"| C
    C -.->|"Pause fetch"| B
~~~

Identify the **first downstream point likely to overload**, then ensure throttling signals propagate upstream to where work can wait or persist durably. If stage C keeps reading/pushing unboundedly while stage D asks to slow down, backpressure **breaks** at C.

### 15.1. Common Stage-Wiring Mistakes

- Stage A is bounded, yet stage B uses an unbounded `LinkedBlockingQueue`.
- A subscriber calls `request(1)`, yet a callback fires thousands of async writes without permits.
- Counting in-flight batches without counting bytes or records per batch.
- When one partition stalls, the producer keeps pushing into a global queue and starves other partitions.
- Retry queues sit outside limits, allowing total load to grow.
- Checkpoint threads wait on blocked tasks while tasks wait on checkpoint signals, causing **deadlock**.
- Calling blocking APIs on the event loop responsible for demand/heartbeats.
- Per-instance limits allow scaled-out instances to exceed cluster-wide database quotas.

### 15.2. Fairness and Priority

Services often serve multiple tenants, sources, or event types. A single global FIFO lets a hot tenant consume all capacity.

Techniques include:

- **Per-tenant quotas** or in-flight limits.
- **Weighted fair scheduling** for priority classes.
- **Reserved capacity** for critical transactions.
- **Aging** to prevent starvation when low-priority queues wait too long.
- Hot-key limits and per-partition/tenant queue depth metrics.
- Isolated scaling per group where feasible.

Priority does not replace idempotency; retries for high-priority groups must also stay budgeted.

## 16. Dynamically Adjusting Rate and Concurrency

When load shifts, a static `maxInflight` can be too low when the sink is healthy and too high when it degrades. Consider **adaptive concurrency** with min/max bounds and feedback:

- When the sink is healthy, p95 latency is low, and backlog grows: increase very slowly with bounds.
- When 429/503/timeouts rise or latency spikes: cut concurrency/rate.
- Use hysteresis/cooldowns to prevent constant oscillation.
- Keep bounded queues and byte caps fixed to sink capabilities.
- Never raise concurrency above downstream quotas/connection pools.
- Log configs, adjustment versions, and metrics for evaluation.

### 16.1. Conceptual AIMD Example

A policy might look like:

~~~text
initial maxInflight = 8
min = 2, max = 32

Each stable error-free interval with sufficient demand:
    maxInflight = min(max, maxInflight + 1)

When throttling/overload detected:
    maxInflight = max(min, floor(maxInflight / 2))
    apply cooldown before increasing again
~~~

This *additive increase, multiplicative decrease* model illustrates feedback, not production default numbers. You need valid permit-release mechanics when lowering limits while requests are in-flight; you cannot “instantly recall” a request already inside the database. Data must not be lost simply because a controller shrinks its window.

### 16.2. Avoiding Oscillation From Noisy Measurements

Lowering capacity on one random timeout and raising it immediately afterward can make the system oscillate. Use windowed observations, latency percentiles, minimum sample counts, and cooldowns; always validate against **latency SLOs, committed throughput, and resource usage**.

### 16.3. When Tuning Cannot Fix It

If arrival rates exceed sink capacity for hours, adaptive backpressure only pushes backlog to the source. Fix the root cause: optimize DB/indexes/transactions, add capacity, reduce per-event work, apply valid partial aggregation, or partition workloads. Never claim “stabilized” while the broker is about to hit retention limits.

## 17. Observability, Benchmarking, and Measuring Effectiveness

Evaluate backpressure by **capacity and correctness**, not merely because a queue shrank.

| Group | Metric | Question Answered |
|---|---|---|
| Input | `records_offered_per_sec`, `source_rate` | How many records are being generated/offered? |
| Output | `records_committed_per_sec` | How many are durably persisted? |
| Queue | `queue_depth`, `queue_bytes`, `oldest_wait_age` | Is load accumulating? |
| Flow | `demand_outstanding`, `available_permits`, `inflight_requests` | Are too many credits being issued? |
| Block | `producer_blocked_time`, `pause_duration` | Is pressure propagating upstream? |
| Broker | `consumer_lag`, `lag_age`, `retention_headroom` | How is backlog shifting to the broker? |
| Latency | `end_to_end_p50/p95/p99`, `sink_write_p95/p99` | How long do users wait? |
| Resource | `heap_used`, `rss`, `gc_pause`, `state_bytes` | Are buffers/state exceeding budgets? |
| Failure | `429_rate`, `timeout_rate`, `retry_attempts` | Is load causing errors or shrinking timeouts? |
| Data safety | `duplicates`, `quarantined`, `dropped`, `reconciliation_mismatch` | Is any data lost or duplicated? |
| Recovery | `checkpoint_age`, `restore_duration`, `uncommitted_offsets` | Can we recover accurately on crash? |
| Policy | `maxInflight`, `queueCapacity`, `batchMaxBytes`, `policyVersion` | Which configuration ran this test? |

`processed` must distinguish **in-RAM transforms** from **sink commits**. If an event retries three times, attempts increase, yet `logical_events_committed` must increment only once.

### 17.1. Controlled Load Testing

Recommended checks:

1. Use representative workloads: small/large records, key skew, error rates, multiple partitions, p95/p99 payload bytes.
2. Measure baseline with source rate below sink capacity.
3. Step source rate past capacity; verify bounded queues and genuine producer slowdown or authorized backlog offloading.
4. Inject short 5–10 second bursts and compare against multi-minute sustained load.
5. Simulate a 5× slower sink, 429s, timeouts, or closed connections.
6. Verify retries use backoff and stay within `maxInflight`.
7. Restart workers while queues are full and right after sink commits before checkpoints.
8. Reconcile record counts and sums/counts by currency/window.
9. Repeat runs, inspecting medians, p95/p99, and steady capacity.
10. Pick configurations meeting **correctness, SLOs, memory, and recovery**, not just peak throughput.

### 17.2. Illustrative Numerical Check

Suppose a sink caps at 3,000 records/s and the source emits 8,000/s for 30 seconds:

- Unregulated: expected backlog grows by nearly **150,000 records**.
- With only a 15,000-slot buffer, it fills in about **3 seconds** in a simple model.
- If upstream genuinely throttles down to 3,000/s upon hitting the threshold: queues stop growing long term, though latency still needs measurement.
- If the producer does not slow down and the broker only has room for 100,000 more events: the system risks hitting retention/quotas under sustained load.

Illustrative numbers omit retries, burstiness, and throughput jitter. Measure real sink capacity before setting thresholds.

## 18. Common Design Mistakes

**Using unbounded queues and calling it backpressure.** Buffers only postpone OOM.

**Unlimited subscriber requests spawning thousands of async tasks.** Demand no longer bounds real in-flight work.

**Blocking an event loop to wait on a queue.** Drops heartbeats, timers, or request deadlines.

**Confusing `Flow.request` with a committed ACK.** Crashes lose or duplicate data.

**Bounding count without bounding bytes.** A few huge payloads blow RAM/request budgets.

**Raising batch size to cure a slow sink.** Lengthens transactions, p99 latency, and rollbacks.

**Retrying immediately on HTTP 429.** Triggers retry storms and worsens target load.

**Using `CallerRunsPolicy` without checking the calling thread.** Blocking a consumer event loop breaks liveness.

**Pausing Kafka while skipping polls/heartbeats.** Triggers unwanted consumer group rebalances.

**Committing offsets right after RAM enqueue.** Worker crashes lose unwritten sink records.

**Measuring only source records/s.** A fast producer proves nothing about durable writes.

**Leaving retry queues unbounded.** Load can still spike despite bounded primary queues.

**Forgetting stateful joins/windowing.** Queues stay small while state bytes grow endlessly.

**Shedding load without auditing.** The system looks healthy while business data goes missing.

**Having no recovery path when targets fail.** Backpressure is not persistence.

**Enforcing per-node limits while forgetting cluster-wide quotas.** Adding nodes overloads the database.

## 19. Backpressure Test Matrix

| Test | Scenario | Expected Result |
|---|---|---|
| T01 | Producer rate < consumer capacity | Stable queues, committed throughput tracks input |
| T02 | Producer rate > consumer capacity | Feedback/blocking/throttling kicks in, buffers stay bounded |
| T03 | Short burst exceeding capacity | Bounded buffer absorbs within limits |
| T04 | Sustained overload above capacity | Backlog stays in approved storage with retention alerts |
| T05 | Queue full, producer uses `put` | Producer waits, no RAM item loss prior to crash |
| T06 | Queue full, producer uses timed `offer` | Returns false, caller handles record per contract |
| T07 | Subscriber starts with `request(1)` | Publisher never exceeds demand with `onNext` |
| T08 | Slow subscriber | Publisher constrained by demand/buffer |
| T09 | Non-positive request | Subscription errors per Flow contract |
| T10 | Subscriber cancels | No false assumption all events committed |
| T11 | Flow publisher with multiple subscribers | Slow subscriber has separate limit and clear policy |
| T12 | `SubmissionPublisher.submit` on full buffer | Can block, no unbounded queue |
| T13 | `SubmissionPublisher.offer` with drop policy | Tracks dropped counts and reasons if allowed |
| T14 | Executor with unbounded queue | Evaluation/test flags OOM risk |
| T15 | `CallerRunsPolicy` on event loop | Detects blocking and liveness hazard |
| T16 | Hung async sink future | Permits don't leak forever; timeout/recovery exists |
| T17 | Concurrent 429 retries | Backoff/jitter and in-flight limits hold |
| T18 | One poisoned record | Quarantined, not retried endlessly |
| T19 | Source offset committed before sink | Fault injection catches data-loss risk |
| T20 | Sink committed, offset uncommitted | Idempotent replay, zero double counting |
| T21 | Kafka per-partition pause | Keeps heartbeats/liveness; accurate offsets |
| T22 | Partition hot key | Prevents one key from starving system fairness |
| T23 | Stateful join accumulating state | Memory/state bytes bounded or retained per TTL |
| T24 | Watermark/event-time window under backpressure | Does not rewrite `eventTime` to processing time |
| T25 | Batching 1,000 records with large payloads | Max bytes protects memory/requests |
| T26 | 4 nodes × 8 in-flight each | Total sink concurrency/quota accounted for |
| T27 | Sink latency jumps 5× | Concurrency/queues adapt within SLO |
| T28 | Sink recovers from 429 | Controlled ramp-up without wild oscillation |
| T29 | Shutdown with in-flight data | Safe drain/checkpoint or replay |
| T30 | Restart with items in RAM queue | Source replays from checkpoint, zero loss |
| T31 | Duplicate event via retry | Idempotency key prevents double processing |
| T32 | Policy-based telemetry load shedding | Clear drop metrics and coverage |
| T33 | Financial stream under overload | Never silently drops valid payments |
| T34 | Abnormally large record | Oversize handling prevents breaking byte caps |
| T35 | Benchmark raises throughput but worsens p99 | Reject configs violating SLO |
| T36 | Sustained overload nears broker retention | Alerts and capacity/repair plan |

### 19.1. Invariants to Reconcile

For a finite batch where each record is classified into one logical branch:

\[
N_{\mathrm{inputUnique}}
=N_{\mathrm{committed}}
+N_{\mathrm{rejected}}
+N_{\mathrm{pending}},
\]

only when sets are mutually exclusive and count the same unit. If transforms use `flatMap` or one-to-many joins, output counts differ from input counts: reconcile by the transformation contract rather than forcing input=output.

For valid payments in a single currency:

\[
\sum_{\mathrm{sourceUnique}}amount
=\sum_{\mathrm{sinkCommitted}}amount
+\sum_{\mathrm{unresolved}}amount,
\]

assuming no arithmetic transformation alters amounts and classification is exhaustive. For multiple currencies, reconcile **per currency**. Retries must never inflate accepted totals.

## 20. Design Exercise: Load-Regulated DATA_PROCESSING Pipeline

A commerce platform runs:

~~~text
Kafka + CSV batch
     -> parse / normalize
     -> filter / dedup
     -> join with reference data
     -> aggregate by (customerId,currency,window)
     -> write PostgreSQL + object storage
~~~

Assumed conditions:

- Kafka receives up to 8,000 events/s.
- PostgreSQL sink sustainably writes ~3,000 events/s in test setup.
- 4 workers, data skewed by customer.
- Some JSON records carry huge payloads.
- Financial data must never be lost under overload; auxiliary telemetry may use approved sampling.
- Streaming jobs use checkpoints; CSV batches resume via snapshots/manifests.
- Late events and post-connection-error retries occur.

**Requirements:**

1. Diagram data flow and demand/backpressure propagation direction.
2. Compute 10-second unregulated backlog growth rate.
3. Set bounded queues, `maxRecords`, `maxBytes`, `maxInflight` per stage; explain the total budget.
4. Pick where to pause sources or return 429; note non-pausable points.
5. Design semaphores or Flow requests tied to **completed** downstream capacity.
6. Explain how `request(1)` differs from durable ACKs/checkpoints.
7. Specify how Kafka consumers pause/resume while keeping liveness and per-partition offsets.
8. Choose retry/backoff/jitter and idempotency policies for DB timeouts with uncertain commits.
9. Design paths for oversized payloads, malformed schemas, and out-of-window events.
10. Propose hot-key handling and per-tenant/partition fairness.
11. Describe fault injection when sink commits and the worker crashes before checkpointing.
12. Build a dashboard for queue depth, producer blocked time, committed throughput, p95/p99 latency, retries, and consumer lag.
13. Estimate catch-up time once sink capacity rises to 10,000 events/s.
14. Prove no transactions are lost or duplicated when changing batch size or worker concurrency.

**Hint:** start from the sink bottleneck, bound total resources, then propagate slowdown signals back to the source or broker. Never drop valid financial events. Protect checkpoints/idempotency separately from demand; if data must be held long, use durable storage and monitor retention. Reconcile by event identity, currency, and window rather than sink call counts.

### 20.1. Extended Java Exercise

Starting from `FlowBackpressureExample`:

- Replace `Thread.sleep` with a simulated sink having configurable latency and failure rates.
- Measure `submit` blocking time, processed events, and in-flight requests.
- Switch to `request(4)` with semaphore-bounded async processing to compare concurrency.
- On sink errors, persist events to a durable-like test ledger and retry idempotently.
- Add tests for `onError`, `cancel`, timeouts, and shutdown.
- Test `SubmissionPublisher.offer` with a controlled overload policy and measure drops.
- Increase 20 records to 10,000 records and compare heap/throughput with a slow subscriber.
- Ensure crashed workers replay records without sink commits.

## 21. Pre-Production Backpressure Checklist

- [ ] Identified actual stage/sink bottleneck instead of over-optimizing upstream.
- [ ] Demand/credits/queue-capacity signals reach an upstream point capable of slowing down.
- [ ] Did not mistake bounded buffering for unlimited throughput gains.
- [ ] Bounded records, bytes, queues, concurrency, retries, and in-flight work within budget.
- [ ] `Flow.request(n)` tied to appropriate completion milestones, not treated as durable ACK.
- [ ] Executors/event loops cannot block and lose heartbeats or deadlines.
- [ ] Kafka/source pause/resume preserves liveness, offsets, and retention headroom.
- [ ] Source/state/sink/checkpoint have proper crash recovery and idempotency.
- [ ] No silent dropping of financial or critical data.
- [ ] Overload policies exist for non-pausable sources and oversized records.
- [ ] Retries use backoff/jitter, budgets, and ambiguous-commit handling.
- [ ] Keyed state/windows/joins/dedup have contract-aligned bounds/TTLs.
- [ ] Addressed multi-partitioning, fairness, tenant quotas, and hot keys.
- [ ] Dashboards track queue depth, bytes, blocked time, in-flight, p95/p99, GC, committed throughput, and lag.
- [ ] Tested bursts, sustained overload, slow sinks, 429s, crashes, and restarts.
- [ ] Reconciled unique inputs against committed outputs plus pending/quarantine branches.
- [ ] Capacity plan exists if arrival rates exceed sink capacity long term.
- [ ] Policy versions recorded with rollback capability during dynamic tuning.

**Conclusion:** Backpressure is **a load-regulation mechanism driven by actual downstream intake capacity**, not merely enlarging queues or blocking threads arbitrarily. In DATA_PROCESSING, `Flow.Subscription.request(n)`, `SubmissionPublisher`, bounded `BlockingQueue`s, semaphores, Kafka pause/resume, and concurrency control bound load at each stage; yet **preventing data loss and duplication** also requires explicit contracts for source checkpoints, idempotency, state retention, and sink commits. Proper design balances throughput, latency, resources, business correctness, and recovery across batch, streaming, and distributed pipelines.
