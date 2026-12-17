# Units of Measurement, Sampling Intervals, and Their Impact on Result Meaning

> **Chapter:** Time-Series Foundations. **Scope:** time-series systems with **InfluxDB**, sensors, metrics, and events. Hands-on examples use **InfluxDB OSS 2.x**, line protocol syntax, CLI `influx` 2.x, **Telegraf**, and **Flux**. Concepts of units, sampling cadence, and statistical meaning apply across InfluxDB generations; query syntax differs by generation.

A chart displaying "average temperature 35" is not enough to make a decision. **Is 35 in °C or °F?** Is that value the average of **four records**, a **time-weighted** average, or an average **across devices**? Did the sensor sample every 10 seconds or every 10 minutes? Was there a 30-minute signal outage? Every one of these alters the meaning of the result, even when the query runs cleanly.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **quantity, unit, sensor resolution, measurement accuracy, and timestamp precision**.
2. Distinguish **device measurement interval, collection interval, flush interval, aggregation window**, and chart display resolution.
3. Choose suitable calculations for **gauges**, **counters**, **events**, and **rates**, stating output units explicitly.
4. Explain why sparse sampling misses peaks, missing data introduces bias, and sample-weighted averages differ from time-weighted averages.
5. Practice writing points with clear units/timestamps and querying `mean`, `max`, `count`, `derivative`, and sample spacing using **Flux on InfluxDB 2.x**.
6. Establish sampling, retention, and alerting standards aligned with monitoring needs without misinterpreting data.

## 2. Four Layers of Meaning Behind a Value

In a measurement system, distinguish:

| Layer | Question | Temperature Example |
|---|---|---|
| **Quantity** | What is being measured? | Room air temperature |
| **Unit** | In what unit is the value expressed? | `°C` |
| **Measurement method** | Instantaneous sample, 10-second mean, or 10-second peak? | Temperature at sensor read time |
| **Timing/frequency** | When does it apply and how far apart are samples? | Every 10 seconds, stamped with device measurement time |

For example, `temperature_c=30.0` is only fully meaningful when you know the device reports **30.0°C** as an instantaneous reading rather than a 5-minute filtered average. A statistic can be arithmetically exact yet **wrong for the domain** without these four layers.

### 2.1 Units in the InfluxDB Schema

In InfluxDB OSS 2.x, **numeric fields carry no physical unit metadata**. `28.4` is just a float; the server does not know whether it is 28.4°C or 28.4°F and **never converts units automatically**. Encode explicit, consistent units in field names at ingestion:

| Suggested Field | Meaning | Unit | Data Type |
|---|---|---|---|
| `temperature_c` | Temperature | °C | float |
| `humidity_pct` | Relative humidity | % | float |
| `pressure_pa` | Pressure | pascal (Pa) | float |
| `latency_ms` | Response latency | milliseconds (ms) | float or integer |
| `bytes_total` | Cumulative bytes | bytes | integer |
| `energy_kwh_total` | Cumulative energy | kWh | float |
| `event_count` | Events within a **known** interval | events/interval | integer |

A line protocol record follows `measurement,tag=value field=value timestamp`:

```text
room_sensor,device_id=s-01,site=hcm temperature_c=28.4,humidity_pct=65.2 1704067200
```

With write parameter `precision=s`, the trailing timestamp is **2024-01-01T00:00:00Z**. `device_id` and `site` are **tags** for identification/filtering; the two measured quantities are **fields**. Suffixes `_c` and `_pct` are our schema conventions, not special syntax parsed by InfluxDB.

**Common mistake:** One sensor emits 86°F while another emits 30°C, and both write into `temperature_c`. Running `mean()` mixes two temperature scales and yields a physically meaningless number.

### 2.2 Converting Units Before Aggregating

- °C to °F: \(\displaystyle F = \frac{9}{5}C + 32\).
- °F to °C: \(\displaystyle C = \frac{5}{9}(F-32)\).
- °C to kelvin: \(\displaystyle K = C + 273.15\).
- `1 s = 1,000 ms = 1,000,000 μs = 1,000,000,000 ns`.
- `1 byte = 8 bits`; decimal **MB** and binary **MiB** differ: `1 MB = 10⁶ bytes`, `1 MiB = 2²⁰ bytes`.

