# The `_time`, `_measurement`, `_field`, `_value`, `_start`, and `_stop` Columns

> **Chapter:** Flux Basics (2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Understand the six system columns commonly seen in Flux results when reading InfluxDB OSS 2.x; know which column describes the data point, which describes the schema, and which represents query boundaries; read the stream-of-tables structure and predict changes after `range()`, `filter()`, `group()`, and `pivot()`.

## 1. Why Do Flux Results Have So Many Underscore-Prefixed Columns?

A factory sensor sends two measurements: temperature and pressure. In InfluxDB, a point has a timestamp, measurement, tag set, and fields. When queried with Flux, data usually does not appear as a single row containing both `temperature_c` and `pressure_bar` like a relational table. Instead, Flux returns a **stream of multiple tables**; each row represents the value of one field at one point in time, while system columns tell you which measurement the row belongs to, which field it represents, and which query interval it falls within.

Example query:

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
```

The output includes familiar columns:

| Column | Role |
| --- | --- |
| `_time` | Timestamp of the **data point** |
| `_measurement` | Name of the measurement containing the point |
| `_field` | Name of the field represented in that row |
| `_value` | Value of the field at `_time` |
| `_start` | Start boundary of the `range()` interval |
| `_stop` | Stop boundary of the `range()` interval |

Tag columns such as `site`, `device_id`, and `host` also appear in the result. Tag names are preserved as-is without automatically adding an `_` prefix. The six columns above are commonly called **system columns** because Flux and standard library functions rely on them to interpret data.

After this lesson, learners can read a Flux row without confusing point timestamps with query boundaries; understand why `_value` changes type depending on `_field`; recognize how group keys split results into multiple tables; and know when to use `pivot()` to reshape long data into wide format.

## 2. Flux Returns a Stream of Tables, Not a Single Flat Table

The Flux data model consists of **records**, **columns**, **tables**, and a **stream of tables**:

- **Record:** a set of named values corresponding to one data row.
- **Column:** has a name and data type, such as `_time: time`, `_field: string`, `_value: float`.
- **Table:** a set of records sharing the same schema and identical values in the columns belonging to the group key.
- **Stream:** a stream of one or more tables; each table is distinguished by its group key.

A group key is the list of columns used to partition a stream into tables. Every row within the same table has the same value across all group key columns. For example, two different devices can produce two tables because `device_id` is a tag and is included in the group key.

When calling `from()` on an InfluxDB bucket, data is usually grouped by **series**: measurement, tag set, and field. After `range()`, the default group key typically includes:

```text
[_start, _stop, _field, _measurement, site, device_id]
```

The actual tag list depends on the data schema. `_time` and `_value` are usually **not** part of the default group key: they vary from row to row within a table.

Overview diagram:

```mermaid
flowchart TD
    A["from(bucket)"] --> B["Stream of tables"]
    B --> C["Table: measurement + tag set + field"]
    C --> D["Records / rows"]
    D --> E["_time: timestamp of data point"]
    D --> F["_value: field value"]
    C --> G["Group key: _start, _stop, _measurement, _field, tags"]
    H["range(start, stop)"] --> I["_start and _stop are added"]
    I --> G
```

**Important point:** a stream can contain multiple tables even when all tables share the same measurement. Do not read Flux results like a flat CSV while ignoring table/group key metadata; many aggregations run independently per table.

## 3. The Six System Columns and Their Exact Meanings

### 3.1. `_time` — Timestamp of the Data Point

`_time` has type `time`, storing the timestamp of **each record/data point**. This is when the event or measurement was recorded in InfluxDB; values are typically displayed in RFC3339 UTC and stored with nanosecond precision.

Example:

| `_time` | `_field` | `_value` |
| --- | --- | ---: |
| `2026-12-07T08:00:00Z` | `temperature_c` | 38.4 |
| `2026-12-07T08:00:10Z` | `temperature_c` | 38.6 |
| `2026-12-07T08:00:20Z` | `temperature_c` | 38.5 |

The three rows are three different measurement timestamps. When filtering by time with `range()`, Flux checks each record's `_time` value. `_time` does not mean when the query ran or when the data was read from the bucket.

### 3.2. `_measurement` — Measurement Name

`_measurement` is a `string` column holding the point's measurement name, such as `sensor_readings`, `cpu`, or `http_requests`. A bucket can hold multiple measurements; filter `_measurement` to select only the relevant data type:

```flux
from(bucket: "factory")
    |> range(start: -30m)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
```

Do not confuse `_measurement` with the bucket name. The bucket is the data source specified in `from(bucket: ...)`; the measurement is an attribute of each record inside that source.

### 3.3. `_field` — Represented Field Name

`_field` is a `string` column holding the **field key** of the current record. If a measurement has fields `temperature_c`, `pressure_bar`, and `online`, each field is represented as separate rows in Flux's long-form output model.

Example:

| `_time` | `_measurement` | `_field` | `_value` |
| --- | --- | --- | --- |
| `08:00:00Z` | `sensor_readings` | `temperature_c` | 38.4 |
| `08:00:00Z` | `sensor_readings` | `pressure_bar` | 2.1 |
| `08:00:00Z` | `sensor_readings` | `online` | true |

Filter `_field` before performing calculations to ensure data has the right type:

```flux
|> filter(fn: (r) => r._field == "temperature_c")
```

### 3.4. `_value` — Field Value

`_value` holds the **actual value** of the field at `_time`. The type of `_value` depends on the field being represented:

| `_field` | Example `_value` | Typical Type |
| --- | --- | --- |
| `temperature_c` | `38.4` | float |
| `packet_count` | `125` | integer |
| `online` | `true` | boolean |
| `state` | `"running"` | string |

Because multiple fields can be queried together, different tables can have `_value` with different types. Do not assume `_value` is always a float. For instance, `mean()` only applies to numeric data; keeping string or boolean fields in the stream and applying a numeric aggregate can cause type errors or unexpected results.

### 3.5. `_start` — Start Boundary of the Time Query

`_start` is added by `range()` and holds the start timestamp of the query interval. It is **not a record timestamp**. For `range(start: -1h)`, `_start` represents one hour prior to evaluation time `now()`.

Within a single table, `_start` usually has the same value in every row because it is part of the group key. If a query runs across multiple intervals or a stream is regrouped, this value may differ across tables.

### 3.6. `_stop` — Stop Boundary of the Time Query

`_stop` is the end boundary of the `range()` interval. When `stop` is omitted, `range()` defaults to `now()`. `_stop` is also not the timestamp of the last point in the result.

Example query:

```flux
from(bucket: "factory")
    |> range(
        start: 2026-12-07T08:00:00Z,
        stop: 2026-12-07T09:00:00Z,
    )
```

In the generated tables, `_start` is `08:00:00Z` and `_stop` is `09:00:00Z`; each record's `_time` might be `08:05:00Z`, `08:17:10Z`, or any time within that interval.

## 4. Distinguishing `_time` from `_start` and `_stop`

This is the most common confusion when reading Flux results:

| Column | Question Answered | Varies per Row? |
| --- | --- | --- |
| `_time` | When did the measurement/event occur? | Usually yes |
| `_start` | Where does the query interval begin? | Usually constant within a table |
| `_stop` | Where does the query interval end? | Usually constant within a table |

Suppose the query is:

```flux
from(bucket: "factory")
    |> range(start: 2026-12-07T08:00:00Z, stop: 2026-12-07T09:00:00Z)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
```

Illustrative partial output:

| `_start` | `_stop` | `_time` | `_measurement` | `_field` | `_value` |
| --- | --- | --- | --- | --- | ---: |
| 08:00Z | 09:00Z | 08:05Z | sensor_readings | temperature_c | 38.4 |
| 08:00Z | 09:00Z | 08:17Z | sensor_readings | temperature_c | 38.6 |
| 08:00Z | 09:00Z | 08:42Z | sensor_readings | temperature_c | 38.5 |

All three rows share `_start`/`_stop` while having three distinct `_time` values. If a chart plots `_start` instead of `_time`, all points collapse onto one timestamp; if `_stop` is used as the timestamp, data appears at the query end boundary instead of the measurement time.

`range()` uses a **start-inclusive, stop-exclusive** interval: a record with `_time == start` is kept; a record with `_time == stop` is excluded. This rule allows adjacent windows to be chained without double-counting points on boundaries.

## 5. How the Columns Appear Together in a Result Table

The six system columns do not work in isolation. Together they describe **which point**, **what type of data**, **what is measured**, **what value**, and **in what time window it was retrieved**.

Suppose bucket `factory` contains the following data:

| `_time` | `_measurement` | `site` | `device_id` | `_field` | `_value` |
| --- | --- | --- | --- | --- | ---: |
| 08:00:00Z | sensor_readings | plant-a | pump-07 | temperature_c | 38.4 |
| 08:00:00Z | sensor_readings | plant-a | pump-07 | pressure_bar | 2.1 |
| 08:00:10Z | sensor_readings | plant-a | pump-07 | temperature_c | 38.6 |
| 08:00:10Z | sensor_readings | plant-a | pump-07 | pressure_bar | 2.2 |

This is long-form representation: each row carries a single field value. Reading the first row:

- `_time = 08:00:00Z`: the measurement occurred at 08:00.
- `_measurement = sensor_readings`: the point belongs to the sensor measurement.
- `site = plant-a`, `device_id = pump-07`: tags identifying location and device.
- `_field = temperature_c`: the row describes the temperature field.
- `_value = 38.4`: temperature value at that time.
- `_start` and `_stop`: when `range()` is used, these two columns indicate the query's time bounds; they are not measured data.

Example query to produce the table:

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r.site == "plant-a")
    |> filter(fn: (r) => r.device_id == "pump-07")
    |> filter(fn: (r) =>
        r._field == "temperature_c" or r._field == "pressure_bar"
    )
    |> keep(columns: [
        "_start", "_stop", "_time", "_measurement",
        "site", "device_id", "_field", "_value",
    ])
    |> sort(columns: ["_time"])
```

The query retains all six system columns along with both tags so readers can clearly trace each value's origin. `sort()` is placed at the end to order chronologically after filtering/transformations.

## 6. Group Key: Why Does Flux Split Data into Multiple Tables?

### 6.1. The Group Key Defines Table Boundaries

Each table has its own group key. For a typical InfluxDB query, `from()` returns data grouped by series; `range()` adds `_start` and `_stop` to the group key. An example group key:

```text
[_start, _stop, _field, _measurement, site, device_id]
```

Records in the same table share `_start`, `_stop`, `_field`, `_measurement`, `site`, and `device_id`. `_time` and `_value` vary per record and are therefore not in the default group key.

This explains why two fields of the same device usually reside in two different tables: `_field` is part of the group key. Similarly, two different `device_id` values create separate tables because their tag values differ.

### 6.2. `group()` Changes Partitioning

The `group()` function defines a new group key. For example, grouping by device and field:

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> group(columns: ["site", "device_id", "_field"])
```

The output group key consists of `site`, `device_id`, and `_field`. `_start` and `_stop` may remain as data columns in the records, but they are no longer part of the new group key because they were not listed in `columns`.

If you use:

```flux
|> group(columns: ["_measurement", "site"])
```

Flux can merge series/fields sharing the same measurement and site into one table, provided input schemas are compatible. In that case, `_field` can vary between rows; be mindful that `_value` may have different types across fields. Never casually combine float, string, and boolean fields into a numeric calculation.

### 6.3. Grouping Does Not Automatically Sort by Time

After `group()`, do not assume records remain sorted by `_time`. If the next step requires chronological order, add:

```flux
|> sort(columns: ["_time"])
```

This is especially important when using functions that depend on record order or when returning time series to a client.

## 7. Filtering and Keeping Only Required Columns

### 7.1. Filtering by Measurement, Field, and Tag

Each column serves a specific role in `filter()`:

```flux
from(bucket: "factory")
    |> range(start: -30m)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> filter(fn: (r) => r.site == "plant-a")
    |> filter(fn: (r) => r.device_id == "pump-07")
```

- `r._measurement`: selects the data group.
- `r._field`: selects the measured quantity.
- `r.site`, `r.device_id`: selects tag values.
- `r._time`: can be used to filter timestamps, though for InfluxDB queries `range()` should be preferred to bound time at the start of the pipeline.
- `r._value`: filters by field value, e.g., `r._value > 38.0`, after filtering to the appropriate numeric field.

Example filtering high temperatures:

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> filter(fn: (r) => r._value >= 38.0)
```

Filtering `_field` before comparing `_value` prevents applying numeric conditions to string/boolean fields in the same measurement.

### 7.2. `keep()` and `drop()` Can Remove System Columns

`keep()` retains a list of columns; `drop()` removes specific columns. Example:

```flux
|> keep(columns: ["_time", "_value", "_field", "device_id"])
```

After this step, `_measurement`, `_start`, and `_stop` are no longer in the output table. If downstream steps need them for grouping, inspection, or display, do not drop them too early.

Conversely:

```flux
|> drop(columns: ["_start", "_stop"])
```

can make the output table cleaner when query bounds are no longer needed. Note that dropping columns can also alter the group key: a dropped column can no longer distinguish output tables.

### 7.3. Missing Columns and Null Values

Not every measurement has every tag or field. Accessing a column missing from a record returns `null` in Flux. Do not check for null with `r.column == null`; Flux provides the `exists` operator to test whether a value is present:

```flux
|> filter(fn: (r) => exists r.device_id)
```

If a pipeline processes multiple measurements with differing schemas, check tag/field existence before using them in expressions. Comparing against `null` can yield an indeterminate result rather than `true` or `false`.

## 8. Converting Long Form to Wide Form with `pivot()`

### 8.1. Why Pivot?

Flux typically returns long-form data: `_field` holds the field name and `_value` holds its value. For a sensor with `temperature_c` and `pressure_bar`, the two measurements at the same timestamp sit on different rows. Some charts, reports, or calculations need one row with multiple field columns; in that case use `pivot()`.

Example:

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) =>
        r._field == "temperature_c" or r._field == "pressure_bar"
    )
    |> filter(fn: (r) => r.site == "plant-a")
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
```

`pivot()` uses:

- `rowKey`: column(s) identifying each output row, typically `_time`.
- `columnKey`: values in `_field` become the new column names.
- `valueColumn`: values from `_value` populate the corresponding cells.

Illustrative result:

| `_time` | `_measurement` | `site` | `device_id` | `temperature_c` | `pressure_bar` |
| --- | --- | --- | --- | ---: | ---: |
| 08:00:00Z | sensor_readings | plant-a | pump-07 | 38.4 | 2.1 |
| 08:00:10Z | sensor_readings | plant-a | pump-07 | 38.6 | 2.2 |

After pivoting, `_field` and `_value` are consumed to build the separate field columns; they no longer act as the two long-form columns in the pivoted output. `_time`, `_measurement`, and tag columns can remain to identify each row.

### 8.2. Choosing an Appropriate Row Key

If there are multiple devices, using only `_time` as `rowKey` may not suffice to distinguish records at the same timestamp belonging to different tag sets. Group key/tag columns can keep devices in separate tables; however, once you regroup before pivoting, ensure the row key includes enough identifying columns such as `_time`, `site`, and `device_id` if needed.

Example pivoting per device:

```flux
|> group(columns: ["_measurement", "site", "device_id"])
|> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value",
)
```

Here the group key separates tables by measurement and device tag set; within each table, `_time` identifies the row and `_field` identifies the value column.

### 8.3. Not Every Field Has a Value at Every Timestamp

If a sensor sends temperature every 10 seconds while pressure arrives every 30 seconds, some cells after `pivot()` may be `null` because no corresponding field record existed at that timestamp. `pivot()` does not automatically interpolate or synthesize missing measurements. To align frequencies, define explicit business rules such as window/aggregate, fill, or join; never treat `null` as 0.

## 9. How Does `range()` Create `_start` and `_stop`?

### 9.1. `from()` Selects the Source, `range()` Bounds Time

Flux queries for InfluxDB OSS 2.x typically begin with:

```flux
from(bucket: "factory")
    |> range(start: -1h)
