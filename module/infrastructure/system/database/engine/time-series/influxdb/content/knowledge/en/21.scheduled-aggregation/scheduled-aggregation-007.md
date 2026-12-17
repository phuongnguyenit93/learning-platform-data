# Storing sum, count, min, and max for Mathematically Sound Further Aggregation

> **Chapter: Scheduled Aggregation.** This lesson belongs to module DATABASE_ENGINE_TIME_SERIES_INFLUXDB, helping learners organize and query time-series data for metrics, sensors, and events. It explains how to design scheduled aggregation data so rollups can continue from smaller windows to larger windows without distorting results. The focus is storing the four fundamental states sum, count, min, and max; understanding the operations needed to merge windows; and implementing them using Continuous Queries (CQs) in InfluxDB 1.x or Tasks/Flux in InfluxDB 2.x.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why storing only the average of each window is insufficient to compute an accurate average for a larger window.
2. Store sum, count, min, and max for each field and each time window.
3. Combine multiple smaller windows using the right operations: summing sums, summing counts, taking min of mins, and taking max of maxes.
4. Compute the combined average as total sum divided by total count.
5. Distinguish the count of present field values from the expected sample count based on collection cadence.
6. Design a rollup schema that preserves window timestamps and tags required for analysis.
7. Create a Continuous Query in InfluxDB OSS 1.x to write aggregated states to another retention policy.
8. Create a Task in InfluxDB OSS 2.x using Flux `aggregateWindow()` and `to()`.
9. Handle late-arriving data, backfills, empty windows, and task reruns.
10. Identify aggregations that cannot be merged accurately from sum/count/min/max alone.

## 2. Why Store Aggregated States?

Downsampling typically converts high-frequency raw data into fewer points to save storage and speed up queries. However, aggregated data often needs to be aggregated further.

Example:

- Raw: one point every 10 seconds.
- Tier 1 rollup: aggregated every 5 minutes.
- Tier 2 rollup: aggregated every 1 hour.
- Tier 3 rollup: aggregated every day.

If Tier 1 stores only `mean`, Tier 2 cannot always compute the true mean from child means. One 5-minute window may have 30 samples, while another has only 12 samples due to a device disconnect. Averaging those two means does not properly weight each sample.

Instead of storing only a single lossy result, store sufficient states so downstream aggregations can recombine them accurately.

For a numeric field within a tag group and a time window, store:

| Rollup Field | Meaning |
|---|---|
| `temperature_sum` | Sum of valid temperature values in the window |
| `temperature_count` | Number of non-NULL temperature values used in the sum |
| `temperature_min` | Minimum value in the window |
| `temperature_max` | Maximum value in the window |

From these four values, the system can recompute the sum, sample count, min, max, and average for any larger window without scanning all raw points.

## 3. Four Operations That Combine Accurately

Suppose a window contains valid values:

\[
X = \{x_1, x_2, \ldots, x_n\}
\]

The aggregated state of the window is:

\[
S = \sum_{i=1}^{n} x_i
\]

\[
N = n
\]

\[
m = \min(x_1, x_2, \ldots, x_n)
\]

\[
M = \max(x_1, x_2, \ldots, x_n)
\]

When combining multiple non-overlapping child windows, the new aggregated state is computed as:

\[
S_{\text{all}} = \sum_j S_j
\]

\[
N_{\text{all}} = \sum_j N_j
\]

\[
m_{\text{all}} = \min_j(m_j)
\]

\[
M_{\text{all}} = \max_j(M_j)
\]

The exact average across all samples:

\[
\bar{x}_{\text{all}} =
\begin{cases}
S_{\text{all}} / N_{\text{all}}, & N_{\text{all}} > 0 \\
\text{undefined}, & N_{\text{all}} = 0
\end{cases}
\]

These four states are associative under their respective operations. Therefore, multi-tier rollups remain exact, provided windows are not double-counted and each state represents the same field, tag group, and defined time range.

## 4. Example: Average of Averages Can Be Wrong

Suppose a sensor records temperatures over two 5-minute windows:

| Window | Samples | Sum | Count | Min | Max | Mean |
|---|---|---:|---:|---:|---:|---:|
| 08:00–08:05 | 10, 20, 30 | 60 | 3 | 10 | 30 | 20 |
| 08:05–08:10 | 40, 50 | 90 | 2 | 40 | 50 | 45 |

If you average the two means:

\[
(20 + 45) / 2 = 32.5
\]

This result is wrong because the first window had three samples and the second had two samples.

The correct way is to combine the states:

\[
S_{\text{all}} = 60 + 90 = 150
\]

