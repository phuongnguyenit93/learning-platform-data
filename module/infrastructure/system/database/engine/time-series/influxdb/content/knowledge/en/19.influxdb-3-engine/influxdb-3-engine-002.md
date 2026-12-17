# Write Path, WAL, Buffers, and Generating Durable Data

> **Chapter: InfluxDB 3 Engine.** This lesson belongs to the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module, helping learners master how to organize and query time-series data for metrics, sensors, and events. It dives deep into the write path of **InfluxDB 3 Core**, from receiving Line Protocol until data is acknowledged, becomes queryable, is written to the Write-Ahead Log (WAL), and is converted into Parquet in object storage. The focus is on distinguishing buffers, understanding the meaning of write acknowledgements, knowing which durability stage data is in, and configuring operations appropriately for write load.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe the sequence of steps in the InfluxDB 3 Core write path.
2. Distinguish the in-RAM write buffer, WAL, queryable buffer, Parquet files, and file cache.
3. Explain why the WAL is a recoverable log even before data is converted to Parquet.
4. Distinguish `no_sync=false` from `no_sync=true` and their impact on when the server acknowledges a write.
5. Understand when new data becomes queryable and why recent data may not yet reside in Parquet.
6. Explain snapshots, WAL retention, `wal-files-per-snapshot`, and `gen1-duration`.
7. Choose an appropriate object store: local file, S3, Google Cloud Storage, Azure, or memory for testing.
8. Handle HTTP responses, partial writes, WAL-buffer-full errors, and retries.
9. Recognize configuration changes across the InfluxDB 3.11, 3.12, and 3.12.3 milestones.
10. Diagnose write latency, missing data, WAL backlogs, and persistence failures without confusing TSM 1.x/2.x mechanisms with Core 3.

## 2. Scope and Architecture Covered

This lesson describes the write path of **InfluxDB 3 Core with the Parquet storage engine**. InfluxDB 3 Core always writes and stores data using the Parquet storage engine. InfluxDB 3 Enterprise offers an upgraded storage engine as another option; do not mechanically apply details of that upgraded engine to Core.

In InfluxDB 1.x/2.x, the TSM engine uses a WAL, cache, and TSM files. InfluxDB 3 Core changes the storage architecture: the WAL and recent buffer support write durability and low-latency queries, while Parquet is the long-term data storage format. Therefore, the name WAL still appears, but it does not mean Core uses the legacy TSM write path intact.

Key terms in this lesson:

- **Write buffer:** memory area receiving data after validation.
- **WAL (Write-Ahead Log):** write-ahead log storing recent writes for recovery.
- **Queryable buffer:** recent data region that has passed WAL persistence and can be queried.
- **Snapshot/Parquet persistence:** process of moving older data from the queryable region into Parquet files.
- **Gen1 file:** generation-1 Parquet file organized by the `gen1-duration` time interval.
- **In-memory cache:** cache of recent Parquet files to reduce object storage reads.

## 3. Overview of the Write Path

A write request moves through these primary steps:

```mermaid
flowchart TD
    A["Client / Telegraf / HTTP API"] --> B["Receive request and authenticate"]
    B --> C["Validate Line Protocol, schema, timestamp"]
    C --> D["Write buffer in RAM"]
    D --> E["WAL flush / persistence"]
    E --> F["Queryable buffer<br/>queryable recent data"]
    F --> G["Snapshot / Parquet persistence"]
    G --> H["Parquet files in object storage"]
    H --> I["In-memory file cache"]
    F --> Q["Query recent data"]
    H --> Q
    I --> Q
```

| Stage | Where does data reside? | Primary purpose |
|---|---|---|
| Validation | Request/parser | Reject syntactically invalid or malformed data |
| Write buffer | RAM | Batch writes prior to flushing |
| WAL | Object storage or configured storage backend | Durably record recent writes |
| Queryable buffer | Recent-read buffer | Allow querying new data |
| Parquet persistence | Parquet files in object storage | Long-term data storage, scan-optimized |
| File cache | RAM | Reduce latency when reading recent Parquet files |

These steps are related but not synonymous. A request accepted into the write buffer is not necessarily acknowledged under the default durability mode. A point durable in the WAL is not necessarily converted to Parquet yet. A Parquet file cached in RAM still has its authoritative copy in the object store.

## 4. Step 1 — Receiving and Validating the Write Request

InfluxDB 3 Core ingests Line Protocol data via API, client libraries, CLI, or Telegraf. The v3 endpoint is:

```http
POST /api/v3/write_lp
```

A single request can contain multiple points in one batch:

```text
cpu,host=web-01 usage_user=12.4,usage_system=4.2 1796630400000000000
cpu,host=web-02 usage_user=8.7,usage_system=3.1 1796630400000000000
temperature,site=hcm,device=s01 value=28.5 1796630400000000000
```

The server checks the request, Line Protocol syntax, write permissions, database, timestamp precision, and data validity. If a field has a type conflicting with the existing schema, the point may be rejected.

### 4.1. Timestamp Precision Is Part of Correctness

