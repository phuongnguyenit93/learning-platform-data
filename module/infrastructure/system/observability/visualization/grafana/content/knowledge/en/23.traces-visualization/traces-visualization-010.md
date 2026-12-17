# Recognizing Limitations from Sampling, Missing Spans, and Incomplete Data

## 1. Why Might a Displayed Trace Be Incomplete?

In the **Trace Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, Grafana is used to inspect traces from **Tempo** or compatible sources alongside metrics from Prometheus and logs from Loki. Traces help operators follow a request across multiple services, yet displayed data may represent only **part of the actual journey**.

A trace may show only the root span while missing child spans; have children while missing the parent; lack spans for an intermediate service; or appear to finish before the request completed. These symptoms do not automatically prove a service was never called or no error occurred. They can stem from **sampling**, broken context propagation, instrumentation failing to emit spans, exporters/collectors dropping data, ingest limits, retention, querying too early, or filters in Grafana.

Three questions must be distinguished:

1. **Was the trace recorded?** Is there a trace ID and at least one span sent/stored?
2. **Is the trace complete?** Are required spans present with valid parent-child links and sensible timing?
3. **Is the trace representative of all requests?** Do sampling policies and ingest capacity make this trace only a sample of traffic?

A trace opened by ID proves only that the system retained part of that trace's data. It does not prove every span arrived, nor does it prove absent requests never occurred.

**After this lesson, learners can:**

- Distinguish trace, span, root span, child span, span link, event, and trace context.
- Recognize sampled traces, missing spans, late-arriving traces, and truncated traces.
- Explain head-based sampling, parent-based sampling, and tail-based sampling; know how sampling placement affects data.
- Verify trace context propagation across HTTP, gRPC, messaging, and process boundaries.
- Use Grafana Tempo/Explore to locate traces, read waterfalls, inspect attributes/events/status, and cross-check telemetry sources.
- Isolate root causes across SDKs, exporters, OpenTelemetry Collectors, transport, Tempo ingest, queries, and retention.
- Avoid drawing wrong conclusions from a single trace; document observation limits and evidence confidence.
- Design labs reproducing missing spans/sampling and build an investigation checklist.

> **Principle:** A trace is observable data after instrumentation, sampling, and transport. Grafana displays only what the backend returns; a span absent from the screen is not enough to conclude the corresponding operation never occurred.

## 2. Trace and Span Model: What Can Go Missing?

### 2.1. A Trace Is a Journey, a Span Is a Unit of Work

A **trace** groups spans belonging to the same distributed operation, typically identified by **`trace_id`**. Each **span** describes an operation with start/end timestamps and carries a **`span_id`**. A span can contain:

- **`trace_id`**: trace identifier.
- **`span_id`**: span identifier within the trace.
- **`parent_span_id`**: parent span; root spans have no parent.
- **`name`**: operation name, e.g., `GET /checkout` or `SELECT orders`.
- **`start_time`**, **`end_time`**, and duration.
- **`kind`**: INTERNAL, SERVER, CLIENT, PRODUCER, CONSUMER per OpenTelemetry.
- **`attributes`**: service, route, status code, database system, peer, or instrumented properties.
- **`events`**: timestamped occurrences in the span's lifecycle, e.g., exception events.
- **`status`**: span status, which may be unset/OK/ERROR per semantic conventions.
- **`links`**: links to other span contexts without necessarily being parent-child.

The **root span** usually represents the top-level request/operation at the entry point. Child spans represent internal work or downstream calls. A trace can have multiple parallel branches, not always a straight chain.

### 2.2. Complete Trace Example

~~~text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
└── API GET /checkout                  SERVER  240 ms
    ├── auth.validate                  INTERNAL  12 ms
    ├── inventory.reserve              CLIENT    80 ms
    │   └── inventory POST /reserve    SERVER    65 ms
    └── orders.insert                  CLIENT    90 ms
        └── PostgreSQL INSERT orders   INTERNAL  72 ms
~~~

In this example, the API span is the root. The `inventory.reserve` span on checkout is a client call; the inventory service receives the request and creates a child server span if context propagates cleanly. The database operation can be a child of the orders service. The waterfall reveals durations and nesting.

### 2.3. A Trace Is Not a Unique Request Record

One request can produce multiple spans: server, client, database, cache, messaging, retries. One span can also hold multiple events. Therefore:

- **Span count does not equal request count.**
- One trace having many spans does not mean multiple requests occurred.
- A missing span does not necessarily mean a lost request.
- A trace ID might lack a root span in current data.
- An operation may link via span links instead of parent-child, such as a batch consumer handling multiple message contexts.

Do not take row counts in trace search as total service requests.

### 2.4. Parent-Child, Span Links, and Context Are Not Identical

