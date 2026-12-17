# In-Memory Data Read Path and Parquet Files

> **Chapter:** InfluxDB 3 Engine  
> **Scope:** Trace how an InfluxDB 3 query reads recent data from the queryable buffer, reads historical data from Parquet files, leverages the in-memory file cache, and combines data sources within a single result. This lesson focuses on the Parquet storage engine of InfluxDB 3 Core and Enterprise clusters still running the Parquet engine.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish the write buffer, WAL, queryable buffer, Parquet files, in-memory file cache, and query execution memory.
2. Describe the data path from when data is written until it becomes queryable in the recent-data region and the persisted region.
3. Explain why a single query may read both recent data and historical data simultaneously.
4. Distinguish a cache hit from source data in object storage; understand that the cache can be evicted without data loss.
5. Understand Parquet's role in columnar storage, projection, and pruning.
6. Interpret default intervals for WAL flush, queryable buffer, and Parquet persistence without treating them as latency guarantees.
7. Recognize cache configuration names before and after InfluxDB 3.11.
8. Distinguish Core's Parquet engine from Enterprise's upgraded storage engine from 3.11 onward.
9. Diagnose slow queries using time range, file counts, cache budget, object-store latency, and memory pressure.

## 2. Big Picture of the Read Path

InfluxDB 3 does not force every query to read from a single storage tier. Newly written data may reside in the WAL/queryable buffer; older data is converted into Parquet files; a portion of recent Parquet files may already be cached in memory. The query engine selects and reads the required sources based on the query's time range, table, and conditions.

~~~mermaid
flowchart TD
    A["Write request"] --> B["Validate + write buffer (RAM)"]
    B --> C["WAL flush / object store"]
    C --> D["Queryable buffer"]
    D --> E["Query reads recent data"]
    D --> F["Parquet persistence"]
    F --> G["Parquet files in object storage"]
    G --> H["In-memory file cache"]
    H --> I["Query reads cached files"]
    G --> J["Query reads files from object storage"]
    E --> K["Query engine merges sources"]
    I --> K
    J --> K
    K --> L["Filter / aggregate / result"]
~~~

The diagram illustrates the main layers of the data path in the Parquet engine. Actual routing, file persistence timing, and how a query distributes work also depend on configuration, ingest load, cache state, and product version.

### 2.1. Six Concepts to Distinguish

| Component | Where it resides | Role | Is it durable source data? |
|---|---|---|---|
| **Write buffer** | RAM | Receives and batches validated writes before WAL flush | This buffer alone cannot be treated as durable storage |
| **WAL** | Object storage or configured storage | Write-ahead log for recovery and durability | Yes; the WAL tail remains durable even before Parquet conversion |
| **Queryable buffer** | Recent data region kept ready for queries | Supplies recent data for queries | Backed by persisted WAL data; not a query-result cache |
| **Parquet files** | Object storage or local object-store backend | Stores persisted data for historical queries | Yes; the long-term storage layer of the Parquet engine |
| **In-memory file cache** | RAM | Retains recently read data files to reduce object storage accesses | No; cache can be evicted and reloaded |
| **Query execution memory** | RAM, per memory pool | Used for scans, batches, sorts, aggregates, joins, and query processing | No; temporary working memory |

Do not refer to all of these components as "cache." The WAL is the durability layer; the queryable buffer is the query source for recent data; the file cache is a cache of persisted files; execution memory is temporary working memory during query execution.

## 3. How Does Recent Data Become Queryable?

### 3.1. The Write Buffer Is Only the Initial Ingestion Stage

When InfluxDB receives a write request, the server validates the data and places valid data into the in-memory write buffer. This step batches writes before writing the WAL.

The write buffer is not synonymous with the queryable buffer. They are two distinct stages:

- Write buffer: newly received data awaiting flush.
- Queryable buffer: data that has passed WAL persistence and entered the region ready to serve recent queries.

### 3.2. WAL Flush Establishes the Durability Boundary

Per current InfluxDB 3 Core documentation, the WAL is flushed on a default interval of **1 second**. The WAL is written to the object store; when `no_sync=false` (the default), the server waits for WAL persistence before sending the write confirmation response.

