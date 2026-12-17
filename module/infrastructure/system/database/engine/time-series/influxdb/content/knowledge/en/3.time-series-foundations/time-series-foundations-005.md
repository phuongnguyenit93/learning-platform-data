# Closed, Open, and Half-Open Time Intervals `[start, end)`

> **Chapter:** Time-Series Foundations  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data in InfluxDB for metrics, sensors, and events; understanding tags, fields, timestamps, distinguishing versions and query languages, working with Telegraf, retention, and alerting.

## 1. Why Do Time Boundaries Matter?

A system storing 1,000 temperature measurements per minute will soon have to answer questions such as "What was the average temperature from 10:00 to 10:05?", "Fetch all data from yesterday", "Split the day into 5-minute windows for charting", or "Re-run part of the data without double-counting?". Every question must decide **whether points whose timestamp falls exactly on the start or end boundary are included**.

Time in a time-series database is a number line with finite resolution; the difference between `<` and `<=` occurs only at boundaries, yet it can skew sums, averages, event counts, and alerts. A consistent convention guarantees that consecutive data slices have **no gaps and no double-counting at boundaries**.

**Preferred convention in this lesson:**

```text
[start, end)  <=>  start <= timestamp < end
      ^                          ^
  include start              exclude end
```

With adjacent windows `[10:00, 10:05)` and `[10:05, 10:10)`, a sample occurring at **exactly 10:05:00** belongs to the second window, not the first.

After this lesson, you will be able to read all four interval types, write equivalent time queries in **InfluxQL 1.x, Flux 2.x, and InfluxDB 3 SQL**, distinguish a sample's timestamp from an aggregate result's time label, and avoid boundary bugs when batching, configuring retention, scheduling alerts, or converting time zones.

## 2. Four Interval Types: Closed, Open, and Half-Open

Let `a` be the start boundary and `b` be the end boundary, with `a < b`. Mathematically:

| Notation | Common Name | Condition for Timestamp `t` to Belong | Includes exact `a`? | Includes exact `b`? |
| --- | --- | --- | --- | --- |
| `[a, b]` | Closed | `a <= t <= b` | Yes | Yes |
| `(a, b)` | Open | `a < t < b` | No | No |
| `[a, b)` | Half-open: closed start, open end | `a <= t < b` | Yes | No |
| `(a, b]` | Half-open: open start, closed end | `a < t <= b` | No | Yes |

For instance, if `a = 10:00:00` and `b = 10:05:00`, a point at exactly `10:00:00` **only appears** in intervals starting with `[`; a point at exactly `10:05:00` **only appears** in intervals ending with `]`. An interior point such as `10:03:00` appears in all four.

**Quick check with a boundary table:**

| Timestamp | `[10:00, 10:05]` | `(10:00, 10:05)` | `[10:00, 10:05)` | `(10:00, 10:05]` |
| --- | --- | --- | --- | --- |
| `10:00:00` | ✓ | ✗ | ✓ | ✗ |
| `10:03:00` | ✓ | ✓ | ✓ | ✓ |
| `10:05:00` | ✓ | ✗ | ✗ | ✓ |

For the remainder of this lesson, **half-open inclusive-start, exclusive-end `[a, b)`** is the standard convention for partitioning timelines. That does **not** mean InfluxDB implicitly treats every query as half-open: you must check API docs or write explicit comparison operators.

### Edge Cases

- `[a, a)` is **empty** because no `t` satisfies both `t >= a` and `t < a`. Do not run a "zero-width interval" query and conclude the source dropped data.
- `[a, a]` mathematically contains **one instant** `a`; whether a point is returned depends on whether data exists with a timestamp exactly equal to `a`.
- For `b < a`, `[a, b)` contains no instants; applications should detect inverted inputs and return an error instead of silently swapping start and end.
- Although timestamps are stored discretely at second/millisecond/nanosecond resolution, avoid rewriting `t < b` as `t <= b - 1ms`: data may carry micro/nanosecond precision, causing trailing points to be missed.

## 3. Verification Dataset: Points Sitting Exactly on Boundaries

Suppose a sensor in room A at site `hn` records five readings. Each InfluxDB line protocol line contains measurement `environment`, tags `site=hn,room=A`, field `temperature_c`, and an epoch **nanosecond** timestamp:

```text
environment,site=hn,room=A temperature_c=20.0 1735689600000000000
environment,site=hn,room=A temperature_c=24.0 1735689840000000000
environment,site=hn,room=A temperature_c=26.0 1735689900000000000
environment,site=hn,room=A temperature_c=30.0 1735690140000000000
environment,site=hn,room=A temperature_c=35.0 1735690200000000000
```