The v3 API supports `auto`, `nanosecond`, `microsecond`, `millisecond`, and `second`. If precision is omitted, Core infers precision from timestamp magnitude. In critical ingest environments, declaring precision explicitly prevents timestamp misinterpretation.

Example writing nanoseconds:

```bash
curl "http://localhost:8181/api/v3/write_lp?db=sensors&precision=nanosecond" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-binary 'temperature,site=hcm value=28.5 1796630400000000000'
```

If actual timestamps are in seconds while the request declares nanoseconds, points can land far in the past; if the reverse happens, data can land in the future. Incorrect precision is a frequent cause of operators thinking writes were lost.

### 4.2. Partial Writes

The `accept_partial` parameter on `/api/v3/write_lp` defaults to `true`. This lets Core accept valid points in a batch and reject invalid ones. A `400 Bad Request` response may mean part of the batch succeeded rather than the entire request failing.

Therefore, when receiving a 400, read the response body and identify:

- Which lines were rejected.
- Why they were rejected, such as invalid Line Protocol or field type conflict.
- Whether part of the data was already ingested and became queryable.

Do not unconditionally retry the entire batch before understanding partial-write status, as the client may re-ingest already accepted points.

## 5. Step 2 — Write Buffer in RAM

After validation succeeds, InfluxDB places the data into the in-memory **write buffer**. This is the staging area for writes prior to flushing to the WAL.

The write buffer lets the server batch multiple writes together, reducing storage accesses and improving batch efficiency. However, data sitting only in RAM does not have the same protection as data flushed to a durable WAL.

Distinguish clearly:

- The request has been parsed/validated.
- Points have been placed into the write buffer.
- The WAL has been flushed and durably stored.
- The server has acknowledged the request under the configured sync mode.

These are distinct milestones. Do not infer that "client received HTTP success" means the same thing in every mode; inspect `no_sync`.

### 5.1. Impact of Memory Pressure

The write buffer and internal operations consume RAM. Converting data into Parquet also uses the execution memory pool. If write load is heavy while the memory pool is too small, persistence duration can rise, increasing write latency or causing out-of-memory errors.

Current Core documentation lists the default `exec-mem-pool-size` as 20% of available RAM. For write-heavy workloads, troubleshooting guidance suggests considering around 30–40% of available RAM after empirical measurement while leaving enough RAM for the OS, caches, and other processes.

Do not raise memory blindly. Monitor peak memory, write latency, and persistence duration under real load.

## 6. Step 3 — WAL: Write-Ahead Log

The WAL is a write-ahead log recording newly written points. It keeps InfluxDB from having to wait for each batch to be converted directly into Parquet before protecting data.

In InfluxDB 3 Core:

- The write buffer is flushed to the WAL periodically.
- The WAL is stored in the configured object storage.
- Default `wal-flush-interval` is `1s`.
- The WAL tail is the newest data not yet durably stored beyond the WAL into Parquet.
- Data present in the WAL can be recovered after a process restart.

The WAL is the durability layer for recent data, not the final long-term storage format. Once a Parquet snapshot covers the data, older WAL files may be kept for a period and then cleaned up per WAL retention policy.

### 6.1. Why Write the WAL First?

Suppose an application sends a CPU metric at 10:00:00. If the server kept data only in RAM and acknowledged immediately, a power failure could lose that data. The WAL provides a recoverable record across restarts.

The WAL serves two goals:

1. **Durability:** protects recent writes before Parquet persistence occurs.
2. **Recovery:** replays WAL data on server startup to restore recent write state.

Being in the WAL does not mean data has been compacted into Parquet files or optimized for historical scans. It is a distinct stage in the data lifecycle.

### 6.2. WAL Tail

The WAL tail is the newest portion of the WAL that Core has not yet durably stored beyond the WAL into Parquet. Once a WAL flush succeeds into object storage, the WAL tail is already durable data; it simply has not yet been snapshotted to Parquet.

Accordingly, there are two separate questions:

- **Is the data durable yet?** It may already be durable in the WAL.
- **Is the data in Parquet yet?** Perhaps not yet, if no snapshot has covered it.

Do not raise a "data loss" alert merely because no new Parquet file appears immediately after a write acknowledged following WAL persistence.

## 7. `no_sync`: When Writes Are Acknowledged

The `no_sync` parameter controls whether the server waits for WAL persistence before returning a response.

| Mode | Value | When does the server return a response? | Trade-off |
|---|---|---|---|
| Default | `no_sync=false` | After WAL persistence completes | Slightly higher write latency, stronger durability guarantee |
| Early return | `no_sync=true` | Before WAL persistence completes | Lower latency, higher risk of data loss on failure |

Default request example:

```bash
curl "http://localhost:8181/api/v3/write_lp?db=sensors&precision=nanosecond&no_sync=false" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-binary 'temperature,site=hcm value=28.5 1796630400000000000'
```

Early-response-oriented example:

```bash
curl "http://localhost:8181/api/v3/write_lp?db=sensors&precision=nanosecond&no_sync=true" \
  --header "Authorization: Bearer DATABASE_TOKEN" \
  --data-binary 'temperature,site=hcm value=28.5 1796630400000000000'
```

