# Using Canvas to present system diagrams bound to live data

A typical Grafana dashboard answers “**when did latency spike?**” using time series charts. During an incident across a gateway, order service, inventory service, and payment service, operators also want to know “**which component is anomalous, what does it depend on, and where should I click to investigate next?**” In that situation, the **Canvas visualization** lets you combine a **designer-arranged system diagram** with **live values fetched from data sources** inside a single panel.

This lesson belongs to the **Specialized Visualizations** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module. The module scope covers designing Grafana dashboards to query and visualize **metrics, logs, and traces** from **Prometheus, Loki, Tempo**, or compatible backends, using Explore, panels, variables, transformations, signal linking, permissions, and provisioning during incident analysis. This lesson focuses on building a **structured, readable diagram bound to live data with clear investigation paths**, rather than using Canvas as a decorative drawing tool.

> **Core idea:** Canvas here is a **Grafana visualization panel**, not a documentation drawing editor. It lets you position **visual elements** such as text, shapes, icons, metric values, and connectors (depending on version), and bind selected elements to **fields** returned by queries. **Topology must be intentionally authored or updated**: Canvas does not auto-discover every service/dependency and does not independently prove causality or system health.

## 1. Learning objectives

After this lesson, learners can:

1. Explain when to use **Canvas** instead of Time series, Stat, Node graph, or a static architecture diagram.
2. Distinguish **static elements** (service names, annotations, connector lines) from **dynamic elements** (values, threshold colors, query-derived states).
3. Prepare Prometheus queries for **scrape status**, **error ratio**, **request rate**, or **p95 latency** for nodes on the diagram.
4. Bind exact **queries/result fields/labels** to Canvas elements without grabbing the wrong series or mixing multiple instances.
5. Design a sample **Gateway → Checkout → Inventory / Payment** diagram with clear values and labels.
6. Add investigation paths from the diagram to **detail dashboards, Explore Loki, and Tempo** when UI and data links/correlations are properly configured.
7. Distinguish a red color on Canvas from a **Firing alert rule**, and distinguish **No data** from **Down**.
8. Save, reopen, and verify access permissions, performance, and maintainability/provisioning of a Canvas dashboard.

## 2. What problem does Canvas solve?

### 2.1. From numeric charts to architectural context

In an operations dashboard, you might observe:

- Checkout error ratio rising.
- Checkout p95 latency high.
- An inventory exporter failing to scrape.
- Payment logs showing timeout lines.

Each signal is valuable, yet a responder new to the incident may not immediately know that **checkout calls inventory before completing an order** or that **checkout communicates with payment for billing**. A structured diagram situates signals inside **dependency context**.

Hypothetical example architecture:

~~~mermaid
flowchart LR
    U["User"] --> G["API Gateway"]
    G --> C["Checkout Service"]
    C --> I["Inventory Service"]
    C --> P["Payment Service"]
    C --> D[("Orders Database")]
    I --> DI[("Inventory Database")]
~~~

This is an **author-confirmed topology**, not something a p95 number reveals on its own. Canvas can render those nodes, arrows, component names, and live numbers (e.g., **5xx 2.1%**, **p95 720 ms**) directly on top of that layout.

### 2.2. When does Canvas bring value?

- **On-call service map:** see critical components and current metrics at a glance.
- **Dependency diagram:** place APIs, queues, databases, and external dependencies in operational order.
- **NOC/SRE screen:** display straightforward, scannable status before drilling down.
- **Business flow overview:** show where requests travel and which metrics belong to each hop.
- **Investigation guide:** link each node directly to its detail dashboard or Explore view.

Canvas is **not automatically right** for every problem. If the goal is spotting per-minute spikes, Time series is better; if you need to discover constantly changing topology from node/edge datasets, evaluate **Node graph** or a dedicated inventory/topology tool.

### 2.3. Comparing options

| Question or need | Appropriate presentation | Reason |
|---|---|---|
| “Where in the dependency chain is checkout anomalous?” | **Canvas** | Arranges architecture and metrics in intuitive spatial order |
| “Did error ratio rise at 14:05 or 14:10?” | **Time series** | Needs a time axis and resolution |
| “Is current p95 above the watch threshold?” | **Stat/Gauge** or value placed on Canvas | Prominent number with threshold display |
| “Topology changes often with dynamic nodes/edges lists?” | **Node graph** when data and version support | Built around data-supplied relationships |
| “Need to inspect every span in a Tempo trace” | **Trace view/Explore** | Canvas diagrams do not replace span waterfalls |
| “Want to read all error logs over 15 minutes” | **Logs/Table/Explore Loki** | Log data has timestamps, messages, and labels |
| “Only need an architecture diagram for documentation” | Static image/SVG in docs | Avoids Grafana query, permission, and maintenance overhead |

**Key distinction:** Canvas typically uses **author-positioned elements**, not an automated topology layout engine inferred from all traces or network flows.

## 3. Three layers of a Canvas diagram

Break the design into three layers:

1. **Architecture layer:** components and relationships confirmed by docs/owning teams.
2. **Data layer:** queries with matching fields, labels, timing, and units per node.
3. **Interaction layer:** colors/thresholds, labels, tooltips, data links, and investigation paths.

~~~mermaid
flowchart TD
    A["Architecture diagram<br/>Gateway → Checkout → Inventory/Payment"] --> C["Grafana Canvas Panel"]
    B["Data source queries<br/>Prometheus/Loki/other sources"] --> F["Frames + fields<br/>values, labels, timestamps"]
    F --> C
    C --> V["Nodes, text, metric values,<br/>shapes, connectors"]
    V --> L["Data links / dashboard / Explore<br/>logs, traces when configured"]
    L --> X["Deep investigation and verification"]
