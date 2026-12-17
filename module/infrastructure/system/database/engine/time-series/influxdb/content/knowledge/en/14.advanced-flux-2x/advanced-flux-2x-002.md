# pivot() to Bring Multiple Fields into a Single Record

> **Chapter:** Advanced Flux (2.x). **Scope:** Use the `pivot()` function in InfluxDB 2.x Flux to transform data from long format (each field as a row) to wide format (each field as a column), bringing multiple fields with the same time and identity keys into a single record for calculation, filtering, or returning results to applications. This lesson focuses on `rowKey`, `columnKey`, `valueColumn`, group keys, timestamps, missing values, and performance. This is a query-time transformation; it does not alter the data schema stored in the bucket.

## 1. Why Is pivot() Needed?

An InfluxDB point can contain multiple fields—for example, an HVAC controller sending `supply_kw` and `return_kw` at the same timestamp. When queried with Flux, data is normally in long format: field names sit in the `_field` column, while values sit in `_value`.

| _time | device | _field | _value |
|---|---|---|---:|
| 10:00:00 | ahu-01 | supply_kw | 12.5 |
| 10:00:00 | ahu-01 | return_kw | 8.1 |
| 10:01:00 | ahu-01 | supply_kw | 13.2 |
| 10:01:00 | ahu-01 | return_kw | 8.4 |

In this shape, each row has only one `_value`. To calculate the power difference, we need both values on the same row. `pivot()` rotates `_field` values into column names:

| _time | device | supply_kw | return_kw |
|---|---|---:|---:|
| 10:00:00 | ahu-01 | 12.5 | 8.1 |
| 10:01:00 | ahu-01 | 13.2 | 8.4 |

After pivoting, you can compute `net_kw = supply_kw - return_kw` using `map()`, filter out records missing a field, or shape the output for dashboards/APIs.

**Keep in mind:** `pivot()` does not search for the nearest value, does not interpolate timestamps, and does not rewrite stored data. It aligns rows strictly by the keys you specify; timestamps must match on the exact time value to land on the same row.

### Learning Objectives

After completing this lesson, you will be able to:

- Explain the difference between long format and wide format in Flux results.
- Choose the right `rowKey`, `columnKey`, and `valueColumn`.
- Predict the group key and remaining columns after a pivot.
- Preserve tags such as `site`, `device`, and `_measurement` when combining multiple fields.
- Perform cross-field calculations after pivoting using `map()`.
- Handle mismatched timestamps, missing fields, duplicate row/column pairs, and wide schemas.
- Know when to use `pivot()`, and when to use `join()` or normalize timestamps beforehand.

## 2. Three Parameters That Determine Output Shape

The function takes the form:

```flux
data
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

### 2.1. rowKey: which columns identify a single output row

`rowKey` is the list of columns used to uniquely identify a row in each output table. Typically, when combining multiple fields from the same point, `rowKey` is `["_time"]`.

If each device has its own data and the group key still contains the `device` tag, `_time` alone may suffice because each device resides in a separate table. However, if you have removed `device` from the group key via `group()`, you must add `device` to `rowKey` so devices are not mixed together:

```flux
|> group(columns: ["site"])
|> pivot(
    rowKey: ["_time", "_measurement", "device"],
    columnKey: ["_field"],
    valueColumn: "_value"
)
```

In this example, each row is identified by time, measurement, and device; `site` remains in the group key. If `device` is omitted from both the group key and `rowKey`, two devices sharing a timestamp can be collapsed into the same row and the same cell.

### 2.2. columnKey: which values become column names?

`columnKey` specifies the source column(s) containing the values used to generate new column names. For typical InfluxDB data, `columnKey: ["_field"]` turns:

- `_field = "supply_kw"` into column `supply_kw`.
- `_field = "return_kw"` into column `return_kw`.
- `_field = "temperature_c"` into column `temperature_c`.

You can also use multiple columns in `columnKey`. For example:

```flux
|> pivot(
    rowKey: ["_time"],
    columnKey: ["_field", "phase"],
    valueColumn: "_value"
)
```

If `_field` is `voltage` and `phase` is `L1`, the generated column name is formed by joining the values with an underscore: `voltage_L1`. With multiple `columnKey` columns, design values so concatenated names are unambiguous; two different combinations could produce the same name if values already contain underscores.

### 2.3. valueColumn: which values populate the cells?

`valueColumn` specifies the column containing the data to place into the wide table's cells. When reading InfluxDB via `from()`, values typically reside in `_value`, so use:

```flux
valueColumn: "_value"
```

If the stream has already been transformed and the values to pivot live in another column, specify that column name. The `valueColumn` is dropped from the output table's group key and its values are moved into the new columns.

### 2.4. Quick overview of the three parameters

| Parameter | Question to Answer | Common Example |
|---|---|---|
| `rowKey` | Which values make two records belong to different rows? | `["_time"]` |
| `columnKey` | Which values determine the new column names? | `["_field"]` |
| `valueColumn` | Which column supplies the values for the cells? | `"_value"` |

If you choose the wrong `rowKey`, multiple devices can be merged into one row. If you choose the wrong `columnKey`, data will not be rotated by field as intended. If you choose the wrong `valueColumn`, output columns may contain labels instead of measured values.

## 3. Group Key Determines Which Data Gets Combined

This is the most common source of confusion when using `pivot()`. Flux processes a **stream of tables**. Each table has a group key; rows within a table share the same values for the group key columns. `from()` by default usually groups by series, including measurement, tags, and field key.

### 3.1. pivot() preserves the group key, except for the columns used for pivoting

The output table's group key equals the input group key minus the columns in `columnKey` and `valueColumn`. With the standard pattern:

- `_field` is removed from the group key because it is used as `columnKey`.
- `_value` is no longer a group key column because it is used as `valueColumn`.
- `_measurement`, `site`, `device`, and other tags are retained if they remain in the group key.
- Columns that are not in the group key and not in `rowKey`, `columnKey`, or `valueColumn` are dropped from the result.

Therefore, pivoting on `_field` brings rows of multiple fields into the same output table, while remaining tags continue to separate tables by device/site. You do not always have to call `group()` before `pivot()`; change the group key only when you want to alter how tables are partitioned.

### 3.2. Keeping each device in its own table

This is a common, safe pattern for metrics:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "hvac" and
        (r._field == "supply_kw" or r._field == "return_kw")
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

Tags such as `site` and `device` remain in the group key. The result has one table per remaining measurement/tag group; each table contains the fields rotated into columns. During calculations, `map()` runs within each table so values from one device are never mixed with another.

### 3.3. Combining multiple devices into one table while preserving identity

If you want one table per site, set the group key to `site` and include the remaining distinguishing dimensions in `rowKey`:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "hvac")
    |> filter(fn: (r) =>
        r._field == "supply_kw" or r._field == "return_kw"
    )
    |> group(columns: ["site"])
    |> pivot(
        rowKey: ["_time", "_measurement", "device"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

Here:

- `site` is the group key, so each site still gets its own table.
- `device` is no longer in the group key after `group(columns: ["site"])`, so it is added to `rowKey`.
- `_measurement` is also explicitly preserved in `rowKey`.
- `_field` becomes the column names.

If you use an empty `group()` to combine all data into a single table, `rowKey` must include every dimension you want to preserve, such as `["_time", "_measurement", "site", "device"]`. Only do this when a single unified table is truly needed; combining overly wide datasets can increase memory consumption and column count.

## 4. Practical Pattern: Combining Fields and Computing on the Same Record

### 4.1. From long data to wide data

Suppose an `hvac` measurement has two fields, `supply_kw` and `return_kw`. The queried data before `pivot()` looks like this:

| _time | _measurement | site | device | _field | _value |
|---|---|---|---|---|---:|
| 10:00 | hvac | hcm | ahu-01 | supply_kw | 12.5 |
| 10:00 | hvac | hcm | ahu-01 | return_kw | 8.1 |
| 10:01 | hvac | hcm | ahu-01 | supply_kw | 13.2 |
| 10:01 | hvac | hcm | ahu-01 | return_kw | 8.4 |

Full query:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "hvac" and
        (r._field == "supply_kw" or r._field == "return_kw")
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({
        r with
        net_kw: r.supply_kw - r.return_kw
    }))
```

