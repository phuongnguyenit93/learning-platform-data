# When to Use Traces to Investigate Errors, Latency, and Service Relationships

## Goal: Turning an Anomalous Request into Verifiable Root Cause

In a distributed system, a single request may traverse an API gateway, multiple services, message brokers, workers, and databases. Each component typically maintains its own logs and metrics. When a user reports a failed or slow operation, correlating logs by timestamp and host name can be time-consuming, especially when requests run concurrently or pass through many pods.

Distributed traces link operations related to the same request or workflow. A trace shows where a request started, which services it traversed, which span failed, which operation consumed time, and in what order related calls executed. Jaeger v2 ingests and stores spans, then provides capabilities to search, inspect timelines, and explore relationships between services.

This lesson explains when to use traces, how to select traces with investigative value, how to read evidence in Jaeger, and how to avoid false conclusions. The focus is on three operational questions:

1. **Where did the error occur?** Locate the first span recording an error and determine whether the error originated in the current service or was propagated from a dependency.
2. **Where is the latency?** Identify the span or execution branch dominating total request time, then separate network wait, processing, queuing, and data queries.
3. **How are services related?** Reconstruct the request path, identify critical dependencies, and assess the impact scope when a service encounters an incident.

## When Are Traces More Useful Than Logs or Metrics?

The three observability signals complement one another. Metrics reveal trends and magnitude of an issue; traces show the steps a specific request took; logs provide detailed messages at a point in time or within a single component.

| Operational Question | Signal to Start With | Role of Traces |
|---|---|---|
| API error rate spiked suddenly? | Error rate and request count metrics | Pick failed requests to find the first span with Error status and involved services. |
| p95/p99 latency increased? | Latency histogram by service or operation | Open slow traces to pinpoint which execution branch dominates time. |
| Might a dependency be causing cascading impact? | Per-service error/latency metrics, alerts, and service map | Follow requests passing through that dependency and identify affected callers. |
| A specific request failed? | Trace ID from response, logs, or correlation field | Assemble the request's spans and locate the error inside the call chain. |
| A single pod is behaving abnormally? | Per-pod/container metrics and logs | Use resource attributes in spans to compare traces from that pod against healthy pods. |
| An async job takes too long? | Queue depth, message age, and throughput metrics | Inspect producer/consumer spans, wait times, and relationships between processing steps. |

Traces are especially valuable when answering structural and relational questions: "who did this request call?", "which branch consumed the time?", or "which step originated the failure?". Logs are usually more helpful when detailed error messages are needed; metrics fit system-wide change detection and alerting before users report failures.

Not every problem calls for traces. If a process's CPU stays consistently high, profiling may point to the CPU-heavy function more effectively. If a disk is full, capacity metrics and system logs are typically the right starting point. Traces shine when an issue ties to a request, a processing flow, or interactions across multiple components.

## Understanding the Data to Read in a Trace

A trace is a collection of spans sharing the same `trace_id`. A span represents an operation with a start time, end time, and context. Parent-child relationships represent execution structure; each span has its own `span_id` and can carry attributes, events, status, and links to other spans.

