# Distinguishing Event Time, Collection Time, and Write Time

> **Chapter:** Time-Series Foundations. **Context:** InfluxDB for metrics, sensors, and events; concrete write and query examples use **InfluxDB OSS 2.x**, **line protocol**, **Telegraf**, and **Flux**. The three-timestamp concept applies more broadly than InfluxDB, although APIs and query languages may differ across InfluxDB generations.

A chart can display a temperature of **29.4°C at 10:00**, whereas the sensor measured it at 09:59:54, the ingestion gateway received it at 10:00:03, and the database accepted it at 10:00:15. If these three timestamps are conflated, the system can easily miscalculate latency, fire delayed alerts, drop samples during queries, and misaggregate time windows.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Define and distinguish **event time** (`event time`), **collection time** (`collection time`), and **write/ingestion time** (`write/ingestion time`).
2. Identify whether each timestamp is recorded by the device, the collection agent, or the data ingestion system; recognize when two timestamps coincide.
3. Explain where InfluxDB stores **one primary timestamp per point** in `line protocol` and why the `_time` column is not inherently the write time.
4. Analyze latency, late-arriving/out-of-order data, clock skew, timestamp precision, time zones, and their effects on queries, retention, and alerting.
5. Practice writing data with explicit timestamps and using **Flux** to compute differences among event time, collection time, and send start time.
6. Configure a Telegraf pipeline that extracts timestamps from payloads and recognize the limitations of measuring "write time".

## 2. Three Clocks of a Data Point

### 2.1 Definition by Observation Milestone

| Symbol | Name | Question Answered | Who Typically Holds This Timestamp? | Example |
|---|---|---|---|---|
| `t_event` | **Event time** | **When** did the phenomenon occur or when was the value observed? | Sensor, event-producing application, log source | Sensor measures temperature at 10:00:00 UTC |
| `t_collect` | **Collection time** | **When** did the collection component receive/read the sample? | Telegraf, agent, gateway, scraper | Gateway receives the message at 10:00:05 UTC |
| `t_write` | **Write/ingestion time** | **When** did the storage system accept/process the write request? | InfluxDB, write client, and request observability system | Server confirms write success near 10:00:12 UTC |

**Convention:** A pipeline may include multiple gateways, queues, and processors. Here, `t_collect` refers to a **clearly defined collection point** (for example, Telegraf reading or receiving a metric), while `t_write` refers to the write acceptance point at InfluxDB. If greater precision is needed, name each measurement point explicitly, such as `gateway_received_at`, `telegraf_received_at`, `write_request_started_at`, and `write_ack_received_at`. Intermediate milestones should not be merged when evaluating SLAs.

**All three timestamps are not always present.** A typical InfluxDB point carries only `_time` and measured values; distinguishing additional timestamps requires **instrumentation** and storing them in data fields or a separate log/trace system.

### 2.2 A Timeline Example

```mermaid
sequenceDiagram
    participant S as Sensor
    participant G as Gateway / Telegraf
    participant Q as Queue / Buffer
    participant I as InfluxDB OSS 2.x
    S->>S: 10:00:00Z measure temperature (t_event)
    S->>G: Emit telemetry message
    Note over G: 10:00:05Z collected (t_collect)
    G->>Q: Enqueue / batch
    Q->>I: Send line protocol
    Note over I: ~10:00:12Z written/ingested (t_write)
    I-->>G: HTTP response
```

In this example, assuming all component clocks are synchronized:

- **Event-to-collection latency:** `t_collect − t_event = 5 seconds`.
- **Collection-to-write latency:** `t_write − t_collect = 7 seconds`.
- **End-to-end latency:** `t_write − t_event = 12 seconds`.

When all three timestamps are reliable and share the same time reference, `end-to-end latency = collection latency + collection-to-write latency`.

Distinguish between **when the HTTP send starts** and **when the server has received/written the data**: they differ due to network transit, queuing, processing, and response time. `write_request_started_at` is measured on the client and is **not proof of commit into InfluxDB**. The moment the client receives HTTP `204 No Content` only indicates that the write request succeeded according to the API; it does not prove the exact internal server timestamp of the write either.

