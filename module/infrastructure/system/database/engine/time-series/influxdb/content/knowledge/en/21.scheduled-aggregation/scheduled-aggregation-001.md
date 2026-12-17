# Downsampling and Multi-Tier Storage Design

> **Chapter:** Scheduled Aggregation  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Designing raw and multi-resolution rollup data; coordinating retention with InfluxQL Continuous Queries in InfluxDB 1.x, Flux Tasks in InfluxDB 2.x, and the Downsampler plugin in InfluxDB 3 Core. Focuses on preserving statistical validity, scheduling aggregation, handling late-arriving data, and preventing data loss when raw data expires.

## 1. Why Is Downsampling Needed?

A monitoring system may collect temperature, pressure, CPU, memory, or network traffic every 5–10 seconds. One device sending one point every 10 seconds generates 8,640 points/day per field. With thousands of devices and many fields, raw data grows very rapidly; a dashboard viewing one year of data also does not necessarily need to display every 10-second point.

Downsampling produces aggregated points over longer windows:

- 10-second raw: retains detailed history to investigate recent incidents.
- 1-minute rollup: retains trends over several months.
- 1-hour rollup: retains long-term trends over several years.
- 1-day rollup: supports seasonal/annual reporting if required by the business.

The goal is to reduce the number of points stored and scanned while preserving essential information for long-term queries. Downsampling is a lossy transformation: from the aggregated values, you cannot reconstruct the entire raw series using only mean/min/max. Therefore, you must clearly decide how long raw data must be retained and which statistics must exist in downstream tiers.

## 2. Distinguishing Downsampling, Aggregation, and Retention

These three concepts often go together, but they solve three different problems:

| Concept | Question Answered | Example |
| --- | --- | --- |
| Aggregation | How are multiple points summarized into a single result? | `mean`, `min`, `max`, `sum`, `count`, `last` |
| Downsampling | How is a dense series converted into a sparser series? | From 10 seconds/point to 1 minute/point |
| Retention | How long does each tier keep data? | Raw 7 days, 1-minute 90 days, 1-hour 2 years |

Aggregation is the computation; downsampling is applying that computation across time windows; retention is the data lifecycle policy. Creating rollups without setting retention on raw data still causes storage to keep growing. Deleting raw data without verifying that rollups have completed can cause permanent data loss.

## 3. Multi-Tier Storage Design

### 3.1. Three-Tier Architecture Example

Suppose a factory sensor system writes one point every 10 seconds:

| Tier | Resolution | Illustrative Retention | Purpose |
| --- | --- | --- | --- |
| `raw_7d` | 10 seconds | 7 days | Detailed investigation, event correlation |
| `rollup_1m_90d` | 1 minute | 90 days | Daily/weekly operational dashboards |
| `rollup_1h_2y` | 1 hour | 2 years | Long-term trends, management reports |
| `rollup_1d_5y` (optional) | 1 day | 5 years | Seasonal/annual reporting, compliance |

The numbers above are design examples only. Actual retention depends on investigation requirements, legal/regulatory compliance, sensor resolution, storage capacity, tag count, and query cost.

```mermaid
flowchart LR
    A["Telegraf / application<br/>10s raw"] --> B["Raw tier<br/>retain 7 days"]
    B --> C["1-minute rollup<br/>retain 90 days"]
    C --> D["1-hour rollup<br/>retain 2 years"]
    D --> E["1-day rollup<br/>retain 5 years"]
    B --> Q["Recent dashboards"]
    C --> Q
    D --> R["Long-term dashboards"]
    E --> R
    B -. "expires after rollup completes" .-> X["Retention drops raw"]
```

A multi-tier pipeline typically aggregates the next tier from the previous tier to reduce the volume of data scanned. For example, the 1-hour tier reads the 1-minute rollup instead of scanning all 10-second raw data. This is only valid if the intermediate rollup stores sufficient statistics to accurately recompute the required metrics.

### 3.2. Choosing Resolution by Query Purpose

Do not choose an interval just because it is divisible by the Telegraf interval. Start from the questions users need to answer:

- Real-time dashboards: raw or 10–30 seconds.
- Per-minute device comparison: 1-minute rollup.
- Production shift analysis: 5- or 15-minute rollup, aligned to shift start times.
- Daily reports: 1-hour or 1-day rollup.
- Spike investigation: need to retain min/max or raw; mean alone can hide short spikes.

If the source writes every 10 seconds but dashboards only read 1-minute data, there is no need to retain all six raw points per minute in the long-term tier. However, raw data must be retained long enough to handle late data, backfill, and incident investigation.

### 3.3. Estimating Point Counts and Storage Size

With an ingest interval of `s` seconds, the number of points per series per day is approximately:

\[
N_{\text{day}} = \frac{86\,400}{s}
\]

At 10 seconds/point, one series produces 8,640 points/day. If there are 5,000 series and raw is retained for 7 days:

\[
8\,640 \times 5\,000 \times 7 = 302\,400\,000
\]

logical points before accounting for tags/fields, index, WAL, TSM compression, and overhead. A 1-minute rollup produces only 1,440 points/day/series—6 times fewer than raw if every window has data. A 1-hour rollup produces 24 points/day/series.

This is a point-count estimate, not an exact byte forecast. Actual storage depends on tag count, field count, data types, compression ratio, cardinality, shards, and compaction. Measure bytes/point on representative data and multiply by the expected point count.

## 4. Choosing Statistics to Preserve Data Meaning

### 4.1. Not Every Field Should Use Mean

| Data Type | Common Suitable Statistics | Cautions |
| --- | --- | --- |
| Gauge: temperature, CPU %, humidity | mean, min, max, count, last | Mean can hide spikes; retain min/max if alerting is needed |
| Cumulative counter: bytes, requests, energy counter | first, last, delta/increase, reset count | Do not take the mean of a counter and call it traffic |
| Event: errors, transactions, states | count by type, first/last, state transition count | Do not lose important classifications or event ordering |
| Histogram/latency distribution | bucket counts, histogram, or suitable sketch | You cannot arbitrarily add/average percentiles |
| Discrete state values | last, duration per state, count per state | Mean of status codes is usually meaningless |

A good rollup point accurately reflects the business question. For temperature, you can store mean/min/max/count. For a network counter, compute the delta within the window and store total bytes/requests instead of the mean of the cumulative counter value.

### 4.2. Storing Sum and Count for Multi-Tier Mean

Suppose minute 1 has 60 samples with a mean of 20 °C, and minute 2 has only 30 samples with a mean of 30 °C. The true combined mean of the two minutes is:

\[
\frac{20 \times 60 + 30 \times 30}{60 + 30} = 23.33
\]

The simple average of the two means is 25 °C, which is wrong because the two minutes have different sample counts.

Therefore, when rolling up from minutes to hours, store the sufficient statistics:

- `temperature_sum`: sum of valid values.
- `temperature_count`: count of valid samples.
- `temperature_min`: minimum value.
- `temperature_max`: maximum value.
- `temperature_last`: last value if the business needs a snapshot.

The hourly tier computes:

\[
\text{mean}_{1h} =
\frac{\sum \text{temperature\_sum}_{1m}}
{\sum \text{temperature\_count}_{1m}}
\]

The hourly min is the min of the minute mins; the hourly max is the max of the minute maxes. `last` must be selected by the largest timestamp, not an arbitrary last row in table order.

### 4.3. Mergeable vs. Non-Mergeable Aggregations

| Lower-Tier Statistic | Can Aggregate to Higher Tier? | How to Do It |
| --- | --- | --- |
| `sum` | Yes | Sum of sums |
| `count` | Yes | Sum of counts |
| `min` | Yes | Min of mins |
| `max` | Yes | Max of maxes |
| `mean` | Conditionally | Requires weighted mean from sum/count |
| `first` / `last` | Conditionally | Select by actual timestamp, preserving source timestamp |
| Percentile p95/p99 | No, not from standalone percentiles | Store histogram/buckets/sketch or recompute from raw |
| Standard deviation | Conditionally | Requires count, sum, and sum of squares, or an equivalent mergeable algorithm |

Do not average hourly p95 values to produce a daily p95. Quantiles do not have simple associativity like sum/min/max.

## 5. Schema for Rollup Data

### 5.1. Preserving the Right Analysis Dimensions

Rollups must retain the tags users need to filter or group by in long-term queries, such as `site`, `device_id`, `line`, and `region`. If you drop a tag from the rollup, you cannot later slice metrics by that dimension.

Do not retain every tag out of habit. High-cardinality tags like `request_id`, `trace_id`, or `session_id` can prevent rollups from reducing series count. Choose the dimensions needed for long-term analysis; unique IDs are generally unsuitable as tags in an aggregated tier.

### 5.2. Clear Measurement and Field Naming

Example:

| Measurement | Field | Meaning |
| --- | --- | --- |
| `sensor_readings` | `temperature_c` | Raw value |
| `sensor_1m` | `temperature_mean` | Mean over 1-minute window |
| `sensor_1m` | `temperature_min` / `temperature_max` | Extremes within the minute |
| `sensor_1m` | `temperature_sum` / `temperature_count` | Components for further rollup |
| `sensor_1h` | `temperature_mean` | Weighted mean within the hour |

Do not use the same field name for two different meanings. For example, `temperature` in raw is a single sample, whereas in the rollup it is a 1-minute mean; someone reading the query could misinterpret it. Suffixes like `_mean`, `_min`, `_max`, `_sum`, and `_count` make the schema self-describing.

### 5.3. Rollup Timestamps

