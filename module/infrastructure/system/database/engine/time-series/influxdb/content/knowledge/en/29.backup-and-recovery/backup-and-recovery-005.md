# Backing Up InfluxDB 3 by Engine, Product, and Supported Guidance

> **Chapter:** Backup and Recovery  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Selecting and executing the right backup/restore workflow for InfluxDB 3 Core, InfluxDB 3 Enterprise on the Parquet engine, or Enterprise on the upgraded storage engine. Focuses on object storage layout, backup/restore ordering, full/incremental backups, catalog, WAL, snapshots, compactor files, recovery testing, and version compatibility.

## 1. Purpose of Backup and Recovery

Backups create a dataset usable for recovery after hardware failure, accidental deletion, object-store corruption, operator error, or failed upgrades. Recovery is the process of returning the service and data to a defined consistent state. A completed backup command does not prove the system is recoverable; only a test restore with data verification validates the recovery path.

Backup planning should tie to two objectives:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, typically measured as time from the recovery point to the incident.
- **RTO (Recovery Time Objective):** maximum time to restore the service to an operational level.

For example, a 15-minute RPO means the organization accepts losing at most about 15 minutes of data; a 2-hour RTO means the goal is bringing the service back within 2 hours. These are business objectives, not default guarantees provided by InfluxDB.

Do not choose a backup interval solely by data size. Factor in object copy time, data churn rate, retention, restore time, node count, catalog size, and object-store throughput.

## 2. Choosing the Right Workflow by Edition and Storage Engine

This is the first decision. InfluxDB 3 has distinct procedures; never use a single command or copy order across all deployments.

| Product / Engine | Supported Procedure | Notes |
| --- | --- | --- |
| InfluxDB 3 Core | Manual object-storage backup/restore | Core has no built-in backup/restore commands |
| InfluxDB 3 Enterprise — Parquet engine | Manual object-storage procedure | For clusters initialized on 3.10 or earlier that have not run storage engine upgrade |
| InfluxDB 3 Enterprise — upgraded storage engine | Built-in `influxdb3` backup/restore CLI and API | Must run on a node with compaction role and admin authentication |

New Enterprise clusters default to the upgraded storage engine from 3.11 onward. Older clusters initialized on 3.10 or earlier continue using the Parquet engine until running the storage engine upgrade with `--upgrade-pacha-tree`. Upgrading the binary does not automatically migrate an existing cluster to the new engine.

Before backing up, record the full version, edition, storage engine, node ID of each node, cluster ID, nodes with the compactor role, object store provider, bucket/container, prefix, and credential mechanism used to read/write backups.

If the engine cannot be identified, stop before choosing a procedure. Using the wrong procedure can omit the catalog, node files, or compactor metadata.

## 3. What Needs to Be Protected

### 3.1. Data Files and Metadata

InfluxDB 3 stores data and metadata in object storage. Depending on engine, key components include:

| Component | Role | Why Backup Is Needed |
| --- | --- | --- |
| Catalog checkpoint | Metadata checkpoint state | Rebuilds a consistent catalog state |
| Catalog logs | Records metadata changes | Restores databases, tables, schemas, and node states |
| WAL | Holds writes persisted to the write-ahead log | Preserves data newer than snapshots |
| Snapshots | Metadata/set of persisted files | Identifies which Parquet files or snapshots to read |
| Database files | Parquet files or upgraded engine files | Holds time-series data |
| Compactor state | Compaction summary/detail, generation, and run metadata | Needed for Enterprise Parquet-engine clusters |
| License/config files | Enterprise license and config in object storage layout | Needed to rebuild the cluster with valid product/licensing |

### 3.2. Core and Parquet Engine Layout

In Core, each node has a root prefix:

~~~text
<node_id>/
  _catalog_checkpoint
  catalog/
  wal/
  snapshots/
  dbs/
    <database>/<table>/<date>/
      *.parquet
  table-snapshots/
~~~

The `table-snapshots/` directory is recreated on server restart and is optional in backups. Core documentation recommends excluding it to reduce backup size. Core components to retain are `snapshots`, `dbs`, `wal`, `catalog`, and `_catalog_checkpoint`.

### 3.3. Enterprise Parquet Engine Layout

Enterprise Parquet engine adds cluster-level metadata and compactor node directories:

~~~text
<cluster_id>/
  _catalog_checkpoint
  catalog/
  enterprise
  commercial_license        # if present
  trial_or_home_license     # if present

