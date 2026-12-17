# Optimizing Tag Filters, Grouping, and Aggregations by Engine

> **Chapter: Performance Optimization.** This lesson belongs to module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, helping learners organize and query time-series data for metrics, sensors, and events. It focuses on three operations that directly govern query cost: tag filtering, grouping by data dimensions, and aggregating over time windows. Optimizations must fit the storage and query engine: TSM/TSI in InfluxDB 1.x/2.x and DataFusion/Parquet in InfluxDB 3.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish how TSM/TSI and DataFusion/Parquet handle tags, grouping, and aggregation.
2. Explain why tags are indexed in TSM while fields lack the same indexing mechanism.
3. Identify the impact of series cardinality in InfluxDB 1.x/2.x.
4. Explain why InfluxDB 3 is not affected by cardinality in the TSM sense yet is still impacted by wide schemas and numerous tag columns.
5. Write filters with appropriate time ranges, measurements/tables, fields, and tags.
6. Structure Flux pipelines to leverage pushdown in InfluxDB 2.x.
7. Use InfluxQL `GROUP BY` tag/time and Flux `group()`/`aggregateWindow()` with proper semantics.
8. Use SQL `GROUP BY` and `DATE_BIN()` to aggregate data in InfluxDB 3.
9. Choose aggregates or selectors matching metric semantics.
10. Read Flux profiler output or `EXPLAIN ANALYZE` to locate bottlenecks.
11. Design comparable before-and-after optimization benchmarks.
12. Avoid mistakes such as filtering after materializing data, grouping by all tags, or creating overly small time windows.

## 2. Two Engine Families to Distinguish

Optimization rules cannot be copied verbatim across InfluxDB generations because data organization and query execution differ.

| Component | InfluxDB 1.x/2.x: TSM/TSI | InfluxDB 3: DataFusion/Parquet |
|---|---|---|
| Storage engine | TSM, WAL, cache; TSI as configurable series index | Columnar Parquet storage, queried via DataFusion |
| Logical unit | Database/retention policy or bucket, measurement, tag, field | Database, table, tag column, field column, time |
| Series/primary key | Series key binds measurement, tag set, and field key | Row primary key is timestamp combined with tag set |
| Tag | Tag values are indexed; useful for filtering and grouping | Tags remain metadata columns; column order affects query cost |
| Cardinality | High series count increases index size and management cost | Tag value cardinality no longer degrades overall performance the TSM way |
| Query language | InfluxQL; InfluxDB 2.x also supports Flux | SQL and InfluxQL; Flux is not supported |
| Inspection method | Flux profiler, query duration, cardinality, and index | `EXPLAIN`, `EXPLAIN ANALYZE`, scan/pruning metrics |

### 2.1. TSM/TSI: Series Index Guides Access to Data

In InfluxDB TSM, a series key is defined by measurement, tag set, and field key. TSI stores series keys grouped by measurement, tag, and field, answering questions such as "which tags/measurements exist?" and "which series keys match this tag set?".

Tag filters can use the index to locate matching series. If a tag holds nearly unique values per event, request, or session, series count can grow rapidly. TSI helps manage series lookups as cardinality rises, but it does not make high cardinality free.

TSM organizes values by series key and time order inside compressed columnar TSM files. When a query needs only a subset of series and a narrow time range, the engine can avoid reading irrelevant data.

### 2.2. InfluxDB 3: DataFusion Executes Over Columnar Data

InfluxDB 3 uses DataFusion as its query engine and Parquet as its columnar data format. Instead of relying on a TSM-style TSI series index, the query planner builds logical and physical plans to read needed columns, apply filters, and execute aggregations.

In InfluxDB 3, tag value cardinality does not degrade overall performance via the series-cardinality mechanism of earlier generations. However, this does not mean you can add unlimited tag columns to a table without cost. Overly wide schemas, many tag columns, and sparse data can increase write, sorting, and query costs.

One design difference to plan upfront: the first write to a table determines physical column order. Columns appearing earlier are typically filtered and accessed faster. Place the tags most frequently used in `WHERE` first when creating a table; this order cannot be changed after the first write.

### 2.3. Choosing the Right Query Language

