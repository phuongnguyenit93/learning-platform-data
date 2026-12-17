# Distinguishing Hiding Data in a Chart from Hiding or Disabling a Query

> **Chapter:** Panel Queries  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Learning scope:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal linking, permissions, and provisioning to analyze system incidents.

In a Grafana panel, saying **"hide this line"** can mean at least two distinct things: not drawing the line on the chart, or stopping execution of the query that produces it. Both actions can yield **an identical visual appearance** while having very different effects on Prometheus/Loki load, accessible datasets, transformations, expressions, and incident investigation.

For example, a panel tracks traffic for `checkout` and `payment`. When an on-call engineer only wants to focus on `checkout` for a few minutes, **hiding the `payment` series in the legend** is usually enough. However, if a second query is scanning huge Loki logs and is no longer needed, merely hiding its output on the graph **does not guarantee** Loki stops running the query. To save backend resources, you must inspect the **actual executed query**.

**After this lesson, learners will be able to:** separate layers of data hiding; work with legends, series visibility, field overrides, transformations, and the query editor; verify executed queries via Inspect/Query inspector; choose the right data-removal method for display, performance, and access-control goals; and avoid breaking dependent expressions or panels.

## 1. Three layers to distinguish: query, result, and visual rendering

~~~mermaid
flowchart LR
    U["Dashboard: time range, variables"] --> QA["Query A"]
    U --> QB["Query B"]
    QA --> DS["Data source: Prometheus / Loki / ..."]
    QB --> DS
    DS --> R["Output: data frames, fields, series"]
    R --> T["Transformations / applicable expressions"]
    T --> V["Visualization: Time series, Stat, Table..."]
    V --> L["Legend, series visibility, overrides"]
    L --> P["What is actually seen"]
~~~

This diagram is a conceptual model, not a rigid execution order for every expression: some expressions run server-side while transformations run on received results. Still, it clarifies **where** each operation takes effect:

1. **Filtering in query/backend:** changes data selection conditions sent to the source; the source may read/return less data.
2. **Hiding or dropping query output before rendering:** can stem from Hide in the query editor or filtering by query refId. Whether the query still executes depends on the **mechanism**, Grafana version, and plugin.
3. **Hiding in the visualization layer:** legend clicks, series visibility, or overrides change only rendering; queries may still run and return full payloads.

Before taking any action, ask: **"Do I want fewer lines on screen, less data entering the panel, or less work on the backend?"** Pick the action after answering that question.

## 2. Comparison table of "hide" methods

| Method | Where applied | Visual effect | Guarantees stopping source query? | When to use |
|---|---|---|---|---|
| **Click series in legend / Series visibility** | Visualization | Hides/isolates specific series | **No** | Temporary focused analysis |
| **Field override: Hide in visualization** (if available) | Field options | Suppresses rendering of selected field/series | **No** | Persistent display rules by field |
| **Hide legend** | Legend options | Hides only the legend box | **No** | Save screen space; lines remain plotted |
| **Transformation: Filter data by query refId** | Transformations | Excludes a query's results from visualization input | **No by default** | Keep multiple queries while displaying only a subset |
| **Transformation: Filter fields/values** | Transformations | Drops fields/rows after data arrives | **No by default** | Shape tables/charts from fetched data |
| **Hide/Show query, Hide response** | Query editor | Hides query output from panel; whether query still sends depends on version/plugin and dependencies | **Must verify** | Temporarily pause displaying/testing a query |
| **Disable query (if UI/plugin supports)** | Query editor | Depends on control semantics and version | **Must verify** | Temporarily halt a query via supported feature |
| **Delete query** | Query editor | Removes query from panel config | **Yes, if no copies or other dependents remain** | Remove obsolete queries permanently |
| **Edit selector/filter inside query** | PromQL/LogQL/SQL... | Narrows requested dataset directly at source | **Does not turn off query**; narrows execution scope | Reduce scope and payload purposefully |
| **Hide whole panel on dashboard** | Dashboard layout/rules | Hides panel in a view context | **Do not assume** | Layout control, not backend cost control |

**Two common confusions:**

- **Hiding one series** (e.g., series labeled `service="payment"`) differs from **hiding a query** (e.g., all of query B with multiple series). One query can return hundreds of series.
- **Hiding a query** differs from **deleting a query**. Hiding typically retains configuration for quick re-enabling; deleting removes it from the current draft, though dashboard revision history may let you restore a prior save.

