# Using the Dashboard Data Source to Reuse Query Results Appropriately

> **Chapter:** Data Sources  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Context:** Designing Grafana dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources. Learners use Explore, panels, variables, transformations, signal links, permissions, and provisioning to investigate system incidents.

A service observability dashboard often provides multiple views of the same dataset: a traffic chart over time, a current traffic stat, an error chart, and a summary table. Copying the identical query across several panels can force Grafana to send duplicate queries to Prometheus, Loki, databases, or other observability backends. The **Dashboard data source** solves this by letting a second panel **reuse query results from a source panel on the same dashboard**.

This lesson explains the nature of `-- Dashboard --`, walks through configuring it with a concrete scenario, and clarifies when reusing results is effective versus when querying the underlying data source directly is better. The goal is reducing redundant backend work while keeping panels understandable, accurate, and aligned with the metrics–logs–traces investigation flow.

## 1. What Is the Dashboard Data Source?

In Grafana, **standard data sources** (such as Prometheus, Loki, Tempo) are connections to where data is stored. **Dashboard** is a special built-in data source in Grafana: it **does not connect to a new storage backend**, instead pointing to another panel on the **same dashboard** that already has queries and received data.

For example, rather than letting three panels query the same PromQL expression:

~~~mermaid
flowchart LR
    P["Prometheus"] -->|"query A"| V1["Time series panel"]
    P -->|"query A"| V2["Stat panel"]
    P -->|"query A"| V3["Table panel"]
~~~

Put query A on a source panel, then let the remaining panels read the shared result:

~~~mermaid
flowchart LR
    P["Prometheus"] -->|"query A"| S["Source panel: query A"]
    S -->|"reuse result A"| V1["Time series panel"]
    S -->|"reuse result A"| V2["Stat panel"]
    S -->|"reuse result A"| V3["Table panel"]
~~~

When multiple panels share data, this pattern **can reduce queries sent to the backend** and avoid maintaining duplicate copies of an expression. Actual speed improvements depend on query cost, result payload size, how Grafana refreshes, and client-side browser processing.

### Distinguishing Easily Confused Concepts

| Concept | What does it reuse? | Scope and purpose |
|---|---|---|
| **Dashboard data source** | **Already-returned results** of queries in a source panel | Panels within the **same dashboard**; reduces duplicate queries |
| Duplicate panel | Copy of query and visualization config | New panel may still execute its own separate query |
| Library panel | Reusable panel configuration across dashboards | Visual/config consistency; does not automatically share a single query execution |
| Saved query, if supported by version/tier | Query definition for reuse | Saves retyping queries; does not share queried data |
| Backend/Grafana query cache | Cached query results per policy | Optimization at another layer; TTL and reuse depend on the system |
| Mixed data source | Multiple queries to different sources inside **one panel** | Comparing multiple backends; each query still executes on its own source |
| Dashboard variable | Filter values or query parameters | Switches context like service/environment; not a result cache |

**Core boundary:** The Dashboard data source exists only inside the panel editor **of a dashboard**; it is **unavailable in Explore**, cannot arbitrarily reference panels on other dashboards, and does not create "nested queries" that feed PromQL output back into a second PromQL query.

## 2. When Should and Shouldn't You Use It?

### Suitable Use Cases

1. **Same dataset, multiple views:** one time series for trend, one Stat for latest value, and one Table for details.
2. **Expensive queries repeated across panels:** a single query can fetch a shared result set while target panels vary visual presentation or filter/reduce fields.
3. **Centralizing query maintenance:** maintainers edit the source query in one place; referencing panels receive updated results instead of editing duplicates.
4. **Source lacks direct filtering needed per view:** fetch data in the source panel and apply transformations on target panels, provided the result includes the needed fields/labels.
5. **Panels share context:** identical time range, service, environment, resolution, and metric semantics.

### Unsuitable Use Cases

- **Across different dashboards:** do not use the Dashboard data source to pass data between two dashboards. Use dashboard links for navigation; the target dashboard needs its own query sources.
- **Different query goals or key parameters:** if one panel needs high-resolution 5-minute data and another needs a 30-day aggregate, sharing one result set risks misleading conclusions or oversized payloads.
- **Needing extra data not returned by the source query:** transformations operate only on received data; they cannot fetch missing metrics, logs, or traces.
- **Small query vs. heavy client processing:** sharing a million-row table across panels can spike browser RAM, transformation time, and rendering lag.
- **Different access-control requirements:** filtering/transformations in target panels **are not a security boundary**. Never share a source result containing sensitive fields with panels viewed by unauthorized audiences.
- **Queries powering alert rules:** design alerts on alerting-supported data sources/queries independently; do not rely on a Dashboard panel result as an operational alerting source.

