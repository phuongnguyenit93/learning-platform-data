# Monitoring Object Storage, Parquet, Cache, and Catalog in InfluxDB 3

> **Chapter:** Operational Monitoring  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Monitoring the storage and metadata layers of InfluxDB 3: object storage, Parquet files, file cache, catalog, WAL, and compaction. This lesson distinguishes InfluxDB 3 Core from Enterprise, and the Parquet storage engine from the upgraded storage engine, while highlighting notable differences from 3.11, 3.12, and 3.12.3.

## 1. Why Monitor Storage and Metadata Separately?

In InfluxDB 3, time-series data and metadata do not reside solely in a single database directory. Data passes through the write buffer/WAL and is then organized into storage files; queries read files from cache or object storage. The catalog tracks databases, tables, schemas, and nodes. When using the Enterprise upgraded storage engine, snapshots, Gen0 files, run sets, checkpoints, and compaction indexes are also involved.

A server may still accept writes while historical queries run slowly if object storage responds sluggishly, Parquet files are too small/numerous, the cache continuously misses, or the compactor falls behind. A slow dashboard query is not necessarily caused by CPU; it may stem from catalog lookups, file listings, or numerous GET requests to the object store.

| Layer | Role | Signals to Observe |
| --- | --- | --- |
| Object storage | Stores durable data and catalog state | GET/PUT/LIST latency, errors, throttling, bytes, request rate |
| Parquet / storage files | Holds persisted or compacted data | File count, size, row count, time range, files per query |
| File cache | Keeps frequently accessed files in RAM | Hit/miss rate, cache budget, eviction, query cache errors |
| Catalog | Metadata for databases, tables, schemas, nodes, and cluster state | Node state, catalog sync, schema/table visibility, checkpoint/log health |
| WAL / snapshot / compaction | Buffers writes and organizes files in the background | WAL count/size, snapshot growth, Gen0 count, compaction lag |

Do not collapse these layers into a single "storage usage" metric. Growing bucket size may be normal, whereas rapid file count growth or catalog desynchronization signals an operational issue needing attention.

## 2. Identifying Version and Storage Engine Before Reading Metrics

InfluxDB 3 Core uses the Parquet storage engine. InfluxDB 3 Enterprise can run either the Parquet engine or the upgraded storage engine.

| Deployment | Storage Engine | Appropriate Monitoring Approach |
| --- | --- | --- |
| InfluxDB 3 Core | Parquet | system.parquet_files, information_schema, file cache, object store, and WAL |
| Enterprise cluster initialized on 3.10 or earlier, not upgraded | Parquet | Parquet files, cache, and object storage; do not assume system.pt_* tables exist |
| New Enterprise cluster from 3.11+ | Upgraded storage engine | system.pt_ingest_*, system.pt_compaction_*, system.pt_storage_* alongside cache/object store |
| Older Enterprise cluster upgraded | Upgraded engine or hybrid during migration | Read engine mode from catalog and monitor migration/hybrid state if still applicable |

Upgrading the binary to 3.11 does not automatically convert all existing Parquet clusters to the upgraded engine. New clusters default to the upgraded engine; existing clusters retain the engine recorded in the catalog until migrated with `--upgrade-pacha-tree`. Never choose monitoring tables based solely on the binary version.

Before every investigation, record the full version, Core/Enterprise edition, active storage engine, object store in use, node mode, and the database/table/time range under inspection.

## 3. Understanding the Data and Metadata Path

### 3.1. Core and Parquet Engine

~~~text
Write request
    |
    v
Validate + in-memory write buffer
    |
    v
WAL in object storage
    |
    v
Queryable recent-data buffer
    |
    v
Parquet persistence
    |
    v
Object storage (long-term files)
    |
    v
In-memory file cache
    |
    v
Query engine
~~~

In current documentation, the WAL flushes on a default 1-second interval; older data persists into Parquet on a default 10-minute cycle. Default intervals may vary by version/configuration. The WAL provides durability before data is organized into long-term files; the file cache accelerates queries and is not a durable copy of data.

### 3.2. Enterprise Upgraded Storage Engine

~~~text
Write buffer -> WAL -> Snapshot -> Gen0 files
                              |
                              v
                 Compaction / run sets / levels
                              |
                              v
              Published checkpoints and indexes
                              |
                              v
               Object storage + query file cache
~~~

The upgraded engine uses snapshots and Gen0 files before compaction produces higher-level files/run sets. Consequently, `system.pt_*` provides operational visibility that `system.parquet_files` cannot replace.

