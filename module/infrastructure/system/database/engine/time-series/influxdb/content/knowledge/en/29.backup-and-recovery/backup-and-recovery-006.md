# Consistency Across WAL, Catalog, and Data in Object Storage

## Objective and Scope

In InfluxDB 3, a backup restores properly only when the components describing database state and the components holding data belong to a single consistent state. Copying Parquet files alone, WAL alone, or catalog alone does not yield a complete backup.

This lesson focuses on three components:

- **WAL (Write-Ahead Log):** holds recent writes that have been flushed but not necessarily converted into long-term storage files.
- **Catalog:** records metadata and structural state for the cluster, databases, and tables, along with ordered catalog changes.
- **Object storage:** where InfluxDB 3 stores the WAL, snapshots/manifests, Parquet files, and catalog; this is the durable source of truth used by nodes during startup and queries.

This content applies to InfluxDB 3 Core and Enterprise. InfluxDB 1.x/2.x use the TSM architecture and separate backup workflows; do not apply the WAL/catalog/object-storage layout in this lesson directly to those generations.

After this lesson, you will be able to explain why the WAL, catalog, and snapshots/Parquet must be backed up together; distinguish data flushed to the WAL from snapshotted/compacted data; choose the right backup procedure for Core, Enterprise Parquet engine, and Enterprise upgraded storage engine; inspect backup sets; and understand recovery points.

## 1. Why Consistency Across All Three Components Matters

An InfluxDB 3 backup is a collection of objects with referential and sequential relationships:

- The catalog defines databases, tables, schemas, IDs, and metadata state.
- The WAL holds recent writes recorded durably that may not yet be snapshotted.
- Snapshots/manifests describe persisted data state and which Parquet files belong to that state.
- Parquet files store records organized for long-term storage and querying.

The catalog and snapshots/manifests tell the server which files belong to a recoverable database state. The WAL supplements this with recent writes not yet snapshotted. Backups must preserve the relationship among the catalog, WAL watermark, snapshots, and data files.

### 1.1. What Happens If One Component Is Missing?

| Missing or Version-Mismatched Component | Potential Consequence |
|---|---|
| Catalog older than data | New tables/databases or metadata do not appear; WAL/files may reference state unknown to the catalog |
| New catalog but missing WAL | Recent writes not yet snapshotted may disappear after restore |
| Snapshot copied without referenced Parquet | Metadata points to persisted data whose backing objects are gone |
| Parquet present without snapshot reference | Files may be excluded from recovered data; Core ignores Parquet files lacking snapshot references |
| WAL truncated or mixed from another timestamp | Can lose recent writes, replay wrong watermark, or yield state inconsistent with catalog |
| Catalog checkpoint and catalog logs not from the same set | Server may rebuild incomplete metadata or misorder changes |

An object store may contain intact bytes for every individual file, yet the backup remains inconsistent if files came from incompatible points in time. Per-object integrity does not guarantee whole-backup-set consistency.

### 1.2. Example of an Inconsistent Backup

Suppose an application creates database `factory`, table `temperature`, writes additional data, and the system subsequently creates a snapshot:

1. The catalog records table `temperature`.
2. The WAL receives new writes.
3. A snapshot is created and Parquet files are written to object storage.
4. The copy job captures the catalog before step 1, yet captures the snapshot and Parquet after step 3.

The result can be snapshots and data files representing a state not yet described by the backed-up catalog. Conversely, if the catalog is newer while WAL/snapshots are missed, the database may recover missing the corresponding writes.

Backup workflows must preserve both layout and referential relationships, not merely check that the destination directory exists.

## 2. Path of a Write in InfluxDB 3

Understanding the write path clarifies which data is safe to back up and which remains in memory.

```mermaid
flowchart TD
    A["Client sends write"] --> B["Validate and buffer write in RAM"]
    B --> C["Flush WAL to object storage"]
    C --> D["Queryable buffer"]
    D --> E["Snapshot / persistence"]
    E --> F["Parquet or storage files"]
    G["Catalog: metadata and state"] --- C
    G --- E
    G --- F
    H["Backup set"] --> G
    H --> C
    H --> E
    H --> F
```

### 2.1. In-Memory Write Buffer

InfluxDB validates incoming data and places writes into an in-memory buffer. At this stage, data is not yet guaranteed to exist in object storage. If the process or host fails before the buffer flushes, unpersisted writes can be lost.

Never treat an application-level write acceptance as proof that the data is present in a backup. You must know the server's acknowledgement configuration and flush state.

### 2.2. WAL Persistence

