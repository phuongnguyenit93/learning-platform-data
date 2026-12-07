# Exemplars: Connecting Metric Measurements to Representative Traces

An exemplar is a sample measurement retained alongside a metric datapoint to link that measurement to the trace that produced it. Rather than adding `trace_id` and `span_id` to every metric series, the SDK can select a few representative measurements and store their trace/span context directly inside exemplars. When viewing a metric on a dashboard, operators can navigate from a latency bucket or anomalous datapoint to the corresponding trace to inspect the exact request, spans, and errors.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications produce traces and metrics with unified context and send them via OTLP to the Collector and backends. This lesson explains the exemplar data model, reservoirs, and filters; how to record histograms while a span is current in Java; the path through the SDK, Collector, and metrics backend; how to configure dashboard links; and limitations imposed by sampling, cardinality, privacy, and exporter support.

## 1. What Problem Do Exemplars Solve?

Metrics show overall trends: latency increasing, error counts rising, or throughput dropping. Traces show the details of an individual request: which services participated, which span was slow, and where an error occurred. Exemplars bridge these two perspectives.

For example, the `checkout.operation.duration` histogram shows a spike in the 0.5–1 second bucket. The metric reveals that many operations are slow, but does not tell you which specific request produced a measurement in that bucket. An exemplar can hold a representative measurement together with its `trace_id` and `span_id`. The dashboard uses the trace ID to open the trace backend, where operators can inspect the full execution flow of that request.

```mermaid
flowchart TD
    A[Request enters Spring Boot] --> B[Current trace/span context]
    B --> C[Record histogram measurement]
    C --> D[SDK exemplar filter and reservoir]
    D --> E[Metric datapoint + exemplar]
    B --> F[Trace exporter]
    E --> G[Metrics exporter]
    F --> H[Trace backend]
    G --> I[Metrics backend]
    I --> J[Dashboard shows exemplar]
    J --> H
```

An exemplar does not replace traces or metrics. It holds a reference link from a datapoint to a sample trace, enabling deep investigation without turning trace ID into a dimension on every time series.

## 2. What Information Does an Exemplar Contain?

Conceptually, an exemplar can contain:

| Field | Meaning |
|---|---|
| `time_unix_nano` | Timestamp when the measurement was recorded |
| `as_double` or `as_int` | Value of the selected measurement |
| `trace_id` | Trace ID associated with the measurement, if present |
| `span_id` | Span ID associated with the measurement, if present |
| `filtered_attributes` | Selected measurement attributes retained in the exemplar per the filter/reservoir |

Exemplars are attached to datapoints of supported metric aggregations, such as histograms or number datapoints. The SDK does not need to keep every `record()` call; a reservoir selects a subset of representative measurements depending on configuration/implementation. Thus a datapoint may have far fewer exemplars than the total number of measured requests.

Exemplars are typically most valuable for latency histograms or distributions, where operators want to pick a representative request in a problematic bucket. Exemplar support for specific metric types, exporters, protocols, and backends should be verified for your exact versions.

## 3. Why Not Add `trace_id` as a Metric Attribute?

If every request adds `trace_id` or `span_id` to metric attributes, nearly every request creates a new label combination. Cardinality explodes, forcing the backend to create millions of time series and degrading aggregation efficiency.

Comparison:

| Linking approach | Impact |
|---|---|
| `trace_id` as a metric attribute/label | Creates an ultra-high-cardinality dimension, hard to aggregate and resource-intensive |
| `trace_id` inside an exemplar | Only selected representative measurements carry trace context; metric series retain stable dimensions |

Metric attributes should describe operation groupings with bounded cardinality, such as HTTP method, route template, status class, or operation type. Trace ID and span ID belong in exemplar context rather than series labels.

## 4. Reservoir and Exemplar Filter

The SDK must decide which measurements become exemplars. Two key concepts are the reservoir and the filter:

- **Reservoir** determines how representative measurements are selected and retained within an aggregation/window or bucket.
- **Exemplar filter** determines which measurements are eligible to be considered for storage as exemplars.

A reservoir does not store every request. A histogram may receive thousands of measurements while retaining only a limited number of exemplars. The exact selection behavior depends on the SDK, aggregation, and reservoir configuration; do not assume every version uses the same algorithm or retains the same number of exemplars.

