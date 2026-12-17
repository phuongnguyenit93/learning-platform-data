# Columnar Storage, Compression, and Pruning Irrelevant Files

> **Chapter:** InfluxDB 3 Engine  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data for metrics, sensors, and events; understanding tags, fields, timestamps, InfluxDB generations, Telegraf, retention, and operations.

## 1. Why Does the Engine Need Columnar Storage and File Cleanup?

A metrics system can ingest millions of points per day. Each point consists of a timestamp, tags such as `host`/`region`, and fields such as `cpu_usage`/`memory_used`. If a query only needs CPU for one host over 15 minutes, the engine should not read all unrelated columns and decode every piece of data in the table.

InfluxDB 3 organizes data with an analytical orientation:

- **Columnar storage:** values of the same column are organized together so the engine reads only the columns a query needs.
- **Type-aware compression:** timestamps, floats, and strings have different characteristics; suitable encoding reduces storage size and read cost.
- **Compaction:** merges small files into files better organized for querying.
- **Cleanup:** deletes superseded old files or temporary files no longer referenced by metadata/checkpoints after the system verifies safety.

These concepts are related but not synonymous. Compression makes files smaller; compaction reorganizes data; cleanup reclaims safely disposable files; retention removes expired data. Do not manually delete objects merely because filenames look old or because a newer compaction generation has appeared.

## 2. Distinguishing Storage Engines in InfluxDB 3

This is the most important version boundary when reading documentation on file formats and cleanup:

| Product/status | Storage engine | Primary data files | Notes |
| --- | --- | --- | --- |
| InfluxDB 3 Core | Parquet engine | `.parquet` | Core always uses Parquet; does not include Enterprise's upgraded storage engine |
| Legacy Enterprise cluster, started on 3.10 or earlier and un-migrated | Legacy Parquet engine | `.parquet` | Has compaction generations; Gen1 cleanup is a separate mechanism |
| New Enterprise cluster from 3.11+ | Upgraded storage engine | `.pt` | Default for new clusters; includes column families and orphaned file cleanup |
| Legacy Enterprise cluster after migration | Upgraded storage engine | `.pt` after conversion | Hybrid mode may exist during migration |

**Do not infer the engine solely from the server version number.** A legacy Enterprise cluster running 3.11/3.12 can continue using Parquet if migration has not been executed. Conversely, a new cluster created on 3.11+ defaults to the upgraded storage engine. InfluxDB 3 Core does not include this upgraded engine. <sup>[1], [2]</sup>

### 2.1. Write Flow of the Parquet Engine

In Core and Enterprise still running Parquet, the high-level write flow:

```mermaid
flowchart TD
    A["Write request"] --> B["Validate + in-memory write buffer"]
    B --> C["WAL persisted to object store"]
    C --> D["Queryable buffer: recent data"]
    D --> E["Persist older data as Parquet"]
    E --> F["Object storage / local file object store"]
    F --> G["In-memory file cache for recent Parquet"]
```

Defaults described in InfluxDB 3 Core documentation:

- The write buffer is flushed to the WAL roughly every **1 second**.
- After WAL persistence, data moves into the queryable buffer and becomes queryable.
- The server retains up to **900 WAL files** (roughly equivalent to 15 minutes under documented defaults).
- Roughly every **10 minutes**, older data in the queryable buffer is persisted to Parquet; roughly the most recent 5 minutes remain in memory.
- Newly persisted Parquet files can be cached in RAM to reduce object storage reads.

These are defaults, not guarantees that every configuration or workload exhibits those exact latencies. Changing persistence frequency alters the trade-off among durability, I/O, and memory. <sup>[3]</sup>

### 2.2. Parquet Is a Columnar Format

Apache Parquet stores data by column rather than strictly sequentially row-by-row. When a query requests `time` and `cpu_usage`, the engine can avoid reading columns like `disk_bytes` or `firmware_version` if they are not needed for predicates or projections.

Logical data example:

| time | host | cpu_usage | memory_used | disk_read_bytes |
| --- | --- | ---: | ---: | ---: |
| 10:00 | app01 | 42.1 | 6.2 | 1024 |
| 10:01 | app01 | 45.3 | 6.3 | 2048 |
| 10:02 | app01 | 41.8 | 6.4 | 1536 |