### 2.3 Why Can the Three Timestamps Coincide?

- **Directly sampled metrics:** An agent reads CPU usage and creates the metric immediately; `t_event` (observation time) can **approximate** `t_collect`.
- **Sensor push data:** A device measures at 10:00, loses network connectivity, and only transmits at 10:05; `t_event` differs significantly from `t_collect`.
- **Queued application events:** A service creates an order at 10:00:00, a collector consumes the Kafka message at 10:00:03, and data reaches InfluxDB at 10:01:00; write time depends on batching, retries, and system load.
- **Sources without timestamps:** Collectors often assign the receive/read time; in that case, **the stored timestamp substitutes for the true event time**, and the exact event timestamp cannot be recovered if the original information is lost.

## 3. Which Timestamp Does InfluxDB Actually Store?

### 3.1 The Primary Timestamp of a Point

A **line protocol** line consists of `measurement`, `tags`, `fields`, and an **optional timestamp**:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=29.4 1704067200
```

When written with `precision=s`, `1704067200` means **2024-01-01T00:00:00Z**. If that is the measurement time, InfluxDB stores the measurement time as the primary timestamp; Flux queries display it in the **`_time`** column.

If you omit the trailing timestamp:

```text
env_sensor,device_id=s-01,site=hcm temperature_c=29.4
```

**InfluxDB OSS 2.x uses the server's system clock at ingestion time to assign the timestamp**. In that case, `_time` is close to **write/ingestion time** and no longer preserves event time if the event occurred earlier. Do not assume that `_time` is always when the sensor measured or always when Telegraf received the message: **the meaning of `_time` depends on which timestamp the sender chose and placed in line protocol**.

> **Design Rule:** If you need to analyze a time series according to when the phenomenon occurred, set **event time** as the primary timestamp. Store additional timestamps when needed for latency analysis, auditing, or operations.

### 3.2 A Point Does Not Have Three Built-In Timestamps

InfluxDB does not automatically generate three columns named `event_time`, `collection_time`, and `write_time` for a point. You can design a schema with:

- `_time`: event time (primary timestamp).
- `collected_at_ms`: time the collector read/received the sample, stored as an **integer field** (Unix milliseconds).
- `send_started_at_ms`: time the HTTP send started, stored as an **integer field**; this is only an observation **before** the write occurs.
- `temperature_c`: numeric measurement field; `device_id`, `site`: **tags** with controlled cardinality.

`write_ack_received_at` is measured **after receiving the HTTP response**, so it cannot be known when constructing the point initially. If tracking that milestone is mandatory, write it to client logs/traces or a separate audit record and correlate with an appropriate ID. Do not label a client-side pre-send measurement as "server commit time".

**Beware of duplicate points:** In InfluxDB OSS 2.x (TSM engine), a point is identified by **measurement + full tag set + timestamp**. Writing again with the same triple can merge fields; if field keys collide, the new value overwrites the old one. Sending an additional `write_ack` for the same point acts as a **field update** and does not guarantee creating a second historical event.

### 3.3 Timestamp Precision and Time Zones

| Representation | Fixed Instant 2024-01-01T00:00:00Z | Meaning |
|---|---:|---|
| Unix seconds (`s`) | `1704067200` | Seconds since epoch |
| Unix milliseconds (`ms`) | `1704067200000` | Milliseconds |
| Unix microseconds (`us`) | `1704067200000000` | Microseconds |
| Unix nanoseconds (`ns`) | `1704067200000000000` | Nanoseconds |
| RFC3339 UTC | `2024-01-01T00:00:00Z` | Human-readable representation |

In **InfluxDB OSS 2.x**, HTTP `POST /api/v2/write` and the `influx write` CLI default to interpreting Unix timestamps as **nanoseconds** unless precision is specified. You must declare `precision=s` / `--precision s` when sending `1704067200`; if omitted, InfluxDB may interpret it as nanoseconds since 1970, placing the point at the **wrong time**, causing it to be rejected by retention, or making it missing from query ranges.

Time zones do not change the underlying instant: `2024-01-01T00:00:00Z` is equivalent to **07:00:00 on 2024-01-01 in UTC+07:00**. Conversely, `2024-01-01 00:00:00 +07:00` is `2023-12-31T17:00:00Z`. Standardize on epoch/UTC in the pipeline and convert time zones only in the presentation layer. A "7-hour offset" can be caused by UI time-zone display rather than a broken clock.

**Precision** (`precision`) is not synonymous with **accuracy** (`accuracy`). A timestamp with 9 nanosecond digits can still be off by minutes due to clock skew. Do not pick a precision finer than your actual sampling capability just to make data "look more accurate".

## 4. How Is Latency Measured?

### 4.1 Formulas

Let:

```text
collection_delay = t_collect - t_event
post_collection_delay = t_write - t_collect
end_to_end_delay = t_write - t_event
```

When clocks are synchronized, the path is ordered, and timestamps have consistent meanings, latencies are typically non-negative. However, distributed systems can yield negative values due to **fast device clocks, misapplied time zones on timestamps, future-dated data**, or choosing the wrong collection timestamp. Do not automatically clamp negative latencies to 0: doing so masks synchronization bugs.

**Two types of time to keep separate:**

- **Wall-clock time:** UTC/epoch date-time used to timestamp events across machines; subject to clock adjustments.
- **Monotonic duration:** elapsed time measured by a monotonic clock within **the same process/host**, suitable for timing HTTP requests or batches; monotonic values must never be used as epoch timestamps in line protocol.

### 4.2 Valid Measurements vs. Invalid Measurements

| Measurement | Valid Conclusion | Limitation |
|---|---|---|
| `t_collect − t_event` | Estimates ingress latency from device to collector | Requires clock synchronization between device and collector |
| `t_send_started − t_collect` | Queuing/batching wait time before send begins | **Excludes** network, server, and response time |
| `t_ack_received − t_send_started` | Duration of a write attempt from the client's perspective | Does not mean the DB internally committed at the exact ACK receipt time |
| `now() − _time` at query time | **Age of the data at query time** | Not ingestion latency if `_time` is event time |
| `t_write − t_event` with reliable server metrics | Latency from event to write | Requires extra telemetry; InfluxDB does not automatically provide this per point |

Percentiles such as p50, p95, and p99 detect latency spikes better than averages alone. Measure *collection lag*, *buffering/transport lag*, and error/retry rates separately to pinpoint bottlenecks.

## 5. InfluxDB 2.x Lab — Preserving Event Time

This section intentionally uses a fixed timestamp of **2024-01-01T00:00:00Z** so results can be verified arithmetically regardless of when you run the lab. **Because this is historical data**, create a dedicated test bucket with **infinite retention** (`retention=0`), and delete the bucket when finished. Production buckets should use finite retention matching policy.

**Prerequisites:** InfluxDB OSS **2.x** running at `http://localhost:8086`; organization `plant-ops` already exists; **CLI `influx` 2.x** installed; token with permission to create buckets, write, and query within the required scope. The commands below use **Bash**; PowerShell requires adjusting environment variable syntax and quoting.

