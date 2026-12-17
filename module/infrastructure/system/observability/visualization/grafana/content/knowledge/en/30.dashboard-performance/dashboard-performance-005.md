# Analyzing the Cost of Client-Side Joins and Transformations

## Learning Objectives

After this lesson, learners can:

- Describe the data flow from Prometheus/Loki/Tempo queries through Grafana data frames and transformations to browser visualization.
- Distinguish **backend query execution**, **data transfer**, **data frame transformation**, and **UI rendering** costs.
- Explain why a panel displaying only a few rows may still query and download hundreds of thousands of samples/series before a transformation filters them out.
- Estimate the impact of row counts, fields, series, labels, bytes, query targets, repeated panels, and dashboard refresh.
- Distinguish `Join by field`, `Merge`, `Concatenate fields`, `Reduce`, `Group by`, `Filter fields`, `Labels to fields`, and other common transformations.
- Analyze **row explosion** risks when joining on non-unique keys or data with multiple records sharing a key.
- Choose the right processing layer: PromQL/LogQL/TraceQL, recording rules, backend aggregation, Grafana transformations, or visualization.
- Optimize query scope, time range, step, max data points, variable refresh, repeated panels, and series count before tuning the UI.
- Use Query Inspector, panel data inspection, query statistics, and browser measurement tools to pinpoint bottlenecks with evidence.
- Design before/after benchmarks with identical data, time range, variables, and run conditions; avoid conclusions based on a single load.
- Build multi-datasource dashboards that remain lightweight while preserving semantics, labels, units, and drilldown capability.

## 1. Why Can a Dashboard Be Slow Even with Only a Few Panels?

A Grafana dashboard has six panels, yet each panel runs three queries, one panel repeats across 20 instances, and a Query variable lists thousands of services. Post-query, Grafana also joins two large data frames, converts labels to fields, computes calculations, and renders thousands of points.

Viewers only see a few charts. Yet before those charts appear, the system may have:

- Sent multiple queries to Prometheus, Loki, or Tempo.
- Read thousands of time series and many samples per series.
- Transferred large volumes of data across the network.
- Constructed data frames with many rows/columns.
- Joined tables, sorted, filtered, and computed over data frames.
- Allocated objects, calculated scales, generated paths/markers, legends, and tooltips.
- Repeated the entire cycle on variable changes, time range changes, or auto-refresh.

**Visible panel count is an insufficient yardstick of cost.** You must inspect the entire data path.

## 2. Cost Model from Query to Pixel

~~~mermaid
flowchart TD
    A["Dashboard load / variable change / refresh"] --> B["Variable queries"]
    B --> C["Panel targets and datasource queries"]
    C --> D["Backend query execution"]
    D --> E["Response: series / samples / data frames"]
    E --> F["Network transfer and decoding"]
    F --> G["Grafana transformations"]
    G --> H["Field config / calculations"]
    H --> I["Visualization render"]
    I --> J["Legend / tooltip / interaction"]
    K["Time range, step, max data points"] --> C
    L["Cardinality and query scope"] --> D
    M["Rows × fields × joins"] --> G
    N["Panels × series × points"] --> I
~~~

This is a conceptual model. In standard Grafana, panel transformations usually apply to returned data before visualization rendering, commonly on the frontend. However, certain datasource expressions, backend processing, query caching, and plugin paths may execute elsewhere depending on version/configuration. When optimizing, verify the actual execution path instead of assuming every computation runs in the browser.

### 2.1. Four Cost Categories

| Category | Work Performed | Symptoms |
| --- | --- | --- |
| Query/backend | Read series, scan logs/traces, aggregate | High query duration, timeouts, backend CPU |
| Transfer/decode | Send response, parse payload, build data frames | Large response bytes, network/JSON decode |
| Transform | Join, group, reduce, filter, calculate | Browser CPU/memory spikes after query completes |
| Render/interaction | Draw points, axes, legends, tooltips | UI lag, sluggish scroll, high tab memory |

A dashboard can have multiple simultaneous bottlenecks. Lowering query duration will not speed up rendering if too many series still return; hiding the legend will not shrink transfer if payloads stay large.

## 3. Data Size Estimation Models

For a time series query, approximate point count:

\[
N_{\text{points}} \approx N_{\text{series}} \times N_{\text{samples per series}}
\]

If one query returns 800 series with 1,000 samples each:

\[
800 \times 1{,}000 = 800{,}000 \text{ points}
\]

With 12 similar targets, total points can reach millions before transformations.

For tables:

\[
N_{\text{cells}} = N_{\text{rows}} \times N_{\text{fields}}
\]

For example, 50,000 rows × 18 fields = 900,000 cells. Cells holding long strings, nested values, or large labels consume far more memory than simple integers.

### 3.1. Estimates Are Not Exact Memory Measurements

Point/cell counts help gauge scale, yet cannot be converted directly into exact MB of RAM. JSON payloads, JavaScript object overhead, string storage, typed arrays, data frames, and intermediate copies all carry distinct overhead. Use counts for relative comparisons and confirm with profiling tools.

### 3.2. One Refresh Can Create Multiple Temporary Copies

A transformation can allocate a new output frame while the input frame still lives in memory. Chained steps can push up peak memory, especially with wide tables and joins. Never assume only a single copy of the data sits in memory.

## 4. Distinguish Series, Samples, Rows, and Fields

These concepts are related yet not interchangeable:

| Concept | Meaning | Example |
| --- | --- | --- |
| Time series | A sequence of samples with labels | CPU of one instance |
| Sample/point | A single value at a timestamp | CPU = 0.72 at 10:05 |
| Row | One record in a data frame/table | One instance or one timestamp |
| Field/column | One attribute in a data frame | time, value, service, instance |
| Data frame | Tabular structure holding fields and values | Parsed output of a query |
| Series cardinality | Number of distinct series by label sets | 5,000 series |

