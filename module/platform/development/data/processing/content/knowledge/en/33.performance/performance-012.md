# Avoiding Optimizations on One Stage That Overload the Next Stage

## 1. A pipeline sped up in the middle can still slow down at the end

In **DATA_PROCESSING**, data flows through multiple stages: source reading, normalization, filtering, transformation, joining, grouping, aggregation, and writing results. These may be implemented with Java Collections, the Stream API, or batch, streaming, and distributed engines. Each stage has its own serving capacity and resource limits.

A common performance mistake is making stage A twice as fast without checking stage B, which receives A's output. When A pushes more data than B can handle, queues grow, latency rises, memory fills up, checkpoints stretch, or the sink saturates. Speeding up A in isolation may **not improve end-to-end throughput** and can even destabilize the system.

Example revenue-calculation pipeline:

```text
Event source
     |
     v
[Read/parse] --> [Normalize/filter] --> [Join] --> [Group/Aggregate] --> [Write DB]
                    CPU                lookup        state/memory          I/O
```

Suppose the source emits 24,000 events/second and each stage's capacity is expressed in **identical input-events/second units** (an illustrative model assuming no dropped data and 1:1 row cardinality in joins):

| Stage | Capacity before optimization | Capacity after join optimization |
|---|---:|---:|
| Read/parse | 30,000/s | 30,000/s |
| Normalize/filter | 30,000/s | 30,000/s |
| Join | **12,000/s** | **28,000/s** |
| Group/Aggregate | 18,000/s | 18,000/s |
| Write target, in input units | 20,000/s | 20,000/s |
| **Max sustainable pipeline throughput** | **12,000/s** | **18,000/s** |

After speeding up the join, overall limit rises from 12,000 to 18,000/s. However, the source still emits 24,000/s: the aggregate stage is now the bottleneck. If join ingests and forwards 24,000/s, the queue before aggregate grows by roughly **6,000 events per second**. A 90,000-event queue fills in roughly **15 seconds** if initially empty at constant rates. Beyond that, the system must throttle, buffer elsewhere, or apply overload policies.

**Lesson:** evaluate optimizations across the entire path and long-term sustainability, not just nanoseconds shaved off a single `map()` call.

### Learning objectives

- Distinguish **per-stage capacity** from **end-to-end throughput**.
- Estimate queue growth, locate bottlenecks, and identify newly shifted bottlenecks after optimization.
- Choose throttling mechanisms: bounded queues, backpressure, concurrency caps, rate limiting, and proper batching.
- Measure effects on latency, memory, CPU, I/O, state, errors, and data correctness.
- Design Java and batch/streaming/distributed tests so local optimizations never harm the pipeline.

## 2. Understanding capacity, flow rates, and units properly

Key terms:

| Term | Meaning | Example |
|---|---|---|
| `arrival rate (\lambda)` | Rate work arrives at a stage | 24,000 events/s |
| `service capacity (\mu)` | Max rate a stage can sustainably finish under measured conditions | 18,000 events/s |
| `throughput` | Rate of **actually completed** output | 17,600 events/s |
| `utilization (\rho)` | Load-to-capacity ratio, `\lambda / \mu` in a simple model | 0.9, i.e., 90% |
| `queue depth` | Number of waiting work items | 90,000 events |
| `queue wait` | Time from queue entry until processing starts | 800 ms |
| `end-to-end latency` | Time from defined source milestone until target output takes effect | p95 = 2 s |
| `backpressure` | Signal/pressure causing sources or earlier stages to slow down | `put()` blocks when queue is full |

A sequential multi-stage pipeline has approximate capacity:

\[
T_{\text{pipeline}} \leq \min(T_1,T_2,\ldots,T_n)
\]

**Apply directly only when all `T_i` share the same work unit and stages do not alter item counts.** That was a key assumption in the opening example. In real systems:

- `filter` shrinks record counts.
- `flatMap` or one-to-many joins can multiply record counts.
- `groupBy` reduces many events into fewer groups yet performs many state updates.
- Sinks may be measured in transactions/s, bytes/s, or group updates/s instead of raw events/s.

Therefore, measure **both input and output rates per stage** alongside cardinality ratios. For instance, a join with fan-out 3 emits 30,000 joined rows from 10,000 input rows per second. If aggregate handles 20,000 joined rows/s, it is already overloaded even though upstream emits only 10,000 input events/s.

### 2.1. Calculating backlog by hand

