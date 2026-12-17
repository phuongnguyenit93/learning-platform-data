# Distinguishing Sample Mean and Time-Weighted Average

> **Chapter:** Data Correctness. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson distinguishes the arithmetic mean of measurements from the time-weighted average representing a value over an observation interval. The focus is on bias under irregular sampling, two common estimation models (holding the value until the next measurement and linear interpolation), formula-based calculation, appropriate selection for gauges/states/counters, and implementations using Flux, InfluxQL, and InfluxDB 3 SQL.

## 1. Objectives and Scope

A temperature sensor may send data every minute when the environment is stable, yet send more frequently when fluctuations are detected. An industrial device may send state only when the state changes. A monitoring system may lose connectivity for several minutes and then send a burst of buffered points. In these cases, the question "what is the average temperature over one hour?" is not necessarily answered accurately by summing the values and dividing by the number of samples.

Two calculations are often confused:

- **Sample mean:** each measurement has equal weight.
- **Time-weighted average:** each value is weighted by the duration of time it represents.

After this lesson, learners will be able to:

1. Distinguish the question "average of the measurements" from "average value over time".
2. Explain why irregular sampling can skew the sample mean away from the time-weighted average.
3. Compute both sample mean and time-weighted average from the same series of points.
4. Distinguish the step/last-observation-carried-forward (hold) model from linear interpolation.
5. Choose the appropriate model for gauges, states, setpoints, counters, and events.
6. Handle gaps, window boundaries, late-arriving data, and duplicate timestamps.
7. Use `timeWeightedAvg()` in Flux, understand the role of `INTEGRAL()` in InfluxQL, and construct the calculation using `LAG()` in InfluxDB 3 SQL.
8. Report time coverage and calculation assumptions to avoid presenting a number that looks precise but misrepresents the data.

**Scope:** focuses on the correctness of the two types of averages in time-series data. The lesson does not go into schema design, general downsampling, dashboards, or alerting. SQL and Flux examples are illustrative; verify that functions exist in your running version/edition.

## 2. Two Different Statistical Questions

### 2.1. Sample Mean

Given n measurements with values x₁, x₂, …, xₙ, the arithmetic mean is:

\[
\bar{x}_{sample} = \frac{1}{n}\sum_{i=1}^{n}x_i
\]

Each measurement contributes equally, regardless of whether two measurements are one second apart or one hour apart.

Example: three measurements are 10, 20, and 30 respectively. The sample mean is:

\[
(10+20+30)/3 = 20
\]

This is the right answer if the goal is the average of the three records or the average of the inspections performed.

### 2.2. Time-Weighted Average

If x(t) represents the value over time in the interval [T₀,T₁], the time-weighted average is:

\[
\bar{x}_{time} =
\frac{1}{T_1-T_0}\int_{T_0}^{T_1}x(t)\,dt
\]

A value lasting 50 minutes has a much larger impact than a value lasting only 10 seconds. This metric is appropriate when the question is "at what level did the device operate throughout the time interval?" or "what was the average temperature experienced by the environment?".

To compute from discrete points, an assumption must be made about the path of x(t) between two measurements. No single interpolation method is right for all data types:

- For states or setpoints held constant until a new notification arrives, a step/hold model is usually reasonable.
- For physical quantities varying continuously that can be approximated linearly between measurements, a linear interpolation model may be suitable.

A time-weighted average is therefore a model-based estimate, not a calculation that eliminates all data uncertainty.

## 3. Why Does Sample Mean Skew Under Irregular Sampling?

### 3.1. Example with the Same Series of Points

Suppose a sensor records three points between 08:00 and 08:09:

| Timestamp | Value | Duration to Next Point |
| --- | ---: | ---: |
| 08:00 | 10 | 1 minute |
| 08:01 | 20 | 8 minutes |
| 08:09 | 20 | End |

Sample mean:

\[
\bar{x}_{sample}=(10+20+20)/3=16.67
\]

If each value is treated as held until the next measurement (LOCF), value 10 represents one minute and value 20 represents eight minutes:

\[
\bar{x}_{step}=\frac{10\times1+20\times8}{1+8}
=\frac{170}{9}=18.89
\]

If linear variation between points is assumed, the area of each segment is a trapezoid:

\[
A_1=\frac{10+20}{2}\times1=15
\]

\[
A_2=\frac{20+20}{2}\times8=160
\]

\[
\bar{x}_{linear}=\frac{15+160}{9}=19.44
\]

| Method | Result | Meaning |
| --- | ---: | --- |
| Sample mean | 16.67 | Average of the three records |
| Time-weighted, step/hold | 18.89 | Average if each value holds until the next measurement |
| Time-weighted, linear | 19.44 | Average of trapezoidal areas between points |

Three different results arise from the exact same three points. The discrepancy is not an arithmetic bug; each calculation answers a different question.

### 3.2. Dense Sampling During Anomalies Skews Sample Mean

Suppose a sensor sends only one sample every 10 minutes when the machine runs stably, but sends one sample every second during abnormal vibration. Over one hour:

- Most of the time the machine runs normally and produces few samples.
- A brief burst of heavy vibration produces hundreds of samples.

Sample mean gives each record an equal vote, so the densely sampled vibration burst can dominate the result. If the question is "for what proportion of time did the machine vibrate heavily?", time weighting and an appropriate representation model are required.

### 3.3. When Is Sample Mean Still the Right Answer?

Sample mean is not an inferior calculation. It is appropriate when:

- The goal is the average of actual measurements, such as the average inspection score per manufactured item.
- Sampling is regular and each point represents an approximately equal duration of time.
- Each sample carries equal statistical weight by experimental design.
- You need statistics on the distribution of records, not exposure over time.

If a sampling schedule is intentionally designed to take more samples in a region of interest, sample mean reflects the distribution of observations under that design; it does not necessarily represent real elapsed time.

## 4. Discrete Formulas and Interpolation Models

Suppose points are ordered in ascending time:

\[
(t_0,x_0),(t_1,x_1),\ldots,(t_n,x_n)
\]

with Δtᵢ = tᵢ₊₁ − tᵢ.

### 4.1. Step Model: Carrying the Last Observation Forward

If value xᵢ is held from tᵢ up to before tᵢ₊₁, the area is:

\[
A_i=x_i\Delta t_i
\]

Average under the hold model:

\[
\bar{x}_{step}=
\frac{\sum_{i=0}^{n-1}x_i\Delta t_i}
{\sum_{i=0}^{n-1}\Delta t_i}
\]

This model suits:

- `on/off`, `healthy/unhealthy` states sent on change.
- Machine setpoints until an operator changes the value.
- Systems recording in sample-and-hold style.
- Connection or operational states taking effect from the time of emission.

You must confirm that a point means the state takes effect starting at its timestamp. If the timestamp marks the end of validity, convert the convention before applying the formula.

### 4.2. Linear Model: Trapezoidal Rule

If values are assumed to change linearly between two points, the segment area is:

\[
A_i=\frac{x_i+x_{i+1}}{2}\Delta t_i
\]

Linear average:

\[
\bar{x}_{linear}=
\frac{\sum_{i=0}^{n-1}
\left(\frac{x_i+x_{i+1}}{2}\right)\Delta t_i}
{\sum_{i=0}^{n-1}\Delta t_i}
\]

This is the trapezoidal rule. It is more appropriate when a quantity is assumed to vary continuously—such as temperature, pressure, or speed—provided intervals between samples are short enough and free of abrupt step changes.

### 4.3. The Two Models Are Not Arbitrarily Interchangeable

| Characteristic | Step / Hold (LOCF) | Linear |
| --- | --- | --- |
| Assumption | Old value remains in effect until the next update | Value changes steadily between two measurements |
| Segment area | xᵢ × Δtᵢ | (xᵢ + xᵢ₊₁) × Δtᵢ / 2 |
| Suitable for | States, setpoints, discrete statuses | Continuous gauges, smoothly varying signals |
| Risk | Holding an old value too long during data loss | Smoothing across step jumps or sudden events |

