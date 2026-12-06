# Measuring Data Latency from Event Creation to Result Availability

## 1. Operational Problem: Data Is Correct but Arrives Late

In **DATA_PROCESSING**, a pipeline can read data from applications, databases, files, or message brokers; normalize, filter, transform, join, group, and aggregate using Java Collections, the Stream API, or batch, streaming, and distributed processing systems. The final values may be accurate yet **no longer timely** for users or downstream services.

For example, an order occurs at 10:00, yet the revenue report only sees it at 10:06. The `map` and `filter` steps may take only a few milliseconds; most of the actual time is spent in scheduling delays, broker queues, waiting for windows to close, checkpoints, writing to the data store, or refreshing indexes. Measuring only the execution time of processing functions will miss this issue.

The focus of **Operations and Observability** here is measuring and maintaining **data latency from event occurrence to usable results**. After this lesson, learners can:

- Precisely define occurrence, ingestion, processing, commit, and result visibility milestones.
- Compute end-to-end latency and its components without confusing them with a single stage's runtime.
- Measure **data freshness**, detect silent sources, backlogs, and missing outputs.
- Collect metrics, logs, and traces with bounded cardinality and identify clock skew issues.
- Design alert thresholds, trace incidents, and verify recovery for batch, streaming, and distributed pipelines.
- Verify that measurements do not ignore filtered records, retries, late events, backfills, or sink failures.

## 2. Timeline Diagram and Milestone Naming

Before adding instrumentation, establish a milestone diagram shared by both development and operations teams:

```mermaid
flowchart LR
    A["t0: event occurred"] --> B["t1: source emit / publish"]
    B --> C["t2: pipeline ingest"]
    C --> D["t3: processing complete"]
    D --> E["t4: sink confirms commit"]
    E --> F["t5: result readable"]
```

| Milestone | Suggested name | Meaning | Who typically generates the timestamp? |
| --- | --- | --- | --- |
| `t0` | `occurredAt` / event time | Time the event happened per business contract | Source system or emitting device |
| `t1` | `publishedAt` | Record emitted or confirmed in the distribution source | Producer/CDC connector/broker depending on definition |
| `t2` | `ingestedAt` | Pipeline receives the record to begin processing | Consumer/source operator |
| `t3` | `processedAt` | Transform, join, and aggregation within measurement scope complete | Worker |
| `t4` | `committedAt` | Sink confirms the result is durably persisted per contract | Database/transaction/sink writer |
| `t5` | `visibleAt` | Queries/downstream can observe the new result | Visibility probe or downstream verification |

Not every pipeline has all six milestones. Document **which milestones are real and which are inferred**, and when results only become usable after index refreshes, materialized view updates, batch publishing, or checkpoints. If an API write succeeds but data takes another 20 seconds to appear in reports, `committedAt` and `visibleAt` differ significantly.

All formulas below are meaningful only when both milestones lie on the same causal path and timestamps are sufficiently reliable:

```text
Source-to-visible latency  = t5 - t0
Publish delay              = t1 - t0
Delivery / ingest delay    = t2 - t1
Internal processing delay  = t3 - t2
Commit delay               = t4 - t3
Visibility delay           = t5 - t4
```

Intervals can overlap in asynchronous pipelines or when one output derives from multiple inputs. In those cases, do not sum individual worker durations and call it end-to-end latency; measure the start and end milestones of the business unit under observation directly.

### Measurement Reconciliation Example

Suppose an order event has the following UTC milestones:

| Milestone | Timestamp | Difference from previous |
| --- | --- | ---: |
| Occurred `t0` | 10:00:00.000 | — |
| Published `t1` | 10:00:00.090 | 90 ms |
| Ingested `t2` | 10:00:00.160 | 70 ms |
| Processed `t3` | 10:00:00.260 | 100 ms |
| Sink commit `t4` | 10:00:00.340 | 80 ms |
| Visible `t5` | 10:00:00.420 | 80 ms |

Source-to-visible is **420 ms**. Measuring only `t3 - t2` leads developers to report **100 ms**, missing 320 ms in publishing, delivery, commit, and visibility. For a sequential pipeline, consecutive intervals of **that exact event** sum to 420 ms; never apply the same summation to per-stage p95/p99 across different events.

## 3. When Did the Event Occur? Agree on the Source Contract

Source-to-visible latency depends heavily on the accuracy of `t0`. Different sources define "occurrence" differently:

| Source type | `t0` can be | Things to watch out for |
| --- | --- | --- |
| Transactional API | When the business action is confirmed or transaction commits | Do not use UI form open time or worker request receipt time if it misrepresents business time |
| Database CDC | Source transaction commit time or agreed change point | CDC event timestamp, connector read timestamp, and broker timestamp differ |
| Device/IoT | When the sensor measures the value | Device clocks can drift, lose connectivity, or flush buffered old data |
| Kafka/event bus | When the producer creates the event per contract | Broker timestamp may be create time or log append time depending on config |
| File/batch | Business time of each row, or file completion if only file-level is known | Batch run time is typically much later than when data actually appeared |
| Backfill | When the historical event actually happened | Data age can be days old, even if the replay job takes only seconds |

Keep at least **business event time**, **source capture/publish time**, and **pipeline ingest time** separate. An `eventTime` field is not a universal clock: a backfill running today can contain transactions from last year; a source storing only a business date cannot yield millisecond-precision timestamps.

Recommend clear field names, store UTC as `Instant` for absolute timestamps, and document the business timezone when grouping by day. Never take two timezone-less `LocalDateTime` values from different machines and subtract them. If only an event date or minute-resolution timestamp exists, state the uncertainty when reporting latency.

## 4. Three Easily Confused Quantities: Latency, Data Age, and Freshness

**Event latency** answers: how long did a specific event take from occurrence until its corresponding result became available?

**Data age** answers: at the time of observation, how old is the data being viewed relative to its original business timestamp?

**Result freshness** answers: up to what source timestamp has the currently served result caught up? Some systems measure this using watermarks, source offsets/commit positions, or the latest timestamp proven fully processed—not necessarily the newest timestamp appearing in a single record.

| Metric | Illustrative formula | Interpretation |
| --- | --- | --- |
| `event_to_visible_seconds` | `visibleAt - occurredAt` | How long it took for the event's result to become available |
| `ingest_to_commit_seconds` | `committedAt - ingestedAt` | Time spent within the measured pipeline portion |
| `data_age_seconds` | `now - occurredAt` of data currently being read | Current data age; increases when reading older data |
| `freshness_lag_seconds` | `now - latest_completely_visible_source_time` | How far results lag behind the source, if coverage milestone is truly trustworthy |
| `source_silence_seconds` | `now - last_source_event_seen_at` | How long the source has emitted no new data |
| `processing_backlog` | Number of items/offsets waiting to be processed | Pending work pressure, does not convert directly into seconds |

**Critical trap:** `max(eventTime)` of observed records **does not guarantee** that all records with smaller `eventTime` have been processed. If a newer record arrives ahead of many older records, taking just the max timestamp and reporting "fresh" can mislead operations. `latest_completely_visible_source_time` requires a coverage contract: e.g., a deterministic watermark, per-partition progress checkpoints/offsets, and evidence of sink commit.

A source with genuinely no new events can also cause `now - last_event_time` to grow indefinitely even while the pipeline is healthy. Distinguish **normally quiet sources**, **abnormally stopped sources**, and **stuck pipelines** using heartbeats, expected emission schedules, broker observation times, and per-source SLAs. No single freshness expression fits every source.

## 5. Clocks: Measuring Duration Locally vs. Timestamps Across Machines

Java has two distinct clock groups:

- `System.nanoTime()` is suited for measuring **elapsed duration** of an execution segment within a single JVM: `long elapsed = System.nanoTime() - start`. Do not interpret nanoseconds as UTC timestamps, and do not subtract values across two processes.
- `Instant.now()` or `Clock.instant()` is suited for attaching **UTC timestamps** to events/logs at service boundaries. When subtracting timestamps across different machines, accuracy depends on clock synchronization and each source's precision.

For example, suppose a producer clock runs 2 seconds ahead of the sink. An event that truly took 200 ms could be measured as **negative 1.8 seconds** if subtracting two wall clocks directly. Never clamp negative durations to 0 and treat them as valid: doing so hides clock synchronization bugs or timestamp contract violations.

Build a detection policy:

1. Monitor host and source clock synchronization status; record skew/offset where infrastructure tooling supports it.
2. Check for occurrence timestamps implausibly later than receipt timestamps, invalid timestamps, or inverted causal order.
3. Tag `INVALID_TIMESTAMP`/`CLOCK_SKEW_SUSPECTED` and retain traces for investigation; separate them from valid latency histograms per convention.
4. Do not use `eventTime` as a substitute for ingest timestamp, nor use ingest timestamp to determine business ordering if reliable versions/sequences exist.
5. Across multiple workers, use trace context to link stages and measure local durations, combined with controlled wall-clock boundary milestones.

In Java, avoid `Duration.between` on two `LocalDateTime` instances in different timezones. For cross-stage event-time measurements, operate with `Instant` and convert to the business timezone only when displaying or grouping by date.

## 6. Correlating Input and Output

When a pipeline produces one output per event, carry `eventId`/`correlationId` through processing to map outputs to inputs. With joins/aggregations, one output can depend on **many** events; define how to represent the source milestone:

- **One-to-one:** result for `eventId=E123`; latency measured from `occurredAt(E123)` until E123's result is visible.
- **One-to-many:** one event yields multiple outputs; choose first output, last output, or each output correlated back to E123.
- **Many-to-one:** aggregated output depends on many events; can measure from **earliest eventTime** (oldest age), **latest eventTime** (window readiness), or from when the window should have closed to result publication. Each answers a different question.
- **Stateful join:** output depends on a left-side record and a right-side snapshot; record versions/validity timestamps of both sources when analyzing result freshness.

For example, a 10:00–10:05 window contains hundreds of events. A revenue result may emit initially at 10:05:10, then be revised at 10:06:00 due to a late-arriving event. Do not claim "final result latency is 10 seconds" if at 10:05:10 the output can still change under policy.

In distributed pipelines, traces/spans connect paths to locate bottlenecks along the **critical path**. Spans can nest or run in parallel; never sum durations of all spans to get end-to-end latency. Records may fan out, rejoin, or be legitimately filtered; correlation and completion points must reflect actual business semantics.

## 7. Java 17 Example: Computing Latency Across Standardized Milestones

The example below models data with event time, publish time, ingest time, sink commit time, and **verified readable** time. Timestamps must be observed milestones from the respective components; the code does not infer visibility merely from issuing a write.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

public class DataFreshnessExample {

