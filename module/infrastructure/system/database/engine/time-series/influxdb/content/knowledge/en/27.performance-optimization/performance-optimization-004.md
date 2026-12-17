# Limiting Time Ranges, Selecting Columns, and Reducing Scanned Data

## Objectives and Scope

A fast time-series query usually starts with three decisions: **reading the right time range, fetching the right columns, and filtering the right set of series**. If a dashboard only needs the temperature of production line A over the last hour, the query should not read every measurement, every field, and every series across months of data only to discard most of it at the final step.

This lesson focuses on narrowing the data InfluxDB must process using time predicates, projection, and filters. Examples distinguish by generation:

- **InfluxDB 1.x:** InfluxQL, measurements, retention policies, and time conditions in `WHERE`.
- **InfluxDB 2.x:** Flux is the primary query language; `range()` establishes time bounds and pushdown-eligible operations must be placed early. InfluxQL can still be used via compatibility APIs where deployed appropriately.
- **InfluxDB 3.x:** SQL and InfluxQL; Flux is not supported. The columnar engine benefits when only necessary columns are selected. InfluxDB 3 Core also imposes a query time-range limit of roughly 72 hours per query.

After completing this lesson, you will be able to:

- Explain why time range, series count, column count, and resolution affect scanned data volume.
- Write time predicates with explicit start/stop bounds in InfluxQL, Flux, and SQL.
- Select only needed fields/tags instead of wildcards.
- Place filters early to leverage indexes or pushdown appropriate for the version.
- Distinguish between rows returned and the volume of data the engine must read.
- Use aggregation/downsampling and profilers/query plans to verify effectiveness.
- Design dashboard and alert queries with bounded, predictable data scans.

## 1. Cost Model of a Time-Series Query

### 1.1. Four Factors Determining Workload

A query's work can be framed around four factors:

1. **Time span:** the duration covered by the query. Longer spans generally contain more points.
2. **Selected series/partitions:** the number of devices, hosts, sensors, or tag combinations matching the criteria.
3. **Columns/fields read:** the number of fields and tags fetched or used in computations.
4. **Resolution:** input data resolution and output resolution. One point per second over 30 days differs vastly from one point per minute over 30 days.

For example, a sensor sending one point per second:

| Time range | Approximate points per series |
|---|---:|
| 15 minutes | 900 |
| 1 hour | 3,600 |
| 24 hours | 86,400 |
| 30 days | 2,592,000 |
| 180 days | 15,552,000 |

If querying 500 sensors over 180 days at 1-second frequency, the input dataset can reach billions of points before calculation. A dashboard typically displays only a few hundred or thousand points, but that does not mean the engine only reads that many points.

### 1.2. Distinguishing Data Scanned, Rows Processed, and Rows Returned

These three quantities are not identical:

| Quantity | Meaning |
|---|---|
| Data scanned/read | Data or files/columns the engine must read to execute the query |
| Rows processed | Rows passing through filtering, grouping, aggregation, join, or sort stages |
| Rows returned | Final rows sent back to the client |

`LIMIT 100` may restrict the response to 100 rows, but it does not always cause the engine to read only 100 points. To find the newest 100 rows across a very broad set, the engine may still have to identify candidates, apply filters, or sort before returning results.

Similarly, `GROUP BY time(5m)` makes the output compact, but computing averages from raw data over a full year still requires reading input data across that period. When long historical queries must stay cheap, create downsampled/rollup data and query the pre-aggregated data directly.

### 1.3. Priority Order When Writing Queries

A useful mental order:

1. Specify `start` and `stop`.
2. Select the measurement/table.
3. Select the fields/tags to return.
4. Filter on selective tags/dimensions.
5. Compute or aggregate at the required resolution.
6. Sort, join, pivot, or transform only when genuinely necessary.

Not every engine executes steps strictly in syntactic order; the query optimizer may reorder them. Nevertheless, writing queries in this order makes intent clear and takes advantage of language/engine optimizations.

## 2. Bounding Time Ranges Properly

### 2.1. Use Both Start and Stop

The time predicate usually has the largest impact on dataset scope. Define both ends of the interval:

```text
[start_time, stop_time)
```

A half-open interval includes `start` and excludes `stop`. This prevents consecutive windows from double-counting points right on the boundary:

```text
Window A: [10:00, 10:05)
Window B: [10:05, 10:10)
```

A point timestamped exactly at 10:05 belongs only to Window B.

In real queries, prefer `time >= start AND time < stop`. Use UTC timestamps with a `Z` suffix for absolute times to avoid timezone mismatches across dashboards, clients, and servers.

### 2.2. InfluxDB 1.x — InfluxQL

InfluxQL supports timestamp filtering in `WHERE`. Many `SELECT` statements lacking a time predicate can span nearly the entire valid timestamp range. Never rely on default time ranges; always specify the interval to read.

Example fetching temperature for one sensor over 30 minutes:

```sql
SELECT "temperature"
FROM "machine"
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T08:30:00Z'
  AND "site" = 'line-a'
  AND "sensor_id" = 'sensor-17'
```

For relative intervals, use `now()`:

```sql
SELECT "temperature"
FROM "machine"
WHERE time >= now() - 30m
  AND time < now()
  AND "site" = 'line-a'
```

In InfluxQL, spaces are required around subtraction/addition operators and duration literals. Use single quotes for tag/string values in `WHERE`.

Key notes:

- `GROUP BY time()` requires explicit time bounds; otherwise, results may default to ending at `now()`.
- InfluxQL does not support `OR` to express disjoint time ranges in `WHERE`. If disjoint ranges are needed, run separate queries or design an appropriate alternative condition.
- With subqueries, placing time bounds on the outer query is often more efficient than placing them solely inside the subquery.

### 2.3. InfluxDB 2.x — Flux

In Flux, `range()` sets time boundaries. Every Flux query needs a bounded range:

```flux
from(bucket: "telemetry")
    |> range(start: -30m, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a" and
        r.sensor_id == "sensor-17"
    )
```

`range()` filters on `_time` while adding `_start` and `_stop` columns to Flux tables. `stop` is exclusive; use `stop: now()` to query up to the current instant.

Do not wait until the end of the pipeline to call `range()`. Earlier non-pushdown steps can pull large volumes of data into memory before narrowing time.

### 2.4. InfluxDB 3.x — SQL

In InfluxDB 3, SQL uses the `time` column in `WHERE`:

```sql
SELECT time, temperature, site, sensor_id
FROM machine
WHERE
  time >= now() - INTERVAL '30 minutes'
  AND time < now()
  AND site = 'line-a'
  AND sensor_id = 'sensor-17'
```

`now()` returns the current UTC timestamp. Absolute timestamps can also be used:

```sql
SELECT time, temperature
FROM machine
WHERE time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T08:30:00Z'
```

InfluxDB 3 also supports InfluxQL. Equivalent example:

```sql
SELECT "temperature"
FROM "machine"
WHERE time >= now() - 30m
  AND time < now()
  AND "site" = 'line-a'
```

Flux—the language of InfluxDB 2—is not supported in InfluxDB 3. When migrating workloads from v2 to v3, translate query logic to SQL or InfluxQL rather than merely swapping endpoints.

### 2.5. Note on the 72-Hour Limit in InfluxDB 3 Core

InfluxDB 3 Core enforces a query time-range limit of roughly 72 hours per query, for both recent and historical data. This is a Core safeguard to keep query performance predictable, not a universal rule across all InfluxDB 3 products.

If a dashboard needs to view 30 days on Core:

- Query raw data in windows within the limit.
- Or store downsampled data by minute/hour to reduce points read.
- If the workload requires longer raw query ranges, verify the product edition and deployment limits before designing.

Do not mechanically split one long query into dozens of parallel queries. Many small queries increase request counts, CPU load, and result-merging overhead. Choose window sizes matching server capacity and API/client limits.

## 3. Selecting Only Necessary Columns

### 3.1. InfluxQL: Avoid `SELECT *`

In InfluxQL:

- `SELECT *` returns every field and tag.
- `SELECT "temperature"` returns only that field.
- To return a tag, you must specify the tag alongside at least one field.
- Selecting only tags without any field returns an empty result.

Example:

```sql
-- Broad: returns all fields and tags of the measurement
SELECT *
FROM "machine"
WHERE time >= now() - 15m

-- Narrow: returns only the field to plot and tag for grouping
SELECT "temperature", "site"
FROM "machine"
WHERE time >= now() - 15m
  AND "site" = 'line-a'
```

If a field key and tag key share the same name, use `::field` and `::tag` syntax to disambiguate:

```sql
SELECT "status"::field, "status"::tag, "temperature"::field
FROM "machine"
WHERE time >= now() - 15m
```

### 3.2. Flux: Narrow Tables After Pushdown Steps

Flux commonly outputs system columns such as `_time`, `_measurement`, `_field`, and `_value` along with tag columns. If downstream steps only need a few columns, use `keep()` to trim the tables:

```flux
from(bucket: "telemetry")
    |> range(start: -30m, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a"
    )
    |> keep(columns: ["_time", "_value", "site", "sensor_id"])
```

Place `range()` and pushdown-eligible filters before table transformation steps. `keep()` reduces columns processed by subsequent steps and the client; do not assume `keep()` alone replaces time predicates or is always pushed down to storage.

### 3.3. SQL in InfluxDB 3: Projection Has Direct Impact

InfluxDB 3 uses a columnar storage/query engine. The engine only processes columns requested by the query, so explicit projection can significantly cut data read and processed, especially on wide tables:

```sql
-- Broad
SELECT *
FROM machine
WHERE time >= now() - INTERVAL '1 hour'

-- Narrow
SELECT time, temperature, site
FROM machine
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'line-a'
```

If a table has hundreds or thousands of columns, `SELECT *` can dramatically increase work compared to selecting a few columns. On small tables, the difference may be modest; measure on your actual schema and workload.

### 3.4. Selecting Columns for Display Needs

A line chart panel typically needs a timestamp, one numeric field, and a tag to distinguish series when multiple lines appear. Do not fetch JSON payloads, messages, long status strings, or metadata unused by the panel. If a tooltip needs extra context, include only the columns the tooltip actually displays.

A threshold alert usually needs only timestamp, evaluated field, and identifying tags. There is no need to return every field of the measurement.

## 4. Filtering Early and Reducing Selected Series

### 4.1. Prefer Exact Tag Equality Conditions

Tags typically identify dimensions such as `site`, `host`, `sensor_id`, `region`, or `device_type`. When a dashboard displays a single production line, filter by that tag directly in the query:

```sql
SELECT "temperature"
FROM "machine"
WHERE time >= now() - 1h
  AND "site" = 'line-a'
  AND "device_type" = 'pump'
```

In Flux:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r.site == "line-a" and
        r.device_type == "pump" and
        r._field == "temperature"
    )
```

In SQL:

```sql
SELECT time, temperature, site, device_type
FROM machine
WHERE time >= now() - INTERVAL '1 hour'
  AND site = 'line-a'
  AND device_type = 'pump'
```

Tag equality conditions typically select far fewer series than querying the entire measurement. In InfluxDB 1.x/2.x TSM, tag values are indexed, whereas field values are not indexed in the same way. Thus, if a dimension is frequently used to narrow series, consider modeling it as an appropriate tag instead of a field—while weighing cardinality and schema design.

In InfluxDB 3, default indexes include time and tag columns. Enterprise can configure custom file indexes for certain frequently queried string columns. This does not mean every field should become a tag; choose column types based on data semantics and query workload.

### 4.2. Use Static Filter Values in Flux

Flux can push certain `filter()` operations down to the data source. However, filters only push down when comparison values are static in a way the optimizer supports. Inline computed expressions inside `filter()` can prevent pushdown.

Poor example:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r.region == v.provider + v.region)
```

Compute the value beforehand, then reference the variable inside `filter()`:

```flux
region = v.provider + v.region

from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r.region == region)
```

Place `filter()` and pushdown-eligible function combinations at the beginning of the pipeline. Once a non-pushdown function runs, Flux may pull retrieved data into memory for remaining operations.

