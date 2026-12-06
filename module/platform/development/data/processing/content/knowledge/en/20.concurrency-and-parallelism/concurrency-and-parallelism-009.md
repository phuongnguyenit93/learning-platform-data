# Choosing Task Count Based on CPU, I/O, and Target Resources

A data processing pipeline reads sales events, normalizes keys, looks up products, joins reference tables, groups records, and computes revenue. When a worker slows down, a common reflex is scaling parallel tasks from 4 to 16, then 64 or 256. Yet more tasks **do not necessarily** make the system faster. CPU can hit its ceiling, database wait queues swell, connection pools exhaust, temporary memory balloons, and sinks overload. Final results can even break if multiple tasks mutate one `HashMap` or replay the same event.

In the **Concurrency and Parallelism** chapter of **DATA_PROCESSING**, this lesson teaches how to choose **well-justified concurrency levels** from CPU capacity, I/O wait times, target-resource capacity, and correctness requirements. These principles apply to pipelines normalizing, filtering, transforming, grouping, joining, and aggregating via Java Collections / Stream API, while distinguishing batch, streaming, and distributed processing, state, time windows, backpressure, failures, and result verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **concurrency**, true **parallelism**, thread counts, task counts, *in-flight* requests, partitions, and queue sizes.
2. Measure the ratio of **CPU time** to **I/O wait time** to propose an initial concurrency candidate rather than guessing an arbitrary number.
3. Apply Little's law and CPU capacity formulas as **conditional estimates**, never treating them as throughput guarantees.
4. Bound task counts by **connection pools, API quotas, sink rates, memory, file descriptors, network, and key distribution**.
5. Write Java 17 batch processing using executors, `CompletionService`, `Semaphore`, and hard-bounded *in-flight* tasks.
6. Avoid race conditions and broken results caused by mutable `HashMap`s, `parallelStream()`, keyed state, retries, or out-of-order output aggregation.
7. Design observable backpressure and overload policies protecting both upstream sources and downstream targets.
8. Compare concurrency sizing across batch, streaming, and distributed processing; validate using throughput, latency, resource usage, and data invariants.

## 2. First Distinguish Five Types of "Counts"

| Concept | Example | What does it constrain? |
|---|---|---|
| **Task** | A file, a batch, a lookup request | Unit of work; may wait inside a queue |
| **Worker thread** | Java thread executing transformations | Number of tasks that can run or **block** concurrently in the pool |
| **CPU cores/quota** | Container granted ~4 usable CPUs | Simultaneous CPU execution capacity, not necessarily thread count |
| **In-flight limit** | At most 12 admitted but incomplete tasks | Bounds both active and queued tasks, curbing memory/backlog |
| **Partitions/slots** | 8 Kafka partitions, 4 streaming task slots | Parallelism permitted by source/state partitioning and the engine |

**Concurrency** means multiple tasks making progress or coexisting in the system; **parallelism** means truly executing work simultaneously on separate execution units. A 4-CPU machine can hold 100 pending I/O requests, yet cannot run 100 CPU computations simultaneously at 100-core speed.

An `ExecutorService` with 8 threads does not mean the pipeline accepts at most 8 tasks. If its queue is unbounded, 100,000 tasks can still be submitted and sit in RAM, even though only 8 run at a time.

### 2.1. Same 16 tasks, completely different resource states

```text
Scenario A: 16 CPU-heavy file compression tasks
  -> 4 usable CPUs: multiple threads contend for CPU

Scenario B: 16 API-calling tasks, each waiting 80 ms on network
  -> while requests wait, CPU stays idle to serve other requests

Scenario C: 16 database-writing tasks, pool has 6 connections
  -> at least part of the tasks wait on the pool or time out
     adding tasks creates no extra connections
```

Therefore, the right question is not merely **"how many threads should we create?"**, but **"per stage, how much work may execute, how many requests may hit the target, and how much data may wait in queues?"**

## 3. Map Pipeline Resources Before Choosing Parallelism

A typical pipeline:

```mermaid
flowchart LR
    A[Read file / message] --> B[Parse + normalize]
    B --> C[Filter + dedup]
    C --> D[Lookup / join]
    D --> E[GroupBy / aggregate]
    E --> F[Write database or sink]
    G[CPU budget] -.-> B
    G -.-> C
    G -.-> E
    H[I/O + pool + API quota] -.-> A
    H -.-> D
    H -.-> F
    I[State + RAM + backpressure] -.-> C
    I -.-> E
```

| Stage | Resource typically dominating | What to measure |
|---|---|---|
| JSON/CSV parsing, number & string normalization | CPU, allocation, GC | CPU time/record, bytes allocated/record |
| Pure filtering and transformation | CPU, memory bandwidth | Throughput/core, per-transform cost |
| Dedup | State store, RAM or disk, contention | Retained ID count, lookup latency |
| In-RAM reference table join | CPU, cache, memory | Index size, fan-out, hit rate |
| Remote-query join | Network, API, connection pool | Call latency, request rate, error/429 rate |
| GroupBy/aggregate | CPU, keyed state, lock contention | Hot keys, group count, time/update |
| Database/object-store writes | I/O, pool, transactions, rate limits | Commit latency, throughput, retries |
| Distributed checkpoints and shuffles | Disk/network, state backend | Checkpoint duration, spill bytes, shuffle bytes |

The **overall bottleneck** often lies in a different stage from the one getting more threads. If the sink only sustains 2,000 durable records/s, producing 10,000 records/s upstream mainly builds backlog; throttle intake or improve the sink rather than simply adding workers.

