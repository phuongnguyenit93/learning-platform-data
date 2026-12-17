# Correlating Metrics, Logs, and Traces Across Execution Flows

A request traversing multiple components can slow down for many different reasons: waiting in queues, waiting for threads, acquiring connections, executing queries, making HTTP calls, retrying, or processing responses. Metrics, logs, and traces provide three complementary lenses for pinpointing root causes. Metrics reveal system-wide trends and impact magnitude; logs record specific events with context; traces capture the execution path, causal relationships, and timing of every step in a request.

None of the three tools replaces the other two. A dashboard can show rising connection acquisition latency without naming which specific request was affected. Logs can record a timeout without showing whether the request waited in a queue or the database. Traces can highlight one slow span without showing how severely the overall system is degraded. In the **RUNTIME_RESOURCE_MANAGEMENT** module, combining all three signals links symptoms directly to CPU, heap, thread, file, socket, connection pool, and buffer usage.

## 1. Three Signals Answer Three Groups of Questions

| Signal | Primary Question | Typical Data |
|---|---|---|
| Metrics | What is changing across the entire service? | Request rate, error rate, latency, active threads, pool pending, heap usage |
| Logs | What specific event happened and in what context? | Timeouts, rejections, connection failures, cleanup errors |
| Traces | Which steps did one request take and where did it slow down? | Span durations, parent-child relationships, queue wait, DB calls, retries |

Metrics are normally aggregated over time and bounded dimensions. Logs capture discrete events that can carry richer fields. Traces group spans into a single execution flow sharing a common trace ID.

## 2. Starting from an End-to-End Execution Flow

Example order-creation request:

1. API gateway receives the request.
2. Service authenticates and validates tenant.
3. Request waits on an executor or admission permit.
4. Service acquires a JDBC connection.
5. Service runs queries and commits a transaction.
6. Service calls the payment service over HTTP.
7. On transient errors, service retries within deadline and retry budget.
8. Service serializes the response and returns to the caller.

Each step can consume threads, CPU, heap, sockets, or connections. Name phases consistently across metrics, logs, and spans so the same phenomenon can be linked across layers.

A well-instrumented trace shows time spent in each step. Metrics tell you how many requests experienced that behavior. Logs supply exception details, policy outcomes, and cleanup state for a specific request.

## 3. Using Metrics to Detect Broad Symptoms

Metrics excel at monitoring trends, saturation, and SLOs:

- Request rates and throughput.
- Error rates by error type.
- Latency histograms p50/p95/p99.
- Executor active threads, queue depth, and rejections.
- Connection pool active, idle, pending, and acquisition latency.
- Heap used, allocation rate, GC pauses, and old-generation occupancy.
- Direct memory and buffer usage where instrumented.
- Open file descriptors, socket counts, and connection counts.
- CPU usage, throttling, and container memory pressure.
- Timeout, cancellation, retry, and load-shedding counters.

Metrics should answer whether the service is approaching resource limits and exactly when the shift began.

## 4. Using Logs to Understand Specific Events

Logs help explain how an individual operation failed:

- Requests rejected due to exhausted admission capacity.
- Connection acquisition timeouts.
- JDBC query timeouts or transaction rollbacks.
- Downstream HTTP errors or closed sockets.
- Cancelled tasks or executor shutdowns.
- Buffer release or temp-file cleanup failures.
- Retries halted due to exhausted deadlines or retry budgets.

Logs need event names, severities, timestamps, service, environment, dependency, outcome, and trace context. Never log entire payloads or credentials just for extra context; log curated fields instead.

## 5. Using Traces to See Timing and Causality

A distributed trace consists of a trace and multiple spans. A trace represents a logical operation; each span represents a specific phase or sub-operation.

A span typically contains:

- Operation name.
- Start time and duration.
- Parent span or span link.
- Bounded attributes.
- Events at key milestones.
- Status/error.
- Trace ID and Span ID.

