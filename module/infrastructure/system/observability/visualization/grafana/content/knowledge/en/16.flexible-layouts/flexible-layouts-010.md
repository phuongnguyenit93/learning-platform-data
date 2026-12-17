# Avoiding Mistaking Hidden Content for Nonexistent Data

## Lesson Objectives

A Grafana dashboard is in use during a production on-call shift. An operator opens it on a laptop and **cannot see the logs panel** a teammate just screenshotted on a large monitor. They conclude: “Loki has no logs left.” In reality, that panel sits inside **a collapsed row**. On another panel, the HTTP 5xx curve disappeared after a user clicked its legend, even though Prometheus still returned the full series. A Table shows only three columns because a transformation stripped `trace_id`, making users think the application stopped emitting trace IDs.

All three phenomena **remove content from the screen**, yet **none proves the underlying source data does not exist**. Confusing them leads on-call responders to miss signals, investigate the wrong system, or declare “no errors” while telemetry is merely hidden.

This lesson belongs to the **Flexible Layouts** chapter in module `OBSERVABILITY_VISUALIZATION_GRAFANA`: designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

After this lesson, you can:

1. Distinguish **content not shown due to layout**, **series or fields hidden at the visualization layer**, **empty query results**, **numeric 0 data**, **null**, and **query errors**.
2. Inspect **collapsed rows**, repeating panels/rows, small screens, page scrolling, and other layout mechanisms depending on version.
3. Identify the effects of **legend interaction**, **Field overrides**, **transformations**, dashboard variables, and disabled queries.
4. Use **Inspect → Data, Query inspector, and Explore** to verify each layer instead of guessing from visuals alone.
5. Diagnose typical scenarios across Prometheus, Loki, Tempo, and SQL, including data freshness, retention, sampling, permissions, and time ranges.
6. Design on-call dashboards so intentional hiding is **easy to notice, easy to reopen**, and never conceals genuine missing telemetry.
7. Build a test checklist across screen sizes, access permissions, and variable selections.

> **Most Important Rule:** **Not visible ≠ No data ≠ Value of 0.** Before writing “No errors”, “No logs”, or “Service healthy”, determine which layer is hiding content and what the data source actually returned.

---

## 1. Six States Easily Lumped Under “No Data”

To design and troubleshoot effectively, separate at least six cases:

| State | Grafana Example | What Can Be Concluded? |
| --- | --- | --- |
| **A. Panel hidden by layout** | Panel sits inside a **collapsed row** | Panel contents have not been observed yet; infer nothing about query/data |
| **B. Data exists but is not plotted** | Series hidden via legend; field removed by Filter fields by name | Data may still exist at the query layer; verify |
| **C. Query returns valid 0** | `rate(errors_total[5m]) = 0` with real series present | Measured/estimated 0 under query conditions; does not automatically prove full system health |
| **D. Query returns empty result** | PromQL selector matches no series; Loki has no matching log lines | No **results matching this query** in current scope; does not prove source stores no data |
| **E. Missing or stale values** | Frame contains nulls; Stat picks Last (not null) from a 20-minute-old sample | Data is incomplete or stale; never treat as 0 |
| **F. Query or access permission failed** | HTTP 403, timeout, datasource unreachable, parser error | Cannot confirm data state until the error is resolved |

Operationally, A and B are **visibility issues**; C, D, and E concern **data content/completeness**; F is **source observability**. They can occur **simultaneously**.

### 1.1. A Safer Conclusions Table

| On Screen | Hasty Claim | Better-Grounded Claim |
| --- | --- | --- |
| Cannot see logs panel | “Loki has no logs” | “Haven’t confirmed yet whether the panel is currently visible in the layout” |
| Panel shows `No data` | “No incident” | “Current query returned no plottable data; need to check query/time range/source” |
| Stat shows `0` | “App is healthy” | “Measured or computed value is 0 per query; still verify telemetry and context” |
| Time series shows one curve | “Second service isn’t running” | “Check legend, filters, overrides, field identities, and raw response” |
| Table lacks trace ID column | “Tracing is disabled” | “Column may be hidden/removed by transformations or unselected by query” |
| Tempo search finds no trace | “Request never happened” | “No trace found within search scope/conditions; could be sampling/retention/ingestion” |

### 1.2. Do Not Equate “Query Succeeded” with “Data Present”

A successful HTTP response from a data source does not guarantee non-empty records or series. A query can execute **successfully yet return an empty set**; this differs from HTTP 403 or a timeout.

Conversely, a query returning samples does not guarantee **the visualization displays all of them**: transformations, field filtering, legend toggles, axes, and layout can hide portions from the screen.

---

## 2. Layered Model of Where Content Can Disappear

```mermaid
flowchart TD
  A["Application / telemetry<br/>metrics, logs, traces"] --> B["Collector / storage<br/>Prometheus, Loki, Tempo, SQL"]
  B --> C["Data source query<br/>filters, time range, permissions"]
  C --> D["Data frames / response"]
  D --> E["Transformations<br/>filter, join, rename, reduce"]
  E --> F["Field configuration / visualization<br/>hide series, legend, override, axes"]
  F --> G["Panel / row / dashboard layout<br/>collapse, repeat, viewport"]
  G --> H["Content seen by user"]

  C -.-> X["Query inspector / Explore"]
  D -.-> X
  E -.-> Y["Inspect Data / compare before-after transform"]
```

Content can drop out at any layer from C to G. **Where it disappears dictates how to fix it.**

For example, a configured Table:

- SQL query returns five columns, including `trace_id`.
- **Organize fields** or **Filter fields by name** keeps only three columns.
- The Table displays three columns.
- Users must not conclude the database holds only three columns.

Conversely, if SQL `SELECT` never fetched `trace_id`, the Table is not hiding the column: update the query/schema if permitted.

### Layer-by-Layer Diagnostic Table

| Layer | Symptom | Check | Possible Fix |
| --- | --- | --- | --- |
| Layout | Entire panel unseen | Expand rows, scroll, check dashboard edit/layout | Expand row; adjust layout |
| Repeat/variables | Expected repeated panel missing | Check variable and repeat config | Select variable/adjust repeat properly |
| Visualization | Panel present yet missing a series/field | Legend, options, overrides | Re-enable series/field |
| Transformations | Query returns data yet output lost field | Inspect Data, transformation chain | Fix filter/join/reduce |
| Query | Empty response or overly narrow query | Query inspector, Explore, labels/time | Fix query and selection |
| Source/ingestion | Query valid yet no stored data | Check scrape/ingestion/retention | Investigate pipeline and backend |
| Permission | Query denied | Error/403/tenant/data source | Fix permissions per policy; never bypass security |

---

## 3. Flexible Layouts: A Panel May Exist Yet Be Obscured

### 3.1. Expanded and Collapsed Rows

Grafana supports organizing dashboards with **rows** in many dashboard styles. A row can be **expanded** or **collapsed**.

Example dashboard:

```text
SERVICE OVERVIEW
┌──────────────────────────────────────────────────────┐
│ KPI: traffic   | KPI: 5xx ratio | KPI: p95 latency  │
└──────────────────────────────────────────────────────┘

▸ METRICS DETAIL                 ← collapsed row
▸ LOGS & TRACES                  ← collapsed row
▾ DEPLOY EVENTS                  ← expanded row
  [Deployment timeline]
```

While **LOGS & TRACES** is collapsed, panels inside may remain unseen until expanded. This **says nothing about whether Loki/Tempo hold data**.

Verification steps:

1. Scan the row list and **expand/collapse** icons.
2. Expand relevant rows before concluding a panel is missing.
3. Scroll to the row’s position after expanding; dashboard height can change.
4. Check the same dashboard in View/Edit modes if permitted.
5. If you suspect a panel was truly deleted, inspect dashboard config or managed/provisioned source rather than equating it with “collapsed row”.

**Note:** button labels, initial state on open, and whether row states persist can vary by version, share links, or dashboard type. Never state as a rule that everyone always sees the same row state.

### 3.2. Responsive Layout and Narrow Screens

A dashboard arranged nicely on a 27-inch monitor is not automatically easy to read on a laptop or small browser window.

You may see:

- Panels **wrapping/reordering** under the active layout mechanism.
- A panel sitting **far below**, requiring scrolling.
- Legends consuming most of the panel, leaving the chart too tiny to show curves.
- Long titles and labels **truncated**.
- Multi-column tables needing **horizontal scroll** or pushing columns off-screen.
- Tooltips/interactive controls placed awkwardly.

**Not seeing a panel in the top viewport does not mean the panel is gone.** Scroll the full page, check rows, and check panel sizing.

Never claim Grafana automatically arranges every panel identically on all screens. Responsiveness depends on **version, layout engine, row/grid/tab config, and visualization**.

### 3.3. Tabbed Layouts or Other Navigation Modes

Some Grafana versions, plugins, or dashboard experiences support **tabbed layouts** or extended groupings. When using tabs, content on an **unselected** tab is not currently displayed.

Distinguish:

- **Panel not rendered yet because its tab/section is inactive.**
- **Panel rendered yet returning no data.**
- **Panel absent from the dashboard.**

Instruct users on tabs only when the live UI/version actually supports them; never assume every classic Grafana dashboard has tabs.

### 3.4. Too-Small Panel Is Not No-Data Panel

When a Time series panel’s height shrinks:

- Curves and points can become hair-thin.
- Thresholds and labels overlap.
- Sparklines look flat due to autoscale.
- Legends encroach on the plot area.

To inspect: view the panel enlarged if supported, open **Explore**, or use **Inspect → Data** to read raw values. Do not rewrite queries just because a cramped chart is hard to read.

---

## 4. Repeated Panels and Repeated Rows: Content Depends on Variable Selections

Grafana supports **repeating panels/rows by dashboard variable** in supported configurations. For instance, a template panel plots p95 latency by `service`; with two selected values, two repeated panels appear.

### Example

Dashboard has:

```text
Variable service:
  [checkout-api] [payment-api]
```

Panel template:

```text
p95 latency — $service
```

When two services are selected, the dashboard renders matching panels per **Repeat by variable** config. If a user changes selections, visible panel count changes too.

### Reasons a Repeated Panel “Disappears”

1. Its value is **no longer selected** in the variable.
2. The query variable stopped returning that service in options due to filters or refresh timing.
3. Chained parent variable `environment` changed, invalidating the selected service.
4. The template panel is not configured to Repeat on the right variable.
5. The repeated row is **collapsed**.
6. Size and repeat count pushed the panel far down the page.
7. One repeated panel’s query returned empty; **the panel still exists yet has no data**.

Repeated instances do not prove telemetry exists: **panel present with empty query** and **panel not generated due to variable selection** are two different issues.

### Verification Plan

| Question | Where to Check |
| --- | --- |
| Which values does the variable have? | Dashboard variable controls/settings |
| Is the service value selected? | Dropdown, multi-value/All |
| Is Repeat by variable set right? | Panel/row repeat settings |
| Is the row holding repeats expanded? | Dashboard layout |
| Which service does each instance’s query filter? | Query inspector |
| Does the backend have series for that service? | Explore with same datasource/time range |

### Do Not Name Panels Misleadingly

If the dashboard views `service=All` and repeats panels per service, titles must indicate **each instance’s service**, never hardcoding “checkout-api”. With repeat enabled, test single, multiple, and `All` selections to ensure titles/links/variables stay accurate.

---

## 5. Legend Interaction: Series Can Hide While Queries Still Run

In a multi-line Time series panel:

- `checkout-api`.
- `payment-api`.
- `catalog-api`.

Depending on visualization/version, users can **click legends** to hide/show or isolate a series. Then:

- The chart may display only one or two curves.
- The query may still return all three series.
- Someone viewing a screenshot cannot tell other series were hidden.

This is a **display and interaction change**, not necessarily a backend filter.

### Detection

1. Inspect the legend list: look for dimmed, deselected, or marked items.
2. Try toggling series back on if supported by the UI.
3. Open **Inspect → Data** to see presented series/fields and compare against raw query results.
4. If data is absent in post-transform output, check filtering steps rather than blaming the legend.
5. When sharing incident screenshots, note clearly **which series are hidden or isolated**.

**Caution:** whether legend state persists across refresh, shared links, and sessions varies by version and visualization. Never treat clicking a legend as altering underlying data or guaranteeing others see the same state.

### Example of a Wrong Investigation

An on-call responder sees checkout-api’s p95 latency jump to 1.4 seconds and says: “Only checkout is slow; payments has no data.” Yet payment-api was hidden in the legend.

Accurate reading: **“Right now I am only viewing selected series. I haven’t confirmed yet whether other series have data.”**

---

## 6. Field Overrides, Hidden Columns, and Transformations

### 6.1. Hidden Field Does Not Mean Absent from Response

A Table’s raw query returns:

| service | error_ratio | p95_latency_seconds | trace_id |
| --- | ---: | ---: | --- |
| checkout-api | 0.038 | 0.42 | `4bf92f3577b34da6a3ce929d0e0e4736` |

The author applies **Organize fields** or **Filter fields by name** to display only:

| service | error_ratio | p95_latency_seconds |
| --- | ---: | ---: |
| checkout-api | 0.038 | 0.42 |

On the dashboard, viewers do not see `trace_id`. You cannot conclude the app stopped logging trace IDs, because **the query may still return that field**.

Depending on Table type and version, there may be **visualization-level column hiding** that leaves query data untouched. Conversely, a field-filtering transformation can **strip the field from frames passed downstream**. These two mechanisms differ and can affect data links.

### 6.2. Transformations to Watch

| Transformation | What It Can Change | Debugging Risk |
| --- | --- | --- |
| **Filter fields by name** | Drops fields by name/regex | Columns/series vanish from output |
| **Organize fields by name** | Reorders, renames, or hides fields per version | Viewers think source omitted the field |
| **Filter data by values** | Drops rows/samples failing criteria | Series remains with zero points |
| **Reduce** | Collapses time series into one summary value | Loses timeline, leaves single number |
| **Join by field / Merge** | Combines frames, alters rows/keys and field names | Rows or values mismatch due to join keys/nulls |
| **Labels to fields / Series to rows** | Reshapes data structure | Field identity or types change |
| **Convert field type** | Converts number ↔ string/time when valid | Visualization fails to plot numeric field |
| **Rename by regex** | Renames fields | Field overrides or data links stop matching |

