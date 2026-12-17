# Rehearsing Backup, Restore, and Completeness Reconciliation

> **Chapter:** End-to-End Practice. **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. This lab simulates a data-loss incident, creates a backup using each InfluxDB generation's native mechanism, restores it into an isolated environment, and proves recovered data matches an independent set of expectations. Success does not stop at exit code zero from backup/restore commands: the system must be queryable with accurate time ranges, tags/fields, point counts, and aggregates.

A backup holds operational value only after the team has tested restoring it. An existing file, a zero exit code, or a syncing replica does not prove data can be restored intact. Drills must validate the entire chain: identifying recovery points, protecting artifacts, provisioning a compatible target, restoring, verifying data, measuring RPO/RTO, and recording evidence.

## 1. Learning Objectives

After this lab, you will be able to:

1. Distinguish backups, snapshots, replicas, exports, and archives.
2. Design a backup/restore drill with clear scope, recovery point, and acceptance criteria.
3. Determine RPO, RTO, and actual recovery points.
4. Build a time-series fixture with independent expected values for post-restore validation.
5. Back up and restore InfluxDB 1.x using the portable backup format.
6. Back up and restore InfluxDB OSS 2.x using `influx backup` and `influx restore`.
7. Handle token hashing introduced in InfluxDB OSS 2.9.0 and later.
8. Distinguish OSS restore workflows from InfluxDB Cloud (TSM).
9. Perform InfluxDB 3 Core backups/restores via object storage in consistency order.
10. Distinguish built-in InfluxDB 3 Enterprise backups on the upgraded storage engine from manual Parquet engine procedures.
11. Reconcile counts, time coverage, tags, fields, data types, timestamps, and aggregates.
12. Detect missing points, missing fields, wrong retention, version mismatches, or wrong recovery timestamps.
13. Test controlled failure scenarios and rehearse rollbacks.
14. Maintain manifests, checksums, logs, drill reports, and recurring drill schedules.

## 2. Distinguishing Backup, Replica, Export, and Snapshot

### 2.1. Backup

A backup is a copy capable of restoring data and metadata to a defined point in time. A sound backup requires:
- A clear point in time and scope.
- Compatible product, version, and edition.
- Storage outside the source failure domain.
- Checksums or artifact integrity verification.
- Retention policies for full and incremental copies.
- A tested restore procedure.

### 2.2. Replicas Do Not Replace Backups

Replication maintains near-real-time copies. However, if an operator accidentally drops a measurement, writes corrupted data, or an account is compromised, those changes propagate to replicas too. Independent backups with separate retention, immutability, and delete permissions provide true rollback points.

### 2.3. Exports Are Not Full Backups

Line protocol exports are useful for migrations, debugging, and point-level recovery by measurement/time range. They do not automatically include:
- Users, tokens, and authorizations.
- Organizations and bucket/database metadata.
- Retention policies.
- Dashboards, tasks, alerts, and server configs.
- Shard/WAL/catalog state or storage engine internals.

Use exports only when transferring point data or when metadata/configuration rebuilds are engineered separately.

### 2.4. Snapshots and Consistency

A snapshot captures data/storage state at a point in time or boundary. In systems using WAL, Parquet, and catalogs, copying directories arbitrarily while the server writes can capture an inconsistent file set.

Always use the backup utility or object-storage procedure documented for your exact version. If a product requires downtime/quiescing, stop or pause ingestion on schedule before copying.

## 3. Drill Scenario and Acceptance Criteria

### 3.1. Simulated Scenario

An InfluxDB cluster stores factory sensor metrics. An operational incident wipes a database/bucket or renders storage unusable. Operations must:
1. Identify the latest completed backup.
2. Provision an isolated recovery environment.
3. Restore data and metadata for the exact version.
4. Validate data before cutting applications over.
5. Decide whether to accept, retry, or roll back.

The lab uses a test database/bucket `telemetry_drill`; never restore onto production instances.

### 3.2. Scope

Document before starting:
- Product: InfluxDB 1 OSS, InfluxDB OSS 2, InfluxDB 3 Core, or InfluxDB 3 Enterprise.
- Exact version and build.
- Edition, storage engine, and deployment mode.
- Protected database/bucket/retention.
- Node ID or cluster ID where procedures depend on them.
- Backup storage location and restore destination.
- Operator performing actions and independent verifier.

Never apply one backup command across all generations. TSM, Core, and Enterprise mechanisms differ significantly.

### 3.3. RPO and RTO

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time between incident and the latest recoverable data point.
- **RTO (Recovery Time Objective):** maximum acceptable time for the service to return to serving workloads acceptably.

For example, a 5-minute RPO means the latest recovered point cannot trail the incident timestamp by more than 5 minutes. A 30-minute RTO means elapsed time from initiating recovery to passing application smoke tests must not exceed 30 minutes.

Measure actual timings during drills. Never infer RPO solely from backup schedules; an in-progress or incomplete backup is not an accepted recovery point.

### 3.4. Acceptance Criteria

A drill PASSES only when:
- Backup reached completed status or full artifact copy succeeded.
- Artifacts pass checksum/manifest verification.
- Target runs a compatible product/version/edition.
- Restore completes with zero lingering background errors.
- Fixture and expected values match.
- Time coverage and time boundaries match.
- Business queries succeed using application credentials.
- Actual RPO/RTO are measured and recorded.
- Logs, operator identity, and verifier sign-off are captured.

