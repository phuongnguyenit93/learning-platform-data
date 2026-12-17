# Irregular Series, Device Outages, and Controlled Interpolation

> **Chapter:** Data Correctness. **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. This lesson guides you through identifying irregularly sampled time series, distinguishing late-arriving data from silent devices, detecting gaps, and choosing controlled gap-handling strategies. The focus is preserving measurement meaning: an interpolated or carried-forward value must be identifiable as an estimate, never confused with a real measurement.

A sensor series is often expected to emit data periodically, but in reality it can drift off schedule due to jitter, unstable networks, agent buffering, device power loss, or congested ingestion pipelines. A dashboard may connect points into a continuous line and mislead viewers into thinking data is complete despite long gaps between points. Automatically filling 0, holding the previous value indefinitely, or interpolating across a disconnect can turn missing data into fabricated facts.

Proper handling starts with the question: **when is the data source expected to send, and what can explain a gap?** Only after understanding the sampling schedule, allowed latency, signal type, and analytical goal should you decide between keeping NULL, LOCF, linear interpolation, or flagging the device as stale/offline.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish sampling interval, jitter, missing sample, late arrival, and downtime.
2. Measure the elapsed interval between consecutive timestamps per device.
3. Identify devices showing signs of stopping emission based on sampling schedules and delay thresholds.
4. Distinguish event/measurement time from system arrival time.
5. Choose among keeping NULL, LOCF, linear interpolation, and zero-filling based on metric semantics.
6. Use bucketed gap-filling in InfluxDB 3 SQL and understand InfluxQL/Flux limitations in earlier generations.
7. Establish a maximum-gap policy so interpolation does not span long data-loss outages.
8. Preserve provenance or quality flags to separate real measurements from estimated values.
9. Test results using series containing gaps, irregular sampling, and device disconnects.

## 2. Time Model: Sampling Schedule and Gaps

### 2.1. Sampling Interval Is an Expectation, Not an Absolute Guarantee

Suppose a temperature sensor is configured to send one sample every 60 seconds. Define:

- `Δ`: expected sampling interval, e.g., 60 seconds.
- `t_i`: timestamp of the i-th sample.
- `g_i = t_i - t_(i-1)`: actual interval between two consecutive samples.
- `ε`: tolerance for acceptable jitter and latency.

If `g_i` is close to `Δ`, the series is following expected cadence. If `g_i` exceeds `Δ + ε`, one or more samples may have been lost. If `g_i` is very large, investigate the device, network, or ingestion pipeline.

Example with 5-minute sampling and 30-second tolerance:

| Timestamp | Interval from Previous Sample | Interpretation |
| --- | ---: | --- |
| 10:00:00 | — | Initial anchor |
| 10:05:08 | 308 seconds | 8s drift, within tolerance |
| 10:10:24 | 316 seconds | 16s drift, within tolerance |
| 10:20:10 | 586 seconds | Roughly one sample missing or late |
| 10:35:00 | 890 seconds | Long gap, requires investigation |

Do not require timestamps to be spaced exactly 300 seconds apart when devices, networks, and agents exhibit jitter. Define tolerances based on the source's actual characteristics while preserving original timestamps for analysis.

### 2.2. Jitter Is Not Data Loss

Jitter is minor fluctuation around a sampling schedule. For instance, intervals of 298, 303, and 307 seconds can be normal for a 5-minute cadence. A missing sample means one or more expected sampling cycles did not appear. A 900-second gap in a 5-minute series can suggest two missed readings, but only if the source is truly expected to send regularly.

Do not apply one fixed threshold to every device. An industrial meter sending every second, an environmental sensor sending every 10 minutes, and an event-driven source do not share the same definition of "silence".

### 2.3. Periodic vs. Event-Driven Series

| Data Type | Characteristics | Can Offline Be Concluded from Silence? |
| --- | --- | --- |
| Periodic telemetry | Emits on a configured schedule | Can be marked stale past threshold, after accounting for grace period |
| Heartbeat | Emits periodic liveness messages | Usually suitable for detecting loss of contact |
| Event-driven | Writes only when an event or change occurs | No; zero events may be completely normal state |
| On-change state | Writes only when value changes | Cannot infer downtime from gaps alone |
| Batch upload | Collects locally and sends in batches | Must account for upload delay and event time separately |

If a device only emits when a door changes state, 8 hours with no records does not mean the device is offline. Detecting offline devices requires heartbeats or a liveness signal with a defined emission schedule.

### 2.4. Missing, Zero, and NULL Have Three Distinct Meanings

- **Zero** is a measurement or business outcome meaningfully equal to 0.
- **NULL** means no value was observed or it cannot be determined.
- **Missing row** means no record exists in that bucket/timestamp.

A temperature of 0°C is not the same as a sensor failing to send data. 0% CPU utilization can be a true measurement; NULL can indicate an agent stopped sending. For event-count metrics, an empty bucket can be interpreted as 0 if both the event source and collection path are confirmed healthy. However, if the ingestion pipeline lost connectivity, that same empty bucket must be flagged unknown rather than zero.

### 2.5. Event Time and Arrival/Ingest Time

Timestamps in a series typically represent measurement or event occurrence time. Data can reach the server later due to buffering, retries, batch uploads, or network interruptions.