Choose a consistent convention: the rollup timestamp is the **start of the window**. For example, window `[10:00, 10:01)` has timestamp `10:00:00Z`. This convention simplifies joining across tiers and avoids attributing a 1-minute mean to the end of the minute.

If the system uses windows aligned to production shifts or local timezones, clearly specify the offset and how daylight saving time transitions are handled, if applicable. InfluxDB typically stores timestamps in UTC; local time should be an analysis/display rule rather than silently shifting point instants.

## 6. InfluxDB 1.x: Retention Policy and Continuous Query

### 6.1. Retention Policies Partition Data Lifecycle

In InfluxDB 1.x, a database can contain multiple Retention Policies (RPs). Each RP defines how long data is kept and the shard group duration. The default RP receives writes when a client does not specify an RP. You can set a short raw RP as DEFAULT and create longer RPs for rollups.

Example creating a database and tiers:

```sql
CREATE DATABASE "factory";

CREATE RETENTION POLICY "raw_7d"
ON "factory"
DURATION 7d
REPLICATION 1
DEFAULT;

CREATE RETENTION POLICY "rollup_90d"
ON "factory"
DURATION 90d
REPLICATION 1;

CREATE RETENTION POLICY "rollup_2y"
ON "factory"
DURATION 104w
REPLICATION 1;
```

On a single-node setup, the replication factor must be 1. When `raw_7d` is set as DEFAULT, new writes that omit an RP go to the raw tier. Rollups must be explicitly written to the target RP using fully qualified syntax; if you omit the RP name, InfluxDB writes to the default RP.

### 6.2. Continuous Query for Real-Time Rollups

A Continuous Query is an InfluxQL query executed periodically by InfluxDB. The basic syntax requires:

- One or more aggregate/selector functions in SELECT.
- An INTO clause specifying the destination measurement.
- GROUP BY time() to define the resolution.

Example creating a 1-minute rollup:

```sql
CREATE CONTINUOUS QUERY "cq_sensor_1m"
ON "factory"
BEGIN
  SELECT
    MEAN("temperature_c") AS "temperature_mean",
    MIN("temperature_c") AS "temperature_min",
    MAX("temperature_c") AS "temperature_max",
    SUM("temperature_c") AS "temperature_sum",
    COUNT("temperature_c") AS "temperature_count"
  INTO "rollup_90d"."sensor_1m"
  FROM "raw_7d"."sensor_readings"
  GROUP BY time(1m), "site", "device_id"
END
```

This CQ reads the `temperature_c` field in RP `raw_7d`, groups by 1-minute windows and by site/device, and writes the statistics into measurement `sensor_1m` in RP `rollup_90d`. Tags listed in GROUP BY are preserved as series dimensions in the output. Source tags not included in the group key may be converted into fields in the INTO output; choose dimensions deliberately.

A basic CQ runs at the same cadence as its time interval. For example, with `GROUP BY time(1m)`, the CQ runs every minute, reads the most recently completed time window, and writes a timestamp representing the start of the window. You do not need to manually add `WHERE time` to a basic CQ: InfluxDB automatically generates the time range at execution time and ignores user-supplied time ranges in the CQ's `WHERE` clause.

### 6.3. Creating the Hourly Tier from the Minute Tier

If the 1-minute rollup already stores sum/count/min/max, the hourly tier can be computed without reading raw data:

```sql
CREATE CONTINUOUS QUERY "cq_sensor_1h"
ON "factory"
BEGIN
  SELECT
    SUM("temperature_sum") / SUM("temperature_count")
      AS "temperature_mean",
    MIN("temperature_min") AS "temperature_min",
    MAX("temperature_max") AS "temperature_max",
    SUM("temperature_sum") AS "temperature_sum",
    SUM("temperature_count") AS "temperature_count"
  INTO "rollup_2y"."sensor_1h"
  FROM "rollup_90d"."sensor_1m"
  GROUP BY time(1h), "site", "device_id"
END
```

The hourly mean is computed from total sum divided by total count, so it remains accurate even when sample counts vary per minute. If only `temperature_mean` were stored in the minute tier, an accurate weighted hourly mean could not be computed unless every minute had the exact same number of valid samples.

### 6.4. Advanced CQ: RESAMPLE EVERY and FOR

A basic CQ only processes the most recent real-time window. If data can arrive late, use the advanced syntax to run more frequently and recompute a recent interval:

```sql
CREATE CONTINUOUS QUERY "cq_sensor_1m_late"
ON "factory"
RESAMPLE EVERY 1m FOR 5m
BEGIN
  SELECT
    MEAN("temperature_c") AS "temperature_mean",
    MIN("temperature_c") AS "temperature_min",
    MAX("temperature_c") AS "temperature_max",
    SUM("temperature_c") AS "temperature_sum",
    COUNT("temperature_c") AS "temperature_count"
  INTO "rollup_90d"."sensor_1m"
  FROM "raw_7d"."sensor_readings"
  GROUP BY time(1m), "site", "device_id"
END
```

