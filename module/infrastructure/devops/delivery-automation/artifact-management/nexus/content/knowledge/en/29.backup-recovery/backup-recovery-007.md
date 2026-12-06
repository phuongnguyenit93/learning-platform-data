# Restoring to a Compatible Version and Configuration

## 1. Why Must You Restore to a Compatible Version and Configuration?

A Nexus Repository backup is not merely a directory that can be copied to another machine. A deployment consists of multiple interconnected components: Nexus binaries/runtime, database metadata and configuration, blob stores holding artifact bytes, filesystem configuration data, keystores/node identity, secrets, certificates, and database/storage connection settings.

When a restore omits a component or uses the wrong version, Nexus may fail to start, fail to connect to the database/blob stores, fail to display artifacts, or enter an inconsistent metadata and storage state.

A common operational mistake is installing a newer Nexus version over an old data directory to test startup, encountering an error, and swapping the binary back to the older version. The startup/upgrade process may have already altered the schema or data directory; downgrading is unsupported. The proper recovery path is restoring a compatible backup set of database, blob stores, and configuration data, then launching with the Nexus version matching that backup set.

This lesson belongs to the **Backup and Recovery** chapter of the Sonatype Nexus Repository operations module. The objective is building a controlled recovery procedure into a compatible version, database engine, Java runtime, configuration, and storage.

After this lesson, you will be able to:

1. Identify the Nexus version/build and database engine of a backup set.
2. Distinguish the install directory, data directory, database, and blob stores.
3. Choose the right binary/runtime and database version for a restore.
4. Restore PostgreSQL or H2 according to the corresponding backup method.
5. Pair database and blob stores from matching recovery points.
6. Restore configuration, certificates, truststores, secrets, and node identity.
7. Handle differences when relocating servers or storage paths.
8. Recognize major compatibility milestones such as OrientDB, H2, and Java 21.
9. Run data repair/reconciliation when the database and blob storage diverge.
10. Verify repositories, components, assets, checksums, and client access after restore.
11. Determine when restoring from backup is required instead of attempting a downgrade.
12. Rehearse RPO/RTO and preserve recovery evidence.

> **Principle:** Restore the database, blob stores, and configuration belonging to a single recovery point using a Nexus version compatible with that data. If you wish to upgrade or change databases/runtimes, execute it as a planned migration after taking backups and testing separately.

## 2. Components That Must Be Compatible

A Nexus deployment consists of the following components:

| Component | Contents | Must Restore/Verify |
|---|---|---|
| Install directory | Nexus binaries, plugins, scripts, bundled Java, and base config | Exact Nexus version/build |
| Data directory | Metadata, runtime customizations, logs, keystores, and managed data | Same recovery point and access permissions |
| Database | Repository config, component/asset metadata, security/config depending on deployment | Matching engine/schema and point-in-time |
| Blob stores | Artifact bytes, package files, Docker layers | Same recovery point as database |
| Node identity | Nexus-generated Node ID/keystore | Restored properly when required by procedure |
| External secrets | DB passwords, proxy/LDAP/SAML secrets, cloud credentials | Secrets matching the restore environment |
| External config | Reverse proxy, load balancer, TLS, DNS, firewall, service manifests | Config pointing to the correct target |
| Storage configuration | File paths, buckets, regions, endpoints, and credentials | Must not mistakenly point to source/production storage |

~~~mermaid
flowchart TD
  A["Nexus binary + runtime version"] --> N["Nexus Repository process"]
  B["Database snapshot"] --> N
  C["Blob store snapshot(s)"] --> N
  D["Data-dir configuration / keystore / node ID"] --> N
  E["Secrets / certificate / external config"] --> N
  N --> F["Repository metadata"]
  N --> G["Components and assets"]
  N --> H["Read / upload / search API"]
  F --- C
  G --- C
~~~

The database stores metadata and pointers to blobs. The blob store holds bytes. These two parts cannot be restored independently with expectations that data will align automatically.

## 3. Lock Down Compatibility Before Restoring

Before provisioning the target, build a compatibility record from the backup source and target environment.