| Field | How to Use During Investigation |
|---|---|
| `trace_id` | Identifies the full journey; used to correlate with logs or responses if recorded by the system. |
| `span_id` | Identifies a specific operation, useful when matching a single service's logs. |
| `parent_span_id` | Identifies the parent span and the operation's position in the trace tree. |
| `service.name` | Shows which service emitted the span; should be stable across pods and versions. |
| `name` | Describes the operation, such as `POST /orders` or `SELECT orders`. |
| `kind` | Distinguishes `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, and `CONSUMER`. |
| `start_time`, `end_time` | Define the span's timing and duration on the timeline. |
| `status` | Indicates whether the operation was marked as an error or successful. |
| `attributes` | Add HTTP method/status, database operation, messaging destination, pod, namespace, or safe business context. |
| `events` | Record timestamped occurrences, such as an exception or an operation lifecycle milestone. |
| `links` | Link a span to another trace/span when the relationship is not a simple parent-child tree. |

`Resource` describes the telemetry emission source, typically including `service.name`, `service.version`, deployment environment, and Kubernetes attributes such as namespace, pod, or container. When investigating after a rollout, `service.version` and workload metadata help compare the new version against the previous one. When all pods share the same `service.name`, Jaeger can group them under one service; pod attributes help isolate a specific instance.

### Parent and Child Spans Are Not Always Additive Time

A parent span's duration usually encompasses the time child spans are running. If a request calls three dependencies concurrently, the child spans can overlap on the timeline. Summing their durations will exceed the actual request time. When analyzing latency, inspect the timeline and critical path rather than summing all span durations.

A `CLIENT` span typically represents the caller side, while a `SERVER` span represents the receiving side. The two matching spans may live in different services yet remain linked in the same trace through context propagation. For asynchronous processing, `PRODUCER` and `CONSUMER` represent publishing and receiving messages; the relationship may be represented via context or span links depending on the processing pattern.

## Workflow for Starting an Investigation in Jaeger

A good trace query needs a search scope narrow enough to avoid pulling in unrelated requests. When receiving an alert or incident report, record the timestamp, affected service/operation, environment, deployed version, and a request identifier if available.

Practical workflow:

1. **Identify the symptom:** rising errors, rising latency, a disconnected service, or a delayed async flow.
2. **Select service and operation:** start with the entry-point service or the service flagged by metric alerts.
3. **Narrow the time range:** pick a window covering the incident, accounting for time zones and clock alignment across systems.
4. **Add filters:** use service, operation, duration, tags, or error status when those fields are available in the UI and instrumented in data.
5. **Select representative samples:** open an error or slow trace, then compare it with a successful trace of the same operation under roughly similar conditions.
6. **Read root to leaf:** locate the root span, follow child branches, and look for spans with Error status, abnormal duration, and events at failure time.
7. **Correlate evidence:** use `trace_id`, `span_id`, timestamps, service version, and resource attributes to find related logs or metrics.
8. **Verify the hypothesis:** inspect more similar traces, check another pod/version, or replay a controlled test request before concluding.

Do not simply open the longest trace and declare it the general root cause. A single trace may be skewed by a cache miss, a large payload, a retry, or a transient glitch. Inspect multiple traces in the same cohort and cross-check against aggregate metrics.

## Using Traces to Investigate Errors

### Finding the First Span That Originated an Error

When a request returns HTTP 500, open the trace and look for spans with `Error` status, exception events, or HTTP/database attributes indicating failure. Start from the error span closest to the leaf in time and causality—the earliest origin—then trace back up through parent spans to see how the error propagated.

For example, the gateway returns 502 because `checkout-service` received no response from `payment-service`. The trace might show:

```text
api-gateway       SERVER   status=Error  0 ms ---------------- 820 ms
└── checkout      SERVER   status=Error  8 ms --------------- 790 ms
    └── payment   CLIENT   status=Error  35 ms -------------- 760 ms
        └── payment SERVER status=Error  42 ms -- 710 ms
            └── database CLIENT status=Error  80 ms -- 690 ms
```

In this example, the errors observed at the gateway and checkout may merely be downstream effects. The database span is where the error is first recorded in that branch, so inspect its exception event, database operation, and logs with matching `span_id` to pinpoint the specific failure. If the database span lacks sufficient detail, the trace still isolates the operation and timestamp to pivot to database logs or monitoring.

### Distinguishing Root Errors from Propagated Errors

One error can be recorded across multiple layers. When downstream returns an error, upstream may set Error status on both its client call span and its request-handling server span. Therefore, the number of error spans does not equal the number of independent causes.

Distinguish between:

- **Originating error:** the first operation that failed to complete properly, such as a database query timeout or a dependency refusing connection.
- **Propagated error:** a calling service receives an error and returns a corresponding error to its caller.
- **Policy-induced error:** timeouts, retry exhaustion, circuit breakers, or validation at one layer can produce errors even when the dependency is healthy.
- **Handled error:** the application catches an exception and uses a fallback; the span may carry an event or attributes showing the issue while its final status may not be Error.

Do not assume every HTTP 4xx is a system failure. `404` can be a valid business outcome, while `429` can be policy-based throttling. Conversely, an operation can fail without an HTTP status, such as message processing being retried or a database transaction rolling back. Read operation, status, attributes, and business context together.

### Using Exception Events and Logs to Confirm

OpenTelemetry semantic conventions define how to record exceptions along with HTTP, database, and messaging attributes. When instrumentation records an exception event, examine the exception type, safe message, timestamp, and origin location if present. Then use `trace_id`/`span_id` to locate matching logs.

Traces do not replace full stack traces or detailed logs. Avoid writing tokens, cookies, passwords, payment data, or personally identifiable information into span attributes and exception messages. When correlation is needed, use controlled identifiers with appropriate retention limits.

## Using Traces to Pinpoint Latency Causes

### Distinguishing Total Request Time from Per-Operation Time

When p95 or p99 latency climbs, pick traces whose durations fall in the slow region and compare them with normal traces of the same operation. On the timeline, look for the branch spanning nearly the entire request duration. A span with a large duration is not necessarily the cause: it may be a parent span wrapping multiple child operations or a branch waiting concurrently.

An example:

```text
POST /checkout       0 ms -------------------------------------- 900 ms
├── validate-cart   20 ms --- 90 ms
├── inventory      100 ms -------- 280 ms
└── payment        110 ms -------------------------------- 850 ms
    ├── authorize  130 ms ---------------------------- 790 ms
    └── db query   180 ms --- 260 ms
