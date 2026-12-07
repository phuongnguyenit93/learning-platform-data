# From Alerts or Anomalous Metrics to Investigative Data

Metrics, traces, and logs answer three different questions when a service experiences an incident. Metrics show what is changing and how broad the impact is. Traces show which components a request traversed and which step was slow or failed. Logs provide detailed events recorded while components processed the request.

Observability becomes far more valuable when you can move from an alert or anomalous metric to the right trace, and from that trace to the related log records. OpenTelemetry supports these links through consistent Resource attributes, trace context in logs, and exemplars in metrics. Correlation must be designed across the Java/Spring Boot application, SDK, Collector, and backends; merely enabling all three signals does not automatically connect them.

This lesson walks through the investigation workflow from alert to metric, metric to trace, and trace to logs; how to configure correlation in Java/Spring Boot; the roles of exemplars, Trace ID, and Span ID; and constraints imposed by sampling, cardinality, clocks, and retention.

## 1. Role of Each Signal During Investigation

Each signal provides a distinct view of the same system:

| Signal | Primary question | Common data |
|---|---|---|
| Metrics | What is abnormal and how widespread is the impact? | Request rate, error rate, latency, saturation |
| Traces | Where did a specific request go and which step was slow? | Spans, parent-child relationships, duration, status |
| Logs | What event did a component record while the request ran? | Errors, exceptions, business events, diagnostic context |

For example, a dashboard shows p95 latency rising for the checkout service. Metrics help determine when the anomaly started, which route is affected, and whether error rate rose alongside it. Traces reveal the request stalled on an HTTP client call to the payment service. Logs linked to that span reveal timeouts, error codes, or retry details.

~~~text
Alert: checkout p95 latency spike
              |
              v
Metrics: route, service, environment, time window
              |
              v
Exemplar / trace context
              |
              v
Trace: request -> checkout -> payment client
              |
              v
Logs: matching trace_id / span_id
              |
              v
Root cause and blast radius
~~~

Not every metric point has a corresponding trace, and not every log record belongs to a trace. Correlation helps locate related data when context exists; it does not merge the three signals into a single data type.

## 2. Starting from an Alert and Anomalous Metric

A useful alert must provide enough context for the on-call engineer to find the right telemetry sequence. An alert that merely says "high latency" is usually insufficient to identify the service, route, environment, and time window to investigate.

Information an alert should include:

- Affected service or workload.
- Environment and deployment region.
- Metric and trigger condition.
- Relevant route, operation, or dimension group if available.
- Start time, evaluation window, and dashboard link.
- Severity and link to a runbook if available.

Resource attributes such as `service.name`, `service.namespace`, `service.version`, and `deployment.environment.name` consistently identify the workload across metrics, traces, and logs. Dimensions like HTTP method, route, or status code help narrow down the cause.

### 2.1. Choosing Metric Dimensions That Aid Investigation

A request duration metric can be sliced by service, route, method, and environment. These dimensions usually help locate anomalies without creating excessive time series.

Illustrative PromQL query for p95 histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service_name, http_route) (
    rate(http_server_request_duration_seconds_bucket[5m])
  )
)
~~~

Metric and label names in this example depend on how the backend translates OTLP metrics into Prometheus naming. Verify the actual names in your backend. Avoid assuming every system preserves semantic-convention dots or converts labels identically.

Once metrics show which route has elevated latency, use the same route and service to filter traces. If the alert carries only service name without route, start from the service and narrow down by trace duration, span name, and attributes.

### 2.2. Do Not Put Trace ID into Metric Labels

Trace ID, Span ID, and request ID have very high cardinality. Adding them to metric attributes can create a new time series per request, drastically inflating storage and query costs.

Metrics should use dimensions with bounded value sets, for example:

- `service.name`
- `deployment.environment.name`
- `http.request.method`
- `http.route`
- `http.response.status_code`

Trace ID and Span ID belong in traces or log records, and are linked to metrics via exemplars when supported by the backend.

## 3. From Metric to Trace Using Exemplars

An exemplar is a sample attached to a metric datapoint or aggregation, typically carrying trace context so users can pivot from a metric to a representative trace.

For example, a histogram records latencies across thousands of requests. Instead of storing Trace ID as a metric label on every request, the metrics backend can store exemplars for selected observations along with their Trace ID and Span ID. When inspecting an anomalous metric point, operators can pick an exemplar to open the associated trace.

