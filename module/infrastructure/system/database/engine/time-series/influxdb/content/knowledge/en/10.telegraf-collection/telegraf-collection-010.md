# Monitoring Parser Errors, Output Errors, Data Loss, and Buffer Bottlenecks

> **Chapter:** Collection with Telegraf  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Monitoring and diagnosing Telegraf collection health: parser/input, pipeline, output, buffering, data loss, and fleet observability. Examples use Telegraf v1 and InfluxDB 3 Core; output/edition differences must be checked against your deployed plugins.

## 1. Why Monitor Telegraf Itself?

Telegraf sits between data sources and InfluxDB. An empty InfluxDB dashboard does not immediately tell where a failure occurred: sensors may have stopped sending, a parser may be failing on payloads, a processor may be misfiltering metrics, an output may have lost connectivity, or a buffer may have filled and dropped older data. Checking only the InfluxDB server misses faults right at the collector host.

Imagine a gateway on a packaging line. The MQTT input still receives messages, yet new firmware changed JSON `temperature` into a nested object; the legacy parser can no longer turn payloads into metrics. Telegraf keeps running and the InfluxDB output stays connected, yet dashboards show no fresh temperatures. Another scenario: parsing works fine, yet the output token lost write permission; buffers climb until Telegraf drops the oldest metrics. Both incidents look identical on dashboards while demanding completely different fixes.

This lesson focuses on **observing metric flow and distinguishing failure modes**. It is not a comprehensive guide to configuring every parser or designing generic retry policies; use these indicators and tests to isolate the exact failing stage.

After this lesson, learners can:

1. Distinguish **parser/input errors**, pipeline processing errors, output serialization/write errors, and destination connection failures.
2. Use `--test`, `--once`, file output, and debug logs purposefully to isolate faults.
3. Enable `inputs.internal` and read `internal_agent`, `internal_gather`, and `internal_write` to spot collection issues, rejected/dropped metrics, and buffer pressure.
4. Recognize data loss caused by parsers, filters, full memory buffers, full disks, rejected writes, or stopped agents.
5. Build alerts for backlogs, drops, write errors, and silent agents, while recognizing the limits of self-monitoring when the monitoring output itself fails.

## 2. Inspecting the Entire Pipeline Before Diagnosing

A Telegraf metric traverses several stages:

```mermaid
flowchart LR
  A["Source: file / MQTT / HTTP / sensor"] --> B["Input plugin"]
  B --> C["Parser: JSON / CSV / Influx / ..."]
  C --> D["Metric filters"]
  D --> E["Processors"]
  E --> F["Aggregators"]
  F --> G["Per-output buffer"]
  G --> H["Serializer + Output plugin"]
  H --> I["InfluxDB / destination"]
  C -. "parse error" .-> X["Logs / diagnostics"]
  H -. "write error" .-> Y["Buffer + retry next flush"]
  G -. "buffer full" .-> Z["Metrics dropped"]
```

Telegraf does not retain raw data copies like a long-term message store. For inputs reading raw data, parsers turn payloads into metrics comprising measurement name, tags, fields, and timestamp. Processors/aggregators then transform, summarize, or filter them. Output plugins accept metrics passing their filters, serialize to target format, and write in batches.

| Stage | What Happens | Signals to Watch |
| --- | --- | --- |
| Source / input | Reads files, polls APIs, consumes MQTT, collects CPU/sensors | Is input receiving data? Poll timeouts? Service input still connected? |
| Parser | Converts payload into metrics | Parse errors, JSON schema drift, invalid timestamps, wrong value types |
| Filter / processor / aggregator | Filters, renames/scales, tags, aggregates | Intentional drops? Processor errors? Aggregator window still open? |
| Output buffer | Holds metrics awaiting successful writes | Growing `buffer_size`? Hitting `buffer_limit`? Fast-growing disk buffer? |
| Output / serializer | Formats payload and sends to destination | Serialization errors, timeouts, DNS/TLS, 401/403, 4xx/5xx, rejected metrics |
| InfluxDB | Authenticates, validates schema, writes and persists | HTTP status, field type/schema errors, wrong database/bucket, wrong query filter |

**Diagnostic rule:** identify the last stage verified as healthy, then inspect the next stage downstream. Never conclude "InfluxDB lost data" just because a query returns empty; conversely, do not blame the parser when `internal_write.buffer_size` is climbing and outputs log auth errors.

## 3. Distinguishing Parser Errors from Input Errors

### 3.1. What Does a Parser Do?

Input plugins reading raw data typically expose `data_format` to select a parser. The parser constructs metrics from raw bytes. For JSON, three common parsers serve different needs:

