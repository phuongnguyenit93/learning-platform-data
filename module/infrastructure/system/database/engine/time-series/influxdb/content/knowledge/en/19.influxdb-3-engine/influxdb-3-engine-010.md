# Compaction, Indexes, and Historical Queries in Enterprise by Version

> **Chapter:** InfluxDB 3 Engine. **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`. This lesson focuses on InfluxDB 3 Enterprise: compaction organizes data across generations, indexes help queries skip irrelevant files, and the query engine reads historical data from object storage/caches. The most important point is identifying which storage engine the cluster is actually running. Enterprise has two storage paths to distinguish: the legacy Parquet engine and the upgraded storage engine using `.pt` files. They differ in compaction lifecycle, indexes, cleanup, system tables, and monitoring.

**Documentation baseline:** content cross-referenced against current InfluxDB 3 Enterprise documentation, where release notes already cover 3.12.3. Features and option names can vary across minor/patch releases; in operations, verify `influxdb3 --version`, the storage mode recorded in the catalog, and effective node configurations.

## 1. Objectives and Scope

A time-series cluster may ingest data continuously while still serving queries spanning months or years. If every query had to open every file in object storage, read costs and response times would climb sharply. InfluxDB 3 Enterprise solves this by:

- Writing recent data to the WAL and queryable data region.
- Periodically grouping, sorting, compressing, and organizing files through compaction.
- Building indexes to determine which files or run sets may contain requested data.
- Retaining hot files in cache to reduce object storage reads.
- Exposing `system.*` tables, metrics, and query telemetry to observe compaction/indexes/queries.

After this lesson, learners can:

1. Identify the Parquet engine vs. upgraded storage engine by version and cluster state.
2. Describe the lifecycle of Gen1, Gen2+, and file indexes in the Parquet engine.
3. Distinguish custom file indexes from the upgraded storage engine's run-set indexes.
4. Explain compaction across generations, time windows, run sets, and the goal of each tier.
5. Query historical data and understand how time predicates, file indexes, caches, and retention impact queries.
6. Inspect file/compaction status using the right system tables for each engine.
7. Understand Gen1 cleanup, hybrid queries during migration, and compatibility risks when upgrading.
8. Diagnose compaction backlogs, cache pressure, oversized indexes, and slow historical queries.

**Scope:** this lesson covers InfluxDB 3 Enterprise. InfluxDB 3 Core uses the Parquet engine and has an approximately 72-hour query time range limit; do not mechanically apply that Core limit to Enterprise. Enterprise docs describe querying by time bounds without stating the same fixed 72-hour limit. Actual query capability still depends on retention, remaining data, resources, object storage, caches, and cluster configuration.

## 2. Why Do Compaction and Indexes Matter for Historical Data?

### 2.1. From Many Small Writes to Organized Files

Telegraf, applications, or devices can write points continuously. Small write bursts produce many files and fragmented time slices. Left as-is:

- A one-day query might have to open too many small files.
- Querying one sensor might read files containing other sensors.
- File metadata and indexes grow, consuming memory on startup and planning.
- Object storage incurs many small requests.
- Backfills or late-arriving writes can create files overlapping already stored data.

Compaction merges input files into larger files, sorting and reorganizing data. Indexes store the information needed for the engine to know which files may contain queried values. Compaction and indexes are thus directly linked: compaction builds better-structured storage units, while indexes help queries find and skip those units.

### 2.2. Compaction Is Not Retention

These mechanisms serve different goals:

| Mechanism | Goal | Outcome |
| --- | --- | --- |
| Compaction | Organize, merge, sort, and optimize files | Data moves to another generation/run set; file counts and read patterns change |
| Indexing | Help determine which files may contain matching data | Queries can skip irrelevant files |
| Retention | Stop serving and remove expired data | Data past retention is no longer returned |
| Cleanup | Reclaim old/orphaned files verified safe to delete | Reduces object storage usage |

Do not use cleanup to replace retention, compaction to replace backups, or delete files manually merely because a newer compacted generation has appeared.

### 2.3. Two Engines, Two Internal Models

InfluxDB 3 Enterprise currently has two storage engines:

1. **Legacy Parquet engine:** write bursts persist into Parquet Gen1, after which the compactor produces higher generations. File indexes attach to compacted generations.
2. **Upgraded storage engine:** writes go to WAL, producing snapshots and Gen0, after which compaction organizes data into `.pt` run sets/files; this engine has its own run-set indexes and file cache.

Both engines share the same database/table/time-series model and SQL/InfluxQL query languages, yet filenames, generations, system tables, compaction options, and index lifecycles differ.

## 3. Identifying the Storage Engine by Version

### 3.1. Default Rule Starting in InfluxDB 3.11

| Cluster | Storage engine |
| --- | --- |
| New cluster created on Enterprise 3.11+ | Upgraded storage engine by default |
| Cluster started on 3.10 or earlier, not migrated | Continues using the legacy Parquet engine |
| Legacy cluster migrated via `--upgrade-pacha-tree` | Upgraded storage engine; hybrid queries run during transition |
| InfluxDB 3 Core | Parquet engine; does not include Enterprise's upgraded storage engine |

Upgrading the binary to 3.11+ does not automatically convert an existing Parquet cluster. Storage mode is recorded in the catalog; the recorded mode dictates the engine at startup.

### 3.2. Confirm Version Before Reading Configs

Run on a node:

~~~bash
influxdb3 --version
~~~

Record each node's version, not only the node receiving queries. Across a cluster, nodes must be upgraded following compatible procedures. Some options appear in `--help-all` yet apply only to the Parquet engine; others apply only to the upgraded engine.

### 3.3. Recognizing Which Engine Owns an Option

Configuration documentation classifies clearly:

- `compaction-*` and `gen1-*` options belong to the Parquet engine, intended for clusters started on 3.10 or earlier that have not run a storage engine upgrade.
- New snapshot, Gen0, file cache, compactor, and run-set level options belong to the upgraded storage engine.
- Shared options may have been renamed in 3.11; the old `pt-` prefix was dropped from new option names.

Do not copy compactor configurations verbatim from another cluster without confirming engine and version. The server may ignore inapplicable options and log startup warnings.

## 4. Legacy Parquet Engine: From Gen1 to Compacted Generations

### 4.1. Gen1 Is Newly Persisted Data

In the Parquet engine, data is initially persisted into Parquet files called **Gen1**. `--gen1-duration` controls the time interval Gen1 files are organized into; current documentation supports `1m`, `5m`, and `10m`, defaulting to `10m`.

Gen1 is the uncompacted layer before the compactor merges it into higher generations. Queries can still read Gen1 data, yet Gen1 lacks the file indexes present on compacted generations. Consequently, a historical query touching many Gen1 files can incur more file opens/reads.

### 4.2. Gen2 and Subsequent Generations

The compactor reads input files, sorts/merges them, and writes higher generations. Per file index docs:

- Gen1: uncompacted, no file index.
- Gen2 onward: compacted and indexed.

Indexes let the query engine locate files that may contain values matching `time` and indexed columns. If a predicate cannot match a file, the engine can skip that file.

### 4.3. Compaction Tiers in the Parquet Engine

The Parquet engine uses generation levels to group data across progressively wider time windows. Common options include:

| Option | Meaning |
| --- | --- |
| `--gen1-duration` | Gen1 file window duration; supports `1m`, `5m`, `10m` |
| `--compaction-gen2-duration` | Duration of first compaction level (Gen2); defaults to `20m` and should not be smaller than Gen1 duration |
| `--compaction-multipliers` | Multipliers defining widths of subsequent compaction tiers |
| `--compaction-check-interval` | Interval for checking compaction work; defaults to `10s` |
| `--compaction-cleanup-wait` | Wait period before deleting files marked for deletion during compaction; defaults to `1h` |

`--compaction-multipliers` defaults to `3,4,6,5` in current config docs. This is a Parquet-engine-specific setting; do not assume these values reflect the upgraded storage engine's policy.

### 4.4. Compaction Does Not Automatically Delete Gen1

In the legacy Parquet engine, compaction may merge Gen1 data into higher generations while leaving Gen1 files in object storage. Those files continue occupying space until Gen1 cleanup runs.

This behavior is intentional so cleanup deletes only files verified safe. `--compaction-cleanup-wait` does not trigger Gen1 cleanup; restarting nodes also does not automatically delete old Gen1 files.

## 5. File Indexes of the Parquet Engine

### 5.1. What Does the Index Do?

File indexes help the query engine quickly locate physical files that may hold queried data. It is neither InfluxDB 1.x's TSI index nor a per-field-value B-tree index from an RDBMS.

By default, the Parquet engine indexes by InfluxDB 3's primary key: the `time` column and tag columns. When a query filters on those columns, the engine can use index metadata to skip files unable to contain matching values.

### 5.2. Custom File Indexes

If a schema has many tags while applications filter along only a few dimensions, a custom index can be defined at the database or table level. File indexes support string columns, including both tags and fields.

For example, table `wind_data` has columns `country`, `state_province`, `county`, `city`, and `postal_code`, yet dashboards mainly filter on `country` and `city`. Create a custom file index:

~~~bash
influxdb3 create file_index \
  --database example-db \
  --table wind_data \
  country,city
~~~

This example uses the CLI and appropriate environment token/permissions. Choose columns based on actual query predicates, not every column just because it can be indexed.

Delete a custom index to return to the default strategy:

~~~bash
influxdb3 delete file_index \
  --database example-db \
  --table wind_data
~~~

### 5.3. Trade-Offs of Indexing Many Columns

Indexing additional columns can accelerate selective queries, especially single-series queries or narrow tag subsets. However, indexes carry costs:

- Compaction must build and write extra index metadata.
- Larger indexes require more object storage space and memory when loaded.
- Startup/query nodes may spend extra time reading indexes.
- Indexing rarely filtered columns adds cost without improving queries.

A sound strategy keeps `time` and tag/string columns that actually appear in filter workloads. Compare query telemetry before and after altering index strategies.

### 5.4. Unindexed Generations and Unindexed Predicates

Gen1 lacks file indexes, so queries may need to inspect more Gen1 files. For Gen2+:

- Predicates on indexed columns can prune irrelevant files.
- Predicates on columns absent from the file index may scan more files.
- A table can hold generations indexed under different column sets after a custom index changes.

Recent releases track which columns were indexed per generation. If a query filters on a column present only in some generations' indexes, the engine must scan the remaining generations rather than skipping them. This preserves result completeness; do not interpret missing index coverage as proof data does not exist.

### 5.5. Skipping File Indexes When Indexes Grow Too Large

The Parquet engine provides `--compacted-data-skip-file-index`. When enabled, nodes load compacted data without materializing file indexes in RAM. Queries remain correct, but cannot prune down to files via index and must scan all files within the matching time range; generation/time pruning still applies.

This is a fallback to shrink memory footprint when huge indexes prevent nodes from booting, accepting slower queries in trade. Do not enable it just to fix a slow query without measuring RAM and file access first.

From 3.11.5, ingest-only nodes automatically skip loading indexes since they do not perform query pruning. From 3.12.1, only nodes with query mode load Parquet engine file indexes; ingest/compact nodes skip loading query indexes and log `compacted-data file index not loaded`.

## 6. Historical Queries on the Parquet Engine

### 6.1. Reading Historical Data via Time Predicates

Enterprise supports SQL/InfluxQL queries with relative or absolute time bounds. Example querying historical data for one day:

~~~sql
SELECT
  time,
  host,
  usage_user,
  usage_system
FROM cpu
WHERE
  time >= '2025-04-01T00:00:00Z'
  AND time < '2025-04-02T00:00:00Z'
  AND host = 'api-01'
ORDER BY time;
~~~

Time predicates select the right window/shard and reduce candidate files. Tag predicates like `host='api-01'` can leverage file indexes if the column is indexed. Always include clear time bounds in historical queries; do not scan an entire table when only one day is needed.

### 6.2. Enterprise vs. Core's 72-Hour Query Limit

InfluxDB 3 Core docs state a roughly 72-hour query time range limit applying to both recent and historical data. Enterprise query docs describe absolute/relative time bounds without publishing the same fixed limit.

Therefore:

- Do not use Core's 72-hour rule to conclude Enterprise cannot query older data.
- Nor should you treat that as a promise that multi-year queries are always fast or unconstrained by resources.
- On Enterprise, query capability depends on data remaining in retention, indexes, object storage, cache, concurrency, and query node resources.

### 6.3. Queries Traverse Gen1 and Compacted Generations

On the Parquet engine, a query may read:

1. Recent data in the WAL/queryable buffer.
2. Uncompacted Gen1 files.
3. Compacted generations (Gen2 and higher).

For compacted data, file indexes help skip irrelevant files. For Gen1, lacking file indexes means reads can take more I/O. Once the compactor merges Gen1 into higher generations, queries read compacted generations; old Gen1 files may linger in object storage until cleanup.

### 6.4. Caches and Cold Historical Data

The Parquet engine includes an in-memory file cache to cut object storage reads. `--file-cache-recency` sets the data age window eligible for caching when queried; current documented default is `3d`.

If workloads regularly query 30-day-old data, a 3-day cache recency will not keep those historical files cached under the same policy as recent data. Weigh workload and memory before increasing recency. Cache does not replace indexes: indexes select files; cache lowers the cost of reading selected files.

### 6.5. Queries When File Indexes Are Skipped

If `--compacted-data-skip-file-index` is enabled, time ranges still bound generations/files by time, yet queries cannot use file indexes to prune by indexed columns. A single-host query might therefore read many files even when returning only a few rows.

If enabled so a node can boot, re-measure latency and object-store bytes read for key historical queries. Consider adding RAM or tuning custom indexes rather than accepting full scans as normal operations.

## 7. Gen1 Cleanup on the Legacy Parquet Engine

### 7.1. When Is Cleanup Needed?

Gen1 cleanup applies to Enterprise clusters running the legacy Parquet engine. Compaction does not automatically delete Gen1 Parquet files after merging their data into higher generations. Gen1 files continue consuming object storage until the cleanup endpoint removes them.

The Gen1 cleanup endpoint is available from InfluxDB 3 Enterprise 3.9.0. Clusters already running the upgraded storage engine do not need this procedure.

### 7.2. Cleanup Deletes Only Safely Compacted Files

Cleanup reads each ingest node's snapshots to identify Gen1 files merged by the compactor into later generations. It retains:

- Gen1 files not yet compacted by the compactor.
- Files belonging to the latest snapshot processed by the compactor and newer snapshots.
- Snapshots persisted more recently than `min_age`.

Queries read from compacted generations, so deleting eligible Gen1 files reclaims capacity without altering query results. Do not manually delete Gen1 files or snapshots in object storage; only the endpoint holds the metadata required to identify safe files.

### 7.3. Calling the Endpoint and Interpreting Responses

Send POST to each ingest node:

~~~bash
curl --request POST \
  "http://INGEST_NODE:8181/api/v3/configure/gen1_cleanup?min_age=24h" \
  --header "Authorization: Bearer ADMIN_TOKEN"
~~~

Parameters:

| Parameter | Default | Meaning |
| --- | --- | --- |
| `min_age` | `24h` | Skip snapshots persisted more recently than this duration; not retention |
| `batch_size` | `500` | Maximum snapshots processed per request |
| `concurrency` | `10` | Maximum concurrent file deletion operations |

A `202 Accepted` response only confirms cleanup started or is running; it does not confirm completion. Monitor logs for `Gen1 cleanup finished` or `Gen1 cleanup: no eligible files found`. With large backlogs, invoke again after the previous run finishes; this can be scheduled periodically.

### 7.4. Inspecting Gen1 and Compacted Generations

On the Parquet engine:

- `system.parquet_files` lists Gen1 files tracked by the node, including compacted files awaiting cleanup.
- `system.compacted_data` lists compacted files/generations; queries on this table must filter by `table_name`.

Example viewing file counts and sizes by generation:

~~~sql
SELECT
  generation_level,
  COUNT(*) AS files,
  SUM(parquet_size_bytes) AS total_bytes,
  SUM(parquet_row_count) AS total_rows
FROM system.compacted_data
WHERE table_name = 'cpu'
GROUP BY generation_level
ORDER BY generation_level;
~~~

Run inside the database containing the target table. Do not use `system.parquet_files` to count total compacted files; that table describes Gen1 only.

## 8. Upgraded Storage Engine from Enterprise 3.11+

### 8.1. `.pt` Files and Column Families

The upgraded storage engine stores data in `.pt` columnar files optimized for time-series workloads. Data within files is ordered by:

1. Column family key.
2. Series key.
3. Timestamp.

This ordering aids selective series/time queries and compaction. Data types use tailored codecs: timestamps use delta-delta/RLE, floats use Gorilla, low-cardinality strings use dictionary encoding, and other types use corresponding codecs.

Column families group related fields so queries read only needed field groups. Example line protocol:

~~~text
metrics,host=sA cpu::usage_user=55.2,cpu::usage_sys=12.1,cpu::usage_idle=32.7 1000000000
metrics,host=sA mem::free=2048i,mem::used=6144i,mem::cached=1024i 1000000000
metrics,host=sA disk::read_bytes=50000i,disk::write_bytes=32000i 1000000000
~~~

This example creates three column families: `cpu`, `mem`, and `disk`. A query fetching only `mem::free` can read family `mem` while skipping `cpu` and `disk` blocks.

### 8.2. Path from WAL to Gen0

In the upgraded engine, new data flows through these steps:

1. Ingest nodes validate points and write to the write buffer.
2. The write buffer flushes to the WAL periodically.
3. Snapshots bundle WAL entries and merge into Gen0 files.
4. The compactor moves Gen0 into run sets and performs compaction.
5. Checkpoints publish durable state so query nodes know which files belong to readable data.

WAL and snapshots ensure recoverability/readability of recent data; compaction organizes data into more optimal run sets. Do not equate Gen0 with the Parquet engine's Gen1: these are two terms from two different storage engines.

### 8.3. Time-Disjoint Two-Level Compaction

From 3.11, the upgraded engine uses time-disjoint two-level compaction as the default layout for new clusters and new windows/shards:

- Newly ingested data enters the hot-tail L1 run set.
- Multiple L1 compaction jobs can run concurrently on the leading edge or actively written time regions.
- Under heavy load, L1 run sets may temporarily overlap in time range; this is a designed state so queries stay safe.
- The compactor runs high-priority background jobs to reorganize L1 back to a disjoint layout.

Clusters started on 3.10 or earlier and un-upgraded retain the legacy four-level L1-L4 layout, where compaction centered on a single hot tail and leading-edge writes could wait behind sequential compaction turns. Existing checkpoints preserve their recorded layout until upgraded.

L1-L4 tuning option names still exist and apply in both layouts, yet work organization differs. Do not infer from the presence of L1-L4 options that every cluster runs the legacy four-level layout.

### 8.4. Distributed Compaction from 3.12

InfluxDB 3 Enterprise 3.12 adds distributed compaction in beta for the upgraded storage engine. Default `--compactor-dispatch-target=local`: the node holding the compactor lease executes jobs. Choices include:

| Value | Behavior |
| --- | --- |
| `local` | Only the primary/lease holder runs compaction |
| `remote` | Only other `compact` nodes run compaction |
| `all` | Both primary and other `compact` nodes accept jobs |

To accept dispatched jobs, `compact` nodes must advertise their internode address via `--internode-bind-addr` (and `--conn-info` if needed). Set the same `--compactor-dispatch-target` across all compact nodes. Use equivalently sized nodes; the primary plans jobs using the smallest worker budget.

Distributed compaction is beta in 3.12 and applies only to the upgraded engine. Upgrading to 3.12 does not auto-enable distribution; the default remains `local`.

## 9. Indexes and Historical Queries in the Upgraded Engine

### 9.1. Do Not Confuse Parquet File Indexes with Run-Set Indexes

The legacy Parquet engine uses file indexes tied to compacted generations; custom indexes can be configured on string columns and an option exists to skip file indexes when RAM is tight.

The upgraded engine has its own run-set structure and run-set indexes. `.pt` data is ordered by column family, series key, and timestamp; the query path uses run-set metadata/indexes alongside time windows to determine read scope. This is not the same Gen1/Gen2 lifecycle as the Parquet engine.

Therefore, once a cluster is upgraded:

- Do not use Parquet Gen1/Gen2 terminology to describe `.pt` files.
- Do not treat `system.compacted_data` or `system.parquet_files` as primary monitoring tables for run sets.
- Use `system.pt_*` tables and query telemetry to observe the new engine.
- Do not assume legacy Parquet custom file indexes behave identically for run-set indexes.

### 9.2. Querying Historical Data

Historical queries still use SQL/InfluxQL and time predicates:

~~~sql
SELECT
  time,
  host,
  "cpu::usage_user",
  "cpu::usage_system"
FROM metrics
WHERE
  time >= '2025-01-01T00:00:00Z'
  AND time < '2025-02-01T00:00:00Z'
  AND host = 'server-17'
ORDER BY time;
~~~

The storage engine determines how files are located and read; the query language and data model remain familiar. Queries with clear time bounds narrow the time windows/run sets to read. Selective tag/series predicates leverage series-key ordering and engine indexes.

### 9.3. Hybrid Queries During Migration

When a legacy Parquet cluster runs a storage engine upgrade, the system enters hybrid mode:

1. Detects existing Parquet data.
2. Sends Parquet files through the conversion pipeline to `.pt`.
3. Compaction integrates converted files into the new storage.
4. Queries merge results from both legacy Parquet and upgraded storage during transition.

If the same series key and timestamp have entries on both sides, upgraded data takes precedence. Queries keep running throughout migration; this is not a reason to manually delete source Parquet files.

Every ingest node in the upgrade roster must finish migration. Retired ingest nodes still listed in the roster can leave the cluster stuck in `upgrading`; follow the removal procedure before starting.

### 9.4. Exporting Historical Data

On the upgraded engine, compacted data can be exported to Parquet for external analysis tools:

~~~bash
influxdb3 export databases
influxdb3 export tables --database mydb
influxdb3 export windows --database mydb --table cpu
influxdb3 export data \
  --database mydb \
  --table cpu \
  --window 2026-01-15,2026-01-16 \
  --output-dir ./export_output
~~~

Export currently supports only compacted data; uncompacted data is absent from the current export path. This differs from queries, which read both recent data from WAL/snapshot buffers and compacted data.

## 10. Upgrading from Parquet to the Upgraded Storage Engine

### 10.1. When Is Migration Needed?

New clusters on Enterprise 3.11+ use the upgraded engine by default. Clusters started on 3.10 or earlier continue on Parquet until operators explicitly run a storage engine upgrade.

Documentation highlights workloads that can benefit:

- High cardinality or wide-schema tables.
- Frequent backfills across multiple time ranges.
- Selective single-series queries requiring low latency.
- Sparse schemas with frequent dynamic column additions.
- Environments needing tighter resource bounds on compaction/persistence.

Migration changes the storage format and how compaction operates. Do not treat this like flipping an ordinary cache setting.

### 10.2. Pre-Migration Preparation

Before running in production:

1. Confirm versions of all nodes and the current engine.
2. Back up the catalog and required metadata; for a 3.12 upgrade, back up all catalog snapshots/logs before committing the new feature level.
3. Check object storage, free capacity, network, and access permissions.
4. Identify retired ingest nodes; remove them from the roster only after the compactor has absorbed their Parquet files.
5. Test migration in staging with comparable data and topology.
6. Use the latest patch release in the 3.11.x or 3.12.x line per current guidance.
7. Clear old Parquet-engine thread overrides before migrating. On the upgraded engine, leave `--num-io-threads` and `--num-datafusion-threads` unset so each runtime uses licensed cores; if explicitly set, set both to the licensed core count.

From 3.11.8 and 3.12.2, migration handles ingest nodes removed from the roster after their Parquet files are converted or absorbed more cleanly. Earlier builds could remain in `upgrading` state if removed nodes lingered in the roster.

### 10.3. Starting the Storage Engine Upgrade

For clusters started on 3.10 or earlier, pass the flag when starting `influxdb3 serve`:

~~~bash
influxdb3 serve \
  --node-id host01 \
  --cluster-id cluster01 \
  --object-store file \
  --data-dir ~/.influxdb3 \
  --upgrade-pacha-tree
~~~

It can also be enabled via environment variable `INFLUXDB3_UPGRADE_PACHA_TREE=true`. The older `--use-pacha-tree` flag and old environment variable remain accepted on some releases but are deprecated; use the new names per current docs.

### 10.4. Hybrid Mode and Verifying Completion

Once migration starts, the cluster transitions through hybrid mode: queries merge data from the Parquet engine and upgraded storage. Once files finish converting, the engine automatically switches to upgraded mode. Every ingest node in the roster must report completion.

Monitor:

- `system.upgrade_parquet_node`: per-node migration status.
- `system.upgrade_parquet`: per-file progress.
- `status`, `last_progress_at`, `stalled_since`, `restarts`, and conversion/import columns if supported by the release.

From 3.11.5, `stalled=true` on a compactor row signals migration is not progressing. From 3.11.8 and 3.12.2, a Parquet file failing all conversion attempts marks the ingest row with `status='failed'` and `last_message` showing the file/error; follow the official retry procedure.

### 10.5. Do Not Treat Downgrade as a Full Data Rollback

`influxdb3 downgrade-to-parquet` can switch the catalog back to Parquet mode, yet the command deletes all `.pt` files, including data written after upgrading. Only data that existed prior to migration in original Parquet files is preserved.

If downgrading is unavoidable:

1. Stop all nodes; the command checks for running nodes and refuses if any remain active.
2. Run `--dry-run` to inspect files slated for deletion.
3. Verify tables can be represented in Parquet; tables exceeding column caps or missing Parquet column IDs can block downgrade.
4. Execute for real only after verifying backups and accepting the loss of post-migration `.pt` data.

Upgrading to 3.12 also writes catalog records unreadable by 3.11.x. Once the new feature level is committed, rolling back to 3.11.x requires restoring a pre-upgrade catalog backup; simply swapping binaries is not enough.

## 11. Monitoring Compaction and Indexes via System Tables

### 11.1. Parquet Engine: Viewing Gen1 and Compacted Generations

On the legacy Parquet engine:

~~~sql
SELECT *
FROM system.parquet_files
LIMIT 20;
~~~

This table describes Gen1 files tracked by the node; it does not list compacted generations. To summarize compacted generations, query `system.compacted_data` and always filter by `table_name`:

~~~sql
SELECT
  generation_level,
  COUNT(*) AS file_count,
  SUM(parquet_size_bytes) AS total_bytes,
  SUM(parquet_row_count) AS total_rows
FROM system.compacted_data
WHERE table_name = 'cpu'
GROUP BY generation_level
ORDER BY generation_level;
~~~

Combine this with compactor logs to see whether backlog is growing or shrinking. A table alone shows current files; logs and telemetry show compaction rate and plan successes/failures.

### 11.2. Upgraded Engine: WAL and Gen0

Key tables:

From 3.12.1, after a restart, **system.pt_ingest_files** lists files belonging to the node's latest snapshot manifest plus snapshots created since the node started. Files from older manifests no longer appear in this table; do not interpret a missing row as the file having been deleted from object storage.

| System table | What to monitor |
| --- | --- |
| `system.pt_ingest_wal` | WAL files, node, shard, time range, rows/bytes, and `is_merged` |
| `system.pt_ingest_files` | Gen0 files, generation, min/max time, rows/bytes, Bloom filters |
| `system.pt_shards` | Time-window shards and `is_active` state |
| `system.pt_storage_snapshots` | Snapshot count, `gen0_file_count`, total size |
| `system.pt_storage_checkpoints` | Durable checkpoints, `is_latest`, covered window count |

Example checking unmerged WALs:

~~~sql
SELECT
  node_id,
  COUNT(*) AS wal_files,
  SUM(size_bytes) AS wal_bytes,
  SUM(row_count) AS rows_waiting,
  MIN(min_time) AS oldest_time,
  MAX(max_time) AS newest_time
FROM system.pt_ingest_wal
WHERE is_merged = false
GROUP BY node_id
ORDER BY wal_bytes DESC;
~~~

Continuously growing unmerged WALs can indicate snapshots/merges/compaction are falling behind ingest. Inspect `shard_start_time` and `shard_duration_seconds` to identify which time windows own the data.

### 11.3. Upgraded Engine: Monitoring the Compactor

| System table | Operational question |
| --- | --- |
| `system.pt_compaction_active_jobs` | Which jobs are running? How many slices completed? |
| `system.pt_compaction_ingest_nodes` | Which ingest nodes are lagging? What are `compaction_lag` and `seen_lag`? |
| `system.pt_compaction_nodes` | What state are compact nodes in? |
| `system.pt_compaction_run_sets` | Which compaction work remains pending by window/shard? |
| `system.pt_compaction_deferred_snapshots` | Which snapshots failed to compact? What does `error_message` say? |
| `system.pt_compaction_files` | At which levels are compacted files, and what are their sizes/row counts? |
| `system.pt_storage_run_set_indexes` | Are run-set indexes unusually large or stale? |

Example checking compaction backlog by ingest node:

~~~sql
SELECT
  node_id,
  compaction_lag,
  seen_lag,
  deferred_snapshot_count
FROM system.pt_compaction_ingest_nodes
ORDER BY compaction_lag DESC;
~~~

A nonzero `deferred_snapshot_count` means snapshots were deferred and are accumulating; check `system.pt_compaction_deferred_snapshots` along with `error_message`. If deferred snapshots keep climbing, the compactor is not merely busy—it may be hitting repeated errors.

### 11.4. Query Telemetry to Understand Historical Read Cost

Endpoint `GET /api/v3/query_sql_telemetry` returns per-query statistics such as:

- `execution_time_us`: execution duration.
- `chunks`: per-chunk statistics.
- `cache_stats`: hit rates by cache type.
- `file_stats`: information on files read.

Example:

~~~bash
curl --request GET \
  "http://localhost:8181/api/v3/query_sql_telemetry" \
  --header "Authorization: Bearer AUTH_TOKEN"
~~~

Correlate query latency with files read, bytes fetched from object storage, and cache hits/misses. A query returning few rows while reading many files usually points to insufficiently selective predicates/indexes/time ranges or an ill-fitting file cache.

## 12. Caches and Historical Query Performance

### 12.1. File Cache Does Not Replace Object Storage or Indexes

The file cache retains read files in memory so subsequent queries avoid re-downloading from object storage. Indexes answer "which files might contain matching data"; the cache answers "are the selected files already in RAM or must they be fetched from storage."

These three parts work together:

1. Time predicates and metadata/indexes narrow the windows/files to read.
2. The file cache retains recent or frequently used files.
3. The query engine reads/decompresses needed columns/series and executes SQL.

If a query has unselective predicates, a larger cache only repeats broad scans faster; it cannot fix a poor query plan or index strategy.

### 12.2. File Cache Recency for Historical Workloads

Option **--file-cache-recency** sets the data age window eligible for caching on access; current default is **3d**. If workloads frequently query 30 or 90 days back, files outside the recency window may not stay cached under default policy.

Choose recency around real workloads:

- Real-time dashboards typically prioritize recent hours/days.
- Recurring historical reports may need a wider cache window.
- One-off backfills or queries on very old data may not warrant displacing hot cache entries.

Raising recency can increase memory held by historical files and shrink room for recent files. Measure cache hits, file fetches, and query latency before changing it.

### 12.3. File Cache Is a Hard Limit from 3.11.6 on the Upgraded Engine

Starting in v3.11.6, the upgraded storage engine enforces **--file-cache-size** as a hard limit; the budget counts both cached files and files currently open in queries/compaction. When a query exceeds the budget:

- Flight/gRPC clients receive `RESOURCE_EXHAUSTED`.
- Before 3.12.1, HTTP CSV/JSON/JSONL could return HTTP 200 and then terminate the response stream early.
- From 3.12.1, if the error occurs before the first row, HTTP returns `429`; if the response has already started, the stream can still terminate early.

Clients must therefore check response status and completeness rather than treating HTTP 200 alone as guaranteed full delivery. Size the file cache to fit the working set and query concurrency while balancing memory pool and replica buffers.

In 3.12.3+, the upgraded engine's default `file-cache-size` scales with node RAM: 30% for nodes under 128 GiB, 40% from 128 to under 384 GiB, 50% from 384 to under 768 GiB, and 60% for 768 GiB and above. Prior to 3.12.3, the documented default was 20%. These are version defaults, not fixed recommendations for every workload.

### 12.4. Cache Preload from 3.12.3

From 3.12.3, **--file-cache-preload** controls how query nodes not running compaction load new files:

- **recent**: preloads recent data at startup before the node accepts queries, then preloads new files per compaction checkpoint.
- **skip-startup**: skips initial preloading so the node serves sooner; early queries may read directly from object storage until the cache warms up. New checkpoint files are still preloaded.

`skip-startup` shortens node readiness after restart, though initial recent/historical queries right after boot may run slower while the cache is cold. Choose based on recovery-time vs. latency targets.

### 12.5. Query Concurrency and Resources

From 3.12, **--max-concurrent-queries** has a finite default: the greater of 50 and 4 times the node's query parallelism. Queries above the limit wait for slots rather than claiming unbounded resources at once.

Historical queries often read many files and hold file cache entries longer. When raising concurrency:

- Raise the file cache budget if many queries open files simultaneously.
- Ensure sufficient DataFusion memory for sorts, aggregates, and joins.
- Monitor query queues, execution duration, peak memory, and file stats.
- Do not raise concurrency if compaction or object storage is already the bottleneck.

## 13. Orphan Cleanup and Other Cleanup Types

### 13.1. Gen1 Cleanup and Orphan Sweep Are Not the Same

| Mechanism | Engine | Target |
| --- | --- | --- |
| Gen1 cleanup | Legacy Parquet | Deletes Gen1 files compacted into higher generations |
| Orphan sweep | Upgraded storage engine | Finds objects in output prefixes no longer referenced by checkpoints/published state |
| Retention | Both Enterprise engines per policy | Deletes expired data |
| Compaction cleanup cooldown | Per files marked by compactor | Waits before deleting superseded old files |

Do not use Gen1 cleanup on the upgraded engine, and do not use orphan sweep to clean up old Gen1 Parquet files.

### 13.2. Orphan Sweep from 3.12

On the upgraded engine, the primary compactor periodically scans object prefixes for files no longer referenced by published state. Current documentation describes a default 7-day interval; the first pass starts a few minutes after the compactor runs for the first time on 3.12.

Key options:

- **--compactor-sweep-mode dry-run**: records candidates only, without deleting.
- **--compactor-sweep-mode armed**: allows enqueuing confirmed orphan files for deletion.
- **--compactor-sweep-interval off**: disables scheduled sweeps.
- **--compactor-sweep-grace**: files modified within the grace window are excluded from candidates; default `24h`, values under `6h` clamped up to `6h`.
- **--compactor-sweep-audit-retention**: retention duration for audit trails; default `7d`.

During investigations, use these read-only commands to inspect passes and object reference completeness:

~~~bash
influxdb3 debug sweep list
influxdb3 debug sweep report
influxdb3 debug verify-references
~~~

### 13.3. Do Not Delete Object Storage Files Manually

A file might not appear in a particular system table while still being referenced by an active snapshot/checkpoint or reader. Deleting files directly in S3/GCS/Azure/local object stores can cause queries or compaction to fail with `Object not found`. Use the engine's proper cleanup mechanism and retain audits/backups per policy.

## 14. Diagnostic Procedure for Compaction, Indexes, and Historical Queries

### 14.1. Slow Historical Queries

1. Confirm storage engine and version.
2. Check retention: ensure data is still within period and unexpired.
3. Check whether the time range is overly wide; bound with explicit `[start, end)`.
4. Select only needed fields/tags instead of `SELECT *`.
5. On the Parquet engine, verify query predicates leverage file indexes; recall Gen1 has no indexes.
6. On the upgraded engine, inspect run-set indexes and file-level query telemetry.
7. Check cache recency, cache hits, object-store fetches, and file cache budget.
8. Compare the same query once cache is warm to separate cold-read cost from planning cost.

### 14.2. Compaction Falling Behind Ingest

On the upgraded engine:

- Compare `system.pt_ingest_wal` and `system.pt_ingest_files` to spot WAL/Gen0 accumulation.
- Inspect `system.pt_compaction_ingest_nodes.compaction_lag` and `deferred_snapshot_count`.
- Read `system.pt_compaction_deferred_snapshots.error_message`.
- Inspect active jobs, run sets, and compactor input-size budgets.
- Check object storage latency, file cache, and IO/DataFusion threads.

On the Parquet engine:

- Check whether Gen1 files grow faster than compaction speed.
- Read compactor logs and plan success/failure counts.
- Inspect `compaction-max-num-files-per-plan`, Gen1 duration, and compaction windows for the exact version.
- Do not raise concurrency or file-plan limits if the compactor is already memory/disk-constrained.

### 14.3. Slow Node Startup or Memory Exhaustion

Separate root causes:

- The Parquet engine can consume RAM loading compacted file indexes; **--compacted-data-skip-file-index** cuts memory at the cost of slower queries.
- The upgraded engine has run-set indexes, file cache, and different memory budgets; inspect `system.pt_storage_run_set_indexes`, **--file-cache-size**, and query/compaction budgets.
- Query nodes do not load indexes/caches identically to ingest-only nodes; check node modes and release behavior.
- Do not carry Parquet thread overrides into the upgraded engine without review; on the upgraded engine, leave IO/DataFusion thread options unset per guidance.

### 14.4. Queries Returning Incomplete Data After Index Changes or Migration

Check in order:

1. Is the query targeting the right database/table and time range?
2. Has data expired past retention?
3. Is the cluster still in hybrid migration or finished?
4. Do Parquet generation file indexes cover predicate columns? Unindexed generations must be scanned rather than wrongly pruned.
5. Does the upgraded engine have missing run-set indexes or file references?
6. Are there `Object not found`, deferred snapshot, or compaction failure logs?
7. Use query telemetry to see which files were read and which cache/index paths were used.

Some older releases had bugs when altering file-index columns or handling `IN`/`OR` predicates on unindexed columns. Upgrade to patched releases and never fix index issues by manually deleting files.

## 15. Lab: Observing Both Engines and Querying Historical Data

This lab only reads data and system tables. Never run cleanup, migration, downgrade, object deletion, or file-index changes on production. Use a test database and a token with appropriate query permissions.

### Step 1. Confirm Version and Storage Engine

Run:

~~~bash
influxdb3 --version
~~~

Record:

- Version of each node.
- Whether the cluster started on 3.10 or earlier vs. freshly created on 3.11+.
- Whether a storage engine upgrade has been run.
- Whether the node runs in `ingest`, `query`, `compact`, or `all` mode.

Do not infer the engine solely from binary version: an older Parquet cluster can continue running Parquet after upgrading binaries to 3.11+.

### Step 2. Run a Historical Query with Time Bounds

Substitute your test database/table/columns:

~~~sql
SELECT
  time,
  host,
  usage_user
FROM cpu
WHERE
  time >= '2025-04-01T00:00:00Z'
  AND time < '2025-04-02T00:00:00Z'
  AND host = 'api-01'
ORDER BY time
LIMIT 100;
~~~

Record execution time, row count, time range, and predicates used. If the table lacks data in the sample window, substitute a historical window known to contain data.

### Step 3. If the Cluster Uses the Legacy Parquet Engine

Read Gen1 file metadata:

~~~sql
SELECT *
FROM system.parquet_files
LIMIT 20;
~~~

Read compacted generations:

~~~sql
SELECT
  generation_level,
  COUNT(*) AS files,
  SUM(parquet_size_bytes) AS bytes
FROM system.compacted_data
WHERE table_name = 'cpu'
GROUP BY generation_level
ORDER BY generation_level;
~~~

Compare a query with a tag predicate against one with only a time predicate. If the file index covers that tag, files read may drop. Gen1 remains unindexed, so do not expect uniform pruning efficiency across all historical files.

### Step 4. If the Cluster Uses the Upgraded Storage Engine

Read unmerged WALs:

~~~sql
SELECT
  node_id,
  COUNT(*) AS wal_files,
  SUM(size_bytes) AS wal_bytes,
  SUM(row_count) AS rows_waiting
FROM system.pt_ingest_wal
WHERE is_merged = false
GROUP BY node_id;
~~~

Read compaction lag:

~~~sql
SELECT
  node_id,
  compaction_lag,
  seen_lag,
  deferred_snapshot_count
FROM system.pt_compaction_ingest_nodes;
~~~

Read run-set index metadata:

~~~sql
SELECT *
FROM system.pt_storage_run_set_indexes
LIMIT 20;
~~~

Check for WAL/Gen0 backlogs, deferred snapshots, or abnormally large run-set indexes. Correlate with compactor logs and query telemetry.

### Step 5. Read Query Telemetry

~~~bash
curl --request GET \
  "http://localhost:8181/api/v3/query_sql_telemetry" \
  --header "Authorization: Bearer AUTH_TOKEN"
~~~

Compare execution time, cache stats, and file stats for the historical query in Step 2. If the query returns few rows while file stats show many files/bytes read, check index strategy, time bounds, and cache recency.

### Step 6. Completion Criteria

- Identified whether the cluster runs the Parquet engine or upgraded storage engine.
- Explained that Gen1 lacks file indexes while Gen2+ has indexes in the Parquet engine.
- Distinguished Parquet file indexes from the upgraded engine's run-set indexes.
- Wrote a historical query with time bounds and tag predicates.
- Read the engine-appropriate system tables.
- Explained compaction lag, deferred snapshots, and cache pressure.
- Distinguished Gen1 cleanup from orphan sweep.

## 16. Engine-Specific Operations Checklists

### Legacy Parquet Engine

- [ ] Confirmed cluster has not run storage engine upgrade.
- [ ] Tracked Gen1 file count/bytes and compacted generations separately.
- [ ] Remembered Gen1 is unindexed; Gen2+ has file indexes.
- [ ] Custom file indexes contain only string columns useful to query workloads.
- [ ] Monitored file index size and load time.
- [ ] Used `system.compacted_data` for compacted generations; filtered by `table_name`.
- [ ] Used `system.parquet_files` for Gen1, not to count all compacted files.
- [ ] Triggered Gen1 cleanup endpoint on schedule; never deleted objects manually.
- [ ] Verified cache recency and file indexes match historical queries.

### Upgraded Storage Engine

- [ ] Confirmed migration finished and every ingest node in the roster reports completed.
- [ ] Monitored WAL, Gen0, snapshots, checkpoints, and compaction lag.
- [ ] Monitored deferred snapshots and `error_message`.
- [ ] Monitored run-set indexes and file-level query telemetry.
- [ ] Balanced `file-cache-size`, execution memory, and replica buffers.
- [ ] Checked hard cache limit and handled HTTP 429/`RESOURCE_EXHAUSTED` or early-terminated streams.
- [ ] Used appropriate time-disjoint/legacy layout per checkpoints and cluster state.
- [ ] Enabled distributed compaction only after understanding beta status and configuring compact nodes.
- [ ] Used orphan sweep/`verify-references`; never deleted object storage manually.

### Historical Queries and Version Changes

- [ ] Queries have explicit absolute/relative time bounds.
- [ ] Checked retention and timezones.
- [ ] Chose appropriate tag/field predicates to leverage indexes.
- [ ] Checked cache recency against the age of queried data.
- [ ] Inspected query telemetry instead of only end-to-end latency.
- [ ] Backed up catalog before 3.12 upgrade if 3.11.x rollback capability is needed.
- [ ] Never used Parquet-only options on the upgraded engine.
- [ ] Never ran downgrade without understanding that `.pt` files and post-migration writes will be deleted.

## 17. Self-Check Questions

1. **Why is compaction needed?** To merge, sort, and organize files, reduce small-file counts, and improve read/query paths.
2. **Is compaction the same as retention?** No; compaction organizes data, while retention removes expired data.
3. **How do Gen1 and Gen2 differ on the Parquet engine?** Gen1 is uncompacted data without file indexes; Gen2 onward is compacted and indexed.
4. **Why does Gen1 still occupy object storage after compaction?** The legacy Parquet engine does not automatically delete Gen1 after merging; Gen1 cleanup is needed.
5. **Which columns does the file index index by default?** The primary key consisting of `time` and tag columns; custom file indexes can use string columns including tags and fields.
6. **Is a custom file index the same as TSI?** No; it is metadata for pruning Parquet files, not InfluxDB 1.x's TSI series index.
7. **Does Enterprise share Core's 72-hour query limit?** Core documentation states that limit; Enterprise documentation does not publish the same fixed limit. Retention, resources, and object storage still bound actual capability.
8. **Is Gen1 cleanup retention?** No; cleanup only removes Gen1 files already compacted and verified safe.
9. **Which Enterprise version defaults to the upgraded storage engine for new clusters?** Enterprise 3.11+.
10. **Does an existing Parquet cluster switch engines automatically when upgrading binaries to 3.11+?** No; you must explicitly run a storage engine upgrade.
11. **What is Gen0?** Files built from snapshots/WALs in the upgraded storage engine before the compactor moves them into run sets.
12. **Why can L1 run sets temporarily overlap?** The time-disjoint layout allows temporary overlap under high load so ingest/compaction run concurrently; the compactor reconciles them afterward.
13. **Which version introduced distributed compaction?** Enterprise 3.12, in beta on the upgraded storage engine.
14. **In hybrid mode, where do queries read from?** From both legacy Parquet and upgraded storage; on series key/timestamp conflicts, upgraded data takes precedence.
15. **Why should downgrade not be treated as a normal rollback?** Downgrade deletes all `.pt` files, including writes made after upgrade; only pre-upgrade Parquet files remain.
16. **What does `system.pt_compaction_deferred_snapshots` show?** Failed/deferred compaction snapshots and `error_message` for diagnosis.
17. **How do file cache and indexes differ?** Indexes select which files to read; cache keeps read files in memory to avoid re-downloading from object storage.

## 18. Official Reference Documentation

- [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/): Parquet/upgraded engine differences, `.pt` files, column families, hybrid migration, and downgrade.
- [InfluxDB 3 Enterprise — Data durability and compaction](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/): WAL, queryable buffer, Parquet persistence, and upgraded engine compaction.
- [InfluxDB 3 Enterprise — Manage file indexes](https://docs.influxdata.com/influxdb3/enterprise/admin/file-index/): primary-key indexing, custom file indexes, Gen1/Gen2 indexing lifecycle.
- [InfluxDB 3 Enterprise — Gen1 file cleanup](https://docs.influxdata.com/influxdb3/enterprise/admin/gen1-file-cleanup/): cleanup endpoint, `min_age`, file eligibility, and `system.parquet_files`/`system.compacted_data`.
- [InfluxDB 3 Enterprise — Query system data](https://docs.influxdata.com/influxdb3/enterprise/admin/query-system-data/): `system.pt_ingest_wal`, `pt_ingest_files`, compaction tables, run-set indexes, migration status, and query telemetry.
- [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/): snapshot, Gen0, file cache, compactor, L1-L4 tuning, and distributed compaction.
- [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/): per-version changes, including storage engine upgrade, hard file-cache limit, and distributed compaction beta.
- [InfluxDB 3 Enterprise — Upgrade guide](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade/): version verification, catalog backups, and pre/post-upgrade steps.
- [InfluxDB 3 Core — Query data](https://docs.influxdata.com/influxdb3/core/get-started/query/): Core's ~72-hour time range limit to distinguish from Enterprise.

**Key takeaway:** always identify the storage engine before reading generations, indexes, or system tables. On the Parquet engine, Gen1 is unindexed, Gen2+ is indexed, and Gen1 cleanup reclaims old compacted files. On the upgraded engine, data moves from WAL/snapshot/Gen0 through run sets and run-set indexes; the time-disjoint layout and distributed compaction are major changes starting in 3.11/3.12. Historical queries depend on time bounds, retention, indexes, cache, and object storage; use telemetry to quantify read costs rather than guessing from returned row counts.