### 3.3. Catalog as the Metadata Store

The catalog tracks databases, tables, schemas, and nodes. It is persisted in object storage independently of processes/containers/hosts. When a node restarts, the catalog serves as the source of truth for node identity/state and cluster metadata.

Parquet/WAL data and the catalog serve separate roles. A bucket full of Parquet files does not guarantee a healthy catalog; a readable catalog does not guarantee fast queries if file storage, cache, or compaction has issues.

## 4. Object Storage: Checking Availability and Consistency

### 4.1. Supported Providers

InfluxDB 3 supports local filesystems via the file object store, Amazon S3 and S3-compatible APIs such as MinIO, Google Cloud Storage, and Azure Blob Storage. With cloud object stores, provider latency and request quotas become part of the query/write path.

### 4.2. Consistency Semantics Are Mandatory

InfluxDB 3 Core and Enterprise rely on the following object-store semantics, especially for the catalog:

1. **Strong read-after-write:** A GET immediately following a successful PUT must see the new object.
2. **Strong list-after-write:** A LIST immediately following a successful PUT must return the newly created key.
3. **Conditional PUT / PUT-if-not-exists:** Concurrent creations of the same key must be serialized; one request succeeds while others receive `AlreadyExists`.

Backends lacking these semantics can cause catalog split-brain, stale reads on node startup, or node-state warnings. Never evaluate an object store solely on file transfer speed; verify the consistency contract of the provider or S3-compatible implementation.

### 4.3. Object-Store Metrics to Monitor

| Metric | Meaning | Alert When |
| --- | --- | --- |
| GET latency p50/p95/p99 | Time to read Parquet/WAL/catalog | Rises alongside query latency or replica catch-up |
| PUT latency and errors | Writing WAL, Parquet, snapshots, catalog | Retries, timeouts, or 5xx rise |
| LIST latency | Listing objects during startup/metadata scans | Slow startups, prolonged catalog scans |
| Request count | GET/PUT/LIST volume | Grows abnormally relative to table/file count |
| 4xx/5xx and throttling | Permissions, quotas, or service errors | Retries, write/query errors rise |
| Bytes in/out | Data throughput | Network/region bandwidth saturated |
| Storage capacity/cost | Stored volume and cost | Grows faster than expected from ingest/retention |
| Connection utilization | Connection pool usage | Requests queue or pool stays saturated |

On AWS, use CloudWatch/S3 request metrics and server-side request logs per bucket policy. On GCS/Azure, use the corresponding bucket/container metrics and logs. Providers do not necessarily use identical metric names; map them into GET/PUT/LIST, latency, errors, throttling, and bytes groups.

### 4.4. Connection and Retry Configuration

| Option | Effect | Default in Current Docs |
| --- | --- | --- |
| --object-store-connection-limit | Connection limit to network-based object store | 16 |
| --object-store-request-timeout | Timeout per object-store request | 30s |
| --object-store-max-retries | Maximum retry attempts | Check effective config by version |
| --object-store-retry-timeout | Total allowed retry duration | Check effective config by version |
| --object-store-http2-only | Force HTTP/2 for network object stores | Disabled unless configured |

Do not raise the connection limit to solve every slowdown. If the provider is throttling, raising concurrency can worsen the problem. Correlate request latency, 429/5xx responses, connection pools, retries, and provider quotas before making changes.

S3 option example:

~~~bash
influxdb3 serve \
  --node-id=node0 \
  --object-store=s3 \
  --bucket=telemetry-archive \
  --aws-default-region=ap-southeast-1 \
  --object-store-connection-limit=32 \
  --object-store-request-timeout=30s
~~~

This illustrates options only, not a complete production configuration. Use IAM roles/credential mechanisms suited to your environment; never hardcode access keys in scripts or logs.

## 5. Monitoring Parquet Files in Core and the Parquet Engine

### 5.1. system.parquet_files

InfluxDB 3 Core and Parquet-engine deployments expose the `system.parquet_files` system table. This table provides file metadata, including `table_name`, `size_bytes`, and `row_count` in versions containing those columns.

Use the CLI to inspect files:

~~~bash
influxdb3 show system \
  --database telemetry \
  table parquet_files
~~~

Select only needed columns:

~~~bash
influxdb3 show system \
  --database telemetry \
  table \
  --select table_name,size_bytes,row_count \
  parquet_files
~~~

Sort by size and row count:

