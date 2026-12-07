# Monotonicity, Start Time, and Detecting Reset Series

The OpenTelemetry Metrics SDK does not merely export measured values. For Sum metrics, the data also describes **monotonicity** and **aggregation temporality**. Together, these two properties tell the backend whether a value is an increment-only counter or a quantity that can both rise and fall, and identify when the data series began.

When reading cumulative data, the backend needs the series start time to distinguish a counter continuing to increment from a counter that just reinitialized after a restart or reset. With delta data, each data point represents an isolated measurement interval; resets cannot be detected by comparing values across two consecutive intervals directly.

In Java/Spring Boot applications, understanding these fields helps you choose between Counter and UpDownCounter, configure readers/exporters properly, and avoid incorrect rate calculations when processes restart.

## 1. Sum Metrics and Monotonicity

Sum is a metric data representation expressing the total of measurements. A Sum carries the `is_monotonic` property indicating whether that total is allowed to decrease.

- **Monotonic Sum:** the total only increases or stays constant over time within the same cumulative series. Examples include processed requests or sent bytes.
- **Non-monotonic Sum:** the total can increase or decrease. Examples include active requests, current connections, or running tasks.

Monotonicity is a semantic property of the measurement, not merely the observation that a value happened to rise across a few scrapes.

| Instrument in Java API | Data type | Monotonic? | Example |
| --- | --- | --- | --- |
| Counter | Sum | Yes | Total received requests |
| ObservableCounter | Sum | Yes | Total processed messages reported by an external source |
| UpDownCounter | Sum | No | Number of active tasks |
| ObservableUpDownCounter | Sum | No | Current connection count |

Gauge and Histogram have their own data models. Do not assume every metric carries an `is_monotonic` flag; this property belongs to Sum data points.

## 2. How Counter and UpDownCounter Differ

Counter is used for cumulative quantities that only increase. The API does not provide a decrement operation. Each recording call typically adds a non-negative number.

```java
LongCounter completedRequests = meter
    .counterBuilder("http.server.requests.completed")
    .setDescription("Total number of completed HTTP requests")
    .setUnit("{request}")
    .build();

completedRequests.add(1);
```

UpDownCounter is used for quantities that can both increase and decrease. For example, active request count increases when a request starts and decreases when the request finishes.

```java
LongUpDownCounter activeRequests = meter
    .upDownCounterBuilder("http.server.active_requests")
    .setDescription("Number of HTTP requests currently being processed")
    .setUnit("{request}")
    .build();

activeRequests.add(1);
try {
    handleRequest();
} finally {
    activeRequests.add(-1);
}
```

Do not use Counter for a current value that can decrease. Recording a decrement to a Counter violates instrument semantics and can cause backends to mishandle the data.

## 3. Aggregation Temporality: Cumulative and Delta

Aggregation temporality indicates whether each data point represents accumulated data since the series start or only a single time interval.

| Temporality | Meaning | Example |
| --- | --- | --- |
| Cumulative | Value is the cumulative total from series start time to current time | 100, then 135, then 160 requests |
| Delta | Value is the total occurring within the current measurement interval | 100 requests in interval 1, then 35 in interval 2, then 25 in interval 3 |

For the same Counter, cumulative and delta can represent the same amount of work, while how the data is read differs.

```mermaid
flowchart TD
    A[Instrument records measurements] --> B[SDK aggregation]
    B --> C{Aggregation temporality}
    C -->|Cumulative| D[Total since sequence start]
    C -->|Delta| E[Measurements in current interval]
    D --> F[Export data point with start and end timestamps]
    E --> F
```

Temporality does not alter the monotonic nature of an instrument. A Counter remains monotonic whether the exporter sends cumulative or delta. An UpDownCounter remains non-monotonic.

## 4. How to Read a Cumulative Sum

Suppose a Counter counts completed requests. At the start of the series, the value is 0. The SDK then records cumulative totals:

| Interval | Cumulative value |
| --- | ---: |
| 10:00–10:01 | 100 |
| 10:01–10:02 | 135 |
| 10:02–10:03 | 160 |