Traces reveal whether a request waited 400 ms in the connection pool or spent 400 ms executing the query. They also identify which downstream call contributed most of the latency and which retries occurred.

## 6. Trace ID and Span ID

A Trace ID identifies a trace across services. A Span ID identifies an individual span within that trace.

One trace can contain many spans:

~~~text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

  Span A: HTTP server request
    Span B: executor queue wait
    Span C: JDBC connection acquire
    Span D: database query
    Span E: HTTP client request
      Span F: retry attempt 2
~~~

Log events emitted inside a span can record `trace_id` and `span_id` to jump directly to the trace. Trace IDs are not request payloads or secrets; still, because they correlate activity across systems, apply proper access controls and retention policies.

## 7. Propagating Trace Context Across Service Boundaries

For multiple services to contribute to one trace, callers must pass trace context over the network. The W3C Trace Context standard typically uses headers:

- `traceparent`: trace ID, parent span ID, and trace flags.
- `tracestate`: vendor-specific data per specification contract.

HTTP client instrumentation usually injects context automatically when properly configured. Server instrumentation extracts context from incoming headers to link server spans back to the caller.

Do not generate a fresh trace ID at every service if the request belongs to the same logical trace. If context is dropped at one hop, the trace fractures into disconnected fragments.

## 8. Propagating Context Across Threads and Executors

Context is normally bound to the current execution scope. When submitting tasks to another thread, context does not always propagate automatically unless the executor or instrumentation handles it.

Example using OpenTelemetry `Context` to capture current context and wrap a `Runnable`:

~~~java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    Span span = tracer.spanBuilder("inventory.lookup")
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        lookupInventory();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}));
~~~

This example assumes a configured `tracer` and an executor with its own lifecycle. `parentContext.wrap()` restores context when the task runs. Closing `Scope` in try-with-resources ensures worker context does not leak into subsequent tasks.

## 9. Context Propagation in CompletableFuture

Async callbacks can execute on different threads. Without context propagation, logs and spans inside callbacks can lose their trace ID or spawn unrelated traces.

Capture context before submission and wrap `Runnable`/`Supplier` using your instrumentation's context propagation APIs. With OpenTelemetry Java, use `Context.wrap` for `Runnable`s or an executor wrapper matching your version.

Never rely on manual `ThreadLocal`s without cleanup. Worker threads are reused; leftover context can silently misattribute traces to unrelated subsequent requests.

## 10. Baggage vs. Trace Context

Baggage carries key-value metadata propagated alongside trace context across services—for instance, tenant tier or workload class when permitted by policy.

Baggage is not a dumping ground for full request context:

- Every key/value increases header sizes.
- Metadata propagates across many downstream services.
- Values can originate from untrusted callers if unvalidated.
- Baggage can leak internal or sensitive details.
- High-cardinality values can overwhelm backends if misused as metric dimensions.

Propagate only essential, size-bounded fields from trusted sources. Never put access tokens, emails, payload contents, or personal data into baggage.

## 11. Structured Logging Enables Precise Queries

Structured logs emit events as named fields rather than unstructured free-text strings.

Illustrative JSON example:

~~~json
{
  "timestamp": "2026-12-04T10:15:30.125Z",
  "level": "WARN",
  "event": "connection_acquire_timeout",
  "service": "order-service",
  "pool": "orders-db",
  "timeout_ms": 250,
  "active": 30,
  "idle": 0,
  "pending": 18,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "outcome": "rejected"
}
~~~

Fields must use consistent types and stable names. Use UTC timestamps, numbers for durations/counts, and booleans for flags. Never parse numbers out of free-form log sentences when you can emit dedicated fields directly.

## 12. Injecting Trace Context into Logs

When logging inside an active span, recording `trace_id` and `span_id` lets operators pivot directly from logs to traces.

Use OpenTelemetry logging instrumentation or logging-framework MDC integration. If managing MDC manually, save and restore prior values in `finally` because thread pools reuse workers.

