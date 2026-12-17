# Sorting, Filtering, and Pagination Within Table Capabilities

## 1. Lesson Objectives

In the **Tables and Lists** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, tables (*Table visualization*) help operators compare multiple entities using specific metrics and attributes. Rather than reading a line chart to see when errors occurred, a table answers: **which service has the most 5xx errors**, **which instance is DOWN**, **which logs belong to a request**, or **the top N entities to handle first**.

This lesson focuses on three seemingly simple operations that directly affect incident investigation conclusions: **sorting**, **filtering**, and **pagination**. Learners must distinguish operations executed **on rows already loaded into Grafana** from operations executed **at the backend before returning data**.

After completing this lesson, learners can:

1. Choose Table when reading rows and columns, and design data fields with clear types, units, labels, and timestamps.
2. Sort rows using column headers, the **Sort by transformation**, or `ORDER BY`/equivalent syntax at the source.
3. Filter by columns, **Filter data by values**, dashboard variables, and query conditions without confusing filtering scopes.
4. Enable Table pagination (when supported by the version) and distinguish **UI pagination** from **LIMIT/OFFSET or server-side pagination**.
5. Order transformations properly so critical rows are not dropped before filtering or taking top N.
6. Handle large tables, high label counts, nulls, numeric/string types, refreshes, and constraints from Prometheus, Loki, Tempo, SQL, or compatible plugins.
7. Build a service error triage table, explain where every row originates, and verify results in Explore.

> **Practice scope:** illustrative metric names, labels, SQL tables, and values in this lesson are not guaranteed to exist in the learner's environment. To follow along, Grafana needs working data sources with sufficient query permissions; Prometheus, Loki, or Tempo must **actually ingest data** first. Grafana versions and individual plugins may present slightly different UI options.

## 2. Why Can a Table Lead to Wrong Conclusions?

Suppose the `Checkout — Incident Triage` dashboard displays illustrative data:

| service | requests/s | 5xx % | p95 latency (ms) | last data seen (UTC) |
|---|---:|---:|---:|---|
| catalog | 310 | 0.1 | 140 | 2026-12-08 03:15 |
| checkout | 185 | 4.2 | 420 | 2026-12-08 03:15 |
| payments | 62 | 0.8 | 610 | 2026-12-08 03:14 |
| profile | 44 | 1.2 | 220 | 2026-12-08 03:15 |

These numbers are **for illustration only**; they are not real query results from a live system. With the same four rows:

- Sorting descending by `requests/s` puts `catalog` first, suitable for finding high-traffic services.
- Sorting descending by `5xx %` puts `checkout` first, suitable for finding high-error-rate services.
- Sorting descending by `p95 latency` puts `payments` first, suitable for prioritizing latency investigations.
- Filtering `5xx % >= 1` leaves only `checkout` and `profile`; this is a **conditional subset**, not "only two services in the system have errors."
- Viewing page one of a table across hundreds of services **does not mean** all services were inspected.

**Key takeaway:** A table does not decide which incident matters most. **Sort order, filters, time range, and result limits** must align with the question under investigation.

### 2.1. Four Levels of Data Control

~~~mermaid
flowchart LR
    A[(Prometheus / Loki / Tempo / SQL)] -->|Query + time range + limit| B[Data frame returned to Grafana]
    B -->|Transformations:<br/>filter, map fields, sort, limit| C[Panel rows and columns]
    C -->|Table interaction:<br/>column sort/filter| D[Displayed rows]
    D -->|Pagination / scrolling| E[Current page]
~~~

A **backend filter** reduces data sent over the network; a **transformation filter** operates only on what the query **already returned**; a **UI column filter** typically helps viewers narrow already-loaded data without necessarily re-querying the backend. Display pagination **does not fetch unqueried data automatically**.

## 3. Designing Meaningful Table Data

Table consumes data represented by a data source/plugin as one or more **data frames**. Each frame has fields, data types, and rows. Some queries return **tabular** results directly; time series from Prometheus/Loki may need **Instant** mode, Table format, or transformations to build per-service rows.

### 3.1. Choosing Columns from Operational Questions

For a failing-service triage table, useful columns may include:

| Column | Recommended type | Unit | Role |
|---|---|---|---|
| `service` | String | None | Row identifier, used for filtering/drilldown |
| `request_rate` | Number | requests/sec | Traffic scale |
| `http_5xx_pct` | Number | Percent (0–100) if query returns 0–100 | Relative error level |
| `http_5xx_count` | Number | events in defined window | Absolute error level |
| `p95_ms` | Number | milliseconds | p95 latency |
| `last_seen` | Time | UTC timestamp, with timezone display | Assess data freshness |

Numeric values must stay **Number type**, not converted into strings like `"9.5%"` or `"120 ms"` at the backend if numeric sorting is required. Let Grafana **format Units** over raw numbers; if a column is a string, sorting may compare **lexicographically**: `"100"` sorts before `"9"` in dictionary order.

