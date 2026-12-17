# Creating a Flow from Overview to Detail Dashboards in Grafana

## 1. Why Does a Dashboard Need an Investigation Flow Instead of Just One Page Packed with Panels?

An **overview** dashboard aims to help on-call engineers quickly detect anomalies: rising HTTP 5xx ratio on `checkout`, a spike in p95 latency, or a group of pods losing scrape. Once detected, the on-call engineer needs deeper answers: **which route has errors, in which environment, since when, which logs are related, and is there a trace showing a slow dependency?**

If the overview crams all charts, tables, logs, and traces onto one page, viewers must scroll extensively, queries easily become heavy, and the next action is unclear. Conversely, an overview with only a few metrics and **no path to details** forces engineers to manually search for dashboards and re-enter filters on every investigation.

The solution is to design a **context-preserving navigation flow**:

**Overview → detail dashboard → Explore logs/metrics → specific trace**, with service, environment, time range, and identifying fields passed in a controlled manner.

In the **Interactive Links** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module, learners design Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; combining Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

### After This Lesson, Learners Can

1. Design a **navigation tree** from an overview dashboard to detailed tables/charts that on-call engineers can intuitively follow.
2. Distinguish **dashboard links**, **panel links**, **data links**, and specialized links between Loki–Tempo or from exemplars.
3. Pass the right **time range, service, environment, route/pod**, and know when to preserve an **absolute time range**.
4. Select values from a **series label, same-row field in a Table, or dashboard variable** matching the clicked point context.
5. Verify URL interpolation/encoding, multi-value variables, access permissions, No data, and label naming differences across sources.
6. Build a Details dashboard that does not merely open, but **actually reproduces the same incident** when navigating from Overview.

> **Principle:** A proper drilldown link must preserve **“which target is being investigated, in which environment, and at what time?”**. Simply opening the right dashboard while losing the service, tenant, or incident window means **the investigation flow is incomplete**.

## 2. What Levels Make Up an Overview-to-Detail Flow?

A flow typically has four levels with increasing granularity:

| Level | User goal | Suggested display | Next action |
|---|---|---|---|
| **L0 – System Overview** | Which service/region needs attention? | Stat SLI, Time series error ratio/p95, Top N Table | Select a service or anomalous point |
| **L1 – Service Details** | Which route, pod, or dependency contributes? | Time series by route, Table by pod, deploy info | Filter down to route/pod and time |
| **L2 – Signal Exploration** | Which log, metric, or query explains the spike? | Explore Prometheus/Loki, Logs panel, metric annotations | Open a specific log or trace ID |
| **L3 – Single Request/Trace** | Which span is slow, which dependency failed? | Tempo Trace view/waterfall | Correlate spans, timestamps, and logs |

```mermaid
flowchart TD
    O[Overview: all services<br/>throughput, 5xx ratio, p95]
    D[Details: service = checkout<br/>route, pod, dependency]
    M[Explore Prometheus<br/>same service and time]
    L[Explore Loki<br/>logs with same service, environment]
    T[Tempo Trace view<br/>a specific trace_id]
    O -->|Dashboard / Data link<br/>preserves variables + time| D
    D -->|Panel / Data link| M
    D -->|Panel / Data link| L
    L -->|Derived field / link<br/>trace_id| T
    D -->|Exemplar / data link<br/>if supported| T
```

**Not every dashboard needs all four levels.** A small system can use an Overview and one Details dashboard; a large system should branch by service/region/cluster to avoid broad queries. What matters is that **each click narrows the investigation scope** and the on-call engineer knows what they will see on the destination page.

### 2.1. Each Navigation Action Should Answer One Clear Question

For example:

- On **Stat “HTTP 5xx ratio: 3.2%”**: link “View checkout error details”.
- On **Top services Table**: per-row link “View this service”, not opening Details for a fixed service.
- On **p95 Time series**: link “Explore latency in selected range”.
- On **Logs**: link from a `trace_id` to the **exact trace** in Tempo.

Name links by **destination and purpose**, not merely “More”, “Click here”, or “Details” when multiple options exist.

## 3. Distinguishing Link Types in Grafana

Depending on the Grafana version, visualization type, data source plugin, and editor UI, option locations may vary. The four mechanisms below must be distinguished functionally.

| Link type | Where is it attached? | Available context | When to use? |
|---|---|---|---|
| **Dashboard link** | Dashboard-level navigation, usually near the top of the page | Dashboard variables and time range | Switching Overview ↔ Details or going to runbook docs |
| **Panel link** | Specific panel, usually opened via panel menu/title depending on UI | General context of the dashboard and current panel | “Open advanced analysis for this chart” |
| **Data link** | A clickable field/value/series or point within the panel | Can include **value/labels/row context** of the clicked point | From a service in a Table → Details for that exact service |
| **Cross-signal link** | E.g., Loki → Tempo derived field, metrics exemplars → trace | `trace_id` or real correlated data | Going from a log or exemplar to a specific trace |

**Dashboard links** are usually suitable for switching between two dashboards with fixed roles. **Data links** are suitable when the target changes per **clicked row or point**. **Panel links** are usually a fixed navigation path attached to a panel that can carry current variables/time range.

### 3.1. Data Links Are Not “Dashboard Links Placed Elsewhere”

