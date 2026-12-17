# Naming Queries, Series, and Labels for Clear Result Identification

## Learning objectives

After this lesson, learners will be able to:

- Distinguish **panel title**, **query reference ID** (query Ref ID), **metric name**, **labels**, **series name in the legend**, and **Display name** of a data field in Grafana.
- Name elements so viewers know **what is measured, where, by which calculation, and in what unit**, especially when a panel holds multiple series.
- Use labels preserved after PromQL aggregation to craft clear legends, avoiding duplicate series names and avoiding loss of distinguishing context.
- Read and name results cleanly for Loki logs, Tempo traces, as well as Grafana transformations and expressions.
- Validate naming across realistic scenarios: changing filter variables, multiple environments, missing labels, empty data, and ranking tables for incident investigation.

## 1. Why are display names part of reliability?

Grafana visualizes metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible backends. A panel can run an accurate query and return valid numbers, yet operators still misread it if they cannot tell **which curve belongs to which service**, or whether a number represents **error count, error rate, or error ratio**.

Suppose one panel contains three curves with confusing legends:

| Confusing legend | What is unclear |
|---|---|
| Series 1 | Signal, service, unit, and scope are all unknown |
| checkout | Is this throughput, error rate, or latency? |
| A | Only a query identifier, does not describe the result's meaning |

If the panel supports production incident analysis, a legend such as **checkout · POST /payments · 5xx/s** is far more useful because it identifies the service, route, and measurement. However, display only details actually present in the query or confirmed by filters; never add text implying data is filtered to an environment when it is not.

**Core rule:** Clear names must stay consistent with **the query and unit**, not merely beautify the legend. For others to read a chart accurately, show them what signal it is, what scope it covers, which aggregation applies, and along which dimension curves differ.

## 2. Naming layers inside a Grafana panel

Names appear in multiple places but are not synonymous:

| Element | Example | Role |
|---|---|---|
| **Panel title** | Checkout – HTTP 5xx by route (req/s) | States the question or purpose of the entire panel |
| **Data source** | Metrics – Production, UID `metrics-prod` | Identifies the Grafana connection used to query the backend |
| **Query Ref ID** | `A`, `B`, `C` | Identifies each query or expression **within the panel** for referencing results |
| **Metric name** | `http_requests_total` | Measurement name exposed by instrumentation/backend |
| **Metric labels** | `service="checkout"`, `route="/payments"` | Attributes distinguishing series and used for filtering/grouping |
| **Series/legend name** | checkout · /payments · 5xx/s | Identifies a specific plotted curve or dataset |
| **Display name** | Checkout /payments – 5xx/s | Field name displayed in the visualization, configurable via field options/overrides |
| **Table column name** | Route, Requests/s, HTTP 5xx/s | Explains the meaning of each column's values |

**Query Ref ID** and **data source UID** are completely different: `A` identifies a query inside a panel, whereas `metrics-prod` identifies Grafana's connection to a backend. Legend series names are also not query Ref IDs, because **a single query A can emit dozens of series** from distinct label combinations.

A mental model for reading a panel:

~~~mermaid
flowchart TD
    P["Panel: Checkout – 5xx/s by route"] --> DS["Data source UID: metrics-prod"]
    P --> A["Query Ref ID: A"]
    A --> Q["PromQL: group by service, route"]
    Q --> S1["Series: checkout /payments"]
    Q --> S2["Series: checkout /orders"]
    S1 --> L1["Legend: checkout · /payments · 5xx/s"]
    S2 --> L2["Legend: checkout · /orders · 5xx/s"]
~~~

Data sources and queries are configured in the panel editor; the chart then uses labels or display options to name each series. Changing text in the legend alone **does not alter backend data**.

### 2.1. Panel titles framed around operational questions

A good title answers: *What metric is this, for which service, and in what unit?*

