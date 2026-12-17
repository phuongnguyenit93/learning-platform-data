# Preparing identifier, link, and metric fields for a Node graph

> **Chapter:** Specialized Visualizations  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

**Node graph** in Grafana visualizes **entities (nodes)** and **relationships between them (edges)**. Instead of reading time curves alone, operators can see which service calls which, which links carry high traffic or latency, and jump from a node to related dashboards, logs, or traces.

However, Node graph cannot automatically turn a CPU list, an arbitrary PromQL expression, or scattered log lines into an accurate dependency diagram. Builders must prepare **stable identifier keys**, **meaningful source–target pairs**, **per-node and per-edge metrics/units**, and a data frame shape the visualization understands.

This lesson guides you through designing `nodes` and `edges` datasets, explains required and optional fields, builds an example `gateway → checkout → payment/inventory` topology, normalizes RED metrics (Rate, Errors, Duration), checks consistency before rendering, and links the graph to Explore/Prometheus/Loki/Tempo to support incident investigation.

**After this lesson, learners can:** determine when to use Node graph; design node and edge `id` keys; ensure valid `source`/`target` references; configure `mainstat`, `secondarystat`, `arc__*`, and `detail__*` with accurate types/units; configure the panel and data links; and spot missing nodes, duplicated edges, or misapplied metric semantics.

## 1. When should you use Node graph?

Node graph fits when the question takes the form **“who communicates with whom?”**:

| Operational question | How does Node graph help? | Complementary tools |
|---|---|---|
| Which dependencies does checkout call? | Shows directed edges checkout → payment, inventory | Trace/Service map to verify relationships |
| Which link has a high error rate or latency? | Attaches stats, color, or thickness to edges | Time series to see when errors began |
| Which service has many dependencies? | Reveals topology and relationship clusters | Detailed table or filtered inventory |
| Is a bottleneck tied to a specific request? | Narrows down suspect dependencies | **Tempo** to open traces and spans for the exact request |
| Where did errors increase over 30 minutes? | Can show a snapshot for the time range | Prometheus Time series, Loki logs |
| How does CPU per instance change over time? | Not the first choice | Time series / Table / Profiles |

Nodes can represent services, instances, databases, queues, or network devices; edges can represent requests, connections, or collected dependency relationships. **You must define what nodes and edges mean** in the panel description. An edge in an inventory diagram (`A depends on B`) does not prove traffic is currently calling B.

### Distinguishing three easily confused charts

- **Node graph:** shows **relationships** between entities and metrics describing those relationships.
- **Time series:** shows **values changing over time**; each point has a timestamp and a measurement.
- **Trace waterfall:** shows **spans of one specific request** and parent–child execution relationships; Node graph is usually an **aggregated** topology across many requests.

A node graph can summarize relationships observed from traces, but it does not replace trace IDs, span timing, or sampling context. When searching for root causes, use Node graph to pinpoint **suspect regions**, then open raw source data to verify.

~~~mermaid
flowchart LR
    G["gateway"] -->|"HTTP calls"| C["checkout"]
    C -->|"payment RPC"| P["payment"]
    C -->|"inventory query"| I["inventory"]
~~~

The diagram above is **illustrative topology** only. To display it in Grafana, it must be encoded into `nodes` and `edges` records rather than sending a Mermaid snippet directly to the Node graph panel.

## 2. Data contract: at minimum an edge frame with three fields

According to the Node graph **Data API**, the minimal dataset is an **edges data frame**; Grafana can infer nodes from `source` and `target`. If you want custom names, metrics, or metadata per node, supply an additional **`nodes` data frame**.

| Logical frame | Required field | Type | Condition |
|---|---|---|---|
| **`nodes`** (if provided) | `id` | **string** | Unique per entity within graph scope |
| **`edges`** | `id` | **string** | Unique per relationship/edge |
| **`edges`** | `source` | **string** | Must equal an exact `nodes.id` for the origin node |
| **`edges`** | `target` | **string** | Must equal an exact `nodes.id` for the destination node |

A table with only `service` and `rps` is **not enough** for a meaningful Node graph; **relationship** data is required. For example, `source="checkout"` and `target="payment"` is a valid pair, whereas `source="checkout"` and `target=125` confuses an ID with a metric.

### How Grafana recognizes frames

Node graph detects inputs via metadata, frame names or `refId`, and characteristic fields; in Data API integrations, you can use `frame.meta.preferredVisualisationType = 'nodeGraph'` with frame names/`refId` set to `nodes` or `edges`. Specialized plugins may emit this format automatically. When using tabular sources like SQL/CSV, merely switching the visualization to Node graph **does not guarantee** the query will be recognized; field structure and result naming/format must match the plugin.

