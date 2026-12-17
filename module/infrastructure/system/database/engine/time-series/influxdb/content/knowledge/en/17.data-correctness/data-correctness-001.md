# Distinguishing Missing Points, Absent Fields, NULL, and Zero Values

> **Chapter: Data Correctness.** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, helping organize and query time-series data for metrics, sensors, and events. The content focuses on an issue that very easily causes analytical distortion: a time range with no record, a record lacking the field of interest, a SQL `NULL` cell, and a measurement with a numeric value of `0` are four distinct situations. The lesson explains how they arise in Line Protocol, how they appear in InfluxDB 1.x/2.x and InfluxDB 3 Core, how to query to distinguish them, and when data can be filled without distorting the meaning of the measurement.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **no point**, **point present with unrecorded field**, **SQL NULL**, and **value 0**.
2. Explain why Line Protocol requires at least one field but has no `NULL` field value type.
3. Describe point identity by table/measurement, tag set, and timestamp.
4. Understand writing multiple fields at the same timestamp and the consequences when fields are written at different timestamps.
5. Distinguish how missing data is represented in InfluxDB 1.x/2.x TSM, Flux, and InfluxDB 3 Core SQL.
6. Use `IS NULL`, `IS NOT NULL`, `COUNT(*)`, and `COUNT(field)` to check completeness.
7. Understand `exists` and the limitations of `fill()` in Flux.
8. Use `date_bin_gapfill()`, `locf()`, or `interpolate()` in SQL 3 Core when business logic legitimately allows gap filling.
9. Avoid replacing missing data with 0 if 0 is a valid measurement value.
10. Design ingestion and data validation workflows to detect dropped samples, inconsistent fields, incorrect timestamps, and duplicate writes.

## 2. Four States to Distinguish

| State | Meaning | Temperature Sensor Example | What Can Be Concluded? |
|---|---|---|---|
| **No point** | No record exists for the tag set and timestamp under inspection | The device did not send any point at 08:20 | Reason unknown yet: measurement schedule not reached, lost connection, ingestion error, filtered out, or data expired past retention |
| **Point exists, field absent** | The point was written because another field was present, but the field of interest is not in that point's field set | Point at 08:10 has humidity but no temperature | A record exists at that timestamp, but there is no temperature measurement in the record |
| **SQL NULL** | The value of a column in a query row is unknown/absent | Row at 08:10 has `humidity_pct=67.5`, while `temperature_c IS NULL` | The column has no value on the row; need to check row origin and schema to understand the cause |
| **Value 0** | An actual numeric measurement equal to zero | The sensor recorded `temperature_c=0.0` | This is a measured/recorded value, not missing data |

These states are not interchangeable. A dashboard that paints empty cells as 0 can turn an ingestion error into a fabricated measurement. Conversely, ignoring 0 values can drop a completely valid measurement.

The two concepts **absent field** and **SQL NULL** are related but belong to different layers: an absent field describes that the ingestion payload did not send that key; SQL NULL is how the query engine represents a column with no value on a row. In InfluxDB 3 Core, an absent field on a point is typically read as NULL on the corresponding row. SQL NULL can also be produced by query operations such as gap filling or outer joins, so seeing NULL alone is not enough to conclude that the writer omitted the field.

### 2.1. Decision Diagram When Reading a Data Cell

```mermaid
flowchart TD
    A["Is there a row/point in the range to check?"] -->|No| B["No point"]
    A -->|Yes| C["Does the column/field to inspect have a value?"]
    C -->|No| D["Absent field or SQL NULL"]
    C -->|Yes| E["Is the value equal to 0?"]
    E -->|Yes| F["Recorded zero value"]
    E -->|No| G["Recorded non-zero value"]
```

In SQL 3 Core, rows and columns can be observed directly. In InfluxDB 1.x/2.x, field query results usually contain only points that actually have that field; Flux can represent data per field table. Therefore, how you inspect depends on the query language and InfluxDB generation.

## 3. Point, Tag Set, Field Set, and Timestamp

Line Protocol represents a point using a table/measurement, an optional tag set, a required field set, and an optional timestamp:

```text
<table>,<tag_key>=<tag_value> <field_key>=<field_value>[,<field_key>=<field_value>] <timestamp>
```

