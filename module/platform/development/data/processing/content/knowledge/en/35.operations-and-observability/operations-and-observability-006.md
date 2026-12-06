# Alerting When Data Stops Arriving or Backlogs Grow

## 1. Operational Problem: The Pipeline Is Running Yet Data Stopped Flowing

A data processing pipeline can stay in state **RUNNING**, its JVM alive and its health check returning `200 OK`, while input data has stopped arriving, consumers fail to read messages, or outputs remain stuck in queues for longer and longer. Users may see stale reports, delayed aggregations, or unreflected business events. If alerts trigger only when the process dies, such failures can persist for hours.

This lesson belongs to the **Operations and Observability** chapter of the **DATA_PROCESSING** module. The module focuses on designing pipelines that **normalize, filter, transform, group, join, and aggregate** using Java Collections/Stream API, while distinguishing batch, streaming, and distributed processing and solving **state, time windows, backpressure, errors, and output verification**. For such pipelines, alerts must measure **actual data flow across stages**, not merely whether a JVM or container is up.

Example order aggregation system:

~~~text
Source DB / API
       |
       v
   Message broker
       |
       v
  Java Consumer  -- normalize --> filter --> groupBy --> aggregate
       |
       v
  Reporting Database
~~~

Three distinct failures can all manifest as a stale report:

- **Source stopped emitting:** no new messages arrive even though orders are expected at this time.
- **Growing backlog:** the source emits normally, yet the consumer processes slower than ingress or hits errors, causing lag/queues to swell.
- **Sink not updating:** the consumer reads records, yet database writes fail, loop in retries, or stall in join/window steps.

After this lesson, learners should be able to identify observability signals, set alert conditions aligned with data arrival schedules, write sample alert rules, investigate root causes, and verify alerts accurately reflect business state.

## 2. Distinguishing Four Commonly Confused Concepts

| Signal | Definition | Question answered | Caveat |
| --- | --- | --- | --- |
| **Ingestion inactivity** | Time since the last record was observed at source/consumer | "Is new data arriving?" | Can be normal during low-traffic hours |
| **Backlog/lag** | Work that has arrived but is not yet processed or acknowledged at the chosen boundary | "How much work is waiting?" | Must understand exact broker/queue lag definition |
| **Output freshness** | Time since the last valid business result was written or newest published business timestamp | "How up-to-date is the data users see?" | Output may legitimately be absent when all records are filtered |
| **Heartbeat/liveness** | Service emits liveness signals, passes health checks, or scrapes metrics cleanly | "Is the process alive and observable?" | Does not prove the pipeline still produces valid data |

### 2.1. Two Freshness Clocks

Distinguish **processing time** (when the system receives or writes a record) from **event time** (when the event actually occurred).

Example: an order has `eventTime = 10:00`, is received by the consumer at `10:07`, and is committed by the sink at `10:08`. At `10:10`:

- Age since last receipt: `10:10 - 10:07 = 3 minutes`.
- Age since last sink write: `10:10 - 10:08 = 2 minutes`.
- Event-time latency of the record just written: `10:08 - 10:00 = 8 minutes`.
- Age of the newest published event time as of 10:10: `10 minutes`.

These are distinct quantities. A pipeline can continuously receive **late-arriving** records: "data recently arrived" metrics look healthy while users still view stale data. In windowed stream processing, watermarks, late events, and window-closing conditions determine event-time freshness. Name metrics and SLOs precisely so one clock is never confused with another.

**Watch for clock skew:** when using clocks across multiple machines or producer-supplied timestamps, synchronize clocks and guard against invalid/future timestamps. Never treat negative latencies caused by clock skew as "amazing freshness."

### 2.2. "No Data" Is Not Always a Failure

A daily batch running at 02:00 does not need new records every minute. A payment stream may have very few transactions overnight. A source whose records are all legitimately filtered out does not mean the consumer stopped working. Conversely, steady heartbeats can mask the absence of business events.

**Prerequisite before alerting on no-data:** at that time, the system is **expected to receive data** based on schedule, partition, seasonality, or source contract. You may need hourly schedules, holiday calendars, tolerated delays, and post-deploy/restart grace periods.

## 3. Minimum Signal Set to Measure at Each Stage

