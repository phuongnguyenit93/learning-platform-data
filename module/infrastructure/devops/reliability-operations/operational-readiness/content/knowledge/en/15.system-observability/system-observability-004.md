# Correlating Logs, Metrics, and Distributed Tracing

When a request traverses multiple services, databases, queues, and external providers, a failure often does not originate where operators first notice it. A dashboard may show rising error rates, API logs may only record a timeout, while a trace reveals the request waited for a long time at a dependency before failing. If these three signals cannot be linked, on-call engineers must search manually across multiple systems and struggle to pinpoint the root cause within the required timeframe.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, operational readiness evaluation covers ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Correlating logs, metrics, and distributed tracing enables the team to observe the service in a unified context: metrics detect trends and impact scope, traces show the path and timing of a request, and logs capture events and investigative details.

This lesson guides you through designing correlation context, standardizing structured logs, creating metrics with safe labels, propagating trace context across HTTP and messages, using OpenTelemetry, configuring sampling, protecting telemetry data, and building an investigation workflow. The goal is for on-call engineers to move from an alert or SLI degradation to related traces and logs, identify the impacting component, and take appropriate action.

## 1. The Three Observability Signals Complement Each Other

Observability is the ability to understand a system's internal state from the data it emits. Logs, metrics, and traces are often called the three pillars, yet their value comes from combining them around the questions that need answering.

### Logs: Events and Detailed Context

Logs record events occurring at a specific point in time: a request was received, access was denied, a transaction failed, a retry executed, or a worker completed a message.

Logs are useful when you need to know:

- Which component recorded the event?
- When did the event occur and in what context?
- Which request, tenant, or operation was affected?
- What were the specific error, exception, and response code?
- Which actions did the application attempt before failing?

Logs need consistent structure, timestamps, severity, service identity, and necessary correlation fields. Logs should not be the sole place used to calculate error rates or total requests, because querying high-volume logs can be more expensive and less stable than metrics.

### Metrics: Trends, Rates, and Magnitude of Impact

Metrics are measurements aggregated over time, typically counters, gauges, or histograms. Metrics are suited to tracking health and detecting changes:

- Request rate, error rate, and latency.
- CPU, memory, disk I/O, network, and connection pools.
- Queue depth, consumer lag, and active worker count.
- Dependency failure rate and retry counts.
- SLIs/SLOs, error budgets, and burn rates.

Metrics answer "what is changing and how big is the impact?". Metrics generally do not contain full details of every individual request. When an anomalous period is detected, on-call engineers need to drill down into corresponding traces and logs.

### Distributed Traces: Path of a Single Request

A distributed trace records the journey of an operation across multiple components. A trace consists of spans with parent-child or link relationships, each span describing a unit of work such as handling an HTTP request, querying a database, sending a message, or calling a provider.

Traces are useful to answer:

- Which services did the request pass through?
- Which component consumed the largest share of time?
- Does latency reside in the application, database, queue, or dependency?
- Were there retries, timeouts, or errors in any span?
- Do anomalous requests share the same root cause as other requests?

Traces show the path of a specific operation, but they are typically sampled and thus do not necessarily cover every request. Metrics remain essential for detecting trends across total traffic.

### When to Use Which Signal?

| Question | Starting Signal | Supporting Signals |
|---|---|---|
| Is the error rate rising? | Metric | Trace to find failing span, logs to inspect exception |
| Why did a specific request fail? | Trace or correlation ID | Logs from related services |
| At which layer did latency increase? | Metric histogram and trace | Dependency logs/metrics |
| How many requests are impacted? | Metric | Sample traces and correlated logs |
| Are workers stuck on messages? | Queue metric | Trace/message context and consumer logs |
| Did a release increase errors? | Metrics by release | Traces/logs by service version |

There is no need to force every detail into all three signals. Keep metrics low-cost with stable cardinality, traces carrying cross-service context, and logs holding sufficient detail for investigation.

## 2. Design a Unified Correlation Context

