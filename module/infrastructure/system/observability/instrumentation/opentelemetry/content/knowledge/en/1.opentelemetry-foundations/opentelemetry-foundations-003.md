# Traces, Metrics, and Logs

A Java/Spring Boot application may receive thousands of requests per minute, call multiple other services, query databases, and run background tasks. When the system slows down or produces errors, a single log line rarely shows every component a request traversed; an aggregated chart does not pinpoint the specific request causing the issue either. OpenTelemetry standardizes how applications generate, correlate, and export three types of observability data: traces, metrics, and logs.

The three signals answer three different questions:

- **Traces:** Which steps did a request go through? Which step was slow or failed?
- **Metrics:** At what level is the system operating over time? Have error rates, traffic, and latency changed?
- **Logs:** At a specific moment, what event or information did the application record?

When all three signals share resource context and trace context, operators can move from a high-level alert to a specific request, and then read related events to find the root cause.

## 1. OpenTelemetry's Three Observability Signals

OpenTelemetry (OTel) defines APIs, SDKs, and protocols for applications to generate and transmit telemetry data. OTel is not a database or a dashboard interface. Data is commonly exported via OTLP to the OpenTelemetry Collector, and then forwarded to one or more storage and analysis systems.

### 1.1. Traces: Tracking the Path of a Request

A **trace** represents the journey of an operation across one or more components. A trace is made up of **spans**. Each span describes a unit of work with a start time, an end time, and its own context.

For example, an order creation request can produce a span tree like this:

~~~text
Trace: POST /orders
|
+-- Span: api POST /orders
    |
    +-- Span: validate order
    |
    +-- Span: inventory GET /stock
    |
    +-- Span: payment POST /charge
    |
    +-- Span: database INSERT orders
~~~

Each span typically has important fields:

| Field | Meaning |
|---|---|
| Trace ID | Trace identifier used to group spans belonging to the same journey |
| Span ID | Unique identifier of the span |
| Parent Span ID | Immediate parent span; defines the parent-child relationship within the trace |
| Name | Operation name, such as POST /orders or payment.authorize |
| Start time, end time | Start and end timestamps, from which duration is calculated |
| Kind | Role of the span, such as server, client, producer, consumer, or internal |
| Attributes | Properties describing the operation, such as HTTP method, route, or business type |
| Events | Events occurring within the span's timespan |
| Status | Outcome of the span, typically unset, ok, or error |
| Links | References to other spans when work relationships do not fit a parent-child tree |

The Trace ID helps locate the entire journey; the Span ID identifies a single exact operation. If service A calls service B over HTTP, instrumentation in A can create a client span, while instrumentation in B creates a server span. When context is propagated properly, both spans belong to the same trace and the parent-child relationship represents the call between the two services.

You should not create a span for every line of code. A span should represent a diagnostically meaningful operation, such as calling the payment service, checking inventory, or processing a message. Steps that are too granular make traces hard to read and increase overhead; a span that is too coarse hides where delays occur.

### 1.2. Metrics: Measuring Overall Behavior Over Time

A **metric** is a measurement aggregated over time. Metrics are suitable for observing trends, detecting anomalies, setting alert thresholds, and comparing time intervals.

A metric data point is usually associated with a metric name, unit of measurement, value, categorizing attributes, and measurement timestamp. Depending on the data type, a data point also has a start time for the measurement series.

Common instruments in the OTel Metrics API include:

| Instrument | Used when | Example |
|---|---|---|
| Counter | Monotonically increasing value, used to count occurrences | Number of orders created |
| UpDownCounter | Value that can increase or decrease | Number of pending tasks |
| Histogram | Distribution of a quantity is needed | Request processing duration |
| Gauge | Current value needs to be recorded | Memory usage observed at measurement time |

With a request duration histogram, the system can calculate percentiles such as p50, p95, and p99. A low average does not mean every request is fast: a small group of requests with very high latency can still degrade user experience. Therefore, when monitoring latency, observe distributions and percentiles alongside traffic volume.