Each value is the total from the same start time. Requests occurring in each interval are computed as the difference between consecutive points:

- Interval 2: 135 − 100 = 35 requests.
- Interval 3: 160 − 135 = 25 requests.

To compute rate, the backend divides the difference by the elapsed time between points. If the series resets, the backend must detect the reset before taking the difference.

## 5. How to Read a Delta Sum

With delta temporality, each data point contains only the increment occurring in the corresponding interval:

| Interval | Delta value |
| --- | ---: |
| 10:00–10:01 | 100 |
| 10:01–10:02 | 35 |
| 10:02–10:03 | 25 |

Delta values are not cumulative totals. The value 25 in the third interval being lower than 35 in the second interval does not mean the Counter reset. It simply means fewer requests occurred in the third interval.

For a monotonic Sum with delta temporality, each individual delta is non-negative, while the sequence of deltas can rise or fall between intervals. This is an easy point of confusion when viewing dashboards or inspecting raw data.

Backends can generally sum deltas over a time range to compute totals or rates. You must know the exact time span each data point represents and avoid double-counting overlapping intervals.

## 6. start_time_unix_nano and time_unix_nano

OTLP data points carry two important timestamps:

- `start_time_unix_nano`: start time of the aggregation range or cumulative sequence represented by the data point.
- `time_unix_nano`: end time of the aggregation range—that is, the timestamp when the data point was recorded.

These two timestamps help the backend understand which interval a data point belongs to and where a cumulative series started.

### 6.1 With cumulative temporality

In a continuous cumulative series, `start_time_unix_nano` typically stays constant across points; `time_unix_nano` advances with each collection/export.

Illustrative example:

| Point | Start time | Time | Value |
| --- | --- | --- | ---: |
| 1 | 10:00:00 | 10:01:00 | 100 |
| 2 | 10:00:00 | 10:02:00 | 135 |
| 3 | 10:00:00 | 10:03:00 | 160 |

Start time indicates all three points belong to the same cumulative sequence. Time indicates the end timestamp of each point.

### 6.2 With delta temporality

With delta, each data point represents a non-overlapping interval. Start time advances to the opening boundary of each interval.

| Point | Start time | Time | Delta value |
| --- | --- | --- | ---: |
| 1 | 10:00:00 | 10:01:00 | 100 |
| 2 | 10:01:00 | 10:02:00 | 35 |
| 3 | 10:02:00 | 10:03:00 | 25 |

Because start time advancing per interval is normal for delta, a start time change between delta points cannot be used to conclude a Counter reset.

### 6.3 Start time is not necessarily JVM startup time

Start time describes the start of the aggregation sequence/range according to the metric data model. In some implementations, it may be close to when the process or instrument began collecting; however, you should not assume every metric's start time equals the exact JVM startup time.

When reading data, rely on temporality semantics and timestamps emitted by the SDK/exporter. If start time is 0 or missing, sequence boundary information is incomplete and reset detection capability is limited.

## 7. Detecting Resets in Monotonic Cumulative Sums

For a monotonic cumulative Sum, values within the same sequence must not decrease. When the process or aggregation sequence reinitializes, a new start time helps the backend recognize a new sequence.

Example:

| Point | Start time | Time | Value | Interpretation |
| --- | --- | --- | ---: | --- |
| 1 | 10:00 | 10:01 | 100 | Sequence A |
| 2 | 10:00 | 10:02 | 140 | Sequence A continues |
| 3 | 10:03 | 10:04 | 12 | Sequence B begins after reset |
| 4 | 10:03 | 10:05 | 30 | Sequence B continues |

Point 3 has a smaller value than point 2, and its start time has changed. The backend can treat this as a reset/new sequence instead of computing `12 - 140` as a negative delta.

Common causes:

- JVM or container restart.
- Application recreating the SDK/provider or metric aggregation stream.
- Instrument or underlying counter source reinitialized.
- An intermediate component transforming data and altering start timestamps.

