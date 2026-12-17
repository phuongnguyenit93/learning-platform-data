# Impact of Cardinality, Shard Duration, and Out-of-Order Data

> **Chapter:** TSM Engine (1.x/2.x). **Scope:** understand how series count, shard group duration, and timestamp ordering affect RAM, indexes, WAL/cache write paths, TSM compaction, and queries in InfluxDB 1.x/2.x. Examples use measurement **env_sensor**, tags **site**/**device_id**/**firmware**, and fields **temperature_c** and **humidity_pct**.

TSM is designed to write time-series data quickly, then organize and compress it into read-optimized files. Engine performance depends on more than points per second alone. A workload with the same point count that generates millions of distinct tag combinations, splits data into too many shard groups, or frequently writes old timestamps can consume RAM, inflate index costs, and force compaction to perform extra work.

The three factors in this article are interconnected:

- **Series cardinality** determines index scale and how many series queries must evaluate.
- **Shard group duration** determines into how many time units data is split, affecting retention management, per-shard indexes, and backfill scope.
- **Out-of-order writes** send new data into older time regions, potentially touching cold shards and leaving TSM files with overlapping time intervals that require merging.

Understanding each factor helps you choose appropriate schemas, retention/shard durations, and ingestion patterns rather than merely adding RAM or compaction threads when the system slows down.

## 1. Learning Objectives

After this article, you can:

1. Explain series cardinality and how measurements, tag sets, and field keys form series keys.
2. Recognize tags with continuously changing values and how they drive cardinality growth.
3. Distinguish in-memory and TSI indexes across InfluxDB 1.x releases; understand TSI in InfluxDB 2.x.
4. Measure cardinality using InfluxQL, Flux, or appropriate inspect tools.
5. Explain shards, shard groups, and shard group duration.
6. Read default shard durations by retention period in InfluxDB 1.x/2.x.
7. Analyze trade-offs between short and long shards.
8. Understand the WAL → cache → TSM write path and compaction's role.
9. Explain why writing points with old timestamps differs from writing points in ascending chronological order.
10. Recognize the impact of backfilling into old shards and how to plan historical data loads.
11. Diagnose signs of high cardinality, overly small shards, or excessive out-of-order writes.
12. Propose schema and operational changes grounded in real measurements.

## 2. How Does the TSM Engine Store Data?

InfluxDB 1.x and InfluxDB OSS 2.x use TSM (Time-Structured Merge Tree) as their time-series storage format. TSM follows an LSM-tree-like idea: prioritize fast durable writes, then merge data into more efficient read files.

Overview of the write path:

```text
Client / Telegraf
      |
      v
Line Protocol write
      |
      v
WAL (Write Ahead Log) ----> durable write acknowledgement
      |
      v
In-memory cache
      |
      | snapshot / flush
      v
TSM level files
      |
      | background compaction
      v
Merged, compressed, read-optimized TSM files
```

Components serve distinct roles:

| Component | Role | Operational Impact |
|---|---|---|
| WAL | Logs new data for crash recovery | Durable writes, sequential I/O |
| Cache | Holds recent data in RAM, queryable alongside TSM | Consumes RAM; has snapshot thresholds and backpressure |
| TSM files | Immutable files holding compressed series data sorted by key/time | Primary on-disk data storage |
| Compactor | Snapshots cache, merges TSM files, optimizes blocks/indexes and compression | Uses CPU, RAM, and disk I/O |
| Index | Looks up measurements, tags, and series keys | Affects RAM, metadata queries, and filter speed |

A point is acknowledged after the WAL saves it per engine mechanics and the cache is updated. The cache can be queried alongside TSM files. Only after data is snapshotted to TSM can corresponding WAL segments be freed. Compaction continues merging small files into better-organized files.

TSM does not mean every write must arrive in strictly ascending timestamp order. The engine still accepts older timestamps. However, writing older timestamps can reactivate cold shards, cause overlapping time blocks across cache/TSM files, and create additional compaction work.

## 3. What Is Series Cardinality?

### 3.1 Series and Series Keys

