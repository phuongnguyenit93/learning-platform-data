# first(), last(), findRecord(), and Extracting Single Values

## Objective: Select First/Last Records and Reduce Flux Results to a Record or Scalar

In monitoring systems, many questions do not require the entire time series. Operators often just need the **first value** a sensor sent during a shift, the **latest value** for each device, or a single number extracted from a query to feed subsequent calculations. Flux provides three key functions for these tasks:

- `first()` selects the first non-null record in each input table.
- `last()` selects the last non-null record in each input table.
- `findRecord()` locates a table by group key and retrieves one row at a specified index as a record.

Once you have a record or array, you can access a field such as `_value` to obtain a single value (scalar). This step is necessary when using a query result as a variable in another Flux script, or when returning an extracted value as a result table.

This lesson belongs to the **Flux Basics (2.x)** chapter of the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module. Examples use Flux in InfluxDB OSS 2.x; bucket connection syntax and query execution depend on the environment, while function semantics follow Flux's stream-of-tables model.

After this lesson, you will be able to distinguish per-table first/last selection from global selection, write `findRecord()` predicates properly against group keys, extract values from records/arrays, handle empty results, and avoid confusing the last record with the maximum value or the last write time.

## 1. First: Flux Processes a Stream of Multiple Tables

A `from()` query does not normally return a single flat table. Flux represents results as a **stream of tables**. Each table has a schema, rows, and a **group key** identifying the data group the table represents.

For InfluxDB data, the group key typically contains series-identifying columns such as:

- `_measurement`: measurement.
- `_field`: name of the queried field.
- Tags such as `site`, `device`, `line`.

Suppose a bucket holds temperatures for two sensors:

| _time | _measurement | _field | site | device | _value |
|---|---|---|---|---|---:|
| 08:00 | environment | temperature_c | plant-a | sensor-01 | 26.1 |
| 08:01 | environment | temperature_c | plant-a | sensor-01 | 26.4 |
| 08:02 | environment | temperature_c | plant-a | sensor-01 | 26.2 |
| 08:00 | environment | temperature_c | plant-a | sensor-02 | 27.0 |
| 08:01 | environment | temperature_c | plant-a | sensor-02 | 27.3 |
| 08:02 | environment | temperature_c | plant-a | sensor-02 | 27.1 |

Flux normally splits this data into two tables, each representing a distinct group key:

```text
Table A: _measurement=environment, _field=temperature_c,
         site=plant-a, device=sensor-01
08:00  26.1
08:01  26.4
08:02  26.2

Table B: _measurement=environment, _field=temperature_c,
         site=plant-a, device=sensor-02
08:00  27.0
08:01  27.3
08:02  27.1
```

Transformations and selectors normally operate on each table independently. Thus, `first()` on this stream returns **two rows**: the first row of sensor-01 and the first row of sensor-02. It does not automatically combine all devices to pick a single earliest row.

This is the foundational principle of this lesson: determine how many tables exist and what their group keys are before deciding whether you want first/last per device or across the entire dataset.

## 2. Using first() to Retrieve the First Record

`first()` returns the first non-null record in **each input table**. It preserves all columns of the selected row, including timestamp, tags, field name, and field value.

### 2.1. Basic Syntax and Example

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> first()
```

The result is one first row for each table/series remaining after filtering. If the bucket has multiple devices, the query can return multiple rows, each carrying its corresponding device tags.

`first()` accepts an optional `column` parameter; the default is `_value`:

```flux
data
    |> first(column: "_value")
```

If another column is specified, the function uses that column to find the first row with a non-null value. Usually InfluxDB data has not been pivoted yet, so `_value` is the column to inspect.

### 2.2. Which Data Is Considered First?

`first()` follows the **current row order within each table**. In standard InfluxDB queries, data is returned in ascending time order, so the first row is normally the earliest point in the `range()` interval. However, transformations such as `sort()` or `group()` can alter row ordering or table structure.

To guarantee ascending chronological order before selecting:

```flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> sort(columns: ["_time"])
    |> first()