Practical rule of thumb: **share only when panels genuinely consume the same data.** If you must bloat the source query to cover divergent needs, query reduction savings may not outweigh transfer and client-processing overhead.

## 3. Preparing a Service Observability Example

Suppose you are monitoring the `checkout` service using Grafana connected to Prometheus. The app exposes a counter `http_requests_total` with labels `service`, `env`, `status`. These are **illustrative metric and label names**, not default metrics present in every Prometheus.

The dashboard needs four panels:

| Panel | Question answered | Data needed |
|---|---|---|
| **P0 · HTTP source queries** | How are baseline traffic and 5xx computed? | Queries A, B to Prometheus |
| **P1 · Traffic trend** | How does total requests/second fluctuate? | Result A only |
| **P2 · Server errors trend** | When do 5xx requests/second spike? | Result B only |
| **P3 · Errors now** | What is the latest 5xx rate? | Result B only, reduced to a single value |

Before starting, you need:

- A signed-in Grafana session with dashboard create/edit permissions and a reachable Prometheus data source.
- Populated `http_requests_total` data with matching labels. If your stack uses `http_server_requests_seconds_count`, `http_requests_count`, `code`, or `status_code`, adjust the query to match your instrumentation.
- Data within the viewed time window; test the query in **Explore** before building panels.
- Matching dashboard time range and refresh interval; avoid intentionally giving compared panels mismatched time ranges.

### Defining the Source Queries

Query **A** is checkout's total requests/second:

~~~promql
sum(
  rate(http_requests_total{service="checkout",env="staging"}[5m])
)
~~~

Query **B** is total HTTP **5xx/second**:

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      env="staging",
      status=~"5.."
    }[5m]
  )
)
~~~

In PromQL, `rate(counter[5m])` estimates the per-second growth rate of the counter over a 5-minute window, while `sum(...)` aggregates matching series for that service/environment scope. Query B assumes `status` holds three-digit HTTP status strings. If your system uses `code` or another error taxonomy, adjust appropriately; do not treat 4xx as server errors by default.

**Why create two queries?** P1 uses A, while P2 and P3 use B. A single source panel can hold **multiple queries**; a Dashboard-sourced panel reads that panel's output and can filter by query refId in transformations. Never confuse "one source panel" with "one single query".

> If no real HTTP metrics exist, practice the sharing mechanism using an existing simple query like `up` or valid test data; rename panels and descriptions accurately so you never label `up` as request traffic.

## 4. Creating the Source Panel Using Prometheus

1. Open your target dashboard or create a new one, e.g., **`Checkout · HTTP service overview`**.
2. Add a new visualization/panel. Select the **Prometheus** data source (or a verified compatible metrics source).
3. Under **Queries**, create Query A as above, keeping refId **A**; add Query B, keeping refId **B**.
4. Run and inspect both in table view or preview: both A and B use **requests/second**; B must not exceed A for the same scope and valid labels.
5. Name it **`P0 · HTTP queries (source)`** and add a description explaining queries A/B and the instrumentation source.
6. Save the dashboard. Panel P0 serves as the query hub; you can use Time series to inspect A and B together or another appropriate display. No new data source needs to be created under Connections.

Crucially, **P0 must have valid data** before any dependent panel uses it. If P0 returns `No data` due to wrong labels or an out-of-bounds time range, target panels cannot find fallback data on their own.

### Verify Data Before Continuing

| Observed in P0 | Next action |
|---|---|
| Both A and B have time series | Proceed to referencing panels |
| A has data, B is empty | Verify whether 5xx actually occurred or no 5xx-labeled series exist yet; distinguish missing data from 0 |
| Both are empty | Check data source, time range, metric, labels, scraping |
| B exceeds A | Audit query scope, labels, aggregation, and possible duplication/collection mismatch |
| Unexpected spikes or drops | Verify scrape interval, counter resets, rate window, and label changes |

## 5. Creating Panels Using the Dashboard Data Source

UI paths differ slightly across Grafana versions, though the core sequence stays consistent.

### 5.1. Panel P1 — Traffic Over Time