Query:

```sql
SELECT time, host, cpu_usage
FROM host_metrics
WHERE time >= now() - INTERVAL '15 minutes'
  AND host = 'app01';
```

There is no need to decode the entire `memory_used` and `disk_read_bytes` columns just to return CPU. Column pruning reduces I/O and the volume of data that must be decoded. However, if the query filters on another column, the engine may still need to read that column to evaluate the predicate.

## 3. Upgraded Storage Engine: `.pt` Files and Column Families

Starting in InfluxDB 3 Enterprise 3.11+, new clusters default to the upgraded storage engine. The new file format is `.pt`, designed for time-series workloads, wide schemas, and highly selective queries.

In `.pt` files:

- Data is sorted by column-family key, series key, and timestamp.
- Related fields can be grouped into a column family.
- Queries referencing only one family can read that family's block and skip unneeded families.
- Compaction organizes run sets/files for more efficient querying and filtering.

The `.pt` format is the upgraded engine's storage format; do not rename Parquet files to `.pt` or try reading `.pt` files directly with a Parquet library. <sup>[1]</sup>

### 3.1. What Is a Column Family?

Column families group fields that are frequently queried together. A wide metrics table can have hundreds of fields: CPU, memory, disk, network. If a CPU query reads only the CPU family, the engine avoids reading memory and disk blocks.

Families can be designated in Line Protocol field names using `::`:

```text
metrics,host=app01 cpu::usage_user=55.2,cpu::usage_sys=12.1,cpu::usage_idle=32.7 1000000000
metrics,host=app01 mem::free=2048i,mem::used=6144i,mem::cached=1024i 1000000000
metrics,host=app01 disk::read_bytes=50000i,disk::write_bytes=32000i 1000000000
```

Logical result:

| Family | Fields |
| --- | --- |
| `cpu` | `usage_user`, `usage_sys`, `usage_idle` |
| `mem` | `free`, `used`, `cached` |
| `disk` | `read_bytes`, `write_bytes` |

A query reading only `mem::free` can skip the CPU and disk family blocks. Only the first `::` acts as the family delimiter; for example, `a::b::c` creates family `a` and field `b::c`. <sup>[1]</sup>

### 3.2. Fields Without a Family Prefix

If a field is written without `::`, the engine automatically assigns it to auto-generated families such as `__0`, `__1`; each family contains up to 100 fields per storage engine documentation.

Adding a family to every field is not mandatory. Group fields according to real access patterns:

- A CPU family for CPU queries.
- A Memory family for memory queries.
- A Disk/network family for I/O telemetry.
- Avoid putting loosely related fields into the same family if most queries read only a small subset.

This is a physical layout optimization and does not alter the measurement/tag/field semantics of the data model. Consumers must still query the exact field names exposed by the schema.

## 4. Compression Tailored to Each Data Type

Not all columns share the same distribution. Timestamps typically advance monotonically; floats may change gradually; string tags may repeat thousands of times. Applying one encoding to every data type misses opportunities to shrink size.

### 4.1. Encodings in Upgraded `.pt`

InfluxDB 3 Enterprise documentation describes several type-specific algorithms:

| Data | Documented encoding | Idea |
| --- | --- | --- |
| Timestamp | Delta-delta RLE | Stores differences between consecutive differences; run-length encoding compresses repeating patterns |
| Float | Gorilla encoding | Exploits shared bits between consecutive float values |
| Low-cardinality string | Dictionary encoding | Stores a dictionary of values and reference codes rather than repeating full strings |
| Other data types | Adaptive type-specific encoding | Selects a representation suited to the type and data |

Example of regular 1-second timestamps:

```text
1700000000
1700000001
1700000002
1700000003
1700000004
```

Rather than storing each timestamp as an independent integer, delta encoding can store the initial timestamp and differences; delta-delta further exploits that differences between timestamps are nearly constant. RLE compresses repeating runs. This is a conceptual explanation, not a byte layout for writing a custom parser.

### 4.2. Gorilla Encoding for Floats

Metrics such as CPU, temperature, or humidity change continuously, yet consecutive samples share many bits. Gorilla encoding exploits similarity in IEEE-754 representations across consecutive float samples to store only the changing parts.

This does not mean values are rounded or lose precision past a business threshold. The goal is tighter encoding while preserving exact values in the storage format supported by the engine.