Conceptual example:

~~~java
SpanContext spanContext = Span.current().getSpanContext();
String previousTraceId = MDC.get("trace_id");
String previousSpanId = MDC.get("span_id");

if (spanContext.isValid()) {
    MDC.put("trace_id", spanContext.getTraceId());
    MDC.put("span_id", spanContext.getSpanId());
}

try {
    logger.info("Inventory lookup started");
    lookupInventory();
} finally {
    if (previousTraceId == null) {
        MDC.remove("trace_id");
    } else {
        MDC.put("trace_id", previousTraceId);
    }
    if (previousSpanId == null) {
        MDC.remove("span_id");
    } else {
        MDC.put("span_id", previousSpanId);
    }
}
~~~

This example saves and restores previous MDC values to avoid wiping out an outer scope's context. In production apps, prefer logging integrations that support OpenTelemetry context scopes and safe restoration automatically; if managing MDC manually, always restore in `finally`.

## 13. Never Put Trace IDs into Metric Labels

Trace IDs and span IDs have near-unique cardinality per request. Using them as metric labels creates a new time series on almost every request, inflating metrics backend memory and storage.

Keep trace IDs in logs and traces. Metrics should use dimensions with bounded value sets such as:

- `service`.
- `environment`.
- route template, never full URLs.
- `dependency` name.
- `pool` name.
- `operation` type.
- status class.
- error category.
- workload class.

To link metric samples to specific traces, use exemplars when supported by your metrics backend rather than adding a `trace_id` label.

## 14. Exemplars Link Histograms to Traces

An exemplar is sample metadata attached to a metric observation, typically holding a trace ID or trace reference. It lets operators click from a histogram latency spike directly to a representative trace.

Exemplars do not replace metric labels and do not store every trace ID for every sample. They are selective links between metric observations and traces.

Verify that exporters, Prometheus versions, metrics backends, and tracing backends support exemplars end-to-end. If any pipeline hop strips exemplars, dashboards will lack links even when the application emits trace context.

## 15. Structuring Spans Around Meaningful Phases

A trace should not create a span for every line of code. Create spans for operations meaningful to latency, dependencies, or resource ownership:

- HTTP server requests.
- Queue waits or task execution.
- Semaphore/admission waits.
- JDBC connection acquisition if supported by instrumentation.
- Database queries.
- HTTP client requests.
- Retry attempts.
- File uploads/downloads.
- Buffer processing or external calls with noticeable latency.

Span names should describe the operation without dynamic IDs or payloads. Overly fine spans inflate trace size and overhead; overly coarse spans fail to isolate slow phases.

## 16. Using Span Events for In-Operation Milestones

Not every milestone warrants its own span. Span events fit key moments inside an existing operation:

- Retry scheduled.
- Deadline nearly exhausted.
- Response body consumption started.
- Cancellation requested.
- Resource cleanup completed.
- Queue task expired before start.

Events should include timestamps and a few useful attributes—never large payloads or sensitive data. For high-frequency repetitive events, metrics/counters are usually better than span events.

## 17. Measuring Queue Wait and Execution Separately

If a task takes 900 ms total, you must know how much was spent waiting in the queue versus executing.

Separate the two phases:

- Queue wait: from task acceptance into the queue until a worker starts.
- Execution: from worker start until task completion.

Metrics can include `queue_wait_seconds`, `task_execution_seconds`, `queue_depth`, and `rejected_total`. Traces can model queue wait as a span/event or duration attribute depending on instrumentation.

Do not call queue wait execution time. The two durations have different root causes and fixes.

## 18. Measuring Connection Pools Within the Same Trace

When a request uses JDBC, correlate:

1. Request span.
2. Connection acquisition duration.
3. Query span or database client span.
4. Transaction duration if captured by instrumentation.
5. Connection return/cleanup events when investigating leaks.

