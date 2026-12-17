# Regular Sampling, Irregular Sampling, and Missing Time Intervals

> **Chapter:** Time-Series Foundations. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson explains how InfluxDB stores and queries time-series data for metrics, sensors, and events under regular sampling schedules, irregular sampling, or missing intervals. Emphasis is placed on distinguishing **no measurement** from **a zero value**, evaluating data quality before aggregation, choosing appropriate gap-filling techniques, and operating ingestion with Telegraf. Flux, InfluxQL, and SQL examples are explicitly scoped to product and version.

## 1. Objectives and Context

After this lesson, you should be able to:

1. Distinguish **periodic sampling**, **irregular sampling**, **event-driven generation**, and **missing intervals**.
2. Compute inter-timestamp spacing, expected cadence, schedule jitter, sample coverage, and latest record age (freshness).
3. Tell apart **missing records**, **missing/null field values**, **zero values**, **late-arriving data**, and **data purged by retention**.
4. Query raw and windowed data in InfluxDB **1.x (InfluxQL)**, **OSS 2.x (Flux)**, and **3 Core (SQL)**; understand when gap-filling produces estimated values.
5. Choose gap-handling strategies suited to temperatures, device states, counters, metrics, and events without distorting alerts or aggregate KPIs.
6. Use Telegraf to generate a periodic stream, intentionally interrupt collection, read back results, and design missing-data monitoring rules.

**Practical problem:** A temperature dashboard displays a flat line for 10 minutes. Did temperature remain constant, did the sensor stop sending, did the write API fail, or did the charting tool connect points across a gap? Without clarifying the **sampling schedule** and **gap semantics**, a smooth chart can mask an outage.

## 2. Three Ways Data Appears Over Time

### 2.1. Regular Sampling: Expected Schedule

A device sends one measurement every 10 seconds, ideally at:

~~~text
10:00:00  10:00:10  10:00:20  10:00:30  10:00:40  10:00:50  10:01:00
   ●         ●         ●         ●         ●         ●         ●
   |<----------- nominal interval Δ = 10 seconds ----------->|
~~~

With a regular schedule, two concepts matter:

- **Nominal sampling interval Δ:** e.g., 10 seconds/sample. **Frequency** f = 1/Δ, or 0.1 samples/second per sensor.
- **Schedule jitter:** in practice samples may arrive at 10:00:09 or 10:00:21 instead of exact 10:00:10 or 10:00:20. Slight jitter does not mean a sample was lost.

The schedule may be driven by the device clock, Telegraf's scheduler, or the application. Know **who generates the timestamp**. When the device actually measures differs from when an agent pushes data over the network.

### 2.2. Irregular Sampling: Variable Spacing

For instance, a sensor transmits only when the value changes significantly, or a source is polled adaptively:

~~~text
10:00:00  10:00:07      10:00:23                 10:00:52  10:01:03
   ●         ●             ●                        ●         ●
  7s           16s                        29s          11s
~~~

The series remains valid despite varying intervals of 7, 16, 29, and 11 seconds. **Never conclude data loss merely because samples are not 10 seconds apart**, unless the source contract requires a fixed cadence. Typical patterns:

| Collection Pattern | Typical Source | Can Expected Sample Count Be Estimated? |
| --- | --- | --- |
| Periodic, fixed clock | Telegraf CPU every 10s, temperature sensor every 1m | Yes, from cadence and valid active uptime. |
| Periodic with jitter | HTTP polling over network; device pushes after processing | Yes, with tolerance and slot assignment rules. |
| Change-driven | Sensor transmits only when temperature shifts ≥ 0.5 °C | Do not use fixed points/sec; use a separate heartbeat to check liveness. |
| Event-driven | Door opened, login failure, deployment | Zero events in an hour can be completely normal. |
| Adaptive sampling | Higher rate during anomalies, lower when steady | Coverage can only be computed against the recorded adaptive schedule. |

### 2.3. Gaps in a Scheduled Series

Suppose a sensor **must emit every 10 seconds** in **[10:00:00, 10:01:10)**, and actual data contains:

| Scheduled Slot (UTC) | Actual Data | Interpretation |
| --- | --- | --- |
| 10:00:00 | 25.0 °C | Received. |
| 10:00:10 | 25.2 °C | Received. |
| 10:00:20 | 25.1 °C | Received. |
| 10:00:30 | **No point** | Missing one expected slot. |
| 10:00:40 | **No point** | Missing another expected slot. |
| 10:00:50 | 25.6 °C | Received. |
| 10:01:00 | 25.7 °C | Received. |