`no_sync=true` suits scenarios where throughput/latency is prioritized and the application accepts durability risk prior to WAL flush. Do not use this mode for irreplaceable data, critical transactions, or audit events unless the system has additional safeguards.

**Operational rule:** for critical data, keep `no_sync=false` and treat a write as complete only after the server returns a synchronous success response.

## 8. Step 4 — Queryable Buffer

After WAL persistence completes, data moves into the **queryable buffer** so queries can read it. This region serves recent data before it is snapshotted to Parquet.

Per documented default settings:

- Core retains up to roughly 900 WAL files in the queryable buffer.
- With a default 1-second flush interval, this corresponds to roughly 15 minutes of data.
- When Parquet persistence runs, older data is moved to Parquet.
- The most recent roughly 5 minutes of data remain in memory per the durability guide's default description.

These marks are documented defaults, not fixed SLAs for every workload. Write throughput, WAL configuration, and snapshot timing can affect how much data sits in each stage.

### 8.1. The Queryable Buffer Is Not the Write Buffer

| Characteristic | Write buffer | Queryable buffer |
|---|---|---|
| Timing | Before WAL persistence | After WAL persistence |
| Purpose | Ingest/batch writes | Serve queries for recent data |
| Durability state | Not yet protected by WAL | Backed by WAL persistence |
| Effect of increasing size | Increases RAM for pending writes | Increases RAM for queryable recent data |

If a write request is acknowledged with `no_sync=true`, do not assume data has passed WAL persistence or is already available to queries. In default mode, the response is sent after WAL persistence.

## 9. Step 5 — Snapshots and Generating Parquet Files

The WAL protects recent data. For efficient long-term storage and querying, InfluxDB 3 Core periodically converts older data from the queryable buffer into **Parquet files** in object storage.

Per the durability guide:

- By default, persistence to Parquet occurs every 10 minutes.
- Core writes the oldest data in the queryable buffer as Parquet files.
- Roughly the most recent 5 minutes of data remain in the memory buffer.
- Converting data to Parquet uses `exec-mem-pool-size`.

Parquet is a columnar format well suited to analytical queries scanning a few columns across many rows. Once data is persisted into Parquet, historical queries can read from object storage instead of relying on recent WAL data.

### 9.1. WAL Persistence and Parquet Persistence Are Two Different Milestones

| Milestone | Meaning |
|---|---|
| WAL flush succeeds | Writes have a durable record in the WAL |
| Data becomes queryable | Recent data can be read through the query path |
| Parquet persistence succeeds | Data has been written into Parquet files |
| WAL retention cleanup | Snapshotted WAL files can be removed once beyond the retention count |

Do not wait for Parquet before calling a WAL write durable. Conversely, do not confuse WAL persistence with Parquet files already existing.

### 9.2. Gen1 Files and `gen1-duration`

`gen1-duration` defines the time interval into which data is organized for generation-1 Parquet files. Each row is placed into a file according to the interval containing its timestamp.

Per the current configuration reference:

- Default: `10m`.
- Listed durations: `1m`, `5m`, `10m`.
- These files are called Gen1 files.
- In InfluxDB 3 Enterprise, the compactor can merge generations into larger files. Core does not include that upgraded storage engine.

`gen1-duration` is neither Telegraf's collection interval nor directly the WAL flush interval. Although the defaults for `gen1-duration` and Parquet persistence are both 10 minutes, the three concepts control different mechanisms:

- `wal-flush-interval`: time between buffer flushes to the WAL.
- `wal-files-per-snapshot`: number of WAL files processed in a snapshot.
- `gen1-duration`: time width by which Parquet Gen1 files are organized by timestamp.

Do not change these three parameters as though they were a single setting.

## 10. Step 6 — In-Memory Cache for Parquet

After Parquet files are created, InfluxDB 3 Core can load recent files into an in-memory cache. The goal is to reduce object storage reads when querying recently persisted data.

The cache serves performance:

- Repeated queries on recent data can read from RAM.
- Reduces latency and object storage read traffic.
- Does not replace the authoritative Parquet copy.
- Is not an independent durability confirmation layer.

If the cache is evicted or the process restarts, the system still reads data from object storage to reload as needed. Never delete or modify underlying Parquet files while the server is using them.

## 11. Object Storage Determines Where Data Is Stored

InfluxDB 3 Core stores Parquet and WAL data in the configured object storage backend. Documented options include:

| Backend | Storage location | Notes |
|---|---|---|
| `file` | Local filesystem | Default; requires configuring `data-dir` |
| `s3` | Amazon S3 | Requires bucket and appropriate credentials |
| `google` | Google Cloud Storage | Requires bucket and service account |
| `azure` | Azure Blob Storage | Requires storage account and access key |
| `memory` | RAM | Virtually no object persistence; testing only |
| `memory-throttled` | RAM with simulated latency/throughput | Used to test load behavior, not durable storage |

### 11.1. Local File Object Store Example

```bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3
```

`data-dir` is required when using the `file` object store. Each `influxdb3 serve` process needs its own data directory. If multiple hosts share an object store, `node-id` must be unique to avoid conflicting object path prefixes.

### 11.2. Do Not Use the Memory Object Store for Data That Must Be Preserved

