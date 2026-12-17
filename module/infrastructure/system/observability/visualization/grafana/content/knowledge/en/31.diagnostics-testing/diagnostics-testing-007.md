# Using Panel Inspector to Inspect Data, Requests, Stats, and Errors

## Lesson Objectives

A Grafana dashboard for `checkout-api` suddenly shows an error ratio of 0%, while on-call responders receive alerts that 5xx errors are climbing. The panel shows no obvious error. Viewers might assume Prometheus has no errors, the query is wrong, the dashboard points to the wrong environment, or a transformation filtered out the series. Looking solely at the chart makes distinguishing these causes very difficult.

**Panel inspector** opens the layers behind a panel: the data the panel receives, data frame structure, query execution statistics, requests sent to the datasource, and returned errors. This lets operators move from "the panel looks unusual" to a testable hypothesis.

This lesson belongs to the **Diagnostics and Testing** chapter of the `OBSERVABILITY_VISUALIZATION_GRAFANA` module. The module focuses on designing dashboards to query and visualize metrics, logs, and traces from Prometheus, Loki, Tempo, or compatible sources; using Explore, panels, variables, transformations, cross-signal correlation, permissions, and provisioning to analyze system incidents.

After this lesson, you will be able to:

1. Open panel inspector on a dashboard and identify the exact panel, query/refId, and datasource.
2. Distinguish Panel inspector, Query inspector, Query editor, Explore, and Dashboard JSON.
3. Read data frames, fields, labels, timestamps, values, nulls, and post-transformation data.
4. Use Stats to read execution timings and result sizes reported by Grafana/plugins.
5. Use the Query/Request view to verify interpolated queries, time ranges, intervals, max data points, and request parameters.
6. Read JSON representations to diagnose data shape and metadata.
7. Distinguish query errors, empty results, zeros, stale data, partial data, and render errors.
8. Reconcile Prometheus, Loki, Tempo, and SQL outputs against displayed panel content.
9. Determine whether transformations or field options altered how data is read.
10. Collect reproducible diagnostic evidence without exposing credentials or sensitive data.

> **Principle:** Panel inspector reveals how a panel receives and processes data. It does not by itself prove a metric is semantically right, a datasource is globally healthy, or an application is error-free. Combine inspector findings with query semantics, telemetry pipelines, and real access permissions.

---

## 1. What Questions Does Panel Inspector Answer?

### 1.1. Looking at a Panel Shows Only the Presentation Layer

A Time series panel may render a blue line. That line passes through multiple steps:

1. Dashboard variables are interpolated into the query.
2. Grafana dispatches a request to the datasource.
3. The datasource executes the query and returns a response.
4. The plugin converts the response into data frames.
5. Grafana applies transformations if configured.
6. Field configuration applies units, mappings, thresholds, and overrides.
7. The visualization renders lines, tooltips, and legends.

A fault at any step can make the output look wrong. For instance:
- The query is valid, yet a variable selected `staging` by mistake.
- The response contains three series, yet a transformation keeps only one.
- Data contains nulls, yet a No value mapping renders them as zero.
- A field returns milliseconds, yet the unit is configured as seconds.
- The query returns stale data, yet the panel keeps rendering one last value.
- The query succeeds, yet Viewers lack permission to open a data link to Loki.

Panel inspector helps examine a major portion of these layers.

### 1.2. When Should You Open Inspector?

Open inspector when:
- A panel is blank or displays No data.
- A Stat value disagrees with Explore.
- Series or labels disappear.
- A table shows an unexpected row count.
- Thresholds or units look wrong.
- Queries are slow or timing out.
- Post-transformation output differs from expectations.
- Different users see different results.
- You need proof that a dashboard change altered requests/queries.

### 1.3. What Inspector Does Not Do

Panel inspector does not:
- Fix instrumentation or generate missing metrics.
- Validate whether SLI/SLO definitions are accurate.
- Grant extra datasource permissions.
- Restore expired logs or traces past retention.
- Prove no incident exists merely because a query returns empty.
- Replace end-to-end dashboard testing.
- Replace Prometheus/Loki/Tempo backend metrics and logs.

It is an observation tool for **a specific panel within a specific context**: datasource, time range, variables, viewer role, Grafana version, and data state at inspection time.

---

## 2. Distinguishing Panel Inspector, Query Inspector, and Related Tools

Menu labels and layout vary across Grafana versions. Typically, you open the panel menu (three-dot icon) and choose **Inspect** or an equivalent inspector action. Inside, you may find tabs such as Data, Stats, JSON, and Query; some versions name or organize them slightly differently.

### 2.1. Panel Inspector

Panel inspector provides the inspection UI for a specific panel. It lets you inspect:
- Data frames or tabular results.
- Data/query statistics.
- JSON representation of results.
- Sent queries/requests or query metadata.

Some versions fold Query inspector into a tab inside panel inspector; some workflows launch query inspector separately. Read the labels in your running version.

### 2.2. Query Inspector

Query inspector focuses on query request/response mechanics:
- Query model sent to the datasource.
- Request parameters processed by Grafana.
- Returned response or errors.
- Timing/stats provided by the datasource plugin.
- Helpful debugging metadata.

It answers: **"What did Grafana ask the datasource for, and what did the datasource return?"**

### 2.3. Query Editor

Query editor is where queries are written and edited:
- PromQL for Prometheus.
- LogQL for Loki.
- TraceQL or search queries for Tempo.
- SQL for database datasources.

Query editor aids query experimentation, yet seeing an expression in the editor does not prove the runtime request was sent accurately. Variables, macros, intervals, and time ranges are interpolated at runtime.

### 2.4. Explore

Explore is a standalone investigation workspace:
- Run ad-hoc queries.
- Adjust time ranges and filters.
- Compare queries side by side.
- Open logs and traces.
- Investigate data not included in dashboards.

Explore supports deeper ad-hoc investigation; Panel inspector explains why a **specific panel** displays what it currently shows.

### 2.5. Dashboard JSON

Dashboard JSON defines dashboard/panel configuration: UIDs, panel IDs, datasource references, targets, transformations, field options, links, and layout. It is not the response data JSON shown in panel inspector.

| Tool | Primary Question | When to Use |
| --- | --- | --- |
| Panel inspector | How is the panel receiving and rendering data? | Panel behaves anomalously |
| Query inspector | What are the runtime request and response? | Query is wrong, slow, or failing |
| Query editor | How should the query expression be written/tested? | Editing PromQL/LogQL/TraceQL/SQL |
| Explore | Can I investigate deeper in the datasource? | Drill-down, cross-signal comparison |
| Dashboard JSON | How is panel configuration declared? | Review, provisioning, Dashboard as Code |

---

## 3. Opening Inspector with a Reproducible Workflow

### 3.1. Lock Context First

Before opening inspector, record:
- Dashboard title and UID.
- Panel title and panel ID if available.
- Grafana version and datasource plugin version where relevant.
- Viewer/role (Viewer, Editor, or custom role).
- Environment, service, and cluster variables.
- Time range and timezone.
- Inspection timestamp.
- Panel state: Loading, No data, Error, or showing values.

Without this context, others will struggle to reproduce the exact request.

### 3.2. Opening Panel Inspector

Typical workflow:

1. Open the dashboard and locate the target panel.
2. Open the panel menu (usually three dots).
3. Select **Inspect**.
4. Open the appropriate tab: Data, Stats, JSON, or Query.
5. Keep the initial time range and variables unchanged.
6. Record observations before altering any query.
7. If comparing, open Query editor / Explore under identical conditions.
8. Close inspector and confirm no unintended changes were saved to the dashboard.

Action names vary by version, permissions, and panel type. If Inspect is missing, check role permissions and deployed version docs; do not assume the user lacks query rights.

### 3.3. Confirm the Exact Panel and Query

A panel can hold multiple queries (A, B, C...), expressions, or mixed datasources. Before reading output:
- Check which refId you are viewing.
- Record each query's datasource.
- Check whether any query is disabled or hidden.
- Identify which query feeds the frame rendered by the visualization.
- On multi-target panels, never blame Query A for everything.

For example, an error ratio panel has:
- Query A: 5xx rate.
- Query B: total request rate.
- Expression C: A/B.

If the Stat is wrong, inspect A, B, and C. Checking A alone is insufficient.

### 3.4. Testing with Viewer Identity

An Editor can open Query inspector or access data that a Viewer lacks permission to view. When troubleshooting user-reported bugs:
- Test with an equivalent account/role.
- Never ask users to share passwords or tokens.
- Document whether the bug hits only Viewers or every role.
- Inspect datasource/tenant authorization separately.

### 3.5. Saving Evidence Safely

You may record:
- Redacted screenshots masking sensitive data.
- Sanitized queries stripped of credentials and unnecessary identifiers.
- Timing, row, and frame counts.
- Reviewed error messages.
- Dashboard UID, panel ID, and time range.

Never attach raw logs, request headers, tokens, cookies, or customer identifiers to tickets or chats without authorization.

---