A series is a data group identified by measurement and tag set. In InfluxDB 1.x/2.x series key descriptions, the field key also participates in identifying the storage key:

```text
series key = measurement + complete tag set + field key
```

Example:

```text
env_sensor,site=hcm,device_id=s-01 temperature_c
env_sensor,site=hcm,device_id=s-01 humidity_pct
env_sensor,site=hcm,device_id=s-02 temperature_c
```

Two fields of the same point can share a measurement and tag set yet form two distinct field keys in the series key. InfluxDB docs define series cardinality as the number of unique combinations of database/bucket, measurement, tag set, and field key. When reading cardinality numbers from a tool, apply that tool's exact definition; do not confuse tag value count with series count.

### 3.2 Cardinality Grows Multiplicatively with Tag Combinations

Suppose measurement **env_sensor** has:

- 8 sites.
- 120 device_ids per site.
- 3 firmware versions active across devices.
- 2 field keys: temperature_c and humidity_pct.

Potential combinations in this simple example:

```text
8 sites × 120 device_ids × 3 firmwares × 2 field keys
= 5,760 series keys
```

This is an estimate assuming every combination exists. Actual cardinality counts recorded combinations. Dependent tags can make simple multiplication overestimate reality: for instance, each device_id belongs to one site and runs one firmware at a time, so not every site/device/firmware combination occurs.

### 3.3 Nearly Unique Tag Values Create High Cardinality

A suitable tag usually has a bounded, stable set of values: site, region, environment, device type, or service name. Tags prone to high cardinality include:

- request_id, trace_id, transaction_id.
- email or user_id with millions of values.
- timestamps, UUIDs, or random strings.
- log messages or URLs containing dynamic query strings/IDs.
- container_id/process_id changing constantly in short-lived environments.

If every request creates a distinct request_id tag, each request can add a new series combination. Data may ingest smoothly for a time, yet the index must track all those series and costs can climb rapidly over time.

## 4. Why Does High Cardinality Slow the System Down?

### 4.1 RAM and Index

InfluxDB needs to index measurements/tags/series to locate data matching query predicates. As series count grows, metadata and index structures grow too. With an in-memory index, index RAM can become the primary bottleneck; hosts can run low on memory or hit OOM.

### 4.2 Write Cost

A write batch containing many new tag combinations forces the engine to create new series/index entries. Workloads continuously creating series can spend far more CPU/RAM on index updates and metadata management than workloads appending points to existing series.

### 4.3 Read Cost

Broad measurement queries or metadata queries may have to evaluate many series keys. High cardinality increases the work of assembling the matching series set before reading data blocks. TSI scales the index better, but it does not erase query cost: if a query must read millions of series, the engine still has to find and process them.

### 4.4 Startup and Administration

Large indexes take time and I/O to open, recover, or compact. Operations deleting series/measurements can also consume CPU and trigger TSM compaction. Do not treat DROP SERIES as a cheap routine cleanup mechanism.

## 5. Designing Schemas to Control Cardinality

InfluxDB indexes measurements and tags; field values are not indexed. Therefore, tags suit metadata frequently used for filtering/grouping, while fields suit measurements and values that vary per point.

### 5.1 Recommended Schema Example

```text
env_sensor,site=hcm,device_id=s-01,device_type=thermometer temperature_c=28.4,humidity_pct=65.2 1796647200000000000
env_sensor,site=hcm,device_id=s-02,device_type=thermometer temperature_c=29.0,humidity_pct=61.0 1796647200000000000
```

Tags describe the device and location. Fields hold readings. This lets you filter quickly by site/device without creating a new series for every temperature reading.

### 5.2 Schema Example Prone to Cardinality Explosion

```text
http_request,host=api-01,request_id=8f3a... duration_ms=42.1 1796647200000000000
http_request,host=api-01,request_id=91bd... duration_ms=31.8 1796647200000000001
```

If request_id differs on nearly every point, this tag causes series count to grow nearly linearly with request count. If request_id is only used to inspect a specific transaction, consider storing it as a string field or offloading transaction details to a dedicated logging/tracing system. Fields are not indexed like tags, so querying by field may scan points in the time range; choose based on actual query patterns.