1. On the **same dashboard** as P0, add a new panel and open the editor.
2. In the **Queries** tab, open the **Data source** menu and select **`-- Dashboard --`** (often shown as **Dashboard**).
3. Under **Source panel** or **Use results from panel**, select **`P0 · HTTP queries (source)`**.
4. Under **Data**, select **All data** to consume query data. Some versions offer an option for annotations; annotations are not used in this example.
5. Because P0 contains both queries A and B, in **Transformations** add **Filter data by query refId** (exact label may vary slightly by Grafana version), keep **A**, and drop **B** from display.
6. Choose the **Time series** visualization, title it **`P1 · Requests/s`**, set unit to requests/second, and save the dashboard.

P1 now uses **result A already queried by P0**. Changing P1's visualization or adding transformations does not require duplicating PromQL A into the target panel.

### 5.2. Panel P2 — 5xx Server Errors Over Time

Add another panel on the dashboard, choose data source **Dashboard**, source panel **P0**, data **All data**. Use **Filter data by query refId** to keep **B** and drop A. Pick **Time series**, title it **`P2 · HTTP 5xx/s`**, and set unit to requests/second.

P2 shows the **5xx request error rate**, not the percentage error ratio. To display **error rate (%)**, calculate `5xx rate / total rate` properly—typically in PromQL at the source (and added to P0 as a separate query for sharing if needed). Simply switching the panel unit from requests/second to percent **will not** convert the underlying quantity.

### 5.3. Panel P3 — Latest 5xx Value

