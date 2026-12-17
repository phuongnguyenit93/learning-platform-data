# fill(), Time Gaps, and the Limits of Gap Filling

> **Chapter:** InfluxQL  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — master organizing and querying time-series data for metrics, sensors, and events; distinguish tags, fields, timestamps, and InfluxDB generations; practice ingestion, retention, alerting, and operational optimization.

## 1. What Are Gaps in a Time Series?

A temperature sensor emits a reading every 5 minutes. A dashboard wants to display a continuous chart at 5-minute intervals, yet at certain moments the sensor drops offline or fails to transmit. When queried with InfluxQL, intervals without points may appear as empty values (null), or disappear altogether if omitted.

`fill()` is an option inside `GROUP BY time()` that decides **what value to display for time windows with no data**. You can preserve null, substitute a number, carry forward the previous value, linearly interpolate, or drop empty windows.

Important point: `fill()` is a **query result** transformation. It does not create new points in the database, does not recover lost readings, does not prove a sensor is still alive, and does not fabricate a time series for every possible tag value. Picking the wrong fill policy can make dashboards look cleaner while hiding outages or inventing synthetic numbers.

Example sensor emissions:

| Window timestamp | Mean value |
| --- | ---: |
| 10:00 | 20 |
| 10:05 | 22 |
| 10:10 | No points |
| 10:15 | 26 |
| 10:20 | No points |
| 10:25 | 30 |

Given the same input data, different `fill()` choices produce different outputs at 10:10 and 10:20. This lesson explains how to choose among them and the limitations you must know before using them in charts, reports, or alerts.

## 2. Syntax and Scope of Operation

`fill()` is not a standalone function in `SELECT`. It is an option placed at the end of `GROUP BY` when `time()` is present:

```sql
SELECT <aggregate_or_selector>(<field>)
FROM <measurement>
WHERE time >= <start> AND time < <stop>
GROUP BY time(<interval>)[, <tag_key> ...]
fill(<option>)
```

Example:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m), "site"
fill(previous)
```

Key requirements:

- The query must use an **aggregate or selector function** in `SELECT`, such as `MEAN()`, `MAX()`, `MIN()`, `SUM()`, or `LAST()`.
- The query needs time bounds in `WHERE` when using `GROUP BY time()`.
- `fill()` applies only to empty time windows in grouped results; it is not a general null-filling mechanism for arbitrary InfluxQL queries.
- When grouping by both time and tags, place `fill()` at the very end of `GROUP BY`.
- Time windows and returned timestamps follow the aligned boundaries of `time()`; they do not necessarily match the start timestamp in `WHERE`.

**The default is `fill(null)`.** If you omit `fill()`, empty windows carry a timestamp and a null aggregate value. Writing `fill(null)` explicitly yields the exact same default behavior.

## 3. Five Fill Options and Their Meanings

| Option | Behavior on empty window | Window timestamp | Appropriate when |
| --- | --- | --- | --- |
| `fill(null)` or omitted | Keeps null value | Present | Want to distinguish missing data from zero |
| `fill(none)` | Drops empty row/window from output | Row omitted | Only care about intervals with observations |
| `fill(0)` or another number | Replaces null with specified number | Present | Empty interval genuinely means 0 in domain logic |
| `fill(previous)` | Repeats most recent prior non-null value | Present | State persists until the next update |
| `fill(linear)` | Interpolates between two available values | Present | Continuous quantity where linear change is plausible |

### 3.1. `fill(null)` — Explicitly Preserve Gaps

This is the default:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(null)
```

The output contains timestamps for every window covered by the queried series, with empty windows holding null. This is the safe choice when dashboards should highlight unmeasured intervals. Visualization layers can render breaks on charts instead of connecting lines across missing data.

### 3.2. `fill(none)` — Drop Empty Windows

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(none)
```

Windows with null results are excluded from the result set. Use this when consumers only want intervals with actual readings. However, if a chart connects remaining points, the line can give the illusion of continuous data despite sample loss. Where gaps have operational significance, keeping null is usually easier to spot.

### 3.3. `fill(0)` — Replace with a Constant

```sql
SELECT SUM("requests")
FROM "service_metrics"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(0)
```

When a window has no aggregate value, the output is filled with 0. Use this only when 0 reflects reality. For request counts, 0 can be accurate if the system confirmed zero requests occurred. Yet if an agent disconnected and stopped shipping metrics, 0 masks the collection failure.

`fill(0)` does not mean "the server checked and verified zero events occurred." It solely means "the query replaced an empty window's null with 0."

### 3.4. `fill(previous)` — Carry Forward the Latest Value

```sql
SELECT LAST("door_state")
FROM "door_sensor"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(previous)
```

The most recent non-null value from an earlier window is repeated for empty windows. This suits slowly changing states, such as door open/closed or device configurations that remain effective until the next update.

Do not apply it mechanically to rapidly changing measurements like temperature, pressure, latency, or network throughput. Stale values may no longer reflect current reality. InfluxQL enforces no maximum age on carried-forward values across gaps; if you need a staleness cutoff, enforce freshness checks or application-level logic.

### 3.5. `fill(linear)` — Linear Interpolation

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(linear)
```

