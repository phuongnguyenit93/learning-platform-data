# Load Testing with Representative Data Sizes and Distributions

## 1. Problem: Many Records Do Not Automatically Equal Realistic Load

In **DATA_PROCESSING**, pipelines typically read data, normalize, filter, transform, join, group, and aggregate using Java Collections, the Stream API, or batch, streaming, and distributed engines. Testing with a handful of hand-calculated records proves business logic is right; **load testing** answers whether that logic remains accurate, timely, and stable when volume, arrival rates, and **data distributions** match real production environments.

Suppose two datasets both contain **10 million events**:

- **Set A:** 10 million events distributed evenly across 100,000 customers, with nearly uniform event sizes.
- **Set B:** 80% of events belong to 1% of customers, some events are huge, traffic arrives in bursts, and late updates occur.

Both datasets have identical row counts yet behave drastically differently at runtime: under `groupingBy`, Set B creates hot keys, skews worker load, grows queues, and spikes tail latency. Under joins, high key duplication can explode post-join row counts. Under time windows, late arrivals can force the pipeline to update old state.

**Key takeaway:** A representative test dataset must model **volume, distribution, ordering, arrival cadence, keys, errors, and state**, rather than merely scaling `N` from 1,000 to 1,000,000.

### After This Lesson, Learners Can

- Build a workload profile for a real data pipeline.
- Design test datasets across volume, cardinality, skew, record width, and temporal variations.
- Measure throughput, latency, resource usage, backlog, and correctness under rising load.
- Organize batch, streaming, and distributed test scenarios, distinguishing computation bugs from resource bottlenecks.
- Generate load with fixed seeds in Java, record results, and diagnose bottlenecks.
- Establish acceptance thresholds aligned with business objectives rather than merely reporting “it ran.”

## 2. Defining System Goals and Boundaries

Before generating load, write down answers to four questions:

1. **What is the unit of work?** One raw source record, one parsed event, one post-join row, or one updated group? Throughput figures across different units cannot be compared.
2. **Which path is measured?** Only an in-memory Java method, the full source-to-sink pipeline, or also networking, storage, checkpoints, and downstream sinks?
3. **What is the target load?** Total records per job (batch), sustained/peak rates (streaming), partition/worker counts, key counts, and byte throughput.
4. **What are the passing criteria?** Processing deadlines, latency percentiles, memory bounds, error budgets, data accuracy, recovery behavior, and backlog lag.

Illustrative **hypothetical targets** for a customer-revenue aggregation pipeline:

| Goal | Hypothetical Target for Test Design | Verification Method |
|---|---:|---|
| Batch completion | 10 million rows in at most 5 minutes | Wall-clock time including read and write |
| Sustained streaming input | 20,000 events/sec for 30 minutes | Count events actually emitted by source |
| Streaming peak | 50,000 events/sec for 60 seconds | Count incoming events, measure lag and recovery time |
| End-to-end latency at sustained load | p95 ≤ 500 ms, p99 ≤ 2 seconds | Timestamp from ingest to effective sink output |
| Accuracy | Zero missing, duplicated, or wrong sums beyond published policy | Reconcile `count`, `sum`, group keys, and IDs |
| Resource safety | No OOM, no unbounded state growth after load subsides | Heap, GC, state store, queues, and disk spill |

**These are only example SLO setups**, not universal thresholds for every system. For non-interactive batch jobs, deadlines and throughput take priority; for interactive streaming, latency and lag usually matter most. Thresholds must reflect actual business requirements, infrastructure, and operational commitments.

When quoting p95/p99, define **latency of what**. The p99 runtime of a `map` method differs from p99 from event ingestion to queryable sink state. Avoid reporting an undefined “latency” number without clear start and end points.

## 3. Profiling Representative Data

### 3.1. Dimensions to Characterize

| Data / Load Dimension | What to Observe at Source | Pipeline Impact |
|---|---|---|
| Size `N` | Records per file, batch, hour/day | Read duration, CPU, total data volume |
| Byte size | Average, p95/p99, largest record | Bandwidth, serialization, heap, GC |
| Key cardinality | Distinct `customer_id`, `sku`, join/group keys | Hash map size, state size, index footprint |
| Frequency distribution | Hottest keys, top 1%/5% share, long tail | Hot keys, partition/worker imbalance |
| Value distribution | Zeros, negatives, large numbers, outliers, precision | Sum/average correctness, overflow |
| Missing/corrupt data | `null`s, wrong units, invalid records | Filter branches, quarantine, validation overhead |
| Join keys | Match rate, duplicate keys, fan-out | Intermediate row counts, memory, latency |
| Event time | Event-time spread, arrival lateness, out-of-order | Window state, watermarks, re-emissions |
| Arrival cadence | Steady, hourly peaks, bursts, concurrent spikes | Backpressure, backlog, queue growth |
| Duplicates & mutations | Retries, replays, updates/retractions | Deduplication, idempotency, accurate aggregation |
| Execution config | Workers, threads, partitions, heap, sink config | Parallelism and bottlenecks |