## 4. Data Tab: Reading Data Frames, Fields, and Values

### 4.1. What Does the Data Tab Show?

The Data tab typically shows data received by the panel in tabular/frame views. It helps determine:
- How many frames/series returned.
- Field names and data types.
- Timestamps and values.
- Attached labels/metadata per series.
- Null or missing values.
- Pre- and post-transformation data if your version supports toggling views.

This is one of the primary places to diagnose a panel that "renders wrong."

### 4.2. What Is a Data Frame?

Grafana uses the **data frame** model to standardize results across diverse datasources. A frame has a schema of fields; each field may hold:
- Name.
- Type (time, number, string, boolean...).
- Values.
- Labels/config metadata.
- Units or display metadata depending on source and field config.

For example, normalized Prometheus output might look like:

| Time | Value | status_class |
| --- | ---: | --- |
| 10:00:00 | 120 | 2xx |
| 10:00:15 | 125 | 2xx |
| 10:00:00 | 3 | 5xx |
| 10:00:15 | 8 | 5xx |

How Grafana structures series and labels inside frames varies across plugins and versions. This example illustrates the concept rather than asserting every Prometheus response forms an identical three-column table.

### 4.3. Inspecting Frame and Field Counts

If three status classes are expected yet inspector shows only two frames:
- Did the selector drop one status?
- Has the metric not created a series yet when values are zero?
- Did query aggregation drop a label?
- Did a series lack samples in the time range?
- Did the datasource return a partial result?

If 200 frames appear when 5 were expected:
- Is the selector overly broad?
- Did label cardinality spike?
- Is `All` selected in a variable?
- Did the query omit necessary aggregation?
- Did a transformation split into many frames?

Do not look only at total frame count; inspect each frame's labels.

### 4.4. Separating Labels from Fields

In Prometheus, a series typically carries labels such as:
- `service_name="checkout-api"`
- `environment="production"`
- `status_class="5xx"`
- `instance="10.0.0.12:8080"`

Labels may sit in metadata or be promoted to fields via transformations. If a Table lacks a `service` column, the label might still exist in metadata without having been converted into a field.

Before changing queries, inspect data frames and labels to see whether information was lost at the backend or simply not exposed in presentation.

### 4.5. Null, Zero, and Missing Series

These three states carry distinct meanings:

| State | Meaning | How to Diagnose |
| --- | --- | --- |
| Value `0` | Sample exists with numeric value zero | Inspect timestamp and query |
| `null` / empty field | Missing value at that position or null created by transform | Inspect frame, alignment, and source |
| Missing series | No matching frame/series in response | Check selector, instrumentation, scraping, and time range |

A panel displaying `0` does not prove the query returned zero; a No value mapping or transform may have converted empty into zero. Always check actual values in inspector.

### 4.6. Checking Timestamps and Freshness

For a Stat panel:
- Is the last value's timestamp recent?
- How old is the final sample relative to current time?
- Are there gaps in the series?
- Does the time range match the expected timezone?
- Does the query return points outside the intended window?

A `0.2%` reading from 20 minutes ago may not reflect current status. Compare sample timestamps against scrape/ingestion cadence and freshness requirements.

### 4.7. Data Before and After Transformations

Some interfaces/versions let you view raw data or toggle **Apply transformations** in inspector. When available:
- Raw results show what the datasource returned.
- Transformed results show how the panel reshaped frames before rendering.
- Comparing both pinpoints which step dropped fields/rows or changed values.

Do not assume every Grafana version shows the exact same checkboxes/labels. If absent, inspect Data/Query and step through transformations in the panel editor.

### 4.8. Download CSV: Useful, Yet Use Caution

CSV export helps:
- Compare values in spreadsheets or scripts.
- Share sanitized data samples.
- Inspect sort order and null values.

However, the file can contain more rows or labels than users see on the panel. Before downloading or sharing:
- Verify data permissions.
- Strip identifiers and secrets.
- Confirm whether raw or transformed data was exported.
- Limit time range and row count.
- Store in approved repositories.

---

## 5. Stats Tab: Reading Sizes and Processing Timings

### 5.1. What Can Stats Reveal?

Depending on Grafana version and datasource plugin, Stats may expose:
- Query execution time.
- Number of data frames.
- Number of rows, fields, or points.
- Response or payload size.
- Processing/transfer timings where provided by the plugin.
- Query/refId counts or datasource-specific stats.

Not every field appears for every datasource. Distinguish **metrics reported by Grafana/plugins** from **total backend cost**.

### 5.2. Query Time Does Not Equal Dashboard Time

For example:
- Prometheus returns the response in 250 ms.
- Grafana transformations add 300 ms.
- The browser takes 1.2 seconds to render a 50,000-row Table.
- A dashboard with 10 panels runs in parallel and waits on the slowest panel.

Checking query time alone misses bottlenecks in transformations, network transfer, and browser rendering.

### 5.3. Row, Point, and Frame Counts

These counts help spot:
- A query returning unusually high data volume.
- Cardinality growth.
- Tables receiving excessive records.
- Range queries returning finer resolution than needed.
- Joins/merges multiplying rows.
- Consumers receiving more series than the source should emit.

A large count is not automatically an error; compare against dashboard goals and baselines.

### 5.4. Response Size and Payload

When response size is available:
- Compare before and after query edits.
- Compare single-service vs. All services.
- Compare 15-minute vs. 24-hour ranges.
- Check whether data frames carry redundant metadata/labels.
- Verify whether the source query aggregates properly.

Never equate inspector response size with bytes scanned in backend storage. For example, Loki can scan many chunks yet return only a few filtered log lines.

### 5.5. Using Stats to Guide Optimization

| Symptom | Hypothesis | Next Step |
| --- | --- | --- |
| High query duration, few points | Expensive backend query or queueing | Inspect query and datasource/backend metrics |
| Low query duration, huge row count | Massive response, heavy frontend | Cut cardinality/rows, paginate, or drill down |
| Unusually high frame count | Broad selector or unaggregated labels | Check variables and aggregations |
| Data size jumped after PR | Broader query/transform scope | Inspect diff and data frames |
| Fast query, slow panel | Transform or render bottleneck | Profile browser and reduce UI work |
| One query markedly slower | Specific datasource, tenant, or selector | Inspect request and backend logs |

### 5.6. Baselines Must Share Identical Conditions

To compare Stats before and after:
- Same dashboard version, or explicitly note differences.
- Same Grafana, plugin, and backend versions.
- Same datasource and tenant.
- Same time range and timezone.
- Same variables.
- Same max data points, interval, and refresh settings.
- Same viewer role.
- Distinguish cold cache from warm cache.
- Repeat across multiple runs.

If you change the time range at the same time you change the query, you cannot tell which change altered timing.

---

## 6. JSON Tab: Inspecting Result Structure

### 6.1. What Is Inspector JSON?

The JSON tab in panel inspector usually exposes a JSON representation of the data/result consumed by the panel. Exact structure depends on version, plugin, and transformation state.

It differs from:
- **Dashboard JSON:** dashboard configuration.
- **Query request JSON:** request model sent to the datasource.
- **Datasource raw response:** native protocol/plugin response.
- **Panel result JSON:** normalized data shown by inspector.

Read tab labels and actual content before assuming which layer a JSON snippet represents.

### 6.2. Elements to Look For

When inspecting data frame JSON, look for:
- Frame name.
- Fields.
- Field types.
- Values.
- Labels.
- Metadata.
- RefId if present.
- Config/unit/display information when serialized.

Simplified example:

~~~json
{
  "name": "http_requests",
  "refId": "A",
  "fields": [
    {
      "name": "Time",
      "type": "time",
      "values": ["2026-12-08T10:00:00Z", "2026-12-08T10:00:15Z"]
    },
    {
      "name": "Value",
      "type": "number",
      "values": [120, 125],
      "labels": {
        "status_class": "2xx",
        "service_name": "checkout-api"
      }
    }
  ]
}
~~~

This JSON illustrates how to think about frames rather than guaranteeing exact current Grafana serialization. Actual field value/label layouts may differ.

### 6.3. Using JSON to Track Down Missing Fields

For instance, a Table panel lost its `service_name` column:
1. Open JSON in source/raw view if supported.
2. Search labels/metadata for `service_name`.
3. Open JSON after transformations if supported.
4. If the field exists in raw yet disappears in transformed output, check transformations.
5. If raw lacks the label, check PromQL aggregation or datasource response.

### 6.4. Large JSON Payloads and Sensitive Data

A frame JSON can contain thousands of values, labels, or log messages. Never paste an entire dump into an issue just to demonstrate one bug. Instead:
- Extract the minimal snippet needed to reproduce.
- Redact secrets and PII.
- Record time range, UID, and refId.
- Store full captures in secured storage if policy requires.
- Never paste raw datasource credentials or auth headers.

---

## 7. Query Tab: Requests, Interpolation, and Responses

### 7.1. Why Editor Queries Differ from Runtime Requests

Query editor might show:

~~~promql
sum(rate(http_requests_total{service_name=~"$service"}[$__rate_interval]))
~~~

Yet runtime requests also depend on:
- What value `$service` interpolates to.
- What `$__rate_interval` evaluates to.
- Time range `from` and `to`.
- Step/interval.
- Max data points.
- Query type (instant/range).
- Datasource UID.
- RefId.
- Format/legend options.
- Plugin-specific request parameters.

Therefore, reading query text in the editor alone is insufficient to reproduce errors.

### 7.2. Verify Datasource and RefId

In the query/request view:
- Verify datasource name, type, and UID.
- Confirm query A/B/C matches the query under investigation.
- Check mixed datasource setup if the panel uses multiple sources.
- Identify which expressions/refIds depend on other queries.
- Check whether any target is disabled or hidden.

For example, a panel holds Prometheus A and Loki B; a Loki failure does not imply Prometheus A failed.

### 7.3. Verify Time Range and Timezone

A range query request holds start, end, and interval. Confirm:
- `from`/`to` match the incident window.
- Absolute vs. relative range.
- Display timezone and conversion rules.
- Query step is neither too coarse nor overly dense.
- Time range stays within retention.
- Browser time and datasource evaluation time align properly.

Opening a `Last 1 hour` link 30 minutes later shifts the runtime query window.

### 7.4. Verify Interval and Max Data Points

Grafana calculates query intervals from time range, panel width, max data points, min interval, and datasource behavior. Resizing a panel or viewport can change resolution.

When spikes disappear:
- Inspect request `step`.
- Check whether source samples are dense enough.
- Check downsampling and aggregation.
- Test a shorter range in staging/Explore.
- Avoid raising point limits unboundedly if backend queries are already expensive.

### 7.5. Variables and All

When a panel returns too many series:
- Check `$service`, `$environment`, and `$cluster`.
- Inspect interpolated values inside the request.
- Check whether `All` turns into a broad regex or drops filters.
- Check multi-value formatting and escaping.
- Confirm the Viewer is authorized for the selected scope.

Variables are UI/query filters, not data-level authorization.

### 7.6. Responses and Query Errors

Query inspector reveals responses or error messages returned by the datasource/plugin. Classify them:
- Query syntax error.
- Datasource timeout or unavailability.
- Permission denied or tenant mismatch.
- Invalid variable or interpolation.
- Successful empty result.
- Partial response or warning.
- Post-query transformation error.

Never lump everything under "Grafana error"; identify the failing layer.

### 7.7. Query Requests Can Hold Sensitive Details

Before sharing query JSON:
- Strip auth headers, cookies, and tokens.
- Inspect SQL literals, customer IDs, and tenant names.
- Check URLs and trace IDs.
- Never post requests containing sensitive data to unapproved channels.
- Use test data or sanitized queries whenever possible.

---

## 8. Classifying States and Errors Before Editing Queries

### 8.1. Six Easily Confused States

| State | Observable Evidence | What to Verify |
| --- | --- | --- |
| **Has data** | Frames/values present | Timestamp, unit, scope, and freshness |
| **Valid zero** | Numeric sample equal to zero | Does raw frame hold zero at that timestamp? |
| **No data / empty** | Query succeeds with zero series/rows | Selector, time range, ingestion, and coverage |
| **Stale** | Values exist, yet final sample is outdated | Last sample timestamp, scrape/ingest lag |
| **Partial** | Some queries/targets/series returned data | Warnings, missing instances, backend response |
| **Query error** | Datasource/plugin returned an error | Request, permissions, syntax, timeout, backend |

Panels do not all render empty states identically. Empty results may appear as No data, N/A, or custom text depending on configuration.

### 8.2. Zero Does Not Equal No Data

Examples:
- `http_requests_total` rate returns `0` while the telemetry pipeline is active: likely valid zero.
- Query returns no series because scraping failed: no evidence for zero.
- Query returns null because a join lacked a match: not zero.
- Stat has a No value mapping to `0`: masks an empty result.

In inspector, verify raw data frames and timestamps before reading threshold colors.

### 8.3. Stale Data

A panel can keep showing an old reading when:
- Scrape target is down.
- Remote write lags.
- Logs/traces ingestion lags.
- Query range still covers an earlier sample inside the window.
- Transform uses Last not null.

Compare the final sample's timestamp against current inspection time. A dashboard's `Last updated` clock or refresh timestamp is not necessarily the sample's timestamp.

### 8.4. Partial Data

A mixed-datasource or multi-query panel can experience:
- Query A succeeds.
- Query B times out.
- Query C returns partial results.
- Some instances lack samples.

If a Stat computes `A/B`, output can turn empty or wrong even though one query succeeded. Inspect every refId rather than just the panel summary message.

### 8.5. Query Errors Differ from Transformation Errors

- **Query error:** datasource request failed or backend errored.
- **Transformation error:** query returned data, yet Join/Reduce/Organize fields failed to process the shape.
- **Render/config error:** frame holds data, yet visualization/field options/plugins failed to render accurately.

Separating these prevents editing queries when the fault lies in transformations or visualizations.

### 8.6. Loading and Timeouts

Prolonged loading can stem from:
- Query queueing / backend execution.
- Datasource/network timeouts.
- Oversized responses.
- Heavy transformations.
- Slow panel plugin rendering.
- Excessive panels or aggressive refreshes on the dashboard.

Inspector reveals clues, yet Grafana and datasource logs/metrics are needed to pinpoint exact causes.

---

## 9. Diagnosing Prometheus with Panel Inspector

### 9.1. Inspect Executed PromQL

Example query editor:

~~~promql
sum by (status_class) (
  rate(http_requests_total{
    service_name=~"$service",
    environment=~"$environment"
  }[$__rate_interval])
)
~~~

In request/query view, confirm:
- Actual `$service` value.
- Actual `$environment` value.
- Interpolated `$__rate_interval`.
- Time range and step.
- Datasource UID/type.
- RefId.
- Range query vs. instant query.

If runtime queries target `staging` while the dashboard title says `production`, the fault is variable context, not necessarily PromQL.

### 9.2. Inspect Series Counts and Labels

In Data/JSON:
- How many series returned?
- Which labels survived `sum by`?
- Are `service_name`, `environment`, and `status_class` present as expected?
- Did `instance` remain and inflate cardinality?
- Did label selectors exclude expected series?

Example:

~~~promql
sum by (status_class) (
  rate(http_requests_total{service_name="checkout-api"}[5m])
)
~~~

This intentionally keeps `status_class` while aggregating away other labels. If the panel needs an `instance` breakdown, `instance` cannot be recovered post-aggregation.

### 9.3. Query Returns Empty Vector

Steps:
1. Check time range and timezone.
2. Check interpolated variables.
3. Open Explore with identical datasource, query, and range.
4. Check actual metric names and labels.
5. Check `up` or scrape health if authorized.
6. Check whether the metric is emitted only after a first event.
7. Check retention and remote-write lag.
8. Confirm the query is not aggregating or filtering out all series.

Never add `or vector(0)` before understanding why the result is empty. Zero fallbacks fit specific metrics yet fabricate false health when telemetry drops.

### 9.4. Query Returns Too Many Series

When Data/Stats show surging frames/points:
- Check variable `All`.
- Check whether selectors omit `service` or `environment`.
- Check whether queries group by high-cardinality labels.
- Check time range and step.
- Trim labels or aggregate to needed dimensions.
- Move instance-level detail to drill-down dashboards.

Never strip critical labels needed for root-cause analysis.

### 9.5. Histograms and Quantiles

When dashboards display p95:
- Identify the histogram metric and bucket labels.
- Check that `le` buckets exist in raw results for classic histograms.
- Confirm `histogram_quantile` wraps `rate()` over buckets cleanly.
- Confirm unit is seconds vs. milliseconds.
- Never average per-instance p95s to report fleet-wide p95.

Illustrative classic histogram query:

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service_name="checkout-api"
    }[5m])
  )
)
~~~

Inspector reveals frames/results and request parameters, yet quantile accuracy still demands understanding the metric schema.

### 9.6. Comparing Panel Against Explore

For a fair comparison:
- Use identical datasource UID.
- Copy the interpolated query if possible.
- Keep identical absolute time range.
- Keep matching step/interval.
- Keep identical variables and filters.
- Compare raw results before transformations.
- Then compare panel output after transformations.

If Explore is right while the panel is wrong, focus on interpolation, transformations, field options, and panel-level overrides.

---

## 10. Diagnosing Loki Logs and LogQL

### 10.1. Runtime Queries Differ from Query Text

Example:

~~~logql
{service_name="checkout-api", environment="production"} |= "timeout"
~~~

Check:
- Correct Loki datasource and tenant.
- Matching label names and values.
- Time range and timezone.
- Logs query vs. metric query mode.
- Line limit / max lines and sort direction.
- Line filter string accuracy.
- Whether the request was truncated by line limits.

### 10.2. Zero Log Lines Is Not Automatically an Error