Correlating telemetry starts with a context that can be propagated across components. Each signal must retain compatible identifiers so operators can jump from metrics to traces and from traces to logs.

### Common Identifiers

- **Trace ID:** identifies a distributed trace, typically preserved across the journey.
- **Span ID:** identifies a specific span within a trace.
- **Request ID:** identifies a request at an application or gateway boundary.
- **Correlation ID:** identifies events belonging to the same operation or workflow.
- **Message/Event ID:** identifies a message or event processed asynchronously.
- **Operation ID:** identifies a business intent spanning multiple requests or jobs.

Trace ID and request ID are not necessarily identical. A synchronous request may create a single trace, while a business workflow may comprise multiple traces across calls or retries. A correlation ID/operation ID can help link those traces together.

### Choose Identifiers by Boundary

Before implementing, determine:

- Who generates the initial identifier: edge gateway, API gateway, or first service.
- Which identifiers are accepted from clients and which are system-generated.
- How missing, malformed, or untrusted headers are handled.
- How identifiers propagate across HTTP, gRPC, message brokers, and scheduled jobs.
- How retries, fan-outs, and asynchronous workflows are linked.
- Retention duration and access permissions for identifiers.

Do not use user IDs, emails, phone numbers, or personal data as trace IDs/correlation IDs. Identifiers should be random or contain no user-identifiable information.

### Trust Boundary

Trace context from external requests may be set by the caller. The system must never treat trace IDs, baggage, or correlation headers as proof of authentication or authorization. At trust boundaries, validate formats, limit sizes, and decide whether to continue an externally provided context or start a new one.

Do not allow callers to inject arbitrary values into log fields or metric labels without validation. Doing so can cause log injection, cardinality explosion, or data leaks.

## 3. Standardize Structured Logging

Structured logging stores logs as typed data fields rather than a single free-form text string. JSON is a common format because it is easy to query, filter, and forward through pipelines.

### Core Log Fields

A log record should have consistent fields:

| Field | Purpose |
|---|---|
| timestamp | Event time, with timezone or UTC standard |
| severity | Level such as DEBUG, INFO, WARN, ERROR |
| service.name | Stable service name |
| service.version | Release or build version |
| deployment.environment | Deployment environment |
| event.name | Meaningful event name |
| message | Brief human-readable description |
| trace_id | Link to distributed trace if present |
| span_id | Link to the span emitting the log |
| request_id | Request identifier if used by the system |
| operation_id | Business/workflow identifier if applicable |
| error.type | Error category for grouping and analysis |
| error.message | Sanitized error details |

Field names must be consistent across services. If service A logs `traceId` while service B logs `trace_id`, querying and linking become harder.

### Structured Log Example

~~~json
{
  "timestamp": "2026-12-01T10:15:30.421Z",
  "severity": "ERROR",
  "service.name": "order-api",
  "service.version": "2.8.1",
  "deployment.environment": "production",
  "event.name": "dependency.request.failed",
  "message": "Payment provider request timed out",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "request_id": "req-7d8c",
  "operation_id": "order-op-4821",
  "error.type": "TimeoutException",
  "dependency.name": "payment-provider"
}
~~~

The example above illustrates the schema only. Identifier values must be generated per system standards; never copy sample IDs into production.

### Severity and Event Names

Severity should reflect operational meaning:

- DEBUG: details for development or controlled investigation.
- INFO: normal meaningful events.
- WARN: unusual situations that did not cause the operation to fail.
- ERROR: an operation or important action failed.
- FATAL/CRITICAL: process or component cannot continue, if the platform convention uses this level.

Do not log every error at ERROR if it is an expected business error such as user validation failure. Conversely, do not log dependency timeouts impacting critical transactions at INFO, which prevents alerts from detecting them.

Event names should be stable and groupable, e.g., `payment.authorization.failed` or `database.connection.timeout`. Avoid putting dynamic IDs or request contents into event names.

### Logging Exceptions and Stack Traces

Record exception types, error codes, and stack traces when needed for investigation. Avoid repeating full stack traces at every layer if the same error has already been logged completely where handled. Duplicate logs increase costs and obscure important events.

