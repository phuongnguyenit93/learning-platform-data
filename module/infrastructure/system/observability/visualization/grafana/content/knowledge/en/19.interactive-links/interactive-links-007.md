# Filtering Panels by Selecting Data According to Supported Capabilities

> **Chapter:** Interactive Links  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

When spotting `checkout` in an overview table or an error bar chart, the on-call engineer wants to **select that value directly** so related panels focus on `checkout`, instead of opening every query and adding filters manually. Grafana can support this behavior via **cross-filtering**: clicking a value or series in a supported visualization to add a dashboard filter condition. However, **not every panel, every data source, or every version** supports it automatically; interactive filter behavior also differs from filtering a single table locally and from data-link navigation.

This lesson helps learners distinguish these interaction forms, configure **Filter and Group by / Ad hoc filters**, enable **Filter from values** on appropriate fields, practice with **Table**, **Bar chart**, and **Time series** when prerequisites are met, handle visualizations requiring Group by, use the **Dashboard data source** within supported limits, and design **panel-to-panel filtering** via data links when controlling dashboard variables.

**After this lesson, learners can:** explain each filter type's scope of impact; verify whether a data source and visualization support it; create label-based dashboard filters; enable value selection on panels; diagnose why another panel turns to No data; preserve environment, service, and time range on click; assess impact on Prometheus/Loki/Tempo, performance, and permissions; and design alternatives when cross-filtering is unavailable.

## 1. Distinguishing Four Similar-Looking Actions

The word **filter** appears in multiple places across Grafana. Before configuring, know **what an action is expected to change**.

| Mechanism | User action | Scope of impact | Changes other panels' source queries? |
|---|---|---|---|
| **Table column filter** | Click funnel icon in column header, select value | **That table alone** | **Not by default**; local column filter |
| **Cross-filtering / Filter from values** | Select value in Table cell, Bar chart bar, or supported series; choose Filter in/out | **Panels sharing the same data source and supporting dashboard filters** | Possibly; dashboard filter is injected into relevant queries |
| **Dashboard variable** | Change `environment`, `cluster`, `service` in controls | **Panels/queries/links referencing the variable** | Yes, if queries use the variable |
| **Data link back to same dashboard** | Click value and open URL containing `var-service=...` | **Dashboard variable state in target URL** | Yes, if destination panels use that variable |
| **Filter data by values transformation** | Designer sets condition in panel editor | **Already-returned data of one panel** | **No**; not an interactive dashboard control |

**Core point:** A Table column filter does not automatically make an adjacent Time series show only `checkout`. Cross-filtering requires a **dashboard-level filter**, a field enabled for filtering, and a compatible data source. A data link does not necessarily create a dashboard filter: it may simply update a variable or navigate to another dashboard/Explore.

~~~mermaid
flowchart TD
    U["Viewer selects service = checkout"] --> D{"Which mechanism?"}
    D -->|"Column filter"| L["Only Table shows checkout rows"]
    D -->|"Cross-filtering"| X["Dashboard Filter: service = checkout"]
    X --> P["Panels on same data source with matching label"]
    D -->|"Data link"| V["URL with var-service = checkout"]
    V --> Q["Panels whose queries reference service variable"]
    D -->|"Transformation"| T["Fixed condition inside one panel's pipeline"]
~~~

**Operational example:** A `Top failing services` table shows `checkout`, `payment`, and `inventory`. If you expect the errors Time series, latency, and Logs panels to immediately focus on `checkout`, the designer must choose **cross-filtering** or **data-link-driven variables**, rather than merely enabling the table's Column filter.

## 2. Terminology and Differences by Grafana Version

UI terminology changes across versions:

- **Ad hoc filters:** traditional name in older Grafana versions; creates `key / operator / value` pairs to filter queries on supported data sources without manually adding variables to every query.
- **Filters:** newer display name in recent Grafana versions.
- **Filter and Group by:** expanded experience adding Group by dimension selection alongside filtering, notably for **Prometheus and Loki**. Grafana 13.1 documentation uses this name while noting dashboard schemas may still use `"kind": "AdhocVariable"`.
- **Cross-filtering:** acting *inside a visualization*, from visible data, to add or exclude a dashboard filter.
- **Filter from values / Filterable:** setting allowing viewers to pick values from a field. Some UIs label it `Filter from values`; docs/JSON overrides use the `filterable` property.

**Version limits:** Availability of Filter and Group by, panel controls, or Filter from values depends on Grafana Cloud/self-managed, version, feature flags, and plugins. For example, Filter and Group by had a public preview phase in Grafana 13.0 and is documented in 13.1. **Do not assume every Grafana 10–12 instance has this exact UI.** In your lab, record the actual version and locate equivalent controls.

### Dashboard Filters Differ from Regular String Variables

| Query variable `service` | Filter and Group by / Ad hoc filters |
|---|---|
| Designer declares variable name and query may use `${service:regex}` | Viewer picks **key, operator, value** from labels/dimensions supported by the source |
| Changing value updates **queries referencing the variable** | Filter is injected automatically into queries **on the supported target data source** |
| Suits structured Environment → Cluster → Service drilldown | Suits rapid exploration across many new labels: `service`, `route`, `status`, `namespace`... |
| Passed via `var-service=checkout` | Passed via dedicated URL syntax for filter variables |
| No default “click a point to change variable” | With cross-filtering configured, clicked points/cells add filters immediately |

