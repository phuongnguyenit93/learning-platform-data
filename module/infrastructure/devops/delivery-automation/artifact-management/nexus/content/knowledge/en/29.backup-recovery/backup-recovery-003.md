# Preserving Required Data Directories, Configuration, Keys, and Node Identity

> **Chapter:** Backup and Recovery
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Scope:** Designing consistent backup/restore for Sonatype Nexus Repository, including the database, blob stores, data/application directories, custom configuration, encryption secrets, and node ID; validating recoverability; and preparing for disaster recovery.

## 1. Learning Objectives

After this lesson, you will be able to:
1. Explain why the database and blob stores must be backed up at corresponding recovery points.
2. Identify the data that must be preserved in `$data-dir`, `$install-dir`, PostgreSQL/H2, and object storage.
3. Build an inventory of configuration, encryption secrets, certificates, service identities, and node IDs.
4. Distinguish PostgreSQL backup procedures from embedded H2 procedures.
5. Establish RPO/RTO targets and backup schedules suited to workloads.
6. Restore in an isolated environment and verify metadata/blob consistency and artifact downloadability.
7. Use version-appropriate Data Repair Tasks when the database and blob storage diverge.
8. Create a recovery runbook with evidence, approvals, rollback, and disaster recovery steps.

**Core Principle:** Nexus stores metadata/configuration in the database and bytes in blob stores. Backing up the database without blob stores, or restoring the two parts from non-matching points in time, can produce component metadata pointing to missing blobs or blobs without metadata. You must protect both alongside required identity/configuration files, then prove it with a restore test.

## 2. Where Does Nexus Store Data?

### 2.1. Two Primary Directories

| Directory | Contents | Role in Backup |
| --- | --- | --- |
| `$install-dir` | Application, Java libraries, startup scripts, and installation configuration files | Tracks version/build and reproducible configuration; directory is typically replaced during upgrades |
| `$data-dir` | Data managed by Nexus, metadata, runtime configuration, keys, logs, and persistent data | Primary component to protect and preserve across upgrades/restores |

The default data directory is typically `sonatype-work/nexus3` relative to the installation directory, though operators can change it. Do not assume actual paths from default examples; verify runtime configuration and deployment manifests.

### 2.2. Important Components in the Data Directory

| Relative Path | Contents | How to Handle |
| --- | --- | --- |
| `db/` | Embedded H2 database when H2 is used | Back up all files at the same recovery point; not used with external PostgreSQL |
| `blobs/` | File blob stores if configured with the default relative path | Back up separately by storage method; avoid duplication if already backed up separately |
| `etc/` | Runtime configuration and customizations | Preserve, review secrets/certificates before archiving |
| `keystores/` | Keys generated/managed by Nexus, including node identity | Back up; specifically preserve `keystores/node/` |
| `log/` | Active/archived logs and task logs | Retain per investigation/audit policy |
| `tmp/` | Temporary data | Generally not a primary recovery source; evaluate per version/use case |
| `health-check/` | Cached health reports | Can be regenerated depending on features; verify requirements |

With external PostgreSQL, `$data-dir/db` is not the primary database. The database must be backed up using PostgreSQL tools or the corresponding managed database service.

### 2.3. Blob Stores Can Reside Outside the Data Directory

Nexus repositories are configured to point to a blob store or blob store group. Storage can be:

- A file system directory;
- Network/shared storage;
- Cloud object storage such as S3 or an equivalent service;
- A blob store group combining multiple locations/storage types.

Backups must follow the **actual location of each blob store**, not just copy `$data-dir`. Sonatype recommends placing blob stores outside `sonatype-work` for resilient/HA deployments; this also facilitates backup management and shared storage.

Do not rename, edit, or delete blob files directly in storage to manage repositories. Nexus obfuscates/renames content and manages metadata; filesystem operations outside Nexus can break consistency.

## 3. Database and Blob Stores Must Match

### 3.1. Relationship Between Metadata and Binaries

Each artifact typically involves three related layers of data:

1. The binary written to blob storage.
2. A metadata file about the artifact saved alongside the blob per Nexus's mechanism.
3. Database entries/metadata and references pointing to the blob.

