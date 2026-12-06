# Maintaining Consistency When Backing Up a Live System

## 1. Objectives and Scope

Nexus Repository stores artifact contents in blob stores while storing metadata and configuration in a database. A component can be referenced by the database to blobs, metadata files, and multiple assets. If you back up the database at one point in time and the blob store at another, the restore may contain metadata pointing to unbacked-up blobs, or blobs that exist without corresponding database records.

This lesson belongs to the **Backup and Recovery** chapter and focuses on **maintaining consistency when backing up while the system is running**. It guides planning backups for deployments actively serving requests, distinguishing transaction-consistent database backups from application-consistent backups, coordinating database/blob store/filesystem backups, designing short quiesce windows, handling PostgreSQL and H2, snapshotting file/object storage, verifying backups, and rehearsing restores.

After this lesson, you will be able to:

1. Explain why the database and blob stores must be recovered from corresponding recovery points.
2. Distinguish an internally consistent database backup from an application-wide consistent backup.
3. Design PostgreSQL, blob store, and filesystem backups within the same time window.
4. Choose how to back up while Nexus remains online and understand the limits of each approach.
5. Appropriately use PostgreSQL-native backups, managed snapshots, `pg_basebackup`, or `pg_dump`.
6. Choose offline backups or `Admin - Backup H2 Database` for H2.
7. Protect the node ID, configuration, certificates, and required data.
8. Recover and reconcile metadata/blobs using Data Repair tasks when needed.
9. Measure RPO/RTO and prove backups are restorable.

> **Key Principle:** a PostgreSQL backup can complete while the database continues receiving requests, but that does not mean the database snapshot and Nexus blob store form an atomic application snapshot. Sonatype notes that Nexus Repository has no global read-only mode for PostgreSQL deployments; even certain download requests can update database metadata. If the strongest consistency between the database and blob stores is needed, Nexus must be stopped during the backup window.

## 2. Why Do Online Backups Easily Lose Consistency?

### 2.1. The Same Artifact Traverses Multiple Storage Locations

Conceptual artifact write flow:

1. The binary is written to blob storage.
2. Metadata describing the binary is saved in the blob storage area.
3. One or more component/asset records are saved in the database.

These are related operations, but you must not assume a backup tool captures both the database and blob store in a single transaction.

~~~mermaid
flowchart LR
    R["Client upload"] --> A["Nexus application"]
    A --> B["Blob binary"]
    A --> M["Blob metadata"]
    A --> D["Database rows"]
    D --> C["Component / asset references"]
    B --> C
    M --> C
~~~

The database can contain references to blobs; the blob store may already contain files not yet recorded by the database backup. When restoring mismatched points, issues can arise:

- Database rows reference blobs missing from the backup.
- Blobs exist without corresponding database rows.
- Metadata files and database rows mismatch.
- Components or assets are only partially recovered.
- Search/browse metadata does not reflect actual physical contents.

### 2.2. Three Levels of Consistency to Distinguish

| Level | Description | Limitation |
|---|---|---|
| Database-consistent | Database backup is internally valid at a snapshot/transaction boundary | Does not guarantee blob snapshots are at the same point |
| Storage-consistent | File/object store snapshot is in a valid state per storage provider | Does not guarantee the database shares the same recovery point |
| Application-consistent | Database, blob stores, node ID, and filesystem data match a single recovery point | Requires coordination/quiescing and restore tests |

A `pg_dump` command can produce a consistent database backup while the database is running. However, a PostgreSQL snapshot and a blob store snapshot remain two separate operations. Simply invoking both commands in the same script does not prove they create an application-consistent point.

### 2.3. Time Windows and Skew

Example:

| Time | Event |
|---|---|
| 01:00:00 | PostgreSQL backup starts |
| 01:01:00 | Nexus uploads component A |
| 01:02:00 | Blob snapshot starts |
| 01:03:00 | Database backup finishes |
| 01:04:00 | Blob snapshot finishes |

The database may record component A while the blob snapshot lacks its binary, depending on snapshot semantics. The reverse can also occur. Therefore, you must reduce write activity and synchronize backup points, or keep Nexus stopped during the snapshot phase when strong consistency is required.

## 3. Distinguishing Database Backups from Nexus Application Backups

