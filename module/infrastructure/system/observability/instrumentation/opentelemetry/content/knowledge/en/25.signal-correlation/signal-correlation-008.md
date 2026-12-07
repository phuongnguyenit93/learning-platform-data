# Impact of Trace Sampling on Exemplars and Derived Metrics

## Learning Objectives

After this lesson, learners can:

- Explain how sampling affects traces, direct metrics, and exemplars.
- Distinguish exemplar eligibility from the final selection decision of the exemplar reservoir.
- Describe the `TraceBased`, `AlwaysOn`, and `AlwaysOff` exemplar filters.
- Explain why direct metrics are still recorded when a trace is dropped by head sampling.
- Analyze calls and duration metrics produced by the Span Metrics connector from a sampled set of spans.
- Distinguish metrics generated before versus after tail sampling in the Collector.
- Recognize when sampling thresholds in `tracestate` can be used to extrapolate span-derived metrics.
- Configure exemplars for the Java SDK and the Span Metrics connector.
- Design trace-metric correlation without creating high cardinality or dangling references to nonexistent traces.

## 1. Which Data Does Sampling Change?

In a Java/Spring Boot application, a single request can create spans, record metrics, and emit logs. The three signals can share trace context, yet they have separate lifecycles and storage mechanisms.

Sampling decides which traces or spans are processed and exported. If the SDK head sampler drops a trace, spans of that trace are not sent to the Collector. However, business code can still record a `Counter` or `Histogram` through the Metrics API. Measurements still participate in metric aggregation; trace sampling does not automatically discard metric measurements.

What is affected is the ability to link that measurement to a trace via an exemplar. With the default `TraceBased` exemplar filter, a measurement is only eligible to become an exemplar when recorded within the context of a sampled span. If the trace is not sampled, the measurement is still recorded, yet normally produces no exemplar under the default filter.

Metrics derived from spans behave differently: the Span Metrics connector only aggregates the spans it receives. If head sampling dropped 90% of traces prior to export, the connector only sees the remaining portion, and the resulting calls/duration metrics reflect only the delivered spans.

~~~text
Java / Spring Boot
       |
       +---- create span --------------------------+
       |                                            |
       |                                      Head sampler
       |                                            |
       |                                  +---------+---------+
       |                                  |                   |
       |                                DROP                SAMPLE
       |                                  |                   |
       |                          Do not export span     Export span
       |                                                      |
       +---- record Counter / Histogram                        v
       |                                                 Collector
       |                                                      |
       |                                                Span Metrics
       |                                                 connector
       |                                                      |
       +----------------------------------------------> Metrics backend
~~~

The diagram highlights two non-uniform data paths. Direct metrics continue to be recorded even when spans are dropped; span-derived metrics are generated solely from spans reaching the connector.

## 2. Distinguishing Three Concepts

When discussing exemplars and sampling, separate three steps:

1. **Measurement:** the application records a value to a `Counter`, `Histogram`, or another instrument.
2. **Exemplar filter:** the SDK decides whether the measurement is eligible to be considered as an exemplar.
3. **Exemplar reservoir:** the SDK selects and stores a subset of exemplars from eligible measurements.

Therefore, recording a measurement does not guarantee an exemplar will exist. A measurement can be excluded by the exemplar filter, or be eligible yet not chosen by the reservoir.

An exemplar carries specific context for a metric aggregate, typically including the measurement value, recording timestamp, relevant attributes, and trace/span ID when recorded in the context of a valid span. Backends can use the trace/span ID to open the corresponding trace.

An exemplar is neither a separate metric nor a replacement for traces. It is a sampled reference from a metric point to a specific operation.

## 3. Three OpenTelemetry Exemplar Filters

The OpenTelemetry SDK defines three common filters:

| Filter | Eligible measurements | Behavior |
|---|---|---|
| `TraceBased` | Recorded in the context of a sampled span | Recommended default for trace-metric correlation |
| `AlwaysOn` | All measurements | Can capture exemplars even when the trace is not sampled |
| `AlwaysOff` | No measurements | Disables exemplar sampling |

### 3.1. `TraceBased`

