# from(), range(), and filter() to Scope Data

> **Chapter:** Flux Basics (2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Build basic Flux queries on InfluxDB 2.x in three steps: select a bucket with `from()`, bound time with `range()`, and filter by measurement, field, tag, or value with `filter()`. This lesson focuses on Flux table structure, group keys, time boundaries, and writing clear, efficient predicates.

## 1. Why Does a Flux Query Usually Start with These Three Functions?

Suppose a factory has hundreds of sensors sending temperature and humidity to InfluxDB. An operator wants to inspect the temperature of device `s07` at the Hanoi plant over the last 15 minutes. The data may span multiple measurements, devices, fields, and millions of timestamps. Querying the entire bucket and processing it in the application would consume huge network bandwidth and memory.

Flux provides a concise pipeline to define the dataset to read:

```flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant" and
        r.device_id == "s07"
    )
```

Three functions perform three distinct jobs:

1. `from()` selects the **data source**, typically a bucket in InfluxDB.
2. `range()` restricts the **time span** of the `_time` column.
3. `filter()` keeps records matching **column conditions**, such as measurement, field, tag, or measured value.

The pipeline uses the pipe-forward operator `|>` to pass one function's output as the next function's input. Thus, the query reads top to bottom as a chain of data transformation steps.

```mermaid
flowchart TD
    A["from(bucket)"] --> B["Stream of Flux tables"]
    B --> C["range(start, stop)"]
    C --> D["Keep only records within time range"]
    D --> E["filter(fn: predicate)"]
    E --> F["Keep only matching measurement / field / tag / value"]
    F --> G["Result: stream of tables"]
```

InfluxDB requires Flux queries on time-series data to be time-bounded. Therefore, in standard InfluxDB queries, `from()` must be followed by `range()`. A tag or field filter does not substitute for this time bound.

## 2. Understanding Flux Data Before Writing Filters

### 2.1. From an InfluxDB Point to a Flux Record

A point in InfluxDB has a measurement, tag set, timestamp, and one or more fields. Example line protocol:

```text
environment,site=hn_plant,device_id=s07 temp_c=28.5,humidity_pct=61.0 1735689600000000000
```

The point has two fields: `temp_c` and `humidity_pct`. When queried with Flux, InfluxDB data is typically represented in *long format*, where the field key is in the `_field` column and the field value is in `_value`:

| _time | _measurement | site | device_id | _field | _value |
|---|---|---|---|---|---:|
| 2025-01-01T00:00:00Z | environment | hn_plant | s07 | temp_c | 28.5 |
| 2025-01-01T00:00:00Z | environment | hn_plant | s07 | humidity_pct | 61.0 |

A point with multiple fields becomes multiple Flux records, each representing one field value at that timestamp. This is why you must filter `_field` to identify the measurement type before filtering `_value` against a corresponding threshold.

### 2.2. Important Columns

| Column | Meaning | Example |
|---|---|---|
| `_time` | Timestamp of the record | `2025-01-01T00:00:00Z` |
| `_measurement` | Measurement containing the point | `environment` |
| `_field` | Field key name | `temp_c` |
| `_value` | Field value | `28.5` |
| Tag columns | Each tag key becomes a column | `site`, `device_id` |
| `_start` | Start boundary added by `range()` | `2025-01-01T00:00:00Z` |
| `_stop` | Stop boundary added by `range()` | `2025-01-01T00:10:00Z` |

Columns starting with an underscore are system columns commonly used in Flux. Tag keys have no underscore prefix; for instance, tag `device_id` becomes column `device_id`. Field values do not automatically become columns named after the field in the default representation; they are represented via the `_field`/`_value` pair.

### 2.3. A Stream Can Contain Multiple Tables

`from()` does not return a single flat table. It returns a **stream of tables**. Each table has a group key—the list of columns holding identical values across every record in the table.

In InfluxDB 2.x, default data is typically grouped by series, consisting of measurement, tag set, and field key. After applying `range()`, the group key also includes `_start` and `_stop`. A typical group key:

```text
[_start, _stop, _field, _measurement, site, device_id]
```

For example, with two devices and two fields, there can be separate tables for each measurement/tag/field combination within the same time window:

- `environment + site=hn_plant + device_id=s07 + _field=temp_c`
- `environment + site=hn_plant + device_id=s07 + _field=humidity_pct`
- `environment + site=hn_plant + device_id=s08 + _field=temp_c`
- `environment + site=hn_plant + device_id=s08 + _field=humidity_pct`

Do not think of each point as a table. A table typically holds many records over time sharing the same group key; each record is one field value at one timestamp. This explains why filtering by tag/field reduces the number of returned records/tables while preserving group structure.

## 3. from(): Selecting a Bucket as the Data Source

### 3.1. Basic Syntax

`from()` queries data from an InfluxDB source and returns a stream of tables:

```flux
from(bucket: "telemetry")
```

In InfluxDB 2.x, the most common parameter is `bucket`, the name of the bucket to read. You can also use `bucketID` if you know the bucket's ID:

```flux
from(bucketID: "0261d8287f4d6000")
```

`bucket` and `bucketID` are mutually exclusive alternatives; do not pass both. In queries running directly inside InfluxDB 2.x, host, org, and token are normally provided by the execution context/API client; when using `from()` to query a remote InfluxDB source, you may need to specify `host`, `org` or `orgID`, and `token` per the function documentation.

`from()` belongs to the Flux prelude, so no `import` for the InfluxDB package is needed. However, reading data still requires a token with read permission on the bucket at the API/application layer. Never embed real tokens in scripts or share queries containing credentials.

### 3.2. Choosing the Right Bucket

A system may store several kinds of data:

| Bucket | Example Data | When to Choose |
|---|---|---|
| `telemetry_raw` | Raw sensor metrics | Detailed analysis, inspecting source data |
| `telemetry_5m` | 5-minute aggregated data | Long-range dashboards |
| `application_logs` | Modeled application event data | Investigating events over time |
| `host_metrics` | CPU, memory, disk, network | Server monitoring |

The bucket name in `from(bucket: "...")` must match an existing bucket containing data, and the active token must have read permission. If the bucket is wrong, the query may return empty or error depending on the case; do not immediately blame `filter()`.

### 3.3. from() Does Not Bound Time

`from(bucket: "telemetry")` only selects the source. It does not say whether to retrieve one hour, one day, or one year of data. Therefore, do not stop a query at `from()`:

```flux
// Only selects the bucket; not yet a complete time-series query for InfluxDB.
from(bucket: "telemetry")
```

The standard pattern is:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
```

The time range is added right after selecting the source to narrow the dataset as early as possible.

## 4. range(): Bounding by Timestamp

### 4.1. Syntax and Semantics

`range()` keeps records whose `_time` falls within the interval:

```flux
range(start: -1h)
```

- `start` is the earliest timestamp **included**.
- `stop` is the end timestamp **excluded**; defaults to `now()`.
- `start` is required.
- Time values can be relative durations, absolute timestamps, or integer Unix timestamps in seconds.
- `_time` must have type `time`; records without a valid `_time` value are dropped.

Examples:

```flux
// Last 15 minutes; stop defaults to now().
from(bucket: "telemetry")
    |> range(start: -15m)

// From one hour ago to ten minutes ago.
from(bucket: "telemetry")
    |> range(start: -1h, stop: -10m)

// Absolute UTC interval.
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T01:00:00Z,
    )