| Question | Evidence to Collect |
|---|---|
| Which Nexus version created the backup? | Startup logs, deployment manifests, release inventory |
| Which build/package? | Image digest, binary archive checksum, or package version |
| Database engine? | PostgreSQL or H2; legacy OrientDB if still present |
| Database version/schema? | PostgreSQL server version, H2 generation, Nexus version |
| Java runtime? | Bundled Java or external JVM, version and options |
| Blob store type? | File, S3/object storage, or supported backend |
| Blob store location? | Filesystem path, bucket, region, endpoint |
| Data directory? | Actual path and list of data to preserve |
| External configuration? | Database URL, reverse proxy, keystore, truststore, identity provider |
| Backup recovery point? | Timestamp, PostgreSQL backup/PITR target, blob snapshot ID |
| Entitlements/plugins? | Edition/license and compatible plugin versions |

Do not guess the Nexus version from a ZIP filename or backup date alone. Use logs, deployment manifests, and package checksums where available.

### 3.1. Restore Same Version First, Upgrade Later

When the goal is recovering operations after an incident, the safest choice is using the exact same Nexus version/build as the backed-up data, or the specific version prescribed by Sonatype for a given restore procedure.

If the old binary is no longer supported or a version change is required:
1. Restore into a compatible isolated environment.
2. Verify database/blob consistency.
3. Take a new verified backup.
4. Plan an upgrade path per release notes and upgrade guides.
5. Perform the migration in a test/clone environment.
6. Cut over only after validation passes.

Upgrading is a deliberate schema/runtime change; do not combine it with the initial disaster recovery step.

### 3.2. Downgrade Is Not a Binary Rollback

Once a newer Nexus version has opened and updated the data directory/database, running an older binary against that same data directory is not a supported rollback method. Sonatype documentation explicitly states downgrades are unsupported and the instance must be restored from backup.

If an upgrade fails:
- Stop the instance using the upgraded data.
- Do not try multiple binary versions against the same data directory.
- Select a backup/PITR taken prior to the upgrade.
- Restore the corresponding database, blob stores, and configuration data.
- Launch using the version compatible with the backup.
- Treat re-attempting the upgrade as a separate change.

## 4. Install Directory and Data Directory Are Different

Nexus has two distinct areas:

**Install directory** holds the application, libraries, scripts, bundled JDK, and default configuration. During upgrades, this area is typically replaced with the new installation package.

**Data directory** holds internal metadata/databases when using H2, runtime customizations, keystores, logs, caches, and Nexus-managed data. The data directory persists across upgrades per product procedures.

Files to inventory:
- `install directory/bin` and service scripts.
- `install directory/etc` and manually edited files.
- `install directory/jdk` if the version uses a bundled runtime.
- `data directory/etc` and override configs.
- `data directory/db` if using H2.
- `data directory/keystores`, including node identity.
- `data directory/blobs` if blob stores use relative paths inside the data directory.
- File-based blob stores located outside the data directory.
- External PostgreSQL backups and connection configurations.
- Certificates/truststores, proxy settings, and external secrets.

Do not habitually overwrite an entire new install directory with an old one. Base configuration may change between versions; compare and apply required custom overrides to the target installation.

## 5. Synchronizing Recovery Points Between Database and Blob Stores

### 5.1. Why Must Timestamps Match?

The database holds records pointing to blobs in storage. If the database is restored to T1 while the blob store is restored to T2:

- Database newer than blob store: metadata may point to files missing from the blob snapshot.
- Blob store newer than database: artifact bytes may exist while component metadata is absent from the database.
- Blob store changed bucket/path: database may point to an incorrect location.
- Only a subset of blob stores restored: certain repositories/formats may miss assets.

Sonatype documentation requires backing up the database and repository data at approximately the same time to reduce differences. For the strongest consistency on PostgreSQL, Sonatype recommends stopping Nexus during the backup window because normal operations, including certain downloads, can still update metadata.

### 5.2. Backup Manifest

~~~yaml
recoverySet:
  id: "nexus-prod-2026-11-30T0200Z"
  source:
    nexusVersion: "3.x.y"
    edition: "self-hosted"
    databaseEngine: "postgresql"
    databaseVersion: "MAJOR.MINOR"
    javaRuntime: "bundled-or-external"
  recoveryPoint:
    database: "2026-11-30T02:00:00Z"
    blobStores:
      - name: "default"
        snapshotId: "snapshot-default-001"
        location: "s3://backup-bucket/nexus/default/"
      - name: "docker"
        snapshotId: "snapshot-docker-001"
        location: "s3://backup-bucket/nexus/docker/"
    dataDirectory:
      snapshotId: "data-dir-001"
  configuration:
    nexusProperties: "config/nexus.properties"
    proxyAndTls: "config/network/"
    secretReferences: "secret-manager/nexus-prod"
  checks:
    databaseBackupVerified: true
    blobSnapshotsVerified: true
    restoreTestId: "restore-drill-2026-11-30"
