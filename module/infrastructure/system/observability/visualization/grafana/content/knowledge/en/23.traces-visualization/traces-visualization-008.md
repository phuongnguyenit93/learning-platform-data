# Distinguishing the Span Tree from the Service Dependency Graph

A `checkout` request traverses the API gateway, checkout service, payment, and database. When opening that request's trace in Grafana, the on-call engineer sees a **span tree** with a root span and nested child spans arranged by parent-child relationships. When opening **Service Graph**, they instead see nodes for checkout, payment, and database with edges representing communication between them. Both views may derive from trace data, yet they answer two different questions.

The **span tree** answers: "Within one specific trace, what operations ran, in what causal relationship, and how much time did each operation take?" The **service dependency graph** answers: "Over an observation window, which services/components communicated with one another, and what are the traffic, error, and latency metrics along those edges?"

This lesson belongs to the **Trace Visualization** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. Learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** to analyze system incidents.

> **Core Takeaway:** A span tree is the internal structure of **one trace**. A service graph is an **aggregated topology** of communication relationships inferred across many spans/traces. A span tree is not a miniature service graph; nor does a service graph reveal the step-by-step execution sequence of a single request.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **trace, span, root span, child span, span link**, and service node/edge.
2. Read **parent-child** relationships in a span tree and determine the scope of a request.
3. Read waterfalls/timelines in Grafana Tempo, understanding start time, duration, overlap, status, attributes, events, and links.
4. Distinguish **span duration**, **trace duration**, **critical path**, and cumulative summed durations.
5. Explain why a trace can span multiple services while the span tree still belongs to a single trace ID.
6. Explain that a service graph is an aggregated communication topology scoped by service/component and time range.
7. Understand how Tempo metrics-generator or Grafana Alloy infers service graphs from eligible span pairs.
8. Distinguish service graph edges from parent-child edges within a single trace tree.
9. Read RED metrics (Rate, Errors, Duration) on span metrics and service graphs.
10. Know the prerequisites for Service Graph view to show data: span metrics, service graph metrics, and a linked Prometheus-compatible metrics backend.
11. Recognize the impacts of sampling, missing spans, propagation, naming, cardinality, and retention.
12. Use Explore, Search, TraceQL, and Service Graph to pivot from topology to specific traces.
13. Link traces with Loki logs, Prometheus metrics, and exemplars where supported by configuration.
14. Investigate errors/latency by picking the right view instead of extrapolating from a single diagram.
15. Verify dashboard variables, data source permissions, query limits, Save/reload, and provisioning.

## 2. From Telemetry to Two Perspectives

```mermaid
flowchart TD
    A["Application instruments spans"] --> B["OpenTelemetry context propagation"]
    B --> C["Trace backend: Tempo"]
    C --> D["One Trace ID"]
    D --> E["Root span + child spans"]
    E --> F["Grafana Trace view: span tree / waterfall"]
    C --> G["Many traces in time window"]
    G --> H["Metrics-generator or Alloy"]
    H --> I["Span metrics + service graph metrics"]
    I --> J["Prometheus-compatible metrics backend"]
    J --> K["Grafana Service Graph: nodes + edges + RED"]
    F --> L["Select span to read details"]
    K --> M["Select edge/node to find related traces"]
```

The two display flows are related yet not identical:

- Trace view takes **spans belonging to one trace** and renders parent-child structure.
- Service Graph takes eligible spans, pairs communication relationships between services/components, and builds metrics/topology over a time window.
- One trace can help explain **one edge** on the graph.
- One edge on the graph typically aggregates **many requests/traces**, not a single request.

### 2.1. Quick Comparison

| Criterion | Span Tree / Trace View | Service Dependency Graph |
|---|---|---|
| Scope | One Trace ID | Many spans/traces in a time window |
| Basic unit | Span | Service/component node and request edge |
| Relationship | Parent-child within a trace | Communication between two services/components |
| Presentation | Tree + timeline/waterfall | Node-edge graph |
| Time | Start/duration of each span | Aggregated rate/error/duration on edges/nodes |
| Question | What did this request do? | How do services depend on / call one another? |
| Granularity | Operation/span attributes, events, links | Grouped topology and metrics |
| Data selection | Trace ID/Search/TraceQL | Service graph metrics and filters |
| Not interchangeable | Does not give historical system-wide topology | Does not give the operation sequence of one request |
| Best suited for | Debugging a single slow/failed request | Finding failing dependencies, hotspots, topology shifts |

### 2.2. Both Views Can Use Similar Colors with Different Semantics

In trace view, a red span usually reflects span **status/error** per trace data. In Service Graph, a red edge or high error rate reflects **aggregated metrics** by service pair and time window. Colors depend on visualization configuration; always read legends/tooltips instead of assuming every red indicator shares the same definition.

## 3. The Trace Model: Trace ID and Span ID

In OpenTelemetry, a trace is a collection of spans sharing a **Trace ID**. Each span has its own **Span ID** and may record a **Parent Span ID** identifying the span that directly caused it.

### 3.1. Core Components

| Component | Meaning | Example |
|---|---|---|
| Trace ID | Identifies a trace across services | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Span ID | Identifies an operation within the trace | `00f067aa0ba902b7` |
| Parent Span ID | Direct parent span, empty for root | `b7ad6b7169203331` |
| Name | Operation name | `POST /checkout` |
| Start time | Span start timestamp | `10:12:34.100 UTC` |
| End time | Span end timestamp | `10:12:34.820 UTC` |
| Duration | End − Start | `720 ms` |
| Kind | Span role | `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER`, `INTERNAL` |
| Status | Span status | `OK`, `ERROR`, `UNSET` |
| Attributes | Key-value properties describing operation/resource | `http.request.method=POST` |
| Events | Timestamped milestones inside a span | exception, retry event |
| Links | References to another SpanContext | producer span of a message |

Trace ID identifies the whole trace; Span ID identifies a single span. **Never use service name as the unique identifier of a span** because a service emits vast numbers of spans.

### 3.2. Root Span and Child Spans

- **Root span** has no parent span in the current trace; it usually represents the top-level operation such as an incoming API request.
- **Child spans** record operations initiated within the parent's scope, such as calling payment or querying a database.
- A span can have **multiple child spans**.
- A child span can in turn be parent to deeper spans.
- Parent-child relationships form a directed tree structure without cycles in a valid trace.

### 3.3. Span Links Are Not Parent-Child

A span may contain links to one or more other SpanContexts. Links can point to spans in the **same trace or another trace** and do not change Parent Span ID or make the target span an ancestor.

Use links in scenarios such as:
- A consumer processing a batch of messages created by multiple producer spans.
- Scatter-gather/fan-in combining multiple independent tasks.
- A background job continuing causality from a prior trace.
- Causal relationships that do not fit a single parent-child tree.

Thus, not every causal relationship in a system can be represented as a simple tree branch.

### 3.4. Context Propagation Connects Services

For the backend to join spans from frontend, checkout, and payment into the same trace, applications must **propagate trace context** across process/protocol boundaries. If a service fails to propagate context or starts a new trace, a request can split into independent traces.

A system may still create local spans while lacking cross-service links. When that happens, the trace tree is truncated, and Service Graph may miss or skew corresponding edges.

## 4. Reading the Span Tree in Grafana Tempo

The Grafana Tempo data source lets you search traces, run TraceQL, and open traces in **Explore trace view**. Trace view presents spans by parent-child relationships and timeline.

