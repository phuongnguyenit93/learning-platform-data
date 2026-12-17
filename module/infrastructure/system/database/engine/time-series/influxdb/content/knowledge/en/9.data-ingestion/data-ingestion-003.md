# Batching by Point Count, Payload Size, and Flush Interval

> **Chapter:** Data Ingestion  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; understanding tags, fields, timestamps, and InfluxDB generations; collecting with Telegraf, retention, alerting, and operational optimization.

## 1. Why not send each point immediately upon measurement?

A server cluster emits 2,000 metrics per second. If every metric creates a separate HTTP request, the system must handle 2,000 connection handshakes, headers, authentications, scheduling operations, and responses within one second. That fixed overhead can exceed the cost of storing the measurements themselves. **Batching** combines multiple points into a single payload and sends them in one request, reducing network overhead and utilizing write throughput effectively.

However, batching more is not always better. A batch that is too small inflates request count; a batch that is too large increases memory usage, data wait time, retry costs, and the risk of request rejection due to oversized payloads. For real-time metrics, waiting to accumulate 10,000 points can introduce unacceptable latency if the source only emits a few dozen points per second.

Therefore, a well-designed write pipeline typically uses **three independent thresholds**:

1. **Maximum point count** in a batch (count threshold).
2. **Maximum payload size** in bytes (byte threshold).
3. **Maximum wait time** before flushing (time threshold).

A batch is sent when **any threshold is reached first**. This balances throughput, request size, and latency. This lesson covers how to choose these three thresholds, calculate them against ingestion rates, and operate buffers/retries. It does not dive into character-by-character Line Protocol syntax; that belongs to the dedicated Line Protocol lesson.

```mermaid
flowchart TD
    A["Input: metrics / sensors / events"] --> B["Queue / buffer"]
    B --> C{"Threshold reached?"}
    C -->|"N points reached"| D["Flush batch"]
    C -->|"B bytes reached"| D
    C -->|"T seconds elapsed"| D
    C -->|"Not yet"| B
    D --> E["HTTP / client write"]
    E -->|"Success"| F["Acknowledge and free buffer"]
    E -->|"Transient error"| G["Backoff / retry"]
    E -->|"Data error"| H["Isolate or fix failed batch"]
    G --> E
```

## 2. The three batching thresholds and how they interact

### 2.1. Point count threshold

`batch_size` is the maximum number of points/metrics accumulated before sending. In line protocol, each data line represents one point, so InfluxData documentation generally describes batches by **line count**. In Telegraf, `metric_batch_size` counts the **metrics** an output plugin receives to write.

Example of a 5,000-point batch:

```text
point 1
point 2
...
point 5000
---- sent in one request ---->
```

Benefits of a count threshold:

- Reduces request count compared to writing one point at a time.
- Keeps batch size relatively predictable when point lengths vary little.
- Simplifies throughput measurement and configuration comparison.

Limitation: 5,000 small points might be only a few hundred KB, whereas 5,000 points with many tags/fields or long strings can take multiple MB. Thus, **count does not replace a byte threshold**.

### 2.2. Payload size threshold (bytes)

`max_batch_bytes` is the maximum byte size of the serialized payload before sending. It protects client memory and prevents oversized requests. Example:

| Batch | Point count | Average size per point | Approximate payload |
| --- | ---: | ---: | ---: |
| A | 5,000 | 80 B | 400 KB |
| B | 5,000 | 500 B | 2.5 MB |
| C | 5,000 | 2,000 B | 10 MB |

Three batches share the same point count yet exert very different network and memory pressure. Actual length varies by tag count, field count, key names, string values, timestamps, and delimiters. For events with long messages, the byte threshold can be reached **before** the count threshold.

To avoid confusion, specify what you are measuring:

- **Uncompressed payload bytes:** Line Protocol size after serialization, before gzip.
- **Wire bytes:** actual bytes transmitted over the network after compression.

These two numbers differ. The 10 MB threshold recommended for InfluxDB 3 refers to the line protocol batch scale; even when using gzip, monitor both logical payload size and wire bytes rather than expanding batches indefinitely just because the data compresses well.