**Cardinality differs from frequency distribution.** Two datasets both having 50,000 keys can consume similar `groupBy` state memory, yet a dataset where one key receives 60% of events can saturate one partition while others sit idle.

**Logical size differs from heap memory size.** One million JSON records averaging 300 bytes equal roughly 300 MB of raw text (decimal), yet Java objects, `String`s, boxed keys, hash tables, and intermediate copies can require far more heap. Never estimate memory simply by multiplying file size by a fixed factor without measuring.

### 3.2. Gathering Real Distributions from Permitted Data

Before generating fixtures, gather summary statistics from authorized production data or safe samples:

- `count(*)`, byte volume, p50/p95/p99 record size, unique key counts.
- Top keys and share of events in the top 1% and top 5%; tail key density.
- `null_rate`, `invalid_rate`, `duplicate_rate`, unmatched join-key rate.
- Events per second/minute, scheduled traffic spikes, and burst durations.
- Lateness distribution `ingest_time − event_time` to calibrate late-data generators.
- Breakdown by tenant, event type, schema version, value ranges, and business rules.

When real data cannot be used directly, build **synthetic data** matching approved statistics, preserving key proportions and correlations. Never copy sensitive user identifiers straight into test fixtures.

For example, high-volume customers may also have larger carts, or certain event types may routinely arrive late. Generating every field independently destroys these correlations and paints an overly optimistic picture.

### 3.3. Distributions Worth Testing

| Pattern | Characteristics | Bottlenecks / Bugs Exposed |
|---|---|---|
| Uniform | Events spread evenly across keys | Baseline CPU and grouping overhead |
| Skewed | 80% of events concentrated in 1% of keys | Hot partitions, straggler workers |
| Continuously growing keys | Cardinality grows over time | Bloating state/hash maps, GC pressure |
| Long-tail values | Occasional huge records or extreme metrics | Serialization, buffers, integer overflow |
| Dirty data | Nulls, wrong units, missing join keys | Error paths, dead-letter queues / quarantine |
| Many-to-many joins | One left key matches many right rows | Exploding intermediate row counts |
| Out-of-order | Event time diverges from arrival time | Watermarks, windows, state retention |
| Burst | Brief 5–10× surge over baseline rate | Queues, backpressure, recovery time |

There is no single “representative distribution” for every day. Maintain a baseline for typical load, a peak profile for expected spikes, and adversarial cases to map safety limits.

## 4. Building a Size and Distribution Matrix

Instead of running one benchmark parameterized by `N`, design a matrix with **an explicit hypothesis per scenario**.

The numbers below are **illustrative values for designing practice exercises**; substitute your real workload profile in production:

| Scenario | Event Count | Group Keys | Distribution | Observation Goal |
|---|---:|---:|---|---|
| S0 – sanity | 20 | 4 | Mix of invalid, duplicate, valid | Manual hand reconciliation |
| S1 – baseline | 100,000 | 1,000 | Uniform, small records | Baseline correctness and throughput |
| S2 – representative | 1,000,000 | 50,000 | 80% events on 1% keys | Hot keys, heap, GC |
| S3 – high cardinality | 1,000,000 | 800,000 | Mostly near-unique keys | State footprint and hashing cost |
| S4 – wide records | 1,000,000 | 50,000 | Large p99 records, variable payloads | Byte throughput, parsing/GC |
| S5 – burst | 5,000,000 | 50,000 | Sudden input rate spike | Backlog and recovery time |
| S6 – dirty and late | 1,000,000 | 50,000 | 2% invalid; 3% late; duplicates | Error handling, dedup, window updates |
| S7 – join fan-out | 100,000 join keys | Per contract | Some keys match multiple rows | Post-join row count, peak memory |

