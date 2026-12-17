# Cache Snapshots and Moving Data from Memory to Disk

> **Chapter:** TSM Engine (1.x/2.x)  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Mechanisms for writing data, holding cache in memory, snapshotting cache to TSM files, and coordinating with WAL/compaction in InfluxDB OSS 1.x and 2.x. This article focuses on the path of a point, snapshot conditions, durability across restarts, threshold configuration, and diagnosing cache/flush status.

## 1. Why Does InfluxDB Need Cache Snapshots?

InfluxDB is designed for high-write-rate time-series workloads: server metrics, API latencies, sensor data, device states, and events. If every new point had to be inserted immediately into read-optimized data files, the system would perform many small disk operations and frequent read-structure updates.

The **TSM (Time-Structured Merge Tree)** engine solves this by writing first to a write-optimized area, then moving data into more efficient read files:

- **WAL (Write Ahead Log):** stores recent write operations on disk for recovery after process restarts.
- **Cache:** an in-RAM representation of recent data, enabling queries to read points even before they reside in a TSM file.
- **Snapshot:** captures a portion of the cache and writes it to a new TSM file; once the file is durably written, the corresponding WAL segments can be reclaimed and the snapshot cache memory freed.
- **Compaction:** merges and reorganizes existing TSM files to reduce fragmentation, improve compression, and optimize queries.

Snapshotting is the step that moves data from the cache to TSM. Compaction is the step that reorganizes TSM files. Both activities are related but have different goals and trigger conditions.

After this lesson, learners can:

- Describe the path of a write through the WAL and cache from line protocol.
- Explain why recent data is queryable before snapshotting.
- Distinguish active cache, cache snapshot, and TSM files.
- State snapshot trigger conditions by size and inactivity duration without writes.
- Explain the safe ordering of writing TSM, installing files in FileStore, and reclaiming the WAL.
- Distinguish snapshotting from level compaction, index optimization, and full compaction.
- Read cache/WAL/compaction parameters in InfluxDB 1.x and 2.x.
- Recognize signs of cache failing to snapshot in time, WAL backlog, and compaction bottlenecks.
- Tune configuration based on measured metrics rather than a single default value applied to every workload.

## 2. Where the Cache Fits in the TSM Architecture

TSM has multiple components working together:

| Component | Role |
| --- | --- |
| Shard | Data partition by time range; each shard has its own storage engine |
| WAL | Append-only write log on disk |
| Cache | Recent data in RAM, organized by series key and field |
| TSM files | Compressed, read-only data files optimized for queries |
| FileStore | Manages the active list of TSM files and performs safe file replacement |
| Compactor | Snapshots the cache and performs compaction stages on TSM files |
| Compaction planner | Selects files eligible for compaction and coordinates work |

In InfluxDB 1.x, data belongs to a database/retention policy and is partitioned into shard groups by time. In InfluxDB 2.x, data belongs to a bucket and is also physically partitioned into shards. Each shard has its own WAL, cache, and set of TSM files.

Because the cache is per-shard, a bucket/database can have multiple independent caches. Cache parameters do not mean the entire process has only one cache with a single global threshold.

### 2.1. What Does the Cache Contain?

The cache holds data not yet completely converted into TSM files. Points are organized by keys consisting of measurement, tag set, and field key. Each field is stored as a time-ordered sequence of values.

The cache is uncompressed compared to how data is encoded in TSM files, so RAM usage can be much larger than compressed TSM size. The cache is not a copy of the entire history. Snapshotted history resides in TSM files; the cache primarily represents recently written data and pending flush changes.

### 2.2. Cache and TSM Both Participate in Queries

A query does not wait for a cache snapshot to finish before seeing a point. The storage engine reads matching data from TSM files and combines it with the active cache.

When a query starts, the engine creates a consistent snapshot of the cache portion used for the query. Writes arriving after that point do not alter the results of the running query. While a snapshot is being written to disk, the snapshot data remains available for queries.

This explains why you can write a point and query it immediately, even if that point does not yet appear in a new TSM file.

## 3. Path of a Write: WAL First, Cache Second

When InfluxDB receives a write request containing line protocol, the engine selects the shard by the point's timestamp and processes the data in the corresponding shard.

Overview of the path:

~~~mermaid
flowchart TD
    A["HTTP write: line protocol"] --> B["Select shard by timestamp"]
    B --> C["Append record to WAL"]
    C --> D["fsync WAL per config"]
    D --> E["Update cache in RAM"]
    E --> F["Return write acknowledgement"]
    E --> G["Query reads cache + TSM"]
    E --> H["Snapshot condition met"]
    H --> I["Create cache snapshot"]
    I --> J["Write TSM file and fsync"]
    J --> K["FileStore installs TSM file"]
    K --> L["Safely reclaim WAL segments"]
    L --> M["Free snapshot cache"]
~~~

In the documented OSS 2.x model, the write processing order consists of appending to the WAL, durably writing via fsync, updating the cache, and returning a success response once data is written to disk. The 1.x storage engine documentation similarly describes writes being serialized, compressed, written to the WAL, fsynced, and placed into in-memory structures before reporting success.

A batch can contain points from multiple measurements, series, and tag sets. Sending batches is usually more efficient than sending individual points because it reduces HTTP overhead and write sync count.

### 3.1. WAL Is a Recovery Layer, Not a TSM File

The WAL is designed for fast sequential writes. It contains recent write/delete records, typically split into size-limited segments. When the current segment fills up, the engine closes it and moves to the next segment.

The WAL is not optimized for historical queries like TSM. Queries read recent data primarily through the cache; the WAL provides the source to rebuild the cache after a restart.

### 3.2. Why Is Data Written to Both the WAL and the Cache?

The two structures solve two different requirements:

- The WAL keeps write information on disk for recovery.
- The cache provides a fast read path for recent data.

The cache cannot replace the WAL because RAM can be lost when the process or host crashes. Nor can the WAL replace the cache because it is not an efficient read structure for normal queries.

### 3.3. fsync and Write Acknowledgement Timing

fsync asks the operating system to flush pending file writes to the storage device. This increases durability but incurs I/O and syscall costs.

The wal-fsync-delay parameter in 1.x and storage-wal-fsync-delay in 2.x allow waiting a short interval to coalesce multiple fsync calls. The documented config default is 0s; values greater than 0 can reduce fsync count on slow devices or when WAL write contention occurs.

In return, batching fsync alters when data is synced. Do not raise the delay solely for higher throughput without confirming durability requirements and write acknowledgement behavior for the running version.

## 4. What Is a Cache Snapshot?

Snapshotting is the process of taking a dataset from the cache and writing it to a TSM file. The new TSM file is read-only, compressed, and indexed so the engine can locate data by series key and time range.

Snapshotting achieves three goals:

1. **Reduce RAM pressure:** snapshot data can be evicted from the cache once durably written.
2. **Reclaim WAL:** WAL segments safely reflected in TSM are no longer needed for recovery and can be deleted/reclaimed.
3. **Create long-term readable data:** new points move from the write-optimized region into on-disk TSM format.

Snapshotting is not copying the entire database. It operates on a shard's cache and the data corresponding to processed WAL segments.

### 4.1. Cache Snapshot Must Remain Readable During Flush

Snapshotting cannot make data "temporarily nonexistent" while writing the file. The engine keeps the snapshot cache available while creating the TSM file. Queries continue combining snapshot data with active cache data and installed TSM files.

While an older snapshot is being written, new writes continue entering the WAL and active cache. Thus the engine can keep ingesting new data while data from the previous snapshot batch is flushed.

### 4.2. Conditions for Reclaiming the WAL

Never delete the WAL just because TSM file creation has begun. A WAL segment is safe to reclaim only after the corresponding data has been successfully written and the TSM file has been synced/installed into FileStore according to engine procedures.

If a snapshot fails before the TSM file is successfully installed, the WAL remains the necessary source for data recovery. This is why the ordering of file write, fsync, installation, and WAL cleanup must be managed by the engine; never manipulate WAL/TSM files manually.

## 5. When Is a Snapshot Triggered?

There are two main condition groups:

- **By size:** the cache exceeds the snapshot memory threshold.
- **By inactivity duration:** the shard receives no writes/deletes for a configured duration.

Additionally, WAL segment closure upon reaching maximum size participates in snapshot/flush scheduling. Actual conditions are coordinated by the engine to prevent unbounded cache and WAL growth.

### 5.1. cache-snapshot-memory-size

This is the cache size threshold above which the storage engine starts snapshotting the cache and writing data to TSM to free memory.

