# Verifying diagrams reflect real data rather than inferred architecture

In a Grafana dashboard, a **service graph** can make a distributed system look wonderfully intuitive: `frontend` calls `checkout`, `checkout` calls `payment`, and `payment` queries a database. However, an arrow appearing on the screen **does not prove** those are all call paths active in production. Nor does a missing arrow **prove** two services never communicate.

Diagrams can be hand-crafted on **Canvas**, driven by **`nodes`/`edges`** data in **Node graph**, or generated from **service graph metrics** derived from tracing. Each carries different evidence strength and limitations. Without distinguishing **declared architecture**, **observed relationships**, and **unverified hypotheses**, dashboards risk turning an illustration into misleading “operational truth.”

This lesson belongs to the **Specialized Visualizations** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. Learners design Grafana dashboards to query and visualize metrics, logs, and traces from **Prometheus, Loki, Tempo**, or compatible sources; using **Explore, panels, variables, transformations, signal linking, permissions, and provisioning** in incident investigations. The goal here is building **evidence-traceable diagrams**, rather than adding connections just because “according to architecture docs, it must exist.”

## 1. Learning objectives

Upon completing this lesson, learners can:

1. Distinguish **declared topology**, **observed topology**, and **inferred topology**.
2. Write clear conventions for **node, edge, relationship direction, observation window, metric units, and data source**.
3. Identify differences among **Grafana Node graph**, **Tempo Service Graph**, and **Canvas**, verifying suitable input data for each.
4. Query and cross-check **service graph metrics**, logs, and traces to confirm a relationship between two services.
5. Spot traps from **sampling, incomplete instrumentation, inconsistent service naming, wrong filter labels, Top N, and aggregation**.
6. Use **Explore, Query inspector, and Inspect → Data** to verify diagrams after transformations.
7. Document what lacks **sufficient evidence**, instead of manually adding or dropping nodes and edges.
8. Define acceptance criteria, provenance info, and drilldown links so on-call responders can audit every edge.

## 2. Three diagrams can look identical while stating different truths

Suppose architecture docs state `checkout` uses `payment` and `inventory`. When Grafana renders a graph showing only `checkout → payment`, several explanations are possible:

- Within the viewed window, no request needed to call `inventory`.
- `inventory` received requests without trace instrumentation.
- Traces covering that call were dropped by sampling.
- One side uses a different service name, e.g., `stock-api` instead of `inventory`.
- The metrics generator is broken, missing, or disabled.
- The query filtered to one environment/namespace/tenant.
- Architecture documentation is outdated.
- An edge was hidden by a limit, filter, or transformation.

**You cannot pick a single cause solely from a missing arrow.**

### 2.1. Distinguishing the origin of a connector

| Relationship type | Basis for drawing the arrow | Appropriate labeling | What cannot be concluded |
|---|---|---|---|
| **Declared** | System design, manifests, inventory, human-maintained diagrams | “Per declared architecture” | Does not prove live traffic in selected window |
| **Observed** | Span-pairs, dependency metrics, recorded telemetry | “Observed over last 30 minutes” | Does not prove permanence or full coverage of all flows |
| **Inferred** | Combining hints, heuristics, or investigation hypotheses | “Hypothesis — needs verification” | Insufficient evidence to confirm a real edge |
| **Hybrid** | Overlaying declared architecture with live observations | Two visually distinct data layers | Never use one line style/color for both types |

Accordingly, a title like **“Observed service calls — production — Last 30 minutes”** is far more accurate than **“Actual full system architecture”** if the data comes solely from 30 minutes of traces.

### 2.2. “Observed” and “not observed” are asymmetric

A valid span-pair can be evidence that **communication occurred** between two services within the capture scope. Yet finding no span-pair does not prove a relationship **does not exist**, because observation coverage may be incomplete.

Safe inference rules:

- **Valid edge present in telemetry:** observational evidence of the relationship per source definition.
- **No edge present:** not observed in the queried dataset/window; check coverage.
- **Edge in architecture docs, missing from telemetry:** distinguish *declared-only* from *observed*.
- **Edge in telemetry, missing from architecture docs:** mark *observed-only* for investigation; never assume an intentional change.

Never turn *No data* into a conclusion of *no connection*.

## 3. Defining a “data contract” before drawing topology

A trustworthy diagram defines every node and edge under verifiable rules, not just visual shapes.

### 3.1. What does one node represent?

A node can represent:

- A **service**: `checkout`, `payment`.
- A **workload/deployment**: `checkout-v2`.
- An **instance/pod**: `checkout-7d9f4...`.
- A **database/messaging dependency**: `postgres`, `kafka`.
- An **external/virtual node** representing an uninstrumented external party.

Choose **one primary granularity**. Never mix service-level `payment` and pod-level `payment-pod-1` in the same graph without explicitly modeling hierarchy separately.

Node identity requires a stable key. In multi-cluster/multi-tenant environments, `service.name=checkout` may not be unique; you may need a composite key such as:

```text
node_id = environment + "/" + cluster + "/" + namespace + "/" + service_name
```

This is an **illustrative internal convention**. Components are valid only when supplied by real data under team-agreed identity rules.

### 3.2. What does one edge represent?

| Edge attribute | Question to confirm | Example |
|---|---|---|
| **Source** | Which entity actually initiated the call/request? | `checkout` |
| **Target** | Which entity was called or received the message? | `payment` |
| **Direction** | Is arrow caller → callee, producer → consumer, or declared dependency? | `checkout → payment` |
| **Relation type** | HTTP request, RPC, message, database call, or documented claim? | `HTTP client/server` |
| **Time window** | Over which period does evidence apply? | Last 30 minutes |
| **Environment/tenant** | Same production/cluster/tenant? | `prod / cluster-a` |
| **Volume** | Requests or requests/second? Which source? | 12.4 req/s via metrics generator |
| **Error/duration** | Measured client-side or server-side? Window and sample base? | p95 server duration over 5 minutes |
| **Provenance** | Which query, metrics generator, trace ID, or event produced the edge? | Metric `traces_service_graph_request_total` |
| **Coverage/confidence** | Fully collected? Any sampling or limits? | Sampled traces; coverage unverified |