**Check reality in Inspect → Data:** you should see an edge frame with string fields `id`, `source`, `target`; an optional nodes frame should have string `id` and mapped optional fields. Do not rely on displayed column headers if internal field names were altered by a transformation.

### Difference between the two modes

1. **Edges only:** suitable for simple proofs-of-concept; Grafana infers nodes appearing in `source/target`. Limited per-node metadata.
2. **Nodes + edges:** suitable for operational diagrams because it supports `title`, `subtitle`, `mainstat`, `secondarystat`, `arc__*`, `detail__*`, colors/icons/sizes.

In this lab, choose **nodes + edges** to learn identifiers, relationships, and metrics clearly.

## 3. Designing stable IDs for nodes

`id` is the technical key used to connect edges, **not a pretty display label for viewers**. It must be non-empty, a string, unique within scope, and stable across time range or metric changes.

### Recommended convention

If a system has two environments with identically named services, do not use bare `checkout` as the ID. Use something like:

~~~text
svc:staging:gateway
svc:staging:checkout
svc:staging:payment
svc:staging:inventory
svc:prod:checkout
~~~

Where:

- `svc` identifies the node type (service).
- `staging` or `prod` distinguishes the environment.
- The last segment is the canonical service name from telemetry or the service catalog.

If the system spans multiple clusters/regions/tenants, define a broader **identity scope**, such as `svc:prod:eu-1:checkout`, including only components truly needed for disambiguation. Never construct `id` from **timestamps, p95 values, row positions**, or random sequence numbers: they change on refresh and break edge references.

| Field | Example value | Role |
|---|---|---|
| `id` | `svc:staging:checkout` | Unique key referenced by edges |
| `title` | `checkout` | Readable name under the circle |
| `subtitle` | `Service · staging` | Type and context |
| `detail__owner` | `team-commerce` | Metadata in context menu |

If a service name changes due to instrumentation updates, decide whether it is the **same entity renamed** or a **new entity**. Keep IDs stable when business identity is unchanged; update edges in lockstep when identity genuinely changes.

### Pre-render checks

- **Uniqueness:** no two node rows share the same `id`.
- **Referential integrity:** every `edges.source` and `edges.target` points to a valid node when providing a full nodes frame.
- **Consistency:** exact string matching; avoid `checkout` vs `Checkout` or `svc:prod:checkout` vs `svc:staging:checkout`.
- **No null:** no empty/null `id`; preserve string type instead of number if IDs contain hyphens, colons, or leading zeros.
- **No accidental merging:** two distinct objects must not share an ID just because they share a display title.

Node graph can display a **disconnected node** when supplied in the nodes frame; this can make sense for services without dependencies, though you must distinguish “truly disconnected” from “missing collection data.”

## 4. Designing directed edges and relationship keys

Each edge describes **one relationship per the graph's definition**. If the goal is “service A calls service B,” use:

~~~text
source = calling service
target = receiving service
~~~

For example, `checkout → payment` differs from `payment → checkout`. Both can coexist if bidirectional calls actually occur, but do not invent reverse edges just for visual symmetry.

| Edge `id` | `source` | `target` | Meaning |
|---|---|---|---|
| `call:staging:gateway:checkout` | `svc:staging:gateway` | `svc:staging:checkout` | Gateway calls checkout |
| `call:staging:checkout:payment` | `svc:staging:checkout` | `svc:staging:payment` | Checkout calls payment |
| `call:staging:checkout:inventory` | `svc:staging:checkout` | `svc:staging:inventory` | Checkout calls inventory |

### When one node pair has multiple relationships

A service might call the same dependency over both HTTP and gRPC, or across multiple endpoints. Choose between:

1. **Merging into one edge** when the goal is service-level topology; aggregate metrics over the same source–target and consistent time window.
2. **Splitting edges** when distinguishing protocols/operations; give each edge its own `id` such as `call:staging:checkout:payment:http` and `call:staging:checkout:payment:grpc`.

**Never allow two edge rows to share the same `id`**, even with identical `source`/`target`. Likewise, do not combine p95 latencies by adding two operations' p95s together; combined-group percentiles must come from distribution/histogram data or a proper definition.

### Edges to watch carefully

- **Self-edge `A → A`:** could be a valid self-call, or a misassigned source/target. Define validation rules per relation type.
- **Orphan edge:** source/target missing from the nodes catalog or using the wrong environment.
- **“Ghost” edge:** stale metrics or traces making it look like a service calls a dependency even with zero traffic in the current window. Label whether the relation is *inventory* or *observed calls*.
- **Speculative relationship:** two services logging errors in the same minute does not prove one called the other.

## 5. Node metric fields: right meaning and right type