~~~text
Expected slots: ●──●──●──●──●──●──●
Actual data:    ●──●──●────────●──●
                         ^ Two slots without measurements
~~~

In this **schedule-aligned** window, there are **7 expected slots**, **5 valid points**, and **2 missing points**; coverage = 5/7 ≈ **71.4%**. The gap between 10:00:20 and 10:00:50 is **30 seconds**, which corresponds to **two** missing slots (10:00:30 and 10:00:40), not "three lost points".

This example applies only when a 10-second periodic contract exists. These timestamps are illustrative; displayed UTC times do not necessarily reflect data in a learner's local InfluxDB instance.

## 3. How Does InfluxDB's Data Model Relate to Gaps?

A line protocol record looks like:

~~~text
environment,site=hn-01,sensor=th-07 temperature_c=25.1,battery_v=3.72 1704067200000000000
~~~

| Part | Role | Relation to Gaps |
| --- | --- | --- |
| **Measurement** `environment` | Metric group name; queried as a table in InfluxDB 3. | Gaps must be evaluated within the exact measurement/table. |
| **Tags** `site`, `sensor` | Source/group identifiers; commonly used for filtering. | Each sensor has its own schedule; never merge two sensors to mask one sensor's gap. |
| **Fields** `temperature_c`, `battery_v` | Measured values. | A timestamp may have `temperature_c` without `battery_v`; per-field coverage differs. |
| **Timestamp** trailing integer | Measurement instant; nanoseconds in this example. | Determines sample order and missing windows. Wrong precision can make points "vanish" from query ranges. |

**Line protocol does not use a null field value to represent "not measured".** If no point is written at an expected slot, the database has no built-in knowledge that a point should have existed. If only certain fields are sent while omitting `temperature_c`, queries for `temperature_c` have no value at that timestamp. In Flux, filter **_field == "temperature_c"** before counting so you do not also count `battery_v`; in InfluxDB 3 Core SQL, use **COUNT(temperature_c)** for actual temperature values rather than **COUNT(*)** for total rows.

A source stream is identified by measurement and appropriate tags. Each sensor needs its own sampling interval spec, enabled status, and maintenance windows. The **list of expected sensors** normally lives in external configuration or inventory: if a sensor has never written anything, no `GROUP BY` query can invent an unseen sensor name.

### 3.1. Three Clocks Commonly Confused

