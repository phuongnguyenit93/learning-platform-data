# Continuous Queries and RESAMPLE in InfluxDB 1.x

> **Chapter:** Scheduled Aggregation  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Creating and operating Continuous Queries (CQs) using InfluxQL in InfluxDB OSS 1.x; understanding default schedules, data windows, RESAMPLE EVERY/FOR, handling late-arriving data, preserving tags on output, and combining CQs with retention policies for downsampling. This lesson does not cover InfluxDB 2.x Flux Tasks or InfluxDB 3 scheduled queries.

## 1. What Is a Continuous Query?

A **Continuous Query (CQ)** is an InfluxQL query automatically executed periodically by InfluxDB OSS 1.x over real-time data. Query results are written to a destination measurement via the `INTO` clause.

CQs are commonly used to:

- Downsample high-resolution metrics into minute, hourly, or daily data.
- Precompute common statistics such as mean, min, max, sum, and count.
- Reduce dashboard query cost by reading pre-aggregated data.
- Move data from a short-term retention policy to a long-term retention policy.
- Build an aggregated data layer for reporting and trend analysis.

For example, Telegraf writes CPU metrics every 10 seconds. A CQ can compute the average CPU over each 5-minute window and write the results to another measurement. Long-term dashboards then only read 5-minute points instead of thousands of 10-second points.

CQs are a feature of InfluxQL in the InfluxDB 1.x line. The `RESAMPLE` syntax is an extension to the CQ creation statement that decouples **execution frequency** from **the length of the recomputed data window**.

After this lesson, learners can:

- Explain how a CQ runs automatically and stores results.
- Write a basic CQ with `SELECT`, aggregate functions, `INTO`, and `GROUP BY time()`.
- Understand default execution schedules and time windows.
- Use `RESAMPLE EVERY` to change the execution period.
- Use `RESAMPLE FOR` to recompute recent time intervals.
- Combine `EVERY` and `FOR` to handle late-arriving data.
- Distinguish basic CQs from CQs using `fill()`.
- Preserve tags in the destination measurement and choose the target retention policy.
- Backfill older data using a `SELECT INTO` query with an explicit time range.
- Inspect, drop, replace, and monitor CQs in InfluxDB OSS 1.x.

## 2. Structure of a Basic CQ

### 2.1. Syntax

Basic structure:

~~~sql
CREATE CONTINUOUS QUERY <cq_name> ON <database_name>
BEGIN
    SELECT <function[s]>
    INTO <destination_measurement>
    FROM <source_measurement>
    [WHERE <tag_or_field_filters>]
    GROUP BY time(<interval>)[, <tag_key[s]>]
END
~~~

A basic CQ requires three core components in its inner query:

1. One or more aggregate functions.
2. An `INTO` clause to write results.
3. `GROUP BY time()` to partition data into time intervals.

Example:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m" ON "telemetry"
BEGIN
    SELECT
        mean("usage_idle") AS "mean_usage_idle"
    INTO "cpu_5m"
    FROM "cpu"
    GROUP BY time(5m)
END
~~~

The `cq_cpu_5m` CQ calculates the mean of `usage_idle` across each 5-minute bucket and writes the results into measurement `cpu_5m` in database `telemetry`.

### 2.2. Role of Each Component

| Component | Meaning |
| --- | --- |
| `cq_cpu_5m` | CQ name, used for management |
| `ON "telemetry"` | Database owning the CQ and default query context |
| `mean("usage_idle")` | Aggregate function over source data |
| `AS "mean_usage_idle"` | Field name in the output |
| `INTO "cpu_5m"` | Destination measurement receiving aggregated data |
| `FROM "cpu"` | Source measurement |
| `GROUP BY time(5m)` | Partition data into 5-minute buckets |

A CQ is created once and continues running automatically on schedule. Operators do not need to resubmit the `SELECT` statement every 5 minutes.

### 2.3. CQs Do Not Need WHERE time

Unlike manually executed InfluxQL queries, a basic CQ does not need `WHERE time >= ...` or `WHERE time > ...`.

When the CQ executes, InfluxDB automatically generates the time range based on the schedule and interval. Any user-specified time range in the CQ's `WHERE` clause is ignored by the system.

You can use `WHERE` to filter tags or fields, for example:

~~~sql
CREATE CONTINUOUS QUERY "cq_edge_cpu_5m" ON "telemetry"
BEGIN
    SELECT mean("usage_idle") AS "mean_usage_idle"
    INTO "cpu_5m"
    FROM "cpu"
    WHERE "environment" = 'production'
    GROUP BY time(5m), *
END
~~~

The condition `environment = 'production'` remains meaningful. Do not add a time predicate expecting to bound the CQ window; use `RESAMPLE FOR` to control the window or use a manual query to backfill.

## 3. Default Schedule and Time Windows

### 3.1. GROUP BY time Determines the Basic CQ Schedule

If a CQ does not have `RESAMPLE`, InfluxDB runs the CQ at the same interval as `GROUP BY time()`.

| GROUP BY | Basic Execution Schedule |
| --- | --- |
| `time(1m)` | Every minute |
| `time(5m)` | Every 5 minutes |
| `time(30m)` | Every 30 minutes |
| `time(1h)` | Every hour |
| `time(1d)` | Every day |

