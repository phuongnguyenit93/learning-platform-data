# Payload Compression, Connection Reuse, and Timeout Configuration When Writing to InfluxDB

> **Chapter:** Data Ingestion  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Scope:** Optimizing the HTTP write path from an application or Telegraf to InfluxDB using batching, gzip, HTTP connection reuse, and sensible timeouts. Examples distinguish InfluxDB 1.x, 2.x, and 3 Core; do not assume endpoints, clients, or defaults are identical across generations.

## 1. Why does the write path need optimization?

A system has 2,000 sensors emitting one point per second. If each point creates a separate HTTP request, the server must handle massive numbers of tiny requests. Each request can incur DNS/TCP/TLS, header, authentication, line protocol parsing, and response overhead. If the client continually opens new connections, CPU usage and handshake latency climb. If timeouts are too short, the client may abort requests while the server is still processing writes.

An efficient write path typically looks like this:

```mermaid
flowchart LR
    S["Sensor / application"] --> Q["Client-side buffer"]
    Q --> B["Batch multiple lines together"]
    B --> G["Gzip payload (if beneficial)"]
    G --> H["HTTP client + connection pool"]
    H --> I["InfluxDB write API"]
    I --> W["Parse + WAL / storage"]
    W --> R["HTTP response"]
    R --> M["Metrics: latency, bytes, retries, errors"]
```

Three core techniques reinforce each other:

- **Batching** reduces request count and HTTP overhead per point.
- **Gzip** reduces bytes transmitted over the network in exchange for compression/decompression CPU.
- **Connection reuse** cuts TCP/TLS handshakes and socket churn.

Timeouts and retries protect the write path when the network or server slows down or drops. They must be designed together with batch size and buffers; otherwise, the system may trigger retry storms or silently lose metrics.

## 2. Gzip: compressing the right part of the HTTP request body

### 2.1. Mechanism

Line protocol is text with repeated measurement names, tags, fields, and delimiters. When a request carries many lines, gzip usually compresses repeating strings such as `site=hn_plant`, `device_id`, and `temperature_c` well.

When a client compresses the body, the request must declare:

| HTTP Component | Value | Meaning |
|---|---|---|
| `Content-Type` | `text/plain; charset=utf-8` | Decompressed content is line protocol |
| `Content-Encoding` | `gzip` | Request body is gzip-compressed |
| `Authorization` | Version-appropriate token | Request authentication |
| Request body | Gzip byte stream | Not raw uncompressed line protocol text |

`Content-Encoding` describes how the **request body** is encoded; `Content-Type` describes the media type after decompression. Do not change `Content-Type` to `application/gzip` merely because the body is compressed. Also do not confuse `Accept-Encoding` (client wants a compressed response) with `Content-Encoding` (request body is being sent gzipped).

Gzip does not alter the meaning of measurements, tags, fields, or timestamps. The server decompresses the body and processes line protocol normally.

### 2.2. Endpoints by generation

| Version | Common write endpoint | Compression header |
|---|---|---|
| InfluxDB 1.x | `POST /write?db=...&precision=...` | `Content-Encoding: gzip` |
| InfluxDB 2.x OSS | `POST /api/v2/write?org=...&bucket=...&precision=...` | `Content-Encoding: gzip` |
| InfluxDB 3 Core | `POST /api/v3/write_lp?db=...&precision=...` | `Content-Encoding: gzip` |

InfluxDB 3 Core also exposes v1/v2 compatibility endpoints depending on release and configuration; for new code, prefer the native `/api/v3/write_lp` endpoint according to version-specific documentation. Authentication differs as well: e.g., 2.x uses `Authorization: Token ...`; 3 Core uses bearer database tokens per its guides. Never simply change the port and reuse another generation's request verbatim.

### 2.3. Gzip example for InfluxDB 2.x

Create a multi-line payload file, then compress the whole batch:

```bash
cat > batch.lp <<'EOF'
environment,site=hn_plant,device_id=s07 temperature_c=28.5,humidity_pct=61.0 1735689600000000000
environment,site=hn_plant,device_id=s08 temperature_c=29.1,humidity_pct=59.2 1735689600000000000
environment,site=hn_plant,device_id=s09 temperature_c=27.8,humidity_pct=65.3 1735689600000000000
EOF

gzip -c batch.lp > batch.lp.gz

wc -c batch.lp batch.lp.gz
gzip -t batch.lp.gz
```