### 5.3 Normalize Dynamic Values

Do not write URLs like **/users/12345/orders/98765** as a route tag. Normalize to **/users/:user_id/orders/:order_id** if grouping by endpoint. Do not put full log messages into tags; keep messages in fields or a logging system.

### 5.4 Do Not Encode Attributes into Measurement or Field Keys

Avoid creating measurements like **cpu_host01**, **cpu_host02** or field keys like **temperature_device_s01** per device. Using one stable measurement and separate tags simplifies queries, reduces generated measurements/keys, and keeps schema manageable.

## 6. Measuring Cardinality and Finding Offending Tags

Do not optimize by guesswork. Measure total cardinality first, then locate tag keys whose unique value counts grow quickly.

### 6.1 InfluxQL: Estimated and Exact Counts

In InfluxDB 1.x and InfluxDB 2.x using InfluxQL, you can run:

```sql
-- Estimate series cardinality for current database
SHOW SERIES CARDINALITY;

-- Exact count; can be expensive on high-cardinality databases
SHOW SERIES EXACT CARDINALITY ON telemetry;

-- Estimate value count per tag key
SHOW TAG VALUES CARDINALITY;

-- Check cardinality of a specific tag
SHOW TAG VALUES CARDINALITY
WITH KEY = "request_id";
```

Estimated commands use sketches and are typically suitable for monitoring. Exact commands count data/indexes directly and can be resource-intensive at high cardinality. Some time filters in SHOW CARDINALITY only work when TSI is enabled; do not assume all WHERE clauses are supported.

### 6.2 Flux in InfluxDB 2.x

Flux provides **influxdb.cardinality()** to count cardinality by bucket and time range:

```flux
import "influxdata/influxdb"

influxdb.cardinality(
  bucket: "telemetry",
  start: -30d
)
```

You can filter by measurement using a predicate:

```flux
import "influxdata/influxdb"

influxdb.cardinality(
  bucket: "telemetry",
  start: -30d,
  predicate: (r) => r._measurement == "env_sensor"
)
```

This function is time-bounded; results reflect matching data within the selected interval. It does not equal total cardinality across the bucket's entire history if start is only 30 days.

### 6.3 Counting Tag Values to Find Culprits

When total cardinality rises, use **schema.tagKeys()** and **schema.tagValues()** in Flux to identify tags with the most values. On very large datasets, queries counting every tag can be expensive or time out; check one tag key at a time and compare trends over time.

### 6.4 InfluxDB 2.x Inspect Tool

**influxd inspect report-db** can report cardinality by bucket/measurement and add tag/field statistics with detailed options. This tool reads the data directory; run it on the actual host and data path, preferably in a maintenance window when running exact analyses on large datasets.

## 7. In-Memory Index and TSI by Version

TSM is the data format; **inmem** and **TSI** are index organizations. Switching to TSI does not turn TSM into a different storage engine.

| Version | Typical Index | Meaning |
|---|---|---|
| InfluxDB 1.0–1.2 | In-memory index | Series metadata kept in RAM |
| InfluxDB 1.3–1.11 | Inmem or TSI depending on config/version | TSI introduced in 1.3; in many 1.x setups, inmem remains default |
| InfluxDB 2.x OSS | TSI-based index | Index manages series on disk using page cache/in-memory structures |
| InfluxDB Enterprise 1.x | Can use TSI on data nodes | Must follow version-exact cluster conversion procedures |

### 7.1 In-Memory Index

The in-memory index holds series metadata in RAM. This works adequately for small databases, stable schemas, and low series counts. As cardinality grows, RAM for the index grows alongside it; practical limits depend on hardware and workload.

In InfluxDB 1.x configuration, two limits related to inmem are:

- **max-series-per-database**: defaults to 1,000,000 series per database.
- **max-values-per-tag**: defaults to 100,000 values per tag key.

These limits apply to the in-memory index. When exceeded, writes creating new series/tag values can be rejected or return partial writes. Do not raise them indefinitely or set to 0 merely to mask schema flaws; inspect cardinality and index type first.