### 4.3. Limit Regex When Equality Suffices

In InfluxQL, regex is useful when matching multiple tag values, but regex evaluation is generally more computationally expensive than exact string comparison.

Example:

```sql
-- When exact tag value is known, use equality
SELECT "temperature"
FROM "machine"
WHERE time >= now() - 1h
  AND "site" = 'line-a'

-- Use regex only when genuinely matching multiple values
SELECT "temperature"
FROM "machine"
WHERE time >= now() - 1h
  AND "site" =~ /^(line-a|line-b)$/
```

Do not use regex as a substitute for a fixed tag value list if specific queries or cleaner filters can express it.

### 4.4. Do Not Turn Filters into Timestamp Calculations

Compare the time column directly against two bounds:

```sql
-- Preferred: direct time predicate
SELECT temperature
FROM machine
WHERE time >= now() - INTERVAL '1 hour'
  AND time < now()
```

Avoid query patterns that transform every timestamp before comparison, such as applying date/formatting functions to `time` in `WHERE`. Compute start/stop bounds beforehand and compare directly against `time`.

## 5. Placing Filters Before Expensive Transformations

### 5.1. Flux: Pushdown Before `map`, `join`, `pivot`

Functions like `map()`, `reduce()`, `join()`, `union()`, and `pivot()` can consume substantial CPU or memory. Never invoke them before bounding time range, measurement, field, and tags.

Example pipeline likely to generate heavy processing:

```flux
from(bucket: "telemetry")
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({r with adjusted: r.temperature * 1.05}))
    |> range(start: -1h)
```

Narrowed pipeline first:

```flux
from(bucket: "telemetry")
    |> range(start: -1h, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        (r._field == "temperature" or r._field == "pressure") and
        r.site == "line-a"
    )
    |> pivot(
        rowKey: ["_time", "site"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({r with adjusted: r.temperature * 1.05}))
```

The second example only pivots the fields and series within the required scope. Include `pivot()` only when fields must be combined into columns; if querying a single field suffices, omit `pivot()`.

### 5.2. Use `set` Instead of `map` for Static Values

If adding a column with a constant value, Flux `set()` is generally more efficient than `map()`:

```flux
data
    |> set(key: "environment", value: "production")
```

Use `map()` only when the new value depends on row-level data:

```flux
data
    |> map(fn: (r) => ({r with normalized = r.raw_value / 100.0}))
```

### 5.3. SQL/InfluxQL: Filter Before Large Sorts or Aggregations

In SQL and InfluxQL, write selective `WHERE` clauses before `GROUP BY` or `ORDER BY`. The engine may optimize the plan, but sorting millions of rows or aggregating billions of points still carries major cost.

Do not add `ORDER BY time DESC` to every query if the client merely plots ascending time series or requires no specific order. In InfluxQL, default order is ascending time; in SQL, specify `ORDER BY` only when logic or rendering requires it.

## 6. Reducing Result Resolution with Aggregation

### 6.1. When to Aggregate

A 24-hour dashboard does not need to plot every 1-second point. A 1,200-pixel-wide screen cannot meaningfully render millions of points. Aggregate data into means, mins/maxes, or percentiles over time windows.

Select intervals based on the viewed time range, panel width, metric volatility, and alert goals. Do not widen intervals excessively for alerts that must catch short spikes. Trend dashboards can use longer intervals than troubleshooting dashboards.

### 6.2. InfluxQL: `GROUP BY time()`

Example per-minute average temperature:

```sql
SELECT MEAN("temperature")
FROM "machine"
WHERE time >= now() - 6h
  AND time < now()
  AND "site" = 'line-a'
GROUP BY time(1m), "site"
fill(none)
```

`GROUP BY time(1m)` creates 1-minute windows. `fill(none)` avoids generating synthetic values for empty windows. Choose fill behavior according to data semantics; do not default to filling 0 if 0 could be misinterpreted as a real measurement.

### 6.3. Flux: `aggregateWindow()`

Equivalent example:

```flux
from(bucket: "telemetry")
    |> range(start: -6h, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
```

Avoid overly small windows over large time ranges. Many windows increase window-assignment and aggregation work. When querying six months, `every: 1m` can produce huge window counts; consider `15m` or `1h` depending on purpose.

### 6.4. InfluxDB 3 SQL: `DATE_BIN()`

In SQL, group by time interval using `date_bin()`:

```sql
SELECT
  date_bin(
    INTERVAL '1 minute',
    time,
    '1970-01-01T00:00:00Z'::TIMESTAMP
  ) AS window_start,
  site,
  avg(temperature) AS avg_temperature
FROM machine
WHERE time >= now() - INTERVAL '6 hours'
  AND time < now()
  AND site = 'line-a'
GROUP BY 1, site
ORDER BY 1, site
```

`DATE_BIN()` bins timestamps into fixed windows. Place time and tag filters in `WHERE` to bound the dataset prior to grouping. Return only `window_start`, grouping tags, and aggregates needed for display.

### 6.5. Aggregation Does Not Replace Downsampling

In-query aggregation still has to read the raw points needed across the requested range. If dashboards regularly need 90-day trends, consider storing minute/hour rollups:

```text
Raw bucket/table:
  temperature every 1 second, 7-day retention

Rollup bucket/table:
  avg/min/max temperature every 1 minute, 180-day retention

Dashboard:
  0–6 hours     -> raw or 1-minute rollup
  6 hours–7 days -> 1-minute rollup
  7–180 days    -> 1-hour rollup
```

This is a design example, not a default retention policy. Choose retention and intervals according to investigation needs, storage cost, and required precision.

## 7. Optimizing Queries for Dashboards and Alerts

### 7.1. Dashboards Must Respect the Time Picker

Dashboards typically feature a time picker allowing users to change the window. Queries should reference dashboard-supplied start/stop parameters instead of hardcoding 30 days across every panel.

As the time range widens, scale the aggregation interval accordingly. Example:

| Time range | Suggested interval for trend panels |
|---|---|
| 15 minutes | 5–15 seconds |
| 1 hour | 15–30 seconds |
| 24 hours | 1–5 minutes |
| 7 days | 5–15 minutes |
| 30 days | 15–60 minutes |

These numbers are only starting points. Choose actual intervals based on collection cadence, panel width, and user-required detail.

### 7.2. Do Not Share One Query Between Overview and Investigation Panels

Overview panels typically need moderate ranges, few fields, time-window aggregation, and a couple of high-level dimensions. Investigation panels may need raw points, many tags, and shorter ranges. Separating these two needs into distinct queries keeps overview dashboards from paying the cost of investigative queries.

### 7.3. Alerts Need Explicit Evaluation Windows

An alert checking 5-minute average temperature differs from one catching any spike within 5 minutes. Define explicitly:

- Evaluation data window.
- Aggregate function (`mean`, `max`, `last`).
- Evaluation cadence.
- Missing-data handling.
- Tags identifying each alert instance.

Example alert using `max` so spikes are not missed:

```flux
from(bucket: "telemetry")
    |> range(start: -5m, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a"
    )
    |> max()
```

Using `mean()` instead of `max()` could average out a brief spike and fail to cross the threshold. This is an alert semantics choice, not merely a performance tweak.

### 7.4. Do Not Query Full History Just to Show Latest State

If a panel only needs the latest value, use an appropriate selector:

- InfluxQL: `ORDER BY time DESC LIMIT 1` scoped to the required measurement/tags.
- Flux: `last()` after `range()` and `filter()`.
- SQL: time bounds + tag filters + `ORDER BY time DESC LIMIT 1` where appropriate.

Bound time range and series before picking the final value. `LIMIT 1` alone cannot replace tag/time predicates when the source holds millions of series.

## 8. Common Optimization Mistakes

