# Converting Flux to SQL or InfluxQL by Computation Semantics

> **Chapter:** Version Migration  
> **Scope:** Converting Flux queries currently used with InfluxDB 1.8+/2.x to SQL or InfluxQL when changing platforms, upgrading, or standardizing querying. This lesson focuses on preserving the exact semantics of time-series computations: input datasets, groups, time windows, selectors, pivots, cross-sample calculations, and missing-data handling.
>
> **Expected outcomes:** Decompose a Flux pipeline into processing steps; choose SQL or InfluxQL according to the target version; convert filtering, `aggregateWindow`, `group`, `pivot`, `first`/`last`, `difference`, `derivative`, and `fill`; identify cases without a one-to-one equivalent; and verify results against a standard dataset before switching production queries.

## 1. Determining the Language by Version Before Converting Queries

You cannot choose SQL or InfluxQL solely based on the fact that the legacy query was written in Flux. First determine the version, edition, and API that the application will call.

| Product | Flux | InfluxQL | SQL |
| --- | --- | --- | --- |
| InfluxDB OSS/Enterprise 1.x | From v1.8; Flux endpoint must be enabled. Flux in v1.8 is read-only | Primary query language of v1 | Not a native query engine |
| InfluxDB OSS 2.x | Supported; Flux is the primary query language of this generation | Has InfluxQL compatibility path for legacy workloads | Not a native query engine |
| InfluxDB 3 Core | Not officially supported | Available, though some features are being re-implemented | Primary query language |
| InfluxDB 3 Enterprise and InfluxDB 3 products | Not officially supported | Available, though feature support must be checked per product/version | Primary query language |

Flux is maintained by InfluxData in maintenance mode: continued support for InfluxDB 1.x and 2.x, without new feature development as before. Flux is not officially supported on InfluxDB 3 products. When moving to v3, Flux queries and Flux tasks must be rewritten using SQL, InfluxQL, or an appropriate processing tool.

### 1.1. When to Choose SQL?

Prefer SQL when the target is InfluxDB 3 and the computation requires:
- Combining data from multiple tables with JOIN.
- Comparing rows ordered by time using LAG/LEAD.
- Using window functions, PARTITION BY, and frames.
- Computing with familiar SQL expressions, CASE, CAST, or subqueries.
- Using DATE_BIN, DATE_BIN_GAPFILL, INTERPOLATE, or LOCF for time series.
- Combining time-series queries with relational analytics.

SQL is the default option to evaluate first when authoring new queries on InfluxDB 3. However, you must still verify functions and limitations of the SQL engine in the target version.

### 1.2. When to Choose InfluxQL?

InfluxQL is suitable when:
- Legacy queries already use SELECT/FROM/WHERE/GROUP BY time.
- Computations mainly consist of time/tag filtering, aggregates, or selectors.
- You want to retain familiar syntax when migrating InfluxDB v1 workloads.
- Complex relational joins or advanced window analytics are not needed.

InfluxQL on InfluxDB 3 is being re-architected to run on the new storage engine. Do not assume every metaquery, function, or clause from InfluxDB 1.x is present in v3. Check the feature-support documentation of the exact product before finalizing.

### 1.3. When to Keep Flux?

If you remain on InfluxDB 1.8 or 2.x and have no plans to move to v3, you can continue running existing Flux during the transition period. There is no need to rewrite solely because Flux is in maintenance mode.

Even so, you should:
- Inventory queries and tasks currently using Flux.
- Measure dependency on custom functions/packages.
- Separate business logic from pipeline chains where possible.
- Prefer SQL/InfluxQL for new queries if InfluxDB 3 is on the roadmap.
- Do not treat the fact that Flux still executes in a Cloud Serverless environment as proof that it is officially supported on InfluxDB 3.

---

## 2. Translate Semantics, Do Not Just Rename Functions

A Flux query is a pipeline processing a stream of tables. SQL primarily expresses projection, filtering, grouping, aggregation, and analytics over row sets. InfluxQL expresses time-series queries by measurement, tag, field, and time window.

Because the models differ, the same statement can produce different results unless you explicitly establish:
- Does one output row represent a point, a series, or a time bucket?
- Which tags form independent groups?
- Is the output timestamp the start or the end of the window?
- Are windows aligned by epoch, offset, or timezone?
- Does a bucket with no points return null, omit the row, or get interpolated?
- Are first/last chosen by time or by largest/smallest value?
- Is difference the delta from the previous sample or from the sample exactly one interval earlier?
- How are counter resets handled?
- Does output ordering need to be preserved?

### 2.1. Data Model Used in Examples

Suppose sensor data has measurement/table `sensors`, tags `site`, `sensor_id`, and fields `temperature`, `humidity`, `energy_total`.

Illustrative rows:

| time | site | sensor_id | temperature | humidity | energy_total |
| --- | --- | --- | ---: | ---: | ---: |
| 10:00:00Z | factory-a | s-01 | 25.0 | 60 | 1200 |
| 10:01:00Z | factory-a | s-01 | 25.5 | 61 | 1204 |
| 10:02:00Z | factory-a | s-01 | 26.0 | 60 | 1209 |
| 10:00:00Z | factory-a | s-02 | 24.0 | 58 | 800 |
| 10:01:00Z | factory-a | s-02 | 24.2 | 59 | 803 |

In InfluxDB 1.x/2.x, data is typically described via measurement, tag, and field. Flux reads data by bucket and represents each field as rows with `_measurement`, `_field`, `_value`, `_time` along with tag columns.

In InfluxDB 3, data is queried by database/table and columns. Measurements map to tables; tags and fields become typed columns. When migrating to v3, do not assume you must pivot data just because the old Flux query had `_field`.

