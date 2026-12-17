# Limitations of Trace Data When Missing Trace Context, Sampled Out, or Losing Spans

Jaeger enables observing a request's path across multiple services by grouping spans into traces. However, a trace in Jaeger reflects only spans that were created, propagated with valid context, retained by sampling, transmitted successfully, and persisted. If any link in the chain breaks, a trace may fail to appear, split into multiple parts, or fail to show accurate timings and relationships between services.

In Jaeger v2, applications are typically instrumented with OpenTelemetry and send spans over OTLP. The ingestion pipeline can include receivers, processors, and exporters/storage; the Query Service and Jaeger UI read stored data. Jaeger cannot infer a span that was never created or recover spans dropped before reaching storage. Accurate diagnosis requires distinguishing three categories of issues: missing or broken trace context, intentional sampling, and unexpected data loss.

## 1. Trace ID, Span ID, and Context Propagated Between Services

### What Is a Trace ID Used For?

A Trace ID identifies a trace across services. Every span belonging to the same trace must carry the same trace ID. Each span also has its own span ID; child spans store a parent span ID to indicate which span called or created them.

Under the W3C Trace Context format commonly used in OpenTelemetry:

- Trace ID is 16 bytes, typically displayed as 32 hexadecimal characters.
- Span ID is 8 bytes, typically displayed as 16 hexadecimal characters.
- All-zero trace IDs and span IDs are invalid identifiers.
- Parent span ID indicates direct parent relationship; it does not replace the trace ID.

Trace ID answers "which traced request do these spans belong to?". Span ID and parent span ID answer "which operation is this and how does it relate to other operations?". If logs record only a span ID without a trace ID, opening the corresponding trace becomes much harder.

### Context Propagation Keeps Traces Continuous

When one service calls another, instrumentation must pass trace context across the communication boundary. For HTTP, W3C Trace Context typically uses the `traceparent` header; for other protocols, the corresponding OpenTelemetry instrumentation or propagator handles context injection and extraction. The receiving service reads context from the request, creates a new span with the same trace ID, and sets its parent to the incoming caller span.

An illustrative `traceparent` header:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

In this example, `00` is the format version, the next 32 characters are the trace ID, the following 16 characters are the parent span ID, and `01` indicates the sampled flag is set. Real headers must follow the W3C specification; do not manually concatenate strings or substitute arbitrary trace ID values.

If a request arriving at service B does not carry valid context, the SDK in B typically starts a new trace with a new root span. Operations in A and B may still be recorded individually, yet Jaeger cannot tell they belong to the same request. In the UI, operators will see two distinct trace IDs even when business logs confirm both originated from the same request.

Common reasons propagation breaks include:

- A proxy, API gateway, or middleware strips or fails to forward the `traceparent` header.
- Services use mismatched propagators or incompatible extract/inject configurations.
- Application code creates a new span outside the active context, or fails to propagate context across asynchronous tasks.
- A queue, message broker, or worker fails to write and restore trace context from message metadata.
- Headers are deleted, overwritten, or rejected during inspection across trust boundaries.
- A component generates a fresh trace ID instead of continuing the received context.

`baggage` can carry metadata across services, but it does not replace trace ID or parent span ID. Do not put secrets, tokens, or unnecessary personal data into baggage since that metadata can be forwarded across many components.

## 2. What Happens When Trace Context Is Missing?

Missing trace context does not always mean the application failed to create spans. The observed outcome depends on instrumentation and where context broke:

| Situation | Outcome Visible in Jaeger | Analytical Consequence |
|---|---|---|
| Application is not instrumented | No spans from that application | Internal operations of that service are invisible |
| Service receives request without extracting context | Service creates a root span with a new trace ID | Trace splits into multiple separate traces |
| Service extracts context but creates no operation span | Trace may pass through the service yet lack internal detail | Exact internal operation or time spent cannot be identified |
| Async task fails to propagate context | Worker may create a new trace or lack parent-child linkage | Link between initial request and background job is lost |
| Logs do not record trace ID | Trace may still exist in Jaeger | Difficult to pivot from logs to trace during investigation |