### 4.1. Header, Minimap, and Timeline

| UI Component | Purpose |
|---|---|
| Trace header | Root span name, Trace ID, summary metadata |
| Search | Find/highlight spans by matching text |
| Minimap | Overview of timeline and zooming into smaller windows |
| Timeline | Span list arranged in tree structure |
| Expand/collapse children | Expand/collapse child spans |
| Service name | Service emitting the span |
| Operation name | Recorded operation |
| Duration bar | Active time interval of the span on the timeline |
| Span details | Attributes, resource attributes, events, links, status |

Click a span row to view details. Use the minimap to zoom into intervals with slow operations, retries, or exceptions.

### 4.2. A Waterfall Is Not a Stacked Duration Chart

Example request:

```text
Trace: POST /checkout — total 720 ms
0 ms                                                        720 ms
root checkout SERVER  [=======================================]
  validate cart         [====] 60 ms
  call payment CLIENT          [======================] 410 ms
    payment SERVER              [====================] 380 ms
      database CLIENT              [=======] 120 ms
  write order CLIENT                                [======] 95 ms
```

Spans can **overlap** due to fan-out/concurrency. Child spans usually sit inside the parent's interval, yet each child does not necessarily start right after the previous child. Therefore:

- Do not sum all durations to infer trace duration.
- Trace duration covers from earliest span start to latest span end in the trace; it usually matches root span duration when the root encloses all work, though it can differ in async/long-running traces. In TraceQL, unscoped `duration` is an alias for `span:duration`; use `trace:duration` when filtering across the whole trace.
- A 380 ms child span inside a 410 ms parent does not mean the parent added 410 ms on top of the child.
- Parallel calls can yield a summed duration larger than actual request time.

### 4.3. Critical Path

The **critical path** is the chain of spans governing end-to-end completion time of the trace per critical path analysis algorithms. Spans off the critical path may consume resources without extending that specific request's response time to the same degree.

In Grafana trace view, the critical path may be highlighted on duration bars depending on version/visualization. Use it to prioritize latency-impacting spans, then open attributes/events to find root cause. Do not assume the longest span is always on the critical path when concurrency or other timing applies.

### 4.4. Span Details: Status, Attributes, Events, and Links

When opening a span, inspect:

- **Span attributes:** HTTP method/status, route, database operation, messaging destination, retry count, peer service.
- **Resource attributes:** `service.name`, service version, deployment environment, k8s namespace/pod, cloud region.
- **Events:** exception, timeout, retry, cancellation, domain event.
- **Status:** OK, ERROR, or UNSET.
- **Links:** related span contexts outside the parent-child tree.

Do not assume every exporter sends complete exception stacks or request attributes; schemas and redaction policies depend on instrumentation.

### 4.5. UNSET Status Does Not Mean Success

OpenTelemetry defines statuses `Unset`, `Ok`, and `Error`. `Unset` is the default/unset state, not automatic proof an operation succeeded. If dashboards only count `ERROR` spans, `UNSET` spans will not be counted as errors, yet they have not necessarily been confirmed OK either.

HTTP status, exception events, and span status are related yet not completely interchangeable. Understand your application's instrumentation conventions.

## 5. Illustrative Span Tree: One Request Across Multiple Services

Suppose a checkout request has these spans:

| Span | Service | Kind | Parent | Duration | Status |
|---|---|---|---|---:|---|
| `POST /checkout` | checkout | SERVER | — (root) | 720 ms | OK |
| `validate-cart` | checkout | INTERNAL | checkout root | 60 ms | OK |
| `POST /charge` | checkout | CLIENT | checkout root | 410 ms | OK |
| `POST /charge` | payment | SERVER | checkout CLIENT span | 380 ms | ERROR |
| `SELECT payment_method` | payment | CLIENT | payment SERVER span | 120 ms | OK |
| `write-order` | checkout | CLIENT | checkout root | 95 ms | OK |

Names/durations/statuses are simulated lab data. One span tree can display spans across multiple services because context is propagated. Still, each span remains one specific operation with its own span ID and parent context. Span `SELECT payment_method` belongs to service `payment`; Service Graph may create a separate database node from the client span's DB attributes. This illustrates that **the service emitting a span** and **the database component being called** are two distinct concepts.

### 5.1. One Trace Shows Only One Observation

The sample trace above shows that **one specific request** errored in payment. It does not tell you:
- What percentage of payment requests fail.
- How many other callers payment has.
- What traffic the checkout → payment edge had over 1 hour.
- Whether the error affects all replicas or one instance.
- When the incident began system-wide.

Answering aggregate questions requires metrics or Service Graph over an appropriate set of spans/traces and time window.

## 6. What Is a Service Dependency Graph?

A Service Graph is a **node-edge diagram** representing communication relationships between services/components in a distributed system.

- **Node:** a service or component identified from tracing/resource attributes.
- **Edge:** inferred request/communication between client and server, producer and consumer, or supported database interaction types.
- **Metrics:** request count/rate, failed request rate, and duration/latency derived from eligible span pairs.
- **Time window:** interval used for aggregation; the graph can change with deployments, traffic, or filters.

### 6.1. A Graph Is Aggregated Topology, Not a Single Trace

Example:

```text
              ┌───────────────┐
              │   frontend    │
              └───────┬───────┘
                      │ 120 req/s
                      ▼
              ┌───────────────┐
              │   checkout    │
              └───┬───────┬───┘
                  │       │
          85 req/s│       │35 req/s
                  ▼       ▼
          ┌──────────┐  ┌──────────┐
          │ payment  │  │ inventory│
          └────┬─────┘  └──────────┘
               │
          70 req/s
               ▼
          ┌──────────┐
          │ paymentdb│
          └──────────┘
```

This is a simulated graph. Each edge aggregates communication across many requests in the time range; you cannot read this diagram as one request walking sequentially through every node.

### 6.2. Span Trees and Service Graphs Differ in Relationships

| Example Relationship | Span Tree | Service Graph |
|---|---|---|
| checkout root → checkout validate | Parent-child within same service | May not create a service-to-service edge because same service |
| checkout client → payment server | Two spans linked via parent/context; represents one call | Can create edge checkout → payment after processor pairs them |
| payment server → payment-db client | Child/client span describing DB call | Can create edge payment → database node if attributes/conventions match |
| Two checkout → payment requests | Two distinct trees/traces | Merged into the same checkout → payment edge over the time window |
| Batch consumer linked to multiple producer traces | Span links can reference multiple traces | Service graph depends on supported producer/consumer span kinds and pairing logic |

Do not mechanically convert every parent-child edge into a service edge. The service graph processor looks for **eligible span pairs** based on span kind and semantic attributes to identify requests between two components.

### 6.3. One Service Can Have Many Span Names

`checkout` may emit `POST /checkout`, `validate-cart`, `reserve-stock`, `authorize-payment`. Service graphs typically group by **service identity** for topology; span metrics can break down by operation/span name. Do not confuse the service node `checkout` with a node for every operation span.
## 7. How Is a Service Graph Inferred?

Service graphs do not merely count every child span. The processor must identify **span pairs representing one communication** between two services/components. Semantic conventions and span kind establish the two roles.

### 7.1. Common Span Pairs