<node_id>/
  snapshots/
  dbs/
  wal/

<compactor_node_id>/
  cs/                       # compaction summary
  cd/                       # compaction detail
  c/                        # generation detail and Parquet files
~~~

Enterprise Parquet backups must include compactor directories (`cs`, `cd`, `c`), data from all nodes, cluster catalog/checkpoint, and existing license files. Copying only `dbs/` is insufficient to recover the cluster.

### 3.4. Upgraded Storage Engine

The Enterprise upgraded engine introduces WAL, snapshots, Gen0, run sets, checkpoints, and `.pt` files. The built-in backup engine manages relationships across files and checkpoints. Do not write custom scripts copying only a few `.pt` prefixes and treat that as a consistent backup; use the supported backup/restore CLI/API.

## 4. Consistency Rules and Backup Timing

A backup must represent a readable state. With manual object-storage backups, copying prefixes individually while the server continuously writes can yield a set of files from disparate points in time.

Practices:

1. Schedule backups during downtime or low-load windows if possible.
2. For manual restore/backup needing strict consistency, use a maintenance window and stop the service/cluster per engine procedure.
3. For Enterprise upgraded engine, use built-in backups on the compactor node; never substitute manual copying of files managed by the compactor.
4. Preserve exact node IDs, cluster ID, and prefix layouts in the copy.
5. Record start/end timestamps, engine, version, backup ID/name, object count, and total bytes.

Object storage used by InfluxDB 3 must satisfy the consistency semantics the product relies on: strong read-after-write, strong list-after-write, and conditional PUT. A copy stored on a backend lacking these semantics can suffer missing new objects or an inconsistent catalog.

## 5. InfluxDB 3 Core: Manual Backup

### 5.1. Key Limitations

InfluxDB 3 Core does not provide built-in backup/restore commands. Backups are performed by copying object-storage files in the documented order. This procedure applies to filesystem, S3/S3-compatible (such as MinIO), Azure Blob Storage, and Google Cloud Storage; it does not apply to memory-based object stores.

Documentation recommends executing during downtime or low-load periods to reduce the risk of inconsistent backups. In Core, recovery returns to a consistent point corresponding to the newest snapshot present in the backup.

### 5.2. Backup Order

Copy in this exact order:

1. `node_id/snapshots/`
2. `node_id/dbs/`
3. `node_id/wal/`
4. `node_id/catalog/`
5. `node_id/_catalog_checkpoint`

This is the backup order, not the restore order. During restore, follow the reverse order described in Section 6.

### 5.3. Backing Up from Filesystem

Shell example for a Core node using a local data directory:

~~~bash
NODE_ID="node0"
DATA_DIR="/var/lib/influxdb3"
BACKUP_DIR="/backup/influxdb3-core-20261207"

mkdir -p "$BACKUP_DIR/$NODE_ID"

# 1. Snapshots
cp -a "$DATA_DIR/$NODE_ID/snapshots" "$BACKUP_DIR/$NODE_ID/"

# 2. Parquet database files
cp -a "$DATA_DIR/$NODE_ID/dbs" "$BACKUP_DIR/$NODE_ID/"

# 3. WAL
cp -a "$DATA_DIR/$NODE_ID/wal" "$BACKUP_DIR/$NODE_ID/"

# 4. Catalog logs
cp -a "$DATA_DIR/$NODE_ID/catalog" "$BACKUP_DIR/$NODE_ID/"

# 5. Catalog checkpoint
cp -a "$DATA_DIR/$NODE_ID/_catalog_checkpoint" "$BACKUP_DIR/$NODE_ID/"
~~~

Replace `NODE_ID`, `DATA_DIR`, and backup paths with deployment values. This illustrative script does not stop the service itself; operators must coordinate a maintenance window and stop/freeze writes per deployment procedure before copying if strict consistency is required.

### 5.4. Backing Up from S3

Example copying to a separate backup bucket:

~~~bash
NODE_ID="node0"
SOURCE_BUCKET="influxdb-primary"
BACKUP_BUCKET="influxdb-backups"
BACKUP_PREFIX="core-20261207"

# 1. Snapshots
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/snapshots/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/snapshots/"

# 2. Database files
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/dbs/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/dbs/"

# 3. WAL
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/wal/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/wal/"

# 4. Catalog
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/catalog/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/catalog/"

