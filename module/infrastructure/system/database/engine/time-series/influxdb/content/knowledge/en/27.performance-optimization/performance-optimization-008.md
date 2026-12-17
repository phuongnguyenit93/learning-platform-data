# Optimizing Parquet, Cache, and Object Storage in InfluxDB 3

> **Chapter:** Performance Optimization  
> **Scope:** Optimizing InfluxDB 3 read/write paths and storage costs by understanding Parquet file layout, persistence/compaction cycles, data caches, and object storage requirements. This lesson distinguishes InfluxDB 3 Core, Enterprise using the Parquet engine, and Enterprise using the upgraded storage engine; do not apply one parameter set to every engine.
>
> **Expected Outcomes:** Explain the path from write buffer/WAL to Parquet; recognize how file count and file size affect queries; choose file cache, Last Value Cache (LVC), and Distinct Value Cache (DVC) by workload; configure S3/GCS/Azure/MinIO to meet consistency requirements; measure cache hits, file reads, and object-store latency; and tune parameters in a controlled manner.

## 1. Identify the Exact Product and Storage Engine Before Tuning

InfluxDB 3 comes in multiple deployment forms, not all sharing the same storage engine or allowing object-store administration.

| Product/engine | Relevant storage behavior | Typical tuning control |
| --- | --- | --- |
| InfluxDB 3 Core | Always uses Parquet storage engine; Parquet files stored in object store or filesystem | Can configure object store, file cache, query file limit, `gen1` duration, and LVC/DVC caches |
| InfluxDB 3 Enterprise, Parquet engine | Uses Parquet files and compactor to merge generations | Adds Enterprise compaction, cache, and node mode options |
| InfluxDB 3 Enterprise, upgraded storage engine | Uses `.pt` file format, no longer the standard Parquet engine | Has distinct snapshot, Gen0, L1–L4 compaction, and file-cache knobs |
| InfluxDB 3 Cloud/Cloud Dedicated | Storage infrastructure managed by InfluxData | Users only adjust published product options; cannot alter buckets, compactor, or internal settings |

### 1.1. Important Changes Starting in InfluxDB 3.11

InfluxDB 3 Core always uses the Parquet engine. InfluxDB 3 Enterprise introduces an upgraded storage engine:

- New Enterprise clusters created on 3.11+ default to the upgraded storage engine.
- Existing Enterprise clusters running 3.10 or earlier continue using the Parquet engine until administrators explicitly run an upgrade procedure.
- During an upgrade, existing Parquet data is converted to `.pt` format; during transition, queries may read across both storage layers.
- Once a cluster has fully migrated, Parquet-engine-only parameters may cease to apply.

Therefore, before modifying configuration, confirm:
1. Whether the product is Core, Enterprise, or Cloud.
2. The exact server version.
3. Whether an Enterprise cluster runs the Parquet or upgraded storage engine.
4. Which node mode is active: all-in-one, ingest, query, or compact.
5. Exact option names supported in that specific version.

With Enterprise, run **influxdb3 serve --help-all** and consult the storage engine configuration reference to verify options. Never copy a config file from an old cluster to a new one without checking the engine.

### 1.2. Cache Option Renames in 3.11

| Prior to 3.11 | From 3.11 | Meaning |
| --- | --- | --- |
| `--parquet-mem-cache-size` | `--file-cache-size` | RAM budget for data file cache |
| `--parquet-mem-cache-query-path-duration` | `--file-cache-recency` | Age window of data eligible for caching |
| `--disable-parquet-mem-cache` | `--disable-file-cache` | Disable data file cache |
| `--disable-data-file-cache` | `--disable-file-cache` | Another legacy name for disabling cache |

Legacy names may still be accepted as deprecated aliases in some versions; the server may log startup warnings. On the upgraded storage engine, legacy `--pt-*` options are no longer compatible; some legacy flags cause startup errors or are ignored. Use the current names matching your running version's documentation.

---

## 2. Understanding the Data Path and the Role of Parquet

InfluxDB 3 Core processes writes across multiple stages, each balancing data durability, write latency, query speed, and I/O cost.

~~~text
Client / Telegraf
       |
       v
Validate + in-memory write buffer
       |
       v
WAL (Write-Ahead Log) in object storage
       |
       v
Queryable buffer (recent data)
       |
       v
Parquet files in object storage
       |
       v
In-memory data-file cache
       |
       v
SQL / InfluxQL query
~~~

### 2.1. Write Buffer and WAL

Upon receiving a write request, InfluxDB validates the data and places it into the in-memory write buffer.

By default:
- The write buffer flushes to the WAL every second.
- When `no_sync=false` (default), the server acknowledges writes after WAL persistence finishes.
- `no_sync=true` can return responses before persistence finishes; avoid this mode if applications require default durability confirmation.

Shortening the WAL flush interval lowers the wait for durable writes, yet increases object writes and I/O. Lengthening the interval batches larger flushes, yet keeps data in the write buffer longer before flushing.

Do not change the WAL interval just to make dashboards see data faster. The queryable buffer already serves fresh data after WAL persistence; pinpoint what actually causes the latency.

### 2.2. Queryable Buffer

After WAL persistence completes, data moves into the queryable buffer so queries can read near-realtime data.

InfluxDB 3 Core documentation notes a default retention of up to roughly 900 WAL files—corresponding to roughly 15 minutes of data—in the buffer. Larger buffers can improve querying recent data but consume more memory.

If dashboard queries predominantly read the latest data, the queryable buffer and caches can serve most of the workload without scanning historical storage.