Field names should clearly separate `errors_5xx_5m` from `errors_5xx_per_second`; those two quantities are not equivalent. Each row should reflect the same service/tenant scope and an appropriate time window, especially when combining multiple data sources.

### 3.2. Having Many Rows Does Not Mean Data Is Complete

A query may have applied `topk(20, ...)`, backend SQL may have `LIMIT 100`, or Loki may return a log line limit. When a table shows 20 or 100 rows, that may be a **source-truncated dataset**. State this clearly in the title or description: "Top 20 services by 5xx errors in 1h", instead of "All services".

## 4. Sorting: Interactive Table, Transformation, or at Source?

**Sorting** determines row order by one or more fields. Before choosing a mechanism, decide whether you want an **ad-hoc viewing order** or a **reproducible default order**.

### 4.1. Sorting by Column Header in Table

In Table versions supporting this interaction, viewers can **click a column header** to sort ascending/descending; exact interaction and multi-column sort support vary by version.

For example:

1. Click the `http_5xx_pct` column header.
2. Select/toggle **Descending** to bring high error rates to the top.
3. Re-read the title, sort indicator arrow, unit, and number of returned rows.
4. If pagination is enabled, confirm page 1 reflects the selected order.

This is a useful exploratory action, but **do not treat a header click as a saved default configuration for all users**. To ensure a table always opens in a consistent order, configure sorting in the **query** or **Sort by transformation** and verify after reloading the dashboard.

### 4.2. Sort by Transformation

In the panel editor, **Transform data** includes a **Sort by** transformation in supported versions. Select a field (e.g., `http_5xx_pct`), pick ascending or descending order, and verify the rendered table.

Useful when:

- The query has no `ORDER BY`, such as data frame outputs from certain plugins.
- You need a persistent default "highest-error service on top" after panel reload.
- You want to sort after filtering a returned set of rows.

**Limitation:** transformations only process rows **already returned by the backend**. If a query returned the top 10 by traffic, `Sort by error_rate` cannot discover a service with high errors that **was not in the initial top-traffic set**.

### 4.3. Sorting Directly in the Backend Query

When supported by the data source, prefer **query-side sorting** for large datasets or when paired with `LIMIT`.

**Illustrative PostgreSQL:**

~~~sql
SELECT
  service,
  COUNT(*) AS request_count,
  COUNT(*) FILTER (
    WHERE status_code >= 500 AND status_code < 600
  ) AS errors_5xx
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = 'prod'
GROUP BY service
ORDER BY errors_5xx DESC, service ASC
LIMIT 100;
~~~

This is sample SQL executed via the Grafana PostgreSQL plugin; it assumes table `request_events` has columns `service`, `status_code`, `environment`, and `observed_at` (with an appropriate timestamp type). The `$__timeFilter` macro belongs to Grafana and does not run verbatim outside the query editor.

`ORDER BY errors_5xx DESC, service ASC` puts services with the most errors first, then uses the service name to **break ties**, making order predictable. `LIMIT 100` caps results at **100 rows** in the backend: if the database has 5,000 services, the table receives at most 100 services in this order.

**Prometheus** provides vector sorting functions such as:

~~~promql
sort_desc(
  sum by (service) (
    rate(http_requests_total{environment="prod",code=~"5.."}[5m])
  )
)
~~~

`sort_desc()` is useful when fetching an **instant vector** to display a ranking table at one point in time. For **range queries**, series ordering on a graph does not behave like SQL `ORDER BY` rows; use the panel's appropriate query mode/transformations. The metric name and labels above are examples and must be checked against the real system.

### 4.4. Sort by Raw Values, Not Formatted Presentation

Displayed fields like `3.2%`, `900 ms`, or `1.1 GiB` must actually be stored and sorted by their **underlying raw numbers**. Units, decimals, thresholds, and value mappings are **display layers**. If the backend or a transformation turns a numeric field into formatted strings, sorting can lose numerical accuracy.

For timestamps, use the **Time type** instead of local time strings without timezones. Two viewers in different time zones may see different local clock times, yet the actual instant and chronological order must remain consistent.

### 4.5. Null, NaN, and Tied Rows

Verify whether your version/plugin places null/NaN values at the top or bottom of the table. When you need a deterministic default or server-side paging, define an explicit policy—such as SQL `NULLS LAST` (if supported by the backend) and a unique tie-breaker column at the end. **One sort does not prove data completeness**, especially with row limits and continuous refreshes.

## 5. Filtering: UI Column, Transformation, Variable, and Backend

**Filtering** selects **rows matching a condition**. Filters can be applied at several layers with different scopes of impact.