Result after `pivot()` and `map()`:

| _time | site | device | supply_kw | return_kw | net_kw |
|---|---|---|---:|---:|---:|
| 10:00 | hcm | ahu-01 | 12.5 | 8.1 | 4.4 |
| 10:01 | hcm | ahu-01 | 13.2 | 8.4 | 4.8 |

`map()` accesses each row's record `r`. The `{r with ...}` syntax preserves existing columns and adds or replaces `net_kw`. If you construct a new record without keeping `r`, required tags/metadata can be lost.

### 4.2. Query only the fields you need

Do not pivot all fields of a measurement if the calculation only requires two fields. Filter beforehand:

```flux
|> filter(fn: (r) =>
    r._field == "supply_kw" or
    r._field == "return_kw"
)
```

This reduces the number of rows processed, the number of columns generated, and the memory needed for the wide table. If more fields are needed later, add explicit conditions instead of removing the filter.

### 4.3. Computing multiple metrics from pivoted columns

Once you have the `supply_kw`, `return_kw`, and `fan_kw` columns, you can compute multiple metrics:

```flux
|> map(fn: (r) => ({
    r with
    net_kw: r.supply_kw - r.return_kw,
    total_kw: r.supply_kw + r.fan_kw,
    efficiency_ratio: r.return_kw / r.supply_kw
}))
```

These calculations require the corresponding fields to exist and have compatible numeric types. If a field might be missing, handle that case before accessing it; do not assume every timestamp has every field present.

## 5. Timestamps, Missing Values, and Duplicate Records

### 5.1. Timestamps must match to land on the same row

`pivot()` does not align by "proximity". With `rowKey: ["_time"]`, two fields are placed in the same row only when their `_time` values are equal.

| _time | _field | _value |
|---|---|---:|
| 10:00:00.000 | supply_kw | 12.5 |
| 10:00:00.200 | return_kw | 8.1 |

These two rows produce two different timestamps; the output does not have a single row containing both columns. A common cause is two collectors sampling slightly out of phase or timestamps being generated independently at the sources.

There are two normalization approaches depending on data semantics:

**Truncate timestamps to the same resolution** when the offset is small and grouping into the same second/minute is acceptable:

```flux
data
    |> truncateTimeColumn(unit: 1s)
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

`truncateTimeColumn()` snaps timestamps to the start of the chosen time unit. Be careful: two distinct samples can be snapped to the same timestamp, creating duplicate row/column pairs.

**Aggregate into a common window** when each field has a different sampling rate or a representative per-minute value is needed:

```flux
data
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false
    )
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
```

Choose `mean`, `last`, `max`, or whichever function fits the business logic. `mean` suits continuous measurement signals; `last` may suit latest state; `max` suits tracking peaks. Do not normalize timestamps just to make a query succeed if doing so destroys the temporal meaning of the measurement.

### 5.2. A field missing at a timestamp produces a null value

If a timestamp has `supply_kw` but lacks `return_kw`, the `return_kw` column in the pivoted row will be `null`. `pivot()` does not fill in `0`, carry forward the previous timestamp's value, or interpolate.

You can compute only for rows that have both fields present:

```flux
|> filter(fn: (r) =>
    exists r.supply_kw and exists r.return_kw
)
|> map(fn: (r) => ({
    r with
    net_kw: r.supply_kw - r.return_kw
}))
```

`exists` checks whether a field has a value in the row. This filter excludes incomplete rows from the calculation. If you need to retain rows for data-quality reporting, keep the pivoted output separately and count/flag missing rows instead of deleting them.

Do not automatically replace `null` with `0` if `0` has business meaning. For instance, `return_kw = 0` could be a valid reading, whereas `null` means the collector has not sent a sample.

### 5.3. Multiple values for the same rowKey/columnKey pair

Each output cell is identified by a `rowKey` and `columnKey` combination. If the input contains multiple rows with the same combination, `pivot()` uses **the last value encountered** among the input rows for that cell.

This can happen when:

- Two sources are combined with `union()` before pivoting and both produce a field for the same device/time.
- Earlier transformations produce multiple records with the same key.
- `truncateTimeColumn()` snaps two distinct samples onto the same timestamp.
- `rowKey` omits a distinguishing dimension such as `device` or `sensor_id`.

Do not rely on "last value" to implicitly select the newest sample if stream ordering is not semantically guaranteed. Establish a rule before pivoting: filter sources, aggregate by key, select `last()` over the appropriate group, or add the identifying dimension to `rowKey`.

### 5.4. A field is completely absent in the query range

Pivoted columns are generated from the `columnKey` values present in the input data. If the queried time range has no rows for the `return_kw` field, the `return_kw` column may not appear in the output schema. When `map()` references that column, the query can fail because the column does not exist.

Inspect the input data and time range before assuming a field is always present. You can check fields individually with `filter()` or restrict the query to the fields required by the pipeline. For production pipelines, the measurement schema and producer/consumer contract should define required fields.

## 6. Generated Column Names and Dynamic Schemas

### 6.1. columnKey can include multiple dimensions

If `columnKey` contains multiple columns, Flux concatenates the values in parameter order, separated by an underscore:

| _field | phase | Output Column Name |
|---|---|---|
| voltage | L1 | voltage_L1 |
| voltage | L2 | voltage_L2 |
| current | L1 | current_L1 |

Example:

```flux
|> pivot(
    rowKey: ["_time"],
    columnKey: ["_field", "phase"],
    valueColumn: "_value"
)
```

The order of columns in `columnKey` affects the resulting column names. Keep this order stable across query versions.

### 6.2. Avoiding ambiguous column names

Because column names are joined with underscores, two value combinations can collide:

| Combination 1 | Combination 2 | Concatenated Name |
|---|---|---|
| `["a_b", "c"]` | `["a", "b_c"]` | `a_b_c` |

If input data contains such values, the generated column may no longer uniquely represent the original combination. Prefer a single `columnKey` dimension if sufficient, or normalize/encode values before pivoting to prevent name collisions.

If a value in `columnKey` is `null`, the column label uses the string `null`. Do not rely on `null` as part of a column name if downstream consumers expect a stable schema.

### 6.3. Pivoting widens tables and can increase cost

The number of new columns scales with the number of unique `columnKey` combinations in each group. If `columnKey` is `_field` with 5 fixed fields, the schema is easy to manage. If it is a `device_id` tag with tens of thousands of values, `pivot()` can produce an extremely wide table and consume large amounts of memory.

Guidelines:

- Prefer pivoting on a small, meaningful set of fields.
- Filter time range, measurement, tags, and fields before pivoting.
- Do not use high-cardinality IDs as `columnKey` when the goal is simply combining a few fields.
- Only call `group()` across all data when a single unified table is truly needed and row keys are fully defined.
- If a dashboard only plots each field separately, do not pivot unless a calculation or visualization requires wide format.

## 7. When to Use pivot() vs. join()?

| Requirement | Appropriate Tool | Reason |
|---|---|---|
| Multiple fields from the same measurement, same device/time | `pivot()` | Rotates `_field` into columns within the same stream |
| A field whose categorical values need to become columns | `pivot()` | `columnKey` holds the tag/category label |
| Two independent sources, two buckets, or two measurements joined by key | `join()` | Two streams can be prepared separately and joined on shared columns |
| Simply concatenating results into one stream without row alignment | `union()` | Does not merge values into the same row |
| Calculations across fields turned into columns | `pivot()` then `map()` | `map()` accesses fields directly within the same record |

`pivot()` is not a general-purpose join. It takes a single value column (`valueColumn`) and spreads the labels in `columnKey` out into columns. If data arrives from two independent streams with separate join keys, prepare the two streams and use `join()` with an explicit join condition.

Conversely, there is no need to `join()` two queries just to combine `temperature` and `humidity` if both are already fields of the same measurement with matching timestamps/series. `pivot()` is shorter and directly expresses the reshape operation.

## 8. Self-Contained Lab: Pivoting Two Sensor Fields into One Record

This lab uses `array.from()` to generate synthetic Flux data—no bucket or token required. The goal is to observe long data, wide data, a row missing a field, and a post-pivot calculation.

### 8.1. Create sample data

Run in InfluxDB 2.x Flux Data Explorer:

```flux
import "array"