In OSS 1.x configuration docs, the commonly documented default is 25m. In OSS 2.x, the parameter name is storage-cache-snapshot-memory-size, with a current documented default of 26214400 bytes (25 MiB).

Low threshold:
- Snapshots occur more frequently.
- Each run may produce smaller TSM files.
- Can increase file count and compaction work.

High threshold:
- Cache can hold more data before snapshotting.
- Can reduce snapshot frequency.
- Requires more RAM and may increase data remaining in cache/WAL when the system is busy.

Do not treat 25 MiB as optimal for every shard. It is a documented default; workload, series count, field sizes, and write rate determine the appropriate threshold.

### 5.2. cache-max-memory-size

This is the upper bound for each shard's cache. When the cache exceeds this limit, the engine may reject new writes rather than allowing the process to consume RAM unboundedly.

Parameter names:
- OSS 1.x: cache-max-memory-size.
- OSS 2.x: storage-cache-max-memory-size.

OSS 1.x configuration docs list a typical default of 1g; OSS 2.x lists 1073741824 bytes (1 GiB).

cache-snapshot-memory-size is the threshold to begin snapshotting, whereas cache-max-memory-size is the final safeguard so cache cannot grow indefinitely. If snapshots cannot keep up with ingestion speed, cache can approach the upper bound and writes will be rejected until snapshotting/flushing frees memory.

Errors such as "cache maximum memory size exceeded" usually signal a need to inspect ingestion rate, WAL, snapshots, and I/O; do not merely raise the RAM limit and consider the root cause resolved.

### 5.3. cache-snapshot-write-cold-duration

This parameter triggers a snapshot when a shard receives no writes or deletes for a duration.

- OSS 1.x: cache-snapshot-write-cold-duration.
- OSS 2.x: storage-cache-snapshot-write-cold-duration.
- Documented configuration default is 10m / 10m0s.

This parameter is useful for bursty/uneven loads. For example, a small telemetry batch is written to a shard and then the system goes quiet; if the cache has not reached the size threshold, cold duration still flushes data to TSM after the idle period.

Cold duration is not a retention period and does not mean data is only stored in RAM for 10 minutes. Data already written to the WAL can still be recovered after restart; cold duration only governs when snapshots run while the shard is inactive.

## 6. Snapshots and Compaction: Two Distinct Phases

After many snapshot cycles, a shard can accumulate many TSM files. Snapshot files are typically write-optimized, not necessarily the best read/compression layout for long history.

Compaction combines files and reorganizes data to:
- Reduce the number of small files.
- Organize values of the same series into longer contiguous spans.
- Improve compression and sequential read efficiency.
- Optimize indexes.
- Remove deleted data when compaction processes tombstones.

### 6.1. Compaction Types in TSM

The 1.x storage engine docs describe the main phases:

| Phase | Purpose |
| --- | --- |
| Snapshot | Convert cache/WAL to TSM files, freeing cache and WAL |
| Level compaction | Merge files across levels 1–4 |
| Index optimization | Reorganize series and indexes to reduce duplication across files |
| Full compaction | Produce a more optimized set of TSM files, typically when a shard becomes cold or after deletes |

Level compaction starts from new TSM files and progressively merges them into higher levels. Lower levels often avoid certain CPU-expensive decompression/block-merging work; higher levels run less frequently and perform deeper reorganization to increase compression. Specific scheduling and thresholds depend on version.

Index optimization and full compaction are not mandatory immediately after every snapshot. The engine schedules them based on file count, shard state, delete data, and compaction parameters.

### 6.2. Why Continuous Snapshots Do Not Mean Compaction Is Keeping Up

A shard can snapshot successfully all the time yet still accumulate many TSM files if compaction cannot process them fast enough. In that case:
- Snapshots free cache and WAL.
- TSM files continue to be created.
- The compaction queue can grow.
- Queries must coordinate reading more files.
- Disk I/O and CPU can be heavily consumed by compaction.

Monitor snapshots and compaction separately. Watching only successful snapshot counts is not enough to conclude the storage engine is healthy.

## 7. TSM File Structure After Snapshot

TSM files are read-only files, typically memory-mapped so the engine accesses blocks efficiently. File structure has four main regions:

~~~text
+---------+----------------------+-----------+---------+
| Header  | Blocks               | Index     | Footer  |
+---------+----------------------+-----------+---------+
| Type /  | Timestamp + values   | Series key| Index   |
| version | encoded / compressed | time range| offset  |
+---------+----------------------+-----------+---------+
~~~

- **Header:** identifies file type and format version.
- **Blocks:** encoded/compressed timestamp and field values; blocks carry checksums to detect corruption.
- **Index:** maps series keys and time ranges to block offsets/sizes in the file.
- **Footer:** holds the offset to the index section.

A series key in TSM consists of measurement, tag set, and one field. Different fields of the same point can have separate index entries.

The index stores block min/max time along with offset and size. When querying a series over a time range, the engine can skip files/blocks outside that interval and read only matching blocks.

### 7.1. Data Compression

TSM encodes timestamps and values according to data structure:
- Timestamps typically use delta encoding, scaling, and integer encodings when time sequences are regular.
- Floats can use XOR-based encoding when consecutive values are close.
- Integers can use ZigZag and integer encodings.
- Booleans can be bit-packed.
- Strings use string compression.

This is why TSM files are usually significantly smaller than the uncompressed cache. Do not infer RAM usage from on-disk TSM size using a fixed ratio; compression depends on field type and data shape.

## 8. Example of a Shard Going Through a Snapshot Cycle

Suppose a shard for measurement sensor_readings receives temperature data from many devices.

- Telegraf sends line protocol batches.
- Each write is recorded in the WAL and updates the cache.
- Queries running immediately after writes still see the new points.
- When the cache reaches cache-snapshot-memory-size, the engine starts a snapshot.
- During the snapshot, new writes continue entering the WAL and active cache.
- The TSM file is written and synced.
- FileStore installs the new file; WAL segments reflected in the file can be reclaimed.
- The old snapshot cache is freed.
- New TSM files continue undergoing level compaction when eligible.

Commonly documented default config example: snapshot threshold around 25 MiB, cache maximum around 1 GiB, cold snapshot around 10 minutes. These values are version documentation baselines, not capacity formulas for production systems.

### 8.1. Why Do Queries Still See Data While a Snapshot Is Running?

Suppose:
- Cache A holds points prior to snapshot time.
- The engine creates a snapshot view from Cache A.
- Snapshot cache A is written to TSM.
- Cache B receives new writes while A is flushing.

Queries read installed TSM files, the still-available snapshot cache, and active cache B. Once the new TSM file is successfully installed, the engine switches to reading that file; once the old snapshot cache and WAL are no longer needed, they are freed.

This mechanism lets data move to disk without halting all shard writes/queries.

## 9. Configuration in InfluxDB OSS 1.x

InfluxDB 1.x uses the [data] configuration group in influxdb.conf or INFLUXDB_DATA_* environment variables.

Illustrative TOML example:

~~~toml
[data]
  cache-snapshot-memory-size = "25m"
  cache-max-memory-size = "1g"
  cache-snapshot-write-cold-duration = "10m"
  wal-fsync-delay = "0s"
~~~

Meaning:
- cache-snapshot-memory-size: threshold to start snapshotting.
- cache-max-memory-size: cache limit before rejecting writes.
- cache-snapshot-write-cold-duration: snapshot when the shard has no writes/deletes for the idle interval.
- wal-fsync-delay: wait before fsync to batch multiple sync operations.

Corresponding environment variables include:
- INFLUXDB_DATA_CACHE_SNAPSHOT_MEMORY_SIZE
- INFLUXDB_DATA_CACHE_MAX_MEMORY_SIZE
- INFLUXDB_DATA_CACHE_SNAPSHOT_WRITE_COLD_DURATION
- INFLUXDB_DATA_WAL_FSYNC_DELAY

Defaults documented in OSS 1.x may differ across releases/older branches. Check the actual configuration of the exact binary before relying on defaults; do not copy a config from InfluxDB 0.x or Enterprise assuming all parameter names are identical.

### 9.1. WAL and TSM Paths

In OSS 1.x:
- data.dir stores TSM data.
- data.wal-dir stores the WAL.
- wal-fsync-delay controls fsync batching.
- index-version controls the index type for new shards in releases that support this choice.

WAL and TSM data can be placed on volumes suited to infrastructure I/O characteristics. If splitting volumes, ensure both have durability and are backed up/monitored; splitting paths does not automatically create HA or data replicas.

## 10. Configuration in InfluxDB OSS 2.x