During a roughly steady input interval where `\lambda > \mu`, backlog grows approximately by:

\[
\Delta Q = (\lambda-\mu)\Delta t
\]

For example, an upstream stage emits 15,000 rows/s while the next stage handles 10,000 rows/s. After 20 seconds, the queue grows by:

\[
(15{,}000 - 10{,}000) \times 20 = 100{,}000 \text{ rows}
\]

If the queue is capped at 50,000 rows, estimated time to fill from empty is:

\[
t_{\text{fill}} \approx \frac{50{,}000}{15{,}000-10{,}000}
= 10 \text{ seconds}
\]

These formulas are simple flow-balance models ignoring bursts, rate swings, retries, and variable service times. With bounded queues, **never assume producers keep pushing forever**: once full, the system blocks, rejects, overwrites, spills, or drops data depending on design.

### 2.2. Queues buffer bursts temporarily; they do not add capacity

Enlarging a queue from 50,000 to 500,000 absorbs a brief burst, yet if input **persistently exceeds capacity**, the queue still fills eventually. Huge queues also mask bottlenecks for a while and push p99 latency very high.

**Little's Law** for steady state:

\[
L = \lambda_{\text{effective}} \times W
\]

Where `L` is average work items in the measured system, `\lambda_{\text{effective}}` is average completion throughput, and `W` is average residence time. Never apply this steady-state law when backlog grows unboundedly. For example, if a system completes 5,000 events/s steadily with 10,000 events queued/in-progress on average, residence time in that scope is roughly 2 seconds.

As `\rho` approaches 1, service-time variance and arrival jitter cause sharp queue growth even when `\lambda < \mu`. Sizing capacity "just equal" to peak load leaves no margin for short bursts, GC, checkpoints, or transient glitches.

## 3. Seeing where a local optimization pushes load

Suppose `normalize()` is optimized from 6 microseconds down to 2 microseconds per record. Function benchmarks look great, yet:

1. The normalizer forwards events to the join faster.
2. Join reference lookups against a database or state store must work harder.
3. Concurrent connections and database queues climb.
4. End-to-end latency increases even though normalizer CPU fell.
5. Timeout retries add secondary load onto the database, amplifying the problem.

Measuring one stage while ignoring downstream misses this chain reaction.

### 3.1. Impact diagram of local optimization

```mermaid
flowchart LR
    A["Faster normalizer"] --> B["Arrival rate at Join rises"]
    B --> C{"Do Join/Sink keep up?"}
    C -->|Yes| D["End-to-end throughput can rise"]
    C -->|No| E["Queues, lag, and p99 climb"]
    E --> F["Backpressure or contract-based rejection"]
    F --> G["Adjust rates, concurrency, or downstream capacity"]
```

Observe **CPU, load, queues, and latency** both upstream and downstream of the optimized point. When the bottleneck shifts from A to B, the proper conclusion is "A's capacity improved; now balance B to hit end-to-end goals"—not assuming the optimization failed.

### 3.2. Common warning signs

| Observation after change | Hypothesis to check |
|---|---|
| Stage A throughput climbs, final output unchanged | Downstream is already the bottleneck |
| Queue after A grows steadily, p99 latency climbs | Arrival rate exceeds service capacity |
| Stage A CPU drops, Stage B CPU hits ceiling | Load shifted onto B |
| Database timeouts rise | Connection or I/O capacity exceeded; retries growing |
| Heap grows and GC pauses lengthen | Buffers, objects, or state accumulating |
| Aggregated output corrupts as concurrency rises | Race conditions, non-atomic updates, replays/duplicates |
| One partition lags while others sit idle | Skew or hot keys |
| Input rate drops because producer blocks | Backpressure is working; judge by completed output |
| Batch runs faster yet sink commits slow down | Batch/transaction too big or sink serializing |

These signs guide investigation. Measure them over identical time windows and definitions rather than concluding from one isolated chart.

## 4. Balancing across stages

### 4.1. Start with real data and flow rates

Build a table for every stage:

| Stage | Input rate | Output rate | Intermediate size | Processing time | Queue/lag | Limit |
|---|---|---|---|---|---|---|
| Parse/normalize | events/s | post-filter events/s | bytes/event | p50/p95/p99 | input queue | CPU/GC |
| Join | rows/s | post-join rows/s | fan-out, bytes/row | lookup time | pending lookups | connections/IO |
| Group/window | rows/s | updates/s | key count/state bytes | update latency | pending events | heap/state store |
| Sink | updates/s | committed/s | bytes/batch | commit latency | pending writes | TPS/IO/network |