Metrics usually have fewer data dimensions than traces. For example, request count can be grouped by HTTP method, normalized route, and status code. Do not add trace ID, user ID, or order ID as metric attributes: each distinct value can create another time series, causing cardinality and storage costs to rise rapidly.

### 1.3. Logs: Recording Events and Detailed Information

A **log record** is a record describing an event or information the application wants to persist. A log record can contain:

- Timestamp: when the event occurred.
- Observed timestamp: when the observability collection system recorded the entry.
- Severity: level such as debug, info, warn, or error.
- Body: the main content of the log.
- Attributes: structured fields such as operation name, status, or controlled business codes.
- Resource and instrumentation scope: information about the service and library that emitted the log.
- Trace ID and Span ID: links the log to an active trace/span, if present.

Example structured log:

~~~json
{
  "timestamp": "2026-12-05T07:15:30Z",
  "severity_text": "ERROR",
  "body": "Payment authorization failed",
  "attributes": {
    "payment.provider": "provider-a",
    "error.type": "TimeoutException"
  },
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

This is an example illustrating structure, not data from an actual run. In production environments, evaluate sensitive data before logging. Do not log access tokens, passwords, payment card details, private payloads, or unnecessary personal data.

Logs and span events are related but do not replace each other. A span event is a milestone inside a span's lifecycle, useful for recording a significant step within an operation. A log record is an independent record that can appear outside a trace or be linked to a trace via Trace ID and Span ID.

## 2. Connecting the Three Signals with Shared Context

Merely collecting all three signal types does not guarantee effective investigation. Data needs consistent service identification metadata and correlation via appropriate context.

### 2.1. Resource: Identifying the Service Producing Telemetry

**Resource** describes the entity generating telemetry, usually a service or a service instance. Common attributes include:

| Attribute | Example | Purpose |
|---|---|---|
| service.name | checkout-service | Logical name of the service |
| service.version | 1.8.0 | Application version |
| service.instance.id | checkout-7f8c9d | Distinguishes a specific instance |
| deployment.environment.name | production | Deployment environment |

Resource is attached to telemetry so the backend can group data by service, version, environment, or instance. service.name should be consistent across traces, metrics, and logs. If each signal uses a different service name, correlating data becomes difficult.

Resource differs from span or metric attributes. Resource describes where telemetry is generated; span attributes describe a specific operation; metric attributes categorize measurements. Do not put per-request varying data into Resource.

### 2.2. Context Propagation: Preserving Links Across Multiple Services

When a request travels from service A to service B, the application must propagate trace context across the network boundary. Without context propagation, the backend may see two disconnected traces even though they belong to the same request.

W3C Trace Context is a widely used context propagation format. The traceparent header carries version, Trace ID, Parent ID, and trace flags. The tracestate header can carry additional vendor-specific state information. OTel instrumentation usually reads and writes these headers automatically for supported libraries.

Illustrative header example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

The values in the header represent version, Trace ID, Parent ID, and flags, respectively. The Trace ID stays the same throughout the journey; the Parent ID changes according to the span making the next call.

**Baggage** is a mechanism for propagating key-value pairs along with context across multiple services. Baggage can be useful for certain classification metadata that needs to travel end-to-end, but its size and contents must be bounded and controlled. Do not put tokens, personal data, or secrets into baggage because these values can traverse multiple services and be exported with telemetry.

### 2.3. Correlating Logs with Traces and Metrics

When a log is emitted while a span is active, the logging system can attach Trace ID and Span ID. Operators can look up the trace from an error log, or open related logs from a span under inspection.

Metrics can link to traces through **exemplars**. An exemplar is a sample reference from a metric measurement to a specific trace/span. For instance, when a latency histogram records a slow sample, an exemplar can provide the Trace ID to open the corresponding trace. Exemplar visibility depends on the SDK, export configuration, and backend.

You can visualize the investigation flow as follows:

~~~text
Metric alerts that p95 increased
          |
          v
Select an exemplar or anomalous time window
          |
          v
Open a high-latency trace
          |
          v
Identify the slow or error span
          |
          v
Find logs by Trace ID / Span ID
          |
          v
Cross-check error messages and business state
~~~

If a trace is dropped by sampling, logs may still exist without necessarily having a corresponding trace in the backend. Similarly, an increase in a metric does not automatically prove a specific log or span is the root cause.

## 3. Collecting Traces, Metrics, and Logs in Java/Spring Boot

In Java/Spring Boot applications, there are two complementary ways to generate telemetry:

1. **Automatic instrumentation:** use the OpenTelemetry Java agent to automatically instrument supported frameworks and libraries, such as certain HTTP server/client components, JDBC, and executors.
2. **Manual instrumentation:** use the OTel API in business code to create meaningful spans, metrics, or logs that automatic instrumentation cannot infer.

Start with automatic instrumentation to gain visibility into request flows and dependencies, then add manual instrumentation for business steps that need explanation. Support scope depends on the Java agent, framework, and library versions in use.

### 3.1. Configuring the Java Agent and Resource

Example of launching an application with the Java agent:

~~~bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -Dotel.service.name=checkout-service -Dotel.resource.attributes=service.version=1.8.0,deployment.environment.name=production -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 -Dotel.exporter.otlp.protocol=grpc -jar app.jar
~~~

Important properties:

- **otel.service.name** sets the logical service name.
- **otel.resource.attributes** adds version and deployment environment.
- **otel.exporter.otlp.endpoint** specifies the Collector receiving the data.
- **otel.exporter.otlp.protocol** selects the OTLP protocol, here gRPC.

You can configure these equivalently using standard environment variables: OTEL_SERVICE_NAME, OTEL_RESOURCE_ATTRIBUTES, OTEL_EXPORTER_OTLP_ENDPOINT, and OTEL_EXPORTER_OTLP_PROTOCOL. Manage configuration per deployment environment and avoid hardcoding endpoints, credentials, or sensitive attributes directly in source code.

With the agent, OTel APIs called by the application can use the same telemetry configuration initialized by the agent. If you choose to configure the SDK yourself or use a Spring Boot starter, clearly define which component owns the SDK, exporters, and lifecycle. Avoid accidentally creating multiple providers or exporters for the same signal, as that can duplicate data or cause improper shutdown.

### 3.2. Adding Spans for Business Logic

Automatic instrumentation can create spans for HTTP requests and supported library calls. However, it does not fully understand business meaning such as "credit check", "fee calculation", or "order confirmation". You can add spans for these steps using the OTel API.

The following example illustrates a span in a Java service. Assume the application already has a configured OpenTelemetry provider, such as via the Java agent:

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class OrderValidator {
    private final Tracer tracer =
        GlobalOpenTelemetry.getTracer("com.example.orders");

    public void validate(String channel) {
        Span span = tracer.spanBuilder("order.validate")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.channel", channel);
            validateBusinessRules();
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Order validation failed");
            throw error;
        } finally {
            span.end();
        }
    }

    private void validateBusinessRules() {
        // Business logic of the application.
    }
}
~~~

