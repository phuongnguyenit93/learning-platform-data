# Optimizing Batch Size, Compression, and Write Concurrency

> **Chapter:** Performance Optimization  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Optimizing the time-series write path by tuning batch size and flush interval, payload compression, concurrent request/connection limits, and server-side load balancing. This lesson distinguishes InfluxDB 1.x/2.x using TSM from InfluxDB 3 Core/Enterprise, while using Telegraf as the implementation example.

## 1. Why Must Batching, Compression, and Connection Concurrency Be Tuned Together?

The time-series write path can bottleneck in many places: the producer generating points, line protocol serialization, network, HTTP connections, parser, WAL, cache/buffer, disk, or object storage. Increasing batch size can reduce HTTP requests but increases memory usage and flush wait time. Enabling gzip reduces bytes over the wire but consumes CPU for compression/decompression. Increasing concurrent requests can utilize CPU/IO better, yet can also overload the server or increase contention.

These three tuning knobs are interrelated:

- **Batch size:** number of line protocol lines/points in a single request.
- **Compression:** bytes transmitted over the network after compressing the payload.
- **Write concurrency:** number of write requests being sent/processed simultaneously; the connection pool is the supporting resource that keeps connections open for reuse.

The goal is not to push all three values to their maximum. You need to find a balance that achieves target throughput, acceptable latency, bounded memory, and zero data loss.

### 1.1. Write Path Model

~~~text
Input / Application / Telegraf
          |
          v
  Collect + Serialize
          |
          v
    Bounded Buffer
          |
          v
     Batch Builder
          |
          v
   Gzip / HTTP Client
     |  |  |  |
     +--+--+--+---- Concurrent write requests
          |
          v
      InfluxDB API
          |
          v
   Parse -> WAL/Cache -> Storage
~~~

If the producer generates data faster than the server can durably persist it, the buffer will grow. Increasing batch size or concurrency only delays the bottleneck if disk, WAL, or object storage still cannot keep up.

## 2. Batch Thresholds by InfluxDB Generation

InfluxData documentation provides different starting points by version:

| Version/engine | Documented recommended batch | How to apply |
| --- | --- | --- |
| InfluxDB 1.x OSS (TSM) | 5,000–10,000 points per batch | Start around 5,000, adjust up/down based on payload and workload |
| InfluxDB 2.x OSS/Cloud TSM | 5,000 line protocol lines | Start at 5,000 lines/request |
| InfluxDB 3 Core | 10,000 lines or 10 MB, whichever comes first | Bound simultaneously by both line count and byte size |
| InfluxDB 3 Enterprise | 10,000 lines or 10 MB, whichever comes first | Same principle, benchmark on actual edition/engine |

These are starting points, not mandatory limits or performance guarantees. A 5,000-line batch of small points may be only a few hundred KB; a 5,000-line batch containing large string fields can weigh tens of MB. For InfluxDB 3, the 10 MB threshold prevents oversized batches even when line count has not reached 10,000.

## 3. Understanding Batch Size, Flush Interval, and Request Size

### 3.1. Batch Size Is Point Count, Not Series Count

A batch consists of multiple line protocol lines sent in the same request, with each line representing one point. Lines can belong to different measurements/tables, series, tag sets, and timestamps. You do not need to group everything into the same measurement to batch.

Example:

~~~text
cpu,host=server-01,region=west usage=0.72 1735689600000000000
cpu,host=server-02,region=west usage=0.64 1735689600000000000
memory,host=server-01,region=west used_percent=71.2 1735689600000000000
temperature,site=plant-a,device=pump-07 value=38.4 1735689600000000000
~~~

The four lines above form a single batch of four points, despite spanning three measurements and multiple tag sets.

### 3.2. Small Batches vs. Large Batches

| Small batches | Large batches |
| --- | --- |
| Low batching wait latency | Fewer requests for the same point count |
| Higher HTTP/header/connection overhead | Better network and parser efficiency up to a point |
| Useful for sparse data or fast-response requirements | Useful for continuous, high-throughput ingest |
| Less memory per request | Higher memory consumption on producer, proxy, and server |
| Can increase CPU/network overhead | Can increase tail latency and easily exceed request-size limits |