These five timestamps correspond to `2025-01-01T00:00:00Z`, `00:04:00Z`, `00:05:00Z`, `00:09:00Z`, and `00:10:00Z`. The `Z` denotes UTC, not Vietnam time. The 2025 date here is **simulated data to illustrate operators**; when running live tests, use timestamps within your active retention policy.

| Point | UTC Timestamp | `temperature_c` | `[00:00, 00:05)` | `[00:05, 00:10)` | `[00:10, 00:15)` |
| --- | --- | ---: | :---: | :---: | :---: |
| P1 | `00:00:00` | 20.0 | ✓ | | |
| P2 | `00:04:00` | 24.0 | ✓ | | |
| P3 | `00:05:00` | 26.0 | | ✓ | |
| P4 | `00:09:00` | 30.0 | | ✓ | |
| P5 | `00:10:00` | 35.0 | | | ✓ |

From this table:

- Querying `[00:00, 00:10)` returns **P1, P2, P3, P4**; it excludes P5.
- Querying `[00:00, 00:10]` (closed at both ends) returns **all five points**, including P5.
- The mean of `[00:00, 00:05)` is `(20 + 24) / 2 = 22.0°C`.
- The mean of `[00:05, 00:10)` is `(26 + 30) / 2 = 28.0°C`; **P5 = 35.0°C** contributes to the next window, if queried.

```mermaid
flowchart LR
    A["00:00 P1=20"] --> B["00:04 P2=24"]
    B --> C["00:05 P3=26"]
    C --> D["00:09 P4=30"]
    D --> E["00:10 P5=35"]
```

*In the timeline diagram, the boundary between windows is 00:05; the `[` of the new window keeps P3, while the `)` of the old window excludes P3. Spacing is not drawn to minute scale.*

## 4. Why Does `[start, end)` Fit Time Series?

### 4.1. Joining Consecutive Intervals Without Overlap or Gaps

For three instants `a < b < c`:

```text
Interval A: [a, b)
Interval B:       [b, c)
Union:      [a,       c)
Intersection: empty
```

A sample at exactly `b` is excluded from A and included in B. This property is essential when partitioning data into **5 minutes, 1 hour, 1 day**, or feeding each query slice into a processing batch. If both intervals were closed `[a, b]` and `[b, c]`, timestamp `b` would be counted **twice** when merging results, skewing `COUNT` and sums.

The interval width (elapsed duration) is `b - a`. For `[00:00, 00:05)`, the length is **5 minutes**; there is no need for "23:59:59.999999999" or a synthetic end timestamp to represent a full day.

### 4.2. Cursor and Batch Processing Practice

A pipeline processing data in chunks can use:

```text
cursor = 2025-01-01T00:00:00Z
batch_1 = [00:00, 00:05)  → persist results and checkpoint 00:05
batch_2 = [00:05, 00:10)  → persist results and checkpoint 00:10
batch_3 = [00:10, 00:15)  → ...
```

If batch 2 restarts, simply re-query `[00:05, 00:10)`. Updating the checkpoint after successful processing avoids **query-boundary duplicates**. However, retries can still reprocess an **entire batch**: the destination sink must enforce appropriate idempotency/deduplication. Especially with late-arriving data (old event time, newer ingest time), a pure event-time cursor can miss late points; you need **allowed lateness/watermarks**, controlled overlapping queries, and output deduplication.

### 4.3. Why Not Use `end - 1 unit`?

Replacing `< end` with `<= end - epsilon` is error-prone. If you pick `epsilon = 1ms` while a source emits nanoseconds, a point at `00:04:59.999500000Z` belongs in `[00:00,00:05)` yet gets dropped by `<= 00:04:59.999Z`. Precision can also change when upgrading SDKs or hardware. Writing `time < end` works consistently across all comparable precisions.

## 5. InfluxDB 1.x OSS: InfluxQL with Explicit Time Operators

InfluxDB 1.x OSS uses **databases and retention policies**, typically queried with **InfluxQL**. Suppose you wrote the five points into database `building`, measurement `environment`. Select room A within `[00:00,00:10)`:

```sql
SELECT "temperature_c"
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:10:00Z'
  AND "site" = 'hn'
  AND "room" = 'A'
ORDER BY time ASC
```