When no trace ID is available in logs or requests, you can still search traces using other criteria if spans were persisted and the backend supports querying them: service, operation, time range, tags, or attributes. Narrow results using non-sensitive business attributes and confirm the trace ID once found. Search queries cannot retrieve spans that were never sent or were dropped before storage.

To maintain linkage across boundaries:

1. Use standard OpenTelemetry instrumentation or propagators for the protocols in use.
2. Verify middleware on both sender and receiver injects/extracts context.
3. For queues or message brokers, write trace context into message metadata and restore it when the consumer processes the message.
4. For background work intentionally decoupled from the request, decide clearly between parent-child relationships and span links; never attach a fake parent just to make the timeline look continuous.
5. Record `trace_id` and `span_id` in logs using a consistent format to correlate logs with Jaeger.

## 3. Sampling: Reducing Data Volume and Limiting Visibility

Sampling is an intentional decision about which traces/spans to keep or drop. Distributed systems can generate massive span volumes; storing everything at all times increases network, CPU, memory, and storage costs. Sampling controls data volume, though dropped traces will lack complete evidence in Jaeger.

### Head Sampling

Head sampling decides early, typically inside the OpenTelemetry SDK when the root span is created. The decision is made before the final outcome of the request is known. If a trace is not selected, the SDK may skip recording or exporting its spans depending on the sampler and configuration in use.

The advantage of head sampling is capping data volume right at the source, reducing load on exporters and collectors. The limitation is difficulty selectively capturing requests with errors or high latency when those traits only surface late in the request. An error request dropped at the head cannot be recovered by a downstream tail sampler.

With parent-based sampling, the parent's decision influences child span sampling. This keeps services consistent on the same trace decision, provided sampled flags and sampler configurations are aligned across services. A service independently overriding context handling can produce inconsistent or partial traces.

### Tail Sampling

Tail sampling defers the decision until the collector has received some or most of a trace's spans. The processor buffers traces in memory for a waiting period, then applies rules such as keeping traces with errors, traces exceeding a duration threshold, or a percentage of traces.

Tail sampling allows decisions based on the final outcome of a request, though it requires appropriate resources and routing:

- Spans of the same trace must arrive at the same tail-sampling processor so decisions rely on a consistent dataset. In distributed collector clusters, trace-ID-based routing is normally required.
- The decision wait window must be long enough for late-arriving spans, though lengthening the wait increases memory usage.
- Limits on buffered trace counts must match traffic and wait times. When limits are exceeded, the processor may drop data or enforce configured limit behavior.
- Spans arriving after a decision has been made may not be handled like the earlier portion of the trace; exact behavior depends on processor configuration and version.

Tail sampling can only select among spans that actually reached the collector. If the SDK dropped the trace via head sampling, the request was uninstrumented, or the exporter lost spans, tail sampling cannot reconstruct the missing data.

### Comparing the Two Sampling Approaches

| Criterion | Head Sampling | Tail Sampling |
|---|---|---|
| Decision timing | When trace/span starts | After collector receives spans and waits for decision window |
| Typical configuration point | OpenTelemetry SDK | Collector processor inside pipeline |
| Information used to decide | Information available at start and parent context | Attributes, status, duration, or spans received in the trace |
| Primary resource cost | At application and exporter | Memory, CPU, and routing at collector |
| Limitation | Cannot foresee final errors or latency | Cannot retain spans that never reached collector; must handle late arrivals |

No single sampling rate fits every service. Set targets based on traffic volume, storage capacity, investigative needs, and request criticality. For critical flows, policies retaining error traces or dedicated rates may be needed, while verifying collector/storage cost and capacity.

## 4. Distinguishing Sampling from Unexpected Span Loss

A trace missing spans may be due to sampling, or due to failures during generation, transmission, processing, or persistence. These two cases require different responses.

| Indicator | Intentional Sampling | Unexpected Span Loss |
|---|---|---|
| Rules | Configured sampler or sampling processor exists | May have no matching drop rule |
| Repeatability | Typically follows deterministic conditions or target rates | Often spikes under high load, network errors, or backend overload |
| Operational signals | Policy-driven decisions and dropped-trace counts are observable | Full queues, export retries, refused spans, storage write errors, or dropped counters appear |
| Action | Review policy, rates, and observability goals | Locate the leak across SDK, network, collector, and storage |