Send the gzipped body to the v2 API:

```bash
# INFLUX_TOKEN is loaded from a secret manager or secure environment.
test -n "$INFLUX_TOKEN"

curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8086/api/v2/write?org=lab-org&bucket=telemetry_raw&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Content-Encoding: gzip' \
  --header 'Accept: application/json' \
  --data-binary @batch.lp.gz
```

`--data-binary` sends the exact compressed bytes. The server sees the gzip header and decompresses. A **204 No Content** response indicates a successful write on the v2 API. Without `Content-Encoding: gzip`, the server tries to read gzip bytes as line protocol and returns a parse error.

With InfluxDB 1.x, the endpoint is `/write?db=...` with the same gzip header; database, retention policy, and auth must match your running 1.x configuration.

### 2.4. Gzip for InfluxDB 3 Core

The native `/api/v3/write_lp` endpoint supports gzip:

```bash
test -n "$INFLUXDB3_TOKEN"
gzip -c batch.lp > batch.lp.gz

curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8181/api/v3/write_lp?db=factory&precision=nanosecond' \
  --header "Authorization: Bearer $INFLUXDB3_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Content-Encoding: gzip' \
  --data-binary @batch.lp.gz
```

This example uses nanosecond timestamps, so `precision=nanosecond` is set explicitly. InfluxDB 3 Core can auto-detect precision from timestamp magnitude when omitted, but specifying it explicitly makes pipelines reproducible. On the v3 API, inspect the response body and the specific endpoint's partial-write setting; do not treat a batch with schema errors as successful just because part of the lines were accepted.

### 2.5. When is gzip worthwhile?

Gzip is usually beneficial when payloads are uncompressed text, batches have many lines, WAN/VPN links are bandwidth-constrained, and spare CPU is available. Gzip may not pay off when batches are tiny, IoT devices are CPU/battery-constrained, server CPU is saturated, or payloads are already compressed.

Measure both sides: bytes before/after compression, client/server CPU, p50/p95 request latency, throughput in points/s, and timeout errors. InfluxDB 2.x write optimization docs note that gzip can substantially improve performance in certain workloads; that is not a guarantee every environment speeds up by the same factor.

## 3. Batching: grouping multiple points into one request

### 3.1. Why is batching effective?

Suppose you need to write 10,000 points:

- Sending one point at a time creates ~10,000 HTTP requests.
- Batching 1,000 lines creates ~10 requests.
- Batching 5,000 lines creates ~2 requests.

Batching slashes header, auth, network round-trip, and request-handling overhead. InfluxDB OSS 2.x write optimization guidance cites **5,000 line protocol lines per batch** as an optimal starting point. This is a benchmark recommendation, not a hard limit or universal truth for every payload.

### 3.2. Measure both line count and byte count

A batch of 5,000 short lines may be just a few hundred KB; 5,000 lines containing many string tags/fields can be vastly larger. Track:

- Lines/metrics per request.
- Uncompressed and compressed byte sizes.
- Body size limits of InfluxDB, reverse proxies, or gateways.
- Parse/write duration and response latency.
- Buffer memory while multiple batches await transmission.

If the API returns **413 Request Entity Too Large**, reduce lines or bytes per batch; gzip does not guarantee proxies accept unbounded bodies. If large batches cause timeouts, try splitting them smaller before raising timeouts indefinitely.

### 3.3. Telegraf: metric_batch_size and flush_interval

Telegraf maintains a separate buffer per output. Each output sends up to `metric_batch_size` metrics per flush; if the batch fills before the flush interval, it may send early. `flush_interval` is the maximum wait between flushes. `metric_buffer_limit` is the maximum unsent metrics held in that output's buffer.

Starting example for **Telegraf → InfluxDB 2.x**:

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "2s"
  metric_batch_size = 5000
  metric_buffer_limit = 20000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "lab-org"
  bucket = "telemetry_raw"

  content_encoding = "gzip"
  timeout = "15s"
  concurrent_writes = 1