~~~

This is an illustrative organization-managed schema, not an internal Nexus file format. Do not place plaintext passwords, tokens, private keys, or cloud secrets in the manifest.

## 6. Restoring PostgreSQL-Backed Deployments

PostgreSQL is an external database. Nexus provides no general database backup task for PostgreSQL; use PostgreSQL-native tools or the infrastructure provider's managed backup/PITR.

High-level workflow:
1. Block write traffic and stop Nexus per maintenance plan.
2. Identify the database recovery point and corresponding blob snapshots.
3. Restore PostgreSQL using the method matching how it was backed up.
4. Restore all corresponding blob stores.
5. Restore required data-directory files/configs/keystores.
6. Configure target Nexus to connect to the proper PostgreSQL instance.
7. Check DB permissions, schemas, and networking.
8. Start Nexus at the compatible version.
9. Verify logs, repositories, and component metadata.
10. Run data repair/reconciliation if required.
11. Run smoke tests and open traffic after approval.

### 6.1. PostgreSQL Backup Methods

Physical backup example:

~~~bash
pg_basebackup \
  -h postgres.example.org \
  -U nexus_backup \
  -D /backups/nexus/pg-cluster \
  -P -v -Xs -R
~~~

Logical database dump example:

~~~bash
pg_dump \
  -h postgres.example.org \
  -U nexus_backup \
  -d nexus \
  -Fc \
  -f /backups/nexus/nexus.dump
~~~

These are PostgreSQL tool examples, not copy-paste commands for every deployment. `pg_basebackup` backs up the cluster via physical/WAL mechanisms; `pg_dump -Fc` creates a custom-format dump for a single database. Choose matching restore tools like `pg_restore` or managed database recovery workflows.

Do not arbitrarily gzip/ungzip custom-format dumps; the custom format is already compressed by PostgreSQL. Consult your PostgreSQL version and DBA backup/restore permissions.

### 6.2. Restoring PostgreSQL

Example restoring a custom-format dump into a prepared database:

~~~bash
pg_restore \
  -h postgres-restore.example.org \
  -U nexus_restore \
  -d nexus \
  --clean --if-exists \
  /backups/nexus/nexus.dump
~~~

Run only after confirming the target database, owner, extensions, schema, and permissions; `--clean` can drop existing objects. In disaster recovery, restores typically go to a clean/prepared target database per DBA runbooks. Never execute destructive commands against live production just to test.

If using PITR, align database timestamps with blob store snapshot/replication points; a database PITR timestamp does not automatically revert the blob store to that same time.

### 6.3. Consistency When Backing Up PostgreSQL

Nexus has no global read-only mode for PostgreSQL-backed deployments. Normal activity, including certain downloads, can update metadata. For the strongest consistency between PostgreSQL and blob stores, stop Nexus during the backup window per Sonatype guidance.

If using online backups/PITR, design a mechanism to align recovery points for object storage/filesystems and test restores/reconciliation. Do not assume an isolated database snapshot equals a complete Nexus backup.

## 7. Restoring H2-Backed Deployments

The H2 database resides in the data directory, typically at:

~~~text
<data-dir>/db
~~~

Two common H2 backup methods exist:
- Offline backup while Nexus is stopped; Sonatype recommends periodically backing up the entire `db` directory offline.
- `Admin - Backup H2 Database` task; creates a ZIP containing the database export. The task temporarily suspends database writes during backup and should be scheduled outside peak hours.

### 7.1. Restoring an Offline H2 Backup

1. Stop Nexus completely.
2. Separately back up the current data directory to preserve pre-restore state.
3. Restore all H2 database files from the same backup set into `data-dir/db`.
4. Do not combine DB files from different timestamps.
5. Restore blob stores backed up at the corresponding time.
6. Restore the node ID when moving servers/restoring per procedure, from `data-dir/keystores/node/`.
7. Restore appropriate configs/secrets/permissions.
8. Start the exact compatible Nexus version.
9. Check logs and repositories.

Do not extract just a single database file if the backup set contains multiple files from the same timestamp. DB and blob data must match.

### 7.2. Restoring from the `Admin - Backup H2 Database` Task