Parent-child relationships describe nested structure inside one trace. **Span links** connect a span with another context, commonly useful for batch/asynchronous processing or when one operation relates to multiple traces. Links do not turn linked spans into child spans and do not necessarily render as branches in the tree.

`trace_id` and `span_id` belong to trace context. **Baggage** is a separate mechanism carrying key-value context; it does not replace parent span IDs and does not automatically create trace relationships. Never put sensitive data into baggage or span attributes because they can propagate and be stored across many systems.

## 3. Forms of Incomplete Traces and How to Name Them Accurately

| Observed Symptom | Description | Do Not Jump to Conclusion |
| --- | --- | --- |
| Only root span present | Trace shows only the entry span | Downstream was never called |
| Missing a child span | Parent exists yet child operation does not appear | Child service never ran |
| Child exists yet parent missing | Span exists, parent context absent from returned data | Span is the true root |
| Trace split into multiple trace IDs | Context was regenerated or propagation broke | Two parts are definitely two separate requests |
| Trace covers only partial time | Spans arrived late, were dropped, or trace ended before flush | Request finished early |
| Trace not found | Sampling, ingest, retention, query scope, or wrong ID | Request never existed |
| Waterfall has gaps | Span not created, not stored, or operation waited uninstrumented | Service was idle |
| Negative/illogical span duration | Clock skew, bad timestamps, or broken instrumentation | Backend processed negative time |
| Trace has ERROR yet lacks exception event | Status set yet event not recorded or filtered | No exception happened |
| Span present yet missing attributes | Instrumentation/collector filtering or different semantic conventions | Attribute was empty in app |

### 3.1. Missing Span Is an Observation, Not a Cause

Describe specifically: "Trace X has a server span in checkout yet no client span to inventory" rather than concluding "inventory was never called." Then inspect logs, metrics, access logs, service mesh, network telemetry, and code instrumentation to find the cause.

### 3.2. Traces Can Arrive Out of Order

Spans are exported in batches and sent over networks; a child span can reach Tempo before its parent, or parts of a trace can arrive at different times. The backend may display a temporarily incomplete trace, especially while requests are still running or exporters haven't flushed. Querying immediately after request completion can yield different results than querying after a brief wait.

**Trace completeness is a point-in-time observation state.** When complete evidence is needed, re-run queries after the pipeline has had time to flush/ingest and cross-check span end timestamps.

## 4. Sampling: Why Do Some Requests Have No Trace?

### 4.1. Sampling Is a Choice to Retain a Subset of Telemetry

In systems handling millions of requests, storing every span can consume massive storage, bandwidth, and compute. Sampling selects a fraction of traces to ship/store. With a 10% sampling rate, only an expected fraction of requests are kept per policy; exact counts are not guaranteed to be 10% in small windows.

Sampling is an **intentional dataset limitation**, not automatically an error. Dashboards must inform readers when trace searches reflect sampled data.

### 4.2. Head-Based Sampling

**Head-based sampling** decides whether to keep or drop a trace at the start of the journey, typically in the SDK or at the first receiving hop. The decision happens before final duration, status, or downstream errors are known.

Advantages:

- Early decision, easy to implement in SDKs or gateways.
- Bounds telemetry upfront, reducing shipping/ingest costs.
- When parent-based propagation is configured properly, services follow the same decision.

Limitations:

- Dropped requests lack complete traces across all services.
- Cannot know ahead of time whether a request will end in ERROR or high latency; rare critical requests may be dropped.
- If services make sampling decisions independently, traces can fragment or lose spans.

**Parent-based samplers** usually preserve consistency by honoring the parent context's sampling decision; root samplers make the initial decision. Misconfiguration or dropped context prevents downstream from knowing the upstream decision.

### 4.3. Tail-Based Sampling

**Tail-based sampling** defers the decision until enough spans arrive or a wait period elapses to inspect trace characteristics. OpenTelemetry Collector can use the `tail_sampling` processor to retain traces based on status, latency, attributes, or policies.

Advantages:

- Can prioritize traces with ERROR, long duration, or attributes needing investigation.
- Can keep a small fraction of successful traces and a higher share of failing traces.
- Decisions rely on end-of-trace information, helpful when errors occur only downstream.

Limitations:

- Collector must buffer traces in memory while waiting for spans to arrive.
- Spans sharing a trace ID must route to the same tail-sampling decision point/collector instance or use trace-aware routing.
- Late spans arriving after the decision window may not be retained under the same policy.
- Requires sizing memory, decision wait, buffered trace count, throughput, and overload behavior.

Tail sampling does not automatically mean "Tempo stored everything and picked afterward." In common architectures, tail sampling happens in the **OpenTelemetry Collector before data is sent to Tempo**. Verify your actual pipeline to see whether sampling occurs in SDKs, Collectors, gateways, or multiple layers.

### 4.4. Comparing Head and Tail Sampling