| Filter layer | Example | When to use | What it cannot do |
|---|---|---|---|
| **Table column filtering** | Show only rows where `service` contains `checkout` | Quick exploration on already-loaded table | Does not fetch rows already excluded by the backend |
| **Filter data by values transformation** | Keep `http_5xx_pct >= 2` | Define important rows at panel level | Does not reduce data transferred from backend to Grafana |
| **Filter fields by name / Organize fields** | Hide column `internal_id` | Select visible columns, not filter rows | Does not stop backend from returning the field if queried |
| **Dashboard variable / filter input in query** | Select `environment=prod` | Let viewers change backend scope via selection | Not an authorization mechanism |
| **Condition inside backend query** | SQL `WHERE`, PromQL label selector, LogQL stream selector | Trim data early, supports large scale | Works only when labels/columns and data exist |

### 5.1. Enable Interactive Column Filtering

In Table versions that support it, open **Edit panel → Table options**, find **Column filter / Column filtering** (or equivalent label), enable it, and save the panel. Viewers can use the filter icon in column headers to pick values or set conditions based on field type and version capabilities.

**Practice:** on string field `service`, filter for `checkout`; on numeric field `errors_5xx`, test a greater-than-0 condition if provided. Observe the remaining row count and active filter indicator. To return to the full **loaded dataset**, clear the filter condition.

Button names, offered filter types, condition combinations, and per-user state persistence vary across versions/plugins. **Do not assume every filter option triggers a backend query.** Use Query inspector/Network if you need to confirm whether a new request was sent.

### 5.2. Filter Data by Values Transformation

Suppose a dashboard should always list only services with an error rate of **at least 2%**:

1. Open the panel editor and select the **Transform data** tab.
2. Add the **Filter data by values** transformation.
3. Choose field `http_5xx_pct`, numeric condition **Greater than or equal** (or equivalent), and threshold `2` when the query returns percentages on a 0–100 scale.
4. Verify the retained rows; document in the panel title "Services with 5xx ≥ 2%".

If the query returns ratios in **0–1**, the threshold must be `0.02`, not `2`. **Display Unit** does not magically convert values evaluated inside filter expressions.

**Performance note:** transformation filtering happens **after receiving the data frame**. If the source returns 100,000 rows, Grafana still has to download and process that entire payload. For large results, pushing filter conditions down to the backend is much more efficient.

### 5.3. Filter Directly at the Source

**PromQL label selection:**

~~~promql
sum by (service) (
  rate(
    http_requests_total{environment="prod",service=~"checkout|payments",code=~"5.."}[5m]
  )
)
~~~

This example computes **HTTP 5xx rate per second** for two matching services, not **absolute error counts**. If only one service is needed, `service="checkout"` is simpler and easier to manage than regex. Never pass untrusted strings directly into regex without sanitization.

**LogQL stream selection followed by content filter:**

~~~logql
{environment="prod",service_name="checkout"} |= "ERROR"
~~~

This expression yields data only if Loki has ingested logs carrying those labels. In Loki, **label selector** and **log pipeline filter** are two distinct stages; narrowing the stream first before filtering message content reduces how much log data must be scanned.

**SQL:**

~~~sql
SELECT service, status_code, observed_at
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = 'prod'
  AND status_code >= 500
  AND status_code < 600
ORDER BY observed_at DESC
LIMIT 100;
~~~

SQL filters rows **before** returning them to Grafana, alongside a 100-row cap. For large datasets, query-side filtering is generally preferable to relying solely on interactive column filters.

### 5.4. Dashboard Variables Do Not Replace Access Control

A dashboard variable like `$environment` or `$service` can select labels and dynamically adjust queries. **Variables are not authorization boundaries**: hiding production or a tenant from a dropdown does not prevent users from querying that data. Configure RBAC, data source permissions (where available), and backend/tenant controls accordingly.

When using variables in SQL, use the interpolation/escaping mechanisms supported by the plugin, restrict valid value sets, and avoid constructing queries via raw concatenation of arbitrary input. Inspect the actual query Grafana sends via Query inspector whenever anomalies appear.

## 6. Pagination: Seeing Multiple Pages Does Not Mean the Backend Has All Data

A table with 200 rows at 20 rows per page produces **10 pages** if all 200 rows were loaded and no filter reduces the row count. Yet how pagination behaves depends on **which layer implements it**.

### 6.1. Pagination Inside Table Visualization

When your Table version offers **Enable pagination / Pagination** in **Table options**, you can toggle it to split **currently displayed** data into pages. Some versions let you pick rows per page, while others auto-size based on panel height/config. If this option is absent in your environment, use scrolling or another suitable pattern/extension; **do not assume every Grafana version has identical pagination UI**.

Workflow:

1. Open the Table panel, locate the pagination option, and enable it if available.
2. Confirm the table has a sensible default sort order; put highest-risk rows first when triaging.
3. Verify rows per page, total pages, and any active column filters.
4. Step through pages and check that rows do not duplicate or skip inexplicably within the **same loaded result**.
5. If auto-refresh is active, data may change between page views; check the time range and refresh timestamps when comparing two pages.

