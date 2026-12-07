# Exemplars and Their Relationship with Measurement Context

## Learning Objectives

After this lesson, learners can:

- Explain what an exemplar is and why it links a metric measurement to a trace.
- Distinguish exemplars from aggregated data points, span events, and span links.
- Describe the role of Context at the moment a measurement is recorded.
- Use the current Context or pass an explicit Context when recording Counters and Histograms in Java.
- Explain how exemplar filters and reservoirs decide which measurements are kept as samples.
- Recognize the effects of head sampling, the sampled flag, and asynchronous instruments on exemplars.
- Verify the metric-to-trace flow in Java/Spring Boot applications and the OpenTelemetry Collector.
- Protect sensitive data, cardinality, and cost when using exemplars.

## 1. What Problem Do Exemplars Solve?

Metrics are typically aggregated to describe system behavior over time. For example, a Histogram can show request latency across buckets, while a Counter tracks total processed requests. Aggregated data is great for building dashboards and alerts, but usually does not reveal which specific request produced a given measurement.

When a latency bucket spikes unexpectedly, an operator may want to open a representative trace to inspect which services the request traversed, which span was slow, and which dependency caused the delay.

An **exemplar** is a sample measurement attached to metric data. An exemplar can include the measurement value, recording timestamp, filtered attributes, and a SpanContext if available. With trace ID and span ID, observability systems can link a metric point directly to its corresponding trace.

For example, a Histogram measuring HTTP processing time aggregates latencies across many requests. An exemplar can capture a 1.8-second latency sample along with that request's trace context. When inspecting the high-latency bucket, backends supporting exemplars can provide a link to open the matching trace.

~~~text
Multiple requests
  |  12 ms, 35 ms, 48 ms, 1800 ms, ...
  v
Histogram aggregation
  |
  +--> count, sum, bucket counts
  |
  +--> exemplar: value=1800 ms
                     |
                     +--> trace_id
                     +--> span_id
                              |
                              v
                         Corresponding trace
~~~

Exemplars bridge the gap from "which metric is anomalous?" to "how did a representative operation execute?". They add investigative depth to metrics without turning metrics into a per-request log.

## 2. How Exemplars Differ from Metric Data Points

A metric data point is the aggregation output grouped by instrument, attributes, time, and temporality. An exemplar is an individual measurement sample retained alongside the data point to provide extra context.

| Component | Role | Example |
|---|---|---|
| Metric instrument | Records measurements | Request duration Histogram |
| Datapoint | Exported aggregated value | Count, sum, bucket counts |
| Exemplar | Selected measurement sample | A latency value with trace context |
| Span | Describes an operation with start/end times | GET /orders |
| Span event | Event occurring within a span's lifetime | cache miss |
| Span link | Links a span to another SpanContext | Batch span referencing multiple producers |

An exemplar does not replace a data point and does not create a new time series. Nor is it a span event. Exemplars belong to metric data; span events belong to trace data.

A data point may have no exemplars. Nor is a data point guaranteed to retain every recorded measurement. The SDK uses filtering and reservoirs to bound how many exemplars are kept.

## 3. Contents of an Exemplar

According to the OpenTelemetry data model, an exemplar can contain:

- **Measurement value:** numeric value of the selected measurement.
- **Timestamp:** time when the measurement was recorded.
- **Filtered attributes:** measurement attributes dropped from the data point's attributes under cardinality limits; an exemplar may preserve some of these attributes for extra context.
- **SpanContext:** trace ID and span ID when the Context at recording time contains a valid span context.

SpanContext connects the exemplar to a trace. Without a Context containing a valid span, an exemplar can still store the value and timestamp without trace ID/span ID.

Filtered attributes are not a way to retain arbitrary high-cardinality data. They are supplementary data bounded by SDK rules. Do not put user ID, order ID, tokens, or payloads into measurements expecting exemplars to keep them safe.

Not every backend displays all exemplar fields identically. Being able to click from a data point to a trace also depends on exporter, Collector, backend, and trace storage configuration.

## 4. Context Is Captured at Measurement Recording Time

Exemplars relate directly to the Context active when the instrument records a measurement. If a request span is active, the SDK can extract SpanContext from that Context and attach it to a selected exemplar.

For example, an incoming Spring Boot request creates a server span. While that span is the current Context, the application records processing time to a Histogram. The measurement carries the request's trace context.

~~~text
HTTP request
   |
   v
Server span is activated
   |
   | Context.current() contains span
   v