```

- `metric_batch_size = 5000` is a **maximum metric count**, not necessarily 5,000 line protocol lines across every input/plugin; serializers may format one metric into multiple fields.
- `metric_buffer_limit = 20000` reserves room for unsent metrics; size it sufficiently relative to batch size and actual RAM/disk limits.
- `flush_interval = 10s` caps batch wait time; flushing too often creates many tiny requests, while flushing too infrequently adds data latency.
- `flush_jitter = 2s` spreads flush times across multiple agents to prevent synchronized spikes.
- `content_encoding = "gzip"` enables gzip compression on the request body.
- `timeout = "15s"` sets the output plugin's HTTP message timeout; tune after measuring real latency.
- `concurrent_writes = 1` sends sequentially. With two or more concurrent writes, metric ordering across requests is not guaranteed.

This is a starting lab configuration, not a generic production spec. The `outputs.influxdb_v2` plugin supports options like `content_encoding`, `timeout`, `ping_timeout`, `read_idle_timeout`, and `concurrent_writes`; verify docs for your running Telegraf version.

### 3.4. Buffering, retries, and risk of data loss

When a write fails, Telegraf keeps the batch in the output buffer and retries on the next flush. If the buffer fills up, the oldest metrics may be evicted to make room for new ones. The default in-memory buffer is lost if Telegraf stops. Some versions support spilling buffers to disk/WAL; when enabled, monitor buffer directory disk space because it can fill the disk.

| Response | Common meaning | Handling |
|---|---|---|
| 204 | Write request succeeded | Mark batch accepted |
| 400 | Invalid line protocol, schema, or parameters | Fix payload/schema; do not retry the batch infinitely |
| 401/403 | Invalid token or insufficient permissions | Fix credentials/permissions |
| 413 | Body too large | Split batch; check proxy/server limits |
| 429 or 5xx | Rate limit/overload/transient failure | Backoff and cap concurrency |
| Connection error/timeout | Unclear whether server received the batch | Controlled retry and verify point identity |

When a client times out, you cannot always tell whether the server wrote the data: the request may have succeeded while the response was lost. On retry, maintain stable measurement/tag/timestamp values and understand InfluxDB's duplicate-write semantics. Avoid generating fresh timestamps on each retry for the same observation.

## 4. Reusing HTTP connections

### 4.1. What overhead does connection reuse eliminate?

An HTTP connection over TCP/TLS can stay open and serve multiple requests. Reuse avoids repeated TCP handshakes, TLS handshakes, certificate verifications, socket churn, and CPU cost. With HTTP/2, multiple streams can multiplex over one connection if client, server, and proxy negotiate it; do not assume every endpoint runs HTTP/2.

**Anti-pattern:** creating a new client/HTTP transport per point, sending one request, and tearing down the client.  
**Good pattern:** creating a long-lived client per server URL, writing in batches, and closing the client on service shutdown.

Do not attach `Connection: close` to every request if reuse is the goal. Do not grow connection pools unbounded; huge pools and many writers can overwhelm the server.

### 4.2. InfluxDB 2.x Go client: one Client per server URL

Go client documentation recommends **one Client instance per server URL** to reuse HTTP connections. Example:

```go
package main

import (
    "net"
    "net/http"
    "time"

    influxdb2 "github.com/influxdata/influxdb-client-go/v2"
)