OSS 2.x continues using the TSM storage engine, but config names moved to storage-* and environment variables INFLUXD_STORAGE_*.

YAML example:

~~~yaml
storage-cache-snapshot-memory-size: 26214400
storage-cache-max-memory-size: 1073741824
storage-cache-snapshot-write-cold-duration: 10m0s
storage-wal-fsync-delay: 0s
~~~

Values in the example correspond to OSS 2.x configuration documentation:
- 26214400 bytes: 25 MiB snapshot threshold.
- 1073741824 bytes: 1 GiB cache maximum.
- 10m0s: snapshot when the shard has no writes/deletes for 10 minutes.
- 0s: no extra fsync batching delay.

Environment variables:
- INFLUXD_STORAGE_CACHE_SNAPSHOT_MEMORY_SIZE
- INFLUXD_STORAGE_CACHE_MAX_MEMORY_SIZE
- INFLUXD_STORAGE_CACHE_SNAPSHOT_WRITE_COLD_DURATION
- INFLUXD_STORAGE_WAL_FSYNC_DELAY

Settings can be applied via influxd flags, environment variables, or config files. In OSS 2.x, precedence is flags, then environment variables, then config file. When making changes, check runtime configuration and startup logs to verify the effective values.

### 10.1. WAL Flush on Shutdown

OSS 2.x has the storage-wal-flush-on-shutdown option. When enabled, InfluxDB snapshots/flushes the WAL before completing shutdown. Docs note this option is helpful in certain upgrade/downgrade situations to avoid WAL format compatibility issues.

This is not the only condition for data durability across restarts. Normally the WAL is used to rebuild the cache on startup. Do not manually delete the WAL or disable durability just for faster shutdowns.

## 11. Tuning Snapshot Threshold and Cache Maximum

### 11.1. Choosing a Reasonable Gap Between the Two Thresholds

cache-snapshot-memory-size should be sufficiently lower than cache-max-memory-size to give the engine time to snapshot and free memory before hitting the write-rejection limit.

If the two thresholds are too close together:
- Snapshots may start without enough headroom to absorb new writes.
- Ingest bursts can push the cache to the limit.
- Writes may be rejected before snapshots catch up.

If the snapshot threshold is too low:
- Snapshots happen frequently.
- Can generate many small TSM files.
- Compaction must process more files.

If the threshold is too high:
- Cache retains more data in RAM.
- Memory pressure increases, especially when many shards are active.
- WAL may persist longer before data is snapshotted.

### 11.2. Remember Thresholds Apply Per Shard

Suppose 20 shards are receiving data; each shard can maintain its own cache. You cannot take cache-max-memory-size = 1 GiB and conclude total process cache memory is always at most 1 GiB.

Total RAM pressure depends on:
- Number of active shards.
- Actual cache per shard.
- Number of series and fields.
- Ingestion rate and update rate.
- Cache snapshots currently being written.
- Indexes and other process memory structures.

Therefore, monitor process RAM and per-shard/engine cache metrics if provided by the version. Raising cache maximum in a multi-shard environment can increase OOM risk.

### 11.3. Cold Duration and Uneven Workloads

For bursty workloads:
- A large batch may hit the snapshot threshold immediately.
- Once the batch finishes, cold duration can trigger a snapshot for the remaining data.
- If cold duration is too long, cache may hold data longer than necessary.
- If too short, low-activity shards may create many small snapshots.

Do not adjust cold duration solely with the goal of "pushing data to disk as soon as possible." The WAL already handles recovery; balance RAM, file sizes, and compaction cost.

## 12. WAL fsync, Batch Writes, and Durability

### 12.1. wal-fsync-delay / storage-wal-fsync-delay

A value of 0s means no added wait interval to coalesce fsyncs. A duration greater than 0 lets multiple writes share one fsync, reducing contention on certain storage types.

Trade-offs:
- Low delay: write acknowledgements stay tightly coupled to fsync, but may increase I/O cost.
- High delay: may increase throughput, but un-fsynced data waits longer and the crash risk window widens.

OSS 1.x docs suggest around 0–100 ms for some non-SSD drives; this is guidance for specific conditions, not a mandatory value. Benchmark against your actual disk and load level.

### 12.2. Batch Writes Reduce Overhead

