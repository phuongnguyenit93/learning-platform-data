# Continuously Growing Backlog Alerts in Distributed Spring Batch

> **Chapter:** Observability
>
> **Module:** SPRING_BATCH_SCALING_OPERATIONS — Scaling Spring Batch for large-data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing models; measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating jobs according to actual resources.

When a job runs 24 remote workers, a queue holding 50,000 requests **is not necessarily an incident**: the manager may have just loaded a large snapshot. However, if the backlog climbs across multiple measurement intervals, the oldest waiting item breaches its SLA, or the completion rate drops near zero while workers remain active, the system may be saturating the database, losing consumers, hitting broker redeliveries, or entering a retry storm.

**Continuously growing backlog alerting** must answer: *Which backlog? Is the unit chunks, partitions, messages, or business items? How many are waiting, in-flight, and unknown? Is ingestion outpacing worker completion, or did workers stall? Are we inside an expected execution window?* This lesson builds the metrics, alert rules, runbooks, and tests to detect problems early without trading away data correctness.

## Learning Objectives

After this lesson, you will be able to:

1. Define backlog per architecture: remote chunking, remote partitioning, local partitioning, multi-threaded steps, and durable work queues.
2. Separate `READY`, `RETRY_WAIT`, `IN_FLIGHT`, `UNKNOWN`, `DONE`, `QUARANTINED`, and dead-letter states; avoid double-counting redeliveries.
3. Calculate backlog growth rate, ingress/completion rates, oldest age, drain ETA, and deadline-breach forecasts.
4. Collect gauges/counters with Micrometer and Prometheus; apply `deriv`, `rate`, `for`, and recording rules according to metric type.
5. Write alerts for continuous growth, zero progress, overdue items, `UNKNOWN` outcomes, and stale/missing metrics.
6. Isolate root causes across manager, worker, broker, `JobRepository`, database, and downstream APIs, then scale or throttle capacity safely.
7. Test spikes, sustained backlog growth, lost replies, worker crashes, restarts, missed schedules, and telemetry outages.

## 1. A Large Backlog Alone Does Not Prove Overload

Consider a job importing 4 million orders via remote chunking, chunk size 200, with 16 consumers:

~~~text
01:02 ready backlog = 2,000 chunk requests
01:07 ready backlog = 5,000 chunk requests
01:12 ready backlog = 8,000 chunk requests
01:17 ready backlog = 11,000 chunk requests

Manager dispatch rate ≈ 30 chunks/s
Workers completion    ≈ 20 chunks/s
Net accumulation rate ≈ +10 chunks/s
~~~

If this trend persists, the system cannot keep up with ingestion. By contrast, with a single snapshot loaded once:

~~~text
01:00  ready =     0
01:01  ready = 8,000  (upstream burst)
01:02  ready = 7,000
01:05  ready = 4,000
01:10  ready = 1,000
01:12  ready =     0
~~~

That is a **legitimate spike** if workers can finish before the SLA. A naive `backlog > 2,000` rule on every scrape causes excessive noise. A well-crafted alert checks **threshold, trend, and sustained duration**, paired with a separate alert for overdue waiting items.

## 2. Defining Backlog in the Exact Unit

| Spring Batch model | Pending work unit | Must not be assumed |
| --- | --- | --- |
| **Remote chunking** | Unprocessed chunk requests, plus in-flight requests tracked separately | One message = one source item |
| **Remote partitioning** | Unfinished/undispatched logical worker partitions based on `StepExecution` and partition plan | One partition = one chunk or equal data volume |
| **Local partitioning** | Worker tasks in executor queue or pending partitions | `gridSize` equals actual running threads |
| **Multi-threaded step** | Chunk tasks waiting on `TaskExecutor` | `readCount` equals queue length |
| **Self-managed durable work queue** | Work IDs ready to claim or waiting for retry | One redelivery = one new work unit |
| **Kafka-based consumer** | Consumer group offset lag per topic-partition | Lag always equals uncommitted business effects |

Always display **units** on dashboards: `ready_messages`, `pending_partitions`, `pending_business_items`, `remaining_bytes`, `oldest_age_seconds`. Never add thousands of chunk requests to hundreds of worker partitions and call the sum total records.

### States That Must Be Kept Separate

In a self-managed work registry:

~~~text
READY        eligible to be claimed immediately
RETRY_WAIT   waiting until available_at/backoff expires
IN_FLIGHT    assigned to a worker without a confirmed outcome yet
UNKNOWN      commit/HTTP reply/ACK outcome uncertain
DONE         completed per business contract
QUARANTINED  record isolated under an approved policy
~~~

Define:

~~~text
pending_backlog = READY + RETRY_WAIT
ready_backlog   = READY
unresolved_work = READY + RETRY_WAIT + IN_FLIGHT + UNKNOWN
~~~

**QUARANTINED** sits outside pending because it has left the normal processing queue, yet it may still block publishing or require replay; track it with dedicated metrics and audits. `DONE` must be a confirmed outcome, not merely `write(...)` returning on a worker.

### Never Count Attempts as Work Units

~~~text
Logical work_id: W-17
  Delivery attempt #1: worker timeout
  Delivery attempt #2: lost reply
  Delivery attempt #3: idempotent no-op

unconfirmed work units = 1
delivery attempts      = 3
~~~

Broker deliveries, chunk attempts, `StepExecution`s, and business work IDs are distinct identities. Use **stable logical IDs** and unique constraints so redeliveries never inflate backlog counts.

## 3. One Pipeline Has Multiple Queues

~~~mermaid
flowchart LR
    S["Input snapshot"] --> M["Manager reader/dispatcher"]
    M --> Q[("Broker ready queue")]
    Q --> W["Workers"]
    W --> D[("Business DB / durable inbox")]
    D --> R["Reconciliation / projection"]
    R --> P["Publish"]
    Q --> B1["Ready / unacked"]
    D --> B2["Unapplied / UNKNOWN"]
    R --> B3["Publish blocked"]
~~~

For example, the broker queue shows `ready=0`, yet:

- `unacked=5,000`: workers pulled requests without ACKing yet.
- The inbox holds 500,000 events not yet applied in order.
- 40 `FAILED` partitions are awaiting restart.
- The publish gate is blocked by 100 `UNKNOWN` business operations.

**An empty queue does not prove business work finished.** Measure every queue and know the exact **finish line** expected by business users.