If `no_sync=true`, the server can return a response without waiting for persistence to finish. Therefore, applications should not interpret every response as proof that data has passed WAL flush.

The WAL tail is the newest data in the WAL that has not yet been persisted beyond the WAL. The WAL tail is still durable; "not yet persisted to Parquet" does not mean data has not been durably written.

### 3.3. The Queryable Buffer Serves Recent Data

After WAL persistence completes, data is placed into the queryable buffer so the query engine can read it. Core documentation describes the server keeping up to **900 WAL files by default, roughly equivalent to 15 minutes of data**, in this buffer.

The 15-minute figure describes default configuration, not a guarantee that every written point appears in queries for exactly 15 minutes or that every workload has the same hot window. Ingest rate, WAL size, flush/snapshot settings, and machine load affect actual timing.

### 3.4. The WAL Remains Queryable Across Restarts

The WAL is a durability layer, not a pure-RAM cache. InfluxDB 3 documentation notes that points in the WAL are queryable and survive system reboots. When the process restarts, the WAL is replayed/flushed through the recovery mechanism before the server accepts new writes.

This helps distinguish two scenarios:

- File cache eviction: queries can re-read Parquet files from object storage.
- Process restart: data persisted in the WAL does not vanish simply because RAM regions were freed.

## 4. Parquet Persistence Moves Recent Data to Long-Term Storage

In the Parquet engine, InfluxDB periodically converts older data from the queryable buffer into Parquet files.

Current Core documentation describes:

- Parquet persistence runs on a default **10-minute** interval.
- The oldest data in the queryable buffer is written as Parquet files to the object store.
- A window of the newest data, documented as roughly **5 minutes**, remains in the memory/queryable buffer.
- Conversion to Parquet uses the query execution memory pool configured via `--exec-mem-pool-size`.

These 10-minute and 5-minute marks are documented defaults/behaviors for the Parquet engine. They do not constitute an SLA on when data appears in queries or the exact moment a point becomes Parquet.

### 4.1. WAL Tail and Parquet Are Two Distinct States

| State | Meaning |
|---|---|
| Present in WAL/queryable buffer | Data is WAL-persisted and queryable |
| Converted to Parquet | Data has been written to the long-term analytical file format |
| Parquet file cached | Queries can read the recent file from RAM instead of re-fetching from the object store |

A point can already be durable in the WAL without yet being placed into Parquet. Once persistence completes, data appears in Parquet files and the corresponding WAL segment is managed per the engine's lifecycle/snapshot rules.

### 4.2. Why Not Write a Parquet File for Every Point?

Writing each point as its own file would produce too many small files and inflate metadata, object-store request, and query planning overhead. InfluxDB batches data before persisting to generate files better suited to analytical workloads.

Parquet is a columnar format:

- Queries can read only the required columns rather than whole records.
- Columnar data can be compressed efficiently.
- File and row-group metadata/statistics can help prune data that cannot satisfy predicates.
- Files can be compacted to improve layout and reduce the overhead of reading many small files.

## 5. Queries Read Both Recent Data and Historical Data

Suppose sensors continuously emit temperature. A query requesting data from 20 minutes ago up to the present may need to:

1. Read the newest slice from the queryable buffer.
2. Read the persisted slice from Parquet files.
3. Read files from the in-memory file cache if those files are cached.
4. Fetch files from object storage if there is no cache hit.
5. Merge results and apply query filters/aggregates.

~~~mermaid
flowchart TD
    A["Query: time range + table + filters"] --> B["Resolve required time/data ranges"]
    B --> C["Recent queryable buffer"]
    B --> D["Persisted Parquet data"]
    D --> E{"File cache hit?"}
    E -->|Yes| F["Read cached file"]
    E -->|No| G["Fetch from object storage"]
    C --> H["Merge/coordinate read results"]
    F --> H
    G --> H
    H --> I["Apply remaining query operators"]
    I --> J["Return rows"]
~~~

This is a conceptual model. Not every query touches all three sources. A query requesting only very recent data may primarily read the queryable buffer; a historical query may primarily read Parquet; a query spanning the boundary between the two regions may require both.

### 5.1. Do Not Stitch WAL and Parquet Manually at the Application Layer

Applications should simply issue a single query for the desired time range. The engine manages internal sources and handles overlapping data regions according to storage engine rules.