For example, `ON` at 08:00 and `OFF` at 08:30: if timestamps mark state transitions, the hold model shows the device was ON for 30 minutes. Linearly interpolating between two boolean values has no physical meaning.

Conversely, for temperatures of 20°C at 08:00 and 24°C at 08:10, linear interpolation assumes temperature rose steadily over 10 minutes. The hold model assumes temperature stayed at 20°C until exactly 08:10 and then switched to 24°C. Choose based on sensor characteristics and analytical goals.

## 5. Examples by Data Type

### 5.1. Gauge: Temperature, Pressure, CPU Utilization

A gauge reflects a measured level at sampling time. If the sampling period is stable, sample mean is usually an easy-to-understand statistic. If sampling is irregular, time-weighted average may be better for the question of average level over time.

For ambient temperature:

- Use linear interpolation when the sensor samples frequently enough and temperature does not jump abruptly.
- Use hold/step when data represents snapshots and business rules treat each measurement as valid until the next update.
- If a sensor loses connectivity for 30 minutes, do not assume the last temperature remains valid for all 30 minutes; set a maximum data age threshold.

### 5.2. Discrete States and Setpoints

For machine states, each change generates a new event. The time-weighted average of a 0/1 boolean variable can express the fraction of time spent in state 1:

\[
\text{ON ratio}=
\frac{\text{ON duration}}{\text{evaluated duration}}
\]

For example, if a device is ON for 45 minutes in a one-hour window, the ON ratio is 75%. The sample mean of state events does not carry the same meaning, because events could happen many times within a very short span.

### 5.3. Cumulative Counters

Counters such as total bytes, request counts, or restart counts increase over time and can reset. Averaging raw counter values usually does not answer average throughput questions.

If an average rate is needed, calculate counter delta divided by time:

\[
\text{rate}=\frac{x_{i+1}-x_i}{t_{i+1}-t_i}
\]

Then handle resets, rollovers, negative values, or lost points per counter rules. Do not apply a gauge time-weighted average formula directly to cumulative counters.

### 5.4. Event Counts and Rare Events

For events, questions are typically event counts, rate per minute/hour, or inter-event duration. `COUNT` and rate are more appropriate than the sample mean of an event field. If an event carries a state with lasting validity, explicitly model the validity duration and then compute time proportion.

## 6. Time Boundaries, Gaps, and Incomplete Data

### 6.1. You Must Define the Exact Interval to Compute

A time-weighted average is always tied to an interval [T₀,T₁]. You must agree on:

- Whether T₀ and T₁ are in UTC or a business timezone.
- How points exactly at T₀/T₁ are handled.
- Whether a point before T₀ is used to determine the active value at the start of the interval.
- Whether a point after T₁ is used to interpolate to the end of the interval.
- Whether periods of missing data count in the denominator or are excluded from coverage.

You cannot treat the average of observed segments as the average of the entire window if parts of the interval are uncovered.

### 6.2. Points Before and After the Window

With the hold model, to compute starting from T₀, you typically need the most recent state before or at T₀; otherwise, it is unknown which value is active at the start of the window.

With the linear model, if T₀ falls between two points, both endpoints are needed to interpolate the value at T₀. Likewise, if T₁ falls between two points, a point after T₁ is needed to interpolate to the boundary.

A proper procedure must clip segments strictly to [T₀,T₁], not include segments extending outside the window. Do not extrapolate before the first point or after the last point without an explicit policy.

### 6.3. Long Gaps and Stale Values

Suppose a sensor sends a sample at 08:00 and then disconnects until 09:00. Holding the last value across the entire hour assumes the measurement stayed unchanged without evidence.

Common ways to handle this:

1. **Cap the hold duration:** carry the value forward only up to a specified TTL or `max_gap`; afterward mark no coverage.
2. **Exclude overly long segments:** do not add areas of segments exceeding the threshold, and report low coverage.
3. **Flag quality:** return both the average and coverage so readers know the result rests on only part of the window.
4. **Use a domain-specific model:** for state events emitted on change, an old value may remain valid until the next event; for continuous sensors, a long data-loss gap may not be interpolated.

