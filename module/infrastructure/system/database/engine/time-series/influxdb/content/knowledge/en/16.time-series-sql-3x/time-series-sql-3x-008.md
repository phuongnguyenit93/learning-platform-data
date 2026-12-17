# Detecting Gaps and Using Supported Gap-Filling Functions

> **Chapter:** Time-Series SQL (3.x)  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Detecting buckets with missing data and handling gaps using InfluxDB 3 Core SQL. This lesson focuses on `DATE_BIN_GAPFILL`, `INTERPOLATE`, and `LOCF`, setting time bounds, distinguishing empty buckets from under-sampled buckets, and choosing gap-filling strategies matching the semantics of metrics, sensors, and events.

## 1. What Do Gaps Mean in Time-Series Data?

A sensor is configured to send temperature every minute. A dashboard expects points at `08:00`, `08:01`, `08:02`, `08:03`, and so on. Yet the data contains only `08:00`, `08:01`, `08:03`, and `08:05`. Two intervals have no observations.

Gaps can arise from several causes:

- Device lost power or network connectivity.
- Telegraf or collector paused temporarily.
- Gateway failed to flush a batch on schedule.
- Records were dropped by filters or payload errors.
- Data arrived late and had not been written when the dashboard queried.
- Zero events occurred during that interval.

Not all gaps mean the same thing. For a temperature sensor, missing samples indicate lost observations. For an event counter, a minute with no events may mean a count of `0`. For machine state, the last reported value may remain valid until a new state arrives. Therefore, before filling data, distinguish **missing observations**, **observations with `NULL` values**, **zero events**, and **series that do not exist within the query range**.

In InfluxDB 3 Core SQL, gap filling is supported through three components:

1. `DATE_BIN_GAPFILL()` creates time buckets and inserts rows for buckets without data.
2. `INTERPOLATE()` fills missing aggregate values by interpolating between available values.
3. `LOCF()` fills missing aggregate values by carrying the most recent preceding observation forward.

After this lesson, learners will be able to:

- Detect gaps using time ranges, buckets, and expected sample counts.
- Distinguish `DATE_BIN()` from `DATE_BIN_GAPFILL()`.
- Write gap-filling queries with explicit time bounds.
- Use `INTERPOLATE(aggregate_expression)` for suitable continuous data.
- Use `LOCF(aggregate_expression)` for values whose semantics remain valid until the next update.
- Distinguish empty buckets from buckets containing only a fraction of expected samples.
- Understand Core gap-filling limits regarding intervals, origins, and time zones.
- Avoid turning missing data into fabricated figures or masking disconnected collectors.
- Validate results before deploying to dashboards or reports.

## 2. Detecting Gaps Before Filling

### 2.1. Determine the Expected Sampling Cadence

Suppose sensor `s-17` is configured to emit one point every 10 seconds. A one-minute bucket normally holds around six points when the collector runs steadily.

| Source Cadence | Query Bucket | Approximate Expected Samples |
| --- | --- | ---: |
| 10 seconds | 1 minute | 6 |
| 30 seconds | 5 minutes | 10 |
| 1 minute | 5 minutes | 5 |
| 5 minutes | 1 hour | 12 |

These are expected counts, not guarantees. Jitter, delayed timestamps, retries, duplicate batch writes, or partial leading/trailing ranges can alter counts.

Know clearly:
- What cadence the source emits samples at.
- Whether one point represents one sample or one event.
- Which measurement/field represents the sample to inspect.
- Which tags identify an independent series, e.g., `device`, `host`, `service`.
- Whether the query time range fully encloses the buckets being checked.

### 2.2. DATE_BIN() Only Groups Buckets That Have Data

Example counting samples per minute:

~~~sql
SELECT
    DATE_BIN(INTERVAL '1 minute', time) AS bucket_start,
    device,
    COUNT(*) AS sample_count
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T09:00:00Z'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

`DATE_BIN()` maps timestamps to the start of each one-minute bucket. `GROUP BY 1, device` groups by bucket and device.

However, if a minute has zero points, `DATE_BIN()` does not synthesize a row for that minute. Output jumps from `08:01` to `08:03`. Looking at the table shows only present buckets; there is no row showing count `0` for the absent bucket.