Histogram.record(duration, attributes, Context.current())
   |
   v
SDK aggregation + exemplar filter/reservoir
   |
   v
Datapoint may include exemplar and SpanContext
~~~

If a measurement is recorded outside the request's Context scope, the exemplar cannot automatically know which request generated the value. Storing a trace ID in a global variable or attaching it manually cannot replace having the proper active Context at measurement time.

This is especially important for executors, callbacks, and asynchronous flows. When work hops to another thread, Context must be propagated and activated properly. Otherwise, the metric is still recorded, but exemplars may lack links or attach to an unrelated context.

## 5. Recording Measurements with Current Context in Java

The OpenTelemetry Java API provides measurement recording overloads that accept Context. When no Context is passed explicitly, standard overloads use the current Context per API rules.

Example with Histogram:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Histogram;
import io.opentelemetry.context.Context;

public class OrderControllerMetrics {
    private static final Attributes ATTRIBUTES =
        Attributes.of(
            AttributeKey.stringKey("http.request.method"), "GET",
            AttributeKey.stringKey("http.route"), "/orders/{orderId}"
        );

    private final Histogram requestDuration;

    public OrderControllerMetrics(Histogram requestDuration) {
        this.requestDuration = requestDuration;
    }

    public OrderView handle(String orderId) {
        long startNanos = System.nanoTime();

        try {
            return loadOrder(orderId);
        } finally {
            double durationMillis =
                (System.nanoTime() - startNanos) / 1_000_000.0;

            requestDuration.record(
                durationMillis,
                ATTRIBUTES,
                Context.current()
            );
        }
    }

    private OrderView loadOrder(String orderId) {
        // Read and transform order data.
        return orderRepositoryLoad(orderId);
    }

    private OrderView orderRepositoryLoad(String orderId) {
        // Illustrative application repository call.
        return null;
    }
}
~~~

This example shows a method called within the scope of an HTTP server span created by the Java agent or Spring instrumentation. Do not create a duplicate server span for the same request. The measurement is recorded in `finally` while the request Context is still active; if called outside an instrumented request scope, Context may not contain a valid span.

If application code creates spans manually, place the recording call inside that span's `Scope` and before the `Scope` closes. Recording after the `Scope` closes may revert `Context.current()` to a parent span or root Context, detaching the exemplar from the intended span.

For synchronous requests, prefer the active span managed by instrumentation if available. Route names should be normalized; never use URLs containing specific order IDs as span names or metric attributes.

## 6. Passing Explicit Context When Recording Measurements

When code cannot rely on the current Context or needs to clarify which operation a Context belongs to, pass Context directly to the measurement API.

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Histogram;

public void recordDuration(
        Histogram histogram,
        Context requestContext,
        Attributes attributes,
        double durationMillis) {
    histogram.record(durationMillis, attributes, requestContext);
}
~~~

On the caller side, `requestContext` must be a Context captured from the operation to correlate. Do not fabricate a new Context merely to inject a fake trace ID. Use a Context carrying a real OpenTelemetry-managed span context.

Context can also be passed explicitly to Counter:

~~~java
requestCounter.add(1, REQUEST_ATTRIBUTES, requestContext);
~~~

When recording measurements across multiple layers, passing Context explicitly gives precise control over context provenance. However, there is no need to add Context parameters to every function signature if those layers do not need it. You can activate Context via `Scope` at an appropriate boundary so inner instruments read `Context.current()`.

## 7. Exemplar Filter and Reservoir

Not every measurement is kept as an exemplar. The SDK relies on two key concepts:

- **Exemplar filter:** decides whether a measurement is eligible to be considered as an exemplar.
- **Exemplar reservoir:** retains a subset of measurement samples during aggregation according to SDK strategy and limits.

Filter and reservoir solve two distinct problems. The filter governs eligibility criteria; the reservoir caps how many samples are stored.

Common filters in the OpenTelemetry SDK:

| Filter | General meaning |
|---|---|
| `always_on` | Allows every eligible measurement to be considered |
| `always_off` | Disables exemplar collection |
| `trace_based` | Prefers measurements associated with a Context that has a sampled span context |

Exact configuration names and defaults must be verified against the SDK or Java agent in use. With a trace-based filter, measurements tied to sampled traces are good candidates for creating navigable links. If a trace was dropped by a head sampler, exemplars should not be treated as a way to resurrect dropped traces.

