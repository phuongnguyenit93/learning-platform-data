# Reading the Timeline and Parent-Child Relationships of Spans

The checkout dashboard shows p95 latency rising from 320 ms to 1.8 s. A trace opened in Grafana Tempo has a duration of 1.84 s. The timeline displays gateway, checkout, inventory, database, and payment. The on-call engineer sees the database span lasted only 70 ms, yet still doesn't know why the request took nearly two seconds. Looking only for the span with the largest duration may lead to investigating the wrong operation; reading the **position, length, parent-child relationships, and overlap** of spans lets you follow the execution path and pinpoint which segment dominates latency.

A **trace** shows which components a logical operation traverses. A **span** records a specific operation. Grafana's trace view places spans on a time axis and renders parent-child relationships, helping viewers recognize sequence, wait time, parallel work, and failing branches. The goal of this lesson is to read that structure, distinguish a single span's duration from the whole trace's duration, and use that information to investigate incidents.

This lesson belongs to the **Trace Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module teaches how to design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents. This content focuses on **span timelines and parent-child relationships**, especially in Grafana Explore/Tempo.

After this lesson, you will be able to:

- Explain Trace ID, Span ID, root span, parent span, child span, span link, and span event.
- Read a waterfall/timeline: start position, duration, wait gaps, overlap, and execution branches.
- Distinguish span duration, trace duration, and critical path.
- Recognize a trace fragment when a parent/root span is missing, or spans are sampled or incompletely exported.
- Read span name, kind, status, resource attributes, span attributes, events, and links.
- Use Trace view, minimap, span filters, and node graph in Grafana.
- Write TraceQL to find traces with errors, high latency, specific services/operations, and descendant/child relationships.
- Combine traces with metrics, logs, and annotations to verify hypotheses.
- Complete the lab exercise on reading waterfalls and identifying branches affecting end-to-end latency.

## 1. Trace and Span: Two Concepts to Understand Before Reading a Timeline

### 1.1. A Trace Describes an Operation Across the System

A distributed trace is a collection of spans related to the same logical operation. An operation can cross multiple processes, services, and network boundaries, for example:

```text
Client
  → API gateway
  → checkout
      → inventory
          → database
      → payment
  → response
```

Spans in the same trace share a **Trace ID**. Each span has its own **Span ID**. Using Span ID and Parent Span ID, the tracing backend reconstructs parent-child relationships. Trace view is a presentation of the collected spans; a trace is not necessarily a single monolithic object sent all at once by the application to the backend.

### 1.2. A Span Records One Operation

A span represents one instrumented unit of work, for example:

- An HTTP server receiving and handling a request.
- An HTTP client calling another service.
- A database query.
- A data validation step.
- A message being published or consumed.
- A background task or a stage in a workflow.

A span typically contains:

| Component | Meaning When Reading a Trace |
| --- | --- |
| Trace ID | Groups the span into the right distributed trace |
| Span ID | Identifies the current span |
| Parent Span ID | Identifies the span that directly caused this span; empty for root |
| Name | Operation name, e.g., `GET /api/orders/{id}` |
| Kind | Role such as server, client, producer, consumer, internal |
| Start timestamp | When the operation started |
| End timestamp | When the operation ended |
| Duration | End minus Start |
| Status | Unset, Ok, or Error per tracing data |
| Attributes | Operation properties, e.g., HTTP method/status or database system |
| Events | Milestones occurring within the span's lifetime |
| Links | References to other spans with causal relationships |
| Resource | Entity emitting the span, e.g., service, process, container, or host |

A span only describes what instrumentation observed. It does not control the operation, prove root cause by itself, or guarantee every sub-operation was recorded.

### 1.3. Root Span and Trace Duration

The **root span** is a span with no parent. In a complete trace generated under the standard OpenTelemetry model, the root span is the common ancestor of all other spans.

However, collected data can miss the root due to sampling, data loss, query limits, or delayed export. A span whose Parent Span ID points to a span missing from the results indicates a trace fragment; do not reclassify it as the root simply because its parent is absent from the screen.

Distinguish two quantities:

\[
\text{Span duration}=\text{Span end}-\text{Span start}
\]

\[
\text{Trace duration}=\max(\text{span end})-\min(\text{span start})
\]

In TraceQL, `span:duration` measures a single span; `trace:duration` measures the span envelope covering the spans in the trace. The two values can differ, especially when traces are asynchronous, missing the root, or have spans extending beyond the root's interval.

### 1.4. Trace ID and Span ID Example

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736

Span:
  service.name = checkout
  name         = POST /api/orders
  span_id      = 00f067aa0ba902b7
  parent_id    = [none]

Child span:
  service.name = inventory
  name         = GET /stock/{sku}
  span_id      = 00f067aa0ba902b8
  parent_id    = 00f067aa0ba902b7
```

Both spans share the same Trace ID while having distinct Span IDs. The child's Parent ID equals the parent's Span ID. From this relationship, Grafana can display the child indented beneath the parent.

## 2. Parent-Child Relationships: How to Read the Execution Tree

### 2.1. Parent-Child Expresses a Direct Relationship

A span has **at most one parent** and can have multiple children. The parent-child relationship is recorded on the child span via Parent Span ID:

- Parent and child share the same Trace ID.
- The child has a new Span ID.
- The child's Parent Span ID points to the parent's Span ID.
- The parent does not hold a complete list of its children; consumers must assemble the received spans.

Example diagram:

```mermaid
flowchart TD
    A["gateway: HTTP server span<br/>root"] --> B["checkout: HTTP server"]
    B --> C["checkout: validate order"]
    B --> D["checkout: reserve inventory"]
    D --> E["inventory: HTTP server"]
    E --> F["inventory: database query"]
    B --> G["checkout: authorize payment"]
```

Gateway is the root in this example. Checkout creates child spans; the inventory branch continues through the inventory service and database. Each branch represents an operation, not a log line.

### 2.2. The Relationship Tree Is Not a Simple Sequential Timeline

Displaying by parent-child tree helps reveal structure, but it does not mean every child runs sequentially from top to bottom. Two children of checkout can run in parallel:

```text
checkout
  ├─ reserve inventory ──────────────┐
  └─ authorize payment ──────────────┤
                                     └─ checkout aggregates result