~~~bash
influxdb3 show system \
  --database telemetry \
  table \
  --order-by size_bytes,row_count \
  parquet_files
~~~

### 5.2. Aggregating Files by Table

In Core/Parquet engine, you can use SQL to find tables with many files or high storage usage:

~~~sql
SELECT
  table_name,
  COUNT(*) AS file_count,
  SUM(size_bytes) AS total_bytes,
  SUM(row_count) AS total_rows
FROM system.parquet_files
GROUP BY table_name
ORDER BY total_bytes DESC;
~~~

If a version lacks a queried column, inspect the schema before adjusting dashboards:

~~~sql
SELECT column_name, data_type, ordinal_position
FROM information_schema.columns
WHERE table_schema = 'system'
  AND table_name = 'parquet_files'
ORDER BY ordinal_position;
~~~

Do not hardcode all `system.parquet_files` columns across every release. Current CLI documentation illustrates `table_name`, `size_bytes`, and `row_count`; introspecting via `information_schema.columns` is safest across upgrades.

### 5.3. Interpreting File Metrics

- **File count:** many small files increase metadata overhead, planning cost, GET requests, and compaction work.
- **Total bytes:** reflects observed Parquet volume; compare against provider bucket size.
- **Rows per file:** files with few rows may signal fragmented ingest or lagging compaction.
- **Size distribution:** tiny files mixed with large ones can trigger query fan-out or cache pressure.
- **Time range:** determine whether files lie in the time windows commonly read by dashboards/queries.

File count rising after ingest is normal. Alert when file counts grow continuously without compaction draining the backlog, when queries must open excessive files, or when object-store GET rates spike abnormally.

### 5.4. Query File Limit in Core

InfluxDB 3 Core has `--query-file-limit`; the default in current documentation is `432`. With the default `--gen1-duration=10m`, this corresponds to roughly 72 hours of file windows in favorable cases, though actual coverage may be shorter depending on when data was ingested into each block.

Raising `query-file-limit` lets queries read more Parquet files, but can slow queries, increase RAM and object-store GET requests (documentation warns of up to two GETs per file), and raise the risk of process OOM.

Keep the default and narrow query time ranges where possible. Enterprise's Parquet engine includes compaction to reorganize files for long historical queries.

## 6. Enterprise Upgraded Engine: Monitoring WAL, Gen0, and Compaction

The `system.pt_*` tables are provided for the upgraded storage engine, default on new Enterprise clusters from 3.11+. Do not use them to assess clusters still running the Parquet engine.

### 6.1. WAL Files

`system.pt_ingest_wal` shows WAL files and shards:

| Column | Meaning |
| --- | --- |
| wal_file_id | WAL file ID |
| node_id, node_name | Ingest node owning the file |
| shard_start_time, shard_duration_seconds | Shard window |
| min_time, max_time | Timestamp range |
| row_count, size_bytes | Row count and size |
| is_merged | Whether the WAL file has been merged |

Example finding unmerged WAL files:

~~~sql
SELECT
  node_id,
  COUNT(*) AS unmerged_files,
  SUM(size_bytes) AS unmerged_bytes,
  SUM(row_count) AS unmerged_rows
FROM system.pt_ingest_wal
WHERE is_merged = false
GROUP BY node_id
ORDER BY unmerged_bytes DESC;
~~~

Continuously rising unmerged WAL files can indicate that the compaction/snapshot pipeline is trailing ingest. Cross-check compaction lag and deferred snapshots before raising flush concurrency.

### 6.2. Gen0 Files

`system.pt_ingest_files` exposes Gen0 metadata: `file_id`, `node_id`, `node_name`, `generation`, `min_time`, `max_time`, `row_count`, `size_bytes`, and `has_bloom_filter`.

~~~sql
SELECT
  node_id,
  generation,
  COUNT(*) AS file_count,
  SUM(size_bytes) AS total_bytes,
  SUM(row_count) AS total_rows
FROM system.pt_ingest_files
GROUP BY node_id, generation
ORDER BY node_id, generation;
~~~

Note as of v3.12.1: after a restart, `system.pt_ingest_files` lists files belonging to the node's latest snapshot manifest plus snapshots created since startup. It does not necessarily list every file from older manifests. Do not treat this table as a complete historical inventory after a restart.

### 6.3. Compaction State

