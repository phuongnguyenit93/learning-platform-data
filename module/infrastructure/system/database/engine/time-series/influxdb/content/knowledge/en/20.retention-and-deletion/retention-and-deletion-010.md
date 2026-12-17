# Managing Expired Data in Backups and Object Storage

## Objective: Delete Expired Data Correctly While Preserving Recoverability

A database with 30-day retention does not mean every copy of old data automatically disappears after 30 days. Database retention governs live data served by InfluxDB; backups are point-in-time copies; object storage may retain old files, object versions, compaction files, or independent backups. Each layer has its own lifecycle.

To manage expired data accurately, distinguish four activities:

1. **Policy expiration:** data points pass the retention period and are no longer queried as valid data.
2. **Physical reclamation:** the engine drops shards/files or compacts to remove expired data from active storage.
3. **Retaining backups:** older backups can still contain data that has already expired in the source database.
4. **Cleaning object storage:** the object storage provider may keep objects, object versions, delete markers, or backups until lifecycle policies purge them.

This lesson belongs to the **Retention and Deletion** chapter of the `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` module. Scope covers InfluxDB OSS 1.x/2.x using TSM and InfluxDB 3 Core/Enterprise using Parquet or the upgraded storage engine. Commands, backup formats, and enforcement vary by generation; never apply one uniform procedure across all versions.

After this lesson, you can:

- Distinguish database/bucket/table retention from backup retention periods.
- Understand why expired data can still persist physically in object storage.
- Schedule backups and backup lifecycles without breaking live data.
- Recognize differences among Core, Enterprise Parquet, and Enterprise upgraded storage engine.
- Handle full/incremental backups according to dependency relationships.
- Distinguish retention cleanup from orphaned-file cleanup and compaction.
- Verify recoverability and confirm expired data has been processed across every layer.

## 1. Four Lifecycles That Do Not Sync Automatically

### 1.1. Live Data vs. Data in Backups

Suppose a sensor writes continuously, the database keeps 30 days, and the system creates nightly backups:

| Time | Running Database | Backup |
|---|---|---|
| Day 1 | Contains Day 1 data | Day 1 backup contains Day 1 data |
| Day 31 | Day 1 data has passed retention | Day 1 backup still contains Day 1 data |
| Day 60 | Old data continues being reclaimed by retention | Day 1 backup still exists unless backup lifecycle deletes it |

Retention does not retroactively rewrite already created backup files. If Day 1's backup remains in storage, it can still hold points already expired in the source database.

### 1.2. Distinguishing Logical and Physical State

| State | Queryable from Database? | Can Still Occupy Storage? |
|---|---|---|
| Within retention | Yes, unless excluded by other filters | Yes |
| Past retention, pre-physical cleanup | No per retention policy | Yes |
| Cleaned from active storage | No | Gone from active dataset, yet may exist in backups/versions/exports |
| Only in old backups | No in current database; may reappear on restore if policy does not filter | Yes |
| Old object version in versioned bucket | Not queried as current object | Yes, still billed for capacity |

Therefore, verifying that queries show no data is insufficient to conclude objects were removed from storage. Conversely, spotting an old object in a bucket is insufficient to conclude data is still queryable.

### 1.3. Three Policies to Configure Separately

- **Database retention:** how long InfluxDB retains active data.
- **Backup retention:** how long each full/incremental backup and accompanying metadata copy are kept.
- **Object version/lifecycle retention:** how long current objects, prior object versions, delete markers, or backup objects are kept per provider policy.

The three policies can carry different durations. For instance, detailed telemetry keeps 30 days, daily backups keep 14 days, monthly backups keep 13 months, and object versioning on the active bucket keeps only a short recovery window.

## 2. InfluxDB 1.x and 2.x: Retention by Shard Group

### 2.1. InfluxDB 1.x Uses Retention Policies

In InfluxDB 1.x, each database has one or more Retention Policies (RP). An RP governs retention duration, replication factor, and shard group duration. The default RP is typically `autogen` with infinite retention unless changed.

Example creating a 30-day RP:

```sql
CREATE RETENTION POLICY "rp_30d"
ON "telemetry"
DURATION 30d
REPLICATION 1
SHARD DURATION 1d;
```

Set the RP as default:

```sql
ALTER RETENTION POLICY "rp_30d"
ON "telemetry"
DEFAULT;
```

Inspect RPs and shards:

```sql
SHOW RETENTION POLICIES ON "telemetry";
SHOW SHARDS;
```

InfluxDB 1.x's retention service checks periodically; the default is 30 minutes and configurable via `[retention].check-interval`. If disabled via `[retention].enabled = false`, expired data is not automatically evicted on schedule.

### 2.2. InfluxDB 2.x Uses Bucket Retention

InfluxDB 2.x uses buckets as the unit for storage and retention. Each bucket has a retention period; the retention enforcement service checks every 30 minutes by default, adjustable via `storage-retention-check-interval`.