~~~

**A connector line on a diagram** usually represents an architectural relationship (checkout calls payment). **A line on a Time series** represents data points over time. Those two lines have completely different semantics.

### 3.1. Static elements

Examples:

- Text: **API Gateway**, **Checkout**, **Payment**.
- Rounded rectangles: grouping frame “Applications”.
- Connectors/arrows: confirmed dependencies.
- Background images/icons: architectural symbols when permitted by policy.
- Legend note: “Green = source returning expected data; gray = unknown”.

Static elements **do not change state automatically** when a backend fails. If you only draw a green rectangle for payment, the diagram will stay green even if payment goes down.

### 3.2. Dynamic elements

Examples:

- Numeric value **HTTP 5xx 2.1%** from Prometheus.
- **Scrape = 1/0** state of an exporter group.
- **p95 = 0.72 s** from a histogram metric.
- **ERROR log lines/s** from a LogQL metric query.
- Threshold-based color or text mapping on an element **if supported by the element/version**.

Not every Canvas element supports identical field bindings, color settings, or interactions. **Depending on Grafana version**, element names, binding menus, and dynamic styles vary. Check inside the editor whether the chosen element actually supports **Data/Field/Color/Links** instead of assuming every shape is metric-driven.

### 3.3. Interaction layer

When the checkout node turns red, typical next steps are:

1. Open the detailed checkout dashboard.
2. Open Explore Loki filtered by **service=checkout**, **env=prod**, and matching time range.
3. Find logs containing **`trace_id`** or exemplars.
4. Open Tempo trace view to inspect spans or dependencies.

Data links must be intentionally configured; Canvas **does not auto-link metrics → logs → traces** unless data sources, labels, trace IDs, and permissions are already set up.

## 4. Preparing dynamic data: design before drawing

### 4.1. Node → metric mapping table

For our hypothetical diagram, identify meaningful metrics for responders:

| Canvas node | Metric to show | Example backend | Semantics | Next place to investigate |
|---|---|---|---|---|
| API Gateway | 5xx requests/s | Prometheus | HTTP errors at gateway in measurement window | Gateway dashboard/Explore |
| Checkout | Error ratio (%) | Prometheus | Share of checkout requests returning 5xx | Checkout dashboard, logs |
| Checkout | p95 latency (s) | Prometheus | Latency percentile in window | Detailed time series/Tempo |
| Inventory | Scrape status | Prometheus | Whether Prometheus can scrape the job's exporter | Targets/log collector |
| Payment | Scrape status | Prometheus | Payment exporter scrape health | Metrics/logs/traces |
| Orders DB | Connection pool usage | Prometheus or compatible source | Pool utilization, **not** overall DB health | DB dashboard |
| Checkout | ERROR log lines/s | Loki | Rate of log lines matching filter | Explore Loki |

**Always verify real metric/label names first.** Names in this table are lab suggestions; **never assume every Grafana instance already has** these exact metrics.

### 4.2. Do not over-interpret `up`

Prometheus generates the **`up`** metric per scraped target:

- **1:** scrape succeeded.
- **0:** scrape failed for the monitored target.
- **No data:** target/series may not exist, filter wrong, data lost, or retention expired.

**`up=1` does not prove business logic is healthy.** An exporter can stay up while the API continuously returns HTTP 500. Label it **“Scrape OK/Fail”** rather than **“Service Healthy/Down”** when relying solely on `up`.

### 4.3. Units are part of the design

| Metric | Example backend value | Proper display |
|---|---:|---|
| Error ratio | 0,021 | **2.1%** using Percent (0.0–1.0) |
| HTTP 5xx rate | 3,5 | **3.5 requests/s** |
| p95 latency | 0,72 | **720 ms** or **0.72 s** per unit |
| Queue depth | 125 | **125 items** |
| Scrape status | 1 | **Scrape OK**, not 100% availability |

Do not set a threshold of **5** on a raw error ratio of **0.021** when you mean **5%**; the raw threshold on a 0–1 scale is **0.05**. Keep both queries and field options consistent.

## 5. Prometheus query examples for Canvas

The queries below **assume the metrics and labels exist**. In the lab, adapt them to your actual data source and instrumentation, then test in **Explore** before adding them to the panel.

### 5.1. Query A — Gateway: HTTP 5xx/second

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="api-gateway",
      status=~"5.."
    }[5m]
  )
)
~~~

The result is typically **one numeric series** in **requests/s**, when data exists. Compute **`rate` per counter before `sum`** to handle counter resets per instance. When the query returns **No data**, do not default to showing “0 errors” without confirming the metric still exists.

### 5.2. Query B — Checkout: error ratio

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

The result is a **0–1 ratio** when both sides have valid data and a positive denominator. Also monitor request volume in case traffic is low. A zero denominator or missing series must be treated as **insufficient info**, never assumed to mean “checkout healthy.”

Suggested field display: **5xx ratio**, unit **Percent (0.0–1.0)**. Illustrative display thresholds: **yellow from 1%**, **red from 5%**.

### 5.3. Query C — Checkout: p95 latency

Classic Prometheus histogram example:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(
      http_request_duration_seconds_bucket{
        env="prod",
        service="checkout"
      }[5m]
    )
  )
)
~~~

