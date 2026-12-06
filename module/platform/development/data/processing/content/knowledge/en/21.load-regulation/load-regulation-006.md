# Sizing Buffers by Memory and Latency

A DATA_PROCESSING pipeline reads records from a source, normalizes item codes, filters bad records, looks up product details, joins, groups, and writes aggregates to a database. When reading outpaces downstream processing, data begins queuing. A **buffer** can absorb short load bursts, batch records for more efficient writes, and decouple stage pacing. However, an overly large buffer inflates RAM usage and wait times; an overly small buffer can starve CPU or the sink, trigger excessive flushes, and trip backpressure constantly.

Therefore, **sizing a buffer** is not as simple as writing `ArrayBlockingQueue(10000)`. You must simultaneously answer: how many **actual bytes** the buffer holds, how many records are **waiting and in-flight**, how long a record takes to traverse the queue, what the sink's capacity is, and when the buffer fills, **what the system must do to avoid losing data**.

This lesson belongs to the **Load Regulation** chapter in **DATA_PROCESSING**. It connects Java Collections and the Stream API with designing normalization, filtering, transformation, grouping, join, and aggregation pipelines; and compares batch, streaming, distributed processing, state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **buffers**, **queues**, **batches**, **in-flight requests**, **state**, and **durable backlogs**.
2. Determine buffer memory limits from payload bytes, object overhead, in-flight data, JVM heap, native memory, and safety headroom.
3. Estimate allowed queued elements from **latency budgets**, downstream capacity, and Little's Law while stating applicability conditions.
4. Compute short-burst absorption and explain why buffers cannot solve sustained `arrivalRate > serviceRate`.
5. Choose batch flush thresholds by **record count**, **byte size**, and **max wait time**.
6. Write Java 17 using `ArrayBlockingQueue` with `Semaphore`s to bound both **task count** and **unfinished payload bytes**.
7. Design backpressure, timeouts, retries, and rejection/retention strategies when buffers fill.
8. Evaluate batch, streaming, and distributed systems via throughput, p95/p99 latency, queue depth, memory usage, checkpoints, errors, and data reconciliation.

## 2. Where Do Buffers Live in a Pipeline?

A pipeline typically holds data in **multiple places**, not just one Java queue.

```mermaid
flowchart LR
    A[File / message broker / API] --> B[Input buffer]
    B --> C[Parse, normalize, filter]
    C --> D[Queue awaiting join / enrichment]
    D --> E[Join and aggregate state]
    E --> F[Batch buffer]
    F --> G[In-flight request]
    G --> H[Database / sink]
    I[Backpressure / capacity limits] -.-> B
    I -.-> D
    I -.-> F
    I -.-> G
```

| Component | Why It Exists | Risk If Unbounded |
|---|---|---|
| **Input buffer** | Decouples source read speed from processing speed | Producer emits more records than downstream pace |
| **Inter-stage queue** | Allows parsing and joining at different speeds | Records, Futures, or closures pile up in RAM |
| **Batch buffer** | Groups multiple records into one write | First record in batch waits too long at low traffic |
| **In-flight requests** | Holds requests awaiting sink responses | Pools/connections/memory exhaust when latency climbs |
| **Keyed state** | Holds dedup, join, window, aggregate info | Grows with key/window count or stalled watermarks |
| **Durable backlog** | Retains unprocessed data during job pause/slowdown | Exhausts disk quota, retention, or replay time |

**Buffers differ from state.** A `HashMap<customerId, Sum>` storing session-wide aggregates should not be treated like a queue whose oldest entries can be evicted when full. Evicting aggregate state corrupts results; dropping a queued record can **lose unprocessed data**. Both consume RAM, yet have different lifecycle contracts.

### Units Must Be Explicit

Saying “buffer size = 1000” could mean:

- 1,000 queued **records**;
- 1,000 **bytes** or 1,000 KiB of encoded data;
- 1,000 **in-flight requests**, not necessarily sitting in a queue;
- 1,000 **batches**, each holding many records;
- 1,000 **state keys**, each holding a long list.

All five are different. In design docs and metrics, state `queue_capacity_records`, `queue_payload_bytes`, `batch_max_bytes`, `outstanding_requests`, or `state_bytes` explicitly.

## 3. Why Larger Buffers Do Not Mean Higher Throughput

Suppose the source emits `λ = 5,000` records/second while the sink commits at most `μ = 4,000` records/second.

```text
Approximate backlog growth rate:
  λ - μ = 1,000 records/second

After 60 seconds:
  roughly 60,000 records not yet processed by sink

After 10 minutes:
  roughly 600,000 records not yet processed by sink
```

A 60,000-record RAM buffer only absorbs that mismatch for **about one minute** under steady rates. Growing it to 600,000 records postpones when it fills without raising sink capacity.

**Load regulation** manages rates and capacity rather than endlessly delaying failure. You need backpressure, higher downstream capacity, less work per record, more efficient batch writes, or offloading backlog to durable storage with appropriate quotas/retention.

### Pipelines Fail Before Queues Fill

Even before heap runs out, deep queues inflate **end-to-end latency from ingest to output visibility**. With a 200 ms result SLA, a buffer holding several seconds of work fails requirements despite tens of GiB of free RAM.

Good design enforces **two independent ceilings**:

1. **Byte/RAM ceiling:** prevents JVM OOM during bursts or large payloads.
2. **Latency ceiling:** prevents valid records from queuing behind thousands of items when near-real-time output is required.

