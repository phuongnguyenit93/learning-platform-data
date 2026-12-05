# Sustained Throughput Over Time When Scaling Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **instantaneous throughput**, **average throughput**, **sustained throughput**, and genuinely useful business **goodput**.
- Explain why a job with high average throughput can still fail requirements when speed drops, backlogs build, or retry storms occur.
- Measure throughput across time windows, identify **warm-up, steady state, degradation, and recovery** phases, and choose verifiable stability thresholds.
- Combine throughput, latency, backlog, retries/rollbacks, CPU, GC, connection pools, I/O, locks, and `JobRepository` metrics to diagnose bottlenecks.
- Analyze worker-scaling effects across multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking; recognize when bottlenecks shift from CPU to DB/broker.
- Design counters and metrics using **Java 17, Micrometer, and Spring Batch 5.x**, separating approximate telemetry from durable audit records.
- Design long-running load tests, worker-kill/restart tests, capacity plans, and evidence-based concurrency caps.
- Establish throughput SLOs, control backpressure and retry/idempotency, and preserve data quality while scaling.

## 1. The Problem: Fast at the Start Does Not Mean Fast Until the End

The **SPRING_BATCH_SCALING_OPERATIONS** module focuses on scaling Spring Batch for large workloads via multi-threaded steps, parallel steps, partitioning, and distributed architectures—while measuring bottlenecks, guaranteeing thread safety, preserving retry/restart semantics, and operating within real resource limits.

Suppose a job must import **2.4 million transactions in 40 minutes**. Running 8 workers, the dashboard shows throughput hitting **2,500 items/s** during the first two minutes. Yet 20 minutes later, speed drops to **600 items/s**, recovering only after DB pressure eases.

Engineering might report "peak throughput = 2,500 items/s," while the business stakeholder asks: "Will the job finish within 40 minutes, every single run, without dropping or duplicating transactions?"

Those are two completely different questions.

~~~mermaid
flowchart LR
    IN["Snapshot / input source"] --> RD["Readers"]
    RD --> PR["Processors"]
    PR --> WR["Writers"]
    WR --> OUT["Business output commit"]
    OUT --> REC["Reconciliation / publish"]
    RD -. "Read time, queues" .-> M["Metrics"]
    PR -. "CPU, GC, retries" .-> M
    WR -. "DB pool, locks, commits" .-> M
    OUT -. "Unique committed items" .-> M
~~~

**Key idea:** sustained throughput is the ability to maintain a **useful business outcome rate** over a sufficiently long duration under realistic workloads and resource limits—not merely touching a brief peak while caches are warm or queues are small.

## 2. Defining Measurements: Throughput Does Not Equal Goodput

Every metric must clearly define its **unit, scope, and source of truth**.

| Metric | Meaning | Common Mistake |
| --- | --- | --- |
| `read items/s` | Items emitted by the reader per second | Counting items re-read after rollback as new progress |
| `processed items/s` | How often the processor is invoked | Retries/skips inflate invocation counts |
| `write attempts/s` | Items passed to the writer per second | Calling write does not prove the DB committed |
| **Committed business items/s** | Valid business items committed and counted once | Requires explicit deduplication/commit criteria |
| **End-to-end goodput/s** | Useful items clearing all required gates, including contract side effects | Looking only at target tables while ignoring outbox/email/ledger |
| `chunks/s` | Chunks committed/attempted per metric definition | Different chunk sizes prevent direct comparison with items/s |
| `bytes/s` | Data volume crossing network or broker | Larger payloads do not raise business throughput |
| `job throughput` | Total eligible business items / total job duration | Averages conceal mid-run speed drops |

Over a window `[t0,t1)`, define:

~~~text
goodput(t0,t1) =
  business items confirmed validly committed in the window
  / (t1 - t0), in seconds

read_rate(t0,t1) =
  successful read calls / (t1 - t0)

retry_amplification =
  total processing attempts / unique completed business items
~~~

For example, suppose 1,200 items are attempted by the writer in 1 second, of which 200 are replays/duplicates and only 900 new unique items commit. `write attempts/s = 1,200`, yet **goodput = 900 items/s**; the remaining 100 items may be skipped, failed, or uncommitted.

### Distinguishing Snapshots vs. the Same Item Across Multiple `JobInstance`s

A business key might legitimately be reprocessed in a fresh snapshot because business rules require recomputation—not necessarily as an "erroneous duplicate." Therefore, "unique" counters must be keyed by **operation identity** such as `(snapshotId, businessId)` or `(businessWindow, logicalOperationId)` with explicit reprocessing rules. Never run a global `COUNT(DISTINCT id)` when distinct snapshots intentionally reprocess items.

### Throughput and Latency Are Two Different Axes

**Throughput** measures completed items per second; **latency** measures the time from when an item/unit of work enters scope until it completes. Adding workers can raise throughput while worsening latency due to backlogs and contention. Track both, especially in remote chunking and brokered pipelines.

## 3. Why Whole-Job Averages Can Mislead

Suppose a job processes 900,000 items in 15 minutes:

~~~text
Whole-job average = 900,000 / (15 * 60)
                  = 1,000 items/s
~~~

Yet actual progression looks like:

| 5-Minute Interval | Unique Committed Items | Average Goodput in Interval |
| --- | ---: | ---: |
| 00:00–05:00 | 420,000 | 1,400 items/s |
| 05:00–10:00 | 360,000 | 1,200 items/s |
| 10:00–15:00 | 120,000 | 400 items/s |
| **Whole job** | **900,000** | **1,000 items/s** |

Looking only at the job average, speed "hit 1,000." Yet workers degraded to **400 items/s** for a third of the run; if degradation continues, longer runs will miss their SLA.

### Stability Must Be Observed Over Time

Properties to measure:

1. **Throughput level:** mean/median across `goodput_i` windows.
2. **Variability:** range, standard deviation/CV, or p5/p95 **across throughput windows**—not to be confused with p95 item latency.
3. **Trend:** does throughput drift downward steadily over an hour?
4. **Floor compliance ratio:** how many consecutive windows or what percentage of windows stay at `goodput_i >= threshold`?
5. **Recovery:** after an outage, how fast does throughput return to target levels?
6. **Quality:** are retry rates, duplicate attempts, or failed/skipped business items climbing?

No single CV, peak-to-mean ratio, or window duration fits every system. Choose thresholds based on workload variance, SLA, and measurement noise.

## 4. Choosing Measurement Windows and Stability Metrics

### 4.1. Time Windows

- **10–30 seconds:** quickly catches spikes, GC pauses, and retry storms; noisy when chunks commit in bursts.
- **1 minute:** suited for operational dashboards and moderate trend observation.
- **5 minutes:** smooths short-term noise, revealing sustained throughput and capacity.
- **15–30 minutes:** detects slow degradation, resource leaks, or shifts across data distributions.
- **Whole job:** essential for end-to-end SLA evaluation, though **never a replacement** for internal windows.

Use non-overlapping windows when computing SLA pass rates over discrete intervals; use rolling windows for trend graphs and alerting. Overlapping rolling windows produce correlated statistics, so never claim "80% of independent intervals passed" from heavily overlapping rolling windows.

