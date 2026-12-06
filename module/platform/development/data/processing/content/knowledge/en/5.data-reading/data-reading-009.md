# Controlling Read Rate Based on Downstream Processing Capacity

> **Chapter:** Data Reading  
> **Module:** DATA_PROCESSING — Designing pipelines for normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing alongside state, time windows, load control, failures, and verification.

A data reading pipeline should not default to fetching as fast as possible. If a source reads 1,000 events/second while downstream stages can sustainably complete only 400 events/second, unprocessed data accumulates. Consequences include rising RAM usage, longer latencies, heavier GC pauses, exhausted connections, timeouts, or data loss during crashes.

**Controlling read rate based on downstream capacity** means letting the source read or emit more data *only when* downstream has room to accept it. The central mechanism is called **backpressure**: downstream overload propagates backward to upstream stages to slow down or pause work generation.

This lesson focuses on the reading step, yet throttling works only when considering the entire path: **read → normalize → filter → transform → group/join → aggregate → sink**. A fast reader adds no value if queues at the final stage grow without bound.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish among read rate, processing rate, latency, in-flight item count, and queue capacity.
2. Explain the differences between **backpressure**, **rate limiting**, and **concurrency/in-flight limiting**.
3. Design pull- or push-based readers with bounded queues and explicit wait/pause rules.
4. Write a Java 17 example using `BlockingQueue` and `Semaphore` so the source reads more only when downstream capacity exists.
5. Apply the same principles to files/JDBC, HTTP APIs, message brokers, Stream API, batch, streaming, and distributed systems.
6. Choose full-queue policies, cancellation, error/retry handling, and metrics to tune system capacity.

## 2. Read Rate Must Match Sustainable Throughput

Let:

- **λin:** rate at which data is actually admitted from the source into the pipeline (records/second).
- **μout:** rate at which downstream finishes processing and writes outputs (records/second).
- **B:** number of records waiting in buffers/queues.

Over a short interval without upstream throttling, backlog grows roughly as:

```text
ΔB / Δt ≈ max(0, λin − μout)
```

For example: the source reads 800 records/second while downstream completes only 400 records/second; backlog grows by about 400 records per second. An initially empty queue holding at most 2,000 records fills in roughly 5 seconds if both rates hold steady. This is an idealized illustration; real workloads exhibit bursts, varying record sizes, and fluctuating processing speeds.

Continuing to read regardless of capacity forces one of four outcomes: growing queues, dropping data, pushing load elsewhere, or crashing. If reading **pauses when full**, admission speed naturally matches downstream drain rate. Over sustained workloads, long-term completion throughput is capped by the true bottleneck, not by peak read speed.

A related metric is **in-flight work count**, covering both queued and executing items. In steady state, Little's Law states:

```text
L = λ × W

L: average number of items currently inside the system
λ: average completion throughput (items/second)
W: average time an item spends in the system (seconds)
```

For instance, completing roughly 200 requests/second with an average 0.2-second residence time yields about 40 in-flight requests on average. This is a **steady-state measurement relationship**, not an automatic formula for optimal queue size.

## 3. Distinguishing Three Throttling Mechanisms

| Mechanism | Question answered | Example | Limitation |
| --- | --- | --- | --- |
| **Backpressure** | Can downstream still accept new work? | When all 8 slots are busy, the reader waits until a worker finishes and returns a slot | Requires backward signaling to the work producer |
| **Rate limiting** | How many reads/emissions are allowed per time unit? | Call API at most 100 requests/second per quota | A fixed rate can still exceed capacity when downstream slows |
| **Concurrency limiting** | How many concurrent tasks are active at most? | At most 10 in-flight requests awaiting responses; later requests wait | Does not cap requests/second directly |

All three can combine. For instance, an HTTP API reader may respect a 100 requests/second source quota, cap in-flight network calls at 10, and admit records downstream only when the processing queue has space.

**Common pitfall:** sleeping a fixed 100 ms after every read only enforces roughly 10 reads/second. It has no idea whether downstream is idle or jammed. When payloads grow larger or joins/aggregations slow down, fixed rate limits do not create true backpressure.