| Parser | Best When | What to Check |
| --- | --- | --- |
| `json` | Flat, simple JSON | Does live payload match the flat structure expected? |
| `json_v2` | Complex JSON objects needing detailed config | Do paths, fields/tags, types, and nesting still match? |
| `xpath_json` | Selecting JSON with XPath; fits complex structures/arrays | Do expressions match live payloads? Current docs recommend considering it for new configs, especially with arrays |

A failing parser does not necessarily crash Telegraf. An input can keep pulling subsequent messages while logging parse errors for bad payloads. Always inspect **logs for the exact plugin instance**, not merely whether the service process is up.

Common upstream changes breaking parsers:

- Firmware changes `temperature_c: 38.2` to `temperature_c: "38.2"`; parsers or processors may handle the new type unexpectedly.
- JSON moves top-level `device_id` into `device.id`; old configured paths stop matching.
- A timestamp switches from Unix milliseconds to RFC3339 while `timestamp_format` keeps the old setting.
- CSV adds or reorders columns while parser config relies on positional order.
- An HTTP input receives an HTML error page or proxy message instead of JSON; the parser errors even though HTTP connected.

### 3.2. Distinguishing Parse Errors from Missing Data

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| Input logs parse errors | Payload format/field/path/timestamp mismatch | Grab a sample source payload, run `--test`, check `data_format` config |
| No error logs, yet `metrics_gathered` stops rising | Source silent, plugin not polling, service input awaiting messages, or post-gather filter | Check source health, input logs, `internal_gather`, and filters |
| `--test` prints fewer metrics than expected | Parser emits subset, input filters drop metrics, or source data incomplete | Compare raw payload against parsed Telegraf metrics |
| `--test` prints nothing for MQTT/HTTP listener | Service input waits for pushed data and exits too early | Pass `--test-wait <seconds>` or test during normal service run |
| Metrics appear with skewed timestamps | Timestamp unconfigured, wrong format, or wrong source timezone | Check `timestamp_format`, precision, and UTC/local timezone rules |

**Telegraf does not save unparsed raw payloads for later replay.** For critical business streams, keep original messages in a broker/queue or quarantine store prior to parsing; error logs aid diagnosis without replacing raw retention.

### 3.3. Testing Parsers Without Writing to InfluxDB

Run a single collection pass:

```powershell
telegraf --config .\telegraf.conf --test
```

`--test` runs inputs, processors, and aggregators and prints metrics to stdout; **output plugins do not run**, so nothing writes to InfluxDB. For service inputs waiting on messages, run:

```powershell
telegraf --config .\telegraf.conf --test --test-wait 10
```

Compare emitted metrics against source payloads: measurement, tags, fields, types, and timestamps. If `--test` fails, fix the parser/input before investigating outputs.

## 4. Distinguishing Output, Serializer, and Destination Errors

Successful parsing does not mean data was stored. Output plugins still filter, serialize, and deliver payloads to the server. Common failure categories:

| Category | Examples | Signals |
| --- | --- | --- |
| Output config | Wrong URL, wrong database/bucket, missing plugin | Startup error or inability to connect |
| Network / DNS | Unresolved DNS, routing/firewall, connection reset | Timeout, `connection refused`, `no such host` |
| TLS | Untrusted CA, hostname mismatch, expired cert | `x509`/TLS handshake error |
| Auth / permissions | Invalid token, missing database/bucket write scope | HTTP 401/403 |
| Schema / data types | Field flipped float to string, tag/field collision, invalid table name | HTTP 400/422 or server/plugin rejection |
| Request limits | Oversized batch | HTTP 413 or payload error |
| Throttling / availability | Overloaded server, full WAL buffer, Cloud quota | HTTP 429/503 or `Retry-After` |
| Serialization | Metric unrepresentable in output `data_format`/serializer | Error prior to or during write; destination may never receive request |

### 4.1. Separating Serialization Errors from Connection Errors

If `--test` shows valid metrics yet outputs fail to write, temporarily add a file output in a lab config:

```toml
[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
```

Then run one complete pass:

```powershell
telegraf --config .\telegraf.conf --once
```

`--once` runs inputs, processors, aggregators, and outputs. The file output displays the serialized Line Protocol; if file output fails too, inspect the metric/serializer. If file output succeeds while InfluxDB output fails, investigate URL, TLS, token, permissions, database/bucket, schema, and HTTP responses.

Use this only for isolation—never leave debug file outputs logging sensitive payloads in production. Remove the file output once done and protect logs holding internal tags/fields.

### 4.2. Logs and Debug Level