The CQ runs at InfluxDB's pre-aligned time boundaries using the server's current time. This is not an arbitrary cron schedule based on days of the week or business hours.

For example, `GROUP BY time(1h)` causes the CQ to run at the top of each hour. If the execution mark is 09:00, the CQ computes the data range for the hour that just ended.

### 3.2. The Data Window Precedes the Execution Time

For a basic CQ with `GROUP BY time(1h)`, at 09:00 InfluxDB queries the range:

~~~text
time >= 08:00:00
time <  09:00:00
~~~

The result is written with the timestamp at the start of the bucket, i.e., 08:00. The output timestamp is not the time the CQ finished at 09:00.

Example:

| Execution Time | Computed Window | Output Point Timestamp |
| --- | --- | --- |
| 09:00 | [08:00, 09:00) | 08:00 |
| 10:00 | [09:00, 10:00) | 09:00 |
| 11:00 | [10:00, 11:00) | 10:00 |

Using a half-open interval `[start, stop)` prevents consecutive buckets from double-counting a point falling exactly on the boundary.

### 3.3. CQs Only Process Real-Time Data

CQs operate around `now()` and intervals relative to the current schedule. Creating a CQ does not automatically scan the entire history.

For example, creating a CQ today with `GROUP BY time(1h)` does not make InfluxDB automatically re-aggregate data from last month. The CQ only starts processing time windows as its schedule fires.

For older data, you must run a separate backfill query with an explicit time range. Do not confuse creating a CQ with migrating or recomputing all historical data.

### 3.4. Offsets in GROUP BY time

You can add an offset to `time()` to shift bucket boundaries and execution times:

~~~sql
CREATE CONTINUOUS QUERY "cq_shifted_hour" ON "telemetry"
BEGIN
    SELECT mean("temperature_c") AS "mean_temperature_c"
    INTO "temperature_hourly"
    FROM "sensor_readings"
    GROUP BY time(1h, 15m)
END
~~~

This CQ runs on a one-hour period but shifts the default boundary forward by 15 minutes. For example, the schedule may run at 08:15 and compute the 07:15–08:15 window.

An offset is not a timezone name and does not replace server time configuration. If reports require local-time boundaries, test the actual bucket timestamps and align UTC/local-time interpretation between data sources and dashboards.

## 4. RESAMPLE: Decoupling Execution Schedule and Computation Window

### 4.1. Advanced Syntax

Advanced CQ syntax:

~~~sql
CREATE CONTINUOUS QUERY <cq_name> ON <database_name>
RESAMPLE EVERY <interval> FOR <interval>
BEGIN
    <cq_query>
END
~~~

Where:

- `EVERY` specifies the interval between CQ executions.
- `FOR` specifies the length of the data window queried on each execution.
- You can specify `EVERY` alone, `FOR` alone, or both.
- If `RESAMPLE` is present, at least one of the two clauses must be specified.

`RESAMPLE` is not a standalone query statement and does not replace `GROUP BY time()`. It adjusts the execution schedule and the data range recomputed by the CQ.

### 4.2. Distinguishing Three Time Intervals

A CQ can involve three distinct intervals:

| Interval | Where Declared | Role |
| --- | --- | --- |
| Bucket interval | `GROUP BY time(5m)` | Resolution of aggregated results |
| Execution interval | `RESAMPLE EVERY 1m` | How often the CQ runs |
| Lookback interval | `RESAMPLE FOR 10m` | Range of data the CQ re-reads each run |

Example:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_resample" ON "telemetry"
RESAMPLE EVERY 1m FOR 10m
BEGIN
    SELECT mean("usage_idle") AS "mean_usage_idle"
    INTO "cpu_5m"
    FROM "cpu"
    GROUP BY time(5m), *
END
~~~

The CQ runs every minute, each time re-reading the last 10 minutes and aggregating into 5-minute buckets. Because the 10-minute window is longer than the 1-minute execution interval, multiple buckets may be recomputed on consecutive runs.

### 4.3. EVERY Controls Schedule, Not Resolution

`EVERY 1m` does not mean results are aggregated per minute. Output resolution is still determined by `GROUP BY time()`.

Example:

~~~sql
RESAMPLE EVERY 30m
...
GROUP BY time(1h)
~~~

The CQ runs once every 30 minutes, yet results remain aggregated in one-hour buckets. During an ongoing hour, the same bucket may be recomputed multiple times with newer sets of points.

### 4.4. FOR Controls the Re-Read Range

`FOR 90m` means each CQ run queries data from the last 90 minutes relative to the execution's `now()`.

For example, at 10:00, the queried window is:

~~~text
time >= 08:30
time <  10:00
~~~

With `GROUP BY time(30m)`, the CQ may write three buckets: 08:30, 09:00, and 09:30. The next run will have a shifted window and may rewrite some buckets that appeared in the previous run.

### 4.5. Default Values When Only One Clause Is Specified