Available transformations and exact behavior depend on Grafana version/plugins. When debugging, inspect **step order**: filtering before joining can yield different output than filtering after joining.

### 6.3. Separating Raw Response from Transformed Data

Key point: **Inspect → Data may show post-transformation data frames** or offer a toggle to apply/bypass transformations depending on version. Never automatically label every table in Inspect Data as raw data-source output.

A more reliable workflow:

1. **Query inspector:** inspect data source request/response, query mode, errors, and timing.
2. **Inspect → Data:** view frames/fields using available toggles; if UI allows disabling/enabling transformations, compare both.
3. **Transformations editor:** temporarily toggle off suspect transformations and check previews.
4. **Explore:** run the equivalent query with identical variables/time range against the source, checking the interpolated query.
5. If the response contains the field while final output omits it, the cause lies in **transformations/visualization**, not lost backend data.

### 6.4. Disabled Query Differs from Legend-Hidden Series

In Grafana’s query editor, you may be able to **hide/disable a query** depending on version/visualization.

If query B is disabled:

- The backend may **not even be asked to execute query B** in that panel.
- Series B not appearing **does not mean** the backend lacks that series.
- Check A/B/C query states and actual requests in Query inspector.

Do not confuse this with clicking a legend. **Legend hide** is normally a display toggle on a series already present in results; **disabling a query** prevents the panel from fetching that query’s results at all.

### 6.5. Boundary Between “Hidden” and “Removed”

If a field is **hidden in the UI** yet remains in query data, you can re-enable it in display settings. If a transformation **drops a field from output**, downstream steps may no longer reference it. If a query **never SELECTs** the field, it never entered the data frame. If an exporter **never emits the metric**, the issue lies in instrumentation/ingestion.

Ask: **“At which step in the pipeline did the field last exist?”** This cuts debugging time sharply.

---

## 7. Types of “Empty” Inside a Panel

### 7.1. Panel `No data`

A panel shows `No data` when current results contain no usable data frames/series for the visualization. That message **does not prove** data is absent at the source at all times and under all filters.

Common causes:

- No samples in the time range.
- `service`, `environment`, or `region` variable mismatches labels.
- Range/Instant query mode unsuitable for the goal.
- Aggregation/filter/transform dropped everything.
- Metrics appear only after an event occurs.
- Data arrived late or passed retention.
- Different permissions/tenant or data source than a colleague’s.
- Data source returned a format incompatible with the visualization.

### 7.2. Value `0`

`0` can be a valid measurement. For example:

- Queue depth = 0: zero items waiting **according to observed source samples**.
- Error rate = 0: zero errors recorded in the window, **assuming exporter and series set are complete**.
- `up=0`: Prometheus scrape target failed—not “zero requests”.

Some queries replace empty results with 0; in that case **fallback 0** differs from 0 measured from real samples. When using fallbacks, dashboards must document the assumption so telemetry outages never look “OK”.

### 7.3. `null` and NaN

A Table row may show `error_ratio=null` when the denominator is 0. This state differs from a 0% ratio.

Calculations can also return NaN/Inf when data/logic is invalid. Special values need dedicated handling via queries, Value mappings, or No value options depending on panel type—**never default them to 0**.

### 7.4. Stale Data Still Displayed

A Stat using **Last (not null)** retains the last valid value in the returned window even when that sample is old. Viewers see a number and assume telemetry is fresh while the scraper has stopped.

Check the **latest timestamp** and consider adding a freshness metric. Stale values differ from both “No data” and “fresh samples arriving”.

### 7.5. Successful Query with Zero Matches

A Loki query searching `"timeout"` returning zero lines over 5 minutes **only proves no lines matched that exact selector/filter/time range**; it does not prove the app emits no logs, has no errors, or is down.

Similarly, a Prometheus query for a specific metric/label returning an empty vector does not prove a service is stopped. Separate filter bugs, instrumentation, ingestion, retention, and genuine absence of data.

---

## 8. Systematic Diagnostic Workflow

Whenever hearing “the panel disappeared” or “there’s no data”, follow the same order from cheapest to deepest check.

```mermaid
flowchart TD
  A["Expected info not seen"] --> B{"Is panel visible<br/>in layout?"}
  B -- "No" --> C["Check collapsed row, tab,<br/>scroll, responsive, repeat variable"]
  C --> D{"Found panel?"}
  D -- "Yes" --> E["Inspect panel / config"]
  D -- "No" --> Z["Check dashboard/version/permissions;<br/>do not blame data source yet"]
  B -- "Yes" --> E
  E --> F{"Missing one field<br/>or series?"}
  F -- "Yes" --> G["Legend, field overrides,<br/>transformations, disabled query"]
  F -- "No, panel No data" --> H["Query inspector / Explore"]
  G --> H
  H --> I{"Query error?"}
  I -- "Yes" --> J["Analyze error, permissions, datasource,<br/>timeout, query syntax"]
  I -- "No" --> K{"Response has samples/rows?"}
  K -- "Yes" --> L["Compare post-transform frames,<br/>field types, labels, axes"]
  K -- "No" --> M["Check from/to, variables, selectors,<br/>retention, scrape/ingestion, tenant"]
  L --> N["Confirm 0/null/stale/hidden<br/>and record evidence-backed finding"]
  M --> N
```

### Step 1 — Lock Down Reproducible Context

Before changing anything:

- Dashboard UID/link and dashboard version if available.
- Viewing user/permissions (never record passwords/tokens).
- **Relative vs. absolute** time range, timezone, and refresh interval.
- Values of `environment`, `service`, `region`, and chained variables.
- Data source UID/tenant/org.
- Panel title, panel ID, or row location path.
- Screen size, browser zoom, and row collapse state.

If those conditions differ, two people can see different dashboards while both screenshots are “accurate” for their respective contexts.

### Step 2 — Check Layout Before Checking Backend

- Scroll the dashboard and look for collapsed rows.
- Expand relevant sections.
- Confirm repeated panels have matching variable values.
- Try viewing the panel larger.
- Check for other tabs/sections in the active UI.
- Distinguish **deleted/unprovisioned panel** from a panel merely outside the current viewport.

### Step 3 — Check Panel Display Options

- Is the legend hiding/isolating series?
- Is Query A/B/C disabled?
- Does the Table have hidden columns?
- Are Field overrides or transformations filtering fields/rows?
- Do Display names/aliases make two series share the same name?
- Are Hard Min/Max bounds clipping points outside the axis?
- Do No value/Value mappings make null look like 0?

### Step 4 — Check Data Before/After Transformations

Inspect Data, Query inspector, and transform editor; record:

- How many frames/rows/series exist?
- Which fields exist and with what data types?
- What is the latest timestamp?
- What are the actual series labels/service/region?
- Is it 0, null, or missing series?
- Which transformation step dropped the field/row?