Missing values are estimated from available values on both sides. For instance, with 22 at 10:05 and 26 at 10:15, the 10:10 window is interpolated as 24. This is a **mathematical estimate**, not an actual sensor reading.

Use only when the quantity can reasonably be treated as changing steadily over short spans. Avoid using it for discrete states, event counts, counter resets, security events, transactions, or spiky data where interpolation invents misleading intermediate values.

## 4. Comparing Outputs on the Same Dataset

Suppose each 5-minute window has been aggregated with `MEAN()`:

| Window | Input data |
| --- | ---: |
| 10:00 | 20 |
| 10:05 | 22 |
| 10:10 | Empty |
| 10:15 | 26 |
| 10:20 | Empty |
| 10:25 | 30 |

Expected output:

| Window | null/default | none | 0 | previous | linear |
| --- | ---: | --- | ---: | ---: | ---: |
| 10:00 | 20 | 20 | 20 | 20 | 20 |
| 10:05 | 22 | 22 | 22 | 22 | 22 |
| 10:10 | null | Row omitted | 0 | 22 | 24 |
| 10:15 | 26 | 26 | 26 | 26 | 26 |
| 10:20 | null | Row omitted | 0 | 26 | 28 |
| 10:25 | 30 | 30 | 30 | 30 | 30 |

Read this table according to exact semantics:

- **null:** a time window exists, but no value was computed.
- **none:** no row is returned for that window.
- **0:** assigns a literal 0 per the query policy.
- **previous:** carries forward the aggregate value of the most recent populated window.
- **linear:** estimates a value between two populated windows.

Never choose based on which chart "looks prettiest." Choose according to the business question: does "no data" mean zero events, unchanged state, or a collector failing to send samples?

## 5. Window Boundaries and Output Timestamps

`GROUP BY time(5m)` generates 5-minute windows along preset time boundaries aligned by InfluxDB. These boundaries are independent of the start timestamp in `WHERE`. An aggregate result's timestamp is the **window start time**, not the first point inside the window and not necessarily `WHERE time >= ...`.

Example:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:07:00Z'
  AND time <  '2025-01-01T10:22:00Z'
GROUP BY time(15m)
fill(null)
```

The resulting windows may carry timestamps 10:00 and 10:15:

- Window 10:00 covers 10:00–10:15; computation uses only points from 10:07 onward due to `WHERE`.
- Window 10:15 covers 10:15–10:30; computation uses only points before 10:22 due to `WHERE`.
- Timestamp 10:00 precedes the query start bound, which does not mean the query read points prior to 10:07.

This explains why a chart may show an initial timestamp earlier than the user's selected time range. It is a **window label**, not out-of-range data.

### 5.1. Using offset to Shift Alignment

`time(interval, offset)` shifts window boundaries forward or backward:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-02T00:00:00Z'
GROUP BY time(1h, 15m)
fill(null)
```

With a 15-minute offset, windows start at :15 instead of :00. This is useful when aligning reporting cycles to operational milestones, such as a shift starting at 07:15. Offsets also affect boundary windows at the start/end of the query; a window whose timestamp lies outside the range may still appear, or edge windows may lack expected data.

An offset is a fixed shift, unaware of calendar timezones, DST, or holidays. For local-day reporting, define timezone and UTC query boundaries explicitly; do not assume `time(1d)` aligns to midnight in every timezone.

### 5.2. `fill()` Must Come Last in Grouping

When grouping by time and tags, place `fill()` after all group expressions:

```sql
SELECT MAX("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T01:00:00Z'
GROUP BY time(5m), "site", "room"
fill(previous)
```

Each tag combination forms its own group. Previous values are carried within that group's result series; values from another site or room are never borrowed to fill gaps.

## 6. Critical Limitations of fill()

### 6.1. No Data Anywhere in the WHERE Range

If zero points satisfy the time bounds and tag filters, `fill()` is ignored. Example:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE site = 'lab-offline'
  AND time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