| Generic name | Suggested name | Reason |
|---|---|---|
| Requests | Checkout – Requests/s | States target and rate |
| Errors | Checkout – HTTP 5xx (%) | Separates percentage ratio from raw error count |
| Latency | Checkout – p95 latency (ms) | States percentile and unit |
| Top 5 | Top 5 routes by HTTP 5xx/s | States ranking criterion |
| CPU | Node CPU utilization (%) | States resource and measurement |

If a title embeds Grafana variables like `$service` or `$environment`, verify which values are currently selected. When taking screenshots or quoting numbers in reports, record time range, environment, and active filters to preserve context.

### 2.2. Ref ID is an internal technical identifier within the panel

In the query editor, queries carry Ref IDs such as `A`, `B`. Grafana expressions and some transformations can reference those outputs. For example:

| Ref ID | Meaning documented by designer | Data type |
|---|---|---|
| A | Checkout throughput (requests/s) | Time series from Prometheus |
| B | HTTP 5xx request rate (requests/s) | Time series from Prometheus |
| C | Error ratio (%) derived from A/B | Computed result series |

Documenting the roles of A, B, and C in panel descriptions or display names aids readability, provided labels do not make false claims. In Grafana, **Ref ID remains an identifier for query referencing**; human-friendly labels belong in panel titles, legends, and field display options.

If two series are **throughput** and **HTTP 5xx errors**, neither should share the plain legend `checkout`, even if both come from the same service. Name them **checkout · requests/s** and **checkout · 5xx/s** respectively, or separate them into distinct panels when their observation goals differ.

## 3. Metric labels define series identity

In Prometheus, a time series is uniquely identified by its **metric name** and its set of **label/value** pairs. For example:

~~~text
http_requests_total{service="checkout",environment="production",route="/payments",status="200"}
http_requests_total{service="checkout",environment="production",route="/payments",status="500"}
http_requests_total{service="checkout",environment="production",route="/orders",status="200"}
~~~

These three lines share the same metric name yet are three distinct series because their labels differ. When using PromQL to compute or aggregate metrics, **the preserved labels** determine how many output series exist and which fields legends can display.

### 3.1. Labels should carry operationally useful dimensions

Generally prioritize dimensions that are meaningful, bounded in values, and stable over time:

- **environment:** production, staging, or an authorized environment.
- **service:** service name, such as checkout or inventory.
- **cluster/namespace/region:** infrastructure scope for blast-radius isolation.
- **route/method/status:** attributes helpful when pinpointing failing or slow endpoints.
- **instance/pod:** keep on charts only when the goal is isolating a specific instance.

Never make **request ID, user ID, trace ID, or unnormalized URLs with dynamic IDs** into metric labels if they generate near-unique values per request. High cardinality creates huge series counts, drives up query costs, and renders legends unreadable. Granular IDs belong in logs/traces or cross-signal links.

Labels must reflect real instrumentation; names like `service`, `service_name`, or `job` **are not automatically synonymous** across backends. When building dashboards, standardize how Prometheus metrics, Loki streams, and Tempo resource attributes map to each other.

### 3.2. Aggregation can strip away labels

Suppose metric series carry labels `service`, `environment`, `route`, `status`, and `instance`. Query:

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

In the result after `sum by (service, route)`, Prometheus preserves **service** and **route**, while dimensions like `instance`, `environment`, and `status` no longer distinguish output series. All matching values are summed within each service/route group.

Thus, a sensible Prometheus legend template is:

~~~text
{{service}} · {{route}} · 5xx/s
~~~

Example output:

~~~text
checkout · /payments · 5xx/s
checkout · /orders · 5xx/s
~~~

The actual unit of the expression is **requests/second** for HTTP requests with 5xx status, because `rate` computes counter growth per second. "5xx/s" is shorthand; use "HTTP 5xx requests/s" if learners benefit from explicit phrasing.

**Do not put `{{instance}}` in the legend for the result above** because `instance` was dropped by the aggregation. An alias referencing a dropped label may render blank, duplicate, or fall back to plugin/version defaults; do not mistake that for corrupted data.

### 3.3. Preserve a label when you need to compare across it

If you need to inspect errors per instance:

~~~promql
sum by (service, instance) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