### 2.3. Time threshold (flush interval)

`flush_interval` is the maximum duration a buffer is held before sending a batch, even if point count or byte limits have not been met. It is especially critical when ingestion is sparse or irregular.

For example, a source sends only 20 points/second, with batch count set to 5,000. If flushing relied solely on count, it would take 250 seconds to trigger one request. With `flush_interval=2s`, the system sends roughly 40 points every two seconds (assuming the payload does not hit the byte threshold earlier).

Flush interval controls **cumulative batching latency**, not server storage latency. After the batch is sent, network transit, server processing, and write acknowledgment still take time. Therefore:

```text
end-to-end latency
  = batch accumulation wait time
  + request transmission time
  + server processing/acknowledgment time
  + queue/retry time (if any)
```

If the system has a 5-second alerting SLA, setting a 10-second flush interval violates the target right at the collector. Define a latency budget for each layer.

## 3. Flush rule: whichever threshold is reached first triggers the send

Suppose a pipeline has three thresholds:

- `N` = maximum number of points;
- `B` = maximum bytes;
- `T` = maximum time from when the batch starts accumulating.

Let:

- `λ` = point arrival rate (points/second);
- `s` = average serialized point size (bytes/point).

When the rate is steady without bursts, the expected time to hit each threshold is:

\[
t_N = \frac{N}{\lambda}, \qquad
t_B = \frac{B}{\lambda s}, \qquad
t_T = T
\]

The batch flushes after approximately:

\[
t_{\text{flush}} \approx \min(t_N, t_B, t_T)
\]

Approximate point count in the batch:

\[
n_{\text{batch}} \approx
\min\left(N,\left\lfloor\frac{B}{s}\right\rfloor,
\lfloor\lambda T\rfloor\right)
\]

This is an estimation model for choosing settings; real traffic has bursts, uneven point sizes, timer jitter, and in-flight requests, so actual measurements will fluctuate.

### Example 1 — Low-volume source, time threshold triggers first

Choose `N=10,000`, `B=10 MB`, `T=2 seconds`, source emitting `λ=800 points/second` with average `s=180 bytes/point`:

| Threshold | Estimated time |
| --- | ---: |
| 10,000 points | 12.5 seconds |
| 10 MB | ~69.4 seconds |
| 2 seconds | **2 seconds** |

Time-triggered flush after about `800 × 2 = 1,600 points`, payload around `288 KB`. The batch is much smaller than 10,000 points, keeping data latency lower.

### Example 2 — High-volume source, point count threshold triggers first

Keep `N=10,000`, `B=10 MB`, `T=2 seconds`, but `λ=8,000 points/second` and `s=100 bytes/point`:

| Threshold | Estimated time |
| --- | ---: |
| 10,000 points | **1.25 seconds** |
| 10 MB | 12.5 seconds |
| 2 seconds | 2 seconds |

The batch reaches 10,000 points before the timer expires, payload around 1 MB. If points were much longer, the byte threshold could become the deciding limit.

### Example 3 — Long points, byte threshold triggers first

With `λ=6,000 points/second`, `s=2,000 bytes/point`, `N=10,000`, `B=10 MB`, `T=2 seconds`:

- Count threshold takes about 1.67 seconds.
- Byte threshold takes about 0.83 seconds.
- Timer takes 2 seconds.

The batch holds only around `10 MB / 2,000 B = 5,000 points` when the byte threshold hits first. This shows why you cannot look solely at line counts to assess request size.

## 4. Choosing batch size by InfluxDB version

InfluxData guidelines recommend different starting points between the TSM generation and InfluxDB 3:

| Write target | Documented batch recommendation | How to interpret |
| --- | --- | --- |
| InfluxDB 1.x OSS / 2.x OSS / Cloud TSM | Around **5,000 lines** | Recommended optimal starting point for TSM workloads |
| InfluxDB 3 Core | **10,000 lines or 10 MB**, whichever comes first | Adjust according to line length and source rate |
| InfluxDB 3 Enterprise / Cloud Dedicated / Clustered | Usually follows **10,000 lines or 10 MB**; verify exact service/version docs | Actual workload and cluster limits still govern |