    record VisibilityObservation(
            String eventId,
            Instant occurredAt,
            Instant publishedAt,
            Instant ingestedAt,
            Instant committedAt,
            Instant visibleAt) {

        VisibilityObservation {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("Missing eventId");
            }
            Objects.requireNonNull(occurredAt, "occurredAt");
            Objects.requireNonNull(publishedAt, "publishedAt");
            Objects.requireNonNull(ingestedAt, "ingestedAt");
            Objects.requireNonNull(committedAt, "committedAt");
            Objects.requireNonNull(visibleAt, "visibleAt");
        }
    }

    // Data can be delayed, but recorded milestones along the same
    // path must be ordered if clocks are sufficiently accurate.
    static Map<String, Duration> durations(VisibilityObservation o) {
        if (o.publishedAt().isBefore(o.occurredAt())
                || o.ingestedAt().isBefore(o.publishedAt())
                || o.committedAt().isBefore(o.ingestedAt())
                || o.visibleAt().isBefore(o.committedAt())) {
            throw new IllegalArgumentException(
                    "Invalid timestamp order / possible clock skew");
        }

        Map<String, Duration> result = new LinkedHashMap<>();
        result.put("source_to_visible",
                Duration.between(o.occurredAt(), o.visibleAt()));
        result.put("publish_delay",
                Duration.between(o.occurredAt(), o.publishedAt()));
        result.put("delivery_delay",
                Duration.between(o.publishedAt(), o.ingestedAt()));
        result.put("ingest_to_commit",
                Duration.between(o.ingestedAt(), o.committedAt()));
        result.put("commit_to_visible",
                Duration.between(o.committedAt(), o.visibleAt()));
        return Map.copyOf(result);
    }

    public static void main(String[] args) {
        Instant origin = Instant.parse("2026-01-10T10:00:00Z");
        VisibilityObservation sample = new VisibilityObservation(
                "event-42",
                origin,
                origin.plusMillis(90),
                origin.plusMillis(160),
                origin.plusMillis(340),
                origin.plusMillis(420));

        durations(sample).forEach((name, value) ->
                System.out.printf("%s = %d ms%n",
                        name, value.toMillis()));
    }
}
```

Output order may vary because `Map.copyOf` does not guarantee iteration order:

```text
source_to_visible = 420 ms
publish_delay = 90 ms
delivery_delay = 70 ms
ingest_to_commit = 180 ms
commit_to_visible = 80 ms
```

The code uses Java 17 APIs and throws an exception if milestones violate the chosen order. In production, some records are valid **backfills**, or sources have clock skew, so you do not necessarily fail an entire batch: classify inputs, isolate anomalous metrics, count them, and investigate. The check here is an **illustrative contract**, not covering every timing possibility of asynchronous pipelines.

Measure `normalize`, `filter`, `join`, or `aggregate` individually with `System.nanoTime()` around the actual execution (including the Stream API terminal operation). Those timings pinpoint **internal** pipeline bottlenecks, whereas `source_to_visible` evaluates timeliness for consumers.

## 8. Capturing the True Moment "Results Are Available"

A write call succeeding does not mean results are servable yet. Several common cases:

| Sink | Commit/ack milestone | What to verify if SLA says "readable" |
| --- | --- | --- |
| Transactional database | Transaction commit succeeds | Query with proper isolation/replica; replication lag may remain |
| Search index | API accepts update operation | Index refresh completes and searches actually see the document/version |
| Object storage/file | Upload/rename/manifest completes per protocol | Consumers see a valid, complete object/manifest |
| Output broker topic | Producer receives ack per configured setting | Downstream consumer has read and applied the record if SLA includes downstream |
| Materialized view | Job wrote state or checkpoint | View/endpoint publishes snapshot matching the target version or watermark |
| Batch report | Report file created | Manifest/catalog/pointer published and readers select the new version |

Choose an **observable completion point**. If a system has multiple replicas, "readable on any replica" differs from "readable on the leader." If you only measure up to commit because visibility cannot be probed, name it `source_to_commit` and document the limitation; do not label it `source_to_visible` when visibility was not actually measured.

You do not have to poll every single record until it appears: polling overhead can slow the system down. Use sampling, synthetic canaries with non-sensitive data, change notifications, or downstream acks. When visibility is polled every 500 ms, observation resolution is bounded by that cycle; document the margin of error and limits.

## 9. Batch: Freshness Must Include Schedule Wait Time

In batch, milestones can be recorded at **file/job level** and **record level**, though the two measurements differ:

```text
Data occurs -> accumulates at source -> waits for batch schedule
            -> read/transform/join/aggregate
            -> write output -> publish report
```

For example, a transaction file contains records from 09:00, the batch is scheduled for 10:00, starts at 10:03, finishes committing at 10:05, and the report becomes readable at 10:06. Job duration is about 3 minutes, yet the 09:00 record has a source-to-visible latency of **66 minutes**. That is why monitoring only job runtime can conceal missed data freshness.

Recommended metrics:

- `scheduled_to_start_seconds`: how long the job waited in the scheduler.
- `source_to_batch_start_seconds` or distribution of input record ages: how long data waited before the job started.
- `batch_job_duration_seconds`: execution time, along with record count, bytes, and schema.
- `batch_publish_delay_seconds`: time from job completion until snapshot/report becomes visible.
- `oldest_input_age_at_publish_seconds` and data coverage milestone: up to what timestamp the published result covers data.

If only file timestamps are available without per-record event times, report latency at **file/job granularity**; do not fabricate record-level precision. For incremental batches, store source offset/watermark progress and last successful run time to detect jobs that complete without actually ingesting new data.

## 10. Streaming: Queues, Watermarks, Late Events, and Checkpoints

Streaming runs continuously, so latency depends on both arrival rate and sustainable processing capacity:

- **Ingest lag:** messages present in the broker not yet read by the consumer; measure by offset/time where supported.
- **Queue wait/backpressure:** data received but not yet processed by workers; rises when downstream stages bottleneck.
- **State/window wait:** aggregations must wait for a watermark or business condition before finalizing results.
- **Checkpoint/commit:** snapshotting state and committing output can introduce periodic latency spikes.
- **Late data:** events arriving past the watermark threshold may be dropped, routed to side output, or trigger result corrections depending on policy.

**Event time** and **processing time** differ. An event from 10:03 arriving at 10:07 may still belong to the 10:00–10:05 window; if policy permits late updates, window output can change after 10:05. Specify:

1. `first_result_latency`: duration from the chosen baseline to first output emission.
2. `final_result_latency`: duration until the window closes and the final result is available.
3. `lateness_seconds`: how late an event arrived relative to event time/watermark as defined.
4. `late_dropped_total`, `late_updated_total`, and side-output/quarantine counts.
5. `watermark_progress` and per-partition lag; watermarks alone do not prove the sink committed output.

For aggregated outputs, do not mechanically apply a **single event's** timestamp to an entire window. Pick a milestone such as window end, the watermark up to which the source is complete, or the latest contributing event time covered, and document the policy.

A pipeline can achieve 5 ms processing latency yet 60-second final-window latency because it intentionally waits for allowed lateness. That can be **correct by design**; SLOs must align with the required milestones and semantics.

## 11. Distributed Processing and Multi-Source Data

When joining data across multiple sources, result latency is often governed by the slowest branch or final synchronization step:

```mermaid
flowchart LR
    A["Order stream"] --> J["Join by key/time"]
    B["Customer state"] --> J
    J --> T["Transform"]
    T --> G["Aggregate / materialize"]
    G --> V["Result visible"]