Reservoirs bound the number of retained exemplars. Reservoir strategies, sample counts, and allocation per instrument or bucket depend on the SDK, aggregation, and version. Never assume every request or every bucket always carries an exemplar.

### 7.1. Why is a reservoir needed?

An application can record thousands or millions of measurements in a window. Keeping all of them as exemplars would balloon data volume and defeat the efficiency of metrics.

The reservoir selects representative samples to attach to data points. The metric still preserves aggregations like count, sum, and bucket counts; exemplars simply add a few concrete measurements with context.

## 8. Relationship Between Exemplars and Head Sampling

Head sampling decides whether to record a trace when a span is created. If the sampler chooses `DROP`, the span is non-recording and the trace context generally lacks the sampled flag. A trace-based exemplar filter typically does not select that measurement as a trace-linked exemplar.

If the sampler chooses `RECORD_AND_SAMPLE`, the span is recording and the sampled flag is set. Measurements recorded in that span's Context are eligible for consideration by a trace-based filter.

If the sampler chooses `RECORD_ONLY`, the span is recording without the sampled flag. The measurement is still recorded into aggregation, though a trace-based filter typically skips it because the Context is not sampled. Exact behavior also depends on the configured filter.

| Sampler decision | Span recording | Sampled flag | Likelihood of selection by trace-based exemplar filter |
|---|---:|---:|---|
| `DROP` | No | No | Usually no |
| `RECORD_ONLY` | Yes | No | Usually no |
| `RECORD_AND_SAMPLE` | Yes | Yes | Possible, if the reservoir retains the sample |

This indicates eligibility, not a guarantee that an exemplar will appear. The reservoir may select another measurement, or a data point may have no exemplar in that collection cycle.

### 8.1. Exemplars do not replace sampling

Exemplars do not bring back `DROP`ped traces. They only reference the SpanContext of a selected measurement. If a trace is never exported or is dropped in the pipeline, clicking the link may fail to open a trace even though the exemplar remains in the metric.

To investigate rare requests or critical errors, design appropriate head sampling, tail sampling, and Collector pipelines. An exemplar is an entry point from metrics into traces, not a mechanism to store all traces.

## 9. Exemplars and Asynchronous Instruments

Asynchronous instruments like `ObservableGauge` typically read state at collection time via callbacks. Callbacks are not tied to any specific request and may execute on an SDK collection thread.

For example, queue depth is read from a snapshot in a callback. That value reflects queue state at collection time, not a single request that produced the queue depth. Therefore, there is usually no meaningful trace context to link an exemplar to a single request.

Do not grab the latest request's Context, store a global Context, or inject arbitrary trace IDs into callbacks just to produce exemplars. That creates misleading links and leaks context across requests.

Exemplars make the most sense for synchronous measurements recorded at the point an operation executes—such as request duration, database call duration, or retry attempts within an active span. For asynchronous measurements, use Context only if a genuine, semantically accurate operation is being measured; never fabricate causality.

## 10. Example Combining Histogram, Span, and Context in Spring Boot

In a Java/Spring Boot application, you can register a Histogram once in a metrics bean and record durations during request handling. When server instrumentation creates a span, `Span.current()` and `Context.current()` access the active context.

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Histogram;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.context.Context;
import io.opentelemetry.api.trace.Span;
import org.springframework.stereotype.Component;

@Component
public class RequestMetrics {
    private static final Attributes ORDER_ROUTE =
        Attributes.of(
            AttributeKey.stringKey("http.request.method"), "GET",
            AttributeKey.stringKey("http.route"), "/orders/{orderId}"
        );

    private final Histogram duration;

    public RequestMetrics(Meter meter) {
        this.duration = meter.histogramBuilder("app.request.duration")
            .setUnit("ms")
            .setDescription("Duration of application request handling")
            .build();
    }

    public void record(double durationMillis) {
        Context context = Context.current();
        Span currentSpan = Span.current();

        if (currentSpan.getSpanContext().isValid()) {
            duration.record(durationMillis, ORDER_ROUTE, context);
        } else {
            duration.record(durationMillis, ORDER_ROUTE);
        }
    }
}
~~~

This snippet is an abbreviated example; `Meter` is injected from OpenTelemetry. In production, do not create a Histogram per request. Instruments must be registered once and reused. Checking for a valid `SpanContext` distinguishes measurements recorded with trace context from those without an active span.

To use a trace-based exemplar filter, verify the sampled flag on the active span and filter configuration in the SDK. This code does not guarantee every `record` call produces an exemplar, because the reservoir decides which samples to keep.