```bash
influxdb3 serve --object-store memory
```

This configuration is useful for testing APIs or verifying ingest/query logic in ephemeral environments. However, documentation describes `memory` as having virtually no object persistence. Do not use it for production data that must survive restarts or host failures.

### 11.3. Local File and Cloud Object Stores Have Different Failure Modes

With `file`, durability depends on the filesystem, storage device, and syncing data to disk. With S3/GCS/Azure, durability depends on the object storage service, permissions, network, and credential configuration. In both cases, the server can acknowledge writes only per the configured WAL mechanism; clients must still check HTTP responses.

Do not treat a RAM cache or a container's ephemeral disk as durable storage if `data-dir` resides on an ephemeral filesystem.

## 12. Key WAL Parameters

The table below reflects InfluxDB 3 Core settings in current documentation. Always inspect `influxdb3 serve --help` and the exact version's config reference before making changes.

| Parameter | Documented default | Role |
|---|---:|---|
| `wal-flush-interval` | `1s` | Interval for flushing the write buffer to the WAL |
| `wal-files-per-snapshot` | `600` | Number of WAL files processed in one snapshot |
| `wal-max-buffered-writes` | `100000` | Limit on write requests awaiting WAL flush |
| `snapshotted-wal-files-to-keep` | `300` | Number of snapshotted WAL files retained in the object store |
| `force-snapshot-mem-size` | `50%` | Memory threshold that can trigger a forced snapshot |
| `force-snapshot-max-age` | `1h` | Maximum age of unsnapshotted WAL data before forcing a snapshot |
| `wal-replay-fail-on-error` | `false` | How errors during WAL replay are handled |
| `wal-replay-concurrency-limit` | `max(num_cpus, 10)` | Concurrency limit when replaying the WAL |

### 12.1. `wal-flush-interval`

`wal-flush-interval` determines how often the buffer flushes to the WAL. The default is 1 second. Writes waiting for WAL confirmation may wait up to this interval.

Configuration docs note 100 ms as a recommended value for local disks when tuning is needed. Flushing more frequently can shorten the time data sits in the write buffer, at the cost of more I/O operations. Do not lower the interval just to chase a latency figure without measuring storage throughput and write workload.

Configuration example:

```bash
influxdb3 serve \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --wal-flush-interval 1s
```

### 12.2. `wal-files-per-snapshot`

`wal-files-per-snapshot` specifies how many WAL files are processed per snapshot. Combined with the flush interval, it affects snapshot frequency.

- Default is 600.
- With a 1-second flush interval, 600 files correspond to roughly 10 minutes.
- This is a snapshot-control mechanism, not database retention.
- Larger values can lower snapshot frequency while holding more WAL data longer before snapshotting.
- Smaller values can increase I/O and persistence frequency.

### 12.3. `wal-max-buffered-writes`

This parameter caps the number of write requests queued for WAL flush. The default is 100,000.

In **InfluxDB 3.12 and later**, this limit is enforced. When the buffer reaches the limit, new writes may be rejected with HTTP `429 Too Many Requests` and the message:

```text
wal buffer is full; writes are temporarily rejected, retry shortly
```

Clients should retry after a short backoff while investigating whether WAL flushes are slow or the storage backend has issues. Do not raise the limit endlessly to mask a storage bottleneck; larger buffers increase memory pressure and wait times.

### 12.4. `snapshotted-wal-files-to-keep`

Snapshotting does not mean WAL files are deleted immediately. `snapshotted-wal-files-to-keep` defines how many snapshotted WAL files remain in the object store. Only once the count exceeds this threshold are older files cleaned up.

The current default is 300. Retaining a window of snapshotted WAL files supports recovery operations per internal mechanisms. Do not manually delete WAL objects by filename or timestamp using object storage tools.

### 12.5. Forced Snapshots by Memory and Age

Snapshots are not triggered solely by WAL file count. Two other thresholds can force a snapshot:

- `force-snapshot-mem-size`: default `50%`, specified as a percentage of available memory or a size with units. When the internal memory buffer hits the threshold, the system can force a snapshot.
- `force-snapshot-max-age`: default `1h`. When the oldest unsnapshotted WAL data reaches this age, the system forces a snapshot even if the WAL file count has not been reached.

`force-snapshot-max-age` was added in the 3.11.5 line. It bounds how long WAL data waits for a snapshot under very low write traffic; without new writes, relying on file count alone could leave data waiting indefinitely.

### 12.6. WAL Replay on Startup

When the process restarts, WAL data must be replayed/flushed before the server accepts new writes. This restores recent write state.

`wal-replay-concurrency-limit` controls concurrent replay tasks. The default is computed dynamically, currently documented as `max(num_cpus, 10)`. Setting it too high can cause OOM; setting it too low can prolong startup when the WAL backlog is large.

`wal-replay-fail-on-error` defaults to `false`; this option controls whether the server fails when replay encounters an error. Do not toggle it by guesswork: understand the error type, recoverability, and operational procedures for your specific version.

## 13. Snapshots and Checkpoint Metadata