### 4.1. Common Filters

The OpenTelemetry SDK defines common filter modes:

| Filter | General behavior | When appropriate |
|---|---|---|
| `trace_based` | Only selects measurements with a valid, sampled current span context | When exemplars should link to traces likely to be exported |
| `always_on` | Allows selecting exemplars without requiring a sampled trace context | When exemplar measurements are needed even without trace context; trace links may not exist |
| `always_off` | Does not record exemplars | To disable exemplars for lower overhead or when the backend lacks support |

In the Java SDK/autoconfigure, the filter can typically be configured with a property similar to:

```properties
otel.metrics.exemplar.filter=trace_based
```

Property names, defaults, and configurability depend on the Java SDK/agent version. Check the documentation for your exact version before deploying. `trace_based` is usually the right choice when the primary goal is jumping from metrics to traces.

### 4.2. Conditions for `trace_based` to Create Useful Links

For an exemplar to carry useful trace context:

1. The measurement must be recorded while the corresponding span is the current span or with Context passed explicitly.
2. The span context must be valid and marked sampled per the filter.
3. The SDK must support exemplars for the instrument/aggregation in use.
4. The metric exporter must transmit exemplars in the format being used.
5. The Collector and intermediate processors/exporters must preserve exemplars.
6. The metrics backend must store exemplars and the trace backend must retain the corresponding trace.

If any link in this chain is missing, metrics may still appear normally, while clicking an exemplar may find no trace to display.

## 5. Recording Measurements While a Span Is Current in Java

The OpenTelemetry Java API can automatically read `Context.current()` when recording a measurement. For clarity and to avoid relying on ThreadLocal in examples, Context can be passed explicitly if the instrument overload in your API version supports it.

Example creating a histogram for an operation's duration in a Spring Boot library/application:

```java
public final class CheckoutMetrics {
    private final Tracer tracer;
    private final DoubleHistogram duration;

    public CheckoutMetrics(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.checkout.instrumentation",
            "1.0.0"
        );

        Meter meter = openTelemetry.getMeter(
            "com.example.checkout.instrumentation",
            "1.0.0"
        );

        this.duration = meter.histogramBuilder("checkout.operation.duration")
            .setDescription("Duration of checkout operation processing")
            .setUnit("s")
            .build();
    }

    public CheckoutResult process(CheckoutRequest request) {
        Span span = tracer.spanBuilder("checkout.process")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();
        long startedAt = System.nanoTime();

        try (Scope scope = span.makeCurrent()) {
            try {
                return performCheckout(request);
            } catch (RuntimeException error) {
                span.recordException(error);
                span.setStatus(StatusCode.ERROR, "Checkout failed");
                throw error;
            } finally {
                double elapsedSeconds =
                    (System.nanoTime() - startedAt) / 1_000_000_000.0;

                Attributes attributes = Attributes.of(
                    AttributeKey.stringKey("checkout.operation"), "process"
                );

                duration.record(elapsedSeconds, attributes, Context.current());
            }
        } finally {
            span.end();
        }
    }

    private CheckoutResult performCheckout(CheckoutRequest request) {
        // Checkout business logic.
        return new CheckoutResult();
    }
}
```

In this example:

- The `checkout.process` span is created and made current with `makeCurrent()`.
- The histogram records duration while the Scope is still open.
- `Context.current()` contains the span context at record time, allowing the SDK to select the measurement as an exemplar according to the filter.
- The span ends after the metric measurement has been recorded.
- The attribute `checkout.operation=process` has a small value set and contains no request ID or trace ID.

If the `record(value, attributes, context)` overload is unavailable in your project's API version, record the measurement while the Scope is open using the `record(value, attributes)` overload. The SDK will then read the current context according to its implementation mechanism.

### 5.1. Do Not Record Measurements After Closing the Scope

An example that easily breaks correlation:

```java
Span span = tracer.spanBuilder("checkout.process").startSpan();
try (Scope scope = span.makeCurrent()) {
    performCheckout(request);
} finally {
    span.end();
}

duration.record(elapsedSeconds);
```

