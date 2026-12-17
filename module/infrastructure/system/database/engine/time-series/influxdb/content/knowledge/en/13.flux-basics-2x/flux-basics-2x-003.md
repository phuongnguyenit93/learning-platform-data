# Stream of Tables, Group Keys, and How to Read Results

> **Chapter: Flux Basics (2.x).** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, focusing on how time-series data is organized and queried in InfluxDB. This content explains the Flux 2.x data model: a query produces a **stream of tables**, where each table has rows, columns, and a **group key**. Understanding group keys is a prerequisite for reading results accurately and predicting the effects of `group()`, `aggregateWindow()`, `pivot()`, `sort()`, and selectors.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Describe the `stream → table → row/column` hierarchy in Flux.
2. Explain that a group key is the set of columns with constant values within each table, used to partition a stream into groups.
3. Recognize that group keys are typically formed from measurement, field, tags, and time boundary columns from `range()`.
4. Predict how `filter()`, `group()`, `keep()`, `drop()`, or `pivot()` changes the number of tables and the group key.
5. Distinguish operations that execute **per table** from aggregations over the entire dataset.
6. Explain why `first()`, `last()`, `limit()`, and `top()` can return results per group.
7. Read annotated CSV: `#datatype`, `#group`, `#default`, column names, and `table` IDs.
8. Write Flux queries with explicit group keys, re-sort after regrouping, and verify outputs with sensor/metrics examples.

## 2. Flux Data Model: Stream of Tables

Flux does not process all data as a single SQL table. A Flux query typically returns a **stream of tables**. Each table contains:

- **Columns:** columns such as `_time`, `_measurement`, `_field`, `_value`, and tags.
- **Rows:** records sharing the same column structure.
- **Group key:** list of columns used to identify a group; every row in a table has identical values in the group key columns.

Hierarchical model:

```mermaid
flowchart TB
    S["Stream of tables"] --> T1["Table A<br/>group key: _measurement=cpu, host=web-01, _field=usage_idle"]
    S --> T2["Table B<br/>group key: _measurement=cpu, host=web-02, _field=usage_idle"]
    S --> T3["Table C<br/>group key: _measurement=cpu, host=web-01, _field=usage_user"]
    T1 --> R1["Rows: _time, _value, ..."]
    T2 --> R2["Rows: _time, _value, ..."]
    T3 --> R3["Rows: _time, _value, ..."]
```

A stream may contain one table or thousands of tables. The number of tables depends on the combinations of group key values in the data and preceding transformations.

### 2.1. Two Devices, Two Fields Example

Suppose bucket `factory_metrics` contains these points:

| _time | _measurement | host | _field | _value |
|---|---|---|---|---:|
| 10:00 | cpu | web-01 | usage_idle | 82.1 |
| 10:10 | cpu | web-01 | usage_idle | 80.4 |
| 10:00 | cpu | web-02 | usage_idle | 76.2 |
| 10:10 | cpu | web-02 | usage_idle | 78.0 |
| 10:00 | cpu | web-01 | usage_user | 12.0 |
| 10:10 | cpu | web-01 | usage_user | 14.2 |

When InfluxDB creates tables per series/field, the initial result usually has three tables:

- Table A: `_measurement=cpu`, `host=web-01`, `_field=usage_idle`.
- Table B: `_measurement=cpu`, `host=web-02`, `_field=usage_idle`.
- Table C: `_measurement=cpu`, `host=web-01`, `_field=usage_user`.

The `_time` and `_value` columns vary by row; the group key columns hold identical values across every row in their respective table.

### 2.2. Group Key Is Not a Row's Primary Key

A group key identifies **a table group**, not necessarily a single unique row. For example, the group key `_measurement=cpu, host=web-01, _field=usage_idle` can contain hundreds of timestamps. Within one table, multiple rows share the same measurement, host, and field while having different `_time` values.

Do not confuse:

- **Group key:** determines which rows are grouped together in one table.
- **Row identity:** a specific data row, typically requiring both timestamp and values to identify.
- **Series identity in InfluxDB:** measurement plus tag set; in Flux, field also participates in splitting tables in query output.

## 3. How Is a Group Key Formed?

