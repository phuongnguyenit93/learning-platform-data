# Cost of Pivots, Joins, Sorting, and Multi-Series Queries

> **Chapter:** Performance Optimization  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Analyzing CPU, memory, I/O, and intermediate data costs when transforming time-series data via pivots, joins, sorts, and multi-series queries. Examples distinguish InfluxDB 1.x/2.x using InfluxQL or Flux from InfluxDB 3 using SQL; the focus is reducing row counts, column counts, group counts, and in-memory working data.
> **Version Scope of Examples:** InfluxQL illustrates TSM 1.x/2.x queries; Flux illustrates InfluxDB 2.x (verify the Flux version bundled with your server); SQL and DataFusion plans illustrate InfluxDB 3 Core.

## 1. Why Do These Four Operations Easily Slow Down Queries?

Time-series data is typically stored in long format: each measurement point has a timestamp, tag set, field key, and field value. This structure suits ingest and storage, yet dashboards or multi-metric calculations sometimes require wide format, combining data from multiple measurements/tables, or sorting results by time.

Four operations commonly appear in such queries:

- **Pivot:** turns distinct values in one column into multiple columns. The output table can widen rapidly with the number of pivoted fields or dimensions.
- **Join:** combines rows from two datasets on shared keys. Insufficiently tight keys can match one row against many rows on the other side, inflating output row count.
- **Sort:** orders rows by one or more columns. Sorting large datasets consumes CPU and often requires buffering or processing many rows before returning results.
- **Multi-series queries:** expand scope from one host or sensor to hundreds/thousands of tag sets. Series, tables, iterators, windows, and intermediate results all multiply.

These operations are not inherently bad. Pivot helps combine multiple fields sharing timestamps; join is necessary when two sources have different schemas; sort is necessary when deterministic order is required. Problems arise when they execute too early, over overly broad data ranges, or with inappropriate grouping keys.

A query can be viewed as a chain of intermediate datasets:

~~~text
Data source
    |
    v
Time + tag + measurement/table filters
    |
    v
Select required fields/columns
    |
    v
Aggregate or downsample (where appropriate)
    |
    +----> Pivot / Join
                |
                v
              Sort
                |
                v
          Returned results
~~~

Actual execution order depends on each version's query planner and pushdown capabilities. This diagram expresses the principle of shrinking input data before running resource-intensive transformations.

## 2. Cost Model to Observe

### 2.1. Four Directly Influential Quantities

| Quantity | Question to answer | Sign of an expensive query |
|---|---|---|
| Input row count | How many points/rows does the query read? | Long time range, unselective filters |
| Group/series count | How many tag sets or group keys exist? | Many hosts/devices/regions queried together |
| Intermediate data size | How many rows and columns remain after pivot/join? | Row multiplication, wide tables, unused columns |
| Ordering cost | How many rows must be sorted? | Sorting many rows before aggregating or limiting |

A query may read relatively few points yet still consume substantial memory if pivot produces a very wide table. Conversely, a query with a small final output can still be slow if a join matches two large datasets before discarding most rows.

### 2.2. Estimating Multi-Series Fan-Out

Suppose a system has 2,000 devices, each sending a metric every second. Querying one hour of raw data may read roughly:

\[
2,000 \times 3,600 = 7,200,000 \text{ points}
\]

If the query creates 1-minute buckets, the ideal aggregated row count drops to roughly:

\[
2,000 \times 60 = 120,000 \text{ rows}
\]

This estimate assumes one metric and one point per second; actual counts depend on field count, tag sets, ingest cadence, and missing data. Even so, the math shows how downsampling prior to pivot/join dramatically shrinks intermediate data.

### 2.3. Cost Differences Between TSM and InfluxDB 3

- **InfluxDB 1.x and 2.x using TSM:** series are identified by measurement and tag set. Tags are indexed, whereas field values are not indexed the same way tags are. Multi-series queries can require many series iterators and read numerous TSM blocks. In InfluxQL, `EXPLAIN` reveals the shards, series, files, and blocks involved.
- **InfluxDB 2.x using Flux:** results are structured into tables by group key. Many group keys produce many tables; pivots/joins/sorts and non-pushdown functions can force data into the Flux runtime's memory.
- **InfluxDB 3:** data is organized by database/table and stored columnar on Parquet. Time/tag filters and column projection can reduce files/columns read. The SQL planner can optimize join order and execution, yet `ORDER BY` on large datasets and querying many string values remain costly.

Do not carry a metric from TSM directly over to InfluxDB 3. Series count, table count, row count, and Parquet file count are distinct signals; use the diagnostic tools for the exact engine.

## 3. Pivot: Reshaping Long Data into Wide Tables

### 3.1. What Does Pivot Do?

Example long-format data:

| _time | host | _field | _value |
|---|---|---|---:|
| 10:00 | edge-01 | cpu_pct | 42 |
| 10:00 | edge-01 | mem_pct | 71 |
| 10:01 | edge-01 | cpu_pct | 45 |
| 10:01 | edge-01 | mem_pct | 72 |

After pivoting on `_field`, wide-format output:

| _time | host | cpu_pct | mem_pct |
|---|---|---:|---:|
| 10:00 | edge-01 | 42 | 71 |
| 10:01 | edge-01 | 45 | 72 |