For example, **86°F = 30°C**. If a device outputs °F, convert it to °C before writing into `temperature_c`, or write to a separate `temperature_f` field and normalize in queries before combining.

In **Flux 2.x**, convert units for float temperature rows:

```flux
from(bucket: "metrics_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "room_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> map(fn: (r) => ({
    r with
    _value: r._value * 9.0 / 5.0 + 32.0,
    _field: "temperature_f"
  }))
```

This transforms **query output values** without modifying points stored in the bucket. If storing both Celsius and Fahrenheit for the same phenomenon, document which column is canonical to avoid double-counting or using the wrong scale.

### 2.3 Sensor Resolution, Accuracy, and Timestamp Precision

Three distinct terms frequently conflated:

- **Measurement resolution:** smallest step a sensor can report, e.g., 0.1°C.
- **Measurement accuracy:** maximum deviation from true reference under specified calibration conditions, e.g., ±0.5°C.
- **Timestamp precision:** time granularity encoded by the timestamp (`s`, `ms`, `us`, `ns`), **which implies nothing about clock or sensor accuracy**.

A 0.1°C-resolution sensor does not become accurate to 0.001°C simply by formatting `28.400`. Similarly, nanosecond timestamps do not turn once-per-minute readings into a billion samples per second.

In **InfluxDB OSS 2.x**, `/api/v2/write` defaults to **nanoseconds** for numeric timestamps when `precision` is omitted. With epoch seconds `1704067200`, pass `precision=s`; omitting it places points near 1970 or triggers retention rejections.

## 3. Time Cadences That Do Not Substitute for Each Other

Consider a sensor pipeline feeding Telegraf into InfluxDB:

```mermaid
flowchart LR
    S["Sensor: measures every 2 s"] -->|"Gateway"| C["Telegraf: collects every 10 s"]
    C -->|"Buffer / batch, flush every 30 s"| I["InfluxDB: writes points"]
    I -->|"aggregateWindow: 5 minutes"| A["Chart / alert"]
    A --> D["Dashboard: each pixel spans multiple seconds"]
```

| Interval / Cadence | Definition | What Changes When Adjusted? |
|---|---|---|
| **Sensor sampling interval** `Δt_sensor` | Time between physical device measurements | Visibility into brief fluctuations |
| **Collection/scrape interval** `Δt_collect` | Time between agent reads/polls | Observed sample count if agent reads only latest state |
| **Flush interval** `Δt_flush` | How often the agent ships buffered metrics | Delivery latency and HTTP request rate; does not inherently alter sample timestamps |
| **Aggregation window** `W` | Bucket span when computing mean/max/count | Output point count and degree of detail smoothing |
| **Display step** `Δt_display` | Time span represented by each chart pixel/point | Visual smoothness; adds no underlying real data |
| **Retention** `R` | How long data stays in the bucket | Historical queryability and storage volume |

**Example:** A sensor measures every 2 seconds, while Telegraf reads only the "latest value" every 10 seconds: changes between reads are **lost before reaching the DB**. Conversely, if a gateway **buffers all 2-second readings** and Telegraf pulls the batch and flushes every 30 seconds, every 2-second sample retains its original timestamp. The difference lies in how data is acquired, not in the flush interval alone.

### 3.1 Sampling Frequency and Expected Point Volume

With a steady interval `Δt` seconds, sampling frequency is `f_s = 1/Δt` (Hz). Assuming no loss, over an 86,400-second day, expected samples are roughly:

\[
N_{\text{day}} \approx \frac{86400}{\Delta t_{\text{seconds}}}
\]

| Interval | Frequency | Samples/Channel/Day | Interpretation |
|---|---:|---:|---|
| 1 second | 1 Hz | 86,400 | Captures rapid changes; high storage volume |
| 10 seconds | 0.1 Hz | 8,640 | Often suitable for server metrics, depending on SLA |
| 1 minute | 1/60 Hz | 1,440 | Good for slow trends; may miss short spikes |
| 5 minutes | 1/300 Hz | 288 | Lightweight storage; misses transient events |

This is an **estimate for a uniform schedule**, not a guaranteed count. Actual counts depend on outages, retries, deduplication, cadence changes, and multi-field packing per point.

