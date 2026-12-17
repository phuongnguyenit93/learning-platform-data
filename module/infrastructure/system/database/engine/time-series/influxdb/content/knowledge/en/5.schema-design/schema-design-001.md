# Starting from Query Questions, Resolution, and Data Retention

> **Chapter:** Schema Design. **Context:** InfluxDB time-series database for system metrics, sensor data, and events. The hands-on exercises use **InfluxDB OSS 2.x**, the `influx` CLI, **line protocol**, and **Flux**; the design concepts apply more broadly but must be verified against each version. **Central question:** Before choosing measurements, tags, fields, or buckets, what *questions do we want to answer, at what granularity, and for how long*?

A 15-minute temperature chart and a six-month peak temperature report for each warehouse can both be built from the same data stream. However, if you only store hourly averages, you cannot recover 10-second peaks; if you store every 10-second sample forever, cost and operational overhead can increase without adding value to reports. A useful schema must simultaneously satisfy **query shape**, **time resolution**, **incident observability**, and **data retention**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Translate a business requirement such as "over-temperature alerting" or "90-day regional reporting" into **expected queries**, data groupings, and verification criteria.
2. Choose **measurement, tag, field, and timestamp** according to the filters, groupings, and aggregations actually needed.
3. Distinguish between **measurement interval**, **collection/send interval**, **stored data resolution**, and **aggregation/display interval**.
4. Design **raw** and **downsampled** buckets with separate retention periods, and understand the limitations of storing only `mean` or only `max`.
5. Estimate point volume, field values, and series cardinality; know which factors cause slow queries and higher resource usage on the InfluxDB 2.x engine.
6. Write and verify Flux 2.x queries to filter by tag, group by device, compute mean/max, and detect threshold breaches.
7. Outline a rollout plan, validate late-arriving data, timestamp correctness, token permissions, and changes to consider when using InfluxDB 3.x.

## 2. Start with the Questions to Answer

Do not start by creating dozens of measurements named after devices. Interview users about the queries they actually run.

**Running scenario:** A system monitors **120 environmental sensors** across operational sites. Each device measures `temperature_c` (°C), `humidity_pct` (%), and `battery_pct` (%). Data is forwarded via Telegraf into InfluxDB 2.x.

| User / Need | Testable Question | Time Range | Required Granularity | Filter / Group Conditions | Values to Retain |
|---|---|---|---|---|---|
| Operations staff | "What is the current temperature of device `s-01`?" | Last 15 minutes | Latest sample; know **sample age** | `device_id` | **Last value**, measurement timestamp |
| Alerting | "Are there any temperature readings exceeding 35°C?" | Near real-time | Fine enough to catch brief spikes | `site`, `device_id` | **Max / threshold-breach events**, source state |
| Warehouse dashboard | "What are the 5-minute mean and max temperatures for devices in HCM?" | 24 hours | 5-minute windows | `site`, `device_id` | **Mean, max**, sample count if needed |
| Management | "How do temperature trends compare across zones over 90 days?" | 90 days | 5 minutes or 1 hour depending on report | `site`, `zone` | Meaningful aggregated data |
| Incident investigation | "Before the alarm at 11:02, how did the device behave?" | 14 days | Raw 10-second samples | `device_id`, `_time` | **Raw**, not just mean |
| Platform admin | "Which devices are dropping samples?" | Hour/day | Per device | `device_id` | **Count**, gaps, sample age |

This is a design example with **explicit assumptions**. If actual requirements demand keeping raw evidence for 1 year or detecting sub-1-second spikes, the architecture must change accordingly.

### 2.1 Specifying a Query Before Writing the Schema

You can document a requirement in the following form:

```text
Query ID: Q-ALERT-TEMP
Purpose: detect temperature readings exceeding 35 °C
Source: env_sensor
Lookback range: last 5 minutes
Maximum acceptable latency: defined by operations
Filters: site, device_id (optional)
Statistics: inspect individual samples and max of recorded samples
Group key: device_id
Result unit: °C
Missing data handling: "insufficient data" state, do not default to 0
Retention condition: 14 days raw for investigation
```

A requirement such as "must detect every excursion above 35°C lasting at least 2 seconds" is **not guaranteed** by sampling every 10 seconds, even when calling `max()` at query time. In that case, revisit sampling capability, capture the interval peak on the device itself, or emit dedicated threshold-breach events.

### 2.2 Questions That Prevent Future Redesigns

- What do queries **filter by** (site, device, device type, status)? Which attributes need to be tags?
- What do queries **compute** (last, mean, max, count, rate, percentile)? Do you need raw values or intermediate statistics?
- How far back do queries **span** (15 minutes, 14 days, 90 days), and is long-term lookup of raw data required?
- Do you need to **distinguish individual sources** or only compute regional totals? Does grouping by site lose per-device detail?
- How should dashboards and alerts handle **gaps, late-arriving data, and device clock skew**?
- **How often** do queries run, by how many concurrent users, and are there p95 latency or cost constraints?
- Who is allowed to read/write: devices, Telegraf, dashboards, aggregation tasks? Which resources are **access permissions** scoped to?

