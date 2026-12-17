# Measuring Write Throughput, Rejected Points, and Error Response Rates

> **Chapter:** Operational Monitoring  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — understand how to organize and query time-series data in InfluxDB for metrics, sensors, and events; distinguish tags, fields, timestamps, InfluxDB generations, and appropriate query languages; practice collection with Telegraf, data retention, alerting, and operational optimization.

## 1. Measurement Goals and Scope

A healthy ingest system does more than just receive many requests. It must persist the expected number of points, keep latency within bounds, reject little invalid data, and return explainable errors when writes cannot be accepted. Three questions must be answered independently:

1. **Write throughput:** How many requests, lines/points, and bytes does the system receive per second?
2. **Rejected points:** How many lines/points are not accepted, what is the ratio, for what reason, and at which step do rejections occur?
3. **Error response rate:** How many write requests return HTTP/gRPC errors, what error types occur, on which node/endpoint are they rising, and for how long?

These three metric groups are related but not interchangeable. A request may return HTTP 400/422 due to a partial write while the valid portion of the batch is still persisted. Conversely, a request may return 204 while the system still falls short of expected ingest throughput because clients send too little data or overly small batches.

### 1.1. Terminology and Units

| Metric | Unit | Meaning |
| --- | --- | --- |
| Write request rate | requests/second | Number of HTTP/gRPC write requests processed |
| Incoming line rate | lines/second | Number of line protocol lines sent/received |
| Accepted point rate | points/second | Number of points accepted and successfully written |
| Rejected point rate | points/second | Number of points/lines rejected per API semantics |
| Write byte rate | bytes/second or MiB/second | Payload volume entering the write path |
| Write latency | ms or s | Time from when the client sends the request until receiving the response |
| Request error rate | % failed requests | Share of write requests returning an error response out of total write requests |
| Point rejection ratio | % rejected points/lines | Rejected points/lines out of total attempted writes |

Do not conflate requests, lines, points, field values, and bytes. A single line protocol line can carry multiple fields; the number of field values can therefore exceed the number of points. Metric names in each version may count lines, points, requests, or shard writes; read `HELP`/`TYPE` and metric definitions before choosing a formula.

### 1.2. Fundamental Formulas

Over a time window:

```text
accepted_rate = accepted_points / seconds
rejected_rate = rejected_points / seconds
write_byte_rate = received_bytes / seconds

point_rejection_ratio =
    rejected_points / (accepted_points + rejected_points) * 100

request_error_ratio =
    failed_write_requests / total_write_requests * 100
```

The two ratios have different denominators. Request error ratio measures response quality at the request level; point rejection ratio measures data quality at the point/line level. If a timeout leaves the write outcome unknown, record it separately as `unknown_outcome`; do not automatically add it to rejected points.

## 2. Setting Measurement Boundaries Across the Write Path

A write travels from the data source through several layers before becoming queryable data. Observing only the server can miss errors at Telegraf or the network. Observing only the client can mistake a success response for persisted data.

```mermaid
flowchart LR
    A["Applications / sensors"] --> B["Telegraf / client library"]
    B --> C["Load balancer / TLS / network"]
    C --> D["InfluxDB HTTP or Flight endpoint"]
    D --> E["Parse + validate + schema"]
    E --> F["WAL / write buffer / shard"]
    F --> G["Persist / TSM or Parquet"]
    H["Prometheus / Telegraf scraper"] --> I["Monitoring database / Grafana"]
    D -. "/metrics, /debug/vars" .-> H
    B -. "client counters + response status" .-> I
    G -. "query verification / system metrics" .-> I
```

### 2.1. Three Mandatory Measurement Points

- **At the client/Telegraf:** number of requests sent, lines/points per batch, bytes sent, request duration, status received, retry count, and rejected line count parsed from the response.
- **At InfluxDB:** request count, HTTP status, latency, accepted/rejected line/point counters, write buffer/WAL, and persistence errors if provided by the version.
- **Post-write:** verification queries by time range or event ID to catch cases where the client received a response but data did not reach final storage.

Client instrumentation is the most reliable place to count total attempted points. Server metrics show what the server saw and processed. Do not divide a server accepted counter by a load-balancer request counter if the two differ in endpoint scope or scrape timing.

### 2.2. Choosing Time Windows

Real-time monitoring typically uses 1–5 minute windows to detect spikes; trend dashboards use 15 minutes, 1 hour, and 24 hours. For cumulative counters, use `rate()` to compute speed or `increase()` to compute total growth in the window. Do not divide the current counter value by process uptime when you need recent health.

When a process restarts, counters can reset. Prometheus `rate()`/`increase()` handle counter resets; manual subtraction between two scrapes can yield negative or wrong values. Use these two functions only on metrics with `TYPE` `counter`; gauges such as buffer usage or current concurrency should be read as current values, not rates. <sup>[16]</sup>

## 3. Distinguishing Throughput, Rejection, and Request Errors

### 3.1. Throughput Does Not Equal Request Count

Two systems may both handle 100 requests/second while one writes 100 lines/second and the other writes 100,000 lines/second due to batch size differences. Therefore, a dashboard needs at least three curves:

- requests/second to understand connection pressure and HTTP overhead;
- accepted lines/points/second to track actual ingest volume;
- bytes/second to spot oversized payloads, gzip changes, or network traffic spikes.

Latency should be measured on the client and via p50/p95/p99 percentiles. Averages can hide a few very slow requests. Server-side histograms are useful for analyzing distributions, while client-side latency additionally includes network, proxy, and payload serialization time.