## 4. Shape of a Backpressure-Aware Pipeline

```mermaid
flowchart LR
    S["Source: file, DB, API, broker"] -->|"Read only with slot"| R["Reader"]
    R -->|"Enqueue data"| Q["Bounded queue"]
    Q --> W["Normalize / Filter / Join / Aggregate"]
    W --> O["Sink"]
    W -->|"Complete, release slot"| P["In-flight budget"]
    P -->|"Permit reading new record"| R
```

When downstream slows down, in-flight slots deplete. The reader must wait, thereby slowing source fetching. Depending on the source, "waiting" means pausing `readLine`, holding off the next API page request, stopping cursor fetches, pausing broker consumption, or withholding publisher demand.

In practice, distinguish two memory regions:

1. **Fetched from source but incomplete**: data sitting in queues, workers, requests, or decode buffers.
2. **Not yet fetched from source**: data still residing in files/DBs/brokers/services, retained according to source mechanisms.

To bound memory accurately, account for region 1—including library-internal buffers. A 100-item bounded queue **is insufficient** if an underlying client library prefetches 100,000 items into its own internal buffer before pushing to the queue.

### Pull, push, and demand signals

| Delivery style | Where pace is typically controlled | How backward signaling works |
| --- | --- | --- |
| **Pull**: consumer requests next item | Consumer or reader drives the loop | Call `next()`/`read()`/`fetch()` only when capacity remains |
| **Push with backpressure** | Publisher/subscription | Consumer requests an explicit count (`request(n)`, credits) |
| **Push without source pause** | Local receiver | Bounded queues + overflow policy; zero-loss requires broker retention or proper flow control |

In Java, `java.util.concurrent.Flow` models subscriptions with demand: subscribers call `Subscription.request(n)` to request up to `n` items (per publisher contract). Calling `request(Long.MAX_VALUE)` effectively signals unbounded demand; if downstream lacks matching capacity, source throttling fails.

## 5. Java 17 Example: Reading Only When Processing Slots Remain

The self-contained example below simulates a reader fetching 30 records and a slow worker. A `Semaphore` enforces a budget of at most **5 incomplete records**; `ArrayBlockingQueue` holds at most 5 queued records. The reader must call `acquire()` **before reading** the next record; the worker calls `release()` only after processing completes.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

public final class BackpressureReadDemo {
    record Row(int id, String payload) {}

    private static final int MAX_IN_FLIGHT = 5;
    private static final Row END = new Row(-1, "__END__");

    static Row readNext(int id) {
        // Real code might call cursor.next(), file read, or next page fetch.
        return new Row(id, "record-" + id);
    }

    static void process(Row row) throws InterruptedException {
        // Represents normalize, join, aggregate, or sink write.
        Thread.sleep(150);
        System.out.println("Processed " + row.id());
    }

