# Interpreting Results with Percentile Latency in Spring Batch Performance Testing

## 1. Problem: High Throughput Yet Some Chunks Are Very Slow

In the **Performance testing** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is not merely pushing more records per second. We also have to verify that a Spring Batch system scaled via **multi-threaded steps, parallel steps, partitioning, or remote chunking** maintains stable execution times, avoids backlogs, preserves checkpoints, and stays safe under retries and restarts.

Consider a job migrating 10 million transactions:

- Configuration A handles **1,400 transactions/second**; most chunks are fast, with a few slow ones.
- Configuration B handles **1,800 transactions/second**; throughput is higher, yet some chunks wait very long on database locks or broker replies.
- B's average duration can even look lower than A's, while its slowest chunks push the job past its processing window or trigger worker timeouts.
- A test looking only at `mean` or an un-scoped `p99` number without boundary definitions can drive the wrong decision.

**Percentile latency** marks a threshold in the **observed duration distribution**, exposing slow tails (tail latency) that averages easily hide. However, you must measure at **the right boundary**, with enough samples, the right histogram type, and identical load regimes.

After this lesson, you will be able to:

1. Explain `p50`, `p90`, `p95`, `p99`, and `p99.9` and distinguish average, max, and throughput.
2. Compute percentiles from real samples and explain limitations when holding only a few dozen observations.
3. Choose latency boundaries: `read()`, `process()`, `write(Chunk)`, DB commit, queue wait, remote request/reply, `StepExecution`, and `JobExecution`.
4. Know when you can **aggregate histograms** across workers/jobs and why you must never **average p99 values**.
5. Configure Micrometer `Timer`, percentile histograms, and SLO buckets for Spring Batch 5.2.
6. Write PromQL `histogram_quantile`, SLO ratios, and averages from the right counter/histogram series.
7. Read percentiles alongside sample counts, throughput, queue depth, retries, rollbacks, GC, and resource utilization.
8. Spot distortions from warm-up, coordinated omission, dropped timeouts, retry mixes, data skew, and metric cardinality.
9. Design benchmarks comparing local vs. remote scaling on **identical snapshots and correctness invariants**.
10. Choose actions from percentile patterns instead of blindly raising thread counts.

> **Scope:** Java 17+, Spring Batch **5.2.x**, Micrometer, Prometheus, and Spring Boot Actuator if installed. Code snippets are integration examples requiring appropriate context, dependencies, and datasources; do not assume all metrics appear automatically in every deployment. For Prometheus, main queries use **classic histograms**; native histograms use different syntax, covered separately.

## 2. What Is Percentile Latency?

Given `N` observations sharing the same unit and measurement boundary, the **p-th percentile** indicates a threshold at or below which roughly `p%` of observations fall.

- **p50 / median:** the midpoint of the distribution.
- **p90:** roughly 90% of observations do not exceed this threshold.
- **p95:** roughly 95% of observations do not exceed this threshold.
- **p99:** roughly 99% of observations do not exceed this threshold.
- **p99.9:** roughly 99.9% of observations do not exceed this threshold.

**p99 does not mean** "1% of requests definitely time out" or "every request under p99 succeeded": a percentile describes only **observations included in the measured population**, saying nothing by itself about success/failure, timeouts, lost data, or correctness.

If a metric records durations only for `SUCCESS` attempts, omitting failures/timeouts can make p99 look great even while the system drops transactions.

### Labeling the Population Is Mandatory

Compare:

```text
p99(process_item_attempt)  ≠  p99(chunk_write_call)
p99(chunk_write_call)      ≠  p99(chunk_end_to_end)
p99(worker_DB_commit)      ≠  p99(manager_request_reply)
p99(job_execution)         ≠  p99(business_work_order)
```

Two p99s are directly comparable only when they share **boundary, event population, units, load profile, and statistical method**.

## 3. Small-Dataset Percentile Calculation Example

Suppose 20 processor invocations yield sorted ascending durations (ms):

```text
10, 11, 12, 12, 13,
14, 14, 15, 15, 16,
17, 18, 19, 20, 21,
25, 30, 35, 80, 220
```

One simple convention is **nearest-rank**:

```text
rank(p) = ceil(p × N), for 0 < p <= 1
pXX = observation at rank(p) in the sorted list
```

With `N=20`:

| Metric | Nearest-Rank Index | Value |
| --- | ---: | ---: |
| p50 | `ceil(0.50×20)=10` | **16 ms** |
| p90 | `ceil(0.90×20)=18` | **35 ms** |
| p95 | `ceil(0.95×20)=19` | **80 ms** |
| p99 | `ceil(0.99×20)=20` | **220 ms** |
| Max | Largest element | **220 ms** |
| Mean | `617/20` | **30.85 ms** |

This uses **nearest-rank**, not the only definition of quantiles. PostgreSQL's `percentile_cont`, statistical libraries, `histogram_quantile`, and Micrometer client-side percentiles may apply **interpolation or estimation**, returning slightly different numbers on the same data.

### What Matters Here?

- Median is only 16 ms, yet one call took 220 ms.
- Average (30.85 ms) gets pulled upward by the outlier, yet still understates the tail.
- With `N=20`, nearest-rank p99 equals max: **there is no statistical basis to extrapolate true production tail p99** from such a tiny sample.
- If the 220 ms call belonged to a failure omitted from measurements, p99 measures only a cherry-picked subset, introducing severe bias.

## 4. Visualizing Distributions and Long Tails

```mermaid
flowchart LR
    A["p50 = 16ms<br/>50% observations"] --> B["p90 = 35ms<br/>90% observations"]
    B --> C["p95 = 80ms<br/>95% observations"]
    C --> D["p99 = 220ms<br/>99% observations"]
    D --> E["Maximum = 220ms<br/>sample N=20"]
```

This diagram shows milestone ordering **for the `N=20` example**, not proportional spacing along a time axis. Real distributions usually pack most observations in a fast cluster with a long tail driven by I/O waits, GC, lock contention, retries, or network delays.

### Is a Boxplot Enough?

Boxplots help show medians, quartiles, and outliers, yet **p99/p99.9 demand finer tail resolution**. For a job spanning millions of items, inspect histograms or distribution quantiles per window/slice rather than one daily-average boxplot.

**Recommendation:** Always report **N observations**, mean, p50, p95, p99, max, error/timeout rate, throughput, and sampling window together.

## 5. What Does Tail Latency Mean for Batch Workloads?

Batches differ from REST APIs:

- A **`JobExecution`** may run 40 minutes across millions of item attempts.
- A chunk with much slower p99 **ties up worker concurrency** and lengthens end-to-end completion time.
- In **partitioning**, the job waits on the final worker/partition; the tail of partition durations dictates makespan.
- In **remote chunking**, the manager awaits replies and may cap pending chunks; a few slow chunks stall progress or trigger timeouts.
- With a 06:00 data publication deadline, **end-to-end job duration** is the ultimate SLA, while chunk p99 diagnoses root causes.

### Tail Amplification: Multiple Stages Multiply Slowdown Odds

Suppose any single step exceeds a threshold with 1% probability across 100 independent steps:

```text
P(no step exceeds threshold)         ≈ 0.99^100 ≈ 36.6%
P(at least one step exceeds threshold) ≈ 63.4%
```

**This illustrates probability under independence**, not a formula to compute job p99 by adding step p99s. Correlation, concurrency, retries, and scheduling make whole-job distributions more complex. The key point is that **multi-stage pipelines can be sensitive to tail latency at every stage**.

## 6. Which Latency Boundary Should You Measure?

Remote chunking flow:

```mermaid
flowchart LR
    S["Input snapshot"] --> R["Manager read()"]
    R --> C["Assemble chunk"]
    C --> Q[("Request queue")]
    Q --> W["Worker receive"]
    W --> P["Process items"]
    P --> D["Write + DB commit"]
    D --> A["Worker reply"]
    A --> M["Manager receives response"]
```