Thus, `DATE_BIN()` suits aggregating available data. When rows are needed for intervals lacking data, use `DATE_BIN_GAPFILL()`.

### 2.3. Distinguish Missing Buckets from Partial Buckets

Assuming a 10-second cadence where a one-minute bucket expects six samples:

- **Missing bucket:** zero points in the bucket.
- **Partial bucket:** one to five points; the collector may have dropped some samples.
- **Expected bucket:** six points matching expected cadence.
- **Excess bucket:** more than six points; possibly faster emission, retries, or duplicate writes.

Checking merely whether a bucket has a row is insufficient. A bucket with one sample can still indicate missing data when six are expected. Keep `COUNT(*)` or a count metric alongside aggregates to distinguish these cases.

## 3. DATE_BIN_GAPFILL(): Generating Rows for Empty Buckets

### 3.1. Syntax and Behavior

Syntax:

~~~sql
DATE_BIN_GAPFILL(interval, time_expression [, origin_timestamp])
~~~

This function splits the time series into buckets like `DATE_BIN()`. The difference is that when a bucket has no rows, InfluxDB 3 Core inserts a new row with:

- Timestamp set to the bucket's start time.
- Columns listed in `GROUP BY` populated with the corresponding group values.
- Aggregate columns set to `NULL`.

Example:

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
    device,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T08:06:00Z'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

If `s-17` has data at `08:00`, `08:01`, `08:03`, and `08:05`, results contain rows for `08:02` and `08:04` with `avg_temperature_c = NULL`. Dashboards can thereby pinpoint the exact two missing buckets.

### 3.2. WHERE Must Include Both Lower and Upper Time Bounds

`DATE_BIN_GAPFILL()` requires time bounds in the query's `WHERE` clause:

~~~sql
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T09:00:00Z'
~~~

Do not filter on only one side with `time >= ...` or `time > ...`. Specify both start and end boundaries so the function knows the span over which to generate buckets.

Use half-open intervals `[start, stop)` when adjacent queries must avoid double-counting boundary points. For instance, `08:00–09:00` includes `08:00` and excludes `09:00`; the next query can begin precisely at `09:00`.

### 3.3. Buckets Without Data Are Returned as NULL

`DATE_BIN_GAPFILL()` creates rows, without deciding replacement values on its own. For empty buckets, aggregate columns are `NULL`:

| bucket_start | device | avg_temperature_c |
| --- | --- | ---: |
| 08:00 | s-17 | 20.0 |
| 08:01 | s-17 | 22.0 |
| 08:02 | s-17 | NULL |
| 08:03 | s-17 | 26.0 |
| 08:04 | s-17 | NULL |
| 08:05 | s-17 | 28.0 |

This is a useful intermediate state. You can:
- Keep `NULL` to represent missing observations.
- Use `INTERPOLATE()` if values can be estimated between endpoints.
- Use `LOCF()` if prior values remain valid.
- Compute a separate missing/partial status column so dashboards expose data quality.

Do not equate `NULL` with `0`. `NULL` means no aggregate value exists; `0` is a distinct numeric measurement.

### 3.4. Limitation on Which Groups Are Generated

The function fills empty buckets for groups present in the queried dataset as defined by `GROUP BY`. If a device has zero rows across the entire time range, the source query may not have that device's group to generate buckets for.

For example, `s-17` sends one sample and then goes offline, so its remaining buckets can be gap-filled. However, `s-99` with zero points throughout the queried span may not appear in the output at all.

If a dashboard must display devices that never reported during the range, maintain a separate device/series inventory as a group source and build a time grid for comparison (e.g., via an inventory table joined with a timestamp series and `LEFT JOIN` if supported by your schema/query engine). Never assume `DATE_BIN_GAPFILL()` automatically knows every managed device.

## 4. INTERPOLATE(): Interpolating Between Available Values

### 4.1. Syntax

`INTERPOLATE()` fills `NULL` values in aggregate columns by interpolating between non-NULL values. It must be paired with `DATE_BIN_GAPFILL()` and receives an aggregate expression:

~~~sql
INTERPOLATE(aggregate_expression)
~~~

Temperature example:

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
    device,
    INTERPOLATE(AVG(temperature_c)) AS temperature_estimate
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T08:06:00Z'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

If the temperature is `22 °C` at `08:01` and `26 °C` at `08:03`, the `08:02` bucket is linearly interpolated to roughly `24 °C`.