Do not query the queryable buffer and Parquet separately and combine them with `UNION ALL` out of an assumption that data lives in two separate places. Doing so can return duplicates, miss rows, or produce inconsistencies while persistence is in progress.

### 5.2. The Hot/Cold Boundary Shifts Over Time

The boundary between recent data and persisted data moves as WAL flushes, snapshots, and Parquet persistence execute. Therefore:

- Do not hardcode "the last 15 minutes are always in RAM."
- Do not assume all older data must be downloaded from object storage; recent files may already be in the file cache.
- Do not assume repeated runs of a query always achieve the same cache hit ratio.
- When measuring latency, record the query time range and cache state if available.

## 6. In-Memory File Cache: Accelerating Parquet Reads

After data becomes Parquet, InfluxDB can cache recent files in RAM. Queries reading cached files can avoid re-downloading files from object storage, reducing latency and network I/O.

The file cache has three characteristics:

1. **Bounded capacity:** the cache uses a memory budget; when full, the engine must prune/evict entries per its policy.
2. **Recency-bounded:** only files whose timestamps fall within the recency window are cached when accessed by a query, per configuration.
3. **Not the sole data source:** the original Parquet files remain in the object store; losing or clearing the cache does not lose source files.

### 6.1. File Cache Differs from the Queryable Buffer

| Criterion | Queryable buffer | In-memory file cache |
|---|---|---|
| Data | WAL-backed recent data | Persisted data files |
| Purpose | Make recent data ready for queries | Avoid re-downloading Parquet files from the object store |
| Lifecycle | Tied to WAL/snapshot/persistence | Tied to cache budget, recency, and eviction |
| Cache loss | Not a primary cache-loss concept for the buffer | Source files can still be read from the object store |
| Primary impact | Freshness and queryability of recent data | Latency/I/O when querying persisted data |

### 6.2. File Cache Differs from Query Execution Memory

`--exec-mem-pool-size` allocates budget for query processing and operations such as converting data to Parquet. The file cache is the budget for data files kept in RAM. These two memory pools serve different purposes.

A query can:

- Have a cache hit yet still need substantial execution memory to join/sort/aggregate.
- Have a cache miss yet still run fast if files are small or the object store has low latency.
- Have a cache hit yet remain slow because it requests many columns, many groups, or heavy transformations.

Do not increase the file cache to solve every out-of-execution-memory error; nor should you increase execution memory just because object-store reads are slow.

## 7. Object Storage Holds Parquet Files

InfluxDB 3 Core can use object storage or local disk through supported object-store backends. Documented object storage options include:

- Amazon S3.
- MinIO via S3-compatible API.
- Google Cloud Storage.
- Azure Blob Storage.

In cloud deployments, cold-cache queries may have to read files from the object store. Performance then depends on:

- Latency and throughput of object storage.
- Network path, TLS, and connection reuse.
- File sizes and number of files to open.
- Number of columns read and pruning effectiveness.
- Number of concurrent queries accessing files/cache.

Core requires an object store with appropriate consistency semantics, including strong read-after-write, strong list-after-write, and conditional PUT for catalog operations. Backends failing to meet these requirements can cause inconsistent catalog or node states; do not select an object storage backend solely because it exposes an S3-like API.

## 8. File Cache Configuration in InfluxDB 3 Core

Option names changed in InfluxDB 3.11. For current Core:

| Current option | Meaning | Default in Core docs |
|---|---|---|
| `--file-cache-size` | Total budget for the in-memory data file cache | `20%` of available RAM |
| `--file-cache-recency` | Age window of data eligible to be cached when accessed | `5h` |
| `--disable-file-cache` | Disable the data file cache | `false` (cache enabled) |

Prior to InfluxDB 3.11, the legacy names were:

| Pre-3.11 name | Name from 3.11 |
|---|---|
| `--parquet-mem-cache-size` | `--file-cache-size` |
| `--parquet-mem-cache-query-path-duration` | `--file-cache-recency` |
| `--disable-parquet-mem-cache` | `--disable-file-cache` |

Legacy names remain supported as deprecated aliases in current documentation; the server may emit deprecation warnings when used. For new deployments, prefer the current names.

### 8.1. Configuration Example

