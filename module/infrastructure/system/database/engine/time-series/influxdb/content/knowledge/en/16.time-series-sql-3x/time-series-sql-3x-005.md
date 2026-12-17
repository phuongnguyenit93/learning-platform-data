# LAG, LEAD, and Comparing Records Within the Same Series

> **Chapter:** Time-Series SQL (3.x). **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. This lesson explains how to use the SQL window functions `LAG()` and `LEAD()` in InfluxDB 3 to retrieve values from preceding or following records relative to the current record. From there, you can compute temperature deltas, counter growth rates, detect state transitions, and compare measurements within the same sensor series.

Time-series data frequently requires sequential comparison: how much higher is the current temperature than the previous reading, how much did the request count increase since the last sample, did a service state just change, or when does the sensor's next record arrive? `LAG()` and `LEAD()` perform these comparisons across rows in a window without requiring self-joins for ordinary adjacent comparisons.

The key to correctness is defining **one logical series** with `PARTITION BY` and establishing chronological ordering with `ORDER BY` inside `OVER`. If the partition omits an identifying tag, values from two devices may be compared against each other. If ordering is unspecified, the "previous record" may not be the chronologically preceding reading.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain window functions, partitions, and row ordering in InfluxDB 3 SQL.
2. Use `LAG(expression, offset, default)` to retrieve a value from a preceding row.
3. Use `LEAD(expression, offset, default)` to retrieve a value from a following row.
4. Choose the necessary tags in `PARTITION BY` so only records from the same sensor/host/series are compared.
5. Compute deltas, percentage changes, elapsed intervals between readings, and rates of change.
6. Distinguish the "previous row" from "the exact timestamp a fixed interval ago".
7. Handle leading/trailing partition rows, `NULL` values, duplicate timestamps, and irregularly sampled data.
8. Use `LAG()` to calculate counter increases and handle counter resets.
9. Know when to use a self-join instead of `LAG`/`LEAD` and how to test results.

## 2. Window Functions in InfluxDB 3 SQL

### 2.1. Window Functions Retain Every Row

Standard aggregates such as `AVG(temp_c) GROUP BY sensor_id` collapse multiple rows into one row per group. Window functions compute over a set of related rows while retaining each input row; the result is appended as a new column.

For example, each temperature reading still appears in the result alongside the sensor's overall average temperature:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    AVG(temp_c) OVER (PARTITION BY sensor_id) AS sensor_avg
FROM temperature
ORDER BY sensor_id, time;
~~~

`LAG` and `LEAD` also return one value per row. Unlike `AVG`, they look up values at preceding or following row positions within the partition.

### 2.2. Structure of OVER

General syntax:

~~~sql
function(expression, offset, default)
OVER (
    PARTITION BY column_a, column_b
    ORDER BY time ASC
)
~~~

- `PARTITION BY` divides rows into independent groups. The function searches for preceding/following rows only within the current partition.
- `ORDER BY` inside `OVER` defines row processing order for the window function.
- `ASC` sorts ascending; for timestamps, older times precede newer times.
- `offset` specifies how many rows backward/forward to step, not how many seconds.
- `default` is the fallback value when the offset position falls outside the partition.

`ORDER BY` inside `OVER` differs from `ORDER BY` at the end of the SQL statement. The former decides which row is previous/next for `LAG`/`LEAD`; the latter only controls the presentation order of returned results. Declare both when readable, deterministic output is required.

### 2.3. A Partition Must Represent Exactly One Logical Series

In InfluxDB 3, a measurement is queried like an SQL table. Tag keys typically become columns describing the series; field keys are data columns. Partition by the identifying tags needed so comparisons never cross sensor boundaries.

Example:

| time | site | sensor_id | room | temp_c |
| --- | --- | --- | --- | ---: |
| 10:00 | hcm | th-01 | lab | 25.0 |
| 10:01 | hcm | th-02 | lab | 30.0 |
| 10:02 | hcm | th-01 | lab | 25.5 |
| 10:03 | hcm | th-02 | lab | 31.0 |

Partitioning only by `room` merges sensors in the same room into a single series. If `sensor_id` is globally unique, you can use:

~~~sql
PARTITION BY sensor_id
~~~

If sensor IDs are only unique per site, include both:

~~~sql
PARTITION BY site, sensor_id
~~~

The rule is to pick enough tags to identify the exact same measured entity. Do not partition by a tag shared across multiple devices if those devices must be compared independently.

### 2.4. Why Is ORDER BY time Needed?

Without an ordering inside the window, SQL has no domain basis to decide "previous row" vs. "next row". For time-series data, typically use:

~~~sql
OVER (
    PARTITION BY site, sensor_id
    ORDER BY time ASC
)
~~~

Then:

- `LAG(temp_c, 1)` gets the temperature from the chronologically previous reading.
- `LEAD(temp_c, 1)` gets the temperature from the chronologically next reading.
- `LAG(temp_c, 2)` gets the value from two rows earlier in the same sensor.
- `LEAD(temp_c, 2)` gets the value from two rows ahead in the same sensor.