### 3.2. Rejected Points Are Not Identical to Request Errors

A batch of 1,000 points may contain 990 valid points and 10 points with schema violations. On endpoints supporting partial writes, the server may persist the 990 points and return an error detailing the 10 rejected points. Counting only HTTP 400 would conclude all 1,000 points failed; counting only 204 responses would miss the 10 lost points.

Conversely, 401/403 authentication errors or 404 non-existent database errors usually prevent the entire request from being written. A 413 payload-too-large error can also reject the entire batch. Separate causes and semantics by endpoint.

### 3.3. Error Ratios Must Have Clear Scope

Define the request error ratio for the write endpoint:

```text
write_request_error_ratio =
    write_requests_with_error / all_write_requests
```

Create two additional ratios:

- **Client/data error ratio:** 4xx from syntax, timestamps, schema, tokens, or payloads.
- **Server/dependency error ratio:** 5xx, unavailable, timeouts, and upstream errors.

HTTP 429 in InfluxDB 3 can indicate backpressure when the write buffer is full; this signals the system is hitting capacity limits and should not be lumped together with client syntax errors. HTTP 400/422 from partial writes should be measured separately from 400 errors that reject an entire batch. <sup>[12]</sup>

## 4. HTTP Responses and Write Semantics by Version

| Version/Endpoint | Success | Partial Rejection | Full-Request Failure and Notes |
| --- | --- | --- | --- |
| InfluxDB 1.x `/write` | Usually `204` | May return partial write error; inspect response and `_internal` counters | `4xx`/`5xx` and timeouts must be classified separately; `writeDrop` also includes timestamps outside retention policy |
| InfluxDB 2.x OSS `/api/v2/write` | `204` when entire batch written | `422 Unprocessable Entity`; valid points remain queryable | `400` malformed line rejects entire batch; `401`, `404`, `413`, `500`, `503` carry distinct meanings |
| InfluxDB 2.x Cloud (TSM) | `2xx` may only mean request validated and queued | Points may be rejected asynchronously after response; inspect `_monitoring.rejected_points` | Do not treat 2xx as proof data is immediately queryable |
| InfluxDB 3 Core `/api/v3/write_lp` | `204` when all lines ingested | Default `accept_partial=true`: `400` with rejected lines, valid lines still ingested; body lists up to 100 rejected points | `accept_partial=false` rejects entire batch; `422` for certain schema limits |
| InfluxDB 3 v2-compatible `/api/v2/write` | `204` | Partial writes not supported; `accept_partial` ignored | A single bad line rejects the entire batch |

In InfluxDB 2.x OSS, writes are synchronous: the response reflects the final outcome and written data is queryable. In InfluxDB Cloud TSM, writes are asynchronous: a 2xx response confirms the request was queued, not that every point persisted. InfluxDB 3 Core writes are normally synchronous; `no_sync=true` skips waiting for WAL sync and reduces durability guarantees. <sup>[3], [6], [7], [8], [9], [10]</sup>

### 4.1. Key HTTP Status Codes

| Status | Interpretation When Monitoring Writes | Response |
| --- | --- | --- |
| `204` | Batch succeeded per endpoint semantics | Count successful request; still verify freshness and queryability as required |
| `400` | Syntax error or partial write depending on endpoint | Read response body, count rejected lines/points, and classify reason |
| `401` / `403` | Token missing, invalid, or insufficient permissions | Check secret, scope, and database/bucket permissions |
| `404` | Database/bucket/resource does not exist | Check target configuration and provisioning |
| `413` | Payload too large | Reduce batch size or adjust request limits carefully |
| `422` | InfluxDB 2.x partial semantic rejection; InfluxDB 3 may indicate schema limit | Classify by version/endpoint and response body |
| `429` | Backpressure/rate limit; InfluxDB 3.12+ may reject when WAL buffer is full | Reduce concurrency, back off, and monitor buffer/flush |
| `500` | Internal server error | Inspect logs and dependencies; track rate/duration |
| `503` | Temporarily not accepting writes | Respect `Retry-After`, back off, and monitor availability |

### 4.2. Do Not Infer Rejected Point Counts from HTTP Status Alone

HTTP status indicates only the request-level outcome. For partial writes, inspect the response body. InfluxDB 3 Core returns detailed entries for up to 100 rejected points; do not treat the list length as the total rejected point count if the response message indicates a higher total. InfluxDB 2.x response bodies include codes and messages explaining rejections. In Cloud TSM, use the `rejected_points` measurement in `_monitoring` to observe asynchronous rejections. <sup>[6], [7], [9], [10]</sup>

## 5. Measuring the Write Path in InfluxDB 1.x

InfluxDB 1.x records internal runtime/performance metrics in the `_internal` database. The `write` measurement describes writes at the data node; `httpd` describes the HTTP server; `shard` reports storage shard outcomes. Counters can reset when the process restarts, so use a time-window derivative when computing rates. <sup>[1]</sup>

### 5.1. Choosing the Right Fields