**Important:** UI pagination primarily splits **results already present in the panel**—it does not issue follow-up queries to fetch row 101 if the backend returned only 100 rows. Pagination is not a workaround for missing data caused by `LIMIT`, `topk`, retention, or backend caps.

### 6.2. The Misleading "5 Pages" Example

Suppose a database holds **10,000 services**, yet the query runs:

~~~sql
SELECT service, COUNT(*) AS errors
FROM request_events
WHERE status_code >= 500 AND status_code < 600
  AND $__timeFilter(observed_at)
GROUP BY service
ORDER BY errors DESC, service ASC
LIMIT 100;
~~~

The table receives **at most 100 services**. If Table shows 20 rows/page, it renders **at most 5 pages**. Page 5 is not the last page of **10,000 services in the database**; it is the last page of the **100 services returned by the query**.

Title the panel **Top 100 services — 5xx events in selected period**, not "All services". If only 70 services had HTTP 5xx during the window, the query may return 70 rows rather than padding 30 zero-error rows.

### 6.3. Backend Pagination: LIMIT/OFFSET and Cursors

When browsing massive datasets, backends can support **LIMIT/OFFSET**, cursor, or **keyset pagination**. That is a feature of the **query/API/backend**, not something Table's Pagination toggle automatically sets up.

PostgreSQL example using a deterministic sort order:

~~~sql
SELECT
  event_id,
  observed_at,
  service,
  status_code
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = 'prod'
ORDER BY observed_at DESC, event_id DESC
LIMIT 25 OFFSET 50;
~~~

This query fetches up to **25 rows after skipping the first 50 rows in order**—effectively "page 3" if pages are defined as 25 rows with unchanged filters. `event_id` is an illustrative unique key used to break ties when multiple events share `observed_at`.

To let users actually change "backend pages," you need a **mechanism to update OFFSET/cursor and re-run the query** supported in your tooling. Turning on UI pagination **does not rewrite SQL automatically** and does not turn a standard Table panel into a full backend paging engine.

**OFFSET caveats:** at deep page offsets, the database may have to scan and discard many rows before returning results; new inserts occurring between page loads can also cause rows to repeat or shift out of view. For large event streams needing consistent paging, consider **cursor/keyset** pagination on a stable ordered key alongside a snapshot/time-range policy if the data source/API allows it.

### 6.4. Filters and Pagination Must Work Together

The logical order is **filter the target dataset → sort → take the page slice**. If a query already applied `LIMIT 20` before the viewer filters `"service=checkout"`, the UI filter searches only within those 20 rows; it cannot prove checkout has no data across the entire backend.

## 7. Prometheus Lab: Error Service Leaderboard

### 7.1. Prerequisites

You need a Prometheus data source with an HTTP request counter metric and corresponding `service`/`code` labels. If your system uses `http_server_requests_seconds_count`, `status`, or `status_code`, adapt the query to **real metrics** and verify units. **Without metrics, there are no results**, even if the Table UI is configured correctly.

Suppose the question is: **“Which 20 services had the highest estimated 5xx requests over the past hour, evaluated at the end of the time range?”**

### 7.2. Using PromQL for Top N Limiting

Select the Prometheus data source in **Explore**, switch to **Instant query** at the end of the analysis window (per your UI/plugin), and run:

~~~promql
topk(
  20,
  sum by (service) (
    increase(
      http_requests_total{environment="prod",code=~"5.."}[1h]
    )
  )
)
~~~

Explanation:

1. `http_requests_total` is a counter; `increase(...[1h])` estimates the increase over the 1 hour preceding the **evaluation timestamp**, and may yield decimals due to extrapolation.
2. `sum by (service)` sums series sharing a service; valid when each request is counted once across participating series.
3. `topk(20, ...)` retains at most 20 services with the largest values **at the evaluation timestamp**.
4. This is **top 20 by 5xx error count**, not top 20 by error ratio; high-traffic services can rank at the top despite a low error percentage.

When run as a **range query**, which series appear in `topk` can change at every evaluation step; the total unique services across the entire time range can exceed 20. To get **one row per service** for a point-in-time ranking table, prefer **Instant** and verify the plugin's return format.

### 7.3. Displaying as a Table