Example:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=27.8,humidity_pct=67.5 1796630700000000000
```

- `sensor_environment` is a table in InfluxDB 3 Core, corresponding to a measurement in InfluxDB 1.x/2.x.
- `site=hcm` and `device_id=s01` are the tag set, helping identify context/series.
- `temperature_c=27.8` and `humidity_pct=67.5` are the field set.
- Timestamp identifies the observation time of the point.

A point must have at least one field. The tag set can be empty, but the field set cannot be empty. Line Protocol does not define `null` as a typed field value; to indicate that a field has no value at a point, omit that field from the field set.

Tag key-values also have their own rule: empty tag values are not accepted in Line Protocol; if a point does not have that tag, omit the tag from the tag set. In InfluxDB 3 Core's SQL schema, a tag column can display NULL on rows that do not carry that tag key. Do not conflate an absent tag with a tag value that is an empty string.

### 3.1. Point Identity

Across InfluxDB generations, a point is identified by its table/measurement, tag set, and timestamp. The field set contains the point's values, not a component that differentiates point identity.

For example, two lines with the same table, tag set, and timestamp:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=27.8 1796630700000000000
sensor_environment,site=hcm,device_id=s01 humidity_pct=67.5 1796630700000000000
```

Two writes with the same point identity can merge their field sets so the point has both fields. If the second timestamp differs:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=27.8 1796630700000000000
sensor_environment,site=hcm,device_id=s01 humidity_pct=67.5 1796631000000000000
```

then these are two points at two timestamps. In InfluxDB 3 Core's table model, the first row has `humidity_pct` as NULL and the second row has `temperature_c` as NULL.

### 3.2. Writing Without a Field Does Not Mean Overwriting to NULL

Suppose a point already has `temperature_c=27.8`, and then the writer sends the same point identity again with only `humidity_pct=67.5`. The field sets are merged according to the version's duplicate point rules; a field omitted from the later write is not automatically deleted or set to NULL.

Therefore:

- Omitting a field from a write is not a command to delete the field.
- Sending a value of 0 writes a numeric value equal to zero.
- Line Protocol has no `field=NULL` statement to clear a field on a point.
- If you need to represent deletion, deactivation, or sensor failure, design a separate business event/status and use appropriate data management operations.

## 4. Data Example: Zero, Missing Field, and No Point

Suppose sensor `s01` is expected to send data every five minutes. The following lines are written to table `sensor_environment`:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=0.0,humidity_pct=68.0 1796630400000000000
sensor_environment,site=hcm,device_id=s01 temperature_c=27.8 1796630700000000000
sensor_environment,site=hcm,device_id=s01 humidity_pct=67.5 1796631000000000000
sensor_environment,site=hcm,device_id=s01 temperature_c=28.1,humidity_pct=66.9 1796631300000000000
```

The four lines create four points at 08:00, 08:05, 08:10, and 08:15 UTC in the example. The tabular result in InfluxDB 3 Core can be read as follows:

| time (UTC) | device_id | temperature_c | humidity_pct | Interpretation |
|---|---|---:|---:|---|
| 08:00 | s01 | 0.0 | 68.0 | Point exists; temperature is actually 0 |
| 08:05 | s01 | 27.8 | NULL | Point exists; humidity is not in the field set |
| 08:10 | s01 | NULL | 67.5 | Point exists; temperature is not in the field set |
| 08:15 | s01 | 28.1 | 66.9 | Point exists; both fields have values |
| 08:20 | s01 | — | — | No point was written at this timestamp |

At 08:20, there is no row for SQL to return when querying raw data. This is not the same as the 08:10 row, which exists but has `temperature_c` as NULL.

**Note:** the table above illustrates the row/column model of InfluxDB 3 Core. In InfluxDB 1.x/2.x TSM, querying a field typically returns points that have that field; an unrecorded field does not necessarily appear as a NULL cell in InfluxQL/Flux results. Later sections distinguish this specifically by version.

## 5. InfluxDB 3 Core: Absent Fields Become SQL NULL in Rows

InfluxDB 3 Core organizes data into databases and tables. Each table has a shared column schema for its rows; tags and fields appear as columns in SQL. If a point has no value for a column that already exists in the schema, that column's value on the row is NULL. Timestamp is non-NULL; every point must have at least one non-NULL field.

Query example:

```sql
SELECT
    time,
    site,
    device_id,
    temperature_c,
    humidity_pct
FROM sensor_environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:20:00Z'
  AND device_id = 's01'
ORDER BY time
```

The result contains the 08:05 and 08:10 rows. Field columns absent on a point display NULL. There is no 08:20 row because there is no point at that timestamp.

### 5.1. Checking Schema and Nullability

Use `SHOW COLUMNS` to inspect a table's columns:

```sql
SHOW COLUMNS IN sensor_environment
```

The metadata result includes columns such as `column_name`, `data_type`, and `is_nullable`. For example, `temperature_c` and `humidity_pct` may be marked `YES` in `is_nullable`, while `time` is `NO`.

Metadata `is_nullable = YES` indicates that the column can contain NULL in the schema; it does not assert that any existing rows are missing data.