Expected output is **four points** with values `20.0, 24.0, 26.0, 30.0`. Although InfluxQL **does** support `<`, `<=`, `>`, and `>=` on timestamps, half-open semantics here come from **deliberately writing `>=` and `<`**.

To group into two 5-minute windows:

```sql
SELECT MEAN("temperature_c") AS "avg_temperature_c"
FROM "environment"
WHERE time >= '2025-01-01T00:00:00Z'
  AND time <  '2025-01-01T00:10:00Z'
  AND "site" = 'hn'
  AND "room" = 'A'
GROUP BY time(5m) fill(none)
```

With the sample data and 5-minute windows aligned to UTC minute boundaries, the resulting means are **22.0** for `[00:00,00:05)` and **28.0** for `[00:05,00:10)`. InfluxQL `GROUP BY time(5m)` normally assigns the **window start** timestamp to each output row. `fill(none)` omits empty windows.

**Common mistake:** writing `time <= '2025-01-01T00:10:00Z'` when specifying a "10-minute end" captures P5 at 00:10 as well; the overall mean becomes `(20+24+26+30+35)/5=27°C` instead of `(20+24+26+30)/4=25°C`. Clarify whether the requirement means "through 00:10:00" or "up to just before 00:10:00" before picking operators.

## 6. InfluxDB 2.x OSS: Flux `range()` Already Has Half-Open Semantics

InfluxDB 2.x OSS typically uses **Flux** to query buckets; `range(start: ..., stop: ...)` is defined as **inclusive start, exclusive stop**. Assume bucket `building` contains the same five points:

```flux
from(bucket: "building")
  |> range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-01T00:10:00Z
  )
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r.site == "hn" and r.room == "A")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> keep(columns: ["_time", "_value"])
```

The output contains four values: `20.0, 24.0, 26.0, 30.0`. The point at `stop = 00:10:00` is **excluded**. Unlike InfluxQL, Flux represents field names in `_field` and values in `_value`.

To produce two windowed aggregates:

```flux
from(bucket: "building")
  |> range(
    start: 2025-01-01T00:00:00Z,
    stop: 2025-01-01T00:10:00Z
  )
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r.site == "hn" and r.room == "A")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

Flux `aggregateWindow()` defaults to `timeSrc: "_stop"` when setting `_time` on aggregated rows, meaning **the timestamp label is the end of the window**, while points are selected using `[start,stop)`. Consequently, you see:

| Window Containing Points | Points Included | Mean | Default Flux `_time` Label |
| --- | --- | ---: | --- |
| `[00:00, 00:05)` | P1, P2 | 22.0 | `00:05:00Z` |
| `[00:05, 00:10)` | P3, P4 | 28.0 | `00:10:00Z` |

**Do not confuse the `00:10` label with P5 at 00:10 being included in the calculation.** An aggregate point's label and a raw point's timestamp are two separate concepts. To label rows by window start instead, configure `timeSrc: "_start"` in `aggregateWindow()` and verify how charts render result timestamps. `createEmpty: false` omits windows with zero data.

## 7. InfluxDB 3 Core: SQL and InfluxQL, No Flux

InfluxDB 3 Core stores data in **databases** and exposes line protocol measurements as **tables**. The engine supports **SQL or InfluxQL**, not Flux. With database `building` and table `environment`, this SQL performs the same `[00:00,00:10)` selection:

```sql
SELECT time, temperature_c
FROM environment
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:10:00Z'
  AND site = 'hn'
  AND room = 'A'
ORDER BY time ASC;
```

The output is still **P1–P4**, without P5. The `time` column holds timestamps and `temperature_c` is a value column, unlike Flux's `_field`/`_value` layout. SQL can also express closed bounds via `BETWEEN start AND end` (equivalent to `>= start AND <= end` for non-NULL timestamps), but **do not use `BETWEEN` when consecutive intervals must not share boundaries**.

Aggregating into 5-minute windows:

```sql
SELECT
  DATE_BIN(INTERVAL '5 minutes', time) AS window_start,
  AVG(temperature_c) AS mean_temperature_c,
  COUNT(*) AS sample_count
FROM environment
WHERE time >= TIMESTAMP '2025-01-01T00:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T00:10:00Z'
  AND site = 'hn'
  AND room = 'A'