- If only `EVERY` is specified, the CQ runs on the `EVERY` schedule; the default data range must still be wide enough not to skip buckets between runs.
- If only `FOR` is specified, the CQ runs on the `GROUP BY time()` interval and re-reads the `FOR` range.
- If `RESAMPLE` is omitted, the CQ uses the basic schedule and window based on `GROUP BY time()`.

When `EVERY` is larger than the `GROUP BY time()` interval, the default window expands to match `EVERY` so no data interval is missed between two runs. When you need exact control over lookback length, specify `FOR` explicitly instead of relying on defaults.

## 5. RESAMPLE EVERY: Running More Frequently

### 5.1. Example Where EVERY Is Shorter Than the Bucket Interval

Suppose a source continuously writes passenger counts and you want an hourly mean. The following CQ runs every 30 minutes:

~~~sql
CREATE CONTINUOUS QUERY "cq_passengers_hourly" ON "transportation"
RESAMPLE EVERY 30m
BEGIN
    SELECT mean("passengers") AS "mean_passengers"
    INTO "average_passengers"
    FROM "bus_data"
    GROUP BY time(1h)
END
~~~

At 08:00, the CQ processes the 07:00–08:00 bucket. At 08:30, the CQ runs again and processes the current 08:00–09:00 hour bucket using points available up to the run time. At 09:00, the CQ processes the 08:00–09:00 bucket again.

Thus, the 08:00 bucket can be written twice:
- First as a provisional result from points available up to 08:30.
- Next as a recomputed result with points available up to 09:00.

In InfluxDB 1.x, duplicate writes with the same measurement, tag set, and timestamp merge their field sets; duplicate field keys are overwritten by the newer write. This mechanism enables CQs to update the aggregate of an open bucket.

### 5.2. When to Use EVERY Shorter Than GROUP BY

Use this when dashboards need updates more frequently than the aggregation resolution:

- An hourly dashboard needs updates every 15 minutes.
- Sensor data arrives in batches and requires a provisional hourly average.
- An in-progress window must be refreshed before closing.

Do not set `EVERY` too small if each run must scan and aggregate a large volume of data. The CQ can consume excessive CPU and I/O and rewrite the same bucket many times.

### 5.3. EVERY Larger Than GROUP BY

If `GROUP BY time(5m)` is paired with `EVERY 10m`, the CQ runs every 10 minutes and the default window covers the last 10 minutes to avoid skipping data between executions.

For example, each run may produce two 5-minute buckets. Therefore, having `EVERY` larger than the bucket interval does not mean the system produces only one point per run.

If you want explicit control over lookback and accept overlapping recomputation, declare `FOR` and verify by querying results in a test environment.

## 6. RESAMPLE FOR: Recomputing Late-Arriving Data

### 6.1. Why Is FOR Needed?

In production systems, points may arrive late because:
- Telegraf loses connectivity and resends a batch.
- A gateway buffers data and flushes after network recovery.
- An application retries writes.
- A source sends historical data after offline processing.
- An ingest queue experiences lag.

A basic CQ only processes the most recently completed window. If a point arrives after the CQ has run, it may be omitted from the written aggregate. `FOR` allows the CQ to re-read a recent time range on subsequent runs.

### 6.2. Example Recomputing 90 Minutes

~~~sql
CREATE CONTINUOUS QUERY "cq_passengers_resampled" ON "transportation"
RESAMPLE EVERY 1h FOR 90m
BEGIN
    SELECT mean("passengers") AS "mean_passengers"
    INTO "average_passengers"
    FROM "bus_data"
    GROUP BY time(30m)
END
~~~

The CQ runs every hour, but each run re-reads the last 90 minutes. Since the bucket size is 30 minutes, a single run may recompute three buckets. Buckets in the overlapping region are rewritten with the updated result.

Example:
- At 08:00: reads 06:30–08:00, writes buckets 06:30, 07:00, and 07:30.
- At 09:00: reads 07:30–09:00, rewrites 07:30 and writes 08:00 and 08:30.

Bucket 07:30 is recomputed because it lies in both windows. If late points for that interval arrive before the 09:00 run, the result is updated.

### 6.3. Choosing FOR Based on Ingest Latency

There is no single optimal `FOR` for all systems. Measure:
- Normal latency from source to InfluxDB.
- Maximum latency during network outages or retries.
- CQ execution period.
- `GROUP BY time()` bucket size.
- Number of series and points within the lookback.

If 99.9% of data arrives within 3 minutes, `FOR 10m` may be a reasonable starting point for testing. If gateways can go offline for hours, a 10-minute `FOR` cannot compensate for data arriving past that window.

A longer `FOR` increases the chance of catching late data, but each CQ run must read and aggregate more data.

### 6.4. FOR Duration Constraints

InfluxDB requires `FOR` to be greater than or equal to:
- The `GROUP BY time()` interval.
- The `EVERY` interval, if specified.

If `FOR` is shorter than either interval, the CQ is rejected with an error stating `FOR duration must be >= GROUP BY time duration`.

Invalid example:

~~~sql
CREATE CONTINUOUS QUERY "cq_invalid_window" ON "telemetry"
RESAMPLE EVERY 10m FOR 5m
BEGIN
    SELECT mean("usage_idle") INTO "cpu_5m"
    FROM "cpu"
    GROUP BY time(5m)