## 3. From Queries to Measurement, Tags, Fields, and Timestamp

### 3.1 Proposed Schema for InfluxDB OSS 2.x

Choose a stable measurement `env_sensor` for the same group of phenomena. Each point represents one sampling observation from **one device**, and can contain three fields at the same timestamp:

```text
env_sensor,site=hcm,zone=cold_a,device_id=s-01 temperature_c=30.0,humidity_pct=65.5,battery_pct=94.0 1704067200
```

The line above illustrates historical data at **2024-01-01T00:00:00Z** written with `precision=s`. This is **line protocol**: measurement and tags before the first space; fields after it; timestamp at the end.

| Component | Example Value | Rationale |
|---|---|---|
| **Measurement** | `env_sensor` | Stable name for environmental observations, easy to filter on `_measurement` |
| **Tag** | `site=hcm` | Many queries filter/group by site; small value set |
| **Tag** | `zone=cold_a` | Zone-level analysis; values managed via a controlled catalog |
| **Tag** | `device_id=s-01` | Separates series per device, identifies source for alarms and investigation |
| **Field (float)** | `temperature_c=30.0` | Measured value in °C, needs averages and threshold checks |
| **Field (float)** | `humidity_pct=65.5` | Measured value in %, not used as a tag |
| **Field (float)** | `battery_pct=94.0` | Measured value that changes over time |
| **Timestamp** | `1704067200` with `precision=s` | UTC *event time* provided by sensor/gateway and verified |

**Query-first rationale:** `site` and `device_id` appear frequently in `filter()` and `group()`, so they are tag candidates; `temperature_c` changes continuously and must be compared and aggregated, so it is a field. In the TSM engine of InfluxDB OSS 2.x, measurements/tags are indexed whereas field values are not. Do not turn every attribute into a tag just because tag filtering is faster.

### 3.2 Choosing Tags Based on Cardinality and Role

| Candidate | Choice | Notes |
|---|---|---|
| `site`: a few fixed sites | Tag | Frequently filtered/grouped, few values |
| `zone`: zone group within a site | Tag | Easy to query by zone |
| `device_id`: 120 managed devices | Tag | Clear need for per-device time series; check whether scale could grow to millions of devices |
| `firmware_version` | Depends on queries | If it changes frequently, decide whether it must be attached to each sample or looked up in a separate inventory |
| `temperature_c` | Field | Floating-point number, requires comparisons and statistics |
| `request_id` / `trace_id` unique per event | Usually not a tag | Continuously growing values cause high cardinality in 2.x; consider storing as a field or in a trace/log system |
| String `timestamp` | Not a tag | Timestamp has its own dedicated column; putting timestamp into a tag creates a new series per sample |
| `error_message` with nearly unique strings | Usually field / log store | Tagging on full messages is unsuitable for the series index |

**Series cardinality** in InfluxDB 2.x depends on the number of series combinations that actually occur, which includes measurement, tag set, and field key according to the 2.x documentation definition; do not estimate it by blindly multiplying the counts of all tag values if they are dependent on each other. For example, each `device_id` belongs to exactly one site: 120 devices and 4 sites **do not automatically create 480 device-site combinations**. Having three field keys per device can create additional logical series depending on the engine/documentation definition. Always **measure actual cardinality** after ingesting sample data.

Avoid creating measurements `env_sensor_s01`, `env_sensor_s02`, ... or field keys `temperature_s01`, `temperature_s02`. Put these identifiers into the **tag value** `device_id` so queries do not have to build regexes over measurement/key names. Do not give a tag and a field the same name.

### 3.3 Cases Requiring a Different Schema

- **CPU / memory metrics:** measurements `cpu` or `mem`, tags such as `host`, `region`, fields such as `usage_user`, `used_percent`, timestamped at measurement time. Counter metrics such as `requests_total` require **rate/increase**, not taking the mean of the counter as throughput.
- **Door-open events:** if each point represents **one door-opening event**, the schema should support `count()` of events by site/device. If you only poll door state `open=true` every 10 seconds, `count()` returns the number of polls, **not the number of door openings**.
- **HTTP requests with unique IDs:** store count/histogram metrics by route/status or use a log/trace system to look up individual requests; avoid inflating series cardinality with `request_id` as a tag in InfluxDB 2.x.
- **Devices moving across locations over time:** decide whether `site`/`zone` represents **context at measurement time** or current inventory metadata; change history must be preserved for queries like "where was the device at that time?" to remain meaningful.

### 3.4 Timestamps Cannot Be Separated from Query Questions

In sensor data, you typically choose **event time** as the primary point timestamp. With Telegraf, sample/collection time and flush time can differ. If a line protocol line **omits the timestamp**, InfluxDB 2.x assigns the server's ingestion time, causing late-arriving events to appear at a new timestamp.