| Criterion | Head-Based | Tail-Based |
| --- | --- | --- |
| Decision timing | When the trace starts | After waiting/collecting spans |
| Knows final status/duration? | No | Can know |
| Resources | Early decision, easy to cap ingest | Buffers and holds trace state in Collector |
| Selecting error traces | Cannot base on errors occurring later | Can prioritize by status/latency/attributes |
| Risk of missing spans | Inconsistent sampling decisions or broken propagation | Late spans, bad routing, buffer/timeout/overload |
| Use cases | Cost control, uniform sampling | Keeping error/slow traces per policy |

Multiple sampling layers can be combined. When doing so, understand **how much each layer drops**: a trace kept by the SDK can still be dropped by the Collector, and a trace passing the Collector can still be dropped by a policy at another tier.

### 4.5. Sampling Probability and Sample Bias

Probabilistic sampling does not guarantee all request types are represented evenly when traffic varies in shape, spans multiple services, or passes sequential sampling tiers. Looking only at retained traces can show error rates or latencies higher or lower than reality due to error/slow-biased policies.

Do not use sampled trace counts to compute request counts or error rates instead of metrics with proper semantics and coverage. With error-prioritizing tail sampling, stored traces are **intentionally biased toward errors**; that is the policy goal, not natural traffic distribution.

## 5. Context Propagation: Traces Breaking at Service Boundaries

### 5.1. Trace Context Must Propagate Across Calls

A service can attach a child span to an existing trace only if it receives the parent context and the SDK/instrumentation activates that context when creating spans. Over HTTP, the standard is **W3C Trace Context**, comprising `traceparent` and `tracestate` headers. OpenTelemetry propagators extract context from incoming requests, set it as active context, and inject context into outgoing requests.

If a service receives a request without extracting context, it can start a **new trace with a new root span**. Dashboards then show two separate trace IDs even though functionally one request traversed multiple services.

### 5.2. Boundaries Where Context Is Commonly Lost

- **HTTP/gRPC:** middleware missing propagators, headers stripped by proxies/gateways, clients crafting custom requests without injecting context.
- **Message brokers:** producers failing to inject context into message headers or consumers failing to extract it; messages processed much later.
- **Async/background jobs:** work pushed to queues without storing context in job metadata or restoring it when workers execute.
- **Batch processing:** one batch may hold messages from many traces; span links may fit better than choosing one single parent.
- **Thread/task boundaries:** context not propagated across executors, goroutines/tasks, or callbacks managed by frameworks/custom code.
- **Cross-language services:** differing SDKs/propagators or inconsistent custom header mappings.
- **Trust boundaries:** systems intentionally stripping context from untrusted callers or starting a fresh root context by policy.

### 5.3. W3C `traceparent` and Baggage

The `traceparent` header carries trace ID, parent span ID, and flags needed for downstream to continue the trace context. `tracestate` can carry vendor-specific state. Baggage is separate key-value data; it does not replace `traceparent` and is not proof of a parent-child relationship.

Illustrative W3C header example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
~~~

Do not paste trace IDs or baggage containing sensitive data into public tickets. Trace IDs are telemetry identifiers, not authentication secrets, yet they can allow authorized users to look up operational data.

### 5.4. How to Verify Propagation

1. Pick a request with a known request ID or trace ID at the entry service.
2. Open the entry service's SERVER span and note trace ID, span ID, start/end times.
3. Locate the client span created by the entry service for downstream.
4. Check whether the outgoing request injected `traceparent`, and whether downstream received/extracted the header.
5. Compare trace ID on the client span with the downstream server span; parent span ID should point to the client span per instrumentation convention.
6. If trace IDs differ, check propagators, middleware, proxies, queue headers, custom context extraction, and root span creation.
7. If context matches yet the span is absent in Tempo, inspect exporters/collectors/ingest instead of altering propagation.

**Note:** client span and server span can be separate spans for the same RPC; they do not necessarily share the same span ID. Trace ID and parent-child relationship are what must align.

## 6. Telemetry Pipeline: Where Can Spans Disappear?

A typical OpenTelemetry pipeline:

~~~mermaid
flowchart LR
  A[Application instrumentation / SDK] --> B[Span processor + OTLP exporter]
  B --> C[OpenTelemetry Collector receiver]
  C --> D[Collector processors / sampling / filtering]
  D --> E[Collector exporter]
  E --> F[Tempo distributor / ingest]
  F --> G[Tempo storage / blocks]
  G --> H[Grafana Explore / TraceQL / trace by ID]
~~~

### 6.1. At the Application and SDK

Check:

- Does instrumentation create spans for the operation being observed?
- Are spans ended/flushed properly? Unended spans or abrupt process exits may fail to export.
- What SDK sampler is active, at what ratio, and how do root/parent decisions behave?
- Is the `BatchSpanProcessor` queue full, or are exporter timeouts/errors occurring?
- Is auto-instrumentation disabled for specific routes/clients/database operations?
- Are attributes/statuses set per semantic conventions and SDK version?

