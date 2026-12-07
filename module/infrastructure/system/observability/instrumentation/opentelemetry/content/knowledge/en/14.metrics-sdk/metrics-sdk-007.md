# Cumulative and Delta Temporality

## Learning Objectives

After this lesson, learners can:

- Explain temporality and the role of start timestamp and end timestamp in metric data points.
- Distinguish cumulative temporality from delta temporality using Counter, UpDownCounter, and Histogram data.
- Understand why Gauge does not use temporality accumulation like Sum or Histogram.
- Convert delta to cumulative or cumulative to delta and recognize state retention requirements.
- Configure temporality preference in the OpenTelemetry Java SDK/OTLP exporter.
- Evaluate Collector and backend compatibility, and handle resets, gaps, duplicates, and out-of-order data.
- Test metric streams to avoid undercounting or double-counting when changing temporality.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, which guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context. In the Metrics SDK, instruments define measurement types such as Counter, UpDownCounter, or Histogram; aggregation defines how measurements are combined; temporality defines whether each data point represents accumulated data since the start of the series or only what occurred within a single time interval.

The two common representations are **cumulative** and **delta**. The same Counter can be represented either way without changing the business semantics of the instrument. However, the backend must understand the temporality to calculate totals, rates, and charts accurately. Confusing delta for cumulative or vice versa can cause double-counting, unexpected drops, or incorrect rates.

## 1. What is Temporality?

Temporality describes the time span a metric data point represents. For Sum or Histogram aggregations, a data point typically has:

- **Start timestamp:** start time of the data interval or cumulative series.
- **Time/End timestamp:** end time of the reported data interval.
- **Value/Aggregation:** aggregated value over that span.

Temporality answers the question: "Is this value the total since the series began, or only the increment since the previous report?"

### 1.1. Metric stream identity

To interpret a metric series, looking only at the metric name is insufficient. A stream is identified by attributes such as:

- Resource attributes, e.g., `service.name`, `service.instance.id`, and deployment environment.
- Instrumentation scope (name/version of the instrumentation library).
- Metric name, description, unit, and instrument/aggregation type.
- Attribute set of the data point.

Two data points should only be compared or summed when they belong to the same metric stream according to the appropriate identifying attributes. For example, `app.orders.created` with `region=west` is a different stream from the same metric with `region=east`. Do not mix data from two service instances or two attribute sets when computing deltas.

### 1.2. Temporality is not collection interval

Collection interval is how frequently the SDK reads or exports metrics, such as 10 seconds. Temporality is how data is interpreted across collections. Two readers with the same interval can still export one as cumulative and the other as delta.

Temporality is also not sampling. Sampling decides whether to record a trace; temporality describes the time window of a metric data point.

## 2. Cumulative Temporality

With cumulative temporality, each data point represents the aggregation from the series' start timestamp up to the current end timestamp. The start timestamp typically stays stable over the lifetime of the series until a reset occurs or a new series starts. It indicates the earliest time measurements for the stream could begin being recorded; it is often close to when the process or SDK initialized the stream, though one should not assume it always equals process start time.

Example Counter counting created orders:

| Timestamp | New orders in interval | Cumulative value |
|---|---:|---:|
| 10:00:10 | 100 | 100 |
| 10:00:20 | 20 | 120 |
| 10:00:30 | 25 | 145 |

Cumulative data points are 100, 120, and 145. Each point includes all orders since the series started, not just orders in the last 10 seconds.

### 2.1. Advantages

- Each data point carries the running total since the series began, convenient for backends storing and querying cumulative values.
- If an intermediate export is lost, the next cumulative point still contains the latest total.
- The backend can detect resets when the start timestamp changes or when a monotonic sum's cumulative value decreases according to reset rules.
- Fits systems and protocols accustomed to cumulative counters.

### 2.2. Limitations

- Every export repeats the accumulated total, even when only a few new events occurred.
- The backend must understand start timestamps and resets to avoid misinterpreting process restarts.
- With many streams and high export frequency, repeated data can increase transmitted byte volume.

### 2.3. Cumulative Counter and UpDownCounter