Suppose a Table returns:

| service | environment | error_ratio |
|---|---|---:|
| checkout | prod | 0.032 |
| catalog | prod | 0.004 |
| payment | prod | 0.019 |

A static link like `/d/service-details?var-service=checkout`, even when attached to every row, will **always open checkout**; clicking catalog still goes to checkout. A data link is meaningful when it uses the **service value of the clicked row itself**.

Conversely, when the overview dashboard is already filtering **one service** with a variable, a Dashboard link passing that variable is often easier to maintain than pulling it from individual data points.

### 3.2. Data Links Differ from Plugin-Provided Drilldowns

Some versions include dedicated **Explore/Drilldown** features for metrics, logs, or traces. Those interfaces can provide interactive workflows without manually constructing URLs. However, they **do not replace** the requirement to design two purpose-built dashboards and pass proper context when the organization still needs standard Overview/Details dashboards.

When a version/plugin includes built-in links to Explore/Tempo, prefer **officially supported** features, test on a real instance, and maintain a path back to the source dashboard.

## 4. Building a “Navigation Contract”: What Must Be Passed?

Before creating links, list the context the destination dashboard needs to query accurately. For example, a `Checkout – Details` dashboard needs:

| Attribute | Role | Required? | Source in Overview |
|---|---|---|---|
| `service` | Distinguish checkout/catalog/payment | **Yes** | Dashboard variable or series/row |
| `environment` | Avoid mixing prod and staging | **Yes** | Dashboard variable, row, or link policy |
| `from` and `to` | Preserve the anomaly time window | **Yes** during investigation | Selected time range |
| `region` / `cluster` | Narrow down where errors occur | Depends on dashboard | Variable or metric labels |
| `route` | Query a specific identified endpoint | Depends on detail level | Panel field/label |
| `pod` | Drill down into workload | Depends on situation | Table row or variable |
| `trace_id` | Open a specific trace | Only when going to Tempo Trace view | Real log field/exemplar |
| `tenant` / data source | Identify the proper data boundary | Per organization | Must be managed by backend and permissions |

A **navigation contract** is the list of variable names, value types, data domains, sources, and required rules. It keeps the Overview and Details dashboards from drifting apart across changes.

### 4.1. Keep Metric Definitions Consistent

If Overview calculates error ratio at **ingress**, while Details calculates 5xx ratio at the **service handler**, the two numbers can differ despite sharing the “HTTP 5xx ratio” label. Linking the right service/time range is not enough: learners must keep the **measurement point, numerator/denominator, rate window, and unit** consistent.

For instance, Overview displays ratio `0.032` with Unit Percent (0.0–1.0) as **3.2%**; Details must recognize this as a **0–1 ratio**, not a percentage already multiplied by 100. If Details computes `100 * ratio`, choose Percent (0–100)—do not multiply by 100 twice.

### 4.2. Service Value Differs from Display Label

A dropdown might display **“Checkout API”** while the actual query value is `checkout`. The link must pass the **value the datasource understands**, not use the pretty display text as the filter if they differ.

Standardize variable names across both dashboards to the same `service`, `environment`, and `region` whenever possible. If one uses `service` and the destination uses `app`, the link must map to the **exact destination variable name**; Grafana does not automatically know `service` and `app` mean the same thing.

### 4.3. Opening a Link Does Not Grant Access

`var-environment=prod` in the URL is only a filter selection. Viewers **are not granted prod permissions** by editing the URL; data source, tenant, and backend permissions must enforce access independently. Do not place API keys, tokens, passwords, emails, or sensitive identifiers in query parameters.

## 5. Designing Two Dashboards with Distinct Responsibilities

### 5.1. Dashboard A: “Service Observability – Overview”

Goal: answer **“where and when is there a problem?”** at a glance.

Suggested sections:

1. **Filter variables:** `environment`, `service`, `region` when supported by the data.
2. **Stat:** latest HTTP 5xx ratio, current throughput, latest p95 latency.
3. **Time series:** 5xx ratio, throughput, and p95 history over the same time range.
4. **Table:** Top services/routes by error count or error ratio (explicitly stating criteria, denominator, and window).
5. **Telemetry health:** No data / scrape / ingest freshness so missing data is not mistaken for healthy.
6. **Labeled links:** “Go to service details” and data links on Table/Time series where appropriate.

Overview should use lightweight queries with an intentional scope and **not load all logs/traces** just waiting for someone to click.

### 5.2. Dashboard B: “Service Observability – Details”

Goal: answer **“why is this service behaving abnormally?”**.

Suggested sections:

1. Receive `service`, `environment`, and time range from Overview.
2. Time series **HTTP 5xx ratio by route**, using the same numerator/denominator logic as Overview.
3. Table **Top routes/pods** by errors, request count, and error ratio.
4. Panels for **p95/p99 latency, queue, CPU, memory, saturation**, when the source has metrics.
5. Logs panels/or links to **Loki Explore** to read logs by service and time.
6. Links to **Tempo Trace view** via trace ID from logs/exemplars when available.
7. Dashboard link **“Back to overview”**, preserving time range and variables to avoid breaking investigation context.

Details can be heavier than Overview, but must still limit cardinality, filters, and time range. Do not assume every source shares the same labels.