Under default settings described in InfluxDB 3 documentation, the write buffer flushes to the WAL roughly every second. The WAL is written to object storage so recent data survives restarts. After WAL persistence completes, data moves into the queryable buffer.

With `no_sync=false` (default), the server acknowledges writes only after the WAL is persisted. With `no_sync=true`, the server can respond before WAL persistence finishes. The latter lowers write latency but widens the data-loss window if a process or host fails.

Example invoking the write API with default durability:

```bash
curl --fail --show-error \
  "http://localhost:8181/api/v3/write_lp?db=sensors&no_sync=false" \
  --data-raw "temperature,site=plant-a value=26.4"
```

This example illustrates requesting acknowledgement after WAL persistence. In production, use HTTPS, proper tokens, and the deployment's exact endpoint.

When data durability is prioritized, keep `no_sync=false` for critical writes. Use `no_sync=true` only when the application explicitly accepts the risk of losing un-flushed writes.

### 2.3. Snapshots and Long-Term Storage

The WAL holds recent writes. Snapshots/persistence move data out of the WAL according to the storage engine's mechanism:

- On the Parquet engine, older data in the queryable buffer is persisted as Parquet files; snapshots describe the set of persisted files.
- On the Enterprise upgraded storage engine, the WAL transitions through snapshots and upgraded engine file generations, then the compactor organizes data into run sets.

The WAL tail is the newest slice of data still in the WAL and not yet persisted beyond it. Therefore, a write can already be durable in the WAL while not yet appearing in Parquet/compacted data.

| State | Meaning |
|---|---|
| Received in RAM | Validated and buffered only; not yet guaranteed durable |
| WAL flushed | WAL record exists in object storage; WAL must still be kept to recover un-snapshotted writes |
| Snapshotted/compacted | Data transitioned into storage state tied to snapshots/manifests and data files |

## 3. Role of the Catalog

The catalog is critical metadata for rebuilding a database. It holds structural and state information the server needs to know which database/table and node data objects belong to, and in what order catalog changes occurred.

Typical catalog components:

- **Catalog logs:** sequential records of catalog mutations.
- **Catalog snapshot/checkpoint:** aggregated catalog state up to a given sequence number, speeding up startup.
- **Cluster ID and node ID:** identify storage scopes and individual nodes; object paths are typically organized under these IDs.

During recovery, you cannot arbitrarily take a checkpoint from one time and pair it with logs or WAL from another. Checkpoints and logs must form a valid replayable history. Metadata must align with snapshots/manifests and the files they reference.

### 3.1. Catalog as Metadata Source of Truth

InfluxDB 3 Core and Enterprise use object storage as the source of truth for catalog state. The catalog write path uses conditional PUT (PUT-if-not-exists) to serialize catalog log writes. Nodes must immediately see objects written by other nodes.

This carries two operational consequences:

1. Never use an eventually consistent object store if it fails the semantics InfluxDB requires.
2. Never arbitrarily alter prefixes, cluster IDs, node IDs, or catalog layout during copy/restore.

### 3.2. Catalog Paths Change Across Versions

Catalog paths should not be hardcoded from an outdated guide. InfluxDB 3 has evolved catalog layouts across releases:

| Version Line | Paths/Formats to Watch |
|---|---|
| Before 3.4 | Legacy catalog used `catalogs/` and `_catalog_checkpoint` |
| 3.4 to 3.9 | Catalog v2 used `catalog/v2/logs/` and `catalog/v2/snapshot` |
| 3.10 onward | Catalog upgraded to v3; logs/snapshots reside under `catalog/v3/` inside the `catalog/` prefix |

Before upgrading, back up the exact catalog format of the running version. For example:

- Upgrading from 3.9.x to 3.10: save `catalogs/` and `_catalog_checkpoint` if using the legacy catalog format, or `catalog/v2/logs/` and `catalog/v2/snapshot` if already using catalog v2.
- Upgrading to 3.12 from 3.11.x: back up the entire `{prefix}/catalog/`, including catalog snapshots and logs under `catalog/v3/`. This is the data needed to roll back to 3.11.x.

The paths above are examples matching version milestones in upgrade documentation. Always check release notes and actual object-store layout before scripting.

### 3.3. Why Catalog Backups Need Dedicated Protection

An upgrade can change the catalog feature level or format. Older binaries may be unable to read the newer catalog even when Parquet and WAL remain intact. In that case, keeping a pre-upgrade catalog backup is required for rollback.

Catalog backups meant for format/feature-level rollback do not replace full data backups. Conversely, full data backups do not remove the need for a dedicated catalog rollback copy prior to one-way upgrades.

