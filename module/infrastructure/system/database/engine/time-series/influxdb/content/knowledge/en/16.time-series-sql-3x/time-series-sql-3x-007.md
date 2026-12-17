# Calculating Rate of Change with Counters, Sampling Intervals, and Resets

> **Chapter:** Time-Series SQL (3.x). **Scope:** Calculating increases and growth rates from cumulative counters in InfluxDB 3 SQL. This lesson focuses on comparing consecutive readings with `LAG()`, computing actual elapsed time between samples, handling the first reading, counter resets and rollovers, accumulating increases, bucketing by time windows, and dealing with irregularly sampled data. This lesson covers counter and rate semantics; basic SQL syntax and time range filtering are assumed as prerequisites.

## 1. How Do Counters Differ from Gauges?

A metric can represent either an **instantaneous measurement** or a **cumulative total since a starting point**. These two types must not be processed the same way.

| Metric Type | Meaning | Examples | When the Value Decreases |
|---|---|---|---|
| Gauge | Current value of a quantity | CPU utilization, temperature, open connections | Often normal fluctuation |
| Counter | Cumulative count/amount since initialization | Total requests, total bytes, total errors, total encoder pulses | Usually a reset/restart or rollover; cause must be determined |

Example request counter for a service:

| time | host | requests |
|---|---|---:|
| 00:00 | api-01 | 1000 |
| 01:00 | api-01 | 1250 |
| 02:00 | api-01 | 1600 |
| 03:00 | api-01 | 50 |
| 04:00 | api-01 | 300 |

The counter rises from `1000` to `1250`, then `1600`. At `03:00`, the value drops to `50`; a typical scenario is that the process restarted and the counter began again from `0`. By `04:00`, the counter rises from `50` to `300`.

Looking only at `requests = 300` cannot tell you how many requests arrived in the past hour. To compute the increase, you must compare the current value against the previous value. To compute the rate, you must also know **how much time elapsed between the two readings**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish cumulative counters from instantaneous gauges.
- Use `LAG()` to fetch the preceding sample within the same series.
- Choose sufficient `PARTITION BY` dimensions so two distinct counters are never compared by mistake.
- Compute deltas and rates using actual elapsed time.
- Handle the first sample, delayed sampling intervals, and missing-data gaps.
- Choose a reset policy when a counter decreases: drop negative deltas, recalculate from a known reset baseline, or adjust for rollover.
- Compute hourly/daily total increases using CTEs, window functions, and `DATE_BIN()`.
- Recognize when `LAG()` is not equivalent to comparing at an exact fixed time offset.

## 2. Mathematical Model of a Counter

### 2.1. Delta Between Two Readings

For a counter without resets:

\[
\Delta C_i = C_i - C_{i-1}
\]

Where:

- \(C_i\): counter value at the current reading.
- \(C_{i-1}\): counter value at the previous reading.
- \(\Delta C_i\): increase between the previous reading and the current reading.

Using the example above:

| Reading Interval | Previous Counter | Current Counter | Delta |
|---|---:|---:|---:|
| 00:00 → 01:00 | 1000 | 1250 | 250 |
| 01:00 → 02:00 | 1250 | 1600 | 350 |
| 02:00 → 03:00 | 1600 | 50 | -1550 |
| 03:00 → 04:00 | 50 | 300 | 250 |

A negative delta does not mean the service processed a negative number of requests. It signals that the counter changed epoch, reset, or rolled over. Never add negative deltas as ordinary increases.

### 2.2. Rate Must Divide by Actual Elapsed Time

Average rate between two samples:

\[
Rate_i = \frac{\Delta C_i}{t_i - t_{i-1}}
\]

If the counter tracks requests and time is in seconds, the unit is `requests/second`. If the counter tracks bytes, the unit is `bytes/second`.

Do not assume the sampling interval is always exactly 60 seconds just because Telegraf is configured with `interval = "1m"`. Schedulers can lag, networks can hiccup, and samples can be dropped. Dividing the delta by 60 then yields an inaccurate rate. Always compute elapsed time from the two actual timestamps.

### 2.3. Counters Are Not Gauges

For gauges, negative deltas can carry real meaning. For example, temperature dropping from `31 °C` to `29 °C` is normal variation; the rate of change can be negative:

\[
Rate_{temp} = \frac{29 - 31}{\Delta t}
\]

