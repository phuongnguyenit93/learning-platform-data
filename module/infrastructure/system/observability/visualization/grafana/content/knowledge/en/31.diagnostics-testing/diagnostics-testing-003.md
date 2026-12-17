# Tracing Data from Source Response Through Each Transformation Step

## 1. Goal: Pinpoint the Exact Step That Alters Data

In the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, learners design Grafana dashboards to query and visualize **metrics, logs, and traces** from Prometheus, Loki, Tempo, or compatible sources; using **Explore, panels, variables, transformations, cross-signal correlation, permissions, and provisioning** to analyze system incidents. Within the **Diagnostics and Testing** chapter, this lesson guides you through tracing data from the datasource response through each transformation step and finally to the panel.

A panel can display inaccurate results even when the query reports no errors:
- Prometheus returns 12 series, yet Time series only plots 8 lines.
- SQL returns 100 rows, yet after Join only 73 rows remain.
- Loki returns valid log entries, yet the `level` column disappears after Organize fields.
- Reduce strips timestamps, leading viewers to think only a single point exists.
- Query Inspector shows a valid response, yet Stat displays a different value due to a Reduce calculation or field override.
- A Table ends up with duplicate `route` columns after Labels to fields and Join by field.

These symptoms call for a **data-pipeline** diagnostic approach:
1. The query and request dispatched to the datasource.
2. The raw response returned by the datasource.
3. The data frame Grafana builds from the response.
4. Each transformation in execution order.
5. Field configuration and overrides.
6. The visualization receiving the final data frame and rendering it.

After this lesson, you will be able to distinguish query/backend errors, response conversion errors, transformation errors, and presentation errors; read request/response/DataFrame JSON; inspect inputs and outputs of each transformation; identify field names, types, labels, and values; locate ordering bugs across Filter, Join, Reduce, Organize fields, or Calculate field; distinguish unit formatters from mathematical operations; and document before/after evidence at every step.

> **Scope:** Tab names, menus, DataFrame JSON, and transformation options vary across Grafana versions and datasource plugins. Queries, metrics, and data tables in this lesson are illustrative examples; substitute your verified environment schema.

## 2. Pipeline Model from Source to Panel

A Grafana panel pairs datasource queries with a visualization. Inside the panel, Grafana can apply transformations to process query results before passing them to the visualization; field options and overrides then format the data for display.

```mermaid
flowchart TD
    A["Panel query editor"] --> B["Datasource request"]
    B --> C["Backend executes query"]
    C --> D["Raw response"]
    D --> E["Datasource plugin maps response to DataFrames"]
    E --> F["Transformation 1"]
    F --> G["Transformation 2"]
    G --> H["Transformation N"]
    H --> I["Field config and overrides"]
    I --> J["Visualization renderer"]
    J --> K["Chart / Table / Stat / Logs / Trace"]
```

| Layer | Contents | Diagnostic Tools |
| --- | --- | --- |
| Query | PromQL, LogQL, TraceQL, SQL, variables, range, step | Query editor, Query tab |
| Datasource/backend | Request, execution, response, errors | Query Inspector, datasource logs/metrics if authorized |
| Data frame | Fields, types, labels, values, metadata | Query Inspector JSON/Data, Inspect Data |
| Transformations | Join, Reduce, Filter, Organize, Calculate... | Transformation editor, input/output debug |
| Field config | Unit, decimals, display name, thresholds, overrides | Standard options, Field overrides |
| Visualization | Axes, legend, cells, rows, series, and rendering | Panel preview, Table view, browser performance |

**Principle:** find the first step whose output differs from expected input. If the response itself is wrong, patching downstream transformations only hides the symptom. If the response is accurate and a transformation introduces the fault, you do not need to change the backend query.

## 3. DataFrame: The Data Structure Grafana Uses for Presentation

Grafana normalizes query results into one or more **data frames**. You can picture a frame as a table with a schema:
- **Name:** frame name or associated query/ref ID.
- **Fields:** data columns.
- **Field name:** column/series name.
- **Field type:** time, number, string, boolean, or another supported type.
- **Labels:** metadata attached to a field/series, such as service/route/instance.
- **Values:** values ordered by row or time point.
- **Field config:** unit, display name, decimals, and presentation properties.
- **Frame metadata:** additional datasource-specific metadata.