A complete Nexus backup set must consider at least four groups:

| Component | Contains | How to Protect |
|---|---|---|
| Database | Component/asset metadata, repository/config references, application state | PostgreSQL-native or H2 backup task/offline |
| Blob stores | JARs, Docker layers, npm packages, raw files, and blob metadata | Filesystem backup/snapshot or cloud storage backup |
| Nexus filesystem data | Config, keystores, node identity, and other required data | Back up directories specified by Sonatype |
| Application/install data | Nexus binaries, runtime/configuration needed for deployment | Versioned install images/packages and config backups per deployment |

The database holds pointers to blob stores. Backing up only the database leaves components referencing missing content. Backing up only the blob store leaves Nexus without metadata to display or download assets.

### 3.1. Files and Directories to Inventory

Before scheduling backups, record the instance's actual inventory:

- Install directory: typically called `install-dir`, containing the application and runtime components.
- Data directory: typically called `data-dir`; self-hosted defaults usually reside under `sonatype-work/nexus3`.
- File blob store: typically at `data-dir/blobs` when using default paths.
- Custom blob stores: may reside outside the data directory.
- PostgreSQL: may be a managed database or separate host.
- Node ID: located under `data-dir/keystores/node/`.
- Custom configuration, TLS certificates, trust material, and secret references.
- Cloud storage buckets/containers, encryption keys, and versioning/replication settings if applicable.

If backing up blob stores separately, avoid duplicating `data-dir/blobs` inside another data-directory backup. However, do not omit blob stores located outside the data directory. Cross-check blob store configurations from the Nexus UI/database inventory against backup jobs.

### 3.2. Node ID

Each Nexus Repository instance has a unique node ID. Sonatype recommends backing up the node ID so blob storage metrics and Nexus Firewall reports work when restoring or moving servers.

Preserve the exact files from:

~~~text
$data-dir/keystores/node/
~~~

Place them back in the exact location before starting the instance after restore. With multi-node/HA deployments, keep separate ID inventories and node-specific filesystems/configs per deployment architecture; never blindly copy one node identity to all nodes.

## 4. Setting RPO, RTO, and Backup Consistency Targets

Do not pick a backup schedule merely because it can run nightly. Start with recovery requirements:

- **RPO (Recovery Point Objective):** maximum acceptable change loss, usually measured in time.
- **RTO (Recovery Time Objective):** maximum time to return the service to an acceptable level.
- **Consistency target:** whether a consistent database snapshot suffices or the strongest application-level recovery point across DB/blobs is required.
- **Availability target:** acceptable Nexus downtime for backup quiescing.
- **Data growth:** DB/blob growth rate to estimate snapshot/restore durations.
- **Recovery scope:** a single repository, a single blob store, full instance, entire site, or disaster recovery.

Examples:

| Tier | Target RPO | Target RTO | Reference Strategy |
|---|---:|---:|---|
| Dev/test | 24 hours | 8 hours | Daily backups, periodic restores |
| Internal production | 4 hours | 4 hours | DB PITR/snapshots + synchronized blob backups |
| Critical artifact service | 15 minutes | 1 hour | HA/replication + frequent DB recovery points + storage protection |

These are internal design examples, not SLAs guaranteed by Sonatype. A smaller database PITR RPO does not mean the Nexus artifact RPO is equally small if blob stores lack matching recovery points at the same timestamps.

## 5. Strategies for Backing Up While Nexus Is Live

### 5.1. Understanding Online Limitations

For PostgreSQL-backed deployments:

- Nexus does not support a global read-only mode to freeze all write activity.
- Some ordinary download requests can still update database metadata.
- PostgreSQL backup tools can create a consistent database snapshot per PostgreSQL's mechanics.
- Blob store snapshots remain a separate storage system.
- Sonatype recommends backing up the database and repository data around the same time.
- If the strongest consistency between PostgreSQL and blob stores is needed, stop Nexus during the backup window.

Do not rely on disabling publish endpoints, blocking uploads at a reverse proxy, or merely halting CI deployments as proof of global read-only state; other requests may still write metadata.

### 5.2. Warm Copy + Final Quiesce Model

For very large file blob stores, a two-phase approach can reduce downtime if the backup tool and filesystem snapshots support this workflow:

1. While Nexus is online, perform an initial copy of blob data to reduce the amount copied during the maintenance window.
2. Enter the maintenance window, stop traffic, and wait for in-flight requests to finish.
3. Stop all Nexus nodes per the deployment procedure.
4. Execute a final incremental sync or blob store snapshot.
5. Back up PostgreSQL and filesystem data at the corresponding recovery point.
6. Write a manifest containing shared timestamps/backup IDs for all components.
7. Verify backup job completion, checksums, and storage snapshot status.
8. Start Nexus, check health, and reopen traffic.

The online initial copy phase is only a warm copy. Only the final sync/snapshot after the application stops counts as data aligned with the database recovery point under the strongest consistency model. Copy tools must support appropriate snapshot/atomic semantics; do not assume a single `rsync` while Nexus is running produces an application-consistent backup.

### 5.3. Synchronized Snapshots via Storage Orchestration

Some platforms support snapping multiple volumes/databases simultaneously or orchestrating pre/post hooks. You must verify:

- Do snapshots share a consistency group or merely a start time?
- Was the database quiesced/checkpointed per provider guidance?
- Did the filesystem/application flush pending writes?
- Does object store versioning/replication guarantee the recovery point is complete?
- Can all volumes/buckets be restored together under one backup identifier?

Fast snapshots do not equal consistent snapshots. If atomic/quiesce guarantees cannot be proven, use a maintenance window stopping Nexus for stronger consistency.

## 6. Backing Up PostgreSQL-Backed Deployments

With PostgreSQL, database backups are managed outside Nexus using PostgreSQL-native tools or the infrastructure/cloud provider's backup service.

### 6.1. Physical Approach: `pg_basebackup`

`pg_basebackup` creates a physical backup of a PostgreSQL cluster; suitable for physical backups, standbys, and cluster recovery. Illustrative command per Sonatype documentation:

~~~bash
pg_basebackup \
  -h postgres.internal \
  -U nexus_backup \
  -D /backups/nexus/pg-cluster \
  -P -v -Xs
~~~

The target directory must be empty or not yet exist. The `-Xs` option includes required WAL in this illustrative invocation; exact options, replication permissions, slot/WAL retention, and PostgreSQL versions must follow current PostgreSQL documentation for your environment. Do not copy sample commands directly into production without designing credentials, TLS, retention, and capacity.

### 6.2. Logical Approach: `pg_dump`

`pg_dump` creates a consistent snapshot of a single database while PostgreSQL continues serving reads/writes; it does not block other users like raw file backups. Custom-format example:

~~~bash
pg_dump \
  -h postgres.internal \
  -U nexus_backup \
  -d nexus \
  -Fc \
  -f /backups/nexus/nexus.dump
~~~

Restore custom format with `pg_restore` per tested procedures. For large databases or PITR/cluster-level recovery needs, evaluate physical backups/WAL or managed backups instead.

**Limitation to remember:** `pg_dump` consistency applies only to the database snapshot. It does not lock blob stores or synchronize timestamps between the database and object storage. If Nexus stays online while a blob snapshot is taken, metadata/blob operations may fall into different recovery points.

### 6.3. PITR and WAL

Point-in-time recovery (PITR) can recover PostgreSQL to a specific timestamp/transaction if base backups and WAL archives are intact. However, Nexus requires a corresponding blob store recovery point. Do not recover the database to an arbitrary timestamp if the blob store only has an earlier or later snapshot without a designed reconciliation procedure.

Document clearly:

- Base backup ID.
- WAL archive range and target recovery timestamp.
- Blob snapshot/version ID.
- Filesystem snapshot ID.
- Nexus maintenance window and start/stop times.
- Their mapping inside a single backup manifest.

## 7. Backing Up H2 Deployments

H2 is an embedded database with backup methods distinct from PostgreSQL. Sonatype supports offline backups and the `Admin - Backup H2 Database` task.

### 7.1. Offline Backup

Sonatype recommends regular offline H2 backups while Nexus is stopped:

1. Stop Nexus Repository.
2. Back up all of `data-dir/db`, not just one selected file.
3. Back up custom configurations and corresponding blob stores.
4. Back up other required filesystem data.
5. Save database, configuration, and blob backups in the same backup set.
6. Start Nexus after copying finishes.