- Standardize on UTC epoch and specify precision explicitly (`s`, `ms`, `us`, `ns`).
- InfluxDB 2.x's `POST /api/v2/write` API defaults to **nanoseconds** for numeric timestamps if precision is not specified; sending epoch seconds requires `precision=s`.
- Choose a timestamp resolution fine enough to distinguish two samples in the same series. Two points with the same **measurement + tag set + timestamp** can have their fields merged; if the field key also matches, the newer value overwrites the previous one.
- Dashboard display timezones do not alter UTC timestamps; verify clock skew, event time, and collection before concluding "data arrived late".

## 4. Resolution: What Do You Want to See vs. What Are You Storing?

There are four distinct concepts:

| Concept | Example | Impact |
|---|---|---|
| **Sensor measurement period** | Measure temperature every **10 seconds** | Determines which variations have a chance of being observed |
| **Agent collection interval** | Telegraf polls every **10 seconds** | Only preserves each poll if all samples are not buffered |
| **Send/flush interval** | Telegraf sends batches every **30 seconds** | Controls transport batching, does not inherently turn 10s samples into 30s samples |
| **Storage/display resolution** | Raw 10s; 5-minute **mean/max** rollup | Determines the detail retained and returned |

`W = 5m` in an `aggregateWindow()` query is the **statistical window width**, not proof that the device sampled once every 5 minutes. A rollup point has `_time` at the **end of the window**, which is usually a timestamp representing the statistic rather than a new measurement taken at the end of the window.

### 4.1 Choosing Cadence by Phenomenon and Detection SLA

Suppose a sensor reads every 10 seconds, but an overheating spike lasts only **2 seconds**. Even if you call `max()` on the raw bucket, if no sample falls within those 2 seconds, the result still misses the incident.

Solutions include increasing measurement frequency, recording the **interval max** directly on the device, or emitting threshold-breach events at the source. These choices cannot be replaced by rendering dashboards with more pixels.

On the other hand, slowly changing environmental data may only need 10–60 seconds for trend reporting; optimizing cadence must follow the **rate of change of interest**, sensor capabilities, alert latency, and operational cost.

### 4.2 Mean, Max, Count, and Completeness Tell Different Stories

In a 5-minute window, suppose a sensor records `20°C, 20°C, 50°C, 50°C`:

- **Sample-based mean** = 35°C.
- **Max** = 50°C, showing that a sample exceeded 45°C.
- **Count** = 4 samples, helping assess completeness if the expected schedule has 30 samples per 5 minutes at a 10-second cadence.
- **Time-weighted mean** cannot be derived directly from the sample-based mean if intervals between samples are uneven; you must define how values are interpolated or held between samples.

If you only keep `mean=35`, once raw data is deleted you cannot recover `max=50`. If you only keep `max=50`, you cannot accurately reconstruct the mean. If you need to **re-aggregate the mean across multiple windows with different sample counts**, keep **sum and count** (or mean along with count) to compute a sample-weighted average:

\[
\overline{x}_{A\cup B}
=\frac{n_A\overline{x}_A+n_B\overline{x}_B}{n_A+n_B}.
\]

**Do not** compute `mean(mean_5m)` across windows with very different sample counts and casually call it "the average of all samples" without accounting for `count`. Nor can you derive p95 percentiles from `mean_5m` alone; you must store distribution/histogram data or appropriate raw samples.

### 4.3 Missingness Must Not Become 0

If 30 samples are expected every 5 minutes but only 12 are received, a mean can still be computed from those 12 samples. It does not mean "the 5-minute average over the full true process."

A minimal criterion can be:

\[
\text{coverage} = \frac{\text{valid samples received}}{\text{expected samples in window}}.
\]

With a fixed 10-second schedule, 5 minutes expects 30 points. Having 12 points gives a point-count coverage of **40%**. Alert rules can mark the result as **low confidence** when coverage is low, and inspect the largest gap separately. Avoid `fill(value: 0.0)` for signal dropouts when 0 is a valid physical value.

### 4.4 Data Tiers Needed for Each Query

```mermaid
flowchart TD
    Q["Question: what to view, for how long?"]
    Q --> A["Seconds-level alarm / detailed investigation"]
    Q --> B["24-hour dashboard"]
    Q --> C["90-day trend"]
    A --> R["10s raw + source event/peak if needed"]
    B --> W["Raw or 5-minute aggregateWindow"]
    C --> D["5-minute or 1-hour rollup bucket"]
    R --> P["Raw retention per investigation needs"]
    W --> P
    D --> L["Rollup retention per reporting needs"]
```

An architecture can serve both dashboards and audits if you **design multiple time tiers with specific purposes**. Simply increasing raw retention does not replace identifying which long-term statistics must be preserved.

## 5. Data Retention: Buckets by Lifecycle, Not by Device