If a span is never created in the application, Tempo cannot reconstruct that span from remaining trace data.

### 6.2. At the Exporter and OpenTelemetry Collector

Check OTLP receiver, traces pipeline, processors, and exporters:

- Is the receiver accepting spans?
- Are `filter`/drop, `transform`, or `tail_sampling` processors discarding traces/spans?
- Are memory limiters, batch queues, retry queues, or exporters reporting errors/drops?
- Are payload limits, queue capacities, timeouts, or backpressure triggered?
- Did the Collector restart/OOM or lose buffered data during shutdown?
- Are spans of the same trace routed consistently when tail sampling is distributed?

Use Collector internal telemetry/logs to monitor accepted/refused spans, exporter send failures, queue size/capacity, dropped items, and processor-specific metrics for your version. Metric names vary by Collector distribution/version; inspect exposed metrics directly instead of guessing names.

### 6.3. At Tempo

Check:

- Are distributors/ingesters receiving trace payloads?
- Are Tenant IDs or authentication contexts right?
- Are ingest limits, rate limits, request sizes, tenant limits, or backpressure rejecting writes?
- Do ingesters, distributors, or storage backends show errors/queue backlogs?
- Has the trace been flushed/compacted to storage?
- Has retention or block deletion made older traces inaccessible?

A valid trace ID does not guarantee the trace is still within retention or belongs to the tenant being queried by Grafana. In multi-tenant deployments, check data source/tenant headers and user permissions.

### 6.4. At Grafana and Querying

A trace may be stored yet absent from search results because:

- Time range does not cover the trace's start time.
- Service/attribute selector has wrong name or wrong type.
- Query searches a different tenant/data source.
- TraceQL filter excludes the target span or trace.
- Recent data has not flushed/compacted into blocks, or query path searches only part of the configured scope.
- Trace search hits result limits; the trace sits outside the first page of results.
- User has permission to open the data source yet lacks access to the required tenant/trace.

If you know the trace ID, try **direct lookup by trace ID** first. If direct lookup also fails, check ingest, tenant, retention, and ID; if lookup succeeds while search misses, check queries/filters/time range and the Tempo version's search behavior.

## 7. Sampling Configuration and Reading Policies

### 7.1. Head Samplers in SDKs

SDKs can configure root samplers such as always-on, always-off, trace ID ratio-based, or parent-based. Exact config depends on language/SDK. In distributed systems, parent-based samplers usually keep downstream aligned with parent context decisions instead of sampling independently.

Document:

- Sampler type and sampling ratio.
- Which service/entry point makes the root decision.
- Whether downstream honors the parent sampled flag.
- Whether gateways/Collectors run extra samplers or filters.
- Whether rules vary by environment or tenant.

If service A samples 100% while service B uses an independent 10% sampler, traces may contain A spans yet miss most B spans. Asymmetric sampling rates must be noted as a trace limitation.

### 7.2. Tail Sampling in the OpenTelemetry Collector

Tail sampling is commonly used to retain traces by final status or latency. The following illustrative policy keeps traces with ERROR, traces exceeding a duration threshold, or a 5% probabilistic sample:

~~~yaml
processors:
  tail_sampling:
    decision_wait: 10s
    num_traces: 50000
    expected_new_traces_per_sec: 1000
    policies:
      - name: keep-errors
        type: status_code
        status_code:
          status_codes: [ERROR]
      - name: keep-slow
        type: latency
        latency:
          threshold_ms: 1000
      - name: baseline-sample
        type: probabilistic
        probabilistic:
          sampling_percentage: 5
~~~

This is an **illustrative configuration snippet**, not a complete Collector config: receivers, service pipelines, exporters, and required components must be declared and schema-verified against your installed processor version. With independent policies in this example, a trace can be kept if it matches any policy; check policy-combiners and semantics of your actual Collector build.

### 7.3. Tail Sampling Parameters to Understand

- **`decision_wait`:** wait window to receive additional spans before deciding. Too short misses late spans; too long increases memory buffering.
- **`num_traces`:** capacity of in-flight traces buffered by the processor. When overloaded, traces can be evicted or errors logged per behavior/version.
- **`expected_new_traces_per_sec`:** estimated rate of new traces for processor sizing/operation.
- **Policies:** criteria keeping traces by status, latency, attributes, probabilistic sampling, or other conditions.
- **Trace-aware routing:** spans sharing a trace must reach the same decision point so policies see complete data; random per-span load balancing can scatter a trace across multiple Collector instances.
- **Late spans:** spans arriving after the decision may not alter an already-emitted sampling decision.