For a monotonic Counter, the cumulative value never decreases within the same series before a reset. For a non-monotonic UpDownCounter, the cumulative value can increase or decrease because the quantity is allowed to change in both directions.

Example active request count:

| Timestamp | Change in interval | Cumulative value |
|---|---:|---:|
| 10:00:10 | +12 | 12 |
| 10:00:20 | -3 | 9 |
| 10:00:30 | +6 | 15 |

Values 12, 9, and 15 reflect the cumulative state according to UpDownCounter semantics. Dropping from 12 to 9 is not a reset; it is valid behavior for a non-monotonic sum.

## 3. Delta Temporality

With delta temporality, each data point represents only measurements occurring within a non-overlapping interval. Intervals are typically treated as `(start, end]`: exclusive of the start time and inclusive of the end time. For a continuous stream, the start timestamp of the next point matches the end timestamp of the previous point; otherwise, a gap or reset may exist that needs detection. A point's start timestamp is the opening boundary of that interval; its end timestamp is the closing time of the interval.

Using the same Counter example:

| Interval | New orders in interval | Delta value |
|---|---:|---:|
| 10:00:00–10:00:10 | 100 | 100 |
| 10:00:10–10:00:20 | 20 | 20 |
| 10:00:20–10:00:30 | 25 | 25 |

Delta data points are 100, 20, and 25. Each value describes only what occurred in the corresponding interval.

### 3.1. Advantages

- No need to resend historical totals in every data point.
- Each point directly represents the change within an interval.
- Can be convenient for windowed processing pipelines and delta-native backends.
- For Histograms, count/sum/buckets describe observations within the interval, convenient for computing per-window distributions.

### 3.2. Limitations

- If a delta is lost, the backend cannot infer that interval's missing data from the next delta alone.
- The backend or processor must manage intervals, duplicates, and point ordering.
- To display cumulative totals, downstream components must accumulate deltas for the same stream.
- Restarts, stream identity changes, or missing intervals must be handled carefully.

### 3.3. Delta Counter and UpDownCounter

For a monotonic Counter, deltas are normally non-negative because new event counts cannot be negative. For an UpDownCounter, deltas can be positive or negative because they represent the net increase/decrease during the interval.

Example active requests with deltas `+12`, `-3`, `+6`. If the backend sums consecutive deltas, the state becomes 12, 9, and 15 respectively.

## 4. Comparing Cumulative and Delta

| Criterion | Cumulative | Delta |
|---|---|---|
| Meaning of each data point | Total from start timestamp to end timestamp | Change occurring during start–end interval |
| Start timestamp | Remains constant within the same series until reset | Advances for each consecutive interval |
| Monotonic Counter | Normally non-decreasing, except on reset | Normally non-negative |
| UpDownCounter | Can rise/fall with cumulative state | Can be positive/negative with interval change |
| Losing one export | Subsequent point still contains the latest total | Data for the lost interval is missing without recovery |
| Backend state requirements | Needs start time/reset handling and rate calculation | Needs interval alignment and accumulation if totals are needed |
| Best fit | Backends expecting cumulative counters, querying current totals | Delta pipelines, reducing repeated data, or windowed calculations |

There is no universally best temporality for every system. Choose based on exporter, Collector, backend, and resilience to gaps or restarts.

## 5. Examples of Converting Between Cumulative and Delta

### 5.1. Delta to cumulative

When receiving consecutive deltas for the same stream, you can accumulate them to compute cumulative values:

```text
delta:       100, 20, 25
cumulative:  100, 120, 145
```

Pseudocode:

```java
long cumulative = 0;

for (long delta : incomingDeltas) {
    cumulative += delta;
    publishCumulative(cumulative);
}
```

This only illustrates a monotonic stream with no gaps, duplicates, or resets. In real systems, state must be keyed by metric stream identity; never share a single total variable across services or attribute sets.

Converting delta to cumulative is a stateful operation. Deltas for the same stream must arrive at a component able to maintain time-ordered state; if the same stream is processed in parallel across multiple instances, each instance can produce a different cumulative total.