## 4. Building a Fixture with Independent Expected Values

Completeness cannot be proven merely by comparing two queries on the source database. You need an independent oracle: known input data and precomputed expected results.

### 4.1. Data Model

Use measurement `temperature` with tags `site`, `sensor` and fields `temp_c`, `vibration`, `quality`.

All timestamps use UTC nanoseconds. The fixture contains 7 points:

~~~text
temperature,site=plant-01,sensor=s-01 temp_c=20.0,vibration=100i,quality=true 1767225600000000000
temperature,site=plant-01,sensor=s-01 temp_c=22.0,vibration=110i,quality=true 1767225660000000000
temperature,site=plant-01,sensor=s-01 temp_c=24.0,vibration=120i,quality=false 1767225720000000000
temperature,site=plant-01,sensor=s-02 temp_c=30.0,vibration=200i,quality=true 1767225600000000000
temperature,site=plant-01,sensor=s-02 temp_c=32.0,vibration=210i,quality=false 1767225660000000000
temperature,site=plant-01,sensor=s-02 temp_c=34.0,vibration=220i,quality=true 1767225720000000000
temperature,site=plant-01,sensor=s-01 temp_c=999.0,vibration=999i,quality=true 1767225780000000000
~~~

The final point is a sentinel placed exactly on the boundary `2026-01-01T00:03:00Z`. It tests stop-exclusive query window semantics.

### 4.2. Computing Expected Values Before Writing

The business verification window is:
- Start inclusive: `2026-01-01T00:00:00Z`.
- Stop exclusive: `2026-01-01T00:03:00Z`.

Because the sentinel sits on the stop boundary, this window includes only 6 points.

| Metric in `[00:00, 00:03)` | Sensor `s-01` | Sensor `s-02` | Total |
| --- | ---: | ---: | ---: |
| Count `temp_c` | 3 | 3 | 6 |
| Sum `temp_c` | 66 | 96 | 162 |
| Mean `temp_c` | 22 | 32 | 27 |
| Min `temp_c` | 20 | 30 | 20 |
| Max `temp_c` | 24 | 34 | 34 |
| Sum `vibration` | 330 | 630 | 960 |

Expected values are calculated from the 6 fixture lines, never copied from post-backup source queries.

Across the full fixture `[00:00, 00:04)`, count is 7 and sum `temp_c` is 1,161. If a business-window query returns count 7 or max 999, stop-exclusive boundaries were not enforced properly.

### 4.3. Keeping Fixture and Oracle Separate

Store the line protocol fixture and expected table in independent test evidence/artifacts. During restore, never regenerate the fixture directly onto the target to fabricate matching results.

If regenerating the fixture to repeat the lab, write it to the source before taking the backup, then freeze source writes and start the backup.

## 5. Pre-Backup Preflight Checks

### 5.1. Verify Version and State

Collect:
- Server version/build.
- Edition and storage engine.
- Node ID / cluster ID.
- Data directory, WAL directory, object-store bucket/path.
- Database/bucket and retention.
- Compactor, shard, or storage health status.
- Latest ingest timestamp.
- Tokens/credentials required for backup and restore.

Never restore a backup created by an incompatible version onto a target. For drills, restore onto the exact same patch version and edition before attempting upgrade scenarios.

### 5.2. Verify Capacity and Permissions

Ensure:
- Backup destination has ample free capacity.
- Backup destination is independent of protected disks/object stores.
- Service account has read access on source and write access to backup storage.
- Recovery account can create databases, write files, and start services.
- Token files, configs, and licenses are securely protected.
- Sufficient scratch capacity exists for restore and post-restore compaction.

### 5.3. Record the Manifest

A minimal manifest:

~~~yaml
exercise_id: influxdb-drill-2026-01
source:
  product: InfluxDB OSS
  version: 2.x
  edition: OSS
  database_or_bucket: telemetry_drill
backup:
  type: full
  started_at_utc: "2026-01-01T01:00:00Z"
  completed_at_utc: "2026-01-01T01:04:30Z"
  location: "s3://example-backups/influxdb/drill-2026-01/"
  checksum_file: SHA256SUMS
recovery:
  target_version: "same as source"
  target_name: telemetry_recovered
validation:
  fixture_points: 7
  business_window_points: 6
  expected_temp_c_sum: 162
  expected_temp_c_mean: 27
~~~

This is a drill record template, not an InfluxDB config file. Never place tokens, passwords, or secrets in manifests.

### 5.4. Compute Checksums and Protect Artifacts

Once backup completes, compute SHA-256 checksums for packaged files or archives:

~~~bash
sha256sum backup-archive.tar.gz > SHA256SUMS
sha256sum --check SHA256SUMS
~~~

If the backup is a multi-file directory, generate checksums with relative paths and store alongside the manifest. After copying to independent storage, re-verify checksums at the destination.

Checksums prove bytes did not change during transit; they do not prove the database can restore. Only an actual test restore validates backup usability.

## 6. InfluxDB 1.x: Portable Backup and Restore

### 6.1. Choose the Portable Format

InfluxDB OSS 1.13 supports two backup formats:
- Legacy: usable only within InfluxDB OSS 1.x.
- Portable: usable across InfluxDB 1.5–1.13 and InfluxDB Enterprise per documented compatibility matrices.

For InfluxDB 1.5 and later, use portable format unless backward compatibility with 1.4 or older is required.

### 6.2. Backing Up a Database

