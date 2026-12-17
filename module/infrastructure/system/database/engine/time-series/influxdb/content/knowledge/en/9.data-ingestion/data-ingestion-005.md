# Rate Control, Buffering, and Backpressure

## Objective: keeping the write path stable when load rises or the target slows down

A monitoring system may collect CPU every 10 seconds, sensor temperatures every minute, and device events as they occur. Under normal operation, data flows steadily to InfluxDB. However, if thousands of agents flush simultaneously, the network slows down, the server is persisting data, or the API temporarily rejects writes, **the incoming data rate** can exceed **the rate the target processes writes**. Queues grow, latency lengthens, and eventually data may be dropped.

In the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, this lesson focuses on three operational mechanisms:

1. **Send rate (write rate):** regulating collection frequency, batch size, flush timing, and concurrent requests.
2. **Buffering:** holding metrics awaiting successful writes, sizing capacity, and choosing RAM versus disk buffers.
3. **Backpressure:** reacting when the server/network cannot keep up, honoring HTTP status codes, performing controlled retries, and throttling at the source when necessary.

Telegraf serves as the primary example because it provides inputs, processors, aggregators, outputs, and built-in buffering. The same principles apply to SDKs, custom Line Protocol writers, and message queues. This lesson does not cover schema design, retention setup, querying, or Docker installation in detail; they appear only as context for the write path.

After this lesson, you can calculate outage survival time, choose suitable batch/flush values, spot approaching buffer saturation, handle HTTP 400/413/429/503 responses, and distinguish **Telegraf's buffer** from **InfluxDB's write buffer/WAL**.

## 1. Viewing the write path as a queuing system

```mermaid
flowchart LR
    A["Data sources<br/>CPU / sensors / events"] --> B["Telegraf inputs"]
    B --> C["Processors / aggregators<br/>filter, normalize, aggregate"]
    C --> D["Output buffer<br/>RAM or disk WAL"]
    D --> E["Batch + serialize<br/>Line Protocol / gzip"]
    E --> F["HTTP write API"]
    F --> G["InfluxDB write path<br/>validate / WAL / persist"]
    G --> H["HTTP response"]
    H -->|"204 / accepted"| I["Remove metrics from buffer"]
    H -->|"429 / 503 / timeout"| J["Retain and retry under control"]
    H -->|"400 / invalid point"| K["Analyze error / fix or quarantine"]
    J --> D
```

Each layer uses different measurement units:

| Layer | Quantity to track | Meaning |
|---|---|---|
| Input | metrics/second or messages/second | Rate at which sources generate data |
| Telegraf output buffer | pending metrics | Volume of local backlog |
| Batch | metrics/request and bytes/request | Volume sent per HTTP request |
| HTTP | requests/second, latency, status codes | Endpoint responsiveness |
| InfluxDB 3 WAL buffer | write requests awaiting WAL flush | Server-side pressure, not point count |
| Storage/persistence | WAL flush, snapshots, write duration | Speed of completing storage persistence |

**Do not mix up units.** Telegraf's `metric_batch_size` counts **Telegraf metrics**; InfluxDB 3 Core batch guidance measures **Line Protocol lines or bytes**; InfluxDB 3's `wal-max-buffered-writes` measures **write requests awaiting WAL flush**. A single request can contain many points, so these three numbers are not interchangeable.

### 1.1. Producer rate and consumer rate

Notation:

- `λ` (lambda): incoming metric rate, in metrics/second.
- `μ` (mu): successful write processing rate at the target, in the same units.
- `Q`: metrics currently queued in the buffer.
- `B`: maximum buffer capacity, in metrics.

When `λ ≤ μ` over a sustained period, the system drains all data and queues remain stable. When `λ > μ`, the backlog grows roughly according to:

\[
\Delta Q = (\lambda - \mu) \times t
\]

If the server stops accepting writes completely (`μ = 0`), the buffer grows at `λ × t`. A finite buffer only **buys time** for recovery; it never stabilizes a chronically overloaded workload.

### 1.2. Example capacity calculation

Suppose a Telegraf agent collects an average of **800 metrics/second**. You want to tolerate a **60-second** disconnect without overflowing the buffer:

\[
B_{\min} = 800 \times 60 = 48\,000\ \text{metrics}
\]