**Capacity math:** With 250 sensors, each writing **1 point with 3 fields** every 10 seconds, daily volume is roughly:

\[
250 \times \frac{86400}{10} = 2,160,000\ \text{points/day}.
\]

That is **2.16 million points/day** holding up to **6.48 million field values/day** when all three fields are present. You cannot compute exact disk bytes simply by multiplying by a fixed point size; compression, tag indexes, metadata, retention, and storage engine all factor in. Switching from 10s to 1s increases nominal point volume roughly **10x**.

### 3.2 Telegraf Config: `interval` vs. `flush_interval`

Example with CPU input and InfluxDB **2.x** output:

```toml
[agent]
  interval = "10s"
  round_interval = true
  collection_jitter = "0s"
  flush_interval = "30s"
  flush_jitter = "0s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  organization = "plant-ops"
  bucket = "metrics_raw"
  token = "$INFLUX_WRITE_TOKEN"
```

- `interval="10s"`: collection schedule for standard polling inputs; individual plugins may receive event-driven streams or override intervals.
- `flush_interval="30s"`: how often the output attempts to flush buffered metrics. This is **not** a command to "keep only one sample per 30 seconds".
- `metric_batch_size` and `metric_buffer_limit`: control batch sizes and buffer bounds; during prolonged output outages, a finite buffer can drop metrics.
- `collection_jitter`, `flush_jitter`: when non-zero, actual timestamps vary around schedule ticks; do not assume strictly equal spacing.

This snippet illustrates **collection vs. flush cadence**. Configure proper inputs, a write-scoped token, and output error monitoring. Never treat the `30s` flush period as the "event time" of every point in the batch.

## 4. How Sparse Sampling Loses Information

### 4.1 Missing Brief Peaks

Suppose temperature spikes to **80°C** for 3 seconds and returns to 28°C:

```text
Time            00s    05s    08s    10s    20s
Temperature     28     80     28     28     28   (°C)
10s samples     ●                    ●      ●
Recorded value  28                   28     28
```

Stored data never contains 80°C. No `max()` query over **stored samples** can recover an unmeasured peak. Either increase sampling cadence or configure the device to emit **interval maximums**, threshold alarms/events, or high-rate local buffers.

### 4.2 Aliasing: Fast Oscillations Appear as the Wrong Shape

For a periodic signal with highest frequency `f_max`, ideal sampling theory requires **`f_s > 2f_max`** to avoid aliasing under ideal conditions; real systems also require **anti-aliasing filters, headroom, and noise accounting**. That formula **does not guarantee** capturing brief spikes, rare events, or non-bandlimited signals.

For instance, a full 20-second oscillation sampled every 20 seconds at the same phase produces a **flat line** on a chart even though the physical process oscillates continuously. A "smooth chart" does not prove the underlying signal is steady.

### 4.3 Choosing Cadence from Business Questions

| Requirement | Typical Reasonable Approach | Key Caveat |
|---|---|---|
| Slow ambient temperature trends | 10–60s samples, multi-minute rollups | Verify whether brief thermal excursions must be caught |
| 2-second CPU spikes | Sample faster than 2s **or** emit interval max/events | 1-minute averages smooth away brief spikes |
| HTTP request monitoring | Per-request events or properly defined counters/histograms | Polling "current requests" is not equivalent to counting events |
| Cumulative electricity meter | Log **cumulative counter** with timestamp and compute rate/increase | Handle resets, wraparound, missing samples, and kWh units |
| Daily trend reports | Downsample after keeping raw data long enough | Keep mean/max/count separate; define late-arrival rules |

No single cadence fits all metrics. Base your choice on **how fast relevant changes occur**, sensor constraints, detection SLAs, network/battery budgets, storage cost, and tolerable latency.

## 5. Choosing Aggregations by Metric Type

Numeric telemetry spans fundamentally different types:

| Type | Examples | Typically Useful Functions | Mistake to Avoid |
|---|---|---|---|
| **Gauge** — instantaneous level | temperature °C, memory bytes | `mean`, `min`, `max`, `last`, percentiles | `sum` across gauges called "total temperature" |
| **Cumulative counter** | `bytes_total`, `requests_total` | interval increase / `derivative` over time, reset-aware | `mean` of raw counter values called throughput |
| **Event** — discrete occurrence | error, door open, request | `count` records, group by interval | `count` of polling samples to infer event counts |
| **Rate** — quantity per unit time | req/s, bytes/s | `mean`, `max`, distribution per valid window | Confusing rate with total volume in the window |
| **Duration/latency** | response time ms | median/p95/p99, max, distribution | Summing latencies and calling it elapsed wall time |

### 5.1 Same Samples, Different Stories from Mean and Max

Within one minute, four temperature readings are `20°C, 20°C, 50°C, 50°C`:

- **Sample-weighted mean:** \((20 + 20 + 50 + 50)/4 = 35\,°C\).
- **Maximum:** \(50\,°C\).
- **Observed sample count:** 4.

For an alert asking "did it ever exceed 45°C?", `max` matters more than `mean`. For reporting average level, first clarify: **sample-weighted mean** or **time-weighted mean**?

### 5.2 Sample-Weighted Mean vs. Time-Weighted Mean

Assume the sensor follows a **hold-until-next-sample** model (piecewise-constant / last observation carried forward) over `[00:00:00, 00:01:00)` (exclusive end):

| Sample Time | Temperature | Assumed Held Until |
|---|---:|---|
| 00:00:00 | 20°C | 00:00:10 (10 s) |
| 00:00:10 | 20°C | 00:00:20 (10 s) |
| 00:00:20 | 50°C | 00:00:50 (30 s) |
| 00:00:50 | 50°C | 00:01:00 (10 s) |

The **time-weighted** mean under this hold assumption is:

\[
\bar T_{\mathrm{time}}
=\frac{20\times10+20\times10+50\times30+50\times10}{60}
=\mathbf{40\,^\circ C}.
\]

Thus **35°C** (mean of 4 samples) and **40°C** (time-weighted mean under LOCF) are **both exact under two different definitions**. If temperature actually changed continuously between readings, 40°C remains an **assumption-dependent estimate**, not a proven physical average.

In InfluxDB 2.x, `aggregateWindow(every: 1m, fn: mean)` computes the **unweighted arithmetic mean of points inside the window** and **does not weight by time spacing**. If you need a time-weighted average, explicitly specify the interpolation/hold model, handle window boundaries and outages, and compute the weighted integral deliberately.

### 5.3 Count, Rate, and Result Dimensions

With a `door_open` measurement writing **one point per event**, `count()` over a 1-minute window gives **door openings/minute** once window width is accounted for. If the sensor instead exposes a cumulative `opened_total` counter polled every 10 seconds, `count()` returns **poll count**, not door openings—use **counter increase** with reset handling.

Transformations change physical dimensions:

- `count`: points/events **in the window** (dimensionless count).
- `rate = Δcounter / Δt`: bytes/s, requests/s, or counts/s depending on the counter.
- `mean(temperature_c)`: °C; `max(temperature_c)`: °C.
- `integral(power_w)` over time: W·s = joules; divide appropriately to express Wh.
- `derivative(energy_kwh_total)` per **hour**: kWh/h = **kW** (average power over the differentiation interval).

Never label a rate as a total quantity: **100 KB/s for 30 s** equals roughly **3,000 KB** (at steady rate), not 100 KB.

## 6. Lab: Sparse Data and Differences Among `mean`, `max`, and `elapsed`

**Requirements:** InfluxDB OSS 2.x running at `http://localhost:8086`; organization `plant-ops`, `influx` 2.x CLI, and an authorized token. Commands below use **Bash**. Using fixed timestamps from **2024-01-01** keeps results verifiable regardless of when you practice; create a `sampling_lab` bucket with **infinite retention** (`0`) so historical timestamps are not dropped. Use this bucket solely for the lab and delete it afterward.

### Step 1 — Create Bucket and Configure CLI

```bash
export INFLUX_HOST="http://localhost:8086"
export INFLUX_ORG="plant-ops"
export INFLUX_TOKEN="REPLACE_WITH_AUTHORIZED_TOKEN"

# Skip if sampling_lab already exists.
influx bucket create --org "$INFLUX_ORG" \
  --name sampling_lab --retention 0

influx bucket list --org "$INFLUX_ORG"
```