data = array.from(rows: [
    {_time: time(v: "2026-12-07T10:00:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-01", _field: "supply_kw", _value: 12.5},
    {_time: time(v: "2026-12-07T10:00:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-01", _field: "return_kw", _value: 8.1},
    {_time: time(v: "2026-12-07T10:01:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-01", _field: "supply_kw", _value: 13.2},
    {_time: time(v: "2026-12-07T10:01:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-01", _field: "return_kw", _value: 8.4},
    {_time: time(v: "2026-12-07T10:00:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-02", _field: "supply_kw", _value: 7.5},
    {_time: time(v: "2026-12-07T10:00:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-02", _field: "return_kw", _value: 5.2},
    {_time: time(v: "2026-12-07T10:01:00Z"), _measurement: "hvac", site: "hcm", device: "ahu-02", _field: "supply_kw", _value: 8.0}
])

data
    |> yield(name: "long")
```

The `long` output has seven rows: each row is one field at one timestamp for one device. Device `ahu-02` at 10:01 lacks the `return_kw` field.

### 8.2. Pivot and observe null values

Continue in the same script:

```flux
wide = data
    |> group(columns: ["_measurement", "site", "device"])
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )

wide
    |> yield(name: "wide")
```

Expected output:

| device | _time | supply_kw | return_kw |
|---|---|---:|---:|
| ahu-01 | 10:00 | 12.5 | 8.1 |
| ahu-01 | 10:01 | 13.2 | 8.4 |
| ahu-02 | 10:00 | 7.5 | 5.2 |
| ahu-02 | 10:01 | 8.0 | null |

Here `group()` creates one table per measurement/site/device combination. `pivot()` drops `_field` from the group key, so `supply_kw` and `return_kw` rows for the same device are combined. The `device` and `site` tags remain in the output.

### 8.3. Compute only when data is complete

```flux
wide
    |> filter(fn: (r) =>
        exists r.supply_kw and exists r.return_kw
    )
    |> map(fn: (r) => ({
        r with
        net_kw: r.supply_kw - r.return_kw
    }))
    |> yield(name: "complete_rows")
```

Result:

| device | _time | supply_kw | return_kw | net_kw |
|---|---|---:|---:|---:|
| ahu-01 | 10:00 | 12.5 | 8.1 | 4.4 |
| ahu-01 | 10:01 | 13.2 | 8.4 | 4.8 |
| ahu-02 | 10:00 | 7.5 | 5.2 | 2.3 |

The `ahu-02` row at 10:01 is excluded from the calculation because `return_kw` is missing; it still appears in the `wide` output for data quality inspection. This cleanly separates observing missing data from calculation decisions.

### 8.4. Try changing the keys

Change:

```flux
|> group(columns: ["_measurement", "site", "device"])
```

to:

```flux
|> group(columns: ["site"])
```

Each site is now a table. Because `device` and `_measurement` are no longer in the group key, they must be added to `rowKey`:

```flux
|> pivot(
    rowKey: ["_time", "_measurement", "device"],
    columnKey: ["_field"],
    valueColumn: "_value"
)
```

If `device` is omitted from `rowKey`, two devices sharing a timestamp can be merged. Try an empty `group()` and observe why both `site` and `device` must be included in `rowKey` to preserve them.

## 9. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| Multiple tables remain after pivot | Remaining tags in the group key partition the data into separate tables | Inspect the group key; only replace with `group()`/`group(columns: ...)` if merging is genuinely desired |
| Expected field column is missing | The field did not appear in the query range or was filtered out | Check `_field` before pivoting, measurement, time range, and source schema |
| Column exists but has null values | No matching row for the `rowKey` + `columnKey` pair | Check timestamps and missing fields; do not treat `null` as `0` |
| Two fields fail to combine | Timestamps are unequal or tags/group keys differ | Compare `_time` and tags; normalize timestamps or aggregate into a shared window |
| Data from two devices gets mixed | `device` was removed from the group key but missing from `rowKey` | Add the tag to `rowKey` or retain it in the group key |
| Cell values get overwritten | Multiple rows share the same `rowKey`/`columnKey` pair | Deduplicate/aggregate or add distinguishing dimensions to `rowKey` before pivoting |
| Confusing column names | Multiple `columnKey` columns concatenated with `_` | Normalize labels and check for collisions |
| High memory usage | Pivoting too many fields/columnKey values or grouping everything | Filter early, reduce columns, limit groups and time range |
| `map()` reports missing field | Column was not created in the table schema | Check whether the field appears in the query range; guard against missing schema before access |
| Incorrect results after `truncateTimeColumn()` | Multiple timestamps truncated to the same timestamp | Choose an appropriate unit; aggregate/deduplicate before pivoting |

## 10. Optimization Rules for Production Pipelines

1. **Limit data before pivoting:** place `range()` early and filter to the required measurement, tags, and `_field` values.
2. **Choose row keys intentionally:** typically `_time`; add `device`, `site`, and `_measurement` if they are not kept in the group key.
3. **Do not ungroup unconditionally:** an empty `group()` can pull large volumes of data into a single table; use it only when downstream logic requires that shape.
4. **Keep the column set small:** avoid pivoting high-cardinality tags into thousands of columns.
5. **Normalize timestamps according to business semantics:** use `truncateTimeColumn()` or `aggregateWindow()` only when collapsing multiple samples into the same timestamp/window is acceptable.
6. **Handle nulls explicitly:** distinguish missing data, zero, and stale values; choose `filter`/`fill` aligned with sensor semantics.
7. **Ensure one value per cell:** define a rule for duplicate row/column pairs before pivoting.
8. **Validate dynamic schemas:** generated columns depend on `columnKey` values present in the query range; never assume a field is always present.
9. **Preserve the record in map:** use `{r with ...}` so tags and metadata required by the output are not lost.
10. **Measure actual results:** compare row counts before/after, rows with missing fields, table counts, column counts, and query execution time.

## 11. Reinforcement Exercises

### Exercise 1 — Choosing the three parameters

You query two fields, `temperature_c` and `humidity_pct`, and want each timestamp as a row, each field as a column, and values drawn from `_value`. Write the `pivot` call.

**Answer:**

```flux
|> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
)
```

### Exercise 2 — Preserving the device tag

After `group(columns: ["site"])`, the table needs one row per timestamp and device. Which columns must be in `rowKey`?

**Answer:** At minimum `["_time", "device"]`; if multiple measurements exist in the same table, add `"_measurement"`. `site` remains in the group key and is preserved per table.

### Exercise 3 — Explaining null values

At 10:00, `temperature_c` is present, but `humidity_pct` is absent. After pivoting, is `humidity_pct` `0` or `null`? Why?

**Answer:** `null`, because there was no input row for that `rowKey`/`columnKey` pair. `pivot()` does not automatically replace missing values with `0`.

### Exercise 4 — Skewed timestamps

Field A has timestamp `10:00:00.100`, while field B has timestamp `10:00:00.800`. With `rowKey: ["_time"]`, will the two fields combine into the same row?

**Answer:** No. Different timestamps create different row keys. You can truncate to the same time unit or aggregate into a shared window, while evaluating the risk of collapsing multiple samples onto one key.

### Exercise 5 — Duplicate cell

Two rows share `_time=10:00`, `_field="temp"`, `device="d1"`, with `_value` values `28.1` and `28.4` respectively. What will `pivot` select and what should you do?

**Answer:** `pivot()` uses the last value encountered for the same `rowKey`/`columnKey` pair. Do not rely on uncontrolled stream ordering; deduplicate, aggregate, or establish source priority before pivoting.

### Exercise 6 — Choosing pivot vs. join

Two fields, `supply_kw` and `return_kw`, belong to the same measurement, device, and timestamp. Should you choose `pivot()` or `join()`?

**Answer:** `pivot()` is appropriate because this is a single stream with `_field` as the column dimension. `join()` is more suitable when two sources are prepared as separate streams and need to be joined on specific keys.

## 12. Pre-Deployment Checklist for pivot() in Queries

- [ ] Filtered to the correct bucket, time range, measurement, tags, and fields.
- [ ] `rowKey` uniquely identifies each row within every output table.
- [ ] `columnKey` includes only labels intended to become columns and causes no ambiguous column names.
- [ ] `valueColumn` points to the right value column.
- [ ] Understood the group key before/after pivoting and identified which tags are preserved.
- [ ] Timestamps of fields to combine match or have been intentionally normalized.
- [ ] Handled missing fields, nulls, and duplicate row/column pairs.
- [ ] Post-pivot column count stays within reasonable bounds.
- [ ] `map()` preserves original records and handles absent fields.
- [ ] Compared output row/table counts and values against the long-format data before pivoting.

## 13. Key Takeaways and Official References

- `pivot()` turns vertical values into horizontal columns; data changes only within the query stream.
- `rowKey` determines row identity; `columnKey` generates column names; `valueColumn` supplies cell values.
- The output group key keeps the input group key columns except `columnKey` and `valueColumn`. Other columns are dropped unless retained in the group key or `rowKey`.
- A `rowKey`/`columnKey` pair with no data produces `null`; if multiple values exist for the same pair, the last value encountered is used.
- To compute across multiple fields, typically filter the needed fields, pivot by `_time`/`_field`, and then calculate using `map()`.
- Timestamps must match to land on the same row; `truncateTimeColumn()` and `aggregateWindow()` can normalize time, but avoid losing data semantics.
- This lesson applies to Flux in InfluxDB 2.x; do not extrapolate Flux execution support to InfluxDB 3 products.

Official documentation:

1. [Flux — pivot() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/pivot/) — parameters, output group key, nulls, and handling duplicate row/column pairs.
2. [InfluxDB OSS 2.x — Use multiple fields in a calculation](https://docs.influxdata.com/influxdb/v2/query-data/common-queries/multiple-fields-in-calculations/) — filtering fields, pivoting by timestamp, and calculating with `map`.
3. [InfluxDB OSS 2.x — Flux data model](https://docs.influxdata.com/influxdb/v2/get-started/data-model/) — stream of tables, group key, table, row, and column.
4. [InfluxDB OSS 2.x — Group data](https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/) — modifying group keys and partitioning tables.
5. [InfluxDB OSS 2.x — Operate on timestamps with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/operate-on-timestamps/) — normalizing timestamps with `truncateTimeColumn()` to support pivot/join.
6. [InfluxDB OSS 2.x — FAQ](https://docs.influxdata.com/influxdb/v2/reference/faq/) — Flux data structure differences and using `pivot()`/`schema.fieldsAsCols()`.