- **Event time:** when the sensor actually sampled (the point's timestamp in InfluxDB when sent accurately).
- **Ingest/receive time:** when the agent or server received/wrote the data; may lag event time by seconds or minutes.
- **Query/processing time:** when a dashboard or alert job reads the data.

For example, a point measured at **10:00:20** while the network is down until **10:00:58** succeeds on retry: at 10:00:40 the point is absent on dashboards; after 10:00:58, querying by **event time** reveals the point at 10:00:20. That was **late arrival**, not permanent loss. If the system stamps receipt time instead, it appears at 10:00:58 and distorts real ordering and cadence.

For critical data, track **last measurement time** and **last successful ingest/heartbeat time** separately via pipeline metrics or logs. Never infer ingest time from the record's timestamp when the source supplies measurement time.

## 4. Quantifying Sampling Cadence and Completeness

### 4.1. Gaps and Jitter

Sort **unique** timestamps for a given sensor/field in ascending order: t₁, t₂, …, tₙ. Let gᵢ = tᵢ − tᵢ₋₁ for i ≥ 2. Useful metrics:

- **Median gap:** captures typical spacing, less sensitive than the mean to a single prolonged outage.
- **p95/p99 gap:** captures the tail of abnormal spacing.
- **Schedule jitter:** difference between actual timestamp and expected slot time; distinct from ingestion lag.
- **Largest gap:** widest gap between two consecutive measurements; also check **start-of-window to first point** and **last point to end-of-window**.

For regular interval Δ and small jitter, a basic detection rule is:

~~~text
gap_alarm if (new_timestamp - previous_timestamp) > k × Δ
e.g. Δ = 10s, k = 2.5 => gaps > 25s require investigation.
~~~

This multiplier is an illustrative engineering threshold. Choose k based on jitter, allowed latency, batching, and connectivity. To estimate missing slots on a steady clock:

~~~text
missing_between ≈ max(0, round(gap / Δ) - 1)
~~~

This formula is **valid only** when measurements track a consistent clock, there is at most one sample per slot, cadence is fixed, and drift stays within tolerance. With spontaneous timestamps or high jitter, **assign each point to scheduled slots** using explicit rules rather than counting over-threshold gaps as exact missing counts.

### 4.2. Expected, Observed, and Coverage

For a **half-open** window [start, stop), fixed interval Δ, and grid-aligned start/stop:

~~~text
expected = (stop - start) / Δ
observed = count of slots having at least one valid value for the target field
missing  = expected - observed
coverage = observed / expected × 100%
~~~

If the window is not grid-aligned, enumerate expected timestamps within [start, stop) and count matches instead of dividing arbitrarily. **A point exactly at stop** belongs to the next window. At a 10-second cadence, an ideal aligned minute has **6** samples/sensor; a 5-minute window has **30** samples.

If two records land in the same slot, they must not push coverage above 100%. Deduplication/counting rules should count **distinct valid slots**, not raw write requests. In InfluxDB, re-writing the same measurement, tag set, and timestamp may merge/update fields depending on the engine; therefore, **COUNT of stored points does not measure network send attempts**.

Example 5-minute window quality summary:

| Metric | Value | Meaning |
| --- | --- | --- |
| Interval Δ | 10 seconds | Sensor contract. |
| Expected | 30 | 30 slots in a complete window. |
| Valid observed | 27 | 27 slots contain valid `temperature_c`. |
| Missing | 3 | 3 slots missing or invalid. |
| Coverage | 90% | Alert if SLA requires ≥ 95%. |
| Latest age | 42 seconds | Newest sample is 42s old at check time. |

For irregular sensors or events, **do not compute coverage as points per minute**. Instead use dedicated heartbeats/SLAs, event delivery success rates, or reconciliation against source sequence IDs/totals when available.

### 4.3. Freshness Differs from Coverage

- **Coverage** evaluates how many slots have data **across the entire window**.
- **Freshness** evaluates **the age of the latest sample** relative to now.
- **Post-grace completeness** evaluates how many slots are filled **after a grace period**, e.g., 60 seconds.

A sensor with 100% coverage over the prior 10 minutes that goes silent for the last 2 minutes has high historical coverage but poor freshness. An agent backfilling 10-minute-old data improves past coverage without proving the stream is **currently alive**.

In operations, monitor **last_seen_ingest**, **last_sample_event_time**, **p95 ingest lag**, and **coverage of closed windows**; the currently open window may naturally appear incomplete.

## 5. Why Can Irregular Sampling Bias Statistics?

### 5.1. Sample-Weighted Mean Is Not Time-Weighted Mean

Suppose a **power level setpoint** is logged on change, under the assumption that **it holds steady until the next update**:

| Event Time | `power_level` |
| --- | --- |
| 00:00 | 10 |
| 00:01 | 30 |
| 00:09 | 20 |
| 00:10 | End of window, not a new sample |

Taking the **unweighted sample mean** yields (10 + 30 + 20) / 3 = **20**. Yet level 30 persisted for **8 minutes**, while levels 10 and 20 lasted **1 minute** each:

~~~text
Time-weighted mean (assuming last-value-holds)
  = (10 × 1 min + 30 × 8 min + 20 × 1 min) / 10 min
  = 27
~~~

**27** is valid for a state signal that holds until changed, **only when that assumption holds**. If this were a temperature sensor offline from minute 1 to minute 9, there is no basis to claim temperature stayed at 30 °C for 8 minutes. In that case, both carry-forward (LOCF) and interpolation create false certainty.

Likewise, `AVG` over samples from a sensor that bursts during anomalies shifts toward the anomalous period; periodic and adaptive sampling cannot be mixed without weighting.

### 5.2. Statistics That Must Be Distinguished

| Operation | Question Answered | Risk Under Irregular Sampling or Gaps |
| --- | --- | --- |
| **COUNT** | How many valid measurements exist? | Cannot prove completeness without an expected schedule. |
| **Sample MEAN/AVG** | Average across received records? | Periods with denser sampling carry higher weight. |
| **Time-weighted mean** | Average state/level over elapsed duration? | Requires interpolation or hold assumptions; must bound max gap. |
| **MIN/MAX** | Smallest/largest **observed** bound? | True peaks/troughs during missing intervals go unrecorded. |
| **LAST** | What is the latest observed value? | Does not say whether that value is **still fresh/valid**. |
| **Counter rate** | Rate of counter increase over time? | Wide gaps coarsen resolution; counter resets must be handled per tool semantics. |
| **Percentile** | Quantile of observed samples? | Not automatically equivalent to time-weighted quantiles under variable cadence. |

**Aliasing:** overly sparse sampling misses fast oscillations (e.g., 20 Hz vibration sampled at 1 Hz). No gap-fill function can reconstruct unmeasured peaks. For periodic signals, pick sampling frequency based on signal bandwidth and measurement standards rather than dashboard pixel width.

## 6. Time Windows, Boundaries, and Downsampling

Windowed queries group raw points into buckets; for example, a 1-minute window **[10:02:00, 10:03:00)** includes timestamps from 10:02:00 up to **before** 10:03:00. Be consistent on:

- **Tumbling windows:** each point falls into one non-overlapping bucket, e.g., 1 minute.
- **Sliding/rolling windows:** overlapping windows, e.g., last 5 minutes evaluated every 1 minute; a point contributes to multiple windows.
- **Alignment/offset:** default windows often align to UTC epoch; "5-minute local time" requires explicit time zone and DST handling.
- **Result timestamp labels:** one engine labels by **window start**, another by **window end**. For instance, Flux **aggregateWindow()** defaults to `_stop` for aggregate `_time`; InfluxQL `GROUP BY time` and SQL `DATE_BIN` typically emit bucket start.

In distributed environments, use **UTC for event time** and local time zones at presentation/reporting; when business logic uses local "working days", specify boundaries and DST rules explicitly. Never directly compare window timestamps between Flux, InfluxQL, and SQL without aligning them to the same start/end convention.

For dashboards, alongside **mean_5m**, store or display **sample_count**, **expected_count**, **min**, **max**, and quality indicators. A window reporting **mean = 25.5 °C** from **1/30** samples does not carry the same confidence as **30/30** samples.

## 7. Five Different Situations Behind "No Data Visible"

| Observation | Possible Meaning | Verification |
| --- | --- | --- |
| **No rows in range** | Sensor did not measure/send, write failed, retention purged, wrong filter, or source never existed. | Check raw data, agent/write logs, auth, retention, tags, and time bounds. |
| **Row exists, target field missing** | Other fields were sent without `temperature_c` at that timestamp. | Inspect schema/field keys and raw payloads; count the target field specifically. |
| **NULL in aggregate table** | Window had no valid values or query generated empty buckets. | Check aggregate function and gap-fill settings. |
| **Zero value** | Either **truly measured as 0**, or filled as 0 by query/pipeline. | Trace raw field and fill policy; 0 °C is a valid reading, not missing data. |
| **Repeated old value** | Device holds state or chart/query uses carry-forward. | Inspect last raw timestamp and enforce a "stale after" threshold. |

**Late-arriving data** is a sixth situation: a point is initially absent and appears after backfill. Windowed rollups and alerts need a policy for updating when late data arrives. Also distinguish **stored rows** from **agent send attempts**: duplicate writes sharing the same identity can merge/update so row counts do not reflect network retries.

## 8. Choosing Gap-Handling Rules by Semantics

No single fill function suits every dataset. Start by answering: "Is a gap **unknown**, **guaranteed zero**, or **holding the previous value**?".

| Strategy | Use When | Avoid When |
| --- | --- | --- |
| **Keep gap/NULL and break lines** | Critical measurements where unknown intervals must remain visible. | Tabular output requires a dense grid without null support yet. |
| **Skip empty buckets** | Listing actual observed readings without fabricating values. | Detecting silent sensors or computing availability purely from row count. |
| **LOCF / carry forward** | Device state defined to persist until the next state event. | Temperature/voltage disconnected long-term; no age limit on carried values. |
| **Linear interpolation** | Smoothly varying signal, short gap bounded on both sides, approved model. | Long gaps, sudden spikes, open-ended edges, or safety-critical alerts. |
| **Fill 0** | Event counts in a bucket **verified to have been fully observed** with zero events. | Temperature, CPU, latency, revenue, or offline sensors. |
| **Model-based estimation** | Offline analysis tagged with uncertainty/estimated flags and error bounds. | Overwriting raw data, live ops alerts, or audits without marking inferred values. |

Example across three 1-minute buckets for a sensor:

| Bucket | Raw Samples | Observed Mean | Honest Presentation |
| --- | ---: | ---: | --- |
| 10:00 | 6 | 20.0 °C | `mean=20.0; count=6; quality=observed` |
| 10:01 | 0 | Undefined | `mean=NULL; count=0; quality=missing` |
| 10:02 | 5 | 23.0 °C | `mean=23.0; count=5; quality=partial` |

Interpolation might **display 21.5 °C** for bucket 10:01 from neighboring buckets, yet **21.5 is an estimate**, not a measured temperature. Store or expose an **is_estimated** flag, raw sample count, and distance to real points. For "over-threshold temperature" alerts, normally check real raw points and freshness separately; never use an interpolated line to declare a device safe.

**Time-bound gap filling:** e.g., fill only if the gap is ≤ 20 seconds and no offline flag is set; for gaps > 20 seconds, leave NULL. A last-value-hold should not live forever just because it was the sensor's final point.

## 9. InfluxDB 1.x — Detecting Gaps with InfluxQL

Assume InfluxDB **1.x** has database **iot**, measurement **environment**, field **temperature_c**, tag **sensor**, and valid incoming data. Query per-minute stats over the last hour:

~~~sql
SELECT
  MEAN("temperature_c") AS "mean_c",
  COUNT("temperature_c") AS "sample_count"
FROM "environment"
WHERE time >= now() - 1h
  AND time < now()
  AND "sensor" = 'th-07'
GROUP BY time(1m), "sensor"
fill(null)
~~~

This is **InfluxQL**, not standard SQL. **GROUP BY time(1m)** groups points into 1-minute buckets; **fill(null)** outputs NULL for missing buckets when the series has data in the range. Common modes:

- **fill(null)**: retains empty buckets with null values (default for this aggregate query).
- **fill(none)**: omits timestamps and rows for empty buckets.
- **fill(previous)**: carries forward the previous bucket's result, risking masking outages.
- **fill(linear)**: linearly interpolates between buckets that have values on both sides.
- **fill(0)**: inserts 0, which does **not** mean 0 was measured.

**Important limitation:** in InfluxQL 1.x, if **the entire query range has zero points**, `fill` may produce no buckets at all; `fill(previous)` does not look outside the query range, and `fill(linear)` requires populated buckets on both ends inside the range. Thus, a sensor that has never written a point **cannot** appear automatically in results. For full fleet monitoring, join against an active sensor inventory or independent heartbeat.

InfluxDB OSS 2.x also supports InfluxQL via its compatibility API with DBRP mappings, though examples here target **1.x**. Source: [InfluxDB 1.x – GROUP BY time and fill()](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/).

## 10. InfluxDB OSS 2.x — Flux: Raw, Count, and Empty Windows

Assume InfluxDB **OSS 2.x** with organization **training**, bucket **iot_raw**, measurement `environment`, and field `temperature_c`. Raw data:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.sensor == "th-07"
  )
  |> sort(columns: ["_time"])