Example:

| Event time | Arrival time | Lag |
| --- | --- | ---: |
| 10:00 | 10:00:02 | 2 seconds |
| 10:05 | 10:05:04 | 4 seconds |
| 10:10 | 10:18:00 | 8 minutes |

Sample 10:10 arriving late does not necessarily mean the device stopped measuring for 8 minutes; the agent may have buffered locally and caught up. When evaluating freshness, distinguish:

- **Event-time gap:** interval between measurement/event timestamps.
- **Arrival delay:** time from event time until the system receives the data.
- **Ingest pipeline lag:** time data waits in agents, gateways, queues, or write services.

Storing only event timestamps without arrival/ingest information or pipeline tracking metrics makes it hard to separate silent devices from data stuck in transit. For systems requiring incident investigation, collect arrival timestamps at the ingestion layer or metrics on queue/agent lag.

## 3. Detecting Gaps in a Series

### 3.1. Measuring Intervals Between Consecutive Samples

In InfluxDB 3 SQL, you can use the `LAG(time)` window function to fetch the preceding timestamp per device:

~~~sql
WITH ordered AS (
    SELECT
        time,
        device_id,
        temp_c,
        LAG(time) OVER (
            PARTITION BY device_id
            ORDER BY time
        ) AS previous_time
    FROM temperature
    WHERE
        time >= '2025-01-01T10:00:00Z'
        AND time < '2025-01-01T12:00:00Z'
)
SELECT
    time,
    device_id,
    previous_time,
    to_unixtime(time) - to_unixtime(previous_time) AS gap_seconds
FROM ordered
WHERE previous_time IS NOT NULL
ORDER BY device_id, time;
~~~

Each row reports the elapsed time since that device's previous measurement. If the expected sampling interval is 300 seconds, gaps near 300 seconds are normal; a 900-second gap warrants investigation.

The time filter inside the CTE can cut off the sample right before the window start. If you need the gap for the very first row in the displayed range, fetch additional lookback before the start bound, compute LAG over the expanded data, and then filter the displayed output.

### 3.2. Identifying Gaps Exceeding Tolerance

Suppose cadence is 5 minutes and tolerance is 60 seconds. Filter for intervals greater than 360 seconds:

~~~sql
WITH ordered AS (
    SELECT
        time,
        device_id,
        LAG(time) OVER (
            PARTITION BY device_id
            ORDER BY time
        ) AS previous_time
    FROM temperature
    WHERE
        time >= '2025-01-01T10:00:00Z'
        AND time < '2025-01-01T12:00:00Z'
)
SELECT
    device_id,
    previous_time,
    time AS current_time,
    to_unixtime(time) - to_unixtime(previous_time) AS gap_seconds
FROM ordered
WHERE previous_time IS NOT NULL
  AND to_unixtime(time) - to_unixtime(previous_time) > 360
ORDER BY device_id, current_time;
~~~

The 360-second threshold is only an example: 300s cadence plus 60s tolerance. For irregular schedules or scheduled maintenance, use per-device/group configuration rather than hard-coding one global threshold.

### 3.3. Estimating Potentially Missing Samples

For periodic sources with a stable cadence, if the interval between two samples is approximately a multiple of `Δ`, you can estimate missed transmissions:

\[
\text{missing estimate} \approx \max(0,\operatorname{round}(g/\Delta)-1)
\]

Example with `Δ = 300s`:

| Actual Gap | Expected Cycles | Estimated Missing Samples |
| ---: | ---: | ---: |
| 300 seconds | 1 | 0 |
| 600 seconds | 2 | 1 |
| 900 seconds | 3 | 2 |
| 1,200 seconds | 4 | 3 |

This is only an estimate when timestamps follow a steady schedule. With heavy jitter, clock drift, event-driven data, or batch uploads, exact missing counts cannot be inferred simply by dividing gap by interval.

### 3.4. Checking When a Device Last Sent Data

An aggregate query can identify devices that have not sent a sample recently:

~~~sql
SELECT
    device_id,
    MAX(time) AS last_seen,
    to_unixtime(now()) - to_unixtime(MAX(time)) AS silence_seconds
FROM temperature
WHERE time >= now() - INTERVAL '24 hours'
GROUP BY device_id
ORDER BY silence_seconds DESC;
~~~

Set stale thresholds based on cadence and grace period. For example, a device sending every 5 minutes with a 2-minute grace period can be flagged stale after 7 minutes since last observation, assuming event-time data updates promptly.

This query returns only devices with at least one row in the filtered 24 hours. If a device sent zero data during that span, it will not appear in the results. To detect completely silent devices, reconcile against an expected device inventory via `LEFT JOIN` or device-management checks.

### 3.5. Distinguishing Device Downtime from Ingestion Outages

A gap on one device is insufficient to conclude that the device itself failed. Cross-check multiple signals:

| Observation | Hypothesis to Check |
| --- | --- |
| One device loses samples while peers on the same gateway are healthy | That specific device or its local connection |
| Multiple devices behind the same gateway lose samples together | Gateway, network, or agent |
| All sources stop updating simultaneously | Shared ingest service, queue, database, or network |
| Old event times arrive later in bursts | Buffering/retries or pipeline lag |
| Heartbeats remain steady while main metrics drop | Metric plugin/input, permissions, or collection error |
| Neither heartbeats nor metrics arrive | Connectivity loss or device stopped; verify further |

