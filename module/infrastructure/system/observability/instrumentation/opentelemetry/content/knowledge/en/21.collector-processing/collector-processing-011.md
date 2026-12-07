# Converting Temporality or Aggregating Measurements Based on Component Capabilities

OpenTelemetry Collector can convert the aggregation temporality of certain metrics or aggregate data points across attributes, depending on the processors packaged in the running distribution. Both operations relate to how metrics data is represented, yet they solve two distinct problems:

- **Temporality** defines whether a data point represents a cumulative value since the start of the series (`cumulative`) or the change produced within a single interval (`delta`).
- **Aggregation** combines multiple measurements or data points according to an operation and a retained set of dimensions, such as summing request counts after dropping the `route` dimension.

Not every Collector processor supports every metric type or every conversion. Verify the component, version, signal, and supported metric types before deploying configurations to production. The Collector processes data received from the SDK; it cannot recover granular measurements that the SDK already aggregated or dropped before exporting.

## 1. Temporality and Aggregation Are Two Distinct Concepts

Aggregation temporality describes the time window a data point represents. An aggregation operation describes how multiple values are combined.

| Concept | Question answered | Example |
| --- | --- | --- |
| Cumulative temporality | Since when has the total been accumulated? | A counter holds value 250 since the series started |
| Delta temporality | How much occurred within this interval? | 25 requests in the past minute |
| Sum aggregation | Combine values by addition | Total requests across multiple routes |
| Mean aggregation | Compute average across matching data points | Average of a group of measurements |
| Label aggregation | Drop a dimension and merge series differing on that dimension | Merge per-route request counts into an overall total |

For example, a Counter can be exported with cumulative temporality and then converted to delta. Afterward, another processor can aggregate deltas by service or route. Converting temporality does not automatically strip labels; aggregating labels does not automatically turn cumulative into delta.

## 2. Cumulative and Delta in OTLP

For Sum and Histogram, OTLP includes an aggregation temporality field describing the data. Sum also carries `isMonotonic` to indicate whether the sum is allowed to decrease.

Example of a Counter counting completed requests:

| Time interval | Cumulative | Delta |
| --- | ---: | ---: |
| 10:00–10:01 | 100 | 100 |
| 10:01–10:02 | 135 | 35 |
| 10:02–10:03 | 160 | 25 |

Cumulative keeps the running total since series start. Delta keeps only the amount generated during the current interval.

Both can represent the same activity, but the backend must know the temporality to compute sums and rates accurately. Reading delta as cumulative misinterprets trends on dashboards. Summing cumulative points repeatedly as though each point were a fresh interval double-counts the numbers.

## 3. Which Metric Types Have Temporality?

Not all metrics carry aggregation temporality.

| Metric data type | Has temporality? | Notes |
| --- | --- | --- |
| Sum | Yes | Must inspect both temporality and monotonicity |
| Histogram | Yes | Count, sum, and buckets apply to an aggregation range |
| ExponentialHistogram | Yes | Requires processor support for this exact data type |
| Gauge | No | Represents an instantaneous value at measurement time |
| Summary | Has its own model | Does not convert like Sum/Histogram by default |

Temporality conversion typically targets metric data types with aggregation ranges such as Sum and Histogram. A Gauge observes state at a point in time; you cannot arbitrarily convert it to delta by differencing values while preserving semantics.

Before picking a processor, identify which metric types your SDK emits and which data types your processor version supports. A component may support Sum and Histogram without yet supporting all ExponentialHistogram shapes or edge cases.

## 4. When to Convert Cumulative to Delta?

Cumulative-to-delta is useful when downstream expects independent intervals or when normalizing incoming data to delta prior to further processing.

Typical scenarios:

- The backend or ingest system requires delta temporality.
- The pipeline wants to compute per-interval increments.
- A downstream processing step is designed to accept delta.
- Downstream systems should not have to compute differences between cumulative points.

For a cumulative Counter, the processor must retain the previous value to calculate the increment since the last sample. This is a stateful conversion, not just flipping a metadata field.