# 5. Catalog checkpoint
aws s3 cp "s3://$SOURCE_BUCKET/$NODE_ID/_catalog_checkpoint" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/_catalog_checkpoint"
~~~

Do not pass `--delete` in routine backup sync commands. Each backup run should have its own prefix, restricted write permissions, and explicit retention so one misconfigured run cannot delete older backups.

### 5.5. Verifying the Copy

After copying:

- Confirm all five components exist under the backup prefix.
- Compare object counts and total bytes per directory.
- Record timestamp, node ID, backup prefix, and provider error logs.
- Verify read permissions from the recovery principal, not just write permissions of the backup job.
- Execute a test restore onto a separate bucket/data directory.

Matching object counts and total bytes is a preliminary check, not a substitute for restore testing.

## 6. InfluxDB 3 Core: Manual Restore

### 6.1. Restore Order

Restore in the following order, reversing the backup order:

1. `_catalog_checkpoint`
2. `catalog/`
3. `wal/`
4. `dbs/`
5. `snapshots/`

### 6.2. Filesystem Procedure

Restore overwrites existing data. Always verify the exact backup and target before taking action.

1. Stop InfluxDB 3 Core via systemd, Docker, or active orchestration.
2. Confirm the exact node ID and data directory.
3. Prepare an empty target or data area cleared per the restore plan.
4. Copy files in order: checkpoint, catalog, WAL, dbs, snapshots.
5. Restore ownership/permissions for the user running InfluxDB.
6. Restart Core and verify health, databases/tables, and queries.

Example copying into a dedicated filesystem target:

~~~bash
NODE_ID="node0"
BACKUP_DIR="/backup/influxdb3-core-20261207/$NODE_ID"
DATA_DIR="/srv/restore/influxdb3"
TARGET="$DATA_DIR/$NODE_ID"

mkdir -p "$TARGET"

# 1. Catalog checkpoint
cp -a "$BACKUP_DIR/_catalog_checkpoint" "$TARGET/"

# 2. Catalog
cp -a "$BACKUP_DIR/catalog" "$TARGET/"

# 3. WAL
cp -a "$BACKUP_DIR/wal" "$TARGET/"

# 4. Database files
cp -a "$BACKUP_DIR/dbs" "$TARGET/"

# 5. Snapshots
cp -a "$BACKUP_DIR/snapshots" "$TARGET/"

# Set owner to the service account used by this deployment
chown -R influxdb:influxdb "$TARGET"
~~~

This example copies into an isolated target area. Replacing a production data directory must follow a deployment runbook; never run `rm -rf` or delete object-store prefixes without verifying the target and having a recovery plan.

### 6.3. Restoring into Object Storage

When restoring from S3, copy the backup into a prepared target bucket/prefix while preserving the node ID and directory layout. Stop Core before replacing objects. If the target bucket holds current data, handle old data per a dedicated runbook; do not mix backup files with newer objects without understanding the semantics.

### 6.4. Recovery Point and Potential Data Loss

Successful recovery returns to a consistent point matching the newest snapshot in the backup. Data written after the snapshot may be lost if the corresponding WAL was removed after backup time. Parquet files not referenced by a snapshot are ignored during recovery.

Therefore, a Core backup does not guarantee that every recently acknowledged write exists in the manual copy. Check persistence/WAL timing and pick backup windows aligned with RPO.

### 6.5. Table Snapshots and Object Versioning

The `table-snapshots/` directory is recreated on restart and does not require backup. Omitting it reduces bytes transferred and copy time.

Object versioning or soft delete can help recover accidentally deleted objects over a short period, but does not replace periodic backups to a separate bucket/account. Versioning can raise costs as compaction generates new Parquet files; set a short retention aligned with recovery goals.

## 7. InfluxDB 3 Enterprise on Parquet Engine: Manual Backup

### 7.1. When to Use?

Use the manual procedure when an Enterprise cluster was initialized on 3.10 or earlier and has not executed the storage engine upgrade with `--upgrade-pacha-tree`. That cluster remains on the Parquet engine even if the binary was upgraded to a newer version.

The procedure differs from Core because the cluster has a cluster ID, multiple data nodes, a compactor node, compactor files, and license/config files.

### 7.2. Backup Order

Per Enterprise documentation, copy in order:

1. Compactor node directories: `cs/`, `cd/`, `c/`.
2. All node directories: `snapshots/`, `dbs/`, `wal/`.
3. Cluster `catalog` and `_catalog_checkpoint`, along with the `enterprise` file.
4. License files if present: `commercial_license`, `trial_or_home_license`.

