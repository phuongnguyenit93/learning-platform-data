# Measuring Throughput, Latency, and Completeness of the Write Pipeline

> **Chapter:** Data Ingestion. **Scope:** observing and evaluating InfluxDB ingestion quality for metrics, sensors, and events. This lesson centers on three operational questions: **how much data can be written per second, how long data takes to arrive, and how much expected data is actually recorded**. Primary examples use **InfluxDB OSS 2.x**, HTTP Write API v2, Telegraf, and Flux; Cloud and InfluxDB 3 differences are noted explicitly where applicable.

An endpoint returning HTTP 204 does not prove the ingestion pipeline is healthy. Batches may ship slowly, queues may grow, certain lines may be rejected, sensors may stop emitting, or late data may make dashboards appear missing. Proper assessment requires measuring **throughput**, **latency**, and **completeness** together across senders, collection agents, and storage.

## 1. Learning outcomes

After this lesson, you can:

1. Distinguish requests/s, points/s, field values/s, and bytes/s; pick the right throughput unit.
2. Measure batch send duration, event-to-collector lag, and time until data becomes queryable.
3. Use Telegraf `inputs.internal` to monitor `internal_agent`, `internal_gather`, and `internal_write`.
4. Compute expected point counts from reporting schedules and compare against observed counts per device/window.
5. Spot bottlenecks using buffer size, write duration, retries, rejected/dropped metrics, and HTTP responses.
6. Distinguish whole-batch errors from partial writes, synchronous OSS ACKs, and asynchronous Cloud ACKs.
7. Build dashboards/alerts for throughput, p95 latency, queue pressure, and completeness without confusing event timestamps with write times.

## 2. Three metrics answering three distinct questions

| Metric | Definition | Common units | Operational question |
|---|---|---|---|
| **Throughput** | Volume of data processed or stored per unit time | points/s, metrics/s, field values/s, bytes/s, requests/s | How much is the system handling? |
| **Latency** | Elapsed time from a defined start milestone to an end milestone | ms, s; p50/p95/p99 | How long does a batch or sample take to traverse the pipeline? |
| **Completeness** | Ratio of actually received data to expected data over the same scope | %, missing samples, gap duration | How many samples are missing or unacknowledged? |

Never substitute one metric for the other two:

- High throughput can coexist with high latency while draining a backlog.
- Low latency on successful requests hides requests dropped prior to sending.
- 100% completeness in a window can result from lowered expectations if expected schedules are not defined independently.
- HTTP 204 is a request ACK per product semantics; it never proves upstream sensors emitted every expected sample.

### 2.1 Distinguishing throughput units

One Telegraf metric normally serializes to one Line Protocol point, and one point can hold multiple fields. Therefore:

| Unit | What does it count? | Example |
|---|---|---|
| requests/s | HTTP write requests per second | 2 requests/s |
| points/s | Points sent/written per second | 1,200 points/s |
| metrics/s | Telegraf metrics routed to output per second | 1,200 metrics/s |
| field values/s | Field values inside points | 3,600 field values/s if each point has 3 fields |
| bytes/s | Payload bytes sent over the wire per second | 250 KB/s |

Suppose each request carries **600 points** and the client sends **2 requests/s**:

\[
\text{points/s}=600\times2=1.200.
\]

If each point carries 3 fields:

\[
\text{field values/s}=1.200\times3=3.600.
\]

Requests/s alone is **insufficient to derive points/s** without knowing batch size. When comparing two systems, explicitly state whether you count requests, metrics, points, field values, or bytes.

## 3. Defining timestamps and milestones before measuring latency

A pipeline spans several milestones:

```mermaid
sequenceDiagram
    participant S as Sensor / application
    participant T as Telegraf / gateway
    participant Q as Buffer / batch
    participant I as InfluxDB
    participant R as Query client
    S->>S: t_event: event or measurement occurs
    S->>T: Send data
    Note over T: t_collect: collector receives / reads metric
    T->>Q: Enqueue metric to buffer
    Q->>I: t_send: initiate HTTP write
    Note over I: t_ingest: InfluxDB receives / processes write
    I-->>T: t_ack: HTTP response
    R->>I: Query by event time
    I-->>R: t_visible: query returns readable result
```

Name each milestone unambiguously:

- **`t_event`**: time the phenomenon occurred or the device sampled.
- **`t_collect`**: time Telegraf/gateway received or read the sample.
- **`t_send`**: time the client started sending the batch.
- **`t_ack`**: time the client received the HTTP response.
- **`t_visible`**: time an independent query can read the point.

From these, define:

\[
L_{\mathrm{collection}}=t_{\mathrm{collect}}-t_{\mathrm{event}}
\]

\[
L_{\mathrm{queue+write}}=t_{\mathrm{ack}}-t_{\mathrm{send}}
\]

\[
L_{\mathrm{end\ to\ end}}=t_{\mathrm{visible}}-t_{\mathrm{event}}
\]

Latencies are meaningful only when milestones share synchronized clocks and common time standards. Single-process request durations should use a **monotonic clock** to avoid NTP adjustments; cross-host timestamps require UTC/epoch and clock-skew monitoring.

### 3.1 `now() - _time` is not automatically write latency

In InfluxDB, `_time` is usually the point's **primary timestamp**. When devices supply event time, `_time` reflects when the event/reading happened, which can lag far behind write time due to batching or network disconnects.

\[
\text{now()}-\_time
\]

measures **data age at query time**. It approximates time since write only when sources omit timestamps and the server stamps receive time. Never label this metric "ingestion latency" without knowing `_time`'s meaning.

### 3.2 ACK meanings differ by product

- **InfluxDB OSS 2.x:** Write API processes writes synchronously; HTTP 204 means all data in the request was written per API contract. Immediate post-ACK queries on OSS can read the data.
- **InfluxDB Cloud (TSM):** asynchronous writes; HTTP 204 confirms the request was validated and queued for ingestion. Data may not appear immediately due to eventual consistency.
- **InfluxDB 3:** verify exact endpoint/API. `write_lp` and the v2 compatibility endpoint can enforce different partial-write policies; do not blindly reuse 2.x response logic.

When reporting latency, state explicitly whether you measure **client send → ACK**, **event → ACK**, or **event → query visible**, and specify the product.

## 4. Measuring throughput at sender and InfluxDB

### 4.1 Basic formulas

Over an observation window of \(T\) seconds:

\[
\text{requests/s}=\frac{\text{successful requests}}{T}
\]

\[
\text{points/s}=\frac{\text{points accepted}}{T}
\]

\[
\text{bytes/s}=\frac{\text{payload bytes sent}}{T}
\]

If a point holds multiple fields, field values/s can exceed points/s. When counting points via field queries, pick a representative field **present in every point**; if a field can be absent, its count no longer represents total points.

### 4.2 Expected load example

A system has **120 sensors**, each emitting **one point every 10 seconds**, with 3 fields per point:

\[
\text{expected points/s}=120/10=12
\]

\[
\text{expected points/min}=12\times60=720
\]

\[
\text{expected field values/s}=12\times3=36
\]

In one healthy minute, each device expects **6 points**; the fleet expects **720 points** and **2,160 field values**. If Telegraf batches 600 points/request, shipping 1,200 points takes roughly 2 requests; thus requests/s and points/s cannot replace one another.

This is the scheduled expected rate. With sensor jitter, batching, or backfills, analyze **event time** and **write time** separately.

### 4.3 Measuring throughput from written data with Flux

The examples below use **InfluxDB OSS 2.x / Flux**. Assume measurement `env_sensor` includes `temperature_c` on every sensor point; count samples per minute:

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
  |> keep(columns: ["_time", "site", "device_id", "_value"])
```

`_value` gives the **sample count of `temperature_c` per 1-minute window** for each group/series. To convert to points/s:

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
  |> map(fn: (r) => ({
    r with
    _value: float(v: r._value) / 60.0
  }))
  |> yield(name: "observed_points_per_second")
```

To aggregate per site instead of per device, change the group key prior to aggregating:

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> group(columns: ["_measurement", "_field", "site"])
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
  |> map(fn: (r) => ({
    r with
    _value: float(v: r._value) / 60.0
  }))