Snapshots advance WAL data to the next storage stage. InfluxDB Core also provides `checkpoint-interval` to consolidate snapshot metadata into monthly checkpoints, reducing how much metadata must be read on startup.

- By default, checkpoint interval is disabled.
- When enabled, the server creates periodic checkpoints for faster startup.
- Checkpoints do not automatically delete old snapshots.
- Snapshots and checkpoints are metadata coordinating persistence/recovery; do not mistake them for an independent backup of the entire database.

Example:

```bash
influxdb3 serve \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --checkpoint-interval 1h
```

Enable checkpoints only once you understand their impact on startup and object store management. This configuration does not replace backups or tested recovery procedures.

## 14. Acknowledgement Timing and Recoverability: Scenarios

The table below clarifies what happens if a failure occurs at each stage.

| Failure timing | `no_sync=false` (default) | `no_sync=true` |
|---|---|---|
| Before request validation | Request not accepted | Request not accepted |
| After validation, while data is in RAM and WAL is not yet persisted | Server has not sent success ACK under default mode | Client may already have received ACK; data remains at risk of loss on failure |
| After WAL persistence, before Parquet snapshot | Client received ACK; data can be recovered from WAL | If WAL persisted, data is protected in WAL |
| After Parquet persistence | Data has a copy in Parquet object storage | Data has a copy in Parquet object storage |
| RAM cache lost | Parquet can be reloaded from object storage | Same |

This is a conceptual model. Actual protection also depends on the object store, filesystem, sync settings, and failure type (process crash, host power loss, network partition, or object storage outage).

### 14.1. Process Crash After Client Receives ACK

With `no_sync=false`, the ACK is sent after WAL persistence. If the process crashes before a Parquet snapshot, the WAL provides data to replay on restart, provided WAL object storage remains accessible and uncorrupted.

### 14.2. Process Crash with `no_sync=true`

If the server returns an ACK prior to WAL persistence, the client cannot treat that response as proof of durability. A process/host failure before the flush completes can lose pending writes.

### 14.3. Object Storage Unavailable

If the object storage backend fails or loses permissions, WAL/Parquet persistence can fail, preventing synchronous writes from being acknowledged as successful. Inspect logs, IAM/service-account permissions, network, bucket/container, and capacity/quotas before retrying at length.

### 14.4. Do Not Manipulate WAL or Parquet Files Directly

Do not manually delete, rename, overwrite, or edit WAL/Parquet objects while the server is running. Files and metadata are tied to snapshot sequences, the catalog, and recovery. Use documented APIs/CLIs and backup/restore workflows for your deployed version.

## 15. Handling HTTP Responses and Retries

A write client must handle status codes according to their real meaning:

| HTTP status | Meaning | Action |
|---|---|---|
| `204 No Content` | Batch ingested successfully | Record success |
| `400 Bad Request` | Some or all points rejected | Read response body; fix syntax/schema/precision; check partial write before retrying |
| `401 Unauthorized` | Token missing, invalid, or lacks permissions | Verify Authorization and database permissions |
| `404 Not Found` | Database/resource does not exist | Verify database name and resource |
| `429 Too Many Requests` | WAL buffer full in Core 3.12+ | Retry with backoff; investigate flush backlog and storage |
| `500 Internal Server Error` | Server error | Capture logs/request context, investigate before retrying |
| `503 Service Unavailable` | Server temporarily unable to accept writes | Honor `Retry-After`, retry with backoff |

### 15.1. Controlled Retries

A sensible retry strategy:

1. For 429, pause briefly then retry using exponential backoff with jitter.
2. For 503, prioritize the `Retry-After` header if present.
3. For 400 errors, do not retry the raw batch before fixing the invalid data.
4. For 401/404, fix tokens or resources before resending.
5. Log request ID, timestamp, database, point count, and retry count.
6. Cap retries and route failed batches to a dead-letter queue for later handling.

Do not spin in infinite retry loops while object storage is disconnected; that increases client queues and pressure on the write buffer.

### 15.2. Guaranteeing Write Ordering

Troubleshooting documentation notes: if you need InfluxDB to process writes in exact send order, wait for the response to the previous request before sending the next. Sending concurrent requests increases throughput, but you should not rely on completion order across parallel requests.

For ordered events, consider batching per partition/device or serializing per business key while still leveraging batching to minimize HTTP overhead.

## 16. Client-Side Batching and Telegraf

Telegraf collects metrics, runs them through processor/aggregator plugins, and sends batches via output plugins. Telegraf's buffers and InfluxDB's WAL are distinct components:

| Component | Where it runs | Role |
|---|---|---|
| Telegraf output batch | Telegraf agent | Batches metrics before sending a request |
| Telegraf metric buffer | Telegraf agent | Holds metrics when an output temporarily fails to write |
| InfluxDB write buffer | Core server | Buffers writes in RAM prior to WAL |
| InfluxDB WAL | Server/object storage | Protects recent writes and supports recovery |

When Telegraf fails to write, the output plugin can hold metrics in its metric buffer and retry flushing once writes succeed. If the buffer fills up, oldest metrics may be dropped per Telegraf's policy. Thus, the server WAL does not replace monitoring agent buffers and dropped metrics.