Backing up H2 files while Nexus is modifying them can capture an inconsistent state.

### 7.2. `Admin - Backup H2 Database` Task

The `Admin - Backup H2 Database` task exports the database into a ZIP containing the database file. Database write access is temporarily paused while the task runs, so schedule it during off-peak hours.

The backup task handles only the database; you must still back up corresponding blob stores and required filesystem data at a compatible recovery point. Save the backup ZIP and blob backup under the same backup ID/time reference.

### 7.3. Restoring H2

1. Stop Nexus.
2. Restore all database files from the same backup point; do not restore individual files separately.
3. Restore corresponding blob stores backed up at the same time.
4. Restore node ID into `data-dir/keystores/node/` before startup if needed.
5. Start Nexus and verify.
6. If DB and blobs have different recovery points, apply the appropriate Data Repair workflow.

## 8. Backing Up Blob Stores and the Filesystem

### 8.1. File Blob Store

For file blob stores, back up the directory containing blobs. Default configurations usually place it under `data-dir/blobs`, though custom locations can reside outside.

If blob stores are backed up separately:

- Include all configured blob stores.
- Preserve corresponding paths/identities in the backup manifest.
- Avoid duplicating `data-dir/blobs` in another `data-dir` backup.
- Do not modify, delete, rename, or move blob files while Nexus is running.
- Use snapshot/copy tools with consistency mechanisms and verify completion.

### 8.2. Cloud Object Storage

For cloud-based persistent storage, use cloud provider-supported backup capabilities. For S3 blob stores, S3 replication can be part of backup/DR; Sonatype requires enabling versioning on both source and destination buckets to use replication.

Check replication status and lag; versioning/lifecycle policies; encryption/KMS key availability; backup identity access policies; object counts/sizes; and ability to restore required object versions and metadata.

Replication is not inherently an immutable backup: accidental deletion, compromised credentials, or misconfigured lifecycle rules can propagate to replicas depending on configuration. Combine versioning, retention/object lock where appropriate, separated permissions, and restore tests.

### 8.3. Filesystem and Configuration

Back up per inventory:

- Install directory and running version/build.
- Data directory, excluding blob stores already backed up separately.
- Node ID and required keystores.
- Custom configuration, TLS certificates/truststores, and integration files.
- Repository/blob store mappings and database connection configuration.
- External configuration/secrets references, without necessarily exporting plaintext secrets.
- Deployment/container manifests and infrastructure-as-code files needed to rebuild nodes.

Preserve checksums, owners, permissions, timestamps, paths, and version metadata. Avoid storing plaintext secrets in backup locations with broad access; encrypt and control keys.

## 9. Organizing Backup Manifests and Backup Sets

Each backup run needs a manifest showing all components belonging to the same recovery point:

~~~yaml
backup:
  id: nexus-prod-2026-11-30T010000Z
  instance: nexus-prod
  version: "3.x-build"
  database:
    type: postgresql
    method: pg_basebackup
    backup_id: pg-cluster-20261130-0100
    wal_archive: "wal-range-reference"
  blob_stores:
    - name: default
      type: file
      snapshot_id: blob-default-20261130-0102
    - name: docker
      type: s3
      bucket: nexus-docker-backup
      replication_marker: "version-id-or-marker"
  filesystem:
    data_snapshot: nexus-data-20261130-0102
    node_id_included: true
    config_revision: "prod-config-42"
  consistency:
    nexus_stopped: true
    window_start: "2026-11-30T00:55:00Z"
    window_end: "2026-11-30T01:10:00Z"
  validation:
    backup_jobs_passed: true
    restore_test_id: "restore-drill-2026-11"
~~~

This is an organization-defined sample manifest, not a mandatory Nexus schema. Replace placeholders with actual IDs/timestamps/checksums. Do not mark a backup successful if any blob store or database backup job has not completed.

The manifest must answer:

- Which database was backed up and by what method?
- Which blob stores, and what snapshot/version IDs?
- Which data directory, node ID, and config revision?
- Was Nexus stopped; at what times?
- Do components share the same recovery point?
- Does the backup have checksums/immutability/encryption?
- Did the latest restore test pass?

## 10. Scheduling Backups in Production

