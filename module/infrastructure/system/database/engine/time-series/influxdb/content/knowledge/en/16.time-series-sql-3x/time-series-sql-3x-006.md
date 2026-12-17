# Window Frames, Moving Averages, and Cumulative Sums

> **Chapter:** Time-Series SQL (3.x)  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; distinguishing tags, fields, timestamps, and InfluxDB generations; collecting with Telegraf, data retention, alerting, and operational optimization.

## 1. Window Functions Retain Every Row and Add Series Calculations

In InfluxDB 3 Core SQL, window functions compute over a set of rows related to the current row while preserving every row in the output. This distinguishes them from standard `GROUP BY` aggregates: aggregates collapse multiple rows into one row per group, whereas window functions return every original timestamp alongside values computed over a related window.

Suppose a sensor records hourly temperatures. You want to display each reading together with the room's overall average temperature, a three-hour moving average, and a cumulative event count up to that point. These calculations all inspect multiple rows, yet you still need the original timestamps for plotting.

| time | room | temp | avg_room_temp |
| --- | --- | ---: | ---: |
| 08:00 | kitchen | 21.0 | 22.0 |
| 09:00 | kitchen | 23.0 | 22.0 |
| 10:00 | kitchen | 22.0 | 22.0 |

Each row remains an individual observation. The `avg_room_temp` column is computed over the `kitchen` partition.

```mermaid
flowchart TD
    A["Time-series rows"] --> B["PARTITION BY: split by series"]
    B --> C["ORDER BY: sort within series"]
    C --> D["Frame: select related rows"]
    D --> E["AVG / SUM / COUNT ... OVER"]
    E --> F["Each row preserved + computed column"]
```

A window specification typically has three parts:

```sql
function(expression) OVER (
  PARTITION BY series_key
  ORDER BY time
  frame_clause
)
```

- `PARTITION BY` splits data into independent series—for instance, per host or device.
- `ORDER BY` determines row processing order within each series.
- `frame_clause` defines the set of rows the function may read when evaluating the current row.

InfluxDB 3 Core SQL is built on Apache Arrow DataFusion. Examples in this lesson use SQL window syntax supported by InfluxDB 3 Core documentation. <sup>[1], [2]</sup>

## 2. PARTITION BY, ORDER BY, and Result Ordering

### 2.1. PARTITION BY Keeps Series Independent

Suppose table `host_metrics` holds CPU metrics for multiple hosts. To compute a per-host moving average:

```sql
SELECT
  time,
  host,
  cpu_percent,
  AVG(cpu_percent) OVER (
    PARTITION BY host
    ORDER BY time
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
  ) AS cpu_avg_3_samples
FROM host_metrics
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY host, time;
```

`PARTITION BY host` creates one partition per host. Values from `app01` are never used in computing averages for `app02`. If data is also distinguished by site/device, include those dimensions in the partition:

```sql
PARTITION BY site, device
```

Include only series-identifying tags in the partition. Omitting `device` can mix distinct sensors together; adding unnecessary dimensions increases partition count and leaves fewer rows per partition.

### 2.2. ORDER BY Inside OVER Is Not the Final Query ORDER BY

`ORDER BY time` inside `OVER` governs the ordering used by the window function. `ORDER BY host, time` at the end of the query solely governs the order of rows returned to the client.

Without a trailing `ORDER BY` at the end of the query, do not assume the result set will arrive sorted by time merely because the window specification ordered the data.

### 2.3. Coincident Timestamps

If multiple rows in the same partition share an identical timestamp, decide whether they are simultaneous observations or require secondary ordering. With a `ROWS` frame, results depend on row position, so add a stable tie-breaker column to `ORDER BY` if the schema provides one (such as sequence/event ID). With a timestamp-based `RANGE` frame, rows sharing the same `ORDER BY` value are peers and fall inside the same time boundary together; `RANGE` with an offset strictly requires a single `ORDER BY` column.

## 3. What Is a Window Frame?

A partition defines the entire series; a frame defines **a subset of that partition** used to compute the value for each row. As the current row advances through time, the frame moves along with it.

Consider these rows:

| Row | time | value |
| ---: | --- | ---: |
| 1 | 10:00 | 10 |
| 2 | 10:01 | 20 |
| 3 | 10:02 | 30 |
| 4 | 10:03 | 40 |
| 5 | 10:04 | 50 |

At row 4:

- `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` reads rows 2, 3, and 4.
- `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` reads rows 1, 2, 3, and 4.
- `ROWS BETWEEN CURRENT ROW AND 1 FOLLOWING` reads rows 4 and 5.

### 3.1. Frame Boundaries

| Boundary | Meaning |
| --- | --- |
| `UNBOUNDED PRECEDING` | Starts at the first row of the partition |
| `n PRECEDING` | Starts or ends `n` frame units before the current row |
| `CURRENT ROW` | The current row or current peer group, depending on frame unit |
| `n FOLLOWING` | `n` frame units after the current row |
| `UNBOUNDED FOLLOWING` | Ends at the last row of the partition |

You can write:

```sql
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW
```

Offsets must be non-negative. Frame boundaries must follow logical order; for instance, a frame starting after the current row and ending before the current row is invalid.

### 3.2. Three Frame Units: ROWS, RANGE, and GROUPS

| Frame Unit | Stepping Unit | Use When |
| --- | --- | --- |
| `ROWS` | Row position | You want exactly N most recent observations |
| `RANGE` | Value range of the `ORDER BY` column | You want data within an actual time span |
| `GROUPS` | Peer groups sharing identical `ORDER BY` values | You want to step by groups of tied values |

### 3.3. ROWS: Counts Rows, Not Time

`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` takes up to three rows: two preceding rows plus the current row. If data arrives steadily every minute, that corresponds to three minutes of observations; if samples are missing or arrive irregularly, it is still just three rows.

Example:

```sql
AVG(temp) OVER (
  PARTITION BY room
  ORDER BY time
  ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
)
```

This frame fits a sample-based rolling average. It does not guarantee coverage of a fixed time span such as 15 minutes.

### 3.4. RANGE: Measures by Time Value

`RANGE` selects rows whose `ORDER BY` value lies within a span relative to the current row. For time-series data, intervals can be used:

```sql
AVG(temp) OVER (
  PARTITION BY room
  ORDER BY time
  RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW
)
```

The frame includes rows with timestamps from 15 minutes prior up to the current timestamp, inclusive of both bounds per frame semantics. Even when a sensor reports irregularly, every row is evaluated over an actual 15-minute duration, independent of sample count in that span.

When using `RANGE` with an offset, `ORDER BY` must have **exactly one column**. For an interval offset, that column must be `time` or a timestamp type. Do not write `ORDER BY host, time` in an offset `RANGE` frame; place `host` in `PARTITION BY` instead.

### 3.5. GROUPS: Counts Peer Groups

Rows sharing identical values across all `ORDER BY` columns form a peer group. `GROUPS 1 PRECEDING` includes the current peer group and the immediately preceding peer group. This frame unit is useful when data contains many rows with duplicate timestamps or meaningful group ties, though for standard rolling time series, `ROWS` and `RANGE` are usually more intuitive.

## 4. Sample-Based Moving Average: ROWS

Moving averages smooth short-term noise by averaging over a sliding frame. Every row keeps its raw value and gains a moving average column.

### 4.1. Average of the Last Three Observations

```sql
SELECT
  time,
  device,
  temperature_c,
  AVG(temperature_c) OVER (
    PARTITION BY device
    ORDER BY time
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
  ) AS temp_avg_3_samples
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY device, time;
```

Suppose a device records values `20, 22, 24, 23, 25`:

| Row | Raw Value | Frame | Average |
| ---: | ---: | --- | ---: |
| 1 | 20 | [20] | 20.00 |
| 2 | 22 | [20, 22] | 21.00 |
| 3 | 24 | [20, 22, 24] | 22.00 |
| 4 | 23 | [22, 24, 23] | 23.00 |
| 5 | 25 | [24, 23, 25] | 24.00 |

At the start of a partition, the frame does not yet have three rows, so `AVG` averages whatever rows exist. SQL does not synthesize dummy rows to pad sample counts.