The database can contain pointers to blobs; the blob store can also hold artifacts lacking database records if backups/restores are not from the same point in time.

### 3.2. Why Back Up at the Same Recovery Point?

Example:

| Time | Event | Result When Backups Skew in Time |
| --- | --- | --- |
| 10:00 | Database snapshot | No metadata for artifact A yet |
| 10:03 | CI publishes artifact A, blob is written | Blob A exists |
| 10:05 | Blob store snapshot | Contains blob A, but DB snapshot does not reference it |
| Restore | Using 10:00 DB + 10:05 blob | Artifact A may become orphaned/unindexed |

The reverse can also happen: the database backup already references component B, while an older blob backup does not yet contain binary B. Consumers see the metadata but fail to download the file.

Sonatype requires scheduling database and repository data backups at approximately the same time to minimize skew. With PostgreSQL, Nexus has no global read-only mode; some download requests still update metadata. If the strongest consistency is required, stop Nexus during the backup window.

### 3.3. A Backup Is Not Just a Database Dump

A decryptable/restorable backup requires:

- An appropriate database snapshot;
- Corresponding blob stores from the same/matching point;
- Required file system data;
- Node ID;
- Encryption secrets/key material and custom trust/config if used;
- An inventory of Nexus version, license/deployment settings, and external dependencies.

A database SQL/ZIP file alone cannot recreate an entire repository.

## 4. Preserving Configuration, Secrets, Encryption Keys, and Node ID

### 4.1. Runtime Configuration

Protect configurations maintained under `$data-dir/etc` and deployment-specific custom configurations:

- Repository/blob store configuration;
- PostgreSQL connection settings (do not expose passwords in backup indexes);
- JVM/runtime settings and service configuration needed for reproduction;
- Reverse proxy/ingress routes and TLS settings;
- LDAP/SSO/SMTP/proxy/IQ integration endpoints;
- Custom properties, scripts/task definitions if still supported;
- Certificates/truststores and private keys used by Nexus.

`$install-dir` contains the base application/Java/config and is typically replaced during upgrades. Retain the Nexus installer/image digest and deployment manifests; do not assume restoring an old installation directory onto another version works without following upgrade/recovery instructions.

### 4.2. Encryption Secrets

Nexus can encrypt secrets/credentials in the database. If a deployment uses a custom encryption key or secrets file, the exact file, path, permissions, and corresponding version must be protected and restored.

- Store keys in a secret manager/vault with access control and auditing;
- Back up required keys via an independent secure channel;
- Track key IDs, active dates, and rotation history;
- Do not store plaintext keys in the same general bucket as database dumps;
- Verify keys are available before starting a recovered instance;
- In HA, all nodes need access to the secrets file/keys per documentation.

If an encryption key is lost, encrypted credentials may become undecryptable. If keys are rotated out of order, Nexus may fail to read encrypted values. Do not perform re-encryption during an upgrade; follow a separate key rotation procedure.

### 4.3. Re-encryption and Rotation

If an encryption key must be changed:

1. Identify the active key and previous keys in use.
2. Back up the database, blobs/config, and secrets file prior to the operation.
3. Prepare the secrets JSON file following the release schema.
4. For HA, ensure all nodes have the files/keys before activating the key via a rolling procedure.
5. Execute the re-encryption API/task following Sonatype guidance for the exact version.
6. Verify integrated secrets remain readable.
7. Keep the previous key as required for migration/rollback.
8. Remove the old key only after confirming no data still depends on it.

Do not manually edit encrypted values in the database or delete the old key merely because the new key is active.

### 4.4. Node ID

Each Nexus Repository instance has a unique ID. Sonatype requires backing up the node ID files located at:

```text
$data-dir/keystores/node/
```

When restoring or migrating an instance to another server, place the node ID files back in **this exact location before starting Nexus**. The node ID is required for blob storage metrics (size/count) and Nexus Firewall reports to function properly.

Avoid starting a new instance that generates a different node ID first and copying the backed-up node ID afterward; follow the exact sequence in the recovery procedure.

### 4.5. Certificates and External Identities

Beyond the Nexus data directory, inventory external components:

- TLS server certificates/private keys on the reverse proxy/load balancer;
- Internal CAs in the Nexus/Java truststore and runner clients;
- LDAP/SSO service accounts/metadata;
- SMTP/outbound proxy credentials;
- IQ Server connection tokens/service identities;
- Cloud storage IAM roles/access policies;
- PostgreSQL credentials and network allowlists;
- DNS records, firewall routes, and load balancer configuration.

Backups do not necessarily need to copy every external secret into the Nexus archive. Maintain references/restore procedures and ensure the secret manager can reissue them.

## 5. Defining RPO and RTO

### 5.1. RPO

Recovery Point Objective (RPO) is the maximum amount of data the organization agrees to lose, measured as time prior to an incident.

Examples:

| Target RPO | Interpretation | Backup Implication |
| --- | --- | --- |
| 24 hours | Acceptable to lose up to nearly one day of changes | Periodic backups may suffice for low workloads |
| 4 hours | Narrower data loss window | Increase snapshot/replication frequency and consistency checks |
| 15 minutes | Strict RPO | Requires PostgreSQL WAL/PITR and matching blob storage replication/backup |

Database and blob store RPOs must be coordinated. Database WAL/PITR alone cannot recover binaries lost from the blob store.

### 5.2. RTO

Recovery Time Objective (RTO) is the target time from service disruption until consumers can use repositories again.

RTO must account for:

- Provisioning hosts/containers/network;
- Restoring the database;
- Restoring/attaching blob stores;
- Restoring config/keys/node ID;
- Starting Nexus and warm-up/index/cache if needed;
- Data Repair/reconciliation if snapshots do not align;
- Maven/npm/Docker smoke tests;
- DNS/load balancer cutover and consumer notification.

### 5.3. Service Tier Examples

| Tier | Example RPO | Example RTO | Potentially Suitable Pattern |
| --- | --- | --- | --- |
| Dev/test | 24 hours | 1 business day | Scheduled backup and restore tests |
| Team shared | 4 hours | 4–8 hours | Coordinated DB/blob snapshots, automation |
| Release-critical | 15–60 minutes | 1–4 hours | PostgreSQL PITR/WAL + blob replication/DR runbook |

These numbers are for discussion only. The service owner must approve targets based on business impact and budget.

## 6. Preparing a Backup Plan

### 6.1. Pre-Run Inventory

| Component | Question | Evidence |
| --- | --- | --- |
| Nexus version | Exact version/build? | Version inventory |
| Deployment | Single node, HA, Docker, Kubernetes? | Architecture/runbook |
| Database | H2, PostgreSQL, legacy OrientDB? | Connection/config inventory |
| Blob stores | File, NFS/shared, S3/object, group? | Repository/storage map |
| Data directory | Path/volume? | Runtime configuration |
| Node ID | Files exist and backed up? | `$data-dir/keystores/node/` inventory |
| Encryption | Default/custom key, secrets file? | Key ID/secret manager reference |
| External config | Proxy, DNS, TLS, IdP, IQ? | Config backup/reference |
| Backup destination | Separate site/account? | Storage policy |
| Restore owner | Who executes? | On-call/DR roster |

### 6.2. Backup Destinations

Select backup destinations that:

- Reside on a different host and failure domain from Nexus;
- Separate credentials and delete permissions from service publishers/admins;
- Enforce encryption at rest and in transit;
- Use immutable/object lock or write-once policies where available;
- Enforce versioning and retention policies;
- Enable access logging and alerts for deletion/overwrite;
- Replicate cross-region/cross-account per DR objectives;
- Undergo periodic integrity/checksum verification.

Do not place the sole backup on the same filesystem/blob volume as Nexus; ransomware, storage failures, or human error could wipe out both production and backups.

### 6.3. Backup Schedule

Examples:

| Component | Reference Frequency | Notes |
| --- | --- | --- |
| PostgreSQL | Daily full + WAL/PITR per RPO | Use PostgreSQL-native/provider tooling |
| Blob store | Continuous or scheduled snapshot/replication | Must align with database recovery points |
| `$data-dir/etc` and required files | On change + periodically | Include config/secrets references |
| Node ID | On creation/backup and after identity changes | Mandatory to keep with deployment |
| `$install-dir`/image | Every release/upgrade | Record exact version/digest |
| External proxy/TLS/IdP config | Per change + periodically | Managed in respective configuration systems |