For counters, a negative delta typically requires a reset/rollover policy. Do not apply `GREATEST(delta, 0)` indiscriminately to every numeric field; use it only for metrics confirmed to be counters.

InfluxDB 3 SQL currently has no built-in equivalent to Flux `increase()` or InfluxQL `NON_NEGATIVE_DIFFERENCE()`. Combine window functions, subtraction, and `CASE`/`GREATEST` according to counter semantics. Your query must explicitly define how the first sample, resets, and elapsed time between reads are handled.

## 3. Using LAG() to Fetch the Previous Reading

### 3.1. Syntax and Meaning

`LAG()` is a window function returning the value of a row preceding the current row within the same partition:

```sql
LAG(expression, offset, default)
OVER (
    PARTITION BY ...
    ORDER BY ...
)
```

- `expression`: column to retrieve from the preceding row, e.g., `requests`.
- `offset`: how many rows to step back; commonly `1`.
- `default`: fallback value if no preceding row exists; if omitted, returns `NULL`.
- `PARTITION BY`: splits data into independent series.
- `ORDER BY`: establishes chronological ordering within each series.

Example computing counter differences between readings:

```sql
SELECT
    time,
    host,
    requests,
    LAG(requests, 1) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS previous_requests,
    requests - LAG(requests, 1) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS raw_delta
FROM metrics
WHERE
    time >= '2024-01-01T00:00:00Z'
    AND time < '2024-01-01T05:00:00Z'
ORDER BY host, time
```

The first row for each host has no preceding sample in the result set, so `previous_requests` and `raw_delta` are `NULL`. This is meaningful information: the query does not yet have two readings to compute a delta.

### 3.2. PARTITION BY Must Identify Exactly One Counter

If the table holds multiple hosts, using `ORDER BY time` without `PARTITION BY` can pull another host's value as the previous sample. Each counter series must be isolated:

```sql
LAG(requests) OVER (
    PARTITION BY host, service, endpoint
    ORDER BY time
)
```

Include every dimension identifying the counter—such as `host`, `service`, `endpoint`, `interface`, `device`, or `sensor_id`. If one host runs multiple independent counters, `PARTITION BY host` is insufficient.

If a counter resets on process startup and the data contains a `boot_id` or `process_epoch` tag/field, add it to the partition:

```sql
LAG(requests) OVER (
    PARTITION BY host, service, boot_id
    ORDER BY time
)
```

When `boot_id` changes, the first reading of the new epoch will not be compared against the old process's counter. This cleanly separates two counter lifecycles whenever the data source provides a reliable startup identifier.

### 3.3. ORDER BY Requires Stable Ordering

`ORDER BY time` works when each counter has at most one row per timestamp. If a partition contains multiple rows with the same timestamp, ordering among them is under-determined; `LAG()` may pair the wrong rows.

If the schema provides an increasing `sequence_id` or event ID, add it as a secondary sort key:

```sql
LAG(requests) OVER (
    PARTITION BY host
    ORDER BY time, sequence_id
)
```

Without a secondary key, inspect and handle duplicates according to proper semantics before calculating rates. Do not depend on incidental storage engine ordering.

## 4. Handling Counter Resets and Rollovers

### 4.1. Conservative Policy: Negative Deltas Treated as 0

InfluxDB 3 Core documentation demonstrates pairing `GREATEST()` with `LAG()` to avoid accumulating negative deltas:

```sql
SELECT
    time,
    host,
    requests,
    LAG(requests) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS previous_requests,
    GREATEST(
        requests - LAG(requests) OVER (
            PARTITION BY host
            ORDER BY time
        ),
        0
    ) AS requests_increase
FROM metrics
WHERE host = 'api-01'
ORDER BY time
```

For `1000 → 1250 → 1600 → 50 → 300`, the output is:

| time | requests | previous_requests | requests_increase |
|---|---:|---:|---:|
| 00:00 | 1000 | NULL | 0 |
| 01:00 | 1250 | 1000 | 250 |
| 02:00 | 1600 | 1250 | 350 |
| 03:00 | 50 | 1600 | 0 |
| 04:00 | 300 | 50 | 250 |

This policy fits cases where you do not know exactly when the counter reset or how many events occurred during the reset interval. It prevents recording negative deltas as drops in requests.

