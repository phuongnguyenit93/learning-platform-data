# Monitoring Telegraf, Delivery Queues, and Late-Arriving Data

> **Chapter:** Operational Monitoring  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Monitoring the health of individual Telegraf agents and each input/output, detecting growing delivery queues, dropped/rejected metrics, congested source queues, and data arriving late relative to event time. Examples apply to Telegraf v1 and InfluxDB 1.x, 2.x, and 3 Core; never treat a single successful write response as sole proof that all source data was persisted.

## 1. Observing the Full Path of a Metric

A time-series collection pipeline spans multiple queues and timestamps. Looking only at InfluxDB dashboards makes it hard to distinguish an agent that stopped collecting, an agent that collected metrics but could not deliver them, a backlogged broker, or data written with stale timestamps.

Basic path:

~~~text
Device / application / broker
          |
          v
  Telegraf input plugin
  - polling or service input
  - parse and assign timestamp
          |
          v
  Processor / Aggregator (optional)
          |
          v
  Per-output buffer
          |
          v
  Batch + flush + retry
          |
          v
  HTTP write API / destination
          |
          v
  InfluxDB database / bucket
          |
          v
  Queries, dashboards, and alerts
~~~

Distinguish three types of backlogs:

1. **Source queue:** Kafka, MQTT, AMQP, or a message broker still holding unacknowledged messages. This queue sits outside Telegraf.
2. **Telegraf output buffer:** metrics have entered the pipeline but have not yet been successfully written by the output. Each output plugin has its own buffer.
3. **Aggregator window:** metrics waiting for the window duration before being aggregated. This is waiting on event timestamps, not an InfluxDB connectivity error.

Late-arriving data also has two distinct meanings:

- **Slow write:** metrics were collected on time by Telegraf but waited in buffers, retries, or networks before reaching InfluxDB.
- **Late event:** data reached Telegraf only after the event occurred—for example, an offline device backfilling, broker backlog, or replay jobs.

A solid operational dashboard must track the agent, outputs, brokers, write endpoints, and lag between event time and arrival time.

## 2. Telegraf Internal Metrics

### 2.1. Enabling the Internal Input

Telegraf provides the `inputs.internal` input plugin to collect metrics on the Telegraf process itself and its plugins. Available from Telegraf v1.2.0+, it routes internal metrics through the regular pipeline like any other input.

Example:

~~~toml
[[inputs.internal]]
  ## Separate metrics per plugin instance.
  per_instance = true

  ## Collect Go runtime memory statistics.
  collect_memstats = true

  ## Enable additional Go runtime metrics for deep investigation.
  # collect_gostats = false
~~~

`per_instance = true` is helpful when multiple instances of the same input/output type exist. Left at default, stats may be aggregated by plugin type. You can set `alias` on plugin instances to identify them in logs and metrics.

### 2.2. Measurements to Observe

| Measurement | Scope | Key Fields | Operational Meaning |
|---|---|---|---|
| `internal_agent` | Overall agent | `metrics_gathered`, `metrics_written`, `metrics_dropped`, `metrics_rejected`, `gather_errors`, `gather_timeouts`, `write_errors` | High-level collection and write signals |
| `internal_gather` | Per input type/instance | `gather_time_ns`, `gather_errors`, `gather_timeouts`, `metrics_gathered`, `startup_errors` | Which input is slow or failing to collect |
| `internal_write` | Per output type/instance | `buffer_size`, `buffer_limit`, `metrics_added`, `metrics_written`, `metrics_dropped`, `metrics_rejected`, `metrics_filtered`, `write_errors`, `write_time_ns` | Which output faces backpressure or rejects data |
| `internal_memstats` | Telegraf process | `heap_alloc_bytes`, `heap_in_use_bytes`, `heap_sys_bytes`, `num_gc`, `total_alloc_bytes` | Memory pressure and garbage collection activity |
| `internal_<plugin>` | Specific plugin | Plugin-defined fields | E.g., request counts, messages received, or payload sizes |

Common tags:

- `host`: host running Telegraf.
- `input`: input type in `internal_gather`.
- `output`: output type in `internal_write`.
- `version`: Telegraf version.
- `go_version`: Go version used to build Telegraf.
- `alias`: instance identifier if configured with an alias.

### 2.3. Distinguishing Drop, Reject, and Filter

These three fields do not mean the same thing:

| Field | Meaning | Action |
|---|---|---|
| `metrics_dropped` | Metrics evicted from the buffer without being sent, typically due to a full buffer | Investigate backlog, output throughput, and buffer capacity |
| `metrics_rejected` | Metrics rejected by the destination endpoint or serializer | Inspect HTTP responses, line protocol, schema, precision, and permissions |
| `metrics_filtered` | Metrics not matching the output's configured filters | Verify whether filtering is intentional |

`metrics_filtered` is not automatically data loss: metrics may go to another output or be dropped intentionally. `metrics_rejected` also does not always mean an entire batch was lost; some outputs handle partial writes and treat rejected points separately. Retry/rejection behavior depends on the output plugin and destination.

### 2.4. Do Not Subtract Total Written from Total Gathered to Infer Data Loss

`metrics_gathered` counts metrics collected by inputs; `metrics_written` aggregates across output plugins. You cannot always subtract the two directly to compute lost metrics:

- One metric may be sent to multiple outputs.
- Output filters may intentionally accept only a subset of metrics.
- Processors or aggregators may generate new metrics or alter metric counts.
- Input/service plugins may have distinct semantics.
- Counters reset when the process restarts.

Read `internal_write` per `output` tag and cross-reference corresponding filters/processors. Use counter differences over time windows—handling Telegraf restart resets—rather than looking only at cumulative totals since startup.

## 3. Storing and Forwarding Monitoring Metrics

### 3.1. Sending Internal Metrics to InfluxDB

Example for InfluxDB OSS 2.x:

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "2s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.internal]]
  per_instance = true
  collect_memstats = true

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal:8086"]
  token = "$TELEGRAF_MONITOR_TOKEN"
  organization = "ops"
  bucket = "telegraf_monitoring"
  namepass = ["internal_*"]
~~~

The token should grant write permission only to the monitoring bucket. Use a secret store or platform secret injection; never commit real tokens into configuration files.

For other generations, choose the matching output plugin:

| Destination | Telegraf Output Plugin | Target Settings |
|---|---|---|
| InfluxDB 1.x | `outputs.influxdb` | URL, database, username/password, or appropriate credentials |
| InfluxDB 2.x | `outputs.influxdb_v2` | URL, token, organization, bucket |
| InfluxDB 3 Core | `outputs.influxdb_v3` | URL, token, database |