### Step 5 — Run Equivalent Query in Explore

Use the same source, interval, time range, and labels. Watch out: copying a query to Explore can change Instant/Range mode, step, or macros, yielding different results than the panel. Compare the interpolated query from Query inspector, not just template strings with variables.

### Step 6 — Conclude at Evidence Level

A sound conclusion:

> “The logs panel exists inside the LOGS & TRACES row, which was collapsed. After expanding it, the Loki query returned 128 lines over the same 15 minutes. There is no evidence Loki lost logs from the initial observation.”

An insufficiently supported claim:

> “No logs visible, so the service definitely stopped logging.”

---

## 9. Prometheus Examples: 0, Missing, and Hidden Series

### 9.1. HTTP Error Query

Suppose the app exports counter `http_requests_total` with labels `service`, `environment`, `status`.

PromQL:

```promql
sum by (service) (
  rate(
    http_requests_total{
      environment="prod",
      service=~"checkout-api|payment-api",
      status=~"5.."
    }[5m]
  )
)
```

Expected output is one or more series representing **HTTP 5xx requests/second** by service.

Scenario:

- `checkout-api` has a series at `0.4` req/s.
- `payment-api` has a series at `0` req/s.
- `catalog-api` is not in the selector, so **no series was requested**.

If the user sees only `checkout-api`:

1. Check if the legend is hiding `payment-api`.
2. Check if Query inspector returned the `payment-api` series.
3. Check if transformations filtered out `payment-api`.
4. If absent raw, check labels/metric availability/time range.
5. Never conclude “payment-api does not exist” just because the panel plots only `checkout-api`.

### 9.2. Service That Never Emitted an Error Counter

Some instrumentation initializes `errors_total` **only after the first error**. Before any error happens, a selector query for that metric returns an empty vector, **not a zero-valued series**.

This is an instrumentation/dashboard design issue:

- Know whether exporters zero-initialize metrics.
- Never treat an empty vector as definitive proof of “zero errors”.
- If you need a “0 errors” reading, verify telemetry and numerator/counter presence.
- Fallback `or vector(0)` makes the panel show 0 when no series exists; that is a **missing-data handling choice** carrying the risk of masking ingestion or selector failures.

Illustrative fallback example:

```promql
sum(rate(http_requests_total{
  service="checkout-api",status=~"5.."
}[5m]))
or vector(0)
```

**Do not use as a safe default across all dashboards.** This expression can produce 0 even when the metric does not exist or the query mismatches; pair it with separate scrape/traffic/telemetry checks. It can also drop result labels when the fallback branch triggers, breaking legends/data links identifying the service.

### 9.3. What Does `up` Help With, and What Not?

```promql
up{job="checkout-api"}
```

- `up=1`: Prometheus scrape succeeded.
- `up=0`: scrape failed.
- No `up` series: target may be undiscovered, excluded by selector, outside lookback, or missing data.

`up=1` **does not prove the application handles requests successfully**. Nor can you infer every expected target still exists from an `up` query returning a few series.

### 9.4. Attempting to Detect Missing Series

```promql
absent(up{job="checkout-api"})
```

This returns a vector with value 1 when **no series matches** the selector, yet **does not list every expected instance**. Knowing a specific instance vanished requires expected inventory or per-instance selectors.

Some presence-in-window queries use `present_over_time` if supported by your Prometheus version and appropriate for the goal, though interpretation still depends on window and series labels. Never use a “missing=healthy” formula to silence telemetry-loss alerts.

### 9.5. Axis Bounds Can Hide Spikes

Suppose actual p95 latency spikes to 1.5 seconds, while the Time series panel uses **Hard Max=1.0 seconds**. Points above the bound can get clipped; viewers think p95 never exceeded 1 second.

This is **axis clipping**, not the query deleting peaks. Inspect raw data, Field overrides, hard/soft axis bounds, and transformations. On incident-investigation dashboards, avoid clipping critical extremes without clear visual indicators.

---

## 10. Loki Examples: Not Seeing Logs in a Panel Does Not Prove Lost Logs

### 10.1. Query Logs with Valid Source and Scope

A Loki query:

```logql
{environment="prod",service="checkout-api"} |= "timeout"
```

Returning zero lines over 15 minutes has at least these possibilities:

- No logs contained `"timeout"` within the selector/time range.
- The service logs failures as `connection deadline exceeded` or in another field.
- Label `service` differs from actual label names in Loki.
- Logs arrived late, were dropped, rate-limited, or passed retention.
- Panel/query targets another tenant/data source.
- Overly narrow filter or time range shifted by timezone/event timestamps.

**Never conclude the application has no errors solely from an empty `"timeout"` query.**

### 10.2. LogQL Metric Query Is Not a Raw Log Panel

Logs can be turned into a numeric series:

```logql
sum by (service) (
  count_over_time(
    {environment="prod",service="checkout-api"} |= "timeout" [5m]
  )
)
```

The output is **log lines matching the condition within a 5-minute window** at each evaluation timestamp—not failed HTTP request count.

When seeing 0 or an empty series:

1. Open Explore/Logs to inspect raw lines.
2. Verify matching time range and selector.
3. Distinguish “no matching lines” from “no stream”.
4. Check ingestion/log pipeline if the source normally emits heartbeats/regular logs.
5. Never turn No data into “0 timeout logs” before confirming the source is still active.

### 10.3. Hidden Data in a Logs Table

A Table might extract JSON log fields:

```json
{
  "service": "checkout-api",
  "level": "error",
  "message": "payment timeout",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

After a transformation keeps only `service`, `level`, `message`, the `trace_id` column disappears. If a Tempo data link relies on `trace_id`, the link can break or lose context. Keep fields needed for links or provide drill-down to the full record, per version/panel capabilities.

Hiding `trace_id` from the UI **does not secure raw logs against users**; data source permissions and sensitive-data handling policies must enforce protection.

---

## 11. Tempo Examples: Not Seeing Traces Differs from Nonexistent Requests

Tempo stores **tracing** data collected via instrumentation/sampling/collectors. A request may or may not have a complete trace in the backend depending on sampling and pipeline health.

### 11.1. Common Reasons a Trace Is Not Found

- App lacks instrumentation or fails to propagate trace context.
- Sampling did not select that request.
- Collector/OTLP export failed or queued/dropped.
- New trace not yet ingested/indexed/searchable.
- Trace passed retention.
- Wrong time range, service name, tenant, or TraceQL expression.
- User lacks permission for datasource/tenant.
- Trace ID link truncated/mis-encoded or copied from another log row.

**Not finding a trace in Tempo does not prove the request never happened.** It only shows the search source currently returns no trace matching the request.

### 11.2. Distinguish Hidden UI from Missing Trace

If a dashboard has a collapsed **Traces** panel/row, expand it first. If it has a link to Tempo:

1. Open the link and verify URL/trace ID passed accurately.
2. Check tenant/datasource and time range.
3. If Tempo reports not found, investigate sampling/ingestion/retention.
4. Cross-check logs with trace IDs or exemplars if available.
5. Never treat a broken UI link as proof the tracing exporter failed.

### 11.3. Trace-to-Metrics and Metrics-to-Traces

A metrics panel can display exemplars or data links to traces when telemetry and Grafana are configured accordingly. Exemplars **not appearing on a chart** can stem from query/range, exemplar storage, sampling, UI options, or missing data—never equate it with “no traces exist”.

In root-cause analysis, one slow trace is evidence for **that trace alone**; it does not prove all requests are equally slow or determine service-wide p95. Use metrics to quantify trends, logs to understand events, and traces to inspect instrumented request paths.

---

## 12. SQL Examples: COUNT = 0 Differs from GROUP BY Returning Zero Rows

A reporting SQL source has table `incident_events`:

| occurred_at | service | severity |
| --- | --- | --- |
| 10:00 | checkout-api | warning |
| 10:02 | checkout-api | info |
| 10:05 | payment-api | error |

To count errors for `checkout-api` in the time range:

```sql
SELECT COUNT(*) AS error_events
FROM incident_events
WHERE $__timeFilter(occurred_at)
  AND service = 'checkout-api'
  AND severity = 'error';