~~~text
Metric histogram
  service.name = checkout
  http.route = /orders
  p95 latency = 1.8 s
       |
       +-- Exemplar A: trace_id = 4bf9...
       |
       +-- Exemplar B: trace_id = 8a21...
                         |
                         v
                  Trace backend
                         |
                         v
                 Trace detail view
~~~

An exemplar is neither a complete copy of metric observations nor a list of all requests. It is a bounded sample linking metrics to traces.

### 3.1. Conditions for Exemplars to Be Useful

For metric-to-trace navigation to work:

1. The SDK or instrumentation generates exemplars with trace context when appropriate.
2. The metrics pipeline preserves exemplars during export.
3. Collector processors do not strip or drop exemplars.
4. The metrics backend supports ingesting and storing exemplars.
5. The trace backend holds the corresponding trace and the user has read access.
6. The UI or dashboard is configured to open traces by Trace ID.

Not every SDK, exporter, Collector processor, or backend fully supports exemplars. Verify the actual capabilities of your deployed versions and configuration.

### 3.2. Exemplars Do Not Replace Metric Attributes

Metric attributes group and aggregate time series. Exemplars retain sample links to traces. Their purposes are distinct:

| Component | Purpose |
|---|---|
| Metric attributes | Group measurements by service, route, method, region |
| Metric value | Represent count, sum, bucket, or measured value |
| Exemplar | Take users from a metric observation to a representative trace |

Do not add Trace ID to attributes merely because the backend does not yet render exemplars. Check the SDK, OTLP path, and backend capabilities before choosing an alternative.

### 3.3. Sampling Affects Exemplars

Exemplars usually require a retrievable trace context. If a trace is dropped by sampling or is not retained in the trace backend, the link can point to a nonexistent trace.

Distinguish between:

- SDK head sampling may skip recording the trace from the start.
- Tail sampling in the Collector may drop a trace after the SDK generated spans.
- Metric datapoints can still be retained even when the corresponding trace is not stored.
- The backend may expire trace retention before metric exemplar retention expires.

Therefore, exemplars are a helpful investigative path, though they do not guarantee every link opens a trace. Sampling and retention designs must factor in investigative needs.

## 4. Trace Context Bridges Spans and Logs

Standard OpenTelemetry trace context contains Trace ID, Span ID, and trace flags. When a log is emitted while a span is active, logging instrumentation can attach Trace ID and Span ID to the log record.

These two fields enable backends to correlate logs with traces:

- Trace ID identifies the trace containing the request.
- Span ID identifies the active span at the moment the log was written.
- Trace flags carry control bits such as the sampled flag per W3C Trace Context.

Example log record with correlation fields:

~~~json
{
  "timestamp": "2026-12-05T09:15:21.410Z",
  "severity_text": "ERROR",
  "body": "Payment authorization timed out",
  "resource": {
    "service.name": "checkout"
  },
  "attributes": {
    "logger.name": "com.example.checkout.PaymentClient",
    "error.type": "TimeoutException"
  },
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

This is an illustrative structural example. In the OpenTelemetry Logs data model, Trace ID and Span ID are correlation fields on the log record; backends can render them as links to the trace.

### 4.1. Why Attach Span ID and Not Just Trace ID?

Trace ID leads investigators to the entire trace. Span ID pinpoints the exact active span when the log was written.

A single request can include many spans: HTTP server, business operation, HTTP client, JDBC, and messaging. With only a Trace ID, investigators must manually search for the right span. Including Span ID opens the exact span and places logs at the right execution step.

### 4.2. Logs Outside Span Context

Some logs are emitted outside a request context, such as startup logs, scheduler logs, or background maintenance. These logs may have no Trace ID or Span ID.

Never fabricate a fake Trace ID to make logs look correlated. If background work has its own operation context, create an appropriate span or use a meaningful business correlation ID. If no context exists, leave the log as a standalone record.

## 5. Propagating Context Across Services

Trace context can connect spans only when propagated across service boundaries. Over HTTP, W3C Trace Context typically uses headers such as `traceparent` and `tracestate`.

~~~text
Client service
  |
  | traceparent: 00-<trace-id>-<span-id>-01
  v
HTTP request
  |
  v
Server service
  |
  +-- Extract remote parent context
  |
  +-- Create server span in same trace
  |
  +-- Log record contains trace_id / span_id
~~~

The Java Agent normally instruments popular HTTP frameworks automatically and performs context inject/extract when supported by the integration. With custom libraries or protocols, developers may need to instrument manually and invoke the appropriate propagators.

### 5.1. Context Propagation in Java

When using the OpenTelemetry API, capture the current context to create child spans and ensure the scope is closed after the operation completes.

~~~java
Span span = tracer.spanBuilder("checkout.validate-order").startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder();
    logger.info("Order validation completed");
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

This example illustrates setting a span as current during processing. Logging instrumentation can read the current context to attach Trace ID and Span ID to log records if configured to support it.

Do not concatenate Trace ID into log messages manually when logging integrations already provide structured correlation fields. Structured data allows backends to filter and link reliably.

### 5.2. Context in Asynchronous Processing

In Java, context can be lost when work shifts to an executor, callback, or another thread if the library does not propagate context automatically. Background task spans then lose their parent-child link and log records lack trace correlation.

Use instrumentation or context propagation mechanisms suited to the executor/framework. Avoid relying solely on manual `ThreadLocal` code that ignores task lifecycles, as context can leak across requests if not restored properly.

### 5.3. Baggage Does Not Replace Trace ID

Baggage carries key-value context across services, typically for metadata that needs to be shared. Baggage is not a trace identifier and does not replace `traceparent`.

Never place tokens, passwords, emails, personal information, or secrets into baggage. Baggage can propagate to many services and may be logged if instrumentation is configured to do so.

## 6. Resource Attributes Help Find the Same Service Across All Three Signals

Resource describes the telemetry-emitting entity. To investigate across metrics, traces, and logs, key Resource attributes must be consistent.

Example:

~~~text
service.name = checkout
service.namespace = commerce
service.version = 2.4.1
deployment.environment.name = production
cloud.region = ap-southeast-1
~~~

The same service can emit:

- Metric datapoints with the Resource attributes above.
- Spans carrying the same Resource.
- Log records carrying the same Resource when the log pipeline attaches the corresponding Resource.

When a backend converts Resource attributes into labels or fields, naming rules may vary. Confirm how your backend represents Resources and use the same conventions across dashboards, alerts, and queries.

### 6.1. `service.name` Must Be Stable and Meaningful

`service.name` is the primary key for grouping telemetry by service. Do not use hostname, Pod UID, or instance ID as the service name if replicas should group into one logical service.

Use `service.instance.id` or appropriate process/container attributes to distinguish instances. Resource naming should follow OpenTelemetry semantic conventions and remain consistent across the Java Agent, SDK, and Collector.

### 6.2. Avoid Per-Request Resource Attributes

Never put Trace ID, request ID, user ID, or specific routes into Resource. Those values change per request and fragment Resource identity.

Route and method belong in span attributes or datapoint attributes. Trace ID belongs in trace context; business request correlation can belong in log/span attributes per data policy.

## 7. Semantic Conventions Make Queries Consistent

Semantic conventions standardize attribute and metric names across libraries, frameworks, and languages. If one service uses `http.route`, another uses `route`, and a third uses `url.path`, building shared dashboards and queries becomes difficult.

Common HTTP attributes:

| Attribute | Meaning |
|---|---|
| `http.request.method` | HTTP method |
| `http.route` | Normalized route template |
| `http.response.status_code` | HTTP status code |
| `server.address` | Server address |
| `service.name` | Service emitting telemetry |

Use route templates such as `/orders/{orderId}` instead of URL paths containing actual IDs. This keeps metric cardinality low and queries uniform.

### 7.1. Do Not Confuse Route Templates with Full URLs

Full URLs can contain query parameters or sensitive data. Putting full URLs into metric dimensions increases cardinality and risks leaking information.

Prefer standardized semantic attributes. If the backend uses a different naming format after ingestion, document that mapping in the dashboard/query layer.

### 7.2. Aligning Resources and Attributes in the Collector

The Collector can use processors to normalize Resource or record attributes before export. When renaming keys, ensure metrics, traces, and logs are handled compatibly.

If you rename `service.name` only in traces while metrics keep a different name, alerts may fail to locate traces by service. Inspect each signal pipeline rather than assuming a processor applies to all of them.

## 8. Investigation Workflow from Alert to Root Cause

A practical workflow can be broken into the following steps:

### Step 1: Confirm the Alert and Blast Radius

- Confirm whether the alert is active or already self-recovered.
- Check service, environment, region, and route.
- Inspect the metric baseline, current level, and start time.
- Compare latency, error rate, and traffic volume.

A p95 spike at near-zero traffic means something very different from a p95 spike during surging request rates. Review related metrics before picking sample traces.

### Step 2: Select a Time Window and Dimensions

Use the same time window across metrics, traces, and logs. Pick the matching service/route/status. If the dashboard allows, filter by instance or zone to determine whether the issue affects one replica or is widespread.

Ensure system clocks are synchronized. Time drift across services, Collectors, and backends can cause logs or spans to appear outside the investigated window.

### Step 3: Open a Trace from an Exemplar or Query Traces

If the metrics backend displays exemplars, select an exemplar in the anomalous region to open a trace. If no exemplar is available, search traces by:

- Service name.
- Span name or route.
- Time range.
- Duration exceeding a threshold.
- `ERROR` status or exception attributes.

Sample traces should represent affected requests. Do not pick an arbitrary trace outside the alert's route or time window.

### Step 4: Identify the Slow or Failing Span

Inside the trace, compare child span durations with the parent span. Look for operations with long wait times, error statuses, or retries. Inspect parent-child relationships to determine whether latency originates in the current service or a downstream dependency.

Do not sum all child span durations to calculate request duration; spans can run in parallel or overlap.

### Step 5: Open Logs Using Trace ID and Span ID

From the problematic span, use Trace ID and Span ID to fetch matching log records. Check exceptions, timeouts, retries, business state, and dependency messages.

If logs have only Trace ID, filter the whole trace and use timestamps/loggers to locate the relevant section. If logs carry Span ID as well, narrow directly to the exact span.

### Step 6: Inspect Downstream Service Data

If the slow span is an HTTP client or messaging producer, look for the server/consumer span with the same Trace ID in the target service. If missing, check propagation headers, sampling, and trace retention.

A missing downstream span does not always mean the request never arrived. Instrumentation might be disabled, context might not have propagated, sampling might have dropped the trace, or the backend might not have ingested it yet.

### Step 7: Verify the Cause with Additional Metrics and Logs

Once a likely cause is identified, return to metrics to verify whether dependency/route errors or latency spiked concurrently. Use logs to verify specific events and confirm the scope of impact.

A single trace is only one sample. Before concluding a systemic incident, inspect multiple traces and aggregate metrics over the same window.

## 9. Configuring Logs for Trace Correlation in Java/Spring Boot

There are multiple ways to integrate OpenTelemetry Logs with Java logging frameworks. The Java Agent can instrument certain logging frameworks and inject correlation fields into MDC or log records depending on version and configuration. Spring Boot commonly uses SLF4J with Logback or Log4j2; configuration depends on the log backend and integration in use.

### 9.1. Structured Logging

Prefer structured logs over free-form text strings. Fields such as timestamp, severity, logger name, service name, Trace ID, Span ID, and message enable precise backend searches.

Illustrative JSON log example:

~~~json
{
  "timestamp": "2026-12-05T09:15:21.410Z",
  "severity": "ERROR",
  "service": "checkout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "message": "Payment authorization timed out"
}
~~~

This is an example format for a log backend. When exporting via OpenTelemetry Logs, fields must map to LogRecord and Resource per the data model; the external JSON schema need not be identical.

### 9.2. MDC Correlation

Some Java instrumentation integrations populate Trace ID and Span ID into MDC so Logback/Log4j2 patterns print them. When using MDC, check:

- Does the integration support the running logging framework and version?
- Are correlation fields updated with the current span?
- Is MDC restored/cleared when threads are reused?
- Do async appenders preserve context across thread switches?
- Does the Collector parse fields into structured log attributes?

Never populate an MDC key from a stale trace ID or store context in a static field. Context must remain bound to the active operation and be properly restored after the request finishes.

### 9.3. Avoid Arbitrarily Logging Full Context

Do not dump entire baggage maps, request headers, or context objects into logs. Select only fields needed for investigation that are approved for privacy. Trace ID/Span ID are generally sufficient to correlate telemetry; user-identifying data must follow dedicated policies.

## 10. Collector Preserving Links Across Signals

The Collector can receive traces, metrics, and logs through separate pipelines. During processing, avoid stripping correlation fields or Resource attributes needed by the backends.

Example pipeline structure:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
    spike_limit_percentage: 15

  batch:
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: traces-backend:4317
    tls:
      insecure: true

  otlphttp/metrics:
    endpoint: http://metrics-backend:4318

  otlphttp/logs:
    endpoint: http://logs-backend:4318

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp/traces]

    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/metrics]

    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlphttp/logs]