### 2.3. Persisting to Parquet

By default, InfluxDB 3 Core persists the oldest data in the queryable buffer into Parquet files in object storage roughly every 10 minutes. The most recent data—roughly 5 minutes—remains in the memory buffer as described in durability documentation.

Parquet is a columnar format:
- Data is stored by column rather than reading whole records.
- Queries selecting only certain fields skip reading unnecessary columns.
- Compression and encoding shrink storage footprint and I/O.
- Timestamps and file metadata help the engine prune data outside the time range or predicates.

Persisting more frequently reduces data kept in WAL/queryable buffers and shortens time to Parquet files, yet increases object-store operations. Persisting less frequently builds larger batches, yet holds data in buffers longer and can raise memory pressure.

### 2.4. Parquet Cache

Once Parquet files are persisted, InfluxDB 3 Core can retain recent files in an in-memory cache. Queries re-reading that data can skip an object-store round-trip.

Cache is not a durable database copy. Object storage remains the long-term source of truth; cache is purely an acceleration layer.

### 2.5. Many Small Parquet Files

A workload with small, continuous writes across many tables/partitions can generate numerous small files. This increases:
- Object-store GET/HEAD requests.
- Metadata and file-index work.
- File open/read overhead.
- Memory used for file metadata and query planning.
- Time needed to merge files during compaction.

Conversely, overly huge files are not always ideal either: a query reading a small slice of a large file may open or process more data than needed, raising memory and I/O time.

The objective is a file layout aligned with query size, time range, ingest cadence, and compaction capacity.

---

## 3. Gen1 Duration, `query-file-limit`, and Compaction

### 3.1. Gen1 Duration in the Parquet Engine

In InfluxDB 3 Core, `--gen1-duration` specifies the time span used to organize generation-1 Parquet data. Documented durations include `1m`, `5m`, and `10m`; the default is `10m`.

Example:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3 \
  --gen1-duration 10m
~~~

`gen1-duration` is neither a retention duration nor a query window. It determines how files are sliced chronologically in generation 1.

Smaller intervals:
- Produce smaller time-sliced files.
- Can help very narrow queries read less data.
- Increase file counts and object-store requests for long queries.
- Can raise metadata/compaction overhead.

Larger intervals:
- Can reduce file counts for the same time range.
- Can force short queries to touch files containing extraneous data.
- Increase data per file and affect cache working sets.

Do not alter `gen1-duration` merely to fix one slow query. Measure how many files queries actually read and characterize your workload's time ranges first.

### 3.2. Query File Limit

InfluxDB 3 Core provides `--query-file-limit`, capping how many Parquet files a single query may access. The documented default is `432`.

With `gen1-duration=10m`, 432 files correspond to roughly 72 hours at most in simple cases. Actual span can be shorter depending on how data was ingested and split across files.

Configuration example:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3 \
  --query-file-limit 432
~~~

Raising `query-file-limit` lets queries read more files, with trade-offs:
- Queries can slow down from opening/reading many files.
- Increases memory consumption and query planning work.
- Can cause process OOMs.
- With object storage, generates many GET requests—documentation warns this can reach two GETs per file.

Keep the default unless clear evidence dictates otherwise. If queries must span long history, prefer splitting time ranges into smaller queries or using Enterprise compaction rather than merely raising the limit.

### 3.3. Enterprise Parquet Compaction

In the Enterprise Parquet engine, the compactor merges Gen1 files into larger generations. Goals:
- Reduce files opened when querying long time ranges.
- Reduce metadata and object-store request overhead.
- Reorganize data for more efficient scans.
- Curb small-file accumulation at ingest rates.

Compaction is background work requiring CPU, memory, object-store bandwidth, and I/O. If ingest outpaces compaction, backlogs can grow and historical queries can suffer.

When inspecting compaction:
- Track file counts per generation.
- Track compaction duration and throughput.
- Check object-store latency.
- Check compactor CPU/memory and concurrency.
- Do not raise concurrency or budgets beyond RAM/object-store capacity.

Do not apply Enterprise compaction settings to Core as though Core offered identical compactor controls. Core and Enterprise have different storage management capabilities.

### 3.4. Enterprise Upgraded Storage Engine Is Not Parquet Tuning

Enterprise's upgraded storage engine uses the `.pt` format and a snapshot/Gen0/L1–L4 model distinct from the Parquet engine.

Options such as:
- `--snapshot-size`
- `--snapshot-duration`
- `--gen0-max-file-size`
- `--compactor-input-size-budget`
- `--l1-target-file-size` through `--l4-target-file-size`

belong to the upgraded storage engine and do not tune Parquet Gen1 sizing. If an Enterprise cluster runs the upgraded engine, consult the storage engine configuration reference instead of copying `gen1-duration` or Parquet compaction settings.

On new 3.11+ Enterprise clusters, the upgraded engine is the default. Older clusters can remain on Parquet until deliberately upgraded. Never run `--upgrade-pacha-tree` as a casual tuning step; it is a storage-engine migration requiring backups, staging validation, and an operational plan.

---

## 4. File Cache: Caching Parquet Files in RAM

### 4.1. What Problem Does File Cache Solve?

The file cache keeps frequently accessed data files in memory so queries do not re-download them from object storage every time.

Well suited for:
- Auto-refreshing dashboards over consistent time ranges.
- Repeated queries across recent hours/days.
- Multiple users viewing the same hot data.
- Workloads whose working set fits well inside total historical volume.