~~~

Query **observed sample count** per minute:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.sensor == "th-07"
  )
  |> aggregateWindow(
    every: 1m,
    fn: count,
    createEmpty: true
  )
  |> yield(name: "samples_per_minute")
~~~

Query **sample mean**:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "environment" and
    r._field == "temperature_c" and
    r.sensor == "th-07"
  )
  |> aggregateWindow(
    every: 1m,
    fn: mean,
    createEmpty: false
  )
  |> yield(name: "observed_mean_1m")
~~~

**Easily misunderstood Flux details:**

1. **createEmpty: true** emits **empty tables** for empty windows when aggregating; do not assume every client/UI automatically renders a timestamped row with 0 for every bucket. **Selector** functions like `last` drop empty tables by design.
2. **createEmpty: false** omits empty tables; mean output includes only populated windows. That does not prove 100% coverage.
3. **fill(value: 0.0)** or **fill(usePrevious: true)** only replaces NULLs **within existing rows**; it **does not synthesize missing time buckets**. Never rely on `fill` to "prove" all samples were recovered.
4. In Flux, data is normally shaped by **_field/_value**; omitting the `_field` filter causes a point with both `temperature_c` and `battery_v` to be counted twice, corrupting coverage ratios.
5. **aggregateWindow** defaults to **_stop** as the output timestamp; align start/end labels before comparing with InfluxQL or SQL.