\[
N_{\text{all}} = 3 + 2 = 5
\]

\[
m_{\text{all}} = \min(10, 40) = 10
\]

\[
M_{\text{all}} = \max(30, 50) = 50
\]

\[
\bar{x}_{\text{all}} = 150 / 5 = 30
\]

The true average is 30. If only the two means 20 and 45 were stored, there is no way to know which window held more samples. Storing sum and count retains enough information to compute a weighted average.

## 5. The Meaning of count Must Be Clearly Defined

`count` in a rollup is the number of valid field values included in the aggregation, not automatically the number of samples the device was expected to send.

For example, a sensor is configured to emit every 10 seconds. Over a 5-minute window, 30 samples may be expected. If `temperature_count = 24`, 6 samples may be missing, but only if:

- The 10-second sending schedule is confirmed.
- There was no maintenance window or intentional sensor shutdown.
- Time range and timestamp precision are right.
- The query did not filter out samples.
- Retention has not expired raw points.
- No duplicates or retries altered the count.

Thus, `temperature_count` answers "how many temperature values were included," whereas the collection schedule answers "how many samples ought to exist." The two quantities are related, not synonymous.

### 5.1. Per-Field Count

A point might carry `temperature_c` without carrying `humidity_pct`. Therefore, `count` should be tied to each field:

- `temperature_count` counts temperature values.
- `humidity_count` counts humidity values.

Do not use a single shared count for all fields if the source can emit fields asynchronously or with missing fields.

In InfluxQL, `COUNT(field)` counts non-NULL field values. In Flux, `count()` counts rows in each input table. Filter `_field` properly before calling `count()` so the count reflects the corresponding field.

## 6. Designing the Rollup Schema

A rollup measurement should store clearly named state fields and preserve the tags needed for filtering, grouping, or comparing.

Example measurement `sensor_environment_5m`:

| time | site | device_id | temperature_sum | temperature_count | temperature_min | temperature_max |
|---|---|---|---:|---:|---:|---:|
| 08:05 | hcm | s01 | 60 | 3 | 10 | 30 |
| 08:10 | hcm | s01 | 90 | 2 | 40 | 50 |
| 08:05 | hcm | s02 | 69 | 3 | 21 | 25 |
| 08:10 | hcm | s02 | 48 | 2 | 23 | 25 |

In this schema:

- `time` represents the window boundary, which must be consistent across all rollup tiers.
- `site` and `device_id` preserve group identity.
- The `sum`/`count`/`min`/`max` fields have consistent data types.
- Each measurement or bucket/RP can keep its own resolution and retention.

### 6.1. Do Not Drop Tags When Writing Aggregated Data

If a rollup merges all devices into one point without keeping `device_id`, you cannot later compute per-device min/max/sum. Similarly, if reporting by `site` is required and the rollup dropped `site`, that analytical dimension cannot be recovered.

Drop a tag only when you are certain no downstream tier needs that dimension. Conversely, retaining every tag can inflate cardinality; pick the dimensions actually required for reporting.

### 6.2. Name Fields to Reflect the Operation

Field names should indicate which state they hold:

- `temperature_sum` is not the average temperature.
- `temperature_count` is not the number of devices.
- `temperature_min` is the min of raw values in the window.
- `temperature_max` is the max of raw values in the window.

Do not name every field `temperature` and rely on external documentation to remember its meaning. Rollups may be consumed months later by dashboards, other tasks, or downstream pipelines.

## 7. Rules Table for Merging Smaller Windows into Larger Windows

| State in Smaller Window | Operation in Larger Window | Rationale |
|---|---|---|
| `sum` | `SUM(sum)` | The sum of sums equals the sum over all samples |
| `count` | `SUM(count)` | Total sample count is the sum of child sample counts |
| `min` | `MIN(min)` | Overall min is the min of child mins |
| `max` | `MAX(max)` | Overall max is the max of child maxes |
| `mean` | `SUM(sum) / SUM(count)` | Requires weighting by each window's sample count |

Example of a 1-hour rollup built from twelve 5-minute windows:

- `hour_sum = SUM(temperature_sum)`
- `hour_count = SUM(temperature_count)`
- `hour_min = MIN(temperature_min)`
- `hour_max = MAX(temperature_max)`
- `hour_mean = hour_sum / hour_count`

Do not compute `hour_min = MIN(temperature_sum)` or `hour_max = MAX(temperature_sum)`. Those are different fields and yield wrong results.

## 8. InfluxDB OSS 1.x: Continuous Queries Storing Aggregated States