**You do not need every combination** across all dimensions; combinatorics explode quickly. First vary one dimension at a time to isolate cause and effect, then combine correlated real-world stresses such as skew + burst, high cardinality + late events, or wide rows + join fan-out.

The configured **key space** differs from the **actual distinct keys observed** in a run. Record both, since grouping state reflects keys actually encountered rather than generator config alone.

## 5. Build a Small Oracle Before Scaling Up Data

Even during load tests, **data correctness** remains mandatory. Verify transformations, filters, joins, and aggregations on a tiny hand-calculable fixture before scaling to millions of events.

Suppose each event carries `event_id`, `customer_id`, `amount_cents`, and `status`; business aggregates only `VALID` events while counting unique `event_id`s. An identical replayed event counts as a duplicate delivery.

| Arrival Order | Event ID | Customer | Amount (cents) | Status | Decision |
|---|---|---|---:|---|---|
| 1 | E1 | C1 | 1,000 | VALID | Accept |
| 2 | E2 | C1 | 500 | VALID | Accept |
| 3 | E3 | C2 | 700 | VALID | Accept |
| 4 | E4 | C1 | 900 | CANCELLED | Exclude |
| 5 | E5 | C2 | 300 | VALID | Accept |
| 6 | E3 | C2 | 700 | VALID | Replay: do not add again |

Hand-calculated oracle after filtering and deduplication:

| Group | `countDistinct(event_id)` | `sum(amount_cents)` |
|---|---:|---:|
| C1 | 2 | 1,500 |
| C2 | 2 | 1,000 |
| **Total** | **4** | **2,500** |

There are 6 deliveries, 5 distinct IDs, and 4 unique valid events; 1 event is excluded by status, and 1 valid event is a replay. At high scale, checks must likewise distinguish **deliveries**, **unique events**, **valid events**, and **successfully committed outputs**.

Know the conflict policy upfront for events sharing an ID with different payloads: latest version wins, delta/retraction update, or conflict rejection. Never silently keep the first arrival unless the contract explicitly says so.

## 6. Java 17 Example: Generating Reproducible Workloads and Measuring Aggregation

The example below uses `SplittableRandom` with a fixed seed to vary event count, key space, and distribution skew. It applies a simple filter and updates an in-memory `HashMap` per customer. Money uses `long` cents to avoid `double` rounding bugs; `Math.addExact` catches overflow.

The program stays deliberately single-process and single-threaded to isolate **the impact of cardinality and skew on an in-memory groupBy**. It is a learning experiment, not an end-to-end benchmark of Kafka, databases, networking, joins, or clusters. Measuring a real system requires external load generators and monitoring sinks, state stores, queues, and workers.

```java
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.SplittableRandom;

public class RepresentativeLoadProbe {
    record Event(long eventId, int customerId, long amountCents, boolean valid) {}

    static final class Aggregate {
        long count;
        long sumCents;

        void add(long amountCents) {
            count = Math.addExact(count, 1);
            sumCents = Math.addExact(sumCents, amountCents);
        }
    }

    record Result(
            long generated, long accepted, long sumCents,
            int distinctGroups, double elapsedSeconds) {}

    static Result run(long n, int keySpace, boolean skewed, long seed) {
        if (n <= 0 || keySpace < 100) {
            throw new IllegalArgumentException("n > 0 and keySpace >= 100 required");
        }

        SplittableRandom random = new SplittableRandom(seed);
        Map<Integer, Aggregate> byCustomer = new HashMap<>();
        int hotKeys = Math.max(1, keySpace / 100); // 1% key space
        long accepted = 0;
        long expectedSum = 0;

        long startNanos = System.nanoTime();

        for (long id = 0; id < n; id++) {
            int customerId;
            if (!skewed) {
                customerId = random.nextInt(keySpace);
            } else if (random.nextInt(100) < 80) {
                customerId = random.nextInt(hotKeys); // 80% events: hot keys
            } else {
                customerId = random.nextInt(hotKeys, keySpace);
            }

            long amount = random.nextLong(100, 10_001);
            boolean valid = random.nextInt(100) >= 2; // ~2% invalid
            Event event = new Event(id, customerId, amount, valid);

            if (!event.valid()) {
                continue;
            }

            accepted = Math.addExact(accepted, 1);
            expectedSum = Math.addExact(expectedSum, event.amountCents());
            byCustomer.computeIfAbsent(
                    event.customerId(), unused -> new Aggregate()
            ).add(event.amountCents());
        }

        double elapsedSeconds =
                (System.nanoTime() - startNanos) / 1_000_000_000.0;

        // Verify grouping neither dropped nor doubled measures.
        long actualCount = 0;
        long actualSum = 0;
        for (Aggregate agg : byCustomer.values()) {
            actualCount = Math.addExact(actualCount, agg.count);
            actualSum = Math.addExact(actualSum, agg.sumCents);
        }
        if (actualCount != accepted || actualSum != expectedSum) {
            throw new AssertionError(
                    "Aggregation mismatch: expected count=" + accepted
                    + ", sum=" + expectedSum
                    + "; actual count=" + actualCount
                    + ", sum=" + actualSum);
        }

        return new Result(n, accepted, actualSum,
                byCustomer.size(), elapsedSeconds);
    }

    public static void main(String[] args) {
        long n = args.length > 0 ? Long.parseLong(args[0]) : 1_000_000;
        int keys = args.length > 1 ? Integer.parseInt(args[1]) : 50_000;
        boolean skew = args.length > 2
                ? Boolean.parseBoolean(args[2]) : true;

        // Small warm-up: exercise common JVM code paths.
        run(30_000, 1_000, false, 7);
        Result result = run(n, keys, skew, 42);

        System.out.printf(Locale.ROOT,
                "input=%d accepted=%d groups=%d sumCents=%d%n",
                result.generated(), result.accepted(),
                result.distinctGroups(), result.sumCents());
        System.out.printf(Locale.ROOT,
                "elapsed=%.3f s; generatedThroughput=%.0f events/s%n",
                result.elapsedSeconds(),
                result.generated() / result.elapsedSeconds());
    }
}
```