When you need a grid of **every minute of the day for every sensor**, generate the expected time-and-inventory grid, join query results on `(sensor, bucket_start)`, and explicitly distinguish NULL/no-data from verified `count=0`. Sources: [Flux aggregateWindow](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) and [OSS 2.x – fill null values](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/).

## 11. InfluxDB 3 Core — SQL: `DATE_BIN` and `DATE_BIN_GAPFILL`

In **InfluxDB 3 Core**, measurements are queried as tables. This product supports **SQL** and **InfluxQL**, **not Flux**. Suppose database **iot_raw** has table **environment** with columns `time`, `sensor`, and `temperature_c`.

### 11.1. Summarizing Populated Buckets Only

~~~sql
SELECT
  DATE_BIN(INTERVAL '1 minute', time) AS bucket_start,
  sensor,
  COUNT(temperature_c) AS sample_count,
  AVG(temperature_c) AS mean_c,
  MIN(temperature_c) AS min_c,
  MAX(temperature_c) AS max_c
FROM environment
WHERE time >= now() - INTERVAL '1 hour'
  AND time < now()
  AND sensor = 'th-07'
GROUP BY 1, sensor
ORDER BY bucket_start;
~~~

**DATE_BIN** maps timestamps to 1-minute bucket starts, but **does not generate rows for minutes without data**. **COUNT(temperature_c)** counts non-null temperature values in rows; do not assume it equals expected slot count. Compare against the sensor's sampling schedule for coverage.