These are **performance recommendations**, not universal hard limits, nor guarantees that every system achieves peak throughput at those exact figures. CPU, network, column/tag counts, field lengths, compression, concurrent writers, retention, and query load all contribute.

**Do not blindly apply 10,000/10 MB to every API or Cloud service without measuring.** Cloud tiers enforce per-plan quotas and rate limits; the server may return `413 Request Entity Too Large` or `429 Too Many Requests` when limits are exceeded. Read responses and the documentation for your exact service.

### Initial sizing principles

1. Start from the engine recommendation: 5,000 lines for TSM; 10,000 lines or 10 MB for InfluxDB 3.
2. Set flush interval based on latency SLAs and the lowest ingestion rate, not just peak throughput.
3. Measure average and p95 payload sizes; if many points are long, lower point counts per batch to stay within the byte budget.
4. Run incremental load tests; observe throughput, p95/p99 write latency, CPU, network, buffer backlog, 413/429 responses, and write errors.
5. Pick a stable configuration with headroom; never tune up to 100% CPU/network because a small burst will cause queues to grow continuously.

## 5. Balancing throughput, latency, and resources

| Increasing batching parameter | Benefits | Costs / risks |
|---|---|---|
| More points/request | Reduces HTTP requests and fixed overhead | Consumes memory, serialization time, and delays first point |
| Larger payload | Better when network/HTTP overhead is the bottleneck | Risks 413 errors, longer retries, one batch failure affects more points |
| Longer flush interval | Easier to achieve large batches, lower requests/sec | Increases data latency and age in buffer |
| Shorter flush interval | Data reaches server faster during low traffic | Many small batches, higher request rate and overhead |
| More concurrent batches | Can mask network latency and raise throughput | Easy to overload server, increases in-flight memory and retry pileups |

No single batch size fits every workload. Identify your priorities:

- **Operational dashboards:** freshness matters, typically favoring shorter flushes and moderate batches.
- **Historical backfills:** throughput matters, accepting larger batches paced within resource limits.
- **Sparse sensors:** flush by timer so single samples are not held too long.
- **Event bursts:** byte thresholds and queues/backpressure matter because message sizes vary.
- **Many simultaneous agents:** use jitter so agents do not flush together on the exact same second.

### Jitter prevents "thundering herd" spikes

If 500 Telegraf agents flush every 10 seconds in lockstep, all may fire requests simultaneously, causing spikes even if the average rate is modest. `flush_jitter` adds a random offset to flush times to spread out requests. Jitter does not replace the flush interval; it makes send times **more evenly distributed**.

## 6. Configuring batching with Telegraf

Telegraf includes built-in batching and buffering per output. Distinguish three options:

| Option | Meaning |
|---|---|
| `metric_batch_size` | Maximum metrics sent in a single write to the output |
| `flush_interval` | Maximum interval between flushes; full batches can flush earlier |
| `metric_buffer_limit` | Maximum unsent metrics held in each output's **memory buffer**; does not apply to disk buffers |

Telegraf does not expose a universal `max_batch_bytes` setting across all output plugins. If payloads contain very long points, monitor actual byte sizes, tune `metric_batch_size`, or use a client/producer with a byte threshold. Do not confuse `metric_buffer_limit` with the size of **one batch**: the buffer is a queue holding multiple pending batches.

Telegraf recommends not setting `flush_interval` lower than the agent collection `interval`. If you need 2-second flushes, choose a collection interval no greater than 2 seconds, or inspect service inputs pushing metrics asynchronously.

### Configuration example for InfluxDB 3

Suppose Telegraf 1.38 or later collects CPU every 1 second and writes to InfluxDB 3 Core:

```toml
[agent]
  interval = "1s"
  flush_interval = "2s"
  flush_jitter = "500ms"
  metric_batch_size = 5000
  buffer_strategy = "disk"
  buffer_directory = "/var/lib/telegraf/buffer"

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  database = "ops_metrics"
  token = "${INFLUX_TOKEN}"
```

**How this configuration works:**