Try three reference configurations (these numbers are **run arguments**, not benchmark results):

```text
java RepresentativeLoadProbe 100000 1000 false
java RepresentativeLoadProbe 1000000 50000 true
java RepresentativeLoadProbe 1000000 800000 false
```

Across runs, hold environment/JDK/heap constant and record `input`, `accepted`, `groups`, `elapsed`, throughput, CPU, heap, and GC. To isolate the effect of skew alone, hold `N` and `keySpace` constant and toggle `skew=false/true`; compare repeated runs rather than concluding from a single trial.

### How to Interpret the Example

1. **Hot-key share**: with `skew=true`, roughly 80% of events target 1% of keys; exact percentages fluctuate slightly per seed. `false` picks keys uniformly.
2. **Post-grouping reconciliation** verifies that grouping conserved counts and sums relative to loop counters. It **does not replace an independent hand-calculated oracle** and cannot catch misunderstood filter rules.
3. **`distinctGroups`** reflects keys actually seen post-filter; it is often smaller than the configured `keySpace`.
4. **`generatedThroughput`** includes event generation, filtering, and aggregation in one JVM. It is **not production pipeline throughput**, nor does it measure per-event latency, networking, or burst resilience.
5. **`HashMap` and `Aggregate` here are not thread-safe for concurrent writes**. Multi-threaded tests require keyed partitioning, per-partition aggregators, or proper synchronization; never share this map across threads and misinterpret race corruption as business numbers.
6. **A brief warm-up does not suffice for formal benchmarking.** The JVM has JIT compilation, GC, and heap state; serious benchmarks need multiple iterations, proper warm-up phases, profiling, and stable configs.

For function-level microbenchmarks, use JMH to avoid warm-up distortion, dead-code elimination, and flawed JVM timing. For **end-to-end load tests**, use an external load generator and measure inputs, outputs, lag, CPU/GC, and sinks; never treat JMH numbers as system-wide throughput guarantees.

## 7. Measuring What Matters

### 7.1. Throughput, Latency, Errors, and Resources

| Metric | Definition | Notes |
|---|---|---|
| `input_rate` | Events emitted by source per second | Distinguish intended rate from actual emitted rate |
| `accepted_rate` | Valid events admitted by system per second | May be lower than input due to filtering |
| `output_rate` | Outputs or updates committed per second | One output may summarize many events |
| `processing_latency` | Time inside defined processing logic | Excludes queuing wait if measured in-function |
| `end_to_end_latency` | From defined input mark to effective output | Includes queues, I/O, and checkpoints depending on system |
| `backlog/consumer_lag` | Unprocessed work in specific units | Track whether backlog is rising or draining |
| `error_rate` | Errors / defined denominator | Separate validly rejected data from system faults |
| `heap/GC` | Heap used, allocation rate, pause times, GC counts | Track peaks and trends, not just post-run heap |
| `state_size` | Key count, bytes, or state records | Critical for grouping/windowing/joins |
| `CPU, disk, network` | Resource utilization per worker | Spot hot workers or sink bottlenecks |

