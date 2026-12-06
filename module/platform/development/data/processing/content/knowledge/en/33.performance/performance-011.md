# Testing Tail Latency and Resource Headroom Under Increasing Load

## 1. Why does tail latency define pipeline quality?

In the **DATA_PROCESSING** module, a pipeline may read data, normalize, filter, transform, join, group, and aggregate using Java Collections, the Stream API, or batch, streaming, and distributed engines. The same pipeline may process most records in a few milliseconds while a small fraction waits far longer on queues, locks, database lookups, or checkpoints. That is **tail latency**.

Measuring only average duration or throughput masks slow records. For instance, an inventory-reporting service processes 99% of requests in 100 ms while 1% wait 4 seconds. Downstream consumers receiving those delayed results still suffer incidents despite a "fast average."

As traffic climbs, resource demand nears limits: thread pools fill, queues lengthen, memory grows, GC pauses stretch, database connections exhaust, or broker partitions turn hot. You must therefore test simultaneously:

- **Tail latency:** p95, p99, and p99.9 of the interval from input event/request until usable results appear.
- **Resource headroom (*headroom*):** remaining serving capacity under traffic growth, degraded resources, or node loss.
- **Correctness and resilience:** no out-of-contract drops or duplicates, accurate aggregations, proper late-event handling, and staying within retry/checkpoint bounds.
- **Breaking point:** the load and conditions where the system stops meeting SLOs, backlogs fail to recover, or errors spike.

The objective of this lesson is to design repeatable load tests, pinpoint real bottlenecks, and make evidence-backed deployment decisions.

## 2. Defining latency before setting thresholds

A pipeline involves multiple clocks and endpoints. Define measurement boundaries clearly:

```mermaid
flowchart LR
    A["Producer emits event"] --> B["Input queue"]
    B --> C["Read / Normalize / Filter"]
    C --> D["Transform / Join"]
    D --> E["Group / Aggregate"]
    E --> F["Output queue / Sink"]
    F --> G["Commit / Visible result"]
```

| Metric | Start | End | Meaning |
| --- | --- | --- | --- |
| **Source-to-visible** | Event emitted at source | Result committed and usable downstream | End-to-end latency from business perspective; may include source/broker waits. |
| **Ingest-to-commit** | Pipeline receives record | Sink confirms commit per contract | Operational pipeline latency; still includes internal queues and retries. |
| **Queue wait** | Record enqueued | Worker pulls record to process | Reflects backlog/throttling. |
| **Stage service time** | Worker starts a stage | Stage completes | Compute, I/O, and internal wait cost of that stage. |
| **Batch job duration** | Job actually starts | All outputs complete/commit | Fits batch runs; excludes scheduler queue wait unless measured separately. |
| **Window finalization latency** | Window reference timestamp per rules | Final result finalized and available | Critical for event-time streaming and watermarks. |

Example: an event spends 20 ms in Java execution yet waits 500 ms in a queue and 200 ms writing to the sink. Over an enqueue-to-sink-commit boundary, latency is roughly 720 ms before other overheads. Shaving the Java stage from 20 ms to 10 ms will not fix 700 ms of waiting.

Measurements **within the same JVM** should subtract `System.nanoTime()` values. For source-to-visible across processes or hosts, use wall-clock timestamps with documented provenance and evaluate clock skew; never subtract `System.nanoTime()` values across different machines. A backfilled record's `eventTime` may be very old and must not be confused with execution duration.

Validly filtered records have no output to commit; define a "processed and dropped by rule" outcome with an appropriate end timestamp. Record counts and outcomes for errored, timed-out, or overload-rejected records separately. Never compute latency strictly on successes while ignoring slow failed requests.

## 3. Understanding p50, p95, p99, p99.9, and histograms

Percentiles describe a position within an **observed distribution**, not a property of a typical individual record. Under the *nearest-rank* method, after sorting `n` samples ascending, p99 takes the item at position `ceil(0.99 × n)` (1-indexed).