Then also account for **target resource** limits, partition counts, and traffic variance.

## 4. Measure Data Before Calculating Capacity

Never size a record solely from its JSON wire length. Once parsed, a Java record includes objects, `String`s, arrays, lists, map keys, metadata, and lookup references.

| Measurement Needed | Used For |
|---|---|
| `record_bytes_p50/p95/p99/max` | Knowing size distribution, not just average |
| `queue_payload_bytes` | Tracking waiting bytes |
| `inflight_payload_bytes` | Including records dequeued yet still unfinished |
| `object_overhead` / bytes allocated per record | Estimating real heap and GC pressure |
| `input_rate` and `sink_rate` over short windows | Spotting bursts and supply–demand gaps |
| `queue_wait_p50/p95/p99` | Seeing how much latency budget queues burn before processing |
| `sink_service_time_p95/p99` | Understanding when the sink drives backlog growth |
| `gc_pause`, `heap_used`, `process_rss` | Avoiding confusing heap with total process RAM |
| `retry_count`, `timeout_count` | Detecting whether buffers mask downstream failures |

Measure size in **the exact representation stored in the buffer**. If a queue holds `byte[]`, measure array bytes plus overhead; if it holds `Sale` objects with string fields, profile heap or estimate object layout. A queue holding references to larger objects keeps them from GC even if the queue itself only holds tiny references.

### Average and p99 Are Not Hard Ceilings

Example distribution:

```text
90% records: ~1 KiB
 9% records: ~8 KiB
 1% records: 32 KiB up to several MiB
```

Multiplying `bufferCapacity × averageBytes` severely underestimates memory during a burst of large records. Even `p99` **is no absolute guarantee** since records beyond p99 exist. If a strict RAM cap is needed, enforce a **retained-byte limit**, per-record size limits, or spilling/chunking for oversized records.

## 5. Calculating a Memory Budget for Buffers

Assume the process has finite RAM and heap. Never give all memory to queues: pipelines also need code/JIT, thread stacks, GC, join/dedup/window state, network client buffers, results awaiting commit, checkpoints, and libraries.

Notation:

- `M_limit`: real memory limit for the process.
- `M_base`: baseline memory with zero backlog.
- `M_state`: business state and reference data.
- `M_active`: executing batches, outbound requests, serialization, checkpoints.
- `M_headroom`: reserve for GC, payload spikes, and load swings.
- `M_buffer`: **remaining** budget for queues/buffers.

```text
M_buffer <= M_limit
            - M_base
            - M_state
            - M_active
            - M_headroom
```

With Java, separately check **heap limits**, native memory, and RSS; never assume `-Xmx` equals the container memory limit. Each memory region has distinct limits and measurement tools; the subtraction above is a **budgeting template** that must be applied per memory space to avoid adding apples and oranges.

### Example

| Item | Illustrative Budget |
|---|---:|
| Heap/object memory pool under consideration | 512 MiB |
| Baseline runtime, schemas, reference cache | 110 MiB |
| Dedup/aggregate/window state | 140 MiB |
| In-flight batches, requests, serialization | 70 MiB |
| Variance and GC headroom | 64 MiB |
| **Remaining queue budget** | **128 MiB** |

If each record averages 6 KiB in the queue:

```text
N_avg ≈ floor(128 MiB / 6 KiB)
      ≈ 21,845 records
```

That is merely **division by the average**. If traffic shifts to all 24 KiB records:

```text
N_24KiB ≈ floor(128 MiB / 24 KiB)
         ≈ 5,461 records
```

When payloads vary widely, a **byte-bounded design** is far more reliable than counting records alone. You can also enforce **both a byte ceiling and a record ceiling** to prevent millions of tiny objects from inflating metadata overhead.

### Multi-Tier Buffers Must Never Double-Count or Omit

```text
TotalBufferedMemory =
    inputQueueBytes
  + enrichmentQueueBytes
  + batchBufferBytes
  + inFlightPayloadBytes
  + serializationCopies
  + overhead
```

An object can pass through several stages. If each stage copies it, count **all concurrent copies**. If only references pass through, avoid counting the same object twice while still accounting for metadata, queue nodes, and API client buffers.

## 6. Sizing by Latency

For a steady-state system, **Little's Law** gives:

```text
L = λ × W
```

where:

- `L`: average work items **inside the measured boundary**.
- `λ`: steady completion/throughput rate across the boundary (records/second).
- `W`: average residence time of a record inside that boundary (seconds).

Measuring only the **pre-sink queue**:

```text
L_queue = λ_effective × W_queue
```

**Separate queue wait from service time.** A record may wait 80 ms in the queue and take 40 ms to process and commit — 120 ms total, excluding earlier stages. You cannot allocate all 120 ms to the queue budget.

### Example: From SLA to Item Count

Suppose:

```text
End-to-end SLA:       200 ms
Other stages:          70 ms
Sink + commit:         50 ms
Queue budget:          80 ms
Steady sink drain:  2,000 records/second
```

Approximating by throughput, `2,000 × 0.080 = 160` records represent **80 ms of sink work**. Thus, start **testing** a queue near 160 records or fewer, rather than picking 21,845 records simply because RAM permits it.

**Never promise “a 160-element queue guarantees p99 wait ≤ 80 ms”.** That estimate uses average drain speed and ignores service-time variance, priorities, sink worker count, batch flushes, GC, pauses, and retries. Confirm p95/p99 only by load testing with realistic workloads and scheduling.

