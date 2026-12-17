# Representing Units, Timezones, Missing Data, and Multiple Series

> **Chapter:** Dashboards and Alerts  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Standardizing how dashboards read and present time-series data: measurement units, timestamps and timezones, gaps/null/zero, creating time windows, and splitting multiple series by tags. Query examples distinguish InfluxDB 1.x/2.x (InfluxQL or Flux) from InfluxDB 3 (SQL).

## 1. Dashboards Must Preserve Data Semantics

A chart can look visually appealing yet still mislead if the vertical axis omits units, displayed timestamps are shifted by timezone, data-loss gaps are connected into continuous lines, or multiple devices are merged into a single series.

Before building a panel, clarify four things:

1. **What physical quantity does the value represent?** Temperature, pressure, humidity, flow rate, power, or event count.
2. **In what unit is the value stored?** For example, `temp_c` is °C, `pressure_kpa` is kPa, `humidity_pct` is percent.
3. **Which point in time is represented?** Measurement time, ingest time, or the start/end boundary of an aggregation window.
4. **What entity does each line represent?** A device, a site, a CPU core, or a tag combination.

InfluxDB stores data and returns query results; number formatting, time-axis timezone selection, series naming, and gap connection behavior are generally determined by the dashboard/visualization. Do not treat display formatting as a data transformation.

A practical convention is to store measurements in standardized schema units, store timestamps in UTC, and place entity identifiers in tags. Dashboards then select presentation units, timezones, and missing-data rendering according to the audience's purpose.

## 2. Representing Measurement Units Accurately

### 2.1. InfluxDB Does Not Know a Field's Unit Automatically

Field `temp=28.4` is just a numeric value. InfluxDB cannot infer whether it is 28.4 °C, °F, or K. Similarly, `value=12` could be 12 bytes, 12 KiB, 12 watts, or 12 percent.

Make units explicit through field names, schemas, data dictionaries, and dashboard configurations:

| Quantity | Suggested Field Name | Consistent Storage Unit | Notes |
|---|---|---|---|
| Temperature | `temp_c` | °C | Do not mix Celsius and Fahrenheit in the same field |
| Relative humidity | `humidity_pct` | % (0–100) | Document the 0–100 convention; do not mix with 0–1 |
| Pressure | `pressure_kpa` | kPa | If source emits Pa, convert before writing or use a separate field |
| Power | `power_w` | W | Do not mix W and kW |
| Capacity | `memory_bytes` | byte | Dashboards can format as B, KiB, MiB |
| Flow rate | `flow_l_min` | L/min | Clarify whether instantaneous rate or total volume |
| Counter | `requests_total` | request | Cumulative counter differs from request/s rate |

Unit-suffixed field names help query authors and panel builders immediately recognize metric meaning. If your organization uses another naming convention, apply it consistently across all measurements/tables and schema documentation.

### 2.2. Unit Formatting Does Not Automatically Convert Values

In Grafana, **Standard options → Unit** controls how values are formatted when displayed. For instance, selecting Celsius displays `28.4` alongside the °C symbol. This option does not convert `28.4` into Fahrenheit or alter stored values in InfluxDB.

If a field is stored in °C but must be presented in °F, perform an intentional conversion:

\[
F = C \times \frac{9}{5} + 32
\]

Example in Flux:

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> map(fn: (r) => ({
        r with
        _value: r._value * 9.0 / 5.0 + 32.0,
        _field: "temp_f"
    }))
~~~

Example in InfluxDB 3 SQL:

~~~sql
SELECT
    time,
    site,
    device,
    temp_c * 9.0 / 5.0 + 32.0 AS temp_f
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time;
~~~

The resulting field name must reflect the new unit. Never apply a °F label to numbers that are still °C.

With prefixed units, understand the exact source data. Selecting `bytes` in Grafana can display 1,500,000 bytes scaled appropriately; selecting `bits/sec` for a field storing bytes/s corrupts meaning unless multiplied by 8. Number formatting and unit conversion are two separate operations.

### 2.3. Percentages Require a Single Convention

These two ways of storing humidity are not equivalent for display:

- `humidity_pct = 65.0`: value 65 percent, usually with an axis from 0 to 100.
- `humidity_ratio = 0.65`: ratio from 0 to 1, requiring percentage formatting that multiplies by 100 or an explicit convention.

If you select the Percentage (0–1) unit in a dashboard, ensure the underlying data truly lies in 0–1. If the field stores 65 while the dashboard interprets it as 0–1, the chart will display 6,500%. The safest practice is standardizing at the producer and encoding the convention in the field name.

### 2.4. Do Not Combine Different Units on the Same Axis

For example, temperature in °C and humidity in % both vary over time but do not share the same unit or scale. Plotting both on one vertical axis can make one curve look flat or create artificial visual swings.

Prefer:

- Splitting panels if viewers need to compare absolute values.
- Using dual axes when temporal correlation truly must be seen side by side; label each axis unit clearly.
- Using normalized charts (e.g., indexed to 100 at the start) only when the goal is comparing relative trends, and explicitly document the normalization.
- Never stacking unrelated quantities just to save space.

In Grafana, field overrides allow setting Unit, Display name, Axis placement, and per-field/series properties. Use overrides when a panel contains fields with different meanings.

## 3. Timestamps and Timezones

### 3.1. InfluxDB Stores Timestamps in UTC

InfluxDB timestamps are Unix time with nanosecond precision. InfluxDB stores and returns timestamps in UTC; timezones primarily determine display formatting or calendar window boundaries.

For example, a measurement at 07:00 in Vietnam (UTC+07:00) corresponds to `2025-01-01T00:00:00Z`. These represent the same instant, not two different events.

Keep timestamps in UTC in storage and comparison logic. For display, pick the dashboard or viewer's timezone. Avoid writing local timestamps labeled as UTC, as doing so shifts the actual instant in time.

### 3.2. Choosing a Dashboard Timezone

In InfluxDB OSS 2.x, dashboards allow choosing Local time or UTC. In Grafana, dashboard settings can use Browser time or a fixed IANA timezone such as `Asia/Ho_Chi_Minh`, `Europe/London`, or `UTC`.

How to choose:

| Scenario | Recommended Timezone | Rationale |
|---|---|---|
| Personal dashboard | Browser/local time | Viewer reads in local wall-clock time |
| Multi-country NOC | UTC or fixed to operations center | Everyone references the exact same anchor |
| Single-site plant | Plant's IANA timezone | Shifts and events follow local time |
| Scheduled recurring reports | Fixed timezone | Output does not change based on recipient's machine |
| Distributed incident investigation | UTC | Easy correlation against logs across systems |

If Browser time is chosen, two people in different timezones see the same data point labeled with different hours. That is expected since they are viewing the same instant. For reproducible operational reports, save dashboards with a fixed timezone.

### 3.3. Changing Timezone Does Not Alter the Instant

Example:

~~~text
2025-01-01T00:00:00Z
2025-01-01T07:00:00+07:00
~~~

Both strings represent the same instant. When converting from UTC to Vietnam time, do not add seven hours to the data and write a new timestamp; simply format the same instant with the `+07:00` offset.

InfluxDB 3 SQL supports `tz()` to convert timestamps into a specified timezone. This can generate a display column in table results:

~~~sql
SELECT
    time,
    tz(time, 'Asia/Ho_Chi_Minh') AS local_time,
    site,
    temp_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
ORDER BY time;
~~~

For time-series charts, usually return the original timestamp column and let the dashboard format the axis according to its timezone. Only create a `local_time` column when users need local wall-clock time in a table or when the query requires local calendar boundaries.

### 3.4. Grouping by Local Day Differs from Grouping Every 24 Hours UTC

A calendar day in UTC+07:00 begins at 00:00 local time, which corresponds to 17:00 UTC the previous day. If a query groups by UTC day, boundaries will differ from the plant's reporting day.

With Flux, `option location` sets the default timezone for window boundaries. It affects how windows are computed across daylight saving transitions without altering the underlying `_time` column values, which remain UTC:

~~~flux
import "timezone"

option location = timezone.location(name: "Asia/Ho_Chi_Minh")

from(bucket: "telemetry")
    |> range(start: -7d)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> aggregateWindow(every: 1d, fn: mean)
~~~