Node graph can use optional fields to display names, metrics, and metadata. Per Grafana Node graph documentation, useful fields include:

| Field in `nodes` | Type | Role |
|---|---|---|
| `title` | string | Node name beneath the circle |
| `subtitle` | string | Additional context below title |
| `mainstat` | string or number | Primary metric inside the node |
| `secondarystat` | string or number | Secondary metric inside the node |
| `arc__*` | number | Fractional weight for drawing an arc; parts sum to 1 |
| `detail__*` | string or number | Extra info fields shown in the context menu |
| `color` | string or number | Node color per supported configuration |
| `icon` | string | Grafana-supported icon name; may replace default stats/labels inside the node |
| `nodeRadius` | number | Node radius in pixels |
| `fixedX` / `fixedY` | number | Fixed layout coordinates if supported; supply consistently when used |

**Note on casing:** Current Node graph documentation lists many fields in lowercase such as `mainstat`, `secondarystat`, and `subtitle`. Some **plugin** guides or older APIs use camelCase like `mainStat`, `secondaryStat`, and `subTitle`. **Map exact field names according to your environment's plugin and version**, check in Inspect and plugin docs, and do not assume every source converts between the two casings automatically.

### Choosing two metrics with clear semantics

For example, on the checkout node:

- `mainstat = 125`, type **number**, unit set under **Nodes → Main stat unit** as `requests/second`.
- `secondarystat = 0.82`, type **number**, unit under **Nodes → Secondary stat unit** as `seconds`.
- `title = checkout`, `subtitle = Service · staging`.

When the data frame keeps numeric values, Grafana can apply units and decimal formatting. Replacing `mainstat` with a string like `"125 req/s"` forces the panel to display raw text, limiting consistent unit formatting and further calculations.

**Do not mix units** in a single field: if a graph mixes service nodes and database nodes where service `mainstat` is requests/s while database `mainstat` is bytes, panel-wide unit settings become misleading. Split graphs, standardize stat meaning, or configure per-type display clearly when supported by the plugin.

### Time rules for metrics

Node graph shows a **snapshot/aggregate over the viewer's selected time range**, not a mini time chart inside each node. Before populating stats:

1. State explicitly whether the metric represents a `5m rate`, `15m p95`, or `latest value`.
2. Align time ranges and labels between nodes and edges; avoid pulling nodes from 1 hour and edges from 5 minutes without noting it.
3. Check `null`, missing series, and stale data; do not default missing telemetry on a service to 0.
4. Put a title/description or link to a Time series to see **when** values changed.

## 6. Edge metric fields: traffic, latency, and status

For `edges`, beyond the three required fields, Node graph can read:

| Field | Type | Meaning |
|---|---|---|
| `mainstat` | string or number | Primary stat on edge hover, e.g., calls/s |
| `secondarystat` | string or number | Secondary stat, e.g., p95 call duration |
| `detail__*` | string or number | Metadata when clicking an edge |
| `thickness` | number | Line thickness; default is typically 1 |
| `color` | string | Valid CSS/HTML color indicating status or relationship type |
| `strokeDasharray` | string | Dashed/solid dash pattern if supported by Grafana version |
| `highlighted` | boolean | **Deprecated** as of Grafana 10.5 per documentation; use color instead |

**Example:** edge `checkout → payment` has `mainstat=78` requests/s, `secondarystat=0.95` seconds, `detail__protocol="gRPC"`. It describes **traffic and latency of checkout calling payment** if telemetry actually measures that relation—not total HTTP requests entering checkout.

### Designing thickness and color responsibly

- To make high-traffic edges thicker, **normalize** rps into bounded pixel widths such as 1–6 px; never set `thickness=10000` just because an edge carries 10,000 requests/s.
- Use colors according to the stated legend/description: e.g., color by dependency category or error level; **do not color “red” just because p95 is high without an SLO**.
- If using `strokeDasharray` to mark **indirect or unconfirmed** relationships, document it as a design convention and apply it only when data truly encodes relation type.
- Avoid using `highlighted` in newly maintained configurations since it is deprecated in current documentation.

An edge is not a time series; to learn when traffic rose, add a data link to the corresponding Time series panel.

## 7. `arc__*` rings: component proportions, not absolute numbers

Node graph can draw colored rings around nodes using fields prefixed with `arc__`. Parts must **sum to 1** per node (with finite non-negative ratios). Example:

| Node | `arc__success` | `arc__error` | Total |
|---|---:|---:|---:|
| gateway | 0.994 | 0.006 | **1.000** |
| checkout | 0.976 | 0.024 | **1.000** |
| payment | 0.982 | 0.018 | **1.000** |
| inventory | 0.997 | 0.003 | **1.000** |

