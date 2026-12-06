# Uneven Work Distribution and Straggler Tasks

> **Chapter:** Concurrency and Parallelism  
> **Module:** `DATA_PROCESSING` — Design data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation combined with Java Collections and the Stream API; distinguish batch, streaming, and distributed processing while handling state, time windows, load throttling, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify **load imbalance**, **data skew**, **hot keys**, and **stragglers**, distinguishing them from truly hung or failed tasks.
2. Explain why evenly splitting record counts does not mean **processing time and cost** are evenly split.
3. Read `task duration`, `queue wait`, `records/bytes`, `max/median`, `CPU/GC`, `I/O`, and `stage completion time` metrics to isolate root causes.
4. Compare static assignment, dynamic task queues, work stealing, smaller chunks, key partitioning, salting, and partial aggregation.
5. Write Java 17 using `ExecutorService`, `Future`, and `ExecutorCompletionService` to compare static assignment against bounded-in-flight dynamic task pickup, then reconcile against a baseline.
6. Design timeouts, retries, cancellation, or speculative execution without dropping or double-counting any slice of data.
7. Apply skew/straggler mitigations across batch, windowed streaming, and distributed systems, balancing performance with correctness, memory, latency, and recoverability.

## 2. Problem: Many Workers, Yet One Worker Does All the Hard Work

Suppose a `DATA_PROCESSING` job has 12 payment chunks, three workers, and computes `SUM/COUNT` per customer. If each worker statically receives four chunks, yet the first few chunks hold records that are hard to parse, expensive to join, or wait on external services, timings skew sharply:

```text
Relative time →
Worker A: [ 80 ][ 60 ][10][10]                    total 160
Worker B: [ 40 ][10][10][10]                       total  70
Worker C: [10][10][10][10]                         total  40

Job finish time: when SLOWEST worker finishes = 160 units.
```

The numbers 80, 60, 40, and 10 are **synthetic costs** (illustrative units), not benchmark measurements. Two workers sit idle early while Worker A keeps grinding.

If smaller chunks sit in a **shared bounded queue** for idle workers to pull, remaining work spreads more evenly. Yet if one individual task takes 150 units and **cannot be split**, no scheduling algorithm brings completion below 150 merely by adding workers.

### Core design question

**Do we actually need fewer tasks, or do we need to reduce work skew on the critical path?** A 100-worker cluster fails its goal if 99 workers finish early while one worker grinds through a partition 1,000× heavier than the rest.

```mermaid
flowchart LR
    S[(Batch / stream source)] --> P["Partition / chunk"]
    P --> Q["Scheduler and bounded queue"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    W1 --> M["Merge partials / checkpoint"]
    W2 --> M
    W3 --> M
    M --> V["Reconcile and publish"]
    V --> O[(Sink)]
    Q -. "metrics, task timeout, retry" .-> D[(Monitoring)]
    W1 -. "duration, CPU, I/O, GC" .-> D
    W2 -. "duration, CPU, I/O, GC" .-> D
    W3 -. "duration, CPU, I/O, GC" .-> D
```

This is simultaneously a **scheduling** problem, a **data-splitting** problem, an **algorithmic-cost** problem, and a **state-management** problem.

## 3. Distinguishing Imbalance, Skew, Hot Keys, Stragglers, and Hung Tasks

| Term | Practical definition | Common signs |
|---|---|---|
| **Load imbalance** | Total work or processing time distributed unevenly across workers | Some workers sit idle while others stay busy |
| **Data skew** | Record/byte counts or key distribution skewed across partitions | One partition holds most of the data |
| **Hot key** | One key receives a disproportionately large volume of events or updates | `customerId=c-01` accounts for 50% of input |
| **Straggler** | Task completing noticeably slower than peer tasks | Very high `p99 task duration`; stage waits on the last few tasks |
| **Hung/stuck task** | Task stopped making progress or lacks reasonable wait limits | Processed count flatlines; holds locks/I/O indefinitely |
| **Head-of-line blocking** | One slow task stalls downstream work/results due to order requirements | Coordinator waits on first task even after later tasks finish |
| **Resource contention** | Tasks compete for CPU, RAM, locks, disk, or connections | Adding workers lowers throughput |

**Do not confuse skew with stragglers.** A partition holding much more data will consistently run slowly—that is systematic imbalance. A same-sized task stuck on a node suffering long GC pauses, bad disks, or API timeouts also becomes a straggler.

**Do not automatically assume a slow task is broken.** A valid task may run long because of larger inputs, join fan-out, or one costly record. Conversely, a hung task may need cancellation and retry, yet that decision must rest on progress and deadlines rather than an arbitrary threshold.

## 4. "Even Row Counts" Does Not Mean "Even Cost"

One record may take 0.1 ms to normalize, while another takes seconds due to:

- Deeply nested JSON, huge strings, complex regexes, or CPU-heavy decompression.
- Customer profile lookups suffering cache misses, retries, or `429`s.
- A payment joining thousands of reference rows, spiking **fan-out**.
- One customer having massive transaction counts, heating up keyed `groupBy` or state stores.
- Temporal skew: one hour holds massive event bursts while another is nearly empty.
- Disk spills, GC pauses, page faults, or network shuffles striking specific workers.

### Three distinct quantities

| Quantity | Example | Enough to predict runtime? |
|---|---|---|
| `rows` | 10,000 rows/task | No, per-row cost varies |
| `bytes` | 20 MB/task | Still insufficient, as algorithms and lookups vary |
| `estimatedCost` | Estimated CPU, join fan-out, cache misses, I/O | Better if the cost model is measured and calibrated |