Less suitable for:
- Queries primarily scanning distant, random historical ranges.
- Ingest-only nodes serving no queries.
- Working sets vastly larger than RAM allocatable to cache.
- Workloads where object storage is already fast enough and caching yields negligible hits.

### 4.2. `file-cache-size`

In InfluxDB 3 Core, `--file-cache-size` sets the total memory budget for the data file cache. Values can be absolute sizes or RAM percentages, e.g., `4gb` or `20%`. Core's documented default is `20%`.

Example:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3 \
  --file-cache-size 4GB
~~~

Prior to 3.11, this was `--parquet-mem-cache-size`.

Increasing cache size can help when:
- Cache misses are high.
- Queries repeatedly hit the same files.
- Recent working set exceeds current cache size.
- Object-store latency is the bottleneck.

Increasing cache size can cause:
- Less RAM available for the execution memory pool.
- Less RAM available for queryable buffers and OS page cache.
- OOMs or swapping if total memory budgets exceed node capacity.
- Low payoff if queries are non-repetitive or access random data.

Do not set cache as high as possible. Budget across all memory consumers first, then benchmark.

### 4.3. `file-cache-recency`

`--file-cache-recency` defines the age window of data eligible for insertion into the file cache when accessed by queries. In InfluxDB 3 Core, the default is `5h`.

Example:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir /var/lib/influxdb3 \
  --file-cache-size 4GB \
  --file-cache-recency 24h
~~~

Prior to 3.11, this was `--parquet-mem-cache-query-path-duration`.

Longer windows:
- Allow caching older files.
- Help when dashboards frequently re-read the past 24 hours or several days.
- Can evict other hot files if the RAM budget remains fixed.

Shorter windows:
- Focus RAM on fresh data.
- Fit realtime dashboards and recent metrics.
- Offer little help for distant historical queries.

Choose recency from actual query distribution, not retention period alone. If data is kept for a year while dashboards read only the last 6 hours, there is no reason to cache a full year.

### 4.4. Disabling File Cache on Ingest-Only Nodes

If a node only ingests and serves no queries, file cache can consume RAM with zero benefit. In InfluxDB 3 Enterprise `ingest` node mode, documentation advises setting `--file-cache-size 0b` or `--disable-file-cache`.

Example:

~~~bash
influxdb3 serve \
  --node-id ingest01 \
  --mode ingest \
  --object-store s3 \
  --bucket telemetry-prod \
  --disable-file-cache
~~~

This option must be set explicitly; do not assume `--mode ingest` disables the cache automatically across all versions.

---

## 5. Table Index Cache, Last Value Cache, and Distinct Value Cache

File cache is not the only cache. InfluxDB 3 includes specialized caches for metadata and specific query patterns.

| Cache | Contents | Accelerated workloads | Primary cost |
| --- | --- | --- | --- |
| File/data cache | Parquet data files in RAM | Repeated queries over same files/time range | RAM sized to working set |
| Table index cache | Table metadata/indexes | Table/index lookups and query processing | RAM and concurrency |
| Last Value Cache (LVC) | Last N values per series | Latest-value dashboards, current state views | Cardinality × value count |
| Distinct Value Cache (DVC) | Distinct column value combinations | Filter dropdowns, host/site/device lists | Distinct combination count and max age |

### 5.1. Table Index Cache

InfluxDB 3 Core provides:
- `--table-index-cache-max-entries`, default `1000`.
- `--table-index-cache-concurrency-limit`, default `8`.

These options cap table index cache entries and concurrency. Increase them only with evidence that metadata/index lookups are a bottleneck and actual table/schema counts demand added capacity.

Do not confuse table index cache with file cache. Raising table-index entries does not cache more Parquet files.

### 5.2. Last Value Cache (LVC)

LVC stores the latest N values of selected fields grouped by key columns (typically tags). It suits:
- Device status tables.
- Current-value dashboards.
- Queries fetching last known values per host/sensor.
- Applications reading the newest few points instead of scanning long time ranges.

Example `home` schema:
- Tags: `room`, `wall`.
- Fields: `temp`, `hum`, `co`.

Create LVC:

~~~bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  --key-columns room,wall \
  --value-columns temp,hum,co \
  --count 5 \
  --ttl 30mins \
  homeLastCache
~~~

In this example:
- Each `(room, wall)` combination is a cache series key.
- Retains up to 5 latest values.
- Cache keeps only `temp`, `hum`, and `co` fields.
- TTL bounds cached data age.

Query LVC with SQL:

~~~sql
SELECT *
FROM last_cache('home', 'homeLastCache')
ORDER BY time DESC
~~~

InfluxQL does not support the `last_cache()` function. Use SQL to query LVC.

### 5.3. Calculating LVC Memory Footprint

Approximate stored row count:

~~~text
key_column_cardinality × count = number_of_rows
~~~

Example:
- 500 hosts.
- 4 CPU or interface types.
- 10 latest values.

Estimated row count: 500 × 4 × 10 = 20,000 rows.

Adding a `request_id` tag with millions of values causes cardinality to spike and makes the cache consume excessive RAM. Include only key columns needed by queries.

When creating an LVC:
- Select only essential series-identifying tags.
- Avoid multiple high-cardinality key columns.
- Pick a `count` sufficient for dashboards.
- Pick a TTL aligned with freshness needs.
- Decide between fixed `--value-columns` or automatic schema tracking.

When `--value-columns` is specified, newly added fields later are not automatically cached. Omitting that option allows non-key columns, including newly added ones, to be cached.