At the time `duration.record()` runs, the span is no longer the current span. Under the `trace_based` filter, the SDK cannot find a sampled span context to attach to an exemplar. Record measurements inside the Scope or pass a captured Context explicitly.

## 6. Context Across Asynchronous Boundaries

In Java, the current Context is typically stored and restored per execution thread. If an operation moves to an executor, `CompletableFuture`, `@Async`, or Reactor scheduler, Context may not automatically cross every boundary.

With an executor, you can capture and wrap the task:

```java
Context captured = Context.current();
executor.execute(captured.wrap(() -> {
    long startedAt = System.nanoTime();
    worker.process();
    duration.record(
        (System.nanoTime() - startedAt) / 1_000_000_000.0,
        Attributes.empty(),
        Context.current()
    );
}));
```

If Context is not propagated, spans and exemplars can become detached from the original request. With Reactor, use integrations compatible with Reactor Context rather than assuming `ThreadLocal` always survives scheduler thread switches. Avoid capturing a request Context into a singleton field and reusing it for other requests.

## 7. Histograms Are the Right Starting Point for Latency Exemplars

Histograms aggregate measurement distributions into buckets. When a bucket exhibits unusual latency, exemplars let you pick a representative request in that range.

Example metric:

```text
checkout.operation.duration
  unit: s
  attributes:
    checkout.operation = process
```

A histogram datapoint can hold count, sum, bucket counts, and a few exemplars. Each exemplar stores the duration value and trace/span context of a selected measurement.

Useful scenarios:

- p95/p99 latency spikes: open an exemplar in a high-latency bucket.
- Error rate spikes: pick an exemplar carrying trace context near the error time if the instrument/aggregation recorded a corresponding measurement.
- A specific route is slow: filter the metric by route template, then open an exemplar.
- A service version shows a regression: filter by `service.version`, then inspect representative traces.

Not all metric backends display exemplars the same way. Verify metric types, aggregations, exporter formats, and backend UI capabilities.

## 8. Path of an Exemplar Through the SDK, Collector, and Backend

For an exemplar to open a trace, data must be preserved across both the metrics path and the traces path.

```mermaid
flowchart TD
    A[Java request span] --> B[Histogram record with current Context]
    B --> C[SDK exemplar filter/reservoir]
    C --> D[OTLP metrics datapoint + exemplar]
    A --> E[OTLP trace export]
    D --> F[Collector metrics pipeline]
    E --> G[Collector traces pipeline]
    F --> H[Metrics exporter]
    G --> I[Trace exporter]
    H --> J[Metrics backend stores exemplar]
    I --> K[Trace backend stores trace]
    J --> L[Dashboard exemplar link]
    L --> K
```

Metrics and traces may pass through two independent pipelines in the Collector. Both must export successfully to their respective backends. The Collector cannot recreate trace context if the SDK did not record an exemplar; nor can it recover a trace that was dropped before reaching the Collector.

### 8.1. Example Collector Receiving and Exporting Both Signals

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 5s

exporters:
  otlp/traces-backend:
    endpoint: traces-backend:4317
  otlp/metrics-backend:
    endpoint: metrics-backend:4317

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/traces-backend]
    metrics:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/metrics-backend]