### 4.2. Average, Median, p5, and Coefficient of Variation

Given `n` equal windows with rates `x1...xn`:

~~~text
mean = (x1 + ... + xn) / n

stddev = sqrt( sum((xi - mean)^2) / n )

CV = stddev / mean, if mean > 0

p5(window goodput) = low percentile across xi
p95(window goodput) = high percentile across xi
~~~

**Low CV** indicates low relative fluctuation around the mean, yet **low CV alone is insufficient**: a job stuck at `300 items/s` when the SLA requires `900 items/s` has a CV near 0 while failing its target.

**Low p5 throughput** exposes speed-drop windows, whereas high p95 item latency signals slow individual items. These are two distinct distributions.

### 4.3. Illustrative SLOs, Not Spring Batch Defaults

Assuming stable input workload and a clearly defined steady-state phase, require:

- In at least **95% of 5-minute windows**, goodput reaches **≥ 900 unique business items/s**.
- No **3 consecutive windows** fall below `800 items/s` while inputs and contracted capacity remain available.
- The entire `JobInstance` completes and passes reconciliation in **≤ 40 minutes**.
- Retry amplification stays below the agreed cap, with zero unauthorized missing or duplicate business effects.

Thresholds like `900`, `800`, and `95%` are **illustrative SLO design examples**. Whether `warm-up`, `input starvation`, or downtime count toward the SLO must be declared upfront—never exclude bad minutes retroactively after inspecting results.

### 4.4. Warm-Up and Cooldown Phases

At job start, the system opens connections, builds cursors, loads caches, initializes pools, and creates partitions/workers. Toward the end, throughput may dip as remaining items drop below worker count. When analyzing steady-state throughput, report phases separately:

~~~text
T_total = T_prepare + T_warmup + T_steady + T_drain + T_reconcile

Whole-job SLA includes T_prepare / T_drain / T_reconcile
Steady-state stability covers only the pre-defined steady window
~~~

Never "strip out warm-up and cooldown" and present steady rate as proof the job met its end-to-end SLA.

## 5. Throughput, Arrival Rate, and Backlog: A Flooded System Cannot Stabilize

When a job processes a continuous stream or brokered middleware queue, throughput must be compared against **arrival rate**.

Let:

- `λ`: work arrival rate into the queue, in business items/s.
- `μ`: sustainable useful processing rate, in business items/s.
- `B(t)`: queued or incomplete backlog items.

In a simple model without drops, deduplication, bursts, or multiple sources/sinks:

~~~text
dB/dt ≈ λ - μ, while B > 0

If λ > μ persists: backlog grows.
If λ < μ with existing backlog: backlog can drain.
If λ ≈ μ: backlog may hold steady, but is highly sensitive to jitter.
~~~

For example, if 60,000 items are queued, arrivals continue at 1,000 items/s, and workers commit 1,100 items/s steadily:

~~~text
Net drain rate = 1,100 - 1,000 = 100 items/s

Ideal time to drain 60,000 backlog to 0:
60,000 / 100 = 600 seconds = 10 minutes
~~~

If `μ` drops to 950 items/s, backlog **grows** by 50 items/s instead of draining. Never look solely at "workers 100% busy" and conclude the system is keeping up.

### When Does Little's Law Apply?

In a near-steady-state system with consistent measurement definitions and valid flow assumptions:

~~~text
L = λ * W
~~~

`L` is average items in the system; `λ` is effective steady-state throughput/arrival rate; `W` is average residence time. This formula cross-checks relationships between in-flight items, queue depth, and latency—**never apply it blindly** while backlogs grow unboundedly, finite jobs drain out, or retries double-count items.

### Finite-Input Batches

In jobs reading a finite snapshot, speed naturally drops at the tail when fewer items remain than active workers. That is not necessarily degradation. Distinguish **source exhaustion / partition stragglers** from CPU/DB bottlenecks using remaining item counts, in-flight counts, and per-partition expected counts.

## 6. Sizing Capacity Around SLAs, Not Short-Term Peaks

Suppose you must commit **2,400,000 items** within **40 minutes**, including setup, processing, retries, and reconciliation.

~~~text
Total budget = 40 * 60 = 2,400 seconds

Minimum journey-wide average throughput:
2,400,000 / 2,400 = 1,000 business items/s
~~~

If `prepare + reconciliation` takes **5 minutes**, only **35 minutes** remain for processing:

~~~text
Processing budget = 35 * 60 = 2,100 seconds
Required sustained processing goodput:
2,400,000 / 2,100 ≈ 1,143 items/s
~~~

Adding **20% illustrative headroom** to absorb retries, skew, and bursts puts target capacity around:

~~~text
1,143 * 1.20 ≈ 1,372 unique business items/s
~~~

20% headroom is not a universal rule. It must reflect measured throughput variance, input size variance, DB limits, and SLA confidence. If workload records cannot be split evenly, peaking at 1,500 items/s on one partition does not prove whole-job capacity is 1,372 items/s.

### The Critical Path Is More Than Just the Processor

~~~text
T_end_to_end =
  T_capture_snapshot
  + T_partition_dispatch
  + T_processing
  + T_retry_and_recovery
  + T_reconciliation
  + T_publish
~~~

Doubling a worker step from 800 to 1,600 items/s may barely shorten total job time if snapshot capture, writer DB, or final reconciliation dominates the critical path.

## 7. Spotting Unstable Throughput on Time Series

Suppose we measure `goodput` in 5-minute windows across 30 minutes of steady state:

| Window | Goodput items/s | Retry attempts/item | p95 chunk latency |
| --- | ---: | ---: | ---: |
| 00–05 min | 980 | 1.01 | 0.20 s |
| 05–10 min | 1,010 | 1.01 | 0.19 s |
| 10–15 min | 995 | 1.02 | 0.21 s |
| 15–20 min | 620 | 1.35 | 1.10 s |
| 20–25 min | 590 | 1.42 | 1.45 s |
| 25–30 min | 975 | 1.05 | 0.24 s |

These values are **simulated data**, not measurements from a specific environment. The pattern shows throughput plunging right as retries and tail chunk latency spike. Hypotheses to verify:

- Full DB connection pool forcing workers to wait for connections.
- Database locks/deadlocks causing rollbacks and retries.
- Broker redeliveries causing workers to reprocess the same items.
- Long CPU spikes or GC pauses delaying commits.
- Input partition skew leaving fast workers idle while one straggler finishes.
- Network or storage hiccups inflating latency.

You cannot infer root cause from three columns alone. Align metrics along the **same time axis**—inspecting CPU, DB locks, pending connections, memory/GC, and queue depth before deciding to add workers.

### Using Charts to Spot Trends

~~~text
Goodput (items/s):
1100 |                      .          .
1000 |    .     .     .     :          .
 900 |                      :          :
 800 |                      :          :
 700 |                      .          :
 600 |                    *     *      :
 500 +-------------------------------------
         0-5  5-10 10-15 15-20 20-25 25-30

* marks two degraded windows needing investigation
~~~