**Important limitation:** setting the delta to `0` on the reset interval is a conservative estimate and does not recover requests actually processed between the two reads. For instance, `1600 → 50` may include `50` requests after the process restarted; this rule drops them because the reset timestamp is unknown.

### 4.2. Known Reset to 0

If the metric contract guarantees the counter restarts from `0`, and we assume at most one reset occurred between samples, the current value can serve as the observed post-reset increase:

```sql
CASE
    WHEN previous_requests IS NULL THEN NULL
    WHEN requests >= previous_requests
        THEN requests - previous_requests
    ELSE requests
END AS requests_increase_after_reset
```

For `1600 → 50`, the result becomes `50` instead of `0`. Still, this counts only from the reset instant to the current reading; it excludes requests before the reset inside the same sampling interval. Exact totals across the full interval require a reset timestamp or pre/post-restart counter telemetry.

Do not use the `ELSE requests` branch if a counter can reset to a non-zero baseline or roll over. With a reset baseline `B`, the post-reset portion is `requests - B`, yet the pre-reset portion remains unrecoverable without reset timing data.

### 4.3. Resets with an Epoch Identifier

A better design is emitting `boot_id`, `process_start_id`, or an incrementing epoch counter on each startup. Then:

- Partition by host and epoch.
- The first sample of each epoch yields a `NULL` delta.
- Subsequent samples in the same epoch are compared normally.
- Rates can be measured within a process lifecycle without comparing counters from two different runs.

Example:

```sql
SELECT
    time,
    host,
    boot_id,
    requests,
    requests - LAG(requests) OVER (
        PARTITION BY host, boot_id
        ORDER BY time
    ) AS requests_delta
FROM metrics
WHERE
    time >= '2024-01-01T00:00:00Z'
    AND time < '2024-01-02T00:00:00Z'
ORDER BY host, boot_id, time
```

Even if `boot_id` is a field rather than a tag, SQL can still use it in `PARTITION BY`. What matters is that the value stays constant across a counter's lifecycle and changes upon reset.

### 4.4. Counter Rollover with a Known Modulus

Some hardware counters have finite bit widths. For example, an unsigned 32-bit counter ranges from `0` to \(2^{32}-1\) before wrapping back to `0`. If you are certain a wrap is a rollover and at most one wrap occurred between two samples, the delta is:

\[
\Delta C = (M - C_{previous}) + 1 + C_{current}
\]

Where `M` is the counter's maximum value. For a 32-bit counter, `M = 4,294,967,295`.

For example, if the counter transitions from `4,294,967,290` to `15`:

\[
\Delta C = (4,294,967,295 - 4,294,967,290) + 1 + 15 = 21
\]

Never apply the rollover formula blindly to every negative delta. A restart also causes a counter to drop, but requires different math. Without metadata identifying the cause, flag the interval as reset/unknown per operational policy.

Example adjustment for a verified 32-bit counter:

```sql
CASE
    WHEN previous_requests IS NULL THEN NULL
    WHEN requests >= previous_requests
        THEN requests - previous_requests
    WHEN previous_requests > 4000000000
         AND requests < 1000000
        THEN (4294967295 - previous_requests) + 1 + requests
    ELSE NULL
END AS requests_increase
```

The thresholds `4000000000` and `1000000` are illustrative heuristics for a device confirmed to use a 32-bit counter. Substitute thresholds tailored to your device; if rollover cannot be distinguished from restart, return `NULL` to trigger inspection rather than fabricating metrics.

## 5. Computing Actual-Time Rates Between Two Samples

### 5.1. Why Not Hardcode the Configured Sampling Interval?

Suppose Telegraf is configured to collect every 60 seconds, yet actual timestamps are:

| Sample | time | Counter |
|---|---|---:|
| A | 10:00:00 | 10000 |
| B | 10:01:02 | 10060 |
| C | 10:03:10 | 10200 |

Interval `A→B` is `62` seconds; `B→C` is `128` seconds. Dividing both deltas by `60` yields:

- `A→B`: `60 / 60 = 1 request/s`, whereas actual is `60 / 62 ≈ 0.968 request/s`.
- `B→C`: `140 / 60 ≈ 2.333 request/s`, whereas actual is `140 / 128 ≈ 1.094 request/s`.

Errors grow worse when samples are dropped or collectors stall. Use `to_unixtime()` to convert timestamps into seconds since the Unix epoch and subtract the two values.