Protect real tokens; examples use placeholders. In production, separate write and read tokens under **least privilege**.

### Step 2 — Write Four Unevenly Spaced Temperature Samples

Write points at `00:00:00`, `00:00:10`, `00:00:20`, and `00:00:50 UTC` into measurement `room_sensor`, series `site=hcm,device_id=s-01`, field `temperature_c`:

```bash
influx write --org "$INFLUX_ORG" --bucket sampling_lab --precision s \
  'room_sensor,device_id=s-01,site=hcm temperature_c=20.0 1704067200'
influx write --org "$INFLUX_ORG" --bucket sampling_lab --precision s \
  'room_sensor,device_id=s-01,site=hcm temperature_c=20.0 1704067210'
influx write --org "$INFLUX_ORG" --bucket sampling_lab --precision s \
  'room_sensor,device_id=s-01,site=hcm temperature_c=50.0 1704067220'
influx write --org "$INFLUX_ORG" --bucket sampling_lab --precision s \
  'room_sensor,device_id=s-01,site=hcm temperature_c=50.0 1704067250'
```

Timestamps are **epoch seconds**; `--precision s` is mandatory to parse units accurately. Do not use `range(start: -1h)` for this historical data; specify absolute time bounds.

### Step 3 — Query the Four Raw Samples

```flux
from(bucket: "sampling_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> sort(columns: ["_time"])
```

Flux `range()` has **inclusive** `start` and **exclusive** `stop`. All four points in 00:00–00:01 are returned, while any point at `00:01:00Z` would fall into the next window.

### Step 4 — Compute Sample Mean in One Window

```flux
from(bucket: "sampling_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "sample_mean_c")
```

**Expected result:** `_value = 35.0`, **unit °C**. Flux defaults to placing aggregate timestamps at **window end** via `timeSrc: "_stop"`, so `_time` is **00:01:00Z**. This is a **window label**, not a raw measurement recorded at 00:01:00.

Changing `fn: mean` to `fn: max` yields **50°C**; `fn: min` yields **20°C**. To count the four points, use `fn: count`:

```flux
from(bucket: "sampling_lab")
  |> range(start: 2024-01-01T00:00:00Z, stop: 2024-01-01T00:01:00Z)
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
```

The result **4 points** is the sample count in the window, **not** window duration or seconds with data.

### Step 5 — Detect Widened Sampling Gaps

`elapsed()` computes `_time` deltas between consecutive rows (within each table) and drops the first row since it has no predecessor:

```flux
from(bucket: "sampling_lab")
  |> range(start: 2024-01-01T00:00:00Z, stop: 2024-01-01T00:01:00Z)
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> group(columns: ["site", "device_id"])
  |> sort(columns: ["_time"])
  |> elapsed(unit: 1s)
  |> keep(columns: ["_time", "site", "device_id", "elapsed"])
```

**Expected result:** intervals of `10s, 10s, 30s`. The final `elapsed=30` flags an abnormally wide spacing relative to a 10-second expectation. Still, **a 30-second gap alone does not prove exactly two points were lost**: the sensor might have changed cadence, paused, hit backpressure, or emitted nothing during that interval.

### Step 6 — Compare Against Safety Requirements

Suppose the temperature alert threshold is **45°C**. In this dataset:

- `mean = 35°C` → inspecting only the 1-minute mean **misses the threshold breach**.
- `max = 50°C` → detects **at least one sample exceeding the threshold**.
- Estimated time-weighted mean is **40°C** under LOCF, also below 45°C.

Therefore, when the goal is **catching every breach above 45°C**, windowed `max` and adequately fast sampling matter far more than `mean`. Even `max` on stored samples can still **miss spikes** occurring between reads.

## 7. Computing Rates from Counters — Never Confuse Units or Intervals

Suppose an app reports `requests_total` as an **increasing counter** in measurement `http_service`:

| Timestamp | Counter | Interpretation |
|---|---:|---|
| 12:00:00 | 1,000 | 1,000 cumulative requests |
| 12:00:10 | 1,050 | +50 requests over 10 seconds |
| 12:00:30 | 1,150 | +100 requests over 20 seconds |

Both intervals have a **rate of 5 requests/s**, even though absolute increments were 50 and 100. Plotting raw `requests_total` shows an upward slope without directly revealing throughput.