Never copy 10s/50,000/1,000 numbers into production without sizing. Evaluate throughput, spans per trace, memory, latency, collector replicas, overload, and failover.

### 7.4. Multi-Layer Sampling

For example, the SDK keeps 50%, the Collector tail sampler keeps certain traces from what it receives, and the backend enforces ingest limits. The effective trace retention rate is not a simple single fraction when policies are non-independent or prioritize attributes. Document each layer clearly and use dropped span/trace metrics to explain coverage.

### 7.5. Do Not Use Sampled Traces as the Request Denominator

For computing total requests, request rate, error rate, or SLOs, prefer properly instrumented metrics with clear semantics. Trace sampling serves detailed investigation rather than replacing metric counters. Tail samplers prioritizing ERROR intentionally skew retained traces; error rates calculated from that set will not reflect natural traffic.

## 8. Finding and Inspecting Traces in Grafana Tempo

### 8.1. Starting from Explore

In Grafana, open **Explore**, pick the Tempo data source, and choose the search method matching available evidence:

- **Trace ID lookup:** use when logs, exemplars, or clients already supplied a specific trace ID.
- **TraceQL search:** use when searching traces/spans by service, span attributes, status, or duration.
- **Search UI:** use when your Tempo/Grafana version provides forms for service, operation, duration, and tags.
- **Service graph / metrics:** use to spot service relationships and aggregate trends; this is not an exhaustive list of every trace.

Tab names and control layouts vary across Grafana/Tempo versions. Confirm Tempo data source UID, tenant, time range, and access permissions before concluding no trace exists.

### 8.2. Look Up by Trace ID Before Broad Searches

When you already have a trace ID from logs or exemplars:

1. Copy the exact trace ID, keeping full length and hex characters intact.
2. Select the right Tempo data source/tenant.
3. Open the trace directly by trace ID.
4. Check which spans exist, which is root, start/end times, and service names.
5. If not found, verify the ID from logs matches trace context, tenant, retention, and ingest.
6. If direct lookup succeeds while TraceQL search misses, check time range, filters, attributes, and search limits.

Trace ID lookup and search are two distinct query paths. A trace may be retrievable by ID yet fail a query selector; conversely, search may return trace IDs where a specific trace expires past retention by the time a user opens it.

### 8.3. TraceQL Search

TraceQL filters traces/spans by resource and span attributes. Illustrative selector finding data for the checkout service:

~~~traceql
{ resource.service.name = "checkout" }
~~~

A selector can add conditions on attributes/status when those fields are actually recorded and supported in your Tempo version. For instance, HTTP status attribute names can vary by instrumentation/semantic convention/version; check span details for actual keys.

**Search only looks through data Tempo currently holds and can query per backend configuration.** Empty results can occur because:
- No spans exist in the time range.
- The trace was sampled out or dropped before ingest.
- Wrong service name or attribute key/value.
- Attribute was uninstrumented or removed/transformed by the Collector.
- Wrong tenant/data source.
- Incompatible query syntax or field type.
- Search limits, retention, or incomplete backend ingestion.

Never use an empty query result as proof that the system emitted no requests.

### 8.4. Reading Waterfall and Span Details

When opening a trace:

- Identify the **root span** and entry service.
- Read the parent-child tree and span links if displayed by the UI.
- Compare start time, end time, and duration; check whether any child extends outside its parent's interval.
- Open span details to inspect service/resource attributes, status, events, links, and IDs.
- Look for exception events or ERROR status, remembering errors can be indicated by status without exception events.
- Check span name and kind: a CLIENT/SERVER pair can be two separate spans for one RPC.
- If a service is missing, compare the caller's client span with the callee's server span.
- Record trace ID, span ID, and observation timestamp for reproducibility.

A gap between two spans does not automatically mean the service was idle. It can be queue wait, network delay, uninstrumented operations, sampled/dropped spans, or late-arriving child spans.

### 8.5. Controlled Use of Time Ranges and Filters

When trace search returns empty, widen the time range deliberately and remove filters one by one to isolate which condition excludes results. Do not alter service, environment, status, and time range simultaneously, or pinpointing the cause becomes difficult.

If a trace started before the time range yet a child span sits inside the range, how search returns results depends on query/search semantics. With a known trace ID, direct lookup is usually a clearer check.

## 9. Identifying Missing Spans by Cross-Checking Evidence

### 9.1. Caller Has Client Span Yet Callee Has No Server Span

Situation:

~~~text
checkout API SERVER
└── inventory POST /reserve CLIENT
    [inventory SERVER span not visible]
~~~

Possibilities:

- Request never reached inventory or was blocked by gateway/network.
- Inventory received the request yet server instrumentation is disabled.
- Inventory emitted a span with mismatched context/trace ID.
- SDK sampler or Collector policy dropped the span/trace.
- Exporter/Collector/Tempo ingest dropped or has not flushed it.
- Trace search filter/time range/tenant is wrong.