Corresponding legend:

~~~text
{{service}} · {{instance}} · 5xx/s
~~~

If you need to compare **production and staging side by side** and the source actually holds both, the query must preserve `environment`:

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      service="checkout",
      environment=~"production|staging"
    }[5m]
  )
)
~~~

Legend:

~~~text
{{environment}} · {{service}} · requests/s
~~~

Note that **legend names cannot create comparability** if the query already collapsed all environments with `sum(...)`. To compare dimensions, retain the required labels in the expression first, then format the legend.

## 4. Naming series using Legend and Display name

### 4.1. Prometheus Legend template

In Grafana's Prometheus query editor, you can configure series naming via **Legend** (typically Auto or Custom mode, depending on version). A familiar template pattern:

~~~text
{{service}} / {{route}}
~~~

Grafana replaces placeholders inside braces with the corresponding label value when that label exists in the result. In the table below:

| Post-query labels | Template | Expected name |
|---|---|---|
| service=checkout, route=/payments | `{{service}} / {{route}}` | checkout / /payments |
| service=checkout, route=/orders | `{{service}} / {{route}}` | checkout / /orders |
| service=inventory, route=/stock | `{{service}} / {{route}}` | inventory / /stock |

A legend using only `{{service}}` creates **multiple identically named curves** when multiple routes exist. This is a common interpretation pitfall: viewers may think Grafana plotted duplicate series or mistake one route's line for the entire service.

When a dashboard variable pins a single service and environment, you may shorten the legend to avoid clutter. Still, the panel title or visible filter bar must preserve scope context. If multi-select is enabled for services, shortened legends can lose distinguishability and must be re-tested.

### 4.2. Display name in field options

Grafana lets you set **Display name** under field standard options/overrides; where appropriate you can use interpolation variables referencing field names and labels, for example:

~~~text
${__field.name}
${__field.labels.service}
${__field.labels.route}
~~~

Meaning: retrieves the name or label value of the **current field** when the data frame carries that metadata. If a transformation stripped label metadata or the label does not exist, interpolation may not behave as expected. Verify the output directly on the panel after applying.

Display names can be modified via **field overrides** or transformations; this does not rename labels inside Prometheus or alter backend filter keys. In panels with multiple queries, target the right field using specific matchers and avoid overly broad overrides that give every series the same name.

### 4.3. When to use Legend, Display name, or Transformations

| Need | Approach |
|---|---|
| Name individual Prometheus series from labels | Query Legend format or field display options |
| Rename all series consistently by display rules | Field override/Display name; inspect each output |
| Rename Table columns after merging data | Transformations such as Organize fields or Rename by regex where helpful |
| Remove extra labels to reduce series count | Fix PromQL/LogQL and backend aggregation; Display name does not reduce series |
| Rename real telemetry labels system-wide | Update instrumentation/pipeline under change control; do not rely solely on legends |

Prioritize getting **query data semantics right first**, then refine panel presentation. If transformations merge or rename fields, check that final names still accurately describe the output.

## 5. Multiple queries in the same panel

A Grafana panel can hold multiple queries. Each query has its own Ref ID and can return one or more series.

Suppose you want to compare **total requests/s** and **HTTP 5xx requests/s** for checkout in the same time window:

**Query A – Throughput:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{service="checkout",environment="production"}[5m]
  )
)
~~~

**Query B – HTTP 5xx rate:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
~~~

If both queries use the legend `{{service}}`, both series are named **checkout**. Viewers cannot easily tell which line is total traffic and which is errors.

Assign distinct legends:

| Query | Legend |
|---|---|
| A | `{{service}} · all requests/s` |
| B | `{{service}} · HTTP 5xx/s` |

Both curves share the unit **requests/s**, so they can be compared on the same axis. However, one is a subset of the other (HTTP 5xx is part of total requests), so avoid **stacking** them as independent components, which would double-count.

If the goal shifts to **error percentage (%)**, show it in a separate panel or with representation that separates units clearly. Never put error rate (%) and throughput (requests/s) on the same axis and infer that the higher curve has greater impact.

