# Distinguishing Span-Derived Measurements from Directly Recorded Measurements

## Learning Objectives

After this lesson, learners can:

- Explain two ways to generate metrics: converting from traces/spans and recording directly via the OpenTelemetry Metrics API.
- Distinguish input data, measurement units, semantics, and lifecycles of both metric types.
- Describe how the Span Metrics connector links a traces pipeline to a metrics pipeline in the Collector.
- Configure an example that receives both direct metrics from Java/Spring Boot and metrics derived from spans.
- Evaluate the impact of sampling, filtering, tail sampling, and missing spans on trace-derived measurements.
- Choose the right Counter, Histogram, or Gauge when recording metrics directly.
- Design dimensions with appropriate cardinality and avoid duplicate measurements.
- Understand the role of exemplars in linking metrics to traces.
- Select the measurement approach suited to operational and business questions.

## 1. Two paths for creating metrics

In an OpenTelemetry system, metrics can come from multiple sources. For Java/Spring Boot applications, two common approaches are:

1. **Span-derived metrics:** the Collector reads spans in the traces pipeline and aggregates them into metrics, typically via the Span Metrics connector.
2. **Directly recorded metrics:** the application uses the OpenTelemetry Metrics API to record measurements into a Counter, Histogram, UpDownCounter, or Observable instrument.

Both approaches can coexist in a single system, but they answer different questions.

Span-derived metrics report what instrumentation captured in traces—such as HTTP client call counts, server request counts, and processing duration distributions by route. Directly recorded metrics describe what the application explicitly measures—such as orders created, order values, queued tasks, or how many times a business rule was applied.

~~~text
                         +--------------------------+
                         |  Java / Spring Boot      |
                         |                          |
                         |  Java agent / SDK        |
                         +-------------+------------+
                                       |
                         OTLP          |
                         +-------------+-------------+
                         |                           |
                    traces pipeline             metrics pipeline
                         |                           ^
                         v                           |
                  Span Metrics connector ------------+
                         |                  direct metrics
                         |                  from Metrics API
                         v                           |
                  metrics pipeline <----------------+
                         |
                         v
                  metrics backend
~~~

In the diagram, the Span Metrics connector converts trace data into metrics. The Metrics API generates metrics independently of whether a span is created. Both can ultimately be exported via OTLP to the same backend.

## 2. What are span-derived metrics?

A span describes an operation with a start time, end time, name, kind, status, and attributes. Upon receiving multiple spans with matching semantics, the Collector can aggregate them into measurements.

For example, each HTTP server span can provide:

- Operation name or route.
- Span kind, such as SERVER.
- Completion status.
- Duration.
- Resource attributes like service.name and deployment.environment.name.
- Span attributes like HTTP method, route, and status code.

From these spans, the Span Metrics connector typically creates aggregated metrics such as:

- **Calls:** counts spans matching a dimension group.
- **Duration:** records the distribution of span durations.

These metrics help answer:

- How many requests does a service receive over a period of time?
- Which routes have high latency?
- Are calls to a dependency increasing or decreasing?
- Is the request duration distribution abnormal?
- How is the count of failed operations changing, if error status is included in dimensions or appropriate aggregations?

These are measurements derived from the set of spans the Collector receives and processes. If no span represents an operation, the connector cannot know that operation occurred.

## 3. Span Metrics connector in the Collector

The Span Metrics connector is a Collector connector. It receives spans from a traces pipeline and emits metrics for a metrics pipeline to ingest. Because the connector participates on both sides, it serves as both an exporter of the traces pipeline and a receiver of the metrics pipeline.

Skeleton configuration example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

connectors:
  spanmetrics:
    namespace: span.metrics
    metrics_flush_interval: 15s
    dimensions:
      - name: http.request.method
      - name: http.route
    histogram:
      explicit:
        buckets: [2ms, 5ms, 10ms, 50ms, 100ms, 500ms, 1s, 5s]
    exemplars:
      enabled: true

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
      processors: []
      exporters: [spanmetrics, otlp/traces]

    metrics:
      receivers: [otlp, spanmetrics]
      processors: [batch]
      exporters: [otlp/metrics]
~~~

This is an illustrative configuration; verify the Span Metrics connector schema in the exact Collector distribution and version you run. The connector may reside in the Contrib distribution. Output metric names and default attributes should also be verified per version.

Processing flow:

1. The OTLP receiver ingests spans sent by the Java agent or SDK.
2. The traces pipeline forwards spans to the Span Metrics connector.
3. The connector groups spans by dimensions and updates aggregations.
4. The connector emits metrics into the metrics pipeline.
5. The metrics pipeline can further process them with processors and export to the backend.
6. The traces pipeline can simultaneously send spans to the traces backend.