END
~~~

In this example, `FOR` 5m is smaller than `EVERY` 10m, so it cannot cover the interval between two executions. Fix it to `FOR 10m` or longer.

### 6.5. FOR Is Not an Infinite Backfill Mechanism

`FOR 90m` only re-reads the last 90 minutes on each run. A point arriving 4 hours late falls outside that window and will not be automatically recomputed by the CQ.

For data arriving past the lookback, run a manual backfill query with an explicit time range. Do not increase `FOR` to multiple days just to cover a one-time historical import if that forces the production CQ to scan huge volumes continuously.

## 7. Combining EVERY and FOR to Update Aggregates

### 7.1. Overlapping Window Model

Suppose:
- `GROUP BY time(5m)`.
- `EVERY 1m`.
- `FOR 15m`.

Once per minute, the CQ runs and re-reads the last 15 minutes. Each run can recompute three 5-minute buckets. A single bucket can appear across multiple consecutive executions.

~~~text
Execution time:  10:00       10:01       10:02       10:03
Lookback:       [09:45-10:00]
                             [09:46-10:01]
                                         [09:47-10:02]
                                                     [09:48-10:03]

5m Bucket:       09:45  09:50  09:55  10:00 ...
                 <---- overlapping buckets recomputed ---->
~~~

This mechanism is useful when data arrives late within a bounded horizon. When new points arrive inside the lookback, the next run can recompute the corresponding aggregate.

### 7.2. Choosing an Intentional Overlap

An initial design approach:
- `EVERY`: how often dashboards need updates.
- `GROUP BY time()`: resolution of stored aggregates.
- `FOR`: data lateness to absorb plus a safety margin.

For example, if dashboards need 1-minute updates, buckets are 5 minutes, and up to 10 minutes of late data must be tolerated, you can test `EVERY 1m FOR 15m`. Benchmark against actual cardinality and write rates.

### 7.3. Duplicate Writes and Idempotency Impact

Overlapping runs rewrite the same bucket timestamp and tag set. InfluxDB 1.x handles duplicate points by merging field sets and overwriting fields with matching keys. Thus, the CQ can update the aggregate of an unsettled bucket.

For predictable results:
- Use the same measurement and field names for the same aggregate type.
- Keep the tag set consistent.
- Avoid having two different CQs write the same field to the same destination series/time.
- Do not use the CQ output as a target for manual writes with inconsistent semantics.
- Monitor whether repeated runs cause excessive write amplification.

If two CQs write the same field to the same destination point using different formulas, the result depends on write order. Separate measurements/fields or assign a single CQ per aggregate.

## 8. fill() and Buckets Without Data

### 8.1. Basic CQs Do Not Support fill

In a basic CQ, if no points fall into a time interval, the CQ writes no result for that interval. `fill()` in a basic CQ query is ignored.

Example:

~~~sql
CREATE CONTINUOUS QUERY "cq_basic_fill_ignored" ON "telemetry"
BEGIN
    SELECT mean("temperature_c") INTO "temperature_hourly"
    FROM "sensor_readings"
    GROUP BY time(1h) fill(0)
END
~~~

Do not rely on `fill(0)` in a basic CQ to create a zero-valued row for an hour without data.

### 8.2. Using FOR to Extend Range for fill()

An advanced CQ can combine `FOR` with `fill()`:

~~~sql
CREATE CONTINUOUS QUERY "cq_hourly_fill" ON "telemetry"
RESAMPLE FOR 2h
BEGIN
    SELECT mean("passengers") AS "mean_passengers"
    INTO "average_passengers"
    FROM "bus_data"
    GROUP BY time(1h) fill(0)
END
~~~

Each time the CQ runs at the `GROUP BY time(1h)` interval and re-reads the last 2 hours, if at least one point exists anywhere in the `FOR` range, `fill(0)` can emit results for empty buckets within that range.

If there are no points at all across the entire `FOR` range, the CQ writes no points to the destination measurement. Thus, `fill()` does not guarantee a continuous time series when a source goes completely silent.

### 8.3. Limitations of fill(previous)

`fill(previous)` uses the previous value within the query range to fill missing buckets. If the prior value lies outside the time range queried by the CQ, it cannot be used to fill.

Do not treat `fill(previous)` as infinite state retention. For disconnected devices, the previous value may be stale; factor data age and collector health into display/alerting rules.

### 8.4. Choosing Fill Values by Semantics

| Data Type | Gap Handling |
| --- | --- |
| Event count | Can use 0 if the source is known to be active and zero events occurred |
| Gauge such as temperature | Consider NULL/no point; do not automatically substitute 0 |
| Device state | `fill(previous)` only if the prior state remains valid |
| Per-bucket incremental counter | Do not fill 0 blindly if collector activity is unknown |
| Uptime metric | Must distinguish 0% uptime from no observations |

The fill value is a business rule. Do not use `fill(0)` merely to draw a continuous chart line, as it can turn missing data into fabricated zero measurements.

## 9. Preserving Tags When Writing CQ Output

### 9.1. Default INTO Can Convert Tags into Fields

