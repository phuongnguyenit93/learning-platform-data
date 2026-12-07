# Cumulative or Delta Semantics and Receiver Support

## Objectives

OTLP can transmit metrics using two ways of expressing accumulated data over time: **cumulative** and **delta**. Both approaches can describe the same volume of recorded requests, bytes, or time, but each data point carries a different meaning. If an application sends delta to a backend that only understands cumulative, or vice versa, the receiver may reject the data, compute incorrect rates, or double-count totals.

Micrometer's OtlpMeterRegistry allows selecting aggregation temporality when exporting metrics. The default value is cumulative; delta can be chosen if the receiving system supports the corresponding metric types and semantics. However, having an OTLP endpoint does not mean a backend supports every data point type and every temporality.

After this lesson, you will be able to:

- Explain the difference between cumulative and delta.
- Understand the role of start timestamp, end timestamp, resets, and missing data intervals.
- Configure aggregation temporality in Micrometer OTLP.
- Determine which meter types map to which OTLP data points.
- Evaluate receivers, the OpenTelemetry Collector, and backends before choosing temporality.
- Test ingested data, stored data, and queries after changing temporality.

## What Is Aggregation Temporality?

Aggregation temporality describes how a data point represents the amount of data over a time interval. In OTLP, additive data types such as Sum, Histogram, and ExponentialHistogram can use cumulative or delta. Gauge represents a value at a point in time, so it does not use these two temporality modes in the same way.

Suppose a service handles requests and the counter increases by 100, 60, and then 80 requests across three consecutive intervals:

| Time interval | New requests in interval | Cumulative value | Delta value |
|---|---:|---:|---:|
| T0 to T1 | 100 | 100 | 100 |
| T1 to T2 | 60 | 160 | 60 |
| T2 to T3 | 80 | 240 | 80 |

Both series represent the same amount of work. Cumulative repeats the total from a start time; delta only contains the increment within each non-overlapping interval.

## Cumulative: Total from a Start Time

With cumulative temporality, each data point contains the total amount recorded since a start time. Subsequent points keep the same start timestamp and update the end timestamp along with the accumulated value.

Example:

~~~text
StartTime = T0, Time = T1, value = 100
StartTime = T0, Time = T2, value = 160
StartTime = T0, Time = T3, value = 240
~~~

The receiver can compute the increment by comparing two consecutive points:

- T1 to T2: 160 - 100 = 60 requests.
- T2 to T3: 240 - 160 = 80 requests.

### Advantages

- When an export is missed, the next cumulative point still contains the new total. The receiver can compute the increment over a longer interval if it has sufficient information about start time and resets.
- Fits the familiar cumulative counter model of Prometheus.
- Can be converted to rate or delta on the receiving side if needed.
- Easy to check the total amount that occurred since the process or meter started.

### Costs and Limitations

- The source must maintain cumulative state for each metric series.
- Sender-side memory grows with the number of series/cardinality.
- The receiver must detect resets when an application restarts or a metric series begins a new lifecycle.
- With cumulative histograms, min and max can gradually stabilize over a long lifetime, making them less useful for describing recent windows.

If a process restarts, the cumulative value can drop lower. The receiver must use StartTimeUnixNano and timing information to distinguish valid resets from out-of-order data. Do not treat every decrease in value as a negative quantity.

## Delta: Increment in a Non-Overlapping Interval

With delta temporality, each data point contains only the amount recorded within a single time interval. The start timestamp of the next point follows the end timestamp of the previous point.

Example:

~~~text
StartTime = T0, Time = T1, value = 100
StartTime = T1, Time = T2, value = 60
StartTime = T2, Time = T3, value = 80
~~~

Each value is already the increment for the corresponding interval. The receiver can sum deltas to build a total or compute a rate from the interval's amount and the length of that interval.

For example, a delta point records 60 requests in a 30-second interval. The rate for that interval is 60 / 30 = 2 requests per second. If export intervals vary in length, use the actual timestamps to compute duration; do not assume every delta point always represents the same number of seconds.

### Advantages

- The source does not need to keep a cumulative total for every series solely to export delta points.
- Each point clearly reflects the amount occurring in a specific time interval.
- The receiver can aggregate across intervals or convert to cumulative if needed.
- Useful when shifting state/cardinality maintenance costs from the process to the collector or backend.

### Costs and Limitations