### 3.1. From from() and range()

A basic query:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle"
  )
```

- `from()` reads data from the bucket and returns a stream of tables partitioned by series/field structure.
- `range()` bounds time and adds `_start` and `_stop` columns to the output; they become part of the group key of tables after `range()`.
- `filter()` selects matching rows. A standard filter preserves existing group keys; if all rows in a table are removed, that table no longer has data in the stream.

In InfluxDB 2.x, the initial group key typically contains columns identifying measurement, field, and tags. After `range()`, the group key may also include `_start` and `_stop`. The exact column set depends on the schema and transformations run; inspect the output rather than assuming every source has identical tags.

### 3.2. Why Does _field Often Create Separate Tables?

Line protocol can write multiple fields in a single point, yet Flux usually represents each field key as rows with `_field` and `_value`. Because `_field` is normally part of the group key, `temperature_c` and `humidity_pct` may reside in two separate tables.

This explains why a query with a field filter still yields multiple tables by device, or why a `pivot()` operation requires removing `_field` from the group key before turning fields into columns.

## 4. How to Read One Table and Multiple Tables

### 4.1. Reading Each Table as a Data Group

The following example filters CPU idle while keeping each host separate:

```flux
from(bucket: "factory_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle"
  )
```

Logical result:

**Table 0 — _measurement=cpu, host=web-01, _field=usage_idle**

| _time | _value |
|---|---:|
| 10:00 | 82.1 |
| 10:10 | 80.4 |
| 10:20 | 81.0 |

**Table 1 — _measurement=cpu, host=web-02, _field=usage_idle**

| _time | _value |
|---|---:|
| 10:00 | 76.2 |
| 10:10 | 78.0 |
| 10:20 | 77.3 |

These are two tables in the same stream. They share the same column names, but their group keys differ because `host` differs.

### 4.2. One Stream Does Not Mean One Single Table

When viewing output in Data Explorer or CSV, learners may see multiple tables/groups within a single result. Annotated CSV usually marks each table with a `table` column; when table schema changes, annotations and headers can reappear. Looking only at rows while ignoring group keys can lead to misunderstanding why `last()` returns multiple rows or `limit(n: 5)` returns more than five rows.

A standard transformation applies **to each table** in the stream. To compute across all hosts, you must explicitly regroup to merge the necessary groups.

## 5. filter(): Filters Rows While Usually Preserving Group Keys

Example:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> filter(fn: (r) => r.host == "web-01")
```

The second filter keeps only data for `web-01`. Tables belonging to other hosts are dropped because no matching rows remain. The remaining table still has a group key containing `host=web-01`; `filter()` does not automatically merge tables or remove tags from the group key.

Filtering on field:

```flux
|> filter(fn: (r) => r._field == "usage_idle" and r._value > 80.0)
```

This condition removes rows that do not meet the threshold. It does not change the group key into a single shared group. If only one table remains after filtering, it is because no other tables had matching rows, not because `filter()` regrouped the stream.

## 6. group(): Explicitly Changing Partitioning

`group()` is the core transformation for understanding and controlling group keys. It partitions the stream into tables based on the specified columns.

### 6.1. Grouping by Host and Field

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle"
  )
  |> group(columns: ["host", "_field"])
```

The group key after this step is precisely `host` and `_field`. Rows sharing the same host/field are placed into one table. If the input had tables with the same resulting group key, they may be merged into corresponding new tables.

### 6.2. Dropping Host from Group Key to Aggregate Across Hosts

To compute the average CPU idle across all hosts, filter measurement/field first, then combine into a single group:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle"
  )
  |> group(columns: [])
  |> mean()
```

`group(columns: [])` creates a group with no grouping columns; all remaining rows are placed into one table so `mean()` computes across the entire filtered set. This is the difference between a system-wide average and per-host averages.

Without `group(columns: [])`, `mean()` runs on each initial table; each host gets its own average. Both results are valid, but they answer different business questions.

### 6.3. Grouping by Tag, Measurement, and Field

Example computing average CPU idle per site:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: ["_measurement", "_field", "site"])
  |> mean()
