# Observing Traces with Graphs, Flame Graphs, and Statistics Tables

A single trace can contain dozens or thousands of spans across many services. The timeline tells you when spans start and end, yet when a trace is large or heavily parallel, scanning a flat span list makes it hard to grasp overall structure. Graphs, flame graphs, and statistics tables provide complementary views: graphs clarify relationships, flame graphs highlight time-consuming branches, and tables support sorting and comparing spans by attributes.

Jaeger v2 ingests traces via OpenTelemetry/OTLP, persists them in trace storage, and provides querying and visualization capabilities. These visualizations help analyze already-collected data; they do not replace proper instrumentation, sampling, or trace quality checks. You must know precisely whether each view represents a single trace, service-to-service relationships, or aggregated data across many traces, as those three scopes lead to different interpretations.

## 1. Three Complementary Views

| View | Unit of observation | Primary question |
|---|---|---|
| Graph | Spans in one trace or relationships across services over many traces | How are operations or services connected? |
| Flame graph | Hierarchical structure and span durations within a trace, if supported by UI | Which branch consumes the most time and which spans sit deep within it? |
| Statistics table | Span list or grouped/aggregated metrics | Which spans have notable durations, counts, errors, or attributes? |

Do not treat the three views as interchangeable representations. Graphs emphasize topology; flame graphs emphasize nesting and time proportions; statistics tables emphasize quantitative values and filtering/sorting. Effective analysis often moves back and forth among them, then opens span details to verify.

## 2. Trace Graph: Nodes and Edges

A trace graph depicts spans as nodes and relationships between them as edges. In the parent-child model, an edge connects a parent span to a child span. The root span is typically the root node; lower nodes represent operations invoked during processing.

Example of an order creation request:

```mermaid
flowchart TD
    A[POST /orders\n gateway SERVER] --> B[POST /orders\n order-service SERVER]
    B --> C[reserve inventory\n inventory CLIENT]
    B --> D[calculate price\n pricing CLIENT]
    B --> E[authorize payment\n payment CLIENT]
    E --> F[SELECT payment\n payment-db CLIENT]
```

In the graph:

- **Nodes** usually represent a span, optionally accompanied by service, operation, kind, or status.
- **Edges** usually represent parent-child relationships; check the UI legend to see whether edges also represent links or other relationship types.
- The **root node** identifies the originating request or job.
- **Branches** show child operations or dependencies invoked within the same trace.
- **Error nodes** may be colored or flagged, though you must open the span to read status and error attributes.

Graphs are especially helpful when traces feature fan-out, many service tiers, or repeated span names. They make it easy to see which services a request traversed and which span is the parent of the operation under investigation.

### Do Not Confuse Trace Graph with Service Dependency Graph

Both types of graphs are often loosely called "service graphs," yet their scopes differ:

| Characteristic | Trace graph | Service dependency graph |
|---|---|---|
| Scope | One specific trace | Many traces over a time window |
| Nodes | Typically spans | Typically aggregated services or operations |
| Edges | Parent-child or link relationships between spans | Call relationships between services |
| Purpose | Investigating a single request | Understanding topology and dependency trends |
| Required data | Stored traces and spans | Typically aggregated data or service graph metrics |

A single trace can show `order-service` calling `payment-service` during one request. A service dependency graph aggregated across many traces can show call frequency, error rate, or latency between those two services over a time window. Dependency graphs normally require metrics/service graph pipelines or appropriate data sources; do not assume opening one trace yields aggregated statistics.

## 3. Reading the Graph to Spot Abnormal Dependencies

When viewing a trace graph, traverse from the root to relevant nodes:

1. Identify the root span and the first service receiving the request.
2. Follow edges to understand which services or operations are called.
3. Locate nodes with error status, large duration, or unusual attributes.
4. Identify which branch that node belongs to and which parent invoked it.
5. Open the corresponding span to inspect timestamps, duration, kind, status, events, and attributes.
6. Compare with a successful trace or another trace of the same operation to see if the structure differs.

For instance, if multiple error traces show a `payment-service` node with `ERROR` status while successful traces have no error on that branch, that signals you should inspect the payment dependency. Even so, an error node does not prove that service is the root cause: the error could be propagated from further downstream or caused by a caller timeout. Open the span and read the error details.

Graphs also reveal structural patterns such as repeated calls to a service, deep intermediate layers, or unexpected call loops. Check span IDs, parent span IDs, and operation names before concluding recursion or duplicate instrumentation.

## 4. How Flame Graphs Represent Time

A flame graph is a hierarchical view of operations rendered as stacked blocks. In a trace-based view, blocks correspond to spans and their nested relationships; width or placement follows the UI's conventions, typically highlighting the share of time a branch occupies within the trace.

When reading a trace flame graph:

- Start from the root or the block representing the full request.
- Step down into child blocks to see which operations sit inside the parent's interval.
- Look for wide or elongated blocks to spot noteworthy branches.
- Compare child blocks against parents to avoid double-counting nested durations.
- Select a block to open the corresponding span and verify exact durations and attributes.

**A trace flame graph is not a CPU profiling flame graph.** Profiling flame graphs aggregate stack samples, where width represents sample counts or share of CPU time. Trace-based flame graphs display spans and timing/relationships within a request. A wide HTTP span may be mostly waiting on network or downstream dependencies; it does not prove a thread burned CPU across that entire window.

Jaeger UI versions and builds differ in whether they include a flame graph, tab names, width calculation, and interactions. If your version lacks a built-in flame graph, use the trace graph/timeline or a compatible visualization tool; clearly note the data source and semantics instead of assuming all flame graphs mean the same thing.

## 5. Using Flame Graphs to Find Time-Consuming Branches

Suppose root span `POST /orders` lasts 1,200 ms. Inventory and pricing branches run in parallel: inventory takes 250 ms and pricing takes 120 ms. After both finish, payment runs for 800 ms. A flame graph highlights the payment branch as accounting for the largest share of the request.

An analysis approach:

1. Determine the total duration of the root span.
2. Inspect child branches to see which consumes the largest share of time.
3. Determine whether that branch sits on the critical path or runs in parallel and finishes early.
4. Open long spans to separate network, database, queue wait, and application processing.
5. Compare multiple traces to verify whether this is a recurring issue or an isolated request.

Never pick the widest block and immediately declare it the bottleneck. A wide branch might run in parallel and finish before another branch; a child span sits entirely inside its parent's duration. The critical path depends on dependencies and execution order, not block size alone.

## 6. What Do Span Statistics Tables Answer?

Statistics tables can list individual spans or data grouped by service/operation. For a single trace's span list, useful columns include:

| Column | Meaning |
|---|---|
| Service | Service emitting the span |
| Operation/Span name | Operation name |
| Span kind | `SERVER`, `CLIENT`, `INTERNAL`, `PRODUCER`, `CONSUMER` |
| Start time/offset | Timestamp or offset from trace start |
| Duration | Time the span existed |
| Status | `OK`, `ERROR`, or `UNSET` |
| Parent span ID | Parent span, if any |
| Tags/attributes | Metadata for filtering or explaining behavior |

For aggregated data across many traces, tables may show call counts, error rates, and average or percentile durations. These figures must be computed from a representative trace set or a metrics/service-graph backend. Not every table in Jaeger UI provides aggregated p95/p99 statistics; exact capabilities depend on the version, table type, and connected data sources.

## 7. Sorting and Filtering Tables to Spot Notable Spans

When a trace has many spans, use columns to prioritize investigation:

- Sort duration descending to locate long spans.
- Filter status `ERROR` to focus on failed spans.
- Group by service or operation to find services with many slow spans.
- Filter span kind `CLIENT` to review outbound dependency calls.
- Compare start offsets to spot operations starting late.
- Filter by route, version, or environment if attributes are standardized.

Condensed table example:

| Service | Operation | Kind | Duration | Status |
|---|---|---|---:|---|
| order-service | `POST /orders` | SERVER | 1,200 ms | OK |
| inventory-service | `reserve` | CLIENT | 250 ms | OK |
| pricing-service | `calculate` | CLIENT | 120 ms | OK |
| payment-service | `authorize` | CLIENT | 800 ms | ERROR |
| payment-db | `SELECT payment` | CLIENT | 610 ms | ERROR |

In this example, payment and database are the spans to open first. Yet the 610 ms database duration sits inside the 800 ms payment interval; do not sum them to 1,410 ms. Tables help identify candidates, while timelines and graphs establish relationships and latency contributions.

## 8. Single-Trace Statistics vs. Multi-Trace Statistics

These two forms of statistics answer different questions:

**Within a single trace:** span counts, span distribution by service, individual span durations, error span count, tree depth, and branches. This helps understand one specific request.

**Across multiple traces:** request counts, service call counts, error rates, latency distributions, and trends over time. This helps understand system behavior over a time window.

Trace storage is usually optimized for storing and querying individual traces; a metrics backend is usually better suited for computing time series, histograms, and percentiles over high request volumes. If you need a table of p95/p99 per service, verify the data source, time window, sampling bias, and percentile calculation method. Never take a handful of sampled traces and treat their percentiles as the true latency distribution of all traffic.

## 9. Sampling Affects Graphs and Statistics Tables

Visualizations can only show data that was collected and stored. Head sampling may drop entire traces before sending to Jaeger; tail sampling or Collector filters may drop traces/spans before the exporter. Therefore:

- Graphs may omit a service even though it participated in the request.
- Flame graphs may miss branches or display incomplete timing.
- Span tables may undercount actual operations.
- Multi-trace statistics may be skewed if sampling is uneven across services, routes, or request types.