| Boundary | Start | End | Reflects |
| --- | --- | --- | --- |
| **Item read** | Before `ItemReader.read()` | Return/throw | Reader storage, queries, parsing |
| **Item process attempt** | Before `process(item)` | Return/throw | CPU/API work + retry attempts |
| **Chunk writer call** | Before `ItemWriter.write(Chunk)` | Return/throw | Writer logic/batching; **may exclude commit** |
| **Chunk transaction/commit** | Transaction begin | Commit/rollback terminal | DB locks, I/O, durability |
| **Local executor queue wait** | Task accepted/enqueued | Task starts running | Scheduling and backpressure |
| **Broker queue wait** | Broker receives request | Worker receives delivery | Transport + backlog wait |
| **Worker service** | Receive handler starts | Business commit/terminal handler | Worker capacity |
| **Remote request/reply** | Manager sends/accepts request | Final correlated reply received | Queue + worker + reply transport |
| **`StepExecution` elapsed** | Step starts | Step ends | Overall Step lifecycle |
| **`JobExecution` elapsed** | Job starts | Job ends | End-to-end job execution |
| **Business work-order elapsed** | Input/work order admitted | Final business result visible | True SLA; may span multiple job attempts |

**Never treat `spring.batch.chunk.write` as "commit p99"** if the timer wraps only writer invocation. DB commit can occur outside `write()` returning depending on transaction boundaries.

### Time-to-First-Item and Time-to-Last-Item

On huge batch files, `p99(item.process)` alone misses:

- Job startup and manifest loading.
- Reader restarts skipping millions of leading lines.
- Partition distribution and skew.
- Final merge/export and publication.
- External queue wait before `JobLauncher`.

Record **end-to-end job time**, **time to first output**, and **time to last committed/published output** alongside stage percentiles.

## 7. Measurement Discipline Must Stay Consistent

Sound measurement requires:

1. Identifying one operation with a stable correlation/business ID.
2. Defining exact start/end milestones.
3. Using a monotonic clock **within the same process** for durations.
4. Storing values in one consistent unit (e.g., nanoseconds exported as seconds).
5. Tagging outcomes `SUCCESS`/`FAILURE`/`TIMEOUT` or terminal reasons.
6. Avoiding accidentally timing logging, metric publishing, or test-harness setup.
7. Avoiding high-cardinality tags per item.
8. Checking **clock synchronization/skew** when combining cross-process clocks for broker waits, or using same-clock/broker-native metrics.

### Cross-Process Waits Are Harder Than a Stopwatch

Manager timestamp `t_send` on Host A and worker timestamp `t_receive` on Host B:

```text
t_receive - t_send
```

can turn negative if clocks drift. Separating transport latency across hosts requires NTP/PTP clock sync, skew-aware tracing, broker-native metrics, or single-clock-domain measurements. **Use `System.nanoTime()` for intra-JVM durations—never compare raw `nanoTime` across two JVMs.**

## 8. Mean, Median, p95, p99, and Max Answer Different Questions

| Metric | Question Answered | Limitation |
| --- | --- | --- |
| **Mean/average** | Average time cost per attempt? | Heavily skewed by outliers |
| **p50/median** | How fast is a typical item/chunk? | Hides slow tails |
| **p90/p95** | How bad is the slowest 5–10%? | Misses rarer extreme outliers |
| **p99** | Where does the slowest ~1% start? | Needs large samples and full population |
| **p99.9** | How is the rarest tail shifting? | High variance; demands even larger samples |
| **Max** | Slowest recorded observation? | Sensitive to one outlier and test length |
| **Failure/timeout rate** | How many operations failed to finish? | Easily hidden by success-only histograms |
| **Throughput** | Business items completed per unit time? | Can look high despite bad tails or wrong output |
| **Queue age/depth** | How long/how much work sits waiting? | Does not pinpoint worker vs. downstream bottlenecks alone |

**Core trio:** throughput + tail latency + failure rate, paired with data correctness and resource utilization to confirm safe scaling.

## 9. You Cannot Average Percentiles

Two workers with different distributions:

```text
Worker A: 10,000 attempts, p99 = 20 ms
Worker B:     10 attempts, p99 = 900 ms
```

Computing:

```text
(20 + 900) / 2 = 460 ms
```

**is not cluster-wide p99.** Percentiles are non-additive and cannot be averaged like `sum` or `count`; cluster-wide p99 must be computed across **pooled observations** or estimated from compatible histogram buckets.

Even a sample-weighted average of p99s does not produce a valid global quantile. Workers A and B have different distribution shapes; you need the combined distribution or histogram.

### Another Aggregation Mistake

```promql
# Wrong: never average client-side p99s across instances.
avg(batch_worker_latency_seconds{
  quantile="0.99"
})
```

Use histograms so Prometheus aggregates buckets properly across scopes.

## 10. Three Ways to Collect Distributions

| Approach | How It Works | Aggregatable Across Workers? | Trade-Off |
| --- | --- | --- | --- |
| **Raw observations** | Store every duration in traces, logs, or benchmark output | Yes, if full population collected and re-sorted | Storage cost, sampling, PII concerns |
| **Client-side percentiles/summary** | Agent/JVM estimates p95/p99 before export | **Never aggregate quantiles directly** | Fewer buckets, inflexible post-hoc slicing |
| **Classic histogram** | Exports cumulative buckets by `le` bounds | **Yes**, if bucket schemas match | Estimation accuracy depends on bucket width |
| **Native histogram** | Exports native exponential histograms | **Yes**, with Prometheus support | Requires compatible exporter/backend/config |

Micrometer provides `Timer.publishPercentileHistogram()` and `Timer.publishPercentiles(...)` with distinct semantics:

- `publishPercentileHistogram()` emits histogram buckets so backends like Prometheus compute quantiles and **aggregate across dimensions**.
- `publishPercentiles(0.5, 0.95, 0.99)` computes client-side percentiles per meter, which **must never be averaged into global percentiles**.
- `serviceLevelObjectives(Duration...)` adds explicit bucket boundaries useful for exact SLO compliance ratios.
- `minimumExpectedValue` / `maximumExpectedValue` bound generated bucket ranges to control memory and cardinality.

Never enable histograms on every Timer across thousands of tag combinations needlessly: **buckets × tag combinations × instances** drives time-series cost.

## 11. Classic Histograms and How Interpolation Affects p99

A classic histogram exports **cumulative buckets**:

```text
le="0.01" : 40 observations <= 10 ms
le="0.05" : 87 observations <= 50 ms
le="0.10" : 95 observations <= 100 ms
le="0.50" : 99 observations <= 500 ms
le="+Inf" : 100 observations total
```

If p99 falls inside the `100–500 ms` bucket, Prometheus **interpolates** across that range instead of knowing exact raw values. Wide buckets near an SLO threshold can distort estimated p99 significantly.

**Important:** Buckets are cumulative. `le="0.5"` already includes all observations in `le="0.1"`—never sum buckets as disjoint sets.

### SLO Buckets Measure Targets Accurately

Suppose the goal is `95% of worker service durations <= 200 ms`; configure bucket `le="0.2"`. Use that exact bucket to compute the **fraction meeting the threshold** without quantile interpolation.

If your bucket layout only has `le="0.1"` and `le="0.5"`, you cannot get the exact `<= 0.2s` ratio from a classic histogram; `histogram_quantile` can only interpolate an estimate without recovering raw data.

## 12. Built-In Timers Provided by Spring Batch 5.2

Spring Batch 5.2 registers built-in metrics under the `spring.batch` prefix via Micrometer's global registry:

| Micrometer Meter | Type | Scope |
| --- | --- | --- |
| `spring.batch.job` | Timer | `JobExecution` duration |
| `spring.batch.job.active` | Long-task timer | Currently running job |
| `spring.batch.step` | Timer | `StepExecution` duration |
| `spring.batch.step.active` | Long-task timer | Currently running step |
| `spring.batch.item.read` | Timer | `ItemReader.read()` duration |
| `spring.batch.item.process` | Timer | `ItemProcessor.process()` duration |
| `spring.batch.chunk.write` | Timer | `ItemWriter.write(Chunk)` duration |

Timer tags vary by metric: `spring.batch.job` carries `name`, `status`; `spring.batch.step` carries `name`, `job.name`, `status`; read/process/write carry `job.name`, `step.name`, `status`. `status` on item/write timers can be `SUCCESS` or `FAILURE`.

**Do not** assume these timers enable percentile histograms automatically. Micrometer Timers record `count/sum/max` without `_bucket` series unless distribution histograms are enabled for the target registry.

### Read Each Timer's Semantics Carefully

- Item process timer measures **one processor call**; retries emit additional observations.
- Chunk write timer measures **one writer invocation**, not queue wait, middleware replies, or commits.
- Step timer tracks whole step duration, yet **each `StepExecution` is one observation**; a job with a handful of steps cannot yield reliable p99.
- Job timer measures individual executions without automatically aggregating restart attempts into multi-run business work-order durations.
- Long-task timers observe in-flight jobs/steps and **do not behave like regular completed-Timer percentile histograms**.