A reset does not necessarily mean an error. Deployment restarts are normal events; backends must handle them cleanly so rates and totals do not turn negative or create false spikes.

## 8. Do Not Conclude a Reset Solely Because Value Decreased

For a cumulative monotonic Sum, if the value decreases while the start time stays unchanged, the data violates the semantics of a continuous monotonic sequence.

Possible causes include:

- Data points arrived out of order.
- Two sources are emitting the same stream identity.
- Exporter or Collector converted temporality incorrectly.
- Start timestamp was lost or held stale incorrectly.
- Backend merged distinct series into one sequence.

Do not automatically treat every value decrease as a reset. Inspect start time, Resource, instrumentation scope, attributes, temporality, and timestamp ordering.

For a non-monotonic Sum like UpDownCounter, cumulative values can validly decrease. For instance, active requests drop from 12 to 8 when four requests complete. This is not a reset.

## 9. Identifying Metric Stream Identity Properly

To compare data points, the backend must confirm they belong to the same metric stream. Never match by metric name alone.

A stream is typically distinguished by factors such as:

- Resource attributes: service, instance, environment.
- Instrumentation scope: name and version of the library producing the metric.
- Metric name, type, unit, and related metadata.
- Attribute set of the data point.

For example, two pods emitting `http.server.requests` with different `service.instance.id` values are two separate streams. Do not subtract pod B's value from pod A's value to infer a reset.

If Resource identity changes or attributes are unstable, the backend may create a new stream. That is a series identity change rather than a reset of the same counter.

## 10. Calculating Rate from a Cumulative Counter

For a cumulative monotonic Counter, rate can be calculated from the difference between two consecutive points when they belong to the same sequence:

[
rate = \frac{value_{current} - value_{previous}}{time_{current} - time_{previous}}
]

Before subtracting, verify:

1. Do the two points share the same metric stream identity?
2. Is the temporality cumulative?
3. Is the start time the same?
4. Are timestamps in proper order?
5. Is the metric monotonic?

If the start time changed, begin a new sequence. Do not subtract pre-reset values from post-reset values as if they belonged to the same counter.

If using delta temporality, the value is already the amount generated in the interval. Rate is calculated by dividing the delta by the interval length; do not take differences between consecutive deltas.

## 11. Abbreviated OTLP Data Example

A cumulative Sum data point can be represented in abbreviated form as:

```yaml
metric:
  name: http.server.requests.completed
  unit: "{request}"
  sum:
    aggregationTemporality: CUMULATIVE
    isMonotonic: true
    dataPoints:
      - startTimeUnixNano: "1764564000000000000"
        timeUnixNano: "1764564060000000000"
        asInt: "100"
      - startTimeUnixNano: "1764564000000000000"
        timeUnixNano: "1764564120000000000"
        asInt: "140"
      - startTimeUnixNano: "1764564180000000000"
        timeUnixNano: "1764564240000000000"
        asInt: "12"
```

This illustrative example shows three points: the first two belong to a sequence starting at 10:00, and the third belongs to a new sequence starting at 10:03. Timestamps are example Unix nanoseconds; in OTLP JSON, 64-bit integers are typically encoded as strings.

The `aggregationTemporality` and `isMonotonic` fields together determine how the Sum is interpreted. Never read `asInt` in isolation while ignoring this metadata.

## 12. Configuring Temporality in the Java SDK/Exporter

MetricReader and exporter collaborate to decide how aggregations are exported. An exporter can support cumulative, delta, or select temporality per instrument and configuration.

When using the OTLP exporter, you can configure temporality preference via environment variable if supported by the exporter version:

```bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=CUMULATIVE
```

Or:

```bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=DELTA
```

Verify exact variable names and supported values against the OpenTelemetry Java exporter version in use. Do not assume all exporters support identical options.

### 12.1 When to use cumulative

Cumulative fits when backends or scraping systems expect accumulated values. The backend computes rates by comparing consecutive points and handles resets using start time.

Keep stream identity stable and ensure timestamps are exported accurately. When the application restarts, the backend must recognize the new start time.

