# Impact of Time Windows, Sampling, and Incomplete Tracing Instrumentation

When viewing relationships between services in Jaeger, a trace missing spans or a service failing to appear does not necessarily mean the request did not pass through that service. Results also depend on the search time range, sampling policy, instrumentation coverage in each application, and trace context propagation across service boundaries. Ignoring these factors can lead operators to misread service dependencies, wrongly conclude a service was not called, or miss the actual root cause of an incident.

Jaeger v2 ingests traces via OpenTelemetry/OTLP, processes data in the Collector pipeline, and stores it for Jaeger Query to search. Jaeger can only construct relationships from spans that were created, transmitted to the Collector, passed through processors, and stored successfully. This article explains how time windows alter the queried trace set, how sampling introduces bias, and how incomplete instrumentation leaves span trees or dependency maps incomplete.

## 1. Three Limitations to Consider Before Reading Service Relationships

When a trace or dependency does not appear, check three independent layers:

1. **Time window:** does the query cover when the trace started and related spans? Long traces or asynchronous requests can cross lookback boundaries.
2. **Sampling:** was the trace dropped at the SDK or Collector? Traces stored in storage may only be a sample or a policy-prioritized sample.
3. **Instrumentation and propagation:** do services create spans for the operations being observed and propagate context properly? An uninstrumented service or one failing to extract context may start a separate trace, breaking parent-child relationships.

General data flow:

```mermaid
flowchart LR
    A["Request across services"] --> B["Instrumentation creates spans"]
    B --> C["Propagation carries trace context"]
    C --> D["SDK sampling / export"]
    D --> E["OTLP receiver"]
    E --> F["Collector processors"]
    F --> G["Storage"]
    G --> H["Jaeger Query"]
    H --> I["Trace detail / service dependencies"]
```

Each layer can cause missing data in different ways. Time windows affect querying stored traces; sampling can prevent traces from reaching storage in the first place; instrumentation and propagation determine which spans are created and whether they link into the same trace. Therefore, distinguish between "not queried", "not collected", and "not created or properly linked in context".

## 2. How Does the Search Time Window Affect Results?

Jaeger UI lets you choose a lookback interval or start/end times to search for traces. This range defines the dataset Query asks storage to return. If the timeframe is too narrow, a request may not appear even though the trace is stored.

For example, a request starts at 10:00:00 and finishes at 10:00:45. If an operator searches only within a very short window starting at 10:00:30, results may exclude the trace depending on how storage evaluates trace timestamps and how Query applies conditions. For long-running traces, widen the lookback to cover the start time and the entire relevant activity span.

Distinguish between:

- **Trace start time:** usually tied to the root span or earliest stored span.
- **Child span timestamp:** may occur much later than when the trace started.
- **Trace end time:** depends on the last span and what data was actually received.
- **Collector arrival time:** may lag behind span end time due to batching, retries, or network.
- **Storage write/index time:** may lag behind when the Collector received the data.

Jaeger's search window is not a filter on telemetry arrival time at the Collector. If a span arrives late, it still carries its older business timestamp; the trace may only appear after storage finishes writing or indexing. When investigating newly sent data, allow time for pipeline and storage updates.

## 3. Long Traces, Asynchronous Requests, and Lookback Boundaries

A trace can last longer than a typical HTTP request processing time. For example, a service creates a job, a message is pushed to a queue, and a consumer processes it several minutes later. If context is propagated via message metadata, producer and consumer spans may belong to the same trace or be connected via span links by design. When searching with only a short window, the beginning or end of the journey may fall outside the range.

For example:

```text
10:00:00  Order API creates order, producer span
10:00:02  Message enqueued
10:04:30  Consumer receives message
10:04:35  Worker calls inventory and completes
```

If searching only a 1-minute lookback at 10:04:35, the operator might see the consumer span without finding the producer span, depending on how the backend queries and how spans are linked. Widen the time range enough to cover the whole journey and query directly by Trace ID when known.

Do not set an overly wide lookback upfront in storage with high trace volume. Broad queries can consume significant resources, return too many results, and make isolating a specific request harder. The practical approach is starting with a timeframe around the alert, then expanding gradually when long traces or async tasks may cross window boundaries.

If the system has unsynchronized clocks, span timestamps may drift apart. Clock skew makes observed event ordering inaccurate and can push a span outside the expected time range. Synchronize clocks on nodes and container hosts, and check span timestamps when ordering looks unusual.

## 4. How to Choose a Time Window During Investigation