// Unix timestamps in seconds.
from(bucket: "telemetry")
    |> range(start: 1735689600, stop: 1735693200)
```

In relative queries, durations are computed relative to execution time. `range(start: -1h, stop: -10m)` retrieves from one hour ago until ten minutes ago, omitting the most recent ten minutes.

### 4.2. Start-Inclusive, Stop-Exclusive Boundaries

The `range()` interval follows the rule:

```text
start <= _time < stop
```

A record with `_time` equal to `start` is kept. A record with `_time` equal to `stop` is excluded.

The stop-exclusive rule is useful when splitting data into contiguous windows:

```flux
// First window: [00:00, 01:00)
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T01:00:00Z,
    )

// Second window: [01:00, 02:00)
from(bucket: "telemetry")
    |> range(
        start: 2025-01-01T01:00:00Z,
        stop: 2025-01-01T02:00:00Z,
    )
```

A point at exactly 01:00:00Z does not appear in the first window, but is included in the second window. Hence adjacent intervals neither overlap nor miss boundary points.

### 4.3. range() Adds _start and _stop to the Group Key

Besides filtering records by time, `range()` adds two columns:

- `_start`: start value of the query.
- `_stop`: stop value of the query.

Both columns are added to the group key. Tables whose records all fall outside the interval are dropped completely; remaining tables have their group key updated to reflect the new bounds. When inspecting output/debug results, do not confuse `_start` and `_stop` with each point's actual timestamp: a point's timestamp remains `_time`.

For example, a table after `range()` may carry the group key:

```text
[_start=2025-01-01T00:00:00Z,
 _stop=2025-01-01T01:00:00Z,
 _measurement=environment,
 _field=temp_c,
 site=hn_plant,
 device_id=s07]