Example tabular data frame:

| Time | route | Value |
| --- | --- | ---: |
| 10:00:00 | /checkout | 12 |
| 10:00:00 | /payments | 4 |
| 10:00:00 | /orders | 7 |

A Time series data frame may represent one Time field and multiple numeric fields, or multiple separate frames per series. The exact structure depends on the plugin and query result.

### 3.1. Labels and Fields Are Not Always the Same Thing

In Prometheus, a series is identified by its metric name and label set. The datasource may represent labels as metadata on a numeric field or promote them to columns in Table format.

For example:
- Label `service="checkout"` describes the series.
- Field `Value` holds sample values.
- Field `Time` holds timestamps.
- With Labels to fields, a label can be converted into a column in the frame.

Do not assume a label is always a column. Open DataFrame JSON or Inspect Data to see how the plugin mapped the response.

### 3.2. One Query Can Return Multiple Frames

A panel can run queries A, B, and C. Each query can return one frame, multiple frames, an empty frame, an error, or a frame with a different schema from the others. Before joining, verify whether each query shares common keys, compatible types, and matching grain.

## 4. Classifying Symptoms Along the Pipeline

| Symptom | Layer to Check First |
| --- | --- |
| Query reports timeout or syntax error | Query/backend |
| Query returns 0 series | Variables, selector, time range, tenant/permissions |
| Query returns right series, but labels are missing | Datasource response mapping or query format |
| Data tab has rows, yet panel is empty | Data shape, field types, visualization compatibility |
| Data before transform is right, after transform rows vanish | Transformation order/Join/filter |
| Raw value is right, yet wrong unit is displayed | Field config/override |
| Only one field is renamed/hidden | Field override or Organize fields |
| Table is right, yet chart fails to plot | Field type, Time field, visualization requirements |
| Query Inspector response is small, yet panel lags | Transform/render/browser or datasource processing |
| Explore is accurate, yet dashboard is wrong | Variables, panel overrides, transformations, permissions/context |

Do not start by stacking new transformations. First write down the expected schema and compare it against actual output.

## 5. Step 1 — Inspect the Query and Dispatched Request

Open panel menu → Edit → Query inspector (exact labels vary by version). In the Query tab, inspect datasource UID/name; query/ref ID (A, B, C...); final query expression after variable interpolation; time range `from`/`to`; query type (Instant/Range/Both if supported); step/interval/min interval; query format; request parameters, errors, and response status.

Example Prometheus query:

```promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

If `$service` is empty or the regex All value is wrong, the actual query may filter improperly. Do not look only at the expression in the editor; inspect the interpolated query Grafana actually sent.

### 5.1. Compare the Same Query in Explore

1. Copy the final query expression.
2. Open Explore with the same datasource.
3. Use the same absolute time range.
4. Use the same query type/step if available.
5. Run the query and inspect results.
6. If Explore is also wrong, check query/backend/permissions.
7. If Explore is right while the panel is wrong, move to data frames, transformations, and field config.

Explore can have different context from the dashboard: variables, panel time overrides, query options, datasource permissions, or tenant. Reproduce all relevant conditions before concluding.

## 6. Step 2 — Inspect Raw Response and Query Inspector Stats

Query Inspector shows requests/responses, raw data, and execution stats. Available tabs/details may include Query (raw request and response), Data (returned data), JSON (JSON response or DataFrame JSON), Stats (query duration, processing time, query/row/byte counts depending on datasource/plugin), and Error (details if the query failed).

In the Prometheus query editor, Query Inspector verifies the interpolated query, time range/step, and raw response. Stats helps separate slow queries from large responses, though it does not necessarily report total bytes scanned in backend storage.

### 6.1. Three Questions When Reading Stats

1. **Query count:** is the panel dispatching more requests than expected?
2. **Duration:** did request or processing time spike unexpectedly?
3. **Response size/rows:** is the datasource returning far more data than the panel needs?

For example, if the response is 20 MB while the panel only needs 4 columns: projection/filtering should happen in the datasource if supported. If the response is 50 KB yet takes 20 seconds: backend scanning/aggregation is likely heavy. If 8 queries run because the panel uses multiple ref IDs or repeated panels: inspect query layout, caching, and refresh.

Never infer backend scanned bytes from response bytes. A query can scan vast amounts of data yet return a tiny aggregate.

## 7. Step 3 — Inspect DataFrame JSON and Schema

In Query Inspector, open JSON/DataFrame JSON (option name varies by version) to inspect frame structure. Check the number of frames; which frame belongs to query A/B; whether field names/types match expectations; whether the Time field is genuinely typed as `time`; whether numeric values became strings; whether labels reside in field metadata or became columns; whether null/empty fields, duplicate keys, or duplicate timestamps exist; and whether frame metadata specifies preferred visualization/structure.

Example expected schema for a Table:

```json
{
  "schema": {
    "name": "A",
    "fields": [
      {"name": "route", "type": "string"},
      {"name": "requests_per_second", "type": "number"}
    ]
  },
  "data": {
    "values": [
      ["/checkout", "/payments"],
      [120, 45]
    ]
  }
}
```

This is a simplified illustration of DataFrame JSON schema/data structure, not a guaranteed exact response across all datasources. Actual schemas may include `typeInfo`, `config`, `labels`, `meta`, `length`, and other attributes; values are stored columnarly by field, not row-by-row.

If the Time field arrives as a string, a Time series panel may fail to recognize the time axis. If a numeric field arrives as the string `"12.5"`, Reduce calculations and thresholds may fail to operate as expected.

## 8. Step 4 — Inspect Inputs and Outputs of Each Transformation

Grafana applies transformations in **the exact order listed**. The output of one transformation becomes the input to the next. Changing the order can change the result.

When debugging:
1. Open Edit panel → Transformations.
2. Select the transformation to inspect.
3. Use the debug/bug icon if supported by your version to inspect input and output.
4. Enable Table view to inspect the final data shape when visualizations fail to plot clearly.
5. Record frame, field, and row counts before and after.
6. Reorder transformations in a panel copy to test hypotheses.

### 8.1. Example of a Valid Pipeline

Suppose Query A returns requests per route and Query B returns 5xx per route. To build a table showing route, requests/s, and errors/s:

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service"
  }[$__rate_interval])
)
```

Query B:

```promql
sum by (route) (
  rate(http_requests_total{
    environment=~"$environment",
    service=~"$service",
    status=~"5.."
  }[$__rate_interval])
)
```

Both queries should share environment, service, time range, and rate window, and return one value per route at the same evaluation time if the goal is a snapshot table.

A viable pipeline:
1. **Labels to fields** if `route` currently resides in labels rather than a column.
2. **Organize fields** to retain `route` and value with clear names.
3. **Join by field** on `route` using the right join mode.
4. **Organize fields** finally to reorder/rename columns.
5. **Sort by** errors/s descending if the table should highlight highest-error routes.

Joining only works cleanly if `route` is a unique key in each frame. If a query retains multiple rows across timestamps or instances, aggregate or add keys before joining.

### 8.2. Example of a Broken Pipeline

Applying **Reduce** to each query before Join can strip route/time dimensions; applying Filter fields to remove `route` before Join removes the join key; joining by `route` when each route holds multiple timestamps can multiply rows or mismatch records.

No single transformation order fits every panel. Ordering must respect data grain and keys.

## 9. Common Transformations and What to Check

| Transformation | Purpose | Errors to Catch |
| --- | --- | --- |
| Organize fields | Rename, hide, reorder fields | Accidentally hiding keys or critical fields |
| Filter fields by name | Keep/drop fields by pattern | Regex drops columns due to name mismatch |
| Filter data by values | Filter rows by condition | Predicate drops valid rows too |
| Reduce | Collapse series into one or more values | Strips time dimension or picks wrong calculation |
| Labels to fields | Promote labels to columns | Generates duplicate columns or overly wide frames |
| Join by field | Combine frames by key | Non-unique keys; join type drops rows |
| Merge series/tables | Merge compatible frames | Differing schemas/labels create unintended fields |
| Add field from calculation | Compute derived field | Wrong operand, type, or unit |
| Sort by | Sort rows | Wrong sort field or sorting prior to aggregation |
| Limit | Cap displayed rows | Truncating data prior to steps needing full sets |
| Rename by regex | Rename fields | Overly broad regex or name collisions |