```

If two spans overlap in time, that may be valid concurrency. Do not sum durations of parallel branches to infer request duration.

### 2.3. Span Links Are Not Parent-Child

A span can have **links** to one or more other spans. Links express causal relationships that do not fit the single-parent model:

- A consumer processing a batch of messages can link to multiple producer spans.
- An async task can start a new trace while keeping a link back to the span that created the job.
- A workflow can link independent traces by business correlation.

A link does not automatically put two spans into the same Trace ID, does not replace Parent Span ID, and does not create a child branch in the tree. Grafana can display links in span details; open the link to understand the additional relationship.

### 2.4. Temporal Order Can Differ from Causal Order

Parent-child describes which operation directly caused another. Timestamps describe the observed time interval. With async work, a child can finish after its parent ends; with clock skew across hosts, a remote child can appear to start before its parent.

Therefore:

- Use Parent Span ID/links to understand causal structure.
- Use timestamps to read observed time intervals.
- Do not infer invalid relationships solely from bar position.
- Check clock synchronization and instrumentation when time ordering looks abnormal.

## 3. Reading the Timeline (Waterfall) in Grafana

### 3.1. What Does a Span Bar Represent?

In Trace view, each row is a span. The span's duration bar is positioned by its start time relative to the start of the trace, with width proportional to duration:

- **Left/right position:** whether the span started earlier or later.
- **Bar length:** how long the span lasted.
- **Indentation:** parent-child hierarchy.
- **Service/operation name:** component and work being performed.
- **Color/status:** span status according to data and UI theme/version.

A simplified illustration:

```text
Time from 0 ms to 420 ms  ────────────────────────────────────────>

gateway     [======================================================] 420 ms
  checkout    [==================================================]   388 ms
    validate  [=====]                                                35 ms
    inventory      [====================]                           140 ms
      database        [=======]                                      50 ms
    payment                           [===================]          150 ms
```

The bars illustrate relative position and length. A child bar can start after its parent; multiple siblings can overlap. Do not read indentation as if it were a time scale.

### 3.2. Minimap Helps See the Big Picture and Zoom In

The **Minimap** displays a thumbnail of the entire timeline. Drag a selection on the minimap to zoom into a smaller window; the main timeline updates to the selected region. Once zoomed in, use Reset selection to return to the full trace.

Use the minimap when:

- A trace has hundreds or thousands of spans.
- Many very short operations sit close together.
- You need to inspect a small interval around an error event.
- You want to compare a span's position against the whole request.

Zooming only changes the timeline view; it does not modify underlying span data.

### 3.3. Reading in Order from Root to the Branch Under Investigation

Quick reading workflow:

1. Check the header: trace ID, root span name, trace duration, and metadata.
2. Identify the root span and overall request timespan.
3. Expand children to see subsequent services/operations.
4. Look for spans with long duration, Error status, or exception events.
5. Compare start/end positions and overlapping spans.
6. Select a span to open details; inspect attributes, events, and links.
7. Trace up to parents and down to children to understand the operation's context.
8. Cross-check critical path and metrics/logs before concluding.

Do not start by simply sorting spans by largest duration. A long span might run in parallel on a branch that does not govern completion time; a shorter span on the critical path may create a significant bottleneck.

### 3.4. A Timeline Reading Example

Hypothetical checkout trace metrics:

| Span | Relative Start | Duration | Relationship |
| --- | ---: | ---: | --- |
| gateway HTTP server | 0 ms | 420 ms | Root |
| checkout HTTP server | 12 ms | 388 ms | Child gateway |
| validate order | 20 ms | 35 ms | Child checkout |
| inventory client | 65 ms | 140 ms | Child checkout |
| inventory server | 72 ms | 128 ms | Child inventory client |
| database query | 100 ms | 50 ms | Child inventory server |
| payment client | 150 ms | 150 ms | Child checkout |

In this example:

- The 50 ms database query sits inside the 128 ms inventory server span; not all 128 ms is database time.
- Inventory and payment start at different times; if they overlap, checkout may wait on whichever branch finishes later.
- Gateway takes 420 ms and checkout takes 388 ms; the difference may be gateway overhead/response handling, though instrumentation must be checked before attributing cause.
- Trace duration is 420 ms in this example because the span envelope runs from 0 to 420 ms.

Numbers are hypothetical for learning purposes and do not represent a real system.

## 4. Duration, Overlap, and Critical Path

### 4.1. Span Duration Is Not Request Duration

A trace contains many spans; the sum of span durations can exceed the whole trace duration because spans overlap or nest. For instance, two concurrent branches each taking 300 ms can finish in around 320 ms if they start near the same time:

```text
time ───────────────────────────────────────────────>
parent request [==================================] 320 ms
inventory         [===============================] 300 ms
payment           [===============================] 300 ms
```

The sum 300 + 300 = 600 ms is not end-to-end latency. The user waits until the last required branch completes, not for the combined CPU-time sum of all branches.

### 4.2. Inclusive and Exclusive Time

When reading a span tree, distinguish:

- **Inclusive duration:** the entire span lifetime, which may include execution time of child operations.
- **Exclusive/self time:** the portion of a span's time not covered by child spans under a specific calculation method.

Not every Trace view displays an exclusive time column. If Grafana/Tempo does not provide this metric, do not naively compute `parent duration - sum(child durations)` and call it self time, because children may overlap, nest, fail to cover the parent completely, or experience clock skew.

Example:

| Span | Inclusive Duration | Children |
| --- | ---: | --- |
| checkout | 388 ms | validate 35 ms, inventory 140 ms, payment 150 ms |

The sum of child durations is 325 ms, yet you cannot assert checkout self time = 63 ms without knowing whether children ran concurrently or overlapped and whether they covered non-overlapping intervals.

### 4.3. Critical Path

The **critical path** is the chain of dependent work that determines the trace's end-to-end completion time. Spans off the critical path may still matter for resources or errors, but they do not necessarily increase final latency if they are not on the governing completion path.

In current Grafana Trace view, span duration bars can highlight segments belonging to the critical path in a darker color. This highlight is based on the **CRISP (Critical Path for Service Performance)** algorithm. Viewers can toggle **Show critical path only** in Span filters to focus on spans affecting end-to-end latency.

Do not equate:

- The span with the largest duration.
- A span with Error status.
- A span on the critical path.

The longest span may run in parallel without governing finish time. A very short error span can still fail the request. Critical path informs impact on completion time, not complete proof of business severity or error root cause.

### 4.4. Analyzing a Slow Branch

Suppose a trace lasts 1.84 s, with branches:

| Branch | Duration | Observation |
| --- | ---: | --- |
| validate | 25 ms | Fast |
| inventory | 1.62 s | Client call waited long |
| payment | 240 ms | Ran in parallel |
| database in inventory | 1.48 s | Long child span on completion path |

Reasonable investigation:

1. Inspect the inventory client span: kind, status, peer service, timeout/retry attributes.
2. Open the child inventory server span to confirm time at the target service.
3. Open the database span to check operation, query tags, and duration.
4. Cross-check logs in the same time range and trace ID.
5. Check database/connection pool/queue metrics to verify scope.

Do not conclude the database is the root cause from the span name or duration alone. The span can include connection acquisition, network wait, retries, or middleware time.

## 5. Reading Span Details: Status, Attributes, Events, and Links

Selecting a row in the timeline opens **Span details**. This is where you check concrete evidence instead of relying solely on bar colors or lengths.

### 5.1. Span Name and Kind

A span name should describe a meaningful **operation category**, such as `GET /api/orders/{id}` or `SELECT orders`, not an individual request instance. Unique IDs, order IDs, or customer IDs belong in attributes if data policy permits, rather than inside span names where they inflate cardinality.

Span kind indicates the operation's role:

| Kind | Common Meaning | Example |
| --- | --- | --- |
| Server | Receives and handles a request from a caller | HTTP server receiving checkout request |
| Client | Calls an external dependency | checkout calling inventory |
| Producer | Sends a message/task | publishing an event to a queue |
| Consumer | Receives/processes a message/task | worker consuming an event |
| Internal | Internal operation within a process | validate, serialize, calculate price |
| Unspecified | Not specifically classified | instrumentation did not assign a kind |

A client/server span pair across two services typically describes both ends of one network call. Do not add both durations as twice the latency the user waited; they usually represent two views of the same request hop.

### 5.2. Span Status

OpenTelemetry defines span statuses as:

- **Unset:** no explicit status set.
- **Ok:** operation explicitly marked successful.
- **Error:** operation marked as failed.

Error status is an important signal, though not every failure is automatically marked consistently. A span with HTTP 500 and status Unset may mean instrumentation did not map the status; an Error status may represent a business error or transport error depending on the application.

Read status together with:

- HTTP/RPC status codes.
- Exception events.
- Error type/message attributes.
- Span name/kind.
- Parent and child spans.

Do not conclude the entire request failed just because one child span is Error; check retries/fallbacks and the root/server span status.

### 5.3. Span Attributes and Resource Attributes

**Span attributes** describe a specific operation, for example:

```text
http.request.method = POST
http.response.status_code = 504
server.address = inventory.internal
db.system = postgresql
db.operation.name = SELECT
```

**Resource attributes** describe the entity emitting spans, for example:

```text
service.name = checkout
service.version = 2.4.1
deployment.environment.name = production
service.namespace = ecommerce
```

Distinguish the two groups:

| Question | Where to Look |
| --- | --- |
| Which HTTP method did this span call? | Span attributes |
| What code did the response return? | Span attributes |
| Which service emitted the span? | Resource attributes |
| Which version was running? | Resource attributes |
| Which host/container/namespace created the span? | Resource attributes |

Attribute names may vary across instrumentation or semantic convention versions. Inspect actual span attributes before writing TraceQL instead of assuming every system records identical keys.

### 5.4. Events: Milestones Inside a Span

A **span event** is a timestamped occurrence within a span's lifecycle, for example:

- `exception` when an exception is recorded.
- `message` or an internal checkpoint.
- A timestamp when a retry starts.
- A notable business event.

An event is not a child span and has no separate duration in the basic event model. It marks **a point in time** and can carry descriptive attributes.

Example:

```text
Span: inventory lookup (1.62 s)
  0 ms     start
  810 ms   event: retry scheduled
  1,400 ms event: exception
  1,620 ms end