Documentation supports dashboard filters for **Prometheus, Loki, InfluxDB, Elasticsearch, OpenSearch**, and a special case for **Dashboard data source**. **Group by** inside Filter and Group by is explicitly documented for **Prometheus and Loki**. Do not assume Tempo TraceQL or arbitrary plugins have identical capabilities.

## 3. Prerequisites Before Enabling Cross-Filtering

Showing a filter button on a cell does not depend solely on panel type; **four conditions** must be met:

1. **Data source** supports dashboard filters or has an equivalent properly configured mechanism.
2. Dashboard has a **Filter and Group by / Ad hoc filter control** bound to the data source to filter.
3. Visualization is in the **cross-filtering-supported group**; some types also require **Group by** enabled.
4. The clickable field has **Standard options → Filter from values** enabled or supplies proper `filterable` metadata via its data frame.

Additionally, the **label or field used as the key** must make sense to receiving panels. If one panel has field `service` while another uses only `job`, adding `service=checkout` can return No data if that source lacks the `service` label.

### Inspect the Label Model First

Suppose Prometheus has series:

~~~text
http_requests_total{
  environment="staging",
  service="checkout",
  cluster="stg-a",
  status="200"
}
~~~

This is an **illustrative metric**, not automatically generated by Grafana. Every panel affected by the filter must associate `service` properly with its data, even after query aggregation.

Check in **Explore → Prometheus**, for example:

~~~promql
sum by (environment, cluster, service) (
  rate(http_requests_total{environment="staging"}[$__rate_interval])
)
~~~

If the original query dropped `service` via `sum(...)` without grouping, check **whether the label still exists in results to click**. For Time series, **Group by** splits by dimension when appropriate. Never fabricate a `service` label in the frontend to create a misleading filter.

## 4. Which Visualizations Support It?

Per current **Filter and Group by → Cross-filtering** documentation, listed visualizations include:

| Visualization | Cross-filtering? | Requires Group by? | Suitable scenario |
|---|---|---|---|
| **Table** | Yes, when field is filterable and source supports | **No** | Clicking a `service=checkout` cell |
| **Bar chart** | Yes, when X-axis field is filterable | **No** | Clicking a service/route bar |
| **Time series** | Yes, when conditions are met | **Yes** | Selecting a series after grouping by label |
| **Histogram** | Conditionally supported | **Yes** | Selecting a distribution group when data/model compatible |
| **State timeline** | Conditionally supported | **Yes** | Filtering by grouped entity/state |
| **Status history** | Conditionally supported | **Yes** | Filtering by state or dimension |
| **Stat, Gauge, Node graph, Canvas, Geomap...** | **Not in the supported list above** | Do not guess | Use dashboard variables/data links if available |

**Warning:** The support list reflects recent Grafana docs, not a guarantee across every version and plugin. Even when a visualization appears in the table, test with your **specific data source, data frame, and field**. Supporting **Data links** does not prove a panel supports **cross-filtering**.

### For Time Series, Histogram, and State Timeline

These types require Group by per documentation. First there must be a **dimension splitting data into identifiable groups**; then users can pick series/values with corresponding labels to add filters.

### For Table and Bar Chart

Dashboard control Group by is not mandatory, yet you must specify **which field is filterable**. A Bar chart with X-axis by `service` makes far more sense than one with an anonymous numeric X-axis. A Table cell with `duration_ms=950` can be made filterable if marked, yet filtering by `950 ms` is rarely useful across other panels.

## 5. Creating a Filter and Group by / Ad Hoc Filter Control

In newer Grafana versions:

1. Open the lab dashboard, click **Edit**.
2. Choose **Add new element → Filter and Group by** (or locate **Ad hoc filters / Filters** in older UIs).
3. Set **Name**, e.g., `incident_filters`, and a clear display label like **Incident filters**.
4. Select the **Data source** used by the panels to control, e.g., staging Prometheus.
5. If using Prometheus/Loki and **Enable group by** is available, enable it to test Time series or visualizations requiring Group by.
6. If needed, restrict **Static key dimensions** or use a verified key list instead of exposing unrelated labels.
7. Optionally set **Default filters** such as `environment=staging` when the lab dashboard scope should be explicit.
8. Save the dashboard and confirm the control appears; test adding `service = checkout`.

**UI names and locations** differ in older versions. In legacy Grafana, you typically create an **Ad hoc filters** variable under Variables, pick a data source, and use the control to add key/operator/value pairs.

### What Does “Applies Dashboard-Wide” Mean?

This control injects conditions into queries sharing the **exact same target data source** as supported by the plugin. It **does not mean**:

- A Prometheus filter automatically affects all Loki/Tempo panels.
- Every panel on the same source actually has that label.
- It permanently edits the panel's PromQL query.
- Filtering an environment in the UI enforces environment isolation permissions.

When filtering `service=checkout`, a panel whose metric **lacks the `service` label** can turn to **No data**. This may simply be an incompatible filter, **not proof that the service just went down**.