### 10.1. Example High-Consistency Backup Window

~~~mermaid
sequenceDiagram
    participant Ops as Operator
    participant Nexus
    participant DB as PostgreSQL
    participant Blob as Blob storage
    Ops->>Nexus: Enable maintenance / stop ingress
    Ops->>Nexus: Stop all Nexus nodes
    Nexus-->>Ops: All nodes stopped
    Ops->>DB: Create coordinated DB backup
    Ops->>Blob: Snapshot/copy all blob stores
    Ops->>Nexus: Backup data-dir, node ID and config
    DB-->>Ops: Backup ID and WAL/reference
    Blob-->>Ops: Snapshot IDs
    Ops->>Ops: Write backup manifest + checksums
    Ops->>Nexus: Start Nexus nodes
    Ops->>Nexus: Health and read/write verification
    Ops->>Ops: Close maintenance window
~~~

The exact order between database and storage must follow the chosen backup tools/providers; what matters is that the application performs no further mutations while the recovery point is captured and all snapshots are logged in one manifest. Do not apply this sequence mechanically to HA, managed databases, or object stores with distinct semantics.

### 10.2. Combined Schedule

| Backup Type | Reference Frequency | Objective |
|---|---|---|
| PostgreSQL PITR/WAL | Continuous or per DB policy | Reduce database RPO |
| Database base backup | Daily/weekly depending on size | Cluster recovery |
| Blob store snapshot/replication | Coordinated with DB recovery points | Artifact bytes |
| Filesystem/config/node identity | With backup set and on config changes | Rebuild Nexus |
| Full application-consistent backup | Per RPO and maintenance window | Provable restore point |
| Restore drill | Monthly/quarterly per criticality | Prove recoverability |

Actual frequency must balance RPO, stop duration, capacity, blob growth rate, and restore capability.

## 11. HA, Multi-Node, and Disaster Recovery

In HA or multi-node setups, treat Nexus as a unified deployment with an external database, shared/replicated blob storage, and node-specific filesystems/configurations.

- Identify which nodes serve traffic and how to drain all nodes.
- Synchronize stop/start per HA procedures.
- Back up external PostgreSQL and shared blob storage at matching recovery points.
- Back up configuration, certificates, and node identities for each node needing reconstruction.
- Protect load balancer/DNS/secret manager/volume mappings.
- Record replication lag and storage recovery points.
- Restore to an isolated environment before switching traffic.

Replicas do not automatically guarantee the database and blobs share the same transaction point. If the database backup uses PITR while blob replicas lag behind, the two components may be incompatible.

For a DR site, define which site is authoritative, the database promotion/failover process, and blob object recovery. Set separate RPOs for the database and blob stores and monitor skew. Do not claim zero data loss just because PostgreSQL uses synchronous replication if blob store replication remains asynchronous.

## 12. Restoring and Verifying Consistency

Restores must use components sharing the same backup ID/recovery point:

1. Provision target infrastructure/storage with required permissions and encryption keys.
2. Restore PostgreSQL or H2 using the method corresponding to the backup.
3. Restore all matching blob stores.
4. Restore filesystem/config/node ID in the exact locations.
5. Check Nexus version/Java/runtime compatibility.
6. Start Nexus in an isolated environment or maintenance mode.
7. Verify startup logs, database connectivity, and blob store availability.
8. Check repositories/components/assets and download a sample set.
9. Run Data Repair if inconsistencies exist per documentation/version.
10. Run health, read/write, and Maven/npm/Docker smoke tests.
11. Cut over traffic only after owner confirmation.

### 12.1. Data Repair Tasks from Nexus 3.84

Sonatype renamed data repair tasks in 3.84.0:

| Old Name | New UI Name |
|---|---|
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |

These two steps replace the old `Reconcile Component Database From Blob Store` task for documented recovery scenarios.

Procedure:

1. Select the target blob store.
2. Prioritize repositories needing recovery first if the blob store is very large.
3. Set a time range covering when skew could have occurred.
4. Run `Repair - Data Repair Plan` to generate a plan in `PLANNED` state.
5. Review the plan/results/logs via REST API and confirm impact.
6. Run `Repair - Execute Data Repair Plan` to execute the approved plan.
7. Verify plan completion and check assets/components after repair.

