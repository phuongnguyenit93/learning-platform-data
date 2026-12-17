# Optimizing Schema, Shards, and Compaction in TSM

> **Chapter:** Performance Optimization. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lesson focuses on three layers directly affecting TSM storage performance in InfluxDB: schema design to control series cardinality, selecting shard-group duration matching retention and query patterns, and understanding/tuning compaction to balance write throughput, query latency, CPU, RAM, and disk I/O.

## 1. Objectives and Version Scope

TSM (Time-Structured Merge Tree) is the time-series storage format for InfluxDB 1.x and InfluxDB OSS 2.x. Optimizing TSM is not merely tuning a single compaction parameter. Overall performance depends on how applications generate series, how InfluxDB partitions data over time, how WAL/caches flush, and how TSM files are merged.

After completing this lesson, learners will be able to:

1. Explain the WAL → cache → TSM write path and the role of compaction.
2. Distinguish the TSM data format from TSI/`inmem` indexes.
3. Design tags/fields/measurements for efficient querying and bounded cardinality.
4. Estimate the impact of tag combinations on RAM and series count.
5. Choose shard-group duration based on retention, query windows, throughput, and backfill.
6. Understand snapshot compaction, level compaction L1–L4, index optimization, and full compaction.
7. Interpret cache, WAL, and compaction parameters in InfluxDB 1.x configuration.
8. Use InfluxQL and `influx_inspect` to observe cardinality, shards, and disk usage.
9. Establish a tuning workflow with measurement, single-variable changes, and post-change verification.

**Scope:** specific configuration examples use InfluxDB OSS 1.x (particularly the 1.11.x line) and the TSM engine of InfluxDB OSS 2.x. InfluxDB 2.x calls the data container a bucket rather than a database/retention policy; shard group concepts remain similar. InfluxDB 3.x uses a different storage architecture; the TSM parameters in this lesson do not apply directly.

## 2. What Is TSM and Why Tune It?

TSM organizes data by series key and timestamp, storing it in sorted, compressed files. A series key is defined by measurement, tag set, and field key. Field values for a series are sorted chronologically so the engine reads exact data regions needed.

TSM has several key properties:

- TSM files contain compressed, read-only data once created; new writes pass through WAL and cache.
- Data is organized by series/time, so queries with proper time and tag filters can limit series and blocks read.
- Timestamps are typically delta-encoded; floats can use XOR encoding; integers, booleans, and strings use dedicated encoders.
- Compaction merges small files, reorganizes data, recompresses, and removes data marked deleted by tombstones.
- Indexes locate measurements, tags, and series; indexes can be in-memory or on-disk TSI depending on version/configuration.

Effective tuning often yields multiple gains simultaneously: lower RAM usage, steadier writes, fewer small files, fewer series scanned per query, better compression, and more predictable post-restart recovery times.

## 3. Distinguishing TSM and TSI

These two acronyms are frequently confused:

| Component | TSM | TSI |
| --- | --- | --- |
| Full name | Time-Structured Merge Tree | Time Series Index |
| Role | Time-series data storage format | Index structure for measurements/tags/series |
| Primary data | Compressed field values and timestamps inside TSM files | Series keys, series IDs, and measurement/tag relationships |
| Primary impact | Disk usage, compression, scan/read layout, compaction | RAM/index footprint and tag-based series lookup speed |
| Interchangeable? | No | No |

InfluxDB 1.x can use either `inmem` or TSI (`index-version = "tsi1"`). Both index choices still use TSM as the data format. InfluxDB OSS 2.x also uses the TSM storage engine, and its storage engine documentation describes TSI for serving queries as cardinality grows.

TSI does not make a high-cardinality schema free. TSI moves most of the index from heap to disk/page cache and relaxes RAM limits, yet high series counts still increase index I/O, metadata, compaction time, and query work.

## 4. Write Path: WAL, Cache, TSM, and Compaction

### 4.1. Data Write Flow

~~~mermaid
flowchart TD
    A[HTTP write / line protocol] --> B[Parse and validate point]
    B --> C[Append to WAL]
    C --> D[fsync durability]
    D --> E[Update in-memory cache]
    E --> F[Point queryable]
    F --> G{Snapshot threshold or idle timeout?}
    G -->|Yes| H[Write cache snapshot to TSM]
    G -->|No| E
    H --> I[Install immutable TSM file]
    I --> J[Level compaction L1-L4]
    J --> K[Index optimization / full compaction]
    K --> L[Read-optimized TSM files]