```

Every record in the table shares identical values for these group key columns, while `_time` and `_value` vary per record.

### 4.4. Do Not Use range to Filter Tags or Fields

`range()` only bounds the `_time` column. To select a site or measurement, use `filter()`:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r.site == "hn_plant")
```

Placing time conditions inside `range()` instead of writing a manual filter on `_time` lets Flux and InfluxDB recognize the time bounds, enabling query optimization and satisfying InfluxDB's time-bound requirement.

## 5. filter(): Filtering Records by Column

### 5.1. Predicate Function and Row Record r

`filter()` takes parameter `fn`, a predicate function. The predicate is invoked for each record; the record is represented by a variable conventionally named `r`. Each column is accessed as a property of the record:

```flux
filter(fn: (r) => r._measurement == "environment")
```

Meaning:

- `r` represents the current record.
- `r._measurement` is the value of the measurement column.
- The expression after `=>` must evaluate to a boolean.
- Records for which the predicate is `true` are kept.
- Records for which the predicate is `false` or `null` are dropped.

`r` is simply a naming convention; another identifier can be used, though `r` keeps examples and documentation consistent.

### 5.2. Filtering Measurement

A bucket may contain multiple measurements such as `cpu`, `mem`, `disk`, and `environment`. Filter measurement to keep only the data category under analysis:

```flux
from(bucket: "host_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) => r._measurement == "cpu")
```

`_measurement` is a system column, not a user-defined tag. Compare measurement strings using double quotes in Flux.

### 5.3. Filtering Field

In the default Flux data layout, the field key is in `_field`, and the field value is in `_value`:

```flux
from(bucket: "host_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) => r._measurement == "cpu")
    |> filter(fn: (r) => r._field == "usage_idle")
```

Do not write `r.usage_idle` in default-layout queries unless a `pivot()` step has turned fields into separate columns. The right approach here is `r._field == "usage_idle"`.

A measurement can have multiple fields:

```flux
from(bucket: "host_metrics")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        (r._field == "usage_idle" or r._field == "usage_user")
    )
```

The output still has separate tables per field/series group key; filtering two fields does not combine them into two columns in the same record. Pivoting into wide form is a separate transformation beyond the three core functions of this lesson.

### 5.4. Filtering Tags

Tag keys become columns in the record. For example, measurement `environment` has tags `site` and `device_id`:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r.site == "hn_plant" and
        r.device_id == "s07"
    )
```

Tag conditions select specific devices/locations. Tag values are strings, so compare against string literals; do not compare tag `device_id` to an integer just because the value looks numeric.

If a column name contains characters that make dot notation awkward, use bracket notation:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r["plant-zone"] == "north")
```

This still accesses a column on record `r`.

### 5.5. Filtering by Field Value

After narrowing to a field, you can filter by the value in `_value`. For example, retrieve only temperature readings of 30°C or higher:

```flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c"
    )
    |> filter(fn: (r) => r._value >= 30.0)
```

Filter `_field` before filtering numeric values so the value predicate runs on a field with the right type. `_value` is typed per field; do not assume every field in a bucket is a float. If a field is string or boolean, the comparison must match the actual type.

### 5.6. Combining Multiple Conditions

Predicates support common logical and comparison operators:

| Operator | Meaning | Example |
|---|---|---|
| `and` | Both conditions true | `r.site == "hn" and r.device_id == "s07"` |
| `or` | At least one condition true | `r.device_id == "s07" or r.device_id == "s08"` |
| `not` | Negation | `not (r.site == "hn")` |
| `==` | Equal | `r._field == "temp_c"` |
| `!=` | Not equal | `r.status != "offline"` |
| `>`, `>=` | Greater than, greater than or equal | `r._value >= 30.0` |
| `<`, `<=` | Less than, less than or equal | `r._value < 50.0` |
| `=~` | Regular expression match | `r.device_id =~ /^s0[78]$/` |