For batch or streaming, instrument clear boundaries so operations can tell how far records progressed:

| Location | Suggested metric | Type/unit | Meaning |
| --- | --- | --- | --- |
| Input received | `pipeline_source_records_total` | Counter, records | Records successfully read/received, even if filtered later |
| Last input received | `pipeline_last_source_record_timestamp_seconds` | Gauge, Unix seconds | Timestamp of most recently received record |
| Successfully processed | `pipeline_processed_records_total` | Counter, records | Records completing processing per contract |
| Filtered records | `pipeline_filtered_records_total` | Counter, records | Valid inputs legitimately producing no output |
| Sink write succeeded | `pipeline_sink_writes_total` | Counter, ops/batches | Write operations confirmed successful |
| Last sink write succeeded | `pipeline_last_sink_success_timestamp_seconds` | Gauge, Unix seconds | Detects output sink stopping updates |
| Current backlog | `pipeline_backlog_records` | Gauge, records | Records waiting at a clearly defined boundary |
| Oldest waiting record age | `pipeline_oldest_pending_age_seconds` | Gauge, seconds | How long a record has been waiting |
| Processing/write errors | `pipeline_errors_total` | Counter, errors | Labeled by processing step and stable error category |
| Latest batch | `pipeline_last_successful_run_timestamp_seconds` | Gauge, Unix seconds | Last batch job that finished and committed cleanly |
| Batch duration | `pipeline_run_duration_seconds` | Histogram, seconds | Tracks unusually long runs |
| Business output | `pipeline_published_event_time_seconds` | Gauge, Unix seconds | Maximum event time published per contract |

Metric names here are **illustrative conventions**, not mandatory standards of any specific library. In production, adopt conventions matching your observability stack.

Important definition details:

- Counters like `*_total` do not decrease within a process lifetime; on restart, counters reset. Use functions like `rate()`/`increase()` for analysis rather than subtracting raw samples across different process lifetimes.
- A backlog gauge can go up or down; know whether it counts records in the **broker**, internal queues, retry queues, or total uncommitted sink work.
- In Kafka, *consumer lag* is typically estimated from latest log position minus consumer-group committed/processed position. Understand broker semantics, offsets, retention, transactions, and rebalancing; offset deltas do not always map one-to-one to unfinished business events.
- Never assume `source_records_total - sink_writes_total` equals backlog. Pipelines have filters, joins, aggregations, fan-outs, and batch writes, so the two counters often have **different units**.
- The "last sink write" metric must update only when the **sink confirms success**. Issuing a request or queuing a retry is not enough.
- Metrics need stable labels such as `pipeline`, `env`, `stage`, and `result`. Avoid order IDs, eventIds, userIds, tokens, or payloads as labels: they explode cardinality and risk leaking data.

### Partitions and Distributed Workers

In multi-worker systems, total pipeline input can stay positive even when **one partition is stuck**. Measure both overall pipeline totals and, where operationally meaningful, stably configured partitions/consumer groups. Never create per-event labels. If partition counts are large, use summary dashboards and alert on critical groups to bound time-series count.

For overall pipeline freshness, "last record seen on any worker" can take the max timestamp—but that metric **masks a stopped partition**. Monitoring individual partitions requires per-partition input expectations; a legitimately quiet partition should not trigger pages.

## 4. From Measurements to Alert Conditions

### 4.1. When Data Stops Arriving

Let `t_now` be the current time and `t_last_source` be the timestamp of the last received record:

\[
\text{source\_idle\_seconds}=t_{\text{now}}-t_{\text{last source}}
\]

For an order stream expected to receive records continuously during business hours, consider an **illustrative hypothesis**: silence exceeding `5 minutes` sustained for another `5 minutes` fires an alert. If no data arrives throughout, detection latency can approach **10 minutes** plus evaluation/scrape intervals; never interpret `for: 5m` as alerting immediately after 5 minutes of silence.

Before enabling alerts in production, tune to normal inter-arrival distributions and business SLOs. Severity tiers help:

- **Warning:** quiet long enough to warrant inspection, or exceeding target freshness while still within recovery budget.
- **Critical:** exceeding staleness limits with visible user impact.
- **No alert:** during scheduled quiet windows, maintenance windows, or before a batch job is due.