```

`from()` selects the bucket; `range()` is required to bound the time interval for InfluxDB queries. The `start` parameter is required; `stop` defaults to `now()`. You can use relative durations, absolute timestamps, or Unix timestamps in seconds:

```flux
// Last one hour
|> range(start: -1h)

// An absolute time interval
|> range(
    start: 2026-12-07T08:00:00Z,
    stop: 2026-12-07T09:00:00Z,
)

// Unix timestamp in seconds
|> range(start: 1796630400, stop: 1796634000)
```

`range()` requires a `_time` column of type `time`. Rows with null `_time` are dropped; tables with no remaining records in the interval are dropped from the stream. The function adds `_start` and `_stop`, includes them in the group key, and adjusts group key values to match the new bounds.

### 9.2. `_start`/`_stop` Are Range Bounds, Not Data Min/Max

Suppose a query uses `range(start: -1h, stop: now())`, while a device sent only a single point mid-hour. `_start` remains the query start time and `_stop` remains the query end time. They do not automatically change to the timestamps of the first and last found points.

To find actual first/last data timestamps, operate on `_time` using `first()`/`last()` or `min()`/`max()` as appropriate. Do not use `_start` as the timestamp of the first record.

### 9.3. When Do `_start` and `_stop` Disappear from Results?

These two columns are added by `range()`, yet downstream transformations can remove them:

- `keep(columns: [...])` retains only listed columns.
- `drop(columns: [...])` removes specified columns.
- `group(columns: [...])` changes the group key; `_start`/`_stop` may remain in the schema while no longer being in the group key if not listed.
- `pivot()` can alter table shape and column set depending on pivot configuration.

Therefore, if a query after `keep()` lacks `_start`/`_stop`, it does not mean `range()` failed to run. Inspect the full pipeline and identify which transformation modified the schema.

## 10. Practice Lab: Reading and Transforming the Six Columns

This lab uses InfluxDB OSS 2.x with an existing `factory` bucket and sensor data. Substitute bucket, measurement, tag, and field names to match your environment. All queries are read-only.

### Step 1 — Inspect the Raw Structure After `from()` and `range()`

```flux
from(bucket: "factory")
    |> range(start: -30m)
    |> limit(n: 10)