### 5.3. Architecture Diagram

```mermaid
flowchart LR
    U[On-call engineer]
    O[Overview dashboard<br/>detect anomalies]
    D[Details dashboard<br/>filter service + environment]
    P[Prometheus<br/>metrics]
    L[Loki<br/>logs]
    T[Tempo<br/>traces]
    U --> O
    O -->|Dashboard/Data link<br/>time + variables| D
    D --> P
    D -->|Explore / Logs| L
    L -->|trace_id / derived link| T
    D -->|exemplar / link if supported| T
    D -->|Back| O
```

## 6. Creating and Standardizing Variables Across Both Dashboards

### 6.1. `environment` and `service` Variables

In Dashboard settings → Variables (menu name depends on version):

```text
Overview dashboard:
  environment: prod, staging        # single-select
  service: checkout, catalog, payment  # single/multi depending on needs

Details dashboard:
  environment: prod, staging        # matching valid names/values
  service: checkout, catalog, payment  # matching valid names/values
```

A query variable pulling the service list from Prometheus can use the corresponding **variable query mode** (such as label values of a verified metric). Do not confuse the plugin's query variable syntax with PromQL expressions used inside panels.

**Convention:** if Details needs one specific service from a clicked row, consider **single-select service** on the destination dashboard. If Overview allows Multi-value, a general link can pass all selected services, whereas a data link from a row should pass **only that row's service**.

### 6.2. A Variable Is Used Differently Across Datasources

Suppose both Prometheus and Loki have label `service`, while Tempo stores resource attribute `resource.service.name`:

| Datasource | Example filter | What must be verified |
|---|---|---|
| Prometheus | `service=~"${service:regex}"` | Metric/label actually exists; multiselect variable interpolates valid regex |
| Loki | `service=~"${service:regex}"` in stream selector | Is `service` actually a **stream label**? |
| Tempo | `resource.service.name = "checkout"` or supported interpolation | Are TraceQL, attribute, data type, and templating supported? |
| PostgreSQL | `service IN (${service:sqlstring})` | SQL syntax, quoted literals, and Multi-value |

**Do not copy one variable escaping method across all sources.** `:regex` fits PromQL/LogQL regex matchers; `:sqlstring` serves SQL string literals. TraceQL/Tempo must be verified against the active plugin's capabilities and version.

### 6.3. Include All Does Not Automatically Mean Every Service in Every Source

If Overview selects `All`, how the variable expands may be a list of values, a custom All value, or a regex expression. `.*` in a Prometheus `=~` matcher does not mean the same thing as SQL `IN (' .* ')`. If Details needs a single service, a data link from a Table row should **pass the row's service**, not an All selection that loses specific context.

## 7. Creating a Dashboard Link from Overview to Details

A Dashboard link is usually appropriate for the action “View details of selected services” when the user wants to leave the overview page.

### 7.1. UI Configuration Workflow

1. **Create/save the Details dashboard first**, obtaining the exact path through the Grafana UI; do not guess the UID from the title.
2. In Overview, open the dashboard **Links** section according to your version's UI.
3. Create a **Dashboards** type link or supported URL link, selecting the exact `Service Observability – Details` dashboard.
4. Set a clear title such as **“Open service details”**.
5. If the UI provides options to **keep time range** and **pass current variable values**, enable them as appropriate.
6. Verify which variables are actually passed: `service`, `environment`, `region`; avoid carrying over variables that do not exist on the destination page.
7. Save Overview. Select `environment=prod`, `service=checkout`, zoom the time range to the anomaly window, and click the link.
8. In Details, verify the URL/variable pickers and From/To timestamps; then go **back to Overview** and test again.

Option locations, naming, and behavior depend on version. When Grafana supports keeping current variables/time range, **prefer the official UI mechanism** over manually concatenating unescaped URLs.

### 7.2. Example Static URL with Variables

A dashboard URL typically looks like:

```text
/d/<dashboard-uid>/<dashboard-slug>?var-service=checkout&var-environment=prod&from=1760000000000&to=1760000900000
```

Here UID/slug and timestamps are **illustrative values**; do not use this literal string as a real link. In Grafana, `from` and `to` can typically accept epoch milliseconds or supported time expressions. What matters: **the time range and filters must be transferred to the destination dashboard**, not the specific timestamp numbers in the example.

### 7.3. Keep Absolute or Relative Time?

| Scenario | Reasonable usage | Risk when switching |
|---|---|---|
| Live monitoring, “Last 15m” | Relative time range may be reasonable | Clicking a few minutes later shifts the window |
| Investigating yesterday's 10:15 spike | **Absolute time range** | If destination defaults to Last 1h, the incident will not be visible |
| Reading logs around a selected point | Keep time range then intentionally narrow around the timestamp | URL only passes dashboard range, not necessarily a window around a point |
| Sharing a postmortem report | Absolute From/To, timezone, and source stated clearly | Viewers in other timezones may misread clock time |

**Lesson:** When tracing an incident that has already occurred, lock in an absolute time range before navigating from Overview to Details. When checking URLs, clearly distinguish **timezone-formatted display time** from absolute data timestamps.

## 8. Panel Link and Data Link: When to Put Them on a Panel?

### 8.1. Panel Link for a General Investigation Path