- The CPU input collects on `interval=1s`.
- The output batches up to 5,000 metrics per write.
- A batch may be sent before reaching 5,000 metrics if the 2-second flush timer fires.
- `flush_jitter=500ms` spreads out send times across agents to avoid synchronized flushes.
- `buffer_strategy="disk"` stores each output's buffer in a write-ahead log on disk for recovery after Telegraf restarts. Telegraf does not automatically cap disk buffer file sizes, so monitor filesystem usage and configure capacity alerts.

These numbers are an **illustrative starting configuration**, not universal optima. If metrics carry many fields/tags or long strings, 5,000 metrics can produce huge payloads; measure batch bytes before raising the count.

### 6.1. Buffer saturation and outage tolerance

Suppose an output receives `λ=800 metrics/s`. If InfluxDB disconnects for 60 seconds, metrics to retain are approximately:

\[
800 \times 60 = 48.000\ \text{metrics}
\]

Using a **memory buffer** with `metric_buffer_limit=50,000`, only ~2,000 metrics of headroom remain. A longer outage, or slow retries upon server recovery, will fill the buffer. When the memory buffer is full, Telegraf drops the oldest metrics to make room for new data; if Telegraf stops/restarts, memory buffers are also lost. With a **disk buffer**, `metric_buffer_limit` does not apply; data is written to an on-disk write-ahead log and survives restarts, though Telegraf does not auto-cap disk usage. Monitor the filesystem and backlog drain rate.

To use memory buffering instead of disk in the Telegraf example:

```toml
[agent]
  metric_batch_size = 5000
  metric_buffer_limit = 50000
  buffer_strategy = "memory"
```

Do not mistake `metric_buffer_limit` for a byte limit: it is a **metric count** per output. With the disk strategy, monitoring metrics may report `buffer_limit` as inapplicable and `buffer_fullness` may exceed 100% because disk buffers have no corresponding internal cap.

Estimating buffer size by outage duration:

\[
\text{buffer metrics} \ge
\lambda_{\text{peak}} \times \text{outage seconds}
\times (1+\text{headroom})
\]

Example: 800 metrics/s, 60-second target outage, 50% headroom:

\[
800 \times 60 \times 1{,}5 = 72.000\ \text{metrics}
\]

Allocate at least ~72,000 metrics for that output buffer, then verify actual RAM/disk usage and backlog drain rate. Having enough buffer to absorb an outage does **not** guarantee all data will eventually be sent if new ingestion equals or exceeds output throughput.

## 7. Batching in client libraries

When writing a custom producer application, choose a client library with batching support instead of sending individual points. Clients accumulate points until batch size or flush interval is reached; on failure, they invoke retry policies and callbacks.

Example with the **Python client for InfluxDB 3**:

```python
from influxdb_client_3 import (
    InfluxDBClient3,
    WriteOptions,
    write_client_options,
)

write_options = WriteOptions(
    batch_size=1000,
    flush_interval=2000,   # milliseconds
    jitter_interval=250,   # milliseconds
    retry_interval=5000,   # milliseconds
    max_retries=5,
)

client_options = write_client_options(
    write_options=write_options,
    success_callback=lambda config, data: print("batch written"),
    error_callback=lambda config, data, error: print("batch failed:", error),
    retry_callback=lambda config, data, error: print("retrying:", error),
)

with InfluxDBClient3(
    host="http://localhost:8181",
    database="ops_metrics",
    token="${INFLUXDB3_AUTH_TOKEN}",
    write_client_options=client_options,
) as client:
    for point in points:
        client.write(point)
```

In this example:

- `batch_size=1000` flushes when the batch accumulates 1,000 points.
- `flush_interval=2000` flushes pending batches after at most ~2,000 ms per client mechanics.
- `jitter_interval` reduces synchronized bursts across multiple clients.
- `retry_interval` and `max_retries` govern retry attempts.
- Callbacks track successful batches, final failures, and retries.

**Note:** Current Python InfluxDB 3 client docs list defaults of `batch_size=1000` and `flush_interval=1000 ms`; the example values are illustrative configuration choices. Client APIs vary by language and package version. Read the reference for your exact client, especially how to close the client to flush remaining buffered data before exiting. Do not treat this Python snippet as Telegraf or JavaScript client configuration.

