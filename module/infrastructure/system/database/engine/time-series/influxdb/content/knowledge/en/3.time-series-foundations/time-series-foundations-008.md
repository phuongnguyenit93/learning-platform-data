# Distinguishing Gauges, Cumulative Counters, and Events

> **Chapter:** Time-Series Foundations. **Scope:** Time-series data for metrics, sensors, and events in InfluxDB. Practical examples use **InfluxDB OSS 1.8.x / InfluxQL / line protocol** syntax and explicitly highlight principles applicable to other InfluxDB generations. Commands such as `CREATE DATABASE`, `CREATE RETENTION POLICY`, and `NON_NEGATIVE_DERIVATIVE` shown here are **not** copy-pasteable syntax for InfluxDB 3.x SQL or InfluxDB 2.x Flux.

## 1. Why Classify Data Before Storing It?

Three data points can each contain a number and a timestamp yet answer three entirely different questions:

- **Gauge:** "What is the value at the moment of observation?" Examples: current temperature, active requests in flight, RAM currently in use.
- **Cumulative counter:** "How much has accumulated since an initialization point?" Examples: total requests served, total network bytes received, total kWh consumed.
- **Event:** "What happened and when did it occur?" Examples: a release deployment, a device disconnect, a specific failed request, an alert firing.

Taking the `MEAN` of cumulative total requests does not yield requests/second. Calling `DIFFERENCE` on temperature yields **temperature change**, not current temperature. Representing a deployment as a gauge of "deployment count" loses both the exact timestamp and payload details of each occurrence. Proper classification drives the right schema, aggregations, time windows, retention, and alerting.

### 1.1. Learning Objectives

Upon completing this lesson, you will be able to:

1. Identify gauges, cumulative counters, and events by their **semantics**; distinguish raw measurements from window-derived metrics.
2. Compute increments and rates from counters, detect resets/wraps, and explain why `COUNT` on counter samples does not count requests.
3. Model all three types using InfluxDB measurements, tags, fields, and timestamps; understand duplicate-point collisions and tag cardinality.
4. Run a lab with fixed timestamps and data comparing `MEAN/LAST`, `NON_NEGATIVE_DERIVATIVE`, and `COUNT` in InfluxQL 1.x.
5. Select collection, downsampling, and alerting strategies matched to each data type.

### 1.2. Quick Comparison Table

| Question | Gauge | Cumulative Counter | Event |
|---|---|---|---|
| What is recorded | A state or level measured at `t` | A monotonically growing total within a lifecycle | A discrete occurrence with timestamp and attributes |
| Example | `temperature_c=29.0`, `queue_depth=12i` | `requests_total=160i`, `bytes_recv=9000i` | `kind=deploy`, `success=true` |
| Behavior over time | Can rise, fall, or stay flat | Never decreases **within the same lifecycle**; can reset/wrap | Each event is an independent occurrence |
| Useful queries | `LAST`, `MIN`, `MAX`, `MEAN`, percentiles when meaningful | Delta, rate per second, growth over interval | Event count per window, filtering by type, chronological trace |
| Common misinterpretations | Treating missing readings as 0; summing across instants | Treating raw counter value as throughput; ignoring resets | Treating "0 events" as proof the pipeline is healthy |
| Sample alert | Temperature above 35 °C continuously for 5 minutes | Error rate rises or error ratio exceeds threshold | Failed deployment event or sudden spike in event count |

**Decision rule:** If a new reading **replaces** the observed state, it is usually a gauge. If it **adds onto** the previous value since a device or process started, it is usually a counter. If each record describes **one discrete thing happening**, it is an event. Field names or integer/float types **do not automatically determine** semantics.

```mermaid
flowchart TD
    A["What is being observed?"] --> B{"One discrete occurrence?"}
    B -->|Yes| E["Event: record each occurrence + timestamp"]
    B -->|No| C{"Accumulates from a starting point?"}
    C -->|Yes| D["Cumulative counter: compute delta/rate"]
    C -->|No| F["Gauge: read last/min/max/mean"]
    D --> G["Check resets, missing samples, units"]
    E --> H["Count per window and preserve context"]
    F --> I["Check sampling cadence and staleness"]
```

## 2. Gauge: Magnitude at Observation Time

Suppose a sensor measures room temperature. Sample `g(tᵢ)` at `tᵢ` is in °C. It may read 29 °C at 10:00, 30 °C at 10:01, and 28.5 °C at 10:02. New values need not exceed prior values and do not accumulate.

Common gauges:

- **Sensors:** temperature, humidity, pressure, water level, voltage.
- **Infrastructure:** CPU usage %, RAM in use, free disk space, open connections, messages sitting in a queue.
- **State:** `door_open=true`, `service_healthy=false`, or clearly encoded device states.