## 6. Enabling Filter from Values on a Field

To make a value cell or series the starting point for cross-filtering, in the panel editor:

1. Open a supported panel (**Table**, **Bar chart**, or another listed type).
2. Go to **Field overrides → Add field override**.
3. Pick a matcher for the filterable field, e.g., **Fields with name = service** in a Table.
4. **Add override property → Standard options → Filter from values** (UI may say **Filterable**).
5. Toggle the switch on.
6. Save panel/dashboard and reopen in View mode.
7. Hover over cell `service=checkout` or a Bar chart bar and look for **Filter on this value / Filter out this value** (or the filter icon).

### Limited Override JSON Example

In a compatible dashboard JSON schema, the property can look like:

~~~json
{
  "matcher": {
    "id": "byName",
    "options": "service"
  },
  "properties": [
    {
      "id": "filterable",
      "value": true
    }
  ]
}
~~~

This is **one illustrative element inside `fieldConfig.overrides`**, **not complete dashboard JSON**. Depending on schema/version, export config from your running dashboard and inspect rather than pasting blindly across versions.

### Do Not Enable It on Every Field

Allow filtering on **operationally meaningful labels** like `service`, `environment`, `cluster`, `namespace`, or `route` when panels share those definitions. Consider avoiding:

- `request_id` or `trace_id`: high cardinality, suited for **data links to a single request/trace**, not dashboard-wide filters.
- `duration_ms` or `p95_seconds`: numeric measurements unlikely to appear as labels in other panels.
- `message`: long log messages, potentially containing sensitive content and lacking consistent key/value semantics.
- `user_id`, `session_id`, tokens: privacy and cardinality risks.

**Principle:** Enable filtering only on fields where viewers can **predict** how other panels will react to the added condition.

## 7. Practice with Table: Click One Cell to Filter Other Panels

Suppose the lab dashboard has three panels using the **same Prometheus data source** and the same `environment`, `cluster`, `service` labels.

**Panel A — Service health**, with a tabular data frame:

| environment | cluster | service | requests_per_second | error_ratio |
|---|---|---|---:|---:|
| staging | stg-a | checkout | 125 | 0.024 |
| staging | stg-a | payment | 68 | 0.004 |
| staging | stg-b | inventory | 40 | 0.000 |

**Panel B — Request traffic:** Time series by service.  
**Panel C — Error ratio:** Time series by service.

Values are **mocked**, not default Prometheus output. Table A must actually receive a **field named `service`** with values checkout/payment/inventory; if using Prometheus series that only have a **`service` label**, choose suitable query formatting/transformations and verify in **Inspect → Data**.

### Expected Action Sequence

1. Open `Incident filters` and confirm `environment=staging` is present.
2. On **Panel A**, enable `Filter from values` for field `service`.
3. Hover over `service=checkout` and click **Filter on this value**.
4. Observe `service = checkout` appearing in the dashboard control.
5. Panels B and C should query/reflect **checkout** within supported scope.
6. Click **Filter out this value** (or the exclude action) to observe `service != checkout` when supported by the source.
7. **Remove or reset the filter** and confirm all three services reappear.

### What Must Be Verified?

| Before click | After Filter on checkout | After clearing filter |
|---|---|---|
| Panel A: multiple services | Panel A: checkout per filter/query support | Panel A: multiple services |
| Panel B: multiple series | Panel B: checkout if matching label/service exists | Panel B: multiple series |
| Panel C: multiple series | Panel C: checkout if matching label/service exists | Panel C: multiple series |
| Filter control: `environment=staging` | Adds `service=checkout` | Only valid baseline conditions remain |

If Panel C still shows multiple services, check **whether it uses the exact same data source instance**, whether the query carries a real `service` label, whether the backend plugin supports dashboard filters, and whether the clicked field has proper `filterable` metadata.

## 8. Table Column Filter: Completely Different Impact

Table visualization has **Table options → Column filter**. When enabled, a funnel icon appears in **each column header**. Viewers can pick values or operators to show only matching rows **within that table**.

### Example

Table has three rows: checkout/payment/inventory. The viewer opens the funnel on the `service` column and picks only `checkout`.

**Expected result:** Table A shows only the checkout row. **Panels B and C do not change automatically**, because this is **local column filtering**, not a filter pair added to the dashboard control.

### Visual and Evidentiary Distinction

| Clue | Column filter | Cross-filtering |
|---|---|---|
| Where you click | **Funnel icon beside column name** | **Value cell/bar/series** filter action |
| Appears in dashboard control? | Usually **no** | **Yes** |
| Affects panels outside the Table? | Not by default | Can affect panels on the same source |
| Alters server queries? | Not by default; filters table data | Dashboard filter can inject into supported source queries |
| Reset | Clear column filter | Clear/reset filter in dashboard control |

Do not report that “cross-filtering works” just because the Table narrowed to one row after Column filtering. Always verify the dashboard control and adjacent panels.

## 9. Bar Chart: Filtering via Categorical Bars

In a **Bar chart**, cross-filtering usually fits when the **X-axis is a dimension** like `service` or `route`. Grafana docs note filter actions appear when the **x-axis field is filterable** and the data source supports dashboard filters.

Example data:

| service | errors_per_minute |
|---|---:|
| checkout | 42 |
| payment | 11 |
| inventory | 2 |

After enabling Filter from values on field `service`, users can hover and click the **checkout** bar and select the filter icon. The dashboard adds `service=checkout` and panels on the same source filter accordingly.

**Do not equate axis position with label name:** A Bar chart from an SQL query with field `service` whose data source does not support ad hoc filters will not cross-filter like Prometheus. In that case, use a **data link** to a dashboard with a `service` variable, or consider the Dashboard data source approach if appropriate.

### Common Mistakes to Check

- X-axis field is named `service_name` while override enables `service`: no match.
- Data was Organized/Renamed before the override: verify which field name/display name the matcher matches.
- Bar chart only shows “42 errors” with no `service` field retained: lacks a categorical key to filter on.
- Clicking a bar may open a **Data link** instead of filtering if the panel has competing interactions; check the panel's link/action settings.

## 10. Time Series: Filter on Series After Group By

For Time series, current cross-filtering docs mark **Requires Group by = yes**. This is not merely enabling a pretty legend; viewers need a **dimension** to split series and select from.

### Prometheus Scenario

An illustrative aggregated query:

~~~promql
sum(
  rate(
    http_requests_total{
      environment="staging"
    }[$__rate_interval]
  )
)
~~~

If the dashboard has **Filter and Group by** bound to Prometheus:

1. Turn on **Enable group by** in the dashboard control.
2. Select **Group by = service**, assuming the `service` label exists and the query supports source-level grouping.
3. Confirm the panel splits into identifiable series by service, e.g., checkout, payment, inventory.
4. Enable **Filter from values / Filterable** on the appropriate field/series via override.
5. In Time series, click a series/value per UI capability and choose **Filter on this value** to add `service=checkout`.
6. Observe the filter appearing on the dashboard control and panels on the same source reflecting the new scope.

**Group by is not guaranteed to rewrite every arbitrary PromQL query.** This feature typically suits aggregations supported by the source. If a query stripped labels at the source or performs complex arithmetic, check actual outputs and Query Inspector.

### Clicking a Point Does Not Automatically Filter Time

Cross-filtering from a series primarily operates on **supported labels/values**. Clicking a point at 10:20 does not automatically shift the dashboard time range to 10:20 ± 5 minutes. To open an event's time window, use the **time picker, zoom, data links, or URL time variables** explicitly.

### Group By Behavior Is Shared

Per Filter and Group by docs, choosing Group by from one panel applies that dimension to compatible panels sharing **the same data source**. It is a dashboard-wide change, not local to one series. Avoid Group by if it breaks overview panels designed for a single total (e.g., a dashboard needing one total RPS figure).

## 11. Histogram, State Timeline, and Status History: Require Group By

These visualizations are listed as supporting cross-filtering **when Group by is enabled**, yet do not assume **every displayed value becomes a valid filter key**.

### Histogram

Histograms bin numeric observations, e.g., 100–200 ms, 200–300 ms latency. Clicking a bin **does not automatically mean** Prometheus/Loki queries have a `latency_bucket=200–300` label. For meaningful cross-filtering, data frames, group dimensions, and the source must support mapping between series and filter labels.

If the goal is viewing **requests slower than 500 ms**, you typically need explicit filtering in logs/traces/numeric queries or a drilldown data link, rather than assuming clicking a Histogram bar creates `duration_ms > 500`.

### State Timeline and Status History

These panels display states over time. When the source provides valid dimensions and Group by is enabled, viewers can filter by supported entities/states. However, clicking a `NotReady` segment will not automatically filter every other Prometheus panel if that corresponding label or key **does not exist**.

**Mandatory test:** Select a clearly labeled value; check **which key/operator/value** the dashboard filter control recorded, then open another panel to verify whether the filter actually applied properly.

## 12. Dashboard Data Source: Used When the Source Lacks Direct Filter Support

Grafana docs describe a workaround for sources **lacking direct dashboard filter support**: using the **Dashboard data source** so a new panel references data from a source panel, enabling filtering over that reused data.

### General Configuration Steps

1. Dashboard already has a **source panel** using a real data source (e.g., plugin or SQL query) returning valid data.
2. Add a new panel.
3. Under **Data source** on the new panel, select **Dashboard**.
4. Choose **Source panel** pointing to the panel whose results you want to reuse.
5. Choose **Data = All Data**, not just annotations, if the goal is filtering normal data.
6. Enable the Dashboard data source's **Filters** option per version.
7. Pick a visualization and configure filterable fields if needed; confirm data matches expected schema.
8. Save, test filtering, and observe how source and referencing panels behave.

**Notable limitation:** When using multiple source panels via the Dashboard data source, current docs note **only one of those source panels can serve as the filtering source at a time**. Do not design a system with multiple source panels assuming all of them filter simultaneously.

### What It Does and Does Not Do

- Can help **filter reused data across referencing panels** even when the original data source lacks dashboard filter support.
- **Does not add native filtering to the original backend** or guarantee reduced backend query load.
- **Does not resolve label naming differences** across multiple data sources.
- Is not a new permission; viewers must still be authorized to read the underlying dashboard/data source per policy.