By default Telegraf logs to **stderr**; under systemd, logs go to **journal**. On Windows, service startup messages appear in the **Windows Event Log**. When diagnosing, temporarily enable:

```toml
[agent]
  debug = true
```

Debug logs reveal loaded plugins, output connections, startup state, and richer error details. Once the root cause is found, restore normal log levels to avoid noisy I/O, disk bloat, and accidental secret exposure. Configure log files and rotation per Telegraf and OS logging settings.

## 5. Reading Self-Metrics with `inputs.internal`

Telegraf includes the `internal` input plugin to collect statistics on the agent and its plugins. These metrics flow through the normal pipeline, so they can be written to InfluxDB, files, or another monitoring destination.

Example:

```toml
[[inputs.internal]]
  collect_memstats = true
  per_instance = true
```

`per_instance = true` breaks statistics down per plugin instance rather than aggregating only by plugin type. When running multiple inputs or outputs of the same type, assign clear `alias` names to identify each instance's stats.

### 5.1. Key Measurements

| Measurement | Scope | Key Fields | Questions Answered |
| --- | --- | --- | --- |
| `internal_agent` | Agent-wide summary | `metrics_gathered`, `metrics_written`, `metrics_rejected`, `metrics_dropped`, `gather_errors`, `gather_timeouts`, `write_errors` | How is the agent gathering, writing, rejecting, or dropping metrics overall? |
| `internal_gather` | Per input plugin type/instance | `errors`, `gather_errors`, `gather_time_ns`, `gather_timeouts`, `metrics_gathered`, `startup_errors` | Which input is erroring, slow, or silent? |
| `internal_write` | Per output plugin type/instance | `buffer_size`, `buffer_limit`, `errors`, `metrics_added`, `metrics_dropped`, `metrics_filtered`, `metrics_rejected`, `metrics_written`, `startup_errors`, `write_errors`, `write_time_ns` | Which output is falling behind, rejecting, or dropping data? |
| `internal_memstats` | Go runtime memory | `heap_alloc_bytes`, `heap_sys_bytes`, `num_gc`, `total_alloc_bytes`, and other runtime fields | Is the agent showing memory growth or GC pressure? |

### 5.2. Easily Misread Counters

- **`metrics_gathered`:** metrics successfully collected by inputs. Not necessarily equal to source message counts; one message can emit multiple metrics or zero metrics.
- **`metrics_written`:** metrics successfully written by outputs. With multiple outputs, the sum does not represent unique points in InfluxDB.
- **`metrics_rejected`:** metrics rejected by the destination service or serialization. Inspect logs/output responses for reasons.
- **`metrics_dropped`:** metrics evicted from buffers unsent, usually due to buffer overflow.
- **`metrics_filtered`:** metrics excluded by output filters. Often intentional, not automatically data loss.
- **`gather_errors` / `write_errors`:** failed gather/write operations; excludes startup errors.
- **`startup_errors`:** errors during plugin startup; inspect alongside config/load logs.
- **`buffer_size`:** metrics currently queued in the output buffer; **`buffer_limit`** is configured memory buffer capacity.

Do not compute `metrics_gathered - metrics_written` and call that lost metrics: processors/aggregators can alter or synthesize metrics, output filters intentionally exclude metrics, multiple outputs buffer independently, and counters operate at different scopes. Always compare **trends within the same plugin instance, time window, and pipeline**.

### 5.3. Inspecting Per Input/Output Instance

`internal_gather` carries tag `input=<plugin_name>` plus version metadata; `internal_write` carries `output=<plugin_name>`. With `per_instance` or `alias`, separate instances of the same type stay distinct. Never rely purely on global totals: an MQTT input can fail while CPU stays fine; an InfluxDB output can stall while file output writes normally.

Illustrative symptom interpretation:

| Observation | Initial Interpretation |
| --- | --- |
| `internal_gather.errors` rises on `input=mqtt_consumer`, `metrics_gathered` flat | Inspect broker, subscription, payload, and MQTT parser |
| `internal_gather.gather_timeouts` rises on `input=snmp` | SNMP polls exceed interval or device/network is slow |
| `internal_write.write_errors` and `errors` rise on InfluxDB output | Inspect HTTP status/response, connectivity, auth, schema |
| `internal_write.buffer_size` climbs toward `buffer_limit` | Output cannot write as fast as metrics enter |
| `internal_write.metrics_rejected` rises without sustained buffer growth | Destination/serializer rejects metrics; inspect schema and types |
| `internal_write.metrics_dropped` rises | Metrics were evicted; investigate buffer saturation and outages |

`internal` is self-observability, not an infallible source of truth. If the sole output monitoring Telegraf is the very output failing, fresh self-metrics will not reach InfluxDB either. Pair with external logs, independent monitoring, or a heartbeat/Controller to detect silent agents.