### Broker Ready, Unacked, Redelivery, and DLQ

| Signal | Meaning | Easily misinterpreted as |
| --- | --- | --- |
| Ready | Queued messages not yet delivered to consumers | Excludes requests currently in-flight |
| Unacked/in-flight | Delivered to consumer, awaiting broker ACK | Does not tell you whether the business DB committed |
| Redelivery | Message sent again | Not a new logical work item |
| DLQ | Messages routed to dead-letter queue | Not all items succeeded |
| Kafka lag | Consumer group offset delta | Not uncommitted business count if offset commit and DB are separate transactions |
| Reply pending | Manager lacks matching response | Timeout does not prove the worker failed to write data |

Exact metric and ACK semantics depend on the specific RabbitMQ/Kafka/Spring Integration adapter. Never assume a broker gives you exactly-once business effects automatically.

## 4. Backlog Rate Formula and Its Limits

For a single logical work unit type:

~~~text
B(t): pending backlog at time t
λ(t): rate of work added to pending, units/s
μ(t): rate of work validly completed, units/s
~~~

In an idealized model with no requeues, quarantines, `UNKNOWN`s, or complex state transitions:

~~~text
dB/dt ≈ λ - μ
~~~

If `λ > μ` for an extended period, the backlog grows. Real systems, however, also have:

- `IN_FLIGHT → READY` when leases expire.
- `RETRY_WAIT → READY` when backoff ends.
- `IN_FLIGHT → UNKNOWN` when responses vanish.
- `READY → QUARANTINED` when business validation fails.

Therefore, **`rate(enqueued_total) - rate(completed_total)`** is only a diagnostic signal, not guaranteed to equal the slope of pending in a multi-state machine. Measure state snapshots directly from an authoritative source.

### Slope Over a Time Window

~~~text
ΔB = B(t2) - B(t1)
growth = ΔB / (t2 - t1)
~~~

For example, backlog grows from 5,000 to 11,000 in 10 minutes:

~~~text
ΔB = 6,000 work units
Δt = 600 seconds
growth ≈ 10 units/s
~~~

This is the net accumulation rate, **not** raw producer send rate. A retry storm can also drive up the ready backlog.

### Why Measure Across Multiple Windows?

| Window | Good at catching | Limitation |
| --- | --- | --- |
| 1–2 minutes | Sudden outages, lost consumers | Sensitive to normal bursts |
| 10–15 minutes | Continuous growth, sustained bottlenecks | Slower detection lag |
| 30–60 minutes | Macro trends and capacity planning | Can mask short outages |
| SLA window | Will we finish by publish cutoff? | Requires accurate business schedule/manifest |

Combining **absolute backlog threshold + positive slope + `for` duration** avoids paging on a single batch load burst.

## 5. Oldest Item Age and Drain ETA

A backlog of 300 work units can still be critical if one item has been waiting **4 hours**. Conversely, 50,000 freshly loaded items may be completely normal with hours left before the SLA.

~~~text
oldest_ready_age_seconds
  = now - timestamp when the oldest READY work unit became eligible to claim
~~~

For `RETRY_WAIT` items whose `available_at` has not yet arrived, do not count them as **overdue `READY`**. Separate:

- `oldest_ready_age_seconds`.
- `oldest_retry_wait_age_seconds` if a retry SLA exists.
- `oldest_unresolved_age_seconds` from original operation creation time if business SLAs require it.

**Note:** if the SLA starts when the source created the event, never reset a business item's age when moving from `IN_FLIGHT` back to `READY`. Track `source_created_at` or `first_seen_at` separately.

### Forecasting ETA

If snapshot ingestion has stopped:

~~~text
T_drain ≈ B / μ
~~~

If ingestion continues and `μ > λ`:

~~~text
T_catch_up ≈ B / (μ - λ)
~~~

If `μ ≤ λ`, the system will **never catch up** while current rates persist. Never divide by zero or report ETA = 0.

Example:

~~~text
B = 90,000 units
μ = 200 units/s
λ = 150 units/s

T_catch_up = 90,000 / 50 = 1,800 seconds = 30 minutes
~~~

This estimate assumes comparable per-unit cost, steady throughput, and no skew or retry storms. When partitions differ in size, use remaining bytes/items or weighted progress.

## 6. Metrics to Measure and Units

| Application-defined metric | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `batch_work_units{state="ready"}` | Gauge | work IDs | Ready to claim immediately |
| `batch_work_units{state="retry_wait"}` | Gauge | work IDs | Waiting on backoff |
| `batch_work_units{state="in_flight"}` | Gauge | work IDs | Processing, outcome unconfirmed |
| `batch_work_units{state="unknown"}` | Gauge | work IDs | Uncertain outcome |
| `batch_work_units{state="quarantined"}` | Gauge | work IDs | Audited isolation |
| `batch_oldest_ready_age_seconds` | Gauge | seconds | Longest-waiting eligible work |
| `batch_work_units_enqueued_total` | Counter | events/transitions | Enqueues per contract |
| `batch_work_units_completed_total` | Counter | completed events | Completions per contract |
| `batch_worker_active` | Gauge | workers | Actually active workers |
| `batch_retry_attempts_total` | Counter | attempts | Retries/redeliveries |
| `batch_worker_lease_expired_total` | Counter | events | Lease expirations |
| `batch_chunk_rollbacks_total` | Counter | rollbacks | Chunk rollbacks |
| `batch_reconciliation_mismatch_total` | Counter | incidents/items | Discrepancies per definition |

This is a **sample metrics schema**, not metrics automatically exported by Spring Batch. Spring Batch supports observations/metrics depending on version, though end-to-end backlog across brokers, `JobRepository`, and business stores usually requires custom instrumentation.

### Do Not Confuse `StepExecution` Counters with Backlog

`StepExecution.readCount`, `writeCount`, `rollbackCount`, and skip counters measure one **execution**, not directly how many logical work units remain pending.

~~~text
partition-01 COMPLETED readCount=50,000
partition-02 STARTED   readCount=30,000
partition-03 FAILED    readCount=12,000
partition-04 not dispatched yet
~~~

You cannot compute `pending = 4 × 50,000 - SUM(readCount)` if partitions are uneven, rolled back, restarted, or use idempotent no-op writers. Compute remaining work from the **input manifest and logical partition states**, reconciled against business outputs.

## 7. Choosing Trustworthy Sources and Avoiding Duplicate Gauges