If `arc__error = 0.024`, the error rate is **2.4%**, and the remaining `arc__success = 0.976` is 97.6%. If a query returns percentages on a **0–100** scale like `2.4`, divide by 100 before mapping to `arc__error`.

~~~text
error_rate = errors_per_second / total_requests_per_second
arc__error = error_rate                  # 0..1
arc__success = 1 - error_rate            # 0..1
~~~

**Warning:** When traffic is absent, the denominator is 0, or data is missing, **no valid ratio exists**. Do not silently fill `arc__success = 1` and paint the node “fully green” when the service isn't emitting telemetry. Handle unknown/no-data states separately and verify compatibility with Node graph rendering.

### Choosing colors for arcs

In the Node graph editor, **Nodes → Arc sections** lets you select which fields draw the ring and their colors. In Data API integrations, `arc__*` can pair with `config.color.fixedColor`. Configuring arc sections manually in the panel can **override** automatic `arc__*`/`color` detection.

Do not put `CPU` and `Memory` into two `arc__*` segments if they are independent utilization percentages like 80% CPU and 70% RAM, because `0.8 + 0.7 = 1.5` **are not parts of one whole**. To display CPU/Memory, use `mainstat`/`secondarystat` or separate panels instead of forcing them into a compositional ring.

## 8. `detail__*` metadata and investigation links

Fields prefixed with `detail__` add context when a user **clicks a node/edge**; menu labels can be customized via `config.displayName` when provided by the plugin. Example:

| Field | Illustrative value | Why useful |
|---|---|---|
| `detail__owner` on node | `team-commerce` | Identifies responsible team |
| `detail__env` on node | `staging` | Confirms scope |
| `detail__version` on node | `v1.24.3` | Cross-references deployment |
| `detail__protocol` on edge | `gRPC` | Shows connection type |
| `detail__operation` on edge | `AuthorizePayment` | Identifies measured endpoint/call |

**Do not put secrets** such as auth tokens, API keys, session cookies, or request bodies containing personal info into `detail__*` just because they don't show inside the circle. Metadata still reaches the browser and is accessible to anyone authorized to view the data.

### Data links for nodes and edges

Node graph supports **Data links** to open related dashboards, panels, or resources within access permissions. When a data source already attaches data links, you may need a **field override** to replace them. According to Node graph docs, **Actions are not supported** for this visualization.

Useful link targets:

1. **Checkout node → Checkout detail dashboard** keeping current time range and environment.
2. **Payment node → Explore/Prometheus** to inspect requests/s, 5xx rate, and p95.
3. **Edge checkout → payment → Loki** filtered by service/time range to find `trace_id`.
4. **Edge checkout → payment → Tempo** only when a **valid trace ID** or supported trace search query is available; never fabricate trace IDs from edge IDs.
5. **Runbook/team ownership** if approved for the dashboard's audience.

Click each link with an appropriately scoped account to verify URL interpolation and ensure **no accidental cross-links between staging and prod**. Links to Explore or target dashboards **do not grant permissions**; Grafana, data sources, and backends still enforce access control.

## 9. Complete sample dataset: nodes and edges

So learners can recreate the diagram under a clear contract, here are **two simulated CSV tables**. They describe four `staging` services and three calls; numbers are for practice only, not from a production system.

### 9.1. Nodes: one row per service

~~~csv
id,title,subtitle,mainstat,secondarystat,arc__success,arc__error,detail__owner
svc:staging:gateway,gateway,API gateway,250,0.12,0.994,0.006,team-platform
svc:staging:checkout,checkout,Service staging,125,0.82,0.976,0.024,team-commerce
svc:staging:payment,payment,Service staging,78,0.95,0.982,0.018,team-payments
svc:staging:inventory,inventory,Service staging,60,0.14,0.997,0.003,team-supply
~~~

**Meaning:** `mainstat` is incoming requests/s of the service; `secondarystat` is p95 latency in seconds; the two `arc__*` fields are success/error ratios over the **same traffic set**. If the lab counts errors by HTTP 5xx, document “error” explicitly in the panel description and do not silently treat 4xx as server errors.

### 9.2. Edges: one row per outgoing call relationship

~~~csv
id,source,target,mainstat,secondarystat,thickness,color,detail__protocol
call:staging:gateway:checkout,svc:staging:gateway,svc:staging:checkout,125,0.82,4,#5794F2,HTTP
call:staging:checkout:payment,svc:staging:checkout,svc:staging:payment,78,0.95,3,#FF9830,gRPC
call:staging:checkout:inventory,svc:staging:checkout,svc:staging:inventory,60,0.14,2,#B877D9,HTTP
~~~