Two edges with identical `source/target` can differ in protocol or connection type. To distinguish HTTP calls from Kafka messages, keep **relation type** in the key or model separately; merging them into a generic “calls” edge blurs direction and meaning.

### 3.3. Checking minimum invariants

Before rendering a graph:

1. Every node has a **unique ID** within the plotted set.
2. Every edge has a **unique ID**.
3. Edge `source` and `target` reference consistently identified nodes, or follow an explicit node-derivation policy.
4. Edges have **verified direction**, never guessed from screen placement.
5. Edge stats use **the same time range and units**, or explicitly annotate differences.
6. Environment, tenant, cluster, and service filters apply consistently.
7. No duplicate nodes/edges from service renames or inconsistent label parsing.
8. No negative volumes or nonsensical error rates shown as valid numbers.
9. Missing sources are documented; never invent fake edges to fill gaps.
10. Edges dropped by Top N/limits are recorded.

## 4. Grafana Node graph is a renderer, not an auto-discovery engine

**Node graph** visualizes nodes and edges. Per Grafana documentation, **at minimum an edges data frame** is required with fields:

| Minimal edge field | Common type | Meaning |
|---|---|---|
| `id` | String | Unique edge ID |
| `source` | String | Origin node ID |
| `target` | String | Destination node ID |

Depending on version/plugin, you can also send a **`nodes` frame** with required `id` and optional `title`, `subtitle`, `mainstat`, `secondarystat`. Without a separate nodes frame, Node graph may derive nodes from edges where supported. To ensure Grafana recognizes the format, verify **frame name/`refId`** or plugin-specific metadata.

### 4.1. Illustrative edges dataset

This is a **logical table** illustrating data processed over a 30-minute window; it is **not** proof that these example services are actually communicating.

| id | source | target | mainstat | secondarystat |
|---|---|---|---|---|
| `checkout-payment-http` | `checkout` | `payment` | `12,4 req/s` | `0,8% errors` |
| `checkout-inventory-http` | `checkout` | `inventory` | `5,0 req/s` | `0,1% errors` |
| `payment-postgres-db` | `payment` | `postgres` | `8,2 req/s` | `p95 44 ms` |

Optional nodes table:

| id | title | subtitle |
|---|---|---|
| `checkout` | Checkout API | Service / production |
| `payment` | Payment API | Service / production |
| `inventory` | Inventory API | Service / production |
| `postgres` | PostgreSQL | Database dependency |

**Note:** `mainstat`/`secondarystat` can be strings or numbers depending on field type and Node graph config. A display string `"12,4 req/s"` does **not** mean the value was computed from the edge name. For real metrics, build edge stats from verified data with consistent units and windows.

### 4.2. Illustrative data model JSON, not a Grafana API payload

```json
{
  "window": {
    "from": "2026-12-08T03:00:00Z",
    "to": "2026-12-08T03:30:00Z"
  },
  "nodes": [
    {"id": "checkout", "title": "Checkout API"},
    {"id": "payment", "title": "Payment API"}
  ],
  "edges": [
    {
      "id": "checkout-payment-http",
      "source": "checkout",
      "target": "payment",
      "relation": "http",
      "observed_requests": 420,
      "evidence": "instrumented client/server spans"
    }
  ]
}
```

This is a **conceptual auditing schema**. Node graph does not natively parse `window`, `relation`, `observed_requests`, or `evidence` in this JSON as a ready-to-import format. When building a live panel, transform into **Node graph-compliant data frames** via supported data sources/plugins or transformations, keeping provenance in the source or metadata/drilldowns.

### 4.3. Workflow to feed data into Node graph

1. Identify which backend returns an **evidence-backed edges table** (transformed Prometheus metrics, SQL/API relationship records, or a compatible data source plugin).
2. Build a query returning `id`, `source`, `target` per edge, plus a separate nodes set if needed.
3. In **Table / Inspect → Data**, verify field names, data types, and IDs actually exist.
4. Select **Node graph** and inspect rendered edges; never work around missing IDs by hand-drawing unsourced arrows.
5. If using transformations or query frame names, verify Node graph recognizes **`edges`** and **`nodes`** per your version.
6. Check for duplicate edges, phantom nodes, arrow direction, filter bugs, and time ranges.
7. Test tooltips/drilldowns on each edge to confirm users can trace back to queries/traces.

Node graph **does not know your product's architecture**; it only draws the relationship data you give it. If the data source feeds bad links, a gorgeous diagram is still wrong.

## 5. Tempo Service Graph: topology observed from traces via a metrics pipeline

In the Grafana ecosystem, a **Tempo Service Graph** typically comes from traces and **trace-derived metrics**, not from reading service names out of dashboard configs.

Per Grafana docs, the typical data pipeline:

```mermaid
flowchart LR
    A["Apps with tracing instrumentation"] --> B["OpenTelemetry Collector / Grafana Alloy / Tempo ingest"]
    B --> C["Tempo / trace pipeline"]
    C --> D["Metrics generator or Alloy service graphs"]
    D --> E["Prometheus-compatible metrics backend"]
    E --> F["Grafana Tempo data source + linked Prometheus"]
    F --> G["Explore Service Graph / Node graph"]
    C --> H["Traces for drilldown"]
    G --> H
```

This illustrates the **conceptual pipeline**; an environment may generate metrics in Alloy/Collector rather than Tempo's metrics-generator depending on deployment architecture.

**Common prerequisites:**

- Traces contain sufficient client/server or producer/consumer spans following semantic conventions.
- **Service graph metrics generation** is enabled and healthy.
- Metrics ship to a **Prometheus-compatible** backend.
- Grafana's Tempo data source is linked to the Prometheus data source storing those metrics, per your version's configuration.
- User accounts have query permissions for the target instance, tenant, and data source.