Do not omit the compactor node from the per-node backup list; this node holds both regular node data and dedicated compactor directories.

### 7.3. File Matrix to Back Up

| Prefix | File/Directory | Scope |
| --- | --- | --- |
| `compactor_node_id/` | `cs/`, `cd/`, `c/` | Compactor node only |
| `node_id/` | `snapshots/`, `dbs/`, `wal/` | All data nodes and compactor node |
| `cluster_id/` | `catalog/`, `_catalog_checkpoint`, `enterprise` | Cluster metadata/config |
| `cluster_id/` | `commercial_license`, `trial_or_home_license` | If files exist |

### 7.4. Example Copying from S3

Example using variables for cluster, compactor, and data nodes:

~~~bash
CLUSTER_ID="cluster-a"
COMPACTOR_NODE="compactor-01"
SOURCE_BUCKET="influxdb-enterprise"
BACKUP_BUCKET="influxdb-backups"
BACKUP_PREFIX="enterprise-parquet-20261207"

# 1. Compactor directories
for DIR in cs cd c; do
  aws s3 sync "s3://$SOURCE_BUCKET/$COMPACTOR_NODE/$DIR/" \
    "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$COMPACTOR_NODE/$DIR/"
done

# 2. Snapshots, dbs, wal for every data node and compactor
for NODE_ID in ingest-01 query-01 query-02 "$COMPACTOR_NODE"; do
  for DIR in snapshots dbs wal; do
    aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/$DIR/" \
      "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/$DIR/"
  done
done

# 3. Cluster catalog and enterprise configuration
aws s3 sync "s3://$SOURCE_BUCKET/$CLUSTER_ID/catalog/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$CLUSTER_ID/catalog/"
aws s3 cp "s3://$SOURCE_BUCKET/$CLUSTER_ID/_catalog_checkpoint" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$CLUSTER_ID/_catalog_checkpoint"
aws s3 cp "s3://$SOURCE_BUCKET/$CLUSTER_ID/enterprise" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$CLUSTER_ID/enterprise"

# 4. Copy license files if present in the source
# Run each command only when the corresponding source object exists.
aws s3 cp "s3://$SOURCE_BUCKET/$CLUSTER_ID/commercial_license" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$CLUSTER_ID/"
aws s3 cp "s3://$SOURCE_BUCKET/$CLUSTER_ID/trial_or_home_license" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$CLUSTER_ID/"
~~~

Adjust the node list to match the real cluster. The two license copy commands are optional; run each only when the corresponding source object exists. Do not add catch-all error suppression that might mask permission errors. This example does not replace stopping/freezing writes and inspecting cluster health; execute during downtime or low load per documentation.

## 8. Enterprise Parquet Engine: Manual Restore

### 8.1. Restore Order

Manual restore overwrites current data. The documented order is:

1. Cluster catalog and checkpoint.
2. License files.
3. `snapshots/`, `dbs/`, `wal/` across all nodes.
4. `cs/`, `cd/`, `c/` on the compactor node.

### 8.2. Operational Sequence

1. Stop all Enterprise nodes via orchestration; confirm no nodes remain running.
2. Confirm exact cluster ID, compactor node ID, node list, and backup prefix.
3. Prepare a clean target object store/prefix or target data directory per runbook.
4. Restore catalog checkpoint, catalog, and `enterprise` config.
5. Restore license files if present.
6. Restore `snapshots`, `dbs`, and `wal` for all nodes.
7. Restore compactor directories `cs`, `cd`, `c`.
8. Start data nodes first, then start the compactor node in documented order.
9. Verify node state, database/table visibility, queries, and ingest.

Do not start the cluster when only a subset of nodes has been restored. Cluster metadata and data-node files must belong to the same backup point.

### 8.3. Target and Node Identity Notes

Preserve the exact cluster ID and node IDs from the backup. When moving to a new object store, use a dedicated target bucket/prefix and preserve the layout. Do not change node identities during a manual restore; changing identities is a separate migration task, not a normal backup/restore step.

## 9. Enterprise Upgraded Storage Engine: Built-in Backup

### 9.1. Prerequisites

Built-in CLI backup/restore is available only when the cluster uses the upgraded storage engine. New clusters have this engine by default; older clusters must run the storage engine upgrade first.