Do not convert merely because delta looks "smaller" or easier to read. First confirm which temporality the backend and downstream processors actually require.

## 5. When to Convert Delta to Cumulative?

Delta-to-cumulative is useful when sources emit delta while downstream requires cumulative totals.

Examples:

- A receiver or SDK emits per-interval deltas.
- Backend dashboards only process cumulative metrics for that metric.
- The pipeline must unify multiple sources onto the same representation.
- A downstream step requires accumulated values.

To construct cumulative values, the processor must accumulate deltas per metric stream. Therefore, it must maintain state across incoming batches.

If an interval is lost before reaching the processor, the synthesized cumulative total will permanently miss that amount. The processor cannot infer missing deltas without another data source.

## 6. Temporality-Conversion Processors in the Collector

OpenTelemetry Collector Contrib includes specialized processors for temporality conversion, commonly:

- `cumulativetodelta`: converts supported cumulative metrics to delta.
- `deltatocumulative`: accumulates delta metrics into cumulative.

These components are not present in every Collector distribution. Custom builds or the core distribution may omit them. Confirm the component exists in your running binary and verify supported metric types, state handling, limits, and configuration options for your specific version.

Minimal illustrative configuration:

~~~yaml
processors:
  cumulativetodelta:
  batch:

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [cumulativetodelta, batch]
      exporters: [otlp/backend]
~~~

The pipeline above illustrates processor placement inside the metrics pipeline. Receivers, exporters, and endpoints must be declared in a complete configuration. Do not copy this configuration onto a distribution lacking the `cumulativetodelta` component.

To convert in the opposite direction, use the delta-to-cumulative component if supported by your distribution and version:

~~~yaml
processors:
  deltatocumulative:
  batch:

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors: [deltatocumulative, batch]
      exporters: [otlp/backend]
~~~

This is a skeleton example. Some versions offer extra options for state retention or stale series expiration; follow the exact schema of your pinned version instead of adding unsupported fields.

## 7. Temporality Conversion Requires Per-Stream State

To compute delta from cumulative, the processor must compare the current point against the prior baseline. To compute cumulative from delta, it must accumulate intervals.

State typically needs to distinguish each metric stream using identifying properties such as:

- Resource attributes.
- Instrumentation scope.
- Metric name and related metadata.
- Data point attribute set.
- Metric type and aggregation properties.

If two services share a metric name yet have different Resources or attributes, they must not be combined into a single stream unless explicitly aggregating them together.

Maintaining state means the processor consumes memory. More active series require more managed state. Changing attributes or Resources creates new streams and expands the state footprint.

## 8. Resets, Restarts, and Out-of-Order Data

A cumulative Counter can start a new series after a JVM or source restart. A cumulative-to-delta processor must distinguish continuations from new series resets.

Key signals:

- Start timestamp changes.
- Cumulative value decreases while the metric is declared monotonic.
- Resource or instance identity changes.
- Data points arrive late or out of order.

If a processor treats a post-reset point as a continuation of the old series, subtraction can yield negative deltas or corrupt values. If points are duplicated, deltas can be double-counted. If points arrive out of order, the baseline may be updated wrongly.

Check how the specific processor handles resets, out-of-order points, and missing intervals. Do not assume all components share identical policies on anomalous data.

## 9. Lost Delta Data Cannot Self-Heal

Suppose a delta Counter emits intervals:

| Interval | Actual delta |
| --- | ---: |
| 1 | 10 |
| 2 | 12 |
| 3 | 8 |

If interval 2 is lost before reaching the delta-to-cumulative processor, the processor observes only 10 and then 8. Its cumulative total will permanently be 12 units short of reality.

A stateful processor is not a durable message store and cannot recover lost measurements. Monitor queues, retries, dropped data, and exporter failures in upstream layers.

## 10. Label Aggregation with metricstransform

To merge metric data points differing along a dimension, Collector Contrib offers the `metricstransform` processor with the `aggregate_labels` operation for supported cases.