`TraceBased` only allows measurements recorded in the context of a sampled parent span to proceed to the exemplar reservoir. This is the recommended default in the Metrics SDK specification.

Benefits:

- Exemplars generally reference traces that the SDK selected for export.
- Operators can navigate from metrics to queryable traces.
- Exemplar volume does not grow merely from measurements recorded inside unsampled traces.

Limitations:

- Not every measurement inside a sampled span becomes an exemplar.
- The reservoir may retain only a few measurements per time series or bucket.
- If Context is not propagated properly to where the metric is recorded, exemplars may lack trace context.
- If a trace is dropped at a downstream step such as tail sampling, the exemplar can still reference a trace absent from the backend.

### 3.2. `AlwaysOn`

`AlwaysOn` makes every measurement eligible for consideration regardless of whether the trace context has its sampled flag set. The reservoir may still select only a subset.

This filter can be useful when retaining exemplars for measurements outside a sampled span is desired. However, if a measurement carries context from an unexported trace, the exemplar may hold a trace ID that cannot be found in the backend.

`AlwaysOn` does not alter trace sampler decisions, does not enable recording on dropped spans, and does not force exporters to send traces. It only changes exemplar eligibility.

### 3.3. `AlwaysOff`

`AlwaysOff` prevents any measurement from becoming an exemplar. Use it when trace-metric links are not needed or when disabling exemplar sampling overhead is desired.

Disabling exemplars does not disable metrics or traces. Measurements are still aggregated and exported per the metric reader/exporter configuration; traces are still processed according to the trace sampler.

## 4. Configuring the Exemplar Filter in Java

The Java SDK supports configuring the exemplar filter via a system property:

~~~bash
-Dotel.metrics.exemplar.filter=TRACE_BASED
~~~

Or via an environment variable:

~~~bash
OTEL_METRICS_EXEMPLAR_FILTER=trace_based
~~~

Corresponding values:

~~~bash
# Only measurements inside sampled spans are considered for exemplars
OTEL_METRICS_EXEMPLAR_FILTER=trace_based

# All measurements are eligible
OTEL_METRICS_EXEMPLAR_FILTER=always_on

# Do not create exemplars
OTEL_METRICS_EXEMPLAR_FILTER=always_off
~~~

The current Java SDK default is `TRACE_BASED`. Check the documentation for the running Java agent/SDK version, as configuration options may differ between system properties, environment variables, and programmatic setup.

## 5. Direct Metrics Do Not Depend on Trace Sampling

Suppose an endpoint records:

- A `orders.created` Counter when an order commits successfully.
- An `orders.processing.duration` Histogram to measure business processing duration.
- A `checkout` span to trace the request and its dependencies.

When the head sampler decides `DROP` for a trace, the SDK does not export that span. Yet as long as execution reaches the measurement call, the Counter and Histogram are still updated. The Metrics SDK has its own reader/exporter and does not discard measurements based on trace sampling.

Java example:

~~~java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Counter;
import io.opentelemetry.api.metrics.Histogram;

public final class CheckoutMetrics {
    private final Counter completed;
    private final Histogram duration;

    public CheckoutMetrics(
            io.opentelemetry.api.metrics.Meter meter) {
        completed = meter.counterBuilder("checkout.completed")
            .setUnit("{checkout}")
            .setDescription("Completed checkout operations")
            .build();

        duration = meter.histogramBuilder("checkout.duration")
            .setUnit("s")
            .setDescription("Checkout processing duration")
            .build();
    }

    public void recordCompleted(double seconds) {
        Attributes attributes =
            Attributes.of(
                io.opentelemetry.api.common.AttributeKey
                    .stringKey("checkout.result"),
                "success");

        completed.add(1, attributes);
        duration.record(seconds, attributes);
    }
}
~~~

Call this method while the request Context is still active, usually managed by framework instrumentation or span-creating code. There is no need to create a new span solely to produce an exemplar. If called after the span has ended or from an asynchronous task without Context, the measurement is still recorded, though the exemplar may lack trace/span IDs.