A regular `INTO` query turns tags from the source measurement into fields in the destination measurement if those tags are not part of the grouping key.

CQ example:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_without_tags" ON "telemetry"
BEGIN
    SELECT mean("usage_idle") INTO "cpu_hourly"
    FROM "cpu"
    GROUP BY time(1h)
END
~~~

Without grouping by tags, results may combine multiple hosts and lose `host` as a tag in the destination. This destroys the ability to filter or group by tag in the aggregated tier.

### 9.2. Using GROUP BY * to Preserve Tags

To preserve source tags in the destination, add `*` to `GROUP BY`:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_hourly" ON "telemetry"
BEGIN
    SELECT
        mean("usage_idle") AS "mean_usage_idle",
        max("usage_idle") AS "max_usage_idle"
    INTO "cpu_hourly"
    FROM "cpu"
    GROUP BY time(1h), *
END
~~~

`GROUP BY time(1h), *` preserves tags in each aggregation group, such as host, region, and environment. Each tag combination receives its own aggregate.

If you only want to keep specific tags, list the specific tag keys after `time()`:

~~~sql
GROUP BY time(1h), "host", "region"
~~~

Select only the tags truly needed at the destination to avoid creating unnecessary series.

### 9.3. Verifying Destination After Creating a CQ

After the CQ runs:
- Use `SHOW MEASUREMENTS` to confirm the destination measurement exists.
- Use `SHOW FIELD KEYS FROM "cpu_hourly"` to check output fields.
- Use `SHOW TAG KEYS FROM "cpu_hourly"` to check tag keys.
- Query a known time range to compare group counts against the source.

Do not just verify that the measurement exists. Confirm that key tags remain tags and were not converted into fields.

## 10. Downsampling Across Retention Policies

### 10.1. Separating Raw and Aggregates

In InfluxDB 1.x, a database can have multiple retention policies (RPs). You can keep raw data in a short-term RP and aggregates in a long-term RP.

Example:

~~~sql
CREATE DATABASE "telemetry";

CREATE RETENTION POLICY "raw_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
DEFAULT;

CREATE RETENTION POLICY "rollup_1y"
ON "telemetry"
DURATION 365d
REPLICATION 1;
~~~

`raw_30d` retains detailed data for 30 days and is the default RP. `rollup_1y` retains aggregated data for 365 days.

In single-node OSS, the replication factor is typically 1. For an InfluxDB Enterprise cluster, set replication according to the cluster architecture.

### 10.2. CQ Writing to a Longer Retention Policy

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m_to_rollup" ON "telemetry"
BEGIN
    SELECT
        mean("usage_idle") AS "mean_usage_idle",
        min("usage_idle") AS "min_usage_idle",
        max("usage_idle") AS "max_usage_idle"
    INTO "telemetry"."rollup_1y"."cpu_5m"
    FROM "raw_30d"."cpu"
    GROUP BY time(5m), *
END
~~~

The destination is fully qualified in the form:

~~~text
"database"."retention_policy"."measurement"
~~~

If the destination is not in the default RP, you must explicitly specify the database and RP in `INTO`. The CQ is declared on the source database; the destination retention policy governs how long results are kept.

### 10.3. Combining RESAMPLE with Raw Retention

If data arrives late, you can use a CQ with lookback to recompute aggregates in the long-term RP:

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m_resample" ON "telemetry"
RESAMPLE EVERY 1m FOR 15m
BEGIN
    SELECT
        mean("usage_idle") AS "mean_usage_idle",
        count("usage_idle") AS "sample_count"
    INTO "telemetry"."rollup_1y"."cpu_5m"
    FROM "raw_30d"."cpu"
    GROUP BY time(5m), *
END
~~~

The CQ runs every minute, re-reads the last 15 minutes, aggregates by 5 minutes, and writes to the one-year RP. `sample_count` helps dashboards detect under-sampled buckets rather than looking at the mean alone.

### 10.4. Raw Retention Must Be Long Enough for Latency and Backfill

A CQ can only recompute data that still exists in the source RP and falls inside the `FOR` window. If the raw RP drops data before the CQ processes it, the aggregate cannot be regenerated from that source.

Ensure:
- Raw retention is longer than lookback and expected ingest latency.
- The CQ is not paused longer than the raw data lifetime.
- Backfills have a dedicated procedure.
- The destination RP retains results long enough for reporting.

A CQ does not guarantee complete aggregated data simply because it was created successfully.

## 11. Backfilling Historical Data

### 11.1. Why Backfill Separately?

CQs only run on time windows around `now()`. When you create a CQ today, InfluxDB does not automatically recompute prior months.

To backfill, run a regular InfluxQL `SELECT ... INTO ...` query with an explicit time range:

~~~sql
SELECT
    mean("usage_idle") AS "mean_usage_idle",
    min("usage_idle") AS "min_usage_idle",
    max("usage_idle") AS "max_usage_idle"
INTO "telemetry"."rollup_1y"."cpu_5m"
FROM "telemetry"."raw_30d"."cpu"
WHERE
    time >= '2026-11-01T00:00:00Z'
    AND time < '2026-11-02T00:00:00Z'
GROUP BY time(5m), *
~~~