```

In this trace, `payment` dominates request time. The database query occupies only a short slice; inspect the `authorize` span and check outbound calls, retries, timeouts, or internal processing. Looking solely at the parent `payment` duration could wrongly blame the database.

### Finding the Critical Path and Waiting Patterns

The critical path is the sequence of operations determining when the request can complete. In sequential branches, a slow child span extends the parent span. In parallel branches, the branch finishing last usually dominates total time, even though other branches may still consume significant resources.

Common patterns:

| Trace Pattern | Possibilities to Check |
|---|---|
| Long `CLIENT` span and equally long `SERVER` span on receiver | Processing in the dependency, network, or queuing on the receiving side. |
| Long `CLIENT` span with no matching `SERVER` span | DNS/connect timeout, network failure, unpropagated context, sampling, or missing server instrumentation. |
| Database span occupies most of the critical path | Slow query, lock contention, connection pool saturation, missing index, or overloaded database. |
| Repeated retry spans | Unstable dependency, overly aggressive timeout, or retry policy amplifying load. |
| Long gap before consumer span | Message waiting in broker, under-provisioned consumers, or worker scheduling delays. |
| Multiple parallel branches with one finishing late | The slowest branch dictates overall latency; inspect that branch's dependency. |
| Long internal span with no child spans | Finer instrumentation or profiling/logs needed to find the costly code block. |

### Separating Application, Network, and Dependency Latency

A client span typically includes waiting for a connection, DNS, connection setup, TLS/transmission, waiting for response, and response handling. A server span typically covers from when the server receives the request until processing finishes. If the client span is noticeably longer than its matching server span, the difference may lie in the network, proxies, queues, connection setup, or time before/after server instrumentation. This is a clue for further investigation rather than an exact measurement of network latency.

Timestamps across machines can drift due to clock skew. Before interpreting tiny intervals or tightly adjacent span ordering, check time synchronization on nodes and how Jaeger renders the trace. Do not conclude one service ran before another based on a few milliseconds if machine clocks are unreliable.

### Comparing Latency by Cohort Instead of a Single Trace

A single trace explains one request. Metric histograms or querying groups of traces reveal how many requests are affected. Compare normal and slow traces by the same operation, version, deployment zone, or request type. If only a few traces are slow, examine input payloads, cache misses, specific pods, and retries. If most traces slow down at the same dependency, inspect that dependency's load or recent changes.

## Using Traces to Understand Service Relationships

### Reconstructing the Request Path

A complete trace shows which service called which. Using `service.name`, span kind, and parent-child links, you can identify callers, callees, and internal operations. When multiple traces show the same path, you gain evidence of actual dependencies during the observed window.

For example, checkout may call inventory and payment in parallel, then publish a message for asynchronous fulfillment. The synchronous request trace may end once the message is published; the consumer trace may link via trace context or a span link. Not every asynchronous job belongs inside a single span tree.

### What the Service Dependency Graph Can and Cannot Tell You

The service dependency graph provides an overview of communicating services, highlights central nodes, and helps estimate impact scope during a dependency incident. However, the graph depends on instrumentation data and how the system generates and renders relationships. Consistent `service.name` values and sufficient client/server spans or messaging metadata are needed to detect edges. Some graph views require span metrics or service graph metrics produced by an appropriate pipeline; do not assume trace storage alone automatically renders every graph dashboard.

The graph summarizes relationships observed within the collected dataset and time window. It does not prove every possible call path, cannot show uninstrumented dependencies, and may omit very low-volume traffic or traces dropped by sampling. Open individual traces to verify actual paths before changing architecture or blaming a service.

### Determining Blast Radius

When a service fails, traces from multiple callers show which business flows are impacted. A dependency called by many services can have a large blast radius. Conversely, a service backing only a minor feature may have a narrower impact.

During an investigation:

1. Find error traces containing the suspected dependency.
2. Group by calling service and operation to identify affected callers.
3. Compare caller error rates and latency against traces that bypass that dependency.
4. Check whether callers have fallbacks, caches, retries, or circuit breakers.
5. Cross-check dependency metrics to distinguish internal failures from load or connection errors.

Do not rely on the graph alone to decide service recovery priority. Combine user impact, traffic volume, SLOs, fallback availability, and data dependencies.

## Practical Scenarios

### Scenario 1: Checkout Returns Errors After Deploying a New Version

**Symptom:** Following a rollout, `checkout-service` HTTP 500 rate rises. Metrics show errors concentrated in a subset of pods running the new version.

**How to investigate:**

1. In Jaeger, select `checkout-service` and the checkout operation in the post-rollout window.
2. Filter traces containing error spans, then group by `service.version` or pod attributes if instrumented.
3. Open an error trace and locate the first span with Error status.
4. If the error sits on a `CLIENT` span calling `payment-service`, inspect the matching server span and read status, exception events, and attributes.
5. Compare with a successful trace from the old version or a healthy pod.
6. Use `trace_id`/`span_id` to look up application logs confirming configuration, serialization, timeout, or API compatibility errors.

**Required conclusion:** which version, operation, and step failed, supported by span/log evidence. If traces show payment succeeded while checkout still returned an error, investigate processing after the payment call instead of blaming the dependency.

### Scenario 2: API p99 Latency Rises Because One Dependency Branch Is Slow

**Symptom:** p99 latency of `GET /product` spikes sharply while the median stays nearly flat.

**How to investigate:**

1. Pick several traces in the p99 region and several normal traces of the same operation.
2. Compare the `catalog`, `pricing`, and `recommendation` branches on the timeline.
3. If `recommendation` is slow only on some traces, inspect child spans, caches, remote calls, and retries.
4. Check `service.version`, pod, and safe attributes to see whether the issue is confined to one instance.
5. Cross-check recommendation latency and error rate metrics over the same period.

**Required conclusion:** which branch lies on the critical path, whether the slowdown affects most requests or a small cohort, and evidence showing whether the cause resides in the application or dependency. If the recommendation branch is not on the critical path because it runs asynchronously after the response, it cannot explain request p99.

### Scenario 3: Message Published Successfully but Background Processing Completes Late

**Symptom:** Users submit requests successfully, yet background processing status updates slowly.

**How to investigate:**

1. Open the producer trace to verify publish timestamp and destination.
2. Locate the corresponding consumer trace using context propagation, span links, or a controlled message identifier.
3. Compare publish time, consumer start time, and processing completion time.
4. If the gap before consumer start is long, check queue depth, oldest message age, consumer count, and throughput.
5. If the consumer starts promptly but the processing span is long, open child spans to spot slow database queries, API calls, or locks.

**Required conclusion:** whether delay stems from wait time in the broker or processing time after the consumer receives the message. Traces only show instrumented steps; broker metrics remain necessary to accurately measure backlog and consumption capacity.

## Sampling and the Limits of Evidence

Sampling dictates which traces are retained. Head-based sampling decides early in the SDK; tail-based sampling decides after the Collector receives spans. Both affect what an investigator sees.

If a trace does not appear, you cannot conclude the request never happened. It may have been dropped by a sampler, failed to export, filtered out by the Collector, rejected by storage, or missed by querying the wrong time range. Under low-rate head sampling, rare error traces may not be kept. Tail sampling can prioritize errors or high latency, though the Collector must receive sufficient spans, maintain trace state, and route spans of the same trace to the right sampler instance.

When analyzing:

- Verify the sampling policy and retention rate for the involved services.
- Check Collector/exporter dropped spans, retries, queues, and storage errors.
- If using tail sampling, check trace wait timeouts, memory pressure, and `trace_id`-based routing.
- Do not extrapolate system-wide error rates from a sampled trace set without knowing whether the sampling mechanism introduces bias.
- For critical incidents, consider policies retaining error/slow traces and check storage costs before raising sampling rates.

A trace missing spans can make a caller/callee relationship look broken. Check sampling and context propagation before concluding a service was never called.

## Context Propagation and Trace Quality

To join spans across processes, applications must propagate trace context across service boundaries. Over HTTP, W3C Trace Context typically uses the `traceparent` header; `tracestate` can carry vendor-specific details. With message brokers, context must be injected into message metadata/headers on publish and extracted on consume.

Common pitfalls include:

- A service starts a new trace on every downstream request instead of continuing the active context.
- Middleware fails to inject/extract headers, or a proxy strips headers.
- A message worker fails to restore context from metadata.
- Auto-instrumentation and manual instrumentation create duplicate spans or assign the wrong parent.
- An unstable `service.name` causes one service to split into many services in the UI.

Span quality also depends on naming and attributes. Operation names should be stable; do not embed user IDs, order IDs, or dynamic values in span names, as this explodes cardinality and complicates grouping. Attributes should carry enough classification detail—such as HTTP method, route template, status code, database system, messaging destination, service version, and workload identity. Avoid recording secrets or sensitive payloads.

## Investigating on Kubernetes

Traces connect request-level behavior to running workloads. When properly instrumented, resource attributes can identify service, namespace, pod, container, node, deployment, and application version.

When a subset of requests fail or slow down:

1. Compare traces across `service.version`, namespace, and pod to determine if the issue concentrates in one rollout or instance.
2. Correlate span timestamps with pod restarts, rollouts, autoscaling events, and configuration changes.
3. If a client span has no matching server span, check Kubernetes Service/EndpointSlice, DNS, NetworkPolicy, sidecar/proxy, and the OTLP receiver.
4. If multiple spans to the same dependency are slow, check resource pressure, connection pools, quotas, and metrics for that workload.
5. Verify collector agents/gateways are receiving and forwarding reliably; inspect exporter logs, queues, and dropped spans.

Do not attach every high-cardinality Kubernetes label to every span. Select attributes useful for investigations, ensure they are standardized, and keep data size under control.

## Short Runbook for Three Incident Types

| Incident Type | Where to Start | Evidence to Collect | Next Verification Steps |
|---|---|---|---|
| Error rate spike | Error metric → error traces of the affected operation | First error span, exception/status, trace ID, service version | Logs for that span, dependency health, rollout/config changes |
| p95/p99 spike | Latency histogram → slow traces | Critical path, long spans, retries, wait gaps, pod/version | Dependency, database, queue, and network metrics; profiling if needed |
| Anomalous service relationships | Service graph or representative trace | `service.name`, span kind, parent/links, caller/callee | Context propagation, instrumentation, sampling, and actual traffic |

During an incident, record the trace ID, UTC timestamp, service/operation, version, and working hypothesis. When handing off an incident to the team owning a dependency, provide a representative trace and specific span rather than just a timeline screenshot. That lets the receiving team locate the exact request and inspect matching logs.

## Common Mistakes When Reading Traces

- **Treating a long parent span as the cause:** a parent span can include child span times. Expand branches and determine the critical path.
- **Summing durations of parallel spans:** durations can overlap; read the timeline in wall-clock time.
- **Treating every Error span as a separate cause:** upstream errors may merely re-propagate a downstream error.
- **Treating a missing trace as a non-existent request:** sampling or ingestion failures can drop data.
- **Assuming the graph is a complete map:** the graph reflects only telemetry collected during the observed window.
- **Ignoring context propagation:** lost trace context severs relationships between services.
- **Relying on very tight timestamps:** clock skew between nodes can invert observed ordering.
- **Using traces instead of every other tool:** logs, metrics, profiling, and broker/database telemetry remain necessary to confirm root causes.
- **Recording too many attributes:** sensitive data and high cardinality increase security risk, cost, and query difficulty.

## Checklist Before Concluding Root Cause

- [ ] Selected the correct environment, service, operation, and time window.
- [ ] Inspected both error/slow traces and normal traces for comparison.
- [ ] Identified the root span, first error span, or critical path.
- [ ] Checked span kind, parent-child links, span links, and context propagation.
- [ ] Reviewed status, attributes, events, and relevant resource attributes.
- [ ] Accounted for sampling impact and possible missing spans.
- [ ] Cross-referenced traces with logs, metrics, or dependency telemetry.
- [ ] Checked version, pod, and deployment changes if running on Kubernetes.
- [ ] Conclusion is backed by evidence from multiple traces or independent signals, not a single isolated trace.

## Key Takeaways

Traces are the right tool when investigating a request across multiple components. For errors, find the first span that originated the error and distinguish root errors from propagated ones. For latency, read the timeline and critical path without summing overlapping span durations. For service relationships, combine traces, span kinds, context propagation, and the dependency graph, keeping in mind that sampling and instrumentation govern what parts of the system are visible.

Jaeger turns collected spans into inspectable evidence. Reliable operational conclusions combine traces with logs, metrics, workload state, and verification across multiple requests.

## References

- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): searching and viewing traces in Jaeger.
- [Jaeger v2 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): collector, query, storage components, and deployment models.
- [Jaeger v2 – Sampling](https://www.jaegertracing.io/docs/2.23/architecture/sampling/): head sampling, remote sampling, and tail sampling.
- [OpenTelemetry – Traces](https://opentelemetry.io/docs/concepts/signals/traces/): trace, span, and context propagation concepts.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): attribute conventions for HTTP, databases, messaging, exceptions, and resources.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): standard for propagating trace context across service boundaries.
- [OpenTelemetry Collector – Architecture](https://opentelemetry.io/docs/collector/architecture/): receiver, processor, and exporter pipelines.
