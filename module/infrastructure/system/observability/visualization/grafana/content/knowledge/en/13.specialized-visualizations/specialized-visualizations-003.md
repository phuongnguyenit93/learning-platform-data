# Use Node graph for nodes and directed relationships

In a microservices system, knowing that `checkout` has an elevated HTTP 5xx rate is not enough to identify which step to investigate next. On-call engineers also want to know **which services checkout is calling**, how traffic flows across each relationship, and which edge exhibits errors or anomalous latency. A **Node graph** in Grafana can represent entities as **nodes** and relationships between them as **directed edges**, helping explore dependency structure before diving into Time series, logs, or traces.

This lesson belongs to the **Specialized Visualizations** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. In this module, Grafana is used to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; and Explore, panels, variables, transformations, signal linking, permissions, and provisioning are used for incident analysis. The content below focuses on how to **model, supply data for, configure, and read a Node graph** when nodes have *directed* relationships, especially service-to-service call maps.

After this lesson, you can:

- Distinguish **node**, **edge**, identifiers, relationship direction, and node-level/edge-level attributes.
- Determine when Node graph is more suitable than Time series, Table, State timeline, or Trace waterfall.
- Prepare consistent-key **nodes** and **edges** datasets for a Node graph panel.
- Map `client → server` relationships from telemetry, verifying data sources and the meaning of RPS, error rate, and latency metrics.
- Configure coloring, sizing, statistics, and drilldown links without misleading viewers.
- Identify missing edge/node data, inverted relationship directions, topology changes, overly dense graphs, and limitations of sampled traces.
- Complete a lab exercise with clear verification criteria.

## 1. What does a Node graph represent?

A **directed graph** consists of:

- **Node (vertex):** the entity being modeled, such as a service, system, queue, database, or pipeline job.
- **Edge (directed relation):** a link from a **source** node to a **target** node, e.g., service A calls service B.
- **Attributes:** display name, status, traffic, error rate, latency, owner, or investigation link.
- **Measurement scope:** the environment, cluster, region, tenant, and time window represented by the graph.

Example convention where **arrows show client → server call direction**:

```mermaid
flowchart LR
    G["gateway"] --> C["checkout"]
    C --> I["inventory"]
    C --> P["payment"]
    I --> D["inventory-db"]
    P --> K["payment-gateway"]
```

From this diagram, we can ask: does checkout call inventory; how many requests/s flow along `checkout → inventory`; which edge concentrates returned errors? However, the diagram does **not** by itself prove that errors in inventory caused checkout errors. Drawing that conclusion requires checking timestamps, errors, traces, and business data.

### A directed graph is not necessarily a tree

Service graphs can have:

- **One-to-many:** checkout calls both inventory and payment.
- **Many-to-one:** checkout and catalog both call redis.
- **Cycles:** A calls B and B calls A in different flows; Node graph does not assume a DAG.
- **Multiple relationship types:** synchronous HTTP calls, asynchronous queue publish/consume, static dependencies, or data flows.

If multiple edge types are mixed, viewers need to know **what the arrows mean**. A `producer → queue` edge is not the same as a `caller → callee` edge. In systems with multiple interaction types, use distinguishing models/labels, separate panels, or explicit filters.

## 2. When should you use Node graph?

Node graph answers **“how do components relate to one another?”**—not every question needs a graph.

| Visualization | Suitable question | What not to expect |
| --- | --- | --- |
| **Node graph** | Which service calls which, and which edge shows anomalous signals? | Does not infer topology from a single metric alone; does not prove causality |
| **Time series** | When did RPS, 5xx, or p95 change? | Does not clearly show multi-dimensional dependency networks |
| **Table** | Compare RPS, 5xx, and latency across many edges/services | Hard to visualize the shape of the call network across components |
| **Stat/Gauge** | What is a prominent current KPI value? | Does not represent relationship networks |
| **State timeline/Status history** | How did each service's state change over time? | Does not necessarily show relationships between services |
| **Trace waterfall** | Which spans did a specific request traverse, and where did it spend time? | Not an aggregated map of all requests |
| **Logs in Explore** | What specific errors or messages occurred? | Does not auto-build a graph or prove overall relationships |

**Choose Node graph** when the number of entities and relationships fits comfortably within human visual tracking, and relationships themselves are the primary signal under investigation. If there are hundreds of services and thousands of tangled edges, scope down by environment, domain, team, or service group first. A massive unreadable graph is **no better than** a filtered Table with drilldown links.

## 3. Data model: two sets, nodes and edges

To render a graph, telemetry or dependency records must be shaped into a **list of nodes and a list of edges**. Grafana Node graph uses specialized data frame structures; certain plugins/query modes natively emit the right format, whereas a typical metrics query may only return numeric series. Check field names, extended options, and plugin capabilities for your running version.

### 3.1. Each node needs a unique ID

Example nodes set for one environment:

| id | title | subTitle | mainStat | secondaryStat |
| --- | --- | --- | --- | --- |
| `prod/gateway` | gateway | Edge ingress | 1.200 req/s | 0,4% 5xx |
| `prod/checkout` | checkout | Order domain | 320 req/s | 4,8% 5xx |
| `prod/inventory` | inventory | Stock domain | 210 req/s | 2,1% 5xx |
| `prod/payment` | payment | Payment domain | 95 req/s | 0,6% 5xx |