Use parentheses to make `and`/`or` precedence explicit:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r.site == "hn_plant" and
        (r.device_id == "s07" or r.device_id == "s08")
    )
```

Omitting parentheses in long expressions makes it easy for readers to misinterpret which conditions must hold simultaneously. In real queries, splitting into multiple `filter` steps also makes each condition easier to inspect.

### 5.7. filter() and Empty Tables

By default, `filter()` drops tables that have no remaining records (`onEmpty: "drop"`). To preserve empty tables, specify `onEmpty: "keep"`:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(
        fn: (r) => r.site == "site-khong-co",
        onEmpty: "keep",
    )
```

This option is helpful in pipelines that must retain table/group key structure even when no records match. It does not synthesize fake data or turn empty results into 0. For standard dashboard queries, the default `drop` is usually clearer.

## 6. Combining from(), range(), and filter() in a Logical Order

### 6.1. Standard Query Pattern

A common pattern in InfluxDB 2.x:

```flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) => r._measurement == "environment")
    |> filter(fn: (r) => r._field == "temp_c")
    |> filter(fn: (r) => r.site == "hn_plant")
```

Reading step by step:

1. Select bucket `telemetry`.
2. Keep records from the last 15 minutes.
3. Keep only measurement `environment`.
4. Keep only field `temp_c`.
5. Keep only site `hn_plant`.

Filters can be combined into one predicate:

```flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant"
    )
```

Both express the same logical goal. Separate steps are often easier to debug; a combined predicate is more compact when conditions are simple.

### 6.2. Why Should range Come Early?

The time range is the most important bound in a time-series query. Placing `range()` immediately after `from()` makes the time window explicit and avoids unbounded scans. Subsequent measurement/tag/field filters further narrow the record set.

Do not start with heavy transformations before bounding time. Operations that cannot be pushed down can cause data to be pulled into memory prior to filtering. A readily optimizable pattern is usually:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "environment")
    |> filter(fn: (r) => r.site == "hn_plant")
    |> filter(fn: (r) => r._field == "temp_c")
```

### 6.3. Filter Pushdown: Simple Conditions Help the Engine Optimize

In InfluxDB, certain `range()` and `filter()` operations can be pushed down to the data source/storage rather than executing entirely over data loaded into memory. Pushdown capability depends on engine version and expression shape. For `filter()`, static comparison values are generally easier to push down; performing arithmetic or string concatenation directly inside the predicate can inhibit pushdown.

Harder-to-optimize example:

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r.site == v.provider + v.region)
```

Computing the filter value outside the predicate:

```flux
siteFilter = v.provider + v.region

from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r.site == siteFilter)
```

This is an optimization guideline, not a guarantee that every query pushes down identically across all 2.x releases. When verification is needed, consult query optimization documentation for your exact version and use the Flux profiler to measure actual query duration and cost.

### 6.4. Time Bounds Do Not Replace Tag Filters

A query with `range(start: -1h)` and no measurement/tag filter can still return many kinds of data in the bucket. Conversely, filtering site without a range fails InfluxDB's time-bounded query requirement. Use both:

- `range()` answers "when?"
- `filter()` answers "which data type, which device, which value?"

## 7. Worked Example: From Sensor Data to Query

### 7.1. Preparing Sample Data

Suppose bucket `lab_flux` has the following points. Timestamps are in nanoseconds and correspond to 2025-01-01 UTC:

```text
environment,site=hn_plant,device_id=s07 temp_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s07 temp_c=30.2,humidity_pct=60.5 1735689660000000000
environment,site=hn_plant,device_id=s08 temp_c=29.1,humidity_pct=59.2 1735689600000000000
environment,site=dn_plant,device_id=s09 temp_c=31.4,humidity_pct=65.3 1735689600000000000
```

These lines illustrate four points. Each point has two fields: `temp_c` and `humidity_pct`. Before running queries, verify bucket `lab_flux` holds this data and its retention policy still covers 2025-01-01; if the bucket lacks data or retention has expired, syntactically valid queries still return empty.