```

`aggregateWindow()` places the output `_time` at the end of the window by default. The query above counts points **already stored in the bucket by event timestamp**. If a batch arrives late, points count toward their historical event window rather than the minute they were written.

**Limitation:** windows with zero points vanish under `createEmpty: false`. Never interpret "no rows returned" as zero without comparing against an independent device inventory and expected schedule.

### 4.4 Measuring requests and bytes on the client

To measure requests/s and bytes/s, instrument the client around each request:

- `requests_attempted`: requests initiated.
- `requests_acked`: requests receiving success per product contract.
- `points_in_batch`: lines/points sent in the body.
- `payload_bytes`: actual body bytes (specify clearly whether pre- or post-compression).
- `request_duration_ms`: elapsed time from send start to response receipt.
- `http_status`: response code; record as metric fields/counters or logs, avoiding high-cardinality tags like request ID.
- `retry_count`: retry count for the batch.

Never count retried requests as fresh points if the batch partially wrote. A retried request is an **attempt**, not necessarily new point volume.

## 5. Using Telegraf internal metrics to observe the agent

Telegraf's `internal` input plugin collects operational metrics on the agent and plugins themselves. It helps catch slow outputs, growing buffers, dropped/rejected metrics, and write durations.

### 5.1 Key measurements to watch

`[[inputs.internal]]` can emit these measurements:

| Measurement | Key fields | Meaning |
|---|---|---|
| `internal_agent` | `metrics_gathered` | Metrics successfully gathered by inputs |
| `internal_agent` | `metrics_written` | Metrics successfully written by outputs |
| `internal_agent` | `metrics_dropped` | Metrics evicted from buffers without sending |
| `internal_agent` | `metrics_rejected` | Metrics rejected by destination endpoints |
| `internal_agent` | `gather_errors`, `gather_timeouts`, `write_errors` | Collection errors, timeouts, and write errors |
| `internal_gather` | `metrics_gathered`, `gather_time_ns`, `gather_errors` | Performance per input plugin instance |
| `internal_write` | `buffer_size`, `buffer_limit` | Queued metric count and output buffer limit |
| `internal_write` | `metrics_added`, `metrics_written`, `metrics_dropped`, `metrics_rejected`, `metrics_filtered` | Metric flow through output |
| `internal_write` | `write_errors`, `errors`, `write_time_ns` | Output write errors and write duration |

These measurements are documented under `inputs.internal`. Specific names/tags may add version, host, input/output, or plugin instance labels; inspect actual sample output on your running Telegraf version.

### 5.2 Configuration to collect internal metrics

Example Telegraf config shipping CPU metrics and internal metrics to operational bucket `ops_metrics` on InfluxDB OSS 2.x:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.internal]]
  per_instance = true
  collect_memstats = true

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  organization = "plant-ops"
  bucket = "ops_metrics"
  token = "$INFLUX_WRITE_TOKEN"
```

- `metric_batch_size` is max metrics per output batch.
- `metric_buffer_limit` is max metrics held in each output's buffer.
- `flush_interval` sets the cadence at which outputs flush; outputs may flush early when batches fill.
- `per_instance=true` separates metrics per plugin instance when multiple configs share a type.
- The token needs only **write** access to `ops_metrics`.

If Telegraf runs in a container sharing a network with InfluxDB, set the URL to the service hostname (e.g., `http://influxdb2:8086`) instead of `localhost`.

### 5.3 Querying buffer pressure and write duration

Querying `internal_write` for output `influxdb_v2`:

```flux
from(bucket: "ops_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) => r._measurement == "internal_write")
  |> filter(fn: (r) => r.output == "influxdb_v2")
  |> filter(fn: (r) =>
    r._field == "buffer_size" or
    r._field == "buffer_limit" or
    r._field == "metrics_written" or
    r._field == "metrics_dropped" or
    r._field == "metrics_rejected" or
    r._field == "write_errors" or
    r._field == "write_time_ns"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

`write_time_ns` tracks the output write operation duration, not per-point latency. Convert nanoseconds to milliseconds for readability:

```flux
from(bucket: "ops_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "internal_write" and
    r.output == "influxdb_v2" and
    r._field == "write_time_ns"
  )
  |> map(fn: (r) => ({
    r with
    _value: float(v: r._value) / 1000000.0
  }))
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
  |> yield(name: "mean_output_write_ms")
