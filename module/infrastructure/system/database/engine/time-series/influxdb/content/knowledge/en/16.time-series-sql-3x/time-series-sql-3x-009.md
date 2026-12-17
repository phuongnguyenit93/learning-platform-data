# Percentiles, Deviations, and Series Statistics with Supported Functions

## Objective: Reading Data Distributions Instead of Only Averages

An API monitoring dashboard might report an average latency of only 80 ms while users frequently hit multi-second slow requests. A vibration sensor might show a steady average while occasionally spiking sharply. A server cluster might share the same average CPU load while variance across hosts differs dramatically. These scenarios require more than `AVG()`:

- **Percentiles** indicate the threshold at or below which a given proportion of observations fall. P95 is commonly used to track tail latency.
- **Median** describes the middle value and is less skewed by a handful of outliers than the mean.
- **Variance and standard deviation** describe how widely data is dispersed around the mean.
- **Window functions** calculate statistics per group or time frame while preserving every row to track changes.
- **DATE_BIN()** splits time series into fixed buckets, enabling separate P95, median, and deviation calculations for each interval.

This lesson belongs to the **Time-Series SQL (3.x)** chapter of the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module. Examples focus on InfluxDB 3 Core SQL and functions published in Core documentation. Function sets can vary by edition and version; verify documentation for your exact environment before promoting queries to production.

After this lesson, you will be able to:

1. Distinguish percentile thresholds from per-row percentile ranks.
2. Compute P50, P90, P95, and P99 using supported percentile functions.
3. Choose exact median or approximate percentiles suited to dataset size.
4. Select `stddev_pop()` vs. `stddev_samp()` according to dataset semantics.
5. Compute statistics per device, site, and time bucket using `GROUP BY`.
6. Use `OVER (PARTITION BY ... ORDER BY ...)` to compute windowed statistics without collapsing individual points.
7. Properly interpret sample coverage, outliers, `NULL`s, units, and statistical computation cost.

## 1. Why Is the Mean Not Enough?

Suppose an API logs latencies for 10 requests (ms):

```text
18, 20, 21, 22, 23, 24, 25, 27, 31, 900
```

The mean is `111.1 ms` because the final `900 ms` request pulls the average up. The median is the average of the two middle values, `23.5 ms`. These two numbers tell different stories:

- The mean reflects the aggregate magnitude of all observations and is sensitive to extreme values.
- The median reflects the center position of the distribution and is more resilient to a few outliers.
- P95/P99 focus on the distribution tail, useful for understanding the experience of slow requests.
- Standard deviation tells you how tightly or widely observations cluster around the mean.

| Statistic | Question | Interpretation |
|---|---|---|
| `AVG()` / `MEAN()` | What is the average value? | Mean of observations |
| `MEDIAN()` | What is the middle value? | Median |
| P95 | Which threshold covers roughly 95% of observations? | Roughly 5% of observations lie above it |
| P99 | Which threshold covers roughly 99% of observations? | Inspects the very slow/extreme tail |
| `STDDEV_POP()` | Dispersion of the entire set under study? | Population standard deviation |
| `STDDEV_SAMP()` | Estimated dispersion from a sample? | Sample standard deviation |

No single statistic is best for every question. Operational dashboards typically combine P95, median, mean, sample count, and a dispersion metric to prevent misinterpretation.

## 2. What Is a Percentile?

A percentile divides a sorted distribution into 100 parts by relative position. P95 is the threshold value at or below which roughly 95% of observations fall, while roughly 5% lie above it. P50 corresponds to the median by position.

Request latency example:

| Metric | Illustrative Value | Meaning |
|---|---:|---|
| P50 | 42 ms | Half of requests do not exceed 42 ms |
| P90 | 115 ms | Roughly 90% of requests do not exceed 115 ms |
| P95 | 180 ms | Roughly 95% of requests do not exceed 180 ms |
| P99 | 640 ms | Roughly 99% of requests do not exceed 640 ms |

These figures are illustrative. When percentiles are estimated, the threshold does not necessarily match an exact observed sample; interpolation rules and algorithms affect the output.

### 2.1. P95 Does Not Mean the System Is Healthy 95% of the Time

P95 is computed over the **selected set of observations**. If a query filters `service = 'checkout'` over a 5-minute span, P95 describes the latency distribution of checkout requests present in that set. It does not by itself state:

- That the system performed well 95% of the day.
- That 95% of users are satisfied.
- That 95% of devices are operational.
- That 95% of all system-wide requests stay below the threshold, if the query filtered out other services or request types.