LVC is an in-memory cache. Stopping the server flushes the cache; after restart, there may be a window where values are unavailable until data reloads/new writes arrive. Never treat LVC as durable storage or a replacement for Parquet.

### 5.4. Distinct Value Cache (DVC)

DVC holds distinct value combinations of one or more columns. Commonly used for tag columns such as:
- `host`
- `site`
- `device_type`
- `region`

For example, a dashboard has dropdown selectors for site, city, and device. Instead of scanning the entire table for distinct values every load, create a DVC.

~~~bash
influxdb3 create distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  --columns site,device_type \
  --max-cardinality 10000 \
  --max-age 24h \
  sensorFilters
~~~

Parameters:
- `--columns`: columns to cache distinct values for, usually tags though string fields are allowed.
- `--max-cardinality`: cap on distinct combinations.
- `--max-age`: maximum age of cached values.
- Cache name must be unique within the table.

Query DVC with SQL:

~~~sql
SELECT *
FROM distinct_cache('sensor_readings', 'sensorFilters')
~~~

InfluxQL does not support the `distinct_cache()` function.

### 5.5. Cardinality and DVC Limits

DVC stores combinations of values. Picking three columns with cardinalities 100, 500, and 200 creates a theoretical combination space up to:

~~~text
100 × 500 × 200 = 10,000,000 combinations
~~~

Actual combinations may be fewer because not all values co-occur, yet capacity must be planned from real data.

Increasing `max-cardinality`:
- Allows retaining more values.
- Increases memory footprint.
- Can make DVC queries heavier.

Cache only columns actually used in filters. Never put fields with nearly unique per-event values into a DVC unless dashboards genuinely require them.

### 5.6. Managing and Inspecting Caches

List LVCs:

~~~bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table last_caches
~~~

List DVCs:

~~~bash
influxdb3 show system \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  table distinct_caches
~~~

Delete unneeded caches:

~~~bash
influxdb3 delete last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table home \
  homeLastCache
~~~

~~~bash
influxdb3 delete distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  sensorFilters
~~~

Manage caches as controlled resources:
- Assign an owner and purpose.
- Enforce cardinality/count caps.
- Schedule review dates.
- Benchmark queries before/after.
- Delete caches no longer used by workloads.

---

## 6. Choosing Object Storage Meeting Consistency Requirements

InfluxDB 3 uses object storage for Parquet files and, in Core, the object store also serves as the source of truth for catalog state. Core supports:
- `file`: local filesystem.
- `s3`: Amazon S3 and S3-compatible services.
- `google`: Google Cloud Storage.
- `azure`: Azure Blob Storage.
- `memory`: no actual persistence.
- `memory-throttled`: simulates partial cloud object-store latency/throughput; not for durable storage.

### 6.1. Choosing Storage by Environment

| Environment | Choice | Notes |
| --- | --- | --- |
| Local development | `file` | Data resides under `data-dir` |
| Ephemeral unit/performance experiments | `memory` or `memory-throttled` | Data is not durably persisted |
| Self-managed production on AWS | S3 | InfluxData documentation uses S3 as the reference object storage |
| Production on GCP | GCS | Uses service account and bucket |
| Production on Azure | Azure Blob Storage | Uses storage account and container/bucket per guidelines |
| S3-compatible storage | MinIO | Must satisfy object-store consistency semantics |

Never use `memory` in production requiring durability. Never treat a local filesystem as distributed object storage or an HA substitute.

### 6.2. Required Object-Store Consistency Semantics

InfluxDB 3 Core requires object stores to provide at least:

1. **Strong read-after-write consistency:** a GET immediately after a successful PUT must return the new object.
2. **Strong list-after-write consistency:** a LIST immediately after a successful PUT must see the new key.
3. **Conditional PUT / PUT-if-not-exists:** concurrent requests creating the same key must serialize; only one succeeds while others receive `AlreadyExists`.

These semantics matter because the catalog write path uses conditional PUTs to serialize catalog log writes, and nodes must immediately see writes created by peer nodes.

If a backend lacks these guarantees:
- The catalog can split-brain.
- Node startups can read stale state.
- Unexpected node state warnings can appear.
- Cluster behavior becomes unreliable.

Never select an object store on throughput numbers alone. Verify the consistency contract and vendor implementation.

### 6.3. Amazon S3

S3 is the reference object storage implementation against which InfluxDB 3 Core is built and tested.

Example configuration using environment variables:

~~~bash
export INFLUXDB3_NODE_ID=node0
export INFLUXDB3_OBJECT_STORE=s3
export INFLUXDB3_BUCKET=influxdb3-prod
export AWS_DEFAULT_REGION=ap-southeast-1
export AWS_ACCESS_KEY_ID="$INFLUXDB3_S3_ACCESS_KEY"
export AWS_SECRET_ACCESS_KEY="$INFLUXDB3_S3_SECRET_KEY"

influxdb3 serve
~~~

This illustrates passing parameters. In production:
- Prefer IAM roles/temporary credentials or supported credential providers.
- Never commit access keys/secrets into shell scripts.
- Scope IAM permissions to the needed bucket/prefix.
- Enable encryption at rest per organizational policy.
- Enforce HTTPS.
- Monitor request latency, throttling, retries, and authorization errors.
- Configure lifecycle policies compatible with retention/backup needs; never manually delete objects still referenced by InfluxDB.

### 6.4. Google Cloud Storage and Azure Blob Storage