If a panel holds millions of rows, loading all of them just to filter via the Dashboard data source is rarely efficient; filter in the backend whenever possible.

## 13. Panel-to-Panel Filtering via Same-Dashboard Data Links

When you cannot or do not want to use cross-filtering, Grafana can use **Data links** linking **back to the same dashboard** to set a variable to the clicked cell/series value. This is **panel-to-panel filtering via URL/variable state**, not automatic ad hoc filter injection from the visualization.

### Implementation Prerequisites

1. Dashboard has a Query/Custom variable **`service`** with an exact technical name.
2. Panels to filter use that variable, e.g., in PromQL:

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment=~"${environment:regex}",
      service=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

3. Source panel has a **`service` field or label** to capture on click.
4. Create a **Data link** pointing to the same dashboard UID, passing **current variables** and **time range**.
5. In the link, set the **specific `service` variable** to the clicked value, placed after global variable inclusion when using Include all variables so the clicked value is not overwritten by old values.

### Illustrative URL Example

Suppose the hypothetical dashboard URL is `/d/LAB123/service-health` and the Table has field `service`:

~~~text
/d/LAB123/service-health
  ?var-environment=staging
  &var-cluster=stg-a
  &var-service=checkout
  &from=now-30m
  &to=now
~~~

For readability, the URL is **wrapped across lines for illustration**; real URLs must be **one single line**, with values properly encoded. `var-<name>` parameters pass Grafana dashboard variables; `from` and `to` control the time range.

In the **Data link URL editor**, Grafana variables can be used such as:

~~~text
${__all_variables}
${__data.fields["service"]}
${__from}
${__to}
~~~

Illustrative manually built URL template for a Table with same-row `service` field:

~~~text
/d/LAB123/service-health?${__all_variables}&var-service=${__data.fields["service"]}&from=${__from}&to=${__to}
~~~

**Important:** `${__all_variables}` may contain the old `var-service`; per Grafana's panel-to-panel filtering guide, **place Include all variables before the specific override value** so the clicked variable can override per supported Grafana behavior. This is an **illustrative template**: test the interpolated link on your lab version, checking URL encoding and final values in the dashboard.

If clicking a Time series with a `service` label instead of a Table, you may need `${__field.labels.service}` or the variable matching your data frame type. **Do not copy `__data.fields["service"]` onto every panel** if that field does not exist; verify data and link variable suggestions in the editor.

### Time Is Not Preserved Automatically

A link missing `from`/`to` may open the destination dashboard at its default time range, misaligning logs/traces from the incident. With data links, `${__url_time_range}` can be used in supported URL contexts, yet `?`/`&` separators must be placed carefully; the example above uses `${__from}` and `${__to}` to avoid ambiguity.

### “One Click” Trigger Is Not Cross-Filtering

Some visualizations support **One click data links**. When enabled, selecting navigates immediately without showing a link picker menu. Users may mistake this for in-place filtering; in reality, a **URL opens** and the dashboard reloads with new variables.

In a Table, if only one data link exists, clicking may open the link directly; when multiple links exist, a selection menu usually appears. Verify that **Filter on this value** does not conflict confusingly with another data link.

## 14. Preserving Context Across Prometheus, Loki, and Tempo

In observability, one dashboard may contain panels from **multiple data sources**:

| Signal | Source | Common labels/attributes | Interaction notes |
|---|---|---|---|
| Metrics | Prometheus | `environment`, `cluster`, `service` | Dashboard filters apply to Prometheus queries carrying matching labels |
| Logs | Loki | `service` or `service_name`, `cluster` | Has Loki-specific filter support; does not receive Prometheus filters by default |
| Traces | Tempo | `resource.service.name`, `trace_id`, attributes | Does not cross-filter via Prometheus labels by default; use supported trace search/data links |

### Two Ways to Link Across Signals

**Approach 1 — Compatible controls/filters per source.** Design the dashboard so Prometheus and Loki each have filters/variables matching their own source labels; verify each panel. Do not expect a Filter and Group by control bound to Prometheus to filter Tempo automatically.

**Approach 2 — Dashboard variables or Data links carrying shared context.** For example, both PromQL and LogQL reference variable `$service`, mapping label names where needed:

~~~promql
sum by (service) (
  rate(http_requests_total{service=~"${service:regex}"}[$__rate_interval])
)
~~~

~~~logql
{service_name=~"${service:regex}"} |= "timeout"
~~~

These are **illustrative queries**. In Loki, `service_name` must be a **real stream label**; if the value only lives inside parsed JSON fields, query syntax and cost differ. Selectors should include `environment`/`cluster` when needed to avoid mixing identically named services across environments.

### Traces Need Proper Correlation Keys

When viewers notice checkout is slow and want to open a specific request, they need a **real trace ID** from logs/exemplars/span links or supported TraceQL queries. Cross-filtering by `service=checkout` does not conjure a trace ID. Adding data links to Tempo must respect sampling, retention, and permissions; if traces expired, links cannot recover the data.

## 15. When Selecting Values, Understand Filter In vs Filter Out

Two different actions:

- **Filter on this value:** adds an inclusion condition, e.g., `service = checkout`.
- **Filter out this value:** adds an exclusion condition, e.g., `service != checkout` when supported by source/operator.