### 5.2. Cumulative to delta

When receiving consecutive cumulative points for the same stream, you can subtract adjacent values to compute deltas:

```text
cumulative: 100, 120, 145
delta:      100,  20,  25
```

Pseudocode:

```java
long delta = currentCumulative - previousCumulative;
previousCumulative = currentCumulative;
publishDelta(delta);
```

This subtraction is valid only when both points belong to the same stream, arrive in order, and have no unhandled reset. If the start timestamp changes, the process restarts, or a monotonic value drops, detect the reset instead of emitting a bogus negative delta for a Counter.

### 5.3. Do not convert by metric name alone

A converter must maintain state keyed with sufficient granularity, typically including Resource, instrumentation scope, metric descriptor, and data point attributes. Merging two instances with the same metric name but different `service.instance.id` or region can produce invalid deltas upon subtraction.

## 6. Start Timestamp, Resets, and Process Restarts

The start timestamp helps distinguish an ongoing cumulative series from a new series after a reset. In a cumulative stream, the start timestamp stays stable over the lifetime of the series. When a process restarts or the SDK starts a new stream, the start timestamp can change.

### 6.1. Monotonic Counter reset

Example:

| Point | Start time | End time | Cumulative value |
|---|---|---|---:|
| A | 10:00:00 | 10:00:10 | 100 |
| B | 10:00:00 | 10:00:20 | 120 |
| C | 10:00:25 | 10:00:30 | 8 |

Point C has a new start time and a value of 8. This indicates a new series after a process restart. Do not compute `8 - 120 = -112` as a regular delta. The backend must handle resets based on start timestamps and instrument semantics.

### 6.2. UpDownCounter reset

UpDownCounter allows values to decrease during normal operation. Therefore, seeing a cumulative value decrease is not sufficient to conclude a reset. Consider start timestamp, stream identity, and non-monotonic semantics.

### 6.3. Resets and Resource identity

Resource attributes such as `service.instance.id` distinguish process instances. When a new instance starts, stream identity may differ; the backend should not merge cumulative values from two instances into one series before applying appropriate aggregation.

## 7. Gaps, Duplicates, and Out-of-Order Data

Delta temporality is especially sensitive to lost or duplicated data points because each point carries only one interval's change.

### 7.1. Gaps

If the delta for 10:00:10–10:00:20 is lost, remaining points do not include changes from that interval. Summing received deltas will undercount data. Monitor export failures, retry queues, dropped data, and missing time intervals.

With cumulative temporality, a later point can still contain the latest total even if an earlier export failed. However, the backend must correctly identify the stream and resets to compute rates or deltas.

A subsequent cumulative point recovers the latest total and allows computing rates over a wider window. It does not recover the exact event distribution inside the lost collection interval.

### 7.2. Duplicates

If a delta is sent twice due to retries and the backend does not deduplicate, values can be double-counted. The system must account for delivery semantics and deduplicate by timestamp/stream identity or backend mechanisms. Never assume every exporter/retry path is exactly-once.

### 7.3. Out-of-order data

If a later interval's delta arrives before an earlier one, the backend must sort or process by timestamps. Summing by arrival order can produce incorrect charts or transient state errors. Cumulative points also require handling out-of-order arrival and resets; do not subtract in arrival order if timestamps show an older point arrived late.

## 8. Histogram and Temporality

Histograms record observation distributions rather than single scalar values. Data points typically contain count, sum, bucket counts, and optionally min/max depending on aggregation.

For a cumulative Histogram, fields reflect all observations since the start timestamp. For a delta Histogram, they reflect observations within the current interval.

Example request duration counts:

| Interval | New count | New duration sum | Meaning |
|---|---:|---:|---|
| 10:00:00–10:00:10 | 100 | 42 s | Delta histogram for the first interval. |
| 10:00:10–10:00:20 | 20 | 9 s | Delta histogram for the next interval. |
| Cumulative through 10:00:20 | 120 | 51 s | Total count and sum since start time. |

Bucket counts accumulate similarly. Do not sum precomputed percentiles from two windows to get an overall percentile; merge histogram buckets or compatible distribution data first, then compute quantiles.