Pick an illustrative `metric_buffer_limit = 60,000` to allow headroom for load fluctuations. If the system has multiple outputs, **each output has its own buffer**, so calculate capacity and RAM/disk for each output separately.

After connectivity recovers, suppose InfluxDB sustainably ingests `1,200 metrics/second` while the source continues emitting `800 metrics/second`. The backlog drain rate is:

\[
\mu-\lambda = 1\,200 - 800 = 400\ \text{metrics/second}
\]

A backlog of 48,000 metrics takes roughly:

\[
T_{\text{drain}} = \frac{48\,000}{400} = 120\ \text{seconds}
\]

If upon recovery the target can only process exactly 800 metrics/second, the buffer **cannot drain its backlog** because full capacity is spent keeping up with fresh data. Clearing the backlog requires temporarily increasing write capacity, reducing source rate, or explicitly offloading stale data.

## 2. Batching, flush interval, and jitter

Telegraf holds metrics in each output's buffer. It sends up to `metric_batch_size` metrics per batch when `flush_interval` expires, **or earlier once a batch is full**. These settings directly govern request rate, latency, and payload size.

| Option | Controls | Excessive increase may cause |
|---|---|---|
| `metric_batch_size` | Max metrics per write | Large payloads, long retry delays, requests exceeding server/proxy limits |
| `flush_interval` | Max time between flushes | Too frequent adds request overhead; too sparse increases latency |
| `flush_jitter` | Randomizes flush timing | Too large causes uneven delivery timing |
| `metric_buffer_limit` | Max unsent metrics held per output | High RAM usage for memory buffers; full buffers drop data |

### 2.1. How batching affects request rate

Suppose the source emits `800 metrics/second`, with `metric_batch_size = 4,000` and `flush_interval = 5s`:

- After ~5 seconds, the source produces ~4,000 metrics.
- Telegraf can flush a full batch before the next flush deadline.
- If traffic drops, partial batches are still sent when `flush_interval` arrives.
- If a batch fills early, Telegraf flushes immediately without waiting out the interval.

With full 4,000-metric batches, 800 metrics/second yields roughly one request every 5 seconds. This is an estimate; actual bytes still depend on field count, tag count, string lengths, and encoding.

### 2.2. Choosing batch size by InfluxDB product

No single batch size is optimal across all generations:

| Product / docs | Published recommendation | How to apply |
|---|---|---|
| **InfluxDB 3 Core** | Around **10,000 Line Protocol lines or 10 MB**, stopping whichever is hit first | Measure both line count and bytes; stay under HTTP proxy limits |
| **InfluxDB 1 OSS** | Write docs recommend ~**5,000–10,000 points** per batch | Use as a starting baseline for v1, then benchmark on real hardware |
| **InfluxDB 2 OSS/Cloud** | Depends on server, Cloud quotas, payload, and client | Ramp up gradually; monitor 413, 429, latency, and throughput |

Telegraf converts each metric into a corresponding Line Protocol representation by default, yet byte sizes vary greatly. A metric with many long string tags/fields takes far more bytes than one with a few numbers. Thus, **never size batches solely by metric count**; verify representative payload sizes against endpoint/proxy limits.

### 2.3. Jitter prevents many agents from flushing at once

If 500 hosts collect on exact round-second boundaries and flush simultaneously, InfluxDB receives a sharp burst even if the per-minute average is moderate. `flush_jitter` staggers output flushes per agent; `collection_jitter` staggers input collection times.

Example:

```toml
[agent]
  interval = "10s"
  collection_jitter = "2s"
  flush_interval = "5s"
  flush_jitter = "2s"
```

These values are **illustrative starting points**, not mandatory settings. When choosing jitter, factor in dashboard/alert latency budgets so jitter does not push data past aggregation windows.

## 3. Configuring Telegraf to regulate writes

The example below targets **InfluxDB 3 Core/Enterprise** using Telegraf v1 and the `outputs.influxdb_v3` plugin. Database `lab_metrics` is already created, and the token comes from a secret store or environment variable.

```toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  flush_jitter = "1s"
  metric_batch_size = 5000
  metric_buffer_limit = 50000
  # memory is default; disk is explained in section 4.
  buffer_strategy = "memory"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[inputs.mem]]

[[outputs.influxdb_v3]]
  urls = ["http://127.0.0.1:8181"]
  token = "${INFLUXDB3_TOKEN}"
  database = "lab_metrics"
```