## 11. Context in Asynchronous Tasks

If a request submits a task to an executor and records metrics on a worker thread, Context must be captured at submission time and activated when the task runs.

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span child = tracer.spanBuilder("order.background-enrichment")
        .setParent(captured)
        .startSpan();

    try (Scope scope = child.makeCurrent()) {
        long duration = performEnrichment();
        enrichmentDuration.record(
            duration,
            ENRICHMENT_ATTRIBUTES,
            Context.current()
        );
    } finally {
        child.end();
    }
}));
~~~

In this example, Context is captured from the request and activated inside the task. A new child span is created to represent the background work; the measurement is recorded while that child span is active so exemplars can link to the enrichment operation.

If background work runs after the request has already finished and has an independent lifecycle, consider starting a new trace linked back to the original context via a span link. Do not keep a finished request span as the active parent for a long-running job solely so exemplars have a trace ID.

## 12. Passing Exemplars Through SDK, Exporter, and Collector

Exemplars are created in the metrics SDK and travel with metric data when exported. They are not a separate signal like traces, metrics, or logs.

~~~text
Java/Spring Boot
  |
  | Histogram.record(value, attributes, Context)
  v
Meter SDK
  | aggregation
  | exemplar filter
  | exemplar reservoir
  v
MetricData may contain exemplar
  |
  | OTLP metric exporter
  v
OpenTelemetry Collector
  |
  | processors / exporters
  v
Metrics backend
  |
  | exemplar points to trace ID + span ID
  v
Trace backend
~~~

For end-to-end linking to work:

1. The application records measurements in the proper Context.
2. SDK filter and reservoir retain exemplars.
3. Metric exporter carries exemplars in OTLP.
4. Collector receives and forwards metrics without stripping exemplars.
5. Metrics backend supports storing and displaying exemplars.
6. The corresponding trace is also exported and stored in a queryable trace backend.

If the metrics backend and trace backend are separate systems, the UI must be configured to open traces by trace ID/span ID or via a trace URL template. Having exemplars in metrics alone does not guarantee UI navigation works.

## 13. Configuring and Testing Exemplars in Java

The Java SDK can configure the exemplar filter when building `SdkMeterProvider`. Illustrative example:

~~~java
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.ExemplarFilter;

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setExemplarFilter(ExemplarFilter.traceBased())
    .build();
~~~

Package names and configuration options may vary across SDK versions; check the exact dependency version in your project. If a Java agent or Spring Boot starter manages the SDK, configure the exemplar filter through that integration's autoconfigure mechanism rather than creating a second `MeterProvider`.

Some Java autoconfigure releases support the `OTEL_METRICS_EXEMPLAR_FILTER` configuration variable with values such as `always_on`, `always_off`, and `trace_based`. Verify defaults and support in your exact agent/SDK version. Do not assume the setting takes effect if the SDK is constructed manually without reading autoconfigure properties.

### 13.1. Testing exemplars

A useful test should:

1. Initialize the SDK with a test metric reader and exporter or reader capable of reading `MetricData`.
2. Create a span with a sampled context using a deterministic sampler.
3. Activate the span with `Scope`.
4. Record a measurement with a recognizable value.
5. Explicitly collect metrics.
6. Verify the data point includes an exemplar if filter and reservoir select that measurement.
7. Verify the exemplar carries the trace ID/span ID matching the created span.
8. Also record measurements without a span or with an unsampled parent to verify the filter works properly.
9. Verify data point aggregation remains accurate even if no exemplar appears.

Do not write tests assuming every `record` call yields an exemplar. Reservoirs can select another sample or retain none in a given collection. For stable tests, use SDK testing filter/reservoir configurations and assert behavior per your SDK version's contract.

## 14. Diagnosing Missing Exemplars or Broken Trace Links

| Symptom | Possible cause | What to check |
|---|---|---|
| Metric has data points, but no exemplars | Filter excluded measurements or reservoir selected none | Check filter, reservoir, and instrument type |
| Exemplar has a value, but lacks trace ID/span ID | Measurement recorded outside a Context with a valid span | Inspect Context at recording time |
| Exemplar not selected despite recording span | Trace-based filter saw `sampled` flag false | Check sampler decision and `SpanContext.isSampled()` |
| Exemplar has trace ID, but trace cannot be found | Trace was dropped, exporter failed, or backend did not store trace | Check trace pipeline independently from metric pipeline |
| Exemplar disappears after Collector | Processor/exporter or backend dropped exemplar fields | Inspect OTLP payload and pipeline configuration |
| Link opens the wrong trace | Context leaked across threads or was captured at the wrong time | Inspect `Scope` and async propagation |
| Exemplar not shown on dashboard | Backend/UI lacks support or exemplars are disabled | Check backend capabilities and trace URL mapping |
| Exemplar exists, but should not be linked | Stale Context or finished request span | Re-establish work and Context boundaries |