1. Go to **Dashboard → Add visualization**, select Prometheus, and paste the verified expression from Explore.
2. Choose **Table** visualization; enable Instant query/appropriate Format if required by the plugin so each series yields one value.
3. If the `service` label sits inside labels or separate series/frames, use **Labels to fields** or an appropriate transformation to turn `service` into a column while keeping numeric `Value`. The exact conversion depends on the plugin's returned data structure.
4. Use **Organize fields by name** or equivalent to rename `Value` to `estimated_5xx_1h`, keep `service`, and hide unnecessary fields.
5. Set **Unit: short/none** for the estimated count and title the panel **Top 20 services by estimated 5xx in 1h**.
6. Use **Sort by** descending on `estimated_5xx_1h` if a panel-level default order is needed; even with `topk`, verify how the plugin/Table orders rows.
7. Enable **Column filter** or **Pagination** if supported by your version, and test interacting with the table.

**Expected result:** at most 20 rows (when up to 20 services emit matching metrics), each showing service name and estimated 5xx errors in 1h. Services emitting no 5xx series may **be absent**, rather than automatically appearing with 0.

### 7.4. The Trap: Filtering After Top N

If the source has 500 services and `checkout` ranks 21st by 5xx errors, `topk(20,...)` **does not return a checkout row**. Turning on Column filter for `service=checkout` then shows an empty table. This **does not mean checkout has zero errors**.

To inspect checkout specifically, **push the filter into PromQL before topk** or run a dedicated query:

~~~promql
sum(
  increase(
    http_requests_total{environment="prod",service="checkout",code=~"5.."}[1h]
  )
)
~~~

When pivoting from a risk leaderboard to a single service, adjusting the source query is far more reliable than UI filtering a top-N set.

## 8. SQL Lab: Multi-Column Table with Sort and Pagination

For a PostgreSQL data source, a multi-column summary table can be built in a single query. Assume a request events table exists:

~~~sql
-- Illustrative schema; no new table creation required in this lesson:
-- request_events(
--   event_id bigint, observed_at timestamptz,
--   environment text, service text, status_code int
-- )
~~~

### 8.1. Filtering and Aggregating in the Database

~~~sql
WITH per_service AS (
  SELECT
    service,
    COUNT(*) AS requests,
    COUNT(*) FILTER (
      WHERE status_code BETWEEN 500 AND 599
    ) AS errors_5xx,
    MAX(observed_at) AS last_request_at
  FROM request_events
  WHERE $__timeFilter(observed_at)
    AND environment = 'prod'
  GROUP BY service
)
SELECT
  service,
  requests,
  errors_5xx,
  ROUND(100.0 * errors_5xx / NULLIF(requests, 0), 2) AS error_pct,
  last_request_at
FROM per_service
ORDER BY errors_5xx DESC, service ASC
LIMIT 100;
~~~

**Meaning:** aggregates by service over the **dashboard time range**, counting requests, HTTP 5xx count, percentage error rate, and **last request timestamp**; sorted by **absolute error count** then service name; returning up to 100 services. `last_request_at` is **not** the "last 5xx error timestamp," because `MAX(observed_at)` runs across **all requests** in scope.

Configure Table Units and names: `requests` as count; `errors_5xx` as count; `error_pct` as Percent (0–100); `last_request_at` as Time. If `observed_at` is stored without timezone information, verify how the data source interprets instants before trusting chronological order.

### 8.2. Sorting by a Different Goal

To prioritize services with **high error rates**, change the query sort to:

~~~sql
ORDER BY error_pct DESC NULLS LAST, service ASC
LIMIT 100;
~~~

This is a **replacement for the trailing ORDER BY/LIMIT in the query above**, not a standalone SQL statement. When `requests` is tiny, a service with 1 error out of 1 request hits 100% yet may be lower priority than a service with 500 errors out of 10,000 requests. Triage rules normally combine **rate, count, and traffic** rather than relying on a single column.

### 8.3. Log Investigation Table and Page Count

To inspect request events chronologically:

~~~sql
SELECT
  event_id,
  observed_at,
  service,
  status_code
FROM request_events
WHERE $__timeFilter(observed_at)
  AND environment = 'prod'
  AND status_code >= 500
  AND status_code < 600
ORDER BY observed_at DESC, event_id DESC
LIMIT 200;
~~~

With **200 returned rows**, UI pagination at 25 rows/page (if that setting is available) yields up to **8 pages**, yet you cannot view the 201st failing request by flipping pages of the same result. Additional queries or backend paging are required to fetch more data.

### 8.4. Keep Query and Table Aligned to the Same Time Range

The dashboard time range should be stated explicitly, e.g., `2026-12-08T03:00:00Z` → `2026-12-08T04:00:00Z`. Under auto-refresh, the Top 100 result can shift every few minutes; if an investigator is comparing across pages, an **absolute time range** stabilizes the window. Even then, if historical data is ingested late or modified, two queries may still return different rows; strict paging at scale requires backend consistency guarantees.

## 9. Loki and Tempo: When Does Table Fit Better Than Logs/Traces?

### 9.1. Loki: Summary Table by Service

From Loki, you can run a metric query counting log lines containing `ERROR` over 15 minutes:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="prod"} |= "ERROR" [15m]
  )
)
~~~