When logging exceptions, strip tokens, passwords, sensitive query parameters, and payloads containing personal data. Error messages from dependencies must also be sanitized before logging.

## 4. Link Logs to Traces

A trace can consist of many spans, and each span may emit one or more logs. If logs include the corresponding trace ID and span ID, on-call engineers can open the trace from a log or find logs emitted during a span.

### Trace ID and Span ID in Logs

When instrumentation creates an active span, logging integration should automatically attach:

- The Trace ID of the current trace.
- The Span ID of the current span.
- Trace flags or sampled state if needed for diagnostics.

Do not generate a new trace ID for every log record. Doing so breaks the link between events of the same request.

### Logs Outside Request Context

Not every log has a trace ID. Examples include standalone schedulers, process startups, background maintenance, or errors before context creation. In these cases, use an appropriate job ID, operation ID, instance ID, or event ID. Do not fabricate dummy traces just so every log has a trace ID field.

### Cross-Querying

A typical investigation flow:

1. Open the metric or alert at the time of the anomaly.
2. Select a trace whose latency/error matches the service and operation.
3. Open the failing or long-duration span.
4. From the trace ID/span ID, query logs of the relevant services.
5. Read events before and after the failure to understand decisions, retries, and fallbacks.
6. Open related traces by operation ID or message ID if the workflow spans multiple traces.

The ability to open logs from traces depends on the telemetry platform and field indexing. Test actual queries rather than merely checking that logs contain a trace ID field.

## 5. Design Metrics to Link with Traces

Metrics should represent overall service behavior using labels with bounded value sets. Traces help investigate specific samples detected by metrics.

### Baseline Service Metrics

For HTTP/gRPC services, consider:

- Request count by route template, method, and status class.
- Request duration histogram.
- Active requests or concurrent operations.
- Error count by stable error category.
- Dependency request count, duration, and errors.
- Connection pool active/idle/pending.
- Queue publish/consume count, lag, and processing duration.
- Runtime metrics such as CPU, memory, garbage collection, and threads.

For workers, use processed message count, processing duration, retries, failures, backlog, and oldest message age. For databases, track query duration, connections, lock waits, transactions, and replication lag.

### Cardinality

Cardinality is the number of combined label value series of a metric. Adding user ID, request ID, email, or trace ID as labels can cause the number of time series to grow vastly and overload the metrics backend.

Avoid putting unbounded values into metric labels:

- Trace ID, span ID, request ID.
- User ID, email, order ID, or session ID.
- Full URLs with dynamic path parameters.
- Verbatim exception messages or SQL statements.

Prefer route templates, operation names, error types, dependency names, environments, and release versions with managed value sets. Trace IDs belong in trace/log context or exemplars, not regular labels.

### Histograms and Percentiles

Latency should be recorded using histograms or an equivalent mechanism to compute percentiles across requests. Do not use mean latency to represent every user's experience; a group of very slow requests can be hidden by a low mean.

When comparing histograms across services or versions, ensure compatible buckets/aggregations. Percentiles calculated from incompatible sources or buckets can lead to false conclusions.

### Exemplars

An exemplar is a reference to a specific trace or observation attached to a metric sample, typically used to jump to a trace from a point on a histogram or dashboard. It allows moving from "p99 latency spiked" to a representative trace without turning trace ID into a metric label.

Exemplars only work when supported by instrumentation, exporters, and the metrics backend; sampling and retention also affect trace lookup. Test the entire path from dashboard to trace.

## 6. Distributed Tracing and Span Structure

A trace describes an operation across multiple components. A span is a unit of work with a start time, end time, attributes, events, and error status.

### Span Components

- Trace ID: trace identifier.
- Span ID: span identifier.
- Parent span ID or link relationships.
- Operation/name: stable work name.
- Start/end timestamps and duration.
- Attributes: service, route, dependency, protocol, or operation type.
- Events: events occurring during the span.
- Status: success or error per instrumentation semantics.