### Wait Latency When the Queue Nears Full

With `N` records ahead of a new record and sustainable downstream rate `μ`:

```text
W_queue_rough ≈ N / μ
```

With `N = 400` and `μ = 2,000/s`, rough wait is ~`0.2 s`, excluding processing the record itself, batching, or other stages. If `μ` drops during DB contention, real waits get much longer. This formula helps **form load-test hypotheses**, not mathematical per-request guarantees.

### Tail Latency and Head-of-Line Blocking

A FIFO queue can stall behind one unusually slow task or retrying batch. Subsequent records wait even though most finish quickly. Consider:

- Separate queues for short vs. long tasks if business semantics allow;
- Timeouts on sink calls, retries, and in-flight work;
- Partitioning by key or tenant so one hot key doesn't block all keys;
- Bounding batches by both bytes and record count;
- Measuring `p99_queue_wait`, not just `average_queue_wait`.

If strict per-key ordering is required, never break ordering just to lower latency by sending concurrent mutations without revisions/sequences.

## 7. How Long Can a Buffer Absorb a Burst?

When source speed briefly exceeds downstream speed:

```text
BacklogGrowthRate = max(0, λ_in - μ_out)

T_fill ≈ AvailableBufferRecords / (λ_in - μ_out)
  when λ_in > μ_out
```

Suppose:

```text
λ_in = 2,600 records/s
μ_out = 2,000 records/s
Buffer has 160 free slots

T_fill ≈ 160 / 600 ≈ 0.267 s
```

A 160-record buffer absorbs only **~267 ms of mismatch** under constant rates. If bursts last 10 seconds, **throttle the source**, speed up downstream, or offload backlog to appropriate storage; a small queue cannot solve both alone.

When the sink stops completely, `μ_out = 0`. At 1,000 records/s with 160 free slots:

```text
T_fill ≈ 160 / 1,000 = 0.16 s
```

This shows **buffers are shock absorbers**, not unbounded guaranteed storage. Each formula assumes no read-pausing or burst shaping; in practice, backpressure alters `λ_in` as queues fill.

### Bursts Measured in Bytes

When payload sizes vary, evaluate byte rates:

```text
ByteBacklogGrowth = inputBytesPerSecond - outputBytesPerSecond

T_fill_bytes ≈ availableByteBudget / positiveByteBacklogGrowth
```

Do not size by records/s if a wave of traffic carries images/videos or oversized JSONs many times larger than normal. For unusually large payloads, use chunking/streaming serialization, enforce input size limits, or offload to durable storage.

## 8. Pick Both Batch Size and Flush Deadline

In pipelines, **queue capacity** and **batch size** are distinct parameters:

- Queue capacity decides how much work can **wait**.
- Batch size decides how many records/bytes one sink call writes.
- Flush timeout decides how long the first record in a batch waits before flushing even if the batch is not full.

| Batch Size | Pros | Risks |
|---|---|---|
| Very small | Low gather delay, easy partial retries | Many calls/transactions, high overhead |
| Moderate | Amortizes sink overhead | Requires measuring throughput and latency |
| Very large | Fewer calls, sometimes efficient sequential writes | High batch-head latency, memory bursts, long transactions |
| Flush only when full | Simple | May **never flush** during low traffic |
| Flush by count/bytes/time | Balances throughput and latency | Requires careful timers, shutdown, and retries |

### 8.1. Three Common Flush Triggers

A microbatch should flush whenever **any** condition is met:

```text
batch.records >= maxBatchRecords
OR batch.bytes >= maxBatchBytes
OR elapsedSinceFirstRecord >= maxBatchWait
```

Example:

```text
maxBatchRecords = 500
maxBatchBytes   = 2 MiB
maxBatchWait    = 40 ms
```

At low rates, flushing 40 ms after the **first record in the batch** prevents waiting forever for 500 records. With large records, stop gathering at the byte threshold even before reaching max count. If the sink enforces a max request size, never form batches exceeding it.

### 8.2. Estimating Batch Gather Time

At steady source rate `λ` records/second and target batch `b` records, the first record waits roughly:

```text
T_fill_batch ≈ (b - 1) / λ
```

With `b = 100` and `λ = 50/s`, filling takes ~`99/50 = 1.98 s` without a flush timeout — breaking a 200 ms SLA. Adding `maxBatchWait = 40 ms` flushes smaller batches during sparse traffic.

This approximates steady arrivals. Under bursts, fill time differs widely; **flush timers must use a monotonic clock** so wall-clock adjustments don't skew deadlines.

### 8.3. Count Bytes of Batches Currently Processing

If a consumer takes 500 records from the queue and holds them in a batch while calling the sink, memory is not freed merely because `queue.size()` dropped. A good metric tracks:

```text
outstandingBytes =
    queuedBytes
  + batchBytes
  + inFlightRequestBytes
  + serializationCopies
```

Thus, **release the byte budget only after downstream finishes or payloads are actually freed**, not right after `take()` from the queue. If downstream fails, retry/recover instead of treating data as handled.

## 9. Java 17: Bounding Both Record Count and Byte Size

The example below uses one producer and one consumer in a single JVM:

1. The producer reads a simulated source list containing IDs, payload byte sizes, and cents; **it does not allocate `byte[]`** until acquiring budget.
2. The first `Semaphore` bounds **unfinished records**; the second bounds total payload bytes across those records.
3. `ArrayBlockingQueue` holds queued events; the consumer batches up to three events or flushes 50 ms after the first event.
4. Only after simulated batch processing succeeds does the consumer release permits so the producer can admit more.
5. A sentinel marks end-of-input. Admitted data finishes processing before the consumer exits.