### Broker, `JobRepository`, or Business Work Registry?

1. **Broker exporter:** good for ready/unacked/redelivery/lag, measured in **messages**.
2. **`JobRepository`/`JobExplorer`:** good for Job/`StepExecution` state, aggregated by **logical partition** across restarts.
3. **Durable work registry:** good for `READY`/`RETRY`/`UNKNOWN` by **stable work ID**, if your architecture actually uses that queue state machine.
4. **Business ledger/inbox:** good for verifying committed effects/operations and reconciliation.
5. **Sealed input manifest:** good for expected item/byte counts and fixed partition plans.

If 4 manager replicas all query and export `batch_work_units{state="ready"}=10,000` (each reporting the **whole** pipeline), Prometheus `sum` produces **40,000** — off by 4x. Use **one authoritative exporter**, or `max`/leader aggregation only after verifying leader/freshness semantics. Only use `sum` when each series represents a **non-overlapping shard**.

### Recording Refresh Timestamps

A live exporter does not mean database queries succeeded. Export:

~~~text
batch_metrics_last_refresh_epoch_seconds
batch_metrics_refresh_failures_total
~~~

Update the timestamp only after a successful read. **Never set `backlog=0` when the database is unreachable**, or dashboards will falsely look finished.

## 8. SQL Example: Reading Backlog from a Durable Work Queue

This is a **self-managed work-unit schema**, not the default `BATCH_*` schema:

~~~sql
CREATE TABLE batch_work_queue (
    work_id        VARCHAR(160) PRIMARY KEY,
    pipeline       VARCHAR(120) NOT NULL,
    manifest_id    VARCHAR(160) NOT NULL,
    state          VARCHAR(30) NOT NULL,
    available_at   TIMESTAMPTZ NOT NULL,
    state_since    TIMESTAMPTZ NOT NULL,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_batch_work_state CHECK (
        state IN ('READY', 'RETRY_WAIT', 'IN_FLIGHT',
                  'UNKNOWN', 'DONE', 'QUARANTINED')
    )
);

CREATE INDEX idx_batch_queue_monitor
    ON batch_work_queue (pipeline, state, available_at);
~~~

Production queues also need owner/lease/fencing, attempts, priority, and an outcome ledger when using dynamic ownership. When using standard Spring Batch remote partitioning, **do not build a competing queue state machine that conflicts with `StepExecution`**; use this pattern only when your architecture genuinely requires a separate work queue.

### Counting States

~~~sql
SELECT
    pipeline,
    COUNT(*) FILTER (WHERE state = 'READY') AS ready_count,
    COUNT(*) FILTER (WHERE state = 'RETRY_WAIT') AS retry_wait_count,
    COUNT(*) FILTER (WHERE state = 'IN_FLIGHT') AS in_flight_count,
    COUNT(*) FILTER (WHERE state = 'UNKNOWN') AS unknown_count,
    COUNT(*) FILTER (WHERE state = 'QUARANTINED') AS quarantined_count
FROM batch_work_queue
WHERE pipeline = :pipeline
GROUP BY pipeline;
~~~

`FILTER` and `TIMESTAMPTZ` are PostgreSQL features; `:pipeline` is a Spring JDBC/DAO placeholder, not raw PostgreSQL syntax. On multi-million-row tables, avoid running `COUNT(*)` every second if it heats up the DB; use a 30–60 second cadence, proper indexes, and periodically reconciled read models/counters.

### Measuring `READY` Age from True Eligibility Time

~~~sql
SELECT COALESCE(
    EXTRACT(EPOCH FROM (
        NOW() - MIN(GREATEST(state_since, available_at))
    )),
    0
) AS oldest_eligible_age_seconds
FROM batch_work_queue
WHERE pipeline = :pipeline
  AND state = 'READY'
  AND available_at <= NOW();
~~~

If the SLA starts at source creation, query `source_created_at` separately; never artificially “rejuvenate” an item by resetting `state_since` on retry. The query above measures only **time spent in the current `READY` state**.

### Why Track `UNKNOWN` Separately?

When a worker commits/uploads successfully and the reply is lost, the manager marks the outcome `UNKNOWN`. `READY+RETRY_WAIT` can drop while business outputs **remain unconfirmed with the manager**. Never declare “job done” simply because pending counts are low while `UNKNOWN` or reconciliation mismatches persist.

## 9. Micrometer Gauges: Updating from an Authoritative Snapshot

To capture accurate numbers, a dedicated **monitor/poller** reads state snapshots and updates gauges for Prometheus.

### 9.1. Snapshot Definition

~~~java
public record BacklogSnapshot(
        long ready,
        long retryWait,
        long inFlight,
        long unknown,
        long quarantined,
        long oldestEligibleAgeSeconds) {}
~~~

This is an application-defined Java 17 record, not a built-in Spring Batch class.

### 9.2. Micrometer Publisher

~~~java
import java.util.concurrent.atomic.AtomicLong;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;

public final class BacklogGaugePublisher {

    private final AtomicLong ready = new AtomicLong();
    private final AtomicLong retryWait = new AtomicLong();
    private final AtomicLong inFlight = new AtomicLong();
    private final AtomicLong unknown = new AtomicLong();
    private final AtomicLong quarantined = new AtomicLong();
    private final AtomicLong oldestAgeSeconds = new AtomicLong();
    private final AtomicLong lastRefreshEpochSeconds = new AtomicLong();

    public BacklogGaugePublisher(
            MeterRegistry registry,
            String pipeline,
            String environment) {
        Tags base = Tags.of(
                "pipeline", pipeline, "environment", environment);
        registerState(registry, base, "ready", ready);
        registerState(registry, base, "retry_wait", retryWait);
        registerState(registry, base, "in_flight", inFlight);
        registerState(registry, base, "unknown", unknown);
        registerState(registry, base, "quarantined", quarantined);

        Gauge.builder("batch_oldest_ready_age_seconds",
                oldestAgeSeconds, AtomicLong::get)
                .tags(base).register(registry);
        Gauge.builder("batch_metrics_last_refresh_epoch_seconds",
                lastRefreshEpochSeconds, AtomicLong::get)
                .tags(base).register(registry);
    }

    private static void registerState(
            MeterRegistry registry, Tags base,
            String state, AtomicLong value) {
        Gauge.builder("batch_work_units", value, AtomicLong::get)
                .tags(base.and("state", state))
                .register(registry);
    }