### 5.2. Using IS NULL and IS NOT NULL

Find rows that have a point but are missing a temperature value:

```sql
SELECT
    time,
    device_id,
    humidity_pct
FROM sensor_environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND temperature_c IS NULL
ORDER BY time
```

Find rows with actual temperature values:

```sql
SELECT
    time,
    device_id,
    temperature_c
FROM sensor_environment
WHERE temperature_c IS NOT NULL
ORDER BY time DESC
LIMIT 100
```

Do not use `temperature_c = NULL` or `temperature_c != NULL`. SQL uses `IS NULL` and `IS NOT NULL` to check for NULL.

### 5.3. Counting Rows with Fields and Rows Missing Fields

```sql
SELECT
    device_id,
    COUNT(*) AS 'point_rows',
    COUNT(temperature_c) AS 'temperature_rows',
    COUNT(*) - COUNT(temperature_c) AS 'rows_without_temperature'
FROM sensor_environment
WHERE time >= now() - INTERVAL '1 day'
GROUP BY device_id
ORDER BY device_id
```

- `COUNT(*)` counts all rows in the group.
- `COUNT(temperature_c)` counts non-NULL temperature values.
- The difference between the two numbers gives the number of rows where the temperature column is NULL in the result set.

This count measures the number of rows with a missing column, not the number of times the device should have sent data but did not. To compute the dropped-point rate, you need to know the expected sending schedule or have a schedule/inventory table to determine the expected sample count.

### 5.4. Distinguishing NULL from 0 with CASE

```sql
SELECT
    time,
    device_id,
    temperature_c,
    CASE
        WHEN temperature_c IS NULL THEN 'missing_field'
        WHEN temperature_c = 0.0 THEN 'measured_zero'
        ELSE 'measured_nonzero'
    END AS 'temperature_state'
FROM sensor_environment
WHERE time >= now() - INTERVAL '1 day'
ORDER BY time DESC
```

The NULL branch must be checked before numeric comparisons. A value of 0 enters the `measured_zero` branch, not the missing-field branch.

### 5.5. NULL Can Come from Many Sources

In SQL 3 Core, an unrecorded field on a point is a common cause of NULL, but not the only cause. A row can have NULL due to:

- The point did not provide that field or tag key in its tag/field set.
- `date_bin_gapfill()` generated a row for a time bucket without data and set aggregate columns to NULL.
- A `LEFT JOIN` found no matching row in the right-hand table.
- A SQL expression explicitly returned NULL.

Therefore, when investigating NULL, check the query plan/source tables and the context that generated the row. NULL only states that the column has no value in the current result; it does not by itself tell you whether the device failed or the data was never ingested.

## 6. No Point: Query Returns No Row

No point means that in the queried data there is no row for the corresponding tag set and timestamp. There are many causes:

- The device had not reached its scheduled send time.
- The device lost power, lost network connectivity, or stopped operating.
- Telegraf/plugin failed to collect the metric.
- The Write API rejected the data or the application did not send the request.
- The timestamp had the wrong unit/precision, placing the point outside the time range.
- The query filtered by the wrong tag, measurement/table, or time range.
- Retention already deleted the old data.

You cannot conclude "device offline" solely from a period with no points. You must compare against the sampling schedule, heartbeat, device inventory, and ingestion status.

### 6.1. Gaps Between Submissions

If a device is expected to send every five minutes, and data exists at 08:00 and 08:10 but not at 08:05, you can say "expected sample at 08:05 is missing" once the send schedule is confirmed. Without knowing the cadence, a ten-minute interval might be normal.

Use a half-open time range to inspect adjacent intervals:

```sql
SELECT time, device_id, temperature_c
FROM sensor_environment
WHERE device_id = 's01'
  AND time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T08:15:00Z'
ORDER BY time
```

The query returns only points that exist. It does not automatically create an 08:05 row if no point exists at that timestamp.

### 6.2. Device Absent from Results

If a query groups by `device_id` on a measurement with data, a device with no points in the time range may be completely absent from the results. To display all devices, including devices without data, you need an independent source of the device list and combine it with the time-series data.

Design example:

- `device_inventory`: list of managed `device_id`s.
- `sensor_environment`: actual temperature/humidity points.
- Application or SQL query combines the inventory with aggregated results to find devices with no points.

You cannot expect a `GROUP BY` on a telemetry table to automatically generate groups that never appeared in the input data.

## 7. SQL Gap Filling: Creating Rows for Windows Without Data

In InfluxDB 3 Core, `date_bin_gapfill()` can generate rows for time windows without data. Generated rows have the window-start timestamp, populated `GROUP BY` columns, and NULL for missing aggregate fields.

