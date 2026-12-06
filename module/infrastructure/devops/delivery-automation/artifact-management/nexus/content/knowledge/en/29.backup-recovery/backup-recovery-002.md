# Backing Up the Database Together with Corresponding Blob Stores

> **Chapter:** Backup and Recovery  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Planning and executing consistent backups for the database, blob stores, and file-system data of Sonatype Nexus Repository; distinguishing PostgreSQL and H2; defining RPO/RTO; verifying backups; restoring to the correct recovery point; and verifying and repairing consistency after recovery.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain how the database and blob store store two interconnected parts of data.
2. Identify the mandatory components in a restorable backup set.
3. Coordinate backup timing for the database and corresponding blob stores.
4. Select the appropriate backup procedure for PostgreSQL-backed or H2-backed deployments.
5. Protect the Node ID, application configuration, data directory, keystores, and external storage.
6. Distinguish snapshots, logical backups, physical backups, replication, and export tasks.
7. Restore the database and blob stores from the same recovery point.
8. Recognize the risks when the database and blob store are restored from different points in time.
9. Use Data Repair Tasks/Recovery Mode properly when metadata and storage diverge.
10. Test restores, measure RPO/RTO, and preserve evidence proving backups are usable.

**Key Principle:** the database holds metadata and references to blobs; the blob store holds artifact contents. Backing up the database without the corresponding blob stores, or backing up blob stores at a time that is too far out of sync, can create an inconsistent state after restore. Treat the database, blob stores, and required file-system data as a single backup set sharing the same recovery point. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

## 2. Where Does Nexus Store Data?

A Nexus Repository deployment has multiple data components:

| Component | Contents | Role in Restore |
|---|---|---|
| Database | Component/asset metadata, repository configuration, security/configuration records, and references | Enables Nexus to know where artifacts exist and how to serve them |
| Blob store | Binary content of artifacts, manifests, and blobs per repository format | Provides actual bytes for Maven/npm/Docker/Raw... |
| Data directory | Configuration, task state, keystore/node identity, and runtime data | Restores instance identity and configuration |
| Application/install directory | Nexus binaries, libraries, and deployment configuration | Requires a compatible version at startup |
| External services | PostgreSQL, S3/object storage, shared filesystem, secret manager, load balancer | Must have separate backup/restore per architecture |

Common default data directory example:

```text
../sonatype-work/nexus3
```

File-based blob stores typically reside under the data directory, in the `blobs` folder. This is only the default layout. Actual deployments may configure multiple blob stores at custom paths, object storage, or an external database. You must inventory configurations and the repository-to-blob-store mapping before backing up. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 2.1. The Database Does Not Contain All Artifact Bytes

The database holds metadata and references; the blob store holds file contents. For example, a Maven component has coordinates and asset records in the database, while the POM/JAR bytes live in the blob store.

If you restore a database newer than the blob store:
- The database may reference assets lacking corresponding bytes.
- Downloads may fail or assets may be missing.

If you restore a blob store newer than the database:
- Blobs/metadata exist in storage without corresponding records in the database.
- Orphaned data may appear or artifacts may not show up in Browse/Search.

Do not treat these two parts as independent backups that can be arbitrarily mixed.

### 2.2. Consistency Boundary Diagram

```mermaid
flowchart LR
  C["Maven / npm / Docker / CI client"] --> N["Nexus Repository"]
  N --> DB[("Database: component, asset metadata")]
  N --> BS[("Blob store: artifact bytes")]
  N --> FS[("Data directory: config, keystore, node ID")]
  DB -. "References blob records" .-> BS
  DB -. "Instance metadata and config" .-> FS
```

A valid recovery point must preserve the relationship between database records, blob contents, and corresponding configuration.

## 3. What Does a Complete Backup Set Require?

### 3.1. Database

- PostgreSQL: database backup/snapshot using PostgreSQL tools or a managed database provider.
- H2: offline copy of the entire database directory while Nexus is stopped, or the supported `Admin - Backup H2 Database` task.
- Do not use an H2 export task as a substitute for PostgreSQL backups.
- Do not restore a single database file from a multi-file backup set; use all files belonging to the same timestamp/recovery point.

### 3.2. Blob Stores

- File blob store: back up the directory containing blobs.
- S3/object blob store: use the cloud provider's backup/replication mechanism, ensuring IAM, encryption, versioning, and retention.
- Multiple blob stores: back up all stores referenced by repositories.
- Record the blob store name, bucket/path, region, encryption key, and repository mapping.