### 4.2. Why Does 2 PRECEDING Produce a Three-Row Window?

The frame includes the current row. Therefore:

- `1 PRECEDING` + `CURRENT ROW` = up to 2 rows.
- `2 PRECEDING` + `CURRENT ROW` = up to 3 rows.
- `4 PRECEDING` + `CURRENT ROW` = up to 5 rows.

This is a common off-by-one mistake when sizing moving average windows.

### 4.3. Moving Averages Irregular in Time

If a sensor reports at `10:00`, `10:02`, and `10:30`, a three-row frame captures all three points despite uneven time spacing. If the requirement is the average over the last 15 minutes, use `RANGE` with an interval instead of `ROWS`.

## 5. Time-Based Moving Average: RANGE

For irregular series, the question is usually "average over the last 15 minutes" rather than "average of the last three rows". Use `RANGE BETWEEN INTERVAL ... PRECEDING AND CURRENT ROW`:

```sql
SELECT
  time,
  room,
  temp,
  AVG(temp) OVER (
    PARTITION BY room
    ORDER BY time
    RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW
  ) AS temp_avg_15m
FROM home
WHERE time >= now() - INTERVAL '2 hours'
ORDER BY room, time;
```

At each row, the frame includes observations for the same room within the preceding 15 minutes up to the current timestamp. If a sensor writes 2 samples in 15 minutes, `AVG` uses 2 samples; if it writes 15 samples, `AVG` uses 15 samples. This is an average over observed points in the time span, not a duration-weighted average.

### 5.1. Irregular Series Example

| time | temp |
| --- | ---: |
| 10:00 | 20 |
| 10:04 | 22 |
| 10:13 | 26 |
| 10:20 | 24 |

At `10:13`, the 15-minute frame contains `10:00`, `10:04`, and `10:13`:

\[
AVG = \frac{20+22+26}{3}=22.67
\]

At `10:20`, the frame starts at `10:05`, so `10:00` drops out; the frame contains `10:13` and `10:20`:

\[
AVG = \frac{26+24}{2}=25
\]

The `10:00` point no longer falls within the last 15 minutes as of `10:20`.

### 5.2. RANGE Does Not Synthesize Missing Timestamps

`RANGE` only selects existing rows based on `ORDER BY` values. It does not create buckets, insert rows for minutes without measurements, or fill nulls. If no row exists at `10:10`, the query will not generate a `10:10` row simply because the frame is 15 minutes wide.

When a fixed-cadence series is needed, generate a time grid or resample in a separate step before applying window functions. Do not confuse time-based moving averages with bucketing functions.

### 5.3. RANGE and Duplicate Timestamps

With `ORDER BY time`, rows sharing the same timestamp are peers. They all satisfy the `RANGE` boundary condition at that timestamp together. To keep devices separate, use `PARTITION BY device`; if a single device has multiple concurrent measurements, decide whether they belong in the same frame or should be distinguished via a different data model.

`RANGE` with an offset strictly requires one `ORDER BY` column. Do not add extra tie-breaking columns; if row-by-row deterministic ordering is required, consider `ROWS` with a deterministic sort order.

## 6. Cumulative Sum

A cumulative sum adds values from the start of the partition up to the current row. This computes running totals of requests, events, or data transferred over time.

### 6.1. Cumulative Sum per Host

```sql
SELECT
  time,
  host,
  request_delta,
  SUM(request_delta) OVER (
    PARTITION BY host
    ORDER BY time
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS requests_cumulative
FROM request_events
WHERE time >= now() - INTERVAL '1 day'
ORDER BY host, time;
```

The frame starts at the first row of the partition and ends at the current row. Each host accumulates independently:

| time | host | request_delta | requests_cumulative |
| --- | --- | ---: | ---: |
| 10:00 | app01 | 5 | 5 |
| 10:01 | app01 | 3 | 8 |
| 10:02 | app01 | 7 | 15 |
| 10:00 | app02 | 2 | 2 |
| 10:01 | app02 | 4 | 6 |

The sum for `app02` starts fresh at `2` because it is a separate partition.

### 6.2. Meaning of UNBOUNDED PRECEDING