## 6. Recognizing Buffer Bottlenecks and Data Loss

Each output plugin owns **its own buffer**. Telegraf sends batches up to `metric_batch_size` metrics every `flush_interval`, or sooner when a batch fills. When the target is unreachable, failed batches stay buffered and retry on the next flush. If the target remains slow, buffers grow.

### 6.1. Memory Buffers

`buffer_strategy = "memory"` is the default:

- Buffers keep metrics in RAM per output.
- `metric_buffer_limit` caps queued metrics per output.
- When full, Telegraf **drops oldest metrics** to make room for new ones.
- When Telegraf stops or gets killed, RAM-buffered metrics are lost.

This creates silent data loss easily missed: the agent stays running and inputs keep collecting, yet older points vanish once buffers overflow. Monitor both `buffer_size` and `metrics_dropped`; service uptime checks alone are insufficient.

### 6.2. Disk Buffers

With `buffer_strategy = "disk"`, each output writes its buffer to a write-ahead log (WAL) inside `buffer_directory`. Successful writes clear entries; after restarts, Telegraf flushes queued WAL entries ahead of new metrics.

**Version note:** current Telegraf docs flag disk-backed buffers as **experimental**. Before production adoption, read release notes for your exact Telegraf version, test restarts/upgrades/rollbacks, and validate WAL behavior on real volumes. Never assume it substitutes for a durable message queue out of the box.

**Disk buffers do not enforce an automatic disk cap.** During prolonged outages, the buffer directory can grow until the volume fills completely. Monitor:

- Size and growth rate of `buffer_directory`.
- Free space on the WAL volume.
- Estimated backlog age and drain rate after server recovery.
- File write errors, permissions, antivirus/backup locks, offline disks, or ephemeral volumes wiped on restart.

Disk buffers reduce loss across Telegraf restarts, yet do not replace durable queues with retention, replication, and DLQs. If disks fill, even buffering fails; apply backpressure and alert early.

### 6.3. Estimating Buffer Outage Horizon

Suppose an output receives `R = 200 metrics/sec` with `metric_buffer_limit = 10,000 metrics`. Ignoring batch variance, approximate hold duration is:

```text
buffer_horizon ≈ metric_buffer_limit / incoming_rate
               ≈ 10,000 / 200
               ≈ 50 seconds
```

This is a rough memory-buffer estimate. Multi-field metrics change bytes/metric; multiple outputs maintain independent buffers; input bursts or partial flushes alter real hold time. Surviving a 30-minute outage at 200 metrics/sec cannot be achieved with 10,000 metrics; it takes roughly `200 × 1,800 = 360,000 metrics` (before headroom) or an external durable queue.

For disk buffers, do not estimate hold duration from `metric_buffer_limit` alone; measure WAL directory growth and disk capacity under realistic load tests.

### 6.4. Distinguishing Dropped, Rejected, and Filtered

| State | Meaning | What to Do |
| --- | --- | --- |
| Dropped | Metric evicted from buffer unsent | Investigate full buffer, output outage, disk/RAM; assess lost time range |
| Rejected | Destination service or serializer refused metric | Read parser/schema/HTTP errors; fix payload or permissions |
| Filtered | Metric excluded by output filters | Verify `namepass`, `tagpass`, `fieldpass`, etc.; confirm intentional |
| Buffered/pending | Metric still waiting for successful output | Watch buffer size/age, destination health, and drain rate |

Never lump all these counters into a single "data loss" number. Filtering may be deliberate; rejections never entered the database; drops confirm buffer eviction; buffered metrics are merely waiting.

## 7. Configuring a Self-Monitoring Agent

The example below uses **Telegraf 1.38+** to collect CPU and internal stats, writing to **InfluxDB 3 Core**. This is an illustrative lab config assuming the token and database already exist:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  metric_batch_size = 1000
  metric_buffer_limit = 10000
  buffer_strategy = "disk"
  buffer_directory = "C:/ProgramData/telegraf/buffer"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.internal]]
  collect_memstats = true
  per_instance = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "telegraf_observability"
```

For **InfluxDB OSS 2.x**, replace the v3 output with `[[outputs.influxdb_v2]]` and configure `organization`, `bucket`, and `token` for your 2.x server. Do not leave two outputs running in production unless dual-writing intentionally with capacity accounted for.

### 7.1. Querying `internal_write` in InfluxDB 3 Core

Inspect buffer usage and output errors over the past hour:

```sql
SELECT
  time,
  output,
  buffer_size,
  buffer_limit,
  metrics_dropped,
  metrics_rejected,
  write_errors