### 7.2 TSI — Time Series Index

TSI moves index structures to on-disk files and relies on the OS page cache to keep hot portions in RAM. TSI includes per-shard indexes, partitions, LogFiles, and IndexFiles; a database-wide SeriesFile holds shared series keys. Index files are compacted to reduce merge work on reads.

TSI eases the limitation of holding the entire series index in RAM, yet does not make cardinality free. More series still raise on-disk metadata, page-cache pressure, query cost, and index compaction work.

### 7.3 Converting in InfluxDB 1.x

In InfluxDB 1.x, TSI is enabled via **index-version = "tsi1"** in the **[data]** section. For existing shards, converting requires rebuilding the index with **influx_inspect buildtsi** following version-exact instructions. This is an administrative operation on the data directory requiring backups, proper file permissions, and a restart/maintenance plan. Never delete index directories or run buildtsi casually on a live production node.

InfluxDB 1.11.x recommends TSI for most production/high-cardinality workloads, while inmem suits small datasets or ephemeral environments. Check the exact 1.x release running before applying index conversion guides.

### 7.4 InfluxDB 2.x

InfluxDB OSS 2.x continues using TSM for data files and TSI for series indexes. **influxd inspect** tools can inspect or rebuild TSI when index corruption/desync is suspected. Do not carry over 1.x **index-version** settings to 2.x; index management and data paths differ.

## 8. Shards, Shard Groups, and Shard Duration

### 8.1 Shard Groups Are Time Regions

InfluxDB partitions data by time. A **shard group** belongs to a database/retention policy in InfluxDB 1.x or a bucket in InfluxDB 2.x, covering a fixed time interval. A **shard** holds series within that time region along with one or more TSM files.

In InfluxDB OSS, a shard group typically contains one shard. In an InfluxDB Enterprise 1.x cluster, a shard group can contain multiple shards distributed across data nodes.

### 8.2 What Does Shard Group Duration Determine?

Shard group duration is the length of time each shard group covers. It dictates how frequently new shard groups are created and the size of data regions managed together.

For example, a 30-day retention with a 1-day shard group duration yields roughly 30 active time regions, plus boundary groups awaiting retention enforcement depending on timing. With a 7-day duration, there are fewer groups, each spanning a wider time window.

### 8.3 Defaults by Retention Period

InfluxDB 1.x determines default shard duration from the retention policy at RP creation time. InfluxDB 2.x chooses shard group duration from the bucket's retention period. Default table published across both generations' docs:

| Retention period | Default shard group duration |
|---|---:|
| Less than 2 days | 1 hour |
| 2 days to 6 months | 1 day |
| Greater than 6 months | 7 days |

These are defaults, not mandatory recommendations for every workload. Custom shard durations can be configured per RP/bucket, provided shard group duration aligns with retention period and version limits.

## 9. Short Shards vs. Long Shards: Trade-Offs

| Factor | Short Shard Duration | Long Shard Duration |
|---|---|---|
| Number of shard groups | More | Fewer |
| Per-shard metadata/index | More units to manage | Fewer units |
| Retention deletion | Finer granularity | Data may be retained slightly longer for partial shard spans |
| Incremental backup | Smaller regions to split | Larger backup units |
| Compression | Less data per group; can lower overall efficiency | More data in same region; can compress better |
| Time-range queries | Easy to prune many out-of-range groups | Fewer groups, but selected groups can be large |
| Historical backfill | May have to open many small groups | Fewer groups, though each group is larger |

### 9.1 When Are Short Shards Beneficial?

Short shard durations let retention enforcement and incremental backups operate on smaller regions. They also help when workloads frequently query very narrow schemas/time ranges and need tight shard pruning. In return, too many shard groups increase metadata, open files/indexes, and administrative overhead.

### 9.2 When Are Long Shards Beneficial?

Long shards reduce shard group counts and can improve compression/query performance in some workloads by keeping more data in one logical unit. For high-throughput instances or long retention, long shards cut overhead. In return, retention deletion is coarser and backfilling into historical ranges can trigger work on larger shards.