- The receiver must accumulate if the backend or queries require cumulative series.
- Converting delta to cumulative requires maintaining per-series state on the receiving side.
- If a delta point is lost and there is no retry or buffering mechanism, the amount for that interval cannot be recovered from the next delta point alone.
- Intervals must be contiguous and non-overlapping; out-of-order data or overlapping intervals can distort totals.

Delta does not mean each call to record() generates a separate OTLP request. Micrometer still batches data per export interval; a delta point describes the amount aggregated during the interval between exports.

## Role of Timestamps and Resets

Every OTLP data point has TimeUnixNano to represent the time at which the data point is effective. For Sum, Histogram, and ExponentialHistogram, StartTimeUnixNano is strongly recommended because the receiver needs to know when the series started accumulating to handle rates, restarts, and data gaps.

Basic rules:

- Cumulative: consecutive points of the same series retain the same start timestamp.
- Delta: the start timestamp of the next point equals the end timestamp of the previous point.
- When a process starts a new lifecycle, a new start timestamp helps the receiver recognize a reset.
- When an interval of data is missing, timestamps help the receiver detect a gap in the series instead of assuming no events occurred.

For example, a cumulative counter increases from 100 to 160. If the process restarts and sends value 5 with a new start timestamp, the receiver can treat this as a new series. Looking only at numeric values, it might mistake 5 for an unexpected reset or negative subtraction.

With delta, each point must accurately describe the interval it covers. Two points representing the same interval will cause double counting; an unrepresented interval creates data loss if not resent.

## Configuring Temporality in Micrometer OTLP

### Adding the OTLP Registry

When a project already uses the Micrometer BOM or framework BOM, you can add the registry without specifying a separate version:

~~~kotlin
dependencies {
    runtimeOnly("io.micrometer:micrometer-registry-otlp")
}
~~~

Micrometer's OtlpMeterRegistry defaults to sending metrics over HTTP in OTLP protobuf format. The common HTTP endpoint for OTLP metrics has path /v1/metrics. If the receiver only provides gRPC, check which sender the application uses; Micrometer does not provide a built-in gRPC implementation of OtlpMetricsSender in current documentation. A custom sender can be integrated if needed.

### Spring Boot Configuration

The example below selects cumulative temporality and sends metrics every 30 seconds to the OpenTelemetry Collector:

~~~yaml
management:
  otlp:
    metrics:
      export:
        url: "http://otel-collector:4318/v1/metrics"
        aggregationTemporality: "cumulative"
        step: 30s
        resourceAttributes:
          service.name: "orders-api"
~~~

To select delta, change the aggregationTemporality value:

~~~yaml
management:
  otlp:
    metrics:
      export:
        aggregationTemporality: "delta"
~~~

Micrometer also supports the OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE environment variable with values cumulative or delta. If unconfigured, the default is cumulative.

### Temporality vs. Step

These two settings address two different concerns:

| Setting | Meaning |
|---|---|
| aggregationTemporality | Whether each point carries a total from start time or an increment over an interval |
| step | Time interval at which Micrometer exports data |

For example, step: 30s does not automatically mean delta. If aggregationTemporality is cumulative, each export still contains the total from start time. If it is delta, each export contains the amount occurring within the corresponding interval.

Micrometer OTLP defaults to a one-minute step if not configured otherwise. Choose step based on resolution requirements, export load, and backend ingestion capacity.

## Which Micrometer Meters Map to OTLP

OTLP supports several metric data point types. Micrometer maps its meters to these types as follows:

| OTLP data point | Micrometer meter |
|---|---|
| Sum | Counter, FunctionCounter |
| Gauge | Gauge, TimeGauge, MultiGauge |
| Histogram | Timer, DistributionSummary, LongTaskTimer, FunctionTimer |
| ExponentialHistogram | Timer, DistributionSummary |
| Summary | Timer, DistributionSummary, LongTaskTimer |

FunctionTimer exports only sum and count in a Histogram data point, without per-sample distribution buckets. For Timer and DistributionSummary, Micrometer prefers Histogram by default. Configuring publishPercentiles can produce Summary data points containing client-side calculated percentiles; OTLP considers Summary legacy and does not recommend it for new applications. Configuring percentile histograms or SLOs produces Histogram data points.

Gauge is a point-in-time reading, not an additive quantity. Therefore, the cumulative/delta choice does not apply to Gauge in the same sense as Sum or Histogram.

### Histogram Max and Delta