Example: a Counter tracks requests by `http.route`. If dashboards only need total requests per service, series differing by route can be summed together:

~~~yaml
processors:
  metricstransform/aggregate_routes:
    transforms:
      - include: app.http.requests
        action: update
        operations:
          - action: aggregate_labels
            label: http.route
            aggregation_type: sum
~~~

This operation illustrates dropping the `http.route` dimension and summing the corresponding remaining data points. Metric name, metric type, and aggregation type must fall within what the component supports. Actual configurations must match the exact emitted metric names and attribute keys.

Do not aggregate away a dimension if dashboards or alerts still need to distinguish it. Once aggregated, you cannot recover per-route breakdowns from the reduced metric.

## 11. Aggregation Changes Cardinality and Data Meaning

Aggregating labels usually reduces the number of time series. This helps when cardinality is excessive, yet removes fine-grained breakdown capability.

Example:

| Before aggregation | After aggregation |
| --- | --- |
| `route=/orders, status=200` | `status=200` |
| `route=/payments, status=200` | `status=200` |
| `route=/inventory, status=500` | `status=500` |

After dropping `route` and aggregating with sum, the system can still distinguish `status` if retained, but can no longer tell which route produced the values.

Determine upfront:
- Which dimensions remain.
- Which dimensions are dropped.
- Whether the aggregation operation makes sense for the metric type.
- Whether the data points share the same unit and semantics.
- Whether dashboards or alerts depend on the removed dimensions.

Do not combine metrics with differing units or semantics simply because their names look similar.

## 12. Label Aggregation Is Not Metric Renaming

Metric transforms can perform multiple operations, such as renaming metrics, editing labels, or aggregating labels. These operations serve different purposes:

| Operation | Change |
| --- | --- |
| Rename metric | Changes the metric stream name |
| Add/update/delete label | Modifies dimensions |
| Aggregate labels | Drops a dimension and combines data points using an aggregation |
| Temporality conversion | Changes how the aggregation range is represented |

Renaming a metric does not lower cardinality if the underlying data point set stays intact. Deleting a label is not automatically equivalent to aggregation; if multiple data points collapse into the same identity, use a proper aggregation operation to combine them.

Verify component documentation and actual test output before combining multiple operations inside a single transform.

## 13. Combining Temporality Conversion and Label Aggregation

When both are needed, ordering depends on semantics and component requirements.

Illustrative pipeline:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  cumulativetodelta:
  metricstransform/aggregate_routes:
    transforms:
      - include: app.http.requests
        action: update
        operations:
          - action: aggregate_labels
            label: http.route
            aggregation_type: sum
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    metrics:
      receivers: [otlp]
      processors:
        [cumulativetodelta, metricstransform/aggregate_routes, batch]
      exporters: [debug]
~~~

This example illustrates one ordering: convert cumulative Counters to delta and then aggregate routes per interval. Before deploying, confirm `metricstransform` supports the metric type and post-conversion temporality, and check that the order preserves the semantics the backend expects.

If the backend requires cumulative, do not convert to delta solely to aggregate and forget to convert back. Every step must serve a clear purpose and data contract.

## 14. Temporality Preference in the Java SDK and Java Agent

Some temporality choices can be configured directly at the exporter/SDK before telemetry ever reaches the Collector. With the OpenTelemetry Java OTLP exporter, the commonly used environment variable is:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative
~~~

Or:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
~~~

Some versions also support options like `lowmemory`. Supported values depend on the Java SDK/exporter or Java Agent version; check the corresponding documentation.

This setting lives on the exporter inside the JVM. It differs from running a Collector processor to convert temporality after receiving OTLP. Once the SDK exports delta, the Collector cannot reconstruct raw measurements prior to SDK aggregation.

## 15. Do Not Fake Temporality Conversion by Editing Metadata Alone

Changing the aggregation temporality field without converting values corrupts the data.

For instance, three cumulative points `100, 135, 160` cannot simply be relabeled as delta and forwarded. The corresponding deltas must be computed as `100, 35, 25` accounting for start times, resets, and intervals.