A `Checkout p95 duration` panel can have a link **“View latency breakdown”** leading to the Details/Explore dashboard. This link can carry the service variable and general time range, but it **does not necessarily know which exact data point was clicked**, depending on the panel link mechanism.

Use a Panel link when an action is **natural for the entire panel**: viewing latency details, SLO threshold documentation, or dependency check runbooks.

### 8.2. Data Link per Table Row

Example Table:

| service | environment | 5xx ratio |
|---|---|---:|
| checkout | prod | 0.032 |
| catalog | prod | 0.004 |

Requirements:

- Clicking **checkout** → Details with `service=checkout`.
- Clicking **catalog** → Details with `service=catalog`.
- Both must preserve `environment=prod` and the viewed time range.

In **Field data links**, Grafana provides data-dependent interpolation variables, commonly including:

- `${__data.fields["service"]}`: references a same-row field, when the visualization/version provides appropriate row context.
- `${__data.fields["environment"]}`: pulls environment from the row's field if present.
- `${__value.raw}`: raw value of the clicked cell/point; **only suitable if that cell itself holds the identifier to pass**.
- `${__field.name}`, `${__field.labels.service}`, or `${__series.name}`: captures field/series context when provided by the visualization and syntax is supported.

**Important:** data link variables **do not hold the same value across all panel types**. In a Table, `__value.raw` when clicking the `5xx ratio` cell will be **0.032**, **not “checkout”**. To get the row's service, use the same-row field when supported and **inspect the generated URL**. In Time series, labels may live in series metadata rather than a string column; do not assume `__data.fields["service"]` exists.

### 8.3. Choosing Where to Click

Learners need to verify:

- **Which field** is the data link attached to (service, ratio, or the whole series)?
- Does the viewer have to click a **cell, point, line, or menu**?
- If the panel supports **one-click** mode, does it need to be enabled for the link to act directly?
- Does the tooltip/context menu show the link with a clear title?
- When multiple links exist, can the user select the right action?

Do not assert that every Bar chart, Stat, Gauge, Table, or Time series shares the same click behavior; it depends on the visualization, plugin, and version.

## 9. URL Interpolation: Use Proper Variables, Avoid Bad String Concatenation

Grafana supports **global variables** and URL formatting in certain data link contexts. Syntax names, encoding behavior, and usage must be verified on the running version/plugin.

### 9.1. Passing All Dashboard Variables and Time Range

Some Grafana versions support expressions like:

```text
${__url_time_range}
${__all_variables}
```

In terms of purpose:

- `${__url_time_range}` represents the time range parameters in URL syntax.
- `${__all_variables}` represents the set of `var-<name>=...` parameters for current variables.

In contexts documented by Grafana, `__url_time_range` may **already include the leading `?`**; do not manually add a second `?`. A usable pattern can look like:

```text
/d/<uid>/<slug>${__url_time_range}&${__all_variables}
```

**Use this pattern only after testing on the actual UI/URL preview.** When an expression is empty, the dashboard has no variables, or the link URL already has a query string, how `?` and `&` are joined may need adjustment. If Grafana provides **Include current template variables** and **Keep time range** checkboxes/options, using them is usually less risky.

### 9.2. Explicitly Passing a Single Variable

For a destination dashboard needing only two confirmed variables, the URL concept is:

```text
/d/<uid>/<slug>?var-service=checkout&var-environment=prod
```

If interpolating single values:

```text
/d/<uid>/<slug>?var-service=${service:percentencode}&var-environment=${environment:percentencode}
```

`:percentencode` escapes **the URL value portion** when supported; it is not synonymous with PromQL `:regex` or SQL `:sqlstring`. With **Multi-value**, do not assume a comma-separated string will be decoded into multiple selections on the destination dashboard.

### 9.3. Placing `:queryparam` Correctly

In versions/contexts supporting this formatter, `${service:queryparam}` is intended to produce parameter segments like:

```text
var-service=checkout&var-service=catalog
```

Do not write `var-service=${service:queryparam}` because that duplicates the parameter name. With multiple selections, the path may need repeated `var-service` parameters per Grafana rules; test using the exact selected service values.

### 9.4. Variables from a Data Point Need Escaping Verification

Suppose a service contains `&` or spaces. Putting raw `checkout & payment` directly into the URL can cause `&` to be parsed as a parameter separator. Use an encoding method supported by the **Link editor** or a tested link-generation mechanism. **Do not assume referencing a Table field automatically guarantees URL-encoding in every plugin/version.**

**Do not put secrets/PII in URLs.** Query parameters can persist in browser history, server logs, or when users share links.

## 10. Example Overview Queries from Prometheus

Suppose the service emits counter `http_requests_total` with labels `service`, `environment`, and `status`. These names are **only hypothetical** and must be verified in Explore.

### 10.1. Throughput by Service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="${environment}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

The output is **HTTP requests/second**, assuming the counter and labels are properly instrumented. When `service` allows Multi-value, `=~` with `:regex` fits better than `=` for interpolating multiple service names. Confirm custom All values and special characters via Query inspector; do not rely solely on looking at the dropdown.

### 10.2. HTTP 5xx Ratio by Service

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="${environment}",
      service=~"${service:regex}",
      status=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="${environment}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