- InfluxDB 1.x: typically uses InfluxQL on TSM.
- InfluxDB 2.x: uses InfluxQL or Flux on TSM.
- InfluxDB 3 Core/Enterprise: uses SQL or InfluxQL on DataFusion/Parquet; Flux is not supported.

Do not take an InfluxDB 2.x Flux example and try running it verbatim on InfluxDB 3. Identify the server version and query language before optimizing.

## 3. Cost Model of Filtering, Grouping, and Aggregation

A time-series query typically spends resources in four places:

1. **Scan:** number of files, series, or rows to read.
2. **Filter:** number of rows evaluated to retain matches.
3. **Group:** number of groups to create and maintain.
4. **Aggregate:** number of points fed into computations and number of windows emitted.

An estimation model helps illustrate the impact of grouping:

**Output row count ≈ number of groups × number of windows.**

This estimates queries aggregating by time window; actual row count also depends on missing data, fill/gapfill, and selector type. Grouping by `host`, `region`, `service`, and `device_id` can multiply potential groups by the product of those dimensions' cardinalities.

For example, 2,000 hosts × 4 regions × 20 services can generate tens of thousands of group combinations, even if each group emits just one row per window. Eliminating unnecessary groups is often more effective than simply adding CPU.

## 4. Designing Tags and Fields for Queries

### 4.1. General Rules

Use tags for metadata identifying the source or context; use fields for measured values.

| Data | Usually suitable representation | Reason |
|---|---|---|
| `host` | Tag | Used to filter and group by machine |
| `region` | Tag | Stable metadata, common in dashboards |
| `service` | Tag | Grouping by service |
| `interface` | Tag | Dimension identifying device or port |
| `cpu usage` | Field | Numeric measurement |
| `temperature` | Field | Numeric measurement |
| `request duration` | Field | Numeric value |
| `request_id` | Usually a field | Unique or continuously changing values |
| random trace/span ID | Usually a field | Very high cardinality if turned into a tag |
| `status class` | Can be a tag | If value set is small, stable, and often grouped on |
| event payload | Field | Data content, not a common identifying dimension |

Tags store only string values. Fields can store integers, floats, strings, or booleans depending on engine and schema.

### 4.2. Cardinality in TSM/TSI

In TSM, each combination of measurement and tag set can create a series; field keys also participate in series keys. Thus, tags with per-request values, UUIDs, emails, full URLs, or sessions can generate huge series counts.

Example risky schema:

```text
http_request,host=api-01,request_id=7f0...,path=/checkout duration_ms=142
http_request,host=api-01,request_id=8a1...,path=/checkout duration_ms=156
```

If `request_id` is a tag, every request can spawn a separate series. If request ID is not a dimension frequently used for filtering/grouping, store it as a field or route event details to a dedicated logging/tracing system.

There is no single cardinality limit applicable to every system. Impact depends on RAM, shard count, TSI, measurement count, and workload. Monitor series count, index memory, query time, and ingest before altering schemas.

### 4.3. Cardinality and Schemas in InfluxDB 3

InfluxDB 3 does not suffer the same performance degradation from tag value cardinality as TSM. However, schemas with excessive tag/field columns can still degrade performance:

- Many columns increase data persistence cost.
- Primary keys containing many tags can increase sorting cost.
- Queries selecting too many columns must read and process more data.
- Heterogeneous schemas create many null columns and increase engine work.

Therefore, the rule for InfluxDB 3 is: you do not need to avoid all tag value cardinality as in TSM, yet you must still keep tables narrow, consistent, and limited to useful dimensions.

## 5. Optimizing Tag Filters

### 5.1. Always Bound the Time Range

Time range is one of the most important conditions in time-series queries. Never query full history when a dashboard only displays the last 6 hours.

InfluxQL pattern:

```sql
SELECT "usage_idle"
FROM "cpu"
WHERE
    time >= now() - 24h
    AND time < now()
    AND "host" = 'server-01'
    AND "cpu" = 'cpu-total'
```

SQL pattern for InfluxDB 3:

```sql
SELECT time, host, usage_idle
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
    AND host = 'server-01'
    AND cpu = 'cpu-total'
```

Both patterns bound time, filter `host`/`cpu` tags, and select only the required field. Time interval syntax differs by query language; do not mix InfluxQL `24h` syntax into SQL `INTERVAL`.

### 5.2. Use Exact Tag Conditions When Possible