An empty Logs panel can result from:
- No logs matching the filter.
- Wrong service/environment.
- Ingestion lag.
- Expired retention.
- Wrong tenant.
- Missing user permissions.
- Query error or timeout.

Read Query inspector alongside error messages and request context.

### 10.3. Inspect Raw Log Fields

In Data/JSON:
- Are timestamps accurate?
- Do log lines contain messages?
- Are labels/structured metadata intact?
- Is Trace ID parsed/extracted cleanly?
- Do JSON parsers extract expected fields?
- Are lines truncated by limits or UI settings?

If a post-transformation Table lacks `trace_id`, inspect the raw frame first. If raw logs lack trace IDs, inspect instrumentation and the log pipeline.

### 10.4. Log Queries vs. Metric Queries

Log queries return log entries; metric queries like `count_over_time` return numeric series. A metric panel can count errors without carrying messages, stack traces, or Trace IDs to reconstruct raw logs.

Example:

~~~logql
sum by (level) (
  count_over_time(
    {service_name="checkout-api"} |= "error" [5m]
  )
)
~~~

If inspector shows only numeric values over time, that is valid output from a metric query, not lost log lines.

### 10.5. Inspect Limits and Query Cost

When a panel lags:
- Check query range and line limits.
- Confirm selectors include selective label filters.
- Inspect parser/regex filters.
- Check whether the query scans massive log volumes.
- Inspect stream counts and returned entry counts.
- Compare backend duration vs. response size.

Inspector may show row counts and response sizes without exposing total bytes/chunks Loki scanned in storage. Check Loki query frontend/backend metrics if needed.

### 10.6. Protecting Log Data on Export

Log entries can contain:
- Emails / customer IDs.
- URL query parameters.
- Request/response payloads.
- Authorization headers.
- Session IDs.
- Stack traces with internal paths.

Never download and share raw CSV/JSON dumps without review. Inspector does not auto-redact data.

---

## 11. Diagnosing Tempo Traces

### 11.1. Verify Query Type and Scope

Tempo supports TraceQL searches, direct Trace ID lookups, and correlated workflows. Check:
- Datasource UID and tenant.
- Accurate Trace ID passed.
- Time range and search filters.
- Service/resource attributes.
- Limits and query type.
- Viewer permissions.
- Sampling, retention, and ingestion lag.

### 11.2. Missing Trace Does Not Prove Request Never Ran

Causes include:
- Trace not sampled.
- SDK/collector failed to export.
- Broken context propagation.
- Tempo has not ingested the trace yet.
- Trace expired past retention.
- Search filter used wrong attribute name.
- Malformed Trace ID.
- Viewer lacks permission or targeted wrong tenant.

Cross-check metrics and logs; never assume "the request never happened" just because TraceQL returns empty.

### 11.3. Inspect Span Data

When inspector displays trace results as frames/metadata, inspect:
- Trace ID.
- Span ID / parent span.
- Service/resource name.
- Operation name.
- Start time / duration.
- Span status.
- Events/attributes if returned by the query.
- Links to logs/metrics if configured.

A trace search result might omit the full span tree. Open the trace detail view by Trace ID when needed and check permissions.

### 11.4. Check Data Links

When clicking from a Loki log into Tempo:
- Is the Trace ID intact?
- Does the link pass the right datasource UID?
- Are environment and tenant preserved?
- Is the time context valid?
- Does the viewer have Tempo permissions?

A broken link may be a mapping or permission issue rather than a bad Trace ID.

### 11.5. Sampling and Counts

Never substitute trace search counts for HTTP request counts when sampling is enabled. Inspector verifies query outputs and returned limits; check sampling policies in SDK, collector, and backend configs.

---

## 12. Diagnosing SQL and Compatible Datasources

### 12.1. Query Succeeds, Yet Panel Is Still Wrong

For SQL datasources, inspect:
- Dispatched query/parameters after macro interpolation.
- Column names and data types.
- Timestamp timezones.
- Whether the time column is aliased as required by the plugin.
- Unexpected nulls or strings in numeric fields.
- Sort order and row limits.
- Post-query transformations.

Illustrative query:

~~~sql
SELECT
  event_time AS time,
  service_name,
  COUNT(*) AS error_count
FROM application_events
WHERE event_time >= $__timeFrom()
  AND event_time <= $__timeTo()
  AND service_name = 'checkout-api'
GROUP BY event_time, service_name
ORDER BY time;
~~~

Macro and time syntax depend on datasource plugin and SQL dialect. Inspect the runtime query rather than copying examples verbatim.

### 12.2. Data Types and Timezones

An `event_time` column returned as a string can prevent panels from recognizing the time axis. A count returned as decimal/string can break Reduce calculations and thresholds.

Inspect raw frames and field types before changing visualizations.

### 12.3. Row Limits and Pagination

A table capped at 100 rows may reflect a query `LIMIT`, datasource cap, or panel/export cap. Never assume only 100 events exist in the database. Check:
- SQL `LIMIT`.
- Datasource/plugin row caps.
- Pagination.
- Time range.
- Inspector row count.
- Query plans / backend logs if authorized.

### 12.4. Never Paste Sensitive Production Data into Public Tools

Query requests/responses can contain literals, customer IDs, or row values. When filing issues:
- Use synthetic schemas/tables.
- Redact sensitive values.
- Keep only minimal query structure needed to reproduce.
- Use staging datasets wherever possible.

---

## 13. Inspecting Transformations by Comparing Raw vs. Transformed Data

### 13.1. Why Is This Step Necessary?

A panel can query accurately while a transformation distorts results. For example:
- Filter data by values drops 5xx rows.
- Reduce uses Mean instead of Last.
- Join by field doubles rows.
- Organize fields hides needed columns.
- Replace null with zero creates false health.
- Convert field type flips strings/numbers improperly.

### 13.2. Inspection Steps

1. Open inspector Data tab.
2. Inspect raw results if an option exists.
3. Record frame, row, and field counts.
4. Enable Apply transformations if supported, or inspect the pipeline in the editor.
5. Inspect transformed results.
6. Pinpoint the first transformation altering shape or values.
7. Step through the editor by toggling transforms on a test copy.
8. Verify fixed output over the exact same time range.
9. Restore unrelated settings.

### 13.3. Filter Transformations

If a Table lacks `service`:
- Does the raw frame carry the `service` field or label?
- Did Filter fields by name drop the column?
- Did Filter data by values exclude the rows?
- Did a variable restrict the query response?
- Does the filter run before or after Join?

Never insert fake fields to mask missing dimensions dropped by earlier queries.

### 13.4. Reduce Transformations

A Stat might show 0.3 while Time series ends at 0.8:
- Is Reduce set to Mean instead of Last?
- Is Last non-null active?
- Are multiple series present with calculation picking one series?
- Does time range differ?
- Does the frame contain nulls?
- Did unit/decimal formatting change readability?

Inspector Data shows raw values; panel options show the active reduce mode.

### 13.5. Joins and Calculations

When joining Query A and Query B:
- Are join keys unique?
- Do timestamps align?
- Did rows duplicate?
- Do missing series produce nulls or drop rows?
- How do calculations handle zero denominators?
- Do A and B share compatible units?

Spot-check a few timestamps directly against source queries before trusting derived Stat panels.

### 13.6. Transformations Are Not Security Boundaries

Hiding columns or filtering rows inside a panel does not guarantee fields were omitted from datasource responses. If Viewers must not see raw values, restrict data at the backend, datasource, or tenant before it reaches the browser.

---

## 14. From Inspector to Fix: An Ordered Investigation Workflow

### 14.1. Eight-Step Workflow

1. **Record symptoms:** panel title, UID, ID, viewer role, time range, variables.
2. **Open Data:** confirm whether frames, fields, and values exist.
3. **Open Query:** confirm datasource, refId, request, and interpolation.
4. **Open Stats:** inspect query timing, rows/frames/points, and payload if available.
5. **Open JSON:** inspect metadata and field types when shapes look anomalous.
6. **Classify:** query, datasource, permission, transformation, visualization, or freshness.
7. **Cross-check:** Explore, backend metrics/logs, or sibling panels under identical conditions.
8. **Fix and retest:** edit only the proven failing layer, then retest as Viewer across related states.

### 14.2. Symptom → Investigation Direction Matrix

| Symptom | Data | Query | Stats | Priority Direction |
| --- | --- | --- | --- | --- |
| Panel No data | Empty frame? | Query succeeded? | 0 rows/frames? | Selector/time/ingestion |
| Suspicious Stat 0 | Raw zero or null? | Fallback/selector? | Points present? | Mapping / No data semantics |
| Slow panel | Many frames/rows? | Wide request range? | High duration/payload? | Backend vs. frontend |
| Missing series | Missing labels/frames? | Group by/selector? | Frame count dropped? | Query/schema/telemetry |
| Table missing column | Raw field present? | Labels returned? | Field count? | Transformation / field config |
| Query timeout | Response returned? | Datasource/refId? | Timing? | Backend/queue/timeout |
| Explore differs from panel | Raw frames differ? | Interpolation/time/step? | Response sizes? | Context/transform |
| Fails only for Viewer | Frames present? | Access denied? | Query execution? | RBAC/datasource/tenant |