### 9.1. Reduce: Choosing the Right Calculation

Reduce derives a summary value from a time series:
- Last / Last not null: most recent value.
- Mean: arithmetic average.
- Min/Max: extrema.
- Sum: sum of points (valid only where semantically additive).
- Count: sample count.

For instance, CPU utilization usually calls for Last or Mean depending on the question; queue depth for peak detection may call for Max; cumulative counters should not have raw samples summed into a meaningless total.

### 9.2. Join: Checking Cardinality

Before joining, check whether keys (route, service, timestamp...) are unique; check whether key data types match across frames; count rows per frame; check for null or duplicate keys; select the join mode matching your goal and understand which rows can drop; and compare pre/post-join totals to catch row multiplication or data loss.

For instance, Query A has 100 route-time rows and Query B has 50 route-time rows. Joining solely on `route` can produce multiple matches per route. Aggregate to one row per route or join on both `route` and `time` if semantics require it.

## 10. Step 5 — Separating Transformations from Field Configuration

After transformations, Grafana applies field configuration:
- Standard options: Unit, Decimals, Min/Max, Display name.
- Field overrides: configuration scoped to matched fields.
- Thresholds: color/value boundaries.
- Value mappings: mapping values to display labels.
- Color/display options: visual field formatting.

A raw field value of 0.25 can format as 250 ms if unit `seconds` is applied and the formatter supports SI prefixes. Yet field configuration does not change the underlying query value.

Distinguish clearly:
- **Query calculation:** alters values computed by the backend.
- **Transformation calculation:** alters/adds fields in the frame pipeline.
- **Unit formatter:** alters how values are presented.
- **Display name:** alters the label without changing the value.
- **Threshold/value mapping:** alters display color or text based on value without altering the source.

### 10.1. Inspecting Raw Data vs. Formatted Data

In Panel Inspector / Query Inspector, check Data and look for formatted data display toggles if available. Compare raw query result, post-transformation values, post-field-options/overrides values, and final panel display.

If raw is 0.25, transformed stays 0.25, and formatted is 250 ms, that is simply proper unit formatting. If transformed becomes 250 and formatted shows 250 s, the multiplier and unit are inconsistent.

## 11. Step 6 — Verifying Visualization Receives the Right Data Shape

| Visualization | Expected Data Shape | Error Symptoms |
| --- | --- | --- |
| Time series | Time field + numeric values | Missing time axis, series vanish |
| Stat | One or a few numeric fields after calculation | Unexpected multiple Stats |
| Table | Appropriately typed fields and rows | Duplicate columns, values as strings |
| Heatmap | Time-aligned histogram/buckets or compatible format | Single line, broken bucket axis |
| Logs | Log time, line, and appropriate metadata | Missing lines or labels |
| Trace | Datasource-supported trace/span structure | Trace tree missing or wrong span fields |

If the final data shape is accurate yet visualization remains broken, inspect visualization type, field selection, X/Y axis mapping, series/legend options, unit/overrides, null handling, panel width/height, and rendering. Use browser console/performance tools if client-side issues are suspected.

## 12. Investigation Workflow with Panel Inspector

Menu names can vary across versions. For a panel with query data:
1. Open panel menu → **Inspect**.
2. Open **Data** to inspect fields, rows, and series.
3. Open **Stats** to view query/processing metrics reported by the plugin.
4. Open **Query** to inspect dispatched requests.
5. Open **JSON** to inspect panel/frame structure.
6. If multiple queries exist, choose the target result set / ref ID to inspect.
7. Compare data before and after transformations if supported.
8. Download CSV only when offline verification is needed and permitted.