A fluctuating curve without queue and remaining-input context misleads easily. If the source finishes records during the last two windows, low `goodput` must not be classified as "capacity degradation" alongside a growing backlog.

## 8. Operational Phases: Preparation, Steady State, Saturation, and Recovery

A job need not hold one constant throughput from start to finish. Segment runs by **system state**, not merely by minute marks:

| Phase | Signals | How to Evaluate |
| --- | --- | --- |
| Prepare | Building snapshot, `JobRepository` metadata, partition manifest | Preparation duration and reliability |
| Warm-up | Initializing beans, opening cursors/connections, caches, JVM warm-up | Time-to-steady; never hide from SLA |
| Steady state | Ample input available, workers sustaining load | Windowed goodput SLO, latency, resource headroom |
| Saturation | CPU/DB/broker at limit; pending waits and latency climb | Locate bottleneck instead of blindly adding workers |
| Failure/recovery | Node, DB, or broker fault; retries or failover | Recovery speed and post-recovery goodput |
| Drain/straggler | Input nearly exhausted or only slow partitions remain | Remaining work and skew; never measure capacity from peaks |
| Reconciliation/publish | Reconciliation and publishing | Correctness and end-to-end SLA |

To benchmark **steady-state capacity**, construct a workload long enough that inputs stay full, then separately report real finite-job runs.

## 9. Instrumentation: Measure Only What You Can Trust

Spring Batch exposes `JobExecution`/`StepExecution` with `readCount`, `writeCount`, `commitCount`, `rollbackCount`, and more; Micrometer can capture framework metrics depending on version and setup.

Keep in mind:

- `readCount` increments as the framework reads items, **not** for unique committed outcomes.
- `writeCount` follows writer/step semantics; with `UPSERT`, items passed to the writer may not insert new rows.
- `commitCount` counts transaction commits, not business items.
- Rising `rollbackCount` and retries inflate attempt throughput while goodput stays low.
- A completed `StepExecution` does not prove complete output if partitioning or reader logic is flawed.
- Time-series telemetry can drop samples on process crashes; if numbers serve auditing, maintain a **durable source of truth**.

### Minimal Metric Suite

| Metric | Type | Purpose |
| --- | --- | --- |
| `business_items_committed_total` | Counter | Goodput from newly committed effects |
| `business_items_attempted_total` | Counter | Compare attempt/replay ratios |
| `chunk_commit_duration_seconds` | Histogram/timer | p50/p95/p99 chunk latency |
| `chunk_rollback_total` | Counter | Retry/rollback pressure |
| `worker_active` | Gauge | Workers actively processing |
| `worker_queue_depth` | Gauge | Unserved queued work |
| `snapshot_remaining_business_items` | Gauge/derived | Distinguish input exhaustion |
| `jdbc_connections_active/pending` | Gauge | Pool saturation |
| `db_lock_wait_seconds` | Timer/histogram | Target-side contention |
| `jvm_gc_pause_seconds` | Histogram/timer | GC impact on chunk latency |
| `jobrepository_write_duration_seconds` | Timer | Detect metadata bottlenecks |
| `reconciled_missing_keys_total` | Counter/gauge | Prevent hitting speed targets by dropping keys |

**All names above are suggestions**, not guarantees that Spring Batch/Micrometer provides those exact names or tags out of the box. Standardize your monitoring schema to match your actual stack.

### Avoid High-Cardinality Labels

Never put per-item `orderId`, `customerId`, `chunkId`, or message IDs into Prometheus labels. Use small, bounded dimensions: `jobType`, `stepType`, `environment`, `workerRole`, `resultStatus`; keep fine-grained IDs in properly access-controlled logs and traces.

## 10. Java 17 + Micrometer: Increment After Commit, Never Before

PostgreSQL example with unique key `(snapshot_id, order_id)`, where each successful insert creates **one new business row**:

~~~sql
CREATE TABLE imported_order (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);
~~~

If a worker crashes after committing but before replying, Spring Batch may replay. `ON CONFLICT DO NOTHING` guarantees replays of the same business key **insert no new row**, and instrumentation counts successful inserts rather than writer invocations.

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;

record OrderRow(String snapshotId, long orderId, String payload) {}

@Configuration
class ThroughputWriterConfiguration {

    @Bean("measuredOrderWriter")
    ItemWriter<OrderRow> measuredOrderWriter(
            JdbcTemplate jdbc, MeterRegistry registry) {

        Counter committed = Counter.builder(
                "batch.business.items.committed")
                .description("New unique business rows committed")
                .tag("jobType", "import-orders")
                .register(registry);

        return chunk -> {
            if (!TransactionSynchronizationManager
                    .isActualTransactionActive()
                    || !TransactionSynchronizationManager
                    .isSynchronizationActive()) {
                throw new IllegalStateException(
                        "A transactional chunk is required");
            }

            long newlyInserted = 0L;
            for (OrderRow item : chunk) {
                int rows = jdbc.update("""
                    INSERT INTO imported_order(
                        snapshot_id, order_id, payload
                    ) VALUES (?, ?, ?)
                    ON CONFLICT (snapshot_id, order_id) DO NOTHING
                    """,
                    item.snapshotId(), item.orderId(), item.payload());
                newlyInserted += rows; // Normally rows = 0 or 1.
            }

            long countForThisCommit = newlyInserted;

            TransactionSynchronizationManager.registerSynchronization(
                new TransactionSynchronization() {
                    @Override
                    public void afterCommit() {
                        if (countForThisCommit > 0L) {
                            committed.increment(countForThisCommit);
                        }
                    }
                });
        };
    }
}
~~~

**Exact semantics of this example:**

- If the chunk rolls back, `afterCommit` is **not invoked**, so the counter does not increment for that transaction.
- For an already-existing business key, `ON CONFLICT DO NOTHING` inserts zero rows, so the counter does not double-count.
- The counter increments after the commit of **the transaction manager wrapping the writer**. Ensure the writer's `JdbcTemplate` shares the exact same datasource and transaction context as the chunk.
- This example uses per-item `jdbc.update` for clarity; production can use batching or set-based SQL while still verifying actually inserted row counts.
- `afterCommit` runs inside the JVM: if the process dies **right after DB commit but before the callback/scrape**, the counter may miss that event. **This is approximate telemetry, not an exactly-once audit ledger.**
- The counter excludes records present from earlier runs or valid intentional reprocessing; align "new unique business row" with your business SLO.
- If the writer triggers external non-DB side effects (HTTP, email, broker), this counter does **not** capture full end-to-end business goodput.

For exact reconciliation, maintain durable outputs/audit records and query by `(snapshotId, businessKey)`, or use CDC/audit streams with proper commit semantics. A `created_at` timestamp written before commit **is not automatically the exact commit time**.

### A Common Instrumentation Bug

~~~java
// DO NOT use this as a "committed" counter:
// writer.write(chunk);
// committed.increment(chunk.size());
// If the transaction rolls back afterward, the metric already miscounted.
~~~

`ItemWriteListener.afterWrite` is also not an after-commit callback by default; never use it to claim a transaction committed without verifying lifecycle boundaries.