Never compare `committed transactions/s` directly against `raw events/s` when a transaction commits a batch or one output summarizes many events. Reconcile rows and bytes at boundaries and log `output/input` ratios.

### 4.2. Pace rates instead of blindly enlarging buffers

Core mechanisms:

| Mechanism | Effect | Limits or risks |
|---|---|---|
| **Bounded queue** | Caps waiting items, prevents runaway heap growth | Must define full-queue behavior |
| **Backpressure** | Slows producers to match consumer speed | Can propagate back to source, growing upstream lag |
| **Rate limiting** | Keeps arrival rate within measured limits | Thresholds must account for bursts and capacity shifts |
| **Concurrency limits** | Caps concurrent downstream tasks/connections | Too low underutilizes resources; too high causes contention |
| **Micro-batching** | Cuts fixed per-I/O or per-commit cost | Large batches raise latency, buffering, and retry scope |
| **Pre-aggregation** | Shrinks records shipped/written | Valid only when operations and semantics permit |
| **Load shedding** | Drops lower-priority work to protect core paths | Valid only if contract permits loss/rejection and counts it |
| **Bounded retries** | Recovers transient errors with backoff/jitter | Aggressive retries worsen downstream congestion |
| **Scale downstream** | Raises bottleneck stage capacity | Limited by hot keys, DB, network, ordering, and budget |

**No single mechanism fits every source.** HTTP producers can receive overload codes asking for retries; brokers can pause consumption to keep backlogs durable; batch jobs can lower concurrency or split batches. Decide explicitly where data sits and what retention limits apply when a source cannot slow down.

### 4.3. Sizing queues for concrete targets

Suppose a downstream stage handles at most 2,000 events/s and receives a 3,000 events/s burst for 5 seconds. Backlog grows by roughly:

\[
(3{,}000 - 2{,}000) \times 5 = 5{,}000 \text{ events}
\]

A 5,000-record minimum queue holds the excess **only in an ideal model** starting empty; real systems must also account for byte size, jitter, checkpoint times, and variance. If business rules cap wait latency at 1 second, a 5,000-record queue ahead of a 2,000/s consumer already imposes ~2.5 seconds of queue delay on the last item.

Size queues around **both memory and latency**, not merely "big enough never to overflow." A queue holding 5,000 × 4 KB payloads already holds ~20 MB of raw payload bytes; objects, metadata, and overhead push heap higher.

### 4.4. Matching concurrency to downstream capacity

Suppose a sink takes ~40 ms per request and must sustain 500 requests/s. Relating in-flight requests, throughput, and service time gives an ideal concurrency around:

\[
500 \times 0.040 = 20
\]

20 is a **starting estimate** under steady state; it does not automatically guarantee 500 requests/s. Factor in latency variance, connection pools, rate limits, p99, and wait times, then validate with load tests. Pushing concurrency to 200 can stall the sink via connection contention, locks, or I/O, actually lowering completed throughput.

## 5. Java 17 example: bounded queues creating backpressure

A common implementation bug is reading all records, calling `CompletableFuture.runAsync(...)`, or spawning unbounded write tasks **without capping waiting tasks**. When downstream slows, memory fills with queued tasks, lambdas, and intermediate payloads.

The example below simulates a simple pipeline: **fast parsing → slow sink**. `ThreadPoolExecutor` uses 2 workers and a 16-task queue. `CallerRunsPolicy` executes tasks on the submitting thread when pool and queue are full, naturally throttling upstream. This illustrates **in-JVM backpressure**, not a universal distributed strategy.