| Communication | Caller/Emitter Span | Receiver Span | Edge Meaning |
|---|---|---|---|
| Direct HTTP/RPC | `CLIENT` | `SERVER` | Client service calls server service |
| Messaging | `PRODUCER` | `CONSUMER` | Producer sends message, consumer processes |
| Database | Usually `CLIENT` with DB attributes | May have no matching server span in trace | Service calls database/component |

For databases, the processor recognizes database requests from `CLIENT` spans carrying at least one attribute such as `db.namespace`, `db.name`, `db.system`, or `db.system.name`. The database node name can be selected by attribute precedence such as `peer.service`, `server.address`, network peer address, or the configured `database_name_attributes` list. Not every database span carries enough attributes to create an accurate node.

### 7.2. An Edge Needs Sufficient Information on Both Sides

Example HTTP request:

```text
checkout service                        payment service
    CLIENT span  ----------------------> SERVER span
    span.kind=client                     span.kind=server
    peer.service/payment target          resource.service.name=payment
    trace_id = T1                        trace_id = T1
    parent/context relationship supports pairing
```

When the processor recognizes a valid pair, it can record a request edge `checkout → payment`. The processor buffers eligible spans in memory waiting for the matching counterpart span to arrive or expire; if only the client span or only the server span is present, the graph may miss edges, miscount, or generate virtual nodes when suitable peer attributes exist. The processor needs visibility into both sides of the same trace: if a trace's spans scatter across multiple metrics-generator/collector instances without proper routing, pairing can fail.

### 7.3. Messaging and Asynchronous Flows

A producer emits a message, and a consumer may process it later on a different worker/process. Producer and consumer spans may have non-overlapping timing and may connect via trace context or span links. Service graphs support producer/consumer relationships per conventions; however, propagation, batch handling, and sampling can affect pairing. Notably, **a span link by itself is not synonymous with the parent-child pair required by the service graph processor to create an edge**. For batch consumers linking to multiple producer traces, inspect actual span kinds and parent relationships; do not assume every link creates a separate edge.

Do not read a messaging edge like a synchronous HTTP call. When the producer sends the message and when the consumer processes it are two separate intervals; end-to-end latency depends on how trace/causality is instrumented.

### 7.4. Edges Do Not Always Correspond to Every Child Span

- `INTERNAL` spans describe processing inside the same service and do not create cross-service edges.
- A client span lacking clear peer/service identity may fail to create the right target node; if the server is uninstrumented yet the client span has a peer attribute, the processor may represent the server side with a virtual node. Details vary by implementation: Tempo metrics-generator provides `peer_attributes` configuration; the servicegraph connector in Alloy/Collector may use default names for uninstrumented sides. Verify the exact component/version instead of assuming both processors behave identically.
- A server span may be missing due to missing instrumentation on the receiving side.
- A span filtered/dropped in the collector or sampled out before metrics generation can leave pairs incomplete.
- Missing or inconsistent service/DB names can produce duplicate or unknown nodes.

Thus, the graph is a **topology estimate derived from eligible telemetry**, not an officially declared architecture diagram.

## 8. Generating Service Graph Metrics: Tempo Metrics-Generator and Grafana Alloy

Tempo can generate metrics from traces via its **metrics-generator** (an optional component). Grafana Alloy or the OpenTelemetry Collector can also generate span metrics/service graphs inside collector pipelines. Metrics are sent to a Prometheus-compatible backend for Grafana to query and visualize.

### 8.1. Metrics-Generator Flow in Tempo

```mermaid
flowchart LR
    A["Application / OTel SDK"] --> B["OTLP traces"]
    B --> C["Tempo Distributor / Ingest"]
    C --> D["Trace storage"]
    C --> E["Metrics-generator processors"]
    E --> F["Service graphs"]
    E --> G["Span metrics"]
    F --> H["Prometheus remote_write"]
    G --> H
    H --> I["Prometheus / Mimir / compatible backend"]
    I --> J["Grafana Tempo data source + linked metrics source"]
    J --> K["Service Graph view"]
```

Metrics-generator can run processors, commonly including:
- **Service graphs:** pairs spans to emit communication metrics between client/server or producer/consumer.
- **Span metrics:** creates RED metrics from spans across configured dimensions.
- **Host info:** creates host info from resource attributes in suitable configurations.

Metrics-generator is **optional**; processors must also be explicitly enabled, since they do not emit metrics by default. Having Tempo and trace search working does not mean Service Graph metrics exist automatically. Metrics-generator only produces metrics from spans ingested after the processor is enabled; it does not backfill metrics for previously ingested traces.

### 8.2. Generating Metrics in Grafana Alloy/Collector

Span metrics/service graphs can be generated in the collector pipeline before traces are sent to Tempo or before sampling, depending on architecture. The benefit is that metrics can reflect traffic more completely when the collector receives all spans prior to trace dropping.

Designate **only one place** responsible for generating the same metric set unless special requirements dictate otherwise. If both Tempo's metrics-generator and Alloy/Collector emit metrics for the same traffic, risks include:
- Emitting multiple series with differing labels causing `sum` queries to double-count.
- Writing duplicate/out-of-order samples when multiple writers share one label set.
- Increasing cardinality, compute, and cost.
- Incorrect or unstable dashboard rates/error rates.

### 8.3. Choosing Where to Generate Metrics When Sampling Is Active

| Generation Location | What Metrics Reflect | Limitations |
|---|---|---|
| Tempo metrics-generator after ingest | Spans received by Tempo | If upstream already head-sampled/dropped, metrics reflect only retained subset |
| Alloy/Collector before sampling | Spans seen by collector prior to sampling | Must ensure collector actually receives complete data without earlier drops |
| Alloy/Collector after sampling | Remaining spans after sampling | Metrics reflect the sample, not true total traffic |

Sampling reduces stored traces; it does not change the application's actual traffic volume. If you need **request rates/error rates close to full traffic**, place metrics generation where it receives spans before impactful sampling/drops, or use independently verified metrics instrumentation.

### 8.4. Remote Write and Prometheus-Compatible Backends

Metrics-generator writes metrics via the **Prometheus remote-write protocol** to a metrics backend. That backend can be Prometheus, Grafana Mimir, or a compatible service. Verify:
- Remote-write endpoint/tenant and credentials.
- Network/queue/retry health.
- Retention and scrape/query availability.
- Labels/dimensions and cardinality.
- Whether metric names appear in the backend.
- Whether the Grafana data source points to the right backend.

If traces exist in Tempo while metrics are missing in Prometheus, Service Graph view may be empty even while trace view works.
## 9. Span Metrics and Service Graph Metrics Differ

Both metric families derive from spans, yet they measure two different objects.

| Metric Family | Measured Object | Typical Dimensions | Question |
|---|---|---|---|
| Span metrics | Individual spans/operations | Service, span name, kind, status, custom attrs | Which operation is busy/failing/slow? |
| Service graph metrics | Edges between services/components | Client, server, peer/component, status/direction per processor | Which service calls which, and which edge is failing/slow? |
| Host info | Host/resource metadata | Host ID, node name, source | Which host did the span come from? |

### 9.1. Span Metrics Produce RED

RED stands for:
- **Rate:** operations/requests per second.
- **Errors:** failed operations or rate of spans marked error.
- **Duration:** distribution of operation execution time, typically using histograms to compute quantiles.

A span metrics processor can emit:
- Counters for call counts.
- Histograms for duration.

Specific metric names and labels depend on version/configuration; common examples are `traces_spanmetrics_calls_total` and corresponding duration histograms. Grafana can display rate, error rate, and p90/p95/p99 by span name or filters.