```

Observe:

1. `_time` is each record's timestamp.
2. `_measurement` is the measurement name.
3. `_field` indicates the field key being represented.
4. `_value` holds the typed value.
5. `_start` and `_stop` share the same values across rows in the same table.
6. Tags such as `site` and `device_id` have their own columns.

### Step 2 — Select One Measurement and One Field

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> keep(columns: [
        "_start", "_stop", "_time",
        "_measurement", "_field", "_value",
        "site", "device_id",
    ])
```

Explain why `_value` is numeric here and why `site`/`device_id` appear without a leading underscore.

### Step 3 — Compare Two Tag Sets

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) => r._field == "temperature_c")
    |> group(columns: ["site", "device_id", "_field"])
```

Inspect the output group key and explain why `pump-07` and `pump-08` reside in different tables.

### Step 4 — Reshape into a Wide Table

```flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensor_readings")
    |> filter(fn: (r) =>
        r._field == "temperature_c" or r._field == "pressure_bar"
    )
    |> group(columns: ["_measurement", "site", "device_id"])
    |> pivot(
        rowKey: ["_time"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
    |> sort(columns: ["_time"])
```

Compare row counts before and after `pivot()`. Two fields sharing a timestamp are placed on one row; if one field has no point at that timestamp, the corresponding cell can be null.

### Step 5 — Diagnose a Scenario

A dashboard displays all points at the exact same timestamp even though the sensor reports every 10 seconds. The query author selected `_start` as the time axis.

**Fix:** use `_time` as the point timestamp. `_start` is only the start boundary of the query interval; `_stop` is only the end boundary. After `pivot()`, keep `_time` in the output so charts have an accurate time axis.

## 11. Common Mistakes When Reading the Six Columns

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| All points collapse onto one timestamp | Using `_start` or `_stop` as timestamp | Use `_time` for each record's timestamp |
| Unclear why query returns multiple tables | Each measurement/tag set/field has a different group key | Inspect group key; check `_field` and tag columns |
| `mean()` throws a type error | `_value` contains string/boolean or mixed field types | Filter to numeric `_field` before aggregating |
| `_measurement` or `_start` missing after `keep()` | Column omitted from the keep list | Add needed columns to `keep()` |
| Time order changes after `group()` | `group()` does not guarantee sorting by `_time` | Add `sort(columns: ["_time"])` |
| `pivot()` produces null cells | No field record at the corresponding timestamp | Verify source frequency; choose window/fill/join rules if business requires |
| A device disappears after pivot | Group key/row key lacked identifying tags or filter dropped records | Keep tags in group key or add tags to row key as appropriate |
| `_start`/`_stop` not visible | `range()` was not called or a transformation removed them | Check `range()`, `keep()`, `drop()`, `pivot()` |
| `_measurement` is not the bucket name | Confusing data source with measurement inside the bucket | Check `from(bucket: ...)` parameter and `_measurement` values separately |
| `_value` is not numeric | Field stored as string/boolean or query has not filtered `_field` | Check `_field` and field type before calculating |

### 11.1. Quick Verification Workflow

1. Confirm the right bucket in `from()`.
2. Place `range()` right after `from()` and verify start/stop bounds.
3. Filter `_measurement`, then `_field`.
4. Inspect `_time` and `_value` in raw output before pivoting or aggregating.
5. Check tag columns and group keys to understand why data splits into multiple tables.
6. Apply `keep()`, `drop()`, `group()`, and `pivot()` only after confirming which columns must be preserved.
7. If the output feeds a chart, confirm the time axis is `_time`.

## 12. Official Documentation for Verification

1. [Query InfluxDB with Flux](https://docs.influxdata.com/flux/v0/query-data/influxdb/): output structure from `from()`/`range()` and the six system columns.
2. [Flux data model](https://docs.influxdata.com/flux/v0/spec/data-model/): records, columns, tables, streams, group keys, and null.
3. [range() function](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/range/): `_start`, `_stop`, `_time` filtering, start-inclusive/stop-exclusive.
4. [Group data in InfluxDB with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/): group keys and how `group()` partitions tables.
5. [Process data with Flux](https://docs.influxdata.com/influxdb/v2/get-started/process/): grouping, pivoting, and reshaping long data to wide format.
6. [InfluxDB data elements](https://docs.influxdata.com/influxdb/v2/reference/key-concepts/data-elements/): timestamp, measurement, tags, fields, and the data point model.

**Key Takeaway:** `_time` is each point's timestamp; `_measurement` is the measurement name; `_field` is the field name; `_value` is the field value; `_start` and `_stop` are the two bounds added by `range()`. Tag columns retain their original tag names. Group keys determine how a stream is partitioned into tables; `pivot()` can convert long form to wide form. When reading or transforming Flux, respect each column's exact role rather than treating these six columns as interchangeable timestamps or values.