Panel Inspector may allow exporting CSV data including transformations; options may exist to inspect data prior to field options/overrides. Not every panel or dashboard list provides raw data for inspection.

### 12.1. Query Inspector in Explore

In Explore:
1. Run the query.
2. Open Query inspector.
3. Inspect Stats, Query, JSON, Data, and Error if present.
4. Inspect raw request/response and DataFrame JSON.
5. Use CSV/TXT/JSON export when comparison is needed and authorized.

Explore inspector is ideal for verifying datasource queries independently of dashboard panel transformations. If the dashboard uses transformations, return to Panel Inspector to inspect the panel pipeline.

## 13. Prometheus: Tracing Queries from PromQL to Series

Example range query:

```promql
sum by (service) (
  rate(http_requests_total{
    environment=~"$environment"
  }[$__rate_interval])
)
```

Verify whether query type is Range or Instant/Both; Format is Time series or Table; `$environment` interpolated properly; Step/min step alters point count; remaining labels after `sum by (service)` match expectations; series count matches active services; and raw values represent requests/second.

If 4 services are expected yet the response has 1 series, check for `sum` without `by`. If 200 series return, check which labels were left unaggregated. If the panel shows only 1 value, check Instant query or Reduce.

### 13.1. Query A/B and Joining

Consider Query A for total requests/s by service and Query B for errors/s by service. Verify both share labels, evaluation time, and query type before joining. If A contains `checkout` while B has no error series, the join mode may drop the `checkout` row; if you must retain traffic-bearing services with zero error rate, design the query/merge/fallback intentionally while preserving distinction from missing telemetry.

## 14. Loki: Distinguishing LogQL Pipelines from Grafana Transformations

Loki queries can select streams via label selectors, filter lines, parse JSON/logfmt, extract fields, build metric queries with `rate`/`count_over_time`, and format output lines inside the query language.

Example:

```logql
{environment="prod", service_name="checkout"}
  |= "timeout"
  | json
  | level="error"
```

The `| json` and `| level="error"` stages are **LogQL pipeline stages** executed during the Loki query. They differ from Grafana transformations like Organize fields or Filter data by values executed after the datasource responds.

When the `level` field vanishes:
1. Check whether the LogQL response parses/extracts `level`.
2. Open Query Inspector Data/JSON.
3. Check whether `level` resides in labels, extracted fields, or log lines.
4. Check whether transformations have Filter/Organize hiding the field.
5. Check which metadata/labels the Logs visualization displays.

### 14.1. Log Results vs. Metric Results Have Different Shapes

Log queries return entries containing timestamp, line, and labels/metadata. Metric queries like:

```logql
sum by (service_name) (
  rate({environment="prod"} |= "timeout" [5m])
)
```

return time series of log lines/second. Do not feed metric series into a Logs visualization as if they were raw log entries. Match visualization to output type.

## 15. Tempo: Trace Structure and Transformation Steps

Tempo returns trace data containing spans and parent/child relationships. Queries may be Search or TraceQL depending on version and plugin:

```traceql
{ resource.service.name = "checkout" && duration > 200ms }
```

When traces render improperly:
- Verify the query returns trace IDs.
- Check time range and tenant.
- Check result limits, sampling, and retention.
- Inspect trace JSON or inspector if available.
- Distinguish trace-level attributes from span-level attributes.
- Inspect parent span IDs and child span relationships.
- Avoid flattening/joining all span fields into a massive table if the goal is viewing the trace tree.

Tempo Explore / query inspector can show query, stats, and JSON/raw results depending on version. Keep trace data in structures supported by the visualization; build Tables only when reporting specific span attributes.

## 16. SQL: From Result Set to Table Panel

Example SQL query returning one row per service:

```sql
SELECT
  service,
  COUNT(*) AS request_count,
  SUM(CASE WHEN status BETWEEN 500 AND 599 THEN 1 ELSE 0 END) AS error_count
FROM request_events
WHERE $__timeFilter(event_time)
GROUP BY service
ORDER BY error_count DESC;
```