Technical note: `cpu_usage_percent` is typically **computed by an agent over a measurement interval** from differences in CPU tick counters. Once emitted as a percentage, it behaves as a utilization sample (*window-derived gauge*), even though the underlying raw source was a counter. Likewise, `requests_per_second` is a derived rate, not a cumulative counter. Always classify by **the meaning and unit of the emitted value**, not the raw internal source.

### 2.1. Choosing Aggregations for Gauges

| Aggregation | Meaning | When to Use |
|---|---|---|
| `LAST` | Most recent value **within the query range** | Recent state, device status panels |
| `MIN` / `MAX` | Floor / peak within the interval | Peak temperature, peak load, lowest battery level |
| `MEAN` | Average of **observed samples** | Samples are roughly evenly spaced and averaging makes sense |
| `PERCENTILE` | Distribution quantile of samples | Distribution of readings; requires understanding sampling and statistical meaning |
| `COUNT` | Number of samples with values | Monitoring sampling cadence, **not** summing the quantity |

With a steady 10-second cadence, the sample mean approximates the time-weighted average reasonably well. With irregular samples, arithmetic mean skews: 20 °C held for 59 minutes and 30 °C held for 1 minute with one sample each yields `MEAN = 25 °C`, whereas the time-weighted mean (assuming values hold until the next sample) is approximately **20.17 °C**. Irregular data requires well-founded interpolation/hold assumptions and time-weighted averaging; plain InfluxQL `MEAN` does not compute this automatically.

### 2.2. Gauges and Missing Intervals

At 10:00 the sensor reads `temperature_c=29`, then stops transmitting. A `LAST` query at 11:00 can still return `29` if the query window spans the old sample. That **does not prove** temperature at 11:00 is still 29 °C. Dashboards and alerts must inspect **timestamp freshness** or a separate heartbeat/telemetry health signal.

Similarly:

- `fill(0)` on a gauge can fabricate a drop to 0 that **never occurred**.
- `fill(previous)` draws a continuous line but can hide connectivity failures.
- Keeping `MAX` temperature during downsampling preserves overheating signals, whereas keeping only `MEAN` can erase a dangerous spike.

**Mental model:** A gauge is a *snapshot of state* at measurement time; an old photo does not prove the current state.

## 3. Cumulative Counter: Monotonically Growing Total in a Lifecycle

A counter tracks total units produced since an initialization time. For instance, `requests_total=100` means the process has served 100 requests **since the counter started**, not 100 requests in the last minute. `bytes_recv=9000` means 9,000 cumulative bytes, not 9,000 bytes/second.

Within a single lifecycle without resets, for two consecutive samples `C(tᵢ₋₁)` and `C(tᵢ)`:

```text
delta   = C(t_i) - C(t_(i-1))          [requests or bytes]
rate    = delta / (t_i - t_(i-1))     [requests/sec or bytes/sec]
```

If the second sample occurs 60 seconds after the first and the counter increases from 100 to 160:

```text
delta = 160 - 100 = 60 requests
rate  = 60 / 60 = 1 request/sec
```

If those same 60 requests occurred over 30 seconds, the rate is 2 requests/sec. Therefore, **never divide delta by "sample count"**; divide by the actual elapsed time between samples or the defined window duration.

### 3.1. Timeline with a Reset

A service emits `requests_total` every minute:

| UTC Time | `requests_total` | Raw Delta | Valid Rate Conclusion |
|---|---:|---:|---|
| 00:00 | 100 | No prior sample | Undefined |
| 00:01 | 160 | +60 | 1.00 req/s |
| 00:02 | 175 | +15 | 0.25 req/s |
| 00:03 | 10 | −165 | **Cannot be interpreted as −2.75 req/s**; suspect reset |
| 00:04 | 40 | +30 | 0.50 req/s if in the same lifecycle starting at 00:03 |

```mermaid
flowchart LR
    A["00:00 C=100"] -->|"+60"| B["00:01 C=160"]
    B -->|"+15"| C["00:02 C=175"]
    C -->|"C drops"| D["00:03 C=10; reset?"]
    D -->|"+30"| E["00:04 C=40"]
```

Counters can drop back to 0 due to **process restarts**, device reboots, exporter memory resets, instance replacements, or integer overflow (*wrap-around*). A counter must be scoped per individual source such as `instance` or `device`; merging multiple processes into one series before handling resets causes false spikes.

Minimum rules when a new counter reading is smaller than the previous one:

1. Never interpret a negative delta as "un-serving requests".
2. Cross-check restart times, `process_start_time` if available, device generations, and related logs/events.
3. Without knowing how much the counter rose **before the reset and during any missed gap**, you cannot recover the exact total requests solely from the two values.
4. If exact per-window transaction totals are mandatory, instrument the source with increments/deltas, event logs, or a reset-aware ingestion pipeline.

InfluxQL's `NON_NEGATIVE_DERIVATIVE` suppresses **negative rates** from counters, but **cannot infer increments missed across a reset**. Plain `DERIVATIVE` emits negative rates at resets; depending on the case, that negative rate signals a lifecycle reset or data issue rather than negative throughput.

### 3.2. How Does a Counter Differ from a "Windowed Count"?

| Value Name | What Is It Usually? | Why? |
|---|---|---|
| `requests_total=160` | Cumulative counter | Accumulated since process startup |
| `requests_last_minute=60` | **Windowed delta/count** | Count within one minute; can rise or fall across windows; not monotonic |
| `request_rate_rps=1.0` | **Derived rate** | Unit is requests/sec; not a cumulative sum |
| `active_requests=12` | Gauge | Concurrent open requests; can rise or fall |
| `energy_total_kwh=1200` | Cumulative counter | Accumulated energy per device/starting baseline |
| `power_watts=550` | Gauge | Instantaneous power; integrate over time to estimate energy |

The word `count` in a field name does not guarantee a cumulative counter. Ask **whether the value resets every window**, **what its unit is**, **who owns the counter lifecycle**, and **what the sampling interval is**. A field `error_count=3` might mean total errors since startup or errors in just the last 60 seconds; each requires completely different queries.

### 3.3. Missing Samples and Summing Counters Across Instances

Between 00:00 and 00:03, if only two counter samples exist—100 and 280—we know 180 units occurred **assuming no reset**, and the 3-minute average rate is 1 unit/sec. We **do not know** how many requests fell into each individual minute. Never distribute deltas uniformly when investigating spikes or short-window alerts.

When computing total requests/sec across multiple instances, the valid order is: **compute per-instance rate → sum valid rates**. Taking `SUM(requests_total)` across instances that start and stop at different times and then differentiating the sum causes scale-outs, scale-ins, or restarts to trigger phantom spikes or drops. Query engine limits determine how this is written; sometimes a pre-aggregation pipeline emitting normalized rates or deltas is cleaner than a short InfluxQL query.

## 4. Event: A Discrete Occurrence on the Timeline

An event records a single occurrence, such as "deployed release `v1.4.2` at 10:02:30", "device `thermo-01` disconnected at 10:03:00", or "payment failed at 10:03:12". Events typically carry:

- **Occurrence timestamp:** `event_time` (normally stored as the primary timestamp).
- **Event type:** `kind=deploy`, `kind=disconnect`, `kind=payment_failed`.
- **Low-cardinality context:** `service`, `environment`, `site`, or `device`.
- **Payload:** version, error code, success flag, message, request ID, or link to logs/traces.

A boolean field alone does not make something an event. `door_open=true` sampling whether a door is open is a **state gauge**; `door_opened` emitted when the door transitions from closed to open is an **event**. Likewise, each failed request can be an event; **cumulative** errors are a counter; errors **in 5 minutes** are a derived count obtained by counting events per window.

### 4.1. Counting Events per Window

For a half-open window `[t_start, t_end)`, the event count is **the number of records whose event_time falls within the window**. Inclusive start and exclusive end prevent double-counting events sitting right on boundaries between adjacent windows.

For events at 00:00:30, 00:01:15, and 00:03:10, grouped by minute:

| UTC Window | Event Count |
|---|---:|
| [00:00, 00:01) | 1 |
| [00:01, 00:02) | 1 |
| [00:02, 00:03) | 0 |
| [00:03, 00:04) | 1 |

Total is **3 events in 4 minutes**, yielding an overall *average rate* of 3/240 = **0.0125 events/sec**. However, that average conceals inter-event spacing and bursts within a specific second.

When events carry a `duration_ms` field (e.g., completed requests or jobs), you can also analyze latency distributions per occurrence. **Counting events** and **averaging durations** are two distinct operations over the same measurement.

### 4.2. Right Timestamp, Right Event Identity

Distinguish:

| Timestamp | Meaning |
|---|---|
| **Event time** | When the event actually occurred on the device/application |
| **Ingest time** | When InfluxDB received/assigned a timestamp to the data |
| **Processing time** | When a job, dashboard, or alerting engine processed the data |

If a sensor loses connectivity for 10 minutes and backfills, a "power outage" event at 10:00 must not be plotted as "power outage at 10:10" simply because the server received it then. When clients supply timestamps, enforce NTP clock sync and clear time-zone rules. For backfilled events, retention and alerting logic must account for late arrivals.