### Note on Grafana versions

UI controls and Hide/Disable semantics have evolved across releases:

- Current Grafana documentation describes **Hide query** as hiding the query and skipping sending hidden queries to the data source in supported paths.
- Plugin migration guides from **Grafana 10 → 11** note that `hide: true` queries could still execute unless the plugin implements `filterQuery` to exclude them; otherwise only the response is omitted from the panel. Thus, some setups merely hide the **response** without stopping backend execution.
- Queries acting as **inputs to expressions** or handled via custom plugin paths can behave differently. Clicking the eye icon is never enough by itself to conclude the backend received no query.
- Older versions labeled the control **Disable query**, yet UI button names never substitute for inspecting actual requests.

In your lab, **record the Grafana version and data source plugin type/version**, then measure via Query inspector and backend telemetry. Never extrapolate identical behavior from a button label across versions.

## 3. Running example: a panel with two queries and multiple series

Suppose an application emits Prometheus counter `http_requests_total` with labels `service`, `env`, `status`. This is a **hypothetical metric contract for the exercise**, not a guaranteed metric in every system. Use real names and labels verified on your own data source.

A panel **`HTTP throughput & errors`** in dashboard `Service overview` has two queries:

**Query A — Traffic by service:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      env="staging",
      service=~"checkout|payment"
    }[5m]
  )
)
~~~

**Query B — HTTP 5xx traffic by service:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      env="staging",
      service=~"checkout|payment",
      status=~"5.."
    }[5m]
  )
)
~~~

Set query refIds to **A** and **B**, visualization **Time series**, unit **requests/second**. Query A can produce two series (checkout and payment); query B can also produce two series if both services emit 5xx errors. Actual series count depends on whether data exists.

Hypothetical output:

| Query refId | Series | Value at 10:00 | Value at 10:01 |
|---|---|---:|---:|
| A | checkout | 120 requests/s | 135 requests/s |
| A | payment | 80 requests/s | 76 requests/s |
| B | checkout | 3 requests/s | 4 requests/s |
| B | payment | 1 requests/s | 1 requests/s |

Thus the panel has **two queries**, yet potentially **four lines**. This explains why hiding one line in the legend does not mean turning off a query.

**Pre-exercise check:** open **Explore → Prometheus**, run A/B over a time range with data; verify `service` and `status`; save the baseline panel. If using different metric names or an environment with zero 5xx errors, adapt the example and distinguish **absent series** from **error value 0**.

## 4. Hiding series in the legend: changing the view only

In a Time series panel, the legend lists series names. Clicking a series name lets Grafana **isolate the series** (showing only the selected series) and restore others. Depending on UI, holding `Ctrl` (Windows/Linux) or `Command` (macOS) adds multiple series back; exact keystrokes vary by version.

Practice:

1. Open the panel displaying A and B; wait for series to load.
2. Click `checkout` or the corresponding entry in the legend to focus on one line/group.
3. Observe the chart update. Click remaining entries to add them back or restore all.
4. Open **Query inspector** and check queries A/B: legend filtering/isolation **does not modify PromQL in the query editor**.
5. If you want this view persisted for others, check whether **Save dashboard** saves it or whether overrides are needed in your version.

Note when **both A and B return a series named `checkout`**: legends omitting refId or distinguishing text cause query ambiguity. Set **clear legend/display names**, such as `Traffic · {{service}}` and `5xx · {{service}}` if supported by the Prometheus editor, or use appropriate field overrides.

### Series visibility by name or label

In versions supporting Time series **Series visibility**, you can enable legend filtering by:

- **Series name** (By name): show only selected names.
- **Labels** (By labels): show only series matching chosen label values.

For example, displaying only `service="checkout"` to inspect checkout's curve inside a multi-service chart. This is a **presentation filter**; Prometheus query `service=~"checkout|payment"` can still be sent identically and still return payment data.

If the goal is **reducing data fetched from Prometheus**, change the selector to `service="checkout"` or use a dashboard variable in the query. Use legend filtering solely for temporary visual focus; never claim it optimizes the query.

### Hiding the legend differs from hiding series

Setting **Legend → Visibility = off** hides only the legend box; all plotted lines remain visible. Do not confuse turning off the legend with reducing series or queries.

## 5. Field overrides: hiding lines while retaining source data