Use a "suspected stale/offline" state before sufficient evidence accumulates. Alerts can separate warnings for missing one cycle from critical alerts for prolonged outages.

### 3.6. Waiting a Grace Period for Late Data

If an agent can buffer for 3 minutes, firing an offline alert the instant a 5-minute cycle passes generates false alarms. Set grace periods based on actual latency and use watermarks/late-arrival windows in analysis:

1. Sample not yet due: normal.
2. Past cadence but within grace period: pending/late.
3. Past cadence + grace period: suspected missing/stale.
4. Catch-up data arrives: update classification and affected aggregates/buckets.

Near-real-time dashboards can show provisional states; finalized reports need explicit late-data handling rules so figures do not change unexpectedly without an audit trail.


## 4. Choosing a Gap-Handling Strategy

### 4.1. Start by Preserving Gaps

Not every gap needs filling. If the goal is auditing sensor reliability, NULLs or empty buckets are crucial information. If the goal is computing on a fixed time grid, you may need one row per bucket while still keeping values NULL.

Separate two operations:

1. **Gap generation:** creating rows representing buckets without data.
2. **Gap filling:** replacing NULL values in those rows with an estimated or carried-forward value.

Generating rows does not mean acquiring extra measurements. Filling values does not mean recovering lost data.

### 4.2. Method Selection Table

| Method | How It Works | Suitable When | Main Risk |
| --- | --- | --- | --- |
| Keep NULL | Do not fill values | Data quality analysis, alerting, outage periods | Discontinuous chart lines; some calculations skip NULL |
| LOCF (last observation carried forward) | Hold the most recent observed value for subsequent buckets | Stepwise states, configs, or slowly changing values under hold assumption | Extends old values after the device stopped operating |
| Linear interpolation | Estimate points between two observations with a straight line | Continuous quantities, relatively smooth changes, and short gaps | Fabricates unmeasured values; flattens spikes or transitions |
| Fill 0 | Assign zero to empty buckets | Event counts where an empty bucket genuinely means 0 | Turns missing data into measured 0 |
| Nearest observation | Pick the nearest sample by distance rules | Specific display or classification tasks with explicit rules | May select overly distant samples or introduce forward/backward bias |

No single method fits every field. The same device might require LOCF for on/off states, linear interpolation for temperature, and keeping NULL for heartbeats.

### 4.3. LOCF: Carrying the Last Observation Forward

LOCF assumes the value remains unchanged until the next observation. For example, valve state changes only when an event fires; between two events, the prior state remains active.

LOCF can be appropriate for:
- On/off states or operating modes when the source writes only on state changes.
- Infrequently changing configuration values.
- Certain gauges with sample-and-hold characteristics and a defined maximum age.

LOCF is inappropriate when:
- The device can fluctuate continuously between samples.
- Empty buckets actually indicate an offline device.
- Stale values are dangerous if read as current, such as pressure or temperature on a disconnected device.
- Applied to heartbeats to make dashboards look as if a device is still alive.

Always bound the age of carried-forward values. For example, carry the previous value for at most two sampling cycles; beyond that, return NULL and mark stale. If the gap-fill tool lacks a `max-age` parameter, enforce the cap using extra query logic or post-query processing.

### 4.4. Linear Interpolation

Given two observations `(t_0, v_0)` and `(t_1, v_1)`, the estimated value at `t` between the two points is:

\[
v(t)=v_0+(v_1-v_0)\frac{t-t_0}{t_1-t_0}
\]

Suppose a sensor records 22°C at 10:10 and 25°C at 10:25. When creating 5-minute buckets, the interpolated values are:

| Bucket | Value | Source |
| --- | ---: | --- |
| 10:10 | 22°C | Actual observation |
| 10:15 | 23°C | Interpolated |
| 10:20 | 24°C | Interpolated |
| 10:25 | 25°C | Actual observation |

This method assumes nearly linear variation between two points. Do not use it for:
- Categorical states like healthy/critical or open/closed.
- Request counts, error counts, transaction counts.
- Cumulative counters.
- Discrete events or metrics with short spikes that interpolation would obscure.
- Long outages or spans likely containing unobserved transitions.

Interpolation is not forecasting. It only estimates values between two known observations; never extrapolate before the first point or after the last point as if data existed.

### 4.5. When to Fill with 0?

Filling 0 is valid only when the metric definition states that a bucket with no events equals zero events, and the event source/ingestion pipeline is confirmed healthy during that bucket.

Examples:
- Successful emails sent per minute: a bucket with no events while the event collector is healthy can be 0.
- Temperature: missing samples do not mean 0°C.
- Unupdated request counter: missing samples do not mean zero requests.
- Lost heartbeat: missing records signal an issue to investigate, not a heartbeat count of 0 to smooth charts.

If you cannot prove the source remained operational, leave it NULL/unknown instead of filling 0.

### 4.6. Setting a Maximum-Gap Policy

Interpolating across a short gap may be reasonable; interpolating across a long outage usually fabricates data. Set thresholds based on cadence and physical properties:

- `Δ` is expected cadence.
- `max_gap` is the largest gap between two observations over which business rules allow interpolation.
- With a 5-minute cadence, you might test `max_gap = 10 minutes` if at most one missed sample is acceptable.
- If two observations are 15 minutes apart, keep the gap NULL or flag an outage; do not interpolate across two consecutive missing samples.

This is an illustrative policy, not an InfluxDB default. Verify with domain owners and SLOs. The SQL gap-fill functions described below do not offer a maximum-gap parameter in their signatures; enforce this limit during gap checks, continuous-segment splitting, or post-query processing.

### 4.7. Do Not Treat a Filled Series as the Sole Source of Truth

Leave raw data untouched. If storing resampled/interpolated results:
- Write to a separate derived measurement/table or reproducible pipeline.
- Include a column/flag indicating whether a bucket holds an actual observation or an estimate.
- Store the method (LOCF/linear/zero), cadence, and max-gap threshold used.
- Keep the original sample count in each bucket.
- Allow recomputation when late data arrives or interpolation rules change.

A report showing 23°C must tell users whether it is an actual measurement or an interpolation between 22°C and 25°C.

## 5. Gap-Fill in InfluxDB 3 SQL

### 5.1. date_bin_gapfill() Generates Empty Buckets

InfluxDB 3 SQL provides `date_bin_gapfill(interval, time)` to group data into time windows and insert rows for buckets without data. `GROUP BY` columns receive group values; aggregate columns in empty buckets receive NULL.

Basic example:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    AVG(temp_c) AS avg_temp
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket;
~~~

If a device has observations at 10:10 and 10:25 but no rows in buckets 10:15 and 10:20, gap-fill generates those buckets with NULL aggregates. It builds a time grid for analysis; it does not recover lost measurements.

`date_bin_gapfill()` requires both lower and upper time bounds in WHERE. Intervals support units from nanoseconds to weeks; month, year, and century intervals are not currently supported in this function. Default bucket alignment is based on Unix epoch; an explicit origin can be specified for other boundaries.

### 5.2. Linear Interpolation with interpolate()

With the same dataset:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    interpolate(AVG(temp_c)) AS temp_c_estimated,
    COUNT(temp_c) AS sample_count
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket;
~~~

`interpolate(AVG(temp_c))` interpolates NULL buckets situated between buckets that have aggregate values. The expression passed to interpolate must be an aggregate function. `COUNT(temp_c)` is kept separately to show whether each bucket had input data; gap rows created by gap-fill have NULL aggregates, so `sample_count` helps spot buckets lacking original samples.

Example for device th-01:

| bucket | temp_c_estimated | sample_count | Interpretation |
| --- | ---: | ---: | --- |
| 10:00 | 20.0 | 1 | Observed |
| 10:05 | 21.0 | 1 | Observed |
| 10:10 | 22.0 | 1 | Observed |
| 10:15 | 23.0 | NULL | Interpolated |
| 10:20 | 24.0 | NULL | Interpolated |
| 10:25 | 25.0 | 1 | Observed |
| 10:30 | 26.0 | 1 | Observed |

The values 23°C and 24°C are estimates, not values sent by the sensor. Do not strip `sample_count` when sending results to dashboards or saving derived tables.

### 5.3. LOCF with locf()

If a variable carries hold semantics between updates, you can use:

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    locf(AVG(temp_c)) AS temp_c_carried,
    COUNT(temp_c) AS sample_count
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket;
~~~

For device th-01, buckets 10:15 and 10:20 carry the value 22°C from bucket 10:10. This represents the assumption "last value remains valid", not a fresh measurement.

Never use LOCF unboundedly. If 10:25 and 10:30 also lack samples due to power loss, holding 22°C across the entire outage misleads operators. Preserve `sample_count`/quality flags and enforce a max-age.

### 5.4. Interpolate and LOCF Yield Different Interpretations

| Bucket | Actual Observation | interpolate | locf |
| --- | ---: | ---: | ---: |
| 10:10 | 22 | 22 | 22 |
| 10:15 | NULL | 23 | 22 |
| 10:20 | NULL | 24 | 22 |
| 10:25 | 25 | 25 | 25 |

Do not choose a method just because the chart curve looks smoother. Choose according to signal semantics:
- Continuous variable, short gap, and reasonable linear change assumption: consider interpolate.
- Stepwise state or value held until update: consider LOCF.
- Gap may indicate downtime, data is used for alerting/SLA, or assumptions are uncertain: keep NULL and flag stale.
- Counts/events: fill 0 only when absence genuinely means zero and the source remained healthy.

### 5.5. Gap-Fill Does Not Enforce Maximum-Gap Automatically

The syntax of `date_bin_gapfill`, `interpolate`, and `locf` has no max-gap parameter in the referenced SQL documentation. If a query spans a long gap between two observations, interpolation may still fill the intermediate buckets. Therefore:

1. Run per-device gap checks prior to or alongside gap-fill queries.
2. Measure the distance between real observations, not just filled values.
3. Accept only segments whose gaps do not exceed the approved max-gap.
4. Leave NULL or flag outage on buckets belonging to overly long gaps.
5. Never use filled values to replace raw data or prove uptime.