Bucket configuration can be inspected in the UI or CLI:

```bash
influx bucket list --org "factory"
```

When modifying retention, do not expect all old data to vanish instantly. InfluxDB 2.x drops **entire shard groups**, without slicing individual points from a shard group. Points older than retention remain queryable until retention enforcement drops the shard group containing them.

### 2.3. Why Can Data Persist Longer Than RP Duration?

Shard groups span their own time interval. By default, InfluxDB picks shard group duration from retention:

| Retention period | Default shard group duration |
|---|---|
| Under 2 days | 1 hour |
| 2 days to 6 months | 1 day |
| Over 6 months | 7 days |

For example, a bucket retains 30 days with a 1-day shard group duration. The service drops a group only when **the end of the whole group** (i.e., the entire span) lies outside the retention window; hence data can persist from the retention cutoff up to roughly one shard group duration plus the next enforcement check.

If retention is reduced from 90 days to 7 days while an active shard group has a 7-day or longer duration, the old group cannot be partially sliced. It must wait until the entire group span expires before being dropped.

### 2.4. Backfilling Can Prevent Shards from Being Dropped

InfluxDB 2.x drops only cold shard groups. If an application backfills points with old timestamps into a shard group already past retention, the shard group can turn active/hot and remain undeleted. Only after the shard returns to the cold state will the retention service drop the group on a subsequent check.

When disk does not shrink after shortening retention, check:

- Is the retention enforcement service enabled and running?
- Has the next check cycle passed?
- What is the current shard group duration?
- Were there backfills or late writes into old shards?
- Has the shard group transitioned to the cold state?

### 2.5. InfluxDB 1.x/2.x Backups Are Separate File Sets

InfluxDB 1.x uses `influxd backup`; InfluxDB 2.x uses `influx backup`. These commands produce backup file sets in a target directory. Database retention does not delete backup files created in another directory or backup bucket.

Key points for InfluxDB 1.x:

- `influxd backup` does not back up the WAL or in-memory cached data.
- Portable backups suit InfluxDB 1.5–1.13 and follow version compatibility docs.
- Backups with `-start`/`-end` select shards, not individual points. If a shard holds any point inside the requested interval, the entire shard can be included in the backup.
- Because backups are shard-based, restoring can bring back extra data outside the specified time range.

Example:

```bash
influxd backup -portable \
  -db telemetry \
  -rp rp_30d \
  /backup/telemetry-20261207
```

For InfluxDB 2.x:

```bash
influx backup /backup/telemetry-20261207 \
  -t "$INFLUX_TOKEN"
```

Verify syntax for your installed CLI version; 2.x CLI releases can differ in flags and backup options.

Once retention drops shards/bucket data at the source, old backups remain intact. Restoring an old backup can reintroduce old data into the target bucket/retention policy. Verify target retention and run post-restore checks instead of assuming backups were "cleaned" to match new retention.

## 3. InfluxDB 3 Core: Database Retention and Object Storage

### 3.1. Core Filters Expired Data Right at Query Time

InfluxDB 3 Core enforces database retention periods during query execution. Points with timestamps past retention are excluded from results even while corresponding Parquet objects remain in object storage.

Differences from 1.x/2.x:

- Core applies retention at the database level.
- Retention is set at database creation and **cannot be updated afterward**.
- If a different period is needed, you must create a new database with the desired retention and migrate data.
- Core has no table-level retention.
- Use `none` for infinite retention.

Example creating a 30-day database:

```bash
influxdb3 create database --retention-period 30d telemetry
```

Creating a non-expiring database:

```bash
influxdb3 create database --retention-period none audit
```

### 3.2. InfluxDB 3 Durations Differ from InfluxDB 1.x/2.x

InfluxDB 3 Core supports units:

| Unit | Meaning |
|---|---|
| `h` | Hour |
| `d` | Day |
| `w` | Week |
| `mo` | Fixed 30-day month |
| `y` | Fixed 365-day year |

Minutes (`m`) and seconds (`s`) are not supported for retention periods. The practical minimum is `1h`.

`0d` or `0h` marks data as expired immediately at query time. This is an important difference: in InfluxDB 1.x/2.x, `0d` typically denotes infinite retention. Never copy zero-retention values across generations.

### 3.3. Logical Expiration Does Not Mean Objects Are Deleted Instantly

Core's retention service reclaims physical data after data expires. During the window waiting for cleanup:

- Queries already exclude expired points.
- Parquet files may still persist in object storage.
- Bucket capacity may not shrink immediately at the retention cutoff.
- Backups taken during this window may still copy persisting files, depending on snapshots and backup procedures.

Thus, measure object storage usage and query metrics separately. Never use empty query results as proof that physical deletion is complete.

### 3.4. Core Has No Built-In Backup/Restore Commands

