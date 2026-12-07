# From Business Action to Investigable Data

An order creation request may pass through multiple components: an API receiving the request, an order service validating data, an inventory service reserving stock, a payment gateway processing the transaction, and a database persisting the result. When users report that the operation is slow or failing, a single log line rarely tells you which component caused the issue. An aggregated chart also does not explain what happened to a specific request.

OpenTelemetry connects those perspectives into a unified data stream. A **trace** describes the path and timing of a single execution; **metrics** show trends in traffic, latency, and errors; **logs** record detailed events. When signals carry the same context, operators can move from an anomaly on a chart to the related trace, and then read logs from the exact step where the error occurred.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, we apply this approach to Java/Spring Boot applications: designing meaningful spans, propagating context across services, choosing appropriate sampling, and routing telemetry through the OpenTelemetry Collector. The goal is to turn a business action into data clear enough for investigation without exposing sensitive information or generating an unmanageable data volume.

## 1. Start From the Questions You Need to Answer

Before adding instrumentation, identify the questions the system needs to answer:

| Operational Question | Primary Signal | Information to Observe |
|---|---|---|
| How many orders are being accepted? | Metric | Count by time interval, channel, or outcome |
| Is the error request rate rising? | Metric | Error count and total requests; error rate per service |
| Why was a specific request slow? | Trace | Child spans, durations, and call relationships |
| What error did the processing step encounter? | Log and span event | Error type, sanitized message, and trace context |
| Does the incident only occur in one version or environment? | Resource attributes and metrics | `service.version`, deployment environment, and service name |

The three signals complement each other. Metrics are typically where anomalies are detected because they can be aggregated over high request volumes. Traces show where time was spent during a single execution. Logs provide details about events within that context. You should not try to turn a single signal into the sole data source for every question.

## 2. Modeling Business Actions with Traces and Spans

A **trace** represents a related workflow, usually starting from an external request. A trace consists of multiple **spans**. Each span describes a unit of work with a start time, end time, name, kind, attributes, and optionally events or an error status. Parent-child relationships express the order and structure of steps.

For example, a `POST /orders` request can produce the following flow:

```mermaid
flowchart TD
    A[HTTP server span: POST /orders] --> B[Internal span: order.create]
    B --> C[Client span: inventory.reserve]
    C --> D[HTTP server span: inventory API]
    B --> E[Client span: payment.authorize]
    E --> F[HTTP server span: payment API]
    B --> G[Database client span: INSERT order]
```

Spans belonging to the same trace should share a `trace_id`; each span has its own `span_id`. Child spans store a relationship to their parent span. As a result, a tracing UI can display the full journey and duration of each step.

When designing spans, choose boundaries that reflect meaningful work to an operator:

- HTTP spans at service boundaries show which request was received and how it ended.
- Client spans for HTTP, RPC, or database calls show time spent waiting on an external dependency.
- Business spans such as `order.create` or `payment.authorize` put technical operations into the proper context.
- Events record a milestone inside a span, such as `inventory.reservation_confirmed`, without needing to create an extra span for every line of code.

Span names should be stable and have a bounded set of values. Use `GET /orders/{orderId}` rather than putting actual order IDs into the span name. Dynamic values belong in attributes when useful and permitted for collection; they must not cause span names to grow unboundedly.

### Adding Business Spans in Java

Automatic instrumentation from the OpenTelemetry Java Agent can create spans for many common components such as HTTP servers, HTTP clients, and JDBC. Manual spans add semantics that libraries cannot infer on their own, such as the boundary of the `order.create` action.