The illustrative budget is **4 unfinished records and 4 KiB of payload**. Bytes here measure `byte[]` length only, excluding object overhead or serialization copies; production requires headroom and real cost profiling.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class BoundedBufferDemo {
    private static final int MAX_OUTSTANDING = 4;
    private static final int MAX_PAYLOAD_BYTES = 4096;
    private static final int MAX_BATCH_RECORDS = 3;
    private static final long MAX_BATCH_WAIT_MS = 50;

    record SourceRow(String id, int payloadBytes, long cents) {}
    record Event(String id, byte[] payload, long cents) {}
    record Report(long records, long totalCents, int batchCount) {}

    // Unique sentinel; compare by identity, not by id.
    private static final Event END =
            new Event("__END__", new byte[0], 0L);

    static final class Budget {
        private final Semaphore slots =
                new Semaphore(MAX_OUTSTANDING, true);
        private final Semaphore bytes =
                new Semaphore(MAX_PAYLOAD_BYTES, true);

        void acquire(int payloadBytes) throws InterruptedException {
            if (payloadBytes <= 0
                    || payloadBytes > MAX_PAYLOAD_BYTES) {
                throw new IllegalArgumentException(
                        "Single event exceeds byte budget");
            }

            slots.acquire();
            boolean bytesAcquired = false;
            try {
                bytes.acquire(payloadBytes);
                bytesAcquired = true;
            } finally {
                if (!bytesAcquired) {
                    slots.release();
                }
            }
        }

        void release(int payloadBytes) {
            bytes.release(payloadBytes);
            slots.release();
        }
    }

    static void produce(
            List<SourceRow> source,
            ArrayBlockingQueue<Event> queue,
            Budget budget
    ) throws InterruptedException {
        for (SourceRow row : source) {
            if (row == null || row.id() == null
                    || row.id().isBlank()) {
                throw new IllegalArgumentException("Invalid record");
            }

            // Reserve before allocating payload and enqueueing.
            budget.acquire(row.payloadBytes());
            boolean enqueued = false;
            try {
                Event event = new Event(
                        row.id(),
                        new byte[row.payloadBytes()],
                        row.cents()
                );
                queue.put(event);
                enqueued = true;
            } finally {
                // If interrupted before put succeeds,
                // refund reserved permits.
                if (!enqueued) budget.release(row.payloadBytes());
            }
        }
        // Sentinel does not consume event payload budget.
        // Enqueued after all producer events.
        queue.put(END);
    }

    static Report consume(
            ArrayBlockingQueue<Event> queue,
            Budget budget
    ) throws InterruptedException {
        long total = 0L;
        long count = 0L;
        int batches = 0;
        boolean finished = false;

        while (!finished) {
            Event first = queue.take();
            if (first == END) break;

            List<Event> batch = new ArrayList<>();
            batch.add(first);
            long deadline = System.nanoTime()
                    + TimeUnit.MILLISECONDS.toNanos(MAX_BATCH_WAIT_MS);

            while (batch.size() < MAX_BATCH_RECORDS) {
                long remainingNanos = deadline - System.nanoTime();
                if (remainingNanos <= 0L) break;

                Event next = queue.poll(
                        remainingNanos, TimeUnit.NANOSECONDS);
                if (next == null) break; // Gather deadline reached.
                if (next == END) {
                    finished = true; // End of input; flush batch.
                    break;
                }
                batch.add(next);
            }

            try {
                long batchTotal = 0L;
                for (Event event : batch) {
                    batchTotal = Math.addExact(
                            batchTotal, event.cents());
                }
                long nextTotal = Math.addExact(total, batchTotal);
                long nextCount = Math.addExact(
                        count, (long) batch.size());

                // Simulate sink confirming success after 10 ms.
                // Real systems need timeouts/transactions/idempotency.
                Thread.sleep(10);
                total = nextTotal;
                count = nextCount;
                batches++;
            } finally {
                // Release payload budget for dequeued batch.
                // On error, entire demo fails: no external
                // sink or commit marker was written.
                for (Event event : batch) {
                    budget.release(event.payload().length);
                }
            }
        }

        return new Report(count, total, batches);
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException,
                   TimeoutException {
        List<SourceRow> source = List.of(
                new SourceRow("E1", 1024, 1200),
                new SourceRow("E2", 2048, 2500),
                new SourceRow("E3", 1024, 300),
                new SourceRow("E4", 512, -100),
                new SourceRow("E5", 1024, 400),
                new SourceRow("E6", 2048, 200),
                new SourceRow("E7", 1024, 700),
                new SourceRow("E8", 1024, -50)
        );

        ArrayBlockingQueue<Event> queue =
                new ArrayBlockingQueue<>(MAX_OUTSTANDING);
        Budget budget = new Budget();
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Future<?> producer = executor.submit((Callable<Void>) () -> {
            produce(source, queue, budget);
            return null;
        });
        Future<Report> consumer = executor.submit(
                () -> consume(queue, budget));

        try {
            // Deadline guards only the demo, not a production SLA.
            producer.get(30, TimeUnit.SECONDS);
            Report result = consumer.get(30, TimeUnit.SECONDS);
            System.out.println("records=" + result.records());
            System.out.println("totalCents=" + result.totalCents());
            System.out.println("batches=" + result.batchCount());
        } finally {
            producer.cancel(true);
            consumer.cancel(true);
            executor.shutdownNow();
        }
    }
}
```

Business-deterministic output:

```text
records=8
totalCents=5150
```

`batches` can vary depending on producer/consumer scheduling because the consumer flushes at three records or 50 ms timeout, yet **record count and final total cents must always match** when error-free. The eight sample events sum to:

```text
1200 + 2500 + 300 - 100 + 400 + 200 + 700 - 50
  = 5150 cents
```

### Why Does the Memory Ceiling Hold After Events Leave the Queue?

The producer calls `budget.acquire()` **before** allocating `byte[]`. When the consumer calls `queue.take()`, events move into `batch` without **releasing permits immediately**. Permits are released only after the simulated batch finishes processing. Thus, total payload bytes **queued plus processing** never exceed 4 KiB.

Watching only `queue.size()` can show a small count while the consumer holds a large batch. Production must monitor both `queuedBytes` and `inFlightBytes`, or an **outstanding byte budget** spanning the full required lifetime.

### Limitations to Know Before Production Use

1. This is **one producer, one consumer, one JVM, and a finite source**. `SourceRow` already sits in RAM for simulation; reading real sources must also throttle client/connector buffers and unparsed raw records.
2. The byte budget tracks `byte[].length` only, omitting `Event`, ID strings, `List`s, `Future`s, network serialization, heap overhead, thread stacks, and native memory. Keep **headroom** and profile heap/RSS.
3. `Semaphore.acquire(n)` takes an `int` permit count; GiB budgets or huge payloads require a `long`-based byte manager or chunking rather than risking integer overflow.
4. Any single event exceeding 4 KiB is rejected explicitly; production must reject/quarantine or stream-chunk **without dropping valid events**.
5. If consumer/sink fails, the code aborts the demo and publishes nothing. With real data, releasing permits must never signal **successful ACK** before sink commit; handle timeouts, coordinated cancellation, replay, checkpoints, and partial commits.
6. `finally` releases permits to clean up when the demo fails, not to confirm durable writes. A RAM queue **does not survive crashes**; the source must stay replayable.
7. `System.nanoTime()` handles relative flush deadlines; `Thread.sleep(10)` only simulates sink delay, not real database performance.
8. The code does not dedup `eventId`s, handle revisions, or handle multi-currency. Enforce those upstream or add proper state/logic.
9. A producer holding a slot permit while waiting for byte permits can cause head-of-line blocking with multiple producers. Production needs unified budget allocation and fairness rather than naively copying multiple semaphores across hundreds of threads.
10. Bounding queue record counts **does not** cap requests outside the JVM if downstream stages spawn extra requests/queues; regulate across every stage.

## 10. Tightening Wait-Time Bounds

A queue with `capacity = 160` does not by itself force every record to wait under 80 ms. When downstream slows down, you need **detection and reaction rules**:

- Record timestamps **on enqueue** and **on dequeue** using a monotonic clock to measure `queueWaitMillis`.
- Alert on p95/p99 queue wait and oldest item age, not element count alone.
- When latency exceeds budget, throttle intake into the queue, lower batch wait, prioritize stricter SLAs, or scale sink capacity if possible.
- For deadline-bound data, timeout/reject/quarantine decisions must tie to the contract; never silently delete records.
- If task prioritization is needed, use priority/fairness queues only when ordering permits it without breaking keyed ordering for dedup/CEP/CDC.

### Tail Latency When Service Time Varies

Suppose 99% of sink requests take 10 ms while 1% take several seconds. One slow batch or request holds up trailing records in the queue, causing **p99 end-to-end latency to surge** even when average latency is small. Include service-time variance and retries in tests; never pick buffers from `avgSinkLatency` alone.

As timeouts rise, retries generate extra traffic. If each event retries several times, effective `λ_in` hitting the sink exceeds original business volume. Backpressure and rate limits must cover **retries too**, preventing failure loops from amplifying load.

## 11. Backpressure When Buffers Fill

When slots/bytes run out, the system needs an explicit policy:

| Behavior | What Happens | When to Use |
|---|---|---|
| **Block producer** | Producer waits until capacity returns | File/broker sources that can safely pause |
| **Pause poll / reduce prefetch** | Slows data reading into RAM | Connector supports throttling while keeping leases/heartbeats |
| **Reject with retry signal** | Refuses new work; upstream retries | APIs with retry contracts, zero fake ACKs |
| **Durable queue / spill** | Moves backlog to disk/object store/broker | Must retain data across long bursts; needs quotas/retention |
| **Drop / sampling** | Drops records per policy | Telemetry tolerating sampling only, never money/transactions |
| **Autoscale / scale sink** | Increases consumption capacity | When infra, state partitions, and sources allow |

**Never use unbounded queues as an overload strategy.** In the JVM, that leads to long GC pauses or `OutOfMemoryError`, failing all stages and checkpoints together.

### Rate Limits and Concurrency Limits Differ

An API with a 600 requests/minute quota cannot be protected solely by a 10-concurrent-request semaphore: if calls return fast, requests/second still blow past the quota. Combine:

- **Concurrency limiter** for active requests;
- **Rate limiter / token bucket** for initiation rate over time;
- **Bounded queue / byte budget** for pending requests/payloads;
- **Timeout / retry budget** to prevent storms on 429/503 responses.

Measure connection pool waits, API throttling, sink commit latency, and retry counts to find the true bottleneck, not just producer CPU.

## 12. Buffers in Batch, Streaming, and Distributed Pipelines

### 12.1. Finite Batch

Batches have an end and split sources into chunks:

```text
Chunk 1 -> parse -> normalize -> partial aggregate -> commit
Chunk 2 -> parse -> normalize -> partial aggregate -> commit
Chunk 3 -> ...
```

- Size chunks by **bytes or record count** so large files never blow heap.
- If each chunk is a retry unit, assign IDs, source fingerprints, logic versions, and safely committed outputs.
- At end-of-file, **flush partial batches**; never leave trailing records stuck below thresholds.
- When parallelizing, bound outstanding chunks/tasks via byte budgets instead of dumping a million chunks into an executor.
- Merge partial aggregates **once per committed chunk**; if sources duplicate across chunks, dedup per contract.

Batches often allow larger buffers without tens-of-milliseconds per-event SLAs, yet still need checkpoint, RAM, and failure-rerun bounds. Don't tune solely for throughput if a killed job forces re-running an entire day of work.

### 12.2. Continuous Streaming

Streaming has no natural end-of-input. Queues grow endlessly if upstream stays faster than the sink. You must:

- Bound input prefetch, unACKed messages, and in-flight requests.
- Tie buffers to source/connector backpressure.
- Monitor **event-time watermark lag** and **processing lag** without conflating them with queue size.
- Retain window/join/CEP state per watermarks/TTLs and allowed lateness; never evict valid state early just to make room for queues.
- Checkpoint state, source offsets, and sink progress enough to recover; RAM queues vanish on crashes and sources must replay.

A stalled watermark keeps many windows open. Total memory isn't just queues: **queues + keyed state + timers + snapshot copies** all share the budget. Shrinking queue size triggers backpressure earlier, helping prevent state and queues from ballooning together.

### 12.3. Distributed Processing

With 8 workers each allowed a 64 MiB buffer:

```text
Total configured buffer bytes:
  8 × 64 MiB = 512 MiB
```

Autoscaling to 32 workers:

```text
32 × 64 MiB = 2 GiB
```

Total load hitting the database/sink scales up too. Each worker having “non-full queues” **does not guarantee** the target can handle more traffic. Set cluster-wide budgets for RAM, connections/QPS, and output throughput.

In keyed streams, one hot key can fill one worker's buffer while others stay idle. Adding global queue slots won't fix hot keys without changing partitioning or using semantically valid partial aggregation. Monitor p99 queue depth and state per partition, not cluster averages alone.

## 13. Buffers and Business Correctness

Buffers must never alter processing semantics:

| Stage | Buffering / Regulation Concern |
|---|---|
| Pure normalize/filter | Safe to batch/parallelize if input and logic versions are pinned |
| Dedup | Retries or multi-partition buffers can re-deliver IDs; requires dedup state/idempotency |
| Join | Matching pairs arrive in separate queues; keep keyed/timed state without dropping on full queue |
| GroupBy / SUM | Can partial aggregate, yet each valid record contributes exactly once |
| AVG | Merge `sum` and `count`; never average batch averages |
| COUNT(DISTINCT) | Never sum distinct counts across batches with overlapping IDs |
| FIRST/LAST, CEP | Batch completion order differs from event time; needs sequencing |
| Window | Late events, watermarks, timers, and updates/retractions aren't fixed by buffers |
| Sink | Post-timeout writes may have committed; retries must be idempotent or transactional |

A producer releasing permits right on `queue.take()` before the consumer writes the sink can keep allocating records; if downstream buffers aren't bounded, total payloads keep climbing. Define the **“outstanding” boundary from record creation to confirmation** and bound it per contract.

### Avoid Premature Source ACKs

With message brokers, never ACK/commit offsets merely upon putting messages into a RAM queue. On process crash, the queue disappears while the source believes records were handled. Align ACK timing with source–state–sink guarantees, or persist durably to an intermediate tier first.

## 14. Sizing Simultaneously by Records, Bytes, Latency, and Bursts

Initial candidate sizing approach:

```text
N_memory = floor(M_buffer / estimatedBytesPerRecord)
N_latency ≈ drainRate × queueWaitBudget
N_target = max tasks/connections accepted by target

N_candidate <= min(N_memory, N_latency, N_targetOrPolicy)
```

This is a **rough decision map**. `N_target` usually limits **in-flight requests**, which is not directly comparable to **queued records** when each request carries a multi-record batch. Convert to matching units before taking `min`.

### Combined Example

Suppose:

| Parameter | Value |
|---|---:|
| Queue RAM budget | 128 MiB |
| Average record | 6 KiB |
| High-percentile test record size | 24 KiB |
| Steady sink commit rate | 2,000 records/s |
| Queue wait budget (estimated) | 80 ms |
| Records by avg RAM | ~21,845 |
| Records by 24 KiB RAM | ~5,461 |
| Records matching 80 ms of work | ~160 |

**The load-test candidate is a small buffer around 160 records**, paired with byte limits and flush timeouts — **not** blindly picking 5,461 or 21,845 just because RAM fits. Next, measure p95/p99 queue wait, batch counts, and actual write latency. If bursts routinely exceed 160 records, use backpressure / durable backlogs; enlarge queues only if SLA/latency budgets allow.

### No Single Formula Fits Every System

When sink service time varies with batch size or concurrency, `μ_out` is not constant. Raising batch size from 100 to 500 might boost throughput yet worsen p99 commit latency or trigger DB transaction locks. Only testing under real workload distributions, pools, retries, and production limits finds the right balance.

## 15. Practical Test Plan

### 15.1. Build Representative Workloads

Minimum test suite:

1. **Steady load below sink capacity:** queue must not grow continuously.
2. **Short burst:** verify absorption limits and clean backpressure activation.
3. **Burst longer than capacity:** system blocks/throttles or spills to durable backlog without OOM.
4. **Skewed payload sizes:** include near-limit and over-limit records; never test averages only.
5. **Low traffic:** batches flush on max wait without stalling for full count.
6. **Slow/failing sink:** timeouts, retries, and resource cleanup cause zero lost or resurrected records.
7. **Multiple partitions and hot keys:** skewed queues, watermark lag, and state must not be prematurely evicted.
8. **Crash/restart:** ACKed data is safely stored/committed per contract; unACKed data replays cleanly.

### 15.2. Configuration Test Matrix

| Config | Queue Records | Byte Budget | Batch Records | Max Wait |
|---|---:|---:|---:|---:|
| A — low latency | 64 | 8 MiB | 50 | 20 ms |
| B — balanced | 160 | 16 MiB | 200 | 40 ms |
| C — throughput-oriented | 512 | 32 MiB | 500 | 100 ms |
| D — controlled burst test | 1,024 | 64 MiB | 500 | 40 ms |

These numbers **are only test candidates**. A is not guaranteed to beat B in latency if per-batch write overhead is high; D is not guaranteed to have highest throughput. Even if batch size exceeds queue capacity, concurrent producer/consumer streaming can fill batches if orchestration permits; in many designs, align batch size with actual queued/outstanding counts.

### 15.3. Selection Criteria

Do not just pick the config with highest records/s. Good acceptance criteria verify:

- `p99_end_to_end_latency` stays within SLA;
- `p99_queue_wait` fits its allocated budget;
- `process_rss`, heap, and GC retain headroom;
- Sink stays within connection/rate/transaction quotas;
- No persistent backlog growth at target load;
- On sink errors, backpressure/rejection signals fire cleanly;
- Final record counts and totals reconcile exactly with the source.

Test long enough to expose GC, leaks, watermark stalls, and load fluctuations. A few-second micro-run on tiny datasets rarely reflects full-day production behavior.

## 16. Essential Metrics

| Metric | Question Answered |
|---|---|
| `queue_depth_records` | How many items are waiting? |
| `queue_bytes` | Are queued payload bytes growing abnormally? |
| `outstanding_bytes` | Includes executing payloads and uncommitted batches? |
| `queue_wait_p95/p99` | How much SLA is the buffer consuming? |
| `oldest_queue_item_age` | Is an item stuck due to head-of-line blocking? |
| `input_records_per_second` | Source speed during bursts |
| `sink_committed_records_per_second` | Actual downstream capacity |
| `batch_records_p50/p99` / `batch_bytes` | Are batches too small or too large? |
| `batch_fill_timeout_count` | How many batches flushed due to deadline? |
| `producer_block_time` | How long is backpressure throttling the source? |
| `pool_wait` / `sink_latency_p99` | Where is the sink bottlenecking? |
| `retry_rate` / `timeout_rate` | Are retry storms or cascading errors occurring? |
| `heap_used` / `rss` / `gc_pause` | Is RAM near exhaustion? |
| `watermark_lag` / `open_windows` | Are buffers/backpressure holding streaming state? |
| `checkpoint_duration` / `restore_duration` | How do state and backlog affect recovery? |
| `reconciliation_diff` | Are records lost, duplicated, or over-multiplied? |

When measuring queue wait, timestamp right when items are **admitted into the queue**. Never use the data's event time as enqueue time: a transaction from yesterday ingested today has not waited a day **inside the Java queue**. Event-time lag and queue wait are distinct metrics.

**Avoid high cardinality:** never put individual `eventId`, `customerId`, or unique payload sizes into metric labels. Use histograms/buckets and audit logs when tracing specific IDs.

## 17. Common Mistakes

1. **Treating item counts as bytes.** A 1,000-record queue can range from MiB to GiB.
2. **Using average size as a RAM ceiling.** Bursts of large payloads blow budgets.
3. **Allocating all heap to queues.** Forgetting state, batches, in-flight requests, GC, and checkpoints.
4. **Releasing permits immediately on dequeue.** Batches and sinks still retain payloads, breaking outstanding budgets.
5. **Enlarging buffers to fix a sink persistently slower than the source.** Only delays hitting full.
6. **Applying Little's Law to unboundedly growing queues.** Steady-state equations do not solve overload.
7. **Sizing queues by RAM while ignoring SLAs.** Enough memory, yet records wait seconds.
8. **Promising p99 from average `N/μ`.** Ignores service variance, retries, and head-of-line blocking.
9. **Flushing batches only when full.** Tail records / low traffic wait indefinitely.
10. **Flushing only by time without byte limits.** A batch of huge records breaks request/heap caps.
11. **Using unbounded queues between stages.** Disables backpressure and invites GC/OOM.
12. **Limiting request concurrency without rate limits.** Can still breach API quotas.
13. **ACKing messages upon RAM enqueue.** Crashes lose acknowledged yet unprocessed records.
14. **Dropping records on full queues without a loss contract.** Corrupts aggregations and reconciliation.
15. **Forgetting total budgets when autoscaling.** Multiple instances overload the sink together.
16. **Evicting keyed state to make room for queues.** Joins/dedup/windows lose live data.
17. **Confusing bursts with long-term bottlenecks.** Building oversized buffers without fixing capacity.
18. **Testing throughput without checking final outputs.** Retries/overflows/late events corrupt data even in “fast” runs.

## 18. Practice Exercises

**Exercise 1 — Memory.** A pipeline allocates 96 MiB for queues; payloads average 3 KiB but occasionally reach 48 KiB. Compute record counts under both assumptions and explain why a strict byte budget is necessary.

**Exercise 2 — Latency Budget.** End-to-end SLA is 300 ms. Parse/normalize takes 40 ms, join averages 60 ms, sink takes 80 ms. How much queue budget remains? If the sink processes 1,500 records/s, roughly how many records make a starting queue candidate based on average throughput? Why is this no p99 guarantee?

**Exercise 3 — Burst.** Source emits 3,500 events/s against a 2,800 events/s sink for five seconds. By how many events does backlog grow in a constant-rate model? How long until an initially empty 1,000-record buffer fills?

**Exercise 4 — Sink Pause.** Source emits 800 events/s, sink pauses for two seconds, buffer has 1,200 free slots. Is it enough? If not, which policy retains data without OOM?

**Exercise 5 — Microbatch.** `maxBatchRecords=200`, `maxBatchWait=50 ms`, steady source at 20 events/s. Why will a flush rarely reach 200 records? Design end-of-source flushing.

**Exercise 6 — Java.** In `BoundedBufferDemo`, increase one record's payload size to 5,000 bytes. How does the program respond? Propose a chunked streaming approach for valid oversized payloads.

**Exercise 7 — Bytes vs. Records.** A queue has 100 free slots yet only 8 KiB of byte permits left. The next two records carry 6 KiB and 4 KiB payloads. If the 6 KiB record acquires budget first, what happens to the 4 KiB record? Explain fairness, permit acquisition order, and backpressure.

**Exercise 8 — Permit Lifetime.** A consumer takes three 1 KiB records from the queue while awaiting database commit. Why should you not release those three KiB of permits right after `take()` if bounding unfinished bytes?

**Exercise 9 — Multi-Tier.** A pipeline has a 32 MiB input queue, 64 MiB enrichment queue, 16 MiB batch buffer, and serialization can allocate an extra 16 MiB copy. Compute the minimum budget assuming all regions fill simultaneously and list uncounted overheads.

**Exercise 10 — Little's Law.** Steady rate is 2,000 events/s with an average of 150 waiting in the queue. Estimate average wait time. Why cannot p99 be inferred directly?

**Exercise 11 — Streaming.** One slow partition stalls watermarks, growing window state. Why does shrinking queues not authorize deleting state? List metrics to watch and how to throttle.

**Exercise 12 — Multi-Instance.** 10 workers each have a 64 MiB queue, then autoscale to 25 workers. How does the total queue budget change? If the sink still takes only 2,000 events/s, will scaling workers reliably improve latency?

**Exercise 13 — Correctness.** The sink writes 100 records, then the client times out before receiving confirmation. If the whole batch resends, what can happen? Design idempotency keys/transactions/checkpoints for safe retries.

**Exercise 14 — Load Test.** Build a 4-config matrix of queue size / batch size / flush timeout; select metrics to pick the optimal config under a 250 ms p99 SLA and 256 MiB heap budget.

**Exercise 15 — Cross-Stage Dedup.** A source sends the same `eventId` across two partitions. Two separate queues drain in different orders. Why do per-queue byte bounds not ensure accurate dedup? Specify required state/partitioning.

**Exercise 16 — Priority and Fairness.** One queue holds payments needing 100 ms confirmation and telemetry reports with a 5-second SLA. Design separate queues or a scheduler that preserves mandatory per-ID ordering while preventing total telemetry starvation.

### Hints for Exercises 2 and 3

For Exercise 2:

```text
Queue budget = 300 - 40 - 60 - 80 = 120 ms
1,500 records/s × 0.120 s ≈ 180 records
```

`180` is a preliminary candidate. Measure actual p95/p99 and reserve headroom; if 60/80 ms are averages while SLA is p99, subtracting averages **does not** yield an exact p99 budget.

For Exercise 3:

```text
Mismatch = 3,500 - 2,800 = 700 events/s
Backlog after 5 s = 700 × 5 = 3,500 events
1,000-record buffer fills in ≈ 1,000/700 = 1.43 s
```

If upstream has backpressure, effective intake rate may drop before then. Once full, throttle rather than allocating RAM unboundedly.

## 19. Key Takeaways

**Good buffers protect both latency and memory simultaneously, rather than merely offering many slots.** Measure record bytes (including large tails), state, and in-flight payloads; carve out a RAM budget with headroom; estimate waits from steady throughput and verify via p95/p99 under real workloads. Buffers absorb bursts yet **create no new capacity** when the sink persistently lags behind the source.

In the **DATA_PROCESSING** module, bound **both item counts and outstanding bytes**, trigger batches by **records/bytes/maxWait**, release budgets only after payloads finish processing safely, and apply backpressure upstream when downstream lacks capacity. Flush trailing records in batches; preserve state/windows and offsets per contract in streaming; account for cluster-wide quotas and hot partitions when distributed. Finally, verify not only throughput/RAM but also **aggregations, dedup, joins, retries, checkpoints, and committed outputs** so the pipeline remains accurate when buffers fill, sinks slow, or failures trigger recovery.