If data arrives unevenly, setting only a large batch size can leave older points waiting too long. Combine it with a flush interval to cap maximum wait time.

### 3.3. Flush Interval

The flush interval is the maximum duration between batch sends when a batch is not yet full. A request is typically dispatched when either the batch size or the flush interval is reached, whichever occurs first.

- Short flush interval: reduces wait time but creates more smaller batches.
- Long flush interval: increases the chance of filling larger batches but increases ingest latency and the amount of data sitting in buffers.
- If the flush interval is much larger than the dashboard display SLA, users may see stale data even though the server writes fast.

### 3.4. Calculating Batch Fill Time

If a producer steadily generates R points/second and batch size is B, the approximate time to fill a batch is:

\[
T_{fill} = \frac{B}{R}
\]

For example, 2,000 points/second with a batch size of 5,000 takes about 2.5 seconds to fill. If the flush interval is 1 second, each request typically contains only around 2,000 points, not 5,000. This calculation prevents setting a large batch size paired with a flush interval too short for the batch to ever fill.

### 3.5. Limiting by Bytes

Set an additional byte payload limit to prevent a batch with few lines from growing too large when each line is heavy. You can estimate:

\[
Payload_{raw} \approx \sum_{i=1}^{N} bytes(line_i) + (N-1)
\]

The N-1 term accounts for newline characters separating lines. Gzipped size is usually smaller than raw payload, though request limits at a reverse proxy/load balancer may apply to the compressed or uncompressed body depending on where decompression happens.

## 4. Compression: Distinguishing Wire Compression and Storage Compression

Two compression mechanisms are commonly confused:

1. **Wire compression:** the client compresses the HTTP request body, typically with gzip; the server decompresses it before parsing line protocol.
2. **Storage compression:** the storage engine encodes/compacts data into its internal storage format. This is internal InfluxDB work and is not toggled by the HTTP request's gzip header.

Gzip reduces bandwidth and transmitted bytes. It does not replace TSM, Parquet, or InfluxDB 3 storage engine compression.

### 4.1. When Is Gzip Beneficial?

Gzip is usually helpful when:

- Line protocol payloads have many repeated tag keys, field keys, and strings.
- The network between Telegraf/client and server is the bottleneck.
- Many agents transmit data over WAN or bandwidth-constrained links.
- Client/server CPU has spare headroom compared to the network.

Gzip may not be beneficial when payloads are small, client CPU is weak, data is nearly random, or the server is already CPU-bound. In those cases, compression/decompression time can exceed the network time saved.

InfluxData documentation notes benchmarks achieving up to a 5x speedup with compression in certain workloads. That is a specific benchmark result, not a guaranteed factor for every system.

### 4.2. HTTP Headers Must Match the Payload

If sending a gzipped body, set:

~~~http
Content-Type: text/plain; charset=utf-8
Content-Encoding: gzip
~~~

If the body is uncompressed, use `Content-Encoding: identity` or omit the header per the API/client. Sending a gzipped body without the header causes the server to parse compressed bytes as line protocol; declaring gzip for an uncompressed body also causes errors.

### 4.3. Compressing Payloads with curl

Example for InfluxDB 2.x `/api/v2/write`:

~~~bash
cat batch.lp | gzip > batch.lp.gz

curl --request POST \
  "https://influx.example.internal/api/v2/write?org=operations&bucket=telemetry&precision=ms" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --header "Content-Encoding: gzip" \
  --data-binary @batch.lp.gz
~~~

Example for InfluxDB 3 Core `/api/v3/write_lp`:

~~~bash
gzip -c batch.lp > batch.lp.gz

curl --request POST \
  "http://localhost:8181/api/v3/write_lp?db=telemetry&precision=millisecond" \
  --header "Authorization: Bearer $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --header "Content-Encoding: gzip" \
  --data-binary @batch.lp.gz
~~~

Paths and precision names differ across endpoints. InfluxDB 3 provides `/api/v3/write_lp`, `/api/v2/write`, and `/write` for v2/v1 compatibility; when using compatibility APIs, check that endpoint's `bucket`/`db` and `precision` parameters. For new workloads on InfluxDB 3, documentation recommends using `/api/v3/write_lp`.

### 4.4. Gzip in Telegraf