| System Table | Contents | Warning Signs |
| --- | --- | --- |
| system.pt_compaction_active_jobs | Running jobs, plans, state, shard, and completed slice count | Stalled jobs, completed slices not advancing |
| system.pt_compaction_ingest_nodes | Compaction lag per ingest node | Rising `compaction_lag` or non-zero `deferred_snapshot_count` |
| system.pt_compaction_nodes | Status of compactor nodes | Nodes inactive or missing from cluster |
| system.pt_compaction_run_sets | Pending compaction work by time window/shard | Run set count rising steadily |
| system.pt_compaction_deferred_snapshots | Snapshots not yet compacted | Growing list; check `error_message` |
| system.pt_shards | Time-window shards and active state | Shards unexpectedly inactive |
| system.pt_compaction_files | Post-compaction file metadata | `level`, `size_bytes`, `row_count` |
| system.pt_storage_snapshots | Snapshots taken from WAL | Prolonged growth in `gen0_file_count`, `total_size_bytes` |
| system.pt_storage_checkpoints | Durable checkpoint metadata | `is_latest`, `window_count` |
| system.pt_storage_run_set_indexes | Run set index files | Abnormal `size_bytes`, `last_modified` |

Example checking ingest nodes with deferred snapshots:

~~~sql
SELECT node_id, compaction_lag, seen_lag, deferred_snapshot_count
FROM system.pt_compaction_ingest_nodes
WHERE deferred_snapshot_count > 0
ORDER BY compaction_lag DESC;
~~~

Example inspecting snapshot metadata:

~~~sql
SELECT gen0_file_count, total_size_bytes
FROM system.pt_storage_snapshots
ORDER BY total_size_bytes DESC
LIMIT 20;
~~~

When unsure of a system table's schema in your version, start with `SELECT * ... LIMIT 20` or introspect `information_schema.columns`. New tables may be added across release notes.

## 7. File Cache: Hit Rate, Budget, and Eviction

### 7.1. What Does the Cache Do?

The file cache holds frequently queried data files in memory, reducing object-store reads and query latency. The cache is not durable storage and does not replace the object store. A cache miss does not mean data is lost; queries simply read the file from the storage backend.

Distinguish:

- **File cache:** caches data files such as Parquet or upgraded-engine files.
- **Table index cache:** caches metadata/indexes for locating tables/columns.
- **Last-value cache (LVC):** accelerates queries retrieving latest values.
- **Distinct-value cache (DVC):** accelerates distinct/tag-value queries.

These caches have separate purposes and eviction policies; do not merge their hit rates or memory budgets into a single metric.

### 7.2. Monitoring Cache Hit/Miss

For the upgraded storage engine, Enterprise documentation provides reference thresholds:

| Metric | Healthy | Warning | Investigation |
| --- | ---: | ---: | --- |
| File cache hit rate | Above 80% | Below 60% | Check working set, cache size, and recency |
| Cache miss rate in cache_stats | Below ~40% | Above 40% | Check random-access queries or undersized cache |
| Rows read / rows returned | Below 100:1 | Above 1000:1 | Improve predicate selectivity, review query range |

`cache_stats` appears in Enterprise's query telemetry endpoint. When building dashboards, verify exact field names and endpoints for your running version; do not assume all Core/Enterprise builds emit identical telemetry payloads.

### 7.3. File Cache Options

| Option | Meaning |
| --- | --- |
| --file-cache-size | Total data cache budget |
| --file-cache-recency | Cache only files containing data within a recent time window |
| --file-cache-preload | How to preload recent files on non-compacting nodes |
| --file-cache-evict-after | Evict files unread for a given duration |
| --disable-file-cache | Disable data file caching |

Notable version differences:

- InfluxDB 3 Core Parquet engine: `--file-cache-size` defaults to 20% of RAM per current config reference; `--file-cache-recency` defaults to 5 hours.
- Enterprise Parquet engine: file cache also uses the Parquet cache budget; verify config for your installed release.
- Enterprise upgraded engine: from 3.12.3+, default `--file-cache-size` scales with node RAM (30–60%); previously it was 20%. During hybrid queries, the budget may be split 50/50 between the Parquet cache and the upgraded-engine file cache.
- From 3.11.6 onward, the upgraded engine enforces a hard cache limit; the budget accounts for both cached files and files currently open by queries.
- `--file-cache-recency` defaults to 3 days in the current upgraded-engine reference; `--file-cache-evict-after` defaults to 24 hours.
- `--file-cache-preload=recent` preloads recent files at startup and after each compaction checkpoint; `skip-startup` lets nodes serve queries sooner, though initial queries may read object storage more slowly. This preload option was introduced in 3.12.3.