```

To track buffer occupancy percentage:

\[
\text{buffer occupancy (\%)}=
\frac{\text{buffer\_size}}{\text{buffer\_limit}}\times100.
\]

With a 10,000-metric limit, a buffer size of 8,500 represents **85%**. If occupancy climbs steadily, the output cannot keep up with ingestion or the target is failing. A single elevated sample is inconclusive; check trends alongside `metrics_dropped` and `write_errors`.

### 5.4 Reading counters accurately

Fields like `metrics_written`, `metrics_dropped`, and `write_errors` represent counts. Before applying `difference()` or `derivative()`, inspect actual values across several intervals:

- If values accumulate monotonically, compute deltas between observations to derive rates.
- If the plugin/version emits per-interval deltas, use them directly without taking another difference.
- Upon agent restart, counters reset; never interpret a negative jump as negative throughput.
- `write_time_ns` is a duration; do not apply `difference()` like a counter when reading per-write durations.

Example **for use only once confirmed the field is a cumulative counter**:

```flux
from(bucket: "ops_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "internal_write" and
    r.output == "influxdb_v2" and
    r._field == "metrics_written"
  )
  |> difference(nonNegative: true)
  |> aggregateWindow(every: 1m, fn: sum, createEmpty: false)
  |> yield(name: "written_metrics_delta")
```

If one metric is agent-wide and another is per-output, never sum them indiscriminately; confirm counting scope before building dashboards.

## 6. Measuring latency: from request to query visibility

### 6.1 Client request latency

Measure request duration using a monotonic clock inside the client:

```text
t0 = monotonic_clock()
response = POST /api/v2/write (batch payload)
t1 = monotonic_clock()

request_duration_ms = (t1 - t0) * 1000
record(request_duration_ms, status, point_count, payload_bytes)
```

This is **client-observed** time, encompassing body upload, network transit, server processing, and response receipt. It is broader than storage engine write time alone.

Track percentiles:

- **p50:** typical latency across half of requests.
- **p95:** 95% of requests finish at or below this value.
- **p99:** exposes slow tails when batches hit occasional bottlenecks.

Never rely solely on averages: a few severe slowdowns get hidden by a low mean.

### 6.2 Telegraf `write_time_ns` is not end-to-end latency

`internal_write.write_time_ns` measures the output plugin's write call duration. While useful for catching slow outputs, it does not reveal:

- how long ago the sensor measured before Telegraf received it;
- how long metrics waited in the buffer before flushing;
- individual per-point latencies inside a batch;
- lag from ACK until Cloud queries see the data.

Measuring buffer dwell time requires recording collect and send timestamps on the agent/client or instrumenting extra metrics/logs. Measuring end-to-end visibility requires writing a probe with an explicit timestamp/ID and polling queries until readable—noting this measures a probe, not every live point.

### 6.3 Sample age and end-to-end latency

When points carry event timestamps, dashboards can track **sample age** by comparing current time against `_time`. However, results include clock skew between sensors and servers. More reliable end-to-end tracking captures:

1. source event timestamp;
2. collector receive timestamp;
3. client request start/ACK;
4. query visibility probes on eventually consistent targets.

Never embed `t_ack` into the point itself prior to sending: ACK exists only after the request completes. Record ACK times in separate telemetry/logs or emit a linked audit record afterward.

## 7. Measuring completeness: comparing actual data against expected schedules

### 7.1 Calculating expected sample counts

Suppose 120 sensors each send one point every 10 seconds. Over one minute:

\[
N_{\mathrm{expected}}=
N_{\mathrm{devices}}\times
\frac{W_{\mathrm{seconds}}}{\Delta t_{\mathrm{seconds}}}
=120\times\frac{60}{10}=720.
\]

If 684 valid samples actually arrive:

\[
\text{completeness}=
\frac{684}{720}\times100
=95\%.
\]

36 samples are unobserved in that window. This percentage is valid only if:

- the list of 120 active sensors is verified independently;
- the 10-second cadence genuinely applies to all 120 sensors;
- time windows and timezones align;
- counting uses **one representative field present on every point**;
- decommissioned or maintenance-mode sensors are excluded per inventory status.

If observed counts exceed expected counts, never cap completeness artificially at 100%; overages reveal duplicates/replays, changed sampling cadences, or stale inventories.

### 7.2 Counting samples per device and minute

Flux OSS 2.x example:

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
  |> keep(columns: ["_time", "site", "device_id", "_value"])
  |> sort(columns: ["_time"])
```

At a 10-second cadence, each healthy device yields **6 points per minute**. `_value=4` indicates only 4 `temperature_c` samples appeared in that window, warranting investigation for 2 missing samples or cadence changes.

**Critical limitation:** `createEmpty: false` omits empty windows. If a device sends nothing at all, it vanishes from results. Always cross-check against an **independent device inventory and expected schedule**; never assume the series returned by a query represent all active devices.