If the current span has the sampled flag set, the measurement is eligible under `TraceBased`. If the current span is not sampled, the measurement is still recorded, yet it is ineligible under the default filter.

Notes:

- Measurements must be recorded at the right business point. For example, increment the Counter only after checkout is confirmed successful.
- Context must be propagated across executors, `CompletableFuture`, or thread boundaries if measurements are recorded inside asynchronous tasks.
- If a measurement is recorded after the span ended or inside a callback lacking request Context, the exemplar may have no trace/span ID.
- The exemplar reservoir may select a subset of measurements rather than keeping every call.

## 6. Exemplars Do Not Increase Metric Cardinality Like `trace_id` Labels

Never add `trace_id` or `span_id` to the attributes of every metric datapoint just to create links. Each trace has a unique ID, so using them as metric dimensions produces huge numbers of time series.

Exemplars solve this by retaining trace context inside sampled measurements outside the attribute set that defines time series.

Comparison:

| Linking approach | Impact |
|---|---|
| Metric label with `trace_id` | Cardinality grows per trace; very high cost |
| Exemplar holding `trace_id`/`span_id` | Retains sampled links without creating a new time series per trace |

Exemplars can retain attributes that were dropped from metric points by aggregation or a View. Thus, combining exemplar attributes with metric point attributes allows backends to retain extra context from the original measurement without turning all those fields into dimensions.

## 7. Span-Derived Metrics Are Affected by Head Sampling

The Span Metrics connector receives spans from the traces pipeline and aggregates them into metrics, typically including calls and duration histograms.

Suppose an application handles 10,000 requests:

- Head sampler keeps 10% of traces.
- 1,000 traces are exported to the Collector.
- The Span Metrics connector receives spans for these 1,000 traces.

Without a sampling adjustment mechanism, the calls and duration histograms produced by the connector reflect the 1,000 received traces, not the full 10,000 requests.

Illustrative numbers:

| Metric | Total traffic | Span connector receives at 10% sampling |
|---|---:|---:|
| Requests | 10,000 | Around 1,000 |
| Server spans | 10,000 | Around 1,000 |
| Calls metric | 10,000 if measured completely | Around 1,000 if counting received spans |

This illustrates uniform random sampling. Actual numbers may fluctuate around the expectation.

### 7.1. Duration Histograms Are Also Affected

Duration histograms generated by the connector are computed from the durations of received spans. If the sample is uniformly random and unbiased, the observed distribution can approximate the overall traffic distribution when sample size is large enough.

However:

- Small sample sizes cause wide variance in percentiles and bucket counts.
- Conditional sampling can bias the sample.
- If a tail sampler prioritizes error or slow traces, the histogram of retained traces does not represent overall request latency.
- If a filter drops a group of spans before the connector, the histogram excludes that group.

Do not treat a histogram built from sampled traces as an exact measurement of total traffic without accounting for the sampling policy and adjustment method.

## 8. Do Not Multiply by the Inverse Sampling Rate Arbitrarily

A simple estimation technique is dividing observed counts by the sampling probability. For example, if keeping 10% of requests, one might assume 1,000 observed calls correspond to 10,000 original calls.

This estimate is valid only when the sampling probability is known, sampling is representative, and data is processed with a sound statistical method. It does not automatically hold for every sampler.

Do not blindly multiply calls or histogram counts by 10 when:

- Tail sampling keeps error and high-latency traces at higher rates than normal traces.
- Multiple services use different sampling rates without sampling metadata.
- Sampling policies change over time or by attribute.
- Spans of a trace are split or partially lost in the pipeline.
- The backend received partial data or the connector aggregates an incomplete set.

With conditional tail sampling, the retained trace set is intentionally biased. For example, keeping 100% of error traces and 1% of successful traces means a single factor of 100 cannot reconstruct all request classes.

## 9. Sampling Threshold in `tracestate` and Span Metrics Extrapolation

OpenTelemetry provides a mechanism for propagating sampling probability information inside `tracestate`. With compatible consistent probability sampling, the threshold is recorded under OpenTelemetry's key in W3C `tracestate`, commonly represented by the `ot.th` sub-key.

