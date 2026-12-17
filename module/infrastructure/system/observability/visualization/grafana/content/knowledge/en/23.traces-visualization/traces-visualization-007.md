# Choosing How to Display Traces in Explore or Supported Panels

## 1. Choosing the Right Screen to Read a Trace

When a checkout request takes 2.4 seconds, a metrics dashboard may show p95 latency climbing and Loki may log a timeout line, yet finding out **where time was spent** requires inspecting a trace. A trace comprises multiple spans in parent–child relationships; each span represents an operation or segment of work within the request. Good visualization lets the on-call engineer see:

- Which **services, operations, and dependencies** the request traversed;
- Which span started/ended when, how long it lasted, and which span is a child of another;
- Whether wait time concentrated in the application, database, queue, or an external service;
- Which span carries error status, exceptions, or key attributes;
- Whether **related logs, metrics, or traces** can be opened from the same investigative context.

In Grafana, users usually start in **Explore** to search for traces or open a specific trace ID. When placing traces onto a permanent dashboard, you can use **Trace visualization/panels supporting trace data** if supported by your Grafana version and data source. For a view of relationships across services, you can use **Service Graph** or Node Graph powered by generated service graph data. These are distinct views that do not replace one another.

This lesson belongs to the **Trace Visualization** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **trace**, **span**, **Trace view/waterfall**, **Trace panel**, and **Service Graph/Node Graph**.
2. Choose the right way to open traces in **Grafana Explore** via search, TraceQL, or trace ID.
3. Read parent–child structure, start time, duration, status, attributes, events, and links of spans.
4. Write basic TraceQL queries using resource attributes, span attributes, status, and duration.
5. Choose a panel displaying traces when queries return valid trace data and the visualization is supported by the version.
6. Use service graphs to observe service relationships when required telemetry and metrics are configured.
7. Design drilldowns from traces to Loki logs, Prometheus metrics, exemplars, and runbooks.
8. Diagnose missing spans, abnormal durations, No data, sampling, retention, clock skew, and permission errors.
9. Test dashboard variables, transformations, time ranges, data links, and provisioning without breaking trace structure.

> **View Selection Rule:** Use **Explore/Trace view** to find and read a specific request; use a **Trace panel** when embedding a trace set into a dashboard if supported by the version; use **Service Graph** to understand traffic paths and relationships between services at an aggregate level. Never use a Node Graph instead of a waterfall when the question is "which span waited the longest?"

## 2. Trace and Span: What Data Is Being Visualized?

### 2.1. A Trace Is One Distributed Execution

A trace represents **one processing journey** tracked across one or more components. For example, request `POST /api/checkout` may pass through:

1. API Gateway;
2. Checkout service;
3. Inventory service;
4. Payment service;
5. Database or message broker.

Each component can create one or more **spans**. Trace ID links spans belonging to the same trace; Span ID identifies a single span; Parent Span ID expresses parent–child relationships where present.

### 2.2. Important Span Fields

| Component | Meaning | Example |
|---|---|---|
| **Trace ID** | Identifies the entire trace | `4a7d...17d0` |
| **Span ID** | Identifies a single span | `a81c...20f1` |
| **Parent Span ID** | Direct parent span | Checkout span calling payment |
| **Name/operation** | Operation name | `POST /payments` |
| **Start time** | When the span started | `10:12:03.120` |
| **End time/duration** | End time/length | `1,250 ms` |
| **Status** | Telemetry status | Unset, Ok, or Error depending on model |
| **Resource attributes** | Attributes of the resource emitting spans | `service.name=checkout` |
| **Span attributes** | Operation-specific attributes | `http.response.status_code=503` |
| **Events** | Events inside span lifecycle | Exception event |
| **Links** | Links to other spans/traces | Links across asynchronous workflows |

Not every trace has all fields above. If instrumentation lacks parent context, traces can split; if exceptions/status are omitted, a span may look normal even when related logs show errors.

### 2.3. Resource Attributes Differ from Span Attributes

**Resource attributes** describe the entity emitting telemetry, such as service, deployment environment, container, or cluster. **Span attributes** describe a specific operation, such as HTTP method, route, status code, or database operation.

Querying `resource.service.name` finds traces with matching service resources; querying `span.http.response.status_code` inspects a span's attribute. Distinguishing these two prevents looking up the wrong field or filtering the wrong scope.

Attribute names can vary by OpenTelemetry semantic conventions, SDK version, and instrumentation system. Inspect **span details** in real traces before writing queries based on guessed names.

## 3. Ways to Display Traces in Grafana