FROM internal_write
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 200;
```

Quickly summarize which output saw drops:

```sql
SELECT
  output,
  MAX(metrics_dropped) AS latest_dropped,
  MAX(buffer_size) AS peak_buffer_size,
  MAX(buffer_limit) AS configured_buffer_limit
FROM internal_write
WHERE time >= now() - INTERVAL '1 hour'
GROUP BY output;
```

Counters in `internal_*` are cumulative per plugin semantics; `MAX()` above simply shows the peak value in the window, not necessarily **newly occurring** drops. To compute error rates, take deltas between samples or use rate functions supported by your SQL version. With disk buffers, `buffer_limit` is not a disk quota; monitor the WAL directory at the OS level.

### 7.2. Querying `internal_gather` to Spot Failing Inputs

```sql
SELECT
  time,
  input,
  errors,
  gather_errors,
  gather_timeouts,
  metrics_gathered,
  startup_errors
FROM internal_gather
WHERE time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 200;
```

If `mqtt_consumer` shows rising `errors` while `cpu` keeps reporting, focus on the broker, subscription, payload, or MQTT parser; if all inputs go quiet, inspect the service process, agent config, networking, or OS permissions. Always correlate logs by timestamp.

### 7.3. Equivalent Query on InfluxDB OSS 2.x

On OSS 2.x, self-metrics land in the target bucket. Example Flux query for buffer metrics:

```flux
from(bucket: "telegraf_observability")
  |> range(start: -1h)
  |> filter(fn: (r) => r._measurement == "internal_write")
  |> filter(fn: (r) =>
    r._field == "buffer_size" or
    r._field == "metrics_dropped" or
    r._field == "write_errors"
  )
  |> yield(name: "output_health")
```

Match the bucket and time range to where Telegraf actually writes. Do not paste v3 SQL into the 2.x Flux Data Explorer.

### 7.4. Never Self-Monitor Solely Through the Failing Output

If Telegraf has only one InfluxDB output and that server goes down, `inputs.internal` keeps collecting stats yet has **nowhere to send fresh self-metrics**. To prevent blind spots:

- Keep logs independent of the target InfluxDB (Windows Event Log, systemd journal, or a separate log collector).
- Use process/service monitoring to detect dead agents, crash loops, or stopped services.
- For fleets, consider the heartbeat output and **Telegraf Controller** to track reporting agents, error counts, and plugin statistics.
- Send heartbeat/health signals to an independent destination if architecture permits.
- Alert on **missing agent heartbeats** from an external system, never solely from a dashboard querying the very server that lost connectivity.

A debug file output is not a sustainable monitoring solution if it writes to the same local disk running out of space. Keep observability channels independent of the monitored component.

## 8. Isolating Data Loss by Layer

Data loss can occur before metric creation, mid-pipeline, in output buffers, or post-ingest. Use this table to distinguish layers:

| Layer | Signal | What May Be Lost | Evidence to Preserve |
| --- | --- | --- | --- |
| Source / broker | Source sequence/offset gaps; messages never reach agent | Messages never delivered to Telegraf | Broker lag, source counters, sequence IDs, device logs |
| Parser | Parse errors; missing corresponding metrics | Raw messages failed conversion to metrics | Raw payloads, parser errors, source schema version |
| Input filter | Input collects yet metrics filtered pre-pipeline | Metrics excluded by filter | `namepass`/`tagpass`/`fieldpass` configs and source stats |
| Processor / aggregator | Metrics altered, dropped, or window still open | Raw or aggregated metrics absent as expected | Processor/aggregator configs, filters, timestamps, logs |
| Output filter | `metrics_filtered` rises | Metrics omitted from that output, possibly intentionally | Filters on that exact output instance |
| Output buffer | `metrics_dropped` rises; buffer hits limit | Oldest metrics evicted to make space | `internal_write`, RAM/disk space, outage duration |
| Serializer / output | `metrics_rejected`, `write_errors`, or serialize error | Metrics not yet accepted by destination | Logs, HTTP responses, serialized payloads |
| InfluxDB / query | Output reports success yet query returns empty | Possible wrong database/bucket/time range, retention, or filter; not yet proof of loss | Write responses, schema, timestamps, query, retention |

### 8.1. End-to-End Tracking with Heartbeats/Sequences

Telegraf's internal counters reveal agent health, yet cannot prove **every device message** reached the database. For critical event or telemetry streams, add end-to-end signals:

1. Sources emit a periodic heartbeat carrying `source_id` and a monotonically increasing sequence number.
2. Gateways/brokers record received message counts, offsets, or last processed sequence.
3. Telegraf emits an independent heartbeat metric decoupled from business payload parsing.
4. Downstream monitoring tracks last heartbeat timestamp, sequence gaps, and ingest lag.
5. On sequence gaps, compare broker/gateway logs to separate network drops, parser rejections, queue overflows, and output drops.

Sequences verify flow integrity; they do not magically turn InfluxDB into an exactly-once system. When strict uniqueness is needed, retain source IDs/offsets and handle deduplication in queues or upstream apps.

### 8.2. Ingest Latency and Silence Duration

When data carries device timestamps, compare:

- **Event time:** when the device measured or generated the event.
- **Receive time:** when Telegraf/gateway received the payload.
- **Write/ingest time:** when InfluxDB accepted the write.

Gaps between these expose network lag, queue backlogs, and server write latency. If parsers lack timestamp config, Telegraf assigns read time, making event-time lag invisible from stored timestamps. Set device-silence thresholds around emission cadence plus expected network latency to avoid false alarms from batching or windowed aggregation.

### 8.3. When Suspecting High Agent CPU/RAM

First inspect `internal_memstats` and host metrics to see whether memory pressure correlates with backlogs. For deeper profiling, Telegraf exposes pprof via `--pprof-addr` (disabled by default):

```powershell
telegraf --config .\\telegraf.conf --pprof-addr localhost:6060
```

Access `http://localhost:6060/debug/pprof/` only from authorized hosts; bind to loopback during local diagnostics and disable when finished. Capture short heap or CPU profiles to identify heavy plugins/processors. Never expose pprof publicly on production networks.