~~~

Upon receiving writes, InfluxDB writes to the WAL for durability and updates the in-memory cache. Queries can read from both the cache and TSM files. When the cache hits the snapshot threshold or a shard receives no writes for an interval, the engine flushes cache to a TSM file and can reclaim safely persisted WAL segments.

### 4.2. Role of Each Component

| Component | Optimized for | Costs/points to monitor |
| --- | --- | --- |
| WAL | Sequential writes, durability | Disk latency, fsync, WAL size, and replay speed |
| Cache | Absorbing new writes and serving recent queries | RAM, active series count, snapshot frequency |
| TSM files | Series/time reads and compressed storage | File count, file sizes, duplicated indexes, and disk reads |
| Compactor | Merging and optimizing files | CPU, RAM, disk write/read, backlog |
| Index | Looking up series by measurement/tag | Heap or page cache, cardinality, index file count |

### 4.3. Why Is Compaction Necessary?

If snapshots merely wrote new files without merging, a shard would accumulate many small TSM files. Queries would have to open and merge metadata across many files; series/indexes would repeat across files; and data would not be arranged optimally for compression and scans.

Compaction merges files by level, orders blocks by series/time, applies better encoders, and purges tombstone-deleted blocks. Compaction is therefore essential background work turning write-optimized data into read-optimized data.

## 5. Designing Schemas to Control Cardinality

### 5.1. What Is Series Cardinality?

In InfluxDB 1.x, series cardinality is the number of unique combinations of database, measurement, tag set, and field key. It can be roughly estimated by summing across measurements: unique tag sets multiplied by field keys in that measurement.

If a measurement has a `host` tag with 100 values and a `region` tag with 5 values, a simple upper bound is 500 tag combinations. Adding a `request_id` tag with millions of values causes series count to spike rapidly.

Multiplying value counts per tag is only an upper bound; dependent tags or sparse combinations yield lower actual cardinality. Even so, it is a solid way to catch risky schemas prior to ingest.

### 5.2. Tag or Field?

| Use tag | Use field |
| --- | --- |
| Stable metadata frequently filtered or `GROUP BY`ed | Measured values varying per point |
| `host`, `region`, `service`, `device_type` | `temperature`, `cpu_usage`, `latency_ms` |
| Finite or bounded value domain | Measurements, event strings, high-cardinality IDs |
| Needs indexing to select series | Does not need per-value indexing |

Tag values are indexed; field values are not indexed. Tag filtering helps InfluxDB select series efficiently. However, each new tag combination creates another series and adds index pressure. Do not convert every attribute into a tag solely for query speed.

### 5.3. Avoiding High-Cardinality Tags

Common problematic tags:

- `request_id`, `trace_id`, `span_id`.
- `user_id`, `session_id`, `email`.
- Full URLs containing path parameters or query strings.
- Hashes, random UUIDs, transaction IDs.
- Exception messages or free-form text.

If these values must be retained for analysis, consider fields, logs, or a dedicated tracing store. Moving them to fields lowers series cardinality, though filtering on fields may scan points within the time range; decide based on actual workloads.

### 5.4. Put Each Attribute in Its Own Tag

Query-friendly design:

~~~text
weather_sensor,crop=blueberries,plot=1,region=north temp=50.1
weather_sensor,crop=blueberries,plot=2,region=midwest temp=49.8
~~~

Poor design:

~~~text
weather_sensor,crop=blueberries,location=plot-1.north temp=50.1
weather_sensor,crop=blueberries,location=plot-2.midwest temp=49.8
~~~

The second schema concatenates plot and region into one tag. Filtering by region requires regex; queries become harder to optimize and cannot group independently on each attribute. Separate tags keep filtering and `GROUP BY` clear.

### 5.5. Do Not Encode Attributes into Measurements or Field Keys

Avoid creating measurements like:

~~~text
cpu_api01
cpu_api02
cpu_worker01
~~~

Use a single common measurement instead:

~~~text
cpu,host=api01 usage_idle=91.2
cpu,host=api02 usage_idle=87.5
cpu,host=worker01 usage_idle=76.4
~~~

Similarly, avoid dynamic field keys such as `temperature_room_01`, `temperature_room_02`. Use one `temperature` field key and a `room` tag. This reduces schema fragmentation and simplifies aggregate queries.

### 5.6. Avoid Identical Tag Key and Field Key Names