```

`host` is excluded from the group key, so hosts within the same site/measurement/field are merged. To keep hosts separate, add `"host"` to the list.

### 6.4. mode: "except"

By default, `group()` uses `mode: "by"`: group by the listed columns. `mode: "except"` groups by all input columns except the listed columns. For example, to exclude row-varying columns such as `_time` and `_value` from the grouping list:

```flux
|> group(columns: ["_time", "_value"], mode: "except")
```

This example groups by the remaining columns such as `_start`, `_stop`, `_measurement`, `_field`, and tags; the group key may include columns not originally in the group key. If you forget to exclude `_time` or a per-row varying field, the table count can explode. Use `mode: "by"` with an explicit column list when you want tight control over group count.

### 6.5. group() Does Not Guarantee Row Order

After `group()`, neither table order nor row order is guaranteed. If time ordering is required downstream, sort after regrouping:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: [])
  |> sort(columns: ["_time"])
```

Do not sort first, then group, and assume the order persists after grouping. Place `sort()` where ordering must be guaranteed.

## 7. keep() and drop(): Modifying Columns and Group Keys

`keep()` retains specified columns; `drop()` removes specified columns. When a column belonging to the group key is removed from a table, it is also removed from the new group key.

### 7.1. Keeping Only Columns Needed for Display

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> keep(columns: ["_time", "_value", "_field", "host"])
```

This example removes unneeded columns for a cleaner output. Retained columns remain in the group key if they were part of the input group key.

### 7.2. Dropping a Tag from Results

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")
  |> drop(columns: ["host"])
```

If `host` is a group key column, dropping it removes that column from the group key. However, dropping a column does not automatically merge tables already split by host into a single table. To merge data, use `group(columns: [])` or group explicitly by the desired column set.

### 7.3. Distinguishing Column Drop from Regrouping

The two operations have different goals:

- `drop(columns: ["host"])`: removes the `host` column from table contents and the corresponding group key; separate tables may still exist.
- `group(columns: ["_field"])`: rebuilds tables by `_field`, potentially merging data from multiple hosts into the same group.

When aggregating across multiple hosts, group appropriately before aggregating. Do not use `drop()` as a substitute for `group()`.

## 8. Per-Table Operations: sort, limit, first, last, top

Many Flux functions operate independently on each table. If a stream has 20 tables, `limit(n: 5)` can return up to five rows **per table**, not five rows across the entire stream.

### 8.1. sort() Sorts Within Each Table

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> sort(columns: ["_time"], desc: true)
```

The query sorts rows by `_time` descending within each table. It does not establish a global order across all tables in the stream.

If you want a single result table with all hosts interleaved by time, regroup first and then sort:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: [])
  |> sort(columns: ["_time"], desc: true)
```

### 8.2. limit() Is a Per-Table Limit

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> limit(n: 5)
```

If there are 10 tables, the query may return up to 50 rows. To limit to five rows across the entire stream:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: [])
  |> sort(columns: ["_time"], desc: true)
  |> limit(n: 5)
```

### 8.3. first() and last() Select a Row Within Each Table

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> sort(columns: ["_time"])
  |> first()
```

Because `first()` operates per table, this query can return one first row per host. `last()` works similarly but selects the last row of each table. By default, both functions inspect `_value`; sort beforehand if prior pipeline steps altered row order or to make `_time` ordering explicit.

To get a single latest row across the entire system:

```flux
from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: [])
  |> sort(columns: ["_time"], desc: true)
  |> first()