fill(0)
```

If `lab-offline` has zero points anywhere in the range, the query **does not return six rows of 0**. `fill(0)` only replaces empty windows inside series that already have matching data; it cannot conjure new series or a complete calendar out of thin air.

If a dashboard must display devices that have never sent data, pull the device inventory from a management/registry source and join it with time-series results in the application layer or a dedicated pipeline. Do not expect `fill()` to discover all possible tag values.

### 6.2. `fill(previous)` Does Not Look Backward Outside WHERE

Suppose a sensor emitted a reading at 09:55, but the query starts at 10:00. The 10:00 window is empty. `fill(previous)` **does not read the 09:55 value** to fill 10:00 because that earlier point falls outside the queried time range.

Likewise, if the first window in the range has no preceding value inside the same range, it remains empty. Subsequent windows can be filled once the query encounters a non-null result.

If business logic needs "the latest value prior to the start time":

1. Expand the query range backward far enough to capture the nearest usable point.
2. Or run a separate query fetching the last state prior to the start mark.
3. Define a maximum permissible age for state; if older, return a stale/unknown status.

Simply widening the range imposes no max-age limit; check freshness in the application layer or a dedicated query.

### 6.3. `fill(linear)` Needs Two Bounding Points Inside the Range

Linear interpolation occurs only when there is a non-null result **before** and a non-null result **after** the gap, both within the queried data span. Therefore:

- A gap at the start of the range has no prior point to interpolate from.
- A gap at the end of the range has no subsequent point to interpolate to.
- If either bounding point falls outside `WHERE`, interpolation is not performed.
- If the entire range has no points, there is nothing to interpolate.

For example, with 20 at 10:00, a gap at 10:05, and 24 at 10:10, 10:05 can be interpolated to 22. If the query starts at 10:05 and excludes 10:00, InfluxDB lacks the left bounding point within range; 10:05 remains null.

### 6.4. `COUNT()` Has Special Behavior

Many aggregates return null for empty windows, yet `COUNT(field)` can return **0** for a window with no points:

```sql
SELECT COUNT("request_id")
FROM "http_requests"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T10:30:00Z'
GROUP BY time(5m)
```

When using `COUNT()`, do not assume empty cells are null like `MEAN()`. `fill(<option>)` can even overwrite the 0 values returned by `COUNT()`. For example, `fill(999)` would replace count-zero windows with 999, producing nonsensical figures if you forget this special behavior.

Verify the aggregate function in use and the meaning of 0 before adding `fill()`. If you need to tell "zero requests" apart from "metrics stopped arriving," rely on separate heartbeat/telemetry health checks.

### 6.5. Not Every Null Is an Empty Time Window

`fill()` addresses empty windows produced by `GROUP BY time()`. It is not a general `COALESCE` operator for arbitrary null rows, does not fix field types, does not populate missing tag columns, and does not restore records purged by retention policies.

If a query selects multiple fields/aggregates, inspect each returned column. A window containing data for field A but not field B is not necessarily equivalent to a completely point-empty window; never treat a fill policy as a substitute for verifying source schemas and data.

### 6.6. Does Not Write Filled Values Back to the Database

`fill()` modifies only the query's result set. It creates no new Line Protocol points, backfills no measurements, and alters no raw data. Re-running the query over the same data recomputes the filled output.

If you need to persist a downsampled/filled series long term, build a separate write workflow checking timestamps, tags, retention, and safe idempotent reruns. Do not confuse filled dashboard output with restored raw data.

## 7. Choosing Fill by Data Type

| Data type | Generally appropriate option | Misleading option |
| --- | --- | --- |
| Periodic temperature/humidity | null; linear if gaps are short and physically justified | 0 when 0 is not a real reading |
| On/off or open/closed state | previous if state holds until next change; pair with freshness check | linear because states are discrete |
| Per-bucket request/event counts | 0 when system confirms zero events; null when source health is uncertain | previous because counts are not persistent states |
| Cumulative byte/packet counters | null; compute rates from valid samples | linear/previous across resets or missing intervals |
| Latency/CPU/load | null or linear under controlled conditions | previous when values fluctuate rapidly |
| Offline sensor alerting | null to expose missing data; separate freshness check | 0 or extended previous making dead sensors look alive |

### 7.1. Three Questions Before Filling

**Question 1: Does a gap genuinely mean zero?**  
If no transactions occurred, request count may be 0. If the collector died, unreported requests do not mean the service had zero traffic. Only use numeric fills when data sources and ingest rules distinguish the two cases.

**Question 2: Does the previous value still hold?**  
A door's state may remain unchanged until the next open/close event arrives. A temperature measured 30 minutes ago cannot safely represent the present. `fill(previous)` does not know field semantics, so the query author must decide.

**Question 3: Is linear change plausible?**  
Linear interpolation can help for slowly changing physical quantities. It is inappropriate for discrete states, event counts, counter resets, or spiky series. A smooth chart line is not proof of more accurate data.

## 8. Distinguishing InfluxQL fill() from Flux fill()

InfluxDB 2.x can be queried with both the InfluxQL compatibility API and Flux, yet the two languages handle `fill` differently:

| Language | Syntax | Scope |
| --- | --- | --- |
| **InfluxQL** | `GROUP BY time(5m) fill(previous)` | Replaces empty time-window values in group-by-time output |
| **Flux** | `|> fill(usePrevious: true)` or `|> fill(value: 0.0)` | Replaces nulls in existing table rows; does not create empty time windows on its own |

Flux example:

```flux
from(bucket: "building")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: true)
  |> fill(usePrevious: true)