This query computes one historical day and writes results into the same destination measurement used by the CQ.

### 11.2. Splitting Backfills into Small Intervals

Do not backfill the entire history in a single massive query if the database has many series or large point volumes.

Recommended approach:
1. Choose a small time range, such as one hour or one day.
2. Execute the backfill query.
3. Verify point counts and aggregate values.
4. Proceed to the next interval.
5. Avoid running backfill and real-time CQ concurrently on the same buckets unless necessary.
6. After backfilling, verify that the CQ continues updating recent buckets.

### 11.3. Backfill and CQ Can Overwrite Each Other

If a backfill and a CQ write the same field to the same measurement, tag set, and timestamp, the later write overwrites the existing field. Use the exact same formula, aliases, and grouping rules so results remain consistent.

If the formula changes, consider a versioned destination measurement, e.g., `cpu_5m_v2`, and switch consumers after reconciliation.

## 12. Choosing Aggregate Functions and Designing Output Fields

### 12.1. Choosing Aggregates Based on the Question

| Function | Meaning | Use Case |
| --- | --- | --- |
| `mean()` | Average of values | CPU, temperature, latency |
| `min()` | Minimum value | Low temperature, minimum latency |
| `max()` | Maximum value | Peak CPU, high pressure |
| `sum()` | Sum of values | Incremental counts, bytes per bucket |
| `count()` | Count of non-NULL values | Checking sample density |
| `last()` | Last value in group | End-of-period state/gauge when semantics fit |
| `median()` | Median | Distributions with outliers, if cost is acceptable |

Do not apply `sum()` to an absolute cumulative counter without computing the delta first. The sum of counter snapshots is not the total generated volume.

### 12.2. Keeping count Alongside mean

Storing only the mean loses information about how many samples were in the bucket. Two buckets both having a mean of 50—one with 60 samples and one with 2 samples—do not have the same reliability.

A CQ can store multiple aggregates:

~~~sql
SELECT
    mean("temperature_c") AS "mean_temperature_c",
    min("temperature_c") AS "min_temperature_c",
    max("temperature_c") AS "max_temperature_c",
    count("temperature_c") AS "sample_count"
INTO "temperature_5m"
FROM "sensor_readings"
GROUP BY time(5m), *
~~~

Dashboards can use `sample_count` to flag under-sampled buckets.

### 12.3. Do Not Mechanically Average Means

Suppose bucket A has 60 samples with mean 10, and bucket B has 2 samples with mean 100. The mean of the two means is 55, whereas the true mean of all 62 samples is:

\[
\frac{60 \times 10 + 2 \times 100}{62} \approx 12.90
\]

When buckets have different sample counts, the average of bucket means does not equal the average of all raw points.

If multi-level aggregation is needed:
- Store `sum` and `count` at the lower level.
- Compute the higher-level mean as total sum divided by total count.
- Keep identical tag dimensions and time boundaries.
- Never lose `count` in the downsampling pipeline.

### 12.4. Field Names Should Reflect the Aggregate

Use clear aliases:
- `mean_usage_idle`
- `max_temperature_c`
- `sum_bytes_sent`
- `sample_count`
- `last_status`

Do not write all results to a field named `value` if the measurement contains multiple aggregate types. Descriptive names make downstream queries, dashboards, and pipelines easier to understand.

## 13. Managing CQs

### 13.1. Listing CQs

Use:

~~~sql
SHOW CONTINUOUS QUERIES
~~~

The command returns CQs grouped by database. Check:
- CQ name.
- Database owning the CQ.
- Query body and destination measurement.
- Whether duplicate CQs exist or point to the wrong RP.

### 13.2. Dropping a CQ

Use:

~~~sql
DROP CONTINUOUS QUERY "cq_cpu_5m" ON "telemetry"
~~~

`DROP CONTINUOUS QUERY` deletes the CQ definition; it does not automatically delete the destination measurement or previously written aggregated data. If destination data must be deleted, that is a separate operation requiring careful time range/predicate scoping.

### 13.3. CQs Cannot Be ALTERed

InfluxDB OSS 1.x does not support modifying a CQ definition in place. To change the interval, aggregate, filter, or destination:

1. Record the current definition.
2. Prepare the replacement plan.
3. Use `DROP CONTINUOUS QUERY` to delete the old CQ.
4. Recreate the CQ with the new definition.
5. Verify output data and execution schedule.

To avoid gaps during changes, plan to create a new destination measurement or backfill the affected period. Do not drop the old CQ before knowing how to restore its definition.

### 13.4. Administrative Permissions

According to InfluxDB OSS 1.x documentation, only admin users can manage CQs. If `CREATE`, `SHOW`, or `DROP CONTINUOUS QUERIES` is rejected, verify authentication, admin privileges, and database context before modifying the query.

## 14. Monitoring CQ Execution

### 14.1. Enabling Query Statistics

You can enable `query-stats-enabled` in the InfluxDB configuration or via environment variable:

~~~text
INFLUXDB_CONTINUOUS_QUERIES_QUERY_STATS_ENABLED=true
~~~

When enabled, InfluxDB records CQ execution times and durations into the `_internal` database.