## 9. Runbook: Step-by-Step Diagnosis

When dashboards show missing data, follow these steps in order. Each step confirms or rules out one layer; avoid changing multiple settings at once or you will lose track of the root cause.

### Step 1 — Confirm Which Agent and Config Are Running

1. Verify the Telegraf process/service is up and loading the intended config file.
2. Confirm Telegraf version and loaded plugins in startup logs.
3. Verify the service account has permissions to read configs/certs, access sockets/networks, and write buffer directories.
4. On Windows services, check Windows Event Log for startup errors; on Linux systemd, check journal.

If the agent is down or plugins failed to load, there is no reason to debug InfluxDB queries yet.

### Step 2 — Isolate Input and Parser

Run `telegraf --config .\\telegraf.conf --test`. Compare printed metrics against source payloads:

- Is the measurement name correct?
- Which tags are present, and which are missing?
- Do fields have the expected numeric/boolean/string types?
- Do timestamps match source time, format, precision, and UTC/local timezone?
- Are there parser errors, missing fields, or filtered metrics?

For service inputs, add a long enough `--test-wait` and emit a test message. Seeing nothing in test mode does not prove production inputs are broken; some service inputs emit only on active pushes.

### Step 3 — Run One Full Pass and Inspect Output

Run `telegraf --config .\\telegraf.conf --once` in lab or an approved maintenance window. This **executes real writes** to configured outputs. Check:

- Did the output plugin start cleanly?
- Did it connect successfully?
- Were there serialization errors or unexpected HTTP responses?
- Did `internal_write.write_errors`, `metrics_rejected`, or `buffer_size` change?
- Does a temporary file output show valid serialized payloads?

Never run `--once` casually on production configs with side effects; know that it performs real reads and writes.

### Step 4 — Classify Output Errors

| Log / HTTP Response | Check Next |
| --- | --- |
| `context deadline exceeded` / client timeout | DNS, proxy, firewall, TLS, latency, overloaded server |
| `no such host` | DNS resolver, hostname, container network, search domains |
| `connection refused` | Server not listening, wrong port, service down, firewall |
| `x509` / TLS handshake | CA chain, hostname, certificate validity, system clock |
| `401` / `403` | Token, secret, write scope/permissions, auth headers |
| `404` | Wrong API URL/path, database/bucket, organization, or endpoint |
| `400` / `422` | Line protocol, schema, field types, measurement/table name, limits |
| `413` | Shrink batches; check request size limits |
| `429` / `503` | Throttling / WAL buffer / availability; honor `Retry-After`, slow down |

Exact codes depend on the InfluxDB product and endpoint. Never retry token, URL, schema, or serializer errors forever; fix the root cause and re-test a small batch.

### Step 5 — Check Buffers and Whether Data Dropped

- Compare `internal_write.buffer_size` against `buffer_limit` (memory buffer).
- Inspect deltas for `metrics_dropped`, `metrics_rejected`, and `write_errors`.
- For disk buffers, check `buffer_directory` size, free disk space, and growth rate; never treat `buffer_limit` as a disk quota.
- If buffers overflowed, determine when drops started and what range was lost; never simply restart the agent and assume the problem vanished.
- Once the server recovers, watch backlog drain speed and confirm output catches up with fresh input.