| Statistic | Interpretation | Common misinterpretation |
| --- | --- | --- |
| **Mean** | Total duration / sample count | Can mask long tails or be skewed by a few extreme values. |
| **p50** | 50% of samples do not exceed this value | Does not represent records stuck in long queues. |
| **p95** | 95% of samples do not exceed this value | Can miss the slowest 5%. |
| **p99** | 99% of samples do not exceed this value | Requires enough samples; the top 1% can still be severely slow. |
| **p99.9** | 99.9% of samples do not exceed this value | Requires far more samples; noisy on short windows. |
| **Max** | Largest observation | Helpful for outlier forensics, yet a single glitch swings it wildly. |

With 10,000 results, roughly 100 observations sit in the tail above p99 under simple interpretation. That does not mean all 100 equal p99, nor that every 100-request window contains exactly one slow request.

Suppose 9,900 records take 20 ms and 100 records take 2,000 ms. Under nearest-rank, p99 is 20 ms while p99.9 jumps to 2,000 ms. Looking only at p99 can miss that slow 1% slice entirely. Use histograms to inspect the tail, and always report sample count, sampling window, outcomes, units, and quantile definition.

**Do not sum per-stage p99s** and treat the sum as pipeline p99. Different stages can stall on different records, run in parallel, or overlap waits. Measure E2E at the exact boundary and compute percentiles directly on E2E samples.

Do not compute system-wide p99 by averaging per-node or per-partition p99s. If one worker handles 100,000 records and another handles 10, averaging their p99s weights them wrongly. Aggregate via compatible mergeable histograms or combine raw observations sharing identical boundaries and units.

## 4. Tail latency climbs as systems approach saturation

Under light load, workers pick up tasks almost immediately. As arrival rate nears processing capacity, minor arrival bursts build queues; queues inflate response times even when per-record service time barely changes.

A simple M/M/1 queueing model, with mean service rate `μ` and arrival rate `λ < μ`, has **mean time in system**:

```text
W = 1 / (μ - λ)
```

Hypothetical example of a server with `μ = 1,000 requests/second`:

| Arrival rate | Average utilization | Mean W under M/M/1 model |
| --- | ---: | ---: |
| 600/s | 60% | 2.5 ms |
| 900/s | 90% | 10 ms |
| 950/s | 95% | 20 ms |
| 990/s | 99% | 100 ms |

This table illustrates **nonlinear latency growth**, not an exact formula for a real pipeline's p99. M/M/1 assumes Poisson arrivals, exponential service times, a single server, and steady state. Batch, streaming, thread pools, partitioned workloads, skewed keys, autoscaling, and retries behave differently. Use the model to grasp why headroom matters, then measure on representative workloads.

Tail amplification worsens with:

- GC pauses and allocation spikes when `groupingBy` builds huge maps or joins allocate heavily.
- Partition/key skew: a hot key chokes one worker while cluster average CPU stays low.
- Database queries hitting p99 spikes from full connection pools, cache misses, or lock waits.
- Slow checkpoints/state backends; variable disk spills, shuffles, or network jitter.
- Simultaneous retries after downstream errors amplifying load (*retry storms*).
- Fan-out: a request waiting on multiple branches stalls if even one branch lags.

For instance, if one output awaits **10 independent RPCs** and each completes within its threshold 99% of the time, the probability all 10 finish within threshold is `0.99^10 ≈ 90.4%`. Under those assumptions, roughly 9.6% of requests see at least one lagging branch, illustrating fan-out tail risk. In practice RPCs are not always independent, so measure the critical path with distributed tracing.

## 5. What is resource headroom and how is it calculated?

**Capacity** must be measured as the **sustainable rate at which data correctness and SLOs still hold**, not peak records/s observed right before crashing.

Using matching load units:

```text
C = throughput the system can sustain at required quality levels
λ = expected arrival rate during the period to protect

Utilization ρ = λ / C
Capacity-based headroom = (C - λ) / C = 1 - ρ
Relative load growth margin above current load = (C - λ) / λ
```

Notice the last two ratios have different denominators. For example, a pipeline verified sustainable at 30,000 records/s faces a forecasted peak of 18,000 records/s:

- Capacity utilization: 18,000 / 30,000 = **60%**.
- Capacity-based headroom: 12,000 / 30,000 = **40%**.
- Growth margin above current peak: 12,000 / 18,000 ≈ **66.7%**.

These figures hold only if record profiles, join ratios, partitioning, runtime versions, and downstream limits match the benchmark. You cannot claim 40% system headroom if the database, broker, or network saturates first.

### Using utilization targets for capacity planning

If forecasted peak is `λ_peak = 18,000 records/s` and you target at most 70% of verified capacity:

```text
C_required = λ_peak / 0.70
           ≈ 25,715 records/s
```

This is a **preliminary sizing estimate** for load-test planning, not proof of sufficient capacity. You still must test bursts, skew, scaling lag, node loss, retries, and dependency limits.

A practical rule: calculate headroom against the **effective bottleneck**, not aggregate CPU alone. If CPU tops out at 40,000 records/s while the sink database durably commits only 22,000 records/s, E2E capacity is bound by the sink unless a verified buffering or alternative write strategy exists.

## 6. Headroom must be checked per resource type

| Resource | Metrics and limits to collect | When tail latency degrades |
| --- | --- | --- |
| **CPU** | Per-node/worker usage, throttling, runnable queue, CPU quota | Workers starve for CPU; JIT/serialization/aggregation slow; container quota throttles. |
| **Heap and GC** | Used heap, allocation rate, GC pauses, live set, old gen | Stop-the-world pauses, huge map/list allocations, rising GC frequency. |
| **Off-heap/native** | Direct buffers, native memory, RSS, mmap, pod limits | OOMKilled despite spare heap; increased spills or I/O. |
| **Threads/executors** | Active threads, queue length, rejections, task wait | Full queues, starvation, blocking I/O pinning workers. |
| **Connection pools** | Active/idle/pending, acquire latency, timeouts | Joins/JDBC block on connections; DB p99 climbs. |
| **Brokers/partitions** | Per-partition consumer lag, throughput, rebalances, throttling | Certain partitions fall behind, unbalancing the system. |
| **State/checkpoints** | State size, checkpoint duration/failures, restore time | Slow snapshots; unable to catch up after restarts. |
| **Disk/shuffle/network** | IOPS, bytes/s, I/O p99, packet loss, spills, bandwidth | Join/sort/shuffle or sink becomes the critical path. |
| **Downstream services** | Concurrent requests, 429/5xx, p99, quotas | Retries cascade into spreading congestion. |

Real resource headroom is a **vector of limits**, not one percentage. If CPU sits at 50% while the connection pool is 98% busy, adding threads will likely worsen latency. Similarly, 45% average CPU does not guarantee every partition has headroom, as one hot partition may sit near 100% of its worker's capacity.

Heap limits must leave room for native memory and JVM/container overhead. Growing heap may curb one GC pattern while lengthening pauses in another configuration; measure empirically rather than sizing memory by intuition.

## 7. Headroom for node loss: the N-1 rule

Headroom must absorb required failure scenarios, such as **losing one worker**, node restarts, or an availability zone outage.

Suppose three identical nodes share load evenly, each running at 60% capacity. If one node fails and the remaining two absorb the full load:

```text
Remaining utilization = (3 × 60%) / 2 = 90%
```

To stay under 75% utilization during an N-1 failure, each node's baseline utilization should be at most:

```text
3 × u / 2 ≤ 75%
u ≤ 50%
```

This assumes **linear load sharing and perfect balance**. In reality, test partition remapping, state restoration, consumer rebalances, cache warm-up, sink caps, and capacity dips during recovery. A cluster with spare CPU can still lack throughput if a hot key cannot split or sources/sinks cap connections.

Specify which failures headroom protects against: losing a pod, a host, a network zone, or handling a 2x spike in 30 seconds. Different failure targets require different headroom margins and autoscaling strategies.

## 8. Building workloads representative of real data

A benchmark of "1 million identical records" rarely mirrors real pipelines. With Java Collections/Stream API, `filter`, `groupingBy`, or `Collectors.toMap` performance depends heavily on data traits: key count, null ratio, skew, object size, and join cardinality.