In TSM, tags are indexed. When a dashboard targets a specific host, an equality condition like `host = 'server-01'` generally narrows series better than a broad regex like `host =~ /server-.*/`.

Prefer:

- Specific measurement/table.
- Narrow time range sufficient for the requirement.
- Tag equality or a finite list of values.
- Required fields only.
- Avoiding `SELECT *` when all columns are not needed.

Regex is helpful when matching a family of tags, but broad patterns can match many series and increase processed data. If a dashboard has a known list of hosts, select specific hosts rather than a fleet-wide regex.

In InfluxDB 3, tag conditions are column predicates. The query planner can apply filters in the scan plan. Check `EXPLAIN ANALYZE` to see where filters execute and how much scan volume drops; do not assume tag equality shares the same index mechanism as TSI.

### 5.3. Filter Measurement/Table and Field Early

A query needing CPU usage should not read an entire measurement and discard other fields later.

In Flux, filter `_measurement` and `_field` right after `range()`:

```flux
from(bucket: "telegraf")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.host == "server-01" and
        r.cpu == "cpu-total"
    )
```

This narrows data before subsequent `group`, `map`, or `join` steps. Never defer filters to the end of the pipeline.

### 5.4. Avoid Inline Computations Inside Flux Filters

Flux filters can push down when comparison values are static. String concatenation or inline calculations inside the predicate can break pushdown; post-range data gets loaded into memory before filtering.

Avoid:

```flux
from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r.region == v.provider + v.region
    )
```

Compute the value beforehand and pass the variable into the filter:

```flux
region = v.provider + v.region

from(bucket: "telegraf")
    |> range(start: -1h)
    |> filter(fn: (r) => r.region == region)
```

The second approach preserves filter pushdown eligibility according to Flux optimization guidance.

## 6. Optimizing Grouping in TSM/TSI

### 6.1. InfluxQL: Group Only by Reported Tags

In InfluxQL, `GROUP BY` can group by a tag, multiple tags, or time intervals.

Example aggregating CPU by host in 5-minute windows:

```sql
SELECT mean("usage_user") AS "cpu_user_mean"
FROM "cpu"
WHERE
    time >= now() - 6h
    AND time < now()
    AND "region" = 'ap-southeast'
GROUP BY time(5m), "host"
fill(null)
```

The query groups only by `host` because the dashboard needs one series per host. If the dashboard only needs one region-wide aggregate line, remove `host` from `GROUP BY` to reduce group count.

`GROUP BY *` or grouping by many tags preserves extra dimensions. Use it only when the dashboard genuinely needs to distinguish each tag combination.

### 6.2. Flux: Group Keys Govern Table Splitting

Flux organizes data into tables. The group key determines which rows belong to the same table. Each unique combination of values in group-key columns can form a separate table.

Example preserving `host` and `region` dimensions:

```flux
from(bucket: "telegraf")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user" and
        r.region == "ap-southeast"
    )
    |> group(columns: ["host", "region", "_field"])
```

Grouping by `host`, `region`, `service`, `container_id`, and `request_id` can cause table counts to explode. Keep only the columns the final output needs to differentiate.

### 6.3. Set `group` Before Aggregating to Isolate Each Series

In Flux, `aggregateWindow` operates per table/group key. If a separate result per host is required, ensure `host` is in the group key before aggregating.

```flux
from(bucket: "telegraf")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_user"
    )
    |> group(columns: ["host", "_field"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
```

Do not group by unneeded tags simply because they exist in the schema. Multi-dimensional group keys increase Flux table count and aggregation work.

## 7. Optimizing Grouping in InfluxDB 3

In SQL, `GROUP BY` creates one group for each unique combination of listed column values. Non-aggregated selected columns must appear in `GROUP BY` or inside appropriate aggregate/selector expressions.

Example grouping by `host`:

```sql
SELECT
    host,
    AVG(usage_user) AS cpu_user_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time < now()
GROUP BY host
```

If the dashboard needs both `region` and `host`, include exactly those two dimensions:

```sql
SELECT
    region,
    host,
    AVG(usage_user) AS cpu_user_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time < now()
GROUP BY region, host
```

Do not add every tag to `GROUP BY`. If the output requires one value per host, adding `container_id` or `request_id` changes semantics and inflates group count.