| Display Method | Suitable Data | Questions Answered Well | Main Limitations |
|---|---|---|---|
| **Explore – Search** | Finding traces by service, operation, tags/attributes, time | "Are there slow/error traces in this window?" | UI and filter fields depend on data source/version |
| **Explore – TraceQL** | Querying traces/spans with TraceQL, typically with Tempo | "Find traces with 5xx span status and long duration" | Needs matching schema/attributes and backend support |
| **Trace view / waterfall** | One specific trace | "How long did each span run, who called whom, where did it wait?" | One trace does not represent the entire latency distribution |
| **Trace visualization panel** | Trace data frame from a supported query | "Embed a selected trace or trace set in a dashboard" | Requires supporting Grafana/data source version; not all queries return trace frames |
| **Service Graph** | Metrics/service dependency graphs generated from tracing telemetry | "Which service calls which, and what are edge error rates/latencies?" | Requires service graph/metrics generation config and sufficient data |
| **Node Graph** | Node/edge-formatted data frame | "How are components connected?" | Does not automatically infer trace structure from arbitrary tables |
| **Table/Logs panel** | Queried span attributes or log entries | "Which traces/spans have specific status, route, or tenant?" | Does not fully show parent–child timing like a waterfall |

### 3.1. Explore Is Where Investigation Begins

Explore fits when on-call engineers need to test conditions, adjust time ranges, pick a trace ID, or broaden queries. You can search traces via a search UI if supported by the data source, or use TraceQL in Tempo.

### 3.2. Trace Panel Is a Dashboard-Embedded View

A **Traces/Trace visualization** panel can render trace data frames inside a dashboard in supporting Grafana and data source versions. It is helpful when an operational dashboard has a query identifying traces to inspect.

Not every Time series/Table panel understands trace hierarchy automatically. If a query returns a flat table or metric series, switching the visualization to Trace will not create parent–child relationships. Verify **query result format** and panel compatibility in your actual version.

### 3.3. Service Graph Is Not a Trace Waterfall

Service Graph aggregates relationships between services, typically based on spans and metrics/service graph data produced by Tempo metrics-generator or a compatible component. It can display request rate, error rate, and latency between services. It **does not show individual spans of a single request** on a timeline.

If the service graph is empty even though Trace view has data, check service graph generation, dimensions, remote write/metrics backend, and data source mapping. Never conclude trace ingestion is broken solely from an empty graph panel.

## 4. Reading Trace View: Waterfall, Timing, and Parent–Child Relationships

### 4.1. What Does a Waterfall Represent?

Trace view typically renders spans as a **hierarchical tree** with time bars:

- Parent span on top, child spans nested/indented underneath;
- Horizontal position shows relative start time in the trace;
- Bar length shows duration;
- Gaps between spans may reflect waiting or uninstrumented work;
- Colors/icons may indicate service, status, or span kind depending on UI.

Illustrative diagram:

```mermaid
flowchart TD
    A[Trace root: HTTP POST checkout, 2400 ms]
    B[Checkout handler, 2330 ms]
    C[Inventory lookup, 180 ms]
    D[Payment authorize, 1450 ms]
    E[Database query, 120 ms]
    A --> B
    B --> C
    B --> D
    B --> E
```

This is a **hypothetical structure for explanation**, not measured trace data. In real traces, child spans may overlap due to parallel execution; never sum durations of all child spans to infer total request time.

### 4.2. Parent and Child Span Durations Do Not Add Up Simply

Example:

| Span | Relative Start | Duration |
|---|---:|---:|
| Checkout handler (parent) | 0 ms | 1,850 ms |
| Inventory lookup (child) | 90 ms | 180 ms |
| Payment request (child) | 320 ms | 1,250 ms |
| Database query (child) | 1,650 ms | 120 ms |

The child spans sit within the parent's interval. Total child duration is `1,550 ms` while the parent lasts `1,850 ms`. The difference may be internal logic, scheduling, serialization, or uninstrumented time. When spans run in parallel, summed child durations can even **exceed parent duration**.

### 4.3. Reading Start Time and Duration

A span starting 40 ms after root request start and lasting 1.2 s may be a slow dependency. Still, verify:

- Is that span truly a **child in the same trace**?
- Is **clock skew** across hosts shifting timestamps?
- Is duration in ms, µs, or ns at the source/data frame?
- Does the span include queue wait, retries, or connection setup?
- Are spans missing due to sampling or instrumentation?

### 4.4. Parent–Child Differs from Links

Parent–child describes the typical execution tree inside a trace. **Span links** can connect other spans/traces without creating a direct parent–child relationship, often useful for async processing, batching, or fan-in. Do not force every relationship into a linear tree when underlying data uses links.

## 5. Opening Traces in Grafana Explore

### 5.1. Choosing the Right Data Source

1. Open **Explore**.
2. Select the **Tempo** data source or configured compatible tracing data source.
3. Confirm the right Grafana organization/tenant and access permissions.
4. Select a time range covering the event; for older incidents, use verified UTC/timezone absolute From/To.
5. Use the search UI or TraceQL according to data source/version capabilities.
6. Run the query and review the result list if search mode returns multiple traces.
7. Pick a trace to open **Trace view**.
8. Cross-check Trace ID, root service/operation, duration, start time, and status.