Running both tasks can be time-consuming. Sonatype warns that an old plan can become stale if the database/blob store changes after the plan was generated; regenerate or re-evaluate before execution. Do not run repair tasks as routine cleanup; use them for recovery/inconsistencies per runbooks.

## 13. Verifying That Backups Are Restorable

A backup job reporting success only confirms the copy/export tool finished. Restore drills are what prove backups are usable.

### 13.1. Backup-Level Validation

- Job statuses for PostgreSQL/H2, blob stores, and filesystem all succeeded.
- All blob store snapshots are present, including custom paths.
- Database backups and blob backups are linked in a shared recovery-point manifest.
- WAL/archive or snapshot IDs are recorded.
- Node ID/config revisions are preserved.
- Checksums/sizes/object counts are reasonable and encryption keys are available.
- Backups are copied to another failure domain per policy.
- Restore permissions do not rely on a compromised production account.

### 13.2. Restore Drill

1. Select a manifested backup set.
2. Restore into an isolated network/namespace.
3. Verify the database and blob stores share the same recovery point.
4. Start Nexus and inspect logs.
5. Query repositories/components and download sample artifacts per format.
6. Verify checksums against the release manifest.
7. Run health/writable and client smoke tests.
8. Measure actual RTO and record data lost relative to RPO.
9. Tear down the test environment per procedure and protect test data.

### 13.3. Metrics to Track

| Metric | Meaning |
|---|---|
| Backup duration | Window required to create a backup |
| Nexus downtime | Impact on consumers during quiescing |
| Last successful consistent backup | Latest time with complete DB/blob/filesystem |
| WAL retention gap | How far back PITR can reach |
| Blob snapshot/replication lag | Drift in storage recovery point |
| Backup bytes and growth | Capacity and cost |
| Restore duration | Actual RTO |
| Missing/mismatched asset count | Indicator of inconsistency |
| Restore test pass rate | Backup quality |

## 14. Common Consistency Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Component shows in DB but download fails | Missing blob or snapshot earlier than DB | Check blob recovery point and Data Repair/support workflow |
| Blob exists but component does not appear | Database snapshot older than blobs | `Repair - Data Repair Plan`, then review/execute plan |
| Incomplete Search/browse after restore | Metadata/index out of sync | Verify DB/blobs first; then rebuild index per guidance if needed |
| Restore has only a subset of repositories | Omitted custom blob store | Cross-check blob store inventory and manifest |
| H2 database corrupted after backup | Copied DB files while Nexus was running | Use offline backup or `Backup H2 Database` task |
| Database matches but Node metrics/Firewall reports missing | Missing node ID | Restore `data-dir/keystores/node/` to the right location |
| PostgreSQL PITR succeeds but assets fail | Blob snapshot does not match recovery time | Choose matching blob point or run repair per guidance |
| Replica has file but primary DB lacks record | Replication lag or mismatched DB/storage points | Check replication markers and recovery sequence |
| Backup storage succeeds but config missing | Backed up only blobs/database | Add filesystem/config/install inventory |
| Restore test too slow | Too few backups or huge blobs | Optimize snapshots, bandwidth, recovery tier, and rehearsals |

## 15. Practice Exercise: Online Backup with a Short Quiesce Window

**Context:** Production Nexus uses external PostgreSQL, one file blob store, and one S3 blob store. The system serves Maven, npm, and Docker. Goals are a 4-hour RPO, 4-hour RTO, and scheduled downtime under 15 minutes if backup technology permits.

### Task A — Inventory

1. Record PostgreSQL endpoint/version/backup method.
2. List all blob stores, backend types, buckets/paths, and sizes.
3. Record `data-dir`/`install-dir`, custom config, node ID, and certificates.
4. Confirm RPO/RTO with maintenance window approvers.
5. Choose a common backup ID for DB, blobs, and filesystem.

### Task B — Design Online Backup

1. Test an initial warm copy for the file blob store while Nexus is online.
2. Measure final delta bytes and duration.
3. Schedule traffic drain and Nexus stop.
4. During the stop window, capture final blob snapshots/syncs, DB recovery point, and matching filesystem snapshot.
5. For S3, record versioning/replication markers and confirm replication completed.
6. Record maintenance start/end, snapshot IDs, and WAL range in the manifest.
7. Start Nexus and verify read/write/status.

