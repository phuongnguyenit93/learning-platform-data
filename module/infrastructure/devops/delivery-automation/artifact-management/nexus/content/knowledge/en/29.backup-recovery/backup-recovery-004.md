# Choosing an H2 or PostgreSQL Backup Strategy According to Current Documentation

## Lesson Objectives

Nexus Repository stores metadata and configuration in its database, while the actual package contents reside in the Blob Store. A backup containing only the database or only the Blob Store is insufficient to restore a properly functioning Nexus instance. The database may point to blobs that no longer exist; conversely, the Blob Store may contain artifacts for which the database lacks metadata to search and serve. You must protect the database, Blob Store, and required filesystem data at corresponding recovery points, then verify the backup with an actual restore test.

Nexus Repository supports two database options for new deployments: embedded H2 and external PostgreSQL. Their backup strategies differ significantly. For H2, you can stop Nexus and back up all database files, or use the **Admin - Backup H2 Database** task, which temporarily suspends database writes during export. For PostgreSQL, backups are performed using PostgreSQL native tools or a managed database service outside Nexus; Nexus does not provide a PostgreSQL backup task equivalent to the H2 task. PostgreSQL is Sonatype's recommended option for production. (Sonatype: https://help.sonatype.com/en/backup-and-restore.html; https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)

This lesson belongs to the **Backup and Recovery** chapter in the module on operating Sonatype Nexus Repository to manage and distribute artifacts in build/release workflows. After this lesson, you will be able to:

- Identify the database in use and the support conditions for H2/PostgreSQL.
- Compare offline H2 backup with the Admin - Backup H2 Database task.
- Design PostgreSQL backups using native tools or a managed database service.
- Coordinate database backups with Blob Store backup/replication at corresponding recovery points.
- Identify filesystem data that must be protected, especially the Node ID and configuration.
- Choose RPO/RTO targets and backup schedules suited to your workload.
- Build separate restore runbooks for H2 and PostgreSQL.
- Recognize database/blob mismatches and use Recovery Mode/Data Repair Tasks appropriate for your version.
- Validate backups using restore drills, checksums, and consumer smoke tests.
- Protect backups against loss, unauthorized access, ransomware, and misaligned retention.
- Distinguish between same-site restore, disaster recovery, and high availability.
- Avoid unsupported operations such as copying a single H2 file while active or directly modifying blob/database storage.

> **Scope:** Nexus Repository 3.x Self-Hosted; embedded H2 and external PostgreSQL. Menus, task names, database requirements, recovery tasks, and APIs vary by version/edition. Example PostgreSQL commands must be adapted to your actual PostgreSQL version and backup system. This lesson does not consider a backup successful until a restore is verified. Nexus Repository Cloud uses a backup model managed by Sonatype and does not directly use this Self-Hosted runbook.

## 1. Understanding What Data Must Be Backed Up

A Nexus deployment contains multiple related types of data:

| Component | Role | Needs Protection? | Why |
|---|---|---|---|
| Database | Component/asset metadata, repository configuration, security, and application state | Yes | Nexus uses metadata to locate and serve artifacts |
| File Blob Store | Binary artifacts and metadata files in blob layout | Yes | Contains the actual package contents |
| S3/object Blob Store | Binary artifacts outside the local filesystem | Yes | Requires backup/replication via object storage mechanisms |
| Node ID | Instance identifier | Yes | Certain blob metrics/reports depend on the Node ID |
| Data directory filesystem | Configuration, keystores, certificates, and files required for deployment | Selectively | Restores the exact identity and configuration |
| Installation directory | Nexus binaries and runtime files | Managed separately | Can be reinstalled at the exact version, but version/config must be pinned |
| Logs | Investigation and audit logs | Per policy | Supports incident investigation, compliance, and troubleshooting |
| External configuration/secrets | Service files, environment, secret manager references | Separate plan | Must restore endpoints, TLS, identity, and permissions |