Principles when designing spans:

- Use short, stable names describing the operation, such as order.validate; do not include per-request IDs in the name.
- Use attributes to add queryable information, such as channel type or processing method.
- Place the span into the current context with makeCurrent() when child calls need to inherit the context.
- Record exceptions and set error status when the operation fails.
- Always end the span, even when an exception occurs, so duration is recorded accurately.
- Do not record secrets or high-cardinality attributes on spans unless there is a clear diagnostic need.

For asynchronous tasks, message queues, or callbacks, verify whether context is propagated across executors and processing boundaries. Do not assume all threads or callbacks automatically inherit context in every implementation.

### 3.3. Recording Metrics for Traffic and Duration

Metrics help monitor overall business activity. For example, you can count created orders and measure checkout duration:

~~~java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.Meter;

public class CheckoutMetrics {
    private final Meter meter =
        GlobalOpenTelemetry.getMeter("com.example.checkout");

    private final LongCounter ordersCreated =
        meter.counterBuilder("orders.created")
            .setDescription("Number of orders created")
            .setUnit("{order}")
            .build();

    private final DoubleHistogram checkoutDuration =
        meter.histogramBuilder("checkout.duration")
            .setDescription("Time spent completing checkout")
            .setUnit("s")
            .build();

    public void recordOrderCreated(String channel) {
        ordersCreated.add(
            1,
            Attributes.of(
                AttributeKey.stringKey("order.channel"),
                channel
            )
        );
    }