### Step 1 — Create a Test Bucket

```bash
export INFLUX_HOST="http://localhost:8086"
export INFLUX_ORG="plant-ops"
export INFLUX_TOKEN="REPLACE_WITH_VALID_TOKEN"

# If bucket time_lab already exists, skip the create command.
influx bucket create --org "$INFLUX_ORG" \
  --name time_lab --retention 0

influx bucket list --org "$INFLUX_ORG"
```

`retention=0` means **infinite retention** for this lab exercise. Do not allow this bucket to accumulate real data indefinitely without governance.

### Step 2 — Write Two Points with Event Time and Collection/Send Timestamps

Assume the same sensor `s-01` emits two readings:

| Point | Event UTC | Collection UTC | Send Start UTC | Temperature |
|---|---|---|---|---:|
| A | 00:00:00 | 00:00:05 | 00:00:12 | 28.4°C |
| B | 00:00:10 | 00:00:11 | 00:00:15 | 28.9°C |

Because `_time` is chosen as event time, the two line protocol lines are:

```text
env_reading,device_id=s-01,site=hcm temperature_c=28.4,collected_at_ms=1704067205000i,send_started_at_ms=1704067212000i 1704067200
env_reading,device_id=s-01,site=hcm temperature_c=28.9,collected_at_ms=1704067211000i,send_started_at_ms=1704067215000i 1704067210
```