`EVERY` controls execution frequency; `FOR` controls the length of the time range re-read on each run. In this example, every minute the CQ recomputes up to the last 5 minutes. Overlapping windows are rewritten with the same timestamp/series/field, and the newly written point merges/overwrites the corresponding fields. `FOR` must be large enough to cover `EVERY` or the `GROUP BY time` interval; if smaller than the bound, the CQ is rejected.

Set `FOR` according to the source's actual latency. A `FOR` that is too short may miss late-arriving data; a `FOR` that is too long increases redundant reads and writes. A CQ cannot guarantee fixing data that arrives after the window has fallen outside `FOR`; such cases require controlled backfill.

### 6.5. Backfilling Historical Data

CQs operate on real-time data. When creating a CQ after historical data already exists, or when rollups must be corrected due to data arriving later than `FOR`, run a regular `INTO` query with an explicit time range:

```sql
SELECT
  MEAN("temperature_c") AS "temperature_mean",
  MIN("temperature_c") AS "temperature_min",
  MAX("temperature_c") AS "temperature_max",
  SUM("temperature_c") AS "temperature_sum",
  COUNT("temperature_c") AS "temperature_count"
INTO "rollup_90d"."sensor_1m"
FROM "raw_7d"."sensor_readings"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-02T00:00:00Z'
GROUP BY time(1m), "site", "device_id";
```

Run backfills in moderate time slices to limit load and allow retries. Ensure timestamps and group dimensions match the real-time CQ so backfill results write to the corresponding rollup points. If the CQ runs concurrently over the same range, coordinate schedules to avoid I/O contention and unnecessary overwrites.

### 6.6. Inspecting and Managing CQs/RPs

Common administrative commands in InfluxDB 1.x:

```sql
SHOW RETENTION POLICIES ON "factory";
SHOW CONTINUOUS QUERIES;
```

Test-reading data from the right RP:

```sql
SELECT *
FROM "rollup_90d"."sensor_1m"
WHERE time >= now() - 1h
ORDER BY time DESC
LIMIT 10;
```

If a query does not specify an RP, InfluxDB reads the DEFAULT RP; rollups in another RP may not appear. When long-term dashboards show no data, check the target RP and the RP name in `FROM` before concluding that the CQ is not running.

### 6.7. CQ Limitations to Remember

- Basic CQs do not backfill older data.
- CQs do not generate results for windows with no points; basic syntax ignores `fill()`.
- If you do not group by tags, `INTO` may turn tags into fields.
- CQs use time boundaries and the server's local clock; synchronize NTP to prevent schedule drift.
- An offset in `GROUP BY time()` shifts window boundaries and execution times.
- A CQ is only part of the pipeline; retention can still drop raw data on its own schedule.

Note: CQ `cq_sensor_1m_late` in Section 6.4 is an alternative to the basic CQ when resampling is needed; do not enable two CQs writing to the same tier concurrently without a clear reason. Two CQs will perform duplicate reads/writes and increase load.

## 7. InfluxDB 2.x: Flux Tasks and Buckets

### 7.1. Buckets Replace Databases/Retention Policies

InfluxDB OSS 2.x still uses the TSM storage engine, but data management moves to organizations and buckets. A bucket stores data with its own retention period. A pipeline typically creates:

- A raw bucket with short retention, e.g., `raw-7d`.
- A minute-rollup bucket with longer retention, e.g., `rollup-90d`.
- An hour-rollup bucket with even longer retention, e.g., `rollup-2y`.

A task reads the source bucket with `from()`, selects a time range with `range()`, filters with `filter()`, aggregates with `aggregateWindow()`, and writes to the destination bucket with `to()`. Unlike 1.x CQs, the task schedule is defined separately in `option task`, rather than inferred directly from the aggregation window.

### 7.2. 1-Minute Downsampling Task Example

The task below runs every hour, waits 5 minutes for late data from edge devices, re-reads the last two hours, and writes minute rollups. The overlapping window lets it recompute previous minutes; points with the same timestamp, measurement, tag set, and field are updated in the destination bucket.

```flux
option task = {
    name: "downsample_temperature_1m",
    every: 1h,
    offset: 5m,
}

from(bucket: "raw-7d")
    |> range(start: -duration(v: int(v: task.every) * 2))
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false,
        timeSrc: "_start",
    )
    |> map(fn: (r) => ({
        r with
        _measurement: "sensor_1m",
        _field: "temperature_mean",
    }))
    |> to(bucket: "rollup-90d", org: "ops")
```

In this example:

- `every: 1h` is the task execution schedule; `aggregateWindow(every: 1m)` is the output resolution. The two intervals serve different roles.
- `offset: 5m` delays the task to accommodate data arriving a few minutes late.
- `range` reads two task intervals to recompute affected windows; choose this range based on the lateness SLA and read cost.
- `createEmpty: false` omits rows for minutes without data.
- `timeSrc: "_start"` sets the result timestamp to the start of the minute.
- `map` updates the measurement and field name for the rollup tier; tag columns remain preserved in the record.
- `to()` writes results to the destination bucket.

The task scheduler does not guarantee execution at exact scheduled instants. Monitor task run logs, duration, and write errors. If a task runs slower than its period, subsequent runs may be delayed; do not assume tasks are a real-time scheduler.

### 7.3. Storing Multiple Statistics in One Task

For a gauge that needs mean, min, max, sum, and count, you can create aggregate branches on the same data and union them before writing. Abridged example:

```flux
option task = {name: "sensor_1m_stats", every: 1h, offset: 5m}

base =
    from(bucket: "raw-7d")
        |> range(start: -duration(v: int(v: task.every) * 2))
        |> filter(fn: (r) =>
            r._measurement == "sensor_readings" and
            r._field == "temperature_c"
        )

meanData =
    base
        |> aggregateWindow(every: 1m, fn: mean, createEmpty: false, timeSrc: "_start")
        |> map(fn: (r) => ({r with _measurement: "sensor_1m", _field: "temperature_mean"}))

minData =
    base
        |> aggregateWindow(every: 1m, fn: min, createEmpty: false, timeSrc: "_start")
        |> map(fn: (r) => ({r with _measurement: "sensor_1m", _field: "temperature_min"}))

maxData =
    base
        |> aggregateWindow(every: 1m, fn: max, createEmpty: false, timeSrc: "_start")
        |> map(fn: (r) => ({r with _measurement: "sensor_1m", _field: "temperature_max"}))

sumData =
    base
        |> aggregateWindow(every: 1m, fn: sum, createEmpty: false, timeSrc: "_start")
        |> map(fn: (r) => ({r with _measurement: "sensor_1m", _field: "temperature_sum"}))

countData =
    base
        |> aggregateWindow(every: 1m, fn: count, createEmpty: false, timeSrc: "_start")
        |> map(fn: (r) => ({r with _measurement: "sensor_1m", _field: "temperature_count"}))

union(tables: [meanData, minData, maxData, sumData])
    |> to(bucket: "rollup-90d", org: "ops")

countData
    |> to(bucket: "rollup-90d", org: "ops")
```

The mean/min/max/sum branches must produce the same Flux schema for `union` to work; tags must remain intact, and each branch renames `_field` to its own name. `countData` is written separately because `count` returns an integer `_value`, whereas `mean` typically returns a float; this separation preserves the integer type of count and avoids unioning incompatible `_value` columns. In real deployments, verify the output schema with a test query and ensure `count` counts non-null fields accurately. If the workload is very large, measure the cost of running multiple branches; consider an appropriate `reduce` pipeline.

### 7.4. Hourly Tier Task

The hourly tier can read from the minute rollup. For a weighted mean, do not take the mean of the `temperature_mean` field. Aggregate `temperature_sum` and `temperature_count` using `sum` over the hourly window, then compute:

```text
temperature_mean_1h = sum(temperature_sum_1m)
                     / sum(temperature_count_1m)
```

Hourly min takes the min of minute `temperature_min`; hourly max takes the max of minute `temperature_max`. You can write these components to the `rollup-2y` bucket and compute mean at query time, or use Flux `pivot`/`reduce` to emit the final mean field. Keeping `sum`/`count` in the hourly bucket enables further aggregation to daily without skewing weights.

### 7.5. Late Data and Recompute Windows

A task offset handles typical latency, not every form of late-arriving data. For example, a 5-minute offset works if most devices deliver within 5 minutes. If data can be delayed by 2 hours:

- Increase the range overlap so the task re-reads enough affected time.
- Retain raw data longer than the maximum lateness plus incident response time.
- Have a backfill procedure for data arriving outside the overlap.
- Write with the same timestamp/tags/fields so results update in the right bucket.

Do not set an arbitrarily large offset without lateness measurements; the task will wait longer, delaying the availability of new rollups.

### 7.6. Creating, Testing, and Operating Tasks

Task scripts can be created through the InfluxDB 2.x UI, CLI, or API. Verification steps should include:

1. Verify the source bucket has data within the range.
2. Run the Flux script manually over a small time range.
3. Confirm measurement, fields, tags, and timestamps in the destination bucket.
4. Create the task with appropriate read permissions on the source and write permissions on the destination.
5. Check the schedule, run duration, errors, and row counts written.
6. Test a separate backfill before raw retention expires.

Tasks can be viewed and managed via the CLI/UI; use task run logs to identify failed or delayed runs. Do not rely solely on a task's existence to conclude that rollups are complete.

## 8. InfluxDB 3 Core: Downsampler Plugin and Database Retention