With Instant mode/compatible plugin formatting, results can render as a Table: each row is a service, and the value is **log line count in the 15-minute window**. Sort descending to prioritize noisy services emitting ERRORs; set **Unit: log lines / 15m**, and do not call it "failing requests."

If the goal is reading **individual log lines** with timestamps, labels, and trace IDs, the **Explore Logs** interface is usually better because of dedicated log rendering, line expansion, and surrounding time context. Table fits only when the plugin outputs appropriate row/column structures and viewers genuinely need a list/summary.

### 9.2. Tempo: Trace List Table

Some trace search queries can return a list of traces with timestamp, duration, root service, status, or metadata; Table rendering capabilities depend on the **Tempo plugin, Grafana/Tempo version, and API**. Do not assume every Tempo search exposes the same column set or supports backend sort/pagination through Table.

To inspect a known trace, **Explore → Tempo by Trace ID** or the dedicated trace waterfall is typically better than a Table. If you must build a table of trace candidates, bound the time range and search criteria, and check whether sampling, retention, or search return limits skew the results.

### 9.3. Do Not Mix Semantically Different Results into One Table

When joining data frames from Prometheus, Loki, Tempo, or SQL, ensure an explicit **join key** (service, environment, tenant, time bucket, trace ID) and understand the join behavior. Joining a 5-minute metrics time series with a 15-minute log aggregate solely by service name can produce meaningless rates or counts.

Grafana transformations such as **Join by field**, **Merge series/tables**, **Labels to fields**, **Group by**, or **Reduce** can help depending on data types. Verify execution order, join keys, and cardinality to avoid multiplying rows when both sources contain multiple entries per key. **Transformations do not replace collecting telemetry properly at the source.**

## 10. Transformation Order Determines Which Rows Survive

Grafana transformations typically execute **in their configured order** over data frames returned by queries. Placing `Limit` too early can silently discard critical rows.

### 10.1. Recommended Order for a Top-N Table

~~~mermaid
flowchart TD
    Q[Backend returns reasonably bounded result] --> A[Convert labels / fields to table if needed]
    A --> F[Filter data by values<br/>filter rows by condition]
    F --> S[Sort by<br/>order by priority]
    S --> L[Limit<br/>select top N rows]
    L --> O[Organize fields / Unit / Overrides<br/>rename, hide columns, format]
    O --> P[UI column filter / sorting / pagination<br/>on loaded rows]
~~~

Suppose you want the **10 services with the highest error_pct among services with at least 100 requests**:

1. Query returns `service`, `requests`, `error_pct` for a source-bounded set of services.
2. **Filter data by values:** `requests >= 100`.
3. **Sort by:** `error_pct` descending.
4. **Limit:** 10 rows.
5. Set an accurate title: "Top 10 error rate — services with ≥100 requests".

If you flip this to **Limit 10 before Filter**, you only filter the **top 10 rows of the previous order**, potentially excluding qualifying services. If the query **already applied LIMIT 10 at the backend by another criterion**, transformations cannot recover rows that were cut.

### 10.2. What to Verify in a Transformation Chain

- **Filter fields by name** selects **columns**; to filter **rows**, use **Filter data by values** or a query condition.
- **Organize fields** can rename fields. A subsequent Sort by transformation must reference the field name **as it exists at that point**; reordering transformations can break field matching.
- **Reduce** collapses multiple timestamps into a single value; choosing `Last` vs. `Max` must match the question ("latest" differs from "peak during period").
- **Join by field** can multiply rows or introduce nulls on mismatches; never sort and paginate a joined table before verifying keys.
- **Limit** only truncates data **already present at the transformation layer**, not backend permissions or query quotas.
- UI sorting/filtering can temporarily alter display order without changing the saved pipeline; verify via **dashboard reload**.

### 10.3. Query-Side Processing Remains Priority for Very Large Data

If a table spans hundreds of thousands of events, pushing **filtering, aggregation, sorting, and limits** down to Prometheus/SQL/Loki/appropriate backends reduces returned payloads far more effectively than client-side transformations. It also cuts memory usage, rendering CPU, and Grafana response latency.

## 11. Complete Table Walkthrough

### Step 1 — Verify the Query in Explore

Choose the right data source and time range and run the base query; verify at least one valid value, label, and timestamp. For Prometheus or Loki metric queries, consider Instant when wanting **one row per service**. For SQL, verify `WHERE`, `GROUP BY`, and `ORDER BY`.

### Step 2 — Create the Table Panel

Go to **Dashboards → Add visualization**, pick the data source and verified query, and set **Visualization: Table**. If data arrives as multiple series, apply the needed transformations to turn labels or values into columns. Verify whether results show **one row per entity** or multiple rows per timestamp.

### Step 3 — Set Column Names and Units

In **Field options/Standard options** and **Overrides** (exact names/locations vary by version):