```

If an `Order` arrives at 10:00:01 while the needed `Customer` state arrives at 10:00:20, the complete join result cannot form until the second source is ready. The system should expose **per-input progress metrics**, join/buffer wait times, state size, and timeout/missing-key counts.

In distributed processing, analyze by partition, worker, and node. A hot partition or slow branch can stretch end-to-end latency while cluster-wide averages still look good. Tracing linked with data lineage shows which records traversed which stages; however, do not use `eventId` or `customerId` as Prometheus labels because cardinality explodes.

When fan-in builds an output from multiple inputs, you can publish all of:

- `source_coverage_time`: source timestamp up to which the output is guaranteed **completely** covered.
- `oldest_contributing_event_time`: age of the oldest participating input.
- `newest_contributing_event_time`: newest participating input.
- `materialization_time`: when the result was committed/made visible.

These quantities complement one another. Looking only at the newest timestamp present in the output can falsely suggest results are caught up even while another partition remains unprocessed.

## 12. Metric, Log, and Trace Model for Operations

Good observability must answer three questions: how late is the data, where is it delayed, and is that delay corrupting or losing data?

### Suggested Metrics

| Illustrative metric name | Type | Meaning |
| --- | --- | --- |
| `data_event_to_visible_seconds` | Histogram | Latency distribution for events with confirmed visible results |
| `data_event_to_commit_seconds` | Histogram | Latency from event time to sink commit |
| `data_ingest_to_commit_seconds` | Histogram | Pipeline time from ingest to commit |
| `data_queue_wait_seconds` | Histogram | In-pipeline queue wait time |
| `data_latest_covered_source_timestamp_seconds` | Gauge | Source timestamp fully covered per contract |
| `data_latest_visible_result_timestamp_seconds` | Gauge | Most recent wall-clock time a successful result became visible |
| `data_source_last_seen_timestamp_seconds` | Gauge | Most recent time source activity/heartbeat was observed |
| `data_input_events_total` | Counter | Input count by type and outcome |
| `data_output_committed_total` | Counter | Successfully committed output count |
| `data_late_or_invalid_timestamp_total` | Counter | Late/invalid/clock-skew counts across bounded categories |
| `data_retries_total` / `data_sink_failures_total` | Counter | Retries and sink errors |
| `data_partition_backlog` | Gauge | Backlog per partition or controlled partition group |

These are **illustrative** names and contracts, independent of any specific library. Use consistent units; in Prometheus-style metric systems, latency is typically measured in **seconds** and absolute timestamps in Unix seconds.

Histograms require low-cardinality labels such as `pipeline`, `stage`, `source_type`, `outcome`, `environment`. Do not use `eventId`, `orderId`, absolute timestamps, email addresses, or raw URLs as labels. Place correlation IDs in logs/traces and apply appropriate sampling, sensitive-data masking, and retention policies.

### Structured Logs and Traces

Processing logs should carry useful fields such as `traceId`, `pipeline`, `stage`, `sourcePartition`, `sourceOffset`, `schemaVersion`, `eventTime`, `ingestedAt`, `resultVersion`, `outcome`, `reason`, and duration. Do not log payloads containing personal information or secrets just to measure latency.

Spans/traces reveal stage, network, queue wait, retry, read/write, commit, and fan-in times. During incidents, traces of a few slow events uncover the critical path; aggregated metrics show system-wide impact.

**Watch overhead:** logging dozens of lines per record can turn observability itself into a bottleneck. Use aggregated metrics for the steady path, sampling for traces, conditional error logging, and elevate verbosity only during active investigation.

## 13. Evaluating Percentiles and SLOs Without Hiding Lost Data

Suppose the business objective is: **at least 99% of eligible events must have visible results within 60 seconds of occurrence**, evaluated over 15-minute windows. This is an **illustrative hypothetical SLO**, not a mandatory threshold for every pipeline.

Clearly define the eligible event set: data with valid timestamps, of a stream type and status expected to produce output, excluding exempted backfill streams if the SLO separates backfills. For legitimately filtered inputs, define "completed" explicitly per outcome.

```text
Eligible events  = number of in-scope SLO events in the window
On-time events   = number of eligible events with actually visible output <= 60s
                   from occurredAt