Span names should describe the operation without embedding dynamic values. For example, `GET /orders/{orderId}` is better than `GET /orders/4821`, as route templates stay stable and avoid high cardinality.

### Example Trace Across Multiple Services

~~~mermaid
flowchart TD
    A[API Gateway span] --> B[Order API span]
    B --> C[Database query span]
    B --> D[Inventory service span]
    B --> E[Payment provider span]
    E --> F[HTTP client span]
~~~

Traces show that spans can run sequentially or in parallel. Total request time is not always the sum of all child span durations if they execute concurrently. When analyzing latency, inspect the timeline and critical path.

### Automatic and Manual Instrumentation

Automatic instrumentation creates spans for HTTP servers/clients, database drivers, and frameworks. Manual instrumentation adds spans for business logic or operations unsupported by libraries.

Do not create spans for every line of code. Focus on meaningful boundaries: dependency calls, transactions, batches, message handling, and business steps needing measurement. Spans that are too small increase overhead and clutter reading; spans that are too large hide where latency originates.

### Status and Exceptions

Set span status to ERROR when an operation fails under appropriate semantics. Do not mark every HTTP 4xx as a system error if it is normal validation or business rejection. Maintain shared conventions across services so metrics and traces are comparable.

## 7. Propagate Trace Context Across HTTP and RPC

Traces only link across services when context propagates across communication boundaries.

### W3C Trace Context

W3C Trace Context defines common headers:

- `traceparent`: carries trace ID, parent span ID, and trace flags.
- `tracestate`: carries vendor-specific information per convention.

A formal example of `traceparent`:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Components must conform to the standard's format and validation. Do not truncate, alter casing, or reuse example values.

### Cross-Service Propagation

When service A calls service B:

1. A has an active span for the current operation.
2. HTTP/RPC instrumentation injects trace context into the request.
3. B extracts context from valid headers.
4. B creates a server span related to the received context.
5. Subsequent calls continue injecting the new context.

If a gateway or proxy strips headers, the trace can split into multiple traces. If a service creates a new trace without preserving a relationship to the received context, end-to-end investigation becomes difficult.

### Verify Propagation

Check along the actual path:

- Are headers forwarded through gateways, ingress, and service meshes?
- Does extract/inject middleware execute in the correct order?
- Do client libraries have appropriate instrumentation or propagators?
- Is context preserved during retries or redirects?
- Do trust boundaries handle external context per policy?
- Are headers logged in access logs in a way that exposes data?

Do not use trace context to pass tokens, user profiles, or business data. Baggage fields can propagate widely across dependencies; put only low-sensitivity, bounded values into baggage.

## 8. Propagate Context Across Queues and Asynchronous Processing

In event-driven systems, producers and consumers do not necessarily execute simultaneously. Context must be attached to message metadata so consumers can continue the trace or create linked traces.

### Propagation via Messages

When publishing a message:

- Inject trace context into message headers/metadata.
- Keep separate event IDs and operation IDs for business logic.
- Do not put secrets or sensitive payloads into tracing baggage.
- Define handling when messages are retried or dead-lettered.

When consuming:

- Extract context from message metadata.
- Create a consumer span for processing per broker and tracing library semantics.
- Record event ID, consumer name, and partition/offset as appropriate attributes.
- End the span upon completion or failure.

### Parent-Child or Span Link?

For messages processed immediately with simple causal relationships, the consumer span can continue the producer's context. For delayed messages, multi-message batches, or fan-in from multiple traces, span links usually reflect relationships better than forcing every message into a single parent-child tree.

A batch consumer may receive messages from many traces. Choosing a single parent loses the relationship to the other messages; links represent multiple related sources.

### Retries and Redelivery

Each processing attempt can create a new span or attempt span related to the original operation. Keep the event ID and operation ID to distinguish:

- A redelivered message.
- An internal retry.
- A new business operation.
- An intentional replay during recovery.

Trace context aids investigation but does not replace idempotency, deduplication, or checkpoints. Consumers still need to handle duplicate messages safely.