Never give a tag and a field the exact same name in the same measurement—such as both a `status` tag and a `status` field. This causes confusion in queries and unpredictable results. Use distinct names, such as `status_code` for the tag and `status_message` for the field.

### 5.7. Keep Field Types Consistent

Each field key should maintain a consistent type. For instance, `temperature` is always float, `success` is always boolean, and `payload_size` is always integer. If the same field is written as a string in one shard and a float in another, aggregate queries or schema merges can hit type conflicts.

When changing a data type, consider creating a new measurement/field or running a planned migration rather than silently changing field types across deployments.

## 6. Measuring Cardinality Before Tuning

### 6.1. InfluxQL Cardinality Queries

Prefer estimated cardinality for periodic checks:

~~~sql
SHOW SERIES CARDINALITY ON "metrics";
SHOW MEASUREMENT CARDINALITY ON "metrics";
SHOW TAG KEY CARDINALITY ON "metrics";
SHOW TAG VALUES CARDINALITY ON "metrics";
~~~

When exact counts are genuinely needed, use:

~~~sql
SHOW SERIES EXACT CARDINALITY ON "metrics";
~~~

Exact cardinality is computed directly from TSM data and can be expensive on high-series databases. Never run exact cardinality continuously in production just to populate a dashboard.

### 6.2. Finding Measurements Driving Series Growth

Combine cardinality queries with inspection per measurement and tag key. If cardinality spikes suddenly, determine:

1. Which measurement is growing series fastest?
2. Which tag key has rapidly growing new values?
3. Which tag values hold random IDs or per-request data?
4. Did growth come from a new Telegraf/app source or a schema change?
5. Is cardinality growth accompanied by heap growth, GC, write latency, or query latency?

InfluxDB 1.x provides offline tools such as `influx_inspect reporttsi` to break down cardinality by measurement/shard. Use it for deep investigation matching your version and actual data paths.

### 6.3. Cardinality Limits Do Not Replace Schema Design

In InfluxDB 1.x, limits such as `max-series-per-database` and `max-values-per-tag` block writes creating new series/tag values. These are safety guardrails, not design targets. Hitting them causes new data to be rejected or partially written; raising limits to unlimited merely postpones RAM/index exhaustion.

These limits reside in InfluxDB 1.x `inmem` index settings; do not treat them as universal cardinality limits across all TSI configurations or InfluxDB generations.

## 7. Optimizing Queries for the Schema

### 7.1. Filter Time and Tags Early

Queries should bound time ranges and apply tag filters:

~~~sql
SELECT mean("usage_idle")
FROM "telegraf"."autogen"."cpu"
WHERE time >= now() - 1h
  AND time < now()
  AND "host" = 'api-01'
GROUP BY time(30s), "host"
fill(null)
~~~

Time predicates restrict shards/time ranges; tag filters select series. Filtering solely by field value forces the engine to read points across the time range and check fields.

### 7.2. Select Only Needed Fields

Avoid broad queries like `SELECT *` when dashboards only need a couple of fields. Explicit field selection reduces data read, processed, and transferred over HTTP.

### 7.3. Be Careful with Regex and Wildcards

Regex on measurements or tag values can widen scanned series. Prefer equality filters for common dimensions. Where regex is genuinely needed, bound time range, pattern complexity, and matched measurements.

### 7.4. Use Retention Policies and Purpose-Built Downsampling

High-frequency raw data often only needs short retention; per-minute/hour aggregates can be kept longer. Continuous Queries in InfluxDB 1.x or equivalent tasks in newer versions can produce rollup measurements with simpler schemas.

Downsampling shrinks total point counts and disk usage, while preserving enough resolution for investigations. Never drop raw data before verifying dashboards, alerts, and reports no longer depend on it.

## 8. Shards and Shard Groups

### 8.1. Relationship Between Databases, Retention Policies, and Shard Groups

In InfluxDB 1.x:

- A database contains measurements and retention policies.
- A retention policy defines retention duration, replication factor, and shard-group duration.
- A shard group spans a time interval within a retention policy.
- A shard holds series/points for that time interval and has its own WAL, cache, index, and one or more TSM files.

In InfluxDB OSS, a shard group typically contains one shard. InfluxDB Enterprise 1.x clusters can distribute multiple shards in a shard group across multiple data nodes.

In InfluxDB 2.x, buckets replace database/retention-policy pairs; data is still partitioned chronologically into shard groups and shards.

### 8.2. Default Shard-Group Durations