Micrometer OTLP only supports the max field on Histogram data points when using delta temporality. The reason is that cumulative max tends to plateau as more samples are recorded over an application's lifetime; it no longer describes the maximum of a recent window well.

If dashboards need per-export-interval max, delta histograms can preserve that meaning better. However, the receiver must also support delta histograms and how the max field is stored. Do not choose delta solely for max if the backend cannot ingest or query this data type properly.

## Receiver Support Capabilities

OTLP is a vendor-neutral protocol, yet actual ingestion capabilities depend on the receiver, collector pipeline, exporter, and downstream storage system. Having an OTLP endpoint does not guarantee a service supports all data points and temporalities.

Before choosing a configuration, verify each layer:

| Layer | What to verify |
|---|---|
| Transport | Does the receiver accept OTLP HTTP or gRPC; do URL/path, TLS, authentication, and compression match? |
| Data points | Does it accept Sum, Gauge, Histogram, ExponentialHistogram, and Summary exported by the app? |
| Temporality | Does it support cumulative, delta, or both for each Sum/Histogram type? |
| Resets and gaps | Does it handle start timestamps, restarts, missing intervals, and resent data? |
| Aggregation | Does the backend store delta directly, convert it automatically, or require cumulative? |
| Histogram | Does it preserve buckets, sum, count, and max with the right semantics? |
| Resource/attributes | Does it retain service.name, service.instance.id, and needed attributes to distinguish sources? |
| Queries | Does it compute rates, sums, and percentiles accurately for the received temporality? |

Read the metrics ingestion documentation for the exact backend version being deployed. Do not infer delta support merely because the backend can receive OTLP traces or logs; the three signals have separate pipelines and capabilities.

### When the Receiver Only Supports Cumulative

If the receiver or storage system requires cumulative, configure Micrometer to export cumulative. If the source only produces delta, a collector can convert delta to cumulative by accumulating in memory.

This conversion is stateful per metric series. The collector must continuously receive points for the same series on the same instance to keep totals accurate. When the collector restarts or a load balancer routes the same series to a different collector, state can be lost or fragmented. The delta-to-cumulative processor in OpenTelemetry Collector contrib is currently marked alpha for metrics; evaluate stability and state limits before using it in production.

This processor accumulates deltas in memory and has limits such as max_stale to evict inactive series and max_streams to cap the number of stateful series. When the stream limit is exceeded, data for new streams may be dropped. Thus, delta-to-cumulative still requires a clear cardinality budget and routing strategy at the collector.

### When the Receiver Only Supports Delta

If the backend requires delta while the application sends cumulative, OpenTelemetry Collector contrib has a cumulative-to-delta processor for monotonic sums, histograms, and exponential histograms. Non-monotonic sums are not converted; points that are already delta are forwarded as-is.

This processor is also stateful because it must remember the previous cumulative point to compute the difference. The same series must be routed to the same collector instance. Collector documentation currently marks this processor beta for metrics; check version, stability status, and deployment limits before use.

Temporality conversion is not a simple format change. It requires state, timestamps, and rules for handling the first point, resets, gaps, and late-arriving data. A multi-Collector pipeline needs consistent routing by metric stream identity or an architecture with appropriately shared/synchronized state.

## Choosing Cumulative or Delta?

There is no single right choice for every backend. Base the decision on ingestion capabilities and operational cost:

| Criterion | Cumulative | Delta |
|---|---|---|
| Meaning of each point | Total from start time | Amount within a non-overlapping interval |
| Handling missed exports | Later points can cover the increase across the missed interval | Lost intervals are hard to recover without retry/buffering |
| Sender-side state | Maintains cumulative totals | Can reduce the need to maintain per-series totals |
| Receiver-side state | Can compute delta/rate from consecutive points | Needs accumulation if backend wants cumulative |
| Histogram max | Cumulative max plateaus, less useful for recent windows | Can represent per-interval max |
| Best suited when | Backend follows a cumulative counter model and prioritizes resilience to missed scrapes | Receiver supports delta and you want to shift aggregation cost to collector/backend |

For a new system without specific backend constraints, cumulative is a sensible starting point because it is Micrometer OTLP's default and aligns with the common counter model. Switch to delta only after confirming the receiver supports the right data point types, handles resets/gaps, and has appropriate state/aggregation mechanisms.

## Testing End-to-End Compatibility

Do not merely verify that the application sends HTTP successfully. A successful OTLP request response does not prove data is stored and queried accurately.