Per current Core documentation, Core provides no built-in backup/restore commands. Backups are performed by copying object storage following the documented structure and order.

Key directories/objects:

| Path | Role |
|---|---|
| `<node_id>/_catalog_checkpoint` | Catalog state checkpoint |
| `<node_id>/catalog/` | Catalog log |
| `<node_id>/wal/` | Write-ahead log |
| `<node_id>/snapshots/` | Snapshots describing persisted Parquet |
| `<node_id>/dbs/<db>/<table>/<date>/` | Parquet data files |
| `<node_id>/table-snapshots/` | Table snapshots regenerated on restart; optional in backup |

Recommended backup order:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

Run backups during downtime or low load. Copying objects while the database is active can yield an inconsistent backup if order is not respected. The recovery point is the latest consistent state snapshotted in the backup; writes after the snapshot may be missing if corresponding WAL segments were removed after the copy timestamp.

Files in `table-snapshots/` can be skipped per Core guidance because they are overwritten periodically and regenerated upon restart.

### 3.5. Restoring a Core Backup

Manual restore **overwrites existing data**. Stop Core before copying and verify the backup matches the node ID/bucket. Restore order is the reverse of backup order:

1. `_catalog_checkpoint`
2. `catalog/`
3. `wal/`
4. `dbs/`
5. `snapshots/`

After copying, restart the server and check logs, catalog, databases/tables, query cutoffs, and object references. Parquet files lacking snapshot references can be ignored by the engine; copying every object alone is therefore insufficient to prove a consistent restore.

### 3.6. Example Copying a Core Backup to a Separate Bucket

AWS CLI illustration; replace bucket names, node ID, and prefix for your environment:

```bash
NODE_ID="core-node-01"
SOURCE_BUCKET="influxdb-live"
BACKUP_BUCKET="influxdb-backups"
BACKUP_PREFIX="backup-2026-12-07"

aws s3 sync \
  "s3://$SOURCE_BUCKET/$NODE_ID/snapshots" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/snapshots/"

aws s3 sync \
  "s3://$SOURCE_BUCKET/$NODE_ID/dbs" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/dbs/"

aws s3 sync \
  "s3://$SOURCE_BUCKET/$NODE_ID/wal" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/wal/"

aws s3 sync \
  "s3://$SOURCE_BUCKET/$NODE_ID/catalog" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/catalog/"

aws s3 cp \
  "s3://$SOURCE_BUCKET/$NODE_ID/_catalog_checkpoint" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/_catalog_checkpoint"
```

This illustrates documented command structure, not an atomic snapshot script while a database is ingesting. Maintain exact order, verify exit codes, inspect object counts/sizes, and test restores in a test environment.

## 4. InfluxDB 3 Enterprise: Database and Table Retention

### 4.1. Database Retention Is the Default for Tables

Enterprise supports retention at two levels:

- Database retention is the default for tables in the database.
- Table retention overrides database retention for that table.

Example where database keeps 90 days yet `metrics` keeps 7 days:

```bash
influxdb3 create database --retention-period 90d factory

influxdb3 create table \
  --tags sensor_id,location \
  --retention-period 7d \
  --database factory \
  metrics
```

Table `metrics` expires after 7 days; other tables in `factory` inherit 90 days.

Conversely, a table can keep data longer than the database:

```bash
influxdb3 create database --retention-period 30d factory

influxdb3 create table \
  --tags device_id \
  --retention-period 1y \
  --database factory \
  audit_logs
```

`audit_logs` keeps one year; other tables inherit 30 days.

### 4.2. Updating Retention

Enterprise permits updating database retention:

```bash
influxdb3 update database \
  --retention-period 60d \
  factory
```

Set `none` to clear the limit and keep indefinitely:

```bash
influxdb3 update database \
  --retention-period none \
  factory
```

Notes per current documentation:

- Database retention can be updated after creation.
- Table retention currently cannot be updated after table creation; set only at creation.
- When both exist, table retention always takes precedence for that table.
- Changing database retention does not alter tables with custom overrides.

### 4.3. Checking Effective Retention

Where the CLI supports inspecting retention, run:

```bash
influxdb3 show retention
```

Output shows database, table, effective retention, and value source (table, database, or infinite). This is more reliable than reading old database creation scripts because tables may carry overrides.

### 4.4. Physical Cleanup in Enterprise

Retention is applied at query time so expired data does not appear in results. The retention enforcement service runs periodically to reclaim storage:

- Parquet files holding only expired data may be deleted.
- Files holding both expired and valid data may be compacted/rewritten to strip expired portions.
- When physical capacity shrinks depends on the retention schedule, compaction strategy, and ratio of expired data in files.

With the upgraded storage engine, retention sweeps coordinate with the compactor over run sets/compaction to purge old data. Enterprise documentation includes `--enable-retention` (enabled by default) for retention enforcement. When investigating stalled cleanup, verify this option and compactor status.