Conversely, deltas `100, 35, 25` cannot be relabeled as cumulative without accumulating them into `100, 135, 160`.

A conversion processor must execute genuine aggregation and manage the necessary state. Do not use the attributes processor or simple transforms to mimic temporality conversion by overwriting metadata.

## 16. Limits and Operational Costs

Temporality conversion and aggregation can increase state, CPU usage, and pipeline complexity.

Factors to monitor:

- Number of metric streams tracked.
- Number of data points per interval.
- Processor state memory footprint.
- Throughput and CPU during aggregation.
- Number of series remaining after dropping labels.
- Dropped points, out-of-order points, and resets.
- Downstream queues and exporter errors.
- Latency from ingestion to export.

With stateful conversion, account for scaling Collectors across multiple replicas. If data points of the same metric stream land on different independent instances, each instance holds only partial state and produces wrong or incomplete outputs. Stable routing is required so the same stream reaches the same processor instance when local state is required.

## 17. Testing Before Rollout

Build a test dataset covering:

1. Steadily increasing cumulative monotonic Sum.
2. Cumulative Counter resetting after restart.
3. Delta Sum with a zero-value interval.
4. Missing or duplicate delta intervals.
5. Out-of-order data points.
6. Multiple Resources/instances emitting the same metric name.
7. Multiple data points differing only on the label to aggregate.
8. Metric types unsupported by the processor.
9. Cardinality before and after aggregation.
10. Backend rate/total calculations from the output.

Compare data before and after the processor using the debug exporter in staging. Inspect metric name, type, unit, temporality, start/end timestamps, attributes, and Resource. Do not compare only a single final sum.

## 18. Common Errors

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Negative rates after conversion | Resets or out-of-order points mishandled | Check start times, identity, and reset handling |
| Cumulative totals undercount | Delta intervals lost upstream of processor | Check queues, retries, and dropped data |
| Cumulative double-counted | Reading cumulative as delta | Convert temporality properly or fix downstream query |
| Deltas differenced across intervals | Confusing delta with cumulative | Divide each delta by interval duration |
| Processor ignores metrics | Component missing from distribution or pipeline | Check binary and `service.pipelines` |
| Aggregation does not run | Wrong metric include or label key | Check actual metric names and attributes |
| Post-aggregation numbers wrong | Operation unsuitable for metric type/semantics | Pick supported aggregation and data types |
| Cardinality does not drop | Label not aggregated or other dimensions remain | Inspect remaining attributes after transform |
| Multiple Collectors give inconsistent output | State for same stream split across instances | Route same metric stream to the same instance |
| Dashboards change meaning after rollout | Dimensions or temporality changed | Update queries/alerts and version schemas |

## 19. Component Selection Checklist

- [ ] Identify metric types: Sum, Histogram, ExponentialHistogram, or Gauge.
- [ ] Check current temporality emitted by exporters.
- [ ] Confirm whether downstream expects cumulative or delta.
- [ ] Use a temporality conversion processor supported in your distribution/version.
- [ ] Do not modify metadata alone to fake conversion.
- [ ] Verify state, resets, missing intervals, and out-of-order behavior.
- [ ] Route data points of the same stream to the same processor instance if local state is needed.
- [ ] Use `metricstransform` or an appropriate component for label aggregation.
- [ ] Pick an aggregation type matching metric type and semantics.
- [ ] Explicitly decide which dimensions stay and which are removed.
- [ ] Assess cardinality, CPU, memory, and output throughput.
- [ ] Test pre/post data using staging and the debug exporter.
- [ ] Update dashboards, alerts, and queries to match new semantics.
- [ ] Monitor dropped data, queues, and exporter errors after rollout.

Temporality conversion changes how measurements are represented over time; aggregation combines data points according to selected operations and dimensions. Both can change how backends compute rates, totals, and cardinality. By choosing the right components, maintaining per-stream state, handling resets and missing data, and testing output per metric type, the Collector can normalize metrics for downstream systems while preserving data semantics.
