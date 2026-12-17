# Relationship Between Traces, Logs, Metrics, and Identifiers Used for Correlation

When a distributed system experiences an incident, each observability data type typically answers a different part of the question. Metrics indicate where latency or error rates are rising; logs record events and detailed messages at processing time; traces show which services a request traversed and how much time was spent in each operation. To investigate quickly, these three signals must be linked using context and consistent identifiers.

In the Jaeger v2 module, OpenTelemetry provides the mechanism to create and propagate trace context across services. Jaeger v2 ingests traces over OTLP, processes them through a pipeline, and provides trace storage, querying, and visualization. Logs and metrics are typically stored in their own backends; trace IDs, span IDs, resource attributes, and metric exemplars allow navigating across backends. Understanding the role of each signal and identifier type is therefore essential to building an observability workflow that traces from an alert down to root cause.

## 1. Three Complementary Observability Signals

### Metrics: Detecting Trends and Impact Scope

Metrics are numerical measurements aggregated over time. A metric typically has a name, data type, unit, and a set of attributes used for grouping. Metrics help answer questions such as:

- Is the failed request rate rising?
- How is API p95 or p99 latency changing?
- Are request counts, pending tasks, or resource usage crossing thresholds?
- Does the incident affect one service, one version, or the entire cluster?

Common metric types include counters (monotonically increasing values), gauges (point-in-time values), histograms (distributions of measurements such as duration), and related aggregations. For example, an HTTP duration histogram might show p99 climbing from 200 ms to 2 seconds. It confirms a latency issue exists, yet by itself cannot explain which specific request is slow or which dependency caused that latency.

### Logs: Recording Events and Details

A log is a record of an event occurring at a specific point in time. Logs usually carry a timestamp, severity level, message, and structured fields. For example, a log might record a payment call timeout, an upstream status code, an operation name, and partial error details.

Logs are well suited to answering "what happened in this component?". However, when a single request passes through multiple services, logs from different services may live in separate systems. If logs do not carry trace context or shared correlation keys, locating the right related records takes time.

### Traces: Reconstructing a Request's Journey

A trace is a collection of spans describing an execution path across components. Each span represents an operation with start and end times, status, attributes, and relationships to other spans. Traces help determine which services a request passed through, the call order, which operation was slow, and where errors appeared.

Jaeger focuses on the trace signal. When corresponding logs or metrics are needed, operators typically open the integrated log or metric backend in dashboards and pivot to related data via trace ID, span ID, timestamp, service, and exemplars.

| Signal | Primary Question | Example |
|---|---|---|
| Metric | How often does the issue occur and how broad is the impact? | HTTP p99 latency increased, 5xx rate spiked |
| Log | What specific event or error occurred? | Recorded timeout calling the payment provider |
| Trace | Where did the request go and at which step was time spent? | Span calling payment accounts for most of the request duration |

No single signal completely replaces the other two. Metrics detect and quantify trends; traces locate the problematic execution segment; logs add detailed event context.

## 2. Common Identifiers

Many systems use the term "correlation ID" for different identifiers. Understand the scope of each identifier before using it as a search or join key.

| Identifier | Scope | Purpose |
|---|---|---|
| `trace_id` | One trace | Groups spans belonging to the same trace journey |
| `span_id` | One span inside a trace | Identifies the exact recorded operation |
| `parent_span_id` | Relationship between child span and parent span | Traces the span tree and call context |
| `request_id` | Typically one request at an application boundary | Locates the request in logs or gateway systems |
| `correlation_id` | A business flow or group of related activities, per app convention | Ties multiple requests or events in the same business process |
| `message_id` | One message in a broker or queue | Identifies a specific message during publish/consume |
| `user_id` or `tenant_id` | A business entity | Analyzes by user/tenant when permitted |

`trace_id` and `span_id` belong to the distributed tracing model. Under W3C Trace Context, a trace ID is 16 bytes (32 hex characters) and a span ID is 8 bytes (16 hex characters). Spans within the same trace share the trace ID; each span has its own span ID. `parent_span_id` references the parent span and is not a trace-wide shared ID.

`request_id` and `correlation_id` are typically defined by the application, gateway, or business platform. A request ID may be generated before tracing starts, may exist even when tracing is disabled, and may differ from the trace ID. A correlation ID can persist across multiple requests or messages in the same business workflow. Do not assume these identifiers are identical merely because they appear together in logs.