Tab names, query builders, and button placements vary by Grafana/Tempo version. Use features present on your instance; do not assume all data sources share the same search UI.

### 5.2. Opening by Trace ID

When logs or exemplars provide a Trace ID, you can use the **Trace ID lookup** feature in Explore/Tempo data source if supported. Use the full ID in the format returned by the source; avoid copying partial characters or confusing it with a span ID.

A Trace ID is an identifier, not a general search filter. Even a valid ID may fail to return results because:

- The trace has not been ingested or finished yet;
- The trace has passed retention;
- Sampling dropped the trace;
- The ID originated in another tenant/backend;
- The user lacks permissions;
- Trace ID propagation broke between services.

Do not turn Trace ID into a Loki stream label or Prometheus metric label solely to build links; cardinality can explode rapidly.

### 5.3. Searching by Service, Operation, and Attributes

If the search UI supports these fields, start with a narrow scope:

- Service/resource service name;
- Operation/span name;
- Span status/error;
- Duration greater than a threshold;
- HTTP status code or route;
- Environment, cluster, or tenant if instrumented.

Then open a representative trace, inspect spans, and broaden conditions. Do not start by querying all traces over several days before verifying retention, search limits, and workload.

## 6. Basic TraceQL with Tempo

TraceQL is Tempo's trace query language. Exact syntax and capabilities must be checked against your active Tempo/Grafana data source version.

### 6.1. Finding Traces by Service

```traceql
{ resource.service.name = "checkout" }
```

The query finds traces containing a matching service name resource attribute. Actual attribute names must be confirmed in spans; some systems use different conventions or custom names.

### 6.2. Filtering Spans with Error HTTP Status

```traceql
{
  resource.service.name = "checkout"
  && span.http.response.status_code >= 500
}
```

Example using a modern semantic attribute convention. If older instrumentation uses `http.status_code` or another key, query using the actual attribute present in span details.

### 6.3. Finding Long-Duration Spans

```traceql
{ resource.service.name = "checkout" } | duration > 1s
```

Duration conditions apply per Tempo's TraceQL syntax. This filters by duration of spans matching the query; it does not assert the whole root request took over 1 second. If the goal is whole-request duration, select/interpret the root span appropriately.

### 6.4. Combining Conditions

```traceql
{
  resource.service.name = "checkout"
  && span.http.response.status_code >= 500
} | duration > 1s
```

Example combining service, status, and duration. Verify whether query editor/Explore fully supports this syntax in your deployed version; inspect returned spans/traces rather than assuming correctness solely because the query ran without syntax error.

### 6.5. Status and Attributes

Trace/span status can be Unset, Ok, or Error in the OpenTelemetry model. A span without Error status **does not necessarily** prove the request succeeded in business terms: the app may not set status, instrumentation may be missing, or errors may only be recorded in events/logs. Combine status with HTTP response code, exception events, and logs when needed.

### 6.6. Resource and Span Attributes

| Kind | Example Attribute | Question |
|---|---|---|
| Resource | `resource.service.name` | Which service emitted the span? |
| Resource | `resource.deployment.environment.name` (if instrumented) | Which environment? |
| Span | `span.http.request.method` | Which HTTP method? |
| Span | `span.http.response.status_code` | Which HTTP status? |
| Span | `span.db.system` | Which database system? |
| Span | `span.db.operation.name` or equivalent attribute | Which database operation? |
| Span | `span.server.address` | Which dependency host? |

These attributes are examples from semantic conventions; names can vary by version, instrumentation, and exporter. **Never build queries solely on example names** before checking span details.

## 7. Displaying Traces in a Panel

### 7.1. When Should Traces Be Embedded in a Dashboard?

A Trace panel is useful when on-call engineers frequently need to open traces inside the same dashboard alongside:

- Error rate and throughput;
- p95/p99 latency;
- Deployment/incident annotations;
- Service/route filters;
- Related logs;
- Runbook links.

For example, a service dashboard might contain:

| Area | Panel | Purpose |
|---|---|---|
| Overview | HTTP 5xx ratio | Identify symptom |
| Overview | p95 latency | Measure slowness |
| Logs | Loki logs | Read messages/exceptions |
| Tracing | Trace visualization | Inspect waterfall of selected trace or result set |
| Dependencies | Service Graph/Node Graph | Inspect relationships across services |

### 7.2. Verify Trace Visualization Support

In the Panel editor:

1. Check whether the visualization list contains **Traces/Trace** or an equivalent name.
2. Select a compatible tracing data source, such as Tempo.
3. Create a query returning the **trace data/frame format** required by the panel.
4. Check preview; verify the panel displays spans, parent–child hierarchy, and timing rather than a flat table.
5. Test opening span/trace details, switching time ranges, and checking links.
6. Save the dashboard and open it as a viewer with appropriate permissions.

If the panel type does not exist or the query does not return a trace frame, use Explore to open traces; do not force a Table/Time series into a trace visualization simply by renaming the panel. Features, query modes, and data frame contracts vary by version.

