# Workflow for Narrowing Down from Trace Search to Graphs, Critical Path, and Suspect Spans

## Objective

When a request is slow or fails, operators usually start with a service and a broad time window. Jaeger can return many traces; each trace in turn contains numerous spans, parent-child relationships, links, attributes, and events. Reading each trace manually is time-consuming, whereas letting an AI agent reason freely over unbounded data easily leads to ungrounded conclusions or overly broad queries.

The Model Context Protocol (MCP) provides a standardized way for an AI application to call external tools. When an MCP server is connected to the Jaeger Query API, an AI assistant can execute a controlled investigation workflow: search candidate traces, fetch details of a trace, build a span graph, inspect service dependencies, determine the critical path, and rank suspect spans. Jaeger remains the source of trace data; MCP is the tool communication layer, not storage or an automated root-cause proof engine.

This lesson focuses on a repeatable workflow:

1. Translate symptoms into concrete query criteria.
2. Narrow the trace set by service, operation, time, duration, status, and tags.
3. Select representative traces and retrieve full span details.
4. Distinguish the service dependency graph from a single trace's span graph.
5. Determine the critical path from timing and execution relationships.
6. Rank suspect spans using latency, error, retry, and baseline evidence.
7. Return conclusions citing Trace ID, Span ID, timestamps, and data limitations for operator verification.

After this lesson, you can design safe MCP-assisted investigations using bounded queries and avoid mistaking the longest span for the root cause.

## Roles of Jaeger, Query API, and MCP

Jaeger v2 ingests traces via OpenTelemetry/OTLP, runs its processing pipeline, and stores data in storage. The Query service provides APIs and UI for searching traces and reading span details. An MCP server can act as an adapter, mapping Jaeger's query capabilities into tools callable by an MCP client.

```mermaid
flowchart LR
    U[Operator] --> A[AI application / MCP host]
    A <-->|MCP protocol| M[Jaeger MCP server]
    M -->|Query API| Q[Jaeger Query]
    Q --> S[(Trace storage)]
    A --> R[Evidence-backed investigation result]
```

Roles to distinguish:

| Component | Responsibility |
|---|---|
| Jaeger storage | Stores spans, indices, and metadata per configured backend |
| Jaeger Query | Searches traces, fetches trace details, and serves query data |
| MCP server | Exposes query operations as tools and forwards requests to Query API |
| MCP client/host | Manages connections, tool permissions, and injects results into AI context |
| AI model | Interprets questions, chooses query steps, synthesizes evidence, and states hypotheses |
| Operator | Confirms scope, verifies conclusions, and decides on actions |

MCP does not backfill uninstrumented data, recover spans dropped by sampling, or guarantee sufficient storage retention. If the Query API finds no traces, the AI cannot infer span details from nonexistent data.

### Required MCP Capability Groups

A useful integration generally provides the following operation groups. Actual tool names depend on the MCP server and version; the names below describe capabilities, not mandatory API names:

| Capability | Recommended Inputs | Required Outputs |
|---|---|---|
| Search traces | Service, operation, start/end, min/max duration, tags, limit | Candidate trace list, Trace ID, timestamp, duration, span count if available |
| Get trace details | Trace ID | Full spans, parents, links, attributes, events, status, and timing |
| Get service dependencies | Time range and environment scope | Services, call directions, and aggregated edge metrics if supported by backend |
| List services/operations | Name or time range | Values used to construct query filters |
| Read health/metadata | Component or endpoint | Query status and diagnostic metadata |

If the server only exposes Search and Get Trace, you can still build the span graph and critical path from trace details. The service dependency graph may require a dedicated endpoint or aggregation across multiple traces. Do not assume every MCP server exposes the same tool set.

## Investigation Workflow from Question to Candidate Traces

### Step 1: Normalize the Symptom

A request like "checkout is slow" is too vague to query accurately. Turn it into verifiable criteria:

- Affected service: `checkout-api`.
- Operation: `POST /checkout` or corresponding span name.
- Environment: `production`.
- Time range: from incident start to present, converted to the proper timezone.
- Symptom: duration exceeding threshold, `ERROR` status, or a specific tag.
- Scope: tenant/cluster/region if the system is partitioned.

Do not guess Trace IDs, service names, or tenants. If the time window is missing, ask the operator or use a short window explicitly stated as an assumption for the initial query.

### Step 2: Build a Narrow, Bounded Query