High-frequency backups that cannot restore still fail RPO/RTO. Schedule restore tests and verify logs for every backup job.

## 7. Backing Up with PostgreSQL

PostgreSQL is Sonatype's recommended database for production. PostgreSQL backups are managed **outside Nexus Repository** via native PostgreSQL tools or managed database providers.

### 7.1. Consistency Requirements

- Back up PostgreSQL and corresponding blob stores at close recovery points;
- Back up required file-system data and node ID;
- Nexus has no global read-only mode for PostgreSQL deployments;
- Certain download requests still update metadata;
- For the strongest consistency, stop Nexus during the backup window;
- If Nexus is not stopped, understand snapshot consistency and have a post-restore validation/reconciliation plan.

### 7.2. `pg_dump` Example

PostgreSQL `pg_dump` can create a custom-format backup while the database continues serving reads/writes:

```bash
pg_dump \
  -h <database-host> \
  -U <backup-user> \
  -d <database-name> \
  -Fc \
  -f <backup-file.dump>
```

Adjust placeholders for your environment. The custom format is already compressed; Sonatype notes not to gzip/unzip this file. Protect `PGPASSWORD`/credentials with a secret manager or tightly permissioned `.pgpass`; avoid typing passwords on the command line.

### 7.3. `pg_basebackup` Example

For physical backups and WAL, `pg_basebackup` can be used per PostgreSQL version/replication design:

```bash
pg_basebackup \
  -h <database-host> \
  -U <backup-user> \
  -D <empty-backup-directory> \
  -P -v -Xs -R
```

Flags, replication roles, WAL modes, and recovery configuration depend on PostgreSQL version. Consult current PostgreSQL documentation and DBA runbooks; this is not a universal command for every managed service.

### 7.4. Point-in-Time Recovery

If a small RPO is required, configure base backups with WAL archiving/PITR per PostgreSQL/provider documentation. Select a recovery timestamp where blob store backups/replication have a matching state.

Do not restore the database to a point newer than the blob store without assessing binary availability; also do not pick a blob snapshot so old that it lacks artifacts referenced by the DB.

### 7.5. Restoring PostgreSQL

General workflow:

1. Provision compatible PostgreSQL version/parameters/network.
2. Restore the database from the selected backup/PITR point.
3. Restore corresponding blob stores.
4. Restore required Nexus file-system data/config/keys/node ID.
5. Keep Nexus isolated from traffic during verification.
6. Start Nexus per the recovery runbook.
7. Verify database, repository list, blob access, and logs.
8. If out of sync, use Recovery Mode/Data Repair Tasks per guidance.

Exact ordering must follow the PostgreSQL backup method and topology; do not use `pg_restore` for a physical base backup or vice versa.

## 8. Backing Up with Embedded H2

### 8.1. Offline Backup

Sonatype recommends periodic offline H2 backups when Nexus is stopped because copying database files while they are changing can create an inconsistent backup.

Procedure:

1. Stop Nexus and confirm the process has stopped completely.
2. Back up the entire `$data-dir/db` directory.
3. Back up custom configuration and corresponding blob stores.
4. Back up node ID, required keys/secrets, and file-system data.
5. Store all parts in a single backup set with a timestamp/recovery ID.
6. Start Nexus after copying completes.

Do not copy only `nexus.mv.db` if the database directory contains companion files required for the same snapshot.

### 8.2. `Admin - Backup H2 Database` Task

Nexus provides the `Admin - Backup H2 Database` task for H2 deployments:

- Configure Location as a relative path where the task saves backups;
- The task produces a ZIP containing the H2 database export (e.g., `nexus.mv.db`);
- Database write access is temporarily suspended while the task creates the backup;
- Sonatype recommends running it during off-hours as appropriate;
- Blob stores and required file-system data must still be backed up at the corresponding point in time.

The H2 task does not replace backing up blob stores, node ID, secrets, and custom configuration.

### 8.3. Restoring H2

For offline backups:

1. Stop Nexus.
2. Restore **all** database files from the same point in time into `$data-dir/db`.
3. Restore corresponding blob store backups.
4. Restore node ID to `$data-dir/keystores/node/`.
5. Restore required configuration/keys.
6. Start Nexus and verify.

For backup task ZIPs:

1. Stop Nexus.
2. Extract the ZIP from the configured backup directory.
3. Replace database files in `$data-dir/db` with the exported files from the same timestamp.
4. Restore blob stores corresponding to when the task ran.
5. Restore node ID/config/keys.
6. Start and validate.

Do not restore the database and blob stores from different times without a reconciliation plan. Do not restore individual database files separately.

## 9. Backing Up Blob Stores

### 9.1. File Blob Store

For filesystem blob stores:

- Identify the path from repository/blob store configuration;
- If using the default relative path, it may live under `$data-dir/blobs`;
- Snapshot/copy with a filesystem/storage tool providing consistency guarantees;
- Record filesystem, mount, owner, ACL, capacity, and snapshot ID;
- If backing up `$data-dir` and blobs separately, exclude `$data-dir/blobs` from the data-dir backup to avoid duplicates;
- Restore the correct path/permissions before starting Nexus.

### 9.2. Network/Shared Storage

For NFS/shared storage:

- Verify snapshot semantics and write quiescence;
- Check mount options, ownership, UID/GID, and network paths;
- Record storage export/path and capacity/latency;
- Do not mount the same blob store read-write simultaneously across multiple deployments outside a supported HA topology;
- Restore from snapshots matching the database recovery point.

### 9.3. S3/Object Storage

For S3 blob stores:

- Use the cloud provider's backup/replication capabilities;
- S3 replication can support backup/DR;
- Sonatype notes both source and destination buckets must have versioning enabled for S3 replication;
- Protect IAM roles/policies and bucket access;
- Record region, account, bucket, prefix, versioning, and replication lag;
- Verify object count/permissions after restore.

For other providers, consult official documentation and verify consistency/immutability/versioning. Do not sync objects using tools that do not understand version/delete-marker semantics.

### 9.4. Avoid Modifying Blobs Directly

Nexus renames/obfuscates blob paths and maintains metadata in the database/metadata files. Do not:

- Rename blob files;
- Delete files to reclaim disk space;
- Edit metadata file contents;
- Randomly copy subsets between two blob stores;
- Attach another instance's blob store to production without a recovery/reconciliation plan.

Use documented Nexus cleanup, repair, and storage administration tasks.

## 10. Backing Up the Data Directory, Application, and Configuration

### 10.1. Data Directory

Back up parts to preserve in `$data-dir`, including `etc`, node keystore, H2 `db` if used, and other required files. If blob stores are backed up separately, exclude `blobs` to avoid copying twice.

### 10.2. Application Directory

`$install-dir` contains the application, Java libraries, and base config; it is usually replaced during upgrades. Record exact Nexus version, package/image digest, JVM options, and custom modifications that must be reproduced.

Prefer configuration-as-code/override files recommended by Sonatype over editing files directly in the installation directory and forgetting to back them up.

### 10.3. Runtime/Deployment Configuration

Retain copies of:

- Docker Compose/Kubernetes Helm values/manifests;
- systemd/Windows service definitions;
- Nexus environment variables/JVM arguments;
- Reverse proxy/load balancer config;
- Firewall/DNS/TLS certificate references;
- PostgreSQL connection settings;
- Blob store mount/endpoint and IAM configurations;
- Monitoring/logging and backup schedulers.

Review backup archives to prevent writing plaintext credentials. Use encrypted archives or store secret references and restore secrets from Vault/secret manager.

## 11. Restore Testing and Data Verification

### 11.1. Restore into an Isolated Environment

Do not overwrite production to test backups. Build an isolated recovery environment with:

- A network isolated from developer/CI traffic;
- A private/test hostname;
- Test credentials and disabled outbound publishing if needed;
- Storage clones/snapshots;
- No conflicting identity/registration with production;
- A Nexus version/edition matching the backup or a supported upgrade/restore path.

### 11.2. Post-Startup Checks