Configuring Tempo solely for trace-ID lookup **does not automatically produce** service graph metrics. An empty graph may mean the metrics pipeline isn't enabled, not that services are decoupled.

### 5.1. Common service graph metrics

| Metric | Type/meaning | Proper use |
|---|---|---|
| `traces_service_graph_request_total` | Counter of requests between service pairs | Compute observed relationship counts/rates |
| `traces_service_graph_request_failed_total` | Counter of failed requests between service pairs | Compute failure rates or error ratios with valid denominators |
| `traces_service_graph_request_server_seconds` | Histogram of server-side duration | Compute latency distribution per pair and window |
| `traces_service_graph_request_client_seconds` | Histogram of client-side duration | Analyze client perspective if emitted by pipeline |
| `traces_service_graph_connection_info` | Gauge indicating edge presence when corresponding feature is enabled | Not present by default in every deployment |

Actual names, labels, and presence must **be verified in the Prometheus backend**. Common labels include `client`, `server`, and `connection_type`. Not every metric is emitted across all versions or configurations.

### 5.2. Inspecting real metrics in Explore

Select the linked Prometheus data source and run an exploration query:

```promql
{__name__=~"traces_service_graph_request.*"}
```

This is a discovery query—**do not use it directly on large dashboards** if cardinality is high. If it returns empty, inspect metrics-generator/Alloy, remote write, tenant, labels, permissions, and time range before concluding “no relationships.”

For request counters between services, an illustrative rate query:

```promql
sum by (client, server) (
  rate(traces_service_graph_request_total[5m])
)
```

To distinguish HTTP from messaging/database calls, preserve the relevant label (e.g., `connection_type` if actually present on metrics) in edge identity. Using `sum by (client, server)` alone **merges different connection types**, making an edge label like “HTTP” potentially inaccurate.

### 5.3. Per-edge error statistics

Counting failed requests by client/server:

```promql
sum by (client, server) (
  rate(traces_service_graph_request_failed_total[5m])
)
```

Error percentage over requests with the exact same definition:

```promql
100 *
sum by (client, server) (
  rate(traces_service_graph_request_failed_total[5m])
)
/
sum by (client, server) (
  rate(traces_service_graph_request_total[5m])
)
```

Requirements for validity:

1. Same time window and same population.
2. `client/server` labels keep consistent meaning without renaming across sides.
3. Errors are defined consistently by instrumentation/metrics-generator policy.
4. Denominator has data and is non-zero.
5. Coverage and sampling do not distort the two metrics into incompatible scales.

If the failed metric is absent, the query may return **no series** instead of automatically **`0%`**. Before applying a rule substituting missing with 0, verify total requests were genuinely observed and instrumentation guarantees zero errors in the live sample—never fill 0 just to turn nodes green.

### 5.4. Latency and window alignment

For an emitted classic server-duration histogram with valid bucket series:

```promql
histogram_quantile(
  0.95,
  sum by (client, server, le) (
    rate(traces_service_graph_request_server_seconds_bucket[5m])
  )
)
```

The unit is **seconds** if following the `_seconds` convention. This is **estimated p95 across spans processed by the pipeline** in that window, not necessarily p95 of **all production requests** if trace sampling drops flows or metrics-generator coverage is partial.

Never add p95 values across multiple edges to infer end-to-end request p95; quantiles across different sets **do not add linearly** and depend on real execution paths.

## 6. What evidence do traces provide for an edge?

A `client → server` edge in a service graph is typically detected when matching **client and server spans** exist for a request. For messaging, it can be **producer/consumer**; for databases, metrics generators may emit a **dependency node** from client spans and database attributes.

### 6.1. Example observed trace

```text
Trace ID: 9b08a82b7b754b1dbdd0c19ff1d04af2
checkout /confirm       0 ms ─────────────────── 420 ms
  payment authorize    20 ms ────────────── 260 ms
    postgres query     50 ms ─── 94 ms
  inventory reserve   270 ms ───── 350 ms
```

If span attributes and parent–child relationships confirm:

- `checkout → payment`: one observed call.
- `payment → postgres`: one observed dependency, potentially represented as a database/virtual node depending on pipeline.
- `checkout → inventory`: one observed branch in the trace.

Yet **never draw `checkout → postgres`** simply because `postgres` appears in the same trace. An indirect relationship is not a **direct call**. Nor should you draw `inventory → postgres` when this trace offers no evidence for that link.

### 6.2. A single trace does not prove “all call paths”

One trace proves **one execution path was recorded**, not the entire topology. A rare call path may not appear in a 30-minute query or may be dropped by sampling. Therefore:

- To confirm **a specific path can occur**, a relevant trace is strong evidence.
- To measure **average traffic**, use aggregated metrics accounting for sampling.
- To decide a dependency **no longer exists**, gather stronger evidence: instrumentation coverage, long observation windows, configs/ownership, and independent sources.

### 6.3. Virtual nodes are not verified like instrumented services

Tempo service graphs can generate **virtual nodes** representing external or uninstrumented peers, such as external clients, databases, or downstreams lacking server spans.

Virtual nodes are helpful, yet their names and positions depend on **peer attributes and processor inference rules**. Style/annotate them differently from fully instrumented service nodes. Never treat a virtual node as an owned microservice or confirm exact dependencies purely from an inferred name.

## 7. How sampling, instrumentation, and coverage distort topology

A service graph is an **observational image**, so its fidelity depends on how telemetry is generated and collected.