When diagnosing, separate three questions:

- Did the SDK generate the exemplar?
- Did the export pipeline preserve the exemplar?
- Can the backend access the corresponding trace?

These three stages can fail independently. Do not adjust sampling or inject Context manually before pinpointing the failing stage.

## 15. Data Protection and Cardinality

Exemplars can retain trace ID, span ID, and filtered attributes. These fields assist investigations, but must still comply with data governance policies.

Principles:

- Never record tokens, passwords, session cookies, or payment data into metric attributes.
- Do not use request ID, user ID, or order ID as metric dimensions.
- Never use exemplars as storage for payloads or personal information.
- Control baggage and span attributes before exporting.
- Bound exemplar volume using appropriate filters and reservoirs.
- Review who has access to both metrics and trace backends, because exemplars can navigate directly to detailed trace data.
- Align retention and access controls across metrics and traces when investigative linking is enabled.

Trace ID and span ID are technical identifiers, yet linking to a trace can expose detailed request data. Enforce backend access control and avoid exposing trace links containing internal identifiers publicly.

## 16. Common Design Pitfalls

| Pitfall | Consequence | Improvement |
|---|---|---|
| Recording metrics after `Scope` closes | Exemplar missing or attached to wrong Context | Record measurements within the intended Context scope |
| Using a global Context across requests | Exemplars point to wrong traces | Capture Context per operation |
| Assuming every measurement gets an exemplar | Tests and dashboards expect wrong guarantees | Understand filter and reservoir as sampling mechanisms |
| Assuming `sampled` flag guarantees trace storage | Exemplar link points to a non-existent trace | Verify trace exporter and backend |
| Using exemplars to replace tracing | Loses detailed spans and dependency graphs | Use exemplars as entry points into traces |
| Manually adding `trace_id` as a metric attribute | Causes massive cardinality | Use exemplars and Context propagation |
| Using stale request Context in async callbacks | Incorrect links or context leaks | Capture and activate Context per lifecycle |
| Attaching arbitrary Context to ObservableGauge | Implies false causality | Let callbacks read current system state |
| Enabling `always_on` filter without cost evaluation | Unexpected growth in exemplars and linked data | Choose filters aligned with goals and policies |

## 17. Principles for Java/Spring Boot

Exemplars are most valuable when metrics are recorded during a concrete operation with a valid trace Context. For request duration, database calls, or dependency calls, record Histograms/Counters while the corresponding span is active or pass Context explicitly to the measurement API. The SDK can select exemplars from eligible measurements according to its filter and reservoir.

Distinguish the `sampled` flag from whether a span was actually exported. A trace-based exemplar filter prefers contexts with the sampled flag, though the reservoir still decides whether to retain a sample. Nor do exemplars guarantee the backend holds the matching trace; verify metric and trace pipelines separately.

In Spring Boot, prefer Context managed by the Java agent or instrumentation. When offloading to executors, capture Context and create child spans for async work. Never reuse stale or global Contexts to fabricate links. For ObservableGauge, callbacks typically measure system state rather than a single request, so avoid attaching arbitrary request Contexts.

## References

- [OpenTelemetry Metrics API — Exemplars](https://opentelemetry.io/docs/specs/otel/metrics/api/#exemplars)
- [OpenTelemetry Metrics SDK — Exemplar](https://opentelemetry.io/docs/specs/otel/metrics/sdk/#exemplar)
- [OpenTelemetry Java — Metrics API](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry Protocol — Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)

## Conclusion

An exemplar is a measurement sample kept alongside a metric data point to link aggregated data to a specific trace. The Context active when recording a measurement determines which SpanContext can be attached to the exemplar. Exemplar filters define eligible measurements, while reservoirs bound retained samples. In Java/Spring Boot, record metrics in the right Context, pass Context explicitly when needed, manage propagation across executors, and test metric and trace pipelines independently. Exemplars open an investigative path from metrics to traces, without replacing tracing, sampling, or export mechanisms.