| Measurement.field | What It Counts | Used to Measure |
| --- | --- | --- |
| `write.pointReq` | Point requests that passed initial parse/auth checks | Inbound point rate after initial validation |
| `write.req` | Batch write requests reaching the node | Batch request rate |
| `write.writeOk` | Batches written at the required consistency level | Batch success rate |
| `write.writeError` | Batches failing to write due to local/remote shard errors | Write failure count |
| `write.writeDrop` | Requests dropped because timestamps fall outside retention policy | Rejection/drop due to retention |
| `write.writeTimeout` | Requests not completing within write timeout | Write timeout count |
| `write.writePartial` | Batches written to at least one node without meeting consistency (Enterprise) | Partial/consistency failures |
| `httpd.pointsWrittenOK` | Points accepted and persisted by the HTTP write endpoint | HTTP accepted/persisted points |
| `httpd.pointsWrittenFail` | Points accepted by the HTTP write endpoint that failed to persist | Storage failure after HTTP acceptance |
| `httpd.pointsWrittenDropped` | Points dropped by the storage engine | Points dropped |
| `httpd.writeReq` / `writeReqBytes` | HTTP write requests and received line protocol bytes | Request rate and byte throughput |
| `httpd.writeReqDurationNs` | Cumulative wall time processing HTTP write requests | Cumulative latency; take delta over interval |
| `httpd.clientError` / `serverError` | HTTP 4xx / 5xx responses | Overall request error rate |
| `shard.writePointsOk` | Points successfully written to a shard | Accepted points per shard |
| `shard.writePointsErr` / `writePointsDropped` | Points/requests experiencing shard errors or drops | Storage errors/drops; read HELP for exact definition |

Do not treat `write.writeError` as the count of rejected points: it counts failed batches. Also do not treat `write.pointReq` as persisted points; it increments after initial checks, before completing the full write path. <sup>[1]</sup>

### 5.2. Computing Point Throughput with InfluxQL

InfluxData documentation uses `derivative(pointReq, 1s)` to compute point requests per second:

```sql
SELECT derivative(pointReq, 1s) AS points_per_second
FROM "monitor"."write"
WHERE time > now() - 5m
```

Run against the `_internal` database. To track points actually persisted on the HTTP path, observe the delta of `httpd.pointsWrittenOK`; to detect failures after acceptance, monitor `httpd.pointsWrittenFail` and `httpd.pointsWrittenDropped`. Measurements may appear only after the corresponding subsystem has run. <sup>[1], [2]</sup>

### 5.3. Computing Request Error Rate and Latency

```sql
SELECT
  derivative(req, 1s) AS http_requests_per_second,
  derivative(clientError, 1s) AS http_4xx_per_second,
  derivative(serverError, 1s) AS http_5xx_per_second,
  derivative(writeReq, 1s) AS write_requests_per_second,
  derivative(writeReqBytes, 1s) AS write_bytes_per_second,
  derivative(writeReqDurationNs, 1s) AS write_duration_ns_per_second,
  derivative(writeReqDurationNs, 1s) /
    derivative(writeReq, 1s) AS average_write_request_duration_ns
FROM "monitor"."httpd"
WHERE time > now() - 5m
```

`writeReqDurationNs` is the cumulative duration of HTTP write requests in the interval; dividing the duration delta by the write request delta estimates average latency in the window (meaningful only when write requests occurred in that window). This is not p95/p99. The `httpd.clientError` and `httpd.serverError` fields count server-wide HTTP errors and cannot be filtered solely to `/write`; use `write.writeError`/`write.writeTimeout` for batch writes at the storage layer or instrument statuses at the client/proxy for a write-specific request error ratio. If percentiles are needed, collect latency histograms from the proxy/client or a metrics system supporting histograms.

### 5.4. Warning About _internal Overhead

By default, InfluxDB 1.x stores system monitoring data in `_internal` with a 7-day default retention. For InfluxDB Enterprise in production, InfluxData recommends deploying a separate InfluxDB OSS monitoring instance and installing Telegraf input/output on each cluster node to ship metrics to it. You can set `store-enabled=false` on the monitoring instance itself to avoid storing the monitor's own internal metrics. Telegraf can read `/debug/vars` to collect runtime statistics. <sup>[2]</sup>

Example Telegraf configuration reading InfluxDB 1.x runtime variables:

```toml
[[inputs.influxdb]]
  urls = ["http://influxdb-v1:8086/debug/vars"]

[[outputs.influxdb_v2]]
  urls = ["http://monitoring-influxdb:8086"]
  token = "$MONITORING_TOKEN"
  organization = "ops"
  bucket = "influxdb-v1-internal"
```

The input plugin reads JSON runtime statistics; the output sends them to a separate monitoring instance. If auth is enabled for debug endpoints, configure appropriate credentials for Telegraf and restrict network access to the database node. <sup>[2]</sup>

## 6. Measuring the Write Path in InfluxDB 2.x OSS

InfluxDB OSS 2.x exposes `GET /metrics` in Prometheus exposition format. Every metric includes `HELP`, `TYPE`, and labels; check `TYPE` to see whether it is a counter, gauge, or histogram before building dashboards. <sup>[4]</sup>

### 6.1. HTTP Request Count and Latency

Key metrics:

- `http_api_requests_total`: counter of HTTP requests; samples carry labels such as `path`, `method`, `response_code`, and `status`.
- `http_api_request_duration_seconds`: histogram of HTTP request processing duration.
- `http_write_user_request_bytes`: counter of write bytes by user/endpoint, available starting in OSS 2.10 and requiring `http-user-write-bytes-enabled`.

PromQL examples:

```promql
# Write requests per second
sum(rate(http_api_requests_total{path="/api/v2/write"}[5m]))

# 4xx/5xx write request ratio
sum(rate(http_api_requests_total{
  path="/api/v2/write",
  status=~"4XX|5XX"
}[5m]))
/
sum(rate(http_api_requests_total{
  path="/api/v2/write"
}[5m]))

# p95 HTTP API request duration (seconds)
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_api_request_duration_seconds_bucket{
      path="/api/v2/write"
    }[5m])
  )
)
```