When exact costs are unknown, **moderately small chunks + dynamic work pickup** adapt better than statically pre-assigning large sets per worker. Too many tiny chunks, however, inflate scheduling, serialization, merge, and checkpoint overhead.

## 5. Critical Path and Whole-Stage Completion Time

Let `w_i` be task `i`'s duration, `P` identical workers, and `T` stage completion time, ignoring overhead and inter-task dependencies.

Two useful lower bounds:

\[
T\ge\max\left(\frac{\sum_i w_i}{P},\ \max_i w_i\right).
\]

- `(\sum_i w_i)/P` is the **total-work** bound.
- `max_i w_i` is the **largest indivisible task** bound.

In the 12-task example from Section 2:

\[
\sum_i w_i=270,\quad P=3,\quad
\frac{270}{3}=90,\quad\max_i w_i=80.
\]

Ideal lower bound is **90 units**. The static split shown took 160 units because Worker A carried the heaviest chunk cluster. Dynamic scheduling can close the gap toward the lower bound, yet cannot guarantee hitting 90 since tasks are indivisible and overhead exists.

### Metrics to keep distinct

- **Makespan/stage duration:** time from stage start until **all required tasks** finish and qualify for merging.
- **Task latency:** duration of one task once it begins running.
- **Queue wait:** time a task waits in the queue before running.
- **End-to-end latency:** also includes source reads, shuffles, merges, sink writes, and commits.
- **Tail latency:** high percentiles such as p95/p99; a handful of trailing tasks often dictate makespan.

Never multiply mean task duration by `chunks / workers` to predict stage completion. Distribution tails and dependency barriers matter just as much.

## 6. Static Assignment vs. Dynamic Scheduling

### Static assignment

Each worker receives a fixed set of partitions/chunks upfront:

```text
Worker 1 ← Chunk [0..3]
Worker 2 ← Chunk [4..7]
Worker 3 ← Chunk [8..11]
```

**Advantages:** simple, preserves locality, fits when keyed state requires a stable owner, predictable file/partition assignment per worker.

**Limitations:** when chunk costs diverge, fast workers cannot easily pick up remaining work from slow workers. One heavy slice dictates total job time.

### Dynamic task scheduling

Instead of fixed large assignments, the coordinator produces **many small independent tasks** into a bounded queue. Whichever worker finishes picks up the next task:

```text
Queue: [C1][C2][C3][C4][C5][C6]...
         ↓    ↓    ↓
       Workers A/B/C pull work as slots open

Whichever worker finishes first → takes the next chunk.
```

Dynamic scheduling smooths out uneven task durations, yet **cannot split** a single long-running task already in flight, nor solve a stateful key requiring sequential execution.

### Work stealing differs from a "dynamic task queue"

**Work stealing** is a scheduling algorithm where idle workers steal tasks from another worker's local deque. `ForkJoinPool` is Java's classic work-stealing mechanism for suitable tasks.

By contrast, `Executors.newFixedThreadPool` pulling tasks from a **shared queue** schedules dynamically, yet **is not work stealing**. Never conflate the two algorithms just because tasks get distributed dynamically over time.

| Strategy | When suitable | What to protect |
|---|---|---|
| Static partition ownership | Keyed state, per-key ordering, high locality | Skew/hot keys, slow workers |
| Dynamic bounded queue | Independent chunks, unpredictable costs | Backpressure, duplicate tasks, memory budget |
| Work stealing | Many splittable, mostly CPU-bound tasks | Overhead, locality, long blocking tasks |
| Adaptive chunk splitting | Huge tasks can split unprocessed ranges | Exactly-once ownership and commits |
| Salting + two-stage merge | Hot keys with associative aggregation | Preserving original keys and preventing double-counts |

## 7. Hand-Calculated Example: How Much Can Dynamic Scheduling Help?

Suppose 12 tasks have costs in source order:

```text
Task:  T1 T2 T3 T4 | T5 T6 T7 T8 | T9 T10 T11 T12
Cost:  80 60 10 10 | 40 10 10 10 | 10  10  10  10
```

Assigning four contiguous tasks per worker statically yields:

| Worker | Total cost | Status |
|---|---:|---|
| A | 160 | Slowest, determines completion time |
| B | 70 | Idle early |
| C | 40 | Idle earliest |

When dispatching 12 separate tasks, three workers pull small tasks as they become free. Total work remains **270 units**; gains come from cutting **idle time**, not skipping data.

Actual savings depend on queueing order, real execution timings, overhead, and state constraints. Dynamic scheduling does not guarantee reaching the lower bound 90, and if the 80-cost task saturates a shared disk, adding concurrency can cause contention instead of helping.

**Benchmark note:** simulating cost with `Thread.sleep` measures **interleaved waits**, not real CPU saturation. Never cite sleep-based timings as speedup proof for CPU-heavy parsing or hashing.

## 8. Complete Java 17 Example: Static vs. Dynamic Bounded Scheduling

This program uses 12 transactions with varied simulated wait durations. The business goal is `SUM/COUNT` for `PAID` transactions by `customerId`. Both modes must match sequential calculation from the source.

**Design features:**