```

After grouping into one table and sorting descending, `first()` returns the row with the latest timestamp in the filtered set.

### 8.4. top() and bottom() Are Also Affected by Group Keys

Example:

```flux
from(bucket: "factory_metrics")
  |> range(start: -24h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_user")
  |> top(n: 3, columns: ["_value"])
```

The query returns up to three rows with the highest `_value` **per table**. If you want the three highest points across all hosts, add:

```flux
|> group(columns: [])
|> top(n: 3, columns: ["_value"])
```

If you need the top 3 separately per host, keep `host` in the group key. Choosing the group key before `top()` determines the ranking scope.

## 9. aggregateWindow(): Each Group Has Its Own Windows

`aggregateWindow()` creates time windows and applies an aggregate or selector to each table/group.

Example computing average CPU idle every 5 minutes, separately per host:

```flux
from(bucket: "factory_metrics")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

If the group key still contains `host`, each host gets its own window series. If you want an overall average across all hosts in each window, group first:

```flux
from(bucket: "factory_metrics")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> group(columns: [])
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

### 9.1. _time After aggregateWindow()

`aggregateWindow()` typically uses `_stop` as the default time source (`timeSrc`) and writes the result to `_time` (`timeDst`). Consequently, the timestamp after aggregation may be the window end boundary rather than the timestamp of an original measurement.

This can be configured explicitly:

```flux
|> aggregateWindow(
    every: 5m,
    fn: mean,
    timeSrc: "_start",
    timeDst: "_time",
    createEmpty: false
  )
```

Choose `timeSrc` according to how dashboards label windows. Do not treat a window label timestamp as a sensor event timestamp.

### 9.2. createEmpty and Selectors

`createEmpty: true` can produce empty tables/windows for aggregate functions that can return empty results. Selector functions such as `first()` and `last()` do not synthesize placeholder values for windows with no points in the same way aggregate functions do; empty windows may be omitted from output.

Example:

```flux
from(bucket: "factory_metrics")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: true)
```

When dashboards must distinguish "no samples" from "value equal to 0", do not fill 0 without a business rule. Check whether the table/window actually exists and handle missing data as a separate state.

## 10. pivot(): Turning Fields into Columns and Group Key Impact

InfluxDB data is usually in long/tall form: each field is a row with `_field` and `_value`. `pivot()` can turn fields into columns so multiple metrics at the same timestamp are easier to read together.

### 10.1. Before Pivot: Each Field in a Separate Table

Example sensor data:

| _time | site | device_id | _field | _value |
|---|---|---|---|---:|
| 10:00 | hcm | s01 | temperature_c | 28.4 |
| 10:00 | hcm | s01 | humidity_pct | 66.0 |
| 10:10 | hcm | s01 | temperature_c | 28.7 |
| 10:10 | hcm | s01 | humidity_pct | 65.5 |

Because `_field` is normally part of the group key, temperature and humidity rows initially live in different tables. To combine them into one row per timestamp, `_field` must be excluded from the group key before pivoting.

### 10.2. Proper Pivot Query

```flux
from(bucket: "sensors")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    (r._field == "temperature_c" or r._field == "humidity_pct")
  )
  |> group(columns: ["_measurement", "site", "device_id"])
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> sort(columns: ["_time"])
```

Result:

| _time | _measurement | site | device_id | temperature_c | humidity_pct |
|---|---|---|---|---:|---:|
| 10:00 | sensor_environment | hcm | s01 | 28.4 | 66.0 |
| 10:10 | sensor_environment | hcm | s01 | 28.7 | 65.5 |

Here:

- `rowKey: ["_time"]` identifies output rows by timestamp.
- `columnKey: ["_field"]` turns field names into column names.
- `valueColumn: "_value"` supplies the cell values.
- `group()` removes `_field` from the group key, allowing different fields to reside in the same table prior to pivoting.

If `_field` remains in the group key, each field stays in its own table and `pivot()` cannot merge them into a single wide table as expected. If `device_id` is omitted from the group key when multiple devices share timestamps, records can be mixed into the same group; retain sufficient identifying tags so devices are not merged by mistake.

### 10.3. After Pivot, Schema and Group Key Change

After pivoting, field names such as `temperature_c` and `humidity_pct` become columns. `_field` and `_value` no longer exist as the long-form column pair. The output group key retains input group key columns after removing columns used in `rowKey` and `columnKey`; in this example, `_measurement`, `site`, and `device_id` continue to distinguish each table.

This means steps after `pivot()` must reference the new column names:

```flux
|> filter(fn: (r) => r.temperature_c > 30.0)
```

Do not continue filtering on `r._field` or `r._value` as before `pivot()` if they no longer exist.

## 11. union(): Combines Streams Without Automatic Ordering

`union()` merges two or more streams into one stream:

```flux
cpu = from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu")

memory = from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "mem")

union(tables: [cpu, memory])
  |> sort(columns: ["_time"])