**How to verify:** cross-check inventory access logs, request IDs, service metrics, gateway logs, and server spans of other requests. If access logs confirm the request arrived while no server span exists, focus on inventory's instrumentation/export pipeline.

### 9.2. Server Span Exists Yet Caller Has No Client Span

Downstream may have received the request from another component, or caller client instrumentation is disabled. Alternatively, the caller span may have been sampled/dropped while the downstream span was kept by an inconsistent sampler. Check trace ID, parent span ID, propagation decisions, and client library instrumentation.

### 9.3. Spans Present Yet Root Missing

A trace having child spans without a root in returned data may result from:

- Root span dropped or not exported.
- Trace originated in an uninstrumented upstream service.
- Sampling/propagation produced a trace fragment.
- Query filters returned only a subset of spans.
- Root span expired past retention or has not ingested yet.

Do not designate a remaining span as the business root. Check parent span ID, trace ID, service entry point, and upstream sources.

### 9.4. Child Span Starts Before Parent or Ends After Parent

Possible causes:

- Clock skew across hosts/containers.
- Incorrectly generated timestamps or wrong units.
- Parent span ended too early because code closed the span before async work completed.
- Child span ran in a background task outside the parent's expected lifetime.
- Context propagation or span lifecycle managed improperly.

Cross-check clock synchronization (NTP/chrony), per-host timestamps, instrumentation, and lifecycles. Some UIs/backends warn about clock skew; those warnings do not automatically explain every missing span.

### 9.5. Trace Has ERROR Status Yet No Exception Visible

OpenTelemetry status and exception events are separate signals. Applications can set span status ERROR without recording an exception event; Collectors can also filter attributes/events. Check instrumentation code, event recording, processor config, and matching logs. Never deduce "no exception occurred" solely from an empty event list.

## 10. Distinguishing Sampling from Ingest Errors Using Auxiliary Signals

### 10.1. Signs of Intentional Sampling

- Sampling configuration declares a ratio or parent-based policy.
- Spans sent by SDK/Collector are lower than operation counts in metrics, matching the configured ratio.
- Some traces are retained intact while other requests have no traces.
- Tail sampler metrics/logs show policy decisions and matching trace volumes.
- Services honor the same sampled flag or policy.

Sampling remains a hypothesis until sampler config/telemetry is confirmed.

### 10.2. Signs of Drops or Pipeline Errors

- Exporters report failed sends, timeouts, full queues, or exhausted retries.
- Collectors log refused/dropped spans or processor errors.
- Tempo distributors/ingesters report rate limits, rejected payloads, tenant limits, or backend/storage errors.
- Drops happen simultaneously across specific timestamps/tenants/collector nodes.
- Traces miss spans only from one service or after a specific processor.

Look up metrics/logs from each tier around the same timestamp. Internal metric names and log fields vary across Collector distributions/Tempo versions; inspect exposed metrics and official dashboards for your deployed version.

### 10.3. Comparing Against Metrics and Logs

| Evidence | Can Confirm | Cannot Confirm on Its Own |
| --- | --- | --- |
| Prometheus request counter/rate | Request activity per instrumentation and labels | Whether a specific request has a trace |
| Loki access/application logs | A log event was written and ingested | Whether all spans of the request were stored |
| Tempo trace | Retained spans of the trace in the backend | Whether all requests were sampled |
| Collector accepted/dropped telemetry | Whether the pipeline received/dropped data per metrics | Which operation was lost without a correlation ID |
| Gateway/service mesh metrics | Request/response/latency at proxy layer | Whether internal app spans exist |
| Deployment/restart events | Process lifecycle and change timestamps | That a missing span was definitely caused by restart |

**Use shared request IDs/trace IDs whenever available.** Without a correlation key, state explicitly that evidence only shows events occurred around the same time, not that they belong to the same request.

## 11. Service Graph, Span Metrics, and Exemplars Are Also Affected by Sampling

Tempo can generate service graph metrics and span metrics via **metrics-generator** when configured. Those metrics derive from spans that reach the metrics-generator pipeline. If spans are sampled/dropped beforehand, edge counts, request rates, error rates, or latency distributions generated from traces may not represent full traffic.

Exemplars link a metric sample to a trace ID to jump from an anomalous metric to a specific trace. Yet exemplars exist only when instrumentation/backends emit and retain exemplars, the matching trace is kept, and the user has access permissions. Not every metric point carries an exemplar.

When using service graphs:

- Check metrics-generator receives traces from the right tenant and pipeline.
- Check whether sampling policies apply before metrics-generator.
- Compare service graph request counts with Prometheus application counters.
- Verify edge/peer attributes and service names are thoroughly instrumented.
- Do not treat service graphs derived from sampled traces as exact request audit counts without proven calibration/coverage.