**Remember to distinguish missing metrics from no records.** If the process dies or scraping breaks, timestamp checks may have no time series left to evaluate. Configure a dedicated alert for missing observability signals or scrape/health failures instead of treating "no metric present" as "all is well."

### 4.2. When Backlogs Grow

A simple model for pending record count `B`:

\[
B(t+\Delta t) \approx \max(0,\ B(t)+(\lambda_{\text{in}}-\lambda_{\text{out}})\Delta t)
\]

Where `λ_in` is the rate of work *entering the boundary* and `λ_out` is the rate of *completing that work*, in consistent records/second units. This is only an approximation assuming no dropped data, replays, branching, or changing work-unit definitions.

Suppose at the top of the hour there are **1,800 pending records**, ingress is **120 records/s**, and consumers finish **100 records/s**. After 10 minutes:

\[
B_{\text{after 10 min}}=1800+(120-100)\times600=13\,800
\]

Backlog **grows by 12,000** even though the consumer never stopped. Continuing at 100 records/s against 120 records/s ingress means backlog will never drain on its own. Scaling capacity to 150 records/s while ingress stays 120 gives a net drain rate of roughly 30 records/s, taking around `13,800 / 30 = 460 seconds` to clear backlog assuming steady rates.

An alerting policy should evaluate simultaneously:

1. **Absolute backlog level:** backlog exceeds a risk threshold.
2. **Trend:** backlog rises persistently rather than spiking briefly on batch ingestion.
3. **Oldest waiting record age:** a record waits too long even if total backlog count is small.
4. **Ingress vs. completion rate:** does the system have enough capacity to catch up before SLO breach?
5. **Output freshness:** are users already impacted?

When a source stops emitting, consumers can drain backlog to `0`, creating the illusion of a "very healthy system" while data is actually missing. Therefore **monitor no-data and backlog together**; never infer whole-pipeline health from one number.

### 4.3. When Batch Jobs Fail to Run or Run Late

For scheduled batches, it is usually more effective to alert when:

- No **successful run** finished before the committed deadline.
- The current run exceeds historical duration distributions or its allowed deadline.
- Source volume for the run falls below a justified minimum when the contract requires minimum counts.
- Output is not fully committed for the business date/session even if the process exited.

Example: a job must finalize prior-day data by **02:30** daily. Alert if past 02:30 there is still no **successful run record for that target business date**. Using `time() - last_source_record_timestamp > 300` makes no sense for this batch because multi-hour gaps are normal. Attach schedule ID, data period, and commit state to each run.

## 5. Example: Emitting Signals from a Java Application

To decouple measurement logic from metrics exporters, use a small class tracking timestamps and counts. The example below uses Java 17, `Clock` for testability, and JDK concurrency primitives:

~~~java
import java.time.Clock;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.LongAdder;

final class PipelineSignals {
    private final Clock clock;

    // 0 means the corresponding event has not been observed since startup.
    private final AtomicLong lastReceivedEpochSeconds = new AtomicLong(0L);
    private final AtomicLong lastSinkCommitEpochSeconds = new AtomicLong(0L);
    private final LongAdder receivedRecords = new LongAdder();
    private final LongAdder committedRecords = new LongAdder();

    // -1 means no valid backlog sample has been recorded yet.
    private final AtomicLong backlogRecords = new AtomicLong(-1L);

    PipelineSignals(Clock clock) {
        this.clock = clock;
    }

    void onSourceRecordReceived() {
        receivedRecords.increment();
        lastReceivedEpochSeconds.set(clock.instant().getEpochSecond());
    }

    void onSinkCommitSucceeded(long outputRecords) {
        if (outputRecords < 0) {
            throw new IllegalArgumentException("outputRecords must be >= 0");
        }
        committedRecords.add(outputRecords);
        lastSinkCommitEpochSeconds.set(clock.instant().getEpochSecond());
    }

    void onBacklogSample(long pending) {
        if (pending < 0) {
            throw new IllegalArgumentException("backlog cannot be negative");
        }
        backlogRecords.set(pending);
    }