~~~

This is an illustrative configuration. Replace endpoints, TLS, and components to match your backend, distribution, and Collector version. The pipelines are independent yet preserve the same Resource identity and trace correlation provided incoming data carries those fields.

### 10.1. Avoid Dropping Exemplars

Some processors or format conversions may drop exemplars. When metric-to-trace navigation matters, verify exemplars after each processing stage and in the final backend.

### 10.2. Avoid Stripping Trace Context from Logs

When using transform/filter processors to reduce log volume, do not delete Trace ID and Span ID when they serve as key investigative links. When applying redaction policies, distinguish technical correlation fields from personal data or secrets.

### 10.3. Do Not Assume the Collector Invents Correlation

The Collector can process and forward existing fields. It cannot accurately infer a Trace ID for a log record lacking context, nor synthesize a representative exemplar for a metric observation if the pipeline lacks the necessary data.

Correlation must originate at the source or appropriate instrumentation and then be preserved through the pipelines.

## 11. Sampling and Retention: Why Might a Link Fail to Open?

A metric exemplar may carry a Trace ID while the trace cannot be found in the backend. Common causes:

- Trace was dropped by head sampling in the SDK.
- Tail sampling in the Collector dropped the trace by policy.
- Trace exporter failed or its queue filled up.
- Trace backend has not finished ingesting yet.
- Trace retention expired.
- UI opened the wrong tenant, project, or data source.