### 7.3. A Fixed Trace ID Can Be Useful, Yet It Is Not an Overview Dashboard

A panel querying a fixed trace ID suits **runbooks, postmortems, or debugging a known request**. General operational dashboards typically need dynamic queries/searches or links from logs/exemplars passing real trace IDs. Do not hardcode an old request's ID and label it a panel tracking live traces.

### 7.4. Query Variables and Context

Dashboard variables can constrain service/environment/cluster if supported by the data source and TraceQL interpolation. When designing queries:

- Confirm variable values match resource/span attributes;
- Test escaping and Multi-value/All options;
- Inspect the actual interpolated query;
- Never let free-form variables concatenate arbitrary unvalidated TraceQL fragments.

## 8. Reading Span Details to Find the Proximate Cause

When selecting a span in Trace view, inspect:

1. **Name:** what is the specific operation?
2. **Service/resource:** which service created the span?
3. **Start/duration:** when did the span start and how long did it run?
4. **Status:** is it Error, and how is status instrumented?
5. **Attributes:** HTTP status, route, peer, database system, messaging destination?
6. **Events:** any exceptions or key events within the span?
7. **Parent/child:** who called this span, and what did it call?
8. **Links:** are there links to other traces/spans?
9. **Logs/exemplars:** is there related evidence via trace ID?

### 8.1. A Slow Checkout Example

| Span | Service | Duration | Hypothetical Observation |
|---|---|---:|---|
| HTTP POST /checkout (root) | gateway | 2,400 ms | Overall request |
| checkout handler | checkout | 2,330 ms | Most time in service |
| inventory lookup | inventory | 180 ms | Not the longest span |
| payment authorize | payment | 1,450 ms | Slow, likely primary dependency |
| SQL SELECT order | checkout-db | 90 ms | Normal in this example |

Further investigation:

- Open the payment span; check peer/endpoint, status, and events;
- Find payment logs with matching trace ID and time range;
- Compare latency/error metrics of the payment service in the same window;
- Check whether other traces also slow down at payment or only this request;
- Check whether retries or parallel spans affect total duration.

A single trace describes only **one request**. Establishing service-wide p95 requires metrics/histograms or representative trace sets while accounting for sampling.

### 8.2. Span Error Is Not Necessarily Root Cause

A payment child span with Error status may be where the failure is observed, yet root cause might be upstream network, database dependency, or configuration. A parent span may simply mark error due to child failure. Locate the **first span with a meaningful error**, inspect exceptions/messages, and compare across other requests.

### 8.3. Retries and Overlapping Spans

A client may retry payment twice. Trace view may show two identically named spans or overlapping spans. Do not just look at the longest span and overlook:

- Retry count;
- Backoff time;
- First attempt failing, later attempt succeeding;
- Total time the parent waited;
- Whether duplicate side effects occurred.

## 9. Service Graph and Node Graph: Seeing the System at Service Level

### 9.1. Service Graph Answers Different Questions from Trace View

Service Graph depicts **communication edges between services**, for example:

```mermaid
flowchart LR
    G[API Gateway]
    C[Checkout]
    I[Inventory]
    P[Payment]
    D[Database]
    G --> C
    C --> I
    C --> P
    C --> D
```

A graph can display request rate, error rate, or latency on edges when metrics are generated and supported by the data source. It helps spot **which dependency is abnormal** before opening a specific trace.

### 9.2. Prerequisites for Service Graph Data

Having Tempo traces alone does not automatically give Grafana a Service Graph. Usually required:

- Spans carrying resource/service attributes sufficient to identify client/server;
- Trace context propagated across services;
- Tempo metrics-generator or a compatible service graph processor/connector configured;
- Metrics/service graphs exported to a Prometheus-compatible backend;
- Grafana data source/panel configured properly to read graphs;
- Appropriate permissions and time range.

Configuration names, metrics, and how service graph is enabled depend on Tempo version/deployment. Verify documentation and actual configuration before provisioning.

### 9.3. Node Graph Panel Does Not Build a Dependency Graph on Its Own

Node Graph is a visualization for **data frames containing nodes and edges**. It requires a data source/query returning the right structure (node IDs, source/target, labels, metrics) or using a compatible service graph source. If a query returns only a flat list of spans, the Node Graph panel cannot reliably infer dependency relationships on its own.

### 9.4. When to Use Which?

| Question | Appropriate View |
|---|---|
| Which service calls payment most often? | Service Graph |
| Where did this request spend 2.4 seconds? | Trace view/waterfall |
| How many error traces occurred by route? | Trace search/TraceQL, metrics, or suitable summary table |
| Which span returned HTTP 503? | TraceQL/Trace view |
| How many retries occurred in one trace? | Waterfall and span details |
| Which service dependency has a high error rate? | Service Graph with complete metrics |

## 10. Linking Traces with Logs, Metrics, and Exemplars