    public void publish(BacklogSnapshot s, long nowEpochSeconds) {
        ready.set(s.ready());
        retryWait.set(s.retryWait());
        inFlight.set(s.inFlight());
        unknown.set(s.unknown());
        quarantined.set(s.quarantined());
        oldestAgeSeconds.set(s.oldestEligibleAgeSeconds());
        lastRefreshEpochSeconds.set(nowEpochSeconds);
    }
}
~~~

**Production requirements:** register the publisher as a bean that stays alive for the metric's lifetime; gauges may hold weak references to observed objects. Requires `MeterRegistry`, Spring Boot Actuator, and a compatible Prometheus registry. Sequential `AtomicLong` updates do not provide an **atomic snapshot across all metrics** during a scrape; if strict cross-metric consistency is required, publish an immutable snapshot/read model and export metrics accordingly.

### 9.3. Poller

~~~java
import java.time.Clock;
import org.springframework.scheduling.annotation.Scheduled;

public final class BacklogSnapshotPoller {

    private final BacklogSnapshotReader reader;
    private final BacklogGaugePublisher publisher;
    private final Clock clock;

    public BacklogSnapshotPoller(
            BacklogSnapshotReader reader,
            BacklogGaugePublisher publisher,
            Clock clock) {
        this.reader = reader;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Scheduled(fixedDelay = 30_000)
    public void refresh() {
        BacklogSnapshot s = reader.read();
        publisher.publish(s, clock.instant().getEpochSecond());
    }
}
~~~

`BacklogSnapshotReader` is an application interface you must declare and implement; `Clock` must be provided as a bean. `@Scheduled` requires enabling scheduling in application configuration. If `reader.read()` fails, **do not** update the timestamp as a successful refresh; emit a dedicated error metric/log and rely on stale alerts. Running this poller on multiple pods can export the same global backlog multiple times: prevent incorrect `sum` aggregation.

## 10. Prometheus: Picking the Right Function per Metric Type

Assume metrics are scraped with low-cardinality labels `pipeline` and `environment`.

~~~promql
# Total pending queue (ready + retry_wait) in logical work units.
sum by (pipeline, environment) (
  batch_work_units{state=~"ready|retry_wait"}
)
~~~

### `deriv` for Gauges, `rate` for Counters

| Question | Appropriate PromQL | Notes |
| --- | --- | --- |
| Backlog growing/shrinking | `deriv(gauge[15m])` | Estimates slope via linear regression |
| Absolute backlog change | `delta(gauge[15m])` | Gauge can go up or down |
| Completion throughput | `rate(completed_total[15m])` | Counter with clear semantics |
| Completed items in window | `increase(completed_total[15m])` | Counter estimate, not an authoritative unique ledger |
| Linear backlog forecast | `predict_linear(gauge[30m], 1800)` | Extrapolation only |
| Missing metric data | `absent_over_time(series[10m])` | Requires an expected-pipeline inventory |

**Never apply `rate` to a backlog gauge**: backlogs are not monotonically increasing counters. Conversely, never use `deriv` as a drop-in replacement for `rate` on a counter that can reset.

### Illustrative Recording Rules

~~~yaml
groups:
  - name: batch-backlog-recording
    interval: 1m
    rules:
      - record: pipeline:backlog_pending_work_units
        expr: |
          sum by (pipeline, environment) (
            batch_work_units{state=~"ready|retry_wait"}
          )

      - record: pipeline:backlog_growth_units_per_second:15m
        expr: |
          deriv(pipeline:backlog_pending_work_units[15m])

      - record: pipeline:completed_units_per_second:15m
        expr: |
          sum by (pipeline, environment) (
            rate(batch_work_units_completed_total[15m])
          )