In InfluxDB 1.x, a Continuous Query (CQ) is an InfluxQL query run automatically on a schedule that writes results to a destination measurement. A CQ requires:

- At least one aggregate function in `SELECT`.
- `INTO` to write results.
- `GROUP BY time()` to split into windows.
- Typically additional tag grouping to preserve individual series or analysis dimensions.

### 8.1. Preparing Retention Policies

Example database `sensors` keeping raw data for 7 days and rollups for 90 days:

```sql
CREATE DATABASE "sensors";

CREATE RETENTION POLICY "raw_7d"
ON "sensors"
DURATION 7d
REPLICATION 1
DEFAULT;

CREATE RETENTION POLICY "rollup_90d"
ON "sensors"
DURATION 90d
REPLICATION 1;

CREATE RETENTION POLICY "rollup_2y"
ON "sensors"
DURATION 730d
REPLICATION 1;
```

The example illustrates single-node InfluxDB OSS 1.x; `REPLICATION 1` creates no replicas on a single OSS instance. Verify that RPs exist and choose the right default RP before writing data.

### 8.2. Creating a 5-Minute CQ Storing All Four States

```sql
CREATE CONTINUOUS QUERY "cq_sensor_5m_state"
ON "sensors"
BEGIN
  SELECT
    SUM("temperature_c") AS "temperature_sum",
    COUNT("temperature_c") AS "temperature_count",
    MIN("temperature_c") AS "temperature_min",
    MAX("temperature_c") AS "temperature_max"
  INTO "rollup_90d"."sensor_5m"
  FROM "raw_7d"."sensor_environment"
  GROUP BY time(5m), *
END;
```

Explanation:

- The CQ runs automatically on database `sensors`.
- `GROUP BY time(5m)` creates 5-minute windows.
- `GROUP BY *` preserves source tags in the rollup output.
- `SUM`, `COUNT`, `MIN`, `MAX` emit the four state fields for `temperature`.
- `INTO "rollup_90d"."sensor_5m"` writes results to `sensor_5m` in the 90-day RP.
- Source and destination use separate RPs so raw and rollup data can have different retentions.

If `GROUP BY *` is omitted, source tags may be turned into fields in `INTO` data. When preserving tags to continue grouping by device/site, specify tag grouping explicitly.

### 8.3. 1-Hour CQ Reading from the 5-Minute Rollup

The second CQ consumes the states stored at the 5-minute tier:

```sql
CREATE CONTINUOUS QUERY "cq_sensor_1h_state"
ON "sensors"
RESAMPLE EVERY 1h FOR 2h
BEGIN
  SELECT
    SUM("temperature_sum") AS "temperature_sum",
    SUM("temperature_count") AS "temperature_count",
    MIN("temperature_min") AS "temperature_min",
    MAX("temperature_max") AS "temperature_max"
  INTO "rollup_2y"."sensor_1h"
  FROM "rollup_90d"."sensor_5m"
  GROUP BY time(1h), *
END;
```

The hourly CQ runs every hour and looks back over the last two hours. Resampling allows subsequent runs to recompute an hourly bucket if the upstream 5-minute CQ wrote late or late data arrived. Choose `FOR` based on actual latency; larger resample ranges increase re-read volume.

This is the key point of hierarchical aggregation:

- Hourly sum is the sum of 5-minute sums.
- Hourly count is the sum of 5-minute counts.
- Hourly min is the min of 5-minute mins.
- Hourly max is the max of 5-minute maxes.

Do not call `MEAN("temperature_mean")` over 5-minute means if sample counts across windows differ.

### 8.4. Computing Mean from 1-Hour States

Mean can be calculated when reading the rollup data:

```sql
SELECT
  SUM("temperature_sum") / SUM("temperature_count")
    AS "temperature_mean"
FROM "rollup_2y"."sensor_1h"
WHERE time >= '2026-12-07T00:00:00Z'
  AND time <  '2026-12-08T00:00:00Z'
GROUP BY time(1d), "site", "device_id";
```

Here `SUM(sum) / SUM(count)` produces the weighted average from child states. If `temperature_count` is 0 or missing, the mean is undefined; do not substitute 0.

### 8.5. When Does a CQ Run?

Basic CQs run at the time boundaries of `GROUP BY time()`. With a 5-minute window, the CQ executes every 5 minutes and processes the corresponding recent interval. InfluxDB generates the time range automatically at runtime; do not add `WHERE time` to a basic CQ. Any user-supplied time range in a basic CQ's `WHERE` clause is ignored.

To run more frequently or re-read prior windows for late data, use the advanced syntax:

```sql
CREATE CONTINUOUS QUERY "cq_sensor_5m_resample"
ON "sensors"
RESAMPLE EVERY 5m FOR 15m
BEGIN
  SELECT
    SUM("temperature_c") AS "temperature_sum",
    COUNT("temperature_c") AS "temperature_count",
    MIN("temperature_c") AS "temperature_min",
    MAX("temperature_c") AS "temperature_max"
  INTO "rollup_90d"."sensor_5m"
  FROM "raw_7d"."sensor_environment"
  GROUP BY time(5m), *
END;
```

`EVERY 5m` sets a 5-minute schedule; `FOR 15m` tells the CQ to look back 15 minutes. This allows prior buckets to be recomputed if data arrives late within the resample span. `FOR` must be long enough—at least equal to the execution interval or `GROUP BY` interval per CQ rules.

Do not create two CQs with the same output/field and overlapping schedules/ranges without coordination. If multiple tasks write to the same measurement, tag set, timestamp, and field, writes can overwrite each other per TSM duplicate-point semantics.

### 8.6. Backfilling Historical Data

Basic CQs process real-time data; they do not automatically scan history prior to CQ creation. To build rollups for older data, run a one-time `SELECT INTO` with an explicit time range:

```sql
SELECT
  SUM("temperature_c") AS "temperature_sum",
  COUNT("temperature_c") AS "temperature_count",
  MIN("temperature_c") AS "temperature_min",
  MAX("temperature_c") AS "temperature_max"
INTO "rollup_90d"."sensor_5m"
FROM "raw_7d"."sensor_environment"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time <  '2026-12-07T00:00:00Z'
GROUP BY time(5m), *;
```

Execute backfills in time chunks if data volume is large. Avoid running backfill and real-time CQ concurrently over the same range unless duplicate writes and updates are controlled.

## 9. InfluxDB OSS 2.x: Tasks with Flux

InfluxDB OSS 2.x uses Tasks to run Flux scripts automatically on a schedule. A Task typically has three parts:

1. Data source: `from()`, `range()`, and `filter()`.
2. Processing: `aggregateWindow()` or Flux transformations.
3. Destination: `to()` writing results into another bucket.

### 9.1. Configuring the Task Schedule

A task can run via `every` or a `cron` expression; the two options are mutually exclusive. `offset` delays execution while preserving the task's time range, useful when data can arrive late.

Example:

```flux
option task = {
    name: "sensor-5m-statistics",
    every: 5m,
    offset: 2m,
}
```

The task is scheduled every 5 minutes and executes 2 minutes late to allow extra time for data arrival. The task scheduler does not guarantee exact-second start times; monitor task run logs and handle failed runs.

### 9.2. Creating Four aggregateWindow Branches

Assume raw data lives in bucket `sensors_raw`, measurement `sensor_environment`, field `temperature_c`, and tags `site` and `device_id`. The task below computes all four states:

```flux
option task = {
    name: "sensor-5m-statistics",
    every: 5m,
    offset: 2m,
}

data =
    from(bucket: "sensors_raw")
        |> range(start: -task.every)
        |> filter(fn: (r) =>
            r._measurement == "sensor_environment" and
            r._field == "temperature_c"
        )

sumRows =
    data
        |> aggregateWindow(every: 5m, fn: sum, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_5m",
            _field: "temperature_sum",
        }))

countRows =
    data
        |> aggregateWindow(every: 5m, fn: count, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_5m",
            _field: "temperature_count",
        }))

minRows =
    data
        |> aggregateWindow(every: 5m, fn: min, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_5m",
            _field: "temperature_min",
        }))

maxRows =
    data
        |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_5m",
            _field: "temperature_max",
        }))

union(tables: [sumRows, countRows, minRows, maxRows])
    |> to(
        bucket: "sensors_rollup",
        org: "my-org",
        tagColumns: ["site", "device_id"],
    )
```

Explanation:

- `range(start: -task.every)` reads the most recent interval per the task schedule.
- `filter()` selects only the measurement and field to aggregate.
- `aggregateWindow()` splits data into 5-minute windows and runs the function on each window.
- `sum`, `count`, `min`, `max` create four separate branches.
- `map()` renames `_measurement` and `_field` to store explicit state names.
- `union()` merges the four branches into one stream.
- `to()` writes results to the rollup bucket.
- `tagColumns` should list the tags to preserve. If the source has extra tags like `region` or `rack`, add them to the list.

In Flux, `from()` returns data in table groups typically partitioned by measurement, field, and tag set. Do not merge devices into one shared group if per-device rollups are needed.

### 9.3. Timestamp of aggregateWindow