Do not blame sampling just because a trace does not appear. If SDK sampling is configured, an unsampled trace may never reach Jaeger. Conversely, if a trace was sampled yet export failed, that is a transport failure to investigate.

## 5. Points Where Spans Can Be Lost

Trace data passes through many components. A failure at any hop can leave Jaeger with only a partial trace.

### Inside the Application and OpenTelemetry SDK

- Instrumentation does not cover the operation or execution path.
- The sampler drops the trace per policy.
- The span processor or exporter has a bounded queue; under application overload, the queue can fill up.
- The application exits abruptly before queued data is exported.
- The exporter cannot reach the OTLP endpoint, times out, or hits auth/TLS errors.
- Endpoint, protocol, or encoding mismatches the receiver.

### In Transit and at the Collector

- Network interruptions, bad DNS, proxies, or firewalls block connections.
- The receiver rejects payloads due to size limits, connection limits, or overload.
- The collector runs out of CPU/memory, restarts, or hits resource limits.
- Processors filter or drop spans per configuration.
- Exporter queues fill up, retries exhaust, or the exporter fails to send to the backend.
- The tail-sampling processor receives incomplete spans, misroutes traces, or hits memory limits.

### At Storage and Query Time

- The backend is unavailable, rejects writes, or runs out of disk space.
- Indices have not refreshed or newly ingested data is not yet queryable.
- Retention has already expired old traces.
- The Query Service connects to the wrong backend, queries the wrong time window, or applies overly restrictive filters.
- The operator has a trace ID but searches in a different environment, cluster, or storage backend.

The Jaeger UI can only display what the Query Service reads from storage. Empty results do not prove the application emitted no requests; trace status from the SDK down to the backend.

## 6. Diagnosing Split Traces or Missing Spans in Jaeger v2

### Step 1: Confirm the Trace ID at Each Hop

Pick a reproducible request. Record the trace ID in logs at the entry-point service and downstream services. If the entry service and downstream service show different trace IDs, inspect the `traceparent` header, inject/extract middleware, and context propagation in asynchronous tasks.

If trace IDs are absent from logs, search by service, operation, time range, and matching attributes. Once a trace is found, compare the trace ID and parent span ID across spans to pinpoint where the chain broke.

### Step 2: Confirm Spans Are Created and Exported

Check instrumentation in the relevant code paths, the SDK sampler, and span processor/exporter settings. Verify the OTLP endpoint, gRPC or HTTP protocol, TLS/auth, and export errors. Where possible, send a test request explicitly marked for sampling in an appropriate environment to verify the path.

Do not turn on 100% sampling on a high-traffic production system for prolonged testing. Use a test environment or a narrow request scope, then restore operational policies.

### Step 3: Check the Collector Pipeline

In the Jaeger v2 pipeline, verify whether the OTLP receiver accepted data, whether processors filtered or sampled it, and whether the exporter/storage wrote successfully. Read collector logs around the request timestamp. If using tail sampling, verify trace-ID routing, decision wait timeouts, and active trace limits.

Useful collector metrics typically include:

| Common Metric | Investigative Meaning |
|---|---|
| `otelcol_receiver_accepted_spans` | Number of spans accepted by the receiver |
| `otelcol_receiver_refused_spans` | Number of spans refused by the receiver |
| `otelcol_processor_dropped_spans` | Number of spans dropped by a processor, if emitted by that processor |
| `otelcol_exporter_sent_spans` | Number of spans successfully sent as defined by the exporter's metrics |
| `otelcol_exporter_send_failed_spans` | Number of spans that failed to send |

Exact metric names, labels, and availability can vary by Collector version, distribution, and telemetry configuration. Check the actual metrics exposed by your running Jaeger v2 instance, and compare counter deltas over the same time window. An increasing metric alone does not prove which specific span was lost; correlate with logs, trace IDs, and per-pipeline numbers where available.