### 2.2. Concept Mapping Table

| Flux | SQL on InfluxDB 3 | InfluxQL |
| --- | --- | --- |
| from(bucket: ...) | FROM table in selected database | FROM measurement |
| range(start:, stop:) | WHERE time >= ... AND time < ... | WHERE time >= ... AND time < ... |
| filter(fn:) | WHERE | WHERE |
| keep() / drop() | SELECT columns to keep or omit | Select fields/tags to return |
| group() | GROUP BY for aggregate; PARTITION BY for window; sometimes no operation needed | GROUP BY tag and/or time() |
| aggregateWindow() | DATE_BIN() + aggregate + GROUP BY | Aggregate + GROUP BY time() |
| mean(), sum(), min(), max() | AVG(), SUM(), MIN(), MAX() | MEAN(), SUM(), MIN(), MAX() |
| first(), last() | selector_first(), selector_last() | FIRST(), LAST() |
| pivot() | Select columns directly; or conditional aggregation/joins if data is in long form | Select multiple fields in measurement; no general equivalent pivot |
| difference() | value - LAG(value) OVER (...) | DIFFERENCE() |
| derivative() | Difference divided by elapsed time between rows | DERIVATIVE() |
| fill() | DATE_BIN_GAPFILL() combined with INTERPOLATE() or LOCF() | fill() inside GROUP BY time() |
| map() | SELECT expressions, CASE, CAST | Expressions/functions supported by InfluxQL |
| join package | SQL JOIN with explicit conditions | No equivalent general relational join |

This table is only a starting point. Always check groups, timestamps, nulls, and output data types.

---

## 3. Converting Data Source, Time Range, and Filters

This part can usually be translated fairly directly, provided time bounds and column names are preserved.

### 3.1. Flux: Fetching Temperature for One Sensor

~~~flux
from(bucket: "telemetry")
    |> range(
        start: 2026-12-07T10:00:00Z,
        stop: 2026-12-07T11:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r.site == "factory-a" and
        r.sensor_id == "s-01",
    )
    |> keep(columns: ["_time", "_value", "site", "sensor_id"])
    |> sort(columns: ["_time"])
~~~

### 3.2. SQL: Same Semantics on InfluxDB 3

~~~sql
SELECT
    time,
    temperature,
    site,
    sensor_id
FROM sensors
WHERE
    time >= TIMESTAMP '2026-12-07T10:00:00Z'
    AND time < TIMESTAMP '2026-12-07T11:00:00Z'
    AND site = 'factory-a'
    AND sensor_id = 's-01'
ORDER BY time;
~~~

### 3.3. InfluxQL: Same Semantics on InfluxDB 1.x/2.x or Supported v3

~~~sql
SELECT "temperature"
FROM "sensors"
WHERE
    time >= '2026-12-07T10:00:00Z'
    AND time < '2026-12-07T11:00:00Z'
    AND "site" = 'factory-a'
    AND "sensor_id" = 's-01'
ORDER BY time ASC;
~~~

Items to verify:
- Flux `range()` uses `start` and `stop`; the range is start-inclusive and stop-exclusive. Maintain that exact rule when writing SQL/InfluxQL.
- In v3 SQL, the database is selected at the connection/CLI/API level; `FROM sensors` specifies the table.
- InfluxQL specifies database and retention policy via context or qualified measurement.
- Flux `_value` represents the value of the filtered field; in v3 SQL the field is typically its own column such as `temperature`.
- `keep()` corresponds to choosing columns in `SELECT`. If keeping tag columns, include them in `SELECT`.
- Add `ORDER BY time` when output ordering is part of the requirement. Do not rely on physical data order.

### 3.4. Filtering by Value After Selecting a Field

Flux:

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r._value > 30.0,
    )
~~~

SQL:

~~~sql
SELECT time, site, sensor_id, temperature
FROM sensors
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature > 30.0;
~~~

InfluxQL:

~~~sql
SELECT "temperature"
FROM "sensors"
WHERE
    time >= now() - 1h
    AND "temperature" > 30.0;
~~~

Filtering on a tag vs. filtering on a field can yield different execution plans. When converting queries, preserve the business condition while checking the schema: a value that was a tag in the old system may be modeled as a column in v3.

---

## 4. Converting `aggregateWindow` and `GROUP BY time`

This is the easiest place to introduce silent discrepancies because all three languages may return the exact same average value while assigning different bucket timestamps.

### 4.1. Flux `aggregateWindow`

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r.site == "factory-a",
    )
    |> group(columns: ["sensor_id"])
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        timeSrc: "_start",
        createEmpty: false,
    )
~~~

`aggregateWindow()` requires `_start` and `_stop`, typically populated by `range()`. The default `timeSrc` is `_stop`; the example sets `_start` so the result timestamp represents the start of the bucket.

### 4.2. SQL `DATE_BIN`

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
    sensor_id,
    AVG(temperature) AS avg_temperature
FROM sensors
WHERE
    time >= now() - INTERVAL '1 hour'
    AND site = 'factory-a'
GROUP BY 1, sensor_id
ORDER BY window_start, sensor_id;
~~~

`DATE_BIN()` returns the start of the interval containing the timestamp. If you need to align buckets to a specific reference point, pass `origin_timestamp` rather than relying on the default Unix epoch.

### 4.3. InfluxQL `GROUP BY time()`

~~~sql
SELECT MEAN("temperature")
FROM "sensors"
WHERE
    time >= now() - 1h
    AND "site" = 'factory-a'
GROUP BY time(5m), "sensor_id" fill(null);
~~~

InfluxQL `GROUP BY time()` creates windows aligned to preset time boundaries; an offset can be passed to shift boundaries. The output timestamp is the bucket timestamp according to InfluxQL rules.