Returns **estimated p95 latency from classic histogram buckets**, in **seconds**. Native histograms use different syntax; never blindly apply classic `_bucket{le=...}` formulas to every metric. p95 is a percentile statistic, **not the latency of an individual request**.

Suggested field display: **p95 latency**, unit **seconds** (or configured to auto-format ms), illustrative thresholds **0.3 s** and **0.8 s**.

### 5.4. Query D — Inventory: scrape status

~~~promql
min(
  up{job="inventory"}
)
~~~

With multiple targets in a job, **`min`** yields **0** if at least one active target reports `up=0`, and **1** if all visible targets report `up=1`. **`min` does not detect targets that vanished from service discovery**—missing series leave `min` at 1.

Label this on Canvas as **Inventory scrape**, not an inventory functional check. If the job doesn't exist in Prometheus, the result is No data; verify the actual job name.

### 5.5. Query E — Payment: scrape status

~~~promql
min(
  up{job="payment"}
)
~~~

Same as D, interpreted as **metric collection health**. To measure payment business status, use dedicated application metrics or conditions combining error rate, availability, latency, and impact.

### 5.6. Query F — Checkout: request rate

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout"
    }[5m]
  )
)
~~~

Request rate puts the error ratio in context. A 100% error ratio on 1 request over several minutes differs vastly from 10% across tens of thousands of requests; Canvas should offer links to detailed dashboards rather than relying on color alone.

### 5.7. Table mapping queries to elements

| Query | Intended element | Displayed field | Format |
|---|---|---|---|
| A | Value on Gateway | HTTP 5xx/s | requests/s |
| B | Value under Checkout | 5xx ratio | Percent 0–1 |
| C | Value under Checkout | p95 | seconds |
| D | Value under Inventory | Scrape | 1 → OK, 0 → Fail |
| E | Value under Payment | Scrape | 1 → OK, 0 → Fail |
| F | Value under Checkout | Traffic | requests/s |

Letters **A/B/C/D/E/F** are **query `refId`s in this example panel**, not a guarantee that Canvas automatically lays out queries in sequence. When binding each element, verify the **exact field selected**.

## 6. Designing the diagram structure on Canvas

### 6.1. Left-to-right layout

A minimal layout:

~~~text
+----------------------+
|    User / Client     |
+-----------+----------+
            |
            v
+----------------------+
| API Gateway          |
| HTTP 5xx:  1.3/s     |  <-- Query A
+-----------+----------+
            |
            v
+----------------------+
| Checkout             |
| 5xx ratio:    2.1%   |  <-- Query B
| p95 latency: 720 ms  |  <-- Query C
| Traffic:     85/s    |  <-- Query F
+-----------+----------+
        /        \
       v          v
+--------------+ +--------------+
| Inventory    | | Payment      |
| Scrape: OK   | | Scrape: Fail |  <-- Query D, E
+--------------+ +--------------+
~~~

All numbers in the box above are **hypothetical examples**, not live system metrics. When building Canvas, split each node into two clear layers:

- **Node names and arrows** match the team-confirmed topology.
- **Values and statuses** come from query data frames.

### 6.2. Layout principles

1. **Clear reading flow:** left → right or top → bottom, sticking to one direction.
2. **Separate logic and infrastructure:** group services, queues, and databases with frames and labels.
3. **Avoid crowding metrics into one node:** show 1–3 key metrics; put the rest behind links.
4. **Connectors must not cross text or values:** avoid making viewers misread dependencies.
5. **Colors require a legend:** follow a convention rather than unexplained red/green shapes.
6. **Support color-independent reading:** pair colors with text like **Scrape Fail**, **No data**, **p95 0.9 s** for viewers with color-vision deficiency.
7. **Test small and large screens:** a desktop layout may break on a wall-mounted NOC display.
8. **No secrets:** never draw tokens, passwords, credentialed connection strings, or sensitive internal hostnames on widely shared dashboards.

### 6.3. Separating real dependencies from graphics

An arrow **Checkout → Payment** may mean “checkout calls payment” by architectural design. It does not prove:

- Current requests are actually traversing that path.
- Checkout has no fallback around payment.
- Payment caused the error when checkout turns red.
- Every trace follows the exact same call path.

For dynamic dependencies, use real edge telemetry or trace analysis; Canvas does not infer topology from an error ratio. When dependencies change across environments or releases, update the diagram or use an automated topology tool.

## 7. Steps to create a Canvas panel in Grafana

Button names, menus, and supported elements vary across versions. Follow **functionality** rather than assuming every screen matches one screenshot.

### Step 1 — Check data sources first

1. Open **Explore → Prometheus**.
2. Test **`up`** or a known active metric.
3. Inspect **`job`, `service`, `env`** labels, metric names, and units.
4. Run adapted queries A–F one by one for your lab.
5. Confirm queries intended for single node values return **a scalar/single value or easily selectable numeric series**.
6. Note any query returning **No data** to avoid painting green shapes over empty data.

If the backend is Loki or Tempo, separately check whether the query returns a format Canvas elements can render. Raw logs and trace spans **do not automatically turn into a numeric metric value**.

### Step 2 — Create a panel with the Canvas visualization

1. Go to **Dashboards**, open an editable lab dashboard or create a new one.
2. Click **Add visualization / Add panel**.
3. From the visualization list, pick **Canvas** if enabled/supported in your Grafana version.
4. Title the panel, e.g., **Checkout service map — live signals**.
5. Select **Prometheus** as the data source; if multiple backends are needed, select **Mixed** if supported.

If Canvas is unavailable, check Grafana version, feature flags, and dashboard permissions; never install unapproved plugins or alter production infrastructure without authorization.