In the panel editor, **Overrides** apply per-field/series display settings. Depending on visualization and version, you may find **Hide in visualization / Hide series** or toggles for chart, legend, and tooltip visibility.

Example: an ops dashboard should always plot only checkout on the overview graph, while still keeping payment data available for another calculation.

1. Open panel editor → **Overrides**.
2. Add an override matching payment cleanly by field name, label, or regex.
3. Enable hiding in visualization if supported; check whether legend/tooltip hide or remain visible accordingly.
4. Save dashboard, reload, and verify display behavior.

**Overrides primarily affect presentation.** If query A still selects payment at the source, hiding payment via an override does not shrink queried series. If a series disappears from the graph yet lingers in tooltip/legend, check the exact **Viz / Legend / Tooltip** hide flags rather than blaming the query.

Nor is this access control: users with data-viewing rights can still inspect hidden fields through appropriate tools. Masking customer names or tokens via overrides does not secure source data.

## 6. Transformations: excluding results post-query

Transformations like **Filter data by query refId**, **Filter fields by name**, and **Filter data by values** reshape query outputs for visualization.

Example: a panel has queries A and B, but you want to plot only A:

1. Open panel editor → **Transformations**.
2. Add **Filter data by query refId**.
3. Keep **A** and exclude **B** in the transformation.
4. Verify the panel displays only A's series.
5. Return to **Queries** to confirm A/B configurations remain active; use inspector to inspect pre/post-transformation data if supported by your version.

In the standard flow, **transformations run after data has been queried**, so **excluding B via Filter data by query refId does not stop query B from executing at the data source**. If B is expensive, inspect the query editor and source configuration rather than relying on transformations.

| Transformation | What does it usually hide/drop? | Proper use case |
|---|---|---|
| **Filter data by query refId** | Results from queries A/B/C | Render one query while keeping another query in the panel |
| **Filter fields by name** | Unneeded fields | Table has many columns when only timestamp, service, value are wanted |
| **Filter data by values** | Rows/points failing a condition | Narrow a table post-query |
| **Organize fields** | Hide, rename, reorder fields | Standardize table layout for users |

Transformations can also alter **downstream calculations**. For example, a Stat computing `Sum` after filtering out B differs from summing both A and B. Be clear whether a transformation is purely visual or forms part of the **panel's metric definition**.

**Warning:** Pulling 100,000 log lines from Loki and filtering down to 100 lines with a transformation **can still make the backend read and transfer all 100,000 lines**. For high-volume logs, filter early in LogQL and narrow the time range.

## 7. Hide/Disable query inside the query editor

When temporarily excluding an entire query (e.g., query B is no longer desired on the panel), learners can use **Hide query / Hide response** in the **Queries** section. Depending on version, this appears as an eye icon, a query menu item, or a sidebar query card. Newer UIs may label pipeline elements as **hidden** or **disabled**.

### Verifiable practice

1. Record your Grafana version, data source, and panel name; open **Query inspector** with both A and B active.
2. Confirm both A and B return data in the selected range. Record request/response payloads or backend query telemetry if available.
3. In the query editor, click **Hide** on query B while leaving A active, then click **Run queries / Refresh**.
4. Verify whether B disappears from the panel; if UI shows hidden/disabled badges, note exact control names and positions.
5. Open Query inspector and, if possible, data source query logs/metrics or network requests to check **whether B is still sent or executed**.
6. Re-enable query B, re-run, and compare chart and data.
7. Save dashboard if you wish to persist the state, then verify after reload.

### Interpreting observations

| Observation | Valid conclusion |
|---|---|
| Curve B gone from chart | **Only** proves B is not rendered in the chart |
| Frame B gone after Hide | B was removed from the path into visualization |
| Outgoing request omits B; backend shows no B execution | For **this measured version/plugin/path**, Hide prevented B from running |
| B does not show, yet backend still receives B | Actual behavior is **hide response**, not halting source work |
| Expression C errors after hiding A or B | Dependent expression lost its input or skipped evaluation under current config |

**Never make a blanket claim that "Hide always stops queries" across all Grafana setups.** Current documentation and older plugin migration guides differ on when and how filtering occurs; empirical measurement on your lab version gives the true answer.

### Disabling vs. deleting a query