GROUP BY 1
ORDER BY window_start;
```

`DATE_BIN(INTERVAL '5 minutes', time)` assigns each point to the **start** of its 5-minute bucket (anchored by default to the Unix epoch). In this example, the output is:

| `window_start` | `mean_temperature_c` | `sample_count` |
| --- | ---: | ---: |
| `2025-01-01T00:00:00Z` | 22.0 | 2 |
| `2025-01-01T00:05:00Z` | 28.0 | 2 |

To run the same query in **InfluxQL supported by InfluxDB 3 Core**, use `time >= ... AND time < ...` predicates similar to InfluxDB 1.x, executed against InfluxDB 3's InfluxQL endpoint/mode. Do not assume arbitrary SQL syntax runs in InfluxQL or vice versa.

### Comparing Boundaries and Labeling Across Three Versions

| Platform | How to Specify `[start,end)` | 5-Minute Window Function | Typical Output Timestamp Label |
| --- | --- | --- | --- |
| InfluxDB 1.x, InfluxQL | `WHERE time >= start AND time < end` | `GROUP BY time(5m)` | **Start** of window |
| InfluxDB 2.x, Flux | `range(start: start, stop: end)` | `aggregateWindow(every: 5m, fn: mean)` | **End** of window by default |
| InfluxDB 3 Core, SQL | `WHERE time >= start AND time < end` | `DATE_BIN(INTERVAL '5 minutes', time)` | **Start** of window |

All three mean calculations yield **22, 28** given identical data and bounds. If a chart appears "shifted" by 5 minutes after switching from SQL/InfluxQL to Flux, check the **window label** before assuming measurements were written with wrong timestamps.

## 8. Relative Ranges: Last 15 Minutes and `now()`

In alerting and dashboards, users often request "the last 15 minutes" instead of fixed dates. The logical form remains `[now - 15 minutes, now)`, where `now` is evaluated at **query execution time**.

**InfluxQL (InfluxDB 1.x):**

```sql
SELECT MEAN("temperature_c")
FROM "environment"
WHERE time >= now() - 15m
  AND time <  now()
  AND "site" = 'hn'
GROUP BY time(1m), "room" fill(none)
```

**Flux (InfluxDB 2.x OSS):**

```flux
from(bucket: "building")
  |> range(start: -15m)
  |> filter(fn: (r) => r._measurement == "environment")
  |> filter(fn: (r) => r._field == "temperature_c" and r.site == "hn")
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

When `stop` is omitted, Flux `range()` uses `now()` as the exclusive upper bound. This queries a **sliding 15 minutes**, unlike "15 whole clock minutes". If executed at `10:07:25`, the range starts around `09:52:25`, so the first and last 1-minute buckets can be **partial windows with fewer samples**.

**SQL (InfluxDB 3 Core):**

```sql
SELECT room, AVG(temperature_c) AS mean_temperature_c
FROM environment
WHERE time >= NOW() - INTERVAL '15 minutes'
  AND time <  NOW()
  AND site = 'hn'
GROUP BY room;
```

For live-refreshing dashboards, each query evaluates a fresh interval; slight differences between consecutive refreshes are expected. For **reconciliation, paginated exports, replays, or multiple queries that must align exactly**, compute `start` and `end` **once** in the orchestrator and pass those fixed bounds into every query instead of letting each query evaluate `now()` independently.

### Clocks, Delivery Latency, and "Now"

A sensor may measure at 10:04:59 while Telegraf only transmits at 10:05:02. If the point's timestamp is **event time** 10:04:59, it belongs to `[10:00,10:05)`, even though the server receives it after 10:05. If the collector assigns **ingest time** 10:05:02, the point lands in `[10:05,10:10)`. The two approaches serve different goals: analyzing physical processes requires measurement time, whereas monitoring ingest latency requires receive time; store extra metadata if both are needed.

Latency also affects alerts: "no points received in 3 minutes" typically measures **received data freshness**; "sensor produced no observations in 3 minutes" requires checking **event timestamps** and clock sync. Late data can alter the mean of a historical window; dashboards need an update and late-arrival strategy.

## 9. Time Zones, Calendar Days, and the `23:59:59` Bug

InfluxDB represents instants on the UTC axis; when users say "January 1 in Vietnam", that refers to **a calendar day in `Asia/Ho_Chi_Minh`**. A local day starts at 00:00 UTC+07 and ends just before 00:00 UTC+07 the following day.

Interval for **2025-01-01 in Vietnam**:

```text
Vietnam time:
[2025-01-01T00:00:00+07:00, 2025-01-02T00:00:00+07:00)

Converted to UTC for querying:
[2024-12-31T17:00:00Z,      2025-01-01T17:00:00Z)
```