```

In many common SQL engines (e.g., PostgreSQL), `COUNT(*)` without `GROUP BY` returns **one row with count 0** when no records match.

Meanwhile, this query:

```sql
SELECT service, COUNT(*) AS error_events
FROM incident_events
WHERE $__timeFilter(occurred_at)
  AND severity = 'error'
GROUP BY service
ORDER BY error_events DESC;
```

returns **zero rows** if no error records exist. These two outputs differ at the SQL layer before Grafana even chooses a visualization.

### Lesson

- **One row with 0:** query returned count 0 over the queried scope.
- **Zero rows:** grouping query formed no groups.
- **Row dropped by Filter data by values:** query returned the row, but the transform removed it from output.
- **Column hidden by Organize fields:** query included the column, but visualization hides it.

To show expected services with count 0, use a **services inventory/catalog table**—for example `LEFT JOIN` against standard services—with an explicit policy for coalescing nulls/zeros. Never rely solely on a UI mapping to conjure nonexistent rows.

### Source Data Caution

A `COUNT(*)=0` in the database does not prove the log pipeline works or all events were ingested. It only reflects **existing rows matching query conditions**. For batched/late-arriving data, check update timestamps and completeness of the reporting system.

---

## 13. Variables Can Make Content Vanish Without Any Error

A dashboard has:

- `environment`: prod/staging.
- `service`: checkout-api/payment-api.
- `region`: ap-southeast-1/eu-west-1.
- `route`: route templates per service.

Query:

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"${environment:regex}",
    service=~"${service:regex}",
    region=~"${region:regex}"
  }[$__rate_interval])
)
```

If a user picks a region lacking matching metrics, the query returns empty. Yet that does not prove the service has zero overall traffic: **the active filter may simply be too narrow or use the wrong label**.

### 13.1. Chained Variables

When `service` changes, the `route` list can change. If `route` retains an invalid old value, panels can turn `No data` together.

Check:

1. Which options does the variable query return?
2. Is the current value inside those options?
3. Does the variable refresh when parent variable/time range changes?
4. Are Multi-value/`All` formatted properly in selectors?
5. If a title shows text while queries use value, do they align semantically?
6. What is the real interpolated expression shown in Query inspector?

### 13.2. All Does Not Always Mean “All Data”

`All` can be a **Custom all value** or a list of choices. If a query variable only lists services currently emitting metrics, a service that lost telemetry **drops out of the All list**.

Therefore, a variable populated from live telemetry **is not a reliable inventory for spotting missing services**. Cross-check expected services from deployment/service catalogs when the goal is detecting lost telemetry.

### 13.3. Repeating Panels and Filters Sharing One Variable

When `service` both drives repeated panels and filters PromQL selectors, verify:

- Each repeated copy binds the right service.
- Each copy’s query genuinely interpolates that service.
- Titles and data links preserve the right service/region.
- Did repeated count change due to selection or underlying query data?
- Is a `No data` repeated panel being mistaken for a nonexistent repeated panel?

Separate two questions: **“Does a panel exist for this service?”** and **“Does that panel have series?”**.

---

## 14. Access Permissions and Related Errors

One user not seeing a panel/field that another sees can happen because:

- Viewing different dashboard UIDs or revisions.
- Different dashboard/folder permissions.
- Different data source/tenant access.
- Provisioned/deployed dashboard out of sync.
- A visualization plugin not installed or failing to load.
- Browser/extension or network policy blocking requests.
- Different row states or variable selections.

Still, **Grafana does not automatically hide individual panels by permission just because you expect it to**. Permission granularity depends on edition/config/plugins; never assume an unseen panel is definitely caused by RBAC.

### 14.1. A 403 Query Error Is Not No Data

When Query inspector returns **403 Forbidden**, the issue is **no permission to execute the query or read the source**, not “the source has zero rows”.

How to handle:

- Check org/tenant/datasource and permissions via proper process.
- Never attempt to bypass permissions with alternate URLs or `environment` variables.
- Send error details and access requests to the system owner.
- Never record “0 errors” when the query was denied.

### 14.2. Hiding Columns Does Not Protect Data

A Field override or transformation hiding a Table column **does not replace backend security**. Users may have other routes to query the data source, or sensitive data may still sit inside network responses. Read/query permissions and data-handling policies must be enforced at the proper layers.

### 14.3. Plugin/Visualization Errors

A broken visualization plugin can leave a panel blank or showing an error even while the data source returns data. Check panel errors/console using org-approved tools, verify plugin versions, and test an equivalent standard visualization with the same query if available. Never replace real queries with fake data just to mask rendering errors.

---

## 15. Designing Dashboards So Users Spot Hidden Content

Good diagnosis is not enough; authors should **minimize confusion right at design time**.

### 15.1. Use Meaningful Row Headings

Good names:

- `HTTP traffic & errors`.
- `Latency by route`.
- `Logs — Loki (expand to inspect)`.
- `Traces — Tempo / exemplar links`.
- `Deployment events`.

Weak names like `More`, `Other`, `Details 2` leave users unsure what content they are skipping.

A collapsed row is understood as **existing content currently closed** when its title and instructions are explicit.

### 15.2. Separate Overview and Investigation Detail

A practical layout:

```text
OVERVIEW — always scannable
  [Traffic] [HTTP 5xx] [p95 latency] [Scrape status]

METRICS DETAILS — expand to investigate
  [Error ratio per route] [Latency p95 per region]

LOGS & TRACES — expand to investigate
  [Loki logs] [Trace links / examples]

DATA QUALITY — visible during incident
  [Last sample age] [Missing targets] [Collector errors]
```

Place **data quality indicators** somewhere prominent—never bury all freshness/No Data checks inside a rarely opened row. If KPIs show 0 while telemetry is broken, on-call responders must see that signal.

### 15.3. Label “Hidden by Design” Explicitly

When intentionally using Filter fields or Top N:

- Title: `Top 10 routes by 5xx/s`, not `All routes`.
- Description: “Shows only the top 10 routes in the selected time range; open the Table to inspect remaining routes.”
- If a panel uses transformations to hide metadata columns, provide a link to a **detail table** for investigation.
- If a row holds vital data, name it clearly and avoid leaving it collapsed by default in urgent workflows where responders need immediate visibility.

### 15.4. Never Use “No Data” as a Healthy State

Setting `No value = Healthy` or mass-applying fallback 0 masks source failures. Good design separates:

1. **Business metrics:** 0 errors, low p95...
2. **Telemetry health:** scrape OK, collector running, sample age.
3. **Expected services/targets:** inventory, completeness.

If any layer above becomes unreliable, the dashboard must warn users that evaluation confidence has degraded.

### 15.5. Support Drill-Down

When an overview panel is bounded by Top N or compact layout:

- Provide a **Dashboard link / Panel link** to a detail page.
- Provide a **Data link** carrying clicked service/route/region when needed.
- Pass the right **time range** and dashboard variables.
- Test links with variable = `All`, multi-select, and when series labels are absent.
- Ensure opening Loki/Tempo does not land on an empty screen due to missing time range or trace ID.

---

## 16. Testing Layouts Before Publishing

A dashboard that looks “right” on its author’s machine can mislead on another setup. Test systematically.

| Scenario | What to Do | Expectation |
|---|---|---|
| Wide monitor | Open dashboard with all rows | Panels and legends readable |
| Narrow laptop | Shrink window, scroll vertically/horizontally | Off-viewport panel not mistaken for deleted |
| Row collapsed | Collapse LOGS & TRACES row | Clear indicator that content lives inside |
| Row expanded | Expand row, refresh | Panels render cleanly without config errors |
| Single variable value | `service=checkout-api` | Repeated panel and query match |
| Multi-select/All | Select 2 services/All | Repeated count and legends accurate |
| Legend series hidden | Temporarily hide payment-api | Easy to restore and not mistaken for missing data |
| Field hidden | Hide `trace_id` column | Raw data and data links verified |
| No data | Pick filter with no metrics | Never defaults to “Healthy” |
| Missing target | Drop an `up` series | Inventory/target health check exists |
| Backend error | Data source timeout/403 | Never concluded as 0 or “no errors” |
| High cardinality | 100 routes | Top N/Table and layout stay usable |
| Stale sample | Old last sample | Freshness reflects staleness |
| Dark/light themes | Toggle themes if supported | “No data” text, legends, and controls legible |
| Read-only role | Open with viewer permissions | Links, panels, and errors explainable |
| Provisioned revision | Import JSON to staging | Rows, repeat settings, and field configs intact |

**Testing once inside the panel editor is not enough.** Test the final dashboard under the exact conditions operators face.

---

## 17. Case Study 1 — “Loki Lost Logs” While the Row Was Collapsed

### Context

At 14:10, the on-call engineer reports: “Checkout Overview shows no error logs. Looks like the Loki pipeline is down.”

The dashboard has:

- Always-visible KPI row.
- `Metrics detail` row.
- `Logs & traces` row.
- Variables `environment=prod`, `service=checkout-api`.
- Time range Last 30 minutes.

### Verification Sequence

1. Record dashboard UID, variables, time range, and reporter.
2. Locate the `Logs & traces` row in the layout.
3. Spot the row icon in **collapsed** state.
4. Expand the row and see the Loki Logs panel.
5. Open Query inspector: query filters `prod` and `checkout-api`.
6. Open Explore with matching source/time range; see corresponding log lines.
7. Check whether the log panel has a line limit or specific search filter.
8. Conclude: **panel was hidden by layout**, no evidence Loki failed.

### Dashboard Improvements

- Rename the row to `Logs & traces — expand to investigate`.
- Place a link from the 5xx KPI to the logs dashboard in the overview area.
- Add a collector health indicator if the team needs to detect real log loss.
- Document instructions in the description or brief runbook.

**Takeaway:** spotting a collapsed row is faster than rewriting Loki queries or restarting collectors; never fix the system when the issue is view state.

---

## 18. Case Study 2 — `payment-api` Series Hidden in the Legend

### Context

Time series `HTTP 5xx by service` plots checkout, payments, and catalog. A user accidentally interacts with the legend to keep only checkout. During the shift they report: “Payments has no HTTP 5xx because no line shows up.”

### Diagnostic Practice

1. Confirm the panel is visible and query has no error.
2. Check the legend: other series are dimmed/hidden.
3. Re-enable them using the UI’s supported toggle.
4. Open Inspect/Query inspector to view raw series.
5. Run the query in Explore for the same time range.
6. If `payment-api` exists in raw data, record it as **display-hidden**, not missing data.
7. If absent raw, investigate labels, variable selections, and telemetry.

### Query Suggestion

```promql
sum by (service) (
  rate(http_requests_total{
    environment="prod",
    service=~"checkout-api|payment-api|catalog-api",
    status=~"5.."
  }[5m])
)
```

Panel title must clarify that the query measures **5xx requests/s**, not automatically `%` error ratio.

### Lesson

A hidden curve only reflects **display state**. Never write “0 errors” in an incident report merely because a curve was not drawn.

---

## 19. Case Study 3 — Trace IDs “Vanished” Due to Transformation

### Context

A Table from Loki JSON logs used to include a `trace_id` column. After someone “cleaned up the UI”, the table shows only:

| time | service | message |
| --- | --- | --- |
| 14:12:03 | checkout-api | payment timeout |

On-call concludes: “The app stopped propagating trace context.”

### Investigation

1. Query inspector confirms Loki still returns JSON logs containing `trace_id`.
2. Inspect Data/transform editor reveals **Organize fields** hid the field or Filter fields by name stripped it from output.
3. Adjust transformations per dashboard policy.
4. To keep Tempo links working, ensure `trace_id` remains available where data links are evaluated.
5. Click the link to Tempo and verify whether the trace can be found.
6. If the trace is missing, investigate sampling/retention/tenant; **that is a separate issue** from the hidden column.

### Lesson

Table configuration controls only **how much info is displayed**. A field missing from the screen does not prove it is absent from logs or the ingestion pipeline.

---

## 20. Case Study 4 — Repeated Panels Missing One Service

### Context

A dashboard repeats a `p95 latency` panel by variable `service`. In staging, the variable returns `checkout-api` and `payment-api`. In prod, the responder sees only `checkout-api` and concludes `payment-api` lost its metrics.

### Analysis

Possible causes:

- Only `checkout-api` is selected in the variable.
- The service-list query variable returns only services with active telemetry; `payment-api` dropped out of options.
- Chained variable `region` filtered out `payment-api`.
- The repeated `payment-api` panel sits inside a collapsed row or far down the page.
- Template panel lacks proper repeat config.
- `payment-api` panel exists, yet its query returns No data.

### Workflow