### 7.1. Shutting down the application must flush incomplete batches

Suppose an application has written 300 points while batch size is 1,000 and flush interval is 10 seconds. If the process terminates before the timer fires and does not close the client cleanly, the 300 points sitting in the memory queue may go unsent. Therefore:

- Use a context manager (`with`), `close()`, or equivalent shutdown hook so the client can flush.
- On `SIGTERM`, stop accepting new work, drain the queue, and flush the final batch within a shutdown grace period.
- Set a shutdown timeout long enough for flush/retry, without hanging indefinitely if the endpoint is down.
- If zero data loss is required, store events in a durable queue/outbox before acknowledging completion to upstream callers.

## 8. Sending multiple points in a single HTTP request

A line protocol batch consists of multiple lines joined by newlines inside **one HTTP body**. This section focuses only on request packaging; detailed measurement/tag/field/timestamp rules belong to the Line Protocol lesson.

### InfluxDB 3 Core native API example

Create a `batch.lp` file containing multiple points:

```text
environment,site=hn,room=A temperature_c=24.5,humidity_pct=61.0 1735689600000000000
environment,site=hn,room=B temperature_c=25.0,humidity_pct=59.0 1735689600000000000
environment,site=hn,room=A temperature_c=24.7,humidity_pct=60.8 1735689660000000000
```

Send the file as **one request**:

```bash
curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=ops_metrics&precision=ns&accept_partial=false" \
  --header "Authorization: Bearer ${INFLUXDB3_AUTH_TOKEN}" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
```

Here the payload has 3 points, yet only **one request** is made. In practice, clients should seal batches by count/bytes/time before invoking the API.

### 8.1. Gzip compression

For repetitive text payloads, gzip can significantly shrink transmitted bytes. Example:

```bash
gzip -c batch.lp > batch.lp.gz

curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=ops_metrics&precision=ns" \
  --header "Authorization: Bearer ${INFLUXDB3_AUTH_TOKEN}" \
  --header "Content-Type: text/plain" \
  --header "Content-Encoding: gzip" \
  --data-binary @batch.lp.gz
```

Gzip reduces **wire bytes**; it does not reduce point count or alter data semantics. It consumes CPU on client and server; if batches are already small, compression may yield no net benefit. Benchmark serialization/compression time, CPU, and throughput before enabling it for all batches.

### 8.2. Partial write differences across InfluxDB 3 endpoints

When sending a batch, one malformed line may reject the whole request or only part of it, depending on the endpoint:

| InfluxDB 3 endpoint | Behavior when one line in a batch is invalid |
|---|---|
| Native `/api/v3/write_lp` with `accept_partial=true` (default) | Writes valid lines, returns HTTP 400 with rejected line details |
| Native `/api/v3/write_lp` with `accept_partial=false` | Rejects the entire batch, writes zero lines |
| v2-compatible `/api/v2/write` | No partial write support; one bad line rejects the entire request |
| v1-compatible `/write` | No partial write support; one bad line rejects the entire request |

When the native v3 API returns HTTP 400 with partial writes, **do not blindly retry the whole batch as if nothing was written**. Inspect the list of rejected lines, account for accepted lines, and fix/resend only the failed subset. With `accept_partial=false`, you can treat the whole batch as a failed unit (after verifying the response).

**`no_sync=true` is not a batching method.** It allows the API to acknowledge before WAL sync completes, improving response time at the cost of weaker durability guarantees. Do not enable it merely to cut latency when critical data must be persisted before reporting success.

## 9. Retries, backpressure, and handling failed batches

Batching cuts request volume, yet increases the number of points affected when a request fails. Therefore, retries must be designed alongside batch size, not bolted on afterward as a minor option.

### 9.1. Classify errors before retrying