Pivot is convenient when comparing multiple fields at the same timestamp. However, every distinct value of `columnKey` can spawn a new column. If `columnKey` is a dimension with thousands of values, the output table can become extremely wide.

### 3.2. Factors Governing Pivot Cost

In Flux, `pivot()` takes three critical parameters:

- `rowKey`: defines logical rows in the pivoted table.
- `columnKey`: which values become new column names.
- `valueColumn`: column holding values placed into wide-table cells.

Cost typically grows with:

1. Number of input rows evaluated.
2. Number of `rowKey` combinations created.
3. Number of distinct `columnKey` values.
4. Number of group keys/tables processed.
5. Size of values and number of retained columns.

Pivoting with `columnKey: ["_field"]` across a few stable fields is far more manageable than pivoting on `device_id`, `request_id`, or a tag with tens of thousands of values.

An important correctness point: if multiple input rows map to the same `rowKey` and `columnKey` pair, Flux pivot takes the last value encountered for that cell. If that is not desired, aggregate or deduplicate prior to pivoting.

### 3.3. Do Not Pivot Before Filtering

Inefficient queries often start with a broad time range, pull multiple measurements/fields, pivot, and only then filter host or field. The runtime ends up constructing wide tables for data that will ultimately be discarded.

Filter time range, measurement, field, and tags before pivoting:

~~~flux
from(bucket: "infra")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "host" and
        r.host == "edge-01" and
        (r._field == "cpu_pct" or r._field == "mem_pct")
    )
    |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
    |> pivot(
        rowKey: ["_time", "host"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
~~~

This query narrows down to one host, two fields, and per-minute aggregated data before converting to wide format. If a dashboard needs multiple hosts, remove the host filter while keeping `host` in `rowKey` or the group key so data across machines does not merge.

### 3.4. Choosing a `rowKey` Sufficient to Identify Series

If `rowKey` only includes `_time` while input contains multiple hosts, data from different hosts can land in the same logical row within a table. While group keys isolating each host can keep tables separate, explicitly ungrouping before pivoting without `host` in `rowKey` loses series identity.

Safe example when keeping each host and region separate:

~~~flux
data
    |> group(columns: ["region", "host"])
    |> pivot(
        rowKey: ["_time", "region", "host"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
~~~

Rule: every dimension that must remain distinct in the output must appear in the group key or `rowKey`. Never omit identifying tags just to trim column count if doing so merges devices incorrectly.

### 3.5. Constraining Table Width

Before pivoting:

- Keep only fields required for calculations or panels.
- Choose a `columnKey` with a small, bounded set of values.
- Aggregate duplicate points sharing timestamps if business logic permits.
- Keep necessary identifying tags in `rowKey`/group key.
- Never pivot random IDs or nearly unique dimensions.
- If thousands of columns would result, consider keeping long format and letting visualization/grouping handle it instead of forcing a wide table in the query.

Pivot does not reduce information volume; it rearranges layout. Wide format can be convenient for consumers yet consume more memory than long format.

## 4. When to Use `union` + `pivot` Instead of `join` in Flux

### 4.1. Two Fields from the Same Data Source Rarely Need a Join

If CPU and memory are two fields in the same measurement/bucket, they share the same source and often share timestamps/tag sets. A simpler approach is filtering both fields in a single stream, aggregating, and pivoting:

~~~flux
from(bucket: "infra")
    |> range(start: -2h)
    |> filter(fn: (r) =>
        r._measurement == "host" and
        r.host == "edge-01" and
        (r._field == "cpu_pct" or r._field == "mem_pct")
    )
    |> aggregateWindow(every: 1m, fn: mean)
    |> pivot(
        rowKey: ["_time", "host"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
~~~

This avoids creating two independent streams and matching pairs of rows. It also eliminates the risk of incompatible group keys between two streams.

### 4.2. Two Streams from the Same Source: `union` Then `pivot`

If two query branches are defined separately, `union()` can combine the streams before pivoting:

~~~flux
cpu =
    from(bucket: "infra")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "host" and
            r._field == "cpu_pct"
        )
        |> keep(columns: ["_time", "host", "_field", "_value"])

mem =
    from(bucket: "infra")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "host" and
            r._field == "mem_pct"
        )
        |> keep(columns: ["_time", "host", "_field", "_value"])

union(tables: [cpu, mem])
    |> group(columns: ["host"])
    |> pivot(
        rowKey: ["_time", "host"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> sort(columns: ["_time"])
~~~

`union()` concatenates rows from both streams; `pivot()` aligns fields by `_time` and `host`. For two datasets sharing a schema, Flux documentation recommends `union()` + `pivot()` because it is generally more efficient than the join package.

Retain `_time`, identifying tags, `_field`, and `_value` in both branches. If stream group keys differ, normalize them with `group()` before pivoting. Do not drop `host` if outputs must separate machines.

## 5. Join: Cost of Combining Two Datasets

### 5.1. Joins Generate New Rows by Matching Keys

Unlike `union`, `join` pairs rows from two sides based on a predicate. Suppose each host has 60 CPU points and 60 memory points in one hour:

- Joining on `host` alone: every CPU row can match every memory row for the same host.
- Joining on `host` and timestamp: each point matches only the point for the same host and timestamp (if timestamps align).
- Joining after aggregating into identical windows: far fewer rows need matching.

If a key has `m` rows on the left and `n` rows on the right, joining on that key can produce up to `m × n` pairs. This is why joining solely on `host` often explodes output when each host has many timestamps.

### 5.2. Choosing Complete Join Keys

For time-series data, keys typically include:

- Timestamp, or timestamp normalized to a shared window.
- Identifying object tag, such as `host`, `device`, or `site`.
- Additional dimensions if series must remain separated.

Never join solely on `host` when both sides contain multiple points per host. If two metrics have different sampling intervals, raw timestamps may not align. Aggregate both into common time windows before joining, or use time-alignment semantics appropriate to business needs.

An inner join drops rows lacking a match on the other side. A left join keeps all left-side rows and returns null for right-side columns when unmatched. Choose join type based on data semantics, not merely because one type produces fewer rows.

### 5.3. Flux Joins Require Compatible Group Keys

In Flux, the join package pairs tables sharing matching group key instances. Two streams sharing join columns yet having different group keys may fail to match or produce unexpected results. Normalize group keys prior to joining.

Example combining two different sources already aggregated to identical 1-minute windows and hosts:

~~~flux
import "join"

cpu =
    from(bucket: "infra")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "host_cpu" and
            r._field == "usage_pct"
        )
        |> aggregateWindow(every: 1m, fn: mean)
        |> keep(columns: ["_time", "host", "_value"])
        |> rename(columns: {_value: "cpu_pct"})
        |> group(columns: ["host"])

mem =
    from(bucket: "infra")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "host_memory" and
            r._field == "used_pct"
        )
        |> aggregateWindow(every: 1m, fn: mean)
        |> keep(columns: ["_time", "host", "_value"])
        |> rename(columns: {_value: "mem_pct"})
        |> group(columns: ["host"])

join.inner(
    left: cpu,
    right: mem,
    on: (l, r) => l.host == r.host and l._time == r._time,
    as: (l, r) => ({l with mem_pct: r.mem_pct})
)
    |> sort(columns: ["_time"])
~~~

Both streams group by `host`; the join condition includes both `host` and `_time`. Unneeded columns are dropped before joining. Aggregating into identical 1-minute buckets shrinks row count and aligns timestamps.

The legacy `join()` function in the `universe` package was deprecated when Flux introduced the `join` package API at 0.172.0; functions such as `join.inner()` and `join.left()` are the syntax to use in Flux versions supporting them. Older Flux releases may only have legacy `join()`. Verify the Flux version bundled with your InfluxDB server before using the newer syntax; do not copy examples across Flux versions without checking compatibility.

### 5.4. When Is a Join Truly Needed?

Use a join when two streams have different schemas or come from separate data sources and must be combined into one logical row. Examples:

- CPU metrics in one bucket and memory metrics in another bucket.
- Sensor telemetry joined with calibration tables or device metadata.
- Time-series values joined with shift schedules or event states.

If two datasets share the same source and schema and differ only by field, try a multi-field query or `union` + `pivot` first. Joins are more general but carry stricter matching rules, group-key requirements, and row-multiplication risks.

## 6. InfluxDB 3 SQL: Joins and Sorting

### 6.1. SQL Supports `JOIN` Across Tables

InfluxDB 3 Core uses SQL powered by Apache Arrow DataFusion and supports `INNER`, `LEFT`, `RIGHT`, and `FULL OUTER JOIN`. SQL is convenient for combining distinct measurements/tables, yet joins still require proper keys and bounded inputs.

Example combining CPU and memory by host and minute:

~~~sql
WITH cpu AS (
    SELECT
        date_bin(INTERVAL '1 minute', time) AS bucket,
        host,
        avg(cpu_pct) AS cpu_pct
    FROM host_cpu
    WHERE time >= now() - INTERVAL '1 hour'
    GROUP BY 1, 2
),
memory AS (
    SELECT
        date_bin(INTERVAL '1 minute', time) AS bucket,
        host,
        avg(mem_pct) AS mem_pct
    FROM host_memory
    WHERE time >= now() - INTERVAL '1 hour'
    GROUP BY 1, 2
)
SELECT
    c.bucket AS time,
    c.host,
    c.cpu_pct,
    m.mem_pct
FROM cpu AS c
INNER JOIN memory AS m
    ON c.bucket = m.bucket
    AND c.host = m.host
ORDER BY time, host;
~~~

Each CTE bounds its time range and aggregates to one row per host per minute prior to joining. This is typically far cheaper than joining two raw point sets.

If you want to preserve hosts having CPU data even when memory is missing for a minute, use `LEFT JOIN` and expect `mem_pct` may be null. Do not replace null with 0 if that misrepresents the measurement.

### 6.2. Avoiding Unintended Many-to-Many Joins

Example to avoid:

~~~sql
SELECT
    c.time,
    c.host,
    c.cpu_pct,
    m.mem_pct
FROM host_cpu AS c
JOIN host_memory AS m
    ON c.host = m.host
WHERE c.time >= now() - INTERVAL '1 hour'
  AND m.time >= now() - INTERVAL '1 hour';
~~~

If each host has many CPU and memory points in an hour, every CPU point for that host can match every memory point for the same host. Results can balloon to the product of both sides' row counts. Moreover, the query fails to establish meaningful timestamp pairs.

Fix it by aggregating into identical time bins and joining on both `bucket` and `host`, as shown in section 6.1. If the goal is merely computing independent CPU and memory averages, query and aggregate each table separately and return two results without joining.

### 6.3. Project Required Columns Before Joining

Avoid `SELECT *` when only a few columns are needed. Every extra column increases data read, passed between operators, and serialized to the client. For telemetry tables with many tags/fields, select precisely:

- Timestamp or bucket.
- Tags used for series identity/joining.
- Fields needed for computation or display.

Inside CTEs, use explicit projection keeping only join keys and required metrics. This is especially valuable when tables have many tags or wide schemas.

### 6.4. Predicate Pushdown and Time Bounds

Place time and tag conditions inside each CTE branch before joining. InfluxDB 3 stores data in Parquet; `WHERE` filters on time ranges and tags help cut accessed files/rows. Filtering only in the outer query after a join can force the engine to process more intermediate data, depending on how the optimizer pushes predicates down.

Inspect physical plans rather than assuming every predicate pushes down. While the query planner may reorder operators, queries with explicit time bounds and narrow projections remain easier to optimize and read.

## 7. Sort: Only Sort When Order Matters

### 7.1. Sorting Is Real Processing Work

Sorting requires the engine to compare keys and reorganize rows. On large result sets, sorting consumes CPU and memory; a query can be fast without `ORDER BY` yet noticeably slower when forced to sort the full output.

Before adding a sort, check:

- Does the consumer genuinely need global order, or only per-series grouping?
- Does the query already return data in an acceptable time order?
- Can aggregation shrink row count before sorting?
- Can `LIMIT` cap output rows without breaking correctness?
- Are we sorting long string columns or unnecessary dimensions?

Do not remove sorting if an API contract mandates deterministic ordering. Instead, shrink the dataset before sorting.

### 7.2. Flux Sort After `group`/`pivot`

In Flux, `group()` can alter table partitioning and does not guarantee row ordering. If a pipeline needs time ordering after regrouping or pivoting, place `sort()` after transformations:

~~~flux
from(bucket: "infra")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "host" and
        r._field == "cpu_pct"
    )
    |> aggregateWindow(every: 1m, fn: mean)
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
~~~

Never place `sort()` before filters or aggregations that discard most rows. Sorting after shrinking row count is usually much cheaper.

In InfluxDB OSS 2.10, Flux optimization docs list `sort() |> limit()` among pushdown-eligible combinations. This depends on query shape and version; verify with the profiler instead of assuming every sort pushes down to storage.

### 7.3. SQL `ORDER BY` and `LIMIT`

In SQL, `ORDER BY` defines global result order. Example fetching the 100 newest points:

~~~sql
SELECT time, host, cpu_pct
FROM host_cpu
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY time DESC
LIMIT 100;
~~~

This query serves a different purpose than sorting an entire 24 hours ascending and returning all rows. When only the newest 100 points are needed, state that explicitly via `ORDER BY time DESC LIMIT 100`.

If a query needs the full timeline for charting, reduce resolution via aggregate/window before ordering. Avoid sorting millions of raw points when a chart renders only hundreds or thousands.

### 7.4. Do Not Confuse Per-Series Order with Global Order

A multi-series query may be time-ordered within each series without guaranteeing a single global order across all series. If a client needs a merged single timeline, specify explicit sort keys such as `_time` then `host`.

In Flux, sorting normally runs per table. Achieving global order across multiple hosts requires ungrouping into one table before sorting, which can funnel large volumes into a single stream. Only do this when the consumer genuinely requires it.

## 8. Multi-Series Queries: The Cost of Fan-Out

### 8.1. A Series in TSM Is Not the Same as a Table in Flux

In InfluxDB 1.x/2.x TSM, a series is tied to measurement and tag set. For instance, `host=web-01,region=ap-southeast-1` is a distinct series from `host=web-02,region=ap-southeast-1`.

In Flux, tags typically belong to the group key, so many tag combinations produce many tables. Every operator may have to process many tables; higher series/table counts raise management overhead and output volume.

In InfluxDB 3, tables contain tag/field columns and the query engine runs on columnar Parquet. Do not equate table counts with TSM series counts. Still, querying many tag values and returning many rows increases scanning, compute, sorting, and response size.

### 8.2. Tag Filters and Field Filters Have Different Costs in TSM

In InfluxDB 1.x/2.x TSM, tag values are indexed whereas field values are not indexed similarly. A selective tag predicate narrows series before reading field values.

Example:

~~~sql
SELECT mean("cpu_pct")
FROM "host"
WHERE time >= now() - 1h
  AND "region" = 'ap-southeast-1'
GROUP BY time(1m), "host";
~~~

The `region` predicate is a tag filter. If `region` were stored as a field, the engine could end up examining far more data to filter on field values. Schemas should keep dimensions frequently used for filtering/grouping in appropriate tags while avoiding uncontrolled tag cardinality.

### 8.3. Do Not Query Every Series When Only One Group Is Needed

Ways to narrow fan-out:

- Bound time range.
- Filter selective tags such as `region`, `site`, `host`, or `device`.
- Select only required fields.
- Aggregate into windows matching the objective.
- Split dashboards into overview and drill-down views.
- Avoid querying tags with tens of thousands of values unnecessarily.
- Avoid returning raw points to low-resolution dashboards.

If a query truly needs all hosts, multi-series queries remain valid; pick windows and fields so total returned rows suit the client and visualization.

### 8.4. Window Count Multiplied by Series Count

An `aggregateWindow(every: 1m)` query over 5,000 hosts across 24 hours can produce roughly:

\[
5,000 \times 1,440 = 7,200,000 \text{ rows}
\]

If the dashboard only needs 15-minute trends:

\[
5,000 \times 96 = 480,000 \text{ rows}
\]

If viewers only need site-level overviews, aggregating by site reduces group count further. Base resolution on the question being answered, not merely raw data cadence.

## 9. Writing Multi-Series Queries by Generation

### 9.1. InfluxQL: `GROUP BY` Time and Tags

InfluxQL in InfluxDB 1.x/2.x can return multiple series via `GROUP BY time()` and tags:

~~~sql
SELECT mean("cpu_pct")
FROM "host"
WHERE time >= now() - 1h
  AND "region" = 'ap-southeast-1'
GROUP BY time(1m), "host"
fill(null);
~~~

Each `host` value forms a series group in the output. `GROUP BY` is not a join; InfluxQL does not support SQL-style `JOIN` across measurements. Combining two measurements in InfluxDB 1.x/2.x typically requires Flux or application-tier joining.

Do not add tags to `GROUP BY` merely for extra labels if the consumer does not need that dimension. Every extra dimension subdivides groups further and increases output series count.

### 9.2. Flux: Managing Group Keys Intentionally

Example querying CPU by host:

~~~flux
from(bucket: "infra")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "host" and
        r._field == "cpu_pct" and
        r.region == "ap-southeast-1"
    )
    |> aggregateWindow(every: 1m, fn: mean)
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
~~~

`group(columns: ["host"])` keeps each host as one table. To separate further by region, include `region` in the group key. If host separation is unnecessary, regrouping allows shared aggregation, provided the aggregated meaning is well-defined.

Avoid calling `group()` with an empty column list accidentally. It collapses all tables into one group and can mix series into the same calculation.

### 9.3. InfluxDB 3 SQL: Filtering, Aggregating, and Grouping

Example SQL across multiple hosts:

~~~sql
SELECT
    date_bin(INTERVAL '1 minute', time) AS minute,
    host,
    avg(cpu_pct) AS avg_cpu_pct
FROM host
WHERE time >= now() - INTERVAL '1 hour'
  AND region = 'ap-southeast-1'
GROUP BY 1, host
ORDER BY 1, host;
~~~

The query reads one time range, one tag filter, one field, and one grouping dimension. Adding `device`, `process`, or `container_id` to `GROUP BY` can multiply group counts substantially. Add dimensions only when users genuinely need that drill-down level.

In InfluxDB 3 Core, schema design docs recommend ordering tags by query priority on the first write to a table. Columns appearing earlier in the layout can be filtered/accessed faster. This is an InfluxDB 3 storage property, not a rule transferable directly to TSM 1.x/2.x.

## 10. Measuring and Diagnosing Query Cost

### 10.1. InfluxDB 1.x/2.x InfluxQL: `EXPLAIN`

InfluxQL `EXPLAIN` displays query plan details. In TSM, useful metrics include shard count, series count, cached values, files, blocks, and block sizes.

~~~sql
EXPLAIN
SELECT mean("cpu_pct")
FROM "host"
WHERE time >= now() - 1h
  AND "region" = 'ap-southeast-1'
GROUP BY time(1m), "host";
~~~

If series or block counts are very high, review time range, tag filters, and `GROUP BY`. InfluxQL does not support `JOIN`; if joins are required, choose Flux or an appropriate layer.

### 10.2. InfluxDB 2.x Flux: Profiler

The Flux profiler records statistics for the whole query and individual operators:

~~~flux
import "profiler"

option profiler.enabledProfilers = ["query", "operator"]

from(bucket: "infra")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "host" and
        r._field == "cpu_pct"
    )
    |> aggregateWindow(every: 1m, fn: mean)
    |> group(columns: ["host"])
    |> sort(columns: ["_time"])
~~~

Use the profiler to pinpoint costly operators and compare queries before/after changes. A slow pivot/join step often signals overly broad inputs or mismatched group keys.

Flux documentation recommends starting with pushdown operations like `range()`, `filter()`, and supported combinations. Once a non-pushdown function runs, Flux may pull data into memory and continue processing in the runtime. Pushdown lists vary by InfluxDB/Flux version; verify against your deployed version.

### 10.3. InfluxDB 3 SQL: `EXPLAIN` and `EXPLAIN ANALYZE`

`EXPLAIN` shows the logical and physical plans DataFusion uses to execute a query. `EXPLAIN ANALYZE` executes the query and appends runtime metrics, output row counts, and operator timings.

~~~sql
EXPLAIN ANALYZE
SELECT
    date_bin(INTERVAL '1 minute', time) AS minute,
    host,
    avg(cpu_pct) AS avg_cpu_pct
FROM host
WHERE time >= now() - INTERVAL '1 hour'
  AND region = 'ap-southeast-1'
GROUP BY 1, host
ORDER BY 1, host;
~~~

When reading plans, inspect:

- Table scans and projection: does the engine read only needed columns?
- Filters: are time-range/tag predicates positioned close to the scan?
- Aggregates: do they shrink row counts before sorts/joins?
- Joins: do either branch scan too widely or multiply rows?
- Sorts: how many rows enter the sort, and is data re-sorted?
- Output rows: is the result larger than expected due to series or join keys?

If the plan shows many Parquet files read, narrow `WHERE` or review partitioning/layout. If output rows jump unexpectedly after a join, verify join key uniqueness.

### 10.4. Comparing Before and After Under Identical Conditions

A meaningful measurement holds constant:

- Time range.
- Tag filters.
- Returned fields/columns.
- Aggregate resolution.
- Selected series count.
- Equivalent environment and system load.

Record execution time, rows scanned/produced if available, peak memory, CPU, and output size. Change one variable at a time—such as pivoting before vs. after aggregation, joining on `host` vs. `host+time`, or sorting before vs. after filtering. Verify correctness before declaring the new query better.

## 11. Optimization Patterns and Anti-Patterns

| Poor pattern | Problem | Preferred pattern |
|---|---|---|
| Pivot before filter | Creates columns/rows for data later discarded | Filter time, measurement, field, and tags first |
| Pivot on nearly unique ID | Extremely wide table | Pivot on a finite set of field keys |
| Pivot/join when data differs only by field | No general join needed | Single multi-field stream or `union` + `pivot` |
| Join on `host` alone | Cross-matches many points per host | Join on `host` and time bucket |
| Join two raw point streams | Huge intermediate row counts | Aggregate each branch before joining |
| Flux join with mismatched group keys | No matching table pairs | Normalize group keys before joining |
| Sort before aggregate/filter | Sorts many rows soon discarded | Reduce rows before sorting |
| `SELECT *` in SQL | Reads/serializes unneeded columns | Project exact needed columns |
| Query all hosts and all fields | Large fan-out | Filter tags and select specific fields |
| `GROUP BY` extra unused tags | Inflates group count | Group only by dimensions displayed |
| Unintended empty Flux `group()` | Mixes series into one table | Preserve group keys or specify `columns` explicitly |
| Return raw points to overview charts | Far more data than display resolution | Aggregate/downsample to suitable intervals |

## 12. Practice Lab: Combining CPU and Memory Across Multiple Hosts

### 12.1. Scenario and Requirements

A cluster has 1,000 hosts. CPU and memory are written to two separate measurements/tables, each host sending one sample every 10 seconds. A dashboard must display per-minute average CPU and memory over 6 hours.

Querying raw data gives each metric roughly:

\[
1,000 \times 6 \times 60 \times 6 = 2,160,000 \text{ points}
\]

Both metrics total roughly 4.32 million input points before combining. After 1-minute aggregation, each metric shrinks to roughly:

\[
1,000 \times 6 \times 60 = 360,000 \text{ rows}
\]

Both branches are reduced prior to joining. Joining on `host` alone could multiply pairs per host. Joining on `host` and minute bucket creates at most one pair per host/minute once data is aggregated uniquely.

### 12.2. Flux: Aggregate Then Join

~~~flux
import "join"

cpu =
    from(bucket: "infra")
        |> range(start: -6h)
        |> filter(fn: (r) =>
            r._measurement == "host_cpu" and
            r._field == "usage_pct"
        )
        |> aggregateWindow(every: 1m, fn: mean)
        |> keep(columns: ["_time", "host", "_value"])
        |> rename(columns: {_value: "cpu_pct"})
        |> group(columns: ["host"])

mem =
    from(bucket: "infra")
        |> range(start: -6h)
        |> filter(fn: (r) =>
            r._measurement == "host_memory" and
            r._field == "used_pct"
        )
        |> aggregateWindow(every: 1m, fn: mean)
        |> keep(columns: ["_time", "host", "_value"])
        |> rename(columns: {_value: "mem_pct"})
        |> group(columns: ["host"])

join.inner(
    left: cpu,
    right: mem,
    on: (l, r) => l.host == r.host and l._time == r._time,
    as: (l, r) => ({l with mem_pct: r.mem_pct})
)
    |> sort(columns: ["_time"])
~~~

Check row counts after aggregation and after joining. If post-join rows far exceed `hosts × minutes`, check for duplicate keys, tag sets, and timestamps.

### 12.3. InfluxDB 3 SQL: CTE and Join

~~~sql
WITH cpu AS (
    SELECT
        date_bin(INTERVAL '1 minute', time) AS bucket,
        host,
        avg(usage_pct) AS cpu_pct
    FROM host_cpu
    WHERE time >= now() - INTERVAL '6 hours'
    GROUP BY 1, 2
),
memory AS (
    SELECT
        date_bin(INTERVAL '1 minute', time) AS bucket,
        host,
        avg(used_pct) AS mem_pct
    FROM host_memory
    WHERE time >= now() - INTERVAL '6 hours'
    GROUP BY 1, 2
)
SELECT
    c.bucket AS time,
    c.host,
    c.cpu_pct,
    m.mem_pct
FROM cpu AS c
INNER JOIN memory AS m
    ON c.bucket = m.bucket
    AND c.host = m.host
ORDER BY time, host;
~~~

Use `EXPLAIN ANALYZE` to confirm the engine actually aggregates each branch before joining and check intermediate row counts. Do not assume CTEs are always materialized; DataFusion may inline or optimize CTEs. Confirm the physical plan features sensible filters/projections/aggregates and the join does not inflate rows unexpectedly.

### 12.4. Comparing Against a Single-Metric Query

If a dashboard only needs CPU, do not query memory and join merely to share a panel. Querying one table, one field, and one time range is far simpler:

~~~sql
SELECT
    date_bin(INTERVAL '1 minute', time) AS minute,
    host,
    avg(usage_pct) AS avg_cpu_pct
FROM host_cpu
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, host
ORDER BY 1, host;
~~~

Every join needs a business justification. Do not combine metrics merely because they share a `host` tag.

## 13. Query Review Checklist

### Pivot

- [ ] Time range, measurement/table, field, and tags filtered before pivoting.
- [ ] `columnKey` has a small, stable set of distinct values.
- [ ] `rowKey` preserves full series identity.
- [ ] Checked for duplicate rows sharing the same row/column pair.
- [ ] Aggregated or deduplicated before pivoting where necessary.
- [ ] Retained only required columns.

### Join

- [ ] Join is genuinely required; `union` + `pivot` considered for same source/schema.
- [ ] Both sides have compatible group keys (Flux).
- [ ] Join keys include timestamp/bucket and identifying dimensions.
- [ ] Verified key uniqueness on each side.
- [ ] Both branches filtered and aggregated before joining where appropriate.
- [ ] Join type (`inner`/`left`/`right`/`full`) matches data semantics.
- [ ] Measured row counts before and after joining.

### Sort

- [ ] Result order is genuinely required.
- [ ] Filtered, projected, and aggregated before sorting.
- [ ] Not sorting raw points when only downsampled results are needed.
- [ ] `LIMIT` applied when business logic only requires a subset.
- [ ] Verified sorting after `group`/`pivot` and global order vs. per-table order.

### Multi-Series

- [ ] Time range and tag filters are sufficiently selective.
- [ ] Only needed fields/columns queried.
- [ ] Series/table/group key counts match the question.
- [ ] Window duration matches display resolution.
- [ ] Avoided `GROUP BY` on high-cardinality dimensions unless necessary.
- [ ] Measured using version-appropriate tools: InfluxQL `EXPLAIN`, Flux profiler, or SQL `EXPLAIN ANALYZE`.

## 14. Exercises and Solutions

### Exercise 1 — Does Pivot Always Reduce Row Count?

A table has 10,000 long-format rows with two fields per timestamp. Pivoting by field may reduce row count, but does it eliminate cost?

**Answer:** No. Pivoting generally shrinks rows by collapsing fields into the same row, yet adds columns and must process `rowKey`/`columnKey` combinations. Memory cost and table width can still grow.

### Exercise 2 — Choosing `columnKey`

A query pivots across 20 field keys vs. 50,000 request IDs. Which choice is safer?

**Answer:** Pivoting on finite field keys keeps width manageable. Nearly unique request IDs produce an extremely wide table and are unsuitable as `columnKey`.

### Exercise 3 — Joining on Host

Each host has 60 CPU points and 60 memory points. How many pairs can joining solely on `host` create for one host?

**Answer:** Up to 60 × 60 = 3,600 pairs. Join on `host` and timestamp or normalized bucket to align corresponding samples properly.

### Exercise 4 — Why Does a Flux Join Return Zero Rows?

Two streams share `host` and `time` columns yet have different group keys. What is the likely cause?

**Answer:** The `join` package pairs tables with matching group key instances. Use `group()` to normalize group keys across both streams before joining.

### Exercise 5 — Same Bucket, Two Fields

CPU and memory are two fields in the same measurement/bucket. Should you build two streams and join them?

**Answer:** Usually no. Query both fields in one stream and pivot; if already branched, consider `union` + `pivot`. Flux documentation recommends `union` + `pivot` for identical source/schema as it is generally more efficient than the `join` package.

### Exercise 6 — Sorting Before Filtering

A query sorts 5 million rows then filters down to 1,000 rows. How should the order change?

**Answer:** Move the filter before the sort to shrink rows requiring sorting. If aggregating/downsampling, perform that before sorting when semantics allow.

### Exercise 7 — Many Hosts and 1-Minute Windows

A query covers 4,000 hosts over 12 hours with 1-minute windows. Estimate the aggregated row count.

**Answer:** 4,000 × 12 × 60 = 2,880,000 rows for one metric if each host emits one row per window. Filter hosts or widen the window if the dashboard does not need that granularity.

### Exercise 8 — InfluxQL `JOIN`

Can you write `SELECT ... FROM cpu JOIN memory` in InfluxQL 1.x/2.x?

**Answer:** No. InfluxQL does not support SQL-style `JOIN` across measurements. Use Flux or join at the application layer; InfluxDB 3 SQL supports `JOIN`.

### Exercise 9 — Flux `group()` with No Arguments

A query calls `group()` and then computes a mean. Why might the output no longer have a separate mean per host?

**Answer:** `group()` with empty columns collapses tables into one group. To compute per-host means, preserve `host` in the group key or regroup by `host` before aggregating.

### Exercise 10 — `EXPLAIN ANALYZE`

An SQL query returns 500 rows yet takes many seconds. Is looking only at output rows enough to diagnose?

**Answer:** No. Use `EXPLAIN ANALYZE` to inspect the physical plan, intermediate row counts, and operator timings. The query may scan many Parquet files or join/sort huge datasets before returning 500 rows.

### Exercise 11 — Are CTEs Always Materialized?

Does using two CTEs that aggregate before joining guarantee the database writes CTE results to disk before joining?

**Answer:** No. The query optimizer may inline or transform CTEs. Inspect the physical plan to verify actual filtering, aggregation, and join execution.

### Exercise 12 — Sorting in Flux After `group`

After `group(columns: ["host"])`, a query needs time ordering within each table. What should you do?

**Answer:** Use `sort(columns: ["_time"])` after `group`. If global ordering across hosts is required, design explicit group/ungroup and sort steps while measuring cost.

### Self-Check Questions

1. **What data transformation does pivot perform?** From long to wide by turning `columnKey` values into columns.
2. **What are the three key parameters of Flux pivot?** `rowKey`, `columnKey`, and `valueColumn`.
3. **What makes a pivot grow wide quickly?** The number of distinct `columnKey` values.
4. **How does Flux pivot handle duplicate row/column pairs?** The last value encountered is used.
5. **Why filter before pivoting?** Reduces rows and columns requiring processing.
6. **When is `union` + `pivot` preferable to `join`?** When combining data from the same source and schema that differ only by field.
7. **On what basis does a join generate rows?** Shared key values satisfying the join predicate.
8. **When can joining on `host` become dangerous?** When each host has multiple rows on both sides.
9. **How many pairs can a key with `m` left rows and `n` right rows produce?** Up to `m × n`.
10. **What does the Flux join package require besides join columns?** Compatible group keys across input tables.
11. **Why aggregate before joining?** Shrinks row count and establishes matching granularity for pairing.
12. **How does an inner join handle unmatched rows?** Drops them from the result.
13. **How does a left join handle unmatched left rows?** Retains left rows and returns null for right-side columns.
14. **Does InfluxQL 1.x/2.x have `JOIN`?** No.
15. **Which SQL engine powers InfluxDB 3 SQL?** Apache Arrow DataFusion.
16. **Why can `SELECT *` be slow?** Reads, transfers, and serializes unnecessary columns.
17. **What cost does `ORDER BY` on many rows incur?** CPU and memory to sort the data.
18. **Does Flux `group()` guarantee row order?** No; sort if the pipeline needs ordering after regrouping.
19. **Does InfluxDB 2.10 list `sort |> limit` as pushdown-eligible?** Yes, for supported query shapes.
20. **What does InfluxDB 1.x/2.x TSM use to identify series?** Measurement and tag set.
21. **Why are tag filters generally more efficient than field filters in TSM?** Tag values are indexed; field values are not indexed similarly.
22. **What does a Flux group key govern?** How data is partitioned into tables and processed by group.
23. **Where do many series increase cost?** Iterator/table/group counts, intermediate rows, aggregations, and output size.
24. **Which storage format does InfluxDB 3 Core use for data?** Columnar Parquet.
25. **What does `EXPLAIN ANALYZE` in InfluxDB 3 show?** Logical/physical plans, runtime metrics, and operator output row counts.
26. **At what levels can the Flux profiler measure?** Overall query and individual operators.
27. **When is global sorting across multiple series needed?** When the consumer requires deterministic ordering across the entire result, not just within each table.
28. **Why keep `host` in `rowKey`/group key?** To avoid merging series from different hosts.
29. **Are CTEs guaranteed to materialize?** No; inspect the query plan to see how the optimizer executes them.
30. **What matters most when comparing two queries?** Identical semantics, execution time, rows/files scanned if available, intermediate/output rows, CPU, and memory.

## 15. Official References

- [InfluxDB OSS 2.x — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).
- [Flux — Pivot function](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/).
- [Flux — Join data](https://docs.influxdata.com/flux/v0/join-data/).
- [Flux — Join function and deprecation](https://docs.influxdata.com/flux/v0/stdlib/universe/join/).
- [Flux — Troubleshoot join operations](https://docs.influxdata.com/flux/v0/join-data/troubleshoot-joins/).
- [InfluxDB 1.x — InfluxQL reference](https://docs.influxdata.com/influxdb/v1/query_language/spec/).
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/).
- [InfluxDB 3 Core — EXPLAIN command](https://docs.influxdata.com/influxdb3/core/reference/sql/explain/).
- [InfluxDB 3 Core — Schema design recommendations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/).
- [InfluxDB Clustered — Optimize queries](https://docs.influxdata.com/influxdb3/clustered/query-data/troubleshoot-and-optimize/optimize-queries/).
- [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/query-data/).

**Key takeaway:** Pivots widen tables, joins can multiply rows, sorts process ordering, and multi-series queries increase fan-out. Bound time range/tags/fields before transforming, aggregate before joining, use `union` + `pivot` for same-source fields where appropriate, keep group keys/join keys complete, and sort only when necessary. Measure queries using Flux profiler, InfluxQL `EXPLAIN`, or SQL `EXPLAIN ANALYZE` on the exact InfluxDB generation.