## 4. How Snapshots, WAL, and Parquet Files Reference Each Other

On the Parquet engine, snapshot files summarize the state of persisted Parquet files. Data resides under a folder structure organized by node, database, table, and date:

```text
<node_id>/
  _catalog_checkpoint
  catalog/
  wal/
  snapshots/
  dbs/
    <db>/
      <table>/
        <date>/
          *.parquet
  table-snapshots/
```

| Component | Role in Recovery |
|---|---|
| `wal/` | Writes flushed to the write-ahead log |
| `snapshots/` | Snapshots/manifests describing persisted data state |
| `dbs/` | Parquet files referenced by snapshots |
| `catalog/` and checkpoint | Metadata and catalog history needed to rebuild database structure |
| `table-snapshots/` | Per-table snapshots regenerable on server restart; not a mandatory Core backup component |

### 4.1. Snapshot References Matter More Than Seeing Parquet Files

During restore, the server uses snapshot references to determine which Parquet files belong to the recovered state. Parquet files lacking a snapshot reference can be ignored. Therefore:

- Do not copy `dbs/` without `snapshots/`.
- Do not copy `snapshots/` without the referenced Parquet files.
- Do not delete WAL merely because newer Parquet files exist; let the engine and backup workflow determine the watermark.
- Do not assume a Parquet directory is complete based solely on file counts or file timestamps.

### 4.2. WAL Retention and Recovery Point

The WAL can remain in object storage after flushing. Once data is snapshotted, the engine can clean up older WAL segments per WAL retention policy. Thus, if an older snapshot is backed up while its associated WAL was already deleted from the source prior to copying, data between that snapshot and the present state may be absent from the backup.

Core and Enterprise backup docs note that successful recovery reaches a consistent point matching the newest snapshot in the backup. Writes after that snapshot may be absent if their WAL was deleted. Parquet files lacking a snapshot reference are also ignored.

This is why snapshots, Parquet, and WAL must be backed up as a single set, while monitoring latency between writes, WAL flushes, and snapshots/compaction.

## 5. Object Storage Must Satisfy Consistency Semantics

InfluxDB 3 supports object-storage backends including filesystem/local directory, Amazon S3 and S3-compatible storage (such as MinIO), Azure Blob Storage, and Google Cloud Storage. Object-storage backup procedures do not apply to memory-based object stores. An S3 API-compatible store is not automatically compatible in consistency semantics.

### 5.1. Three Minimum Requirements

| Semantics | Requirement | Why It Matters |
|---|---|---|
| Strong read-after-write | `GET` immediately after a successful `PUT` must return the new object | Nodes must never read stale catalog/WAL versions after a successful write |
| Strong list-after-write | `LIST` immediately after a successful `PUT` must show the new key | Nodes must detect new objects when scanning catalog logs or WAL |
| Conditional PUT | PUT-if-not-exists must serialize concurrent creations of the same key; only one succeeds, others receive `AlreadyExists` | Prevents two writers from creating catalog log entries at the same sequence position |

If the backend violates these semantics, catalog split-brain, stale reads on node startup, or abnormal node-state warnings can occur.

### 5.2. Testing Object Storage Before Production Use

Before running InfluxDB on S3-compatible storage or MinIO:

1. Confirm the provider supports strong read-after-write and strong list-after-write.
2. Confirm conditional PUT provides semantics matching PUT-if-not-exists.
3. Verify endpoint, region, bucket/container, and credentials configuration.
4. Test with multiple nodes accessing the catalog concurrently.
5. Watch startup logs, catalog writes, and `AlreadyExists`, stale state, or node-state warning errors.

Do not validate solely by uploading a file and downloading it from the same client. That test does not prove conditional PUT or multi-node list consistency.

### 5.3. Distinguishing Primary Object Store and Backup Destination

The primary object store is where InfluxDB operates. The backup destination is where independent copies are stored. You may use the same provider, yet you should isolate buckets/containers/accounts or administrative scopes to reduce the risk of one deletion or compromised credential affecting both primary data and backups.

When copying backups, preserve cluster/node hierarchy and prefixes. Never flatten files, rename nodes, or merge two nodes into one directory.

## 6. Selecting Backup Procedures by Core, Enterprise, and Storage Engine

No single workflow applies to every InfluxDB 3 deployment.

| Product/Engine | Appropriate Backup Mechanism |
|---|---|
| InfluxDB 3 Core | No built-in backup/restore CLI; use manual object-storage copy procedure |
| InfluxDB 3 Enterprise, Parquet engine | Use manual copy procedure covering all nodes, compactor, and cluster catalog |
| InfluxDB 3 Enterprise, upgraded storage engine | Use `influxdb3 create backup` and `influxdb3 create restore` |