| Workload attribute | Questions before running |
| --- | --- |
| Payload size | What are mean and p99 bytes/record? Are there oversized payloads? |
| Filter pass rate | What share of records survive vs. get dropped? |
| Key distribution | Uniform or skewed with hot keys? Does one customer dominate traffic? |
| Joins | 1:1, 1:N, or N:M? How many lookups hit I/O? What is the cache miss rate? |
| Aggregation/state | Group count, time windows, TTL, state footprint, late-event volume? |
| Input pattern | Batch, streaming, replay, backfill, bursts, retries; partition skew? |
| Output pattern | Sink commits, transactions, indexes, retries, batch size, quotas? |
| Environment | JDK, CPU quota, RAM, GC, containers, brokers, DB, network, topology? |

Prepare a **golden dataset** with known expected results: counts, totals, key sets, join cardinalities, aggregated values, and error/rejected counts. If throughput gains come from dropping records or returning before sink commit, latency measurements become invalid.

Hold commit, JDK/framework/connector versions, configs, datasets, and clock rules steady across comparisons. Document warm/cold cache states, JIT warm-up, partition counts, memory caps, GC configs, queue sizes, and connection pool bounds. Especially avoid comparing a small cluster at 100% CPU against a large cluster at 20% CPU and attributing differences solely to worker count.

## 9. Open-loop load generation and avoiding measurement bias

Two common load-generation models exist:

- **Closed-loop:** a client sends the next request only after the prior one finishes. When the server slows down, clients throttle themselves, masking overload. Useful for modeling fixed-concurrency clients, yet hides tail collapse.
- **Open-loop / arrival-rate:** requests are scheduled at a target arrival rate regardless of prior response times. Proper for testing target `λ`, bursts, backlogs, and saturation, provided the generator keeps pace.

If a generator records timings only after the server accepts a request, it misses the time requests waited while delayed. That phenomenon—**coordinated omission**—makes p99 look artificially low. In arrival-rate tests, record when a request *was scheduled to arrive* and measure until completion, or use test tools that handle arrival timing properly. Also verify the load generator itself does not lag, suffer CPU throttling, or drop requests.

Reports must separate at least: `offered_rate` (planned), `actual_sent_rate`, `accepted_rate`, `completed_rate`, `error/rejection/timeout_rate`, and backlog. If 20% of requests are rejected, a clean p99 over the accepted 80% does not meet the SLO.

Never assume small sample counts estimate p99.9 reliably. With 1,000 samples, 0.1% corresponds to roughly one tail sample; reliable p99.9 comparisons need larger sample counts, longer test runs, and variance checks across runs. Always report count, sampling method, and window length.

## 10. Escalating load and recovery test matrix

| Test | Execution | What to observe |
| --- | --- | --- |
| **Baseline/warm-up** | Steady low load to warm JVM/caches, then start measurement window | p50/p95/p99, throughput, CPU/GC, correctness. |
| **Ramp** | Step load upward, holding each step long enough to stabilize | Where p99 climbs, where queues start growing, saturation point. |
| **Step/spike** | Jump briefly from normal load to high load | Burst p99, rejections, peak backlog, burst absorption. |
| **Sustained peak** | Hold forecasted peak for an extended window | Sustainable throughput, memory/GC, sink, checkpoints, p99 over time. |
| **Soak** | Hold moderate/high load for long duration | Memory leaks, state growth, disk fill, connection leaks, latency drift. |
| **Stress/breakpoint** | Push past forecasted peak until thresholds fail | Breaking point, backpressure/rejection policies, ability to recover. |
| **Recovery** | Drop input rate after overload | Backlog drain time, p99 recovery, data freshness recovery. |
| **Degraded/N-1** | Kill/restart one worker/node or pause sink controllably | Failover, rebalance, state restore, tail latency, post-replay accuracy. |
| **Autoscaling** | Trigger burst past scale threshold then drop load | Scale decision lag, boot time, effective help from new nodes. |