Explanation:

- CPU and memory inputs collect periodically; the v3 output receives metrics via its dedicated buffer.
- `metric_batch_size = 5000` caps metrics per output write.
- `flush_interval = 5s` caps time between flushes; full batches may flush sooner.
- `metric_buffer_limit = 50000` sets an illustrative buffer capacity; at 800 metrics/second, it covers roughly 62.5 seconds of inability to send.
- `buffer_strategy = "memory"` holds metrics in RAM. When full, Telegraf drops the oldest metrics to accept new ones.

**Do not blindly copy these numbers into production.** Measure real load, output count, metric size, RAM, outage tolerance, and latency budgets before finalizing.

### 3.1. Shed load before expanding buffers

When the target falls behind, audit what truly needs storing:

- Raise `interval` on less critical inputs (e.g., CPU from 1s to 10s) to cut sample volume.
- Use `namepass`/`namedrop`, `tagpass`/`tagdrop`, or `fieldinclude`/`fieldexclude` to filter unnecessary metrics.
- Use aggregators when business needs only mean/min/max over windows; verify whether raw samples may be discarded.
- Avoid collecting duplicate copies of the same metric across inputs or agents without reason.
- Enable gzip when payloads have repetitive text; benchmark compression/decompression CPU and bandwidth afterward.

Reducing load at the source usually beats enlarging buffers indefinitely, because buffers only postpone dealing with the backlog.

## 4. Choosing a RAM buffer or a disk buffer

Each Telegraf output maintains an **independent buffer** for metrics awaiting successful writes. When an endpoint is unreachable, Telegraf retains batches and retries on subsequent flushes. Buffering behavior depends on `buffer_strategy` under `[agent]`.

| Strategy | Mechanism | Advantages | Limitations / risks |
|---|---|---|---|
| `memory` (default) | Keeps metrics in RAM | Simple, fast, minimal filesystem dependencies | Pending metrics vanish if Telegraf stops/crashes; full buffers drop oldest metrics |
| `disk` | Each output writes buffers to a write-ahead log inside `buffer_directory` | Recovers pending metrics across Telegraf restarts | Documented as **experimental**; does not auto-cap disk usage |

### 4.1. Enabling the disk buffer

In the `[agent]` section, replace the RAM strategy with:

```toml
[agent]
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"
```

`buffer_directory` must live on a **persistent filesystem**, writable by the Telegraf service user, with adequate capacity. Each output creates its own subdirectory. Upon restart, Telegraf sends older entries from the disk buffer before moving to new metrics.

**Disk buffers are not infinite storage.** Telegraf documentation notes disk usage is uncapped; if the server stays down long enough, data keeps writing to disk until the filesystem fills up. Enforce quotas/limits at the filesystem or volume layer, monitor free space, and alert early. Never place the buffer on temporary directories wiped on reboot or container recreation.

With disk-backed buffers, stats such as `buffer_limit` no longer represent a RAM cap; `buffer_fullness` can exceed 100%. Monitor **filesystem capacity**, `buffer_size`, disk write errors, and post-recovery drain rate.

### 4.2. Buffering does not equal end-to-end delivery guarantees

With polling inputs like CPU/RAM, Telegraf samples periodically. If the buffer fills and older metrics are dropped, the source normally cannot replay those lost samples.

With queue sources like MQTT/Kafka/AMQP, **tracking metrics** hold source acknowledgments until metrics are delivered to outputs. If Telegraf or the host stops mid-flight, unacknowledged messages can be redelivered by the queue. However:

- Acknowledgment tracking applies only to **internal plugins** per Telegraf docs; external plugins may ACK regardless of output outcome.
- Tracking metrics do not create an end-to-end exactly-once guarantee across queue, Telegraf, network, and InfluxDB.
- On retry, the same event may be redelivered; applications need appropriate identifiers/idempotency and must verify duplicate-write behavior per InfluxDB generation.

If events must never be lost, use a durable queue with proper retention/ACKs, configure tracking metrics on supported inputs, and test restart recovery end-to-end. Never rely solely on a Telegraf RAM buffer.

## 5. Understanding backpressure from InfluxDB responses

