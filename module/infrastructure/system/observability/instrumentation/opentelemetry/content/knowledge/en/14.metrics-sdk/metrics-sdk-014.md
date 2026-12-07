# Verifying Metric Data After Aggregation and Format Conversion

A metric may be recorded accurately in code yet still display incorrect numbers on a dashboard. The root cause can lie in OpenTelemetry SDK aggregation, how the exporter encodes data in OTLP, an OpenTelemetry Collector processor, or format conversion for the backend. Therefore, verifying metrics requires inspecting data across each boundary and validating measurement semantics rather than merely confirming a metric name appeared.

For Java/Spring Boot applications, this journey typically starts from Counter, Gauge, Histogram, or Observable instruments; the SDK combines measurements into metric data points; reader/exporter collect and transmit OTLP; the Collector may filter, modify attributes, or forward; finally the backend stores and serves queries. Each step must preserve values, data types, units, temporality, Resource, and attribute semantics.

## 1. Viewing the Full Path of a Metric

Metrics are not necessarily exported per `add()` or `record()` call. SDK aggregation can combine multiple measurements into a single data point before the exporter sends it. Collector and backend continue processing according to their configurations.

```mermaid
flowchart LR
    A[Java instrumentation<br/>Counter / Histogram / Observable] --> B[SDK aggregation]
    B --> C[MetricReader]
    C --> D[OTLP exporter]
    D --> E[Collector receiver]
    E --> F[Processors]
    F --> G[Exporter / format conversion]
    G --> H[Backend ingest]
    H --> I[Query / dashboard / alert]
```

When a number is wrong, pinpoint which stage introduced the error. If the SDK produced a wrong data point, inspect the instrument and aggregation. If OTLP is right while the backend is wrong, inspect Collector, exporter, conversion rules, and queries. Do not alter business code simply because a dashboard applied an inappropriate aggregation.

## 2. Distinguishing Measurement, Aggregation, and Data Point

**Measurement** is the value application code passes to an instrument, such as `counter.add(1)` or `histogram.record(0.025)`. **Aggregation** combines measurements by instrument type and attribute set. **Metric data point** is the data collected and exported by the reader, containing totals, counts, buckets, timestamps, or last values.

| Component | Example | Verification question |
|---|---|---|
| Measurement | A request records a 25 ms duration | Did the application record the right value and unit? |
| Instrument | Counter or Histogram | Does the instrument type match the quantity's semantics? |
| Aggregation | Sum, LastValue, Histogram | Did the SDK aggregate measurements using the desired aggregation? |
| Data point | A Sum point or Histogram point | Are count, sum, attributes, and timestamps accurate? |
| Exported representation | OTLP, Prometheus exposition, or backend format | Did conversion preserve semantics? |

A Counter may receive many `add(1)` calls while the exporter sends a single Sum data point per collection interval. Do not expect each API call to create an individual row in the backend. Conversely, if the backend shows totals larger than actual events, check whether a cumulative sum is being re-summed as delta.

## 3. Establishing Reference Data for Verification

Before inspecting the pipeline, create a small measurement set whose expected results can be calculated by hand. Do not start with unpredictable production traffic. A reference set might include:

- Counter: record `add(1)`, `add(2)`, and `add(1)`; expected sum is 4.
- UpDownCounter: record `+3`, `-1`; expected current sum is 2.
- Gauge/ObservableGauge: callback returns 7.5; data point must reflect the value observed at that collection.
- Histogram: record values 0.005, 0.015, and 0.025 seconds; expected count is 3, sum is 0.045 seconds.

Document attached attributes, Resource, instrumentation scope, metric name, unit, temporality, and collection time beforehand. If multiple attribute sets exist, calculate expected results separately for each metric series.

Example creating instruments in Java:

```java
Meter meter = openTelemetry.getMeter("com.example.orders", "1.0.0");

LongCounter jobsCompleted = meter.counterBuilder("app.jobs.completed")
    .setDescription("Number of completed jobs")
    .setUnit("{job}")
    .build();

DoubleHistogram requestDuration = meter
    .histogramBuilder("app.request.duration")
    .setDescription("Request processing duration")
    .setUnit("s")
    .build();

jobsCompleted.add(1);
jobsCompleted.add(2);
jobsCompleted.add(1);

requestDuration.record(0.005);
requestDuration.record(0.015);
requestDuration.record(0.025);
```