Each test requires clear duration bounds, load caps, and abort/rollback criteria to avoid impacting outside environments. Under stress tests, **controlled rejection** beats accepting everything until crashing, though every failure must still be counted and delivery guarantees upheld.

Run long enough for backlog and checkpoint trends to surface: a 30-second run will miss memory climbing steadily over hours. Separate warm-up from measurement for clean comparisons, while capturing traces/metrics right through bursts.

## 11. Java 17 example: simulating open-loop load and observing p99

The standalone Java snippet below uses a fixed 4-worker `ThreadPoolExecutor` with a 128-slot bounded queue. Each task simulates 4 ms of work, with every 100th task taking 25 ms. The generator schedules arrivals at a target rate without waiting for prior tasks to finish, recording:

- `plannedAt → finishedAt`: schedule-aware latency capturing generator schedule delays too.
- `queuedAt → workerStart`: in-JVM executor queue wait time.
- `workerStart → finishedAt`: service time.
- Rejected task count when queue/workers saturate.

Save into a separate Java file in practice if running locally (this is **illustrative code**; STEP 4 outputs Markdown only):

```java
import java.util.Arrays;
import java.util.Locale;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.LockSupport;
import java.util.stream.IntStream;

public class TailLatencyCapacityDemo {
    private static final int REQUESTS = 2_000;
    private static final long NANOS_PER_SECOND = 1_000_000_000L;

    // Nearest-rank; input must be sorted ascending.
    private static double percentileMs(long[] sorted, double percentile) {
        if (sorted.length == 0) {
            return Double.NaN;
        }
        int index = (int) Math.ceil(percentile * sorted.length) - 1;
        return sorted[Math.max(0, index)] / 1_000_000.0;
    }

    private static void runTrial(int ratePerSecond) throws InterruptedException {
        long[] endToEnd = new long[REQUESTS];
        long[] queueWait = new long[REQUESTS];
        long[] service = new long[REQUESTS];
        Arrays.fill(endToEnd, -1L); // -1 means not completed.

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                4, 4,
                0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(128),
                new ThreadPoolExecutor.AbortPolicy());

        int rejected = 0;
        long trialStart = System.nanoTime();

        for (int i = 0; i < REQUESTS; i++) {
            long plannedAt = trialStart
                    + ((long) i * NANOS_PER_SECOND) / ratePerSecond;

            long remaining;
            while ((remaining = plannedAt - System.nanoTime()) > 0) {
                LockSupport.parkNanos(Math.min(remaining, 1_000_000L));
            }

            final int index = i;
            final long scheduled = plannedAt;
            final long queued = System.nanoTime();

            try {
                executor.execute(() -> {
                    long started = System.nanoTime();
                    queueWait[index] = started - queued;

                    // Periodically simulate a slower I/O step.
                    long workMs = (index % 100 == 0) ? 25 : 4;
                    LockSupport.parkNanos(TimeUnit.MILLISECONDS.toNanos(workMs));

                    long finished = System.nanoTime();
                    service[index] = finished - started;
                    endToEnd[index] = finished - scheduled;
                });
            } catch (RejectedExecutionException ex) {
                rejected++;
            }
        }

        executor.shutdown();
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();
            throw new IllegalStateException("Trial did not complete");
        }

        long[] completed = Arrays.stream(endToEnd)
                .filter(v -> v >= 0L).sorted().toArray();
        long[] waits = IntStream.range(0, REQUESTS)
                .filter(i -> endToEnd[i] >= 0L)
                .mapToLong(i -> queueWait[i]).sorted().toArray();
        long[] serviceTimes = IntStream.range(0, REQUESTS)
                .filter(i -> endToEnd[i] >= 0L)
                .mapToLong(i -> service[i]).sorted().toArray();

        System.out.printf(Locale.ROOT,
                "rate=%d/s completed=%d rejected=%d "
                + "e2e p50=%.2f ms p95=%.2f ms p99=%.2f ms "
                + "queue p99=%.2f ms service p99=%.2f ms%n",
                ratePerSecond, completed.length, rejected,
                percentileMs(completed, 0.50),
                percentileMs(completed, 0.95),
                percentileMs(completed, 0.99),
                percentileMs(waits, 0.99),
                percentileMs(serviceTimes, 0.99));
    }

    public static void main(String[] args) throws InterruptedException {
        runTrial(300);
        runTrial(1_200);
    }
}
```