### 11.2. Showing Missing Buckets and Marking Estimates Explicitly

**InfluxDB 3 Core** provides **DATE_BIN_GAPFILL**, which requires both lower and upper time bounds in `WHERE`. Example over a fixed range **[2026-12-07 08:00Z, 08:10Z)**: adjust these bounds to match data present in your database.

~~~sql
SELECT
  DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
  sensor,
  AVG(temperature_c) AS observed_mean_c
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T08:10:00Z'
  AND sensor = 'th-07'
GROUP BY 1, sensor
ORDER BY bucket_start;
~~~

**DATE_BIN_GAPFILL** generates empty buckets across the range with **NULL** aggregates, exposing missing intervals rather than hiding them. For interpolated display (only when semantically valid), 3 Core supports:

~~~sql
SELECT
  DATE_BIN_GAPFILL(INTERVAL '1 minute', time) AS bucket_start,
  sensor,
  INTERPOLATE(AVG(temperature_c)) AS estimated_mean_c
FROM environment
WHERE time >= '2026-12-07T08:00:00Z'
  AND time < '2026-12-07T08:10:00Z'
  AND sensor = 'th-07'
GROUP BY 1, sensor
ORDER BY bucket_start;
~~~

You can substitute **LOCF(AVG(temperature_c))** for **INTERPOLATE(AVG(...))** to carry forward the previous observation, though both produce **derived estimates** that should be labeled as estimated in reports. Never use filled results to calculate real sample counts or assert sensor liveness. Like other series-driven queries, gap-fill cannot replace an inventory source for detecting a sensor with **zero data altogether**.

InfluxDB 3 SQL uses **DATE_BIN/DATE_BIN_GAPFILL**; do not paste this SQL into InfluxDB 1.x. Sources: [InfluxDB 3 Core – SQL time/date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) and [Fill gaps in data](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/).

### 11.3. Cross-Version Syntax Comparison

| Goal | InfluxDB 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| 1-minute window | InfluxQL **GROUP BY time(1m)** | Flux **aggregateWindow(every: 1m, ...)** | SQL **DATE_BIN(INTERVAL '1 minute', time)** |
| Gap visibility | **fill(null/none/previous/linear)** | **createEmpty** for empty tables, **fill** only replaces existing NULLs | **DATE_BIN_GAPFILL**, **INTERPOLATE**, **LOCF** |
| Time filter | `WHERE time ...` | **range(start:, stop:)** | `WHERE time ...` |
| Field filter | Field key column | **r._field** | Field column |
| Source identity | Tags in `WHERE`/`GROUP BY` | Tags and group keys | Tag columns in `WHERE`/`GROUP BY` |
| Notes | `fill` emits no series if entire range is empty | Flux does not run on 3 Core | SQL gap-fill is a 3 Core capability, absent in InfluxQL 1.x |

## 12. Telegraf Lab: Creating a Real Gap and Measuring It

The lab below uses **InfluxDB OSS 2.x** with Flux; **3 Core** users should swap in the appropriate native output plugin and run the SQL queries from Section 11. The objective is understanding gap causes, **without needing to simulate server crashes**.