Sonatype emphasizes that the database stores pointers to the Blob Store containing components/assets. If the database and blobs are not backed up together, the database may reference non-existent blobs. Therefore, a backup must include the database and repository data brought to a new location at corresponding recovery points. (https://help.sonatype.com/en/prepare-a-backup.html)

### 1.1. Database and Blob Store Are One Logical Dataset

~~~mermaid
flowchart TD
    Client["Maven / npm / Docker clients"] --> Nexus["Nexus Repository"]
    Nexus --> DB["Database"]
    Nexus --> Blob["Blob Store(s)"]
    DB -->|Metadata and blob references| Blob
    Backup["Backup coordinator"] --> DBB["Database backup"]
    Backup --> BB["Blob Store backup / snapshot"]
    Backup --> FS["Filesystem data + Node ID"]
    DBB --> Recovery["Consistent recovery point"]
    BB --> Recovery
    FS --> Recovery
    Recovery --> Restore["Restore and validate"]
~~~

For example, the database records Maven component 2.7.1 and an asset path pointing to blob B. If the database is backed up at 02:00 but the Blob Store snapshot is taken at 03:00, the two backups may reflect two different states. An artifact uploaded between those two timestamps may appear on only one side. Depending on the direction of drift, a restore can produce metadata missing its blob or orphaned blobs without a database row.

### 1.2. Data to Protect Beyond the Database and Blobs

Sonatype documentation requires backing up the Node ID in:

~~~text
$data-dir/keystores/node/
~~~

Each Nexus Repository instance has its own ID. When restoring or migrating to another server, the Node ID must be restored to the exact location so that blob storage metrics and certain Nexus Firewall reports work properly. In addition, identify the configuration/certificates/keystores and data directory files required for your specific deployment. (https://help.sonatype.com/en/prepare-a-backup.html)

### 1.3. Do Not Back Up the Installation Directory as If It Were All Nexus Data

Clearly distinguish:

- Installation directory: Nexus binaries/runtime.
- Data directory: H2 database if used, configuration, keystores, logs, and data managed by Nexus.
- Blob Store: may reside inside or outside the data directory, on a filesystem or object storage.
- PostgreSQL: a database service located outside the Nexus instance.

Backing up only the installation directory does not restore repository components.

## 2. Choosing H2 or PostgreSQL

### 2.1. Quick Comparison

| Criterion | Embedded H2 | External PostgreSQL |
|---|---|---|
| Database location | Inside Nexus data directory | Separate database service |
| DB backup method | Offline file backup or Admin - Backup H2 Database task | PostgreSQL native tools or managed DB backup |
| Backup task in Nexus | Dedicated task available | No equivalent PostgreSQL backup task |
| Backup impact | H2 backup task temporarily suspends database writes | No global read-only mode; for strongest consistency, stop Nexus during the backup window |
| Blob Store | Backed up separately, coordinated to the recovery point | Backed up separately, coordinated to the recovery point |
| Scale/production | Suitable for testing/small scale within supported limits | Sonatype's recommended option for production |
| Container deployment | H2 is not supported per current System Requirements | PostgreSQL is used in container deployments per supported guidance |
| Restore | Restore the exact matching DB files + blobs from the same point in time | Restore PostgreSQL + blobs + filesystem data, then validate/reconcile |
| Operations | Simple initially, but requires downtime or a task with write pause | Requires DBA/managed DB operations and coordination between Nexus and storage |

Sonatype currently states that H2 only supports workloads up to 200,000 requests/day or 100,000 components; workloads exceeding these limits are unsupported, and container-based deployments are unsupported with H2. Sonatype recommends external PostgreSQL for all production deployments. Check the System Requirements for your exact version before deciding. (https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)

### 2.2. Choose Based on Your Current Deployment, Not Just Preference

If an instance is currently running H2, you cannot simply edit a configuration file and treat it as PostgreSQL. Database migration is a separate project requiring Sonatype-supported procedures and tools. This lesson only covers choosing a backup/restore strategy for your existing database.

If using PostgreSQL, you must identify the database endpoint, version, schema/owner, backup service, WAL/PITR policy, and restore permissions. Blob Store backups must be coordinated with the database recovery point.

### 2.3. Decision Tree

~~~mermaid
flowchart TD
    Start["Identify Nexus database"] --> H2{"Embedded H2?"}
    H2 -->|Yes| H2Limit["Check H2 size, component/request limits, deployment type"]
    H2Limit --> H2Method{"Backup method"}
    H2Method -->|Maintenance window available| Offline["Stop Nexus + copy full DB directory"]
    H2Method -->|Use H2 task| Task["Admin - Backup H2 Database"]
    Offline --> Pair["Back up matching Blob Store + Node ID/filesystem"]
    Task --> Pair
    H2 -->|No| PG["External PostgreSQL"]
    PG --> PGMethod["PostgreSQL native or provider backup"]
    PGMethod --> Consistency["Coordinate DB and Blob Store recovery points"]
    Consistency --> PairPG["Include Node ID and required filesystem data"]
    Pair --> Validate["Restore drill + validate"]
    PairPG --> Validate
~~~

## 3. Preparing RPO, RTO, and Backup Scope

### 3.1. RPO and RTO

- **RPO (Recovery Point Objective):** the maximum amount of data loss an organization can tolerate, typically measured as the time between the most recent backup/recovery point and an incident.
- **RTO (Recovery Time Objective):** the target time to bring Nexus back to providing service at an acceptable level.

Examples:

| Profile | Example RPO | Example RTO | Backup Direction |
|---|---:|---:|---|
| Small lab/dev | 24 hours | 1 day | Daily backup, restore when needed |
| Build platform team | 4 hours | 4 hours | Scheduled DB snapshot/native backup + blob snapshot |
| Production artifact service | 15 minutes to 1 hour | 1–4 hours | PostgreSQL PITR/WAL + blob replication/versioning and tested runbook |
| Multi-region critical | Per business impact | Per failover design | DR pattern with replication, standby, and periodic testing |

These are planning examples, not Sonatype guarantees. Choose targets based on the impact of losing artifacts, rebuild speed, upstream dependencies, release frequency, and SLAs.

### 3.2. Defining Backup Scope

Create an inventory:

- Database engine/version and endpoint.
- Database/schema name, role/owner, and extensions.
- All Blob Stores, filesystem/object storage types, and locations.
- Nexus data directory.
- Node ID directory.
- Required certificates/keystores and custom configuration.
- Nexus version/build, Java version, and deployment manifests.
- Reverse proxy/TLS/network configuration.
- CI/CD secrets and service account recovery process.
- Audit/log archive if required by policy.

Do not store database passwords, tokens, or private keys in an unencrypted backup manifest. Backup encryption keys must have an independent recovery process.

### 3.3. Backup Metadata Manifest

Each recovery point should have a manifest:

~~~yaml
backupId: nexus-prod-2026-11-30T020000Z
nexus:
  version: "3.x.y"
  edition: "self-hosted"
  deployment: "single-node"
database:
  engine: "PostgreSQL"
  version: "supported-version"
  backupType: "PITR/base-backup"
  recoveryPoint: "2026-11-30T02:00:00Z"
blobStores:
  - name: "default"
    type: "file"
    backupId: "snapshot-default-0205"
  - name: "docker"
    type: "s3"
    backupId: "replication-marker-0203"
filesystem:
  dataDirSnapshot: "nexus-data-snapshot-0204"
  nodeIdIncluded: true
validation:
  checksumManifest: "SHA256SUMS"
  restoreTest: "pending"
~~~

This YAML is an illustrative internal manifest, not a Nexus API schema. Database/blob/filesystem timestamps must be recorded accurately so operators know whether recovery points are compatible.

## 4. Common Backups for Both H2 and PostgreSQL

### 4.1. Blob Store Backup

For a file Blob Store, back up the directory containing the blobs. A common configuration places it at:

~~~text
$data-dir/blobs
~~~

If a Blob Store is configured at a separate path outside the data directory, you must back up the exact path from the repository/blob store configuration. If you back up the entire data directory while also backing up the Blob Store separately, exclude the corresponding blob directory from the data-directory archive to avoid large duplication. (https://help.sonatype.com/en/prepare-a-backup.html)

For cloud/object storage:

- Use the cloud provider's backup/snapshot/replication mechanisms.
- For an S3 Blob Store, S3 replication can be part of your backup/DR strategy.
- Verify versioning/immutability and the ability to recover deleted objects.
- Record bucket, region, prefix, lifecycle, and encryption key references.
- Verify replication lag and delete-marker behavior per your design.

Replication increases availability, but does not automatically replace immutable backups. An accidental deletion or ransomware event can replicate to the destination without proper versioning/retention.

### 4.2. Filesystem Data

Back up the parts of the data directory required by Sonatype or needed for your specific deployment:

- Node ID: `$data-dir/keystores/node/`
- Required Nexus configuration and properties.
- Security keystores/certificates according to the instance design.
- Custom configuration stored outside the database.
- Operational metadata files that your runbook depends on.

Do not restore old configuration files over a newer configuration without assessing version compatibility. Maintain deployment configuration and secret references as part of infrastructure-as-code.

### 4.3. Database and Blob Store at the Same Recovery Point

A recovery point must record:

1. Database snapshot/backup/PITR timestamp.
2. Blob Store snapshot/backup/replication marker for each store.
3. Data directory/filesystem snapshot.
4. Node ID.
5. Nexus version and deployment configuration.

If you cannot stop Nexus, accept that the backup may have drift between the database and Blob Store. In that case, you must have a recovery/reconciliation procedure and tests proving you can recover. For the strongest consistency requirements, stop Nexus during the backup window according to the PostgreSQL-backed deployment guidance. (https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

## 5. H2 Strategy: Offline Backup

### 5.1. When Should You Use It?

Offline backup is a straightforward way to avoid copying database files while H2 is being modified. Sonatype recommends periodically backing up database files while Nexus is stopped; backing up while Nexus is running risks capturing files while they are actively changing. (https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

### 5.2. Offline Backup Procedure

1. Announce the maintenance window and stop publish/download traffic if needed.
2. Check running tasks and wait for them to complete.
3. Stop Nexus Repository and confirm the process has stopped completely.
4. Copy the entire `$data-dir/db` directory; do not select a single file.
5. Back up the corresponding Blob Stores in the same recovery window.
6. Back up the Node ID and required filesystem data.
7. Generate checksums for the archives/snapshots.
8. Record the version, timestamp, backup destination, and operator.
9. Transfer the backup to separate storage, encrypt it, and verify permissions.
10. Start Nexus and verify health/smoke tests.

Illustrative Linux shell example after the service is stopped:

~~~bash
BACKUP_ROOT="/mnt/backup/nexus"
DATA_DIR="/nexus-data"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

mkdir -p "$BACKUP_ROOT/$STAMP"
tar -czf "$BACKUP_ROOT/$STAMP/h2-db.tar.gz" \
  -C "$DATA_DIR" db
tar -czf "$BACKUP_ROOT/$STAMP/node-id.tar.gz" \
  -C "$DATA_DIR" keystores/node

sha256sum "$BACKUP_ROOT/$STAMP/"*.tar.gz \
  > "$BACKUP_ROOT/$STAMP/SHA256SUMS"
~~~

This example only backs up the DB directory and Node ID for illustration; an actual runbook must back up the Blob Stores along with required configuration files and keep database/blob recovery points aligned. Do not run the example without verifying the exact data directory, filesystem permissions, volume mounts, and service state.

### 5.3. Why Must You Copy the Entire DB Directory?

Database files form a consistent set. Do not pick an individual file, rename files, or copy them while the process is open. Sonatype requires backing up the complete `$data-dir/db` directory when offline. When restoring, replace all DB files together from the same point-in-time; do not mix files from multiple timestamps. (https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

## 6. H2 Strategy: Admin - Backup H2 Database Task

### 6.1. How It Works

Nexus provides the **Admin - Backup H2 Database** task. Configure the Location field with a relative path where Nexus should store the backup. When the task runs, Nexus exports backup data and creates a ZIP containing the H2 database file `nexus.mv.db`. Database write access is temporarily suspended while the task creates the backup; Sonatype recommends scheduling the task during off-hours when appropriate. (https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

### 6.2. Configuring the Task

In the Nexus UI:

1. Open **System → Tasks** (menu names may vary by UI/version).
2. Click **Create task**.
3. Select **Admin - Backup H2 Database**.
4. Set a task name and a relative Location.
5. Choose an appropriate schedule; prefer low-traffic hours.
6. Save and test-run in staging.
7. Monitor task state/logs until completion.
8. Confirm the ZIP is created, has a reasonable size, and passes checksum verification.
9. Copy the backup ZIP to independent storage; do not keep it solely on the same Nexus volume.
10. Back up the Blob Stores and filesystem/Node ID at the same recovery point.

Do not place the backup directory on the same single filesystem used by Nexus if a disk failure could wipe out both the source and the backup.

### 6.3. Impact of Write Suspension

During the task export, database writes are paused. Operations that create or update metadata may wait; therefore, the task should run when build/publish activity is low. Do not assume the task has completed simply because the ZIP file appears; check the task result/log and verify archive integrity.

### 6.4. Restoring an H2 Task Backup

1. Stop Nexus.
2. Locate the configured backup directory and identify the ZIP timestamp to restore.
3. Extract the ZIP.
4. Replace the files in `$data-dir/db` with the database files from the backup package.
5. Restore the corresponding Blob Store backup created at the same time.
6. Restore the Node ID and required filesystem configuration.
7. Start Nexus.
8. Check startup logs, repository/component browsing, and artifact downloads.
9. If DB/blob recovery points are out of sync, run a supported reconciliation procedure.

Do not restore only the H2 ZIP while skipping the Blob Store. The database backup must be paired with the matching Blob Store recovery point. (https://help.sonatype.com/en/configure-and-run-the-backup-task.html)

## 7. PostgreSQL Strategy: Native and Provider Tools

### 7.1. Principles

For PostgreSQL-backed Nexus, database backups are managed outside Nexus using PostgreSQL-native tools or the infrastructure provider's backup capabilities. There is no Nexus task equivalent to Admin - Backup H2 Database for PostgreSQL.

Nexus Repository does not support a global read-only mode for PostgreSQL deployments; normal operations, including certain download requests, can still update the metadata database. For the strongest consistency between the PostgreSQL database and Blob Stores, Sonatype recommends stopping Nexus during the backup window. (https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

### 7.2. Choosing a PostgreSQL Backup Method

| Method | Purpose | Considerations |
|---|---|---|
| pg_dump logical backup | Exports database/schema to a logical file | Restore can take a long time on large databases; choose an appropriate format |
| pg_basebackup physical backup | Backs up the entire PostgreSQL cluster/data directory | Must satisfy PostgreSQL version/replication requirements |
| Continuous archiving + WAL/PITR | Recovers to a point in time | Must protect base backups and continuous WAL, and test replay |
| Managed database snapshots/PITR | Uses the cloud provider's backup service | Check retention, region, encryption, cross-account, and restore permissions |

Choose tools based on scale, RPO/RTO, PostgreSQL version, and provider. Custom-format backups from `pg_dump` are already compressed; do not arbitrarily gzip/unzip custom-format files afterward.

### 7.3. pg_dump Example

Example logical backup using custom format:

~~~bash
export PGHOST="postgres.example.org"
export PGPORT="5432"
export PGDATABASE="nexus"
export PGUSER="nexus_backup"

pg_dump --format=custom \
  --file="/mnt/backup/nexus/nexus-20261130.dump"
~~~

Use a password file or secret manager per your PostgreSQL policy; never put passwords directly on the command line or commit them into scripts. Ensure the backup role has appropriate privileges and that the database, schema, and extensions are included.

Commands are illustrative. Database names, schemas, users, TLS, network settings, and options must come from your actual deployment. Consult the `pg_dump` documentation for your exact PostgreSQL version.

### 7.4. pg_basebackup Example

Sonatype provides the following example:

~~~bash
pg_basebackup \
  -h remote_server_ip \
  -U backup_user \
  -D /mnt/backups/pg_cluster_backup \
  -P -v -Xs -R
~~~

Here, `-h` is the PostgreSQL host, `-U` is the backup user, and `-D` is the backup directory; the target directory must be empty or not yet exist. The `-P`/`-v` options display progress/verbose output, `-Xs` streams WAL, and `-R` creates standby configuration where appropriate. Check PostgreSQL documentation regarding replication privileges, WAL methods, and compatibility before use. (https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

### 7.5. WAL and Point-in-Time Recovery

If your required RPO is smaller than the interval between full backups, design continuous archiving/WAL or managed PITR:

- Protect base backups and continuous WAL streams.
- Monitor WAL archive lag and failures.
- Test restoring to a target timestamp/LSN.
- Keep the database recovery point compatible with the Blob Store recovery point.
- Encrypt and replicate WAL to an independent failure domain.
- Periodically test restores when WAL is missing or archiving is interrupted to prove alerts work.

PITR only recovers the database to the chosen point in time. It does not automatically bring the Blob Store to the same point in time; you must coordinate object/file snapshots or run post-restore data repair when necessary.

### 7.6. Backing Up PostgreSQL While Nexus Is Running?

From PostgreSQL's perspective, online backup tools can produce a consistent database backup using PostgreSQL mechanisms. However, Nexus and the Blob Store are two separate data systems. Nexus does not have a global read-only mode in a PostgreSQL deployment; active requests can update metadata in the database. For the strongest consistency between the DB and blobs, stop Nexus during the backup window. If the business cannot tolerate downtime, you must design snapshots/replication + Recovery Mode/Data Repair, define an acceptable RPO, and test multiple restore scenarios; do not claim this is an atomic snapshot simply because each service individually reports backup success. (https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html)

## 8. Restoring PostgreSQL-Backed Nexus

### 8.1. Restoration Order

Sonatype's general runbook:

1. Restore PostgreSQL using the native/provider recovery matching your backup method.
2. Restore the corresponding Blob Stores.
3. Restore required Nexus filesystem data.
4. Start/reconnect Nexus as planned.
5. Validate the environment.
6. If the database and Blob Store are out of sync, run the supported reconciliation procedure.

Before enabling production traffic, restore the matching version, configuration, and Node ID. When restoring to a new server, ensure the Node ID from the backup is placed in the exact location specified by the Prepare a Backup guide. (https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html; https://help.sonatype.com/en/prepare-a-backup.html)

### 8.2. Restoring a Logical Dump (Example)

Example of restoring a PostgreSQL custom dump into a prepared database:

~~~bash
pg_restore \
  --host="postgres.example.org" \
  --port="5432" \
  --username="nexus_restore" \
  --dbname="nexus" \
  --verbose \
  "/mnt/backup/nexus/nexus-20261130.dump"
~~~

Depending on schemas, owners, extensions, privileges, and your restore strategy, you must prepare an empty database or follow your DBA/provider's exact restore procedure. Never overwrite an active Nexus database. For production, use a change window, verify the target database, and take a snapshot before restoring.

### 8.3. Restoring a Physical Backup/PITR

Use the corresponding PostgreSQL-native recovery:

- Stop Nexus to prevent application writes.
- Restore the cluster/data directory or provision a managed DB instance from the snapshot/PITR.
- Verify the PostgreSQL version, ownership, extensions, and connectivity.
- Verify the recovery point timestamp.
- Restore the corresponding Blob Stores and filesystem data.
- Only after the DB/storage pair is verified should Nexus be started.

Do not mix `pg_restore` commands for logical backups with physical base backup procedures; they are two different backup types.

## 9. Database and Blob Store Out of Sync: Recovery Mode and Data Repair

### 9.1. Why Do Mismatches Occur?

Adding an artifact involves multiple steps: the binary is written to storage, a metadata file is written alongside the artifact, and a database row is created. If the DB backup and Blob Store snapshot occur at two different times, discrepancies can arise across these three data sources:

- A database row exists, but the blob/metadata file is missing.
- The blob and metadata file exist, but the database row is missing.
- The metadata file and database row are inconsistent.
- An artifact was deleted/restored at one recovery point, while the rest did not align with the same point in time.

Sonatype Data Repair Tasks are designed to compare and reconcile these differences. (https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html)

### 9.2. Task Names from Nexus 3.84+

In Nexus Repository 3.84.0, the UI task names changed:

| Old Name | New UI Name from 3.84.0 |
|---|---|
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |

These new tasks replace Reconcile Component Database From Blob Store for documented recovery scenarios. They allow selecting a time range, Blob Store, and preferred repositories. API/task IDs may differ from UI labels; verify in your instance. (https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html)

### 9.3. Safe Repair Procedure

1. Preserve the original backups untouched; do not overwrite them.
2. Stand up Nexus in a recovery/isolated environment.
3. Identify the DB and Blob Store recovery points, the drift window, and the missing time span.
4. Enable Recovery Mode per Sonatype guidance when the scenario requires it.
5. Run Repair - Data Repair Plan to preview proposed changes.
6. Review the plan, repositories, Blob Stores, time range, and reconciliation direction.
7. Only run Repair - Execute Data Repair Plan after approval.
8. Inspect task logs and results.
9. Verify component/asset browsing, sample downloads, and checksums.
10. Once consistent, perform post-recovery checks before opening traffic.

Never run execute repair blindly in production without understanding the plan. If a DB row points to a non-existent blob, repair may not be able to recreate the binary; you will need another backup or the upstream/source artifact.

### 9.4. Never Edit the Database or Blobs Directly

Do not use SQL DELETE/INSERT to fix component metadata, and do not delete or copy files inside the blob directory via shell to "repair" a repository. Use Recovery Mode, Data Repair Tasks, support runbooks, and Sonatype-supported tools. Direct manipulation can break references across the database, metadata, and blobs.

## 10. Protecting Backups Against Co-Located Failure

### 10.1. Separate Failure Domains

Backups should not reside solely on the same disk, VM, account, or region as Nexus:

- File backups: copy to separate storage, a different account, or an immutable backup vault.
- Object storage: replicate to a different account/region with appropriate versioning/object lock.
- PostgreSQL: store base backups + WAL/PITR on independent storage.
- Secrets/encryption keys: keep in a KMS/vault with a separate recovery process.
- Backup manifests/checksums: store alongside the backup and in your runbook management system.
- Access: separate the roles that create backups, delete backups, and perform restores.

### 10.2. Encryption and Permissions

- Encrypt backups at rest and in transit.
- Use dedicated service identities with least privilege.
- Enable auditing for backup read/delete/restore operations.
- Isolate immutable backups from standard production credentials.
- Never store plaintext database passwords or private signing keys inside unencrypted archives.
- Manage key recovery; encrypted backups with lost keys are equivalent to lost backups.

### 10.3. Retention

Retain multiple recovery points:

- Daily/weekly snapshots aligned with RPO/RTO.
- Monthly/quarterly archives for audit or release recovery.
- PITR/WAL retention covering the recovery window.
- Immutable copies per ransomware policy.
- Pre-upgrade/pre-migration snapshots.

Retention must cover both the database and the Blob Store. Keeping database backups for 90 days while retaining Blob Store data for only 7 days can leave older recovery points without corresponding binary data.

## 11. Testing Backups and Restore Drills

### 11.1. A Green Backup Job Does Not Prove Recoverability

A restore drill must verify:

1. Files/archives can be read, extracted, or restored without error.
2. The PostgreSQL/H2 database opens cleanly.
3. Nexus starts and loads repository configuration.
4. Component/asset metadata appears.
5. Artifacts can be downloaded from repository endpoints.
6. Digests/sizes match the manifest.
7. Security/users/roles and TLS work.
8. Node ID and blob metrics are valid.
9. Proxy/hosted/group repository smoke tests pass.
10. RTO/RPO targets are met.

### 11.2. Building a Representative Test Set

| Repository Type | Required Test |
|---|---|
| Maven hosted | Download a release JAR/POM and verify SHA-256 |
| Maven proxy | Resolve a cached artifact; if testing upstream, verify cache/reachability |
| npm hosted/proxy | Query package/version, download tarball, and check integrity |
| Docker | Pull image by tag/digest, verify manifest/layers |
| Raw | GET file, compare size/checksum |
| Security | Log in with a test user, verify roles/privileges |
| Group | Resolve/download via group URL |
| Task | Check task list/logs after restore |

Do not merely confirm that the UI login succeeds; repositories may appear in the UI while Blob Store or database pointers remain broken.

### 11.3. Verifying Backup Checksums

After creating archives:

~~~bash
sha256sum nexus-backup-*.tar.gz > SHA256SUMS
sha256sum --check SHA256SUMS
~~~

For object storage, use appropriate checksum/provider validation; ETag is not always the object's MD5 when multipart upload or encryption is used. Store checksum manifests outside the same failure domain as the backup, or sign the manifest.

### 11.4. Restore Drills and Reporting

Record:

- Backup ID/recovery timestamp.
- Database engine/version/method.
- Blob Store snapshots.
- Nexus version/Node ID.
- Start/end duration for each step.
- Component/asset counts before and after.
- Sample digest validation.
- Whether RPO/RTO targets were met.
- Repair tasks executed and follow-up plans.
- Operator/reviewer/approval.

## 12. Same-Site Restore, DR, and HA Are Not the Same

### 12.1. Same-Site Restore

This is the foundational pattern: back up Nexus periodically and restore at the same site when corruption or data loss occurs. It requires sufficient storage, an appropriate RPO, and restore testing. Sonatype considers this the baseline pattern before implementing more complex DR. (https://help.sonatype.com/en/backup-same-site-restore.html)

### 12.2. Disaster Recovery Site

DR requires protecting the database, Blob Store, and filesystem in a different failure domain. Replication lag determines RPO; provisioning, startup, networking, and validation determine RTO. You must rehearse both failover and failback, not simply create bucket/database replicas.

### 12.3. High Availability

HA keeps the service running when a node fails; backups protect against accidental deletion, corruption, or logical data loss. Replicas do not automatically replace backups because deletion or corruption can propagate to all nodes/replicas. HA/standby databases also need their own backup/PITR and restore plans.

Sonatype does not support an active/active PostgreSQL cluster under current requirements; the two-node model referenced in sizing is an active writer and a read node for failover/backup, not two simultaneous writers. (https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)

## 13. Upgrades and Migrations: Back Up Before Changing

Before a Nexus upgrade or database migration:

1. Review the upgrade path and compatibility matrix.
2. Identify Nexus/Java/PostgreSQL versions.
3. Back up the database, Blob Store, and filesystem at the same recovery point.
4. For PostgreSQL, ensure backups or PITR are configured and verified.
5. Record configuration and the Node ID.
6. Perform the upgrade/migration in staging or according to the runbook.
7. Validate repositories, downloads, uploads, and tasks.
8. Only open production traffic after smoke tests pass.

Sonatype requires a configured and verified PostgreSQL database backup or PITR prior to upgrading. Downgrading a Nexus version is not supported as a simple reverse operation; to roll back a version, you must restore the instance from backup according to the documentation. (https://help.sonatype.com/en/upgrade-nexus-repository.html)

## 14. Troubleshooting

| Symptom | Possible Cause | Remediation |
|---|---|---|
| H2 backup task takes a long time | Large database or task running during peak hours | Check task logs, schedule off-hours, check destination capacity |
| H2 backup ZIP exists but restore fails | Archive missing files, copy error, or mismatched timestamp restore | Verify checksums, use the complete package from the same timestamp |
| H2 DB restored but components fail to download | Blob Store not from the same recovery point | Restore matching Blob Store; run repair plan if needed |
| PostgreSQL restored but Nexus throws schema/permission errors | Wrong version, owner, extensions, or schema | Check PostgreSQL logs, owner/extensions, and Nexus version |
| Database has component but blob is missing | DB backup is newer than Blob Store | Data Repair/recovery workflow; recover binary from backup/upstream |
| Blob has files but cannot be browsed | Blob snapshot is newer than DB | Repair plan to recover metadata if feasible |
| Restored to new server, metrics are wrong | Node ID was not restored properly | Restore files from `keystores/node` to the exact location |
| WAL/PITR cannot reach target timestamp | WAL archive gap or insufficient retention | Check archive status, base backups, and WAL chain |
| Backup job green but checksum fails | Copy/storage corruption or mismatched manifest | Quarantine backup, use another recovery point, inspect storage |
| Restore succeeds but RTO exceeds target | Large blob volume, slow restore network, or slow DB recovery | Optimize throughput, parallelism, and test plan |
| H2 chosen for container | H2 is unsupported for container deployments | Migrate to PostgreSQL following the supported migration path |
| Data repair task name does not match UI | Renamed starting in Nexus version 3.84 | Use Repair - Data Repair Plan/Execute Plan per your version |

### 14.1. When to Stop and Call Sonatype Support?

- PostgreSQL database corruption or inability to start.
- Recovery Mode/Data Repair reports unclear errors.
- Large Blob Store/database mismatch with risk of metadata loss.
- Restoring could cause production artifact loss or affect multiple repositories.
- Incompatible migration/upgrade backup.
- Unable to identify a safe recovery point.

Preserve the original backups, task logs, Nexus logs, PostgreSQL logs, manifests, and timeline. Do not run multiple destructive repair attempts against your only restored copy.

## 15. Hands-On Exercises

### Exercise 1 — Identify Database and Backup Scope

On a staging Nexus instance, identify H2 vs. PostgreSQL, data directory, Blob Store types, Node ID, and filesystem configuration. Create an inventory, RPO/RTO, retention policy, and owner assignments.

### Exercise 2 — H2 Offline Backup/Restore

1. Stop staging Nexus.
2. Back up the full `data-dir/db`, Blob Store, and Node ID.
3. Generate `SHA256SUMS` and copy to independent storage.
4. Stand up a separate restore environment.
5. Restore the exact full DB files and Blob Store from the same recovery point.
6. Start Nexus, download a Maven/Raw sample, and verify its checksum.

### Exercise 3 — H2 Backup Task

Create an Admin - Backup H2 Database task in staging. Observe write suspension and task results, inspect the ZIP, restore in a separate environment alongside a Blob Store backup, and compare component counts before and after.

### Exercise 4 — PostgreSQL Native Backup

In staging using PostgreSQL:

1. Identify the DB owner, version, schema, extensions, and backup role.
2. Create a `pg_dump` custom backup or `pg_basebackup` per your DBA's chosen method.
3. Coordinate the backup with a Blob Store snapshot.
4. Record the recovery point and checksums.
5. Restore DB + Blob Store + filesystem into an isolated environment.
6. Run consumer smoke tests.

### Exercise 5 — Simulate DB/Blob Mismatch

Using a disposable staging instance: create a DB recovery point and a Blob Store point with timestamp drift, then restore them. Run Repair - Data Repair Plan, review the plan, and then Execute Data Repair Plan. Verify which artifacts/metadata are reconciled and document what cannot be recovered.

### Exercise 6 — RPO/RTO Testing

Measure total time for backup, offsite copy, PostgreSQL restore, Blob Store restore, Nexus startup, and validation. Compare against targets; adjust frequency, storage throughput, and automation to meet RPO/RTO.

### Exercise 7 — Pre-Upgrade Backup

Create a pre-upgrade checklist including PostgreSQL backup/PITR verification, Blob Store snapshot, Node ID, configuration, version inventory, and restore test. Make a go/no-go decision based on evidence.

## 16. Acceptance Checklist

- [ ] Database engine/version and deployment topology are accurately identified.
- [ ] H2 has been evaluated against request/component limits and container support.
- [ ] A workload-appropriate decision between H2 and PostgreSQL has been made; production prioritizes PostgreSQL per Sonatype guidance.
- [ ] Database backups and Blob Store backups have corresponding recovery points.
- [ ] All Blob Stores are backed up, including external file/object storage.
- [ ] Node ID in `data-dir/keystores/node` is backed up.
- [ ] Filesystem configuration/certificates/keystores needed for recovery are identified.
- [ ] H2 offline backup stops Nexus and copies the entire `data-dir/db`.
- [ ] H2 Backup Task is scheduled off-hours and write suspension is verified.
- [ ] H2 restore uses all files from the same timestamp without mixing partial files.
- [ ] PostgreSQL backup uses native/provider tools rather than looking for an H2 backup task equivalent.
- [ ] PostgreSQL consistency plan accounts for Nexus lacking a global read-only mode.
- [ ] If strong consistency is required, a backup window that stops Nexus is established.
- [ ] PITR/WAL chain is monitored and restore-tested if used.
- [ ] Backups are encrypted, checksummed, stored outside the failure domain, and have appropriate immutable copies.
- [ ] Encryption keys/secret recovery has an owner and an independent procedure.
- [ ] RPO/RTO and retention are approved by business/security.
- [ ] Periodic restore drills are conducted, timed, and validate artifact checksums.
- [ ] Recovery Mode/Data Repair task naming is known for your Nexus version.
- [ ] Execute repair is never run without reviewing the plan and keeping original backups.
- [ ] SQL/database tables and blob directories are never modified directly.
- [ ] Pre-upgrade/pre-migration backups and verified restore paths exist.
- [ ] Same-site restore, DR, and HA have separate runbooks.
- [ ] Each recovery point has an owner, approval, logs, checksum manifest, and chain of custody.

## Official References

1. [Sonatype — Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): overview of backup strategies by H2/PostgreSQL and Blob Store.
2. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): Blob Store, Node ID, filesystem, and database backup scope.
3. [Sonatype — Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): offline H2 backup, Admin - Backup H2 Database, and restore.
4. [Sonatype — Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html): native/provider backup, consistency, restore, and reconciliation.
5. [Sonatype — Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): Recovery Mode, data repair plan/execute, and task names from Nexus 3.84.0.
6. [Sonatype — Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): H2 limits, PostgreSQL recommendation, and database requirements.
7. [Sonatype — Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html): foundational backup/restore pattern and RPO/RTO.
8. [Sonatype — Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): database/blob consistency, recovery, and HA considerations.
9. [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): backup/PITR prerequisites and post-upgrade validation.