Do not replace gaps with 0 unless 0 is truly a measured value. "No sample" is different from "value equals 0".

### 6.4. Reporting Coverage

You should also compute:

\[
\text{coverage}=
\frac{\text{duration of valid segments}}
{T_1-T_0}
\]

For example, if an average is computed over 45 minutes of valid data in a 60-minute window, coverage is 75%. Decide whether to publish that average or return an insufficient-data status.

### 6.5. Duplicate Timestamps, Out-of-Order, and Late Arrivals

Before computing:

- Sort points by ascending timestamp within each series.
- Define rules when multiple records share the same timestamp; do not create segments with Δt = 0.
- Check whether late-arriving data changes results of already-computed windows.
- Distinguish event time (measurement/occurrence time) from ingestion time (server arrival time).
- Filter or handle null values according to the chosen policy.

Compute separately per series/tag set (e.g., `site`, `device`, `sensor`). Do not merge different sensors into a single series simply because their timestamps are close.

## 7. Implementation on InfluxDB OSS 2.x with Flux

### 7.1. timeWeightedAvg()

Flux provides the `timeWeightedAvg()` function to calculate the time-weighted average of non-null values in the `_value` column for each input table. Flux documentation describes time weighting via a linearly interpolated integral; the `unit` parameter is required.

Example:

~~~flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> timeWeightedAvg(unit: 1s)
~~~

The result returns one float `_value` per table. The default group key from `from()` typically separates tags/series; check the group key to ensure each table corresponds to exactly one sensor/series to calculate. If `group()` was used earlier, verify grouping so multiple devices are not merged into one calculation.

`timeWeightedAvg()` is a direct choice when linear interpolation assumptions fit. Do not use it for booleans or hold-style setpoints if semantics demand a step model.

### 7.2. integral() and timeWeightedAvg() Differ

`integral()` computes the area under the curve over a time unit; it does not automatically return a duration-normalized average. Parameters include:

- `unit`: time unit to normalize the area.
- `column`: column to integrate, default `_value`.
- `timeColumn`: time column, default `_time`.
- `interpolate`: defaults to no interpolation; can be set to `"linear"`.

Example:

~~~flux
from(bucket: "factory")
    |> range(start: -1h)
    |> filter(fn: (r) =>
        r._measurement == "environment" and
        r._field == "temperature_c"
    )
    |> integral(unit: 1s, interpolate: "linear")
~~~

The result is an area in value·seconds (depending on `unit`). To obtain a time-weighted average, divide the area by the corresponding duration and ensure both cover the exact same target interval. `integral()` requires `_start` and `_stop` to be columns in the group key.

`timeWeightedAvg()` encapsulates the linearly interpolated integral average; `integral()` is the area tool for custom normalization or other problems.

### 7.3. Do Not Default to aggregateWindow(mean)

Example:

~~~flux
data
    |> aggregateWindow(every: 5m, fn: mean)
~~~

`mean` in `aggregateWindow` is the arithmetic mean of points falling into each window. If sampling within each window is irregular, the result does not automatically become a time-weighted average. Choose `timeWeightedAvg()` or a pipeline with an explicit weighting model if the goal is a time-weighted average.

## 8. Implementation on InfluxDB 1.x/InfluxQL

### 8.1. MEAN() Is the Arithmetic Mean

InfluxQL `MEAN(field)` returns the arithmetic mean of field values. Example:

~~~sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND "sensor" = 'th-07';
~~~

Each non-null field value contributes as one sample. If the sampling period is irregular, `MEAN()` does not automatically weight by time interval.

### 8.2. INTEGRAL() Returns Area, Not MEAN()

InfluxQL `INTEGRAL(field[, unit])` calculates the area under the curve of consecutive field values normalized by `unit` (default 1 second). Example:

~~~sql
SELECT INTEGRAL("temperature_c", 1m)
FROM "environment"
WHERE time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
  AND "sensor" = 'th-07';
~~~

The result has units of value·minute, not average temperature. In principle, you can divide the area by the total integrated duration to obtain the average over that exact interval. Check how the query handles boundaries and gaps; do not take a sample-bounded integral and divide by an entire hour if the area does not cover a full hour.