To enforce max-gap automatically, split continuous segments at valid gap boundaries or use a post-query layer to mask ineligible buckets. Test logic against gaps just below, equal to, and exceeding the threshold.


## 6. Gap Handling in InfluxQL and Flux

### 6.1. InfluxQL: GROUP BY time() and fill()

In InfluxDB 1.x InfluxQL, you can group results by time interval and select how empty buckets are represented:

~~~sql
SELECT MEAN("temp_c")
FROM "temperature"
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY time(5m), "device_id" fill(null);
~~~

Common options:

| fill option | Behavior |
| --- | --- |
| `fill(null)` | Keeps NULL and bucket timestamp |
| `fill(none)` | Omits empty buckets |
| `fill(previous)` | Uses the previous bucket's aggregate value |
| `fill(linear)` | Linearly interpolates between buckets that have values |
| `fill(0)` or other number | Fills the specified numeric value |

LOCF example:

~~~sql
SELECT MEAN("temp_c")
FROM "temperature"
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY time(5m), "device_id" fill(previous);
~~~

Interpolation example:

~~~sql
SELECT MEAN("temp_c")
FROM "temperature"
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY time(5m), "device_id" fill(linear);
~~~

`fill()` must appear at the end of `GROUP BY`. In InfluxQL 1.x, fill produces no results if the entire time range has zero points; `fill(previous)` also does not fetch values outside the query time range. `fill(linear)` requires surrounding values both before and after within the query range. Narrowing `WHERE` so an endpoint is cut off can leave buckets NULL.

InfluxDB 3 Core InfluxQL also supports `fill()` in `GROUP BY time` with null, none, previous, linear, and numeric literal options. However, verify your exact engine/edition and do not assume every legacy behavior or InfluxQL syntax matches identically.

### 6.2. Flux in InfluxDB OSS 2.x: fill() Only Replaces NULL in Existing Rows

In Flux, `fill()` can use the previous value or a fixed value:

~~~flux
data
    |> fill(usePrevious: true)
~~~

Or:

~~~flux
data
    |> fill(value: 0.0)
~~~

Important distinction: Flux's `fill()` replaces NULL only in rows that already exist. It does not automatically generate rows for completely empty time windows. Thus, if `aggregateWindow()` or a preceding step emits no rows for an empty bucket, merely adding `fill(usePrevious: true)` will not create the missing bucket.

Before filling, verify whether the stream actually contains rows with NULL values. Do not confuse "replacing NULL" with "generating a complete time grid". If a full time grid is required in Flux, build a bucket/time-stream generation step or handle gaps at the appropriate layer; do not expect `fill()` to do it automatically.

### 6.3. Comparison by Generation

| Generation | Language/Mechanism | Empty Bucket Filling | Notes |
| --- | --- | --- | --- |
| InfluxDB 1.x | InfluxQL `GROUP BY time() fill(...)` | Can return null, previous, linear, none, or a number | Linear needs both endpoints in query range; zero points in range yields no generated rows |
| InfluxDB 2.x | Flux `fill()` | Replaces NULL only in existing rows | Does not generate rows for completely empty time windows |
| InfluxDB 3 Core SQL | `date_bin_gapfill()` + `interpolate()` or `locf()` | Generates empty bucket rows then fills NULL aggregates | Requires time bounds; interpolate/locf take aggregate expressions |
| InfluxDB 3 InfluxQL | `GROUP BY time() fill(...)` | Supports fill options per InfluxQL 3 Core docs | Verify support on exact edition/release |

Do not port gap-fill queries verbatim across InfluxQL, Flux, and SQL. Each language has distinct bucketing, NULL, and fill models.

## 7. Operational Data Quality Policies

### 7.1. Set Cadence and Grace Period per Source

For each device or sensor type, document:
- Expected sampling interval.
- Normal jitter/tolerance.
- Grace period for late-arriving data.
- Stale threshold and outage threshold.
- Whether it emits heartbeats or only on-change.
- Whether the signal permits LOCF/interpolation.
- Maximum gap permitted for estimation.

Example policy for a 5-minute temperature sensor:

| Rule | Illustrative Value | Meaning |
| --- | ---: | --- |
| Cadence | 5 minutes | Expect one sample every 300 seconds |
| Jitter tolerance | 30 seconds | Do not alert on small drift |
| Late-arrival grace | 2 minutes | Wait for agent/network catch-up |
| Stale threshold | 7 minutes | Cadence + grace exceeded |
| Max interpolation gap | 10 minutes | Allow at most one missing bucket |
| Outage threshold | 20 minutes | Escalate alert severity |

These values only illustrate policy design. Industrial sources, satellite links, or battery-powered devices may require different schedules and thresholds.

### 7.2. Quality Status Should Be Separate from Measurement Values

A numeric value cannot declare on its own whether it was observed or estimated. Store quality metadata separately, for example:

| Quality | Meaning | Safe to Use as Actual Measurement? |
| --- | --- | --- |
| observed | Raw sample present in bucket | Yes |
| interpolated | Estimated from two observed buckets | Only for analyses allowing estimates |
| carried_forward | Carried from preceding bucket | Only when hold semantics are valid |
| missing | No sample in bucket | No |
| stale | Past cadence/grace deadline | Should not be treated as current |
| late | Sample arrived after expected time | May be real data, but requires report update |
| invalid | Sample rejected by quality checks | No |