### 12.2 When to use delta

Delta fits pipelines that process independent intervals or aggregate over windows. The Collector/backend must support delta temporality and must not treat delta points as cumulative totals.

If an exporter sends delta while the backend assumes cumulative, totals and rates will be wrong. Conversely, summing cumulative points as if they were deltas will inflate numbers excessively.

## 13. Java SDK: Choosing Instruments with the Right Semantics

Example of Counter and UpDownCounter:

```java
LongCounter processed = meter
    .counterBuilder("orders.processed")
    .setDescription("Total number of processed orders")
    .setUnit("{order}")
    .build();

LongUpDownCounter active = meter
    .upDownCounterBuilder("orders.active")
    .setDescription("Number of orders currently being processed")
    .setUnit("{order}")
    .build();

processed.add(1);

active.add(1);
try {
    processOrder();
} finally {
    active.add(-1);
}
```

Counter creates a monotonic Sum. UpDownCounter creates a non-monotonic Sum. Choosing the right instrument lets the SDK emit accurate metadata so the backend does not have to guess from value trends.

With ObservableCounter and ObservableUpDownCounter, callbacks read values from an external state source. Ensure the source's semantics match the instrument type: monotonically increasing cumulative total versus a quantity that can increase and decrease.

## 14. Multiple MetricReaders and Multiple Temporalities

An application may need to export metrics to multiple destinations or use different readers. Each reader/exporter can have its own temporality requirements depending on its implementation.

When running multiple pipelines, verify:

- Which reader collects which metrics.
- Which exporter receives the data.
- Which temporality is chosen for each instrument.
- Whether the pipelines emit the same metric stream with consistent semantics.
- Whether the backend supports that temporality.

Avoid converting a metric across multiple layers without clearly tracking cumulative/delta state. If the Collector performs temporality conversion, inspect the processor and its state retention to avoid data loss or duplication.

## 15. Common Pitfalls in Reset Detection

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Negative counter rate after restart | Backend subtracted across two cumulative sequences | Check start time and reset handling |
| Delta counter drops between two intervals | Reading delta as cumulative | Divide each delta by interval; do not subtract between deltas |
| UpDownCounter treated as reset when decreasing | Confused non-monotonic Sum with Counter | Verify instrument semantics and `isMonotonic` |
| Same metric name jumps erratically | Merged multiple Resources/instances into one stream | Check Resource and attribute set |
| Reset goes undetected | Start time is 0, missing, or stale | Inspect SDK/exporter and timestamps |
| Backend double-counts data | Cumulative summed as delta | Configure temporality matching backend |
| Data lost during delta/cumulative conversion | Collector conversion lacks state or pipeline incompatible | Inspect processor and state management |
| Cumulative value drops while start time stays same | Out-of-order point or mixed stream identity | Check timestamps, routing, and series identity |

## 16. Implementation Checklist

- [ ] Choose Counter for increment-only totals and UpDownCounter for quantities that rise and fall.
- [ ] Understand `isMonotonic` applies only to Sum data.
- [ ] Verify whether the reader/exporter emits cumulative or delta.
- [ ] Inspect both `startTimeUnixNano` and `timeUnixNano`.
- [ ] For cumulative, use start time to identify new sequences/resets.
- [ ] For delta, treat each point as a distinct interval; do not compare delta values to infer resets.
- [ ] Do not conclude a reset solely because a value decreased.
- [ ] Distinguish resets from Resource or attribute set changes.
- [ ] Verify timestamps, arrival order, and stream identity.
- [ ] Ensure Collector/backend supports the chosen temporality.
- [ ] Test rates after restarts and under dropped data points.
- [ ] Verify against real trace/service instances before modifying dashboards.

Monotonicity indicates whether a Sum is allowed to decrease; temporality indicates whether values are cumulative totals or per-interval increments; start time indicates where the aggregation sequence or interval began. Reading all three alongside Resource and attribute identity allows backends to detect resets accurately, compute rates properly, and avoid confusing a Counter restart with a valid UpDownCounter decrease.