    Snapshot snapshot() {
        return new Snapshot(
                receivedRecords.sum(),
                committedRecords.sum(),
                lastReceivedEpochSeconds.get(),
                lastSinkCommitEpochSeconds.get(),
                backlogRecords.get());
    }

    record Snapshot(
            long sourceReceivedTotal,
            long sinkCommittedRecordsTotal,
            long lastSourceRecordEpochSeconds,
            long lastSinkCommitEpochSeconds,
            long backlogRecords) {}
}
~~~

Call `onSourceRecordReceived()` right after receiving a record from the source per metric definition; call `onSinkCommitSucceeded()` **only after the write is confirmed successful**, never immediately before issuing the write. If a sink commits an empty batch due to legitimate filtering, name the timestamp update consistently: it marks the **last successful commit**, not necessarily the **last new output**. To measure output freshness, track the published record's timestamp or watermark separately.

`PipelineSignals` holds only in-JVM state. On restart, counters and timestamps reset. A metrics exporter (e.g., Micrometer → Prometheus or OpenTelemetry) maps the snapshot to metrics with the names above, and must explicitly define how to handle `0` (no receipt/commit yet) and `-1` (unknown backlog). **Do not export `-1` as a real backlog** or interpret timestamp `0` as "data from 1970." Use a clear "no sample yet" signal and monitor exporter availability.

For example, use `Clock.fixed` in unit tests to verify that only **real records** advance the input timestamp while heartbeats and snapshot reads do not, and that the sink timestamp updates only after commit succeeds. In multi-instance deployments, each instance exposes its own metrics; aggregation rules must avoid double-counting when scraping multiple replicas or across worker restarts.

## 6. Example Prometheus Alerting Rules

The rules below are **illustrative templates** for a streaming pipeline named `orders-live` in `prod`, **expected to receive regular data during monitored hours**. They assume timestamp gauges exist once the application starts, metrics use the example names, and scraping is healthy. Thresholds must be calibrated to real traffic, operating hours, and SLOs; these templates are not drop-in configurations for every pipeline.

~~~yaml
groups:
  - name: data-processing-flow-alerts
    rules:
      - alert: PipelineNoSourceRecords
        expr: |
          time() -
          max(pipeline_last_source_record_timestamp_seconds{
            pipeline="orders-live", env="prod"
          }) > 300
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "orders-live is not receiving new records"
          description: "Verify source schedule and check ingest, broker, and consumer."

      - alert: PipelineSourceMetricsMissing
        expr: |
          absent_over_time(pipeline_last_source_record_timestamp_seconds{
            pipeline="orders-live", env="prod"
          }[10m])
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Missing last-source-record signal for orders-live"
          description: "Check exporter, scrape target, restarts, and label changes."

      - alert: PipelineBacklogHigh
        expr: |
          sum(pipeline_backlog_records{
            pipeline="orders-live", env="prod"
          }) > 50000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "orders-live backlog exceeds threshold"
          description: "Check ingress/egress rates and oldest waiting record age."

      - alert: PipelineOldestPendingTooOld
        expr: |
          max(pipeline_oldest_pending_age_seconds{
            pipeline="orders-live", env="prod"
          }) > 600
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "orders-live has records waiting too long"
          description: "Check stuck workers, retries, sink errors, and partition skew."
~~~

How to read them:

- `time()` returns current evaluation time in Unix seconds; subtracting the latest received timestamp yields seconds of silence.
- `max(...)` takes the newest timestamp across instances. It works for **pipeline-wide** views, yet can mask a single stuck partition or worker.
- `absent_over_time(metric[10m])` detects zero samples matching the selector across the entire 10-minute window. Renamed metrics or stopped exporters trigger it; pair with `up`, scrape status, and monitoring-stack health signals.
- `sum(pipeline_backlog_records...)` is valid only if each series represents **a non-overlapping slice of backlog**. If the same backlog is reported by multiple replicas, summing double-counts it; adapt aggregation to actual architecture.
- `max(pipeline_oldest_pending_age_seconds...)` catches the oldest waiting record across partitions even when total backlog is small.
- `for: 5m` requires the expression to stay true for 5 minutes; if samples dip below threshold or series disappear, the pending timer can reset. Detection time also depends on scrape and evaluation intervals.
- Examples use fixed pipeline selectors so they won't alert for other pipelines; each pipeline needs owner-defined policies.