When comparing figures, record the sampling policy, sampling rate, and time range. If tail sampling favors error traces, stored traces are no longer a random sample of traffic; the error rate computed from stored traces may exceed the actual error rate. Use an independent metrics backend to measure overall error rates.

## 10. Workflow Combining Graphs, Flame Graphs, and Tables

An investigation workflow can follow this sequence:

1. **Select the trace:** search by service, operation, time, duration, or trace ID.
2. **Read the graph:** identify root, dependencies, failing branches, and parent-child relationships.
3. **Read the flame graph:** spot time-consuming branches and check whether they sit on the critical path.
4. **Open the span table:** sort by duration, filter errors, and compare services/operations.
5. **Open span details:** inspect attributes, events, status, parent ID, and resource attributes.
6. **Compare multiple traces:** verify whether the issue repeats on the same operation or version.
7. **Correlate metrics/logs:** determine scope of impact and find specific events with the same trace ID.

For example, the graph shows `payment-service` is a dependency of `order-service`; the flame graph shows the payment branch consumes most of the time; the span table shows `authorize` has `ERROR` status and high duration. Open that span to read response codes, error types, and events; then fetch logs by trace ID and check `payment-service` metrics. All three views reinforce one hypothesis, yet the root cause still requires verification with detailed data.

## 11. Limitations When Interpreting Visualizations

| Visual cue | Conclusion to avoid | What to verify |
|---|---|---|
| Large or prominent node | That service is definitely the root cause | Does the node represent a span or service; does size reflect duration, count, or another metric? |
| Two connected nodes | Direct parent-child relationship | Is the edge parent, link, or aggregated dependency? |
| Wide flame graph block | Thread consumed CPU across the entire interval | Is the view trace-based or profiler-based; what does width mean? |
| Largest duration at top of table | This is the critical path | Did the span run in parallel and finish before another branch? |
| Table shows few spans | Application emits few spans | Sampling, filtering, exporter drops, or missing instrumentation |
| Service graph shows no dependency | Services do not call each other | Are time range, metrics/service graph pipeline, and sampling sufficient? |
| High error rate in traces | System-wide error rate is equally high | Is tail sampling keeping error traces preferentially; check metrics backend |

Visualizations vary by Jaeger v2/UI version, backend, and enabled features. When writing runbooks or comparing screenshots across environments, document the exact version and view type in use.

## 12. Example Investigation of a Slow Dependency

Suppose p95 for `POST /orders` increases after a deployment. An operator opens a representative trace:

- The trace graph shows `order-service` calling inventory, pricing, and payment.
- The flame graph shows the payment branch dominates the request interval.
- The span table ranks `payment-service.authorize` and `payment-db.SELECT` at the top by duration.
- Span details reveal payment has `ERROR` status, response code 504, and a timeout event.

Next, compare pre- and post-deployment traces, inspect logs by trace ID, and check payment latency/error rate metrics. If multiple traces share this pattern, the hypothesis of a slow payment dependency is strengthened. If only one trace is affected, check for retries, a specific instance, or a transient glitch.

Do not sum payment and database durations if the database span sits inside the payment span. Also do not infer overall traffic failure rate solely from retained traces if sampling policy prioritizes errors.

## 13. Best Practices

- Be clear about whether you are viewing a trace graph, a service dependency graph, or another aggregated view.
- Use graphs to understand relationships and topology; verify parent span IDs/span links before inferring causality.
- Use flame graphs to locate time-consuming branches, while distinguishing trace flame graphs from CPU profiling flame graphs.
- Use tables to sort durations, filter errors, and compare services/operations; open span details to confirm.
- Never sum durations of nested or overlapping spans to compute total latency.
- Evaluate the critical path using dependencies and execution order, not solely the largest node/block.
- Account for sampling policy when interpreting statistics; use a metrics backend for traffic-wide rates and percentiles.
- Standardize `service.name`, `service.version`, routes, and resource attributes for consistent grouping.
- Correlate traces with logs/metrics via trace ID, span ID, service, and time window.
- Verify which visualization features exist in your deployed Jaeger UI version; do not assume every build shares identical tabs or semantics.

## 14. Summary

Graphs, flame graphs, and statistics tables offer three distinct lenses for trace analysis. Trace graphs clarify span nodes and parent-child relationships; service dependency graphs aggregate service relationships across many traces. Flame graphs highlight dominant branches and time proportions, though they should not be confused with CPU profiling flame graphs. Statistics tables support filtering, sorting, and comparing spans or aggregated figures.

Start with a graph to grasp structure, use a flame graph to spot branches worth investigating, and use tables plus span details to verify durations, status, attributes, and events. Always factor in sampling, trace completeness, and statistical data sources. In Jaeger v2, combining these views with metrics and logs turns an overview visual into concrete evidence about the slow dependency or operation.