```

In Flux, generating empty windows belongs to `aggregateWindow(createEmpty: true)`; `fill()` then replaces nulls in existing rows. If you call `fill()` on a stream that lacks rows for empty windows, there are no new rows to fill.

Do not translate InfluxQL `fill(linear)` directly into Flux. Flux `fill()` supports `usePrevious` or `value`; time-based interpolation requires dedicated handling. Conversely, in InfluxQL, `fill()` is part of `GROUP BY time()`, not a pipeline function. <sup>[5]</sup>

### 8.1. Compatibility Scope Across Generations

- **InfluxDB OSS 1.x / Enterprise 1.x:** `fill()` is an InfluxQL option in `GROUP BY time()`; 1.x docs cover null, none, numbers, previous, and linear.
- **InfluxDB OSS 2.x / Cloud TSM:** InfluxQL is available via the v1 compatibility API; `fill()` options are documented in 2.x InfluxQL docs. When using the Flux API, use Flux's own syntax.
- **InfluxDB 3 Core:** current InfluxQL docs list numeric, linear, none, null, and previous options; `fill()` is supported only within `GROUP BY`.

Different InfluxDB 3 services may have distinct query/API matrices. When deploying on Cloud Dedicated, Cloud Serverless, or Clustered, verify the InfluxQL support page for that specific service and version rather than extrapolating from Core. Window boundary behavior and bounding-point conditions should also be tested against the live endpoint. <sup>[1], [4]–[6]</sup>

## 9. Practical Example: Finding and Handling Gaps

Assume measurement `environment` has tag `site` and field `temperature_c`. Base query per site:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T11:00:00Z'
GROUP BY time(5m), "site"
fill(null)
```

### 9.1. Inspect Gaps Instead of Hiding Them

Start by preserving null to see which intervals lack aggregates. Once gap positions are known, inspect source data over the same span:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE site = 'hn'
  AND time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T11:00:00Z'
ORDER BY time ASC
```

If raw points are also absent, the issue may lie in the sensor, Telegraf, network, token, output, or retention. `fill()` does not explain why samples disappeared; it only controls how gaps appear in results.

### 9.2. Comparing Two Representations

Monitoring chart wanting to bridge temperature state over a brief gap:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE site = 'hn'
  AND time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T11:00:00Z'
GROUP BY time(5m)
fill(linear)
```

Operational chart needing to clearly reveal silent sensors:

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE site = 'hn'
  AND time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T11:00:00Z'
GROUP BY time(5m)
fill(null)
```

Neither query modifies raw data. The first generates estimates between neighboring points; the second preserves evidence of missing observations.

### 9.3. Using previous for State, While Checking Data Age

```sql
SELECT LAST("door_state")
FROM "door_sensor"
WHERE door_id = 'front'
  AND time >= '2025-01-01T10:00:00Z'
  AND time <  '2025-01-01T11:00:00Z'