The following snippet illustrates a business span combined with metrics. The example assumes the application already has a configured `OpenTelemetry` instance provided to Spring; that configuration can come from the Java Agent, Spring Boot integration, or an application-initialized SDK.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("app.order.channel");

    private final Tracer tracer;
    private final LongCounter createdOrders;
    private final LongCounter failedOrders;
    private final DoubleHistogram processingDuration;
    private final OrderRepository repository;

    public OrderService(OpenTelemetry openTelemetry, OrderRepository repository) {
        this.tracer = openTelemetry.getTracer("com.example.orders", "1.0.0");

        Meter meter = openTelemetry.getMeter("com.example.orders", "1.0.0");
        this.createdOrders = meter.counterBuilder("app.orders.created")
                .setDescription("Number of successfully created orders")
                .setUnit("{order}")
                .build();
        this.failedOrders = meter.counterBuilder("app.orders.failed")
                .setDescription("Number of failed order creation attempts")
                .setUnit("{order}")
                .build();
        this.processingDuration = meter.histogramBuilder("app.order.processing.duration")
                .setDescription("Time spent processing the order creation operation")
                .setUnit("s")
                .build();

        this.repository = repository;
    }

    public Order createOrder(CreateOrderCommand command) {
        String channel = command.channel();
        Attributes attributes = Attributes.of(CHANNEL, channel);
        Span span = tracer.spanBuilder("order.create")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();
        long startedAt = System.nanoTime();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute(CHANNEL, channel);

            Order order = repository.save(Order.from(command));
            span.addEvent("order.persisted");
            createdOrders.add(1, attributes);
            return order;
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            failedOrders.add(1, attributes);
            throw exception;
        } finally {
            double elapsedSeconds = (System.nanoTime() - startedAt) / 1_000_000_000.0;
            processingDuration.record(elapsedSeconds, attributes);
            span.end();
        }
    }
}
```

In a real application, `OrderRepository` may have child spans automatically created by JDBC instrumentation. When the repository call runs within the scope of the `order.create` span, the current context lets the JDBC span become a descendant of the business span. If the repository uses an asynchronous executor or callback, ensure context is propagated across that execution boundary.

`System.nanoTime()` is suitable for measuring elapsed time within a process because it is a monotonic clock. In larger applications, you can use a shared timing helper or automatic instrumentation if it already covers the operation accurately. Avoid creating two overlapping span layers for the same call merely because both the agent and manual code instrument a library.

## 3. Placing Attributes in the Right Place and Keeping Data Safe

OpenTelemetry distinguishes **resource attributes** from **span attributes**:

- Resource describes the entity emitting telemetry, such as `service.name`, `service.version`, `deployment.environment.name`, and `service.instance.id`. These attributes are usually attached consistently to signals emitted by the same process.
- Span attributes describe a single execution, such as `http.request.method`, `server.address`, `db.system`, or business attributes like `app.order.channel`.
- Event attributes add details for a specific milestone inside a span.

For technical attributes, prefer OpenTelemetry semantic conventions. Standard names help backends, dashboards, and analytics tools understand the same meaning across many languages and services. For application-specific semantics, use a clear namespace such as `app.order.*` to avoid colliding with standard attributes.

Check data before putting it into telemetry:

1. Do not record passwords, access tokens, session cookies, secret keys, or payment payloads.
2. Do not put personal data or free-form user content into spans, logs, or baggage without an appropriate basis and safeguards.
3. Avoid using order IDs, emails, user IDs, or arbitrary values as metric labels. These values increase cardinality and can make storage systems expensive.
4. Keep only attributes that help answer operational questions. For metrics, prefer small value sets like `channel=web|mobile` or `result=success|failure`.
5. If looking up a specific business entity is necessary, consider using a controlled reference ID in logs with appropriate access control instead of attaching it to every metric.

A useful rule of thumb is: **stable span names, low-cardinality metric attributes, controlled-detail logs**. All three still require filtering and retention policies suited to your organization's data.

## 4. Using Metrics to See Trends of the Same Action

A metric is a measurement aggregated over time. For a business action, you typically need at least three views:

- **Throughput**: number of operations accepted or completed within a time interval.
- **Errors**: number of failed operations and failure rate.
- **Duration**: processing time distribution, commonly observing p50, p95, and p99 instead of looking only at averages.

In the example above, `app.orders.created` and `app.orders.failed` are counters; `app.order.processing.duration` is a histogram. Counters increase by event count. Histograms record the distribution of measured values so the backend can compute appropriate percentiles or buckets.

Metrics should answer aggregate questions. For example, `app.orders.failed` can be grouped by `app.order.channel` and a bounded set of outcomes. Do not add `order.id` as a metric attribute because each order creates a separate time series. The same identifier may be useful in logs, but is usually inappropriate as a metric analysis dimension.

For HTTP servers, you can use metrics following semantic conventions or metrics emitted by automatic instrumentation to track request count, duration, and response status. Avoid creating duplicate business metrics with the same meaning as HTTP metrics unless they answer a different question. Business metrics remain necessary when one HTTP request contains multiple actions or when actions can execute via a queue without an active open request.

When the backend supports **exemplars**, a metric data point can link to a sample trace. This is a useful bridge: spot a p95 spike on a chart, open the exemplar, and inspect the trace to see which span took most of the time.

## 5. Linking Logs with Trace Context

Logs record meaningful events at a finer detail level than metrics. To find logs for a single execution, records should contain the corresponding `trace_id` and `span_id`. `trace_id` helps find the entire trace; `span_id` pinpoints the step that emitted the log.

While a span is active, you can read the current context and add both identifiers to the log. The following snippet illustrates using SLF4J 2.x MDC; the application must configure a pattern or JSON encoder so MDC fields are written to logs:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import org.slf4j.Logger;
import org.slf4j.MDC;

SpanContext context = Span.current().getSpanContext();
String traceId = context.isValid() ? context.getTraceId() : "none";
String spanId = context.isValid() ? context.getSpanId() : "none";

try (MDC.MDCCloseable trace = MDC.putCloseable("trace_id", traceId);
     MDC.MDCCloseable span = MDC.putCloseable("span_id", spanId)) {
    logger.info("Order accepted; channel={}", channel);
}
```