InfluxDB 3 Core uses a different architecture from 1.x/2.x; it does not have 1.x-style InfluxQL CQs or 2.x-style Flux Tasks as the same built-in mechanism. The InfluxDB 3 Core documentation provides the Downsampler plugin in the Processing Engine:

- The plugin supports scheduled triggers to aggregate historical data on a schedule.
- It provides an HTTP/on-demand trigger for backfills.
- You can configure source measurement, target measurement, window, interval, calculations, fields, and tag filters.
- Rollup records can include additional metadata such as `record_count`, `time_from`, and `time_to`.

Scheduled trigger example from the plugin documentation:

```bash
influxdb3 create trigger \
  --database system_metrics \
  --path "gh:influxdata/downsampler/downsampler.py" \
  --trigger-spec "every:1h" \
  --trigger-arguments 'source_measurement=cpu,target_measurement=cpu_hourly,interval=1h,window=6h,calculations=avg,specific_fields=usage_user.usage_system.usage_idle' \
  cpu_hourly_downsample
```

This is a Processing Engine plugin, requiring InfluxDB 3 Core to be launched with the appropriate plugin directory/Processing Engine configuration. Do not present it as a default CQ or Flux Task feature from 1.x/2.x. Check support status, trigger specification, and plugin version before deployment.

InfluxDB 3 Core retention is also different: the database retention period is enforced at query time; expired points may no longer be queryable even if physical deletion from storage has not finished. A retention value of `0` means data expires immediately at query time in InfluxDB 3 Core, unlike InfluxDB 1.x/2.x where duration `0` typically means infinite retention. Do not copy retention configurations verbatim across generations.

## 9. Reading Data Across Multiple Tiers

### 9.1. Selecting Tiers by Time Range and Required Resolution

Applications and dashboards should select the tier based on the time range:

| Time Range | Suggested Tier | Rationale |
| --- | --- | --- |
| Last 15 minutes | Raw | Requires detail and spike detection |
| Last 24 hours | Raw or 1-minute | Depends on chart detail level |
| 30 days | 1-minute | Reduces points scanned |
| 6–18 months | 1-hour | Sufficient for long-term trends |
| Multiple years | 1-day | Suitable for executive/overview reporting |

Do not query multi-year raw data and then run `GROUP BY time()` if a corresponding rollup already exists. Long-range raw queries consume more I/O and CPU and can exceed query limits. Conversely, do not use a 1-hour rollup to investigate a 3-minute incident; the rollup does not contain that detail.

### 9.2. Stitching Tiers at Time Boundaries

If a dashboard displays the last 30 days but needs the final 10 minutes at raw resolution, the query can be split into two non-overlapping intervals:

1. Raw: from `now()-10m` to `now()`.
2. 1-minute rollup: from `now()-30d` to `now()-10m`.

Time range predicates must use the same timezone and half-open interval convention to avoid overlapping or missing points at the boundary. If the two tiers use different representative timestamps (start-of-window vs. end-of-window), normalize them before stitching the results.

### 9.3. Do Not Sum Two Tiers Covering the Same Interval

Raw and rollup tiers often describe the same underlying data at two resolutions. Do not sum `count` or `sum` across raw and rollup if their time ranges overlap; that double-counts data. Choose one source per interval or slice time ranges so they are disjoint.

## 10. Correctness When Rewriting Rollups

### 10.1. Point Identity and Updating Results

In InfluxDB, a point is identified by its measurement, tag set, and timestamp. When writing with the same identity, the new field set is merged with the existing field set; fields with matching names are updated with the new values, while fields omitted from the new write may still persist.

Therefore, a resampling task must rewrite the full set of fields defined for the rollup. If the first run writes mean/min/max/count but a subsequent run only writes mean/count, the old min/max may remain and leave an inconsistent point.

If you need to drop a field from the schema, perform an explicit migration: delete the affected rollup range or write to a new measurement/version. Do not expect a write omitting a field to automatically remove the old field.

### 10.2. Backfill Idempotency

Backfilling is safe when the same input range, schema, and window rules produce the exact same point identity. Repeated runs will update the corresponding rollup points accurately. To achieve this:

- Fix start/stop, interval, offset, and timezone.
- Use the same tag dimensions and measurement/field names.
- Write timestamps consistently at the start of the window.
- Write all rollup fields on every computation.
- Do not use the current execution timestamp as the rollup timestamp if you want retries/backfills to work.

If the aggregation formula changes (e.g., from simple mean to weighted mean), document a schema version or rebuild the affected historical range. Mixing two formulas in the same field renders long-term data meaningless.

### 10.3. Late Data and Raw Retention Limits

Raw retention must be longer than the total time required to:

1. Wait for late-arriving data.
2. Execute the task/CQ.
3. Detect and troubleshoot failed runs.
4. Backfill any missing intervals.