You can return `sample_count`, `is_estimated`, `quality`, or `source_time` alongside values in derived tables. If writing back to InfluxDB, keep field types consistent; never write the same field sometimes as boolean and sometimes as string. Avoid high-cardinality tags like timestamps or request IDs to encode individual samples.

### 7.3. Keep Raw Data and Derived Data Separate

Never overwrite original points with interpolated values. A clean design includes:
- Raw measurement holding real observations.
- Query/view or derived measurement holding resampled buckets.
- Metadata describing algorithm, cadence, max-gap, and computation time.
- Quality flags letting consumers see which values are estimates.

If late data arrives, affected derived buckets can be recomputed. If only the filled series was stored and raw data discarded, recovering provenance and auditing discrepancies becomes difficult.

### 7.4. Late Data and Updating Results

When a 10:15 point arrives late at 10:27, bucket 10:15 may previously have been interpolated from 10:10 and 10:20. Once the real point arrives, the estimated value must be replaced by the real observation and neighboring buckets may need recomputation.

Therefore, for reports requiring high accuracy:
1. Define a lateness window.
2. Mark results inside that window provisional.
3. Allow bucket updates as catch-up data arrives.
4. Finalize reports after the watermark/grace period.
5. Keep logs or metadata if tracking transitions from estimated to observed is needed.

### 7.5. Bucket Alignment, Timezones, and Time Boundaries

5-minute buckets must share consistent boundaries across devices, queries, and dashboards. In InfluxDB 3 SQL, `date_bin_gapfill()` accepts an origin timestamp and defaults to Unix epoch alignment. If one system bins from 10:02 and another from 10:00, they can yield different results on the same raw data.

For technical telemetry, prefer UTC to avoid daylight saving time or local-time confusion. For shift or local-calendar reports, define timezone and DST transition rules explicitly. Never alter raw timestamps; convert timezones only at the presentation layer or when binning for business calendars.

### 7.6. Alert Based on Observed Data

For safety, SLA, or uptime alerts:
- Never use interpolated values to conclude a device is still operating.
- Never LOCF heartbeats to mask loss of contact.
- Monitor freshness/`last_seen` independently of sensor values.
- Separate abnormal-value alerts from missing-data alerts.
- Use estimates only in dashboards/analyses where quality is explicitly labeled.

For example, an interpolated temperature of 90°C can be helpful for visualizing trends, but is not a real measurement for tripping a safety threshold when procedures require direct samples.


## 8. Lab Exercise: Detecting Gaps and Interpolating a Sensor Series

### 8.1. Input Data

Suppose two sensors are configured to send one sample every 5 minutes. UTC data:

| time | device_id | temp_c |
| --- | --- | ---: |
| 10:00 | th-01 | 20.0 |
| 10:05 | th-01 | 21.0 |
| 10:10 | th-01 | 22.0 |
| 10:25 | th-01 | 25.0 |
| 10:30 | th-01 | 26.0 |
| 10:00 | th-02 | 30.0 |
| 10:05 | th-02 | 30.5 |
| 10:10 | th-02 | 31.0 |
| 10:15 | th-02 | 31.5 |
| 10:20 | th-02 | 32.0 |
| 10:25 | th-02 | 32.5 |
| 10:30 | th-02 | 33.0 |

th-01 is missing buckets 10:15 and 10:20. th-02 has complete data on cadence. For th-01, the gap from 10:10 to 10:25 is 900 seconds; if max interpolation gap is 600 seconds, this gap exceeds the threshold and must remain NULL or be flagged as an outage.

### 8.2. Checking Gaps per Device

~~~sql
WITH ordered AS (
    SELECT
        time,
        device_id,
        temp_c,
        LAG(time) OVER (
            PARTITION BY device_id
            ORDER BY time
        ) AS previous_time
    FROM temperature
    WHERE
        time >= '2025-01-01T10:00:00Z'
        AND time <= '2025-01-01T10:30:00Z'
)
SELECT
    device_id,
    previous_time,
    time AS current_time,
    to_unixtime(time) - to_unixtime(previous_time) AS gap_seconds
FROM ordered
WHERE previous_time IS NOT NULL
ORDER BY device_id, current_time;
~~~

Expected output:
- th-01 has gaps of 300, 300, 900, and 300 seconds.
- th-02 has six gaps of 300 seconds each.

With a 300s cadence and 600s max interpolation gap, th-01's 900-second gap is ineligible for interpolation under policy. The `interpolate` function itself does not know this policy; the gap check must be performed separately.

### 8.3. Gap-Fill to Observe Empty Buckets

~~~sql
SELECT
    date_bin_gapfill(INTERVAL '5 minutes', time) AS bucket,
    device_id,
    AVG(temp_c) AS avg_temp,
    COUNT(temp_c) AS sample_count
FROM temperature
WHERE
    time >= '2025-01-01T10:00:00Z'
    AND time <= '2025-01-01T10:30:00Z'
GROUP BY 1, device_id
ORDER BY device_id, bucket;
~~~

Expect th-01 to have rows for 10:15 and 10:20 with NULL aggregates; th-02 has values in every bucket. This step builds the time grid without interpolating yet.