Example Core configuration with a 4 GB cache budget and 12-hour recency window:

~~~bash
influxdb3 serve \
  --node-id node0 \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --file-cache-size 4GB \
  --file-cache-recency 12h
~~~

This is an illustrative example. Appropriate values depend on RAM, hot data size, concurrency, and memory that must remain reserved for query execution, WAL/write buffers, the OS, and other services.

Starting in 3.11, size options require explicit units such as `4GB`, `512MB`, or percentages where permitted. Do not pass bare numbers because older options differed in how bytes/megabytes were interpreted.

### 8.2. Choosing the Recency Window

If dashboards typically query the last 2 hours, a 5-hour recency window can keep recent historical files in cache when accessed. If a workload frequently reads 2-day-old data, a 5-hour recency window will not cache those files under the age policy.

Recency is neither data TTL nor retention. It only governs which files are recent enough to be cached on query access.

### 8.3. Choosing Cache Size

- Cache too small: the hot working set is continually evicted, forcing queries to re-fetch files.
- Cache too large: takes RAM needed by query execution, OS page cache, and the write path.
- A large cache does not guarantee hits if queries read random time ranges or files outside the recency window.
- Cache is enabled by default; disable it only for a clear operational reason, such as a dedicated ingest node reserving RAM for ingest.

## 9. Distinguishing Core, Enterprise Parquet Engine, and Upgraded Storage Engine

This is a critical version boundary when reading Parquet documentation.

| Product / configuration | Storage path | Does it use the Parquet read path in this lesson? |
|---|---|---|
| InfluxDB 3 Core | Always uses the Parquet storage engine | Yes |
| InfluxDB 3 Enterprise, un-upgraded Parquet engine cluster | WAL/queryable buffer + Parquet files + file cache | Yes |
| InfluxDB 3 Enterprise, upgraded storage engine | WAL → snapshots → Gen0/`.pt` files → compaction/run sets | Does not apply verbatim |

From InfluxDB 3 Enterprise **3.11 onward**, the upgraded storage engine is the default for new clusters. Clusters started on 3.10 or earlier remain on the Parquet engine until a storage engine upgrade is performed.

The upgraded storage engine uses the `.pt` file format, organized by column families with its own compaction mechanism. New data is buffered in the WAL, flushed into snapshots, and merged into Gen0 files; the compactor then organizes run sets under the new storage model. This is not the "write Parquet every 10 minutes" workflow of the Parquet engine.

When upgrading a legacy Parquet cluster, InfluxDB Enterprise can run a hybrid query mode during transition: queries read from both the old and new storage layers. If the same series key and timestamp conflict, data in the upgraded storage layer takes precedence per upgrade docs.

Do not apply the 10-minute Parquet persistence mark, Core's default file cache recency, or Parquet scan details uniformly across every Enterprise cluster. Before diagnosing, determine whether the cluster uses the Parquet engine, the upgraded storage engine, or is mid-hybrid migration.

## 10. Parquet Read Path and Query Performance

### 10.1. Projection: Read Only Needed Columns

Parquet is a columnar format. Queries selecting fewer columns reduce the amount of data read/decoded compared to `SELECT *` on wide tables.

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '30 minutes'
  AND site = 'hcm';
~~~

If a dashboard only needs time, device, and temperature, do not pull every other field.

### 10.2. Time Range and Predicate Pruning

Bounding `time` lets a query consider only files/row groups that could hold data within the requested interval. Suitable tag/field filters can also eliminate data. Pruning effectiveness depends on file metadata, predicates, query plan, and version.

~~~sql
SELECT
    time,
    device_id,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND time < now()
  AND site = 'hcm'
  AND device_id = 's17';
~~~

Queries with explicit time bounds and specific series selection typically avoid reading unnecessary historical data.

### 10.3. Many Small Files Increase Overhead

Even when total bytes to read are small, queries can be slow if they must open many files. Each file carries metadata, request, and scan-planning overhead. Compaction merges files per storage policy; in the Enterprise Parquet engine, compaction backlog can affect how many files a query has to read.

Do not manually delete Parquet files to lower file counts. File lifecycle and compaction belong to the storage engine; manual deletion can cause data loss or corrupt metadata.