Example backing up database `telemetry_drill`:

~~~bash
influxd backup \
  -portable \
  -db telemetry_drill \
  /srv/backups/influxdb/telemetry-drill-2026-01-01
~~~

To back up all databases, omit `-db`:

~~~bash
influxd backup -portable /srv/backups/influxdb/full-2026-01-01
~~~

`influxd backup` requires the service to be running. The backup utility skips WAL files and data residing solely in the in-memory cache. Understand which points were already flushed to shards before backup time; if low RPO is required, coordinate backup schedules, write behavior, and verify the latest point captured in the backup.

### 6.3. Time-Range Backups Do Not Slice Exact Points

`-start` and `-stop` options filter backups at shard granularity. If a shard holds any point inside the requested span, the entire shard is backed up. Upon restore, points outside the requested window may appear.

Never rely on time-based backups to prove point-exact time boundaries. If tests demand exact bounds, restore first and query with time predicates, or export/import line protocol via a dedicated workflow.

### 6.4. Restoring into a New Database for Verification

Do not overwrite an existing database. InfluxDB OSS 1.13 rejects portable restores into an existing database; use `-newdb` to create a separate recovery database:

~~~bash
influxd restore \
  -portable \
  -db telemetry_drill \
  -newdb telemetry_recovered \
  /srv/backups/influxdb/telemetry-drill-2026-01-01
~~~

If targeting an empty instance and restoring all databases:

~~~bash
influxd restore -portable /srv/backups/influxdb/full-2026-01-01
~~~

Restores require compatible target versions; v1 documentation states source and target should match versions or stay within supported minor versions. Using the exact same patch version for drills reduces variables.

### 6.5. Post-Restore Checks

- `SHOW DATABASES` lists `telemetry_recovered`.
- `SHOW RETENTION POLICIES ON telemetry_recovered` returns expected policies.
- Measurements and series exist.
- Fixture query over the time window yields expected counts and aggregates.
- Sentinel timestamp sits cleanly at the boundary.
- Application clients can connect with expected credentials.

Portable backups preserve metadata and shard data in backup format. Line protocol exports alone do not automatically include database metadata or retention policies.

## 7. InfluxDB OSS 2.x: Backup and Restore

### 7.1. Backing Up with the `influx` CLI

InfluxDB OSS 2.x uses `influx backup` to save data and metadata into a local directory:

~~~bash
influx backup \
  /srv/backups/influxdb/oss2-2026-01-01 \
  -t "$INFLUX_OPERATOR_TOKEN"
~~~

The backup command requires a root/operator authorization token. InfluxDB Cloud (TSM) does not support `influx backup`; never apply this OSS procedure to Cloud services.

### 7.2. Restoring One Bucket Under a New Name

`influx restore` does not write directly into an existing bucket. You can restore a bucket under a new name during drills:

~~~bash
influx restore \
  /srv/backups/influxdb/oss2-2026-01-01 \
  --bucket telemetry_drill \
  --new-bucket telemetry_recovered
~~~

This suits validating data buckets in an environment with preconfigured orgs/authorizations. To restore all time-series data plus key-value metadata such as tokens, users, and dashboards, perform a full restore on a freshly provisioned target.

### 7.3. Full Restore onto a New Server

When restoring a full backup onto a new server, the new server's initial admin token must match the source admin token. If they differ, restoring the key-value store overwrites the newly generated token, breaking authentication for subsequent requests.

General sequence:
1. Provision a compatible InfluxDB OSS 2.x target.
2. Initialize the target using the source admin token.
3. Run full restore.
4. Inspect tokens, users, organizations, buckets, and dashboards.
5. Run read/write tests using service credentials.

Example initializing target with the source token (remaining user/org/bucket values supplied per environment setup):

~~~bash
influx setup --token "$SOURCE_ADMIN_TOKEN"
~~~

Full restore command:

~~~bash
influx restore \
  /srv/backups/influxdb/oss2-2026-01-01 \
  --full
~~~

`--full` replaces both time-series data and key-value data on the target. Run it only on prepared recovery targets, never on live serving instances.

### 7.4. Token Hashing Since OSS 2.9.0

Starting in InfluxDB OSS 2.9.0, token hashing is enabled by default. Tokens are stored hashed; plaintext strings cannot be extracted after hashing.

If a backup came from an OSS 2.9.0+ instance, full restores require passing the operator token:

~~~bash
influx restore \
  --full \
  --operator-token "$INFLUX_OPERATOR_TOKEN" \
  /srv/backups/influxdb/oss2-2026-01-01
~~~

The `--operator-token` flag requires `influx` CLI v2.8.0 or later. Store required recovery tokens in a secret manager before upgrading servers to 2.9.0; never expect to extract plaintext tokens from backups afterward.

### 7.5. Post-Restore Checks

- Check bucket list, bucket retentions, and organizations.
- Check record counts against the fixture.
- Run Flux queries over the exact time window.
- Inspect tasks, dashboards, and tokens if a full restore ran.
- Confirm applications can write/read with least-privilege tokens.
- Inspect server logs and restore error outputs.

When restoring a single bucket under a new name, update test query buckets to read `telemetry_recovered`. Never mistakenly compare the source bucket instead of the newly restored bucket.

## 8. InfluxDB 3 Core: Manual Object-Storage Backup

### 8.1. Understanding the Core Mechanism

InfluxDB 3 Core stores data and metadata in object storage. Core currently has no built-in backup/restore CLI commands; backup consists of copying object-storage files in the documented consistency order.