    public static void main(String[] args) throws Exception {
        BlockingQueue<Row> queue = new ArrayBlockingQueue<>(MAX_IN_FLIGHT);
        Semaphore slots = new Semaphore(MAX_IN_FLIGHT);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<?> reader = pool.submit(() -> {
                try {
                    for (int id = 1; id <= 30; id++) {
                        slots.acquire(); // Wait for downstream to free a slot.
                        boolean enqueued = false;
                        try {
                            Row row = readNext(id);
                            queue.put(row); // Also blocks if queue is full.
                            enqueued = true;
                        } finally {
                            // Never leak a slot if reading or enqueuing fails.
                            if (!enqueued) slots.release();
                        }
                    }
                    queue.put(END); // Single sentinel for one worker.
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException("Reader interrupted", e);
                }
            });

            Future<?> worker = pool.submit(() -> {
                try {
                    while (true) {
                        Row row = queue.take();
                        if (row == END) break;
                        try {
                            process(row);
                        } finally {
                            slots.release(); // Release only after finishing work.
                        }
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException("Worker interrupted", e);
                }
            });

            reader.get(20, TimeUnit.SECONDS);
            worker.get(20, TimeUnit.SECONDS);
        } finally {
            pool.shutdownNow(); // Interrupt if a task fails or times out.
        }
    }
}
```

**Execution trace:**

1. The reader acquires 5 slots and produces at most 5 incomplete records.
2. When no slots remain, the reader blocks on `slots.acquire()`; `readNext` is not called again yet.
3. The worker pulls a record, finishes processing, and releases a slot. The reader resumes to fetch exactly as much work as was freed.
4. Memory never grows unboundedly; read speed automatically matches processing speed and `MAX_IN_FLIGHT`.

This snippet focuses on the **happy path** of a single producer and single consumer. `END` is a demo-specific completion sentinel, not suitable for every architecture. Real implementations need cancellation handling, worker-to-reader error propagation, graceful shutdown, retries, offset/transaction coordination, and source shutdown on consumer death; the 20-second wait merely keeps the demo from hanging indefinitely.

**Why use both a semaphore and a queue?** With `queue.put()` alone, the reader already constructs one extra record before blocking on a full queue. Placing `slots.acquire()` before `readNext()` and releasing after `process()` bounds both queued **and** actively executing items. For real sources, underlying reader functions and client libraries must also avoid uncontrolled prefetching.

## 6. What Should Happen When the Queue Is Full?

| Strategy | When appropriate | Risks to control |
| --- | --- | --- |
| **Block/wait** (`put`, `acquire`) | Files, cursors, sources that tolerate waiting or re-reading | Requires cancellation, timeouts, and deadlock prevention |
| **Pause/resume source** | Message brokers, subscriptions, flow-controlled sources | Must still satisfy heartbeats, leases, or poll intervals per contract |
| **Reject with clear error** | HTTP ingress capable of asking callers to retry | Return contract-compliant codes with proper retry/backoff |
| **Drop/sample data** | Telemetry, previews, lossy metrics | Never use for orders, payments, or mandatory events |
| **Buffer durably** | Sources that cannot pause yet data must not be lost | Requires storage caps, disk monitoring, replay, and disk-full policy |
| **Scale workers/partitions** | Downstream is parallelizable and bottlenecks can scale | DB/sink limits, quotas, ordering, and key skew may still bottleneck |

No single policy fits every system. Financial data prioritizes zero loss and controlled reprocessing. Real-time chart telemetry may permit dropping samples, provided that policy is explicitly documented.

`BlockingQueue.offer(item, timeout, unit)` helps when indefinite blocking is unacceptable. If `offer` returns `false`, the application must decide to **retain, retry, fail, or reject**—never ignore `false` and report success.

## 7. Throttling Reads Across Common Sources

### 7.1. Files and batch data

For large files, simply **read line by line or chunk by chunk** and pass downstream with bounds. Avoid `Files.readAllLines` on huge files when sequential processing suffices.

```java
try (var lines = java.nio.file.Files.lines(path)) {
    lines.map(String::strip)
         .filter(s -> !s.isEmpty())
         .forEach(this::processSynchronously);
}
```

`Files.lines` reads lazily on demand from the Stream, while synchronous `forEach` prevents advancing to the next line until `processSynchronously` returns. Always close the Stream with `try-with-resources` to release file handles. The snippet assumes `path` and `processSynchronously` exist in the enclosing scope.

If reading and processing run on separate threads, introduce a bounded queue or in-flight budget as in the earlier example. In batch jobs, chunks can be numbered and checkpointed once the full chunk completes; avoid marking progress merely upon loading into RAM.

### 7.2. JDBC and paginated reads

For databases, cap rows per round-trip using pagination or cursors/fetch sizes, and **do not fetch the next page** until downstream has room. Typical sequence:

```text
Acquire budget for up to N rows
  -> fetch page/cursor batch
  -> transform and write to sink
  -> confirm write success
  -> release budget
  -> fetch next batch