func newInfluxClient(url, token string) influxdb2.Client {
    transport := &http.Transport{
        DialContext: (&net.Dialer{
            Timeout:   5 * time.Second,
            KeepAlive: 30 * time.Second,
        }).DialContext,
        TLSHandshakeTimeout: 5 * time.Second,
        MaxIdleConns:        100,
        MaxIdleConnsPerHost: 20,
        IdleConnTimeout:     90 * time.Second,
    }

    httpClient := &http.Client{
        Transport: transport,
        Timeout:   30 * time.Second,
    }

    return influxdb2.NewClientWithOptions(
        url,
        token,
        influxdb2.DefaultOptions().
            SetUseGZip(true).
            SetHTTPClient(httpClient),
    )
}
```

In a real application, call `newInfluxClient` once at startup and reuse the client across batches; never invoke it inside a per-point loop. `MaxIdleConns` and `MaxIdleConnsPerHost` cap idle connections in the pool, not the number of writer workers. `IdleConnTimeout` controls how long the client keeps idle connections open; align it with server/proxy idle timeouts.

`http.Client.Timeout` bounds the entire HTTP round trip (connection, redirects, and reading the response); `DialContext` and `TLSHandshakeTimeout` bound individual phases. On shutdown, flush write buffers and close the client to release background resources. When using asynchronous `WriteAPI`, call `Flush()` when pushing remaining batches and `Close()` per library guidance.

Never copy TLS configurations that skip certificate verification. The example above keeps default TLS verification; in production, install valid CA/certificates instead of `InsecureSkipVerify=true`.

### 4.3. Limiting concurrency

Start with one client, one writer, and a reasonable batch size; measure queue depth, p95 write latency, connection count, CPU, and retries. Increase concurrency only if the server has headroom and throughput actually rises. If p95 latency and retries climb together, reduce concurrency.

Setting Telegraf `concurrent_writes` above 1 can increase throughput, yet plugin docs warn that write ordering across requests is no longer guaranteed. If event ordering matters, run sequentially or design explicit sequence numbers/timestamps.

## 5. Configuring timeouts at the right layers

Timeouts are not a single number. A write passes through DNS, TCP connect, TLS handshake, body transmission, storage processing, response transmission, and idle connection management. Setting timeouts at the wrong layer may fail to protect what you expect.

### 5.1. Types of timeouts

| Type | Configured on | What it limits | Consequence if too short |
|---|---|---|---|
| DNS/connect | Client/network | Resolving address and opening TCP | Fails to connect in time |
| TLS handshake | Client | Completing TLS negotiation | HTTPS setup fails |
| Request/HTTP | Client/Telegraf | One HTTP message/round trip depending on library | Client aborts request before receiving response |
| Context deadline | Application | A specific operation | Operation cancelled by context |
| HTTP read-header | Server | Reading request headers | Slow header senders get closed |
| HTTP read | Server | Reading the full request body | Large batches/slow links time out |
| Storage write | Server | Storage engine processing the write | Heavy batches/slow storage time out |
| HTTP write | Server | Writing response back to client | Slow response gets truncated |
| HTTP idle | Server/client/proxy | Holding connection without new requests | Idle connection closes; client must reconnect |

**Client timeout and server storage timeout are not equivalent.** Client timeout only means the client stops waiting; it does not automatically roll back a write already accepted by the server. InfluxDB 2.x HTTP write timeout limits time spent writing the **response**, whereas `storage-write-timeout` limits how long the storage engine spends processing the write request.

### 5.2. Timeouts in the Telegraf InfluxDB v2 output

The plugin offers `timeout` for HTTP messages. `ping_timeout` and `read_idle_timeout` govern HTTP/2 client timeouts. Telegraf docs advise configuring them only when encountering disconnects, suggesting 15s ping and 30s read-idle for testing in that case. The read-idle timer starts after the last successful write, not when the next batch begins.

Example:

```toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.internal:8086"]
  token = "$INFLUX_TOKEN"
  organization = "factory"
  bucket = "telemetry_raw"

  timeout = "15s"
  content_encoding = "gzip"
  ping_timeout = "15s"
  read_idle_timeout = "30s"
  concurrent_writes = 1
```

The ping/read-idle values are plugin troubleshooting suggestions for HTTP/2 disconnects, not mandatory defaults. If no HTTP/2 issues exist, leaving defaults is generally better. `timeout` must be long enough for the largest batch plus network/server latency, yet still finite.

### 5.3. Server timeouts in InfluxDB OSS 2.x

InfluxDB 2.x exposes HTTP timeouts via flags, environment variables, or config files. Published defaults include:

| 2.x server config | Documented default | Meaning |
|---|---:|---|
| `http-idle-timeout` | 3 minutes | Keep idle connection waiting for next request |
| `http-read-header-timeout` | 10 seconds | Read request headers |
| `http-read-timeout` | 0 (unlimited) | Read full request |
| `http-write-timeout` | 0 (unlimited) | Write response |
| `storage-write-timeout` | 10 seconds | Storage engine processing write request |

Illustrative TOML example—benchmark before applying:

```toml
http-idle-timeout = "3m0s"
http-read-header-timeout = "10s"
http-read-timeout = "30s"
http-write-timeout = "30s"
storage-write-timeout = "10s"
```

This is not a universal production template. Large gzipped batches or WAN links may need longer read timeouts; slow storage warrants investigating storage write timeouts, though simply raising timeouts never fixes overload. If traffic traverses a buffering proxy, align timeouts between proxy and InfluxDB. After changes, inspect runtime config, restart per procedure, and check logs.

### 5.4. InfluxDB 1.x and 3 Core

InfluxDB 1.x has its own HTTP/storage configuration keys; do not blindly copy 2.x `INFLUXD_HTTP_*` keys unless confirmed in 1.x documentation. InfluxDB 3 Core has separate server configs and limits; consult the 3 Core config reference instead of applying TSM timeout keys.

On the client/Telegraf side, also verify plugin and version details. A `timeout` option supported by `outputs.influxdb_v2` does not automatically share the same name or semantics in `outputs.influxdb_v3`.

## 6. Choosing timeouts based on batch size and measured latency

1. Measure p50/p95/p99 write completion times across small, medium, and large batches.
2. Measure connect/TLS separately if the app opens new connections often; with strong reuse, these costs appear mainly at startup or reconnect.
3. Set client request timeout above normal p99 write latency with a controlled margin.
4. Set connect/TLS timeouts shorter than the overall request timeout to detect network faults early.
5. Set server read/storage/response timeouts according to each role; ensure proxies do not drop connections before the client.
6. On timeout, log batch ID, line count, payload bytes, endpoint, duration, and status; never log tokens or sensitive data.

For instance, if p99 for a 2,000-line batch is 1.2 seconds and p99 for a 5,000-line batch is 3.8 seconds, a 1-second timeout will routinely abort large batches. A 10–15 second timeout may be a sensible starting test point in the lab, but re-measure under higher load and real network links. If p99 climbs steadily, find the CPU/disk/queue/cardinality/network bottleneck instead of endlessly extending timeouts.

### 6.1. Per-write deadlines in Go

```go
ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
defer cancel()