- **Static:** three tasks, each owning a contiguous slice of four transactions.
- **Dynamic:** one transaction per small task; three workers pull from the pool while the coordinator caps **in-flight tasks at 6** (running + queued).
- Each task builds a private `Map`; only the coordinator thread merges partial results.
- Completion order **does not** alter `SUM/COUNT` thanks to contracted `BigDecimal` and `Math.addExact`.
- Zero bad records in the demo; all `paymentId`s are distinct. With retries or duplicates, add dedup/commit protocols.
- `Thread.sleep` simulates cost skew only, not CPU transformations.

Save as `SkewedTaskSchedulingExample.java` and run on Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SkewedTaskSchedulingExample {
    enum Status { PAID, PENDING }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        long simulatedWaitMillis
    ) {}

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum()),
                Math.addExact(count, other.count())
            );
        }
    }

    record TaskResult(
        int taskId,
        long scanned,
        long paid,
        Map<String, Stats> byCustomer
    ) {}

    record Summary(
        long scanned,
        long paid,
        Map<String, Stats> byCustomer
    ) {}

    static void validate(Payment payment) {
        Objects.requireNonNull(payment, "payment");
        if (payment.paymentId() == null
                || payment.paymentId().isBlank()
                || payment.customerId() == null
                || payment.customerId().isBlank()
                || payment.status() == null
                || payment.amountUsd() == null
                || payment.amountUsd().signum() < 0
                || payment.amountUsd().scale() != 2
                || payment.simulatedWaitMillis() < 0) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static TaskResult processTask(
            int taskId, List<Payment> rows)
            throws InterruptedException {
        Map<String, Stats> local = new HashMap<>();
        long paid = 0;
        for (Payment payment : rows) {
            validate(payment);
            // Simulates I/O wait. Sleep is interruptible on cancel.
            Thread.sleep(payment.simulatedWaitMillis());
            if (payment.status() == Status.PAID) {
                paid = Math.addExact(paid, 1);
                local.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1),
                    Stats::plus
                );
            }
        }
        return new TaskResult(
            taskId, rows.size(), paid, Map.copyOf(local)
        );
    }

    static final class Accumulator {
        private final Set<Integer> acceptedTaskIds = new HashSet<>();
        private final Map<String, Stats> totals = new HashMap<>();
        private long scanned;
        private long paid;

        void accept(TaskResult partial) {
            if (!acceptedTaskIds.add(partial.taskId())) {
                throw new IllegalStateException("DUPLICATE_TASK_RESULT");
            }
            scanned = Math.addExact(scanned, partial.scanned());
            paid = Math.addExact(paid, partial.paid());
            partial.byCustomer().forEach((key, stats) ->
                totals.merge(key, stats, Stats::plus)
            );
        }

        Summary snapshot() {
            return new Summary(scanned, paid, Map.copyOf(totals));
        }
    }

    // Each worker is assigned a contiguous slice of the source upfront.
    static Summary staticSchedule(
            List<Payment> input, int workers) throws Exception {
        if (workers <= 0) {
            throw new IllegalArgumentException("workers > 0");
        }
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        try {
            List<Future<TaskResult>> futures = new ArrayList<>();
            for (int worker = 0; worker < workers; worker++) {
                int from = (int) ((long) worker
                    * input.size() / workers);
                int to = (int) ((long) (worker + 1)
                    * input.size() / workers);
                if (from == to) {
                    continue;
                }
                int taskId = worker;
                List<Payment> chunk =
                    List.copyOf(input.subList(from, to));
                futures.add(pool.submit(
                    () -> processTask(taskId, chunk)
                ));
            }
            Accumulator accumulator = new Accumulator();
            for (Future<TaskResult> future : futures) {
                accumulator.accept(future.get());
            }
            return accumulator.snapshot();
        } finally {
            pool.shutdownNow();
        }
    }

    // Idle workers pull next task; never submit unboundedly into queue.
    static Summary dynamicSchedule(
            List<Payment> input,
            int workers,
            int maxInFlight
    ) throws Exception {
        if (workers <= 0 || maxInFlight <= 0) {
            throw new IllegalArgumentException("INVALID_LIMIT");
        }
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        ExecutorCompletionService<TaskResult> done =
            new ExecutorCompletionService<>(pool);
        Accumulator accumulator = new Accumulator();
        int inFlight = 0;
        try {
            for (int i = 0; i < input.size(); i++) {
                // When full, wait for one completion before submitting another.
                if (inFlight == maxInFlight) {
                    accumulator.accept(done.take().get());
                    inFlight--;
                }
                int taskId = i;
                Payment payment = input.get(i);
                done.submit(() ->
                    processTask(taskId, List.of(payment))
                );
                inFlight++;
            }
            while (inFlight > 0) {
                accumulator.accept(done.take().get());
                inFlight--;
            }
            return accumulator.snapshot();
        } finally {
            pool.shutdownNow();
        }
    }

    // Schedule-independent baseline without simulated waits.
    static Summary reference(List<Payment> input) {
        Map<String, Stats> totals = new HashMap<>();
        long paid = 0;
        for (Payment payment : input) {
            validate(payment);
            if (payment.status() == Status.PAID) {
                paid = Math.addExact(paid, 1);
                totals.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1),
                    Stats::plus
                );
            }
        }
        return new Summary(input.size(), paid, Map.copyOf(totals));
    }

    static Payment payment(
            String id, String customer, Status status,
            String amount, long waitMillis) {
        return new Payment(id, customer, status,
            new BigDecimal(amount), waitMillis);
    }

    public static void main(String[] args) throws Exception {
        List<Payment> source = List.of(
            payment("p-01", "c-01", Status.PAID, "10.00", 80),
            payment("p-02", "c-02", Status.PAID, "20.00", 60),
            payment("p-03", "c-01", Status.PAID, "5.00", 10),
            payment("p-04", "c-03", Status.PAID, "8.00", 10),
            payment("p-05", "c-02", Status.PAID, "3.00", 40),
            payment("p-06", "c-01", Status.PAID, "7.00", 10),
            payment("p-07", "c-03", Status.PAID, "4.00", 10),
            payment("p-08", "c-01", Status.PENDING, "999.00", 10),
            payment("p-09", "c-02", Status.PAID, "12.00", 10),
            payment("p-10", "c-03", Status.PAID, "6.00", 10),
            payment("p-11", "c-02", Status.PAID, "2.00", 10),
            payment("p-12", "c-01", Status.PAID, "11.00", 10)
        );

        long startStatic = System.nanoTime();
        Summary fixed = staticSchedule(source, 3);
        long staticMillis =
            (System.nanoTime() - startStatic) / 1_000_000;

        long startDynamic = System.nanoTime();
        Summary dynamic = dynamicSchedule(source, 3, 6);
        long dynamicMillis =
            (System.nanoTime() - startDynamic) / 1_000_000;

        Summary expected = reference(source);
        if (!fixed.equals(expected) || !dynamic.equals(expected)
                || expected.scanned() != 12
                || expected.paid() != 11) {
            throw new AssertionError("RECONCILIATION_MISMATCH");
        }

        System.out.println("Scanned=" + dynamic.scanned()
            + " Paid=" + dynamic.paid());
        new TreeMap<>(dynamic.byCustomer())
            .forEach((key, stats) ->
                System.out.println(key
                    + " sum=" + stats.sum().toPlainString()
                    + " count=" + stats.count())
            );
        System.out.println("Matches reference: true");
        System.out.println("Static elapsed ms: " + staticMillis);
        System.out.println("Dynamic elapsed ms: " + dynamicMillis);
    }
}
```

The **business** part of the output must be:

```text
Scanned=12 Paid=11
c-01 sum=33.00 count=4
c-02 sum=37.00 count=4
c-03 sum=18.00 count=3
Matches reference: true
Static elapsed ms: <varies per run>
Dynamic elapsed ms: <varies per run>
```

### Reading the program accurately

1. In `staticSchedule`, each task holds a contiguous slice. Each worker processes its slice sequentially; the `80+60+10+10` wait in the first slice causes load imbalance.
2. In `dynamicSchedule`, each payment is a small task. Idle workers pull the next task from the pool queue; the coordinator sets `maxInFlight=6` to **avoid unbounded source submission**.
3. `ExecutorCompletionService.take()` returns whichever task finished next, out of source order. This is safe for our chosen `SUM/COUNT` because nothing relies on `first/last` ordering.
4. `Accumulator` is mutated only by the coordinator thread. Task-local `HashMap`s are never mutated concurrently; `Map.copyOf` represents finished partials.
5. `acceptedTaskIds` catches the same task result ID being merged twice within one run. It is **not** cross-restart or cross-node exactly-once since state lives solely in RAM.
6. `reference` sums directly from source without `Thread.sleep` or task splitting, checking `PAID` count and per-customer results.
7. `staticMillis` and `dynamicMillis` are single monotonic clock readings via `System.nanoTime()`. One run never proves dynamic always wins; use warmup, repeated iterations, controlled environments, and distribution comparisons.
8. `shutdownNow()` only **requests interruption** on remaining tasks; production needs deadlines, interrupt handling, termination awaits, state cleanup, and guards so failed tasks never publish partial output.

**Example limitations:** this is a scheduling exercise over a small `List`—not global dedup by `paymentId`, unbounded streaming, remote APIs, durable checkpoints, speculative execution, or transactional sinks. Real systems read byte-bounded chunks and enforce durable commit protocols.

## 9. Speedup Does Not Mean Blindly Adding Workers

With independent tasks and spare cores, parallelism increases throughput. Yet more workers are not always better:

| Adding workers when | Possible consequence |
|---|---|
| CPU is already saturated | Context switches, cache misses, and GC rise |
| Source/sink disk is bottlenecked | I/O contention slows every task |
| Lookup service has quotas | `429`s, retries, circuit breakers, or lower throughput |
| `HashMap`/partial state is huge | Many concurrent partial maps bloat heap |
| One hot key must run serially | Still stalled on one owner; other workers sit idle |
| One indivisible task dominates | Lower bound `max_i w_i` does not shrink |
| Chunks are too small | Submit/context/merge overhead exceeds work |

**Guiding formula**, not a substitute for benchmarking: with `f` being the strictly sequential fraction and `P` workers, Amdahl's law bounds speedup by:

\[
\operatorname{Speedup}(P)
\le \frac{1}{f+\frac{1-f}{P}}.
\]

If 20% of time goes to sequential merge/commit, four workers ideally deliver at most `2.5x`. Under skewed partitions, actual speedup drops even lower.

## 10. Choosing Chunk Size and In-Flight Bounds

Large chunks reduce task counts and overhead. Small chunks let idle workers grab work, smooth cost skew, and shrink retry scopes. Balance the trade-offs:

| Factor | Overly large chunk | Overly small chunk |
|---|---|---|
| Load balancing | One heavy task becomes a straggler | Dynamic scheduling balances smoothly |
| Scheduling overhead | Low | High |
| Per-task memory | Can be large | Usually small, though metadata multiplies |
| Retry cost | Must recompute lots of data | Recomputes less data |
| Locality/batch I/O | Often good | Increases seek/request overhead |
| Merge/shuffle | Fewer partials | Many partials, more commits |

### Budget in bytes

With at most `Q` chunks in flight and each chunk holding up to `B` data bytes, rough chunk memory is bounded by:

\[
\mathrm{memoryChunks}\lesssim Q\times B.
\]

Add partial maps, queue metadata, I/O buffers, object overhead, and merge state. `maxRows=10,000` fails to protect RAM if a single row can span megabytes; enforce record/byte size bounds.

### Bounded queues are backpressure

Upon hitting `maxInFlight`, the coordinator waits for a completion **before admitting more**. If the source keeps reading infinitely into another list, backpressure isn't actually working.

`Executors.newFixedThreadPool` **does not automatically** cap submitted tasks: its default queue grows freely. Use `Semaphore`, bounded queues, or explicit in-flight loops. External API rate limits (requests/sec) require a **separate** layer beyond worker count and in-flight caps.

## 11. Is a Task Slow Because of Data or Resources?

Investigating "this task took 10 minutes instead of 10 seconds" requires checking multiple angles:

| Observation | Hypothesis to test |
|---|---|
| Task rows/bytes vastly exceed peers | Skew from data splits or oversized partition |
| Equal rows yet huge join output | Join fan-out / different algorithmic complexity |
| CPU near 100% inside task | Heavy compute, regex backtracking, hot keys |
| Low CPU, high I/O wait | Disk/network lag, remote service, spill |
| Very long GC pauses | Heap pressure, huge group maps, object churn |
| High queue wait, low execution time | Too few workers, jammed queue, unfair scheduling |
| Repeated retries, many `429/503`s | Downstream quota/outage, poor backoff |
| Same partition slow on every node | Data skew or toxic/expensive record |
| Slow only on one node | Node-local disk, CPU contention, network, or GC |
| Zero progress for minutes | Likely hung/deadlock, blocked lock, timeout-less wait |

**Never look solely at total task duration.** A task taking 5 minutes since submission may have sat 4m50s in the queue and run in 10s. That needs queue relief, not splitting its inner computation.

## 12. Measuring Skew and Stragglers Quantitatively

Per task/partition, collect:

- `taskId`, `partitionId`, `attemptId`, `workerId`, and start/end timestamps.
- `recordsIn`, `bytesIn`, `recordsOut`, `joinFanout`, and `uniqueKeys`.
- `queueWaitMs`, `processMs`, `shuffleReadMs`, `spillBytes`, `GCpauseMs`, and `remoteWaitMs`.
- `retries`, `timeoutCount`, `errorCode`, `progressCounter`, and committed record count.
- `heapUsed`, `CPUutilization`, `diskThroughput`, `networkBytes`, and queue depth.

### Imbalance ratio

For tasks with positive duration, examine:

\[
\mathrm{tailRatio}=
\frac{\max(\mathrm{taskDuration})}
{\mathrm{median}(\mathrm{taskDuration})}.
\]

E.g., max 600s, median 30s → `tailRatio=20`. This is an **investigation trigger**, not a universal rule that >20 means a bug: one task might intentionally hold more data.

To tell apart, also compare `bytes/medianBytes`, `records/medianRecords`, cost per row, p95/p99, and worker idle ratios. With only a handful of tasks, median/p99 lose meaning; gather sufficient samples, stratify by task type, and compare under identical configs.

### Stage timeline

```text
Worker A: | Task A1 | Task A2 ---------------------- |
Worker B: | Task B1 | B2 | B3 | idle | idle | idle  |
Worker C: | C1 | C2 | C3 | C4 | idle | idle  |
                                             ^
                                  All wait for A2 to finish