## 13. Spring Boot Actuator / Micrometer Configuration

If your app uses Spring Boot + Actuator + Prometheus registry, reference configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,info,prometheus"
  metrics:
    tags:
      application: "scaling-batch"
    distribution:
      percentiles-histogram:
        "spring.batch.item.process": true
        "spring.batch.chunk.write": true
      slo:
        "spring.batch.item.process": "10ms,50ms,200ms,1s"
        "spring.batch.chunk.write": "50ms,200ms,1s,5s"
```

**Conditions for use:**

- This is a **Boot 3.x-style configuration example**; verify property binding and registry behavior on your exact version.
- Exposing `/actuator/prometheus` requires Actuator + Prometheus registry dependencies, endpoint exposure, and proper security—it is not created by standalone Spring Batch.
- `spring.batch.chunk.write` reflects writer-call latency, **not job completion SLA**.
- Percentile histograms expand series counts and memory; enable them selectively on timers you actively analyze.
- Tags like `status` split one metric into `SUCCESS` and `FAILURE` populations; PromQL must group or filter intentionally.
- Never expose metrics endpoints unauthenticated publicly; enforce auth, network policies, or internal TLS.

**Verify in runtime:** check `/actuator/prometheus` directly to confirm `spring_batch_item_process_seconds_bucket` actually exists before concluding p99 equals zero.

## 14. Java: Instrumenting a Processor with a Histogram Timer

Wrap the processor without altering business transformations:

```java
public final class TimedProcessor<I, O>
        implements ItemProcessor<I, O> {

    private final ItemProcessor<I, O> delegate;
    private final MeterRegistry registry;
    private final Timer success;
    private final Timer filtered;
    private final Timer failure;

    public TimedProcessor(
            ItemProcessor<I, O> delegate,
            MeterRegistry registry) {

        this.delegate = delegate;
        this.registry = registry;

        success = createTimer("success");
        filtered = createTimer("filtered");
        failure = createTimer("failure");
    }

    private Timer createTimer(String outcome) {
        return Timer.builder("batch.worker.process.attempt")
                .description("One ItemProcessor invocation")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(10),
                        Duration.ofMillis(50),
                        Duration.ofMillis(200),
                        Duration.ofSeconds(1))
                .minimumExpectedValue(Duration.ofMillis(1))
                .maximumExpectedValue(Duration.ofSeconds(10))
                .register(registry);
    }

    @Override
    public O process(I item) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        Timer target = failure;

        try {
            O result = delegate.process(item);
            target = result == null ? filtered : success;
            return result;
        } finally {
            sample.stop(target);
        }
    }
}
```

### What Is Right and What Is Still Insufficient

**Right:**

- Every `process` call uses the same clock domain.
- Separate `success`/`filtered`/`failure` populations prevent hiding failures.
- `Timer.Sample` holds local per-call state rather than a mutable singleton stopwatch.
- `outcome` tags have exactly three bounded values—zero `itemId` or correlation IDs.
- `Timer` instances register once at bean construction rather than per item.

**Insufficient:**

- The timer measures **processor attempts**, not uniquely committed business items.
- Exceptions thrown here may trigger retries, generating multiple failure/success observations for one item.
- `filtered` means the processor returned `null`, not business publication success.
- The timer excludes DB commits, broker waits, and queue time.
- In-JVM counters reset on process restarts and never replace business audits.
- `minimumExpectedValue` and `maximumExpectedValue` shape bucket bounds, **not timeouts or automatic rejections**; out-of-range durations still need proper exporter/evaluation handling.

## 15. Java: Instrumenting Writer Calls Without Mislabeling Them as Commit Timers

```java
public final class TimedWriter<T> implements ItemWriter<T> {

    private final ItemWriter<T> delegate;
    private final MeterRegistry registry;
    private final Timer writerCallTimer;

    public TimedWriter(
            ItemWriter<T> delegate,
            MeterRegistry registry) {

        this.delegate = delegate;
        this.registry = registry;

        writerCallTimer = Timer.builder("batch.worker.chunk.write.call")
                .description("ItemWriter.write invocation duration")
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                        Duration.ofMillis(50),
                        Duration.ofMillis(200),
                        Duration.ofSeconds(1),
                        Duration.ofSeconds(5))
                .register(registry);
    }

    @Override
    public void write(Chunk<? extends T> chunk) throws Exception {
        Timer.Sample sample = Timer.start(registry);
        try {
            delegate.write(chunk);
        } finally {
            sample.stop(writerCallTimer);
        }
    }
}
```

**Measurement boundary:** `write-call` **can finish before the transaction commits**; to measure commit p95/p99, instrument the actual transaction boundary (transaction manager instrumentation, DB driver/observability, or a verified commit-spanning wrapper). Never rename the metric and pretend it includes DB commits. `TimedWriter` times the delegate call regardless of whether it throws, and lacks an `outcome` tag—add failure classification metrics/counters if analyzing errors separately.

## 16. DB Commit Timing Requires a Different Boundary

Example:

```text
Chunk:
  read/process 500 items         50 ms
  ItemWriter.write(...)          80 ms
  Transaction commit             420 ms
  JobRepository/context update   10 ms

Writer-call p99 may be ~80 ms
Transaction p99 may be ~420 ms
Chunk end-to-end ~560 ms
```

These are hypothetical numbers illustrating **measurement scope differences**, not a guarantee of transaction event order across all Spring Batch configurations. The framework or transaction manager may write metadata inside the same transaction depending on setup.

To confirm whether commit is truly the bottleneck:

- Measure JDBC transaction commit latency via proper instrumentation.
- Monitor DB lock waits, connection pool pending counts, WAL/fsync, and query p95.
- Wrap **chunk transactions** with spans/timers when cleanly aligned with the lifecycle.
- Compare against `spring.batch.chunk.write` to isolate latency outside the writer call.
- For APIs or multiple datasources, define matching commit/publish boundaries.

**Never wrap custom transactions arbitrarily outside the framework chunk lifecycle**, as that can break checkpoints and rollback/retry semantics.

## 17. PromQL: Proper p95/p99 for Classic Histograms

Assuming `batch_worker_process_attempt_seconds_bucket` is exported by a custom Timer or exporter:

```promql
# p95 process-attempt latency aggregated across JVM instances,
# filtering to outcome=success only.
histogram_quantile(
  0.95,
  sum by (le) (
    rate(batch_worker_process_attempt_seconds_bucket{
      outcome="success"
    }[5m])
  )
)

# p99 process-attempt latency grouped by role/step tags.
histogram_quantile(
  0.99,
  sum by (le, step_name) (
    rate(batch_worker_process_attempt_seconds_bucket{
      outcome="success"
    }[5m])
  )
)
```

**Adjust queries to match actual tags:** the `TimedProcessor` wrapper in Section 14 only tags `outcome` and has no `step_name`; the second query **works only if your app actually attaches `step_name`**. Otherwise grouping by `step_name` won't behave as expected. Never assume tags exist just from variable names.

### Rules for Aggregating Classic Histograms

- Apply `rate(..._bucket[5m])` **before** `sum`.
- Preserve `le` inside `sum by` so `histogram_quantile` sees bucket boundaries.
- Aggregate only series sharing **identical measurement boundaries, units, and compatible bucket layouts**.
- On built-in Spring Batch timers, filter `status="SUCCESS"` or report success and failure intentionally.
- Never combine item process durations and chunk write durations into one "job p99."
- Query outputs are **estimates** over histogram buckets and 5-minute windows, not exact percentiles of raw records.

**Do not use:**

```promql
# Wrong: client-side percentiles cannot be averaged.
avg(batch_worker_process_attempt_seconds{
  quantile="0.99"
})
```

## 18. PromQL: Percentiles and Means Are Different Calculations

On the same histogram:

```promql
# p50
histogram_quantile(
  0.50,
  sum by (le) (
    rate(batch_worker_process_attempt_seconds_bucket{
      outcome="success"
    }[5m])
  )
)

# p99
histogram_quantile(
  0.99,
  sum by (le) (
    rate(batch_worker_process_attempt_seconds_bucket{
      outcome="success"
    }[5m])
  )
)