Long acquisition time paired with a short query span points to pool waits or slow connection creation. A long query span points to database execution or network delays. Connection usage longer than the query span can reveal application code holding connections during other work.

Not all JDBC instrumentation creates dedicated spans for pool acquisition. You may need timers at the `DataSource` boundary and bounded span events/attributes.

## 19. Observing Resource Lifecycles via Metrics and Traces

Runtime resources can be observed with paired signals:

| Resource | Metrics | Traces/Logs |
|---|---|---|
| Thread/executor | active, queue depth, rejections | queue wait, task execution, cancellation |
| Connection pool | active, idle, pending, acquire latency | acquire timeouts, query spans, usage durations |
| Heap | used, committed, allocation, GC pauses | request phases driving allocation or incident dumps |
| Direct buffers | bytes/count, allocation failures | buffer ownership and cleanup events |
| Sockets | open connections, errors, timeouts | connect, TLS, request/response spans |
| Files | open FDs, temp bytes, cleanup failures | file operations and cleanup events |
| CPU/container | usage, throttling, pressure | long spans, CPU-heavy tasks, scheduling delays |

Metrics show aggregate utilization and pressure. Traces and logs identify which specific requests or operations hold those resources.

## 20. Correlating Retry Attempts Inside One Logical Request

Retries are multiple attempts of the same logical operation. Traces should preserve the link to the parent request while distinguishing each attempt.

Example structure:

~~~text
order.create (root)
  ├─ inventory.call attempt=1 (error)
  ├─ retry.backoff (event)
  ├─ inventory.call attempt=2 (timeout)
  └─ inventory.call attempt=3 (success)
~~~

Each attempt should carry bounded attributes for attempt number, dependency, and outcome. Do not start an unrelated root trace for every retry when they belong to the same logical request.

If a retry is scheduled far later or runs inside an independent background workflow, span links may fit better than standard parent-child nesting. Choose relationships based on semantics and backend rendering support.

## 21. Correlating Timeouts, Cancellations, and Cleanup

Timeouts can cause callers to stop waiting before operations truly stop. Observability must distinguish:

- Deadline exceeded.
- Cancellation requested.
- Cancellation acknowledged / operation ended.
- Resource released.
- Cleanup failed.

Record these milestones using appropriate metrics, logs, or span events. For example, `cancellation_lag` measures the gap from cancellation request to actual operation termination.

Do not record cleanup completed as soon as a `Future` wrapper times out if workers or transports still hold resources. Events must reflect actual owner lifecycles.

## 22. Correlating Logs by Trace and Request

A structured log record can include:

- `trace_id` and `span_id`.
- `request_id` if the system maintains its own ID with a clear contract.
- `service` and `instance`.
- route template or operation name.
- `dependency`/`pool`.
- `outcome`/error category.
- attempt number.
- duration and remaining deadline.
- relevant resource state.

Request IDs and trace IDs serve different purposes. Request IDs may be minted by gateways or applications for a single request boundary; trace IDs follow tracing standards across multiple services and spans.

Do not trust arbitrary caller-supplied identifiers without validation, as they can enable log injection or spoof correlation.

## 23. RED and USE for Dashboards

Two complementary dashboard groupings:

**RED** for requests/services:

- Rate: requests per second.
- Errors: error ratio or failed requests.
- Duration: latency distributions.

**USE** for resources:

- Utilization: fraction of capacity in use.
- Saturation: queuing or waiting levels.
- Errors: resource-related errors.

For a connection pool: utilization is `active/maximum`; saturation is `pending`/acquisition wait; errors are acquisition timeouts or creation failures.

For an executor: utilization is active workers; saturation is queue depth/wait; errors are rejected tasks or task failures.

## 24. Choosing Bounded-Cardinality Metric Dimensions

Each label combination creates a time series. Dynamic labels like user ID, request ID, trace ID, SQL text, or full URLs explode cardinality.

Prefer:

- route templates such as `/orders/{id}`.
- configured dependency names from a controlled list.
- fixed pool names.
- status classes such as `2xx`/`4xx`/`5xx`.
- normalized error types.
- workload classes or bounded tenant tiers.

If tenant-level debugging is needed, use sampled logs/traces, top-N aggregations, or bounded cohorts. Never emit per-tenant time series without a strict cardinality budget.

## 25. Intentional Trace Sampling

Trace sampling reduces storage and transport costs. Approaches include:

- Head sampling: decided upfront when the trace starts.
- Tail sampling: decided after observing the trace—for example, keeping errors or high-latency traces.

Head sampling is simple and cuts overhead early, though it can discard traces that only become slow near the end. Tail sampling captures far more interesting traces, at the cost of collector buffering and capacity.

With tail sampling, size collector memory, decision wait windows, and overflow policies. Sampling must remain consistent enough that cross-service traces do not break unexpectedly; use trace-aware sampling or proper context propagation.

## 26. Retaining Error and High-Latency Traces

A policy may prioritize retaining:

- Traces with error status.
- Traces exceeding latency thresholds.
- Traces with exceptions or timeouts.
- Traces with high retry counts.
- Traces from critical workload classes.

Do not keep full payloads inside error traces if sensitive data is present. Sampling policies and retention must obey access controls, storage quotas, and privacy requirements.

Trace sampling never replaces error counters. Even when traces are sampled out, metrics must still count every error and timeout.

## 27. Logs Also Need Sampling and Rate Limiting

A failing dependency can make thousands of requests log identical stack traces every second. Log volume can fill disks, saturate network ingestion, and bog down logging backends.

Apply:

- Rate limits on repetitive logs.
- Sampling on high-frequency success events.
- Aggregated counters for occurrence totals.
- Sampled logs carrying trace IDs for investigation.
- Full details for rare errors or auditable state transitions.

Never sample mandatory audit events dictated by policy. Separate operational logs from audit/security logs, as retention and completeness rules differ.

## 28. Never Log Sensitive Data

Trace attributes, baggage, and logs can traverse many services and storage systems. Never record:

- Passwords, access tokens, or API keys.
- `Authorization`/`Cookie` headers.
- Full request/response bodies by default.
- Unnecessary personal data.
- SQL parameters containing sensitive data.
- Raw file or buffer contents.

Enforce allowlists on attributes and log fields. When payload diagnostics are needed, record sizes, content types, checksums, or data classes instead of contents; collect detailed payloads only through approved procedures.

## 29. Resource Attributes and Service Identity

OpenTelemetry resource attributes describe the telemetry producer, such as `service.name`, `service.version`, `deployment.environment.name`, `service.instance.id`, and cloud/container metadata.

These attributes let you filter metrics, logs, and traces consistently by service, version, environment, and instance across all signals.

Never put request-specific data into resource attributes, since they describe the process/service instance rather than an individual request. Request attributes belong on spans or log events; metrics use only bounded-cardinality dimensions.

## 30. Correlating Metrics and Traces During an Incident

A practical workflow:

1. Dashboards alert on rising connection acquisition p99.
2. Inspect active, idle, pending, and timeout rate.
3. Open an exemplar or representative trace from that timeframe.
4. Inspect connection acquisition, query, and downstream call spans.
5. Take `trace_id`/`span_id` from the trace to pull matching structured logs.
6. Read timeout logs, pool states, and transaction outcomes.
7. Compare against database latency, lock waits, and CPU.
8. Pinpoint which phase holds connections long or slows connection creation.
9. Verify cleanup and recovery once load drops.

Metrics define the window and blast radius; traces pinpoint the phase; logs explain exact events and state.

## 31. Example: A Request Slowing Down at the Pool

Suppose request latency p99 jumps to 1.8 seconds:

- Metrics: pool active = maximum, idle = 0, pending rising, acquisition p99 = 700 ms.
- Trace: a sample request waits 680 ms for a connection, executes a 40 ms query, and then calls a downstream HTTP service for 500 ms.
- Logs: acquisition timeouts appear on other requests; usage time is high inside batch transactions.
- Database metrics: query latency is normal while lock waits rise in a group of transactions.

The initial conclusion should not be "the database needs more connections." Traces and metrics show connections are being held long by a workload; audit transaction scopes, locks, and batch concurrency before enlarging the pool.

## 32. Example Structured Log for Resource Rejection

~~~json
{
  "timestamp": "2026-12-04T10:15:31.250Z",
  "level": "WARN",
  "event": "admission_rejected",
  "service": "order-service",
  "dependency": "payment",
  "workload_class": "interactive",
  "reason": "concurrency_limit",
  "active": 12,
  "capacity": 12,
  "waiter_capacity": 20,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7"
}
~~~

This log explains why the request was rejected and links directly to its trace. `capacity` and `active` are point-in-time snapshots; do not treat them as substitutes for metric time series.

## 33. Observability for Async Tasks and Message Brokers

A message may be received by service A and processed later by a worker in service B. Trace context can be propagated inside message headers via messaging instrumentation.

Observe:

- Publish latency and publish failures.
- Broker queue depth and oldest message age.
- Consumer lag and in-flight messages.
- Processing duration and retries.
- Ack/nack/dead-letter outcomes.
- Task cancellations and deadline expirations.

When messages are processed independently or much later, span links can capture the link to the producer trace. Never keep a server span open for hours just to span an asynchronous message lifecycle.

## 34. Telemetry Pipelines Consume Resources Too

Metrics exporters, log appenders, and trace exporters consume threads, buffers, queues, CPU, network, and memory. When a telemetry backend slows down, export queues can swell and pressure the application.

Configure:

- Bounded batches/queues.
- Export timeouts.
- Bounded retries/backoff.
- Sampling and log rate limits.
- Collector memory limits.
- Explicit drop policies with metrics when telemetry is shed.
- Finite shutdown flush timeouts.

Never let telemetry exports block request threads or use unbounded queues. Telemetry must illuminate the system without becoming a new source of overload.

## 35. Alerting Must Focus on Symptoms and Impact

Do not alert just because a gauge spikes on a single scrape. Combine durations, rates, and multiple signals:

- Request error rate exceeding SLO.
- Sustained rise in p95/p99 latency.
- Rising connection acquisition timeouts.
- Rising executor rejections and queue age.
- Steadily climbing heap/old-gen or GC pauses exceeding budget.
- High CPU throttling paired with rising latency.
- Open file descriptors approaching limits.
- Growing pending tasks or oldest message age.
- Sustained rise in telemetry export drops.

Metrics are the primary source for alerts because they aggregate reliably. Logs and traces serve post-alert investigation and should not be prerequisites for alert rules to fire.

## 36. Correlation Does Not Mean Identical Granularity Across All Signals

Metrics usually aggregate by service, pool, or route template. Logs follow discrete events/requests. Traces follow logical operations and spans.

Do not force all trace attributes into metrics or all metrics into every log line. Pick join keys carefully while preserving each signal's purpose and cardinality:

- Metric labels: bounded dimensions.
- Log fields: curated event context.
- Span attributes: operation context with diagnostic value.
- Resource attributes: service/process identity.
- Baggage: small, controlled metadata approved for propagation.

## 37. Verifying Correlation Quality

An observability test suite should verify:

1. Server requests create valid traces/spans.
2. Trace context is injected/extracted across HTTP hops.
3. Async tasks preserve parent context or links.
4. Logs inside spans carry matching `trace_id`/`span_id`.
5. MDC/context is restored once tasks finish.
6. Metric labels contain no trace IDs or request IDs.
7. Exemplars link to traces when supported by the pipeline.
8. Retry attempts sit inside the same logical trace or carry clear links.
9. Error/timeout logs include outcome and phase.
10. Sampling never drops error metrics.
11. Telemetry exporter queues are bounded and expose drop metrics.
12. PII/secrets never appear in logs, baggage, or span attributes.