### 16.1. Batching Reduces Request Overhead

Rather than sending one point at a time, group many Line Protocol lines into a single HTTP request. Batching reduces HTTP overhead. InfluxData documentation commonly recommends testing batches around 5,000–10,000 points, though real workloads may require smaller or larger batches.

Do not enlarge batches solely to maximize points per request if payloads get too large, latency rises, or partial writes become hard to diagnose. Measure:

- Point and field-value counts per batch.
- Request size.
- Write response latency.
- Rates of 400, 429, and 503.
- Telegraf buffer usage and dropped metrics.

### 16.2. Example Output Path

```text
Telegraf inputs
    -> processors / aggregators
    -> output batch
    -> HTTP write endpoint
    -> Core validation
    -> write buffer
    -> WAL
    -> queryable buffer
    -> Parquet
```

If the server returns 429 or 503, Telegraf/the client must retry per output plugin policy. If errors come from field type conflicts or malformed Line Protocol, continuous retries will not fix the root cause.

## 17. Configuring Object Store and WAL by Environment

### 17.1. Development Environment

A local file object store can be used:

```bash
influxdb3 serve \
  --node-id dev-node \
  --object-store file \
  --data-dir ./influxdb3-data
```

Data is stored under `./influxdb3-data`. Do not place this directory on an ephemeral volume if data must survive container recreation.

### 17.2. Production Environment Using S3

Configuration pattern (never put secrets directly into shared scripts):

```bash
influxdb3 serve \
  --node-id metrics-node-01 \
  --object-store s3 \
  --bucket metrics-prod \
  --aws-default-region ap-southeast-1
```

Credentials should be supplied via secure environment mechanisms (IAM roles, credential providers, or suitable secret management). Never commit access keys into repositories or unprotected config files.

### 17.3. Separating Configuration from Durability Decisions

Options can be set via CLI or environment variables. CLI options take precedence over environment variables. Config names changed in InfluxDB 3.11; when upgrading, check deprecation warnings and migrate to the new names.

Do not change `wal-flush-interval`, `wal-files-per-snapshot`, `force-snapshot`, or memory pools simultaneously in production without a baseline. Change one parameter at a time and measure write latency, query latency, memory, object I/O, and recovery time.

## 18. Option Name and Behavior Changes by Version

Important version differences to remember:

| Version | Write-path-related change |
|---|---|
| Pre-3.11 | Some options used old names such as `wal-snapshot-size`, `wal-max-write-buffer-size`, `exec-mem-pool-bytes`, `force-snapshot-mem-threshold` |
| 3.11.0 | Many config names renamed; old names continue to be accepted as deprecated aliases |
| 3.11.5 | Added `force-snapshot-max-age` to force snapshots based on unsnapshotted WAL age |
| 3.12.0+ | `wal-max-buffered-writes` enforced; full buffer returns HTTP 429 |
| 3.12.1 | Fixed bug where concurrent WAL flushes could cause acknowledged writes to be skipped after a forced snapshot and restart |
| 3.12.3 | For the `file` object store, writes and parent directories are synced to disk before write completion; previously host crashes/power loss could lose new files |

Recommended new names:

| Old name | New name |
|---|---|
| `wal-snapshot-size` | `wal-files-per-snapshot` |
| `wal-max-write-buffer-size` | `wal-max-buffered-writes` |
| `exec-mem-pool-bytes` | `exec-mem-pool-size` |
| `force-snapshot-mem-threshold` | `force-snapshot-mem-size` |
| Old env var `INFLUXDB3_NUM_WAL_FILES_TO_KEEP` | `INFLUXDB3_SNAPSHOTTED_WAL_FILES_TO_KEEP` / `--snapshotted-wal-files-to-keep` |

Old names may still work as deprecated aliases on supported releases, but migrate configs to new names and inspect startup logs. Do not assume an option from Enterprise upgraded storage engine docs applies to Core's Parquet engine.

## 19. Diagnosing Write Latency and WAL Backlogs

When writes are slow or data gaps appear, inspect in order:

1. **Client:** HTTP timeouts, batch size, retries, Telegraf buffer, and dropped metrics.
2. **Validation:** Line Protocol, field types, timestamp precision, token, and database.
3. **Write buffer:** memory pressure, number of requests awaiting flush.
4. **WAL:** flush interval, object store errors, WAL buffer full, snapshot backlog.
5. **Parquet persistence:** Parquet generation time, execution memory pool, `gen1-duration`.
6. **Object storage:** latency, quota, network, IAM/service account, filesystem, and disk space.
7. **Query availability:** confirm data has passed WAL persistence and entered the queryable buffer.
8. **Response handling:** distinguish 400 partial rejections, 429, 503, and auth/resource errors.

### 19.1. Enabling Targeted Logs

Core allows raising log levels selectively for the write buffer and WAL:

```bash
influxdb3 serve \
  --log-filter info,influxdb3_write_buffer=debug
```

To trace the WAL:

```bash
influxdb3 serve \
  --log-filter info,influxdb3_wal=trace
```

Debug/trace logs can generate high log volume. Enable them only during investigations, target specific components, and revert to normal log levels once the root cause is found.