### 14.3. Do Not Change Multiple Things Simultaneously

If you simultaneously change:
- The query.
- Variable defaults.
- Time range.
- Transformations.
- Units.

when the panel recovers, you will not know which edit fixed the cause. On staging, adjust one targeted layer at a time with before/after evidence.

### 14.4. When to Escalate

Escalate to datasource/platform owners when:
- Direct queries also time out.
- Multiple dashboards on the same datasource fail.
- Datasource permissions or tenant mappings are unclear.
- Prometheus scraping or remote-write is degraded.
- Loki ingestion or query frontend reports errors.
- Tempo search, retention, or collectors fail.
- Inspector lacks sufficient backend metrics to diagnose.

Include sanitized queries, time range, shareable datasource type/UID, error codes, and request correlation IDs if available.

---

## 15. Using Inspector to Evaluate Panel Performance

### 15.1. Separating Time by Layer

A panel taking 4 seconds to render may break down as:
- 2.5 s backend query execution.
- 300 ms Grafana/plugin response processing.
- 700 ms transformations.
- 500 ms browser rendering.

Numbers are illustrative. Panel/Query inspector exposes partial timings yet rarely measures the full chain. Combine with browser performance tools and datasource metrics when needed.

### 15.2. Reading Query Timing

When timing is high:
- Compare direct query execution in Explore.
- Confirm datasource and tenant.
- Check time range, step, interval, and max data points.
- Check selectors, aggregations, and cardinality.
- Check backend query queue and load.
- Distinguish cold cache from warm cache.

Never raise timeouts before knowing why a query is slow. Increasing timeouts often just makes users wait longer while masking inefficient queries.

### 15.3. Reading Frame/Row/Point Counts

Warning signs:
- Unexpected frame surge: broad selector or new high-cardinality labels.
- Row surge: query returning raw events or Join multiplying rows.
- Point surge: long time range or overly tiny step.
- Field surge: Labels to fields or metadata expansion.

Compare against baselines and visualization intent. A Table needing 50 rows will crawl if fed 100,000 rows even when the backend query runs quickly.

### 15.4. Payload and Browser Render

When responses are large:
- Drop unneeded dimensions.
- Aggregate in the datasource/backend.
- Split detailed views into drill-down queries.
- Cap rows/points intentionally.
- Split panels by operational question.
- Avoid Grafana-side Joins on massive frames when backend joins are feasible.

Never coarsen resolution so aggressively that spikes vanish or p95/SLI accuracy breaks.

### 15.5. Fair Before/After Comparisons

| Condition | Keep Fixed |
| --- | --- |
| Dashboard | Same UID/version, or log differences |
| Panel | Same panel ID / query purpose |
| Datasource | Same UID/type/tenant |
| Time | Same absolute range and timezone |
| Variables | Same service/environment/cluster |
| Query options | Same step/max data points/min interval |
| Cache | Note cold/warm and TTL if known |
| Viewer | Same role and permissions |
| Client | Same browser, viewport, and zoom |
| Backend | Note version/load differences if any |

Repeat multiple runs and record median/p95 where measurable. A single refresh is insufficient for performance claims.

### 15.6. When Stats Are Insufficient

Panel inspector is not a system-wide profiler. If queries run fast in inspector yet the dashboard still feels sluggish, inspect:
- Grafana server logs and metrics.
- Datasource backend metrics.
- Browser DevTools Performance and Network tabs.
- Total panel count and refresh schedules.
- Plugin render performance.
- Transformation overhead and payload size.
- Network latency between Grafana and datasources.

---

## 16. Data Links, Annotations, and Cross-Signal Correlation in Diagnostics

### 16.1. Inspector Checks Data Before Opening Links

When a series links to another dashboard, Loki, or Tempo, verify first that the frame contains:
- Accurate service/environment.
- Trace ID or span ID.
- Timestamp.
- Datasource context.
- Labels required by the link template.

If a field is missing from the frame, the link will not interpolate cleanly.

### 16.2. Inspecting URL Interpolation

For data links:
- Check template variables.
- Confirm special characters are URL-encoded.
- Confirm time range passes in the expected format.
- Confirm target datasource UID and tenant.
- Never place tokens or passwords in URLs.
- Confirm recipients hold permissions at the destination.

Do not assume a link works merely because it highlights on hover; click and test it on staging with real context.

### 16.3. Annotations and Event Timelines

Deployment annotations help explain metric spikes. When inspector reveals anomalous annotation timestamps:
- Check timezone.
- Inspect annotation query/source.
- Compare event timestamp against metric samples.
- Confirm dashboard range covers the annotation event.
- Confirm whether the annotation comes from backend data or manual entry.

### 16.4. Cross-Signal Does Not Auto-Correlate

Metrics, logs, and traces can use differing service names and attribute keys. If links open empty views:
- Compare `service_name` label against `service.name` resource attribute.
- Confirm Trace ID exists inside logs.
- Check datasource UIDs.
- Check tenant and environment.
- Verify context propagation and instrumentation.

Inspector only confirms which fields/values exist in the panel frame; pipeline correlation must be verified across telemetry producers.

---

## 17. Access Permissions and Data Safety When Using Inspector

### 17.1. Inspector Does Not Bypass Datasource Permissions

A user may open a dashboard while datasource authorization rejects queries. Depending on Grafana edition, roles, and configuration:
- Viewers may view panels without Explore access.
- Certain datasources require dedicated permissions/tenants.
- Mixed queries may succeed partially.
- Links to Tempo/Loki may return Access denied.

Document the active role during diagnostics; never use an admin's personal token to "prove" Viewers have access.

### 17.2. Query JSON Can Expose Internal Structure

Requests may contain:
- Internal datasource URLs.
- Tenant identifiers.
- Database/schema names.
- Label/service topology.
- SQL query text.
- Trace IDs or customer IDs.
- Plugin-specific headers/parameters.

Redact inspector output per policy before sharing outside your team.

### 17.3. Raw Data and Exports Can Be More Sensitive Than Visualizations

A Table may show 5 columns while Data/JSON/CSV exposes extra fields or rows. Never assume inspector output was sanitized by UI display settings.

Rules:
- Open only the data needed for the task.
- Never paste raw frames into public issues.
- Use sanitized samples.
- Constrain time ranges and row counts.
- Store evidence in access-controlled systems.

### 17.4. Never Treat Transformations as Security Controls

Filter/Organize fields hide columns visually without guaranteeing the browser never received them. If Viewers must not see sensitive fields, filter them at the datasource, backend, tenant, or ingestion pipeline.

### 17.5. Never Record Credentials in Evidence

Never capture or copy:
- Authorization headers.
- Session cookies.
- API tokens.
- Datasource passwords.
- Secrets inside query parameters.

When troubleshooting auth failures, record status codes, sanitized errors, and test identity—never secret values.

---

## 18. Writing Reproducible Diagnostic Reports

### 18.1. Report Template

~~~text
Issue ID: OBS-EXAMPLE-01
Dashboard: Checkout SLI Overview
Dashboard UID: checkout-overview
Panel: 5xx error ratio
Panel ID: 12
Grafana version: [version]
Datasource: Prometheus / UID: prometheus-main
Viewer role: Viewer
Environment: production
Service: checkout-api
Time range: 2026-12-08T10:00:00Z to 2026-12-08T10:30:00Z

Expected:
  Error ratio reflects 5xx / total requests within the same scope.

Observed:
  Panel displays 0%, while alerts report rising 5xx.

Inspector evidence:
  Query A: returns 5xx series.
  Query B: returns total request rate.
  Expression C: returns empty frame after calculation.
  Raw values: verified and redacted.

Likely layer:
  Expression/transformation; instrumentation failure not yet concluded.

Next checks:
  Check alignment, denominator, null handling, and Viewer behavior.

Impact:
  Risk of dashboard presenting false healthy state.

Owner:
  [team/service owner]
~~~

This is a fictional template, not evidence from a live system. Record only observations directly verified.

### 18.2. Keep Expected and Observed Separate

- **Expected:** accurate outcome per SLI/metric definition.
- **Observed:** what the panel/inspector actually showed.
- **Hypothesis:** plausible unconfirmed cause.
- **Evidence:** concrete frames, queries, errors, and timings.
- **Next step:** test isolating competing hypotheses.

Never write hypotheses as confirmed root causes before verifying the backend.

### 18.3. Minimum Required Evidence

An issue report generally needs:
- Dashboard UID / panel ID.
- Grafana/datasource versions where relevant.
- Time range, timezone, and variables.
- Viewer role.
- Query/refId and datasource.
- Data frame summary or error message.
- Stats/timing for performance issues.
- Redacted screenshots.
- Explore/backend cross-check results.
- Owner and blast radius.

### 18.4. Preserving Reproducibility