    public void recordCheckoutDuration(
        double elapsedSeconds,
        String channel
    ) {
        checkoutDuration.record(
            elapsedSeconds,
            Attributes.of(
                AttributeKey.stringKey("order.channel"),
                channel
            )
        );
    }
}
~~~

Metric names and units must be consistent. Counters are suitable for counting events; histograms are suitable for observing distributions of duration or size. For custom application-defined metrics, document the meaning, unit, and allowed attributes clearly.

Do not add trace_id, span_id, order.id, email, or URLs containing dynamic IDs to metric attributes. If you need to analyze a specific request, use traces and logs. For HTTP servers, prefer metrics following semantic conventions such as http.server.request.duration when instrumentation already provides them; avoid creating duplicate custom metrics with the same meaning unless there is a clear purpose.

### 3.4. Writing Correlated Logs

Spring Boot applications typically log via SLF4J with Logback or another logging backend. For example:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class PaymentService {
    private static final Logger log =
        LoggerFactory.getLogger(PaymentService.class);

    public void authorize(String provider) {
        log.info("Payment authorization started provider={}", provider);
        // Call payment provider.
    }
}
~~~

For logs to correlate with traces, logging configuration or instrumentation must include the current context's Trace ID and Span ID in the record. Depending on the setup, these values can be added to MDC or structured log fields. When verifying, confirm that actual logs contain the required correlation fields and that their values change appropriately per trace.

You can export logs via OTLP using the OTel Logs SDK or an appender/bridge suited to the logging framework; alternatively, you can continue collecting stdout/files through a separate logging pipeline and enrich context in that pipeline. Choose and test one clear export path to avoid sending the same log twice. Having the Java agent generate traces and metrics does not automatically mean all application logs are exported over OTLP.

## 4. Exporting Telemetry Through the OpenTelemetry Collector

The Collector is an intermediary component that receives, processes, and forwards telemetry. Separating the Collector from the application enables changing backends, data filtering policies, or routing without modifying business logic.

Common data flow:

~~~text
Spring Boot application
  |  OTel API / SDK / Java agent
  |  OTLP
  v
OpenTelemetry Collector
  |  Receivers
  |  Processors
  |  Exporters
  v
Telemetry backend
  |-- Trace storage
  |-- Metrics storage
  +-- Log storage
~~~

A Collector pipeline consists of three parts:

- **Receiver:** receives data from applications or other systems, such as OTLP over gRPC or HTTP.
- **Processor:** processes data before exporting, such as memory limiting, adding Resource attributes, stripping sensitive attributes, sampling, or batching.
- **Exporter:** sends data to a backend or another Collector.

Minimal illustrative Collector configuration using an OTLP receiver and an OTLP exporter:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15
  resource:
    attributes:
      - key: deployment.environment.name
        value: production
        action: upsert
  batch: {}

exporters:
  otlp/backend:
    endpoint: telemetry-backend:4317
    tls:
      ca_file: /etc/otel/certs/ca.pem

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, resource, batch]
      exporters: [otlp/backend]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, resource, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, resource, batch]
      exporters: [otlp/backend]
~~~