If a Histogram includes `min` and `max`, note further: under delta temporality, min/max describe the current interval; under cumulative temporality, they stabilize over the entire series. You cannot subtract two cumulative min/max values to recover an interval's min/max. When converting a cumulative Histogram to delta, a processor may have to omit those fields or maintain them differently.

## 9. Gauge Does Not Use Cumulative/Delta Temporality Like Sum

Gauge represents an observed value at a point in time, such as heap usage or queue depth. It does not mean "total since process start" or "change during an interval." Therefore, do not apply cumulative/delta semantics like Sum/Histogram to Gauge.

Example queue depth:

| Collection time | Gauge value |
|---|---:|
| 10:00:10 | 12 |
| 10:00:20 | 9 |
| 10:00:30 | 15 |

Values are point-in-time snapshots. Do not sum them to 36, and do not subtract 12 from 9 to call it an UpDownCounter delta. If you need to measure queue changes via events, use an instrument with matching semantics.

## 10. Temporality in the OpenTelemetry Java SDK

In the Java SDK, MetricReader provides aggregation temporality preferences for instrument aggregations that support temporality. Reader/exporter and SDK version determine how preferences are configured and applied.

Illustrative example with `PeriodicMetricReader` and OTLP metric exporter:

```java
import java.time.Duration;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.AggregationTemporalitySelector;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

OtlpGrpcMetricExporter exporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .setAggregationTemporalitySelector(
        AggregationTemporalitySelector.deltaPreferred())
    .build();

PeriodicMetricReader reader = PeriodicMetricReader.builder(exporter)
    .setInterval(Duration.ofSeconds(30))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();
```

This example configures the selector on the OTLP exporter builder; `PeriodicMetricReader` uses that exporter to read and send metrics. `deltaPreferred()` selects delta for Counter, ObservableCounter, and Histogram, while selecting cumulative for UpDownCounter and ObservableUpDownCounter. Gauge keeps last-value semantics and is not converted to Sum. Real configurations must align `opentelemetry-sdk` and OTLP exporter versions. If using a Spring Boot starter or Java agent, reader/exporter configuration may be managed by autoconfigure instead of creating a provider manually.

### 10.1. Configuring via environment variables

With OTLP exporter/autoconfigure where supported, you can use:

```bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
```

`cumulative` requests cumulative temporality for instruments supporting temporality. `delta` selects delta for Counter, ObservableCounter, and Histogram; UpDownCounter and ObservableUpDownCounter remain cumulative. `lowmemory` selects delta for synchronous Counter and Histogram, while keeping asynchronous instruments and UpDownCounter cumulative to reduce the state the SDK must retain in some cases. Gauge continues using last-value semantics. Check the documentation for your Java agent/SDK autoconfigure version before deploying.

Environment variables do not necessarily control a manually constructed `SdkMeterProvider` that does not use autoconfigure. If the application configures the SDK manually, configure the reader/exporter directly and inspect actual temporality in OTLP output.

### 10.2. Temporality by instrument type

The reader can select temporality per instrument type. Counter, UpDownCounter, and Histogram can be represented with their respective Sum/Histogram temporalities. Observable instruments share the same aggregation semantics as their synchronous counterparts. Gauge uses last-value aggregation, not cumulative or delta Sum.

Do not assume every exporter supports every option identically. Treat temporality preference as a contract between SDK reader, exporter, Collector, and backend.

## 11. Collector and Backend Compatibility

The Collector can receive OTLP metrics in cumulative or delta temporality, though processing and conversion capabilities depend on installed components and versions. Some pipelines/backends prefer cumulative; others accept delta and aggregate themselves.

Before choosing temporality, verify:

- The OTLP receiver and exporter in the Collector support the data representation in use.
- Any temporality conversion processor or connector is included in the distribution at the right version.
- The backend understands start/end timestamps, resets, and stream identity.
- Prometheus-compatible exporters/receivers have specific conversion rules or requirements.
- Dashboards and alerts expect cumulative counters, delta sums, or precomputed rates.