**Important note:** If gauge `last_source_record_timestamp_seconds` starts at `0` because no record has arrived yet, the no-data expression fires as soon as a sample is scraped. Configure startup grace periods, "source expected to have traffic" conditions, and "no record seen yet" semantics before going to production. Missing-metric alerts won't catch `0` if the exporter keeps emitting `0`; add startup/expectation logic.

To track backlog trends, dashboards can use `deriv(pipeline_backlog_records[10m])` when the backlog gauge has regular samples and stable labels. `deriv` estimates rate of change in **records/second**; it is noisy under batch processing, resets, partition rebalances, or step jumps. On-call rules should confirm trends alongside backlog thresholds, waiting ages, and sink freshness rather than paging on positive derivatives alone.

### 6.1. Does Zero Throughput Mean Data Stopped?

Monitor input rate via:

~~~promql
sum(increase(pipeline_source_records_total{
  pipeline="orders-live", env="prod"
}[10m]))
~~~

A value of `0` means **zero counter growth across a window with sufficient data**, accounting for how `increase` handles counter resets and extrapolation. If the metric **is completely absent**, however, the aggregation can return empty rather than 0. Check `absent_over_time` or scrape targets. For batched arrivals, choose a window larger than normal gaps between batches.

A pipeline with rising input yet flat sink output may simply be filtering out all records per design. Verify business rules, track `filtered_records_total` separately, and monitor commit health before calling it an error.

### 6.2. Deadline-Based Batch Alerts

For scheduled batches, emit **per-period run status**: `run_id`, data date, start time, success time, commit state, and deadline. Store state in the scheduler or a metadata table accessible to monitoring. Alert on "deadline passed without a **successfully committed** run for this data period," not merely "no records recently" on a process.

Never use unbounded `run_id` values as Prometheus labels, as cardinality grows and series become unmanageable. Keep `run_id` in logs, traces, or run metadata tables; export metrics with stable pipeline/environment/status labels.

## 7. Setting Thresholds from SLOs and Real Traffic

Thresholds in examples are purely explanatory. To design useful alerts, know:

1. **Business SLO:** how soon must a record appear in the sink from event time or receipt time?
2. **Source cadence:** steady, hourly, seasonal, or batch-scheduled?
3. **Load and capacity:** p50/p95 ingress rate, processing capacity, bursts, normal backlog depth, join/window lag.
4. **Observation latency:** scrape interval, evaluation interval, broker propagation delay, checkpoints, and `for` duration.
5. **On-call actionability:** every alert needs an owner, priority level, and clear remediation steps.

Hypothetical **illustrative table**:

| Pipeline type | Expected pattern | Suggested alert | Rationale |
| --- | --- | --- | --- |
| Peak-hour transaction stream | Records arrive almost every minute | No input for 5 min, sustained 5 min | Detects abnormal source silence |
| Low-traffic overnight stream | May go 30 min with zero events | Source heartbeats + expected data freshness | Avoids paging when traffic is legitimately quiet |
| Order consumer | Backlog normally below 2,000 records | Sustained high backlog, upward trend, and age breaching SLO | Detects capacity falling behind |
| Daily aggregation batch | Commit completes before 02:30 | No successful run for data period past deadline | Follows schedule contract, not per-minute traffic |
| 10-min windowed stream | Waits for watermark/late data per contract | Slow watermark or stale output event time | Detects stalled state/windows |

If a source emits a large burst then goes quiet on schedule, backlog spikes briefly. Alerting purely on `B > threshold` creates noise. Use appropriate `for` durations, waiting ages, drain rates, and burst schedules.

Watch out for **alert cascades**: a broker outage can trigger scrape errors, no-data, sink staleness, and retry alerts simultaneously. Share consistent pipeline/source/dependency labels to group notifications, reduce duplicate paging, and prioritize alerts reflecting user impact.

## 8. Distinguishing Root Causes via Correlated Signals