```

A stage stalls on a **barrier** when merge/shuffle needs all partitions complete. Speeding up already-fast tasks rarely helps; first cut the duration of tasks sitting on the critical path.

## 13. Hot Keys in `groupBy`, Dedup, and State Updates

In `groupBy(customerId)`, if 60% of events hit `c-01`, `hash(customerId) mod P` routes 60% of load to **one worker**. That is key skew; adding partitions will not split a single key.

### Approach 1: partial aggregation before shuffle

For mergeable aggregations like `SUM/COUNT`, each worker computes local `(customerId,sum,count)` over its chunk and shuffles only partials to the merge stage:

```text
Chunk A: c-01 → (100,2)
Chunk B: c-01 → ( 80,3)
Chunk C: c-01 → ( 30,1)
Merge:   c-01 → (210,6)
```

Cuts shuffle volume when many rows share keys, while still requiring accurate source identity, currency/scale, `PAID` filters, and partial-retry handling.

### Approach 2: salting followed by two-stage merge

Temporarily expand the hot key to `(customerId, shardId)`:

```text
c-01 → (c-01,0), (c-01,1), (c-01,2)  [partial state]
                             ↓
               merge by customerId=c-01
```

Sharding works only when partials merge without breaking semantics. Keep `(sum,count)` for `AVG`; for `COUNT(DISTINCT)`, never simply add shard distinct counts when the same ID appears in multiple shards.

### When a key MUST NOT be split arbitrarily

In CDC, `UPSERT/DELETE` revisions for the same `paymentId` can require **order** and before images. Randomly salting those revisions across workers causes lost updates, stale version wins, or resurrection of deleted records.

Options include keeping **one owner per key**, using partitioned state with ordering/version protocols, or separating per-key state resolution from downstream associative aggregation. Speedups must never alter what "current record" means.

## 14. Join Skew, Fan-Out, and Spill

For `orders JOIN customers`:

- **Build-side skew:** one reference partition is too big for an in-RAM hash table.
- **Probe-side skew:** one `customerId` appears on huge numbers of orders, forcing one partition to process most inputs.
- **Join fan-out:** one left key matches many right records, exploding output rows.

Suppose 10,000 orders share a `customerId` with 20 historical profiles. An inner join lacking effective-time conditions produces **200,000 rows** from 10,000 left rows. Rescheduling tasks cannot fix a **cardinality bug**.

### Mitigations

1. Check the join contract: 1:1, N:1, or 1:N; for historical dimensions, match on `validFrom/validTo` or as-of time.
2. If the reference table is small and stable, broadcast its snapshot to eliminate shuffles.
3. For skewed hash joins, salt hot keys and replicate the reference side **in a controlled way**, verifying output rows are never duplicated unexpectedly.
4. If the build side exceeds RAM, pick partitioned hash join or sort-merge join with spill, bounding disk quotas and fan-in.
5. Track `outputRows/inputRows` and row counts per join key, not just input bytes.

**Data skew** often pairs with **computational cost skew**: a low-frequency key where every row triggers expensive work. Hence `hot key` and `expensive key` do not always coincide.

## 15. Long-Running Tasks: Timeouts, Retries, and Cancellation

Tasks run slow due to transient issues (node congestion, API timeouts) or genuinely heavy data. Action depends on progress and SLAs:

| Situation | Approach |
|---|---|
| Task making steady progress at reasonable cost | Let it finish within deadline; measure progress in records/bytes |
| Task hung on timeout-less I/O | Enforce I/O timeouts; never tie up workers indefinitely |
| Node showing resource hardware/host trouble | Retry on another node if task/data can re-run safely |
| Huge splittable chunk | Split unprocessed tail, checkpoint position; never replay committed prefix |
| Many tasks failing on shared quota | Cut concurrency/rate, apply backoff + jitter; avoid retry storms |
| Malformed data | Quarantine/fail per contract; retrying identical bad data fixes nothing |
| Zero progress past deadline | Cancel/mark failed and hand off to retry/investigation workflow |

### Timeout does not mean the work stopped

`future.get(1, TimeUnit.SECONDS)` throws `TimeoutException`, yet the underlying task **keeps running**. `future.cancel(true)` only requests cancellation/interruption where supported; uncooperative CPU/I/O loops keep going.

`CompletableFuture.orTimeout(...)` likewise does not kill background I/O. For HTTP, configure client-level timeouts and request cancellation rather than merely failing the future.

If a retry spawns a second attempt after timeout, guard against **two concurrent attempts** so only one result can commit.

## 16. Speculative Execution: Running Backup Copies of Slow Tasks

Some distributed engines launch a **backup attempt** of a suspected straggler on another worker. Whichever attempt completes validly first wins; the loser is canceled or ignored.

```mermaid
flowchart TD
    T["Task partition 17"] --> A["Attempt A: node 1, very slow"]
    T --> B["Attempt B: node 3, conditional backup"]
    A --> C{"Commit coordinator"}
    B --> C
    C -->|Select one valid attempt| O[(One authoritative partial)]
    C -->|Discard loser| X["Cancel / cleanup"]
