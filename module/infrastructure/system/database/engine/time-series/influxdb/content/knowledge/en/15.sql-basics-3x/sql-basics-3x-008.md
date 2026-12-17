# COUNT, SUM, AVG, MIN, MAX, and GROUP BY

> **Chapter:** SQL Basics (3.x)  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Using SQL aggregate functions in InfluxDB 3 to count, sum, average, find minimums/maximums, and group data by tags or time intervals. This lesson focuses on the semantics of each calculation, GROUP BY, DATE_BIN, NULL data, numeric types, and interpreting results across metrics, sensors, and events.

## 1. From Data Rows to Operational Metrics

A dashboard may hold millions of data points, yet operators typically need concise answers:

- How many samples did each device send in an hour?
- What are the average, minimum, and maximum temperatures for each machine?
- How many requests did each service process in 5 minutes?
- What is the total energy consumption per hour?
- Which host has the highest average CPU?
- Within an area, how many sensors are providing data?

The **COUNT**, **SUM**, **AVG**, **MIN**, and **MAX** functions collapse a group of rows into aggregate values. **GROUP BY** determines which groups are computed separately. In time-series data, groups are commonly formed from tags such as device, site, host, service, or from a time expression like DATE_BIN().

This lesson uses **InfluxDB 3 Core** SQL. In Core's SQL model, measurements are exposed as tables; tags, fields, and timestamps appear as columns. InfluxDB 3 Core uses a SQL engine based on Apache Arrow DataFusion. Syntax and examples must therefore be understood in the context of InfluxDB 3 and should not be assumed to apply verbatim to InfluxDB OSS 1.x or OSS 2.x.

After this lesson, learners can:

- Explain the output and purpose of COUNT, SUM, AVG, MIN, and MAX.
- Distinguish counting rows from counting non-null field values.
- Choose calculations appropriate for gauges, delta counters, cumulative counters, and events.
- Write GROUP BY across one or more tags.
- Aggregate by time buckets using DATE_BIN() and GROUP BY expressions.
- Combine multiple aggregates in one query without breaking semantics.
- Understand the impact of NULL, numeric types, units, and sampling frequency.
- Avoid pitfalls such as unweighted averages of averages, summing cumulative counters, or selecting ungrouped columns.
- Optimize queries using appropriate time ranges, filters, and group keys.

## 2. The InfluxDB 3 Core SQL Model

InfluxDB 3 Core provides a SQL model where measurements are queried as tables. Tags, fields, and timestamps become columns you can select, filter, group, or aggregate.

For example, a sensor measurement can be viewed as a table:

| time | site | device | temperature_c | humidity_pct |
| --- | --- | --- | ---: | ---: |
| 2026-12-07 08:00:00Z | plant-a | s-17 | 20.0 | 61.0 |
| 2026-12-07 08:01:00Z | plant-a | s-17 | 22.0 | 62.0 |
| 2026-12-07 08:02:00Z | plant-a | s-17 | 24.0 | 62.5 |
| 2026-12-07 08:00:00Z | plant-a | s-18 | 10.0 | 55.0 |
| 2026-12-07 08:01:00Z | plant-a | s-18 | 11.0 | 55.5 |
| 2026-12-07 08:02:00Z | plant-a | s-18 | 12.0 | 56.0 |

In this example:

- **sensor_readings** is the table/measurement name.
- **time** is the timestamp.
- **site**, **device** are tag columns used for grouping and filtering.
- **temperature_c**, **humidity_pct** are numeric field columns suitable for aggregate functions.

Explore tables and schemas with SQL:

~~~sql
SHOW TABLES;

SHOW COLUMNS IN sensor_readings;
~~~

Simple table/column names may not require quoting, though double quotes should be used for identifiers containing special characters, spaces, or when preserving exact casing. SQL identifiers in InfluxDB 3 Core are case-insensitive by default when unquoted.

### 2.1. One Row Is Not One Field

In the SQL model, a point can be represented as one row with multiple field columns. For instance, a point with temperature and humidity is one row containing both values. Using COUNT(*) counts rows, not individual field cells.