```

`Statement.setFetchSize(...)` is only a driver hint; actual behavior varies by JDBC driver, cursor mode, transaction settings, and database engine. Measure actual RAM, network traffic, and fetch patterns instead of assuming fetch size guarantees streaming. For actively mutating tables, offset pagination risks gaps and duplicates; consider stable sort keys, keyset pagination, or appropriate snapshots/transactions.

### 7.3. Reading HTTP APIs

For HTTP APIs, typically enforce all of the following together:

- **Requests/second cap** matching provider quotas.
- **In-flight request cap** via semaphores or bounded worker pools.
- **Unprocessed-page cap**; request the next page only while pipeline slots remain.
- **Retries with backoff and jitter** on transient errors; honor `Retry-After` headers when supplied.

Upon HTTP 429, immediate retries worsen congestion. When downstream is already backed up, raising request timeouts or opening more connections never clears the bottleneck. Avoid spawning unbounded threads per returned page.

### 7.4. Message brokers and streaming

In streaming, brokers retain unconsumed messages, letting consumers slow down. With Kafka-like systems, cap records per `poll`, actively `pause` overloaded partitions, and `resume` once budget returns. However, **pausing does not halt all consumer obligations**: heartbeats, poll/lease timeouts, and rebalance rules must still be honored per client library.

Crucially, **an offset read is not an offset completed**. Commit or acknowledge records only when meeting the system's processing guarantee; committing before sink completion risks data loss on crashes. Retrying after errors requires handling duplicates and idempotent sinks. Distinguish *at-most-once*, *at-least-once*, and end-to-end exactly-once semantics where supported by framework and sink.

In **event-time** pipelines, a slow reader raises end-to-end lag without changing event timestamps. Windows, watermarks, late arrivals, and result-update policies must still be designed explicitly. In distributed runs, monitor lag per partition/key because skew can overload a single partition while system averages look low.

## 8. Java Stream API: When Does Backpressure Exist vs. Not?

The Java Stream API describes a chain of data operations; a sequential Stream with a synchronous terminal operation typically pulls elements one by one as downstream demands. However, **the Stream API provides no demand protocol for asynchronous push systems**.

```java
List<Result> results = input.stream()
    .map(this::normalize)
    .filter(this::isValid)
    .map(this::transform)
    .toList();
```

This works when `input` fits in memory and outputs can reside in a `List`. If `input` has millions of records, `toList()` still buffers all results in RAM; intermediate Stream laziness **does not** bound terminal-operation memory.

For large inputs with an appropriate sink, consider:

```java
try (var lines = java.nio.file.Files.lines(path)) {
    lines.map(this::parse)
         .map(this::normalize)
         .filter(this::isValid)
         .forEach(this::writeToSinkSynchronously);
}
```

This assumes `parse`, `normalize`, `isValid`, and `writeToSinkSynchronously` are synchronous methods without internal accumulation. If the sink writes asynchronously and `writeToSinkSynchronously` merely enqueues unboundedly, even a synchronous-looking loop builds infinite backlogs.

**Beware `parallelStream()`:** it parallelizes CPU work under Stream rules, not I/O concurrency, API request rates, or in-flight records. Never use `parallelStream().forEach` to push work into an unbounded executor or queue. For external sources and slow sinks, use a bounded worker pool and bounded queue, or a reactive library with explicit demand and lifecycle support.

## 9. Designing Demand in Java Flow or Reactive Pipelines

With `Flow.Publisher` / `Flow.Subscriber` or backpressure-aware reactive libraries, subscribers request data matching their processing capacity:

```text
Subscriber subscribes:
    request(1)

On item received:
    process (or wait for async processing to finish)
    confirm associated state, if any
    request(1) next

On error:
    cancel subscription or transition error state per contract