If multiple rows in the same partition share identical timestamps, `ORDER BY time` alone may not establish a unique order. Add a stable tie-breaker column such as sequence/event ID if your schema includes one. Do not rely on whatever physical order the engine happens to return.

## 3. LAG(): Retrieving the Preceding Row's Value

### 3.1. Syntax and Parameters

~~~sql
LAG(expression [, offset [, default]])
OVER (
    PARTITION BY ...
    ORDER BY ...
)
~~~

| Parameter | Meaning | Rules |
| --- | --- | --- |
| `expression` | Value to fetch from a preceding row | Can be a column or expression |
| `offset` | Number of rows to look back from the current row | Defaults to `1` |
| `default` | Value returned when offset falls outside the partition | If omitted, returns `NULL`; type must be compatible with `expression` |
| `PARTITION BY` | Scope of rows eligible for comparison | Optional if comparing the entire result as one series |
| `ORDER BY` | Order used to determine preceding rows | Should be explicitly declared, usually `time ASC` |

Example retrieving each sensor's previous temperature:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LAG(temp_c) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) AS previous_temp
FROM temperature
ORDER BY sensor_id, time;
~~~

`LAG(temp_c)` is equivalent to `LAG(temp_c, 1)`. The first row of each partition has no preceding row, so `previous_temp` is `NULL`.

### 3.2. Offset Is Row Position, Not Time Duration

With one-minute periodic data, `LAG(temp_c, 1)` usually corresponds to the reading one minute earlier. However, if a sensor reports irregularly, two readings may be 30 seconds, 7 minutes, or longer apart.

Example:

| time | temp_c |
| --- | ---: |
| 10:00 | 20.0 |
| 10:02 | 21.0 |
| 10:15 | 23.0 |

At `10:15`, `LAG(temp_c, 1)` returns `21.0` from the preceding row at `10:02`. It does not look for a value at `10:14` or `09:15`. Therefore, name the alias `previous_temp` or `previous_reading` rather than `temp_1m_ago` unless a uniform sampling cadence is guaranteed.

### 3.3. Default Value at the Start of a Partition

A default value can be supplied:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LAG(temp_c, 1, 0.0) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) AS previous_temp
FROM temperature
ORDER BY sensor_id, time;
~~~

On the first row of each sensor, `previous_temp` receives `0.0` instead of `NULL`. Only use this default when `0` is a meaningful substitute in your domain. For temperature, pressure, or humidity, `0` can be a real measurement and may mislead readers into thinking a prior reading of `0` occurred.

Usually, keeping `NULL` accurately expresses "no preceding row". If you must distinguish "no preceding row" from "preceding row had a NULL field", inspect a time/identity key or use a helper column.

### 3.4. Looking Back Multiple Rows

Offsets greater than `1` are helpful when comparing against several earlier readings:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LAG(temp_c, 1) OVER (
        PARTITION BY sensor_id ORDER BY time
    ) AS previous_temp,
    LAG(temp_c, 2) OVER (
        PARTITION BY sensor_id ORDER BY time
    ) AS two_readings_ago
FROM temperature
ORDER BY sensor_id, time;
~~~

With regular 5-minute data, offset `2` corresponds to roughly 10 minutes earlier. With irregular data, it simply means two rows earlier. Inspect timestamp gaps before interpreting row offsets as durations.

### 3.5. LAG Accepts Expressions, Not Just Single Fields

Besides direct fields, `expression` can be a computation. Still, for readability and to avoid repeating logic, it is often cleaner to define an alias in a CTE/subquery and compare in an outer query:

~~~sql
WITH previous_readings AS (
    SELECT
        time,
        sensor_id,
        temp_c,
        LAG(temp_c) OVER (
            PARTITION BY sensor_id
            ORDER BY time
        ) AS previous_temp
    FROM temperature
)
SELECT
    time,
    sensor_id,
    temp_c,
    previous_temp,
    temp_c - previous_temp AS temp_delta
FROM previous_readings
ORDER BY sensor_id, time;
~~~

A CTE separates two concerns: first finding the previous row's value, then using that value to compute deltas or percentage changes.


## 4. LEAD(): Retrieving the Following Row's Value

### 4.1. Syntax and Parameters

~~~sql
LEAD(expression [, offset [, default]])
OVER (
    PARTITION BY ...
    ORDER BY ...
)
~~~

`LEAD` shares the same signature as `LAG`, but steps forward toward subsequent rows in the partition according to the chosen order.

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LEAD(temp_c, 1) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) AS next_temp
FROM temperature
ORDER BY sensor_id, time;
~~~

With `ORDER BY time ASC`, `next_temp` is the value of the next chronological reading. The final row of each sensor has no following row and returns `NULL` unless a default is given.

### 4.2. When to Use LEAD?

- Look ahead to the next reading to compute forward differences.
- Compare the current state against the next state to identify upcoming state transitions.
- Measure the time interval until the next write.
- Inspect spacing between events and spot abnormal gaps.
- Attach an interval's end timestamp to its start record when data is modeled as event boundaries.

Example computing delta to the next reading:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LEAD(temp_c) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) - temp_c AS next_temp_delta
FROM temperature
ORDER BY sensor_id, time;
~~~