Note: if the warm copy tool cannot safely determine final deltas/snapshots, choose a full snapshot while Nexus is stopped rather than assuming an online copy is consistent.

### Task C — Test Restore

1. Stand up PostgreSQL and blob stores in an isolated environment.
2. Restore the exact backup ID for database, file blobs, and S3.
3. Restore node ID and config.
4. Start Nexus.
5. Inspect repositories, components, and assets for Maven/npm/Docker.
6. Run checksum and client smoke tests.
7. If mismatched, use the appropriate Data Repair plan and review before execution.
8. Measure RTO and count of missing/mismatched assets.

### Required Deliverables

| Evidence | Requirement |
|---|---|
| Backup inventory | Complete DB/blob/filesystem/node ID |
| Backup architecture | Warm copy, quiesce, and final snapshot boundaries |
| Backup manifest | Recovery-point IDs, WAL, snapshot markers |
| Downtime report | Stop/start timestamps and actual duration |
| Backup validation | Job status, checksums, capacity |
| Restore evidence | Nexus startup, repositories, and assets |
| Consistency report | Missing/mismatched items and repair results |
| RPO/RTO report | Actual measurements vs. targets |

**Pass Criteria:** database, blob stores, and filesystem data are backed up with traceable recovery points; if Nexus stays online during initial copies, a final consistent capture occurs within the designed quiesce window; restore test succeeds; and actual RPO/RTO are measured and accepted by the owner.

## 16. Production Checklist

- [ ] Database type, version, and supported backup method identified.
- [ ] All blob stores and custom locations identified.
- [ ] `install-dir`, `data-dir`, node ID, config, and certificates inventoried.
- [ ] RPO/RTO and consistency targets approved.
- [ ] Database and blob backups linked in a single recovery-point manifest.
- [ ] Understood that Nexus PostgreSQL does not support a global read-only mode.
- [ ] If strongest consistency is needed, plan exists to stop Nexus during the backup window.
- [ ] Online warm copies treated strictly as initial copies; final snapshots/deltas have clear boundaries.
- [ ] `pg_dump` consistency is not confused with application-wide consistency.
- [ ] H2 uses offline backup or `Admin - Backup H2 Database` properly.
- [ ] Blob store backups avoid missing custom locations and duplicating `data-dir/blobs`.
- [ ] S3 replication enables versioning on source and destination if used.
- [ ] Node ID restored to `data-dir/keystores/node/` prior to startup.
- [ ] Backups have encryption, access control, retention, and failure-domain separation.
- [ ] Restore test in an isolated environment passed.
- [ ] Version-appropriate Data Repair task identified and plan reviewed.
- [ ] Stale repair plans are not executed if data state has changed.
- [ ] Health, read/write, download/upload, and format smoke tests pass.
- [ ] Restore duration and data loss are within RTO/RPO.
- [ ] Owners assigned, backup schedules established, and periodic restore drills scheduled.

## 17. Official References

1. [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): overview of backups by database and storage deployment.
2. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): blob stores, node ID, filesystem, and database scope.
3. [Sonatype — Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html): `pg_basebackup`, `pg_dump`, backup consistency, and restore sequence.
4. [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): offline H2 backup, `Admin - Backup H2 Database`, and restore.
5. [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): `Repair - Data Repair Plan` and `Repair - Execute Data Repair Plan`.
6. [Sonatype — Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): database failures, backup restores, and reconciliation.
7. [Sonatype — Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html): same-site restore pattern, RPO/RTO, and restore tests.
8. [PostgreSQL — pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html): physical base backup.
9. [PostgreSQL — pg_dump](https://www.postgresql.org/docs/current/app-pgdump.html): logical database backup.

**Remember:** a consistent database backup does not automatically place blob store snapshots at the same point in time. Nexus PostgreSQL has no global read-only mode; if the strongest consistency is required, stop Nexus during the backup window and capture matching recovery points for the database, blob stores, and filesystem. H2 has offline backups or a dedicated task that pauses writes. Always preserve node ID, configuration, and all blob stores; test restores in an isolated environment; use version-appropriate Data Repair when database and blobs diverge; and measure actual RPO/RTO before trusting backups.