For example, a user submits an order creation request. The gateway assigns a `request_id` to the HTTP request. The application creates a trace and records `trace_id` for the processing path. After the order is created, a message is sent to the fulfillment system; the message gets its own `message_id` while carrying the order's correlation ID. The consumer may start a new trace for the async task and link it to the prior trace using a span link or the correlation ID in business data.

## 3. Trace Context and Propagation

For services to participate in the same trace, they must pass trace context across communication boundaries. OpenTelemetry provides propagation mechanisms; W3C Trace Context is the standard for HTTP. The `traceparent` header carries the trace ID, the parent context's span ID, and trace flags. `tracestate` can carry additional ecosystem-specific tracing information.

Example:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

When a service receives a request, instrumentation extracts the context and creates a new server span. The new span continues using the current trace ID and sets the remote span ID as its parent. When the service calls downstream, client instrumentation injects the new context into the outgoing request. This links spans into one trace.

Propagation must be configured for every transport type:

- HTTP passes context via headers.
- gRPC passes context via metadata.
- Message brokers must inject context into message headers on publish and extract it on consume.
- Scheduled or independently triggered jobs must explicitly decide whether to start a new trace or link to prior context.

W3C Baggage can carry key/value pairs alongside context, such as a business workflow ID. Baggage is not a trace ID and does not automatically become a span attribute or log field. Applications must explicitly copy needed values into logs or spans. Propagate only necessary data and never put tokens, passwords, or sensitive personal information into baggage.

If a proxy strips `traceparent`, a consumer fails to extract context, or a service unintentionally starts a new trace, the trace can split. In that case, a business correlation ID may still help find related events, though it cannot replace span relationships and timing inside a trace.

## 4. Attaching Trace Context to Logs

A log entry can be correlated directly to a trace when it carries the corresponding `trace_id` and `span_id`. When a log is emitted while a span is active, logging libraries integrated with OpenTelemetry can read the current context and add these fields to the record. In the OpenTelemetry Logs Data Model, these fields are typically represented as `TraceId`, `SpanId`, and `TraceFlags`.

Example structured JSON log:

```json
{
  "timestamp": "2026-12-08T10:15:30.125Z",
  "severity": "ERROR",
  "service.name": "payment-service",
  "service.version": "2.4.1",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-8f31c2",
  "message": "Payment provider timed out",
  "error.type": "UpstreamTimeout",
  "http.response.status_code": 504
}
```

These values are illustrative only. In practice, field names must align with your log backend schema and organizational conventions. `service.name` identifies the service emitting the log; `trace_id` leads operators to the trace; `span_id` identifies the span closest to the event; `request_id` supports searching by application convention.

If a log is written when no span is active, trace ID and span ID may be empty. This is normal for application startup logs, standalone tasks, or uninstrumented components. Do not assign an arbitrary trace ID just to make every log share the same structure. For asynchronous work, propagate context via messages or record an appropriate correlation ID.

When configuring links from a log backend to Jaeger, `trace_id` can open the trace and `span_id` can highlight the span if the UI supports it. Before creating links, verify the ID format, field names, environment, and corresponding Jaeger address. A valid trace ID from staging should not accidentally open production Jaeger.

## 5. Linking Metrics to Traces with Exemplars

Metrics are typically aggregated data. A histogram of HTTP request duration may contain thousands of measurements over a time interval; the metric store does not keep a dedicated trace for every measurement. An **exemplar** provides a sample reference from a metric measurement to the related trace context, usually including the trace ID and sometimes the span ID along with the observed value.

For example, a dashboard shows p99 of `http.server.request.duration` rising. If the metric backend stores exemplars and the UI supports them, operators can click a sample point on the chart and open the corresponding trace in Jaeger. The trace reveals which services the sample request visited and which span took the time.

Conceptual flow:

```mermaid
flowchart TD
    A[Metric dashboard detects p99 spike] --> B[Select measurement exemplar]
    B --> C[Extract trace_id and span_id]
    C --> D[Open trace in Jaeger]
    D --> E[Identify slow span or dependency]
    E --> F[Search logs by trace_id/span_id]
    F --> G[Inspect detailed errors and events]
```

An exemplar is not a full copy of a trace, nor is every single measurement guaranteed to have an exemplar. It is a sample link enabling navigation from aggregated data to a concrete example. Exemplar visibility and querying depend on the SDK, metric reader/exporter configuration, metric backend, and dashboard.

When metrics are exported through OpenTelemetry, pipeline configuration must preserve exemplars if the backend and exporter support them. If exemplars are dropped during a transformation step, metrics may still display normally, but the jump from chart to trace will stop working.