Route/label names may vary across endpoints or releases. Before using a query, inspect an actual sample from `/metrics` and substitute the exact labels/paths emitted by the server. Do not lump all HTTP API requests into write request rate.

### 6.2. Point Throughput and Rejected Points

InfluxDB OSS 2.x provides storage writer histograms:

| Metric | Meaning |
| --- | --- |
| `storage_writer_req_points` | Number of points in shard write requests |
| `storage_writer_ok_points` | Number of points in successful shard write requests |
| `storage_writer_dropped_points` | Number of points dropped due to partial writes |
| `storage_writer_err_points` | Number of points belonging to failed shard write requests |
| `storage_writer_timeouts` | Number of timed-out shard write requests |
| `storage_cache_writes_dropped` | Number of cache writes with rejected points |
| `storage_cache_writes_err` | Number of failed cache writes, including writes with dropped points |

For histograms, the `_sum` suffix represents total observed points; `_count` represents observed write requests. Examples:

```promql
# Successful points per second
sum(rate(storage_writer_ok_points_sum[5m]))

# Requested points per second
sum(rate(storage_writer_req_points_sum[5m]))

# Points dropped by partial writes per second
sum(rate(storage_writer_dropped_points_sum[5m]))

# Rejection ratio at the shard writer
sum(rate(storage_writer_dropped_points_sum[5m]))
/
(
  sum(rate(storage_writer_ok_points_sum[5m]))
  +
  sum(rate(storage_writer_dropped_points_sum[5m]))
)
```

This is the ratio at the shard writer; it does not necessarily include requests rejected before reaching the shard such as auth failures, malformed requests, or non-existent resources. For an end-to-end write-path ratio, combine client-side attempted/rejected counters with HTTP status and storage metrics. Do not add `storage_writer_err_points_sum` to dropped points unless you know whether the two sets overlap; shard write errors and partial point rejections are distinct concepts. <sup>[5]</sup>

### 6.3. Interpreting Responses and Cloud TSM

On InfluxDB OSS 2.x:

- `204`: all data in the batch was written and is queryable.
- `400`: malformed line; the entire batch was rejected.
- `422`: some or all points were rejected due to semantic errors such as schema conflict/retention; non-rejected points remain queryable.
- `503`: server temporarily not accepting writes; the response may include `Retry-After`.

Therefore, when 422 alerts rise, inspect the response body and compare against `storage_writer_dropped_points_sum`. If 400 rises while dropped points stay flat, the error may be occurring before the storage writer. <sup>[6]</sup>

On InfluxDB Cloud TSM, a 2xx response may confirm only that data was queued. Cloud provides the `rejected_points` measurement in the `_monitoring` bucket to view points rejected later. Entries have a `reason` tag; parse errors typically use the `error` field, while type/schema conflicts use the `count` field. A line with multiple rejected fields may emit one entry per field, so entry count does not equal the number of rejected line protocol lines. Do not apply OSS 2.x synchronous assumptions to Cloud TSM. <sup>[7]</sup>

### 6.4. Telegraf Scraping /metrics

You can use Telegraf `inputs.prometheus` to collect endpoint metrics and write them to a separate monitoring database:

```toml
[[inputs.prometheus]]
  urls = ["http://influxdb-v2:8086/metrics"]
  metric_version = 2

[[outputs.influxdb_v2]]
  urls = ["http://monitoring-influxdb:8086"]
  token = "$MONITORING_TOKEN"
  organization = "ops"
  bucket = "influxdb-internal"
```

This example assumes Telegraf can reach the endpoint and the output token is loaded securely via secrets/environment. In InfluxDB 2.x, the metrics endpoint requires a Bearer token when authentication is configured. Do not write metrics back into the measured instance itself if the goal is to reduce load and keep monitoring independent.

## 7. Measuring the Write Path in InfluxDB 3 Core and Enterprise

InfluxDB 3 exposes a Prometheus `/metrics` endpoint. In Enterprise, ingest nodes handle writes and are the nodes to scrape for ingest telemetry. Cluster documentation uses `http_requests_total` to count write requests by endpoint; metric families for lines/bytes/rejections vary by storage engine and release. <sup>[11]</sup>

### 7.1. Metric Families to Look For

| Metric Family from Docs/Release Notes | Meaning | Scope |
| --- | --- | --- |
| `http_requests_total` | HTTP request count | Request rate; filter to write endpoints |
| `grpc_requests*` | gRPC request metrics | Separated from HTTP in newer releases |
| `influxdb3_write_lines` | Written line count | Parquet storage engine and write metrics family |
| `influxdb3_write_lines_rejected` | Rejected line count | Rejected line throughput |
| `influxdb3_write_bytes` | Written byte count | Byte throughput |
| `influxdb3_ingest_lp_bytes_received` | Line protocol bytes received at ingest | Upgraded storage engine |
| `influxdb3_ingest_pre_snapshot_buffer_*` | Pre-snapshot buffer | Upgraded storage engine |
| `influxdb3_ingest_pre_wal_flush_buffer_*` | Pre-WAL-flush buffer | Upgraded storage engine |
| `influxdb3_ingest_write_concurrency` | Write concurrency | Upgraded storage engine |
| `influxdb3_write_timestamp_rejections_total` | Lines rejected for timestamps outside configured bounds | Upgraded storage engine when write timestamp bounds are enabled |

Metric families and labels vary across versions/engines. Release notes list family names; `/metrics` on the running node is the final authority for exact sample names, `HELP`, `TYPE`, and labels. Start with:

```bash
curl -s http://localhost:8181/metrics |
  grep -E 'http_requests_total|grpc_requests|influxdb3_write_lines|influxdb3_write_bytes|influxdb3_ingest_|write_timestamp_rejections'
```

If the server requires auth, include a Bearer token per your configuration; never store tokens directly in scripts or shell history.

### 7.2. Request Rate and Error Rate

InfluxDB 3 Enterprise documentation uses `http_requests_total` to inspect request counts per endpoint. Example:

```bash
curl -s http://localhost:8181/metrics |
  grep 'http_requests_total.*write'
```

When ingesting metrics into Prometheus, filter by the write API route template. Newer releases use `path`/`method_path` labels by route template, such as `/api/v3/write_lp` or `/api/v2/write`; unrecognized paths may be grouped as `other`. Inspect actual labels from the exposition before writing selectors.

Illustrative PromQL examples (adjust selectors for status/path labels present in your running version):

```promql
# HTTP write requests per second
sum(rate(http_requests_total{method_path=~".*write.*"}[5m]))

# HTTP write error ratio: 4xx and 5xx responses
sum(rate(http_requests_total{
  method_path=~".*write.*",
  status=~"4..|5.."
}[5m]))
/
sum(rate(http_requests_total{
  method_path=~".*write.*"
}[5m]))
```

If the exposition lacks a `status` label, use client-side status counters or proxy/load balancer metrics to compute the request error ratio. Never guess label names; a mismatched label selector returns an empty series and misleads dashboards into showing zero errors.

### 7.3. Point/Line and Byte Throughput

Using counter metrics for lines/bytes exported on the node:

```promql
# Line rate; use the exact counter sample name from /metrics
sum(rate(influxdb3_write_lines[5m]))

# Rejected line rate
sum(rate(influxdb3_write_lines_rejected[5m]))

# Incoming bytes per second
sum(rate(influxdb3_write_bytes[5m]))
```

These selectors illustrate metric families mentioned in release notes. If the actual endpoint exports samples with a `_total` suffix, use that exact sample name in PromQL. Confirm `# TYPE` is `counter` before applying `rate()`; if a metric is a gauge, do not apply rate.

Line-based rejection ratio can be calculated as:

```promql
sum(rate(influxdb3_write_lines_rejected[5m]))
/
(
  sum(rate(influxdb3_write_lines[5m]))
)
```

Use this formula only when `write_lines` represents total attempted lines and `write_lines_rejected` is a subset of that same total. If `write_lines` counts only successful lines, use `accepted + rejected` as the denominator. On the write client, the safest approach is to count attempted lines, accepted lines, and rejected lines from each response and emit three separate counters.

### 7.4. Version and Storage-Engine Caveats

- InfluxDB 3 Enterprise 3.11+ uses the upgraded storage engine by default for new clusters; older clusters may still run the Parquet engine. Choose metric families by engine rather than applying one engine's metrics to the other.
- Release 3.11.5 removed the `db` label from metric families such as `influxdb3_write_lines`, `influxdb3_write_lines_rejected`, `influxdb3_write_bytes`, and the `influxdb3_ingest_*` family. Dashboards/alerts still grouping by `db` will show no data; do not assume per-database breakdown is available on these releases.
- Newer releases separate `http_requests*` and `grpc_requests*`; previously both families could count every request. Do not sum both families if they reflect the same traffic.
- `influxdb3_write_timestamp_rejections_total` counts only rejections caused by the two past/future timestamp bound options, not all rejected points.
- Starting in InfluxDB 3.12, `--wal-max-buffered-writes` is enforced; when the buffer reaches its limit, writes can return HTTP 429 until flushes free space. Monitor 429s alongside WAL/buffer metrics and apply bounded backoff.

These details directly affect dashboards after upgrades. Document version, edition, storage engine, and metric labels in your runbook; inspect fresh samples after every upgrade. <sup>[12], [13]</sup>

## 8. Counting Attempted/Accepted/Rejected on the Client

Server metrics do not always provide a single unified counter covering all lines rejected before storage. Clients or write gateways should emit their own counters for reconciliation:

| Recommended Application Metric | Type | When Incremented |
| --- | --- | --- |
| `influx_write_requests_total` | Counter | Every write request sent |
| `influx_write_requests_succeeded_total` | Counter | Fully successful response per endpoint semantics |
| `influx_write_requests_failed_total` | Counter | Fully failed request |
| `influx_write_lines_attempted_total` | Counter | Total lines in the batch before sending |
| `influx_write_lines_accepted_total` | Counter | Lines confirmed ingested |
| `influx_write_lines_rejected_total` | Counter | Rejected lines read from response or async processing result |
| `influx_write_outcome_unknown_total` | Counter | Timeout/disconnect where how much the server wrote is unknown |
| `influx_write_request_duration_seconds` | Histogram | Time from send until response handling completes |
| `influx_write_request_bytes_total` | Counter | Payload bytes sent |
| `influx_write_retries_total` | Counter | Retry attempts |

Attach low-cardinality labels: `cluster`, `node`, `endpoint`, `status_class`, `result`, and `reason` from a bounded set of values. Do not attach device IDs, tokens, raw line protocol, request IDs, free-form error messages, or query text as labels; such values cause unbounded time-series growth and push backpressure onto the monitoring system itself.

### 8.1. Handling Partial Writes on the Client

Pseudocode:

```text
attempted = count_lines(batch)
request_bytes = byte_length(batch)
start_timer()

response = send_write(batch)

if response is full_success:
    accepted += attempted
else if response is partial_write:
    rejected_count = parse_rejected_line_count(response.body)
    accepted += attempted - rejected_count
    rejected += rejected_count
else if response proves full_rejection:
    rejected += attempted
else:
    unknown_outcome += attempted

observe_request_duration()
```

This is conceptual logic; the parser must follow the response contract of the exact API/version. If the response body returns at most 100 line details, use the total rejection count from the message/metadata if available; never equate the number of listed lines with total rejections. If a timeout occurs after the server may have received the request, mark the outcome unknown and reconcile using stable event IDs/timestamps before retrying.

### 8.2. Telegraf Scraping Metrics Endpoints

Telegraf can scrape Prometheus exposition using `inputs.prometheus`. For column-oriented destinations such as InfluxDB 3, `metric_version = 2` stores samples under the `prometheus` measurement, labels as tags, and metric names as fields; `url_tag` records the source endpoint. <sup>[14]</sup>

```toml
[[inputs.prometheus]]
  urls = [
    "http://influxdb3-ingest-01:8181/metrics",
    "http://influxdb3-ingest-02:8181/metrics"
  ]
  metric_version = 2
  url_tag = "instance"

[[outputs.influxdb_v2]]
  urls = ["http://monitoring-influxdb:8086"]
  token = "$MONITORING_TOKEN"
  organization = "ops"
  bucket = "influxdb-observability"
```

This is an example Telegraf v2 output sending to a separate monitoring InfluxDB. If the monitoring backend is InfluxDB 3, select the corresponding output plugin (e.g., `outputs.influxdb_v3`) and configure database/token per your installed Telegraf version. Do not scrape an endpoint not permitted by token or network policy; never disable TLS verification to work around certificate errors.

## 9. Dashboards and Alerts

Dashboards should share a single time range, consistent node/cluster scope, and clearly separate requests, points/lines, and bytes. A practical layout includes:

| Panel | Chart | Operational Question |
| --- | --- | --- |
| Write request rate | requests/s by endpoint | Are requests rising or dropping abnormally? |
| Accepted line/point rate | points/s or lines/s | Is the server persisting the expected throughput? |
| Rejected line/point rate | rejects/s and reject ratio | Are source data or schemas having issues? |
| Write byte rate | MiB/s | Have payloads or compression changed? |
| Write latency | p50/p95/p99 | Are senders slowing down or timing out? |
| HTTP status distribution | 2xx/4xx/5xx/429/503 | Are errors client-side, backpressure, or server-side? |
| Retries and unknown outcomes | retries/s, unknown/s | Are clients amplifying load or losing responses? |
| WAL/buffer/flush | pending bytes, buffer usage, flush errors | Is ingest accumulating a backlog? |
| Data freshness | now - max(timestamp) | Is data still arriving on time? |

### 9.1. Sample PromQL for InfluxDB 2.x

```promql
# Successful shard points per second
sum(rate(storage_writer_ok_points_sum[5m]))

# Rejected points per second (partial writes)
sum(rate(storage_writer_dropped_points_sum[5m]))

# p95 write HTTP latency
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_api_request_duration_seconds_bucket{
      path="/api/v2/write"
    }[5m])
  )
)

# HTTP 5xx ratio on write endpoint
sum(rate(http_api_requests_total{
  path="/api/v2/write",
  status="5XX"
}[5m]))
/
sum(rate(http_api_requests_total{
  path="/api/v2/write"
}[5m]))
```

These examples reflect metrics/labels documented for OSS v2. If your version emits status classes under a different label or uses a different path route template, update selectors based on actual samples. Rejected point ratio can come from the dropped points histogram; request error ratio comes from HTTP statuses. Keep the two panels separate. <sup>[5]</sup>

### 9.2. Reference Alert Rules

The thresholds below are starting points only; calibrate to your baseline, SLOs, and workload:

| Alert | Reference Condition | First Response |
| --- | --- | --- |
| Rejection ratio elevated | > 0.5% for 5–10 minutes with sufficient sample volume | Group by reason; check schema, timestamps, retention, and payloads |
| Write 5xx elevated | > 1% for 5 minutes | Check server logs, CPU, disk, network, and dependencies |
| Persistent 429/503 | Present continuously across multiple scrapes | Reduce concurrency, back off; check WAL buffer and service availability |
| High p95 write latency | Continuously exceeds write SLO | Compare client/server latency, batch size, I/O wait, and thread utilization |
| Abnormal throughput drop | Below baseline while sources still produce data | Check Telegraf, queues, connection pools, and ingest nodes |
| Data freshness exceeded | Latest timestamp lags beyond allowed ingest cycle | Distinguish silent source from congested pipeline/server |
| Unknown outcomes/retries rising | Timeouts/disconnects rising above baseline | Reconcile event IDs before replay; find network/server cause |

Do not fire alerts on a single failed request. Use hold durations (`for`), minimum request volumes, and multiple windows to curb false positives while still logging individual failures for investigation.

## 10. Classifying Rejected Points and Root-Cause Investigation

Rejected points typically stem from source data, schema, or policy. Classify using a bounded set of reasons rather than storing full error messages as metric labels.