- Use absolute time ranges when investigating historical incidents.
- Record all variable selections.
- Record refresh/interval settings.
- Record dashboard version/commit if provisioned.
- Do not modify queries mid-evidence-collection.
- If an emergency fix is required, save the prior state and note timestamps.

---

## 19. Using Inspector in Dashboard as Code and CI/CD

### 19.1. Inspector Is a Runtime Tool

Git JSON shows declared queries and transformations, whereas inspector verifies how the dashboard executes at runtime:
- Interpolated queries.
- Valid datasource UIDs.
- Returned response frames.
- Expected post-transformation shapes.
- Viewer permissions.
- Working panel/plugin rendering.

Code review and runtime inspection complement each other.

### 19.2. Staging Workflow

1. Deploy dashboard JSON to staging.
2. Open the dashboard under a Viewer identity.
3. Select test service, environment, and time range.
4. Open inspector on critical panels.
5. Verify queries, refIds, and datasources.
6. Compare raw and transformed frames.
7. Check Stats and payload baselines.
8. Test No data, Error, and partial states.
9. Test data links to Loki and Tempo.
10. Archive redacted evidence in the release record.

### 19.3. Regression Testing After Changes

When a PR alters:
- PromQL/LogQL/TraceQL.
- Variables.
- Datasource UIDs.
- Panel IDs.
- Transformations.
- Field options, units, or thresholds.

identify affected panels and run inspector smoke checks. Minor title edits do not require full frame dumps, whereas query/SLI changes require semantic checks.

### 19.4. Detecting Configuration Drift

If Git specifies Query A yet inspector dispatches a different request:
- Did variable interpolation differ?
- Was the dashboard not yet deployed at runtime?
- Did provisioning overwrite edits, or vice versa?
- Did the datasource plugin rewrite the request?
- Are users viewing a different dashboard UID or folder?
- Was the panel edited directly in the UI?

Compare dashboard JSON/actual state against runtime query requests; they are distinct layers.

### 19.5. Do Not Store Full Inspector Dumps in CI by Default

Outputs can be huge and sensitive. Retain only:
- Row, frame, and timing summaries.
- Redacted error codes/messages.
- Assertion results.
- Sanitized test screenshots or small JSON fixtures.
- Dashboard UID, panel ID, commit hash, and environment.

---

## 20. Common Mistakes When Using Panel Inspector

| Mistake | Why It Is Wrong | Right Practice |
| --- | --- | --- |
| Seeing No data and declaring datasource broken | Query may succeed with empty results | Inspect request/response and time/variables |
| Seeing Stat zero and concluding no errors | Zero may come from mappings or fallbacks | Check raw frames and timestamps |
| Comparing panel and Explore over different time ranges | Conditions do not match | Use identical absolute range and datasource |
| Checking only Query editor | Misses runtime interpolation | Inspect Query/request view |
| Checking only Stats query time | Misses transformations and browser render | Combine browser and backend metrics |
| Seeing missing field and rewriting PromQL immediately | Transformation may have dropped it | Compare raw vs. transformed frames |
| Confusing inspector JSON with Dashboard JSON | Two completely different layers | Verify what the active tab represents |
| Pasting full request JSON into tickets | May leak secrets or PII | Redact and extract minimal snippet |
| Using Admin to test Viewer issues | Different permissions | Test with matching identity/role |
| Using trace count as request count | Sampling skews populations | Use metrics or recording rules |
| Adding zero fallbacks to every empty query | Manufactures false health | Separate zero, No data, and Unknown |
| Changing multiple settings at once | Obscures root cause | Change one layer per step with baseline |
| Checking only one refId | Panels often combine multiple queries/expressions | Inspect every dependency |
| Assuming panel refresh guarantees fresh samples | Caching, lag, or staleness may exist | Inspect sample timestamps and freshness |

---

## 21. Case Study 1 — Stat Shows 0%, Yet Alerts Report Rising 5xx

### Context

The `checkout-api` dashboard has a 5xx error ratio panel. The panel displays `0%` on a green background while system alerts report climbing 5xx rates.

### Inspector Clues

- Query A Data tab shows 5xx series.
- Query B shows total request rate.
- Expression C after division returns an empty frame.
- Panel configures a No value mapping to `0`.
- Query request holds the expected time range, yet a variable differs from the dashboard title.

### Investigation

1. Identify refIds A, B, and C.
2. Check request parameters and interpolated variables.
3. Check denominator and timestamp alignment.
4. Inspect raw frames before the expression.
5. Inspect No value mapping.
6. Compare against raw PromQL in Explore.

### Cause

The panel rendered a fallback zero when the expression yielded no value; zero was not a verified sample.

### Remediation

Fix scope/time alignment, display Unknown/No data when evidence is absent, and retest across valid zero, zero denominator, and query error scenarios.

**Lesson:** Inspector separates real data from panel presentation; never trust green backgrounds unless raw data confirms health.

---

## 22. Case Study 2 — Time Series Missing a 5xx Series

### Context

A dashboard expects `2xx`, `4xx`, and `5xx` lines. After an instrumentation update, only `2xx` and `4xx` appear.

### Clues

- Data tab shows two frames.
- JSON shows no `status_class=5xx` label.
- Query request targets the right service and environment.
- Explore running the same query also returns no 5xx.

### Investigation

- Inspect metrics and labels in Prometheus.
- Check whether the exporter initializes a 5xx series when zero errors have occurred.
- Check scrape coverage and target health.
- Cross-check error logs in the same time range.
- Check whether selectors filter the wrong status label name.

### Possible Causes

Series not initialized until first event, or instrumentation renamed labels. Inspector alone cannot confirm; verify raw metrics.

### Remediation

Update instrumentation/recording rules or queries to match real schemas; display missing-data states clearly when no samples exist.

**Lesson:** An absent series differs from a series holding value zero.

---

## 23. Case Study 3 — Slow Panel Despite Low Query Timing

### Context

A Table panel lists instances. Inspector shows fast query execution, yet users wait several seconds before the page responds.

### Clues

- Low query duration.
- Data tab contains tens of thousands of rows.
- JSON response includes numerous labels.
- Panel applies Join, Organize fields, and Sort.
- Browser CPU spikes when opening the panel.

### Investigation

1. Record row and frame counts.
2. Disable transformations one by one on staging to pinpoint the expensive step.
3. Compare response size against browser render time.
4. Evaluate whether the overview dashboard really needs every instance.
5. Test Prometheus-side aggregation or a dedicated drill-down dashboard.

### Remediation

Narrow query scope and dimensions, reduce rows/points, move details to drill-down dashboards, and keep only essential transformations.

**Lesson:** A fast query does not guarantee a fast panel; the browser is part of the execution path.

---

## 24. Case Study 4 — Explore Is Right, Panel Is Wrong

### Context

An engineer runs PromQL in Explore and sees rising p95 latency. The dashboard panel querying the same metric displays a low reading.

### Clues

- Query editor shares the same core expression.
- Request view reveals `$environment` interpolated to `staging`.
- Dashboard title says `production`.
- Panel Reduce transformation uses Mean instead of Last.
- Explore time range differs from panel time range.

### Investigation

Compare datasource UID, interpolated variables, absolute time range, step, and transformations.

### Remediation

Set appropriate default variable/time contexts, align Reduce mode with business needs, and retest under identical conditions.

**Lesson:** Identical query text does not guarantee identical runtime requests or panel results.

---

## 25. Case Study 5 — Empty Logs Panel After Tenant Change

### Context

A Viewer opens a production dashboard. Metrics panels load cleanly, while the Loki Logs panel shows Access denied or No data.

### Clues

- Prometheus Query A succeeds.
- Loki Query B hits a tenant/permission error.
- Dashboard uses mixed datasources.
- Viewer holds folder permissions yet lacks Loki tenant access.

### Investigation

Check refId B, datasource UID, tenant routing, identity, and permissions using an authorized test Viewer account.

### Remediation

Grant appropriate datasource/tenant permissions if logs are needed; otherwise keep overview access and document escalation paths. Never embed admin tokens in links.

**Lesson:** Opening a dashboard does not guarantee access to every datasource inside its panels.

---

## 26. Case Study 6 — Tempo Fails to Find Trace Despite Trace ID in Logs

### Context

Loki logs contain a Trace ID, yet clicking the Tempo link finds no trace.

### Clues

- Raw log frame holds the Trace ID.
- Data link passes a value, possibly with flawed encoding.
- Tempo datasource UID mismatches expectations.
- The trace may have been dropped by sampling or expired past retention.

### Investigation

1. Read the Trace ID from raw logs rather than truncated display strings.
2. Inspect data link interpolation and encoding.
3. Check datasource UID and tenant.
4. Check trace retention and sampling.
5. Check Viewer permissions and time context.

### Remediation

Fix broken mappings/links; if traces are absent due to sampling/retention, document the limitation and cross-reference metrics and logs.

**Lesson:** Having a Trace ID in logs does not guarantee the trace backend still stores that trace.

---

## 27. Case Study 7 — Table Loses Column After Transformation

### Context