1. Check `service` variable in prod, both options and selected values.
2. Check repeat config and layout/rows.
3. Look for the `payment-api` panel; if present, inspect its query.
4. If absent from variable options, check the service inventory—never use active metrics lists as proof a service does not exist.
5. Verify `payment-api` exporter, scrape, and labels in Explore/Prometheus.
6. Record clearly: **“Panel not generated by selection”** vs. **“Panel exists with empty query”**.

---

## 21. Case Study 5 — Fake Zero Caused by Fallback

### Context

A dashboard displays `HTTP 5xx = 0 req/s` even when Prometheus stops receiving metrics from `checkout-api`. The query is:

```promql
sum(rate(http_requests_total{
  service="checkout-api",status=~"5.."
}[5m])) or vector(0)
```

### Risk

When no matching series exists, `vector(0)` makes the dashboard show 0, looking error-free. Yet **missing telemetry is not a measurement of zero error rate**.

### How to Improve

- Keep the error KPI formula clean with guidance for empty vectors.
- Add a separate panel for **scrape status/target availability**.
- Compare expected services/targets against active series when detecting missing targets is required.
- If a product requirement forces zero-fallback, document it precisely and maintain a separate missing-data alert.
- Test a live series-drop case to ensure the dashboard does not mask outages.

### Lesson

A **fallback zero** is a query design choice, not evidence the source observed 0 errors. This is a prime example of nonexistent data **masquerading as valid data**.

---

## 22. Common Issues and Quick Fixes Table

| Symptom | Possible Cause | Priority Action |
| --- | --- | --- |
| Teammate sees panel, you do not | Collapsed row, different viewport, different URL/dashboard | Expand row, scroll, compare dashboard UID |
| Repeated panel missing | Variable unselected, repeat config, collapsed row | Check variables and Repeat by variable |
| Chart shows only one series | Legend hides other series | Check legend and Query inspector |
| Table missing column | Field overrides, Organize/Filter fields | Compare query response with transformation output |
| Chart shows No data | Filter/time/query/transform or source lacks series | Query inspector + Explore |
| Stat shows 0 despite broken scraper | `or vector(0)` fallback query | Inspect query and scrape health |
| Row expanded yet panel tiny | Low layout height, legend crowding chart | Enlarge panel / inspect data |
| Series peaks clipped | Hard Max too low | Inspect raw values and axis bounds |
| Series lost after picking `All` | Regex/variables/cardinality/query mode | Inspect interpolated query |
| Table empty after transformation | Filter conditions drop all rows | Temporarily toggle transform off to compare |
| Query fails with 403 | Permissions/tenant/datasource | Resolve permissions per policy |
| “plugin unavailable” error | Visualization plugin broken | Check plugin/version |
| Tempo shows no trace | Sampling/retention/time range/link | Check trace ID, source, timing |
| Loki shows no `"timeout"` | Narrow selector/filter or ingestion | Search raw logs by service first |
| SQL GROUP BY returns zero rows | No matching groups | Distinguish from `COUNT(*)=0` |
| Metric shows stale sample | Last not null/retention/lookback | Check last timestamp and freshness |
| Section lost after dashboard import | Different JSON/layout/provisioning version | Compare dashboard revisions, review rows/panels |
| Neither data nor error shown | Layout or client/renderer issue | Check panel presence, Query inspector, and UI |

---

## 23. Guided Practice Exercises

### Practice A — Finding an Obscured Panel

**Setup:** Create a dashboard with two rows where `Logs & traces` contains a LogQL panel for `checkout-api`. Collapse that row if supported by the UI.

**Tasks:**

1. Screenshot the state showing only the row header and not the log panel.
2. Expand the row.
3. Confirm the panel has the right data source and LogQL.
4. Run the same query in Explore.
5. Write a statement distinguishing **hidden by row** from **query has no logs**.

**Expected Outcome:** Learner never claims Loki is empty just because a panel sits behind an unexpanded row.

### Practice B — Hiding a Series via Legend

**Setup:** Time series with at least two service metric series:

```promql
sum by (service) (
  rate(http_requests_total{
    service=~"checkout-api|payment-api"
  }[5m])
)
```

**Tasks:**

1. Record series count from Inspect/Explore.
2. Use the legend to temporarily hide one curve if supported by the visualization.
3. Note what changed on screen.
4. Re-enable the series and compare raw responses.
5. Conclude whether the query was altered.

**Expected Outcome:** Understand display choices are not missing telemetry.

### Practice C — Filtering and Restoring a Column

**Setup:** Table with fields `service`, `error_ratio`, `trace_id` from query/log data.

**Tasks:**

1. Open Inspect Data and note the schema.
2. Configure a transformation/field hide to temporarily drop `trace_id`.
3. Compare output with query response.
4. Restore the field per UI/version.
5. Confirm Tempo data links still work.

**Expected Outcome:** Recognize the column vanished at the **transformation/visualization** layer, not upstream instrumentation.

### Practice D — 0, null, empty, error

Create a Table or panel group with hypothetical inputs:

| Test | Input Shape | Outcome to Distinguish |
| --- | --- | --- |
| `zero` | numeric 0 | Valid value equal to 0 |
| `null` | row with null field | Missing value |
| `empty` | query returns no rows | Empty result set |
| `error` | datasource/query error | Unable to read result |
| `stale` | old last sample | Value no longer fresh |
| `hidden` | intentionally hidden field | Data exists but is undisplayed |

Task: assign meaningful labels without calling all six `0` or “Healthy”.

### Practice E — Repeating Panels and Service Variable

1. Create variable `service` from a controlled list.
2. Create an `up` or p95 panel by service.
3. Enable repeat if supported by UI.
4. Test one service, two services, and `All`.
5. Record actually displayed panel counts and series counts inside each panel.
6. Test a service selection with no telemetry; compare panel presence vs. No data.
7. Move a repeated panel inside a collapsed row if layout supports it and observe differences.

**Expected Outcome:** Separate **layout dynamics** from **data state**.

---

## 24. Self-Check Exercises

### Question 1 — Collapsed Row

A dashboard has a collapsed `Logs & traces` row. A viewer cannot see the Loki panel and says “no logs today”.

**Question:** What has actually been proven? What should be done first?

### Question 2 — Legend

A Time series query returns three services. A user sees only `checkout-api` because they toggled the other two off in the legend.

**Question:** Is there enough evidence to say `payment-api` has no data?

### Question 3 — Value Equal to 0

Prometheus returns `error_rate=0` and `up=1` for an instance.

**Question:** Can we conclude the entire application has zero errors and is completely healthy?

### Question 4 — Empty Query

PromQL selector `service="checkout-api",region="eu-west-1"` returns an empty vector. The on-call responder thinks `checkout-api` is down.

**Question:** Which possibilities must be checked?

### Question 5 — Fallback

A query uses `sum(rate(errors_total[5m])) or vector(0)`.

**Question:** Why can showing 0 on the dashboard be unsafe?

### Question 6 — Table Missing a Field

A JSON logs query includes `trace_id`, yet the Table uses Filter fields by name keeping only `time` and `message`.

**Question:** Is tracing necessarily disabled? At which layer does the cause sit?

### Question 7 — Repeated Panel

A dashboard repeats panels by variable `service`; currently only `checkout-api` is selected.