With InfluxDB 3 SQL, `date_bin()` creates duration-based bins anchored to an origin; `date_bin_wallclock()` is appropriate when you need calendar-clock windows for a specific timezone, especially across DST boundaries:

~~~sql
SELECT
    date_bin_wallclock(
        INTERVAL '1 day',
        tz(time, 'Asia/Ho_Chi_Minh')
    ) AS local_day,
    site,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '7 days'
GROUP BY 1, site
ORDER BY 1, site;
~~~

Do not apply local timezones mechanically to every dashboard. Choose UTC for cross-system correlation and local timezones for reports aligned to workdays, shifts, or civil calendars.

### 3.5. Watch Out for DST and Day/Week Boundaries

Some timezones observe daylight saving time (DST), making a calendar day 23 or 25 hours long. A fixed `24h` window is not always equivalent to one calendar day in those regions.

If reporting by local calendar, use wall-clock functions and timezone databases rather than adding a fixed offset. In InfluxDB 3 SQL, `date_bin_wallclock()` handles calendar boundaries and DST for the specified timezone. In Flux, use `timezone.location()` via `option location` or the `location` parameter on window functions.

Vietnam does not currently observe DST, but data from multinational systems may still require handling regions where offsets change. Never assume every day is exactly 24 hours when computing global reports.

## 4. Understanding Missing Data Properly

### 4.1. No Data, Null, and Zero Are Three Different States

| State | Meaning | Example |
|---|---|---|
| No row/point | No record exists at that time or window | Device disconnected, agent stopped sending |
| `null` | Row or aggregated window exists, but field value is absent | Empty window after gap-fill, undefined value |
| `0` | A measured value equal to 0 | Power actually equals 0 W, request count is 0 |

Do not turn every gap into 0. If a temperature sensor stops sending, 0°C could mislead operators into thinking temperature plunged. Conversely, for a windowed event counter where the data contract defines no events as zero, filling zero can be reasonable.

Dashboards should preserve the ability to distinguish:

- No new points arrived within the expected period.
- The query returned null because a window had no samples.
- The producer sent a measurement whose value was 0.
- Data was excluded due to filters, retention, or time range.

### 4.2. Missing Data Has Many Causes

When seeing a gap on a chart, check in order:

1. Did the device/agent actually send data during that interval?
2. Do source timestamps fall within the dashboard's time range?
3. Are timestamps scaled in the wrong unit (s/ms/ns) or shifted by timezone?
4. Does the query filter the wrong tag, field, or measurement/table?
5. Does the aggregation window generate empty rows or drop empty windows?
6. Did a retention policy or bucket/database purge old data?
7. Is the dashboard capping point counts, downsampling, or refreshing slowly?

An empty panel does not prove the database lacks data. Test the query directly with a narrow time range, then compare raw results with aggregated results.

### 4.3. Choosing a Fill Policy by Field Semantics

| Data Type | How to Represent Missing Periods | When Filling Is Appropriate |
|---|---|---|
| Periodic temperature/pressure | Leave as gap or null | LOCF only when old values remain meaningful and a staleness limit exists |
| Device state (on/off) | Carry last state along with last updated time | LOCF can be used within a maximum allowed age |
| Event count per bucket | Gap or 0 per producer contract | Fill 0 if missing row truly means zero occurrences |
| Cumulative counter | Do not arbitrarily set to 0 | Hold latest value if displaying state, without hiding sample loss |
| Value derived from two samples | Leave null if insufficient data | Interpolate when the model and sample spacing justify it |

`LOCF` (last observation carried forward) retains the latest value. It works well for step-wise statuses, though it can mask that a sensor stopped reporting. If used, impose a data age limit (staleness) and display the timestamp of the last sample.

Linear interpolation estimates values between two known points. Do not use it for discrete events, boolean states, alerts, or counts without a valid domain model justifying it.

## 5. Handling Gaps Across InfluxDB Generations

### 5.1. InfluxQL: `fill` for `GROUP BY time()` Windows

InfluxQL supports `GROUP BY time()` and `fill()` to specify values for intervals with no data. InfluxDB 1.x/2.x InfluxQL example:

~~~sql
SELECT mean("temp_c")
FROM "sensor_readings"
WHERE time >= now() - 6h AND time <= now()
GROUP BY time(5m), "site", "device"
fill(null);
~~~