This example illustrates reference measurements only. In real applications, instruments should be created once in a bean or composition root; never recreate instruments per request.

## 4. Verifying Sum, Monotonicity, and Temporality

For Sum, verify both values and semantics:

- `is_monotonic`: Is the Sum increment-only or allowed to rise/fall?
- `aggregation_temporality`: Does the data point represent cumulative or delta?
- `start_time_unix_nano`: When did the accumulation interval or series begin?
- `time_unix_nano`: End or observation timestamp of the data point.
- Attributes and Resource: Which instance, service, and group does the data point belong to?

Counter typically produces a monotonic Sum. UpDownCounter produces a non-monotonic Sum. ObservableCounter reads a cumulative total; its callback must return the current total. ObservableUpDownCounter reads a total that can increase or decrease. If a backend misinterprets monotonicity or temporality, rates and increases can turn negative, spike abruptly, or multiply.

### Cumulative and delta

With cumulative data, each point represents the total from the series start time up to the current time. With delta data, each point represents the change during one collection interval.

| Collection | Cumulative | Delta |
|---|---:|---:|
| T1 | 10 | 10 |
| T2 | 14 | 4 |
| T3 | 17 | 3 |

These are two representations of the same event sequence. If a backend expects cumulative but receives delta without a proper conversion step, dashboards may show only per-interval values. If a stateful converter turns delta into cumulative, it must preserve state across receipts and handle process restarts, interrupted series, or start time changes properly.

Never sum cumulative points directly across collections. Nor sum deltas onto an already cumulative series again. Check temporality settings at reader/exporter and exporter/backend behavior before concluding the numbers are wrong.

### Resets and restarts

Counters in a process can restart when the process restarts. Resource attributes like `service.instance.id`, start timestamps, and metric stream identity allow backends to distinguish old lifetimes from new ones. If a system merges series with different start times or drops instance identity, rates can exhibit spikes or false resets.

When inspecting resets, cross-check:

1. Did the process restart or container get replaced?
2. Did `service.instance.id` change across the instance lifecycle?
3. Does the Sum's start timestamp accurately reflect that lifecycle?
4. Is the Collector performing delta-to-cumulative or cumulative-to-delta conversion?
5. Does the backend handle counter resets under the received format?

## 5. Verifying Histograms After Aggregation

Histograms must be verified through `count`, `sum`, boundaries, and bucket counts. With explicit histograms, `bucket_counts` in OTLP describe per-bucket observation counts for each interval; Prometheus classic histograms instead express bucket counts cumulatively at each `le` boundary.

Suppose three durations are recorded in seconds: 0.005, 0.015, and 0.025; explicit bounds are 0.010 and 0.020. The OTLP explicit histogram output can be represented as:

| Bucket interval | Observations |
|---|---:|
| `(-Inf, 0.010]` | 1 |
| `(0.010, 0.020]` | 1 |
| `(0.020, +Inf)` | 1 |
| **Count** | **3** |
| **Sum** | **0.045 s** |

When converted to a Prometheus classic histogram, bucket counts become cumulative counts:

| Prometheus bucket | Cumulative count |
|---|---:|
| `le="0.010"` | 1 |
| `le="0.020"` | 2 |
| `le="+Inf"` | 3 |
| `_count` | 3 |
| `_sum` | 0.045 s |

Therefore, do not compare individual OTLP `bucket_counts` elements directly against Prometheus `le` values. One is per-bucket counts, while the other is cumulative totals up to the boundary. Convert properly before comparing.

### Histogram count and sum

`count` must equal the sum of observations across all buckets in the data point. `sum` must equal the sum of recorded measurements if `sum` is provided. If `count` is right while `sum` is wrong, check units, numeric type conversions, or input measurements. If `count` is wrong, check dropped measurements, duplicate instrumentation, bucket aggregation, and processors.

### Exponential histogram