### Do Not Use Trace IDs as Metric Labels

Do not add continuously changing values like `trace_id`, `span_id`, `request_id`, or `user_id` as metric labels. Every new value creates a new time series, exploding cardinality, memory consumption, and query cost. Metrics should use attributes with bounded, stable value sets such as `service.name`, `http.request.method`, normalized routes, status class, or environment name.

Exemplars solve the linking requirement without turning each trace into its own time series. Metrics stay aggregated by low-cardinality labels while exemplars attach selected measurements to their corresponding traces.

## 6. Standardizing Attributes for Cross-Signal Correlation

Signals join cleanly only when they describe services and environments consistently. OpenTelemetry uses resource attributes to describe telemetry sources. Commonly useful attributes include:

| Attribute | Meaning | Value in Correlation |
|---|---|---|
| `service.name` | Service name | Groups traces, logs, and metrics by service |
| `service.namespace` | Service namespace | Distinguishes identically named services in different systems |
| `service.version` | Application version | Compares errors or latency after deployments |
| `deployment.environment.name` | Deployment environment | Prevents mixing dev, staging, and production data |
| `k8s.namespace.name` | Kubernetes namespace | Isolates workloads |
| `k8s.pod.name` | Pod name | Investigates a specific instance when needed |
| `cloud.region` | Infrastructure region | Compares behavior across regions |

Set a stable `service.name` for each service and apply the same convention across logs, metrics, and traces. Do not use Pod name as the primary service identity because Pods change on rollouts or reschedules. Pod name remains useful for per-instance investigation, paired with service identity.

Fields with dynamic values such as URLs containing resource IDs should be normalized into route templates, e.g., `/orders/{orderId}`. This keeps operation names and metric labels bounded while preventing business data leakage into telemetry.

## 7. Investigation Workflow from Metrics to Logs via Jaeger

A practical workflow can start from a metric alert and end at the logs of the failing span:

1. **Detect via metrics.** A dashboard or alert shows error rate, p95/p99 latency, saturation, or request volume shifting abnormally. Note the service, operation, environment, and time window.
2. **Select a representative trace.** If exemplars exist, open a trace from an exemplar. Otherwise, search in Jaeger by service, operation, time, duration, and relevant tags. If a trace ID is already in logs, search directly by ID.
3. **Inspect the trace in Jaeger.** Identify the root span, find error or abnormally slow spans, and follow parent-child links and dependencies. Check both client and server spans on both sides of a call.
4. **Open matching logs.** Filter logs by `trace_id` for the entire trace; add `span_id` to narrow down to one operation. Cross-check timestamp, severity, error type, and service identity.
5. **Check scope.** Compare traces and logs against metrics by service, version, route, and environment. Determine whether the failure happens on one instance, one version, or the whole service.
6. **Verify the hypothesis.** Inspect multiple related traces and logs to verify the cause. A single exemplar is a sample, not proof that every request behaves identically.

For example, `order-service` metrics report a sharp p99 jump after a deployment. An exemplar opens a trace with root span `POST /orders`; a child span calling `payment-service` accounts for nearly all the duration. In Jaeger, the payment server span has status `ERROR`. The operator takes the trace ID and span ID to search logs and finds multiple `UpstreamTimeout` entries at the same time. Comparing `service.version` shows the error concentrates on the new version. All three signals contribute evidence: metrics detected the shift, the trace isolated the dependency, and logs pinpointed the specific error.

## 8. Integration Architecture with Jaeger v2

Jaeger v2 ingests traces through a pipeline based on the OpenTelemetry Collector. Receivers accept OTLP; processors can batch, limit memory, filter, or sample; exporters forward traces to configured storage backends. The query service and Jaeger UI enable searching, viewing spans, and analyzing service graphs.

Logs and metrics can flow through the same OpenTelemetry Collector ecosystem but are usually routed to separate backends. A typical observability architecture looks like this:

```mermaid
flowchart LR
    A[Application and OpenTelemetry SDK] --> B[OpenTelemetry Collector]
    B -->|Traces over OTLP| C[Jaeger v2]
    B -->|Logs| D[(Log backend)]
    B -->|Metrics| E[(Metrics backend)]
    C --> F[Jaeger UI]
    D --> G[Log explorer]
    E --> H[Metrics dashboard]
    H -. exemplar trace context .-> F
    G -. trace_id and span_id .-> F
```