## 11. Prometheus/PromQL: Windows and Rates

Suppose the Micrometer counter in Section 10 exports as `batch_business_items_committed_total`. **Actual names depend on your registry and naming conventions**—inspect your live metrics endpoint before copying queries.

### Goodput Over a 5-Minute Window

~~~promql
sum(rate(batch_business_items_committed_total[5m]))
~~~

### Items Added Over 5 Minutes

~~~promql
sum(increase(batch_business_items_committed_total[5m]))
~~~

Prometheus `rate` and `increase` handle counter resets on process restarts per Prometheus semantics; however, they **cannot recover** DB commits that occurred just before a crash before telemetry recorded or exported them.

### Observing Backlog Alongside

~~~promql
sum(batch_worker_queue_depth)
~~~

This queue depth metric **assumes corresponding instrumentation exists**. In brokers, separate ready, unacked, retry, and DLQ counts from independent business items; one message may hold multiple items and can be replayed.

### Checking p95 Chunk Latency

If the timer publishes histogram buckets under this name:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(batch_chunk_commit_duration_seconds_bucket[5m])
  )
)
~~~

Timers/histograms must be **configured to publish buckets** first; without `_bucket` series, the query returns nothing valid. Never confuse "p95 chunk duration" with item latency percentiles or p5 goodput.

### Reading Charts Accurately

- A counter reset on pod restart does not mean negative throughput.
- If a metric is exposed only by live pods, losing pods drops series and can make aggregated graphs look artificially low or high depending on the query.
- `sum(rate(...[5m]))` works well across process exporters, yet never replaces durable business record counts for settlement.
- Plot rate, latency, and backlog on **the same time axis** to separate cause from effect.

## 12. Computing Time-Window Rates and Handling Counter Resets

Counter metrics are useful because they increase monotonically. However, when a node restarts, in-JVM counters reset to 0. Subtracting "new minus old" without handling resets produces negative throughput and corrupts charts.

The Java 17 snippet below computes rate **across two samples from the same un-reset counter series**:

~~~java
import java.time.Duration;
import java.time.Instant;

record CounterSample(Instant at, long totalCommitted) {}

public final class WindowGoodput {

    public static double itemsPerSecond(
            CounterSample previous, CounterSample current) {

        if (previous == null || current == null
                || previous.at() == null || current.at() == null
                || !current.at().isAfter(previous.at())) {
            throw new IllegalArgumentException(
                    "Samples must be ordered by time");
        }

        long delta = current.totalCommitted()
                - previous.totalCommitted();

        if (delta < 0L) {
            // One possibility: counter reset when the pod restarted.
            // Must rebase per instance/epoch instead of returning a negative rate.
            throw new IllegalStateException(
                    "Counter reset or invalid sample pair");
        }

        double durationSeconds = Duration.between(
                previous.at(), current.at()).toNanos()
                / 1_000_000_000.0;

        return delta / durationSeconds;
    }
}
~~~

Simple JUnit 5 test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class WindowGoodputTest {

    @Test
    void calculatesCommittedRatePerSecond() {
        Instant t0 = Instant.parse("2026-11-25T00:00:00Z");

        double rate = WindowGoodput.itemsPerSecond(
                new CounterSample(t0, 1000L),
                new CounterSample(t0.plusSeconds(60), 4600L));

        assertEquals(60.0, rate, 0.000001);
    }

    @Test
    void refusesCounterResetInsteadOfShowingNegativeRate() {
        Instant t0 = Instant.parse("2026-11-25T00:00:00Z");

        assertThrows(IllegalStateException.class, () ->
                WindowGoodput.itemsPerSecond(
                        new CounterSample(t0, 5000L),
                        new CounterSample(t0.plusSeconds(60), 100L)));
    }
}
~~~

These samples are **telemetry**, not an authoritative commit history for auditing. If using Prometheus, prefer `rate`/`increase` with reset handling while watching process labels, missing series, and scrape gaps.

### Watch Timestamps and Data Sources

- Taking samples from two different pods while assuming one continuous counter produces meaningless deltas.
- If samples arrive late or share identical timestamps, guard against division by zero.
- Across windows of unequal length, compute whole-period mean as **total delta / total duration**, never an unweighted average of unequal-length rates.
- If metrics go missing while workers are down, represent outages per policy—never drop bad windows when computing system SLOs.
- When a `JobInstance` finishes and no new input arrives, zero throughput is not a capacity incident; distinguish end-of-work from worker starvation.

## 13. `JobRepository` Data Helps Diagnose, Not Compute Goodput

`JobRepository` persists `StepExecution`, `ExecutionContext`, and step state. Use metadata to inspect progress during debugging.

Example diagnostic query (illustrative column names from typical Spring Batch 5.x JDBC schemas):

~~~sql
SELECT
    STEP_NAME,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    FILTER_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

This query does not directly yield unique committed items/s:

- `StepExecution` updates per chunk or lifecycle boundary, not continuously per item.
- Counters follow Spring Batch semantics and reflect retries, skips, and filters.
- A restarted `JobInstance` can span **multiple `JobExecution`s**; summing unconditionally can double-count.
- Parallel/partitioned steps may differ in size and business semantics.
- `WRITE_COUNT` may differ from newly inserted DB rows due to upserts, `DO NOTHING`, or processor filtering.
- `STATUS='COMPLETED'` does not replace source–target reconciliation.

Use metadata to spot lagging or non-committing partitions, then examine DB/CPU/queue metrics and verify business outputs on the fixed snapshot.

### When You Truly Need Durable Auditing

Maintain a `processed_record` table keyed by `(snapshotId, businessId)` with idempotency results, and verify unique completed keys per snapshot on job completion. If you need **exact commit timestamps over time**, capture commit events with clear commit semantics (CDC, transactional outbox, DB audit). A `created_at` column populated before commit **does not equal the commit timestamp**.

## 14. Diagnosing Bottlenecks via Correlated Signals

Sustained throughput is a **pipeline-wide capacity problem**. Never tweak concurrency blindly just because a rate graph dipped.

| Bottleneck | Co-Occurring Signals | Investigation Path |
| --- | --- | --- |
| **CPU-bound processor** | High worker CPU, spare DB/queue headroom, rising chunk process latency | Algorithms, vectorization/batching, CPU quotas, worker slots |
| **GC/heap pressure** | Growing heap, rising GC pauses and p95 chunk latency over time | Allocation rates, leaks, chunk size, streaming vs. materialization |
| **Exhausted JDBC pool** | Rising pending/acquire waits, CPU may stay low | Total connections across all JVMs, pool size, cursor lifespans |
| **DB writer/locks** | Rising commit p95, lock waits/deadlocks, retry storms | Indexes, write contention, transaction scope, idempotency |
| **DB source read I/O** | Slow cursor fetches, high disk IOPS/I/O wait | Indexes/range scans, partition skew, snapshot locality |
| **`JobRepository` hotspot** | Rising metadata write latency with tiny partitions/chunks | Cut metadata churn, partition counts, commit frequency |
| **Broker/middleware** | Growing ready/unacked/retry backlogs, high publish-confirm/reply latency | Consumer capacity, message size, prefetch, DLQ |
| **External API throttling** | Rising HTTP 429/503s, timeouts, retries/backoff | Rate limiters, bounded concurrency, circuit breakers |
| **Partition skew** | Most workers idle while one partition holds a large backlog | Split by cost/record distribution for future runs |
| **Input exhaustion** | Remaining work near 0, empty queues, idle workers | Do not mistake normal drain for degradation |
| **Network/transmission** | High RTT, retransmits, serialization/byte volume | Payload slimming, placement, benchmarked compression |