## 9. Use OpenTelemetry to Standardize Telemetry

OpenTelemetry (OTel) is an open-source standard and toolkit for instrumenting, collecting, and exporting telemetry. It provides APIs/SDKs for traces, metrics, and logs, semantic conventions, context propagation, and the Collector.

### Key Components

- **API:** interface for applications to emit telemetry.
- **SDK:** implements sampling, processors, exporters, and resource configuration.
- **Instrumentation libraries:** automatically generate telemetry for popular frameworks/clients.
- **Propagators:** inject/extract context across protocols.
- **Exporter:** sends telemetry to the Collector or backend.
- **Collector:** receives, processes, filters, batches, enriches, and forwards telemetry.
- **Backend:** stores, queries, visualizes, and alerts.

Applications should use consistent instrumentation and semantic conventions so backends can be swapped without rewriting everything. Avoid tightly coupling business logic to vendor-specific field names when shared conventions work.

### Reference Pipeline

~~~mermaid
flowchart LR
    A[Application SDK] --> B[OTel Collector]
    C[Node/Infrastructure Agent] --> B
    D[Gateway/Proxy] --> B
    B --> E[Processors]
    E --> F[Trace backend]
    E --> G[Metrics backend]
    E --> H[Log backend]
    F --> I[Dashboard/Trace UI]
    G --> I
    H --> I
~~~

The Collector can run as an agent near workloads or as a centralized gateway. The choice depends on topology, network, volume, reliability, and data control requirements.

### Resource Attributes

Attach stable resource attributes to distinguish telemetry:

- `service.name`
- `service.namespace`
- `service.version`
- `deployment.environment.name`
- `cloud.region`
- `k8s.namespace.name`
- `k8s.pod.name` or instance identity when needed

Do not place sensitive or unbounded values into resource attributes. These fields can be attached to every span/metric/log and affect storage costs.

### Collector Processors

Processors are commonly used to:

- Batch telemetry to reduce overhead.
- Enrich resource attributes.
- Filter or drop unnecessary data.
- Redact/mask sensitive attributes.
- Tail sample by errors or latency.
- Transform data per approved schemas.

The Collector pipeline must be managed like production infrastructure: versions, configs, permissions, capacity, health checks, alerts, and plans when the Collector is unavailable.

## 10. Sampling and Balancing Cost with Investigability

Tracing every request can be resource-intensive and expensive to store. Sampling decides which traces are retained.

### Head Sampling

Head sampling decides whether to keep or drop a trace right when the trace begins, usually based on an initial rate or rule. Its advantage is early decision-making, reducing load on instrumentation and pipelines. Its limitation is not knowing yet whether the request will error or have high latency.

### Tail Sampling

Tail sampling decides after collecting the required spans, allowing prioritization of error traces, high-latency traces, or specific operation types. This approach requires the Collector to buffer traces in memory or temporary storage long enough to receive related spans, thus requiring proper capacity and timeout configuration.

### Combined Strategy

- Keep a baseline rate for normal traffic.
- Prioritize traces with errors or latency exceeding thresholds.
- Keep a higher rate for critical operations during releases or investigations.
- Limit debug traces to avoid uncontrolled costs.
- Track dropped trace counts and reasons.

Sampling must not skew metrics. Metrics must be computed from appropriate measurement streams, not solely from sampled traces. Computing error rates from unequally sampled traces can produce unrepresentative results.

### Consistent Sampling

For distributed traces, sampling decisions must propagate via trace flags or an equivalent mechanism so services do not independently keep/drop different parts and break traces. Tail sampling at gateways needs to receive all relevant spans and process traces by trace ID.

In practice, traces may still miss spans due to timeouts, collector outages, network drops, or differing boundary sampling. Dashboards and runbooks should document this limitation.

## 11. Security, Privacy, and Quality of Telemetry

Telemetry can contain sensitive data even when intended solely for diagnostics. URLs, SQL, exception messages, baggage, headers, and log payloads can inadvertently carry tokens or personal data.

### Protection Principles