For S3 replication, Sonatype notes that both source and destination buckets must have versioning enabled. Replication does not automatically include the database; database backups must still be coordinated. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 3.3. Node ID

Each Nexus instance has its own unique ID. Back up the files in:

```text
$data-dir/keystores/node/
```

When restoring or moving to another server, place the Node ID files back in the exact location before starting Nexus. Sonatype states the Node ID is required for blob storage metrics (size/count) and Nexus Firewall reports to work properly after a restore/move. Do not lose it or generate a new ID if the goal is to recover the same instance identity. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 3.4. Application and Data Configuration

Back up/record:
- Application directory and Nexus version/build.
- Data directory, excluding `blobs` if backed up separately to avoid duplicating data.
- `nexus.properties` and custom JVM/launcher/service settings.
- Custom keystore/truststore, certificate chain, and TLS configuration.
- Scripts, scheduled task configurations, and organization-managed integration settings.
- Reverse proxy/load balancer config, DNS, and firewall rules in the infrastructure configuration repository.
- External database, object store, and encryption/KMS key references.

Do not record passwords, private keys, or plaintext secrets in the inventory. Use a secret manager and store references, owners, and rotation instructions.

### 3.5. Backup Set Manifest

Each backup set should have a manifest:

```yaml
backupSet:
  id: nexus-prod-2026-11-30T020000Z
  nexusVersion: "3.x.y"
  edition: "licensed-edition"
  database:
    type: postgresql
    recoveryPoint: "2026-11-30T02:00:00Z"
    backupReference: "vault://nexus/db/prod/backup-20261130"
  blobStores:
    - name: default
      type: file
      backupReference: "vault://nexus/blob/default/backup-20261130"
    - name: docker
      type: s3
      backupReference: "s3://dr-backup/nexus/docker/versioned-prefix"
  nodeIdBackup: "vault://nexus/node-id/prod"
  configBackup: "vault://nexus/config/prod/backup-20261130"
  encryptionKeyReference: "kms://platform/nexus-backup"
  validated: false
```

This is an internal record example, not a Nexus schema. Do not place credentials, secrets, or private keys directly in the manifest. `recoveryPoint` must reflect the actual timestamp of each backup object and the skew between them.

## 4. RPO, RTO, and Consistency Window

Before selecting a backup schedule, agree on two objectives:

- **RPO (Recovery Point Objective):** the maximum amount of data the organization agrees to lose, measured from the incident time back to the last recovery point.
- **RTO (Recovery Time Objective):** the target maximum time to restore the service to an acceptable operational level.

For example:
- 1-hour RPO: the organization accepts up to roughly 1 hour of recent publishes/metadata potentially being lost.
- 4-hour RTO: target to restore required resolve/publish capabilities within 4 hours.

These are example targets and must be approved based on criticality and cost.

### 4.1. Why Back Up Close Together in Time?

The database writes metadata and points to blobs; artifact uploads can touch both. If a database snapshot occurs at 02:00 while a blob store snapshot occurs at 04:00, artifacts uploaded in between may have blobs without metadata after restoring the 02:00 database. Conversely, if the database is newer than the blob backup, the database may point to bytes that were not restored.