### Diagnostic Sequence

1. Verify **metric definitions** did not change across releases and counters did not reset.
2. Check whether the snapshot **still has remaining items** to process.
3. Compare goodput against **arrival rate/backlog** and actually active workers.
4. Identify the **component showing saturation plus rising queues/latency**.
5. Correlate onset time with config changes, data distribution shifts, retries, or GC.
6. Test a single variable on staging (e.g., pool cap, chunk size, or worker count) on a comparable workload and snapshot.
7. Reconcile results to confirm higher throughput did not come from silent skips or duplicates.

Dropping throughput paired with low CPU and high JDBC pending waits signals "waiting on DB," not CPU starvation. Adding threads here **will not fix** the bottleneck.

## 15. How Scaling Models Affect Stability Over Time

| Model | Throughput Benefit | Stability Risks Over Time |
| --- | --- | --- |
| **Multi-threaded step** | Concurrent processing inside one Step | Non-thread-safe readers/writers, shared `ExecutionContext`, pool/lock contention |
| **Parallel steps** | Independent steps run together | Steps compete for DB, CPU, I/O, or unready dependencies |
| **Local partitioning** | Each `StepExecution` isolates ranges/state in one JVM | Shared JVM/heap; GC pauses hit all partitions together |
| **Remote partitioning** | Multiple JVMs reading independently; easy node scaling | Total DB connections, snapshot I/O, skew, node failures, `JobRepository` |
| **Remote chunking** | Manager reads one source; workers process/write chunks | Broker backlog, serialization, request/reply latency, consumer redelivery |

### Multi-Threaded Steps and Thread Safety

If reader/processor/writer share unprotected mutable state, throughput charts can look great while data silently drops or duplicates. Use thread-safe components or isolated designs; `@StepScope` **does not make** a single reader shared inside one `StepExecution` thread-safe.

Throughput evaluations must verify **correctness**, especially since `TaskExecutor` allows chunks to finish out of sequential order.

### Partitioning Isolates State, Not Load Balance

Suppose one partition reads 50% of the data while others split the rest. Once faster workers finish, only one partition remains running: cluster throughput drops while everything else sits idle. This is a **straggler/tail effect**, distinct from DB lock degradation.

Therefore, alongside total throughput, track `expectedCount`, `readCount`, duration, and bytes/CPU per partition. Never alter partition boundaries while restarting the same `JobInstance`; save rebalancing for a new job plan.

### Remote Chunking and Request/Reply

If the manager reads faster than consumers commit, message backlogs grow. If the broker retries aggressively, attempt throughput looks high while goodput drops. Compare side by side:

~~~text
manager input rate
broker publish/ack rate
worker unique business commit rate
broker ready + unacked + retry backlog
reply latency / timeout
~~~

A broker ACK does not automatically equal a committed transaction in the business DB; verify protocol and transaction boundaries.

## 16. Partition Skew: Throughput Appears to Drop Because Work Is Uneven

Suppose 4 partitions hold item counts:

~~~text
P0 = 100,000
P1 = 100,000
P2 = 100,000
P3 = 900,000
Total = 1,200,000 items
~~~

Four workers each sustain `2,000 items/s` when fed and below DB limits:

~~~text
P0/P1/P2 finish in ~50 seconds.
P3 finishes in ~450 seconds.

First 50 seconds: aggregate rate ~8,000 items/s.
Next 400 seconds: only P3 works, rate ~2,000 items/s.
~~~

Reporting `peak = 8,000 items/s` and expecting the whole job to sustain it is wrong. This reflects **data distribution**, not a sudden drop in infrastructure capacity.

### How to Rebalance

- Measure record/byte/CPU cost per partition, not just ID range width.
- Split using quantiles, time windows, hashed buckets, or a manifest table with expected cost.
- Create more partitions than worker slots so nodes pull multiple partitions dynamically—avoid creating so many that metadata/dispatch overhead explodes.
- With immutable sources and new jobs, lock down a balanced partition plan before launch.
- Never re-partition ranges of a **restarting `JobInstance`**, because prior checkpoints point to the original ranges.

If inputs contain a few huge, expensive records, equal record counts can still skew; measure **cost/byte/latency distributions**.

## 17. Chunk Size, Commit Frequency, and Stability

A chunk-oriented step incurs:

~~~text
T_chunk ≈ T_read + T_process + T_write
        + T_transaction_commit + T_metadata_update
        + T_retry_or_rollback
~~~

This is an approximate breakdown; terms may overlap or share one transaction, so do not sum them as wall time unless instrumentation matches boundaries.

### Small Chunks

- Frequent commits and checkpoints.
- Fewer items rolled back per failure.
- Higher metadata and DB transaction overhead.
- If too small, throughput can fluctuate wildly with flush/commit latency.

### Large Chunks

- Fewer commits proportionally when items are lightweight.
- Chunks retain more objects on heap; writers/transactions run longer.
- Failures replay/roll back more items.
- Prolonged locks/connections and poor p95/p99 latency can drag down overall throughput.

### Benchmarking Multiple Sizes

| Chunk Size | Expected Advantage | What to Measure |
| --- | --- | --- |
| 100 | Frequent checkpoints, small rollbacks | Commits/s, metadata I/O, rate |
| 500 | Balanced starting point | Goodput, p95 commit, heap |
| 2,000 | Fewer transactions | Heap, lock hold time, rollback exposure |
| 5,000 | Helpful for batched writers and tiny items | GC, timeouts, stale connections, RTO |

These numbers are **test points**, not universal defaults. Evaluate on the same snapshot, worker count, and DB quota; verify both output quality and restart recovery time.

### Do Not Confuse Chunk Size with Broker Message Size

In remote chunking, chunk size affects request payload size and serialization cost. Large chunks with complex payloads can inflate broker backlogs and latency even when `chunks/s` drops neatly.

## 18. Backpressure and Bounded Concurrency: Stability Beats High Peaks

When a downstream layer lags behind upstream, the safe answer is **capping rates and concurrency** to match real capacity rather than piling work into queues.

~~~mermaid
flowchart LR
    S["Input / Manager"] --> Q["Bounded queue / broker"]
    Q --> W["Bounded worker slots"]
    W --> DB["DB writer: finite quota"]
    DB -. "Locks/latency/pool pending" .-> C["Capacity controller"]
    C -. "Throttle dispatch rate" .-> S
    C -. "Hold safe worker cap" .-> W
~~~

### Practical Controls