| Condition | Recommended action |
|---|---|
| Timeout/connection drop, uncertain if server received it | Retry with backoff; keep payload and timestamps unchanged |
| HTTP 429 Too Many Requests | Respect `Retry-After` if present; reduce rate/concurrency, retry after delay |
| HTTP 5xx | Bounded retry with exponential backoff + jitter; monitor server health |
| HTTP 413 Request Entity Too Large | Split batch into smaller payloads; do not resend the oversized batch |
| HTTP 400 due to syntax/field type | Fix data or isolate bad lines; retrying unchanged payloads will keep failing |
| HTTP 401/403 | Fix token, host, or permissions; do not continuously retry bad credentials |
| HTTP 422 due to schema limit exceeded (InfluxDB 3) | Adjust schema or offending data; retrying without fixes is futile |

**Exponential backoff** progressively widens delays between attempts—e.g., 1s, 2s, 4s, 8s—with jitter so producers do not retry in lockstep. Cap retry count or total retry duration, and keep batches in a durable queue if business rules forbid data loss.

### 9.2. Why can retries create duplicates?

Suppose a client sends a batch and waits for a response. The server writes the data, but the connection breaks before the response reaches the client. Unable to verify success, the client retries. This is an **ambiguous write**.

Safe principles:

- Keep **timestamps and point identities stable** across retries; do not fetch fresh current time for the same event on each attempt.
- Keep batch payloads immutable until a final outcome is reached; do not add or remove fields while retrying an ambiguous request.
- Track batch IDs at the producer/queue layer for reconciliation, remembering a batch ID itself **does not automatically act as a dedup key in InfluxDB**.
- InfluxDB 1.x/2.x TSM merges matching-key points; duplicate fields take values from the later write.
- InfluxDB 3 Core does not guarantee which value wins when overwriting the same field at identical table/tag set/time. Do not rely on retries to "update to latest" via overwrite.

If a 5,000-point batch times out, never regenerate 5,000 fresh timestamps and resend; that doubles your observations. Even when retrying identical payloads, query/reconcile by business identifiers if your system demands exactly-once guarantees.

### 9.3. Backpressure instead of unbounded queues

When input rate exceeds output rate:

\[
\lambda_{\text{in}} > \lambda_{\text{out}}
\]

backlogs grow over time. Enlarging buffers only buys time before saturation; it does not cure insufficient throughput. Reduce input rate, safely scale output capacity, or apply backpressure to slow producers.

Example:

- Input generates 12,000 points/s.
- Output sustainably writes only 8,000 points/s.
- Backlog grows by ~4,000 points/s.

A 120,000-point buffer fills in about 30 seconds at steady rates. The fix is raising real server/client throughput, shedding load, or applying rate control—not expanding buffers to millions of points without a drain plan.

## 10. How to measure batches and buffers

A batching configuration is only good once validated by operational telemetry. At minimum, observe:

| Metric | Question it answers |
|---|---|
| Points/batch | Are batches filling by count or flushing small by timer? |
| Bytes/batch (p50/p95/max) | Are any batches abnormally huge or near the 10 MB mark? |
| Batches/second | Is the request rate excessive relative to throughput? |
| Points/second and bytes/second | How much is the system actually ingesting? |
| Flush reason: count/bytes/time | Which threshold governs most flushes? |
| Write latency p50/p95/p99 | Are large batches slowing responses? |
| Queue depth and oldest item age | How long is data waiting, and is backlog climbing? |
| Retry count, retry delay, 4xx/5xx/429/413 | Are errors caused by load, payloads, or schema/permissions? |
| Dropped metrics / buffer utilization | Is data being lost when output slows or disconnects? |
| CPU, memory, disk buffer, network | Does the bottleneck sit on client, network, or server? |

Telegraf exports output status fields such as `metrics_written`, `metrics_rejected`, `metrics_dropped`, `buffer_size`, `buffer_limit`, and `buffer_fullness`. `buffer_limit` does not apply to disk buffers; disk `buffer_fullness` can exceed 1.0. Combine these metrics with filesystem alerts to catch backlogs and disk-full risks.

### Signs batches are too small

- High requests/second yet low points/request.
- CPU/network spend more time on HTTP/headers/TLS than on payload bytes.
- Low write latency, yet throughput stalls when adding sources.
- Most batches flush on timer with tiny point counts.

Try incrementing count or flush interval step-by-step while tracking end-to-end latency and p95 payload. Never change both simultaneously, or you will not know which parameter caused the effect.

### Signs batches are too large