### 19.2. Symptoms and Remediation Steps

| Symptom | Possible cause | What to check |
|---|---|---|
| Write latency spikes roughly every 10 minutes | Parquet persistence needs substantial memory/I/O | `exec-mem-pool-size`, `gen1-duration`, object store latency |
| HTTP 429, WAL buffer full message | Write requests awaiting WAL flush hit limit | WAL flush, storage backend, client backoff |
| HTTP 503 | Server temporarily unable to accept writes | `Retry-After`, server health, object store |
| HTTP 400 | Points rejected or partial write | Response body, Line Protocol, field types, precision |
| Write ACKed but not immediately queryable when using `no_sync=true` | ACK occurred before WAL persistence | Wait for persistence, verify response and query path |
| Long startup after restart | Large WAL replay backlog or many snapshot metadata entries | WAL files, replay concurrency, checkpoints |
| Recent queries slower than expected | Data not in queryable buffer, cold file cache, or slow object storage | WAL/queryable stage, Parquet cache, and I/O |
| Data lost after host power failure | Storage backend or version did not guarantee expected sync | Core version, `file` object store, filesystem, `no_sync` |

## 20. Real-World Scenario: Continuous Sensor Metric Ingestion

Suppose a system has 2,000 sensors, each reporting temperature and humidity every 10 seconds.

### 20.1. Data Flow

- Telegraf or a gateway batches metrics.
- The client sends Line Protocol to `/api/v3/write_lp`.
- Core validates token, database, syntax, and timestamps.
- Points enter the write buffer.
- On each WAL flush cycle, data is durably written to the object store.
- After WAL persistence, data enters the queryable buffer.
- Periodic snapshots convert older data into Parquet.
- Queries read recent data from the queryable buffer and historical data from Parquet; the file cache reduces object store reads.

### 20.2. Durability Decision

If this is operational telemetry that can be re-collected, operations teams may evaluate `no_sync=true` to reduce write response latency. If the data represents incident evidence, financial records, or cannot be regenerated, keep `no_sync=false`.

There is no single right choice for every workload; base the decision on data value, upstream replay capability, and RPO targets.

### 20.3. Pre-Production Testing

1. Send a valid batch and verify 204.
2. Send a batch with one invalid line to observe partial writes and 400.
3. Send timestamps at each precision and check query results.
4. Measure write latency with `no_sync=false` and `true` in a test environment.
5. Observe when data becomes queryable after WAL flush.
6. Wait for Parquet persistence and confirm historical queries still return data.
7. Run a controlled restart to verify WAL replay.
8. Simulate object storage unavailability in test and verify client retries.
9. Exercise the WAL buffer limit in test to verify 429 handling on Core 3.12+.
10. Verify the file object store and backups prior to production rollout.

Do not run destructive tests on a production database.

## 21. Practice Exercises with Solutions

### Exercise 1 — Order the Write Path Correctly

Order these steps: Parquet, validation, WAL, write buffer, queryable buffer.

**Answer:**

1. Validation.
2. Write buffer.
3. WAL persistence.
4. Queryable buffer.
5. Parquet persistence.

Recent Parquet files can subsequently be loaded into the in-memory cache.

### Exercise 2 — Distinguish the Two Buffer Types

**Question:** How do the write buffer and queryable buffer differ?

**Answer:** The write buffer holds writes in RAM prior to WAL persistence. The queryable buffer holds recent data after WAL persistence for queries. The queryable buffer is WAL-backed; the write buffer does not yet have the same durability milestone.

### Exercise 3 — What Does `no_sync=true` Mean?

**Question:** A client receives a success response with `no_sync=true`; can it conclude the data is durable in the WAL?

**Answer:** No. `no_sync=true` allows the server to return a response before WAL persistence completes. The client received an early ACK, yet data remains at risk if a failure happens before persistence.

### Exercise 4 — Does WAL Tail Mean Unstored Data?

**Answer:** The WAL tail is data not yet persisted beyond the WAL to Parquet. A WAL flushed into the object store is already a durable layer; not being in Parquet yet does not mean data is unprotected.

### Exercise 5 — Two Parameters Both Defaulting to 10 Minutes

**Question:** Is `gen1-duration=10m` the same as the WAL flush interval?

**Answer:** No. WAL flush defaults to 1 second. `gen1-duration` organizes Parquet Gen1 files into timestamp intervals. Snapshot cadence instead relates to `wal-files-per-snapshot` and forced-snapshot thresholds.

### Exercise 6 — WAL Buffer Full

**Question:** Core 3.12+ returns 429 with a WAL buffer full message. What should the client do?

**Answer:** Retry with backoff and jitter, inspect WAL flush/object storage, slow down send rates, or tune batching/concurrency. Do not raise the buffer endlessly to hide a bottleneck.

### Exercise 7 — Query Does Not Show New Data

**Question:** A client uses `no_sync=true`, receives an early response, but immediately queries and sees no points. What should be checked?

**Answer:** Confirm WAL persistence completed and data moved into the queryable buffer; also check write responses, database, precision, and query time range. Do not treat an early ACK as proof that data is queryable.

### Exercise 8 — Memory Object Store