InfluxDB 3 SQL example:

```sql
SELECT COUNT(*) AS samples
FROM environment
WHERE time >= TIMESTAMP '2024-12-31T17:00:00Z'
  AND time <  TIMESTAMP '2025-01-01T17:00:00Z'
  AND site = 'hn';
```

Mistakenly querying `[2025-01-01T00:00:00Z,2025-01-02T00:00:00Z)` fetches the **UTC day**, shifted 7 hours from the Vietnamese calendar day. Never use `23:59:59` as end-of-day because measurements at `23:59:59.123` or `23:59:59.999999999` will be dropped. Always use **00:00 of the next day, exclusive**.

In time zones observing Daylight Saving Time (DST), a local day can last **23 or 25 hours**. When building **calendar-day** ranges, resolve both 00:00 instants in the real IANA time zone (e.g., `America/New_York`) and convert each to UTC. Do not assume adding `24h` works for every local day worldwide. Vietnam currently has no DST, so Vietnamese days are normally 24 hours.

### Timestamps with Different Precisions

Line protocol timestamps can be sent at second, millisecond, microsecond, or nanosecond precision with the matching `precision` setting. `1735689600` **in seconds** and `1735689600000000000` **in nanoseconds** denote the same instant `2025-01-01T00:00:00Z` when parsed with the right precision. Never add `1` to an epoch integer without knowing its unit. The `start <= t < end` semantics do not change with precision; **input units and comparison precision** determine whether boundary points match properly.

## 10. Aggregation Windows, Retention, and Alerts: Boundary Effects

### 10.1. Complete Windows vs. Partial Windows

A fixed aggregation schedule might run `[10:00,10:05)`, `[10:05,10:10)`, `[10:10,10:15)`. If a query asks for `[10:03,10:08)` and runs `DATE_BIN(5m, time)`, the 10:00 and 10:05 rows aggregate only **the subset within the query range**, not a full 5 minutes; comparing them against complete windows distorts metrics.

When computing averages for **SLAs, reports, or alerts**, choose explicitly:

- Output only **completed windows** relative to the observation time.
- Or allow partial windows while labeling them and checking sample counts with `COUNT`, avoiding blind comparison with full windows.
- For irregularly sampled data, the mean of **samples** is not automatically the **time-weighted mean**. For instance, if a sensor reports more frequently during faults, the sample mean becomes skewed; choose aggregation math suited to the goal.

### 10.2. Retention Is Not a Query Boundary Operator

In **InfluxDB 1.x**, retention is configured via **retention policy**; in **2.x OSS**, via **bucket retention**; in **3 Core**, via **database retention**. Once old points are gone, even an exact boundary query cannot retrieve them. In 2.x TSM, shard deletion runs periodically, so retention cutoff is not equivalent to an instantaneous query filter. In 3 Core, query-time expiration filtering and physical compaction/deletion operate as separate layers.

Specifically, `[start,end)` is a **query filter condition**; retention is a **data lifecycle policy**; and a dashboard's time picker is a **display range**. These three boundaries can differ completely.

### 10.3. Queries for Alerting

Suppose a rule says "every 5 minutes, alert if Room A's mean temperature exceeds 30°C". If evaluated on a fixed schedule at 10:10, the consistent choice is `[10:05,10:10)`. A point at exactly 10:10 is evaluated on the next run; the rule never double-counts across runs. For a real-time "in the last 5 minutes" rule, `[now()-5m,now())` slides with evaluation time; if you want aligned whole-minute windows, quantize `now()` to your chosen boundary.

An empty interval should be classified explicitly as **no data**, not inferred as `0`. Having no points in `[10:05,10:10)` could mean network loss, delayed Telegraf flushing, unsent buffers, timezone bugs, or retention expiration—not necessarily 0°C. In 2.x OSS, checks and notification rules evaluate query results; in other versions, alerting depends on the chosen engine or integration.

## 11. Common Mistakes and How to Check