Run with JDK 17+ after saving as `TailLatencyCapacityDemo.java`:

```bash
javac TailLatencyCapacityDemo.java
java TailLatencyCapacityDemo
```

There are no fixed output timings. `LockSupport.parkNanos` merely simulates waits and can wake early or late; OS scheduling, JIT, and CPU vary numbers. This program demonstrates queue and rejection observation, **not production benchmarking**. It does not measure CPU utilization, GC, downstream behavior, durability, checkpoints, or data correctness.

Note two important details:

1. Percentiles cover **completed requests only**; `rejected` is always reported separately. When rejections are high, never claim "good p99" while ignoring failures. For request E2E SLOs, account for timeout latencies and incomplete request rates per agreed rules.
2. `plannedAt` tracks generator schedule lag; `queued` marks actual submission into the executor. In real benchmarks, the load generator must not bottleneck: run an external, well-provisioned load generator and verify `actual_sent_rate` against `planned_rate`.

To measure real normalize/filter/join/aggregate pipelines, replace simulated work with real data logic, instrument per-stage metrics, and add output reconciliation. With lazy Streams, wrap timers around terminal operations (`collect`, `toList`, `reduce`, ...), not stream construction.

## 12. Reading time-series charts instead of flattening into averages

Bucket data into time windows (e.g., 1-minute windows, or shorter during bursts) and preserve **counts**. Place charts side by side:

```mermaid
flowchart TB
    L["Offered load / input rate"] --> Q["Queue depth and wait time"]
    Q --> P["p95 / p99 E2E"]
    L --> R["CPU, GC, DB pool, partition lag"]
    R --> P
    P --> E["SLO violations, errors, timeouts"]
    R --> D["Sink commits / data freshness"]
```

Illustrative example:

| Load window | Offered rate | p99 E2E | End-of-window queue depth | CPU | Errors |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0–5 min (baseline) | 8,000/s | 180 ms | 0 | 45% | 0% |
| 5–10 min (ramp) | 12,000/s | 330 ms | 300 | 67% | 0% |
| 10–15 min (peak) | 16,000/s | 950 ms | 40,000 | 82% | 0.3% |
| 15–20 min (recovery) | 8,000/s | 610 ms | 9,000 | 55% | 0% |
| 20–25 min (recovered) | 8,000/s | 190 ms | 0 | 45% | 0% |

These are **hypothetical numbers**. They show why recovery p99 remains elevated even after input drops: old backlog is still draining. You cannot judge recovery solely from CPU or incoming rate.

Averaging all 25 minutes into one chart hides SLO breaches during peak and recovery windows. Evaluate SLOs at proper window granularity, count errors, and measure peak backlog plus drain time. Especially in streaming, as queued data arrives late to operators, check watermarks and output freshness.

## 13. Measuring headroom when autoscaling and retries occur

Autoscaling adds workers, yet takes time to detect load, provision pods/nodes, boot the JVM, warm caches, rebalance partitions, and restore state. If a burst lasts 30 seconds while scaling takes 2 minutes, autoscaling alone cannot protect p99 during that burst.

During load tests, record:

- Timestamps for load rise, metric threshold breach, scale decision, and when new workers actually process records.
- Backlog drain rate post-scale and p99 recovery duration.
- Effective help per new worker given partition caps or hot keys.
- Whether new workers open extra connections, network traffic, and DB/sink load that shift the bottleneck elsewhere.
- Scale-down behavior: does scale-in trigger abnormal rebalances, checkpoints, or tail spikes?

Retries also consume headroom. For example, 10,000 requests/s hit a downstream, 20% fail initially and retry once, lifting attempts toward 12,000/s before factoring additional retries or overlapping timeouts. This is a simplified single-retry estimate, not universal across policies. For multi-retry setups, enforce attempt caps, exponential backoff with jitter, timeout budgets, and circuit breakers/bulkheads; test slow downstreams to avoid retry storms.