Add another panel also using **Dashboard → P0 → All data**, keeping query **B**. Choose the **Stat** visualization and set reduction to **Last (not null)** (or your version's equivalent). Title it **`P3 · Current HTTP 5xx/s`** and keep the unit requests/second.

This value represents **the latest valid observation within the selected time window** after query processing. It is not strictly a measurement "at this exact instant" if data lags or the dashboard views a historical window. Never pick `Max` and label it "Current", because `Max` returns the peak of the entire window, not the latest value.

### Relationship Map After Creation

~~~mermaid
flowchart TB
    DS["Prometheus"]
    P0["P0 · Source panel<br/>Query A: requests/s<br/>Query B: HTTP 5xx/s"]
    P1["P1 · Requests/s<br/>Dashboard + keep A"]
    P2["P2 · HTTP 5xx/s<br/>Dashboard + keep B"]
    P3["P3 · Current HTTP 5xx/s<br/>Dashboard + keep B + Last not null"]
    DS -->|"executes A and B"| P0
    P0 -->|"existing results"| P1
    P0 -->|"existing results"| P2
    P0 -->|"existing results"| P3
~~~

If P1, P2, and P3 each ran independent PromQL, query B would run twice across P2 and P3. With sharing, P0 runs **A and B** once; referencing panels reuse the results. The payoff grows when many panels consume a complex query, particularly on dashboards with heavy queries.

## 6. What Is Reused vs. What Still Runs Separately?

The Dashboard data source pulls the **result set of the source panel**, which can contain multiple queries/series/data frames (**data frames**). Target panels consume that dataset as needed; **transformations and visualization settings on target panels apply independently**.

| Component | Where configured | During reuse |
|---|---|---|
| Queries and query refIds A/B | P0, Prometheus data source | Generates the result set for P1–P3 |
| Dashboard time range and variables used in queries | Dashboard/P0 | Changes can re-trigger P0; target panels receive refreshed results |
| Source panel selection | Each target panel | Determines whether to read from P0 or another panel |
| All data / annotations selection | Each target panel | Chooses which data payload to reference |
| Filter by query refId/field/value | Each target panel | Selects the subset of results to render |
| Reduce, join, organize fields | Each target panel | Operates on received results without mutating raw data |
| Unit, legend, thresholds, visualization | Each target panel | Can differ depending on the viewer's question |

**No automatic "follow-up backend query":** If P0 queries Prometheus for a time series, P1 cannot feed that series back into Prometheus as direct input to a second PromQL expression via the Dashboard data source. For extra source-side computation, edit/add queries on P0; for post-query shaping, use transformations on the target panel.

### Which Transformations Should Be Used?

| Situation | Suggested transformation/setting | Notes |
|---|---|---|
| P0 has A and B; P1 needs only A | **Filter data by query refId** | Check actual refIds; depends on source providing refIds |
| Same time series needs current value | **Reduce** or Stat calculation | Choose `Last (not null)`, `Mean`, `Max` to match the question |
| Table has too many columns | **Organize fields** or **Filter fields by name** | Drop unused columns without obscuring names/units |
| Need rows with `status="error"` only | **Filter data by values** on status field | Status field must exist in output; Prometheus labels are not always separate columns |
| Need summary table by service | **Group by** on suitable table | Verify aggregation and cardinality; consider backend aggregation |
| Merge tables from multiple queries | **Join by field** when a valid common key exists | Wrong or missing keys can duplicate rows or drop data |

In the A/B metrics example, **filtering by refId** is cleaner and safer than splitting series by display name. If a data source/result format does not preserve refIds as expected, check **Table view**, **Query inspector**, and try another field filter or separate source panels. Never write a fragile regex on field names assuming it works across every data shape.

Transformation order matters too: **Reduce** can drop the time column, leaving subsequent transformations without the field they expected to filter. Filter data subsets first, then reduce or rename so results stay verifiable.

## 7. Dashboard Variables, Refresh, and Time Range

Suppose the dashboard has `service` and `env` variables. Query A in P0 can be updated to:

~~~promql
sum(
  rate(
    http_requests_total{
      service=~"$service",
      env=~"$env"
    }[$__rate_interval]
  )
)
~~~

And Query B to:

~~~promql
sum(
  rate(
    http_requests_total{
      service=~"$service",
      env=~"$env",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Here `$service` and `$env` are dashboard variables; `$__rate_interval` is a built-in variable commonly used when computing rates in Prometheus, selecting an interval suited to the time range and scrape interval. Before using them, create the variables and confirm their values match real labels. To display **each service separately** rather than summing selected services together, preserve the label in the aggregation, e.g. `sum by (service)(...)`.

When a viewer changes `service` or `env`, **P0** re-runs queries with the new parameters, and P1–P3 update from the new result. Target panels **cannot alter the source query with their own private variables**. If multiple panels must show different services simultaneously, either have P0 group results by service and filter on each target panel, or use separate source queries with explicit filters.

### Three Settings That Affect Reusability

1. **Time range:** Sharing a single 1-hour window works naturally. A panel needing 7 days or a different interval should be evaluated separately, because client-side aggregation/downsampling does not faithfully replicate a 7-day backend query.
2. **Refresh:** Auto-refresh or changing the time range updates source data. Target panels can refresh from P0, though total actual fetches still depend on page loads, caching, query engine behavior, and plugins.
3. **Query window:** Choosing `[5m]` vs. `[$__rate_interval]` is a calculation choice. Never treat two panels as "identical" if one uses a 1-minute window and another expects 30 minutes, even with the same metric name.

A UI organization note: do not make the entire dashboard depend on a source panel that admins could accidentally delete, rename confusingly, or leave in an unloaded state. Name it clearly, document dependencies, and test after layout changes, collapsing rows, or changing refresh modes in your Grafana version.

## 8. Performance Benefits: Measuring Instead of Guessing

Suppose four panels need datasets A and B. If every panel runs A and B independently, total logical queries can be substantially higher than one source panel running both queries while others reference it. Yet **one HTTP request does not always equal one PromQL query**: Grafana/backends may batch, cache, retry, or alter how results are fetched.

Therefore, the verification goal is:

> **With identical accurate visualization under identical conditions, duplicate backend query executions decrease and users experience no significant slowdown from client-side processing.**

### Comparison Workflow

1. Fix the time range and variables, and pause auto-refresh for repeatable measurements.
2. On the **unshared** baseline dashboard, use each panel's **Query inspector** and/or backend query metrics to record logical query count, response time, and payload size.
3. Build the shared version using P0 and the Dashboard data source as described; review P0's queries and verify P1–P3 render identically.
4. Refresh the dashboard under matching conditions; compare backend queries sent, load time, and signs of heavy browser processing.
5. Switch `service`, `env`, and time range; confirm every panel updates consistently without stale out-of-context values.
6. Record measurements and decide whether to keep or drop the optimization.

**Do not conclude "reduced by exactly N HTTP requests" solely by counting panels**, because request batching or caching may be involved. Query inspector inside a Dashboard-sourced panel may show different details than the source panel; for strict measurement, inspect actual A/B queries at the data source/proxy or backend query metrics.

### Why Could Sharing Make a Dashboard Slower?

An overly broad P0 can pull thousands of series just to serve several panels needing tiny aggregates. In that case, transferring payloads through Grafana and running client-side transformations repeatedly can cost more than running a few **backend-aggregated/filtered** queries. Watch for:

- **Cardinality:** series count from label combinations, especially `user_id`, `request_id`, or ID-embedded URLs.
- **Time range and step:** querying 30 days at high resolution generates massive data-point counts.
- **Result size:** Tables or logs returning thousands of rows inflate browser RAM.
- **Transformation count:** repeated joins, calculations, and reductions across many panels consume CPU time.
- **Correctness:** query optimization has zero value if it distorts segmentation or removes drill-down fidelity during investigations.

Sometimes splitting into **two or three scoped source panels** outperforms a single giant source panel for the whole dashboard.

## 9. Relationship to Metrics, Logs, and Traces

The Dashboard data source is not limited to PromQL thinking: its mechanism reuses a **result set from a populated panel**, so the same pattern applies to tables or series from other plugins, provided Grafana visualizations and transformations accept those data frames.

However, distinguish **sharing existing results** from **linking across signals**:

| Need | Suitable tool |
|---|---|
| Render the same metrics as Time series, Stat, and Table | Dashboard data source referencing a source metrics panel |
| Create multiple summary tables from one suitable Loki query result | Dashboard data source + transformations, if data volume is reasonable |
| Find specific logs at a spike timestamp | **Explore + Loki**, scoped by time/service |
| Open a trace by trace ID found in logs | Proper derived field/data link/correlations and **Tempo** |
| Jump from a metrics chart to an investigation dashboard | Data link/dashboard link preserving time range and variables when configured |
| Combine Prometheus, Loki, and Tempo queries with distinct contexts | Live querying data sources; Mixed or separate panels as appropriate |

For instance, a LogQL panel fetching raw log lines while other panels transform/count them client-side **cannot** replace a properly scoped, parsed, backend-aggregated Loki query. Likewise, fetching metrics from Prometheus will not create traces in Tempo: for end-to-end investigation, apps and collectors must emit telemetry sharing correlated labels and trace IDs.

What a good observability dashboard must preserve is **the ability to move from overview signals to detailed evidence**. Use the Dashboard data source to eliminate duplicate queries across similar views; use Explore, data links, and metrics–logs–traces correlations to move between different investigative questions.

## 10. Dependencies, Access Control, and Dashboard Maintenance

### Treat Referencing Panels as a Dependency Graph

P1–P3 depend on P0. Any edit to P0 can affect all downstream panels simultaneously:

- **Renaming P0:** depending on config/version, target panels usually store references by panel ID; still re-verify links after renaming/moving.
- **Deleting P0 or changing its data source/query:** P1–P3 may lose data or show wrong metrics.
- **Changing refId A/B or data frame structure:** refId filters on target panels may need updating.
- **Changing variables/time range:** verify data updates consistently across all referencing panels.
- **Export/import or provisioning:** after deploying dashboard JSON, verify panel IDs/references, actual source UIDs, queries, and variables; never assume every copy preserves links intact.

Put a clear description directly on the source panel, such as:

> **Shared query source for the Checkout dashboard.** Query A = total requests/s, B = HTTP 5xx/s. The Requests/s, HTTP 5xx/s, and Current HTTP 5xx/s panels consume this panel via the Dashboard data source. Review dependent panels before modifying A/B.

### Reuse Does Not Change Permission Boundaries

Dashboard viewers need valid permissions for the dashboard, folder, and data sources per your organization's Grafana edition/tier. Queried results can still hold sensitive data even when target panels hide columns or display only aggregates. **Never treat a data-filtering transformation as an access control mechanism.**

In multi-team or multi-tenant environments, enforce security at the data source/backend, organization permissions, or allowed query layer. Never pull multi-tenant data into P0 and rely on dashboard variables to "restrict" data visibility.

### Provisioning and Dashboard Edits

If dashboards are stored and deployed via JSON/provisioning/Git, keep **both the source panel and its consumers** in the same artifact and test after import. When editing in the UI, save changes to your organization's chosen source of truth so future deployments do not overwrite updates. Review source query changes as multi-panel impact changes.

## 11. Common Errors and Isolation

| Symptom | Possible cause | Resolution |
|---|---|---|
| `-- Dashboard --` missing in Explore | Dashboard data source is unavailable in Explore | Open the panel editor **inside a dashboard** |
| Panel P0 missing from source list | P0 unsaved, on another dashboard, or ineligible for reference | Save P0 and open target panel on the **same dashboard** |
| P1–P3 all show `No data` | P0 or underlying data source has no data | Check P0, Explore, time range, labels, and queries |
| P1 displays both A and B | Missing refId filter transformation | Add **Filter data by query refId** keeping only A |
| P2 displays "%" with huge numbers | Query B is 5xx/s, mistakenly assigned percent unit | Keep requests/s unit or add a true error-ratio query |
| P3 differs from P2's latest point | Different reduction, time range, or trailing null point | Compare `Last (not null)`, timestamps, and input frames |
| P1–P3 break after editing P0 | Changed refId, query, field name, or frame shape | Inspect target panels and transformations after the edit |
| Dashboard becomes slower | P0 returns too much data, heavy transforms/joins | Narrow query at source, split source panels, re-measure |
| Data does not update when switching variables | Variable unused in P0 query, or filter mismatches labels | Update query in **P0**, verify variable values and refresh |
| Panel links break after import | Source panel reference altered during export/import/edit | Inspect and reselect **Source panel**, save dashboard |

**Effective diagnostic order:** inspect query results in P0 → inspect selected refId/data in target panel → inspect transformations → check visualization/units → verify refresh behavior and dependencies.

## 12. Capstone Practice: Sharing Query Results and Verifying Accuracy

**Context:** A dashboard monitoring `checkout` has three panels repeating HTTP queries. Operators want to eliminate duplicate queries while keeping a traffic chart, an error chart, and a current-errors Stat.

### Tasks

1. Create or use a test dashboard with a Prometheus data source and an HTTP metric containing data.
2. Create source panel P0 with A = total requests/s and B = total 5xx/s; document labels, units, and the `rate()` window.
3. Create P1, P2, P3 using the **Dashboard data source**, selecting P0 and **All data**. Filter A/B using the appropriate transformation.
4. Configure P1/P2 as Time series and P3 as Stat with an appropriate reduction. Confirm P2 and P3 both consume result B with matching units.
5. Change the time range (e.g., 15 minutes, 1 hour); if variables exist, switch service and environment. Cross-check target panels against P0 and the matching queries in Explore.
6. Use Query inspector or backend metrics to check whether executed logical queries dropped when moving from three separate queries to sharing P0. Do not fabricate improvement numbers without actual measurements.
7. Temporarily modify one query in P0 in a controlled way, observe dependent panels, then revert. Explain why source changes require review.
8. Explain two concrete scenarios where the Dashboard data source should not be used, such as differing time ranges or overly broad data.

### Evidence and Pass Criteria

| Evidence | What to confirm |
|---|---|
| P0 contains queries A and B | Both queries run cleanly and return valid data |
| P1–P3 use `Dashboard → P0` | PromQL is not copied into target panels |
| P1 shows only A, P2/P3 only B | Transformations match refIds and goals |
| P3 uses `Last (not null)` | Value and unit fit the scenario |
| Cross-check after variable/time range changes | Data updates without stale out-of-context values |
| Before/after query comparison | Explanation grounded in measurements or measurement limits |
| Dependency note | Maintainers understand which panels break if P0 changes |

### Self-Evaluation Questions

1. Why does duplicating a panel not equal reusing **query results**?
2. A source panel has three queries A, B, C; if a target panel needs only B, which step prevents displaying A/C?
3. When a dashboard needs two different time ranges for comparison, should both panels be forced onto one shared result set? Why?
4. Why is seeing the same chart insufficient to conclude the backend received fewer queries?
5. After deleting a source panel, what must be checked and updated on panels using the Dashboard data source?
6. Does a transformation hiding the `user_id` field suffice to protect multi-tenant data? Where must boundaries be enforced?

## 13. Technical Choice Summary

Use the **Dashboard data source** when multiple panels on the **same dashboard** need different visualizations or post-processing of the **same query result**. Maintain the queries in the source panel, select the right source panel and **All data** in target panels, and apply per-panel filtering, reductions, and visualization options. Verify time ranges, filter variables, query refIds, and dependencies whenever editing the dashboard.

If panels require different query contexts, additional data, or backend-native aggregations, query the appropriate data source directly. In observability dashboards, result reuse should serve the ultimate goal: accurate metrics, sensible backend load, and an unbroken path from anomalous numbers to logs, traces, and investigative evidence.

### Official References

- [Grafana documentation — Data sources: Dashboard](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana documentation — Share query results with another panel](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/share-query/).
- [Grafana documentation — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana documentation — Filter and group by / Dashboard data source](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/filter-group-by/).