```java
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;

public class BoundedStageDemo {
    record RawEvent(long id, String amountText) {}
    record NormalizedEvent(long id, long amountCents) {}

    static NormalizedEvent normalize(RawEvent raw) {
        long amount = Long.parseLong(raw.amountText().trim());
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount: " + raw.id());
        }
        return new NormalizedEvent(raw.id(), amount);
    }

    public static void main(String[] args) throws InterruptedException {
        final int inputCount = 200;
        AtomicLong committed = new AtomicLong();
        AtomicLong committedSumCents = new AtomicLong();
        AtomicReference<Throwable> firstFailure = new AtomicReference<>();

        ThreadPoolExecutor sinkPool = new ThreadPoolExecutor(
                2, 2,
                0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(16),
                new ThreadPoolExecutor.CallerRunsPolicy());

        int submitted = 0;
        long start = System.nanoTime();

        try {
            for (int i = 0; i < inputCount; i++) {
                if (firstFailure.get() != null) {
                    break;
                }

                // Avoid pre-building a large List holding all 200 records.
                RawEvent raw = new RawEvent(i,
                        Long.toString(1 + (i % 10)));
                NormalizedEvent event = normalize(raw);

                // When pool and queue are full, CallerRunsPolicy executes
                // work on the submitting thread, throttling the submit loop.
                sinkPool.execute(() -> {
                    try {
                        // Simulate 5 ms I/O, not a real DB benchmark.
                        Thread.sleep(5);
                        committedSumCents.accumulateAndGet(
                                event.amountCents(), Math::addExact);
                        committed.incrementAndGet();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        firstFailure.compareAndSet(null, ex);
                    } catch (RuntimeException ex) {
                        firstFailure.compareAndSet(null, ex);
                    }
                });
                submitted++;
            }
        } finally {
            // Stop accepting new tasks; finish already-accepted tasks.
            sinkPool.shutdown();
        }

        try {
            if (!sinkPool.awaitTermination(30, TimeUnit.SECONDS)) {
                sinkPool.shutdownNow();
                throw new IllegalStateException("Sink did not finish");
            }
        } catch (InterruptedException ex) {
            sinkPool.shutdownNow();
            Thread.currentThread().interrupt();
            throw ex;
        }

        if (firstFailure.get() != null) {
            throw new IllegalStateException("Sink stage failed",
                    firstFailure.get());
        }

        // 20 cycles of values 1..10: 20 * (1+...+10) = 1100.
        if (submitted != inputCount
                || committed.get() != 200
                || committedSumCents.get() != 1_100) {
            throw new AssertionError("Count or sum mismatch");
        }

        double seconds = (System.nanoTime() - start) / 1e9;
        System.out.printf(Locale.ROOT,
                "PASS committed=%d sum=%d elapsed=%.3fs%n",
                committed.get(), committedSumCents.get(), seconds);
    }
}
```

### What the example demonstrates

1. `ArrayBlockingQueue<>(16)` places an explicit cap on queued executor work.
2. When **both workers are busy and the queue is full**, `CallerRunsPolicy` forces the record-producing loop to run a sink task itself, throttling submission rate.
3. `shutdown()` and `awaitTermination()` ensure all accepted tasks finish before checking counts and sums.
4. Verifying `committed == 200` and `sum == 1100` catches dropped records or miscalculations rather than checking runtime alone.
5. `firstFailure` surfaces worker errors back to main. Real pipelines must also log failed event IDs and handle retries, deduplication, or quarantine per contract.
6. Tasks can run on the caller thread, so active execution cannot be inferred strictly from `sinkPool.getActiveCount()`. When measuring load, observe caller time too.

**Limitations of the example:**

- `Thread.sleep(5)` only simulates a slow sink; it does not measure real database capacity.
- `CallerRunsPolicy` is **unsuitable when the submitting thread must never block**, such as fast-response event loops or producers holding locks (risking deadlocks). For those architectures, choose another throttling mechanism.
- Once the executor is `shutdown`, `CallerRunsPolicy` may not run rejected tasks; never rely on it to accept tasks post-shutdown. The example submits only while the executor is active.
- The example has no retries or replay. Production systems must define at-most-once, at-least-once, or exactly-once guarantees at meaningful boundaries, along with sink idempotency.
- `AtomicLong` protects simple counters and sums in memory; it does not make database side effects an atomic transaction.

In practice, swap the mock sink for a real adapter, then measure queue size, wait times, submit/commit rates, and end-to-end latency. Next, test raising `sinkPool` from 2 to 4 threads: treat throughput as improved only when **the sink actually completes faster while staying within error and latency budgets**.

## 6. Tuning concurrency and the Stream API without shifting bottlenecks

### 6.1. Batch pipelines with Java Collections/Streams

"Readable" code can allocate multiple intermediate collections:

```java
List<Normalized> normalized = raw.stream()
        .map(this::normalize).toList();

List<Normalized> valid = normalized.stream()
        .filter(this::isValid).toList();

Map<String, Long> totals = valid.stream()
        .collect(Collectors.groupingBy(
                Normalized::customerId,
                Collectors.summingLong(Normalized::amountCents)));
```