A Prometheus response of 500 series × 600 samples does not equal a 500-row × 600-column Table; post-query data frame layout depends on query format and plugin.

### 4.1. Cardinality Differs from Sample Count

Cardinality primarily describes distinct label sets/time series. A query with few series over a long range can return many samples; a query over a short range across hundreds of thousands of series remains heavy because of cardinality and metadata.

### 4.2. Fields Can Bloat Even with Few Rows

A Join can turn two narrow frames into one wide frame with dozens of fields. Field names, labels, string values, and nulls all add to cost.

## 5. Where Do Transformations Run and What Do They Cost?

Grafana transformations reshape query results before panels draw them. In standard dashboard flows, transformations are part of the Grafana frontend pipeline; thus they can consume CPU and memory on the viewer's machine. Certain other processing/expressions may run server-side or inside datasources/plugins; distinguish specifically.

### 5.1. Transformations Do Not Automatically Make Backend Queries Lighter

Example:

~~~text
Prometheus returns 100,000 rows
        ↓
Filter data by values keeps 20 rows
        ↓
Table displays only 20 rows
~~~

If filtering happens after receiving the query response, the backend still executed and transferred 100,000 rows. That is reduction at the presentation/transformation stage, not reduction of data read at the source.

### 5.2. Push Work to the Right Layer

When expressible cleanly in PromQL/LogQL/TraceQL or backend queries, filtering/aggregating before transfer usually cuts both query output and browser work. However, do not push computations to the backend blindly: preserve semantics, permissions, and drilldown capability.

### 5.3. Server-Side Processing Can Help

Recording rules, materialized/rollup metrics, backend aggregations, or datasource queries can shrink downloaded data. They must be operated, updated, and verified as part of the observability system.

## 6. Analyzing Individual Transformations

| Transformation | Purpose | Cost / Correctness Risk |
| --- | --- | --- |
| Join by field | Merge frames by key | Row explosion, sort/hash, wide output |
| Merge | Combine compatible frames/series | Many fields/series, incompatible keys |
| Concatenate fields | Append fields side by side from frames | Wide table, alignment/nulls |
| Reduce | Collapse series to summary values | Can drop spikes/trends |
| Group by | Group by fields and aggregate | Many groups, wrong denominator grouping |
| Filter data by values | Filter rows by condition | Post-query filter does not cut backend work |
| Filter fields by name | Keep/drop columns | Lightens downstream transforms, not necessarily transfer |
| Organize fields | Rename/reorder/hide fields | Presentation only; not security |
| Labels to fields | Turn labels into columns | Increases field and row counts |
| Series to rows | Convert series into rows | Can create very tall tables |
| Add field from calculation | Compute new field | Adds columns and CPU work |
| Partition by values | Split frame/series by value | Partition count can surge |
| Prepare time series | Reformat data frames for charts | Requires proper alignment/time fields |

Exact names, options, and behavior vary across Grafana versions. Inspect the panel editor to verify the deployed transformation.

## 7. Join by Field: When Two Tables Meet

Suppose query A returns:

| instance | cpu_cores |
| --- | ---: |
| api-1 | 1.2 |
| api-2 | 0.8 |

Query B returns:

| instance | memory_gib |
| --- | ---: |
| api-1 | 2.4 |
| api-2 | 1.9 |

Join by field on `instance` yields:

| instance | cpu_cores | memory_gib |
| --- | ---: | ---: |
| api-1 | 1.2 | 2.4 |
| api-2 | 0.8 | 1.9 |

This is a clean one-to-one case.

### 7.1. Join Key Must Be Unique Within Expected Scope

If query A has multiple rows for the same instance (e.g., one row per timestamp), and query B also has multiple rows per instance, joining solely on `instance` can produce many combinations across duplicate keys. Results become not only larger, but semantically wrong.

### 7.2. Joining by Timestamp and Instance

When two time series carry time-ordered data, the join key normally needs both `instance` and `timestamp` (or explicit time alignment). If one query uses a 15s step and the other uses 30s, mismatched timestamps can generate many nulls or drop rows.

### 7.3. Inner Join vs. Outer Join

- **Inner join:** keeps only keys matching on both sides.
- **Outer join:** can keep keys appearing on only one side, filling opposite-side fields with null depending on join type.

Pick the join type to match the question. If a service lacks memory metrics, an inner join may drop the service altogether; an outer join preserves the row while requiring meaningful handling of nulls.

### 7.4. Never Use Joins to Mask Missing Data

A null in output can mean missing samples, scrape gaps, non-existent instances, or mismatched keys. Do not turn every null into 0 if zero is not an actual measured value.

## 8. Row Explosion: The Cost of Duplicate Join Keys

Suppose key `instance=api-1` has 40 rows in frame A and 60 rows in frame B. If a join pairs every matching row on that key, that key group alone can produce:

\[
40 \times 60 = 2{,}400 \text{ row combinations}
\]

Across 100 instances with similar multiplicity:

\[
100 \times 40 \times 60 = 240{,}000 \text{ combinations}
\]

This illustrates many-to-many pairing; exact output depends on join type, keys, and how the Grafana transformation handles frames. Not every `Join by field` always produces a full Cartesian product as in this example; however, **duplicate keys are an immediate signal to verify cardinality and semantics**.

### 8.1. General Formula to Spot Risk

For each key \(k\), let \(a_k\) be row count in frame A and \(b_k\) in frame B. Potential matched combinations in a many-to-many join are:

\[
N_{\text{joined}} \approx \sum_k a_k b_k
\]

When keys are unique on both sides, \(a_k\) and \(b_k\) never exceed 1, keeping output small. With heavy duplication, row counts climb steeply.

### 8.2. How to Detect Before Merging

- Check key uniqueness inside each frame.
- Count rows per key prior to joining.
- Compare input/output row counts in panel Inspect/Data.
- Identify clearly whether it is one-to-one, one-to-many, or many-to-many.
- Check whether timestamps and label sets share the same granularity.