### 5.2. Query Computing Delta, Elapsed Seconds, and Requests/Second

The query below uses two CTEs to separate three steps: retrieving the prior sample, calculating reset-aware deltas, and dividing by real elapsed time:

```sql
WITH ordered AS (
    SELECT
        time,
        host,
        requests,
        LAG(requests, 1) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_requests,
        LAG(time, 1) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_time
    FROM metrics
    WHERE
        host = 'api-01'
        AND time >= '2024-01-01T00:00:00Z'
        AND time < '2024-01-01T05:00:00Z'
),
deltas AS (
    SELECT
        time,
        host,
        requests,
        previous_requests,
        previous_time,
        CASE
            WHEN previous_requests IS NULL THEN NULL
            WHEN requests >= previous_requests
                THEN requests - previous_requests
            ELSE 0
        END AS requests_increase,
        CASE
            WHEN previous_time IS NULL OR time <= previous_time THEN NULL
            ELSE to_unixtime(time) - to_unixtime(previous_time)
        END AS elapsed_seconds
    FROM ordered
)
SELECT
    time,
    host,
    requests,
    previous_requests,
    requests_increase,
    elapsed_seconds,
    CASE
        WHEN requests_increase IS NULL
             OR elapsed_seconds IS NULL
             OR elapsed_seconds <= 0
            THEN NULL
        ELSE CAST(requests_increase AS DOUBLE) / elapsed_seconds
    END AS requests_per_second
FROM deltas
ORDER BY host, time
```

Explanation:

1. `ordered` fetches the previous row's counter value and timestamp for the same host.
2. `deltas` computes `requests_increase`; if the counter decreased, it applies the conservative delta-zero policy.
3. `elapsed_seconds` is the true elapsed time in seconds.
4. The final query calculates `requests_per_second = increase / elapsed_seconds`.
5. `CAST(... AS DOUBLE)` ensures floating-point division for the rate.

With hourly data and a delta of `250`, the average rate is `250 / 3600 ≈ 0.06944 request/s`. This is the average rate across the interval between two reads, not an instantaneous rate at the ending timestamp.

### 5.3. Rate Units

| Formula | Output Unit |
|---|---|
| `delta / elapsed_seconds` | Counter units per second |
| `delta / elapsed_seconds * 60` | Counter units per minute |
| `delta / elapsed_seconds * 3600` | Counter units per hour |
| `delta_bytes / elapsed_seconds` | Bytes/s |
| `delta_bytes / elapsed_seconds / 125000` | Mbit/s (decimal) |

State units clearly in aliases and dashboards. For example, bytes/s differs from bits/s by a factor of `8`; `MB/s` and `MiB/s` are likewise distinct.

## 6. Sampling Intervals, Missing Samples, and Query Boundaries

### 6.1. LAG Fetches the Preceding Row, Not an Exact Prior Timestamp

`LAG(requests, 1)` returns the preceding row ordered by `time`. With irregular arrivals, that row might be 10 seconds, 3 minutes, or 2 hours earlier. Therefore:

- Use `LAG()` when comparing against the immediately preceding observation.
- Use actual elapsed time to normalize deltas into rates.
- Do not label `LAG(..., 1)` as "value exactly one minute ago" unless uniform one-minute sampling is verified.

If the requirement is strictly one hour ago regardless of intervening rows, use a self-join with an exact timestamp predicate:

```sql
SELECT
    current.time,
    current.host,
    current.requests AS current_requests,
    previous.requests AS requests_one_hour_ago,
    current.requests - previous.requests AS delta_one_hour
FROM metrics AS current
LEFT JOIN metrics AS previous
    ON current.host = previous.host
    AND previous.time = current.time - INTERVAL '1 hour'
WHERE
    current.time >= '2024-01-01T00:00:00Z'
    AND current.time < '2024-01-01T05:00:00Z'
ORDER BY current.host, current.time
```

An equality self-join only finds rows whose timestamp matches the target instant exactly. Matching the closest sample within a tolerance requires explicit nearest-match logic; equality joins do not perform nearest-neighbor matching automatically.

### 6.2. The First Sample in a Time Range Often Has a NULL Delta

Window functions evaluate over the rows remaining after `WHERE`. If a query starts at `10:00`, the sample at `09:59` has already been excluded before `LAG()` runs. Hence, the first sample of each partition typically lacks `previous_requests`.