### 8.4. Comparing interpolate and LOCF

Run the `interpolate` query in Section 5.2, then run the `LOCF` query in Section 5.3. Compare th-01's two empty buckets:

- Interpolate: 10:15 = 23°C, 10:20 = 24°C.
- LOCF: 10:15 = 22°C, 10:20 = 22°C.

These are algorithmic outputs, not sensor data. Under a 600-second max-gap policy, both buckets inside the 900-second gap must be marked ineligible as estimated data. In this lab, retain the estimated values to compare methods, while noting operationally that they are rejected when policy forbids gaps over 10 minutes.

### 8.5. Testing the Impact of Time Bounds

Try narrowing `WHERE` to 10:15 through 10:30. Interpolation functions may no longer have sufficient leading or trailing observations to fill the first/last buckets. Expand the time range to fetch required anchor points, then display only the target reporting window in an outer query or application layer.

Do not mistake the first bucket of a result for when the device started operating. It is merely the start of the queried data span.

### 8.6. Testing Late Arrivals

Suppose th-01's 10:15 point arrives late at 10:27:
1. Before 10:27, the system sees only 10:10 and 10:25; buckets 10:15/10:20 may have been flagged missing or estimated.
2. After 10:27, bucket 10:15 has an actual observation; bucket 10:20 may remain a gap.
3. Recompute aggregates and interpolation for neighboring buckets.
4. Update quality from estimated to observed for 10:15.
5. Keep an audit trail of the update timestamp so published reports can be explained.

## 9. Common Errors and Diagnostics

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| Every silence flagged as offline | Source is event-driven or on-change | Confirm cadence/heartbeat before evaluating silence |
| Offline alert fires even though data arrives later | Grace period too short or agent buffering | Measure late-arrival distribution, tune watermark/grace |
| Gap does not show in query | Time range cuts off predecessor or query returns only populated buckets | Expand lookback; use gap-fill when bucket grid is needed |
| Flux fill does not create missing rows | `fill()` only replaces NULL in existing rows | Separate null replacement from empty-window generation |
| Temperature line is abnormally flat | LOCF held values across an outage | Enforce max-age, keep NULL when stale |
| Smooth data curve is inaccurate | Linear interpolation across a long gap or step transition | Enforce max-gap; never interpolate state/count/counter |
| Offline sensor shows 0°C | Zero-filled missing rows | Keep NULL and stale/unknown status |
| Device missing entirely from `last_seen` query | `WHERE` filters out devices with zero rows in range | Reconcile against inventory or expected-device table |
| Interpolate fails to fill first/last buckets | Missing anchor value on one side | Expand time bounds; do not extrapolate |
| Bucket values change after report published | Late-arriving data | Use provisional windows, recompute, and record provenance |
| Multiple devices merged into one bucket | Missing `device_id` in `GROUP BY` | Group by all identifying dimensions to preserve |
| Buckets misaligned between dashboard and query | Different origin/timezone | Standardize UTC, interval, and origin timestamp |

### Pre-Deployment Checklist

- [ ] Classified each source as periodic or event-driven.
- [ ] Documented cadence, jitter tolerance, grace period, stale threshold, and outage threshold.
- [ ] Measured event-time gaps per device/series.
- [ ] Distinguished late arrivals from collection stops.
- [ ] Kept NULL when insufficient evidence exists to infer values.
- [ ] Chose LOCF/linear/zero matching field semantics.
- [ ] Set explicit maximum-gap and maximum-age limits.
- [ ] Retained `sample_count` and quality/provenance for derived data.
- [ ] Never used filled values as proof of uptime or real samples.
- [ ] Tested queries on the exact InfluxDB version, edition, and query language.

## 10. Decision Workflow for a Gap

Apply the following flow for every gap:

1. **Does the source have a send schedule?** If no, silence alone does not prove data loss.
2. **Has the grace period elapsed?** If no, mark late/pending and wait.
3. **Are other sources on the same gateway healthy?** If no, investigate ingestion/gateway.
4. **Does the gap exceed max-gap?** If yes, keep NULL/stale instead of interpolating.
5. **Does the field have continuous or stepwise semantics?** Choose linear or LOCF when assumptions hold.
6. **Does an empty bucket mean zero?** Fill 0 only when metric definitions confirm it.
7. **Are quality flags and raw data preserved?** If no, do not publish filled series as reliable measurements.

~~~text
Periodic? -- No --> Silence is not proof of downtime
    |
   Yes
    v
Within grace? -- Yes --> Mark pending/late
    |
    No
    v
Gap <= max-gap? -- No --> Keep NULL / stale / investigate
    |
   Yes
    v
Signal semantics?
    +-- Continuous numeric, smooth --> Linear interpolation
    +-- Step/state, held value -----> LOCF with max-age
    +-- Event count, source healthy -> Zero if absence means zero
    +-- Unknown / safety / SLA -----> Keep NULL and flag quality
~~~

## 11. Self-Check Exercises

### Exercise 1 — Jitter or Missing Sample?

A sensor sends every 60 seconds. Observed gaps are 58, 63, 61, and 180 seconds. If tolerance is 10 seconds, which gap needs investigation?