### 5.1. Expressions can reference Query A and Query B

Where appropriate, a Grafana Math expression can reference query results by Ref ID:

~~~text
$B / $A * 100
~~~

Assuming A and B are single-valued series for the same service and timestamps, result C represents the HTTP 5xx percentage. This is a **Grafana expression**, not a PromQL query to paste verbatim into Prometheus. Account for label/timestamp matching, differing resolutions, missing data, and zero denominators. If both metrics already live in Prometheus, calculating directly in PromQL can clarify the math and avoid post-query transformation steps.

When using expressions, give the **final result C** a distinct display name like *HTTP 5xx rate (%)*. Never share names with A or B, because all three outputs mean different things.

### 5.2. Names consistent with calculated quantities

A query can produce:

- **Cumulative errors:** raw counter, unit requests, does not represent current errors.
- **Error rate:** `rate` of counter, unit requests/s.
- **Error count in window:** `increase`, unit requests over a defined span.
- **Error ratio:** errors divided by total requests, unit % or 0–1 fraction depending on expression.

Do not label all four "Errors" if they appear together on a dashboard. In Stat panels, specify the calculation such as last point, mean, or range aggregate; a wrong reducer can make an initially accurate name misrepresent the final number.

## 6. Latency example: labels, percentiles, and units

Suppose checkout exposes a classic histogram for request duration:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, route) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout",
        environment="production"
      }[5m]
    )
  )
)
~~~

Key points:

1. `http_request_duration_seconds_bucket` provides histogram buckets; aggregation must retain the `le` label as required for quantile estimation.
2. The final output of `histogram_quantile` is an **estimated p95**, in seconds if the metric was instrumented in seconds.
3. After this function, `le` no longer identifies percentile series. Legend templates should rely on the preserved **service** and **route** labels.
4. Set panel unit to **seconds** or **milliseconds** according to Grafana's display conversion. Do not multiply by 1000 in the query while leaving the unit in seconds.

Suggested legend:

~~~text
{{service}} · {{route}} · p95 latency
~~~

Suggested panel title: **Checkout – p95 request latency (ms)**, provided the display unit is configured properly.

Do not label a p95 series "Average latency". Nor should you title it "System-wide p95 latency" if the query filters only checkout, or if `route` is kept so there is actually a separate p95 per route.

## 7. Logs and traces need different naming conventions from metrics

### 7.1. Loki: distinguish log stream names from log line content

Loki uses a label set to select **log streams**, for example:

~~~logql
{service_name="checkout",environment="production"} |= "timeout"
~~~

This returns **matching log lines**, not automatically a time series like PromQL. When inspecting logs in Explore, investigators read timestamps, stream labels, messages, and extracted fields (if any), rather than relying solely on legends.

To represent **log lines containing timeout over a 5-minute window**:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout",environment="production"} |= "timeout" [5m]
  )
)
~~~

This is a LogQL query producing **metric series from logs**. An accurate name is **Checkout – log lines containing timeout (5-minute count)** or an equally clear equivalent. Do not call it "HTTP timeout rate" when a single request can emit multiple log lines or a failed request can omit logs.

If configuring legend/Display name for Loki series, reference only labels present in the result and syntax supported by your plugin/visualization. Never treat a JSON field freshly parsed from log content as an original stream label unless the pipeline promoted it to a label by design.

### 7.2. Tempo: service, span, and trace ID carry distinct meanings

In Tempo, a trace contains multiple related spans. Identifying metadata typically includes:

| Field | Meaning |
|---|---|
| `resource.service.name` | Service emitting the span, when instrumented with standard attributes |
| Span name | Operation name, e.g., API call or database query |
| Trace ID | Identifier of a trace for lookup/linking |
| Span ID | Identifier of a specific span inside a trace |
| Timestamp/duration/status | Timing context, elapsed length, and error indicator |

Example TraceQL query to find checkout-related traces:

~~~traceql
{ resource.service.name = "checkout" }
~~~