- Never log passwords, access tokens, API keys, private keys, or session cookies.
- Never put personal data into trace attributes, baggage, or metric labels.
- Mask/redact sensitive query parameters and headers.
- Log only sanitized, minimal necessary payloads.
- Restrict access by role and investigative need.
- Encrypt in transit and at rest.
- Set retention according to purpose, cost, and data policy.
- Audit telemetry access and exports.
- Control data sent to external backends or vendors.

### Baggage

Baggage consists of key/value pairs propagated across services alongside trace context. Because it can traverse many dependencies, use it only for low-sensitivity, small-sized information on an allowlist. Never use baggage to pass user profile data or authorization context.

### Log Injection

Caller-controlled values can contain newlines or special characters to forge log records. Use structured loggers, encode values, and avoid arbitrary string concatenation. Limit field lengths and sanitize external exception/message strings.

### Retention and Cardinality

Logs, metrics, and traces have different storage characteristics. Do not apply identical retention to all signals. Aggregated metrics may require longer retention than detailed traces; security/audit logs may have separate requirements. Monitor ingestion volume, dropped data, index size, high-cardinality series, and cost per service.

## 12. Time Synchronization and Event Ordering

Log and span timestamps depend on host/container clocks. If clocks drift, trace timelines can show child spans starting before parent spans or events out of order.

### Items to Verify

- Nodes and runtimes synchronize clocks via NTP or an equivalent mechanism.
- Timestamps use UTC and standard formats.
- Collectors do not unintentionally overwrite original timestamps.
- Clock skew is measured and alerted on.
- Durations are measured with monotonic clocks in runtimes where appropriate.
- Event time and ingestion time are distinguished.

Do not rely solely on timestamps to infer causality across asynchronous messages. Use trace parents/links, event IDs, sequences, or offsets to understand processing order.

## 13. Investigation Workflow from Alert to Root Cause

A unified workflow keeps on-call engineers from starting with random log searches.

### Step 1: Identify Impact

Open the alert/dashboard and determine:

- Service, environment, region, and version.
- Impacted SLI: availability, latency, throughput, or business success.
- Start time, tenant/route scope, and severity.
- Recent dependency or release changes around that time.

### Step 2: Select Relevant Metrics

Compare request rate, error rate, latency histograms, saturation, and dependency metrics against baseline. Group by route template, status class, service version, and region.

### Step 3: Find a Representative Trace

Select a trace showing errors or high latency within the relevant window. Inspect the timeline, span statuses, retries, dependency calls, and parallel spans.

### Step 4: Open Logs by Trace/Span

Use trace ID/span ID to query related logs. Read events before, at, and after the error; identify exceptions, timeouts, fallbacks, and retry decisions.

### Step 5: Expand to Related Workflows

If the request emits messages or starts asynchronous operations, use event ID, operation ID, or correlation ID to connect producers, consumers, and subsequent traces.

### Step 6: Correlate Changes and Determine Action

Compare releases, configs, policies, and dependency states. Determine which service owns the failure, whether a safe workaround exists, and whether to halt rollout, shed load, or roll back.

### Step 7: Document Conclusions

Record timestamps, trace/log references, before/after metrics, impact scope, ruled-out hypotheses, actions, and owners. Avoid putting sensitive data into incident notes.

## 14. Dashboards and Alerts Must Support Drill-Down

Dashboards do more than display the three signals side by side. They must provide a path to transition from overview to detail.

### Service Dashboard

Should contain:

- SLIs/SLOs and error budget/burn rate.
- Request rate, error rate, and latency percentiles.
- Saturation and resource utilization.
- Dependency health and latency.
- Queue lag and background job health.
- Release versions, deployment events, and feature flag changes.
- Links to trace/log explorers pre-filtered by service and time range.

### Dependency Dashboard

For each critical dependency:

- Request count, success/error rate, and latency.
- Timeouts, retries, circuit breaker state.
- Connection pool or concurrency.
- Quotas/rate limits and response codes.
- Trace exemplars or links to representative traces.
- Owner, runbook, and escalation contact.