Do not assume every `.pt` file is deleted right at the cutoff. Query-time filtering and compactor cleanup are two separate steps. Release notes also cover fixes around retention sweeps and file index/generation details; check your deployed release before classifying a lingering object as a data leak.

## 5. InfluxDB 3 Enterprise Backups

### 5.1. Procedure Depends on Storage Engine

| Enterprise State | Backup Procedure |
|---|---|
| Upgraded storage engine (`.pt`) | Use built-in `influxdb3` backup/restore |
| Parquet engine, cluster initialized on 3.10 or earlier and un-upgraded | Manual object-storage backup in documented order |

Do not use upgraded-engine backup commands on legacy Parquet clusters. Upgraded-engine backup/restore endpoints do not exist on the Parquet engine; they may return `404` or service unavailable depending on endpoint/node.

### 5.2. Backing Up on the Upgraded Engine

Backup/restore commands require:

- Cluster already running the upgraded storage engine.
- Running commands on a node executing compaction, including `mode=all` nodes.
- Admin token or admin user.

Create a full backup:

```bash
influxdb3 create backup --name base
influxdb3 status backup --name base
```

Backups run asynchronously. Only create child backups once the parent backup reaches `completed` status.

Create an incremental chain:

```bash
influxdb3 create backup --name base
influxdb3 status backup --name base

influxdb3 create backup \
  --name inc-1 \
  --incremental \
  --parent base
influxdb3 status backup --name inc-1

influxdb3 create backup \
  --name inc-2 \
  --incremental \
  --parent inc-1
```

When restoring `inc-2`, InfluxDB follows the parent chain back to the full backup and builds a complete restore. You do not need to restore each link individually.

### 5.3. Backups Do Not Necessarily Capture the Latest Writes

Upgraded-engine backups capture data already persisted to object storage. Writes still in memory and not yet flushed to the WAL are excluded from the backup. To narrow the window of unpersisted data, retain default write behavior `no_sync=false`, meaning the server acknowledges writes after WAL persistence finishes.

In InfluxDB 3.12.3 and later, the compactor pauses file deletion while a backup runs so it does not delete files the backup still needs to copy. If the backup fails to complete, deletion resumes after roughly 5 minutes. If the backup fails to renew its hold in object storage, the job may fail with `backup hold lapsed`. Metric `influxdb3_compactor_backup_deletes_held` tracks hold state.

This is a compactor-level safeguard for those releases; it does not replace monitoring backup status and verifying backup completion.

### 5.4. Deleting Backups and Incremental Dependencies

List backups:

```bash
influxdb3 show backups
```

Check status:

```bash
influxdb3 status backup --name inc-2
```

Delete a backup:

```bash
influxdb3 delete backup --name base
```

For incremental backups, deleting an incremental parent with `--incremental` also deletes child incrementals depending on it:

```bash
influxdb3 delete backup \
  --name inc-1 \
  --incremental
```

The command above can delete both `inc-1` and `inc-2` in the example. Before deleting, map the backup chain and identify all restore points still needed. Never apply independent daily lifecycle expiration rules to incremental folders without accounting for parent/child dependencies.

### 5.5. Restore Is a Point-in-Time Rollback

Restore from full or incremental:

```bash
influxdb3 create restore --backup base

# Or restore from incremental; parent chain is handled automatically
influxdb3 create restore --backup inc-2

influxdb3 status restore
```

Restore is a rollback to the state at backup time, not an additive merge of old data into current state. Restore updates the catalog, files, and WAL watermark to prevent restarts from replaying rolled-back writes.

Restore does not necessarily clean up every object created after the backup immediately:

- Newer snapshots, Gen0, WAL PachaTree, and checkpoints may be removed during restore.
- Some run-set files compacted after the backup may remain in object storage while no longer referenced by the catalog post-restore.
- Unreferenced objects can be reclaimed afterward by garbage collection/orphan sweeps.

Current documentation warns that backups do not yet include row-delete state files in object storage and row-delete state may persist across a restore. This detail depends on version and storage engine; check release notes and test restores on a representative data copy. If deletion is legally or privacy-mandated, never treat backup/restore as proof data was permanently erased.

## 6. Enterprise Parquet Engine: Manual Backup

Enterprise clusters initialized on 3.10 or earlier that have not upgraded the storage engine still run the Parquet engine. For these clusters, manual backups must preserve the cluster catalog, node data, and compactor metadata.

Documented order:

1. Compactor node directories: `cs`, `cd`, `c`.
2. `snapshots`, `dbs`, `wal` of all nodes.
3. Cluster catalog, `_catalog_checkpoint`, and enterprise configuration files.
4. License files if present.

Execute during downtime or low load to minimize risk of an inconsistent copy. Never copy only `dbs`; snapshots, WAL, catalog, and compactor metadata depend on one another.