### 8.3. How to Fix

1. Choose a more complete key: `service + instance + time` instead of `service` alone.
2. Aggregate each frame to the exact target grain prior to joining.
3. Drop unneeded dimensions in the query.
4. Use a single backend query/view returning an already-joined table if the data model fits.
5. If the goal is merely comparing two Stat values, Reduce each series to one intentional value before merging.

Never pre-aggregate before a join if doing so strips out instance/time investigation detail you need.

## 9. Time-Based Joins: Alignment Is Part of the Cost

Two queries can return data frames with:

- Different timestamps.
- Different steps.
- Different missing samples.
- Different time zones/precisions upon conversion.
- One range series vs. one instant value.

### 9.1. Example

| Timestamp | CPU |
| --- | ---: |
| 10:00:00 | 0.50 |
| 10:00:15 | 0.60 |
| 10:00:30 | 0.55 |

| Timestamp | Memory |
| --- | ---: |
| 10:00:00 | 2.1 |
| 10:00:30 | 2.3 |

Joining on timestamp yields null memory on the 10:00:15 row. That does not mean memory was 0; query B simply had no sample at that timestamp.

### 9.2. Do Not Force Timestamps to Match by Losing Information

Resampling/downsampling or aligning query steps may be needed. Yet if taking nearest last value, averaging, or interpolating, document the method because results may diverge from raw measurements.

### 9.3. Use Backend Queries When Alignment Is Data Logic

If complex time alignment is needed and reused, consider recording rules, backend query expressions, or a normalized source rather than having every browser join large frames.

## 10. Merge, Concatenate, and Join Are Not the Same

Transformation names can tempt newcomers into thinking all of them simply “combine tables,” yet their semantics differ.

| Transformation | Conceptual Description | Review Question |
| --- | --- | --- |
| Join by field | Join by key value | Are keys unique and at the same grain? |
| Merge | Combine frames/series per compatibility rules | Do fields/labels share the same identity? |
| Concatenate fields | Append fields/columns side by side from frames | Are rows validly aligned? |
| Append/concatenate rows (if plugin-provided) | Stack rows sequentially across sources | Do schemas share identical fields/units? |

Exact behavior depends on transformation/version. Reviewers must inspect the previewed data frame after combining, not just the option name.

### 10.1. Merge Does Not Fix Broken Label Schemas

If frame A uses `service` and frame B uses `app` with identical values, explicit mapping is required. If names match yet meanings differ (service name vs. job name), merging can combine mismatched entities.

### 10.2. Concatenate Fields Can Create Wide Frames

Concatenating 20 query results into a 100-column Table becomes heavy and unreadable. If only three numbers are needed, reduce/aggregate before concatenating instead of carrying all raw fields.

## 11. Reduce: Lighter Yet Can Lose the Story

`Reduce` collapses a series to one or a few summary values (e.g., Last, Mean, Min, Max) depending on configuration.

### 11.1. When Appropriate

- Stat panel showing latest value.
- Current CPU/Memory overview table.
- Comparing instances at a single point in time.

### 11.2. When Dangerous

- Mean hides spikes.
- Last can be null when the newest scrape is missing.
- Max across the entire range does not tell when the spike occurred.
- Reducing a p95 time series via Mean does not equal the p95 of the entire period.

### 11.3. Reducing Early Saves Browser Work

If the goal is a Stat panel, use an instant query or a query returning the exact aggregate instead of downloading thousands of points and reducing on the frontend. Still keep a Time series panel if on-call needs progression over time.

## 12. Group By: Group Cardinality Dictates Cost

Grouping by `service` might produce 20 groups; grouping by `service + instance + route + status_code` can produce thousands of groups.

Example:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

generally returns far fewer series than:

~~~promql
sum by (service, instance, route, status_code) (
  rate(http_requests_total[5m])
)
~~~

The second query keeps many dimensions. Use it only when the panel genuinely needs instance/route/status breakdown. Do not fetch extra labels hoping browser-side `Group by` transformations will cut backend cost.

### 12.1. Grouping Can Change Meaning

If a request is recorded multiple times across different routes/instances, summing by service can differ from user-request totals. Reviewers must understand measurement boundaries.

### 12.2. Post-Query Group By Differs from PromQL Aggregation

PromQL aggregation shrinks series before transfer. The `Group by` transformation processes data frames post-query. When two operations are equivalent and semantically sound, query-side aggregation typically saves both transfer and browser work.

## 13. Filter Rows/Fields: Late Filtering vs. Early Filtering

A dashboard might do:

~~~text
Query: 100,000 rows
Transformation: Filter data by values, keep status=500
Result: 300 rows
~~~

Viewers see only 300 rows, yet if filtering is a Grafana transformation post-query, the backend still had to read and return 100,000 rows.

### 13.1. Filter at the Backend First

For Prometheus, use label selectors:

~~~promql
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[5m])
)
~~~

For Loki, prioritize stream selectors and suitable filter pipelines:

~~~logql
{service_name="checkout", environment="production"} |= "ERROR"
~~~

For Tempo, narrow service/status/time range in TraceQL when semantics allow.

### 13.2. Field Filtering Does Not Erase Already-Paid Cost

`Filter fields`/`Organize fields` can narrow downstream data frames. Yet the query may already have shipped a huge payload. If a field is unneeded, drop it in the query or at the data source when supported; never query sensitive data only to hide it visually.

### 13.3. Transformation Ordering

Placing a lightweight filter early in a transformation pipeline can cut work for later transformations, though it still does not reduce upstream query/backend work. Place cheap filters before Join/Group/Partition when the filter condition is meaningful and does not alter required results.

## 14. Add Field from Calculation: Accuracy and Limits

Computing derived fields can be useful:

~~~text
error_rate = error_count / request_count * 100
~~~

Yet reviewers must ask:

- Do both fields share the exact same service/instance/time key?
- Can either field be null or zero?
- Could division produce NaN/Inf?
- Are units and denominators right?
- Is it calculated per row or across the entire frame?

### 14.1. When Computing in PromQL Is Better

If error rate is an SLI used across multiple places, computing it in PromQL/recording rules unifies semantics, shrinks frame size, and keeps dashboards from calculating it inconsistently.

### 14.2. When Transformations Fit

A calculation solely for one panel's layout, built on compact queried fields with clear key alignment, can fit well as a transformation.

## 15. Labels to Fields and Cardinality

`Labels to fields` turns labels into columns/fields or reshapes frames. If a query carries labels:

~~~text
service, instance, pod, namespace, route, status_code, region, version
~~~

every label can become a dimension or field. Combined with many series, frames become wide and hard to parse visually.

### 15.1. Keep Only Labels Needed by the Panel

If a Table compares only `service` and `instance`, do not convert 20 other labels into fields. Trim labels in the query or select matching fields.

### 15.2. Never Create High Cardinality in Prometheus Just to Populate Tables

Labels such as request ID, user ID, session ID, or raw URLs carry huge cardinality. Do not add them to metrics merely to get extra table columns. Cost will hit Prometheus ingestion/storage/querying as well as dashboards.

### 15.3. Separate Metrics from Log Details

Metrics fit aggregates/time series; logs/traces fit investigating individual events/requests. Do not force Prometheus to act as a million-row datastore replacing a Logs panel.

## 16. Partition by Values and Repeated Outputs

`Partition by values` splits one frame into multiple frames/series by field value. This helps when grouping, yet partition counts scale with cardinality.

For example, `service` has 120 values, `status_code` has 8 values, `region` has 10 values. If data covers many combinations, partition counts can grow huge.

### 16.1. When to Partition

- Small, meaningful number of groups.
- Every partition shares the same schema.
- Visualization expects one panel/series per group.

### 16.2. When Not to Partition

- Field is user/request ID.
- Value set shifts constantly.
- Partitions produce excessive series or unreadable panels.

### 16.3. Substitute Top-K

When identifying services with the most errors, backend queries or a top-k Table can serve better than partitioning every service.

~~~promql
topk(
  10,
  sum by (service) (
    rate(http_requests_total{status_code=~"5.."}[5m])
  )
)
~~~

Top-k bounds displayed results; it still needs proper environment/tenant selectors and metric semantic checks.

## 17. Time Range, Step, and Max Data Points

Queried sample counts depend on time range, step/min interval, and how Grafana computes panel resolution.

### 17.1. Wide Time Ranges

A 24-hour panel can return far more samples than a 15-minute panel if step does not scale proportionally. Across many series, point counts rise fast.

### 17.2. Max Data Points

Grafana commonly uses panel width and Max data points to compute query resolution for certain datasources. Raising Max data points improves detail yet increases point count, transfer, and render cost. Setting it too low can obscure short spikes.

### 17.3. Min Interval

Min interval sets the minimum resolution a query uses. Setting it too small relative to scrape interval creates extra points without extra information; setting it too large hides short fluctuations.

### 17.4. Rate Interval

`$__rate_interval` picks a window from scrape interval and query step per Grafana Prometheus datasource logic. Changing time range or panel width can change the query. Inspect results across key ranges.

### 17.5. Intentional Downsampling

For overview dashboards, coarser steps or recording rules may suffice. For incident drilldown, users can zoom into short windows to see spikes. Separate overview and detail if one setup cannot satisfy both.

## 18. Query Counts, Panels, and Repeated Panels

Estimating query executions:

\[
N_{\text{executions}} \approx
N_{\text{panels}} \times N_{\text{targets per panel}} \times N_{\text{repeat instances}}
\]

This is a rough estimation model; caching, panel dependencies, query sharing, and dashboard behavior alter actual numbers.

Example: 8 panels × 3 targets × 15 repeated instances = 360 target executions per update, before counting variable queries.

### 18.1. Repeated Panels

Repeating by `instance` feels handy with three replicas. When autoscaling hits 60 replicas, the same dashboard generates many panels and queries.

### 18.2. Repeated Rows

Repeating rows multiplies queries across the entire row. Count targets inside every panel, not just rows.

### 18.3. Variables Also Generate Queries

Dependent Query variables may refresh on dashboard load, parent variable change, or time range change (depending on settings). A dashboard with many variables and dependencies can fire metadata queries before panel queries even start.

### 18.4. Auto-Refresh

If a dashboard refreshes every 5 seconds with 100 query executions, continuous load becomes substantial. Set refresh per operational need, not habit. Heavy Logs/Traces queries often need slower refresh than metrics overviews.

## 19. Prometheus: Cut Cost Before Data Reaches the Browser

### 19.1. Narrow Selectors

~~~promql
sum by (service, instance) (
  rate(
    http_requests_total{
      environment="production",
      service=~"checkout|payment",
      status_code=~"5.."
    }[5m]
  )
)
~~~

Select required environment/service/status instead of querying the whole fleet and running `Filter data by values`.

### 19.2. Aggregate Early

If a panel only needs requests/s by service, do not keep `pod`, `route`, and `status` labels in results. Aggregate in PromQL to reduce series prior to transfer.

### 19.3. Recording Rules

A recording rule can compute frequently used aggregated metrics to avoid repeating a heavy query across many panels. Version-control rules, check evaluation intervals, and avoid creating unneeded metric cardinality.

### 19.4. Top-K

`topk(10, ...)` limits returned series for a ranked table. Ensure top-k applies after accurate calculation and carries clear tenant/environment scope.

### 19.5. Do Not Aggregate Away Drilldown Capability

An overview panel can use `sum by (service)`; a detail panel needs `service, instance`. Maintain two panel tiers or links so on-call can spot outliers.

## 20. Loki: Scan Less and Parse Later

Log queries can be costly to read and parse. Optimization usually begins with a sufficiently narrow selector.