**Meaning:** edge `mainstat` is calls/s on the link; `secondarystat` is p95 duration of **that call**, not necessarily equal to the target server node's overall p95. Thicknesses 4/3/2 are **illustrative display values**, not automatically derived from requests/s.

### 9.3. Verifying integrity of the example

| Check | Expected outcome |
|---|---|
| How many node IDs? | 4, unique |
| How many edge IDs? | 3, unique |
| Are `source/target` in the nodes list? | All 6 references valid |
| Checkout arc sum? | `0.976 + 0.024 = 1` |
| Is `checkout → payment` edge direction right? | source checkout, target payment |
| Are stats numbers? | 250, 0.12, 125, 0.82, 78, 0.95... not parsed as strings |
| Do node/edge relationships make temporal sense? | Snapshot is meaningful **only if source queries cover the same time range** |

When loading CSV via a plugin, ensure column types are configured as **string** for `id/source/target/title/subtitle` and **number** for stats, arcs, and thickness. A CSV containing digits in metric columns can still be parsed as strings if types are not mapped.

## 10. Feeding data into the Node graph panel

Grafana Node graph **does not auto-build topology** from arbitrary data sources. A data source or pipeline must return compliant data frames. Two common paths:

### Option A — Data source/API or plugin supporting Node graph

1. Prepare `nodes` and `edges` matching the schema in Section 9.
2. Use an installed/approved supporting data source. For example, the **Infinity data source**, when authorized and installed, offers `Nodes - Node Graph` and `Edges - Node Graph` query formats for CSV/JSON; configure each query accordingly.
3. Map ID, source, target, and stat columns to the exact field names/types expected by the plugin. **Do not assume a plugin uses the same casing** as every other guide; verify in the preview table and plugin docs.
4. Select **Node graph** in the panel editor.
5. Open **Inspect → Data** to verify results, node/edge counts, and field types.
6. Under **Nodes options / Edges options**, set units for main/secondary stats and configure arc sections if available.
7. Hover and click each node and edge to verify stats, metadata, and data links.

**Note on Infinity:** this is an example of an **external plugin beyond Prometheus/Loki/Tempo** used to render a graph from normalized data; this lesson does not require installing extra plugins in production. If your organization has a backend returning Node graph frames directly, use it per organizational policy.

### Option B — Building tables via SQL or telemetry pipelines

A service inventory API or aggregation layer can output:

~~~sql
-- Logical shape example; not a built-in Grafana schema.
SELECT
  service_key AS id,
  service_name AS title,
  service_type AS subtitle,
  request_rate AS mainstat,
  p95_seconds AS secondarystat
FROM prepared_service_nodes;

SELECT
  relation_key AS id,
  caller_key AS source,
  callee_key AS target,
  call_rate AS mainstat,
  call_p95_seconds AS secondarystat
FROM prepared_service_edges;
~~~

**`prepared_service_nodes` and `prepared_service_edges` are hypothetical tables**; a pipeline must populate them, and the data source/plugin must emit Node graph-compliant frames. Running two SQL queries in a panel without ensuring frame names/query format **may not be enough** for the visualization to recognize nodes and edges.

If a SQL source uses multiple queries, you may need to set `refId`/frame names or apply appropriate transformations. Check **Inspect/Data** and Node graph integration docs to confirm instead of tweaking layouts over a broken schema.

## 11. Preparing topology and metrics from Prometheus, Loki, and Tempo

### 11.1. Prometheus provides metrics; relationships must be modeled separately

Prometheus stores labeled metrics. It excels at **rates, error ratios, and latency percentiles**, yet **cannot infer caller–callee pairs** if instrumentation lacks relationship labels or metrics.

Example hypothetical metric with `service` and `env` labels:

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging"}[$__rate_interval])
)
~~~

This result can populate node `mainstat` after joining with a service inventory. If the system has **client-side** metrics carrying caller/callee labels, e.g. `http_client_requests_total{caller_service="checkout",callee_service="payment"}`, you can query:

~~~promql
sum by (caller_service, callee_service) (
  rate(http_client_requests_total{env="staging"}[$__rate_interval])
)
~~~

Then **normalize labels to `source`/`target`, add edge `id`, and join metadata**. These are **example** metric/label names, not guaranteed to exist in Prometheus. Without caller/callee data, never synthesize edges just because two services emit metrics at the same time.

### 11.2. Loki provides event evidence, not automatic topology

Logs may include `upstream_service` or `downstream_service`, yet outgoing calls are trustworthy only when explicitly logged by the application with sufficient coverage. LogQL is suited to **filtering logs** and verifying known edges:

~~~logql
{service="checkout",env="staging"} |= "payment"
~~~