`INTEGRAL()` supports int64/float64 fields and does not support `fill()`. Do not confuse `INTEGRAL()` with `MEAN()` or treat it as a complete out-of-the-box time-weighted average function.

## 9. Implementation on InfluxDB 3 with SQL

### 9.1. AVG() Is Row-Based Mean

In InfluxDB 3 Core SQL, `AVG(value)`/`MEAN(value)` is an arithmetic aggregate over the selected rows:

~~~sql
SELECT
  sensor,
  AVG(temperature_c) AS sample_mean
FROM environment
WHERE
  time >= '2026-12-07T08:00:00Z'
  AND time <  '2026-12-07T09:00:00Z'
GROUP BY sensor;
~~~

If sensors have different sample counts or sampling schedules, sample mean still gives each row equal weight within its group.

### 9.2. Using LAG() to Compute Durations Between Points

The SQL window function `LAG()` fetches the previous row's value within the same partition. Combined with `to_unixtime()`, it can calculate the elapsed seconds between two timestamps.

The following example computes the linear average between consecutive points within the sampled span. It computes over segments from the first to the last point present in the window; it does not automatically extend to the 08:00 and 09:00 boundaries:

~~~sql
WITH ordered AS (
  SELECT
    site,
    sensor,
    time,
    temperature_c,
    LAG(time) OVER (
      PARTITION BY site, sensor
      ORDER BY time
    ) AS previous_time,
    LAG(temperature_c) OVER (
      PARTITION BY site, sensor
      ORDER BY time
    ) AS previous_value
  FROM environment
  WHERE
    time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
),
segments AS (
  SELECT
    site,
    sensor,
    to_unixtime(time) - to_unixtime(previous_time) AS duration_s,
    ((previous_value + temperature_c) / 2.0)
      * (to_unixtime(time) - to_unixtime(previous_time)) AS area_value_seconds
  FROM ordered
  WHERE previous_time IS NOT NULL
)
SELECT
  site,
  sensor,
  SUM(area_value_seconds) / SUM(duration_s) AS time_weighted_avg_linear,
  SUM(duration_s) AS covered_seconds
FROM segments
WHERE duration_s > 0
GROUP BY site, sensor;
~~~

Explanation:

1. `LAG()` retrieves the preceding timestamp and value per `site/sensor` pair.
2. `to_unixtime()` converts timestamps to Unix seconds to compute `duration_s`.
3. Each segment's area uses the trapezoidal rule.
4. Total area divided by total duration gives the linear time-weighted average.
5. `covered_seconds` reports how many seconds between points the calculation actually covers.

This is an illustrative pattern for computing over inter-sample segments. For production data, handle long gaps, duplicate timestamps, and window boundaries as described in Section 6. If a full window from 08:00 to 09:00 is needed, fetch neighboring points outside the window when necessary, clip segments at both boundaries, and compute the area strictly intersecting the window.

### 9.3. Hold-Value (LOCF) Variant

If the preceding value is considered active until the current timestamp, segment area uses `previous_value * duration_s`:

~~~sql
WITH ordered AS (
  SELECT
    site,
    sensor,
    time,
    temperature_c,
    LAG(time) OVER (
      PARTITION BY site, sensor
      ORDER BY time
    ) AS previous_time,
    LAG(temperature_c) OVER (
      PARTITION BY site, sensor
      ORDER BY time
    ) AS previous_value
  FROM environment
  WHERE
    time >= '2026-12-07T08:00:00Z'
    AND time <  '2026-12-07T09:00:00Z'
),
segments AS (
  SELECT
    site,
    sensor,
    to_unixtime(time) - to_unixtime(previous_time) AS duration_s,
    previous_value
      * (to_unixtime(time) - to_unixtime(previous_time)) AS area_value_seconds
  FROM ordered
  WHERE previous_time IS NOT NULL
)
SELECT
  site,
  sensor,
  SUM(area_value_seconds) / SUM(duration_s) AS time_weighted_avg_step,
  SUM(duration_s) AS covered_seconds