Exponential histograms have `scale`, zero count/threshold, and positive/negative buckets. When the backend natively supports exponential histograms, confirm these fields are preserved and queried properly. When converted to explicit histograms, the system must choose target boundaries; count may be preserved while distribution granularity drops. Post-conversion percentiles are estimates over the target buckets.

Never assume every Collector exporter or backend preserves exponential histograms intact. Check the exact version and behavior of your receiver, processors, exporter, and backend.

## 6. Verifying Gauge and Observable Instruments

Gauge typically represents an observed value at collection time. When the source drops from 7.5 to 6.0, the new point must reflect the current value; do not sum 7.5 and 6.0 like a Counter.

With ObservableCounter, callbacks record cumulative totals. With ObservableUpDownCounter, callbacks record totals that can rise or fall. With ObservableGauge, callbacks record current values without additive semantics. To verify, trigger multiple collections against a source with known values and inspect the data points after each collection.

Callbacks must only read snapshots and create no side effects. If a callback mutates underlying counters or executes business logic, results depend on the collection interval rather than real events. When a source is temporarily unreadable, do not automatically return 0 if 0 represents a valid state; distinguish read errors from zero values.

## 7. Verifying Resource, Instrumentation Scope, and Attributes

A metric stream is not identified by name alone. As data passes through conversions, deliberately preserve or map these components:

- Resource attributes: `service.name`, `service.namespace`, `service.version`, `service.instance.id`, deployment environment, and infrastructure attributes.
- Instrumentation scope: name and version of the library/module creating the metric.
- Metric name, description, and unit.
- Data point attributes: route template, method, status class, queue name, or low-cardinality business dimensions.
- Metric type, aggregation, temporality, and timestamps.

Resource attributes describe the telemetry-emitting entity; data point attributes describe measurement dimensions. Do not promote all Resource attributes into data point attributes if doing so inflates cardinality or alters how the backend groups series.

Collector processors can add, modify, or remove Resource attributes and data point attributes. Backend exporters may also map them into labels, tags, or separate metadata. Inspect post-conversion output to ensure metrics from two services or two instances do not get merged into the same series inadvertently.

### Cardinality after conversion

An attribute in OTLP can become a label in the backend. If values such as `user.id`, `request.id`, `order.id`, or URLs with path parameters survive, time series counts can surge. A processor may rename or drop attributes; that lowers cardinality, though it can also remove needed query dimensions.

Check series counts before and after conversion. Confirm high-cardinality attributes were removed or replaced with normalized values per design. Avoid accidentally stripping `service.name` or instance identity when dashboards need to separate sources.

## 8. Verifying Unit, Metric Name, and Data Type Across Format Conversion

Exporters may normalize metric names, units, or data types according to backend conventions. For instance, Prometheus format typically uses underscore-separated names with suffixes denoting counter or histogram. A duration metric exported with a `_seconds` suffix does not mean the application is allowed to record milliseconds into it.

Cross-check:

| Component | Before conversion | After conversion to verify |
|---|---|---|
| Metric name | OTel name created by instrumentation | Normalized name and exporter-mandated suffixes |
| Unit | `s`, `By`, `{request}`, or appropriate unit | Unit preserved, renamed, or represented per backend convention |
| Type | Sum, Gauge, Histogram, ExponentialHistogram | Target type and corresponding semantics |
| Attributes | Data point key/values | Labels/tags after mapping and filtering |
| Resource | Service/instance metadata | Resource attributes, target metadata, or labels depending on exporter |

Do not rely on metric name alone to infer unit. Verify both numeric values and unit metadata. A milliseconds/seconds mismatch creates a 1000x error while metrics still ingest normally.

## 9. Exemplars and Trace Linking

Exemplars can retain a representative sample and related trace context so operators can jump from metrics to traces. When the pipeline supports exemplars, verify they are created in the SDK, carried through OTLP, and not stripped by exporters/backends.

Do not add `trace_id` or `span_id` as metric labels to substitute for exemplars. Doing so creates massive cardinality. If dashboards link from a histogram point or bucket to a trace, confirm exemplars are retained and the backend supports rendering/navigating them.