If a measurement has sparse fields, a row may lack a value for a given field. In that case, distinguish whether you want to count point rows or count rows that actually have a value for that field.

### 2.2. Data Types Govern Valid Operations

InfluxDB 3 Core uses the SQL/Arrow type system. Numeric fields typically map to integer or floating-point types:

| SQL Type | Arrow Representation | Example |
| --- | --- | --- |
| BIGINT | INT64 | Signed integer counter |
| BIGINT UNSIGNED | UINT64 | Non-negative integer counter |
| FLOAT | FLOAT32 | Single-precision float |
| DOUBLE | FLOAT64 | Double-precision float |
| BOOLEAN | Boolean | True/false state |
| STRING / VARCHAR | UTF8 | Service name, text status |
| TIMESTAMP | Nanosecond timestamp | Point timestamp |

SUM and AVG apply to numeric data. MIN and MAX compare values according to the data type's ordering. You cannot take AVG of a string tag such as device or site. If a numeric field was stored as a string, verify the data and cast deliberately rather than expecting SQL to infer it automatically.

## 3. Structure of an Aggregate Query

An aggregate query typically has the form:

~~~sql
SELECT
    group_column,
    AGGREGATE_FUNCTION(field_column) AS result_name
FROM measurement
WHERE
    time >= now() - INTERVAL '1 hour'
GROUP BY group_column
ORDER BY group_column;
~~~

Components:

1. **SELECT** picks grouping tags/columns and aggregate expressions.
2. **FROM** picks the table/measurement.
3. **WHERE** bounds the time range and filters tags/fields before computation.
4. **GROUP BY** determines which rows belong to the same group.
5. **ORDER BY** sorts results after aggregation.

If a query uses GROUP BY, every standalone column or expression in SELECT must appear in GROUP BY; aggregate expressions are permitted without putting the underlying field into GROUP BY.

Valid example:

~~~sql
SELECT
    device,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY device
ORDER BY device;
~~~

Invalid example under grouping rules:

~~~sql
SELECT
    device,
    site,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
GROUP BY device;
~~~

The second query selects site without grouping by site or aggregating site. Fix it by adding site to GROUP BY or removing site from SELECT:

~~~sql
SELECT
    device,
    site,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
GROUP BY device, site;
~~~

## 4. COUNT(): Counting Rows and Observations

### 4.1. Counting Rows

COUNT(*) is commonly used to count rows in each group:

~~~sql
SELECT
    device,
    COUNT(*) AS point_rows
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY device
ORDER BY device;
~~~

If each row corresponds to a measurement point, point_rows is the number of rows in that time span per device. This is useful for verifying whether a collector is reporting steadily.

Counting events by service:

~~~sql
SELECT
    service,
    COUNT(*) AS request_rows
FROM http_requests
WHERE time >= now() - INTERVAL '15 minutes'
GROUP BY service
ORDER BY service;
~~~

This counts request rows stored in the table, assuming each request was written as one row. If a single business request is written across multiple rows or measurements, COUNT(*) does not automatically know they belong to one business request.

### 4.2. Counting by Field Column

You can pass an expression or column name to COUNT:

~~~sql
SELECT
    COUNT(temperature_c) AS temperature_rows
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour';
~~~

InfluxDB 3 Core note: current SQL aggregate documentation describes COUNT(expression) as the number of rows in the column and explicitly notes that the count includes NULL values. The documentation advises filtering with IS NOT NULL if the goal is to exclude NULL values from the count. Verify this detail on your deployed Core version rather than imposing assumptions from another SQL engine.

If the goal is to count rows that actually have a temperature value, write the filter explicitly:

~~~sql
SELECT
    COUNT(*) AS rows_with_temperature
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c IS NOT NULL;
~~~

This clearly states the intent: keep rows with temperature, then count the remaining rows.

### 4.3. Counting Points per Time Bucket

To inspect data frequency per 5-minute interval:

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
    device,
    COUNT(*) AS point_count
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '6 hours'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

DATE_BIN() computes the bucket start timestamp. GROUP BY 1 groups by the first expression in SELECT—here bucket_start—while device sub-groups by device.