## 4. Choosing Parallelism for CPU-Bound Work

**CPU-bound** work spends most of its time computing—heavy parsing, encryption, large hashing, or evaluating millions of in-memory transformation rules.

If a container has `C` genuinely usable CPUs, the count of **continuously CPU-running** threads typically starts around `C`, then gets tuned empirically. Example:

```text
Usable CPUs: 4 vCPU (per deployment quota/limit)
Workload: 100% computation, little or no blocking

Initial sweep: 1, 2, 4, 6, 8 workers
Select by throughput + p95 latency + CPU throttling + GC,
never assuming 8 always beats 4.
```

### 4.1. CPU quota differs from physical host cores

A container may run on a 32-core host while capped at a 4-CPU quota. `Runtime.getRuntime().availableProcessors()` is an **advisory signal** affected by container limits, JVM flags, and runtime config; never substitute it for verifying actual cgroup/CPU quotas and CPU throttling in your deployment environment.

With hyper-threading, two logical processors do not equal two independent physical cores. Memory bandwidth, cache misses, lock synchronization, and garbage collection can flatten or drop throughput once runnable threads exceed useful CPU capacity.

### 4.2. Estimating the CPU throughput bound

If each event needs an average of `D_CPU` CPU seconds across `C` usable CPUs, ideal event rate is bounded by:

```text
throughputCPU <= C / D_CPU
```

Example: `C = 4`, `D_CPU = 0.020 s/event`:

```text
ideal throughputCPU <= 4 / 0.020 = 200 events/s
```

This is an **estimated CPU ceiling**, before subtracting GC, scheduling, locks, serialization, context switching, co-located processes, or state persistence. To leave burst headroom, never run steadily at 100% of this ceiling. Decide exact headroom from SLAs and live measurements.

## 5. Choosing Concurrency for I/O-Bound Work

An I/O-bound operation may burn a few milliseconds of CPU while waiting tens of milliseconds on network, disk, or databases. While a thread blocks, the CPU sits idle.

Notation:

- `C_time`: average CPU time of one task.
- `W_time`: time the task waits on I/O **without consuming CPU**.
- `P_cpu`: usable CPUs.

An **initial heuristic** for homogeneous blocking-task models is:

```text
concurrencyCandidates ≈ P_cpu × (1 + W_time / C_time)
```

Example: `P_cpu = 4`, `C_time = 20 ms`, `W_time = 80 ms`:

```text
4 × (1 + 80/20) = 20 concurrent workers (estimate)
```

**Never blindly deploy 20 straight from the formula.** It assumes ideal CPU/I/O overlap, stable timings, one blocking thread per task, and **ignores downstream target limits**. If the database only handles 8 concurrent queries effectively or each task holds 20 MiB RAM, spawning 20 threads worsens things.

With async/non-blocking APIs, *in-flight* request count **need not equal thread count**. One event loop can manage many I/O-waiting requests without blocking a thread per request. Therefore separate request limits, connection limits, callback CPU limits, and memory limits.

### 5.1. Little's law for estimating in-flight concurrency

In a steady-state system:

```text
L = λ × R
```

Where:

- `L`: average number of items **inside the measured boundary**.
- `λ`: steady completion/arrival rate (items/second).
- `R`: average residence time inside that boundary (seconds).

To target `70 events/s` when each event takes `0.10 s` from stage entry to completion:

```text
L ≈ 70 × 0.10 = 7 average in-flight tasks
```

Under those conditions, an in-flight limit of 7 sits right on the edge; test 8 or higher if resources allow, then measure. **`L = λR` is a steady-state mean relationship**, not a promise that 7 threads guarantee 70 events/s or that p99 latency stays 100 ms. Queueing, latency variance, and retries drive `R` upward when approaching saturation.

### 5.2. When throughput stops climbing

If raising concurrency from 4 → 8 → 16 yields:

- Almost flat throughput;
- Sharply rising p95/p99 latency;
- Growing connection-pool waits, 429/503s, timeouts, or queue depth;
- Rising CPU throttling, GC, or lock contention;

then you have likely passed the efficient operating point. **Lower concurrency**, throttle intake, tune batching, or scale target capacity instead of piling on more threads.

## 6. Target Resources Are an Independent Constraint

Joining against a product table may query a database for catalog info. Even with spare CPU, concurrent requests remain bounded by:

| Resource | Example constraint | If exceeded |
|---|---|---|
| **DB connection pool** | 16 connections, 4 reserved for other jobs | Pool waits, timeouts, latency spikes |
| **DB server** | Effectively serves ~10 heavy queries at once | Contention, lock/I/O spikes, throughput drop |
| **API quota** | 600 requests/minute, max burst 20 | 429s, retry storms |
| **Sink throughput** | 3,000 rows/second sustained | Backlog, slow flushes, or failures |
| **File descriptors** | Open file/socket limit | File or connection open failures |
| **Network** | Bandwidth/connection limits | I/O waits, packet loss, timeouts |
| **State RAM** | Remaining memory after JVM/GC/queues | OOM, prolonged GC pauses |
| **Partition count** | Only 8 partitions independently readable | Cannot exploit 64 independent consumers in one group |

### 6.1. Never equate connection pool size with "database capacity"

A 32-connection pool does not mean the database runs 32 queries efficiently at once. A connection pool merely caps borrowed connections; **true capacity** depends on queries, indexes, locks, caches, disks, and load from other apps.

Suppose:

```text
Max pool: 16 connections
Reserved for other jobs: 4 connections
Connections allocatable to join step: at most 12
```

`12` is the config ceiling for this step, **not necessarily the optimum**. Running `6` concurrent queries might deliver better throughput/latency if queries contend on I/O. Across multiple running instances, budget total demand **cluster-wide**, rather than letting every instance grab 12.

### 6.2. Rate limits differ from concurrency limits

**Concurrency limit** caps simultaneous in-flight requests. **Rate limit** caps requests dispatched per time window:

```text
API: max 600 requests / minute
    -> 10 requests / second average quota

Concurrency = 5 fails to obey quota if each request
takes 50 ms: client can still fire nearly 100 requests/s.
```

To respect both, pair a **semaphore** bounding active requests with a **token bucket / rate limiter** pacing dispatch rate. Retries must consume budget responsibly, honor `Retry-After` headers when provided, and avoid synchronized worker retries triggering a *thundering herd*.

### 6.3. Multiple constraints together

Suppose measurements show:

| Constraint | Illustrative value |
|---|---|
| Usable CPUs | 4 CPUs |
| CPU time/task | 20 ms |
| I/O wait/task | 80 ms |
| CPU + wait heuristic | ~20 tasks |
| Connection cap for job | 12 |
| Available RAM for in-flight tasks | 96 MiB |
| Average memory/task | 12 MiB |
| RAM ceiling (under measured assumption) | 8 tasks |
| Target throughput | 70 tasks/s |
| Mean non-queued latency | 100 ms |
| Average in-flight per Little's law | ~7 |

**Initial candidate: 8 in-flight tasks**, below ceilings 12 and 20, within the RAM budget, and above the ~7 average in-flight needed to test the target. This **does not prove** 70 tasks/s will be reached: test on real data accounting for queueing, GC, latency jitter, and other pipeline components.

If the target resource only handles 6 concurrent tasks at 100 ms/task, ideal capacity is `6 / 0.10 = 60 tasks/s`. You **cannot** simultaneously enforce cap 6 and expect steady 70 tasks/s without cutting latency, reducing per-request calls, batching/swapping APIs, or scaling target capacity.

## 7. Pragmatic Formula for Picking an Initial Candidate

Combine limits instead of trusting a single formula:

```text
P_candidate = min(
    P_cpu_wait_heuristic,
    P_target_capacity,
    P_memory_budget,
    P_input_partition_limit,
    P_state_or_ordering_limit
)
```

Meaning:

- `P_cpu_wait_heuristic`: from CPU time, wait time, and blocking vs. async nature.
- `P_target_capacity`: DB/API/sink concurrency limits; also enforce **separate rate limits**.
- `P_memory_budget`: memory left after state heap, buffers, caches, checkpoints, GC, and headroom.
- `P_input_partition_limit`: how many data splits can actually run concurrently.
- `P_state_or_ordering_limit`: constraints from keys/partitions needing sequential updates or shared locks.

This gives a **starting test point**, not a throughput theorem. Constraints also interact: adding threads can raise API latency, increasing in-flight count per Little's law, worsening load and memory even further.

### Queued tasks are also a resource

Suppose each queued task holds a 200 KiB payload. A queue of 50,000 tasks eats nearly `9.5 GiB` for payloads alone—before object headers, closures, futures, metadata, and copies. `newFixedThreadPool(8)` uses an unbounded default queue that can **accept huge numbers of tasks** if submission goes unchecked; bound **total outstanding/in-flight work**, not just thread count.

## 8. Backpressure and Bounded Queues

**Backpressure** signals upstream when downstream lacks capacity to accept work at the current rate—unlike dumping events into an unbounded queue and hoping the sink catches up.

A simple model:

```mermaid
flowchart LR
    A[Producer reads input] --> B{In-flight slot free?}
    B -->|Yes| C[Submit task to worker pool]
    B -->|No| D[Wait / pause source polling]
    C --> E[CPU transform]
    E --> F[Semaphore: limit DB/API calls]
    F --> G[Sink / result]
    G --> H[Release slot to producer]
    H --> B
```

Policies when full:

| Policy | How it works | When suitable |
|---|---|---|
| **Block/throttle producer** | Pause submission/reading until a slot frees | All data must be processed and source supports backpressure |
| **Bounded queue + reject** | Return error or refuse new tasks | Upstream has retry protocol; silent drops forbidden |
| **`CallerRunsPolicy`** | Submitting thread runs task itself when pool/queue is full | Can slow producer; check caller locks and deadlock risk |
| **Rate limiter** | Controls request dispatch rate | Useful for API quotas or write QPS |
| **Spill/durable queue** | Offloads backlog to durable storage | When bursts exceed RAM while data must be kept |
| **Drop/sampling** | Discards excess data per contract | Only when business rules allow sample loss |

Never apply `CallerRunsPolicy` blindly inside lock-holding callbacks or latency-critical threads; running tasks on the caller thread extends lock hold times or stalls event loops. With durable queues, still enforce disk quotas and full-disk policies.

### Backpressure must propagate end-to-end

If the producer reads 10,000 events/s, join handles 2,000 events/s, and sink writes 1,500 events/s, intake limits must reflect **sink** capacity. Blocking one stage's queue while an earlier stage keeps filling another unbounded queue only **moves** the memory crisis upstream.

With message brokers, pausing polls or capping unacked messages must obey broker heartbeats and lease APIs. With batch files, delay reading the next chunk. With inbound HTTP, return 429/503 per retry contract; **never** acknowledge receipt before data is persisted or safely recoverable.