Telegraf's `outputs.influxdb_v2` provides the `content_encoding` option; set it to `gzip` to compress requests. Current Telegraf documentation states the v2 output plugin uses HTTP and can be configured for gzip.

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  token = "${INFLUX_TOKEN}"
  organization = "operations"
  bucket = "telemetry"
  content_encoding = "gzip"
~~~

Telegraf's `outputs.influxdb_v3` was introduced in Telegraf 1.38.0 for InfluxDB 3 Core/Enterprise and defaults to `content_encoding = "gzip"` in the current plugin reference:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "${INFLUX_TOKEN}"
  database = "telemetry"
  content_encoding = "gzip"
~~~

Verify the Telegraf version and the exact plugin reference for the installed version before copying options. Do not assume older Telegraf releases include `outputs.influxdb_v3`.

## 5. Storage Compression in TSM and InfluxDB 3

### 5.1. InfluxDB 1.x/2.x TSM

InfluxDB 1.x and 2.x OSS/Cloud TSM use WAL, cache, and TSM files. TSM files store series data in a columnar format and compress timestamp/value blocks. The storage engine selects encoders based on data type and shape:

- Timestamps use delta encoding, scaling, and run-length/Simple8b where appropriate.
- Floats use a variant of Gorilla XOR encoding.
- Integers use ZigZag/Simple8b or run-length when values repeat.
- Booleans can be bit-packed.
- Strings use Snappy block compression.

Compaction sorts and merges data to produce TSM files better optimized for reading and compression. Operators do not manually enable gzip for TSM; instead, produce workloads with regular timestamps, stable data types, and fewer random values so the engine can leverage encoding.

### 5.2. InfluxDB 3 Core

InfluxDB 3 Core uses the Parquet storage engine. The WAL receives writes first; data becomes queryable according to Core's durability model and is then persisted into Parquet files in object storage/local object store on the engine's schedule. HTTP gzip only compresses requests in transit; it does not select the Parquet codec or alter the persistence workflow.

### 5.3. InfluxDB 3 Enterprise and Storage Engine

InfluxDB 3 Enterprise supports an upgraded storage engine alongside the Parquet engine. Current storage engine documentation describes the `.pt` format with type-specific compression, such as delta-delta/RLE for timestamps, Gorilla for floats, and dictionary encoding for low-cardinality strings. The engine and version determine storage layout; do not apply these internal specifications to Core.

### 5.4. Precision Affects Compression

If a sensor measures every second yet the client sends nanosecond timestamps, the extra precision adds no information. For TSM, timestamp deltas can be larger and harder to compress efficiently. Use the coarsest precision that still preserves business timing, such as `s` or `ms`, rather than always defaulting to `ns`.

On InfluxDB 3 Core/Enterprise, timestamps are stored internally in nanoseconds; APIs still accept appropriate precision parameters for conversion. InfluxDB 3 Core supports auto-detecting precision by magnitude on some write APIs, but production should pass precision explicitly if source data could be ambiguous.

## 6. Write Connections and Concurrent Requests

### 6.1. Distinguishing Connection Pool and Concurrency

- **Connection pool:** holds idle keep-alive connections for reuse, reducing TCP/TLS handshakes.
- **Concurrent writes:** number of write requests sent in parallel.
- **Agent count:** number of independent processes/Telegraf instances writing.
- **Server IO threads:** number of threads the server uses to accept HTTP requests/parse line protocol in InfluxDB 3 Enterprise.

Increasing `max_idle_conn` only increases the number of retained idle connections; it does not automatically make the client send more concurrent requests. Similarly, adding URLs in a Telegraf output does not mean every URL receives a share of batches in parallel; the plugin selects one URL per flush interval and fails over according to configuration.

### 6.2. When Does Increasing Concurrency Help?

Increasing concurrent requests can improve throughput when:

- The client only sends one request while the server has spare CPU/IO.
- A single batch request waits on a long network round-trip.
- There are multiple independent Telegraf agents/producers and the server has sufficient IO threads.
- Disk/WAL/object store still has headroom to absorb additional writes.

Increasing concurrency can degrade performance when:

- Server CPU or IO is already saturated.
- Batches are already large enough to saturate throughput.
- Multiple requests simultaneously update the same series/partitions, causing contention.
- Memory buffers, WAL queues, or network queues grow faster than flush speed.
- Simultaneous retries trigger a retry storm after an outage.

Start with a small concurrent request count, measure throughput and p95/p99 latency, and increase incrementally. Stop increasing when throughput plateaus while latency, queue depth, or error rates rise.

### 6.3. Write Order Can Change

When multiple requests are sent in parallel, batches may complete in a different order than the producer generated them. Telegraf's `outputs.influxdb_v2` has `concurrent_writes`, defaulting to `1` (sequential sending). Plugin documentation warns that setting it to 2 or higher means metric delivery order is no longer guaranteed.

If the application depends on business ordering, do not rely on HTTP request ordering. Attach accurate source timestamps and sequence numbers/versions in the data for reconciliation, and design consumers with appropriate semantics.

## 7. Configuring Telegraf: Batching, Buffering, and Concurrency

### 7.1. Agent-Level Batch/Flush/Buffer

Telegraf uses `metric_batch_size` and `flush_interval` to determine how many metrics each output sends and when to flush. Each output plugin has its own buffer; `metric_buffer_limit` caps the number of metrics waiting to be written successfully for that output.

~~~toml
[agent]
  interval = "10s"
  flush_interval = "5s"
  flush_jitter = "1s"
  metric_batch_size = 5000
  metric_buffer_limit = 20000
~~~

`metric_buffer_limit` should be a multiple of batch size and large enough to absorb brief outages at the ingest rate. Do not increase buffers indefinitely: large memory buffers can put pressure on RAM. Current Telegraf documentation specifies `buffer_strategy = "memory"` by default; when the buffer fills, the oldest metrics are dropped. `buffer_strategy = "disk"` writes each output's buffer to a disk-backed WAL to survive restarts/longer outages, though you must monitor buffer directory disk usage.

### 7.2. Telegraf Configuration for InfluxDB 2.x

~~~toml
[[outputs.influxdb_v2]]
  urls = ["https://influx.example.internal"]
  token = "${INFLUX_TOKEN}"
  organization = "operations"
  bucket = "telemetry"
  content_encoding = "gzip"
  timeout = "10s"
  concurrent_writes = 1
~~~

Keep `concurrent_writes = 1` as a baseline if delivery order matters or before benchmarking. Only increase to 2, 4, etc. when the server has spare resources and throughput gains are measured. When increasing, verify ordering assumptions, idempotency, and retries.

### 7.3. Telegraf Configuration for InfluxDB 3.x

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://influxdb3.internal:8181"]
  token = "${INFLUX_TOKEN}"
  database = "telemetry"
  content_encoding = "gzip"
  timeout = "10s"
  max_idle_conn = 16
  max_idle_conn_per_host = 8
~~~

`max_idle_conn` and `max_idle_conn_per_host` manage idle HTTP keep-alive connections; do not interpret them as the concurrent write request count. The current v3 plugin reference does not expose `concurrent_writes` like the v2 plugin. To increase throughput, benchmark the number of Telegraf agents/output workers and server IO thread allocation; do not add options unsupported by the plugin.

### 7.4. Multiple URLs Are Not Fan-Out

A Telegraf output plugin can accept multiple URLs for a cluster. Plugin v2/v3 documentation notes that only one URL is chosen per interval for writing; if that endpoint fails, the plugin tries another endpoint. Do not configure a URL list assuming each URL receives a portion of the batch. For clusters, use the recommended endpoint/load balancer or topology-appropriate routing.

## 8. IO Thread Count on InfluxDB 3 Enterprise

InfluxDB 3 Enterprise uses the IO runtime to serve HTTP requests, parse line protocol, and handle file operations. IO thread count affects the ability to handle multiple simultaneous writers; DataFusion threads handle queries and certain snapshot/compaction tasks depending on the storage engine.

### 8.1. Difference Between Parquet Engine and Upgraded Storage Engine

As of InfluxDB 3.11, the upgraded storage engine is the default for new clusters. Current Enterprise documentation notes:

- Parquet engine clusters (initialized on 3.10 or earlier and without a storage engine upgrade): default IO threads are typically 2 on nodes with more than 3 cores; multiple concurrent writers can bottleneck here.
- Clusters using the upgraded storage engine: IO and DataFusion runtimes default based on licensed cores; if thread counts are configured higher than the license, the server caps them and warns at startup. Documentation recommends leaving both parameters at default rather than retaining old low settings from the Parquet engine.
- At-home licenses are capped at 1 IO thread and 1 DataFusion thread.

### 8.2. Example for a Parquet Engine Cluster

Example 32-core node dedicating substantial resources to ingest:

~~~bash
influxdb3 --num-io-threads=12 serve \
  --num-datafusion-threads=20 \
  --node-id=node0 \
  --cluster-id=cluster0 \
  --object-store=file \
  --data-dir=~/.influxdb3
~~~

This is an example for a Parquet-engine cluster; do not copy this configuration onto an upgraded-engine cluster or a new 3.11+ cluster without measurements proving an override is needed. With the upgraded engine, remove old thread overrides and let the server allocate based on licensed cores.

### 8.3. WAL Flush Interval

`--wal-flush-interval` controls the flush cadence of the buffer to WAL files. The current default is 1 second; documentation recommends 100 ms for local disks when latency tuning is needed. A shorter interval reduces WAL confirmation wait time but increases I/O frequency and can create many small files; a longer interval batches more data but increases latency.

Only adjust after measuring write latency, WAL file count, disk IOPS, and durability requirements. Do not lower the interval to mask a client sending overly small batches.

### 8.4. WAL Buffer Limit and HTTP 429

On InfluxDB 3 Enterprise 3.12+, `--wal-max-buffered-writes` is enforced. When the number of write requests awaiting WAL flush hits the limit, the server returns HTTP 429 with a buffer-full message until flushing frees capacity. This is backpressure; clients should retry with backoff and jitter rather than continuously increasing concurrency.

## 9. InfluxDB 1.x/2.x Configuration and Differences

### 9.1. InfluxDB 1.x

InfluxDB 1.x `/write` accepts multiple newline-separated line protocol lines. API documentation recommends batches of 5,000–10,000 points and the coarsest feasible precision. Telegraf `outputs.influxdb` supports `content_encoding = "gzip"`; `identity` is the default in common plugin configurations.

### 9.2. InfluxDB 2.x

InfluxDB 2.x `/api/v2/write` accepts multiple line protocol lines in a single HTTP POST. Write optimization documentation recommends 5,000 lines per batch, sorting tag keys lexicographically, choosing the coarsest timestamp precision, and gzipping the request body.

Telegraf `outputs.influxdb_v2` uses gzip when `content_encoding = "gzip"` is configured; the plugin has `concurrent_writes` with a sequential default of `1`. Different client/Telegraf versions may have different defaults; verify the plugin reference for the installed version.

### 9.3. InfluxDB 3 Core and Enterprise

InfluxDB 3 supports multiple write endpoints:

| Endpoint | Compatibility | Database parameter | Precision |
| --- | --- | --- | --- |
| `/api/v3/write_lp` | V3 API | `db` | `second`, `millisecond`, `microsecond`, `nanosecond`, `auto` |
| `/api/v2/write` | V2 API | `bucket` (database name) | `s`, `ms`, `us`, `ns` |
| `/write` | V1 API | `db` | `s`, `ms`, `u`, `ns`, and supported v1 units |

For new workloads, use `/api/v3/write_lp` and an appropriate client library. Compatibility endpoints are useful for migrations; do not assume all v1/v2 options share identical semantics on v3.

## 10. Normalizing Payloads to Reduce Bytes and Increase Speed

### 10.1. Sorting Tag Keys in TSM

InfluxDB 1.x/2.x TSM recommends sorting tag keys lexicographically before serializing line protocol. Official clients typically perform this optimization. If generating line protocol manually, verify whether your serializer sorts tag keys.

For InfluxDB 3 Core/Enterprise, distinguish the rule above from physical column order: the first write to a table determines column order. InfluxDB 3 documentation recommends placing tags frequently used in `WHERE`/joins first by query priority; this order cannot be changed after the table is created. Therefore, design tag order before the first ingest to a table.

### 10.2. Choosing Appropriate Timestamp Precision