Common options:

| `fill()` | Behavior | Risk/Usage |
|---|---|---|
| `fill(null)` | Keeps null in empty buckets | Suitable for showing gaps |
| `fill(0)` | Replaces empty buckets with 0 | Use only when missing samples truly equal zero |
| `fill(previous)` | Uses the previous known value | Can mask stale data |
| `fill(linear)` | Linearly interpolates between points with data | Not suitable for every field type |
| `fill(none)` | Drops empty buckets | May prevent charts from showing missing-data gaps |

`GROUP BY time()` aligns buckets to preset time boundaries independent of the start time in `WHERE`. A bucket's output timestamp is the window boundary, not the exact timestamp of an original sample. When reading charts, understand these are interval-aggregated values.

### 5.2. Flux 2.x: `aggregateWindow` and `fill`

Flux provides `aggregateWindow()` to downsample over time windows:

~~~flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: true
    )
~~~

`createEmpty: true` instructs Flux to emit empty tables for windows without data. Per Flux semantics, aggregate functions can return empty tables; selector functions like `last`/`max` drop empty tables by design. An empty table is not the same as a row containing `_time` and `_value = null`, so do not assume this option automatically inserts a null point at every boundary.

The `fill()` function replaces null values in existing rows:

~~~flux
data
    |> fill(value: 0.0)
~~~

Or carries forward the previous non-null value:

~~~flux
data
    |> fill(usePrevious: true)
~~~

**Limitation to remember:** `fill()` does not generate timestamps for intervals with no rows at all. It only replaces nulls in existing rows. Therefore, `aggregateWindow(createEmpty: true)` and `fill()` address two related but different tasks; for selectors or full interpolation needs, examine the pipeline and input data separately.

For temperature dashboards, the safe approach is usually leaving null/gaps clearly visible. Only use `fill(value: 0.0)` if 0 is a valid domain meaning for an eventless interval.

### 5.3. InfluxDB 3 SQL: `date_bin` and `date_bin_gapfill`

`date_bin()` groups timestamps into uniform intervals, but does not generate rows for intervals lacking data:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY _time, site, device
ORDER BY _time;
~~~

To generate rows for missing buckets, use `date_bin_gapfill()`:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time <= now()
GROUP BY _time, site, device
ORDER BY _time;
~~~

`date_bin_gapfill()` requires time bounds in `WHERE`. Empty buckets are generated with the bucket timestamp and a null aggregate value. You can keep null so the dashboard renders gaps.

If domain logic permits interpolation:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    interpolate(avg(temp_c)) AS avg_temp_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time <= now()
GROUP BY _time, site, device
ORDER BY _time;
~~~

If you need to carry forward the last observation:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    locf(avg(temp_c)) AS avg_temp_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '6 hours'
    AND time <= now()
GROUP BY _time, site, device
ORDER BY _time;
~~~

Both `interpolate()` and `locf()` must be used with `date_bin_gapfill()` and an aggregate expression. `locf()` can draw a continuous line even after a sensor stops sending; production dashboards should combine it with checking the last seen data timestamp or applying staleness limits at the query/application layer.

### 5.4. Gaps in Grafana Differ from Filling in Queries

Grafana has a **Connect null values** option for time series:

- **Never:** do not connect across null spans.
- **Always:** connect points on both sides of a null span.
- **Threshold:** connect only if the gap does not exceed a configured threshold.

This option controls line rendering; it does not create new data in InfluxDB and does not turn null into zero. Choosing Always can draw a line across a long telemetry outage, creating the impression that the sensor reported continuously.

For physical measurements, start with Never to preserve gaps. Only pick Threshold once sampling cadence and ingest latency are well understood. For state metrics that hold until the next event, LOCF in the query can be used, but staleness should be surfaced after an allowed limit.

## 6. Displaying Multiple Series on the Same Dashboard

### 6.1. A Series Is Distinguished by Tag Set and Measurement/Table

In InfluxDB 1.x/2.x, a time series is identified by its measurement and tag set. In InfluxDB 3, table and tag set combined with timestamp identify rows. Tags like `site`, `device`, `host`, and `region` typically describe the subject or context of the measurement.