Choose the window based on the question, not a fixed value:

| Goal | Starting Window | Notes |
|---|---|---|
| Investigating a recent alert | Interval around the alert timestamp | Leave room for traces that started before the alert |
| Typical HTTP requests | Lookback covering traffic duration and max expected latency | Expand if requests involve retries or slow downstream |
| Background jobs / message queues | Cover both job creation and consumer processing | May require several minutes or longer |
| Comparing before/after rollout | Two corresponding intervals, equal length and equal filters | Verify traffic mix and versions |
| Checking late-arriving traces | Expand search range and wait for pipeline/index update | Compare span timestamps with arrival times |

When comparing two time periods, use the same service, operation, tag filters, and duration filters. If the pre-rollout window is 15 minutes while the post-rollout window is 4 hours, trace distribution may differ due to traffic, peak hours, and request mix changes.

A trace may start before the window and end inside the window. Do not assume every storage backend or Query version handles this boundary intersection identically. When in doubt, expand lookback and check directly by Trace ID. Record timestamps, timezone, and search filters so others can reproduce the query.

## 5. Sampling Changes the Observed Trace Set

Sampling is the decision to retain only a subset of telemetry. It helps control storage costs, bandwidth, and compute resources, yet makes the trace set in Jaeger not necessarily fully representative of all requests.

### Head Sampling at the SDK

A head sampler decides when a trace begins or when the first span is created. If a trace is dropped, spans of that trace are typically not exported per the sampler policy. Jaeger v2 cannot recover traces dropped before OTLP transmission.

For example, the SDK retains 10% of traces by ratio. A failing request might fall into the dropped 90% and not appear in Jaeger. If the sampler is Trace ID-based, the selection is usually consistent by Trace ID, yet still does not guarantee error traces are always kept.

### Tail Sampling at the Collector

A tail sampler waits to receive spans before deciding based on status, latency, or attributes. This can prioritize error or slow traces, yet requires the Collector to receive enough spans of the same trace and hold them in memory during the wait window.

If spans of the same trace are routed to different tail samplers, each sampler only sees partial data. If spans arrive after a decision has been made, results also depend on wait timeouts and the processor version's decision cache.

### Sampling Introduces Bias

If policies prioritize errors and slow requests, traces in Jaeger will exhibit higher error rates or durations than actual traffic. If head sampling drops a random subset of traces, the remainder may be closer to a random sample, though traffic mix and configuration still need consideration. Do not use found trace counts to compute error rates or request rates without knowing the sampling policy and corresponding denominator.

## 6. Checking Sampling Before Concluding a Dependency Does Not Exist

When a service does not appear in traces, verify:

- Does the source SDK use head sampling and at what rate?
- Does the downstream SDK inherit the sampling decision from parent context?
- Does the Collector have tail sampling or filter processors dropping traces/spans?
- Do Collector gateways route all spans with the same Trace ID to a single tail sampler?
- Are wait timeouts, trace counts, or memory limits causing early decisions or rejecting data?
- Are traces exported successfully via OTLP and stored in storage?

In parent-based sampling, downstream services typically inherit the decision from parent context per sampler configuration. If a service starts its own root trace because it fails to extract context, it may apply a different sampling decision and appear as an independent trace. This both distorts trace structure and alters observed trace counts.

If service relationships need evaluation, have a test flow with controlled sampling, or use a sufficiently high sampling rate for the test request group. Do not disable sampling across all of production just to test one hypothesis; choose a controlled scope and timeframe.

## 7. Incomplete Instrumentation Breaks Span Trees

Instrumentation determines which operations create spans. If only service A has an agent while service B has no instrumentation, traces may show A's client span without a corresponding server span from B. That does not prove B was not called; it only shows no server span was created and stored.

Common scenarios:

- Only HTTP server is instrumented while HTTP client is not.
- Downstream service has not enabled the OpenTelemetry SDK or Java Agent.
- A library or framework is unsupported by the current agent version.
- Instrumentation was disabled via module disable flags.
- Custom-built clients or thread pools fail to propagate context.
- Message producers/consumers fail to inject/extract context into metadata.
- Code running in background tasks fails to capture context.
- Filter or sanitizer processors drop spans/attributes needed for analysis.

To read traces accurately, distinguish client and server spans. Client spans typically represent calling a dependency; server spans represent handling requests at the dependency. If a client span exists without a server span, check downstream instrumentation, propagation, and sampling. If a server span exists without a client span, the downstream service may have received context from a gateway or another source, or client instrumentation is not enabled.