### Step 6 — Verify at the Destination

After Telegraf reports write success:

1. Check the exact database/bucket and measurement/table.
2. Check that the query time range covers the data timestamps.
3. Check retention, schema, tag/field filters, and field names.
4. Query one specific device over a narrow window and a few fields.
5. Cross-check source sequence/heartbeats when end-to-end continuity proof is required.

Output success confirms only that the write endpoint accepted data per its contract; dashboards can still appear empty due to bad queries or misaligned time ranges.

## 10. Lab: Controlled Fault Injection and Signal Observation

This lab runs in a test environment—never inject faults against production agents or InfluxDB. You need Telegraf v1, a dedicated config file, command execution rights, and a test output destination (InfluxDB 3 Core or file).

### 10.1. Sample Input and Self-Metrics Config

Create a lab config with a file JSON input and the `internal` plugin:

```toml
[agent]
  interval = "5s"
  flush_interval = "5s"
  debug = true

[[inputs.file]]
  files = ["./samples/sensor.json"]
  data_format = "json"
  tag_keys = ["device_id"]

[[inputs.internal]]
  collect_memstats = true
  per_instance = true

[[outputs.file]]
  files = ["stdout"]
  data_format = "influx"
```

`samples/sensor.json` should hold a flat JSON object, e.g.:

```json
{
  "device_id": "pump07",
  "temperature_c": 38.4,
  "pressure_bar": 2.1
}
```

This lab snippet tests the parse/serialize path. For nested JSON or arrays, pick the right parser (`json_v2` or `xpath_json`) and define mappings explicitly; never assume the flat JSON parser flattens arbitrary structures.

By default, the flat JSON parser converts **numeric values** into fields while ignoring strings and booleans unless declared as tags via `tag_keys` or kept as fields via `json_string_fields`. Here `device_id` becomes a tag via `tag_keys`; omitting it still creates a metric without the expected device tag. `inputs.file` reads the entire file on every interval; to process only newly appended lines, consider `inputs.tail`.

### 10.2. Testing the Parser

Run:

```powershell
telegraf --config .\\telegraf-lab.conf --test
```

Record measurement, tags, fields, and timestamp. Then temporarily break the JSON file—for example, remove a brace or alter structure. Re-run `--test`, inspect parser logs, and compare output metrics. Restore the valid file afterward.

### 10.3. Testing Output

With `outputs.file` configured, run:

```powershell
telegraf --config .\\telegraf-lab.conf --once
```

Inspect printed line protocol. If adding a lab InfluxDB output, compare:

- File output succeeds, InfluxDB output fails: investigate URL, auth, TLS, schema, and HTTP response.
- Both file output and InfluxDB output emit zero metrics: return to input/parser/filter.
- File output prints metrics yet InfluxDB queries return empty: inspect database/bucket, timestamps, retention, and queries.

### 10.4. Testing Buffer Pressure Without Losing Production Data

In lab, point output to a temporary test endpoint with no server listening, let the agent run briefly, and watch `internal_write`/logs. With a small memory buffer limit, `buffer_size` climbs and `metrics_dropped` increments once full. Never run this test on live data: filling a buffer intentionally evicts older metrics.

Next, bring the test endpoint up and watch the output drain buffered backlog. Repeat using a disk buffer on a lab volume; stop and restart Telegraf to verify queued WAL entries still flush. Monitor free space on that volume.

### 10.5. Observation Log Table

| Experiment | Expected Log / Metric | Key Conclusion |
| --- | --- | --- |
| Valid JSON | Input creates metrics; `metrics_gathered` rises | Parser works |
| Malformed JSON | Parse error in input log; matching metric missing | Raw payloads must be preserved for fix/replay |
| Unreachable output endpoint | `write_errors` rises; buffer accumulates | Output cannot deliver |
| Memory buffer reaches limit | `buffer_size` hits `buffer_limit`; `metrics_dropped` rises | Oldest metrics evicted |
| Disk buffer accumulates backlog | WAL directory grows; backlog survives restart | Disk buffer persists across restarts, requires capacity monitoring |
| Output recovers | Buffer shrinks; `metrics_written` climbs | Destination is draining backlog |

## 11. Designing Alerts and Operations

Never rely on a single `write_errors > 0` alert. Combine **error rates, backlog depth, dropped data, silence duration, and process health**.