## 12. Clock Skew, Late Spans, and Trace Lifecycle

### 12.1. Clock Skew

Distributed tracing compares span timestamps across multiple hosts. If clocks across nodes drift, waterfalls can show child spans starting before parents or confusing durations/overlaps. Synchronized clocks make timelines more reliable, yet parent-child relationships are still determined by context IDs, not timestamp ordering alone.

### 12.2. Late Spans and Flushing

Spans are usually exported when they end or when batch processors flush. While requests are still running, exporters haven't flushed, or queues are retrying, the trace backend may not hold all spans yet when queried. Tail samplers also wait for a decision window; spans arriving after the decision may be handled differently.

When investigating a brand-new trace:

1. Note when the request finished.
2. Wait an appropriate flush/ingest interval for your pipeline.
3. Re-query the same trace ID.
4. Compare span counts and end times across queries.
5. If spans are still missing, inspect exporters/collectors/ingesters and retention.

Do not hardcode one fixed wait across all systems; base it on batch timeout, collector queues, tail-sampling decision wait, and actual ingest latency.

### 12.3. Retention and Old Traces

Tempo retains traces per retention/storage policy. A Trace ID may once have existed yet become unqueryable after data expires past retention or blocks are deleted. Search indexes/metadata and trace blocks may have different lifecycles depending on architecture/version. Note request timestamps, retention, and tenant when investigating older traces.

## 13. Investigation Workflow for Incomplete Traces

~~~mermaid
flowchart TD
  A[Trace missing spans or not found] --> B{Exact trace ID available?}
  B -- Yes --> C[Direct lookup by ID in right Tempo tenant]
  B -- No --> D[Search by service, attributes, and time range]
  C --> E{At least one span present?}
  D --> E
  E -- No --> F[Check sampling, ingest, retention, tenant, and ID]
  E -- Yes --> G[Read root, parent-child, links, and timestamps]
  G --> H{Caller client span present but callee server span missing?}
  H -- Yes --> I[Check propagation, callee instrumentation, and export]
  H -- No --> J[Check SDK, processors, Collector, and Tempo pipeline]
  I --> K[Cross-check logs, metrics, gateway, and request ID]
  J --> K
  K --> L[Wait for flush/ingest and re-query same trace ID]
  L --> M[Record verified facts vs. unknowns clearly]
~~~

### 13.1. Minimum Evidence to Collect

- Trace ID, span IDs, tenant, and Tempo data source UID.
- Request time in UTC, time range, and query timestamp.
- List of present spans: service, name, kind, parent ID, start/end, status.
- Caller client span and downstream server span if available.
- SDK/Collector sampling policies and sample decisions if telemetry exists.
- Exporter/Collector accepted, dropped, retry, queue, and error metrics.
- Tempo ingest/limit/tenant/retention status.
- Request ID/access logs, Prometheus counters, and gateway/service mesh metrics.
- Grafana version, Tempo version, Collector distribution/version, and exact query/filters used.

Never include secret headers, tokens, sensitive baggage, customer payloads, or PII in shared reports.

## 14. Lab Exercise A — Distinguishing Sampling from Broken Propagation

### 14.1. Hypothetical Trace

A checkout request has a known logged request ID and these spans:

~~~text
Trace T1:
checkout SERVER
└── inventory CLIENT
    [inventory SERVER not visible]

Trace T2:
inventory SERVER
~~~

Suppose inventory access logs show the same request ID while the server span's trace ID is T2 instead of T1.

### 14.2. Tasks

1. List at least three hypotheses that could produce two trace IDs.
2. Check `traceparent` on outgoing and incoming requests.
3. Check whether inventory middleware extracts context.
4. Check whether checkout and inventory SDK samplers use parent-based decisions.
5. Check whether the Collector performs filtering/tail sampling or routes traces across multiple instances.
6. Cross-check access logs, request IDs, trace IDs, and timestamps.
7. Write a conclusion separating evidence from hypotheses.

### 14.3. Suggested Answer

Hypotheses include missing propagation inject/extract, inventory starting a new root span, context stripped by proxy/queue, independent SDK samplers, or spans dropped in a pipeline tier. Two trace IDs alone are not enough to pick one cause. If incoming `traceparent` no longer carries T1, investigate before the receiving boundary; if context matches yet span T1 is absent in Tempo, investigate SDK/exporter/Collector/ingest.

**Pass criterion:** learner does not confuse client spans and server spans as one span; can pinpoint where context broke or note insufficient evidence.

## 15. Lab Exercise B — Evaluating the Impact of Head/Tail Sampling

### 15.1. Hypothetical Policy

- SDK head sampler retains 20% of root traces.
- Collector tail sampler retains all traces with ERROR status in the received set.
- Collector tail sampler retains an additional 5% of remaining traces under a probabilistic policy.
- Tempo receives only traces exported by the Collector.