| Cause Category | Common Signs | How to Check |
| --- | --- | --- |
| Line protocol parse error | 400 or rejected lines; missing commas/spaces/bad escaping | Get line number from response, check serializer and escaping |
| Invalid timestamp/precision | Wrong timestamp unit, overflow, or out of range | Check precision parameter, timestamp source, and NTP sync |
| Schema conflict | Same field has different types across batches/series | Compare schema/field types and producer versions |
| Retention violation | Point older than retention lower bound or outside policy | Check retention period, timestamps, and clock drift |
| Explicit schema violation (InfluxDB 3) | Database explicit schema mode rejects undeclared table/column | Check table/column declarations and catalog sync across ingest nodes |
| Timestamp bounds (InfluxDB 3 upgraded engine) | Explicit timestamp exceeds configured past/future bounds | Check `--write-timestamp-max-past` and `--write-timestamp-max-future` options |
| Payload/resource limit | 413, 429, or request rejected due to limits | Check payload bytes, batch size, WAL buffer, and concurrency |
| Auth/permission | 401/403 | Check token, scope, database/bucket permissions, and secret rotation |

### 10.1. Preserving Responses for Investigation While Redacting Data

Clients should log safe fields: timestamp, endpoint, status, batch line count, request bytes, line number, reason code, and trace/correlation ID. Never write tokens, authorization headers, or full payloads containing sensitive data into logs. If sample lines are needed for debugging, redact sensitive tags/fields and enforce short log retention.

InfluxDB 3 Core response bodies report rejected lines and messages for up to 100 rejected points. InfluxDB 2.x response messages may include total dropped points along with reasons such as retention or schema conflict. Use the total count in the response when provided; the line-detail list is solely for pinpointing errors. <sup>[6], [9], [10]</sup>

### 10.2. Timestamps and NTP

Wrong timestamp precision can place data far in the past or future, causing retention drops or timestamp bound violations. Synchronize NTP across all producer/Telegraf/InfluxDB hosts; explicitly specify precision in write clients instead of relying on defaults. InfluxDB 3 Core auto-detects precision by magnitude in some write paths, yet systems should still pass explicit precision whenever possible. <sup>[15]</sup>

### 10.3. Backpressure Is Not a Schema Rejection

HTTP 429 from a full WAL buffer or rate limit indicates the server needs time to drain backlog. Do not alter schemas to fix 429s. Reduce concurrent writers, tune batching sensibly, use jittered backoff, and monitor buffer/flush metrics. For 503, honor `Retry-After` if present in response headers; avoid retrying all requests in lockstep.

## 11. Load Testing and Metric Verification

Before adopting dashboards for SLOs, verify that metrics accurately reflect the workload. Use test data whose size, schema, tag cardinality, timestamp precision, and frequency resemble production.

### 11.1. Load Test Procedure

1. Record version/edition, storage engine, endpoint, node topology, and Telegraf/client configs.
2. Create a fixed dataset with stable field types, valid timestamps, and a few intentionally malformed batches.
3. Measure baseline under low load: requests/s, accepted points/s, bytes/s, p50/p95/p99 latency, and error/rejection ratios.
4. Increase concurrency stepwise while keeping batch size and payload constant to identify server limits.
5. Hold concurrency steady and vary batch size to compare request overhead against throughput.
6. Toggle gzip on/off on the same workload to compare byte rate, CPU, and latency.
7. Monitor 429/503s, timeouts, WAL/buffer growth, rejected points, and retry amplification.
8. Abort testing if SLO thresholds are breached or production workloads are impacted; never run error-inducing test data against production buckets/databases.
9. Query back a sample of event IDs or time ranges to verify accepted counts and freshness.
10. Save results alongside version, configs, and dashboard snapshots for post-upgrade comparisons.

InfluxDB 3 Core recommends batches of roughly 10,000 line protocol lines or 10 MB, whichever comes first; gzip can substantially improve write performance depending on workload. Treat this as a benchmarking starting point rather than a hard rule for every system. <sup>[15]</sup>

### 11.2. Counter Verification Matrix

| Test Scenario | Client Expectation | Server Expectation |
| --- | --- | --- |
| Valid batch | attempted = accepted; rejected = 0 | Write counters increment, success response |
| Partial-write batch | attempted = accepted + rejected | Rejected counter increments; response body details errors; valid part queryable |
| Completely malformed batch | attempted counted; accepted = 0 | Request errors increment; rejected/parse errors increment per endpoint |
| Unauthorized token | request failed; not counted as point rejection | 401/403 increments; storage accepted unchanged |
| Oversized payload | request failed or split into smaller batches | 413 or corresponding limit; do not assume partial write |
| Server temporarily unavailable | request failed/unknown depending on response | 503/429 or timeout; retry/backoff observed |
| Client timeout after send | outcome unknown until reconciled | Server may have received and written; do not immediately add to rejected |

### 11.3. Verifying Consistency

Within a test window, compare:

```text
client_attempted_lines
  = client_accepted_lines
  + client_rejected_lines
  + client_unknown_outcome_lines

server_accepted_points
  ≈ client_accepted_points
```

Server and client sides can diverge temporarily due to scrape intervals, async Cloud TSM, retries, duplicate writes, or differences between line and point units. Document reasons for discrepancies; never force counters to match via manual adjustments.

With Cloud TSM, wait until queues and `rejected_points` metrics stabilize before reconciling. After write timeouts, query by event ID or stable business key before resending to avoid duplicate writes.

## 12. Common Issues and Troubleshooting