```

If an exception event appears near the end of a span, it suggests when the error was recorded; inspect event attributes and logs for the exact exception.

### 5.5. Links in Span Details

Links can point to spans in the same trace or another trace. They are useful for message queues, batch jobs, fan-in/fan-out, and async flows. When seeing a link:

1. Check the target Trace ID and Span ID.
2. Read the link's attributes if present.
3. Determine whether the link represents a producer, consumer, or business relationship.
4. Open the target trace in the right data source/tenant.

Do not interpret a link as a child span; a link adds a relationship to a broader causal graph.

## 6. Trace View in Grafana Explore

### 6.1. Opening a Specific Trace

In Grafana:

1. Select **Explore** from the menu.
2. Choose the Tempo data source for the right environment/tenant.
3. Use **Search** to filter by service, span name, status, duration, or tags; or open the **TraceQL** tab to write a query.
4. Select a trace from the results to open Trace view.
5. You can look up directly by Trace ID in the TraceQL editor if the ID is already known.

The Search query builder is well suited for exploration and quick filters. The TraceQL editor fits when structural operators, aggregations, or more complex expressions are needed.

### 6.2. Main Areas of Trace View

| UI Area | Content | How to Use |
| --- | --- | --- |
| Header | Root span name, Trace ID, and metadata | Confirm the right trace |
| Search inside trace | Find/highlight spans by text | Find service, operation, or tag |
| Minimap | Thumbnail timeline | Zoom into the interval to investigate |
| Timeline | Span rows, service, operation, duration bars | Read relationships and timing |
| Span details | Attributes, resource attributes, events, links | Verify evidence |
| Span filters | Filter service, span name, duration, tags, status | Narrow down large traces |
| Node graph | Graph of spans/relationships if data source returns matching structure | View connections visually |

### 6.3. Selecting a Span and Opening Details

Click anywhere on a span row to open details. Read in order:

1. Service and operation name.
2. Span kind, status, and duration.
3. Parent/child context in the timeline.
4. Span attributes and resource attributes.
5. Events, especially exceptions.
6. Links to other spans.
7. Links to logs/metrics if configured.

Do not rely solely on bar color. Status, attributes, and events are the data that must be cross-checked to explain why a span is slow or failed.

### 6.4. Span Filters

The **Filters** bar above the timeline lets you filter displayed spans. Common filter types include:

- Service name.
- Span name.
- Duration with units ns, us, ms, s, m, h.
- Status: ok, error, unset.
- Kind: server, client, producer, consumer, internal.
- Tags, process tags, or log fields present in the trace.
- Text search.

You can toggle **Show matches only** to hide non-matching spans. Keeping Show all spans displays the full tree and highlights matching spans. When a trace has thousands of spans, filters help focus, though you should toggle all spans back on to check context before concluding.

### 6.5. Quick Filters

Some Grafana versions provide quick filters:

| Quick Filter | Meaning |
| --- | --- |
| Errors | Selects spans with Error status |
| High latency | Selects the slowest group of spans in the trace by the UI's percentile threshold |
| Critical path | Highlights spans belonging to the critical path |

The High latency quick filter may use the trace's p90 threshold rather than a fixed SLO latency threshold. Check the UI/version description before using it as a pass/fail criterion.

### 6.6. Node Graph and Service Graph Differ

A **trace's node graph** displays spans or span relationships within the current trace if the data source returns the proper format and the feature is enabled.

A **service graph** aggregates relationships across services and typically presents RED metrics (request rate, error rate, duration) across many spans. It helps reveal which dependencies have high error rates or latency broadly.

Do not confuse a single trace's node graph with a system-wide service graph. One trace alone may not provide enough data to evaluate global dependency health.

## 7. TraceQL: Finding Traces by Spans and Relationships

TraceQL is Tempo's query language. Queries select spansets within each trace and can then filter further via pipelines. Expressions inside curly braces `{}` select spans matching conditions; spanset operators combine multiple span groups.

### 7.1. Finding Traces with Error Spans

```traceql
{ resource.service.name = "checkout" && status = error }
```

This query finds traces containing an Error span emitted by the checkout service. If no results appear, check the actual resource attribute and whether status is instrumented.

### 7.2. Finding Traces with High Overall Trace Duration

```traceql
{ trace:duration > 1s }
```

`trace:duration` measures the overall span envelope of the trace. Use it to find requests with high end-to-end duration.

### 7.3. Finding Long Individual Spans

```traceql
{ span:duration > 500ms && span:kind = client }
```

This query selects client spans longer than 500 ms. This is span duration, not the latency of the entire trace.

### 7.4. Finding HTTP 5xx

```traceql
{ resource.service.name = "checkout" && span.http.status_code >= 500 }
```

HTTP attributes can differ by instrumentation/semantic conventions. Check Span details to verify key, numeric/string type, and scope before using the query in dashboards.

### 7.5. Finding a Specific Operation

```traceql
{ resource.service.name = "checkout" && name = "POST /api/orders" }
```

Specify both service and operation name to avoid matching an identically named span in another service.

### 7.6. Finding Error Descendants Under Checkout

```traceql
{ resource.service.name = "checkout" } >> { status = error }
```

The `>>` operator finds spans on the right that are **descendants** of spans on the left. Structural operators in TraceQL return the matching spans on the right side; keep this in mind when reading results.

### 7.7. Finding Direct Children

```traceql
{ resource.service.name = "checkout" } > { span.db.system = "postgresql" }
```

The `>` operator finds spans on the right that are **direct children** of spans on the left. If the database span sits deeper than one level (e.g., through a repository/client span), this query will not match; use `>>` when you want all descendants.

### 7.8. Finding Traces with Both an HTTP Operation and a Database Span

```traceql
{ resource.service.name = "checkout" && name = "POST /api/orders" }
&&
{ span.db.system = "postgresql" }
```

Two spansets can match two different spans within the same trace. This differs from placing both conditions inside a single `{}` pair, where all conditions must hold on the same span.

### 7.9. Finding Exception Events

```traceql
{ event.exception.message != nil }
```

This query finds spans containing an exception message event attribute. If instrumentation uses another key, inspect event details and adjust.

### 7.10. Finding a Trace by Trace ID

```traceql
{ trace:id = "4bf92f3577b34da6a3ce929d0e0e4736" }
```

This is an example of finding a known trace. You can enter the Trace ID directly in the TraceQL editor; ensure the right Tempo data source and a time range covering when the trace was ingested are selected.

### 7.11. Common Structural Operators

| Operator | Meaning | Result |
| --- | --- | --- |
| `>>` | Descendant | Right-hand spans are descendants of left-hand spans |
| `<<` | Ancestor | Right-hand spans are ancestors of left-hand spans |
| `>` | Child | Right-hand spans are direct children |
| `<` | Parent | Right-hand spans are direct parents |
| `~` | Sibling | Right-hand spans have at least one sibling matching left-hand side |
| `&&` | Logical AND across spansets | Both condition groups have matches in the trace |
| `||` | Logical OR across spansets | One of the condition groups has a match |

The `&>>`, `&<<`, `&>`, `&<`, and `&~` operators are union structural operators returning matching spans from both sides. Negated operators like `!>>` and `!<` may be marked experimental and can produce false positives; do not use them as production logic without verifying on your deployed Tempo version.

### 7.12. Search Builder or TraceQL Editor?

| Tool | When to Use |
| --- | --- |
| Search query builder | Quick exploration by service, span name, status, duration, and tags without memorizing syntax |
| TraceQL editor | Queries with structural operators, multiple spansets, aggregations, or pipelines |
| Trace ID lookup | Open a trace with a known ID to read its timeline |

Search builder generates TraceQL behind the selections. You can view the generated query and switch to the editor to refine it. All queries are bounded by the selected time range and Tempo data source permissions.

### 7.13. TraceQL Returning Results Does Not Mean the Newest Traces

Tempo search may return the first matching results during parallel search rather than strictly the newest traces. When investigating an active incident, check the time range and result order; if your version supports the `most_recent=true` query hint, you can use it per Tempo documentation while evaluating query cost before applying.

## 8. Using the Traces Visualization in Dashboards

### 8.1. A Traces Panel Displays One Trace Traversal

Grafana includes the **Traces** visualization to embed a trace inside a dashboard. This visualization renders a single trace traversal based on a Trace ID from TraceQL or a dashboard variable. It fits when pinning a specific trace to an investigation dashboard.

Dashboard variable example:

```text
Variable name: traceId
Type: Custom
Value: [Trace ID selected/entered by user]
```

The panel query can reference the Trace ID variable:

```traceql
${traceId}
```

The dashboard variable name and interpolation syntax must match the panel configuration. Do not treat a fixed Trace ID as an overview dashboard; a trace panel is a deep view into one request.

### 8.2. TraceQL Results Table and Trace Panel

An investigation dashboard can combine:

| Panel | Purpose |
| --- | --- |
| Table from TraceQL | List traces matching error/latency conditions |
| Traces visualization | Display the waterfall of the trace selected via Trace ID |
| Time series metrics | Compare traffic, error rate, and latency around the event |
| Logs panel | View logs by service/time/trace ID |

A data link from the results table can pass the `traceID` field into the `traceId` dashboard variable, and the Traces panel uses that variable to render the selected trace. Verify the actual field name in query results and test the link after saving the dashboard.

### 8.3. Panel Filters and Initial State

Span filters options in the Traces visualization can set an initial filter state, for example:

```text
service.name = checkout
duration > 100ms
status = error
```

Filters help open traces in a focused state, but the dashboard description should clearly state that spans are being filtered. When the full parent-child hierarchy is needed, viewers must be able to toggle Show all spans or clear filters.

### 8.4. Do Not Use a Traces Panel in Place of a Service Graph

The Traces panel displays one trace traversal. Service graphs or RED dashboards aggregate many traces to observe dependency health, request rate, error rate, and duration per service. Match the visualization to the question:

- "Where did this request go?" → Traces panel/Trace view.
- "Which service had many errors in the last 15 minutes?" → RED metrics/service graph.
- "Which traces have error spans from inventory?" → TraceQL Table/Search.

## 9. From Timeline to Logs, Metrics, and Annotations

### 9.1. Trace → Logs

When a span is long or has Error status, the **Logs for this span** link can open Loki in Explore with a matching query/time window if Tempo Trace to logs is configured. Cross-check:

- Span start/end timestamps.
- Trace ID and Span ID.
- Service name, namespace, environment.
- Log timestamp and event message.
- Retry/timeout/error fields.

If the link only filters by time, results may contain logs from other requests. Check Trace ID/Span ID filters and tag mappings before attributing logs to that trace.

### 9.2. Metrics → Trace

Prometheus exemplars can attach a Trace ID to a metric point. When the data source and exemplars are configured, on-call engineers can open a trace from a spike on a Time series. This is metric-to-trace linking without needing to make Trace ID a high-cardinality Prometheus label.

### 9.3. Trace → Metrics

Trace-to-metrics links can open metric queries around the selected service/span. Use them to check whether a slow span coincides with:

- Increased request rate.
- Increased error rate.
- Saturation of CPU, memory, or connection pools.
- Queue depth or database latency.

A single trace helps form hypotheses; aggregated metrics verify scope and trends.

### 9.4. Annotations and Deploy Markers

Placing deploy/rollback/maintenance annotations on metric dashboards beside trace timelines or investigation links helps compare change timestamps. An annotation is a **context marker**, not proof that a deploy caused the error. Cross-check multiple traces, logs, metrics, and rollout timing before concluding.

## 10. Trace Quality: When the Span Tree Is Incomplete or Timing Looks Unusual

### 10.1. Trace Fragments and Missing Spans

Trace view can only show spans that Tempo received, stored, and returned. A trace may miss:

- The root span.
- A referenced parent span.
- A child span or an entire branch.
- Events/attributes due to instrumentation/export limits.
- Spans in a service due to sampling or exporter errors.

Common causes:

1. Sampling did not select all spans/traces.
2. Collector or exporter dropped spans, queues filled up, or sends failed.
3. Backend enforced trace size, span count, or payload limits.
4. Retention deleted part of the data.
5. The trace is still in progress; some spans have not finished or been exported.
6. The query/time range returned only partial data.

A child span having a Parent Span ID whose parent is absent from results is evidence of a trace fragment. Conversely, seeing every parent does not prove a trace is complete: spans do not contain a list of all expected children.

### 10.2. Propagation and Export Are Two Separate Things

A service may propagate a valid SpanContext downstream while failing to export its own spans completely. Downstream still creates spans with the same Trace ID and a Parent Span ID pointing to a span absent from Tempo. Therefore:

- Having the same Trace ID does not prove all spans were stored.
- A missing parent ID does not necessarily mean Grafana built the tree incorrectly.
- Check propagation, SDK sampling, exporters, and Collectors.

### 10.3. Clock Skew Between Hosts

Spans across multiple processes may use system clocks that are out of sync. A remote child may appear to start before its parent or finish after its parent. When seeing anomalies:

- Check NTP/clock synchronization on nodes.
- Compare timestamps with logs and metrics on the same host.
- Treat it as a time-observation artifact until proven otherwise.
- Never alter timestamps by changing Parent Span IDs or reordering spans.

Parent-child relationships come from IDs; timeline positions come from timestamps. These two layers of information complement each other.

### 10.4. Overly Long Spans or Trace Duration Differing from Root Duration

If an async span continues after the root ends, or a span has timestamps outside the root, trace duration across the envelope of all spans can exceed root duration. Determine:

- Is this an async operation linked into the trace?
- Was the span created from a remote clock?
- Did the root end prematurely due to instrumentation?
- Does the query include spans from multiple operations in the same trace?
- Is the trace fragmented or carrying bad timestamp data?

Do not treat root duration as an absolute benchmark if the trace has spans outside the root; verify against your use case's end-to-end definition.

### 10.5. Error Status Not Recorded or Recorded Inaccurately

If HTTP status is 500 while span status is Unset:

- Check whether instrumentation maps status codes to span status.
- Check semantic conventions and SDK version.
- Inspect exception events or separate status attributes.

If span status is Error yet the request succeeded due to retries:

- Inspect the root/server span.
- Inspect attempt spans and retry events.
- Check the final span and actual response.

Do not treat one Error span as a whole-request failure, nor assume an Unset root guarantees the request succeeded.

### 10.6. Too Few or Too Many Spans Instrumented

**Missing spans:** database/client calls are invisible, making wait segments impossible to pinpoint; instrument key boundaries.

**Too many spans:** traces become huge, hard to read, and costly to ingest/store/query. Focus on meaningful boundaries and avoid creating spans for every small function that adds no investigative value.

**High-cardinality span names:** do not embed request IDs, user IDs, order IDs, or dynamic values in span names. Use stable operation names and selective attributes.

**Missing resource attributes:** hard to filter by service/version/environment; standardize resource attributes per appropriate conventions.

### 10.7. Sampling and Non-Representative Traces

If trace sampling stores only a fraction of requests, a single trace may not represent overall traffic. During investigation:

- Check the sampling policy and sample rate.
- Use aggregated metrics to assess impact scope.
- Do not use one successful trace to deny a rising error rate.
- Do not use one failing trace to conclude all requests are failing.

Traces provide detailed evidence for recorded operations; metrics provide the aggregate picture.

### 10.8. Sensitive Data in Attributes

Span attributes can contain URLs, queries, user metadata, or payloads. Before placing traces on shared dashboards:

- Do not record secrets, access tokens, passwords, or session cookies.
- Minimize or mask PII/customer identifiers per policy.
- Restrict URLs/queries containing personal data.
- Protect access to Tempo and related links.
- Set retention appropriate for operational and data requirements.

## 11. Troubleshooting Timeline Reading Issues

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Explore returns no traces | Wrong time range, data source, or trace not yet ingested | Try a broad query `{}` in a recent window and verify UID/tenant |
| Trace ID opens but has only one span | Sampling, export drop, trace fragment, or minimal instrumentation | Check parent ID, collector logs, and sampling |
| All spans appear at the same level with no indentation | Missing/wrong Parent Span ID or mismatched Trace IDs | Inspect `traceID`/`spanID`/`parentSpanID` in payload |
| Node graph not shown | Node graph disabled or trace lacks parent-child IDs | Check data source settings and span identifiers |
| Child starts before parent | Clock skew or bad timestamp instrumentation | Check clock sync and per-host timestamps |
| Child finishes after parent | Async work, clock skew, or root ended early | Check operation semantics and instrumentation |
| Trace duration differs from root duration | Span outside root interval or trace fragment | Compare min start/max end of all spans against root |
| Long span with no visible children | Operation waiting on network/queue or uninstrumented/unexported children | Check attributes, events, logs, and propagation |
| Many short spans but long trace | Uninstrumented gaps/waits, async delays, or missing spans | Check gaps on timeline and logs |
| Span status Error but request succeeded | Retry/fallback or wrong status mapping | Inspect root span, attempts, and final response |
| HTTP 5xx but status Unset | SDK/instrumentation did not map status | Read status code attributes and check instrumentation |
| Span name changes per request | Dynamic ID put in name | Standardize operation name, move ID to proper attribute |
| Trace has too many spans | Over-instrumentation or large batch/fan-out | Use filters, check child count, evaluate sampling/instrumentation |
| TraceQL filters wrong service | Used span attribute instead of resource attribute or vice versa | Verify scope and real field in Span details |
| Query `>` misses DB span | DB span is not a direct child | Use `>>` if descendants are wanted, inspect actual tree |
| Query `>>` returns unexpected spans | Left-side selector too broad or structural semantics misunderstood | Narrow service/name and remember results come from right side |
| Query duration disagrees with dashboard latency | Used span duration instead of trace duration or vice versa | Compare `span:duration` and `trace:duration` |
| Newest traces not appearing | Tempo search returns first N matches, not necessarily newest | Narrow time range or use `most_recent` hint if supported |
| High latency filter marks too many spans | Quick filter uses in-trace percentile, not SLO | Read UI threshold and use explicit TraceQL duration threshold |
| Critical path highlight differs from longest span | Critical path considers dependency chains, not duration alone | Read dependent span chain and overlap |
| Span events not showing | Instrumentation did not record events or query/payload truncated | Check span payload and SDK instrumentation |
| Trace links open wrong logs | Wrong tag mapping, time shift, or tenant | Check Tempo Trace to logs and Loki data source |
| Trace query slow or too many results | Wide time range, missing filters, high cardinality/tag search | Start broad in a short window then add filters |
| TraceQL tag autocomplete unavailable | Backend/schema lacks tag enumeration or time range has no data | Check Tempo storage backend, tags range, and data source |

### 11.1. Layered Verification Workflow

1. **Data source:** right Tempo UID, tenant, and read permission?
2. **Time range:** covers when the trace was ingested?
3. **Trace identity:** valid Trace ID format and trace exists?
4. **Structure:** `spanID`/`parentSpanID` sufficient to build the tree?
5. **Timing:** timestamps, timezone, clock skew, and duration make sense?
6. **Instrumentation:** name/kind/status/attributes/events recorded properly?
7. **Sampling/export:** any dropped spans, retention, or queue errors?
8. **Query:** right resource/span scope and structural operator?
9. **Visualization:** what state are filters, Show matches only, critical path, and minimap in?
10. **Correlation:** do logs/metrics share the same service, trace ID, and time context?

Change one factor at a time, save a reproducible Trace ID and query, and only then expand the investigation.

## 12. Investigation Scenario: Finding the Branch Dominating Checkout Latency

**Hypothetical scenario:** a metrics dashboard shows checkout p95 rising to 1.8 s. The on-call engineer opens a trace with duration 1.84 s and sees these spans:

| Span | Start | Duration | Status | Relationship |
| --- | ---: | ---: | --- | --- |
| gateway HTTP server | 0 ms | 1,840 ms | Unset | Root |
| checkout HTTP server | 12 ms | 1,810 ms | Unset | Child gateway |
| validate order | 20 ms | 25 ms | Ok | Child checkout |
| inventory client | 45 ms | 1,620 ms | Error | Child checkout |
| inventory server | 55 ms | 1,570 ms | Error | Child inventory client |
| database query | 120 ms | 1,480 ms | Error | Child inventory server |
| payment client | 100 ms | 240 ms | Ok | Child checkout |

These are illustrative numbers. Timestamps and statuses must be confirmed from real traces in the lab.

### 12.1. Reading the Tree and Waterfall

1. Root gateway spans 1,840 ms, which is the trace envelope in this example.
2. Checkout spans nearly the entire root duration.
3. Inventory client/server occupy a long 1,620/1,570 ms branch.
4. Database query is a child of inventory server, lasting 1,480 ms.
5. Payment lasts only 240 ms and runs concurrently with inventory.

Looking at overlap, payment finishes much earlier than inventory. The inventory branch appears to govern checkout completion time. Critical path highlighting helps focus on this dependency chain.

### 12.2. Opening Span Details

Select the database span and check:

- Span name, kind, and status.
- Database system, operation, peer/address if recorded.
- Exception event/message.
- Resource service/version.
- Parent inventory server and child/related spans.

Next, select the inventory client span and inspect timeout/retry attributes and status codes. Compare both client and server ends to see whether wait time occurred on the caller, network, or target service.

### 12.3. Using TraceQL to Find Similar Traces

Find checkout traces with high duration:

```traceql
{ trace:rootService = "gateway" && trace:duration > 1s }
```

Find traces with checkout and an error descendant:

```traceql
{ resource.service.name = "checkout" } >> { status = error }
```

Find direct database children of inventory (only when structure matches):

```traceql
{ resource.service.name = "inventory" } > { span.db.system = "postgresql" }
```

These are syntax examples; replace service names and attributes with real data. If the DB span is not a direct child of the inventory span, use the descendant operator and check the tree.

### 12.4. Cross-Checking Logs and Metrics

Open Loki around the trace's time window and filter by Trace ID/Span ID if correlation is configured. Look for exception or timeout messages. Simultaneously open Prometheus metrics to compare:

- Database query latency.
- Connection pool saturation.
- Inventory request rate/error rate.
- Queue depth or dependency timeout count.

If service-wide metrics are normal while one trace is slow, it may be an isolated request, hot key, tenant, or special input. If many traces are slow and metrics climb correspondingly, the impact is likely broader.

### 12.5. Evidence-Based Conclusion

Appropriate statement:

> "The sample trace has a duration of 1.84 s. The inventory branch accounts for most of the interval; the database child span lasts 1.48 s and is marked Error. Payment finished much earlier and is not on the segment governing end-to-end latency in this trace. Inventory/database logs and metrics must be cross-checked to determine the reason for slowness."

Unproven statement:

> "The database is definitely the sole cause and all checkout requests are affected."

One trace helps find the execution path of one request. Establishing scope requires multiple traces, aggregated metrics, and related logs.

## 13. Lab Exercise: Reading Waterfalls and Parent-Child Relationships

### Objectives and Lab Prerequisites

In an authorized Grafana lab:

- Open an ingested Tempo trace.
- Identify the root span, parent-child hierarchy, and parallel branches.
- Read start time, duration, status, attributes, events, and links.
- Use minimap, filters, and critical path to narrow investigation.
- Run TraceQL to find error/slow spans and descendant relationships.
- Cross-check a trace with logs/metrics if those data sources are configured.

**Do not induce incidents in production for practice.** If the lab has no real traces yet, you can use the dataset below to calculate manually and mark UI steps as **SIMULATED/NOT_VERIFIED**. Never claim a sample trace exists in Tempo unless you have found a real Trace ID.

### Reference Dataset

Hypothetical checkout trace:

```text
Trace ID: 4bf92f3577b34da6a3ce929d0e0e4736
Trace duration: 420 ms