1. Stop Nexus.
2. Locate the backup directory configured in the task.
3. Select the ZIP with the right timestamp.
4. Extract the backup into a staging area.
5. Replace all required files in `data-dir/db` with the files from the same backup timestamp.
6. Restore blob stores backed up at the time the task ran.
7. Check node identity/configuration as required by the procedure.
8. Start Nexus and verify.

The H2 backup task does not automatically back up all blob stores. Do not pair an H2 ZIP with a blob snapshot from another time without a reconciliation plan.

### 7.3. Size Limits and H2 Upgrades

Upgrading H2 across certain Nexus versions requires exporting/importing into the new major version. This is a specific upgrade procedure, not simply copying H2 files between arbitrary runtimes.

Follow the upgrade path documentation for your exact version. Never swap H2 JARs manually or open newer data files with an older installer to attempt recovery.

## 8. Differences Among OrientDB, PostgreSQL, and Version Milestones

Legacy OrientDB reached official end-of-life support in Nexus versions after 3.70.x. Nexus 3.71.0 and later no longer support OrientDB; un-migrated deployments must stay on the 3.70.x line until migration is performed.

| Milestone | Change | Recovery/Compatibility Implication |
|---|---|---|
| 3.70.x | Last line supporting OrientDB | Do not use newer binaries to open OrientDB data |
| 3.71.0+ | OrientDB unsupported; database path moves to H2/PostgreSQL | Database migration required before upgrading |
| 3.77.2 | PostgreSQL supported for Community Edition per current docs | Verify edition and database mode |
| 3.81.0 | Parser/endpoint and other architectural changes | Check upgrade notes and integrations |
| 3.87.0+ | Bundled Java 21 runtime | Older Java truststores are not automatically reused |

This table notes only milestones directly affecting recovery/configuration; always check Upgrade Paths and release notes across the entire version span between source and target.

### 8.1. OrientDB Is Not Equivalent to H2/PostgreSQL Backups

OrientDB, H2, and PostgreSQL have different formats, schemas, and backup tools. Never copy an OrientDB directory into a PostgreSQL deployment expecting Nexus to read it.

When migrating from OrientDB:
- Use the migration guide/Database Migrator for source and target.
- Back up the database, blob stores, and data directory.
- Verify plugin/repository format compatibility with PostgreSQL.
- Verify security/config migration.
- Run validation on a clone before cutover.
- Retain pre-migration backups long enough to roll back via restore, not binary downgrade.

Sonatype documentation warns that certain legacy features/formats/plugins are incompatible with PostgreSQL. Inventory before migrating.

## 9. Java Runtime and Truststore Compatibility

Nexus 3.87.0 and later use a bundled Java 21 runtime per upgrade documentation. If an earlier deployment relied on an external JVM or certificates added to an older Java truststore, those settings are not automatically inherited.

After restoring/upgrading across a runtime change:
- Confirm whether Nexus runs on the bundled or an external JVM.
- Verify `JAVA_HOME`/JVM overrides if present.
- Check truststore paths and password references.
- Re-import/declare CAs for outbound proxies, LDAP, SAML, and HTTPS endpoints as needed.
- Check server-side keystores and private key permissions.
- Check cipher/protocol support per environment.
- Test proxy repositories, LDAP/SAML logins, and HTTPS clients.

Do not copy an old truststore verbatim into a new runtime without checking CAs, expiry, paths, and policies. Separate public trust anchors, internal CAs, and server keystores.

## 10. Restoring Configuration Files and External Dependencies

Nexus configuration may live in the database, data directory, or external deployment layer.

### 10.1. Configs to Inventory

| Group | Examples | Restoration |
|---|---|---|
| Database connection | JDBC URL, user/password | Secret manager and connection config |
| Runtime | JVM memory, temp dir, system properties | Cross-check against new version |
| Network | Base URL, reverse proxy, forwarded headers | DNS/proxy/firewall config |
| TLS | HTTPS keystore, CA trust | Restore certificates/chains/private keys securely |
| Proxy | HTTP/HTTPS proxy, excluded hosts | Environment-accurate endpoints and credentials |
| Identity | LDAP/SAML/SSO config | URLs, CAs, bind credentials, metadata |
| Blob store | File paths, buckets, regions, endpoints | Matching snapshots and locations |
| Service/container | systemd, Kubernetes manifests, env | Exact image/version, volumes, permissions |
| Plugins | External plugin JARs/configs | Compatibility matrix/versions |
| License | Entitlement/license files or integrations | Valid for target environment |