### 4.3. Dictionary Encoding for Repeating Strings

Tags such as `region=ap-southeast` or `status=healthy` repeat frequently. Dictionary encoding can store each string once in a dictionary and use numeric codes to reference it across rows.

Effectiveness depends on cardinality:

- Low cardinality: few distinct values, small dictionary, high reuse.
- High cardinality: many distinct values, reduced dictionary benefit.

This is one reason to design tags with stable values and finite value sets when aligned with business needs. Avoid creating tags containing unique per-event UUIDs/request IDs unless filtering on that dimension is required.

### 4.4. Parquet and `.pt` Do Not Share One List of Algorithms

Parquet is the columnar format used by Core and legacy Enterprise. Upgraded Enterprise uses its own `.pt` columnar format with type-specific algorithms as shown above. Do not assume Parquet also uses Gorilla or that `.pt` files can be read by a Parquet reader.

Storage engine documentation gives example algorithms for `.pt`, but does not specify a single fixed default codec for every Parquet column/version. When planning capacity, measure actual size on representative data rather than treating a fixed compression ratio as guaranteed.

## 5. Compaction: Merging and Reorganizing Files

During ingest, data often arrives in small batches. Leaving too many small files forces queries to open and manage more objects, metadata, and indexes. Compaction merges data fragments into larger files/run sets, resorts data, and builds structures that aid querying.

### 5.1. Compaction in the Upgraded Enterprise Engine

Flow in the upgraded storage engine:

```mermaid
flowchart TD
    A["Incoming writes"] --> B["WAL"]
    B --> C["Snapshots"]
    C --> D["Gen0 files"]
    D --> E["L1 run sets / compaction"]
    E --> F["Compacted .pt files + indexes"]
    F --> G["Published checkpoint references"]
    G --> H["Queries read published data"]
```

In the default design described in Enterprise documentation:

- Writes are buffered in the WAL, flushed to snapshots, then merged into Gen0 files.
- The upgraded engine uses time-disjoint two-level compaction.
- Recent data enters the hot-tail L1 run set; multiple L1 compaction jobs can run concurrently on recent or heavily written regions.
- Under heavy load, L1 run sets may temporarily overlap in time range; this is a designed state so queries remain safe, after which the compactor reconciles back to disjoint L1.

This is the behavior of the upgraded Enterprise engine (default for new clusters from 3.11+), not a general description for all InfluxDB 3 Core deployments. <sup>[4]</sup>

### 5.2. Legacy Parquet Engine Has a Different Layout

Enterprise clusters started on 3.10 or earlier and un-upgraded still use the four-level L1–L4 compaction layout. Compaction serializes on a single hot tail; writes at the leading edge can wait. Upgrading the storage engine changes the compaction layout and options; do not carry Parquet tuning options straight into the upgraded engine.

Core uses the Parquet storage engine but lacks Enterprise's upgraded compactor/Gen1 cleanup features. When discussing Gen1, L1–L4, or orphan sweep, always clarify the product version and storage engine.

### 5.3. Compaction Differs from Retention

| Mechanism | Goal | Remaining data |
| --- | --- | --- |
| Compaction | Merge/reorganize files, indexes, and data | Retains all valid rows |
| Retention | Remove expired data per time policy | Expired rows are excluded from results; files may be deleted or rewritten |
| Orphan cleanup | Remove objects no longer referenced by checkpoints/metadata | Deletes only truly unused files |

Compaction does not mean "delete old data"; retention does not mean "delete orphaned files"; orphan cleanup is not a way to shorten the retention period.

## 6. Orphaned File Cleanup in the Upgraded Enterprise Engine

An orphaned file is an object written to object storage that is no longer referenced by any published checkpoint/metadata. A scenario that can create orphans:

1. The compactor writes a new output file.
2. Before updating/publishing the reference to that file, the process crashes, the lease changes, or the job is superseded.
3. The output file remains in object storage but does not belong to a published run set.

Orphan sweep finds and reclaims such objects. This is a mechanism of the **InfluxDB 3 Enterprise upgraded storage engine**, documented from the 3.12 branch; it does not apply to InfluxDB 3 Core or Enterprise clusters still running the legacy Parquet engine. <sup>[5], [6]</sup>