In some UIs, "disable" may represent a query/expression/transformation state; check tooltips or **version-specific docs** for exact meaning. Deleting via **Remove/Delete** removes it from current config; recovery requires Undo or a previously saved dashboard revision.

If query B is definitely no longer needed, **deleting the query** keeps configuration clean and eliminates that query path. Before deleting, verify no expressions, transformations, annotations, alerts, or panel references depend on refId B.

## 8. Expressions: why hiding an input query can break results

Grafana supports expressions in compatible setups, referencing query results via **refIds** A, B. Example error percentage from two queries:

**Query A — 5xx requests/s:**

~~~promql
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
~~~

**Query B — total requests/s:**

~~~promql
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

**Expression C — 5xx percentage (e.g., Math expression):**

~~~text
($A / $B) * 100
~~~

Suppose A = 4 requests/s and B = 200 requests/s; then C = 2 (%). If the denominator is 0 or missing data, C may be absent/non-finite; the panel should reflect that state honestly.

### Reading the dependency graph

~~~mermaid
flowchart TB
    DA["Query A: 5xx/s"] --> C["Expression C: (A / B) × 100"]
    DB["Query B: total/s"] --> C
    C --> V["Stat: HTTP 5xx (%)"]
~~~

Distinguish:

- **Hiding A/B from the chart** while keeping them as **inputs to C**: supported in some execution paths; verify plugin, version, and expression behavior.
- **Disabling A/B execution**: can prevent C from computing. A dependent expression cannot yield valid results if its inputs are genuinely unavailable.
- **Using a transformation to drop A/B after expression C runs:** verify evaluation order and data frame structure; do not assume every filter preserves C cleanly.

**Safe workflow:** configure A, B, and C so C calculates accurately first; then test hiding options supported by your version and confirm C stays accurate. If not, retain A/B in the pipeline with a supported display setup, or compute the ratio directly in a single PromQL query:

~~~promql
100 *
sum(rate(http_requests_total{service="checkout",status=~"5.."}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

This direct query returns values on a **0–100** scale; pick the matching percent unit. Do not substitute unit formatting on the panel while the underlying query still outputs requests/s.

Also check dependencies whenever a query feeds another panel's **Dashboard data source** or shared panel logic before disabling or deleting it.

## 9. When should you edit the query instead of hiding a line?

**Hiding the payment series in the legend** is the right choice when isolating checkout briefly during triage; if the long-term goal is **querying only checkout**, update PromQL:

Before:

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging",service=~"checkout|payment"}[5m])
)
~~~

After:

~~~promql
sum(
  rate(http_requests_total{env="staging",service="checkout"}[5m])
)
~~~

The updated query selects only checkout at Prometheus, yielding fewer series when matching data exists. Note that **the query still runs**; actual resource savings depend on data layout and backend.

### Use dashboard variables instead of hardcoding

To let viewers choose a service, define a valid `service` variable and query:

~~~promql
sum by (service) (
  rate(http_requests_total{env="staging",service=~"$service"}[$__rate_interval])
)
~~~

Selecting multiple services shows multiple series; selecting one narrows query scope accordingly. Verify variable interpolation syntax, label value sets, and All/Multi-value options on the live system.

**This modifies the source query**, unlike clicking "show only checkout" in the legend. Variables are not authorization mechanisms; access to sensitive data must be enforced at Grafana/backend layers.

### With Loki: filter at the source before rendering

If operators only want checkout errors, write:

~~~logql
{service="checkout",env="staging"} |= "error"
~~~

or, if JSON logs carry a `level` field:

~~~logql
{service="checkout",env="staging"} | json | level="error"
~~~

These expressions assume matching stream labels and log structure. Fetching logs across all services and hiding rows in a Table still forces Loki to scan and transmit excess data. When supported, narrow queries and time ranges at the source to lower load.

### With Tempo: hiding spans does not alter trace ingestion

A trace/waterfall displays many spans. Hiding a span group in the UI does not stop apps from emitting traces or stop Tempo from storing them. Reducing trace volume requires changes to sampling, collector/ingestion pipelines, and access policies—an **independent operational decision**, not a side effect of panel Hide controls.

## 10. Verifying in practice with Inspect and backend metrics

Clicking a Hide icon alters rendering; proving whether a query still runs requires **before/after comparison under identical conditions**.

### Measurement workflow

1. **Pin time and variables:** use an absolute time range for comparison, hold `service`/`env` constant, and pause auto-refresh.
2. **Baseline state:** keep A and B active. Use **Query inspector / Inspect queries** to record query text, refId, and request/response payloads where available. Pair with backend request metrics if available.
3. **Hide in legend:** toggle series visibility **without modifying queries**. Re-measure requests on manual refresh; confirm the difference is purely visual.
4. **Filter via transformation:** hide B's data from the panel. Refresh and compare backend requests/queries; confirm whether transformations reduce backend work.
5. **Hide query B in query editor:** refresh, inspect outgoing requests and backend query logs/metrics. Record factually whether B **did or did not** execute.
6. **Narrow query B's filter or delete B** in a duplicate dashboard for comparison. Save the desired setup after verifying.
7. **Restore baseline state** and confirm the panel and dependent expressions work properly.

### Interpreting telemetry conservatively

| Observation source | What it can prove | Limitations |
|---|---|---|
| **Panel chart** | Whether a series is drawn | Does not show whether backend executed the query |
| **Query inspector** | Query, response, or request metadata surfaced by plugin/Grafana | Tab names and detail depth vary by version; requests may be batched |
| **Browser Network tab** | HTTP calls from browser to Grafana/proxy | One request can bundle multiple queries; caching/server-side queries can obscure details |
| **Prometheus/Loki/backend logs & metrics** | Which queries actually reached the source, frequency, and cost if instrumented | Requires access permissions and request correlation |
| **Panel data / Table view** | Frames/series remaining for the panel | May reflect post-filter/transform state; insufficient to prove backend skipped a query |

Never write "cut backend load by exactly 50%" simply because two lines dropped to one. One query can emit many series; one HTTP call can bundle multiple queries; caches, retries, batching, and expressions prevent visual line counts from equaling backend executions.

For expensive queries, log metrics such as query latency, series/line counts, returned bytes, and backend load before/after where observable. That evidence guides whether to disable a query, refine filters, or introduce backend recording rules/aggregations.

## 11. Distinguishing hidden data, No data, errors, and unauthorized access

The scenarios below can **look identical** on a panel while carrying very different meanings:

| Scenario | Symptom | How to identify |
|---|---|---|
| Series hidden in legend | Line absent though query has data | Restore series visibility, check legend/overrides |
| Query hidden in editor | No frame/line from that query | Check query A/B state, tooltips, and Query inspector |
| Transformation dropped field/series | Missing output post-processing | Disable transformations one by one; compare before/after |
| Query returns **No data** | No matching series/rows | Run a simpler query in Explore; check time range/labels |
| Query returns **0** | Valid data points equal to 0 | Inspect Table/data frame; distinguish from null |
| Query errors | Data source/timeout/parse error message | Check Query inspector and logs |
| Unauthorized access | Permission/unauthorized error or policy-filtered emptiness | Verify folder, data source, and backend permissions; do not remove filters as a workaround |
| Panel hidden on dashboard | Panel absent in view mode | Check dashboard layout/visibility rules; do not assume queries stopped |

**Hiding is not security.** Field overrides, legends, and transformations do not prevent sensitive data from being queried or sitting in payloads visible to users with technical access. Enforce access boundaries at **data sources, Grafana permissions, backends, and tenant isolation**.

**Hiding is not absence of errors.** If the 5xx curve disappears, verify whether error metrics/logs genuinely ceased or were merely hidden by a recent toggle. During an active incident, verify in Explore before declaring the system error-free.

## 12. Decision rules by operational goal

| Practical goal | Best action | Post-action verification |
|---|---|---|
| Focus on checkout for a few minutes | **Legend isolate / Series visibility** | Confirm other series can be restored |
| Default chart plots one series while keeping another in panel | **Field override** | Confirm Stat/thresholds remain accurate; note query still runs |
| Build a table with only a few columns | **Organize fields / Filter fields** | Confirm post-transformation accuracy |
| Temporarily exclude a query while keeping config | **Hide query**, minding version/plugin | Did backend query execution actually stop? |
| Actually scan fewer logs/series | **Narrow LogQL/PromQL filters, time range, aggregation** | Source returns less data; query semantics intact |
| Query is permanently obsolete | **Delete query** after dependency check | No broken expressions or panel references |
| Compute C from A/B while displaying only C | **Preserve C's inputs with supported visibility config** | C computes accurately; check A/B execution behavior |
| Prevent unauthorized users from reading sensitive data | **Backend/data source permissions and access filtering** | Unauthorized users cannot query the data |

A practical mindset: **change what viewers see** with visualization tools; **change what the system fetches** via queries/pipelines and verify execution; **change who sees what** using security controls built for authorization.

## 13. Capstone exercise: "Hidden, but is it turned off?"

**Scenario:** The ops team runs a dashboard tracking checkout and payment in Prometheus. One panel displays shared traffic, while another displays Loki error logs. During an incident, an on-call engineer wants to temporarily hide payment from the graph, and later reduce Loki query cost when unused.

### Part A — Inspect queries and series

1. Build a Time series panel with **queries A and B** from Section 3; verify real metric/label names in your lab. Use staging or sample data; avoid touching production.
2. Record **query** count and **series** count; explain why the two numbers need not match.
3. Hide payment via legend or Series visibility; capture screenshot/state.
4. Open Query inspector and verify whether PromQL A/B remained unchanged. Explain why a vanished curve does not prove backend load decreased.

### Part B — Test transformations and Hide query

5. Restore all series, apply **Filter data by query refId** to exclude B from rendering; compare against Explore output.
6. Remove the transformation and use **Hide query** on B in the query editor; record the exact control name and Grafana/plugin versions.
7. Trigger refresh, and use Query inspector and/or backend logs/metrics to check **whether B still ran**. If it still executed, explain the difference between hiding response and disabling query execution in your environment.
8. Re-enable B and verify baseline output returns.

### Part C — Check dependencies and optimize queries

9. Build **expression C** per Section 8, confirm C computes accurately from A/B; test hiding each input query and record what happens. Restore working state for C.
10. Modify query A's selector to select only checkout and compare series count. Explain how this differs from hiding payment in the legend.
11. For a Loki query with data, compare filtering logs at source vs. filtering rows in a Table transformation. Note that the source query controls scan scope.
12. Check unauthorized-viewer behavior: explain why hiding panel fields does not replace access control.

### Evidence log

| Deliverable | Passing criterion |
|---|---|
| Screenshots/notes of queries A & B | Clear refIds; accurate series count from results |
| Legend/Series visibility | Series hidden/restored without altering queries |
| RefId transformation | B excluded from visualization while query B config remains |
| Query editor after Hide | Exact state and versions documented |
| Inspector or backend observation | **Evidence-backed** conclusion on whether B ran or stopped |
| Expression C | Explains dependencies and how to avoid breaking calculations |
| Updated selector query | Output narrowed to checkout scope |
| Security note | Does not treat hiding series/fields as access control |

### Self-assessment questions

1. Queries A/B return eight series total; does clicking one series name in the legend turn off query A or B? Why?
2. How does **hiding the legend** differ from **hiding a series in the legend**?
3. Why does **Filter data by query refId** usually fail to reduce data queried by the backend?
4. When version docs say Hide skips sending queries, yet backend logs still show the query, which variables must you investigate?
5. Query B feeds expression C. If you want to show only C, why should you not arbitrarily disable B?
6. When reducing log volume scanned from Loki, why is filtering in LogQL usually preferable to hiding fields in a Table?
7. If the 5xx error curve vanishes from a panel, what causes must be ruled out before concluding "zero errors"?
8. How do you prove an optimization helped the backend rather than merely tidying up the dashboard?

## 14. Key takeaways before editing an incident dashboard

**An undrawn line does not mean an unexecuted query.** Legends, series visibility, and field overrides govern visual focus; transformations alter data flowing to visualizations; Hide/Disable in the query editor must be verified per version and plugin; deleting/editing queries alters query config directly and can impact downstream dependents.

Good Grafana dashboard design preserves **accuracy of metrics, logs, and traces**, helps responders focus during incidents without erasing evidence, and trims backend load through measured query improvements. When in doubt, return to **Explore and Query inspector**, verify from query through data frames, and only then draw conclusions from charts.

### Official references

- [Grafana — Query and transform data, Manage queries](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/).
- [Grafana — Configure a legend, isolate series, and Series visibility](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-legend/).
- [Grafana — Transform data, Filter data by query refId](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana Plugin Tools — Migration 10.x to 11.x: query filtering and hide response](https://grafana.com/developers/plugin-tools/migration-guides/update-from-grafana-versions/migrate-10_x-to-11_x).
