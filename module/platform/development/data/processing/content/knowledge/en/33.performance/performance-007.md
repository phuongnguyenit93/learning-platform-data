# Choosing Batch Size and Parallelism Through Measurement

## 1. The performance tuning problem in data pipelines

In the **Performance** chapter of the **DATA_PROCESSING** module, pipelines may read, normalize, filter, transform, group, join, and aggregate data using Java Collections and the Stream API. As load rises, two parameters are usually tuned first: **batch size** (*batch size*) and **parallelism** (*parallelism/concurrency*).

For instance, a system ingests 200,000 transactions, normalizes categories, filters out invalid records, joins customer data, and writes results. Several configurations exist:

- Read and process record by record with one worker.
- Group 500 records per batch across four workers.
- Group 10,000 records per batch across eight workers.
- Read in large batches while separately capping concurrent join queries and active writes.

Which configuration is best? **You cannot decide from thread count or batch size alone.** Batches that are too small inflate scheduling, transaction, and network overhead. Batches that are too large raise wait latency, buffer memory, and retry blast radius. Adding workers can utilize CPU/I/O, yet past a threshold it triggers contention, connection saturation, or rising errors.

This lesson walks through **selecting parameters via controlled measurement**, then verifying that the chosen configuration preserves data correctness, absorbs load, and runs stably across batch, streaming, and distributed workloads.

## 2. Properly defining the two measured parameters

### 2.1. Batch size `B`

`B` is the maximum number of **input units** grouped into one processing unit under a stage's contract. Units may be records, messages, DB update rows, or payload groups, and must be stated explicitly.

For example, `B=1,000` means processing up to 1,000 events in one normalization task. That does **not automatically** mean one DB transaction holds 1,000 rows: processing batch size, write batch size, and database fetch size can be distinct parameters.

With `N` records, approximate batch count is:

```text
batches = ceil(N / B)
```

This is logical batch count, excluding retries. With `N=10,500` and `B=1,000`, there are 11 batches, with the final batch holding 500 records.

Increasing `B` amortizes fixed per-batch overhead over more records. However, waiting for a **full batch** can raise latency on sparse streams; large batches also occupy more memory and widen the scope retried upon failure.

### 2.2. Concurrency `C`

`C` in this lesson is the maximum number of **concurrently executing batches/tasks** at a stage. For CPU-bound work, effective parallelism is governed by available cores and contention. For I/O-bound work, many tasks can wait concurrently; limits typically lie in connections, rate limits, queues, or downstream capacity.

`C=8` does not guarantee eight tasks run on eight physical cores. If only two batches are pending, actual concurrency never exceeds two. Having eight tasks waiting on JDBC likewise does not mean eight CPU cores are computing.

**Distinguish three common parameters:**

| Parameter | What it controls | Example |
| --- | --- | --- |
| `batchSize` | Elements inside one task/batch | 512 records/batch |
| `workerCount` | Concurrent processing workers | Four CPU workers |
| `maxInFlight` | Accepted but unfinished work, both running and queued | At most 16 batches in the system |

A fixed `ExecutorService` bounds thread count yet can still hold an **unbounded** queue. Calling `newFixedThreadPool(4)` alone guarantees neither bounded backlog nor bounded memory. Production needs queue/backpressure policies, in-flight caps, and explicit overload responses.

## 3. Relationship among batch size, worker count, and resources

```mermaid
flowchart LR
    A["Input source"] --> B["Batching: B records"]
    B --> C["Bounded queue"]
    C --> D1["Worker 1"]
    C --> D2["Worker 2"]
    C --> D3["Worker ... C"]
    D1 --> E["Sink / downstream"]
    D2 --> E
    D3 --> E
    E --> F["Ack, counts, results"]
    G["Metrics: queue, CPU, heap, p95, errors"] -.-> C
    G -.-> E
```

If each element averages `S` bytes of buffered data and up to `K` batches reside in memory simultaneously, payloads alone occupy roughly `B × S × K` bytes, **excluding** object overhead, intermediates, join outputs, and GC. This is only a rough estimate: `subList` views referencing original memory behave differently from copying payloads per batch.