| Issue | Impact on graph | Verification step |
|---|---|---|
| **Head/tail sampling** | Drops traces and can omit rare edges | Check sampling policy, sampler placement, count-scaling behavior |
| **Missing client/server spans** | Fails to pair hops, creates virtual nodes, or drops edges | Check instrumentation, span kinds, parent IDs |
| **Inconsistent `service.name`** | Splits one service into two nodes or miswires edges | Compare `service.name`, environment, namespace |
| **Collector/metrics-generator failure** | Empty graph or widespread missing edges | Inspect ingestion, queues, generator health, remote write |
| **Partial request instrumentation** | Request/error rates don't represent full system | Compare against Prometheus application counters |
| **Tenant/environment filters** | Edges reflect only a subset of population | Verify data source, org, tenant, and variables |
| **Short time range** | Infrequent call paths invisible | Test longer observation windows and check retention |
| **Cardinality limits** | Series capped/dropped; services missing | Inspect metrics-generator limits and scrape status |
| **Over-aggregation** | Merges distinct protocols or clusters | Retain essential distinguishing labels |
| **Transformations/Top N** | Hides nodes/edges even when observed at backend | Inspect Data before/after transforms; check limits |

### 7.1. Why sample count does not equal true request count

Suppose an app serves 100,000 requests while the pipeline keeps roughly 10% of traces. If service graph metrics are generated **after sampling**, a counter observing ~10,000 requests cannot be labeled **100,000 real requests**.

Some deployments support scaling counts by sampling rate/attributes, yet you must verify:

- Sampling rate is accurately attached to relevant traces/spans.
- The processor is actually configured to apply that rate.
- Count scaling doesn't corrupt error/duration distributions under non-uniform sampling.
- Scaled counts match an independent source like application HTTP counters.

**Graph coverage** also differs from trace IDs searchable manually: a pipeline may generate metrics upstream of where sampled traces are persisted.

### 7.2. Cross-checking against application metrics

Suppose Prometheus counter `http_server_requests_total` shows:

```promql
sum by (service) (
  rate(http_server_requests_total{service="payment"}[5m])
)
```

While service graph metrics show calls/sec for `checkout → payment`:

```promql
sum(
  rate(traces_service_graph_request_total{
    client="checkout",
    server="payment"
  }[5m])
)
```

The two numbers **do not have to match**:

- Application metrics may count inbound traffic from **multiple callers**, not just checkout.
- Retries, fan-out, async messaging, or client vs server instrumentation differ.
- Sampling and metric-generation points differ.
- Scopes, time windows, labels, tenants, or counted request types differ.

To use them as coverage checks, **align definitions and scopes** first. Discrepancies are clues to investigate, not automatic proof that one query is wrong.

## 8. Prometheus and Loki can also prove relationships—if metrics/events encode them

Not every diagram has to originate from Tempo. Systems whose app instrumentation records explicit **caller/callee** labels in metrics also provide observational relationship evidence.

### 8.1. Example outbound request metric with caller/callee

Suppose a system emits `outbound_requests_total` with `caller`, `callee`, and `environment` labels:

```promql
sum by (caller, callee) (
  rate(outbound_requests_total{
    environment="production"
  }[5m])
)
```

Once metric names and labels are verified, this yields outbound request rates per pair. Still confirm:

- Does the metric count **executed calls** or merely scheduled attempts/retries?
- Are pairs normalized to canonical service names?
- Could one request be counted multiple times by sidecars, clients, and collectors?
- Are any call paths uninstrumented?
- Is `callee` a target service, route, endpoint, or raw hostname?
- Do semantics differ between HTTP calls and async messages?

**Never infer caller/callee from metrics carrying only `service` and `status`.** An inbound request counter per service reveals nothing about who called it.

### 8.2. Structured log events vs free-form log messages

A structured log like:

```json
{
  "event": "outbound_request_completed",
  "source_service": "checkout",
  "target_service": "payment",
  "protocol": "http",
  "request_id": "req-42",
  "status_code": 200,
  "event_time": "2026-12-08T03:10:00Z"
}
```

can support edge evidence if the event semantics and pipeline are reliable. Loki can query/parse these logs, e.g.:

```logql
{service_name="checkout"} | json | event="outbound_request_completed"
```

However, this query **returns log events**, not automatically an `id/source/target` data frame or requests/s stats. Building a graph requires valid aggregation pipelines/transformations/backends.

Also watch out for:

- A retried request writes multiple outbound events; event count ≠ logical user requests.
- Duplicate log writes inflate edge counts/volumes.
- Application-logged `target_service` may be an alias or endpoint.
- Late or dropped logs reduce coverage.
- Plain text `"calling payment"` in general logs is **not a relationship data contract**.

**Avoid regexing arbitrary log prose to “auto-discover topology”** without validation, as matches mix debug noise, config dumps, examples, and exceptions.

## 9. Canvas vs Node graph: declared diagrams vs observed diagrams

Grafana **Canvas** lets you build flexible fixed layouts of visual elements bound to data values, links, or graphics depending on version. It suits **fixed-layout operational diagrams** rather than runtime relationship discovery.

### 9.1. Semantic boundaries

| Presentation | Strength | Risk |
|---|---|---|
| **Hand-laid Canvas** | Clear architecture layout aligned with ownership | Easy to misread as all connections observed in real time |
| **Data-driven Node graph** | Nodes/edges generated from observed relationships | Edges vanish if telemetry is missing or queries misfilter |
| **Tempo Service Graph** | Connects traces with RED metrics and discovered calls | Depends on metrics-generator/Alloy, sampling, instrumentation |
| **Hybrid diagram** | Places expected architecture beside observed topology | Must visually separate source type and confidence |

A manual Canvas works well when titled **“Declared checkout architecture — approved design”**. It becomes misleading when titled **“Live requests flowing between services”** without real edge observations.

### 9.2. Using hybrid diagrams without blurring evidence

When overlaying **declared** and **observed** edges:

- Use **two separate panels** or **clearly explained line styles** (e.g., dashed declared, solid observed) if supported.
- Label data sources explicitly: inventory/config vs telemetry.
- Include an **unverified/unknown** state for unconfirmed relationships.
- Scope the time range explicitly to the observed layer; avoid applying “Last 30 minutes” to timeless declared architecture.
- Record timestamp and owner of the declared architecture.