### 9.2. Service Graph Metrics Measure Edges

Example metric family:

```promql
traces_service_graph_request_total{
  client="checkout",
  server="payment"
}
```

This counts requests between the two sides recognized by the processor. Failed requests typically use `traces_service_graph_request_failed_total`. The service graph processor also provides server-side duration histograms `traces_service_graph_request_server_seconds` and client-side histograms `traces_service_graph_request_client_seconds`; these histograms show that the two sides measure different intervals.

Rate can be queried with:

```promql
sum by (client, server) (
  rate(
    traces_service_graph_request_total[5m]
  )
)
```

Illustrative query; verify metric names/labels in your actual backend. Do not assume every Tempo/Alloy version emits identical naming or dimensions.

### 9.3. Do Not Substitute Span Metrics for Service Graphs

Operation-level span metrics can show that `payment POST /charge` is slow, yet they do not by themselves fully identify which caller is driving that load. The service graph edge `checkout → payment` shows the aggregated caller/callee relationship. Both perspectives complement each other.

Conversely, a service graph edge does not show internal operations inside `payment`; to inspect specific DB queries or retries, open the span tree and matching traces.

## 10. RED Metrics on Graphs: Reading Units Correctly

| Metric | Meaning | How to Read |
|---|---|---|
| Request Rate | Calls/requests on edge per second | How many requests/s does edge checkout → payment receive? |
| Error Rate | Failed requests/span calls per processor semantics | Which edge has many errors or a high error rate? |
| Duration | Distribution of measured span/request times | What is p90/p95 duration of the edge/operation? |

Some Service Graph views display a span metrics table alongside the node graph. Selecting Rate/Error Rate/Duration or a node/edge can open related metric query details or traces, depending on Grafana version.

### 10.1. Rate Differs from Total Count

If `rate()` returns 12 requests/s over 5 minutes, that is an **average per-second rate over the window**, not 12 total requests. Total requests in the window can be estimated via counter increase, provided the right counter, window, and semantics are used.

### 10.2. Error Rate Can Be Errors/Second, Not a Percentage

A table column labeled "Error Rate" may represent failed requests/s or a ratio metric depending on visualization/query. Read the unit/tooltip/query. Never interpret 0.5 errors/s as **5%**.

If you need error percentage, calculate:

\[
\mathrm{error\ percentage} =
100 \times \frac{\mathrm{failed\ requests}}{\mathrm{all\ requests}}
\]

with numerator and denominator sharing the exact same edge, time window, sampling policy, and label scope. If the denominator is 0, the ratio is undefined; do not automatically turn it into 0%.

### 10.3. Duration Quantiles Are Not Max or Average

p90 duration = 90% of observations have durations less than or equal to the p90 threshold per histogram/quantile computation. It is not the max, not the average, and does not mean every request is that slow.

### 10.4. Span-Derived Metrics Do Not Always Equal Application Metrics

Service graph/RED metrics are based on **recognized and retained spans**. Compared with Prometheus application counters, numbers may differ because of:
- Sampling or dropped spans.
- Inconsistent instrumentation between client and server.
- Retries counted at different layers.
- One request creating multiple spans.
- Incomplete edge pairing.
- Differences in time alignment/aggregation.

Never treat trace-derived metrics as exact system-wide counts without verifying sampling and completeness.
## 11. Configuring Service Graph in Grafana

Displaying Service Graph requires both **traces** and **metrics generated from traces**. Simply configuring a Tempo data source for trace search is not enough.

### 11.1. Input Prerequisites

| Component | Requirement |
|---|---|
| Application | Instruments spans with proper service identity and span kind |
| Context propagation | Client/server or producer/consumer spans have relationships enabling pairing |
| Metrics generation | Tempo metrics-generator or Alloy/Collector generates both service graph metrics and span metrics |
| Metrics backend | Prometheus-compatible backend receives metrics |
| Tempo data source | Grafana connects to the right Tempo |
| Service Graph settings | Tempo data source links to the metrics data source storing graph metrics |
| Permissions | User has permissions to query both traces and metrics backend |
| Time range | Data exists within selected window |

### 11.2. Enabling Generation in Tempo

In self-managed deployments:
1. Enable Tempo **metrics-generator** per deployment mode.
2. Enable **service-graphs** and **span-metrics** processors per corresponding config; processors may be disabled by default, so verify the enabled list.
3. Configure remote write to the Prometheus-compatible backend.
4. Check that the generator receives spans, queue/lag, and remote write have no errors. If metrics-generator was only enabled today, it will not retroactively generate metrics for traces ingested earlier.
5. Verify service graph/span metrics appear in the backend.
6. Monitor cardinality and retention.

Processor names/YAML structure can vary by Tempo version and mode (monolithic/microservices). Use configuration docs matching your exact version rather than copying an outdated snippet into production unchecked.

### 11.3. Configuring via Grafana Alloy

If generating metrics in Alloy, configure the pipeline to:
- Receive OTLP traces.
- Run appropriate service graph connector/processor and span metrics processor.
- Send traces to Tempo if storage/querying is needed.
- Send generated metrics to the Prometheus-compatible backend.
- Verify placement of sampling processors relative to metrics generation.
- Avoid configuring two paths emitting the same metric set unintentionally.

Alloy component names and config properties change across releases. Check the Alloy component reference for your deployed version.

### 11.4. Linking the Metrics Data Source in Tempo Data Source

In Grafana:
1. Open **Connections / Data sources** (menu may vary by version).
2. Select the active Tempo data source.
3. Open **Service Graph** or relevant additional settings.
4. Select the Prometheus data source receiving service graph/span metrics.
5. Check span metrics and service graph metrics configuration per data source version.
6. Click Save & test if offered by the UI.
7. Open Explore/Service Graph view and select a time range containing data.

Avoid accidentally selecting a Prometheus data source from another environment, another tenant, or a backend holding only application metrics without trace-derived metrics.

### 11.5. Service Graph View Differs from Node Graph Panel

- Tempo's **Service Graph view** is a prebuilt experience reading span/service graph metrics and displaying RED tables alongside a node graph.
- **Node graph panel** is a general Grafana visualization that consumes nodes/edges data frames matching a required schema.
- A trace view/waterfall is not a Node graph panel.
- Service graph data requires a metrics backend and mapping; the Node graph panel does not automatically infer topology from any arbitrary trace query.

To build custom dashboards, you can query graph metrics in Prometheus and shape them into a node/edge data frame, provided dimensions and mappings are preserved accurately.

## 12. Finding Specific Traces: Search, TraceQL, and Trace View

Service Graph reveals which service pair/operation warrants attention. Next, open traces to inspect span trees.

### 12.1. Search Query Builder

In Explore with the Tempo data source:
1. Select query type **Search**.
2. Choose available service name, span name, duration, or attributes.
3. Set an appropriate time range.
4. Run the query.
5. Select a trace ID to open the trace diagram.
6. Select a span result if you want to open the trace focused on that span.

Search filters traces by common criteria. Results can be capped by query limits and span limits.

### 12.2. TraceQL Editor

When structural span filters or parent/child relationships are needed, use TraceQL. For example, finding error spans of the frontend service:

```traceql
{ resource.service.name = "frontend" && span:status = error }
```

A query finding span operations slower than 500 ms:

```traceql
{ resource.service.name = "payment" && span:duration > 500ms }
```

