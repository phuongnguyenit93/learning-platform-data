# Verifying Backend Correlation Capabilities Without Assuming Identical UIs

An observability system may store traces, metrics, and logs in three separate backends. A single request might appear in the trace backend as a trace, in the log backend as multiple log records, and in the metrics backend as a histogram datapoint. Signal correlation is valuable because it helps operators move from high-level anomalies to detailed evidence: from elevated latency to a trace, from a trace to logs of the exact span, or from an error log to the full request spanning services.

OpenTelemetry provides the context and data models to preserve these links. However, telemetry carrying sufficient trace context does not guarantee a backend will automatically render navigation buttons or linked views. Each backend has its own way of storing fields, indexing, querying, handling exemplars, and linking views. Therefore, verify both layers: whether telemetry carries sufficient correlation data, and whether the backend can query or navigate using that data.

In the **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY** module, Java/Spring Boot applications emit traces, metrics, and logs with unified Resource identity. The Collector forwards data to the respective backends. This lesson focuses on verifying correlation at the data, query, and backend-capability layers without assuming every product shares the same UI.

## 1. Distinguishing Correlation Data from UI Links

There are two independent requirements:

1. **Correlation data:** telemetry carries shared keys such as trace ID, span ID, service identity, and timestamp to identify records belonging to the same request or emitter.
2. **Backend correlation:** backends preserve those keys with the right data types, support corresponding queries, and optionally provide UI navigation links if supported by the product.

For example, a log record may have a valid trace ID, yet if the backend parsed it into a tokenized text field or altered its format, exact-match queries may fail. Conversely, a backend may offer a trace-to-logs feature, yet if logs lack trace IDs, it cannot locate the trace's logs.

| Navigation direction | Required data | Required backend support |
|---|---|---|
| Logs -> traces | Trace ID, and Span ID where applicable | Query trace by ID or link to trace backend |
| Traces -> logs | Trace ID in logs; service/resource and timestamp to narrow results | Query logs by trace ID, time range, and Resource |
| Metrics -> traces | Exemplar carrying trace context | Store exemplars and allow querying or navigating to traces |
| Traces -> metrics | Service/resource, operation, and time range | Query metrics by matching service/operation/time window |
| Cross-service correlation | Trace ID across the request and service identity | Look up trace and filter spans by service |

Not every direction is an automatic UI click-through. Traces -> metrics is usually a contextual query by Resource, operation, and time window; metrics -> traces usually requires exemplars. Clarify whether your backends support queries, links, or both.

## 2. Correlation Keys in OpenTelemetry

Trace context contains two key identifiers:

- **Trace ID:** identifies the entire trace, preserved across all services participating in a request.
- **Span ID:** identifies a specific span within the trace.

Trace ID groups spans into one distributed request. Span ID identifies which operation emitted a log. A log record created while a span is active can carry both Trace ID and Span ID.

W3C Trace Context propagates trace context across services via HTTP headers such as **traceparent** and optionally **tracestate**. Applications should not invent a new trace ID for every log or overwrite propagated context. The Java Agent or SDK must create and propagate context via proper instrumentation.

ID values are represented as hexadecimal strings. Trace ID is 32 hex characters; Span ID is 16 hex characters. When backends ingest data, verify values are not truncated, prefixed, reformatted into hyphenated UUIDs, or cast to integers. Perform exact-match queries on canonical values.

An OpenTelemetry LogRecord has dedicated trace context fields for Trace ID and Span ID. When logs move to another backend, exporters or log pipelines may map them to fields such as **trace_id**, **trace.id**, **traceId**, **span_id**, or vendor-specific names. Field names can vary, yet values must retain identical semantics.

## 3. Resource Identity Distinguishes the Emitter

Trace ID links records within the same request; Resource attributes identify which service and environment produced the request. Attributes that typically need to remain consistent include:

| Resource attribute | Meaning |
|---|---|
| `service.name` | Logical service name |
| `service.namespace` | Service group or domain |
| `service.version` | Running version |
| `service.instance.id` | Specific instance |
| `deployment.environment.name` | Deployment environment |
| `k8s.namespace.name` | Kubernetes namespace if applicable |

Do not use pod names in place of `service.name`: every replica would be treated as a separate service. Do not assign a single static Resource environment at a shared gateway if that gateway ingests telemetry from multiple environments.

Backends may store Resource attributes in separate metadata, labels, or flattened fields on every record. Check how your backend represents them before writing queries. When comparing traces and logs, filter by the same service identity and environment to avoid matching logs from another service with a misrecorded trace ID.