**Flux query on InfluxDB 2.x**:

```flux
from(bucket: "metrics_raw")
  |> range(start: -2h)
  |> filter(fn: (r) =>
    r._measurement == "http_service" and r._field == "requests_total"
  )
  |> derivative(unit: 1s, nonNegative: true)
  |> yield(name: "requests_per_second")
```

`derivative(unit: 1s)` divides value change by elapsed duration, yielding **requests/s** here. `nonNegative: true` suppresses negative spikes when a counter drops, yet **does not automatically fix every reset case**. When a counter restarts from 1,150 to 0, inspect resets/wraparound, missed samples, and interval length effects.

**Energy example:** If `energy_kwh_total` tracks cumulative kWh, `derivative(unit: 1h, nonNegative: true)` produces `kWh/h = kW`. Passing `unit: 1s` instead yields **kWh/s**, which cannot be labeled kW without multiplying by 3,600. The `unit` argument in `derivative` alters **the physical unit of the output**.

Another error is running `aggregateWindow(every: 5m, fn: sum)` directly on a cumulative counter: summing 1,000 + 1,050 + 1,150 does not yield total requests served. Always **compute counter increments** first before aggregating across windows while handling resets and gaps.

## 8. Time Windows Also Create Their Own Semantics

### 8.1 Choosing Width, Boundaries, and Representative Timestamps

Two queries over identical data:

```flux
// 5-minute average trend for dashboards
from(bucket: "metrics_raw")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

```flux
// 5-minute peak for threshold investigation
from(bucket: "metrics_raw")
  |> range(start: -24h)
  |> filter(fn: (r) =>
    r._measurement == "room_sensor" and r._field == "temperature_c"
  )
  |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