If a bucket has a lower point_count than expected, check collection schedules, gateway connectivity, filters, and when the device started sending data.

### 4.4. When COUNT Is Not Enough

COUNT(*) only counts rows. It does not distinguish:
- A valid event from an error event.
- A successful request from a timed-out request.
- A complete sensor point from a point missing critical fields.

To count conditionally, filter in WHERE or use appropriate conditional expressions. Always clarify whether the counting unit is a point, event, request, sample, or business record.

## 5. SUM(): Summing Values

### 5.1. Adding Incremental Values

SUM adds expression values within each group:

~~~sql
SELECT
    meter_id,
    SUM(energy_delta_kwh) AS energy_used_kwh
FROM energy_intervals
WHERE
    time >= now() - INTERVAL '24 hours'
GROUP BY meter_id
ORDER BY meter_id;
~~~

Here field energy_delta_kwh is the incremental electricity consumed in each measurement interval. SUM gives total consumption over 24 hours.

Illustrative data:

| time | meter_id | energy_delta_kwh |
| --- | --- | ---: |
| 08:00 | m-01 | 0.4 |
| 08:01 | m-01 | 0.5 |
| 08:02 | m-01 | 0.3 |
| 08:03 | m-01 | 0.6 |
| 08:04 | m-01 | 0.2 |

The total is:

\(0.4 + 0.5 + 0.3 + 0.6 + 0.2 = 2.0\;\text{kWh}\)

### 5.2. Hourly SUM with DATE_BIN()

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS hour_start,
    meter_id,
    SUM(energy_delta_kwh) AS energy_used_kwh
FROM energy_intervals
WHERE
    time >= now() - INTERVAL '7 days'
GROUP BY 1, meter_id
ORDER BY hour_start, meter_id;
~~~

Each result row represents one meter's incremental consumption in one hour. For daily totals, change the interval to one day; for calendar months, use INTERVAL '1 month' and check business time boundaries.

### 5.3. Never SUM Cumulative Counters Directly

Distinguish two kinds of data:

- **Delta:** incremental amount during an interval, e.g., 0.4 kWh over the past minute. Deltas can be summed.
- **Cumulative counter:** running total since device startup, e.g., 100.2, 100.7, 101.0 kWh. Never SUM these readings directly.

Summing cumulative counters produces 301.9 kWh, whereas the meter only increased from 100.2 to 101.0, an actual increase of 0.8 kWh. You must compute differences between readings, handle resets/rollovers, and only then sum the deltas.

SUM also is not always physically meaningful. Summing temperatures across multiple sensors rarely yields a useful business metric; use AVG, MIN, or MAX depending on the question.

## 6. AVG(): Arithmetic Mean

### 6.1. Group Average

AVG computes the arithmetic mean of numeric values in a group:

~~~sql
SELECT
    device,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY device
ORDER BY device;
~~~

For device s-17 with values 20, 22, 24, 27, 25, 23:

- Sum of values = 141.
- Sample count = 6.
- Average = 141 / 6 = 23.5 °C.

AVG fits gauges such as temperature, humidity, CPU utilization, or pressure when each sample carries equal analytical weight.

### 6.2. AVG Is an Alias of MEAN

In InfluxDB 3 Core SQL, AVG() is the average function and MEAN is an alias. Using AVG() keeps statements close to standard SQL; when reading legacy queries using MEAN(), remember both represent the same calculation in Core documentation.

### 6.3. Average Over All Samples vs. Average per Device Are Different Questions

Suppose:
- Device A sends 10 samples, averaging 100 ms.
- Device B sends 100 samples, averaging 200 ms.

The average across all 110 observations is:

\(\frac{10\times100 + 100\times200}{110}\approx190.91\;\text{ms}\)

Taking a simple average of the two device averages gives:

\(\frac{100+200}{2}=150\;\text{ms}\)

The two results differ because the first weights every sample equally, while the second weights every device equally. When you need the overall average across requests, compute over raw observations or take a count-weighted sum/count. Never take AVG of group AVGs when sample counts differ across groups.