Example output for InfluxDB 3 Core:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["https://influx3.example.internal:8181"]
  token = "$INFLUXDB3_MONITOR_TOKEN"
  database = "telegraf_monitoring"
  namepass = ["internal_*"]
~~~

Using a dedicated bucket/database for operational telemetry lets you manage retention, access permissions, and dashboards independently of business data. Keep tags like `host`, `input`, `output`, and `version` for drill-down; avoid adding random or continuously changing tag values.

### 3.2. Do Not Rely Solely on the Output Being Monitored

If `inputs.internal` sends metrics through the very InfluxDB output that lost connectivity, those monitoring metrics may also get stuck inside that output's buffer. During an extended outage, the central dashboard may stop receiving the agent's latest status.

Maintain at least one independent observation channel:

- Collect logs and service state from systemd/journald or Windows Event Log.
- Use `outputs.prometheus_client` to expose a local `/metrics` endpoint for Prometheus scraping.
- Use Telegraf Controller/heartbeats for fleet visibility if your organization runs it.
- Monitor queue depth and consumer lag directly on the broker.
- Monitor free disk space where disk buffers reside from the OS level.

Example exposing internal metrics via Prometheus:

~~~toml
[[outputs.prometheus_client]]
  listen = ":9273"
  path = "/metrics"
  namepass = ["internal_*"]
~~~

Expose the endpoint only on required management interfaces/networks. If Prometheus fails to scrape, OS logs and service monitors must still reveal whether Telegraf is running.

### 3.3. Logs and Process Status

By default, Telegraf logs to stderr; under systemd, logs typically land in the journal. On Windows, service startup messages go to the Windows Event Log. You can enable debug logging temporarily during investigations, but turn it off afterward to prevent log bloat and accidental exposure of config details.

Track at minimum:

- Whether the service is running.
- Timestamp of the latest log entry.
- Input/output startup errors.
- DNS, TLS, timeout, authentication, or permission errors.
- Time since last gather and last successful write.
- Restart count and restart reasons.

## 4. Delivery Queues and Output Buffers

### 4.1. Batching and Flushing

Each output plugin maintains its own buffer of metrics awaiting delivery. Telegraf flushes batches up to `metric_batch_size` metrics when `flush_interval` elapses, or sooner once a batch is full.

| Option | Effect | What to Monitor |
|---|---|---|
| `metric_batch_size` | Maximum metrics per write call | Too small increases request overhead; too large risks hitting payload limits/timeouts |
| `flush_interval` | Maximum interval between flushes | Too slow increases latency; too fast increases request overhead |
| `flush_jitter` | Adds random jitter to flushes | Prevents multiple agents from flushing in lockstep and causing write spikes |
| `metric_buffer_limit` | Maximum unsent metrics per output in the memory buffer | Extends outage tolerance at the cost of higher peak RAM usage |

An output can flush before `flush_interval` if a batch fills up. Tune based on metric size, ingest frequency, latency, and destination limits; never copy one set of settings blindly across every agent.

### 4.2. Estimating Outage Tolerance

For the memory buffer, an approximate estimate is:

\[
T_{\text{buffer}} \approx \frac{B}{R}
\]

Where:

- \(B\): `metric_buffer_limit`, in metrics.
- \(R\): rate of metrics entering the output, in metrics/second.
- \(T_{\text{buffer}}\): approximate outage duration before the buffer fills.

For example, if an output receives 500 metrics/second and buffers up to 300,000 metrics:

\[
T_{\text{buffer}} \approx \frac{300{,}000}{500} = 600 \text{ seconds}
\]

That is roughly 10 minutes assuming steady arrival and zero successful writes. This estimate applies per output; other outputs may have different rates and buffer limits.

When the destination goes down, Telegraf keeps failed batches in the buffer and retries on subsequent flushes. Once the memory buffer fills, Telegraf drops the oldest metrics to make room for new ones. Therefore, a steadily growing buffer is an early warning; `metrics_dropped > 0` means data has already been evicted from the buffer.

### 4.3. Post-Outage Recovery Time

Once the destination recovers, the output must drain the backlog while continuing to ingest new metrics. Let:

- \(Q\): pending backlog.
- \(W\): sustainable successful write rate of the output.
- \(R\): ongoing arrival rate of new metrics.

If \(W \leq R\), the backlog cannot shrink. If \(W > R\), the ideal approximate drain time is:

\[
T_{\text{drain}} \approx \frac{Q}{W-R}
\]

For example, with a 200,000-metric backlog, output writing 1,500 metrics/second, and input producing 500 metrics/second:

\[
T_{\text{drain}} \approx \frac{200{,}000}{1{,}500-500} = 200 \text{ seconds}
\]

If the output can barely keep up with the incoming rate, the buffer may never drain back to baseline. Review destination capacity, batch size, output worker counts if supported by the plugin, and source ingest rates.

### 4.4. Memory Buffer vs. Disk Buffer

| Mode | How It Works | Risks and How to Monitor |
|---|---|---|
| `memory` (default) | Buffer lives in process RAM | Pending metrics are lost if Telegraf stops; when full, oldest metrics are dropped |
| `disk` | Each output stores buffered metrics in a write-ahead log under `buffer_directory`; entries are removed after successful writes | Monitor disk space, directory permissions, I/O, and post-restart replay time |

Example enabling disk buffering:

~~~toml
[agent]
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
~~~

Disk buffering preserves pending metrics across Telegraf restarts. Upon restart, Telegraf flushes logged data before moving on to new metrics. Telegraf documentation notes that disk buffers do not automatically cap directory size; if the filesystem fills up, the agent or other services on the host may be impacted.

Disk buffering was introduced in Telegraf v1.32.0. Check release notes and test on your exact running version before broad rollout. Monitor:

- Free space on the filesystem hosting `buffer_directory`.
- Directory size over time.
- Growth rate when the destination disconnects.
- Drain rate after the destination recovers.
- Permissions, ownership, and volume persistence across container/VM restarts.

`buffer_limit` in `internal_write` does not represent disk capacity when using the disk strategy. Telegraf Controller provides a `buffer_fullness` CEL variable for buffer evaluation; with disk buffering, this value can exceed `1.0`. Do not apply memory-buffer `buffer_size / buffer_limit` percentage thresholds to disk buffers.

### 4.5. Multiple Outputs Maintain Independent Buffers

If a Telegraf agent sends metrics to InfluxDB and another system, each output keeps its own buffer and retry loop. One output can stall while the other continues writing normally.