One request can contain many points. Reasonable batching helps reduce:
- HTTP request count.
- Parsing and dispatch overhead.
- Number of WAL syncs under appropriate configurations.

There is no single optimal batch size for all systems. Batch size must balance throughput, latency, payload size, retries, and client fault tolerance. If batches are too large, retries become costly and a single payload error can affect more points.

### 12.3. WAL Does Not Replace Backups

The WAL helps recover written data if the process restarts or fails prior to snapshotting. It does not protect against:
- Total loss of the disk holding the WAL.
- Filesystem or storage device corruption.
- Accidental deletion of both WAL and TSM.
- Host loss or site disaster.
- Logical bugs that wrote wrong data.

Appropriate backup/restore procedures, capacity monitoring, and volume durability are required. Do not treat the WAL as a standalone backup.

## 13. Compaction Throughput and I/O Pressure

Snapshots write new TSM files; compaction continues reading and rewriting existing TSM files. Both kinds of work can compete for CPU and disk I/O against ingestion/queries.

Related parameters in OSS 2.x include:
- storage-compact-throughput
- storage-compact-throughput-burst
- storage-max-concurrent-compactions
- storage-compact-full-write-cold-duration

### 13.1. Throughput Limits

storage-compact-throughput-burst limits maximum compaction write speed. In OSS 2.10 and later, storage-compact-throughput is a sustained limit independent of burst. In earlier versions, the burst setting also governed sustained throughput.

If the limit is too low:
- Compaction can accumulate a backlog.
- Small TSM files proliferate.
- Queries must coordinate reading many files.
- Old data may not be optimized promptly.

If the limit is too high:
- Compaction can compete for I/O with WAL, snapshots, and queries.
- Read/write latency can increase even though compaction finishes faster.

Increase throughput when storage infrastructure has been upgraded and has sufficient headroom; always monitor the impact on ingestion and queries.

### 13.2. Concurrent Compactions

storage-max-concurrent-compactions limits how many full/level compactions run concurrently. In OSS 2.x documentation, a value of 0 allows using roughly 50% of runtime.GOMAXPROCS(0) for compaction at runtime. This parameter does not apply to cache snapshotting.

Thus, reducing concurrent compactions does not necessarily reduce running snapshots. When investigating I/O, distinguish snapshot compaction from level/full compaction.

### 13.3. Full Compaction When a Shard Goes Cold

storage-compact-full-write-cold-duration defines how long a shard has no writes/deletes before full compaction is scheduled. In current OSS 2.x docs, the default is 4h0m0s.

Full compaction optimizes TSM files after a shard becomes cold; it is not a cache cold snapshot. Both parameters contain "cold" but govern two distinct operations:
- storage-cache-snapshot-write-cold-duration: snapshots the cache when there are no writes/deletes.
- storage-compact-full-write-cold-duration: full compaction of TSM files when the shard has no writes/deletes.

## 14. Observing Snapshots and Detecting Bottlenecks

When the write system slows down, do not immediately raise cache maximum. Examine all three layers: WAL, cache snapshots, and compaction.

Signals to observe:

| Signal | What It May Indicate |
| --- | --- |
| Steady increase in cache usage | Ingestion exceeds snapshot rate, or snapshots are not triggering/completing |
| Writes rejected due to cache max | Cache hit protective threshold; snapshots not freeing memory fast enough |
| Rapid WAL directory growth | Slow snapshot/flush, I/O issues, or increased write rate |
| Increasing snapshot duration | Slow TSM write/fsync, large cache, or busy storage |
| Many small TSM files | Frequent snapshots or compaction backlog |
| Increasing storage_compactions_queued | Compaction is getting backed up |
| Sustained high storage_compactions_active | Many compactions consuming resources |
| High disk utilization/latency | WAL, snapshots, compaction, or queries competing for I/O |
| Restart takes long to replay | Large WAL backlog or many segments needing recovery |

In OSS 2.x, configuration docs recommend monitoring storage_compactions_queued and storage_compactions_active from the /metrics endpoint, along with OS or infrastructure disk I/O utilization/throughput. For OSS 1.x, use logs, /debug/vars, and _internal statistics when appropriately enabled and configured.

### 14.1. Trace Logging

OSS 1.x has a trace-logging-enabled option for more detailed TSM engine and WAL logging. Enable it only for targeted investigations and limited durations because detailed logs can increase disk usage and overhead. Do not use trace logging as a default production configuration.