Performance does not scale linearly with workers due to splitting, coordination, data transfer, resource contention, and result merging costs. For CPU tasks with an inherently sequential fraction, Amdahl's Law shows maximum speedup is bounded by the serial portion:

\[
S(C) \leq \frac{1}{s + \frac{1-s}{C}}
\]

Where `s` is the strictly sequential fraction of work and `C` is ideal parallel execution units. This formula does not precisely model systems with I/O, queues, GC, and contention; it explains why raising `C` cannot keep doubling speed indefinitely.

In stable systems, Little's Law relates average in-system units, completion rate, and residence time:

\[
L = \lambda W
\]

Where `L` is average items in the system, `\lambda` is average completion throughput, and `W` is average time from entry to exit. This is not a formula to blindly pick `C`: units, measurement boundaries, and steady-state assumptions must hold. When queues grow continuously, do not use short-term snapshots to infer optimal concurrency.

## 4. What to measure when selecting a configuration?

A configuration cannot be judged by `records/second` alone. Track multiple metrics together:

| Metric | Meaning | When to pay attention? |
| --- | --- | --- |
| **Successful throughput** | Records or batches **successfully completed** per second; separate input vs. output after grouping/join | True capacity, avoiding counting retries as new results |
| **End-to-end latency** | Time from ingestion to sink ack, including batch assembly and queueing | Downstream experience and data timeliness |
| **p50 / p95 / p99 latency** | Latency percentiles reflecting the slow tail | High-throughput setups that penalize tail latency |
| **Queue wait / backlog** | Time waiting before a worker, pending work count | Detecting saturation or over-eager submission |
| **Batch execution time** | Time running one batch, separated from queue wait | Finding batch sizes with favorable per-op overhead |
| **CPU usage, GC, heap peak** | CPU load, allocation, memory, and GC time | Spotting diminishing returns from contention/memory |
| **I/O saturation** | Active connections, pool waits, active requests, rate limits | Bottlenecks in DB, HTTP, brokers, or sinks |
| **Error/timeout/retry rate** | Failure rates by task and attempt | Fast-looking configs that drop or fail tasks |
| **Cost / resource** | CPU core-seconds, memory, connections, infra cost per valid output | Picking sustainable configs, not merely the fastest |

For finite batches, compute throughput as **completed input records** divided by elapsed time, while also reporting dropped, quarantined, and published output counts. After `groupingBy` or `join`, `outputCount` may differ from `inputCount`. Compare throughput across runs only under identical conditions and business rules.

Example formulas:

```text
throughput = successfulInputRecords / elapsedSeconds
errorRate = failedAttempts / totalAttempts
p95 = 95th percentile of latency across measured units
```

If reporting `p95` per batch, label it **batch duration p95**, never per-record latency. In streaming, batch assembly wait can dominate per-record latency; timers starting only when a worker runs miss that wait completely.

## 5. Designing a two-dimensional experiment

Never change one parameter while assuming the other is already optimal. Sweep a `batchSize × workerCount` matrix within resource limits.

Example **illustrative** starter matrix:

| Batch size `B` | Workers `C` to test | Purpose |
| ---: | --- | --- |
| 64 | 1, 2, 4, 8 | Expose small-batch splitting/scheduling overhead |
| 512 | 1, 2, 4, 8 | Compare medium batches across concurrency levels |
| 4,096 | 1, 2, 4, 8 | Measure lower task count and heavier per-task work |
| 16,384 | 1, 2, 4, 8 | Check large batches, memory, and whether enough batches exist for workers |

These numbers are **probe points**, not universal recommendations for every pipeline. If the source has only 1,000 records, `B=16,384` yields a single batch, so raising `C` adds zero parallelism. If a sink allows only four connections, testing `C=8` exposes contention effects, yet should not be treated as a healthy production config.

Experimental procedure:

1. **Lock the workload:** identical dataset, record count, size distribution, *hot keys*, invalid rate, join frequency, and source rate. For DB/HTTP, fix dataset and cache warmth or document differences.
2. **Lock the environment:** JDK version, container CPU/memory limits, heap, GC, connection limits, network, downstream load, and retry policy.
3. **Measure baseline:** sequential execution or current production config; save throughput, p95/p99, CPU, memory, and accuracy counts.
4. **Warm up JVM and system:** run warm-up rounds so JIT, class loading, connection pools, and caches reach the target measurement state. Exclude warm-up from conclusions.
5. **Sweep `(B,C)` pairs:** run multiple iterations, randomizing configuration order across rounds when feasible; check result correctness before recording timings.
6. **Aggregate distributions:** report medians/inter-run variance, p95/p99 with enough data, and confidence intervals if needed; never rely on a single fastest run.
7. **Find saturation and SLO-compliant configs:** eliminate configs with errors, runaway backlogs, or resource overruns; prefer stable configs with operational headroom.
8. **Re-verify:** test under varying loads, downstream errors, and concurrent workloads; monitor after rollout to staging/production.

Example **hypothetical SLO for practice**: at least 5,000 successful records/second, per-record p95 latency under 300 ms, retry rate under 0.5%, and peak heap under 1 GiB. Pick a configuration satisfying **all** constraints, then weigh resource efficiency and stability. Never assume `B=4,096,C=8` meets the SLO merely because the numbers look big.

## 6. Java 17 example: testing configurations with verified results

The example below processes in-memory sales data. Each record carries a category and an amount in **integer cents**; the pipeline filters non-positive amounts, normalizes categories, then aggregates `count` and `totalCents` per key. The program:

- Builds a baseline using a sequential `for` loop.
- Splits input into slices of at most `B` records.
- Runs slices on an `ExecutorService` with up to `C` workers.
- Caps in-flight tasks via a **`2 × C` window** to avoid queuing the whole dataset at once.
- Merges partial results; asserts `Map.equals` against baseline before trusting timings.
- Runs warm-up and multiple measured rounds; prints median duration and throughput per config.