# Mean, via sum of durations / observation count.
sum(rate(batch_worker_process_attempt_seconds_sum{
  outcome="success"
}[5m]))
/
sum(rate(batch_worker_process_attempt_seconds_count{
  outcome="success"
}[5m]))
```

Mean from `sum/count` is the **mean of observations** in that window, distinct from any percentile. In Prometheus, classic histogram Timer durations typically export in **seconds**, not milliseconds. Set Grafana units to seconds or multiply by `1000` for milliseconds—never read `0.35` seconds as `0.35 ms`.

### Sample Count in the Window

```promql
sum(increase(batch_worker_process_attempt_seconds_count{
  outcome="success"
}[5m]))
```

`increase` can return **extrapolated/fractional values** due to scrape window alignment rather than exact integer counter deltas. Treat it as a volume indicator; for exact benchmark sample counts, read raw counts from the test runner/source directly.

## 19. PromQL: Computing SLO Attainment Ratios Directly

If a custom Timer publishes a bucket at `le="0.2"` (200 ms), compute:

```promql
# Fraction of successful process attempts <= 200ms
sum(rate(batch_worker_process_attempt_seconds_bucket{
  outcome="success",
  le="0.2"
}[5m]))
/
sum(rate(batch_worker_process_attempt_seconds_count{
  outcome="success"
}[5m]))
```

**Condition:** bucket `le="0.2"` must actually be published. Otherwise the query fails—never casually swap in `le="0.25"` when the SLA says 200 ms.

### Counting Failures and Timeouts as SLA Breaches

If the target is **95% of business operations completing successfully within 200 ms**, the denominator **must not include only success attempts**. Track **logical operations** recording both successful latencies and failed/timed-out outcomes, or pair `total admitted` and `successful before deadline` counters to compute the true success-under-deadline ratio.

Example business SLI:

```text
good_operations = unique accepted work orders
                  completed successfully <= deadline

eligible_operations = unique accepted work orders
                      within SLO scope

SLI = good_operations / eligible_operations
```

This ratio differs from "95th percentile of `ItemProcessor.process` success latency." A job with 50 ms processor p95 that loses 30% of requests still **fails** the business SLO.

## 20. Native Histograms vs. Client-Side Summaries: Never Mix Syntaxes

For **classic histograms**:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(batch_worker_process_attempt_seconds_bucket[5m])
  )
)
```

For **native histograms** actually ingested and stored under the metric base name with histogram samples:

```promql
histogram_quantile(
  0.99,
  sum(rate(batch_worker_process_attempt_seconds[5m]))
)
```

**Never drop `_bucket` for the base name unless your registry and exporter actually enable native histograms.** The second syntax applies only when both Prometheus and your exporter support native histograms.

With **client-side quantiles** (`quantile="0.99"`), you can inspect p99 for **one meter/instance**, yet never aggregate via `avg` across pods. Choose your collection method based on analytical needs and observability cost.

## 21. Reading Results Across Time Windows Instead of One Number

A histogram query over `[5m]` measures the distribution of **observations recorded inside that window**. A good dashboard table:

| Window | Observations | p50 | p95 | p99 | Conclusion |
| --- | ---: | ---: | ---: | ---: | --- |
| 00:00–00:05 | 50,000 | 18 ms | 70 ms | 210 ms | Steady |
| 00:05–00:10 | 52,000 | 20 ms | 95 ms | 450 ms | Tail degrading |
| 00:10–00:15 | 49,000 | 20 ms | 200 ms | 1,800 ms | Check DB locks / GC / retries |
| 00:15–00:20 | 49,500 | 18 ms | 80 ms | 260 ms | Recovering |

**Hypothetical data.** Do not infer from p99 = 1,800 ms that 1% of items timed out unless timeout thresholds and outcomes were recorded. Cross-check data sources, retries, timeouts, and outputs.

### Why Whole-Job Aggregation Differs from 5-Minute Windows

Averaging the p99s of four 5-minute windows does not equal the 20-minute global p99. For global p99, aggregate buckets across the entire interval using compatible bucket layouts or use raw benchmark samples. **Never average the four p99 values in the table.**

A short 90-second job may not produce enough samples for a meaningful `rate(...[5m])` graph when most of the 5-minute window is idle; adjust windows and collection methods accordingly.

## 22. Bias from Warm-Up, JIT, Connections, and Caches

Java benchmarks often exhibit:

- Slow initial file/connection opens.
- JVM JIT compilation, class loading, and bean initialization.
- Cold DB buffer caches, uncached query plans, and cold object-store fetches.
- Broker consumers not yet subscribed or un-warmed connections.
- Stabilizing CPU/GC and shifting service latency after a few minutes.

### Both Measurements Have Value

1. **Cold-start latency:** time to start a `JobExecution` and finish early chunks right after deploy or restart.
2. **Steady-state latency:** `process`/`write`/`reply` distributions once workloads and resources stabilize.

Never exclude cold starts from SLAs automatically if production runs short jobs or cold starts sit on the critical deadline path. When reporting steady state, document warm-up duration and sample-trimming criteria, and publish cold-start results separately.

### Never Benchmark Using One Unit-Test Stopwatch

A single `System.nanoTime()` wrapping `process()` on a laptop **cannot** determine production Spring Batch p99. Use a proper harness collecting many observations over identical input snapshots, concurrency, DB/broker setups, and resource quotas, with sound statistical reporting.

## 23. Coordinated Omission: The System Stops Accepting Work So p99 Looks Good

This is a major trap when benchmarking throughput and latency.

A **closed-loop load generator** behaves like:

```text
send request
wait until complete
send next request
```

If one request stalls for 5 seconds, the generator sends nothing else for those 5 seconds. The histogram logs **one slow observation** and omits all work orders that should have arrived during the stall. Observed p99 then **understates what fixed-arrival workloads actually suffer**.

**Open-loop / arrival-controlled load** emits work on a schedule (e.g., 1,000 items/s), recording `scheduledAt` and `completedAt`. When the server stalls, backlog and queue waits grow, so latency measured from **scheduled/admitted work** faithfully reflects queueing delays.

### In Spring Batch

- When workers slow down, a remote chunking manager may cap in-flight requests and **slow dispatch**.
- If a benchmark measures only `worker process()` on received chunks, p99 looks flat even as business work orders pile up upstream.
- In a local sequential step, the reader reads only after downstream finishes, so there is **no reader→processor queue** like in multi-stage pipelines.
- Track **logical input arrival time**, processing start, commit time, and end-to-end `JobExecution`/business work-order completion.

Do not force unbounded ingestion just to avoid coordinated omission: admission/queue limits still protect resources. Instead, explicitly report **rejected/deferred arrivals** rather than hiding them.

## 24. Percentiles Skew When Timeouts, Failures, and Retries Are Excluded

Suppose 1,000 chunks run:

```text
900 chunks succeed under 200ms
50 chunks succeed in 1–5s
50 chunks time out or never get a terminal response
```

If the histogram records `SUCCESS` only, sample size is **950**, and p99 covers only those 950. **The 50 non-terminal chunks vanished from the sample**—under a 2-second end-to-end SLA, they are failures/breaches.

### Right Way to Measure

- Count all `accepted/admitted logical operations`.
- Count `success / failure / timeout / cancellation` per policy.
- Record durations from accepted to terminal whenever terminal, including failure durations where relevant.
- For non-terminal requests, monitor **in-flight age / oldest work age** so they never disappear from reports.
- When one business item retries three times, separate **attempt latency distribution** from **logical item completion latency** across attempts.
- Never turn `JobExecution FAILED` into 0 ms or drop it from benchmarks silently.

### Retry Amplification

```text
Input unique work orders: 1000
Process attempts:         1500
Final committed outputs:  980
Unresolved/failed:        20
```

`p99(process_attempt)` across 1,500 attempts differs from `p99(business_complete)` across 980 completed items. Attempt distributions can look crisp even while items retry repeatedly and take minutes to settle.

## 25. Sample Size: p99.9 Needs Far More Observations Than p95

For independent, identically distributed samples:

- p99 describes the **slowest 1%**.
- p99.9 describes the **slowest 0.1%**.
- With 100 observations, the p99 tail holds roughly one sample; p99.9 essentially equals max.
- With 1,000 observations, the 0.1% tail holds roughly **one** sample.
- With 100,000 observations, the 0.1% tail holds roughly **100** samples—much steadier, though still subject to autocorrelation, non-stationarity, and bucket resolution.

This is **tail-data intuition**, not an exact confidence-interval formula. If latencies are autocorrelated, 100,000 consecutive burst attempts are not 100,000 independent samples.