Span A: gateway HTTP server
  span_id: A
  parent: none
  start: 0 ms
  duration: 420 ms

Span B: checkout HTTP server
  span_id: B
  parent: A
  start: 12 ms
  duration: 388 ms

Span C: validate order
  span_id: C
  parent: B
  start: 20 ms
  duration: 35 ms

Span D: inventory client
  span_id: D
  parent: B
  start: 65 ms
  duration: 140 ms

Span E: inventory server
  span_id: E
  parent: D
  start: 72 ms
  duration: 128 ms

Span F: database query
  span_id: F
  parent: E
  start: 100 ms
  duration: 50 ms

Span G: payment client
  span_id: G
  parent: B
  start: 215 ms
  duration: 150 ms
```

This is a hypothetical number set for verifying relationships and calculations. The Trace ID and Span IDs are examples only; they do not imply ingestion into your lab.

### Part A — Verify Data Source and Select Trace

1. Record Grafana version, Tempo data source name/UID, tenant, and time range.
2. Open Explore and select the right Tempo data source.
3. Run Search builder with the lab's service name or use the TraceQL editor.
4. If you have a real Trace ID, look up that trace directly.
5. Record Trace ID, root span name, and trace duration from the header.
6. If no results appear, try a broad query over a short window; verify ingestion, tenant, and time range.
7. Mark NOT_VERIFIED if the lab has no suitable trace yet.

### Part B — Read the Parent-Child Tree

8. Find the root span and confirm its Parent Span ID is empty.
9. Expand children of the root; record service name, operation name, and Span ID.
10. Pick a child; confirm the child's Parent Span ID points to the parent's Span ID.
11. Follow the inventory branch down to the database.
12. Identify payment as a sibling of inventory client under checkout.
13. Verify all spans share the same Trace ID in the parent-child tree.
14. Note any span links; distinguish links from child relationships.
15. If a parent is missing, check trace fragments/sampling/export before concluding the data is corrupt.

### Part C — Read Waterfall and Duration

16. Identify relative start time and duration of the root.
17. Compare durations of inventory client/server/database.
18. Find spans starting around the same time; note which branches overlap.
19. Compute trace duration as max end minus min start on the sample dataset.
20. Compare trace duration with root span duration.
21. Sum the durations of two parallel branches and explain why you do not sum them as end-to-end latency.
22. Use the minimap to zoom into the inventory interval; then reset to view the whole trace.
23. Record one notable gap on the timeline and possible hypotheses explaining it.

### Part D — Read Span Details

24. Select the inventory client span; record kind, status, attributes, and resource attributes.
25. Select the database span; inspect database system, operation, peer, and duration.
26. Open Events and check for exception/retry events if any.
27. Open Links and identify target traces/spans if any.
28. Verify Error status using attributes/events or logs; do not rely solely on color.
29. Note fields missing from instrumentation and their impact on investigative ability.

### Part E — Filters, Critical Path, and TraceQL

30. Use the Service name filter to focus only on inventory.
31. Use Duration > 100ms to narrow down slow spans.
32. Toggle the Errors quick filter if spans have Error status.
33. Enable Critical path and compare with the span having the longest duration.
34. Toggle Show matches only and then restore all spans to check context.
35. Run TraceQL to find traces with high trace duration.
36. Run TraceQL to find Error descendants under checkout.
37. Test direct child and descendant operators; note why results differ.
38. Confirm resource/span/event field scopes against real data.

### Part F — Signal Correlation and Handover

39. Open Logs for this span if Trace to logs is configured; verify Trace ID/service/time.
40. Open related metrics if available; compare request rate, error rate, and latency in the same window.
41. Compare deploy/rollback annotations if present; treat them as context markers.
42. Record hypotheses about the slow branch and verified evidence.
43. Record limitations: missing spans, sampling, clock skew, retention, tenant, or lack of data.
44. Complete the result sheet below with PASS, FAIL, or NOT_VERIFIED.

### Result Sheet

| Item | Record |
| --- | --- |
| Grafana version / Tempo data source UID | … |
| Tenant / time range | … |
| Trace ID | … |
| Root span / trace duration | … |
| Observed span count | … |
| Parent-child hierarchy | PASS / FAIL / NOT_VERIFIED |
| Any missing parent/child? | … |
| Span with longest duration | … |
| Critical path branch | … |
| Parallel/overlapping branches | … |
| Span status / error events | … |
| Resource and span attributes | … |
| Links across spans/traces | … |
| TraceQL query and result | … |
| Logs/metrics correlation | PASS / FAIL / NOT_VERIFIED |
| Sampling/clock skew/retention limits | … |
| Investigation conclusion | … |
| Final result | PASS / FAIL / NOT_VERIFIED |

**Pass criterion:** learner correctly identifies the root and at least two levels of parent-child; reads start/duration accurately; recognizes overlap and does not sum parallel durations; distinguishes span duration from trace duration; uses filters/TraceQL to find relevant branches; and clearly documents unverified data limitations.

## 14. Self-Check Questions

**1. How do traces and spans differ?**  
A trace is a collection of spans related to the same logical operation; a span records one specific operation within that work.

**2. Which identifier do spans in the same trace share?**  
They share **Trace ID**; each span has its own Span ID.

**3. By what condition is the root span identified?**  
A root span has no Parent Span ID.

**4. Where is the parent-child relationship recorded?**  
The child span records a Parent Span ID pointing to the parent's Span ID. The parent does not contain a complete list of children.

**5. Why might a trace miss its root span?**  
Sampling, export/drops, retention, query limits, or late-arriving data can cause the root to be absent from the viewed set of spans.

**6. Is a span link the same as a child span?**  
No. A link expresses an additional causal relationship; it does not replace Parent Span ID and can connect spans across different traces.

**7. Does a longer span bar always impact end-to-end latency more?**  
No. It might run in parallel or off the critical path; inspect dependency relationships and completion times.

**8. Why shouldn't you sum durations of all spans to calculate request latency?**  
Because spans nest or run in parallel; the sum of durations can exceed the actual wall-clock time the user waited.

**9. How is span duration calculated?**  
Span End timestamp minus Start timestamp.

**10. How is trace duration calculated in TraceQL?**  
Max(end timestamp) minus min(start timestamp) across spans in the trace; it can differ from root span duration.

**11. How does a span event differ from a child span?**  
An event is a timestamped milestone inside a span; a child span is a separate operation with its own duration and parent-child relationship.

**12. Does span status Unset mean the operation definitely succeeded?**  
No. Unset means status was not explicitly set; check status codes, events, and instrumentation.

**13. Does a span with Error status prove the entire request failed?**  
No. There may be retries/fallbacks; check the root span and final outcome.

**14. How do span attributes and resource attributes differ?**  
Span attributes describe a specific operation; resource attributes describe the service/process/host emitting the span.

**15. What is the Minimap in Trace view used for?**  
It displays a thumbnail timeline and allows zooming into a smaller time window without modifying trace data.

**16. Is the critical path always the single longest span?**  
No. The critical path is the chain of dependent work governing end-to-end completion time; a long parallel span may lie off the critical path.

**17. How do TraceQL operators `>` and `>>` differ?**  
`>` selects direct child spans; `>>` selects all descendants at deeper levels.

**18. How do `{ trace:duration > 1s }` and `{ span:duration > 1s }` differ?**  
One filters overall trace duration; the other filters individual spans. Do not use them interchangeably.

**19. Why might a TraceQL query not return the newest trace even when matches exist?**  
Tempo search can return the first N results from parallel search rather than sorting by newest. Check the time range and, depending on version, use the `most_recent=true` hint if appropriate.

**20. When a child appears before its parent on the timeline, what should you conclude?**  
Do not immediately conclude the relationship is wrong. Check clock skew, timestamp instrumentation, async semantics, and parent identifiers; causal relationships rest on IDs.

## 15. References and Version Limitations

Official documentation for cross-checking Trace view, TraceQL, and the span model:

1. [Grafana — Traces in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/trace-integration/): header, minimap, timeline, critical path, span details, events, links, filters, trace-to-logs, and node graph.
2. [Grafana Tempo — Construct a TraceQL query](https://grafana.com/docs/tempo/latest/traceql/construct-traceql-queries/): spansets, field scopes, duration intrinsics, structural operators, aggregators, and query examples.
3. [Grafana — Search traces using the query builder](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-search/): Search builder, service/span/status/duration filters, tags, and TraceQL results.
4. [Grafana — Write TraceQL queries with the editor](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-editor/): opening the TraceQL editor, querying by Trace ID, and autocomplete.
5. [Grafana — Span filters](https://grafana.com/docs/grafana/latest/datasources/tempo/span-filters/): filtering by service, span name, duration, status, tags, Errors, High latency, and Critical path.
6. [Grafana — Traces visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/traces/): embedding a trace traversal in a dashboard and using a Trace ID variable.
7. [Grafana Tempo — Visualize tracing data](https://grafana.com/docs/tempo/latest/visualize-traces/): Tempo data source, Explore, RED metrics, service graph, and signal linking.
8. [OpenTelemetry — Traces Data Model](https://opentelemetry.io/docs/specs/otel/trace/data-model/): span context, parent ID, timestamps, attributes, events, links, status, root span, and trace completeness.
9. [OpenTelemetry — Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/): creating spans, parent-child, links, events, and status.

`/latest/` URLs may change as new Grafana/Tempo versions are released. Menu names, filters, critical path visualization, TraceQL intrinsics, and storage backend support may vary by version. Before applying, verify **Grafana version, Tempo version, data source UID, tenant, schema/storage, and actual instrumentation**.

## Key Takeaways

**Trace view reconstructs distributed operations from collected spans.** Trace ID groups spans; Span ID and Parent Span ID build the parent-child tree; links add causal relationships outside the tree. On the waterfall, bar position shows start time, length shows duration, and indentation shows hierarchy. Spans can overlap or run in parallel, so do not sum their durations to infer request latency. Distinguish **span duration, trace duration, and critical path**; inspect status, attributes, events, and links in Span details; use filters/TraceQL to find the right branch; and cross-check logs, metrics, and annotations before drawing conclusions. **A readable timeline helps locate where to investigate, but proof of root cause must still come from verified data and instrumentation.**