For GCS:
- Specify `--object-store google`.
- Specify the bucket.
- Configure the service account per official documentation.
- Ensure read/write/list/delete permissions required for engine lifecycle.

For Azure:
- Specify `--object-store azure`.
- Configure storage account and access credentials.
- Ensure endpoint and container permissions are configured properly.

Do not mix S3 credential flags into GCS/Azure configurations. Follow provider-specific documentation and validate permissions with a test instance before ingesting production data.

### 6.5. MinIO and S3-Compatible Storage

InfluxDB 3 Core connects to MinIO over the S3-compatible API. MinIO deployments must meet the same consistency semantics Core requires from object stores.

InfluxData documentation recommends:
- Using locally attached storage.
- Using filesystems with strong POSIX semantics such as XFS.
- Avoiding NFS-backed storage.
- Avoiding multi-instance MinIO topologies sharing a single backing volume if that topology can violate consistency semantics.

Do not assume every S3-compatible service is fully compliant. Test conditional PUT, read-after-write, and list-after-write before deploying.

### 6.6. Validating Object Storage After Configuration

After startup:
1. Check `influxdb3 serve` logs to confirm connection and catalog initialization succeeded.
2. Verify the bucket/prefix was created properly.
3. Write a small test dataset.
4. Query the data immediately after writing.
5. Restart the node in the test environment and confirm catalog/data remain readable.
6. Monitor GET/PUT/LIST errors and request latency.
7. Confirm credentials do not appear in logs.

Never manually delete or modify objects inside the bucket to clean up space. Files may still be referenced by the catalog.

---

## 7. Tuning Object-Store Connections and Requests

InfluxDB 3 Core offers network/object-store parameters:

| Option | Purpose | Documented default |
| --- | --- | --- |
| `--object-store-connection-limit` | Caps connections to network object store | `16` |
| `--object-store-request-timeout` | HTTP request timeout to object store | `30s` |
| `--object-store-max-retries` | Maximum retry attempts | Check version config reference |
| `--object-store-retry-timeout` | Total retry duration budget | Check version config reference |
| `--object-store-http2-only` | Force HTTP/2 | Disabled unless set |
| `--object-store-tls-ca` | CA PEM for TLS to object store | Unset when using public CAs |

### 7.1. Connection Limit

Increasing the connection limit can help when:
- Many concurrent queries read numerous Parquet files.
- Compaction and queries access object storage simultaneously.
- Object store and network have spare capacity.

Increasing the connection limit can cause:
- Request concurrency exceeding quotas.
- Throttling or 503 errors from the provider.
- Increased memory and socket usage.
- Worse object-store contention.

Do not raise the connection limit solely because the default seems small. Check latency, request queues, throttling, and concurrent query counts first.

### 7.2. Request Timeout and Retries

Too short a timeout triggers retries on healthy requests; too long a timeout lets queries/writes hold resources while object storage is failing.

Retries improve resilience against transient network glitches, yet excessive retries increase:
- Total request time.
- Duplicate request volume.
- Pressure on a throttling provider.
- Backlog recovery time.

Base timeouts/retries on provider latency distributions and retryable errors. Never retry credential errors, missing buckets, or policy denials endlessly.

### 7.3. TLS and Private CAs

If the object store uses a private CA, supply the CA PEM via `--object-store-tls-ca` or its corresponding environment variable. Never enable `--object-store-tls-allow-insecure` in production; it disables certificate verification and is strictly for testing.

### 7.4. Credentials and Secret Handling

Never pass access keys inline in command history or world-readable systemd unit files.

Prefer:
- IAM roles or workload identity.
- Temporary credentials.
- Secret managers.
- Credential files with restricted permissions.
- Regular rotation and auditing.

Ensure the service account has only the bucket/prefix permissions needed, yet enough to create, read, list, and manage engine files.

---

## 8. Optimizing Queries to Reduce Parquet Reads

Cache and object storage address only part of performance. Query patterns govern how many files the engine opens and how many columns it reads.

### 8.1. Always Bound the Time Range

Example query unsuitable for routine dashboards:

~~~sql
SELECT *
FROM cpu
ORDER BY time DESC
LIMIT 100
~~~

This query lacks a time predicate; the engine may inspect far more data/files than needed.

Example bounding time range and columns:

~~~sql
SELECT
  time,
  host,
  usage_user,
  usage_system
FROM cpu
WHERE time >= now() - INTERVAL '1 hour'
  AND host = 'app-01'
ORDER BY time DESC
LIMIT 1000
~~~

Time predicates prune files/partitions outside the needed span. Tag predicates shrink series/rows. Selecting only needed columns leverages the columnar layout.

### 8.2. Avoid `SELECT *`

Parquet stores data by column. `SELECT *` forces queries to fetch every column in the output, even if a dashboard only displays a couple of fields.

Do:
- Explicitly select `time`, tags, and fields to display.
- Avoid pulling payload/debug fields into dashboards when unused.
- Query only fields required for calculations.
- Separate aggregate queries from detail queries when goals differ.

### 8.3. Filter Early and Selectively

Prefer:
- Specific database/table.
- Narrowest time range meeting requirements.
- Selective tag predicates.
- Field predicates applied after bounding time range.
- Windowed aggregation matching display needs.

Example:

~~~sql
SELECT
  date_bin(INTERVAL '1 minute', time) AS minute,
  host,
  AVG(usage_user) AS avg_cpu
FROM cpu
WHERE time >= now() - INTERVAL '6 hours'
  AND host IN ('app-01', 'app-02')
GROUP BY 1, host
ORDER BY minute
~~~