This has two implications:

- Observe `internal_write` grouped by the `output` tag, not just by `host`.
- Never infer destination A is healthy just because destination B writes successfully.

Use `namepass`, `namedrop`, `tagpass`, or `tagexclude` to split streams. Filters should be reviewed as part of the data contract: filtered metrics may be intentional, but misconfigured filters can silently prevent data from ever reaching the target bucket.

## 5. Queue Inputs and Message Acknowledgment

### 5.1. How Tracking Metrics Work

Certain queue-based inputs such as MQTT, Kafka, or AMQP support tracking metrics. With tracking enabled, Telegraf acknowledges messages to the source only after metrics pass through the pipeline and are handed to outputs per plugin semantics.

If Telegraf or the host stops before delivery completes, unacknowledged messages can be redelivered by the broker when the consumer returns. This reduces the risk of losing messages in flight.

**Not every input plugin supports tracking metrics.** Check the specific plugin documentation. Telegraf docs also note that delivery acknowledgment applies to internal plugins; external plugins may acknowledge metrics regardless of actual output delivery.

### 5.2. `max_undelivered_messages`

Tracking-capable inputs may expose `max_undelivered_messages`, capping how many messages Telegraf reads before awaiting acknowledgments.

- Setting it too high can push continuous batches to outputs and bypass normal flush cadence.
- Setting it too low can starve outputs of enough messages to form efficient batches.
- Choose a value aligned with `metric_batch_size`, message rate, output throughput, and broker prefetch limits.

Example with a tracking-capable input:

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt.example.internal:1883"]
  topics = ["factory/+/events"]
  client_id = "telegraf-factory-events"
  qos = 1
  persistent_session = true
  max_undelivered_messages = 1000
  data_format = "json_v2"
~~~

This is an illustrative config; verify exact options and tracking support against your deployed MQTT plugin/version. For Kafka, AMQP, or other queues, option names and acknowledgment semantics may differ.

### 5.3. Tracking Does Not Mean Exactly-Once

Tracking prevents premature acknowledgment to the source, but it does not turn the entire broker → Telegraf → InfluxDB chain into an exactly-once transaction. An output may write successfully while the acknowledgment back to the broker fails to complete, leading to message redelivery.

To handle replays safely:

- Keep the original event timestamp consistent across retries.
- Keep source/device identifying tags consistent.
- Never replace timestamps with `now()` on replay if you want the same event to resolve to the same point identity.
- If business logic needs distinct event tracking, store an event ID as a field or appropriate metadata.
- Evaluate duplicate-write semantics on both destination and consumers before enabling retries/replays.

InfluxDB identifies a point by measurement/table, tag set, and timestamp. Re-writing the same point identity merges/overwrites the field set per engine rules; if the timestamp changes on replay, the record becomes separate points.

### 5.4. Monitoring the Broker Independently of Telegraf

`internal_write.buffer_size` reflects backlog in Telegraf's output, not total queue depth in Kafka/MQTT/AMQP. Collect metrics from the broker or consumer group:

- Queued message count/bytes.
- Consumer lag or offset lag.
- Publish and consume rates.
- Redelivery/retry counts.
- Dead-letter or rejected message counts.
- Age of the oldest message if exposed by the broker.

If broker lag climbs while Telegraf's output buffer stays low, the bottleneck likely lies in the input/consumer or broker. If broker lag stays low while the output buffer climbs, focus on the destination/write path.

## 6. Understanding InfluxDB Write Responses

Telegraf retains batches and retries when output writes fail, yet not every HTTP error carries the same meaning. Inspect response bodies and InfluxDB versions.

### 6.1. InfluxDB OSS 2.x

For InfluxDB OSS 2.x's `/api/v2/write` API:

| HTTP Status | Meaning | Remediation |
|---|---|---|
| `204` | Entire batch written and queryable | Record successful write |
| `400` | Invalid line protocol; batch rejected | Fix formatting, escaping, field types, or precision |
| `401` | Token missing/invalid or lacks write permission | Check token, organization, and bucket |
| `404` | Organization or bucket does not exist | Check target resource and configuration |
| `422` | Some or all points rejected due to semantic errors such as schema conflict/retention | Read response body, identify rejected points |
| `503` | Server temporarily not accepting writes; includes `Retry-After` | Retry as instructed and watch buffers |

InfluxDB OSS 2.x writes synchronously: the response represents the final write outcome and accepted data is queryable. InfluxDB Cloud adds quota/rate-limit behavior, including HTTP `429` in some cases; do not apply Cloud error tables wholesale to all OSS deployments.

### 6.2. InfluxDB 3 Core

In InfluxDB 3 Core, the write API has different semantics:

| HTTP Status | Meaning | Remediation |
|---|---|---|
| `204` | Entire batch ingested | Record success |
| `400` | Some or all data rejected; response body describes rejected points | Read body, distinguish partial write from full-batch rejection |
| `401` | Missing/invalid Authorization or token lacks database write permission | Check token and scope |
| `404` | Database/resource does not exist | Check database name and endpoint |
| `503` | Server temporarily not accepting writes; may include `Retry-After` | Retry after the specified interval |

In InfluxDB 3 Core, with default `no_sync=false`, write responses return only after data is durably written to the WAL. When a batch contains invalid points, never assume `400` means all points were discarded; read the response body to distinguish partial writes from full-batch rejections.
With `no_sync=true`, the server may acknowledge before WAL persistence finishes; latency is lower, but the risk of data loss on process crash before flush is higher. Do not use this mode for irreproducible data unless you accept that durability trade-off.

Starting in InfluxDB 3.12, when the WAL buffer reaches its configured limit, Core may return HTTP `429` indicating the buffer is full and requesting retry after a short delay. This is server backpressure; inspect write latency, WAL buffers, and responses before speeding up transmission.

### 6.3. Fixable Errors vs. Retryable Errors

| Error Class | Examples | Does Retrying Help? |
|---|---|---|
| Transient | Timeouts, network drops, `503`, temporary rate limits | Yes, with backoff/`Retry-After` |
| Authentication | `401`, expired/mis-scoped token | Not until credentials are fixed |
| Resource | `404` missing database/bucket | Not until resource/config is fixed |
| Payload/schema | Malformed line protocol, type conflict, retention rejection | Retrying the exact same batch usually fails again |
| Backpressure | Full server buffer, `429` or `503` depending on version | Can retry after the server drains capacity |

Some output plugins can handle partial writes: acknowledging accepted metrics, discarding rejected ones, and retaining the rest for retry. Never assume all plugins handle partial responses identically. Inspect `metrics_rejected`, `metrics_dropped`, logs, and output plugin responses.