### 10.1. Trace-to-Logs

If log lines contain `trace_id` and Loki has ingested that field, you can configure **derived fields/data links** from logs to Tempo. Workflow:

1. Confirm the actual trace ID field and format (hex/length/case) in logs;
2. Configure derived fields or links in the Loki data source per version capabilities;
3. Select the right Tempo data source and URL/query format;
4. Test the link from a real log entry;
5. Ensure users have access to both Loki and Tempo.

Do not make trace ID a stream label just for linking; use JSON fields or structured metadata per supported schema.

### 10.2. Trace-to-Metrics

Metrics typically aggregate by service/route/region and time window, whereas a trace ID identifies one request. A link from trace to metrics should preserve **service/environment/route and time range** where possible; it cannot turn a trace ID into a metric label if metrics are not instrumented that way.

### 10.3. Exemplars

An exemplar is an observation sample tagged with trace context/trace ID on a metric sample in supporting systems. From a point on a latency histogram/time series, on-call engineers can open a representative trace when:

- Instrumentation/exporters emit exemplars;
- A Prometheus-compatible backend stores them;
- Grafana data source and trace data source are configured with links;
- The Trace ID still exists in Tempo and the viewer has permission.

Not every metric sample has an exemplar. Seeing no exemplar link **does not mean** no trace exists; it may stem from sampling, instrumentation, backend, or retention.

### 10.4. Context Must Remain Consistent

When pivoting from metrics → logs → traces, preserve:

- Service and environment/tenant;
- Matching absolute time range;
- Full Trace ID when linking directly;
- Route/operation if present;
- Data source in the right organization.

A link opening the right trace ID when the user lacks permissions or the trace has expired past retention still prevents completing the investigation.

## 11. Sampling, Retention, and Trace Completeness

### 11.1. Not Every Request Has a Trace

Sampling may retain only a subset of traces to control cost. A request may be absent from Tempo because:

- Head sampling decided not to record it;
- Tail sampling dropped the trace after evaluating attributes;
- Collector/exporters lost data or queues overflowed;
- The trace has not flushed/ingested yet;
- Backend retention expired;
- Trace context propagation failed.

Never conclude "the request never occurred" merely because a trace ID cannot be found.

### 11.2. A Trace Missing Spans

A trace may show the root span yet miss the payment child span if:

- The payment service is uninstrumented;
- Context propagation was lost at HTTP/message boundaries;
- Exporters/collectors dropped spans;
- Sampling/retention differed across sources;
- Spans arrived late or the trace was viewed before finishing.

Cross-check logs/metrics and collector health. An incomplete trace can still be useful as long as limitations are stated clearly.

### 11.3. Retention Affects Links

Logs in Loki might last 30 days, metrics in Prometheus 15 days, and traces in Tempo 7 days (examples only). Clicking a trace ID from an old log may find the trace already past retention. Postmortem processes should preserve trace evidence/metadata per organizational policy instead of assuming links stay valid forever.

## 12. Timestamps, Timezone, and Clock Skew

### 12.1. Trace Timing Needs Consistent Clocks

Trace view orders spans by start time. If host A's clock is +300 ms ahead of host B, a child span may look as if it started **before** its parent or inter-span times may look negative/nonsensical. That may be clock skew rather than a definite logic bug.

Check:

- NTP/chrony synchronization on hosts and containers;
- Timestamps at collectors/exporters;
- Span start/end and duration produced by SDKs;
- Whether the tracing pipeline adjusts timestamps;
- Whether log/metric timestamps share the same timezone and ingestion lag.

### 12.2. Explore and Panel Time Ranges

Searching traces uses the dashboard time range, yet opening trace details requires distinguishing:

- **Trace start time:** timestamp recorded for root/trace start;
- **Span start time:** span's own start timestamp;
- **Duration:** length of span/trace;
- **Ingestion time:** when the backend received the data.

A trace may start just before From and finish within the time range; search behavior depends on how the backend filters. If a trace does not appear, widen the time range reasonably and try looking up by Trace ID before concluding data loss.

### 12.3. Duration Units

Grafana Trace view can format durations in ms/µs/s. Read raw attributes and tooltips, and avoid converting units twice. A 1.25 s duration equals 1,250 ms; do not misread raw 1.25 as 1.25 ms simply because a label changed.

## 13. Variables and Filters for TraceQL/Panels

### 13.1. Variable by Service

A dashboard has a `service` variable with values `checkout`, `payment`. When the data source supports variable interpolation, queries can filter resource service name by the selected value. Always inspect the **actual query after interpolation**.

### 13.2. Environment Variable

Only use `environment` if resource/span attributes actually contain the corresponding field, such as `resource.deployment.environment.name`. Do not assume every SDK exports this field automatically. If absent, filter by data source/tenant or add instrumentation by design.

### 13.3. Include All and Broad Queries