A Table panel used to show `service_name`, `instance`, and `error_count`. After adding a transformation, `service_name` disappeared.

### Clues

- Raw Data frame still contains the `service` label.
- Transformed frame lacks the `service` field.
- Organize fields or Filter fields by name was added in a recent PR.

### Investigation

Inspect transformation order and disable steps one by one on staging to pinpoint the first step dropping the field.

### Remediation

Retain the field in transformations, verify Join/Organize fields order, and add a regression test for Table schema.

**Lesson:** If the raw frame retains the field, check transformations before touching queries.

---

## 28. Case Study 8 — Panel Shows Stale Value After Refresh

### Context

An on-call responder hits refresh, yet the Stat panel still shows the pre-recovery error ratio.

### Clues

- A fresh query request is sent.
- Returned data frame holds an outdated timestamp.
- Datasource/backend may serve cached results.
- Ingestion pipeline lags.
- Panel uses Last non-null.

### Investigation

Check sample timestamps, query time range, caching behavior, backend ingestion lag, and reduce modes.

### Remediation

Display freshness indicators, tune caching/refresh appropriately, resolve ingestion lag, and avoid presenting Last non-null as real-time when samples are stale.

**Lesson:** Refreshing a dashboard dispatches a read request; it does not prove source data updated recently.

---

## 29. Lab A — Investigating a No data Panel

**Goal:** Use Data, Query, and Stats tabs to distinguish empty results from query errors.

### Setup

- Staging Grafana.
- Test Prometheus datasource.
- Dashboard with a Time series panel.
- Inspect and Explore permissions.

### Steps

1. Record dashboard UID, panel ID, Grafana version, and viewer role.
2. Lock an absolute time range.
3. Open panel inspector and the Data tab.
4. Record frame, field, row counts, and timestamps.
5. Open Query/request view.
6. Confirm datasource UID, refId, interpolated variables, `from`/`to`, and `step`.
7. Open Stats if available and record timings/response metrics.
8. Run the same query in Explore under identical context.
9. Classify: successful empty query, or request error?
10. Inspect scrape health/metric labels if authorized.
11. Build one staging test query with samples and one with a non-matching selector.
12. Compare how the panel renders both outcomes.
13. Document expected/observed/evidence/next step.

### Result Sheet

| Field | Result |
| --- | --- |
| Dashboard UID / Panel ID | |
| Datasource / RefId | |
| Viewer role | |
| Time range / timezone | |
| Variables after interpolation | |
| Data frames / rows / points | |
| Query status | |
| Stats / timing | |
| Explore comparison | |
| Evidence-backed conclusion | |

**Pass criteria:** Never assume the datasource is down solely because a panel is empty; cleanly separate empty responses from query errors.

---

## 30. Lab B — Finding the Transformation Dropping a Field

**Goal:** Pinpoint the exact step causing a Table panel to lose a column.

### Setup

A Table panel with at least two queries or one query with labels/fields, configured with Filter, Join, Reduce, or Organize fields on staging.

### Steps

1. Record raw schema: field names, types, labels, and row count.
2. Open inspector Data/JSON.
3. Inspect transformed results if supported by the UI.
4. Record transformation order in the editor.
5. Disable one transformation in a test copy.
6. Check whether the field/rows return.
7. Repeat until pinpointing the first step dropping the field.
8. Inspect Join keys if row counts unexpectedly jump or drop.
9. Check null/zero handling.
10. Fix the transformation.
11. Compare output against raw queries / Explore.
12. Retest key values/labels and document evidence.

**Pass criteria:** Pinpoint the exact transformation and prove the field exists in raw output before being dropped at that step.

---

## 31. Lab C — Diagnosing Slow Queries and Large Responses

**Goal:** Separate backend query cost from response/render cost.

### Steps

1. Pick a staging panel running Prometheus or Loki queries.
2. Lock service, environment, and an absolute time range.
3. Open Query inspector and record timings/request parameters.
4. Open Data/Stats and record frames, rows, points, and response size if available.
5. Inspect browser performance/network timings where allowed.
6. Test shrinking the time range in a test copy.
7. Aggregate away unneeded labels or cap rows/points deliberately.
8. Preserve SLI semantics and compare values before and after.
9. Repeat measurements multiple times.
10. Check datasource backend metrics if inspector omits bytes scanned / execution cost.
11. Identify the main bottleneck: backend, network, transformation, or rendering.
12. Recommend fixes and note measurement limits.

**Pass criteria:** Report separates query duration from end-to-end panel time; never rely on a single metric alone.

---

## 32. Lab D — Testing Mixed-Datasource Panels and Viewer Permissions

**Goal:** Confirm panels combining Prometheus, Loki, and Tempo neither mask partial errors nor leak unauthorized data.

### Steps

1. Pick a staging dashboard combining Prometheus metrics, Loki logs, and Tempo links.
2. Record datasource UID/refId for each query.
3. Open inspector and check query status per source.
4. Log in with a Viewer identity matching target users.
5. Verify metrics panels work properly.
6. Inspect logs query/tenant and error messages.
7. Click a trace link with a test Trace ID.
8. Clearly distinguish No data, Access denied, timeout, and sampling.
9. Confirm request/JSON evidence is redacted.
10. Never swap in admin credentials.
11. Escalate to the datasource owner via proper channels if permission updates are needed.
12. Retest after permissions or mappings update.

**Pass criteria:** Identify exactly which queries pass/fail and why per datasource; Viewers access only authorized scope.

---

## 33. Capstone Exercise — Dashboard Reports Different Status Than the System

### Prompt

The `payments-overview` dashboard shows:
- Error ratio Stat displays `0%`.
- 5xx Time series is missing one series.
- Table lost the `service_name` column.
- Loki Logs panel is empty.
- Tempo link fails to open the trace.
- Users report slow loading after switching a variable to `All`.

Two user groups exist: Editor and Viewer. The dashboard was recently updated via provisioning.

**Requirements:**

1. Outline the order for opening inspector and tabs.
2. Identify queries, refIds, and datasources per panel.
3. Distinguish zero, No data, stale, and query errors.
4. Compare raw vs. transformed data to find the missing column.
5. Check PromQL labels and 5xx series instrumentation.
6. Check Loki tenant, permissions, and selectors.
7. Check Trace ID, datasource UID, sampling, and retention.
8. Read Stats to separate backend query time from browser render cost.
9. Assess how selecting `All` impacts cardinality and response size.
10. Verify Viewer permissions without using an Admin token.
11. Write an issue report using the Section 18 template.
12. Propose post-provisioning regression tests.
13. Identify evidence to preserve and fields requiring redaction.

### Solution Guide

| Symptom | Inspector Evidence Needed | Investigation Direction |
| --- | --- | --- |
| Stat 0% | Raw frames, refIds, No value mapping | Expression, denominator, zero vs. empty |
| Missing 5xx | Frame labels, query request | Instrumentation, selector, scraping |
| Table lost service | Raw vs. transformed fields | Filter / Organize fields / Join |
| Empty logs | Loki request, error, tenant | Permissions, selector, ingestion |
| Broken trace link | Trace ID, frame, data link URL | UID, encoding, tenant, retention |
| Slow dashboard | Stats, points, rows, payload | Variable `All`, cardinality, browser |
| Viewer differs from Editor | Query errors, role, datasource | RBAC and tenant access |

**Grading criteria:** Learners use inspector to gather evidence before editing; never collapse distinct symptoms into a single cause; never turn No data into Healthy; and never widen permissions to bypass errors.

---

## 34. Self-Check Questions

### Question 1 — Role
What questions does Panel inspector help answer when a panel displays anomalously?

### Question 2 — Tool Distinction
How does Panel inspector differ from Query editor?

### Question 3 — Query Inspector
What information layers can Query inspector inspect?

### Question 4 — Dashboard JSON
Is Dashboard JSON the same as the data frame JSON inside inspector?

### Question 5 — RefId
Why must multi-query panels be inspected per refId?

### Question 6 — Data Frame
What components typically make up a data frame?

### Question 7 — Labels
If a Table lacks the `service` column, what should you check before editing PromQL?

### Question 8 — Zero and No Data
How do you distinguish a zero sample from an empty result?

### Question 9 — Stale
Why might a Stat still display a number yet fail to reflect current status?

### Question 10 — Transformations
How do you locate the transformation that dropped a field?

### Question 11 — Stats
Why does query duration not equal time until the dashboard is usable?

### Question 12 — Response Size
Does response size always equal the amount of data scanned by the backend?

### Question 13 — Runtime Queries
Why can query text in the editor differ from the actual dispatched request?

### Question 14 — Variables
What should you check when choosing `All` makes a panel return too many series?

### Question 15 — Time Range
Why must you keep identical absolute time ranges when comparing a panel against Explore?

### Question 16 — Prometheus
If a query returns an empty vector, what should you check?

### Question 17 — Histograms
Why should you avoid averaging per-instance p95 values to estimate fleet-wide p95?

### Question 18 — Loki
Does a LogQL count query contain raw log messages to populate a Logs panel?