Commands must execute against a node with the compactor role, including `mode=all` nodes. Query-only nodes return `503 Service Unavailable`; ingest-only nodes return `404`. An admin token or admin user is required.

Never use `influxdb3 create backup` for Core or for Enterprise still running the Parquet engine. For Parquet engine, use the manual object-storage procedure in the preceding section.

### 9.2. Creating a Full Backup

~~~bash
influxdb3 create backup --name base-20261207
~~~

If `--name` is omitted, Enterprise generates a UTC timestamp-based name. The command returns when the backup starts, which does not mean it has completed. Existing backup names are not overwritten unless `--force` is passed.

Check status:

~~~bash
influxdb3 status backup --name base-20261207
influxdb3 show backups
~~~

Mark a backup ready only when status is `completed`. If status is `in_progress`, continue polling; if `failed`, inspect the error and resolve it before creating dependent incremental backups.

### 9.3. Creating Incremental Backups

Incremental backups capture only changes since the parent backup, saving time and space compared to full backups:

~~~bash
# Create a full backup first
influxdb3 create backup --name base
influxdb3 status backup --name base

# Create incremental only after parent is completed
influxdb3 create backup --name inc-1 --incremental --parent base
influxdb3 status backup --name inc-1

# Continue a chain after each parent is completed
influxdb3 create backup --name inc-2 --incremental --parent inc-1
influxdb3 status backup --name inc-2
~~~

When restoring from `inc-2`, the CLI traverses the parent chain back to the base full backup and performs a complete restore; you do not need to restore each link manually.

### 9.4. Managing Backups

| Command | Purpose |
| --- | --- |
| `influxdb3 show backups` | List backups |
| `influxdb3 status backup --name NAME` | View backup status |
| `influxdb3 cancel backup --name NAME` | Cancel an in-progress backup |
| `influxdb3 delete backup --name NAME` | Delete a backup |
| `influxdb3 delete backup --name NAME --incremental` | Delete an incremental backup and all dependent child incrementals |

Exercise extreme caution with `--incremental` during deletion: deleting a link can delete all child backups in the chain. Retention policies must understand parent/child relationships and preserve required base full backups.

### 9.5. What Data Is Included?

Built-in backups capture data persisted to object storage. Writes still in memory and not yet flushed to the WAL are not included in the backup.

To reduce the unprotected data window:

- Keep the default write behavior `no_sync=false`, where the server acknowledges writes only after WAL persistence finishes.
- Do not enable `no_sync=true` for data requiring recovery guarantees without evaluating the durability trade-off.
- Review ingest rate and WAL/persistence behavior before starting a backup.

Starting in 3.12.3, the compactor pauses file deletions while a backup runs to prevent deleting files the backup still needs to copy. If a backup terminates abnormally, deletions resume after roughly 5 minutes. If the backup fails to renew the backup hold in object storage for 4 minutes, the backup aborts and reports `backup hold lapsed`. Metric `influxdb3_compactor_backup_deletes_held` reads `1` while file deletions are held.

## 10. Enterprise Upgraded Engine: Restore and Rollback

### 10.1. Starting a Restore

~~~bash
influxdb3 create restore --backup base-20261207
influxdb3 status restore
influxdb3 show restores
~~~

To restore from an incremental backup, pass the name of the final incremental; the system traverses the parent chain automatically:

~~~bash
influxdb3 create restore --backup inc-2
influxdb3 status restore
~~~

Restore runs asynchronously on a live cluster without requiring a restart. Only one restore may run cluster-wide at a time; concurrent restore requests receive `409` conflict. Monitor until status finishes or fails.

### 10.2. Restore Is a Point-in-Time Rollback

Restore does not merge backup data into current data. It returns the catalog and data to the backup point:

- The catalog is restored and backup files are copied back.
- The WAL is truncated to the backup watermark so subsequent restarts do not replay rolled-back writes.
- Newer transient/pre-compaction artifacts such as PachaTree snapshots, Gen0 files, PachaTree WAL, and newer compactor checkpoints are removed.
- Post-backup compacted run-set files and their indexes may remain in object storage unreferenced by the restored catalog; they await garbage collection rather than immediate deletion.
- Compactor delete queues newer than the restored checkpoint are discarded so stale cleanup tasks do not delete files still needed by the restored state.

Consequently, restore makes post-backup data disappear from logical database state, though not every newer object is immediately purged from the bucket.

### 10.3. Row-Delete State Limitation