err := writeAPI.WritePoint(ctx, point)
if err != nil {
    // Log batch/request metadata; never log tokens.
}
```

This example applies to blocking APIs accepting a context. With asynchronous `WriteAPI`, context may not pass per `WritePoint` this way; check your client version's API. Never create a fresh 10-second context for every point when batching thousands of points asynchronously.

## 7. Retries and timeouts: handling uncertain states

### 7.1. Not every error should be retried identically

| Error | Retry? | Strategy |
|---|---|---|
| DNS/connect reset, failure before sending body | Usually yes | Backoff + jitter, bounded attempts |
| 429 or 5xx | Usually yes | Backoff, honor `Retry-After` if present |
| 400 parse/type/schema conflict | Do not retry same payload | Fix offending lines/schema |
| 401/403 | Do not retry continuously | Fix token/permissions |
| 413 | Do not resend identical batch | Split payload smaller |
| Client timeout after sending body | Uncertain state | Check logs/point identity; controlled retry |

Timeouts can happen after the server has written data but before the response reaches the client. Thus retries may send duplicate requests. InfluxDB identifies points by measurement/table, tag set, and timestamp; duplicate behavior also depends on fields and engine. Design stable timestamps for an observation and check duplicate-write semantics before auto-retrying.

### 7.2. Backoff with jitter

If hundreds of agents time out and retry after exactly one second, the server may face a synchronized wave of load. Exponential backoff with random jitter spreads out retries:

```text
delay = random(0, min(max_delay, base_delay * 2^attempt))
```

Illustrative example: 1-second base, next retry picks randomly within 0–2 seconds; then 0–4 seconds; capped at max delay. Bound total retry duration and maintain adequate buffers. The Go v2 client includes retry logic in asynchronous `WriteAPI` for connection errors or HTTP statuses `>= 429`; Telegraf retains failed batches in its output buffer to retry on the next flush. Exact behavior depends on client/plugin version.

### 7.3. Prevent retries from causing silent data loss

Monitor at minimum:

- Batches created, sent, succeeded, failed, and retried.
- Bytes before/after gzip.
- Buffer depth and dropped metrics count.
- Queue, connect, TLS, and request/response durations.
- HTTP statuses and error categories (parse/auth/size/network/server).
- Reconnect count and connection pool exhaustion.

If buffers fill or retries drag on too long, raise alerts. A pipeline that suppresses errors while silently dropping metrics is not reliable.

## 8. Important differences in InfluxDB 3 Core

InfluxDB 3 Core supports gzip on `/api/v3/write_lp`. Telegraf's `influxdb_v3` output compresses request bodies with gzip by default according to Core write optimization docs. If using `outputs.influxdb_v2` against InfluxDB 3 via its compatibility API, configure `content_encoding = "gzip"` per plugin and v3 documentation.

Key v3 API differences:

- `accept_partial` controls whether a batch accepts valid lines when invalid lines exist; `/api/v3/write_lp` defaults to `true`.
- `no_sync=false` (default) acknowledges after WAL persistence completes; `no_sync=true` responds earlier but reduces durability guarantees if a crash occurs before persistence finishes.
- Gzip only affects body transport; it does not alter WAL acknowledgment or partial write semantics.
- Never enable `no_sync=true` solely to fix timeouts without evaluating durability risks.

If atomic all-or-nothing behavior is required, choose `accept_partial=false` per v3 documentation and note that a single bad line rejects the entire batch. Never assume all APIs/versions share identical partial-write behavior.

## 9. Measuring before and after optimization

Run the same representative dataset and compare:

| Experiment | Batch | Gzip | Connection | Goal |
|---|---:|---|---|---|
| A — baseline | 1 point/request or tiny batch | Off | Client default | Measure baseline overhead |
| B — batching | 1,000–5,000 lines | Off | Reuse | Measure request-reduction impact |
| C — gzip | 1,000–5,000 lines | On | Reuse | Measure byte savings and CPU cost |
| D — concurrency | Batch like C | On | Reuse, 2–4 writers | Check if throughput scales |
| E — stress | Increase bursts & agents | On | Bounded pool | Find saturation point and retry behavior |

Record throughput (points/s, lines/s, bytes/s), network bytes before/after gzip, p50/p95/p99 request latency, client/server CPU, connections/reconnects, retries, buffer depth, and dropped metrics. Verify correctness by querying written point counts against sent counts.

A good configuration does not just boost points/s. It keeps p95 latency inside SLAs, avoids pinning CPU/network at ceiling, prevents runaway queue growth, and avoids dropping metrics during brief server hiccups.

## 10. Diagnostic checklist

| Symptom | Likely cause to check | Action |
|---|---|---|
| High bandwidth, spare CPU | Uncompressed text payload | Enable gzip and measure byte reduction |
| High client CPU after gzip | Tiny batches, weak devices, or frequent compression | Batch first, compress only sufficiently large payloads |
| Frequent TCP/TLS handshakes | Client re-instantiated often | Use long-lived client, HTTP pool |
| Server/proxy closes idle connections | Mismatched idle timeouts | Align timeouts, handle clean reconnects |
| 413 | Batch exceeds body limit | Split batches by lines and bytes |
| 400 after gzip | Body not actually compressed or missing header | Verify gzip file and `Content-Encoding` |
| Timeouts on large batches | Short client timeout, slow server/storage | Measure each phase, shrink batch, or tune timeouts |
| Retry spikes | Overload, bad network, mismatched timeouts | Backoff+jitter, lower concurrency, inspect server |
| Out-of-order batches | `concurrent_writes > 1` | Lower concurrency if ordering is required |
| Telegraf drops metrics when DB down | Buffer full or memory buffer lost on restart | Size buffer carefully, consider disk buffer |
| Duplicate data after retries | Server may have written before client timed out | Stable timestamp/identity, verify semantics |

## 11. Practice: gzip and connection reuse with InfluxDB 2.x

Assume InfluxDB OSS 2.x runs at `http://127.0.0.1:8086`, org `lab-org`, bucket `telemetry_raw`, with a write-only token. Do not apply changes in production.