### 7.1. Tag Column Order in InfluxDB 3

In InfluxDB 3 Core/Enterprise, the first write to a table determines physical column order. Leading columns are typically filtered and accessed faster.

Suppose dashboards frequently filter by `region` then `host`:

1. Place `region` first in tag order on the first write.
2. Place `host` next.
3. Follow with less frequently filtered tags.
4. Place measured fields after identifying tags per schema guidelines.
5. Keep table structure consistent across writes.

If a table was already created with an unfavorable column order, do not assume columns can be reordered in place. Evaluate creating a new table and backfilling with the desired schema before making production changes.

This optimization is specific to InfluxDB 3; do not apply the first-write column order rule as a TSI guideline for InfluxDB 2.x.

## 8. Choosing Semantically Correct Aggregations

Optimization is not just making queries fast. Incorrect aggregation creates fast dashboards displaying wrong data.

| Data type | Usually appropriate aggregate/selector | Avoid |
|---|---|---|
| CPU utilization | `mean`, `max` | summing percentages if meaningless |
| Temperature | `mean`, `min`, `max` | summing temperatures |
| Disk `used_percent` | `last` or `max` | `mean` when peak usage is the goal |
| Request count | `sum` or `count` depending on storage model | `mean` of cumulative counters |
| Counter `bytes_total` | compute delta/rate, handle resets | directly summing cumulative counter values |
| Latency | percentile, `max`, `mean` per SLO | `mean` alone if tail latency matters |
| Boolean state | `last` or true-ratio per window | adding booleans without defined semantics |

### 8.1. Aggregates vs. Selectors

An aggregate computes a representative value across multiple rows, such as `mean`, `sum`, `min`, `max`, or `count`.

A selector picks a specific row or value according to a rule, such as `first`, `last`, `max`, or `min` depending on the API. In InfluxDB 3 SQL, selectors can return a struct containing both the timestamp and value of the selected row.

If a dashboard needs the "latest value" and its timestamp, use the `last` selector rather than `mean`. If it needs the "highest peak in the window" along with when it happened, use a `max` selector.

### 8.2. Avoiding Averages of Averages

Suppose host A has 100 samples and host B has 10 samples. Averaging the two host means weights each host equally rather than weighting each sample equally.

To compute an accurate combined mean across groups:

- Store or calculate `sum` and `count` per group.
- Divide total `sum` by total `count`.
- Do not take a simple mean of group means when sample counts differ across groups.

This is especially critical when data has missing samples or irregular send cadences.

### 8.3. Choosing Appropriate Time Windows

Overly short windows generate many time groups and results. For instance, querying 30 days with a 1-second window can produce millions of windows per group.

Choose intervals based on:

- Display resolution required by the dashboard.
- Source data frequency.
- Time range length.
- Spike detection objectives.
- CPU, memory, and response size budgets.

Example:

| Time range | Illustrative window | Purpose |
|---|---|---|
| 15 minutes | 10–30 seconds | Near-realtime troubleshooting |
| 6 hours | 1–5 minutes | Operational dashboards |
| 7 days | 5–15 minutes | Daily trends |
| 30 days | 1 hour | Long-term reporting |

These intervals are starting points for benchmarking, not fixed InfluxDB limits.

### 8.4. Be Careful with Empty Windows and Fill

InfluxQL supports `fill` behavior when `GROUP BY time` produces empty windows. Flux `aggregateWindow` has `createEmpty`. InfluxDB 3 SQL offers `date_bin_gapfill` when gaps must be filled.

Fill gaps only when the dashboard requires it. Filling zero for temperature or disk usage can mislead viewers into reading "no data" as "measured zero." Missing data must remain distinct from zero measurements.

## 9. Optimization Patterns on InfluxDB 1.x/2.x TSM

### 9.1. InfluxQL: Tag Filtering, Grouping, and Aggregation

Example aggregating CPU per host every 5 minutes:

```sql
SELECT
    mean("usage_idle") AS "usage_idle_mean"
FROM "cpu"
WHERE
    time >= now() - 24h
    AND time < now()
    AND "region" = 'ap-southeast'
    AND "cpu" = 'cpu-total'
GROUP BY time(5m), "host"
fill(null)
```

Why this query is lean:

- Bounded time range.
- Filters `region` and `cpu` via tags.
- Aggregates only the `usage_idle` field.
- Groups by `host` because that is the displayed dimension.
- 5-minute window reduces output rows compared to raw samples.

If only region-wide average usage is needed, remove `host` from `GROUP BY`. If per-host metrics are needed without per-core detail, filter `cpu='cpu-total'` to avoid generating unnecessary series.

### 9.2. Flux: Pushdown First, In-Memory Processing Later

Equivalent query example:

```flux
host = "server-01"
region = "ap-southeast"

from(bucket: "telegraf")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.host == host and
        r.region == region and
        r.cpu == "cpu-total"
    )
    |> group(columns: ["host", "region", "_field"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
    |> yield(name: "cpu_idle_mean")
```

Start with pushdown-eligible `range`, `filter`, `group`, and `aggregate`. Once a non-pushdown function runs, Flux may have to load data into memory and handle subsequent steps inside the query engine.

### 9.3. Deferring Heavy Functions

Flux functions such as `map()`, `reduce()`, `join()`, `union()`, and `pivot()` generally consume more CPU or memory than basic filters/aggregates.

If `map()` is only used to assign a static value, consider `set()`. When joining multiple streams, filter time range, measurement, field, and tags before joining to shrink both inputs.

For example, do not pivot days of raw data before filtering:

```flux
// Avoid: pivoting wide data before narrowing host and field.
from(bucket: "telegraf")
    |> range(start: -30d)
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

Filter first instead:

```flux
from(bucket: "telegraf")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r.host == "server-01" and
        (r._field == "usage_idle" or r._field == "usage_user")
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

### 9.4. Using the Flux Profiler

Enable the profiler to inspect query and operator metrics:

```flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.host == "server-01"
    )
    |> group(columns: ["host", "_field"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
```

The query profiler reports overall script stats; the operator profiler shows per-step cost. Compare before and after changing filters, groups, or windows to confirm actual gains.

## 10. Optimization Patterns on InfluxDB 3 DataFusion/Parquet

### 10.1. SQL Filters, `DATE_BIN`, and `GROUP BY`

Example aggregating CPU by region and host in 5-minute windows:

```sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket,
    region,
    host,
    AVG(usage_idle) AS usage_idle_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
    AND region = 'ap-southeast'
    AND host = 'server-01'
    AND cpu = 'cpu-total'
GROUP BY 1, region, host
ORDER BY bucket
```

Explanation:

- `WHERE time` bounds the time span to scan.
- Tag predicates narrow rows by `region`, `host`, and `cpu`.
- `DATE_BIN` assigns each timestamp to a 5-minute window.
- `GROUP BY 1` groups by the computed `bucket` column at position 1 in `SELECT`.
- `region` and `host` retain the dimensions the dashboard needs to distinguish.
- `AVG` computes the mean per group/window.

In InfluxDB 3 SQL, `GROUP BY` accepts aliases or column ordinals. If a computed time column is aliased as `time`, the engine may interpret `time` in `GROUP BY` as the source `time` column; use ordinal `1` or a distinct alias like `bucket` to avoid ambiguity.

### 10.2. Group Only by Needed Tags

If the dashboard only needs one mean per region, the query simplifies:

```sql
SELECT
    region,
    AVG(usage_idle) AS usage_idle_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
GROUP BY region
```

Do not add `host` to `GROUP BY` if viewers do not need per-host breakdown. Each extra dimension can increase group counts and repartition/aggregation cost.

### 10.3. Projection: Read Only Needed Columns

If a dashboard only needs `time`, `host`, and `usage_idle`, avoid `SELECT *`. Reading fewer columns lets the columnar query engine process less data.

```sql
SELECT time, host, usage_idle
FROM cpu
WHERE
    time >= now() - INTERVAL '1 hour'
    AND host = 'server-01'
ORDER BY time
```

Keep columns needed for filtering, grouping, aggregation, and output. Do not drop columns referenced in `WHERE` or `GROUP BY`.

### 10.4. Use Selectors When Values Must Be Paired with Timestamps

To get the maximum temperature and its timestamp for each room:

```sql
SELECT
    room,
    selector_max(temp, time)['time'] AS max_time,
    selector_max(temp, time)['value'] AS max_temp
FROM home
WHERE
    time >= now() - INTERVAL '24 hours'
GROUP BY room
```