In **InfluxDB OSS 2.x**, buckets live inside an **organization** and each has its own **retention period**. Retention is applied at the **bucket level**, not at the measurement, tag, or field level.

Proposal for the 120-device scenario:

| Bucket (example) | Data | Resolution | Retention | Rationale |
|---|---|---|---|---|
| `env_raw_14d` | Raw sensor points | 10 seconds | **14 days** | Alarm investigation and short-term detailed queries |
| `env_5m_180d` | Mean, max, count, or sum per device/site | 5 minutes | **180 days** | Dashboards and 90-day trends with retention headroom |
| `ops_metrics_7d` | Telegraf/server/queue telemetry | 10–60 seconds | **7 days** | Pipeline health monitoring, missing-data checks |

These bucket names and retention durations are **design choices for the illustrative scenario**. Legal, audit, traceability, and cost requirements may require different values.

### 5.1 Verify How Long Data Truly Needs to Be Retained

When users ask for a "90-day report," ask whether they need:

- **Every 10-second sample** for 90 days?
- **5-minute statistics** for 90 days?
- **Daily max values** for 2 years?
- **Original alarm events** for 1 year with traceable evidence?

Each answer leads to a different storage model. If you only keep `mean_5m`, a report after 90 days cannot verify every point that exceeded 35°C.

### 5.2 Retention Precision and Semantics

Several rules **hold for OSS 2.x**:

- The minimum finite retention period is **1 hour**.
- `--retention 0` means **infinite retention** in 2.x; **do not copy this meaning over to 3.x** without checking.
- Points with timestamps older than the retention window can be rejected on write or purged by the retention mechanism.
- Expired data is **not deleted to the exact second**: deletion runs by **shard group** and enforcement interval.
- Retention is **not a backup** and does not guarantee recovery from disk failure or bad writes.
- Backfilling data requires a separate plan: writing old history into a 14-day raw bucket may no longer be accepted.

### 5.3 Buckets Aligned with Access Permissions

Telegraf only needs a token with **write** permission on the raw bucket; dashboards only need **read** on reporting buckets; a rollup task must have **read** on the source bucket and **write** on the destination bucket per the task mechanism. Do not use an admin token for every collector when least-privilege tokens can be issued.

A bucket is a logical/data-lifecycle boundary; **do not create a new bucket per sensor** if all share the same retention, permissions, and queries. Too many buckets also increase administrative overhead and complicate cross-group queries.

## 6. Estimate Point Volume Before Choosing Retention

With 120 sensors, each writing 1 point containing **3 fields** every 10 seconds:

\[
N_{\text{points/day}}
=120\times\frac{86\,400}{10}
=1\,036\,800.
\]

With no dropped samples:

- **1 day raw:** roughly **1.04 million points**, containing up to **3.11 million field values**.
- **14 days raw:** roughly **14.52 million points**.
- **5-minute rollup:** 288 windows/day × 120 sensors = **34,560 points/day** if each sensor/window writes 1 point containing the needed statistics.
- **180 days rollup:** roughly **6.22 million points**.

The nominal point count drops by **30:1** when moving from 10 seconds to 5 minutes, assuming full samples and one point written per sample/rollup. **This is not a disk-byte ratio calculation**: actual disk size depends on field count, tags, cardinality, compression, indexes, shards, missing data, and how statistics are written.

A general projection formula:

\[
N_{\mathrm{points}}\approx
N_{\mathrm{devices}}\times
\frac{86400}{\Delta t_{\mathrm{seconds}}}\times
D_{\mathrm{days}}.
\]

If device count grows over time, sampling periods are dynamic, sources vary, or messages arrive late, measure against a realistic workload and provision headroom.

### 6.1 Quantifying Cardinality Differs from Counting Points

One sensor generating 8,640 points/day does not mean creating 8,640 new series per day. Series cardinality depends on key combinations (measurement, tags, field key per the 2.x definition), whereas **point count** depends on the number of timestamps written.

For example:

- 120 fixed devices, three stable measurement fields, and associated site/zone tags → manageable series count.
- Adding a distinct `sample_id` tag on every point → combinations grow with sample count, inflating tag cardinality.
- Changing to one measurement per day or per sensor → complex queries and difficult management.

Metrics to monitor in a real environment include cardinality, memory usage, write/query latency, ingestion rate, disk usage per shard/bucket, and rejected points. InfluxDB 2.x provides `influxdb.cardinality()` in Flux (check permissions and version) for monitoring; at very high cardinality, scanning an entire bucket can also be expensive.

## 7. Lab 1: Write a Minimal Schema and Verify the Questions

To make test data **queryable regardless of the day you run the lab**, this section uses fixed **2024-01-01 UTC** timestamps and a lab bucket `schema_lab` with **retention=0 (infinite in OSS 2.x)**. Clean up the test bucket after finishing. **Do not** use a 14-day production bucket to test 2024 data.