Never color declared edges green to imply requests succeeded. Colors need strict rules, not decoration.

## 10. Step-by-step workflow to verify every edge back to source data

A strong incident dashboard answers: **“If I click this edge, what evidence backs it up?”**

### Step 1 — Lock down context

Record:

- Dashboard/panel, data source UIDs, and tenant.
- **Absolute** timestamps or relative range and timezone.
- Variables: `environment`, `cluster`, `namespace`, `service`.
- Query resolution, `rate()` window, and limits.
- Deployment version and metrics-generator source if known.

If one person inspects the graph in production while another opens Explore in staging, their findings do not validate each other.

### Step 2 — Pick a key edge and read its labels

Example: edge `checkout → payment` labeled “12.4 req/s.” Verify:

1. Arrow means **caller/client → callee/server**, not reversed.
2. `12.4` is **requests/s**, not log lines/s or total requests.
3. Is the calculation window 5 minutes or the entire dashboard range?
4. Does the edge merge multiple `connection_type`s or tenants?
5. Is `payment` the canonical name actually existing in the selected scope?

### Step 3 — Check the source query in Explore

If the edge comes from Tempo service graph metrics, query the linked Prometheus data source:

```promql
sum(
  rate(traces_service_graph_request_total{
    client="checkout",
    server="payment"
  }[5m])
)
```

Compare against the displayed number at that timestamp/window, noting step, reduction, and filter differences. If generated from another metric, run the **actual query** used by that panel—never assume every edge comes from Tempo.

### Step 4 — Verify with a trace when possible

In Explore/Tempo, search traces matching the service and time window. Open a trace showing:

- Both involved services.
- Valid client/server spans and parent–child links.
- Timestamps within the incident window.
- Attributes (if present) confirming protocol or downstream dependency.

**One matching trace proves one observed call**, not overall request rate. Failing to find a trace may stem from retention or sampling and does not automatically invalidate metrics emitted earlier in another pipeline.

### Step 5 — Inspect logs in the same window

In Loki, search logs for the client/server services at the same time. Check `request_id`/`trace_id` if correlation fields are logged. Logs help explain errors, though not every `timeout` log proves the drawn call direction.

### Step 6 — Inspect data frames and transformations

In the panel, open **Inspect → Data** and check:

- Frames and `id/source/target` fields.
- Node data and any edges missing endpoints.
- Which queries supply edges vs stats.
- Whether transformations (Join/Filter/Group/Limit) dropped or duplicated edges.
- Whether blank/null/zero values were mapped to a “healthy” color.

In **Query inspector**, examine the executed query, interval, interpolated variables, and backend errors. If the rendered graph differs from raw queries, isolate the bug inside the data source plugin or transformations.

### Step 7 — Record verification notes

Every audited edge should support a **brief audit record**:

| Field | Example |
|---|---|
| Edge ID | `checkout-payment-http` |
| Source → Target | `checkout → payment` |
| Evidence status | Observed / Declared-only / Inferred / Unverified |
| Time window | `2026-12-08 03:00–03:30 UTC` |
| Source & query | Prometheus `traces_service_graph_request_total` |
| Unit | Requests/s, 5m window |
| Confirming trace/log | Accessible ID or link, if available |
| Limitations | Sampling, incomplete instrumentation, virtual node |
| Conclusion | “Observed requests from checkout to payment in this window” |
| Unproven claims | “Cannot confirm full traffic coverage or absence of other dependencies” |

Operators don't need to fill out this table manually for every edge on every refresh, yet **at least critical edges and graph-generation rules must be auditable**.

## 11. Traps that make diagrams look right while lying

### 11.1. Indirect paths drawn as direct calls

A trace contains `checkout → payment → database`. If a query pairs every service sharing the same trace ID, it invents a **phantom edge `checkout → database`**. Always require **explicit span relationships or edge-defined metrics**.

### 11.2. Inverted arrows

Metrics carry `client/server` labels, yet someone writing a transformation swaps `source/target`. Verify against a trace with known caller and callee rather than trusting graph layout.

### 11.3. Merging services across environments

Both production and staging run `checkout`. If a query runs `sum by (client, server)` against a shared data source, volumes combine. Keep environment labels or enforce tenant/cluster isolation directly in the query.

### 11.4. Disappearing edges from zero traffic or short windows

A dependency might run only in nightly batch jobs. In “Last 15 minutes,” the edge disappears—that means **unobserved in this window**, not removed from the architecture.

If Top N limits by traffic, low-volume edges disappear. Document clearly **“showing Top N by traffic only”** and provide a link to the full list when needed.

### 11.5. Over-interpreting green/red colors

A node colored green by **sampled request success rate** does not prove the entire service is healthy. A red node reflects a recorded error, yet still needs context on thresholds, denominators, windows, and completeness.

**Threshold colors on a graph do not create Alerting rules.** For on-call paging, configure independent alerts aligned with SLIs/SLOs and No Data/Error policies.

### 11.6. Reading layout as physical network topology

Pixel distance between nodes, top/left placement, or curved connectors in Node graph come from **visual layout algorithms or UI rendering**. Never interpret them as:

- Physical distance between servers.
- Network hops.
- Priority order.
- High/low latency unless bound to explicit metrics and legends.
- Availability zone or region placement.

To depict physical network architecture, use an appropriate dataset and separate annotations.

### 11.7. Comparing two time ranges with mismatched graph rules

Pre-deploy and post-deploy graphs can differ purely because:

- Sampling rate changed.
- Tempo metrics-generator was newly enabled.
- Service names changed.
- Time range or traffic volume shifted.
- Query filters changed.
- One side exceeded retention.
- Edge cutoff/Top N threshold differed.

When comparing topologies across time, document **source definitions and coverage on both sides** instead of blaming code changes for observability changes.