### 7.2. Retrieve All Data in a 10-Minute Interval

```flux
from(bucket: "lab_flux")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T00:10:00Z,
    )
```

The output contains tables grouped by measurement/tag/field. Since each point has two fields, Flux represents them as corresponding field-value records in separate tables.

### 7.3. Retrieve Only Hanoi Site Temperatures

```flux
from(bucket: "lab_flux")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T00:10:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant"
    )
```

The output retains only the temperature field at the Hanoi site, covering devices `s07` and `s08`. The humidity field and Da Nang site records are dropped.

### 7.4. Retrieve Only Sensor s07 Readings >= 30°C

```flux
from(bucket: "lab_flux")
    |> range(
        start: 2025-01-01T00:00:00Z,
        stop: 2025-01-01T00:10:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.device_id == "s07"
    )
    |> filter(fn: (r) => r._value >= 30.0)
```

The result is the `temp_c=30.2` reading for `s07`. The 28.5 reading is excluded because it fails the threshold. The `_field` condition runs before the numeric check so `_value` represents numeric temperature values.

### 7.5. Using Relative Time Ranges for Dashboards

Once the lab receives live data, dashboards typically use relative intervals:

```flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant"
    )
```

If the dashboard provides time picker variables, use `v.timeRangeStart` and `v.timeRangeStop` as `start`/`stop` parameters:

```flux
from(bucket: "telemetry")
    |> range(
        start: v.timeRangeStart,
        stop: v.timeRangeStop,
    )
    |> filter(fn: (r) => r._measurement == "environment")
```

These variables are supplied by dashboard environments such as InfluxDB UI/Grafana when properly configured; standalone CLI scripts will not automatically define `v.timeRangeStart` unless those variables are passed.

## 8. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check/Fix |
|---|---|---|
| Query reports missing time range or too broad | `range()` was not called after `from()` | Add `range(start: ...)` |
| Query succeeds but returns no records | Wrong bucket, no data in interval, overly strict filter, or expired retention | Remove filters one by one; verify bucket/time range |
| Data exists but wrong measurement | Predicate specifies wrong `_measurement` name | Verify exact measurement name |
| Expected field not found | Incorrectly filtering by column name like `r.temp_c` | Use `r._field == "temp_c"` |
| Tag filter has no effect | Wrong tag key/value or confusing field with tag | Verify column/tag names and source schema |
| `_value` comparison raises type error | Field not filtered yet; fields have mixed types | Filter `_field` first before numeric comparisons |
| Missing record right on boundary timestamp | Mistaking `stop` as inclusive | Remember `start <= _time < stop` |
| Empty tables missing from output | `filter()` defaults to `onEmpty: "drop"` | Use `onEmpty: "keep"` if downstream requires empty tables |
| Query returns multiple tables | Data is partitioned by group key/series/field | Check group key; do not assume a single table |
| Query is slow despite filters | Wide time range, non-pushdown filter, or large bucket volume | Narrow time range, use static predicates, profile query |
| Integer timestamps point to wrong time | Wrong integer unit | `range()` accepts integer Unix seconds; check UTC and units |
| CLI works while API fails | Token/org/endpoint at HTTP layer differs from script | Verify API request auth and org |

### 8.1. Debug by Adding One Step at a Time

When a complex query returns empty, do not rewrite everything at once. Start from the source and add one condition at a time:

```flux
// Step 1: source and time range only
from(bucket: "lab_flux")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:10:00Z)

// Step 2: add measurement
from(bucket: "lab_flux")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:10:00Z)
    |> filter(fn: (r) => r._measurement == "environment")

// Step 3: add field
from(bucket: "lab_flux")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:10:00Z)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c"
    )

// Step 4: add tag
from(bucket: "lab_flux")
    |> range(start: 2025-01-01T00:00:00Z, stop: 2025-01-01T00:10:00Z)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant"
    )
```

If step 1 is already empty, the issue lies in the bucket, time range, retention, or permissions. If step 1 has data while step 2 is empty, verify the measurement name. Continue this way to isolate the exact predicate dropping the data.

## 9. Self-Assessment Practice

### Exercise 1 — Choosing the Right Bucket and Time Range

Bucket `host_metrics` contains CPU data for the last 30 minutes. Write the beginning of the query.