Check Query Inspector to verify whether SQL macros interpolated properly; whether the response returns one row per service; whether `request_count` and `error_count` are numeric or strings; whether `event_time` uses accurate timezone semantics; whether Joins duplicate service rows; and whether the Table sorts `error_count` numerically rather than lexicographically as strings.

If results return `100`, `20`, `3` as strings, sorting produces alphabetical rather than numeric order. Inspect driver/plugin schemas and cast in SQL if needed. Do not just rename the Display name.

## 17. Complete Walkthrough: Pinpointing the Step Dropping `route`

Goal: a Table must display route, request rate, and 5xx rate.

| route | requests/s | errors/s |
| --- | ---: | ---: |
| /checkout | 120 | 1.2 |
| /payments | 45 | 3.5 |
| /orders | 70 | 0.2 |

Suppose Query A returns 3 routes and Query B returns 2 routes with 5xx. Joining on `route` must preserve routes without errors. A Filter fields by name transformation accidentally drops the `route` field.

Workflow:
1. Inspect Query A: confirm 3 routes.
2. Inspect Query B: confirm 2 routes.
3. Inspect after Labels to fields: confirm `route` became a column.
4. Inspect after Organize fields: confirm `route` remains present.
5. Inspect after Join: check whether the join mode keeps A-only routes.
6. Inspect after Filter fields: if `route` disappears here, you have found the faulty step.
7. Fix the field filter / transformation order.
8. Confirm the output has 3 rows and `/orders` has zero or missing error rate according to query semantics.

Do not assume a route missing from Query B has zero errors/s if scraping or querying could be incomplete. Positive controls and metric completeness checks are required.

## 18. Controlled Testing: Baseline and Step-by-Step

A debug report can use the following table:

| Stage | Frames | Rows | Fields | Expected Example |
| --- | ---: | ---: | ---: | --- |
| Query A response | 1 | 3 | 2 | route, requests/s |
| Query B response | 1 | 2 | 2 | route, errors/s |
| Labels to fields | 1 | 3 | 3 | Time/route/Value or equivalent schema |
| Join by route | 1 | 3 | 3 | keeps 3 routes per join mode |
| Organize fields | 1 | 3 | 3 | route, requests/s, errors/s |
| Final panel | 1 | 3 | 3 | Table renders accurately |

Counts are illustrative; real data frames may contain more frames and fields.

Testing rules:
1. Save the original query and initial output.
2. Change only one transformation at a time.
3. Record input/output row counts, field names, and types.
4. Verify totals before and after if the transform should preserve sums.
5. Check unique keys and duplicate rows after Join.
6. Check for nulls and No data.
7. Revert experiments that fail to improve results.
8. Repeat under identical time range and variables for valid comparison.

## 19. Case Study: Dashboard Has Valid Response, Wrong Panel

### 19.1. Symptoms

A Checkout dashboard runs two queries: A is request rate per route, returning 12 routes; B is 5xx rate per route, returning 8 routes; the Table only shows 5 rows and loses the `route` column; Query Inspector shows expected responses for both A and B. The on-call assumes Prometheus is missing metrics.

### 19.2. Investigation

| Stage | Assumed Result | Conclusion |
| --- | --- | --- |
| Query A raw | 12 routes | Source A is accurate |
| Query B raw | 8 routes | Only error-bearing routes appear |
| Labels to fields | Route column present | Label-to-field conversion succeeded |
| Join by route | 8 rows | Join mode retains intersecting keys only |
| Filter data by values | 5 rows | Filter predicate drops 3 more rows |
| Organize fields | Route hidden | Field config hides route from table |
| Final Table | 5 rows, no route | Faults lie in join mode and Organize fields |

### 19.3. Remediation and Verification

- Choose a join mode keeping all routes from Query A if the goal is listing every active route.
- If routes absent from series B should show zero errors/s, handle missing values intentionally and only after verifying complete telemetry.
- Keep the `route` field visible in Organize fields.
- Sort numerically on errors/s.
- Compare request rate totals before and after.
- Compare 5xx rate totals before and after within the same scope.
- Verify one A-only route and one A+B route.
- Document row counts and query results in the incident note.