## 8. Broken Propagation Splits One Request into Multiple Traces

Creating spans via instrumentation is not enough; trace context must be propagated via HTTP headers, gRPC metadata, or message carriers. OpenTelemetry commonly uses W3C Trace Context with `traceparent` and `tracestate`. Legacy systems may use B3 or `uber-trace-id`. If upstream injects one format while downstream only extracts another format, downstream may start a new trace.

Correct flow:

```mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    A->>A: Create span A
    A->>B: Request + traceparent
    B->>B: Extract context
    B->>B: Create span B with parent A
    B-->>A: Response
```

Broken flow:

```mermaid
sequenceDiagram
    participant A as Service A
    participant B as Service B
    A->>A: Create trace X
    A->>B: Request but header lost/unrecognized
    B->>B: Create root span of trace Y
    Note over A,B: Jaeger displays two independent traces
```

When seeing two traces around the same time without a parent-child relationship, inspect headers at proxy and service boundaries. Do not inspect application logs at only one end; ingress, service mesh, API gateway, or message broker may strip metadata.

If the system is migrating from legacy Jaeger clients to OpenTelemetry, configure compatible propagators during the transition period. W3C Trace Context, B3, and `uber-trace-id` have different structures; renaming headers does not perform a valid conversion. Verify the Trace ID is preserved and new Span IDs are used for each span.

## 9. Service Relationships and Limitations of Dependency Maps

A service relationship map is constructed from observed data, such as client/server spans, service names, and call relationships. If instrumentation is missing or propagation breaks, an edge may not be depicted even though requests actually traverse the dependency.

Some limitations to keep in mind:

- Missing or inconsistent service names can split one service into multiple nodes.
- Missing client spans can remove evidence of outbound calls.
- Missing server spans can prevent downstream nodes from appearing or connecting properly.
- Sampling can drop traces containing rare edges.
- Short time windows may not contain traces showing an infrequently called dependency.
- Filters or processors may strip attributes needed to classify services.
- Asynchronous tasks may use span links instead of direct parent-child relationships.

A dependency map represents relationships recorded in the viewed dataset, not a complete architecture diagram or proof that no other edges exist. Cross-reference with service catalogs, routing configs, gateway logs, and network metrics when needing to verify an unshown dependency.

To keep maps readable, standardize `service.name` to a stable logical name. Use `service.namespace`, `service.version`, and environment to add context rather than creating new service names per pod or release. Do not use pod names as service names because that creates multiple nodes representing the same service.

## 10. Workflow for Investigating a Missing Dependency

Suppose `checkout` traces have a client span calling `inventory`, yet no `inventory` server span is visible or the `inventory` node does not appear in the dependency graph. Check in order:

1. **Confirm the request was actually sent:** open the client span and inspect peer/service attributes, endpoint, status, and duration.
2. **Check the time window:** widen lookback to cover long traces, retries, and downstream processing time.
3. **Check the Trace ID:** confirm whether the client span and inventory-side traces share a Trace ID or were split into different traces.
4. **Check propagation:** inspect `traceparent`, B3, or the active format at proxies and services.
5. **Check instrumentation:** confirm inventory has server instrumentation and a compatible library version.
6. **Check sampling:** determine whether traces or spans were dropped at the SDK, tail sampler, or filter processor.
7. **Check the OTLP pipeline:** confirm receivers, processors, and exporters report no errors or dropped spans.
8. **Query directly:** if the Trace ID is known, search by ID and check whether spans are saved in storage.
9. **Cross-reference logs/metrics:** inspect access logs, request counts, and metrics of inventory at the same timestamp.

If the client span exists yet there are no server traces at inventory, the request may have failed before reaching the application, downstream may be uninstrumented, or context was lost. If server traces appear with a different Trace ID, propagation is the prime suspect. If Trace IDs match yet spans are missing from results, check sampling, filters, timing, and storage.

## 11. Example: Why Does a Dependency Graph Change After a Rollout?

Before rollout, `checkout` called `payment` and `inventory`; both services had working OpenTelemetry instrumentation and propagation. After rollout, the development team upgraded checkout's Java Agent and changed propagator configuration. Client spans are still created, yet some requests to inventory no longer send the `traceparent` header format that inventory's version expects.

Observed results may be:

| Indicator | Before Rollout | After Rollout |
|---|---|---|
| Client span calling inventory | Present | Present |
| Inventory server span with same Trace ID | Present | Missing on some requests |
| Trace ID at inventory | Matches checkout | May start a separate trace |
| Dependency graph | `checkout → inventory` | Edge may drop or not appear in queried set |
| Actual requests | Still sent | May still succeed |