Select the coarsest precision that still preserves event timing:

| Source frequency/accuracy | Precision to consider |
| --- | --- |
| Per-second samples | `s` |
| Per-millisecond samples | `ms` |
| Microsecond measurements | `us` |
| Sources genuinely requiring nanoseconds | `ns` |

Do not convert milliseconds to nanoseconds just to produce larger numbers. Sending the wrong precision shifts points in time; this harms compression and breaks time-range queries.

### 10.3. Keeping Field Types Stable

Field type conflicts can cause batches to be rejected or partially written. Normalize types before sending: an integer counter should not sometimes be a float and sometimes a string; a boolean should not sometimes be a string. Clean, consistently serialized data reduces retry errors and processing cost.

### 10.4. Dropping Unnecessary Data Before Writing

Do not send fields/tags with no analytical value. Telegraf processors/filters can drop unneeded metrics, tags, or fields. This reduces payload, byte batch size, series count, and storage footprint. Avoid creating tags with very high cardinality merely to embed a unique event ID.

## 11. Backpressure, Retries, and Data Durability

### 11.1. Telegraf Buffering

Each output has its own buffer. When a write fails, the batch is retained and retried on the next flush. If the buffer fills:

- `buffer_strategy = memory` (default): Telegraf drops the oldest metrics to accept new ones; data in RAM is lost when the process stops.
- `buffer_strategy = disk`: the output buffer is written to an on-disk WAL; Telegraf reads it back after restart and sends backlogged data before new data. Monitor directory capacity because the disk buffer can grow until it fills the filesystem.

Do not use a large batch size as a substitute for durable buffering. Batching determines request size; buffering determines how much data can wait when the destination fails.

### 11.2. Retrying 429 and 5xx

InfluxDB 3 Enterprise can return 429 when the WAL buffer is full; proxies can also return 429/503 when rate-limiting requests. Clients need retries with exponential backoff and jitter, respecting `Retry-After` if provided by the endpoint. Do not retry 401/403 or schema/line protocol errors in an infinite loop.

### 11.3. Do Not Use `no_sync` as a Default Throughput Knob

InfluxDB 3 `/api/v3/write_lp` has `no_sync` so the server returns a response before WAL persistence completes synchronously. The Telegraf v3 plugin has a corresponding `sync = false`. This reduces perceived latency but weakens durability guarantees and can mask certain write errors. Only consider it when the source can replay and latency outweighs data guarantees; do not use it for non-reproducible telemetry or critical financial/control data.

## 12. Measuring Before Tuning

Establish a baseline before changing configuration. At minimum, record:

| Group | Metrics |
| --- | --- |
| Producer | Points/s, bytes/s, batch lines, raw/compressed bytes |
| Client | Requests/s, concurrent writes, connection reuse, retries, timeouts |
| Latency | p50/p95/p99 write latency, batch wait time |
| Server | Per-core CPU, memory, HTTP request latency, write errors |
| Storage | WAL flush latency, disk IOPS/await, WAL/file count, object-store latency |
| Delivery | Telegraf buffer depth, dropped metrics, disk buffer size |

Do not look only at aggregate CPU. InfluxDB 3 Enterprise might use few IO threads while remaining cores sit idle; or disk/object store may already be bottlenecked even with low CPU.

## 13. Controlled Benchmarking Process

### 13.1. Preparing a Representative Workload

Create a line protocol dataset with:

- Realistic measurement/table counts and tag cardinality.
- Field types, string lengths, and timestamp distributions matching production.
- Points/s rate and producer count close to peak hours.
- The same InfluxDB version, Telegraf/client, disk/object store, and network.

### 13.2. Test Matrix

Test each configuration group while holding other factors constant:

| Run | Batch size | Flush interval | Gzip | Concurrent writes |
| --- | ---: | ---: | --- | ---: |
| A — Baseline | 1,000 | 1s | Off | 1 |
| B — Batch | 5,000 | 1s | Off | 1 |
| C — Gzip | 5,000 | 1s | On | 1 |
| D — Concurrency | 5,000 | 1s | On | 2 |
| E — Concurrency | 5,000 | 1s | On | 4 |
| F — Byte bound | 10,000 or 10 MB | 1–2s | On | Keep best level |