If using a processor to convert delta to cumulative or vice versa, verify how it tracks state by stream identity and handles resets, gaps, and duplicates. Do not drop a conversion processor into a pipeline solely by component name without checking its semantics and version limitations.

### 11.1. Cumulative backend

Backends accustomed to cumulative counters can compute rates from differences between consecutive points while handling resets. When exporting cumulative, the latest point still reflects the total since start time.

### 11.2. Delta backend

Backends accepting deltas can sum intervals to compute totals and rates. They must distinguish intervals, avoid double-summing on retries, and handle gaps when a delta is missing.

### 11.3. Do not mix temporality in the same stream

If a deployment switches from cumulative to delta while the backend still treats it as the same stream, data may be misinterpreted. When changing configuration, plan the rollout carefully and verify that the backend recognizes the new stream/temporality boundary.

## 12. Temporality and Rate Calculation

Rate is speed of change over time; it is not synonymous with delta temporality.

For a delta Counter, rate over an interval can be computed as:

```text
rate = delta_value / interval_seconds
```

For example, 20 orders in 10 seconds corresponds to an average of 2 orders/second in that interval.

For a cumulative Counter, rate is typically computed from the difference between two cumulative points divided by the elapsed time between them, after accounting for resets:

```text
rate = (current_total - previous_total) / elapsed_seconds
```

If the start timestamp changes, do not subtract directly across the reset boundary. If gaps or out-of-order points occur, adjust calculations according to timestamps and backend policy.

## 13. Choosing Temporality by System

| Condition | Cumulative may fit when | Delta may fit when |
|---|---|---|
| Backend | Backend expects cumulative counters and reset handling. | Backend supports delta streams and timestamp intervals. |
| Lost export | Later point should still convey current total. | Delivery/replay guarantees exist or gaps are acceptable. |
| Bandwidth | Resending cumulative values is acceptable. | Sending only interval increments is preferred. |
| Downstream processing | Backend computes rates from cumulative points. | Backend accumulates deltas and computes rates per interval. |
| Multiple instances | Resource/instance identity and resets are handled properly. | Stream identity, intervals, and duplicates are strictly managed. |

Do not pick delta solely because payloads appear smaller; account for downstream state and gap/duplicate handling. Conversely, do not pick cumulative if the backend cannot handle resets or compute rates accurately.

## 14. Testing Temporality

Testing must verify values, timestamps, and stream identity.

### 14.1. Testing a cumulative Counter

1. Create a Counter and emit 100, then 20, then 25 events.
2. Collect metrics after each step.
3. Assert cumulative data points are 100, 120, and 145.
4. Assert start timestamp remains constant across the stream lifecycle.
5. Restart the test process or start a new stream and assert the reset is detected.

### 14.2. Testing a delta Counter

1. Use a reader/exporter configured for delta.
2. Emit 100, 20, and 25 events across three intervals.
3. Assert delta data points are 100, 20, and 25 respectively.
4. Assert start/end timestamps represent the corresponding intervals.
5. Simulate losing or duplicating an interval and verify downstream does not silently miscount.

### 14.3. Testing UpDownCounter and Histogram

- UpDownCounter: verify cumulative values can decrease or delta values can be negative.
- Histogram: verify count, sum, and bucket counts are interpreted as cumulative or per-interval.
- Verify resets and stream identity when Resource/attributes change.

### 14.4. Testing Gauge

Verify Gauge emits last value at each collection and is not converted to Sum simply because the reader has a temporality selector. Do not sum snapshots over time to infer a total.

### 14.5. Testing the end-to-end pipeline

Send OTLP from the Java SDK to a test Collector and backend. Inspect temporality across each boundary, confirm processors do not convert unexpectedly, and check that dashboards compute rates/totals properly. Also test rolling out a temporality change to catch mixed-stream issues.