### Alerts

Alerts should detect meaningful impact tied to SLIs/SLOs or saturation signals. Avoid alerting on individual exceptions if there is no impact. Every alert needs:

- Clear name and description.
- Severity and owner.
- Trigger condition, window, and threshold.
- Pre-filtered dashboard/trace/log links.
- Runbook and verification steps.
- Recovery/resolve condition.

Do not put dynamic trace IDs as labels in alert rules. Alerts should be based on aggregated metrics; traces are opened from dashboards or exemplars during investigation.

## 15. Test Observability Before Production

Telemetry must be tested as part of readiness. A service may return successful requests yet emit no traces, write logs missing correlation IDs, or suffer unexpected metric cardinality growth.

### Test Scenarios

- Send requests through gateways and multiple services; verify traces have all expected spans.
- Call databases and dependencies; check span durations and error statuses.
- Log inside active spans; verify trace ID/span ID appear properly.
- Trigger controlled error requests and locate related logs/traces.
- Publish/consume messages and verify context is propagated or linked.
- Test retries, batches, and fan-outs to verify span links/operation IDs.
- Verify trace sampling and behavior when the Collector/backend is slow.
- Confirm metrics stay accurate when trace sampling is enabled.
- Test dashboard drill-down from alerts/metrics to traces and logs.
- Verify redaction of tokens, headers, queries, and payloads.
- Generate dynamic label values in test environments to catch cardinality issues.
- Verify clock synchronization across components.

### Acceptance Criteria

- Trace IDs are preserved across defined boundaries.
- Logs have consistent correlation fields.
- Metrics have managed names, units, and labels.
- Traces cover critical dependencies and operations.
- Dashboards have working drill-down links.
- Sampling does not break metric/SLO measurements.
- The telemetry pipeline has health metrics and alerts.
- Sensitive data is masked or removed.
- Retention and access permissions are approved.
- Runbooks explain how to look up traces/logs and owners have tool access.

## 16. Runbook When Telemetry Is Missing or Unlinked

If dashboards show metrics but traces or logs cannot be found, identify which layer is breaking the pipeline.

### Path Diagnosis

1. Check if the application is generating telemetry.
2. Check if SDKs, instrumentation, and propagators are initialized.
3. Check if context is injected/extracted across gateways, HTTP, or messages.
4. Check if exporters can send data to the Collector.
5. Check Collector receivers, processors, queues, and exporters.
6. Check backend ingestion, indexing, retention, and query permissions.
7. Check whether sampling/drop rules are removing the target traces.
8. Check clock skew and query time ranges.
9. Check log field mappings, trace ID formats, and service resource attributes.
10. Record the time window of missing telemetry and its impact on investigation.

### When the Backend or Collector Is Unavailable

- Maintain application behavior per policy; do not let telemetry outages break business requests.
- Use bounded batches/queues and backpressure to avoid exhausting resources.
- Monitor dropped telemetry and exporter retries.
- Do not retry infinitely or hold unbounded data in memory.
- Use approved backup observation sources if available.
- Document telemetry gaps and recover the pipeline per runbook.

The observability pipeline is a production system and can also suffer incidents. It requires its own capacity, monitoring, ownership, and recovery plan.

## 17. Example: Finding the Cause of a Latency Spike Across Three Services

Suppose Order API sees p95 latency jump from 250 ms to 2.4 seconds after a release. Error rates remain low, so availability alerts have not triggered.

On-call investigates:

1. The dashboard shows latency rising on the order creation route, primarily in one region.
2. A trace exemplar opens a request with a 2.4-second total duration.
3. The timeline shows Order API took 80 ms, Inventory service took 120 ms, and the Payment provider call took nearly 2 seconds.
4. The payment span shows one retry after a timeout; logs with the same trace ID show slow upstream responses.
5. Dependency metrics show p95 payment latency increased concurrently, while Order API CPU and database metrics are normal.
6. The release timeline shows the new version lowered the timeout and increased retry concurrency, lengthening wait times.
7. The owner verifies the change, adjusts timeouts/retries per policy, and monitors the SLI again.
8. Dashboards confirm p95 returns to baseline; new traces/logs show no unnecessary retries remain.