To compute rates right from the start of the reporting window, fetch an extra lookback span sufficient to include at least one pre-start sample, compute `LAG()`, and then filter the output to the reporting window:

```sql
WITH ordered AS (
    SELECT
        time,
        host,
        requests,
        LAG(requests) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_requests,
        LAG(time) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_time
    FROM metrics
    WHERE
        time >= '2023-12-31T23:50:00Z'
        AND time < '2024-01-01T02:00:00Z'
),
rates AS (
    SELECT
        time,
        host,
        requests,
        previous_requests,
        previous_time,
        CASE
            WHEN previous_requests IS NULL THEN NULL
            WHEN requests >= previous_requests THEN requests - previous_requests
            ELSE 0
        END AS requests_increase,
        CASE
            WHEN previous_time IS NULL OR time <= previous_time THEN NULL
            ELSE to_unixtime(time) - to_unixtime(previous_time)
        END AS elapsed_seconds
    FROM ordered
)
SELECT
    time,
    host,
    requests,
    requests_increase,
    CASE
        WHEN requests_increase IS NULL OR elapsed_seconds <= 0 THEN NULL
        ELSE CAST(requests_increase AS DOUBLE) / elapsed_seconds
    END AS requests_per_second
FROM rates
WHERE time >= '2024-01-01T00:00:00Z'
ORDER BY host, time
```

This example uses a 10-minute lookback assuming normal collection gaps never exceed 10 minutes. In production, size the lookback based on real delay/drop tolerances. If gaps between samples can exceed the lookback, the first row may still lack a prior value.

### 6.3. Do Not Blindly Interpolate Rates Across Long Missing-Data Gaps

If two samples are 30 minutes apart instead of 1 minute, `delta / 1800` still gives the 30-minute average rate. It does not reveal whether requests arrived steadily or spiked in the final few seconds. When sampling gaps exceed SLA thresholds:

- Mark the interval as stale or low-confidence.
- Do not present the rate as an instantaneous measurement.
- Optionally drop overly long intervals using `elapsed_seconds <= max_gap`.
- Monitor collector delays and missing samples separately.

Example accepting rates only when two samples are at most 5 minutes apart:

```sql
CASE
    WHEN elapsed_seconds > 0 AND elapsed_seconds <= 300
        THEN CAST(requests_increase AS DOUBLE) / elapsed_seconds
    ELSE NULL
END AS requests_per_second
```

Never fill missing counters with `0`. An unsent counter is not the same as a counter whose measured value is `0`.

## 7. Accumulating Increases and Bucketing by Time Windows

### 7.1. Cumulative Increase Over a Range

After calculating per-sample deltas, use `SUM() OVER` to build a running total of increases:

```sql
WITH counter_diffs AS (
    SELECT
        time,
        host,
        requests,
        GREATEST(
            requests - LAG(requests) OVER (
                PARTITION BY host
                ORDER BY time
            ),
            0
        ) AS requests_increase
    FROM metrics
    WHERE
        host = 'api-01'
        AND time >= '2024-01-01T00:00:00Z'
        AND time < '2024-01-01T05:00:00Z'
)
SELECT
    time,
    host,
    requests,
    requests_increase,
    SUM(COALESCE(requests_increase, 0)) OVER (
        PARTITION BY host
        ORDER BY time
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_increase
FROM counter_diffs
ORDER BY host, time
```

`COALESCE(..., 0)` here merely initializes the running sum at the first row. It does not mean the initial counter data represents a zero-rate reading. In the running example, cumulative increases are `0`, `250`, `600`, `600`, `850` under the negative-delta-discarded policy.

### 7.2. Hourly Total Increases with DATE_BIN()

`DATE_BIN()` maps timestamps to the start of time windows. After computing deltas, sum deltas per bucket:

```sql
WITH counter_diffs AS (
    SELECT
        time,
        host,
        GREATEST(
            requests - LAG(requests) OVER (
                PARTITION BY host
                ORDER BY time
            ),
            0
        ) AS requests_increase
    FROM metrics
    WHERE
        time >= '2024-01-01T00:00:00Z'
        AND time < '2024-01-02T00:00:00Z'
)
SELECT
    DATE_BIN(INTERVAL '1 hour', time) AS time_bucket,
    host,
    SUM(requests_increase) AS total_requests
FROM counter_diffs
WHERE requests_increase > 0
GROUP BY time_bucket, host
ORDER BY host, time_bucket
```