Always define the population: which requests, which devices, which sites, which time range, and which exclusions apply.

### 2.2. Percentile vs. Percentile Rank

Two concepts are frequently confused:

- `APPROX_PERCENTILE_CONT(0.95)`: returns the **P95 threshold value** of the set.
- `PERCENT_RANK()` or `CUME_DIST()`: returns the **relative position of each row** within the distribution.

If you need to know what the P95 latency is in milliseconds, use a percentile aggregate function. If you need to tag each observation with its relative rank inside a group, use a window ranking function.

## 3. Percentile and Statistical Functions Supported by InfluxDB 3 Core

InfluxDB 3 Core SQL aggregate documentation lists these directly relevant functions:

| Function | Role | Notes |
|---|---|---|
| `median(expression)` | Median | Supported median aggregate |
| `approx_median(expression)` | Approximate median | Alias for approximate percentile at `0.5` |
| `approx_percentile_cont(p) WITHIN GROUP (ORDER BY expression)` | Approximate percentile | Uses t-digest; `p` lies in `[0, 1]` |
| `approx_percentile_cont_with_weight(weight, p) WITHIN GROUP (ORDER BY expression)` | Weighted approximate percentile | Used when each value represents differing observation counts |
| `stddev(expression)` | Standard deviation | Explicit population/sample variants exist |
| `stddev_pop(expression)` | Population standard deviation | Divides by population size |
| `stddev_samp(expression)` | Sample standard deviation | Estimates population dispersion from a sample |
| `var(expression)` | Variance | Population/sample variants exist |
| `var_pop(expression)` | Population variance | Square of population standard deviation |
| `var_samp(expression)` | Sample variance | Square of sample standard deviation |

`approx_percentile_cont` and `approx_percentile_cont_with_weight` use ordered-set aggregate syntax `WITHIN GROUP (ORDER BY ...)`. Do not substitute syntax from InfluxQL or another SQL engine without verifying.

**Support scope:** this list is based on InfluxDB 3 Core documentation. Do not assume every function exists with identical syntax and runtime behavior in InfluxDB 1.x, InfluxDB 2.x, InfluxDB 3 Enterprise, or Cloud services.

## 4. Computing Approximate Percentiles with t-digest

### 4.1. Syntax

```sql
approx_percentile_cont(percentile [, centroids])
    WITHIN GROUP (ORDER BY expression)
```

Where:

- `percentile`: fraction from `0` to `1`, not on a `0` to `100` scale.
- `centroids`: number of centroids used in t-digest; defaults to `100`.
- `expression`: numeric column or expression whose percentile is computed.

Example:

```sql
SELECT
    approx_percentile_cont(0.50)
        WITHIN GROUP (ORDER BY latency_ms) AS p50_ms,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
    approx_percentile_cont(0.99)
        WITHIN GROUP (ORDER BY latency_ms) AS p99_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL;
```

The output is one aggregate row for the filtered requests. Columns `p50`, `p95`, and `p99` share the same unit as `latency_ms`.

### 4.2. Why Is It Approximate?

t-digest is a distribution summary structure that computes percentiles across large numbers of values without sorting and retaining all raw data like a naive exact computation. The function returns an approximate result; accuracy depends on the data and centroid configuration.

According to Core documentation:

- Defaults to `100` centroids.
- Increasing centroids can improve result accuracy.
- Increasing centroids consumes more memory during computation.
- When the number of distinct values does not exceed the centroid count, exact results can be expected.

Do not interpret `centroids = 200` as "200% accuracy" or a guaranteed maximum percentage error. It is a size parameter for the t-digest structure, not a strict percentile error bound.

### 4.3. Choosing the Number of Centroids

| Setting | Trade-off | When to Test |
|---|---|---|
| Default `100` | Lower memory, accuracy suitable for most dashboards | Baseline starting point |
| `200` or `300` | Can improve accuracy, uses more memory | P95/P99 directly drives operational decisions |
| Higher still | Higher cost; gains must be measured empirically | Only when benchmarks prove it necessary |

Example specifying `200` centroids:

```sql
SELECT
    approx_percentile_cont(0.99, 200)
        WITHIN GROUP (ORDER BY latency_ms) AS p99_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL;
```

Compare results against `median()`, small sortable samples checked directly, or an independent analytical pipeline over the same dataset. Use identical filters, time ranges, and `NULL` handling when comparing.

### 4.4. Median and Approximate Median

`median(expression)` returns the median; `approx_median(expression)` is an alias for `approx_percentile_cont(0.5) WITHIN GROUP (ORDER BY expression)`.