The levels above are benchmark examples, not recommended configurations for every server. For InfluxDB 3, also test the 10,000 lines/10 MB limit; for TSM 2.x, start at 5,000 lines.

### 13.3. Interpreting Results

- Throughput rises, latency stays stable, CPU/network have headroom: the configuration may be beneficial.
- Throughput plateaus, latency rises: a bottleneck has been hit; do not increase concurrency further.
- Gzip sharply reduces bytes but CPU spikes: consider smaller batches, stronger producer compression, or disabling gzip on sufficiently fast LANs.
- Large batches raise throughput but p99 increases: reduce batch size or flush interval to meet SLAs.
- Telegraf buffer grows continuously: output rate is lower than input rate; resolve the bottleneck or reduce ingest rate.

### 13.4. One Variable at a Time

Changing batch size, compression, and concurrency simultaneously makes it difficult to tell what caused an improvement. Change only one variable per run, run long enough to pass warm-up/compaction, and repeat at least several times. Record configuration, seed data, and results for reproducibility.

## 14. Common Troubleshooting

| Symptom | Possible cause | Investigation steps |
| --- | --- | --- |
| High client CPU after enabling gzip | Compressing payloads consumes CPU | Compare CPU/bytes saved, try smaller batches or identity |
| High server CPU but low network | Gzip decode/parse or many small requests | Check batch size, parser/IO threads |
| HTTP 413 | Request body exceeds proxy/server limit | Bound by bytes, reduce batch size, check proxy body limit |
| HTTP 429 on InfluxDB 3 Enterprise | WAL buffer full or server under backpressure | Reduce concurrency, retry with backoff, check flush/WAL |
| Write timeouts when increasing concurrency | Server/network/storage overloaded or low timeout | Measure p95/p99, CPU/IO, WAL and scale up incrementally |
| High request rate but low points/s | Batches too small or slow producer serialization | Increase batch size reasonably, profile serializer |
| Telegraf buffer grows and drops | Destination cannot keep up | Reduce input rate, increase throughput carefully, use disk buffer |
| Data arrives out of order | Concurrent writes finish out of order | Preserve source timestamps, do not rely on request ordering |
| Gzip request fails to parse | Missing/wrong `Content-Encoding` | Verify headers against actual body |
| Slow disk/object store | WAL/compaction/persistence bottleneck | Measure IOPS/latency and storage throughput |

## 15. Lab: Optimizing a Telemetry Write Pipeline

The lab uses InfluxDB and Telegraf in a test environment; do not modify batching/concurrency directly in production.

### Step 1 — Prepare Data

Create a `telemetry.lp` file containing at least 50,000 line protocol lines with multiple hosts/sites/devices and realistic field types. Record line count, raw byte count, and line size distribution.

### Step 2 — Baseline

Send with a single request or Telegraf using batch size 1,000, flush interval 1 second, gzip off, and concurrency 1. Record points/s, requests/s, p95/p99 latency, CPU, network bytes, and errors.

### Step 3 — Increase Batch

Increase batch size to 5,000, keeping other parameters fixed. For InfluxDB 3, also test the 10,000 lines or 10 MB limit. Compare throughput and latency.

### Step 4 — Enable Gzip

Enable `Content-Encoding: gzip` or `content_encoding = "gzip"`. Record raw/compressed bytes, client/server CPU, and write latency. Confirm the server received all points.

### Step 5 — Increase Concurrency

With Telegraf `outputs.influxdb_v2`, try `concurrent_writes` 2 then 4. Check metric ordering and errors. If using the v3 plugin, adjust workers/agents or HTTP connection pool using supported options; do not add `concurrent_writes` if the plugin version lacks that option.

### Step 6 — Test Multi-Producer Load

Run 2, 4, and 8 Telegraf agents with the selected batch settings. Monitor server IO threads, per-core CPU, WAL flush, disk/object-store latency, and buffers.

### Step 7 — Test Backpressure

Throttle the server or disconnect the network in the lab to induce write failures. Observe Telegraf memory/disk buffer, retry, and drop behavior. Restore the server and verify the backlog drains completely.

### Step 8 — Report