### Step 3 — Add queries A–F

1. In the query editor, add each PromQL query.
2. Give clear names/`refId`s: **A Gateway 5xx**, **B Checkout error ratio**, **C Checkout p95**, **D Inventory scrape**, **E Payment scrape**, **F Checkout traffic** in descriptions/legends where UI allows.
3. Pick how to extract a **representative value** per metric:
   - An **instant vector/scalar** query at evaluation time, when supported and appropriate.
   - Or a range query returning time series with Canvas/transformations intentionally picking **Last/Last not null**.
4. Verify outputs via **Inspect → Data** or query preview to see which fields hold numbers.
5. If a query returns multiple series by instance/region, aggregate or label cleanly before binding; never rely on default ordering.

**Note on Last not null:** if telemetry drops out now, “last non-null value” can keep showing stale numbers as if current. For health signals, pair it with **freshness/sample presence** or bounded windows instead of relying solely on Last not null.

### Step 4 — Draw groups and service names

1. In the Canvas editor, use the add-element control.
2. Add shapes/rectangles as frames for **Gateway**, **Checkout**, **Inventory**, and **Payment** per version features.
3. Add text/labels for service names.
4. Arrange nodes in request-flow order.
5. Add connectors/lines/arrows if supported by Canvas; otherwise use shapes/lines or an appropriate architectural background.
6. Add a legend note: **Metrics from Prometheus; investigation links to Loki/Tempo**.

Static elements should keep clear labels even when queries return no data. Never let component titles disappear when metrics drop out.

### Step 5 — Add metric-value elements

1. Choose an element type displaying **metric value/number** or any element capable of field binding in your Canvas version.
2. In the element's data settings, locate **Data**, **Field**, or **Value field**.
3. Bind Query A's field to Gateway.
4. Set unit to **requests/s** and label to **HTTP 5xx/s**.
5. Repeat for queries B–F at each corresponding node.
6. Switch the time range from **Last 15 minutes** to **Last 1 hour** and confirm values update sensibly.
7. Test when a query returns No data: the element must display a missing state, not a misleading fallback number.

**What to test:** Canvas supports multiple elements, yet field selection, value mappings, and thresholds may behave differently from other visualizations. Rely on the options **actually exposed on the element** and Inspect output rather than assuming every element reads every series automatically.

### Step 6 — Apply colors, thresholds, and value mappings

For **error ratio**:

- Backend input: **0.021**.
- Unit: **Percent (0.0–1.0)** → displays around `2.1%`.
- Illustrative thresholds: green under `0.01`; yellow from `0.01`; red from `0.05`.

For **scrape status**:

- **1 → Scrape OK**.
- **0 → Scrape Fail**.
- **No data → Unknown / Missing metrics**.

If the Canvas element supports **threshold-driven color**, apply it on that element/field and verify live. If your version only supports dynamic colors on metric-value elements rather than background shapes, place dynamic status values/labels inside static shapes. **Never color an entire static shape green and call it real-time health**.

**Thresholds in Canvas are purely visual.** They do not create alert rules, Firing states, or notifications. Automated alerting must be configured separately via Grafana Alerting or Prometheus Alertmanager.

### Step 7 — Add data links for investigation

Where supported on element clicks/interactions, configure links:

- **Detailed checkout dashboard**: navigate to error ratio, p95, and request volume charts.
- **Explore Loki**: filter logs by **env=prod**, **service=checkout**, and the investigation time range.
- **Tempo trace view**: open traces from a real **`trace_id`** in logs/exemplars or configured correlations.

**Never fabricate fake `trace_id` URLs.** Some links require data link fields, template variables, time ranges, or datasource-specific configuration. If an element doesn't support direct links, use a linkable element or place **panel/dashboard links** appropriately.

### Step 8 — Save and reopen

1. Click **Apply** to commit the panel to the dashboard.
2. Click **Save dashboard** into an authorized folder.
3. Add a dashboard description explaining color meanings and data sources.
4. Leave the dashboard and reopen it from the list or URL.
5. Verify positions, labels, data bindings, thresholds, links, and queries remain intact.
6. Test viewing permissions with an appropriate user role if allowed; do not assume viewers have access to every data source or Explore.

**Apply** and **Save** are distinct steps. Clicking Apply without saving the dashboard may lose changes on reload.

## 8. Field identification and data binding: common causes of wrong node values

### 8.1. Multiple queries in one panel do not automatically give each node the right value

Suppose Query D is:

~~~promql
up{job="inventory"}
~~~

If the inventory job has three instances, it can return **three series**, e.g., `up=1`, `up=1`, `up=0`. An element bound to “the first field” might show **1**, leading responders to think Inventory is OK even though one instance failed to scrape.

Decide the exact semantics:

- Want **every active instance scraped successfully**: use **`min(up{job="inventory"})`** (still misses vanished targets).
- Want **count of failing instances with series**: use **`sum(up{job="inventory"} == bool 0)`**, scoped to existing series.
- Want **total successfully scraped targets**: use **`sum(up{job="inventory"})`**.
- Want **per-instance status**: create multiple elements or switch to a detailed table/panel instead of forcing one summary number to represent everything.

Design the right query before binding, then inspect the schema and pick the field explicitly.

### 8.2. Do not use field order as a stable identifier

A multi-label query can return series in a different order when new targets appear or queries change. If a Canvas element binds to “the 2nd series” rather than selecting by stable field/label name, the diagram can silently swap values.

**Recommendations:**