Conclusion: queries and backend are accurate; Join dropped A-only routes, Filter data by values dropped more rows, and Organize fields hid `route`. Fixing those three pipeline steps restores the table without altering PromQL.

## 20. Performance: Pinpointing Cost in Query, Transform, or Render

A slow panel can stem from backend query execution, large response payloads, datasource plugin mapping/decoding, complex transformations or Joins, high field/row/series counts, browser rendering/virtualization, auto-refresh, or concurrent viewers.

Gather evidence:
- Query Inspector Stats: request timing, response size/rows if reported by the datasource.
- Query tab: request counts and query expressions.
- DataFrame JSON: schema and frames.
- Transformation input/output: row/field counts at each step.
- Browser Performance/Network: transfer and render timings where needed, without sharing credentials.

Never conclude the backend is fast merely because a transformation trims output down to 10 rows. The response may have transferred 100,000 rows into Grafana. Never conclude a small response means a small backend scan.

### 20.1. Push Processing Down to the Datasource Where Appropriate

If transformations only filter rows, aggregate, or select columns:
- Prefer `WHERE`, `GROUP BY`, projections, and `LIMIT` in SQL when semantics hold.
- Prefer PromQL aggregation/filters to reduce series early.
- Prefer LogQL selectors and pipeline stages to narrow log streams.
- Prefer TraceQL filters/search scope before fetching full trace details.
- Reserve transformations for frame shaping/formatting that the datasource cannot perform cleanly.

Never push calculations down to the datasource solely for speed if doing so alters semantics, units, or drilldown capabilities.

## 21. Common Diagnostic Mistakes

- Looking only at the final panel without checking the raw response.
- Changing the query when the fault actually lies in a transformation.
- Adding Reduce to mask unwanted multiple series.
- Joining on non-unique keys.
- Filtering fields before Join and accidentally deleting the key.
- Using a Limit transformation after a huge response has already downloaded.
- Confusing field config units with multiplying/dividing data.
- Using Display name to alter metric meaning.
- Confusing LogQL parsing stages with Grafana transformations.
- Flattening trace trees and losing parent/child relationships.
- Comparing two queries under different time ranges or variables.
- Using screenshots as evidence instead of raw values and schemas.
- Failing to check query errors or empty frames.
- Ignoring permission/tenant context when Explore differs from dashboard.

## 22. Pre-Edit or Pre-Release Panel Checklist

- [ ] Recorded query/ref ID, datasource, variables, and time range.
- [ ] Inspected final query after interpolation.
- [ ] Know query type, format, and step.
- [ ] Checked request/response in Query Inspector.
- [ ] Read raw data and DataFrame JSON where needed.
- [ ] Confirmed field names, types, labels, values, and metadata.
- [ ] Know frame, row, field, and series counts.
- [ ] Identified the first transformation producing wrong output.
- [ ] Verified transformation order.
- [ ] Verified Join keys are unique and type-matched.
- [ ] Verified Reduce calculation matches metric semantics.
- [ ] Retained required fields before/after Organize fields.
- [ ] Distinguished datasource Filter/Limit from Grafana-side transformations.
- [ ] Compared raw, transformed, and formatted values.
- [ ] Checked field config, overrides, units, and thresholds.
- [ ] Confirmed visualization receives the expected data shape.
- [ ] Used Table view / Inspect Data to debug hard-to-render panels.
- [ ] Checked No data, nulls, duplicate keys, and empty frames.
- [ ] Compared totals before/after transforms expected to preserve data.
- [ ] Tested with identical time range and variable selections.
- [ ] Checked query duration/response size and browser render when panels lag.
- [ ] Preserved data links/drilldowns to Explore, Loki, and Tempo.
- [ ] Verified Viewer permissions and tenant context.
- [ ] Recorded evidence and rollback instructions.

## 23. Self-Assessment Questions and Guidance Answers

**Question 1 — Pipeline:** Name the main stages from query editor to visualization renderer. Where can data be modified?

**Question 2 — DataFrame:** What roles do field name, field type, labels, and values play?

**Question 3 — Query Inspector:** What different questions do the Query tab, Data/JSON, and Stats answer?