### 9.3 Retention Drops by Shard Group

InfluxDB does not delete individual points as soon as a point's timestamp crosses the retention boundary; retention enforcement drops shard groups once the group's time condition meets deletion rules. Therefore data can persist past the retention period by roughly up to the portion of a shard group not yet eligible for deletion. The longer the shard duration, the coarser the retention granularity.

### 9.4 Duration Guidelines from 1.x Documentation

InfluxDB 1.x docs provide guidelines for high-throughput/long-running instances:

| RP duration | Reference shard group duration |
|---|---:|
| Up to 1 day | 6 hours |
| Over 1 day to 7 days | 1 day |
| Over 7 days to 3 months | 7 days |
| Over 3 months | 30 days |
| Infinite | 52 weeks or longer |

These are starting points for benchmarking, not substitutes for real measurements. Docs also suggest shard groups be roughly twice the duration of common queries, holding over 100,000 points per group and over 1,000 points per series. Do not force sparse data into huge shards just to hit those counts.

## 10. How Do Cardinality and Shard Duration Interact?

Cardinality and shard duration are two orthogonal axes:

- Cardinality grows the number of series/tag combinations the index must track.
- Shard duration determines how many time regions the engine divides data into.

TSI maintains per-shard indexes and a database-wide shared SeriesFile; InfluxDB 1.x's in-memory index is shared across shards. Thus shorter shard duration does not by itself reduce schema cardinality. It only changes how cardinality is distributed across shards/indexes and how many metadata units exist.

A bucket with 500,000 series and 365 shard groups does not become a low-cardinality workload simply because each shard has fewer points. Conversely, very long shard groups do not erase series keys. Optimize both schema and time partitioning.

## 11. Out-of-Order Data and Old Timestamps

### 11.1 What Is Out-of-Order?

A point is out-of-order from an ingestion perspective when its timestamp is older than points previously received. For example, an agent already sent data up to 10:20, then later sends a buffered reading timestamped 10:03.

This can happen due to:

- Telegraf or applications buffering during network outages and flushing later.
- Offline devices uploading locally stored data.
- Historical data backfills.
- Multiple producers sending batches asynchronously.
- Device clock drift or bad client-generated timestamps.

Out-of-order does not mean invalid data. Old event-time timestamps can be completely valid; the issue is that the write path and storage engine must process points belonging to time regions already written/compacted earlier.

### 11.2 TSM Still Accepts Points with Old Timestamps

TSM sorts field values by series key and timestamp inside blocks/files. New points with old timestamps can still enter through WAL/cache. If a point updates a key already in a TSM file, the query engine may need to merge values from cache and TSM files; in InfluxDB 1.x, newer writes for the same point can take precedence at query time.

Do not assume TSM requires strictly increasing timestamps for every write. However, heavy scattered writes into older regions increase the likelihood of TSM files having overlapping time ranges and force compaction to merge extra data.

### 11.3 Rewriting an Existing Point

In InfluxDB 1.x/2.x, point identity relies on measurement, tag set, and timestamp; field sets merge on duplicate keys. Matching field names update to the newly written value under TSM engine write semantics. If a subsequent write omits an older field, do not assume that field is automatically deleted.

This matters for backfills: keeping the same timestamp while changing a tag set creates a different series; keeping measurement/tag set/timestamp and field key updates the point value via merge rules. Keep timestamps and tag sets stable if the intent is correcting a point.

## 12. Impact of Out-of-Order Writes on WAL, Cache, and Compaction

### 12.1 Within the Same Hot Shard

Old points falling inside the currently open shard enter WAL/cache like normal writes. Read queries must combine the cache with TSM files. If timestamps fall inside existing TSM blocks, data sources can overlap in time; the engine must pick the right values by precedence rules.

A handful of late points rarely causes an incident. Impact depends on volume, time spread, number of touched series, and compaction speed.

### 12.2 Writing into Cold Shards

When timestamps fall into an older compacted shard group, InfluxDB must write into historical shards. InfluxDB 2.x docs describe backfilled shards being opened/uncompacted before writes; once backfill ends, the shard is recompacted.