```

Both use `5m` buckets yet answer **two different questions**. Keeping only `mean` makes `max` unrecoverable later; keeping only `max` cannot reconstruct `mean`. Downsampled buckets should preserve **count, sum/mean, min, max**, or whichever summaries match actual analytical questions. Exact percentiles cannot be reconstructed solely from stored means either.

Keep in mind:

- `aggregateWindow(every: 5m)` groups by **time window**, not implicitly across all devices. Existing tags/`group keys` preserve separate series.
- Output `_time` normally marks **window end**; label axes clearly in dashboards.
- A `5m` `max` shows **the peak among received samples**, not continuous peaks between reads.
- `createEmpty: false` drops empty windows; **no-data intervals** do not become `0`.
- Align time zones, widths, and boundaries—especially "daily" schedules in DST zones, where a calendar day may not equal 24 physical hours.

### 8.2 Sliding Windows vs. Tumbling Windows

Suppose computing 5-minute averages every 1 minute:

- **Tumbling windows**: `[00:00,00:05)`, `[00:05,00:10)`, ...; non-overlapping partitions.
- **Sliding windows**: `[00:00,00:05)`, `[00:01,00:06)`, ...; overlapping windows share samples.

Specify windowing mechanics explicitly; standard `aggregateWindow(every: 5m)` builds tumbling windows. With overlapping windows, never sum outputs across windows without accounting for **repeatedly counted samples**.

### 8.3 Gaps: "No Data" Is Not "Zero"

A server reporting no CPU for 10 minutes does **not** prove CPU was 0%. A silent temperature sensor does **not** prove temperature was 0°C. Interpolation, zero-fill, or carry-forward can help specific reports, yet each introduces **assumptions** and can mask source outages.

Critical dashboards should separate:

- **Measured value** (gauge/rate/counter).
- **Source health** (latest sample age, gaps, observed/expected ratio).
- **Latency** (measurement → collection → write when instrumentation exists).

A flat chart line produced by `fill(usePrevious: true)` does not prove system stability: it may simply be **an old value repeated while the sensor is offline**.

## 9. Relationship Among Timestamps, Cadence, and Retention

### 9.1 Point Timestamps vs. Batch Flush Time

Sampling every 10 seconds with Telegraf flushing every 30 seconds:

```text
Sample event time:    10:00:00  10:00:10  10:00:20
Agent write/flush:                             around 10:00:30
Query by _time:       10:00:00  10:00:10  10:00:20
```

When Telegraf preserves metric timestamps, InfluxDB stores all three points at **measurement time**. When timestamps are omitted, **InfluxDB 2.x** stamps server receipt time on each timestamp-less line; points can clump together and lose original cadence. **Output settings alone do not prove timestamp origin**: verify input plugins, parsers, and sample line protocol.

### 9.2 Retention Applies to Data Time, Not Screen View Time

A 7-day bucket retention does not mean "kept for 7 days from when a user opens the dashboard". In OSS 2.x, retention evaluates **data timestamps and shard groups**; expired data becomes eligible for periodic cleanup, and writes with overly old timestamps may be rejected. Backfilling 10-day-old offline data into a 7-day bucket fails or vanishes even though the request was sent **just now**.

To retain 90 days of trends while keeping 7 days of high-resolution detail, separate:

- **Raw bucket:** 10s samples, 7-day retention.
- **Rollup bucket:** 5m mean, max, count, or key stats, 90-day retention.

Some reports need **late-arrival** detection and window recomputation. Already-executed Flux tasks **do not automatically backfill** late data; plan lookback/recompute logic with duplicate-write controls.

## 10. Choosing Optimal Settings for Real Needs

Decision workflow:

1. **State the question:** "Did temperature exceed 45°C for 5 seconds?" differs from "What is the hourly average temperature?".
2. **Identify metric type and standard unit:** gauge/counter/event/rate, count semantics, sensor resolution/accuracy.
3. **Estimate critical change timescales:** 2-second spikes need fast sampling or peak/event reporting; daily trends allow coarser sampling.
4. **Pick measurement and collection cadences:** verify whether the collector captures every sample or only polls latest state; distinguish `interval` from `flush_interval`.
5. **Pick calculation methods:** mean, max, count, derivative, time-weighted estimator, or percentiles; document windows, tag groupings, and output units.
6. **Test against real faults:** outages, backfills, counter resets, clock skew, wrong timestamp precision, missing samples, and partial windows.
7. **Size storage and retention:** points/day, field count, cardinality, retention, downsampling; verify query and alert SLA impact.

### 10.1 Design Example Across Three Goals

| Goal | Data to Store | Cadence / Observability | Useful Statistics |
|---|---|---|---|
| Alert on brief > 45°C temperature spikes | Fast raw temperature **and/or** device peak/event | Must match shortest spike duration to catch | `max`, threshold events, signal-loss duration |
| Hourly room temperature reports | Standardized °C readings, measurement timestamp | Moderate cadence suffices if environment changes slowly | **Well-defined** mean, min/max, and sample count |
| API throughput monitoring | Monotonic `requests_total`, accurate timestamp | Frequent enough to detect rate shifts | `derivative` req/s, window delta, reset errors |

### 10.2 Checking Time-Series Completeness Before Trusting Dashboards

Track operational **completeness**:

\[
\text{relative coverage} \approx \frac{N_{\mathrm{observed}}}{N_{\mathrm{expected}}}
\quad\text{for regular cadence within a defined observation range}.
\]

For example, expecting 60 samples/10 minutes at 10s cadence and receiving 45 yields **75%** coverage by count. However, 75% **does not show where gaps sit**: losing 150 contiguous seconds is riskier than losing 15 scattered points. Also track **max gap**, **age of last sample**, lag distribution, and retry metrics.

If sampling cadence shifts dynamically, `N_expected = duration / interval` is invalid without tracking the active schedule. When two devices use different cadences, measure coverage **per device/series** instead of merging them into one misleading percentage.

## 11. Common Errors and Remedies

| Symptom | Why It Happens | Remedy |
|---|---|---|
| 25 and 77 average out to 51 | Mixing °C and °F in the same field | Normalize units before ingest or aggregation |
| Low CPU max despite a multi-second freeze | Sparse sampling; spike fell between reads | Increase cadence, capture peak/events, or add telemetry |
| `aggregateWindow(mean)` gives 35°C when time-based report expects 40°C | Uneven spacing; default mean does not time-weight | Define interpolation/time-weighted mean and apply weights |
| Throughput rate jumps or drops strangely | Counter reset, clock skew, wrong derivative `unit` | Inspect raw counter & timestamps, handle resets, clarify req/s vs. req/min |
| `count` reports 6 "events" despite only 2 door openings | Counting 6 polling samples instead of events | Emit per-open events or differentiate cumulative counter |
| Smooth 1m chart misses threshold alerts | Mean smooths peaks; sparse sampling | Retain max/raw/events; match cadence to SLA |
| Aggregate point appears at 00:01 despite no sample then | Result timestamp marks window end (Flux default) | Label "window ending at ..."; check `timeSrc` |
| Backfilled raw data "disappears" | Timestamp outside retention or wrong precision | Check bucket retention, timestamps, epoch unit, API response |
| Chart looks continuous while source is offline | Carry-forward or zero-fill applied to empty windows | Display missingness/coverage separately; fill carefully |
| Unexpected 10x storage growth | Lowered interval from 10s to 1s across all devices | Model points/day, field count, cardinality, and downsampling before rollout |

## 12. Self-Practice Exercises

**Exercise 1 — Units and conversion.** Two devices measure the same phenomenon: A = 30°C, B = 86°F. Can you directly average 30 and 86? Normalize to °C and compute the mean. **Answer:** 86°F = 30°C, so the true average is **30°C**, not 58°C.

**Exercise 2 — Capacity by cadence.** A system has 120 sensors, each writing one point with two fields every 15 seconds continuously for 24 hours. Compute points/day and field values/day (ignoring loss). **Answer:** `120 × 86400/15 = 691,200 points/day` and `1,382,400 field values/day`.

**Exercise 3 — Mean vs. time-weighted mean.** Using samples 20, 20, 50, 50°C at `00s, 10s, 20s, 50s`, assuming LOCF until the next sample in a window ending at 60s: why is arithmetic mean **35°C** while time-weighted mean is **40°C**? Can you claim 40°C is the *actual* physical average without knowing behavior between samples? **Answer:** no, because 40°C depends on the hold model.

**Exercise 4 — Counter and rate.** Request counter rises from 2,000 to 2,400 in **40 seconds**. What is the average rate? **Answer:** `(2400−2000)/40 = 10 requests/s`, assuming no reset or significant loss.

**Exercise 5 — Alert design.** A sensor measures only every 60 seconds, yet dangerous faults can last 5 seconds. Can post-ingest `max` guarantee catching every fault? Suggest at least two improvements. **Hint:** increase cadence appropriately; have the sensor emit threshold-breach events; track peak per 60s interval; monitor connectivity/signal loss.

**Exercise 6 — Telegraf.** With `interval=10s` and `flush_interval=30s`, if points keep measurement timestamps, roughly how many collection cycles make up one batch? Does changing flush to 60s automatically drop half the data? **Hint:** roughly three cycles per 30s ideally; changing flush only changes batching/sending cadence if buffers and outputs remain healthy, and does not inherently drop samples.

## 13. Conclusion

In InfluxDB, **units** determine what numbers mean, **sampling cadence** determines what information is captured, and **aggregation operators** determine which question the output answers. A syntactically valid chart is only trustworthy when you know whether samples are gauges, counters, or events; what instant timestamps represent; how complete the series is; and which window `mean`/`max`/`rate` spans.

Include explicit units in field names, sample fast enough for phenomena of interest, separate collection cadence from flush cadence, and inspect missingness before drawing conclusions from dashboards or alerts. In production, manage **raw data + rollups + data-quality checks** as three complementary pillars.

### Official Documentation by Version

- [InfluxDB OSS 2.x — line protocol, data types, and timestamp precision](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB OSS 2.x — writing data via CLI/API](https://docs.influxdata.com/influxdb/v2/get-started/write/).
- [InfluxDB Flux — `aggregateWindow()`](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/), [`derivative()`](https://docs.influxdata.com/flux/v0/stdlib/universe/derivative/), and [`elapsed()`](https://docs.influxdata.com/flux/v0/stdlib/universe/elapsed/).
- [Telegraf — agent configuration: interval, flush_interval, and metric buffer](https://docs.influxdata.com/telegraf/v1/configuration/).
- [InfluxDB OSS 2.x — bucket retention](https://docs.influxdata.com/influxdb/v2/admin/buckets/).
- [Flux: maintenance mode and considerations when migrating InfluxDB generations](https://docs.influxdata.com/flux/v0/future-of-flux/).