## 4. Populating Trace Context into Java/Spring Boot Logs

To correlate logs with traces, logs must be emitted within the context of an active span. The Java Agent and logging instrumentation can populate trace ID/span ID into MDC or log records depending on framework, bridge, and configuration. For applications using the OpenTelemetry Logs SDK, context can be attached directly to the LogRecord.

Illustrative JSON log after instrumentation enriches context:

~~~json
{
  "timestamp": "2026-12-05T09:15:21.438Z",
  "severity_text": "ERROR",
  "body": "Payment provider timed out",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "service_name": "checkout-api",
  "service_version": "2.8.0",
  "deployment_environment": "staging",
  "exception_type": "java.net.SocketTimeoutException"
}
~~~

This is an example of normalized structured data. Actual field names depend on the logging encoder, appender, and backend mapping. If the Collector receives free-form text logs, apply controlled parsing or update the application to emit structured JSON. Avoid guessing trace IDs with regex on message text when they can be transmitted as dedicated fields.

A log line without a Trace ID may have been emitted outside a request context, such as startup logs, scheduled tasks, or background workers unattached to a trace. Never inject fake trace IDs into those logs. If logs emitted during a request lack IDs, inspect context propagation and logging instrumentation.

## 5. Context Propagation in Asynchronous Flows

In Spring Boot, a request may traverse servlet filters, controllers, services, executors, `CompletableFuture`, Reactor pipelines, or message consumers. Trace context stays linked only if instrumentation propagates context across those boundaries.

Scenarios to verify:

- Thread pools: context must be captured on task submission and restored when the task runs.
- `CompletableFuture`: callbacks running on different threads still need the right context.
- Reactor: reactive context differs from `ThreadLocal`; compatible instrumentation is required.
- Messaging: producers inject trace context into message metadata; consumers extract context during processing.
- Scheduled/background jobs: if starting a new trace, logs must bind to that new trace.

Never copy a previous request's Trace ID into a shared thread-local variable. Thread pools reuse threads; context that is not properly restored or cleared can cause subsequent requests' logs to inherit the wrong trace ID.

When investigating, send a test request across multiple layers and confirm Trace ID matches across server spans, client spans, message consumer spans, and corresponding logs. Span IDs must differ between operations; that is expected behavior.

## 6. Verifying the Logs -> Traces Path

The logs -> traces path relies on the log backend storing a queryable trace ID and operators having a way to open the matching trace.

Follow this sequence:

1. Send a request with a known outcome, such as a test payment request in staging.
2. Retrieve the Trace ID from the trace backend.
3. Search the log backend with an exact match on the trace ID field.
4. Confirm logs share the same Trace ID and expected service/environment.
5. If Span ID is present, confirm logs belong to the expected span in the trace.
6. Verify the backend can look up the trace by ID or provide a link to the trace backend.

Query field names are not uniform. One backend may use `trace_id`, another `trace.id`, or require mapping from standard fields to internal fields. Maintain a mapping table per backend rather than assuming one product's query field works in another.

The trace ID field should be stored as a keyword/exact string, not tokenized as prose text. Never convert it to an integer, as its value exceeds exact integer precision in many systems.

## 7. Verifying the Traces -> Logs Path

In the reverse direction, the trace backend needs a way to query related log records. Two common patterns:

- The trace backend or observability platform queries the log backend by trace ID.
- The operator copies the Trace ID from a trace and runs a direct query in the log backend.

Queries should filter by multiple criteria:

- Exact-match Trace ID.
- Time range around the trace's start/end times.
- `service.name` or service instance if needed.
- Environment/tenant.
- Span ID when logs for a specific span are needed.

Time ranges reduce scan volume and prevent matching stale logs in backends with complex mappings or retention. Use UTC or explicit timezone timestamps; check differences between event timestamps and ingestion timestamps.

If the backend offers automatic trace-to-logs links, verify that the generated query uses the right trace ID, time range, and Resource fields. Do not evaluate the feature solely by whether a button appears on screen.

## 8. Correlating Metrics with Traces via Exemplars

Metrics typically aggregate many requests into time series. Consequently, a metric data point does not have a single Trace ID representing the whole group. **Exemplars** partially solve this by retaining a sample measurement along with trace context, typically Trace ID and Span ID.

For example, a histogram records request durations. An exemplar can store trace context for a request falling in the corresponding bucket. When the metrics backend supports exemplars, operators can query that sample and open the trace to inspect request details.

Illustrative exemplar:

~~~json
{
  "value": 0.842,
  "timestamp": "2026-12-05T09:15:21.438Z",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

This is a conceptual representation; actual storage and query formats depend on the backend. Not every exporter or metrics store retains exemplars. Some backends only support exemplars for specific metric types or ingestion protocols.

To verify:

1. Confirm the SDK/Collector emits exemplars with trace context.
2. Verify exporters do not strip exemplars during protocol conversion.
3. Send metrics to an exemplar-capable backend.
4. Query the data point and verify exemplars are stored with the metric.
5. Open the trace using the exemplar's Trace ID.
6. Confirm the trace still exists in the trace backend and the user has read permission.

If metrics display properly without exemplars, do not assume traces are broken. Check instrumentation, sampler, SDK reader/exporter, Collector pipeline, exporter protocol, and backend exemplar storage in order.

## 9. Traces -> Metrics Is a Contextual Query

Not every metrics-traces link requires exemplars. From a trace, operators can identify:

- Service and service instance.
- Operation/span name.
- Span kind such as `SERVER` or `CLIENT`.
- Active timeframe of the trace.
- Status and relevant attributes.

Then use those attributes to query metrics for the same service and operation over the matching time window. This is correlation by Resource and time, not a one-to-one mapping between a trace and a metric data point.

For example, when a trace shows a dependency call took 800 ms, query the duration histogram for client spans of that service around the request's time window. If dependency p95 also rose during that window, you have evidence the issue extends beyond one isolated request.

When constructing queries, make sure metrics and spans share the same boundary. Server spans measure request handling inside the service; client spans measure outbound dependency calls. Do not compare server duration with a client duration metric and treat them as the same quantity.

## 10. Backends May Implement Correlation Differently

Backends do not necessarily share the same UI or terminology. Evaluate by capability rather than button placement.

| Capability | Verification question | Evidence |
|---|---|---|
| Exact trace lookup | Can traces be queried by ID? | Query returns the exact matching trace |
| Log field search | Can logs be searched by exact trace ID? | Returned log records carry the matching ID |
| Trace-to-logs | Can logs be queried by trace, service, and time range? | Results return relevant logs |
| Logs-to-traces | Can a trace be opened from a log record? | Trace lookup uses the exact Trace ID |
| Exemplar storage | Does the metrics backend preserve trace context on exemplars? | Read-back exemplars still carry IDs |
| Exemplar navigation | Can a trace be opened from an exemplar? | Link or query to trace backend succeeds |
| Resource filtering | Can the same service/environment be filtered across signals? | Queries yield consistent identity |
| Retention compatibility | Do logs, traces, and metrics overlap across the required timeframe? | Queries return data within retention |

Some products provide trace-to-logs or logs-to-traces via datasource configuration, derived fields, field mappings, query templates, or data links. Others offer only APIs/queries and expect operators to open another backend manually. Both approaches satisfy correlation if data and access permissions are preserved accurately.

Never infer capabilities from a product name alone. Version, edition, plugins, datasource setup, and user permissions can all change capabilities within the very same backend.

## 11. Maintaining a Mapping Table per Backend

When using multiple backends, create a field-contract table so developers and operators know how OpenTelemetry fields map in each system:

| Standard meaning | Log backend | Trace backend | Metrics backend |
|---|---|---|---|
| Trace ID | Exact-string field per mapping | Trace identifier | Exemplar trace context |
| Span ID | Exact-string field per mapping | Span identifier | Exemplar span context if retained |
| Service name | Resource field/label | Resource attribute | Resource or metric label |
| Environment | Resource field/label | Resource attribute | Resource or metric label |
| Event timestamp | Timestamp field | Span start/end time | Data point timestamp |
| Operation | Log attribute if present | Span name | Metric dimension if configured |

Exact names depend on the backend. For instance, one log backend may store Trace ID as **trace_id** while another uses **trace.id**; a metrics backend may store Resources as labels, Resource groups, or separate metadata. Avoid arbitrary renaming inside the Collector solely to make one backend look like another if doing so breaks semantic conventions or loses original data.

Keep one internal canonical naming convention in your telemetry contract and configure mappings at backend boundaries. Whenever renaming is unavoidable, document the mapping and re-test queries after changes.

## 12. Verifying via Queries or APIs, Not Just the UI

UIs can change between versions or hide features depending on permissions. Reliable verification should be repeatable via queries/APIs:

1. Send a test request and capture a known Trace ID.
2. Query the trace backend using that ID.
3. Query the log backend using the same Trace ID.
4. Query logs by Trace ID, service, and time range to verify cross-filtering.
5. Query metrics within the same time range and Resource.
6. If exemplars exist, read the data point and verify the exemplar's Trace ID.
7. Inspect generated target URLs or API endpoints if the backend provides UI navigation.

Record results in a test report containing the request marker, Trace ID, service, timestamp, queries executed, and record counts returned. Do not store sensitive data or full log bodies; retain only metadata needed to reproduce the check.

If the UI provides a navigation action, confirm the target URL or query contains the exact Trace ID and target backend. If the UI lacks that action while manual queries return the expected data, data-layer correlation is working; only integrated UI navigation is absent or unconfigured.

## 13. Illustrative Query Examples by Backend Type

The following syntaxes illustrate how to look up the same Trace ID. Actual field names and syntax must match your backend schema.

LogQL-style query:

~~~text
{service_name="checkout-api"} | json | trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
~~~

SQL-style query:

~~~sql
SELECT timestamp, service_name, span_id, severity_text, body
FROM application_logs
WHERE trace_id = '4bf92f3577b34da6a3ce929d0e0e4736'
ORDER BY timestamp;
~~~

Search API-style filter:

~~~json
{
  "query": {
    "term": {
      "trace_id.keyword": "4bf92f3577b34da6a3ce929d0e0e4736"
    }
  }
}
~~~

Do not copy these queries verbatim into every backend. For example, LogQL needs appropriate label selectors and parsers; SQL needs exact table/column names; search APIs need indexed exact-match fields. The goal is verifying that trace ID values can be queried as exact identifiers.

## 14. Checking Timestamps, Clock Skew, and Retention

Correlation can fail even with valid trace IDs if backends search over incompatible time windows.

Factors to check:

- Whether log event timestamp reflects when the event occurred or when the Collector received the log.
- Whether the trace backend stores span start/end times in UTC or another timezone.
- Which timestamp the metrics backend attaches to data point exemplars.
- Whether hosts/containers synchronize clocks using NTP or an equivalent mechanism.
- Whether the pipeline introduces lag through batching, queues, retries, or export.
- Whether retention differs among logs, traces, and metrics.

Logs may arrive after traces due to batching or retries. When querying traces -> logs, use an adequately wide time range and prefer event timestamps when supported by the backend. Avoid overly narrow windows centered solely around ingestion time.

Retention also affects correlation: traces may expire before logs or vice versa. If exemplars remain stored in metrics after the referenced trace expires, the link can no longer open. Align retention with investigative needs and system storage policies.

## 15. Sampling and Incomplete Correlation

Sampling can leave one navigation direction without target data:

- Head sampling in the Java Agent can drop traces before spans reach the Collector.
- Tail sampling in the Collector can keep or drop traces after spans arrive.
- Logs may export independently of traces, leaving logs present even when traces were sampled out.
- Exemplars can only reference trace context present in measurements, and that trace must still be stored.

Therefore, do not require every single log to open a trace. Define clear sampling policies and correlation goals. For failing requests requiring investigation, samplers that retain errors or suitable tail-sampling policies can be used, while evaluating cost and ensuring all spans of a trace are routed properly.

If 100% of logs are kept while only a percentage of traces are retained, a log carrying a trace ID remains valuable for grouping logs of the same request even if the trace backend finds no trace. Test reports can clearly distinguish three states: trace context not created, trace not sent, or trace sampled out.

## 16. Do Not Use Baggage Instead of Trace ID

W3C Baggage propagates additional context attributes across services, such as tenant class or permitted business metadata. Baggage does not replace Trace ID or Span ID:

- Trace ID identifies the trace.
- Span ID identifies the span.
- Baggage carries supplementary metadata per policy.

Never put sensitive data, credentials, emails, or personal data into Baggage. Baggage can propagate across multiple services and may be written into telemetry if instrumentation is configured to do so. Pass only necessary keys, bound sizes, and define clear trust boundaries.

Never create a custom baggage key holding Trace ID for correlation. Use standard OpenTelemetry-managed trace context.

## 17. Security and Access Permissions When Correlating

Correlation lets operators inspect multiple related datasets for a single request. Consequently, access permissions must be evaluated across the entire link path.

For example, a user permitted to read logs might click through to the trace backend. If the trace backend contains sensitive data or other tenants, the link could expose data the user is not authorized to see. Similarly, a query template might accidentally drop a tenant filter when crossing backends.

Verify:

- Trace ID is not a secret and never replaces authentication.
- Users hold read permissions on both source and target backends.
- Tenant/environment filters are preserved when pivoting across backends.
- Log bodies, span attributes, and exemplars do not expose sensitive data.
- Query links cannot be manipulated to tamper with Trace ID or tenant parameters in URLs.
- Backends maintain audit logs for sensitive data queries.

Never treat Trace ID as proof that a user is authorized to view a request. Every backend must enforce authentication and authorization independently.

## 18. End-to-End Correlation Verification Workflow

Verification can be performed with a dedicated marker request in staging:

1. Pick a test endpoint and send a request carrying a marker free of sensitive data.
2. Confirm the Java Agent/SDK creates a trace and propagates context across services.
3. Retrieve Trace ID and Span ID from the trace backend.
4. Search the request's logs by Trace ID; verify Span ID, service identity, and timestamp.
5. From the log record, query the trace backend using the same Trace ID.
6. From the trace, query metrics by service, operation, and time window.
7. If the metrics backend supports exemplars, confirm exemplars hold the Trace ID and open the trace.
8. Repeat with failing requests and requests crossing async/message boundaries.
9. Repeat with sampling enabled to understand which records may be absent.
10. Verify tenant, environment, and access controls across all three backends.

Expected results:

| Check | Expected result |
|---|---|
| Trace propagation | Consistent Trace ID across services |
| Span identity | Distinct Span ID per span |
| Log correlation | Logs in span context carry matching Trace ID/Span ID |
| Resource consistency | Matching service/environment across traces, logs, and metrics |
| Metrics correlation | Metrics reflect the expected operation and time window |
| Exemplars | Where supported, exemplars hold valid trace context |
| Backend queries | Exact-match and time-range queries return expected data |
| UI navigation | Where supported, links open the right backend and ID |
| Authorization | Users only view tenants and data they are authorized for |

Do not mark overall correlation as PASS simply because a single log record contains a trace ID. Document each verified navigation direction and note which capabilities a backend does not support.

## 19. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Trace exists, but no logs found | Logging instrumentation omits context or log pipeline drops fields | Check active span, MDC/LogRecord, and parser |
| Log has trace ID, but trace backend finds nothing | Trace sampled out, export failed, or retention expired | Check sampler, exporter failures, and retention |
| Log found, but link opens wrong trace | Wrong field mapping or ID altered | Check exact value, field type, and link template |
| Only some services have trace ID in logs | Inconsistent async context propagation or logging config | Check thread pools, Reactor, messaging, and agent versions |
| Span ID in log does not match span | Log emitted outside active span or stale context | Check span lifecycle and MDC cleanup |
| Metrics exist, but no exemplars | SDK/exporter/backend drops exemplars or sampling excludes trace | Inspect every stage from measurement to backend |
| Exemplar has ID, but trace fails to open | Trace missing, mismatched retention, or insufficient permissions | Query trace directly and verify authorization |
| Traces and logs have misaligned times | Clock skew or reliance on ingestion timestamps | Synchronize clocks and query by event timestamp |
| Query returns too many logs | Missing exact match, service, or time filter | Use keyword fields and Resource filters |
| Link works for admin, fails for regular user | Differing backend permissions or datasources | Check RBAC/tenant and cross-backend query permissions |
| Cross-tenant correlation leak | Client-supplied Resource/header used as trust source | Authenticate workload identity and assign tenant from trusted source |

## 20. Operational Workflow for Maintaining Correlation

1. Standardize trace context on W3C Trace Context and use compatible OpenTelemetry SDK/Agent versions.
2. Ensure logging instrumentation stamps Trace ID and Span ID whenever a span is active.
3. Emit structured logs or parse correlation fields into dedicated fields.
4. Keep Resource identity consistent across traces, metrics, and logs.
5. Document backend field mappings for Trace ID, Span ID, service, environment, and timestamp.
6. Confirm the log backend supports exact-match queries and the trace backend supports ID lookups.
7. Confirm the metrics backend stores exemplars if metrics-to-traces navigation is required.
8. Verify sampling, retention, clock synchronization, and tenant authorization.
9. Build end-to-end verification tests for successful requests, failing requests, and async/message flows.
10. Document queries/APIs and actual backend capabilities; describe UI navigation only after verifying on the exact version and user permissions.
11. Re-run verification after changing the Java Agent, Collector, exporters, backend mappings, or retention policies.

With **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, durable correlation starts from preserving trace context and Resource identity across Java/Spring Boot applications, the Collector, and backends. Trace ID/Span ID enable locating logs and traces; exemplars link metrics back to traces; service, environment, and timestamp narrow queries. Verifying via queries/APIs and a capability matrix distinguishes correlated data from the actual navigation features provided by each backend, even when their interfaces differ.