**Prerequisites:** An InfluxDB OSS **2.x** server at `http://localhost:8086`, an existing organization `plant-ops`, the `influx` 2.x CLI, and a token authorized to create buckets, write, and query. The commands below use **Bash**; PowerShell uses different environment variable syntax.

### Step 1 — Create the Lab Bucket

```bash
export INFLUX_HOST="http://localhost:8086"
export INFLUX_ORG="plant-ops"
export INFLUX_TOKEN="REPLACE_WITH_VALID_TOKEN"

# Skip create if schema_lab already exists.
influx bucket create --org "$INFLUX_ORG" \
  --name schema_lab --retention 0

influx bucket list --org "$INFLUX_ORG"
```

Store real tokens via an appropriate secret manager; **do not commit tokens into configs or source code**. These lab points are synthetic data only.

### Step 2 — Write Three Devices, Two Timestamps

Write five points with `_time` in **00:00:00–00:00:30 UTC**:

```bash
influx write --org "$INFLUX_ORG" --bucket schema_lab --precision s \
  'env_sensor,site=hcm,zone=cold_a,device_id=s-01 temperature_c=30.0,humidity_pct=65.5,battery_pct=94.0 1704067200'

influx write --org "$INFLUX_ORG" --bucket schema_lab --precision s \
  'env_sensor,site=hcm,zone=cold_a,device_id=s-01 temperature_c=32.0,humidity_pct=65.8,battery_pct=94.0 1704067210'

influx write --org "$INFLUX_ORG" --bucket schema_lab --precision s \
  'env_sensor,site=hcm,zone=cold_b,device_id=s-02 temperature_c=34.0,humidity_pct=60.0,battery_pct=91.0 1704067200'

influx write --org "$INFLUX_ORG" --bucket schema_lab --precision s \
  'env_sensor,site=hcm,zone=cold_b,device_id=s-02 temperature_c=36.0,humidity_pct=61.0,battery_pct=91.0 1704067210'

influx write --org "$INFLUX_ORG" --bucket schema_lab --precision s \
  'env_sensor,site=hn,zone=cold_c,device_id=s-03 temperature_c=27.0,humidity_pct=58.0,battery_pct=88.0 1704067200'
```

In line protocol:

- `temperature_c=30.0` is a **float**, suitable for `mean()`.
- `site`, `zone`, and `device_id` are **tags**.
- Epoch `1704067200` is in **seconds**, declared by `--precision s`.
- All three fields belong to the **same point** at one timestamp; Flux typically returns fields as separate **rows** with `_field`/`_value`.

### Step 3 — Query Values for One Device

```flux
from(bucket: "schema_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> filter(fn: (r) => r.site == "hcm" and r.device_id == "s-01")
  |> sort(columns: ["_time"])
```

Expected results for `s-01` are **30.0°C at 00:00:00Z** and **32.0°C at 00:00:10Z**. Query using absolute timestamps because the lab data is historical; `range(start: -1h)` run outside 2024 will not find them.

### Step 4 — Compute Per-Device Mean in a 30-Second Window

```flux
from(bucket: "schema_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:00:30Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )
  |> aggregateWindow(every: 30s, fn: mean, createEmpty: false)
  |> keep(columns: ["_time", "site", "zone", "device_id", "_value"])
```

Each device is normally a separate group because tags belong to the Flux **group key**. Therefore:

| `device_id` | Window `_time` | `_value` | Meaning |
|---|---|---:|---|
| `s-01` | 00:00:30Z | 31.0 | Mean (30 + 32) / 2 °C |
| `s-02` | 00:00:30Z | 35.0 | Mean (34 + 36) / 2 °C |

`aggregateWindow()` uses `_stop` as the output `_time` by default, so **00:00:30Z is the window end time**, not a new sensor sample. A query for "mean across all HCM devices" must explicitly **regroup**; do not assume the query above merges both devices into one.

### Step 5 — Group by Site Instead of Device

```flux
from(bucket: "schema_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:00:30Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.site == "hcm"
  )
  |> group(columns: ["site", "_measurement", "_field"])
  |> aggregateWindow(every: 30s, fn: mean, createEmpty: false)
  |> yield(name: "hcm_sample_mean")
```

With the four HCM **samples** (30, 32, 34, 36), the site mean is **33°C**. This is the **mean of samples in the window**, not inherently an equal-weight average across devices if one device sends more samples than another. If you need "equal weight per device," first compute each device's mean, then compute the mean across devices as required; pay attention to grouping and timestamps when building the pipeline.

### Step 6 — Detect Samples Exceeding 35°C

```flux
from(bucket: "schema_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> filter(fn: (r) => r._value > 35.0)
```

In the lab dataset, there is **one** sample exceeding 35°C: `s-02` at **00:00:10Z** with a value of **36.0°C**. This query **does not generate notifications**; production alerting also requires periodic evaluation, missing-data handling, deduplication/suppression of repeat alerts, and notification delivery appropriate to your InfluxDB version.