## 15. Symptom-Based Diagnostic Procedure

| Symptom | Possible Cause | Inspection Direction |
| --- | --- | --- |
| cache maximum memory size exceeded | Cache growing faster than snapshot capability | Check per-shard cache, snapshot threshold, WAL, and disk I/O |
| WAL directory growing continuously | Snapshots cannot keep up or TSM writes are slow | Check snapshot duration, fsync, disk latency, and compaction |
| RAM rises even with small on-disk TSM | Uncompressed cache, multiple shards/cache snapshots, and indexes | Evaluate shard count, series, cache thresholds, and process memory |
| Many small TSM files | Too frequent snapshots or compaction backlog | Check threshold and compaction queue |
| Slow queries after heavy ingest | Many TSM files, index/file overlap, disk contention | Check compaction backlog and query I/O |
| Write latency increases during compaction | Compaction contending for I/O with WAL and queries | Measure disk throughput, burst, and concurrency |
| Long restarts | Large WAL to replay or slow storage | Check WAL size, device, and startup logs |
| New data queryable without a new TSM file | Points still in cache/WAL | Normal behavior prior to snapshotting |
| Raised cache max but errors return | Ingestion rate still exceeds flush rate | Find snapshot/compaction/storage bottleneck instead of just adding RAM |
| Data lost after disk failure | WAL and TSM resided on the same failed/corrupted disk | Restore from appropriate backup/replica; WAL is not a backup |

### 15.1. Recommended Investigation Sequence

1. Identify the exact influxd version and runtime configuration.
2. Identify the affected shard/bucket/database.
3. Check cache usage and snapshot counts if metrics are available.
4. Check WAL size and growth rate.
5. Check snapshot/compaction logs alongside disk latency.
6. Compare write rate against flush/compaction speed.
7. Change only one parameter at a time and re-measure.
8. Verify write errors, query latency, and RAM after changes.

Never manually delete WAL/TSM files to "free space." Do not set thresholds beyond physical RAM capacity. If disk fills up, manage capacity and retention/backups via operational procedures rather than deleting active engine files.

## 16. Practice Exercises with Answers

**Exercise 1 — Where is newly written data queried from?** A point was just successfully written, but no new TSM file exists yet. Why can queries still read it?

**Answer:** The point resides in the shard's cache and is coordinated with the WAL. Queries combine the cache with TSM files; they do not have to wait for a snapshot to read it.

**Exercise 2 — Distinguishing two cache thresholds.** cache-snapshot-memory-size is 25 MiB and cache-max-memory-size is 1 GiB. How do these thresholds differ?

**Answer:** 25 MiB is the threshold that starts snapshotting to free cache; 1 GiB is the upper limit that can cause the engine to reject writes if the cache keeps growing.

**Exercise 3 — Cold snapshot.** A shard receives a small batch and then no writes/deletes for 10 minutes. Which parameter can trigger a snapshot?

**Answer:** cache-snapshot-write-cold-duration in OSS 1.x or storage-cache-snapshot-write-cold-duration in OSS 2.x.

**Exercise 4 — Can the WAL be deleted as soon as a snapshot starts?**

**Answer:** No. Corresponding WAL segments can only be reclaimed after the data has been successfully written to a TSM file, synced, and installed into FileStore per engine procedure.

**Exercise 5 — Snapshot or compaction?** Writing cache to a new TSM file is which activity? Merging multiple level 1 TSM files into level 2 is which activity?

**Answer:** The first activity is a cache snapshot. The second activity is level compaction.

**Exercise 6 — Cache max exceeded.** Writes begin returning cache maximum memory size exceeded errors. Should you simply double cache max?

**Answer:** Not right away. First inspect ingestion rate, snapshot threshold, WAL growth, disk latency, and compaction backlog. Raising cache max only adds RAM headroom without fixing a flush bottleneck.

**Exercise 7 — Why is RAM larger than TSM?**

**Answer:** The cache holds uncompressed data and in-memory structures; TSM files use block encoding/compression. Cache memory cannot be inferred from TSM file size by a fixed ratio.

**Exercise 8 — Tuning WAL fsync.** What are the benefits and trade-offs of setting wal-fsync-delay greater than 0?

**Answer:** It can coalesce multiple fsyncs to reduce overhead/contention; in return, writes wait longer before WAL syncing. Verify durability requirements and benchmark on real storage.