Write them to the bucket using **CLI 2.x** with `--precision s`:

```bash
influx write --org "$INFLUX_ORG" --bucket time_lab --precision s \
  'env_reading,device_id=s-01,site=hcm temperature_c=28.4,collected_at_ms=1704067205000i,send_started_at_ms=1704067212000i 1704067200'

influx write --org "$INFLUX_ORG" --bucket time_lab --precision s \
  'env_reading,device_id=s-01,site=hcm temperature_c=28.9,collected_at_ms=1704067211000i,send_started_at_ms=1704067215000i 1704067210'
```

**Read carefully:** The numbers `collected_at_ms` and `send_started_at_ms` here are **simulated values for illustration**; they are not metadata automatically measured by InfluxDB. The `i` suffix specifies an **integer** field. The trailing timestamp on each line is Unix **seconds**, parsed correctly thanks to `--precision s`.

You can use the 2.x HTTP API instead of the CLI command:

```bash
curl --request POST \
  "$INFLUX_HOST/api/v2/write?org=$INFLUX_ORG&bucket=time_lab&precision=s" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'env_reading,device_id=s-02,site=hcm temperature_c=27.8,collected_at_ms=1704067203000i,send_started_at_ms=1704067209000i 1704067200'
```

A successful HTTP write returns **204 No Content**; this status code does not output a per-point server commit timestamp.

### Step 3 — Use Flux to Inspect Original Time and Compute Latency

Query using valid **Flux syntax for InfluxDB 2.x**:

```flux
from(bucket: "time_lab")
  |> range(
    start: 2024-01-01T00:00:00Z,
    stop: 2024-01-01T00:01:00Z
  )
  |> filter(fn: (r) => r._measurement == "env_reading")
  |> filter(fn: (r) =>
    r._field == "temperature_c" or
    r._field == "collected_at_ms" or
    r._field == "send_started_at_ms"
  )
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> map(fn: (r) => ({
    r with
    event_to_collect_ms:
      r.collected_at_ms - (int(v: r._time) / 1000000),
    collect_to_send_ms:
      r.send_started_at_ms - r.collected_at_ms,
    event_to_send_ms:
      r.send_started_at_ms - (int(v: r._time) / 1000000)
  }))
  |> keep(columns: [
    "_time", "device_id", "site", "temperature_c",
    "event_to_collect_ms", "collect_to_send_ms", "event_to_send_ms"
  ])
  |> sort(columns: ["_time"])
```

Meaning of the calculations:

- `int(v: r._time)` converts a Flux time value to Unix **nanoseconds**; dividing by `1000000` converts it to **milliseconds**.
- `pivot()` turns `_field`/`_value` rows into separate columns so arithmetic can be performed with the two timestamp fields.
- `event_to_collect_ms` measures time to reach the collector; `collect_to_send_ms` measures wait time until send **starts**; `event_to_send_ms` is the total up to send start, **not** `event_to_write_ms`.

Expected output (the optional HTTP command adds a `s-02` row; the table below shows only the two `s-01` points):

| `_time` (UTC) | `device_id` | `event_to_collect_ms` | `collect_to_send_ms` | `event_to_send_ms` |
|---|---|---:|---:|---:|
| 2024-01-01 00:00:00 | s-01 | 5000 | 7000 | 12000 |
| 2024-01-01 00:00:10 | s-01 | 1000 | 4000 | 5000 |

You can run the script above in InfluxDB 2.x **Data Explorer** or pass the Flux snippet as a CLI query argument. Short example to verify timestamps:

```bash
influx query --org "$INFLUX_ORG" '
from(bucket: "time_lab")
  |> range(start: 2024-01-01T00:00:00Z, stop: 2024-01-01T00:01:00Z)
  |> filter(fn: (r) => r._measurement == "env_reading")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> sort(columns: ["_time"])
'
```