```sql
SELECT
    median(latency_ms) AS median_ms,
    approx_median(latency_ms) AS approx_median_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL;
```

`median` fits when a central statistic insensitive to outliers is needed. `approx_median` fits when you want the same t-digest family used by approximate percentiles. Do not assume the two are guaranteed identical on large datasets.

### 4.5. Weighted Percentiles

Some pipelines write pre-aggregated histograms: each row stores a representative value and its observation count. You can use `approx_percentile_cont_with_weight()` when the weight genuinely represents how many times the value occurred:

```sql
SELECT
    service,
    approx_percentile_cont_with_weight(
        request_count,
        0.95
    ) WITHIN GROUP (ORDER BY bucket_upper_ms) AS weighted_p95_ms
FROM latency_histogram
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND request_count > 0
GROUP BY service;
```

In this example, `request_count` is the count of observations represented by `bucket_upper_ms`. This remains an approximation based on bucket representatives; it cannot reconstruct the distribution inside already-merged buckets. Never pass arbitrary weight columns such as CPU, bytes, or duration in place of observation counts without a clear statistical definition.

## 5. Standard Deviation and Variance

### 5.1. What Does Standard Deviation Represent?

Standard deviation measures how widely values spread around the mean. A small standard deviation means observations cluster tightly near the mean; a large standard deviation means they spread further apart.

For example, two sensors both have a mean of `25°C`:

| Sensor | Values | Mean | Spread |
|---|---|---:|---|
| sensor-A | 24.8, 25.0, 25.1, 25.1 | 25.0 | Low |
| sensor-B | 18.0, 23.0, 27.0, 32.0 | 25.0 | High |

Looking only at the mean misses that `sensor-B` swings far more wildly.

### 5.2. Population Standard Deviation

When the queried data constitutes the complete set of observations your question describes, use `stddev_pop(expression)`.

\[
\sigma = \sqrt{\frac{\sum_{i=1}^{N}(x_i-\mu)^2}{N}}
\]

Where `N` is the population observation count and `μ` is that population's mean.

### 5.3. Sample Standard Deviation

When the data is a sample used to estimate dispersion of a broader process, use `stddev_samp(expression)`.

\[
s = \sqrt{\frac{\sum_{i=1}^{n}(x_i-\bar{x})^2}{n-1}}
\]

The `n - 1` denominator corrects the sample variance estimate. On the same dataset with at least two values, sample standard deviation is slightly larger than population standard deviation.

A frame containing only one valid value cannot estimate sample standard deviation; the result may be `NULL`. When building rolling-SD alerts, verify a minimum sample count in the frame before judging stability.

### 5.4. Choosing Functions Explicitly

| Function | Interpretation | Example |
|---|---|---|
| `stddev_pop(cpu_pct)` | Standard deviation of all CPU samples in the bucket | All readings in the bucket are the complete target set |
| `stddev_samp(cpu_pct)` | Estimate of CPU process standard deviation from samples | Readings are samples of broader behavior |
| `var_pop(cpu_pct)` | Population variance | Unit is original unit squared |
| `var_samp(cpu_pct)` | Sample variance | Unit is original unit squared |
| `stddev(cpu_pct)` | General standard deviation provided | Prefer explicit `_pop` or `_samp` variants when semantics matter |

Core documentation provides `stddev`, `stddev_pop`, `stddev_samp`, `var`, `var_pop`, and `var_samp`. In statistically meaningful reports, prefer `_pop` or `_samp` names so readers know the exact assumption.

### 5.5. Units and Interpretation

If `cpu_pct` is measured in percent:

- Mean has units of CPU percent.
- Standard deviation also has units of CPU percentage points.
- Variance has units of percentage points squared.

If latency is measured in milliseconds:

- `stddev_samp(latency_ms)` has units of milliseconds.
- `var_samp(latency_ms)` has units of milliseconds squared.

Do not directly compare variances of two fields with different units. For human interpretation, standard deviation is more intuitive because it shares the raw data's unit.

### 5.6. Standard Deviation Is Not a Perfect Outlier Metric

Standard deviation is sensitive to outliers because it squares distances from the mean. For heavily skewed or long-tailed distributions (like latency), inspect median and percentiles as well. A system with very high P99 may exhibit a large standard deviation, yet standard deviation alone does not reveal where the tail lies.

## 6. Combining Percentiles and Deviations by Device or Site

Aggregate functions return one row per SQL group. Grouping by `device` gives each device its own statistics:

```sql
SELECT
    site,
    device,
    COUNT(*) AS sample_count,
    AVG(temperature_c) AS mean_c,
    median(temperature_c) AS median_c,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY temperature_c) AS p95_c,
    stddev_pop(temperature_c) AS stddev_c
FROM environment
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL
GROUP BY site, device
ORDER BY site, device;
```

This query delivers mean, median, P95, standard deviation, and sample count over the same span. `COUNT(*)` counts rows after filtering; since `temperature_c IS NOT NULL` was applied, this row count is also the valid temperature observation count.

### 6.1. Do Not Average Percentiles to Produce an Overall Percentile

Suppose two hosts report:

| Host | Requests | P95 Latency |
|---|---:|---:|
| host-A | 10,000 | 100 ms |
| host-B | 100 | 900 ms |

The average of the two P95s is `500 ms`, which is **not the P95 of all 10,100 requests**. Percentiles are non-linear statistics; they cannot be combined by averaging per-group percentiles.

To get site-wide P95, compute the percentile directly across all requests grouped by site:

```sql
SELECT
    site,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms) AS site_p95_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL
GROUP BY site;
```

Never calculate per-host P95 and then run `AVG(p95)` to report site P95. If only pre-aggregated histograms exist, use histogram-merging methods or weighted percentiles with proper bucket/weight definitions.

## 7. Computing Statistics per Time Bucket with DATE_BIN()

A query over an entire hour yields only one P95. Dashboards typically need to see how P95 evolves every 5 or 15 minutes. `DATE_BIN()` maps each timestamp to the start of a time bucket:

```sql
DATE_BIN(
    INTERVAL '5 minutes',
    time,
    TIMESTAMP '1970-01-01T00:00:00Z'
)
```

Parameters:

- Interval: bucket length.
- `time`: timestamp column.
- Origin: anchor timestamp for bucket boundaries. If omitted, defaults to the Unix epoch.

Example computing latency P95 and standard deviation per service every 5 minutes:

```sql
SELECT
    DATE_BIN(
        INTERVAL '5 minutes',
        time,
        TIMESTAMP '1970-01-01T00:00:00Z'
    ) AS bucket_start,
    service,
    COUNT(*) AS request_count,
    median(latency_ms) AS median_ms,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
    approx_percentile_cont(0.99)
        WITHIN GROUP (ORDER BY latency_ms) AS p99_ms,
    stddev_samp(latency_ms) AS latency_sd_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T10:00:00Z'
  AND latency_ms IS NOT NULL
GROUP BY 1, service
ORDER BY bucket_start, service;
```

Each row describes one service within one 5-minute bucket. Output timestamp is the bucket start; `p95_ms` is computed from requests inside that bucket.

### 7.1. Pick Buckets Large Enough for Adequate Sample Counts

If a service receives only 3 requests in 5 minutes, that bucket's P95 poorly represents the distribution tail. If a service receives tens of thousands of requests per minute, 5-minute buckets work well. Size buckets according to actual traffic and monitoring goals.

| Scenario | Bucket to Try | What to Watch |
|---|---|---|
| High-traffic API | 1–5 minutes | P95/P99 and fast shifts |
| Medium-traffic API | 5–15 minutes | Samples per bucket |
| Sensor reporting every minute | 15–60 minutes | Stability and reading count |
| Sparse sensor | 1 hour or longer | Avoid buckets with too few samples |

These are starting points to benchmark, not rigid rules. On sparse data, medians and percentiles can still be computed, yet shift sharply if a single sample is added or dropped.

### 7.2. DATE_BIN and Local Time

`DATE_BIN()` uses the origin to align buckets. The example above uses the UTC epoch, so 5-minute boundaries align to UTC. For reports aligned to local days or shifts, adjust the origin or normalize timestamps using explicit calendar rules; do not merely reformat display labels while neglecting bucket boundaries.

`DATE_BIN()` performs duration division. With DST calendars or varying month lengths, never assume every "day" equals 24 hours or every "month" has the same day count. Verify buckets around time zone transitions if business logic depends on local calendars.

## 8. Window Functions: Statistics Without Losing Individual Points

Aggregates with `GROUP BY` collapse many rows into one row per group. Window functions compute statistics over related rows while keeping every row in the output.

Example displaying each CPU reading along with the host's mean and standard deviation across the range:

```sql
SELECT
    time,
    host,
    cpu_pct,
    AVG(cpu_pct) OVER (
        PARTITION BY host
    ) AS host_mean_cpu,
    STDDEV_SAMP(cpu_pct) OVER (
        PARTITION BY host
    ) AS host_sample_sd
FROM host_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND cpu_pct IS NOT NULL
ORDER BY host, time;
```