By default, `aggregateWindow()` uses `_stop` of the window as `_time` for the aggregated output. Thus, an 08:00–08:05 window is normally timestamped 08:05. Keep this convention consistent across rollup tiers.

If you alter `timeSrc`, or use start-of-window timestamps in one task and end-of-window timestamps in another, points can shift across buckets when querying or rolling up further. Choose one convention and apply it consistently.

### 9.4. Creating the Task

Save the Flux script to a file, e.g., `sensor-5m-statistics.flux`, then create the Task:

```bash
influx task create --file sensor-5m-statistics.flux
```

The CLI uses the active host, organization, and token configuration; if unset, pass appropriate connection flags. Tasks can also be managed via UI or API. The token needs read permission on the source bucket and write permission on the destination bucket.

### 9.5. 1-Hour Rollup from the 5-Minute Bucket

The second-tier task reads state fields from bucket `sensors_rollup`:

```flux
option task = {
    name: "sensor-1h-statistics",
    every: 1h,
    offset: 5m,
}

data =
    from(bucket: "sensors_rollup")
        |> range(start: -task.every)
        |> filter(fn: (r) =>
            r._measurement == "sensor_environment_5m"
        )

sumRows =
    data
        |> filter(fn: (r) => r._field == "temperature_sum")
        |> aggregateWindow(every: 1h, fn: sum, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_1h",
            _field: "temperature_sum",
        }))

countRows =
    data
        |> filter(fn: (r) => r._field == "temperature_count")
        |> aggregateWindow(every: 1h, fn: sum, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_1h",
            _field: "temperature_count",
        }))

minRows =
    data
        |> filter(fn: (r) => r._field == "temperature_min")
        |> aggregateWindow(every: 1h, fn: min, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_1h",
            _field: "temperature_min",
        }))

maxRows =
    data
        |> filter(fn: (r) => r._field == "temperature_max")
        |> aggregateWindow(every: 1h, fn: max, createEmpty: false)
        |> map(fn: (r) => ({
            r with
            _measurement: "sensor_environment_1h",
            _field: "temperature_max",
        }))

union(tables: [sumRows, countRows, minRows, maxRows])
    |> to(
        bucket: "sensors_hourly",
        org: "my-org",
        tagColumns: ["site", "device_id"],
    )
```

At the hourly tier:

- `sum` is aggregated with `sum`.
- `count` is also aggregated with `sum`, because each `count` point is the sample count in a 5-minute window.
- `min` is aggregated with `min`.
- `max` is aggregated with `max`.

Do not use `mean` on `temperature_sum` or `temperature_count`. Do not use `sum` on `temperature_min` or `temperature_max`.

## 10. Task Schedule, Time Range, and Late-Arriving Data

Three concepts must remain separate:

| Component | Role |
|---|---|
| `every` or `cron` | Defines when the task is scheduled to run |
| `range()` | Defines the input data read by the task |
| `aggregateWindow(every:)` | Defines the size of the aggregation windows |

For example, a Task running every hour with `aggregateWindow(every: 5m)` can produce twelve 5-minute windows in a one-hour range. The execution schedule does not dictate the bucket size.

### 10.1. Offset to Wait for Late-Arriving Data

If devices transmit over cellular networks, data can arrive several minutes late. A task running right at a time boundary may not yet see all points from the just-ended window.

Use `offset` to delay execution:

```flux
option task = {
    name: "sensor-hourly-late-data",
    every: 1h,
    offset: 10m,
}
```

`offset` delays when the task runs while preserving its original time range. It does not substitute for selecting a wide enough `range()`. If data can arrive 30 minutes late yet the task only re-reads a 5-minute window, late points can still be missed.

### 10.2. Reprocessing and Idempotence

To fix previously created rollups, you can rerun a time range. When output uses the same measurement, tag set, timestamp, and field keys, deterministic recomputation updates the corresponding point fields in TSM.

For safe reprocessing:

- Use identical time window boundaries.
- Use identical tag dimensions and field names.
- Ensure a window is not counted twice in the same summation.
- Never add old rollups back onto themselves.
- Avoid two different tasks writing competing results to the same field and timestamp.
- Spot-check windows before and after reprocessing.

Idempotence means rerunning the same computation over the same raw range produces the exact same destination state; it does not mean every incremental addition onto existing data is safe.

## 11. Empty Windows and Missing Data

Having no points in a window is different from a window whose sum is 0.

Examples:

- No temperature points: zero samples to compute from.
- Two points `-2` and `2`: sum is 0, count is 2.
- One point `0`: sum is 0, count is 1.

All three situations yield sum = 0 (or none) in superficial displays, yet their counts and data meanings differ completely.