Example of five-minute average temperature:

```sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    AVG(temperature_c) AS 'avg_temperature_c'
FROM sensor_environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <= '2026-12-07T09:00:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket
```

Important differences:

- Querying raw data with no point at a timestamp returns no row at that timestamp.
- `date_bin_gapfill()` can add rows for empty buckets within the processed range and groups.
- The aggregate value of a newly generated bucket is NULL before applying a fill function.
- Generated rows exist in the query result; they do not write new points into the database.

Gapfill is useful for plotting charts with an even time axis, computing windowed SLAs, and identifying data loss periods. It cannot generate a device group that has zero data altogether; to display devices that never sent data, you must join against an inventory.

### 7.1. LOCF: Carrying the Most Recent Observation Forward

`locf()` (last observation carried forward) fills NULL values with the most recent preceding aggregate value:

```sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    locf(AVG(temperature_c)) AS 'temperature_c_locf'
FROM sensor_environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <= '2026-12-07T09:00:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket
```

LOCF can be appropriate for slowly changing states or values considered held until the next update. However, for rapidly changing temperature, battery, or pressure sensors, holding an old value can mask that a device stopped reporting.

### 7.2. Interpolate: Interpolating Between Values

`interpolate()` fills gaps by interpolating between non-NULL values:

```sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    interpolate(AVG(temperature_c)) AS 'temperature_c_interpolated'
FROM sensor_environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <= '2026-12-07T09:00:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket
```

Interpolation can be suitable for displaying trend lines of a continuous quantity, provided the assumption of variation between two points is reasonable. Do not use interpolation to fabricate discrete events, boolean states, error codes, or audit data.

### 7.3. Gapfill Does Not Modify Source Data

`date_bin_gapfill()`, `locf()`, and `interpolate()` operate on the result set. They do not:

- Write points into Line Protocol.
- Modify stored fields.
- Prove that the sensor measured at the filled timestamp.
- Distinguish a disconnected device from an unscheduled device without external metadata.

If results are exported and re-ingested, clearly mark whether a value is `observed`, `carried_forward`, or `interpolated`. Do not mix synthesized data with original measured data without provenance.

## 8. InfluxDB 1.x and 2.x: Perspectives via TSM, InfluxQL, and Flux

InfluxDB 1.x/2.x uses the measurement, tag set, field set, and timestamp model. Line Protocol allows points to have heterogeneous field sets; querying a single field operates on points that contain that field.

### 8.1. InfluxQL: Absent Fields Usually Do Not Create Field Rows

Example:

```sql
SELECT "temperature_c"
FROM "sensor_environment"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND "device_id" = 's01'
```

InfluxQL results for a field typically consist of points that actually have `temperature_c`. If a point only has humidity, it does not automatically become a temperature row with a SQL NULL value as in an SQL 3 Core table.

When querying multiple fields, do not assume every field's timestamps match. Inspect each field's timestamps and use an aggregation/join approach suitable for the analytical goal.

### 8.2. Flux: Fields Represented in Separate Tables

Flux 2.x typically returns data as a stream of tables. After `from()` and `range()`, data is represented with `_measurement`, `_field`, `_value`, and `_time` columns. Different field keys usually reside in different tables/groups.

Query selecting only the temperature field:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_environment" and
        r._field == "temperature_c"
    )
```

If there is no temperature sample at a timestamp, the temperature table has no row for that timestamp. This is a missing row in the inspected field stream, not implicitly a row with `_value` equal to 0.

### 8.3. exists: Checking Whether a Column Exists and Is Not NULL

Flux uses `exists` to check whether a record has a column or non-NULL value:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> filter(fn: (r) => exists r._value)
```

It can be used inside `map()` to classify data:

```flux
from(bucket: "sensors")
    |> range(start: -1h)
    |> map(fn: (r) => ({r with
        quality: if exists r._value then "present" else "null_value",
    }))
```

In Flux, an absent field at a timestamp typically manifests as the absence of a row in that field's table. `exists` is useful when a record already has the column but its value is null, such as after a transformation combining multiple fields.

### 8.4. Pivot Can Turn Missing Fields into NULL Cells

If you want to combine multiple fields into columns on the same row by timestamp, `pivot()` creates a wide table format. If a field has no point at the corresponding timestamp, that cell can be NULL:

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
        valueColumn: "_value",
    )
    |> sort(columns: ["_time"])
```

After pivoting, `temperature_c` and `humidity_pct` are two columns. A row may have temperature while humidity is null, or vice versa. Do not replace null cells with 0 unless business logic explicitly defines it.

### 8.5. fill() in Flux Only Replaces NULL in Existing Rows

Example filling null with the previous value:

```flux
data
    |> fill(usePrevious: true)