**Exercise 9 — Compaction backlog.** Snapshots succeed, yet small TSM files increase and storage_compactions_queued rises. Which layer should be checked?

**Answer:** Inspect compaction throughput, concurrent compactions, and disk I/O. Cache snapshotting is working, but compaction may be unable to keep up.

**Exercise 10 — Version 2.10.** Why check the version before tuning storage-compact-throughput?

**Answer:** Starting in OSS 2.10, sustained throughput and burst throughput are two independent limits. In earlier versions, the burst setting also governed sustained throughput.

## 17. Cache Snapshot Operations Checklist

| Item | Question | Pass Criterion |
| --- | --- | --- |
| Version | Running OSS 1.x or 2.x, which release? | Using exact parameter names |
| Shards | How many shards are active? | Total cache/RAM estimated |
| WAL | Is WAL growing or stable? | Replayable and adequate disk space |
| Cache snapshot threshold | Do snapshots happen before cache max? | Adequate headroom |
| Cache max | Are there write rejections? | Not exceeding sensible RAM limits |
| Cold duration | Does workload have bursts/idle periods? | Flushes at proper cadence |
| fsync delay | Do durability and disk latency fit? | Not changing delay without verification |
| TSM files | Are small files accumulating? | Compaction keeping up |
| Compaction | How are queues, active jobs, and I/O? | No prolonged backlog |
| Query | Are cache and TSM both read properly? | Recent data is queryable |
| Recovery | Are WAL replay and startup healthy? | No recovery errors |
| Backup | Are independent backups in place? | Not relying on WAL for disaster recovery |
| Change control | Changed one parameter at a time and re-measured? | Baseline and rollback ready |

## 18. Differences Between InfluxDB OSS 1.x and 2.x

| Item | OSS 1.x | OSS 2.x |
| --- | --- | --- |
| Storage engine | TSM1 | TSM |
| Data partitioning | Database, retention policy, shard group | Organization, bucket, shard |
| Cache snapshot threshold | cache-snapshot-memory-size | storage-cache-snapshot-memory-size |
| Cache maximum | cache-max-memory-size | storage-cache-max-memory-size |
| Cold snapshot | cache-snapshot-write-cold-duration | storage-cache-snapshot-write-cold-duration |
| WAL fsync delay | wal-fsync-delay | storage-wal-fsync-delay |
| Environment variables | INFLUXDB_DATA_* | INFLUXD_STORAGE_* |
| TSM/WAL write path | WAL + cache + snapshot + TSM | WAL + cache + snapshot + TSM |
| Common query language | InfluxQL | Flux; InfluxQL available via compatibility API in supported setups |

Both generations use the WAL/cache/TSM principle. Differences lie primarily in data management structures, parameter names, paths, and certain release-specific capabilities/configurations. Flux in OSS 2.x does not alter the snapshot mechanism of the storage engine.

This article does not describe InfluxDB 3 Core. InfluxDB 3 uses a different storage and durability architecture; do not apply cache-snapshot-memory-size, storage-cache-*, or the OSS 1.x/2.x TSM model to Core.

## 19. Official Reference Documentation

1. [InfluxDB OSS 1.x — In-memory indexing and the TSM](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/) — WAL, cache, TSM files, snapshots, and compaction.
2. [InfluxDB OSS 2.x — Storage engine internals](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/) — write path, WAL fsync, cache, and TSM.
3. [InfluxDB OSS 1.x — Configuration](https://docs.influxdata.com/influxdb/v1/administration/config/) — cache thresholds, WAL directory, and fsync delay.
4. [InfluxDB OSS 2.x — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — storage-cache-*, WAL, and compaction settings.
5. [InfluxDB OSS 2.x — File system layout](https://docs.influxdata.com/influxdb/v2/reference/internals/file-system-layout/) — TSM and WAL locations under engine path.
6. [InfluxDB OSS 1.x — TSI details and compactions](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/) — compaction scheduling and throttling parameters.

> **Operational Principle:** The WAL protects recently written data and rebuilds the cache; the cache makes new data queryable; snapshots turn the cache into TSM files; compaction optimizes TSM files. Monitor each phase separately, keep safe headroom between snapshot threshold and cache maximum, and tune only after measuring ingestion rate, WAL growth, RAM, and disk I/O.