After copying, record:

- Cluster ID and all node IDs.
- Engine confirmed as Parquet and exact version.
- Backup start/end timestamps.
- Object counts and total sizes per prefix.
- Manifest/checksum verification results if storage tools support them.
- Test restore result in an isolated environment.

When restoring the Parquet engine, stop all nodes and restore in a dedicated order:

1. Cluster catalog and checkpoint.
2. Enterprise configuration and license files.
3. `snapshots`, `dbs`, and `wal` directories for all nodes.
4. Compactor directories `cs`, `cd`, and `c`.

Then start data nodes first, compactor node afterward. Restore overwrites current state; never target a bucket holding live data you must preserve.

## 7. Safe Object Storage Management

### 7.1. Never Apply Lifecycle Expiration to Active Data Prefixes

InfluxDB manages the lifecycle of data files, WAL, snapshots, catalog, and compaction. If you place an object lifecycle rule deleting objects after 30 days across the entire live bucket, the provider can delete files InfluxDB still references.

Prefixes requiring protection per engine layout:

| Prefix / Object Type | Lifecycle Owner |
|---|---|
| `node_id/wal/` | InfluxDB WAL/recovery |
| `node_id/snapshots/` | InfluxDB snapshot/persistence |
| `node_id/dbs/` | InfluxDB data files and retention/compaction |
| `cluster_id/catalog/`, checkpoint | InfluxDB catalog |
| Compactor run sets, indexes, generation details | InfluxDB compactor |
| Backup prefix in separate bucket/prefix | Organization backup retention policy |
| Object versions of live bucket | Object-store versioning policy, compatible with recovery needs |

Do not let cloud provider lifecycle rules delete current objects inside live prefixes simply because `LastModified` is old. Data files can be immutable yet still referenced by catalog/checkpoints.

### 7.2. Separate Backup Buckets or Prefixes

A simple, controllable layout:

```text
Bucket: influxdb-live
  └── <cluster-or-node-id>/...
      ├── catalog/
      ├── wal/
      ├── snapshots/
      ├── dbs/
      └── compactor files

Bucket: influxdb-backup
  └── <cluster-id>/backups/
      ├── daily-full-2026-12-01/
      ├── daily-full-2026-12-02/
      ├── monthly-full-2026-12/
      └── incremental-chains/
```

The backup bucket should have dedicated write permissions, restricted delete permissions, audit logging, and an independent lifecycle policy. Better yet, place it in a separate account/project from the live object store so a credential compromise or accidental delete cannot wipe both source and backups.

### 7.3. Backup Lifecycles Must Respect Dependencies

Example backup retention:

| Backup Type | Illustrative Policy | Notes |
|---|---|---|
| Daily full | Keep 14 days | Deletable upon expiry if no child incrementals need keeping |
| Weekly full | Keep 8 weeks | Serves weekly recovery |
| Monthly full | Keep 13 months | Serves long-term audit/reconciliation |
| Incremental | Keep until entire chain expires | Never delete parent while children are still needed |
| Object versions | 1–2 days or as needed | Short incident recovery window; does not replace backup |

These are example policies, not InfluxDB defaults. Choose according to RPO, RTO, legal requirements, cost, and actual restore capability.

When using incremental backup chains:

- Record the root full backup and entire parent/child relationship.
- Delete a chain only once every restore point in the chain passes retention.
- Never allow lifecycle rules to delete a parent while incremental backups still depend on it.
- Prefer InfluxDB Enterprise's backup delete command to update manifests/chain metadata accurately.
- If using external object lifecycles, verify whether the backup catalog is updated accordingly; never delete files directly based solely on creation date.

### 7.4. Object Versioning, Soft Delete, and Backups

Object versioning/soft delete can help recover overwritten or accidentally deleted objects. Core/Enterprise docs suggest a short versioning window, typically 1–2 days, as a secondary safeguard.

However, versioning is not backup:

- It resides in the same object storage system and can suffer the same account/bucket outage.
- Compaction creates new objects over time; version counts and costs can climb.
- Deleting current objects leaves noncurrent versions that still incur capacity charges.
- When huge numbers of objects are deleted, restoring individual versions can be impractical.

Therefore, use versioning for short recovery windows and periodic backups to a separate bucket/account for long-term recoverability.

### 7.5. Distinguishing Retention Cleanup from Orphaned-File Cleanup

In InfluxDB 3 Enterprise 3.12 with the upgraded storage engine, an orphaned-file cleanup mechanism (orphan sweep) exists:

- Runs only on the primary compactor.
- Finds compacted output files no longer referenced by published checkpoints or active jobs.
- Never treats WAL, catalog, ingest snapshots, import staging, compactor leases, or checkpoints as deletion candidates.
- Runs every 7 days by default.
- Default grace period is 24 hours; values below 6 hours are raised to 6 hours.
- `dry-run` records candidates to the audit trail only; `armed` places confirmed candidates into the delete queue.
- Audit trail is retained for 7 days by default.
- Sweep pauses while a restore is running.