## 12. Investigation scenario: Is “Checkout calls Database directly” true?

A Node graph dashboard displays:

```text
checkout ────────────────> postgres
   |
   └──────> payment ─────> postgres
```

Per architecture docs, only `payment` is permitted to access `postgres`. On-call suspects an **architecture violation** from `checkout`.

### 12.1. Hold off on jumping to conclusions

Possible explanations:

1. There is a **real direct call** from checkout to the database requiring action.
2. Graph queries generated a phantom edge by linking all services inside one trace.
3. Two clusters/tenants use the same database name.
4. The graph merges multiple environments.
5. A virtual database node was inferred differently from the real service.
6. Edge direction or fields were inverted during transformation.
7. Outdated log parsing emitted an old runtime relation.

### 12.2. Verification steps

1. Lock the graph's time range and environment.
2. Open **Inspect → Data** to find edge `checkout → postgres` and its ID/provenance.
3. Check Query inspector to see whether the edge comes from service graph metrics or custom data.
4. If from Tempo, search traces/client DB spans actually originating from `checkout` and inspect database/service attributes.
5. Check edge metrics:

   ```promql
   sum(
     rate(traces_service_graph_request_total{
       client="checkout",
       server="postgres"
     }[5m])
   )
   ```

   This query is valid only if the metric and `server="postgres"` label exist in your pipeline. Virtual nodes may use different names; inspect real labels first.
6. Cross-check egress/network logs if collected and authorized.
7. Classify the finding: **Observed direct**, **Declared-only**, **Virtual/heuristic**, **Query artifact**, or **Insufficient evidence**.

### 12.3. Example evidence-backed conclusion

> “Between 03:00–03:30 UTC, Service Graph shows edge `checkout → postgres`. The source query confirms a metric with `client=checkout`/`server=postgres`. However, no client database span has been verified in traces yet, nor has the virtual node naming been confirmed. Therefore we have an **observation from metrics-generator, yet insufficient evidence to confirm checkout directly accesses the production database**. Check span attributes and environment labels.”

If you subsequently find a valid trace with a client DB span from checkout in the same environment, update the conclusion to **“observed at least one direct database call”**—still without assuming all requests follow that path.

## 13. Choosing visualizations and presenting provenance

| Need | Suitable approach | Honest label |
|---|---|---|
| View call relationships observed via traces | Tempo Service Graph or Node graph from service-graph metrics | “Observed calls, from traces, [time range]” |
| Approved architecture diagram | Canvas/diagram with owner/review metadata | “Declared architecture — reviewed date” |
| Compare declared vs observed | Two panels or overlay with distinct legend | “Declared vs observed; coverage may be incomplete” |
| Investigate one specific request | Tempo Trace view | “Trace of request [trace ID]” |
| Inspect traffic/error/p95 per dependency | Table/Time series alongside service graph | “RED metrics per client/server pair” |
| Audit rare edges or Top N omissions | Table with `source/target/count/coverage` | “Full list under query scope” |
| Find when a dependency began failing | Time series per service pair | “Error ratio on observed edge over time” |

Graph and Table complement each other: the graph exposes structure, while the Table lets you **read exact edges, filters, and units**; traces provide proof of individual execution paths.

### 13.1. Writing clear titles and captions

A panel should state:

- **Observed / Declared / Inferred**.
- Source: Tempo service graph metrics, Prometheus app metrics, structured events, or inventory.
- Time range: dynamic per dashboard or fixed window.
- Edge semantics: HTTP calls, messaging, database dependencies.
- Active filters: environment, cluster, tenant, service.
- Caveats: sampling, incomplete instrumentation, Top N, virtual nodes.

Example:

**“Observed service requests · production · Last 30 minutes · Tempo metrics generator · edges may be missing due to sampling”**

Use descriptions, tooltips, or companion panels to preserve clarity without making panel titles sprawling.

### 13.2. Data links per node/edge

Where the visualization supports data links or context menus with relevant fields, configure drilldowns:

1. Edge `checkout → payment` → **Explore Prometheus** querying rate/errors for that exact client/server pair.
2. From either node → **Loki logs** matching service, environment, and time window.
3. From logs with `trace_id` or Tempo Service Graph → **trace search/trace view**.
4. From trace → back to service metrics in the same time context.

Requirements:

- Pass exact **`client`/`server`** and **`environment`** values rather than altered display titles.
- Grafana and backend permissions must allow opening the link.
- Tenant/data source UIDs must match the target environment.
- Never place API tokens, secrets, or sensitive request payloads in URLs or node metadata.
- A clickable link opening another dashboard does not prove an edge—the destination must let responders inspect underlying data.

## 14. Checklist for diagnosing a missing or inaccurate Service Graph

| Symptom | Possible cause | Verification step |
|---|---|---|
| Graph completely empty | Service graphs disabled, missing linked Prometheus, wrong tenant, no traces | Check metrics-generator/Alloy, linked data source, sample metrics in Explore |
| Traces exist but zero edges | Missing client/server span pairs or generator not emitting metrics | Inspect span kinds, parent links, and remote write |
| Some nodes appear while key services vanish | Sampling, instrumentation gap, time range, filters, high cardinality | Compare telemetry coverage and per-service metrics |
| Node names mismatch inventory | Wrong `service.name`, virtual node, or unnormalized names | Check resource/peer attributes |
| Inverted edge direction | Swapped source/target mapping or misunderstood producer/consumer | Verify against a trace with known caller/callee |
| Unexpected edge | Merged environments, heuristic, virtual node, or bad query join | Inspect fields, query labels, trace evidence |
| Edge volume lower than app RPS | Sampling or differing population/cadence | Compare sampling, source metrics, and filters |
| Node/edge reports 0% errors when data is missing | Zero-filling, absent error series, or empty denominator | Inspect raw frames and ratio expressions |
| Graph shifts across refreshes | Sliding time window dropping sparse edges | Pin absolute range and compare queries |
| Tooltip/edge stats disagree | Different reductions/units, multiple frames, or transformations | Compare raw query and Inspect → Data |
| Graph slow/unreadable | Too many nodes/edges, high cardinality, unfiltered | Narrow scope, view Table, drop non-essential labels |
| Graph works yet Service Graph table is empty | Separate span metrics not generated despite service graph metrics existing | Check `traces_spanmetrics_*` metrics and span-metrics config |