The selector returns a struct containing `time` and `value`. This fits cases where you need to know when an extreme occurred, rather than taking `MAX(temp)` alone and losing the selected row's timestamp.

## 11. Reading InfluxDB 3 Query Plans

DataFusion exposes logical and physical plans via `EXPLAIN`. `EXPLAIN` does not execute the statement; `EXPLAIN ANALYZE` executes it and returns runtime metrics.

Example:

```sql
EXPLAIN ANALYZE
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket,
    host,
    AVG(usage_idle) AS usage_idle_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
    AND host = 'server-01'
GROUP BY 1, host
```

Common plan operators:

| Plan component | Meaning |
|---|---|
| `ParquetExec` | Reads row groups/files from Parquet |
| `FilterExec` | Applies predicate filters |
| `ProjectionExec` | Retains/computes only required columns |
| `AggregateExec` Partial | Computes local partial aggregates per partition |
| `RepartitionExec` | Redistributes data by group key |
| `AggregateExec` Final | Merges partial aggregate results |
| `SortExec` | Sorts output if required by the query |

Metrics to inspect:

- `bytes_scanned`: volume of data read.
- `output_rows`: rows emitted by an operator.
- `elapsed_compute`: computation time.
- `fetch_time`: time spent waiting to fetch data.
- `row_groups_pruned_statistics`: row groups skipped via statistics.
- `pushdown_rows_filtered`: rows eliminated during scan when predicate pushdown applies.

Do not expect every query to produce the exact same operator plan. Plans depend on schema, data, version, and query. The goal is to confirm filters reduce scans, projections limit columns, and aggregations do not create excessive groups.

## 12. Comparing Optimization Techniques by Engine

| Topic | TSM/TSI: InfluxDB 1.x/2.x | DataFusion/Parquet: InfluxDB 3 |
|---|---|---|
| Tag filter | Leverages tag index; tag equality is typically effective | Column filter; check plan and scan metrics |
| Field filter | Fields lack tag-style indexes; may evaluate many points per series | DataFusion filters field columns during scan/plan |
| Time range | Bounds shards/time range and data read | Bounds files/row groups/rows scanned; verify pruning |
| High cardinality | More series increase TSI/index and memory cost | Tag value cardinality avoids TSM-style impact; many tag columns still add cost |
| Column order | Does not use InfluxDB 3's first-write column order rule | First write determines physical column order |
| Group | `GROUP BY` tag/time or Flux group keys | SQL `GROUP BY` on columns/expressions |
| Time aggregation | InfluxQL `time()` or Flux `aggregateWindow()` | `DATE_BIN()` and `GROUP BY` |
| Pushdown | Flux requires pushdown operations placed early | SQL optimizer builds physical plan; verify with `EXPLAIN ANALYZE` |
| Profiling | Flux query/operator profiler | `EXPLAIN ANALYZE`/`VERBOSE` |

## 13. Before-and-After Optimization Benchmark Process

Do not assume a query is faster simply because the code is shorter. Test against the same workload and dataset.

### Step 1 — Lock the Workload

Record:

- Time range.
- Measurement/table.
- Tag filters.
- Fields.
- Group dimensions.
- Aggregate function.
- Window duration.
- Expected result size.
- Concurrent request count.

### Step 2 — Capture Baseline

Measure at least:

- Query latency p50, p95, p99.
- Server CPU and memory.
- Bytes scanned or rows/series read if exposed by the engine.
- Group count and output row count.
- Time until client receives full response.

### Step 3 — Change One Factor

For example, sequentially:

1. Add time range bounds.
2. Add tag equality.
3. Remove unneeded tags from `GROUP BY`.
4. Increase window duration from 30 seconds to 5 minutes.
5. `SELECT` only needed fields.
6. Move filters before `pivot`/`join`/`map`.
7. On InfluxDB 3, check tag column order and query plan.

Do not change all factors at once if you want to know precisely what drove an improvement.

### Step 4 — Run Multiple Iterations

Caches, filesystems, object stores, and background load can skew a single run. Repeat under comparable conditions; exclude warm-up runs from main statistics if needed.

### Step 5 — Verify Correctness

Compare group counts, row counts, aggregate values, and window boundaries. A faster query that drops hosts, loses tags, or alters averaging logic is a regression.