Each row remains one measurement. Two new columns supply the mean and sample standard deviation of the corresponding partition.

### 8.1. PARTITION BY Defines the Statistical Scope

- `PARTITION BY host`: separate statistics per host.
- `PARTITION BY service`: separate statistics per service.
- `PARTITION BY site, host`: statistics per site-host pair.
- No `PARTITION BY`: all rows in the result belong to one single partition.

Omitting `host` from the partition merges measurements from multiple hosts into one statistic. Match the partition to the analytical question before writing the function.

### 8.2. Time-Based Windows with RANGE

`RANGE` defines frames based on the `ORDER BY` column's value. For timestamps, intervals can be used:

```sql
SELECT
    time,
    device,
    temperature_c,
    AVG(temperature_c) OVER (
        PARTITION BY device
        ORDER BY time
        RANGE BETWEEN INTERVAL '15 minutes' PRECEDING
                  AND CURRENT ROW
    ) AS rolling_mean_15m,
    STDDEV_SAMP(temperature_c) OVER (
        PARTITION BY device
        ORDER BY time
        RANGE BETWEEN INTERVAL '15 minutes' PRECEDING
                  AND CURRENT ROW
    ) AS rolling_sd_15m
FROM environment
WHERE time >= TIMESTAMP '2026-12-07T07:45:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL
ORDER BY device, time;
```

At each row, the frame includes observations for the same device over the preceding 15 minutes up to the current timestamp. `RANGE` with an interval requires `ORDER BY` on strictly one timestamp column. If multiple rows share a timestamp, rows sharing that sort key enter the frame together; consider aggregating into time buckets first if one row per timestamp is desired.

The query above reads an extra 15 minutes before `08:00` so the dashboard's initial window has full history. If it only queried from `08:00`, initial frames would only contain data starting at `08:00` and would not cover a full 15 minutes. When dashboards must display only from `08:00` onward, compute windows in a CTE and filter output in the outer query:

```sql
WITH rolling AS (
    SELECT
        time,
        device,
        temperature_c,
        STDDEV_SAMP(temperature_c) OVER (
            PARTITION BY device
            ORDER BY time
            RANGE BETWEEN INTERVAL '15 minutes' PRECEDING
                      AND CURRENT ROW
        ) AS rolling_sd_15m
    FROM environment
    WHERE time >= TIMESTAMP '2026-12-07T07:45:00Z'
      AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
      AND temperature_c IS NOT NULL
)
SELECT *
FROM rolling
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
ORDER BY device, time;
```

### 8.3. Row-Count Windows with ROWS

To compute statistics over the last 10 samples regardless of time spacing:

```sql
SELECT
    time,
    device,
    temperature_c,
    AVG(temperature_c) OVER (
        PARTITION BY device
        ORDER BY time
        ROWS BETWEEN 9 PRECEDING AND CURRENT ROW
    ) AS rolling_mean_10_samples,
    STDDEV_SAMP(temperature_c) OVER (
        PARTITION BY device
        ORDER BY time
        ROWS BETWEEN 9 PRECEDING AND CURRENT ROW
    ) AS rolling_sd_10_samples
FROM environment
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL
ORDER BY device, time;
```

`ROWS BETWEEN 9 PRECEDING AND CURRENT ROW` includes up to 10 rows. If a sensor reports irregularly, 10 rows might span 10 minutes or several hours. Use `RANGE` when duration matters; use `ROWS` when sample count matters.

### 8.4. Default Frames May Be Broader Than Intended

If no frame is specified, window functions follow SQL's default frame rules. With `ORDER BY`, the default frame can span from the start of the partition through the current peer group—not always a narrow sliding window. When writing moving statistics, declare frames explicitly so readers know exactly which rows participate.

## 9. Percentile Rank and Cumulative Distribution

When you need to know where an individual measurement stands inside its group's distribution, use ranking functions:

- `PERCENT_RANK()`: relative rank computed as `(rank - 1) / (total_rows - 1)`.
- `CUME_DIST()`: cumulative fraction of rows with sort keys less than or equal to the current value; results are greater than `0` and at most `1`.

Example ranking latencies within each service:

```sql
SELECT
    time,
    service,
    latency_ms,
    PERCENT_RANK() OVER (
        PARTITION BY service
        ORDER BY latency_ms
    ) AS latency_percent_rank,
    CUME_DIST() OVER (
        PARTITION BY service
        ORDER BY latency_ms
    ) AS latency_cume_dist
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL
ORDER BY service, latency_ms;
```