This illustrates a 6-hour dashboard query. If a dashboard shows only the last 15 minutes, shrink the time range accordingly.

### 8.4. Avoid Overly Long Queries in a Single Request

When an API must export months of data:
- Split by day/week/month.
- Cap concurrency of export jobs.
- Write outputs chunk by chunk.
- Retry failed chunks instead of restarting the full export.
- Do not raise `query-file-limit` before inspecting compaction and file layout.

Smaller queries reduce peak memory and simultaneously opened object files.

### 8.5. Use Specialized Caches for Repeated Queries

- Latest-state dashboards: consider LVC.
- Filter dropdowns: consider DVC.
- Repeated time-range queries: file cache.
- Repeated schema/metadata queries: table index cache.

Do not create caches on every table by default. Build caches from measured query workloads and benchmark before/after.

---

## 9. Measuring Performance and Identifying Bottlenecks

Before changing settings, capture a baseline across at least one representative load cycle.

### 9.1. Metrics to Monitor

| Group | Metrics | Interpretation |
| --- | --- | --- |
| Write | Points/second, write latency, rejected writes | Identifies ingest bottlenecks |
| WAL | File count, flush latency, backlog | Checks write buffer/WAL persistence |
| Parquet | File count, file size distribution, `gen1` age | Detects small files or compaction backlogs |
| Query | P50/P95/P99 latency, timeouts, rows read/returned | Detects excessive query scans |
| File cache | Hits/misses, evictions, memory usage | Checks whether working set fits in cache |
| Object store | GET/PUT/LIST latency, 429/5xx, retries | Identifies storage/network bottlenecks |
| Host | Per-core CPU, RAM, swap, disk I/O wait | Detects resource exhaustion or thread imbalance |

Never use cache hit rate alone as an optimization target. A query can remain slow despite high hit rate if it scans too many rows; conversely, infrequent queries may have low hit rates yet meet SLAs easily.

### 9.2. Inspecting System Tables

In versions supporting system tables, inspect file metadata and cache inventories via SQL:

~~~sql
SELECT *
FROM system.parquet_files
LIMIT 50
~~~

View created caches:

~~~sql
SELECT *
FROM system.last_caches
~~~

~~~sql
SELECT *
FROM system.distinct_caches
~~~

System tables provide current state visibility. Correlate them with server logs and external metrics for long-term history.

### 9.3. Query Telemetry

In InfluxDB 3 Enterprise, the query telemetry endpoint provides detailed execution data, including:
- `query_id`
- `execution_time_us`
- Per-chunk statistics
- `cache_stats`
- `file_stats`

Example:

~~~bash
curl --request GET \
  "http://localhost:8181/api/v3/query_sql_telemetry" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN"
~~~

Use `query_id` to correlate telemetry with a recently executed query. Inspect cache hit rates and file-level reads to check whether queries open too many files or caches underperform.

Endpoints and fields can vary across versions/editions; verify API docs for your running server.

### 9.4. Comparing Rows Read vs. Rows Returned

For Enterprise's upgraded storage engine, performance tuning docs offer reference ratios:
- Rows read/returned below 100:1 is healthy.
- Above 1000:1 signals predicates should be reviewed.

This is guidance for the upgraded storage engine, not a universal SLA for every Core/Parquet workload. Still, high ratios commonly indicate queries scan unnecessary data.

### 9.5. Controlled Benchmarking

For each tuning cycle:
1. Record version, storage engine, and current configuration.
2. Select a representative query set.
3. Capture baseline over identical data spans and concurrency.
4. Change one parameter.
5. Re-run the identical workload.
6. Compare latency, memory, object requests, hit rate, and write throughput.
7. Retain changes only when target metrics improve without degrading others.

Never alter `file-cache-size`, `query-file-limit`, `gen1-duration`, and object-store connection limits simultaneously; isolating cause becomes impossible.

---

## 10. Example Configurations by Workload

The values below are starting examples for the InfluxDB 3 Core Parquet engine, not universal production sizing.

### 10.1. Realtime Dashboard Workload

Characteristics:
- Dashboards continuously query the last 15 minutes to 6 hours.
- Repetitive queries.
- Low latency required.
- Can use LVC for latest values and DVC for dropdowns.

Example:

~~~bash
influxdb3 serve \
  --node-id dashboard-node \
  --object-store s3 \
  --bucket telemetry-prod \
  --file-cache-size 4GB \
  --file-cache-recency 6h \
  --object-store-connection-limit 16
~~~

Strategy:
- Cache recent files matching dashboard time ranges.
- Use LVC for latest values when queries genuinely want last-N per series.
- Use DVC for host/site/device lists.
- Never allow dashboards to query full history on every refresh.

### 10.2. Historical Analytics Workload

Characteristics:
- Long time-range queries.
- Many fields and aggregations.
- Few exact repeated queries.
- May benefit from Enterprise Parquet compaction.

Strategy:
- Specify explicit time ranges and columns.
- Check `query-file-limit` and actual file counts.
- Use Enterprise Parquet compaction if available and suitable.
- Avoid over-sizing file cache if historical working sets are huge.
- On Core, break long queries into time windows if hitting file limits.

### 10.3. Ingest-Heavy Workload

Characteristics:
- Concurrent Telegraf agents writing.
- Queries primarily read recent data.
- Object store handles heavy WAL/Parquet writes.