### Step 1 — Create a line protocol batch

```bash
cat > sensors.lp <<'EOF'
environment,site=hn,device_id=s01 temperature_c=28.1,humidity_pct=60.2 1735689600000000000
environment,site=hn,device_id=s02 temperature_c=28.4,humidity_pct=59.8 1735689600000000000
environment,site=hn,device_id=s03 temperature_c=28.8,humidity_pct=61.0 1735689600000000000
environment,site=hn,device_id=s04 temperature_c=29.0,humidity_pct=59.5 1735689600000000000
EOF

wc -c sensors.lp
gzip -c sensors.lp > sensors.lp.gz
wc -c sensors.lp.gz
gzip -t sensors.lp.gz
```

### Step 2 — Send the gzipped batch

```bash
test -n "$INFLUX_TOKEN"

curl --fail --show-error \
  --request POST \
  'http://127.0.0.1:8086/api/v2/write?org=lab-org&bucket=telemetry_raw&precision=ns' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Content-Encoding: gzip' \
  --data-binary @sensors.lp.gz
```

The v2 API normally returns `204` when accepted. Sample data uses a fixed 2025-01-01 timestamp; the lab bucket must have long enough retention and queries must cover that date. If the bucket retains only a few days, replace timestamps with recent ones inside retention and adjust queries accordingly.