Supported persistent backends include filesystem, AWS S3 / S3-compatible stores such as MinIO, Azure Blob Storage, and Google Cloud Storage. This procedure does not apply to the in-memory object store.

### 8.2. Protected Data Layout

Inside the node directory:
- `<node_id>/snapshots/`: snapshot files summarizing Parquet state.
- `<node_id>/dbs/`: Parquet files organized by database/table/date.
- `<node_id>/wal/`: write-ahead log.
- `<node_id>/catalog/`: catalog log.
- `<node_id>/_catalog_checkpoint`: catalog checkpoint.
- `<node_id>/table-snapshots/`: per-table snapshot files, regenerated on restart and excluded from backups.

### 8.3. Backup Order

Core documentation recommends copying in this order:
1. `snapshots`
2. `dbs`
3. `wal`
4. `catalog`
5. `_catalog_checkpoint`

Perform copies during scheduled downtime or minimal load. Copying while the database writes can yield inconsistent backups; coordinate an ingest pause / service stop or verified storage snapshot window.

Filesystem backup example, assuming the server was quiesced on schedule:

~~~bash
NODE_ID="it-node"
DATA_DIR="/var/lib/influxdb3"
BACKUP_DIR="/srv/backups/influxdb3/2026-01-01"

mkdir -p "$BACKUP_DIR"

cp -a "$DATA_DIR/$NODE_ID/snapshots" "$BACKUP_DIR/"
cp -a "$DATA_DIR/$NODE_ID/dbs" "$BACKUP_DIR/"
cp -a "$DATA_DIR/$NODE_ID/wal" "$BACKUP_DIR/"
cp -a "$DATA_DIR/$NODE_ID/catalog" "$BACKUP_DIR/"
cp -a "$DATA_DIR/$NODE_ID/_catalog_checkpoint" "$BACKUP_DIR/"
~~~

Preserve exact node IDs and directory hierarchy. For S3, use storage provider tooling while preserving prefixes/paths and copy ordering.

### 8.4. Restoring in Reverse Order

Core restore overwrites existing data. Perform on a clean target data directory with the target server stopped before copying.

Restore order:
1. `_catalog_checkpoint`
2. `catalog`
3. `wal`
4. `dbs`
5. `snapshots`

Example:

~~~bash
NODE_ID="it-node"
DATA_DIR="/var/lib/influxdb3-recovery"
BACKUP_DIR="/srv/backups/influxdb3/2026-01-01"

mkdir -p "$DATA_DIR/$NODE_ID"

cp "$BACKUP_DIR/_catalog_checkpoint" "$DATA_DIR/$NODE_ID/"
cp -a "$BACKUP_DIR/catalog" "$DATA_DIR/$NODE_ID/"
cp -a "$BACKUP_DIR/wal" "$DATA_DIR/$NODE_ID/"
cp -a "$BACKUP_DIR/dbs" "$DATA_DIR/$NODE_ID/"
cp -a "$BACKUP_DIR/snapshots" "$DATA_DIR/$NODE_ID/"
~~~

Set filesystem ownership/permissions for the InfluxDB service user before starting. Never overwrite or delete the source data directory during a lab; target an isolated recovery path.

### 8.5. Understanding Actual Recovery Points

A successful recovery returns the system to a consistent state anchored to the latest snapshot in the backup. Writes after that snapshot may be absent if corresponding WAL files were pruned after backup time. Parquet files not referenced by a snapshot are ignored.

Therefore:
- Record both backup timestamp and covered snapshot/flush timestamp.
- Never claim all recent writes recovered solely because the `wal` directory exists.
- Verify the fixture and actual watermarks post-restore.
- Use object versioning/soft delete as a short-term safety net where appropriate, while maintaining scheduled backups in independent storage/accounts.

## 9. InfluxDB 3 Enterprise: Selecting by Storage Engine

### 9.1. Upgraded Storage Engine

InfluxDB 3 Enterprise on the upgraded storage engine (default for new clusters or post-upgrade) provides built-in backup/restore via the `influxdb3` CLI.

Prerequisites:
- Cluster runs the upgraded storage engine.
- Commands target a node with compactor role (including `mode=all`).
- Caller holds an admin token or admin user.
- Do not issue backup commands to query-only or ingest-only nodes.

If the endpoint lacks the backup engine, you may see HTTP 404 or 503 depending on node role/storage engine. Verify node role and storage engine before assuming the backup feature is broken.

### 9.2. Creating a Full Backup

~~~bash
influxdb3 create backup --name base
influxdb3 status backup --name base
~~~

`create backup` returns once the backup initiates, not upon completion. Treat a backup as ready to parent incrementals only after `status backup` reports `completed`.

Backups capture only data already persisted to object storage. Unflushed in-memory writes not yet in the WAL are not captured. Default `no_sync=false` acknowledges writes after WAL persistence finishes, narrowing the unpersisted window ahead of backups.

### 9.3. Creating Incremental Backups

Once full backup `base` completes:

~~~bash
influxdb3 create backup --name inc-1 --incremental --parent base
influxdb3 status backup --name inc-1

influxdb3 create backup --name inc-2 --incremental --parent inc-1
influxdb3 status backup --name inc-2
~~~

Incremental backups store only changes since their parent. Restoring `inc-2` automatically walks the parent chain back to the full backup; you do not restore each link manually.