| Pattern | Problem | Improvement |
|---|---|---|
| `SELECT *` on wide measurement/table | Returns and processes unused fields/tags | Select only fields/tags needed for display |
| Missing time predicate | Can scan very broad historical ranges | Specify `start`/`stop` |
| Flux calling `map()` before `range()` | Can pull large dataset into memory before bounding | Put `range()` and pushdown filters first |
| Flux filter with inline string concatenation | Can break `filter()` pushdown | Precompute filter values |
| Regex when exact tag value is known | Regex is costlier than equality | Use `=` equality |
| `GROUP BY time(1s)` over 90 days | Generates massive window/result counts | Pick appropriate interval or query rollup |
| `LIMIT 100` without time/tag filters | Small response, but scan can still be huge | Add time range and selective predicates |
| `pivot()`/`join()` on large sets | Heavy CPU/memory usage | Filter and select columns first; drop unused transforms |
| `ORDER BY` on very large sets | Can force expensive sorts/re-sorts | Sort only when needed, narrow data first |
| Querying months of raw data for trend dashboards | Reads far more points than display resolution needs | Use downsampling/rollups |

### 8.1. Understanding `LIMIT` Properly

`LIMIT` is useful to cap response size or take the first N points. It is not a time filter, nor does it replace `WHERE`. If a query must find matching points across a huge range, the engine may still read or evaluate vast amounts of data before knowing which points to return.

### 8.2. Understanding `keep()` in Flux

`keep()` reduces columns remaining in the Flux stream and helps before costly transformations or final output. However, scan optimization must start with `range()` and pushdown-eligible filters. Do not assume `keep()` provides the same storage-level column pruning as `SELECT` projection in InfluxDB 3.

### 8.3. Understanding `GROUP BY time()` and `aggregateWindow()`

Aggregation shrinks output row count. It does not automatically convert raw data into persisted low-resolution storage. If opening a dashboard recalculates averages over millions of points every time, the system still reads and computes over the raw dataset. Use tasks/continuous queries or downsampling pipelines to persist rollups when long-range queries repeat frequently.

## 9. Measuring and Verifying Optimizations

### 9.1. Before/After Comparison on Identical Workloads

When modifying a query, hold constant:

- Same time range.
- Same database/bucket/table.
- Same tag values.
- Same underlying data.
- Same concurrency or test load.

Record at least:

| Metric | Question |
|---|---|
| Latency p50/p95 | Do users experience faster queries? |
| CPU and memory | Does the query reduce compute and memory? |
| Rows/bytes returned | Is the response leaner? |
| Rows/files read or scanned | Does the engine actually read less data? |
| Error/timeout rate | Does the optimization increase errors or timeouts? |

Do not conclude a query is better just because the response is smaller or a single run was faster. Caches, background load, and file hotness can cause measurements to vary.

### 9.2. InfluxDB 2.x: Flux Profilers

Flux provides profilers for the overall query and individual operators:

```flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a"
    )
    |> mean()
```

The profiler reveals which operators consume time or resources. Use it to check whether `filter`, `map`, `pivot`, `join`, or `aggregate` steps are bottlenecks.

### 9.3. InfluxDB 3: Query Plans and Scan Metrics

InfluxDB 3 Enterprise/Clustered provides tools to inspect query plans and observe the number of files/partitions touched by a query. Use query plans to spot:

- Too many Parquet files opened.
- Excessive table scans.
- Sorts or re-sorts over large datasets.
- Predicates failing to prune files/partitions as expected.
- Queries pulling too many columns from wide schemas.

In columnar deployments, compare `SELECT time, a, b` against `SELECT *` with identical time/tag filters. Query plans and read/returned metrics help distinguish smaller outputs from genuinely smaller scans.

### 9.4. InfluxDB 3 Enterprise: Custom File Indexes

Enterprise indexes by default on a primary key consisting of `time` and tag columns. If a schema has many tags but the workload typically filters on only a subset, custom file indexes can be configured for frequently queried string columns.

For instance, a table has `country`, `state`, `county`, `city`, and `postal_code`, while workloads primarily filter on `country`, `state`, and `city`. A custom index containing only `time`, `country`, `state`, and `city` can be more effective than indexing unused tags.

Notes:

- This is an InfluxDB 3 Enterprise capability; it is not available by default in Core.
- File indexes do not replace time predicates or column projection.
- Choose indexes from observed query workloads rather than indexing every column out of habit.
- Indexes are built during compaction; uncompacted recent data may not share the same index state as compacted generations.

### 9.5. Controlled Experimentation

Optimization workflow:

1. Save the original query and baseline latency/scan metrics.
2. Add explicit time bounds.
3. Select required fields/tags instead of wildcards.
4. Add exact tag filters.
5. Place filters before resource-intensive functions.
6. Only then test aggregation, downsampling, or indexing.
7. Change one group of factors at a time to isolate each change's effect.
8. Verify numeric results and semantics have not shifted unintentionally.

## 10. Example Optimizing a Broad Query into a Narrow Query

### 10.1. Requirement

A dashboard needs to display per-minute average temperature for production line A over the last 6 hours. Raw data is written every second across multiple lines and multiple fields in the `machine` measurement.

### 10.2. Broad Query

InfluxQL:

```sql
SELECT *
FROM "machine"
WHERE time >= now() - 90d
GROUP BY time(1s)
```

Flux:

```flux
from(bucket: "telemetry")
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({r with adjusted: r.temperature * 1.05}))
    |> range(start: -90d)
```

SQL:

```sql
SELECT *
FROM machine
WHERE time >= now() - INTERVAL '48 hours'
ORDER BY time
```

These queries fail to bound the intended range properly, fetch wide data, and may return or transform irrelevant columns.

### 10.3. Narrowed Query

InfluxQL:

```sql
SELECT MEAN("temperature")
FROM "machine"
WHERE time >= now() - 6h
  AND time < now()
  AND "site" = 'line-a'
GROUP BY time(1m)
fill(none)
```

Flux:

```flux
from(bucket: "telemetry")
    |> range(start: -6h, stop: now())
    |> filter(fn: (r) =>
        r._measurement == "machine" and
        r._field == "temperature" and
        r.site == "line-a"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
    |> keep(columns: ["_time", "_value", "site"])
```

SQL:

```sql
SELECT
  date_bin(
    INTERVAL '1 minute',
    time,
    '1970-01-01T00:00:00Z'::TIMESTAMP
  ) AS window_start,
  avg(temperature) AS avg_temperature
FROM machine
WHERE time >= now() - INTERVAL '6 hours'
  AND time < now()
  AND site = 'line-a'
GROUP BY 1
ORDER BY 1
```

The new queries define clear time windows, read only the needed field, filter a single line, and return 1-minute resolution. If the dashboard expands to 90 days, query stored rollups instead of recomputing from raw every time.

## 11. Diagnostic Matrix

| Symptom | Possible cause | Verification step |
|---|---|---|
| Dashboard loads slowly when switched to 30 days | Querying raw data, time range too long | Check time predicate and point/series count |
| Query returns few rows yet remains slow | `LIMIT` only shrinks response; scan/sort still large | Inspect query plan or profiler, add filters |
| Flux query memory spikes after `map`/`pivot` | Non-pushdown function runs before narrowing data | Move `range`/pushdown `filter`/`group` earlier |
| SQL `SELECT *` slow on wide table | Reading unnecessary columns | Explicitly select columns and compare query plans |
| InfluxQL regex is slow | Regex on tag/field values | Test equality with known tag values |
| Dashboard shows duplicate boundary points | Windows both use inclusive stop | Use `[start, stop)` convention |
| Alert misses short spikes | Using `mean` instead of `max` or window too wide | Review semantics and select appropriate aggregate |
| Aggregate still burns heavy CPU | Computing from raw data over long range | Use persisted rollup/downsample data |
| InfluxDB 3 Core rejects long historical query | Exceeds Core's ~72-hour range limit | Split into controlled windows or query downsampled data |
| InfluxDB 3 Enterprise query opens many files | Partition/file overlap or unselective predicates | Inspect query plan, file scans, and indexing strategy |

## 12. Practice Exercises

### Exercise A — Bounding Time Range

A panel needs to view the last 15 minutes of data. Why is `SELECT * FROM machine` unsuitable?