In this query, each delta is assigned to the bucket containing the **current sample's** timestamp. When sampling intervals are short relative to a one-hour bucket, this is usually sufficient for summary charts. If a sampling interval crosses an hour boundary, the entire delta lands in the ending sample's bucket; it is not prorated second-by-second across both buckets.

When exact temporal allocation is required, you need event data, denser sampling, or an allocation algorithm with explicit assumptions. Do not treat `DATE_BIN()` as time-proportional delta splitting.

### 7.3. Choosing the Right Aggregation

| Desired Output | Calculation |
|---|---|
| Increase between two samples | `current - previous` after reset handling |
| Average rate between two samples | `delta / elapsed_seconds` |
| Total increase within an hour | `SUM(delta)` grouped by `DATE_BIN(INTERVAL '1 hour', time)` |
| Hourly average rate | `SUM(delta) / total valid elapsed time`, or compute per-interval rates and weight properly |
| Counter total at hour end | Pick the last sample in the bucket chronologically; never sum cumulative counters |

Never use `SUM(requests)` to calculate hourly total requests. `requests` is already a cumulative total; summing snapshots counts the same requests repeatedly. Compute deltas first, then sum the deltas.

## 8. Lab: Computing Rates for a Request Counter with Resets

**Prerequisites:** An InfluxDB 3 Core instance and a `metrics` table with columns `time`, `host`, and `requests`. The samples below match the counter example; if the data is absent, write these points into a lab database via line protocol or the write API before querying. Do not use a production table.

### 8.1. Required Sample Data

| time UTC | host | requests |
|---|---|---:|
| 2024-01-01 00:00:00 | api-01 | 1000 |
| 2024-01-01 01:00:00 | api-01 | 1250 |
| 2024-01-01 02:00:00 | api-01 | 1600 |
| 2024-01-01 03:00:00 | api-01 | 50 |
| 2024-01-01 04:00:00 | api-01 | 300 |

Samples are one hour apart; the `03:00` sample illustrates a counter resetting to a low value.

### 8.2. Inspect Previous Values and Raw Deltas

```sql
SELECT
    time,
    host,
    requests,
    LAG(requests) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS previous_requests,
    requests - LAG(requests) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS raw_delta
FROM metrics
WHERE
    host = 'api-01'
    AND time >= '2024-01-01T00:00:00Z'
    AND time < '2024-01-01T05:00:00Z'
ORDER BY time
```

Expected output:

| time | requests | previous_requests | raw_delta |
|---|---:|---:|---:|
| 00:00 | 1000 | NULL | NULL |
| 01:00 | 1250 | 1000 | 250 |
| 02:00 | 1600 | 1250 | 350 |
| 03:00 | 50 | 1600 | -1550 |
| 04:00 | 300 | 50 | 250 |

### 8.3. Apply the Conservative Reset Policy

```sql
SELECT
    time,
    host,
    requests,
    GREATEST(
        requests - LAG(requests) OVER (
            PARTITION BY host
            ORDER BY time
        ),
        0
    ) AS requests_increase
FROM metrics
WHERE
    host = 'api-01'
    AND time >= '2024-01-01T00:00:00Z'
    AND time < '2024-01-01T05:00:00Z'
ORDER BY time
```

Valid deltas are `0`, `250`, `350`, `0`, `250`. Explain why `03:00` yields `0` and why post-reset requests during that interval may be omitted.

### 8.4. Compute requests/second Using Elapsed Time

```sql
WITH ordered AS (
    SELECT
        time,
        host,
        requests,
        LAG(requests) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_requests,
        LAG(time) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_time
    FROM metrics
    WHERE
        host = 'api-01'
        AND time >= '2024-01-01T00:00:00Z'
        AND time < '2024-01-01T05:00:00Z'
),
deltas AS (
    SELECT
        time,
        host,
        requests,
        previous_requests,
        previous_time,
        CASE
            WHEN previous_requests IS NULL THEN NULL
            WHEN requests >= previous_requests THEN requests - previous_requests
            ELSE 0
        END AS requests_increase,
        CASE
            WHEN previous_time IS NULL OR time <= previous_time THEN NULL
            ELSE to_unixtime(time) - to_unixtime(previous_time)
        END AS elapsed_seconds
    FROM ordered
)
SELECT
    time,
    host,
    requests_increase,
    elapsed_seconds,
    CASE
        WHEN requests_increase IS NULL OR elapsed_seconds <= 0 THEN NULL
        ELSE CAST(requests_increase AS DOUBLE) / elapsed_seconds
    END AS requests_per_second
FROM deltas
ORDER BY time
```