In a basic InfluxQL CQ, if no data exists in a time interval, the CQ writes no output for that interval. In Flux, `aggregateWindow(createEmpty: false)` produces no output rows for empty windows. If missing intervals must be represented, explicitly design gap-filling logic and quality states.

Do not automatically apply `fill(0)` to every rollup. When data is missing, writing 0 can mislead dashboards into showing that the sensor measured zero. Preserve gaps or record an explicit quality flag to distinguish `no_sample`, `sensor_error`, and `measured_zero`.

## 12. Aggregations That Cannot Be Merged Using sum/count/min/max Alone

The four states in this lesson suffice to compute exact sum, count, min, max, and mean. They are not sufficient to compute every other statistic accurately.

| Higher-Tier Metric Needed | Derivable from sum/count/min/max? | Notes |
|---|---|---|
| Sum | Yes | Sum child sums |
| Count | Yes | Sum child counts |
| Min | Yes | Min of child mins |
| Max | Yes | Max of child maxes |
| Mean | Yes | Total sum divided by total count |
| Median | No | Requires raw values or a suitable distribution structure |
| Percentile | No | Cannot combine child percentiles to obtain overall percentile |
| Distinct count | No | Summing child distinct counts may double-count identical values across windows |
| Variance/stddev | Not from these four alone | Requires extra sufficient state such as count, sum, and sum of squares, or a stable mergeable algorithm |
| Histogram | Conditionally | Must preserve counts across identical bins and boundary rules |

If multi-tier percentiles are needed, consider retaining mergeable histograms or sketches from an appropriate library/method. Do not assume `P95_hour = MAX(P95_5m)` or the mean of child P95s.

For variance/stddev, do not keep only min/max and mean. If accurate and numerically stable computation is required, pick a mergeable stateful algorithm (such as Welford/Chan) and store count, mean, and M2 as defined by the algorithm.

## 13. Counter Metrics Require Separate Semantics

Not every numeric field should be aggregated with `sum`.

For instance, `requests_total` is a cumulative counter since process startup. Reading values 100, 110, 125 and summing them to 335 does not yield the number of requests generated in the interval; the counter already holds the cumulative total.

For counters, you generally compute the delta/increase between observations, handle resets on process restart, and then aggregate those deltas over time windows. Never sum raw cumulative counter values as a substitute for `increase`.

For gauges like temperature, CPU utilization, or queue depth, `sum` can be useful in specific calculations, though `mean`/`min`/`max` are usually more intuitive. Define metric semantics before selecting rollup states.

## 14. Retention and Execution Order of Rollup Tiers

A pipeline typically has these tiers:

| Tier | Example Resolution | Illustrative Retention | Role |
|---|---:|---:|---|
| Raw | 10 seconds | 7 days | Detailed investigation |
| Rollup 1 | 5 minutes | 90 days | Operational dashboards |
| Rollup 2 | 1 hour | 2 years | Trend analysis |
| Rollup 3 | 1 day | 5 years | Long-term reporting |

Ensure:

- Raw data remains available long enough for CQs/Tasks to read and finish.
- An upstream rollup tier finishes writing before the downstream tier reads it.
- Downstream tasks can use a larger offset to wait for upstream completion.
- A backfill schedule exists for failed or paused tasks.
- Destination bucket/RP retention is long enough for analytical goals.

If raw retention is only 24 hours yet a downsampling task stops for 3 days, raw data can expire before being aggregated. Alert on task failures and inter-tier lag.

## 15. Verifying Rollup Results

Do not just check that the task reports `success`. Reconcile outputs against raw data over sample time windows.

### 15.1. Verifying count and sum

For one device and one window:

- Query raw points in the window.
- Compute sum and count directly.
- Query the rollup for the same timestamp/tags.
- Compare sum/count.

### 15.2. Verifying min and max

Choose windows containing negative/positive values, outliers, and sparse data. Compare raw min/max against the rollup to detect wrong group keys or field filters.

### 15.3. Verifying Weighted Average

Compute:

\[
\text{mean}_{raw} = \frac{\sum x_i}{N}
\]

and:

\[
\text{mean}_{rollup} =
\frac{\sum_j S_j}{\sum_j N_j}
\]

The two values must match within an appropriate floating-point tolerance. If unweighted averages of child means were used, this check exposes the error whenever window sample counts differ.

### 15.4. Verifying Window Boundaries

Use points lying exactly on boundaries like `08:05:00Z` to verify they belong to only one window. Compare output timestamps between CQs and Tasks, as InfluxQL time buckets and Flux `aggregateWindow` represent start/end-of-window timestamps differently unless configured identically.