`_internal` data is internal system observability data. Its schema and contents can change; do not build a long-term application contract against internal fields without checking the version.

### 14.2. Signals to Monitor

| Signal | Meaning |
| --- | --- |
| CQ duration | Whether the CQ finishes before the next run |
| Execution count | Whether the CQ runs steadily on schedule |
| Output point count | Whether unexpected buckets or series appear |
| Ingest lag | Whether data arrives past the CQ window |
| Write errors | Whether the CQ encounters errors writing to destination |
| Destination cardinality | Whether `GROUP BY *` creates too many series |
| Raw retention headroom | Whether source data lasts long enough for CQ/backfill |

If a CQ takes longer than the `EVERY` interval, a backlog or high load can build up. Reduce lookback, increase interval, trim tag dimensions, or optimize the query after measuring the root cause.

### 14.3. Inspecting Output via Query

Example checking the 20 latest points:

~~~sql
SELECT *
FROM "rollup_1y"."cpu_5m"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 20
~~~

Verify:
- Timestamps sit at the start of each bucket.
- Field aliases are correct.
- Tags remain tags.
- No buckets are missing.
- Open buckets are recomputed as expected.

## 15. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| CQ does not run | Wrong database, syntax error, or permissions | Check `SHOW CONTINUOUS QUERIES`, logs, and admin privileges |
| CQ runs but produces no output points | No points in the processed window | Check source time range and ingest |
| Adding `WHERE time` does not change output | CQ ignores user-declared time ranges | Use `RESAMPLE FOR` or a backfill query |
| Tags become fields at destination | Missing `GROUP BY *`/tag keys | Add tag keys in `GROUP BY` |
| Missing buckets lack 0 values | Basic CQ ignores `fill` | Use an advanced CQ with `FOR` and `fill` when appropriate |
| `fill` creates no points | No points anywhere in the `FOR` range | Check source data and semantics |
| Late data missing from aggregate | `FOR` too short or point outside raw retention | Increase `FOR` carefully or backfill |
| CQ computes buckets multiple times | `EVERY` shorter than `GROUP BY`, or `FOR` creates overlap | Confirm this is intentional and measure write amplification |
| `FOR` rejected | `FOR` smaller than `GROUP BY` or `EVERY` | Increase `FOR` to at least the larger interval |
| CQ does not process last month's data | CQ only runs on real-time data | Run a `SELECT INTO` backfill with time bounds |
| Rollup data expires early | Destination RP duration too short | Check destination RP and retention |
| Multi-level aggregate skewed | Mean of means with varying sample counts | Store sum/count and compute weighted mean |
| New CQ unexpectedly overwrites old output | Two CQs write the same field/tag/time | Separate destinations or assign one CQ per field |
| CQ gets slower over time | Large lookback, many tag groups, CPU/I/O-heavy query | Measure duration, reduce scanned data and group dimensions |

### 15.1. Diagnostic Workflow

1. Run `SHOW CONTINUOUS QUERIES` to confirm the CQ exists.
2. Verify the database in `ON` and the source measurement/RP.
3. Check that the CQ has `GROUP BY time()` and `INTO`.
4. Determine the last execution time and actual time window.
5. Check whether raw data has points in that window.
6. Check destination measurement, RP, and field keys.
7. Check `GROUP BY *` if tags are missing.
8. Evaluate `EVERY`/`FOR` and ingest latency.
9. Check query statistics, logs, and write errors.
10. Change only one parameter or definition at a time, then re-verify.

## 16. Practice Exercises with Answers

**Exercise 1 — Basic CQ.** Write a CQ calculating the 5-minute mean CPU from measurement `cpu` and writing to `cpu_5m`.

**Answer:**

~~~sql
CREATE CONTINUOUS QUERY "cq_cpu_5m" ON "telemetry"
BEGIN
    SELECT mean("usage_idle") AS "mean_usage_idle"
    INTO "cpu_5m"
    FROM "cpu"
    GROUP BY time(5m)
END
~~~

**Exercise 2 — Default schedule.** How often does a CQ with `GROUP BY time(1h)` run?

**Answer:** Every hour, at InfluxDB's aligned time boundaries.

**Exercise 3 — Time range in WHERE.** If you add `WHERE time > now() - 7d` to a CQ, does it restrict the CQ to reading only 7 days?

**Answer:** No. User-declared time ranges in a CQ's `WHERE` clause are ignored; InfluxDB generates the window automatically based on the CQ schedule.

**Exercise 4 — EVERY.** A CQ has `GROUP BY time(1h)` and `RESAMPLE EVERY 15m`. What resolution do the results still have?

**Answer:** One hour. The CQ runs every 15 minutes and can update the currently open hourly bucket.

**Exercise 5 — FOR.** A CQ has `GROUP BY time(5m)` and `RESAMPLE FOR 30m`. What range does each run re-read?

**Answer:** The last 30 minutes relative to the run's `now()`; the output may cover multiple 5-minute buckets.

**Exercise 6 — Invalid FOR.** Is `GROUP BY time(5m)`, `EVERY 10m`, `FOR 5m` valid?