SLI on-time = On-time events / Eligible events
SLO met if SLI on-time >= 0.99
```

**The denominator is central:** do not take only succeeded outputs and compute fast percentiles. If 10,000 events arrive yet only 9,000 outputs succeed, `p99` over those 9,000 outputs may look great while the system is dropping 1,000 events. Track **pending**, errored, timed-out, rejected, DLQ, duplicate, and contractually filtered records.

A `source_to_visible` histogram recording only events **that already produced output** is necessary but insufficient for computing an SLI across all waiting events. Once the 60-second deadline passes, eligible events still lacking output must count as **missed** in the deadline evaluation, unless the SLO contract explicitly and justifiably excludes them. Evaluation windows must also account for metric ingestion/reporting delay to avoid premature conclusions.

Track p50, p95, p99, max, and count within the measurement window. Never average per-worker p99 values and report them as cluster-wide p99; merge compatible histograms or compute over events sharing the same contract. Multi-day backfill data can skew source-to-visible percentiles hugely; use a low-cardinality stream-type label to analyze separately without silently deleting those events from reports.

## 14. Smart Alerting: Combining Latency, Freshness, and Progress

An operational alert based solely on p99 has two blind spots: if no events complete, the histogram may emit no samples; and a silent source can make the system "look healthy" even though no new data is arriving.

Combine signal groups:

| Signal | Condition to watch | Cross-check |
| --- | --- | --- |
| p95/p99 source-to-visible | Exceeds threshold for consecutive windows | Count, errors, partial outputs, event profile, backfills |
| Freshness lag by coverage milestone | Steadily increasing while source still has data | Per-partition watermark/offset, checkpoints, sink visibility |
| Source silence | No data or heartbeat seen on schedule | Is the source actually expected to emit at this time? |
| Backlog/consumer lag | Growing when input rate exceeds completed rate | Workers, partition skew, throttling, retries |
| Sink/index visibility delay | Commit succeeds yet downstream cannot read it | Replication, refresh, caches, read-after-write versions |
| Invalid timestamps | Negative durations or implausible future event times | Clock skew, timezone, producer schema |
| Data quality & completion | Inputs do not reconcile with outputs/rejects; DLQ grows | Dedup/filter counts, join cardinality, parser errors |
| Checkpoint & state | Slow/failing checkpoints, slow state restore | Window latency, rebalances, GC, disk/network |

Example **illustrative PromQL expression for classic histograms**, assuming the exporter creates `_bucket` series per convention:

```promql
histogram_quantile(
  0.99,
  sum by (le, pipeline) (
    rate(data_event_to_visible_seconds_bucket[5m])
  )
)
```

This expression estimates p99 **over events whose outputs were observed** within 5 minutes. It does not count lost/pending events. For other histogram types, queries differ and must follow the metric system's documentation.

An illustrative freshness metric when `data_latest_covered_source_timestamp_seconds` truly represents the timestamp up to which the **source is completely covered**:

```promql
time() - data_latest_covered_source_timestamp_seconds
```

This value is the distance from current time, affected by clock skew and source characteristics. For non-continuous sources, it can grow while everything is normal; pair it with `last_seen`/heartbeats, emission schedules, and source progress. When results span multiple partitions, do not use `max` of one fast partition to mask a stalled partition; require "all required partitions have advanced to milestone X."

Practical alert thresholds should come from agreed SLOs, breach duration, sample counts, and impact severity. **Burn rate** alerts work well on error budgets if the on-time SLI has a trustworthy denominator; tie alerts to dashboards and incident runbooks rather than firing disconnected pages for the same bottleneck.

## 15. Testing Observability and Data Correctness

Instrumentation can also have bugs. Build test suites with controlled timestamps and expected outputs, using injectable clocks in Java unit tests combined with integration tests across brokers/databases/sinks.

| Case | Input/scenario | Expectation |
| --- | --- | --- |
| E01 – normal path | `occurredAt`, `ingestedAt`, `committedAt`, `visibleAt` cleanly ordered | Accurate durations and histogram count increments |
| E02 – fast producer clock | `occurredAt > ingestedAt` beyond tolerance | Invalid timestamp/clock skew signal emitted; negative values excluded from valid histogram |
| E03 – backfill | Event time is days in the past | Classified as backfill, full reconciliation kept; not mixed into realtime SLO |
| E04 – slow sink commit | Fast Java processing, slow DB commit | `ingest_to_commit` rises; trace shows commit delay |
| E05 – slow index refresh | Sink ACKs yet queries do not see output | `commit_to_visible` rises; output not prematurely reported available |
| E06 – silent source | No records or heartbeats received despite schedule | Source silence alert; does not rely on empty latency histogram |
| E07 – duplicate/replay | Same `eventId` resent after restart | No duplicate side effects; eligible count/metrics classified per contract |
| E08 – late event | Event arrives past watermark/window | Late counter and final output match policy, correct finalization milestone |
| E09 – missing join data | Left input waits for right source | Wait time and missing-key policy observable |
| E10 – checkpoint/worker restart | Worker dies after sink commit before offset commit | Outputs, progress, and dedup stay consistent; meaningful recovery metrics |
| E11 – multi-partition | One partition stalls while others advance | Freshness coverage reflects slow partition; does not report caught up |
| E12 – legitimately filtered | Record produces no output per filter rule | Counted under filtered/completed per contract, not as missing output |

**Data verification:** in batch/stream, read counts differ from output counts whenever filters, joins, or aggregations change cardinality. Enforce per-stage invariants: accepted/rejected/duplicate counts; group counts; value totals; key sets; processed versions; offsets/checkpoints; golden outputs by event time. Measuring latency must never replace data correctness testing.

Test under elevated load and downstream failures: are latency metrics still recorded during timeouts or heavy retries? If the sink goes down, do no-progress and past-deadline-pending alerts fire? After recovery, are late events included in reports with the proper outcome?

## 16. Investigation Workflow When Freshness Breaches Threshold

Suppose a dashboard reports updates delayed by over 15 minutes. An operational procedure can proceed in order:

1. **Confirm the incident:** verify last truly visible data timestamp, covered source milestone, clocks/timezones, source type, and SLO. Determine whether this is missing events, stopped source, backfill, or slow pipeline.
2. **Check the source:** are new records or heartbeats arriving; are producers/CDC/file deliveries failing; are publish rates and timestamps valid?
3. **Check backlog:** consumer lag, queue depth, wait times, input rate vs. completed rate; inspect individual partitions or hot keys rather than cluster averages alone.
4. **Find stage bottlenecks:** read/normalize/filter/join/group/aggregate, state store, network, JDBC connections, GC, and CPU; trace slow samples to pinpoint the critical path.
5. **Check sink and visibility:** are sink writes/commits succeeding; have replicas/search indexes/materialized views published the new version; are there pending retries or DLQ spikes?
6. **Verify correctness:** ensure no dropped events, no duplicate side effects, no wrong versions/windows; inspect checkpoints and replay readiness if catch-up is needed.
7. **Controlled recovery:** relieve overload/backpressure per runbook, fix source or downstream, let backlog drain, and confirm **source coverage, visible output, and SLO** have returned to target.
8. **Preserve evidence:** incident timeline, affected data scope, traces/metrics, reconciliation results, and root cause to tune alerts/runbooks.

Diagnostic guide table:

| Symptom | Hypothesis to check | Useful evidence |
| --- | --- | --- |
| Source silence grows, consumer lag low | Source not emitting, broken connector, or expected quiet period | Producer/CDC heartbeat, scheduler, file arrival |
| Consumer lag grows, CPU high | Insufficient capacity or hot partition | Ingress/completion rate, partition skew, CPU/throttling |
| Small service time, large E2E | Queue wait, schedule delay, or slow visibility | Per-milestone timeline, queue depth, output publish |
| Sink commit succeeds, output unreadable | Replica/index refresh, cache, catalog publish | Read-after-write probe, replica lag, manifest version |
| p99 drops while output count drops | Errors/timeouts/rejections omitted from samples | Eligible input, completed, DLQ, retries, and data quality |
| Watermark stuck while new events keep reading | Idle partition, event-time skew, or checkpoint issue | Per-partition watermark progress, late counts, state/restore |
| Negative latency or multi-day anomaly | Clock skew, timezone, backfill, timestamp format | Producer/host clock status, schema, eventTime contract |

Do not default to "add more workers" as the first response. If the bottleneck is at the sink or late source delivery, adding workers can make matters worse. Base changes on what actually dominates latency and re-measure both performance and business results.

## 17. Practice Exercise: From Timeline to Operational Decisions

A pipeline receives payment events, normalizes them, joins customer info, and aggregates revenue. After an event occurs at **11:00:00.000 UTC**, the system records:

```text
occurredAt    = 11:00:00.000
publishedAt   = 11:00:00.100
ingestedAt    = 11:00:02.100
processedAt   = 11:00:02.180
committedAt   = 11:00:02.400
visibleAt     = 11:00:03.400
```

Practice tasks:

1. Compute source-to-visible, publish delay, delivery delay, ingest-to-commit, and commit-to-visible in milliseconds.
2. If the SLO requires 99% of results visible within 2 seconds, does this record meet it? Why is looking only at processing service time insufficient?
3. Results are written to the database at 11:00:02.400, yet the search index updates slowly. Which metric separates sink commit issues from visibility issues?
4. If the source suddenly stops emitting records for 30 minutes and the histogram is empty, which metric/alert detects the incident?
5. If the pipeline processes yesterday's events due to a backfill, should those be mixed directly into the realtime event-time SLO? Which numbers must still be preserved?
6. If the output is a 5-minute window aggregation, which boundary should be used when publishing **final** result latency, and how do you prove all required partitions were covered?

**Reference check:** source-to-visible = **3,400 ms**; publish delay = **100 ms**; delivery delay = **2,000 ms**; ingest-to-commit = **300 ms**; commit-to-visible = **1,000 ms**. This record misses the 2-second deadline, even though processing `processedAt - ingestedAt` was only **80 ms**. Investigate delivery/broker lag and index refresh. Since 99% within 2 seconds is an **event-set** target, one violating event does not automatically fail the entire SLO window; compute the proper denominator, pending cases, and on-time event count.

Silent sources require heartbeats/emission schedules to distinguish normal from abnormal behavior. Backfills must be classified with full latency and count tracking, under a separate SLO if permitted by the business. For windows, final results must be tied to watermark/allowed-lateness policies and evidence that the sink published the final result covering all required inputs.

## 18. Operational Measurement Readiness Checklist

Before marking dashboards and alerts ready, verify:

1. **Milestones defined:** occurred/published/ingested/processed/committed/visible and the owner of each timestamp.
2. **Data contracts established:** for event time, source capture time, timezones, backfill records, and timestamp precision.
3. **True end-to-end measurement:** against usable output; do not infer availability from a successful send/write API call when index/replica lag exists.
4. **Quantities separated:** event latency, ingest-to-commit, data age, source silence, watermark/coverage, and backlog.
5. **Clock skew handled:** plus anomalous timestamps; negative durations are never silently coerced to 0.
6. **Count/outcome metrics present:** for success, filter, dedup, retry, timeout, rejection, DLQ, and pending.
7. **Clear SLO denominator:** along with mechanisms to detect events past deadline without output.
8. **Partition/source-level progress tracked:** so one fast branch cannot mask a stuck source.
9. **Alerts configured:** for silent sources, checkpoints, sink visibility, data quality, and tail latency.
10. **Failures and recovery tested:** documenting incident timeline, correctness checks, and confirming data caught up.

## 19. Takeaways

**Measuring data latency from event creation to results** means measuring the business journey from a **contractually clear event time** to **actually usable output**, not merely timing `map`, `filter`, `join`, or `collect`. In **DATA_PROCESSING**, link source timestamps, ingest progress, stages, checkpoints, and sinks; distinguish per-event latency from source-wide freshness/coverage; and monitor pending data, errors, silent sources, and distribution tails. Good observability not only reports "how late," it also helps prove that data is complete, accurate, and recoverable when pipelines are under load or encounter failures.