This is **conceptual code**: `Normalized`, `raw`, and the methods are application-defined. With tens of millions of source records, `normalized` and `valid` pin huge reference/object lists while `groupingBy` retains per-key state.

Operations can be fused into one stream to cut materialization:

```java
Map<String, Long> totals = raw.stream()
        .map(this::normalize)
        .filter(this::isValid)
        .collect(Collectors.groupingBy(
                Normalized::customerId,
                Collectors.summingLong(Normalized::amountCents)));
```

Yet **fusing the Stream API does not fix every bottleneck**:

- `raw` might still be a giant `List` loaded into heap.
- `groupingBy` may still retain state for huge key counts.
- Slow lookups/joins and sinks do not speed up just because intermediate lists disappeared.
- Continuous batch volumes may require iterators/chunks, disk spills, persistence, and explicit resource bounds.

Choose an implementation only after measuring memory, GC, throughput, and verifying correctness on shared fixtures.

### 6.2. Be careful when switching to `parallelStream()`

`parallelStream()` can raise throughput for sufficiently heavy, independent CPU-bound work; it adds zero capacity to shared downstreams. When multiple tasks hit a bounded DB connection pool concurrently, parallelism can raise wait times. Furthermore:

- Avoid unsynchronized side effects on plain `HashMap`s in parallel pipelines.
- Verify associativity of reductions and `Collector` semantics.
- Separate CPU transform time from blocking I/O wait time.
- Ensure record-order independence when execution may reorder elements.
- If using a custom `ForkJoinPool` or executor, bound threads and avoid starving unrelated work.

A throughput improvement is valid only when system-wide output rises toward targets while p95/p99 and error rates stay within budget.

### 6.3. Joins and fan-out can turn downstream into the bottleneck

A source emits 10,000 orders/s. If each order matches 3 order lines on average, the join emits 30,000 rows/s. If the aggregate stage handles only 20,000 rows/s, capacity or processing shape must change; speeding the join up from 15,000 to 30,000 rows/s without upgrading aggregate merely builds queues.

Fixes may include checking keys and cardinality, pre-aggregating per order where valid, batching, or scaling aggregate capacity. Dropping fan-out improperly (e.g., discarding order lines) **corrupts revenue**. Optimizations must preserve semantics and data grain.

## 7. Streaming and distributed processing: how does backpressure propagate?

### 7.1. Streaming: source, broker, worker, and sink

A streaming pipeline typically contains several buffering layers:

```text
Producer -> Broker/Log -> Consumer -> Window state -> Sink
                ^           ^            ^            ^
            retention      lag          state        commit
```

When the sink lags behind incoming event rate:

1. The sink write queue begins growing.
2. Once bounded queues fill, window processing stalls waiting.
3. Consumers poll fewer records; broker lag grows.
4. Producers slow down only if throttled or capped at source/broker; never assume backpressure automatically blocks external producers.

The system may remain **memory-stable** by buffering backlog in a durable broker while still violating end-to-end latency SLAs. Track lag, delay, retention limits, and post-burst recovery.

**Hand calculation example:** source emits 12,000 events/s, sink accepts 8,000 events/s for 5 minutes. With zero drops, backlog grows by:

\[
(12{,}000-8{,}000)\times300=1{,}200{,}000\ \text{events}
\]

Once the source drops to 4,000 events/s and sink capacity stays 8,000/s, net drain rate is 4,000/s. Theoretical time to drain all 1,200,000 events is **300 seconds (5 minutes)**, assuming zero errors, no other throttling, and continuous processing.

**Watermarks and windows:** throttling consumers delays events in processing time without changing their underlying **event time**. Test window outputs with late arrivals, updates, and watermark/retraction rules rather than equating "high speed" with "accurate results."

### 7.2. Distributed: adding workers does not automatically split hot keys

If 80% of events share one `customer_id`, key-hash partitioning funnels most load onto a single worker. Scaling workers from 4 to 16 without changing partitioning still fails to split that single key.

Options to evaluate:

- **Local pre-aggregation:** compute subtotals before shuffle when aggregations are associative, shrinking bytes and state updates.
- **Salting / two-stage aggregation:** split one hot key across sub-keys then merge; ensure ordering and semantics hold.
- **Adjusting partitioning and input distribution:** reduce skew while keeping required ordering guarantees.
- **Bounding state:** set TTLs or windows per business rules, never arbitrarily evicting state just to shrink heap.
- **Per-worker monitoring:** watch input rate, CPU, queues, state bytes, spills, and p99—not just cluster averages.