### 20.1. Stream Selector First

~~~logql
{cluster="prod-a", namespace="commerce", service_name="checkout"}
  |= "ERROR"
~~~

The selector uses indexed labels to bound streams, then filters content. Avoid selecting all streams and running bulk JSON parsing when targeting only one service.

### 20.2. Parse Only When Needed

~~~logql
{service_name="checkout"} | json | level="error"
~~~

JSON parsing and pipeline stages incur cost. Parse only required fields; verify that log formats do not vary unexpectedly across services.

### 20.3. Limit Time Range and Output Volume

Pick a time range fitting the question; cap displayed line counts per datasource/Grafana capabilities. Limiting displayed results does not necessarily reduce backend scanning if the query still reads the full window.

### 20.4. Metric Queries from Logs

`count_over_time`, `rate`, and metric queries return aggregated series instead of raw log entries. Use them when panels need count trends; drill down to Logs when event content is needed.

## 21. Tempo: Narrow Trace Search

Trace search becomes heavy with broad time ranges and unselective conditions. Specify:

- Service/resource attributes.
- Status/error condition.
- Duration threshold where appropriate.
- Time range.
- Tenant/backend.
- Result/limit per plugin/backend capabilities.

TraceQL example:

~~~traceql
{ resource.service.name = "checkout" && status = error && duration > 500ms }
~~~

This query illustrates narrowing by service/error/duration. Attributes must exist and duration thresholds must fit the goal. Never fetch all traces only to filter a few spans via frontend transformations.

### 21.1. Trace Waterfall

A trace can hold many spans; parent spans include child span durations. Never sum parent and child durations to invent total work. Display only traces/selected spans matching the question, and avoid flattening all span attributes into wide Tables.

### 21.2. Sampling and Coverage

Few returned traces may reflect sampling or retention rather than zero service requests. Metric panels and trace searches must be interpreted according to their differing coverage.

## 22. Query Inspector and Panel Data Inspection

Before optimizing, measure a baseline.

### 22.1. Query Inspector

From the panel menu, open **Inspect → Query** or Query Inspector per version. Inspect:

- Actual query sent after variable interpolation.
- Data source and Ref IDs.
- Query request/response.
- Query duration if reported by the plugin.
- Row/series/frame counts or response metadata if available.
- Errors, warnings, and query options.

### 22.2. Inspect Data

Open **Inspect → Data** to inspect fields/rows post-query or after relevant steps depending on panel/version. Cross-check:

- Input/output row counts.
- Field names and types.
- Labels/keys.
- Nulls and duplicate keys.
- Data size if provided by the tool.

### 22.3. Do Not Infer Cost from a Single Duration Figure

Query duration may cover only backend/plugin processing, omitting network transfer, browser transformations, and rendering. Measure stages separately where needed.

### 22.4. Use Explore to Isolate Query from Dashboard

Run the query directly in Explore with the exact same datasource, selector, and time range. If already slow in Explore, the bottleneck likely sits in backend/query. If Explore is fast while the dashboard drags, inspect repeated targets, transformations, variables, and rendering.

## 23. Measuring Browser Cost

To quantify transformation/render cost:

1. Open the dashboard on the same browser/test machine.
2. Open Developer Tools Performance/Memory if permitted by organizational policy.
3. Measure time from dashboard load to interactive readiness.
4. Watch CPU activity after query responses finish arriving.
5. Track tab memory before/after variable changes or refreshes.
6. Compare the dashboard with and without transformations in a lab copy.
7. Test on a lower-spec machine resembling typical on-call hardware.

### 23.1. Signs of Browser-Bound Bottlenecks

- Backend query durations are low yet panels render slowly.
- UI freezes while Join/Group/Reduce runs.
- Tab memory climbs sharply on every variable change.
- Scrolling or hovering tooltips lags when many series/points exist.
- Removing a transformation in a lab copy noticeably smooths the UI.

### 23.2. Signs of Backend-Bound Bottlenecks

- Query Inspector/Explore already takes a long time.
- Loki queries scan wide ranges.
- Prometheus returns excessive series or queries time out.
- Tempo search time range/selectors are too wide.
- Concurrent dashboards load the backend heavily.

### 23.3. Signs of Transfer/Decode-Bound Bottlenecks

- Backend query finishes yet response is large.
- Network transfer or JSON/data frame parsing consumes significant time.
- Trimming fields/series in the query helps markedly even with similar query duration.

## 24. Ordered Workflow for Optimizing Transformations

1. Define the panel's question and desired data grain.
2. Inspect query output prior to transformations.
3. Drop unneeded series/labels/fields right inside the query if possible.
4. Check row counts and uniqueness of join keys.
5. Place lightweight filters before heavy transformations where sensible.
6. Aggregate/reduce in the query or backend if semantics allow.
7. Join bounded and normalized frames.
8. Create only calculated fields required for visualization.
9. Verify output rows/fields/nulls after each transformation step.
10. Keep a separate Time series panel if Reduce/Stat can hide spikes.
11. Re-measure browser CPU/memory and time to interactive.

### 24.1. Do Not Apply Ordering Mechanically

Filtering before a Join usually shrinks processed data, yet if the filter relies on a field produced only by the Join, preserve the required order. Optimization must not alter required result sets.

### 24.2. Reduce Transformation Count

Chained transformations allocate multiple intermediate frames. If a PromQL query or recording rule can return properly shaped data with smaller payloads, consider replacing transformation chains with clear queries.

## 25. Practical Example: Joining CPU and Memory by Instance

**Goal:** Table showing CPU cores and memory GiB for each instance.

### 25.1. Easy Way to Cause Bugs

Query A returns 5-minute samples by `instance` and `time` (600 rows per instance). Query B also returns 600 rows per instance. Joining solely by `instance` matches many duplicate-key rows.

Across 10 instances:

\[
10 \times 600 \times 600 = 3{,}600{,}000
\]