Looking solely at the dependency graph, an operator might conclude checkout no longer calls inventory. Opening client spans and checking inventory logs will show requests still arrive. Comparing propagation headers and Trace IDs will uncover incompatible context extraction.

Another possibility is a post-rollout sampling policy retaining only error or slow traces. If requests calling inventory are normally fast and successful, traces showing this edge may not be retained. In that case, the dependency graph changed because of the sample set rather than application topology.

This example shows why trace details, sampling configs, logs, and metrics must be combined before altering the service catalog or concluding architecture has changed.

## 12. Common Symptoms and Inspection Directions

| Symptom | Possible Cause | Inspection Direction |
|---|---|---|
| No traces in expected time range | Lookback too narrow, wrong timezone, or index not updated | Expand time, check timestamps and storage lag |
| Trace has root span but lacks downstream branch | Missing instrumentation or propagation, sampling, or filtering | Check client/server spans, Trace ID, and processors |
| A service appears as a separate trace | Context not extracted or incompatible header format | Check W3C/B3/Jaeger propagators at each hop |
| Dependency graph misses low-traffic edges | Sampling or query window too short | Expand time and inspect sampling policy |
| Error trace count rises after policy change | Tail sampling prioritizes error traces | Cross-check error rate from independent metrics |
| Traces only have spans from some pods | Inconsistent agent/SDK or incomplete rollout | Compare images, agent versions, and Resource attributes |
| Later-arriving spans do not attach to original trace | Tail sampler already decided or decision cache insufficient | Check `decision_wait`, cache, and Trace ID routing |
| Trace has spans but lacks service name | Resource attribute not set or overwritten by processor | Check `service.name` in Resource and pipeline |

Do not tweak sampling or widen search windows blindly. Each change should tie to a specific hypothesis and confirmation check. For instance, if suspecting lookback is too short, expand time on the same service/operation; if suspecting sampling, check configuration and dropped-span metrics; if suspecting propagation, compare Trace IDs on both sides of the boundary.

## 13. Workflow to Verify Trace Completeness

A test request with a known Trace ID can verify the entire path:

1. Send a request through a flow with at least two or three instrumented services.
2. Record the Trace ID at the source or retrieve it from responses/correlated logs.
3. Confirm each service creates spans with the same Trace ID and reasonable parent relationships.
4. Confirm SDK exports OTLP to the receiving Collector.
5. Inspect Collector processors, sampling, queues, and exporters.
6. Open the trace in Jaeger UI by Trace ID and verify expected spans.
7. Compare with logs and metrics of each service to detect operations without spans.
8. Repeat with successful requests, failing requests, and asynchronous flows if applicable.

During this test, a controlled sampling rate can be used to increase the chance test traces are retained. Do not let test configs alter production-wide sampling. If using tail sampling, ensure all spans of a trace route to the same sampler and the wait window covers late-arriving spans.

A complete trace does not mean every function in the application needs its own span. The goal is instrumenting boundaries and operations with diagnostic value: receiving requests, calling dependencies, querying data, publishing/consuming messages, and key business steps. Missing a span on an internal function does not necessarily break the dependency graph; missing spans at service boundaries usually has a much more direct impact.

## 14. Checklist Before Concluding a Service Was Not Called

- Search time range covers when the trace started and downstream activity.
- Long requests, retries, queues, and asynchronous tasks have been considered.
- Timezone and host clocks have been checked.
- Head sampling and tail sampling are clearly understood.
- Traces were not dropped by filters or memory pressure.
- Is there a client span representing the dependency call?
- Does the target service have server instrumentation and a compatible version?
- Do propagators on both sides support the same context format?
- Is the Trace ID preserved across proxies, gateways, and message carriers?
- Is `service.name` set stably rather than split by pod or release?
- Do OTLP receiver, Collector pipeline, exporter, and storage report no drops/errors?
- Is the dependency graph treated as observed relationships rather than a complete architectural catalog?
- Conclusions are cross-checked against logs, metrics, or the service catalog.

The time window determines the set of traces Jaeger Query can return; sampling determines which traces are sent and kept; instrumentation and propagation determine which spans are created and whether they connect properly into a trace. When a dependency is absent, check these three factors in order, then verify the OTLP pipeline and storage. That approach helps distinguish a service that truly was not called from data simply missing in observed telemetry, preventing wrong conclusions about relationships between services.