This is a **demonstration harness**, not a full JMH benchmark or real I/O test. Host timings will vary. Use printed outputs only to practice analyzing results within this CPU/scheduling model.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Random;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class BatchParallelExperiment {
    record Event(String category, long amountCents) {}

    record Stats(long count, long totalCents) {
        Stats merge(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                Math.addExact(totalCents, other.totalCents)
            );
        }
    }

    record Config(int batchSize, int workers) {}

    static String category(Event event) {
        return event.category().strip().toUpperCase(Locale.ROOT);
    }

    // Sequential oracle using two Maps, independent of batch reducer.
    static Map<String, Stats> baseline(List<Event> input) {
        Map<String, Long> counts = new HashMap<>();
        Map<String, Long> totals = new HashMap<>();

        for (Event event : input) {
            if (event.amountCents() <= 0) continue;
            String key = category(event);
            counts.merge(key, 1L, Math::addExact);
            totals.merge(key, event.amountCents(), Math::addExact);
        }

        Map<String, Stats> result = new HashMap<>();
        counts.forEach((key, count) ->
            result.put(key, new Stats(count, totals.get(key))));
        return result;
    }

    // Per-batch isolated state: never mutates a shared Map.
    static Map<String, Stats> summarize(List<Event> batch) {
        Map<String, Stats> local = new HashMap<>();
        for (Event event : batch) {
            if (event.amountCents() <= 0) continue;
            local.merge(
                category(event),
                new Stats(1L, event.amountCents()),
                Stats::merge
            );
        }
        return local;
    }

    static void mergeInto(
            Map<String, Stats> target, Map<String, Stats> partial) {
        partial.forEach((key, stats) ->
            target.merge(key, stats, Stats::merge));
    }

    static Map<String, Stats> process(
            List<Event> input, int batchSize, int workers,
            ExecutorService pool) throws Exception {
        Map<String, Stats> merged = new HashMap<>();
        int next = 0;

        while (next < input.size()) {
            List<Future<Map<String, Stats>>> pending =
                new ArrayList<>();

            // Cap submitted but uncollected tasks.
            for (int i = 0;
                    i < 2 * workers && next < input.size(); i++) {
                int from = next;
                int to = Math.min(next + batchSize, input.size());
                next = to;

                pending.add(pool.submit(
                    () -> summarize(input.subList(from, to))));
            }

            // Collect and merge on caller thread: no shared mutable Map.
            for (Future<Map<String, Stats>> task : pending) {
                mergeInto(merged, task.get());
            }
        }
        return merged;
    }

    static List<Event> generate(int size) {
        List<Event> events = new ArrayList<>(size);
        String[] categories = {
            " food ", "BOOKS", "books", "tech", "FOOD"
        };
        for (int i = 0; i < size; i++) {
            long amount = (i % 17 == 0)
                ? -200L : (i * 31L % 10_000L) + 1L;
            events.add(new Event(
                categories[i % categories.length], amount));
        }
        return List.copyOf(events);
    }

    static long median(long[] samples) {
        Arrays.sort(samples);
        return samples[samples.length / 2]; // 5 samples: middle element.
    }

    public static void main(String[] args) throws Exception {
        // Fixed oracle prevents both implementations sharing a bug.
        List<Event> fixture = List.of(
            new Event(" food ", 1_000),
            new Event("FOOD", 250),
            new Event(" books ", 325),
            new Event("BOOKS", 125),
            new Event("tech", -20)
        );
        Map<String, Stats> expectedFixture = Map.of(
            "FOOD", new Stats(2, 1_250),
            "BOOKS", new Stats(2, 450)
        );
        if (!baseline(fixture).equals(expectedFixture)) {
            throw new AssertionError("Incorrect baseline fixture");
        }

        List<Event> input = generate(120_000);
        Map<String, Stats> expected = baseline(input);
        int[] sizes = {64, 512, 4096, 16384};
        int[] workerOptions = {1, 2, 4, 8};
        List<Config> configs = new ArrayList<>();

        for (int batchSize : sizes) {
            for (int workers : workerOptions) {
                configs.add(new Config(batchSize, workers));
            }
        }
        // Avoid always testing small B/small C first; reproducible seed.
        Collections.shuffle(configs, new Random(20261129L));

        System.out.println("B,C,median_ms,throughput_records_per_sec");
        for (Config cfg : configs) {
            ExecutorService pool =
                Executors.newFixedThreadPool(cfg.workers());
            try {
                // Warm-up, excluded from output table.
                for (int i = 0; i < 2; i++) {
                    if (!process(input, cfg.batchSize(),
                            cfg.workers(), pool).equals(expected)) {
                        throw new AssertionError("Warm-up mismatch");
                    }
                }

                long[] samples = new long[5];
                for (int i = 0; i < samples.length; i++) {
                    long started = System.nanoTime();
                    Map<String, Stats> result = process(
                        input, cfg.batchSize(), cfg.workers(), pool);
                    long elapsed = System.nanoTime() - started;

                    if (!result.equals(expected)) {
                        throw new AssertionError(
                            "Mismatch at " + cfg);
                    }
                    samples[i] = elapsed;
                }

                long mid = median(samples);
                double seconds = mid / 1_000_000_000.0;
                double throughput = input.size() / seconds;
                System.out.printf(Locale.ROOT,
                    "%d,%d,%.3f,%.0f%n",
                    cfg.batchSize(), cfg.workers(),
                    mid / 1_000_000.0, throughput);
            } finally {
                pool.shutdown();
                if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                    pool.shutdownNow();
                }
            }
        }
        System.out.println("PASS: all measured results match baseline");
    }
}
```

To run, save as `BatchParallelExperiment.java` in a Java 17+ environment, then compile and execute with `javac BatchParallelExperiment.java` and `java BatchParallelExperiment`. Output consists of 16 measurement rows, one per `(B,C)` pair. **There is no fixed result table** because CPU, JDK, OS, thermal throttling, JIT, and background load all affect timings. When data reconciles properly, the final line is:

```text
PASS: all measured results match baseline
```

### 6.1. How to interpret results

If increasing `B` from 64 to 512 raises throughput, one hypothesis is lower task-creation and scheduling overhead. If increasing further to 16,384 drops speed, there may be too few batches to keep workers busy, longer per-batch runtimes, or cache/memory effects. **Additional profiling and measurements are required to distinguish causes.**

Similarly, if `C=4` beats `C=1` yet `C=8` runs slower, do not rush to blame Java Streams or executors: the workload may be hitting CPU core limits, memory bandwidth, GC, merge overhead, or running with fewer allocated cores than workers.

In the code, `2*C` caps pending tasks per window. This merely illustrates **bounded in-flight** and can suffer head-of-line blocking if one task finishes slower than others; `CompletionService` or completion-ordered collection can reduce head-of-line stalls depending on requirements. Do not copy this harness verbatim into production as a complete streaming queue.

### 6.2. Limitations of the example

- `System.nanoTime()` wraps in-memory submission, processing, and merging; it does not measure event ingestion, batch-assembly waits, external queues, DB writes, broker acks, or per-record latency.
- Only five samples and one config shuffle are run. That is illustrative and **insufficient to establish statistical significance for small differences**.
- `List.copyOf` keeps input immutable and `subList` creates views over the backing list, unlike real batching that copies payloads across networks or builds JDBC batches.
- The pool is created before warm-up loops, so pool startup is excluded. In real services, pool lifetimes span many requests.
- Both variants share normalization and filtering logic, so an external business oracle/fixture is still needed to catch shared bugs. The program checks one small fixture; real tests must add malformed rows, nulls, boundary numbers, and duplicates.

To precisely measure tiny CPU segments, use **JMH** with warm-up, forks, result consumption, and proper statistics. To select `batchSize`/`concurrency` for a complete service, run **end-to-end load tests** against realistic workloads and downstreams alongside JFR, profilers, and DB/HTTP/broker metrics.

## 7. Extending experiments to I/O and streaming

In pipelines with JDBC, HTTP, or brokers, batch size governs round-trips, payload size, and transaction scope. Worker count drives **concurrent open requests** and downstream load.

Example DB sink:

```text
input -> buffer B rows -> executeBatch()
      -> wait for commit/ack -> update published counter