InfluxDB selects defaults based on retention duration:

| Retention duration | Default shard-group duration |
| --- | --- |
| Less than 2 days | 1 hour |
| 2 days to 6 months | 1 day |
| Greater than 6 months | 7 days |

These defaults suit many workloads. High-throughput or long-running systems may benefit from longer shard groups if query windows, retention, and backup policies allow.

### 8.3. Short Shards vs. Long Shards

| Short shard groups | Long shard groups |
| --- | --- |
| More shard groups | Fewer shard groups |
| Finer retention drops and incremental backups | Lower metadata/shard overhead |
| Long queries may open many shards | Common queries may read fewer shards |
| Can increase compaction and file/index overhead | Can improve compression and queries in certain workloads |
| Expired data deleted in smaller increments | Expired data may linger until the whole group ages out |

InfluxDB retention enforcement drops entire shard groups, not individual points. Consequently, data whose timestamps passed retention remains queryable until the entire shard group's end time ages past retention and the next enforcement check runs.

### 8.4. Recommended Shard Durations

InfluxDB 1.x documentation lists reference points for high-throughput workloads:

| Retention policy | Reference shard-group duration |
| --- | --- |
| ≤ 1 day | 6 hours |
| > 1 day and ≤ 7 days | 1 day |
| > 7 days and ≤ 3 months | 7 days |
| > 3 months | 30 days |
| Infinite | 52 weeks or longer |

Additional guidelines:

- Shard groups should span roughly twice the time range of the most frequent queries.
- Each shard group should hold more than 100,000 points.
- Each series in a shard group should hold more than 1,000 points.

These are guidelines to begin benchmarking, not hard rules. Workloads with short queries, tight retention, or fast expiration needs may require shorter shards.

### 8.5. Creating a Retention Policy with Explicit Shard Duration

InfluxDB 1.x example:

~~~sql
CREATE RETENTION POLICY "metrics_30d"
ON "metrics"
DURATION 30d
REPLICATION 1
SHARD DURATION 7d
DEFAULT;
~~~

For single-node InfluxDB OSS, replication factor creates no extra data copies; leave it at 1. Replication applies to InfluxDB Enterprise clusters.

After creation, verify:

~~~sql
SHOW RETENTION POLICIES ON "metrics";
SHOW SHARDS;
~~~

Shard-group duration must be shorter than retention duration. Changing retention or shard duration on a populated database requires planning because existing shard groups are not automatically split into smaller groups.

### 8.6. Shard Duration in InfluxDB 2.x

In InfluxDB OSS 2.x, shard-group duration is tied to buckets. Inspect with:

~~~bash
influx bucket list
~~~

When creating or updating a bucket, pass `--shard-group-duration` matching your CLI/server version. Shard-group duration must be shorter than the retention period. Do not apply InfluxDB 1.x database/retention-policy management commands to the 2.x bucket API.

## 9. Historical Data Backfill and Shard Explosion

When backfilling historical data spanning months or years, InfluxDB may have to create many shard groups during writes. The shard precreator only pre-creates shards for future intervals; historical data is not pre-created. Creating hundreds or thousands of shards simultaneously spikes metadata, index work, and I/O contention, degrading write throughput or spiking memory.

A backfill procedure should:

1. Estimate the time range, series count, and point count to ingest.
2. Use a retention policy/bucket suited to the history being kept.
3. Choose a longer shard-group duration if retention permits and read workloads do not require finer granularity.
4. Load data in controlled batches and time ranges.
5. Monitor shard creation, WAL, cache, compaction, and disk throughput.
6. After backfilling, verify queries, cardinality, retention, and backups.

InfluxDB 1.x documentation notes 52 weeks as a common shard duration for massive backfills when retention permits. Never set shard duration longer than retention; nor should you arbitrarily alter production config just to optimize a one-off historical load.

## 10. Compaction in TSM

### 10.1. Snapshot Compaction

Snapshots flush data from cache/WAL into TSM files. This frees cache memory and allows safely persisted WAL segments to be reclaimed. Snapshots are triggered by memory thresholds or shard write inactivity.

Overly frequent snapshots generate many small TSM files, forcing level compaction to merge more files. Delayed snapshots allow cache/WAL to grow large, increasing RAM/disk pressure.

### 10.2. Level Compaction L1–L4

After snapshots, TSM files merge through levels:

1. L1 receives newly snapshotted files.
2. Multiple L1 files merge into L2.
3. L2 files merge into L3.
4. L3 merges into L4, the fully compacted level in the standard level cycle.