1. Keep one clearly named query/`refId` or field per important metric.
2. Use stable labels like **`service`, `env`, `region`**; avoid request IDs.
3. Aggregate intentionally in PromQL/LogQL to reduce ambiguity.
4. When backend schemas change, open Inspect and verify every binding.
5. Give distinct labels/legends to metrics with different units.

### 8.3. Transformations can alter fields reaching Canvas

Using **Join by field**, **Reduce**, **Labels to fields**, **Organize fields**, or **Filter fields by name** can change field counts and names in the resulting data frames.

For example:

- Query B returns a series named `Value` with error ratio.
- Query C also returns `Value` with p95.
- After merge/organize, both fields collide or get hidden.
- The checkout element accidentally binds **p95** into the **error ratio** slot.

Fix: preserve unique field names, check data **before/after transformations**, and perform calculations/grouping at the backend when sensible. Avoid complex transformations merely because Canvas is a diagram.

### 8.4. No data, stale data, and last values

In a status diagram, missing data impacts displays in three ways:

| Situation | If presented carelessly | Safer presentation |
|---|---|---|
| Query returns exact **`0`** | Misread as “no data” | Label metric/unit and value mapping clearly |
| Query returns **No data** | Defaults to green | **Unknown / No metrics** |
| Only old samples exist; reducer uses Last not null | Stays OK indefinitely | Add freshness metric / check observation timestamp |
| Query errors/times out | Stale values trusted as real-time | Show error/unknown and monitor data source |
| An instance vanishes from target discovery | Aggregation still returns 1 | Compare against expected target inventory or separate absence signal |

Canvas merely **consumes query results**; it cannot synthesize data completeness when the backend has no samples. Safety begins with the metric and aggregation.

## 9. Binding multiple backends: Prometheus, Loki, Tempo

### 9.1. When to use Mixed

If one Canvas panel needs:

- **Prometheus** for request rate, p95, and error ratio.
- **Loki** for ERROR log line rate (numeric series).
- Another source for queue depth or DB state.

You can select **Mixed data source** so each query hits its own backend, provided the environment and visualization support those fields. Mixed is not a federated database and does not automatically join across sources.

Example LogQL metric query:

~~~logql
sum(
  rate(
    {service="checkout", env="prod"}
      | json
      | level="error"
    [5m]
  )
)
~~~

The returned value is **ERROR log lines/second**, not HTTP 5xx requests/second. If logs are not JSON or use uppercase **`ERROR`**, adjust the query accordingly. Never equate one log line with one failed request.

### 9.2. Traces from Tempo: prefer investigation links

Trace view displays spans, durations, and parent–child relationships. **Do not force a raw trace into a numeric Canvas value** just because traces have timestamps.

A cleaner integration flow:

1. Canvas indicates checkout p95/error ratio is anomalous.
2. Click checkout to open its detail dashboard or Explore Loki.
3. Filter logs in the same time range and locate **`trace_id`**.
4. Open Tempo trace view via configured data link/correlation/derived field.
5. Inspect which spans are slow/failing and whether dependencies are actually involved.

If your backend and version support **TraceQL metrics** or trace-derived metrics, you can use appropriate numeric aggregates, provided you understand **sampling, query semantics, and schemas** before displaying them.

### 9.3. False alarms when sources update at different speeds

Prometheus scrapes periodically; Loki depends on log ingestion; traces are often sampled. Consequently:

- Checkout 5xx rate may rise before ERROR logs appear.
- Loki ERROR rate may return No data when no matching lines exist in the stream.
- Tempo may have no trace for a failing request.
- Each source has different retention, latency, and time ranges.

Canvas should include a legend clarifying **what each metric measures**, avoiding a generic green “Healthy” badge when one source only checks scrape reachability while another tracks application errors.

## 10. Visual thresholds are not alert rules

Suppose Checkout error ratio turns red at **5%**. This is a **visual cue** helping dashboard viewers spot issues quickly.

A real alert rule requires:

- Semantically valid query and condition.
- **Evaluation** schedule.
- **Pending period** or sustained condition.
- **No Data/Error** handling policy.
- Labels, routing, **notification policy/contact point**, permissions, and operational state.

A Canvas diagram **does not automatically send alerts** when a rectangle or metric-value element turns red. Conversely, an alert can be Firing while Canvas stays green due to differing queries, dashboard variables, time ranges, thresholds, or reducers.

**Recommendation:** if a topology map is used for on-call triage, attach links to alert details/dashboards and document the status source. Never treat Canvas colors as the sole source of truth for incident status.

## 11. Value of connections and backgrounds in Canvas

### 11.1. When to use connectors

Lines connecting Gateway → Checkout → Inventory/Payment should denote architecturally confirmed dependencies. If a connection element supports dynamic style/color/labels from a data field, enable it only when the data source **actually measures the edge's state**; a high p95 on the payment node does not prove the **Gateway → Payment link is broken**.

### 11.2. When to use a background image

A background diagram image can help when the team already maintains a standard architecture graphic. Verify first:

- Is the image approved for inclusion and sharing on the dashboard?
- Are URLs/assets reachable by all authorized viewers?
- Does resizing shift metric overlays off their nodes?
- Could the image be updated while Canvas elements keep stale coordinates?
- Does the background diagram reveal sensitive internal info?

For simple topologies, **shapes/text/connectors native to Canvas** are usually easier to maintain than pinning metric overlays onto a complex screenshot.

### 11.3. Avoid decoration overwhelming the signal

A map using 10 colors, 20 icons, and constant animations can cause on-call engineers to miss anomalies. Prefer:

- At most one consistent color convention for status.
- Clear component names and metric units.
- Domain-based spatial grouping.
- Drilldown links rather than stuffing full logs/traces onto Canvas.
- Adequate whitespace between nodes for rapid scanning.

## 12. Checking time range, refresh, and data freshness

Because Canvas displays **dynamic values**, viewers easily assume they are **real-time**. Yet panel numbers depend on:

1. **Dashboard time range** (Last 15 minutes, Last 1 hour, fixed interval).
2. **Refresh interval** (how often queries re-execute).
3. **Query step/Max data points**.
4. **Range window** such as **`rate(...[5m])`**.
5. **Ingestion lag/retention** per backend.
6. **Reduce Last/Last not null** behavior and No data handling.

For example, if the panel is set to **Last 24 hours** with Reduce **Max** on p95, Canvas displaying **1.2 s** could mean the **highest p95 observed over 24 hours**, not “current p95.” Label it explicitly as **Max p95 (24h)** if that aggregation is intentional.

### 12.1. Choosing live signals responsibly

For an on-call diagram, you typically need:

- Request rate or error ratio over a **short window with enough samples**.
- p95 over a defined window.
- Metrics/health states with verified freshness.
- Refresh interval balanced against query cost.
- A **Data as of** note or timestamp when supported by the version/output.

If recent data stops arriving, do not leave stale numbers colored green without flagging **stale**.

### 12.2. Watch out when zooming across multiple days

When zooming out over days, Grafana may increase the query step. A Prometheus query using **`$__rate_interval`** can automatically widen its rate window based on resolution. Consequently, the same Canvas element can display different numbers purely because the dashboard time range changed.

If thresholds mean “errors in the last 5 minutes,” use a query/window aligned with that definition, or explain clearly how the window scales with the time range. A red node on an architecture map cannot by itself explain complex aggregation mechanics.

## 13. Permissions and provisioning

### 13.1. Author and viewer permissions

A Canvas dashboard involves two permission layers:

- **Dashboard/folder edit permissions** to arrange elements, links, and queries.
- **Data source query permissions** to read Prometheus, Loki, Tempo, and related sources.

A user may view the dashboard yet lack permission to query a specific data source or Explore; some nodes or links will fail for them. Test with real user roles matching organizational RBAC.

**Never treat Canvas variables/filters as a security boundary.** If a data source permits broad queries, hiding a field in the UI does not stop authorized query users from viewing that data directly.

### 13.2. Provisioning and version-controlled operations

Grafana dashboards can be exported/stored as dashboard JSON or managed via provisioning/API/GitOps per organizational architecture.

When managing Canvas as code:

1. Store dashboards through approved change-control workflows.
2. Verify **panel type**, Canvas element structure, and supported options in the target Grafana version.
3. Do not hardcode assumed data source UIDs across dev/staging/prod if environments use distinct UIDs; configure via appropriate provisioning mechanisms.
4. Check links, folder IDs/UIDs, dashboard variables, and permissions after deployment.
5. Review topology updates so architectural changes never leave diagrams showing outdated call paths.
6. Confirm metric names/labels still exist after instrumentation changes.

**A Canvas that looks great in development is not guaranteed to work in production** if data sources, permissions, plugin features, or metric schemas differ.

## 14. Performance and maintainability

A complex Canvas panel can hold dozens of elements and many queries. Something that feels snappy in a small dashboard can become heavy when duplicated.

### 14.1. Performance principles

- **Query only metrics actually shown** on the diagram.
- Use PromQL/LogQL to **filter service/env and aggregate before returning** whenever supported by the backend.
- Avoid pulling hundreds of per-instance series when Canvas only needs one well-defined metric.
- Keep time ranges/refresh intervals reasonable for on-call displays.
- Avoid broad Loki queries scanning all logs just to render a single ERROR/s number.
- Use Query Inspector to spot slow queries, oversized data frames, and errors.
- For large topologies, split by domain/team and link dashboards together.
- Avoid duplicating complex conditions across dozens of elements when backend queries/recording rules can standardize them.

### 14.2. Maintainability table

| Issue | Symptom | Remediation |
|---|---|---|
| Outdated topology | Dependency changed while connectors stay old | Assign owner for periodic architecture review |
| Wrong series binding | Payment displays checkout numbers | Use stable query/field names, Inspect Data |
| Duplicate element names | Two nodes both show “Value” | Use explicit service/metric labels |
| Green despite stale data | Last not null holds old sample | Add freshness/No data state |
| Too many colors | Hard to spot critical nodes | Simplify color scheme, add text statuses |
| Slow Canvas | Too many queries/series and aggressive refresh | Optimize backend queries, split panels |
| Node click opens wrong page | Link drops variables/UID | Test links in target environment |
| Provisioning breaks layout | Schema/options differ by version | Run compatibility checks before rollout |

## 15. Hands-on scenario: Checkout errors after deploy

Suppose a deployment occurs at **14:05**, and at **14:08** Canvas displays these hypothetical numbers:

| Component | Canvas field | Value | What can be stated |
|---|---|---:|---|
| Gateway | HTTP 5xx/s | 4,2 | Gateway is returning 5xx at this estimated rate |
| Checkout | Error ratio | 7,0% | Checkout error ratio exceeds the illustrative threshold |
| Checkout | p95 latency | 1,1 s | Tail requests are slow per histogram metric |
| Inventory | Scrape | 1 | Exporter scrape succeeds; insufficient to prove business OK |
| Payment | Scrape | 0 | Exporter scrape failed; separate exporter/target failure from payment logic failure |
| Checkout | Traffic | 120 requests/s | Significant traffic volume present |