**Key verification:** Even if you run `influx write` on a different date in 2024 or later, the point's `_time` remains **2024-01-01**, because you provided event time explicitly. The `_time` column **does not change to the date the CLI ran**.

### Step 4 — Compare with Data Written Without a Timestamp

```bash
influx write --org "$INFLUX_ORG" --bucket time_lab \
  'arrival_demo,device_id=s-01 temperature_c=30.1'
```

On this line, InfluxDB assigns the timestamp using the server clock at write time. If you query only **2024-01-01**, the `arrival_demo` point will **not** appear in that range. Run a `range(start: -15m)` query immediately after writing to see the current `_time`.

Takeaway from the lab: **looking at `_time` alone is not enough to determine the business meaning of a timestamp**. You must check the schema design and the source's timestamping rules.

## 6. Telegraf: Where Does Collection Time Come From?

Telegraf is an agent/plugin system for collecting metrics, sensors, and events. The flow typically follows **input → processor/aggregator (if any) → output**, potentially with batching and a flush interval. An important point: **the moment Telegraf flushes to an output does not automatically overwrite an existing metric's timestamp**.

### 6.1 Two Common Cases

**Case A — timestamp emitted by the source.** A sensor sends JSON:

```json
{
  "device_id": "sensor-01",
  "temperature_c": 28.4,
  "event_ts_ms": 1704067200000
}
```

With an input plugin supporting `json_v2`, you can select `event_ts_ms` as the metric timestamp. The following example uses the `file` input purely to illustrate the parser without depending on an MQTT broker or physical device:

```toml
[[inputs.file]]
  files = ["./sensor-event.json"]
  data_format = "json_v2"

  [[inputs.file.json_v2]]
    measurement_name = "env_sensor"
    timestamp_path = "event_ts_ms"
    timestamp_format = "unix_ms"

    [[inputs.file.json_v2.tag]]
      path = "device_id"
      rename = "device_id"

    [[inputs.file.json_v2.field]]
      path = "temperature_c"
      rename = "temperature_c"
      type = "float"

[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  organization = "plant-ops"
  bucket = "time_lab"
  token = "$INFLUX_WRITE_TOKEN"
```

In this case, the parser sets the metric timestamp from **Unix milliseconds in the payload**, and `outputs.influxdb_v2` sends it to InfluxDB 2.x. This sample config only illustrates structure; to run it, create `sensor-event.json` with the JSON above, configure a write token, and start Telegraf appropriately for your environment. The test bucket was created with infinite retention in Section 5 so 2024 data can be written and inspected.

**Case B — source has no timestamp.** With `json_v2`, if `timestamp_path` is not declared, the parser uses the current time when creating the metric. This is usually close to **collection time**, not source-originated event time. If `timestamp_path` is configured but the path finds no value, the parser may also fall back to current time; monitor events with missing timestamps instead of silently treating the data as accurate.