- Set clear `Display name` values: `service`, `5xx in 1h`, `error rate (%)`, `last seen (UTC)`.
- Pick numeric units: count, req/s, percent 0–100, or milliseconds matching the query.
- Use **Cell options** such as Colored text/background, Gauge/Gradient gauge, Data links, or value mappings when supported by your version; avoid colors that obscure actual numbers.
- Hide columns unhelpful to viewers, but **do not confuse hiding a column with stopping the backend from returning the data**.

### Step 4 — Set Default Sort Order

Choose the priority field, e.g., `errors_5xx` descending. When ties are possible, set a secondary sort if supported by the backend. Practice re-sorting by name/error rate in the UI and observe the change; then reload to confirm which order is persisted.

### Step 5 — Enable Column Filtering When Needed

If **Column filter** is available, enable it and test filtering `service=checkout`. Clear the filter and compare row counts. For large tables, filter further in the backend query or via dashboard variables to avoid loading excessive data.

### Step 6 — Enable Pagination If Available

In **Table options**, find **Pagination** and turn it on. Check how many pages can be navigated, while keeping query limits in mind: `LIMIT 100`, `topk(20)`, or log limits **do not vanish** when pagination is turned on.

### Step 7 — Save Dashboard and Test Two Scenarios

1. **Triage:** highest-error services should appear at the top as soon as the dashboard opens.
2. **Targeted lookup:** locate `checkout` even if it falls outside the top N.

Scenario (1) requires an appropriate default sort. Scenario (2) may require a **backend filter** or dedicated query rather than searching inside a top-N table. For shared dashboards, test with an actual **Viewer/Editor** account; admin success does not guarantee others can query the same source.

## 12. Permissions, Sensitive Data, and Performance

### 12.1. Never Query All Data into a Table and Hide It Afterward

If a table queries records containing PII, tokens, or unauthorized tenant data, **hiding columns**, column filters, or pagination **are not** reliable security controls. Users with query permissions can access that data through other paths. **Restrict scope at the data source/backend**, enforce access controls, and mask/strip sensitive fields in pipelines.

When configuring data links on `service` or `trace_id`:

- Open only vetted target dashboards/Explore views with the right data source UID/tenant.
- Avoid placing tokens, secrets, or personal data in URL query strings.
- Do not trust arbitrary log content as a safe redirect URL; use interpolation/encoding mechanisms supported by Grafana.

### 12.2. Reducing Query and Rendering Costs

| Risk | Recommended practice |
|---|---|
| SQL scanning the entire events table | Filter by time range/tenant first; proper indexes; intentional aggregation and LIMIT |
| High-cardinality Prometheus queries | Aggregate by useful labels; avoid tables keyed by `request_id`, raw URLs, or user IDs |
| Overly broad Loki queries | Narrow stream labels, small time range, text filters; set reasonable log query limits |
| Excessive data frames/columns | Fetch only needed data; minimize heavy joins/transforms; cap returned rows |
| Sorting a million rows after download | Push `ORDER BY` + `LIMIT`/topk down to backend |
| Enabling pagination expecting faster queries | UI pagination only slices displayed results; still measure fetched volume |
| Frequent refreshes shifting table order | Use sensible refresh rates; use an absolute time range when comparing snapshots |

### 12.3. Query Inspector Is Your Evidence

When suspecting the Table dropped rows:

1. Run the query in **Explore** with the exact data source UID and time range.
2. In the panel, open **Inspect / Query inspector** depending on version; check the request and returned row/field counts.
3. Look for caps such as `topk`, `LIMIT`, log line limits, `Limit` transformations, and active filters.
4. Temporarily disable filters/transformations following the **lab** workflow to isolate which step drops rows.
5. Compare raw row counts against post-transformation row counts and UI page row counts.

Inspector output can include internal URLs and sensitive data. Before filing tickets, share only what is necessary and scrub secrets/PII.

## 13. Diagnosing Common Issues