```

This example makes intent explicit: pick the smallest timestamp in each table. `sort()` orders rows inside each table; it does not merge tables into one.

### 2.3. first() Is Not min()

These two functions answer different questions:

| Function | Selects By | Example |
|---|---|---|
| `first()` | Input row position/order | Temperature at the first measurement |
| `min()` | Minimum column value | Lowest temperature during the shift |

Suppose chronological values are `26.1, 29.4, 24.8`:

- `first()` returns `26.1`.
- `min()` returns `24.8`.

Do not use `first()` to find the minimum value or `min()` to find the first measurement. When you also need the **timestamp** of an extremum, choose a function/transformation chain that preserves the corresponding record rather than only a numeric value.

## 3. Using last() to Retrieve the Last Record

`last()` returns the last non-null record in **each input table**. When a table is sorted chronologically ascending, the result is normally the latest measurement of each series.

### 3.1. Basic Syntax

```flux
from(bucket: "factory_metrics")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> last()
```

With 200 sensors where each sensor corresponds to one table, the output can have up to 200 rows: one latest valid record per sensor within the one-hour window.

### 3.2. Input Order Determines last()

`last()` does not search for the maximum timestamp regardless of order. It picks the last row according to the **current order** of the table. For un-reordered InfluxDB data, default chronological order is ascending. If earlier pipeline steps altered row order, sort explicitly:

```flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> sort(columns: ["_time"])
    |> last()
```

You can write the equivalent by sorting descending and taking the first row:

```flux
from(bucket: "factory_metrics")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> sort(columns: ["_time"], desc: true)
    |> first()
```

Both select the latest timestamp within each table. `sort()` may need to sort many rows, so add it only when prior pipeline steps might disrupt ordering or when clarity demands explicit sorting.

### 3.3. last() Skips Null Values by Default

The `column` parameter defaults to `_value`. If the final row has `_value = null`, `last()` steps backward to the preceding row with a non-null `_value`. This is helpful when you want the **most recent valid measurement**, though it is not equivalent to getting the row with the latest timestamp regardless of field value.

If you need the last row by timestamp even when `_value` may be null, specify the timestamp column as the inspection column:

```flux
data
    |> last(column: "_time")