Current documentation notes that backups do not yet capture row-delete state files in object storage. As a result, some row deletions may persist after restore. When exact restoration of deleted-row state is required, verify this caveat for your version and test restore on a workload with deletes before promoting the runbook to production.

### 10.4. Canceling and Monitoring

~~~bash
influxdb3 status restore
influxdb3 show restores
~~~

The CLI provides a `cancel restore` command to abort an in-progress restore. Check `--help` for your exact CLI version to confirm the restore identifier flag. Cancel only after assessing cluster state and consequences; never auto-cancel just because a restore runs long. Check progress, object-store throughput, compactor health, and logs first.

## 11. Enterprise API for Automation

The backup/restore CLI is simple for manual operations. For automation, Enterprise exposes an API:

| Action | Endpoint |
| --- | --- |
| List backups | `GET /api/v3/enterprise/backup` |
| Start full backup | `POST /api/v3/enterprise/backup` |
| View a backup | `GET /api/v3/enterprise/backup/:name` |
| Start restore | `POST /api/v3/enterprise/restore` |
| List restores | `GET /api/v3/enterprise/restore` |
| View restore by ID | `GET /api/v3/enterprise/restore/:id` |
| Cancel restore | `DELETE /api/v3/enterprise/restore/:id` |

The API requires an admin/operator token or admin user and the upgraded storage engine on a compactor node. Starting a backup/restore returns an asynchronous acknowledgement; automation must poll status until `completed` or `failed` rather than treating `HTTP 202 Accepted` as completion.

The backup API currently supports full backups. Incremental chains are managed via the CLI per current documentation. CLI status output is human-readable; if JSON automation is required, use the API and poll the response schema.

## 12. Disaster Recovery to a New Object Store

The Enterprise upgraded engine supports disaster recovery by copying the backup directory `cluster_id/backups/name/` to an empty object store, using the same cluster ID and node IDs as the original deployment, and restarting the node(s) per documentation.

Requirements to preserve:

- Use the exact cluster ID and node IDs.
- The destination object store must be provisioned separately to avoid mixing with old data.
- Copy the exact backup directory and internal layout.
- Ensure credentials, endpoint, region, and network policies are configured for the new cluster.
- After startup, verify node state, license, catalog, databases/tables, and queries.

Do not treat this as a cluster identity migration. Changing cluster ID/node ID or topology requires a separate migration procedure.

**Enterprise license note:** licenses are bound to the full object store configuration and cluster ID, not solely the bucket name. For S3, bindings may include endpoint, bucket, region, and cluster ID; for Azure, storage account, container, and cluster ID; for GCS, base URL, bucket, and cluster ID; for filesystem, exact path and cluster ID. Restoring to a different bucket, account, endpoint, or cluster can invalidate the existing license. Pre-request/provision a DR license for the target configuration and contact InfluxData Support when migrating to a different storage account or cluster.

## 13. Version Compatibility and Pre-Upgrade Backups

### 13.1. Upgrading to 3.10

First startup on InfluxDB 3.10 automatically upgrades the catalog format from v2 to v3. Binaries 3.9.x and earlier cannot read the new catalog. Before upgrading, back up the catalog prefix and `_catalog_checkpoint`; restoring them is the rollback path back to 3.9.x.

If the cluster uses the upgraded storage engine, new `.pt` files are likewise unreadable by 3.9.x. Do not back up only the catalog and assume new data files remain backward-compatible.

### 13.2. Upgrading to 3.12

InfluxDB 3.12 introduces catalog records unreadable by 3.11.x binaries. Once the new feature level is committed to the catalog, a cluster cannot roll back merely by restarting the 3.11.x binary.

Before upgrading:

1. Back up the entire `catalog/` prefix, including catalog snapshots and logs under `catalog/v3/`.
2. Retain the backup until confirming rollback is no longer needed.
3. Record version, engine, node list, and backup ID.
4. Test restoring the catalog backup in a staging environment if rollback capability is mandatory.

This applies to both Core and Enterprise.

### 13.3. Storage Engine Upgrade

Running `--upgrade-pacha-tree` on a legacy Parquet Enterprise cluster converts it to the upgraded storage engine. Before migration, create a backup using the exact Parquet manual procedure and verify restorability. Once the engine changes, never reuse the Parquet manual backup procedure on the upgraded state; use built-in backup/restore.

## 14. Designing a Backup Policy