This query only finds **log lines containing the string `payment`**; it does not prove every line represents an actual call or a `checkout → payment` edge. If logs include `trace_id`, use it to open the exact trace rather than counting log lines as calls/s without a strict “one log per call” contract.

### 11.3. Tempo and traces for observed relationships

Traces capture parent–child spans, resource service names, durations, and statuses. With **proper instrumentation**, relationships between calling and called services can be derived from span links, or produced via **service graph metrics** supported by tracing/metrics-generator pipelines, then aggregated into `source`/`target` and edge stats.

Constraints to document:

- **Sampling:** not every request is traced; counts from sampled traces do not automatically equal total requests.
- **Retention:** expired traces cannot verify historical edges.
- **Instrumentation quality:** spans missing `service.name`, broken parent/child links, or dropped trace context can create wrong edges or omit real ones.
- **Span kinds:** do not turn every span in the same service into a self-call; distinguish client/server/internal spans and define service dependencies cleanly.
- **Timing:** `source`/`target` and stats must come from the same investigation window if edges are labeled “observed now.”

Node graph is **not** an out-of-the-box tool for turning arbitrary TraceQL search results into accurate topology. To inspect **one request**, use **Tempo trace viewer**; for aggregated service maps, use a service-graph pipeline or normalized relationship datasets.

## 12. Validating data before moving to production

A graph can render cleanly yet still be wrong due to IDs shifting on refresh, duplicate edges, or metrics evaluated over mismatched windows. Run at least these checks:

| Check type | PASS condition | If FAIL |
|---|---|---|
| **Schema** | Edges frame present with string `id, source, target`; valid nodes frame when provided | Remap fields/query format, check Inspect |
| **Node ID** | Non-null, unique, and stable | Fix ID composition rule |
| **Edge ID** | Non-null, unique; multi-edges have distinct IDs | Define full relationship key |
| **References** | `source`/`target` point to valid in-scope nodes | Verify namespace/env and naming |
| **Direction** | Caller → callee matches stated convention | Fix relationship pipeline |
| **Stat type** | True numeric for quantitative stats | Cast numbers cleanly; avoid unit strings |
| **Stat semantics** | RPS, p95, ratio, count have accurate semantics | Fix queries and pick right units |
| **Arc total** | `arc__*` values finite, non-negative, summing near 1 | Normalize and handle 0 denominator |
| **Data completeness** | Source/timestamp visible; missing/stale checked | Never assume no-data = healthy |
| **Performance** | Node/edge count within visual/render limits | Filter scope, drill down to details |
| **Security** | Metadata/links leak no secrets; proper source permissions | Strip fields at backend, fix permissions/links |

### Checking constraints with SQL

If data is prepared in two logical tables `prepared_service_nodes` and `prepared_service_edges`, you can detect dangling edge references via joins:

~~~sql
-- SQL example for a pipeline with hypothetical tables.
SELECT e.id, e.source, e.target
FROM prepared_service_edges AS e
LEFT JOIN prepared_service_nodes AS src ON src.service_key = e.caller_key
LEFT JOIN prepared_service_nodes AS dst ON dst.service_key = e.callee_key
WHERE src.service_key IS NULL OR dst.service_key IS NULL;
~~~

**Expected result: 0 rows.** Adapt table/key names to your organization's schema. If tables already use `id/source/target` instead of `service_key/caller_key/callee_key`, adjust the join conditions accordingly.

Checking duplicate IDs:

~~~sql
SELECT service_key, COUNT(*) AS duplicate_count
FROM prepared_service_nodes
GROUP BY service_key
HAVING COUNT(*) > 1;

SELECT relation_key, COUNT(*) AS duplicate_count
FROM prepared_service_edges
GROUP BY relation_key
HAVING COUNT(*) > 1;
~~~

Both queries must also return **0 rows**. For arcs and stats, add pipeline validation: non-negative, finite fields, and arc totals with `|sum(arc)-1|` below a rounding tolerance; do not treat SQL execution success as proof that units are right.

## 13. Optimizing large graphs while preserving investigation capability

Per Node graph documentation, there is a **default display limit of roughly 200 nodes**, with excess items grouped under **Hidden nodes** to protect performance; not every node in the data necessarily appears on screen. At large scale, the **Layered** algorithm can slow down; **Force** and **Grid** layouts are alternatives to evaluate by version.

### Sensible hierarchy

1. **Service overview:** only key service nodes and service-level edges, e.g., under a few dozen nodes.
2. **Per-service drilldown:** open a subgraph for checkout showing dependencies, instances, or routes.
3. **Incident deep dive:** use Time series for progression, Loki logs and Tempo traces for exact timestamps and details.