**Answer:** 58, 63, and 61 seconds fall within 50–70 seconds. The 180-second gap greatly exceeds cadence plus tolerance and needs investigation; two transmissions may be missed or data arrived late.

### Exercise 2 — Can Offline Be Concluded from an Event-Driven Sensor?

A door sensor records an event only when the door changes state. There are no records for 12 hours. Can you conclude the device is offline?

**Answer:** No. If the door did not change state, having no events is normal. A separate scheduled heartbeat or liveness signal is needed.

### Exercise 3 — Distinguishing Event Time and Arrival Time

A point has event time 10:00 but reaches the server at 10:08. Did the device stop measuring for 8 minutes?

**Answer:** Cannot conclude that. This could be buffered data sent late. Compare event-time gaps with arrival delay and ingestion health.

### Exercise 4 — Choosing How to Fill Temperature

Temperature is 22°C at 10:10 and 25°C at 10:25; buckets 10:15 and 10:20 are empty. Under linear assumptions, what are the interpolated values?

**Answer:** 23°C at 10:15 and 24°C at 10:20. These are estimates, not real observations.

### Exercise 5 — Does LOCF Suit Heartbeats?

The last heartbeat was recorded at 10:00. The device sends nothing until 10:30. If LOCF holds the "alive" state until 10:30, how does the dashboard mislead?

**Answer:** It makes the device appear alive even though its heartbeat is overdue. Heartbeats require freshness/stale detection; never LOCF them to hide downtime.

### Exercise 6 — Maximum-Gap

Cadence is 5 minutes and max interpolation gap is 10 minutes. Two observations are 10 minutes apart—how many buckets are missing? Can you interpolate if policy permits a gap up to 10 minutes?

**Answer:** One 5-minute bucket is missing. If policy allows gaps not exceeding 10 minutes, that bucket can be interpolated. Clearly specify whether the threshold is inclusive or exclusive.

### Exercise 7 — Why Can fill(0) Be Wrong?

A temperature bucket has no samples. If filled with 0°C, how might viewers misinterpret it?

**Answer:** They might read it as a 0°C measurement when in fact the sensor sent no data. Keep NULL and stale/missing quality.

### Exercise 8 — Does Flux fill Create Empty Windows?

A time window has zero rows. Does merely adding `fill(usePrevious: true)` create a row for that window?

**Answer:** No. Flux fill replaces NULL only in existing rows; it does not generate rows for completely empty time windows.

### Exercise 9 — Device Missing from last_seen Query

A `last_seen` query filters a 24-hour time range and groups by `device_id`. A device with zero samples in 24 hours does not appear. How do you detect it?

**Answer:** Reconcile results against an inventory/list of active expected devices; detect devices with zero rows in the time range.

### Exercise 10 — Does Interpolation Recover Data?

Bucket 10:15 is interpolated as 23°C. Can this be treated as a real value measured by the sensor?

**Answer:** No. It is an estimate from surrounding points. Retain quality/provenance to distinguish observed from interpolated.

## 12. Key Takeaways

- Sampling interval is an expectation; jitter, late arrival, missing sample, and downtime are distinct situations.
- Only flag a device stale/offline when the source has a defined cadence or heartbeat and the grace period has passed.
- Event time describes when a measurement/event occurred; arrival time describes when data reached the server. Late data alone does not prove the device stopped measuring.
- Zero, NULL, and missing rows are not synonymous. Do not fill 0 for sensors simply because a bucket is empty.
- InfluxDB 3 SQL uses `date_bin_gapfill()` to create empty buckets, then `interpolate(aggregate)` or `locf(aggregate)` to fill values.
- InfluxQL uses `GROUP BY time() fill(...)`; InfluxDB OSS 2 Flux `fill()` replaces NULL only in existing rows and does not generate empty windows.
- Linear interpolation suits continuous numeric signals, short gaps, and smooth-variation assumptions. LOCF suits stepwise states/values under hold assumptions.
- Set maximum-gap and maximum-age; never interpolate across long outages or LOCF indefinitely.
- Keep raw data, sample counts, quality flags, and provenance. Estimated values are not real measurements and should not prove uptime.
- Test on the exact engine, edition, query language, time bounds, and origin/timezone before deployment.

## Official References

1. [InfluxDB 3 Core — Fill gaps in data with SQL: date_bin_gapfill, interpolate, and locf](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/)
2. [InfluxDB 3 Core — SQL time and date functions: date_bin, date_bin_gapfill, and origin timestamp](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/)
3. [InfluxDB 3 Core — InfluxQL miscellaneous functions: fill()](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/misc/)
4. [InfluxDB 1 OSS — Explore data using InfluxQL: GROUP BY time() and fill(linear/previous/null/none)](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/)
5. [InfluxDB OSS v2 — Fill null values in data with Flux: fill(usePrevious) and empty window limits](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/)
6. [InfluxDB 3 Core — Query data with SQL: time-series SQL and date_bin](https://docs.influxdata.com/influxdb3/core/query-data/sql/)

*Content regarding SQL gap-fill is based on InfluxDB 3 Core documentation; InfluxQL and Flux are distinguished by generation. Test on your exact edition/release and schema before using in production. This lesson has not yet undergone specialized Content QA review STEP 6 NEW.*