| Signal | Alert Condition | Response |
| --- | --- | --- |
| Input `gather_errors` / `gather_timeouts` | Rising steadily across multiple cycles | Inspect source, parser, timeouts, and plugin networking |
| Output `write_errors` / `metrics_rejected` | Rising steadily or breaching threshold | Check HTTP responses, tokens, schemas, and serializers |
| Memory `buffer_size / buffer_limit` | Exceeds warning threshold (e.g., 70–80%) and keeps climbing | Check input/output rates, destination health, and batching |
| `metrics_dropped` | Delta greater than 0 | Pinpoint exact outage window and lost metric count |
| Disk buffer directory | Abnormal growth rate or low free space | Expand disk, restore output, apply upstream backpressure |
| Agent heartbeat | Missing for >2–3 expected cycles | Check service/process, host, network, and heartbeat path |
| `gather_time_ns` / `write_time_ns` | p95/p99 elevated above baseline | Inspect slow plugins, DNS/TLS, batches, and server latency |

Thresholds like 70–80% or 2–3 cycles are **initial examples**; calibrate them to data rates, send intervals, outage budgets, and SLAs. For disk buffers, do not divide `buffer_size / buffer_limit` if `buffer_limit` does not govern disk sizing; track volume capacity and backlog age with appropriate metrics.

### 11.1. Runbook When Buffers Near Full

1. Identify which exact output has a growing buffer rather than looking only at agent totals.
2. Read the latest output error to separate unreachable destination, schema rejection, auth failure, and throttling.
3. Check incoming input rate, output latency, batch size, and concurrent requests.
4. Restore the destination or throttle upstream sources; apply backpressure if supported.
5. Verify sufficient RAM/disk remains for backlog; check free space on disk buffers.
6. After destination recovery, watch buffer drain and drop counters; reconcile outage boundary timestamps.
7. If drops occurred, record lost time span and volume, notify downstream consumers, and reconcile against source sequences/queues.

### 11.2. When Do You Need Telegraf Controller or External Monitoring?

A single Telegraf host can write `internal_*` to InfluxDB. A fleet of hundreds or thousands of agents needs to know which agents **stopped reporting**, even when their primary output fails. Starting in **Telegraf 1.37+**, the heartbeat output plugin can ship agent status to Telegraf Controller; Controller surfaces agent status, error counts, and plugin stats, with health evaluable via CEL expressions. External monitoring platforms can also cover heartbeat/process checks if already deployed.

Fleet observability should separate three questions:

- **Process health:** is the service/agent still running?
- **Collection health:** are inputs still receiving and parsing data?
- **Delivery health:** are outputs writing cleanly, or are buffers backing up or dropping?

A running agent does not prove collection is healthy; gathered metrics do not prove outputs saved them; error-free outputs do not prove dashboards query the right window.

## 12. Official Documentation for Verification

1. [Monitor Telegraf](https://docs.influxdata.com/telegraf/v1/administer/monitor/): self-metrics, `internal` plugin, logs, and Telegraf Controller.
2. [Telegraf Internal Input Plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/): fields of `internal_agent`, `internal_gather`, `internal_write`, and `internal_memstats`.
3. [Troubleshoot Telegraf](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): `--test`, `--once`, file output, debug logs, and common errors.
4. [Parse incoming data](https://docs.influxdata.com/telegraf/v1/configure_plugins/input_plugins/parse-data/): choosing parsers, JSON parser, tags/fields, and timestamps.
5. [JSON input data format](https://docs.influxdata.com/telegraf/v1/data_formats/input/json/): flat JSON parser behavior, numeric/string/bool fields, and tag mapping.
6. [The Telegraf data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/): input → processor → aggregator → output buffer → output, batching, and buffering.
7. [Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): output buffers, next-flush retries, and full-buffer behavior.
8. [Telegraf configuration](https://docs.influxdata.com/telegraf/v1/configuration/): agent settings, memory/disk buffers, and plugin config.
9. [Telegraf release notes](https://docs.influxdata.com/telegraf/v1/release-notes/): version changes, including disk-backed buffers marked experimental.
10. [Telegraf Heartbeat output plugin](https://docs.influxdata.com/telegraf/v1/output-plugins/heartbeat/): sending agent metrics and status via CEL.
11. [Telegraf Controller](https://docs.influxdata.com/telegraf/controller/): managing and monitoring agents at fleet scale.

**Remember:** To locate where data is being lost, trace **source → parser/input → pipeline → output buffer → serializer/output → InfluxDB**. `internal_gather` reveals collection, `internal_write` reveals delivery and buffering, `metrics_dropped` confirms evicted metrics, and logs explain why. Combine `--test`/`--once`, self-metrics, independent heartbeats, and destination verification to pinpoint faults before editing configs.