If `environment=staging` is active and you add `service=checkout`, the scope typically equals **staging AND checkout**. If you choose `service!=checkout`, other services in staging remain visible.

### Edge Cases

| Situation | Risk | How to check |
|---|---|---|
| Selecting two conflicting filters on same key | Result set can become empty | Inspect filter control and operators |
| Filtering by string with special characters | Wrong escaping or value mismatch | Inspect interpolated query/actual URL |
| Metric lacks the filtered label | No data does not mean service is down | Inspect raw labels in Explore |
| Filtering out one service | Can leave thousands of other services | Check cardinality and series count |
| Environment filter active, then clicking production | Scope conflict | Clarify whether viewing staging or production |
| Group by multiplies series | Viewers misread it as traffic growth | Compare total vs breakdown on same data |
| Clicking a numeric value | Not equivalent to a threshold | Inspect generated key/operator/value |

**Every filter alters the question being asked.** Users must clearly see active filters and have a reset path before drawing system-wide conclusions.

## 16. No Data After Click: Bug or Valid Result?

Suppose Panel A has label `service=checkout`, while Panel B measures node CPU and **has no `service` label**. The user clicks `checkout`, and Panel B switches to **No data**.

Distinguish three hypotheses:

1. **Data truly absent:** source query remains valid, yet has zero observations in the time range.
2. **Incompatible filter:** `service` label does not exist on Panel B's metric or was dropped by aggregation.
3. **Wrong data source/permission:** Panel B uses another source or lacks authorization; filter either has no effect or query fails.

### Diagnostic Workflow

1. Record **active filters** in the dashboard control.
2. Open **Query inspector** on the No data panel and examine query/request if provided.
3. Use **Explore** to run the source query over the same time range, then toggle the filter condition to see the difference.
4. Check whether the clicked field/label has the exact **technical name**, not just display text.
5. Confirm whether panels share the exact same source instance.
6. Remove the newly added filter and see if Panel B regains data.
7. If data returns, redesign the scope or choose another navigation mechanism rather than blaming telemetry.

**Never replace No data with `0`** automatically just to keep panels “always green”. Missing data and zero are not equivalent, especially during incidents involving dropped metrics/logs.

## 17. Performance, Cardinality, and Security in Interactive Filtering

Cross-filtering aids investigation, yet can trigger multiple panel re-queries across a dashboard; Group by can inflate series count. More clicking does not automatically equal better workflow.

### Performance Risks

| Risk | Example | Mitigation |
|---|---|---|
| Many queries refresh per filter | Dashboard with 30 Prometheus panels | Keep overview dashboards lean with separate drilldowns |
| High-cardinality Group by | Splitting requests by `user_id`, dynamic `path`, or `trace_id` | Allow only useful, bounded dimensions |
| Filtering after fetching everything | Dashboard data source reusing huge tables | Filter/aggregate in backend when possible |
| Overly broad Filter out | Excluding one service exposes thousands of others | Constrain `environment`/`cluster` first |
| Selecting All or complex filters | Large selectors/patterns, frequent context switches | Check query inspector, latency, and series count |
| Many viewers clicking TV dashboards | High concurrent session refreshes | Design appropriate permissions and cadence |

**How to measure:** record query duration, series count, time range, labels, and backend load **before/after the same filter click**. Do not conclude cross-filtering reduced backend load just because the chart shows one line; if using the Dashboard data source, filtering may run after data has already been queried.

### Permissions and Sensitive Data

- **Dashboard filters are not access permissions.** Viewers with data source query rights can still query other scopes per source permissions.
- **Do not enable Filter from values on tokens/user identifiers** or log messages containing sensitive information.
- **Data links and URLs** can expose `service`, `trace_id`, or other parameters in browser history, access logs, and shared links. Pass only appropriate data.
- Cross-filtering does not automatically grant Loki/Tempo read access; panels/links still rely on Grafana and backend permissions.
- If the organization needs tenant/environment isolation, enforce it via **data source/backend permissions**, not merely a Default filter.

## 18. Deploying via Dashboard JSON / Provisioning

When dashboards are managed via **Git, API, provisioning, or IaC**, enabling Filter from values and adding Filter and Group by controls must be saved into the **official source configuration**. Live UI edits without updating the source can be overwritten on redeploy.

### Settings to Review

| Section | Check |
|---|---|
| **Variables / filters** | Data source UID/instance, `AdhocVariable` type or compatible representation, default filters, Group by |
| **Field overrides** | Accurate field matcher; `filterable: true` where supported by version/schema |
| **Panel queries** | Retain filtered labels/dimensions; do not drop `environment`/`cluster` |
| **Data links** | Destination dashboard UID, URL/variables/time range, encoding, and permissions |
| **Visualizations** | On the cross-filter-supported list with proper Group by requirements |
| **Datasource compatibility** | Prometheus/Loki/other sources have supporting plugins and versions |

For instance, `"kind": "AdhocVariable"` in newer schemas **does not guarantee the UI shows the label “Ad hoc filters”**: UI labels may be Filters or Filter and Group by.