A practical policy combines full backups, incremental backups (if using Enterprise upgraded engine), retention, and isolated copies:

| Component | Decision to Specify |
| --- | --- |
| Backup cadence | Daily, weekly, or aligned to RPO |
| Full backup | Baseline anchor for incremental chains |
| Incremental cadence | Change-capture frequency between full backups |
| Retention | Number of days/weeks/months to retain backups |
| Offsite copy | Separate bucket/account/region |
| Immutability | Object lock or delete-prevention permissions if supported by provider |
| Encryption | In transit and at rest; separate key management |
| Access | Separate privileges for backup creation, backup reading, and backup deletion |
| Verification | Check status, object counts/bytes, and checksums if applicable |
| Restore drill | Schedule for restore drills and measuring actual RTO |

Object versioning, soft delete, replication, and provider point-in-time recovery are supplemental safeguards. They do not replace independent backups: replication can replicate corrupted data or accidental deletions.

## 15. Backup Validation and Restore Drills

### 15.1. Backup Validation

After each run:

- Backup job status is `completed`, not merely `started`/`in_progress`.
- Recorded backup name/ID, start and completion times, engine/version, backup point, and cluster/node IDs.
- File count, total bytes, and object listing align with job output.
- Both the backup principal and restore principal have required permissions.
- Copies reside in a separate bucket/account per design.
- Incremental backups have an existing parent that has `completed`.
- No link in the backup chain with dependent incrementals has been deleted.

### 15.2. Restore Validation

Rehearse in an isolated environment:

1. Select a backup aligned with RPO target.
2. Prepare a target matching engine/version and object-store type.
3. Restore using the Core, Enterprise Parquet, or Enterprise upgraded engine procedure.
4. Check service health and node state.
5. Check databases/tables/schemas and query representative time ranges.
6. Compare row/point counts or aggregates against expected data.
7. Record newest visible data and any data lost relative to the incident timestamp.
8. Measure duration from restore start until application queries/writes succeed.
9. Record errors, timings, and manual steps, and update the runbook.

### 15.3. Actual RPO/RTO Metrics

Actual RPO is measured as the difference between the newest queryable data timestamp after restore and the incident timestamp. Actual RTO is measured from recovery activation until applications confirm database readiness.

Do not treat backup copy duration as RTO. RTO also includes incident decisions, credential provisioning, standing up object store/cluster, copy/restore, catalog recovery, startup, validation, and traffic cutover.

## 16. Troubleshooting Runbook

### 16.1. Backup Failed

1. Read errors from CLI/API and server logs.
2. Confirm exact engine and that the node holds the compactor role if using built-in Enterprise backup.
3. Verify admin token/user, object-store permissions, quotas, and networking.
4. On Enterprise 3.12.3+, check the backup hold; `backup hold lapsed` indicates failure to renew the hold within the required window.
5. Do not mark the backup successful; fix root cause and rerun with an appropriate name/prefix.

### 16.2. Restore Missing Databases/Tables

1. Verify cluster ID, node IDs, and backup name.
2. Check whether catalog checkpoint/catalog belong to the same backup.
3. Verify the exact restore order for the engine.
4. Verify object-store consistency and read permissions.
5. Check version compatibility with catalog feature level.
6. Inspect startup/restore logs before re-copying or deleting objects.

### 16.3. Newest Data Missing

Cross-check snapshot timestamp, WAL watermark, and backup completion. With Enterprise built-in backups, writes still in memory and un-flushed to WAL are excluded from backup. With Core manual backups, post-snapshot data can be missing if the corresponding WAL is no longer in the copy.

Never splice WAL from another backup into an older catalog/snapshot. Components must belong to the same recovery point.

### 16.4. Unable to Downgrade After Upgrade

Check catalog feature level. For 3.12, rolling back to 3.11.x requires restoring the pre-upgrade catalog backup. For 3.10, catalog v3 is incompatible with 3.9.x and earlier binaries. Do not merely swap binaries and restart on the newer catalog.

## 17. Lab: Creating a Backup and Restoring with Verification

This lab uses a test environment, separate object storage, and synthetic data. Never run overwriting restores against production.

### Step 1 — Identify the Deployment

Record edition, version, storage engine, object-store provider, cluster ID, node IDs, and compactor node. Select one of the three procedures: Core manual, Enterprise Parquet manual, or Enterprise upgraded CLI.

### Step 2 — Generate Test Dataset