## 16. Common Errors and Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| Hourly average is wrong | Took unweighted mean of 5-minute means | Store sum/count and compute total sum divided by total count |
| Hourly count unusually low or high | Count did not filter the right field or counted multiple fields | Filter field individually and use its corresponding count |
| Higher-tier min/max is wrong | Took min/max of `sum` or `mean` field | Take min of mins, max of maxes |
| Tags lost in CQ output | Did not group by tags | Use `GROUP BY time(...), *` or list tags |
| Task writes all devices into one series | Group key stripped before aggregation | Preserve required tag columns through the pipeline |
| Rollup has shifted timestamps | Inconsistent windowing/`timeSrc` | Standardize window alignment and output timestamps |
| Late-arriving data omitted | Task/CQ only processes just-closed window | Use `offset`/`RESAMPLE FOR` and reprocess affected ranges |
| No rollup for empty window | No input data | Normal behavior; do not default to filling 0 |
| Task fails while raw approaches expiration | Task schedule or downstream stalled | Alert on errors, extend raw retention, or backfill early |
| Backfill doubles totals | Merged old results onto old rollup instead of rewriting point identity | Use raw source, redefine window and output |
| Counter sum is huge | Summed cumulative counter snapshots | Compute reset-aware increase/delta before rolling up |
| Daily percentile is wrong | Combined child percentiles via mean/max | Use raw data or mergeable histograms/sketches |

## 17. Practice Exercises with Solutions

### Exercise 1 — Merging Two Windows

Window A has `sum=120, count=10, min=4, max=20`. Window B has `sum=40, count=2, min=15, max=25`. Compute the merged state.

**Solution:**

- Sum = `120 + 40 = 160`.
- Count = `10 + 2 = 12`.
- Min = `min(4, 15) = 4`.
- Max = `max(20, 25) = 25`.
- Mean = `160 / 12 = 13.3333...`

### Exercise 2 — Why Is Mean of Means Wrong?

Window A has `mean=10` and `count=100`. Window B has `mean=20` and `count=1`. Compute the overall mean.

**Solution:**

- Sum A = `10 × 100 = 1000`.
- Sum B = `20 × 1 = 20`.
- Total count = `101`.
- Overall mean = `1020 / 101 ≈ 10.099`.

Simple average `(10 + 20) / 2 = 15` is wrong.

### Exercise 3 — Choosing Operations for Each State

When merging twelve 5-minute windows into one hour, choose the right operation.

**Answer:**

- `sum`: `SUM`.
- `count`: `SUM`.
- `min`: `MIN`.
- `max`: `MAX`.
- `mean`: `SUM(sum) / SUM(count)`.

### Exercise 4 — Count Does Not Equal Expected Samples

A device sends every 10 seconds, yet the 5-minute window count is 24.

**Answer:** `count` indicates 24 field values were included. You can conclude 6 samples are missing only after confirming the sending schedule, time range, device status, and filter conditions.

### Exercise 5 — Window with Sum Equal to 0

One window has two values `-5` and `+5`. Another window has no points. Can both display `sum=0`?

**Answer:** They should not be represented identically. The first window has `sum=0` and `count=2`; the second window has no aggregated state because there are no samples. Do not fill `0` unless its meaning is defined.

### Exercise 6 — Does a CQ Need WHERE time?

**Answer:** Basic CQs generate their time range automatically at execution time. User-specified time ranges in a basic CQ's `WHERE` clause are ignored. Use `RESAMPLE EVERY/FOR` to alter the schedule and processing span; use a separate `SELECT INTO` to backfill.

### Exercise 7 — Hourly Flux Task with 5-Minute aggregateWindow

How many windows will the task produce if the range covers one full hour?

**Answer:** Twelve 5-minute windows. Task `every` is the run schedule; `aggregateWindow(every: 5m)` is the window width.

### Exercise 8 — Late-Arriving Data

A sensor can report 8 minutes late. Can a task running right on the 5-minute boundary miss data?

**Answer:** Yes. Use a sufficient `offset` to wait for data arrival, or reprocess the prior window with an appropriate range. Check task logs and run a backfill if data arrives past the resample span.

### Exercise 9 — Hourly Percentile

Can you compute hourly P95 by averaging the P95s of twelve 5-minute windows?

**Answer:** No. Percentiles do not have simple associativity like sum/count/min/max. Raw data or a mergeable histogram/sketch is required.

### Exercise 10 — Counter Increasing from 100 to 125

Should you store `sum=225` for two counter observations?