Deleting an incremental backup with `--incremental` can cascade-delete dependent child incrementals. Never delete parents without auditing the full backup chain and retention rules.

### 9.4. Enterprise Restore Is a Point-in-Time Rollback

Initiate restore:

~~~bash
influxdb3 create restore --backup inc-2
influxdb3 show restores
~~~

Restores execute asynchronously on a live cluster without restarts; only one restore runs cluster-wide at a time. Inspect the restore list for restore ID and status. When automating, `POST /api/v3/enterprise/restore` returns `restore_id`; poll `GET /api/v3/enterprise/restore/{id}` until status is `completed` or `failed`. Restore is a point-in-time rollback, not an additive merge. The WAL is truncated back to the backup's watermark so restarts do not replay rolled-back writes.

For disaster recovery onto a new object store, copy the cluster's backup directory into an empty object store preserving the original cluster ID and node IDs, then restart nodes per the Enterprise runbook.

Certain row-delete state files not currently included in backups may still take effect post-restore. When rehearsing row-deletion scenarios, verify delete-state behavior explicitly and never assume backups undo every delete operation.

### 9.5. Legacy Parquet Engine

Enterprise clusters initialized at 3.10 or earlier that have not upgraded their storage engine may still use the legacy Parquet engine. For those clusters, built-in backup/restore commands are not the default path; follow the manual object-storage procedure.

Enterprise manual backups follow a different order than Core:
1. Compactor node directories `cs`, `cd`, `c`.
2. `snapshots`, `dbs`, `wal` across all nodes.
3. Cluster `catalog` and `_catalog_checkpoint`.
4. License files if present.

Manual restore order:
1. Cluster `catalog` and checkpoint.
2. License files.
3. `snapshots`, `dbs`, `wal` across all nodes.
4. Compactor directories `cs`, `cd`, `c`.

Stop all nodes before restoring. Preserve exact cluster ID, node IDs, and object-store paths matching the deployment being recovered.

## 10. Post-Restore Completeness Reconciliation

### 10.1. Reconcile Metadata First

Verify:
- Database/bucket names and states.
- Retention durations and policies.
- Measurements/tables.
- Tag keys, field keys, and field types.
- Organizations, users, tokens, and authorizations if within restore scope.
- Node ID/cluster ID and storage engine for v3.
- Separately backed-up tasks, dashboards, alerts, or configs.

Line protocol exports never restore this metadata automatically. Even with full backups, explicitly verify these items rather than assuming metadata restored cleanly.

Outside database data, separately inventory service config files, tokens/secrets, TLS certificates, licenses, Telegraf configs, dashboards/alerts, and task schedules. Consider those components protected only if your edition's backup format explicitly states they are included; otherwise, back them up through configuration management.

### 10.2. Reconcile Time Coverage

For each measurement/table:
- Earliest timestamp.
- Latest timestamp.
- Record counts per time bucket.
- Record counts per sensor/site/host.
- Gaps between time buckets.
- Final watermark before and after backup.

Never compare only first/last timestamps. Middle segments can go missing even when boundary timestamps survive.

### 10.3. Reconciling the Fixture with InfluxQL

For InfluxDB 1.x or v2 InfluxQL compatibility, query the business window:

~~~sql
SELECT
  COUNT("temp_c"),
  SUM("temp_c"),
  MEAN("temp_c"),
  MIN("temp_c"),
  MAX("temp_c")
FROM "temperature"
WHERE time >= '2026-01-01T00:00:00Z'
  AND time < '2026-01-01T00:03:00Z'
GROUP BY "sensor"
~~~

Expected:
- `s-01`: count 3, sum 66, mean 22, min 20, max 24.
- `s-02`: count 3, sum 96, mean 32, min 30, max 34.

### 10.4. Reconciling the Fixture with Flux

For InfluxDB OSS 2.x, filter `temp_c`, group by `sensor`, and compute aggregates. Example computing `sum`:

~~~flux
from(bucket: "telemetry_recovered")
    |> range(
        start: 2026-01-01T00:00:00Z,
        stop: 2026-01-01T00:03:00Z,
    )
    |> filter(fn: (r) => r._measurement == "temperature")
    |> filter(fn: (r) => r._field == "temp_c")
    |> group(columns: ["sensor"])
    |> sum()
~~~

Run `count()`, `mean()`, `min()`, and `max()` on the same filtered stream to verify the entire expected table. Preserve `range()` start-inclusive/stop-exclusive bounds so the stop-boundary sentinel does not leak in.

### 10.5. Reconciling the Fixture with SQL in InfluxDB 3

Example query against `telemetry_recovered`:

~~~sql
SELECT
  sensor,
  COUNT(temp_c) AS n,
  SUM(temp_c) AS total,
  AVG(temp_c) AS mean,
  MIN(temp_c) AS min_value,
  MAX(temp_c) AS max_value
FROM temperature
WHERE time >= '2026-01-01T00:00:00Z'
  AND time < '2026-01-01T00:03:00Z'
GROUP BY sensor
ORDER BY sensor
~~~

`COUNT(temp_c)` counts non-null field values; `COUNT(*)` counts rows. When reconciling against TSM `COUNT(field)`, match the field-value counting semantics. If fields can be null/absent, never substitute `COUNT(*)` for `COUNT(temp_c)` without adjusting expectations.

### 10.6. Verifying the Sentinel and Full Fixture