Sonatype recommends backing up the database and repository data close together in time to minimize state drift. For PostgreSQL-backed deployments, Nexus has no global read-only mode; some download requests can also update metadata. If the strongest consistency between PostgreSQL and blob stores is needed, Sonatype advises stopping Nexus during the backup window. [Sonatype — PostgreSQL Backup and Restore](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

### 4.2. Choosing a Consistency Approach

| Approach | Consistency Level | Operational Impact |
|---|---|---|
| Stop Nexus, back up DB and blobs | Strong, easy to reason about recovery point | Downtime during backup window |
| Database snapshot + coordinated blob snapshot | Can achieve good results if storage/provider supports orchestration | Requires orchestration, timestamps, and thorough testing |
| Uncoordinated independent backups | High drift, risk of missing/orphaned artifacts | Avoid as a production strategy |

Do not assume database and object store snapshots share a transaction. Design appropriate freeze/write quiescence ordering or provider orchestration; document consistency guarantees in the runbook.

## 5. Backing Up PostgreSQL-Backed Deployments

PostgreSQL is Sonatype's recommended database for production deployments. Database backups must be performed outside Nexus using PostgreSQL-native tooling or the infrastructure provider's managed database backups. There is no Nexus task equivalent to `Admin - Backup H2 Database` for PostgreSQL. [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html)

### 5.1. Preparation

1. Identify PostgreSQL host/cluster, database name, version, and backup owner.
2. Select backup method: physical/base backup, WAL/PITR, or managed snapshot per PostgreSQL/provider standards.
3. Inventory all blob stores and storage classes.
4. Define RPO/RTO and retention.
5. Choose a backup window; if strongest consistency is required, put Nexus in maintenance/stop per runbook.
6. Verify database backups and blob snapshots can be tied to the same recovery point.
7. Back up required data directory, Node ID, configuration, and encryption references.
8. Ensure backups are encrypted, access-controlled, and stored in an appropriate off-site/independent failure domain.

### 5.2. PostgreSQL Physical Backup Example

The following command is a PostgreSQL tool example; adjust for version, authentication, replication role, and backup architecture:

```bash
pg_basebackup \
  --host=postgres.example.internal \
  --port=5432 \
  --username=nexus_backup \
  --pgdata=/backup/nexus/postgres/base \
  --format=plain \
  --wal-method=stream \
  --checkpoint=fast \
  --progress
```

Notes:
- Do not put literal passwords on the command line or in shell history.
- Use a protected credential file or secret injection per policy.
- Ensure the backup role and replication permissions are configured.
- Retain full WAL/archives if PITR is required.
- Do not arbitrarily gzip/ungzip PostgreSQL custom-format output; follow the backup tool's format.
- Verify exit codes, backup manifests, WAL availability, and logs.
- `pg_basebackup` is one option, not the only mandatory one. Cloud provider managed backups can be used.

### 5.3. Coordinating with Blob Stores

If the blob store is file-based:
- Snapshot/back up the directory containing blobs.
- Record the timestamp and source volume/snapshot ID.
- If using incremental file backups, perform an initial sync and a final sync/freeze per the storage tool's guidance; do not assume a single `rsync` while Nexus writes continuously produces a consistent snapshot.

If the blob store is S3:
- Use AWS's available backup/replication capabilities.
- Enable versioning on source and destination if relying on S3 replication.
- Protect bucket policies, KMS keys, and object lock/retention as needed.
- Record bucket, prefix, region, replication lag, and recovery permissions.
- Verify object versions are readable from the DR account/region.

### 5.4. No Global Read-Only Mode for PostgreSQL

For PostgreSQL-backed deployments, Nexus does not support a global read-only mode. Some downloads can write metadata to the DB. If the strongest consistency between the database and blob store is required, Sonatype guidance recommends stopping Nexus during the backup. If using online snapshots, understand and accept the database/provider and storage consistency model, then test restores. [Sonatype — PostgreSQL Backup and Restore](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

## 6. Backing Up H2-Backed Deployments

H2-backed deployments have two options in Sonatype documentation: offline backup of the database directory while Nexus is stopped, or the `Admin - Backup H2 Database` task.

### 6.1. Offline H2 Backup

This is the clearest option for consistency:

1. Put Nexus into a maintenance window.
2. Stop Nexus via the service manager/operating system.
3. Confirm the process has stopped.
4. Back up the entire `data directory/db` folder.
5. Back up all corresponding blob stores at the same recovery point.
6. Back up the Node ID and custom configuration/data files.
7. Record version, timestamps, backup tool, and checksums.
8. Start Nexus and verify the service.

Sonatype recommends periodic offline backups because copying database files while Nexus is running can catch files mid-modification. Do not copy selected individual files; back up the entire directory and restore all files from the same point in time. [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

### 6.2. Backing Up H2 via Scheduled Task

Nexus has the **Admin - Backup H2 Database** task:
- Configure Location as a relative path where Nexus saves backups.
- When executed, the task generates a ZIP containing the H2 database, such as `nexus.mv.db`.
- Write access is temporarily suspended while the task creates the backup.
- Sonatype recommends scheduling it during off-hours when appropriate.
- Blob stores containing components must be backed up at the same time the task runs.

The task creates a database backup; do not treat this ZIP as the entire Nexus deployment. You still need blob stores, the Node ID, and other file-system data per Prepare a Backup. [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

### 6.3. Restoring H2

1. Stop Nexus.
2. For offline backups, replace all files in `data directory/db` with the database files from the same point-in-time backup.
3. For task backups, extract the ZIP and replace database files according to the package/timestamp.
4. Restore blob stores corresponding to that exact recovery point.
5. Restore Node ID files to `data directory/keystores/node`.
6. Restore required configuration/data files.
7. Check ownership/permissions.
8. Start Nexus and inspect startup logs.
9. Verify component/asset consistency, repositories, and canary downloads.

Do not restore individual database files from a multi-file backup set. Do not pair an H2 database from one timestamp with a blob store from another timestamp without an appropriate reconciliation plan.

## 7. Backing Up Blob Stores

### 7.1. File Blob Store

For file blob stores:
- Identify the actual path in the repository configuration.
- Back up the complete directory matching the database recovery point.
- Preserve directory layout and file metadata.
- Preserve permissions, owner, and timestamps if supported by backup tooling.
- Encrypt backups at rest and control read access.
- Verify snapshot/backup completion, not just job scheduling.

If backing up the data directory at the same time as backing up blobs separately, exclude `data directory/blobs` from the second data-directory backup to avoid data duplication and cost.

### 7.2. S3/Object Blob Store

For object stores:
- Use provider-native backup/replication.
- Protect bucket, versioning, region, replication rules, KMS keys, and IAM.
- Ensure the Nexus DR identity can read objects at the destination.
- Record bucket/version/prefix and replication status.
- Test restoring sample objects and representative data volumes.
- Do not back up only the database assuming object references will self-recover.

Sonatype states that S3 replication can be used in a backup/DR strategy; both source and destination buckets must have versioning enabled. For other storage providers, follow provider documentation on supported backup/recovery. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 7.3. Multiple Blob Stores

If an instance uses multiple blob stores:
1. Inventory every blob store.
2. Map repositories to blob stores.
3. Back up every store referenced by repositories.
4. Record individual timestamps and snapshots/references.
5. Verify encryption keys and DR access.
6. Do not miss dedicated stores for Docker, Raw, or newly created repositories.
7. Coordinate all snapshots with the database recovery point.

### 7.4. Node ID and Storage Metrics

Restore the Node ID from backup into the correct path before startup. After restore, verify:
- The node identity is preserved accurately.
- Blob store size/count metrics display valid numbers.
- Nexus Firewall reports, if used, operate properly.
- The node does not mistakenly register another instance's identity.

## 8. Backing Up the Application Directory and Configuration

Save:
- Nexus installation directory/version/build.
- Data directory metadata and configuration.
- `nexus.properties`, JVM args, and service unit/container configuration.
- Custom certificates/keystores/truststores.
- Reverse proxy/ingress/load balancer config.
- Repository export/inventory, Blob Store mappings, and task configurations.
- Secret references, encryption key IDs, owners, and rotation runbooks.
- License/entitlement references per internal security procedures.

Application binaries can be reinstalled from the corresponding package/container image, provided the exact version and deployment configuration are known. Do not restore a different install version and attach the data directory without checking compatibility and upgrade paths. Do not mix config backups from one version with database/blob snapshots from a different schema state.

## 9. Encryption, Access Control, and Off-Site Copies

Backups contain proprietary binaries, metadata, repository names, user/configuration state, and sometimes sensitive data. Protect:
- Encryption in transit and at rest.
- KMS/encryption key backups or key recovery procedures.
- IAM/ACLs separated from production admins.
- MFA/approvals for backup delete/restore actions.
- Immutable retention/object lock if policy requires ransomware protection.
- Off-site or cross-account/cross-region copies.
- Auditing of backup downloads/restores/deletes.
- No secrets written into manifests or job logs.

Do not put database dumps, blob snapshots, and encryption keys together in a single bucket/account where one compromised Nexus credential can delete everything. Separate blast radii across production, backup operators, and DR operators.

## 10. Verifying That Backups Are Restorable

A successful backup job only proves the tool produced output; it does not prove the output can be restored.

### 10.1. Automated Verification

After every backup:
- Check exit codes and job status.
- Confirm files/snapshots/objects exist.
- Record size, checksum/manifest, and timestamps.
- Verify the database backup completion marker/manifest.
- Verify blob snapshot/versioning/replication status.
- Verify Node ID/config backup.
- Cross-check backup set IDs and recovery point drift.
- Send alerts if any component is missing or overdue.

### 10.2. Restore Drills

Periodically restore into an isolated environment:
1. Provision equivalent database/storage.
2. Restore the database.
3. Restore blob store snapshots from the same recovery point.
4. Restore Node ID and appropriate configuration.
5. Start Nexus using the version recorded in the manifest.
6. Check startup, health, repository list, and Blob Store mappings.
7. Search sample components.
8. Download sample artifacts and compare SHA-256.
9. Test multiple representative formats.
10. Run a read-only CI canary or test pipeline.
11. Record restore duration and any encountered errors.
12. Tear down/retain the drill environment per security policy.

Do not test restores directly over production. Use an isolated network/hostname to prevent clients or pipelines from accidentally publishing into the DR test environment.

### 10.3. Multi-Layer Verification

| Layer | Evidence |
|---|---|
| Backup artifacts | Database dump/snapshot and blob objects exist |
| Integrity | Checksums/manifests can be re-read |
| Consistency | Database and blob stores share the same recovery point |
| Application | Nexus starts up with no startup corruption |
| Repository | Hosted/proxy/group configurations display properly |
| Artifact | Search and download return correct bytes/digests |
| Pipeline | Consumers can read artifacts via endpoints |
| Operations | Metrics, logs, auth, and alerts function |

## 11. Restoring the Database and Blob Stores

### 11.1. General Principles

Before restoring:
- Open an incident/change record.
- Choose a validated backup set.
- Confirm target RPO/RTO.
- Stop/isolate Nexus to prevent writes to storage while replacing data.
- Confirm database, blob stores, and config share the same recovery point.
- Preserve the current broken state for forensics if necessary.
- Verify version/schema compatibility.
- Assign database, storage, and Nexus operators.

### 11.2. General Restore Order

```mermaid
flowchart TD
  A["Declare recovery and freeze writes"] --> B["Select validated backup set"]
  B --> C["Restore PostgreSQL/H2 database"]
  C --> D["Restore corresponding blob stores"]
  D --> E["Restore Node ID and required config"]
  E --> F["Start Nexus in isolated/controlled mode"]
  F --> G["Verify health and data consistency"]
  G --> H{"DB/blob consistent?"}
  H -->|Yes| I["Run read/write canaries"]
  H -->|No| J["Recovery Mode / Data Repair Tasks"]
  J --> K["Verify repair results"]
  K --> I
  I --> L["Return traffic and monitor"]
```

In practice, exact DB/blob/config sequencing must follow the chosen backup method and storage provider; the diagram shows the overall control flow. Do not start Nexus with a new database and old blob store actively being written to by another production instance.

### 11.3. Restoring PostgreSQL

1. Restore PostgreSQL using the corresponding method used for backup (PostgreSQL-native or cloud provider).
2. Restore blob stores at the matching recovery point.
3. Restore required Nexus file system data, including Node ID/config.
4. Check database role/connection, schema, and permissions.
5. Start Nexus in a controlled manner.
6. Inspect logs and health.
7. If DB/blobs are out of sync, execute the documented Data Repair workflow; for self-hosted deployments, Recovery Mode and Data Repair Tasks are used for reconciliation.

Sonatype notes that PostgreSQL backup/restore must be performed outside Nexus by PostgreSQL-native or provider tooling; database and blob storage restores must be coordinated. [Sonatype — PostgreSQL Backup and Restore](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

### 11.4. Restoring H2

1. Stop Nexus.
2. Restore all database files from an offline backup or task backup of the same timestamp.
3. Restore blob stores backed up at the same time.
4. Restore Node ID into the proper location.
5. Restore custom config and verify file permissions.
6. Start Nexus.
7. Check startup logs, health/status, and repositories.
8. Test search/downloads and digests.

If the database and blob stores were created at different times, Sonatype instructs running the appropriate reconciliation to fix discrepancies. Do not manually edit records via SQL or manually delete blobs.

## 12. Data Repair When Database and Blob Stores Diverge

### 12.1. Why Do Mismatches Happen?

An artifact has three related pieces of data:
1. Binary file written to storage.
2. Metadata file saved in the same directory as the binary.
3. Database entry written for Nexus to manage the component/asset.

Restoring the database and blobs from different points in time can leave one of these three parts inconsistent.

Examples:
- Database backup older than blobs: blobs/metadata may exist while database rows are missing.
- Database backup newer than blobs: database rows reference missing binaries.
- Wrong restore of a single blob store: only a subset of repositories/formats fail.
- Replication lag: destination bucket lacks all objects at the desired recovery point.

### 12.2. New Tasks Starting in Nexus 3.84.0

Sonatype renamed Data Repair Tasks in Nexus Repository 3.84.0:
- **Verify and Repair Data Consistency** renamed to **Repair - Data Repair Plan**.
- **Execute Plan Data Repair** renamed to **Repair - Execute Data Repair Plan**.

The new tasks replace **Reconcile Component Database From Blob Store** for recovery scenarios, offering faster and more flexible execution; they can scope time ranges and prioritize blob stores/repositories. [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html)

### 12.3. Safe Repair

1. Keep Nexus in recovery/maintenance mode per documentation and support guidance.
2. Select the right database and blob store snapshots.
3. Run the verify/plan step to identify discrepancies.
4. Review the plan and impact before executing.
5. Repair only a well-understood scope; save the report/plan output.
6. Monitor task logs.
7. Re-verify consistency after repair.
8. Verify component search, asset downloads, and checksums.
9. If the mismatch is severe or results are unclear, contact Sonatype Support before executing destructive repairs.

Do not run repair tasks repeatedly via trial-and-error. Do not manually delete database rows or blobs via SQL/filesystem. Repair is a state-changing operation; keep a forensic copy and prior state backup beforehand.

## 13. Common Backup/Restore Mistakes

| Mistake | Consequence | How to Avoid |
|---|---|---|
| Backing up only the database | Metadata points to non-existent blobs | Back up DB together with blob stores |
| Backing up only the blob store | Artifact bytes exist but metadata/config missing | Include database and data files |
| DB and blob snapshots skewed in time | Missing/orphaned components/assets | Coordinate recovery points |
| Copying H2 while Nexus writes | Database backup may be inconsistent | Offline backup or H2 backup task |
| Restoring a single H2 file | Incomplete database | Restore all files from the same timestamp |
| Using H2 backup task for PostgreSQL | Wrong backup mechanism | PostgreSQL-native/provider tooling |
| Forgetting Node ID | Blob metrics/Firewall reporting fail after restore/move | Back up and restore the node directory |
| Forgetting custom config/keystores | TLS, proxy, auth, or integrations fail | Inventory configs and secrets |
| Backup missing KMS key | Data exists but cannot be decrypted | Back up keys/DR access per policy |
| Never running restore drills | Unknown whether backups are usable | Test restores periodically |
| Confusing blob replication with DB backup | DR site missing metadata or object versions | Protect database and object store in parallel |
| Manually editing DB/blobs | Further corrupts references/indexes/metadata | Use supported restore/Data Repair flows |

## 14. Designing a Backup Schedule and Retention Policy

A plan must be based on RPO/RTO and artifact churn:

| Group | Policy Example | Notes |
|---|---|---|
| PostgreSQL | Continuous/WAL archiving + periodic base backups or managed snapshots | Test PITR and DB restore |
| H2 | Offline backup or scheduled H2 backup task | Write access is suspended during the backup task |
| File blob store | Coordinated volume snapshots/incremental backups | Timestamps align with DB |
| S3 blob store | Versioning + replication/backup | Requires source/destination versioning if using replication |
| Node ID/config | Back up after every change and with each backup set | Preserve identity/config |
| Full restore drill | Periodically per criticality and after architecture changes | Measure actual RTO |

Retention should include:
- Latest backup sufficient to meet RPO.
- Daily/weekly/monthly points per policy.
- Off-site/cross-account copies.
- Immutable retention if needed against ransomware.
- Legal/compliance retention as appropriate.
- Backup expiration/deletion workflow with approval and auditing.

Do not retain everything indefinitely if cost/secret exposure grows; also do not delete the last restore-tested backup in a recovery chain. Verify the WAL/PITR chain remains intact to reach desired recovery points.

## 15. Lab: Creating a Backup Set and Performing an Isolated Restore

**Context:** a Nexus lab has Maven hosted, npm proxy, Docker hosted, and two blob stores. Database is PostgreSQL or H2 depending on the lab.

### Part A — Inventory

1. Record Nexus version/edition and database type.
2. Record application directory and data directory.
3. List repositories and Blob Store mappings.
4. Record file/object-store paths, buckets, regions, and encryption key references.
5. Back up Node ID, custom config, and keystores/truststores.
6. Define RPO, RTO, and target recovery point.

### Part B — Backup

For PostgreSQL:
1. Choose a PostgreSQL-native/provider backup method.
2. Choose a backup window; if strongest consistency is needed, stop Nexus.
3. Back up the database and blob stores at corresponding points in time.
4. Back up Node ID/config.
5. Record manifest, timestamps, checksums, and exit statuses.

For H2:
1. Choose offline backup or `Admin - Backup H2 Database` task.
2. If offline, stop Nexus and back up the full database directory.
3. Back up blob stores at the same recovery point.
4. Back up Node ID/config.
5. If using the task, record the ZIP location and verify the write suspension window.

### Part C — Restore Drill

1. Create an isolated host/VM/container and corresponding database/storage.
2. Restore the DB.
3. Restore blob stores from the same recovery point.
4. Restore Node ID/config.
5. Start Nexus and inspect logs.
6. Verify consistency/Data Repair plan if needed.
7. Search for a Maven component and download its POM/JAR.
8. Download a representative npm package, Docker image manifest/layers, and Raw artifact.
9. Compare SHA-256 against the release manifest.
10. Run a read-only CI canary and verify client trust/authorization.
11. Measure RTO and data lost relative to the recovery point to calculate RPO.
12. Record errors, owners, and improvement actions.

### Lab Results Table

```text
Nexus version / edition: _________________________________
Database type/version: ___________________________________
Application directory: ___________________________________
Data directory: __________________________________________
Blob store inventory/mapping: ____________________________
Backup set ID: ___________________________________________
Database backup method/reference: _________________________
Blob backup references: __________________________________
Database recovery point: _________________________________
Blob recovery point(s): __________________________________
Maximum recovery-point drift: ____________________________
Node ID/config backup verified: ___________________________
Encryption key/DR access verified: _______________________
Backup integrity/checksum: ________________________________
Isolated restore start/end: _______________________________
Restore duration (RTO): ___________________________________
Data loss window (RPO): __________________________________
Consistency check/Data Repair result: _____________________
Artifact readback/digest verification: ____________________
Pipeline canary result: ___________________________________
Follow-up / owner / review date: __________________________
```

## 16. Self-Check Questions

1. Why must the database and blob stores be backed up together?
2. What information does the database store, and what does the blob store store?
3. What components does a Nexus backup set require besides the database?
4. Where is the Node ID stored and why must it be restored?
5. How does RPO differ from RTO?
6. Why are database and S3 blob store snapshots not inherently atomic?
7. What tools are used to perform PostgreSQL backups?
8. Why does Nexus lack a global read-only mode for PostgreSQL?
9. When should Nexus be stopped for the strongest consistency?
10. How does H2 offline backup differ from the `Admin - Backup H2 Database` task?
11. Why is H2 write access suspended while the task runs?
12. Why should individual database files never be restored separately?
13. What condition is required for source and destination S3 buckets if using replication?
14. How should `data directory/blobs` be handled if backed up separately?
15. Why does a successful backup not prove a successful restore?
16. How did Data Repair Task names change starting in Nexus 3.84.0?
17. When is Recovery Mode or contacting Sonatype Support necessary?
18. Why shouldn't database/blob files be edited directly?
19. What should a restore drill verify regarding artifacts and pipelines?
20. What factors must backup retention balance?

## 17. Official References

1. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — backing up database, blob stores, Node ID, install/data directories, and consistency.
2. [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) — H2/PostgreSQL workflow branching and DR.
3. [Sonatype — Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html) — PostgreSQL-native/provider backups, consistency, and restore.
4. [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html) — offline H2 backup, scheduled task, and restore.
5. [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html) — repair plan/execute plan and consistency reconciliation from 3.84.0.
6. [Sonatype — Database Options](https://help.sonatype.com/en/database-options.html) — database choices and legacy OrientDB status.
7. [Sonatype — Backup and Restore in Amazon Web Services](https://help.sonatype.com/en/backup-and-restore-in-amazon-web-services.html) — database snapshots, object storage, and RPO/RTO.
8. [Sonatype — Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html) — database/storage failures and recovery.
9. [PostgreSQL — pg_basebackup](https://www.postgresql.org/docs/current/app-pgbasebackup.html) — physical base backup tool.

> **Completion Criteria:** the backup set contains the database, all corresponding blob stores, Node ID, and required configs with clearly recorded recovery points; PostgreSQL/H2 procedures match the database type; backups are encrypted and have off-site protection; restore drill completes in an isolated environment; artifact readback/digests and pipeline canary pass; RPO/RTO are measured; and mismatches are resolved via supported Recovery Mode/Data Repair workflows without manual DB/blob edits.