### Step 1. Lock In the Collection Contract

Suppose Telegraf collects total CPU on a host every **10 seconds**, sending to **bucket iot_raw**, org **training**, 2.x server at `http://localhost:8086`. Nominal cadence Δ = 10 seconds, though timestamps have jitter; sensors or hosts under maintenance must be excluded from expected uptime. Sample **telegraf.conf**:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true
  report_active = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "${INFLUX_TOKEN}"
  organization = "training"
  bucket = "iot_raw"
~~~

Export **INFLUX_TOKEN** before running the agent and ensure the token has write permission on the bucket. Never commit real tokens into documentation or git. Test the input:

~~~bash
telegraf --config telegraf.conf --test
telegraf --config telegraf.conf --once
~~~

**--test** prints metrics to stdout **without writing to outputs**; **--once** runs one collection cycle and flushes to outputs. Then run continuously with **telegraf --config telegraf.conf** as appropriate for your environment. Note that CPU metrics typically carry tag **cpu=cpu-total** when `totalcpu=true`.

### Step 2. Record the Baseline Cadence

Let the agent run for several minutes, then query **Flux OSS 2.x** for **usage_idle** counts per minute:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -20m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.cpu == "cpu-total"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: true)
  |> yield(name: "cpu_samples_per_minute")
~~~

In **full minutes**, expect roughly **6 samples/minute**. You may observe 5 or 7 if alignment is not UTC-bound, due to jitter, mid-minute startup, or late flushing. Verify counts against raw timestamps before labeling data as lost.

### Step 3. Create a Controlled Gap

Stop the Telegraf process for roughly **60–90 seconds** in your lab environment and restart it; note the exact stop and start times. This is an intentional collection pause. Query raw points:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -20m)
  |> filter(fn: (r) =>
    r._measurement == "cpu" and
    r._field == "usage_idle" and
    r.cpu == "cpu-total"
  )
  |> sort(columns: ["_time"])
  |> yield(name: "raw_cpu")
~~~

Inspect timestamps before and after the pause; matching the gap to the agent downtime confirms a collection outage. Upon restart, Telegraf **cannot necessarily reconstruct** CPU measurements that should have occurred while stopped; query-time gap filling only infers values rather than restoring real measurements.

### Step 4. Classify Results and Set Policy

Build a per-minute table: **observed_count**, **expected_count**, **coverage**, **max_gap**, **latest_age**, **reason**, **quality**. For empty minutes, keep `mean=NULL`; do not fill `CPU=0%` or carry forward old CPU when monitoring outage timing. Inspect one normal minute and one gap minute and explain the difference.

To switch to **InfluxDB 3 Core** with a Telegraf release supporting the native output (e.g., 1.38+), replace the output block with:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "iot_raw"
~~~

Keep the CPU input and switch to SQL **DATE_BIN** for counts and **DATE_BIN_GAPFILL** for gaps. In 3 Core, **database iot_raw** must exist and the token must have write rights. Verify products, plugins, and endpoints against your installed versions. **Do not run Flux against 3 Core**.

## 13. Alerting and Investigating Missing Intervals

Maintain **two** distinct rules instead of a single "smooth-looking line" workaround:

| Rule | Example Condition | Objective | How to Avoid False Positives |
| --- | --- | --- | --- |
| **No data / stale** | Periodic sensor Δ=10s sees no new point for > 40–60s | Detect dead agent/device or stalled pipeline | Grace period for jitter, maintenance suppression, late arrival allowance, ingest heartbeat check. |
| **Low coverage** | Closed 5-minute window past grace period has coverage < 95% | Detect intermittent sample drops even when recent points arrive | Align slots, count only valid fields, exclude sensor inactive windows. |

For **event-driven** streams without a mandatory cadence, do not raise a no-data alert solely because "no events arrived in 10 minutes". Use heartbeats to verify producer liveness, and reconcile event sequence IDs or expected event totals from the source if available.

When a gap appears, investigate in order:

1. **Source contract:** is the sensor supposed to be active, did its schedule change, or is maintenance underway?
2. **Event time:** is the device clock accurate in UTC; are there wrong precision, future, or stale timestamps?
3. **Collection:** is the Telegraf input emitting metrics regularly, or are there parse errors, type mismatches, or stopped plugins?
4. **Transport:** backlog/buffer saturation, retries, latency, network drops, batch overload, or pre-write drops?
5. **Write API:** endpoint, token, permissions, database/bucket, write errors, and ingest rate limits?
6. **Storage:** did retention purge points, or were there schema conflicts or identity collisions?
7. **Query/chart:** correct measurement, tags, fields, time range, time zone, window alignment, NULL/fill behavior, and query limits?