In newer Grafana releases, the **Service Graph view** may rely on separate **span metrics** to populate its companion statistics table alongside the node graph. Thus, **a working node graph with an empty detail table** doesn't necessarily mean edge data is broken—verify the corresponding metrics group.

## 15. Security, ownership, and provisioning

A topology diagram can reveal **service names, dependency paths, databases, clusters, internal resources, and infrastructure layout**. Therefore, publishing graphs must follow the same access controls as other metric/log/trace panels.

| Layer | Required check |
|---|---|
| **Dashboard/folder** | Appropriate Viewer/Editor/Admin or RBAC roles |
| **Data sources** | Query rights for Tempo, Prometheus, Loki, and relevant tenants |
| **Metrics generator/collector** | Only authorized workflows alter sampling, labels, processors, and remote write |
| **Node/edge metadata** | Free of secrets, tokens, request bodies, or unnecessary sensitive details |
| **Data links** | Links never bypass destination permissions; no credentials in query/URL |
| **Provisioning/GitOps** | Queries, transformations, source/target mappings, UIDs, field options, and panel links tracked in managed config |
| **Owner** | Named owner responsible for edge definitions, virtual nodes, and coverage |

When dashboards are provisioned from Git, manual UI edits may be overwritten. Update the **primary configuration source**, review diffs, and verify on the target instance. If you lack permission to enable metrics generation, never fabricate unsupported “substitute” edges—log a **data blocker** and coordinate with telemetry admins.

### 15.1. Controlling cardinality without distorting truth

Service graph metrics can explode in cardinality if high-churn labels like request ID, pod UID, or raw endpoints are added. Bound dimensions to fit backend capacity and investigation needs.

When reducing labels:

- Never strip environment/cluster if doing so merges distinct services.
- Never use normalized display names as IDs where collisions can occur.
- Never hide rare edges while claiming “all dependencies.”
- Choose aggregations preserving **entity granularity** and **relation type**.

A clean solution is typically **one clear service-level graph**, paired with instance-level Tables/drilldowns and controlled filters—rather than plotting every pod at once.

## 16. Lab exercise: verifying a telemetry-based service graph

### Prerequisites

Grafana access with Explore permissions. Service graph steps use Tempo, metrics-generator/Alloy, and a Prometheus-compatible backend **if already present in your environment**; otherwise, practice verification using a sample edges table explicitly labeled “illustrative,” while **never calling it observed production topology**. Modifying production collectors/rules is not required for this lab.

### Part A — Check metric sources

1. Open **Explore → Prometheus**.
2. Check whether `traces_service_graph_request_total` exists:

   ```promql
   traces_service_graph_request_total
   ```

3. If present, list actual `client`, `server`, and `connection_type` labels.
4. Run `sum by (client,server)(rate(traces_service_graph_request_total[5m]))`, pick a positive pair, and record time range and units.
5. Run failure rate or latency queries if those metrics exist; never replace absent metrics with fake numbers.
6. If empty, record **“service graph metrics unverified”** along with prerequisites to inspect. Do not declare “no edges exist.”

### Part B — Check Service Graph view

1. Open Explore, pick **Tempo**, and locate **Service Graph** mode if supported by your version and data source.
2. Confirm the Tempo data source links to the Prometheus backend receiving metrics-generator output.
3. Select the same time range checked in Part A; cross-check nodes/edges against `client/server` pairs.
4. Open a populated node/edge and verify rate/error/duration and legends.
5. If supported, open a related trace and confirm the client/server span relationship.
6. Note any edges present in metrics yet lacking searchable traces, plus likely causes: sampling, retention, filters.
7. Inspect a virtual node if present and explain why it must not be equated with a fully instrumented service.

### Part C — Check Node graph data frames

1. In a test environment, prepare an `edges` table with `id`, `source`, `target` from a **valid observed source or clearly labeled illustrative data**.
2. If needed, prepare a `nodes` frame with consistent IDs/titles; confirm every edge references valid node IDs.
3. Select Node graph and check arrow directions and edge counts.
4. Use **Inspect → Data** to spot duplicate edges, missing IDs, wrong field types, or transformations dropping edges.
5. In your **lab dashboard**, test a copy of the query with `source`/`target` inverted, observe the wrong diagram, then fix it against evidence.
6. Add descriptions covering provenance, scope, and sampling; never title illustrative data “Standard Architecture.”
7. Keep a companion Table with `source,target,rate,evidence` for manual cross-checking.

### Part D — Compare observed vs declared

1. List **declared dependencies** from the lab scenario given in this lesson (do not read external project files).
2. List **observed edges** from real lab metrics/traces if available.
3. Classify:

   | Edge | Declared? | Observed in window? | Conclusion |
   |---|---|---|---|
   | `checkout → payment` | Yes | Yes | Observational evidence present |
   | `checkout → inventory` | Yes | Not seen yet | **Unverified**; do not delete from architecture |
   | `checkout → postgres` | No | Present in metric, span unverified | Check direct call / virtual node / query |
   | `payment → postgres` | Yes | Yes | Evidence present, still verify environment level |

4. For discrepancies between declared and observed, record **hypotheses**, verification queries, and outcomes rather than redrawing by intuition.
5. Compare **Last 15 minutes** vs **Last 24 hours**: infrequent edges may show up only over longer windows.

### Part E — Hand-off checks