Example points:

~~~text
sensor_readings,site=plant-a,device=s07 temp_c=28.4 1735689600000000000
sensor_readings,site=plant-a,device=s08 temp_c=27.9 1735689600000000000
sensor_readings,site=plant-b,device=s12 temp_c=29.1 1735689600000000000
~~~

If a query filters only `_field = temp_c` without preserving or grouping by `site` and `device`, the dashboard may receive multiple tables/series or one combined result depending on the pipeline. To keep each device as a distinct curve, retain the identifying tags in the output.

Do not place per-event varying values (such as random request IDs) into legends if viewers do not need them. A query returning thousands of series is unreadable even if the database can return it.

### 6.2. InfluxQL: `GROUP BY` Tags to Create Multiple Series

In InfluxQL, `GROUP BY` can group by one or more tags. Example:

~~~sql
SELECT mean("temp_c")
FROM "sensor_readings"
WHERE time >= now() - 6h
GROUP BY time(5m), "site", "device"
fill(null);
~~~

Each `site` and `device` combination becomes a separate result group. Dashboards can use tag values as legend labels, such as:

- `plant-a / s07`
- `plant-a / s08`
- `plant-b / s12`

InfluxQL does not support `GROUP BY` on fields. If you want to compare along a dimension, that dimension must be modeled as an appropriate tag in the schema.

### 6.3. Flux: Group Keys Determine How Tables Split

Flux organizes results into tables; the group key determines which columns share identical values within a table. After `filter()`, tags such as `site` and `device` typically remain in the group key, creating separate tables.

Example keeping one table per site/device:

~~~flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> aggregateWindow(every: 5m, fn: mean)
    |> group(columns: ["site", "device"])
    |> sort(columns: ["_time"])
~~~

`group()` changes the group key and can change the number of output tables. This function does not guarantee row order; if the pipeline needs chronological order after regrouping, call `sort()`.

Do not call `group()` with no arguments accidentally: `group()` with an empty column list merges data into a single table, potentially mixing multiple devices into one stream. Merge only when the goal is aggregating across devices into one combined value.

### 6.4. Flux `pivot` When Turning Multiple Fields into Columns

By default, field data in Flux is in long format: each field has `_field` and `_value`. To plot temperature and humidity as two distinct fields on the same panel, you can use `pivot()`:

~~~flux
from(bucket: "telemetry")
    |> range(start: -6h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        (r._field == "temp_c" or r._field == "humidity_pct")
    )
    |> aggregateWindow(every: 5m, fn: mean)
    |> pivot(
        rowKey: ["_time", "site", "device"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> group(columns: ["site", "device"])
    |> sort(columns: ["_time"])
~~~

The output contains columns `temp_c` and `humidity_pct`. Because these two fields have different units, configure separate Units/Axes when plotting or split panels. `pivot()` only reshapes the result table; it does not convert units.

`pivot()` requires a row key uniquely identifying a logical row. If multiple values land on the same `rowKey` and `columnKey` combination, one value can overwrite another in the pivoted output. Aggregate or disambiguate identity before pivoting.

### 6.5. InfluxDB 3 SQL: `GROUP BY` Tags and `date_bin`

InfluxDB 3 SQL can group by tag columns and time bins:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY _time, site, device
ORDER BY _time, site, device;
~~~

Each tag combination yields a separate output series. If only a plant-wide trend is needed, omit `device` and `site` from the grouping, understanding that the result is then an aggregate across devices rather than a single device series.

Example averaging per site:

~~~sql
SELECT
    date_bin(INTERVAL '5 minutes', time) AS _time,
    site,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY _time, site
ORDER BY _time, site;
~~~

Do not select `device` in the query if intentionally aggregating by site; conversely, do not omit the `device` tag when you need to identify which specific device is anomalous.

## 7. Naming and Formatting Multiple Series for Readability

### 7.1. Legends Should Answer "Whose Line Is This?"

Legend names should include the exact dimensions viewers need to tell apart. For example:

| Confusing Name | Clear Name |
|---|---|
| `mean` | `plant-a / s07` |
| `temp_c {device=s07}` | `Temperature · Plant A · S07` |
| `value 1`, `value 2` | `Plant A / S07`, `Plant A / S08` |
| `sensor_readings` | `Average Temperature · Plant A` |

In Grafana, use Display name/field overrides or aliases referencing existing data frame labels. Do not create new tags merely to prettify legends; use dimensions that already carry business meaning.

### 7.2. Limiting Displayed Series

A panel with hundreds of lines rarely helps operators find root causes. Instead:

- Allow filtering by `site`, `device`, `host` using dashboard variables.
- Default to showing a single site or key group of devices.
- Use tables to compare a snapshot across many devices rather than plotting every line simultaneously.
- Use heatmaps or per-row status views if the goal is comparing many entities.
- Build summary panels by site/region and drill down to detail panels.
- Keep legends readable, sorting by value or name when the visualization supports it.

### 7.3. Do Not Compare Different-Unit Series as If Homogeneous

If a panel includes `temp_c`, `humidity_pct`, and `power_w`, set a dedicated Unit for each field. If scales differ widely, split panels or use separate axes with clear labels. Tooltips must show the exact field name and unit so viewers do not misread values.

If normalizing to percentage change or an index, name it like `temp_index_100` and document the baseline. Never leave a normalized value labeled as °C or W.

## 8. Comprehensive Example: Multi-Site Sensor Monitoring Dashboard

### 8.1. Input Schema

Assume fields are stored consistently:

| Component | Type/Meaning |
|---|---|
| `site` | Tag: plant or region |
| `device` | Tag: stable sensor identifier |
| `temp_c` | Field: temperature in °C |
| `humidity_pct` | Field: humidity 0–100% |
| `power_w` | Field: power in W |
| `time` | UTC timestamp of measurement |

The dashboard has three panels:

1. Temperature by device: unit °C, multiple series by `site/device`.
2. Humidity by device: unit %, axis appropriately bounded 0–100.
3. Power by site: unit W or kW, aggregated per site.

Do not put all three quantities on the same vertical axis. Share the dashboard time range and timezone for temporal alignment.

### 8.2. Flux Query for Temperature by Device

~~~flux
from(bucket: "telemetry")
    |> range(start: -12h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temp_c"
    )
    |> aggregateWindow(every: 5m, fn: mean, createEmpty: true)
    |> group(columns: ["site", "device"])
    |> sort(columns: ["_time"])
~~~

Display configuration:

- Unit: Celsius.
- Display name: `site / device`.
- Connect null values: Never.
- Legend: show `site` and `device`.
- Dashboard timezone: `Asia/Ho_Chi_Minh` for operations teams in Vietnam or UTC for global teams.

### 8.3. SQL Query for InfluxDB 3

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS _time,
    site,
    device,
    avg(temp_c) AS avg_temp_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '12 hours'
    AND time <= now()
GROUP BY _time, site, device
ORDER BY _time, site, device;
~~~

To preserve gaps, do not apply `interpolate()` or `locf()` unless a business requirement calls for it. The panel can display nulls as gaps.

### 8.4. InfluxQL Query for InfluxDB 1.x/2.x

~~~sql
SELECT mean("temp_c")
FROM "sensor_readings"
WHERE time >= now() - 12h AND time <= now()
GROUP BY time(5m), "site", "device"
fill(null);
~~~

For InfluxQL, tag names in `GROUP BY` must correspond to actual tag keys. If `device` is currently a field, InfluxQL cannot use it to create series groups like a tag.

## 9. Diagnosing Misconfigured Charts

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Value is right but unit symbol is wrong | Wrong panel/override Unit | Check Standard options → Unit |
| Value is 100× too large | Data is % 0–100 while dashboard expects 0–1 | Verify field convention and unit |
| Timestamps shifted by 7 hours | Browser time/UTC or data offset applied twice | Compare raw UTC timestamp with dashboard timezone |
| Daily reports off by a day | Grouped by UTC instead of local calendar day | Check `location`, `date_bin_wallclock`, or timezone |
| Line connects across outage | Connect null values set to Always | Switch to Never or configure Threshold |
| Gaps turn into 0 | Query `fill(0)` or dashboard default fill | Check pipeline and data contract |
| Multiple devices collapse into one line | Group key/tags dropped or query over-aggregated | Keep `site`, `device` in grouping/results |
| Too many legend items | Query returns too many tag combinations | Add filters/variables, aggregate, or drill down |
| Two lines same color / hard to distinguish | Many series with insufficient palette contrast | Reduce series count or use tables/heatmaps |
| Timestamps exist without values | Empty buckets gap-filled as null | Distinguish null from zero and check source |
| Missing first/last points on chart | Range/window alignment or time bounds | Check WHERE, `aggregateWindow`, and bucket boundaries |
| Flat temperature line after sensor stops sending | Unbounded LOCF/previous fill | Check last-seen data timestamp and stale threshold |

## 10. Pre-Share Dashboard Checklist

### Units and Scales

- [ ] Every field has an agreed, identifiable unit.
- [ ] Panel units match the actual unit of the data.
- [ ] If unit conversion occurs, the query performs explicit conversion.
- [ ] Percentages follow a single 0–1 or 0–100 convention.
- [ ] Quantities with different units do not share an inappropriate single axis.

### Timestamps and Timezones

- [ ] Source timestamps are stored/interpreted in UTC.
- [ ] Dashboard uses a timezone suited to viewers and reporting goals.
- [ ] Local daily reports use calendar boundaries in the right timezone.
- [ ] Multinational data handles DST when required.
- [ ] Offsets are not added to timestamps and then shifted a second time by the dashboard.

### Missing Data

- [ ] Viewers can distinguish null, no row, and zero.
- [ ] `fill(0)` is used only when the domain confirms zero is accurate.
- [ ] LOCF has a staleness cap if used for sensors/states.
- [ ] Interpolation is used only when data fits an appropriate model.
- [ ] Connect null values does not conceal outages.

### Multiple Series

- [ ] Queries preserve the tags needed to identify series.
- [ ] Legends describe site/device/host clearly.
- [ ] Displayed series count stays readable.
- [ ] Fields with different units are formatted individually.
- [ ] Pivot/group operations do not unintentionally merge independent devices.

## 11. Exercises and Solutions

### Exercise 1 — Does the Dashboard Unit Convert Data?

Field `temp_c` stores 28.4. Does selecting Fahrenheit in the Unit option automatically turn 28.4°C into 83.12°F?

**Answer:** No. The Unit option formats the value and symbol. To convert to Fahrenheit, the query or processing layer must compute `C * 9 / 5 + 32` and name the resulting field accordingly.

### Exercise 2 — UTC Timestamps vs. Local Time

A point has timestamp `2025-01-01T00:00:00Z`. A Vietnam dashboard displays 07:00. Was the data shifted?

**Answer:** No. It is the same instant rendered at UTC+07:00. Do not rewrite timestamps with seven hours added.

### Exercise 3 — Does No Row Mean Zero?

A sensor stops sending for 15 minutes. The query returns no rows for this interval. Should `fill(0)` be used?

**Answer:** No if the field is temperature, pressure, or a measured reading. Missing rows may indicate an outage; zero is a different real measurement. Keep gaps or use a dedicated stale status.

### Exercise 4 — Does Flux `fill` Create New Timestamps?

A Flux pipeline uses `fill(value: 0.0)`, yet one window has no rows at all. Does `fill()` generate a timestamp for that window?

**Answer:** No. `fill()` replaces nulls in existing rows. Generate empty windows with `aggregateWindow(createEmpty: true)` under appropriate semantics, or use another gap-fill method.

### Exercise 5 — InfluxDB 3 SQL Gap-Fill

An SQL query needs to produce 5-minute buckets for intervals without data. Which function should be used?

**Answer:** `date_bin_gapfill(INTERVAL '5 minutes', time)` with time bounds supplied in WHERE. The aggregate value of empty buckets defaults to null.

### Exercise 6 — When to Use LOCF?

A field representing valve state `open/closed` only emits on state changes. Can the latest state be held on the dashboard?

**Answer:** LOCF can be used if the state remains valid until the next update. However, bound the staleness duration or show the last update timestamp so unresponsive devices are not masked.

### Exercise 7 — Why Is a `device` Tag Needed?

A panel needs one line per sensor. `device` is currently stored as a field. Can InfluxQL run `GROUP BY device`?

**Answer:** No. InfluxQL `GROUP BY` only groups by tags and time intervals. If `device` is a series-identifying dimension, the schema must store it as an appropriate tag.

### Exercise 8 — Flux `group()`

After querying multiple devices, a pipeline calls `group()` with no arguments. Why can devices merge into one table?

**Answer:** `group()` with empty columns ungroups all data and merges it into a single table. To keep devices separate, group by `site` and `device` or preserve the appropriate group key.

### Exercise 9 — Pivoting Temperature and Humidity

Should `temp_c` and `humidity_pct` be pivoted into the same table?

**Answer:** You can pivot to have two columns sharing timestamps, but the two fields have different units. The dashboard needs separate Units/Axes or separate panels; `pivot` does not convert units.

### Exercise 10 — One Panel with Hundreds of Devices

Too many lines make the legend unreadable. How should this be resolved?

**Answer:** Add filters/variables by site or device, show a key subset by default, and use summary panels with drill-down. Do not create a random tag just to rename lines.

### Self-Check Questions

1. **In which timezone does InfluxDB store timestamps?** UTC.
2. **Does changing the dashboard timezone modify stored timestamps?** No, it only changes display formatting.
3. **What does Grafana's Unit setting do?** Formats displayed values and units.
4. **How do you convert °C to °F?** Perform the numeric conversion in the query/processing layer.
5. **How does null differ from zero?** Null indicates absence of a value; zero is the numeric value 0.
6. **Is no row always equivalent to null?** No; a query may produce no row at all for that interval.
7. **What is LOCF?** Last observation carried forward, holding the last non-null value.
8. **What can LOCF conceal?** Stale data or a device that stopped sending.
9. **Does Flux `fill()` generate empty windows?** No; it replaces nulls in existing rows.
10. **What does `aggregateWindow(createEmpty: true)` do?** Requests empty tables for windows without data; aggregates and selectors have different semantics.
11. **Which SQL 3 function generates rows for missing buckets?** `date_bin_gapfill()`.
12. **How does `interpolate()` differ from `locf()`?** Interpolates between values versus holding the last observed value.
13. **Does Grafana Connect null values write data into InfluxDB?** No; it only controls line drawing.
14. **Can InfluxQL `GROUP BY` group by fields?** No, only by tags and time intervals.
15. **What does a Flux group key determine?** How rows are partitioned into output tables.
16. **What does `pivot()` do?** Rotates column values horizontally into columns based on row/column keys.
17. **What labels should a series have?** Stable, meaningful dimensions such as `site`/`device`/`host`.
18. **Why avoid displaying every series at once?** Too many lines and legends impair readability/investigation.
19. **When is `date_bin_wallclock()` used?** When grouping by local calendar clock boundaries of a timezone, especially around DST.
20. **When should UTC be used on dashboards?** When correlating distributed systems or events across multiple timezones.

## 12. Official References

- [InfluxDB 2.x — Control an InfluxDB dashboard](https://docs.influxdata.com/influxdb/v2/visualize-data/dashboards/control-dashboard/).
- [InfluxDB 3 Core — Time and time zones](https://docs.influxdata.com/influxdb3/core/reference/influxql/time-and-timezone/).
- [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/).
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
- [InfluxDB 3 Core — Fill gaps in data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/).
- [InfluxDB 3 Core — GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/).
- [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/).
- [Flux — fill()](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/).
- [InfluxDB 2.x — Fill null values in data](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/).
- [Flux — group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/).
- [Flux — pivot()](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/).
- [Flux — Options and location](https://docs.influxdata.com/flux/v0/spec/options/).
- [Grafana — Configure standard options](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-standard-options/).
- [Grafana — Configure field overrides](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-overrides/).
- [Grafana — Modify dashboard settings and timezone](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/modify-dashboard-settings/).
- [Grafana — Time series visualization and connect null values](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).

**Key Takeaway:** Units must match actual values, timestamps should remain in UTC, and dashboards select display timezones based on viewers or operational schedules. Never equate no row, null, and zero; filling, gap-filling, and connecting nulls on a chart are separate operations. To keep multiple series readable, preserve necessary identifying tags in results, set clear legend names, bound series counts, and format fields with different units individually.