### 7.4. Cache Budget Exhausted

When the hard cache budget is insufficient:

- Queries may fail with `file access cache budget exhausted`.
- Queries may fail with `file larger than the file access cache budget`.
- Flight/gRPC clients receive `RESOURCE_EXHAUSTED`.
- For HTTP CSV/JSON/JSONL, prior to 3.12.1 responses could return HTTP 200 and terminate prematurely; from 3.12.1, errors before the first row return HTTP 429, while errors after streaming starts can still end the response early.

This is a cache budget error, not proof of missing files in the object store. Cross-check file sizes, query concurrency, compaction backlog, and cache allocation.

### 7.5. Ingest Nodes and Query Nodes

Dedicated ingest nodes do not need a data file cache if they do not serve queries. Documentation recommends explicitly setting `--file-cache-size=0b` or `--disable-file-cache`; `--mode=ingest` does not automatically disable the cache.

Query nodes require a cache sized to their working set and query concurrency. Never grow the file cache without bound: in the upgraded engine, the file cache, execution memory pool, and replica buffer share RAM. If you increase the cache, evaluate reducing other pools or adding node RAM.

Example:

~~~bash
# Dedicated ingest node
influxdb3 serve \
  --mode=ingest \
  --file-cache-size=0b \
  --node-id=ingest-01 \
  --object-store=s3 \
  --bucket=telemetry-archive

# Query node example
influxdb3 serve \
  --mode=query \
  --file-cache-size=8GB \
  --file-cache-recency=24h \
  --node-id=query-01 \
  --object-store=s3 \
  --bucket=telemetry-archive
~~~

These are Enterprise cluster option examples; additional cluster/authentication/network flags are required per deployment.

## 8. Table Index, Last Value Cache, and Distinct Value Cache

InfluxDB 3 provides `system.last_caches` and `system.distinct_caches` system tables to inspect cache definitions/metadata. They are distinct from `system.parquet_files`.

Key options to know:

- `--table-index-cache-max-entries`: maximum entries in the table index cache; default 1000.
- `--table-index-cache-concurrency-limit`: concurrency limit for table index cache operations; default 8.
- `--last-cache-eviction-interval`: interval for evicting expired Last-N-Value entries; default 10 seconds.
- `--distinct-cache-eviction-interval`: interval for distinct-value cache eviction; default 10 seconds.
- `--last-value-cache-disable-from-history` and `--distinct-value-cache-disable-from-history`: control populating caches from historical data; WAL data can still populate caches.

When `last()` or distinct-value queries run slowly, inspect the corresponding cache, its definitions, freshness, and eviction before expanding the file cache. The file cache holds data files only; it does not create Last Value Caches or Distinct Value Caches.

~~~sql
SELECT * FROM system.last_caches LIMIT 20;

SELECT * FROM system.distinct_caches LIMIT 20;
~~~

Column names and queryability can vary by version; introspect schemas before embedding queries in long-lived dashboards.

## 9. Catalog and Schema: Checking Metadata Consistency

### 9.1. Schemas in the System Catalog

When running `SHOW TABLES`, results may include:

| table_schema | Contents |
| --- | --- |
| iox | User-created tables |
| system | Server system tables; some are ephemeral in-memory state |
| information_schema | Views describing schemas such as tables, columns, schemata, and DataFusion settings |

Example listing tables:

~~~sql
SHOW TABLES;
~~~

Example inspecting schemas:

~~~sql
SELECT table_schema, table_name, column_name, data_type, ordinal_position
FROM information_schema.columns
WHERE table_schema IN ('iox', 'system')
ORDER BY table_schema, table_name, ordinal_position;
~~~

`system.queries` reflects query history/ephemeral state; do not treat it as a catalog backup or long-term archive. Use `information_schema` to check which tables/columns the server currently recognizes.

### 9.2. Enterprise Node Catalog

In Enterprise, each server process registers its node in the catalog. You can check status via:

~~~bash
influxdb3 show nodes
~~~

Or query `_internal`:

~~~sql
SELECT node_id, mode, state, updated_at
FROM system.nodes
ORDER BY node_id;
~~~

Common states include `running`, `stopping`, `stopped`, and `removing`. Newly started nodes register in the catalog; gracefully stopping nodes may need to finish a final snapshot before entering `stopped`. Correlate states with service health, node mode, and restart timestamps.