Run two additional checks:
- Window `[00:00, 00:03)`: count 6, sum 162, mean 27, min 20, max 34.
- Window `[00:00, 00:04)`: count 7, sum 1,161, sentinel 999 present.

If the first query returns 7 rows, stop-exclusive bounds or timestamps were mishandled. If the second query returns only 6 rows, the sentinel was missed by backup, dropped by retention, or omitted during restore.

### 10.7. Reconciling Checksums and File Evidence

For file-based backups:
- Check checksums before and after copying.
- Verify file counts and total bytes.
- Inspect the manifest.
- Inspect backup/restore logs.
- Record version/build and timestamps.

For object storage:
- Verify prefixes, object counts, and object sizes.
- Verify versioning/immutability if enabled.
- Verify cluster/node paths.
- Verify snapshot, WAL, catalog, and checkpoint per product order.

Valid checksums do not prove logical data completeness; passing oracle queries do not prove backup artifacts are immutable. Both verification layers are mandatory.

## 11. Evaluating Actual RPO and RTO

### 11.1. Calculating RPO

Record:
- `T_incident`: simulated incident timestamp.
- `T_last_recovered`: latest verified timestamp on the restored target.
- `RPO_actual = T_incident - T_last_recovered`.

If data contains out-of-order timestamps, base watermarks on ingestion contracts and manifests rather than blindly picking the maximum timestamp. A future-dated point does not prove ingest had caught up.

### 11.2. Calculating RTO

Measure:
- Detection and restore-decision time.
- Target provisioning time.
- Copy/restore execution time.
- Data validation time.
- Auth and application check time.
- Traffic cutover or ingest resumption time.

`RTO_actual` is total elapsed time from triggering recovery until the service passes acceptance to handle workloads. Measuring solely the restore CLI duration underestimates real RTO.

### 11.3. Recording Results Explicitly

Example:
- Target RPO: 5 minutes.
- Actual RPO: 2 minutes 40 seconds.
- Target RTO: 30 minutes.
- Actual RTO: 18 minutes.
- Validation: 7/7 fixture points, 2/2 sensor aggregates, 100% checksums.
- Verdict: PASS per established drill criteria.

Never treat example numbers as SLA commitments. Every environment must measure against its own workloads, volumes, and infrastructure.

## 12. Controlled Failure Testing

Perform only in isolated lab or dedicated recovery environments.

### 12.1. Corrupted Artifact

Modify one byte in a test copy or supply an intentionally bad checksum. Expected:
- Checksum validation fails.
- Restore refuses to start.
- Original backup remains untouched.
- Incident recorded in the drill report.

### 12.2. Missing Component

Create a test copy missing catalog/checkpoint/WAL per product mechanics. Expected:
- Restore fails or fails validation.
- Backup is not marked valid.
- Logs pinpoint the missing file/object.
- Revert to the intact original artifact and restore cleanly.

Never intentionally corrupt the sole surviving backup.

### 12.3. Mismatched Version or Storage Engine

Test restoring onto a different patch/edition/storage engine in the lab. Document:
- Whether restore is supported.
- Any compatibility warnings or errors.
- Whether an engine upgrade or export/import is required.

Never test compatibility by restoring into production.

### 12.4. Wrong or Under-Privileged Token

Attempt restore using a token lacking operator/admin privileges. Confirm the command is rejected without altering the target. Then complete the drill with a valid token.

### 12.5. Interrupted Restore

Where cancel/status workflows are supported, test interrupting a lab restore. Check post-cancel state, logs, and retry capability. For destructive or point-in-time rollback restores, study semantics carefully before testing.

## 13. Cutover, Rollback, and Protecting New Data

### 13.1. Do Not Cut Traffic Over Immediately on Restore Completion

Before cutover:
- Run oracle queries.
- Verify service credentials.
- Run read/write smoke tests.
- Check Telegraf/collectors.
- Check critical dashboards/alerts.
- Confirm retentions and policies.
- Inspect error logs and background compaction.

### 13.2. Preserving Writes Occurring During Recovery

If the source kept accepting writes after backup time, the target lacks that delta. Plan for:
- Pausing producers during a maintenance window; or
- Controlled dual-write; or
- Exporting/replaying delta by watermark.

Never switch applications onto a target without accounting for data generated after the recovery point.

### 13.3. Rollback

Retain the old source/backup for the approved window. If the restored target malfunctions:
1. Halt cutover or route traffic back to source per runbook.
2. Identify writes that landed exclusively on the target.
3. Replay/reconcile data generated during the recovery window.
4. Preserve logs and root cause.
5. Tear down the lab environment only after evidence is archived.

Restore is a state-recovery action; it never automatically reconciles conflicts between old and new writes.

## 14. Comprehensive Drill: Backup, Restore, and Acceptance

### 14.1. Preparation

- One InfluxDB instance matching the chosen version.
- Database/bucket `telemetry_drill` with retention long enough for the fixture.
- The 7-line fixture from Section 4.
- One independent backup destination.
- One clean recovery target with matching version/edition/storage engine.
- Manifest, checksum tool, and expected values.
- Separate credentials for backup, restore, and applications.

### 14.2. Write Fixture and Verify Source

Write the 7 line protocol lines to source with nanosecond precision. Query:
- Full window `[00:00, 00:04)`: count 7, sum 1,161.
- Business window `[00:00, 00:03)`: count 6, sum 162, mean 27.
- Per sensor: `s-01` (3, 66, 22), `s-02` (3, 96, 32).