Some Telegraf input plugins also expose a `time_source` option such as `metric` (keep the metric's timestamp), `collection_start`, or `collection_end`. **Availability depends on the plugin type and Telegraf version**; this option does not apply to all service inputs. Therefore, do not assume "Telegraf always sets collection time" or "Telegraf always preserves event time"—check the actual input, parser, processor, and output configuration.

### 6.2 Recording Timestamp Provenance

If data arrives from multiple vendors, it is useful to declare conventions:

| Component | Storage Suggestion | Why |
|---|---|---|
| Event timestamp | `_time` | Charts/queries aligned to phenomenon time |
| Clock origin | Low-cardinality tag such as `time_origin=device` or `time_origin=collector` | Distinguish true source timestamps from inferred timestamps |
| Collector receive time | Field `collected_at_ms` | Compute lag at the ingestion tier |
| Batch send start | Output logs/traces, optionally with correlation ID | Measure wait time in the agent and network |
| HTTP ACK/failed retry | Agent or gateway logs/metrics | Assess pipeline health; not automatically present in points |

**Do not** turn every timestamp or unique request ID into a tag: cardinality grows rapidly. Tags are suited for low-cardinality filtering/grouping attributes such as `device_id`, `site`, and clock-origin type; secondary timestamps belong in **fields**, log metadata, or traces.

## 7. Late Events and Data Ordering

### 7.1 Event Order Differs from Write Order

Suppose three events ordered by event time:

| Event | `t_event` | `t_collect` | `t_write` |
|---|---|---|---|
| A | 10:00:00 | 10:00:01 | 10:00:02 |
| B | 10:00:05 | 10:00:06 | **10:00:30** (delayed in batch) |
| C | 10:00:10 | 10:00:11 | 10:00:12 |

**Occurrence order:** A → B → C. **Write order:** A → C → B. If you use event time as `_time`, querying with `sort(columns: ["_time"])` still returns **A → B → C** in phenomenon order, even though B arrived after C.

However, if you omit the event timestamp and let the server assign receive time, B receives a timestamp near **10:00:30**, producing a history that is **wrong about when events occurred**. That is why event time should be preserved for data over unreliable networks.

### 7.2 Impact on `range()` and Aggregation Windows

With Flux in InfluxDB 2.x:

```flux
from(bucket: "iot_raw")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "env_sensor")
  |> filter(fn: (r) => r._field == "temperature_c")
  |> aggregateWindow(every: 5m, fn: mean, createEmpty: false)
```

`range()` filters on **`_time`**, and `aggregateWindow()` assigns points to windows by the **primary timestamp**. Consequently:

- A point written **today** with an event time from **three days ago** will not appear in `range(start: -1h)`.
- A point whose `_time` falls in the 10:00–10:05 window participates in that window's average **even if it reaches the DB at 10:10**, provided the data still exists and the query is re-run.
- If a **Flux task** already computed and stored the result for the 10:00–10:05 window before B arrived, the previously stored result **does not automatically correct itself** just because late raw data arrives. You must design lookback/recompute or late-handling mechanisms while avoiding duplicate results.

### 7.3 Retention Also Depends on Point Timestamp

In InfluxDB OSS 2.x, bucket retention is evaluated against the **timestamp of the stored data**, not when the client sends the write request. For example, with a **7-day** retention bucket: a sensor offline for **10 days** that later sends old data with 10-day-old event timestamps may have writes **rejected for exceeding retention**; already-written data is purged according to shard group and enforcement schedules. Omitting timestamps "just to get the write accepted" destroys historical accuracy and turns old samples into recent ones.

**Design solution:** define an acceptable late-arrival horizon (e.g., 24 hours), choose sufficiently long retention, establish a backfill procedure if needed, and consider a dedicated recovery bucket. Do not substitute write time for event time as a workaround to bypass retention when analytics still depend on event time.

### 7.4 Timestamp Collisions When Multiple Samples Occur in the Same Second

If a sensor emits two samples at 10:00:00.100 and 10:00:00.900, but the client truncates both to `precision=s` with the same measurement/tags, InfluxDB 2.x may treat them as **the same point** and update fields rather than storing two independent records. Choose timestamp resolution fine enough to distinguish samples (milliseconds if the device measures in milliseconds); check clock and source characteristics. **Do not** add a per-sample timestamp/UUID tag solely to avoid collisions without considering cardinality.

## 8. Three Application Scenarios

### 8.1 Server CPU and Infrastructure Monitoring

An agent reads CPU at the current moment; `t_event` is close to `t_collect`. If pushed every 10 seconds, the metric timestamp should reflect **when the sample was taken**, while `t_write` may happen later due to batching or network transit. During downtime, having the agent stamp new timestamps onto old readings hides the real outage gap.

**Appropriate alerting:** detect missing fresh data using the age of `_time`, combined with connection/write-error monitoring. Caution: "last point too old" can mean the source stopped emitting, the collector failed, or the DB rejected writes; additional telemetry is needed to distinguish these causes.

### 8.2 Intermittently Disconnected IoT Sensors

A device records one sample per minute with an accurate UTC event timestamp, buffers locally, and backfills when connectivity returns. To chart true temperature progression, **preserve the device timestamp**; track `collection_delay` and `end_to_end_delay` separately to monitor network health. Devices must have synchronized clocks or at least a mechanism to flag unreliable timestamps.

### 8.3 Business Events and Queues

An application emits `payment_authorized` at 12:00:00, a collector consumes the message at 12:00:05, and InfluxDB receives the batch at 12:00:40. When counting payments per minute, event time places the event in the **12:00 minute**. When monitoring processing latency, you need **both the event creation time and pipeline timestamps**, not `_time` alone.

For events where **every individual record** must be preserved, remember InfluxDB 2.x identifies points by measurement/tags/timestamp. If multiple events share the same timestamp and tag set, design appropriate series/keys or run a dedicated event log system alongside InfluxDB; avoid unbounded UUID tags.

## 9. Errors Diagnosable from Timestamps

| Observed Symptom | Common Cause | Investigation Path |
|---|---|---|
| Newly written data returns empty for `-1h` query | Point has an old event time, wrong precision on write, or future timestamp | Check line protocol, `precision`, widen `range`, inspect actual `_time` |
| Chart shows clusters of points right when network recovers | Points were stamped with **collection/write** time instead of event time | Inspect payload, Telegraf `timestamp_path`, fallback behavior |
| Negative delta between event and collector | Wrong source clock, time zone applied twice, or wrong observation milestone | Compare UTC and offsets, sync NTP/chrony, inspect source timestamp |
| UTC+07 device appears 7 hours shifted on dashboard | UI displays UTC instead of local time, or timezone-less string parsed wrongly | Check ISO 8601 `Z`/offset, check UI timezone setting |
| Two samples in the same second show only one | Precision too coarse; measurement, tags, and timestamp collide | Check sample rate, precision, and duplicate-point behavior |
| HTTP write succeeds but expected metrics are missing | Parser mapped wrong fields/tags, query filters wrong `_field`, timestamp out of range | Inspect response, sample line protocol, query by measurement first |
| Historical backfill rejected | Timestamp outside bucket retention or outside valid timestamp range | Check HTTP error, bucket retention, actual timestamp and precision |
| False "no signal" alert during slow batches | Alert relies only on `_time` age without watching ingestion pipeline | Monitor buffers, queues, retries, ACKs, and heartbeats separately |
| Minute rollups do not update after backfill | Window task already ran before late data arrived | Add lookback/recompute, verify task runs and target bucket |
| CPU usage is in the current era while temperature is in 1970 | One source sends milliseconds/seconds while write endpoint assumes nanoseconds | Check `precision=ms/s`, epoch timestamp, do not guess from UI clock |

### Operational Observability Checklist

- Synchronize UTC across sensors, gateways, collectors, and servers using NTP/chrony or a suitable mechanism; record clock source.
- Document the exact meaning of `_time` in schema documentation, especially when sources omit timestamps.
- Standardize time units (`s`, `ms`, `us`, `ns`) at conversion boundaries and verify with a known fixed epoch.
- Measure late-message ratio, p95/p99 lag, queue depth, retry rate, ACK latency, and rejected-point rate.
- Align query windows, rollup schedules, retention, and acceptable lateness with SLAs.
- Flag missing, inferred, or faulty timestamps rather than presenting them as exact measurements.
- Monitor sources and outputs **separately**: an ingest failure can leave charts empty even when sensors are measuring normally.

## 10. Version Differences to Remember

| Topic | InfluxDB 1.x | **InfluxDB OSS 2.x** | InfluxDB 3.x |
|---|---|---|---|
| Point timestamp | Line protocol, Unix timestamp with precision | **Line protocol**, Unix timestamp with precision | Line protocol; v3 API has its own precision rules |
| Typical query language | InfluxQL; Flux in certain versions/configs | **Flux** via `/api/v2/query`; InfluxQL v1 compatibility endpoints when configured | SQL and InfluxQL are primary; Flux is not the default query API |
| Illustrative write endpoint | `/write` (v1 API) | **`/api/v2/write`**, `precision=s/ms/us/ns` | `/api/v3/write_lp` or compatibility APIs depending on product |
| Event/collection/write time semantics | Pipeline convention, not three auto-generated timestamps | **Pipeline convention, not three auto-generated timestamps** | Still requires explicit domain definition |

The `from(bucket: ...)`, `range()`, `pivot()`, and `map()` examples in this lesson are **Flux for InfluxDB 2.x**. Do not copy those scripts directly to InfluxDB 3.x without redesigning the queries in SQL/InfluxQL. When switching InfluxDB generations, always verify authentication, write endpoints, and supported precisions, especially because API v3 defaults differ from API v2.

## 11. Practice Exercises and Self-Check

**Exercise A — Classifying timestamps.** A sensor measures at 08:00:00Z, the gateway receives it at 08:00:09Z, and InfluxDB reports write success near 08:00:20Z. Identify `t_event`, `t_collect`, `t_write`, and the 9-second, 11-second, and 20-second deltas using the three formulas. Also state the limitation when `t_write` is only estimated from client ACK receipt time.

**Exercise B — Fixing timestamps.** A client sends:

```text
sensor,device_id=dev01 temperature_c=28.0 1704067200
```

to `/api/v2/write` and omits `precision=s`. Explain why `range(start: 2024-01-01T00:00:00Z)` does not return the point. **Hint:** the v2 endpoint defaults to nanoseconds, while the client sent epoch seconds.

**Exercise C — Telegraf.** A JSON payload contains `event_ts_ms`, but the parser configures a non-existent `timestamp_path`. Describe the effect on charts when a device backfills data after 2 hours; propose parser verification steps and ways to detect missing timestamp fields. **Hint:** collector time may replace event time if the parser falls back.

**Exercise D — Window drift.** Point B has event time 10:00:05 but write time 10:00:30. A task computes the mean for the 10:00:00–10:00:10 window right at 10:00:20. Why might the stored result miss B? Propose a rerun/recompute strategy or maximum acceptable lateness policy.

**Review Questions:**

1. Can you accurately recover event time if you only stored the timestamp auto-assigned by InfluxDB upon receipt? **No**, unless another source or log preserved the event timestamp.
2. Can `now() - _time` be called ingestion lag? **Not by default**; it is the age of the point at query time.
3. Should `collected_at_ms` be stored as a tag for easy filtering? **No**, not if values are nearly unique per sample, because of cardinality.
4. Why must you know the meaning of `_time` before configuring retention or evaluating late arrivals? Because **range, aggregation, and retention** operate on the stored timestamp, not on "when it appeared on the dashboard".

## 12. Summary with a Clear Convention

A telemetry point has **when the phenomenon occurred** (`t_event`), **when the collection system received it** (`t_collect`), and **when it entered storage** (`t_write`). These three timestamps answer three distinct questions. When using InfluxDB for metrics, sensors, and events, deliberately choose **the meaning of the primary timestamp `_time`**, declare units/time zones, keep auxiliary timestamps when latency measurement is needed, and monitor the write pipeline separately so you do not draw wrong conclusions from the data.

**Recommended convention:** preserve event time for historical analysis; capture collector receipt time if monitoring ingress; measure client request/ACK times and write them to logs when analyzing write latency. For pipelines without event timestamps, explicitly acknowledge that the data represents **collection/ingestion time** rather than advertising it as exact event time.

### Official Documentation References

- [InfluxDB OSS 2.x — Line protocol and timestamp semantics](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
- [InfluxDB OSS 2.x — Writing data, precision, and `/api/v2/write`](https://docs.influxdata.com/influxdb/v2/get-started/write/).
- [InfluxDB OSS 2.x — Operating on timestamps with Flux](https://docs.influxdata.com/influxdb/v2/query-data/flux/operate-on-timestamps/).
- [InfluxDB OSS 2.x — Duplicate points and field merge behavior](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/duplicate-points/).
- [InfluxDB OSS 2.x — Timestamp-based retention and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/).
- [Telegraf — `json_v2` input data format, timestamp_path/format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json_v2/).
- [Telegraf — Input plugin options and `time_source`](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/).
- [InfluxDB 3 Core — Write API and precision differences](https://docs.influxdata.com/influxdb3/core/api/write-data/).