Document incidents using: sensor/host, UTC start–end, expected/observed slots, ingest lag, agent/server errors, dashboard/alert impact, backfilled vs. permanently lost points, remediation, and owner.

## 14. Applied Exercise and Evaluation Criteria

**Scenario:** A greenhouse monitoring system has **120 temperature sensors**, each sending **one point every 30 seconds**. A separate door-sensor set emits events only upon open/close. The system needs a 5-minute dashboard and alerts when temperature sensors stop reporting.

**Design requirements:**

1. Specify **temperature_c** as a field, **sensor_id/site** as tags, and **timestamp** as measurement time; distinguish event time from receive time.
2. Compute **expected point rate**: 120 / 30 = **4 points/second** system-wide, **345,600 points/day** if running 24 hours with one point per reading; **10 points per 5 minutes per sensor** on grid-aligned windows.
3. If a sensor has **8/10** valid slots in a window, calculate coverage = **80%**, and explain why the mean of 8 points can look plausible while not fully representing the 5-minute window.
4. Write **one raw query**, **one 5-minute count query**, and **one gap-visualization query** matching your chosen InfluxDB version; label InfluxQL/Flux/SQL clearly.
5. Decide when to preserve NULL, when LOCF or interpolation is permissible along with max gap bounds, and how estimates are flagged.
6. Define **sensor no-data** and **low coverage** alerts for temperature streams; explain why door sensors should **not** share the "missing 10 samples per 5 minutes" rule.
7. Test stopping the agent, inspect logs and before/after data, distinguish source vs. write-path vs. query gaps, and describe late-arrival handling.

**Passing criteria:** deliverables include an expected-vs-observed slot table, accurate coverage math, version-accurate queries, gap-filling rules that never falsify raw observations, and detection for completely silent sensors.

### Self-Check Questions

1. Two measurements have timestamps 10:00:00 and 10:00:30: are two 10-second samples missing? **Not necessarily**; you must know the source's nominal schedule and semantics.
2. Why must **0 °C** and "no temperature point" be distinct? Because 0 is a valid measurement, whereas no point means a missing observation.
3. If a window has no records in Flux, can **fill(value: 0.0)** guarantee all timestamps appear? **No**; Flux `fill` only replaces NULLs in existing rows and does not generate a time grid.
4. Why might a sensor with 100% coverage in the previous hour still need a no-data alert? Because it can stop transmitting immediately after the evaluated window closes.
5. When does **sample-weighted mean** differ from **time-weighted mean**? When inter-sample spacing is uneven and state-holding assumptions between readings alter weights.
6. Why is an expected sensor list from inventory necessary? Because a sensor that has never written any points cannot materialize out of existing groups in InfluxDB.
7. Why shouldn't **INTERPOLATE** or **LOCF** outputs be treated as proof of complete measurement? Because filled values are inferred from other samples, not original measurements.

## 15. Technical Documentation for Version Verification

Fill and window behaviors vary across products and releases; when implementing, consult documentation for your exact **InfluxDB 1.x, OSS 2.x, or 3 Core/Enterprise** version:

- [InfluxDB 1.x — GROUP BY time and fill()](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): null, none, previous, linear modes and empty-range limits.
- [Flux aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/): time windows, default `_stop` `timeSrc`, `createEmpty`, and empty-table behavior.
- [InfluxDB OSS 2.x — fill null values](https://docs.influxdata.com/influxdb/v2/query-data/flux/fill/): `fill` only modifies NULLs in existing rows.
- [InfluxDB 3 Core — SQL date_bin and date_bin_gapfill](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/): windowing and gap-fill syntax.
- [InfluxDB 3 Core — Fill gaps in data](https://docs.influxdata.com/influxdb3/core/query-data/sql/fill-gaps/): `interpolate`, `locf`, and required time-range bounds.
- [Telegraf — Troubleshooting](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): testing inputs and distinguishing `--test` vs. `--once`.

**Key takeaway:** a missing point is not zero; zero events is not necessarily an error; a smoothly connected chart line is not proof of real measurements. In InfluxDB, **sampling contract + raw data + per-window quality + late-arrival control** matter just as much as query syntax.