If raw data is only kept for 1 day, but a task failure goes undetected for 3 days, the data needed to rebuild rollups has already expired. Choose raw retention based on recovery SLAs and operational on-call schedules, not disk cost alone.

### 10.4. Do Not Expire Raw Data Before Rollups Are Verified

Automatic retention does not know whether your CQ/task succeeded. A short raw retention setting can delete data before the aggregation pipeline finishes. Set up alerts for:

- Rollup missing the latest point within expected thresholds.
- Rollup window count unusually low compared to windows with data.
- Task/CQ failures or delays.
- Raw data approaching expiration while corresponding intervals lack rollups.

Consider a tier ready only after verifying its latest timestamp, window coverage, and valid sample counts.

## 11. Common Downsampling Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Mean of means | Incorrect weighting when sample counts differ across windows | Store sum/count and compute weighted mean |
| Storing only mean | Loses short spikes and extremes | Store min/max or histogram depending on use case |
| Taking mean of a counter | Does not reflect traffic/increase | Compute delta/increase and handle resets |
| Dropping needed analysis tags | Cannot slice rollup by site/device | Finalize group dimensions before creating tiers |
| Retaining unique ID tags | Rollup cardinality remains very high | Retain only tags needed for long-term analysis |
| Basic CQ does not backfill | Historical range before CQ creation is missing | Run an `INTO` backfill with an explicit time range |
| Task without offset | Misses late edge data | Set offset/overlap based on lateness SLA |
| Raw expires before task runs | Unaggregated data is lost | Run pipeline early and retain raw long enough |
| Resample writes partial fields | Old fields linger, inconsistent points | Write all fields or delete/rebuild the range |
| Inconsistent window timestamps | Duplicate or shifted points across tiers | Standardize start-of-window and offset |
| Stitching raw and rollup with overlapping ranges | Double-counting | Partition into disjoint intervals |
| Not monitoring run logs | Silent task/CQ stoppages go unnoticed | Monitor freshness, duration, and row counts |

## 12. Operating and Verifying Rollup Quality

### 12.1. Operational Metrics to Monitor

Track at least:

- **Freshness:** latest timestamp in each tier relative to current time.
- **Coverage:** number of windows with results vs. expected windows with data.
- **Sample count:** number of raw samples aggregated; detects data loss or ingest frequency changes.
- **Task/CQ health:** last run time, duration, errors, lag vs. schedule.
- **Storage:** raw/rollup disk usage, series count, and daily growth rate.
- **Backfill lag:** historical range not yet re-aggregated.

Freshness alone is not enough: a task might produce the latest point while leaving a gap in an earlier interval. Coverage and count help detect data gaps.

### 12.2. Checking Parity Between Raw and Rollup

Over a test interval where raw data is still complete:

1. Compute mean/min/max/count directly from raw.
2. Read the rollup for the same interval and tag dimensions.
3. Compare window timestamps and window counts.
4. Compare mean against the weighted mean from sum/count.
5. Compare min/max and verify count.
6. Test empty windows, late data, and reset data for counters.

For floating-point differences, use a tolerance appropriate to the field type and aggregation method. Do not round raw and rollup values before comparing, as doing so can mask bugs.

### 12.3. Run Schedule and Resources

The more frequently a task/CQ runs and the longer its overlap, the more data it re-reads. Choose a schedule such that:

- Tasks complete before raw retention drops the data.
- Normal runtime is shorter than the execution period.
- Backfills use batch limits and do not overly contend with ingest.
- Buffer time exists for retries and recovery.

If an hourly task routinely takes 70 minutes, the schedule is already unstable even without syntax errors. Reduce data scanned per run, optimize filters, split backfills into batches, or scale resources appropriately.

## 13. Manual Backfill in InfluxDB 2.x

Scheduled tasks suit new data; when an older historical range must be aggregated, run a Flux script with fixed start/stop bounds and write to the rollup bucket. Illustrative example:

```flux
from(bucket: "raw-7d")
    |> range(
        start: 2026-12-01T00:00:00Z,
        stop: 2026-12-02T00:00:00Z,
    )
    |> filter(fn: (r) =>
        r._measurement == "sensor_readings" and
        r._field == "temperature_c"
    )
    |> aggregateWindow(
        every: 1m,
        fn: mean,
        createEmpty: false,
        timeSrc: "_start",
    )
    |> map(fn: (r) => ({
        r with
        _measurement: "sensor_1m",
        _field: "temperature_mean",
    }))
    |> to(bucket: "rollup-90d", org: "ops")
```

Backfills must use the exact same windowing, timestamp alignment, tag dimensions, and field schema as the real-time task. Run in manageable daily/weekly or sized batches for easy retry; log processed ranges and compare window counts before allowing raw data to expire. The Flux snippet above illustrates a backfill for a mean-only schema; if the destination bucket stores mean/min/max/sum/count, rerun all branches as in Section 7.3 to avoid leaving stale fields behind.