```

Union does not guarantee row order. Call `sort()` after `union()` to sort rows within each table. If a single global order is truly required, regroup into one table first and then sort; do so only when rows have compatible schemas and meanings to be combined. Streams may still contain multiple tables because source group keys differ; union does not imply a single table.

If hosts within each measurement/field need to be combined before aggregation, regroup by those two columns:

```flux
union(tables: [cpu, memory])
  |> group(columns: ["_measurement", "_field"])
  |> sort(columns: ["_time"])
```

The output still has separate tables per measurement/field. Only use `group(columns: [])` to merge CPU and memory into a single table when values share compatible units and can be meaningfully compared or aggregated together.

## 12. Reading Annotated CSV Results

The InfluxDB 2.x Flux API typically returns results in annotated CSV format. In addition to headers and data, the output includes lines starting with `#` describing the schema.

Abbreviated example:

```csv
#group,false,false,true,true,false,true,true,true,false
#datatype,string,long,dateTime:RFC3339,dateTime:RFC3339,dateTime:RFC3339,string,string,string,double
#default,_result,,,,,,,,
,result,table,_start,_stop,_time,_measurement,host,_field,_value
,,0,2026-12-07T09:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:00:00Z,cpu,web-01,usage_idle,82.1
,,0,2026-12-07T09:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:10:00Z,cpu,web-01,usage_idle,80.4
,,1,2026-12-07T09:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:00:00Z,cpu,web-02,usage_idle,76.2
,,1,2026-12-07T09:00:00Z,2026-12-07T11:00:00Z,2026-12-07T10:10:00Z,cpu,web-02,usage_idle,78.0
```

### 12.1. Meaning of Each Annotation Line

| Line | Purpose |
|---|---|
| `#group` | Marks which columns belong to the group key (`true`) and which do not (`false`). |
| `#datatype` | Data type of each column, e.g., string, long, double, dateTime:RFC3339. |
| `#default` | Default value if a data cell is empty. |
| Header | Actual column names, usually including `result`, `table`, `_time`, tags, and field columns. |
| Data rows | Rows belonging to the corresponding table. |

In the example:

- `_start`, `_stop`, `_measurement`, `host`, and `_field` are marked `true`, meaning they are part of the group key after `range()`.
- `_time` and `_value` are not part of the group key.
- `table=0` and `table=1` are table IDs in the response, not a `table` tag stored in the bucket.
- Both rows with `table=0` belong to the same table; `table=1` is a different group.

### 12.2. Why Can CSV Contain Multiple Header Blocks?

A stream can contain multiple tables with the same schema but different group keys. The `table` column identifies which rows belong to which table; all rows of a table are contiguous. When the schema changes, the response can start a new block with new annotations and a new header. When parsing programmatically, respect these markers; do not parse every line as a flat CSV if your logic depends on group keys.

If a client only needs a flat dataset, regroup before the query returns results or use a Flux/CSV client parser that understands annotated CSV. Do not blindly strip `#group` when the application needs to know which host/site rows belong to.

### 12.3. Multiple `yield` Calls Create Multiple Named Results

Different results can be given explicit names:

```flux
base = from(bucket: "factory_metrics")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "cpu" and r._field == "usage_idle")

base
  |> mean()
  |> yield(name: "per_host")

base
  |> group(columns: [])
  |> mean()
  |> yield(name: "all_hosts")
```

The response can contain multiple result names and multiple tables. `result` in CSV is the result name from `yield()`, while `table` is the table ID within the result. Do not confuse them with measurements or tags.

## 13. Process for Reading and Debugging Group Keys

When results do not match expectations, inspect step by step:

1. **Input:** Which measurement, field, and tags exist in the stream?
2. **After range:** Are `_start`/`_stop` added to the group key?
3. **After filter:** Which tables still have rows, and which are dropped?
4. **Before aggregate/selector:** Does each table represent a host, device, field, or the entire stream?
5. **After group:** Does the group column list match the business question?
6. **After keep/drop:** Was any group key column dropped unintentionally?
7. **After pivot:** Have fields become columns, and are the column names right?
8. **Output:** Does CSV `#group` mark the expected group key columns?

### 13.1. Debug by Running Pipeline Prefixes