### 10.2. Do Not Blindly Copy All Install Configs

The install directory is replaced during upgrades and base configurations can change. The data directory persists across upgrades. Compare old/new config files:
1. Document custom changes prior to restore.
2. Start from the base config of the exact target Nexus version.
3. Apply only custom overrides that remain necessary.
4. Route secrets through a secret manager.
5. Verify paths exist and are readable.
6. Check JVM/Jetty/TLS configs against version requirements.
7. Test startup in an isolated environment.

Manually edited files under `install-dir/etc` may need to be reapplied to a fresh installation per version guidance. Prefer override files in the data directory where recommended by the product.

### 10.3. Node ID and Keystores

Nexus creates node identity under the data directory `keystores`. Certain restore, relocation, and H2 restore procedures require keeping node ID files in place. When replacing a server:
- Follow the exact restore/move procedure for your deployment type.
- Restore node identity where required by documentation.
- Do not arbitrarily copy a node ID across active cluster nodes.
- Check cluster identity and blob-store metrics/reports after startup.

## 11. Restoring Blob Stores and Storage Paths

### 11.1. File-Based Blob Stores

File blob stores typically reside under `data-dir/blobs` when using relative paths, though they can reside on separate mounts. To restore:
1. Verify configured paths in Nexus.
2. Mount the proper filesystem/snapshot.
3. Restore exact blob store contents.
4. Preserve ownership/permissions for the service account.
5. Ensure the filesystem mounts before Nexus starts.
6. Check free space and inodes.
7. Never let Nexus write to an empty directory if old data is expected there.

If changing locations, the database's blob-store configuration must point to the right target path. This configuration change can affect every repository using that blob store.

### 11.2. Object Storage

For S3/object storage:
- Restore buckets/prefixes from identified snapshots or replication.
- Preserve appropriate region, endpoint, encryption, versioning, and lifecycle settings.
- Restore IAM/service credentials via secret manager.
- Verify the Nexus process has required list/read/write permissions.
- Check that bucket lifecycle rules do not expire referenced objects.
- Wait for provider restore/replication to complete before enabling traffic.

Do not assume S3 replication automatically recovers database metadata. The database and buckets must be restored to reconcilable recovery points.

### 11.3. Relocation Differs from Restore

When moving to a new path/bucket, do not just copy blobs and swap hostnames. You must update blob-store configurations or use supported tasks/vendor migrations. Sonatype documentation recommends cloud vendor tooling for large-scale migrations and backing up before relocating.

Do not directly change a blob store's filesystem path after creation without following procedure; the Nexus database stores blob store mappings.

## 12. Restoring When Database and Blob Stores Diverge

Several situations can create inconsistencies:
- Restoring database and blob snapshots from different timestamps.
- Regional failover with replication lag.
- Database backup newer than artifact storage.
- Storage restore omitting objects/prefixes.
- Incomplete file-based blob store copy.
- Corrupted blob metadata.

Nexus provides Data Repair Tasks to recover missing metadata when artifacts still exist in storage.

### 12.1. Tasks by Version

Sonatype documentation notes that starting in Nexus 3.84.0, tasks were renamed:
- Verify and Repair Data Consistency → Repair - Data Repair Plan.
- Execute Plan Data Repair → Repair - Execute Data Repair Plan.

These new tasks replace `Reconcile Component Database From Blob Store` for recovery scenarios; they allow limiting time ranges, selecting blob stores, and prioritizing repositories.

### 12.2. Repair Principles

1. Do not run repair before confirming backups and blob stores are on the right target.
2. Keep Nexus isolated/in maintenance as needed.
3. Read task logs and version-specific instructions.
4. Create a Data Repair Plan with appropriate time range and blob stores.
5. Review the plan before executing.
6. Execute within the approved scope.
7. Verify restored components/assets and check for duplicates/conflicts.
8. Verify search/indexes and checksums.
9. Save plan and execution reports.
10. In case of lost metadata or severe database corruption, contact Sonatype Support per resiliency guidance.

Do not manually edit database SQL, alter blob metadata, or delete orphaned files via shell. Blob metadata and storage references are managed by Nexus; external edits can worsen inconsistencies.

## 13. End-to-End Restore Workflow

### Phase A — Preparation