This is **illustrative data**, not real output from Prometheus. Important rules:

- `id` identifies the **entity** referenced by edges; it must be stable and **unique across the nodes set**.
- `title` is the human-readable name, which can be concise.
- `subTitle` or an equivalent description field (per version schema) helps explain the role.
- `mainStat` and `secondaryStat` are display attributes; units and measurements must be clear—never show two unrelated numbers without labels.

If both `staging/checkout` and `prod/checkout` exist, **do not reuse the same ID `checkout`** for two distinct nodes. Their display titles may match, but IDs must reflect at least the distinguishing scope (e.g., environment, service; add cluster if two clusters need independent display).

### 3.2. Each edge must have source and target

Example edges set, using the convention **source is caller, target is callee**:

| id | source | target | mainStat | secondaryStat |
| --- | --- | --- | --- | --- |
| `prod/gateway->checkout` | `prod/gateway` | `prod/checkout` | 300 calls/s | 4,8% error |
| `prod/checkout->inventory` | `prod/checkout` | `prod/inventory` | 180 calls/s | 3,1% error |
| `prod/checkout->payment` | `prod/checkout` | `prod/payment` | 75 calls/s | 0,7% error |

Where:

- `source` and `target` must **match exact `id` values** of the corresponding nodes when a node frame is provided.
- Edge `id` must also be **unique** within the edges set.
- Metrics on an edge describe **calls along that relationship**, not automatically the node's total metrics.
- When multiple relationship types exist between the same pair of nodes, assign distinct IDs per relationship type if you want them shown separately and the plugin supports it; otherwise, **aggregate at one agreed grain**.

For instance, `gateway → checkout` at 300 calls/s while the checkout node shows 320 req/s is not necessarily contradictory: checkout may receive traffic from another client, retries, different metric definitions, or different data coverage. Verify counting rules before explaining discrepancies.

### 3.3. IDs and join keys must be consistent

A conceptual identifier function might look like:

```text
node_id = environment + "/" + service
edge_id = node_id(source) + "->" + node_id(target)
```

If the graph spans multiple clusters, include `cluster` in the identifier:

```text
node_id = environment + "/" + cluster + "/" + service
```

Choosing keys is a **data modeling decision**. If IDs are too coarse, the graph merges services across environments. If IDs are too granular (every pod as a node in a system-wide graph), node counts explode and every deploy reshapes the topology even when business relationships stay unchanged.

### 3.4. Data frame structure required by Node graph

In Grafana versions supporting the **Node graph data API**, a common pattern is supplying two data frames identified as **`nodes`** and **`edges`**; the edges frame contains at least `id`, `source`, and `target`, and the nodes frame (when provided) contains `id` plus optional presentation fields. Some versions/query paths can infer nodes from edges, but **do not rely on implicit inference** when each node needs custom names, metrics, and attributes.

Conceptual **JSON model example**, not a complete Grafana DataFrame API export/import format:

```json
{
  "nodes": [
    {"id":"prod/gateway","title":"gateway","mainStat":"1200 req/s"},
    {"id":"prod/checkout","title":"checkout","mainStat":"320 req/s"},
    {"id":"prod/inventory","title":"inventory","mainStat":"210 req/s"}
  ],
  "edges": [
    {
      "id":"prod/gateway->checkout",
      "source":"prod/gateway",
      "target":"prod/checkout",
      "mainStat":"300 calls/s"
    },
    {
      "id":"prod/checkout->inventory",
      "source":"prod/checkout",
      "target":"prod/inventory",
      "mainStat":"180 calls/s"
    }
  ]
}
```

**Note:** This JSON illustrates **relationships and keys**, not a payload you can paste directly into Node graph. A plugin or data source must return **data frames matching the schema**, frame names, and field types expected by that version's panel. Not every Prometheus/Loki/Tempo query can produce these two frames simply by switching the panel type.

## 4. Which data belongs on nodes, and which on edges?

To prevent misleading graphs, define the **grain** and origin of every attribute clearly.

| Attribute | Node level | Edge level | Reason |
| --- | --- | --- | --- |
| Service name, team, ownership | Appropriate | Can supplement | Service identity and accountability |
| Total service request rate | Appropriate when measured accurately | Do not use for every edge | Total service RPS may include multiple clients |
| Calls/s client → server | Not total service volume | Appropriate | Measures a specific relationship |
| Service error rate | Appropriate when clearly defined | Not automatically every edge's error rate | Use matching numerator/denominator per source |
| Error rate of call A → B | Not automatically all of B's errors | Appropriate | Distinguishes client-side errors when calling a dependency |
| Service p95 latency | Appropriate if measured at ingress | Can have separate edge p95 | Avoids assigning overall p95 to individual edges |
| Duration of a single request | Not a general aggregate | Can be data from a single trace | Aggregated Node graph differs from Trace waterfall |
| Environment, region, cluster | Key/metadata | Filter scope | Ensures objects are compared in the same context |