```

Or filling with 0:

```flux
data
    |> fill(value: 0.0)
```

`fill()` only replaces null values in existing rows. It **does not create rows for completely empty time windows**. If a time range has no rows, `fill()` cannot automatically generate rows in that range. A filled `0.0` value is synthesized data in the query result, not an ingested measurement.

## 9. InfluxDB 3 Core: Duplicate Points and Value Determinism

InfluxDB 3 Core still identifies points by table, tag set, and timestamp. When rewriting the same point identity:

- Field sets are merged.
- If a write adds a new field, the point can contain both the old and new fields.
- If multiple writes set different values for the same field at the same identity, InfluxDB 3 Core does not guarantee which value is retained.
- Do not rely on duplicate-timestamp writes as a dependable "overwrite last value" mechanism.

Example not to rely on:

```text
device_status,device_id=sensor01 status="active" 1796630400000000000
device_status,device_id=sensor01 status="inactive" 1796630400000000000
```

Both lines share the same table, tag set, and timestamp; the final value is not guaranteed by write order. Even a short delay between two writes does not guarantee flush/compaction order.

If you need to store state history, use append-only: each change gets its own event timestamp. If you need to read the latest state, query the newest point by timestamp. A `version` field does not change point identity because the field set is not part of the key.

## 10. Zero Values Have Specific Business Meaning

Zero is a valid data value when permitted by the domain. For example:

| Quantity | What Value 0 Can Mean |
|---|---|
| Temperature Celsius | Temperature at the measurement point is 0°C |
| Speed | The object is stationary |
| CPU usage | CPU was idle during the measurement interval |
| Request count | No requests occurred in the statistical interval |
| Storage used | Zero bytes currently used |
| Counter | Counter is at 0 or just reset; counter semantics must be understood |

Do not assume every 0 value is valid data; inspect the valid domain and metric semantics. Equally, never automatically treat 0 as missing.

### 10.1. Boolean false Is Also Not NULL

Line Protocol supports booleans `true` and `false`. `false` is a recorded value, distinct from an absent boolean field or SQL NULL.

Example:

```text
machine_state,device_id=m01 running=false 1796630400000000000
```

This is a point with state `running=false`. If the `running` field is absent, you cannot conclude the machine is stopped.

### 10.2. Do Not Use Sentinels Instead of Missing Data

Values like `-9999`, `999999`, `"N/A"`, or `0` are sometimes used as sentinels. This approach carries risks:

- The sentinel may fall within the real data domain.
- Aggregates such as AVG/MIN/MAX can be skewed.
- Dashboards may plot the sentinel as a real measurement.
- Clients must remember custom conventions everywhere.
- String values can cause field type inconsistency.

If data is missing, keep the missing state at the proper query/schema layer or record a separate quality field. Do not fabricate a measurement to represent a collection failure.

## 11. Representing Measurement Status and Data Quality

A sensor may fail to send a value for many reasons: timeout, calibration, out-of-range, maintenance, or device fault. Looking at an absent field alone is insufficient to know the cause.

You can separate measurement data and collection status into two clear streams:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=0.0,humidity_pct=68.0 1796630400000000000
sensor_health,site=hcm,device_id=s01 status="ok",reading_valid=true 1796630400000000000

sensor_health,site=hcm,device_id=s01 status="timeout",reading_valid=false 1796630700000000000
```

In the example:

- `temperature_c=0.0` is a zero-valued measurement.
- `reading_valid=true` confirms the measurement is valid per source logic.
- `status="timeout"` and `reading_valid=false` record the collection failure at the later timestamp.
- Do not fabricate `temperature_c=0` to represent a timeout.

Measurement, tag, and field names must follow the system schema. If a status is a change event, store the event timestamp and status code; if it is a periodic heartbeat, define a cadence so missed heartbeats can be detected.

### 11.1. Choosing an Auditable Quality Convention

You can define statuses such as:

| quality/status | Meaning |
|---|---|
| `valid` | Measurement present and passed quality checks |
| `sensor_error` | Sensor reported an error |
| `out_of_range` | Received value is outside valid range |
| `calibrating` | Device is undergoing calibration |
| `not_reported` | Source did not provide the field in this cycle |
| `stale` | Latest data is older than the freshness threshold |

This is an application convention, not an automatic InfluxDB enum. Document each status, specify who produces it, when, and how dashboards/alerts handle it.

## 12. Avoiding Sparse Schemas During Ingestion

InfluxDB 3 Core recommends tables with a uniform schema. When sources write different sets of tags/fields or write fields at different timestamps, many rows can have numerous NULL columns. This is a sparse schema.