```

**Speculation is not post-failure retry:** attempts **run concurrently**, increasing CPU, network, and source load. It helps only when slowdown is node/transient; if slowdown stems from data or a hot key, the backup runs just as slowly at double the cost.

### Safety conditions

- Tasks need stable identity: `(jobId,partitionId,taskId)`, plus `attemptId` per run.
- Both attempts must read **the exact same snapshot and data range**, never accidentally crossing versions.
- Uncontrolled side effects are forbidden mid-task: never send emails, post charges, or execute `UPDATE total = total + delta` from every attempt.
- Write results to attempt-scoped staging; coordinator **selects one valid attempt** via atomic CAS/transaction.
- Sink and checkpoint must agree on the winning attempt; never merge both partials for the same data slice.
- External APIs need quotas/idempotency; speculation doubles call volume and can worsen congestion.

**Merely canceling the losing attempt is insufficient** if it already wrote to the sink before cancellation landed. Publication protocols must block or isolate duplicate side effects by design.

## 17. Head-of-Line Blocking and Out-of-Order Completions

An inflexible wait pattern:

```java
for (Future<ChunkResult> future : futures) {
    merge(future.get());
}
```

This outline assumes `ChunkResult`, `futures`, and `merge` exist. If the first future stalls, the coordinator blocks even after all subsequent futures finish. Workers may keep running, yet result collection suffers **head-of-line blocking**.

`ExecutorCompletionService` pulls results in completion order:

```java
for (int i = 0; i < taskCount; i++) {
    ChunkResult finished = completionService.take().get();
    merge(finished);
}
```

This works cleanly when merging is associative/commutative and **independent of source order**. When output requires `sourceOrdinal` or first-record semantics, merging/emitting by completion order breaks business rules. Use a **bounded** reorder buffer, gap timeouts, and sequence preservation instead.

**Do not trade coordinator HOL blocking for RAM exhaustion:** if ordinal 0 hangs while thousands of later tasks finish, buffering all later results fills memory. Bound both in-flight items and result bytes, or scope ordering per partition.

## 18. Batch, Streaming, and Distributed: Same Problem, Different Solutions

| Aspect | Finite batch | Continuous streaming | Multi-node distributed |
|---|---|---|---|
| Scope | Closed file/chunk/partition | Events, keys, windows, and checkpoints | Stages/tasks/shuffle partitions |
| Signs of skew | One big file/chunk, last task lingers | One hot key/window spikes lag | One slow executor/task or oversized shuffle partition |
| Scheduling | Static/dynamic chunks, bounded queues | Keyed scheduling, async I/O, backpressure | Scheduler, locality, work stealing/speculation if supported |
| State | Partial aggregates then merge | Keyed/window state, watermarks, TTL | Distributed state, checkpoints, and rescales |
| Balancing | Split chunks, task cost, local combine | Hot-key mitigation, coalescing, keyed state | Repartition, salting, shuffle, node replacement |
| Errors/retries | Chunk IDs and staged results | Event replay, late data, updates | Attempt IDs, speculative copies, transactional commits |
| Reconciliation | Full snapshot vs. partial merge | Versioned window snapshots/changelogs | Global result vs. partition/attempt manifest |

### Batch

Split finite sources into small independent chunks and let idle workers pull work. If `customerId` spans chunks, local `SUM/COUNT` remains safe when merged by key with exact `BigDecimal`. If exact dedup or as-of joins are needed, chunk splits remain valid only with matching global coordination steps.

### Streaming

You cannot wait for "the whole stream to finish" before balancing. Hot keys make one partition lag continuously, stalling watermarks or checkpoints. Assign events by `eventTime`, never letting async lookup completion time shift windows. When updating emitted windows, use versioned upserts/retractions.

For keys requiring `UPSERT/DELETE` revision order, moving a key between owners must migrate state/checkpoints and preserve ordering. Never randomly salt all events and hope `last-write-wins` stays right.

### Distributed

A slow node (disk/GC/network) causes stragglers even on small partitions. Re-running on another node helps, yet when sources/sinks enforce quotas, concurrent attempts can overload the cluster.

**Cluster-wide quotas:** 20 workers each capped at 10 requests/s can generate 200 requests/s. If an API allows only 100 requests/s total, enforce distributed quota allocation or a shared rate limiter.

## 19. Verification Plan When Changing Partitioning or Scheduling

A scheduling optimization passes only when it yields **identical business results** to the verified baseline.

### Input reconciliation

For a finite snapshot split into non-overlapping chunks:

\[
\mathrm{recordsRead}
=\sum_i \mathrm{recordsAssignedToChunk}_i.
\]

With validation, filtering, and dedup, formulas must reflect each stage:

\[
\mathrm{recordsRead}
=\mathrm{recordsAccepted}+\mathrm{recordsRejected}.
\]

\[
\mathrm{recordsAccepted}
=\mathrm{recordsUnique}+\mathrm{recordsDuplicate}
\]

within defined scope; then:

\[
\mathrm{recordsUnique}
=\mathrm{recordsPaid}+\mathrm{recordsOther}.
\]

With each `PAID` payment contributing to exactly one group:

\[
\sum_k \mathrm{groupCount}[k]=\mathrm{recordsPaid}.
\]

Checking only grand total money is insufficient: one chunk dropping 10 USD and another double-counting 10 USD leaves the grand total matching.

### Per-key verification

Compare `Map<Key,Stats>` from sequential execution against post-merge parallel results. Verify:

1. Identical key sets—no missing or extra groups.
2. `sum`, `count`, currency, and rounding rules match per key.
3. Exact record identity and dedup scope—retries never count as new payments.
4. For `first/last`, top-K, or sorts: comparators, tie-breakers, and source order hold.
5. For windows: `[start,end)`, origin, timezone, watermarks, and late-data policies match.
6. Vary `workerCount`, `chunkSize`, completion order, and scheduling strategy; results must stay unchanged where semantics allow.

### Canonical output comparison

To compare files, sort keys, normalize `BigDecimal` scales, timestamp formats, and newlines, then compare row-by-row or checksum. `HashMap` iteration order or task completion order is never canonical.

## 20. Fault and Skew Test Matrix

| Case | Input/behavior | Expectation |
|---|---|---|
| Empty input | Zero tasks | Empty output, zero bogus submits |
| Fewer tasks than workers | Two tasks, four workers | No dummy records, no deadlock |
| Indivisible record count | 11 rows, chunk size 4 | Final chunk has 3 rows; zero loss or duplication |
| Uneven task cost | A few tasks wait longer | Dynamic scheduling balances load; results accurate |
| One huge indivisible task | Dominant cost | Never promises speedup just from adding workers |
| Hot key | `c-01` takes 60% of input | Skew tracked; valid partial combine/salting considered |
| Join fan-out | One ID matches many profiles | Preserves business cardinality |
| Worker slowed by GC | Same size, high duration | Captures GC/node metrics; avoids misdiagnosing data skew |
| Queue buildup | Submission outpaces execution | In-flight/queue/bytes stay bounded |
| Timed-out task keeps running | `get(timeout)` throws | Never treats timeout as task stopped |
| Task retry | Two attempts for one chunk | Only one partial commits |
| Speculative copy | Attempts A and B run same input | Sink never double-writes; one winner |
| Non-idempotent side effect | Write API called twice | Speculation disabled without idempotency |
| First task very slow | Later futures finish early | No coordinator HOL blocking when order isn't needed |
| Output needs encounter order | Out-of-order completions | Bounded reordering by ordinal |
| Vary worker count / chunk size | Same snapshot | Groups and `SUM/COUNT` remain unchanged |
| Late streaming event | Old `eventTime` arrives late | Follows window/watermark policy, never shifts days arbitrarily |
| Crash mid-merge/commit | Partials staged | Never publishes report missing a chunk |
| Divergent scale/precision | Workers parse money differently | Fails/reconciles; never accepts differing sums |

## 21. Practical Investigation and Remediation Workflow

1. **Verify correctness first:** any missing/duplicate records, wrong groups, invalid rows, or unisolated retries?
2. **Measure stage completion:** spot lingering tail tasks and idle worker counts while the stage waits.
3. **Separate queue wait from processing time:** is the task slow waiting to run or slow executing?
4. **Compare per-task cost:** rows, bytes, unique keys, join fan-out, remote calls, CPU, GC, I/O, and spill.
5. **Pinpoint mechanism:** data skew/hot keys, oversized partitions, slow nodes, missing deadlines, locks/deadlocks, or downstream errors.
6. **Pick right coordination:** dynamic bounded queues for independent chunks; keyed ownership for ordered state; work stealing where appropriate.
7. **Shrink heavy tasks:** split unprocessed chunks, local combines, two-stage salting, repartitioning, or spill as appropriate.
8. **Harden failures:** layered timeouts, retry budgets, cancellation, attempt IDs, idempotent/transactional commits, no partial publishes.
9. **Sweep configurations:** workerCount, chunkSize, maxInFlight, skew levels, and attempt counts; track throughput, p95/p99, makespan, queues, and memory.
10. **Reconcile after changes:** same snapshot, same business rules, same per-key outputs; document results and costs before shipping.

Never blindly "bump thread count" or "turn on speculative execution" before finding whether the **critical path** lies in data, resources, algorithms, or task assignment. A valid optimization reduces the bottleneck **while** preserving the output contract.

## 22. Practice Exercises

**Exercise 1 — Computing makespan lower bounds.** Given 12 tasks costing `[80,60,10,10,40,10,10,10,10,10,10,10]` and three workers: compute total cost, the `sum/P` bound, the `maxTask` bound, and duration when assigning 4 contiguous tasks per worker. Explain why dynamic scheduling can improve yet cannot guarantee hitting the lower bound.

**Exercise 2 — Java 17 experiment.** Run `SkewedTaskSchedulingExample` repeatedly with two, three, and four workers; vary `maxInFlight=1,3,6`. Reconcile every `customerId` against `reference()`, recording median/p95 runtimes rather than concluding from a single run. Replace simulated waits with controlled CPU work and describe the difference.

**Exercise 3 — Splitting chunks.** One chunk in a file holds 80% of the data while others are tiny. Design `[start,end)` range splitting preserving UTF-8 line boundaries and checkpoints so no record is dropped or read twice when splitting heavy tasks.

**Exercise 4 — Hot key.** A source of 10 million payments has `c-01` at 60%. With `hash(customerId) mod 8`, describe the overloaded worker. Propose local combining and salting by `(customerId,shardId)` merged per customer, and explain why `COUNT(DISTINCT)` cannot simply sum partial counts.

**Exercise 5 — Retries and speculative execution.** Task `partition=17` runs for 40 seconds, so a second attempt launches at 20 seconds. Both write partial `sum=100,count=2`. Design staging keys, attempt winner selection, and commits so output receives only one contribution even if the losing attempt keeps running after cancellation.

**Exercise 6 — Distinguishing node stragglers from skew.** Across two runs, the same partition lags on every node; in another scenario, only tasks on one specific node lag despite equal row counts. List metrics to gather and the right fix for each case.

**Exercise 7 — Join fan-out.** An orders table has 100,000 rows, some matching multiple historical profiles. If a customer has 1,000 orders and 20 matching profiles, how many rows does a naive inner join emit for that customer? Propose temporal joins and checks catching revenue multiplication before adding workers.

**Exercise 8 — Streaming and windows.** One `customerId` emits 20,000 events/s while others emit 10 events/s. Design keyed state, watermarks, TTLs, and load shedding. If `UPDATE/DELETE` revisions must stay ordered, explain the limits of random salting.

**Exercise 9 — Backpressure.** Source generates 5,000 tasks/s while downstream handles 3,000 tasks/s. Compute unbounded backlog growth rate, then design bounded queues, max in-flight, timeouts/retry budgets, and upstream throttling signals.

**Exercise 10 — Reconciling across schedules.** Run identical inputs under static assignment, dynamic queues, and multi-level local partial aggregation. Write checks verifying `recordsRead`, `accepted/rejected`, `sum(groupCount)`, `sumAmount`, and every `customerId`. Deliberately replay one task and confirm commits never double-count.

### Summary

**Uneven work distribution and straggler tasks can dictate the completion time of an entire pipeline even while most workers sit idle.** Distinguish data skew, hot keys, high-cost tasks, and slow nodes/I/O; measure queue wait, processing time, and distribution tails before tuning. Use dynamic scheduling, chunk splitting, partial aggregation, or salting when operations permit; keep keyed ownership when ordering is required. With timeouts, retries, or speculative execution, ensure every data slice has at most one committed contribution. Parallel results are trustworthy only when reconciled against the source and a reference execution.