Track **p50, p95, p99** (and max when appropriate) rather than averages alone. A fast average pipeline can still stall subsets of events behind GC pauses or hot partitions. p99 means roughly 99% of sampled observations have latency at or below the estimated percentile; adequate sample sizes and identical measurement definitions are required to compare runs.

In **closed-loop** load tests, clients wait for responses before sending the next item. When the system slows down, input load throttles automatically and hides worst-case latency. If the requirement is “20,000 events/sec regardless of response,” run **open-loop/arrival-rate** tests and watch gaps between target and actual emission rates. Measure **queue wait time** properly to avoid *coordinated omission* (measuring only items that got a chance to run while ignoring queue delays).

### 7.2. Calculating Backlog Simply

If the source emits `20,000 events/sec` while the pipeline sustains only `15,000 events/sec`, backlog grows at roughly:

\[
20{,}000 - 15{,}000 = 5{,}000 \text{ events/s}
\]

After 5 minutes (300 seconds), assuming steady conditions, backlog reaches roughly:

\[
5{,}000 \times 300 = 1{,}500{,}000 \text{ events}
\]

The pipeline “not crashing” after 5 minutes does not mean it passed load testing: if backlog climbs steadily, the system cannot keep up and latency will grow indefinitely.

Also measure **recovery time**: once a peak ends and traffic returns to baseline, how long does backlog take to drain back to normal? For real-time SLAs, recovery time matters just as much as peak throughput.

### 7.3. Reading Resource Signals by Component

- **High CPU, stable heap:** likely bottlenecked on parsing, encoding, hashing, heavy transforms, or CPU contention.
- **Frequent GC, oscillating heap:** excessive intermediate objects, boxing, copying, `String` churn, or `collect(toList())`.
- **Heap/state growing with key count:** inspect cardinality, TTLs, unclosed windows, join state, and dedup retention; prevent unbounded state.
- **One worker at 100% CPU while others idle:** investigate partitioning and hot keys.
- **Fast input, slow output:** measure sink throughput, transactions, checkpoints, retries, disk I/O, and network.
- **Abnormal output volume after joins:** inspect intermediate row counts and join cardinality before scaling hardware.

These signals are **diagnostic hypotheses**, not final verdicts. Confirm with profilers, metrics, and targeted traces.

## 8. Running a Trustworthy Load Test Campaign

Follow an iterative experimental loop:

1. **Lock down the contract:** valid inputs, data types, filter rules, join keys, groups, window boundaries, and replay semantics.
2. **Prepare the environment:** Java version, CPU cores, heap, worker/partition counts, code version, GC settings, storage, network, and sinks.
3. **Prepare the workload:** counts, rates, seeds, key skew, payload widths, invalid rates, event ordering, late/replay ratios. Freeze reference join tables as well.
4. **Start and warm up:** populate caches/schemas/indexes, warm up the JVM and processing paths; separate cold-start measurements if cold starts are in scope.
5. **Run baseline:** verify correctness on small data and establish baseline metrics on normal load.
6. **Ramp load cleanly:** step up or sustain target rates while logging full input and output metrics.
7. **Run isolated skew/cardinality/burst tests:** vary one dimension at a time first, then test correlated risk combinations.
8. **Run soak tests:** long enough to expose state accumulation, memory leaks, bloating checkpoints, growing logs, and performance drift.
9. **Reconcile data:** verify ID counts, monetary totals, group counts, windows, rejected records, and replay/late behavior.
10. **Repeat and report:** run multiple comparable iterations; report both central tendency and variance alongside test limitations.

### 8.1. Distinguishing Test Types

| Test Type | Question Answered |
|---|---|
| Baseline | What resources does normal workload consume? |
| Load | At target rates/volumes, do SLOs hold? |
| Stress | When pushing past expected load, where is the breaking point and how does it fail? |
| Spike/burst | How does the system absorb and recover from sudden surges? |
| Soak | Does long-running execution accumulate state, heap, lag, or errors? |
| Scalability | Does adding partitions/workers scale capacity proportionally, and why or why not? |