The threshold encodes the corresponding sampling probability. A compatible downstream component can use this information to extrapolate metrics derived from sampled spans.

Recent versions of the Span Metrics connector include the `enable_metrics_sampling_method` option. When enabled, the connector adds a `sampling.method` attribute indicating how sampling was handled:

- The metric has `sampling.method` set to `extrapolated` if the span carries a valid sampling threshold.
- The metric has `sampling.method` set to `counted` if no valid threshold is available to adjust counts.

This attribute is a descriptive indicator on the metric; it should not be misunderstood as a switch that automatically turns every sampling mode into a valid estimate. Extrapolation capability depends on the connector version, a sampler that emits thresholds, intact `tracestate`, and policy semantics.

Example:

~~~yaml
connectors:
  span_metrics:
    metrics_flush_interval: 15s
    enable_metrics_sampling_method: true
    dimensions:
      - name: http.request.method
      - name: http.route
    histogram:
      explicit:
        buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s]
    exemplars:
      enabled: true
      max_per_data_point: 5
~~~

This option does not mean every trace sampling setup can be extrapolated. The following conditions must be met:

- The SDK or sampler emits sampling thresholds using a compatible mechanism.
- `tracestate` is propagated from the application to the Collector.
- Processors and exporters do not strip the required `tracestate`.
- The Span Metrics connector version supports sampling metadata.
- The sampling policy matches the extrapolation math performed by the connector.

If using a legacy sampler that does not write thresholds, the connector lacks enough information to infer sampling probability. Metrics will be labeled `counted` when this option is enabled.

This is a version-dependent feature. Check the documentation of the deployed Span Metrics connector and SDK before using extrapolated measurements on dashboards or SLOs.

## 10. Tail Sampling and Span Metrics Connector Placement

Tail sampling decides whether to keep or drop a trace after the Collector receives the required spans. Where the connector sits in the traces pipeline determines which span population produces metrics.

### 10.1. Connector Receives Spans Before Tail Sampling

If the connector receives data before the tail-sampling decision, it can aggregate all spans arriving at the Collector from the SDK. The trace backend may then receive only the traces retained by the tail sampler.

Advantages:

- Span-derived metrics reflect all spans reaching the Collector before tail sampling.
- Calls and duration are less biased by tail-sampler policies that favor errors or high latency.

Risks:

- Exemplars may reference traces dropped by the tail sampler.
- Operators clicking an exemplar may not find the corresponding trace in the backend.

### 10.2. Connector Receives Spans After Tail Sampling

If tail sampling runs before the connector, the connector sees only spans belonging to kept traces.

Advantages:

- Exemplars generated by the connector are far more likely to point to traces stored in the trace backend, provided both export branches share the same policy.

Risks:

- Calls and duration represent only the retained trace subset.
- If the policy prioritizes error or slow traces, measurements will be skewed accordingly.
- These metrics cannot be used as overall request rate or latency without proper adjustment.

### 10.3. Two-Branch Topology

~~~text
OTLP receiver
      |
      +-------------------------------+
      |                               |
      v                               v
Traces branch for metrics       Traces branch for storage
      |                               |
      v                               v
Span Metrics connector          Tail sampling
      |                               |
      v                               v
Metrics pipeline                Trace exporter
      |                               |
      v                               v
Metrics backend                 Trace backend
~~~

Two branches make explicit which population generates metrics and which population is stored as traces. If the connector generates exemplars from the pre-tail-sampling branch, accept that some exemplars will point to unstored traces. If ensuring every exemplar opens a trace is the priority, place the connector after tail sampling and document that metrics reflect only retained traces.

Do not simply reorder processors inside a single pipeline if the goal is running the connector before tail sampling. The Collector executes processors before exporters; design separate pipelines/branches or appropriate routing and verify fan-out behavior for your Collector version.

## 11. Exemplars in the Span Metrics Connector

The Span Metrics connector has its own exemplar configuration. In current versions:

- Exemplars are disabled by default.
- When enabled, the connector can attach spans as exemplars to metrics.
- Exemplars are retained within a flush interval.
- `max_per_data_point` defaults to 5 exemplars per metric datapoint.