Strategy:
- Monitor write throughput, WAL flushes, and object-store latency.
- Ensure query execution memory pool suffices for Parquet persistence.
- On non-querying nodes, avoid allocating unneeded file cache.
- Watch for object-store throttling and retries.
- Do not shrink WAL flush interval without measuring I/O cost and write latency.

### 10.4. Mixed Workload

Characteristics:
- Continuous ingest.
- Realtime dashboards.
- Periodic historical queries.

Strategy:
- Start with default file cache.
- Characterize recent working set and query distribution.
- Apply LVC/DVC for specific repeated query patterns.
- Cap query concurrency and export jobs.
- Benchmark peak ingest alongside peak dashboard traffic.

---

## 11. Practice Lab: Optimizing a Sensor Dashboard with Parquet and Caches

Suppose a system has:
- 2,000 sensors.
- Each sensor sends temperature/humidity every 10 seconds.
- Dashboard displays current values per sensor.
- Dropdowns filter by `site` and `device_type`.
- Dashboard usually views the last 6 hours.
- InfluxDB 3 Core uses S3 as object store.

### Step 1 — Verify Data and Schema

Example Line Protocol:

~~~text
sensor_readings,site=warehouse-a,device_type=temperature,device_id=sensor-001 temp=27.4,humidity=62.1 1796630400000000000
~~~

Ensure:
- `site`, `device_type`, `device_id` are tag columns.
- `temp`, `humidity` are numeric fields.
- Timestamps are sent with proper precision.
- Do not place request IDs or continuously changing values into tags unless needed for filtering.

### Step 2 — Configure File Cache

Start with 4GB and 6-hour recency in the benchmark environment:

~~~bash
influxdb3 serve \
  --node-id sensor-node \
  --object-store s3 \
  --bucket sensor-prod \
  --file-cache-size 4GB \
  --file-cache-recency 6h
~~~

Measure query latency and memory. If dashboard working set is larger, scale up incrementally; if queries rarely repeat, shrink cache to preserve RAM for execution memory.

### Step 3 — Create LVC for Latest Values

~~~bash
influxdb3 create last_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  --key-columns device_id \
  --value-columns temp,humidity \
  --count 1 \
  --ttl 5mins \
  sensorLatest
~~~

Query:

~~~sql
SELECT *
FROM last_cache('sensor_readings', 'sensorLatest')
~~~

Cross-check against direct time-series queries. If the cache misses devices that have been silent for a while, check TTL and cache semantics.

### Step 4 — Create DVC for Dropdowns

~~~bash
influxdb3 create distinct_cache \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  --table sensor_readings \
  --columns site,device_type \
  --max-cardinality 1000 \
  --max-age 24h \
  sensorFilters
~~~

Query:

~~~sql
SELECT *
FROM distinct_cache('sensor_readings', 'sensorFilters')
~~~

### Step 5 — Write Dashboard Query with Time Predicate

~~~sql
SELECT
  time,
  device_id,
  temp,
  humidity
FROM sensor_readings
WHERE time >= now() - INTERVAL '6 hours'
  AND site = 'warehouse-a'
ORDER BY time DESC
LIMIT 5000
~~~

Avoid `SELECT *` when only two fields are needed. Measure query telemetry if supported by your version/edition.

### Step 6 — Measure Before and After

Record:
- P50/P95 query latency.
- Parquet files read.
- File cache hits/misses.
- Object-store GET latency and request count.
- RAM usage.
- LVC/DVC memory footprint.
- Query rows read/returned.

If LVC/DVC speeds up queries yet consumes excessive RAM, trim key columns/`count`/`max-cardinality` or drop unnecessary caches.

### Step 7 — Test After Restart

Restart in the test environment:
- Verify file cache warms back up via queries.
- Verify LVC/DVC populate after load/rebuild.
- Confirm dashboards do not rely on caches as the sole data source.
- Compare cache results against Parquet/object-store data.

### Completion Criteria

- [ ] Distinguish Core Parquet engine from Enterprise upgraded `.pt` engine.
- [ ] Understand write buffer, WAL, queryable buffer, and Parquet persistence.
- [ ] Know the roles of `gen1-duration` and `query-file-limit`.
- [ ] Distinguish file cache, table index cache, LVC, and DVC.
- [ ] Calculate LVC `cardinality × count`.
- [ ] Choose appropriate DVC columns and `max-cardinality`.
- [ ] Know LVC/DVC use SQL cache functions.
- [ ] Select object stores satisfying consistency semantics.
- [ ] Configure credentials via secrets/environment, never hardcoded.
- [ ] Understand tuning limits for object-store connections/retries.
- [ ] Use time predicates and explicit column selection.
- [ ] Query `system.parquet_files` and cache inventories when supported.
- [ ] Measure query telemetry and benchmark before/after.
- [ ] Never apply Parquet flags to Enterprise's upgraded storage engine.

---