**Scalability** tests must specify what is held fixed: *strong scaling* fixes total workload and adds resources; *weak scaling* scales workload alongside resources to check whether per-unit performance holds. Never compare strong and weak scaling experiments as if they shared the same goal.

### 8.2. Avoiding Run Biases

- Never run benchmarks while competing jobs share CPU/disk on the same environment if measuring steady capacity.
- Host load generators outside the system under test to measure independent capacity; verify the generator actually keeps up with its target rate.
- Never measure full disk-read time and label it “CPU transform throughput” if you meant to measure transformations alone.
- Never compare a cold-cache run directly against a warm-cache run without accounting for the difference.
- Never look solely at throughput when retries happen: an event processed three times inflates operation counts without increasing valid outputs.
- Never use `System.currentTimeMillis()` to time short durations in Java; use `System.nanoTime()` for elapsed time, and `Instant` for event timestamps.
- When comparing code changes, reuse the exact same seeds/datasets, environment, iteration counts, and starting state; declare any configuration changes.

## 9. Correctness Under Load in Batch, Streaming, and Distributed Systems

### 9.1. Batch: Memory Pressure and Deadlines

In batch, test `N`, **byte size**, post-join row counts, and group sizes. A pipeline doing:

```java
List<Row> rows = source.stream()
        .map(this::normalize)
        .filter(this::isValid)
        .toList();
```

holds all intermediate rows in memory; load tolerance depends on both row width and row count. This snippet only illustrates structure: `normalize` and `isValid` are application-defined methods.

Depending on architecture, consider chunked processing, streaming iterators, disk spilling, or early pre-aggregation when operations permit. Every execution optimization must be validated against the **result oracle**: speeding up by breaking grouping or filtering is a bug.

For example, a one-to-many join expanding 1 million source rows into 5 million joined rows produces a completely different workload despite identical input counts. Measure `input_rows`, `matched_rows`, `joined_rows`, and `output_groups`.

### 9.2. Streaming: Rates, Watermarks, and State

In streaming, track:

- Are events emitted by **event time** or by load-generator wall-clock creation time?
- How many events arrive late relative to watermarks and state retention?
- After window closure, are **late updates** accepted or dropped per contract?
- How many duplicate IDs arise from retries and what key drives deduplication?
- How does state grow as cardinality rises or overlapping windows accumulate?

A “1 million in-order events” workload cannot substitute for 1 million events with 3% late arrivals and thousands of disappearing keys. When load tests alter rates, watermarks or window-closing behavior can change outputs; never compare interim snapshots against final totals as if both represented completed state.

**Backpressure** throttles ingestion so sources do not overwhelm the system. Even with effective backpressure, a pipeline under sustained overload builds lag; evaluate end-to-end latency and recovery speed rather than using “no OOM” as the only pass criterion.

### 9.3. Distributed: Skew and Merging

Suppose `80%` of one million events belong to `1%` of keys. Hashing by `customer_id` sends far more events to certain partitions than others; adding workers does not automatically cure a hot-key bottleneck.

Potential optimizations include:

- Local pre-aggregation before shuffling when supported by the aggregation.
- Splitting hot keys with salting followed by a final merge for associative operations.
- Rebalancing partitions and monitoring per-worker skew.
- Scaling resources or redesigning state when individual keys hold large state.

**Not every aggregation merges by scalar addition.** `sum` and `count` merge across non-overlapping subtotals; `average` requires merging `(sum, count)` before dividing. `countDistinct` needs ID sets or suitable distinct algorithms; adding per-partition distinct counts fails when keys span partitions. For money or exact metrics, publish precision and rounding rules; never hide arithmetic drift under distributed optimizations.

## 10. Diagnosing Problems from Load Test Results

| Observation | Hypothesis to Test | Next Measurement / Experiment |
|---|---|---|
| Time grows faster than linearly with `N` | Cardinality, sorting, join fan-out, disk spill | Fix key space and vary `N`; inspect profiler |
| At equal `N`, high-cardinality is slow and heap-heavy | Many state entries, hash resizing, GC | Measure `distinctGroups`, peak heap, allocation rate |
| Uniform passes yet skew fails | Hot partitions, lock/resource contention | Plot throughput and lag **per partition** |
| High throughput yet terrible p99 | Queues, GC pauses, batch/sink stalls | Measure queue time, GC pauses, sink latency |
| Input grows while output plateaus | Saturated sink/worker, retries | Compare input/accepted/output, retries, lag |
| Sums overcount during replays | Duplicate events, missing idempotency | Rerun with duplicate event IDs against oracle |
| Joins inflate row counts unexpectedly | Fan-out from non-unique lookup data | Count cardinalities on both sides and joined rows |
| Lag does not drain after burst ends | Baseline rate ≥ true capacity | Measure service rate once source drops |
| OOM only on long runs | Accumulating state/TTL/checkpoints/logs | Run soak test; track state key count and heap profile |