1. **Bounded executors:** cap thread counts and queue capacity; enforce explicit rejection policies instead of unbounded threads.
2. **JDBC connection budgets:** sum max connections across every process (manager, workers, metadata, monitoring), not just per pod.
3. **Rate limiting** when calling quota-bound external APIs requiring 429 handling and backoff.
4. **Broker consumer prefetch/credits** tuned to write throughput and transaction duration.
5. **Retries with backoff and jitter**, capped attempts, avoiding tight retry loops.
6. **Circuit breakers / stop policies** when downstreams overload; never keep hammering just to keep throughput charts pretty.
7. **Adaptive concurrency** only with reliable metrics and hysteresis; avoid twitchy controllers that oscillate worker counts.
8. **Snapshot/partition scheduling** so workers do not simultaneously scan the same table/index and create I/O hotspots.

### Simple Control Rule with Hysteresis

Illustrative policy:

~~~text
If JDBC pending > threshold for >= 3 windows:
    stop increasing concurrency; optionally step down worker slots safely.

If DB p95 latency is stable, queue has real backlog,
   retries are low, and CPU/DB headroom holds for >= 5 windows:
    try stepping concurrency up by 1 tier.

After each change:
    hold long enough to stabilize before adjusting again.
~~~

Thresholds and window counts must be benchmarked. Avoid oscillating loops of "CPU low → add 8 workers → DB timeout → drop 8 → CPU low."

### Little's Law and In-Flight Work

If each item averages `W` seconds in a steady system running at `λ` items/s, average in-flight items is `L = λW`. If workers hold 10,000 uncommitted items, evaluate memory and blast radius: excessive in-flight work worsens RTO and retry amplification despite high peak rates.

## 19. Retries, Restarts, Idempotency, and Their Effect on Goodput

A single worker failure can spike `read/s` due to re-reading without adding any goodput.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker / Step handler
    participant W as Worker A
    participant D as Business DB
    participant B as Worker B
    M->>Q: Partition/chunk K
    Q->>W: Deliver K
    W->>D: Commit output
    Note over W,M: Worker loses reply / ACK
    Q->>B: Redeliver K
    B->>D: Replay with business key K
    D-->>B: Unique/UPSERT prevents duplicate final row
    B-->>M: Reply
~~~

### Scenarios That Easily Misreport Throughput

If metrics increment when the writer is called, redeliveries plot fake "processed items" on dashboards even though business output already existed. After an outage, `attempts/s` can surge while **true goodput stays flat**.

Measure simultaneously:

- New unique business commits/s.
- Read/process/write attempts/s.
- Retry/rollback/skip counts.
- DLQ / undelivered work.
- Missing/extra business keys after reconciliation.
- Time needed for useful throughput to recover after failover.

### Checkpoints Do Not Automatically Give Exactly-Once

`ItemStream`/`JobRepository` manage restart state, yet when the business DB and repository or broker do not share one transaction, a worker can commit and then lose its checkpoint or reply. Writers require business-key idempotency, ledgers, outboxes, or application-level guards against duplicate side effects.

Never mint a fresh `JobInstance` using a new identifying `run.id` just to bypass a crashed `STARTED` execution and count the full replay as "higher throughput." That reprocesses the entire snapshot and requires separate counting and reconciliation.

## 20. Designing Long-Running Benchmarks Instead of Quick Burst Tests

To prove sustained throughput, workloads must represent production and **run long enough to expose cumulative bottlenecks**.

### 20.1. Lock Variables and Establish a Baseline

Before benchmarking:

1. **Define business scope:** record count, payload sizes, share of expensive records, processor work, expected retry rates.
2. **Freeze the input snapshot/manifest:** prevent live source mutations from skewing comparisons.
3. **Record versions:** Java, Spring Batch, DB schema/indexes, broker config, worker image, CPU/memory limits, connection pools.
4. **Define measurements:** committed unique items/s, 1m/5m windows, warm-up rules, SLOs, and data gates.
5. **Single-worker baseline** before scaling to 2/4/8/16 slots; never compare against a peak from a differently configured pod.
6. **Change one variable at a time:** worker count, chunk size, JDBC pool, or partition count; changing several obscures causality.
7. **Supply enough input for steady state:** short jobs finishing before stabilization do not prove long-run capacity.

### 20.2. Suggested Test Phases

| Phase | Action | What to Record |
| --- | --- | --- |
| Baseline | Run 1 worker on representative snapshot/partition cost | CPU, throughput, p95 chunk, DB pool, output |
| Ramp | Step 1 → 2 → 4 → 8 slots incrementally | Goodput gain, emerging saturation |
| Steady soak | Sustain representative load long enough (e.g., 60–120 min) | Windowed goodput, trend slope, GC, memory, connection waits |
| Burst | Increase input/arrival rate safely for a window | Backlog, autoscaling/backpressure, recovery |
| Failure | Kill a worker or inject controlled DB/broker slowness | Retry amplification, RTO, lost ACK/response |
| Recovery soak | Run post-incident rather than stopping once service is up | Does goodput return to the SLO floor? |
| Drain | Let finite workload finish | Stragglers and final reconciliation |
| Re-run | Repeat runs independently | Reproducibility and confidence |

60–120 minutes is **illustrative**; many systems require longer soaks to uncover memory leaks, retention growth, DB autovacuum cycles, WAL/log growth, or GC degradation. Short 1–2 minute tests miss major bottlenecks.

### 20.3. Fair Comparison Conditions

- Never compare 8 workers running on warm caches against 1 worker on a cold start without flagging the difference.
- When truncating output tables between runs, restore equivalent snapshot/workload and idempotency states; otherwise upsert conflicts artificially suppress "new record" goodput.
- On shared databases, noisy neighbors distort results. Log backup schedules, maintenance, retention jobs, locks, and storage load during tests.
- Never alter partition names/boundaries on an already-restarting `JobInstance` to run new experiments. Start a fresh run plan on equivalent business inputs.
- Run **reconciliation** before and after tests to ensure nice charts were not bought by silently skipping items.

### 20.4. What to Report

Never report only a single peak number. Each configuration should include:

~~~text
Workload: snapshot + record count + payload mix
Environment: CPU/RAM, DB quota, worker count, chunk size
Window: 1m and 5m; pre-declared warm-up/steady rules
Steady mean/median/p5 goodput, min window, and trend
% windows meeting SLO floor, consecutive slow windows
Peak goodput and peak duration
p50/p95/p99 chunk latency and commit latency
Retry amplification, skips/rollbacks/DLQ
Queue depth/backlog trend and drain duration
CPU/GC, JDBC pending, DB locks, broker I/O
RTO after worker/manager kill
End-to-end JobInstance duration (including reconciliation)
Business reconciliation: PASS/FAIL
~~~

A report lacking time-distribution metrics and business output verification cannot claim "sustained throughput."

## 21. Acceptance Criteria and SLO Evaluation Example

Using the 5-minute window rates from Section 7: `[980,1010,995,620,590,975]` business items/s.

If the SLO requires **at least 95%** of windows at `≥ 900 items/s`, **4 out of 6** windows pass:

~~~text
pass_window_fraction = 4 / 6 ≈ 66.7%
SLO target = 95%
Result = FAIL
~~~