### 6.1. Only Specific File Prefixes Are Considered

A cleanup pass considers only objects under prefixes where the compactor writes run-set data and index files. The following types are never candidates for orphan sweep:

- Ingest snapshots.
- Write-Ahead Log (WAL).
- Catalog.
- Import staging.
- Compactor leases.
- Checkpoints.

Each has its own lifecycle and owner. Never delete these objects assuming they are junk files.

### 6.2. Two Conditions for a File to Become a Candidate

An object is a candidate only if both hold simultaneously:

1. **Unreferenced:** it does not appear in the published checkpoint, delete queue, tables/shards with in-flight or committed-but-unpublished work, or run-set IDs reserved by pending compaction jobs.
2. **Past the grace period:** the object's `last_modified` timestamp is older than the cleanup pass's grace window.

The default grace period is **24 hours**, with values below **6 hours** clamped up to 6 hours. The grace period is an extra safeguard to absorb clock skew and in-flight multipart uploads; it does not replace reference checks. <sup>[5]</sup>

### 6.3. Execution Schedule

| Option | Default | Meaning |
| --- | --- | --- |
| `--compactor-sweep-interval` | `7d` | Periodic cleanup interval; set `off` to disable scheduling |
| `--compactor-sweep-grace` | `24h` | Minimum object age before consideration |
| `--compactor-sweep-mode` | `armed` | Mode to record candidates only vs. enqueue candidates for deletion |
| `--compactor-sweep-audit-retention` | `7d` | Retention duration for audit objects of completed passes |

The first pass on a 3.12 cluster starts a few minutes after the primary compactor boots if no pass has been recorded; subsequent passes run on the interval. Orphan cleanup runs only on the primary compactor. While a restore is in progress, cleanup is paused; an active pass stops at a segment boundary and resumes later on schedule.

### 6.4. `dry-run` and `armed`

- `dry-run` only records candidates in the audit trail; it does not enqueue them for deletion.
- `armed` is the active enforcement mode: candidates are enqueued for deletion and eligible files are removed.
- `--compactor-sweep-interval off` disables scheduled passes.

In new environments or after object store/compaction changes, start with `dry-run`, inspect candidate reports, and verify against expectations. Enable `armed` only once the file scope and cluster state are understood. <sup>[5]</sup>

### 6.5. Auditing and Reference Integrity Verification

These debug commands operate directly against object storage in offline/read-only mode:

```bash
influxdb3 debug sweep list --cluster-id <CLUSTER_ID>
influxdb3 debug sweep report --cluster-id <CLUSTER_ID> --pass <PASS_NAME>
influxdb3 debug verify-references --cluster-id <CLUSTER_ID>
```

- `debug sweep list` lists recorded cleanup passes.
- `debug sweep report` reads the audit trail of a pass; `--json` can be used for detailed output.
- `debug verify-references` verifies every object referenced by the latest checkpoint still exists; it exits non-zero if any missing object is detected.

The audit answers "which candidates were evaluated/deleted"; verify-references answers "do all currently referenced objects still exist." The two checks complement each other. <sup>[5], [7]</sup>

## 7. Gen1 File Cleanup on Legacy Parquet Enterprise

In the legacy Parquet storage engine, compaction may merge Gen1 data into higher generations while leaving Gen1 files in object storage. Queries read compacted data; old Gen1 files continue consuming storage until removed by Gen1 cleanup.

This mechanism is specific to Enterprise running the legacy Parquet engine:

- Endpoint available from **InfluxDB 3 Enterprise 3.9.0**.
- Clusters using the upgraded storage engine do not need Gen1 cleanup.
- `--compaction-cleanup-wait` does not automatically clean up Gen1 files in the legacy engine.
- Restarting nodes also does not automatically delete compacted Gen1 files.

### 7.1. Calling the Gen1 Cleanup Endpoint

Send a POST request to each ingest node:

```bash
curl --request POST \
  "http://INGEST_NODE_URL:8181/api/v3/configure/gen1_cleanup?min_age=24h" \
  --header "Authorization: Bearer AUTH_TOKEN"
```

Parameters:

| Parameter | Default | Meaning |
| --- | --- | --- |
| `min_age` | `24h` | Skip snapshots persisted more recently than this duration; not a retention period |
| `batch_size` | `500` | Maximum snapshots processed per request |
| `concurrency` | `10` | Maximum concurrent file deletion operations |