```

The result is a **0–1 ratio**, not 0–100; use Unit **Percent (0.0–1.0)**. For example, raw `0.032` displays as 3.2%. When the denominator is 0/no data, do not automatically treat it as 0% errors.

**Key point for Data links:** if Time series returns **one series per service**, the series name/labels can help pass the clicked service. If the query uses `sum(...)` and drops the service label, the link cannot know which service the user selected. Keep necessary labels or use a Table with an explicit `service` field.

### 10.3. Creating a Clickable Top Services Table

When a Top 5 Table is needed, you can:

1. Use an Instant query grouped by service to get **one ratio/value at evaluation time**.
2. Use data containing `service` and `error_ratio` fields/labels, transforming into a table if needed.
3. Sort by **error_ratio DESC** or **error_count DESC** matching the question.
4. Limit 5 **after** grouping/calculating/sorting; do not treat Limit as automatic Top N.
5. Attach a Data link to the `service` field or the whole row per Table features to open Details for that exact service.

Do not title it “Top 5 most impacted” if ranking solely by ratio when low-traffic services exist; include absolute error counts and total requests in tooltips/tables if impact assessment is needed.

## 11. Details Dashboard: Receiving Filters and Analyzing Deeply

The destination dashboard must not only accept variables in the URL, it must also **use them in its queries**. A variable displaying `checkout` in the dropdown while a Details panel still hard-codes `service="catalog"` causes subtle, hard-to-spot discrepancies.

### 11.1. Breaking Down HTTP 5xx Ratio by Route

Suppose a `route` label holds the **route template** rather than raw URLs (to avoid high cardinality):

```promql
sum by (route) (
  rate(http_requests_total{
    environment="${environment}",
    service=~"${service:regex}",
    status=~"5.."
  }[$__rate_interval])
)
/
sum by (route) (
  rate(http_requests_total{
    environment="${environment}",
    service=~"${service:regex}"
  }[$__rate_interval])
)
```

A route with a high error ratio can be the next drilldown point. The label name in a real source may be `http_route` or another attribute; verify it rather than assuming `route` exists.

### 11.2. Top Pod or Dependency

Details can use Time series for p95, CPU cores, memory bytes, or queue depth by `pod`. Calculations must preserve **unit and semantics**:

- CPU `rate(container_cpu_usage_seconds_total[5m])` is typically **cores**, not automatically % capacity.
- Histogram `histogram_quantile(0.95, ...)` needs proper buckets, not the Mean of per-pod p95s.
- Time series queries and Stat panels using Last/Max can show different numbers; state the Reduce operation clearly.

### 11.3. Loki Logs for the Same Service and Time

```logql
{environment="${environment}", service=~"${service:regex}"} |= "timeout"
```

This is a **log query**; suitable for reading event lines in Explore/Logs panels. Empty results can be due to wrong labels in the query, delay, sampling/drops, retention, or no timeout logs — **do not automatically assume the service is healthy**.

If `trace_id` exists in a JSON log, Loki can configure **derived fields/data links** to open the exact Tempo trace. Verify the trace ID format, field extraction method, Tempo data source/UID, permissions, and plugin capability.

### 11.4. Detailed Tempo Trace

A TraceQL query by resource service (when supported):

```traceql
{ resource.service.name = "checkout" }
```

This query searches for traces related to the service according to Tempo/plugin capabilities and the time range. It **does not automatically select** the specific trace tied to the timeout log. To open **a single request**, you need the **real trace ID** from the log/exemplar or trace search results.

A single slow trace only helps understand **that request's path**; it does not prove service-wide p95 if telemetry is sampled or the population differs.

## 12. Preserving Time When Moving Between Metrics, Logs, and Traces

### 12.1. Time Range Is Part of the Evidence

Suppose a 5xx spike occurred during **10:05–10:20, December 8, 2026, Asia/Ho_Chi_Minh (UTC+07:00)**. Overview has an absolute window selected around that period. If Details opens by default to “Last 1 hour” in the afternoon, the incident's logs or traces may fall outside the window.

The proper flow must:

1. Preserve From/To when moving to Details.
2. Check timezone to avoid confusing 10:05 local time with 10:05 UTC.
3. When opening Loki Explore, use the same range and `service/environment` filters.
4. If logs show timestamps different from metrics due to ingest delay, check **event time** vs **ingestion time** per source; do not assume the two events are unrelated.
5. When opening Tempo Trace view by trace ID, use real trace data and check retention/availability.

### 12.2. Point Links May Not Automatically “Zoom Around Point”

A Data link from the 10:12 point on a Time series can carry `__value.time` or timestamp info when supported. However, **passing a single timestamp does not automatically create a 10:07–10:17 window** without a mechanism to compute the interval and set `from/to` properly.

When no supported click-relative window setting is available, **keep the dashboard time range** and let the on-call engineer zoom further in Details/Explore. **Do not write custom math expressions in the URL** that Grafana does not support.

### 12.3. Panel Time Overrides

An Overview panel may set a **Relative time override** or **Time shift** different from the dashboard. A Dashboard link using the shared time range may not match that panel's query scope. When navigating from a panel with an override, explain/check the time scope or design a dedicated link rather than assuming “Keep time range” guarantees reproducing the same numbers.

## 13. Two Telemetry Sources May Name Labels Differently

A system often uses different names for the same concept:

| Concept | Prometheus | Loki | Tempo | Navigation rule |
|---|---|---|---|---|
| Service | `service="checkout"` | `service="checkout"` or `app` | `resource.service.name="checkout"` | Standardize values, map labels when needed |
| Environment | `environment="prod"` | `env="prod"` | `deployment.environment.name` if present | Do not copy label names without checking |
| Pod | `pod="checkout-a"` | `pod="checkout-a"` if stream label | resource/container attributes per instrumentation | Pass only when destination source knows the field |
| Route | `route="/api/pay"` (normalized) | JSON log `http.route` | span attribute `http.route` if present | Check field type, cardinality, and escaping |
| Trace ID | Exemplar label or log field | `trace_id` in record | Trace ID to open trace | Link only when ID is valid and trace exists |

Not every query needs to share the same **field name**, but they must share the same **value semantics and scope**. Changing a panel's display name does not change the real label name in the backend.

### 13.1. Verify Filtering on the Destination Dashboard

With a link passing `service=checkout`, open Query inspector or Explore in Details:

- Does the Prometheus query actually contain the `checkout` selector?
- Does the Loki query use the right stream label and escape the variable?
- Does the Tempo query use the right resource attribute and support variables in that position?
- Was any `environment` or `tenant` dropped from the filter?
- Are the query results in the right timeframe or accidentally overridden?

**A link whose URL looks right while the actual query fails to filter properly is still a design bug.**

## 14. Designing Return Paths and Avoiding “Getting Lost in Dashboards”

The investigation flow is not strictly one-way.

- **Details → Overview:** include a “Back to overview” dashboard link preserving service/environment/time range when appropriate; to view the whole system, provide a second clearly named link “All services overview”.
- **Explore → Details:** after investigating a query, users need to know which dashboard holds the big picture; use links in descriptions/panels or Grafana navigation per supported features.
- **Tempo → Logs/metrics:** do not assume Tempo automatically has a return link; use trace ID/log correlation or browser navigation depending on version/plugin.

**Do not create confusing navigation loops.** For example, Overview only has “Details” and Details only has “More Details” with no return path, costing on-call engineers time and context.

### 14.1. Avoid Opening Too Many Unnecessary Tabs

Some link types support opening in a new tab. Standardize on:

- **Switching dashboard levels within the same flow**: navigating in the same tab usually preserves the trail better.
- **Runbooks or external systems**: can open in another tab to keep Grafana in view.

Base decisions on on-call habits and test UX on the target platform; do not overuse new tabs to the point where cross-referencing an incident becomes fragmented.

## 15. No Data and Cases Where the Link Is Right but Results Are Empty

When Details displays “No data”, do not immediately conclude the link is broken. Categorize it:

| Situation | Interpretation | How to check |
|---|---|---|
| Destination variable not set | Wrong `var-name` in URL or variable missing | Check Dashboard settings/URL and dropdown |
| Variable has value but query ignores it | Panel hard-codes a different service | Query inspector, inspect selector |
| Destination dashboard lost time range | Incident window falls outside default Last 1h | Compare From/To and timezone |
| Multi-value interpolated wrongly | `=` instead of `=~` or All became a literal string | Inspect query after interpolation |
| Source lacks label/field | Loki has `app`, Prometheus has `service` | Check actual labels in Explore |
| Loki returns no logs | No matching logs, delay/drop, or retention | Check selector, time, pipeline |
| Tempo lacks that trace ID | Sampling, timeout, retention, or invalid ID | Check ID, linked source, and plugin |
| Insufficient permissions | Datasource/tenant/folder blocked | Check permission errors; do not bypass |
| Expensive query timed out | Scope too broad or source overloaded | Narrow time/filters, monitor query cost |
| Series has stale values | Reduce Last non-null or stale data | Check sample time/freshness |

**No data does not equal 0% errors.** If overview reports scrape loss and Details has no metrics, that may be a **telemetry issue**, not a sign the service recovered.

## 16. Stateful Link Testing Matrix

### 16.1. Matrix to Test

| Case | Action | Expected result |
|---|---|---|
| Single service | Select `checkout/prod`, open Dashboard link | Details selects checkout/prod, keeps From/To |
| Different Table row | Click row `catalog` | Details receives catalog, **does not** stay fixed on checkout |
| Multi-value | Select checkout and catalog | General link handles both values as Grafana supports |
| All | Select All | Does not generate a literal `All` service at destination |
| Route with special chars | Select `/api/v1/payments/{id}` | Valid URL and selector, value not truncated |
| Old event | Set yesterday's absolute range then open Details | Details stays within the incident window |
| Different timezone | Another user opens link on UTC machine | Same absolute timestamps, displayed clock time understood correctly |
| Missing Loki data | Metrics show errors but logs are missing | Shows missing log state, not treated as 0 errors |
| Restricted Viewer | Open link into unauthorized area | Backend denies properly; no data leaked |
| Grafana upgrade | Import/provision dashboards, click links | Variables and time range still work per new version |

### 16.2. Debugging Flow from Overview to Details

```mermaid
flowchart TD
    A[Click link from Overview]
    B{Destination dashboard opens properly?}
    C[Check UID/slug, path,<br/>permissions, and URL]
    D{service/environment variables<br/>have right values?}
    E[Check var-name, value vs text,<br/>field/series context, encoding]
    F{From/To match<br/>incident window?}
    G[Check Keep time range,<br/>absolute range, panel overrides]
    H{Destination query filters properly<br/>and has data?}
    I[Check source labels, permissions,<br/>retention, ingest, sampling]
    J[Test log → trace ID<br/>and return path]
    A --> B
    B -->|No| C
    B -->|Yes| D
    D -->|No| E
    D -->|Yes| F
    F -->|No| G
    F -->|Yes| H
    H -->|No| I
    H -->|Yes| J
