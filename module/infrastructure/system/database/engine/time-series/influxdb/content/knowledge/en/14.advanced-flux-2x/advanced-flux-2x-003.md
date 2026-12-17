# `join()` and `union()`: Join Conditions, Group Keys, and Missing Data

> **Chapter:** Advanced Flux (2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Combine two Flux streams using join or union in InfluxDB OSS 2.x; understand join keys, group keys, output record construction, semantics of join types, and how to handle unmatched records.

## 1. The Problem: Combining Two Measurement Sources Without Losing Data

A pump monitoring system stores temperature and pressure in two fields. Temperature is reported every 10 seconds, while pressure is reported every 30 seconds. Operators want to view both values side by side per device and timestamp to detect conditions where temperature rises while pressure drops.

Flux provides two groups of operations commonly mentioned when combining data:

- `join`: pairs records from two streams based on shared key values, producing new records containing columns from both sides.
- `union`: appends multiple streams into a single stream; preserves records as-is and does not automatically match keys to merge two rows into one.

Choosing the wrong operation can drop records or produce confusing results. `join.inner()` retains only records with matching pairs; if a sensor does not report pressure at the exact same timestamp, an inner join drops the temperature point that has no counterpart. `union()` preserves both types of records, but the data remains in long format; to place temperature and pressure into two columns, you typically need an additional `pivot()`.

After this lesson, learners will be able to:

1. Choose between `join` and `union` based on data shape and combination goals.
2. Prepare two input streams with compatible schemas, group keys, and join keys.
3. Write `on` and `as` functions meeting the requirements of the `join` package.
4. Distinguish inner, left, right, and full outer joins and understand default records with null values.
5. Handle missing data, mismatched timestamps, and non-matching group key instances.
6. Diagnose common errors and optimize the number of tables/records processed.

## 2. Distinguishing `join` from `union`

### 2.1. Join pairs records by key

Suppose the left stream contains temperature:

| `device_id` | `_time` | `temperature_c` |
| --- | --- | ---: |
| pump-07 | 08:00:00Z | 38.4 |
| pump-07 | 08:00:10Z | 38.6 |
| pump-07 | 08:00:20Z | 38.5 |

The right stream contains pressure:

| `device_id` | `_time` | `pressure_bar` |
| --- | --- | --- |
| pump-07 | 08:00:00Z | 2.1 |
| pump-07 | 08:00:20Z | 2.0 |

When joining on `device_id` and `_time`, an inner join produces:

| `device_id` | `_time` | `temperature_c` | `pressure_bar` |
| --- | --- | ---: | ---: |
| pump-07 | 08:00:00Z | 38.4 | 2.1 |
| pump-07 | 08:00:20Z | 38.5 | 2.0 |

The temperature point at 08:00:10Z does not appear because there is no pressure record with the same key. Join does not look up the nearest timestamp, does not interpolate, and does not fill in missing measurements.

### 2.2. Union appends records without horizontal pairing

If you union the two streams above, the result preserves separate records:

| `device_id` | `_time` | `_field` | `_value` |
| --- | --- | --- | ---: |
| pump-07 | 08:00:00Z | temperature_c | 38.4 |
| pump-07 | 08:00:10Z | temperature_c | 38.6 |
| pump-07 | 08:00:20Z | temperature_c | 38.5 |
| pump-07 | 08:00:00Z | pressure_bar | 2.1 |
| pump-07 | 08:00:20Z | pressure_bar | 2.0 |

There are no side-by-side `temperature_c` and `pressure_bar` columns after `union()`. To reshape long data into wide format by timestamp, you can use `pivot()` after unioning fields that have compatible schemas.

### 2.3. Quick selection table

| Need | Recommended Tool | Reason |
| --- | --- | --- |
| Pair records from two sources by `device_id`, `time`, machine code, or business key | `join` | Need to construct a new record from columns on both sides |
| Keep all records from two streams in the same processing pipeline | `union` | Appends streams without requiring matching key pairs |
| Combine two fields from the same bucket into side-by-side columns by timestamp | `union()` then `pivot()` | Avoids joining two streams with the same schema when only reshaping is needed |
| Join InfluxDB with SQL/CSV or streams with different schemas | `join` | Both sides can originate from different data sources |
| Simply append batches of data with the same structure, then sort/aggregate | `union` | Preserves existing records and group keys |

InfluxData documentation recommends considering `union()` and `pivot()` when two streams come from the same source with similar schemas; `join` is better suited when schemas differ or data comes from different sources.

## 3. Prerequisites Before Joining

The `join` package joins **streams of tables**—it does not run a global comparison across two flat tables. Two levels must match: the table group key and the record predicate.

### 3.1. Both streams must have common key columns

Each input must have one or more columns containing comparable values. Column names on the two sides do not have to be identical, but values must be compatible:

```flux
on: (l, r) => l.device_id == r.sensor_id
```

Or join on multiple columns:

```flux
on: (l, r) =>
    l.device_id == r.device_id and
    l._time == r._time
```

For functions in the `join` package, the body of `on` must be a boolean expression consisting of one or more equality comparisons (`==`) joined by `and`. Do not put greater-than/less-than conditions, time-distance calculations, or arbitrary OR expressions in `on`; normalize data beforehand or filter the stream separately.

### 3.2. Group keys of both inputs must be identical

This is the most frequently overlooked requirement. The `join` package uses the group key to determine which table on the left gets paired with which table on the right. Both streams must have **the same set of group key columns**, and tables being paired must share the same **group key instance** (the same values in the key columns).

For example, InfluxDB data typically has a default group key containing:

```text
[_start, _stop, _field, _measurement, site, device_id]
```

If the left stream filters `_field == "temperature_c"` and the right stream filters `_field == "pressure_bar"`, each side has a different `_field` value. Even if both sides share the same `_time`, `site`, and `device_id`, the tables still have no matching group key instance to pair.

### 3.3. Use `group()` to align both sides

Explicitly set identical group keys before joining. For example, keep grouping by `site` and `device_id`:

```flux
temperature =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "temperature_c")
        |> group(columns: ["site", "device_id"])

pressure =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "pressure_bar")
        |> group(columns: ["site", "device_id"])
```

Both streams now have the group key `[site, device_id]`. Tables with the same `site` and `device_id` are paired with each other; `on` then checks `_time` to find matching records.

Do not apply `group()` mechanically. If the group key includes `device_id`, two tables from different devices will never be paired—even when you want to keep unmatched records from a device present on only one side. If the goal is an outer join that preserves groups appearing in only one stream, remove the grouping dimensions that prevent table pairing and move them into `on`, or prepare a smaller common group key. Combining too much data into one table can increase memory usage and join cost.

### 3.4. `as` must preserve group key columns

`join.inner()`, `join.left()`, `join.right()`, and `join.full()` require `as` to construct the output record. Columns belonging to the group key must be returned with the same values as in both inputs; do not modify or drop them.

For instance, if the group key is `[site, device_id]`, the output must retain `site` and `device_id`. Record update syntax `{l with ...}` is often convenient because it keeps columns from the left side and adds or overwrites columns taken from the right:

```flux
as: (l, r) => ({
    l with
    pressure_bar: r._value,
})
```

If you construct a new record manually, be sure to include all group key columns in the record. If group key columns are missing or altered, the join can return an error or produce incorrect results.

## 4. Join Types and How to Choose

The modern `join` package (Flux 0.172.0 and later) provides four main join types. Import the package:

```flux
import "join"
```

| Type | Which records are kept? | When to use? |
| --- | --- | --- |
| `join.inner()` | Only records with matching pairs on both sides | Only analyzing timestamps where both measurements exist |
| `join.left()` | All records from the left; right side added when matched | Keeping the primary measurement schedule and enriching with secondary info if present |
| `join.right()` | All records from the right; left side added when matched | Keeping the full event/device list from the right side |
| `join.full()` | All records from both sides; matching pairs combined | Reconciling two sources and finding data present on only one side |

### 4.1. Inner join: keep only complete pairs

Continuing the temperature and pressure example. Both streams have been filtered and group-key aligned as in Section 3:

```flux
import "join"

join.inner(
    left: temperature,
    right: pressure,
    on: (l, r) => l._time == r._time,
    as: (l, r) => ({
        _time: l._time,
        site: l.site,
        device_id: l.device_id,
        temperature_c: l._value,
        pressure_bar: r._value,
    }),
)
    |> sort(columns: ["_time"])
```

`on` checks only the timestamp because `site` and `device_id` are already in the group key; a left table is paired only with a right table that has the same group key instance. If the group key does not contain the identifying tags, those tags must be included in `on` to avoid accidentally pairing different devices.

Inner join is appropriate when the analysis requires both values, such as correlating temperature and pressure at the exact same timestamp. It is unsuitable if the goal is detecting missing messages, because records without a counterpart are dropped from the result.

### 4.2. Left outer join: keep the entire left stream

If temperature is the primary measurement schedule and pressure is supplementary data:

```flux
join.left(
    left: temperature,
    right: pressure,
    on: (l, r) => l._time == r._time,
    as: (l, r) => ({
        _time: l._time,
        site: l.site,
        device_id: l.device_id,
        temperature_c: l._value,
        pressure_bar: r._value,
    }),
)
    |> sort(columns: ["_time"])
```

The output still includes the row at 08:00:10Z. The `pressure_bar` column in that row is `null` because there is no matching pressure record. In a left join, `l` is always a real record; `r` may be a default record whose non-group-key columns are `null`. Therefore, read key/base columns from `l` and accept that columns read from `r` can be `null`.

### 4.3. Right outer join: keep the entire right stream

Right join is symmetric to left join. For example, if the pressure stream is the schedule to preserve:

```flux
join.right(
    left: temperature,
    right: pressure,
    on: (l, r) => l._time == r._time,
    as: (l, r) => ({
        _time: r._time,
        site: r.site,
        device_id: r.device_id,
        temperature_c: l._value,
        pressure_bar: r._value,
    }),
)
```

In a right join, `r` is always a real record; `l` may be a default record. Thus the output should take keys and base columns from `r`; `l._value` may be `null`.

### 4.4. Full outer join: keep both sides

Full outer join preserves records from both streams. When no match exists, one side is substituted with a default record. The example below uses two small tables to highlight single-sided records:

```flux
import "array"
import "join"

left =
    array.from(rows: [
        {_time: 2026-12-07T08:00:00Z, device_id: "pump-07", temperature_c: 38.4},
        {_time: 2026-12-07T08:00:10Z, device_id: "pump-08", temperature_c: 39.1},
    ])
        |> group()

right =
    array.from(rows: [
        {_time: 2026-12-07T08:00:00Z, device_id: "pump-07", pressure_bar: 2.1},
        {_time: 2026-12-07T08:00:20Z, device_id: "pump-09", pressure_bar: 1.9},
    ])
        |> group()

join.full(
    left: left,
    right: right,
    on: (l, r) =>
        l.device_id == r.device_id and
        l._time == r._time,
    as: (l, r) => {
        device = if exists l.device_id then l.device_id else r.device_id
        timestamp = if exists l._time then l._time else r._time

        return {
            _time: timestamp,
            device_id: device,
            temperature_c: l.temperature_c,
            pressure_bar: r.pressure_bar,
        }
    },
)
    |> sort(columns: ["_time"])
```

The result has three rows:

| `device_id` | `_time` | `temperature_c` | `pressure_bar` |
| --- | --- | ---: | ---: |
| pump-07 | 08:00:00Z | 38.4 | 2.1 |
| pump-08 | 08:00:10Z | 39.1 | null |
| pump-09 | 08:00:20Z | null | 1.9 |

With a full join, either `l` or `r` can be a default record depending on the row. Never assume one side always exists; use `exists` to pull keys from whichever record has values. Unmatched measurement fields remain `null` to clearly represent missing data.

## 5. Time-Based Joins and Data with Different Frequencies

### 5.1. `join.time()` performs exact timestamp matching

If both streams have a `_time` column, you can use the `join.time()` helper:

```flux
import "join"

join.time(
    left: temperature,
    right: pressure,
    as: (l, r) => ({
        _time: l._time,
        site: l.site,
        device_id: l.device_id,
        temperature_c: l._value,
        pressure_bar: r._value,
    }),
)
```

`join.time()` is a convenience wrapper for joining on `l._time == r._time`; it defaults to an inner join and supports `method` set to `left`, `right`, or `full`. Both streams must still have compatible group keys.

**There is no automatic near-timestamp matching in `join.time()`.** A point at 08:00:10Z does not match 08:00:00Z merely because they are 10 seconds apart. If devices have clock skew, emit at different cadences, or have timestamps with different precisions, an exact join will leave unmatched records.

### 5.2. Normalize frequencies before joining

When business requirements allow comparison over 30-second windows, you can aggregate each stream into the same windows beforehand:

```flux
temperature30s =
    from(bucket: "factory")
        |> range(start: -6h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "temperature_c")
        |> aggregateWindow(every: 30s, fn: mean, createEmpty: false)
        |> group(columns: ["site", "device_id"])

pressure30s =
    from(bucket: "factory")
        |> range(start: -6h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "pressure_bar")
        |> aggregateWindow(every: 30s, fn: mean, createEmpty: false)
        |> group(columns: ["site", "device_id"])
```

Then join the two streams on `_time`. Choose `every`, `fn`, and window boundaries according to business semantics; a 30-second mean can mask a brief temperature spike. `createEmpty: false` does not generate rows for windows with no data, so nulls or missing pairs can still occur.

If you need nearest-timestamp matching within a tolerance (e.g., ±5 seconds), `join.time()` does not perform a nearest-neighbor join. You must normalize timestamps/windows first, or handle tolerance-based matching in an appropriate system/language. Do not arbitrarily round timestamps if the time offset carries measurement significance.

### 5.3. Check whether join keys are unique

If multiple records on each side share the same `device_id` and `_time`, a single key can match multiple records. The join can then produce multiple row combinations for the same key, increasing the row count unexpectedly. Before joining, determine the grain of the data:

- One record per device and timestamp?
- Or are there additional `sensor`/`channel`/`phase` dimensions to include in the key?
- Should you aggregate or deduplicate beforehand?

The join key must accurately reflect the identity of a single observation. Do not join solely on `_time` if multiple devices report data at the same timestamp.

## 6. Union: Appending Multiple Streams Without Pairing

### 6.1. `union()` preserves records as-is

`union()` accepts two or more streams:

```flux
union(tables: [streamA, streamB])
```

The function creates an output stream whose schema is the union of the input schemas. It does not pair rows with matching keys, does not deduplicate records, and does not automatically sort the result. Records retain their original values; tables are organized according to their existing group keys.

If two streams have different group key instances, they may remain in separate tables after unioning. To merge records into the same table, explicitly adjust the group key using `group()`. When both inputs share a column name, ensure data types are compatible; if one side lacks a column, its value may be `null` in the corresponding records.

### 6.2. Unioning two fields then pivoting into a wide table

This is a common approach when two fields come from the same bucket and measurement and need to sit side by side:

```flux
temperature =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "temperature_c")
        |> group(columns: ["site", "device_id"])

pressure =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "pressure_bar")
        |> group(columns: ["site", "device_id"])

union(tables: [temperature, pressure])
    |> group(columns: ["site", "device_id"])
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> sort(columns: ["_time"])
```

`union()` appends the temperature and pressure records; `pivot()` uses `_field` values as column names and `_value` as cell values. Because the group key contains only `site` and `device_id`, both fields can reside in the same table to pivot by timestamp.

If pressure has no record at a temperature timestamp, the `pressure_bar` column in that row will be `null` after pivoting. `union()` does not behave like an inner join, so it does not drop temperature rows missing pressure.

### 6.3. Unioning multiple sources with the same schema

For example, two regional buckets with the same measurement/field structure:

```flux
north =
    from(bucket: "factory_north")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "cpu")
        |> set(key: "region", value: "north")

south =
    from(bucket: "factory_south")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "cpu")
        |> set(key: "region", value: "south")

union(tables: [north, south])
    |> group(columns: ["region", "host", "_field"])
    |> sort(columns: ["_time"])
```

Each record remains a CPU metric; the `region` tag identifies the source. To aggregate both regions together, change the group key to the dimensions you want to retain. Do not use an empty `group()` unless you intentionally want to combine all devices/fields into one large table.

### 6.4. Output ordering after union

`union()` does not preserve row order within tables. If downstream consumers require chronological ordering, call `sort(columns: ["_time"])` after unioning and after any `group()` operations that might alter row order. Never assume the first stream always appears before the second stream in the output.

## 7. Missing Data, Nulls, and Unmatched Tables

### 7.1. Distinguishing three situations

| Situation | Meaning | Symptom |
| --- | --- | --- |
| No matching record | A record exists on one side without a counterpart satisfying `on` | Inner join drops the record; outer join can keep it and fill the missing side with `null` |
| Column has `null` value | Record exists, but the column value is unknown/missing | Calculations and comparisons may return `null` |
| No matching table/group key instance on the other side | Stream lacks a table matching the group key instance under evaluation | Join may not pair that table; outer join does not synthesize a missing group table |

`null` is not `0`, an empty string, or an application default. If replacing `null` with `0`, there must be a business rule establishing that "no measurement" equals "measured 0"; most telemetry does not make that assumption.

### 7.2. Default records in outer joins

In left/right/full outer joins, when a record has no counterpart, the `join` package passes a **default record** into `as`. The default record has the same schema as the corresponding table, except only group key columns have values; all remaining columns are `null`.

Implications:

- With `join.left()`, `l` is always a real record; `r` may be a default record.
- With `join.right()`, `r` is always a real record; `l` may be a default record.
- With `join.full()`, either `l` or `r` may be a default record, though never both simultaneously.

Therefore, in a full join, if `device_id` or `_time` is not in the group key, check `exists` before reading a value from either side:

```flux
as: (l, r) => {
    id = if exists l.device_id then l.device_id else r.device_id
    ts = if exists l._time then l._time else r._time

    return {
        _time: ts,
        device_id: id,
        left_value: l._value,
        right_value: r._value,
    }
}
```

The `left_value` and `right_value` columns may still be `null` because they represent genuinely missing measurements; only the keys identifying the row need to be taken from whichever side has a value.

### 7.3. Outer joins only process table pairs with matching group key instances

A common misconception: outer joins preserve unmatched records **within paired tables**. The `join` package compares only tables with the same group key instance. If `device_id` is in the group key and the entire table for `pump-09` does not exist in the left stream, there is no table pair on which to perform an outer join for `pump-09`.

If you need to keep groups that exist in only one stream, consider:

1. Using a smaller common group key (e.g., removing `device_id` from the group key) so tables get paired, and putting `device_id` in `on`.
2. Using a full outer join to preserve unmatched records.
3. Re-grouping by `device_id` after joining if needed.

This approach can produce larger tables; filter by time and trim unnecessary columns/records before ungrouping or regrouping.

### 7.4. An empty stream is a distinct case

If either input is a completely empty stream (zero tables), functions in the `join` package may fail with `cannot join on an empty table`. This differs from a table containing records that simply have no matches.

First verify why the stream is empty: overly narrow time range, wrong filter, missing measurement/field, or a source that has not sent data. Only when the business case genuinely requires joining against an empty side should you construct a dummy table with `array.from()` and `union()` and then filter out the dummy record after joining. The dummy table must have group key columns compatible with the other stream; this is an advanced technique and should not be used to mask filter or data-source bugs.

## 8. Diagnosing Join and Union Errors

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Join returns an empty stream even though both sides have data | Group keys differ or no matching group key instances exist | Check group keys; use `group()` to align both sides |
| Joining two fields from the same measurement yields no rows | `_field` is still in the group key and differs across the two streams | Remove `_field` from the group key before joining |
| Right-side column is all `null` in a left join | No records share matching keys/timestamps, or group keys mismatch | Inspect group key instances and the `on` condition |
| Error `table is missing column` | `on` references a column absent from one input | Verify schemas and column names of both streams |
| Error `record is missing label` | `on` or `as` reads a column absent from the record/default record | In outer joins, check `exists` before reading potentially missing values |
| Error `cannot join on an empty table` | One input is a completely empty stream with no tables | Check filters/time range; only add a dummy table intentionally |
| Join produces unexpectedly large row count | Non-unique join keys where one key matches multiple rows on both sides | Check data grain; add distinguishing keys or aggregate beforehand |
| Union returns many tables | Group key instances still differ | Use `group()` with the shared dimensions you want to preserve |
| Union/pipeline has scrambled time order | `union()` and `group()` do not guarantee sort order | Add `sort(columns: ["_time"])` after transformations |
| Full join loses ID or timestamp | Output `as` reads keys from only one side | Use `exists` to pick keys from whichever side has a value |

### 8.1. Inspect group keys with `keys()`

When unsure why two streams fail to pair, inspect each side's group key:

```flux
temperature
    |> keys()

pressure
    |> keys()
```

`keys()` returns the column names belonging to each table's group key. Compare the outputs from both sides; if `_field` appears on both with different values, or one side keeps `_measurement`/`_start` while the other dropped it, align them before joining.

### 8.2. Debug layer by layer instead of changing everything at once

1. Run `temperature` and `pressure` independently to confirm each stream has records.
2. Inspect group keys using `keys()`.
3. Verify that columns used in `on` exist and have compatible types.
4. Check record counts and key uniqueness.
5. Test an inner join on a simple key first, then add remaining conditions.
6. Once the inner join works, switch to left/full outer if unmatched records must be preserved.
7. Verify that `as` preserves group keys and handles default records properly.

This workflow separates source data issues from table-pairing bugs or output schema mistakes.

## 9. Choosing an Approach and Optimizing Performance

### 9.1. Choose join when horizontal pairing is truly required

Use the `join` package when:

- Two streams have different schemas and must be combined into new records.
- Data comes from two sources, such as InfluxDB and SQL/CSV.
- Unmatched records must be preserved via left/right/full outer joins.
- The join key is an explicit business key such as device ID, order ID, or timestamp.

Use `union()` when:

- You want to concatenate multiple streams with compatible schemas.
- You want to preserve records as-is and process them as a single stream.
- Two fields from the same source need reshaping via `pivot()`.
- You do not need to align a left row with a right row.

### 9.2. Reduce data before combining

A join must compare tables and records across both sides. Minimize work before calling join:

1. Place `range()` early to restrict the time span.
2. Filter `_measurement`, `_field`, tags, and business conditions as early as possible.
3. Use `keep()` or `drop()` to remove columns unnecessary for keys or output.
4. Pre-aggregate if business logic operates on windowed data rather than raw points.
5. Normalize group keys to the smallest set of columns that still preserves identity.
6. Ensure join keys uniquely identify records to avoid unintended many-to-many joins.

Do not drop a group key column before checking how it affects table pairing and `as`. If the output needs a tag to identify a device, keep that tag in the group key or output record by design.

### 9.3. Avoid ungrouping too early

`group()` with no arguments or `group(columns: [])` creates an empty group key, pulling all data into a single table. This is helpful when you want an outer join to keep groups present on only one side, but it can create a very large table.

Ungroup only after:

- Restricting the time range and filtering data.
- Dropping unneeded fields/columns.
- Ensuring the join key can be compared at the record level.
- Measuring actual stream size and resource usage.

If you only need to pair within each site, keep `site` in the group key instead of merging all sites into one table.

### 9.4. Do not assume union is sorted

After `union()`, `group()`, or other transformations, record order may differ from the input. If charts or algorithms depend on chronological order, place `sort(columns: ["_time"])` at the end. Sorting an entire large stream is expensive; sort only after filtering and reducing data.

## 10. Legacy `join()` vs. the `join` Package in Flux 2.x

Flux had a legacy `join()` function in the `universe` namespace, which was deprecated starting in Flux 0.172.0 in favor of the `join` package:

```flux
import "join"

join.inner(
    left: leftStream,
    right: rightStream,
    on: (l, r) => l.id == r.id,
    as: (l, r) => ({l with extra: r.extra}),
)
```

The new package provides `join.inner()`, `join.left()`, `join.right()`, `join.full()`, and `join.time()`. The legacy `join()` supports only inner joins and has different semantics and output schemas; do not mix legacy syntax with the new package in the same example.

The `join` package functions require Flux 0.172.0 or higher. InfluxDB OSS 2.x releases ship with different Flux runtime versions; when deploying to older servers, verify the bundled Flux version and function availability before using the new API. `union()` has been a standard function since Flux 0.7.0.

## 11. Hands-On Lab: Joining Temperature, Pressure, and Device Metadata

This lab uses a test bucket `factory` in InfluxDB OSS 2.x. It assumes measurement `sensor_readings` with tags `site`, `device_id` and fields `temperature_c`, `pressure_bar`. All queries below are read-only.

### Step 1 — Create two streams and inspect group keys

```flux
temperature =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "temperature_c")

pressure =
    from(bucket: "factory")
        |> range(start: -1h)
        |> filter(fn: (r) => r._measurement == "sensor_readings")
        |> filter(fn: (r) => r._field == "pressure_bar")

temperature |> keys()
pressure |> keys()
```

Note the group keys on both sides. Identify why differing `_field` values prevent `join` from pairing tables even when tags and timestamps match.

### Step 2 — Align group keys and run an inner join

```flux
import "join"

temperature =
    temperature
        |> group(columns: ["site", "device_id"])

pressure =
    pressure
        |> group(columns: ["site", "device_id"])

join.inner(
    left: temperature,
    right: pressure,
    on: (l, r) => l._time == r._time,
    as: (l, r) => ({
        _time: l._time,
        site: l.site,
        device_id: l.device_id,
        temperature_c: l._value,
        pressure_bar: r._value,
    }),
)
    |> sort(columns: ["_time"])
```

Record the output row count and compare it with the row counts of each individual stream. Explain why unmatched timestamps were dropped.

### Step 3 — Switch inner join to left join

Keep the same inputs and change the function to `join.left()`. Find a timestamp that has temperature but no pressure. Verify whether `pressure_bar` in that row is `null`.

### Step 4 — Try union and pivot

```flux
union(tables: [temperature, pressure])
    |> group(columns: ["site", "device_id"])
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> sort(columns: ["_time"])
```

Compare the row count and schema with the inner join and left join outputs. Explain why `union` preserves records from both fields, while `pivot` merely reshapes them into columns.

### Step 5 — Simulate a group key mismatch

In the `pressure` stream, remove `group(columns: ["site", "device_id"])` while keeping `group()` on `temperature`. Run the join and observe the result. Restore matching group keys, then try keeping `_field` in both streams' group keys to observe two non-matching group key instances.

### Step 6 — Answer operational questions

1. If temperature and pressure are reported at different frequencies, is inner join suitable for computing alerts? Why or why not?
2. If you need to keep every temperature reading, should you use left join or full join?
3. If you want to find devices reporting only one metric, should the group key retain `device_id` or move it into the predicate? Analyze the table-size tradeoff.
4. If one input has zero tables in the time range, what should you check before adding a dummy table?
5. When two streams share the same schema and only need vertical concatenation, why is `union` usually simpler than `join`?

## 12. Official Documentation for Verification

1. [Join data with Flux](https://docs.influxdata.com/flux/v0/join-data/): input stream requirements, group key, `on` predicate, `as` output function, and join types.
2. [Flux join package](https://docs.influxdata.com/flux/v0/stdlib/join/): `join.inner()`, `join.left()`, `join.right()`, `join.full()`, default records, and nulls.
3. [Troubleshoot join operations](https://docs.influxdata.com/flux/v0/join-data/troubleshoot-joins/): mismatched group keys, missing columns/labels, and empty input stream errors.
4. [join.time() function](https://docs.influxdata.com/flux/v0/stdlib/join/time/): joining on `_time` and inner/left/right/full methods.
5. [union() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/union/): output schema, group keys, output ordering, and comparing union vs. join.
6. [group() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/group/): changing group keys and note that `group()` does not guarantee sort order.
7. [Perform a full outer join](https://docs.influxdata.com/flux/v0/join-data/full-outer/): handling default records and selecting keys from the populated side.
8. [Flux join() function (deprecated)](https://docs.influxdata.com/flux/v0/stdlib/universe/join/): history of legacy `join()` and recommendation to use the `join` package.

**Key Takeaway:** `join` pairs records by key, but compares only tables with matching group key instances; `on` specifies which records match and `as` defines the output schema. Inner joins drop unmatched records; outer joins keep them, though missing-side columns may be `null`. `union()` appends streams and preserves original records without pairing rows by key or guaranteeing order; use `sort()` when needed. When two fields from the same source need to sit side by side, consider `union()` + `pivot()` before building a complex join.