The endpoint returns `202 Accepted` indicating cleanup has started or is running. HTTP 202 only confirms the task started, **not that it completed**. Monitor logs for completion messages such as `Gen1 cleanup finished` or `Gen1 cleanup: no eligible files found`. If backlog remains, wait for the current run to finish before sending the next request. <sup>[8]</sup>

### 7.2. Gen1 Files That Are Retained

Cleanup only deletes Gen1 files whose data has been merged by the compactor into higher generations. It retains:

- Uncompacted Gen1 files.
- Files belonging to the latest snapshot processed by the compactor and any newer snapshots.
- Snapshots younger than `min_age`.

If a node has only one snapshot so far, cleanup deletes nothing until a subsequent snapshot exists and the compactor processes it. Do not manually delete Gen1 files or snapshots in object storage; cleanup needs snapshot metadata to determine which files are truly safe.

### 7.3. Inspecting Files and Generations

On legacy Parquet Enterprise:

- `system.parquet_files` lists Gen1 files tracked by the node, including compacted files not yet cleaned up.
- `system.compacted_data` lists compacted data by generation; queries against this table must filter on `table_name`.

Example:

```sql
SELECT
  generation_level,
  COUNT(*) AS files,
  SUM(parquet_size_bytes) AS bytes,
  SUM(parquet_row_count) AS rows
FROM system.compacted_data
WHERE table_name = 'http_requests'
GROUP BY generation_level
ORDER BY generation_level;
```

These system tables reflect the legacy Parquet engine. Do not apply this query to inventory `.pt` files of the upgraded storage engine.

## 8. `cleanup-parquet` After Storage Engine Upgrade

Once Enterprise completes migration from Parquet to the upgraded storage engine, superseded Parquet-era files may remain in object storage. The `influxdb3 manage cleanup-parquet` command deletes Parquet files superseded by migration.

This is a distinct operation:

- Available from **InfluxDB 3 Enterprise 3.11.1+**.
- Any node can receive the command; the compactor node performs the cleanup.
- Permanently deletes Parquet files superseded by migration.
- Downgrading back to Parquet is impossible once cleanup completes.

Because the operation is irreversible, always preview first:

```bash
influxdb3 manage cleanup-parquet \
  --host http://localhost:8181 \
  --token AUTH_TOKEN \
  --dry-run
```

Run actual cleanup only after verifying migration is complete, backup/restore plans are ready, and the preview file list matches expectations. You can use `--wait` to wait for completion or `--status-only` to check status. Do not add `--yes` to automated workflows without a clear dry-run review step. <sup>[9]</sup>

## 9. Three Cleanup Mechanisms Must Not Be Used Interchangeably

| Mechanism | Storage engine | Files handled | Version/condition |
| --- | --- | --- | --- |
| Orphaned file cleanup | Enterprise upgraded | Unreferenced run-set data/index objects | Automatic from 3.12; grace period and audit |
| Gen1 cleanup | Enterprise legacy Parquet | Gen1 Parquet files merged into later generations | Endpoint from 3.9.0+ |
| cleanup-parquet | Enterprise post-migration to upgraded engine | Parquet-era files superseded by .pt migration | CLI from 3.11.1+; cannot downgrade after deletion |

These mechanisms are not general features of Core. InfluxDB 3 Core always uses the Parquet engine and does not include Enterprise's upgraded orphan sweep, Gen1 cleanup endpoint, or post-migration cleanup-parquet command.

### 9.1. Examples of Choosing the Right Mechanism

- New Enterprise 3.12 cluster, upgraded engine: use orphan sweep; do not call Gen1 cleanup.
- Legacy Enterprise 3.10 Parquet cluster: compaction may leave Gen1 files; use the Gen1 cleanup endpoint after verification.
- Enterprise cluster migrated from Parquet to `.pt`: consider `cleanup-parquet` only when you decide downgrade capability is no longer needed.
- InfluxDB 3 Core: manage object store, WAL, retention, and backups per Core documentation; do not run Enterprise-specific cleanup commands.

## 10. Object Storage Safety and What Not to Do