Example:

~~~yaml
connectors:
  span_metrics:
    metrics_flush_interval: 15s
    exemplars:
      enabled: true
      max_per_data_point: 5

service:
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [span_metrics, otlp/traces]
    metrics:
      receivers: [span_metrics]
      exporters: [otlp/metrics]
~~~

The current component name is `span_metrics`. The older name `spanmetrics` may still work in some versions, though it is deprecated in current documentation; use the new name when supported by your distribution. The connector currently resides in Collector Contrib and has alpha stability for traces-to-metrics pipelines; verify stability status for your version before relying on it for critical SLOs.

Exemplars from the connector come from spans the connector receives. Therefore, head sampling at the SDK already bounds the exemplar pool before the Collector ever sees the data. If tail sampling precedes the connector, only spans of retained traces can become exemplars.

## 12. Why an Exemplar Might Fail to Open a Trace

An exemplar containing a trace ID does not guarantee the trace still exists in the backend. Common situations:

- Trace was dropped by head sampling while the exemplar filter was set to `AlwaysOn`.
- Trace was exported by the SDK but dropped by a tail sampler before the trace exporter.
- Trace backend has shorter retention than the metrics backend.
- Trace export failed or was rejected by the backend.
- Metrics and traces go to two separate backends without configured links.
- Trace context was lost during async execution, leaving the exemplar without the proper ID.

To reduce broken links:

1. Use the `TraceBased` filter if exemplars should come only from SDK-sampled spans.
2. Ensure trace context propagates to where measurements are recorded.
3. Check tail sampling and Span Metrics connector placement.
4. Align retention between metrics and traces.
5. Monitor export errors and dropped spans.
6. Test the path from exemplars to traces in the actual backend.

`TraceBased` only checks the sampled flag when the SDK records the measurement. It cannot know whether a downstream tail sampler will drop the trace later.

## 13. Logs Can Also Retain Trace Context

Log records emitted inside a span's Context can carry `trace_id` and `span_id`. Dropping a trace via sampling does not necessarily drop log records because logs have a separate pipeline.

This has two consequences:

- Logs can still be queried even when the corresponding trace is not stored.
- A Trace ID inside a log may fail to open a trace if the trace was dropped by head or tail sampling.

If logs and traces need to be investigated together, define clear retention policies for both. Never assume every log carrying a Trace ID has a matching trace in the backend.

## 14. Example Configuration Combining Head Sampling and Direct Metrics

Java agent example:

~~~bash
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
OTEL_METRICS_EXEMPLAR_FILTER=trace_based
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
~~~

In this example:

- Root traces are selected at a 10% target rate by the configured sampler.
- The parent-based sampler stays consistent with the parent span's decision.
- Direct metrics are still recorded by business code.
- The exemplar filter only makes measurements inside sampled spans eligible.
- Metrics export via their own `MetricReader` without waiting on the trace exporter's decision to keep a trace.

This is an illustrative configuration; verify protocol endpoints, exporter transport, and Java agent version. Do not treat 10% as a universal production recommendation.

## 15. Example Collector Configuration for Span-Derived Metrics

The following example receives traces, generates span metrics, and exports both signals:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

connectors:
  span_metrics:
    metrics_flush_interval: 15s
    enable_metrics_sampling_method: true
    dimensions:
      - name: http.request.method
      - name: http.route
    histogram:
      explicit:
        buckets: [5ms, 10ms, 25ms, 50ms, 100ms, 250ms, 500ms, 1s, 2s]
    exemplars:
      enabled: true
      max_per_data_point: 5

processors:
  batch:
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: traces-backend.example:4317
    tls:
      insecure: false
  otlp/metrics:
    endpoint: metrics-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [span_metrics, otlp/traces]

    metrics:
      receivers: [span_metrics]
      processors: [batch]
      exporters: [otlp/metrics]
~~~

This is a basic pipeline without tail sampling. The connector receives spans arriving at the OTLP receiver, aggregates calls/duration, and emits metrics into the metrics pipeline. If SDK head sampling already dropped a trace, the connector cannot aggregate unsent spans.