Sound backpressure slows intake or returns overload signals instead of letting queues grow infinitely. Note that throttling intake can raise source-to-visible latency or consumer lag; SLOs must reflect the scope users actually care about.

## 14. Data correctness always accompanies performance tests

In DATA_PROCESSING, optimizations are invalid if they corrupt normalization, filtering, joining, windowing, or aggregation. Raising concurrency on `groupingBy` with an unsynchronized shared `HashMap`, for instance, may run faster on one run and silently drop updates on another. Measure **latency and correctness** together:

| Scenario | Data correctness check |
| --- | --- |
| Burst causing duplicates/retries | Deduplicate properly by `eventId` and idempotency contract; never double-count money/quantities. |
| Out-of-order events | Snapshots are not overwritten by older versions; event-time windows handle late data per rules. |
| Joins under heavy load | Cardinality, row multiplication, counts, and post-join sums match contract. |
| Checkpoints/restarts | Restore and replay neither lose records nor double-write beyond stated guarantees. |
| Timeouts or rejections | Every input has a tracked outcome and reason; never drop records silently from reconciliation. |
| Changing batch size/partitions | Equivalent business outputs within stated commutativity/determinism bounds. |

Golden datasets need inputs, expected outputs, and invariants such as total amounts, key sets, accepted/rejected counts, checkpoint offsets, and state versions. Never rely solely on `output_count == input_count`, as valid filtering and aggregation alter counts. Choose invariants fitting each transformation.

In windowed streaming, late arrivals can emit updates after preliminary results appeared; distinguish latency to the **first** result from latency to the **final** watermark-closed result.

## 15. PASS/FAIL criteria before deployment

Example streaming release contract (these thresholds are **hypothetical** illustrations, not universal standards):

- Design peak load: 18,000 records/s with defined payload and skew profiles.
- During a 30-minute sustained peak test: `p99 ingest-to-commit ≤ 800 ms`; timeouts + rejections ≤ 0.1% of total inputs under the stated counting rule.
- During a 60-second spike at 1.5x peak: system applies backpressure/rejections per policy without crashing; backlog returns to normal within 3 minutes post-spike and data reconciles cleanly.
- On losing one worker: p99 and errors are tracked through failover, recovering to target after the allowed recovery window; checkpoints and state remain intact.
- Zero out-of-contract discrepancies in normalization, joins, aggregations, dedup, or committed outputs.

| Gate | Sufficient evidence to PASS | Reason to block |
| --- | --- | --- |
| **Boundaries and stats** | Clear E2E definition; sample count, histograms, p95/p99, full outcomes | Averages only, or excluding timeouts/rejections. |
| **Sustained peak** | Meets p99, throughput, and error budget throughout window | Continuously growing queue, p99 breach, or sink falling behind. |
| **Resource headroom** | Every bottleneck has measured utilization and spare capacity for peak/failure | DB pool, hot partition, memory, or network already saturated. |
| **Burst/recovery** | Measured peak backlog, burst p99, and actual drain duration | Burst ends yet backlog fails to recover as required. |
| **Degradation & scale** | Measured reports for N-1, autoscaling, restart/restore | Scaling too slow, long rebalances, replay duplicating data. |
| **Data correctness** | Golden dataset/invariants and data quality PASS | Dropped records, wrong joins, wrong totals, or lost checkpoints. |
| **Reproducibility** | Build, dataset, configs, load generator, seeds, and timings archived | Cannot reproduce conditions that generated results. |

Never turn one fixed CPU threshold into dogma for every workload. A pipeline can hit p99 cleanly at 80% CPU when I/O and tails are well controlled, or violate SLOs at 35% CPU due to downstream queuing. Real SLOs and degradation tests determine whether headroom is sufficient.

### Test report template