For example, one source writes:

```text
market_data,source=exchange_a,symbol=BTCUSD price=65000.0 1796630400000000000
```

Another source writes:

```text
market_data,src=exchange_b,currency=USD,symbol=BTCUSD cost=64980.0,volume=1200.0 1796630400000000000
```

The result can contain columns `source`, `src`, `currency`, `price`, `cost`, and `volume`, where each source fills only a subset. If two sources have fundamentally different structures, consider splitting tables or standardizing tag/field names before writing.

### 12.1. Synchronizing Timestamps for Fields in the Same Measurement

If temperature and humidity come from the same sampling event, write them in the same point with the same timestamp:

```text
sensor_environment,site=hcm,device_id=s01 temperature_c=27.8,humidity_pct=67.5 1796630700000000000
```

If two fields are written at two different timestamps, the database must represent two separate points. In SQL 3 Core, each row may lack one of the two columns and produce NULL. Only use separate timestamps when the two fields were actually observed at different times; do not force artificial synchronization.

### 12.2. Standardizing Field and Tag Names

One source writing `temperature`, another `temp_c`, and a third `temperature_c` will create multiple columns with nearly identical meanings. Standardizing names under a shared schema reduces unnecessary NULLs and simplifies queries.

Do not encode measurement values into field names or tag keys. Use a stable field key and store the measured value in the field value.

## 13. Diagnostic Workflow When a Dashboard Shows Empty Cells

When a chart has gaps, do not rush to use fill. Check in sequence:

1. **Verify the send schedule:** was the device supposed to send at that timestamp? Is the cadence 1 second, 1 minute, or event-driven?
2. **Inspect raw points:** query all fields of the device in the time range without filtering fields too early.
3. **Check the field set:** does a point exist due to other fields while missing the field to plot?
4. **Check SQL NULL:** if using SQL 3 Core, use `IS NULL` and `IS NOT NULL`.
5. **Check the schema:** `SHOW COLUMNS` confirms field names, data types, and `is_nullable`.
6. **Check timestamps:** precision unit, timezone, clock drift, and observation vs. arrival time.
7. **Check ingestion:** did the Telegraf input collect the metric, did the output send successfully, and are there parse/write errors in logs?
8. **Check filters:** did tag values, measurement/table, field, or time range accidentally exclude data?
9. **Check retention:** was data deleted from the bucket/database due to a retention policy?
10. **Check duplicate points:** are multiple writes sharing the same timestamp and tag set; for Core, is anything relying on same-field overwrite?
11. **Only after identifying the cause, choose a fill:** LOCF, interpolation, zero, or leaving blank must have clear business meaning.

### 13.1. SQL 3 Core Diagnostic Queries

Inspect raw data for a device:

```sql
SELECT
    time,
    temperature_c,
    humidity_pct
FROM sensor_environment
WHERE device_id = 's01'
  AND time >= now() - INTERVAL '1 hour'
ORDER BY time
```

Count rows and non-null field values:

```sql
SELECT
    COUNT(*) AS 'rows_seen',
    COUNT(temperature_c) AS 'temperature_present',
    COUNT(humidity_pct) AS 'humidity_present'
FROM sensor_environment
WHERE device_id = 's01'
  AND time >= now() - INTERVAL '1 hour'
```

Find rows where the temperature field is absent:

```sql
SELECT time, device_id, humidity_pct
FROM sensor_environment
WHERE device_id = 's01'
  AND temperature_c IS NULL
  AND time >= now() - INTERVAL '1 hour'
ORDER BY time
```

These queries answer three different questions: how many rows exist, how many field values are actually present, and which rows have a missing field.

## 14. Key Differences Across InfluxDB Generations

| Topic | InfluxDB 1.x OSS | InfluxDB 2.x OSS | InfluxDB 3 Core |
|---|---|---|---|
| Structure name | Measurement | Measurement in a bucket | Table in a database |
| Point identity | Measurement + tag set + timestamp | Measurement + tag set + timestamp | Table + tag set + timestamp |
| Absent field | No field value on the point; field queries do not synthesize SQL NULL rows | Similar to 1.x; Flux usually represents each field in a separate table | Column in a row can be SQL NULL if the point did not provide that field |
| SQL NULL | No table-native SQL model like Core | Flux/InfluxQL have their own semantics, not equivalent to SQL Core | Has NULL per the table and SQL model |
| Duplicate point with same identity | Field sets merge; conflicts favor the newer write | Field sets merge; conflicts favor the newer write | Field sets merge; same-field overwrite is non-deterministic |
| Gap filling | InfluxQL `fill()` with time grouping | Flux `fill()` replaces null in existing rows; InfluxQL fill with time grouping | SQL `date_bin_gapfill()` with `locf()`/`interpolate()` |