If late data arrives continuously, historical shards may never stay cold long enough for full compaction to finish. The engine must maintain extra files/indexes and handle overlapping time ranges longer.

### 12.3 Rising Read and Write Costs

Heavy out-of-order writes can lead to:

- Multiple TSM files holding blocks for the same series with overlapping time ranges.
- Queries inspecting more indexes/files and merging blocks before returning results.
- Compaction reading/rewriting data to organize blocks by series/time.
- Higher disk I/O, CPU, and compaction backlog.
- Lower compression efficiency when data fragments across files prior to compaction merging.

Not every out-of-order point noticeably hurts compression or slows queries. These effects surface when late write volume is large or sustained; inspect file counts, compaction, and latency before concluding.

## 13. How Does Shard Duration Affect Backfills?

### 13.1 Backfills Create Many Shard Groups

InfluxDB 2.x pre-creates shards for upcoming time regions, not for historical regions. When backfilling a long span in the past, the engine creates needed historical shards. Writing concurrently to hundreds/thousands of shards can lower write throughput and raise memory pressure.

### 13.2 Short Shard Duration

With a short duration, a 90-day backfill can touch very many shard groups. Each group must be opened and managed; compaction/index work fragments as well. Finer retention benefits can be offset by backfill and management costs.

### 13.3 Long Shard Duration

With a long duration, the same backfill touches fewer shard groups. However, each historical shard can contain more series/points, so uncompacting/recompacting a large shard can take longer and use more I/O. There is no "longer is always faster" rule for all workloads.

### 13.4 Retention Note for Historical Writes

InfluxDB 2.x deletes only cold shards. If backfilling data whose timestamps already lie outside the retention period, historical shards may persist while actively written; once shards go cold again, retention enforcement can drop eligible shard groups. Never use backfilling beyond retention as long-term storage.

## 14. Combined Example of All Three Factors

Suppose a monitoring system has:

- 15,000 hosts.
- 8 metric types per host.
- Stable tag **host**, tag **region** with 5 values.
- A tag **process_id** changing on every restart.
- Telegraf sending every 10 seconds, while some machines go offline for 2 hours and flush backlogs later.

### 14.1 Cardinality

If **process_id** is a tag and each host spawns many process IDs over time, each process start can create new series combinations. Cardinality grows with process history even though live host count stays constant.

If **process_id** is only stored for investigation, move it to a field or store process details in a logging/tracing system. Keep **host**, **region**, and **service** as tags when frequently used for filtering/grouping.

### 14.2 Shard Duration

With a 30-day retention, default shard group duration is 1 day. Changing duration to 1 hour creates more groups, which helps fine retention/backups yet makes a 2-hour backfill touch more groups. A 7-day duration cuts group count but coarsens retention granularity and stores more data per shard.

### 14.3 Out-of-Order

When machines flush 2-hour-old data, points hit historical shards. If many hosts flush simultaneously, numerous older shards reopen, creating write/compaction pressure. Rate-limiting replay, batching chronologically, and watching compaction backlog keep load under control.

## 15. Diagnosing High Cardinality, Shards, and Out-of-Order Writes

| Symptom | Potential Cause | Check |
|---|---|---|
| RAM grows steadily despite stable write rate | Growing cardinality/tag index | Measure series cardinality and tag values |
| OOM or writes creating new series rejected | Inmem index hit limit or out of RAM | Check index-version and max-series-per-database |
| Very slow SHOW SERIES/cardinality queries | Too many series or expensive exact count | Try estimated cardinality, narrow scope/measurement |
| Many small shard groups | Shard duration too short for retention/workload | Check RP/bucket duration and shard count |
| Retention keeps data longer than expected | Coarse shard group duration | Check shard group start/end times and retention enforcement |
| Backfill degrades write throughput | Opening many historical shards, uncompact/recompact | Check touched shard groups, compaction, and write latency |
| TSM file count grows, slow queries after late writes | Overlap and compaction backlog | Monitor file count, compaction duration, shard coldness |
| Background CPU/disk I/O rises | Compaction catching up with writes | Compare ingest rate against compaction throughput |
| Tag key value count grows nearly linearly with points | Tag contains dynamic ID/timestamp/log | Count tag values and review schema |
| Field filter slower than tag filter | Field values are not indexed | Narrow time range or move query metadata to bounded-cardinality tags |