**Answer:** No, if the goal is the number of events generated. You must compute the delta/increase, handle counter resets, and then aggregate the deltas.

## 18. Multi-Tier Rollup Implementation Checklist

- [ ] Determined whether the field is a gauge, counter, or event count.
- [ ] Defined `count` as the number of valid field values.
- [ ] Stored `sum` and `count` separately for every field needing an average.
- [ ] Stored `min` and `max` of raw values in each window.
- [ ] Next tier uses `SUM(sum)`, `SUM(count)`, `MIN(min)`, `MAX(max)`.
- [ ] Mean is computed from total sum divided by total count.
- [ ] Never use mean of means when window counts vary.
- [ ] Preserved tag dimensions needed for reporting in downstream tiers.
- [ ] Standardized representative window timestamps.
- [ ] CQ includes `GROUP BY time()` and appropriate tag grouping.
- [ ] Flux Task filters the right measurement/field and preserves the group key.
- [ ] Task `offset`/resample matches data latency.
- [ ] Backfill procedure exists for failed tasks or late-arriving data.
- [ ] Raw retention is long enough for downstream tiers to process.
- [ ] Do not fill `0` for empty windows if zero is a valid measured value.
- [ ] Defined how median, percentiles, distinct counts, and variance are handled.
- [ ] Tested sum/count/min/max/mean against raw samples.
- [ ] Monitoring exists for tasks/CQs, written window counts, and last run time.
- [ ] Avoided two competing tasks writing the same output field/time/tag.
- [ ] Documented the schema and semantics of every rollup field.

## 19. Version Scope

This lesson focuses on scheduled aggregation in InfluxDB 1.x and 2.x:

- **InfluxDB OSS 1.x:** uses InfluxQL Continuous Queries, `GROUP BY time()`, `INTO`, retention policies, and advanced `RESAMPLE EVERY/FOR`.
- **InfluxDB OSS 2.x:** uses Flux Tasks with `option task`, `range()`, `aggregateWindow()`, and `to()` to write to rollup buckets.
- **InfluxDB 3:** has a different query/storage engine and processing mechanisms; do not apply 1.x/2.x CQs/Flux Tasks verbatim to Core. When implementing scheduled processing on 3.x, check the exact product, edition, and version-specific documentation.

InfluxData OSS 1.x and 2.x documentation may reference older releases. Verify your actual release, Flux version, CLI version, and task service behavior before promoting scripts to production.

## 20. Conclusion

Multi-tier rollups are accurate only when mergeable states are stored. For each field and each window, store `sum`, `count`, `min`, and `max`. When combining smaller windows, sum the sums, sum the counts, take the min of mins, and take the max of maxes. Averages must be computed as total sum divided by total count; a simple average of child averages is valid only when all windows have identical sample counts.

In InfluxDB 1.x, Continuous Queries generate rollups via InfluxQL and write via `INTO`. In InfluxDB 2.x, Tasks use Flux to read, `aggregateWindow`, and write to a destination bucket. Both must preserve tag dimensions, window timestamps, handle late-arriving data, and have a backfill plan. Having no data in a window does not mean sum equals zero; statistics such as percentiles, distinct counts, and variance require other sufficient states for accurate rollups.

## Official InfluxData References

1. InfluxDB OSS 1.x — Downsample and retain data, Continuous Queries and downsampling across retention policies: https://docs.influxdata.com/influxdb/v1/guides/downsample_and_retain/
2. InfluxDB OSS 1.x — InfluxQL Continuous Queries, execution schedule, GROUP BY time, RESAMPLE EVERY/FOR, tag preservation, and backfill: https://docs.influxdata.com/influxdb/v1/query_language/continuous_queries/
3. InfluxDB OSS 1.x — InfluxQL functions, semantics of COUNT, SUM, MIN, and MAX: https://docs.influxdata.com/influxdb/v1/query_language/functions/
4. InfluxDB OSS 2.x — Get started with InfluxDB tasks, task options, range, aggregateWindow, and to: https://docs.influxdata.com/influxdb/v2/process-data/get-started/
5. InfluxDB OSS 2.x — Task configuration options, every, cron, and offset: https://docs.influxdata.com/influxdb/v2/process-data/task-options/
6. InfluxDB OSS 2.x — Downsample data in an InfluxDB task, downsampling tasks and late data: https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/
7. Flux — aggregateWindow() function, timeSrc, createEmpty, and aggregate function: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/
8. Flux — to() function, output structure, and tag columns: https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/outputs/to/
9. InfluxDB OSS 2.x — Create a task, creating Tasks via API: https://docs.influxdata.com/influxdb/v2/process-data/manage-tasks/create-task/