### 6.4. AVG of a Gauge Is Not Automatically Time-Weighted

If a sensor sends 10 samples in one minute and then goes silent for 20 minutes, AVG over present samples still weights every sample equally. It does not assume the sensor held its last value during the 20-minute gap.

For irregularly sampled data, distinguish:
- Sample-weighted average across observations.
- Time-weighted average.
- Average after resampling into fixed time buckets.

Choose the calculation matching business intent; do not interpret sample AVG as a time-weighted average without performing time normalization.

## 7. MIN() and MAX(): Group Extremes

### 7.1. Minimum and Maximum Values

~~~sql
SELECT
    device,
    MIN(temperature_c) AS min_temperature_c,
    MAX(temperature_c) AS max_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY device
ORDER BY device;
~~~

MIN returns the smallest value; MAX returns the largest value in a group. They are useful for:
- Lowest/highest temperature in a shift.
- Peak CPU per host.
- Minimum pressure on a line.
- Maximum request latency in a window.
- Sensor values outside normal operating bounds.

MIN and MAX return only the extreme value. Do not assume the result includes the timestamp or raw record that produced the extreme. If you also need the timestamp, use selector/time-aware functions supported by Core SQL or a separate query to locate the matching record.

### 7.2. MIN/MAX Do Not Replace Percentiles

MAX is sensitive to a single outlier. P95/P99 describe the distribution tail by rank. If the goal is catching absolute spikes, MAX fits; if the goal is measuring typical worst-case user experience, percentiles are usually more appropriate.

Similarly, MIN does not show where most samples lie. A sensor with MIN 10 °C and MAX 90 °C might still have nearly all samples around 25 °C. Add AVG or distribution statistics to understand data shape.

### 7.3. Bucketed Extremes

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
    host,
    MIN(cpu_usage) AS cpu_min,
    AVG(cpu_usage) AS cpu_avg,
    MAX(cpu_usage) AS cpu_max
FROM host_metrics
WHERE time >= now() - INTERVAL '6 hours'
GROUP BY 1, host
ORDER BY bucket_start, host;
~~~

Each bucket returns three statistics showing low, average, and peak CPU. Keep host in GROUP BY so different machines are not merged together.

## 8. GROUP BY Tag: Grouping by Entity

### 8.1. Grouping by a Single Tag

~~~sql
SELECT
    site,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site
ORDER BY site;
~~~

Each site produces one result row. All devices at the same site contribute to the calculation. This answers the average across all observations at the site, not an unweighted mean across devices.

### 8.2. Grouping by Multiple Tags

~~~sql
SELECT
    site,
    device,
    MIN(temperature_c) AS min_temperature_c,
    MAX(temperature_c) AS max_temperature_c,
    AVG(temperature_c) AS avg_temperature_c,
    COUNT(*) AS point_count
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY site, device
ORDER BY site, device;
~~~

Each site-device pair forms its own group. Multi-tag GROUP BY is useful for aggregating by device within each plant, service within each region, or host within each environment.

### 8.3. Choosing the Right Tags in GROUP BY

| Question | Suitable GROUP BY |
| --- | --- |
| Plant-wide average | Do not group by device; optionally group by site |
| Average per individual sensor | device |
| Compare sensors within each site | site, device |
| Count requests per service | service |
| Count requests per service and status code | service, status_code |
| Average CPU per host | host |
| Average CPU per cluster | cluster |

Every tag added to GROUP BY makes results finer-grained and typically yields more groups. Keep only the tags needed for the question; never group by a unique request_id when you want service-level statistics.

### 8.4. GROUP BY and SELECT Columns

Key Core SQL rules:

- Standalone tag columns in SELECT must appear in GROUP BY.
- Fields inside AVG/SUM/MIN/MAX/COUNT are aggregated and do not need to appear in GROUP BY.
- Do not SELECT raw time alongside a per-device aggregate unless time is grouped or bucketed.
- You can group by selected expressions using ordinal position, e.g., GROUP BY 1.

Example grouping by tag and time bucket:

~~~sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS bucket_start,
    site,
    COUNT(*) AS sample_count,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '1 day'
GROUP BY 1, site
ORDER BY bucket_start, site;
~~~

## 9. Time-Based GROUP BY with DATE_BIN()

### 9.1. DATE_BIN() Creates Bucket Boundaries

In InfluxDB 3 Core SQL, use DATE_BIN() to place timestamps into time intervals. Syntax:

~~~sql
DATE_BIN(interval, timestamp_expression [, origin_timestamp])
~~~

Example:

~~~sql
DATE_BIN(INTERVAL '15 minutes', time)
~~~

The function returns the start timestamp of the 15-minute bucket containing the timestamp. For 08:18:18Z, the corresponding 15-minute bucket starts at 08:15:00Z.

**DATE_BIN() is the function to use in Core SQL examples for time downsampling.** Do not substitute TIME_BUCKET() from another SQL system's documentation; that is not the function name in the InfluxDB Core SQL examples covered here.

### 9.2. Aggregating Every 15 Minutes

~~~sql
SELECT
    DATE_BIN(INTERVAL '15 minutes', time) AS bucket_start,
    site,
    COUNT(*) AS sample_count,
    AVG(water_level) AS avg_water_level
FROM water_level
WHERE
    time >= TIMESTAMP '2026-12-07T00:00:00Z'
    AND time < TIMESTAMP '2026-12-08T00:00:00Z'
GROUP BY 1, site
ORDER BY bucket_start, site;
~~~

Each row represents one site in a 15-minute bucket. WHERE uses a half-open interval: inclusive of start and exclusive of end. This prevents adjacent queries from double-counting points lying exactly on the boundary.

### 9.3. Aligning Boundaries with origin_timestamp

By default DATE_BIN() aligns buckets to the Unix epoch. The origin_timestamp parameter lets you shift the anchor:

~~~sql
SELECT
    DATE_BIN(
        INTERVAL '1 hour',
        time,
        TIMESTAMP '1970-01-01T00:15:00Z'
    ) AS bucket_start,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY 1
ORDER BY bucket_start;
~~~

With origin 00:15Z, hourly bucket boundaries shift to the 15-minute mark. This is useful when production shifts, reporting cycles, or business schedules do not start on the hour.

The origin changes how buckets are partitioned without altering raw timestamps. When changing origin, inspect points near boundaries to verify they fall into the intended reporting period.

### 9.4. Days, Weeks, and Months

DATE_BIN supports multiple interval units, including nanosecond, microsecond, millisecond, second, minute, hour, day, week, month, and year.

Example daily energy total:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 day', time) AS day_start,
    meter_id,
    SUM(energy_delta_kwh) AS energy_kwh
FROM energy_intervals
WHERE time >= now() - INTERVAL '30 days'
GROUP BY 1, meter_id
ORDER BY day_start, meter_id;
~~~

Monthly production output:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 month', time) AS month_start,
    line_id,
    SUM(units_produced) AS total_units
FROM production_events
WHERE time >= now() - INTERVAL '1 year'
GROUP BY 1, line_id
ORDER BY month_start, line_id;
~~~

Use a month interval for calendar-month reporting; do not substitute a fixed 30 days. If business logic follows local days or shifts in a specific timezone, set the corresponding UTC origin and check calendar boundaries. Core SQL timestamps have nanosecond resolution and carry no timezone offset in the timestamp type; never mix local time with UTC without explicit conversion.

## 10. Combining Multiple Aggregates in One Query

### 10.1. Sensor: Count, Avg, Min, and Max

~~~sql
SELECT
    site,
    device,
    COUNT(*) AS sample_count,
    AVG(temperature_c) AS avg_temperature_c,
    MIN(temperature_c) AS min_temperature_c,
    MAX(temperature_c) AS max_temperature_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c IS NOT NULL
GROUP BY site, device
ORDER BY site, device;
~~~

A single query reports valid temperature sample count, average, and min/max range for each device. The IS NOT NULL predicate clarifies that sample_count counts only rows having temperature values.