## 16. Improvements in Priority Order

### 16.1 Fix Schema First

- Remove request_id, trace_id, UUIDs, timestamps, and log messages from tags if nearly unique.
- Normalize routes/paths to strip dynamic IDs.
- Keep tags to stable, bounded value sets frequently used for filtering/grouping.
- Store measurements, counters, and per-point varying values in fields.
- Avoid creating new measurements/field keys from dynamic values.

### 16.2 Choose the Appropriate Index

For InfluxDB 1.x, evaluate TSI when cardinality is high or inmem causes RAM pressure. TSI does not replace good schema design; it eases in-memory index bounds while still requiring CPU, disk, and page cache.

For InfluxDB 2.x, use TSI tooling and inspect when index desync is suspected or cardinality stats are needed. Never manipulate live index directories manually.

### 16.3 Choose Shard Duration Based on Workload

- Start from the default for your retention period.
- Measure actual shard group counts and per-group data sizes.
- Compare against common query time ranges.
- Factor in retention granularity and incremental backups.
- Benchmark on a data copy before changing duration in production.

### 16.4 Throttle Out-of-Order / Backfills

- Maintain buffers on agents/collectors, but enforce size and age caps.
- Replay in appropriately sized batches instead of dumping all history at once.
- Split backfills by time range and cap concurrency.
- Monitor write latency, open historical shards, and compaction backlog.
- Give shards time to go cold after backfill bursts so compaction finishes.

### 16.5 Tune Compaction Only After Measuring

InfluxDB 1.x offers settings like **max-concurrent-compactions**, **compact-throughput**, and **compact-throughput-burst**. InfluxDB 2.x offers **storage-*** settings like **storage-max-concurrent-compactions**, **storage-compact-throughput**, and **storage-compact-throughput-burst**; names/meanings differ across versions (e.g., 2.10+ separates sustained and burst throughput). Never copy config values across generations. If compaction continually falls behind steady load, the system may lack CPU/I/O capacity rather than missing a single flag.

## 17. Misconceptions to Avoid

1. **TSI solves all cardinality problems:** false. TSI eases RAM pressure of keeping the index in memory, yet index, query, and compaction costs remain.
2. **Increasing shard duration lowers cardinality:** false. Cardinality is a schema property; duration only alters time partitioning.
3. **Shorter shard duration is always better:** false. Overly short shards inflate group count and overhead.
4. **Longer shard duration is always better:** false. Retention deletion becomes coarser and individual shards can grow huge.
5. **TSM accepts only ascending timestamps:** false. The engine accepts older timestamps; resulting cost depends on overlap/backfill volume.
6. **A few late points always trigger heavy compaction:** false. Impact depends on shard state, point count, series count, and write rate.
7. **Field values are indexed like tags:** false. Field values are unindexed; field-based queries may scan points within the time range.
8. **Deleting high-cardinality tags is cheap:** false. Delete/drop series can consume CPU and trigger compaction; plan carefully.
9. **Setting max-series-per-database = 0 is optimal:** false. Removing the cap does not reduce needed RAM or index overhead.
10. **Backfilling old data bypasses retention:** false. Historical shards remain subject to retention rules and can be dropped once cold.

## 18. Self-Check Exercises

### Exercise A — Calculating Potential Cardinality

A measurement has 10 sites, 40 devices per site, and 3 field keys. If every site/device combination exists, what is the potential series key count?

**Answer:** 10 × 40 × 3 = 1,200 series keys under the definition including field keys. Actual series count may be lower if not all combinations are written.

### Exercise B — Tag or Field?

**request_id** changes on nearly every request. Should it be a tag?

**Answer:** Usually no. That tag creates many new series. If fast filtering/indexing by request_id is unnecessary, store it as a field or use a dedicated log/trace system.