### 10.4. Cache Hits Do Not Replace Pruning

Caching speeds up file reads once files are in RAM. However, if a query still selects hundreds of files, hundreds of columns, or an overly broad time range, caching does not eliminate processing cost.

The optimization order should be:

1. Narrow the time range.
2. Choose the table and filter the needed series/tags.
3. Project only the required columns.
4. Choose appropriate aggregates/windows to reduce intermediate data.
5. Then evaluate cache size/recency against the working set.

## 11. Reading Operational Signals of the Read Path

| Symptom | Possible cause | Next check |
|---|---|---|
| Latest queries slow despite short range | WAL/queryable buffer backlog, ingest pressure, or query execution contention | Cross-check write rate, WAL flush, buffer size, and query concurrency |
| Historical query slow first time, faster subsequently | Cold file cache, object-store latency | Compare warm/cold cache and object storage latency |
| Query remains slow when cache is warm | Scanning too many files/columns, heavy aggregate/sort, or insufficient execution memory | Inspect EXPLAIN/ANALYZE, projection, time filter, and memory metrics |
| RAM climbs under heavy querying | File cache, query execution memory, buffers, or concurrency | Separate each memory budget; do not attribute all RAM to file cache |
| File cache frequently pruning/evicting | Cache budget too small for working set or unsuitable recency window | Measure hot file set and increase budget carefully |
| Many small Parquet files | Persistence/compaction falling behind or workload producing many files | Inspect compaction status and storage metrics |
| Query returns recent data but misses just-written points | Write has not passed WAL/query availability, `no_sync`, or ingest lag | Check response mode, WAL flush, and query range |

### 11.1. Measure Cache by Workload Instead of Guessing

Select a representative query set:

- Fast-refresh dashboards over the last 5–15 minutes.
- Hourly/daily reports.
- Old-data investigative queries.
- Queries reading many fields or many devices.

Measure latency multiple times under comparable conditions. Compare the first read with subsequent reads while recording object-store latency, bytes scanned, query memory, and concurrency. Do not conclude the cache is effective from a single fast query run.

### 11.2. Distinguish the Query File Cache from the Last Value Cache

InfluxDB 3 also has specialized caches such as the Last Value Cache (LVC) for querying the latest values of configured fields/series. The LVC is not the Parquet file cache:

- The file cache holds data files for query scans.
- The LVC holds a number of latest values by configured keys/fields/count.
- Only queries following the last-value pattern with an appropriate cache benefit from the LVC.

Do not assume every recent SELECT hits either the LVC or the file cache by default. Identify the exact query type and cache before tuning.

## 12. Hands-On: Reading the Same Time Range Across Multiple Layers

### Step 1 — Write Sample Data

~~~text
factory_metrics,site=hcm,device=s17 temperature_c=28.6 1796032800000000000
factory_metrics,site=hcm,device=s17 temperature_c=28.9 1796032860000000000
factory_metrics,site=hcm,device=s17 temperature_c=29.2 1796032920000000000
~~~

The timestamps above only illustrate data creation; in practice, use timestamps falling within the time range you plan to query.

### Step 2 — Query the Recent Region

~~~sql
SELECT
    time,
    site,
    device,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '5 minutes'
  AND site = 'hcm'
  AND device = 's17'
ORDER BY time;
~~~

Observe the write time, WAL flush time, and when the measurement point appears in query results. Do not treat a response when `no_sync=true` as proof that WAL persistence has completed.

### Step 3 — Query an Interval Including Persisted Data

~~~sql
SELECT
    time,
    site,
    device,
    temperature_c
FROM factory_metrics
WHERE time >= now() - INTERVAL '2 hours'
  AND site = 'hcm'
ORDER BY time;
~~~

This example illustrates reading a wider interval where older data may reside in Parquet files while newer data resides in the queryable buffer. When time-binning/aggregation is needed, use the exact functions and syntax in the SQL reference of your running InfluxDB 3 version; the goal here is to observe that a query can require both the recent buffer and persisted files.

### Step 4 — Compare Cold Cache vs. Warm Cache

1. Choose a historical time range containing Parquet data.
2. Run the query the first time and record latency.
3. Re-run the exact same query with the same projection and filters.
4. Repeat multiple times and record median/p95.
5. If cache metrics are available, cross-check cache hits/misses and object-store bytes/requests.