### 7.3 Distinguishing missing, late, and duplicate

| Scenario | Appearance when querying by event time | How to verify |
|---|---|---|
| **Missing sample** | Absent from expected window | Compare with sequences/heartbeats and device schedules |
| **Late arrival** | Appears later inside an older event-time window | Compare `t_event` against `t_collect`, write/ACK; rerun counts |
| **Duplicate/replay** | Multiple sends of the same event or point identity | Check source sequences/request logs; InfluxDB may merge identical keys |
| **Rejected point** | Client sent, yet field/type/retention/token failed | Inspect HTTP response bodies, `metrics_rejected`, error logs |
| **Dropped before write** | Agent buffer saturated or input/output filtered metric | Check `metrics_dropped`, `buffer_size`, `buffer_limit`, filters, and logs |
| **Source stopped** | No fresh metrics despite healthy database | Inspect heartbeats, sensor status, agent gather metrics |
| **Wrong query window** | Data exists outside queried range/filters | Verify `_time`, precision, bucket, measurement/field |

A request retry can make the client record "sent twice", while InfluxDB holds just one point identity due to matching measurement/tag set/timestamp. Conversely, omitting timestamps on retry lets the server assign new receive times and create extra points. Therefore, point-count completeness alone cannot catch all duplicate attempts; preserve sequences or request counters at the source layer.

### 7.4 Tracking gaps between samples

For each device, check not only sample counts but also **the longest gap**. For example, 6 samples/minute should arrive every 10 seconds; if 3 arrive simultaneously followed by a 30-second silence, the count stays 6 while time coverage degrades.

Flux `elapsed()` helps inspect intervals between consecutive points:

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> group(columns: ["site", "device_id"])
  |> sort(columns: ["_time"])
  |> elapsed(unit: 1s)
  |> keep(columns: ["_time", "site", "device_id", "elapsed"])