An All variable can produce very broad queries. For traces, searching all services across many days can be expensive, return many results, or hit limits. Ensure you:

- Set useful default service/namespace values;
- Bound the time range;
- Cap result/search page sizes;
- Use selective, instrumented attributes;
- Inspect queries after interpolation;
- Prevent free-form variables from injecting arbitrary TraceQL.

### 13.4. Do Not Confuse Variables with Permissions

Hiding a service from a dropdown does not stop users from editing URLs or queries. Tenant isolation and data source permissions must enforce control at the backend. Dashboard variables only aid filtering and navigation.

## 14. Transformations and Trace Data

### 14.1. Preserve Trace Structure When Using Trace Panels

Trace visualization needs a data frame/structure identifying traces, spans, IDs, and parent relationships. If using transformations:

- Do not strip Trace ID/Span ID/Parent Span ID;
- Do not rename mandatory fields needed by the visualization;
- Do not reduce all spans into a single number and expect Trace panel to draw a waterfall;
- Do not join different traces solely by service name if identifiers are lost;
- Inspect query results after each transformation.

### 14.2. When Is Table More Suitable?

Table is helpful for listing span attributes, status, service, operation, and duration across many search results. However, Table does not replace a waterfall when timing/parent–child relationships are needed. You can provide **both panels**: Table to filter/find records and Trace view to drill down into a specific trace.

### 14.3. Reduce/Group Does Not Preserve a Trace

Reduce/Group by aggregates multiple spans into one row per service/status, suitable for summary tables or metrics-like views. After aggregating, individual span relationships can be lost. If the goal is trace view, keep query output in trace data format.

## 15. Traces in Dashboards: Layout for Investigation

A service dashboard can be structured in order:

1. **Service health:** request rate, error ratio, p95/p99 latency;
2. **Change context:** deploy/config annotations;
3. **Logs:** errors/timeouts by service and time range;
4. **Trace search/results:** traces with error status or long duration;
5. **Trace detail:** trace visualization or link to Explore;
6. **Dependencies:** Service Graph/Node Graph if configured;
7. **Runbook:** investigation instructions.

### 15.1. An Illustrative Layout

```mermaid
flowchart TB
    A[Dashboard: Checkout]
    B[Stat: 5xx ratio]
    C[Time series: throughput + p95]
    D[Annotations: deploy / incident]
    E[Logs panel: Loki errors]
    F[Trace search or Trace panel]
    G[Service Graph: dependencies]
    H[Runbook / incident record]
    A --> B
    A --> C
    A --> D
    A --> E
    A --> F
    A --> G
    A --> H
```

This is a logical layout. There is no need to cram every trace detail onto a default dashboard; you can link to Explore so the on-call engineer picks a trace and inspects it fully.

### 15.2. A Panel Should Not Hold Too Many Traces

If a query returns thousands of traces, visualization becomes unwieldy and queries become heavy. Constrain by:

- Service/environment;
- Status/error;
- Duration threshold;
- Time range;
- Route/operation;
- Search limit/page size.

Detailed trace view works best when opening **one specific trace** after filtering the list.

## 16. From Trace View to Root Cause Investigation

A practical workflow:

1. **Confirm symptom** from Prometheus: error ratio, throughput, and latency;
2. **Find a representative trace** in Tempo by service/time/status/duration;
3. Open the waterfall and identify slow/error spans;
4. Open span details to read attributes, events, exceptions, and parent;
5. Search logs with the same trace ID in Loki;
6. Compare dependency metrics in the same time window;
7. Check deployment/config annotations;
8. Compare with multiple other traces to avoid concluding from one request;
9. Document facts, hypotheses, sampling/retention limits, and verified conclusions.

### 16.1. Example: Slow Payment Span

Suppose checkout p95 rises from 250 ms to 1.8 s. A 2.4 s trace shows a payment child span taking 1.45 s.

**Evidence to verify:**

- Do many traces show a slow payment span or just one trace?
- Does the payment service have error/latency metrics at the same time?
- Does Loki have timeout/retry logs with matching trace IDs?
- Was there a deployment/config change right before that timestamp?
- Were other database/queue spans slow simultaneously?
- Is tail sampling biased toward retaining error/slow traces?

One slow trace only points to **where to investigate**. Concluding the payment dependency caused checkout p95 requires population metrics/traces and corroborating evidence.

### 16.2. Trace Root Is Not Always an HTTP Request

The root span can be a message consumer, scheduled job, batch operation, or workflow. Never assume the root span is an HTTP server span. Read span kind, name, attributes, and resource before interpreting.