## 12. Common Issues and Remediation

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Dashboard queries slow even on recent data | File cache cold or query lacks time bounds | Add time predicate, measure cache hits/misses |
| Historical query hits `query-file-limit` | Too many Parquet files in time range | Split query into time windows; evaluate Enterprise compaction |
| Raising `query-file-limit` causes OOM | Query opens too many files and consumes memory | Restore sensible limit, split queries |
| Low file cache hit rate | Cache too small, recency too short, or random access | Measure working set and adjust size/recency incrementally |
| Larger file cache does not improve latency | Bottleneck is query scan, DataFusion, or object store | Inspect `file_stats` and query execution profile |
| DVC consumes excessive RAM | High-cardinality columns or large `max-cardinality` | Trim columns and `max-cardinality` |
| LVC misses latest queries | Key columns do not match series or `count`/TTL too low | Redesign key columns, `count`, and TTL |
| Cache lacks data after restart | In-memory cache warming/reloading or only tracking new writes during recovery | Query underlying data and wait for warmup; never use cache as durable store |
| Object store returns 429/503 | Request concurrency/quota or provider throttling | Check connection limit, retries, and provider metrics |
| Abnormal catalog/node state | Object store lacks strong consistency/conditional PUT | Verify backend semantics, avoid unsupported topologies |
| MinIO instability | NFS/shared backing volume violating consistency assumptions | Use locally attached POSIX-strong filesystem as recommended |
| Enterprise flags have no effect | Cluster runs upgraded engine rather than Parquet | Confirm storage engine and use matching config reference |
| Cache budget causes query failures on upgraded Enterprise | Hard cache limit insufficient for files and concurrent queries | Raise budget within RAM limits or cut concurrency/working set |
| Growing compaction backlog | Compactor budget or object-store latency cannot match ingest | Monitor file counts, compactor, and object-store metrics |

---

## 13. Production Checklist

### Engine and Version

- [ ] Confirmed Core vs. Enterprise.
- [ ] Confirmed Parquet engine vs. upgraded `.pt` engine.
- [ ] Confirmed version and exact option names.
- [ ] Parquet compaction options are not mixed with upgraded storage engine options.
- [ ] Staging benchmark completed before major changes.

### Parquet and Queries

- [ ] Query time ranges explicitly bounded.
- [ ] Only necessary columns selected.
- [ ] `query-file-limit` not raised merely to bypass long query scans.
- [ ] File counts and file size distributions monitored.
- [ ] Enterprise compaction has no sustained backlog.
- [ ] Exports/backfills split into reasonable windows.

### Caches

- [ ] File cache size fits within total memory budget.
- [ ] `file-cache-recency` reflects recent working set.
- [ ] Ingest-only nodes do not hold unnecessary caches.
- [ ] LVC caches only needed fields and key columns.
- [ ] LVC `count`/TTL match queries.
- [ ] DVC columns/`max-cardinality`/`max-age` are bounded.
- [ ] Memory and cache hits/misses monitored.
- [ ] Caches are not treated as durable data sources.

### Object Storage

- [ ] Provider guarantees strong read-after-write.
- [ ] Provider guarantees strong list-after-write.
- [ ] Provider supports conditional PUT semantics.
- [ ] Bucket/prefix and IAM permissions scoped properly.
- [ ] Credentials not hardcoded.
- [ ] TLS and CAs properly configured.
- [ ] Connection limit, timeouts, and retries grounded in metrics.
- [ ] Never manually alter/delete files still referenced by the catalog.
- [ ] MinIO avoids unsupported NFS/shared backing topologies.

### Monitoring and Configuration Changes

- [ ] Baselines recorded for write throughput and query latency.
- [ ] Object-store latency/request metrics collected.
- [ ] Cache/file read telemetry collected where supported.
- [ ] Alerts set for OOM, swap, WAL/file backlogs, and object-store errors.
- [ ] Only one parameter group changed per iteration.
- [ ] Before/after configs and benchmark results documented.
- [ ] Rollback plan exists to restore known-good configuration.

**Key takeaway:** Parquet, caches, and object storage are interconnected yet solve distinct problems. Parquet governs data layout and reading; caches hold hot working sets to cut object-store reads; object storage provides durable storage and consistent semantics for catalog/data. Always confirm storage engine and version before tuning parameters, locate bottlenecks via query/file/cache telemetry, and test one option change at a time.

## Official References

1. [InfluxDB 3 Core — Data durability and write path](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/) — write buffer, WAL, queryable buffer, Parquet persistence, and in-memory file cache.
2. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/) — object store, `gen1-duration`, `query-file-limit`, file cache, and cache options.
3. [InfluxDB 3 Core — Configure object storage](https://docs.influxdata.com/influxdb3/core/object-storage/) — S3/GCS/Azure/MinIO and consistency requirements.
4. [InfluxDB 3 Core — Use Amazon S3](https://docs.influxdata.com/influxdb3/core/object-storage/s3/) — S3 reference implementation and object-store requirements.
5. [InfluxDB 3 Core — Use MinIO](https://docs.influxdata.com/influxdb3/core/object-storage/minio/) — S3-compatible API, locally attached storage, and topologies to avoid.
6. [InfluxDB 3 Core — Manage the Last Value Cache](https://docs.influxdata.com/influxdb3/core/admin/last-value-cache/) — key columns, value count, TTL, memory, and `last_cache()` queries.
7. [InfluxDB 3 Core — Manage the Distinct Value Cache](https://docs.influxdata.com/influxdb3/core/admin/distinct-value-cache/) — columns, `max-cardinality`, `max-age`, and `distinct_cache()` queries.
8. [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/) — differences between Parquet engine and upgraded `.pt` engine, upgrade/migration.
9. [InfluxDB 3 Enterprise — Storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — file cache, snapshots, Gen0, compactor, and L1–L4 options.
10. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/) — baseline, query/cache metrics, object-store latency, and tuning workflow.
11. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/) — system tables, query telemetry, `cache_stats`, and `file_stats`.
12. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — upgraded storage engine default as of 3.11+ and version changes.
13. [InfluxDB 3 Core — SQL time and date functions](https://docs.influxdata.com/influxdb3/core/reference/sql/functions/time-and-date/) — `DATE_BIN`, time windows, and date functions.