In InfluxDB 1.x line protocol, **measurement + tag set + timestamp** uniquely identifies a point in a series. Writing two events with the same triple **merges fields**, with later writes overwriting colliding field keys. Placing `event_id` in a **field** does not distinguish two points sharing the same series and timestamp. Use sufficient timestamp resolution and explicit point-identity design; if every event must be preserved with unique IDs, strict ordering, or exactly-once guarantees, pair InfluxDB with a dedicated event/log store. Avoid solving collisions by putting per-event UUIDs into tags without evaluating cardinality first.

## 5. Representing All Three Data Types in InfluxDB

InfluxDB structures time-series data using **measurements**, **tags**, **fields**, and **timestamps**. All three types can use line protocol, while naming and queries should reflect their true semantics.

### 5.1. Three Line Protocol Samples

```text
# Gauge: current temperature from a sensor.
room_temp,device=thermo-01,site=hcm celsius=29.0 1735689600000000000

# Counter: cumulative requests of an instance since startup.
http_requests,instance=api-01,service=checkout requests_total=100i 1735689600000000000

# Event: a single application deployment.
operation_event,environment=prod,kind=deploy,service=checkout occurred=1i,success=true,release="2025.01.01-a" 1735689630000000000
```

Lines starting with `#` above are **illustrative comments**, not line protocol to send verbatim to `/write`. When ingesting, send only lines starting with the measurement name.

| Component | Gauge | Counter | Event |
|---|---|---|---|
| Measurement | `room_temp` | `http_requests` | `operation_event` |
| Tags | `device`, `site` | `instance`, `service` | `environment`, `kind`, `service` |
| Fields | `celsius=29.0` (float) | `requests_total=100i` (integer) | `occurred=1i`, `success=true`, `release="..."` |
| Timestamp | Measurement time | Counter read time | Event occurrence time |
| Query pattern | Last/max/mean in range | Delta/rate between samples | Count/filter/chronological list |

InfluxDB 1.x line protocol rules:

1. Every point needs **at least one field**; tag keys and values are strings. Fields can be float, integer, boolean, or string.
2. `100i` is an integer (suffix `i`); bare `100` without `i` is parsed as float in 1.x line protocol. String fields require double quotes like `release="v1"`.
3. Timestamps in these examples are Unix **nanoseconds** (UTC), starting at `2025-01-01T00:00:00Z`. When using HTTP API v1 with other units, pass `precision=s`, `ms`, etc.
4. Within the same measurement/shard in InfluxDB 1.x, keep field types consistent per field key; avoid writing `requests_total=100i` and later `requests_total=101.5`.
5. Tags are indexed for filtering/grouping. Pick bounded-cardinality tags like `service`, `region`, `instance`; never put request IDs, UUIDs, or parameterized URLs into tags unnecessarily, as doing so explodes **series cardinality**.

### 5.2. Do Not Confuse Storage Shape with Semantics

A measurement named `room_temp` does not automatically "know" `celsius` is a gauge. Likewise, `http_requests` does not automatically "know" `requests_total` is a counter. InfluxDB stores points by timestamp; **schema designers and query authors** are responsible for preserving units and semantics.

Suppose two hosts report CPU usage: one emits `usage_percent=40` and the other emits `usage_ratio=0.40`. Summing or averaging both fields as if they shared units produces wrong results. Standardize **names, units, calculation windows, sources, and reset semantics** before building dashboards or alerts.

## 6. InfluxDB 1.8.x Lab: Observing Three Distinct Operations

**Environment:** A test InfluxDB OSS 1.8.x instance at `http://localhost:8086` with the `influx` v1.x CLI. Examples assume database `ts_kind_lab` does not yet exist and the CLI user can create databases and retention policies. If authentication is enabled, use an account with sufficient privileges.

The lab uses fixed timestamps from **2025-01-01 UTC** for repeatable verification. Because these timestamps are in the past, create a dedicated **`DURATION INF`** (infinite) retention policy for the lab database. Writing past points into a 7-day RP causes the server to reject or expire them; that would break this fixed-date lab. Real environments should use finite retention suited to incoming data.

### 6.1. Create the Lab Database and Retention Policy

Launch the CLI from your OS shell:

```bash
influx -precision rfc3339
```

At the InfluxDB CLI `>` prompt, run **one statement per line**:

```sql
CREATE DATABASE "ts_kind_lab"
USE "ts_kind_lab"
CREATE RETENTION POLICY "lab_infinite" ON "ts_kind_lab" DURATION INF REPLICATION 1 DEFAULT
SHOW RETENTION POLICIES ON "ts_kind_lab"
```