Example config reporting candidates only:

```bash
influxdb3 serve \
  --compactor-sweep-mode dry-run
```

Inspect sweep runs:

```bash
influxdb3 debug sweep list
influxdb3 debug sweep report
influxdb3 debug verify-references
```

`verify-references` checks whether objects referenced by the latest checkpoint still exist. This is useful after incidents, migrations, or cleanup operations.

Orphan sweep **differs from retention**:

- Retention deletes data past business retention windows.
- Orphan sweep deletes compaction files no longer referenced by published state.
- Backup lifecycle deletes backups past their retention window.

Never escalate privileges or widen orphan sweep prefixes as a backup lifecycle substitute. Nor manually delete suspected orphan objects without verifying with InfluxDB tools.

## 8. Expired Data in Backups: What Happens on Restore?

### 8.1. Old Backups Can Reintroduce Expired Data

Example:

1. Day 1 creates backup `base`, containing Day 1 data.
2. Database has 30-day retention.
3. Day 45, Day 1 data has expired and is filtered from queries.
4. Backup `base` still holds Day 1 data.
5. Restoring `base` into an environment lacking matching retention can cause Day 1 data to reappear.

Before restoring an old backup:

- Verify the target database/table retention period.
- Check whether retention is stored in backup metadata or needs reconfiguration.
- For InfluxDB 3 Core, create the target database with matching retention because Core forbids editing retention post-creation.
- For Enterprise, check database retention and table overrides.
- For InfluxDB 1.x/2.x, verify RP/bucket retention and shard group duration.
- After restoring, query to check the cutoff and monitor retention enforcement/physical cleanup.

### 8.2. Backups Are Not Copies Scrubbed to New Retention

If retention is shortened from 90 days to 30 days, backups created prior to the change can still contain 90 days of data. For backups to match the new period:

1. Wait for database retention to apply and clean up at the source per engine rules.
2. Create a new backup from the verified state.
3. Verify the new backup via test restore and cutoff query.
4. Retain older backups per approved policy, then delete with the appropriate tool upon expiration.

Never manually edit backup files or delete selected Parquet/TSM objects inside a backup to "filter" data. Doing so can corrupt manifests, checkpoints, shard metadata, or recovery structures.

### 8.3. Data Deletion Mandates and Recoverability Are Two Distinct Goals

In some workflows, the requirement is not merely making data unqueryable, but purging it from every copy after a set period. In that case, control:

- Active running databases.
- Full and incremental backups.
- Backup copies in other buckets/accounts.
- Object versions and soft-delete retention.
- Parquet/CSV exports, analytics copies, or staging copies.
- Restore test environments and DR replicas.

If a backup remains within a legal hold or mandatory retention period, enforce access controls, encryption, and restore procedures so deleted data is not accidentally restored into production. Once backup retention ends, delete the full chain/related versions using approved procedures.

## 9. Expired Data Management Playbook

### Step 1 — Identify Generation and Storage Engine

Record:

- InfluxDB 1.x, 2.x, or 3.x.
- Core or Enterprise.
- Whether InfluxDB 3 Enterprise uses Parquet or the upgraded storage engine.
- Exact server and CLI versions.
- Object storage provider, bucket, prefix, and node/cluster ID.

Never run upgraded-engine backup/cleanup commands on legacy Enterprise Parquet.

### Step 2 — Determine Effective Retention

| Version | Verify |
|---|---|
| 1.x | `SHOW RETENTION POLICIES`, `SHOW SHARDS`, retention service config |
| 2.x | Bucket retention and `storage-retention-check-interval`; inspect shard groups |
| 3 Core | Database retention at creation; Core forbids updates afterward |
| 3 Enterprise | Database retention, table overrides, retention enforcement, and engine state |

Do not rely solely on old design docs; inspect actual database/bucket/table configurations.

### Step 3 — Identify Logically Expired Data

Choose UTC cutoff bounds calculated from point timestamps. Compare:

- Latest queryable data.
- Oldest queryable point.
- Query over range past retention.
- Count of objects/files spanning the corresponding time range.

In InfluxDB 3, query-time retention filtering must be accounted for even when objects have not been deleted yet.

### Step 4 — Wait for or Inspect Physical Cleanup

For 1.x/2.x, check the retention service and shard group cold state. For 3.x, check retention enforcement, compactor, and engine-appropriate cleanup status. Compare object storage usage over multiple measurements rather than concluding from a single listing.

For Enterprise upgraded engine 3.12, use orphan sweep tools solely to verify unreferenced files; do not mistake them for confirming retention reclaimed all expired data.

### Step 5 — Inventory Backups