### 4.2. Hand Calculation Example

| Timestamp | Observed Value | Value After Interpolate |
| --- | ---: | ---: |
| 08:00 | 20.0 | 20.0 |
| 08:01 | 22.0 | 22.0 |
| 08:02 | NULL | 24.0 |
| 08:03 | 26.0 | 26.0 |
| 08:04 | NULL | 27.0 |
| 08:05 | 28.0 | 28.0 |

At `08:02`, the two endpoints are `22` and `26`, two minutes apart. The midpoint falls halfway between them, giving `24`. At `08:04`, the midpoint between `26` and `28` yields `27`.

These are estimates based on a linear-change assumption across the gap. The sensor did not actually emit `24 °C` or `27 °C` samples at those timestamps.

### 4.3. When Does Interpolation Make Sense?

Consider interpolation when:
- The field is a continuous quantity, such as temperature, humidity, pressure, or position.
- Gaps are short relative to the signal's natural rate of change.
- Both endpoints have valid data.
- Consumers clearly understand filled values are estimates.

Avoid blind interpolation for:
- Discrete states such as `running`, `stopped`, `offline`.
- Event counts, request counts, or error counts per bucket.
- Incremental deltas/counters such as kWh consumed per minute.
- Count data where units must be whole integers.
- Signals exhibiting step changes or abrupt transitions.

Interpolating between `0` and `100` events to fabricate `50` events in a missing bucket does not reflect an actual observation. Likewise, interpolating energy consumption can invent phantom usage.

### 4.4. Do Not Extrapolate Without Basis at Edges

Interpolation requires surrounding values as anchors. If a gap falls before the first sample or after the last sample in the query range, two bounding endpoints do not exist for reliable linear interpolation.

Extend the time range if extra context is needed, but do not extend across spans where data is no longer relevant. Keep `NULL` in regions lacking interpolation anchors instead of making up values.

## 5. LOCF(): Carrying the Most Recent Observation Forward

### 5.1. Meaning and Syntax

LOCF stands for **Last Observation Carried Forward**. It fills `NULL` with the most recent preceding non-NULL value in the same series:

~~~sql
LOCF(aggregate_expression)
~~~

Example:

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
    device,
    LOCF(AVG(temperature_c)) AS temperature_carried
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T08:06:00Z'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

With the dataset above, the output is:

| Timestamp | Observed Value | Value After LOCF |
| --- | ---: | ---: |
| 08:00 | 20.0 | 20.0 |
| 08:01 | 22.0 | 22.0 |
| 08:02 | NULL | 22.0 |
| 08:03 | 26.0 | 26.0 |
| 08:04 | NULL | 26.0 |
| 08:05 | 28.0 | 28.0 |

LOCF preserves the prior observation until a new value arrives. It does not estimate trends between two points.

### 5.2. When Is LOCF Appropriate?

LOCF can fit:
- Configuration states valid until changed.
- Device states emitted only on state transitions.
- A setpoint held constant between updates.
- Slow-moving gauges, when business policy allows carrying the last value briefly.

Never apply LOCF indefinitely. If a sensor stops sending for three hours, holding the final temperature for three hours can make a dashboard look as if the device is still reporting. Enforce a staleness limit in the query/application layer or display data age.

### 5.3. LOCF Does Not Mean Data Is Fresh

A carried-forward value is an old value. To prevent misinterpretation, dashboards should show:
- Timestamp of the most recent original observation.
- Data age (e.g., 4 minutes old).
- Collector or device status.
- A flag indicating whether a row is observed or filled.

Displaying only the post-LOCF number without data age can trick viewers into believing it is a fresh sample.

### 5.4. Leading Gaps Have No Prior Value to Carry Forward

If the first bucket in the query range is empty, LOCF has no prior observation in the series to carry forward. Moving the query start time earlier can supply a prior value, provided that value remains valid under your staleness policy. Never carry an old state across a long outage without bounds.

## 6. Comparing INTERPOLATE and LOCF