### Designing Benchmarks for p99/p99.9

- Gather adequate observations from consistent load profiles and representative input distributions.
- Log test duration, arrivals, completions, and per-outcome counts.
- Repeat benchmarks multiple times to measure inter-run variance.
- Compute confidence intervals / bootstrap over **raw samples** (or appropriate methods) before making statistical claims.
- Varying chunk size changes **chunk sample count** even when total items stay fixed; never naively compare p99 stability between `N=200` and `N=100,000`.
- Avoid claiming "p99.9 improved by 2%" when histogram buckets are coarse or tail counts are tiny.

## 26. Throughput and Latency Can Move in Opposite Directions

Assume identical snapshot, rules, and verified business output:

| Configuration | Committed items/s | p50 chunk total | p95 chunk total | p99 chunk total | Error rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| A: 4 workers | 1,400 | 35 ms | 130 ms | 480 ms | 0.01% |
| B: 8 workers | 1,800 | 25 ms | 180 ms | 1,200 ms | 0.15% |
| C: 6 workers | 1,650 | 30 ms | 145 ms | 510 ms | 0.02% |

**Hypothetical data**; every pXX uses the same **chunk total** boundary and measurement method.

- B achieves peak throughput yet suffers much worse p99 and error rates.
- A keeps p99 lowest with lower throughput.
- C offers a balanced choice **if SLAs, cost, and resources permit**.
- You cannot pick the best option without business deadlines, max backlog age, cost, and correctness requirements.

**Selection rule:** Filter first for configs that **PASS business correctness + restarts**, check SLAs, then optimize throughput and resource cost among valid candidates.

## 27. Latency by Stage: Locating the Bottleneck

A benchmark reports:

```text
p50(process) = 5ms,       p99(process) = 30ms
p50(write)   = 25ms,      p99(write)   = 80ms
p50(commit)  = 40ms,      p99(commit)  = 1,200ms
p50(reply)   = 75ms,      p99(reply)   = 1,800ms
```

**Never sum all four p99s to compute end-to-end p99.** Tail spikes happen on different observations, boundaries may overlap, and reply latency may **already wrap** process/write/commit.

Symptom-to-hypothesis guide:

| Symptom | Hypothesis | Corroborating Evidence |
| --- | --- | --- |
| High `read()` p99 | Slow DB query, file, or network | Storage latency, indexes, GC, page faults |
| High `process()` p99, CPU saturated | CPU algorithm, JIT, or serialization | JFR CPU samples, allocation profiles |
| High `process()` p99, CPU low | External API wait | HTTP p99, quotas, timeouts |
| High writer-call p99 | JDBC batching or write locks | DB plans, rows/chunk, lock waits |
| High commit p99, low writer-call | Transactions, WAL/fsync, or locks | DB logs, transaction instrumentation |
| High reply p99, low worker service | Broker queues or reply transport | Ready/unacked/in-flight, lag age |
| Chunk p99 looks fine, `JobExecution` huge | Source bottleneck, skew, final merge, scheduling | Step/partition makespan, Job startup/restarts |
| p50 steady, p99 spikes with threads | Lock contention, DB pool, GC | Pool pending, `BLOCKED` threads, throttling |
| Low p99, low throughput, growing backlog | Throttled producer or selective sampling | Admission/rejects, deferred work, queue age |

## 28. Queue Wait vs. Service Time: Do Not Conflate Them

In an asynchronous pipeline:

```text
T_end_to_end = T_queue_wait + T_worker_service + T_reply_wait
              + other boundaries if any

T_worker_service = T_process + T_write + T_commit + overhead
                   within instrumentation-defined scope
```

**This decomposition holds per individual observation**, not as a quantile formula. In general:

```text
p99(A + B) ≠ p99(A) + p99(B)
```

If `p99(queue_wait)` climbs from 100 ms to 5 s while `p99(worker_service)` stays 100 ms, the bottleneck is scarce workers, prefetch/backpressure, or old backlog—not a slow processor.

### Little's Law in Steady State

```text
L = λ × W

L: average outstanding work inside the exact scope
λ: steady throughput of the same work units
W: average residence time inside the scope
```

Little's Law applies to **means**—**never infer p99 directly from queue depth**. A queue averaging 1,000 items at 500 items/s implies ~2 s mean residence in steady state, not `p99 = 2 s`.

## 29. Multi-Threaded Steps: Percentiles Must Accompany Thread Safety

Adding `TaskExecutor` to a chunk step raises concurrency, yet reader/processor/writer may share state inside **the same `StepExecution`**. `@StepScope` does not give each chunk thread a separate reader.

An A/B benchmark should maintain:

- Identical item sets, chunk size, input snapshot, and processor rules.
- `read/process/write` p50/p95/p99, throughput, and thread utilization.
- DB connection pool, lock waits, and rollbacks.
- `StepExecutionContext` checkpoint/restart tests.
- Data completeness and duplicate-business-key checks.
- Output ordering if required by contract.

**Never accept a config with better p99 that drops or duplicates items on restart.** That is no longer a valid optimization.

### Tail Shape Under Lock Contention

Threads competing for one monitor:

```text
95% acquisitions:   <5 ms
 4% acquisitions:  50–200 ms
 1% acquisitions:  >1 s
```

p50 stays low while p99 spikes; thread dumps and JFR monitor contention events confirm it. Adding more threads only worsens the tail.

## 30. Parallel Steps and Partitioning: Latency of the Slowest Partition

In local/remote partitioning, each worker gets its own `StepExecution`. The job finishes once required partitions reach terminal states.

Example:

```text
P0:  80 s
P1:  82 s
P2:  78 s
P3: 440 s
```

Average partition duration is 170 s, yet **manager makespan cannot drop below ~440 s** while waiting for P3. With only four partitions, **p99 partition duration has no solid statistical meaning**; inspect **slowest partition, skew, rows processed, bytes, and resource waits**.

### When Is Partition p99 Useful?

Across repeated snapshots or hundreds of partitions, partition-duration distributions help catch skew. Still distinguish:

- p99 across mixed tiny/large partitions may simply mirror size distributions.
- How `StepExecution` p99 accounts for retries and failures.
- Jobs with different partition counts aren't directly comparable by partition p99.
- Total job time also includes manager overhead, merges/publication, and reader startup.

**Never use p99 of four partitions to claim a daily job SLA is proven.** Pair it with makespan and max partition duration.

## 31. Remote Chunking: Request/Reply Percentiles and Late Responses

In remote chunking, the manager reads and dispatches chunks; remote workers process/write and return `ChunkResponse`s, often completing out of dispatch order.

Track **three distinct distributions**:

1. **Manager dispatch-to-reply duration:** spans queue wait, worker processing, DB commit, and reply transit within defined boundaries.
2. **Worker service duration:** receive → terminal write/commit on the worker.
3. **Business work-order duration:** from input admission to output completion, possibly spanning manager waits and retries.

Example:

```text
Manager request/reply p99 = 5 s
Worker service p99        = 300 ms
Broker ready age          = several seconds
```

Backlog/transport wait likely dominates. Still verify per-chunk **correlation**, ready/unacked queues, manager in-flight counts, and timeouts before concluding.

### Timeouts Do Not Prove Workers Didn't Commit

If the manager times out at 3 s while the worker committed at 2 s and lost the reply, unconfirmed requests may replay. Never record timeout durations as success latencies or let the manager forge completion.

Tests must cover:

- Lost, late, and duplicate replies.
- Worker commits completing before ACK/reply.
- Manager restarts while workers remain in-flight.
- Idempotent writers and `JobRepository` reconciliation.
- Request/reply latency paired with failure/timeout rates.

## 32. Failures, Skips, and Restarts Distort Distributions

In Spring Batch:

- `retry` can invoke `ItemProcessor`/`ItemWriter` repeatedly for the same item/chunk.
- `skip` drops invalid items if business rules allow; output count differs from input count.
- `rollback` can reprocess items across transactions.
- `restart` launches a new `JobExecution` for the **same `JobInstance`** when eligible.
- Workers committing external side effects before metadata updates can trigger replays.

**Separate these populations:**