**Question:** Can `--object-store memory` be used for production data that must survive restarts?

**Answer:** No. The memory object store has virtually no object persistence. Use `file` on durable storage or an appropriate object storage backend.

### Exercise 9 — Restart After WAL Flush but Before Parquet

**Answer:** WAL data can be replayed on restart. The server must process WAL replay before accepting new writes. This is one reason the WAL exists ahead of Parquet persistence.

### Exercise 10 — Why Should WAL Files Not Be Deleted Manually?

**Answer:** WAL files tie into snapshot sequences, metadata, and recovery. Manual deletion can make un-Parqueted data unrecoverable or leave metadata inconsistent. Use official administrative mechanisms.

## 22. Deployment and Operations Checklist

- [ ] Confirmed the exact product is InfluxDB 3 Core Parquet engine.
- [ ] Distinguished write buffer, WAL, queryable buffer, Parquet, and file cache.
- [ ] Chosen an object store with persistence matching data requirements.
- [ ] If using `file`, configured `data-dir` on durable storage.
- [ ] Never use the `memory` object store for production data needing recovery.
- [ ] Explicitly specified timestamp precision and verified sample data.
- [ ] Chosen `no_sync` per RPO and latency targets.
- [ ] Clients inspect response bodies on 400 partial writes.
- [ ] Clients retry 429/503 with backoff and limits.
- [ ] Checked `wal-flush-interval` and `wal-files-per-snapshot`.
- [ ] Understood `gen1-duration` differs from snapshot cadence.
- [ ] Checked memory pool and Parquet persistence duration.
- [ ] Have WAL replay/restart and backup procedures in place.
- [ ] Checked 3.11 config renames and 3.12+ WAL limits.
- [ ] Verified version 3.12.3 or newer patch appropriate to the environment.
- [ ] Never delete or modify WAL/Parquet objects directly.
- [ ] Tested object store failures and retries prior to rollout.
- [ ] Monitored Telegraf metric buffer separately from server WAL.
- [ ] Documented configuration, response semantics, and recovery steps for operations teams.

## 23. Version Scope and Caveats to Remember

This lesson describes **InfluxDB 3 Core with the Parquet storage engine**, aligned with configuration docs and release notes up through the 3.12.x branch.

- Core uses the Parquet storage engine; Enterprise may have its own upgraded storage engine.
- `no_sync` affects ACK timing relative to WAL persistence.
- `wal-max-buffered-writes` is enforced starting in 3.12 and can return 429.
- Several options were renamed in 3.11; legacy names may still be supported as deprecated aliases.
- Release 3.12.1 fixed a bug involving WAL flushes and forced snapshots that could lose acknowledged writes after restart in a specific failure scenario.
- Release 3.12.3 fixed `file` object store durability by syncing files and directories before write completion.
- Do not extrapolate compaction parameters from Enterprise upgraded storage engine docs to infer Core behavior.

Always verify exact-version docs, `influxdb3 serve --help`, release notes, and actual object storage behavior before applying configs to production.

## 24. Conclusion

The write path of InfluxDB 3 Core has multiple milestones to understand separately: data is validated, placed into the write buffer, flushed to the WAL, moved into the queryable buffer, and then snapshotted into Parquet. The WAL protects recent data and supports recovery; Parquet is the long-term storage format; the in-memory cache accelerates queries over recent Parquet data.

The most important durability decision is when the server acknowledges a write. The default `no_sync=false` waits for WAL persistence; `no_sync=true` reduces latency but returns responses before persistence finishes. Alongside this, object storage, WAL flush, snapshots, memory pools, and retry behavior all govern ingest reliability. Mastering these stages lets operations teams distinguish an accepted write, a WAL-durable write, and data persisted into Parquet.

## Official InfluxData References

1. InfluxDB 3 Core — *Data durability and write path*, validation, write buffer, WAL, queryable buffer, Parquet, and cache: https://docs.influxdata.com/influxdb3/core/reference/internals/durability/
2. InfluxDB 3 Core — *Configuration options*, object store, memory, WAL, snapshot, Gen1, and cache settings: https://docs.influxdata.com/influxdb3/core/reference/config-options/
3. InfluxDB 3 Core — *Storage engine*, Core's Parquet storage engine and differences from Enterprise: https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/
4. InfluxDB 3 Core — *Write data with the v3 write_lp API*, `no_sync`, `accept_partial`, and timestamp precision: https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/
5. InfluxDB 3 Core — *Troubleshoot write issues*, HTTP statuses, partial writes, memory, and debug logs: https://docs.influxdata.com/influxdb3/core/write-data/troubleshoot/
6. InfluxDB 3 Core — *Glossary*, WAL, WAL tail, and durability through restart: https://docs.influxdata.com/influxdb3/core/reference/glossary/
7. InfluxDB 3 Core — *Release notes*, durability and configuration changes in 3.11–3.12.3: https://docs.influxdata.com/influxdb3/core/release-notes/
8. InfluxDB 3 Core — *Write data using the CLI*, `no-sync`, timestamp precision, and write behavior: https://docs.influxdata.com/influxdb3/core/reference/cli/influxdb3/write/