| Criterion | INTERPOLATE | LOCF |
| --- | --- | --- |
| Filling method | Estimates between available values | Keeps most recent preceding non-NULL value |
| Suitable data | Continuous gauges changing fairly smoothly | States/setpoints held until updated |
| Needs following value? | Yes, to interpolate across the gap | No; needs only preceding value |
| Creates real observations? | No | No |
| Primary risk | Smoothing out or fabricating unobserved swings | Masking a device that stopped reporting |
| Unsuitable for | Event counts, deltas, discrete states | Event counts, deltas, fast-changing values, long outages |

For the same `08:02` bucket:
- `INTERPOLATE` uses `22 °C` at `08:01` and `26 °C` at `08:03` to estimate `24 °C`.
- `LOCF` takes `22 °C` from `08:01` and carries it to `08:02`.

The two produce different results because they assume different data behavior. Never choose a function merely because the chart looks smoother.

## 7. Detecting Missing and Under-Sampled Buckets

### 7.1. Using DATE_BIN_GAPFILL to Count Samples

Suppose a sensor reports every 10 seconds, expecting six samples per minute:

~~~sql
SELECT
    DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
    device,
    COUNT(*) AS sample_count,
    AVG(temperature_c) AS avg_temperature_c
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T09:00:00Z'
    AND temperature_c IS NOT NULL
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

For buckets with data, `sample_count` shows observed row count. For gap-filled buckets with no data, aggregate columns are inserted as `NULL`. This lets you distinguish completely empty buckets from buckets with fewer samples than expected.

### 7.2. Classifying Bucket Status with a CTE

~~~sql
WITH per_minute AS (
    SELECT
        DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
        device,
        COUNT(*) AS sample_count,
        AVG(temperature_c) AS avg_temperature_c
    FROM sensor_readings
    WHERE
        time >= TIMESTAMP '2026-12-07T08:00:00Z'
        AND time < TIMESTAMP '2026-12-07T09:00:00Z'
        AND temperature_c IS NOT NULL
    GROUP BY 1, device
)
SELECT
    bucket_start,
    device,
    sample_count,
    avg_temperature_c,
    CASE
        WHEN sample_count IS NULL THEN 'MISSING'
        WHEN sample_count < 6 THEN 'PARTIAL'
        WHEN sample_count = 6 THEN 'OK'
        ELSE 'EXCESS'
    END AS collection_status
FROM per_minute
ORDER BY bucket_start, device;
~~~

With a 10-second cadence:
- `MISSING`: no samples in the bucket.
- `PARTIAL`: 1 to 5 samples.
- `OK`: exactly 6 samples.
- `EXCESS`: more than 6 samples.

Adjust thresholds to match actual cadence and collector behavior. If Telegraf sends every 15 seconds, a one-minute bucket expects about four samples; if the source has jitter, allow tolerance instead of applying a rigid threshold.

### 7.3. Do Not Confuse Empty Buckets with Filtered-Out Data

If `WHERE` includes `temperature_c IS NOT NULL`, rows lacking temperature are excluded before evaluation. A bucket containing points whose temperature values are all `NULL` will look like a bucket with no valid samples.

When you need to distinguish:
- Total points in the measurement.
- Points containing the temperature field.
- Points passing quality checks.

query separate counts for each definition or keep data-quality flags. Do not blame every `NULL` on collector failure.

## 8. DATE_BIN_GAPFILL and Interval Limits

### 8.1. Supported Interval Units

Current InfluxDB 3 Core documentation lists the following supported units for `DATE_BIN_GAPFILL()`:

| Unit | Example |
| --- | --- |
| Nanosecond | `INTERVAL '100 nanoseconds'` |
| Microsecond | `INTERVAL '250 microseconds'` |
| Millisecond | `INTERVAL '100 milliseconds'` |
| Second | `INTERVAL '10 seconds'` |
| Minute | `INTERVAL '5 minutes'` |
| Hour | `INTERVAL '1 hour'` |
| Day | `INTERVAL '1 day'` |
| Week | `INTERVAL '1 week'` |

`DATE_BIN_GAPFILL()` currently does not support month, year, or century intervals. Do not copy a `DATE_BIN(INTERVAL '1 month', ...)` query, rename the function to `DATE_BIN_GAPFILL()`, and expect it to run.

If monthly reports require gap filling, construct a calendar-month time spine and join with appropriate aggregates, or pick a solution supported by your deployed product/version. Never assume a month duration is always 30 days.

### 8.2. Origin and Bucket Boundaries

You can pass an origin to align boundaries:

~~~sql
SELECT
    DATE_BIN_GAPFILL(
        INTERVAL '15 minutes',
        time,
        TIMESTAMP '1970-01-01T00:05:00Z'
    ) AS bucket_start,
    device,
    INTERPOLATE(AVG(temperature_c)) AS temperature_estimate
FROM sensor_readings
WHERE
    time >= TIMESTAMP '2026-12-07T08:00:00Z'
    AND time < TIMESTAMP '2026-12-07T09:00:00Z'
GROUP BY 1, device
ORDER BY bucket_start, device;
~~~

The origin is the anchor used to compute boundaries. Use it when business schedules start at an offset from default boundaries. The origin does not alter raw point timestamps; it changes how points map into buckets.

### 8.3. UTC, Time Zones, and Local Calendar Days

`DATE_BIN_GAPFILL()` in Core uses fixed intervals and origins. A 24-hour day is a fixed duration; it does not understand local calendars with daylight saving time (DST) shifts.

When reports require wall-clock windows in DST regions, InfluxDB 3 Enterprise provides a separate `DATE_BIN_WALLCLOCK_GAPFILL()` function and wall-clock time zone support. Do not treat that Enterprise feature as a Core capability.

In Vietnam, `Asia/Ho_Chi_Minh` currently has no DST, yet you must still specify clearly that source timestamps are stored in UTC and which time zone governs report boundaries. In multi-region systems, never hardcode a single time zone for all series.

## 9. Rules for Choosing Gap-Filling Strategies by Data Type

| Data Type | Examples | Commonly Considered Strategy | Why |
| --- | --- | --- | --- |
| Continuous gauge | Temperature, humidity, pressure | `INTERPOLATE` for short gaps; keep `NULL` on long gaps | Can be estimated between two observations |
| Held state | Machine mode, setpoint, config state | `LOCF` within a staleness limit | Value stays effective until updated |
| Event count | Requests, errors, transactions | Keep `NULL` or define `0` per business proof | Zero events differs from missing data |
| Delta/counter increment | kWh per minute, incremental bytes | Neither interpolate nor `LOCF`; keep `NULL` and inspect source | Filled values fabricate consumption |
| Absolute counter | Total bytes since startup | `LOCF` only for snapshot display with a staleness limit | Never use carried-forward values to compute fake deltas |
| Safety state | E-stop, over-pressure | Keep missing/unknown and detect outage | Never guess safety status from stale samples |

Especially for event counts, an empty bucket can only be treated as `0` if you know the collector was active and the system can confirm zero events occurred. If the collector was also disconnected, the truthful result is "unknown", not `0`.

## 10. Gap Filling Does Not Modify Source Data

`DATE_BIN_GAPFILL()`, `INTERPOLATE()`, and `LOCF()` compute results at query time. They do not write aggregate rows or filled values back into the source measurement or bucket.

This means:
- Subsequent raw queries still see only actually ingested points.
- Interpolated values are not raw telemetry.
- `LOCF` does not extend original timestamps; it produces a display value at a new bucket.
- Re-running a gap-fill query may produce different output if late-arriving data is written afterward.

If aggregated outputs must be saved for downstream systems, use a dedicated write/downsampling pipeline and tag the data's provenance. Never turn inferred values into raw data without a provenance column or explicit convention.

## 11. Optimization and Quality Control

### 11.1. Bound the Time Range

Gap filling generates extra rows for empty buckets. Querying one year at a one-second bucket size can produce massive result sets even when the source holds no data.

Always:
- Choose time bounds sized appropriately for the dashboard/report.
- Pick intervals matched to sampling cadence.
- Restrict tag groups to what is needed.
- Avoid overly fine time grids when users only need trends.
- Estimate expected bucket counts before running wide queries.

For example, one day at a one-minute bucket produces up to `1,440` buckets per series. Across `5,000` devices, output can reach millions of rows. Multiply bucket count by series count before deploying.

### 11.2. Filter Early and Group Accurately

Place time bounds and tag filters in the query before aggregation. Keep `device`, `site`, or `service` tags when per-series gaps are required. Omitting tags from `GROUP BY` merges series together and lets one device's data hide another device's gap.

### 11.3. Display Both Values and Data Quality