| Population | Observation Unit | Why Needed |
| --- | --- | --- |
| `process_attempt_latency` | Each processor call | Diagnose CPU/API cost |
| `chunk_write_attempt_latency` | Each writer call | Diagnose batching |
| `chunk_terminal_latency` | Each logical chunk reaching terminal state | Measure service/requests |
| `business_item_completion_latency` | Each unique business item from admit to commit | Business SLA |
| `job_execution_duration` | One `JobExecution` | Inspect individual attempts |
| `job_instance_completion_duration` | One logical `JobInstance` across retries/restarts | Full workflow SLA |

A `JobExecution` timer alone **cannot** compute end-to-end work-order duration across multiple `JobExecutions`. When needed, audit `work_order.accepted_at` and `published_at` in durable storage.

## 33. Instrumentation Overhead and Metric Cardinality

Enabling per-`process()` histograms on a 20-million-item job is feasible when label counts stay tiny, yet:

- Every label combination multiplies histogram buckets/time series.
- Tagging `paymentId`, `jobExecutionId`, or `correlationId` explodes series counts.
- Scraping, exporting, and storing series consumes CPU/RAM and can skew benchmarks.
- Per-item instrumentation adds overhead; measure that overhead under real load.
- Observability backends enforce retention and series caps.

### Recommended Tags

```text
job_name = "settlementJob"
step_name = "remotePaymentManager"
worker_role = "manager" | "worker"
stage = "process" | "writer" | "reply"
outcome = "success" | "failure" | "timeout"
pool = "payment-writer"
```

**Never** attach item-level IDs or every `JobExecution` ID as time-series tags. Keep correlation IDs, run keys, stack traces, and per-item timings in **traces, structured logs, or DB audits** with proper sampling and controls.

## 34. Benchmark Scenario: Keep Inputs and Conditions Identical

A performance test specification might look like:

```text
Input snapshot:       2,000,000 business items
Item distribution:    95% simple, 5% complex
Chunk size:           500
Writer:               PostgreSQL upsert
Broker:               RabbitMQ if remote
Run version:          immutable rules v1
Acceptance:           all unique keys present; valid values/version
Service SLO:          p95 chunk reply <= 500ms
Business deadline:    JobInstance completed <= 35 minutes
```

**Illustrative SLOs**, not universal Spring Batch standards.

### What Must Stay Fixed

- Input snapshot and simple/complex record mix.
- CPU quotas/limits, memory, GC, JDK, and Spring Batch versions.
- DB indexes, connection pools, and baseline table state.
- Broker delivery/ACK/prefetch/queue settings if remote.
- Processor behavior, timeouts, and retry policies.
- Chunk size (except in dedicated chunk-size experiments).
- Sort/partition strategies and actual byte/item volumes.
- Warm-up/cold-start policies, test duration, and sample counts.
- Failure-injection/arrival models and co-located background loads.

If chunk size changes from 100 to 1,000, **chunk p99 durations cannot be compared as equal work**: each chunk holds ten times more nominal items. Pair them with **per-item metrics, throughput, and commit overhead**.

## 35. A/B Report for Local vs. Remote Scaling

| Parameter | A: Local Partition, 4 Workers | B: Remote Chunk, 8 Workers |
| --- | ---: | ---: |
| Input | Same 2,000,000 items | Same 2,000,000 items |
| Committed items/s | 1,300 | 1,850 |
| p50 process attempt | 12 ms | 12 ms |
| p95 process attempt | 40 ms | 42 ms |
| p99 process attempt | 95 ms | 100 ms |
| p95 chunk write call | 180 ms | 185 ms |
| p99 request/reply | N/A | 1,800 ms |
| Oldest pending work age | 0.3 s | 4.5 s |
| Total job duration | 26 min | 19 min |
| Error/retry attempts | 0.1% | 0.8% |
| Output correctness | PASS | PASS |

**Hypothetical numbers**; `p99 request/reply` has no direct counterpart in local partitioning, so **do not compare it apples-to-apples** as identical latency.

The sound conclusion is that B delivers better throughput and end-to-end duration on this snapshot, though remote request/reply tails and retry rates need monitoring. Final choice depends on SLAs, broker capacity, cost, and fault tolerance.

## 36. Latency and Capacity: Finding the Saturation Point

A load sweep:

| Active Workers | Committed items/s | p50 Stage | p95 Stage | p99 Stage | DB Pool Pending |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 350 | 12 ms | 40 ms | 85 ms | 0 |
| 2 | 670 | 12 ms | 45 ms | 100 ms | 0 |
| 4 | 1,210 | 14 ms | 60 ms | 160 ms | 1 |
| 8 | 1,620 | 18 ms | 160 ms | 900 ms | 8 |
| 16 | 1,500 | 22 ms | 400 ms | 3,000 ms | 25 |

**Hypothetical data** for identical stage and load profile.

- 8 workers raise throughput yet spike p99; inspect DB pending/locks.
- 16 workers cut throughput and degrade p99 further—indicating capacity passed the optimum.
- If an SLA requires `p99 < 250 ms`, 4 workers may fit better despite lower throughput.
- If job deadline outweighs per-chunk tail and backlog budgets allow, evaluate holistically.

**Do not merely bump `maxPoolSize`:** in `ThreadPoolTaskExecutor`, core→queue→max rules can keep active threads lower than assumed. Measure active threads, pool size, queue depth, rejected tasks, and business commit rates.

## 37. JUnit: Computing Nearest-Rank Percentiles from Raw Samples

A simple helper for **small test datasets** (never hold millions of latencies in a `List` inside production JVMs):

```java
public final class PercentileMath {

    private PercentileMath() {}

    public static double nearestRank(
            List<Double> observations, double quantile) {

        if (observations.isEmpty()
                || !Double.isFinite(quantile)
                || quantile <= 0.0
                || quantile > 1.0) {
            throw new IllegalArgumentException(
                    "Invalid input or quantile");
        }

        List<Double> sorted = new ArrayList<>(observations);

        if (sorted.stream().anyMatch(value ->
                value == null
                || !Double.isFinite(value)
                || value < 0.0)) {
            throw new IllegalArgumentException(
                    "Durations must be finite non-negative values");
        }

        sorted.sort(Double::compare);
        int rank = (int) Math.ceil(quantile * sorted.size());
        return sorted.get(Math.max(0, rank - 1));
    }
}
```

JUnit 5:

```java
@Test
void calculatesNearestRankOnTwentySamples() {
    List<Double> millis = List.of(
            10.0, 11.0, 12.0, 12.0, 13.0,
            14.0, 14.0, 15.0, 15.0, 16.0,
            17.0, 18.0, 19.0, 20.0, 21.0,
            25.0, 30.0, 35.0, 80.0, 220.0);

    assertEquals(16.0,
            PercentileMath.nearestRank(millis, 0.50));
    assertEquals(35.0,
            PercentileMath.nearestRank(millis, 0.90));
    assertEquals(80.0,
            PercentileMath.nearestRank(millis, 0.95));
    assertEquals(220.0,
            PercentileMath.nearestRank(millis, 0.99));
}
```

**This is not "testing Prometheus's algorithm."** Nearest-rank operates on raw samples, while Prometheus `histogram_quantile` interpolates across bucket distributions, so results can differ.

### When Not to Use a Nearest-Rank Helper

With millions of observations or streaming metrics servers, storing all samples in a Java `List` to sort wastes RAM and skews benchmarks. Use proper histograms, TDigest, HdrHistogram, or monitoring backends with documented error bounds.

## 38. JUnit: Micrometer Timer Counts and Duration Boundaries

`SimpleMeterRegistry` lets you unit-test instrumentation without a Prometheus server:

```java
@Test
void timerCountsSuccessfulProcessorAttempts() throws Exception {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    ItemProcessor<Integer, Integer> delegate =
            item -> item * 2;

    ItemProcessor<Integer, Integer> timed =
            new TimedProcessor<>(delegate, registry);

    assertEquals(4, timed.process(2));
    assertEquals(8, timed.process(4));

    Timer success = registry.find(
            "batch.worker.process.attempt")
            .tag("outcome", "success")
            .timer();

    assertNotNull(success);
    assertEquals(2L, success.count());
    assertTrue(success.totalTime(TimeUnit.NANOSECONDS) >= 0.0);

    registry.close();
}
```

This test verifies the metric **counted two processor calls**, without proving Prometheus exported buckets or that p99 measurement is reliable. With `SimpleMeterRegistry`, assert `Timer.count()/totalTime()` to verify wiring; verify classic buckets/PromQL using Prometheus registries or exporter integration tests.

### Testing That Exceptions Are Still Timed