| Symptom | Common causes | Next check |
| --- | --- | --- |
| Source input = 0, backlog = 0, consumer alive | Producer/upstream stopped; legitimate low traffic; source-side filtering | Check source schedule, producer heartbeats, upstream tables/sources |
| Source input > 0, backlog growing, sink writes low | Slow consumer, processing errors, retries, backpressure, slow sink | Inspect consumer lag, CPU/GC, errors, and sink write latency |
| Backlog high yet steadily shrinking | Draining a load spike | Estimate drain ETA, compare to SLO |
| Backlog small, oldest waiting age very high | Stuck partition/key, poison message, blocked retry | Inspect per-partition wait age, DLQ, retry queue |
| Source input > 0, processing succeeds, no sink output | Valid filtering, open windows, write errors, or lost ACKs | Check filtered counts, watermarks, transactions, sink ACKs |
| Metrics vanish completely | JVM died, exporter/scrape failure, label change | Check `up`, service discovery, deployments, infra monitoring |
| Batch finishes "success" yet sink lacks data | Incomplete commit, wrong period processed, missing source data | Check run metadata, source/sink counts, reconciliation |
| Sink still writes yet published event time stalls | Late-arriving data, replay, stuck watermark | Inspect event-time lag, lateness, and checkpoints |

Never conclude from a single chart. Inspect **time series before and after the anomaly started**, config/deploy changes, dependency health, and correlated logs to separate cause from effect.

### Backpressure and In-Memory Queues in Java

When using `ExecutorService`, `BlockingQueue`, or multi-stage pipelines, an **internal backlog** can build outside the broker. Messages polled from the broker are not necessarily committed to the sink yet. For instance, if a consumer polls rapidly into an internal queue while sink writes are slow, broker lag can look low if offsets commit prematurely, yet the internal queue grows and risks data loss on crash.

Therefore define the "completed" boundary explicitly and monitor all of:

- Internal buffer queue depth + waiting age.
- Active task counts, per-stage latency, failure/retry rates.
- Consumer group lag relative to **safely committed** checkpoints/offsets.
- Timestamp of sink write confirmation and true sink data visibility.

With stateful or time-windowed aggregations, "no output yet" may legitimately mean waiting for the watermark; still, watermarks stuck longer than expected must be caught. Never force-emit incomplete windows just to make output freshness metrics look green.

## 9. Runbook When an Alert Fires

A good alert comes with clear actions; on-call responders can follow this sequence:

1. **Confirm impact:** which pipeline, environment, and dataset/report is delayed, and are users affected? Compute output age and check deadlines/SLOs.
2. **Confirm expectations:** is this active hours, a batch day, a low-traffic period, or known maintenance?
3. **Verify observability health:** are exporters, `up`, scrape endpoints, clock skew, and labels intact?
4. **Isolate the failing stage:** compare last input timestamp, backlog/age, processing successes, retries/errors, last sink commit, and watermarks.
5. **Investigate cause:** producer/broker, secrets/permissions, network, CPU/heap/GC, queues, partition skew, database sink, connection pools, bad schemas, poison messages.
6. **Controlled recovery:** reconnect, fix source, scale within safe limits, shed load/apply backpressure, isolate poison messages, or replay from checkpoints. Never advance committed offsets past durably processed data.
7. **Reconcile:** verify input counts, valid counts, filtered counts, unique events, aggregated outputs, and side effects after retries/replays.
8. **Close incident:** confirm backlog drains, wait ages fall, and outputs meet freshness/SLOs; record root cause, detection time, and alert improvements.

When scaling workers up to drain backlog, verify sink capacity, quotas, and retry policies; adding concurrency rarely solves bottlenecks at the database or a single hot partition. For exactly-once/idempotency, replay or alter checkpoints only via procedures guaranteeing zero lost or double-counted data.

An alert notification should include **pipeline, env, current deviation, threshold, start time, dashboard link, and runbook link**. Never attach customer payloads, tokens, or connection secrets to alert messages.

## 10. Verifying Alerts Before Going to Production

Alerts are functional code that must be tested, not copied blindly and left to wait for a real outage. Test with synthetic data, staging environments, and controllable clocks.