Verify `lab_infinite` shows `default=true` and infinite duration. Depending on configuration, an `autogen` RP may also exist; the lab uses `lab_infinite` as default. In single-node InfluxDB OSS 1.x, `REPLICATION 1` is required RP syntax and does not provide clustering/HA.

### 6.2. Write Four Gauge Samples

The `INSERT` CLI command accepts **line protocol**, with nanosecond timestamps at the end:

```sql
INSERT room_temp,device=thermo-01,site=hcm celsius=29.0 1735689600000000000
INSERT room_temp,device=thermo-01,site=hcm celsius=30.0 1735689660000000000
INSERT room_temp,device=thermo-01,site=hcm celsius=28.5 1735689720000000000
INSERT room_temp,device=thermo-01,site=hcm celsius=29.5 1735689780000000000
```

These correspond to `00:00, 00:01, 00:02, 00:03` UTC. Verify:

```sql
SELECT "celsius" FROM "lab_infinite"."room_temp" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' ORDER BY time ASC

SELECT MEAN("celsius") AS "mean_c" FROM "lab_infinite"."room_temp" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' GROUP BY time(2m), "device" fill(none)

SELECT LAST("celsius") AS "last_c" FROM "lab_infinite"."room_temp" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' GROUP BY "device"
```

Expected results:

- Mean for `[00:00, 00:02)` is `(29 + 30)/2 = 29.5 °C`.
- Mean for `[00:02, 00:04)` is `(28.5 + 29.5)/2 = 29.0 °C`.
- `LAST` across the range returns `29.5 °C` from the 00:03 sample. This is **the latest sample in the historical dataset**, not today's temperature.

Note: the timestamp on `GROUP BY time(2m)` results is the window start time, not when a sensor emitted a reading equal to the mean.

### 6.3. Write a Counter Containing One Reset

```sql
INSERT http_requests,instance=api-01,service=checkout requests_total=100i 1735689600000000000
INSERT http_requests,instance=api-01,service=checkout requests_total=160i 1735689660000000000
INSERT http_requests,instance=api-01,service=checkout requests_total=175i 1735689720000000000
INSERT http_requests,instance=api-01,service=checkout requests_total=10i 1735689780000000000
INSERT http_requests,instance=api-01,service=checkout requests_total=40i 1735689840000000000
```

First inspect raw values:

```sql
SELECT "requests_total" FROM "lab_infinite"."http_requests" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:05:00Z' ORDER BY time ASC
```

Then compute non-negative rates per 1-minute window:

```sql
SELECT NON_NEGATIVE_DERIVATIVE(LAST("requests_total"), 1s) AS "requests_per_second" FROM "lab_infinite"."http_requests" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:05:00Z' GROUP BY time(1m), "instance" fill(none)
```

**InfluxQL 1.x syntax quirk:** When using `NON_NEGATIVE_DERIVATIVE` with `GROUP BY time()`, you must **nest an aggregate/selector function** such as `LAST("requests_total")`. The `1s` unit argument outputs per-second rates. Omitting the unit argument defaults to **the `GROUP BY time()` interval** (here 1 minute), making metric names misleading.

Across the steady 1-minute intervals, valid rate segments are:

| Observation Interval | Counter Before → After | Rate |
|---|---|---:|
| 00:00 → 00:01 | 100 → 160 | 1.00 req/s |
| 00:01 → 00:02 | 160 → 175 | 0.25 req/s |
| 00:02 → 00:03 | 175 → 10 | **Negative rate suppressed**; dropped due to reset |
| 00:03 → 00:04 | 10 → 40 | 0.50 req/s |

This demonstrates how InfluxQL handles **non-negative differences**; it cannot recover requests served across the restart boundary. Nor should you replace it with `MEAN("requests_total")`: averaging cumulative counter readings does not have units of requests/second.

**An intentionally wrong check:**

```sql
SELECT COUNT("requests_total") AS "samples" FROM "lab_infinite"."http_requests" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:05:00Z'
```

This query returns **5** because there are 5 counter samples, **not 5 requests**. This is a very common mistake when querying a measurement whose name mentions "requests".

### 6.4. Write Three Discrete Events

Three events with distinct timestamps:

```sql
INSERT operation_event,environment=prod,kind=deploy,service=checkout occurred=1i,success=true,release="2025.01.01-a" 1735689630000000000
INSERT operation_event,environment=prod,kind=deploy,service=checkout occurred=1i,success=true,release="2025.01.01-b" 1735689675000000000
INSERT operation_event,environment=prod,kind=rollback,service=checkout occurred=1i,success=false,release="2025.01.01-b" 1735689790000000000
```