Test in sequence:

1. Create a Counter incrementing by known intervals, e.g., 100, 60, and 80.
2. Export the same metric with cumulative; verify the receiver sees points 100, 160, and 240 with the same start time.
3. Export with delta; verify the receiver sees 100, 60, and 80 over non-overlapping intervals.
4. Check that Timer or DistributionSummary has Histogram buckets, sum, and count as configured.
5. If per-window max is needed, verify delta Histograms are received and max is not dropped.
6. Restart the application to verify the receiver recognizes the new start timestamp.
7. Skip an export interval to verify how the backend handles gaps.
8. Run multiple instances to confirm resource attributes and series identities are unambiguous.
9. If using a conversion processor, test consistent routing, collector restarts, and state behavior after redeployment.
10. Write rate/throughput queries and compare them against the number of operations generated in the test.

Cumulative check example:

~~~text
T1: count = 100, start = T0
T2: count = 160, start = T0
T3: count = 240, start = T0
~~~

Delta check example:

~~~text
T1: count = 100, interval = (T0, T1]
T2: count = 60,  interval = (T1, T2]
T3: count = 80,  interval = (T2, T3]
~~~

If the backend shows a total of 400 instead of 240, delta may have been double-counted or cumulative interpreted as delta. If the total is only 80, the receiver may be keeping only the last point without accumulating prior deltas. Inspect temporality at each stage of the pipeline to locate where it is misinterpreted.

## Common Mistakes

**Confusing step with temporality.** Step governs export frequency; cumulative/delta governs what time interval each point represents.

**Assuming every OTLP receiver supports delta.** OTLP defines delta, but receivers and backends may support only certain data point types or temporalities.

**Converting delta/cumulative without maintaining state.** Both conversion directions require prior point data or accumulated totals. A collector without proper state can produce inaccuracies or data loss.

**Splitting the same metric identity across multiple collectors during stateful conversion.** Each collector holds separate history, leading to discrepancies and false resets. Use consistent routing or choose a pipeline that avoids conversion.

**Ignoring StartTimeUnixNano.** Receivers may fail to distinguish resets, gaps, and new series, leading to wrong rates.

**Mixing cumulative and delta across instances.** Points of the same metric require consistent temporality and identity. When rolling out configuration changes, manage the transition so the backend does not improperly merge two stream types.

**Expecting cumulative max to reflect recent max.** With cumulative Histograms, max plateaus over time; Micrometer only exports Histogram max under delta temporality.

**Checking only HTTP 2xx.** You must verify actual data points are ingested, stored, and queried correctly.

## Pre-Production Checklist for OTLP

1. Confirm the receiver accepts the OTLP metrics transport and endpoint.
2. List actual meters and their corresponding OTLP data points.
3. Verify cumulative/delta support for each Sum, Histogram, and ExponentialHistogram type.
4. Choose a uniform temporality across instances of the same service.
5. Check start timestamps, resets, gaps, and resent data.
6. Choose a step suited to resolution and receiver capacity.
7. Verify resource attributes, service identity, and tags/attributes.
8. If converting at the Collector, verify statefulness, routing, restarts, and cardinality limits.
9. Check histogram buckets, sum, count, and max per temporality.
10. Reconcile recorded data against rate and total queries in testing.

## Conclusion

Cumulative and delta describe two different ways of representing metric quantities over time. Cumulative repeats the total from a start time; delta contains only the amount generated within each non-overlapping interval. Micrometer OTLP exports cumulative by default and allows selecting delta via aggregationTemporality; step remains a separate export interval. Before changing temporality, verify the receiver supports the right data point types, understands resets/gaps, and can handle stateful conversion if required. Testing from the application through the collector to the backend is what proves metrics preserve their intended semantics.

## References

- [Micrometer - OTLP](https://docs.micrometer.io/micrometer/reference/implementations/otlp.html): configuring aggregationTemporality, step, endpoint, meter mapping to OTLP data points, and histogram max limitations.
- [OpenTelemetry - Metrics Data Model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/): cumulative/delta semantics, timestamps, resets, gaps, histograms, and sender/receiver state trade-offs.
- [OpenTelemetry Collector - Cumulative to Delta Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/cumulativetodeltaprocessor): conversion scope and stateful warnings.
- [OpenTelemetry Collector - Delta to Cumulative Processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/deltatocumulativeprocessor): conversion by accumulating state in memory and operational limits.