These functions return a rank for **each request**, not a P95 latency threshold in milliseconds. For example, `cume_dist = 0.95` states that this observation sits around the 95% cumulative mark in the partition; to get the P95 threshold value, use `approx_percentile_cont(0.95)`.

## 10. Stability Analysis and Anomaly Detection

### 10.1. Comparing Mean, Median, and P95

If the mean sits noticeably above the median, the distribution may be right-skewed by a group of high values. If P95 sits far above the median, the tail likely holds slow requests or spikes.

Example:

| Metric | Mean | Median | P95 | Initial Interpretation |
|---|---:|---:|---:|---|
| API A | 70 ms | 65 ms | 95 ms | Relatively tight distribution |
| API B | 130 ms | 68 ms | 700 ms | Pronounced slow tail |
| Sensor C | 25.1°C | 25.0°C | 25.8°C | Low fluctuation |

This is a signal to investigate, not a root-cause diagnosis. Drill down by route, status code, host, zone, or device.

### 10.2. Standard Deviation Combined with Thresholds

An alert using `mean + 3 * stddev` can sometimes help for roughly normal distributions, yet many system metrics are non-normal. For right-skewed latencies, percentile thresholds are usually clearer to interpret. Never apply "three sigma" automatically to every field.

Per-host statistics query:

```sql
SELECT
    host,
    AVG(cpu_pct) AS mean_cpu,
    STDDEV_POP(cpu_pct) AS cpu_sd,
    MIN(cpu_pct) AS min_cpu,
    MAX(cpu_pct) AS max_cpu,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY cpu_pct) AS p95_cpu
FROM host_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND cpu_pct IS NOT NULL
GROUP BY host;
```

If CPU is stored as `0–100` percent, `cpu_sd` is in percentage points. Compare hosts with similar means but differing SDs to spot machines with erratic load swings.

### 10.3. Data with Outliers

Do not strip outliers just because they elevate P95 or standard deviation. First determine:

1. Is the value physically or technically possible?
2. Is it a sensor fault, wrong timestamp, wrong unit, or duplicate retry?
3. Is the outlier a rare real event or an ingest bug?
4. Should dashboards display both raw values and robust statistics?

Medians and percentiles help describe distributions, yet do not prove an outlier is bad data. When filtering is needed, document predicates explicitly and keep traceability to raw data.

## 11. Data Quality and Sample Size

### 11.1. Counting Observations Accurately

Before interpreting percentiles or standard deviations, verify sample counts. In InfluxDB 3 Core SQL aggregate documentation, `COUNT(expression)` is described as counting rows in the column **including `NULL`s**. To count valid values, filter `IS NOT NULL`:

```sql
SELECT
    service,
    COUNT(*) AS valid_latency_samples
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL
GROUP BY service;
```

Because `NULL`s were filtered before aggregation, `COUNT(*)` here counts rows having latencies. When both total rows and valid rows must be reported, use two queries/CTEs with clear definitions; do not assume `COUNT(column)` automatically skips `NULL`s like some other SQL engines.

### 11.2. Sample Size Affects Reliability

P99 over 20 requests is highly sensitive to single observations. P99 over millions of requests is steadier, though still shaped by distribution and sampling. Always display `sample_count` alongside P95/P99.

Operational guidance:

- Never trigger P99 alerts on buckets containing only a few requests.
- Aggregate over longer durations during low-traffic periods.
- Enforce a minimum sample-count gate before interpreting P95/P99.
- Track how many devices reported data, not only point counts.

### 11.3. NULLs and Time Gaps

`NULL`, no row, and `0` are three distinct states:

- `NULL`: the row exists, yet the metric column lacks a value.
- No row: no observation existed in the queried set or bucket.
- `0`: a real measurement equal to zero.

Statistical functions cannot distinguish a disconnected sensor from a zero physical reading unless the pipeline logs quality signals. Combine telemetry with heartbeats, collector status, or sample-count metrics.

### 11.4. Avoid Mixing Units

Never compute combined percentiles across:

- Millisecond and microsecond latencies.
- Celsius and Fahrenheit temperatures.
- CPU as `0–1` ratio and `0–100` percent.
- Cumulative counters and deltas.

Normalize units before aggregating or group separately by source/unit. A mathematical percentile over mixed units has no business meaning.

## 12. Distinguishing 3.x SQL from InfluxQL

InfluxDB has supported multiple query languages across generations. Similarly named functions do not guarantee identical syntax or parameter scales:

| Language | Percentiles | Standard Deviation | Time Grouping |
|---|---|---|---|
| InfluxDB 3 Core SQL | `approx_percentile_cont(0.95) WITHIN GROUP (ORDER BY value)`; `median()` | `stddev_pop()`, `stddev_samp()`, `var_pop()`, `var_samp()` | `DATE_BIN()` + `GROUP BY`; `OVER()` windows |
| InfluxQL (supported editions) | `PERCENTILE(field, 95)` with `N` on `0–100` scale | `STDDEV(field)` | `GROUP BY time(interval[, offset])` |
| Flux 2.x | Does not use SQL `WITHIN GROUP` syntax; uses Flux transformations/functions | Uses Flux equivalents and stream-of-tables | `aggregateWindow()` and table transformations |

The following InfluxQL example is **not SQL**:

```sql
-- InfluxQL, do not use in SQL queries:
SELECT PERCENTILE(latency_ms, 95)
FROM api_metrics
GROUP BY time(5m);
```

In InfluxDB 3 Core SQL, approximate percentiles take fraction `0.95`, not `95`:

```sql
SELECT
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms)
FROM api_metrics;
```

Do not migrate InfluxQL queries to SQL simply by swapping function names. SQL uses tables, expressions, `GROUP BY`, `DATE_BIN`, and window functions per SQL grammar.

## 13. Common Error Matrix

| Symptom | Cause | Resolution |
|---|---|---|
| P95 throws a data type error | Using `PERCENTILE(field, 95)` in SQL | Use `approx_percentile_cont(0.95) WITHIN GROUP (ORDER BY field)` |
| P95 is near 0 or unexpected | Mixing `0.95`/`95` scales, or wrong field units | Check `[0, 1]` percentile scale, units, and filters |
| P99 swings wildly across buckets | Low sample count | Show count, widen buckets, or wait for enough samples |
| Site P95 is abnormally skewed | Averaging per-host P95s | Compute percentile over all samples pooled per site |
| Approx percentile differs from another tool | Different t-digest algorithms or centroid counts | Match population, inspect centroids, accept approximation error |
| Raising centroids makes queries costly | Larger t-digest state | Benchmark accuracy vs. memory; do not raise blindly |
| High SD despite steady mean | Spikes or wide distribution present | Inspect median, P95/P99, min/max, and raw series |
| SD differs between reports | One query uses population, another uses sample | Standardize on `stddev_pop` vs. `stddev_samp` |
| Variance is hard to interpret | Units are squared | Report standard deviation in original units |
| First bucket statistics lack samples | `WHERE` starts right at display time without warm-up | Widen range or use a CTE and filter outer output |
| Rolling window mixes devices | Missing `PARTITION BY device` | Partition by device/business group |
| 15-minute window does not span 15 minutes | Using `ROWS` instead of `RANGE INTERVAL` | Match frame unit to duration vs. row-count requirement |
| `DATE_BIN` misaligns with dashboard | Origin does not match dashboard anchor | Specify explicit origin and align UTC/local calendar |
| `COUNT` exceeds valid sample count | `COUNT` in Core includes `NULL`s | Filter `field IS NOT NULL` before counting |
| P95 is suspiciously low after filtering | Filter dropped slow or error requests | Audit predicates and verify population |

## 14. Practice Exercises and Solutions

### Exercise A — P95 and P99 Latency per Service

Compute P50, P95, P99, and valid request count for each service over one hour.

**Solution:**

```sql
SELECT
    service,
    COUNT(*) AS sample_count,
    median(latency_ms) AS p50_ms,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms) AS p95_ms,
    approx_percentile_cont(0.99)
        WITHIN GROUP (ORDER BY latency_ms) AS p99_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND latency_ms IS NOT NULL
GROUP BY service
ORDER BY service;
```

### Exercise B — Population and Sample Standard Deviation

Compute mean, population SD, and sample SD of CPU per host.

**Solution:**

```sql
SELECT
    host,
    COUNT(*) AS sample_count,
    AVG(cpu_pct) AS mean_cpu,
    STDDEV_POP(cpu_pct) AS population_sd,
    STDDEV_SAMP(cpu_pct) AS sample_sd
FROM host_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND cpu_pct IS NOT NULL
GROUP BY host;
```

### Exercise C — P95 per 10-Minute Bucket

Compute P95 latency per service and 10-minute bucket.

**Solution:**