Avoid stuffing every pod, container, endpoint, queue, and relationship into one graph. An overly dense graph becomes a “hairball” hiding meaningful nodes. Scope by `env`, `cluster`, `namespace`, `team`, or service, while always telling viewers **what is filtered**.

### Rules for color/layout

- **Layered:** fits request flows from gateway through services; do not interpret pixel distance as latency.
- **Force:** helps for topologies with cycles/dense links, though relative positions shift when nodes are added.
- **Grid:** handy for scanning nodes by stat; does not show edges as clearly as a full graph layout.
- **Node color:** encode service type or clearly explained status; avoid confusing service-type colors with error thresholds.
- **Edge thickness:** can reflect traffic after verified scaling; does not represent bandwidth or latency unless explicitly defined.

**A line on the graph proves neither 0 nor >0 current traffic** if it comes from static inventory rather than observed calls. The panel description should clarify which data is static topology and which is time-range aggregated metrics.

## 14. Common troubleshooting issues

| Symptom | Common cause | Resolution |
|---|---|---|
| Node graph reports no data | Missing valid edges frame or empty query | Check `id/source/target`, frame recognition, and time range |
| Edges appear without expected node names | Missing nodes frame or mis-mapped `title` | Add nodes frame; check `id` and `title` |
| Edges fail to connect to nodes | `source`/`target` differs from `nodes.id` due to casing/env/prefix | Standardize string IDs and validate join |
| Two identically named nodes merged into one | Using title as ID without namespace | Scope `id` by environment/cluster |
| Same service pair shows duplicate edges | Duplicate edge IDs or unaggregated relations | Normalize keys, grouping, and scope |
| `checkout → payment` arrow points backward | Caller/callee inverted in pipeline | Check trace span semantics and field names |
| `mainstat` displays text without unit formatting | Plugin parsed numeric column as string | Force number field type and set stat unit |
| Nonsensical p95 on edge | Mixing milliseconds/seconds or summing percentiles | Check units and histogram/quantile calculation |
| Node arc completely red despite zero requests | Division by zero or wrong No data fallback | Handle `null/unknown` and check denominator |
| Arcs not rendering | Missing `arc__` prefix, sum ≠ 1, or conflicting arc sections config | Check field names, numbers, sum=1, Nodes options |
| Node shows icon but hides stats | `icon` may replace default title/subtitle or inner content | Remove icon or adjust display expectations |
| Graph omits expected nodes | Display cap or filtered data | Check Hidden nodes, layout, query limits |
| Edges too thick, obscuring graph | Feeding raw request count directly into `thickness` | Scale/cap to reasonable pixel bounds |
| Clicking node shows no metadata | Missing `detail__*` or unrecognized frame | Inspect real data and fix field names |
| Links to logs/traces open wrong context | Missing time range, service, trace ID, or permissions | Check data links, sources, TTL, and RBAC |
| Prometheus data produces no edges | Metric only has node `service` label without caller/callee | Add dependency inventory, client metrics, or trace service graph |
| Two environments merged together | ID lacks environment | Use scoped IDs and consistent filters |

**Debugging order:** source query → Inspect/Data → frame names/types → IDs → source/target → stats/units/arcs → colors/layout → links/permissions. Do not try to fix broken reference keys by changing layout algorithms.

## 15. Lab exercise: building checkout service topology

**Context:** The lab needs to display `gateway → checkout → payment/inventory` in a Node graph with traffic and p95 latency on nodes and edges. Illustrative numbers come from Section 9 CSVs; the advanced part uses real telemetry if a suitable source is available in your environment.

### Part A — Understand data before drawing

1. Write the node definition: **one service in staging**. Write the edge definition: **one-way call from caller to callee**.
2. List the 4 node IDs from the CSV and explain why `title` alone cannot be the key.
3. Verify the 3 edge IDs, 6 `source/target` references, locate `checkout → payment`, and state its direction.
4. Confirm `mainstat`/`secondarystat` are numeric fields and compute the arc total for each node.
5. Use a table/Inspect view to test a row with `source="svc:staging:unknown"`, predict its impact, and fix it before handoff.

### Part B — Build the Node graph

6. In the Grafana lab with a Node graph-capable data source (such as an organization-installed Infinity plugin), load/point the nodes and edges data to **`Nodes - Node Graph` / `Edges - Node Graph` format**, or use an existing pipeline returning two frames.
7. Create a **Node graph** panel and verify in Inspect → Data that required fields exist with the right types.
8. Set **Main stat unit = requests/second** and **Secondary stat unit = seconds** for nodes; configure edges equivalently.
9. Set `arc__success`/`arc__error` as Arc sections if supported, using two colors with clear legend/description meanings.
10. Hover/click the checkout node and `checkout → payment` edge; confirm title, stats, owner/protocol are accurate.
11. Pick an appropriate layout, test zoom/pan, and observe behavior when adding an isolated node.
12. Save the dashboard and test changing refresh/time range; IDs must remain stable.