| Symptom | Possible cause | Fix |
|---|---|---|
| Table sorts `100` before `9` | Values are strings, not numbers | Keep/convert to Number; use unit formatting instead of string concatenation |
| "Top 10 errors" table misses a failing service | Query topk/limit uses another criterion or filters after limit | Check source query, reorder filter/sort/limit; query the service directly |
| Column filter does not find an existing service | Service was excluded from backend query results | Adjust source query/time window; do not just adjust UI filter |
| Pagination enabled but only a few pages exist | Backend limit or `Limit` transform already capped rows | Check raw row count and Top N title |
| Flipping pages shows shifted or duplicate rows after refresh | Results are updating; sort has tied rows | Use absolute time range, deterministic secondary `ORDER BY` key, consider snapshots |
| Deep SQL OFFSET runs very slowly | Database must skip many rows | Index, filter earlier, use keyset/cursor if supported by backend |
| Table shows multiple rows for the same service | Data has multiple timestamps/labels or a one-to-many join | Use Instant/Reduce/Group by with a clear key |
| Error rate table exceeds 100% | Formula error or Percent 0–1 vs. 0–100 mismatch | Inspect PromQL/SQL and Unit configuration |
| Date sorting is wrong | Field is a local time string with ambiguous timezone | Use Time-typed timestamp and proper UTC/offset |
| Filter returns only "No data" | Wrong label, empty query, no ingest, or upstream frame was truncated | Remove filters one by one, check Explore and backend |
| Table is very slow despite showing 20 rows/page | Query loads huge row counts; pagination is UI-only | Reduce data at backend, push filter/aggregation/limit to query |
| Viewer sees no data while Admin does | Missing data source/backend/tenant permissions, not a pagination bug | Check RBAC, data source permissions, and backend privileges |
| Cell color indicates error when value is 0 | Threshold/value mapping uses wrong unit or range | Check raw value, mappings, thresholds, and unit |

## 14. Practice Exercises and Self-Assessment

### Exercise A — Distinguish Three Sort Types

Given an illustrative list of services:

| service | errors_5xx | error_pct |
|---|---:|---:|
| checkout | 280 | 4.2 |
| payments | 50 | 8.0 |
| catalog | 20 | 0.5 |
| profile | 30 | 3.0 |

**Tasks:** (1) sort descending by `errors_5xx`; (2) sort descending by `error_pct`; (3) explain why the first and second tables should not share the title "Top services".

**Guidance:** (1) checkout → payments → profile → catalog; (2) payments → checkout → profile → catalog. Prioritization criteria differ: **absolute error count** vs. **error ratio**.

### Exercise B — Filtering After Top 20

Prometheus returns the 20 services with the most errors, while `checkout` ranks 21st. A user sets column filter `service = checkout` and sees an empty table.

**Question:** Can you conclude checkout has zero 5xx errors? What is the right action?

**Guidance:** No. The UI only filters the 20 loaded services. Query checkout specifically or apply the service selector **before topk limiting**; verify time range and labels.

### Exercise C — Calculate Page Count

A database has 12,000 events, a `LIMIT 200` query returns 200 rows, and Table displays 25 rows/page.

**Question:** How many pages can the viewer browse in the **current result**? Can they see event 201 by turning to page 9?

**Guidance:** 8 pages; **no**. Fetching additional data requires another backend/query mechanism, not just UI pagination.

### Exercise D — Wrong Transformation Order

Goal: get the 10 services with the highest error rate considering only services with ≥100 requests. The panel author configured `Sort by error_pct DESC → Limit 10 → Filter requests >=100`.

**Task:** Fix the order and explain the harm of the original order.

**Guidance:** **Filter requests ≥100 → Sort by error_pct DESC → Limit 10**. Limiting before filtering drops low-traffic services afterward, leaving fewer than 10 rows and missing qualifying services below the initial cutoff.

### Exercise E — Diagnose Data vs. Permissions

A Table has `trace_id` and `service` columns with pagination enabled, yet Viewers cannot open traces while Admins can.

**Task:** Explain why changing rows/page cannot fix this; list three categories of causes to inspect.

**Guidance:** Most likely Grafana/Tempo or backend tenant permissions, wrong UID/URL in the data link, or sampled/expired/non-existent trace IDs. Pagination only changes how already-loaded rows are displayed.

### Completion Checklist

- [ ] Can distinguish **UI**, **transformation**, and **backend** sorting/filtering/pagination.
- [ ] Know how to sort numeric/time columns with proper types and state the sorting goal.
- [ ] Know how to enable interactive column filtering when supported by the Table version.
- [ ] Know how to build a filter rows → sort → limit pipeline, avoiding post-top-N filtering pitfalls.
- [ ] Can explain why UI pagination does not bypass `LIMIT`, `topk`, or backend result limits.
- [ ] Can build a Prometheus top-N table or SQL table with `ORDER BY` and `LIMIT` using clear column names/units.
- [ ] Know when to use Explore Logs/Tempo instead of a generic table.
- [ ] Check Query inspector when rows are missing and distinguish permission failures from filter mismatches.

## 15. Official References

- [Grafana — Table visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/table/).
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Filter data by values transformation](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/).
- [Grafana — PostgreSQL data source](https://grafana.com/docs/grafana/latest/datasources/postgres/).
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana — Data links and actions](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/).
- [Prometheus — Operators and functions](https://prometheus.io/docs/prometheus/latest/querying/operators/).
- [Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/).

**Key takeaway:** **Sort** decides which rows come first; **Filter** decides which rows remain in scope; **Pagination** decides how many rows of the **existing result** appear on each page. When building incident investigation tables, always verify **backend limits**, transformation order, data types, units, and access permissions before treating a table as the full picture of the system.