```

Because `_time` on a valid point is normally non-null, the selector keeps the chronologically last row even if its field value is null. Use this only when the pipeline can genuinely produce null values and business logic requires retaining that row.

### 3.4. last() Is Not max()

| Function | Selects By | Example |
|---|---|---|
| `last()` | Last row in input order | Latest measurement value |
| `max()` | Largest numeric value | Highest temperature |

Given chronological series `26.1, 29.4, 24.8`:

- `last()` returns `24.8`.
- `max()` returns `29.4`.

If the question is "what is the device currently reporting?", use `last()`. If the question is "what was the peak temperature during the shift?", use `max()`.

## 4. Selecting First/Last Per Device vs. Across All Data

This distinction comes from the group key. `first()` and `last()` run separately on each table; to change the grouping level, adjust the group key before calling the selector.

### 4.1. One Latest Value Per Device

Keep the default group key after filtering measurement and field:

```flux
from(bucket: "factory_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> last()
```

Output preserves tags such as `device`. This pattern suits a status table showing "latest temperature per sensor."

### 4.2. One Latest Value Across an Entire Site

To retrieve a single latest record across the entire site, merge tables and then sort:

```flux
from(bucket: "factory_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> group()
    |> sort(columns: ["_time"], desc: true)
    |> first()
```

`group()` with no column list clears the group key and merges data into one table. Then `sort(desc: true)` moves the newest timestamp to the top and `first()` selects a single row. The example filtered to a single measurement/field with a uniform data type before merging to avoid mixing `_value` columns of differing types.

### 4.3. One Latest Value Per Site

To merge devices while keeping each site separate:

```flux
from(bucket: "factory_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> group(columns: ["site"])
    |> sort(columns: ["_time"], desc: true)
    |> first()
```

`group(columns: ["site"])` creates one table per site. Each table contains points from devices at that site; sorting descending then taking `first` selects the sensor with the newest point in each site. Remember `group()` can disrupt row order, so place `sort()` after `group()` before calling the selector.

### 4.4. Selection Flowchart

```mermaid
flowchart TD
    A["Stream from from()"] --> B["range() and filter()"]
    B --> C{"At what level are results needed?"}
    C -->|"Per series/device"| D["Keep current group key"]
    C -->|"Per site"| E["group(columns: [site])"]
    C -->|"Entire dataset"| F["group()"]
    D --> G["sort by _time if needed"]
    E --> G
    F --> G
    G --> H["first() or last()/first(desc)"]
```

## 5. findRecord(): Finding a Table by Group Key and Extracting One Row

`findRecord()` extracts one row from a stream of tables and returns it as a **record**. The function takes three inputs:

- `fn`: a predicate checking each table's group key.
- `idx`: row index to retrieve, starting from 0.
- Input stream: stream containing the tables to search.

The function selects the **first table matching the predicate**, then retrieves the row at `idx` in that table. `fn` does not run on every row; its `key` parameter is a record containing the values in the table's **group key**.

### 5.1. Retrieving the First Row of a Specific Device

```flux
latestInfo =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
        |> last()
        |> findRecord(
            fn: (key) =>
                key.site == "plant-a" and
                key.device == "sensor-01",
            idx: 0,
        )

latestInfo
```

If sensor-01's table has data, the record may look like:

```text
{
    _time: 2026-12-07T08:59:00Z,
    _measurement: "environment",
    _field: "temperature_c",
    site: "plant-a",
    device: "sensor-01",
    _value: 26.8
}
```

Individual properties can be accessed:

```flux
latestInfo._value
latestInfo._time
latestInfo.device
```

`latestInfo._value` is the temperature value; `latestInfo._time` is the timestamp of the selected row. Because this is a record, you can use both its value and metadata without re-querying.

### 5.2. Predicate Must Identify the Group Key Properly

A common mistake is writing:

```flux
data
    |> findRecord(fn: (key) => true, idx: 0)
```

Predicate `true` matches every table. Because table order is not guaranteed, the function may grab an arbitrary table from the stream. This is safe only when the input has already been filtered/transformed so that strictly one table remains.

Better: select the table using tags and field present in the group key:

```flux
data
    |> findRecord(
        fn: (key) =>
            key._field == "temperature_c" and
            key.site == "plant-a" and
            key.device == "sensor-01",
        idx: 0,
    )
```

Only inspect keys that actually exist in the group key. If a column was removed from the group key by `group()` or omitted from input data, you cannot assume `key.column` exists.

### 5.3. idx Is a Row Index, Not a Table Index

`idx: 0` retrieves the first row of the matched table. `idx: 1` retrieves the second row; `idx: 2` retrieves the third row. Indexing starts at 0.

To get the latest row, do not assume `idx: -1` or guess a large index. Sort the table descending by `_time` and take `idx: 0`:

```flux
latestRow =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c" and
            r.device == "sensor-01"
        )
        |> sort(columns: ["_time"], desc: true)
        |> findRecord(
            fn: (key) => key.device == "sensor-01",
            idx: 0,
        )
```

### 5.4. findRecord() Can Return an Empty Record

Per the function contract, `findRecord()` returns an **empty record** if:

- No table matches the predicate.
- `idx` is out of bounds for the selected table's row count.

This is not a record populated with default values. Accessing a missing property on an empty record can fail with a missing-label error. Therefore:

- Filter measurement/field/time and tags properly beforehand.
- Ensure the table has a row at the requested index.
- If results may be empty, consider `findColumn()` and check array length before indexing.

## 6. Extracting a Scalar Value from Flux Results

The InfluxDB 2.x Flux query API returns a **stream of tables**, not a raw scalar like some SQL clients. To obtain a single value inside a script, first extract an array or record, then reference the value within it.

### 6.1. Extracting One Column as an Array with findColumn()

`findColumn()` is similar to `findRecord()`, except it extracts all values of one column from the first table matching the predicate and returns an array:

```flux
temperatures =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
        |> findColumn(
            fn: (key) =>
                key.site == "plant-a" and
                key.device == "sensor-01",
            column: "_value",
        )

temperatures
```

The result might be:

```text
[26.1, 26.4, 26.2, 26.8]
```

Arrays use 0-based indexing:

```flux
firstTemperature = temperatures[0]
lastTemperature = temperatures[3]
```

To get the first/last row instead of the full array, place `first()` or `last()` before `findColumn()`:

```flux
latestTemperatureValues =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
        |> last()
        |> findColumn(
            fn: (key) =>
                key.site == "plant-a" and
                key.device == "sensor-01",
            column: "_value",
        )
```

After `last()`, the matching table has only one row; the resulting array typically holds one element.

### 6.2. Checking for an Empty Array Before Indexing

`findColumn()` returns an empty array if no matching table is found or the column does not exist. Indexing `values[0]` on an empty array raises an index error.

Use `length()` to check:

```flux
values =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
        |> last()
        |> findColumn(
            fn: (key) =>
                key.site == "plant-a" and
                key.device == "sensor-99",
            column: "_value",
        )

hasValue = length(arr: values) > 0
temperature =
    if hasValue then
        values[0]
    else
        -999.0
```

In this example, `-999.0` is only an illustrative sentinel. In real applications, never treat such a sentinel as a measured temperature. Always keep a `hasValue` flag or separate result state to distinguish "no data" from "measured value equals 0."

### 6.3. Extracting a Scalar from a findRecord() Record

When you are certain the table and row exist:

```flux
latest =
    from(bucket: "factory_metrics")
        |> range(start: -1h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c" and
            r.device == "sensor-01"
        )
        |> last()
        |> findRecord(
            fn: (key) => key.device == "sensor-01",
            idx: 0,
        )

latestTemperature = latest._value
latestTemperature
```

`latestTemperature` is a scalar within the Flux script environment. However, if run via `/api/v2/query`, the UI, or `influx query`, the endpoint still requires a stream-of-tables result; a bare standalone scalar is not an output format that API returns directly.

### 6.4. Wrapping a Scalar Back into a Stream of Tables

To display a single value in the InfluxDB UI/API/CLI, wrap it inside a record and pass it to `array.from()`:

```flux
import "array"

array.from(
    rows: [
        {
            has_value: hasValue,
            temperature_c: temperature,
        },
    ],
)
```

The output is a single-row table containing the presence flag and the value. To display a text representation of an array or record for debugging, you can use `display()`:

```flux
import "array"

array.from(
    rows: [
        {
            output: display(v: temperatures),
        },
    ],
)
```

`display()` converts a value into a text representation; it suits debugging or display, and should not replace typed numeric columns if downstream steps perform math.

## 7. Comparing findRecord(), findColumn(), and getRecord()

These three functions play related roles with different inputs and outputs:

| Function | Input | Output | When to Use |
|---|---|---|---|
| `findRecord()` | Stream of tables + group key predicate + index | One record from the chosen row | Need multiple columns of one row |
| `findColumn()` | Stream of tables + group key predicate + column name | Array of column values | Need a list of scalars or one value by index |
| `getRecord()` | One already-selected table + index | One record | Already have a single table and need a row by position |

For instance, `getRecord()` is often used after a table lookup such as `tableFind()`. Unlike `findRecord()`, `getRecord()` takes an already-selected table; if the index is out of bounds, it errors. `findRecord()` combines table lookup by group key with row extraction, returning an empty record if no table or index matches.

### Which Function to Choose?

- Need timestamp, tags, and value together: choose `findRecord()`.
- Only need `_value` values to index element 0 or compute further: choose `findColumn()`.
- Already hold a single table from `tableFind()`: `getRecord()` works well.
- Unsure whether data exists: `findColumn()` is convenient because an empty array can be checked safely with `length()`.

## 8. Common Logic Mistakes

| Symptom | Cause | Fix |
|---|---|---|
| `first()` returns multiple rows | Input has multiple tables/group keys | Decide between per-series or global; use `group()`/`group(columns:)` to change grouping |
| `last()` does not return row with newest timestamp | Table order was altered | `sort(columns: ["_time"])` before `last()`, or sort descending then `first()` |
| `last()` returns an older value than final row | Final row has null `_value`, so selector skips it | Use `last(column: "_time")` if final row must be kept regardless of value |
| `first()` returns a smaller/different number than expected | Confusing `first` with `min` | Use `min()` to find minimum values |
| `last()` returns a number smaller than `max` | Confusing `last` with `max` | Use `max()` to find maximum values |
| `findRecord()` grabs wrong device | Overly broad predicate such as `key => true` | Inspect group key and add distinguishing tag/field keys |
| `findRecord()` returns an empty record | No table matched or index out of bounds | Verify filter, predicate, and row count; avoid accessing fields on empty records |
| `findColumn()` returns an empty array | No table matched or wrong column name | Check group key/column name; check `length()` before indexing |
| `values[0]` throws an error | Array has no elements | Check `length(arr: values) > 0` before indexing |
| `findRecord(fn: (key) => true)` is flaky | Multiple tables exist and table order is unspecified | Filter down to one table or use a specific predicate |
| `idx: 1` returns unexpected row | Mistaking `idx` for table index or timestamp | Remember `idx` is 0-based row position inside the matched table |
| UI fails to display scalar | Query returned raw scalar instead of table | Use `array.from()` to wrap the value into one row |
| Latest value differs from dashboard | Dashboard uses different range or tag filter | Align `range()`, filters, group keys, and timezone |

## 9. Safe Query-Building Workflow

When writing queries for first/last or scalar extraction, follow this sequence:

1. **Scope the source:** select the right bucket, measurement, and field via `from()`, `range()`, `filter()`.
2. **Establish grouping level:** keep default group key per series; use `group(columns:)` for per-site; use `group()` to merge all.
3. **Stabilize row order:** if prior steps might disrupt order, call `sort(columns: ["_time"])` before the selector.
4. **Select records:** use `first()`/`last()` for one row per table, or `findRecord()` when targeting one specific table.
5. **Extract values:** use `record._value` or `findColumn()` with array indexing.
6. **Handle empty cases:** check whether tables/arrays contain results; never assume queries always return data.
7. **Format output:** if returning a scalar via the InfluxDB query API, wrap it into a table using `array.from()`.
8. **Verify:** test against a device with data, a device without data, and an empty time window.

## 10. Practice Lab: Shift-Start and Latest Sensor States

### Scenario

Bucket `factory_metrics` stores measurement `environment`, field `temperature_c`, and tags `site`, `line`, `device`. The dashboard requires:

- The first value of each sensor in the past 8 hours.
- The latest value of each sensor.
- One overall latest value across site `plant-a`.
- One scalar temperature of `sensor-01` for use in a Flux expression.

### A. First Reading per Sensor

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> first()
```

### B. Latest Reading per Sensor

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> last()
```

### C. Overall Latest Reading for the Site

```flux
from(bucket: "factory_metrics")
    |> range(start: -8h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c" and
        r.site == "plant-a"
    )
    |> group()
    |> sort(columns: ["_time"], desc: true)
    |> first()
```

### D. Extract Scalar for sensor-01 and Return as One Row

```flux
import "array"

values =
    from(bucket: "factory_metrics")
        |> range(start: -8h)
        |> filter(fn: (r) =>
            r._measurement == "environment" and
            r._field == "temperature_c"
        )
        |> last()
        |> findColumn(
            fn: (key) =>
                key.site == "plant-a" and
                key.device == "sensor-01",
            column: "_value",
        )

hasValue = length(arr: values) > 0
temperature = if hasValue then values[0] else -999.0

array.from(
    rows: [
        {
            device: "sensor-01",
            has_value: hasValue,
            temperature_c: temperature,
        },
    ],
)
```

In Example D, `findColumn()` selects only the table whose group key matches site and device. After `last()`, the array usually holds one element. If no data exists, `has_value` is `false`; the sentinel value must not be interpreted as a real measurement.

### Self-Assessment Questions

1. With 50 devices and unchanged group keys, how many rows does `last()` typically return?
2. To retrieve only one latest row across the entire site, what must precede `first()`?
3. Does the predicate in `findRecord()` receive a row record or a group key record?
4. What does `idx: 0` mean?
5. What does `findColumn()` return when no matching table is found?
6. Why does the query API not return a standalone raw scalar directly?

**Answers:**

1. Up to 50 rows—one row for each table/series containing valid data.
2. Merge tables via `group()`, sort `_time` descending, then call `first()`.
3. It receives each table's group key record.
4. Retrieves the first row of the matched table.
5. An empty array.
6. InfluxDB `/api/v2/query` and corresponding clients return a stream of tables; to output a scalar, wrap it inside a table.

## 11. Pre-Dashboard/Script Checklist

- [ ] Determined how many tables the query produces and which columns are in the group key.
- [ ] Decided whether first/last is needed per series, per site, or across all data.
- [ ] Filtered the right measurement, field, tags, and time range.
- [ ] Ensured row order before `first()`/`last()` when prior steps might alter ordering.
- [ ] Avoided confusing `first()/last()` with `min()/max()`.
- [ ] Understood that `first()/last()` skip rows with null in the inspected column by default.
- [ ] Specified exact group keys in `findRecord()` predicate; avoided `true` when multiple tables may remain.
- [ ] Ensured `idx` is a 0-based row index within table bounds.
- [ ] Handled empty records or empty arrays before accessing fields or indices.
- [ ] Wrapped scalars into a stream of tables when returning results via API/UI.
- [ ] Tested both with data present and with empty data.

## Official Documentation for Verification

1. [InfluxDB OSS v2 — Query first and last values](https://docs.influxdata.com/influxdb/v2/query-data/flux/first-last/) — `first()`/`last()` examples, row ordering, and per-table results.
2. [Flux — first() function](https://docs.influxdata.com/flux/v0/stdlib/universe/first/) — first non-null record, `column` parameter, and empty tables.
3. [Flux — last() function](https://docs.influxdata.com/flux/v0/stdlib/universe/last/) — last non-null record, `column` parameter, and empty tables.
4. [Flux — findRecord() function](https://docs.influxdata.com/flux/v0/stdlib/universe/findrecord/) — group key predicate, row index, and empty records.
5. [Flux — findColumn() function](https://docs.influxdata.com/flux/v0/stdlib/universe/findcolumn/) — extracting a column to an array and empty array cases.
6. [InfluxDB OSS v2 — Extract scalar values in Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/scalar-values/) — using `findColumn`/`findRecord`, accessing records/arrays, and wrapping scalars into tables.
7. [Flux — sort() function](https://docs.influxdata.com/flux/v0/stdlib/universe/sort/) and [group() function](https://docs.influxdata.com/flux/v0/stdlib/universe/group/) — row ordering and changing group keys.
8. [Flux — length() function](https://docs.influxdata.com/flux/v0/stdlib/universe/length/) — checking array element count.

**Key Takeaway:** `first()` and `last()` pick records by row order inside each table; the group key defines the boundary of each selection. `findRecord()` finds a table by group key and retrieves one row by index. To obtain a scalar, extract the value from a record or array; whenever results may be empty, check before indexing. In InfluxDB 2.x, the query API still expects a stream of tables, so wrap scalars into a single-row table when displaying or returning them through the API.