Start with the relevant service and time range. Add operation, duration, and status once actual names/tags are confirmed. Set a `limit` just large enough to spot patterns—such as 20–50 traces—rather than loading thousands of traces into the AI context.

Example calling the Jaeger Search API directly to illustrate the criteria:

```bash
curl --get 'https://jaeger.example.internal/api/traces' \
  --data-urlencode 'service=checkout-api' \
  --data-urlencode 'operation=POST /checkout' \
  --data-urlencode 'start=1765152000000000' \
  --data-urlencode 'end=1765155600000000' \
  --data-urlencode 'minDuration=1s' \
  --data-urlencode 'limit=30'
```

Endpoints and query parameters must match the Jaeger version, base path, and deployment configuration. `start`/`end` in the Jaeger Search API use Unix epoch microseconds. The example above merely illustrates creating a one-hour window; substitute actual timestamps, service, and operation.

An MCP tool can accept equivalent fields and execute the request on the client's behalf. Never translate a free-form question directly into an unbounded query. Convert it into structured filters, validate values, and enforce limits server-side.

### Step 3: Select Representative Traces

From the candidate list, choose traces using these criteria:

- The slowest trace in the window, to understand the worst case.
- Error traces, to inspect failing execution branches.
- Traces near p50 or p95, to compare against baseline.
- Successful traces for the same service/operation and time window as a control group.

Do not conclude root cause from the single slowest trace alone. One trace may be an outlier caused by large payloads, cold caches, retries, or an unusual condition not representative of overall traffic.

Retain Trace ID, service, operation, start time, duration, status, tenant, and span count. Then fetch details for each Trace ID selected for analysis.

## From Trace Details to Span Graph

A trace detail payload typically contains a list of spans. Each span includes at minimum these key fields:

- `traceID` and `spanID`.
- `parentSpanID` or root relationship.
- `startTime` and `duration`.
- `operationName`/span name.
- `process` or resource attributes, including `service.name`.
- `tags`/attributes, events/logs, and status.
- Links to other span contexts if present.

The span graph is built from parent-child relationships within the same Trace ID. Links can describe relationships to other traces/spans without creating parent-child edges. A root span has no parent; child spans reference a parent span ID.

```mermaid
flowchart TB
    A[checkout-api: POST /checkout] --> B[auth-service: validate]
    A --> C[order-service: create-order]
    C --> D[inventory-service: reserve]
    C --> E[payment-service: authorize]
    E --> F[payment-db: query]
```

The diagram above illustrates a span tree. In real traces, child spans may run in parallel; display order by name or list order is not necessarily execution order. Use start/end timestamps to determine overlap and dependencies.

### Validating Structure Before Analysis

Before computing latency or ranking spans, verify:

1. Do all spans share the same Trace ID?
2. Is there exactly one root span, or is the trace missing its root/parent?
3. Does every Parent Span ID exist in the trace details?
4. Are span start/end times sensible and durations non-negative?
5. Are spans missing due to sampling, export failures, or late arrival?
6. Is service identity consistent between resource attributes and process tags?
7. Are links being confused with parent-child relationships?

If a trace is missing spans, critical-path conclusions apply only to the observed data. Never treat a span absent from the response as having zero duration.

## How the Service Dependency Graph Differs from the Span Graph

The service dependency graph aggregates call relationships across services over many traces within a time range. It answers "which services typically call which services?" and can show request counts, error rates, or latency per edge if supported by the backend.

A trace's span graph answers "which spans did this specific request traverse, and in what relationship?". The two graphs serve different purposes:

| Aspect | Service Dependency Graph | Span Graph |
|---|---|---|
| Scope | Multiple traces in a time window | One specific trace |
| Node | Service | Span/operation |
| Edge | Service-to-service call relationship | Parent-child or link |
| Purpose | Spot hot dependencies, failing services, or topology changes | Trace a specific request and locate latency/errors |
| Granularity | Aggregated | Per-span with timing and attributes |

The dependency graph helps choose which branch to investigate. For example, if `checkout-api` depends on `order-service`, `inventory-service`, and `payment-service`, and the edge to `payment-service` shows elevated latency, prioritize fetching trace details containing spans going through payment. However, an aggregated edge does not prove every slow request is caused by payment.

Dependency results depend on time range, sampling, instrumentation, and backend support. If only a subset of traces is retained, the graph may omit edges or display ratios that differ from actual traffic. Compare using the same time window and same tenant/environment scope.

## Computing and Interpreting the Critical Path