### 10.2. API: Request Count and Latency

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
    service,
    COUNT(*) AS request_count,
    AVG(duration_ms) AS avg_latency_ms,
    MIN(duration_ms) AS min_latency_ms,
    MAX(duration_ms) AS max_latency_ms
FROM http_requests
WHERE
    time >= now() - INTERVAL '6 hours'
    AND duration_ms IS NOT NULL
GROUP BY 1, service
ORDER BY bucket_start, service;
~~~

Results show basic traffic and latency per service. AVG does not capture tail latency; if p95/p99 is required, use appropriate percentile functions or a separate distribution query. Never call MAX p99.

### 10.3. System: CPU per Host

~~~sql
SELECT
    DATE_BIN(INTERVAL '5 minutes', time) AS bucket_start,
    host,
    AVG(usage_system) AS avg_cpu_system,
    MAX(usage_system) AS peak_cpu_system,
    COUNT(*) AS sample_count
FROM cpu
WHERE
    time >= now() - INTERVAL '24 hours'
    AND usage_system IS NOT NULL
GROUP BY 1, host
ORDER BY bucket_start, host;
~~~

If one host has a lower sample_count than other hosts, comparing AVG can be unfair due to missing data. Always display count and check agents/collectors before concluding a host is lightly loaded.

### 10.4. Events: Counting Errors by Service and Status Code

~~~sql
SELECT
    service,
    status_code,
    COUNT(*) AS error_events
FROM api_events
WHERE
    time >= now() - INTERVAL '1 hour'
    AND status_code >= 500
GROUP BY service, status_code
ORDER BY service, status_code;
~~~

If status_code is a tag/string, comparisons must match the actual type, e.g., status_code = '500'. Check the schema with SHOW COLUMNS before picking comparison operators.

## 11. NULL, Numeric Types, and Business Semantics

### 11.1. NULL Is Not Zero

NULL means no known value or not applicable. It differs from 0:

- temperature_c = 0 is a valid measurement.
- temperature_c = NULL means no temperature value on that row.
- energy_delta_kwh = 0 may mean the meter measured zero consumption.
- energy_delta_kwh = NULL may mean no sample or unreadable meter.

Never replace NULL with 0 just to remove gaps in a dashboard. Doing so drags AVG down, alters SUM, and creates false signals.

### 11.2. Filter NULL Explicitly When Needed

~~~sql
SELECT
    AVG(temperature_c) AS avg_temperature_c,
    MIN(temperature_c) AS min_temperature_c,
    MAX(temperature_c) AS max_temperature_c
FROM sensor_readings
WHERE
    time >= now() - INTERVAL '1 hour'
    AND temperature_c IS NOT NULL;
~~~

Filtering before aggregation defines the input observation set clearly. For COUNT in Core documentation, keep in mind the note on NULLs in the COUNT section and verify behavior on your deployed version.

### 11.3. Deliberate Casting

If a numeric column needs conversion to another type, use CAST or SQL cast syntax:

~~~sql
SELECT
    AVG(temperature_raw::DOUBLE) AS avg_temperature
FROM sensor_readings
WHERE time >= now() - INTERVAL '1 hour';
~~~

Cast only when you know source data is convertible. Non-numeric strings or values exceeding the target type's range can cause errors or data loss. Do not cast all integers to FLOAT if exact precision for large counters is needed; FLOAT/DOUBLE have finite precision limits.

### 11.4. Units Must Match Before Summing or Comparing

Never add Celsius to Fahrenheit, milliseconds to microseconds, or bytes to kilobytes without converting first. One column should maintain consistent semantics and units.

| Field | Usually Appropriate Operations | What to Avoid |
| --- | --- | --- |
| temperature_c | AVG, MIN, MAX | SUMming temperatures as consumption |
| cpu_usage_pct | AVG, MIN, MAX | Unweighted AVG across groups with different sample counts |
| energy_delta_kwh | SUM | SUMming cumulative counters |
| request_count_delta | SUM | Double-counting the same event |
| duration_ms | AVG, MIN, MAX, COUNT | Using MAX as p95 |
| event rows | COUNT(*) | Confusing row count with unique user count |