### Part C — Move from topology to incident

13. If Prometheus has service metrics, replace illustrative numbers with requests/s, 5xx ratio, and p95 properly computed over the time range.
14. If Tempo has traces/service graphs, verify a real `checkout → payment` relationship has supporting spans or metrics.
15. Add a data link from checkout to a detail dashboard or Explore passing appropriate context. Test opening a link and verify environment and timestamps.
16. For an edge with anomalous latency, open related Loki logs/Tempo traces; record conclusions only with evidence.
17. If the system lacks caller/callee data, explicitly note that **topology cannot be reliably inferred** from a standalone `service` metric, and propose needed instrumentation or inventory data.

### Submission rubric

| Evidence | Passing criterion |
|---|---|
| Schema diagram | Distinguishes `nodes` and `edges`, knows required fields |
| ID rules | Unique node/edge IDs scoped to staging |
| Link checks | All `source/target` valid; call direction right |
| Metrics | `main`/`secondary` stats have accurate types and units |
| Arcs | Both ratios sum to 1; never fakes healthy on missing data |
| Grafana Node graph | 4 nodes, 3 edges, readable titles and stats |
| Metadata and links | `detail` fields/links work where sources and permissions allow |
| Real-data verification | Cites source, time, labels, and sampling/retention if applicable |
| Maintenance/performance | Addresses large-graph handling, version/env changes, and provisioning updates |

### Self-assessment questions

1. If you only have a `service, rps` table, why is that insufficient for a dependency graph?
2. Which fields are mandatory on an edge? Is a nodes frame always mandatory?
3. Why must `source/target` reference `id` rather than just display titles?
4. You have two `checkout` services in staging and prod. How should you design their keys?
5. If an edge shows `mainstat=120`, how do viewers know whether it means 120 calls/s or 120 ms?
6. Can you put 80% CPU and 70% Memory into two `arc__*` fields on the same ring? Why or why not?
7. When should two edges between the same source/target for HTTP and gRPC share an `id` vs. have distinct `id`s?
8. A Prometheus query only returns `sum by (service)(rate(...))`. Why isn't that enough to build caller/callee pairs?
9. Why doesn't a sampled trace prove total call volume across the entire system?
10. Does a node missing from the screen always mean it doesn't exist in the data?
11. When should you use Time series or trace waterfall instead of Node graph?
12. Does a data link opening another dashboard automatically grant permission to query Prometheus/Tempo?

## 16. Pre-deployment checklist for a Node graph

1. **Define entities/relations:** what does one node and one edge represent?
2. **Verify relation source:** backed by inventory, caller/callee metrics, traces, or a service-graph pipeline.
3. **Set stable IDs:** scoped by environment/cluster when needed; never tied to row position or a single refresh.
4. **Enforce referential integrity:** `edges.source/target` match node IDs, no duplicates, accurate direction.
5. **Standardize stats:** intentional number/string types; requests/s, seconds, percent clearly defined.
6. **Verify arcs:** non-negative/finite ratios summing to 1, intentional no-data handling.
7. **Format frames per plugin:** minimal edges frame, nodes frame when needed; right names/refIds/metadata.
8. **Check Inspect:** review field names, types, node/edge counts, and raw values before tuning layout.
9. **Configure interactivity:** colors, thickness, details, and data links aid investigation without leaking sensitive data.
10. **Keep graphs compact:** filter scope, enable drilldown, mind Hidden nodes and layout limits.
11. **Cross-verify multiple signals:** open Time series, logs, and traces from the graph to investigate a real anomaly.
12. **Integrate into maintenance workflow:** if using dashboard JSON/provisioning/Git, store configuration in the managed source and re-test after upgrades.

**Takeaway:** Node graph quality depends first and foremost on **properly identified relationship data**. Once nodes and edges are normalized, metrics have clear units/semantics, and optional fields are cleanly configured, Grafana turns the node diagram into a trustworthy starting point for navigating from topology to metrics, logs, and traces during incident analysis.

### Official references

- [Grafana documentation — Node graph visualization and Data API](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/node-graph/).
- [Grafana documentation — Configure data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana documentation — Field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana Infinity plugin — Node graph, Nodes/Edges format](https://grafana.com/docs/plugins/yesoreyeram-infinity-datasource/latest/advanced-features/node-graph/).
- [Grafana documentation — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/).
- [Grafana documentation — Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/).