## 17. Troubleshooting: Trace View or Panel Not Displaying as Expected

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Trace ID lookup returns no results | Wrong ID, uningested trace, sampling, retention, tenant/permissions | Copy full ID from source, check time/tenant and data source |
| Explore search empty | Wrong time range/service attribute/TraceQL | Try known service, widen time range moderately, inspect attributes |
| Trace panel option missing | Grafana version/plugin unsupported | Use Explore or upgrade per compatibility plan |
| Trace panel empty even though Explore has trace | Query frame wrong format/panel incompatibility | Check query result and data frame contract |
| Waterfall missing child spans | Context propagation/instrumentation/export/sampling | Check parent IDs, collector, and service instrumentation |
| Child span appears before parent | Clock skew or bad timestamps | Check NTP and span timestamps |
| Duration off by 1,000x | Confused seconds/ms/µs | Verify raw unit and formatter |
| Error status not visible | Status unset or different attribute convention | Check span attributes, events, and logs |
| TraceQL filter misses | Wrong attribute name/type | Inspect span details, adjust to real schema |
| Service Graph empty | Metrics-generator/graph processor or backend unconfigured | Check trace pipeline, service graph metrics, and data source |
| Node Graph shows empty table | Query does not return node/edge frame | Check node IDs/source/target schema |
| Loki → Tempo link broken | Bad derived field/trace ID format/data source mapping | Check ID and URL/link config |
| Cannot open trace from log | Different permissions or tenants | Check RBAC and data source access |
| Old trace gone | Retention expired | Check policy and preserve evidence per procedure |
| Search very slow | Wide time range, broad query, many spans | Narrow service, time range, and attributes |
| Dashboard filter not applied | Variable interpolation/nonexistent field | Inspect query after interpolation |
| Transformations break waterfall | ID/parent fields removed or frame altered | Remove transformations step by step and check trace frame |

### 17.1. Debugging Workflow When Traces Do Not Appear

```mermaid
flowchart TD
    A[Trace not visible]
    B{Full Trace ID<br/>and right data source/tenant?}
    C[Check ID, data source,<br/>org/tenant, and permissions]
    D{Time range and search<br/>attributes right?}
    E[Check UTC/time range,<br/>resource/span attributes]
    F{Was trace ingested<br/>and within retention?}
    G[Check sampling, collector,<br/>exporter, and retention]
    H{Query returns trace frame<br/>in right panel format?}
    I[Check Explore first,<br/>then query frame/transformations]
    J[Cross-check logs/metrics<br/>and note data limits]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|Unclear| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
    G --> J
```

## 18. Security and Permissions When Displaying Traces

Trace attributes can contain sensitive data: URL queries, emails, user IDs, order IDs, database statements, payloads, or exception text. When displaying in Explore/Trace panels:

- Never instrument secrets, access tokens, cookies, or sensitive payloads;
- Apply masking/redaction at instrumentation/collector before storage;
- Control Tempo tenant and data source permissions;
- Never put trace IDs, user IDs, or sensitive raw attributes into dashboard URLs;
- Restrict log/trace access by organization and environment;
- Never treat hiding columns/fields in Grafana as backend security;
- Audit Data links and derived fields so untrusted data cannot open unsafe URLs.

Trace IDs are usually not authentication secrets, yet they can still act as identifiers linking to user activity; handle per organizational data policy.

## 19. Provisioning and Version Compatibility

Dashboard-as-code must manage both queries and visualizations:

1. **Grafana version:** does Trace visualization/Trace panel exist?
2. **Data source plugin:** are Tempo query mode, TraceQL, and trace frames compatible?
3. **Dashboard UID/panel ID:** do links and drilldowns remain intact when cloning/importing?
4. **Variables:** do service/environment/tenant values match resource attributes?
5. **Transformations:** do any strip Trace ID/Span ID/Parent Span ID or alter data frames?
6. **Data source links:** are Loki ↔ Tempo ↔ Prometheus mappings accurate per environment?
7. **Service Graph:** are metrics-generator/processors and Prometheus data source configured?
8. **Permissions:** do viewers have permissions to query required traces/logs/metrics?
9. **Retention:** how long do trace links from old logs/incidents stay valid?

Do not invent JSON fields to force Trace panels or Service Graphs on. Configure them in a test instance, export the dashboard from the exact version, and re-verify after provisioning.

## 20. Lab Exercise: Finding the Span Slowing Down Checkout

**Hypothetical scenario:** checkout production sends traces to Tempo; logs live in Loki; metrics live in Prometheus. An alert reports rising p95 latency. The goal is to find a trace, read the waterfall, and link evidence.

### Part A — Explore Trace Data

1. Open Grafana Explore and choose the Tempo data source.
2. Search traces for `resource.service.name="checkout"` via TraceQL or the available search UI.
3. Select a trace and record Trace ID, root span, service, operation, start time, and duration.
4. Open the waterfall and identify at least three child spans and their parent IDs.
5. Open span details and record status, HTTP attributes, events, and exceptions if any.
6. Check actual span attributes; do not assume field names match examples in this lesson.

### Part B — Find Error/Slow Traces

7. Run TraceQL filtering checkout and HTTP response status >=500 if the attribute exists.
8. Run a `duration > 1s` query; determine whether the filter applies to matching spans or the root span per query semantics.
9. Compare one slow trace with one normal trace for the same service/route.
10. Count retries or repeated spans and inspect overlapping intervals.