Lower-level compactions generally avoid CPU-heavy decompression and block re-encoding. Higher levels run less often yet reorganize blocks and compress more efficiently.

### 10.3. Index Optimization Compaction

As many L4 files accumulate, internal indexes can grow large with duplicated series keys across files. Index optimization compaction redistributes series/indexes across a new set of TSM files to:

- Reduce duplicated series indexes per file.
- Place points of the same series closer together within the same file.
- Reduce unique series a reader must inspect per file.
- Improve query and index lookup overhead.

### 10.4. Full Compaction

Full compaction typically runs when a shard becomes cold (no writes/deletes for `compact-full-write-cold-duration`) or when deletes require cleanup. It produces a more optimal TSM file set incorporating level and index optimizations. Once fully compacted, a shard requires no further compaction until new writes or deletes arrive.

Deletes typically write tombstones marking blocks to ignore. Disk space does not automatically shrink at `DELETE` execution time; tombstoned data is physically reclaimed during compaction.

### 10.5. Workload Impact

Compaction consumes CPU and disk I/O. If compaction falls behind the write rate, TSM file counts and backlogs can grow. Conversely, running too many concurrent compactions can slow queries and writes due to resource contention.

Never disable compaction to temporarily boost production writes. Doing so merely defers background work, inflating file counts and read costs later.

## 11. Cache, WAL, and Compaction Parameters in InfluxDB 1.x

The following parameters reside in the `[data]` section of `influxdb.conf`. Defaults are starting points; never copy tuning settings from another machine without measuring your workload.

| Parameter | Documented default | Meaning and when to consider |
| --- | --- | --- |
| `cache-max-memory-size` | `1g` | Per-shard cache ceiling before rejecting writes; raise when cache fills, but budget RAM across all active shards |
| `cache-snapshot-memory-size` | `25m` | Cache threshold to snapshot to TSM; too low creates many small files, too high raises RAM and snapshot duration |
| `cache-snapshot-write-cold-duration` | `10m` | Snapshots cache when a shard receives no writes/deletes for this duration |
| `compact-full-write-cold-duration` | `4h` | When a shard stays idle long enough, the engine can full-compact TSM files |
| `max-concurrent-compactions` | `0` | `0` allows compactor to use ~50% of CPU cores; set a specific number to cap CPU contention |
| `compact-throughput` | `48m` bytes/s | Caps compaction disk write rate |
| `compact-throughput-burst` | `48m` bytes/s | Caps throughput during short bursts |
| `wal-fsync-delay` | `0s` | Adds delay before `fsync` to batch fsyncs; consider for slow disks at the cost of higher write acknowledgment latency |

### 11.1. Cache Snapshot Threshold

If `cache-snapshot-memory-size` is too low relative to write rate, cache snapshots repeatedly and spawns many small TSM files, increasing compaction overhead. Raising the threshold reduces snapshot files, but retains more memory and must be budgeted across active shards.

`cache-max-memory-size` is a protective cap. Once hit, shard caches can reject writes. Only raise the cap after confirming compaction can keep up and the host has spare RAM; otherwise, you merely delay the failure.

### 11.2. Compaction Concurrency

`max-concurrent-compactions = 0` defaults to roughly half of CPU cores. If compaction backlogs grow while CPU has headroom and disks are unsaturated, test raising concurrency incrementally. If query latency spikes during compaction, CPU/disk contention exists—lower concurrency or investigate storage throughput first.

### 11.3. Compaction Throughput

`compact-throughput` and `compact-throughput-burst` cap compactor disk write bytes per second and during bursts. Too low allows backlogs to build; too high can saturate disk bandwidth and hurt writes/queries. Tune according to measured disk throughput and critical workload latency.

### 11.4. WAL Fsync Delay

`wal-fsync-delay` batches multiple fsync calls to ease contention on certain disk types. InfluxDB documentation suggests 0–100 ms for non-SSDs when necessary. This trades write acknowledgment latency for throughput; do not add delay when applications require low acknowledgment latency or disks already perform well.

## 12. Choosing `inmem` vs. TSI in InfluxDB 1.x

### 12.1. When to Choose TSI?

In InfluxDB 1.11.x:

- `inmem` is the backward-compatible default where indexes rebuild in RAM and cardinality is memory-bound.
- `tsi1` stores indexes on disk, uses page cache for hot data, and fits high-cardinality production better.