Note: a warm cache is not guaranteed simply because a query runs a second time. Files may fall outside the recency window, be evicted, or exceed the cache budget.

### Step 5 — Change One Setting in Staging

Try increasing `--file-cache-size` or `--file-cache-recency` in a test environment, changing only one parameter at a time. Compare:

- Query latency on the hot workload.
- Memory consumption and execution memory pressure.
- Object-store reads.
- Cache pruning/evictions.
- Infrequently accessed historical queries.

Do not change production settings based solely on the outcome of a single sample query.

## 13. Frequently Asked Questions

### Is data in the WAL but not yet in Parquet queryable?

Yes. After WAL persistence, data is placed into the queryable buffer and can be queried before Parquet persistence completes.

### Does WAL tail mean the data is not durable?

No. The WAL tail is data not yet persisted beyond the WAL to Parquet. The WAL itself is already a durable layer per InfluxDB 3 documentation.

### Does clearing the file cache lose data?

No. The file cache is only a RAM cache. The original Parquet files remain in object storage/local object-store backend and can be re-read.

### Do historical queries always read object storage?

No. If the relevant Parquet files are in the in-memory file cache and within the recency policy, queries can read from cache. On a cache miss, the engine reads files from the object store.

### Should the file cache be made as large as possible?

No. The cache competes for RAM with the write path, query execution memory, and the operating system. Measure the working set, memory pressure, and workload before increasing it.

### Do Core and Enterprise have the same Parquet read path?

Core always uses the Parquet storage engine. Enterprise has the Parquet engine for un-upgraded clusters, but starting in 3.11 new clusters default to the upgraded storage engine; older clusters require an explicit upgrade. Verify the engine before applying guidance.

## 14. Operations Checklist

- [ ] Confirmed the exact product: Core vs. Enterprise.
- [ ] For Enterprise, identified Parquet engine, upgraded storage engine, or hybrid migration.
- [ ] Distinguished write buffer, WAL, queryable buffer, Parquet files, file cache, and execution memory.
- [ ] Checked WAL flush interval and write acknowledgement mode.
- [ ] Understood that queryable buffer/persistence marks are defaults, not SLAs.
- [ ] Verified object-store latency and semantics.
- [ ] Queries have appropriate time ranges, tables, tags, and projections.
- [ ] Evaluated file counts and compaction status.
- [ ] Sized cache size/recency based on working set and available RAM.
- [ ] Using version-appropriate option names; pre-3.11 names recognized as deprecated aliases.
- [ ] Separated file cache from Last Value Cache and query execution memory.
- [ ] Benchmarked cold/warm cache with production-like data.
- [ ] Never manually delete WAL/Parquet files or alter storage lifecycle outside supported admin tools.

## 15. Official References

1. [InfluxDB 3 Core internals — data durability and read availability](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/).
2. [InfluxDB 3 Enterprise internals — WAL, queryable buffer and Parquet persistence](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/).
3. [InfluxDB 3 Core storage engine — Parquet engine support](https://docs.influxdata.com/influxdb3/core/reference/internals/storage-engine/).
4. [InfluxDB 3 Core configuration options — file cache, recency and cache size](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
5. [InfluxDB 3 Core performance tuning — memory and file cache](https://docs.influxdata.com/influxdb3/core/admin/performance-tuning/).
6. [Configure object storage for InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/object-storage/).
7. [InfluxDB 3 Enterprise storage engine — upgrade and .pt file format](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/).
8. [InfluxDB 3 Enterprise storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/).
9. [InfluxDB 3 Core Last Value Cache](https://docs.influxdata.com/influxdb3/core/api/cache-last-value/).
10. [InfluxDB 3 Core glossary — WAL and WAL tail](https://docs.influxdata.com/influxdb3/core/reference/glossary/).

**Key takeaway:** In the Parquet engine, queries can read recent data from the queryable buffer and persisted data from Parquet files; the file cache only accelerates reads of recent files and does not replace the WAL or object storage. To properly reason about freshness and performance, keep the write buffer, WAL, queryable buffer, Parquet, file cache, and query execution memory distinct, and confirm the storage engine and version before applying settings.