A connector can act as an exporter and receiver in two different pipelines. If you declare the connector without referencing it on both sides, the conversion flow will not be wired completely.

## 4. Metrics recorded directly via the OpenTelemetry Metrics API

The Metrics API lets application code record measurements at the exact point where an event or state occurs. The application does not need to create a span for each measurement.

Commonly used instruments:

| Instrument | Measurement | Example |
|---|---|---|
| Counter | Monotonically increasing value | Number of orders created |
| UpDownCounter | Increases or decreases | Number of queued tasks |
| Histogram | Distribution of values | Order value, business processing duration |
| Observable Gauge | Observes current value at callback time | Current capacity or active connection count |
| Observable Counter | Observes cumulative total | A counter exposed by an external library |
| Observable UpDownCounter | Observes total that can go up/down | Number of resources currently in use |

Java example creating a Counter and a Histogram:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Counter;
import io.opentelemetry.api.metrics.Histogram;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final AttributeKey<String> PAYMENT_METHOD =
        AttributeKey.stringKey("payment.method");

    private final Counter ordersCreated;
    private final Histogram orderValue;

    public OrderMetrics(Meter meter) {
        ordersCreated = meter.counterBuilder("orders.created")
            .setDescription("Number of orders created")
            .setUnit("{order}")
            .build();

        orderValue = meter.histogramBuilder("orders.value")
            .setDescription("Value of created orders")
            .setUnit("USD")
            .build();
    }

    public void recordCreated(String paymentMethod, double value) {
        Attributes attributes = Attributes.of(
            PAYMENT_METHOD,
            paymentMethod
        );
        ordersCreated.add(1, attributes);
        orderValue.record(value, attributes);
    }
}
~~~

The Meter should be obtained from the OpenTelemetry instance managed by the application or primary integration. Instruments are created once and reused, never recreated per request.

When the order-creation business operation succeeds, the application calls recordCreated. If the operation fails before creating an order, the Counter does not increment. These semantics are defined by business code and do not depend on whether an HTTP span is exported.

## 5. Comparing semantics of the two metric types

| Criterion | Span-derived metrics | Directly recorded metrics |
|---|---|---|
| Source | Traces pipeline in Collector | Application code or library via Metrics API |
| Input unit | Span | Measurement |
| Measurement timing | Lifecycle of spans sent | At the code point recording the measurement or observation callback |
| Suitable questions | Requests, dependency calls, latency of instrumented operations | Business events, internal state, domain counts and values |
| Depends on spans | Yes | No |
| Depends on trace sampling/filtering | Yes, if spans are dropped before the connector | Not directly |
| Dimensions | Selected Resource and span attributes | Attributes explicitly provided by the application |
| Implementation cost | Little extra measurement code if spans exist | Requires choosing instruments and recording points |
| Main risks | Missing spans, wrong span boundaries, cardinality | Recording at wrong time, missed measurements, high cardinality |

Do not treat the two metric types as interchangeable replicas. An HTTP server span can tell you a request finished in 120 ms, but cannot by itself tell you whether the order was committed after a transaction. Conversely, the orders.created Counter can count created orders accurately, but cannot show which dependencies the request called.

## 6. When to choose span-derived metrics?

Span-derived metrics are suitable when operational questions align with already-instrumented operations:

- Request rate by service or route.
- HTTP server/client operation duration.
- Database or RPC call counts.
- Dependency latency distribution.
- Operation counts by span kind or status.
- Comparing behavior across services sharing semantic conventions.

Advantages:

- Produces metrics across many libraries instrumented by the Java agent without writing custom measurement code.
- Reuses existing span names, kinds, resources, and attributes.
- Easily links metrics to traces via exemplars when configured and supported.
- Standardizes metrics across multiple services at the Collector.

Limitations:

- Reflects only operations that generated spans sent to the connector.
- If a span does not wrap the entire operation, the duration metric will not reflect the full duration to be measured.
- Sampling or filtering before the connector alters counts and distributions.
- Dimensions pulled from span attributes can introduce high cardinality.
- The connector maintains aggregation state, incurring memory and compute cost.

## 7. When to choose direct metrics?

Direct metrics fit when measuring a concept not naturally expressed by a span or requiring domain-defined semantics:

- Number of committed orders.
- Confirmed payment amount.
- Successful coupon applications.
- Number of tasks waiting in a queue.
- Active connections in use.
- Cache capacity or hit/miss ratio.
- Business-layer retry counts.
- Duration of a multi-step business workflow if its boundary does not correspond to an existing span.