## 8. Lab 2: Designing Raw and Rollup Buckets for Production

For a real system with organization `plant-ops`, create buckets with separate retention periods:

```bash
influx bucket create --org "$INFLUX_ORG" \
  --name env_raw_14d --retention 14d

influx bucket create --org "$INFLUX_ORG" \
  --name env_5m_180d --retention 180d

influx bucket list --org "$INFLUX_ORG"
```

These are **initial provisioning commands**, not commands to re-run repeatedly once the buckets already exist.

### 8.1 From Raw to Rollup: Without Losing Key Statistics

A sensible rollup representation:

```text
env_sensor_5m,site=hcm,zone=cold_a,device_id=s-01 temperature_c_mean=31.0,temperature_c_max=32.0,temperature_c_count=2i 1704067230
```

Assume the end timestamp is **00:00:30Z** with `precision=s`. Only two raw points were used, so `count=2`. In production with a 10-second cadence and a full window, expected `count` is typically 30, though it can be lower due to dropouts.

Choosing these fields answers multiple needs at once:

- **Mean:** trend reporting.
- **Max:** querying observed peaks; suitable for checking threshold breaches after raw data expires.
- **Count:** reveals data completeness and can serve as weights when combining means.
- If exact multi-window re-aggregation is required, you can add **sum** and **min**, or an appropriate statistics/histogram set.

**Caution:** `mean(mean_5m)` across windows with different `count` values is not always the mean of all samples. To obtain a true time-weighted average when samples are irregular, you need a dedicated method based on sample semantics and durations; plain `mean` does not automatically apply time weighting.

### 8.2 Flux Prototype to Inspect Mean/Max/Count from Raw

Assume recent data resides in bucket `env_raw_14d` with timestamps recent enough to fall within the query range:

```flux
base = from(bucket: "env_raw_14d")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )

base
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> yield(name: "temperature_c_mean")

base
  |> aggregateWindow(every: 5m, fn: max, createEmpty: false)
  |> yield(name: "temperature_c_max")

base
  |> aggregateWindow(every: 5m, fn: count, createEmpty: false)
  |> yield(name: "temperature_c_count")
```

This example uses **InfluxDB 2.x Flux** to compare results; it **does not automatically write** to the rollup bucket. To produce periodic rollups, build a **Flux task** with `aggregateWindow()` and `to(bucket: "env_5m_180d", org: "plant-ops")`, mapping `_field` to distinct statistic names (`temperature_c_mean`, `temperature_c_max`, `temperature_c_count`) and using a stable rollup measurement `env_sensor_5m`.

An illustrative pipeline writing **mean** from the raw range using `to()`:

```flux
from(bucket: "env_raw_14d")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
  |> set(key: "_measurement", value: "env_sensor_5m")
  |> set(key: "_field", value: "temperature_c_mean")
  |> to(bucket: "env_5m_180d", org: "plant-ops")
```

**This is an illustrative write pipeline**, not a complete production task: it scans the last 1 hour and rewrites windows that may still be open or changing. A real production schedule must ensure **completed windows**, consider **offset**, allow late-arriving data, perform controlled recomputation, and monitor failures before running automatically on a schedule. Additional pipelines are also needed for `max`/`count`, plus a token/task identity authorized to read raw and write rollup.

### 8.3 Late-Arriving Data and Backfill Policy

If a sensor loses connectivity for 20 minutes, measurements recorded during the outage may be written to raw **after the rollup task has already computed the corresponding window**. Therefore:

1. Define the **maximum acceptable lateness**.
2. Choose an appropriate schedule and `lookback` window; avoid processing a window only once and assuming it is "final."
3. When recomputing, ensure rollup data is not double-counted; verify point replacement rules by measurement + tag set + timestamp.
4. Monitor task execution schedules, missing windows, actual `count` values, latency, and write errors.
5. Complete downsampling **before raw data is purged by retention**; have a recovery path if the task fails for several consecutive days.

If long-term **auditing of every original event** is required, a bucket keeping only mean/max/count rollups is insufficient. You must retain raw records for the required duration or use a dedicated storage tier with suitable cost and governance.

## 9. Telegraf and Metadata at the Ingestion Edge

Telegraf helps collect and ship data to InfluxDB 2.x, but **interval settings alone do not make a schema good**. Example configuration:

```toml
[agent]
  interval = "10s"
  flush_interval = "30s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

# Configure inputs for actual sources depending on sensor/plugin.
# Example if collecting CPU metrics:
[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  organization = "plant-ops"
  bucket = "ops_metrics_7d"
  token = "$INFLUX_WRITE_TOKEN"
```

**Practical note:** `inputs.cpu` illustrates agent collection cadence and emits the `cpu` measurement—it does **not** produce `env_sensor` data as in the sensor design. Accordingly, this example routes output to `ops_metrics_7d` (which must be created beforehand with a write-authorized token). Collecting sensor data requires an appropriate input (MQTT, HTTP, file, or custom plugin), normalizing tags/fields, and routing output to `env_raw_14d` according to the chosen data policy.