InfluxDB 3 Core currently still uses the Parquet engine. For Enterprise, new clusters from 3.11 use the upgraded storage engine by default; older clusters started on 3.10 or earlier continue using the Parquet engine after binary upgrades unless a storage engine upgrade has been run.

Never decide the engine based solely on the binary version number. Inspect the storage mode recorded in the catalog and the cluster's upgrade history.

## 7. InfluxDB 3 Core: Ordered Object Storage Copy

InfluxDB 3 Core lacks built-in backup/restore commands. Use the manual object-storage procedure published by InfluxData.

### 7.1. File Layout to Back Up

For Core, documented backup locations include:

| Relative Path | Contents |
|---|---|
| `<node_id>/_catalog_checkpoint` | Catalog checkpoint |
| `<node_id>/catalog/` | Catalog log |
| `<node_id>/wal/` | WAL files |
| `<node_id>/snapshots/` | Snapshot files |
| `<node_id>/dbs/` | Parquet files |
| `<node_id>/table-snapshots/` | Regenerable table snapshots; excluded from backup to save space |

Cross-check version-specific catalog formats in Section 3.2. If your running version uses a different catalog path, back up the actual active path and the path specified by release notes.

### 7.2. Recommended Backup Order

Copy sequentially:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

This order reduces the risk of a backup set having a catalog/checkpoint referencing data not yet copied. Perform during downtime or low load; copying while the database is active can yield an inconsistent set of files.

Local filesystem backup example:

```bash
NODE_ID="node0"
DATA_DIR="/var/lib/influxdb3"
BACKUP_DIR="/backup/influxdb3-20261207"
SOURCE="$DATA_DIR/$NODE_ID"
DEST="$BACKUP_DIR/$NODE_ID"

mkdir -p "$DEST"

# 1. Snapshot metadata
cp -a "$SOURCE/snapshots" "$DEST/"

# 2. Parquet data
cp -a "$SOURCE/dbs" "$DEST/"

# 3. WAL
cp -a "$SOURCE/wal" "$DEST/"

# 4. Catalog log
cp -a "$SOURCE/catalog" "$DEST/"

# 5. Catalog checkpoint last
cp -a "$SOURCE/_catalog_checkpoint" "$DEST/"
```

This is a structural command example for local filesystems, not a version-auto-detecting script. Replace `NODE_ID`, `DATA_DIR`, and `BACKUP_DIR` per deployment; confirm actual catalog paths before running. For S3, use the provider's copy/sync commands while preserving exact prefixes and the same order.

### 7.3. Restoring Core in Reverse Order

When restoring into a clean data directory or prepared target object store:

1. Stop InfluxDB 3 Core.
2. Restore the catalog checkpoint.
3. Restore the catalog directory/logs.
4. Restore the WAL.
5. Restore database/Parquet files.
6. Restore snapshots.
7. Verify ownership/permissions, node ID, and mounts.
8. Restart the server and verify databases/tables/queries.

Restore order reverses backup order:

```text
Backup: snapshots -> dbs -> wal -> catalog -> checkpoint
Restore: checkpoint -> catalog -> wal -> dbs -> snapshots
```

Restore overwrites target state. Never copy over an active data directory. If current state must be kept for investigation, snapshot/clone the destination before recovering.

### 7.4. Why Omit table-snapshots?

Core documentation notes `table-snapshots/` is overwritten periodically and regenerated on server restart. It can be excluded from backups to reduce size; including it does not break backups, though it is generally unnecessary.

## 8. Backing Up InfluxDB 3 Enterprise on Parquet Engine

The manual procedure applies to Enterprise clusters started on 3.10 or earlier that have not executed the storage engine upgrade.

### 8.1. Backups Must Include All Nodes and Compactor

Beyond catalog, WAL, snapshots, and Parquet files on each data node, Enterprise's Parquet engine has compactor state:

| Component | Role |
|---|---|
| `cs` | Compaction summary files |
| `cd` | Compaction detail files |
| `c` | Compactor generation details and Parquet files |
| `<cluster_id>/catalog/` | Cluster catalog logs |
| `<cluster_id>/_catalog_checkpoint` | Catalog checkpoint |
| `<cluster_id>/enterprise` | Enterprise configuration |
| License files | Commercial/trial/home license if present |

Do not back up a single ingest node and treat it as a cluster backup. Inventory all data node IDs and the compactor node ID.

### 8.2. Backup Order for Parquet Engine

Per Enterprise guidance:

1. Back up compactor directories `cs`, `cd`, `c`.
2. For all nodes (including the compactor), back up `snapshots/`, `dbs/`, `wal/`.
3. Back up cluster catalog and checkpoint.
4. Back up the `enterprise` file and license files if present.

Execute during downtime or low-load windows. Ensure all nodes and the compactor belong to the same backup window; never mix directories from different backup runs.

High-level copy logic example:

```text
BACKUP_PREFIX = backup timestamp

1. Copy compactor-node/cs
2. Copy compactor-node/cd
3. Copy compactor-node/c
4. For each data node and compactor node:
     copy node/snapshots
     copy node/dbs
     copy node/wal
5. Copy cluster/catalog
6. Copy cluster/_catalog_checkpoint
7. Copy cluster/enterprise
8. Copy cluster license files when present
```

This is an ordering checklist, not verbatim runnable commands. When implementing, pull node ID lists from your deployment inventory and cross-check release-specific documentation.

### 8.3. Restoring Enterprise Parquet Engine

Manual restore procedure:

1. Stop all Enterprise nodes.
2. Restore cluster catalog and checkpoint first.
3. Restore Enterprise configuration and license files.
4. Restore `snapshots/`, `dbs/`, `wal/` for all nodes.
5. Restore compactor `cs`, `cd`, `c`.
6. Reset file ownership for the user running InfluxDB.
7. Start data nodes first, compactor afterward.
8. Verify node states and data.

Restore order per Enterprise docs:

```text
catalog + checkpoint
    -> license/configuration
    -> all nodes: snapshots + dbs + wal
    -> compactor: cs + cd + c
    -> start data nodes
    -> start compactor
```

When restoring to a different object store, note that Enterprise licenses can be bound to object-store configurations and cluster IDs. Changing buckets/containers/accounts or file paths may require a new license; resolve license requirements before switching environments.

## 9. Backing Up InfluxDB 3 Enterprise on the Upgraded Storage Engine

With the upgraded storage engine, Enterprise provides built-in backup/restore via the `influxdb3` CLI and HTTP API.

### 9.1. Prerequisites

- Cluster has the upgraded storage engine enabled; new clusters use it by default from Enterprise 3.11.
- Older clusters must run the storage engine upgrade first.
- Run backup/restore on a node with the compactor role, including `mode=all` nodes.
- Authenticate with an admin token or admin user.
- Query-only nodes do not run backups; ingest-only nodes also lack the required backup endpoints.

On Parquet engine clusters, built-in backup endpoints return `404`. If encountering this error, verify storage mode before concluding the CLI is broken.

### 9.2. Creating a Full Backup

Example:

```bash
influxdb3 create backup --name base

# Check progress
influxdb3 status backup --name base

# List existing backups
influxdb3 show backups
```

`create backup` returns when the job starts, not when it finishes. Treat a backup as usable as a parent or recovery point only after `status backup` reports `completed`. If it reports `failed`, resolve the error and recreate the backup.

### 9.3. What Data Is Included in Backups?

Built-in backups record data persisted to object storage. Writes still in memory buffers and not yet flushed to the WAL are excluded from backups.

To minimize the un-backed-up write window:

- Keep `no_sync=false` for writes requiring durability.
- Ensure write acknowledgements occur after WAL persistence.
- Monitor snapshot/compaction progress and backup status.
- Never treat data residing solely in RAM as protected.

In Enterprise 3.12.3 and later, the compactor pauses file deletions while a backup runs so it does not delete objects the backup still needs to copy. If a backup terminates without completing, deletions resume after roughly five minutes. If the backup cannot renew its hold in object storage for four minutes, the backup fails with `backup hold lapsed`. Metric `influxdb3_compactor_backup_deletes_held` holds value `1` while deletions are held.

### 9.4. Incremental Backups

Incremental backups save only changes since the parent backup. Each incremental must specify `--parent`:

```bash
# Baseline full backup
influxdb3 create backup --name base
influxdb3 status backup --name base

# Create incremental only after base is completed
influxdb3 create backup --name inc-1 --incremental --parent base
influxdb3 status backup --name inc-1

# Continue chain once inc-1 is completed
influxdb3 create backup --name inc-2 --incremental --parent inc-1
influxdb3 status backup --name inc-2
```

Restoring from `inc-2` traverses the parent chain back to the full backup and produces a complete recovered state. You do not need to manually restore each incremental in order.

Important caveat: deleting an incremental with `--incremental` also deletes all dependent child incrementals. Deleting a parent backup can wipe out an entire chain of recovery points.

### 9.5. Built-in Restore Is a Point-in-Time Rollback