Logs can also expire before traces or vice versa. Align retention with investigative needs and cost constraints.

### 11.1. Sampling Must Consider Investigative Needs

Head sampling reduces span volume right at the SDK. If a trace is not selected, its spans may never reach the Collector. Tail sampling allows deciding after the Collector receives the trace, though it must buffer trace data in memory while evaluating policies.

When using tail sampling, ensure all spans of the same trace route to the same collector decision point using a supported topology. If spans of a trace scatter across multiple tail-sampling instances without proper routing, decisions may rely on incomplete data.

### 11.2. Exemplars and Sampled Traces

An exemplar can point to a trace that no longer exists or was not stored due to sampling. The UI should handle this gracefully so operators realize the trace is unavailable rather than mistaking it for a broken integration.

### 11.3. Retention Must Cover the Investigation Window

If metrics are kept for 30 days while traces are kept for only 2 days, an alert investigated late may have no sample traces left. Logs may have yet another retention window.

Choose retention based on:

- Incident detection and response time.
- Handoff/triage time for on-call or specialist teams.
- Audit requirements and storage policies.
- Per-signal cost.
- Sampling rates and actual volume.

## 12. Clock Synchronization and Time Windows

Metrics, traces, and logs are commonly queried by time. If node clocks drift out of sync, events from the same request may appear out of order or outside dashboard time windows.

Sources of time drift:

- Hosts or VMs not synchronized with NTP.
- Containers inheriting skewed host clocks.
- Multi-region services experiencing clock skew.
- Log timestamps generated by the application while observed time is recorded at the Collector.
- Backend ingestion or indexing lag.

Log records can carry both an event timestamp and an observed timestamp. When investigating, distinguish when the event occurred from when the observability system received the log.

Use time windows padded before and after the alert. If the dashboard allows, widen the time window and then filter by Trace ID to avoid missing records due to clock skew or ingestion lag.

## 13. Common Signal Correlation Failures