When inspecting traces, meaningful service and span names are needed to spot bottlenecks; changing dashboard legends cannot substitute for instrumenting clear operation names. Trace IDs are vital for pivoting from logs to traces, yet **unsuitable as high-cardinality metric labels**.

### 7.3. Signal names must align across cross-signal links

Metrics may use `service="checkout"`; logs use `service_name="checkout"`; traces use `resource.service.name="checkout"`. The three field names need not be syntactically identical, but they should map consistently under telemetry conventions.

When pivoting from a metrics panel to Loki Explore or Tempo, carry over the relevant conditions: environment/cluster, service, time range, and trace ID (if available). Legend text is purely a **display hint** and does not replace labels passed in target queries or data link configurations.

## 8. Display name and transformations in multi-source tables

A Table panel might take two queries:

- A: **Requests/s by route**.
- B: **HTTP 5xx/s by route**.

If each query returns fields defaulting to `Value`, joining by route can leave the table with **Value #A**, **Value #B**, or auto-generated names depending on data types and version. Viewers would have to guess which column is which.

Design the desired output:

| Route | Requests/s | HTTP 5xx/s | Error rate (%) |
|---|---:|---:|---:|
| /payments | 120 | 12 | 10.0 |
| /orders | 250 | 2 | 0.8 |
| /cart | 180 | 0 | 0.0 |

*The table above is illustrative data for practicing naming.* Percentages equal errors divided by total requests when figures cover the same window and route.

Apply join/transformations on the **right key** (route, environment, service as needed), then use **Organize fields**, **Display name**, or supported renaming to give columns true semantic names. Verify each column post-transformation carries the right unit.

**Caution:** If the two queries aggregated by different label sets, joining can multiply rows, mismatch values, or introduce nulls. Renaming fields improves readability but cannot fix **joining on the wrong key** or **dividing by the wrong denominator**.

### 8.1. Example panel JSON snippet