```

Measure **from record receipt to confirmed commit**, separating batch-fill wait, queue wait, statement prep, DB execution, and commit. Measuring only `executeBatch()` can lure you into huge batches that keep the first record in each batch waiting far too long.

Points to check:

- Optimal JDBC batch size need not equal CPU processing chunk size. Filtering may also reduce rows actually reaching the sink.
- If `C` exceeds useful connections, extra workers merely inflate `pool.acquireWait`. Monitor pool waits, timeouts, and active transactions.
- With REST/HTTP, cap in-flight requests and check whether the HTTP client is blocking or non-blocking. `CompletableFuture.supplyAsync` running blocking I/O still ties up a worker thread while waiting.
- In streaming, a **max batch size** usually pairs with a **max wait time** so sparse streams do not stall records indefinitely—e.g., flush at 500 records **or** after 100 ms (both illustrative numbers requiring measurement).
- With Kafka or similar brokers, fetch size, poll size, producer batching, and consumer count follow different contracts from application batching; never collapse them into one setting.
- In distributed engines, partition counts, key skew, shuffle cost, and network speed limit scaling gains. Adding workers helps little if one hot key dominates work.

A pipeline with backpressure must be measured at the **point where input begins blocking or rejecting**, not only inside workers. If arrival rate persistently exceeds service rate, backlog grows even when initial throughput looks strong. Throttle intake, cap in-flight work, adjust resources, or fix the bottleneck; enlarging buffers indefinitely only delays failure.

## 8. Choosing configurations under competing targets and constraints

Often two configurations cannot be ranked by one number alone:

| Hypothetical config | Throughput | p95 end-to-end | CPU | Notes |
| --- | --- | --- | --- | --- |
| A | Meets SLO | Low | Moderate | Balanced candidate |
| B | Higher than A | Violates SLO | High | Disqualified if latency is a hard constraint |
| C | Near A | Lower than A | Lower than A | Re-test under varying load |

This table shows **hypothetical qualitative scenarios**, not empirical measurements. First eliminate configs violating correctness, p95/p99, error rate, or memory/connection budgets. Among remaining candidates, compare resource cost per valid record, inter-run variance, and SLO headroom. This follows the **Pareto frontier** approach—identifying options not strictly dominated across all criteria.

Never test only at average load. Test sudden bursts, hot-key skew, shifting invalid-record ratios, slow downstreams, timeouts, and worker restarts. A config running smoothly at 50% load can build unstable queues at 90% sink capacity.

## 9. Common measurement mistakes

| Mistake | Why it misleads | Remedy |
| --- | --- | --- |
| Comparing a single run | JIT, caches, GC, and background load skew results | Warm up, repeat runs, and report distributions |
| Counting only received records | Retries or failures keep counters high | Separate accepted, processed, published, attempts |
| Measuring task runtime without queues | Hides rising p95 end-to-end latency | Measure ingress, batch assembly, queue, execution, ack |
| Changing `B` and `C` together then guessing | Cannot isolate each parameter's effect | Use experimental matrices and profiling |
| Ignoring output correctness | Config is faster because it drops data or filters wrong | Reconcile checksums, counts, multisets, business totals |
| Running only tiny cache-warm datasets | Mismatches production distributions | Use representative datasets and traffic patterns |
| Adding workers without watching downstream | Connection saturation, timeouts | Monitor pools, rate limits, queues, sink latency |
| Confusing batch size with fetch/transaction size | Hard to interpret outcomes | Name each layer's parameter separately and record configs |
| Running right at max capacity limits | Zero headroom under load swings | Choose stable operating points with error/resource margin |
| Relying on high throughput despite terrible p99 | Subset of records stalls severely | Track full latency distributions and fairness |

For keyed stateful pipelines, raising parallelism can alter event order. Tests must prove merged results remain valid or restrict per-key concurrency appropriately. Performance tuning **must never** change filter/join/window semantics, lose records, or break idempotency.

## 10. Practice exercises

**Exercise A — Sweeping two parameters:** run `BatchParallelExperiment` across several input sizes. Log `B`, `C`, median duration, and throughput into a separate table. Identify the fastest config in your test environment along with variance observations and measurement caveats.

**Exercise B — Correctness before speed:** add an `eventId` field and increase duplicates, malformed rows, and nulls per contract. Write an oracle for totals, accepted counts, rejected counts, and published events. Prove changing `B,C` never alters logical results or double-counts retries.

**Exercise C — Timeout-bounded batching:** simulate a source arriving at 20 records/second; compare `B=100` without a deadline against `B=100` with a 200 ms flush timeout. Measure **per-record latency** from arrival to processing, not just batch execution time.

**Exercise D — Downstream saturation:** simulate a sink capped at four concurrent calls. Sweep workers across 1, 2, 4, 8, and 16 while measuring throughput, queue wait, and timeouts. Explain why `C=16` may bring no gains despite more workers.

**Exercise E — Streaming and hot keys:** generate an event distribution heavily skewed toward one `customerId`, comparing keyed partitioning against round-robin/random partitioning. Preserve state/window semantics; propose per-partition backlog monitoring and hot-key detection.

**Pass criteria:** clearly state units of `B` and `C`, build a baseline-backed test matrix, measure throughput alongside latency and resources, verify invariant business outputs, explain saturation points, and select a configuration meeting operational constraints. Strong performance in DATA_PROCESSING means **reliably processing accurate data volume within required resource and time budgets**, proven by reproducible measurements.