      - record: pipeline:enqueued_units_per_second:15m
        expr: |
          sum by (pipeline, environment) (
            rate(batch_work_units_enqueued_total[15m])
          )
~~~

This is a sample rules file. If multiple instances emit the same **global gauge**, summing across duplicate instances will be wrong; ensure one authoritative exporter or match aggregation to real sharding semantics. If each instance emits only **non-overlapping shards**, summing is valid.

## 11. Continuously Growing Backlog Alert

The `BatchBacklogGrowing` rule requires simultaneously:

1. Pending backlog exceeds a meaningful threshold.
2. Positive slope over a 15-minute window.
3. Pipeline is inside its **expected active window**.
4. Condition holds for `for: 10m`.

Custom schedule metric:

~~~text
pipeline_schedule_active{pipeline="ordersImport",environment="prod"} 1
~~~

A value of `1` means policy **expects the pipeline to be processing**, not merely counting currently running workers. If workers die, this metric **must not** flip to `0` and silence the alert.

~~~yaml
groups:
  - name: batch-backlog-alerts
    rules:
      - alert: BatchBacklogGrowing
        expr: |
          (pipeline:backlog_pending_work_units > 2000)
          and on (pipeline, environment)
          (pipeline:backlog_growth_units_per_second:15m > 0.05)
          and on (pipeline, environment)
          (pipeline_schedule_active == 1)
        for: 10m
        labels:
          severity: warning
          owner: data-platform
        annotations:
          summary: "Pipeline {{ $labels.pipeline }} backlog is growing"
          description: "High pending backlog with sustained positive slope"
~~~

**Thresholds are illustrative:** `0.05 units/s` equals roughly 45 units per 15 minutes. A batch processing millions of units/s needs a different threshold, or baselines tied to snapshot size and SLA. `for` checks that the expression stays true across evaluations, not that backlog **grew monotonically every single second**.

### When Does This Rule Miss an Incident?

- Backlog is large and **shrinking too slowly to meet the deadline**.
- `Ready=0` while 5,000 work units are stuck `IN_FLIGHT`.
- `UNKNOWN` rises, causing pending to drop even though outcomes remain unconfirmed.
- Exporter died and series vanished or went stale.
- Job/scheduler created zero input when this cycle **was supposed to run**.

Thus you need complementary alerts rather than relying on a single slope rule.

## 12. Zero-Progress and Overdue Backlog Alerts

### 12.1. Backlog Present with Near-Zero Throughput

~~~yaml
- alert: BatchBacklogNoProgress
  expr: |
    (pipeline:backlog_pending_work_units > 300)
    and on (pipeline, environment)
    (pipeline:completed_units_per_second:15m < 0.01)
    and on (pipeline, environment)
    (pipeline_schedule_active == 1)
  for: 15m
  labels:
    severity: critical
  annotations:
    summary: "Pipeline {{ $labels.pipeline }} has backlog but is not completing work"
~~~

This rule requires `completed_units_per_second` to **exist** and represent a valid counter. If the exporter has not emitted the completion metric yet, the comparison yields an empty vector and stays silent; add a separate **telemetry missing alert**. The `0.01 units/s` threshold is illustrative.

### 12.2. Oldest `READY` Item Breaches SLA

~~~yaml
- alert: BatchOldestReadyTooOld
  expr: |
    (max by (pipeline, environment) (
      batch_oldest_ready_age_seconds
    ) > 3600)
    and on (pipeline, environment)
    (pipeline_schedule_active == 1)
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Oldest READY work over 1 hour for {{ $labels.pipeline }}"
~~~

Age increases at roughly **1 second per second** while an item waits, so `deriv(age) > 0` is unnecessary. The key signal is **age exceeding threshold**. If an `IN_FLIGHT` item hangs for hours, this rule misses it; pair with `oldest_unacked_age_seconds` or `oldest_unresolved_age_seconds`.

### 12.3. `UNKNOWN` Must Never Be Treated as Completed

~~~yaml
- alert: BatchUnknownOutcomes
  expr: |
    sum by (pipeline, environment) (
      batch_work_units{state="unknown"}
    ) > 0
  for: 15m
  labels:
    severity: critical
  annotations:
    summary: "Pipeline {{ $labels.pipeline }} has unconfirmed outcomes"
~~~

`> 0` fits systems where `UNKNOWN` cannot linger beyond 15 minutes. Other systems may threshold by operation count, `UNKNOWN` age, or business risk; do not page immediately for a reply delayed by a few seconds.

### 12.4. Dead-Letter and Quarantine

If DLQ/quarantine exceeds thresholds, raise a dedicated alert with **reason codes** and an audit workflow. Never treat DLQ as completed backlog, and never assume DLQ message count equals business record count: one chunk request can hold many items.

## 13. Predicting Deadline Breaches Even While Backlog Shrinks

A pipeline has 200,000 work units left at 06:00, completion rate is 100 units/s, and the publish deadline is 06:15:

~~~text
ETA = 200,000 / 100 = 2,000 seconds
    = 33 minutes 20 seconds

Deadline in 15 minutes
→ risk of missing deadline even as backlog shrinks.
~~~

Once a snapshot has **stopped ingesting**, you can export a custom metric:

~~~text
pipeline_publish_deadline_epoch_seconds
~~~

Sample ETA check:

~~~promql
(
  pipeline:backlog_pending_work_units
  /
  clamp_min(pipeline:completed_units_per_second:15m, 0.001)
)
>
(
  pipeline_publish_deadline_epoch_seconds - time()
)
~~~

**Limitations of this formula:** it ignores in-flight work, `UNKNOWN`s, data skew, and reconciliation/publish duration; if throughput shifts, ETA shifts too. Once the deadline passes, the right-hand side turns negative and the alert must be treated as **deadline already missed**, not a routine forecast.

### `predict_linear`

~~~promql
predict_linear(
  pipeline:backlog_pending_work_units[30m],
  1800
) > 10000
~~~

`predict_linear` extrapolates backlog 30 minutes ahead linearly; it is **not** accurate across a massive one-time ingest burst, worker scaling changes, or mass broker requeues. Use it as a triage aid and validate against workload history.

### SLAs Tied to Business Dates

Between 00:00 and 07:00, a job may process multiple business cycles. Deadlines should come from a defined **run registry/manifest/`businessDate`**, not a single worker pod's local clock or one `JobExecution` timestamp. If the scheduler misses a cycle, queue depth may read 0 while that cycle's SLA is still missed.

## 14. Missing Telemetry Does Not Mean Backlog Returned to 0

~~~text
01:00 exporter reports backlog=40,000
01:01 database poll times out
01:02 scrape still succeeds but values stay frozen
01:10 exporter killed, metric series disappears
~~~

If a dashboard fills missing values with 0, operators may think the batch finished. Monitor:

1. `up` for metrics exporters/Prometheus targets.
2. `batch_metrics_last_refresh_epoch_seconds`.
3. Query failures/timeouts on the backlog source.
4. Missing series compared against an **expected pipelines inventory**.
5. `JobRepository` and business outcomes whenever telemetry degrades.

### Stale Refresh

~~~yaml
- alert: BatchBacklogTelemetryStale
  expr: |
    (time() - max by (pipeline, environment) (
      batch_metrics_last_refresh_epoch_seconds
    )) > 180
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Backlog metrics not refreshed for {{ $labels.pipeline }}"
~~~

This rule fires when the exporter still emits a stale `last_refresh`. If the series **vanishes completely**, the expression returns nothing; pair it with target-down or missing-series rules.

~~~yaml
- alert: BatchBacklogExporterMissing
  expr: |
    absent_over_time(
      batch_work_units{
        pipeline="ordersImport",
        environment="prod",
        state="ready"
      }[10m]
    )
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "No backlog metrics for ordersImport prod"
~~~

This rule targets **one specific pipeline**. With dynamically created pipelines, maintain an expected-pipelines list and generate rules or join against inventory metrics; `absent_over_time` cannot discover arbitrary missing label sets on its own.

## 15. Operating Windows and Planned Pauses

A Batch job runs only 01:00–06:00. At 22:00, 100,000 events sit staged in the queue; idle workers are **intentional**:

~~~text
22:00 pending=100,000, expected_active=0
01:00 pending=100,000, expected_active=1
01:10 pending= 90,000, expected_active=1
~~~

`BatchBacklogGrowing` can activate only inside the expected active window. However:

- **Missed schedules** must still alert when no `JobExecution` is created.
- **Deadline violations** must still alert outside dispatch hours if publishing never happened.
- **`UNKNOWN` or data reconciliation mismatches** must never stay silent just because it is daytime.
- **Missing telemetry** must still be caught whenever a pipeline is expected to be monitored.

### Context-Aware Alert Policy

| Condition | Action |
| --- | --- |
| Approved planned pause, before SLA | Do not page merely on ready backlog growth |
| Expected active with zero workers | Alert on no progress / zero capacity |
| Deadline reached with incomplete data | Page SLA/integrity even if workers are paused |
| Scheduled worker maintenance downtime | Time-boxed Alertmanager silence, keeping minimal monitoring |
| Exporter dead | Alert missing telemetry; never set `schedule_active=0` to hide failures |
| Quarantine exceeds quality threshold | Separate data-quality alert |

`pipeline_schedule_active` must come from a **run registry/admission policy**, never from `worker_active > 0`. If workers die, expected active must stay `1` so alerts keep firing.

### Avoiding Alert Storms

If 24 partitions all hit the same DB error, do not fire 24 identical pages. Group by `environment`, `pipeline`, and `dependency`; label with `severity` and `owner`. Never put unbounded `StepExecutionId`, `sourceKey`, or raw exception messages into time-series or alert labels. Use Alertmanager grouping/inhibition carefully without **suppressing distinct business integrity or SLA incidents**.

## 16. Root-Cause Triage Runbook

~~~mermaid
flowchart TD
    A["Continuously growing backlog alert"] --> B{"Are metrics fresh?"}
    B -- "No" --> E["Fix exporter / scrape / source poll"]
    B -- "Yes" --> C{"Ingress rising or completion dropping?"}
    C -- "Ingress rising" --> G["Burst, manifest, capacity & deadline"]
    C -- "Completion dropping" --> D{"Are workers still active?"}
    D -- "No" --> W["Pod/consumer/broker connection"]
    D -- "Yes" --> F{"Where is the bottleneck?"}
    F --> DB["DB pool/lock/rollback"]
    F --> API["HTTP 429/timeout"]
    F --> CPU["CPU/heap/GC/disk"]
    F --> BRO["Broker/reply/JobRepository"]
    G --> R["Bounded backpressure/scaling"]
    W --> R
    DB --> R
    API --> R
    CPU --> R
    BRO --> R
    R --> X["Verify progress + reconciliation"]
~~~

### Symptom Matrix

| Observation | Hypothesis | What to check |
| --- | --- | --- |
| Ready growing, consumers=0 | Worker pods missing or disconnected from broker | Deployment/readiness, broker consumer count |
| Ready dropping, unacked growing | Workers pull requests then stall | P95 chunk duration, DB locks, prefetch, ACK |
| In-flight growing, reply timeouts | Manager missing results; workers may have committed | Correlation, `StepExecution`, business ledger |
| Retry-wait growing and many 429/503s | Downstream throttling/outage | HTTP metrics, rate limits, retry budgets |
| Rollbacks/deadlocks rising | Database contention | Connection pool, lock waits, SQL timing |
| High CPU, network unsaturated | Parse/transform/serialization bottleneck | CPU profile, heap, GC |
| Low queue depth, rising `UNKNOWN` | Work moving into unconfirmed state | Reconciler, external provider status |
| One partition 10x slower | Input skew / hot key | Input bytes, item counts, partition plan |
| Queue empty, not published | Stuck in projection/reconciliation | Quality gate, inbox, manifests |
| Metrics frozen, worker logs active | Telemetry broken | `up`, last refresh, poll errors |
| No input, cycle never launched | Missed schedule / missing upstream | Run registry, sealed source manifest |

### 12-Step On-Call Sequence

1. **Confirm metrics are fresh** and verify the exact unit (queues, partitions, items).
2. **Pin down the data cycle:** `JobInstance`, `JobExecution`, business date, `sourceVersion`/manifest.
3. **Read trends:** pending counts, 5/15/30-min slopes, ingress/completion rates, oldest age, and deadline.
4. **Separate states:** `READY`, `RETRY_WAIT`, `IN_FLIGHT`, `UNKNOWN`, DLQ/quarantine, `DONE`.
5. **Inspect worker capacity:** active replicas/consumers, thread pool queues, readiness, GC/CPU/memory.
6. **Inspect the broker:** ready/unacked/redeliveries, consumer lag, reply/correlation timeouts.
7. **Inspect `JobRepository`:** failed/stopped/running `StepExecution`s, rollback/commit counts, and checkpoints.
8. **Inspect dependencies:** DB pools, locks, API rate limits/429s, object storage GETs, network.
9. **Isolate root cause:** legitimate burst, insufficient capacity, hot partition, outage, poison work, or lost replies.
10. **Adjust safely:** scale gradually if downstream has headroom; throttle dispatch when dependencies choke; fix root cause.
11. **Verify recovery:** backlog slope turns negative, oldest age drops, completion rate rises, `UNKNOWN`/DLQ stop climbing.
12. **Reconcile business outcomes before publishing:** expected source counts, unique outputs, quarantines, and unconfirmed effects.

Never delete pending messages, raise `skipLimit` for infrastructure errors, or manually edit `BATCH_*` tables to force `COMPLETED`.

## 17. Why Growing Backlog Does Not Mean Blindly Adding Workers

Suppose 12 workers reach 1,000 items/s because the DB is nearly saturated on writes. Scaling to 24 workers can result in:

~~~text
12 workers -> 1,000 items/s
24 workers ->   900 items/s
              higher lock waits
              more rollbacks/retries
              DB connections exhausted
~~~

The bottleneck may be CPU, disk I/O, WAL/redo throughput, network, broker, DB locks, API quotas, or a per-key sequencer. **Increasing concurrency can reduce throughput**.

### Tuning According to the Bottleneck

| Bottleneck | Sound decision |
| --- | --- |
| High worker CPU with DB/API headroom | Scale workers incrementally |
| Rising DB pool/lock waits | Lower chunk/worker concurrency; optimize queries/indexes |
| Rising API 429/503s | Cluster-wide rate limiting, bounded retry/backoff + jitter |
| High broker request/reply latency | Inspect middleware, message size, correlation |
| Hot `JobRepository` metadata | Reduce tiny partitions/metadata writes; size pool |
| Uneven large input files | Adjust partition sizing in a planned new job/snapshot |
| Keys requiring strict ordering | Shard by key rather than forcing global FIFO unnecessarily |

### Autoscaling and Backpressure

KEDA/HPA can scale consumers on queue depth/lag or custom metrics. However, a 1-million-message burst can make the autoscaler spin up pods faster than the DB can handle. Enforce:

- Max worker concurrency capped by **database/API capacity**.
- Graceful drain on scale-down; never treat pod termination as `StepExecution` completion.
- Durable queues and clear ACK semantics to prevent lost work.
- Business idempotency and reconciliation upon redelivery.
- Circuit breakers/health gates so you stop dispatching into failing dependencies.
- Scaling metrics combining `worker_active`, `completed_rate`, and dependency health—not depth alone.

### Policy Pseudocode

~~~text
if dependency_degraded:
    pause_new_dispatch()
    preserve_durable_pending_work()
elif db_pool_wait_high or api_429_high:
    reduce_dispatch_rate()
elif backlog_slope_positive_sustained and resources_have_headroom:
    scale_workers_gradually()
else:
    keep_capacity()
~~~

This is an **application policy**, not a built-in Spring Batch API. Never kill workers immediately upon backlog growth while transactions or external effects are in uncertain states.

## 18. Remote Chunking: Ready Queue Cannot Detect Lost Replies

~~~text
Manager sends C-101, C-102, C-103.
Worker A commits C-101, reply arrives.
Worker B commits C-102, reply lost.
Worker C still processing C-103.

Broker ready depth = 0.
Yet C-102 and C-103 still have no manager-confirmed outcome.
~~~

Instrument:

| Metric | Interpretation |
| --- | --- |
| `chunk_requests_dispatched_total` | Attempts dispatched per contract |
| `chunk_replies_correlated_total` | Replies matched to the right logical request |
| `chunk_requests_unresolved` | Requests lacking a confirmed outcome |
| `oldest_chunk_unresolved_age_seconds` | Longest-unconfirmed request |
| `chunk_reply_timeouts_total` | Timeouts; does not equal business failure |
| `chunk_redeliveries_total` | Redeliveries from broker/adapter |

Do not compute unresolved as `dispatched_total - replies_total` if counters include duplicate replies or redeliveries; use **correlation identity** and a state machine. A manager timeout after worker DB commit requires reconciliation, not treating the chunk as bad data.

### Differences in Remote Partitioning

Suppose 200 logical partitions:

~~~text
COMPLETED  = 150
RUNNING    = 20
FAILED     = 5
PENDING    = 25
UNKNOWN    = 0
~~~

`unfinished = 50 partitions`, broken into `ready/pending=25`, `failure recovery=5`, and `in-flight=20`. Never equate 150/200 = 75% **records** if partitions vary in size. Use expected records/bytes from the manifest.

`StepExecutionId` can change on restart; aggregate by **logical partition key** so you do not count the same partition twice. Nor is a `FAILED` partition automatically `READY` for any worker to re-run immediately before reconciling external side effects.

## 19. Structured Logs Linking Backlog to `JobRepository`

When alerts fire, logs should include:

~~~text
jobName
jobInstanceId / jobExecutionId
stepName / stepExecutionId
partitionName
sourceVersion / manifestId
workerId / podId
chunkRequestId / correlationId (if remote)
errorCode / outcome
elapsedMs
~~~

~~~json
{
  "event": "chunk_reply_timeout",
  "jobName": "ordersImport",
  "jobExecutionId": 502,
  "stepExecutionId": 719,
  "partitionName": "partition-0007",
  "chunkRequestId": "C-101",
  "workerId": "worker-12",
  "outcome": "UNKNOWN",
  "errorCode": "REPLY_TIMEOUT",
  "elapsedMs": 90000
}
~~~

This is a **custom log schema**. Do not assume Spring Batch emits these fields automatically. Local/multi-threaded workers must bind/clean SLF4J MDC on the right thread; remote workers must reconstruct identity from `StepExecution`/message envelopes rather than assuming MDC crosses the broker.

**Never use source IDs or sensitive payloads as metric labels**; keep access-controlled logs/audits for investigating individual business items.

## 20. Testing Metrics and Alerts

### 20.1. Testing Backlog Classification

~~~text
READY        = 120
RETRY_WAIT   = 20
IN_FLIGHT    = 35
UNKNOWN      = 3
QUARANTINED  = 2
DONE         = 500

Expected:
  pending_backlog = 140
  ready_backlog   = 120
  unresolved_work = 178
~~~

Every logical work ID must hold exactly one recognized state in a snapshot; redeliveries must not spawn new work IDs.

### 20.2. Unit Testing the Micrometer Publisher

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;

class BacklogGaugePublisherTest {