Despite zero code exceptions, the system **fails** the example SLO. Two consecutive windows near 620/590 demand deep investigation.

### A Simple Evaluation Function

Java 17 example over **equal-length** windows already filtered by pre-declared phase rules:

~~~java
import java.util.List;

public final class ThroughputSlo {

    public static double passingFraction(
            List<Double> windowRates,
            double floorItemsPerSecond) {

        if (windowRates == null || windowRates.isEmpty()
                || !Double.isFinite(floorItemsPerSecond)
                || floorItemsPerSecond < 0) {
            throw new IllegalArgumentException("Invalid SLO inputs");
        }

        for (double rate : windowRates) {
            if (!Double.isFinite(rate) || rate < 0) {
                throw new IllegalArgumentException("Invalid window rate");
            }
        }

        long passing = windowRates.stream()
                .filter(rate -> rate >= floorItemsPerSecond)
                .count();

        return passing / (double) windowRates.size();
    }
}
~~~

JUnit 5 verification:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import org.junit.jupiter.api.Test;

class ThroughputSloTest {

    @Test
    void failsWhenSteadyWindowsContainLongSlowPeriod() {
        var rates = List.of(
                980.0, 1010.0, 995.0,
                620.0, 590.0, 975.0);

        double fraction = ThroughputSlo.passingFraction(
                rates, 900.0);

        assertEquals(4.0 / 6.0, fraction, 0.000001);
        assertFalse(fraction >= 0.95);
    }
}
~~~

This helper evaluates **one** SLO dimension; production also checks consecutive slow windows, end-to-end SLA, backlog limits, data correctness, and sufficient sample counts.

### Avoiding Goodhart's Law in Observability

If you reward only high `read/s`, a system might skip hard records, weaken transaction durability, or drop reconciliation just to "hit KPIs." Speed must always remain bound to **valid business data**, completion latency, bounded retries, and verified invariants.

## 22. Fault Injection: Throughput Must Hold Even When Parts Fail

Benchmarks must not test only "zero-fault" conditions. Real large-batch runs encounter sporadic DB slowness, dropped worker connections, broker redeliveries, and rolling updates.

| Scenario | Fault Injected | Expectation |
| --- | --- | --- |
| Worker CPU pressure | Cut CPU quota or add CPU load | Explainable rate drop; backpressure holds |
| GC pressure | Raise allocations / tighten heap safely in staging | Pauses spotted; throughput recovers after tuning |
| JDBC pool saturation | Shrink pool below assumed demand | Pending + chunk latency rise; workers bounded |
| DB writer locks | Create controlled row contention | Backoff/retry works; zero duplicate outputs |
| Read I/O slowdown | Throttle source or storage | Goodput reflects read bottleneck without retry storms |
| Broker publish latency | Slow broker/network | Backlog and reply latency visibly tracked |
| Lost worker reply | Drop worker reply after commit | Idempotency, metadata, and recovery hold |
| Mid-chunk worker kill | `SIGKILL` worker at varied points | Clean restart from durable checkpoint; exact output |
| Manager node loss | Kill manager while workers run | No duplicate owner dispatch; valid recovery |
| Poison message retries | Deterministic error on one record | Bounded retries; clear DLQ/failure policy |
| Partition skew | Concentrate heavy records in one range | Straggler detected rather than mistaken for lost capacity |
| Rolling deploy | Mix compatible old/new workers | No throughput collapse from schema/codec mismatch |
| Snapshot expiry | Expire source prematurely | Fails explicitly rather than reading wrong live version |
| Over-scaling concurrency | 4 → 8 → 16 slots under fixed quota | Saturation knee found; never assume more is better |
| Data reconciliation | Inject missing/duplicate output records | Gate blocks publishing even if goodput chart looks green |

**Pass criteria:** post-incident goodput stabilizes within target RTO and all business outputs are accurate. If throughput recovers yet the writer double-charged payments, the test **fails**.

### Tricky Failure Windows

A worker can commit to the DB and crash before updating `JobRepository` or replying. Upon restart, the chunk replays; if you count only `attempts/s`, charts spike misleadingly. Tests must separate committed unique effects from attempts and prove idempotency.

### Never Auto-Scale Out When the Control Plane Is Unsure Old Workers Stopped

During a network partition, an old worker may still be writing to the business DB. Reassigning work to a new worker without ownership/fencing or confirmed termination creates duplicate side effects and fake high rates. Under SLOs, invalid business throughput must be excluded from **goodput**.

## 23. Runbook When Throughput Steadily Degrades in Production

If goodput drops below its steady band across consecutive windows:

1. **Verify the metric:** business goodput vs. write attempts? Any counter resets, scrape gaps, or label changes?
2. **Check remaining workload:** remaining snapshot items, backlog, and expected counts. Near end-of-input, this may simply be normal draining.
3. **Correlate latency and retries:** p95 chunk latency, rollbacks/skips, DB locks, and API 429/503s.
4. **Inspect resources:** CPU throttling, GC, heap, active/pending JDBC connections, disk I/O, broker unacked/retry queues.
5. **Check work distribution:** idle workers, straggler partitions, key-range/tenant skew.
6. **Pinpoint onset time:** did it coincide with a deploy, index change, DB vacuum/backup, broker restart, or workload surge?
7. **Isolate the bottleneck:** is a saturated resource building a queue, or is input simply running dry?
8. **Relieve pressure safely** if downstream is choking: throttle dispatch/concurrency, engage backoff/rate limiters; prevent retry storms.
9. **Avoid changing multiple knobs simultaneously:** test one canary or reproduce on staging with an equivalent snapshot.
10. **Verify correctness:** inspect read/write/skip/retry counts alongside missing/extra business keys; never drop failing records for speed.
11. **Monitor long enough post-change:** confirm sustained windows return to SLO, backlogs drain, and p95 latency/locks stabilize.
12. **Document RTO, root cause, and updated thresholds**, adding regression/load tests.

### Decision Flow

~~~mermaid
flowchart TD
    A["Goodput declining steadily"] --> B{"Remaining input / backlog?"}
    B -->|"No"| C["Normal drain: check end-to-end SLA"]
    B -->|"Yes"| D{"Retries / rollbacks rising?"}
    D -->|"Yes"| E["DB locks, timeouts, poison records, broker redeliveries"]
    D -->|"No"| F{"Active workers low?"}
    F -->|"Yes"| G["Skew, scheduler, missing tasks, worker health"]
    F -->|"No"| H{"DB pool / I/O / CPU / GC saturated?"}
    H -->|"Yes"| I["Fix bottleneck, enforce bounded concurrency"]
    H -->|"No"| J["Check metrics, network, external dependencies"]
    E --> K["Canary + sustained test + reconciliation"]
    G --> K
    I --> K
    J --> K
~~~

### Avoid the Trap of Blindly Adding Workers

When DB connection pools are exhausted and lock waits climb, adding 10 pods may briefly raise `attempts/s` while lowering `unique commits/s`. Scale out only when input exists, downstream headroom remains, and workers themselves are the proven bottleneck.