Exemplars are sampled, so not every measurement carries an exemplar. Lacking an exemplar on a data point does not automatically mean trace instrumentation failed; check exemplar filter configuration, sampled context, and backend support.

## 10. Checking at Every Boundary

A verification procedure should take one metric stream and inspect it sequentially:

| Boundary | Data to observe | What to confirm |
|---|---|---|
| Java instrumentation | `add`/`record` calls and attributes | Measurement, unit, and attribute values are correct |
| SDK aggregation | `MetricData` or reader output | Sum/count/buckets/last value are accurate; right type |
| OTLP exporter | OTLP payload or debug output | Resource, scope, temporality, timestamps, and data points encoded properly |
| Collector receiver | Metrics after ingestion | Receiver parses the metric point type accurately |
| Collector processors | Metrics before/after processors | Filters, transforms, resource/attribute edits behave as intended |
| Collector exporter | Target payload or output | Conversion did not corrupt unit, buckets, or temporality |
| Backend ingest | Stored series | Metric stored with right type, labels, and identity |
| Query/dashboard | Query results | Rate, sum, percentiles, and groupings make sense |

If possible, enable the Collector `debug` exporter in a test environment to inspect data arriving at the Collector. Minimal metrics pipeline configuration example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  batch:

exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

The debug exporter confirms what the Collector received and processed. It does not prove the final backend stores or queries properly; still verify the destination exporter and backend.

## 11. Verifying Format Conversion to Prometheus

When OTLP metrics are converted to Prometheus exposition or remote write, pay attention to:

- Counters may be represented as counter series following exporter naming and suffix conventions.
- Explicit histograms may be expanded into `_bucket`, `_sum`, and `_count` series.
- Per-bucket OTLP counts must be converted into cumulative bucket counts per Prometheus classic histogram conventions.
- Exponential histograms may be preserved as native histograms if version and configuration support it, or converted to classic buckets with precision trade-offs.
- Resource attributes may be mapped to labels or separate metadata depending on the exporter.
- Unit may influence metric naming and queries, though an exporter cannot fix a value recorded in the wrong unit.