### 15.1. Evidence-based investigation order

1. **Verify numbers:** open Query Inspector or the detail dashboard; confirm exact labels **`env=prod`**, **`service=checkout`**, and time range/window **`[5m]`**.
2. **Don't jump to conclusions from the diagram:** Payment showing `scrape=0` does not prove payment caused checkout's 5xx errors; you need request-level evidence.
3. **Check Time series:** did error ratio/traffic/p95 rise before or after 14:05?
4. **Open Explore Loki:** filter checkout and payment across 14:00–14:15; look for timeouts, retries, dependency errors, and `trace_id`.
5. **Open Tempo:** using a real `trace_id` or exemplar, inspect spans calling payment and the database.
6. **Check deployment:** review running build versions, config changes, failing routes, and rollback/mitigation behavior.
7. **Verify recovery:** monitor signals under consistent definitions after mitigation; check exporter scrape health separately.
8. **Note limitations:** if logs/traces suffer sampling, retention limits, or ingest lag, state clearly where evidence is insufficient.

### 15.2. Do not infer causality from node color

A red node indicates **a visual threshold condition** was met. It does not prove:

- The node is the root cause of the incident.
- Every downstream dependency is broken.
- Any specific request traversed that node.
- The condition lasted long enough for an alert to fire.
- On-call responders received a notification.

**Visuals help prioritize investigation; evidence from metrics/logs/traces and actual architecture establishes the cause.**

## 16. Step-by-step lab exercises

### Exercise A — Minimal Canvas with three nodes

**Goal:** Build a Canvas panel with three frames—**Gateway**, **Checkout**, **Payment**—and at least three dynamic metric values.

1. In Explore, confirm a Prometheus data source and **`up`** (or an existing lab metric).
2. Create a practice dashboard and select Canvas.
3. Add three queries for the three nodes, e.g., **`min(up{job="..."})`** using actual job names.
4. Add three frames, node names, and static connectors.
5. Add one metric-value element per node and bind it to its matching query/field.
6. Apply value mappings for **1/0** if supported by the element.
7. Add the description **“Scrape status, not business health”**.
8. Save the dashboard, reopen it, and verify all three element bindings.

**Passing criteria:** in Inspect, every number on Canvas traces back to a specific query/field; no static numbers masquerading as live data.

### Exercise B — Add checkout error ratio and p95

**Goal:** Display two additional metrics with different units under Checkout.

1. Run error ratio (0–1) and p95 latency (seconds) queries in Explore.
2. Add the queries to the panel and inspect result shapes.
3. Add two metric-value elements under the Checkout node.
4. Set one element to **Percent (0.0–1.0)** and the other to **seconds/milliseconds**.
5. Apply illustrative colors/thresholds if supported.
6. Simulate testing by choosing time ranges with different data; **never induce production errors**.
7. Document which queries return No data and render Unknown.

**Passing criteria:** viewers cannot confuse `0.07` with `0.07%` or `0.72 s` with `0.72 ms`; metric names and windows are clearly displayed.

### Exercise C — Move from Canvas to investigation

**Goal:** Configure at least one valid investigation path.

1. From the Checkout node, add a link to a detail dashboard if available.
2. Verify the link carries **`service`**, **`env`**, time range, or existing variables cleanly.
3. If Loki access is authorized, test linking or opening Explore filtered by service.
4. If logs provide `trace_id` and Tempo is available, test opening an actual trace.
5. Without a real `trace_id`, **never construct fake trace URLs**; simply document the missing prerequisite.
6. Test the link with a standard viewer account to verify permissions.

**Passing criteria:** responders can navigate from an anomalous node to supporting evidence without guessing service names or environments.

### Exercise D — Resilience to missing data

**Goal:** Test how Canvas reflects invalid or missing data.

1. Pick a query/field where the lab allows simulating **No data** by shifting the time range to an empty period without altering source metrics.
2. Observe the node: does it still show old numbers, or Unknown/No data?
3. Inspect reducers such as **Last not null** if enabled.
4. Restore the time range and confirm data returns.
5. Write a missing-state handling rule clear enough for any on-call responder.

**Passing criteria:** learners never label No data as **Healthy**, nor arbitrarily turn missing data into 0.

## 17. Common errors and troubleshooting