Note that `sum` and `count` (across disjoint partitions) merge via addition; `average` must track `(sum, count)`; `countDistinct` cannot simply sum local distinct counts if the same ID appears in multiple partitions. Every distributed optimization must be reconciled against standard aggregation results.

## 8. Retries, errors, and duplicates also create downstream load

When a sink overloads, timeouts rise. If every failed request retries immediately, downstream can receive an **effective request rate higher than fresh source traffic**.

For example, source emits 10,000 events/s and 20% time out; retrying each failure once lifts generated attempts toward 12,000/s in a simple model assuming retries succeed. If retries also fail, attempt rates climb even higher.

Practical rules:

- Cap retry attempts and total retry duration; use exponential backoff with jitter to avoid synchronized retry waves.
- Retry only classified transient errors; route malformed schemas to dead-letter/quarantine channels.
- Attach idempotency keys so sinks do not double-write when an original request succeeded despite a lost response.
- Measure `attempts/s`, `unique_events/s`, `committed/s`, and retry rate separately.
- Handle oversized batch failures cleanly: one failing batch must never spin in an infinite retry loop.

Circuit breakers or bulkheads can isolate failing downstreams, yet still require rules for storing, rejecting, or recovering events matching the system's data-loss guarantees.

## 9. Measuring success via end-to-end SLOs and correctness

### 9.1. Minimum metrics per stage

| Monitoring layer | Measurements | Meaning |
|---|---|---|
| Source | `input_events/s`, bytes/s, burst peak | Actual offered load |
| Each stage | `in/s`, `out/s`, p95/p99 service time | Identifies fast producers vs. slow consumers |
| Queues | depth, oldest age, enqueue wait, drops | Spots backlogs and delays |
| Consumer/sink | committed/s, DB pool wait, transaction latency | Evaluates completion capacity |
| Resources | CPU, heap, GC, I/O, state, spills | Separates CPU, memory, and I/O bottlenecks |
| Quality | valid/rejected records, distinct IDs, sums, join fan-out | Safeguards results |
| Latency | end-to-end p50/p95/p99, time-to-recover | Measures consumer experience and responsiveness |
| Errors | timeouts, retries, rejections, dead-letter | Spots load amplification and lost outputs |

Select identical measurement windows, code versions, and workloads for before/after comparisons. Document E2E boundaries explicitly: e.g., from broker event receipt to sink transaction commit. Never substitute isolated stage processing time for time spent waiting in queues.

### 9.2. Before/after test matrix

| Scenario | Inputs and conditions | What must be proven |
|---|---|---|
| Sanity | Small dataset with hand-checked answers | Zero drops, duplicates, or wrong sums/joins |
| Baseline | Normal rate, representative distribution | SLOs, queues, and resources remain stable |
| Single-stage change | Optimize only normalize/join | Know whether the bottleneck shifted |
| Burst | Input spikes for 30–60 seconds | Bounded queues, no OOM, proper recovery |
| Skew | A few keys carry most load | Hot partition does not crash pipeline |
| Slow sink | Inject latency/throttle sink capacity | Backpressure, retries, and error policies work |
| Sustained load | Run multiple cycles at normal rate | State, lag, and heap do not grow unboundedly |
| Restart/replay | Restart consumer or replay events | No double-counting if contract requires dedup |
| Distributed merge | Split source across varying partitions | Global totals remain accurate |

**Never declare victory from a single improved metric.** For example, speeding up a join from 12,000 to 28,000/s is a clear local win; yet overall pipeline throughput rose only from 12,000 to 18,000/s in our opening model. If p99 breaches the SLO and backlog keeps climbing, the change still fails end-to-end operational goals.

### 9.3. Illustrative acceptance criteria

Example targets for an event-processing pipeline (**hypothetical** numbers to tailor per business):

- At **15,000 events/s**, end-to-end p99 does not exceed 2 seconds and backlogs stabilize after warm-up.
- Under a **25,000 events/s burst for 30 seconds**, queues stay within configured bounds, zero events are lost, and lag recovers to normal within 2 minutes after load drops.
- Zero duplicate writes or wrong totals; every dropped record logs an explicit reason.
- Heap/state remain within operational budgets with no unbounded upward drift in soak runs.
- When the sink slows, upstream throttles or buffers durably per policy; replays never double totals.