If `tail_sampling` is added to the traces pipeline before exporters, the connector receives output after the tail sampler and metrics reflect the kept trace subset. If metrics are needed from all spans arriving at the Collector prior to tail sampling, create a separate branch for the connector as shown earlier and verify single-writer behavior.

Connector names, schemas, histogram units, and sampling metadata features change across versions. Verify the deployed Collector Contrib release; never copy configurations from the main branch into production without validating.

## 16. Cardinality and Exemplar Counts

Trace sampling alone does not solve metric cardinality. Span Metrics connector dimensions can still generate huge numbers of time series if they contain IDs or dynamic URLs.

Prefer:

- `service.name` and deployment environment.
- HTTP method.
- HTTP route template.
- Span kind.
- Status code or bounded outcome categories.

Avoid:

- `trace_id` and `span_id` as metric dimensions.
- `user_id`, `order_id`, `request_id`.
- Full URLs with path parameters.
- Dynamic exception messages.

Exemplar reservoirs also have capacity limits. Increasing `max_per_data_point` does not infinitely improve metric accuracy; it increases the volume of exemplars sent and stored. Choose limits based on backend capacity and investigation needs.

## 17. Interpreting Measurements When Sampling Changes

When the trace sampling rate changes, identify which kind of metric you are viewing:

| Metric source | Effect when trace sampling changes |
|---|---|
| Direct Counter/Histogram | Measurements are still recorded; values do not change solely because of the trace sampler |
| Direct metric exemplars with `TraceBased` | The number of exemplar-eligible measurements scales with the sampled trace rate |
| Span Metrics connector, unextrapolated | Calls and duration reflect spans received by the connector; head sampling reduces the population |
| Span Metrics connector, valid extrapolation | Compatible connectors can adjust counts based on sampling thresholds in `tracestate` |
| Span Metrics after tail sampling | Reflects only traces kept by the tail sampler; typically biased by policy |

If a calls dashboard drops right when trace sampling is lowered from 100% to 10%, first check whether the metric is derived from spans. If it is a direct Counter, look for causes in application code, the metric exporter, or the metrics pipeline rather than blaming trace sampling.

If a duration histogram shifts after enabling tail sampling, check whether the connector receives spans before or after the tail sampler. A histogram built from error/latency-selected traces cannot serve as the latency distribution for all requests.

## 18. Diagnosing Missing Exemplars

When a metric has data but no exemplars appear:

1. Confirm whether the metric instrument is synchronous or asynchronous.
2. Confirm the measurement was recorded inside a Context with an active span.
3. Verify the span context has a valid trace ID and span ID.
4. Check the sampled flag at record time if using `TraceBased`.
5. Verify the exemplar filter is not set to `AlwaysOff`.
6. Check the reservoir and exemplar limits.
7. With the Span Metrics connector, confirm `exemplars.enabled` is true.
8. Check flush intervals and query time windows.
9. Verify the exporter and backend preserve exemplars.
10. Verify the query UI has exemplar display enabled.

Do not conclude the trace sampler dropped a trace merely because a single metric datapoint lacks an exemplar. The reservoir may simply not have picked that measurement even if it was eligible.

## 19. Diagnosing Low or Inaccurate Derived Metrics

When calls or duration from the Span Metrics connector do not match request counts:

1. Compare source request counts with created server spans.
2. Inspect the head sampler and span export rate from the Java SDK.
3. Check Collector filters ahead of the connector.
4. Check whether the connector sits before or after tail sampling.
5. Verify dimensions are not splitting a single operation into unintended series.
6. Verify sampling thresholds are preserved in `tracestate`.
7. If `enable_metrics_sampling_method` is enabled, distinguish `sampling.method` `counted` vs. `extrapolated`.
8. Verify the connector version supports sampling extrapolation.
9. Compare connector metrics against a direct Counter or independent business data.
10. Check exporters, partial success, and dropped telemetry.

If direct Counters are accurate while span-derived calls are low, the cause usually lies in sampling, instrumentation, or the traces pipeline. If both are low, inspect business code, metrics exporters, and the backend.