| Symptom | Possible cause | What to check |
|---|---|---|
| Alert names service, but no traces found | Inconsistent Resource attributes or traces not stored | Compare `service.name`, environment, and trace retention |
| Metric has no exemplar links | Unsupported by SDK/backend or exemplars stripped in pipeline | Check exemplars in SDK, OTLP, Collector, and backend |
| Exemplar opens nonexistent trace | Sampling dropped trace, ingestion lag, or retention expired | Check sampling policy and trace storage |
| Trace exists, but no logs found | Logging integration failed to inject context or log pipeline dropped fields | Check Trace ID/Span ID in log records |
| Log has Trace ID, but opens wrong span | Missing Span ID or log emitted outside span scope | Check current context and correlation fields |
| Downstream service has different Trace ID | Propagation headers not injected/extracted | Check `traceparent`, instrumentation, and custom HTTP clients |
| Async task is not linked to trace | Context not propagated across executor/callback | Check async instrumentation and context scopes |
| Metrics suffer cardinality spike | Request ID or Trace ID added to metric attributes | Move correlation to exemplars or traces/logs |
| Queries fail to match across backends | Semantic attributes renamed or Resource mapping differs | Check mappings and label conventions |
| Logs and traces show misaligned times | Clock skew or ingestion delay | Verify NTP and widen the time window |
| Errors appear on only one replica | Filtered by service without instance/zone | Add instance/zone dimensions to isolate |
| Trace link opens wrong tenant | UI uses a different datasource or tenant context | Verify backend routing and access permissions |

## 14. Signal Correlation Design Checklist

- [ ] Alerts include service, environment, metric, time window, and dashboard link.
- [ ] Metrics use dimensions with controlled cardinality.
- [ ] Trace ID and request ID are not used as metric labels.
- [ ] SDK and backends preserve exemplars when metric-to-trace navigation is needed.
- [ ] Trace backend can be queried by Trace ID.
- [ ] Logs are emitted within span context carrying Trace ID and Span ID.
- [ ] Java logging integration preserves context via MDC or structured log records.
- [ ] HTTP propagation uses W3C Trace Context or an agreed propagator.
- [ ] Async executors/callbacks propagate context across their lifecycle.
- [ ] Resource attributes are consistent across traces, metrics, and logs.
- [ ] Semantic conventions are used consistently for HTTP and service attributes.
- [ ] Collector processors do not inadvertently strip exemplars or correlation fields.
- [ ] Sampling policies align with investigative requirements.
- [ ] Retention of metrics, traces, and logs covers incident response windows.
- [ ] Host/node clocks are synchronized.
- [ ] Dashboards support opening traces from exemplars and opening logs from Trace ID/Span ID.
- [ ] End-to-end verification tests a request producing metrics, traces, and logs together.

## 15. Hands-On Exercise: Investigating a Checkout Latency Spike

Suppose an alert reports elevated checkout p95 latency on route `/orders/{orderId}` in production.

Follow the workflow:

1. Open the metrics dashboard and confirm latency increased during the alert window.
2. Filter by `service.name=checkout`, `deployment.environment.name=production`, and `http.route=/orders/{orderId}`.
3. Inspect request rate and error rate to determine whether the anomaly is latency-only or accompanied by errors.
4. Select an exemplar with a Trace ID if supported by the backend.
5. Open the trace and identify the span with the highest duration on the critical path.
6. If that span is an HTTP client call to `payment`, inspect the server span in the payment service using the same Trace ID.
7. Open logs using Trace ID and Span ID from the client/server spans.
8. Look for timeouts, retries, or exceptions in the log records.
9. Return to metrics to verify whether the payment service's latency/error rate rose over the same timeframe.
10. Compare several additional traces to determine whether this is an isolated request or a broader trend.

Investigation findings to document:

- Alert and time window.
- Affected service, route, region, or instance.
- Anomalous metric and magnitude of change.
- Trace ID and slow span.
- Related log records and exceptions.
- Dependency or processing step identified as the cause.
- Metric evidence showing scope of impact.
- Remediation actions and how the fix will be verified.

This exercise is complete when you can go from an alert to a representative trace, open log records attached to the span, and return to metrics to verify the scope of impact.

## Conclusion

Effective investigation starts from a contextual alert, uses metrics to determine scope and timeframe, uses exemplars or queries to open a trace, and uses Trace ID and Span ID to locate related logs. Consistent Resource attributes and semantic conventions identify the same service across all three signals; propagation carries traces across services; sampling, retention, and clock synchronization determine whether data is available when needed. When these junctions are designed properly across Java/Spring Boot, SDK, Collector, and backends, operators can move from anomalous signals to concrete evidence without inflating metric cardinality with unique identifiers.