Take the backup only after verifying the source.

### 14.3. Create Backup by Product

Pick the matching branch:
- v1: `influxd backup -portable`.
- v2 OSS: `influx backup`.
- v3 Core: copy object storage in Core order.
- v3 Enterprise upgraded engine: `influxdb3 create backup`, poll `status backup`.
- v3 Enterprise legacy Parquet engine: manual object-storage backup in Enterprise order.

Never mix commands from one branch onto another product.

### 14.4. Verify Artifacts

- Compute checksums.
- Save the manifest.
- Copy to the independent backup location.
- Verify checksums at the destination.
- Confirm backup completed status.
- Record backup time and recovery point.

### 14.5. Restore to an Independent Target

Provision a target matching product/version/edition/storage engine. Restore into a fresh target or a renamed database/bucket per product constraints. Never overwrite the source.

Post-restore:
- Wait for server readiness.
- Inspect logs.
- Verify metadata.
- Query the fixture.
- Save results and timings.

### 14.6. Acceptance

**PASS Criteria**
- 7/7 points present in full window.
- 6/6 points present in business window.
- Sentinel excluded from business window and present in full window.
- Sum/mean/min/max match the oracle.
- Tags `site` and `sensor` match.
- Field types match.
- Metadata/retention match.
- Checksums and manifest valid.
- RPO/RTO within targets.

If any single criterion fails, the drill result is FAIL even if backup/restore commands exited zero.

## 15. Automation and Drill Cadence

### 15.1. Check Schedule

A reference cadence:
- Daily: check backup jobs and completion status.
- Weekly: verify checksums, object counts, and backup retention.
- Monthly: restore a recent backup into an isolated environment and run the oracle.
- Quarterly: rehearse node/storage loss, measure RPO/RTO, and test rollback.
- After major upgrades: re-run restore tests on the exact new version/engine.

Cadence must match RPO/RTO and organizational regulations; no single schedule fits every system.

### 15.2. Automating Evidence

Pipelines can produce:
- Backup manifest.
- Checksum file.
- Product/version/build metadata.
- Backup/restore status.
- Fixture query results.
- Expected-vs-actual comparison.
- RPO/RTO measurements.
- Log bundle and report.

Never record tokens/passwords in reports. Store artifacts according to organizational access control and retention policies.

### 15.3. Do Not Let Cleanup Destroy Evidence

Clean up lab containers, volumes, or targets only after:
- Restore validation completes.
- Logs/reports are archived.
- Verifier signs off on results.
- Original backup remains within retention.

## 16. Common Errors and Remedies

| Symptom | Cause | Remedy |
| --- | --- | --- |
| v1 restore rejects existing database | Portable restore refuses overwriting existing DB | Use an empty target or `-newdb` |
| v1 restore misses latest writes | Backup skips WAL and in-memory cache | Check flush/write window and recovery point |
| v1 restore contains points outside time range | Shard-granular backups, not point-granular | Filter by time window during verification queries |
| v2 restore reports bucket exists | CLI does not restore directly into existing buckets | Use `--new-bucket` or prepare an empty target |
| v2 full restore fails auth after initial step | Target admin token mismatches source | Initialize target with source admin token per docs |
| v2 restore lacks operator token | Backup from OSS 2.9+ hashes tokens | Pass `--operator-token` with compatible CLI |
| v2 Cloud cannot run backup utility | `influx backup`/`restore` unsupported on Cloud TSM | Use service-supported export/migration paths |
| v3 Core lacks backup command | Core relies on manual object-storage procedure | Copy exact structure in documented order |
| v3 Core backup from memory store unusable | In-memory store lacks backup support | Use filesystem/S3/Azure/GCS persistent store |
| v3 Core restore misses recent data | Snapshot/WAL recovery point excludes newer writes | Reconcile snapshot, WAL, and actual RPO |
| v3 Enterprise returns 404/503 | Wrong storage engine or node role | Verify upgraded engine and compactor node |
| v3 Enterprise incremental chain fails | Parent backup incomplete or deleted | Poll status and preserve full parent chain |
| v3 Enterprise restore rolls data backward | Restore is a point-in-time rollback | Verify backup timestamp and post-backup delta |
| Counts match yet aggregates differ | Missing fields, type/overwrite issues, or wrong tag mapping | Compare by sensor, field, and sample points |
| Checksum matches yet query misses data | Artifact intact but backup inconsistent/incomplete scope | Test restore and audit manifest/recovery point |
| RPO exceeds target | Backup interval or persist lag too long | Adjust cadence, write durability, and delta workflow |
| RTO exceeds target | Provisioning, copy, restore, or validation too slow | Optimize volumes, automation, and recovery resources |

## 17. Operational Checklists

### Pre-Backup

- [ ] Recorded product/version/edition/storage engine.
- [ ] Confirmed database/bucket and retention.
- [ ] Defined RPO/RTO targets.
- [ ] Verified independent backup destination.
- [ ] Checked tokens/permissions and storage capacity.
- [ ] Selected exact utility/procedure for product.
- [ ] Prepared fixture and independent expected values.

### Post-Backup

- [ ] Backup status is `completed`.
- [ ] Manifest generated.
- [ ] Checksums verified.
- [ ] Artifacts copied to independent storage.
- [ ] Full backup chain/parents preserved.
- [ ] Recorded recovery point and timestamps.

### Post-Restore