Looking only at Order API logs, on-call might have concluded generically "request timeout". Looking only at overall metrics, they knew latency rose but could not see which dependency caused the slowdown. Correlated traces and logs pinpointed the exact layer at fault.

## 18. Evidence Required in the Operational Readiness Review

ORR must confirm telemetry supports detection, investigation, and recovery verification under realistic conditions.

| Evidence | What to Confirm |
|---|---|
| Instrumentation inventory | Critical services, frameworks, clients, runtimes, and dependencies are instrumented |
| Correlation design | Trace/request/operation/message IDs and context propagation mechanisms |
| Log schema | Timestamps, severity, service/version, trace/span IDs, and redaction |
| Metric catalog | Names, units, types, labels, and cardinality policy |
| Trace coverage | Spans for HTTP/RPC, databases, queues, and critical dependencies |
| OTel pipeline | SDK, Collector, processors, exporters, backend, and health monitoring |
| Sampling policy | Head/tail sampling, error/latency rules, and cost limits |
| Dashboards/alerts | SLIs/SLOs, dependencies, saturation, and drill-down links |
| Security/retention | Masking, access control, encryption, auditing, and retention |
| Validation report | Results of propagation, log correlation, exemplar, and failure tests |
| Runbooks/ownership | Investigation procedures, telemetry owners, and escalation |

### ORR Questions

- Can on-call move from alerts/SLIs to related traces and logs?
- Is trace context propagated across HTTP/RPC and messages?
- Do request IDs, trace IDs, span IDs, and operation IDs have clear roles?
- Do logs follow a structured schema and avoid secrets/personal data?
- Is metric label cardinality controlled?
- Does sampling retain error/high-latency traces per policy without distorting SLIs?
- Do dashboards have working drill-down links to trace/log explorers?
- Do Collectors/backends have health metrics, capacity, and alerts?
- Do telemetry outages impact business requests?
- Have runbooks and tool access been tested by on-call?

If metrics show errors yet cannot be linked to traces/logs of critical services, ORR must record the gap and remediation plan before considering investigative capability ready.

## 19. Pre-Handoff Checklist

Before confirming correlated observability is ready:

- [ ] Logs, metrics, and traces have clear purposes and owners.
- [ ] Correlation context is defined across HTTP/RPC and messages.
- [ ] Trace IDs/span IDs are attached to logs in the proper context.
- [ ] Request IDs, operation IDs, and event IDs are not used interchangeably at random.
- [ ] Log schema includes timestamp, severity, service/version, and error fields.
- [ ] Secrets, tokens, PII, and sensitive payloads are redacted.
- [ ] Metrics have stable names/units/labels and controlled cardinality.
- [ ] Histograms/percentiles suit latency SLIs.
- [ ] Exemplars or drill-down paths to traces work if supported by the platform.
- [ ] Trace spans cover critical dependencies and operations.
- [ ] Context propagation across gateways, services, and messages is tested.
- [ ] Sampling policy is documented with cost controls.
- [ ] Collectors/backends have health checks, capacity, alerts, and failure behavior.
- [ ] Dashboards and alerts link to appropriate runbooks, traces, and logs.
- [ ] On-call has executed an end-to-end investigation drill.
- [ ] Evidence, owners, and remaining gaps are recorded in ORR.

## Conclusion

Logs record events, metrics show trends and impact magnitude, and distributed traces describe the path and timing of an operation across multiple components. When signals share correlation context, service identity, and consistent data conventions, operators can move from detecting anomalies to root causes without fragmented searches.

To achieve readiness, validate context propagation, structured logging, metric cardinality, span coverage, sampling, dashboard drill-down, security, and telemetry pipeline reliability. The strongest evidence is that an on-call engineer can perform an end-to-end investigation in a production-like environment, locate relevant traces/logs, and use metrics to confirm the service has recovered.