Example:

```bash
influxdb3 create restore --backup base
influxdb3 status restore

# Or restore from an incremental backup
influxdb3 create restore --backup inc-2
```

Restore runs asynchronously and applies in place on the running cluster; no restart is required under the current upgraded storage engine workflow. Only one restore may run cluster-wide at a time.

Restore is a rollback to a point in time, not a merge of old data into new data:

- The catalog is restored to the backup.
- Backup files are reinstated to the referenced state.
- The WAL is truncated to the backup watermark.
- Writes past the watermark are not replayed after restart.
- Some objects compacted after the backup may remain in object storage unreferenced by the restored catalog; they await garbage collection rather than immediate removal.

Current documentation also notes row-delete state files are not yet fully backed up; some row deletions may remain in effect after restore. When designing DR procedures, test this behavior on your active release.

### 9.6. Disaster Recovery to a New Object Store

With Enterprise built-in backups, disaster recovery to a new object store requires:

1. Creating an empty target object store.
2. Copying the backup directory `{cluster_id}/backups/{name}/` to the target object store.
3. Preserving the exact cluster ID and node IDs from the original deployment.
4. Verifying a license valid for the new object-store configuration.
5. Starting node(s) per deployment procedure.
6. Verifying catalog, tables, data, and queries.

Never copy a backup into a prefix already containing production data and assume restore will merge the two states.

## 10. Backing Up While Running: Limits of Manual Copies

A `sync` command on object storage does not create a transactional snapshot across catalog, WAL, snapshots, and Parquet. During the copy, compaction, snapshots, and WAL flushes continue modifying the object set.

Therefore:

- For Core or Enterprise Parquet engine manual procedures, prefer downtime or low-load windows.
- If forced to back up while active, adhere strictly to copy order and test restores; never assume the copy is point-in-time atomic.
- For Enterprise upgraded engine, use built-in backup commands so the engine coordinates backups with the compactor and file-deletion holds.
- Never run two manual backup jobs concurrently on the same prefix where they might mix files or overwrite results.

A backup job completes at the file-transfer level only when every required file is copied; a backup is trustworthy only after structural, completeness, and restore-test checks.

## 11. Versioning, Soft Delete, and Independent Backups

Object storage providers may support versioning, soft delete, or point-in-time recovery. These features help when accidentally deleting or overwriting individual objects, yet do not replace independent backups.

InfluxDB 3 primarily creates immutable Parquet files and rarely updates old objects. Versioning is therefore most useful when recovering a few accidentally deleted files. If many files are affected, restoring individual object versions is complex and makes referential integrity difficult to guarantee.

Recommendations:

- Maintain periodic backups in a separate bucket/container/account.
- Use short-term versioning if cost and retention policies allow.
- Set the shortest versioning retention that meets requirements; compaction creates new Parquet files and can multiply object versions rapidly.
- Restrict backup delete permissions; separate backup credentials from primary data-write credentials.
- Encrypt backup data and restrict access to catalog, WAL, and Parquet files.

Versioning rescues individual objects; periodic backups rebuild a consistent whole state. These two mechanisms address different incident classes.

## 12. Checking Consistency After Backup

After every backup, record run metadata and verify:

1. Backup ID/name, UTC timestamp, InfluxDB version, and storage engine.
2. Cluster ID and list of node IDs.
3. Backup command status is `completed` (for built-in Enterprise).
4. Catalog checkpoint and catalog logs compatible with the version are present.
5. Required WAL, snapshots, and data files exist for each node.
6. Compactor metadata is present if using Enterprise Parquet engine.
7. Required license/configuration files exist if restoring Enterprise.
8. No copy errors, object permission errors, checksum mismatches, or missing files occurred.
9. The backup is stored in an independent destination and readable when restore is needed.

### 12.1. Cross-Checking Manifests and Objects

For the Parquet engine:

- Verify snapshot references to Parquet files.
- Verify referenced files exist inside the backup.
- Retain the WAL matching the recovery point.
- Retain catalog/checkpoint matching nodes and cluster.

For the upgraded storage engine:

- Use the engine's backup/restore status.
- Keep complete manifest chains for incremental backups.
- Never delete an incremental parent while children still depend on it.
- Monitor backup holds and `backup hold lapsed` errors.

Never rely solely on object counts or total bytes to validate a backup. A backup missing its catalog or snapshots can still be huge yet completely unable to rebuild the database.

## 13. Restore Testing and Determining RPO/RTO

An untested backup is merely an assumption. Maintain a dedicated recovery environment to periodically restore and verify:

- The server starts with the proper catalog format.
- The catalog recognizes expected databases, tables, and schemas.
- WAL replay finishes with no unhandled errors.
- Snapshot references point to actual existing objects.
- Queries read data before and after the recovery point.
- Recent writes appear per RPO expectations.
- Enterprise node roles and the compactor operate normally.

**RPO (Recovery Point Objective)** is the maximum data loss tolerated by the organization. In InfluxDB 3, RPO depends on write acknowledgement (`no_sync`), WAL persistence, snapshots/compaction, backup timing, and WAL retention.

**RTO (Recovery Time Objective)** is the maximum allowed time to restore the service. RTO depends on object storage size, Parquet file/snapshot counts, catalog size, WAL replay, node count, and network throughput.

Measure RPO/RTO with real restore tests. Do not derive RTO solely from copy command runtime or backup creation duration.

## 14. Upgrading InfluxDB 3 and Catalog Rollback

Pre-upgrade backups must account for catalog formats, not just data:

| Upgrade Milestone | Action Required Before Upgrading |
|---|---|
| To 3.10 from legacy catalog | Back up exact catalog source: legacy `catalogs/` + `_catalog_checkpoint`, or catalog v2 `catalog/v2/logs/` + `catalog/v2/snapshot` |
| To 3.12 from 3.11.x | Back up the entire `{prefix}/catalog/`, including snapshots and logs under `catalog/v3/` |
| Enterprise Parquet to upgraded engine | Follow storage engine upgrade procedure; keep pre-migration backup and catalog rollback |

### 14.1. Why 3.10 and 3.12 Need Special Attention

InfluxDB 3.10 automatically upgrades the catalog format from v2 to v3 on first startup. After migration, 3.9.x and earlier binaries cannot read the new catalog. A pre-upgrade catalog backup is the documented rollback path.

InfluxDB 3.12 adds catalog records unreadable by 3.11.x binaries. Once the new feature level is committed to the catalog, 3.11.x refuses to load the catalog. This applies to both Core and Enterprise, even if the cluster does not use the new features.

Therefore, catalog backups must complete and be verified before starting the upgraded binary for the first time. Never wait until an upgrade fails before trying to extract the catalog from object storage.

## 15. Troubleshooting Matrix

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Node starts but lacks new databases/tables | Stale catalog backup or missing catalog logs | Compare checkpoint/log sequences and version-specific catalog paths |
| Queries missing recent writes | WAL not copied, `no_sync=true`, or WAL purged by retention | Check write acknowledgements, WAL objects, and snapshot watermark |
| Parquet files exist but queries miss them | Snapshots do not reference files or catalog misses state | Check snapshots/manifests and catalog; do not manually drop files into paths |
| Node reports stale catalog or split-brain | Object store lacks read-after-write/list-after-write/conditional PUT | Verify backend semantics and catalog logs |
| Core backup has folders yet restore is incomplete | Missing one of `snapshots`/`dbs`/`wal`/`catalog`/`checkpoint` | Verify complete file set and copy order |
| Enterprise backup command returns 404 | Cluster runs Parquet engine | Verify storage mode; use manual backup or planned storage engine upgrade |
| Enterprise backup command returns 503 | Command run against query-only node | Run on a node with the compactor role |
| Incremental backup creation fails | Parent backup not yet `completed` or wrong parent name | Check `status backup`, then pass exact `--parent` |
| After restore and restart, newer writes reappear | Older restore failed to truncate WAL to watermark or manual restore mixed newer WAL | Verify restore mechanism/version; use engine-appropriate point-in-time restore |
| Backup aborts with `backup hold lapsed` | Compactor could not renew file-delete hold in object storage | Check object-store availability/permissions and rerun backup |
| Enterprise license invalid after DR | Changed bucket/container/account/path or cluster ID | Check license binding and request matching license |
| Large backup cannot be recovered | Copied data files only, omitting matching catalog/snapshots/WAL | Inspect backup set structure and run restore test |

## 16. Practice Exercises

### Exercise A — Identifying Missing Components

A Core backup has `dbs/` and `wal/`, but lacks `snapshots/`. Why cannot this be treated as a valid backup?

**Answer:** Snapshots describe persisted Parquet file state and identify which files belong to the recovery point. Missing snapshots can prevent the server from recognizing Parquet data; having all physical files does not mean the data is referenced.

### Exercise B — Acknowledged Write Not Yet Snapshotted

A write using `no_sync=false` received an acknowledgement. No new Parquet snapshot has occurred yet. Can that write be recovered?