## 24. Case Study Exercise

A Spring Batch remote partitioning job imports **3.6 million events** in 60 minutes. Four workers initially run fast, so operators scale to eight workers to finish sooner. The snapshot stays unchanged; each worker `ItemReader` reads a distinct range. The writer targets PostgreSQL with a business-key upsert.

Dashboard observations:

| Window | Active Workers | Read attempts/s | Unique commits/s | DB pending connections | p95 chunk commit |
| --- | ---: | ---: | ---: | ---: | ---: |
| 00–05 | 4 | 1,050 | 1,000 | 0 | 180 ms |
| 05–10 | 4 | 1,060 | 1,010 | 0 | 190 ms |
| 10–15 | 8 | 1,480 | 1,120 | 8 | 420 ms |
| 15–20 | 8 | 1,620 | 850 | 18 | 1,100 ms |
| 20–25 | 8 | 1,720 | 700 | 24 | 1,800 ms |
| 25–30 | 8 | 1,540 | 730 | 20 | 1,500 ms |

These numbers are **hypothetical for analytical practice**, not real Spring Batch benchmarks.

**Questions:**

1. Why did `read attempts/s` rise while useful throughput fell?
2. Why does the brief peak right after scaling from 4 to 8 workers fail to prove good scaling?
3. Which two metrics in the table indicate JDBC/database became the bottleneck?
4. In what order should you inspect CPU/GC, DB locks, connection pool, retries, and broker metrics?
5. If input finishes near the end of the job, should `rate=0` count as a steady-state SLO violation?
6. For 3.6 million events in 60 minutes, what is the minimum whole-job average throughput in items/s?
7. If setup + reconciliation takes 10 minutes, what is the minimum sustained processing target in items/s?
8. With arrival rate 950 items/s and sustained `μ=850 items/s`, roughly how much does backlog grow after 15 minutes?
9. If a worker commits successfully but loses its reply and the partition/chunk replays, which counter risks inflating falsely?
10. What experiment helps choose between 4, 6, and 8 workers when the DB pool is constrained?
11. Why should you not use the first 5-minute peak to set `SLO=1,500 items/s`?
12. If reconciliation finds 500 missing business keys despite `JobExecution` status `COMPLETED`, may you publish?

### Suggested Answers

- **(1)** Attempts/replays/rollbacks likely rose while DB unique commits dropped; lock contention also slowed commits.
- **(2)** Throughput must be sustained across multiple windows under consistent workload and resource budgets—not just spike briefly.
- **(3)** `DB pending connections` and `p95 chunk commit` jumped sharply as goodput fell.
- **(4)** Confirm rates and remaining input first, then correlate DB pending/locks, retries/rollbacks, CPU/GC, and queues/broker on the same timeline; never conclude from one metric.
- **(5)** Not necessarily. When the source exhausts, that is the drain phase; though the whole-job SLA must still meet its deadline.
- **(6)** `3,600,000 / 3,600 = 1,000 items/s`.
- **(7)** `3,600,000 / (50*60) = 1,200 items/s`, before adding headroom.
- **(8)** `(950 - 850) * 900 = 90,000 items` added to backlog in the ideal model.
- **(9)** Attempt counters or write call counters; measure unique committed business effects and reconcile outputs.
- **(10)** Run the identical snapshot/cost mix at each concurrency level, measuring windowed goodput, DB pending/locks, p95 commit, RTO, and correctness across repeated runs.
- **(11)** Peaks may stem from warm caches, easy leading records, or transient buffer effects; SLOs must be grounded in sustained capacity.
- **(12)** No. Business reconciliation failed; investigate, follow the runbook, and verify accurate output.

## 25. Pre-Production Checklist

- [ ] Clearly defined **goodput**: business key/operation identity, commit criteria, and snapshot scope.
- [ ] Separated read/process/write attempts from unique business commits.
- [ ] Defined both windowed throughput SLOs **and** end-to-end `JobInstance` completion SLAs.
- [ ] Pre-declared warm-up, steady-state, drain, and outage handling rules in reporting.
- [ ] Used low-cardinality labels on counters/timers; handled resets, scrape gaps, and pod churn.
- [ ] Backed approximate post-commit telemetry with durable audit/reconciliation sources for official totals.
- [ ] Tracked 1m/5m rates, median/p5/CV or dispersion metrics, and sustained-drop alerts.
- [ ] Monitored backlog, arrival rate, retries, DLQ, and p95/p99 chunk/DB latencies.
- [ ] Captured CPU, heap/GC, JDBC pools, DB locks, I/O, `JobRepository`, and broker/network metrics.
- [ ] Verified thread safety for multi-threaded steps; kept partition state and readers isolated.
- [ ] Kept snapshots and partition manifests immutable across restarts of the same `JobInstance`.
- [ ] Measured per-partition skew and expected record/cost counts; avoided extrapolating from cluster peaks.
- [ ] Benchmarked multiple chunk sizes and worker counts under identical resource quotas.
- [ ] Enforced bounded executors, backpressure, retry backoff, and cluster-wide connection budgets.
- [ ] Verified idempotent writers and ledgers/outboxes/guards for external non-DB side effects.
- [ ] Executed long soaks, worker kills, lost-reply simulations, DB/broker degradations, and recovery tests.
- [ ] Derived target throughput from data volume, SLA, and non-processing overhead.
- [ ] Reported time-series stability, RTO, and reconciliation—never just a single average.
- [ ] Blocked publishing whenever missing, extra, or mismatched business keys appear, regardless of green throughput charts.

## References

- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel steps, partitioning, and distributed scaling.
- [Spring Batch Reference – Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): Spring Batch instrumentation and metrics capabilities.
- [Spring Batch Reference – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, and metadata.
- [Spring Batch Reference – Chunk-Oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): chunk, commit, and retry logic.
- [Spring Batch Reference – ItemStream](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html): checkpoints and state.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote partitioning/chunking and middleware.
- [Micrometer – Core Concepts](https://docs.micrometer.io/micrometer/reference/concepts.html): `Counter`, `Timer`, and tag-based observability.
- [Prometheus – Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`.
- [Prometheus – Metric and Label Naming](https://prometheus.io/docs/practices/naming/): units, labels, and cardinality.
- [PostgreSQL – Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): DB activity, waits, and statistics.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): transaction consistency and read stability.
- [Java SE 17 – java.time](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/package-summary.html): time windows and durations.

## Takeaways

**Sustained throughput over time means maintaining the rate of valid, committed business outcomes—not briefly peaking read/write attempts.** Measure **goodput across multiple windows** alongside backlog, retries, latency, CPU/GC, DB pools, I/O, and `JobRepository`. Scale workers only when workers remain the bottleneck and shared resources still have headroom; once DB or broker limits saturate, bounded concurrency and backpressure outperform brute-force scale-out. Rely on immutable snapshots, stable partition boundaries, checkpoints/restarts, and idempotent writers so throughput is never artificially inflated by replays or skips. Evaluate warm-up, steady state, failure/recovery, and total job wall time together—**scaling Spring Batch succeeds only when useful speed holds, SLAs are met, and business outputs remain exact**.