`UNBOUNDED PRECEDING` anchors the frame start to the partition's first row. Pairing it with `CURRENT ROW` produces a running total:

```sql
SUM(value) OVER (
  PARTITION BY device
  ORDER BY time
  ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

Changing it to `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` returns only a three-row rolling sum, not a cumulative sum.

### 6.3. Cumulative Sums Reset by Partition and Query Range

The cumulative sum above starts from the first row **entering the partition after `WHERE`**. If the query reads only the last 24 hours, the sum begins at that window's start, not when the system was deployed.

To accumulate from the start of a shift, day, or month, load the corresponding history and define period-reset partitions. Include a period expression in `PARTITION BY` if the SQL engine supports it, or compute per interval via subqueries/CTEs.

### 6.4. Do Not Sum Counters That Are Already Cumulative

If `requests_total` is already a cumulative counter emitted by an application, running `SUM(requests_total) OVER (...)` adds repeated snapshots of the same counter, producing inflated nonsense. To get total new requests, compute deltas between snapshots (handling resets/wraps) first, then take a cumulative sum of the deltas.

Distinguish:

- `request_delta`: incremental requests in an interval; safe to accumulate.
- `requests_total`: current counter value; typically take the latest snapshot or compute differences between snapshots.

## 7. Combining Moving Averages and Cumulative Sums in One Query

A single query can evaluate multiple window functions over the same partition/order:

```sql
SELECT
  time,
  host,
  cpu_percent,
  AVG(cpu_percent) OVER (
    PARTITION BY host
    ORDER BY time
    RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW
  ) AS cpu_avg_15m,
  MAX(cpu_percent) OVER (
    PARTITION BY host
    ORDER BY time
    ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
  ) AS cpu_peak_last_5_samples,
  SUM(request_delta) OVER (
    PARTITION BY host
    ORDER BY time
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS requests_total_in_range
FROM host_metrics
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY host, time;
```

Each column defines its own frame:

- `cpu_avg_15m` is an average over a real time span.
- `cpu_peak_last_5_samples` is the peak across up to five most recent rows.
- `requests_total_in_range` is a running total from the start of the queried range.

No `GROUP BY` is needed to collapse timestamps. Original rows remain intact alongside the new calculated columns.

## 8. WHERE, Input History, and Edge Frames

SQL evaluates `WHERE` before computing window functions. This has a crucial consequence: if a query reads only the last hour, a 15-minute moving average at the first row cannot access points prior to that hour.

### 8.1. The Missing Lookback Problem

Suppose a dashboard wants to display `10:00–11:00`, while the moving average needs 15 minutes of history. If input begins exactly at `10:00`, the average at `10:00` uses only rows from `10:00` onward; the frame cannot see `09:45–09:59` because `WHERE` removed those rows.

### 8.2. Using a CTE to Read Lookback History Then Filter Output

```sql
WITH source_data AS (
  SELECT
    time,
    host,
    cpu_percent
  FROM host_metrics
  WHERE time >= now() - INTERVAL '75 minutes'
    AND time < now()
),
windowed AS (
  SELECT
    time,
    host,
    cpu_percent,
    AVG(cpu_percent) OVER (
      PARTITION BY host
      ORDER BY time
      RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW
    ) AS cpu_avg_15m
  FROM source_data
)
SELECT
  time,
  host,
  cpu_percent,
  cpu_avg_15m
FROM windowed
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY host, time;
```

The `source_data` CTE fetches an extra 15 minutes of data prior to the display boundary. The `windowed` CTE calculates averages over the extended input. Only the outermost query trims output to the one-hour display range. Thus, the earliest output row incorporates pre-window points into its frame.

For cumulative sums, extending input is even more vital: a running total is only accurate from the start of the history read by the query. If you need totals since the start of a day or shift, the input must cover back to that reset point.

## 9. NULLs and Incomplete Frames

### 9.1. How AVG and SUM Handle Nulls

SQL aggregates such as `AVG` and `SUM` ignore null values within a frame:

- `AVG(value)` averages non-null values.
- `SUM(value)` sums non-null values.
- `COUNT(value)` counts non-null values.
- `COUNT(*)` counts rows in the frame, including rows where `value` is null.

If a frame holds zero non-null values, `AVG`/`SUM` returns null; `COUNT(value)` returns `0`. Do not replace null with `0` before computing a moving average when zero is not an actual observation, as doing so inflates the denominator and artificially lowers the average.

### 9.2. Frames at the Start of a Partition

At the earliest rows, a frame may not yet reach full size:

- With `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`, the first row has one row, the second has two rows, and only from the third row onward does it reach up to three rows.
- With `RANGE INTERVAL '15 minutes' PRECEDING`, leading rows only use points available in the prior 15 minutes. Without earlier history in the partition, the frame is narrower than intended.

If a dashboard requires "only display moving average when at least 3 samples exist", add a sample-count check—for example, computing `COUNT(value) OVER (...)` over the same frame and showing the result only when the count meets the threshold. Never pad numbers to make a frame appear full.

### 9.3. CURRENT ROW, Peers, and Duplicate Timestamps

In `RANGE` and `GROUPS`, `CURRENT ROW` refers to the peer group sharing the same `ORDER BY` value. With `ORDER BY time`, rows having identical timestamps are treated as peers and enter the current frame together.

With `ROWS`, `CURRENT ROW` refers to a specific row position. If two rows share a timestamp in one partition, add a stable tie-breaker to `ORDER BY` so results do not depend on indeterminate ordering. For `RANGE` with an offset, `ORDER BY` allows only one column, so separate series using partition keys or deduplicate concurrent timestamps beforehand.

## 10. Frames with FOLLOWING and Future-Looking Windows

Frames do not have to look solely into the past. For example:

```sql
AVG(temp) OVER (
  PARTITION BY room
  ORDER BY time
  ROWS BETWEEN 2 PRECEDING AND 1 FOLLOWING
)
```

This frame uses two preceding rows, the current row, and one following row. It is useful for offline analysis, smoothing historical data, or quality checks after a complete time window has arrived.

However, `FOLLOWING` rows require future data relative to the current row. In real-time dashboards or alerts needing immediate response, calculations must wait for future rows or evaluate with incomplete frames. Therefore:

- Moving averages for real-time alerting normally end at `CURRENT ROW`.
- Use `FOLLOWING` for completed analytical reports or latency-tolerant batch tasks.
- Do not mistake a forward-looking frame for forecasting; it uses already-recorded observations occurring after the current row's timestamp.

## 11. Naming and Reusing Window Specifications

When multiple functions share the same partition and order, you can define a window alias with the `WINDOW` clause:

```sql
SELECT
  time,
  host,
  cpu_percent,
  AVG(cpu_percent) OVER recent_rows AS cpu_avg_5_samples,
  MAX(cpu_percent) OVER recent_rows AS cpu_max_5_samples
FROM host_metrics
WHERE time >= now() - INTERVAL '1 hour'
WINDOW recent_rows AS (
  PARTITION BY host
  ORDER BY time
  ROWS BETWEEN 4 PRECEDING AND CURRENT ROW
)
ORDER BY host, time;
```

`recent_rows` lets multiple expressions share one frame definition. Each row covers up to the five most recent observations. If another function needs a different frame, declare another window alias or write an inline `OVER` clause.

## 12. Computing Counter Deltas Before Accumulating

Some devices emit cumulative counter metrics such as `requests_total`. To calculate requests generated between readings, use `LAG()` to fetch the previous snapshot:

```sql
WITH readings AS (
  SELECT
    time,
    host,
    requests_total,
    LAG(requests_total) OVER (
      PARTITION BY host
      ORDER BY time
    ) AS previous_total
  FROM host_counter
  WHERE time >= now() - INTERVAL '24 hours'
)
SELECT
  time,
  host,
  requests_total,
  previous_total,
  CASE
    WHEN previous_total IS NULL THEN NULL
    WHEN requests_total >= previous_total
      THEN requests_total - previous_total
    ELSE NULL
  END AS request_delta
FROM readings
ORDER BY host, time;
```

This example returns null when the counter decreases, indicating a likely reset or wrap. Do not treat a counter decrease as a valid negative delta. Depending on the device, apply an explicit reset policy.

`WHERE time >= ...` runs before `LAG()`. Consequently, the first row in the range lacks a prior snapshot in the input, making `previous_total` null. To compute the delta for the very first displayed row, read at least one prior snapshot via a CTE, calculate `LAG` over the extended input, and filter the output in the outer query—the same lookback principle as moving averages.

Once verified `request_delta` values are produced, compute the cumulative sum:

```sql
WITH deltas AS (
  SELECT
    time,
    host,
    request_delta
  FROM request_deltas
)
SELECT
  time,
  host,
  request_delta,
  SUM(request_delta) OVER (
    PARTITION BY host
    ORDER BY time
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
  ) AS requests_since_range_start
FROM deltas
ORDER BY host, time;
```

These two steps can be combined via CTEs/subqueries in one query once the schema and reset rules are clear. The goal is to accumulate **increases**, not repeated counter snapshots.

## 13. Performance and Query Scope

Window functions require resolving partitions, sorting, and evaluating frames. At scale, per-partition sorting and the amount of history read can dominate query cost.

### 13.1. Bound the Time Range Before Evaluating Windows

Apply time predicates and selective tag filters to the input to reduce processed rows. When lookback is needed, extend the range by only the required frame width and trim the output in the outer query. Do not scan the entire retention window just to compute a 15-minute moving average.

### 13.2. Size Partitions Appropriately

- Partition by series-identifying tags such as host/device/site so independent series are not mixed.
- Avoid adding unneeded dimensions to the partition, as this spawns many tiny partitions.
- Never omit required dimensions just to reduce partition count; doing so merges distinct devices.

### 13.3. Choose the Right Frame

- Use `ROWS` for a fixed sample count; avoid interpreting sample cadence as fixed time duration when arrivals are irregular.
- Use `RANGE` for actual time duration; remember the single `ORDER BY` column rule with offsets.
- Use bounded frames for moving windows; use `UNBOUNDED PRECEDING` only when a running total from partition start is truly needed.
- Avoid `FOLLOWING` in real-time alerts unless waiting for future samples is acceptable.

### 13.4. Reuse Window Specifications

When several functions share the same partition, order, and frame, define an alias with `WINDOW` for readability and consistency across expressions. This is a clear consistency benefit; do not assume an alias automatically forces the engine to sort or compute only once.

Benchmark queries against representative workloads: host count, points per partition, range length, sampling frequency, and number of window expressions. Use profiling/metrics on your deployed InfluxDB version to verify actual cost.

## 14. Common Errors and Fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Moving average appears to mix hosts | Missing `host` in `PARTITION BY` | Partition by the exact host/device/site series keys |
| Three-minute average does not cover 3 minutes | Using `ROWS` on irregular data | Use `RANGE INTERVAL` when actual time duration is required |
| `RANGE` throws an `ORDER BY` error | More than one `ORDER BY` column or non-timestamp column with interval offset | Use a single `time` column; move dimensions into `PARTITION BY` |
| Leading moving average is low or lacks history | `WHERE` clipped lookback before the display boundary | Extend input in a CTE/subquery and filter output in the outer query |
| Cumulative sum starts at 0 on every run | Input covers only the current range | Read back to the required reset point or document range-scoped totals |
| Cumulative total is unexpectedly huge | Summing counter snapshots that are already cumulative | Compute snapshot deltas, handle resets, then accumulate |
| Results vary when timestamps collide | `ROWS` lacks a stable tie-breaker | Add a unique secondary sort column if the schema has one |
| Window output is not in the expected order | `ORDER BY` exists only inside `OVER` | Add a trailing `ORDER BY` to the outer query |
| Insufficient samples in leading moving averages | Frame has too few rows or lacks lookback | Check `COUNT` over the same frame and gate display |
| Alerts lag when using `FOLLOWING` | Frame waits for future rows | End frame at `CURRENT ROW` for causal evaluation |
| Missing rows are not synthesized | Window frames only evaluate over existing rows | Build a time grid or resample separately if full cadence is needed |
| Nulls skew averages | `AVG` ignores nulls, lowering actual sample count | Check `COUNT(value)` over the same frame; never replace nulls with zero |

## 15. Self-Check Questions and Answers

**Q1.** To average the three most recent observations including the current row, which frame should you use?  
**Answer:** `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`.

**Q2.** To average over the last 15 minutes on irregular data, which frame should you use?  
**Answer:** `RANGE BETWEEN INTERVAL '15 minutes' PRECEDING AND CURRENT ROW` with `ORDER BY time`.

**Q3.** Why can't `RANGE` with an interval offset have `ORDER BY host, time`?  
**Answer:** `RANGE` offsets require exactly one `ORDER BY` column; for intervals, that column must be `time`/timestamp. `host` belongs in `PARTITION BY`.

**Q4.** How many rows at most does `ROWS BETWEEN 4 PRECEDING AND CURRENT ROW` include?  
**Answer:** Five rows: four preceding rows plus the current row.

**Q5.** Which frame does a cumulative sum use?  
**Answer:** `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, paired with appropriate `PARTITION BY` and `ORDER BY`.

**Q6.** Why is a cumulative sum over one hour of data not the total since system startup?  
**Answer:** `WHERE` excludes rows older than one hour; the window only sees remaining input. You must read back to the reset point or required history.

**Q7.** How does a window function differ from a `GROUP BY` aggregate?  
**Answer:** Window functions preserve every row and append a computed column; `GROUP BY` aggregates collapse rows into per-group summaries.

**Q8.** Does `RANGE` automatically generate rows for timestamps lacking samples?  
**Answer:** No. It only selects existing rows falling within the `ORDER BY` value range.

**Q9.** Why is `SUM` on counter snapshots not a true cumulative sum?  
**Answer:** Each snapshot already contains prior totals; summing snapshots double-counts values. Compute deltas and handle resets first.

**Q10.** Is a frame with `1 FOLLOWING` suitable for immediate alerting?  
**Answer:** Usually not, because it must wait for a future row. Use frames ending at `CURRENT ROW` for real-time causal processing.

## 16. Window Query Design Checklist

- [ ] Identify what series each partition corresponds to: `host`, `device`, `site`, `room`.
- [ ] Use `PARTITION BY` so independent series are never mixed.
- [ ] Use `ORDER BY time` for chronological calculations, adding a tie-breaker when using `ROWS` with duplicate timestamps.
- [ ] Choose `ROWS` for fixed sample counts; choose `RANGE` for actual time durations.
- [ ] For `RANGE` interval offsets, use strictly one timestamp `ORDER BY` column.
- [ ] Write explicit frames, avoiding off-by-one counts since `CURRENT ROW` is included.
- [ ] Use `UNBOUNDED PRECEDING ... CURRENT ROW` for running totals.
- [ ] Fetch extra lookback via a CTE/subquery if leading output frames need history prior to the display window.
- [ ] Check null handling and sample counts within frames.
- [ ] Avoid `FOLLOWING` for real-time alerts unless added latency is acceptable.
- [ ] Never `SUM` counter snapshots; compute deltas and handle resets first.
- [ ] Add a trailing `ORDER BY` to guarantee output row ordering.
- [ ] Do not expect window frames to synthesize missing timestamps.

### Official References

1. [InfluxDB 3 Core — SQL window functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/window/): `OVER`, `PARTITION BY`, `ORDER BY`, frame clauses, `RANGE`/`ROWS`/`GROUPS`, frame boundaries, and moving average examples.
2. [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/): `SELECT`, `WITH`/CTE, `OVER`, and aggregate function syntax.
3. [InfluxDB 3 Core — Basic SQL query](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): SQL query model, time predicates, and result sets.
4. [Apache DataFusion — Window functions](https://datafusion.apache.org/user-guide/sql/window_functions.html): `OVER` syntax, frame units, and `RANGE` offset constraints.

**Key Takeaway:** Window functions preserve each row and compute over a frame within a partition. `ROWS` counts rows; `RANGE` measures value/time spans; `GROUPS` counts peer groups. Moving averages require frames suited to cadence, while cumulative sums use `UNBOUNDED PRECEDING ... CURRENT ROW`. Fetch sufficient lookback, partition series accurately, and never accumulate counter snapshots without computing deltas first.