Build a comparison table for each run: batch lines/bytes, flush interval, gzip, concurrency, points/s, p95/p99, CPU, bytes/s, retries, drops, and conclude with the appropriate configuration.

## 16. Production Deployment Checklist

- [ ] Correctly identified generation/edition: InfluxDB 1.x/2.x TSM or InfluxDB 3 Core/Enterprise.
- [ ] Batch lines match version guidance; byte payload limit is enforced.
- [ ] Flush interval meets latency SLAs without generating excessive tiny batches.
- [ ] Gzip is enabled when network savings outweigh CPU cost.
- [ ] `Content-Encoding` matches the actual body.
- [ ] Coarsest timestamp precision preserving business accuracy is selected.
- [ ] For TSM, serializer sorts tag keys; field types are stable.
- [ ] Connection pool is not confused with concurrent request count.
- [ ] Telegraf v2 `concurrent_writes` is increased only after benchmarking and understanding ordering caveats.
- [ ] Telegraf v3 only uses options supported by the plugin version; `max_idle_conn` is an idle pool.
- [ ] Multiple URLs are understood as per-interval selection/failover, not default fan-out.
- [ ] Server IO thread tuning matches storage engine/version/license.
- [ ] Parquet-engine thread flags are not blindly applied to upgraded storage engine 3.11+ when unnecessary.
- [ ] Backoff/jitter implemented on 429/5xx; no retry storms.
- [ ] Buffers are bounded with an explicit memory/disk policy.
- [ ] Monitoring covers points/s, requests/s, p95/p99, CPU, IO, WAL, network, and dropped metrics.
- [ ] Benchmarks use representative workloads, change one variable per run, and save results.
- [ ] Configuration rollback plan exists if throughput/latency degrades.

## 17. Official Documentation for Verification

1. [InfluxDB OSS 1.x — Write API](https://docs.influxdata.com/influxdb/v1/api/write/): 5,000–10,000 point batches, line protocol, and timestamp precision.
2. [InfluxDB OSS 1.x — Write data guide](https://docs.influxdata.com/influxdb/v1/guides/write_data/): multiple points per request and gzip compression.
3. [InfluxDB OSS 1.x — TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL, cache, TSM, encoders, compression, and compaction.
4. [InfluxDB OSS 2.x — Optimize writes](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/optimize-writes/): 5,000-line batches, sorted tags, precision, and gzip.
5. [InfluxDB OSS 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): WAL, cache, TSM, and TSI.
6. [InfluxDB 3 Core — Optimize writes](https://docs.influxdata.com/influxdb3/core/write-data/best-practices/optimize-writes/): 10,000 lines/10 MB batches, gzip, and precision.
7. [InfluxDB 3 Core — Write API](https://docs.influxdata.com/influxdb3/core/api/write-data/): v1/v2/v3 endpoints, precision, and gzip headers.
8. [InfluxDB 3 Core — Storage engine](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/): Parquet storage engine.
9. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/): IO/DataFusion threads, WAL flush, and resource allocation.
10. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/): IO threads, WAL buffer, flush interval, and resource limits.
11. [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/): upgraded engine, `.pt` format, and type-specific compression.
12. [Telegraf — InfluxDB v2 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v2/): gzip, `concurrent_writes`, and HTTP/2 settings.
13. [Telegraf — InfluxDB v3 output](https://docs.influxdata.com/telegraf/v1/output-plugins/influxdb_v3/): gzip, idle connection pool, timeout, and sync.
14. [Telegraf — Output plugins](https://docs.influxdata.com/telegraf/v1/configure_plugins/output_plugins/): `metric_batch_size`, `flush_interval`, `metric_buffer_limit`, and delivery.
15. [Telegraf — Data pipeline](https://docs.influxdata.com/telegraf/v1/concepts/data-pipeline/): batching, retries, memory/disk buffer strategy.

**Key takeaway:** Batching reduces per-request overhead; gzip reduces transmitted bytes at the cost of CPU; concurrency improves IO utilization but can raise latency, queueing, and out-of-order completion. InfluxDB 1.x/2.x TSM typically starts around 5,000 lines; InfluxDB 3 recommends 10,000 lines or 10 MB. Measure batch size, compression, and concurrency on the exact engine/version with real data before deploying.