### 4.4. Differences That Must Be Preserved

| Aspect | Flux `aggregateWindow` | SQL `DATE_BIN` | InfluxQL `GROUP BY time` |
| --- | --- | --- | --- |
| Window | `every`, `period`, `offset` | `DATE_BIN(interval, time, origin)` | `time(interval, offset)` |
| Default timestamp | `_stop` via default `timeSrc` | Start of bucket | Bucket timestamp |
| Grouping by tag | Flux table group key | Include tags in SELECT/GROUP BY | Include tags in GROUP BY |
| Empty windows | `createEmpty` generates empty tables; aggregates and selectors behave differently | `DATE_BIN` does not generate empty rows automatically | `fill()` handles missing windows in time groups |
| Calendar month/year | Supports calendar durations and timezone locations | `DATE_BIN` supports several calendar units; check gapfill function separately | Check version duration limits |
| Offset | `offset` | `origin_timestamp` | `time()` offset |

If a legacy dashboard plotted values at window end while the new query returns window start timestamps, charts can shift by 5 minutes even though averages are identical. Explicitly choose `timeSrc` in Flux or alias `window_start` in SQL; do not compare solely on field values.

Flux also allows `period` to differ from `every` to produce overlapping windows or windows whose length differs from step frequency. InfluxQL `GROUP BY time()` expresses fixed windows per interval; you cannot directly replace every `period`/`every` setup with a single `time()`. For overlapping cases, write SQL using appropriate expressions/window logic or compute in a separate processing layer and compare result sets.

Calendar boundaries must also be checked. Flux supports locations and calendar durations; weekly windows default to Unix epoch (Thursday) and can be shifted to Monday with `offset: -3d`. `DATE_BIN` uses `origin` to align fixed buckets; `DATE_BIN_GAPFILL` supports a narrower set of intervals. InfluxQL `time()` uses aligned interval/offset. If reports require days/months in local timezones, DST, or Monday-start weeks, explicitly pin timezone and origin, then compare output timestamps across DST transition dates.

### 4.5. Concrete Example Comparison

Suppose a 5-minute bucket from 10:00:00Z to 10:04:59.999Z has a mean of 25.4°C:
- Default Flux may attach the result at `_stop`, i.e., the end of the window per range metadata.
- Flux with `timeSrc: "_start"` attaches the result at the start of the window.
- SQL `DATE_BIN(INTERVAL '5 minutes', time)` returns the bucket start, e.g., 10:00:00Z.
- InfluxQL `GROUP BY time(5m)` uses bucket boundaries aligned by epoch/offset.

Cross-check actual timestamps rather than assuming all languages label buckets identically.

---

## 5. Distinguishing Group Key, `GROUP BY`, and `PARTITION BY`

Flux `group()` changes the group key and how the stream is split into tables. `group()` itself does not compute aggregations.

SQL `GROUP BY` collapses rows to aggregate and usually reduces row count. SQL `PARTITION BY` in window functions divides rows into independent partitions while preserving every row.

InfluxQL `GROUP BY` groups by tags and/or time intervals to compute aggregates/selectors.

Flux example:

~~~flux
data
    |> group(columns: ["site", "sensor_id"])
    |> sort(columns: ["_time"])
    |> difference()
~~~

Meaning: partition the stream per sensor, sort by time, then take the difference between consecutive samples within each sensor.

SQL:

~~~sql
SELECT
    time,
    site,
    sensor_id,
    temperature,
    temperature - LAG(temperature) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS temperature_change
FROM sensors
ORDER BY site, sensor_id, time;
~~~

Here `PARTITION BY` is what corresponds to the group key enabling calculations against the previous row. Using `GROUP BY site, sensor_id` instead would collapse multiple samples into a single summary row and lose the observation series.

InfluxQL can compute `DIFFERENCE()` within each tag group:

~~~sql
SELECT DIFFERENCE("temperature")
FROM "sensors"
WHERE time >= now() - 1h
GROUP BY "site", "sensor_id";
~~~

There is no general InfluxQL operation to replace arbitrary multi-stage stream regrouping in Flux. When a pipeline changes group keys repeatedly before and after transformations, SQL usually expresses this more clearly with subqueries and window functions.

---

## 6. Converting `first`, `last`, `min`, and `max` Accurately

Distinguish clearly:
- `last()` or `LAST()` returns the value from the sample with the latest timestamp in the group.
- `max()` or `MAX()` returns the numerically largest value; its timestamp may belong to an earlier sample.
- `selector_max()` in v3 SQL returns both the timestamp and value of the sample with the maximum value.

### 6.1. Flux `last`

~~~flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature",
    )
    |> group(columns: ["site", "sensor_id"])
    |> last()
~~~

### 6.2. SQL `selector_last`

~~~sql
SELECT
    site,
    sensor_id,
    selector_last(temperature, time)['time'] AS last_time,
    selector_last(temperature, time)['value'] AS last_temperature
FROM sensors
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, sensor_id
ORDER BY site, sensor_id;
~~~

Selectors return a struct containing `time` and `value`; extract the specific property you want to display.

### 6.3. InfluxQL `LAST`

~~~sql
SELECT LAST("temperature")
FROM "sensors"
WHERE time >= now() - 24h
GROUP BY "site", "sensor_id";
~~~

### 6.4. `max` Is Not `last`

Flux:

~~~flux
data |> max()
~~~

SQL:

~~~sql
SELECT MAX(temperature)
FROM sensors
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, sensor_id;
~~~

If you need the timestamp of the maximum sample, use `selector_max(temperature, time)['time']` and `['value']`, not standalone `MAX()`.

InfluxQL:

~~~sql
SELECT MAX("temperature")
FROM "sensors"
WHERE time >= now() - 24h
GROUP BY "site", "sensor_id";
~~~

When verifying results, choose a group where values rise and then fall to confirm `last` and `max` are not confused.

---

## 7. Converting `pivot`: Determine Whether Data Is Long or Wide

Flux normally reads each field into a separate row:
- `_time`
- `_measurement`
- `_field`
- `_value`
- Tag columns

`pivot()` turns `_field` values into columns such as `temperature`, `humidity`, `energy_total`. In InfluxDB 3, fields are already queried as table columns; many queries no longer require pivoting.

### 7.1. Flux `pivot`

~~~flux
from(bucket: "telemetry")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        (r._field == "temperature" or r._field == "humidity"),
    )
    |> pivot(
        rowKey: ["_time", "site", "sensor_id"],
        columnKey: ["_field"],
        valueColumn: "_value",
    )
~~~

Expected result: each sensor and timestamp has one row with two columns `temperature` and `humidity`.

### 7.2. SQL on InfluxDB 3's Wide Schema

~~~sql
SELECT
    time,
    site,
    sensor_id,
    temperature,
    humidity
FROM sensors
WHERE time >= now() - INTERVAL '15 minutes'
ORDER BY site, sensor_id, time;
~~~

There is no need to reconstruct a pivot operation when both fields are already separate columns in the `sensors` table.

### 7.3. SQL When Source Data Is Truly Long-Form

If data was loaded into a long-form table with columns `field_name` and `field_value`, you can use conditional aggregation:

~~~sql
SELECT
    time,
    site,
    sensor_id,
    MAX(CASE WHEN field_name = 'temperature' THEN field_value END) AS temperature,
    MAX(CASE WHEN field_name = 'humidity' THEN field_value END) AS humidity
FROM sensor_fields_long
WHERE time >= now() - INTERVAL '15 minutes'
GROUP BY time, site, sensor_id
ORDER BY site, sensor_id, time;
~~~

This example only applies when the target schema actually has `field_name` and `field_value` columns. Do not copy it verbatim onto a v3 table that already has dedicated field columns.

### 7.4. InfluxQL

For measurements containing multiple fields, InfluxQL can select multiple fields in the same `SELECT`:

~~~sql
SELECT "temperature", "humidity"
FROM "sensors"
WHERE time >= now() - 15m
ORDER BY time ASC;
~~~

This queries multiple fields at the same timestamp/series. It is not a general pivot for joining disparate measurements or schemas.

### 7.5. Checking Row/Column Collisions

Flux `pivot` requires each `rowKey`/`columnKey` pair to map to one value. If duplicate rows exist for the same pair, the last value encountered in the input is used. When converting to SQL conditional aggregation, `MAX()` may pick the numerically largest value rather than the chronologically latest value.

Before converting, determine:
- Are there duplicate rows for the same sensor/time/field?
- Should the latest row by timestamp or sequence be selected?
- Must tags remain in the group key?
- Can missing fields produce null results?

If the latest row must be chosen, use `ROW_NUMBER()` or an appropriate timestamped selector instead of defaulting to `MAX` for pivoting.

---

## 8. Converting `difference` and `derivative`

These two computations are commonly used for counters, cumulative energy, request counts, and throughput.

- **Difference:** delta between the current value and the previous value.
- **Derivative:** rate of change over time; difference normalized by elapsed time and unit.

### 8.1. Flux `difference`

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "energy_total",
    )
    |> group(columns: ["site", "sensor_id"])
    |> sort(columns: ["_time"])
    |> difference(nonNegative: true, initialZero: true)
~~~

`difference()` operates on consecutive rows within each table. By default, the first row has no previous row so it produces no difference. `nonNegative` and `initialZero` control how drops below the previous value are handled.

### 8.2. SQL with `LAG`

~~~sql
WITH ordered AS (
    SELECT
        time,
        site,
        sensor_id,
        energy_total,
        LAG(energy_total) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_energy
    FROM sensors
    WHERE time >= now() - INTERVAL '1 hour'
)
SELECT
    time,
    site,
    sensor_id,
    energy_total,
    previous_energy,
    energy_total - previous_energy AS energy_delta
FROM ordered
ORDER BY site, sensor_id, time;
~~~

The first row of each partition has `previous_energy = NULL`; subtraction also returns `NULL`. If business logic expects the first row to be `0`, apply `COALESCE` intentionally rather than replacing `NULL` blindly everywhere.

### 8.3. Handling Counter Resets

For cumulative counters that can reset to 0:
- If `current >= previous`, `delta = current - previous`.
- If `current < previous`, it may indicate a reset, a rollover, or out-of-order data.
- Do not assume every decrease is a valid reset.

SQL pattern when business rules confirm resets go to 0 and counting restarts from there:

~~~sql
CASE
    WHEN previous_energy IS NULL THEN NULL
    WHEN energy_total >= previous_energy
        THEN energy_total - previous_energy
    ELSE energy_total
END AS energy_delta_after_reset
~~~

This pattern does not handle counter rollover with a specific maximum. If a 32-bit counter wraps around, you need its modulus and a dedicated rollover formula.

InfluxQL has `DIFFERENCE()` and `NON_NEGATIVE_DIFFERENCE()`; check behavior on your target version and test with reset data. On InfluxDB 3, function support may differ from InfluxDB 1.x.

### 8.4. Derivative Requires Actual Elapsed Time Between Samples

If sensors report irregularly, dividing difference by a fixed 60 seconds can be wrong. Flux `derivative(unit: ...)` normalizes by elapsed time between consecutive points.

SQL can use `LAG()` to fetch both the previous value and previous timestamp, then compute:

~~~text
rate_per_second =
  (current_value - previous_value)
  / elapsed_seconds
~~~

When implementing in SQL, use the timestamp/interval arithmetic supported by the target version's SQL dialect. With irregular data, `elapsed_seconds` must come from actual timestamp deltas, not an assumed sampling interval.

InfluxQL has `DERIVATIVE()` and `NON_NEGATIVE_DERIVATIVE()`. If unit normalization is needed, verify units and timestamp behavior on the target version.

### 8.5. Do Not Confuse Previous Row with Previous Time Bucket

`LAG(value, 1)` returns the previous row in the partition, not necessarily the timestamp exactly one minute earlier. If data is irregular and the requirement is to compare exactly against `time - 1 minute`, self-join by timestamp or bin into time buckets before applying `LAG`.

This is a critical distinction among:
- Difference from the previous observation.
- Difference between two consecutive buckets.
- Difference from a fixed time offset.

These three requirements can produce different answers.

---

## 9. Converting `fill` and Gap Filling

Time-series data often has gaps from offline devices, network interruptions, or irregular sampling. You must decide whether to leave gaps, fill a constant value, carry forward the previous value, or interpolate.

### 9.1. Flux `createEmpty` and `fill`

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "temperature" and
        r.sensor_id == "s-01",
    )
    |> aggregateWindow(
        every: 5m,
        fn: mean,
        createEmpty: true,
        timeSrc: "_start",
    )
    |> fill(column: "_value", value: 0.0)
~~~

`createEmpty` instructs `aggregateWindow` to generate empty tables for empty windows. Aggregate functions and selector functions do not handle empty tables identically: selectors may drop empty tables. `fill()` replaces null values inside tables; it does not always synthesize every missing timestamp if upstream has not produced the corresponding window.

### 9.2. SQL `DATE_BIN_GAPFILL`

v3 SQL uses `DATE_BIN_GAPFILL()` to generate rows for windows without data, followed by `INTERPOLATE()` or `LOCF()` on the aggregate.

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '5 minutes', time) AS window_start,
    sensor_id,
    INTERPOLATE(AVG(temperature)) AS avg_temperature
FROM sensors
WHERE
    time >= TIMESTAMP '2026-12-07T10:00:00Z'
    AND time <= TIMESTAMP '2026-12-07T11:00:00Z'
    AND site = 'factory-a'
GROUP BY 1, sensor_id
ORDER BY window_start, sensor_id;
~~~

Use `LOCF(AVG(temperature))` if business rules call for carrying forward the last observed value until a new sample arrives. The two carry different meanings:
- `INTERPOLATE` synthesizes values between observed points.
- `LOCF` holds the most recently observed value.

`DATE_BIN_GAPFILL()` requires time bounds in `WHERE`. Current InfluxDB 3 Core documentation states gapfill supports intervals up to weeks; do not assume month/year support like `DATE_BIN()`.

### 9.3. InfluxQL `fill`

~~~sql
SELECT MEAN("temperature")
FROM "sensors"
WHERE
    time >= '2026-12-07T10:00:00Z'
    AND time < '2026-12-07T11:00:00Z'
    AND "site" = 'factory-a'
GROUP BY time(5m), "sensor_id" fill(previous);
~~~

Common options:
- `fill(null)`: keep timestamp with null value.
- `fill(none)`: omit rows with null fields.
- `fill(0)`: replace with a constant value.
- `fill(previous)`: use previous value.
- `fill(linear)`: linear interpolation.

Verify function/option support on the exact InfluxDB 3 version if using InfluxQL on v3.

### 9.4. Choosing a Fill Policy by Data Type

| Data | Generally sensible handling | Risk if chosen incorrectly |
| --- | --- | --- |
| Temperature/humidity | Keep null or bounded interpolation | Long LOCF masks offline sensors |
| Device state | LOCF within a short TTL | Stale state mistaken for live state |
| Energy counters | Do not interpolate arbitrarily; handle resets/missing samples separately | Fabricates phantom generation/consumption |
| Request count per minute | Can fill 0 if telemetry guarantees no events means 0 | 0 can be mistaken for a broken telemetry pipeline |
| CPU utilization | Controlled interpolation for visualization; keep null in alert logic | Smooths out spikes or hides gaps |

Always distinguish "no data" from "measured value is 0". This is a business decision, not just query syntax.

---

## 10. Converting Moving Average, Cumulative Sum, and Window Analytics

### 10.1. Moving Average

Flux:

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensors" and r._field == "temperature")
    |> group(columns: ["sensor_id"])
    |> movingAverage(n: 3)
~~~

SQL window function:

~~~sql
SELECT
    time,
    sensor_id,
    temperature,
    AVG(temperature) OVER (
        PARTITION BY sensor_id
        ORDER BY time
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS moving_avg_3
FROM sensors
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY sensor_id, time;
~~~

`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` means three rows, not necessarily three minutes. If sampling is irregular, use an appropriate `RANGE`/time-based frame or resample first.

InfluxQL has `MOVING_AVERAGE(field, n)` in supported versions. Check function support if targeting InfluxDB 3.

### 10.2. Cumulative Sum

Flux:

~~~flux
from(bucket: "telemetry")
    |> range(start: -1h)
    |> filter(fn: (r) => r._measurement == "sensors" and r._field == "energy_delta")
    |> group(columns: ["sensor_id"])
    |> cumulativeSum()
~~~

SQL:

~~~sql
SELECT
    time,
    sensor_id,
    energy_delta,
    SUM(energy_delta) OVER (
        PARTITION BY sensor_id
        ORDER BY time
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_energy
FROM sensor_energy
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY sensor_id, time;
~~~

InfluxQL has `CUMULATIVE_SUM()` in supported versions. Verify series grouping and time ordering; do not compare cumulative sums across differently grouped series.

### 10.3. Window Functions Are Not Aggregate Windows

Aggregate windows collapse many rows into one row per group/bucket. Analytic windows keep every row and append a computed value.

For example:
- `DATE_BIN() + AVG() + GROUP BY`: one average per 5 minutes.
- `AVG() OVER (PARTITION BY ... ORDER BY ... ROWS ...)`: every point remains, accompanied by a rolling average.

Choosing the wrong window kind can drop detailed rows or produce a completely different row count from the legacy Flux query.

---

## 11. Converting `map` and Computed Expressions

Flux `map()` transforms records row by row. SQL typically uses expressions in `SELECT`, `CASE`, arithmetic operators, and `CAST`.

Flux:

~~~flux
data
    |> map(fn: (r) => ({
        r with
        temperature_f: r.temperature * 9.0 / 5.0 + 32.0,
        high_temperature: r.temperature >= 30.0,
    }))
~~~

SQL:

~~~sql
SELECT
    time,
    sensor_id,
    temperature,
    temperature * 9.0 / 5.0 + 32.0 AS temperature_f,
    CASE
        WHEN temperature >= 30.0 THEN TRUE
        ELSE FALSE
    END AS high_temperature
FROM sensors
WHERE time >= now() - INTERVAL '1 hour';
~~~

InfluxQL supports many arithmetic operations and transformation functions, though it cannot express every Flux record transformation. If a computation requires multi-branch logic, complex string manipulation, or multiple external data sources, consider:
- Moving to SQL if the query engine provides the needed functions.
- Computing in the application/service layer.
- Using an external processing pipeline.
- Creating normalized columns during ingestion if appropriate for the schema.

Do not cram complex business logic into queries merely to preserve the shape of a Flux pipeline.

---

## 12. Converting Joins and Multi-Source Calculations

Flux supports joining streams across buckets, measurements, and even external sources outside InfluxDB. Join functions require specifying join keys and compatible group keys.

SQL is a better fit when an InfluxDB 3 target needs a `JOIN` on sensor, site, timestamp, or business keys.

Example SQL joining two tables in the same database:

~~~sql
SELECT
    s.time,
    s.sensor_id,
    s.temperature,
    d.target_temperature,
    s.temperature - d.target_temperature AS deviation
FROM sensor_readings AS s
JOIN sensor_desired_state AS d
    ON s.sensor_id = d.sensor_id
    AND s.time = d.time
WHERE s.time >= now() - INTERVAL '1 hour'
ORDER BY s.sensor_id, s.time;
~~~

If the two data sources do not share exact timestamps, you must define the join rule:
- Exact timestamp.
- Nearest prior sample.
- Join by time bucket.
- Join within a tolerance window.
- Join by business key and validity interval.

Do not replace Flux `join.time()` with `SQL JOIN ... ON left.time = right.time` if the legacy Flux actually joined using different time logic or tolerance.

InfluxQL is not a general relational join language. If a Flux query relies on multi-source joins, SQL or an external ETL step is generally more suitable.

---

## 13. Choosing Between SQL and InfluxQL for Common Computations

| Requirement | v3 SQL | InfluxQL | Recommendation |
| --- | --- | --- | --- |
| Filtering time/tag/field | `WHERE` | `WHERE` | Both |
| Mean per tag | `AVG + GROUP BY` | `MEAN + GROUP BY tag` | Both |
| Mean per time bucket | `DATE_BIN + AVG` | `MEAN + GROUP BY time()` | Both; verify boundaries |
| Fetching latest sample | `selector_last` | `LAST` | Both |
| Difference from previous sample | `LAG + arithmetic` | `DIFFERENCE` | SQL is more flexible |
| Rate of change | `LAG + elapsed time` | `DERIVATIVE` | Verify units and resets |
| Gap filling | `DATE_BIN_GAPFILL + INTERPOLATE/LOCF` | `fill()` | Different row-generation semantics |
| Moving average | Window frame | `MOVING_AVERAGE` | SQL is more flexible on frames |
| Joining two tables | `JOIN` | No general join | SQL |
| Pivoting multiple fields | Wide schema or conditional aggregation | Select multiple fields, limited reshaping | SQL is more flexible |
| Window analytics | `LAG/LEAD/AVG OVER` | More limited | SQL |
| Metadata/cardinality queries | SQL catalog/schema queries | InfluxQL metaqueries, though v3 may lack some | Verify v3 feature support |

### 13.1. InfluxQL Limitations on InfluxDB 3

InfluxQL in v3 is being re-architected. Feature-support docs note several examples:
- `SLIMIT` and `SOFFSET` are not yet supported in InfluxDB 3 Core.
- Many metaqueries like `SHOW SERIES`, `SHOW TAG VALUES`, or cardinality metaqueries do not have the same support level as v1.
- Several functions are still being implemented or re-verified.

Therefore, a query running on InfluxDB 1.x is not guaranteed to run on v3 simply because both use InfluxQL. Before migration, check each clause/function against the feature-support page of the exact Core/Enterprise/Cloud product.

### 13.2. Query Time Range Limit on InfluxDB 3 Core

InfluxDB 3 Core has a documented default query time range limit of roughly 72 hours. This limit relates to the number of Parquet files a query can access; raising the limit can increase memory, object-store requests, and degrade performance.

If legacy Flux scans weeks or months:
- Split queries into appropriate time ranges.
- Use rollup/summary data if workloads must read long history.
- Evaluate Core configuration settings and trade-offs.
- Evaluate Enterprise if workloads require long-range queries and compaction-optimized file layouts.

Do not assume switching to SQL automatically eliminates resource limits of the storage/query engine.

---

## 14. Flux Tasks, Scheduled Queries, and Continuous Queries

Translating query expressions is not enough if Flux was invoked by a scheduled task.

A Flux task typically consists of:
- Schedule or interval.
- Query logic.
- Destination bucket/measurement.
- Retries, notifications, or downstream actions.

InfluxDB 3 does not natively support Flux tasks. When migrating systems:
1. Separate query logic from scheduling.
2. Convert computation to SQL/InfluxQL or application logic.
3. Choose an appropriate scheduler: cron, orchestrator, job service, or mechanism supported by the target product.
4. Write results to the target table/bucket via the appropriate write API.
5. Design idempotency so re-runs do not corrupt data.
6. Monitor job duration, failures, and late data.

InfluxQL Continuous Queries are a feature of InfluxDB 1.x/Enterprise 1.x. Do not assume v1 Continuous Queries automatically convert into SQL tasks or Flux tasks on v3.

If a task only downsamples data, re-evaluate whether it is still needed. InfluxDB 3 has a different storage/query architecture; some workloads that previously needed tasks to cut query cost may no longer need the same implementation. Measure query latency and storage cost before retiring legacy pipelines.

---

## 15. A Safe Migration Workflow

### Step 1 — Inventory

List:
- Flux queries in applications.
- Dashboard panels.
- Alert queries.
- Flux tasks.
- Queries invoked via API/CLI.
- Imported functions/packages.
- Queries with joins, pivots, custom maps, or calendar windows.

Record owners, execution frequency, time ranges, criticality, and SLAs.

### Step 2 — Document Output Contracts

For each query, record:
- Row count and row grain.
- Columns and data types.
- Group keys/tag dimensions.
- Time range and timezone.
- Bucket timestamp label.
- Null/gap handling.
- Units and rounding rules.
- Selector semantics.
- Counter reset behavior.
- Row ordering if clients depend on it.

### Step 3 — Choose the Language

- Choose SQL for relational calculations, joins, and window analytics.
- Choose InfluxQL for simple time-series queries compatible with legacy syntax where target features are verified.
- Keep Flux only when staying on a supported version without migrating to v3.
- Extract functions without equivalents into separate processing steps rather than fabricating misleading translations.

### Step 4 — Convert by Computation Group

Convert in order:
1. Source/range/filter.
2. Projection/keep/drop.
3. Grouping and aggregation.
4. Selectors.
5. Windows/time buckets.
6. Pivots/joins.
7. Difference/derivative/moving average.
8. Fill/gapfill.
9. Scheduled tasks and write-backs.

Start with queries that depend least on specialized functions to verify APIs and schemas first.

### Step 5 — Compare Against the Same Data

Use a standard dataset containing:
- Multiple tag values.
- Multiple fields.
- Rows with duplicate timestamps if schema permits.
- Intervals with no data.
- Counter resets.
- Irregular sampling.
- Negative, zero, and null values.
- Samples falling directly on time bucket boundaries.

Run the legacy Flux query and the new query over the same time range, timezone, and data snapshot.

### Step 6 — Check Discrepancies

| Check | Acceptance criterion |
| --- | --- |
| Row count | Equal, or discrepancy explained |
| Group count | Every tag group matches |
| Timestamp | Matches boundary, timezone, and start/stop convention |
| Numeric result | Within defined tolerance |
| Null/gap | Same policy or approved change |
| Selector | Right row/time; do not confuse `max` with `last` |
| Counter | Resets/rollovers handled properly |
| Ordering | Client receives deterministic ordering if needed |
| Latency | Meets SLA under production concurrency |
| API/auth | Correct endpoint, token scope, and response format |

Do not compare only a few output values. Use a golden dataset and test edge cases.

### Step 7 — Canary and Rollback

- Run new queries in parallel in staging.
- Canary a group of dashboards/clients.
- Monitor latency, error rate, memory, and row counts.
- Cut over traffic incrementally by group.
- Retain legacy queries and endpoint configs for rollback during the validation window.
- Delete old Flux tasks/queries only after new jobs and written outputs are verified.

---

## 16. Hands-On Exercise: Converting a Per-Sensor Energy Query

Suppose the legacy Flux query:
- Reads the `telemetry` bucket.
- Filters measurement `sensors`, field `energy_total`.
- Selects only `factory-a`.
- Groups per sensor.
- Computes non-negative difference between consecutive samples.
- Aggregates consumption into 5-minute windows.

### 16.1. Flux

~~~flux
from(bucket: "telemetry")
    |> range(start: 2026-12-07T10:00:00Z, stop: 2026-12-07T11:00:00Z)
    |> filter(fn: (r) =>
        r._measurement == "sensors" and
        r._field == "energy_total" and
        r.site == "factory-a",
    )
    |> group(columns: ["sensor_id"])
    |> sort(columns: ["_time"])
    |> difference(nonNegative: true)
    |> aggregateWindow(
        every: 5m,
        fn: sum,
        timeSrc: "_start",
        createEmpty: false,
    )
~~~

### 16.2. SQL Pattern

~~~sql
WITH ordered AS (
    SELECT
        time,
        site,
        sensor_id,
        energy_total,
        LAG(energy_total) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_energy
    FROM sensors
    WHERE
        time >= TIMESTAMP '2026-12-07T10:00:00Z'
        AND time < TIMESTAMP '2026-12-07T11:00:00Z'
        AND site = 'factory-a'
),
deltas AS (
    SELECT
        time,
        site,
        sensor_id,
        CASE
            WHEN previous_energy IS NULL THEN NULL
            WHEN energy_total >= previous_energy
                THEN energy_total - previous_energy
            ELSE NULL
        END AS energy_delta
    FROM ordered
)
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
    sensor_id,
    SUM(energy_delta) AS energy_used
FROM deltas
WHERE energy_delta IS NOT NULL
GROUP BY 1, sensor_id
ORDER BY window_start, sensor_id;
~~~

This SQL example expresses the policy of dropping the first sample and dropping counter resets/decreases. If legacy Flux used `nonNegative: true` with a different reset behavior, adjust the `CASE` expression to match accurately; do not assume `NULL` is an automatic equivalent.

In particular, Flux `difference(nonNegative: true)` may omit or differently handle decreasing rows depending on `initialZero` and the Flux version. The SQL `CASE` above keeps the row with a `NULL` delta. If consumers distinguish dropped rows from rows with `NULL`, check row counts and filter or keep rows according to the output contract.

### 16.3. InfluxQL Alternative

~~~sql
SELECT SUM("energy_delta")
FROM (
    SELECT NON_NEGATIVE_DIFFERENCE("energy_total") AS "energy_delta"
    FROM "sensors"
    WHERE
        time >= '2026-12-07T10:00:00Z'
        AND time < '2026-12-07T11:00:00Z'
        AND "site" = 'factory-a'
    GROUP BY "sensor_id"
)
GROUP BY time(5m), "sensor_id";
~~~

This is a pattern to evaluate on InfluxDB 1.x/2.x. For InfluxDB 3, check subquery, function, and `GROUP BY` support on your exact edition/version before using it. If v3 InfluxQL lacks a needed clause, convert the computation to SQL rather than forcing the query.

### 16.4. Verification

- Pick a sensor with a steadily increasing counter.
- Pick a sensor with a counter reset.
- Pick a sensor with missing samples between intervals.
- Compare per-sample deltas.
- Compare 5-minute bucket sums.
- Verify bucket start timestamps.
- Verify empty buckets.
- Confirm energy units and rounding rules.
- Re-run queries with a different time range to detect hard-coded boundaries.

---

## 17. Pre-Conversion Checklist: Flux to SQL/InfluxQL

### Version and Support

- [ ] Identified exact InfluxDB version and edition.
- [ ] Confirmed Flux endpoint is still supported on source.
- [ ] v3 target does not depend on Flux.
- [ ] Checked SQL/InfluxQL feature support on target.
- [ ] Verified API/CLI endpoints and authentication.

### Data Semantics

- [ ] Defined row grain and group keys.
- [ ] Time range start/stop preserves exact semantics.
- [ ] Bucket boundaries and output timestamps verified.
- [ ] Timezones and calendar windows verified.
- [ ] Selectors not replaced by semantically incorrect aggregates.
- [ ] Difference/derivative preserve resets and elapsed time.
- [ ] Pivot does not alter duplicate row selection.
- [ ] Fill/gapfill does not turn missing data into invalid business zeros.
- [ ] Data types, nulls, and units preserved accurately.

### Performance and Operations

- [ ] New queries benchmarked on real data volume.
- [ ] Measured p95/p99 latency and concurrency.
- [ ] Queries include appropriate time predicates.
- [ ] Scheduled tasks have replacement schedulers.
- [ ] Output write-backs are idempotent.
- [ ] Dashboards/alerts verified.
- [ ] Canary and rollback plans in place.
- [ ] Legacy queries removed only after new results are accepted.

**Key takeaway:** Flux describes stream/table transformations; SQL describes operations over rows, groups, and windows; InfluxQL provides familiar time-series syntax with `GROUP BY time()`, selectors, and transformations. Translate according to the computation's meaning—especially group keys, bucket timestamps, selectors, counter resets, and missing data. On InfluxDB 3, prefer SQL for new queries, use InfluxQL when target features satisfy needs, and do not rely on Flux as an officially supported language.

## Official References

1. [The future of Flux](https://docs.influxdata.com/flux/v0/future-of-flux/) — maintenance mode, v1/v2 support scope, and no official support on InfluxDB 3.
2. [Which InfluxDB 3 should I use?](https://docs.influxdata.com/influxdb3/which-influxdb-3/) — query language support, product differences, and migration guidance.
3. [Enable Flux in InfluxDB OSS v1](https://docs.influxdata.com/influxdb/v1/flux/installation/) — Flux available from v1.8 and disabled by default.
4. [Query data with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/) — pipelines, filters, grouping, and table transformations.
5. [Flux aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) — `every`, `period`, `offset`, `timeSrc`, `timeDst`, and `createEmpty`.
6. [Flux pivot()](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/) — `rowKey`, `columnKey`, `valueColumn`, and duplicate mapping.
7. [Flux group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/) — group keys, grouping modes, and data ordering.
8. [Flux difference()](https://docs.influxdata.com/flux/v0/stdlib/universe/difference/) — difference, `nonNegative`, `keepFirst`, and `initialZero`.
9. [InfluxDB 3 Core SQL time/date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `DATE_BIN` and `DATE_BIN_GAPFILL`.
10. [InfluxDB 3 Core SQL aggregate and selector queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/) — `GROUP BY`, aggregates, selectors, and timestamps.
11. [InfluxDB 3 Core SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/) — `LAG`, `LEAD`, `PARTITION BY`, and window frames.
12. [InfluxDB 3 Core SQL gap filling](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/) — `DATE_BIN_GAPFILL`, `INTERPOLATE`, and `LOCF`.
13. [InfluxDB 3 Core InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — clauses, metaqueries, and functions currently implemented.
14. [InfluxDB 1 OSS InfluxQL GROUP BY time and fill](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — time windows and fill options.
15. [InfluxDB 3 Core query data](https://docs.influxdata.com/influxdb3/core/get-started/query/) — SQL/InfluxQL support, Flux unsupported, and CLI query languages.