- p95 payloads approach limits or trigger HTTP 413.
- Serialization, compression, transmission, and retry durations climb.
- One failed batch forces reprocessing of huge point volumes.
- Buffer/in-flight memory spikes abruptly.
- Data freshness misses SLAs.

Lower count/byte thresholds, split batches, or increase flush frequency; re-verify throughput and latency.

### Signs of system bottleneck rather than batch sizing

If batch sizes are sensible yet queue depth and oldest age climb continuously, the output cannot keep up with input. Inspect write latency, response codes, CPU/I/O, and concurrency. Increasing batch size under saturation makes requests heavier and slows recovery.

## 11. Batching is neither aggregation nor downsampling

These techniques are often confused because all "combine points", but their goals differ:

| Technique | Output data | Goal |
|---|---|---|
| **Batching** | Preserves every point intact, merely packing multiple points into one request | Reduce transport/write overhead |
| **Aggregation** | Computes new metrics from multiple metrics over a window (e.g., min/max/mean) | Summarize or reduce sample count |
| **Downsampling** | Stores aggregated values at coarser resolution, optionally discarding raw data later | Save long-term storage space |

Example for 60 temperature samples in 1 minute:

- Batching: sends **all 60 raw samples** in one request.
- Aggregation: produces one mean point (or min/max/mean) from the 60 samples.
- Downsampling: retains 1-minute summaries long-term while keeping 10-second raw samples briefly.

If dashboards require raw data for incident forensics, never substitute aggregation for batching. If your goal is saving storage, raising batch size will not reduce stored point count. Telegraf has **aggregator plugins** like `basicstats`; they transform data prior to output, completely independent of `metric_batch_size` and `flush_interval`.

## 12. Practice: selecting batch thresholds for three workloads

### Scenario A — sparse sensors

A sensor sends 5 metrics per second; dashboards require fresh data within 3 seconds. Initial selection:

- Count threshold: 1,000 metrics.
- Byte threshold: 1 MB.
- Flush interval: 2 seconds.

Since the source generates only ~10 metrics in 2 seconds, the **time threshold** hits first; requests carry small batches. Setting a 60-second flush interval to wait for 1,000 points would introduce needless dashboard lag.

### Scenario B — high-volume host metrics

A fleet of Telegraf agents emits 8,000 metrics/s total, averaging 150 B per point. Using InfluxDB 3 starting targets:

- Count threshold: 10,000 points.
- Byte threshold: 10 MB.
- Flush interval: 2 seconds.

Time to hit count is ~1.25 seconds; 10 MB takes ~8.33 seconds; timer is 2 seconds. **Count threshold hits first**, yielding batches around 10,000 points / 1.5 MB. Measure p95 write latency and CPU before raising concurrency.

### Scenario C — events with long messages

An event collector emits 2,000 events/s; each line averages 6 KB. With a 10 MB byte threshold:

\[
10.000.000 / 6.000 \approx 1.666\ \text{events}
\]

The byte threshold triggers before the 10,000-point count limit; batches carry roughly 1,666 events. If certain messages spike in length, enforce the byte check post-serialization per batch to stay within payload budgets.

### Self-check exercises

**Q1.** A producer sets batch size 5,000, rate 100 points/s, flush interval 10 seconds, averaging 200 B per point. Without bursts, which threshold triggers first?  
**Answer:** The 10-second timer; only ~1,000 points and 200 KB payload accumulate. Count needs 50 seconds; a 10 MB byte limit needs ~500 seconds.

**Q2.** Why is 5,000 points insufficient to conclude a request stays under 1 MB?  
**Answer:** Line length depends on tags, fields, string values, and timestamps. Identical point counts can produce payloads differing many times over in bytes.

**Q3.** Telegraf flushes up to 5,000 metrics per write. Output loses connectivity and the buffer hits its limit. With the default memory buffer, what can happen?  
**Answer:** Telegraf drops the oldest metrics to make room for incoming ones; if the process restarts, the memory buffer is lost. Consider disk buffering with capacity monitoring.