For example, node `inventory` turns red because overall service error rate is high, while edge `checkout → inventory` shows few errors. The errors might come from another client; investigate **node-level** and **edge-level** signals separately. Coloring an entire node from one edge metric without documenting the rule can make viewers assume the server owns all faults.

## 5. Getting relationship data from telemetry: not every query is a topology

Prometheus stores metric series, Loki stores log streams, and Tempo stores traces. **Node graph needs a list of relationships**, not just isolated numbers. Several approaches exist:

1. **Static topology source:** service catalog, architecture management system, or dependency list maintained by operations.
2. **Dynamic call telemetry:** metrics labeled with source–destination (client/server), emitted by instrumentation, proxies, service meshes, or trace-to-metrics tools.
3. **Traces:** parent/child relationships between spans or client/server calls aggregated into a service graph via a suitable pipeline.
4. **Dedicated data source/plugin:** a backend or plugin returning frames natively compatible with Node graph.

These options differ in completeness and reliability. **Static topology** may include configured dependencies with zero live traffic; a **telemetry-derived graph** reflects only relationships observed within the corresponding window and pipeline.

### 5.1. Prometheus: metrics by client/server pair

In systems using Tempo **metrics-generator** and service graph features, call metrics may appear in Prometheus or compatible backends, typically with labels like `client` and `server`. Metric names and emission behavior vary by configuration and version, so verify in Explore.

Common example query when `traces_service_graph_request_total` actually exists:

```promql
sum by (client, server) (
  rate(
    traces_service_graph_request_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

The result is **calls/s series by client–server pair**, not automatically a Node graph data frame. Labels/sources can vary by instrumentation; if `environment` does not exist, the selector returns empty. Verify label names against real data.

To use as edges:

- Map `client` to `source` and `server` to `target` per call-direction convention.
- Generate a unique `id` for each pair within the environment/cluster.
- Put the rate value into the edge's stat field with unit **calls/s**.
- Build the node list from the union of all clients and servers; add titles and other attributes if available.
- Transform the data into frames usable by the Node graph panel.

**Standard PromQL does not automatically rename labels into `source`/`target` fields with a complete Node graph schema.** You need a query/transform/plugin layer or an intermediate data service capable of building those frames. Simple panel transformations can help reshape tables, but there is no guarantee every Grafana version will turn two arbitrary tables into a Node graph if frame names and field types do not match.

### 5.2. Edge metrics must remain consistent

Suppose a backend emits both **total** call counts and **failed** call counts on the same label pair:

```promql
sum by (client, server) (
  rate(
    traces_service_graph_request_failed_total{
      environment="lab"
    }[$__rate_interval]
  )
)
/
sum by (client, server) (
  rate(
    traces_service_graph_request_total{
      environment="lab"
    }[$__rate_interval]
  )
)
```

This example **applies only if actual metrics share those exact names, semantics, and labels**. If client-side errors are recorded differently from server-side errors, or metrics count spans instead of requests, label the rate accurately. Numerator and denominator must cover the **same relationship set and window**; when the denominator is 0 or samples are missing, the result may be undefined or empty—not automatically 0%.

Do not sum or average **edge p95s** to infer service-wide p95. Percentiles must be computed from an appropriate distribution, such as a properly label-aggregated histogram, rather than pre-computed percentiles.

### 5.3. Data from Loki

Logs can contain `caller`, `callee`, `trace_id`, `status`, or dependency names. However, many logs are partial event records; querying logs does not guarantee observing every call. When building edges from logs, verify:

- Is there a contract that **every call emits one log**, or are there sampling/filters?
- Are `caller/callee` fields parsed reliably with a stable schema?
- Are logs delayed, dropped, or expired due to retention?
- Does query line-count truncation drop low-volume relationships?
- Do edge stats represent **log count** or **call count**? The two are not equal by default.

Example LogQL query searching for dependency events if matching labels exist:

```logql
{service_name="checkout", environment="lab"} |= "inventory"
```

This query only returns **log lines containing the string `inventory`**; it does not build a directed graph or prove checkout called inventory. To use logs as a topology source, parse fields carrying true caller–callee semantics and construct edges from them.

### 5.4. Data from Tempo

Tempo stores traces and spans, letting you investigate **how one request** traverses services. Example TraceQL in a supported environment:

```traceql
{ resource.service.name = "checkout" }
```

Trace search returns matching traces; it is **not automatically an aggregated edge list for Node graph**. The service graph/metrics-generator feature (if enabled) or an equivalent aggregation pipeline generates service-level relationship data.

If traces are sampled, the derived graph may miss rare edges or skew traffic proportions. If tracing loses context propagation, one call can fragment into disconnected spans, producing an incomplete topology. Document telemetry coverage when using the graph for investigation.

## 6. From a relationship table to Node graph-ready frames

No single PromQL query works across every Grafana version to generate an entire graph. A reliable workflow normalizes data through a **verifiable intermediate table**.

### 6.1. Intermediate edges table

| environment | client | server | calls_per_sec | error_rate |
| --- | --- | --- | ---: | ---: |
| prod | gateway | checkout | 300 | 0.048 |
| prod | checkout | inventory | 180 | 0.031 |
| prod | checkout | payment | 75 | 0.007 |

From this table, process the data in order:

1. Filter to **one environment/cluster** or ensure IDs embed the full scope.
2. Normalize client/server names; do not mix aliases with canonical service names.
3. Generate node IDs for **all** clients and servers, deduplicating by ID.
4. Generate edge IDs for each relationship to display.
5. Keep numeric values and units accurate, and define null/No data handling.
6. Return two data frames with structures/names recognized by Node graph.

### 6.2. Example transformation logic (pseudocode)

```text
for each dependency row r:
    src = normalize(r.environment, r.client)
    dst = normalize(r.environment, r.server)
    ensure_node(id=src, title=r.client)
    ensure_node(id=dst, title=r.server)
    add_edge(
        id=src + "->" + dst,
        source=src,
        target=dst,
        mainStat=format_calls_per_sec(r.calls_per_sec),
        secondaryStat=format_percent(r.error_rate)
    )