```

Requesting one by one makes in-flight bounds easy to reason about. Production pipelines often request in batches to reduce overhead and boost throughput, e.g., replenishing demand once processed items drop buffer occupancy below a low-water mark.

Key points to watch:

- `request(n)` expresses requested item count under the publisher contract—it does **not** automatically guarantee items were persisted or succeeded.
- When `onNext` dispatches work to an async executor, submitting the task is not completion; base new demand on **completed** tasks or remaining in-flight budget.
- Cancel subscriptions when unable to proceed and ensure processors clean up resources.
- Buffering/prefetch operators may hold more items than locally requested demand; inspect buffering across the entire pipeline.

## 10. Sizing Capacity and Buffers

No single queue size fits every system. Base sizing on workload, RAM budget, acceptable latency, and downstream variance.

### 10.1. Processing worker count

If each worker processes **sequentially** at 50 records/second on average and work splits evenly, 4 workers yield an ideal ~200 records/second. If the DB/sink caps at 120 records/second, raising workers to 8 will not achieve 400 records/second; instead it increases contention and timeouts.

Measure actual completion throughput at **successful sink outputs**, never counting items merely entering a queue.

### 10.2. Queue size

A sufficiently large queue absorbs short bursts, yet cannot fix sustained throughput deficits. If a source outpaces downstream by 300 records/second for 2 seconds, backlog grows by ~600 records; a 600-slot queue absorbs that burst **given enough RAM and zero initial backlog**. If overload persists indefinitely, every bounded queue eventually fills.

Because record sizes vary, capping **element count** does not always cap memory. With huge payloads, budget by bytes or split by record size.

### 10.3. Latency

Event latency equals queue wait time + processing time + downstream/sink completion time. Oversized queues mask congestion briefly while inflating wait times. When strict latency SLOs apply, prefer early backpressure feedback over blindly increasing `queueCapacity`.

## 11. Observability to Guide Read Throttling

Minimum metrics to monitor:

| Metric | Meaning | Signs to investigate |
| --- | --- | --- |
| Source read rate (records/s, bytes/s) | Data admitted into pipeline | Rising while completion rate stays flat |
| Successful completion rate | True downstream capacity | Sustained drop despite high input |
| Queue depth and capacity usage | Where backlog sits | Constantly near full |
| In-flight count, busy workers, slot wait time | Whether downstream backpressure propagates | Reader waits long on slots; workers 100% busy |
| End-to-end latency (p50, p95, p99) | Time from ingest to completion | Tail latency spiking |
| Source lag, event-time lag | Distance behind source head | Lag climbs even when local queues stay bounded |
| Errors, retries, 429s, timeouts, rejects | Real load exceeding source/sink contracts | Retries amplifying load in feedback loops |
| Heap, GC pauses, payload size | Memory cost | Rising GC or OOM despite low queue counts |

**Reading charts properly:** near-zero queue depth does not always mean a healthy pipeline; the reader could be erroring or receiving no data. Conversely, a constantly full queue indicates either a downstream bottleneck **or** misconfigured input throttling. Always examine throughput, latency, lag, and error counts together.

For auto-scaling or adaptive throttling, worker counts or in-flight budgets can adjust from metrics. Set upper/lower bounds, observation windows, and cooldown intervals to avoid thrashing as load shifts.

## 12. Error Handling and Output Guarantees Under Backpressure

Backpressure solves **rate**, not **correctness**. A complete design distinguishes at least four states:

```text
Unread -> Read -> Processing -> Completed at sink
                     \-> Error -> Retry / Dead-letter / Halt source