TSI should be considered when series counts grow large, heap/index memory climbs, or servers hit OOM from cardinality. For small datasets and ephemeral development, `inmem` can be simpler.

### 12.2. Enabling TSI for New Shards

In `[data]` of `influxdb.conf`:

~~~toml
[data]
  index-version = "tsi1"
~~~

Or via environment variable:

~~~text
INFLUXDB_DATA_INDEX_VERSION=tsi1
~~~

This parameter governs index type for new shards. Changing config does not automatically convert all existing shards.

### 12.3. Converting Existing Shards to TSI

In InfluxDB 1.x, converting existing shards is an offline operation:

1. Schedule a maintenance window and verify backups are restorable.
2. Stop InfluxDB per operational procedures.
3. Configure `index-version = "tsi1"`.
4. Follow version-exact index conversion steps, including handling existing shard index directories.
5. Run `influx_inspect buildtsi` with exact data and WAL directories and proper user/permissions.
6. Verify index and file permissions, then start InfluxDB.
7. Validate queries, cardinality, and logs before closing maintenance.

Never delete index directories arbitrarily. Official conversion steps may instruct removing existing shard index directories before running `buildtsi`; follow exact paths and order from your version's documentation only after stopping the service and verifying backups. Never delete TSM files or WAL. Never run `buildtsi` on a data directory actively used by `influxd`. This is a data maintenance procedure, not an online tuning command.

## 13. Tools for Inspecting Shards and TSM Files

### 13.1. InfluxQL for Viewing Shards

In InfluxDB 1.x:

~~~sql
SHOW SHARDS;
SHOW RETENTION POLICIES ON "metrics";
SHOW SERIES CARDINALITY ON "metrics";
~~~

Check shard count per database/retention policy, shard-group time spans, and cardinality. If a database has excessive tiny shards, review shard duration, retention, and ingest/backfill patterns.

### 13.2. `influx_inspect report-disk`

`influx_inspect report-disk` displays TSM storage by shard; with `-detailed`, it breaks down usage by database, retention policy, and measurement.

Example:

~~~bash
influx_inspect report-disk -detailed /var/lib/influxdb/data
~~~

The example path matches default Linux packages; adjust for your `data-dir`. This tool pinpoints measurements/shards consuming large disk space, though it does not explain cardinality causes on its own.

### 13.3. `influx_inspect reporttsi`

`influx_inspect reporttsi` breaks down cardinality by database, measurement, and shard. Use it when total cardinality climbs and you need to identify which measurement drives the growth.

~~~bash
influx_inspect reporttsi \
  -db-path /var/lib/influxdb/data/metrics
~~~

### 13.4. Integrity Checks

Tools like `influx_inspect verify`, `verify-seriesfile`, and `verify-tombstone` check integrity when file/index corruption is suspected. They are not routine speedup tools; run them according to your version's maintenance guide.

## 14. Tuning by Symptom

| Symptom | Possible cause | Investigation steps |
| --- | --- | --- |
| RAM grows over time | High cardinality, `inmem` index, large cache | Check cardinality by measurement/tag; consider TSI on v1 |
| OOM when creating new series | `inmem` index exceeds RAM capacity | Check series growth and migrate to TSI per procedure |
| Write latency rises | WAL fsync, disk contention, cache snapshots, or compaction | Measure disk latency, WAL, cache, snapshots, and write batches |
| Cache maximum memory exceeded | Snapshots/compaction falling behind writes | Check compaction backlog and disk throughput before raising cache cap |
| Many small TSM files | Overly frequent snapshots or compaction lag | Check snapshot threshold, compaction concurrency, and throughput |
| High compaction CPU | Many files/series, full compaction, high concurrency | Check shard distribution, compaction activity, and CPU headroom |
| Query latency climbs after ingest period | Rising cardinality, many shards/files, weak tag filters | Review schema, time ranges, indexes, and file counts |
| Disk usage remains high after `DELETE` | Tombstones not yet compacted | Wait/observe full compaction; verify shard is cold |
| Slow backfill and RAM spike | Many historical shards created at once | Batch by time range, use longer shard duration if policy allows |
| Slow retention cleanup | Retention enforcement drops entire shard groups | Check group duration and retention check interval |

Do not blame compaction for every write slowdown. A high-cardinality schema or storage lacking IOPS may be the root cause; simply increasing `max-concurrent-compactions` there can make things worse.

## 15. Controlled Tuning Workflow