- [ ] Target matches version/edition/storage engine.
- [ ] Metadata, retention, and auth verified.
- [ ] Time coverage and counts verified.
- [ ] Aggregates and sample points verified.
- [ ] Sentinel/boundary test passed.
- [ ] Applications/Telegraf/queries functional.
- [ ] Actual RPO/RTO measured and recorded.
- [ ] Logs/evidence archived.
- [ ] Operator and verifier sign-offs recorded.

## 18. Self-Check Exercises

### Exercise 1 — Backup or Replica?

Why does a continuously syncing replica not replace an independent backup?

**Answer:** Erroneous modifications or accidental deletions replicate too. Independent backups with isolated retention and delete controls provide true rollback points.

### Exercise 2 — RPO and RTO

How does a 5-minute RPO differ from a 30-minute RTO?

**Answer:** RPO bounds acceptable data loss in time; RTO bounds elapsed time until the service resumes operating.

### Exercise 3 — InfluxDB 1.x

Why prefer portable backup format for InfluxDB 1.5 and later?

**Answer:** Portable format supports restoring across InfluxDB 1.5–1.13 and Enterprise per documented matrices; legacy applies only within OSS 1.x.

### Exercise 4 — v1 WAL

Why can a v1 backup miss the newest writes?

**Answer:** `influxd backup` skips WAL and in-memory cache; you must track when data flushes to shards.

### Exercise 5 — v1 Time-Based Backup

Does backing up with `-start` and `-stop` guarantee only points inside that range are included?

**Answer:** No. Backups operate per shard; any shard containing at least one point in range is copied in full.

### Exercise 6 — v1 Restore

Why is restoring a portable backup into an existing database rejected?

**Answer:** InfluxDB OSS 1.13 prohibits portable restores into existing databases; restore into a new database via `-newdb` or an empty target.

### Exercise 7 — v2 Full Restore

Why must a fresh target server initialize using the source admin token before full restore?

**Answer:** Restores overwrite the key-value store, including tokens; if the target token differs from source, subsequent restore requests lose authentication.

### Exercise 8 — Token Hashing

What changes for backups taken from InfluxDB OSS 2.9+?

**Answer:** Tokens are hashed; full restores require passing `--operator-token` with a compatible `influx` CLI. Capture plaintext tokens before upgrading.

### Exercise 9 — InfluxDB 3 Core

Does Core provide a built-in backup command?

**Answer:** No. Core uses manual object-storage copying in the order: `snapshots`, `dbs`, `wal`, `catalog`, and `_catalog_checkpoint`.

### Exercise 10 — InfluxDB 3 Enterprise

When can built-in `influxdb3 create backup` be used?

**Answer:** When Enterprise runs the upgraded storage engine and the command targets a compactor node with admin privileges.

### Exercise 11 — Fixture Boundary

Why does the business window `[00:00, 00:03)` return only 6 points when the fixture has 7 points?

**Answer:** The seventh point sits at exactly `00:03`; since stop is exclusive, it is excluded from the business window.

### Exercise 12 — Completeness

Why are valid checksums insufficient to accept a backup?

**Answer:** Checksums prove bytes did not change; they do not prove the backup can restore or holds complete data. Restores and independent oracle checks are required.

## 19. Key Takeaways

- Backups must be test-restored; existing files and zero exit codes never prove recoverability.
- Replicas never replace independent backups.
- RPO measures tolerable data loss; RTO measures service restoration time.
- InfluxDB 1.x uses portable backup format; backups skip WAL/cache and time-based backups are shard-granular.
- InfluxDB OSS 2.x uses `influx backup`/`influx restore`; Cloud TSM does not support these restore commands.
- InfluxDB OSS 2.9+ hashes tokens; full restores require an appropriate operator token.
- InfluxDB 3 Core relies on manual object-storage copies; inapplicable to the in-memory object store.
- InfluxDB 3 Enterprise on the upgraded engine provides full/incremental backups and async restores; legacy Parquet engine uses manual procedures.
- Enterprise restore is a point-in-time rollback, not a merge of newer data.
- Reconcile metadata, time coverage, counts, aggregates, tags/fields, timestamps, and sentinels.
- Accept backups using independent expected values, manifests, checksums, logs, and measured RPO/RTO.

## Official References

1. [InfluxDB OSS 1.13 — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/)
2. [InfluxDB OSS 1.13 — Portable and legacy backup formats](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/)
3. [InfluxDB OSS v2 — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/)
4. [InfluxDB OSS v2 — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/)
5. [InfluxDB OSS v2 — Backup and restore overview](https://docs.influxdata.com/influxdb/v2/backup-restore/)
6. [InfluxDB 3 Core — Back up and restore data](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/)
7. [InfluxDB 3 Enterprise — Back up and restore data](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/)
8. [InfluxDB 3 Enterprise — Backup and restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/)
9. [InfluxDB 3 Enterprise — Storage engine upgrade](https://docs.influxdata.com/influxdb3/enterprise/admin/upgrade-storage-engine/)
10. [InfluxDB 3 Core — Write-ahead log and durability](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/)

*Backup/restore procedures depend strictly on exact version, edition, and storage engine. InfluxDB 3 Core has no built-in backup/restore commands; InfluxDB 3 Enterprise supports built-in backup commands only on the upgraded storage engine and compactor nodes. InfluxDB OSS v2 restore does not support Cloud TSM. This article has not yet passed the specialized Content QA STEP 6 NEW review.*