### 9.3. Catalog Sync

Enterprise provides `--catalog-sync-interval`; the default in current config references is 1 second. If another node just changed state, allow one sync cycle before concluding metadata is out of sync. If states still diverge, inspect object-store consistency, catalog read/write errors, and node logs.

### 9.4. Why Is Table Count an Operational Metric?

Having multiple tables can help the query engine locate relevant files faster when each table holds focused sets of tags/fields. However, more tables also generate more object-storage PUTs on persistence, more files, and more compactor work. Track database/table counts, rate of new table creation, columns/table, Parquet/Gen0 files, object-store PUT rates, and compaction backlogs.

Do not create a separate table for every individual device if a single table with appropriate tags/dimensions serves the queries. InfluxDB 3 Enterprise currently notes 500 columns/table as a safe limit defined to maintain performance/stability; wide schemas exceeding this threshold can raise resource consumption and degrade performance.

## 10. Catalog Files and Backup/Upgrade Safety

The catalog is high-value operational metadata; never manually delete objects under the catalog prefix to "clean up".

In Core, the object store holds node state, catalog checkpoints/logs, WAL, snapshots, and Parquet files. Manual backups must preserve a consistent ordering; Core documentation recommends copying `snapshots`, `dbs`, `WAL`, `catalog`, and then `catalog checkpoint`. Core has no built-in backup/restore command in current guides.

In Enterprise:

- Clusters using the upgraded storage engine have built-in backup/restore via the `influxdb3` CLI, executed on a node with compaction.
- Clusters still on the Parquet engine must follow the manual object-storage backup procedure.
- Before upgrading to 3.12, back up the catalog. New catalog records in 3.12 cannot be read by 3.11.x; rolling back to 3.11.x requires restoring the catalog backup.

Backup monitoring should verify that snapshot/catalog/WAL/Parquet objects were copied completely and can be restored per procedure. A bucket copy without verified consistency is not yet a recoverable backup.

## 11. Metrics and Alert Thresholds for the Upgraded Storage Engine

Enterprise documentation provides reference thresholds for clusters running the upgraded storage engine:

| Metric | Healthy | Warning | Investigate |
| --- | ---: | ---: | --- |
| File cache hit rate | >80% | <60% | file-cache-size, recency, working set |
| Rows read / rows returned | <100:1 | >1000:1 | Predicates, time range, query shape |
| WAL file count | <50 | >100 | WAL flush concurrency, ingest/compaction |
| Gen0 file count | <100 | >200 | Compactor input budget, write rate, snapshot size |

These thresholds apply to the upgraded storage engine; do not apply them mechanically to Core's Parquet engine or Enterprise clusters still in Parquet mode. Establish baselines specific to your nodes, workloads, and retention.

Additionally, alert on rising object-store GET/PUT/LIST p95 latency or 5xx/throttling; `system.pt_compaction_ingest_nodes.deferred_snapshot_count > 0` sustained; rising `system.pt_compaction_deferred_snapshots`; continuously growing `system.pt_compaction_run_sets`; file cache budget errors; unexpected non-`running` node catalog states; and Parquet file count/size growing faster than expected from compaction and retention.

## 12. Sample Operational Queries

### 12.1. Inspecting Tables/Schemas

~~~sql
SHOW TABLES;

SELECT table_name, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'system'
ORDER BY table_name, ordinal_position;
~~~

### 12.2. Inspecting Parquet Inventory

~~~sql
SELECT
  table_name,
  COUNT(*) AS file_count,
  SUM(size_bytes) AS total_bytes,
  SUM(row_count) AS total_rows
FROM system.parquet_files
GROUP BY table_name
ORDER BY total_bytes DESC;
~~~

Use this query only on engines/versions exposing these columns; verify via `information_schema.columns` before deploying.

### 12.3. Inspecting Upgraded Engine WAL and Gen0

~~~sql
SELECT node_id, COUNT(*) AS unmerged_wal_files, SUM(size_bytes) AS unmerged_bytes
FROM system.pt_ingest_wal
WHERE is_merged = false
GROUP BY node_id
ORDER BY unmerged_bytes DESC;

SELECT generation, COUNT(*) AS file_count, SUM(size_bytes) AS total_bytes
FROM system.pt_ingest_files
GROUP BY generation
ORDER BY generation;
~~~

### 12.4. Inspecting Compaction Lag

~~~sql
SELECT node_id, compaction_lag, seen_lag, deferred_snapshot_count
FROM system.pt_compaction_ingest_nodes
ORDER BY compaction_lag DESC;