```java
@Test
void timerRecordsFailedAttempt() {
    SimpleMeterRegistry registry = new SimpleMeterRegistry();

    ItemProcessor<Integer, Integer> delegate = item -> {
        throw new IllegalStateException("injected");
    };

    ItemProcessor<Integer, Integer> timed =
            new TimedProcessor<>(delegate, registry);

    assertThrows(IllegalStateException.class,
            () -> timed.process(42));

    Timer failure = registry.find(
            "batch.worker.process.attempt")
            .tag("outcome", "failure")
            .timer();

    assertNotNull(failure);
    assertEquals(1L, failure.count());
    registry.close();
}
```

**Never alter production processor logic solely to inject failures in CI**; keep fault injectors in test profiles.

## 39. Should JUnit Percentile Tests Assert `p99 < 100ms`?

In small unit tests, **avoid hard-coding absolute wall-clock p99 assertions**:

```java
// Flaky; affected by CPU quotas, GC, and noisy CI runners:
assertTrue(elapsedP99Millis < 100);
```

A test running on a developer laptop vs. a shared CI runner yields vastly different latencies.

Instead:

- **Unit tests:** deterministic assertions on logic, observation counts, timeout handling, histogram config, and tag sets.
- **Integration tests:** correctness/retry/restart on brokers/DBs, using timeouts strictly to prevent CI hangs rather than as benchmarks.
- **Dedicated performance tests:** normalized environments, warm-up/steady-state phases, adequate observations, repeated runs, reporting percentiles + confidence/variance.
- **Release gates:** percentile/success-rate SLOs over consistent load profiles, minimum sample floors, and correctness with control-chart/baseline tolerances.

Never declare a single run brushing 1 ms over threshold a confirmed "regression" without evaluating sample noise and bucket precision.

## 40. Evidence-Based Before/After Comparisons

Workflow:

1. Record commit SHA, JDK/Spring Batch versions, and input snapshot hash.
2. Run multiple baseline iterations in an isolated environment.
3. Measure p50/p95/p99, throughput, failures, queue age, and CPU/GC/DB metrics.
4. Make **one primary change**: chunk size, worker count, or DB index.
5. Re-run under identical conditions, preserving statistical metadata.
6. Compare tails and full outcome populations—not median alone.
7. Check DB saturation, retries/rollbacks, and `JobRepository` overhead.
8. Run fault-injection and restart correctness tests on the candidate.
9. Accept only when gains are meaningful and SLAs/correctness PASS.
10. Archive raw results/histogram snapshots with benchmark metadata for audits.

### Example of a Misleading "Improvement"

A new build **skips slow items**, dropping processor p99 from 800 ms to 80 ms. If 1,000 mandatory payments vanish from output, that is a **critical regression**, not an optimization.

Always verify `expected input keys` vs. `committed output keys`, skip/filter rules, and DLQs before comparing percentiles.

## 41. Fault-Injection Tests Explain Tail Latency

| Scenario | Fault / Load Injected | Signals Expected to Rise | Invariant to Uphold |
| --- | --- | --- | --- |
| DB lock | Hold transaction lock for fixed time | Commit/write p99, DB waits | Zero duplicates or omissions |
| Slow external API | Stub 50ms→2s latency | Process p95/p99 | Bounded timeouts and retries |
| GC pressure | Huge payloads, high chunk size | GC pauses, tails | No OOM / safe failure |
| CPU throttling | Lower container quota | Process p95/p99, throttling | Identical committed keys |
| Broker backlog | Cut active consumers | Queue wait / request-reply p99 | Durable ownership |
| Poison item | One persistently failing record | Retry attempts, timeouts/DLQ | Follows business policy |
| Worker commits then loses reply | Block replies | In-flight age / manager timeouts | Idempotent output |
| Manager restart | Kill post-dispatch | `JobInstance` completion time | Same instance, checkpoint/reconcile |
| Partition skew | One giant shard | Slowest partition / makespan | Zero overlapping ranges |
| Queue overflow | Producer > consumer | Rejections / deferred work | Zero silent drops |
| DNS/network jitter | Delay transport | Reply p99, retransmissions | Zero data corruption |
| Late reply | Deliver response post-timeout | Unknown/pending states | Zero double counting |

Not every failure makes p99 **rise**: if errors prevent requests from recording histogram observations, percentiles can look artificially low. Always pair latency with **failure/timeout rates and outstanding work age**.

## 42. Percentiles and Data Across Restartability

Suppose `JobInstance` `settlement-2026-11-25-v1`:

```text
JobExecution A:
  800,000 items committed
  one chunk FAILED
  status FAILED

JobExecution B (restart):
  remaining 200,000 items
  status COMPLETED
```

To measure end-to-end SLA from work-order arrival to final publication, include **incident wait time and both `JobExecutions`**. The `spring.batch.job` timer tracks only observed **`JobExecutions`**; job-timer percentiles across executions do not automatically sum into business order duration.

### What to Preserve When Benchmarking Restarts

- Keep job name + identifying `JobParameters` unchanged on restart.
- Keep snapshot, partition plan, schema, and rule versions immutable per logical run.
- Restore reader/writer `ExecutionContext` checkpoints cleanly.
- Drain/fence/reconcile old in-flight workers before restarting.
- Keep writers idempotent on stable business keys.
- Never mint a random `run.id` to "fix" `FAILED` and accidentally launch a new instance.
- Verify business output completeness/consistency before marking completion.
- Preserve attempt counts and total CPU cost to report retry overhead accurately.

**Never report `p99 = 0` for a `FAILED` execution lacking terminal outputs.** Failures must appear explicitly in reports.

## 43. Runbook When p99 Spikes Unexpectedly

1. **Identify the metric:** `process()`, `chunk.write`, DB commit, reply, or `JobExecution`? Seconds or ms? Which status tag?
2. **Check N samples:** Does the histogram have sufficient volume, or is the window too narrow?
3. **Inspect failures/timeouts:** Were requests omitted from the histogram or left non-terminal?
4. **Compare median/p95/p99/max:** Did only the tail jump, or did the entire distribution shift right?
5. **Check throughput and backlog:** Business commits/s, broker ready/unacked, oldest work age, manager in-flight.
6. **Check CPU/GC/threads:** JVM CPU, heap, GC pauses, pool active/queue, blocked threads.
7. **Check DB/API:** Pending connections, locks, disk I/O, API quotas/p99.
8. **Classify recent changes:** Raised workers/chunk size, altered queries/indexes, new deploy, or arrival burst?
9. **Verify export math:** Compatible histogram buckets, accurate labels, no averaged client percentiles, no misleading counter resets.
10. **Contain overload:** Lower concurrency if DB is saturated; enforce backpressure/admission to avoid unbounded queues.
11. **Vary one variable:** Tune chunk/workers/DB and re-benchmark on the exact snapshot.
12. **Check restarts:** Did failed/late messages trigger duplicate side effects?
13. **Reconcile:** Verify expected unique business keys and payloads rather than treating `writeCount` as fresh inserts.
14. **Verify stabilization:** Confirm p99, oldest work age, and committed/s hold steady beyond a single window.
15. **Document incident:** Source, boundary, sample count, before/after p99, failures, resources, actions, and correctness evidence.

## 44. Common Anti-Patterns

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reporting "p99 = 100 ms" with no measurement boundary | Unclear what is being optimized | Name exact phase, unit, and population |
| Mixing item, chunk, and job durations | Meaningless distribution | Separate timers and bounded tags |
| Averaging worker p99s | Not a global quantile | Aggregate compatible histograms |
| Enabling `publishPercentiles` then aggregating across pods | Client-side quantiles don't aggregate | Use server-side histograms |
| Querying `_bucket` without enabling histograms | No data or false zero | Verify exporter and registry |
| Dropping `le` from `sum by` | `histogram_quantile` loses bucket bounds | Keep `le` |
| Applying `rate` to a latency gauge | Invalid metric semantics | Distinguish counters, gauges, and timers |
| Reading duration seconds as milliseconds | Off by 1,000× | Label and convert units explicitly |
| Missing SLO bucket at the deadline | Inaccurate SLO ratio | Configure exact boundary bucket |
| Enabling buckets with per-item dynamic tags | Time-series explosion and overhead | Use low-cardinality dimensions |
| Concluding production p99 from 20 observations | Unrepresentative sample | Large N and repeated runs |
| Comparing p99 of 10-item vs. 1,000-item chunks | Unequal work units | Normalize with per-item and total metrics |
| Timing only successful attempts | Timeouts/failures vanish | Track outcomes and SLIs separately |
| Closed-loop benchmarks ignoring deferred arrivals | Coordinated omission | Arrival-controlled measurements |
| Profiling CPU hotspots on an idle job | Meaningless profile | Use representative load |
| Summing stage p99s | Quantiles aren't additive | Measure end-to-end directly |
| Treating `chunk.write` timer as DB commit latency | Wrong boundary | Instrument commit boundary directly |
| Step p99 over three partitions | N is far too small | Inspect slowest partition and makespan |
| Treating `queue ready = 0` as zero outstanding work | In-flight, unacked, and retries remain | Track full lifecycle metrics |
| Adding threads when DB pool is saturated | Worse tails and rollbacks | Tune downstream or cap concurrency |
| Skipping payload verification after retries | Fake good performance on bad data | Enforce idempotency and reconciliation |
| Using `JobExecution` duration alone across restarts | Drops outage and recovery duration | Measure end-to-end work-order time |