1. **Establish baseline:** record write values/s, query p50/p95, RAM/heap, CPU, disk latency/throughput, disk usage, shard count, and TSM file count.
2. **Measure cardinality:** use estimated cardinality broken down by measurement/tag; exact counts only when necessary.
3. **Fix schema:** remove random IDs from tags, split concatenated tags, standardize field types and measurement names.
4. **Evaluate index:** on InfluxDB 1.x, determine whether `inmem` or TSI fits; never confuse TSI with TSM.
5. **Evaluate shard duration:** match against retention, query windows, points/shard, and backfill rate.
6. **Observe compaction:** monitor file counts, cache snapshots, compaction concurrency, and disk throughput.
7. **Adjust one parameter group:** e.g., cache snapshot threshold or compaction concurrency, never all values at once.
8. **Re-measure the same workload:** compare write latency, query latency, CPU, RAM, and disk I/O.
9. **Keep or roll back:** document configuration, rationale, and results so you can revert to baseline.

Every tuning step needs a clear hypothesis. For example, "small TSM files grow rapidly because cache snapshots trigger too frequently" must be verified via file/snapshot rates before raising `cache-snapshot-memory-size`.

## 16. Lab: Designing Schema and Shards for Metrics

### Step 1. Create Database and Retention Policy

In InfluxDB 1.x:

~~~sql
CREATE DATABASE "metrics";
CREATE RETENTION POLICY "metrics_30d"
ON "metrics"
DURATION 30d
REPLICATION 1
SHARD DURATION 7d
DEFAULT;
~~~

### Step 2. Compare Schemas

Schema to avoid using a `request_id` tag:

~~~text
http_request,host=api01,request_id=9f2a... latency_ms=35.2
http_request,host=api01,request_id=8a7c... latency_ms=41.8
~~~

More appropriate schema for aggregate metrics:

~~~text
http_request,host=api01,method=GET,status_class=2xx latency_ms=35.2
http_request,host=api01,method=POST,status_class=5xx latency_ms=41.8
~~~

If per-request IDs are needed for troubleshooting individual requests, store them in a trace/log store; do not turn every request into a metric series.

### Step 3. Write Batches

Generate line protocol batches covering multiple hosts/measurements with bounded tag domains. Send in batches; InfluxDB docs commonly recommend 5,000–10,000 points/batch for many use cases, though you should benchmark by payload size, series count, and network.

### Step 4. Measure Cardinality and Shards

~~~sql
SHOW SERIES CARDINALITY ON "metrics";
SHOW MEASUREMENTS;
SHOW SHARDS;
~~~

Record initial outputs. In the lab database, test adding a unique per-event tag and observe cardinality growth; then remove that anti-pattern from production schemas.

### Step 5. Inspect Disk Layout

Run `influx_inspect report-disk -detailed` on the lab data directory and identify the measurement/shard using the most disk space. If the lab uses TSI, run `reporttsi` to break down cardinality by measurement.

### Step 6. Observe Compaction

Generate controlled write load and monitor:

- Cache and WAL growth/shrinkage.
- New TSM files appearing after snapshots.
- Files merged via compaction.
- CPU and disk write throughput during compaction.
- Query latency before, during, and after compaction.

### Step 7. Test Different Shard Durations

In a separate lab database, create two retention policies with different shard durations under the same retention. Ingest the same workload and compare shard count, common query windows, retention deletion granularity, and disk/file overhead.

### Completion Criteria

- Can explain tag cardinality and series count.
- Can distinguish TSM data files from TSI indexes.
- Can select shard duration based on retention and query ranges.
- Can describe snapshot, level, index, and full compaction.
- Can interpret key cache/compaction parameters.
- Know when TSI is needed and why existing shard conversion must be offline.

## 17. Self-Check Questions