FROM segments
WHERE duration_s > 0
GROUP BY site, sensor;
~~~

Use this variant only when the current row's timestamp marks when the new value takes effect, and the previous value was held until that time.

### 9.4. Controlling Gaps in SQL

You can add a condition capping `duration_s`, for example accepting only segments no longer than 300 seconds:

~~~sql
WHERE duration_s > 0 AND duration_s <= 300
~~~

When long segments are excluded, the denominator `SUM(duration_s)` also shrinks. Therefore, return `covered_seconds` or a coverage ratio alongside the average. Do not publish the average of valid segments as if it represented a full hour when coverage is low.

InfluxDB 3 SQL documentation currently lists `LAG()`/`LEAD()` and `to_unixtime()`; do not assume a dedicated time-weighted average aggregate exists in every release. Check the SQL function reference for your exact version before using additional functions.

## 10. Implementation Comparison by InfluxDB Generation

| Generation/Language | Sample Mean | Time-Weighted Average | Notes |
| --- | --- | --- | --- |
| InfluxDB 1.x InfluxQL | `MEAN()` | `INTEGRAL()` returns area; normalize manually by duration | Mind boundaries and coverage |
| InfluxDB OSS 2.x Flux | `mean()` | `timeWeightedAvg(unit:)` | Dedicated function using linearly interpolated integral |
| InfluxDB 3 Core SQL | `AVG()`/`MEAN()` | Use `LAG()` + time delta + segment area | Manually select linear/step model and handle boundaries |

Do not mechanically port queries across generations. `MEAN`, `mean`, and `AVG` may all compute arithmetic means, but integral/time-weighted functions have different semantics and parameters.

## 11. Lab: Computing Both Averages on the Same Series

### 11.1. Sample Data

Use the following three-point series, with relative time in minutes from window start:

| t (minutes) | value |
| ---: | ---: |
| 0 | 10 |
| 1 | 20 |
| 9 | 20 |

The observed span between the first and last point is 9 minutes.

### 11.2. Computing Sample Mean

\[
\bar{x}_{sample}=(10+20+20)/3=16.67
\]

### 11.3. Computing Average Under the Step/Hold Model

\[
\bar{x}_{step}=(10\times1+20\times8)/9=18.89
\]

### 11.4. Computing Average Under the Linear Model

\[
\bar{x}_{linear}=
\frac{((10+20)/2)\times1+((20+20)/2)\times8}{9}
=19.44
\]

### 11.5. Changing the Sampling Schedule

Keep the system's observed state identical, but add many records with the same value 20 between minutes 1 and 9. The sample mean changes because the row count changes, even though the duration spent at 20 barely changed. The time-weighted average under the same time model does not change if the new points merely subdivide a constant-value segment.

### 11.6. Testing a Gap

Suppose there is no data from minute 1 to minute 9 and it is unknown whether the value stayed at 20. Running LOCF across all 8 minutes assumes 20 held continuously; linear assumes a straight line connecting both ends. Both are assumptions. Try setting a short `max_gap` and observe coverage drop.

### 11.7. Completion Criteria

- Correctly compute sample mean from records.
- Correctly compute time-weighted average under the step model.
- Correctly compute time-weighted average under the linear model.
- Explain why the three results differ.
- Explicitly state assumptions regarding gaps and time boundaries.

## 12. Common Errors and Remedies

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Average changes when sampling frequency changes | Using sample mean for an irregular sampling schedule | Choose time weighting if the question is time-based average |
| Time-weighted average too high/low after disconnect | Holding the last value across a long gap | Set max_gap/TTL and report coverage |
| Two systems produce different averages | One uses linear interpolation, the other holds values | Align interpolation model and time interval |
| Average does not match reporting period | Points before/after boundaries unhandled or segments unclipped | Compute exact intersection of each segment with [T0,T1] |
| ON/OFF state produces meaningless average | Using linear interpolation on discrete data | Use step model and calculate ON time ratio |
| Counter shows negative rate or huge spike | Counter reset/rollover or out-of-order | Detect resets, compute deltas per counter rules |
| Division by zero total duration | Only one point or duplicate timestamps | Check point count, exclude segments with duration <= 0 |
| Low coverage yet average published as full hour | Calculated only over segments with data | Return coverage and enforce quality thresholds |
| Flux timeWeightedAvg() merges multiple devices | Group key was altered before calculation | Preserve series group key or group by identifying tags |
| Flux integral() reports missing _start/_stop | Those columns are not in the group key | Keep range metadata/group key per function requirements |
| InfluxQL INTEGRAL used like MEAN | Confusing area with average | Divide area by exact duration if an average is needed |
| SQL LAG operates across wrong series | Partition missing identifying tags | Partition by all tags identifying a series |