Checks to verify at the ingestion edge:

- Do payloads use **consistent units**? Mixing °C and °F in one field produces wrong means.
- Do sources send an **event timestamp**? If the parser/agent assigns collection time, `_time` carries a different meaning.
- Are tags normalized against a site/zone/device catalog, or turned into arbitrary strings?
- Does the token have **write** permission scoped to the right bucket? Do not use operator/all-access tokens unnecessarily.
- Are there metrics for **buffer drops, retries, flush lag, and ingestion errors**?
- Are field types consistent across writes (e.g., never float in one batch and string in another)?
- Is timestamp resolution fine enough to distinguish samples in the same series, especially for sources emitting multiple samples per second?

## 10. Pre-Deployment Schema Test Criteria

A test suite should not merely verify that "write returned HTTP 204"—it must prove that **business questions are answered accurately**.

| Check Item | Test Data | Acceptance Criteria |
|---|---|---|
| Filter by device/site | Two sites, three devices, same and different timestamps | Returns only the selected device/site |
| Mean and max | A window containing 20, 20, 50, 50 | Mean = 35; max = 50; count = 4 |
| Windowing | Points exactly at window start/end | Clearly verify inclusive `start` and exclusive `stop` in `range()` |
| Timestamp format | Known s/ms epoch and RFC3339 | `_time` matches UTC; no 1970 points from wrong precision |
| Dropped samples | Missing 18/30 points | Coverage = 40% and not displayed as "0°C" |
| Late-arriving data | Backfill after rollup task | Recompute plan or clear incomplete status exists |
| Duplicate points | Same measurement, tags, timestamp, field | Understand OSS 2.x merge/replace policy |
| Cardinality | Add new devices and request ID tag | Cardinality is measured and within reasonable bounds |
| Permissions | Telegraf write token, dashboard read token | No permissions granted beyond need |
| Retention | Raw 14 days, rollup 180 days | 90-day queries read rollup; backfill obeys policy |

### 10.1 Two Queries Representing Two Needs

**15-minute detailed dashboard** — reads the raw bucket:

```flux
from(bucket: "env_raw_14d")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c" and
    r.device_id == "s-01"
  )
  |> sort(columns: ["_time"])
```

**90-day long-term trend** — reads the aggregated bucket:

```flux
from(bucket: "env_5m_180d")
  |> range(start: -90d)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor_5m" and
    r._field == "temperature_c_max" and
    r.site == "hcm"
  )
  |> aggregateWindow(every: 1h, fn: max, createEmpty: false)
```

The second query preserves the meaning **max of observed points in each hour** provided the rollup actually stored complete 5-minute max values. Using `fn: mean` over 5-minute max values yields the **mean of maxes**, not the mean of raw data. You must understand units and aggregation semantics across every tier.

## 11. Distinguishing InfluxDB 1.x, 2.x, and 3.x During Design