Test context propagation on thread-reusing executors to catch context leaking from one request to the next.

## 38. Workflow from Alert to Root Cause

1. **Identify impact:** routes, tenant classes, dependencies, and timeframe.
2. **Read RED metrics:** rate, errors, and duration.
3. **Read USE metrics:** utilization, saturation, and resource errors.
4. **Isolate the resource:** threads, heap, pools, sockets, files, buffers, or CPU.
5. **Open representative traces:** locate slow or failing spans.
6. **Pull matching logs:** query by `trace_id`/`span_id` and event name.
7. **Compare across layers:** application, dependency, container, and database.
8. **Identify the owner:** which task holds the resource and what is its lifecycle.
9. **Verify recovery:** pending, active, latency, and cleanup after remediation.
10. **Capture lessons:** update dashboards, alerts, runbooks, and tests as needed.

Never start by bumping pool sizes or thread counts before identifying which resource is actually saturated.

## 39. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Metrics only | Cannot tell where an individual request slowed down | Link logs and traces |
| Logs only | Hard to spot trends and saturation | Metrics dashboards/alerts |
| Traces only | Sampling can drop events; hard to gauge scale | Error/latency metrics |
| Not propagating trace context | Traces split across services | W3C Trace Context and instrumentation |
| Async tasks losing context | Disconnected logs and spans | Capture/wrap execution context |
| Failing to clean up `ThreadLocal` | Context leaks into unrelated requests | Scoped/MDC restoration |
| Putting trace IDs in metric labels | Cardinality explosion | Use exemplars or log/trace correlation |
| Overly granular spans | High overhead and trace volume | Create spans at meaningful phases |
| Logging every retry/stack trace | Overloads disks and ingestion | Rate limit, sample, aggregate |
| Recording payloads/secrets in telemetry | Data leaks | Allowlists and redaction |
| Alerting purely on raw gauges | Noisy alerts or missed impacts | Combine duration, rate, and SLOs |
| Unbounded telemetry queues | Observability triggers memory pressure | Bounded exporter queues and drop metrics |

## 40. Review Checklist

- [ ] Metrics, logs, and traces have distinct roles and work together.
- [ ] Requests carry valid trace IDs and span IDs.
- [ ] Trace context propagates across HTTP and messaging boundaries.
- [ ] Async executors/callbacks preserve context accurately.
- [ ] MDC or `ThreadLocal` state is restored/cleaned up.
- [ ] Logs are structured with timestamp, service, event, and outcome.
- [ ] Logs include `trace_id`/`span_id` when inside a trace.
- [ ] Metrics cover appropriate RED and USE signals.
- [ ] Resource metrics cover threads, heap, pools, sockets, files, buffers, and CPU.
- [ ] Pending, acquisition, queue wait, and execution times are separated.
- [ ] Retry attempts and cancellation/cleanup are correlated.
- [ ] Metric labels stay within finite cardinality.
- [ ] Trace IDs connect via exemplars or logs, never as metric labels.
- [ ] Sampling preserves error/slow traces per policy.
- [ ] Logs and traces contain no secrets or sensitive payloads.
- [ ] Telemetry exporters enforce finite queues, timeouts, and retry budgets.
- [ ] Alerts target user impact and sustained saturation.
- [ ] Runbooks walk from metrics to traces/logs and resource owners.

Metrics show where the system is under pressure and how wide the impact is; traces show which phase consumed a request's time; logs explain concrete events and states. Propagate trace context across service and async boundaries, emit trace IDs in structured logs, keep metric dimensions bounded, and use exemplars to connect histograms to traces. When all three signals align, operations teams can move smoothly from alert to request, from request to held resource, and from resource to the owner responsible for cleanup.