If the Java Agent or logging appender already automatically injects trace context into MDC/log records, use one consistent mechanism and verify that the fields actually appear in logs. There is no need to manually insert identifiers at every log statement if the integration already handles it. At the same time, ensure MDC is restored after processing so one request's context does not leak into another request in a thread pool.

Logs should include timestamp, severity, logger name, message, and necessary structured fields. Avoid logging stack traces or error messages containing sensitive input data. On errors, the span can record the exception and `ERROR` status; logs can store sanitized details so on-call operators understand the cause.

## 6. Propagating Context Across Service Boundaries

Traces are only useful across services when components continue the same context. OpenTelemetry uses propagators to inject context into protocol metadata when sending and extract context when receiving. For HTTP, the common format is W3C Trace Context:

- `traceparent` carries trace ID, parent span ID, and trace flags.
- `tracestate` carries additional state information according to tracing system conventions.

When a Spring Boot service calls another service using an instrumentation-supported HTTP client, the Java Agent can usually create a client span and propagate context automatically. The receiving service reads the header, creates a child server span in the same trace, and continues propagating context to subsequent calls.

With queues or message brokers, context must be propagated in message headers. The producer injects context into the message; the consumer extracts context before processing. How relationships are modeled can depend on the processing pattern: an independently processed message can usually use a parent-child relationship; a message aggregating multiple sources or processed in a batch may fit span links better. For asynchronous tasks, do not assume the sending thread's context will automatically appear in the processing thread.

**Baggage** is optional metadata propagated along with context across services. Only put small, non-sensitive values into baggage that are genuinely needed downstream. Baggage can be forwarded across many services, so never use it to carry tokens, personal data, or large payloads. Baggage also does not replace span attributes: attributes describe the span being observed, while baggage is contextual data being propagated.

If a trace breaks at a service, check in order: server and client instrumentation, header propagation, propagator configuration, whether a gateway strips headers, and context transfer across executors/message consumers. Do not generate a new trace ID at each service when the goal is to observe a single journey.

## 7. Choosing Sampling Based on Observability Goals

Sampling determines which traces are kept. Collecting every trace can incur high network, storage, and processing costs, especially as traffic grows. Conversely, sampling too aggressively can make rare bugs hard to find.

Two common approaches:

- **Head sampling** decides at the start of a trace, usually based on a percentage or simple rule. This reduces data volume early and scales easily, but the decision is made before knowing whether the trace ends in success or failure.
- **Tail sampling** decides after the Collector has received all spans of a trace or after a wait window. It can prioritize error traces, slow traces, or traces with specific attributes, but requires memory, trace holding time, and the ability to route spans of the same trace to the right Collector instance.

A starter configuration can use parent-based sampling combined with a ratio for root spans. Once traffic and investigative needs are understood, you can evaluate tail sampling to retain error traces or traces exceeding latency thresholds. Sampling applies to traces; metrics must still be collected to reflect overall traffic and errors. Therefore, do not use the count of retained traces as a denominator in place of total requests.

Verify the impact of sampling by comparing traffic before and after, checking traces of known errors, and confirming downstream services honor the parent's sampling decision. In test environments, you can use a higher rate to verify instrumentation; production environments must balance investigative capability and cost.

## 8. Exporting Telemetry Through the OpenTelemetry Collector

Applications typically send telemetry via OTLP to the OpenTelemetry Collector. The Collector receives data, processes it through pipelines, and exports it to one or more backends. This decouples backend configuration from individual services and creates a central point for batching, memory limiting, filtering, or sampling.