**Answer:** If WAL persistence completed, the write has a durable record in the WAL and can be replayed/recovered even before conversion to Parquet. The backup must preserve that WAL and required catalog. `no_sync=false` does not mean the write was snapshotted into Parquet.

### Exercise C — Choosing Enterprise Backup Method

A brand-new Enterprise cluster was created on 3.11 with no Parquet engine history. Should manual object copying or the backup CLI be used?

**Answer:** New clusters use the upgraded storage engine by default; use `influxdb3 create backup` on a node with the compactor role and admin authentication.

### Exercise D — Incremental Backup Chain

`base`, `inc-1`, and `inc-2` were created. Can `inc-1` be deleted while keeping `inc-2` as a standalone recovery point?

**Answer:** No. Deleting an incremental backup with `--incremental` deletes all dependent child incrementals. `inc-2` needs the parent chain to restore; never delete a chain link while still needing that recovery point.

### Exercise E — Object Store Eventual Consistency

An S3-compatible service uploads and downloads files normally, yet does not guarantee `LIST` shows an object immediately after `PUT`. Is it suitable for InfluxDB 3 object storage?

**Answer:** It cannot be assumed suitable. InfluxDB 3 requires strong list-after-write, strong read-after-write, and conditional PUT semantics. Lacking any of these can cause stale catalogs, split-brain, or node-state errors.

## 17. Consistent Backup Implementation Checklist

- [ ] Verified exact InfluxDB version, edition, and storage engine.
- [ ] Identified cluster ID, node IDs, and compactor node.
- [ ] Reviewed release-appropriate catalog layout; did not reuse paths from another version.
- [ ] Confirmed object store satisfies strong read-after-write.
- [ ] Confirmed object store satisfies strong list-after-write.
- [ ] Confirmed conditional PUT / PUT-if-not-exists.
- [ ] Confirmed write path uses `no_sync=false` for data needing durability.
- [ ] Kept WAL, snapshots/manifests, Parquet files, and catalog within the same backup set.
- [ ] Used exact copy order for Core or Enterprise Parquet engine.
- [ ] Used built-in backup CLI for Enterprise upgraded storage engine.
- [ ] Waited for backup status `completed` before creating incremental children.
- [ ] Protected incremental parents from accidental deletion.
- [ ] Backed up compactor files, Enterprise config, and licenses where required by procedure.
- [ ] Copied backups to an independent object store/account.
- [ ] Verified full object set and read permissions on the backup destination.
- [ ] Recorded backup ID, timestamp, version, engine, and recovery point.
- [ ] Conducted periodic restore tests.
- [ ] Measured RPO/RTO from real recovery outcomes.
- [ ] Backed up catalog prior to upgrades altering catalog format/feature level.

## 18. Official Documentation for Cross-Reference

1. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/) — object storage layout, copy/restore order, recovery expectations, and excluded files.
2. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/) — distinguishing Parquet engine vs. upgraded storage engine, built-in backup/restore, incremental backups, and multi-node manual backup.
3. [InfluxDB 3 Core — Durability internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/) — write buffer, WAL persistence, query availability, Parquet persistence, and WAL tail.
4. [InfluxDB 3 Enterprise — Durability internals](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/) — WAL, Parquet engine, upgraded storage engine, and compaction.
5. [InfluxDB 3 Core — Configure object storage](https://docs.influxdata.com/influxdb3/core/object-storage/) — strong read-after-write, list-after-write, and conditional PUT.
6. [InfluxDB 3 Enterprise — Configure object storage](https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/) — object-store semantics required by Enterprise.
7. [InfluxDB 3 Core — Upgrade guide](https://docs.influxdata.com/influxdb3/core/admin/upgrade/) — 3.10 catalog migration and catalog backup requirement before upgrading to 3.12.
8. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — storage engine upgrade, incremental backup, and point-in-time restore.
9. [InfluxDB 3 Enterprise — Write API](https://docs.influxdata.com/influxdb3/enterprise/write-data/http-api/v3-write-lp/) — `no_sync`, WAL persistence, and write acknowledgement.
10. [InfluxDB 3 Enterprise — Configuration options](https://docs.influxdata.com/influxdb3/enterprise/reference/config-options/) — WAL flush, snapshots, retention, and options renamed across releases.

**Remember:** The catalog tells InfluxDB which data to recognize and what structural state exists; the WAL holds recent writes; snapshots/manifests identify persisted data states; Parquet or storage files hold actual data. A backup is consistent only when these components are captured at the same recovery point and the object store satisfies InfluxDB's consistency semantics. Always select the procedure matching the storage engine, preserve ID/prefix layouts, and test restores before relying on backups during a real incident.