Instead of writing a long pipeline all at once:

```flux
from(bucket: "sensors")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "sensor_environment")
  |> group(columns: ["site", "device_id"])
  |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
  |> filter(fn: (r) => r.temperature_c > 30.0)
```

run each prefix incrementally:

- Just `from()` + `range()` to inspect the input tables.
- Add `filter()` to see how many tables remain.
- Add `group()` to check how tags are merged.
- Add `pivot()` to verify the wide schema.
- Finally add the filter on `temperature_c`.

Changing one step at a time pinpoints exactly which transformation alters the group key or table count.

## 14. Common Result-Reading Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| `limit(n: 5)` returns more than five rows | Multiple tables exist; limit applies per table | Regroup before limit if a stream-wide limit is needed. |
| `last()` returns multiple rows | Each table has its own last row | `group(columns: [])` before last if a single global row is needed. |
| Mean returns separate averages per host | `host` is still in the group key | Group without host before mean for an overall average. |
| Pivot fails to combine temperature and humidity | `_field` is still in the group key | Group by tags/measurement before pivot to remove `_field`. |
| Multiple tables still remain after dropping host | Dropping a column does not merge streams | Use `group` with the desired columns. |
| Sort followed by group yields unordered results | Group does not preserve order | Sort again after grouping. |
| Top 3 returns three points per device | Group key still splits per host/device | Group away dimensions to merge before `top`. |
| CSV has multiple blocks/headers | Stream contains multiple tables/groups | Parse `#group` and `table` IDs. |
| `_time` after aggregateWindow differs from measurement time | Uses window boundary by default | Choose appropriate `timeSrc` and treat it as a window label. |
| Filter after pivot cannot find `_value` | Pivot turned `_value` into field columns | Use the new column name such as `temperature_c`. |
| Union returns data out of chronological order | Union does not preserve order | Sort after union. |

## 15. Practice Lab: Analyzing Sensors Per Device and Plant-Wide

Suppose bucket `sensors` stores measurement `sensor_environment`, tags `site`, `device_id`, and fields `temperature_c` and `humidity_pct`.

### Exercise 1 — Read Average Per Device

```flux
from(bucket: "sensors")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c"
  )
  |> mean()
```

**Answer:** `mean` runs separately on each initial table. If the group key retains `site` and `device_id`, each device produces its own result.

### Exercise 2 — Read Plant-Wide Average

```flux
from(bucket: "sensors")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c"
  )
  |> group(columns: [])
  |> mean()
```

**Answer:** `group(columns: [])` puts all filtered rows into one table; `mean` computes a single value across all devices.

### Exercise 3 — Find the Latest Point for Each Device

```flux
from(bucket: "sensors")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c"
  )
  |> sort(columns: ["_time"])
  |> last()
```

**Answer:** `last` returns one final row per table, typically corresponding to each device/series in the group key. To get a single latest point plant-wide, ungroup (`group(columns: [])`), sort descending, then take `first`.

### Exercise 4 — Pivot Temperature and Humidity into Two Columns

```flux
from(bucket: "sensors")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    (r._field == "temperature_c" or r._field == "humidity_pct")
  )
  |> group(columns: ["site", "device_id", "_measurement"])
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> sort(columns: ["_time"])
```

**Answer:** `group` removes `_field` from the group key; `pivot` combines the values of both fields into two columns at the same timestamp. Keep `site` and `device_id` so devices are not mixed.

### Exercise 5 — Top Three Hottest Points Plant-Wide

```flux
from(bucket: "sensors")
  |> range(start: -7d)
  |> filter(fn: (r) =>
    r._measurement == "sensor_environment" and
    r._field == "temperature_c"
  )
  |> group(columns: [])
  |> top(n: 3, columns: ["_value"])
```

**Answer:** `top` runs on a single table after empty grouping, returning up to three points plant-wide. Without empty grouping, the top three are computed separately for each table/device.

## 16. Principles for Readable Query Design