**Question:** What does the absence of a `payment-api` panel prove?

### Question 8 — Null and No Data

One SQL query returns a row `error_ratio=null` due to a zero denominator; another `GROUP BY` query returns zero rows.

**Question:** Should both be displayed as 0% errors?

### Question 9 — Query Error

Query inspector reports `403 Forbidden` while the panel appears blank.

**Question:** Can you infer the source holds no data? What must you do?

### Question 10 — Data Freshness

A Stat displays `queue_depth=0` from the last sample at 10:00, while current time is 10:30.

**Question:** Can we report “queue is empty right now”?

### Question 11 — Tempo

A trace ID in a log cannot be found in Tempo, even though the log carries a request timestamp.

**Question:** What conditions could prevent finding the trace even though the request occurred?

### Question 12 — Responsive Layout

Two people open the same dashboard; one sees `Deployment events` at the top, while the other has to scroll far down.

**Question:** Does this necessarily mean a panel was lost?

### Question 13 — Transformations

Query inspector returns 12 series, yet panel output drops to 3 series after Filter data by values.

**Question:** What is the accurate conclusion? How do you verify it?

### Question 14 — Top N

A panel displays only Top 10 routes by error count, and a viewer concludes “the whole service has exactly 10 routes”.

**Question:** How should title/description and drill-down design be fixed?

### Question 15 — Inventory

Dashboard variable `service` is populated from currently present metrics. When a service loses scraping, it disappears from the `All` list.

**Question:** Why is this a risk for monitoring dashboards?

### Question 16 — Logs Metric Query

LogQL `count_over_time(... |= "timeout" [5m])` returns no series.

**Question:** Can we report “zero HTTP errors”? Why or why not?

### Question 17 — Access Permissions

User A can open a panel while User B gets a data source access error.

**Question:** Why cannot this be solved by changing dashboard variables or hiding panels?

### Question 18 — Incident Conclusion

You find a collapsed row, Prometheus queries running fine, yet one series still missing due to a field override. Write a short conclusion **without assuming lost source data**.

### Reference Answers

1. **Only proves the panel has not been seen yet.** Expand the row and inspect the panel/query; insufficient evidence that Loki lacks logs.
2. **No.** The query may still return all three series; inspect the legend, data frames, and raw response.
3. **No.** `up=1` only means scrape succeeded; `error_rate=0` reflects the current query/window. Verify telemetry completeness and other SLIs.
4. Check labels, region filters, dashboard variables, time range, datasource/tenant, instrumentation, scrape, and retention; an empty vector alone does not prove the service is down.
5. `vector(0)` can show 0 when the metric is missing or selectors fail to match, making lost telemetry look error-free. Check scrape/expected targets separately.
6. **No.** The field was dropped at transformation/visualization; compare raw logs with post-filter output. Having a trace ID also does not prove the trace reached Tempo.
7. Only proves current repeat selection does not ask for a `payment-api` panel; does not prove missing metrics. Check variable and repeat config.
8. **No.** Null means uncomputable from an existing row; `GROUP BY` returning zero rows is an empty result set. 0% has its own distinct meaning.
9. **No.** 403 is a permission or access error. Resolve roles, tenant, and datasource per policy instead of substituting 0.
10. **No.** The sample is 30 minutes old and may be stale. Check last-sample age and telemetry health.
11. Sampling, ingestion delay/drop, retention, tenant, time range, query/TraceQL, trace ID, or permissions can hide a trace without meaning the request never ran.
12. **No.** Responsive/row/viewport differences can place panels elsewhere. Scroll, expand rows, and check dashboard identity.
13. Data exists in the query, but transformations reduced it to 3 series. Compare Query inspector with Inspect Data and toggle transformations to verify.
14. Title it **“Top 10 routes by 5xx/s”**, state filters/time range, and add a Table/Explore link to inspect remaining routes.
15. A list derived from active metrics is not a reliable service inventory; a service losing telemetry can **vanish from options**, hiding the outage you need to detect.
16. **No.** Counting timeout log lines differs from HTTP error requests, and empty queries can stem from selectors/time/ingestion. Check raw logs and request metrics.
17. Permissions live in backend/data source/dashboard policies; variables and layout neither grant rights nor protect data. Resolve permissions properly.
18. Example: **“The panel sits in a collapsed row and one series is hidden by display config. Query inspector still returns series for the selected window; there is no evidence Prometheus lost telemetry.”**

---

## 25. Pre-“No Data” Conclusion Checklist

- [ ] Checked **collapsed rows, tabs/sections, scrolling, and viewport dimensions**.
- [ ] Confirmed the panel **exists** and wasn’t changed by dashboard UID or deleted in a revision.
- [ ] For repeated panels/rows, checked **selected variables** and repeat config.
- [ ] Inspected the **legend** to see if series are hidden/isolated.
- [ ] Checked whether queries A/B/C are disabled.
- [ ] Checked **Field overrides** for hidden columns/series.
- [ ] Checked **Transformations** before/after filter/join/reduce steps.
- [ ] Verified axes/scales do not **clip extremes** outside Y bounds.
- [ ] Recorded time range, timezone, refresh, service, region, environment, and data source UID.
- [ ] Distinguished **0, null, No data, stale data, and query errors**.
- [ ] Opened **Query inspector** and checked actual requests/responses.
- [ ] Checked **Inspect Data** knowing whether viewing raw or transformed data.
- [ ] Cross-checked in **Explore** with the exact same query/time range.
- [ ] Avoided fallback 0 or No value “Healthy” masking missing telemetry.
- [ ] Checked labels, scrape health, ingestion, retention, and source/tenant on empty responses.
- [ ] For Tempo, accounted for sampling, trace ID, ingestion, and retention.
- [ ] For Loki, distinguished streams/log lines from HTTP requests.
- [ ] Cross-checked service inventory when detecting vanished targets.
- [ ] Checked permissions and datasource errors before concluding the source lacks data.
- [ ] Dashboard has clear row names, drill-down links, and descriptions for Top N/filtered views.
- [ ] Tested dashboard on laptops, wide screens, and single/multi/`All` selections.
- [ ] Incident conclusions cite **checked layers** and evidence rather than just describing visuals.

---

## 26. Summary and Further Reading

**Flexible layouts make dashboards easier to use, yet can intentionally obscure content.** A collapsed row, a variable-repeated panel, a transformation-filtered field, or a legend-hidden series can all trick users into thinking data vanished. Meanwhile, **having query data does not guarantee everything gets plotted**, and **an empty query result does not mean the system had zero activity or errors**.

To reach trustworthy conclusions, check in order:

**Layout → panel/series visibility → transformations → query/response → data source/ingestion → data quality and access permissions.**

In observability systems, “missing a signal” is itself a clue to investigate: it may stem from UI design, query filters, broken collectors, or genuinely absent events. **Conclude only after distinguishing those cases.**

Grafana and ecosystem docs for checking your deployed version:

- [Grafana — Build dashboards](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/)
- [Grafana — Panels and visualizations](https://grafana.com/docs/grafana/latest/panels-visualizations/)
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/)
- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