With one-hour intervals:

| time | requests_increase | elapsed_seconds | requests_per_second |
|---|---:|---:|---:|
| 00:00 | NULL | NULL | NULL |
| 01:00 | 250 | 3600 | 0.06944 |
| 02:00 | 350 | 3600 | 0.09722 |
| 03:00 | 0 | 3600 | 0 |
| 04:00 | 250 | 3600 | 0.06944 |

### 8.5. Compute Hourly Total Increases

```sql
WITH counter_diffs AS (
    SELECT
        DATE_BIN(INTERVAL '1 hour', time) AS time_bucket,
        host,
        GREATEST(
            requests - LAG(requests) OVER (
                PARTITION BY host
                ORDER BY time
            ),
            0
        ) AS requests_increase
    FROM metrics
    WHERE
        host = 'api-01'
        AND time >= '2024-01-01T00:00:00Z'
        AND time < '2024-01-01T05:00:00Z'
)
SELECT
    time_bucket,
    host,
    SUM(requests_increase) AS total_requests
FROM counter_diffs
WHERE requests_increase > 0
GROUP BY time_bucket, host
ORDER BY time_bucket
```

Each bucket accumulates deltas assigned by the current sample's timestamp. Note that the first bucket has no delta unless an earlier sample before `00:00` is also read.

## 9. Common Pitfalls

| Symptom | Cause | Resolution |
|---|---|---|
| Very large negative delta | Counter reset or rollover | Choose a reset policy; never sum negative deltas directly |
| Abnormally high rate after missing samples | Dividing delta by configured period instead of actual elapsed time | Use `to_unixtime(time) - to_unixtime(previous_time)` |
| First sample has `NULL` delta | No preceding row in partition/query range | Keep `NULL` or extend lookback to read a prior sample |
| Two hosts produce corrupt deltas | Missing `PARTITION BY host` | Partition by all counter-identifying dimensions |
| Two services on the same host mix together | Partitioning only by `host` | Add `service`, `endpoint`, `interface`, or `sensor_id` |
| Results change across runs | Multiple rows share a timestamp with unstable ordering | Add a tie-breaker or deduplicate prior to the window |
| Reset interval yields `0`, making total lower | Conservative policy drops post-reset increase in that interval | Collect reset timestamp/epoch or choose a conditional known-zero policy |
| Rollover mistaken for restart | Counter modulus and range unknown | Obtain counter bit-width metadata, verify thresholds, and adjust only when certain |
| Hourly total is far too large | Summing counter snapshots instead of deltas | Compute deltas first, then `SUM` deltas |
| Boundary bucket total is skewed | Delta is assigned to the ending sample's timestamp | Increase sampling frequency or design time allocation with explicit assumptions |
| `LAG` assumed to be exactly one minute ago | `LAG` fetches the prior row, not a fixed timestamp | Use elapsed time or self-join with an exact timestamp offset |
| Rate shown as instantaneous despite long read gap | Two samples are too far apart | Enforce a max gap and return `NULL` or flag stale when exceeded |

## 10. Reinforcement Exercises

### Exercise 1 — Compute Deltas

An interface's `bytes_total` counter reads `5000`, `6200`, `7000` over three reads. Compute the delta between each pair.

**Answer:** The first reading has no delta without a prior sample; subsequent deltas are `1200` and `800` bytes.

### Exercise 2 — Compute Rate with Irregular Sampling

A counter increases by `9000` bytes over `90` seconds. What is the average rate?

**Answer:** `9000 / 90 = 100 bytes/s`. Dividing by `60` seconds would yield `150 bytes/s` and disagree with actual elapsed time.

### Exercise 3 — Handle Resets

A counter transitions `800 → 920 → 30 → 75`. Using the conservative negative-delta-equals-0 policy, what is the sequence of deltas?

**Answer:** `NULL`/`0` for the first sample depending on total presentation; then `120`, `0`, `45`. Between `920 → 30` a reset occurred, so the true increase during that interval is unknown.