To find traces whose total timespan from first span to last span exceeds 2 seconds, use the trace-level intrinsic:

```traceql
{ trace:duration > 2s }
```

In TraceQL, unscoped `duration` is an alias for `span:duration`, not whole-trace duration. Explicitly choose `span:duration` or `trace:duration` to avoid confusing operation latency with end-to-end trace duration.

TraceQL queries return spansets and matching traces. Pick **Traces** or **Spans** table format according to your goal:
- Traces: view trace-level results.
- Spans: flatten span rows to compare/transform individual spans.
  
Syntax, intrinsic fields, and attribute scopes must follow your TraceQL version. Examples are learning scaffolds; editor autocomplete and version docs are the verification source.

### 12.3. Structural Queries Differ from Service Graph Queries

TraceQL can find spans with parent/child relationships within a trace and filter span sets. Service Graph view queries aggregated topology metrics. A TraceQL query does not create remote-write metrics or service graphs if pipeline generation is unconfigured.

For example, finding traces where frontend has a descendant span in payment and that payment span failed:

```traceql
{ resource.service.name = "frontend" } >> { resource.service.name = "payment" && status = error }
```

The `>>` operator expresses a descendant relationship inside a trace. It queries call chains of matching traces; it does not produce aggregated node/edge topology like Service Graph.

### 12.4. Search Does Not Necessarily Return the Newest Traces

Tempo search may scan in parallel across the time range and return the first results reaching the limit. Thus default results may not be the newest traces. When the newest traces are needed, use the TraceQL hint `with (most_recent=true)` if supported by your version; e.g., `{ status = error } with (most_recent=true)`. This hint forces Tempo to search deeper and costs more than default fast search; check version/documentation before placing it in routine dashboards.

Never treat a capped search result as proof that **no other traces exist**.

### 12.5. Trace ID and Span ID in Dashboards

You can use a `traceId` dashboard variable to open a specific trace in Traces visualization or a compatible panel. Grafana's Traces panel can accept Trace ID via variables/queries. From a TraceQL results table, a data link can pass a row's `traceID` field to the dashboard variable.

When configuring:
- Keep Trace ID as a string.
- Verify the exact field name in the data frame.
- Pass the exact target UID/slug and variable.
- Preserve time range if needed by the query.
- Verify users have access to the Tempo data source.

Never pass `spanID` into a `traceId` variable or vice versa.
## 13. Reading Service Graph: Nodes, Edges, and Topology Over Time

### 13.1. Edge Direction

An edge `checkout → payment` indicates checkout is the client/caller side and payment is the server/callee side per processor inference rules. Reading direction accurately identifies where requests originate and where they are handled.

However:
- An edge may represent HTTP/RPC, messaging, or database interactions per convention.
- Not every edge is a synchronous request.
- A node name may be a service, database component, or inferred peer.
- A database node does not necessarily correspond to a service with its own process.
- Check tooltips/edge metadata for direction, type, and metrics.

### 13.2. Edge Metrics Are Not a Span Tree

For example, Service Graph displays:
- checkout → payment: 80 req/s, error rate 2.5%, p90 430 ms.
- checkout → inventory: 35 req/s, error rate 0.1%, p90 90 ms.

These are **aggregated metrics** by edge/time range. You cannot conclude which specific request took 430 ms from p90 alone. Open related traces to inspect actual spans and find sample requests matching that duration/error.

### 13.3. Node Metrics and Edge Metrics

A service may have multiple incoming/outgoing edges. If the payment node shows a high error rate:
- Check incoming edges to payment to identify callers.
- Check outgoing edges from payment → database/other services to find downstream issues.
- Open span metrics by operation to locate failing routes/operations.
- Pick related traces to inspect individual requests.

Do not add error rates across multiple edges to compute a node error rate when denominators/populations differ.

### 13.4. Historical Topology

Service Graph can change across time ranges:
- Deployments add/remove services or dependencies.
- Feature flags alter call flows.
- A background job starts generating new traffic.
- Sampling/telemetry pipelines change.
- A dependency is only called hourly or for specific request types.

If the graph looks different from yesterday, check time range, metrics generation, sampling, and service naming before concluding the architecture changed.

### 13.5. Service Identity and Duplicate Nodes

OpenTelemetry uses the `service.name` resource attribute as a primary service identifier. If a service emits spans named:
- `checkout-api` on pod A.
- `checkout` on pod B.
- `checkout-v2` in a new release.

The graph may show separate nodes even though operators view them as one service. Standardize service identity, environment, namespace, and deployment metadata per conventions.

Never merge differing service names with a transformation just to make the graph look tidy; confirm they truly share the same service/ownership before consolidating.

## 14. Correlation: From Service Graph to Traces, Logs, and Metrics

Service Graph only reveals **which edge to investigate**. Trace view inspects specific requests; Loki provides log events; Prometheus provides system/app metrics.

### 14.1. From Edge to Trace

In Service Graph view, you can select nodes/edges or span metrics rows to open matching details/traces depending on version and configuration. Workflow:

1. Select an edge with abnormal request rate, error rate, or duration.
2. Note client/service, server/service, operation filters, and time range.
3. Use links/trace search if provided by Service Graph view.
4. Open a matching trace in Tempo.
5. Inspect the root span and child spans associated with that edge.
6. Compare multiple traces to distinguish a single outlier from a repeating pattern.

If you open only one trace, do not conclude it represents every request on that edge.

### 14.2. Trace to Logs

To open logs associated with a span:
- The trace/span must have attributes or context usable for linking logs.
- Logs must contain trace ID/span ID or a corresponding correlation field.
- Tempo and Loki data sources must have matching correlation/data links configured.
- The user needs access permissions to both data sources.
- Timestamps/time range and tenants must align.

A trace may have no corresponding logs if the app does not log, logs are sampled/filtered, or retention differs. Missing logs do not prove the span did not execute.

### 14.3. Trace to Metrics and Exemplars

Traces can link with metrics via:
- **Trace to metrics** queries from span time/service/attributes.
- **Exemplars**: selected metric samples carrying trace IDs to open sample traces.
- Data links or correlation configurations.

Exemplars do not mean every metric sample carries a trace ID. Exemplar frequency and trace retention depend on instrumentation/backend. If no link exists, you can query metrics manually with the same service/time window and open traces via TraceQL/Search.

### 14.4. Standardizing Labels/Attributes Across Signals

| Concept | Metrics | Logs | Traces |
|---|---|---|---|
| Service | `service`/label per convention | `service_name` or matching label | Resource `service.name` |
| Environment | `environment` | `environment` | Resource attribute |
| Cluster | `cluster` | `cluster` | Resource attribute |
| Operation | route/operation label if present | log field if present | Span name/attribute |
| Trace ID | Exemplar/label if designed appropriately | field in log | Trace ID |
| Request ID | Avoid as metric label | log field | span attribute if present |

Field names may differ across systems. Design consistent mappings; never add `trace_id`/`request_id` wholesale as Prometheus labels because cardinality explodes quickly.

### 14.5. Distinguishing Correlation from Causality

If a metric spike, log errors, and trace errors appear at the same time, they have **temporal correlation**. To establish causality:
- Compare span ordering within traces.
- Identify which service originated the error first.
- Check downstream/upstream.
- Cross-check deployment/config changes.
- Inspect multiple traces and metric windows.
- Check retries/circuit breakers and clock skew.