```sql
SELECT
    DATE_BIN(
        INTERVAL '10 minutes',
        time,
        TIMESTAMP '1970-01-01T00:00:00Z'
    ) AS bucket_start,
    service,
    COUNT(*) AS sample_count,
    approx_percentile_cont(0.95)
        WITHIN GROUP (ORDER BY latency_ms) AS p95_ms
FROM api_metrics
WHERE time >= TIMESTAMP '2026-12-07T08:00:00Z'
  AND time <  TIMESTAMP '2026-12-07T12:00:00Z'
  AND latency_ms IS NOT NULL
GROUP BY 1, service
ORDER BY bucket_start, service;
```

### Exercise D — 15-Minute Rolling Standard Deviation

Retain every temperature point and add a rolling sample SD over the preceding 15 minutes.

**Solution:**

```sql
SELECT
    time,
    device,
    temperature_c,
    STDDEV_SAMP(temperature_c) OVER (
        PARTITION BY device
        ORDER BY time
        RANGE BETWEEN INTERVAL '15 minutes' PRECEDING
                  AND CURRENT ROW
    ) AS rolling_sd_15m
FROM environment
WHERE time >= TIMESTAMP '2026-12-07T07:45:00Z'
  AND time <  TIMESTAMP '2026-12-07T09:00:00Z'
  AND temperature_c IS NOT NULL
ORDER BY device, time;
```

### Exercise E — Choosing the Right Function

| Need | Choice | Reason |
|---|---|---|
| Median of a moderate dataset | `median()` | Supported median function |
| P95 for high-volume traffic | `approx_percentile_cont(0.95)` | t-digest approximate percentile |
| SD of all points in a bucket | `stddev_pop()` | Describes the observed population |
| Estimating process dispersion from samples | `stddev_samp()` | Sample estimator |
| Relative rank of each request | `percent_rank()` / `cume_dist()` | Ranking function; does not return ms threshold |
| 15-minute statistics per point | Window `RANGE INTERVAL` | Keeps each row and frames by time |

## 15. Pre-Dashboard Statistics Checklist

- [ ] Defined the target population: device, site, service, field, and time range.
- [ ] Verified units across all values entering the same calculation.
- [ ] P95/P99 pass `0.95`/`0.99` to `approx_percentile_cont()`.
- [ ] Avoided InfluxQL `PERCENTILE(field, 95)` syntax in SQL.
- [ ] Chose `median()` or approximate percentiles based on scale and accuracy requirements.
- [ ] If using t-digest, verified centroid count, accuracy, and memory usage.
- [ ] Selected `stddev_pop()` vs. `stddev_samp()` matching data semantics.
- [ ] Displayed sample count alongside percentiles/standard deviations.
- [ ] Filtered `NULL`s when computing statistics strictly over present values.
- [ ] Never averaged per-group percentiles to produce an overall percentile.
- [ ] `DATE_BIN()` specifies clear interval and origin.
- [ ] Window functions specify explicit `PARTITION BY`, `ORDER BY`, and frame.
- [ ] Distinguished `RANGE INTERVAL` from `ROWS n PRECEDING`.
- [ ] Loaded sufficient warm-up data for rolling windows at the start of the display span.
- [ ] Inspected outliers in raw data before dropping or altering records.
- [ ] Tested queries on the exact target InfluxDB 3 edition/version and endpoint.

## Official Reference Documentation

1. [InfluxDB 3 Core — SQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/aggregate/) — `median`, `approx_median`, t-digest percentiles, weighted percentiles, standard deviation, and variance.
2. [InfluxDB 3 Core — SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/) — `OVER`, `PARTITION BY`, `ORDER BY`, `RANGE`/`ROWS`/`GROUPS` frames, `percent_rank()`, and `cume_dist()`.
3. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `DATE_BIN()` and origin-aligned bucketing.
4. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) — supported SQL functions and syntax.
5. [InfluxDB 3 Core — Aggregate data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/aggregate-select/) — grouping data and roles of aggregates/selectors.
6. [InfluxDB 3 Core — InfluxQL aggregate functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/aggregates/) — contrasting InfluxQL aggregate syntax, including `STDDEV()` and `PERCENTILE()`.
7. [InfluxDB 3 Core — InfluxQL feature support](https://docs.influxdata.com/influxdb3/core/reference/influxql/feature-support/) — verifying supported InfluxQL functions in Core.

**Key Takeaway:** Percentiles reveal distribution thresholds; `percent_rank()`/`cume_dist()` reveal each row's relative position. InfluxDB 3 Core SQL provides t-digest-based `approx_percentile_cont()`, `median()`, `stddev_*()`, and `var_*()`. Use `DATE_BIN()` to split series into buckets and `OVER()` windows to compute statistics while retaining individual points. Always verify sample counts, `NULL`s, units, groups/partitions, and edition before interpreting P95 or deviations.