A positive delta means the next reading is higher than the current one; a negative delta means it dropped. This compares against a stored subsequent row, not a future forecast.

### 4.3. Offset and Default in LEAD

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LEAD(temp_c, 2, -1.0) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) AS temp_two_rows_ahead
FROM temperature
ORDER BY sensor_id, time;
~~~

Offset `2` fetches the value two rows ahead in the same partition. If no row exists at that position, the expression returns `-1.0`. The default must be type-compatible with `expression`; avoid arbitrary sentinel values if they could be mistaken for real measurements.

## 5. Practice Dataset: Two Sensors with Different Sampling Cadences

### 5.1. Sample Data

Use the `temperature` measurement with tags `site` and `sensor_id`, and field `temp_c`. Two sensors report at different cadences:

| time (UTC) | site | sensor_id | temp_c |
| --- | --- | --- | ---: |
| 2025-01-01 10:00 | hcm | th-01 | 20.0 |
| 2025-01-01 10:05 | hcm | th-01 | 22.0 |
| 2025-01-01 10:15 | hcm | th-01 | 21.5 |
| 2025-01-01 10:30 | hcm | th-01 | 25.0 |
| 2025-01-01 10:00 | hcm | th-02 | 30.0 |
| 2025-01-01 10:10 | hcm | th-02 | 31.0 |
| 2025-01-01 10:20 | hcm | th-02 | 33.0 |
| 2025-01-01 10:30 | hcm | th-02 | 32.0 |

In this example, `sensor_id` separates the two series. If sensor IDs are only unique per site, still partition by both `site` and `sensor_id` so data is never cross-compared when scaling to multiple locations.

### 5.2. Querying Previous, Next, and Delta

~~~sql
SELECT
    time,
    site,
    sensor_id,
    temp_c,
    LAG(temp_c, 1) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS previous_temp,
    temp_c - LAG(temp_c, 1) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS delta_from_previous,
    LEAD(temp_c, 1) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS next_temp
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time < '2025-01-01T11:00:00Z'
ORDER BY site, sensor_id, time;
~~~

Expected output:

| sensor_id | time | temp_c | previous_temp | delta_from_previous | next_temp |
| --- | --- | ---: | ---: | ---: | ---: |
| th-01 | 10:00 | 20.0 | NULL | NULL | 22.0 |
| th-01 | 10:05 | 22.0 | 20.0 | 2.0 | 21.5 |
| th-01 | 10:15 | 21.5 | 22.0 | -0.5 | 25.0 |
| th-01 | 10:30 | 25.0 | 21.5 | 3.5 | NULL |
| th-02 | 10:00 | 30.0 | NULL | NULL | 31.0 |
| th-02 | 10:10 | 31.0 | 30.0 | 1.0 | 33.0 |
| th-02 | 10:20 | 33.0 | 31.0 | 2.0 | 32.0 |
| th-02 | 10:30 | 32.0 | 33.0 | -1.0 | NULL |

The first and last rows of each sensor have `NULL` in columns lacking an adjacent row. Values from `th-01` are never used as previous/next for `th-02` because `PARTITION BY site, sensor_id` isolates the two series.

### 5.3. Computing Percentage Change

Percentage change relative to the previous reading:

\[
\text{percent change} =
\frac{\text{current} - \text{previous}}{\text{previous}} \times 100
\]

Use a CTE so `LAG` is computed only once:

~~~sql
WITH compared AS (
    SELECT
        time,
        site,
        sensor_id,
        temp_c,
        LAG(temp_c) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_temp
    FROM temperature
    WHERE
        time >= '2025-01-01T10:00:00Z'
        AND time < '2025-01-01T11:00:00Z'
)
SELECT
    time,
    site,
    sensor_id,
    temp_c,
    previous_temp,
    temp_c - previous_temp AS delta_temp,
    CASE
        WHEN previous_temp IS NULL OR previous_temp = 0 THEN NULL
        ELSE ROUND(
            100.0 * (temp_c - previous_temp) / previous_temp,
            2
        )
    END AS percent_change
FROM compared
ORDER BY site, sensor_id, time;
~~~

The `CASE` guard prevents division by zero and preserves `NULL` when no prior value exists. For sensor `th-01`:

- 10:05: increased by `2.0°C`, equal to `10%`.
- 10:15: decreased by `0.5°C`, equal to roughly `-2.27%`.
- 10:30: increased by `3.5°C`, equal to roughly `16.28%`.

Percentage change does not replace absolute delta. When the previous value is near zero, percentages can appear huge even for small absolute changes.

### 5.4. Computing Time Elapsed Between Two Readings

You can use `LAG(time)` to determine how long ago the previous reading occurred:

~~~sql
WITH intervals AS (
    SELECT
        time,
        site,
        sensor_id,
        temp_c,
        LAG(time) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_time
    FROM temperature
)
SELECT
    time,
    site,
    sensor_id,
    temp_c,
    previous_time,
    to_unixtime(time) - to_unixtime(previous_time) AS seconds_since_previous
FROM intervals
ORDER BY site, sensor_id, time;
~~~