Object storage holds more than data files. It also holds WALs, snapshots, catalog, checkpoints, import staging, indexes, and coordination metadata. A broad prefix deletion or age-based file purge can render a database unable to read referenced data.

Do not perform these actions:

- Manually delete Parquet or `.pt` files merely because files look old or filenames are unfamiliar.
- Delete entire Gen1 directories once compaction has produced newer generations.
- Delete snapshots/WALs/checkpoints/catalog assuming the compactor will recreate them.
- Apply an object-store lifecycle policy to delete every object older than N days without excluding required prefixes and metadata.
- Treat HTTP 202 or a "cleanup started" log as proof that all files have been safely deleted.

Instead:

1. Identify the exact product, version, and active storage engine.
2. Use the official cleanup mechanism designated for that engine.
3. Run dry-run/preview when supported and review audits.
4. Verify checkpoint references after cleanup or migration.
5. Maintain separate backups; object versioning/soft delete does not replace periodic backups.

### 10.1. Backups Before Storage Changes

InfluxDB 3 writes many nearly immutable Parquet files, though compaction creates new files over time. Object-store versioning can help recover a few accidentally deleted files, but does not replace periodic backups to a separate bucket/account. When many files are affected, restoring individual object versions is difficult to manage.

Before storage engine upgrades, downgrades, or `cleanup-parquet`:

- Back up the catalog per the exact product's procedure.
- Create data backups to a separate object store.
- Verify directory layout and file order during copying.
- Test restoring in a staging environment.
- Do not run cleanup during a restore; orphan sweep automatically pauses while a restore is in progress. <sup>[10]</sup>

## 11. Operational and Verification Workflow

### 11.1. Identifying Engine State

Before choosing a cleanup command, verify:

- Product is Core vs. Enterprise.
- Server version across nodes.
- Whether the Enterprise cluster has run `--upgrade-pacha-tree`.
- Whether the cluster is in hybrid migration or has completed conversion.
- Which compaction/cleanup options are in effect on the current engine.

For Enterprise, `--upgrade-pacha-tree` is the current migration flag for older clusters. `--use-pacha-tree` is the older deprecated name; do not put the old option into new configs. New clusters from 3.11+ default to the upgraded engine; clusters started on 3.10 or earlier remain on Parquet until migrated. <sup>[1], [2]</sup>

### 11.2. Observing Capacity and Compaction

Track at least:

- Total object storage capacity by prefix/file type.
- Count and size of Parquet or `.pt` files.
- Remaining Gen1 file counts on legacy Parquet engines.
- Compaction backlog, run duration, job retries, and errors.
- WAL/snapshot growth rate and cache footprint.
- Orphan candidate count, deleted file count, and latest audit pass.
- `verify-references` results after incidents or migrations.

Do not judge effectiveness by total storage usage alone. Compaction can temporarily require extra space because new outputs are written before old files become eligible for deletion; storage shrinks only after cleanup.

### 11.3. Dry-Run Workflow Before Orphan Sweep

1. Verify the cluster uses the upgraded Enterprise engine and the primary compactor is healthy.
2. Set `--compactor-sweep-mode dry-run` in deployment config.
3. Wait for a pass to run and read `influxdb3 debug sweep report`.
4. Verify candidates lie under run-set/index prefixes, are past the grace period, and are not WAL/snapshot/catalog/checkpoint files.
5. Switch to `armed` only after reviewing the audit and having proper backups.
6. After cleanup, run `influxdb3 debug verify-references` to verify objects still referenced by checkpoints.

For Gen1 cleanup or `cleanup-parquet`, follow the dedicated procedure in the corresponding documentation; do not treat orphan sweep as a universal delete command.

## 12. Self-Check Exercises with Answers

**Question 1.** Can InfluxDB 3 Core enable the upgraded `.pt` storage engine?  
**Answer:** No. Core always uses the Parquet storage engine; the upgraded engine is an Enterprise feature.

**Question 2.** Which engine does a newly created Enterprise 3.11+ cluster use by default?  
**Answer:** The upgraded storage engine. Legacy clusters started on 3.10 or earlier remain on Parquet until migration is run.

**Question 3.** How do column families reduce I/O?  
**Answer:** Related fields are stored in the same family; queries read only needed families and skip unreferenced family blocks.