| Symptom | Common Cause | Investigation Path |
| --- | --- | --- |
| Request rate rises while points/s stays flat | Small batches, many empty/small requests, or client retries | Check lines/request, bytes/request, retry rate, and client queue |
| Points/s drops, p95 latency rises | IO/WAL bottleneck, CPU parse saturation, network, or excessive concurrency | Compare client/server latency, IO utilization, WAL/buffer, and node mode |
| HTTP 400 rises, rejected counter stays low | Syntax/validation failure before storage writer or rejection metric misses endpoint | Read response body, check parser and client serializer |
| HTTP 422 rises on OSS v2 | Partial semantic rejection such as schema/retention | Read response, check `storage_writer_dropped_points` and field types |
| Cloud returns 204 but data is missing | Write queued then rejected asynchronously | Query `_monitoring.rejected_points`, check queue/freshness |
| InfluxDB 3 Core returns 400 yet new data appears | `accept_partial=true`, part of batch ingested | Read rejected line list/message; reconcile attempted/accepted/rejected |
| InfluxDB 3 returns 429 continuously | WAL buffer full or write limit/backpressure | Reduce concurrency, back off, check WAL flush and buffer usage |
| 503/timeouts rise alongside retry rate | Server/network instability; synchronized retries amplify load | Check `Retry-After`, circuit breaker, and retry policy |
| Rejections spike after producer deployment | Field types, timestamp precision, escaping, or schema changed | Compare payloads pre/post-deploy and reason codes |
| Rejections due to timestamp bounds | Clock skew or explicit timestamps too far from request time | Sync NTP; check max-past/max-future on all ingest nodes |
| Blank dashboard after 3.11.5 upgrade | Alerts still group by removed `db` label | Inspect exposition labels, remove obsolete selectors |
| Request counts drop sharply after 3.x upgrade | HTTP and gRPC metric families split; dashboard summed older family | Recompute per protocol; avoid double-counting series |
| Metrics show high accepted but queries miss data | Counter measured at earlier stage, async Cloud queue, or `no_sync` | Check write semantics, freshness, and query by event ID |

## 13. Deployment Checklist

- [ ] Documented InfluxDB version, edition, storage engine, write endpoint, and node roles.
- [ ] Confirmed `/metrics` or `_internal` is enabled and scrapeable by the monitoring identity.
- [ ] Verified actual `HELP`/`TYPE` and labels before writing PromQL.
- [ ] Tracked requests/s, lines/points/s, bytes/s, and p50/p95/p99 latency separately.
- [ ] Tracked rejected point/line rate and HTTP/gRPC request error rate separately.
- [ ] Counted attempted/accepted/rejected/unknown on the client or gateway.
- [ ] Distinguished 400 malformed, 400 partial write, 422 semantic rejection, 429 backpressure, and 5xx.
- [ ] For Cloud TSM, monitored `_monitoring.rejected_points` after 204 responses.
- [ ] For InfluxDB 1.x Enterprise production, considered a dedicated monitoring OSS instance and Telegraf forwarding.
- [ ] For InfluxDB 2.x, scraped HTTP API and storage writer metrics; used `storage_writer_*_sum` for point counts.
- [ ] For InfluxDB 3, scraped each ingest node and selected metric families matching the storage engine.
- [ ] Updated dashboards whenever metric labels/families changed after upgrades.
- [ ] Used low-cardinality labels; avoided raw errors, tokens, device IDs, or request IDs.
- [ ] Alerted on baselines/SLOs and minimum sample counts; avoided alerting on single requests.
- [ ] Load tested with production-like payloads/schemas; verified queryability and freshness.
- [ ] Used backoff/jitter for 429/503; reconciled unknown-outcome timeouts before retrying.

### Official References

1. [InfluxDB 1 OSS — _internal measurements and fields](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/): `write`, `httpd`, `shard`, and TSM metrics.
2. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/): monitor settings, `_internal`, Telegraf, and dedicated monitoring instance.
3. [InfluxDB 1 OSS — Write API](https://docs.influxdata.com/influxdb/v1/api/write/): `/write`, precision, response status, and line protocol.
4. [InfluxDB OSS v2 — Metrics endpoint](https://docs.influxdata.com/influxdb/v2/api/metrics/): `GET /metrics` and Prometheus exposition.
5. [InfluxDB OSS v2 — Internal metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/): HTTP API, storage writer, shard, and rejected-point metrics.
6. [InfluxDB OSS v2 — Write data troubleshooting](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/): status codes, partial writes, and rejected points.
7. [InfluxDB Cloud TSM — Troubleshoot write errors and rejected points](https://docs.influxdata.com/influxdb/cloud/write-data/troubleshoot/): asynchronous writes and `_monitoring.rejected_points`.
8. [InfluxDB Cloud TSM — Write API](https://docs.influxdata.com/influxdb/cloud/api/write/): response semantics and status codes.
9. [InfluxDB 3 Core — Write data troubleshooting](https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/): rejected lines, partial writes, and response bodies.
10. [InfluxDB 3 Core — v3 write_lp API](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/): `accept_partial`, `no_sync`, and write responses.
11. [InfluxDB 3 Enterprise — Configure cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/): ingest node metrics and `/metrics`.
12. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/): write/rejection metrics, timestamp bounds, and WAL behavior.
13. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/): metric labels, storage engine, and HTTP/gRPC metric changes.
14. [Telegraf — Scrape Prometheus metrics](https://docs.influxdata.com/telegraf/v1/examples/scrape-prometheus/): `inputs.prometheus` and `metric_version = 2`.
15. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/): batch size, gzip, precision, and NTP.
16. [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): rate, increase, histograms, and label selectors.

**Remember:** Effective write monitoring separates requests, points/lines, bytes, and latency; distinguishes partial rejections from request failures; reads counters appropriate to the InfluxDB generation/storage engine; and verifies post-write queryability. Whenever metrics change across releases, re-check `HELP`/`TYPE`/labels before updating dashboards and alerts.