```

This is a minimal configuration illustrating the two export paths. In production, configure TLS/authentication, retry/queue settings, and confirm that the OTLP exporter/backend support exemplars. If transform or signal-conversion processors are added, verify with real data that they preserve exemplars.

## 9. Prometheus/OpenMetrics and Exemplars

In the Prometheus ecosystem, exemplars can be represented via the OpenMetrics format alongside metric samples. An exemplar typically carries the trace ID as a filtered attribute so the metrics system can construct a link to the trace backend.

Conceptual illustration:

```text
http_server_request_duration_seconds_bucket{le="1.0",route="/orders/{id}"} 42 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 0.82
```

Exact formatting and exemplar ingestion depend on the Prometheus/OpenMetrics exporter, scrape configuration, and backend version. Not every Prometheus exposition endpoint emits exemplars, and not every scraper retains them. After configuring, inspect the actual scrape response and confirm the metrics backend stores the exemplars.

If the Java SDK exports OTLP to the Collector, prefer an end-to-end OTLP path when the backend supports exemplars via OTLP. If converting through Prometheus exposition, verify that the conversion does not drop trace/span context.

## 10. How Sampling Affects Exemplars

The trace-based exemplar filter generally selects a measurement only when the current span context is sampled. This increases the likelihood that the exemplar's trace ID points to an exported trace, though you must still consider the entire sampling architecture.

### 10.1. Head Sampling in the SDK

If the SDK head sampler drops a trace before spans are exported, the span context will not be marked sampled. The `trace_based` filter normally will not select that measurement as an exemplar. This is sensible behavior when the goal is linking to queryable traces.

### 10.2. Tail Sampling in the Collector

If the SDK exports spans for the Collector to tail-sample, the SDK treats those spans as sampled and may create exemplars before the Collector makes its final decision. Later, the tail-sampling processor can drop the trace while the metrics exemplar is still exported. The result is an exemplar pointing to a trace that does not exist in the trace backend.

To reduce orphan exemplars:

- Align trace sampling and exemplar policies with operational goals.
- Consider head sampling if trace context must stay consistent from the SDK onward.
- When using tail sampling, accept that exemplars may point to dropped traces and mitigate via policy.
- Do not assume Collector tail sampling can automatically edit or delete corresponding exemplars in an independent metrics pipeline.
- Monitor the rate at which exemplars successfully resolve to traces.

There is no general mechanism for a metrics backend to know automatically that a trace was dropped by a tail sampler in another pipeline. This requires coordination between the two signal pipelines.

## 11. Attributes and Privacy in Exemplars

Exemplars can retain filtered attributes in addition to trace/span IDs. Include only useful and safe values in measurement attributes.

Prefer:

- Operation names with a small set of values.
- HTTP method and route template.
- Status class or operation type.
- Controlled categorical attributes.

Avoid:

- User ID, email, session ID, or sensitive tenant IDs.
- Request ID, order ID, or URLs containing unique identifiers.
- Access tokens, cookies, authorization headers, or business payloads.
- Attributes with unbounded cardinality.

Exemplars are not a way to bypass data-protection policies. Trace/span IDs can link to traces containing sensitive details; access to both the metrics and trace backends must be controlled accordingly.

## 12. An Exemplar Is Neither a Metric Dimension Nor a Span Event

| Concept | Purpose | Scope |
|---|---|---|
| Metric attribute | Splits metrics into series with stable dimensions | Datapoint/time series |
| Exemplar | Links a representative measurement to a trace context | One sample measurement inside a datapoint |
| Span event | Records an event occurring inside a span | Timeline of a single span |
| Span attribute | Describes an operation/span | One span |
| Trace link | Links a span to another span/trace | Relationship between spans |

If you need to inspect every invocation of a function, use spans/events or logs as appropriate. Exemplars are only selected samples and do not replace event logs or full traces.

## 13. Dashboards: From Metrics to Traces

For links to work in a dashboard:

1. The metrics backend must ingest and store exemplars.
2. The exemplar must carry a valid trace ID.
3. The trace backend must receive the corresponding trace and retain it for the investigation window.
4. The dashboard must know the trace datasource and how to map the trace ID from the exemplar.
5. Users need read permissions for both the metrics and trace datasources.

In Grafana or similar UIs, configure the exemplar link/trace datasource mapping using the field name stored by the backend, usually `trace_id`. Some backends use a different attribute name or format; inspect an actually stored exemplar before configuring the link.

If clicking an exemplar does not open a trace, check in order:

- Were exemplars exported by the SDK?
- Did exemplars survive the Collector pipeline?
- Did the metrics backend ingest exemplars?
- Is the Trace ID in the exemplar properly formatted and present in the trace backend?
- Did the trace backend retain the trace under the sampling policy?
- Does the dashboard link map the right field and datasource?

## 14. Testing Exemplars in Java

Unit/integration tests should verify both measurements and exemplar context:

1. Create an SDK metrics provider and a metric reader/exporter capable of inspecting exemplars.
2. Create a sampled span and make it current.
3. Record a histogram measurement inside the Scope.
4. Collect metrics after aggregation flushes/collects.
5. Verify the datapoint contains an exemplar with the expected trace ID/span ID.
6. Test recording outside a Scope or with an unsampled span to confirm filter behavior.
7. Test the OTLP path to the Collector/backend in a separate integration test.

The API for inspecting exemplars in tests depends on the Java SDK version and reader/exporter in use. Avoid asserting only the histogram count; an increasing count does not prove exemplars were generated or preserved through export.

### 14.1. Recommended Test Cases

| Case | Expected outcome with `trace_based` filter |
|---|---|
| Measurement inside a sampled current span | Eligible for selection as an exemplar by the reservoir |
| Measurement outside any span context | No trace-linked exemplar |
| Measurement inside an unsampled span | Not selected under `trace_based` filter |
| Span context propagated cleanly across executor | Can produce an exemplar linked to the original trace |
| Context lost when switching threads | Exemplar may lack trace context |
| Tail sampler drops trace after metric export | May produce an exemplar whose trace cannot be found |

"Eligible for selection" is an important distinction: reservoirs have finite capacity and do not guarantee that every eligible measurement becomes an exemplar.

## 15. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Histogram has data but no exemplars | Filter disabled, no current span, or instrument/SDK unsupported | Check exemplar filter and Context at record time |
| Exemplar has no trace ID | Measurement recorded outside span context or filter/format drops context | Record inside Scope and verify exporter |
| Trace ID present but clicking fails to open trace | Trace not exported, dropped by sampling, or wrong datasource link | Check trace backend and dashboard mapping |
| Only some metrics have exemplars | Reservoir samples measurements rather than keeping all | Check reservoir/aggregation; this can be normal behavior |
| Exemplars lost after Collector | Processor/conversion/exporter drops exemplars | Inspect each pipeline stage and use a supported OTLP path |
| Prometheus scrape has no exemplars | Endpoint does not emit OpenMetrics exemplars or scraper drops them | Check exposition format and backend support |
| Exemplar points to a tail-sampled-out trace | SDK marked sampled before tail-sampling decision | Adjust sampling architecture or accept orphan links |
| Metric cardinality spikes | Trace/span IDs added as metric attributes | Move IDs to exemplar context |
| Exemplar carries sensitive attributes | Measurement attributes include inappropriate data | Reduce attributes and apply redaction/access controls |

## 16. Exemplar Implementation Workflow for Spring Boot

1. Choose a metric meaningful for investigation, typically a duration or distribution histogram.
2. Create the instrument via the OpenTelemetry API and use low-cardinality metric attributes.
3. Ensure operations have a current span when measurements are recorded.
4. Configure an appropriate exemplar filter, typically `trace_based` when trace links are desired.
5. Verify SDK aggregation/reservoir generates exemplars for that metric type.
6. Enable an exporter path that supports exemplars, preferring OTLP if the entire backend supports it.
7. Verify Collector processors and exporters preserve exemplars.
8. Confirm the metrics backend ingests exemplars and the trace backend retains matching traces.
9. Configure dashboard links using the actual trace ID field name.
10. Verify sampling alignment, especially when tail sampling is used.
11. Test async Context propagation and trace retention.
12. Govern attributes, privacy, and cardinality.

## 17. Key Takeaways

- An exemplar is a sample measurement attached to a datapoint to link a metric to a representative trace.
- Exemplars can carry the measurement value, timestamp, filtered attributes, trace ID, and span ID.
- Reservoirs select a subset of measurements; exemplars are not created for every `record()` call.
- The `trace_based` filter is suitable when exemplars should link to sampled span contexts; `always_on` and `always_off` serve different needs.
- Record measurements while a span is current or pass Context explicitly so exemplars carry trace context.
- Never add trace ID/span ID to metric labels, as cardinality will explode.
- Latency histograms are an effective starting point for exemplar-based investigation.
- SDK, Collector, exporter, metrics backend, and trace backend must all preserve the data for links to work.
- Tail sampling can drop a trace after an exemplar was already created, resulting in broken trace links.
- Dashboards must map the exemplar trace ID to the right trace datasource.
- Exemplars do not replace spans, span events, logs, or trace links.
- Test exemplars end-to-end along with sampling and Context propagation; control sensitive data in attributes.