## 45. Performance Test Design Checklist

- [ ] **Logical work unit** and latency boundaries clearly defined.
- [ ] Units (seconds/ms) and exact start/end conventions documented.
- [ ] Intra-process durations use monotonic clocks; cross-host timestamps enforce clock sync policies.
- [ ] Throughput measured in **unique committed business items/s**.
- [ ] Reported p50/p95/p99, sample counts, max, mean, and failure/timeout rates.
- [ ] Business SLO evaluates accepted vs. successful operations, not successful processor attempts alone.
- [ ] Aggregatable histograms used whenever combining across workers/pods.
- [ ] Client-side percentiles never averaged; histogram bucket schemas align.
- [ ] PromQL `histogram_quantile` uses `rate(..._bucket)` and `sum by (le)`.
- [ ] Explicit SLO buckets configured at deadlines for `<= threshold` ratios.
- [ ] Confirmed `_bucket`, `_count`, and `_sum` actually export at runtime.
- [ ] Never confuse `spring.batch.chunk.write` with DB commit timers.
- [ ] Never confuse `StepExecution` timers with multi-restart `JobInstance` business SLAs.
- [ ] Histogram sample counts are large enough for the reported quantile.
- [ ] Warm-up/cold-start and steady-state reported per business requirements.
- [ ] Coordinated omission controlled; rejected and deferred arrivals tracked.
- [ ] Retries, rollbacks, skips, DLQs, and non-terminal requests recorded.
- [ ] Queue wait, worker service, broker replies, and business completion measured separately.
- [ ] For partitioning, slowest partition and skew tracked—not just p99 over few partitions.
- [ ] For remote chunking, pending chunks, reply timeouts, and idempotency tracked.
- [ ] Input snapshot, rules, JDK, Spring Batch, DB/broker, and resources held consistent across runs.
- [ ] Benchmarks swept across worker counts and chunk sizes varying one variable at a time.
- [ ] CPU, GC, thread, DB pool, and lock metrics captured for tail diagnosis.
- [ ] Low-cardinality monitoring tags used; never attach `runKey` or `paymentId` to time series.
- [ ] Benchmark assertions use statistical confidence/tolerances rather than flaky unit-test wall-clock p99s.
- [ ] Fault-injection tests cover DB locks, API timeouts, broker backlogs, and worker restarts.
- [ ] `JobRepository` never wiped between `FAILED` and restart on the same `JobInstance`.
- [ ] Every candidate config passes completeness, duplicate/idempotency, and payload correctness.
- [ ] Runbook ready when percentiles jump without matching committed/s gains.
- [ ] Final config selected on **SLOs + throughput + resource cost + correctness**.

## 46. Self-Check Questions

**1. What does `p99 = 200 ms` mean?** Within the defined distribution and estimation method, roughly 99% of observations do not exceed 200 ms. It does not prove 1% timed out or that end-to-end job time is under 200 ms.

**2. Why isn't processor p99 equal to `JobExecution` p99?** The processor timer measures single attempts; job duration includes other stages, waits, retries, startup, checkpoints, and publication.

**3. Can you average p99 across 8 worker pods?** No. Aggregate raw observations or compatible histograms first, then compute the quantile.

**4. How does mean differ from median?** Mean is total duration divided by sample count and gets pulled by outliers; median is the 50th percentile of the distribution.

**5. With 20 observations, is nearest-rank p99 reliable for production?** No. It normally collapses to the sample max with insufficient tail data.

**6. Why might `spring.batch.chunk.write` p99 be low while DB commit p99 is huge?** The writer-call timer can finish before transaction commit; those are two separate measurement boundaries.

**7. What is missing from `histogram_quantile(0.99, sum(rate(metric_bucket[5m])))` for a classic histogram?** You must preserve the `le` label: `sum by (le)(...)`.

**8. Is `publishPercentiles(0.99)` enough to aggregate p99 cluster-wide?** No. That emits client-side per-meter quantiles; use `publishPercentileHistogram()` with a compatible backend for aggregation.

**9. If you track only success latency p99 and drop timeouts, is your SLO accurate?** No. Timeouts and failures are outcomes that must factor into business SLIs.

**10. Why can't you sum read + process + write p99s to get chunk p99?** Quantiles aren't additive, tail spikes occur on different items, and boundaries can overlap; measure chunk end-to-end directly.

**11. What is coordinated omission?** When a generator pauses or slows down as the system stalls, omitting latency samples for arrivals that would have occurred under fixed rates.

**12. Queue depth grows while worker process p99 stays flat. Where is the bottleneck?** Likely upstream queues, worker concurrency caps, broker delivery, or DB commits; inspect queue wait, active counts, DB, and throughput.

**13. When is p99.9 meaningful?** When you have large tail sample counts, fine histogram resolution, and SLAs sensitive to rare spikes—still paired with error/timeout rates.

**14. A job has 4 partitions; can partition-duration p99 serve as the SLA metric?** Sample count is far too small; inspect slowest partition, makespan, and results across multiple runs.

**15. Chunk size grows 10× and chunk p99 rises too. Is that automatically a regression?** Not without normalizing by items/work per chunk, committed throughput, and SLAs.

**16. Why does Time-to-First-Output matter for large files?** Startup or restarts may scan/skip through huge files, invisible inside `process()` percentiles.

**17. How do retries distort processor histograms?** Every attempt adds an observation, potentially emitting multiple observations per item; logical completion latency differs.

**18. When can you declare tuning successful?** When on the same snapshot and conditions, **business correctness and restarts PASS**, latency SLOs and error rates pass, and throughput/resource efficiency improve sustainably.

## References

- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html): built-in job/step/read/process/write timers, tags, and Micrometer integration.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): multi-threaded, parallel steps, remote chunking, and partitioning.
- [Spring Batch 5.2 — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html): reader/processor/writer, transactions, and commit intervals.
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html): checkpoints, restarts, and `ExecutionContext`.
- [Spring Batch 5.2 — Testing](https://docs.spring.io/spring-batch/reference/5.2/testing.html): `@SpringBatchTest`, `JobLauncherTestUtils`, and integration testing.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): client-side percentiles, histogram buckets, SLOs, and aggregation.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): Timer API, `Timer.Sample`, counts, sums, and time units.
- [Spring Boot — Production-ready Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator integration and metric distribution settings.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): histogram semantics, quantile aggregation, and SLA buckets.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, and `histogram_quantile` for classic/native histograms.
- [Prometheus — Histograms and Summaries Practice](https://prometheus.io/docs/practices/histograms/): means, buckets, and quantiles across replicas.
- [PostgreSQL — Aggregate Functions](https://www.postgresql.org/docs/current/functions-aggregate.html): `percentile_cont`, `percentile_disc`, and interpretation.
- [Java 17 — System.nanoTime](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/System.html#nanoTime()): intra-process elapsed duration.

**Key takeaway:** **Percentile latency is meaningful only when observation unit, measurement boundary, outcome population, sample count, and estimation method are explicit.** Never confuse `p99(process())` with `p99(chunk commit)` or `JobInstance` SLAs; never average worker p99s or hide timeouts. On large Spring Batch workloads, measure **p50/p95/p99 alongside throughput, queue wait, failures/retries, DB/CPU/GC, correctness, and restarts**, preferring aggregatable histograms with exact SLO buckets. **Successful optimization processes more valid business items within deadline at sensible resource cost**—not merely shrinking one isolated metric's p99.