### Step 4: Verify Storage and Querying

Check exporter errors, backend health, disk capacity, write permissions, indices, and retention. Confirm the Query Service points to the right storage and queries a sufficiently wide time range, accurate service name, and unrestrictive duration/tag filters. If data was just ingested, allow for ingest/index refresh delay per deployment behavior before retrying.

### Step 5: Compare Spans Within the Same Trace

If a trace is found yet misses a branch, check whether the parent span exists, whether child spans share the same trace ID, and whether parent span IDs point to persisted spans. Child spans can survive even when a parent span is lost; conversely, a parent span can appear without child spans due to sampling or export errors. Use timestamps and logs to identify which hop has no data.

## 7. Example: A Trace Split at an HTTP Boundary

Suppose the request flow is:

```text
Client -> API Gateway -> Order Service -> Inventory Service
```

The Gateway creates a span with trace ID `4bf92f3577b34da6a3ce929d0e0e4736`. The Gateway forwards the request to Order Service with the `traceparent` header. Order Service continues the same trace ID and creates a child span. However, middleware in Order Service fails to inject the header when calling Inventory Service. Inventory Service receives no context and starts a new trace.

The resulting view in Jaeger looks like:

```text
Trace A: Gateway
  └── Order Service

Trace B: Inventory Service
```

Operators see two traces instead of one continuous trace. Searching solely by the Gateway's trace ID will miss Trace B. The fix is configuring the propagator and HTTP middleware in Order Service, verifying header injection and extraction on both ends, and replaying a test request. No manual manipulation of trace IDs is needed.

## 8. Example: Distinguishing Sampling from Exporter Failures

A service handles 1,000 requests over a time window. The SDK uses head sampling at a 10% rate. In principle, only a subset of traces is selected to record and export; the actual observed count fluctuates around the target depending on how the sampler works and traffic patterns. Unselected traces are not export failures.

During another traffic burst, the sampler keeps the same rate, yet the exporter encounters timeouts and its queue fills up. Here, the number of traces arriving in Jaeger falls below the number selected. Check exporter error logs, queue depth, and send failure metrics to recognize the transport failure. Raising the sampling rate will not relieve a congested queue or overloaded backend; it can worsen the pressure.

When assessing completeness, compare quantities sharing the same scope and time window: spans created/sampled at the SDK if measurable, spans accepted by the receiver, spans dropped by processors, spans sent by the exporter, and queryable data. Do not compare counters with different units, labels, or pipelines directly to claim an exact loss percentage.

## 9. Operational Practices to Reduce Observability Gaps

- Standardize OpenTelemetry SDKs, propagators, and instrumentation conventions across services.
- Ensure HTTP middleware and message consumers preserve trace context across synchronous and asynchronous boundaries.
- Log trace ID and span ID in structured logs; do not put unnecessary sensitive data into span attributes or baggage.
- Choose sampling based on traffic, investigative requirements, and storage budget; document where sampling decisions occur.
- If using tail sampling, route all spans of the same trace to the same processor and size memory limits and wait windows to real traffic.
- Monitor export errors, queues, receiver refused counts, processor drops, and exporter send failures across SDK/collector/backend.
- Check storage health, capacity, and retention; ensure the Query Service queries the matching backend.
- Run periodic synthetic test requests across multiple services and async paths to verify trace IDs, parent-child links, and expected spans.
- When changing collector or sampling configs, observe metrics before and after changes to detect unintended data drops.

## 10. Limitations to Remember

Traces are observed data, not an absolute complete recording of every activity in the system. Trace IDs group spans when context propagates properly; they cannot stitch together spans whose context was lost without surviving correlation data. Sampling intentionally drops data by policy; tail sampling decides only on spans that reached the collector. Span loss caused by SDK, network, collector, or storage failures must be investigated at the exact failing hop.

When a trace is incomplete, first check whether the trace ID survived across services, then verify the sampling policy, and finally trace ingestion, processing, and export counters down to storage. This systematic approach separates intentional observability limits from pipeline data loss in Jaeger v2, preventing misdiagnosis of application errors or latency.