When the server receives a write, it may accept the whole batch, reject part of it, or temporarily stop accepting writes. **HTTP status codes and response bodies dictate the next step**; never retry all errors identically.

### 5.1. Common responses

| HTTP status | Common meaning | Sender action |
|---|---|---|
| `204 No Content` | Entire batch ingested by InfluxDB 3 Core | Mark batch succeeded and free buffer entries |
| `400 Bad Request` | Part or all points rejected (Line Protocol, field type, timestamp/retention...) | Read response body, identify failing lines; fix or quarantine bad data, never retry unchanged batch |
| `401 Unauthorized` / `403 Forbidden` | Missing/invalid token or insufficient permissions | Fix credentials/permissions; continuous retries accomplish nothing |
| `404 Not Found` | Database/organization/bucket/endpoint missing or misnamed | Fix write target; do not retry blindly |
| `413 Request Entity Too Large` | Payload exceeds server/proxy request limit | Reduce lines/bytes per batch or split batch |
| `429 Too Many Requests` | Rate quota or buffer limit hit; meaning varies by product | Honor `Retry-After` if present; on Core 3.12+ WAL buffer full, pause briefly and retry with backoff |
| `503 Service Unavailable` | Server temporarily unable to accept writes | Honor `Retry-After`, reduce concurrency/rate, and retry with backoff |
| Timeout / connection drop | No response received; unknown whether server ingested batch | Do not accelerate retries; verify idempotency, check logs, and query to reconcile |

**Specifically for InfluxDB 3 Core:** the write API is synchronous; `204` confirms the batch was ingested, whereas `400` may indicate **part of the batch was written and is already queryable**. The response body details rejected points (up to 100 detailed points). Thus, never assume `400` means nothing was stored.

### 5.2. `429` does not share the same cause across all products

- **InfluxDB 3 Core 3.12+** enforces `--wal-max-buffered-writes`. When write requests waiting for WAL flush hit the cap, Core returns `429` stating the buffer is full and requesting a retry after a short pause. This limits **request count**, not point count or Telegraf metric count.
- **InfluxDB Cloud (TSM)** and **Cloud Serverless** enforce their own quotas/rate limits; `429` often accompanies a `Retry-After` header indicating wait seconds.
- Do not apply a Cloud status-code interpretation universally to OSS/Enterprise, or vice versa. Read docs for the exact endpoint/product and inspect actual response bodies.

### 5.3. Retries with backoff and jitter

For transient errors, senders should wait before retrying. A common strategy is exponential backoff with jitter:

\[
d_n = \operatorname{random}(0,\ \min(d_{\max}, d_0 \times 2^n))
\]

where `d_0` is the initial wait, `n` is the retry attempt, and `d_max` is the ceiling. If the server sends `Retry-After`, prioritize the server-requested delay (optionally adding small positive jitter afterward if policy permits).

Operational rules:

1. **Never retry `401/403/404`** like network faults; fix tokens or endpoints.
2. On **`413`**, shrink batch bytes before retrying.
3. On **`400`**, parse rejected-point details; resend only repaired data or the unaccepted subset.
4. On **`429/503`**, reduce request rate/concurrency, honor `Retry-After`, or wait briefly with backoff.
5. On timeouts, retain request state and use stable timestamps/identities to reconcile; never assume failure just because the client lost the response.
6. Set retry limits and quarantine/dead-letter policies for unwriteable data; never let one permanently broken batch block the entire backlog.

### 5.4. Why retrying an entire batch can corrupt data

If a client sends a 1,000-line batch and the server returns a partial write error, some lines were already saved. If the client resends all 1,000 lines without reading the response:

- Valid data gets re-sent.
- Points sharing an identity (measurement/table, tag set, timestamp) follow engine-specific duplicate behavior.
- Events with server-assigned or retry-regenerated timestamps may appear as brand-new points.
- Conflicting fields in InfluxDB 3 Core must never be assumed to obey "last write wins".

For event streams, keep source event timestamps/IDs stable and deduplicate per data contract. For periodic gauge metrics, retrying identical points may carry less risk, yet you must still know your server's duplicate-write semantics.

## 6. Distinguishing Telegraf's buffer from InfluxDB 3's buffer/WAL

Both sides use the word "buffer", yet they store different things:

| Aspect | Telegraf output buffer | InfluxDB 3 WAL/write buffer |
|---|---|---|
| Where does it live? | Agent/collector | InfluxDB server |
| Primary unit | Metrics awaiting successful write | Write requests awaiting WAL flush |
| Purpose | Survive disconnects or client-side write failures | Coordinate server ingestion and durable writes |
| When full | Memory buffer drops oldest metrics; disk buffer can exhaust filesystem | InfluxDB 3.12+ rejects new writes with HTTP 429 once limit is hit |
| Observability | `internal_write.buffer_size`, `metrics_dropped`, Telegraf logs | HTTP 429, WAL/write buffer logs, and server flags |
| Tuning | `metric_batch_size`, `metric_buffer_limit`, `flush_interval`, `buffer_strategy` | `--wal-max-buffered-writes`, `--wal-flush-interval`, and disk/memory capacity |

In InfluxDB 3 Core, current documentation notes:

- `--wal-max-buffered-writes` defaults to **100,000 write requests**.
- This limit is **enforced starting in v3.12**; when the buffer hits the cap, new writes are rejected with `429` until flushes free space.
- Prior to v3.11 the flag was `--wal-max-write-buffer-size`; from 3.11 onward the new name is `--wal-max-buffered-writes`, with the old name kept as a deprecated alias.
- `--wal-flush-interval` defaults to `1s`; docs suggest `100ms` for local disks, though changes should rest on storage device characteristics and real measurements.

**Do not raise WAL limits just to mask producers sending faster than the server can persist.** A larger buffer queues more pending requests without raising sustainable persistence capacity. If disk or CPU is the bottleneck, shed load, scale infrastructure, or distribute ingestion properly.

## 7. Reducing bursts and improving transfer efficiency

### 7.1. Gzip shrinks transmitted bytes, not metric counts

Gzip compression shrinks payloads and bandwidth, especially when Line Protocol repeats many field/tag names. InfluxDB 3 Core recommends gzip; Telegraf docs note `outputs.influxdb_v3` compresses request bodies with gzip by default. If using `outputs.influxdb_v2` via the compatibility API, you can set:

```toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8181"]
  token = "${INFLUXDB_TOKEN}"
  organization = "ignored"
  bucket = "lab_metrics"
  content_encoding = "gzip"
```

Measure both agent and server CPU before and after enabling compression. Gzip shrinks wire bytes without reducing point processing work, and it does not replace batching.

### 7.2. Splitting batches by bytes when data is uneven

Two 5,000-metric batches can differ hugely in size: a CPU batch holds numbers and short tags, while an event batch embeds long JSON/strings. Counting metrics alone lets the second batch exceed HTTP/proxy limits.

When building custom clients:

- Enforce both a **point count limit** and a **byte limit** per request.
- Flush whichever limit hits first.
- Never split mid-line in Line Protocol; keep each point intact on its own line.
- Use gzip when beneficial, while bounding compressed/uncompressed payload sizes per endpoint constraints.

### 7.3. Separating outputs by data priority

Not all metrics share the same loss tolerance:

| Data type | Handling under high load |
|---|---|
| Periodic CPU/RAM | Increase intervals, filter less vital fields/hosts, or lower frequency |
| Sensor temperatures | Maintain cadence needed for safety/operations; consider disk buffers and overflow alerts |
| Error/transaction events | Prioritize durable queues, proper tracking/ACKs, and dead-letter queues for bad messages |
| Debug/verbose logs | Apply sampling, filter log levels, or route to a dedicated log store |

Telegraf supports multiple outputs with independent filters. Route critical event streams to a separate output/queue from periodic metrics so one heavy payload stream cannot stall everything else.

## 8. Monitoring buffers and detecting backpressure before data loss

### 8.1. Collecting Telegraf self-metrics

Add the internal input to your configuration:

```toml
[[inputs.internal]]
  collect_memstats = true
  per_instance = true
```

Key measurements:

| Measurement | Field | How to read |
|---|---|---|
| `internal_agent` | `metrics_gathered` | Total metrics collected by inputs |
| `internal_agent` | `metrics_written` | Total metrics successfully written by outputs |
| `internal_agent` | `metrics_dropped` | Total metrics dropped from buffers |
| `internal_agent` | `metrics_rejected` | Metrics rejected by endpoints |
| `internal_agent` | `write_errors` | Count of output write errors |
| `internal_write` | `buffer_size` | Metrics currently queued in output buffer |
| `internal_write` | `buffer_limit` | Configured buffer capacity (not enforced as a RAM cap on disk buffers) |
| `internal_write` | `metrics_added` / `metrics_written` | Ingest rate into output vs. written rate |
| `internal_write` | `metrics_dropped` / `metrics_rejected` | Signals of lost or rejected data |
| `internal_write` | `write_time_ns` | Time spent executing writes |

`metrics_written`, `metrics_dropped`, and `write_errors` are cumulative counters; compute **rates/deltas over time** rather than viewing raw totals alone. `buffer_size` is a gauge of current state. With disk buffers, also monitor filesystem usage because buffers are not capped by `metric_buffer_limit`.

### 8.2. Alert signals to establish

- `buffer_size / buffer_limit` climbing steadily toward saturation.
- `metrics_dropped` increasing over short intervals.
- `metrics_rejected` or `write_errors` spiking abnormally.
- `write_time_ns` rising while throughput falls.
- `buffer_directory` size growing rapidly or free disk space dropping low.
- Repeated HTTP 429/503 responses; prolonged `Retry-After` delays or rising retries.

Buffer alerts should not trigger only at 100%. Start with an early warning threshold like **70–80%** in lab tests and tune it against variance and incident response time. That is a suggested operational threshold, not a Telegraf default.

## 9. Controlled tuning workflow

Change one thing at a time so you know what helped:

1. **Measure baseline:** record input metrics/s, output metrics/s, bytes/request, p50/p95 write latency, `buffer_size`, write errors, and CPU/RAM/disk.
2. **Identify bottleneck:** isolate agent CPU, network/proxy, server CPU/RAM, WAL/disk, or Cloud quotas.
3. **Tune batching:** incrementally raise `metric_batch_size` while tracking request rate, payload bytes, 413s, and latency; stay within endpoint limits.
4. **Tune flush:** align `flush_interval` with latency budgets; add `flush_jitter` across fleets.
5. **Size buffers:** calculate from input rate and target outage duration; verify RAM/disk bytes, not just metric counts.
6. **Choose memory vs. disk:** memory where bounded sample loss is tolerable; disk where restart/outage resilience matters, paired with filesystem quotas and monitoring.
7. **Regulate sources:** raise intervals, add jitter, filter, aggregate, or split priority streams.
8. **Inject controlled faults in lab:** stop InfluxDB briefly, watch buffers climb, restart the server, measure backlog drain time, and verify zero unexpected drops.
9. **Validate post-change:** compare throughput and latency under identical load; keep changes only when metrics stabilize.

**Never change batch size, buffer limit, flush interval, and WAL limits simultaneously.** Changing everything at once hides which adjustment caused improvement or regression.

## 10. Practice: simulating a slow server and recovery

### Scenario

A Telegraf agent emits `800 metrics/second`. Lab settings use `metric_batch_size = 4,000`, `flush_interval = 5s`, and `metric_buffer_limit = 60,000`. InfluxDB pauses writes for 60 seconds, then recovers and processes `1,200 metrics/second`.

### Questions

1. How many metrics accumulate in the buffer during the 60-second disconnect?
2. Is a 60,000 buffer enough to hold this outage?
3. Upon recovery, what is the backlog drain rate?
4. Roughly how long does it take to drain the backlog while the source keeps sending?
5. If the server returns `429` due to a full WAL buffer on InfluxDB 3 Core 3.12+, what should the sender do?

### Solutions

1. `800 × 60 = 48,000 metrics`.
2. Yes, a 60,000 buffer suffices here, leaving ~12,000 metrics of headroom. Real deployments must also account for bursts and other outputs.
3. Drain rate is `1,200 − 800 = 400 metrics/second`.
4. `48,000 / 400 = 120 seconds`.
5. Pause briefly per server guidance, retry with backoff/jitter, reduce concurrency or send rate; never hammer immediately with retries and never expand batches/concurrency while the server reports a full buffer.

### Additional check

Suppose `buffer_strategy = "memory"` hits 60,000 and keeps growing. What happens? **Telegraf drops the oldest metrics to make room for new ones**; if Telegraf restarts, metrics sitting in RAM are also lost. If using a disk buffer, what must you monitor? **Filesystem capacity**, because disk buffers do not cap their own usage.