SELECT *
FROM system.pt_compaction_deferred_snapshots
LIMIT 20;
~~~

### 12.5. Inspecting Node and Catalog State

~~~sql
SELECT node_id, mode, state, updated_at
FROM system.nodes
ORDER BY node_id;
~~~

`system.nodes` applies to the Enterprise `_internal` database. Single-node Core lacks the same cluster node inventory; use process/health info and `information_schema` accordingly.

## 13. Symptom-Based Troubleshooting

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| Slow historical queries, rising GETs | Queries opening too many Parquet files | `system.parquet_files`, query range, file count, compaction |
| File count growing without shrinking | Slow compactor or many small tables/files | `pt_compaction_run_sets`, active jobs, deferred snapshots |
| Gen0 growing continuously | Ingest outpacing snapshot/compaction | `pt_ingest_wal`, snapshot size/duration, compactor budget |
| High cache misses | Undersized cache, narrow recency, or random data access | `cache_stats`, `file-cache-size`, recency, query patterns |
| Cache budget exhausted | Hard budget limit smaller than open/cached files | File size, query concurrency, compaction backlog, cache budget |
| Node sees stale schema/tables | Catalog sync or object-store consistency issue | `system.nodes`, catalog sync, GET/LIST/conditional PUT |
| Slow node startup | Slow catalog/log/checkpoint or object listing | Object-store LIST latency, catalog state, provider errors |
| Catalog split-brain/stale state | Backend violates strong consistency/conditional PUT | Object-store contract, request logs, node state |
| Rapidly rising storage costs | Increasing PUT/GETs, many tables, or small files | Table count, file count, bytes, request metrics, and retention |
| Query 429/RESOURCE_EXHAUSTED | Cache budget or resource admission limit reached | Read specific response/error, file cache, and query concurrency |
| Query node returns stale data | Lagging WAL replication/catch-up | Replication interval, replica concurrency/queue, object-store latency |

Never manually delete Parquet/WAL/catalog objects to reduce file counts. Use compaction, retention, backup/restore, and documented administrative commands.

## 14. Storage Incident Investigation Procedure

1. Record version, edition, engine mode, node mode, and object-store provider.
2. Identify the symptom: write, query, startup, cache, catalog, or compaction.
3. Check object-store GET/PUT/LIST latency, errors, throttling, and network path.
4. Check catalog/node state and `information_schema` to confirm visible metadata.
5. On the Parquet engine, inspect `system.parquet_files`, file count/size/rows, and `query-file-limit`.
6. On the upgraded engine, inspect WAL, Gen0, snapshots, run sets, deferred snapshots, and compactor state via `system.pt_*`.
7. Check cache hit/miss, budget errors, recency, and working set.
8. Correlate with ingest rate, query workload, table count, and deployment/upgrade timestamps.
9. Change only one parameter after pinpointing the bottleneck; record prior values and a rollback plan.
10. After the change, verify object requests, cache hit rate, file count, compaction lag, and query latency return to baseline.

## 15. Practice Lab: Observing Object Storage, Parquet, Cache, and Catalog

This lab uses InfluxDB 3 Core or Enterprise in a test environment, a dedicated object store, and a token with permission to read system data. Never delete objects or switch storage engines in production.

### Step 1 — Identify the Engine

Record server version, edition, object store, and engine mode. On Enterprise, determine whether it is a new cluster on the upgraded engine or an older Parquet cluster not yet upgraded.

### Step 2 — Generate Test Data

Write telemetry into a database/table over several intervals. Generate enough data to produce multiple Parquet or Gen0 files; avoid creating thousands of unnecessary tables.

### Step 3 — Inspect Catalog/Schema

Run `SHOW TABLES` and query `information_schema.tables` and `information_schema.columns`. Record table count, column count, schema changes, and node state on Enterprise.

### Step 4 — Inspect Parquet Files

On Core/Parquet engine, run `influxdb3 show system --database telemetry table parquet_files`; summarize file count, size, and rows per table. Cross-check with object-store bucket size/request metrics.

### Step 5 — Inspect Upgraded Storage Tables

On the Enterprise upgraded engine, query `system.pt_ingest_wal`, `system.pt_ingest_files`, `system.pt_storage_snapshots`, `system.pt_compaction_run_sets`, and `system.pt_compaction_ingest_nodes`. Record unmerged WAL counts, Gen0 counts, snapshot sizes, and compaction lag.