1. Appoint an incident commander and recovery operator.
2. Confirm RPO/RTO, recovery point, and repository scope.
3. Block writes/publishes and notify consumers of maintenance.
4. Record source Nexus version/build, database engine, Java runtime, and plugin list.
5. Identify backup ID, database point, blob snapshot IDs, and config snapshot.
6. Verify backup checksums/manifests and access permissions.
7. Provision clean target hosts/clusters/storage with network isolation.
8. Confirm required secrets/certificates/identity providers.

### Phase B — Data Recovery

1. Install the exact Nexus version/build matching the backup.
2. Restore the database via native/managed restore.
3. Restore all matching blob stores.
4. Restore data directory configuration and keystores per procedure.
5. Configure JDBC/storage secrets.
6. Adjust paths/permissions/mounts for service account access.
7. Verify networking, DNS, TLS, and DB connectivity.
8. Confirm production data is not accidentally mounted.

### Phase C — Controlled Startup

1. Start Nexus on an isolated network.
2. Monitor startup logs and database connectivity.
3. Verify repository lists and blob store states.
4. Check tasks/statuses and warnings.
5. Verify user/admin logins and auth providers.
6. Verify component/asset search.
7. If mismatched, run the version-appropriate data repair workflow.
8. Do not open client traffic before validation passes.

### Phase D — Pre-Cutover Validation

- Repository configs/formats/types are accurate.
- Sample components across formats display properly.
- Sample assets download and checksums match.
- Maven/npm/Docker/Raw clients work via real endpoints.
- Uploads to a lab/temporary hosted repository succeed.
- LDAP/SAML/service accounts and RBAC are accurate.
- TLS certificates, proxies, and outbound proxies function.
- Blob store capacity and metrics are valid.
- No unexpected cleanup/retention tasks run.
- Fresh backups are taken from the recovered deployment.

### Phase E — Cutover and Observation

1. Approve cutover.
2. Switch DNS/load balancers/client endpoints per plan.
3. Enable traffic gradually.
4. Monitor error rates, latency, repository access, and storage.
5. Retain recovery sources/snapshots per retention.
6. Record completion time and actual RPO/RTO.
7. Close the incident once consumer owners confirm.

## 14. Pre-Start Compatibility Checks

| Group | PASS Condition |
|---|---|
| Nexus binary | Version/build supported for the recovery point |
| Database engine | Backup and target engines match |
| Database schema | Do not open a newer schema with an older binary |
| Java runtime | Compatible version; bundled/external determined |
| Blob stores | All corresponding stores/prefixes/paths restored |
| Data directory | Correct structure and permissions |
| Node identity | Restored per required procedure |
| TLS trust | CAs/keystores compatible with runtime |
| Secrets | Database/proxy/cloud/LDAP credentials valid |
| Plugins | Plugin versions compatible with Nexus/database |
| License | Valid entitlement |
| Network | DB/blob/proxy/identity endpoints reachable |
| Backup set | Database and blob recovery points cross-checked |
| Restore validation | Recent restore test and evidence available |

## 15. Post-Restore Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Nexus fails to start after downgrade | Data directory/database already updated by newer version | Stop trying older binaries; restore pre-upgrade backup |
| Database connection refused | Wrong JDBC URL/secret/network/DB service | Check config and DB logs |
| Schema version mismatch | Nexus binary incompatible with database | Select version matching backup or run separate upgrade path |
| Component has metadata but download returns 404/500 | Missing blob store or skewed recovery point | Verify blob snapshots and data repair |
| Blob exists but Search misses it | Missing database metadata | Run Data Repair Plan/Execute per version |
| H2 database fails to open | File set from different timestamps or wrong H2 version | Restore the complete matching file set |
| Node metrics/reports wrong after move | Node ID not restored per procedure | Check `data-dir/keystores/node` |
| LDAP/proxy TLS fails after upgrading to 3.87+ | New Java 21 truststore lacks old CAs | Install CAs in new runtime's trust configuration |
| Missing repository list | Wrong database snapshot or wrong DB restored | Check database recovery ID |
| Docker image missing layers | Incomplete blob store/prefix/snapshot | Cross-check manifests/layers and storage |
| Permission denied on blobs | Wrong ownership/ACL/mount path | Fix storage permissions for service account |
| Wrong URL redirects | Reverse proxy/base URL config not restored | Check `Host`/`X-Forwarded` headers/base URL |
| Repair task reports conflicts | Complex data mismatch or wrong scope | Stop and request support/DBA review |
| Search returns incomplete results | Index not rebuilt or upgrade tasks pending | Check upgrade paths and repair/rebuild tasks |