Example query for a Prometheus classic histogram, assuming the exporter produces `app_request_duration_seconds_bucket`:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(app_request_duration_seconds_bucket[5m])
  )
)
```

This example assumes a classic histogram with cumulative `le` buckets. If the backend ingests native histograms or different metric names, query syntax will differ. Inspect actual exposition output before putting queries into dashboards or alerts.

## 12. Verifying Backend Queries and Aggregations

Even accurately stored metrics can be misinterpreted in queries. Common mistakes:

- Applying `rate()` to a delta series that is already per-interval values.
- Summing cumulative points over time as if they were deltas.
- Computing percentiles from a converted or sparse histogram without recognizing lost precision.
- Merging distinct services or instances by dropping identifying labels.
- Summing Gauge values like heap utilization or CPU percentage when addition makes no sense.
- Displaying a dashboard unit that does not match the metric's actual unit.

Before building alerts, state clearly what operation is needed: total events in a window, per-second rate, current count, latency percentile, or error ratio. Then confirm the metric type and temporality match that operation.

## 13. Unit Testing with InMemoryMetricReader and Fixed Data

In unit tests, you can use the metric reader from the OpenTelemetry SDK testing module to capture `MetricData` before any network export. This isolates bugs in instruments and SDK aggregation from Collector/backend issues.

Conceptual test workflow:

1. Create an `InMemoryMetricReader` and register it with `SdkMeterProvider` in the test.
2. Create the target instrument from the provider's meter.
3. Record measurements with known values.
4. Request the reader to collect metrics.
5. Find `MetricData` by name and inspect type, Resource, scope, unit, attributes, and data points.
6. For Sum, check monotonicity, temporality, start time, and value.
7. For Histogram, check count, sum, boundaries, and bucket counts.
8. For Observable instruments, update the backing source snapshot, collect again, and verify callback values.
9. Close the provider/reader after the test to release resources.

Exact SDK testing APIs may vary by dependency version. Use the SDK testing version matching your production SDK and assert on the getters of `MetricData`, `SumPointData`, `HistogramPointData`, or the point type in use. Do not check metric names alone; assert on the operationally meaningful data fields.

## 14. Integration Testing Through Collector and Backend

After unit tests, send the same reference dataset over OTLP to a test Collector. Use the debug exporter to confirm the Collector received the right data; then enable the target exporter and query the backend.

An integration test should confirm:

1. Input measurement count matches post-aggregation count.
2. Sum and unit remain unchanged except for intended conversions.
3. Delta/cumulative temporality and start timestamps are preserved or converted intentionally.
4. Histogram bucket counts map accurately to the target format.
5. Required Resource and attributes survive processors.
6. No duplicate metric streams exist from Java Agent, Micrometer, and manual instrumentation.
7. No filter or transform drops required metrics.
8. Backend queries return results matching independent hand calculations on reference data.
9. Exemplars, if required, still link to traces.
10. Restarts or pipeline interruptions do not create unexpected resets/rates beyond accepted behavior.

Test both normal flows and edge cases: intervals with no measurements, counter resets, unreadable callback sources, exporter retries, Collector restarts, and instance scaling.

## 15. Discrepancy Diagnostic Table

| Symptom | Where to check first | Common cause |
|---|---|---|
| Counter doubles | Instrumentation and SDK aggregation | Two instrumentations recording one event or cumulative totals re-summed |
| Negative rate or spike after restart | Temporality, start time, and Resource identity | Reset undetected or delta/cumulative misinterpreted |
| Histogram count is right, but percentiles are wrong | Bucket boundaries and format conversion | Per-bucket counts treated as cumulative or buckets collapsed |
| Histogram sum is off by 1000x | Units in instrumentation and exporter | Recorded ms while declared/read as seconds |
| Gauge summed across instances | Backend query | Used `sum` on instantaneous values lacking additive semantics |
| Service disappears from dashboard | Resource/labels after Collector | `service.name` or identifying attribute filtered/renamed |
| Cardinality spikes abruptly | Data point attributes and label mapping | Unique IDs or dynamic URLs became labels |
| Metric present at Collector, missing in backend | Exporter and backend ingest | Unsupported type in exporter, auth error, or ingest limits |
| Metric exists, but query returns nothing | Post-conversion name/unit/type | Different normalized name, suffix, or query expects wrong type |
| No exemplars | SDK exemplar filter and exporter/backend | Unsampled context, filter setting, or unsupported receiver |

## 16. Pre-Acceptance Checklist for a Metric Pipeline

- [ ] Instrument matches quantity semantics: event, current total, or distribution.
- [ ] Input values and units verified with reference data.
- [ ] SDK aggregation produces the right Sum, LastValue, Histogram, or ExponentialHistogram.
- [ ] Monotonicity and aggregation temporality clearly determined.
- [ ] Start timestamp, end timestamp, and reset semantics make sense.
- [ ] Resource, instrumentation scope, and data point attributes preserved or deliberately transformed.
- [ ] Post-mapping cardinality stays within operational limits.
- [ ] Histogram bucket counts, boundaries, count, and sum reconciled after conversion.
- [ ] Collector processors do not unexpectedly filter or mutate data.
- [ ] Exporter/backend supports the metric point type and format conversion.
- [ ] Queries, dashboards, and alerts use the right math, unit, and data type.
- [ ] No duplicate measurements; exemplars preserved if required by the pipeline.
- [ ] Restarts, retries, and collection gaps tested.

## 17. Design Principles

Verify metrics using a reference dataset, then trace through measurements, SDK aggregation, MetricReader, OTLP exporter, Collector processors, format conversion, and backend queries. At each boundary, reconcile values, counts, sums, buckets, units, temporality, timestamps, Resource, scope, and attributes. Pay special attention to distinguishing cumulative from delta, per-bucket counts from cumulative bucket counts, and Gauges from additive quantities.

A pipeline is trustworthy only when the backend stores and queries the exact semantics recorded by the application. By checking boundary by boundary with reference data, Java/Spring Boot teams can pinpoint whether discrepancies originate in instrumentation, the SDK, the Collector, or the backend—avoiding misguided source code edits to compensate for conversion or query bugs.