Create a minimum inventory:

| Field | Example |
|---|---|
| Backup name | `daily-20261207` |
| Type | Full / Incremental |
| Parent | `daily-20261206` |
| Created/completed | UTC timestamp |
| Cluster/version | `prod-cluster`, version |
| Storage engine | Parquet / upgraded |
| Retention end date | Date eligible for deletion |
| Restore test | Pass/Fail and test date |

For incrementals, store the parent graph. For manual object-store backups, record cluster/node ID, prefix, and file ordering.

### Step 6 — Delete Backups with the Appropriate Tool

- Enterprise upgraded engine: use `influxdb3 delete backup`; for incrementals, check child chains.
- Core: manage separate backup prefixes created by copy workflows; delete an entire backup only after verifying the exact directory/prefix and expired retention.
- Legacy Enterprise Parquet: manage manual object-storage copies as complete backup sets.
- InfluxDB 1.x/2.x: manage external backup file-set directories via backup storage policies.

Never delete files inside the live bucket to clean up backups. Never delete a partial subset of files within a backup set.

### Step 7 — Verify Post-Cleanup

- Remaining backups have complete manifests/parent chains.
- Expired backup objects are removed from the backup bucket or transitioned to archive per policy.
- Object versions/noncurrent versions are handled per defined timelines.
- Live object prefixes still contain every object referenced by catalogs/checkpoints.
- A representative backup can be restored into an isolated environment.
- Post-restore, retention cutoffs and access permissions remain accurate.

## 10. Common Troubleshooting Matrix

| Symptom | Cause | Resolution |
|---|---|---|
| Queries show no data yet bucket remains large | Retention filters at query time; physical cleanup unfinished | Monitor retention service/compactor and file cleanup |
| Lowered retention yet old data remains in 1.x/2.x | Enforcement runs periodically; whole shard group must expire | Check check interval, shard group duration, and cold state |
| Backfilling old data prevents shard deletion | Shard group turned active/hot | Wait for shard to cool and check enforcement cycle |
| Old backups still hold expired points | Backups are independent copies, not rewritten by new RP | Set a separate backup lifecycle |
| Restore brings old data back | Backup taken before cutoff or target lacks matching retention | Verify and apply proper retention pre/post restore |
| Live bucket shrinks unexpectedly | Lifecycle rule deleted objects InfluxDB still references | Stop deletion rule, check checkpoints/manifests, restore from backup |
| Incremental backup fails to restore | Parent or child chain deleted out of order | Inspect graph and use chain-aware `delete backup` command |
| Deleting parent wiped more backups than expected | Incremental delete with `--incremental` removes descendants too | Inventory chain before deleting |
| Enterprise backup fails to run | Running Parquet engine or invoked on query-only/ingest-only node | Confirm upgraded engine and invoke on compactor node |
| Backup missing latest writes | Writes not yet persisted to object storage/WAL when backup started | Check `no_sync`, backup status, and write durability |
| Restore leaves many objects in bucket | Objects compacted post-backup are no longer catalog-referenced, awaiting GC | Check restore state and orphan sweep; don't delete manually |
| Orphaned files keep occupying space | Compaction job failed or orphan sweep hasn't run | Use `debug sweep report` and `verify-references` |
| Orphan sweep flags unexpected candidates | Grace/capture window or object-store state needs review | Run `dry-run`, inspect audit trail before setting `armed` |
| Versioned bucket does not shrink after delete | Noncurrent object versions are still kept | Check separate version lifecycle |
| Backup copy inconsistent | Copied objects while server active or wrong order | Follow official backup order, prefer downtime/low load |
| Cannot restore 1.x backup to exact time range | Backup selects whole shards, not slicing individual points | Check shard intervals and extra data that may restore |

## 11. Practice Exercises and Answers

### Exercise A — Distinguishing Three Milestones

A database has 30-day retention. A full backup is taken on Day 1 and remains in the backup bucket on Day 45. Is Day 1 data still in the backup?

**Answer:** Likely yes. Database retention does not alter previously created backups. Apply a separate backup lifecycle and verify backup contents as needed.

### Exercise B — Why Has Capacity Not Dropped?

InfluxDB 2.x bucket retention was reduced from 90 days to 7 days, yet disk still holds old data.

**Answer:** The retention service runs every 30 minutes by default; it drops entire shard groups rather than slicing points. Old shard groups may still cover unexpired ranges or remain hot from backfilling. Check the service, shard group duration, and cold state.

### Exercise C — Choosing InfluxDB 3 Configuration

A Core database was created with `30d` retention. Two weeks later, ops wants to change it to `7d`.

**Answer:** Core does not permit updating retention after database creation. Create a new database with `7d` and migrate data according to plan.

### Exercise D — Deleting Incremental Backups

The backup chain is `base → inc-1 → inc-2 → inc-3`. You want to delete `inc-1` and all child backups depending on it.