Never conclude an upstream service in the graph is always the root cause; edges only depict communication.

## 15. When to Use Span Tree vs. Service Graph?

| Situation | Where to Start? | Where to Continue? |
|---|---|---|
| One specific request is slow | Trace view/span tree | Span details, critical path, logs |
| Many requests to payment fail | Service Graph/span metrics | Pick edge/operation then open traces |
| Unsure which service calls database | Service Graph | Span tree to inspect query/operation |
| A trace is missing child spans | Trace view | Check propagation/instrumentation/collector |
| Topology shifted across deployments | Service Graph with absolute ranges | Compare metrics, service identity, and traces |
| A span has an exception event | Trace view | Logs/context, source code, metrics |
| An edge shows high p95 latency | Service Graph | Traces for same service pair/time window |
| Need the call chain of a request | Trace view | Root → children → links |
| Need to know callers of a service | Service Graph | Incoming edges and trace samples |

### 15.1. Do Not Pick the Wrong View for the Question

- Asking **"what did this request call?"** → Trace tree.
- Asking **"which service calls this service?"** → Service Graph.
- Asking **"which operation is slow across many requests?"** → Span metrics/RED.
- Asking **"which log explains the error?"** → Loki linked from the span.
- Asking **"did system traffic drop?"** → Prometheus/app metrics; trace-derived rate only when sampling/completeness fit.
## 16. Troubleshooting: Span Tree and Service Graph Disagree

### 16.1. Traces Exist Yet Service Graph Is Empty

Check in order:

1. Is metrics-generator or Alloy service graph processor enabled?
2. Are span metrics and service graph metrics being generated?
3. Are metrics remote-written successfully to the Prometheus-compatible backend?
4. Does querying the backend show graph/span metric families in the time range?
   - For Tempo metrics-generator, you can check whether `tempo_metrics_generator_registry_active_series` is greater than 0.
   - Check whether `prometheus_remote_storage_samples_failed_total` is rising continuously; this metric helps detect remote-write failures.
   - Directly query `traces_service_graph_request_total` and `traces_spanmetrics_calls_total` if your setup uses those default names.
5. Is the Tempo data source linked to the right metrics data source?
6. Does the time picker cover when spans were ingested/generated?
7. Does the user have permission to query the backend?
8. Are labels/dimensions filtered or mismatched?

**Working trace search does not prove Service Graph metrics are configured.**

### 16.2. Truncated Span Tree or Missing Downstream Service Spans

Possible causes:
- Trace context was not propagated over HTTP/RPC/messages.
- Downstream is uninstrumented or its exporter is not sending spans.
- Spans were dropped/filtered in SDK/collector.
- Parent context was not passed cleanly.
- Sampling kept the root yet dropped related spans (depending on sampling strategy).
- Trace query time range/tenant/retention is wrong.
- Trace backend has not finished ingesting all related spans.

Do not conclude downstream was not called merely because child spans are absent; cross-check logs/metrics/gateway and instrumentation.

### 16.3. Service Graph Missing Edges or Showing Unexpected Nodes

| Symptom | Possible Cause | Check |
|---|---|---|
| Client span exists yet no edge | Missing server span or pair mismatch | Span kind, trace context, peer identity |
| Server span exists yet no client | Client instrumentation missing/dropped | SDK/collector and client span |
| Edge to `unknown`/unexpected node | Missing service/db attributes | `service.name`, db semantic attrs |
| Service node split in two | Inconsistent service names | Resource attributes/version/environment |
| Edge rate lower than app counters | Different sampling/drops/pairing | Metrics generation location and coverage |
| Abnormally high edge rate | Duplicate processors/remote write or retries | Check for two generation paths |
| Edge disappears in older time range | Retention or metrics did not backfill | Metrics backend retention |
| Graph shows only partial topology | Filters/permissions/cardinality/query limits | Data source config and graph filters |

### 16.4. Graph Duration Differs from Sample Trace Duration

Graphs can show p90/p95 across spans in a time window; trace view shows the duration of **one trace**. Do not expect the two numbers to match.

Comparisons require:
- Same operation/span kind/edge scope.
- Same time range.
- Same percentile/aggregation.
- Same sampling policy and dimensions.
- Understanding which span duration the metric generator records.

### 16.5. Search Returns Different Results Across Two Runs

Tempo search can be non-deterministic when results exceed the query limit because it returns the first batch of matches from parallel scans. Narrow the time range, filter service/span/duration, raise limits within allowed bounds, or use TraceQL options supporting recency. Never use returned order to deduce chronology of an entire incident.

### 16.6. TraceQL Returns Empty Results

Check:
- Right Tempo data source/tenant.
- Time range covers the event.
- Right resource attribute vs. span attribute scope.
- Status spelling/intrinsic syntax per TraceQL version.
- Span limits/trace limits.
- Trace retention and ingest delay.

Test a simple query first, then add conditions step by step. Never change the entire expression at once.

## 17. Cardinality, Sampling, Retention, and Topology Quality

### 17.1. Cardinality Grows with Dimensions

Span metrics can add dimensions such as service name, operation/span name, span kind, status code, and custom attributes. Each multi-valued dimension increases time series count. Fields like request ID, trace ID, user ID, raw URL, or SQL literals can explode cardinality.

Service graphs also scale cardinality by client/server/component pairs. Ensure you:
- Use low-cardinality service identities and operation names.
- Avoid putting user/request/trace IDs into dimensions.
- Normalize route templates instead of URLs containing path IDs.
- Limit custom dimensions.
- Run cardinality analysis/dry runs per Tempo docs.
- Monitor active series and metrics backend limits.

### 17.2. Sampling Affects Trace Trees and Graphs Differently

| Impact | Trace View | Service Graph |
|---|---|---|
| Head sampling before collector metrics | Some traces are not stored | If metrics generation runs after sampling, metrics also miss those requests |
| Metrics generation before sampling | Traces can still be reduced | Metrics can represent more spans |
| Tail sampling | Traces kept/dropped after spans arrive | Metrics generation placement decides whether measured before or after decision |
| Mid-pipeline span drop | Tree may miss branches | Edge pairs may fail to match |
| Trace retention expired | Trace ID can no longer open | Metrics may still remain in Prometheus |

Metrics and traces have different retentions. A graph edge may still have historical numbers after sample traces expire past retention; conversely, traces may remain in Tempo while the metrics backend did not retain that window.

With **ratio-based sampling**, Tempo metrics-generator can scale certain metrics if spans carry a sampling ratio attribute and `span_multiplier_key` points to that attribute. This is not an automatic inference of lost traffic; the ratio must be recorded accurately on spans. This does not apply identically to tail sampling, where keep decisions depend on trace content.

### 17.3. Clock Skew and Span Timing

Spans across multiple processes/hosts rely on system clocks. Clock skew can cause:
- Child spans to appear to start before parents.
- Negative intervals or abnormal overlaps on timelines.
- Divergent durations between client and server.
- Hard-to-compare trace durations and metric durations.

Check NTP/clock synchronization, timestamp sources, and exporters. Never manually alter tree ordering based on waterfall bars when parent IDs already define structure; the tree primarily follows **parent references**, while the timeline follows timestamps.

### 17.4. Retries and Edge Counts

One request from checkout to payment may retry 3 times. The trace can contain 3 client spans/payment server spans; the service graph edge request count may reflect **paired calls** per processor semantics, not necessarily user transactions at checkout.