### Step 3 — Configure Telegraf batch + gzip

```toml
[agent]
  interval = "10s"
  flush_interval = "10s"
  flush_jitter = "2s"
  metric_batch_size = 5000
  metric_buffer_limit = 20000

[[inputs.cpu]]
  percpu = false
  totalcpu = true

[[outputs.influxdb_v2]]
  urls = ["http://127.0.0.1:8086"]
  token = "$INFLUX_TOKEN"
  organization = "lab-org"
  bucket = "telemetry_raw"
  content_encoding = "gzip"
  timeout = "15s"
  concurrent_writes = 1
```

Run `telegraf --config /path/to/telegraf.conf --test` to inspect input metrics; then run the real agent in the lab, check logs, and query measurement `cpu` to verify end-to-end delivery. `--test` mode does not prove outputs wrote successfully.

### Step 4 — Record measurements

| Metric | Uncompressed | Gzip |
|---|---:|---:|
| Point count |  |  |
| Uncompressed payload (bytes) |  |  |
| Wire payload (bytes) |  |  |
| Client CPU (%) |  |  |
| Server CPU (%) |  |  |
| Request p95 (ms) |  |  |
| Throughput (points/s) |  |  |
| Errors/retries |  |  |

Do not fill in fabricated numbers. Run enough iterations and document machine/network specs for valid comparison.

### Step 5 — Verify connection reuse

In a Go application, create one client at startup, send multiple batches through the same instance, and flush/close on shutdown. Observe connection and TLS handshake counts via client/proxy metrics or traces. Never instantiate a client inside the point-sending loop.

## 12. Self-check questions

1. **Does gzip alter line protocol syntax?** No, it only compresses the request body.
2. **Which header marks a gzipped body?** `Content-Encoding: gzip`.
3. **Should Content-Type change to application/gzip?** No; line protocol remains `text/plain; charset=utf-8`.
4. **Why batch before gzipping?** Many lines share repeating strings, yielding better compression and cutting request overhead.
5. **Is a 5,000-line batch a hard limit?** No, it is a starting point in 2.x optimization guides; always measure payloads and latency.
6. **Is `metric_batch_size` measured in bytes?** No, it counts metrics; actual bytes depend on schema/serializer.
7. **Why avoid creating a Go client per point?** You lose connection pooling and increase handshake and socket overhead.
8. **Does an expired client timeout prove the server did not write?** No; the response may be lost after server processing.
9. **What does InfluxDB 2.x `http-write-timeout` limit?** Writing the response; distinct from `storage-write-timeout` for storage engine writes.
10. **Does increasing `concurrent_writes` preserve ordering?** No; with two or more concurrent writes, cross-request ordering is not guaranteed.
11. **Is gzip always faster?** No, it saves bytes at the cost of CPU; benchmark it.
12. **Does InfluxDB 3 Core accept gzip?** Yes, `/api/v3/write_lp` supports `Content-Encoding: gzip`.

## 13. Official product documentation

- [InfluxDB OSS 2.x — Optimize writes: batching, gzip, and precision](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/).
- [InfluxDB OSS 2.x — Write API and Content-Encoding](https://docs.influxdata.com/influxdb/v2/api/write/).
- [InfluxDB OSS 2.x — Server configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/).
- [Telegraf — InfluxDB v2 output plugin: timeout, gzip, HTTP/2 timeouts, concurrent writes](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/).
- [Telegraf — Common plugin options: batch, flush, and buffer](https://docs.influxdata.com/telegraf/v1/configuration/plugin-options/).
- [Telegraf — Pipeline buffering and retries](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/).
- [InfluxDB Go client — Gzip, batching, retries, and connection reuse](https://github.com/influxdata/influxdb-client-go).
- [InfluxDB 1.x — Write data and gzip](https://docs.influxdata.com/influxdb/v1/guides/write_data/).
- [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/).
- [InfluxDB 3 Core — Native write_lp API, gzip, and write responses](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).

**Remember:** group data into appropriately sized batches, apply gzip when bandwidth savings outweigh CPU cost, reuse long-lived clients/connection pools, and configure timeouts for every phase of the write path. Measure payload bytes, request latency, connections, retries, and buffers to tune settings. When a client times out, write status may be uncertain; retries must use backoff, observability, and stable point identities to avoid losing or duplicating data.