This is an illustrative configuration; replace the endpoint, certificates, and exporter components according to your actual backend. The Collector distribution must include the components declared in the configuration. When deploying, only open telemetry ingestion ports to authorized sources, use TLS or mTLS where appropriate, and protect credentials. If the Collector runs in containers or Kubernetes, bind addresses and service discovery must match the deployment network.

Not every application emits all three signals. If the logs pipeline does not yet have an OTLP source or matching receiver, logs will not appear automatically just because the pipeline is declared. Likewise, the exporter and backend must support the corresponding data type.

### 4.1. Role of Processors

Some common processors:

| Processor | Purpose |
|---|---|
| memory_limiter | Reduces the risk of the Collector consuming too much memory under rising load |
| batch | Groups data into batches to reduce export overhead |
| resource | Adds or updates Resource attributes |
| attributes | Adds, renames, deletes, or hashes attributes according to policy |
| filter | Drops unnecessary data based on conditions |
| tail_sampling | Selects traces based on information available after spans arrive at the Collector |

Processor order matters. Typically, place memory_limiter before processors that can increase memory usage, and apply normalization or filtering before batching and exporting. Verify configuration against your Collector version and actual load.

## 5. Designing Useful Telemetry and Controlling Costs

Collecting more data does not equate to good observability. Names, attributes, units, sampling, and data policies must be designed consistently.

### 5.1. Using Semantic Conventions

OpenTelemetry Semantic Conventions standardize attribute names and meanings so libraries, applications, and backends interpret data the same way. For example, with HTTP, you may encounter attributes such as:

- http.request.method: HTTP method.
- http.route: route template of the endpoint, e.g., /orders/{orderId}.
- http.response.status_code: response status code.

Use semantic conventions matching the instrumentation version deployed. When adding business attributes, pick clear names, add namespaces if needed, and keep semantics stable across application versions.

For HTTP, route templates are generally safer and have lower cardinality than actual paths containing IDs. For example, use /orders/{orderId} instead of /orders/839201. This rule keeps metrics aggregatable and traces easier to query.

### 5.2. Managing Cardinality

Cardinality is the number of distinct attribute value combinations creating separate data series. High cardinality is particularly costly for metrics because each attribute combination can create a time series.

Dos and don'ts examples:

| Need | Recommended | Avoid |
|---|---|---|
| Categorize HTTP requests | Method, route template, status code | Full URL containing query params or IDs |
| Categorize orders | Order type, sales channel with bounded value sets | Individual Order ID of each order |
| Categorize errors | Error type or stable error category | Full stack trace as a metric attribute |
| Identify trace | Trace ID in trace/log correlation | Trace ID as a metric label |

Traces and logs can also drive up costs if they contain excessive attributes, events, or payloads. Only collect data fields with a clear diagnostic purpose.

### 5.3. Sampling Traces

Sampling decides which traces are kept and exported. There are two common approaches:

- **Head sampling:** decides early when the trace starts, usually based on a rate or simple rule. This reduces data volume right at the application, but cannot know in advance whether the trace will end with an error or high latency.
- **Tail sampling:** decides after the Collector has received the spans, allowing it to keep error traces, slow traces, or traces matching a policy. This requires memory to buffer and process traces; distributed Collector setups must route spans sharing the same Trace ID to the same processing instance.

For chained services, compatible propagation and sampling policies are required so child services do not independently make decisions that break the trace. When using a parent-based sampler, decisions from the parent context are respected according to the sampler configuration.

Sampling traces does not automatically sample metrics or logs. Metrics can still show rising error rates even when the corresponding traces are not retained. Logs may also exist without a complete trace. Define observability goals and storage budgets before choosing sampling rates.

### 5.4. Protecting Data and Access Permissions

Telemetry can contain sensitive information if instrumentation records full requests, responses, SQL, headers, or exception messages. You should:

- Not collect credentials, tokens, passwords, payment data, or unnecessary personal data.
- Filter or mask sensitive data at the application or Collector before exporting to the backend.
- Restrict telemetry read access by role and environment.
- Set retention periods appropriate to operational purposes.
- Inspect sample output data after every instrumentation or processor change.