Advantages:

- Measures business events accurately where the application knows the outcome.
- Independent of whether traces are sampled or exported.
- Can measure current state using observable instruments.
- Allows domain-specific units and attributes.

Limitations:

- Requires picking the right recording point and ensuring it records exactly once per intended semantics.
- Code can miss measurements across multiple return paths or exceptions.
- Requires maintaining instruments and naming/attribute conventions in the application.
- Dynamic attributes can explode cardinality.
- Observable callbacks must avoid slow operations, blocking, or unsafe state access.

## 8. Sampling and its impact on span-derived metrics

Span-derived metrics can only aggregate spans that the connector receives. Therefore, decisions upstream of the connector directly affect measurements.

~~~text
Span created in JVM
        |
        v
SDK head sampler
        |
        +---- DROP ------> span not exported
        |
        v
OTLP exporter
        |
        v
Collector receiver
        |
        v
Processor / filter
        |
        +---- DROP ------> connector does not see span
        |
        v
Span Metrics connector
        |
        v
Aggregated metrics
~~~

For instance, an application receives 10,000 requests, but a head sampler exports only around 10% of traces. If the Span Metrics connector only receives those spans, call counts and duration distributions will be based on the sampled subset, not all 10,000 requests.

Do not simply multiply metrics by the inverse of the sampling rate unless you have an explicit correction model, know the sampler, and have established estimator unbiasedness. Sampling may not be simple random sampling, especially with parent-based samplers or error-retention policies. A fixed multiplier can distort the numbers.

If request rate and latency metrics must represent total traffic, record them directly via the Metrics API or use an independent metrics source unaffected by trace head sampling.

## 9. Filtering and tail sampling effects on Span Metrics

Filters placed before the Span Metrics connector remove spans from aggregation. For example, if a filter drops all spans with route /health, calls and durations generated by the connector will exclude those requests.

Tail sampling must also be positioned intentionally:

- If the connector receives spans before tail sampling, metrics are aggregated from the incoming span set before keep/drop trace decisions are made.
- If tail sampling sits before the connector, the connector only sees spans belonging to retained traces.
- If a pipeline routes data through different branches or processors, verify the exact order and actual flow.

Do not place tail sampling before the connector simply to reduce metrics volume if metrics are required to reflect all spans arriving at the Collector. Conversely, you may intentionally use a selected subset of traces to build metrics if the goal is analyzing that specific trace group; in that case, document the metric semantics clearly.

## 10. Choosing dimensions for Span Metrics

The Span Metrics connector groups spans by resource and selected dimensions. Dimensions commonly include:

- service.name
- span.name
- span.kind
- status.code
- HTTP method
- HTTP route
- Other stable attributes with operational value

Dimensions dictate the number of time series generated. Adding a high-cardinality attribute such as user ID, order ID, request ID, or full URL can massively inflate time series counts.

Example:

~~~yaml
connectors:
  spanmetrics:
    dimensions:
      - name: http.request.method
      - name: http.route
~~~

Prefer route templates like /orders/{orderId} over concrete paths like /orders/847291. Route templates create stable groups and enable endpoint latency comparisons.

Before adding a dimension, ask:

1. How many distinct values occur per hour or per day?
2. Are values stable across requests?
3. Does the dimension help answer a specific dashboard or alert question?
4. Can a resource attribute be used instead of a datapoint dimension?
5. If the dimension is omitted, is the aggregation still useful?

Rising cardinality increases connector RAM usage, backend time series count, and storage costs. Use cardinality limits if supported by your connector version and monitor overflow/aggregation behavior.

## 11. Dimensions for direct metrics

With the Metrics API, the application chooses attributes for each measurement. This control is helpful, yet places cardinality responsibility on the development team.

Good examples:

- payment.method: cash, card, bank_transfer.
- order.channel: web, mobile, partner.
- result: success, rejected, failed.
- region: a bounded set of region codes.

Examples to avoid:

- user.id.
- order.id.
- request.id.
- Email or phone number.
- Full URLs with path parameters.
- Custom per-request exception messages.

Attributes should be analytical dimensions with controlled value sets. When investigating an individual transaction, access-controlled traces or logs are better suited than metric labels.

## 12. Exemplars linking metrics to traces

An exemplar is a sample measurement that can store a reference to trace context. When the metrics backend supports exemplars, operators can navigate from an anomalous latency point or bucket to a representative trace.

There are two scenarios:

- **Direct metrics:** the SDK can record an exemplar when a measurement is recorded inside a Context with a valid span and proper exemplar configuration.
- **Span-derived metrics:** the Span Metrics connector can provide exemplars from aggregated spans if enabled on the connector and supported by the backend.