Dashboards can expose:
- Observed values.
- Post-interpolation/LOCF values.
- `MISSING`, `PARTIAL`, `OK` flags.
- Actual sample counts.
- Age of the latest observation.

Showing only gap-filled values hides whether numbers are real observations or inferred estimates. Keep quality status as part of the output.

### 11.4. Watch Out for Late-Arriving Data

A bucket may appear empty on the first query because Telegraf has not flushed a batch or transit was delayed. Later, the point arrives and the bucket becomes populated.

Therefore:
- Select query ranges with an acceptable lag tolerance.
- Do not immediately declare a sensor broken from a single query.
- Correlate with collector health and ingest timestamps.
- Expect gap-filled values on auto-refreshing dashboards to shift as late data arrives.
- Define a grace window before flagging a gap as an incident.

### 11.5. Diagnostic Table

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `DATE_BIN` hides empty buckets | Function only groups existing rows | Switch to `DATE_BIN_GAPFILL` |
| `DATE_BIN_GAPFILL` throws an error | Missing time bounds or unsupported interval | Check `WHERE` has both lower/upper bounds and valid interval |
| Gap rows contain `NULL` | Default behavior of gapfill | Choose to keep `NULL`, `INTERPOLATE`, or `LOCF` |
| `INTERPOLATE` does not fill | Missing bounding values on both sides or non-aggregate expression | Inspect adjacent data and use `INTERPOLATE(AVG(field))` |
| `LOCF` stays `NULL` at start of series | No prior observation to carry forward | Extend range carefully or keep unknown |
| Completely silent device does not appear | No source group exists to generate rows | Cross-check inventory/time spine |
| Gap-fill output is too large | Interval too fine or too many tag groups | Increase interval, filter series |
| Event counts filled with fake numbers | Using interpolation/LOCF with wrong semantics | Keep `NULL` or apply verified zero rules |
| Temperature looks stable while sensor is offline | `LOCF` holds stale value too long | Show staleness age and cap `LOCF` |
| Daily buckets offset from local time | Using fixed interval / UTC origin | Verify time zone and wall-clock needs |
| Query output changes after refresh | Late data was ingested | Check ingest lag and query watermark |

## 12. Practice Exercises with Answers

**Exercise 1 — Detecting missing buckets.** A sensor sends every minute; data exists at `08:00`, `08:01`, `08:03`. Which function generates a row for `08:02`?

**Answer:** `DATE_BIN_GAPFILL(INTERVAL '1 minute', time)` paired with lower and upper time bounds in `WHERE`. Standard `DATE_BIN()` does not synthesize rows for absent buckets.

**Exercise 2 — Choosing a temperature fill function.** Temperature is `22 °C` at `08:01` and `26 °C` at `08:03`; how do you estimate `08:02`?

**Answer:** `INTERPOLATE(AVG(temperature_c))`, yielding a linear interpolation around `24 °C`. This is an estimate, not a raw point.

**Exercise 3 — Choosing LOCF.** A setpoint is `50` during `08:00` and stays unchanged until the next update. How do you carry the value into `08:01`?

**Answer:** `LOCF(AVG(setpoint))` or an aggregate expression fitting the field and schema. Use only when semantics confirm the setpoint remains in effect until updated.

**Exercise 4 — Event counts.** A bucket has zero events. Should you interpolate between `2` and `8` events to produce `5` events?

**Answer:** No. Event counts are discrete counts. Keep `NULL`, or assign `0` only after confirming the source was active and genuinely observed zero events.

**Exercise 5 — Partial missing samples.** A 10-second source has four samples in a one-minute bucket. Is this an empty bucket?

**Answer:** No. This is a partial bucket; the count is below the expected six samples. `DATE_BIN_GAPFILL` does not insert another row because the bucket already contains data.

**Exercise 6 — WHERE bounds.** Why does `DATE_BIN_GAPFILL` require both `time >= start` and `time < stop`?

**Answer:** The function needs boundaries to know the range over which to generate empty buckets. A single bound leaves the gap-fill span undefined.

**Exercise 7 — Leading LOCF.** The first bucket has no value and no prior observation exists in the query range. What does `LOCF` pick?

**Answer:** There is no prior value to carry forward, so do not expect `LOCF` to invent a valid value. You may widen the range if a still-valid prior sample exists; otherwise keep it unknown.