## 9. Java 17: Coordinating Bounded Task and Target-Resource Counts

The example below illustrates a batch with a **light CPU normalization step**, a **simulated reference-service I/O wait**, and category-level revenue aggregation.

Three separate limits are enforced:

1. `workerThreads`: executor thread count, e.g., 4.
2. `maxInFlight`: submitted-but-uncollected tasks, e.g., 6; blocks producer when reached.
3. `maxRemoteRequests`: concurrent reference requests, e.g., 2; enforced via `Semaphore`.

Workers never add directly to a shared `HashMap`. Workers return immutable `Contribution`s; **the coordinator thread** collects completions via `CompletionService` and updates the totals map, preventing aggregator races and making totals independent of completion order.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

public class ConcurrencyCapacityDemo {
    record Sale(
            String eventId,
            String category,
            long amountCents,
            int simulatedWaitMillis
    ) {}

    record Contribution(String category, long amountCents) {}

    record Report(long eventCount, Map<String, Long> totals) {
        Report {
            totals = Map.copyOf(totals);
        }

        long totalCents() {
            long total = 0L;
            for (long value : totals.values()) {
                total = Math.addExact(total, value);
            }
            return total;
        }
    }

    // Simulates a reference service with a concurrency quota.
    // Thread.sleep is NOT a real DB call and NOT a benchmark.
    static Contribution transform(
            Sale sale, Semaphore remoteSlots
    ) throws InterruptedException {
        String category = sale.category().trim()
                .toUpperCase(Locale.ROOT);

        remoteSlots.acquire();
        try {
            Thread.sleep(sale.simulatedWaitMillis());
        } finally {
            remoteSlots.release();
        }
        return new Contribution(category, sale.amountCents());
    }

    static void validate(List<Sale> input) {
        Set<String> eventIds = new HashSet<>();
        for (Sale sale : input) {
            if (sale == null || sale.eventId() == null
                    || sale.eventId().isBlank()
                    || sale.category() == null
                    || sale.category().isBlank()
                    || sale.simulatedWaitMillis() < 0) {
                throw new IllegalArgumentException(
                        "Invalid record");
            }
            if (!eventIds.add(sale.eventId())) {
                throw new IllegalArgumentException(
                        "Duplicate eventId: " + sale.eventId());
            }
        }
    }

    static final class Aggregator {
        private final Map<String, Long> totals = new HashMap<>();
        private long count = 0L;

        // Only the coordinator thread calls this method.
        void accept(Contribution contribution) {
            long nextCount = Math.addExact(count, 1L);
            long old = totals.getOrDefault(
                    contribution.category(), 0L);
            long next = Math.addExact(
                    old, contribution.amountCents());
            totals.put(contribution.category(), next);
            count = nextCount;
        }

        Report finish() {
            return new Report(count, totals);
        }
    }