    @Test
    void publishSnapshotToGauges() {
        try (SimpleMeterRegistry registry = new SimpleMeterRegistry()) {
            BacklogGaugePublisher publisher =
                new BacklogGaugePublisher(
                    registry, "ordersImport", "test");

            publisher.publish(
                new BacklogSnapshot(120, 20, 35, 3, 2, 900),
                1_700_000_000L);

            assertEquals(120.0,
                registry.get("batch_work_units")
                        .tags("pipeline", "ordersImport",
                              "environment", "test",
                              "state", "ready")
                        .gauge().value());

            assertEquals(900.0,
                registry.get("batch_oldest_ready_age_seconds")
                        .tags("pipeline", "ordersImport",
                              "environment", "test")
                        .gauge().value());
        }
    }
}
~~~

Requires JUnit 5 and Micrometer dependencies. This unit test verifies **gauge values**, not the database snapshot query, scrape endpoint, or recording rules.

### 20.3. Testing a Spike That Drains

~~~text
Backlog by minute:
  0 -> 8,000 -> 7,000 -> 5,000 -> 3,000 -> 1,000 -> 0

Expected:
  BatchBacklogGrowing does not fire solely from the brief spike.
  Age/deadline alerts can still fire if SLA is breached.
~~~

### 20.4. Testing Continuous Growth

~~~text
Backlog every 5 minutes:
  1,000 -> 3,000 -> 5,000 -> 7,000 -> 9,000 -> 11,000

Expected:
  Sufficient samples in the 15-minute window.
  After for=10m, alert fires when active window=1.
  Does not fire below the absolute threshold.
~~~

### 20.5. Testing Missing Telemetry

- Exporter serves `/metrics` while DB query fails: `last_refresh` freezes and stale alert fires.
- Exporter is killed: series disappear; `up`/absent-series rule fires.
- Dashboard never replaces missing values with zero.
- After recovery, metrics return and alerts resolve cleanly.

### 20.6. Fault-Injection Matrix

| Scenario | Expectation |
| --- | --- |
| Two workers claim the same work | Logical work ID never counted twice |
| Worker crashes before commit | Work has a valid retry path per state machine |
| Worker commits while ACK/reply drops | `UNKNOWN`/reconciliation; not counted as a new request |
| Broker redelivers chunk three times | Attempts rise; business effect stays unique |
| Manager receives replies out of order | Accurate correlation; outstanding requests never swapped |
| Partition restarts with new `StepExecution` | Logical progress never doubled |
| Many records quarantined | Quality backlog separated from `ready` |
| Exporter DB poll fails | Stale telemetry alert; never reports fake `ready=0` |
| Scheduled job pause | Capacity alerts suppressed; SLA/integrity alerts stay active |
| High worker CPU with DB headroom | Incremental scaling turns slope negative |
| DB pool saturated | No blind worker scaling; dispatch throttled |
| Kafka consumer rebalance | Brief lag spikes filtered by `for` |
| Missed schedule created zero work | Run registry alerts even when `queue depth=0` |
| Publish attempted with `UNKNOWN` remaining | Blocked by quality gate |
| Manager `StepExecution` `FAILED` | Alerts/recovers per metadata; empty queue not treated as done |

### 20.7. Testing Prometheus Rules

In CI/QA, use `promtool test rules` with time-series fixtures and expected alert firings. This guide only describes the testing approach and **does not execute test/Gradle commands**. Specifically verify that rules do not stay silent if a completion counter has never been emitted yet.

## 21. Case Study Exercise

A Spring Batch job reads **12 million orders** via RabbitMQ remote chunking, chunk size 200, with 32 workers. By 02:00:

~~~text
01:30 ready_chunks =  2,000
01:40 ready_chunks =  5,000
01:50 ready_chunks =  8,000
02:00 ready_chunks = 11,000

Manager dispatch      = 40 chunks/s
Workers completed     = 20 chunks/s
Broker unacked        = 5,000
Worker replicas       = 32
DB pool usage         = 100%
DB deadlocks/rollback = steadily rising
HTTP 429              = rising
UNKNOWN outcomes      = 250
Oldest READY age      = 38 minutes
Publish deadline      = 06:30
~~~

The ops team suggests scaling workers to 80, raising `skipLimit`, and adding a `ready_chunks > 5000` rule on every scrape. Another team wants to disable all alerts during maintenance hours.

**Questions:**

1. How many business items does `ready_chunks=11,000` represent? Can you simply multiply by chunk size 200 if the final chunk may be smaller?
2. Why does completion lagging behind dispatch grow the backlog, yet subtracting the two counters doesn't always match exact pending counts?
3. What kind of backlog is `unacked=5,000`, and what separate alert is needed?
4. Why might scaling to 80 workers make the DB and HTTP API worse?
5. With 250 `UNKNOWN` outcomes, is shrinking pending enough to prove data safety?
6. Design `BatchBacklogGrowing` to filter spikes using window, slope, and `for`.
7. Which independent alerts must exist: no progress, oldest age, SLA, stale telemetry, and `UNKNOWN`?
8. When dependencies are saturated, should you throttle dispatch or keep scaling?
9. Which sources confirm committed chunks and which workers need restarting?
10. Which tests guarantee dead exporters or missed schedules still raise alerts?

**Answer guidance:** The queue counts **chunk requests**, requiring metadata/manifests to compute exact item counts. A sustained positive slope shows ingestion outpacing completion or rising requeues; saturated DB pools and 429s flag downstream bottlenecks, so **never scale workers blindly**. Low `READY` does not mean `DONE` while `UNKNOWN` and unacked work remain. Build alerts from **absolute backlog + slope + `for` + schedule**, alongside age/SLA/no-progress/telemetry/integrity alerts. Apply backpressure, investigate DB/API/broker bottlenecks, preserve business idempotency, and reconcile before publishing; **never** raise `skipLimit` for infrastructure errors.

## 22. Production Readiness Checklist

| Check | Passing criteria |
| --- | --- |
| Backlog unit | Clear messages/chunks/partitions/items/bytes |
| Source of truth | Known authoritative source, unique work IDs, duplicate prevention |
| State model | `READY`/`RETRY_WAIT`/`IN_FLIGHT`/`UNKNOWN`/`QUARANTINED`/`DONE` |
| Input snapshot | Expected work and partition identities stay stable |
| Gauge/counter | Correctly typed; `deriv` on gauges, `rate` on counters |
| Trend alert | Absolute threshold + window + `for` |
| Age/SLA alert | Detects aging backlog even while shrinking |
| No-progress | Catches stalled backlog with zero completions |
| Missing metrics | `up`/last-refresh/absent-series all monitored |
| Schedule | Planned pauses never silence SLA/integrity alerts |
| Cardinality | No unbounded per-item/`StepExecution` labels |
| Multi-replica | No backlog inflation from summing global gauges |
| Dependencies | DB/broker/API/worker metrics visible on dashboards |
| Retry/restart | Stable logical work keys and idempotent writers |
| Runbook | Bottleneck triage tree and safe recovery procedures |
| Verification | Reconciliation across source, outcomes, and publish gate |
| Tests | Spikes, trends, stale data, redeliveries, crashes, missed schedules |

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, partitioning, and scaling.
- [Spring Batch Reference — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote chunking, remote partitioning, and workers.
- [Spring Batch Reference — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): Batch observations/metrics.
- [Spring Batch Reference — Metadata Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `JobExecution`/`StepExecution`/counters.
- [Spring Batch Reference — Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints and restarts.
- [Spring Boot Reference — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer/Actuator.
- [Micrometer Reference](https://docs.micrometer.io/micrometer/reference/): gauges, counters, and registries.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `deriv`, `predict_linear`, `absent_over_time`.
- [Prometheus — Recording Rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): creating aggregated series.
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `expr`, and annotations.
- [Prometheus — Unit Testing for Rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): testing time-series rules.
- [Alertmanager — Configuration](https://prometheus.io/docs/alerting/latest/configuration/): grouping, silences, and inhibition.
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): ready/unacked semantics.
- [RabbitMQ — Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): ACK/redelivery.
- [Apache Kafka Documentation](https://kafka.apache.org/documentation/): consumer offsets and lag.
- [KEDA Scalers](https://keda.sh/docs/latest/scalers/): event-driven autoscaling.

> **Key takeaway:** A **continuously growing backlog** signals that work is arriving faster than it finishes or is getting stuck — **not an automatic reason to crank up worker count**. Define exact units and states; monitor **backlog slope, completion rate, oldest age, deadlines, and missing telemetry**. In distributed Spring Batch, an empty queue never proves data correctness: reconcile broker state, worker `StepExecution`s, `JobRepository`, the business idempotency ledger, and outputs before publishing.