**Exercise 8 — Monthly intervals.** Does `DATE_BIN_GAPFILL` support `INTERVAL '1 month'` in Core?

**Answer:** Not according to current Core documentation. Gapfill supports up to weeks; month/year/century are not yet supported. Use another time-spine strategy for monthly calendars.

**Exercise 9 — Device silent all day.** Why is a device absent even when using `DATE_BIN_GAPFILL`?

**Answer:** The function generates empty buckets for groups present in the queried dataset; it does not automatically know every device in your inventory. Use a separate device catalog or time grid to detect completely absent series.

**Exercise 10 — Post-gap-fill values.** Are `INTERPOLATE` values written back into the original measurement?

**Answer:** No. They are computed only in query results. Persisting them requires a separate write/downsampling pipeline and must mark them as inferred data.

## 13. Pre-Dashboard Gap-Filling Checklist

| Item | Verification Question | Pass Criterion |
| --- | --- | --- |
| Sampling cadence | How often is the source expected to report? | Expected sample count per bucket is known |
| Time bounds | Does `WHERE` have lower and upper bounds? | Gap-fill span is explicitly defined |
| Interval | Does the bucket fit sampling and goals? | Does not generate overly dense rows |
| Group key | Should gaps be isolated per device/site/service? | Series are never merged erroneously |
| Empty vs. partial | Distinguished empty buckets from partially missing samples? | Has count and expected threshold |
| `INTERPOLATE` | Is the field continuous and the gap short enough? | Does not fabricate events/deltas |
| `LOCF` | Does the old value remain valid? | Enforces a staleness limit |
| Leading/trailing gaps | Are bounding anchor values present? | Avoids baseless extrapolation |
| Interval support | Is the unit supported in Core? | Does not use month/year with gapfill |
| Time zone | Does reporting require UTC or wall-clock? | Bucket boundaries are accurate |
| Missing series | Are any devices completely silent? | Has inventory/time spine if needed |
| Provenance | Is a value observed or filled? | Dashboard makes distinction clear |
| Validation | Cross-checked with raw data and collector status? | Gap conclusions are evidence-backed |

## 14. Version Scope and Supported Functions

This lesson focuses on **InfluxDB 3 Core SQL**:

- `DATE_BIN_GAPFILL()` inserts rows for buckets without data and requires time bounds in `WHERE`.
- `INTERPOLATE(aggregate_expression)` interpolates `NULL` aggregate values.
- `LOCF(aggregate_expression)` carries the most recent observation forward.
- `INTERPOLATE` and `LOCF` must be used together with `DATE_BIN_GAPFILL`.
- Gapfill intervals in current Core docs support nanosecond through week; month, year, and century are not yet supported.
- `DATE_BIN_WALLCLOCK_GAPFILL()` is a timezone-aware wall-clock function documented separately for InfluxDB 3 Enterprise; do not treat it as a Core function.

Do not confuse these SQL functions with Flux's `fill()` in InfluxDB OSS 2.x. Flux and Core SQL have different query models, syntaxes, and bucket generation mechanisms. When migrating dashboards across generations, rewrite gap-detection and filling logic for the target API and query language.

## 15. Official References

1. [InfluxDB 3 Core — Fill gaps in data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/) — `DATE_BIN_GAPFILL`, `INTERPOLATE`, and `LOCF` workflows.
2. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — syntax, supported intervals, and `DATE_BIN_GAPFILL` limits.
3. [InfluxDB 3 Core — Miscellaneous SQL functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/misc/) — aggregate expressions for `INTERPOLATE` and `LOCF`.
4. [InfluxDB 3 Core — Query data with SQL](https://docs.influxdata.com/influxdb3/core/query-data/sql/) — SQL query model, `GROUP BY`, and time-series examples.
5. [InfluxDB 3 Enterprise — Wall-clock gap filling](https://docs.influxdata.com/influxdb3/enterprise/reference/sql/functions/time-and-date/) — `DATE_BIN_WALLCLOCK_GAPFILL` and time zone/DST handling.

> **Gap-filling principle:** `DATE_BIN_GAPFILL` creates rows for gaps; `INTERPOLATE` estimates between observations; `LOCF` carries prior values forward. Both filling methods produce inferred values in query results. Preserve counts, missing flags, and data age so users distinguish real observations from filled values.