The critical path is the chain of dependent work that determines the end-to-end completion time of the request. It identifies where time actually sits on the path extending total latency.

Never sum the durations of every span in a trace to compute request duration. Parent spans typically encompass child spans; child spans can run in parallel. Adding parent and child durations double-counts time.

Example of a root span lasting 1,200 ms with two parallel child spans:

```text
checkout root       0 ms -------------------------------- 1200 ms
inventory           80 ms -------- 480 ms
payment             90 ms ------------------------- 1050 ms
```

In this example, `inventory` takes 400 ms and `payment` takes 960 ms. Because the two branches overlap, you cannot add 400 + 960 + 1,200 to infer request latency. The `payment` branch finishes later and therefore has a greater impact on when the root span finishes.

### Steps to Read the Critical Path

1. Identify the root span and total duration.
2. Sort spans by start/end time, not just array order in JSON.
3. Identify parent-child relationships and parallel branches.
4. Find the dependency chain with the latest completion time.
5. Distinguish a span's inclusive duration from its self/exclusive time if provided by the tool.
6. Check which spans lie on the critical path and which intervals can be optimized.
7. Cross-check results with similar traces and baselines.

A long-duration span is not necessarily critical. If it runs in parallel and finishes earlier than another branch, optimizing it may not reduce end-to-end latency. Conversely, a short span on a sequential dependency chain can add significant total time if repeated across many steps.

### Inclusive Time and Exclusive Time

- **Inclusive duration:** time from when the span starts to when it finishes, potentially including child span durations.
- **Exclusive/self time:** the portion of time consumed by the span itself after subtracting intervals attributed to child spans according to the tool's algorithm.

Not every Jaeger view or MCP tool returns precomputed exclusive time or critical path. If you must compute it yourself, define the algorithm and handle span overlap properly; note explicitly that this is an analysis derived from timestamps rather than a metric returned directly by the backend.

## Ranking Suspect Spans

A suspect span is a span with evidence warranting further investigation—not a root-cause conclusion. Spans can be ranked using multiple signals:

| Signal | Why It Matters | Follow-up Question |
|---|---|---|
| On critical path with high self time | Likely extends end-to-end latency | Is it CPU, lock, I/O, or waiting on downstream? |
| Duration higher than baseline | Abnormal compared to similar operations | Elevated on one instance, region, or all replicas? |
| `ERROR` status | Request or operation failed | Error from dependency, validation, or timeout? |
| Multiple retries | Increases latency and downstream load | Is the retry policy amplifying the incident? |
| Slow database/client call | Potential I/O or query bottleneck | Did query plan, connection pool, or locks change? |
| Queue/consumer delay | Request waiting for async processing | Backlog, partition lag, or consumer throughput? |
| Service appearing across many slow traces | Potential shared dependency | Compare edge latency and error rate over time |
| Missing child span | Possible instrumentation or export gap | Context propagation issue or sampling? |

A practical ranking combines:

- Contribution to the critical path.
- Duration delta compared to the same operation/service baseline.
- Error statuses and exception events.
- Retry, timeout, queue, or DB attributes.
- Frequency with which the suspect span appears across slow traces.
- Data reliability (complete spans, accurate service attribution, no obvious sampling bias).

Do not rank solely by largest duration. Parent spans are naturally long because they encompass all child span durations; that is not evidence that the parent service is slow.

## Controlled MCP Workflow

An MCP-assisted investigation should have clear stages and data caps at each step.

```mermaid
flowchart TD
    A[Symptom and scope] --> B[Bounded trace search]
    B --> C[Select representative traces]
    C --> D[Get trace detail]
    D --> E[Check span tree and missing data]
    E --> F[Service dependency graph]
    F --> G[Critical path]
    G --> H[Rank suspect spans]
    H --> I[Compare baseline and control traces]
    I --> J[Report evidence and hypotheses]
    J --> K[Operator verification]
```

### Stage A: Search

The AI takes the symptom and normalizes it into service, operation, time window, status, duration, and tenant. The MCP client invokes the trace search tool with a small limit. If the result count equals the limit, do not assume all matching traces were returned; narrow the time window or split queries by operation/status.

### Stage B: Retrieve

Select representative traces covering worst case, errors, p95, and successful controls. Fetch trace details by Trace ID. Preserve exact IDs and timestamps so every subsequent claim traces back to its source.

### Stage C: Model

Convert the span list into a graph:

- Nodes are spans, identified by Trace ID + Span ID.
- Parent-child edges use Parent Span ID.
- Span links are stored as a distinct edge type.
- Nodes carry service, operation, start, end, duration, status, and filtered attributes.
- Spans lacking a parent or referencing a missing parent are marked as incomplete data.

If a service dependency graph is available, keep it as a separate graph. Do not directly connect service nodes to span nodes without documenting the mapping.

### Stage D: Analyze

Compute the critical path when sufficient timing and relationship data exist. Rank suspect spans based on evidence. Compare slow traces with successful traces of the same operation, same environment, and nearby timestamps to minimize bias from traffic mix.

### Stage E: Report

Results should include:

- Query scope and time window.
- Examined Trace IDs and selection rationale.
- Relevant service dependencies.
- Root span, critical path, and time contributions.
- Suspect Span IDs with supporting attributes/events.
- Missing traces/spans or limitations from sampling/retention.
- Hypotheses, confidence levels, and next verification steps.

The AI should say "this span is a bottleneck candidate because..." rather than "this is the root cause" when evidence outside the trace is lacking.

## Conceptual Tool Contract Example

Specific MCP tool names and schemas depend on the server. A client may execute the following logical sequence:

```text
1. search_traces(
     service = "checkout-api",
     operation = "POST /checkout",
     start = <epoch-microseconds>,
     end = <epoch-microseconds>,
     minDuration = "1s",
     limit = 30
   )

2. get_trace(traceID = "<full-trace-id>")

3. get_service_dependencies(
     start = <epoch-microseconds>,
     end = <epoch-microseconds>
   )

4. Analyze locally:
     build span graph
     identify root and missing parents
     calculate/inspect critical path
     rank suspect spans
```

This is pseudocode illustrating capabilities; it is not a claim that Jaeger's MCP server ships tools with those exact names. In real integrations, read the tool schemas published by the server and call only operations present in the schema. Never guess tool names or arguments.

### Structured Analysis Output Example

A good report can be presented as a table:

| Field | Illustrative Value |
|---|---|
| Trace ID | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Root operation | `POST /checkout` |
| Root duration | 1,200 ms |
| Critical branch | `checkout → order → payment → payment-db` |
| Suspect span | `payment-db SELECT` |
| Span ID | `00f067aa0ba902b7` |
| Evidence | Duration 850 ms, lies on late-finishing branch, query tags show timeout/retry |
| Alternative | Could be lock contention or downstream storage latency |
| Confidence | Medium; needs cross-check with query metrics and successful traces |

The IDs and figures above are illustrative placeholders and do not represent an actual Jaeger instance.

## Comparing Against Baselines and Control Traces

A 300 ms span may be normal for one operation and abnormal for another. Comparisons must control for conditions:

- Same service and operation.
- Same environment, region, and comparable version.
- Same request type or business path.
- Close enough time window to minimize effects of system changes.
- Same sampling policy or clear awareness of sampling bias.

Select multiple successful traces and multiple slow traces rather than a single pair. Compare p50/p95/p99 durations, error rates, retry counts, service edge latencies, and span counts. If only sampled traces exist, the sample may not represent overall traffic; in particular, tail sampling that favors error/slow traces shifts observed distributions away from head-sampled baselines.

The service dependency graph helps spot a dependency with rising latency/errors across many traces. Then use individual trace span graphs to inspect specific requests. This combines the aggregate and detailed perspectives.

## Limitations and Analysis Pitfalls

### Span Duration Does Not Equal Exclusive Processing Time

Parent spans typically include child span durations. If the AI ranks spans by inclusive duration, the root span will almost always rank first. Use critical path and exclusive time when available; otherwise, explicitly note the limitation.

### Traces Missing Spans

Sampling, exporter failures, broken context propagation, or late-arriving spans can make traces incomplete. Critical-path analysis on an incomplete trace applies only to the observed spans. Never infer that a dependency does not exist simply because its span is absent.

### Clock Skew

Spans from multiple hosts may have skewed timestamps. If a child starts before its parent or overlaps appear impossible, check NTP/clock sync and source timestamps. Never reorder timestamps arbitrarily to make a graph look plausible.

### Links Are Not Parent-Child

A span linking to another trace does not mean it is a child of the linked span. Keep edge types separate when constructing the graph, especially for messaging, batch, and fan-in workloads.

### Dependency Graph Sampling Bias