## 14. Practice Lab: Optimizing a CPU Dashboard

Suppose Telegraf writes a `cpu` measurement with:

- Tags: `host`, `region`, `cpu`.
- Fields: `usage_idle`, `usage_user`, `usage_system`.
- Cadence: every 10 seconds.
- Dashboard: last 24 hours, one line per host, 5-minute averages.

### 14.1. Unoptimized Query

```flux
from(bucket: "telegraf")
    |> range(start: -30d)
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r.region == "ap-southeast"
    )
    |> group(columns: [
        "host", "region", "cpu", "request_id"
    ])
    |> aggregateWindow(
        every: 10s,
        fn: mean,
        createEmpty: true
    )
```

Issues:

- Reads 30 days even though the dashboard only needs 24 hours.
- Pivots before filtering.
- Groups by `request_id`, which is unnecessary and can inflate group count.
- Retains all `cpu` tags even though the dashboard only needs `cpu-total`.
- 10-second windows produce far more output points than needed.
- `createEmpty=true` can emit many empty windows.

### 14.2. Optimized Flux Query

```flux
from(bucket: "telegraf")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle" and
        r.region == "ap-southeast" and
        r.cpu == "cpu-total"
    )
    |> group(columns: ["host", "region", "_field"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: false
    )
```

The revised query bounds the time range, filters measurement/field/tags before grouping, keeps only displayed dimensions, and reduces output resolution to 5 minutes.

### 14.3. Equivalent SQL Query for InfluxDB 3

```sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket,
    host,
    AVG(usage_idle) AS usage_idle_mean
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND time < now()
    AND region = 'ap-southeast'
    AND cpu = 'cpu-total'
GROUP BY 1, host
ORDER BY bucket, host
```

When running this on InfluxDB 3, use `EXPLAIN ANALYZE` to inspect Parquet scans, filter predicates, pruning, and post-aggregate row counts. Do not port the earlier Flux query to InfluxDB 3, as Flux is unsupported in this generation.

### 14.4. Result Verification

- One result series per host.
- Each point represents a 5-minute mean.
- Only `cpu-total` is included.
- No groups created on `request_id` or unused dimensions.
- Output row count drops markedly compared to raw samples.
- Mean values match the original query over the same time range for correctness.

## 15. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| TSM query slow despite returning few rows | Must search across too many series or wide time range | Filter selective tags, bound time range, check cardinality |
| TSI/index memory grows | Tag has many unique values | Move non-filter IDs to fields; review tag set |
| Flux filter runs slowly | Predicate fails pushdown due to inline expression | Precompute variables outside filter; place filter early |
| Flux memory spikes after `pivot` | Pivoting before narrowing data | `range`/`filter`/`group` before `pivot` |
| Dashboard spawns too many series | Grouping by every tag | Group only by dimensions users need |
| Aggregate returns too many points | Window too small for time range | Increase interval or use downsampled data |
| Dashboard misses spikes | Using `mean` when peak is needed | Use `max` or an appropriate selector |
| Disk average masks high usage | Using `mean` instead of `last`/`max` | Choose `last` or `max` per business logic |
| Overall average is wrong | Unweighted average of means | Sum `sum` and `count`, then divide |
| InfluxDB 3 query reads many columns | `SELECT *` or wide schema | Project needed columns, keep tables lean |
| InfluxDB 3 filter fails to cut scan | Time/tag predicates not pruning as expected | Check `EXPLAIN ANALYZE`, schema column order, time range |
| InfluxDB 3 grouping burns CPU | Too many group keys | Reduce `GROUP BY` dimensions and aggregate purposefully |
| Flux query reports unsupported on v3 | Using v2 query language | Use SQL or InfluxQL on InfluxDB 3 |

## 16. Production Optimization Checklist