**Answer:**

```bash
influxdb3 delete backup \
  --name inc-1 \
  --incremental
```

This command deletes `inc-1` along with `inc-2` and `inc-3`. Run only after confirming those restore points no longer need to be kept.

### Exercise E — Choosing Object Lifecycle

A bucket used for InfluxDB 3 Core contains `wal/`, `snapshots/`, `catalog/`, and `dbs/`. Should a rule be set to delete all objects after 30 days?

**Answer:** No. Those objects belong to the storage engine's lifecycle; deleting by object age can cause data loss or prevent the database from starting/recovering. Create a separate backup bucket/prefix and apply lifecycles only to verified backup sets.

### Exercise F — Orphan Sweep vs. Retention

One `.pt` file is no longer referenced by any checkpoint. Another file is still referenced yet contains points past retention. Are the two handled by the same mechanism?

**Answer:** Not necessarily. Orphan sweep handles unreferenced compaction files; retention enforcement/compaction handles policy-expired data. Inspect each state with the proper engine tools.

## 12. Production Checklist

- [ ] Documented InfluxDB version, edition, and storage engine.
- [ ] Identified effective retention for every database/bucket/table.
- [ ] Understood 1.x/2.x retention drops shard groups, not individual points.
- [ ] Accounted for backfills/hot shards and enforcement intervals.
- [ ] Distinguished query-time retention from physical deletion in InfluxDB 3.
- [ ] Set Core database retention correctly at creation since it cannot be edited later.
- [ ] Checked Enterprise table retention overrides.
- [ ] Set independent backup retention policy separate from database retention.
- [ ] Inventoried full/incremental backup chains and parent graphs.
- [ ] Deleted backups only after expiration and when no dependent children remain.
- [ ] Used official object copy order for Core backups.
- [ ] Included compactor, node data, catalog, and checkpoints in Enterprise Parquet backups.
- [ ] Created Enterprise upgraded backups on compactor nodes and confirmed `completed` status.
- [ ] Verified whether backups capture needed latest writes.
- [ ] Prevented object lifecycles from deleting live InfluxDB prefixes.
- [ ] Maintained separate duration and budget for object versioning/soft delete.
- [ ] Ran orphan sweep in `dry-run` to review before enabling `armed` if needed.
- [ ] Distinguished orphan cleanup from retention and backup deletion.
- [ ] Tested restores verifying cutoffs, metadata, and queryability.
- [ ] Established procedures for handling expired data in backups under legal deletion mandates.

## 13. Official Reference Documentation

1. [InfluxDB 3 Core — Data retention](https://docs.influxdata.com/influxdb3/core/reference/internals/data-retention/) — database retention, duration, `none`, zero-duration, and immutable post-create limit.
2. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/) — object layout, copy/restore order, recovery expectations, versioning, and periodic backups.
3. [InfluxDB 3 Enterprise — Data retention](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/data-retention/) — database/table retention, precedence, and physical deletion.
4. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/) — full/incremental backup, restore, dependency chains, Parquet manual backup, and object storage.
5. [InfluxDB 3 Enterprise — Backup and restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/) — list/delete backups, asynchronous jobs, and status.
6. [InfluxDB 3 Enterprise — Orphaned file cleanup](https://docs.influxdata.com/influxdb3/enterprise/admin/orphaned-file-cleanup/) — orphan sweep, grace period, `dry-run`, audit, and verifying references.
7. [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — `enable-retention`, compactor, and orphan-sweep options.
8. [InfluxDB OSS v2 — Data retention](https://docs.influxdata.com/influxdb/v2/reference/internals/data-retention/) — retention enforcement service and interval.
9. [InfluxDB OSS v2 — Shards and shard groups](https://docs.influxdata.com/influxdb/v2/reference/internals/shards/) — shard-group deletion, cold shards, and backfills.
10. [InfluxDB OSS v2 — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/) — `influx backup` and backup file sets.
11. [InfluxDB 1 OSS — Back up and restore](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/) — portable/legacy backup, shard-based time-range backup, and WAL/cache limits.
12. [InfluxDB 1 OSS — Frequently asked questions](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently_encountered_issues/) — shard group duration and retention enforcement timing.
13. [InfluxDB OSS v2 — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/) — `storage-retention-check-interval`, 30-minute default.
14. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — fixes related to retention sweeps, file index cleanup, backup/restore, and compactor.

**Takeaway:** database retention does not automatically delete already created backups. InfluxDB 1.x/2.x reclaim shard groups by RP/bucket; InfluxDB 3 filters expired data at query time before reclaiming physically via retention/compaction. Backups and object versions have separate lifecycles. Never apply lifecycle expiration to live InfluxDB prefixes; use a dedicated backup bucket, manage incremental chains in order, and verify both restores and cleanup before concluding expired data has been completely purged.