For `th-01`, the spacing between readings is `300`, `600`, and `900` seconds respectively. For `th-02`, every spacing is `600` seconds. The first row of each sensor has `previous_time = NULL`, so elapsed seconds is also `NULL`.

This is a way to verify whether data arrives at its expected cadence. If a sensor is configured to report every 5 minutes yet `seconds_since_previous` occasionally hits `1,800` seconds, the source may be delayed or dropping samples. `LAG` helps detect gaps without diagnosing root causes by itself.

## 6. Previous/Next Row vs. Fixed Point in Time

### 6.1. LAG Is Not "Exactly One Hour Ago"

Suppose a sensor writes at `10:00`, `10:07`, and `11:00`. At `11:00`:

- `LAG(value, 1)` returns the value at `10:07` because that is the preceding row.
- It does not fetch the value at `10:00` just because `10:00` was one hour ago.
- If you need the exact timestamp `10:00`, compare timestamps using interval arithmetic.

This distinction is critical when data is irregularly sampled, delayed, or emitted only on value changes.

### 6.2. Self-Join for Exactly One Hour Ago

Example fetching the value from the same sensor exactly one hour earlier:

~~~sql
SELECT
    current.time,
    current.site,
    current.sensor_id,
    current.temp_c AS current_temp,
    previous.temp_c AS temp_one_hour_ago,
    current.temp_c - previous.temp_c AS hourly_delta
FROM temperature AS current
LEFT JOIN temperature AS previous
    ON current.site = previous.site
    AND current.sensor_id = previous.sensor_id
    AND previous.time = current.time - INTERVAL '1 hour'
WHERE
    current.time >= '2025-01-01T10:00:00Z'
    AND current.time < '2025-01-01T12:00:00Z'
ORDER BY current.site, current.sensor_id, current.time;
~~~

`LEFT JOIN` preserves the current reading even when no record exists exactly one hour earlier; in that case `previous` columns are `NULL`. Join predicates must include all series-identifying tags—omitting `sensor_id` or `site` can match two different entities by mistake.

### 6.3. When to Use LAG vs. Self-Join?

| Requirement | Approach | Why |
| --- | --- | --- |
| Compare with immediately preceding reading | `LAG(value, 1)` | Offset by row position |
| Compare with two readings earlier | `LAG(value, 2)` | Offset by row position |
| Compare with immediately following reading | `LEAD(value, 1)` | Next-row lookup |
| Compare with exactly 15 minutes ago | Self-join on `time - INTERVAL '15 minutes'` | Matches target timestamp |
| Compare with nearest record before a timestamp (not necessarily exact) | Time-bounded join selecting closest record with clear logic | Requires nearest-match rule |
| Find gaps between readings | `time - LAG(time)` or epoch difference | Measures actual elapsed time between adjacent rows |

Do not substitute `LAG(value, 1)` for a self-join when business logic demands an exact time offset. The two operations answer different questions.

## 7. State Analysis and Change Detection

### 7.1. Detecting State Changes

Suppose the `service_health` measurement has a `state` field and a `host` tag. You can retrieve the previous state:

~~~sql
WITH state_history AS (
    SELECT
        time,
        host,
        state,
        LAG(state) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_state
    FROM service_health
)
SELECT
    time,
    host,
    previous_state,
    state AS current_state,
    CASE
        WHEN previous_state IS NULL THEN 'first_observation'
        WHEN previous_state <> state THEN 'changed'
        ELSE 'unchanged'
    END AS state_change
FROM state_history
ORDER BY host, time;
~~~

The first row per host is `first_observation` since no prior state exists. When `state` differs from `previous_state`, the output is `changed`. This detects observed changes between two consecutive samples; it does not prove the transition occurred at the exact current timestamp if the source only polls periodically.

### 7.2. Returning Only Transition Rows

Wrap the query above in a CTE and filter `state_change = 'changed'` in the outer query. Do not compare `state` against `LAG(state)` in the `WHERE` clause at the same query level, because `WHERE` filters rows before window functions are evaluated.

Example:

~~~sql
WITH state_history AS (
    SELECT
        time,
        host,
        state,
        LAG(state) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_state
    FROM service_health
),
transitions AS (
    SELECT
        time,
        host,
        previous_state,
        state AS current_state
    FROM state_history
    WHERE previous_state IS NOT NULL
      AND previous_state <> state
)
SELECT *
FROM transitions
ORDER BY host, time;
~~~

### 7.3. Using LEAD to Find the Next Record's Timestamp

`LEAD(time)` can append the timestamp of the next reading:

~~~sql
SELECT
    time,
    host,
    state,
    LEAD(time) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS next_time,
    LEAD(state) OVER (
        PARTITION BY host
        ORDER BY time
    ) AS next_state
FROM service_health
ORDER BY host, time;
~~~

If a row has `state = 'critical'` and `next_state = 'healthy'`, the data shows the next observation returned to healthy. The duration between `critical` and the `healthy` observation is the interval between the two timestamps, not proof of the exact recovery instant unless transitions are emitted as events.

### 7.4. Counting State Transition Events

Once `previous_state` is computed, you can emit a `1`/`0` flag for each row where state changed:

~~~sql
WITH state_history AS (
    SELECT
        time,
        host,
        state,
        LAG(state) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_state
    FROM service_health
)
SELECT
    time,
    host,
    previous_state,
    state,
    CASE
        WHEN previous_state IS NOT NULL
         AND previous_state <> state THEN 1
        ELSE 0
    END AS transition_flag
FROM state_history
ORDER BY host, time;
~~~

Summing `transition_flag` per host or per day can count observed changes. Do not count the first row of each partition as a transition since it has no prior state to compare against.


## 8. LAG for Counters: Computing Increases and Handling Resets

### 8.1. Counters Differ from Gauges

A gauge can rise or fall—for example, temperature, CPU utilization, or queue depth. A counter accumulates over time—for example, total requests, total bytes, or total errors since process startup. Counters normally increase, though they can reset to `0` when a process restarts.

Summing raw counter snapshots double-counts prior totals. You must take the difference between consecutive readings:

~~~text
increase = current_counter - previous_counter
~~~

`LAG` fetches the previous value; subtraction reveals the increase between two observations when no counter reset occurred.

### 8.2. Computing Non-Negative Increases

~~~sql
WITH counter_history AS (
    SELECT
        time,
        host,
        requests_total,
        LAG(requests_total) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_requests
    FROM metrics
)
SELECT
    time,
    host,
    requests_total,
    previous_requests,
    GREATEST(requests_total - previous_requests, 0) AS requests_increase
FROM counter_history
ORDER BY host, time;
~~~

Example:

| time | host | requests_total | previous_requests | requests_increase |
| --- | --- | ---: | ---: | ---: |
| 00:00 | api-01 | 1000 | NULL | 0 |
| 01:00 | api-01 | 1250 | 1000 | 250 |
| 02:00 | api-01 | 1600 | 1250 | 350 |
| 03:00 | api-01 | 50 | 1600 | 0 |
| 04:00 | api-01 | 300 | 50 | 250 |

`GREATEST(delta, 0)` discards negative increases caused by a counter reset. This is a conservative policy: on the reset row, the increase is recorded as `0` to avoid emitting a large negative delta. If the counter genuinely reset to `0`, this drops requests that may have occurred after the reset and before the next read.

### 8.3. Alternative Policy When Reset to 0 Is Known

If you know for sure the counter resets to `0` and assume at most one reset occurred between two samples, you can take the current value as the observed post-reset increase:

~~~sql
CASE
    WHEN previous_requests IS NULL THEN 0
    WHEN requests_total >= previous_requests
        THEN requests_total - previous_requests
    ELSE requests_total
END AS requests_increase
~~~

For `1600 → 50`, the increase on the reset row becomes `50` instead of `0`. Only apply this policy when resets to `0` are verified. If a counter can reset to a non-zero baseline, reset multiple times between samples, or change series identity, additional process start/restart metadata is needed for accuracy.

A cleaner design is including `instance_id` or `process_start_time` in the tag/schema and partitioning by both host and instance. When the process restarts, a new series starts; counters from the new process are never compared against the old process.

### 8.4. Computing Per-Second Rates

A counter increase is not a rate if spacing between readings varies. To calculate requests per second, divide the increase by the actual elapsed time between timestamps:

~~~sql
WITH counter_history AS (
    SELECT
        time,
        host,
        requests_total,
        LAG(requests_total) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_requests,
        LAG(time) OVER (
            PARTITION BY host
            ORDER BY time
        ) AS previous_time
    FROM metrics
)
SELECT
    time,
    host,
    requests_total,
    previous_requests,
    GREATEST(requests_total - previous_requests, 0) AS requests_increase,
    CASE
        WHEN previous_time IS NULL
          OR previous_requests IS NULL
          OR requests_total IS NULL
          OR time = previous_time THEN NULL
        ELSE GREATEST(requests_total - previous_requests, 0)
             / (to_unixtime(time) - to_unixtime(previous_time))
    END AS requests_per_second
FROM counter_history
ORDER BY host, time;
~~~

`to_unixtime()` converts a timestamp into seconds since the Unix epoch. The difference between two results is the exact elapsed seconds between samples. Whether the sampling gap is 30 seconds or 5 minutes, the division uses real elapsed time instead of assuming a fixed interval.

Note: this example uses the conservative zero-on-negative policy. If post-reset counts from `0` should be preserved, replace `GREATEST(...)` with the `CASE` policy consistently for both increase and rate.

### 8.5. Summing Increases with a Window Aggregate

After computing non-negative deltas, a window aggregate can generate a running total:

~~~sql
WITH counter_diffs AS (
    SELECT
        time,
        host,
        GREATEST(
            requests_total - LAG(requests_total) OVER (
                PARTITION BY host
                ORDER BY time
            ),
            0
        ) AS requests_increase
    FROM metrics
)
SELECT
    time,
    host,
    requests_increase,
    SUM(requests_increase) OVER (
        PARTITION BY host
        ORDER BY time
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_increase
FROM counter_diffs
ORDER BY host, time;
~~~

The first CTE calculates increases between readings; the outer query accumulates those increases over time per host. This is the total since the start of the queried dataset, not necessarily since process startup if `WHERE` restricted the query to a short window.

## 9. WHERE, Time Ranges, and the First Partition Row

### 9.1. WHERE Filters Data Before Window Functions Evaluate

A common mistake is filtering strictly to the display range before calling `LAG`. Suppose data exists at `09:55`, `10:00`, and `10:05`, but the query starts at `10:00`:

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LAG(temp_c) OVER (
        PARTITION BY sensor_id
        ORDER BY time
    ) AS previous_temp
FROM temperature
WHERE time >= '2025-01-01T10:00:00Z'
  AND time < '2025-01-01T11:00:00Z';
~~~

The `10:00` row becomes the first remaining row in the query's partition, so `previous_temp` is `NULL`. The `09:55` record was removed by `WHERE` before `LAG` ran.

To compare the first row in the display range against the row immediately preceding that range, fetch extra history prior to the start timestamp, compute `LAG`, and then filter the output for display.

### 9.2. Using a CTE to Extend Lookback

~~~sql
WITH history AS (
    SELECT
        time,
        site,
        sensor_id,
        temp_c
    FROM temperature
    WHERE
        time >= '2025-01-01T09:00:00Z'
        AND time < '2025-01-01T11:00:00Z'
),
compared AS (
    SELECT
        time,
        site,
        sensor_id,
        temp_c,
        LAG(temp_c) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_temp
    FROM history
)
SELECT
    time,
    site,
    sensor_id,
    temp_c,
    previous_temp,
    temp_c - previous_temp AS delta_temp
FROM compared
WHERE time >= '2025-01-01T10:00:00Z'
ORDER BY site, sensor_id, time;
~~~

Here the query reads history from `09:00`, computes `LAG` over the extended set, and outputs rows only from `10:00` onward. Choose a lookback long enough to cover the preceding row needed for comparison. If data is highly irregular with unbounded gaps, a fixed lookback may still miss a predecessor; in that case, design dedicated logic to locate the prior record.

### 9.3. LAG and NULL

Distinguish four cases:

- No preceding row in the partition: `LAG` returns `NULL` when no default is given.
- Preceding row exists, but its expression value is `NULL`: `LAG` also returns `NULL`.
- Preceding row has value `0`: `LAG` returns `0`, not `NULL`.
- Preceding row existed, but `WHERE` excluded it before the window ran: `LAG` does not see that row.

If a field was omitted when a point was written, its queried value may be `NULL`. Do not turn `NULL` into `0` if `0` is a real measurement. Use `CASE` or null-handling functions to distinguish missing data from zero per business rules.

### 9.4. Duplicate Timestamps and Non-Unique Ordering

If multiple rows in the same partition share a timestamp, `ORDER BY time` is insufficient to determine order among them. `LAG`/`LEAD` may then pick adjacent rows in an indeterminate order.

If your schema has a secondary key such as `event_id` or `sequence_no`, include it in the ordering:

~~~sql
OVER (
    PARTITION BY sensor_id
    ORDER BY time, sequence_no
)
~~~

Do not invent a synthetic ID solely to make a query run. If the source lacks a tie-breaking order and concurrent records carry distinct meanings, define duplicate-handling rules at the data layer.

### 9.5. Missing Tags in Partition Corrupt Results

For instance, partitioning only by `site` mixes all sensors at a site together. If the goal is comparing within the same sensor, add `sensor_id` to the partition. Similarly, if one host runs multiple independent processes or services, add the corresponding identifying tag.

Do not mechanically put every tag into `PARTITION BY`. Pick the columns that define one logical series. Overly broad partitions mix unrelated series; overly granular partitions can produce single-row partitions where most `LAG`/`LEAD` values become `NULL`.

## 10. Limitations and Query Choices

### 10.1. LAG/LEAD Compare by Row, Without Interpolating

If a sensor has samples at `10:00` and `10:30`, `LAG` at `10:30` returns the `10:00` value. It does not interpolate a `10:15` value. When values are needed at timestamps without records, pick an appropriate interpolation or downsampling method; `LAG`/`LEAD` do not synthesize time rows.

### 10.2. LEAD Is Not Forecasting

`LEAD(value, 1)` only reads the next row already present in the dataset. It does not predict unrecorded future values. Use `LEAD` for offline analysis, event sequence inspection, or annotating records with subsequent observations; never label it as a forecast.

### 10.3. LAG/LEAD with Aggregate Window Functions

`LAG`/`LEAD` can be combined with window aggregates in the same SQL statement—for example, comparing the current reading against the sensor's average. Split steps into CTEs when expressions repeat or become hard to read. Each function must use the proper partition and order; do not assume one window definition fits everything when scopes differ.

### 10.4. Product and Query Language Scope

This lesson uses InfluxDB 3 SQL window functions. Do not port `LAG`/`LEAD` syntax directly into InfluxDB 1.x InfluxQL or InfluxDB 2.x Flux. When migrating, choose the query engine matching your running product and verify edition/release documentation.

InfluxDB 3 Core uses Apache DataFusion for SQL. Official Core SQL documentation includes examples of `LAG`, `LEAD`, `PARTITION BY`, `ORDER BY`, counter resets, and self-joins for exact time offsets. Corresponding guides exist for Enterprise, Clustered, and Cloud Serverless; always check the actual API/edition of your deployment.

## 11. Lab: Comparing Temperatures and Computing Counter Increases

### Step 1: Inspect Raw Temperature Data

~~~sql
SELECT
    time,
    site,
    sensor_id,
    temp_c
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time < '2025-01-01T11:00:00Z'
ORDER BY site, sensor_id, time;
~~~

Verify each sensor has four rows and timestamps differ between the two sensors.

### Step 2: Retrieve Previous and Next Values

~~~sql
SELECT
    time,
    sensor_id,
    temp_c,
    LAG(temp_c) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS previous_temp,
    LEAD(temp_c) OVER (
        PARTITION BY site, sensor_id
        ORDER BY time
    ) AS next_temp
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time < '2025-01-01T11:00:00Z'
ORDER BY site, sensor_id, time;
~~~

Compare: `th-01` has `previous_temp` values `NULL`, `20.0`, `22.0`, `21.5`; `th-02` has `NULL`, `30.0`, `31.0`, `33.0`. `next_temp` on each sensor's final row is `NULL`.

### Step 3: Compute Deltas and Percentages

~~~sql
WITH readings AS (
    SELECT
        time,
        sensor_id,
        temp_c,
        LAG(temp_c) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_temp
    FROM temperature
)
SELECT
    time,
    sensor_id,
    temp_c,
    previous_temp,
    temp_c - previous_temp AS delta_temp,
    CASE
        WHEN previous_temp IS NULL OR previous_temp = 0 THEN NULL
        ELSE ROUND(100.0 * (temp_c - previous_temp) / previous_temp, 2)
    END AS percent_change
FROM readings
ORDER BY sensor_id, time;
~~~

Check that `th-01` yields deltas `2.0`, `-0.5`, `3.5`; `th-02` yields deltas `1.0`, `2.0`, `-1.0`.

### Step 4: Compute Gaps Between Writes

~~~sql
WITH intervals AS (
    SELECT
        time,
        sensor_id,
        LAG(time) OVER (
            PARTITION BY site, sensor_id
            ORDER BY time
        ) AS previous_time
    FROM temperature
)
SELECT
    time,
    sensor_id,
    previous_time,
    to_unixtime(time) - to_unixtime(previous_time) AS seconds_since_previous
FROM intervals
ORDER BY sensor_id, time;
~~~

Expect `th-01` to show gaps of `300`, `600`, `900` seconds; `th-02` to show three `600`-second gaps. The first row of each partition is `NULL`.

### Step 5: Handle Counter Resets

Use the `metrics` table containing `host`, `time`, and `requests_total`. Run the non-negative increase query from Section 8.2. Confirm that when the counter drops from `1600` to `50`, the non-negative delta returns `0` under the conservative policy; when it subsequently rises from `50` to `300`, the delta is `250`.

## 12. Common Errors and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `LAG` returns `NULL` on the first row | No preceding row in partition or `WHERE` excluded historical rows | Check partition and extend lookback |
| Previous value belongs to a different sensor | `PARTITION BY` omitted identifying tags | Add required `site`, `sensor_id`, `host`, or `instance` |
| "Previous" is not chronologically prior | `OVER` missing `ORDER BY time` or sort key is non-unique | Declare chronological order and a stable secondary key |
| `LAG` does not fetch exactly 15 minutes ago | Offset counts rows, not time intervals | Use a self-join with time arithmetic |
| Huge negative counter delta | Counter reset or partition mixed processes | Apply a reset policy and partition by instance |
| Wrong rate on irregular sampling | Dividing delta by an assumed fixed period | Compute elapsed seconds from `LAG(time)` |
| Percentage change errors out | Previous value is `0` or `NULL` | Guard division by zero using `CASE` |
| `LEAD` returns `NULL` on the last row | No following row in partition | Normal behavior; pick a meaningful default if needed |
| Unstable results on duplicate timestamps | `ORDER BY` does not produce a unique order | Add a meaningful tie-breaker or deduplicate |
| Query consumes too many resources | Large partitions, wide range, or unneeded columns | Bound time range, filter tags/measurement, select only needed columns |

### Pre-Dashboard Checklist

- [ ] Identified all tags forming one logical series.
- [ ] `PARTITION BY` contains full sensor/host/service keys.
- [ ] `ORDER BY` inside `OVER` orders `time` in the intended direction.
- [ ] Added a tie-breaker if timestamps can duplicate within a partition.
- [ ] Understood that offset counts rows, not seconds.
- [ ] Defined `NULL`/default policy for leading/trailing rows.
- [ ] Extended lookback if predecessors before the display range are needed.
- [ ] Used self-join when exact fixed timestamp matching is required.
- [ ] Checked counter reset handling before computing deltas/rates.
- [ ] Verified query output against a small known dataset.

## 13. Self-Check Exercises

### Exercise 1 — Basic LAG

A sensor records temperatures `20`, `22`, `21` at three consecutive timestamps. What is `LAG(temp, 1)` ordered by time?

**Answer:** `NULL`, `20`, `22`. The first row has no predecessor in the partition.

### Exercise 2 — Basic LEAD

For the same sequence `20`, `22`, `21`, what is `LEAD(temp, 1)`?

**Answer:** `22`, `21`, `NULL`. The last row has no successor in the partition.

### Exercise 3 — Proper Partitioning

Two sensors A and B write `20`, `30`, `22`, `31` interleaved. To compare each sensor against its own prior reading, which column should you partition by?

**Answer:** Partition by sensor ID (and site if IDs are not globally unique). Without partitioning, values from A and B may be compared against each other.

### Exercise 4 — Is Offset Time-Based?

A sensor writes at `10:00`, `10:02`, and `10:30`. At `10:30`, which record does `LAG(value, 1)` fetch?

**Answer:** The `10:02` record. `LAG` fetches the previous row, not the value from one minute or one hour earlier.

### Exercise 5 — Exact Time Offset

You need to compare against the value from exactly 15 minutes ago in irregularly sampled data. Should you use `LAG` or a self-join?

**Answer:** A self-join matching sensor ID and `previous.time = current.time - INTERVAL '15 minutes'`. `LAG` only retrieves the immediately preceding row.

### Exercise 6 — Counter Reset

A counter reads `1000`, `1250`, `1600`, `50`, `300`. Using `GREATEST(current - previous, 0)`, what are the increases?

**Answer:** `0`, `250`, `350`, `0`, `250`. This policy drops the negative delta on the reset row; if resets to `0` are guaranteed and post-restart counts must be retained, use a `CASE` statement to return the current value on the reset row.

### Exercise 7 — WHERE and Preceding Rows

Records exist at `09:55` and `10:00`. A query's `WHERE` filters from `10:00` onward, then calls `LAG`. Why does the `10:00` row receive `NULL`?

**Answer:** `WHERE` excludes the `09:55` record before the window function runs. To include the predecessor, use a CTE/subquery with a wider lookback, compute `LAG`, and filter the final output in the outer query.

### Exercise 8 — Duplicate Timestamps

Two records from the same sensor share the same timestamp but differ in `event_id`. Why might `ORDER BY time` alone be insufficient?

**Answer:** Ordering between the two concurrent rows is not uniquely determined. Add `event_id`/`sequence_no` as a secondary sort key if it is meaningful and stable.

### Exercise 9 — Percentage Change

The previous value is `0` and the current value is `5`. Why shouldn't you compute percentage change directly?

**Answer:** A zero denominator makes division undefined. Use `CASE` to return `NULL` or a distinct business status when the previous value is `0`.

### Exercise 10 — Is LEAD a Forecast?

A `LEAD` query returns `28°C` for the next row. Does that mean the sensor will reach `28°C` in the future?

**Answer:** No. It is the value of the next row already recorded in the dataset, not a forecast of an unrecorded future value.

## 14. Key Takeaways

- `LAG(expression, offset, default)` fetches `expression` from a preceding row in the same partition; default offset is `1`.
- `LEAD(expression, offset, default)` fetches `expression` from a following row in the same partition.
- `PARTITION BY` must represent one logical series: sensor, host, device, or process instance.
- `ORDER BY time ASC` inside `OVER` establishes chronological order; trailing `ORDER BY` only sorts displayed results.
- First rows under `LAG` and last rows under `LEAD` return `NULL` unless a default is provided.
- Offsets count rows, not time intervals. Use a self-join with interval arithmetic when an exact prior timestamp is required.
- `LAG` enables deltas, percentage changes, rates, and counter increases; handle `NULL`, division by zero, and counter resets explicitly.
- `WHERE` filters input before window functions run. To include predecessors before the display window, widen the lookback and filter in the outer query.
- Duplicate timestamps need a stable tie-breaker if row ordering affects results.
- These are InfluxDB 3 SQL window functions; do not assume identical syntax applies to InfluxQL 1.x or Flux 2.x.

## Official References

1. [InfluxDB 3 Core — Compare values in SQL queries: LAG, LEAD, percentage change, exact time offsets, and counter resets](https://docs.influxdata.com/influxdb3/core/query-data/sql/compare-values/)
2. [InfluxDB 3 Core — SQL window functions: OVER, PARTITION BY, ORDER BY, and window frames](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/)
3. [InfluxDB 3 Core — SQL reference: syntax, CTEs, identifiers, and timestamps](https://docs.influxdata.com/influxdb3/core/reference/sql/)
4. [InfluxDB 3 Enterprise — Compare values in SQL queries](https://docs.influxdata.com/influxdb3/enterprise/query-data/sql/compare-values/)
5. [InfluxDB Clustered — Compare values in SQL queries](https://docs.influxdata.com/influxdb3/clustered/query-data/sql/compare-values/)
6. [InfluxDB Cloud Serverless — Compare values in SQL queries](https://docs.influxdata.com/influxdb3/cloud-serverless/query-data/sql/compare-values/)
7. [InfluxDB 3 Core — SQL time and date functions: to_unixtime() and interval operations](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/)

*The documentation and syntax in this lesson are based on current InfluxDB 3 Core SQL. Test queries against your target edition/release and database schema before deployment. This lesson has not yet undergone the STEP 6 NEW technical Content QA pass.*