For example, the orders.processing.duration Histogram can display an exemplar pointing to the trace of a slow processing run. That aids detailed investigation without attaching trace IDs as metric attributes.

Do not add trace ID to attributes of every datapoint just to create links. Trace IDs have extremely high cardinality and explode time series counts. Exemplars are designed to carry sampled references without turning trace ID into a standard dimension.

Exemplars do not guarantee every datapoint has a trace reference. Exemplar presence depends on sampling, the active Context at record time, SDK/connector configuration, and backend storage/display capabilities.

## 13. Avoiding counting the same event twice

An operation can produce both a span and a direct metric. This is not always duplication; determine whether the two measurements share the same semantics.

For example:

- The Span Metrics connector counts HTTP server spans.
- The direct Counter orders.created counts successfully committed orders.

These two measurements differ: a request may not create an order; an order may be created via a background job without an HTTP server span.

Easy-to-confuse case:

- The order.create span is counted as calls by the connector.
- The direct Counter orders.created is also incremented whenever the endpoint is called, even when the transaction rolls back.

If two metrics have similar names and are used as the same indicator, dashboards can miscount. Name metrics to describe their semantics:

| Metric | Meaning |
|---|---|
| span.metrics.calls | Spans aggregated by the connector |
| orders.created | Orders successfully created per business logic |
| http.server.request.duration | Server request duration per corresponding instrumentation/semantics |
| orders.processing.duration | Business processing duration at application-defined measurement points |

Do not sum two metrics merely because both count events associated with an endpoint. Explicitly define the unit, boundary, and increment condition for each metric.

## 14. Direct metrics can be recorded inside an active span

The Metrics API does not require a span to operate, but measurements can be recorded within the Context of an active span. When the SDK supports exemplars, the measurement can retain trace context as an exemplar.

~~~java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Histogram;
import io.opentelemetry.context.Context;

public void recordDuration(Histogram duration, double millis) {
    duration.record(
        millis,
        Attributes.empty(),
        Context.current()
    );
}
~~~

This uses the explicit Context overload of the Metrics API. If using an overload that implicitly captures the current Context per SDK API behavior, ensure the measurement is recorded while the intended span is still current.

Points to distinguish:

- The measurement remains an independent metric; it does not become a span.
- Trace context is only used as an exemplar or linking context.
- If the span is dropped by sampling, the direct metric can still be recorded and exported.
- If there is no current span, the metric remains valid, simply without an attached trace exemplar.

Do not delay recording measurements just to wait for a trace to export. Metrics and traces have different pipelines, sampling, and durability characteristics.

## 15. Observable instruments for current state

Span-derived metrics suit completed operations. They do not naturally express current state such as open connections or queued tasks if there is no corresponding span for each state.

For current state, you can use an Observable Gauge:

~~~java
import io.opentelemetry.api.metrics.Meter;

public final class QueueMetrics {
    public QueueMetrics(Meter meter, QueueState queueState) {
        meter.gaugeBuilder("jobs.queue.size")
            .ofLongs()
            .setDescription("Current number of queued jobs")
            .setUnit("{job}")
            .buildWithCallback(measurement ->
                measurement.record(queueState.currentSize())
            );
    }
}
~~~

QueueState is an application component supplying the current count. The callback must be fast, non-blocking, and avoid slow I/O. An observable instrument's lifecycle is tied to the Meter/SDK; do not register a new callback on every request.

## 16. Combining both metric types in the same pipeline

Applications can send direct metrics via the OTLP receiver in the metrics pipeline. The Span Metrics connector can also feed metrics into that same pipeline. Thus, the backend can receive both groups:

~~~text
Java/Spring Boot
   |
   +---- traces -----------------> Collector traces pipeline
   |                                      |
   |                                      v
   |                              Span Metrics connector
   |                                      |
   +---- direct metrics -----------------+
                                          |
                                          v
                                Collector metrics pipeline
                                          |
                                          v
                                      OTLP exporter
                                          |
                                          v
                                    Metrics backend
~~~

When configuring the metrics pipeline receivers to include both otlp and spanmetrics, the Collector ingests two metric sources:

- The OTLP receiver ingests metrics recorded directly by the Java SDK.
- The Span Metrics connector receives spans from the traces pipeline and emits aggregated metrics.

The two sources should be distinguished by metric names, resources, and conventions. Do not assume they share the same temporality, flush intervals, or sampling behavior.

## 17. Testing and verifying metrics

For the Span Metrics connector:

1. Send sample spans with known names, kinds, statuses, and attributes.
2. Confirm the connector receives the right traces pipeline.
3. Verify calls increments by the exact number of spans sent.
4. Verify the duration histogram has the expected units and buckets.
5. Vary dimensions and confirm time series counts do not grow unexpectedly.
6. Test filters/sampling before the connector to observe the effect on metrics.
7. If exemplars are enabled, confirm the backend displays trace references where supported.

For direct metrics:

1. Verify instruments are created once and reused.
2. Confirm Counters increment only when events matching their semantics occur.
3. Confirm Histograms measure the right duration or values.
4. Check attributes and cardinality.
5. Verify observable callbacks are fast and concurrency-safe.
6. Verify metrics still appear when trace sampling drops traces.
7. Verify units, descriptions, temporality, and aggregations in the backend.

For both:

- Compare measurements against business data sources or test fixtures.
- Confirm no two metrics share a name with differing semantics.
- Verify consistent Resource attributes.
- Inspect the metrics-specific exporter and Collector pipeline.
- Monitor dropped data, cardinality, and export latency.

## 18. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Span Metrics produces no metrics | Connector not wired between traces and metrics pipelines | Check connector in traces exporters and metrics receivers |
| Calls lower than request count | Head sampling, filtering, or missing span instrumentation | Check spans reaching the connector and sampling |
| Duration metric mismatches business logic | Span does not wrap the intended boundary | Create a direct Histogram at the business boundary |
| Direct metrics independent of traces still missing | SDK metrics exporter/reader or metrics pipeline error | Check Metrics SDK, OTLP exporter, and Collector |
| Cardinality spikes | Dimension has dynamic values | Remove dynamic IDs, use route templates and bounded value sets |
| Dashboard overcounts orders compared to business records | Counter incremented before transaction commit or called multiple times | Record at success confirmation and ensure idempotency |
| Trace sampling lowers calls | Span-derived metrics only receive exported spans | Use direct metrics for full traffic counts |
| No exemplars visible | No valid span Context or unsupported backend | Check Context, exemplar config, and backend |
| Two metrics represent the same operation | Span metrics and direct counter share similar semantics | Define explicit names, units, and recording conditions |
| Metrics flush slowly | Flush interval or batch/exporter latency | Check connector flush, batch, and metrics pipeline |

## 19. Selection workflow

When a new metric is needed, follow these steps:

1. Write down the operational or business question the metric must answer.
2. Define the unit of measurement and the condition under which a measurement is recorded.
3. Check whether existing span instrumentation already reflects that operation accurately.
4. If you need request rate or latency from existing spans, consider the Span Metrics connector.
5. If you need business outcomes or internal state, use the Metrics API directly.
6. If you need current state, consider an Observable Gauge.
7. Select the instrument, unit, description, and attributes.
8. Evaluate sampling, filtering, cardinality, and aggregation.
9. Determine whether exemplars are needed to link metrics to traces.
10. Verify there are no two metrics with overlapping semantics.
11. Validate measurements against test data or business sources.

## 20. Guidelines for Java/Spring Boot

Use the Span Metrics connector when you want to convert spans generated by the Java agent or SDK into call-count and duration metrics. Use the OpenTelemetry Metrics API when you need to measure business events, domain values, or internal state that spans cannot accurately capture. Both sources can pass through the Collector metrics pipeline, provided they have clear names, units, dimensions, and semantics.

In particular, span-derived metrics depend on the spans the connector receives. Head sampling, filtering, and tail sampling upstream of the connector can alter measurements. If you need complete request counts or business counts, measure directly via the Metrics API or a source independent of trace sampling. Keep dimensions low-cardinality, use exemplars instead of trace ID labels, and verify measurement boundaries before putting metrics on dashboards or alerts.

## References

- [OpenTelemetry Collector — Connectors](https://opentelemetry.io/docs/collector/building/connector/)
- [OpenTelemetry Collector Contrib — Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [OpenTelemetry Java — Metrics API](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Metrics API specification](https://opentelemetry.io/docs/specs/otel/metrics/api/)
- [OpenTelemetry Metrics SDK specification](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Exemplar specification](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#exemplars)

## Conclusion

Span-derived metrics aggregate operations received by the traces pipeline, typically providing calls and duration by service, route, or dependency. Direct metrics recorded via the Metrics API measure events and states the application understands directly, even when traces are not sampled or do not exist. The Span Metrics connector links the traces pipeline to the metrics pipeline; direct metrics enter the metrics pipeline via the OTLP receiver. Choose the source based on the semantics to measure, control dimensions and cardinality, understand the impact of sampling and filtering, and use exemplars to link metrics to traces without turning trace IDs into metric labels.