This is the potential combinations count in the many-to-many case. Output explodes and each CPU sample pairs with memory samples from different timestamps, losing meaning.

### 25.2. Fix According to the Question

If the Table only needs latest status:

- Use an instant query or `Reduce` Last for each metric.
- Keep `instance` as a unique key.
- Join both frames once each instance has one row.

If trends are needed:

- Plot two separate Time series panels with matching time ranges.
- Or align timestamps/steps and join on `instance + timestamp` if a wide Table is genuinely needed.

### 25.3. Never Replace Missing Memory with Zero

If an instance lacks a memory sample, show No data/null or handle missing status intentionally. Zero GiB can be misread as zero memory consumption when in fact the metric was never collected.

## 26. Practical Example: Error Rate from Logs and Metrics

A panel wants to compare HTTP 5xx rate (Prometheus) and `ERROR` log entries (Loki).

Prometheus:

~~~promql
sum by (service) (
  rate(http_requests_total{status_code=~"5.."}[5m])
)
~~~

Loki:

~~~logql
sum by (service_name) (
  count_over_time({service_name=~".+"} |= "ERROR" [5m])
)
~~~

### 26.1. Do Not Join Only by Service and Call Them Identical Error Counts

One request can emit multiple `ERROR` logs; `ERROR` logs exist that are not HTTP 5xx; log ingestion can lag or duplicate. Both metrics also have different units (requests/s vs. log entries/5m).

### 26.2. When Does Joining Make Sense?

If the goal is a side-by-side correlation Table per service, aggregate both down to one row/service over compatible windows, label columns clearly, and keep both units separate. This is a **side-by-side** table, not an addition across two sources.

### 26.3. If Trends Are Needed

Keep two Time series panels or two series with separate labels/units. Never stack or normalize them into a fake single sum.

## 27. Variables and Repeated Panels Also Carry Cost

A Query variable may run queries to list services/instances; dependent variables may re-run when parent variables change. Having 8 variables does not mean 8 queries per open; refresh behavior and dependencies decide.

### 27.1. Bound Option Lists

- Filter `environment`/`cluster`/`namespace` inside variable queries.
- Avoid querying fleet-wide label values when only one team is needed.
- Do not turn high-cardinality labels into dropdowns.
- Pick appropriate refresh policies.

### 27.2. All and Regex

`.*` can match every service within datasource scope. If an `All` query returns tens of thousands of series, the browser still receives and renders them. Never expect a transformation or hidden panel to make `All` lightweight.

### 27.3. Repeat

If a panel repeats across 30 instances, each panel can fire multiple targets. Consider a single `group by instance` query in one Time series panel or a top-k Table depending on the question.

## 28. Caching, Refresh, and Concurrency

### 28.1. Query Caching

Grafana, datasource, or backend caching can speed up repeated queries if supported by configuration. Yet caching does not shrink huge payloads in the browser or fix CPU-heavy transformations.

### 28.2. Auto-Refresh

Pick refresh intervals matching data change rate and on-call needs. A 24-hour historical dashboard rarely needs 5-second refresh.

### 28.3. Concurrent Panels

Many panels can query in parallel. This lowers wall-clock time when the backend has headroom, yet raises concurrency/load. One dashboard loading concurrently with many others can spike the backend.

### 28.4. Split Dashboards by Purpose

Light overviews with moderate refresh; details/logs/traces opened only during investigation. Avoid running heavy raw logs queries on every overview dashboard load unless needed.

## 29. Symptom-Driven Optimization Strategy

| Symptom | Where to Check First | Action |
| --- | --- | --- |
| High query duration | Explore, Query Inspector, backend stats | Selectors, range, aggregation, recording rules |
| Fast query, slow dashboard | Transformations, frames, browser performance | Cut rows/fields, drop unneeded joins, cut series |
| Large payload | Response size, series/points/rows | Query-side filtering, max points, shorter range |
| Join output explodes | Duplicate keys, input/output rows | Key at right grain, pre-aggregate |
| Wide, laggy Table | Field count, strings, transformations | Fetch only needed columns, move to drilldown |
| Too many repeated panels | Repeat variable and target count | Top-k/table or single-instance selection |
| Slow variable dropdown | Variable query/refresh | Narrow scope, refresh less often |
| Loki query takes long | Stream selector/time range/parser | Narrow streams, filter before parsing |
| Tempo search slow | Service/time/status/duration | Narrow trace search |
| UI lags on hover | Series/points/markers/tooltips | Reduce points/series, disable unneeded markers |
| Memory climbs every refresh | Intermediate frames/large results | Cut data, simplify transforms, reload test |
| Missing spikes | Step/Max data points/Reduce | Raise resolution properly, keep Time series |

## 30. Benchmarking Before and After Optimization

Do not use the feeling “it feels faster” as sole evidence.

### 30.1. Hold Conditions Constant

Record:

- Grafana version and plugin versions.
- Browser and test machine.
- Dashboard UID/revision.
- Data source and backend.
- Absolute time range.
- Variables and All/single selections.
- Auto-refresh and max data points.
- Similar dataset/load.

### 30.2. Metrics to Measure

| Metric | Meaning |
| --- | --- |
| Time to interactive | Time until dashboard becomes responsive |
| Query duration | Execution time per target from metadata |
| Response bytes | Transferred payload size if measurable |
| Series/points | Time series scale |
| Rows/fields | Data frame scale before/after transformation |
| Transform time | Transformation duration if measurable separately |
| Browser CPU | CPU level during load/transform/render |
| Browser memory | Peak/retained tab memory |
| Error/timeout rate | Stability under load |

### 30.3. Repeat Trials

Run multiple iterations under similar conditions, separating cold load and warm/cache load if needed. Report median and observed range rather than picking the single fastest run. Never claim backend improvement if you only timed total browser duration.

### 30.4. Illustrative Benchmark Table Example