1. **What does TSM store?** Series/field data sorted chronologically and compressed inside TSM files.
2. **Does TSI replace TSM?** No; TSI is an index, TSM is the data format.
3. **How do WAL and cache differ?** WAL provides durability/recovery; cache holds recent data in RAM for queries and snapshots.
4. **Why does high tag cardinality consume RAM?** Each new tag set can create new series/index entries.
5. **Are tags or fields indexed?** Measurements and tags are indexed; field values are not indexed.
6. **Why avoid putting `request_id` into a tag?** Nearly unique values per request make series count explode.
7. **How are shard groups partitioned?** By time intervals within a retention policy/bucket.
8. **What does retention enforcement delete?** Entire shard groups older than retention, not individual points.
9. **What are the benefits of long shard groups?** Lower shard overhead and potentially better compression/queries in some workloads.
10. **What are the benefits of short shard groups?** More granular retention drops and incremental backups.
11. **What does snapshot compaction do?** Flushes cache/WAL to TSM files.
12. **What does L1–L4 compaction do?** Merges TSM files by level, optimizing blocks and compression.
13. **What does index optimization compaction solve?** Reduces duplicated indexes and co-locates points per series across TSM files.
14. **When does full compaction typically run?** When a shard has been cold long enough or after deletes require tombstone cleanup.
15. **Does raising cache limits always improve writes?** No; if compaction/disk falls behind, it only delays cache saturation.
16. **How is TSI enabled in InfluxDB 1.x?** `index-version = "tsi1"` under `[data]`.
17. **Does changing `index-version` convert old shards automatically?** No; old shards require offline conversion via `influx_inspect buildtsi`.
18. **Why should exact cardinality not run continuously?** It can be resource-intensive on high-cardinality databases.

## 18. Pre-Production Checklist

- [ ] Identified InfluxDB 1.x vs. 2.x and exact version TSM configuration.
- [ ] Distinguished TSM data format from TSI/`inmem` indexes.
- [ ] Measurements do not encode multiple dimensions into measurement names.
- [ ] Tags hold only stable dimensions with controlled cardinality.
- [ ] Random/request/session IDs are not used as tags.
- [ ] Field keys maintain consistent data types.
- [ ] Tag keys and field keys do not collide within the same measurement.
- [ ] Baseline cardinality captured per database/measurement/tag.
- [ ] Shard-group duration chosen to fit retention and query windows.
- [ ] Accounted for retention deleting entire shard groups.
- [ ] Backfills planned with appropriate shard durations and time-range batching.
- [ ] Cache snapshot thresholds and cache maximums budgeted across total RAM of active shards.
- [ ] Compaction concurrency and throughput do not saturate CPU/disk.
- [ ] WAL, cache, TSM file count, compaction, and disk latency monitored.
- [ ] Understood that `DELETE`/tombstones wait for compaction to reclaim disk space.
- [ ] TSI conversion has verified backups, maintenance windows, and offline procedures.
- [ ] Benchmarked identical workloads before/after tuning.
- [ ] Did not change multiple parameters simultaneously without knowing individual impacts.

## 19. Official References

- [InfluxDB 1.x — Schema design and data layout](https://docs.influxdata.com/influxdb/v1/concepts/schema_and_data_layout/): tags/fields, cardinality, naming, and shard-group duration.
- [InfluxDB 1.x — Storage engine and TSM](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL, cache, TSM files, compression, and compaction stages.
- [InfluxDB 1.x — Configure InfluxDB OSS](https://docs.influxdata.com/influxdb/v1/administration/config/): cache, WAL, index, compaction, and query-related settings.
- [InfluxDB 1.x — TSI details](https://docs.influxdata.com/influxdb/v1/concepts/tsi-details/): TSI architecture, LogFile, IndexFile, and `buildtsi`.
- [InfluxDB 1.x — Upgrade to 1.11.x](https://docs.influxdata.com/influxdb/v1/administration/upgrading/): choosing `inmem`/TSI and index conversion procedure.
- [InfluxDB 1.x — InfluxQL cardinality commands](https://docs.influxdata.com/influxdb/v1/query_language/spec/): estimated/exact cardinality and costs.
- [InfluxDB 1.x — Influx Inspect](https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/): `report-disk`, `reporttsi`, `buildtsi`, and `verify`.
- [InfluxDB 1.x — Retention policy management](https://docs.influxdata.com/influxdb/v1/query_language/manage-database/): retention duration, replication, and shard duration.
- [InfluxDB OSS 2.x — Storage engine](https://docs.influxdata.com/influxdb/v2/reference/internals/storage-engine/): WAL/cache/TSM/TSI and write path.
- [InfluxDB OSS 2.x — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/): bucket shard groups, lifecycle, compaction, and retention deletion.

**Key takeaway:** Schema design governs series count and index work; shard-group duration governs chronological partitioning and retention drop granularity; compaction converts fresh writes into read-efficient layouts. Measure cardinality and file/shard layout first, and fix schema and shard strategies before tuning cache/concurrency/throughput. TSI eases index RAM pressure in InfluxDB 1.x, but does not eliminate the cost of high cardinality.