GROUP BY time(1m)
fill(previous)
```

If the door state has not changed, repeating the latest value can make sense. However, the query above imposes no "no older than 3 minutes" limit. Alerting systems still must inspect the last point's timestamp or heartbeat to catch disconnected sensors.

## 10. Self-Check Exercises with Answers

**Question 1.** `GROUP BY time(5m)` has three populated windows and two empty windows. If `fill()` is omitted, what does InfluxQL return for the two empty windows?  
**Answer:** Window timestamps with null values (defaulting to `fill(null)`), provided the series has data within the query scope.

**Question 2.** How does `fill(none)` differ from `fill(null)`?  
**Answer:** `fill(null)` preserves timestamps and rows with null values; `fill(none)` omits rows/windows with no values from the result.

**Question 3.** A sensor sends 20 at 10:00 and 24 at 10:10; 10:05 has no data. What does `fill(linear)` estimate?  
**Answer:** 22, assuming both values are valid bounding points within the same query range and linearity is appropriate.

**Question 4.** A query starts at 10:05, and the nearest prior reading is 20 at 10:00. Will `fill(previous)` use 20 for the 10:05 window?  
**Answer:** No, because the 10:00 value lies outside the query's time range. You must widen the range or fetch prior state via a separate query.

**Question 5.** A query has `fill(0)`, yet zero points exist anywhere in the range. Will you receive a row of 0 for every bucket?  
**Answer:** No. InfluxQL ignores fill when no data exists in the queried time range; fill does not synthesize series.

**Question 6.** Why is `fill(previous)` dangerous for temperature when a sensor goes offline for 45 minutes?  
**Answer:** The stale value may repeat across all empty windows with no age cap, making the dashboard display old temperature as current.

**Question 7.** What does `COUNT(field)` return for an empty window, and what happens when fill is added?  
**Answer:** COUNT typically returns 0; fill can overwrite that 0. Never assume COUNT always returns null for empty windows.

**Question 8.** Does `fill()` write filled values back into the database?  
**Answer:** No. It is a query-time transformation; raw points remain untouched.

**Question 9.** Why can the first window's timestamp precede `WHERE time >= ...`?  
**Answer:** `GROUP BY time()` uses pre-aligned window boundaries; `WHERE` filters raw points, whereas output timestamps represent window start times.

**Question 10.** Does Flux `fill(usePrevious: true)` automatically generate rows for non-existent intervals?  
**Answer:** No. Empty windows must be generated first via `aggregateWindow(createEmpty: true)` or a time-grid step; Flux fill only replaces nulls in existing rows.

## 11. Checklist Before Using fill in Dashboards or Alerts

- [ ] Query includes an aggregate/selector and a properly scoped `GROUP BY time()`.
- [ ] `WHERE time` covers sufficient bounding points for previous/linear when needed.
- [ ] Checked aligned windows and returned timestamps; did not mistake bucket labels for raw point times.
- [ ] Decided whether gaps mean zero, unknown, held state, or need estimation.
- [ ] `fill(0)` does not mask offline collectors or dropped telemetry.
- [ ] `fill(previous)` is paired with a separate freshness rule so stale values do not repeat indefinitely in dashboards.
- [ ] `fill(linear)` is restricted to continuous quantities with two valid bounding points in the query range.
- [ ] Accounted for `COUNT()`'s special behavior on empty buckets.
- [ ] Did not expect fill to generate series for tag combinations with no data.
- [ ] Did not confuse InfluxQL fill with Flux fill.
- [ ] Confirmed fill affects only query output; if filled data must be stored, a dedicated write pipeline exists.

### Official References

1. [InfluxDB 1 OSS — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): `GROUP BY time()` syntax, fill options, examples, and previous/linear/no-data limits.
2. [InfluxDB 1 OSS — Data exploration](https://docs.influxdata.com/influxdb/v1/query_language/data_exploration/): grouping by tags, time intervals, and offsets.
3. [InfluxDB 1 OSS — InfluxQL functions](https://docs.influxdata.com/influxdb/v1/query_language/functions/): special behavior of `COUNT()` and fill.
4. [InfluxDB 2 OSS — InfluxQL GROUP BY](https://docs.influxdata.com/influxdb/v2/query-data/influxql/explore-data/group-by/): fill syntax in InfluxQL compatibility.
5. [InfluxDB 3 Core — GROUP BY clause](https://docs.influxdata.com/influxdb3/core/reference/influxql/group-by/): time window boundaries, offsets, fill, and no-data/interpolation limits.
6. [InfluxDB 3 Core — InfluxQL miscellaneous functions](https://docs.influxdata.com/influxdb3/core/reference/influxql/functions/misc/): `fill()` options and examples.
7. [InfluxDB 1 OSS — Fill null values in Flux](https://docs.influxdata.com/influxdb/v1/flux/guides/fill/): distinguishing Flux fill from creating empty time windows.

**Key takeaway:** `fill()` only decides how empty windows created by `GROUP BY time()` are presented. `null` preserves missing-data signals, `none` drops rows, numbers substitute constants, `previous` repeats prior values, and `linear` interpolates between two bounding points. None of these options recreate real measurements; none replace checking freshness, heartbeats, and source data quality.