| Metric | Before | After | Change |
| --- | ---: | ---: | ---: |
| Query targets | 36 | 18 | -50% |
| Returned points | 1,200,000 | 240,000 | -80% |
| Join output rows | 180,000 | 3,000 | -98.3% |
| Time to interactive | 8.0 s | 3.1 s | -61.3% |
| Browser peak memory | 620 MB | 260 MB | -58.1% |

These are **hypothetical numbers illustrating reporting format**, not a benchmark of a real Grafana instance.

## 31. End-to-End Dashboard Optimization Workflow

1. Identify the slow panel and reproducible conditions.
2. Record time range, variables, data source, and Grafana/browser versions.
3. Open Query Inspector; pinpoint which target is slow or returns oversized data.
4. Use Explore to separate backend queries from the dashboard pipeline.
5. Check series cardinality, points, rows, fields, and response size.
6. Inspect transformation order and row/field counts after each step.
7. Verify join key uniqueness, timestamps, and multiplicity.
8. Push necessary filters/aggregations to queries/backends if semantics allow.
9. Trim labels/fields, time range, or resolution to match goals.
10. Eliminate unnecessary variables/repeats/refreshes.
11. Measure browser CPU/memory and time to interactive.
12. Compare before/after values to ensure meaning did not change.
13. Re-benchmark under matching conditions.
14. Document what was optimized and what remains unmeasured.

## 32. Guided Hands-On Exercise

**Prerequisites:** Lab Grafana with a Prometheus datasource and dashboard edit permissions. Sample data can be used to create two queries returning frames by instance/time. Loki/Tempo are optional extensions. Never modify production dashboards or generate heavy load on shared backends.

### Part A — Establish Baseline

1. Open a dashboard with at least two panels and multiple targets, or use a lab dashboard.
2. Record Grafana/browser versions, data source, and time range.
3. Use Query Inspector to inspect queries, durations, and response metadata.
4. Use Inspect Data to record rows, fields, and series/points where available.
5. Measure dashboard load time and browser memory/CPU if tooling is available.

### Part B — Observe Joins

6. Build frames A and B with unique `instance` keys; join by `instance`.
7. Check input/output row counts.
8. Create a test dataset with duplicate instance keys and multiple timestamps.
9. Join solely by `instance`; observe row counts/nulls.
10. Try adding `timestamp` to the key or Reducing to one row/instance.
11. Compare semantics and cost between both options.

### Part C — Compare Query-Side vs. Frontend Filtering

12. Create a query returning many rows and use a transformation to filter down to few rows.
13. Record response/query output before and after transformation.
14. Edit the query to filter directly in Prometheus/Loki.
15. Compare response size, query duration, transform time, and browser responsiveness.
16. Confirm displayed results are operationally equivalent.

### Part D — Test Variables and Repeat

17. Create a `service` variable with two services.
18. Enable Multi-value/All in the lab.
19. Repeat a panel by `instance` across a small count.
20. Increase simulated instances in a controlled manner and record query/panel counts.
21. Adjust query scope, refresh interval, or replace repeat with a single grouped chart.

### Part E — Benchmark Report

22. Run at least several before/after iterations under identical conditions.
23. Compute median time to interactive if enough runs exist.
24. Record response/rows/fields and browser CPU/memory where available.
25. Cross-check before/after numbers to verify calculations did not change.
26. Write recommendations and note measurement limitations.

### Acceptance Table

| Criterion | Evidence | Result |
| --- | --- | --- |
| Baseline | Query, time range, variables, and version | PASS / FAIL / NOT TESTED |
| Query cost | Inspector/Explore duration and response | PASS / FAIL / NOT TESTED |
| Frame size | Rows, fields, series/points | PASS / FAIL / NOT TESTED |
| Join uniqueness | Key cardinality and input/output rows | PASS / FAIL / NOT TESTED |
| Row explosion | Duplicate-key case identified | PASS / FAIL / NOT TESTED |
| Query-side filter | Output reduced before transfer | PASS / FAIL / NOT TESTED |
| Transformation | Post-transform output and cost | PASS / FAIL / NOT TESTED |
| Variables/repeat | Query/panel count under All | PASS / FAIL / NOT TESTED |
| Browser | CPU/memory/interaction if measurable | PASS / FAIL / NOT TESTED |
| Semantics | Units, labels, nulls, aggregation unchanged | PASS / FAIL / NOT TESTED |
| Benchmark | Matching-condition comparison, multiple runs | PASS / FAIL / NOT TESTED |

## 33. Self-Assessment Questions

### Question 1

A Table shows 20 rows after a Filter transformation, yet the initial query returned 100,000 rows. Did the backend necessarily process only 20 rows?

**Hint:** No. If filtering occurs post-query, backend/transfer may have processed all 100,000 rows.

### Question 2

Frame A has 40 rows and frame B has 60 rows sharing one instance key. Why can `Join by field` generate many rows?

**Hint:** Non-unique key; a many-to-many join can pair multiple row combinations. Define grain and key clearly.

### Question 3

Why can joining CPU and memory time series solely on `instance` be wrong?

**Hint:** Multiple timestamps exist per instance; align timestamps/steps or reduce beforehand.

### Question 4

Why can `Reduce` Last mask a spike?

**Hint:** Keeps only the last value, losing prior progression.

### Question 5

Why does a `Group by` transformation not cut the number of series returned by the backend?

**Hint:** If the transformation runs post-query, data has already been queried and transferred before grouping.

### Question 6

How can All services and repeated panels multiply query count?

**Hint:** Panel targets repeat per value, plus variable queries and refresh behavior.

### Question 7

Query Inspector shows fast backend queries, yet the dashboard still lags. What should you inspect?

**Hint:** Response size, transformations, data frame shape, browser CPU/memory, and rendering.

### Question 8

Why should Loki filter stream selectors before parsing JSON?

**Hint:** Narrowing streams first cuts data needing scan/parse; parsing a wide set is costly.

### Question 9