### Part C — Display in a Panel

11. Check whether the Panel editor includes Traces/Trace visualization in your current version.
12. If available, build a panel query returning a compatible trace frame; if not, add a link opening Explore.
13. Test service/environment dashboard variables and Multi-value; inspect queries after interpolation.
14. Create a small Table showing service, operation, duration, status, and trace ID; keep waterfall for trace details.
15. Test transformations and verify they do not strip ID/parent relationships.

### Part D — Service Graph and Signal Linking

16. Open Service Graph if the environment has service graph metrics configured.
17. If the graph is empty, check metrics-generator/processors and backend rather than assuming traces are absent.
18. From a Loki log with a trace ID, open Tempo via derived field/link if configured.
19. From an exemplar on a metric panel if present, open the corresponding trace.
20. Cross-check payment latency/error metrics against the payment span in the same time range.

### Part E — Write an Evidence-Based Conclusion

21. Record the span with the longest duration and its parent/child relationships.
22. Note explicitly that one trace represents one request; use multiple traces/metrics to evaluate trends.
23. Verify sampling, retention, clock skew, and permissions.
24. Write a conclusion separating facts, hypotheses, log/metric/trace evidence, and remaining unknowns.

### Pass Criteria

| Competency | Evidence |
|---|---|
| Data model | Distinguishes Trace ID, Span ID, Parent, resource, and span attributes |
| Explore | Chooses right data source, time range, opens trace ID |
| TraceQL | Queries service, status, and duration using actual attributes |
| Waterfall | Reads parent/child, start, duration, and overlapping spans |
| Panel | Verifies trace data frame and compatibility |
| Service Graph | States prerequisites for metrics generation/processors |
| Multi-signal | Trace ↔ Loki logs ↔ Prometheus metrics/exemplars |
| Data quality | Recognizes sampling, retention, missing spans, clock skew |
| Security | Avoids exposing secrets/PII, enforces tenant/RBAC |
| Analysis | Avoids inferring p95/root cause from one trace |

## 21. Self-Check Questions

1. In what scope do Trace ID and Span ID differ?
2. Why does Trace view show multiple spans while a trace still represents one request/workflow?
3. How does a waterfall display duration and parent–child relationships?
4. Why don't you sum durations of all child spans to compute root duration?
5. How do span links differ from parent–child?
6. When should you use Explore Trace view instead of a Trace panel?
7. Why might a Trace panel be empty even when Explore can open the trace?
8. What additional data/configuration does Service Graph need beyond ingesting traces?
9. Does Node Graph automatically infer edges from any arbitrary table of spans?
10. Does `{ resource.service.name = "checkout" }` filter by resource or span attribute?
11. If the HTTP status attribute has a different name, what must you do before editing TraceQL?
12. Does `duration > 1s` necessarily filter the root span?
13. Why doesn't Unset status prove a request succeeded?
14. Does trace not found mean the request never existed?
15. How do sampling and retention affect opening a trace ID?
16. How can clock skew make a waterfall look illogical?
17. Why shouldn't `trace_id` become a Loki stream label?
18. How does an exemplar differ from a trace ID inside a metric label?
19. Why doesn't a 1.45 s payment span prove payment p95 is 1.45 s?
20. Which transformations can break a Trace panel's structure?

**Hints:** (1) whole trace vs. single span; (2) sampling/population and one execution; (3) time bars and span tree; (4) spans can overlap; (5) links do not create direct parents; (6) searching/reading one specific trace; (7) query frame/panel compatibility; (8) service graph processor/metrics-generator and backend; (9) no; (10) resource; (11) inspect span attributes/schema; (12) no; (13) instrumentation may leave status unset; (14) no; (15) trace may be dropped or expired; (16) child appears to start before parent; (17) high cardinality; (18) exemplar attaches trace context to a sample; (19) one span/request does not represent a distribution; (20) stripping IDs/parent fields, reducing, or flattening data frames.

## 22. Key Takeaways

**Choosing how to display traces in Explore or supported panels** begins with understanding trace data and the question to answer. **Explore/Trace view** fits finding and reading a single request with Trace ID, spans, and waterfall; **Trace visualization panels** should be used only when supported by your Grafana version, data source, and query frame; **Service Graph/Node Graph** helps understand service relationships yet requires generated graph data/metrics and does not replace span timelines. During investigation, accurately read **resource/span attributes, parent–child, start time, duration, status, events, and links**; write TraceQL against the actual schema. Link Loki logs, Prometheus metrics, and exemplars via valid trace IDs/contexts; preserve time range, tenant, and access permissions. Always account for sampling, retention, missing spans, and clock skew. A slow trace pinpoints where to inspect, yet it does not represent p95 or prove root cause alone. Trace visualization is valuable when **structure is preserved, context is accurate, and evidence can be cross-checked**.