### 14.1. InfluxDB 1.x and 2.x: Duplicate Field Behavior

In TSM versions, points with the same measurement, tag set, and timestamp are treated as duplicates. When field sets differ, they merge; if the same field is written again with a different value, the newer write wins according to TSM documentation.

This does not mean omitting a field in a later write deletes the old field. Nor does it mean fields written at different timestamps automatically combine into one shared row; different timestamps create different points.

### 14.2. InfluxDB 3 Core: Do Not Rely on Same-Timestamp Overwrites

In Core, field sets of duplicate points are merged, but the final value of the same field can be non-deterministic. Avoid using the same timestamp/tag set to update state via overwrite. Use a unique timestamp per change or a documented append-only model.

### 14.3. Do Not Transfer NULL Assumptions Literally Across Query Languages

- InfluxQL queries fields across points that have the field; it is not a SQL table with a full column row for every point.
- Flux uses a stream of tables and field keys; after pivoting, NULL cells can appear when combining fields with unsynchronized timestamps.
- SQL 3 Core exposes tags/fields as columns; a point missing a column can produce SQL NULL on the row.

When migrating dashboards or queries, inspect actual outputs rather than merely changing endpoints or function names.

## 15. Common Mistakes

| Mistake | Why It Is Wrong | Correct Practice |
|---|---|---|
| Replacing all NULLs with 0 | Turns missing data into fabricated measurements | Fill with 0 only if the metric has an explicit business rule |
| Treating no row as NULL | Missing row and row with a NULL column are two distinct situations | Use send schedule/inventory and gapfill if buckets need to be generated |
| Treating an unsent field as sending NULL | Line Protocol has no null field value; omit the field from the field set | Analyze the field set and query schema |
| Using `field = NULL` | SQL comparison with NULL is invalid | Use `IS NULL` |
| Using `fill()` to create empty time windows in Flux | Flux fill does not generate rows for windows with no data | Create windows/gapfill separately or handle expected schedules |
| Using LOCF for every metric type | Old values can hide that a device stopped reporting | Use only when state is validly considered held constant |
| Interpolating events or booleans | Fabricates states/events that never happened | Keep missing or use separate event rules |
| Writing two fields of one measurement at different timestamps | Creates separate points and sparse rows | Synchronize timestamps if they belong to the same sample |
| Relying on same-timestamp overwrites in Core | Same-field values can be non-deterministic | Append-only with unique timestamps |
| Using a `version` field to make a point unique | Fields are not part of point identity | Choose proper timestamp/tag identity by design |
| Concluding a device is offline from a single gap | Could be cadence, filters, retention, or ingestion delay | Cross-check heartbeat, inventory, and ingestion logs |
| Using sentinel -9999 for sensor errors | Sentinels can be aggregated like real data | Record quality/status separately and leave the measurement missing |

## 16. Practical Exercises with Solutions

### Exercise 1 — Distinguishing Zero and Missing Field

Data:

```text
sensor_environment,device_id=s01 temperature_c=0.0,humidity_pct=60.0 1796630400000000000
sensor_environment,device_id=s01 humidity_pct=61.0 1796630700000000000
```

**Question:** What do the temperatures at the first and second points mean?

**Answer:**

- The first point has `temperature_c=0.0`: this is a measurement of zero.
- The second point exists because of the humidity field, but has no `temperature_c`: the temperature field is absent. In SQL 3 Core, that column is NULL on the corresponding row.

### Exercise 2 — Distinguishing Empty Point and NULL Field

There is no Line Protocol line for `device_id=s01` at 08:10. What does a SQL query return?

**Answer:** a raw data query has no 08:10 row. If an 08:10 point contains humidity but not temperature, a SQL 3 Core query returns the 08:10 row with `temperature_c IS NULL`.

### Exercise 3 — Writing a Query to Find Missing Fields

**Requirement:** find rows that have humidity but are missing temperature.

**Solution:**

```sql
SELECT time, device_id, humidity_pct
FROM sensor_environment
WHERE humidity_pct IS NOT NULL
  AND temperature_c IS NULL
ORDER BY time
```

### Exercise 4 — Counting Rows and Actual Temperature Values

**Requirement:** count rows and present temperature values per device.

**Solution:**

```sql
SELECT
    device_id,
    COUNT(*) AS 'all_rows',
    COUNT(temperature_c) AS 'temperature_values'
FROM sensor_environment
GROUP BY device_id
```

A value of 0 is counted in `COUNT(temperature_c)` because 0 is not NULL.

### Exercise 5 — Does Flux fill Create Rows When There Are No Points?