## 14. Lab: Building a Raw → Minute → Hour Pipeline

The lab uses InfluxDB OSS 2.x in a test environment. Assume the organization is `ops`; create buckets `raw-7d`, `rollup-90d`, and `rollup-2y` with corresponding retentions. Do not use production data to test backfills or modify retention.

### Step 1 — Write Raw Data

Write line protocol data with `site`/`device_id` tags and `temperature_c` field every 10 seconds. Keep timestamps fixed so the same fixture can be replayed. Query raw and confirm sample count, time range, and tag dimensions.

### Step 2 — Verify Manual Aggregation

Run a Flux query over a 10-minute range using `aggregateWindow` with `every: 1m` and `fn: mean`. Compare the window count against minutes with data. Also test `min`, `max`, `sum`, and `count` to verify the desired statistics.

### Step 3 — Create the Minute Task

Create a task similar to Section 7.2 or 7.3. Set `offset` according to the source's actual latency; initially you can use 5 minutes in the fixture. Wait for the task to run and query bucket `rollup-90d`. Verify start-of-window timestamps, field names, and tags.

### Step 4 — Simulate Late-Arriving Data

Write an additional point whose timestamp falls inside an already-aggregated minute. Wait for the task with overlap to rerun or run a manual backfill. Confirm the corresponding rollup point is updated; check mean, min, max, sum, and count if stored.

### Step 5 — Create the Hourly Tier

Read the minute rollup, aggregating sum/count/min/max over a 1-hour window. Compute the hourly mean as total sum divided by total count. Compare against a direct calculation from raw data over the same hour; the two results must match within the chosen tolerance.

### Step 6 — Test Retention and Backfill

In a test bucket, set raw retention shorter than rollup retention. Confirm rollups still exist after raw expires. Try creating a missing rollup interval and run a backfill before raw expires; document how missing intervals are detected.

### Step 7 — Parity Report

Create a table for each tier:

| Tier | Expected Windows | Actual Windows | Mean Matches Raw? | Min/Max Match? | Count Complete? |
| --- | ---: | ---: | --- | --- | --- |
| 1 minute |  |  |  |  |  |
| 1 hour |  |  |  |  |  |

Do not mark PASS merely because point counts are equal. Compare tag dimensions, timestamps, statistical values, and raw sample counts.

## 15. Design and Implementation Checklist

- [ ] Define query objectives and resolution required at each tier.
- [ ] Choose raw retention long enough for lateness, execution schedule, retries, and backfill.
- [ ] Choose aggregations appropriate for gauges, counters, events, or histograms.
- [ ] Store sum/count if accurate mean across multiple tiers is needed.
- [ ] Store min/max if spike detection is needed; do not keep only mean.
- [ ] Finalize rollup tag dimensions and remove unnecessary high-cardinality tags.
- [ ] Standardize start-of-window timestamps, timezone, and offsets.
- [ ] For InfluxDB 1.x, configure RPs and CQs with the right source/destination RPs.
- [ ] For InfluxDB 2.x, configure source/destination buckets, task `every`/`offset`, and range overlap.
- [ ] For InfluxDB 3 Core, verify Processing Engine/Downsampler plugin and retention semantics.
- [ ] Backfill historical data before raw expires.
- [ ] Resamples must rewrite all fields of the rollup schema.
- [ ] Monitor freshness, coverage, counts, task/CQ health, and storage usage.
- [ ] Periodically reconcile raw and rollup using identical time ranges and tag dimensions.

## 16. Official Documentation for Verification

1. [InfluxDB 1 OSS — Downsample and retain data](https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/): raw/rollup design, retention policies, and continuous queries.
2. [InfluxDB 1 OSS — InfluxQL Continuous Queries](https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/): basic/advanced CQs, RESAMPLE, EVERY, FOR, tag preservation, backfill, and time boundaries.
3. [InfluxDB 2 OSS — Downsample data with a task](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/): downsampling tasks, source/destination buckets, aggregateWindow, and late data offset.
4. [InfluxDB 2 OSS — Get started with tasks](https://docs.influxdata.com/influxdb/v2/process-data/get-started/): task options, schedule, range, transformations, and `to()`.
5. [InfluxDB 3 Core — Downsampler plugin](https://docs.influxdata.com/influxdb3/core/plugins/library/official/downsampler/): scheduled triggers, on-demand backfills, calculations, and rollup metadata.
6. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/): database retention period and query-time enforcement.

**Remember:** Multi-tier storage is reliable only when each tier has a clearly defined resolution, retention, schema, and set of statistics. InfluxDB 1.x uses RP + CQ; InfluxDB 2.x uses buckets + Flux Tasks; InfluxDB 3 Core can use the Downsampler plugin/trigger. Choose mergeable statistics (especially sum/count for mean), align timestamps consistently, allow recomputation of windows with late data, and let raw data expire only after rollups have been verified.