```

Under a 10-second schedule, `elapsed=30` signals a gap wider than expected cadence. It does not strictly prove two samples were lost: the device may have shifted cadence, batches may arrive late, or timestamps may drift. Correlate with source sequences, collection timestamps, and logs.

## 8. Handling write responses and partial writes

Assessing completeness requires inspecting **HTTP codes and bodies**, not merely counting dispatched requests.

### 8.1 InfluxDB OSS 2.x

Per OSS 2.x Write API and troubleshooting documentation:

| HTTP | Meaning for writes | Recommended reaction |
|---|---|---|
| **204** | All request data written successfully | Record ACKed points/batch; continue query monitoring |
| **400** | Malformed request; entire request rejected | Do not retry unchanged; repair line/payload |
| **401 / 403** | Missing token or unauthorized token | Check secret, org/bucket, and write permissions |
| **404** | Nonexistent bucket/resource or wrong route | Check org/bucket and endpoint |
| **413** | Payload too large | Split batches smaller, measure bytes/point |
| **422** | Part or all data rejected; other valid data may have been written | Read response body, identify failing lines, and reconcile batch |
| **429** | Request rate-limited where enforced by service/endpoint | Honor `Retry-After` if present, backoff |
| **5xx / 503** | Server error or temporarily unavailable | Bounded backoff retry, watch buffers and errors |

In OSS 2.x, **422 partial write** means valid lines in the batch may already be written while bad lines were rejected. Never assume `422` means "zero lines written". On retry, keep timestamps and field values invariant to avoid creating extra points or invalid overwrites.

### 8.2 InfluxDB Cloud (TSM)

Cloud TSM has distinct semantics: asynchronous writes where HTTP 204 confirms validation/queuing rather than immediate query visibility. Track separate metrics:

- **ACK latency:** client send → HTTP 204.
- **Visibility latency:** client send → point readable in queries.
- **Rejected writes:** responses/errors captured via service mechanisms.

Never treat ACK as read-completion when operating against eventually consistent services.

### 8.3 Uncontrolled retries distort measurements

On timeout, the client cannot tell whether the server received the request. Retrying the batch:

- with identical timestamps and identity: InfluxDB may merge field sets, later matching fields overwriting earlier ones;
- with fresh server-assigned timestamps: retries can generate separate points;
- after partial writes: part of the batch already existed before retrying.

Producers should retain batch identity/sequence, event timestamps, attempt counts, and responses. When source loss cannot be tolerated, rely on broker/durable queue sequences and ACKs; InfluxDB time-series point counts cannot replace source delivery acknowledgments.

## 9. Identifying bottlenecks from combined metrics

| Observation | Likely explanation | Next investigation step |
|---|---|---|
| Inputs gathered rise, outputs written lag, buffer grows | Output/destination cannot keep up with input | Check write duration, network, server CPU/disk, response errors |
| Buffer climbs then `metrics_dropped` rises | Output stopped or stalled long enough to saturate buffer | Check downtime, buffer limit, retries, server health |
| Write duration rises while buffer stays flat | Requests are slower yet output still drains | Measure p95 client latency, batch size, server resources, network |
| Low throughput with low request latency | Sparse sources, tiny batches, or slow flush cadence | Compare expected source rate, `metric_batch_size`, and `flush_interval` |
| Fast ACK yet slow query visibility on Cloud | Service queues fast while downstream indexing lags | Measure visibility latency separately from ACK |
| `metrics_rejected` or HTTP 422 climbs | Invalid data, field type conflicts, retention, or schema errors | Capture response bodies, classify bad lines |
| Completeness drops while write errors stay 0 | Sensors stopped emitting, wrong query range, or late arrivals | Check gather metrics, heartbeats, event timestamps, inventory |
| Points/s exceeds expectations | Duplicates/replays, changed cadence, or extra producers | Cross-check sequences, request counters, source inventory |
| Field values/s shifts while points/s stays steady | Variable field counts per point or schema drift | Track field presence/types; never equate field rate with point rate |

**Do not immediately raise batch size or buffer limits when queues climb.** First check input rate, output service rate, latency, and errors. Expanding buffers only postpones drops when destinations cannot keep pace; it never creates sustainable throughput.

## 10. Operational dashboards and alerts

A minimal dashboard should separate dedicated panels:

1. **Ingest throughput:** points/s, requests/s, bytes/s; shown across sources and targets.
2. **Write latency:** client request p50/p95/p99; with Telegraf, show mean/max `write_time_ns` as output duration.
3. **Queue pressure:** `buffer_size`, `buffer_limit`, occupancy %, growth/drain trend.
4. **Write quality:** `write_errors`, `metrics_rejected`, `metrics_dropped`, HTTP 4xx/5xx, and partial writes.
5. **Completeness:** observed vs. expected per device and window; missing samples and max gap.
6. **Data freshness:** age of latest sample per device, separating event time from collection/ACK if available.
7. **Source health:** `metrics_gathered`, `gather_errors`, `gather_timeouts`, heartbeats, and sensor state.

### 10.1 Example starting thresholds

Thresholds below are **illustrative lab values** to tune against SLAs and sampling cadences:

| Condition | Trial threshold | Reaction |
|---|---|---|
| Buffer occupancy | Above 80% sustained for 5 minutes | Investigate output lag and destination |
| Dropped metrics | Greater than 0 in window | Alert on data loss; inspect buffers/agent |
| Write errors | Rising continuously across 2–3 cycles | Check endpoint, token, responses, and network |
| Completeness | Below 99% over 5 minutes | Pinpoint missing device/zone |
| p95 write latency | Above 500 ms over 5 minutes | Compare batch size, server load, and network |
| Sample age | Over 3× expected cadence | Inspect sensors, Telegraf, and event times |

Never configure alerts solely on fleet-wide means: one completely dead device hides among 119 healthy ones. Group by `device_id`/site first, then summarize alert states.

## 11. End-to-end practical workflow

**Scenario:** 120 sensors send one point/10 seconds, three fields per point; Telegraf writes to `sensor_raw`, while internal metrics go to `ops_metrics`. InfluxDB is OSS 2.x. Organization and both buckets already exist; write tokens hold proper permissions.

### Step 1 — Configure Telegraf to collect internal metrics

Use the config from section 5.2, ensuring:

- `inputs.internal` is enabled;
- `influxdb_v2` output targets the right server, organization, and `ops_metrics` bucket;
- `metric_batch_size` and `metric_buffer_limit` are documented;
- the token has write permission on target buckets.

### Step 2 — Generate test data at a fixed cadence

A lab producer emits one point every 10 seconds with accurate event timestamps. Each point carries representative field `temperature_c` (always present), plus `humidity_pct` and `battery_pct`. Over one minute, 120 devices expect 720 points.

Never rely on synthetic dummy data to benchmark production latency. In the lab, run a small producer or suitable Telegraf input and record actual emitted point counts.

### Step 3 — Inspect output metrics

Query `internal_agent`:

```flux
from(bucket: "ops_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) => r._measurement == "internal_agent")
  |> filter(fn: (r) =>
    r._field == "metrics_gathered" or
    r._field == "metrics_written" or
    r._field == "metrics_dropped" or
    r._field == "metrics_rejected" or
    r._field == "gather_errors" or
    r._field == "write_errors"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Check `internal_write` for the output:

```flux
from(bucket: "ops_metrics")
  |> range(start: -30m)
  |> filter(fn: (r) =>
    r._measurement == "internal_write" and
    r.output == "influxdb_v2"
  )
  |> filter(fn: (r) =>
    r._field == "buffer_size" or
    r._field == "buffer_limit" or
    r._field == "write_time_ns" or
    r._field == "metrics_dropped" or
    r._field == "metrics_rejected"
  )
  |> aggregateWindow(every: 1m, fn: mean, createEmpty: false)
```

Healthy expectations: buffer stays low relative to limit, dropped/rejected/errors stay flat, and write time shows no sustained climb. Do not expect `metrics_gathered` to match `metrics_written` 1:1 at every instant due to batching, internal metrics, and multi-input/output topologies; understand each field's scope.

### Step 4 — Count written points per device

```flux
from(bucket: "sensor_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "env_sensor" and
    r._field == "temperature_c"
  )
  |> aggregateWindow(every: 1m, fn: count, createEmpty: false)
  |> keep(columns: ["_time", "device_id", "_value"])
```

Compare each device against **6 samples/minute** under a 10-second cadence when expected active across the whole window. Supply an independent inventory to spot devices producing zero rows.

### Step 5 — Compute windowed completeness

Suppose in one minute the inventory lists 120 active devices expecting 6 samples/device; query/reconciliation observes 684 valid samples:

```text
expected_points = 120 devices × 6 samples/device = 720
observed_points = 684
missing_points = 720 - 684 = 36
completeness = 684 / 720 × 100 = 95%
```

Record the **36 missing samples**, affected devices, and gap intervals. Never track only the 95% figure, as it hides where failures happened.

### Step 6 — Measure request and visibility latency

From the client, log `request_duration_ms`, `points_in_batch`, `payload_bytes`, `http_status`, and `retry_count` per batch. Compute p50/p95/p99 over 5-minute windows. On OSS 2.x, 204 confirms API write completion; run query probes to observe time until readable. On Cloud TSM, track ACK and query visibility separately due to asynchronous ingestion.

### Step 7 — Inject faults to test pipeline reaction

In the lab, simulate each scenario individually:

- Pause InfluxDB or block network: Telegraf buffer climbs, write errors/retries appear; if prolonged to buffer limit, old metrics drop.
- Send an incompatible field type: inspect response and rejected points; never assume whole-batch success.
- Stop one sensor: per-device completeness drops while DB outputs stay healthy.
- Send a late batch: points land in older event-time windows; end-to-end latency climbs.
- Restore connectivity: verify buffer drains, throughput briefly rises, and completeness recovers post-backfill.

Never run disruptive simulations in production without maintenance windows and rollback plans.

## 12. Exercises and self-check questions

### Exercise A — Request rate vs. point rate

A gateway sends 5 requests/second, each holding 400 points; each point has 4 fields. Calculate requests/s, points/s, and field values/s.

**Answer:** 5 requests/s; 2,000 points/s; 8,000 field values/s. Never report "5 points/second".

### Exercise B — Completeness

80 devices each expect one sample every 20 seconds over 2 minutes. Query finds 450 representative samples.

- Expected: \(80\times120/20=480\) points.
- Missing: \(480-450=30\).
- Completeness: \(450/480\times100=93.75\%\).

Name at least two reasons counts might drop: sensor stopped emitting, collector error, buffer drop, partial write, wrong query filter/range, or late arrivals sitting in other event-time windows.

### Exercise C — Growing buffer

Telegraf has `buffer_limit=10000`; `buffer_size` climbs from 2,000 to 8,000 in 5 minutes; `metrics_gathered` keeps rising; `metrics_dropped=0`.

**Question:** Can you conclude data has been lost? **Not yet.** The buffer is not full and drops remain zero, yet the output is accumulating backlog. Inspect write duration, HTTP errors, server/network, and drain rate. If growth continues to the limit, Telegraf can drop old metrics.

### Exercise D — HTTP 204 yet missing from queries

On OSS 2.x, what does `204` mean? On Cloud TSM, what does `204` mean?

**Answer:** OSS 2.x processes writes synchronously, so `204` confirms all request data was written. Cloud TSM confirms validation/queuing; due to asynchronous/eventual consistency, queries may lag behind ACK.

### Exercise E — `now() - _time`

A sensor measures at 10:00, Telegraf sends the batch at 10:05, and a query runs at 10:06. `now() - _time` is ~6 minutes. Can you call this write latency? **No.** That is sample age by event timestamp. Measure request duration or event-to-ACK/visibility using explicit milestones.

### Exercise F — Telegraf counters

`metrics_written` reads 1,000 then 1,500. Can you calculate 500 metrics between observations? **Yes, once verified the field is a cumulative counter without resets**; if the plugin emits per-interval deltas, do not take another difference.

## 13. Operational workflow and checklist

Before declaring an ingestion pipeline healthy, verify:

- **Throughput:** track expected points/s, requests/s, bytes/s; label points/metrics/field values clearly.
- **Latency:** track request duration p50/p95/p99; distinguish collection, queuing, ACK, and query visibility.
- **Completeness:** maintain device inventories, expected cadences, per-device/window counts, missing/gap metrics, and late arrivals.
- **Telegraf:** monitor `metrics_gathered`, `metrics_written`, `metrics_dropped`, `metrics_rejected`, `write_errors`, `buffer_size`, `buffer_limit`, `write_time_ns`.
- **HTTP:** log status codes/bodies, classify 204/4xx/422/429/5xx per product; never retry blindly.
- **Timestamps:** synchronize UTC, verify precision and event time; avoid treating `_time` as write time when sources supply event timestamps.
- **Backpressure:** when queues grow, measure input/output rates and time remaining before buffer limits; never enlarge buffers merely to hide issues.
- **Recovery:** after network/server recovery, confirm backlogs drain, missing samples replay, and no faulty duplicates arise.
- **Dashboards/alerts:** break down by device or zone; align thresholds with SLAs rather than letting fleet averages hide dead sources.
- **Evidence:** retain benchmark numbers, queries, HTTP responses, and Telegraf/InfluxDB versions to compare before/after changes.

## 14. Conclusion

Measuring throughput, latency, and completeness offers three complementary lenses on a write pipeline. **Throughput** shows processing capacity, **latency** shows transit delays, and **completeness** proves whether expected data actually landed. Telegraf `inputs.internal` surfaces vital metrics on gathering, outputs, buffers, errors, and write duration; Flux counts samples across windows and devices; client instrumentation adds request rates, payload bytes, latency percentiles, and visibility delays.

A write pipeline is reliable only when rates match demand, queues stay bounded, errors/rejections/drops are surfaced, and observed samples match expected schedules within acceptable bounds. Measure both sender and storage, name every milestone precisely, and maintain independent inventories/sequences to detect silent data loss.

### Official documentation

- [Telegraf — Internal input plugin and fields `internal_agent`, `internal_gather`, `internal_write`](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/).
- [Telegraf — How outputs batch metrics, retry, and handle full buffers](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/).
- [Telegraf — Agent configuration, intervals, flushes, and buffers](https://docs.influxdata.com/telegraf/v1/configuration/).
- [InfluxDB OSS 2.x — Write API `/api/v2/write`](https://docs.influxdata.com/influxdb/v2/api/write/).
- [InfluxDB OSS 2.x — Troubleshooting write responses and rejected points](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
- [InfluxDB OSS 2.x — HTTP response codes](https://docs.influxdata.com/influxdb/v2/api/response-codes/).
- [InfluxDB Cloud TSM — Asynchronous writes and eventual consistency](https://docs.influxdata.com/influxdb/cloud/write-data/troubleshoot/).
- [InfluxDB 3 Core — Write responses, partial writes, and `accept_partial`](https://docs.influxdata.com/influxdb3/core/api/write-data/).
- [Flux — `aggregateWindow()`](https://docs.influxdata.com/flux/v0/stdlib/universe/aggregatewindow/) and [`elapsed()`](https://docs.influxdata.com/flux/v0/stdlib/universe/elapsed/).