**Answer:** no. `fill()` replaces NULL in existing rows. If there are no rows in a time window, Flux fill does not generate a row for that window.

### Exercise 6 — Choosing LOCF vs. Interpolate

A temperature dashboard has a 10-minute gap. Should LOCF be used automatically?

**Answer:** only if business logic accepts the assumption that temperature stays constant until the next measurement. If a continuous trend needs to be shown, interpolation may be suitable but must be marked as interpolated data. If the goal is monitoring sensor availability, keeping the gap to show data loss may be more accurate.

### Exercise 7 — Duplicate Points in InfluxDB 3 Core

Two writes have the same table, tag set, and timestamp, and the same `status` field with values `"active"` and `"inactive"` respectively. Can you be sure the final value is `"inactive"`?

**Answer:** no. Core does not guarantee which value is kept when duplicating the same field at the same point identity. Use unique event timestamps and an append-only model.

### Exercise 8 — Distinguishing Missing Samples from Missing Points

A device is expected to send 12 samples in an hour, and the query returns 10 rows. Can you conclude 2 samples are missing?

**Answer:** only if the cadence and time range are accurately defined, there are no maintenance/exception windows, retention has not deleted data, timestamps have the right precision/timezone, and filters do not accidentally exclude data. Without confirming these conditions, only conclude that the query found 10 rows.

## 17. Pre-Publication Data Checklist

- [ ] Determined whether the metric can legitimately take a value of 0.
- [ ] Distinguished non-existent points from points missing a field.
- [ ] Checked field sets and timestamps of relevant points.
- [ ] Did not send the string `"null"` or sentinels in place of missing values.
- [ ] Used `IS NULL`/`IS NOT NULL` in SQL 3 Core.
- [ ] Checked `SHOW COLUMNS` and `is_nullable`.
- [ ] Understood Flux field tables and the effect of pivot.
- [ ] Did not use Flux `fill()` expecting to create empty time windows.
- [ ] Used LOCF/interpolation only when business assumptions apply.
- [ ] Distinguished observed data from query-generated/filled data.
- [ ] Defined cadence/send schedule before counting missing points.
- [ ] Provided heartbeat or inventory if reporting silent devices is required.
- [ ] Fields from the same sample use consistent timestamps when appropriate.
- [ ] Checked duplicate points and overwrite rules for the exact version.
- [ ] Did not rely on same-field/time/tag overwrites in InfluxDB 3 Core.
- [ ] Verified retention, timestamp precision, timezone, and ingestion logs.
- [ ] Dashboards/APIs display missing, invalid, stale, and measured zero distinctly.

## 18. Conclusion

No point, absent field, SQL NULL, and zero value describe four distinct states. No point means no row in the queried set; an absent field means a point may exist due to another field but does not carry the field of interest; SQL NULL is how the table model represents a column without a value on a row; and 0 is a recorded numeric value.

Representation depends on the InfluxDB generation and query language. InfluxDB 1.x/2.x TSM merges field sets of duplicate points, and field queries do not automatically create NULL rows; Flux uses field tables, `exists`, and `fill()`. InfluxDB 3 Core exposes tags/fields as SQL columns, where an absent field on a row can be NULL; `date_bin_gapfill()` along with `locf()`/`interpolate()` can generate results for empty buckets. Keep raw data truthful, record quality/status explicitly, and only fill gaps when business assumptions are verified.

## Official InfluxData References

1. InfluxDB 3 Core — *Line protocol reference*, point structure, field set, timestamp, and duplicate points: https://docs.influxdata.com/influxdb3/core/reference/line-protocol/
2. InfluxDB 3 Core — *Schema design recommendations*, sparse schemas, NULL on absent field/tag, and uniform schemas: https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/
3. InfluxDB 3 Core — *Explore your schema with SQL*, `SHOW COLUMNS` and `is_nullable`: https://docs.influxdata.com/influxdb3/core/query-data/sql/explore-schema/
4. InfluxDB 3 Core — *Fill gaps in data*, `date_bin_gapfill()`, `interpolate()`, and `locf()`: https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/
5. InfluxDB 3 Core — *SQL data types*, SQL/Arrow types and data columns: https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/
6. InfluxDB OSS 2.x — *Line protocol*, point identity and duplicate field sets: https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/
7. InfluxDB OSS 2.x — *Check if a value exists in Flux*, `exists` and null: https://docs.influxdata.com/influxdb/v2/query-data/flux/exists/
8. InfluxDB OSS 2.x — *Fill null values in data*, limitations of `fill()` and usePrevious/value: https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/
9. InfluxDB OSS 1.x — *Frequently asked questions*, duplicate points and field-set merge: https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/