```text
build_id / commit:
JDK / GC / container limits:
framework / connector / broker / database versions:
dataset profile (size, skew, join cardinality, event lateness):
planned rate / actual sent / accepted / completed:
test phases + duration + warm-up:
p50 / p95 / p99 / p99.9 E2E + sample count:
stage histograms + queue wait + checkpoint:
timeout / rejection / retry / error:
CPU / heap / native / GC / pool / network / partitions:
peak backlog / recovery time / N-1:
golden output & invariants:
PASS / FAIL / unverified:
```

## 16. Practice exercise: calculating headroom and scaling decisions

A pipeline aggregating by `customerId` runs on three identical workers, each sustaining 8,000 records/s in prior tests; assume capacity scales roughly linearly and the sink is not the primary limit in this calculation. Forecasted peak load is 15,000 records/s.

1. Calculate nominal capacity, utilization, and peak headroom.
2. If one worker fails under unchanged load, what is the remaining two workers' utilization? Conclude whether this meets a target of at most 75% utilization under N-1.
3. Does adding capacity of up to 8,000 records/s per worker guarantee lower p99 if 60% of records carry the same `customerId` and land on a single partition?
4. A test measures p99 E2E = 700 ms, yet 2% of inputs were rejected and omitted from the histogram. Can this PASS a 0.1% error budget?
5. At 15,000/s, post-burst input drops to 7,000/s while a 1-million-record backlog remains. Which metrics confirm recovery time?
6. When scaling to 4 workers, CPU stage p99 drops while database commit p99 climbs. Explain how to identify the new bottleneck.

**Calculation check:**

```text
C = 3 × 8,000 = 24,000 records/s
Utilization = 15,000 / 24,000 = 62.5%
Capacity-based headroom = (24,000 - 15,000) / 24,000 = 37.5%

N-1: C_remaining = 2 × 8,000 = 16,000 records/s
Remaining utilization = 15,000 / 16,000 = 93.75%
```

This **fails** the N-1 target under 75%, even before factoring capacity dips during state restoration or rebalancing. With a hot key, adding workers may not help because one partition bottlenecks; evaluate associativity/commutativity of the aggregation before proposing key splitting and multi-stage merging. A run with 2% rejections obviously fails a 0.1% error budget despite low p99 on accepted requests.

With a 1-million-record backlog remaining, measure completed throughput, input rate, queue depth over time, consumer lag, E2E p99, sink throughput, and drain time; if net drain rate `completed_rate - input_rate` is positive and steady, you can **estimate** drain duration as `backlog / net_drain_rate`. Use that estimate only when load, batching, and bottlenecks are stable; never substitute it for measuring actual recovery.

## 17. Checklist for running reliable tests

Before reporting tail-latency test results, verify:

1. Are `source-to-visible` vs. `ingest-to-commit` clearly defined, including endpoints for filtered, failed, timed-out, and retried items?
2. Do percentiles and histograms include sample counts, units, boundaries, time windows, and distinguish p99 from p99.9?
3. Did the load generator actually hit the planned arrival rate, avoid coordinated omission, and track rejected requests?
4. Did datasets reflect large payloads, hot keys, join distributions, state, late events, and realistic retry rates?
5. Was headroom checked across CPU, memory, GC, thread pools, connection pools, broker partitions, disk/network, sink, and state?
6. Did tests include baseline, ramp, spike, sustained peak, soak, stress, recovery, N-1, and autoscaling relevant to system scope?
7. Was p99 tracked over time during peak and recovery rather than averaged over the whole test?
8. Were traces captured to pinpoint critical paths and verify which stage/queue stretches E2E?
9. Were golden outputs, drops/duplicates, windows/checkpoints/replays, and sink side effects reconciled?
10. Were commit/build, JDK/configs, seeds, datasets, environment conditions, and a clear PASS/FAIL verdict archived?

## 18. Key takeaways

In **DATA_PROCESSING**, tail latency captures the slow edge cases averages hide; resource headroom captures remaining margin under load spikes or degraded states. Measure p95/p99/p99.9 on **end-to-end latency** with crisp boundaries, track failures and rejections too, test against realistic data profiles, and watch queues, GC, skew, sinks, and checkpoints. Declare sufficient headroom only after verifying real bottlenecks, both load escalation and recovery phases, and unchanged data accuracy.