| Layer | Check |
| --- | --- |
| Runtime | Startup completes without DB/blob/encryption errors |
| Identity | Node ID accurate, encryption secrets readable |
| Database | Repository/component metadata and configuration queryable |
| Blob store | Each blob store online, path/permissions correct |
| Repository | Hosted/proxy/group listed properly |
| Security | Users/roles/realms and service identities operational |
| Integration | LDAP/SSO, outbound proxy, IQ, certificates per plan |
| Artifact read | Download of Maven/npm/Docker test components succeeds |
| Artifact write | Publish to a test repository if permitted by test plan |
| Jobs | Scheduled tasks and cleanup/backup tasks in proper state |
| Metrics | Storage metrics/node reports functioning |

Do not open production traffic before restore validation and owner approval complete.

### 11.3. Integrity Verification

- Compare component/asset inventory against the backup manifest;
- Verify checksums of backup files and test artifacts;
- Compare repository counts against a reasonable baseline;
- Verify readback using a consumer identity;
- Check sample artifacts across multiple blob stores/formats;
- Cross-check node ID and storage metrics;
- Ensure no credentials fail decryption or realms are unexpectedly disabled.

### 11.4. Recovery Report

Record:

- Backup ID/recovery point;
- Nexus version, DB version, storage topology;
- Actual achieved RPO/RTO;
- Restore start/end timestamps;
- Database/blob/config/node ID evidence;
- Component sample/digest results;
- Data repair tasks run (if any);
- Known data gaps and remediation;
- Approver and executor.

## 12. Data Repair and Post-Restore Reconciliation

### 12.1. When Is It Needed?

The database and blob storage can diverge when:

- DB and blob store backups come from different points in time;
- Failing over to another region/site;
- Restoring a database older than blob storage;
- Restoring blob storage older than the database;
- Artifacts were published during an unsynchronized snapshot.

### 12.2. Data Repair Tasks

Sonatype renamed the tasks in Nexus Repository 3.84.0:

| Old Name | New Name from 3.84.0 |
| --- | --- |
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |
| Reconcile Component Database From Blob Store | Replaced for recovery scenarios by the new data repair workflow |

The Data Repair Plan compares three data sources:

1. Database row;
2. Blob metadata file;
3. Artifact binary.

The task can generate a plan scoped by time range, blob stores, and prioritized repositories. Only execute after reviewing the plan and backing up the current state.

### 12.3. Repair Procedure

1. Keep Nexus in isolation/maintenance mode per the recovery plan.
2. Verify where the database and blob storage were restored from.
3. Identify the time range suspected of missing or skewed data.
4. Generate a Data Repair Plan on the right blob stores/repositories.
5. Review the report: missing DB rows, metadata, binaries, or orphaned records.
6. Back up the current state before taking corrective action.
7. Execute the Plan only per guidance and with approval.
8. Re-run verification and cross-check artifact inventory.
9. Contact Sonatype Support in case of database corruption or unclear plan impacts.

Do not blindly run repair tasks in production or use direct SQL/blob manipulation to fix consistency.

## 13. Disaster Recovery and Failover

### 13.1. Same-Site Restore

This is the foundational pattern: backing up the full instance to recover at the same site upon data loss/corruption. It requires adequate storage, clear RPO, restore tests, and a runbook. Once same-site restore is solid, expand to more complex DR.

### 13.2. Cross-Region Recovery

A DR site requires:

- Appropriate PostgreSQL backup/PITR/replication;
- Versioned blob store replication/snapshots;
- Required data/config/secrets and node ID per topology;
- Network/DNS/TLS/identity/proxy setup;
- Exact matching Nexus image/package version;
- Equivalent capacity, security, and monitoring;
- Tested failover/cutback runbooks.

Database failover and blob storage failover must be coordinated. Two parts in different regions or with different replication lag can create inconsistency.

### 13.3. HA Does Not Replace Backup

HA keeps service running when a node fails, but does not protect against:

- Accidental component deletion;
- Malicious/compromised credentials;
- Replicated database corruption;
- Replicated blob corruption/deletion;
- Region/site outages;
- Configuration or upgrade errors.

Independent backups and restore tests are still required even with HA.

### 13.4. Failover/Cutback