**Q4.** The InfluxDB 3 native write API returns HTTP 400 partial write. Should you resend the entire batch?  
**Answer:** No. With `accept_partial=true`, valid lines were already written; read the error list and fix/resend only the rejected lines.

**Q5.** A 10 MB batch hits HTTP 413. Will raising the flush interval solve it?  
**Answer:** Not necessarily; longer wait times can make batches even larger. Lower byte/count thresholds or split payloads into smaller batches.

**Q6.** Does batching 10,000 points cause the database to store fewer than 10,000 points?  
**Answer:** No. Batching changes transport only; aggregation/downsampling transforms or reduces stored points.

**Q7.** Why not enable `no_sync=true` solely to cut write latency?  
**Answer:** The server can respond before WAL sync finishes; latency drops at the cost of weaker durability. Use it only when explicitly accepting that trade-off.

## 13. Production batching design checklist

1. **Choose starting baselines by engine:** TSM around 5,000 lines; InfluxDB 3 around 10,000 lines or 10 MB, whichever hits first.
2. **Align time thresholds with SLAs:** sparse streams must flush promptly rather than waiting indefinitely for count limits.
3. **Measure actual bytes:** use p50/p95/max line sizes instead of inferring payload size from point count.
4. **Bound concurrency and in-flight bytes:** ramp up via benchmarks, never allow unbounded queues.
5. **Size buffers for target outages:** calculate peak rate × outage duration plus headroom; choose memory vs. disk by loss tolerance.
6. **Design retries with backoff:** honor 429/`Retry-After`, split batches on 413, fix 400/422 data errors, handle partial writes per API.
7. **Keep identities stable across retries:** timestamps/payloads stay invariant across resends; never mint new points after timeouts.
8. **Close clients cleanly:** flush trailing batches at shutdown; never abandon in-memory queues.
9. **Measure both latency and throughput:** big batches are no victory if data arrives stale or backlogs climb.
10. **Separate batching from aggregation:** downsample only when data goals allow; batching leaves raw points untouched.

### Official references

1. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/): recommends 10,000 lines or 10 MB, gzip, and multiple points per request.
2. [InfluxDB 2 OSS — Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/): recommends 5,000-line batches for the TSM generation.
3. [InfluxDB 3 Core — Write data API](https://docs.influxdata.com/influxdb3/core/api/write-data/): native/v1/v2 endpoints, partial writes, 413, and gzip.
4. [InfluxDB 3 Core — Python client library](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/v3/python/): `WriteOptions`, batch size, flush interval, jitter, and retry callbacks.
5. [Telegraf — Common plugin options](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/): `metric_batch_size`, `metric_buffer_limit`, `flush_interval`, and `flush_jitter`.
6. [Telegraf — Output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): flushing on batch fullness or interval, buffering, and retries on output error.
7. [Telegraf — Data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/): memory/disk buffering, retries, and full-buffer behavior.
8. [Telegraf — Agent configuration](https://docs.influxdata.com/telegraf/v1/configuration/): interval, batching, buffering, and flush settings.
9. [InfluxDB 3 Enterprise — Optimize writes](https://docs.influxdata.com/influxdb3/enterprise/write-data/best-practices/optimize-writes/): 10,000 lines or 10 MB guidance, gzip, and Telegraf tuning.
10. [InfluxDB Cloud Dedicated — Optimize writes](https://docs.influxdata.com/influxdb3/cloud-dedicated/write-data/best-practices/optimize-writes/): lines/bytes batch recommendations for Dedicated deployments.
11. [InfluxDB Clustered — Optimize writes](https://docs.influxdata.com/influxdb3/clustered/write-data/best-practices/optimize-writes/): batch recommendations and write considerations for clusters.
12. [InfluxDB Cloud (TSM) — Optimize writes](https://docs.influxdata.com/influxdb/cloud/write-data/best-practices/optimize-writes/): 5,000 lines batching, gzip, and multi-point requests.

**Remember:** A batch should be sent when reaching **the point count threshold, byte threshold, or wait time threshold** — whichever comes first. Count governs point volume, bytes govern request size, and time governs latency. Tuning these three thresholds alongside buffering, retries, and backpressure keeps pipelines high-throughput while meeting freshness and reliability targets.