### Question 19 — Tempo
Does failing to find a trace prove the request never occurred?

### Question 20 — SQL
If a time column returns as a string, what problems can the panel face?

### Question 21 — Partial
When a multi-query panel has one query timing out, what should you do?

### Question 22 — Permissions
Does opening a dashboard guarantee every datasource query succeeds?

### Question 23 — Security
Why should you avoid pasting raw Query inspector requests into public tickets?

### Question 24 — Viewer
Why test with a Viewer identity rather than only Editor/Admin?

### Question 25 — Data Links
If a Tempo link fails, what should you check in the raw frame and link?

### Question 26 — Performance
When the query is fast yet a Table renders slowly, what should you inspect?

### Question 27 — Evidence
What context must a reproducible diagnostic issue record?

### Question 28 — CI/CD
What does inspector add on top of reviewing Dashboard JSON?

### Question 29 — Refresh
Why does refreshing a dashboard not guarantee new samples were ingested?

### Question 30 — Conclusion
When can a panel diagnosis be considered complete and accurate?

---

## 35. Reference Answers

1. Inspecting data/frames, query requests, stats, JSON, and errors processed by the panel to pinpoint the failing layer.
2. Inspector checks panel runtime behavior; Query editor is where expressions are written and tested.
3. Query model/request parameters, datasource/refId, response/errors, and plugin-reported timing/stats.
4. No. Dashboard JSON is configuration; inspector JSON usually represents data/result frames or response layers.
5. Because each refId may use a different datasource/query; final expressions depend on those input queries.
6. Fields, types, values, labels/metadata, and corresponding timestamps.
7. Check raw data frames/labels and transformations to see whether the field survives in the source or gets dropped inside the panel.
8. Check whether the raw frame contains a sample with value zero; empty results lack matching series/rows altogether.
9. Last non-null or cached older samples remain displayed; inspect timestamps and freshness.
10. Compare raw and transformed frames, disabling transforms step-by-step on staging to locate the first step dropping the field.
11. Network, transformations, plugins, and browser rendering add latency; dashboards wait for the slowest panel.
12. No. Loki may scan many chunks yet return a small set of log entries.
13. Variables, macros, time range, step, max data points, datasource, and plugin parameters resolve at runtime.
14. Interpolated selector/regex, cardinality, rows/points, time range, datasource, and viewer permissions.
15. Relative ranges shift with time; differing ranges yield different datasets.
16. Variables, metric/labels, time range, scrape health, instrumentation, retention, and remote-write lag.
17. Percentiles are not simply additive or averageable; compute quantiles from histogram buckets across the right population.
18. No. Count queries return numeric series without raw log bodies or per-entry metadata.
19. No. Sampling, export failures, propagation drops, retention, tenants, and search filters can omit traces.
20. Grafana/datasource may fail to recognize the time field or plot the time axis wrongly.
21. Check each refId and response; separate query success, timeout, partial results, and dependent expressions.
22. No. Datasource/tenant permissions can differ from folder/dashboard access.
23. Requests may expose internal URLs, tenants, identifiers, SQL literals, headers, or secrets.
24. Effective permissions differ; Viewer represents actual dashboard consumers.
25. Trace ID, field truncation, interpolation/encoding, datasource UID, tenant, time context, sampling, and permissions.
26. Rows/fields/transformations, payload size, browser CPU/RAM, table rendering, and plugins.
27. Dashboard UID/panel ID, Grafana/datasource versions, role, time range/timezone, variables, query/refId, stats, and redacted evidence.
28. JSON declares desired configuration; inspector verifies actual runtime requests, data frames, transformations, datasources, and errors.
29. Ingestion lag, caching, stale datasource responses, and sample timestamps can differ from refresh time.
30. When layer-specific evidence is gathered, query/data semantics reconciled, missing/error/stale separated, permissions checked, and behavior retested under reproducible conditions.

---

## 36. Panel Inspector Diagnostic Checklist

### A. Context

- [ ] Record dashboard title/UID and panel title/ID.
- [ ] Record Grafana and datasource plugin versions where relevant.
- [ ] Record viewer role/identity.
- [ ] Record service/environment/cluster variables.
- [ ] Record absolute time range and timezone for historical incidents.
- [ ] Record initial panel state before making any edits.

### B. Data

- [ ] Checked frame and series counts.
- [ ] Checked field names, types, and labels.
- [ ] Checked timestamps and sample freshness.
- [ ] Distinguished zero, null, and missing series.
- [ ] Compared raw and transformed results where supported.
- [ ] Checked row/point counts and missing fields.
- [ ] Confirmed post-transformation data preserves semantics.

### C. Query / Request

- [ ] Identified refId for every query.
- [ ] Verified datasource UID, type, and tenant.
- [ ] Checked variables and macros after interpolation.
- [ ] Verified `from`/`to`, timezone, and `step`/`interval`.
- [ ] Checked max data points and query type.
- [ ] Inspected responses and errors per query independently.
- [ ] Cross-checked in Explore under identical context when needed.

### D. Stats and Performance

- [ ] Recorded query timings if available.
- [ ] Recorded rows, frames, points, and response size if available.
- [ ] Separated backend query time from frontend/render time.
- [ ] Compared against baselines under identical conditions.
- [ ] Checked cardinality, payload size, and transformations.
- [ ] Checked backend metrics/logs if inspector lacked details.

### E. Data Sources

- [ ] Prometheus: metrics, labels, scrape health, histogram/rate semantics.
- [ ] Loki: tenant, selectors, limits, log lines vs. metric queries.
- [ ] Tempo: Trace ID, resource attributes, sampling/retention.
- [ ] SQL: column types, timestamp/timezone, row limits, query parameters.
- [ ] Mixed datasources: verified each query/refId independently.

### F. Safety and Evidence

- [ ] Kept tokens, cookies, and credentials out of tickets.
- [ ] Redacted PII, tenant identifiers, and raw payloads.
- [ ] Exported CSV/JSON only when needed and reviewed for sensitive data.
- [ ] Documented expected, observed, hypothesis, evidence, and next steps.
- [ ] Assigned owner and blast radius.
- [ ] Retested under the target Viewer identity.
- [ ] Edited only one layer at a time.
- [ ] Recorded post-fix results and kept a rollback path.

---

## 37. Summary and Official References

### 37.1. Mindset When Opening Inspector

When a panel behaves anomalously, follow this sequence:

**Context → Data → Query → Stats → JSON → source cross-check → classify → fix → retest.**

- **Data** reveals actual frames, fields, and values.
- **Query** reveals runtime requests and datasource/refId details.
- **Stats** highlights plugin-reported timings and data sizes.
- **JSON** exposes result schemas and metadata.
- **Explore/backend metrics** let you dig deeper into datasources and pipelines.
- **Viewer tests** confirm target recipients truly hold permissions and see data.

### 37.2. Principles to Remember

1. Panel display is only the final layer; inspect data frames and requests before tweaking visualizations.
2. Query text is not the runtime request; variables, macros, intervals, and time ranges resolve dynamically.
3. Zero, No data, stale, partial, and error are distinct states.
4. Valid raw data paired with broken transformed data points to the transformation pipeline.
5. Fast queries do not guarantee fast dashboards; payload size and browser rendering matter too.
6. Opening a dashboard does not guarantee Loki, Tempo, or other datasources are authorized.
7. Inspector outputs can carry sensitive data; redact before sharing.
8. Use absolute time ranges and complete context to reproduce incidents.
9. Base conclusions on evidence, never solely on panel colors or a single Stats number.
10. After fixing, retest across target roles, datasources, variables, and states.

### 37.3. Official References

Use these official pages to cross-check UI behavior and capabilities in your running version:

- [Grafana — Inspect a panel](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-inspector/)
- [Grafana — Query and transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/)
- [Grafana — Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/)
- [Grafana — Explore](https://grafana.com/docs/grafana/latest/explore/)
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
- [Grafana Loki — Query logs](https://grafana.com/docs/loki/latest/query/)
- [Grafana Loki — LogQL metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/)
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/)
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/)
- [Grafana — Dashboard variables](https://grafana.com/docs/grafana/latest/dashboards/variables/)
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/)
- [OpenTelemetry — Sampling](https://opentelemetry.io/docs/concepts/sampling/)

Tab names, menu positions, Stats fields, and raw/transformed data toggles vary across Grafana versions, datasource plugins, and panel types. Whenever the live UI differs from lesson examples, consult documentation for your deployed version and note those differences in runbooks.

### 37.4. Closing Note

Panel inspector is most valuable when used to **ask the right questions of your data**: what is the panel receiving, where did the request go, what did the backend return, what did transformations alter, and do viewers have permission?

Reliable diagnostics never begin by changing colors or rewriting queries blindly. They start by locking context, collecting raw evidence, separating states, testing layer by layer, and retesting post-fix.

Done properly, panel inspector empowers operations teams to explain exactly why a dashboard displays what it does and make decisions grounded in verifiable telemetry.