1. Declare incident and freeze writes if needed.
2. Select an approved recovery point.
3. Restore/promote the database per PostgreSQL/provider procedure.
4. Attach/restore corresponding blob stores.
5. Mount data/config/secrets/node ID in the exact locations.
6. Start Nexus isolated and validate.
7. Perform repair/reconciliation if required.
8. Smoke test Maven/npm/Docker clients.
9. Switch DNS/load balancer and reopen traffic.
10. Monitor errors, request latency, uploads/downloads, and storage.
11. After the primary site recovers, plan cutback carefully; never blindly reverse replication.

## 14. Securing Backups

Backups contain proprietary artifacts, internal metadata, user/role configurations, and potentially secrets. Ensure:

- Encryption at rest and TLS in transit;
- Separate least-privilege backup identities;
- MFA/approvals for delete/restore;
- Immutable retention/object lock where applicable;
- Access logs and alerts for downloads/deletes;
- Key management separated from archives;
- Never send backups via email/chat or public shares;
- Mask secrets in logs and recovery reports;
- Retention/deletion per legal/compliance requirements;
- Test restoring from encrypted backups to verify key availability.

Losing or deleting backup encryption keys can render backups useless; protecting the key recovery process is part of DR.

## 15. Lab: Backing Up and Restoring a Nexus Instance

### Lab Prerequisites

- Self-hosted Nexus Repository lab;
- A Maven hosted, proxy, and group repository;
- Several test artifacts with recorded versions/digests;
- H2 or PostgreSQL database;
- Lab file/blob store or object store;
- Separate backup destination;
- Secrets/node ID/config inventory;
- Isolated recovery host with restore permissions.

Do not run restore/repair/compact on production during this lab.

### Step A — Capture Inventory

1. Record Nexus version/build, DB type, and deployment model.
2. Identify `$install-dir`, `$data-dir`, and blob store paths.
3. Save repository/component inventory.
4. Export configuration via UI/config API if supported by the version.
5. Record node ID file inventory.
6. Record encryption key IDs/secret references and certificate references.

### Step B — Create Backup Set

**If PostgreSQL:**

1. Choose a recovery point.
2. Use `pg_dump`, `pg_basebackup`/WAL, or provider backup per the DBA runbook.
3. Snapshot blob stores at the corresponding point in time.
4. Back up `$data-dir/etc`, `keystores/node`, custom config, and required files.
5. Save Nexus image/package version and external config references.

**If H2:**

1. Choose offline backup or `Admin - Backup H2 Database` task.
2. If offline, stop Nexus and copy all of `$data-dir/db`.
3. If task, schedule off-hours because write access is temporarily suspended.
4. Back up corresponding blob stores, node ID, keys, and config.
5. Save all files belonging to the same timestamp/recovery set.

### Step C — Verify Backups

1. Compute checksums for backup files.
2. Verify sizes and object counts.
3. Confirm the destination is in a separate failure domain.
4. Confirm keys/secrets are accessible by the recovery identity.
5. Read the backup manifest and verify the exact restore sequence.

### Step D — Restore to Isolated Environment

1. Provision a compatible host/container and database.
2. Restore the PostgreSQL or H2 database.
3. Restore corresponding blob store data.
4. Restore required data directory/config.
5. Restore custom encryption secrets/key material.
6. Restore node ID into `$data-dir/keystores/node/` before starting.
7. Keep the service isolated from production traffic and start Nexus.

### Step E — Validate

1. Check startup logs and DB connectivity.
2. Check repository list/config/security.
3. Download sample artifacts from Maven/npm/Docker repositories.
4. Compare checksums/digests against baseline.
5. Check node ID and storage metrics.
6. If DB/blobs mismatch, generate a Data Repair Plan and review before executing.
7. Measure recovery duration and determine actual RPO/RTO.

### Step F — Report and Clean Up Lab

1. Record pass/fail per component.
2. List data gaps and repair actions.
3. Update backup frequency if RPO was missed.
4. Update the restore runbook if RTO was missed.
5. Clean up lab/test backups per retention policy after approval.

### Acceptance Form