```

Decisions that must be documented in the contract:

1. **On worker error:** how the reader stops fetching, how held slots release, and from where pending data resumes.
2. **On pipeline cancellation:** wake blocked `put`/`acquire` calls via interrupt/cancel or closing hooks; never leave threads stranded forever.
3. **On retry:** do retries consume from the same in-flight budget, with bounded attempts and backoff? Infinite retries must never create infinite backlogs.
4. **On sink writes:** confirm completion or commit offsets only when business write criteria pass. Use idempotency keys or transactions when reprocessing can occur.
5. **Across multiple workers:** clarify whether ordering is needed per key, per partition, or globally; never assume parallel workers preserve completion order.
6. **On restart:** checkpoints must pinpoint which records need replay and which are already confirmed.

In distributed setups, pausing one node shifts pressure back to the broker or upstream node. Confirm that upstream tier **also has bounded retention and policies**; pushing backlog upstream without bounds does not make the overall system stable.

## 13. Design Scenario: Reading Transactions, Joining, and Windowed Aggregation

Consider reading transactions from a message broker, normalizing `customerId`, joining with customer data, aggregating sales over 5-minute windows, and writing results to a DB.

Suppose the source can emit 1,200 events/second, while DB joins and sink writes complete only ~500 events/second at peak load. A sound design includes:

```mermaid
flowchart TB
    B["Broker holds unconsumed events"] --> R["Per-partition reader"]
    R -->|"With demand / slot"| Q["Bounded queue"]
    Q --> N["Normalize, filter"]
    N --> J["Join + Window Aggregate"]
    J --> DB["DB sink"]
    DB -->|"Confirm completion"| ACK["Commit/checkpoint per contract"]
    J -->|"Release slot on finish"| R
    Q -.->|"Near full: pause partition"| B
    Q -.->|"Below threshold: resume"| R
```

Scenarios to evaluate:

- **Steady load:** reader matches worker pace, queue fluctuates low-to-mid range, lag stays flat.
- **30-second DB slowdown:** queue and in-flight budget saturate, reader slows/pauses, remaining events stay safely retained on the broker per retention policy.
- **DB recovers:** reader resumes in a controlled manner; avoid waking all workers simultaneously and re-jamming the DB.
- **One hot partition:** inspect lag per partition/key rather than averages alone; preserve per-key ordering if required.
- **Worker dies before commit:** uncommitted records may replay; aggregation/sink must avoid doubling results via idempotent updates.

No single pause/resume threshold fits every system. Start with queue capacity sized to RAM budget and SLOs, set the pause threshold above the resume threshold (hysteresis), and tune against real load tests.

## 14. Practice Exercises

**Exercise 1 — Bounded reading:** modify `BackpressureReadDemo` to run 3 workers while maintaining a total `MAX_IN_FLIGHT` of 12. Ensure clean termination signals for all 3 workers and verify each record processes exactly once on a healthy run. Test simulated processing times of 50 ms, 200 ms, and 1 second, observing reader wait behavior.

**Exercise 2 — Scaled load:** an API permits up to 100 requests/second. Each response returns 20 records; downstream handles only 1,000 records/second. Design both the requests/second limiter **and** a mechanism preventing returned pages from filling RAM. Explain why a 100 req/s rate limit alone is insufficient.

**Exercise 3 — Reliability:** for a Kafka-style consumer, trace `poll → enqueue → process → sink → commit` and detail behavior when a worker fails at each stage. Explain why marking an offset committed upon enqueuing is unsafe, and show how to prevent duplicates at the sink.

**Exercise 4 — Measurement:** instrument queue depth, in-flight count, read rate, completion rate, p95 latency, retry count, and source lag. Deliberately stall the sink for 10 seconds and answer: did any buffer grow unboundedly, did the reader stop fetching, and did throughput recover afterward?

### Self-assessment criteria

- Every inter-stage buffer has a capacity bound or explicit overflow policy.
- Readers never pull data beyond the defined in-flight budget.
- Read rates adapt to downstream capacity while respecting source quotas.
- Pause, cancel, retry, commit/checkpoint, and duplicate policies are accurately specified.
- Metrics distinguish low source traffic, downstream congestion, and pipeline errors.
- No false claims that `Stream.toList`, `parallelStream`, or a bounded queue **automatically** guarantees end-to-end backpressure.

## Conclusion

In `DATA_PROCESSING`, controlling read rate is part of the **inter-stage contract**. Fast reading helps only when downstream stages keep pace and sinks durably commit. Establish bounded queues and in-flight budgets, propagate demand upstream, pick overflow policies matching data criticality, and verify with throughput, latency, lag, and error metrics. Across batch, streaming, and distributed pipelines, the rule holds: **the source only produces work at the rate the entire processing pipeline can genuinely absorb**.