    static Report runBatch(
            List<Sale> input,
            int workerThreads,
            int maxInFlight,
            int maxRemoteRequests
    ) throws InterruptedException, ExecutionException {
        if (workerThreads <= 0 || maxInFlight <= 0
                || maxRemoteRequests <= 0) {
            throw new IllegalArgumentException("Invalid configuration");
        }
        validate(input); // Validate before launching tasks.

        ExecutorService pool =
                Executors.newFixedThreadPool(workerThreads);
        CompletionService<Contribution> completion =
                new ExecutorCompletionService<>(pool);
        Semaphore remoteSlots =
                new Semaphore(maxRemoteRequests);
        Aggregator aggregator = new Aggregator();
        int outstanding = 0;
        boolean success = false;

        try {
            for (Sale sale : input) {
                // Throttle upstream: never keep an unbounded queue.
                if (outstanding == maxInFlight) {
                    aggregator.accept(completion.take().get());
                    outstanding--;
                }

                completion.submit(
                        () -> transform(sale, remoteSlots));
                outstanding++;
            }

            // Collect all remaining admitted tasks before returning report.
            while (outstanding > 0) {
                aggregator.accept(completion.take().get());
                outstanding--;
            }

            success = true;
            return aggregator.finish();
        } finally {
            if (success) {
                pool.shutdown();
            } else {
                pool.shutdownNow();
            }
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Sale> sales = List.of(
                new Sale("E-01", " phone ", 1200, 40),
                new Sale("E-02", "laptop", 2500, 20),
                new Sale("E-03", "PHONE", 300, 60),
                new Sale("E-04", "phone", -100, 10),
                new Sale("E-05", "book", 500, 30)
        );

        Report result = runBatch(
                sales,
                4,  // CPU + waiting worker threads
                6,  // max 6 outstanding tasks
                2   // max 2 simulated concurrent I/O calls
        );

        System.out.println("events=" + result.eventCount());
        System.out.println("totalCents=" + result.totalCents());
        System.out.println(
                "byCategory=" + new TreeMap<>(result.totals()));
    }
}
```

Expected output:

```text
events=5
totalCents=4400
byCategory={BOOK=500, LAPTOP=2500, PHONE=1400}
```

In this example, `Thread.sleep` only simulates **I/O wait duration**; no remote requests happen. Threads may finish out of submission order, yet all `Contribution`s merge on one thread so totals stay accurate for valid inputs, using `Math.addExact` to catch integer overflow.

### 9.1. Why does `maxInFlight` matter?

`Executors.newFixedThreadPool(4)` uses an internal queue that places no small cap on submitted tasks. The `if (outstanding == maxInFlight)` guard ensures **at most 6 submitted-but-uncollected tasks** exist at once; the producer waits for a result before submitting the seventh. Thus pending/running tasks stay bounded **in this example** even though the executor uses an unbounded queue by default.

`CompletionService` collects **whichever task finishes first**, avoiding head-of-line blocking from sequential `Future.get()` calls. Still, a very slow task holds an in-flight slot for a long time; timeouts and cancellation belong in real deployments.

### 9.2. Why use a `Semaphore`?

`maxRemoteRequests = 2` caps concurrent workers inside the simulated reference lookup. Workers waiting for a permit still occupy pool threads. Thus if `maxRemoteRequests` is much smaller than worker count, threads can sit idle waiting on the semaphore; in larger apps consider **acquiring permits prior to task submission**, separating the I/O stage, or using non-blocking async APIs to avoid tying up worker threads.

A semaphore does not replace API **rate limits**, does not bound connections opened by other processes, and does not determine real database capacity.

### 9.3. Example limitations

- Input is a finite `List` checked for unique IDs beforehand; this is not dedup across retries, workers, or multiple sources.
- Amounts assume **a single currency** in uniform cents; `-100` illustrates a valid adjustment under the demo contract.
- `Thread.sleep` does not simulate real CPU/network contention, so **never** use timings from this demo to pick optimal production concurrency.
- If a worker throws, the batch fails and requires retry from a valid boundary; the demo writes no external sinks so no side effects need rollback. Real DBs/APIs need idempotency and transactions.
- `CompletionService.take().get()` can block indefinitely. Production needs deadlines, `poll(timeout)`, I/O timeouts, cancellation, retry caps, and interrupt handling.
- `shutdownNow()` **requests** worker interruption, unable to abort uninterruptible I/O; DB/HTTP clients need timeouts and cancellation support.
- `maxInFlight` caps **task count**, not bytes. If tasks hold huge payloads, also enforce byte/batch memory limits.
- Across multiple JVM instances, each instance holds its own semaphore; total API/DB quota can still be exceeded without a centralized throttler or per-instance budget splits.
- The demo merges on a single thread; for high group cardinality, use keyed partitioning/partial aggregation, a state backend, or contract-valid map merging.

## 10. Concurrency Pitfalls in Java Collections and Stream API

### 10.1. Unsynchronized shared `HashMap`

Unsafe example:

```java
Map<String, Long> totals = new HashMap<>();

sales.parallelStream().forEach(sale -> {
    // Wrong: two tasks can read the same old value and overwrite each other.
    totals.merge(sale.category(), sale.amountCents(),
            Long::sum);
});
```

`HashMap` does not support concurrent writes from multiple threads without synchronization. Even if no exception is thrown, totals can lose updates or corrupt map structure.

### 10.2. Use collectors instead of sharing mutable state

For finite inputs and pure aggregations, `Collectors.groupingBy` and `reducing` let the Stream API manage partial results:

```java
Map<String, Long> totals = sales.parallelStream().collect(
        java.util.stream.Collectors.groupingBy(
                Sale::category,
                java.util.stream.Collectors.reducing(
                        0L,
                        Sale::amountCents,
                        Math::addExact
                )
        )
);
```

This **illustrates reducing shared mutable state**, without claiming `parallelStream()` always beats `stream()`. Collectors and combiners must be valid (side-effect-free, mergeable); watch carefully for rounding, `double`, unstable comparators, or order-dependent results.

### 10.3. `ConcurrentHashMap` does not fix every race

`ConcurrentHashMap` supports concurrent updates per its API (`compute`, `merge`, or `LongAdder` for counters). However:

- Check-then-update sequences across **multiple keys** do not become transactional merely via concurrent maps.
- Summaries read while workers update do not form a globally consistent point-in-time snapshot.
- Keyed state correctness, idempotency, source offsets, and sinks still require separate design.
- Adding threads updating the same **hot key** creates contention; key partitioning or partial aggregation can perform better.

### 10.4. `parallelStream()` is unsuitable for arbitrary I/O

Parallel streams rely on JVM execution machinery—typically the common `ForkJoinPool` and splittable sources—making them poorly suited for thousands of blocking HTTP or database calls. Uncontrolled pooling and concurrency can starve unrelated tasks in the process. Parallel `forEach` makes no encounter-order promises; when output order matters, enforce an explicit sorting contract and weigh `forEachOrdered` overhead.

**Separating pure CPU transformations from blocking I/O** makes measurement and resource limits far clearer than stuffing everything into one `parallelStream()`.

## 11. Avoiding Contention in `groupBy`, Joins, and Keyed State

A pipeline aggregating by `customerId` often sees many events per key. If events for one customer hit multiple threads mutating shared state, choose one of:

1. **Key partitioning:** same `customerId` always hits the same owner/state shard.
2. **Partial aggregation:** each task builds a local map and merges on the coordinator; fits `SUM/COUNT` with valid merges.
3. **Concurrent data structures:** appropriate atomic operations when sharing is genuinely needed.
4. **Single-threaded state owner:** one thread/actor processes updates for each key sequentially.

| Stage | Ordering and state constraints |
|---|---|
| Pure normalize/filter | Parallelizable per record if side-effect-free |
| Exact dedup | Requires unique decision per ID within dedup scope |
| Stream–stream join | Both sides per key must coordinate state and event-time intervals |
| `SUM/COUNT` | Partial-mergeable if same currency, same units, no double-counting |
| `FIRST/LAST` by event time | Needs comparator/tie-breaker; task completion order is not business order |
| Sequential CEP | Same key requires defined logical event order |
| Checkpoints | Needs state and source position aligned at the same boundary |

**More workers never speed up a single hot key.** If a key must update serially in event-time order, splitting that key across tasks changes results; scaling requires proven splittable state/merge algorithms.

## 12. Batch: Choosing Task Count by Unit Size and Target Capacity

In finite batches, split inputs into units:

```text
File A -> parse -> normalize -> partial aggregate -> committed output A
File B -> parse -> normalize -> partial aggregate -> committed output B
File C -> parse -> normalize -> partial aggregate -> committed output C
                            \-> merge committed outputs
```

With 1,000 files, 4 CPUs, and a sink supporting at most 8 concurrent batches, never dump all 1,000 futures into a huge queue. Keep 8–16 units in flight (tuned empirically), admitting the next unit as one completes. Size chunks carefully:

- Too small: scheduling, file-open, and metadata overhead soar.
- Too large: slow individual units, coarse retries, heavy RAM per unit.
- Too skewed: one huge file holds a worker long after others finish.
- Too many concurrent writes: database/object store throttles or stalls.

Batch totals should merge **each committed unit exactly once**. On mid-run crash, unit retries must use idempotent staging/commit without re-adding already-recorded partials into global sums.

Setting `parallelism = file count` fails when files are numerous. Setting `parallelism = core count` is also suboptimal if units spend most of their time waiting on disk/network or hit a tighter downstream cap.

## 13. Streaming: Concurrency, Backpressure, and Data Progress

In streaming, data arrives continuously; you cannot wait for "end of input" to drain queues. Parallelism must coordinate:

- **Source partitions:** a consumer group cannot exploit more independent consumers than assigned partitions; internal threads vary by engine.
- **Keyed state ownership:** matching keys must reach the right state/timer owner.
- **Watermarks:** slow workers/partitions hold back event-time progress and keep window/join state alive longer.
- **Checkpoints:** higher parallelism increases state shards and checkpoint volume; does not automatically grant exactly-once.
- **Backpressure:** when the sink slows, upstream must throttle rather than buffering infinitely in JVM heap.
- **Late events:** faster workers do not alter allowed-lateness contracts; poorly designed pipelines can skew processing-time vs. watermark alignment.

### 13.1. Backlog growth vs. Little's law

If the source steadily emits `λ_in = 5,000 events/s` while the sink drains `λ_out = 4,000 events/s`, backlog ideally grows by `1,000 events/s` until blocked:

```text
After 60 seconds: backlog grows by ~60,000 events
After 10 minutes: backlog grows by ~600,000 events
```

This is **rate-mismatch backlog growth**; do not blindly apply Little's law to an unstable, growing queue. Adding parse workers while the sink stays at 4,000/s will not clear the backlog. Throttle intake, optimize writes, batch sink I/O, or scale target capacity.

### 13.2. Impact of quotas on watermarks

An overloaded worker processes event timestamps slowly; watermarks stall, preventing window and interval-join state cleanup. Over-increasing concurrency can **inflate state instead of shrinking it** via contention and queueing. Track `watermark_lag`, `open_windows`, and `state_bytes` alongside throughput.

## 14. Distributed Processing: Budgeting Across the Entire Cluster

Suppose 6 pipeline instances each configure a 12-connection pool:

```text
6 instances × 12 connections/instance = 72 potential connections
```

If the database only allocates 40 connections to this service, each instance's "safe 12" still causes overload. **Resource limits must be budgeted cluster-wide**, accounting for other services and autoscaling.

### 14.1. Distributing budgets

- Partition connection/QPS budgets across tenants/instances, or use a shared gateway/rate limiter.
- Adjust concurrency under autoscaling so new pods do not claim the full quota independently.
- Measure key distribution; consider repartitioning/shuffling rather than just adding nodes.
- Cap in-flight tasks/bytes and retry rates per tier.
- Reserve headroom for sources/sinks and operational tasks like checkpoints and compaction.
- Monitor effective throughput at the target, not just active thread count.

### 14.2. Preserving results when scaling workers

With overflow-checked integer `SUM/COUNT` over disjoint partials, per-key merges stay independent of task order. However, for:

- `double`: different summation orders drift due to floating-point rounding;
- `BigDecimal`: rounding per partial can differ from final rounding;
- `COUNT(DISTINCT)`: never sum distinct counts across overlapping partitions;
- `FIRST/LAST`: requires logical ordering;
- `TOP-K`: needs comparators and tie-breakers;
- dedup/join/CEP: requires keyed state or transactional coordination;

increasing parallelism breaks results unless algorithmic contracts are respected.

## 15. Choosing Task Counts via Controlled Experiments

### 15.1. Representative test workloads

Never tune on one lightweight sample and deploy to production. Test at least:

1. Many small records, mostly CPU-bound computation.
2. Slow, high-variance p95/p99 I/O with timeouts.
3. A few hot keys alongside uniformly spread remaining keys.
4. Large reference tables causing cache misses or high join fan-out.
5. Sinks hitting real quotas and connection caps.
6. Retries, 429/503s, database locks, and transient source disconnects.
7. Data corrections, duplicates, and windows verifying replay consistency.

### 15.2. Stepping concurrency up gradually

Sweep `1 → 2 → 4 → 8 → 12 → 16` in-flight tasks over **identical data and controlled infrastructure**. At steady state for each step, measure:

| Metric | Question |
|---|---|
| `throughput_records_per_second` | Did actual output rate rise? |
| `cpu_utilization` / `cpu_throttling` | Is CPU near ceiling or quota-throttled? |
| `p50/p95/p99_end_to_end_latency` | Did tail latency degrade when adding tasks? |
| `connection_pool_wait` | Are tasks waiting on the pool or executing in DB? |
| `api_429_503` / `timeout_rate` | Is the target rejecting requests? |
| `inflight_tasks` / `queue_depth` | Is backlog accumulating? |
| `heap_used` / `gc_pause` | Are memory and GC spiking abnormally? |
| `sink_commit_latency` / `write_qps` | What is the sink's true sustainable rate? |
| `checkpoint_duration` / `state_bytes` | Is streaming recovery degrading? |
| `watermark_lag` | Is window/state eviction falling behind? |
| `reconciliation_diff` | Do results stay accurate as concurrency shifts? |

**Select the configuration meeting objectives and constraints**—such as peak throughput with p99 within SLA and CPU/DB headroom—never blindly picking max throughput while timeouts climb or state breaks.

### 15.3. Separate service time from queueing time

Total latency of a task:

```text
endToEndLatency
  = waitInInputQueue
  + waitForExecutor
  + CPU/service work
  + waitForDBOrAPI
  + waitForSink
  + retry/backoff (if any)
```

If raising concurrency inflates `waitForDBOrAPI` and `retry/backoff`, in-flight count rises with zero throughput gain. Never feed **latency measured under overload** straight into Little's law to justify adding more threads: that triggers an overload death spiral.

## 16. Timeouts, Retries, and Failure Policies

A concurrent pipeline must bound **multiple dimensions together**:

- Connection, request, and transaction timeouts to DB/API;
- Overall job deadlines to avoid hanging forever;
- Retry counts, backoff, and jitter;
- Outstanding task counts and target request counts;
- Pending data volume in bytes;
- Concurrent running jobs/checkpoints;
- Cluster-wide total quotas.

A timeout does not mean the request produced zero side effects. When writing payments, transactions, or notifications, retries are safe only if the target supports **idempotency keys**, dedup, or transactions. Raising `maxInFlight` during timeouts can trigger a retry storm.

**Circuit breakers** temporarily trip calls to failing targets; **bulkheads** isolate resources per business group so one slow target cannot starve all threads/connections. These protect availability, yet never replace persisting and reconciling rejected tasks.

## 17. Verifying Correctness When Varying Concurrency

### 17.1. Invariants for the Java example

For the demo dataset:

```text
Valid input: 5 unique eventIds
PHONE: 1200 + 300 - 100 = 1400 cents
LAPTOP:                  2500 cents
BOOK:                     500 cents
Total:                   4400 cents
```

Run `runBatch` with:

```text
(workers=1, maxInFlight=1, remote=1)
(workers=2, maxInFlight=3, remote=1)
(workers=4, maxInFlight=6, remote=2)
(workers=8, maxInFlight=12, remote=3)
```

**Expectation:** every configuration yields `eventCount=5` and identical `Map<category,totalCents>`. Completion order can vary; monetary totals and row counts must never differ. Across multiple currencies, include currency in the grouping key before checking totals.

### 17.2. Required test cases

| Case | Expectation |
|---|---|
| `maxInFlight < workerThreads` | Outstanding count never exceeds `maxInFlight` |
| `maxRemoteRequests = 1` | Never more than one concurrent I/O inside guarded section |
| 1, 2, 4, 8 workers on same input | Identical multiset/contributions and aggregates |
| Earlier task slower than later ones | `CompletionService` collects cleanly regardless of order |
| One task throws exception | Batch fails and never publishes fake complete results |
| Interrupted worker | Permits released and retries obey contract |
| Pool shuts down with pending tasks | Never silently drops tasks treated as committed |
| Queue hits ceiling | Upstream blocks/rejects per contract |
| Low API rate limit despite small concurrency | Separate rate limiter keeps QPS within quota |
| Multiple running instances | Total connections/QPS stay within cluster budget |
| Hot key dominates events | Zero lost updates; measure contention and skew |
| Retry with same `eventId` | Dedup/idempotency avoids adding twice |
| One-to-many join output | Verifies business fan-out and cardinality |
| `SUM(long)` overflows | Caught via `Math.addExact` |
| Out-of-order event time, windows/CEP | Accurate under watermarks and ordering rules |
| Restart after checkpoint | State, source position, and sink stay consistent |

### 17.3. Testing for races and lost updates

A race condition can pass a thousand runs before failing. Therefore never test once on tiny inputs:

- Increase event volumes and duplicate keys;
- Randomize task wait durations to force varied completion orders;
- Repeat identical workloads across multiple concurrency levels;
- Compare against a trusted **sequential baseline** per key and multiset;
- Test failures/recovery and idempotent sinks;
- Use thread/lock/heap profiling tools when needed.

Where multiple records share an `eventId`, distinguish re-sent deliveries from valid revision amendments. Never blindly drop all duplicate IDs if business rules permit updates.

## 18. Practice Exercises

**Exercise 1 — CPU-bound.** A worker has 6 usable CPUs, and parsing is nearly 100% CPU. Pick initial test configs and explain why 60 threads do not equal 60 cores.

**Exercise 2 — I/O heuristic.** With `P_cpu=4`, 15 ms CPU/task, and 45 ms I/O wait, compute the heuristic concurrency. If the DB only allows 6 connections and queries contend past 4 concurrent requests, should you deploy the heuristic number?

**Exercise 3 — Little's law.** Targeting 120 requests/s when each request stays in the stage 75 ms at steady state, compute average in-flight count; explain why that number is not a guaranteed executor size to meet SLA.

**Exercise 4 — Memory.** With 256 MiB for in-flight payloads, average task usage is 10 MiB while p99 is 30 MiB. Why is `256/10` risky? Design a byte budget or headroom rule protecting RAM.

**Exercise 5 — Rate vs. concurrency.** An API enforces 300 requests/minute at p50 latency 20 ms. With 3 concurrent requests, can quota still be breached? Propose pairing a token bucket with a semaphore.

**Exercise 6 — Java code.** Run `ConcurrencyCapacityDemo` with 1, 2, 4, and 8 workers; reconcile sums and event counts. Add an `AtomicInteger` measuring peak concurrent remote calls to prove it never exceeds `maxRemoteRequests`.

**Exercise 7 — Shared state.** Identify the race in `HashMap.merge` inside `parallelStream().forEach`. Propose two fixes: stateless collectors and keyed owners / proper concurrent maps.

**Exercise 8 — Ordered outputs.** A job must emit records in event-time order, yet `CompletionService` returns tasks in completion order. How do you preserve parallelism while emitting in comparator/tie-breaker order?

**Exercise 9 — Backpressure.** Source emits 8,000 events/s while sink commits 5,000 events/s for five minutes. Estimate backlog growth without throttling. Should you add more parse threads upstream of the sink?

**Exercise 10 — Database pool.** Five instances each have 10 connections while the DB grants 35 connections total to the job. Design budget allocation and handle autoscaling to 8 instances.

**Exercise 11 — Hot key.** One customer accounts for 70% of events and updates must preserve order. Will scaling workers from 8 to 64 solve the hot key? Propose safe algorithmic/partitioning adjustments.

**Exercise 12 — Windows and checkpoints.** A streaming task holds state for hundreds of windows while watermarks lag behind a stalled partition. Why can higher concurrency bloat checkpoints and state? Pick metrics to verify.

**Exercise 13 — Retries.** An API received a write request, then the client timed out before receiving the response. If 20 workers retry immediately, what is the hazard? Design idempotency keys, backoff, and total retry caps.

**Exercise 14 — Correct baseline.** Run single-threaded and 16-threaded batches on identical deduplicated multi-currency data with many-to-many joins and correction records. Describe reconciliation beyond row counts—by composite keys, currencies, and versions.

### Hints for Exercises 2 and 3

For Exercise 2:

```text
4 × (1 + 45/15) = 16 tasks (initial heuristic)
```

Yet the job's connection cap is 6 and the database contends past ~4 queries; **testing around 4 or lower** makes far more sense than configuring 16 concurrent database queries.

For Exercise 3:

```text
L = 120 requests/s × 0.075 s = 9 average in-flight requests
```

This is strictly a steady-state mean within the measured boundary; you still must test queueing, latency jitter, and target capacity.

## 19. Common Mistakes

1. **Equating thread count with CPU count.** Threads waiting on I/O behave differently from threads saturating CPU.
2. **Raising concurrency just because throughput is low.** The bottleneck may be the sink, DB, or hot keys.
3. **Using physical host cores instead of container CPU quotas.** Leads to oversubscription and CPU throttling.
4. **Treating `C×(1+W/C)` as a final answer.** Ignores target limits, RAM, and latency variance.
5. **Bounding executor threads while leaving queues unbounded.** Backlog eats memory and masks overload.
6. **Treating connection pool size as database capacity.** Real capacity depends on contention, I/O, and competing load.
7. **Confusing rate limits with concurrency limits.** Low concurrency can still breach QPS quotas.
8. **Failing to budget cluster-wide.** Multiple pods together blow past shared quotas.
9. **Mutating shared `HashMap`s across threads without synchronization.** Lost updates or corrupted state.
10. **Using `parallelStream()` for long blocking remote I/O.** Hard to bound pools and starves other work.
11. **Spreading an order-sensitive key across multiple workers.** Breaks dedup, CEP, windows, and aggregates.
12. **Retrying infinitely when backends overload.** Retry storms deepen outages.
13. **Reading messages faster while committing offsets early.** Risks data loss on crash.
14. **Measuring only mean throughput, ignoring p99 and queues.** Hides exploding latency under load.
15. **Ignoring checkpoints/state when scaling streaming.** Higher parallelism does not automatically clear state faster.
16. **Verifying only total counts without per-key and per-currency checks.** Races and fan-out still skew numbers.

## 20. Summary

**The right task count balances CPU, I/O wait, target resources, and correctness requirements.** For CPU-bound stages, start probing around usable CPUs; for blocking I/O, more tasks than cores may help, yet the CPU/wait heuristic is only a candidate. Use Little's law to estimate steady-state in-flight work, then cap further by connection pools, API rates, sink throughput, RAM, partitions, and keyed state.

In **DATA_PROCESSING**, bound **threads, in-flight tasks, and queues**, apply backpressure when downstream saturates, and eliminate unsafe shared mutable state. Java Collections / Stream API simplify transforms and aggregations, while dedup, joins, windows, checkpoints, and sink commits demand explicit protection. Finally, measure throughput, p95/p99 latency, CPU quota, GC, queues, state, and reconciliation as concurrency changes. The best configuration is not the one with the most threads, but the one **meeting SLAs within resource limits while keeping data right across parallelism, retries, and recovery**.