Explicitly define whether "request" means an incoming business request, outgoing RPC call, message delivery, or database call. Do not directly compare counters across different layers without conversion.

### 17.5. Do Not Treat the Graph as an Official Inventory Diagram

Service Graph displays only relationships inferred from eligible telemetry in the time range. Rare, uncalled, sampled/dropped, or uninstrumented dependencies may not appear. Use a service catalog/CMDB/architecture map when a **complete inventory of expected services** is needed, then compare against the observed graph.
## 18. Investigation Scenario: Payment Slow Across Multiple Requests

### 18.1. Observations from Service Graph

In the 10:00–10:30 UTC time range, Service Graph shows the checkout → payment edge:
- Request rate climbed from a 40 baseline to 90 calls/s.
- Error rate climbed.
- p90 duration is higher than normal.
- The checkout → inventory edge remained nearly stable.

Numbers are **simulated**. They only tell you the checkout/payment edge had issues in that window; they do not yet prove payment is the root cause.

### 18.2. Pivoting to Specific Traces

1. Select the checkout → payment edge or related span metrics.
2. Use links/search to find traces containing matching span operations.
3. Filter payment service, high duration, or error status.
4. Open a trace and read the root span.
5. Inspect payment child/client/server spans.
6. Check database spans, retry events, HTTP statuses, exceptions, and peer attributes.
7. Check the critical path to see which span drives end-to-end latency.
8. Repeat across multiple traces, not just one request.

### 18.3. Correlating with Logs and Metrics

- Open Loki logs by payment service, time range, and trace ID if logs have a correlation field.
- Check Prometheus application counters/latency histograms to compare with trace-derived metrics.
- Check DB metrics, connection pools, saturation, and error counters.
- Verify deployment/config changes and other dependencies.
- Record verified evidence separately from hypotheses.

### 18.4. A Proportionate Conclusion

Example of a sound conclusion:

> Between 10:00–10:30 UTC, the checkout → payment edge showed increased p90 duration and error rate in trace-derived metrics. Multiple sample traces show prolonged payment server spans with exceptions when calling the database. Prometheus database pool metrics also show increased saturation in the same window. This evidence supports the hypothesis that the database pool is a contributing factor; configuration/traffic changes must still be verified before concluding final root cause.

Do not conclude "payment is the root cause" merely because the payment node is red. The fault may originate in a downstream dependency or a shift in request shape/traffic mix.

## 19. Lab Exercise: Distinguishing Span Trees and Service Graphs

### Lab Prerequisites

Requires Grafana with a Tempo data source and multi-span traces across at least two services. Practicing Service Graph view additionally requires service graph/span metrics generated by Tempo metrics-generator or Grafana Alloy/Collector and written to a Prometheus-compatible backend linked in the Tempo data source.

If only trace storage is available, you can still practice the span tree portions; mark Service Graph steps lacking metrics as **NOT TESTED**, and never fabricate results.

### Part A — Reading a Trace Tree

1. Open Explore and select the Tempo data source.
2. Choose Search and filter appropriate service/span/time range.
3. Run the query and open a Trace ID.
4. Record Trace ID, root span, service, and total duration.
5. Expand child spans to inspect the parent-child tree.
6. Open a span and record span ID, parent ID, kind, status, attributes.
7. Check events/links if present.
8. Observe minimap/timeline and critical path.
9. Note overlapping/concurrent spans.
10. Explain why you do not sum all span durations to get trace duration.

### Part B — Verifying Structure and Context

1. Locate a related client span and server span.
2. Compare service identity, span kind, trace context, and parent relationship.
3. Check whether the trace ID is preserved across services.
4. Find a span link if the dataset includes batch/async processing.
5. Distinguish links from parent-child.
6. If downstream spans are missing, list instrumentation/propagation/drop/retention hypotheses.

### Part C — Opening Service Graph View

Perform only if metrics are generated:

1. Check Tempo metrics-generator/Alloy service graph processor.
2. Check span metrics and service graph metrics in the Prometheus-compatible backend.
3. Check that the Tempo data source links to the right metrics data source.
4. Open Service Graph view.
5. Choose the same time range as the trace investigation.
6. Inspect nodes, edges, rate, error rate, and duration.
7. Pick a checkout → payment edge and note edge direction.
8. Compare with a related specific trace.
9. Explain why edge metrics do not necessarily equal a sample trace's duration.

### Part D — Building a Verification Metric Query

If the backend has illustrative metric names:

```promql
sum by (client, server) (
  rate(traces_service_graph_request_total[5m])
)
```

Check:
- Does the metric exist?
- Are actual labels `client`/`server`?
- Does the query return series in the time range?
- Are there sampling/drops/duplicate generators?
- Is the unit requests/s or total count?

Do not copy assumed metric names/labels if your backend uses different naming.

### Part E — TraceQL

1. Open the TraceQL editor in Explore.
2. Find error spans by service.
3. Find spans with duration exceeding the lab threshold.
4. Try both Traces and Spans Table Formats.
5. Pick a span from results and open trace view.
6. Cross-check the span row against the tree.
7. Try narrowing time range and query limits.
8. Note that search result limits do not represent all traces.

### Part F — Multi-Signal Correlation

1. From a span with a trace ID, try opening related logs in Loki.
2. From a metric exemplar if present, try opening a trace.
3. Use matching service/environment/cluster/time range.
4. Compare event timestamps and ingestion/retention.
5. If log/trace links are missing, check correlation config and permissions.
6. Never infer missing logs/traces mean no request occurred.

### Part G — Save/Readback

1. Create a test dashboard with TraceQL/Trace visualization or a compatible panel.
2. Use a Trace ID variable if opening a specific trace is needed.
3. Add a data link from the right trace result field.
4. Save and reload.
5. Test with a Viewer having data source permissions.
6. If the dashboard is provisioned, verify source-of-truth/readback.
7. Mark steps lacking sources/permissions as NOT TESTED.

### Acceptance Sheet

| Code | Pass Criterion |
|---|---|
| **AC-01** | Defines trace, span, root span, and child span |
| **AC-02** | Distinguishes Trace ID from Span ID |
| **AC-03** | Reads parent-child accurately in trace tree |
| **AC-04** | Distinguishes span links from parent-child |
| **AC-05** | Reads timeline/duration without summing overlapping durations |
| **AC-06** | Understands critical path and UNSET span status |
| **AC-07** | Defines Service Graph nodes/edges |
| **AC-08** | Distinguishes aggregated graph from one trace tree |
| **AC-09** | Explains how client/server and producer/consumer spans are paired |
| **AC-10** | States metrics-generator or Alloy prerequisites for graph generation |
| **AC-11** | Verifies Prometheus-compatible backend and data source link |
| **AC-12** | Distinguishes span metrics from service graph metrics |
| **AC-13** | Reads RED metrics and units accurately |
| **AC-14** | Explains sampling, missing spans, retention, and cardinality |
| **AC-15** | Uses Explore/Search/TraceQL to open specific traces |
| **AC-16** | Correlates logs/metrics when trace IDs/exemplars exist |
| **AC-17** | Diagnoses empty graphs/missing edges along the pipeline |
| **AC-18** | Verifies Save/reload/dashboard variables/RBAC/provisioning |
## 20. Checklist Before Handing Over a Trace Dashboard