## 12. GROUP BY Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Column not in GROUP BY error | SELECT contains an ungrouped, non-aggregated tag | Add tag to GROUP BY or remove from SELECT |
| One row for entire site instead of per device | Grouped only by site | Add device if per-device breakdown is needed |
| Too many result rows | Grouped by high-cardinality tag like request_id | Group by appropriate service/host/site |
| Shifted time bucket results | DATE_BIN defaults to epoch anchor | Check origin_timestamp |
| Under-counted events | WHERE misfiltered field/tag or time range | Check schema and time boundaries |
| Unexpected COUNT | NULL handling not specified | Filter IS NOT NULL when counting rows with values |
| SUM too large | Summing cumulative counter or duplicate points | Check field semantics and duplicates |
| Overall AVG skewed | Taking unweighted average of group AVGs | Compute over raw rows or use count-weighted sum/count |
| Unusually high MAX | Single spike or bad reading | Inspect raw points and emitter source |
| Unexpected MIN of 0 | NULL replaced by 0 or source emitted 0 | Check ingest and fill policy |
| Slow query | Wide time range, late filtering, too many groups | Bound time range and minimize grouping keys |

## 13. Optimizing Aggregate Queries

### 13.1. Filter by Time First

Always specify an appropriate time range:

~~~sql
WHERE time >= now() - INTERVAL '24 hours'
  AND time < now()
~~~

Clear time bounds ensure the query reads only the needed range and avoids mixing unrelated historical data. For daily/shift reports, prefer explicit start and end timestamps over pulling a broad range and filtering in the application.

### 13.2. Filter by Measurement and Tag

Query only needed tables and filter service/site/host/device when targeting a specific group. Do not group by every tag simply because it exists in the schema.

### 13.3. Select Only Needed Columns

Do not use SELECT * when you only need three aggregates. Choosing only needed expressions and tags keeps outputs compact, lowers transfer size, and clarifies query intent.

### 13.4. Pick a Balanced DATE_BIN Interval

1-second buckets over 30 days can produce huge row counts; 1-hour buckets can hide short spikes. Pick intervals matching chart resolution and operational goals.

### 13.5. Never Trade Correctness for Display Speed

- Use AVG for typical levels and MAX to retain peaks.
- Use SUM for deltas/increments.
- Use COUNT to inspect sample sizes.
- Show sample_count alongside AVG/MAX when data may have gaps.
- Retain appropriate raw data when investigating brief incidents.

## 14. Practice Exercises with Answers

**Exercise 1 — Counting Points.** To count rows in sensor_readings over one hour, which function do you use?

**Answer:** COUNT(*) with WHERE time >= now() - INTERVAL '1 hour'. To break down by device, add device to SELECT and GROUP BY device.

**Exercise 2 — Counting Rows with Temperature.** How do you count rows where temperature_c is not NULL?

**Answer:** Filter temperature_c IS NOT NULL in WHERE and then use COUNT(*). This explicitly defines the counted row set.

**Exercise 3 — Total Energy.** Deltas are 0.4, 0.5, and 0.3 kWh. What does SUM return?

**Answer:** 1.2 kWh. Because these are incremental amounts, summing the deltas is meaningful.

**Exercise 4 — Cumulative Counters.** Meter readings are 100.2, 100.7, and 101.0 kWh. Should you SUM them directly?

**Answer:** No. These are cumulative readings. The difference between end and start is 0.8 kWh assuming no reset/rollover; compute deltas first and then aggregate.

**Exercise 5 — Device AVG.** Device A has 10 samples averaging 100 ms; B has 100 samples averaging 200 ms. What is the average across all 110 samples?

**Answer:** (10 × 100 + 100 × 200) / 110 ≈ 190.91 ms. The unweighted average 150 ms of the two AVGs answers a different question.

**Exercise 6 — Extremes.** To find the lowest and highest CPU per host every 5 minutes, which functions and grouping do you need?

**Answer:** MIN(cpu_usage), MAX(cpu_usage), DATE_BIN(INTERVAL '5 minutes', time), GROUP BY bucket and host.