## 20. Designing Correlation by Goal

| Goal | Suitable design |
|---|---|
| Request rate and latency representing all traffic | Direct metrics or span metrics with valid extrapolation |
| Navigating from metrics to sample traces | Exemplars with `TraceBased` and backend support |
| Retaining error/high-latency traces | Tail sampling, while explicitly choosing whether the connector sits before or after the sampler |
| Counting business events | Direct Counter recorded at confirmed business checkpoints |
| Observing dependency calls | Span-derived metrics from client/server spans |
| Keeping logs linked to traces | Log inside Context and align trace retention policy |
| Reducing trace cost without skewing business counts | Sample traces while keeping direct metrics independent |

A system can combine direct metrics for aggregate numbers, exemplars to open representative traces, and sampling to control trace cost. Clearly document which metrics are full counts, which are derived from sampled traces, and which are extrapolated.

## 21. Testing Sampling and Exemplars

Test across the following matrix:

| Case | Trace | Direct metric | Exemplar under `TraceBased` |
|---|---|---|---|
| Sampled span, reservoir selects measurement | Exported | Recorded | May appear |
| Sampled span, reservoir skips measurement | Exported | Recorded | Does not appear |
| Unsampled span | Not exported from SDK | Recorded | Ineligible |
| No current span | No corresponding trace context | Recorded | No trace link |
| `AlwaysOn` with unsampled span | Not exported from SDK | Recorded | Eligible, though trace may not be queryable |
| `AlwaysOff` | Per sampler | Recorded | Does not appear |

With the Span Metrics connector, also test:

- Head sampling in the SDK at a known ratio.
- Connector placed before vs. after tail sampling.
- `tracestate` with and without a valid sampling threshold.
- Exemplars enabled vs. disabled.
- Different flush intervals.
- Backends with and without exemplar support.
- Connector counts compared against a direct Counter baseline.

Tests should verify measurement counts, exemplar counts, and whether traces can actually be opened. Those three outcomes can differ.

## 22. Operational Principles

Trace sampling reduces the volume of spans processed and exported. Direct metrics continue recording measurements per application code and the Metrics SDK; the default exemplar filter considers only measurements in sampled span contexts. The reservoir further selects a subset, so not every measurement gets an exemplar.

Span-derived metrics reflect only the spans received by the connector. Head sampling in the SDK shrinks the input population; tail sampling in the Collector alters the population depending on connector placement. With compatible samplers and valid sampling thresholds in `tracestate`, extrapolation-capable versions of the Span Metrics connector can adjust certain metrics; do not generalize this assumption to all samplers or policies.

When designing, decide whether a metric must represent all traffic or only retained traces; choose an exemplar filter aligned with correlation goals; propagate trace context across async boundaries; avoid trace ID as a metric label; and verify that exemplars actually open traces after downstream sampling policies.

## References

- [OpenTelemetry Metrics SDK — Exemplars and Exemplar Filters](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Java — SDK Configuration](https://opentelemetry.io/docs/languages/java/configuration/)
- [OpenTelemetry Concepts — Sampling](https://opentelemetry.io/docs/concepts/sampling/)
- [OpenTelemetry Collector Contrib — Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [OpenTelemetry Trace SDK — Sampling](https://opentelemetry.io/docs/specs/otel/trace/sdk/)
- [OpenTelemetry Trace State Probability Sampling](https://opentelemetry.io/docs/specs/otel/trace/tracestate-probability-sampling/)

## Conclusion

Trace sampling does not automatically discard direct metric measurements, yet it affects exemplar generation under the default `TraceBased` filter. Exemplars are stored only when a measurement is eligible and picked by the reservoir; `AlwaysOn` can create links to unexported traces. Span-derived metrics depend on the span population reaching the Span Metrics connector, so head sampling and tail-sampling placement affect calls and duration. Some connector versions support extrapolation when valid sampling thresholds exist in `tracestate`. Clearly distinguish full-traffic metrics, sampled-span counts, and extrapolated metrics; verify both numeric accuracy and trace lookup from exemplars before relying on them for dashboards or SLOs.