```

## 17. Performance: Overview Should Be Light, Details Controlled

A good flow not only reduces clicks for on-call engineers, it also lowers load when many users open the overview:

1. **Overview:** aggregate metrics in the backend appropriately, bounded series count, avoid loading heavy log scans or trace searches on the default page.
2. **Details:** require `service`/`environment` filters; use `route`/`pod` when needed; avoid a single click triggering a tenant-wide query.
3. **Explore:** use a sufficient time range, select the exact source, and bound queries within system capacity.
4. **Loki:** optimize stream/label queries, avoid huge log scans caused by All.
5. **Tempo:** narrow search scope and avoid assuming “No trace found” proves no request happened.

Data links do not automatically optimize the backend. If Details opens with `service=All` over a 30-day window, queries can be excessively expensive. Define operational limits for the system and guide users to investigate intentionally by time and target.

## 18. Access Permissions, Sensitive Data, and URL Safety

**Interactive links do not replace security controls.**

- **Dashboard/folder permissions** control who can view/edit dashboards.
- **Data source credentials/permissions** and backend authorization decide what data users can query.
- **Tenant isolation** must be enforced at the data layer; `var-tenant` in the URL is not a permission boundary.
- **Data links** only pass context; they do not automatically grant Tempo or Loki access to unauthorized users.
- **Sensitive fields** such as email, access token, password, customer ID, or personal IP should not be embedded directly into URLs/links without proper purpose and safeguards.

### 18.1. Links to External Websites

If linking to a runbook, ticket, or external system:

1. Use only trusted destination URLs with HTTPS and an appropriate sharing policy.
2. Do not let untrusted log/field values control the entire URL domain/path without validation.
3. Do not put secrets in the URL query string; they can appear in history or access logs.
4. Ensure users know it is an **external system** before opening.

### 18.2. Using Variables Does Not Guarantee Safe Escaping

A service value `api.v2` needs regex escaping in PromQL, yet **URL-encoding** when placed in a URL. SQL has its own quotes; TraceQL has its own syntax/attributes. The `:raw` formatter is not a universal fix for interpolation errors and does not guarantee injection protection.

Prefer managed value lists, least-privilege queries, Grafana-supported link editors, and **testing actual URLs/queries**.

## 19. Provisioning and Changing Dashboards Without Breaking the Flow

When managing dashboards-as-code or provisioning, treat links as **part of the contract between two dashboards**:

- **Destination dashboard UID:** links point to the exact UID/path after deployment, independent of cosmetic titles or changing slugs.
- **Variable names:** `service`, `environment`, `region` at both ends must be managed by convention.
- **Value definitions:** service IDs/route templates must not be silently changed.
- **Link schema:** dashboard/panel/data links configured properly for the target Grafana version.
- **Datasource mappings:** Prometheus/Loki/Tempo in dev/staging/prod having different UIDs/configs must be deployed intentionally.
- **Permissions:** links work for viewers with appropriate permissions, not only admins.
- **Time:** keep relative/absolute aligned with goals and compared against panel overrides.

### 19.1. Testing After Every Change

1. Export/save configs via the approved version-control workflow.
2. Review changes to **dashboard UIDs, variable names, link URLs, source selectors, and field references**.
3. Import/provision into a test environment on the target version; do not modify extra files outside the scope of the lesson.
4. Click the **Overview → Details** path for at least two different services.
5. Test **Back to Overview**, Loki, and Tempo links when telemetry exists.
6. Test viewer permissions, No data, Multi-value, All, and yesterday's timestamps.
7. Accept only when the URL, query response, and destination time range are all accurate.

Do not hard-code production host links on a staging dashboard where viewers might be switched to the wrong environment; use internal mechanisms and verified target URLs.

## 20. Lab Exercise: Building a Flow from SLI to Root Cause

**Hypothetical scenario:** the application has two services `checkout` and `catalog` in `prod`. Prometheus exports the `http_requests_total` counter and latency histograms; Loki has JSON logs containing `service`, `level`, and occasionally `trace_id`; Tempo stores traces. The simulated incident happened between **10:05–10:20 on December 8, 2026, UTC+07:00**. Learners create two dashboards and the investigation flow in an authorized lab environment.

### Part A — Design Overview

1. Create dashboard **Service Observability – Overview** with `environment` and `service` (single-select or Multi-value clearly declared).
2. Add Time series **HTTP 5xx ratio by service** from PromQL with same-population numerator/denominator, Unit Percent (0–1).
3. Add Time series throughput requests/s and Stat p95 if a suitable histogram exists.
4. Create Table **Top services by HTTP 5xx ratio**, ensuring the `service` field is present for data links, adding count/denominator if available.
5. Set an **absolute range** surrounding the incident; record From/To and timezone.

### Part B — Design Details

6. Create dashboard **Service Observability – Details** with variables `service` and `environment` whose values match Overview.
7. Add Time series 5xx ratio by route, Table by pod or route, and latency panels appropriate to the source.
8. Add a **Loki timeout logs** panel/link with selectors using real `service` and `environment`.
9. Prepare a link to Tempo when logs contain a valid `trace_id`; check permissions and plugin capabilities.
10. Add dashboard link **“Back to overview”**.

### Part C — Connect Dashboards and Context

11. Add Dashboard link **“Open service details”** on Overview, enabling Keep time range/current variables if Grafana provides those options.
12. Add a Data link to the Table so clicking `checkout` opens Details for checkout, and clicking `catalog` opens Details for catalog.
13. Verify the URL has the correct `var-service`, `var-environment`, and From/To. Do not merely check that the link opens a page.
14. When linking from a Time series point, verify the series/field/point context provided by the visualization; do not assign `__value.raw` as the service when that point is the 5xx ratio.
15. Click the link when Overview has Multi-value or All; distinguish a link carrying all values from one carrying only the row's service.
16. Return to Overview and confirm context remains reproducible.

### Part D — Investigate Across Three Sources

17. From Overview, select the spike window, open Details, and locate the route with rising 5xx ratio.
18. Open Loki logs with the right service/environment/time range and find timeout logs containing `trace_id`.
19. If a valid trace exists, open Tempo Trace view; record notable spans/dependencies, distinguishing **single-trace evidence** from **service-wide p95**.
20. If no trace exists, classify possible causes: sampling, retention, missing data, wrong ID, missing permissions; do not conclude no request happened.
21. Test with a viewer account lacking permissions to the appropriate datasource; confirm the link does not bypass authorization.
22. Simulate a link passing only `service` without time range; show why Details yields different results and fix it.

### Completion Criteria

| Competency | Evidence to present |
|---|---|
| Intentional navigation | Overview links to Details, Details has a return path |
| Context | Service, environment, From/To passed accurately |
| Per-row data link | Clicking checkout/catalog opens the right service, not hardcoded |
| Time range | Historical incident preserves absolute window across dashboard switch |
| Destination query | Details actually filters by received variables |
| Multi-signal | Path exists from Metrics → Loki → Tempo using real telemetry |
| Missing data | Distinguishes No data from 0 errors, sampling, and permissions |
| Security | No secrets in URLs; backend still enforces authorization |
| Provisioning | UID/variable names/links tested after deployment |

## 21. Knowledge Self-Check Questions

1. Why does an “Open details” Dashboard link need to pass **the time range as well**, not just the service?
2. How do Panel links and Data links differ when a user wants to select **one specific service row**?
3. In a Table, clicking cell `error_ratio=0.032` makes `__value.raw` equal what? Why can it not replace service?
4. If Overview has variable `service` while Details uses variable `app`, which part of the link must change?
5. Why should `from/to` for yesterday's incident be fixed when writing a postmortem?
6. A data link passes `service=checkout` correctly, yet Details' query hard-codes catalog. Where is the bug?
7. How do `__all_variables` and `__url_time_range` serve two different types of context?
8. Why should you not manually insert another `?` if the time range expression already starts with one?
9. When a service contains `&`, what must be considered when passing the value via URL?
10. Why does `var-environment=prod` not automatically grant permission to view production metrics?
11. Why does a log containing a trace ID not guarantee the corresponding trace can still be found in Tempo?
12. When looking at one slow trace, why can you not claim the p95 of all of checkout rose to match that trace's duration?
13. A link uses the right UID, but when migrated to another Grafana version it stops working. What needs checking?
14. When an on-call engineer reports “the link opens Details but shows no data”, in what order should diagnosis start?

**Hints:** (1) to preserve the incident window; (2) Data links have row/point context, Panel links are usually general paths; (3) 0.032, not checkout; (4) `var-app` name or standardize destination variable; (5) reproduce the same event; (6) destination query; (7) variables vs time; (8) avoid `??from...`; (9) URL-encode; (10) independent backend authorization; (11) sampling/retention/ID/permissions; (12) different population and statistics; (13) schema, UID, variables, plugins, permissions; (14) destination URL → variables → time → query → permissions/telemetry.

## 22. Key Takeaways

**Creating a flow from overview to detail dashboards** is designing a context-rich investigation journey, not just placing page-opening buttons. Overview helps identify **which service and when an anomaly occurred**; Details breaks it down by **route/pod/dependency**; Explore and Loki/Tempo take you to **specific logs/traces**. Choose **Dashboard links** for general navigation, **Panel links** for panel-attached actions, **Data links** when the target depends on a data row/point, and specialized links when a real **trace ID/exemplar** exists. Preserve accurate **service values, environment, time range, timezone, and permissions**, verify variables after interpolation, avoid treating No data as healthy, and always provide a return path. When managing dashboards via provisioning, treat UIDs, variable names, time semantics, and link configurations as **a contract that must be tested**, so one click from an SLI genuinely brings on-call engineers to the relevant evidence.