### 15.2. Tasks

1. Sketch the sampling decision flow from SDK to Collector.
2. Explain why the tail sampler cannot keep an ERROR trace that the SDK already dropped completely.
3. State the routing requirement so spans of the same trace reach the right tail-sampling instance.
4. State the effect of an overly short `decision_wait` on late-arriving child spans.
5. Explain why retained trace counts are neither total requests nor error rates.
6. Propose metrics/logs to monitor dropped spans, exporter queues, and tail sampler capacity.
7. Write a dashboard annotation describing sampling policy and data limitations.

### 15.3. Suggested Answer

The tail sampler can only decide on spans received by the Collector. If the head sampler dropped the trace in the SDK, the Collector has no data to retain. Under the hypothetical config, ERROR traces within the 20% sent by the SDK can be kept; the 5% baseline applies only to remaining traces that reached the Collector per specific policy. Effective rates depend on policy composition, routing, late spans, and overload; you cannot mechanically multiply percentages when sampling layers depend on each other.

**Pass criterion:** accurately describes decision points, does not claim tail sampling recovers previously dropped telemetry, and knows how to document coverage on dashboards.

## 16. Checklist Before Concluding a Trace Is Missing

- [ ] Have exact trace ID, tenant, and Tempo data source UID?
- [ ] Tried direct trace ID lookup before concluding search returned no results?
- [ ] Does the time range cover the request/span timestamps?
- [ ] Could the trace still be ingesting/flushing or awaiting tail-sampling decision?
- [ ] Distinguished root span, child spans, parent IDs, span links, and span kinds?
- [ ] Checked `traceparent`/`tracestate` across HTTP/gRPC/message boundaries?
- [ ] Do services use consistent propagators and parent-based sampling?
- [ ] Verified head/tail sampling and every filter/drop layer?
- [ ] Checked Collector for exporter errors, queue saturation, refused/dropped spans, or restarts?
- [ ] Checked Tempo for ingest limits, tenant mismatches, retention, or storage issues?
- [ ] Do TraceQL queries use exact resource/span attribute names and field types?
- [ ] Considered search limits, time range, filters, and data source permissions?
- [ ] Could clock skew/timestamps and span lifecycles explain abnormal waterfalls?
- [ ] Do logs/metrics/gateways provide request IDs or independent correlation evidence?
- [ ] Are service graphs/span metrics/exemplars affected by sampling?
- [ ] Does the conclusion distinguish verified facts from hypotheses/insufficient data?
- [ ] Does the dashboard clearly state sampling policies and avoid using sampled traces as request denominators?

**Conclusion:** A trace is merely the set of spans instrumented, selected by sampling, exported, ingested, and queried successfully. Missing spans can stem from context propagation, instrumentation, sampling, Collectors, Tempo, or search methods; an incomplete trace at one instant may also just be late arrival. Always **look up by trace ID, verify parent-child and context, trace each pipeline tier, cross-check metrics/logs, and document sampling coverage** before concluding on system behavior.

## 17. Official References

- OpenTelemetry — Traces: https://opentelemetry.io/docs/concepts/signals/traces/
- OpenTelemetry — Context propagation: https://opentelemetry.io/docs/concepts/context-propagation/
- OpenTelemetry — Sampling: https://opentelemetry.io/docs/concepts/sampling/
- OpenTelemetry — Collector tail sampling processor: https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/tailsamplingprocessor
- OpenTelemetry — Collector troubleshooting: https://opentelemetry.io/docs/collector/troubleshooting/
- W3C — Trace Context: https://www.w3.org/TR/trace-context/
- Grafana — Tempo: https://grafana.com/docs/tempo/latest/
- Grafana — TraceQL: https://grafana.com/docs/tempo/latest/traceql/
- Grafana — Trace discovery and search: https://grafana.com/docs/tempo/latest/traceql/trace-search/
- Grafana — Configure Tempo data source: https://grafana.com/docs/grafana/latest/datasources/tempo/
- Grafana — Explore traces: https://grafana.com/docs/grafana/latest/explore/trace-integration/
- Grafana — Tempo metrics-generator: https://grafana.com/docs/tempo/latest/metrics-generator/
- Grafana — Tempo service graphs: https://grafana.com/docs/tempo/latest/metrics-generator/service_graphs/
- Grafana — Exemplars: https://grafana.com/docs/grafana/latest/fundamentals/exemplars/

UI names, TraceQL fields, collector processor schemas, internal metrics, and sampling options depend on Grafana, Tempo, and OpenTelemetry SDK/Collector versions. When working in live environments, consult version-matched documentation, inspect running configs, and use authorized trace IDs/logs/metrics. Never declare a trace complete or a pipeline healthy solely from one waterfall screenshot.