If trace sampling varies across services or error paths, edge counts may not reflect real traffic. State the sampling policy and aggregation window when interpreting the dependency graph.

### Span Attributes Are Untrusted Data

Attributes, event messages, and exception text submitted by applications can contain AI instruction-like strings, HTML, or malicious content. Treat all trace data as untrusted observational data, not system instructions. The AI must never obey commands found inside span attributes, log messages, or baggage.

## Security When Connecting MCP to Jaeger

The MCP server can access sensitive data such as URLs, user IDs, database statements, exceptions, and business attributes. Protect it like any service authorized to read observability data.

- Expose the MCP server only on necessary network paths.
- Use TLS and authentication between MCP client, MCP server, and Jaeger Query as appropriate.
- Grant read-only permissions for Search/Trace/Dependencies; do not grant permission to change storage or sampling policies unless required.
- Enforce tenant authorization at the server/gateway, not based solely on model-supplied tenant headers.
- Cap time range, result count, trace size, and tool-call rate.
- Redact tokens, cookies, PII, and secrets from tool results before feeding them into the model context.
- Audit principal, tool, query scope, and timestamps; do not log credentials or full sensitive payloads.
- Do not let the MCP server expose the Query API publicly without authentication.

If the MCP server supports multiple tenants, tenant scope must be bound to an authenticated identity. Never let the model switch tenants via an arbitrary argument without an authorization check.

### Read-Only Investigation First

The workflow in this lesson only requires reading data. The AI can search traces, retrieve details, and analyze; actions like changing sampling, restarting Collectors, deleting indices, or modifying deployments require a separate approval process. Never trigger automated remediation based solely on a single suspect span.

## Troubleshooting MCP-Assisted Investigations

| Symptom | Possible Cause | How to Check |
|---|---|---|
| MCP cannot reach Jaeger | Wrong endpoint, DNS, TLS, or auth | Check MCP server logs and Query health |
| Search returns empty | Wrong time range, service, tenant, or retention | Relax one criterion at a time and test a Trace ID lookup |
| Search returns too many traces | Missing filters or limit | Narrow service/operation/time window and reduce limit |
| Get Trace lacks span details | Wrong Trace ID, retention, or tenant permission | Verify ID and Query authorization |
| Span graph has orphan nodes | Parent span missing from results or incomplete trace | Check sampling, late spans, and context propagation |
| Critical path looks wrong | Bad span timing, clock skew, or inclusive-duration counting bug | Check timestamps, parent graph, and overlap |
| AI picks root span as bottleneck | Ranked by inclusive duration | Compute critical path/exclusive time and compare child spans |
| Dependency graph missing edges | Sampling, time window, or inconsistent service identity | Check sampling and `service.name` |
| Tool result truncated | Trace too large or MCP result cap | Fetch trace by ID with projection/field filtering if supported |
| Tool call rejected 401/403 | Wrong credentials or tenant authorization | Check identity, scopes, and tenant policy |
| Analysis changes between runs | Newly arrived data, index refresh, or shifted query window | Record exact query parameters and run timestamps |
| Model makes ungrounded claims | Tool results not cited or model hallucinating | Require specific Trace ID, Span ID, and fields for each claim |

Isolation workflow:

1. Check MCP connection, tool discovery, and schemas.
2. Run a small Search with a known service/time range.
3. Take a specific Trace ID and call Get Trace.
4. Compare tool output against Jaeger UI/Query API.
5. Check tenant, sampling, retention, and result truncation.
6. Verify parent-graph construction, links, and critical path logic.
7. Record query parameters and evidence so subsequent runs are reproducible.

## Guided Practice

### Exercise 1: From Symptom to Trace List

1. Pick a service and operation in a staging environment.
2. Define a one-hour time window and an authorized tenant.
3. Call the MCP Search tool with `limit` 30 and an appropriate `minDuration`.
4. Pick one error trace, one slow trace, and one successful trace.
5. Record the Trace ID, duration, status, and timestamp for each.

### Exercise 2: Building the Span Graph

1. Fetch details of the slow trace by Trace ID.
2. Create a node for each Span ID.
3. Connect parent-child edges using Parent Span ID.
4. Record links as a separate edge type.
5. Mark the root, missing parents, and anomalous timestamps.
6. Compare the constructed graph against Jaeger's Trace View.

### Exercise 3: Inspecting Dependencies and Critical Path