These correspond to `00:00:30`, `00:01:15`, and `00:03:10` UTC. The `occurred=1i` field acts as a **presence marker on each event** so `COUNT` counts one point per occurrence; it is not a cumulative counter.

```sql
SELECT "occurred", "success", "release" FROM "lab_infinite"."operation_event" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' ORDER BY time ASC

SELECT COUNT("occurred") AS "events" FROM "lab_infinite"."operation_event" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' GROUP BY time(1m) fill(0)

SELECT COUNT("occurred") AS "deploy_events" FROM "lab_infinite"."operation_event" WHERE "kind" = 'deploy' AND time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' GROUP BY time(1m) fill(0)
```

Verification:

- `COUNT("occurred")` over all events yields 1, 1, 0, 1 across four consecutive 1-minute windows; total 3.
- Filtering `"kind" = 'deploy'` retains only the two deployments: window counts are 1, 1, 0, 0.
- `fill(0)` makes sense when measuring **events received in the window while knowing ingestion is healthy**. If transport drops events, a `0` in the database only indicates **no event observed**, not that zero real-world events occurred.
- For `COUNT` in InfluxQL 1.x, empty windows may already return 0 depending on `COUNT` behavior; `fill(0)` makes the presentation intent explicit, though it does not fix missing ingestion.

### 6.5. Inspect Schema and Verify Fields vs. Tags

```sql
SHOW MEASUREMENTS
SHOW FIELD KEYS FROM "room_temp"
SHOW FIELD KEYS FROM "http_requests"
SHOW FIELD KEYS FROM "operation_event"
SHOW TAG KEYS FROM "operation_event"
SHOW RETENTION POLICIES ON "ts_kind_lab"
```

Expect three measurements with `celsius`, `requests_total`, and `occurred/success/release` in their expected roles. `kind` is a tag so you can filter with `WHERE "kind" = 'deploy'` and group with `GROUP BY "kind"`; `release` in the example is a string field, suited for high-variability values.

**Never run `DROP DATABASE` in a shared environment.** The lab database has a dedicated name and infinite RP so historical points remain readable. When cleaning up, confirm you are in an isolated test environment with no other users' data.

## 7. Collecting with Telegraf and Cross-Generation Differences

Telegraf can collect **multiple semantic types** in the same interval. Example config collecting CPU and network inputs targeting InfluxDB **v1**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.net]]

[[outputs.influxdb]]
  urls = ["http://localhost:8086"]
  database = "ts_kind_lab"
  retention_policy = "lab_infinite"