**Exercise 7 — Wrong GROUP BY.** SELECT site, device, AVG(temp) with only GROUP BY site. Where is the error?

**Answer:** device is selected standalone without being in GROUP BY or aggregated. Add device to GROUP BY or remove it from SELECT.

**Exercise 8 — Time Bucket.** To count requests every 15 minutes per service, which time expression do you use?

**Answer:** DATE_BIN(INTERVAL '15 minutes', time) AS bucket_start, then GROUP BY 1, service.

**Exercise 9 — AVG or MAX.** You need to see typical CPU and spikes in each bucket. Which should you pick?

**Answer:** Compute both AVG and MAX. AVG describes the sample average; MAX captures the highest value, though it does not replace percentiles.

**Exercise 10 — NULL.** A row has NULL temperature_c. Should it be treated as 0 °C when averaging?

**Answer:** No, unless business rules confirm NULL means 0. Normally NULL indicates a missing value; filter IS NOT NULL when computing averages on present readings.

## 15. Pre-Dashboard Query Checklist

| Item | Verification Question | Pass Criterion |
| --- | --- | --- |
| Table | Selected the right measurement/table? | Matches data source |
| Time range | Start/end bounds clear? | No missed or double-counted boundaries |
| COUNT | Counting rows or field values? | Counting unit clearly defined |
| NULL | How is NULL handled? | Never silently treated as 0 |
| SUM | Is field a delta or cumulative counter? | Never summing cumulative counters |
| AVG | Are samples weighted equally or by time? | Matches statistical question |
| MIN/MAX | Is the extreme's timestamp needed? | If so, use an appropriate selector query |
| GROUP BY | Are all standalone SELECT columns grouped? | No grouping errors |
| DATE_BIN | Do bucket and origin match calendar? | Accurate time boundaries |
| Units | Do fields share units? | No cross-unit addition/comparison |
| Cardinality | Grouping by per-event unique tags? | Reasonable group count |
| Validation | Cross-checked against a few raw rows? | Aggregates can be explained |

## 16. Version Scope and Query Languages

This lesson uses InfluxDB 3 Core SQL:

- Measurements are queried as tables.
- Tags, fields, and time appear as columns.
- Core's SQL engine is based on DataFusion and Arrow.
- AVG has alias MEAN in Core SQL documentation.
- DATE_BIN() groups timestamps into time bins.
- COUNT, SUM, AVG, MIN, and MAX are documented aggregate functions in Core.

Do not confuse with other generations:

| Product | Primary Query Language | Notes |
| --- | --- | --- |
| InfluxDB OSS 1.x | InfluxQL | Has GROUP BY time() syntax and dedicated MEAN/SUM/COUNT functions |
| InfluxDB OSS 2.x | Flux | InfluxQL available via v1 compatibility API and DBRP mapping |
| InfluxDB 3 Core | SQL and InfluxQL | Examples here use native SQL; does not run Flux queries like OSS 2.x |

When migrating queries from InfluxQL to SQL, update time-grouping syntax, function names, field/tag references, and API semantics. Never simply swap MEAN for AVG and assume the rest of the query works identically.

## 17. Official Reference Documentation

1. [InfluxDB 3 Core — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/) — using aggregates and GROUP BY.
2. [InfluxDB 3 Core — SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/) — COUNT, AVG/MEAN, SUM, MIN, and MAX.
3. [InfluxDB 3 Core — GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/sql/group-by/) — grouping by tag, expression, and ordinal.
4. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — DATE_BIN and intervals.
5. [InfluxDB 3 Core — SQL data types](https://docs.influxdata.com/influxdb3/core/reference/sql/data-types/) — numeric, timestamp, string, and Arrow types.
6. [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/) — SQL query syntax and schema exploration.

> **Aggregation principles:** COUNT determines row/observation counts; SUM adds incremental quantities; AVG describes the sample mean; MIN and MAX retain extremes; GROUP BY defines each group; DATE_BIN creates time buckets. Before trusting results, check time range, NULLs, numeric types, units, and field semantics.