| Item | Result | Evidence |
| --- | --- | --- |
| Database backup | PASS/FAIL | Backup ID/checksum |
| Blob store backup | PASS/FAIL | Snapshot/object version |
| File-system/config backup | PASS/FAIL | Archive/manifest |
| Encryption secrets | PASS/FAIL | Key ID/secret reference |
| Node ID | PASS/FAIL | File inventory/restore path |
| Restore database | PASS/FAIL | DB logs |
| Restore blob store | PASS/FAIL | Storage verification |
| Nexus startup | PASS/FAIL | Startup/health logs |
| Artifact readback | PASS/FAIL | Coordinate/digest |
| Data repair | PASS/FAIL/NOT NEEDED | Plan/report |
| RPO/RTO | PASS/FAIL | Actual timestamps |

**Pass Criteria:** database, corresponding blob stores, configuration/secrets, and node ID are recovered; Nexus starts stably; sample artifacts read back with matching digests; any inconsistencies are resolved via supported workflows; actual RPO/RTO are recorded.

## 16. Production Backup/Restore Checklist

- [ ] Nexus version, DB type, deployment, and storage topology documented.
- [ ] RPO/RTO approved by owner.
- [ ] Database backup method matches H2/PostgreSQL.
- [ ] Database and blob store recovery points correspond.
- [ ] File blob stores/object storage backed up separately per topology.
- [ ] `$data-dir/etc` and required file-system data preserved.
- [ ] `$data-dir/keystores/node/` backed up and restored to the exact location.
- [ ] Encryption secrets/custom keys protected independently.
- [ ] `$install-dir`/Nexus image version recorded for reproduction.
- [ ] External proxy/TLS/LDAP/SSO/SMTP/IQ/network config has a restore procedure.
- [ ] Backup destination is in a separate failure domain with encryption/immutability.
- [ ] Backup files have checksums/manifests and retention.
- [ ] Periodic restore tests executed in an isolated environment.
- [ ] Startup, repositories, components, assets, and checksums verified.
- [ ] Version-appropriate Data Repair Tasks used if needed.
- [ ] PostgreSQL/H2 and blob store procedures are not mixed up.
- [ ] Recovery runbook assigns owners, approvers, and on-call roles.
- [ ] HA/DR failover/cutback tested separately; HA does not replace backups.
- [ ] Backup restore key material verified.
- [ ] Backups are not exposed to public storage or logs.

## 17. References

Cross-reference Sonatype documentation for your exact version and actual topology:

1. [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): overview of database, blob store, file-system data, and recovery patterns.
2. [Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): list of data to keep, blob stores, node ID, and timing.
3. [Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html): PostgreSQL-native/provider backups, consistency, and restore.
4. [Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): offline backup and `Admin - Backup H2 Database` task.
5. [Directories](https://help.sonatype.com/en/directories.html): `$install-dir`, `$data-dir`, `db`, `etc`, `blobs`, `keystores`, and log paths.
6. [Storage Guide](https://help.sonatype.com/en/storage-guide.html): blob stores and repository/storage relationships.
7. [Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): reconciling DB rows, metadata files, and binaries; task names from 3.84.0.
8. [Re-encryption in Nexus Repository](https://help.sonatype.com/en/re-encryption-in-nexus-repository.html): custom encryption keys, secrets files, and HA.
9. [Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): backups, HA, DR, and restore testing.
10. [Nexus Repository Database Options](https://help.sonatype.com/en/database-options.html): H2, PostgreSQL, and legacy database considerations.

## 18. Summary

Nexus Repository backups must preserve the database, corresponding blob stores, file-system configuration, encryption keys/secrets, and node ID. The database holds metadata/pointers while blob stores hold binaries; backing them up at mismatched recovery points can cause components missing files or unindexed blobs. For PostgreSQL, use native/provider backups and coordinate blob snapshots; if strongest consistency is needed, stop Nexus because there is no global read-only mode. For H2, prefer offline backups or the supported task, noting that write access is temporarily suspended while the task runs.

During restore, place the database, blob stores, configuration/secrets, and node ID in the proper locations before serving traffic. If data diverges, use version-appropriate Data Repair Plan/Execute Plan and review before modifying anything. RPO/RTO are only meaningful when proven by restore tests: Nexus starts, repositories work, artifacts download with valid checksums, and key material is readable. HA/replication supports availability, not independent, immutable, restore-tested backups.