~~~json
{
  "title": "Checkout - HTTP 5xx/s by route",
  "datasource": {
    "type": "prometheus",
    "uid": "metrics-prod"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum by (service, route) (rate(http_requests_total{service=\"checkout\",environment=\"production\",status=~\"5..\"}[5m]))",
      "legendFormat": "{{service}} · {{route}} · 5xx/s"
    }
  ]
}
~~~

This is an **illustrative snippet** showing name- and reference-related fields, not a complete importable panel JSON. It illustrates how `title`, `datasource.uid`, `refId`, and `legendFormat` serve distinct roles. In real dashboard JSON, structure and properties depend on panel/plugin type and Grafana version; inspect JSON exported directly from a configured Grafana panel.

## 9. Common naming mistakes and fixes

| Mistake | Impact during investigation | Fix |
|---|---|---|
| Two queries share legend `checkout` | Cannot distinguish total requests from 5xx | Add measurement name or query role to each legend |
| Legend has `{{instance}}` while query uses `sum by (service)` | Label no longer exists in result; names blank or duplicate | Keep `instance` if truly needed, or update legend to match kept labels |
| Panel titled "Error rate (%)" when query only computes error `rate` | Viewers mistake errors/s for percentage | Compute ratio with proper denominator or rename to 5xx/s |
| p95 panel labeled "Average latency" | Conflates percentile with mean | Label p95/p99 accurately with explicit unit |
| Dropping `environment` label when comparing production/staging | Series merge together, cannot split by environment | Keep `environment` in grouping and legend |
| Putting request IDs into metric labels | High cardinality, expensive queries, unreadable legends | Keep IDs in logs/traces and link via drill-down |
| Changing legend name without fixing filter | Legend says production while query pulls staging | Check query, data source UID, and actual filters |
| Using backend name as metric name | Viewers do not know what signal the query returns | Separate data source name, metric name, and calculation name |
| Applying one Display name override to all fields | Table or graph gets multiple identically named fields | Target specific fields or queries in overrides |
| Column named "Value" after transformation | Unclear quantity, unit, or window | Rename to Requests/s, 5xx/s, Error rate (%) |
| Leaving empty labels unhandled | Legends miss context or become ambiguous | Inspect instrumentation; choose fallback or different scope |
| Cramming every label into the legend | Legends become huge, cluttered, and unfocused | Keep only distinguishing dimensions; move details to tooltip/Table/Explore |

### 9.1. Testing display names across scenarios

A legend that looks fine for **one service** may break when `$service` switches to multi-select. Test at least:

1. Single service, single environment, single route.
2. Multiple routes or multiple instances.
3. Multiple services or environments if allowed by the dashboard.
4. A series missing an optional label.
5. No data or query error (never disguised as `0`).
6. Query changed from raw counter to rate, increase, or ratio.

Whenever adding a label to `group by`, re-check series count, legend readability, and query cost. Whenever dropping a label, update aliases referencing it.

## 10. Reusable naming workflow for any panel

**Step 1 — Write a clear question.** Example: *Which checkout endpoint had the most HTTP 5xx requests per second over the last 30 minutes?*

**Step 2 — Identify measurement and unit.** HTTP requests counter, filtered to 5xx status, rate over 5-minute window, unit requests/s. Never write "error rate (%)" without dividing by total requests.

**Step 3 — Identify distinguishing dimensions.** Need to know which route: keep `route`. If the dashboard spans multiple services or environments, keep `service`/`environment` as needed.

**Step 4 — Write query and verify output labels.** Use Query inspector, Explore, or a temporary table view to inspect actual series and labels. Confirm `sum by` retains all labels needed by the legend.

**Step 5 — Name across layers.** Panel title states overall purpose; query Ref IDs A/B handle internal referencing; legends identify individual series; Display names/Table columns express exact measurements and units.

**Step 6 — Verify consistency.** Test multiple routes, services, environments; check values/units; cross-check data source UIDs and filters. Update names whenever queries or transformations change.

**Step 7 — Provide an investigation path.** When `checkout · /payments · 5xx/s` spikes, on-call engineers can open Loki Explore for checkout, production, and that time range, and locate trace IDs if logged. Clear legends highlight *which* curve to investigate, while links and target queries preserve context.

## 11. Practice exercises

### Scenario A — Diagnosing duplicate legends

Given the query:

~~~promql
sum by (service, route) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Current legend: `{{service}}`.

1. Explain why multiple lines can all be labeled `checkout`.
2. Write a new legend distinguishing each route.
3. If `status` is also kept in the aggregation, how must the legend change to distinguish HTTP 200 and 500?
4. If viewing only one fixed service and route, how concise can the legend be while preserving context?

### Scenario B — Fixing semantic mismatches

A panel has:

- Title: **Checkout – Error rate (%)**.
- Query: `sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))`.
- Legend: **checkout % errors**.

Identify the mismatch. Propose **two fixes**: keep the query and fix names/units; or keep the percentage goal and add the right denominator calculation. Explain what happens when traffic is zero or error series are absent.

### Scenario C — Metrics, logs, and traces dashboard

Design a production checkout panel with **three clear identifying layers**: panel title, Prometheus legend, and link to Loki Explore or Tempo. State:

- How Query Ref ID differs from data source UID.
- Which labels must remain in PromQL results for meaningful legends.
- How service name and trace ID should be passed to open matching data in another backend.
- Why trace ID should not be used as a metric label.

### Self-assessment

A strong answer distinguishes **visible labels** from **underlying data identity**, never confuses Ref ID with UID, never assigns percentage units to `requests/s`, avoids duplicate legends, and uses only labels present in the query result. When proposing an alias, specify which query produces it and how an operator verifies correctness.

## 12. Key takeaways

**Well-named series help on-call engineers interpret a metric before ever opening the query editor.** In Grafana, the panel title states the goal, Query Ref ID identifies internal queries, metric names and labels define source data, and legends/Display names help humans distinguish plotted outputs. Never use display names to mask missing labels or wrong units. As dashboards scale from one service to many—or combine panels, variables, transformations, and metrics–logs–traces links—re-verify names alongside actual series and filters.
