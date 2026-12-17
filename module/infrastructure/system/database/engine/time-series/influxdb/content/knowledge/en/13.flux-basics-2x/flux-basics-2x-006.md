# keep(), drop(), rename(), and Column Organization

> **Chapter:** Flux Basics (2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — master how time-series data is organized and queried for metrics, sensors, and events; understand tags, fields, timestamps, InfluxDB generations, Telegraf ingestion, retention, and operations.

## 1. From Raw Flux Data to a Usable Output Table

A Flux query typically returns a **stream of multiple tables**. Each table has columns such as `_time`, `_value`, `_field`, `_measurement`, and tag keys. Tables may also include metadata such as `_start` and `_stop`. After filtering and computing, an application might need only a few columns to plot charts, export CSV, or pass results to the next processing stage.

Three common schema-organizing functions:

- **`keep()`:** retains only the specified columns; drops all remaining columns.
- **`drop()`:** removes the specified columns; retains all other columns.
- **`rename()`:** renames columns in the output table.

These are **table-structure** transformations. They do not filter records by value like `filter()`, do not modify data stored in the bucket, and do not automatically reshape long data into wide form like `pivot()`. They standardize the output schema of a Flux pipeline.

```mermaid
flowchart TD
    A["from(bucket)"] --> B["range(start)"]
    B --> C["filter(fn: row predicate)"]
    C --> D["aggregate / transform"]
    D --> E{"Organize columns"}
    E --> F["keep(): retain needed columns"]
    E --> G["drop(): remove excess columns"]
    F --> H["rename(): rename columns"]
    G --> H
    H --> I["Result table for chart / API / export"]
```

In this lesson, examples use **InfluxDB 2.x with Flux**. Flux remains supported for InfluxDB 1.x (when enabled) and 2.x, though it is in maintenance mode; InfluxDB 3 does not officially support Flux. When migrating to InfluxDB 3, rewrite pipelines in SQL or InfluxQL rather than assuming Flux functions will run unchanged. <sup>[1]</sup>

## 2. Understanding Flux Tables and Group Keys Before Modifying Columns

Flux processes data as a stream of tables. Each table has:

- **Schema:** list of columns and data types.
- **Rows:** records sharing the same column structure.
- **Group key:** set of columns where every row in the table has identical values.

For InfluxDB data, the initial group key typically includes columns such as `_start`, `_stop`, `_field`, `_measurement`, and tag keys. For example, a table with group key:

```text
[_start, _stop, _field, _measurement, host]
```

This means every row in the table shares the same time interval, field, measurement, and host. A different host normally resides in a separate table.

Illustrative input table:

| _time | _start | _stop | _measurement | _field | host | _value |
| --- | --- | --- | --- | --- | --- | ---: |
| 10:00 | 09:00 | 10:00 | cpu | usage_system | app01 | 18.2 |
| 10:01 | 09:00 | 10:00 | cpu | usage_system | app01 | 19.1 |
| 10:02 | 09:00 | 10:00 | cpu | usage_system | app01 | 17.8 |

Every row in the table above shares `_start`, `_stop`, `_measurement`, `_field`, and `host`. If the pipeline removes `host` from the table, that column is also removed from the group key. Modifying the group key can alter table structure and how subsequent aggregations partition data.

### 2.1. Distinguishing Regular Columns from Group Key Columns

| Column | Typical Role | Can It Be in Group Key? |
| --- | --- | :---: |
| `_time` | Timestamp of the record | Possibly, depending on pipeline |
| `_value` | Field value | Usually no |
| `_field` | Field name | Usually in default group key |
| `_measurement` | Measurement name | Usually in default group key |
| Tag keys like `host`, `region` | Series classification dimensions | Usually in group key |
| `_start`, `_stop` | Range/window time bounds | Usually in group key |

Not every underscore-prefixed column is always a group key. Group keys depend on pipeline steps. You can inspect them with `keys()`; the `columns()` function lists columns currently present in each table.

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> keys()
```

`keys()` lists the column names currently in each table's group key. Run this check before/after `keep()`, `drop()`, or `rename()` whenever table counts or aggregation results change unexpectedly.

## 3. keep(): Retaining Only Required Columns

`keep()` returns a stream containing only columns listed in the `columns` parameter or selected by predicate function `fn`. Group key columns not retained are also removed from the group key.

### 3.1. Retaining by Column List

For example, keeping only timestamp, CPU value, and host name for charting:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> keep(columns: ["_time", "_value", "host"])
```

Before `keep()`, the table may contain `_start`, `_stop`, `_field`, `_measurement`, and multiple other tags. After `keep()`, only `_time`, `_value`, and `host` remain. If `host` was in the group key, it stays in the key; other key columns are dropped from the key.

The output cleanly maps to:

| _time | _value | host |
| --- | ---: | --- |
| 10:00 | 18.2 | app01 |
| 10:01 | 19.1 | app01 |
| 10:02 | 17.8 | app01 |

### 3.2. Retaining Columns by Predicate

When schemas have many dynamic columns, select by column name:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> keep(
      fn: (column) =>
        column == "_time" or
        column == "_value" or
        column == "host" or
        column == "region",
  )
```

Unlike `filter(fn: (r) => ...)`, the predicate in `keep(fn: ...)` receives a **column name** via variable `column`, not a record `r`. It returns `true` if the column should be kept and `false` if it should be dropped.

Regular expressions can also be used:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> keep(fn: (column) => column =~ /^_time$|^_value$|^host$/)
```

`columns` and `fn` are mutually exclusive alternatives; do not pass both in the same `keep()` call.

### 3.3. Note When keep Removes Group Keys

Suppose the initial group key is:

```text
[_start, _stop, _measurement, _field, host, region]
```

Query:

```flux
data
  |> keep(columns: ["_time", "_value", "host"])
```

After `keep()`, the group key retains only columns present in the keep list that were originally in the key:

```text
[host]
```

`_start`, `_stop`, `_measurement`, `_field`, and `region` are no longer in the table or the group key. This can remove distinguishing dimensions between tables in downstream steps. If you still need to distinguish by region or field, keep those columns.

### 3.4. When Is keep Appropriate?

- Preparing output tables for dashboards/APIs that need only a few columns.
- Stripping technical metadata unused downstream.
- Reducing columns transmitted to clients or written to files.
- Standardizing schemas prior to join or export.

Do not call `keep` too early if later steps still need `_field`, `_measurement`, tags, or time bounds. Keep required columns until aggregation/join/transformation completes, then narrow the schema.

## 4. drop(): Removing Unneeded Columns

`drop()` is the inverse of `keep()`: it removes specified columns and retains all others.

### 4.1. Dropping by List

For example, removing time-bound metadata and an unnecessary tag for display tables:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> drop(columns: ["_start", "_stop", "debug_source"])
```

The output keeps remaining columns such as `_time`, `_value`, `_field`, `_measurement`, `host`, and other unremoved tags.

### 4.2. Dropping by Predicate

To drop all columns prefixed with `debug_`:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> drop(fn: (column) => column =~ /^debug_/)
```

The predicate receives column names. For instance, it keeps other columns while removing `debug_payload`, `debug_trace_id`, and `debug_source` without listing each name explicitly.

`columns` and `fn` are likewise mutually exclusive parameters in `drop()`.

### 4.3. Dropped Columns May Belong to the Group Key

If `host` is a group key column and the query drops it:

```flux
data
  |> drop(columns: ["host"])
```

`host` disappears from the schema and group key. Tables no longer carry host information in their column structure. If resulting group keys become identical, Flux may merge tables; subsequent aggregations can therefore combine data from multiple hosts.

To compute a shared average across hosts, express that intent explicitly:

```flux
data
  |> drop(columns: ["host"])
  |> group(columns: [])
  |> mean()
  |> sort(columns: ["_time"])
```

`group(columns: [])` clears the entire group key and merges data into one table. `group()` does not guarantee row order, so call `sort(columns: ["_time"])` after grouping if chronological ordering is required.

If per-host statistics are still needed, do not drop `host` before aggregating. Keep `host` in the group key or group explicitly by `host`.

### 4.4. drop() Can Error When a Column Does Not Exist

If you call:

```flux
data
  |> drop(columns: ["debug_source"])
```

and a table lacks column `debug_source`, Flux can return an error. This easily happens when multiple measurements have heterogeneous schemas. With heterogeneous schemas, consider `drop(fn: (column) => ...)` so only columns actually present by name are matched, or normalize schemas first.

`keep()` behaves differently: modern Flux versions allow keeping a list containing nonexistent column names; if none of the named columns exist, the result can be an empty table. Always verify the output schema rather than treating a non-erroring query as proof that expected columns exist. <sup>[2], [3]</sup>

## 5. rename(): Renaming Columns in Results

`rename()` renames columns without changing column values. If a renamed column belongs to the group key, its corresponding name in the group key is updated as well.

### 5.1. Renaming via Mapping

The `columns` parameter is a record mapping old column names to new column names:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> rename(columns: {
      _value: "usage_system_pct",
      host: "node",
  })
```

After `rename()`:

| Column Name Before | Column Name After | Value |
| --- | --- | --- |
| `_time` | `_time` | Unchanged |
| `_value` | `usage_system_pct` | Unchanged |
| `host` | `node` | Unchanged |

If `host` is a group key column, the group key also changes from `host` to `node`. Tag values in the column remain `app01`, `app02`...; `rename` only changes column labels, not cell values.

### 5.2. Renaming with Function fn

When conditional naming rules are needed:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> rename(
      fn: (column) =>
        if column == "_value" then "metric_value" else column,
  )
```

The `fn` function receives a column name and returns the new name. When no rename is needed, return the current column name unchanged. This is useful when schemas vary by source or when standardizing a group of column names.

Example appending a suffix to every column:

```flux
data
  |> rename(fn: (column) => column + "_export")
```

Do not apply this rule mechanically to pipelines that still rely on system columns such as `_time` or `_value`; subsequent steps will no longer recognize those standard column names.

### 5.3. Renaming a Group Key Column Is Not Regrouping

Suppose the initial group key is:

```text
[_measurement, _field, host]
```

After:

```flux
data
  |> rename(columns: {host: "node"})
```

The group key becomes:

```text
[_measurement, _field, node]
```

Tables remain partitioned by the same underlying host values as before; only the column name in the key changed. `rename()` does not merge tables, alter tag values, or change value-based grouping.

### 5.4. Do Not Rename System Columns Too Early

Flux functions typically expect standard names:

- `_time`: timestamp.
- `_value`: value being processed.
- `_field`: field name.
- `_measurement`: measurement.
- `_start`/`_stop`: range/window time bounds.

For example, `mean()` and many aggregate functions operate on `_value` by default. Renaming `_value` to `temperature` before calling an aggregate can break the pipeline because the expected column is missing.

Better ordering:

```flux
from(bucket: "sensors")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 5m, fn: mean)
  |> rename(columns: {_value: "temperature_mean"})
  |> keep(columns: ["_time", "host", "temperature_mean"])
```

Preserve system names until all calculations finish, then rename for presentation.

## 6. Organizing Columns and Group Keys in Real Pipelines

`keep()`, `drop()`, and `rename()` are typically applied after selecting the right data and running core computations. Their placement in the pipeline determines which columns remain available downstream and which dimensions still separate tables.

### 6.1. Standardizing Output for a CPU Dashboard

Goal: each host has a CPU usage time series with dashboard-friendly final column names:

```flux
from(bucket: "infra")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "_value", "host"])
  |> rename(columns: {
      _time: "time",
      _value: "cpu_system_pct",
      host: "node",
  })
```

Here:

1. `range()` bounds the data read.
2. `filter()` selects measurement and field.
3. `aggregateWindow()` computes per-minute averages while standard column `_value` is still intact.
4. `keep()` retains only timestamp, value, and host.
5. `rename()` standardizes final column names for the consumer.

Keeping `host` in `keep()` ensures each host retains its identifying dimension. Dropping `host` leaves the output without a column indicating which machine each point came from.

### 6.2. Standardizing Output for Environmental Sensors

Another pipeline retains `site`, `room`, and `device` to display individual sensors:

```flux
from(bucket: "sensors")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> keep(columns: [
      "_time",
      "_value",
      "site",
      "room",
      "device",
  ])
  |> rename(columns: {
      _time: "observed_at",
      _value: "temperature_c",
      device: "sensor_id",
  })
```

The output has columns `observed_at`, `temperature_c`, `site`, `room`, and `sensor_id`. This schema is convenient for API/JSON consumers. Tags `site`/`room`/`device` remain distinguishing; other tags such as firmware version or debug metadata have been removed.

### 6.3. When You Need to Merge Multiple Tables into One

If you drop a tag from the group key, source table group keys may become identical and Flux may merge them. When computing an aggregate across all data, make the grouping explicit:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> group(columns: [])
  |> mean()
```

`group(columns: [])` sets an empty group key and merges data into one table. Then `mean()` computes over all records in the merged table. For a separate average per host:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> group(columns: ["host"])
  |> mean()
```

Choose the group key according to business logic before aggregating. `drop()`/`keep()` can cause group keys to collide and merge tables; use `group()` to declare desired grouping dimensions explicitly. `group()` also does not guarantee row order, so call `sort()` afterward if deterministic ordering is needed.

### 6.4. keep/drop Do Not Enforce Column Order by List

The `columns` parameter specifies **which columns to keep or drop**, not a column-ordering contract for every client. Applications should access data by column name rather than fixed positional indices. If final CSV/JSON serialization requires a strict column order, verify actual headers or handle ordering in a controlled serialization step.

### 6.5. keep/drop Do Not Replace pivot

In the long-form model, each field is a record with `_field` and `_value`. `keep()` and `drop()` only select columns; they do not turn individual fields into separate columns. If a wide table with `temperature_c` and `humidity_pct` as two columns on the same row is needed, use `pivot()`:

```flux
from(bucket: "sensors")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) =>
      r._field == "temperature_c" or
      r._field == "humidity_pct"
  )
  |> pivot(
      rowKey: ["_time", "site", "room", "device"],
      columnKey: ["_field"],
      valueColumn: "_value",
  )
  |> keep(columns: [
      "_time",
      "site",
      "room",
      "device",
      "temperature_c",
      "humidity_pct",
  ])
```

In this example, `pivot()` performs the long-to-wide structural change; `keep()` only cleans up columns afterward. If a field is absent at some timestamp, the corresponding cell can be null—`keep` does not fill missing values.

## 7. Performance and Ordering of Schema Transformations

`keep()`, `drop()`, and `rename()` are schema mutations: they alter the column list or column names. Whenever possible, filter data and run aggregates/selectors first, then trim the schema to avoid losing columns needed by processing steps.

An often easy-to-optimize sequence:

```flux
from(bucket: "infra")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r._field == "usage_system")
  |> aggregateWindow(every: 1m, fn: mean)
  |> keep(columns: ["_time", "_value", "host"])
  |> rename(columns: {_value: "usage_pct"})
```

Why:

- `range()` and `filter()` shrink the input dataset.
- Aggregate/selector functions still see the system columns they expect.
- `keep()` drops metadata unused in the final output.
- `rename()` renames only at the end for the consumer.

This is a beneficial ordering in many pipelines, not a rule that every `keep()`/`drop()` before an aggregate is wrong. Some transformations can be pushed down to storage; actual performance depends on Flux version, query shape, and engine. Measure with the query profiler or benchmark on representative workloads before optimizing.

### 7.1. Avoiding Unnecessary Schema Mutations After Joins

When joining two streams, determine the shared columns and appropriate group keys before joining. Do not join on extra columns and then use a string of `drop()` calls to mask an incorrect group key. Fixing group keys and join conditions upfront is clearer and involves less table processing. <sup>[5]</sup>

### 7.2. Reducing Columns Does Not Reduce Stored Series

`keep()` can make responses smaller because fewer columns are serialized; it does not delete tags from stored data, does not reduce storage cardinality, and does not permanently shrink the database. Likewise, `rename()` only renames columns in query output; it does not migrate the bucket's schema.

## 8. Common Errors and Fixes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Output missing `host` | `keep()` omitted `host` or `drop()` removed it | Include `host` in column list and group key if host distinction is needed |
| Aggregate combines multiple hosts | `host` tag removed from group key, followed by regroup/aggregate | Retain `host` or call `group(columns: ["host"])` before aggregating |
| `drop()` returns column-not-found error | One table's schema lacks the specified column | Inspect schema, use column-name predicate, or normalize source |
| `keep()` runs but lacks expected column | Typo in column name or source schema differs from expectations | Check `columns()` and `keys()`; verify exact column names |
| `mean()` cannot find `_value` | `_value` was renamed/dropped before aggregate | Keep `_value` until calculations finish, then rename |
| Output group key differs from expectations | `keep()`/`drop()` removed a group key column | Inspect `keys()` before and after the transformation |
| Renaming tag breaks dashboard dimension | Renamed `host` to `node` while consumer still reads `host` | Update schema contract or keep original name in a separate serialization step |
| Data not merged as expected after dropping tag | Group key still retains other distinguishing columns | Check `keys()` then use `group(columns: [])` or group by desired dimensions |
| Output after `group()` is not time-ordered | `group()` does not guarantee row order | Call `sort(columns: ["_time"])` |
| Two columns collide on target name | Rename produces an invalid or ambiguous schema | Pick unique target names; check schema before renaming |

### Short Debugging Workflow

1. Run the query up to just before `keep/drop/rename` and inspect the schema.
2. Call `columns()` to verify existing columns; call `keys()` to inspect group keys.
3. Apply each transformation individually and check schema/group key after each step.
4. Verify downstream functions still receive `_time`, `_value`, `_field`, and required tags.
5. If table count changes, re-check group keys and use `group()` intentionally.
6. If only record ordering differs, add `sort()` instead of trying to reorder columns.

## 9. Self-Check Exercises with Answers

**Question 1.** What does `keep(columns: ["_time", "_value", "host"])` do?  
**Answer:** Keeps only the three columns `_time`, `_value`, and `host`; all other columns are dropped. If other columns belonged to the group key, they are also removed from the group key.

**Question 2.** How does `drop()` differ from `filter()`?  
**Answer:** `drop()` removes columns from the schema; `filter()` removes rows based on a record predicate.

**Question 3.** Does `keep(fn:)` accept a record or a column name?  
**Answer:** A column name via the `column` parameter; `filter(fn:)` is the one that accepts a record `r`.

**Question 4.** Why can dropping the `host` tag affect a subsequent aggregation?  
**Answer:** `host` is normally part of the group key. Once removed, `host` no longer distinguishes tables; if regrouped/aggregated, data from multiple hosts may be combined.

**Question 5.** What should you use to merge all tables into one before `mean()`?  
**Answer:** `group(columns: [])`, followed by `mean()`. If chronological order is needed, `sort()` after grouping/aggregating.

**Question 6.** Does `rename(columns: {host: "node"})` change the tag value `app01` to `node`?  
**Answer:** No. It renames the column `host` to `node`; the values inside the column remain `app01`.

**Question 7.** If `_value` is renamed to `temperature` before `mean()`, what can happen?  
**Answer:** The default aggregate function can no longer find the required `_value` column and the pipeline may fail. Rename after aggregating.

**Question 8.** Does `rename()` on a group key column update the group key?  
**Answer:** Yes. The column name in the group key is updated to the new name; group values do not change.

**Question 9.** `drop(columns: ["debug_source"])` runs across multiple measurements with differing schemas, and one measurement lacks this column. What is the risk?  
**Answer:** `drop()` may return an error because the specified column does not exist in that table. Check schemas or use an appropriate predicate.

**Question 10.** Does `keep()` reshape long data into wide form?  
**Answer:** No. `keep()` only selects columns; use `pivot()` to turn `_field` values into separate columns.

## 10. Flux Schema Organization Checklist

- [ ] Identified which columns are required by downstream steps before calling `keep()` or `drop()`.
- [ ] Checked group keys with `keys()` whenever tags or metadata are removed.
- [ ] Used `keep(columns:)` when schema is fixed; used `keep(fn:)` for dynamic name selection.
- [ ] Used `drop(fn:)` when schemas may vary across tables; never assumed a column always exists.
- [ ] Avoided passing both `columns` and `fn` in the same call.
- [ ] Preserved `_time`, `_value`, `_field`, and `_measurement` until all functions needing them complete.
- [ ] Renamed output columns after aggregates/selectors.
- [ ] Called `group(columns: [])` or grouped explicitly when merging tables.
- [ ] Called `sort()` after `group()` when row order matters.
- [ ] Used `pivot()` for long-to-wide reshaping; did not confuse it with `keep`/`drop`.
- [ ] Remembered these transformations affect only query output, without altering stored bucket data.
- [ ] Scoped Flux to InfluxDB 1.x/2.x; planned SQL/InfluxQL conversion when migrating to InfluxDB 3.

### Official Documentation

1. [InfluxData — The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/): Flux maintenance status and 1.x/2.x support scope versus InfluxDB 3.
2. [InfluxDB 2 — keep() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/keep/): selecting columns by list/predicate and group key effects.
3. [InfluxDB 2 — drop() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/drop/): dropping columns by list/predicate, error on missing columns, and group key effects.
4. [Flux — rename() function](https://docs.influxdata.com/flux/v0/stdlib/universe/rename/): column name mapping, predicates, and updating names in group keys.
5. [InfluxDB 2 — Group data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/): group keys, `group()`, regrouping, and sorting.
6. [InfluxData — Optimizing Flux performance](https://awesome.influxdata.com/docs/part-2/optimizing-flux-performance/): schema mutations, pushdown patterns, and avoiding unnecessary drops after joins.

**Key Takeaway:** `keep()` selects columns to retain, `drop()` removes excess columns, and `rename()` changes column labels. All three can affect group keys, so inspect group keys before aggregating or joining. Keep system columns intact until calculations finish, standardize schemas at the end of the pipeline, and remember these changes affect only Flux query results, not stored data in the bucket.