- [ ] Clearly defined whether the dashboard answers questions about one trace or multi-service topology.
- [ ] Trace ID and Span ID are clearly distinguished.
- [ ] Parent-child relationships are read from span context, not inferred solely from screen position.
- [ ] Span links are distinguished from parent-child.
- [ ] Root span, start time, duration, and status have clear meanings.
- [ ] Overlapping durations are not summed to infer end-to-end duration.
- [ ] Critical path is used per visualization/version semantics.
- [ ] UNSET status is not automatically called OK.
- [ ] Service Graph is explained as aggregated topology from eligible spans.
- [ ] Client/server or producer/consumer edge direction is verified.
- [ ] Database nodes have sufficient attributes for identification.
- [ ] Metrics-generator or Alloy service graph processor is configured if graphs are needed.
- [ ] Span metrics and service graph metrics exist in the Prometheus-compatible backend.
- [ ] Tempo data source links to the right metrics data source.
- [ ] Sampling location and completeness are documented clearly.
- [ ] No two processors unintentionally emit duplicate metrics.
- [ ] Cardinality dimensions avoid unnecessary request/trace/user IDs.
- [ ] Time range, tenant, service identity, and filters stay consistent.
- [ ] RED metrics have clear units/aggregations; rate is not confused with count or percent.
- [ ] TraceQL/Search query limits are not mistaken for all traces.
- [ ] Correlation links to Loki/Prometheus/Tempo are tested with Viewer permissions.
- [ ] No PII/secrets placed into span attributes or URLs.
- [ ] Trace and metrics backend retentions are accounted for separately.
- [ ] Dashboard Save/reload and variables are tested.
- [ ] Provisioning source-of-truth/readback passes where applicable.

## 21. Self-Check Questions

1. How do traces and spans differ?
2. Can one Trace ID contain spans from multiple services?
3. How does a root span differ from a child span?
4. What does Parent Span ID indicate?
5. How does a span link differ from a parent-child relationship?
6. Why might a batch consumer need span links?
7. Why is trace context propagation important?
8. Which UI components does Trace view display?
9. How does a waterfall timeline represent duration?
10. Why shouldn't you sum durations of all spans to compute trace duration?
11. What is the critical path, and why isn't the longest span always on the critical path?
12. Does UNSET status prove an operation succeeded?
13. What do Service Graph nodes and edges represent?
14. Why can a service graph edge aggregate many traces?
15. How do a span tree and a service graph differ in scope and relationships?
16. Which span kind pairs help infer a service graph edge?
17. What kinds of attributes does a database node need to be identified?
18. Why doesn't an INTERNAL span usually create a service-to-service edge?
19. Is metrics-generator in Tempo a mandatory component?
20. Where in the pipeline can Grafana Alloy generate service graph/span metrics?
21. Why must a Prometheus-compatible data source be linked to the Tempo data source?
22. How do span metrics differ from service graph metrics?
23. Which signals does RED stand for?
24. Is Error Rate on a graph always a percentage?
25. How does p90 duration differ from max and average?
26. How does sampling prior to metrics generation affect graph metrics?
27. Why can two processors generating metrics double-count?
28. Why shouldn't `request_id`/`trace_id` be default metric dimensions?
29. Why doesn't a missing edge on a graph prove services never communicate?
30. What causes can truncate a trace tree?
31. Why can Tempo Search return different lists across two runs?
32. How does TraceQL help when querying span relationships?
33. From an abnormal edge, what workflow helps find specific traces?
34. How do you link a span with Loki logs and Prometheus metrics?
35. Why doesn't temporal correlation automatically prove causality?
36. When should you use Trace view vs. Service Graph?
37. Why doesn't a service graph replace a service catalog/CMDB?
38. What phenomenon can differing trace and metrics retentions create?
39. How can clock skew make a timeline look abnormal?
40. What evidence is needed before concluding a service is the root cause of an incident?

## Key Takeaways

A **span tree** describes the operations belonging to **one trace**, with root span, child spans, parent IDs, timeline, status, attributes, events, and links. It helps investigate a specific request, locate slow/failed operations, and read the critical path. Span links can connect causal relationships that do not fit a simple parent-child tree.

A **service dependency graph** describes **aggregated communication topology across services/components** within a time range. It is inferred from eligible span pairs and usually relies on metrics generated by Tempo metrics-generator or Grafana Alloy/Collector, then written to a Prometheus-compatible backend. Grafana needs access to Tempo traces and the right metrics data source to render Service Graph view.

The two views complement each other: the graph helps spot edges/services worth inspecting; the span tree helps explain specific requests. Always verify sampling, span pairing, service identity, cardinality, retention, units, and access permissions. Never treat a graph as a complete inventory, never treat one trace as representative of all requests, and never conclude root cause from node/edge colors alone.

## References

- [Grafana Docs — Traces in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/trace-integration/): trace header, minimap, timeline, span details, and critical path.
- [Grafana Docs — Traces visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/traces/): Traces panel and Trace ID dashboard variable.
- [Grafana Tempo Docs — Visualize tracing data](https://grafana.com/docs/tempo/latest/visualize-traces/): Search, TraceQL, RED metrics, exemplars, and Service Graph view.
- [Grafana Tempo Docs — Service graphs](https://grafana.com/docs/tempo/latest/metrics-from-traces/service_graphs/): how the processor infers service topology from span pairs.
- [Grafana Tempo Docs — Enable service graphs](https://grafana.com/docs/tempo/latest/metrics-from-traces/service_graphs/enable-service-graphs/): enabling service graphs via metrics-generator or Grafana Alloy.
- [Grafana Tempo Docs — Metrics-generator](https://grafana.com/docs/tempo/latest/reference-tempo-architecture/components/metrics-generator/): role, receiving spans, and remote-writing to metrics backends.
- [Grafana Tempo Docs — Metrics-generator configuration examples](https://grafana.com/docs/tempo/latest/metrics-from-traces/metrics-generator/configuration-examples/): enabling processors, configuring remote write, and verifying metrics.
- [Grafana Tempo Docs — Choose where to generate metrics](https://grafana.com/docs/tempo/latest/metrics-from-traces/where-to-generate-metrics/): impact of sampling and metrics generation placement.
- [Grafana Tempo Docs — Service graph view](https://grafana.com/docs/tempo/latest/metrics-from-traces/service_graphs/service-graph-view/): RED metrics table, node graph, and drill-down actions.
- [Grafana Docs — Service Graph and Service Graph view](https://grafana.com/docs/grafana/latest/datasources/tempo/service-graph/): data source configuration prerequisites and metric families.
- [Grafana Docs — TraceQL editor](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/traceql-editor/): querying parent/child structures and spansets.
- [Grafana Tempo Docs — Construct TraceQL queries](https://grafana.com/docs/tempo/latest/traceql/construct-traceql-queries/): intrinsic fields, scopes, and structural operators; distinguishing `span:duration` from `trace:duration`.
- [Grafana Docs — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/): Search, TraceQL, Service Graph, and trace correlation capabilities.
- [OpenTelemetry — Trace data model](https://opentelemetry.io/docs/specs/otel/trace/data-model/): trace/span IDs, parent-child, and span links.
- [OpenTelemetry — Tracing API](https://opentelemetry.io/docs/specs/otel/trace/api/): root/child spans, status semantics, and link behavior.
- [OpenTelemetry — Traces concepts](https://opentelemetry.io/docs/concepts/signals/traces/): spans, attributes, events, links, and status.