| Point of Attention | InfluxDB 1.x | **InfluxDB OSS 2.x (this lesson's example)** | InfluxDB 3.x |
|---|---|---|---|
| Data lifecycle | Database + retention policy | **Organization → bucket with retention** | Database/tables per 3.x engine; retention per 3.x mechanisms |
| Source naming model | Measurement, tag, field, timestamp | Measurement, tag, field, timestamp | Table/tag/field/time per 3.x engine |
| Querying | InfluxQL; Flux in certain configs | **Flux** via `/api/v2/query`; InfluxQL compatibility when configured | **SQL/InfluxQL** primary, does not run 2.x-style Flux tasks directly |
| Writing data | v1 `/write` API | **`/api/v2/write`**, token/org/bucket | v3 API or compatibility API depending on product |
| Cardinality | Important for TSM engine | **Very important** for tag/series index | Different index/columnar architecture, different limits and guidance |
| Retention `0` | Depends on RP configuration | **Infinite** in OSS 2.x | **Do not infer `0` means infinite**; verify exact 3.x behavior |

**Do not copy performance conclusions verbatim from 2.x to 3.x.** In particular, InfluxDB 3 Core uses a storage/index architecture different from TSM; column limits, tag design, and query priorities can differ. Flux is in maintenance mode and is not the default query language of InfluxDB 3. This lesson illustrates a sound design process for **OSS 2.x**; when upgrading, re-verify schemas, tasks, queries, and specific APIs.

## 12. Practice Exercises

### Exercise A — From Questions to Schema

A company has 500 vibration sensors with these requirements:

- View current vibration value per machine.
- Detect vibration spikes lasting 1 second.
- Inspect detailed data for 7 days.
- View hourly maximum trends for 1 year.

**Task:** Propose measurement, tags/fields, a strategy to capture 1-second spikes, and raw/rollup retention. Explain why sampling every 60 seconds and computing `max` in InfluxDB does not guarantee catching 1-second spikes.

**Hint:** Tags `machine_id`, `site`; field `vibration_rms_mm_s` or defined physical quantity field; peak/event data if supported by the sensor; 7-day raw; windowed max rollup with long retention. Confirm sensor cadence before scheduling Telegraf.

### Exercise B — Cardinality and Identifiers

There are 120 devices, three stable fields, and two controlled site/zone tags. A developer proposes a unique `sample_uuid` tag on every measurement for fast sample lookup.

**Task:** Describe the impact on InfluxDB 2.x cardinality, propose how to store secondary IDs, and state what criteria would require querying IDs in another system. **Core answer:** A unique UUID creates a new tag set for most points; a field or log/trace store is usually more appropriate for unique IDs.

### Exercise C — Is a 5-Minute Mean Sufficient for Alerting?

In a window with four values `20, 20, 50, 50°C`, if the system only stores `mean = 35°C`, can it answer "did it ever exceed 45°C" after raw data is deleted? **No.** You must store max, threshold-breach events, or raw data.

### Exercise D — Point Volume

200 sensors, one point with four fields every **15 seconds**, 30-day raw, 5-minute rollup with one point per sensor per window.

- Raw per day: \(200\times 86400/15=\mathbf{1\,152\,000}\) points.
- 30-day raw: **34,560,000 points** assuming full samples.
- Rollup per day: \(200\times 288=\mathbf{57\,600}\) points.
- Why does point ratio not equal storage size ratio? **Answer:** field count, indexes, compression, cardinality, missing data, and storage engine mechanics.

### Exercise E — Lateness and Rollup Recomputation

A sensor backfills a point into the 11:00–11:05 window **at 11:20** after the 11:06 task already generated the rollup. Design **lookback** criteria, a recomputation schedule, duplicate controls, and tests so the 90-day report stays accurate.

### Exercise F — Choosing Sources for Two Queries

- "What was the temperature at 12:03:17 two days ago?" → requires **raw** (if a corresponding sample exists; any interpolation must be explicit).
- "What was the hourly peak temperature at site HCM three months ago?" → can use **max rollup** (if retained completely and accurately).
- "How many times did the door open this week?" → requires **events/counter increase**; do not infer from `count` of polling samples.

## 13. Repeatable Design Process for Real Projects

1. **Document 5–10 business queries** with time ranges, filters, groupings, metrics, and SLAs.
2. **Define quantities and units**; distinguish gauge, counter, event, histogram, and duration; define event time.
3. **Design stable measurements**, tags for filtering/grouping, and fields for values to compute; do not put dynamic data into keys/measurements.
4. **Choose measurement interval based on the variations to capture**; distinguish sampling, collection, flush, and aggregation; document missing/late data handling.
5. **Separate raw and rollup data by lifecycle**; pick statistics that preserve long-term questions (mean + count/sum, max, min, events...).
6. **Estimate points, cardinality, storage, and cost**, then test-ingest realistic data to measure latency.
7. **Run verification queries** for boundary values, timestamp precision, site/device, missing data, threshold breaches, backfill, and least-privilege tokens.
8. **Maintain a schema specification**: measurement names, field keys, units, tags and value ranges, timestamp semantics, cadence, retention, and version-compatible changes.
9. **Continuously measure operational metrics**: ingestion throughput, cardinality, read/write latency, drop/retry rate, coverage, and downsampling schedule health.

**Most important principle:** A good time-series schema does not merely "store data." It must **preserve the exact information needed to answer questions**, at the **required resolution**, for the **committed retention period**, with **controllable cost and reliability**.

### Official Documentation by Version

- [InfluxDB OSS 2.x — Schema design: design to query, tags and fields](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/schema-design/).
- [InfluxDB OSS 2.x — Resolve high series cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/).
- [InfluxDB OSS 2.x — Series, series key, field, and tag (glossary)](https://docs.influxdata.com/influxdb/v2/reference/glossary/).
- [InfluxDB OSS 2.x — Create a bucket and retention period](https://docs.influxdata.com/influxdb/v2/admin/buckets/create-bucket/) and [data retention mechanics](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [InfluxDB OSS 2.x — Downsample data with Flux tasks](https://docs.influxdata.com/influxdb/v2/process-data/common-tasks/downsample-data/).
- [Flux — aggregateWindow()](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/), [group()](https://docs.influxdata.com/flux/v0/stdlib/universe/group/), [to()](https://docs.influxdata.com/flux/v0/stdlib/influxdata/influxdb/to/).
- [Telegraf — Agent configuration](https://docs.influxdata.com/telegraf/v1/configuration/) and [InfluxDB v2 Output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
- [InfluxDB 3 Core — Schema design considerations](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/schema-design/) and [Flux maintenance mode](https://docs.influxdata.com/flux/v0/future-of-flux/).