**Question 4.** What are three examples of type-specific encodings in `.pt`?  
**Answer:** Delta-delta RLE for timestamps, Gorilla encoding for floats, and dictionary encoding for low-cardinality strings.

**Question 5.** Does orphan sweep delete WALs, snapshots, or the catalog?  
**Answer:** No. It considers only run-set data/index objects under compactor-managed prefixes; WALs, snapshots, catalog, import staging, leases, and checkpoints are never candidates.

**Question 6.** What conditions make an object an orphan cleanup candidate?  
**Answer:** No longer referenced in checkpoints/queues/in-flight work/run-set reservations and older than the grace period.

**Question 7.** What is the default orphan sweep interval on the Enterprise upgraded engine?  
**Answer:** Every 7 days; default grace period is 24 hours, minimum 6 hours.

**Question 8.** How does Gen1 cleanup differ from orphan sweep?  
**Answer:** Gen1 cleanup deletes Gen1 Parquet files already merged by compaction on the legacy Enterprise engine; orphan sweep deletes unreferenced run-set/index files on the upgraded Enterprise engine.

**Question 9.** Why does `cleanup-parquet` carry a different risk than orphan sweep?  
**Answer:** It permanently deletes Parquet-era files superseded by migration; afterwards, downgrading back to Parquet is impossible.

**Question 10.** Does HTTP 202 from Gen1 cleanup mean the job has finished?  
**Answer:** No. It only confirms the task started; completion logs must be monitored.

## 13. Checklist Before Deleting or Reclaiming Files

- [ ] Verified Core/Enterprise, version, and actual storage engine.
- [ ] Distinguished legacy Parquet from upgraded `.pt`.
- [ ] Do not assume Core has Enterprise's cleanup commands.
- [ ] Use Gen1 cleanup only for legacy Parquet Enterprise of sufficient version.
- [ ] Use orphan sweep only for the upgraded Enterprise engine.
- [ ] Verified candidates are unreferenced and past the grace period.
- [ ] Reviewed dry-run audit before enabling `armed`.
- [ ] Do not manually delete WALs, snapshots, catalog, checkpoints, or files merely because of age.
- [ ] For `cleanup-parquet`, understood it is irreversible and eliminates downgrade capability.
- [ ] Maintain separate backups and verified restore capability.
- [ ] Track tasks to completion; do not treat HTTP 202 as final success.
- [ ] Run `verify-references` after cleanup/migration as appropriate.

### Official References

1. [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/): upgraded `.pt`, column families, type-specific compression, migration from Parquet.
2. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/): 3.11+ milestones for default upgraded engine and version changes.
3. [InfluxDB 3 Core — Data durability and internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/): write buffer, WAL, queryable buffer, Parquet persistence, and cache.
4. [InfluxDB 3 Enterprise — Upgraded storage engine compaction](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/): Gen0, L1 run sets, and differences from legacy L1–L4.
5. [InfluxDB 3 Enterprise — Orphaned file cleanup](https://docs.influxdata.com/influxdb3/enterprise/admin/orphaned-file-cleanup/): candidate scope, grace period, interval, dry-run, restore pause, and audit.
6. [InfluxDB 3 Enterprise — Upgrade guide](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade/): version milestones and orphan cleanup on the upgraded engine.
7. [InfluxDB 3 Enterprise — debug verify-references](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/debug/verify-references/): verifying checkpoint-referenced objects.
8. [InfluxDB 3 Enterprise — Gen1 file cleanup](https://docs.influxdata.com/influxdb3/enterprise/admin/gen1-file-cleanup/): Gen1 Parquet file cleanup on legacy engine.
9. [InfluxDB 3 Enterprise — manage cleanup-parquet](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/manage/cleanup-parquet/): deleting Parquet-era files post-migration, dry-run, and downgrade consequences.
10. [InfluxDB 3 Core — Backup and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): object versioning, separate backups, and data recovery.

**Remember:** Columnar storage and compression reduce I/O and capacity; compaction reorganizes files; cleanup reclaims only files verified to be safe. Core always uses Parquet. Upgraded `.pt`, column families, and orphan sweep belong to Enterprise; Gen1 cleanup is for legacy Parquet, and post-migration `cleanup-parquet` is irreversible. Always verify the engine, review dry-runs/audits, and protect checkpoint-referenced objects.