```

This is a **lab sample config** (on a host where Telegraf supports those plugins); not all operating systems share identical network interface names. `inputs.cpu` typically emits **CPU usage %** computed per cycle from tick counters, which can be treated as a gauge. `inputs.net` emits per-interface byte/packet counters; for fields like `bytes_recv` and `bytes_sent`, compute rates over time to observe bandwidth rather than cumulative totals since boot. Check actual fields with `SHOW FIELD KEYS`, as plugin versions and settings vary.

To send application events, a collector can emit line protocol matching `operation_event` or use a dedicated log/event pipeline. In InfluxDB 1.x, writes hit HTTP `POST /write?db=...&rp=...` and InfluxQL queries hit `/query`. **Telegraf `outputs.influxdb` is the v1 output**; `outputs.influxdb_v2` uses a different configuration schema and API.

### 7.1. Separating Tooling Versions from Data Semantics

| Topic | InfluxDB 1.x (Lab) | InfluxDB 2.x | InfluxDB 3.x |
|---|---|---|---|
| Storage organization | Database + retention policy | Bucket scoped to org with retention | Database and retention per product/edition |
| Primary query API/language | InfluxQL and `/query` | Flux and/or InfluxQL compatibility depending on setup | SQL and InfluxQL per specific 3.x edition; never assume full 1.x syntax support |
| Inferring gauge/counter/event | Driven by meaning, timestamp, unit | Same principles, different function names/syntax | Same principles, use edition-appropriate functions/APIs |
| What to avoid | Taking `MEAN` of a cumulative counter as RPS | Assuming every bucket shares 1.x RP APIs | Copying 1.x `CREATE RETENTION POLICY` or InfluxQL CQs verbatim to 3.x SQL |

Alerting systems must understand metric semantics **whether using InfluxQL, Flux, or SQL**. No single rate, reset, or event-count query works unmodified across every InfluxDB generation; in particular, do not assume 1.x continuous queries exist identically across 3.x editions.

## 8. Designing Dashboards, Alerts, and Retention Policies

### 8.1. From Data Type to Visualization

| Data Type | Useful Chart / Output | Suggested Alert Rule | Mistakes to Avoid |
|---|---|---|---|
| Temperature gauge | Latest reading with freshness check, min/max/mean lines | `MAX(temp) > 35°C` over significant duration, paired with missing-data alert | `fill(0)` creating fake zero drops; stale `LAST` |
| Request counter | Per-instance RPS and valid summed RPS | Abnormal error ratio or RPS **over delta/rate** | Treating `requests_total` as RPS, ignoring resets |
| Network byte counter | Bytes/s (optionally × 8 for bits/s) | Throughput approaching link saturation | Averaging cumulative byte totals |
| Deployment event | Timeline markers, release log table | Immediate alert on `kind=deploy` and `success=false` | Looking only at total counts and losing version/context |
| App error event | Event counts per 1m/5m; drill down to logs/traces | Error count above threshold conditioned on traffic volume | Treating "zero events" as healthy when ingestion may be down |

**Error-ratio example:** With two counters `requests_total` and `errors_total` from the same service, the error ratio in a window should divide **new errors in that window / new requests in that window** (handling resets). Never divide two raw *cumulative counter totals* if you want the error ratio for the last 5 minutes. Under low traffic, require a minimum request count to avoid noisy alerts from a single error.

**Linking events and gauges:** When a `deploy` happens at 10:00, overlay a marker on `cpu_usage_percent` or `error_rate` charts. If a metric rises right after deployment, that is initially **temporal correlation**; further verification is needed to prove causation. Events supply change context; gauges and counters show post-change behavior.

### 8.2. Downsampling: Preserve the Right Math

Retaining raw high-resolution data long-term consumes disk; retention policies govern lifespan, while rollups require separate queries or pipelines (continuous queries in InfluxDB 1.x). However, rollup math depends on semantics:

| Type | Appropriate Rollup | Trade-Offs to Watch |
|---|---|---|
| Gauge | `MIN`, `MAX`, `MEAN`, `LAST`, sample count | Keeping only `MEAN` hides peaks; uneven sampling skews mean |
| Cumulative counter | Sum of valid deltas, average interval rate, reset flag, sample coverage | `MEAN(counter)` is not throughput; mid-window resets distort results if ignored |
| Event | `COUNT` by type/status and window; keep critical raw events | Deleting raw events loses payload, ordering, and forensic detail |

For real-time metrics, keep raw data in a short RP and rollups in a longer RP. When rolling up counters, handle resets **before** compressing into hourly totals; keeping only one counter reading at the end of each hour can erase traffic served before a mid-hour restart. For events, per-minute counts do not replace detailed records needed for forensics or audits.

**Mandatory operational control:** Monitor ingestion pipeline health independently (heartbeats, ingest lag, write errors, series counts, timestamp skew). A dashboard showing "no points" cannot tell a quiet system apart from broken telemetry.

## 9. Common Reasoning Mistakes

| Claim | Why It Is Wrong | Fix |
|---|---|---|
| "Counter 17,000 means 17,000 requests in one minute" | 17,000 may be the total since process startup | Compute delta/rate over the exact interval and per instance |
| "Counter dropped to 5 so the service served −200 requests" | Counter reset/wrapped; served requests cannot be un-served | Detect and split lifecycles; check restart logs |
| "`COUNT(requests_total)` = number of requests" | `COUNT` counts **samples with that field**, not request volume | Compute counter growth or count per-request events |
| "Any numeric field can use `MEAN`" | Averaging cumulative counters or event codes yields meaningless numbers | Identify units, semantics, and operators first |
| "One missing minute of temperature means 0 °C" | Missing observation does not mean measured 0 | Separate missing/stale from zero |
| "Counted 0 errors = guaranteed 0 errors occurred" | Collector might be dead, buffer full, or events delayed | Monitor pipeline health and data coverage |
| "Any row with `success=true` is an event" | Booleans can also be periodic status gauges | Ask whether the row represents a discrete occurrence or current state |
| "Putting `event_id` in a field prevents point collisions" | Fields do not change point identity (measurement + tags + timestamp) | Design timestamps/series carefully; consider a dedicated event store |
| "Rate = delta / 10 because agent runs every 10s" | Actual elapsed spacing varies under delays or dropped samples | Use observed timestamps to compute `Δt` |
| "Summing instance counters first and differentiating once is enough" | Instance restarts, terminations, and launches create false jumps | Compute per-instance rates first, then sum valid rates |

## 10. Applied Exercises and Solutions

### Exercise 1 — Classify and Choose Operations

An e-commerce service emits these fields:

1. `items_in_cart=3`, items currently in a cart.
2. `orders_total=7600`, total orders since process start.
3. `order_completed`, an event with `order_id` and timestamp.
4. `orders_last_5m=42`, orders completed in the last 5 minutes.
5. `battery_pct=87`, delivery device battery level.

**Solution:** (1) gauge; (2) cumulative counter; (3) event; (4) **windowed count**, not a cumulative counter; (5) gauge. For (2), compute rate/delta for new orders; for (3), count events per window; for (4), verify whether windows slide/overlap before summing values.

### Exercise 2 — Compute Rate and Detect Resets

`bytes_sent` for `device=edge-01` at 12:00:00, 12:00:20, and 12:00:50 is 1000, 3000, and 4500 bytes, respectively. Compute bytes/sec for both intervals and explain why dividing the second delta by 20 is wrong.

**Solution:** Interval 1: `(3000−1000)/20 = 100 bytes/s`. Interval 2: `(4500−3000)/30 = 50 bytes/s`. The last two samples are **30 seconds** apart, not 20. If the final reading were 100 bytes, investigate reset/wrap instead of reporting a negative rate.

### Exercise 3 — Write Correct Queries on the Lab

**Requirement A:** Find peak temperature per sensor in the loaded historical window.

```sql
SELECT MAX("celsius") AS "max_c" FROM "lab_infinite"."room_temp" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z' GROUP BY "device"
```

**Requirement B:** Count `rollback` events in the first 4 minutes.

```sql
SELECT COUNT("occurred") AS "rollbacks" FROM "lab_infinite"."operation_event" WHERE "kind" = 'rollback' AND time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:04:00Z'
```

**Requirement C:** Compute requests/sec from the counter in each 1-minute window.

```sql
SELECT NON_NEGATIVE_DERIVATIVE(LAST("requests_total"), 1s) AS "rps" FROM "lab_infinite"."http_requests" WHERE time >= '2025-01-01T00:00:00Z' AND time < '2025-01-01T00:05:00Z' GROUP BY time(1m), "instance" fill(none)
```

**Verification:** (A) max temperature 30.0 °C; (B) one rollback; (C) non-negative rates across non-reset intervals are 1.00, 0.25, and 0.50 req/s, with the reset interval yielding no valid non-negative rate.

### Exercise 4 — Spot the Schema Design Flaw

A team plans to write every HTTP request as `api,request_id=<UUID>,route=/orders/123 latency_ms=25`, then run `MEAN(latency_ms)` grouped by route. What is wrong?

**Suggested solution:** `request_id` has huge cardinality; `route=/orders/123` embeds a dynamic ID and creates unbounded tag values too. Use `route_template=/orders/:id` or a normalized route (if queries group by route), and store request IDs in fields, logs, or traces for drill-down. `latency_ms` is a measurement **per request event**, aggregatable via means/percentiles while staying distinct from a current-state gauge. At high throughput, prefer aggregated metrics/histograms paired with a trace store rather than turning every request into its own InfluxDB series.

## 11. Key Takeaways and Reference Documentation

1. A **gauge** represents a *level at an instant*; ask "what is it now, and what are min/max/mean?". Missing data and zero values are distinct cases.
2. A **cumulative counter** represents a *running total within a lifecycle*; ask "how much did it increase, and how fast?". Always differentiate over actual elapsed timestamps, check resets, and never confuse sample count with total units processed.
3. An **event** represents *a discrete occurrence*; ask "when did it happen, what type, how many times, in what context?". Preserve event time and evaluate duplicate-point collision, loss, and late-arrival risks.
4. **Rates and windowed counts** are **derived** quantities. They may be stored as numeric fields, which does not make them cumulative counters.
5. In InfluxDB, measurements, tags, fields, and timestamps are **storage primitives**; gauge/counter/event semantics live in source data and query design. Syntax varies across generations, while analytical principles remain unchanged.

Official documentation (specific to the InfluxDB 1.x lab):

- [InfluxDB OSS v1 — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/) — field types, timestamps, duplicate points, precision.
- [InfluxDB OSS v1 — InfluxQL functions](https://docs.influxdata.com/influxdb/v1/query_language/functions/) — `LAST`, `MEAN`, `COUNT`, `NON_NEGATIVE_DERIVATIVE`; nested aggregate requirement with `GROUP BY time()`.
- [InfluxDB OSS v1 — Explore data with InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/) — time filters, `GROUP BY time()`, `fill()`, tag grouping.
- [InfluxDB OSS v1 — Manage your database](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/) — databases, retention policies, `DURATION INF`.
- [InfluxDB OSS v1 — Write data](https://docs.influxdata.com/influxdb/v1/guides/write_data/) — CLI `INSERT` and HTTP `/write`.
- [Telegraf — Inputs](https://docs.influxdata.com/telegraf/v1/plugins/inputs/) and [Outputs](https://docs.influxdata.com/telegraf/v1/plugins/outputs/) — plugins and version-specific ingestion formats.