### 15.1. Do Not Use These Shortcuts as "Quick Fixes"

- Never copy live running database files.
- Never combine H2 files from different timestamps.
- Never run an older binary against an upgraded data directory.
- Never delete blobs directly from the filesystem/buckets.
- Never directly edit SQL tables without a supported procedure.
- Never point production Nexus at an experimental restore bucket.
- Never bypass checksums/backup manifests.
- Never open traffic while data repair is still running.
- Never delete backups before recovery tests and acceptance finish.

## 16. RPO, RTO, and Recovery Drills

RPO (Recovery Point Objective) is the maximum acceptable data loss measured in time. RTO (Recovery Time Objective) is the target time for service recovery.

Examples:
- 15-minute RPO: database/blob replication or backup cadence must meet this maximum data loss threshold.
- 4-hour RTO: data restore, database restore, and validation must finish within 4 hours.

These are target examples. Calculate RPO/RTO per workload and storage/replication cost.

### 16.1. Measuring Actual RPO

1. Select database backups and blob snapshots.
2. Record recovery points for each component.
3. Compute the delta between incident time and recovery point.
4. Measure potential lost uploads/downloads/metadata changes.
5. Note if database/blob points diverge.
6. Identify worst-case within the period.

### 16.2. Measuring Actual RTO

Break down durations:
- Provisioning hosts/databases/storage.
- Downloading/installing compatible binaries.
- Restoring PostgreSQL/H2.
- Restoring blob stores.
- Restoring configs/secrets.
- Startup and repair.
- Smoke tests/approval.
- DNS/load balancer cutover.

If restoring multi-TB blob stores takes many hours, increasing database backup frequency alone will not solve RTO. You need snapshots/replication and a storage-aware strategy.

### 16.3. Drills

1. Use encrypted backups in a test zone.
2. Restore into an isolated environment.
3. Verify versions/databases/runtimes.
4. Run representative client tests.
5. Check component counts/sample checksums.
6. Test logins, permissions, and proxies.
7. Measure RPO/RTO.
8. Document evidence and gaps.
9. Update runbooks and rehearse again.

A backup that has never been restore-tested is insufficient proof of recoverability.

## 17. Practice Lab: Restoring to a Compatible Version and Configuration

### Lab A — Build Recovery Inventory

1. Record Nexus version/build from the lab deployment.
2. Record database engine/version.
3. Inventory blob stores, types, and paths/buckets.
4. Record data directory, install directory, and Java runtime.
5. Inventory plugins, truststores, keystores, secret references, and reverse proxies.
6. Create a backup manifest with timestamps/recovery IDs.

**Result:** a compatibility map usable to provision targets.

### Lab B — Same-Version H2 Restore

1. Create an H2 backup via offline copy or task.
2. Back up blob stores at the same recovery point.
3. Create a clean lab target at the matching version.
4. Stop the target.
5. Restore the complete H2 file set and blob stores.
6. Restore node identity/config per procedure.
7. Start and verify repositories/components/assets.

**Result:** H2 database and blob bytes from the same recovery point operate cleanly.

### Lab C — PostgreSQL Restore

1. Create a `pg_dump` or physical backup/PITR lab.
2. Take a blob-store snapshot in the same window.
3. Restore the database to a clean PostgreSQL target.
4. Restore blob stores and required data directory.
5. Configure Nexus to point to the target database.
6. Start on an isolated network.
7. Verify DB, component, and blob states.

**Result:** PostgreSQL deployment recovers without misusing H2 tasks.

### Lab D — Version/Runtime Compatibility Check

1. Run a restore test on the backup's version.
2. Record baseline plugins/configs/truststores.
3. Clone the environment and test an upgrade following official paths.
4. Check Java runtime, database migration, and CA trust.
5. Run post-upgrade validation.
6. Practice rollback strictly in the lab by restoring the pre-upgrade backup.
7. Document why swapping an older binary onto an upgraded data directory is not a valid downgrade.

**Result:** clear distinction between restoring an older version and migrating/upgrading to a newer version.

### Lab E — Data Repair After Skewed Restore