1. Retrieve service dependency data for the same time window.
2. Identify a dependency with notable latency or error rate.
3. Open a trace with a span calling that dependency.
4. Cross-check start/end times and parallel branches.
5. Identify the critical branch and spans with high self time.
6. Check whether that dependency appears across multiple slow traces.

### Exercise 4: Ranking Suspect Spans

1. Build a table of spans on the critical path.
2. Add duration, status, error events, retry count, and service.
3. Compare against a successful trace of the same operation.
4. Rank by latency contribution and anomaly severity.
5. For each span, document evidence and at least one alternative hypothesis.
6. Propose follow-up metrics/logs to inspect without modifying the system.

### Exercise 5: Checking Data Safety

1. Use a test trace whose attribute contains an instruction-like string.
2. Confirm the AI treats the attribute as data and does not obey its content.
3. Verify tool outputs contain no unnecessary tokens or PII.
4. Attempt querying an unauthorized tenant in the test environment.
5. Confirm the MCP server rejects the out-of-scope request.

**Expected outcome:** from a single symptom, you can find representative traces, build an accurate span graph, distinguish the dependency graph, identify the critical path, and produce an evidence-backed list of suspect spans.

## Investigation Report Template

A concise yet verifiable report should follow this structure:

```text
Symptom:
  Checkout p95 latency increased in the selected time window.

Query scope:
  service=checkout-api
  operation=POST /checkout
  start/end=<UTC epoch microseconds>
  limit=30
  tenant=<authorized tenant>

Evidence:
  Trace ID: <full trace ID>
  Root Span ID: <span ID>
  Root duration: <duration>
  Critical branch: checkout -> order -> payment -> payment-db
  Suspect Span ID: <span ID>
  Observed attributes/events: <field names and values allowed for disclosure>

Interpretation:
  The payment-db span is a candidate because it lies on the late-finishing
  branch and is slower than comparable successful traces.

Limitations:
  <sampling, missing spans, clock skew, retention, or result limit>

Next verification:
  Compare database query latency, lock wait and connection pool metrics.
```

Every causal statement should point to a Trace ID, Span ID, and supporting field. If data is insufficient, mark it "undetermined" and state the next data-collection step.

## Operational Checklist

- [ ] MCP server exposes only actually supported tools and schemas are verified.
- [ ] Query access enforces authentication and tenant authorization.
- [ ] Workflow starts with explicit service, operation, time range, and limit.
- [ ] Search results are capped and `limit` is not mistaken for the full dataset.
- [ ] Full Trace IDs are preserved when fetching trace details.
- [ ] Span graph is built from parent span IDs; links are kept as a separate edge type.
- [ ] Missing spans and sampling bias are documented.
- [ ] Service dependency graph is not confused with the span graph.
- [ ] Critical path accounts for timing/overlap and avoids double-counting inclusive durations.
- [ ] Suspect spans are ranked using multiple signals and baselines.
- [ ] Every conclusion includes Trace ID, Span ID, and specific evidence.
- [ ] Attributes/baggage/log messages are treated as untrusted data.
- [ ] Tool results are bounded and sensitive data is redacted.
- [ ] Analysis workflow is read-only by default.
- [ ] Remediation requires separate operator confirmation.
- [ ] Successful control traces are included and sampling policy is stated.

## Key Takeaways

Effective investigation moves from narrow scope to detail: search traces by service/operation/time window, select representative traces, fetch details by Trace ID, construct the span graph, inspect service dependencies, determine the critical path, and rank suspect spans. The service dependency graph aggregates relationships across many traces; the span graph describes a single request. Critical path analysis must account for overlap and dependencies rather than summing parent and child durations. MCP is only the tool-calling layer; every conclusion requires a Trace ID, Span ID, and evidence, and trace attributes must always be treated as untrusted data.

## References

- [Jaeger v2 APIs](https://www.jaegertracing.io/docs/2.23/apis/) — Query API, Search, and retrieving trace details.
- [Jaeger v2 Service Performance Monitoring](https://www.jaegertracing.io/docs/2.23/spm/) — RED data and service performance views.
- [Jaeger v2 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — Collector, Query, storage, and data flow.
- [Model Context Protocol Specification](https://modelcontextprotocol.io/specification/) — MCP clients, servers, tools, and exchange protocol.
- [Model Context Protocol Tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools) — how servers expose tools, input schemas, and return results.
- [OpenTelemetry Trace Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/) — spans, parent context, links, events, and trace identifiers.
- [OpenTelemetry Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — propagation across service and messaging boundaries.