1. Set title stating **Observed/Declared** and time range.
2. Document call direction, units, and error ratio calculation if applicable.
3. Configure data links/drilldowns to Explore or Table/traces as supported by your version.
4. Test with a Viewer-level account and verify links to Prometheus/Loki/Tempo.
5. Save, reload, and confirm queries, transformations, mappings, and data source UIDs.
6. If provisioned, verify the deployed instance reflects the managed configuration source.

### Acceptance rubric

| ID | Passing requirement |
|---|---|
| **AC-01** | Distinguishes declared, observed, and inferred; recognizes “unverified” cases |
| **AC-02** | Documents node/edge identity, call direction, time range, units, and provenance |
| **AC-03** | Reads `edges` frames with `id/source/target` and traces edge origin |
| **AC-04** | For Tempo Service Graph, verifies metrics-generator/Alloy and linked Prometheus data source |
| **AC-05** | Uses concrete queries to check at least one client/server pair or accurately documents data blockers |
| **AC-06** | Explains how sampling, instrumentation, and virtual nodes omit or skew graphs |
| **AC-07** | Never infers direct edges solely because two services share a trace |
| **AC-08** | Cross-checks Inspect Data against the graph and catches a mapping/filter/transform flaw in lab |
| **AC-09** | When the graph is empty, never concludes the system has zero dependencies |
| **AC-10** | Provides verification drilldowns alongside notes on scope and sampling |
| **AC-11** | Preserves UIDs, filters, data links, and permissions across Save/reload |
| **AC-12** | Never declares incident root cause solely from graph colors or layout |

## 17. Pre-publication checklist

- [ ] Title distinguishes **observed topology** from **declared architecture**.
- [ ] Nodes have stable IDs and clear granularity: service, pod, database, or virtual node.
- [ ] Edges have ID, source, target, and explicit **relation definition**.
- [ ] Arrows reflect **data-verified direction**, not visual layout.
- [ ] **Time range, environment, tenant/cluster, units**, and calculation windows are explicit.
- [ ] For Service Graph, metrics generation is enabled and queried from the linked Prometheus source.
- [ ] Sampling and instrumentation coverage are documented or marked **unverified**.
- [ ] Distinct connection types or environments are not merged where doing so alters edge meaning.
- [ ] “Missing edge” is never treated as proof that a relationship does not exist.
- [ ] Virtual nodes are distinguished from instrumented services.
- [ ] Direct edges are not invented from indirect relationships within one trace.
- [ ] **Top N, filters, thresholds, and transformations** are checked so key edges aren't hidden.
- [ ] Edge stats state **units and source**, never confusing sampled calls/s with system-wide requests/s.
- [ ] **Explore, Query inspector, and Inspect → Data** verified at least critical edges.
- [ ] Investigated edges link to matching **traces/logs/metrics** where permissions allow.
- [ ] Graph leaks no secrets or sensitive architecture details to unauthorized accounts.
- [ ] Saved/provisioned configs are reviewed, owned, and validated post-deploy.

## 18. Self-check questions

1. What does a `checkout → payment` line in Service Graph prove, and what does it fail to prove?
2. Why isn't an edge absent over 15 minutes enough to conclude a dependency was removed?
3. What three minimum fields are required to feed edge data into Grafana Node graph?
4. Why must instrumented service nodes be distinguished from virtual nodes?
5. Through what pipeline is Tempo Service Graph generated from traces, and what backend metrics does it need?
6. Why can `traces_service_graph_request_total` be lower than request counts from an application counter?
7. With 10% trace sampling, can you present service graph counters as total request traffic? What must be verified?
8. Why doesn't a single trace showing `checkout → payment → database` justify drawing `checkout → database`?
9. Seeing an edge with `client=checkout, server=payment`, how do you verify arrow direction?
10. If Node graph and a companion table disagree on stats, which Query inspector and transformation checks do you run?
11. Why doesn't visual proximity between nodes represent physical network distance?
12. Is a Loki query matching `"calling payment"` sufficient proof of a runtime dependency?
13. What happens if a query merges production and staging labels?
14. When a graph exceeds 100 edges and uses Top N, what caveat must be documented?
15. When should you use Canvas labeled declared instead of claiming observed?
16. If a node turns red, which numbers, windows, and thresholds must you inspect before concluding the service is failing?
17. If a diagram has data links to another dashboard, does the link itself constitute proof?
18. Why does storing a dashboard via provisioning fail to fix missing backend instrumentation?

## Takeaways

**Visualizations do not create new facts.** Node graph renders only the nodes and edges supplied by data sources. Tempo Service Graph relies on a trace-to-metrics pipeline and can drop edges due to sampling, instrumentation gaps, or configuration. Canvas illustrates declared architecture without proving live traffic flows along drawn arrows.

To keep diagrams trustworthy, make **evidence type → time & scope → node/edge definitions → query source → coverage → per-edge verification** explicit. Whenever data is missing, mark it **unobserved/unverified**—never invent edges from hypotheses, nor delete architectural dependencies merely because a graph renders empty. A strong diagram helps on-call engineers see **which relationships were observed, backed by which data, and where to verify them**.

## References

- [Grafana Docs — Node graph panel](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/node-graph/): `nodes`/`edges` frame structure and required fields.
- [Grafana Docs — Service Graph and Service Graph view](https://grafana.com/docs/grafana/latest/datasources/tempo/service-graph/): traces → metrics → graph pipeline and querying Service Graph.
- [Grafana Tempo Docs — Service graphs](https://grafana.com/docs/tempo/latest/metrics-from-traces/service_graphs/): `client`/`server` labels, metrics, virtual nodes, sampling, and span-pair detection.
- [Grafana Tempo Docs — Troubleshoot Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/troubleshooting/): diagnosing metrics-generator, data source links, and Service Graph tables.
- [Grafana Tempo Docs — Choose where to generate metrics from traces](https://grafana.com/docs/tempo/latest/metrics-from-traces/where-to-generate-metrics/): sampling limits and metric generation placement.