| Situation | Root Cause | Fix / Check |
| --- | --- | --- |
| Adjacent pages duplicate a point right on the page split | Both queries used `<= end` and `>= next_start` with `end=next_start` | Switch to `[start,end)` across all batches |
| Point at exact 00:05 "disappears" from earlier window | Expected behavior of `[00:00,00:05)` | Verify it appears in `[00:05,00:10)` |
| Flux chart shows aggregate point labeled 00:10 | `aggregateWindow` defaults to labeling the **end** of the window | Check `timeSrc: "_stop"`; the label does not mean P5 was included |
| Jan 1 query is shifted by 7 hours | Mixing UTC day with Vietnam day | Convert both local day boundaries to UTC separately |
| Missed milliseconds/nanoseconds at end of day | `end <= 23:59:59` or subtracting 1ms | Use `< 00:00` of the next day |
| 5-minute mean lacks samples | Partial window, late data, irregular emitter | Check count, event time, and window completion time |
| Empty result despite correct operators | Data expired by retention or not yet ingested | Check ingestion, bucket/database, retention, and clocks |
| Retries still produce duplicate reports | Reprocessing entire batch or late arrivals, not boundary overlap | Checkpoint after commit and enforce idempotency/dedup |

## 12. Practice Exercises with Answers

Given six events in Room A, timestamps in UTC:

```text
09:59:59.999Z  E0
10:00:00.000Z  E1
10:04:59.999Z  E2
10:05:00.000Z  E3
10:09:59.999Z  E4
10:10:00.000Z  E5
```

**Question 1.** Which events does `[10:00,10:05)` select?  
**Answer:** E1, E2. E0 is before start; E3 sits exactly on end and is excluded.

**Question 2.** What does `[10:05,10:10)` select? If both results are combined, are there duplicates?  
**Answer:** E3, E4. The union of both intervals is E1, E2, E3, E4—**no duplicates and no gaps** between 10:00 and 10:10.

**Question 3.** A script uses SQL `BETWEEN '10:00' AND '10:05'` followed by `BETWEEN '10:05' AND '10:10'`. What happens?  
**Answer:** E3 is included in **both** intervals because `BETWEEN` is inclusive on both ends. Switch to `>= start AND < end`.

**Question 4.** Flux query `range(start: 10:00, stop: 10:10)` followed by `aggregateWindow(every: 5m, fn: count)` outputs a row with `_time=10:10`. Was E5 at 10:10 counted?  
**Answer:** No. That is typically the **end label** of window `[10:05,10:10)`, which excludes E5.

**Question 5.** You need to export one day of Vietnam data starting at `2025-01-01T00:00:00+07:00`. What is the exclusive UTC end bound?  
**Answer:** `2025-01-01T17:00:00Z` (00:00 on **01/02** in Vietnam). The inclusive UTC start bound is `2024-12-31T17:00:00Z`.

**Question 6.** A pipeline finishes `[00:00,00:05)` and advances its cursor to 00:05, but a point with event time 00:04:59 arrives late afterward. Is half-open bounding alone enough to guarantee no points are lost?  
**Answer:** No. Half-open intervals prevent **boundary duplicates**; you also need a **lateness/watermark** policy, controlled overlap/reprocessing, and idempotency to capture late points.

## 13. Rules to Bring into Production Systems

1. Standardize pipelines, APIs, and queries on `[start,end)`; document clearly that `start` is inclusive and `end` is exclusive.
2. Use `time >= start AND time < end` in InfluxQL/SQL; use `range(start:, stop:)` in Flux (inclusive start, exclusive stop).
3. Use fixed UTC bounds for reproducible tasks; resolve local timezone boundaries before converting to UTC for calendar-day reports.
4. When reading aggregated outputs, check **window labeling**, alignment, sample count, and the difference between sample mean and boundary values.
5. Monitor ingestion lag, retention, and missing-data states separately. Accurate boundary conventions alone do not solve clock skew or late arrivals.

### Official Documentation by Version

- [InfluxDB OSS 1.x — Explore data using InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): time comparison operators, RFC3339 timestamps, and `GROUP BY time()`.
- [InfluxDB OSS 2.x — Query data](https://docs.influxdata.com/influxdb/v2/get-started/query/): `range()` with inclusive start and exclusive stop.
- [Flux — aggregateWindow()](https://docs.influxdata.com/influxdb/v2/reference/flux/stdlib/built-in/transformations/aggregates/aggregatewindow/): window partitioning, `timeSrc`, `timeDst`, `createEmpty`.
- [InfluxDB 3 Core — Basic SQL queries](https://docs.influxdata.com/influxdb3/core/query-data/sql/basic-query/): absolute and relative time ranges in SQL.
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): `DATE_BIN` and window origins.
- [InfluxDB 3 Core — InfluxQL WHERE](https://docs.influxdata.com/influxdb3/core/reference/influxql/where/): `>=`, `<` operators and time-range syntax.
- [InfluxDB 2 OSS — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/): bucket retention and shard deletion schedules.