Jaeger v2 serves as the tracing backend; do not read the integration diagram as Jaeger storing all logs and metrics itself. Cross-UI navigation depends on the backends, dashboards, field schemas, and data source configurations. Link URLs and ID extraction rules must match the running environment.

In Kubernetes, standardize resource attributes across workloads and point OTLP endpoints to stable Services. Check NetworkPolicies, DNS, TLS, and authentication between applications and collectors. If the collector runs multiple replicas, ensure sampling and trace routing are designed appropriately. Monitor dropped spans, export errors, queues, memory, and storage health; losing traces breaks links from logs or exemplars even when metrics remain intact.

## 9. Common Correlation Pitfalls

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Logs lack `trace_id` | Log emitted outside an active span context or logging bridge not integrated | Check active span at log emission time and logging instrumentation configuration |
| Logs have ID but trace fails to open | Trace not exported, dropped by sampling, expired retention, or wrong Jaeger URL | Search directly by trace ID in the right environment and time range |
| Logs and traces use different IDs | Context lost, application generates its own ID, or field mapped incorrectly | Check inject/extract, log schema, and how request/correlation IDs are generated |
| Metrics exist without exemplars | SDK/backend does not emit or store exemplars; sampling did not select samples | Check metric SDK configuration, exporter, and backend exemplar support |
| Metric dashboard fails to open Jaeger | Wrong link URL or trace ID mapping | Check data source, URL template, field names, and environment |
| Trace exists but misses spans in one service | Incomplete instrumentation or propagation; inconsistent sampling | Check spans on both ends of communication, `traceparent`, and collector pipeline |
| Searching logs by trace ID returns too many hits | ID field unindexed or query unbounded by time/service | Filter additionally by service, time range, and span ID; optimize indexing appropriately |
| Metric backend overloaded | High-cardinality IDs used as labels | Remove trace/request/user IDs from metric labels; use exemplars to link |

Several constraints must be accounted for:

- **Sampling:** traces may not be stored even when logs or metrics exist. Head sampling decisions propagate via trace flags; tail sampling needs all spans of the same trace.
- **Retention:** logs, metrics, and traces can have different retention periods. An older log may still exist after its corresponding trace has expired, or vice versa.
- **Time synchronization:** clock drift across nodes can make timestamp-based correlation inaccurate. Enable infrastructure time synchronization and prefer IDs whenever available.
- **Security:** traces, logs, and baggage may contain sensitive data. Restrict collected fields, access permissions, and retention durations.
- **Formatting:** IDs must remain standardized, preserving exact characters without truncation or improper case conversion inside pipelines.

## 10. Best Practices

- Use consistent OpenTelemetry SDKs and propagators across services; verify context propagation across HTTP, gRPC, and message brokers.
- Include `trace_id` and `span_id` in structured logs whenever a span context is active; keep `request_id` or `correlation_id` as well when business flows need broader scope.
- Standardize `service.name`, `service.version`, namespace, and environment across all three signals.
- Keep metric labels low-cardinality; never use trace ID, span ID, request ID, or user ID as metric labels.
- Enable and preserve exemplars when your metric backend and dashboards support them; test jumping from an exemplar to the exact trace in Jaeger.
- Configure links from the log explorer to Jaeger by `trace_id`, supporting `span_id` as well where the UI permits.
- Align sampling and propagation so traces do not break; remember missing traces can be caused by sampling or retention.
- Keep route and operation names stable; do not put dynamic resource IDs into metric labels or span names.
- Never log or record tokens, passwords, sensitive request payloads, or unnecessary personal data in logs, span attributes, or baggage.
- Test cross-signal links per environment and dashboard version; verify URLs, access permissions, and retention periodically.

## 11. Summary

Metrics indicate trends and impact scope; logs capture detailed events; traces reconstruct the execution path. `trace_id` identifies a trace, `span_id` identifies a single operation, whereas `request_id` and `correlation_id` are application- or business-defined identifiers with distinct scopes. They should not be treated as interchangeable names for the same ID.

OpenTelemetry handles propagating trace context and attaching IDs to logs; metric exemplars create sample links from aggregated measurements to traces. In a Jaeger v2 architecture, traces are ingested and queried in Jaeger, while logs and metrics typically live in separate backends. During investigations, start with metrics to detect, use exemplars or trace IDs to open traces, and then pivot via span IDs and logs for detailed context. Standardizing resource attributes, keeping metric cardinality bounded, and understanding limits from sampling, retention, timing, and security ensure the three signals reinforce one another reliably.