**Do not hand-craft entire dashboard JSON files** from an illustrative override snippet. Configure via the target version's UI, export, review the diff, and update Git/provisioning per org workflow. After import, retest clicking to verify field matchers and controls still work.

## 19. Troubleshooting: Common Errors and Fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cannot find **Filter on this value** | Missing filter control, field not filterable, unsupported visualization/source | Check all four conditions in Section 3 |
| Table filters one row yet Time series stays unchanged | Using **Column filter** instead of cross-filter | Enable Filter from values, check dashboard control |
| Clicking Bar chart bar does not filter | X-axis field not filterable or source lacks support | Override right field and check plugin |
| Time series shows one total, no per-service series | Not grouped by dimension or query stripped labels | Enable Group by if supported; check output labels |
| Clicked series without knowing what condition was added | Not checking filter control or filtered on unexpected label | Inspect key/operator/value after click |
| After click, another panel shows **No data** | That panel lacks the filtered label or source data is empty | Query inspector, Explore, temporarily clear filter |
| Prometheus updates, Loki does not | Filter bound to Prometheus, different data source | Use variables/links or separate filter control for Loki |
| Tempo lacks cross-filtering like Time series | Traces/TraceQL not supported the same way | Open traces via data links or appropriate Explore/TraceQL |
| Group by makes panel very slow | High series cardinality | Limit labels/scope, aggregate at source |
| Filter out produces unexpected data | Conflicting filter active or missing label | Read all active filters and operators |
| Clearing filter leaves panel blank | Original query/time range/permissions/datasource issue | Explore source before blaming filter |
| Dashboard data source fails to filter as expected | Filters/All Data disabled, wrong Source panel selected | Check reference settings and source limits |
| Multiple Dashboard source panels do not filter together | Only one source panel can drive filtering at a time | Pick one primary source or redesign |
| Self-dashboard data link loses Cluster selection | Current variables omitted or mismatched names | Include all variables; verify `var-cluster` in URL |
| Self-dashboard data link loses time range | Missing `from`/`to` | Use built-in time variables, inspect real URL |
| Clicking value opens Explore instead of filtering | Panel has competing data link/action | Check link settings and interaction menu |
| Upgrade breaks old override behavior | UI/schema or plugin changes | Check version docs, export and retest |
| Dashboard works via UI edit yet breaks after deploy | Provisioning overwrote edits | Update source configuration and readback |
| Filtering by ID floods dashboard options | High-cardinality field made filterable | Limit filterable fields, use trace links instead |
| User sees production despite staging default filter | Filters are not authorization controls | Fix backend permission/tenant controls |

**Debugging order:** verify version and panel → data source → dashboard Filter control → filterable field → Group by if needed → filter key/value → post-click query → scope/time range → permissions and provisioning.

## 20. Capstone Lab: From One Table Cell to Multiple Panels

**Scenario:** You have a lab dashboard `Checkout investigation` with a Prometheus data source and three panel types: Table listing services, Time series HTTP RPS, and Time series HTTP 5xx. Optionally add Loki logs and Tempo trace links if matching data exists in the environment.

### Phase A — Verify Prerequisites

1. Record Grafana Cloud/self-managed version and actual Filter and Group by/Ad hoc filter capabilities.
2. Check Prometheus for a metric with `environment`, `cluster`, `service` labels; if example metrics are absent, use a suitable real metric.
3. In Explore, confirm `service=checkout` and `service=payment` have valid series.
4. Create a Table returning field `service` in a plugin-supported manner; check **Inspect → Data** for the real field name.
5. Create RPS and 5xx Time series for the same staging environment using proper requests/s units.

### Phase B — Enable Cross-Filtering on Table

6. Add a Filter and Group by control for the Prometheus source; set default `environment=staging` if appropriate.
7. In the Table, add a `Filter from values` field override for field `service`.
8. Save and test **Filter on this value** from the `checkout` cell.
9. Record the filter control state and confirm all three panels reflect the right scope.
10. Test **Filter out checkout**, then reset; confirm previous values return.
11. Enable standalone **Column filter** on the Table, select `checkout`, and observe the difference: Time series panels do not automatically update from column filtering alone.

### Phase C — Bar Chart and Time Series

12. If a valid Bar chart by service exists, enable Filter from values on the X-axis field and click a bar; confirm key/operator/value.
13. If Grafana/source supports Group by, enable Group by `service` and test Time series cross-filtering once the field/series is filterable.
14. Document visualization types that lack support or show no filter button; **never treat missing feature support as learner error**.
15. If Histogram or State timeline exists, test only after confirming Group by and sensible group labels.

### Phase D — Data Link Alternative

16. Create a `service` dashboard variable or use a lab dashboard with one already configured.
17. Write a panel query referencing `${service:regex}`.
18. Create a Data link on the service Table pointing back to the current dashboard, capturing `${__data.fields["service"]}` when the field exists.
19. Pass Environment/Cluster and `from`/`to`; click to confirm the destination query switches service accurately while preserving time range.
20. Explain the difference between **filter control capturing clicks** and **data links reloading the dashboard with new variables**.

### Phase E — Extensions and Diagnostics