## 11. Quick diagnostic table

| Symptom | Possible cause | Resolution |
|---|---|---|
| `buffer_size` climbs indefinitely | Input rate exceeds output throughput | Find bottleneck, shed source load, scale target, or split streams |
| `metrics_dropped` climbs | Memory buffer full | Size buffer deliberately, use disk if suitable, restore output quickly |
| Many tiny requests, high CPU/network overhead | Batch too small or flush too frequent | Raise batch/flush interval incrementally, measure payload bytes |
| `413 Request Entity Too Large` | Payload too large | Split batches by bytes and line count |
| `429` on Core 3.12+ | WAL write request buffer full | Retry with backoff, lower concurrency/rate, inspect WAL flush/disk |
| `429` on Cloud | Service quota/rate limit | Inspect `Retry-After`, throttle rate to match plan quota |
| `503` | Server temporarily refusing writes | Respect `Retry-After`, keep buffer, and retry |
| `400` on batch with some invalid lines | Partial write / rejected points | Read body, isolate failing lines, fix or quarantine |
| Telegraf exits at startup when InfluxDB is not ready | Default `startup_error_behavior` is `error` | Consider `retry` if plugin should retry on next cycle |
| Disk buffer fills drive | Target not recovering or throughput too low | Enforce quotas/alerts, cap retention window, fix bottleneck |
| Unsure if batch succeeded after timeout | Client missed response | Reconcile data, use stable identities/timestamps, avoid blind replay |

## 12. Operational checklist

- [ ] Measured input rate and output throughput in identical units.
- [ ] `metric_batch_size` aligns with both metric counts and real byte sizes.
- [ ] `flush_interval` satisfies latency requirements; `flush_jitter` spreads out bursts.
- [ ] `metric_buffer_limit` covers expected outages without exceeding RAM budgets.
- [ ] If using disk buffers, `buffer_directory` sits on a persistent volume with quotas and capacity alerts.
- [ ] Enabled `inputs.internal` and dashboards/alerts for `buffer_size`, `metrics_dropped`, `metrics_rejected`, `write_errors`.
- [ ] Handled HTTP 400/413/429/503 individually with backoff and bounded retries.
- [ ] Configured tracking/ACKs on queue inputs when zero message loss is required; aware of internal/external plugin limits.
- [ ] Simulated disconnects and measured recovery/drain times in a lab.
- [ ] Distinguished Telegraf buffers from InfluxDB WAL buffers; avoided raising server limits to hide sustained overload.

## Official reference documents

1. [Telegraf — Write data with output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/) — batching, per-output buffers, retries, drop-oldest behavior, and partial writes.
2. [Telegraf — The data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/) — pipeline, memory/disk buffering, and tracking metrics.
3. [Telegraf — Common plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/) — `metric_batch_size`, `metric_buffer_limit`, `flush_interval`, `flush_jitter`, startup behavior.
4. [Telegraf — Monitor Telegraf](https://docs.influxdata.com/telegraf/v1/administer/monitor/) and [Internal input plugin](https://docs.influxdata.com/telegraf/v1/input-plugins/internal/) — `internal_agent`, `internal_write`, `buffer_size`, and dropped/rejected metrics.
5. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/) — 10,000-line or 10 MB batches, gzip, and timestamp precision.
6. [InfluxDB 3 Core — HTTP write API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/) — choosing v3/v2/v1 endpoints and matching Telegraf output plugins.
7. [InfluxDB 3 Core — Troubleshoot writes](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/) — 204, 400 partial write, 503 `Retry-After`, write latency, and memory.
8. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — `wal-flush-interval` and `wal-max-buffered-writes`.
9. [InfluxDB OSS v2 — Write API](https://docs.influxdata.com/influxdb/v2/api/write/) — 429, quotas, and `Retry-After` for Cloud.
10. [InfluxDB OSS v1 — Write API](https://docs.influxdata.com/influxdb/v1/api/write/) — batch writes and request limits on the v1 branch.

**Remember:** Batching reduces overhead, buffering absorbs finite bursts and disconnects, and backpressure forces senders to match the receiver's true capacity. A stable write path requires **measuring ingress/egress rates, sizing buffers deliberately, monitoring output health, and retrying strictly according to the target InfluxDB version's responses**.