- [ ] Identified whether queries run on TSM/TSI or DataFusion/Parquet.
- [ ] Confirmed InfluxDB version and supported query languages.
- [ ] Explicit time range applied to all recurring dashboards/queries.
- [ ] Only required fields and tags are `SELECT`ed.
- [ ] Tags used for filtered/grouped metadata; fields for measured values.
- [ ] For TSM, high series cardinality and tag indexes reviewed.
- [ ] For InfluxDB 3, wide/sparse schemas and tag column counts reviewed.
- [ ] For InfluxDB 3, frequently filtered tags prioritized in first-write column order.
- [ ] Measurement/table, field, and tag filters placed before heavy functions.
- [ ] Flux filters use static values or precomputed variables.
- [ ] No `pivot`/`join`/`map`/`reduce` before narrowing data.
- [ ] Group keys contain only dimensions the dashboard must distinguish.
- [ ] `GROUP BY *` avoided unless explicitly required.
- [ ] Aggregate functions match metric semantics.
- [ ] Window duration matches time range and display resolution.
- [ ] Fill/gapfill applied only when the application needs gaps displayed.
- [ ] Flux profiler used for InfluxDB 2.x where appropriate.
- [ ] `EXPLAIN ANALYZE` used for InfluxDB 3 where appropriate.
- [ ] Before/after latency, bytes/rows scanned, CPU, and memory compared.
- [ ] Confirmed aggregate results did not change semantics erroneously.
- [ ] Tested with production-like data and concurrency.

## 17. Version Scope and Compatibility Notes

| Version/engine | Applicable principles |
|---|---|
| InfluxDB 1.x TSM | InfluxQL; tag index, series cardinality, `GROUP BY` tag/time |
| InfluxDB 2.x TSM | InfluxQL and Flux; TSI/series index; Flux pushdown and profiler |
| InfluxDB 2.10 | Check the pushdown list for the exact release; do not assume all function combinations push down |
| InfluxDB 3 Core | DataFusion/Parquet; SQL and InfluxQL; Flux not supported |
| InfluxDB 3 Enterprise | Same DataFusion/Parquet schema/query principles; consult deployment-specific tuning docs |

Some Flux optimizations depend on server and query engine version. Current Flux documentation lists pushdowns for InfluxDB 2.10 and InfluxDB Cloud, with certain differences between the two. Always check the pushdown matrix for your running version.

For InfluxDB 3, schemas and column order should be planned prior to the first write. If query patterns change or new tag dimensions are added later, evaluate the impact on existing tables rather than assuming column order re-optimizes automatically.

## 18. Conclusion

Optimizing filters, grouping, and aggregations starts with the engine in use. For InfluxDB 1.x/2.x TSM/TSI, tag indexes and series cardinality are key factors; filter by time range and tags early, keep group keys lean, and exploit Flux pushdown before heavy functions. For InfluxDB 3, DataFusion/Parquet processes queries by column and query plan; prioritize commonly filtered tags in first-write column order, keep schemas narrow/uniform, use `WHERE` and `DATE_BIN`/`GROUP BY` judiciously, and verify with `EXPLAIN ANALYZE`.

Aggregations must align with metric semantics. `mean` fits average load, `max`/`last` fit certain gauges, `sum` fits incremental quantities, and cumulative counters require delta/rate handling. Selecting appropriate time windows and group dimensions reduces CPU, memory, and returned row counts while keeping dashboards accurate.

## Official InfluxData References

1. InfluxDB OSS v2 — Optimize Flux queries, pushdowns, filter expressions, window sizes, heavy functions, and profiler: https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/
2. InfluxDB OSS v2 — Storage engine, TSM, WAL, cache, and TSI series index: https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/
3. InfluxDB OSS v2 — Schema design, tag indexing, field/tag choice, and cardinality: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/
4. InfluxDB OSS v2 — Resolve high series cardinality: https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/
5. InfluxDB 3 Core — Schema design recommendations, column order, wide/sparse schemas, and tag cardinality: https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/
6. InfluxDB 3 Core — SQL WHERE clause, filter fields/tags/time: https://docs.influxdata.com/influxdb3/core/reference/sql/where/
7. InfluxDB 3 Core — Aggregate data with SQL, GROUP BY, selectors, and DATE_BIN: https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/
8. InfluxDB 3 Core — SQL GROUP BY: https://docs.influxdata.com/influxdb3/core/reference/sql/group-by/
9. InfluxDB 3 Core — DATE_BIN time function: https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/
10. InfluxDB 3 Core — EXPLAIN and EXPLAIN ANALYZE: https://docs.influxdata.com/influxdb3/core/reference/sql/explain/
11. InfluxDB 3 Enterprise — Schema design recommendations: https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/schema-design/