For a Java application using OTLP/gRPC, illustrative environment variables might be:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.version=1.4.0,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
```

This is an illustrative configuration for traces and metrics. Only enable `OTEL_LOGS_EXPORTER=otlp` when the application has configured a corresponding log record export path; setting the environment variable does not automatically guarantee all SLF4J events are converted into OpenTelemetry log records. If using OTLP/HTTP, the endpoint and port must match the Collector's HTTP receiver.

The Collector can be configured with an OTLP receiver, shared processors, and separate pipelines per signal:

```yaml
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
    limit_mib: 512
  batch:
    timeout: 5s

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [debug]
```

The `logs` pipeline only receives log records if the application or logging integration actually sends the logs signal via OTLP. The `debug` exporter is suitable for inspecting data in development environments. In production deployments, replace it with an exporter suited to your backend, while configuring authentication, TLS, network access restrictions, and retention policies. Never expose receivers on public networks without protection.

Processors in the example serve different roles: `memory_limiter` helps the Collector control memory pressure; `batch` groups data before exporting to reduce overhead. If using tail sampling, add the corresponding processor to the traces pipeline and configure strategies, memory limits, wait times, and trace routing. Check configuration against the deployed Collector distribution version because available components can vary across distributions.

The Collector itself is a service that must be observed. Monitor receiver/exporter health, export errors, rejected or dropped telemetry counts, queues, and memory usage. If the Collector becomes overloaded, the observability system itself can lose data right when investigation is needed.

## 9. Investigating an Incident From Metrics to Traces and Logs

Suppose a dashboard shows that p95 for the order creation operation jumped suddenly and the error rate also increased. An investigation workflow can follow these steps:

1. **Determine scope on metrics.** Check start time, service version, environment, and affected channels. Compare throughput, error rate, and duration histograms to see whether this is a traffic spike or abnormal slowness.
2. **Open a representative trace.** Use an exemplar if available, or filter traces by service, time, and status. Pick a trace with high duration or an error span.
3. **Find the time-consuming span.** Compare the duration of `order.create` with its child spans. If `inventory.reserve` takes most of the time, focus on the inventory service and the call between the two services.
4. **Read logs by trace ID.** Find logs sharing the same `trace_id`, then use `span_id` to narrow down to the specific step. Inspect sanitized error details, timestamp, and deployed version.
5. **Cross-check and confirm hypotheses.** Check metrics of the dependent service, related traces, and deployment changes. A slow span shows where time was spent; additional evidence from logs, metrics, or the dependent system is needed to determine the root cause.
6. **Verify after remediation.** Re-check throughput, errors, latency percentiles, and sample traces. Ensure data continues flowing through the Collector without dropped signals.

For example, if the `inventory.reserve` span takes 1.8 seconds while other steps take only tens of milliseconds, the inventory service may be slow or the connection to inventory may be having issues. The trace identifies the call to investigate; the inventory service's metrics tell whether the issue is widespread; logs by trace ID supply controlled error codes or timeout details. Three data sources pointing in the same direction make remediation decisions far more reliable.

## 10. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Putting IDs or dynamic values in span names | Hard to group traces and inflates span name count | Use stable names based on operation or route template |
| Attaching user ID or order ID to metrics | Cardinality grows rapidly, wasting backend resources | Only use analysis dimensions with small value sets |
| Creating spans for every tiny function | Noisy traces, obscuring business boundaries | Instrument operationally meaningful steps |
| Not propagating context across async or messaging | Traces split into disconnected pieces | Use propagation and restore context at the processing site |
| Having only traces without metrics | Hard to tell whether an anomaly is widespread | Collect aggregated metrics for traffic, errors, and duration |
| Having only logs without trace context | Hard to link logs to the exact execution | Emit `trace_id` and `span_id` consistently |
| Sending every trace with 100% sampling at high load | Increases network, storage, and processing costs | Choose head or tail sampling per requirements |
| Enabling logs exporter without a log bridge/appender | No log records exported as expected | Verify logging integration and data arriving at the Collector |
| Not monitoring the Collector | Telemetry may be lost without noticing | Monitor queues, exporter errors, memory, and dropped data |

## 11. Pre-Production Verification Checklist

For a critical business action, verify the following points:

- Traces cover service entry points and primary dependency calls.
- Business spans have stable names, sensible parent-child relationships, and recorded error statuses.
- Context is propagated across HTTP, message brokers, and relevant asynchronous boundaries.
- Resource attributes accurately identify the service, version, and environment.
- Metrics capture throughput, errors, and duration distribution with controlled cardinality.
- Logs can be searched by trace ID and span ID; sensitive data is stripped or protected.
- Sampling matches load and investigative needs; downstream traces honor the parent's context.
- The Collector receives all enabled signals, exports successfully to backends, and is itself monitored.

When these conditions are met, a business action is no longer an isolated log line. It becomes a traceable journey, metrics that measure trends, and logs searchable with exact context. That is the foundation for diagnosing cross-service issues in Java/Spring Boot applications using OpenTelemetry.