21. If Loki exists, test a Logs panel by `service_name` or real label; explain why Prometheus filters do not automatically drive Loki.
22. If `trace_id` exists in logs, create an appropriate data link to Tempo, verifying trace existence and permissions; do not fabricate trace IDs.
23. Intentionally test a panel lacking the `service` label and observe **No data** after cross-filtering; clear the filter and compare queries in Explore.
24. Measure latency/series count before and after a filter; note that with Dashboard data source, filtering may run after source queries.
25. Save dashboard, reload, confirm controls, overrides, and links survive; if provisioned, update from the managed source.

### Acceptance Rubric

| Evidence | PASS when |
|---|---|
| Accurate classification | Distinguishes Column filter, Cross-filter, Variable, and Data link |
| Data source | States supporting plugin/instance and version |
| Filterable field | Override enables exact field and click shows filter button |
| Dashboard filter | Clicking `checkout` produces valid key/operator/value |
| Scope | Panels on same source filter properly; panels lacking labels handled clearly |
| Group by | Used only when source/visualization support it with real dimensions |
| Reset | Can clear filters and restore overview |
| Data link | Reads value from right field/label, preserves environment/time range |
| Cross-signal | Does not confuse Prometheus cross-filters with permissions or Tempo filtering |
| Performance/permissions | Does not confuse fewer UI series with security permissions or guaranteed load reduction |
| Maintainability | Works after Save/Reload/Provisioning |

### Self-Assessment Questions

1. Why is enabling Column filter on a Table insufficient to filter other Time series panels?
2. What four prerequisites does cross-filtering require across data source, filter control, visualization, and field?
3. When does Time series require Group by to select a series as a filter?
4. A Table has field `service`; which override must be enabled to allow viewers to filter from cells?
5. Clicking `checkout` makes the CPU panel show No data: does that prove the CPU service lost telemetry?
6. Why is Group by `trace_id` usually inappropriate for overview dashboards?
7. Distinguish Filter on this value from Filter out this value.
8. Does a filter control targeting Prometheus automatically filter a Loki panel? Why?
9. When should a self-dashboard Data link be chosen over cross-filtering?
10. A self-dashboard link preserves `service` yet loses time range: what is missing?
11. In a Grafana URL, what does `var-service=checkout` mean?
12. Why is `${__data.fields["service"]}` not a valid syntax for every Time series?
13. How does the Dashboard data source support filtering, and what limitation applies with multiple source panels?
14. Does clicking a Histogram bin automatically turn into LogQL `duration_ms > 500`?
15. Do dashboard filters prevent a user with source permissions from accessing production data?
16. Why should you check series count, query latency, and time range when optimizing interactivity?
17. If a dashboard is managed by provisioning, what changes must be preserved in the source configuration?

## 21. Checklist Before Production Use

1. **Clarify interaction goal:** filter one table, change dashboard filter, switch variable, or open another page.
2. **Check version and data source:** Ad hoc filters/Filters/Filter and Group by vary in UI and capabilities.
3. **Enable only on supported visualizations**; remember Group by requirements for Time series/Histogram/State timeline/Status history.
4. **Mark filterable fields intentionally:** prefer `service`, `cluster`, `route`; avoid sensitive/high-cardinality IDs.
5. **Inspect generated key/operator/value after click**; do not rely solely on seeing fewer lines on a chart.
6. **Check sibling panels on the same source:** real labels, aggregated queries, No data behavior.
7. **Separate distinct sources:** Prometheus, Loki, and Tempo need individual scopes/mappings/permissions.
8. **Preserve baseline selections:** verify `environment`, `cluster`, and time range after filtering.
9. **Provide clear reset:** viewers must see active filters and how to clear them.
10. **Use data links for other paths:** pass exact `service`/`trace_id`, preserve current variables and time range.
11. **Do not use filters as permissions:** enforce RBAC/tenant policies in the backend and limit sensitive data.
12. **Measure real cost:** query count, latency, labels/series, and cardinality after Group by or Filter out.
13. **Never mask missing telemetry:** explain No data rather than flipping it to healthy/zero.
14. **Test on actual devices:** desktop hover behaves differently from touch or TV kiosks.
15. **Save and retest:** ensure dashboard JSON/provisioning, `filterable` overrides, and data links survive deployment.

**Remember:** In Grafana, “click data to filter” is a **conditional capability**, not an automatic feature of every panel. Cross-filtering connects **selected value → dashboard filter → queries of panels on the same source**, whereas Column filter modifies only the table and Data links pass context via URL. To make interactivity truly aid incident investigation, standardize labels, choose supported visualizations, preserve time/environment, handle No data properly, and verify outcomes with real queries.

### Official References

- [Grafana — Filter and Group by controls, Cross-filtering, Dashboard data source, and panel-to-panel filtering](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/filter-group-by/).
- [Grafana — Table visualization: Column filtering and Apply filters from the table](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/).
- [Grafana — Bar chart: Apply filters from the bar chart](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/bar-chart/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Grafana — Configure data links and actions](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-data-links/).
- [Grafana — Dashboard URL variables, filters, and time range](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard-url-variables/).
- [Grafana — Add and manage variables](https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/add-template-variables/).
- [Grafana — What's new in Grafana 13.0](https://grafana.com/docs/grafana/latest/whatsnew/whats-new-in-v13/whats-new-in-v13-0/).