**Question 4 — Transformation order:** Why can Filter fields by name before Join cause Join to fail?

**Question 5 — Reduce:** Why can Reduce before Join lose route/time keys?

**Question 6 — Join:** Query A has 100 route-time rows and Query B has 50 route-time rows. What happens if you join on `route` alone?

**Question 7 — Field config:** Do Unit formatters and Display names modify raw values?

**Question 8 — Prometheus:** Why might a query return 12 series yet Stat displays only one number?

**Question 9 — Loki:** How does `| json` in LogQL differ from Organize fields in Grafana?

**Question 10 — Tempo:** Why should you avoid flattening a trace tree into a wide table if the goal is inspecting span relationships?

**Question 11 — Performance:** Does a Limit transformation keeping 10 rows prove the datasource only sent 10 rows?

**Question 12 — Testing:** What evidence proves a specific transformation is the first step corrupting data?

### 23.1. Reference Answers

1. Query → datasource request/backend → response → data frame → ordered transformations → field config/overrides → visualization/render. Queries, datasource mapping, transformations, and field config can all alter displayed output.
2. Name identifies the field; type dictates processing; labels describe the series; values hold the actual data.
3. Query shows dispatched requests/expressions; Data/JSON shows raw results/frames; Stats shows timing/response metrics reported by the datasource.
4. Because the join key gets stripped from the frame before Join executes.
5. Reduce can collapse series into a single value and drop the route/time dimensions needed for matching.
6. Multiple matches per route, row multiplication, or non-unique pairing; aggregate or join using full keys.
7. No. They change presentation/labels; calculations or transformations alter values.
8. Stat may use Instant/Reduce or settings displaying a single field; check query type, labels, and value options.
9. `| json` parses/extracts inside the Loki query; Organize fields reshapes data frames after Grafana receives the response.
10. Flattening loses parent/child structure and inflates rows/fields, obscuring the trace tree.
11. No. Transformations typically execute after Grafana receives the full response; check raw response / Query Inspector.
12. Input to the preceding transformation is right while output of the suspect transformation is wrong; debug view / Inspect Data and row/field counts prove the change first appeared at that step.

## 24. Official Grafana Documentation

- [Panel overview](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-overview/) — relationship among queries, transformations, formatting, and visualizations.
- [The panel inspect view](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/) — viewing Data, Stats, Query, JSON, and pre/post field-options data.
- [Query and transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/) — query editors, expressions, and transformations in panels.
- [Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/) — transformation ordering and input/output debugging.
- [Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/) — query types, formats, and Query Inspector.
- [Query inspector in Explore](https://grafana.com/docs/grafana/latest/visualizations/explore/explore-inspector/) — Stats, Query, JSON, Data, and Error tabs.
- [Loki query editor](https://grafana.com/docs/grafana/latest/datasources/loki/query-editor/) — Builder/Code modes and LogQL.
- [Tempo query editor](https://grafana.com/docs/grafana/latest/datasources/tempo/query-editor/) — Search, TraceQL, Service Graph, and inspector.

## 25. Summary: Find the First Wrong Step, Don't Guess from the Final Chart

When a panel displays wrong data, trace layer by layer:
- **Query:** expression, variables, time range, type, format, and step.
- **Datasource:** request, backend execution, response, and errors.
- **DataFrame:** frames, fields, types, labels, values, and metadata.
- **Transformations:** step-by-step inputs/outputs, ordering, keys, and cardinality.
- **Field config:** units, display names, overrides, thresholds, and mappings.
- **Visualization:** data shape, axes, legend, rows, cells, and rendering.

Use Query Inspector to inspect requests/responses, Panel Inspector to inspect panel and transformation data, DataFrame JSON to inspect schemas, and input/output debugging to pinpoint the exact step altering data.

**Remember:** a panel is the output of an entire pipeline. To fix it cleanly, locate **the first step where data diverges from expectations**, record input/output at that step, and fix only the proven root cause. Doing so separates query bugs, datasource mapping issues, transformation mistakes, and presentation errors without trial-and-error guessing.