| Test scenario | How to simulate | Expected result |
| --- | --- | --- |
| Abnormal silence | Stop producer during expected traffic hours | No-data fires after threshold + `for` |
| Legitimate silence | Run during scheduled zero-traffic hours | No false paging |
| Monitoring loses metrics | Stop exporter or alter test selector | Missing-signal alert fires, errors not hidden |
| Consumer slower than producer | Throttle processing while keeping ingress steady | Backlog rises, wait age and output freshness lag |
| Short burst | Send fast burst then let consumer catch up | Does not page if within SLO |
| Single stuck partition | Stop processing one active partition | Partition/age alert fires if per-partition policy exists |
| Sink fails to commit | Inject write error or timeout | Source receives input yet sink freshness stalls; bounded retries |
| All data validly filtered | Feed only records failing filter condition | Zero sink output is not mistaken for business failure |
| Batch misses deadline | Suppress successful run signal for period | Past-deadline alert fires |
| Restart/rebalance | Restart worker or rebalance partitions | Counter reset does not cause prolonged false alerts |
| Replay and retry | Resend same event ID after failure | Aggregates and business side effects do not double |

### Example: Testing the Java Signals Class

To verify when milestones update without depending on system clock, use `Clock.fixed`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

class PipelineSignalsTest {
    @Test
    void sourceAndSinkTimestampsReflectDifferentMilestones() {
        Clock fixed = Clock.fixed(
                Instant.parse("2026-01-15T10:00:00Z"),
                ZoneOffset.UTC);
        PipelineSignals metrics = new PipelineSignals(fixed);

        assertEquals(0L, metrics.snapshot().lastSourceRecordEpochSeconds());
        assertEquals(0L, metrics.snapshot().lastSinkCommitEpochSeconds());

        metrics.onSourceRecordReceived();
        assertEquals(
                fixed.instant().getEpochSecond(),
                metrics.snapshot().lastSourceRecordEpochSeconds());
        assertEquals(0L, metrics.snapshot().lastSinkCommitEpochSeconds());

        metrics.onSinkCommitSucceeded(1);
        assertEquals(
                fixed.instant().getEpochSecond(),
                metrics.snapshot().lastSinkCommitEpochSeconds());
        assertEquals(1L, metrics.snapshot().sourceReceivedTotal());
        assertEquals(1L, metrics.snapshot().sinkCommittedRecordsTotal());
    }
}
~~~

This unit test verifies **instrumentation timing**; it does not prove Prometheus rules work against real scraped values. Also test in a monitoring environment: emit series, apply rules, wait through evaluation intervals, verify **pending → firing → resolved** transitions, plus missing-metric cases and paging delivery. For pipelines using real Kafka, databases, or schedulers, add integration tests confirming numbers reflect true post-commit/ACK semantics.

## 11. Practice Exercises

**Exercise 1 — Identify signals.** For a streaming pipeline reading from a broker, normalizing orders, filtering invalid records, and writing 10-minute window aggregates, map measurement points: input, filtered, processed, backlog, watermark, sink commit, newest published event time. Explain why `input - output` does not equal backlog.

**Exercise 2 — Tune policies.** Suppose stream A emits 100 events/minute during daytime and zero overnight; stream B emits only 1 event every 30 minutes; batch C runs at 02:00. Design appropriate no-data alert conditions for all three, including active schedules, timeouts, and missing-metric handling.

**Exercise 3 — Backlog math.** Starting with 1,800 backlogged records, ingress is 120 records/s, and consumer processes 100 records/s. Compute backlog after 10 minutes. Then scale processing to 150 records/s while ingress remains 120 records/s; estimate drain time assuming constant rates. Discuss factors making real life differ from this approximation.

**Exercise 4 — Write and test alerts.** Using Prometheus or an equivalent tool, simulate silent pipelines, growing backlogs, dropped exporter metrics, and missed batch deadlines. Record timelines for pending/firing transitions, detection latency, and any false-positive causes.

**Exercise 5 — Runbook.** Write a one-page runbook for rising Kafka consumer lag and stale sink output while the JVM remains healthy. Cover isolation steps, recovery, data reconciliation, and verifying replays do not inflate counts or side effects.

**Mastery criteria:** learners can separate **no-data**, **backlog**, **output freshness**, and **health**; measure accurately at source/processor/sink boundaries; set thresholds grounded in expectations and SLOs; design alerts that catch missing metrics; interpret metrics across batch, streaming, and distributed processing; and maintain runbooks plus tests proving alerts pinpoint real incidents without excessive noise.