**Answer:** No. `FOR` must be at least equal to both the `GROUP BY` interval and the `EVERY` interval; here `FOR` must be at least `10m`.

**Exercise 7 — Preserving tags.** Why is `GROUP BY time(1h), *` needed?

**Answer:** To preserve source tags in the destination measurement. Without grouping by tags, tags can be converted into fields in the `INTO` output.

**Exercise 8 — Fill.** Why doesn't `fill(0)` in a basic CQ create empty buckets?

**Answer:** Basic CQs do not support `fill` for intervals without data. An advanced CQ with `FOR` is needed; even then, the `FOR` range must contain at least one point for `fill` to operate.

**Exercise 9 — Backfill.** Does creating a CQ today automatically aggregate last month's data?

**Answer:** No. You must run a separate `SELECT ... INTO ...` query with an explicit historical time range.

**Exercise 10 — Weighted mean.** Why shouldn't you average hourly means when sample counts differ across hours?

**Answer:** Because each hour gets equal weight despite differing sample counts. Store sum and count to compute an accurate weighted mean.

## 17. Pre-Deployment CQ Checklist

| Item | Verification Question | Pass Criterion |
| --- | --- | --- |
| Version | Running InfluxDB OSS 1.x? | InfluxQL CQ syntax is appropriate |
| Source | Database, RP, and measurement correct? | CQ reads the right data |
| Aggregate | Function and field match semantics? | Results are meaningful |
| Destination | `INTO` uses right RP/measurement? | Rollup writes to the right place |
| Bucket interval | `GROUP BY time()` appropriate? | Resolution satisfies queries |
| EVERY | Does schedule need to differ from bucket interval? | Not running overly frequently |
| FOR | Does lookback cover ingest latency? | Catches expected late arrivals |
| FOR validity | `FOR >= GROUP BY` and `EVERY`? | CQ is accepted |
| Tags | `GROUP BY *` or needed tag keys present? | No lost tags |
| Fill | Data exists within `FOR` range? | Fill has a basis to run |
| Backfill | Historical data processed separately? | No missing older data |
| Retention | Raw and rollup RPs have suitable durations? | Raw lasts long enough, rollup kept long enough |
| Load | CQ duration lower than `EVERY`? | No backlog forms |
| Duplicate writes | Another CQ writing same output field? | No competing writers |
| Monitoring | Query stats and output checked? | Failed or slow CQs detected |
| Change plan | Definition saved for drop/recreate? | Can be restored |

## 18. Version Scope and Things Not to Confuse

This lesson describes **InfluxDB OSS 1.x with InfluxQL**:

- A CQ is an InfluxQL query that runs automatically on a schedule and writes results via `INTO`.
- Basic CQs run according to `GROUP BY time()` and process the window near the present.
- `RESAMPLE EVERY` controls execution schedule; `RESAMPLE FOR` controls the re-read window.
- `FOR` must be at least equal to the `GROUP BY time()` interval and the `EVERY` interval if present.
- CQs only process real-time data; backfills require a separate query.
- Basic CQs ignore `fill()` and emit no results for intervals without data.
- Advanced CQs can use `FOR` and `fill()`, bounded by data in the `FOR` range.
- CQs cannot be `ALTER`ed in place; they must be `DROP`ped and recreated.

Distinguishing across generations:

| Product | Scheduled Aggregation Mechanism |
| --- | --- |
| InfluxDB OSS 1.x | InfluxQL Continuous Query and `RESAMPLE` |
| InfluxDB OSS 2.x | Flux Task; does not use InfluxQL CQ as the primary native mechanism |
| InfluxDB Cloud (TSM) | Flux Task and service-specific capabilities; does not assume OSS 1.x CQ scheduling by default |
| InfluxDB 3 Core | SQL/InfluxQL queries and product-specific processing mechanisms; OSS 1.x CQ/RESAMPLE do not apply verbatim |

Do not confuse CQ `RESAMPLE` with `GROUP BY time()`:
- `GROUP BY time()` defines the output buckets.
- `EVERY` defines when the CQ runs.
- `FOR` defines how much data the CQ re-reads.
- `fill()` defines how missing buckets are handled in advanced queries.

## 19. Official Reference Documentation

1. [InfluxDB OSS 1.x — InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/) — basic CQ syntax, RESAMPLE EVERY/FOR, fill, management, and common pitfalls.
2. [InfluxDB OSS 1.x — Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/) — combining CQs with retention policies to keep raw and aggregates.
3. [InfluxDB OSS 1.x — InfluxQL reference](https://docs.influxdata.com/influxdb/v1/query_language/spec/) — `CREATE CONTINUOUS QUERY` and `RESAMPLE` syntax.
4. [InfluxDB OSS 1.x — InfluxQL data exploration](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — `SELECT`, `GROUP BY`, `INTO`, and querying results.
5. [InfluxDB OSS 1.x — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/) — continuous query settings and query statistics.

> **Operational principle:** `GROUP BY time()` determines resolution; `EVERY` determines how often the CQ runs; `FOR` determines the range of data recomputed. Choose lookback based on ingest latency, preserve tags with `GROUP BY *`, backfill history separately, and monitor CQ load so aggregates stay consistent with source data.