## 13. Checklist for Choosing and Publishing Averages

- [ ] Determined whether the question is average of measurements or average over time.
- [ ] Checked whether the sampling period is regular and whether it varies by state.
- [ ] Classified data as gauge, state, setpoint, counter, or event.
- [ ] Chosen step/LOCF or linear model and documented the reason.
- [ ] Defined interval [T0,T1], timezone, and boundary rules.
- [ ] Defined handling for gaps, stale data, and max_gap.
- [ ] Computed coverage and set minimum thresholds before publishing results.
- [ ] Sorted by timestamp within each series and handled duplicate timestamps.
- [ ] Did not mix multiple sensors/tag sets into one series.
- [ ] Checked for nulls, outliers, and counter resets.
- [ ] Used the correct function for the version's InfluxQL, Flux, or SQL.
- [ ] Explicitly stated integral units and normalization duration units.
- [ ] Verified results against a hand-calculable sample series.

## 14. Self-Check Questions

1. **What weight does sample mean give each point?** Equal weight for every record.
2. **What question does time-weighted average answer?** The average value the system experienced over time within a defined interval.
3. **Under irregular sampling, why can sample mean skew?** Densely sampled intervals have more records and receive greater total weight.
4. **What is the step/LOCF formula?** Sum of value × duration divided by total duration.
5. **What is the linear formula?** Sum of trapezoidal areas between points divided by total duration.
6. **Which model suits ON/OFF events?** Step/LOCF if timestamps mark when a new state takes effect.
7. **Which model usually suits continuous gauges?** Linear can be used if linear variation assumptions between samples are reasonable.
8. **Is MEAN() in InfluxQL a time-weighted average?** No, it is the arithmetic mean of field values.
9. **How does Flux timeWeightedAvg() interpolate?** Uses a linearly interpolated integral over non-null _value values.
10. **How does integral() differ from timeWeightedAvg()?** integral() returns area in time units; timeWeightedAvg returns area normalized into an average.
11. **Why must coverage be reported?** To distinguish an average over segments containing data from an average across the entire requested window.
12. **Why not hold the last value indefinitely on disconnect?** Because old data may no longer represent actual state.

## 15. Official References

- [Flux timeWeightedAvg()](https://docs.influxdata.com/flux/v0/stdlib/universe/timeweightedavg/): time-weighted average via linearly interpolated integral.
- [Flux integral()](https://docs.influxdata.com/flux/v0/stdlib/universe/integral/): area under the curve, unit parameter, interpolate, and _start/_stop requirements.
- [InfluxDB 1 OSS — InfluxQL INTEGRAL()](https://docs.influxdata.com/influxdb/v1/query_language/functions/#integral): area under the curve, time-unit normalization, and fill() limitations.
- [InfluxDB 1 OSS — InfluxQL MEAN()](https://docs.influxdata.com/influxdb/v1/query_language/functions/#mean): arithmetic mean of field values.
- [InfluxDB 3 Core — SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/): LAG(), LEAD(), partitioning, and row ordering.
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): to_unixtime() and time functions for computing timestamp intervals.
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): supported aggregates, selectors, and SQL functions.

**Key Takeaway:** sample mean weights by record count; time-weighted average weights by time. To compute accurately, define the inter-sample model (hold value or linear interpolation), observation interval, boundaries, gaps, and coverage. Publishing the average together with its assumptions and coverage helps readers understand what the number actually describes.