assert all edge.source and edge.target exist in nodes
assert node IDs unique
assert edge IDs unique
```

This is **illustrative logic**, not code you can run directly in Grafana. Implementation depends on the data source/plugin: a SQL query can return tables, an application backend can emit schema-compliant data frames, or a specialized plugin can provide a Node graph data API.

### 6.3. Can SQL be used to prepare the data?

You can use a SQL data source or compatible source if your backend actually stores aggregated dependency tables and supports the required queries. Example **logical table** with `environment`, `client`, `server`, and `calls_per_sec`:

```sql
SELECT
  environment,
  client,
  server,
  calls_per_sec
FROM service_dependency_rates
WHERE environment = 'lab';
```

This query only illustrates fetching an input table; it **does not yet satisfy the full Node graph frame schema**. To build nodes and edges in SQL, use appropriate queries/CTEs and the plugin's data frame naming mechanism, and verify the final frames in **Inspect → Data**. Do not assume a `UNION` of two differently shaped tables automatically creates `nodes` and `edges` frames.

### 6.4. Structural errors to catch before rendering

| Error | Common symptom | Fix |
| --- | --- | --- |
| `source` or `target` lacks a matching ID | Edge ignored/displayed oddly or unintended node inferred | Normalize IDs, add missing node |
| Duplicate node ID across staging/prod | Two services merged into one | Include environment/cluster in ID |
| Duplicate edge ID across routes | Edges overwritten or indistinguishable | Use a consistent grain or build IDs per relation type |
| Query returns only labeled time series | Node graph does not recognize frames | Transform into proper `nodes`/`edges` |
| Stat values lack units | Viewer doesn't know if 120 is calls/s or count | Specify units and window |
| Inverted edge direction `server → client` | Reader misinterprets dependency | Verify source semantic contract |
| Data frame missing a required field | Empty panel or insufficient-data error | Check version schema and Inspect Data |

Do not try to fix these errors by tweaking colors or dragging nodes manually: **graph data must be valid before presentation**.

## 7. Configuring an operationally meaningful Node graph panel

In Grafana, option placement and names vary by version/edition and data source plugin. The following steps describe what to verify rather than assuming a fixed UI.

### Step 1 — Set the panel goal and title

Example: **Checkout dependencies — production, observed calls over 5m**. The title should clarify:

- Whether the graph depicts **observed calls** or **configured dependencies**.
- Which environment/cluster is in scope.
- Whether edge metrics are **calls/s** or interval counts.
- A meaningful time range or calculation window for the metrics.

Do not title it “System topology” if the data only comes from sampled traces over a short window; that is an **observed relationship map**, not necessarily a complete dependency architecture.

### Step 2 — Verify raw data in Explore

For metrics sources, test queries by `client` and `server`; for tabular sources, inspect rows; for trace sources, check service names and span quality. If a PromQL query simply returns series, **do not consider it Node graph-ready**.

Verify:

- Are service names stable and non-empty?
- Does the source clearly identify caller vs. callee?
- Is data present in the chosen time range, or do some edges simply have no traffic?
- Are labels distinguishing environment/cluster and tenant properly applied?

### Step 3 — Provide two compliant data frames

Select **Node graph** as the visualization. Use a data source/plugin or preparation mechanism that returns nodes/edges lists matching your version's schema. Verify required fields `id`, `source`, and `target`, frame names, data types, and presentation attributes.

If the graph fails to render, check **Inspect → Data** before assuming no relationships exist. A query that is valid at the backend can still be **invalid for the Node graph visualization**.

### Step 4 — Choose one or two metrics per entity

Example for **edge**:

- **Main stat:** calls/s with an explicit `rate` window.
- **Secondary stat:** error rate (%) of calls on that edge, calculated over the same call set.

Example for **node**:

- **Main stat:** service ingress requests/s.
- **Secondary stat:** p95 latency (ms) or error rate under a consistent definition.

Do not cram unreadable metrics onto node labels; use data links or tooltips/details for extra attributes when supported by the panel version.

### Step 5 — Use color and size consistently

Node graph may support color fields, stat arcs, or other visual attributes depending on schema and version. Use them **only when the underlying data has clear semantics**.

| Visual encoding | Possible meaning | Risk |
| --- | --- | --- |
| Node color | Service health state | Easy to mistake a “red node” for the culprit |
| Edge color | Error rate/latency of the relationship | Needs separate metric definitions and thresholds |
| Edge thickness/emphasis | Calls/s, if supported | High traffic does not equal high errors |
| Node arc/segments | Ratio of status categories, when schema supports | Requires clear denominator and normalization |
| Subtitle/detail | Team, namespace, environment | May leak sensitive metadata if broadly shared |

Colors must have a clear legend or description. A red node may mean its error rate crossed a chosen operational threshold; it does **not** automatically create an alert rule, nor prove the node caused errors on every connected edge.

### Step 6 — Build drilldown paths

A Node graph is truly useful when on-call engineers can open from a node/edge:

1. **Service detail dashboard:** request rate, error rate, p95, saturation, deploy annotations.
2. **Explore Prometheus:** source query for that node/edge with matching filters.
3. **Explore Loki:** logs by service, environment, and time range.
4. **Tempo trace:** a specific trace ID from a log/exemplar or trace search result, never an ID guessed from the graph.

Support for **data links, context menus, or node/edge click interactions** depends on version and how fields are provided. Configure them using supported features, click a real node/edge to test, and inspect the resulting URL; do not assume every Node graph diagram has built-in single-click links.

## 8. Linking nodes/edges to the right investigation queries

Suppose edge `checkout → inventory` shows 180 calls/s and 3.1% errors in the calculation window.

### 8.1. Drilldown from an edge to metrics

A query checking call rate from client to server (assuming the example metric exists):

```promql
sum(
  rate(
    traces_service_graph_request_total{
      client="checkout",
      server="inventory",
      environment="prod"
    }[5m]
  )
)
```

Run the query against the right Prometheus data source and matching time range/window. If the graph displays `environment="lab"` while the link opens `prod`, you are checking two different graphs. If the graph covers multiple regions while the link query picks only one, note that difference clearly.

### 8.2. Drilldown to logs

Illustrative LogQL query:

```logql
{service_name="checkout", environment="prod"} |= "inventory"
```

This query helps find **logs mentioning `inventory`**, without directly proving every call to inventory was logged. If logs have a `dependency` or `server_service` field, filter on those parsed fields for higher precision.

When logs contain a valid `trace_id`, link to Tempo with the exact UID to open a specific request; do not take an aggregated graph path and invent a single trace ID.

### 8.3. Drilldown to traces

With Tempo supporting TraceQL search, you can find spans for the checkout service:

```traceql
{ resource.service.name = "checkout" }
```

Then inspect traces touching the relevant dependency within the incident window. To isolate the exact client–server call, syntax and span attributes must match **actual instrumentation and your TraceQL version**; querying by service alone does not filter to that specific edge.

A single trace with a slow inventory span is evidence only for **that request**. Explaining the edge's 3.1% error rate requires statistical data across matching calls over the same window, labels, and telemetry coverage.

### 8.4. Preserving time and filters

In data links or when sharing investigation findings, preserve:

- **Absolute From–To and timezone**, not just `Last 15 minutes` if the incident has passed.
- **Service or source–target pair**, environment, cluster/region, and route if applicable.
- **Data source UID/tenant** and recipient permissions.
- Original query, interpolated `[5m]` or `$__rate_interval` calculation window.
- Observed evidence and limitations, such as sampling, retention, or missing metrics.

A link that opens successfully does not guarantee all filters carried over. Verify after clicking, especially when translating `client/server` metric names to `service_name` in Loki or `resource.service.name` in Tempo.

## 9. Dynamic graphs, static graphs, and changes over time

A static topology and an observation-derived service graph can differ:

| Situation | Static graph | Telemetry-derived graph |
| --- | --- | --- |
| Dependency configured with no traffic yet | May still contain the edge | May lack the edge within the window |
| New dependency introduced after deploy | Requires catalog update | May appear if observed by the pipeline |
| Sampling or broken trace propagation | Not directly affected | May drop edges or distort structure |
| A service goes down | Still shows expected nodes and edges | May vanish or return missing values depending on query |
| Old data retention expires | Catalog may still exist | Cannot reconstruct the same graph for old timestamps |

**No edge ≠ no dependency.** There may be zero traffic, missing samples, wrong query filters, an inactive generator, an uninstrumented client, or dropped traces. To map all designed dependencies, use a **traffic-independent** topology source and overlay observed status onto edges rather than relying solely on the last five minutes of query output.

### 9.1. Node graph usually shows a snapshot of the query range

Node graph aggregates relationships across the selected time range. It does not replace a Time series over time. To find when `checkout → inventory` first appeared or why traffic rose after a deploy, drill down to a **Time series of edge rate/error rate** or compare two distinct time ranges.

When a graph changes after zooming:

- A **different time window** may contain different edges.
- `rate` with dynamic windows may smooth differently.
- The data source may have added/removed series, or metadata changed.
- Top-k/filtered queries may exclude low-traffic edges.

Clearly state that the graph represents **observed relationships during the selected range**, not automatically the complete architecture.

### 9.2. Relationship direction is not failure propagation direction

In the caller → callee model, the arrow `checkout → inventory` means checkout calls inventory. If inventory fails and causes checkout to fail, impact propagates **against the arrow** back to the caller. If checkout sends malformed input to inventory, impact flows along the call direction. **Dependency direction does not prove causal direction.**

Therefore, when reading a graph with multiple red nodes, do not “follow the arrows and declare root cause” without cross-checking timestamps, edge errors, spans, and dependency health.

## 10. Flawed metrics easily make graphs misleading

### 10.1. Distinguishing zero from unobserved relationships

Suppose the relationship table has three states:

| Relationship pair | Calls/s | Data state | Interpretation |
| --- | ---: | --- | --- |
| checkout → inventory | 0 | Counter observed and did not increase in a well-sampled window | Likely no measured calls in the window |
| checkout → payment | — | No series returned after filtering | Unknown whether dependency exists or telemetry is missing |
| gateway → checkout | 125 | Sufficiently sampled data | Measured calls are occurring |

Do not convert missing rows into **0 calls/s** edges just to preserve graph shape. Conversely, do not conclude an edge was removed from the architecture just because the query omitted it.

### 10.2. Sampling skews coverage and RPS

If relationship metrics are generated from **sampled traces**, calls/s may represent the **collected trace subset**, not total system traffic. Scaling back up by sampling ratio is only valid if the sampling policy is known and representative; with head-/tail-based sampling biased toward errors/latency, naive extrapolation can be wildly inaccurate.

Therefore, never label `mainStat` “Total traffic” when the numbers actually come from sampled spans. Label it “observed calls/s from traces” or an equivalent description reflecting the real source.

### 10.3. Summing errors across edges easily double-counts

A request flowing `gateway → checkout → inventory` can emit errors on **multiple edges** when it fails. Summing errors across all edges to estimate **failed user requests** can double-count. Similarly, summing RPS across all edges is not system ingress RPS because one request can trigger multiple downstream calls.

Edge-level metrics answer **how many calls each relationship had**, not “how many independent user requests the whole system received.”

### 10.4. Do not sum edge p95 latencies

p95 on `gateway → checkout` and p95 on `checkout → inventory` cannot be added together to claim end-to-end p95. Percentiles are not simply additive; span durations can overlap or include retries. To view end-to-end latency, use full-request metrics or specific traces and appropriate distributions.

### 10.5. Query errors while the graph still displays stale numbers

In certain caching/display configurations, viewers may see numbers from a prior run or a partial frame from the current query. Always verify freshness, query errors, and update timestamps. “The graph still shows nodes” does not prove all data sources are healthy.

## 11. Performance, legibility, and deployment limits

### 11.1. Avoiding overly dense graphs

If a Node graph has many nodes and edges, labels overlap and reading direction becomes hard. Grafana has visualization/data-size limits depending on version. Before relying on a graph operationally:

1. Filter by environment/cluster/team or selected service.
2. Build **one- or two-hop dependency graphs** centered on a focal service.
3. Optimize queries to reduce series count and payload sent to the frontend.
4. Keep names short and reserve tooltips/details for extended attributes.
5. Provide a companion table/list of edges so users can inspect relationships obscured on the canvas.

If using **Top N** by traffic, explicitly state it only shows the highest calls/s edges. A rare dependency with severe errors could be excluded from Top N.

### 11.2. Controlling cardinality

Do not turn every pod, route parameter, trace ID, or request ID into a node. That creates thousands of entities and constantly shifting graphs. Stay at service/namespace/cluster granularity for overview graphs; drill down by pod/route in dedicated panels with appropriate keys.

### 11.3. Maintaining stability during provisioning

When dashboards are managed via provisioning or version control:

- Keep the exact **data source UID** and ensure required plugins are installed/allowed in the target environment.
- Re-verify node/edge frame schemas after Grafana or plugin upgrades.
- Avoid arbitrarily changing node ID rules, since data links and UI behaviors may depend on IDs.
- Re-check displayed fields, colors/thresholds, filter rules, time ranges, and links.
- Enforce production and tenant query permissions at the backend/data source; hiding a node in the visualization is **not** access control.

A dashboard JSON that imports successfully yet renders an empty graph may mean the plugin isn't returning matching frames, the data source UID is missing, or the viewer lacks permissions. Do not assume the system has no relationships.

### 11.4. Security when sharing

Service names, namespaces, endpoints, or dependencies can expose internal architecture. When sharing links, screenshots, or graph data, follow organizational access policies. Do not embed tokens, credentials, cookies, or sensitive internal addresses in node details/data links beyond authorized scope.

## 12. Diagnostic workflow when Node graph fails to display properly

| Symptom | Layer to check first | How to inspect |
| --- | --- | --- |
| Empty panel while Explore has time series | Data frame/schema | Query returns numeric series, lacks `nodes`/`edges` frames |
| Nodes appear but edges are missing | Source/target/ID or data | Each edge references valid node IDs; does the query return relationships? |
| Inverted edges | Client/server convention | Check a known request/trace to verify caller → callee |
| One node merges lab and prod | Identifier key | ID must include distinguishing scope |
| Too many nodes after deploy | Overly fine grain | Group by service rather than pod for overviews |
| High edge traffic but low node traffic | Different metric definitions/windows | Ingress differs from downstream, retries, coverage, sampling |
| Many red nodes without clear cause | Misconfigured colors/thresholds | Check which metric drives color, permissions, data freshness |
| Payment missing from graph | Unobserved or filtered out | Check time range, labels, generator, sampling, retention |
| Clicking node opens wrong logs | Data link/variables | Service name, environment, UID, From–To, label mapping |
| Slow panel or sluggish interaction | Cardinality/dense topology | Narrow scope, reduce edges, use focused subgraphs |
| Graph changes when zooming | Time window/step/top-k | Inspect query options and evaluation windows |
| Empty graph after importing dashboard | Provisioning/plugin/schema/UID | Check instance, plugin version, data source, and Inspect Data |

### Checklist to inspect layer by layer

1. **Source:** do metrics, logs, or traces have data in the right time range and tenant?
2. **Semantics:** who is source/target, and is the edge a call or another relationship?
3. **Keys:** are IDs unique, stable, and referentially valid?
4. **Frames:** did the plugin return valid Node graph data and field types?
5. **Stats:** do counts/rates/error rates have matching units and windows?
6. **Display:** are colors, labels, tooltips, and legends legible and accurate?
7. **Links:** do drilldowns preserve time range, environment, and permissions?

## 13. Investigation scenario: checkout errors when calling inventory

**Hypothetical data:** at 14:10 UTC, the dashboard reports elevated 5xx on checkout. Node graph shows:

| Edge | Calls/s | Measured error rate |
| --- | ---: | ---: |
| gateway → checkout | 300 | 4,8% |
| checkout → inventory | 180 | 3,1% |
| checkout → payment | 75 | 0,7% |

The graph defines arrows from caller to callee. An on-call engineer may inspect **checkout → inventory** because its error rate exceeds payment's, yet must not immediately conclude inventory is the root cause.

### Step A — Verify graph trustworthiness

Confirm the graph is showing **production**, the time range covers the incident, `rate` queries share the same window across stats, and edges have enough samples. If data comes from sampled traces, note coverage and do not treat calls/s as absolute traffic.

### Step B — Compare metrics over time

Open Time series of errors/s and calls/s specifically for `checkout → inventory`, alongside `gateway → checkout` errors. Check:

- Did inventory errors start **before, simultaneously with, or after** checkout errors?
- Did traffic volume/request mix change?
- Does the payment edge show similar errors?
- Was there a deploy or network change in that window?

Temporal coincidence alone does not prove causality; gather more evidence.

### Step C — Search logs and traces

From checkout, search logs for timeout/error responses involving inventory; if a trace ID exists, open the trace in Tempo and inspect the `checkout → inventory` span, retries, timeouts, and end-to-end duration.

If one trace shows a slow inventory span, it explains **that request**. To make a broad conclusion, inspect multiple traces and statistical metrics; never generalize from a single trace to all requests.

### Step D — Document conclusions according to evidence level

**Supported conclusion:** “During the incident window, errors on `checkout → inventory` calls increased; logs/traces for several requests record timeouts on this dependency. This is the priority investigation path.”

**Unsupported claim:** “Inventory is definitely the root cause making all checkout users fail.” You still need to verify timeline direction, independent error sources, telemetry quality, and related factors.

## 14. Hands-on lab: building a directed-relationship Node graph

### Lab data

You are provided two sample tables or an equivalent lab data source:

**Nodes**

| id | title | mainStat |
| --- | --- | --- |
| `lab/gateway` | gateway | 600 req/s |
| `lab/checkout` | checkout | 210 req/s |
| `lab/inventory` | inventory | 130 req/s |
| `lab/payment` | payment | 70 req/s |

**Edges**

| id | source | target | mainStat | secondaryStat |
| --- | --- | --- | --- | --- |
| `lab/gateway->checkout` | `lab/gateway` | `lab/checkout` | 200 calls/s | 2% errors |
| `lab/checkout->inventory` | `lab/checkout` | `lab/inventory` | 120 calls/s | 5% errors |
| `lab/checkout->payment` | `lab/checkout` | `lab/payment` | 65 calls/s | 0,5% errors |

All values are **simulated for learning**. If your Grafana lab has a Node graph-compatible data source plugin or TestData, use it per your environment's admin guidelines. If no source can output two schema-compliant frames, you can still complete the **modeling and logic verification parts**, while explicitly recording `PANEL_RENDER=NOT_VERIFIED`. Do not install unauthorized plugins or treat the Section 3 JSON example as a complete import dataset.

### Part A — Build the model

1. Write the convention: **source → target means caller → callee**.
2. Verify node IDs are unique and every edge `source/target` exists in `nodes`.
3. Explain why `lab/checkout` differs from `prod/checkout` even if their titles match.
4. Add an `inventory → payment` edge to the lab table and explain why this is a new relationship, not proof that payment calls inventory.
5. Specify the meaning of node-level and edge-level stats; do not assign total service RPS to every edge.

### Part B — Configure the panel

6. Select a lab data source able to return Node graph `nodes` and `edges` data frames; inspect schemas via Inspect Data.
7. Create a Node graph panel and confirm four nodes and the three initial edges appear with the right direction.
8. Display calls/s and error rate on edges; configure descriptions/units matching the simulated data.
9. If supported by your version, color edges by error rate using thresholds **explicitly labeled as lab thresholds**, not real SLOs.
10. Test an edge whose `source` does not exist; observe the error and fix the ID.

### Part C — Bind dynamic data when a source is available

11. In Explore, confirm whether a metric or table has `client`, `server`, and call counts over the same time range. If using Tempo metrics-generator, verify actual metric names and labels before copying examples.
12. Shape the data to the grain of **one row per client/server pair in one environment**, transforming into IDs and two Node graph-compatible frames.
13. Change the time range and observe which edges disappear; explain how **unobserved** differs from **no dependency**.
14. Add a link from `checkout → inventory` to a matching dashboard/Explore preserving environment and From–To, if supported by the panel/plugin.

### Part D — Interpret and hand off

15. Pick an edge with a high error rate and list the queries and evidence needed to investigate further.
16. If Loki/Tempo are available, open logs and traces for the matching window; distinguish edge-level statistics from individual request traces.
17. Record Grafana/plugin version, data source and UID, time range, edge-direction convention, metric semantics, missing data, and sampling limits.
18. Report individual items as **PASS/FAIL/UNKNOWN/NOT_VERIFIED** rather than marking everything successful without real data frames.

### Verification sheet

| Check item | How to record |
| --- | --- |
| Graph scope | lab / service level / caller → callee |
| Data source and UID | … |
| `nodes`/`edges` data frames match schema? | PASS/FAIL/NOT_VERIFIED |
| Node IDs / Edge IDs unique? | PASS/FAIL |
| Source/target direction correct? | PASS/FAIL |
| Calls/s and error rate share the same window? | PASS/FAIL/UNKNOWN |
| Units, colors, labels, and tooltips clear? | PASS/FAIL |
| Missing data turned into 0? | Yes/No + reason |
| Links to Explore/logs/traces preserve context? | PASS/FAIL/NOT_VERIFIED |
| Limits on sampling, retention, node/edge counts | … |
| Investigation conclusion and unproven hypotheses | … |

**Passing criteria:** learners build a **node–edge model with clear identifiers and consistent directed edges**, understand why metric queries usually require normalization into compatible data frames, separate node stats from edge stats, verify the graph against raw data, and use links to transition into detailed investigation.

## 15. Self-check questions

**1. In a `checkout → inventory` graph, does the arrow always prove inventory caused checkout errors?**  
No. Under the caller → callee convention, the arrow only indicates call direction. Incident cause must be verified using metrics, logs, traces, and timelines.

**2. Why does each node need a distinct ID, even when two services share the same name?**  
To prevent merging entities from different environments/clusters. Title is for display; ID is for disambiguation and linking edges.

**3. You have a PromQL query returning `client`, `server`, and `rate` labels. Is picking the Node graph panel enough?**  
No. The result must be transformed into data frames matching the Node graph schema with valid sources/targets and IDs; conversion capabilities depend on plugins/versions.

**4. Does a missing edge in a trace-derived graph mean the dependency does not exist?**  
No. There may have been zero traffic in the window, sampling dropped spans, incomplete instrumentation, ingestion errors, wrong queries, or expired retention.

**5. Is the sum of calls/s across all edges equal to user traffic at the gateway?**  
No. One ingress request can trigger multiple downstream calls, retries, and internal calls, so summing all edges usually counts multiple times.

**6. Can you average the p95 across two edges to derive overall service p95?**  
No. Percentiles cannot be simply added or averaged. You need an appropriate distribution/histogram or an end-to-end metric.

**7. Why must nodes and edges have separate statistical definitions?**  
A node describes an entity; an edge describes a relationship. Assigning total node RPS to every edge misrepresents traffic per dependency.

**8. If a panel shows red, does that mean a Grafana-managed alert has fired?**  
No. Color may just be a visual threshold rule; alerting requires an independent rule and evaluation configured appropriately.

**9. When handing off a Node graph to another on-call engineer, what must be preserved?**  
Data source UID, environment/cluster scope, absolute From–To, edge-direction convention, query/window, stat meanings, permissions, and telemetry limitations.

## Takeaways

**Node graph represents a set of entities and directed relationships between them.** For a trustworthy graph, define **who the nodes are, what an edge means, and the `source → target` convention**, then supply `nodes`/`edges` data frames with **unique IDs and valid references**. Node-level stats differ from edge-level stats; the absence of an edge does not prove the absence of a dependency; color or thickness does not prove root cause. When data and permissions are in place, pairing Node graph with Time series, Explore, Loki, and Tempo lets on-call engineers move cleanly from a **dependency map** to **verifiable evidence for individual calls and requests**.