Does query caching eliminate browser-side Join cost?

**Hint:** No. Caching can reduce backend work, yet data may still be transferred and transformed.

### Question 10

Is a before/after benchmark using different time ranges trustworthy?

**Hint:** No. Hold conditions/dataset equivalent and run multiple trials.

## 34. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Looking only at panel count | Misses targets/series/points | Count all query executions |
| Filtering via transformation after downloading everything | Transfer/backend stay heavy | Filter in query/backend |
| Joining on non-unique keys | Row explosion and wrong data | Check grain/key cardinality |
| Joining time series only by instance | Mismatched timestamps | Use instance + time or reduce |
| Inner join when metrics are missing | Drops entire service/instance | Choose outer/No data semantics explicitly |
| Arbitrarily filling nulls with zero | Reads missing as measured zero | Keep null or missing state |
| Merging frames with differing semantics | Wrongly merges data | Normalize labels/schema |
| Concatenating into huge wide tables | Browser memory and Table lag | Keep only needed fields |
| Replacing Time series with Reduce Mean | Hides spikes | Keep trend panel |
| Post-query Group by to cut backend load | Does not cut backend/transfer | Aggregate in PromQL/backend |
| Labels to fields across many dimensions | Wide frame/high cardinality | Keep needed labels |
| Repeating panels across hundreds of instances | Many targets and render cost | Top-k/table or grouped chart |
| Excessively short auto-refresh | Continuous load | Pick refresh per purpose |
| Loki parsing before stream selection | Costly scan/parse | Narrow selector first |
| Broad Tempo time range searches | Many traces/spans | Filter service/status/duration |
| Unconditionally raising Max data points | Many samples/CPU | Match panel width and need |
| Setting step far below scrape interval | Extra points without new info | Configure sensible min interval |
| Treating cache as sole fix | Browser remains heavy | Shrink payloads/transforms |
| Comparing single-run benchmarks | Noisy results | Repeat runs and use median |
| Optimizations altering SLIs | Fast yet wrong dashboard | Compare before-after values/semantics |

## 35. Pre-Handoff Dashboard Checklist

- [ ] Identified query/backend, transfer, transformation, and render bottlenecks.
- [ ] Baseline recorded with identical data source, time range, and variables.
- [ ] Counted targets, series, points, rows, and fields.
- [ ] Query selectors and aggregations narrow data at the backend.
- [ ] Not fetching bulk rows only to filter in the browser when early filtering works.
- [ ] Join keys have proven uniqueness/grain.
- [ ] Time-based joins have explicit alignment/step.
- [ ] Checked for many-to-many row explosion.
- [ ] Inner/outer join aligns with missing data semantics.
- [ ] Merge/Concatenate do not combine fields with different units/meanings.
- [ ] Reduce does not hide signals needed for investigation.
- [ ] Group by and Labels to fields do not explode cardinality unintentionally.
- [ ] Query-side aggregation considered before frontend aggregation.
- [ ] Prometheus rate/window/histogram semantics preserved.
- [ ] Loki selectors/time ranges bounded before parsing.
- [ ] Tempo searches bounded by service/status/time/duration as needed.
- [ ] Variables/All/repeated panels do not trigger query explosion.
- [ ] Refresh interval matches operational needs.
- [ ] Max data points/min interval chosen intentionally.
- [ ] Browser CPU/memory and time to interactive inspected for heavy dashboards.
- [ ] Query Inspector/Inspect Data used as evidence.
- [ ] Before/after benchmarks keep equivalent conditions and repeat trials.
- [ ] Before/after numbers preserve semantics and units.
- [ ] Measurement limits or `NOT TESTED` parts documented clearly.

## 36. References

- [Grafana: Transform data](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/) — transformation concepts and usage.
- [Grafana: Join by field](https://grafana.com/docs/grafana/latest/panels-visualizations/query-transform-data/transform-data/#join-by-field) — joining data frames by field.
- [Grafana: Inspect a panel](https://grafana.com/docs/grafana/latest/panels-visualizations/inspect-panel/) — Query Inspector, data, and panel statistics.
- [Grafana: Query options](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/modify-dashboard-settings/) — dashboard/time behavior settings; also check query options inside the panel editor per datasource.
- [Grafana: Prometheus template variables](https://grafana.com/docs/grafana/latest/datasources/prometheus/template-variables/) — variables and rate interval.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — selectors, time series, and range queries.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — rate, increase, aggregation functions, and `histogram_quantile`.
- [Grafana Loki: Log queries](https://grafana.com/docs/loki/latest/query/) — LogQL selectors and pipeline stages.
- [Grafana Tempo: TraceQL](https://grafana.com/docs/tempo/latest/traceql/) — querying traces/spans by attributes.

Specific transformation names, query options, and execution locations may vary by Grafana version, datasource plugin, and expression type. Numbers in this lesson are illustrative calculation examples, not production environment benchmarks. Always verify Query Inspector, data frames, and browser performance on your actual version.

## 37. Key Takeaways

**Dashboard cost does not stop at query duration.** Data still has to be transferred, decoded, transformed into data frames, and rendered in the browser. A Filter transformation may leave a Table with just a few rows without shrinking what the backend returned; a Join with duplicate keys can multiply rows by the product of matching records per key.

To optimize properly, start from data grain and the panel's question. Cut series/fields in PromQL, LogQL, TraceQL, or the backend when possible; pick unique, time-aligned join keys; aggregate before joining if no needed info is lost; constrain variables, repeated panels, time ranges, and refreshes. Use Query Inspector to measure queries/responses, Inspect Data to inspect frames, and browser tools to measure CPU/memory/render.

**Optimization must never change data meaning.** No data is not zero, null is not zero, p95 is not the average of p95s, log entries are not failed requests, and Reduce Last does not replace a trend. Only conclude a dashboard is lighter when matching-condition benchmarks show improvement while units, labels, aggregations, and investigative capabilities remain intact.