### Step 6 — Measure File Cache

Run repeated queries over the same time range to warm a cache working set. Measure cache hit/miss via the query telemetry endpoint if supported by your version. Adjust `file-cache-recency` in the lab and compare; do not alter cache budgets before recording a baseline.

### Step 7 — Induce Cache Pressure

Run multiple queries opening large files in the lab to observe cache budget behavior. Record error responses if the budget is exceeded; verify how query concurrency and compaction backlog affect budget pressure.

### Step 8 — Inspect Object Storage

Monitor GET/PUT/LIST, latency, retries, and error metrics on the provider. In a simulated test environment, introduce controlled RTT or throttling to observe query/compaction behavior; never do this on live production systems.

### Step 9 — Inspect Catalog Lifecycle

On Enterprise, run `influxdb3 show nodes` and query `system.nodes`; observe state transitions during a graceful restart of a lab node. Never delete nodes or catalog entries without understanding their lifecycle.

### Step 10 — Report

Compile a before/after table covering version/engine, object-store latency/errors, Parquet/Gen0 file count/size, cache hit/miss, catalog/node state, compaction lag, and query latency. Propose one data-backed tuning change along with its rollback plan.

## 16. Production Operations Checklist

- [ ] Accurately identified Core/Enterprise, version, and active storage engine.
- [ ] Object store satisfies strong read-after-write, list-after-write, and conditional PUT.
- [ ] Monitoring GET/PUT/LIST latency, request rates, errors, throttling, bytes, and provider quotas.
- [ ] Monitoring object-store connection pools, request timeouts, and retries.
- [ ] Maintaining Parquet file count/size/row count inventory per database/table.
- [ ] `query-file-limit` and query time ranges aligned with actual file counts.
- [ ] Monitoring cache hit/miss, budget errors, recency, and evictions.
- [ ] File cache disabled on dedicated ingest nodes that do not serve queries.
- [ ] Cache budget provides headroom for concurrent queries and open files.
- [ ] Enterprise upgraded engine monitors WAL, Gen0, snapshots, checkpoints, and run sets via `system.pt_*`.
- [ ] Alerts configured for compaction lag and deferred snapshots.
- [ ] Catalog/tables/schemas verified via `SHOW TABLES` and `information_schema`.
- [ ] Enterprise monitors node states and catalog sync.
- [ ] Avoided using `system.pt_*` to monitor clusters still on the Parquet engine.
- [ ] Verified the `system.pt_ingest_files` version caveat from 3.12.1 onward.
- [ ] Catalog backed up prior to major upgrades; restore procedure verified for the exact engine.
- [ ] No manual deletion of Parquet/WAL/catalog objects.
- [ ] Dashboards and owners assigned for object store, cache, file growth, compaction, and catalog alerts.

## 17. Official References for Verification

1. [InfluxDB 3 Core — Configure object storage](https://docs.influxdata.com/influxdb3/core/object-storage/): object-store providers and consistency semantics.
2. [InfluxDB 3 Enterprise — Configure object storage](https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/): object storage providers and catalog consistency.
3. [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/): `system.parquet_files`, `system.queries`, and `information_schema`.
4. [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/): system tables, WAL, Gen0, compaction, snapshots, and checkpoints.
5. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): object-store, `query-file-limit`, cache, and connection settings.
6. [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/): file cache, WAL, snapshots, Gen0, replication, and compactor.
7. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/): cache hit-rate, rows-read ratio, WAL/Gen0 thresholds, and storage troubleshooting.
8. [InfluxDB 3 Enterprise — Storage engine internals](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/): WAL, Parquet persistence, in-memory cache, and upgraded-engine compaction.
9. [InfluxDB 3 Enterprise — Manage node lifecycle](https://docs.influxdata.com/influxdb3/enterprise/admin/node-lifecycle/): catalog node state and lifecycle.
10. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): object layout and backup order.
11. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): backups for Parquet engine or upgraded engine.
12. [InfluxDB 3 Enterprise — Manage databases](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/): table count, columns, and operational impact.

**Remember:** Object storage holds data and catalog state; Parquet file inventory shows how data is organized; the file cache governs how often queries fall back to storage; and the catalog determines whether nodes/databases/tables/schemas are seen consistently. Core and Enterprise have different tables and engines. Always identify the exact engine/version, use system tables and provider metrics to pinpoint bottlenecks, and only then tune cache, compaction, or connection settings.