**Answer:** The query lacks a time range limit and selects all fields/tags. Add `WHERE time >= ... AND time < ...`, select only fields/tags to display, and filter by sensor/site if the panel does not require every series.

### Exercise B — Selecting Columns

An InfluxDB 3 table has 300 columns; a dashboard only plots `temperature` grouped by `site`. Which query is better?

**Answer:** `SELECT time, temperature, site FROM machine ...` because the columnar engine only needs to process the selected columns. Avoid `SELECT *`.

### Exercise C — Flux Pushdown

In Flux, why should `range()` and `filter()` be placed before `pivot()`?

**Answer:** `range()` and pushdown-eligible filters restrict data at the data source. `pivot()` is a resource-intensive transformation; running it first can pull a large dataset into memory before discarding unwanted data.

### Exercise D — `LIMIT` Does Not Replace `WHERE`

A query has `LIMIT 10` yet remains slow. Give two possible reasons.

**Answer:** The query may still scan a wide time range to find 10 matching points, or it may have to sort/evaluate many series before returning 10 rows. Add time predicates and tag filters, then inspect the query plan.

### Exercise E — 90-Day Dashboard

A trend dashboard needs 90 days, with raw data at one point per second. What design approach is suitable?

**Answer:** Generate minute/hour rollups via downsampling and query the rollups for long time ranges. Use raw data for short troubleshooting windows or drill-downs.

## 13. Pre-Release Query Optimization Checklist

- [ ] Explicit `start` and `stop` times defined.
- [ ] UTC used or timezone conversions handled deliberately.
- [ ] Start-inclusive, stop-exclusive convention applied when windowing.
- [ ] Correct measurement/table selected.
- [ ] `SELECT *` avoided when only specific fields/tags are needed.
- [ ] Flux places `range()` at the beginning of the pipeline.
- [ ] Flux static filters placed before non-pushdown functions.
- [ ] Exact tag filters used instead of regex where possible.
- [ ] `LIMIT` not used as a substitute for time/tag predicates.
- [ ] Aggregate windows are not overly tiny relative to the time range.
- [ ] Dashboards and alerts use aggregations matching their intent.
- [ ] Long time ranges use rollups/downsampling where needed.
- [ ] Before/after latency and scan/read metrics measured.
- [ ] InfluxDB 3 Core queries stay within the ~72-hour time-range limit.
- [ ] If using Enterprise file indexes, indexes are grounded in measured workloads.
- [ ] Verified query results remain accurate after optimization.

## 14. Official References

1. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — `SELECT`, `WHERE`, timestamps, `GROUP BY time`, `LIMIT`/`SLIMIT`, and regex.
2. [InfluxDB OSS v2 — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/) — pushdown, filters, window duration, heavy functions, time ranges, and Flux profiler.
3. [InfluxDB OSS v2 — Query data](https://docs.influxdata.com/influxdb/v2/get-started/query/) — `from`, `range`, and `filter`.
4. [InfluxDB 3 Core — Perform a basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/) — `SELECT` projection, `WHERE` time bounds, and unbounded queries.
5. [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL/InfluxQL, 72-hour limit, and lack of Flux support.
6. [InfluxDB 3 Clustered — Optimize queries](https://docs.influxdata.com/influxdb3/clustered/query-data/troubleshoot-and-optimize/optimize-queries/) — time/tag predicates, column selection in columnar engines, and query plans.
7. [InfluxDB 3 Enterprise — Manage file indexes](https://docs.influxdata.com/influxdb3/enterprise/admin/file-index/) — default time/tag indexes and custom file indexes.
8. [InfluxDB 3 Enterprise — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/enterprise/query-data/sql/aggregate-select/) — aggregates/selectors and grouping by time interval.
9. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/) — baselines, monitoring query latency, CPU, memory, and I/O.

**Key takeaway:** Narrow data right at the source using time bounds and selective filters; fetch only required columns; avoid feeding large datasets into expensive transformations. `LIMIT` and aggregation shrink outputs but do not automatically replace scan reduction. For long historical queries, consider rollups/downsampling. Always inspect query plans, profilers, or read metrics to confirm the engine actually does less work.