### Exercise C — Inmem or TSI?

An InfluxDB 1.11 instance has high cardinality and rising index RAM usage. Which option should be evaluated?

**Answer:** TSI is the option recommended by 1.11 docs for production/high-cardinality workloads. Follow proper conversion/index-building procedures and backups; never just flip config and casually delete index directories.

### Exercise D — Choosing Shard Duration

A bucket has a 90-day retention. What is the default shard group duration?

**Answer:** 1 day because 90 days is under 6 months. Default table: under 2 days = 1 hour; 2 days to 6 months = 1 day; over 6 months = 7 days.

### Exercise E — Backfill

An agent backfills data from 3 days ago. Why might writes be slower than normal?

**Answer:** Data falls into a historical shard group that may already be compacted. The engine must open/uncompact the old shard, write data, and recompact; if many shards are touched, I/O and metadata overhead rise.

### Exercise F — Out-of-Order

TSM already holds a point at timestamp 10:00. A new write with the same measurement/tag set/field key but timestamp 09:55 arrives later. What happens?

**Answer:** The new point belongs to 09:55 and can be written to cache/WAL or the corresponding historical shard. It does not turn into the 10:00 point. The engine must merge data by series/time during queries/compaction.

### Exercise G — Retention

Why can long shard duration keep old data around partially past the retention period?

**Answer:** Retention enforcement removes shard groups by time interval rather than deleting individual points. A group is dropped only when the entire group meets age criteria, so granularity depends on shard duration.

## 19. TSM Operations Checklist

- [ ] Measured cardinality by bucket/database and measurement.
- [ ] Identified tag keys with rapidly growing value counts.
- [ ] Kept request IDs, trace IDs, timestamps, and log messages out of tags if nearly unique.
- [ ] Separated stable tag metadata from continuously changing field values.
- [ ] Identified whether active index is inmem or TSI.
- [ ] Checked inmem limits if running InfluxDB 1.x.
- [ ] Selected shard duration based on retention, query range, backups, and data volume.
- [ ] Accounted for shard-group-based retention enforcement.
- [ ] Measured shard groups and historical shards touched during backfills.
- [ ] Throttled batches/concurrency when replaying old data.
- [ ] Monitored WAL/cache pressure, TSM file counts, and compaction backlog.
- [ ] Distinguished legitimate out-of-order data from bad timestamps caused by clock skew.
- [ ] Benchmarked index/shard/compaction changes in a test environment.
- [ ] Never configured InfluxDB 1.x and 2.x with identical setting names without verifying versions.

## 20. Conclusion

In InfluxDB 1.x/2.x, TSM organizes data by series key and timestamp, while the index locates measurements/tags/series rapidly. High cardinality bloats the index and increases RAM, metadata, and query costs; TSI eases index RAM limits without eliminating the cost of millions of series. Shard group duration governs time partitioning: short shards give finer retention and backups at the cost of more groups, while long shards cut overhead and can improve compression at the cost of coarser retention. Out-of-order data can still be written, yet hitting old shards or creating overlapping time blocks forces queries and compaction to spend extra resources. Sustainable operation relies on bounded-cardinality tags, durations fitted to real retention/queries, measuring indexes and shards, and throttling backfills so compaction keeps pace.

### Official Documentation

- [InfluxDB 1.x — In-memory indexing and the TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/).
- [InfluxDB 1.x — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/).
- [InfluxDB 1.x — Time Series Index (TSI) details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/).
- [InfluxDB 1.x — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/).
- [InfluxDB 1.11.x — Choose and enable an index type](https://docs.influxdata.com/influxdb/v1/administration/upgrading/).
- [InfluxDB 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/).
- [InfluxDB 2.x — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/).
- [InfluxDB 2.x — Resolve high series cardinality](https://docs.influxdata.com/influxdb/v2/write-data/best-practices/resolve-high-cardinality/).
- [InfluxDB 2.x — Manage the TSI index](https://docs.influxdata.com/influxdb/v2/admin/internals/tsi/).