### Exercise 4 — Known Reset to 0

If the counter is guaranteed to reset to `0` and only one reset occurred during `920 → 30`, what is the observed increase after the reset?

**Answer:** `30` units from the reset to the current sample. The increase prior to the reset cannot be recovered without knowing the exact reset timestamp and last counter value before reset.

### Exercise 5 — 8-Bit Counter Rollover

A counter spans `0–255`. It wraps from `250` to `7` due to a single rollover. What is the delta?

**Answer:** `(255 - 250) + 1 + 7 = 13`.

### Exercise 6 — Choose Partitions

A table has `host`, `service`, `endpoint`, `time`, `requests`. One host runs two services. Which columns should you partition by?

**Answer:** `PARTITION BY host, service, endpoint` if each endpoint has its own counter. Using `host` alone mixes the counter series.

### Exercise 7 — LAG or Self-Join?

Data is sampled irregularly. You need the average rate since the last read, and you also need a comparison against the exact value from one hour ago. Which tool fits each?

**Answer:** Use `LAG()` divided by elapsed seconds for the rate since the preceding read; use a self-join with `previous.time = current.time - INTERVAL '1 hour'` for the exact one-hour-ago comparison.

### Exercise 8 — Why Not SUM Counters?

Counter readings are `100`, `150`, `190`. Why isn't the total requests over the span `440`?

**Answer:** These are cumulative snapshots; summing them double-counts. The increase is `50 + 40 = 90`, assuming no resets and an established baseline before the range.

## 11. Production Checklist for Counter Rates

- [ ] Confirmed whether the metric is a counter or a gauge.
- [ ] Identified all counter-identifying dimensions for `PARTITION BY`.
- [ ] Data has reliable timestamps and stable ordering within each partition.
- [ ] Decided on a reset policy: drop negative deltas, use a known reset baseline, or split by epoch.
- [ ] If rollover occurs, documented the modulus and verified wrap-detection conditions.
- [ ] Rates divide by actual elapsed seconds, not a hardcoded configured interval.
- [ ] Handled first samples, lookback, and missing samples.
- [ ] Enforced a max gap threshold to avoid treating long outages as instantaneous rates.
- [ ] Checked for duplicate timestamps and tie-breakers.
- [ ] Computed deltas before bucketing; never summed counter snapshots.
- [ ] Understood that deltas are assigned to the bucket of the current sample's timestamp.
- [ ] Dashboards display explicit units, such as `requests/s` or `bytes/s`.

## 12. Summary and References

- Counters are cumulative values; gauges are instantaneous values. Counter deltas are normally non-negative absent resets/rollovers; gauge deltas can legitimately be negative.
- `LAG()` retrieves the preceding row in a partition without guaranteeing a fixed time interval. Use `PARTITION BY` with full identifiers and `ORDER BY time`.
- Rate must equal delta divided by actual elapsed time. InfluxDB 3 SQL provides `to_unixtime()` to convert timestamps into Unix seconds.
- The first reading in a partition lacks a baseline, so its delta/rate is `NULL`; never treat it as a zero-rate reading.
- `GREATEST(delta, 0)` is the conservative policy shown in InfluxData examples for counter resets; it does not recover events lost across the reset interval.
- When resets to `0` are known, taking the current value as the post-reset increase can work under appropriate assumptions; when modulus is known, rollover adjustment can be used. Never conflate the two cases.
- Use `SUM(delta)` or `SUM(increase)` for bucketed totals; never sum raw counter snapshots directly.
- With irregular samples, use `LAG()` and elapsed seconds; when an exact fixed time offset is required, use a self-join on timestamp offset.

Official References:

1. [InfluxDB 3 Core — Compare values in SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/compare-values/) — `LAG`, counter deltas, resets, cumulative increases, and interval totals.
2. [InfluxDB 3 Core — SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/) — `OVER`, `PARTITION BY`, `ORDER BY`, `LAG`, and window frames.
3. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `to_unixtime()`, `DATE_BIN()`, and time functions.
4. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) — supported SQL functions and window functions.
5. [InfluxDB 3 Enterprise — Compare values in SQL queries](https://docs.influxdata.com/influxdb3/enterprise/query-data/sql/compare-values/) — examples for comparing values and counters in Enterprise.