## 15. Common Pitfalls and Fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Counter grows many times too fast | Delta interpreted as cumulative or double-summed. | Check temporality and backend aggregation. |
| Counter drops unexpectedly | Cumulative reset went undetected or stream identities mixed. | Check start timestamp, Resource, and attributes. |
| Total undercounts after an export failure | Delta interval was lost. | Check retry/queue/delivery and gap handling. |
| Negative rate or sudden spike | Out-of-order points, reset, or wrong elapsed time calculation. | Use timestamps, detect resets, and handle late arrivals. |
| Wrong Histogram count/sum | Cumulative and delta histograms summed/subtracted improperly. | Verify temporality, buckets, and aggregation at each layer. |
| Env var changed but output unchanged | SDK created manually or autoconfigure did not read the variable. | Inspect MeterProvider and reader initialization. |
| Collector/backend rejects metric | Temporality or aggregation unsupported by component. | Check component versions and capabilities. |
| Gauge summed across collections | Confused last value with Sum temporality. | Keep Gauge at last-value aggregation. |

## 16. Implementation Workflow

1. **Inventory instruments.** Identify Counter, UpDownCounter, Histogram, and Gauge in use.
2. **Define the backend contract.** Document whether the backend expects cumulative or delta and how it calculates rates/resets.
3. **Select temporality preference.** Configure at MetricReader/OTLP exporter or corresponding autoconfigure.
4. **Keep stream identity stable.** Use proper Resource and attributes; do not merge distinct instances.
5. **Inspect Collector pipeline.** Verify receiver, processors, exporter, and backend do not convert unexpectedly.
6. **Test timestamps and values.** Compare consecutive points, resets, gaps, duplicates, and out-of-order arrivals.
7. **Controlled rollout.** Avoid mixing cumulative and delta in the same stream if the backend cannot isolate them.
8. **Monitor operations.** Watch export failures, queues, gaps, resets, and discrepancies between source and backend totals.

## 17. Common Misconceptions

- **Cumulative and delta are two instrument types.** They are two aggregation temporalities; instrument semantics remain Counter, UpDownCounter, or Histogram.
- **Delta is the current total value.** Delta is only the increment during one interval.
- **Cumulative Counter never decreases.** It can restart after a reset/process restart; inspect start timestamp.
- **UpDownCounter decreasing means a reset.** Values can validly decrease due to non-monotonic semantics.
- **Gauge also has cumulative/delta like Sum.** Gauge uses last-value semantics.
- **If a delta point is lost, it can be recovered from the next point.** The next delta point does not contain the lost portion.
- **Same metric name means same stream.** Resource, scope, and attributes also define the stream.
- **Temporality determines collection interval.** Interval is collection frequency; temporality is the time-window meaning of a data point.
- **Rate equals delta.** Rate is delta divided by interval duration; cumulative backends can also compute rate from differences.

## 18. Self-Assessment Checklist

- [ ] I can explain temporality and start/end timestamps.
- [ ] I can distinguish cumulative from delta using a Counter example.
- [ ] I understand how a monotonic Counter differs from a non-monotonic UpDownCounter.
- [ ] I know Histogram count/sum/buckets can be cumulative or delta.
- [ ] I understand Gauge uses last-value aggregation.
- [ ] I convert delta/cumulative only when state and stream identity are properly maintained.
- [ ] I handle resets, gaps, duplicates, and out-of-order data.
- [ ] I know how to configure temporality preference in the Java SDK/OTLP exporter.
- [ ] I verify that Collector and backend support the chosen temporality.
- [ ] I test values, timestamps, Resource, and attributes end-to-end.

## Conclusion

Cumulative temporality reports totals from the series start timestamp up to the current time; delta temporality reports increments occurring within each interval. Monotonic Counters typically have non-decreasing cumulative values and non-negative deltas; UpDownCounters allow cumulative totals to rise/fall or deltas to be positive/negative; Histograms apply the same principle to count, sum, and bucket counts. Gauges represent last values and must not be interpreted as cumulative/delta Sums. In Java/Spring Boot, temporality is chosen via MetricReader/exporter or autoconfigure and must align with Collector/backend compatibility. Keep stream identities, timestamps, and resets accurate; test gaps, duplicates, out-of-order data, and rollouts to avoid undercounting or double-counting when operating distributed metrics.