Keep **correctness** as an independent pass/fail axis: a load test fails if outputs deviate from contract, even when latency and CPU targets are met.

## 11. Comparable Report Template

After each experiment, record configurations and metrics in a consistent template:

```text
Run ID / timestamp:
Code version / Java / JVM flags:
Source, sink, worker/partition count, CPU, memory:
Scenario: baseline | representative | high-cardinality | skew | burst | soak
Seed / dataset version:
N events, total bytes, record size (avg/p95/p99):
Key space / actual distinct keys, hot-key share:
Invalid/duplicate/late rate, join fan-out:
Actual input rate (avg/peak), test duration:
Output rate, p50/p95/p99 E2E latency, queue lag, recovery time:
CPU/GC/peak heap/state size/disk/network (per worker if available):
Counts, sums, group keys, and checksums reconciled with oracle:
SLO pass/fail:
Key observations, root-cause hypotheses, next test:
```

Never report just “reached 100,000 events/sec” without bytes, distribution, and latency. A pipeline sustaining 100,000 small uniform records/sec may collapse under 100,000 large skewed records/sec.

## 12. Hands-On Exercise with Answers

A streaming pipeline receives events at fixed rates:

- **Source rate:** 20,000 events/s for 10 minutes.
- **Processing capacity:** max 16,000 events/s during that period.
- Afterward, the source drops to **8,000 events/s**, while capacity stays **16,000 events/s**.
- Assume an unbounded queue over this interval with zero errors, retries, filtering, or other rate variations.

**Questions:**

1. After 10 minutes, how large is the backlog?
2. After the source rate drops, how long does it take to drain the backlog completely?
3. If the system has a 2-million-event backlog cap with no source backpressure, what does the test predict?
4. Can we conclude the system met its SLO simply because it did not crash during those 10 minutes?

**Hand calculation:**

1. Each second backlog grows by `20,000 − 16,000 = 4,000 events`. After 600 seconds: `4,000 × 600 = 2,400,000 events`.
2. Once source drops, net drain rate is `16,000 − 8,000 = 8,000 events/s`. Time to drain is `2,400,000 / 8,000 = 300 seconds = 5 minutes`, assuming steady capacity and source rates as stated.
3. Backlog hits 2 million after `2,000,000 / 4,000 = 500 seconds` (8 minutes 20 seconds). Depending on architecture, the queue fills, blocks the source, drops incoming records, or loses data without proper safeguards.
4. **No.** The system is slower than the source, backlog climbs steadily, and latency/lag SLOs likely breach well before the experiment ends.

Extended exercise: keep 20,000 events/s and the same `N`, but switch from uniform to 80% of events hitting 1% of keys. Re-measure throughput, per-worker lag, and p99; explain why identical `N` produces dramatically different performance.

## 13. Checklist Before Concluding Load Testing

- [ ] Workload and SLOs are grounded in business requirements with precisely defined measurement units.
- [ ] Small hand-reconciled datasets and correctness tests run under load.
- [ ] Both record counts **and** byte/payload widths are measured.
- [ ] Profiles cover cardinality, hot keys, tails, and null/invalid/duplicate rates.
- [ ] For joins, lookup keys, cardinality, and fan-out are verified.
- [ ] For streaming, arrival cadence, bursts, late/replay data, watermarks, backlog, and recovery are tested.
- [ ] For distributed execution, per-worker/partition metrics and semantically valid merges are verified.
- [ ] Seeds, code versions, JDK, environment, and load sources are controlled.
- [ ] Throughput, latency percentiles, errors, memory, GC, state, and reconciliation numbers are logged.
- [ ] Runs repeat enough times to avoid transient-noise conclusions, with test limits documented.

**Takeaway:** A **representative** load test dataset is not the one with the most rows; it is the one reflecting the traits that truly stress the pipeline: **volume, width, cardinality, skew, join fan-out, arrival cadence, lateness, and state**. Only by measuring both processing capacity **and output correctness** do we gain solid grounds to declare a DATA_PROCESSING pipeline ready for target scale.