- **Filter early, regroup intentionally:** filter measurement/field/time before merging to avoid mixing unrelated data.
- **Make group keys explicit:** the column list in `group()` should directly reflect the unit of analysis, such as host, device, or site.
- **Place sort after group:** any operation altering grouping can disrupt expected ordering.
- **Remember selectors act per table:** first/last/top/limit are not global by default.
- **Pivot only when wide form is needed:** long form suits many Flux transformations; pivoting alters schema and requires keeping identifying tags.
- **Read annotated CSV properly:** group markers explain why responses contain multiple tables.
- **Use yield names when queries branch:** result names help clients and operators distinguish outputs.
- **Test on small data:** use a few devices, timestamps, and two fields to observe table counts before running on large buckets.

## 17. Version Scope

This lesson describes **Flux in InfluxDB 2.x OSS**. Flux is a pipeline query language that returns a stream of tables and uses group keys to control how data is partitioned across transformations.

Do not apply this lesson verbatim to InfluxDB 1.x InfluxQL: InfluxQL has a different statement model and result format. InfluxDB 3 Core uses SQL/InfluxQL for Core's query engine and **does not support Flux**; when migrating workloads to 3 Core, translate grouping/pivot/aggregate logic to SQL and re-test semantics rather than merely changing endpoint URLs.

## 18. Pre-Dashboard Flux Query Checklist

- [ ] Determined whether the query returns one or multiple tables.
- [ ] Understood which columns are in the group key after `from()` and `range()`.
- [ ] Filtered the right measurement, field, and time range.
- [ ] Selected a group key matching the analysis unit (host/device/site/system-wide).
- [ ] Distinguished filtering from regrouping.
- [ ] Understood that `keep`/`drop` can modify group keys without automatically merging tables.
- [ ] Placed `sort` after `group`/`union` when ordering matters.
- [ ] Remembered that `limit`/`first`/`last`/`top` apply per table.
- [ ] Regrouped prior to aggregation when global results are needed.
- [ ] Understood the `_time` window label after `aggregateWindow`.
- [ ] Removed `_field` from the group key before `pivot` when combining multiple fields.
- [ ] Retained identifying tags so device data are not mixed.
- [ ] Inspected `#group`, `#datatype`, `#default`, and `table` IDs in annotated CSV.
- [ ] Verified all `yield`/results when the query has multiple branches.
- [ ] Confirmed Flux queries are only used in InfluxDB 2.x environments supporting Flux.

## 19. Conclusion

Flux returns data as a **stream of tables**. Each table holds rows sharing the same group key; the group key determines which data are processed together. Thus, functions such as `mean()`, `last()`, or `limit()` normally run per table. If global results are needed, change the group key before calling the function.

When reading results, inspect group keys and table boundaries, not just rows. `group()` redefines groups, `keep()/drop()` modify columns and can alter group keys, `aggregateWindow()` windows each group, and `pivot()` converts long data to wide data. Mastering these rules explains row counts, timestamps, and result tables accurately, preventing accidental mixing of metrics across devices.

## Official InfluxData References

1. InfluxDB 2.x — *Group data with Flux*, stream of tables and group keys: https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/
2. InfluxDB 2.x — *Process data*, group, aggregate, selectors, and pivot: https://docs.influxdata.com/influxdb/v2/get-started/process/
3. Flux — *group() function*, group columns and mode: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/group/
4. Flux — *range() function*, _start, _stop, and group keys: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/range/
5. Flux — *aggregateWindow() function*, timeSrc/timeDst and group behavior: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregatewindow/
6. Flux — *pivot() function*, rowKey, columnKey, and valueColumn: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/pivot/
7. Flux — *keep() function*: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/keep/
8. Flux — *drop() function*: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/drop/
9. Flux — *sort() function*: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/sort/
10. Flux — *limit() function*: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/limit/
11. Flux — *first() function*: https://docs.influxdata.com/flux/v0/stdlib/universe/first/
12. Flux — *top() function*: https://docs.influxdata.com/flux/v0/stdlib/universe/top/
13. Flux — *union() function*: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/union/
14. InfluxDB 2.x — *Annotated CSV response format*: https://docs.influxdata.com/influxdb/v2/reference/syntax/annotated-csv/
15. InfluxDB 3 Core — *Query data with SQL*, migration context from Flux: https://docs.influxdata.com/influxdb3/core/query-data/sql/