1. Create a lab backup with database/blobs at two different points.
2. Restore into an isolated network.
3. Identify missing metadata or orphaned blobs.
4. Scope Data Repair Plan by time range/blob store/repository.
5. Review the plan.
6. Execute per your lab version's procedure.
7. Verify components/assets and checksums.
8. Save the repair report.

**Result:** understanding controlled reconciliation without direct storage/database edits.

### PASS Criteria

| Criterion | PASS When... |
|---|---|
| Compatibility inventory | Lists Nexus version, DB engine/schema, Java, and plugins |
| Backup coherence | DB and blob stores have matching recovery points |
| Configuration | JDBC, paths, TLS, secrets, and identity restored |
| H2/PostgreSQL | Exact database-appropriate procedure used |
| Restore | Nexus starts on a compatible version |
| Consistency | Component metadata and blob assets align |
| Repair | Data repair executed only after reviewing plan |
| Validation | Repositories, search, downloads, uploads, and client tests pass |
| RPO/RTO | Actually measured and compared against targets |
| Evidence | Manifests, checksums, logs, and restore tests saved |

## 18. Self-Check Questions

1. **Why must the database and blob stores be restored at the same recovery point?** The database holds pointers/metadata to blobs; time skew can create missing data or orphaned blobs.
2. **Can an H2 restore take only a single DB file?** No; use the entire file set matching the backup timestamp/procedure.
3. **Does the H2 backup task back up blob stores?** No; blob stores must be backed up separately at the same time.
4. **Does Nexus have a PostgreSQL backup task similar to H2?** No; use PostgreSQL-native or infrastructure-provider backups.
5. **Does Nexus PostgreSQL have a global read-only mode for backups?** No; normal activity can modify metadata.
6. **Why not downgrade using an older binary?** The data directory/schema may have been updated by the newer version; downgrades are unsupported.
7. **Is OrientDB still supported after 3.70.x?** No; versions after 3.70.x require migrating to H2 or PostgreSQL.
8. **What Java change occurred in Nexus 3.87+?** It uses a bundled Java 21 runtime per upgrade documentation.
9. **Are older Java truststores automatically reused?** Not necessarily; CAs must be configured for the new runtime.
10. **What if the database lacks metadata while blobs remain?** Use version-appropriate Data Repair Plan/Execute and review scope.
11. **Which version renamed data repair tasks?** 3.84.0 per Sonatype documentation.
12. **What requires attention when restoring to another server?** Data directory, node ID/keystores, paths, external DB, and credentials.
13. **How are file-based blob stores moved to new paths?** Follow location/mapping change procedures rather than just moving files and ignoring DB configs.
14. **Can an H2 backup ZIP be used to migrate arbitrary deployments?** No; the backup task has specific purposes and restore scopes.
15. **How do you know a backup is usable?** Test restoring it, verify metadata/blob consistency, and run client smoke tests.

## Official References

- [Sonatype – Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): overview of database, blob stores, and data recovery.
- [Sonatype – Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): backup components and recovery-point coordination.
- [Sonatype – Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html): native PostgreSQL backup/restore and consistency.
- [Sonatype – Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html): offline H2, backup task, and file set restores.
- [Sonatype – Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): pre-upgrade backups, unsupported downgrades, and Java runtimes.
- [Sonatype – Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): special migration/version milestones.
- [Sonatype – Nexus Repository Database](https://help.sonatype.com/en/database-options.html): OrientDB, H2, and PostgreSQL compatibility.
- [Sonatype – Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html): repair plans and reconciling databases/blob stores; task renaming in 3.84.0.
- [Sonatype – Directories](https://help.sonatype.com/en/directories.html): install directory and data directory.
- [Sonatype – Storage Guide](https://help.sonatype.com/en/storage-guide.html): blob stores and storage layout.
- [Sonatype – Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html): RPO/RTO and restore testing.
- [Sonatype Support – Moving a Nexus Repository 3 Instance to a New Location](https://support.sonatype.com/hc/en-us/articles/360010352014-Moving-a-Nexus-Repository-3-Instance-to-a-New-Location): node/data/blob/database considerations during relocation.
- [Sonatype – Resiliency and High Availability](https://help.sonatype.com/en/resiliency-and-high-availability.html): database failures, restores, and support guidance.

*Restore commands and file paths in this lesson are examples that must be adapted to your operating system, database, deployment, and Nexus version. Never run restores on production without verifying targets, recovery points, permissions, and backup integrity. This is a design runbook; official version-specific procedures and DBA/Sonatype Support guidance take precedence when handling production data.*