**Answer:**

```flux
from(bucket: "host_metrics")
    |> range(start: -30m)
```

### Exercise 2 — Filtering Measurement and Field

Retrieve only `usage_idle` from measurement `cpu` over the last 15 minutes.

**Answer:**

```flux
from(bucket: "host_metrics")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "cpu" and
        r._field == "usage_idle"
    )
```

### Exercise 3 — Filtering Tag and Numeric Threshold

Retrieve only temperatures for device `s08` at site `hn_plant` where temperature is greater than 29°C.

**Answer:**

```flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temp_c" and
        r.site == "hn_plant" and
        r.device_id == "s08"
    )
    |> filter(fn: (r) => r._value > 29.0)
```

### Exercise 4 — Splitting Non-Overlapping Time Windows

One export retrieves data from 00:00 to 01:00; the next retrieves from 01:00 to 02:00. Write the two range calls.

**Answer:**

```flux
range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-01T01:00:00Z,
)

range(
    start: 2025-01-01T01:00:00Z,
    stop: 2025-01-01T02:00:00Z,
)
```

Because `stop` is exclusive and `start` is inclusive, a record at exactly 01:00 belongs to the second interval.

### Exercise 5 — Why Is There No `temp_c` Field Value Column?

You run `from(bucket: "telemetry")` and see `_field` equals `temp_c` and `_value` equals 28.5, yet there is no `temp_c` column.

**Answer:** Flux returns data in long form by default; field names live in `_field` and values live in `_value`. Turning fields into separate columns requires a separate pivot/fieldsAsCols transformation; do not write `r.temp_c` in this basic query.

### Self-Check Questions

1. **What does `from()` select?** A bucket or bucket ID as the data source.
2. **Does `from()` bound time automatically?** No; InfluxDB queries must add `range()`.
3. **What does `range(start: -1h)` mean?** Retrieves from one hour ago up to the default `stop` of `now()`.
4. **Do `start` and `stop` share the same boundary rule?** No; `start` is inclusive, `stop` is exclusive.
5. **Which column does `range()` filter?** `_time`.
6. **Which columns does `range()` add?** `_start` and `_stop`; both columns are added to the group key.
7. **What is the primary parameter of `filter()`?** A predicate function `fn` taking record `r` and returning a boolean.
8. **Which column filters measurement?** `_measurement`.
9. **Where are field keys and field values stored?** `_field` and `_value`.
10. **How is tag key `site` accessed?** `r.site` or `r["site"]`.
11. **How are `false` or `null` predicate results handled?** The record is dropped.
12. **How does `filter()` handle empty tables by default?** `onEmpty: "drop"`.
13. **Why filter `_field` before comparing `_value`?** So comparisons match the data type of the selected field.
14. **Can a query return multiple tables?** Yes; data is grouped by group keys such as measurement, tags, and field.
15. **What should you do when a query returns empty?** Check the source bucket/time range first, then add measurement, field, and tag filters step by step.

## 10. Official References

- [InfluxDB OSS 2.x — Query InfluxDB with Flux](https://docs.influxdata.com/influxdb/v2/query-data/get-started/query-influxdb/).
- [Flux — from() function](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/from/).
- [Flux — range() function](https://docs.influxdata.com/flux/v0/stdlib/universe/range/).
- [Flux — filter() function](https://docs.influxdata.com/flux/v0/stdlib/universe/filter/).
- [InfluxDB OSS 2.x — Query fields and tags with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/query-fields/).
- [InfluxDB OSS 2.x — Flux data model and group keys](https://docs.influxdata.com/influxdb/v2/query-data/flux/group-data/).
- [InfluxDB OSS 2.x — Optimize Flux queries](https://docs.influxdata.com/influxdb/v2/query-data/optimize-queries/).
- [InfluxDB OSS 2.x — Flux query basics](https://docs.influxdata.com/influxdb/v2/get-started/query/).

**Key Takeaway:** `from()` selects the bucket; `range()` is required to bound `_time` with start-inclusive/stop-exclusive semantics; `filter()` keeps records matching predicates on measurement, field, tag, or value columns. Flux returns a stream of tables partitioned by group key, not always a single flat table. Writing these three steps in clear order, choosing tight time ranges, and using static predicates make queries easy to read, verify, and optimize by the engine.