| Symptom | Possible cause | Check/fix |
|---|---|---|
| Canvas missing from visualization list | Different version or disabled/unsupported feature | Check Grafana version, permissions, and Canvas availability |
| Added Canvas with no dynamic values | Missing query or unbound field | Check query preview, metric-value element, and field selection |
| All nodes display the same number | All bound to the default first field | Bind each element to its explicit query/field, Inspect schema |
| Payment green while one instance fails scrape | Bound to one series instead of proper aggregation | Check grouping/labels; use `min(up)` as intended |
| Service shows Healthy from `up=1` while returning HTTP 500 | `up` only checks exporter scrape | Rename to **Scrape OK**, add error/latency/SLI |
| Checkout number breaks after adding a new query | Field order/duplicate name collision | Use stable names/`refId`s, re-check bindings after edits |
| Error ratio `0.07` shows as `0.07%` | Wrong Percent unit | Use `Percent (0.0–1.0)` or adjust query intentionally |
| p95 `0.8 s` read as `0.8 ms` | Wrong unit | Pick `seconds` or multiply by 1000 and use `ms` |
| Node stays green on No data | Static shape color or reducer holding stale value | Add Unknown/freshness indicator, separate static/dynamic |
| Slow query | High series cardinality, broad regex, huge range | Narrow filters, aggregate in backend, check Inspector |
| Loki link fails to filter service | Broken variable/URL mapping | Check link templates and real label names |
| Cannot open Tempo trace | Missing trace ID, permissions, sampling/retention | Check derived field/correlation and data source |
| Connector shows wrong dependency | Hand-drawn topology out of date | Review with system owner, update or adopt dynamic topology |
| Mixed shows only Prometheus | Loki query isn't numeric or misbound | Test each query in Explore and check field mapping |
| Shape doesn't recolor by metric | Element/version lacks dynamic style support | Recolor a supported metric-value element; use text status; don't fake features |
| Dashboard loses edits on reopen | Clicked Apply without Save | Save dashboard, verify folder/URL and permissions |
| Viewer sees No data while author sees full data | Different data source/tenant permissions | Check source RBAC and folder permissions |
| Canvas layout breaks across screens | Shapes/overlays tied to fixed size | Test multiple resolutions, simplify detail, align layout |
| Metric labels changed; node stopped updating | Query/filter no longer matches | Inspect and update labels; test post-deploy |
| Red panel sent no notification | Display threshold is not an alert rule | Check rule evaluation, state, and notification policy |

## 18. Self-check questions

**Question 1.** Can Canvas automatically infer all `checkout → inventory → payment` relationships from an error ratio metric alone?

**Question 2.** An Inventory node displays **`up=1`**. Can we conclude inventory is serving business traffic normally?

**Question 3.** Why must you specify an explicit field or query for each metric-value element instead of picking “the first series”?

**Question 4.** A Canvas node turns red based on an error ratio threshold. Does Grafana automatically notify on-call?

**Question 5.** Raw error ratio in Prometheus is **0.07**. To display **7%**, which unit/scale should you use?

**Question 6.** An element using **Last not null** keeps displaying “Scrape OK” after the data source stops returning samples. What is the risk?

**Question 7.** Why shouldn't you use a single arbitrary Tempo trace as proof that all requests follow the exact same dependencies?

**Question 8.** When many nodes and edges change frequently, why might you evaluate Node graph or dynamic topology solutions instead of a manually laid out Canvas?

**Question 9.** To jump from the Checkout node to service logs at the exact incident time, what conditions must you verify?

**Question 10.** A Canvas dashboard is provisioned to production, where data source UIDs differ from the test environment. What can happen?

### Suggested answers

1. **No.** Topology/edges must come from confirmed architecture or an appropriate relational data source; an error ratio metric does not encode dependencies.
2. **No.** `up=1` only means Prometheus successfully scraped the target; application functionality requires separate metrics and evidence.
3. Because a query can return multiple series whose order or labels can change; misbinding displays another component's metric.
4. **No.** Visual thresholds and alert rules/notifications are two separate layers.
5. Use **Percent (0.0–1.0)** with raw value `0.07`; or intentionally multiply by 100 and use `Percent (0–100)`.
6. Stale data is presented as real-time, potentially masking a telemetry collection outage.
7. Traces may be sampled or vary by route/feature; one trace does not represent every request.
8. Canvas layouts are manually positioned and become hard to maintain for dynamic topologies; a visualization built for node/edge models fits better.
9. Loki permissions, exact `service`/`env` labels, time range, and properly configured data links/variables/Explore targets.
10. Queries may return No data or errors from invalid source references; map UIDs cleanly and test provisioning in the target environment.

## 19. Pre-handoff checklist

- [ ] I defined **which operational question Canvas answers**, rather than creating mere illustration.
- [ ] Diagram topology is confirmed by an owner, and arrows/connections have clear meanings.
- [ ] I distinguish **static** from **dynamic** elements.
- [ ] Every dynamic value has a verified **query/data source/field** checked in Inspect.
- [ ] Metric labels, time range, query window, and units fit each node.
- [ ] I never treat **`up=1`** as complete proof of service health.
- [ ] I distinguish **`0`**, **No data**, stale data, and query errors.
- [ ] I never let stale green values mask a data source outage.
- [ ] Colors, value mappings, and labels stay consistent with a readable legend.
- [ ] I never confuse **color thresholds** with **alert rules/notifications**.
- [ ] Data links to dashboards/Explore Loki/Tempo are tested for permissions and labels.
- [ ] No credentials, fake trace IDs, or sensitive data appear in links/labels.
- [ ] Layout is tested across target screen sizes and in No data states.
- [ ] I avoid pulling excessive series into Canvas just to show a few numbers.
- [ ] Ownership is clear for updating the diagram when architecture evolves.
- [ ] I clicked Apply, Saved the dashboard, reopened it, and re-verified all queries, bindings, and links.
- [ ] If provisioned, I verified version compatibility and data source mappings.

## 20. Takeaways

**Grafana Canvas** excels at presenting an **author-arranged system diagram** enriched with **live backend values**. Static elements explain **components and dependencies**; field bindings, thresholds, and value mappings highlight **observed signals**; and data links guide responders to Time series, logs, and traces for investigation.

A red node **does not prove incident root cause**, a green node from **`up=1`** **does not prove full application health**, and a **Last not null** value may be stale during a collection outage. A diagram becomes genuinely useful when **metric sources are accurate, names/units are explicit, missing data is transparent, topology is verified, access permissions are enforced, and investigation links work**. That is how to use Canvas for incident analysis across Prometheus, Loki, and Tempo rather than drawing a static pretty picture.