Do not rely solely on a field not appearing in a dashboard to conclude that the data has not been collected or stored.

## 6. Example Investigation of a Slow Request

Suppose a dashboard shows that p95 of http.server.request.duration in checkout-service spiked after a deployment.

The investigation flow might proceed as follows:

1. **Start from metrics.** Check when latency increased, request traffic, error response rates, and group by route template or status code. This helps determine the scope of impact.
2. **Select a representative trace.** If the backend supports exemplars, open a trace from a high-latency sample. Otherwise, query traces by service, route, and the anomalous time window.
3. **Find the time-consuming span.** Inspect individual span durations and parent-child relationships. If the span calling the payment service accounts for most of the time, focus on that dependency; if a database span is slow, inspect queries and the connection pool.
4. **Cross-check logs.** Use Trace ID or Span ID to find logs within the same journey. Logs can reveal timeouts, connection errors, or business state not yet shown by spans.
5. **Compare before and after the change.** Cross-check service version, environment, route, and dependencies to pinpoint where the problem started.

For example, a trace shows an HTTP request taking 2.4 seconds, of which the payment.authorize span takes 2.1 seconds. Logs with the same Trace ID record a timeout calling the payment provider. In this scenario, metrics show the scope and timing of impact; the trace identifies the time-consuming dependency; logs supply error details. The three signals complement each other to form a root-cause hypothesis.

Continue verifying the hypothesis using dependency-side metrics, timeout configurations, retries, and network conditions. A single trace is evidence of one execution, not proof of the cause of every slow request.

## 7. Common Implementation Pitfalls

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Each service appears as a separate trace | Trace context is not propagated across HTTP or message boundaries | Check traceparent, client/server instrumentation, and context propagation |
| Traces exist but no metrics | Metrics SDK/exporter or metrics pipeline not configured | Check meter provider, OTLP export, and Collector metrics pipeline |
| Logs lack Trace ID | Logging framework not enriched with context or log written outside a span | Check MDC/structured logging and current context |
| Same log appears twice | Same log sent through multiple appenders or pipelines | Check collection and export paths |
| Metrics time series count surges | Attributes contain IDs or dynamic values | Check cardinality and remove unnecessary attributes |
| Trace missing spans in child services | Unsynchronized sampling, broken propagation, or exporter dropping data | Check samplers, context, and export errors |
| Collector memory grows or drops data | Traffic exceeds capacity, improper batch or queue settings | Check receiver/exporter errors, memory limiter, and backend capacity |

When troubleshooting missing data, trace step by step from application to Collector to backend: is the application generating the signal, is the exporter sending, is the receiver receiving, are processors dropping data, and is the final exporter logging errors?

## 8. Checklist for Putting the Three Signals into Production

- [ ] Every service has a stable service.name; version and environment are declared consistently.
- [ ] HTTP server/client and critical dependencies have automatic instrumentation.
- [ ] Key business steps have spans with stable names and attributes.
- [ ] Metrics track traffic, errors, duration, and resources with clear units.
- [ ] Logs are structured, use appropriate severity levels, and include Trace ID/Span ID when context exists.
- [ ] W3C Trace Context is propagated across required service boundaries.
- [ ] The Collector has receivers, processors, and exporters for each signal actually in use.
- [ ] Sampling meets diagnostic requirements and storage budgets.
- [ ] Cardinality, sensitive data, access permissions, and retention periods are controlled.
- [ ] Investigated a successful request, a slow request, and an error request end-to-end from metrics to traces and logs.

## Conclusion

Traces show where a request goes and where time is spent; metrics show system trends and health; logs provide event details at the time of processing. When all three use consistent Resources, propagate trace context properly, and are exported through the Collector with clear policies, operations teams can transition from anomalous symptoms to the specific journey and information needed for diagnosis.