## 7. Tracking Late-Arriving Data

### 7.1. Distinguishing Event Time, Read Time, and Arrival Time

A metric can have several timestamps:

| Timestamp | Meaning | Source |
|---|---|---|
| Event time | When the event/measurement actually occurred | Sensor, application, or message payload |
| Telegraf read/gather time | When Telegraf read or gathered the data | Input plugin/agent |
| Arrival/ingest time | When data arrived at the broker, Telegraf, or InfluxDB | Broker, producer, or instrumented ingest layer |

InfluxDB stores the point timestamp. That timestamp should normally represent the measurement's event time. Never overwrite event time with write time just to make charts look fresh; doing so masks late data and distorts event timelines.

Telegraf parsers can extract timestamps from payloads. Without timestamp configuration, Telegraf assigns the time data was read. For Unix timestamps, choose the exact unit (`unix`, `unix_ms`, `unix_us`, or `unix_ns`); if devices emit local timestamps instead of UTC, configure timezone handling in the parser.

### 7.2. Storing Arrival Timestamps Separately

InfluxDB does not automatically attach a universal arrival timestamp field to every point. If you need end-to-end latency measurement, the producer, broker, or ingest layer must supply an additional ingestion timestamp.

Example event schema:

~~~text
sensor_events,sensor=s-17 temperature_c=28.4,received_at_unix_ns=1735689665000000000i 1735689600000000000
~~~

In this example:

- The trailing timestamp is the measurement's event time.
- `received_at_unix_ns` is an integer field holding when the system received the message.
- The difference between the two reveals arrival delay.

Do not assume Telegraf generates `received_at_unix_ns` automatically. It must be included in the payload by the producer/broker or added by a separate ingest stage. With only an event timestamp, you can measure data age at query time, but not accurately pinpoint transit delay.

### 7.3. Computing Arrival Delay in InfluxDB 3 SQL

If `received_at_unix_ns` is a nanosecond integer field:

~~~sql
SELECT
    time AS event_time,
    to_timestamp(received_at_unix_ns) AS received_at,
    to_unixtime(to_timestamp(received_at_unix_ns))
      - to_unixtime(time) AS arrival_delay_seconds,
    sensor,
    temperature_c
FROM sensor_events
WHERE time >= now() - INTERVAL '24 hours'
ORDER BY time DESC;
~~~

`to_timestamp()` interprets the input integer as a Unix nanosecond timestamp. `to_unixtime()` converts timestamps into Unix seconds for subtraction. If sources use milliseconds or microseconds, convert units appropriately before calling these functions.

### 7.4. Computing Arrival Delay in Flux

In InfluxDB 2.x with Flux, pivot the arrival-time field alongside the measurement field and compare Unix nanoseconds:

~~~flux
from(bucket: "telemetry")
    |> range(start: -24h)
    |> filter(fn: (r) =>
        r._measurement == "sensor_events" and
        (r._field == "temperature_c" or
         r._field == "received_at_unix_ns")
    )
    |> group(columns: ["sensor", "_field"])
    |> last()
    |> group(columns: ["sensor"])
    |> pivot(
        rowKey: ["_time", "sensor"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({
        r with
        arrival_delay_seconds:
            float(v: int(v: r.received_at_unix_ns) - int(v: r._time))
            / 1000000000.0
    }))
~~~

This example assumes each sensor emits points carrying both the measured field and the corresponding arrival timestamp. If the two fields arrive in separate points with different timestamps or tag sets, align them before pivoting. Do not use `last()` to join two streams with different identities.

### 7.5. Measuring Delay by Percentiles and Source

Do not inspect only a single latest point. Calculate and track:

- p50 arrival delay: typical latency.
- p95/p99 arrival delay: tail distribution, useful for spotting abnormal backlogs.
- Percentage of points exceeding SLA, e.g., delayed > 30 seconds.
- Age of the newest point per `site`, `device`, `source`, or `consumer`.
- Gap between consecutive ingests for each source.

If a device reports only every 5 minutes, you cannot apply the same "no data for 1 minute" threshold used for a 1-second sensor. Thresholds must reflect expected cadence, jitter, network behavior, and SLAs.

### 7.6. How Late-Arriving Data Affects Aggregators

Telegraf aggregators use `period` to define the window and `delay` to allow same-cycle inputs time to submit metrics. `grace` defines how long late metrics are still accepted into the next aggregation period per aggregator semantics; it is not an arbitrary backfill mechanism for all historical windows.

Key points to remember:

- `period` is the window size.
- `delay` is the wait time before flushing an aggregate.
- `grace` is the extra window accepting late metrics into the next aggregation period.
- Metrics with timestamps outside the current period are not included in that window.
- `grace` defaults to `0s`.
- `drop_original` defaults to `false`, meaning the aggregator emits aggregates while forwarding original metrics.

Example:

~~~toml
[[aggregators.basicstats]]
  period = "1m"
  delay = "5s"
  grace = "30s"
  drop_original = false
  stats = ["mean", "min", "max"]
~~~

If sources can be delayed by 20 seconds, set `grace` wide enough per aggregator semantics and period so late metrics are still accepted in the next cycle. Increasing `grace` lengthens processing wait times and can increase output latency. If metrics arrive after both window and grace have closed, aggregators do not rewrite past aggregates. Retain raw metrics if reconciliation or backfill is required.

## 8. Monitoring Queries by InfluxDB Generation

### 8.1. InfluxQL on InfluxDB 1.x/2.x

Query the latest status per output:

~~~sql
SELECT
  last("buffer_size") AS buffer_size,
  last("buffer_limit") AS buffer_limit,
  last("metrics_dropped") AS metrics_dropped,
  last("metrics_rejected") AS metrics_rejected,
  last("write_errors") AS write_errors,
  last("write_time_ns") AS write_time_ns
FROM "internal_write"
WHERE time > now() - 15m
GROUP BY "host", "output";
~~~

Query input statistics:

~~~sql
SELECT
  last("gather_errors") AS gather_errors,
  last("gather_timeouts") AS gather_timeouts,
  last("gather_time_ns") AS gather_time_ns,
  last("metrics_gathered") AS metrics_gathered
FROM "internal_gather"
WHERE time > now() - 15m
GROUP BY "host", "input";
~~~

Use `GROUP BY` on `host`, `input`, or `output` to pinpoint failing agents/plugins. Counters are cumulative; inspect increases across sampling intervals rather than alerting whenever a value exceeds 0.

### 8.2. Flux on InfluxDB 2.x

Example fetching the latest `buffer_size` and `buffer_limit` per host/output in memory-buffer mode:

~~~flux
from(bucket: "telegraf_monitoring")
    |> range(start: -15m)
    |> filter(fn: (r) =>
        r._measurement == "internal_write" and
        (r._field == "buffer_size" or r._field == "buffer_limit")
    )
    |> group(columns: ["host", "output", "_field"])
    |> last()
    |> group(columns: ["host", "output"])
    |> pivot(
        rowKey: ["_time", "host", "output"],
        columnKey: ["_field"],
        valueColumn: "_value"
    )
    |> map(fn: (r) => ({
        r with
        buffer_ratio:
            if r.buffer_limit > 0 then
                float(v: r.buffer_size) / float(v: r.buffer_limit)
            else
                0.0
    }))
~~~

Use this ratio only when `buffer_limit` applies to the active buffer strategy. For the disk strategy, monitor the filesystem and buffer directory; do not treat `buffer_limit` as disk capacity.

To investigate slow inputs:

~~~flux
from(bucket: "telegraf_monitoring")
    |> range(start: -30m)
    |> filter(fn: (r) =>
        r._measurement == "internal_gather" and
        (r._field == "gather_time_ns" or
         r._field == "gather_errors" or
         r._field == "gather_timeouts")
    )
    |> group(columns: ["host", "input", "_field"])
    |> last()
~~~

### 8.3. SQL on InfluxDB 3 Core

In InfluxDB 3 Core, internal measurements are queried as tables. Example fetching recent samples:

~~~sql
SELECT
    time,
    host,
    output,
    buffer_size,
    buffer_limit,
    metrics_dropped,
    metrics_rejected,
    write_errors,
    write_time_ns
FROM internal_write
WHERE time >= now() - INTERVAL '15 minutes'
ORDER BY time DESC;
~~~

Example viewing gather errors:

~~~sql
SELECT
    time,
    host,
    input,
    gather_errors,
    gather_timeouts,
    gather_time_ns,
    metrics_gathered
FROM internal_gather
WHERE time >= now() - INTERVAL '30 minutes'
ORDER BY time DESC;
~~~

If a dashboard needs the latest row per host/output, use `GROUP BY`/windowing or a `last` query in the SQL syntax supported by your InfluxDB 3 version. Inspect the actual table schema and query plan when monitoring data spans many agents.

## 9. Practical Alerting Rules

Avoid alerting solely on a brief buffer bump or a single input timeout. Combine current state, rate of change, and sustained duration.

| Signal | Suggested Alert | Meaning |
|---|---|---|
| `internal_write.buffer_size` | Steadily rising or staying near `buffer_limit` over multiple cycles | Output is trailing input rate |
| `internal_write.metrics_dropped` | Counter increases within the evaluation window | Metrics have been evicted from the buffer |
| `internal_write.metrics_rejected` | Steadily rising | Destination/serializer is rejecting metrics |
| `internal_write.write_errors` | Repeated across multiple flushes | Write path errors |
| `internal_write.write_time_ns` | p95/p99 elevated above baseline | Slow destination/network |
| `internal_gather.gather_errors` | Rising per input | Input failing to collect |
| `internal_gather.gather_timeouts` | Rising or exceeding gather interval | Collection plugin taking too long |
| `internal_memstats.heap_in_use_bytes` | Persistently rising alongside buffer | Agent at risk of memory exhaustion |
| Heartbeat `Last Reported` | Exceeds reporting threshold | Agent stopped sending heartbeats |
| Broker consumer lag | Steadily rising or oldest message age exceeds SLA | Telegraf not consuming fast enough |
| Arrival delay p95/p99 | Exceeds source SLA | Data arriving too long after event time |
| Latest event age | Exceeds allowed cadence + jitter | Source may have stopped producing data |

Starting threshold examples (calibrate to actual load):

- Memory buffer > 80% for 3–5 cycles: warning.
- Memory buffer > 95% or `metrics_dropped` rising: critical.
- `metrics_rejected` rising continuously: warning/critical depending on count and error type.
- `write_errors` rising across multiple flushes: warning; critical if combined with near-full buffer.
- Missing heartbeat for > 2–3× expected interval: check agent and Controller.
- Arrival delay p95 exceeds source SLA: late-data alert; sudden p99 spike may indicate backlog or replay.

These thresholds do not replace SLAs. An agent reporting every 60 seconds needs a different last-seen threshold than one reporting every 5 seconds. Disk buffers need volume capacity alerts, not just `buffer_size / buffer_limit` ratios.

### 9.1. Counter Alerts Must Handle Resets

Fields like `metrics_dropped`, `write_errors`, and `metrics_gathered` are cumulative counters. Telegraf restarts can reset counters to 0. When computing rates/deltas:

- Group by host and output/input.
- Sort by timestamp.
- Handle restart-induced counter resets.
- Distinguish missing samples from zero values.
- Avoid computing rates across unreasonable gaps between samples.

Never alert merely because a historical counter is large while flat in the current window. Alert on counter deltas or rates.

### 9.2. Fleet-Scale Heartbeat Monitoring

Telegraf Controller can monitor fleets using `outputs.heartbeat`. The heartbeat plugin is available from Telegraf v1.37.0+. Each heartbeat carries `instance_id`, hostname, and optionally statistics/configs/logs/status.

Example:

~~~toml
[[outputs.heartbeat]]
  url = "https://telegraf-controller.example.internal/agents/heartbeat"
  instance_id = "plant-a-edge-17"
  token = "$TELEGRAF_CONTROLLER_TOKEN"
  interval = "1m"
  include = ["hostname", "statistics", "configs", "logs"]
~~~

Telegraf Controller uses reporting rules to flag agents missing timely heartbeats. In Telegraf v1.38.2+, the heartbeat plugin supports CEL-based status evaluation:

~~~toml
[[outputs.heartbeat]]
  url = "https://telegraf-controller.example.internal/agents/heartbeat"
  instance_id = "plant-a-edge-17"
  token = "$TELEGRAF_CONTROLLER_TOKEN"
  interval = "1m"
  include = ["hostname", "statistics", "configs", "logs", "status"]

  [outputs.heartbeat.status]
    ok = "metrics > 0 && log_errors == 0"
    warn = "log_errors > 0"
    fail = "log_errors > 10"
    order = ["fail", "warn", "ok"]
    default = "ok"
~~~

If expressions reference `log_errors` or `log_warnings`, you must include `logs` or `statistics`; including only `status` leaves log counters at 0 and can produce false-healthy states. Use heartbeat CEL's `buffer_fullness` variable to assess buffers when needed; this is a status-evaluation variable and not necessarily a persistent field in `internal_write`.

Telegraf Controller is a separate fleet-management product. Heartbeats do not replace monitoring brokers, InfluxDB, or the OS; if Controller disconnects, agents may still collect and write telemetry normally.

## 10. Symptom-Based Troubleshooting

| Symptom | Where to Check First | How to Distinguish |
|---|---|---|
| Agent produces no new metrics | Service status, logs, `internal_gather` | Input not running, plugin startup error, or silent source |
| `metrics_gathered` rises while `metrics_written` stays flat | `internal_write`, output logs | Output buffering/retrying or output filters |
| `buffer_size` rises, `write_errors` rises | Network, DNS, TLS, destination health | Unstable write path |
| `metrics_dropped` rises | Buffer limit and output throughput | Buffer full and evicting oldest metrics |
| `metrics_rejected` rises while buffer stays low | Response body, schema, serializer | Metrics rejected by destination rather than queued |
| Low buffer yet high broker lag | Consumer group, broker queue, input plugin | Agent not consuming or input bottlenecked |
| Low broker lag yet high buffer | Output plugin, InfluxDB write API | Consumer keeps up, destination cannot ingest fast enough |
| Telegraf restart loses queued data | `buffer_strategy`, `buffer_directory` | Memory buffer does not persist across restarts |
| Disk buffer keeps growing | Filesystem, destination, write throughput | Output not draining backlog or server blocked |
| Dashboard shows stale data despite write success | Event timestamp, broker timestamp, parser | Data written successfully with old event times |
| Aggregates missing late points | Aggregator `period`, `delay`, `grace` | Metrics arrived after the aggregation window |
| Some fields missing | `metrics_rejected`, response body, field types | Schema conflict, parse error, or partial write |
| Agent running yet Controller shows Not Reporting | Heartbeat URL/token, network to Controller | Heartbeat path failed independently of InfluxDB output |

## 11. Runbook When Buffers Grow or Data Arrives Late

### Step 1 — Identify Scope

- One agent or the entire fleet?
- One output or all outputs?
- One input/source or multiple sources?
- Is the broker queue backlogged?
- Are InfluxDB health/readiness endpoints normal?

If many agents have growing buffers simultaneously, check the destination, network, quotas, and InfluxDB capacity first. If only one agent is affected, inspect that host, plugin, and network path.

### Step 2 — Check Inputs

- Inspect `internal_gather` by `input`.
- Check `gather_errors`, `gather_timeouts`, `startup_errors`.
- Read plugin logs and verify source endpoints are live.
- For service inputs, inspect sockets/listeners and message sources; `interval` may not apply like polling inputs.

### Step 3 — Check Outputs

- Inspect `internal_write` by `output`.
- Determine whether `buffer_size` is growing or has hit its limit.
- Check `write_errors`, `write_time_ns`, `metrics_rejected`, `metrics_dropped`.
- Read response bodies and HTTP statuses.
- Verify URL, token, database/bucket, TLS, payload size, and schema.

Do not raise `metric_buffer_limit` before understanding why the output is not draining. Larger buffers only buy time during an outage; they do not raise destination throughput.

### Step 4 — Protect Queued Data

- If the memory buffer is nearing full, prioritize restoring the output or shedding load deliberately.
- If using disk buffering, verify filesystem free space and permissions.
- Do not manually delete WAL files without understanding buffer internals.
- For queue sources, verify messages are not acknowledged prematurely and broker retention suffices.
- Record the time window where drops/rejections may have occurred for reconciliation.

### Step 5 — Once the Destination Recovers

- Watch buffers drain steadily.
- Ensure successful write throughput exceeds new incoming metric rate.
- Check whether broker queue lag is dropping.
- Compare event time against arrival time to detect late-arriving replayed data.
- Confirm no persistent schema rejections are occurring.
- Monitor disk usage until disk WAL buffers drain.

### Step 6 — Verify Data Post-Incident

- Reconcile source message counts, acknowledged counts, and queryable point counts.
- Look for gaps by host/device and event time.
- Check for duplicates/replays via event ID or point identity.
- Record outage start/end times, dropped/rejected counts, and affected sources.
- Tune buffers, batches, retries, broker prefetch, or capacity based on observed measurements.

## 12. Practice Exercise: Monitoring a Sensor Collection Agent

### 12.1. Scenario

A factory gateway has:

- Telegraf collecting temperatures every 10 seconds.
- An MQTT broker receiving events from sensors.
- InfluxDB 2.x storing telemetry in the `telemetry` bucket.
- A second output writing internal metrics to the `telegraf_monitoring` bucket.
- Grafana reading telemetry and operational health.

Goals:

1. Detect when a sensor input stops collecting.
2. Detect output buffer growth when InfluxDB stops accepting writes.
3. Detect dropped or rejected metrics.
4. Detect MQTT consumer lag.
5. Measure arrival delay from event timestamp to when the broker received the message.

### 12.2. Input and Output Configuration

~~~toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "2s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000

[[inputs.internal]]
  per_instance = true
  collect_memstats = true

[[inputs.mqtt_consumer]]
  servers = ["tcp://mqtt.example.internal:1883"]
  topics = ["factory/+/sensor"]
  client_id = "telegraf-factory-gateway"
  qos = 1
  persistent_session = true
  max_undelivered_messages = 1000
  data_format = "json_v2"

[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal:8086"]
  token = "$INFLUX_TELEMETRY_TOKEN"
  organization = "ops"
  bucket = "telemetry"
  namedrop = ["internal_*"]

[[outputs.influxdb_v2]]
  alias = "telegraf-monitoring"
  urls = ["https://influx.example.internal:8086"]
  token = "$INFLUX_MONITOR_TOKEN"
  organization = "ops"
  bucket = "telegraf_monitoring"
  namepass = ["internal_*"]
~~~

This config demonstrates two independent outputs. The MQTT input must match your payload parser/schema and a plugin version with tracking support if you want post-output acknowledgment. If separating tokens/buckets is unnecessary, a single output with designed buckets/filters can be used.

### 12.3. Designing Event Time and Arrival Time

Source payloads should retain:

- `event_time`: when the sensor took the measurement.
- `broker_received_at`: when the broker received the message or broker-assigned timestamp.
- `sensor_id`: stable sensor identifier.
- Measured fields such as `temperature_c`.

The Telegraf parser must configure the exact timestamp format of `event_time`. Otherwise, Telegraf assigns read time and removes your ability to measure true event lateness.

Store `broker_received_at` as a nanosecond integer field or an unambiguously convertible time representation. Calculate arrival delay and monitor p95/p99 by `sensor_id`/site.

### 12.4. Testing and Acceptance

- `internal_gather` shows no prolonged `gather_errors`/`gather_timeouts`.
- `internal_write.buffer_size` returns to baseline after each flush.
- `metrics_dropped` stays flat under normal operation.
- `metrics_rejected` is 0 or any expected rejections are explained.
- MQTT consumer lag does not grow continuously.
- Arrival delay p95 stays within the source's SLA.
- When simulating an InfluxDB pause, buffers grow and then drain upon recovery.
- If Telegraf restarts while the destination is disconnected, disk buffers or broker replays preserve data as designed.
- Dashboards/alerts detect a missed agent heartbeat even when the telemetry bucket receives no new points.

## 13. Periodic Operations Checklist

### Telegraf Agent

- [ ] `inputs.internal` enabled and routed to the monitoring path.
- [ ] `host`, `input`, `output`, and `version` tags present to distinguish agents/plugins.
- [ ] `alias` or `per_instance` set when multiple plugin instances must be differentiated.
- [ ] Logs and service status collected.
- [ ] Baselines established for Telegraf memory and gather/write times.

### Output Buffers

- [ ] `metric_batch_size`, `flush_interval`, and `flush_jitter` tuned to load.
- [ ] `metric_buffer_limit` sized for metric rate and target outage window.
- [ ] Alerts configured for buffer growth, drops, and rejections.
- [ ] Disk buffers have monitored filesystem capacity, permissions, and I/O.
- [ ] No manual WAL deletion without a runbook.

### Queue Inputs

- [ ] Plugin verified to support tracking metrics if post-output ack is required.
- [ ] `max_undelivered_messages` aligned with batch size and broker settings.
- [ ] Broker queue depth/consumer lag monitored independently.
- [ ] Broker retention/persistent sessions cover expected outages.
- [ ] Replay and duplicate handling designed around stable event timestamps/identities.

### Late-Arriving Data

- [ ] Parser preserves source event timestamps.
- [ ] Arrival timestamps instrumented separately when measuring end-to-end lag.
- [ ] p95/p99 arrival delay and latest-event age tracked per source.
- [ ] Aggregator `delay`/`grace` set to match real lateness.
- [ ] Raw events retained when reconciliation/backfill is needed.

### InfluxDB Destination

- [ ] HTTP write status codes and response bodies monitored.
- [ ] Transient errors distinguished from authentication, resource, and schema errors.
- [ ] Tokens, databases/buckets, retention, and timestamp precision verified.
- [ ] Capacity, memory, WAL, or rate limits monitored per InfluxDB version.
- [ ] Post-outage reconciliation procedure established.

## 14. Exercises and Solutions

### Exercise 1 — Buffer Growing Without Drops

`buffer_size` climbs from 1,000 to 7,000, `buffer_limit` is 10,000, and `metrics_dropped` remains 0. What is happening?

**Answer:** The output is accumulating a backlog and has not hit its cap yet. Check buffer growth rate, `write_errors`, `write_time_ns`, and destination health. This is an early warning before drops occur.

### Exercise 2 — Buffer Full

`buffer_size` stays equal to `buffer_limit` and `metrics_dropped` rises. What is the priority action?

**Answer:** Restore the output or reduce the backlog by fixing why the destination is slow. Raising the buffer only extends outage tolerance and RAM consumption without increasing throughput.

### Exercise 3 — How Do Drops Differ from Rejections?

`metrics_dropped` rises while `metrics_rejected` stays flat. What can be concluded?

**Answer:** Metrics were evicted from the buffer before sending, typically because the buffer filled. There is no evidence the destination rejected them; inspect output backpressure and buffer capacity.

### Exercise 4 — Rejected Points

`metrics_rejected` rises, buffers barely grow, and InfluxDB returns a field type conflict error. Should you raise `metric_buffer_limit`?

**Answer:** No. This is a schema/semantic error. Fix the field type or upstream data; retrying the same batch will not resolve deterministic validation errors.

### Exercise 5 — Source Queue Backlogged

`internal_write.buffer_size` is low while Kafka consumer lag climbs. Where should you look?

**Answer:** Check the input plugin, consumer group, partition assignments, broker/network, and consume speed. An uncongested output does not mean Telegraf is keeping up with reading the queue.

### Exercise 6 — Tracking Metrics

If Telegraf crashes before acknowledging a message to the broker, what can happen?

**Answer:** Unacknowledged messages can be redelivered by the broker. This reduces message loss but can cause replays; design stable point identities and event timestamps accordingly.

### Exercise 7 — Disk Buffer

Disk buffering is active, yet `buffer_limit` does not reflect the backlog. What should you monitor?

**Answer:** Monitor filesystem space, `buffer_directory` size, WAL growth/drain rates, and write throughput. `buffer_limit` does not represent disk-strategy capacity.

### Exercise 8 — Old Event Times

InfluxDB returns write success, yet dashboards display points timestamped 20 minutes ago. Is this necessarily write latency?

**Answer:** Not necessarily. Data may have been sent late while retaining its original event timestamp. A separate arrival timestamp is required to measure transit delay; the point timestamp shows only event time.

### Exercise 9 — Parser Missing Timestamp Configuration

Payloads include an event timestamp, but the Telegraf parser does not read that field. Which timestamp is assigned?

**Answer:** Telegraf assigns the time the data was read. Configure the parser to extract the source timestamp if you want to preserve event time.

### Exercise 10 — Aggregator Grace

An aggregator has `period = 1m` and `grace = 0s`. Will a metric arriving after the window flushes be added to the old aggregate?

**Answer:** Not under this default configuration. Set `grace` to match source lateness and retain raw metrics if later arrivals must be reconciled.

### Exercise 11 — HTTP 400 vs. 503

InfluxDB returns `400` due to invalid line protocol or `503` due to service unavailability. Is the handling the same?

**Answer:** No. `503` is transient and can be retried per `Retry-After`. `400` from malformed payloads requires fixing the data/config; retrying the identical batch will not make it valid.

### Exercise 12 — InfluxDB 2.x Partial Write

InfluxDB OSS 2.x returns `422 Unprocessable Entity`. Could points in the batch still have been written?

**Answer:** Yes. The response body details rejected points; accepted data is still ingested and queryable. Reconcile partial writes instead of assuming the entire batch was lost.

### Exercise 13 — InfluxDB 3 Core Partial Write

InfluxDB 3 Core returns `400 Bad Request`. Could valid points still have been ingested?

**Answer:** Yes. Core can ingest valid lines while rejecting invalid ones; the response body lists rejected points. Distinguish these semantics from InfluxDB OSS 2.x `400` behavior.

### Exercise 14 — Heartbeats Present Without Telemetry

Telegraf Controller continues receiving heartbeats, yet InfluxDB has no new sensor metrics. What does this prove?

**Answer:** The agent is still sending heartbeats, but it does not prove the sensor input or telemetry output is working. Check `internal_gather`, `internal_write`, broker lag, and event times.

### Exercise 15 — Missing Heartbeats

An agent emits no new heartbeats, yet broker consumer lag stays healthy and InfluxDB telemetry keeps arriving. Could the agent be dead?

**Answer:** The heartbeat path itself may be broken, or Controller/network connectivity has an issue. Check service status, logs, heartbeat endpoint, and telemetry outputs independently.

### Self-Check Questions

1. **Since which Telegraf version is `inputs.internal` available?** v1.2.0+.
2. **What does `internal_agent` report?** Overview of gathered/written/dropped/rejected metrics and gather/write errors.
3. **What does `internal_gather` help investigate?** Which input is slow, failing, or timing out.
4. **What does `internal_write` help investigate?** Output buffers, write errors, rejections, drops, and write times.
5. **How does `metrics_dropped` differ from `metrics_rejected`?** Dropped means evicted from buffer; rejected means refused by the service/serializer.
6. **Does `metrics_filtered` always indicate data loss?** No; it can reflect intentional filtering or metrics routed to other outputs.
7. **Does each output have its own buffer?** Yes.
8. **What does Telegraf do when the memory buffer fills?** Drops the oldest metrics to make room for new ones.
9. **What unit is `metric_buffer_limit` measured in?** Unsent metrics per output.
10. **Where does the disk buffer store data?** A write-ahead log inside `buffer_directory`.
11. **Does the disk buffer automatically cap directory size?** No; filesystems must be monitored.
12. **In which Telegraf version was disk buffering introduced?** v1.32.0.
13. **What does `flush_interval` mean?** Maximum time between output flushes.
14. **What happens when a batch fills before `flush_interval`?** The output can flush early.
15. **How do tracking metrics help queue inputs?** Messages are acknowledged only after metrics are handed to outputs per plugin semantics.
16. **Do all input plugins support tracking metrics?** No; verify per specific plugin.
17. **What is `max_undelivered_messages` used for?** Limiting messages read but not yet acknowledged.
18. **Do tracking metrics guarantee exactly-once delivery?** No; messages can be replayed if acknowledgments do not complete.
19. **Why must event timestamps stay stable across replays?** So the same event keeps its identity by measurement/tag set/timestamp.
20. **What time does an InfluxDB point timestamp typically represent?** Data event/measurement time.
21. **If a parser does not extract a source timestamp, what time does Telegraf assign?** The time the data was read.
22. **Does InfluxDB automatically add an arrival timestamp to every point?** No universal arrival field exists; instrument it separately if needed.
23. **What should `received_at_unix_ns` store?** When the message was received at the producer/broker/ingest layer.
24. **How is arrival delay computed?** Arrival time minus event time.
25. **What is an aggregator's `period`?** Aggregation window size.
26. **What is an aggregator's `delay`?** Wait duration before flushing the aggregate.
27. **What is an aggregator's `grace`?** Extra window accepting late metrics.
28. **What is the default `grace`?** 0 seconds.
29. **Which HTTP status does InfluxDB OSS 2.x use for partial writes?** `422 Unprocessable Entity`.
30. **Can InfluxDB 3 Core return `400` on a partial write?** Yes; inspect the response body to distinguish ingested lines from rejected ones.
31. **What does `503` typically indicate?** The server is temporarily not accepting writes; check `Retry-After`.
32. **When can InfluxDB 3.12 return `429`?** When the WAL buffer reaches its limit and writes are temporarily rejected.
33. **Why shouldn't you subtract written from gathered to infer lost metrics?** Multiple outputs, filters, processors, aggregators, and counter resets make the two totals non-equivalent.
34. **From which Telegraf version is the heartbeat output available?** v1.37.0+.
35. **Which version is needed for CEL status evaluation in heartbeats?** Telegraf v1.38.2+.
36. **Do heartbeats prove the InfluxDB output is healthy?** No; monitor outputs and write paths separately.
37. **Why monitor broker lag alongside `internal_write`?** Output buffers do not reflect queue depth in the broker.
38. **When buffers drain after an outage, what must be checked?** Drain throughput, rejected points, duplicates/replays, and event lateness.
39. **Does increasing buffers fix a slow destination?** No; it only extends outage tolerance.
40. **Which metric best tracks end-to-end delay?** Percentiles of arrival delay between receive timestamp and event timestamp, per source.

## 15. Official References

- [Telegraf — Monitor Telegraf](https://docs.influxdata.com/telegraf/v1/administer/monitor/).
- [Telegraf — Internal input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/).
- [Telegraf — Data pipeline, buffering and delivery](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/).
- [Telegraf — Output plugins and write failures](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/).
- [Telegraf — Common plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/).
- [Telegraf — Metrics and tracking metrics](https://docs.influxdata.com/telegraf/v1/concepts/metrics/).
- [Telegraf — Parse incoming data and timestamps](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/).
- [Telegraf — Heartbeat output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/heartbeat/).
- [Telegraf Controller — Set agent statuses](https://docs.influxdata.com/telegraf/controller/agents/status/).
- [Telegraf Controller — Monitor agents](https://docs.influxdata.com/telegraf/controller/agents/monitor/).
- [InfluxDB OSS 2.x — Troubleshoot write responses](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
- [InfluxDB 3 Core — Troubleshoot write responses and rejected points](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/).
- [InfluxDB 3 Core — Line protocol timestamp](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
- [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/).
- [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/).
 - [InfluxDB 3 Core — WAL buffer and write configuration](https://docs.influxdata.com/influxdb3/core/reference/config-options/).

**Remember:** Monitor inputs, output buffers, broker queues, and arrival delay separately. `metrics_dropped`, `metrics_rejected`, and `metrics_filtered` represent three different states. Full memory buffers drop oldest metrics; disk buffers persist a WAL that requires disk space monitoring. Queue tracking reduces message loss risk without guaranteeing exactly-once delivery. Preserve original event timestamps and instrument arrival timestamps separately to measure late data. Always read HTTP responses per your exact InfluxDB version before deciding whether to retry or fix payloads.