To validate these criteria, use workloads matching production row widths, cardinality, join fan-out, late arrivals, key skew, and errors. Uniform traffic on a single key misleads if production carries hot keys, wide rows, and continuously arriving new keys.

## 10. Optimization workflow that avoids downstream overload

An improvement cycle can follow this sequence:

1. **Define end-to-end SLOs**: completed outputs, p95/p99 latency, deadlines, cost, and correctness.
2. **Map the data path** and measure row/byte volumes entering and leaving each stage; identify grain changes.
3. **Locate the current bottleneck** via throughput, queue waits, resource utilization, and profiling.
4. **Form a testable hypothesis**: "Cutting parse CPU will raise input into join; how high can join go?"
5. **Optimize under control**, holding datasets/seeds, source rates, and external configs fixed for comparisons.
6. **Re-measure all downstream stages**, especially queues, p99, retries, state, and sink commits.
7. **Throttle or scale the next stage** if the bottleneck shifted; never solve it with unbounded queues.
8. **Reconcile correctness**, covering record counts, groups, totals, duplicates, and time windows.
9. **Test burst/soak/failure scenarios** before considering rollout once evidence suffices.
10. **Record before/after charts** and decide: keep the change, tune capacity/throttling further, or revert to a safe config.

If a stage runs faster without raising pipeline throughput, you may still keep the change for CPU cost savings. Report the benefit accurately as **resource savings**, while confirming no downstream cost or latency increase appeared.

## 11. Hand-calculation scenario: which optimization helps?

A three-stage pipeline, measured in identical records/s units:

| Stage | Current capacity | Option A | Option B |
|---|---:|---:|---:|
| Parse | 20,000 | **40,000** | 20,000 |
| Join | 12,000 | 12,000 | **18,000** |
| Sink | 15,000 | 15,000 | 15,000 |

The source can sustain 18,000 records/s continuously. Compute:

1. Maximum sustainable throughput before changes?
2. After Option A (doubling Parse), does throughput change?
3. After Option B (speeding up Join), where does the bottleneck move?
4. If the source keeps pushing 18,000/s after Option B, where does backlog build and by how much after 60 seconds?
5. What additional measures are needed for the pipeline to sustain 18,000/s?

**Answers:**

1. Before changes: `min(20,000, 12,000, 15,000) = 12,000 records/s`, bottlenecked at Join.
2. Option A: `min(40,000, 12,000, 15,000) = 12,000/s`; faster Parse does not raise overall throughput.
3. Option B: `min(20,000, 18,000, 15,000) = 15,000/s`; bottleneck moves to Sink.
4. If Join forwards 18,000/s while Sink accepts 15,000/s, the queue ahead of Sink grows by `3,000/s`, reaching `180,000 records` after 60 seconds without backpressure.
5. Raise Sink capacity to at least 18,000/s **with burst headroom**, or throttle the source so it never exceeds what Sink sustains continuously; re-measure SLOs and prevent duplicates on retry.

**Extension question:** if Join has a fan-out of 2, rows reaching Sink can double raw input count. Rebuild the capacity table in **post-join rows/s** instead of comparing mismatched units. Whenever grain changes, track intermediate row counts and per-row costs rather than raw inputs alone.

## 12. Checklist before confirming an optimization

- [ ] Measured per-stage capacities and end-to-end flows using comparable units.
- [ ] Accounted for filters, join fan-out, group reductions, and intermediate row counts.
- [ ] Enforced bounded queues, concurrency limits, or appropriate throttling mechanisms.
- [ ] Avoided enlarging buffers as the sole fix when arrival rate persistently exceeds service rate.
- [ ] Measured end-to-end p95/p99, queue waits, lag, commit throughput, and retries.
- [ ] Inspected heap, GC, state, connection pools, CPU, and I/O on downstream stages.
- [ ] When sources cannot slow down, defined backlog storage and retention limits explicitly.
- [ ] Tested bursts, skew, large records, late data, and slow sinks.
- [ ] Reconciled counts and results across filtering/joining/aggregation, including retries/replays.
- [ ] Clearly separated **local CPU savings**, **overall throughput**, and **overall latency** in conclusions.

**Key takeaway:** Optimizing a single stage has operational value only when the pipeline remains **capacity-balanced and data-accurate**. The goal is not making every step run as fast as possible at any cost, but building an end-to-end flow with sufficient throughput, controlled latency, bounded queues, clear backpressure, and verifiable outputs.