Write telemetry into a database/table over a known time range. Run aggregate queries to save baseline row counts and min/max timestamps.

### Step 3 — Create Backup

- Core: copy `snapshots`, `dbs`, `wal`, `catalog`, `checkpoint` in exact order.
- Enterprise Parquet: copy compactor dirs, all node dirs, cluster catalog/checkpoint, and license files.
- Enterprise upgraded: create a full backup via CLI, poll status until `completed`; then create an incremental backup and confirm the parent chain.

### Step 4 — Verify the Backup

Record backup name/prefix, object count, total bytes, completion timestamp, and version. Test reading the backup with the restore principal.

### Step 5 — Prepare an Isolated Target

Create an empty target filesystem or object store using node/cluster identities per procedure. Never use an active production bucket as a lab target.

### Step 6 — Restore

Follow the exact manual restore order or run `influxdb3 create restore --backup NAME` on the Enterprise upgraded engine. Monitor status until completion.

### Step 7 — Verify Data

Confirm databases/tables appear, baseline time range is queryable, newest timestamp aligns with the recovery point, and applications read data normally.

### Step 8 — Measure RPO/RTO

Record backup timestamp, restore start time, query-ready time, and newest post-restore data timestamp. Calculate actual RPO/RTO.

### Step 9 — Report

Build a summary table containing edition/engine, backup method, backup size, duration, restore duration, RPO, RTO, missing data, errors encountered, and runbook improvements.

## 18. Production Checklist

- [ ] Correctly identified InfluxDB 3 Core vs. Enterprise.
- [ ] For Enterprise, identified Parquet engine vs. upgraded storage engine.
- [ ] Verified version, cluster ID, node IDs, and compactor node.
- [ ] Avoided using built-in Enterprise backup on Core or Parquet engine.
- [ ] Core manual backup copies in exact order: `snapshots`, `dbs`, `wal`, `catalog`, `checkpoint`.
- [ ] Core restore copies in exact order: `checkpoint`, `catalog`, `wal`, `dbs`, `snapshots`.
- [ ] Enterprise Parquet backup includes `cs`, `cd`, `c`; all nodes' `snapshots`/`dbs`/`wal`; cluster `catalog`/`checkpoint`; and license files.
- [ ] Enterprise Parquet restore stops all nodes and follows exact restore order.
- [ ] Enterprise upgraded backup runs on a compactor node with admin authentication.
- [ ] Full backup reaches `completed` before creating incremental children.
- [ ] Incremental chains are preserved intact; chain deletions evaluate parent/child dependencies.
- [ ] Understood that backups capture persisted data only; writes not yet flushed to WAL may be excluded.
- [ ] Write durability setting `no_sync=false` evaluated.
- [ ] On 3.12.3+, monitored backup holds and related metrics.
- [ ] Backed up catalog prior to 3.10/3.12 upgrades per rollback requirements.
- [ ] Backups reside in a separate bucket/account with retention and access controls.
- [ ] Did not treat versioning/replication as a substitute for independent backups.
- [ ] Scheduled periodic restore drills on an isolated target.
- [ ] Measured RPO/RTO via real restores.
- [ ] Assigned owners and runbooks for backup failures, restore failures, and rollbacks.

## 19. Official Documentation for Verification

1. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): object layout, manual backup/restore order, recovery expectations, and object versioning.
2. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): choosing procedures by engine, CLI backup/restore, incremental chains, and manual Parquet procedure.
3. [InfluxDB 3 Enterprise — Backup and restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/): automation endpoints, asynchronous status, and access permissions.
4. [InfluxDB 3 Enterprise — Storage engine](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/storage-engine/): upgraded storage engine and Parquet engine.
5. [InfluxDB 3 Enterprise — Upgrade](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade/): catalog compatibility, upgrades, and rollback caveats.
6. [InfluxDB 3 Core — Upgrade](https://docs.influxdata.com/influxdb3/core/admin/upgrade/): catalog format changes and pre-upgrade backups.
7. [InfluxDB 3 Enterprise — Durability internals](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/durability/): write acknowledgement, WAL, and persistence.

**Remember:** Select the backup procedure based on actual edition and storage engine. Core uses manual object-storage copies; Enterprise Parquet uses a manual procedure adding compactor and cluster files; Enterprise upgraded engine uses built-in CLI/API. A backup is valuable only once completed, preserving catalog/data relationships, and verified via test restore in an isolated environment.
