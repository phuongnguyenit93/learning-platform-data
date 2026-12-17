# fill(), interpolate, and Distinguishing Gap Filling from Interpolation

> **Chapter:** Advanced Flux (2.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — master organizing and querying time-series data for metrics, sensors, and events; distinguish tags, fields, timestamps, and InfluxDB generations; practice Telegraf collection, retention, and operational optimization.

## 1. Two Types of Missing Data Require Different Handling

A temperature sensor is expected to send readings every 5 minutes. A query returns the following points:

| Time | Temperature |
| --- | ---: |
| 10:00 | 20 |
| 10:05 | 22 |
| 10:10 | No row |
| 10:15 | 26 |
| 10:20 | Row with `null` value |
| 10:25 | 30 |

There are two distinct situations here:

1. **Missing row at a timestamp:** there is no 10:10 record in the stream. To generate a record on a 5-minute cadence, time interpolation is needed.
2. **Row exists with a `null` value:** there is a 10:20 record, but its value column is empty. To replace the `null` value, use a fill function.

In Flux, two transformations serve different roles:

- `fill()` replaces `null` in a column of **existing rows**. It can assign a fixed value or carry forward the previous non-null value.
- `interpolate.linear()` inserts **new rows** at evenly spaced timestamps and computes values from the two neighboring points.

Do not use these functions interchangeably. `fill()` does not synthesize missing timestamps; `interpolate.linear()` is not meant for replacing every `null` with a previous value or `0`.

```mermaid
flowchart TD
    A["Flux stream"] --> B{"Which kind of missing data?"}
    B -->|"Row exists, value = null"| C["fill(value: ...) or fill(usePrevious: true)"]
    B -->|"No row at expected timestamp"| D["interpolate.linear(every: ...)"]
    C --> E["Stream with nulls replaced"]
    D --> F["Stream with interpolated rows added"]
    E --> G["Quality check / output results"]
    F --> G
```

## 2. fill(): Replacing Nulls in Existing Rows

The `fill()` function replaces `null` values in a column. By default it operates on `_value`; you can specify another column with the `column` parameter.

### 2.1. Replacing nulls with a fixed value

```flux
data
  |> fill(value: 0.0)
```

Input example:

| _time | _value | host |
| --- | ---: | --- |
| 10:00 | 18.2 | app01 |
| 10:01 | null | app01 |
| 10:02 | 19.1 | app01 |

After `fill(value: 0.0)`:

| _time | _value | host |
| --- | ---: | --- |
| 10:00 | 18.2 | app01 |
| 10:01 | 0.0 | app01 |
| 10:02 | 19.1 | app01 |

The replacement value type must match the column type. If `_value` is float, use `0.0`; if integer, use an appropriate integer value. Do not use `0` solely to strip nulls from charts: `0` may have a completely different business meaning from "no measurement".

### 2.2. Repeating the previous non-null value

```flux
data
  |> fill(usePrevious: true)
```

Example:

| _time | _value |
| --- | ---: |
| 10:00 | 20 |
| 10:05 | null |
| 10:10 | null |
| 10:15 | 26 |

Result:

| _time | _value |
| --- | ---: |
| 10:00 | 20 |
| 10:05 | 20 |
| 10:10 | 20 |
| 10:15 | 26 |

If the first row of a table is `null` and has no prior non-null value in that table, it stays `null`. Prior values are never pulled from another table, because each table is processed independently by group key.

### 2.3. Filling nulls in another column

`fill()` is not limited to `_value`:

```flux
data
  |> fill(column: "quality", value: "unknown")
```

This replaces nulls in the `quality` column with the string `"unknown"`. The replacement value must match the target column's type. To fill two columns, chain two separate `fill()` calls:

```flux
data
  |> fill(column: "quality", value: "unknown")
  |> fill(column: "site", value: "unassigned")
```

### 2.4. fill() does not create rows for intervals with no records

Suppose a stream has two rows at 10:00 and 10:10, and no row at 10:05:

| _time | _value |
| --- | ---: |
| 10:00 | 20 |
| 10:10 | 24 |

`fill(usePrevious: true)` does not create a 10:05 row, because no row exists at that timestamp to replace a `null`. The result still has only two rows. This is the single most important difference between filling and interpolation.

### 2.5. Scope follows the group key

`fill()` operates within each table and does not borrow values from another series. If data is grouped by `host`:

- `app01`'s previous value fills nulls only inside the `app01` table.
- `app02`'s values cannot fill `app01`'s nulls.
- Changing the group key before filling changes the scope across which prior values are shared.

Therefore, inspect the group key if a value appears to leak across devices or sites. Use `keys()` to check which columns are grouping; regroup only when you genuinely intend to alter the fill scope.

## 3. interpolate.linear(): Inserting Rows at Missing Timestamps

`interpolate.linear()` belongs to the `interpolate` package. It inserts rows at regular intervals and computes values via linear interpolation.

### 3.1. Input requirements

The function requires:

- A `_time` column of type `time`.
- A `_value` column of type `float`.
- All columns other than `_time` and `_value` must be part of the group key.
- Each table represents an independent series; the group key must keep enough dimensions to identify each series, such as `host`, `device`, `site`, or `sensor`.
- The `every` parameter defines the spacing between inserted timestamps.

Example data:

| _time | _value |
| --- | ---: |
| 10:00 | 10 |
| 10:05 | 20 |
| 10:15 | 40 |

Call:

```flux
import "interpolate"

data
  |> interpolate.linear(every: 5m)
```

Result:

| _time | _value | Source |
| --- | ---: | --- |
| 10:00 | 10 | Actual reading |
| 10:05 | 20 | Actual reading |
| 10:10 | 30 | Interpolated |
| 10:15 | 40 | Actual reading |

The function inserted a row at 10:10; it did not alter the original measured values.

### 3.2. Linear interpolation formula

Given two anchor points:

- Left point: time `t0`, value `v0`.
- Right point: time `t1`, value `v1`.
- Target time to interpolate: `t`, strictly between `t0` and `t1`.

Estimated value:

\[
v(t)=v_0+(v_1-v_0)\frac{t-t_0}{t_1-t_0}
\]

For example, 10 at 10:00 and 40 at 10:15. At 10:05, one-third of the interval has elapsed, so:

\[
v(10{:}05)=10+(40-10)\times\frac{5}{15}=20
\]

At 10:10:

\[
v(10{:}10)=10+30\times\frac{10}{15}=30
\]

Interpolation uses actual elapsed time between the two anchors rather than always taking a simple arithmetic mean. If two anchor points are spaced unevenly, the time ratio scales proportionally.

### 3.3. No extrapolation at the start or end of a series

Interpolation requires two anchor points—one before and one after the timestamp to insert. Therefore:

- No point before the first reading: values prior to the first point cannot be inferred.
- No point after the last reading: values past the last point cannot be inferred.
- Only one point in the table: there is no segment to interpolate.
- No tables/series present: there is no data from which to synthesize a series.

`interpolate.linear()` is not a tool for forecasting the future or backfilling data before a sensor came online. It estimates only inside spans bounded by existing anchor points.

## 4. Combining aggregateWindow() and interpolate.linear()

In metrics and sensor data, raw readings rarely arrive on an exact cadence. You can aggregate into windows first, then interpolate missing timestamps in the aggregated series.

Example: create a 5-minute mean temperature series separately per `site` and `device`:

```flux
import "interpolate"

from(bucket: "sensors")
  |> range(start: -6h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(
      every: 5m,
      fn: mean,
      createEmpty: false,
  )
  |> keep(columns: ["_time", "_value", "site", "device"])
  |> group(columns: ["site", "device"])
  |> sort(columns: ["_time"])
  |> interpolate.linear(every: 5m)
```

Order explanation:

1. `range()` bounds the read span.
2. `filter()` selects the right measurement and field.
3. `aggregateWindow()` computes the mean for each 5-minute window. `createEmpty: false` keeps windows with results; intervals with no records are handled by the subsequent interpolation step.
4. `keep()` drops unnecessary metadata, retaining only timestamp, value, and identifying dimensions.
5. `group()` ensures each `site`/`device` pair forms a separate series.
6. `sort()` orders chronologically within each table.
7. `interpolate.linear()` inserts missing timestamps at a 5-minute cadence between available points.

### 4.1. Why must the group key be right?

The interpolation function requires every column other than `_time` and `_value` to be in the group key. In the example, `site` and `device` are kept and placed in the group key. Thus, points from sensor A are never used as anchors to interpolate sensor B.

If a table still carries extra columns like `firmware_version` or `rack` that are not in the group key, the function may raise an error. You should:

- Drop extra columns with `keep()` if not needed in the output.
- Or add them to `group(columns: [...])` if they genuinely identify a distinct series.

Do not add unneeded dimensions to the group key just to satisfy the function; doing so fragments data into too many tables and reduces available anchor points for interpolation.

### 4.2. Time windows and aggregate timestamps

By default, `aggregateWindow()` assigns the result timestamp using the window's `_stop`. With `every: 5m`, window 10:00–10:05 typically gets timestamp 10:05. `interpolate.linear(every: 5m)` generates subsequent grid points aligned to the stream's cadence.

If a consumer expects the timestamp at the start of the window, set `timeSrc: "_start"` in `aggregateWindow()`. Pick one convention and keep it consistent across dashboards, queries, and alerts; never compare two series where one labels window start and the other labels window end.

### 4.3. Do not enable createEmpty just to get empty rows

`aggregateWindow(createEmpty: true)` can produce empty tables for aggregate functions, but an empty table is not the same as a row with `_time` and a `null` `_value`. `fill()` does not automatically convert empty tables into per-timestamp rows. `interpolate.linear()` requires actual rows as anchor points to interpolate between.

For pipelines interpolating between observed points, typically use `createEmpty: false` and let `interpolate.linear()` insert missing intervals between points. If a complete schedule is needed even when an entire series has no records, build a skeleton/time grid and series list in a separate step.

## 5. Comparing fill() and interpolate.linear()

| Criterion | `fill()` | `interpolate.linear()` |
| --- | --- | --- |
| Target handled | `null` values inside existing rows | Missing timestamps/rows between points |
| Creates new rows | No | Yes |
| Requires `_time` column | Not required for all fill cases | Yes |
| `_value` type | Replacement value must match column type | Must be `float` |
| Prior and next anchors | Fixed value needs none; `usePrevious` needs prior value | Requires two bounding anchor points |
| Series start/end behavior | Leading `null` with no prior remains `null` | Does not extrapolate beyond first/last point |
| Group key impact | Fills within each table | Each table is one series; all columns other than time/value must be in group key |
| Use case | Nulls from transforms/data sources | Missing timestamps on a regular cadence |

### 5.1. Side-by-side example

Stream has rows:

| _time | _value |
| --- | ---: |
| 10:00 | 10 |
| 10:05 | null |
| 10:15 | 40 |

`fill(usePrevious: true)` replaces the `null` at 10:05 with `10`. It keeps the same number of rows.

If row 10:05 does not exist at all:

| _time | _value |
| --- | ---: |
| 10:00 | 10 |
| 10:15 | 40 |

`interpolate.linear(every: 5m)` inserts row 10:05 with value `20` and preserves the two original points. Because the input situations differ, the correct outcomes also differ.

## 6. Data Types, Group Keys, and Stream Preparation

### 6.1. _value must be float

`interpolate.linear()` requires `_value` to be of type `float`. If the source field is integer and interpolation makes sense, cast before calling:

```flux
import "interpolate"

data
  |> map(fn: (r) => ({r with _value: float(v: r._value)}))
  |> interpolate.linear(every: 1m)
```

Casting is valid only when values can be treated as a continuous quantity. Never cast an event ID, status code, or discrete counter to `float` solely to satisfy the type requirement.

### 6.2. All columns except _time and _value must be in the group key

Example input contains:

| _time | _value | host | region |
| --- | ---: | --- | --- |
| 10:00 | 10.0 | app01 | ap-southeast |
| 10:05 | 20.0 | app01 | ap-southeast |

If `host` and `region` remain in the schema without being in the group key, `interpolate.linear()` does not meet its input requirements. Set the group key explicitly:

```flux
data
  |> group(columns: ["host", "region"])
  |> sort(columns: ["_time"])
  |> interpolate.linear(every: 5m)
```

The group key defines series boundaries. Grouping only by `host` when the same host emits data from two regions could merge points into one series. Conversely, adding a very high-cardinality tag to the group key splits data into many tiny tables with fewer anchor points. Choose the exact columns that identify a single series.

### 6.3. Sort chronologically

Interpolation is a time-based transformation; ensure each table is sorted in ascending `_time` order before calling it. In particular, `group()` can alter row order, so place `sort(columns: ["_time"])` after regrouping.

### 6.4. Keep raw data for reference

Interpolated values are synthesized estimates, not ingested sensor points. For dashboards or analyses requiring traceability, keep a separate raw stream or preserve provenance at the application layer. Do not overwrite raw points with interpolated results without a clear storage policy and reproducibility plan.

## 7. When to Use fill vs. interpolate?

| Situation | Recommended Approach | Reason |
| --- | --- | --- |
| Row exists, value column is `null` | `fill(value: ...)` or `fill(usePrevious: true)` | Row exists to replace the value |
| Periodic timestamp missing between two readings | `interpolate.linear(every: ...)` | Need to insert new rows on cadence |
| On/off state holds until next event | `fill(usePrevious: true)` if semantics allow | Prior state remains in effect |
| Temperature/humidity misses a few short cycles | `interpolate.linear()` if linear assumption is reasonable | Estimate between two readings |
| Event counts, logins, transactions, or alarms | Keep missing/unknown; use `0` only if zero events confirmed | Interpolation creates fake event counts |
| Sensor drops offline at the end of the query range | Do not interpolate; mark stale/offline | No right-hand anchor point |
| A device has never sent data | Separate registry/time grid | No table exists to fill or interpolate |
| Counter with resets or wraps | Handle resets/rates separately first | Linear path creates fake rates |

### 7.1. Do not interpolate across long outages without bounds

`interpolate.linear(every: 1m)` can insert a huge number of rows if two points are far apart. If a sensor disconnects for 8 hours, one query can generate hundreds of estimated points. Interpolate only when the gap between points is below a business threshold; if gap limits are needed, check point spacing in processing logic before or after interpolation.

No business rule justifies extending an old reading indefinitely. For offline sensor alerts, use heartbeats, last-seen timestamps, or independent freshness checks. Never use interpolation to disguise an outage as a smooth chart line.

### 7.2. Do not use linear interpolation for discrete data

For example, a door state is `0` (closed) or `1` (open). If the door changes from `0` to `1`, interpolation can produce `0.25`, `0.5`, `0.75`—values with no meaning. For discrete states, use `usePrevious` if state persists until the next event, or leave a gap showing `unknown`.

Similarly, event counts, transaction counts, error counts, and status codes are not continuous quantities. Do not interpolate them like temperature.

## 8. Practical Workflow for Handling Gaps

### Step 1: Determine whether rows exist

Before picking a function, inspect the actual stream:

- Timestamp exists with `null` value: this is a `null` inside a row.
- Expected timestamp is absent: this is a missing row.
- No table exists for a host/device: the series does not appear in the query.

These three cases cannot be solved by a single `fill()` call.

### Step 2: Keep raw series and choose time range

```flux
raw =
  from(bucket: "sensors")
    |> range(start: -12h)
    |> filter(fn: (r) => r._measurement == "environment")
    |> filter(fn: (r) => r._field == "temperature_c")
```

Keep a time span wide enough to include bounding anchor points around the region to interpolate. If the query cuts right across a gap, the left or right anchor may fall outside the range and become unavailable.

### Step 3: Aggregate to a uniform cadence and interpolate

```flux
import "interpolate"

raw
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "_value", "site", "device"])
  |> group(columns: ["site", "device"])
  |> sort(columns: ["_time"])
  |> interpolate.linear(every: 5m)
```

This pipeline interpolates gaps only between windows that produced results. It does not synthesize a series for a device with zero records in the range.

### Step 4: Fill remaining nulls according to explicit policy

If output after a transformation still has existing rows with `null` and business rules dictate replacing them with a specific value, apply `fill()`:

```flux
data
  |> fill(value: 0.0)
```

Do not attach `fill(value: 0.0)` to every interpolation pipeline out of habit. Verify whether `null` truly means zero. If downstream consumers need to distinguish "interpolated", "null-filled", and "actually measured", preserve provenance downstream.

## 9. Common Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `fill()` runs but missing timestamps still do not appear | `fill()` only replaces `null` in existing rows | Use `interpolate.linear()` for timestamp gaps between two anchors |
| `interpolate.linear()` reports missing `_time` or `_value` | Stream lacks the required schema | Retain both columns before interpolating |
| Data type error on `_value` | `_value` is not `float` | Cast to `float` if data semantics allow |
| Error because other columns are not in the group key | Extra tags/dimensions remain in schema ungrouped | Use `group(columns: [...])` with series-identifying columns |
| One host's values appear in another host | Group key merged series improperly | Group by host/device/site before interpolating |
| No new rows at start or end of range | Missing a bounding anchor point | Widen range if real data exists; do not extrapolate without basis |
| No output for completely offline device | No table/anchor points exist | Join against a registry or time grid in another layer |
| Row count explodes | Gap between two points is huge or `every` is too small | Cap gaps, increase `every`, or skip interpolating long outages |
| Output out of order after `group()` | `group()` does not guarantee sort order | Call `sort(columns: ["_time"])` |
| Interpolated values make no sense for states/counters | Linear assumption invalid | Use appropriate fill or keep missing/unknown |

## 10. Self-Test Exercises with Answers

**Q1.** A table has a row at 10:00 with value 10, a row at 10:05 with value `null`, and a row at 10:10 with value 20. Which function replaces the `null` at 10:05 with 10?  
**Answer:** `fill(usePrevious: true)`. Row 10:05 already exists; only its `null` value needs replacement.

**Q2.** A table has only two rows: 10:00 = 10 and 10:10 = 20. You want to add row 10:05 = 15. What do you use?  
**Answer:** `interpolate.linear(every: 5m)` after importing the `interpolate` package and ensuring `_time` and float `_value`.

**Q3.** Why can't `fill(value: 0.0)` create a row at 10:05 if the stream has no row at that timestamp?  
**Answer:** Fill only replaces `null` inside existing rows; it does not create new timestamps or rows.

**Q4.** Can `interpolate.linear()` interpolate a value before the first point?  
**Answer:** No. It needs two bounding anchor points on either side; the function does not extrapolate at boundaries.

**Q5.** Why does `interpolate.linear()` require all columns other than `_time` and `_value` to be in the group key?  
**Answer:** So each table represents an independent series and interpolated values never mix across different series.

**Q6.** `_value` is an integer; can it be cast to float?  
**Answer:** Yes, if the data represents a continuous quantity and casting makes semantic sense; never cast status codes or discrete IDs just to run the function.

**Q7.** A sensor has zero points in the time range. Will `interpolate.linear()` create a series for that sensor?  
**Answer:** No. There is no table or anchor points to interpolate; a separate registry or time grid is required.

**Q8.** Why shouldn't you interpolate event counts or door states?  
**Answer:** Those are discrete data; intermediate values such as 0.4 events or 0.5 open door have no meaning.

## 11. Version Scope and Compatibility

- The `interpolate` package was introduced in Flux 0.87.0. Verify the Flux version bundled in your InfluxDB server before deploying; do not rely solely on server version names.
- Package documentation lists support for InfluxDB OSS 1.7/1.8/1.11 and 2.0–2.7, along with corresponding Cloud/Enterprise editions. Individual builds or managed services may vary; test a small query against the exact target endpoint before promoting to dashboards.
- Flux is currently in maintenance mode. InfluxDB 3 does not officially support Flux; when migrating to InfluxDB 3, fill/interpolation logic must move to SQL or application-layer processing.

Do not assume a Flux query running on one server release guarantees ongoing stdlib API expansion. For new systems, define a long-term query strategy and keep interpolation logic independently testable.

## 12. Checklist for Choosing the Right Transformation

- [ ] Identified whether the issue is a missing row, a `null` within a row, or a missing series altogether.
- [ ] Used `fill(value:)` when `null` should be replaced by a meaningful constant.
- [ ] Used `fill(usePrevious: true)` when the previous value remains valid and stays within the same table.
- [ ] Used `interpolate.linear()` when inserting evenly spaced timestamps between two anchor points.
- [ ] Ensured `_time` is present and `_value` is float.
- [ ] Included all columns other than `_time`/`_value` in the group key.
- [ ] Grouped accurately by host/device/site to avoid mixing series.
- [ ] Sorted by `_time` after regrouping.
- [ ] Chose `every` matching desired cadence and bounded gap length.
- [ ] Avoided extrapolating at series start/end or synthesizing completely absent series.
- [ ] Retained raw data and tracked provenance if consumers must distinguish measured vs. synthesized values.
- [ ] Avoided interpolating discrete states, event counts, or resetting counters.

### Official References

1. [Flux — fill() function](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/): replacing nulls with fixed values or previous non-null values.
2. [InfluxDB OSS 2.x — Fill null values in data](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/): fill does not create empty time windows; it only replaces nulls in existing rows.
3. [Flux — interpolate package](https://docs.influxdata.com/flux/v0/stdlib/interpolate/): package details, Flux versions, and support scope.
4. [Flux — interpolate.linear()](https://docs.influxdata.com/flux/v0/stdlib/interpolate/linear/): `_time`/float `_value`/group key requirements and regular row insertion examples.
5. [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/): `createEmpty`, `timeSrc`/`timeDst`, and aggregate vs. selector behavior on empty windows.
6. [InfluxData — The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/): Flux maintenance status and product scope.

**Key Takeaway:** `fill()` replaces nulls in existing rows; `interpolate.linear()` inserts new rows at an even cadence and estimates values between two anchor points. Interpolation requires `_time`, float `_value`, and a proper group key; it does not extrapolate at boundaries, synthesize series with no prior data, or turn estimated values into real measurements.