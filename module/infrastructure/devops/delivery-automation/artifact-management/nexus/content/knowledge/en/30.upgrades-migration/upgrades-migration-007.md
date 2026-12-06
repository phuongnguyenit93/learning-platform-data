# Moving Servers or Blob Stores Using Supported Procedures

> **Chapter:** Upgrades and Migration  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Scope:** Planning the migration of Sonatype Nexus Repository to a new server/infrastructure or moving content between blob stores; choosing the right method based on database, repository type, storage backend, and version; ensuring database, blobs, Node ID, configurations, permissions, and consumer endpoints remain consistent after cutover.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish server migration, data directory relocation, blob store migration, and changing a repository's blob store.
2. Inventory the Nexus instance, database, repositories, blob stores, Node ID, and infrastructure dependencies.
3. Choose the appropriate migration strategy for H2/PostgreSQL, file/S3/object storage, and single-node/HA deployments.
4. Move a file blob store to a new location using supported procedures.
5. Use the `Admin - Change repository blob store` task when eligible.
6. Understand version, database, and repository format limits of migration tasks.
7. Use vendor tools when migrating large datasets to object storage.
8. Move Nexus to a new server while preserving the exact data directory, database, blob content, and Node ID.
9. Perform delta sync, write freezes, cutover, and controlled rollback.
10. Verify repositories, artifact digests, metrics, logs, and pipelines after migration.

**Core Principle:** Migration means moving a system with tightly coupled components. The database holds metadata and references to blobs; blob stores hold artifact bytes; the data directory holds configuration and the Node ID. Moving only part of the system and starting Nexus can leave missing artifacts, orphaned references, or an instance assuming the wrong identity. Back up the entire backup set before starting and cut over only after verifying consistency. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

## 2. Distinguishing Types of Migration

The phrase "move Nexus" can describe very different changes. Identify the exact goal before selecting a task.

| Change Type | What Moves | Typical Mechanism |
|---|---|---|
| Old server to new server | Application, database connection, data/config, blob storage, and Node ID | Backup/restore, redeploy same version, endpoint cutover |
| File blob store to new volume | Blob files to new path/storage filesystem | New blob store + blob store group/task or shared storage procedure |
| Repository to another blob store | Repository components from source blob store to destination | Admin - Change repository blob store |
| Blob store group member change | Blobs from a group member drained or replaced | Admin - Remove a member from a blob store group |
| File storage to S3/cloud | Objects/blobs to cloud object storage | Vendor migration tools and Sonatype-supported config update procedure |
| On-prem to resilient/HA | Database, blob storage, then node/load balancer architecture | Phased migration |

Do not change an existing blob store's path by editing the path string and hoping Nexus discovers the data. Per Sonatype documentation, a blob store's path cannot be altered directly after creation; create a new blob store at the destination and use a supported data migration procedure. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html)

## 3. Pre-Migration Inventory

Create an inventory to know what must move and the relationships between components.

### 3.1. Nexus Instance

Record:
- Nexus Repository version/build and edition/license.
- Java/runtime, OS, container image, or installation package.
- Application directory and data directory.
- Database type/version/endpoint/schema.
- Node ID and keystores/truststores.
- HTTP/HTTPS connectors, base URL, reverse proxy, and load balancer.
- HA/single-node topology, node names, and health checks.
- Scheduled tasks, cleanup policies, and maintenance windows.
- TLS certificates, DNS, firewall, egress proxy, and outbound dependencies.

### 3.2. Repository and Blob Store Mapping

Build a table for every repository:

| Repository | Format/Type | Current Blob Store | Consumers/Endpoints | Migration Action |
|---|---|---|---|---|
| `maven-releases` | Maven hosted | `file-default` | CI publish / build resolve | Move repository blobs |
| `maven-public` | Maven group | N/A or group metadata mapping | Developers/CI | Verify group semantics |
| `npm-proxy` | npm proxy | `file-cache` | CI resolve | Check task/version support |
| `docker-hosted` | Docker hosted | `s3-docker` | CI push/runtime pull | Check manifests/layers |
| `raw-archive` | Raw hosted | `file-archive` | Release downloads | Move and verify digests |

Values in the table are examples. Pull actual names and mappings from the Nexus UI/API and active configuration. Group repositories may hold group-specific metadata/assets while member repositories hold their own content; do not assume moving a group automatically moves all members.

### 3.3. Capacity and Performance

Gather:
- Total size and blob count.
- Daily or weekly growth.
- Component/asset counts by repository/format.
- Storage tier, IOPS, throughput, and latency.
- Network bandwidth between source and destination.
- S3/object request costs, replication lag, and transfer costs.
- Full copy duration and delta sync duration.
- Destination capacity plus headroom for temporary duplicate data.
- Database backup size and restore duration.

Estimate copy duration:

```text
Approximate minimum time = data to copy / effective throughput
```

For example: 4 TB at an effective throughput of 100 MB/s has a theoretical minimum of roughly 11.1 hours, excluding listing, checksumming, retries, API/database work, throttling, and delta sync. Benchmark in a similar environment rather than using nominal network bandwidth.

## 4. Choosing a Method Based on Architecture

### 4.1. When to Use Server Backup/Restore

Use backup/restore when:
- Moving the entire Nexus to a new host/VM/container.
- Changing OS or installation paths.
- Moving environments/cloud regions.
- Needing to preserve database and repository state intact.

The backup set must include the database and corresponding blob stores, Node ID, and required file system configuration. Back up the database and repository data at close timestamps. If using the default file blob store inside the data directory, avoid backing up blob data twice when backing it up separately. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 4.2. When to Use `Admin - Change repository blob store`

Use this task when moving a repository's content from a source blob store to a destination blob store without migrating the entire server.

The task:
- Copies components from one blob store to another.
- Keeps the repository serving artifacts during migration.
- Writes new components to the destination while copying older data in batches.
- Runs in the background and can take a long time.

This task is only available in licensed Nexus Repository entitlements. Sonatype recommends Nexus 3.58.0 or later; older versions carry data loss risks. [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html)

### 4.3. When to Use a Blob Store Group

Use a group when relocating a file blob store to a new path via adding a new member and draining the old member:
- Back up the blob store.
- Create a new blob store at the destination location.
- Add the existing blob store to a group.
- Set an appropriate fill policy.
- Add the new blob store as a member.
- Use the `Remove a member from a blob store group` task to move content and remove the old member.

Choose the fill policy and member ordering properly per documentation. The removal task writes blobs from the removed member back to the group, then deletes them from that member. Verify capacity and take backups beforehand. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html) [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html)

## 5. Moving a File Blob Store to a New Location

### 5.1. Shared Storage Procedure Described in Sonatype Documentation

When moving a blob store to a shared network location in a supported deployment:
1. Back up the blob store.
2. Create/prepare an empty new location and check mounts/permissions.
3. Only within the supported Migrating to Shared Blob Storage procedure, update the blob store path in the UI to the new location; do not apply this step for general migrations.
4. Put Nexus into read-only mode during the transfer.
5. Use a copy tool like `rsync` or a vendor tool to transfer blobs.
6. Verify data and permissions at the destination location.
7. Disable read-only mode and confirm the service operates properly.

The Migrating to Shared Blob Storage documentation requires the destination location to be empty when changing an existing blob store's location, and enabling read-only mode during relocation to prevent database corruption. This capability is only available in Nexus Repository Pro and requires shared network storage for HA. It is a specific documented procedure; do not generalize it into arbitrary path editing for every blob store. For standard migrations, create a new blob store and use a blob store group or supported migration task. Verify exact UI/version before acting. [Sonatype — Migrating to Shared Blob Storage](https://help.sonatype.com/en/migrating-to-shared-blob-storage.html)

### 5.2. Filesystem Checks

Before copying:
- Which user/group owns the Nexus process?
- Are UID/GID aligned on source and destination?
- Are free space, inodes, and quotas sufficient?
- Are mount options, filesystem consistency, and durability appropriate?
- Are file permissions, symlinks, and metadata preserved?
- Does the network filesystem have latency/performance suitable for Nexus?
- Does the copy tool handle files changing in flight?
- Is the destination truly empty or are hidden files/old backups present?

Example file store copy using `rsync` within a maintenance window:

```bash
rsync -aH --numeric-ids --info=progress2 \
  /mnt/nexus-blobs-source/ \
  /mnt/nexus-blobs-destination/
```

This is a reference example only; depending on filesystem and platform, check ACLs, xattrs, hard links, sparse files, and ownership. Use trailing slashes carefully to copy directory contents. Do not delete the source immediately after copying; retain the source until the destination is verified and the rollback window closes.

### 5.3. Verifying the Copy

Check:
- Total file/object counts and total bytes.
- Representative blob paths across all repositories.
- File sizes and checksums/hashes per tool capabilities.
- Ownership/permissions and read/write access by the Nexus service user.
- Zero copy errors, permission denied messages, or skipped files.
- No missing-blob errors in Nexus logs after cutover.
- Artifact downloads return exact bytes/digests.

Matching counts and total bytes alone are not enough to prove every file is intact; use checksum sampling or full checksum verification based on RPO/data integrity requirements and cost.

## 6. Moving a Repository to Another Blob Store via Task

### 6.1. Eligibility and Version Limits

Per Sonatype documentation for `Admin - Change repository blob store`:
- Task requires licensed Nexus Repository entitlements.
- Upgrade to Nexus 3.58.0 or later before using; older versions have known data loss risks.
- Task is unavailable for OrientDB from 3.45.0 onward.
- Task was disabled in certain versions between 3.45 and 3.58.0.
- Proxy repository support was added in 3.61.0.
- Group repository support was added in 3.65.0 and requires PostgreSQL.
- Repository and target blob store must meet task configuration rules; a blob store group cannot be used directly as the destination.

Verify the release notes, API/UI, and support matrix of your exact instance. Do not apply this task to OrientDB or versions in the disabled range simply because the menu/task name appears in newer docs. [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html)

### 6.2. Configuration Procedure

1. Back up the database and source blob store.
2. Create the destination blob store with appropriate capacity, permissions, and encryption.
3. Confirm the destination has no conflicting data.
4. Go to Settings → Tasks.
5. Create a task of type `Admin - Change repository blob store`.
6. Select the repository to move.
7. Select the Target Blob Store.
8. Configure schedule and notifications per the change plan.
9. Review source repository, destination, and version/database compatibility.
10. Run the task during the chosen window and monitor task logs.

Once the task starts:
- Nexus updates repository configuration so new writes go to the destination.
- Existing components are copied in batches from source to destination.
- Content continues to be served during migration per task behavior.
- The destination field clears after starting to prevent accidental reconfiguration; this does not mean the destination is empty or the task failed.
- You can stop/restart the task per guidance without altering the chosen target.

Exact statuses/fields vary by version and UI. Read task logs and instance documentation before intervening.

### 6.3. Group Repositories Have Special Semantics

When run on a group repository, the task moves only metadata assets tied directly to the group repository's content ID; it does not move or affect data inside member repositories. Using the task on group repositories requires PostgreSQL.

If the goal is moving the actual artifacts of members, migrate each member repository or use an appropriate method for the blob store layout. Do not conclude that moving a group moves all hosted/proxy member data. [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html)

### 6.4. Monitoring the Task

Record:
- Task ID/name and start/end times.
- Source repository and source blob store.
- Destination blob store.
- Component/asset counts before and after.
- Task progress/logs, exceptions, and retries.
- Read/write behavior and latency during migration.
- Disk/network/database load.
- Task completion timestamp.

Tasks can take considerable time. Plan capacity and performance ahead, especially when migrating multiple terabytes or multiple repositories concurrently. Sonatype publishes performance testing; results depend on storage type and environment, so do not treat sample benchmarks as guaranteed throughput. [Sonatype — Change Repository Blob Store Performance Testing](https://help.sonatype.com/en/change-repository-blob-store-task-performance-testing.html)

## 7. Migrating a Blob Store to Cloud Object Storage

### 7.1. Using Vendor Migration Tools

For large datasets, Sonatype recommends cloud vendor tools for faster, more cost-effective copying. The process for moving files/objects to S3, Azure, or Google Cloud Storage depends on the provider and deployment type.

Apply cloud-specific procedures only when the Nexus instance runs in the same cloud environment as the destination cloud blob store. Do not point an on-premises Nexus to a cloud object blob store in production using these migration examples. Back up the blob store before any operation. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html)

Examples of provider tools:
- AWS DataSync for file/object data transfer.
- Azure Storage migration/transfer tools.
- Appropriate Google Cloud Storage transfer tools.

Select tools based on source type, destination, region, network, encryption, metadata preservation, and vendor guidance. For multi-terabyte datasets, work with the cloud vendor to forecast duration, request/egress costs, and throttling.

### 7.2. Online Copy and Final Sync Approach

One vendor migration approach described by Sonatype:
1. Create the new cloud blob store in Nexus.
2. Use the vendor tool to copy source data to the destination while Nexus remains running to minimize downtime.
3. Stop Nexus once bulk copying finishes.
4. Sync final deltas while the server is stopped.
5. Update database configuration following Sonatype's exact cloud migration procedure.
6. Start Nexus and verify repository mappings, readback, and metrics.

Note: some Sonatype cloud migration procedures include a SQL update step for blob store configuration. This is a direct database operation—execute only the exact script, version, sequence, and conditions specified in official documentation or under Sonatype Support direction. Never rewrite, alter table/field names, or test guessed SQL on production. Keep database and blob store backups prior to this step. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html)

### 7.3. S3 and Object Storage Checks

Before cutover:
- Correct bucket/prefix and region.
- Versioning and replication aligned with DR policy.
- IAM policies granting least-privilege permissions to the Nexus runtime and migration role.
- KMS keys/encryption context restored at the destination.
- Network endpoints, DNS, private endpoints, and TLS operational.
- Object counts/bytes, checksums, or inventories aligned.
- Replication lag within acceptable limits.
- Lifecycle policies do not expire objects still referenced by Nexus.
- Backup account/DR identities can read objects.

Do not enable lifecycle expiration on a prefix holding live Nexus blobs without understanding reference and backup/restore semantics.

## 8. Moving the Entire Nexus Instance to a New Server

### 8.1. Migration Strategies

Two basic strategies:

| Approach | Description | Best Fit |
|---|---|---|
| Cold migration | Stop Nexus, back up/copy DB and blobs, restore on new host, switch traffic | Moderate datasets where downtime is acceptable |
| Staged/online migration | Pre-copy storage/DB via supported mechanisms, final sync/freeze, cut over | Large data requiring minimal downtime with solid orchestration |

Database and blob stores must share the same recovery point. If PostgreSQL and object storage have separate snapshot/replication mechanisms, verify consistency guarantees and final sync. Do not merely clone a VM and change its IP if the database/blobs/configs live on external services or separate paths.

### 8.2. Preparing the New Server

- Install the exact same Nexus version/build inventoried.
- Prepare Java/runtime/OS/containers per the support matrix.
- Prepare the data directory and filesystem permissions.
- Connect the restored database or new database endpoint.
- Mount blob stores/object stores with accurate paths/credentials.
- Restore the Node ID into `data directory/keystores/node` before starting.
- Install certificates/truststores and licenses/entitlements.
- Configure proxies, firewalls, outbound DNS, and connectors.
- Prepare hostname or reverse proxy cutover.
- Enforce maintenance/traffic isolation so two Nexus instances never write to the same database/blob store outside a supported architecture.

Node ID backups live in the data directory at `keystores/node`. Sonatype requires restoring these exact files to the same location before startup so blob metrics (size/count) and Nexus Firewall reports continue working. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 8.3. Cutover Checklist

1. Announce the maintenance window and block new pipeline publishes.
2. Stop the source Nexus at the final consistency point.
3. Complete final database/blob sync or choose a backup set from the same recovery point.
4. Restore the database and all corresponding blob stores at the destination.
5. Restore data/config/Node ID.
6. Verify database connectivity and filesystem/object permissions.
7. Start Nexus on the new host on an isolated network.
8. Inspect startup logs, database migration messages, task states, and health endpoints.
9. Verify repository lists, Blob Store mappings, and representative artifacts.
10. Run a read canary and a write canary in a test hosted repo.
11. Verify TLS, authentication, authorization, and upstream proxies.
12. Switch DNS/load balancer/consumer endpoints.
13. Monitor traffic, errors, metrics, and pipelines.
14. Decommission the old host only per the approved retention/rollback plan.

Never allow two independent instances to share the same database/data path unless using a Sonatype-supported deployment topology. Especially never allow the source instance to keep accepting writes after the destination has cut over and started receiving publishes.

## 9. Rollback Plan

Before migration, define rollback triggers:
- New Nexus fails to start or database migration fails to complete.
- Artifact digest mismatch.
- Wrong repository mapping or missing blobs.
- Read/write canary failure.
- Broken authentication/TLS/proxy integrations.
- Error rate/latency exceeding rollback thresholds.
- Unconfirmed database/blob store consistency.

### 9.1. Rollback Before the New Host Receives Writes

If the new host has not received publishes:
1. Keep the source host and backup set intact.
2. Stop/isolate the new host.
3. Route traffic back to the source per plan.
4. Confirm the source remains at a consistent recovery point.
5. Investigate failures on the new host.

### 9.2. Rollback After the New Host Has Received Writes

More complex:
- Do not simply flip DNS back to the source because the source database/blobs will be stale.
- Halt new writes and inventory publishes created on the new host.
- Select a recovery point and sync new data using a supported procedure.
- Never overwrite the new database with the old database without reconciliation.
- If consistency cannot be guaranteed, keep traffic on one side, recover from backup, and republish missing artifacts from authoritative sources.

Rollback must be practiced during rehearsal before production. The old host is a valid rollback target only while its data state remains consistent with occurred writes.

## 10. Post-Migration Verification

### 10.1. Database and Repositories

- Nexus version/build and database connections accurate.
- Repository configurations, types, formats, and blob store mappings complete.
- Users/roles/realms, content selectors, and anonymous policies accurate.
- Scheduled tasks, cleanup policies, and capabilities intact.
- Browse/search indexes and format metadata operational.
- No database/blob reference errors in logs.

If database migration or version changes require post-migration tasks, wait for them to finish before further upgrades or declaring stability. Sonatype warns against restarting while post-migration tasks run, as it can corrupt browse/search indexes. [Sonatype — Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html)

### 10.2. Artifact Integrity

Perform representative checks by format:
- Maven: POM, main JAR, classifiers, and checksums.
- npm: package metadata, tarballs/integrity.
- Docker/OCI: manifests, configs, layers, and digests.
- Helm: chart metadata/archives or OCI artifacts.
- Raw: file paths, sizes, and SHA-256.
- Proxy: cached artifacts and a safe cold-cache fetch.

Compare digests against release manifests or backup inventories. An HTTP 200 response does not prove byte integrity.

### 10.3. Pipelines and Observability

- Developer/CI consumers resolve from intended URLs.
- Publishers write only to designated hosted repositories.
- Docker login/pull/push and connector ports work.
- TLS cert chains/hostnames valid.
- Proxy egress to upstream succeeds.
- Prometheus scrapes and status endpoints work.
- Logs are forwarded; audit events appear.
- Backup schedules target the new storage.
- Restore/runbooks and on-call ownership updated.

## 11. Key Differences and Limitations to Remember

| Situation | Guidance / Limit |
|---|---|
| Changing path of an existing blob store | Do not edit the old path arbitrarily; create a new blob store and use a supported migration |
| Change repository blob store | Licensed feature; 3.58+ recommended |
| OrientDB | Change repository blob store task unavailable from 3.45 onward |
| Nexus 3.45–3.58 | Task disabled in documented version range |
| Proxy repositories | Task supported from 3.61 onward |
| Group repositories | Task supported from 3.65 onward, requires PostgreSQL; moves only direct group metadata, not member data |
| Blob store group | Use remove-member task to evacuate data from a removed member |
| Cloud object storage | Apply cloud procedures suited to the deployment environment; do not use on-prem-to-cloud examples as production patterns |
| HA/shared storage | Needs shared location accessible by all nodes; verify entitlement/architecture |
| Node ID | Restore exact ID prior to startup |
| SQL config updates | Use only official version-specific scripts/Support; never guess |

## 12. Troubleshooting

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Nexus cannot see artifacts after move | Wrong database mapping or blob destination | Check repository mapping, task logs, and blob paths |
| Change repository blob store task missing in UI | Edition/version/database unsupported | Check entitlement, OrientDB, versions 3.58/3.61/3.65 |
| Move task fails mid-way | Storage/network/DB error or destination permissions | Task logs, disk/I/O, DB, and retry guidance |
| Destination blob store not receiving writes | Task never started or wrong config/target | Task state, repository config, and write canary |
| Task reports complete but downloads fail | Missing blobs or wrong mappings | Search, asset metadata, logs, and checksums |
| Moving group did not move hosted member data | Semantics only apply to group metadata | Move each member repository individually per plan |
| File store copy has wrong owner | UID/GID/ACLs not preserved | Check service account, ACLs/xattrs, and permissions |
| S3 objects return AccessDenied | Incorrect IAM/KMS/bucket policy | Test using the Nexus runtime identity |
| Slow S3 replication | Replication lag or wrong versioning/config | Bucket metrics, object versions, and final sync |
| New Nexus fails to start | DB URL, secret, filesystem, Node ID, or version mismatch | Startup logs, config, and database connectivity |
| Wrong blob size/count metrics | Node ID not restored | Restore Node ID to exact path and re-check |
| Pipelines still hit old host | Hard-coded DNS/caches/configs | Search endpoints in clients/CI, DNS TTL, and proxies |
| Old host rollback missing artifacts | New host accepted writes post-cutover | Inventory writes and sync via supported recovery |
| Post-migration task runs too long | Index/build tasks or large data volume | Task logs, CPU/DB, and do not restart mid-process |

Never use SQL/filesystem manipulation directly to delete blobs, rewrite database references, or patch metadata outside Sonatype-supported procedures. An ad-hoc manual path tweak can render an entire repository inaccessible.

## 13. Lab: Moving a Repository to a New Blob Store

**Context:** A lab Nexus has a Maven hosted repository using a file blob store. Move the repository to a new blob store, then verify and rehearse rollback in the lab.

### Part A — Prerequisite Checks

1. Record Nexus version, edition, and database type.
2. Verify the `Change repository blob store` task is supported.
3. Back up the database and source blob store.
4. Record the repository-to-blob-store mapping.
5. Record component counts, asset counts, and sample digests.
6. Create an empty destination blob store and verify permissions/capacity.
7. Draft the change/rollback plan.

### Part B — Task Migration

1. Go to Settings → Tasks.
2. Create `Admin - Change repository blob store`.
3. Select the lab repository.
4. Select the destination blob store.
5. Review source/target and schedule.
6. Run the task.
7. Monitor task logs, write location, and migration progress.
8. Once finished, confirm the repository mapping points to the destination.
9. Search components and download sample assets.
10. Compare checksums/digests and run a read/write canary.

### Part C — Server Migration

1. Restore the backup set onto a new lab host.
2. Restore the database, blob store, data configuration, and Node ID.
3. Start with traffic isolated.
4. Verify repositories, TLS, authentication, and logs.
5. Test consumer pipelines using a test hostname.
6. Execute a simulated cutover.
7. Rehearse rollback before the new host accepts production writes.

### Lab Results Sheet

```text
Nexus version / edition: _________________________________
Database type: ___________________________________________
Source repository: _______________________________________
Source blob store: _______________________________________
Destination blob store: __________________________________
Change repository blob store task supported: _____________
Source component / asset count: __________________________
Destination capacity / permissions: _______________________
Backup set ID: ___________________________________________
Task start/end/status: ___________________________________
Task log reference: ______________________________________
Destination repository mapping: __________________________
Artifact digest/readback result: __________________________
Pipeline canary result: ___________________________________
Node ID restored: _________________________________________
Cutover/rollback rehearsal: _______________________________
Recovery owner / change record: ___________________________
Issues / follow-up: _______________________________________
```

## 14. Self-Check Questions

1. How does moving a server differ from changing a single repository's blob store?
2. Why must the database and blob stores be backed up at the same recovery point?
3. Why can't you edit an existing blob store's path and simply restart Nexus?
4. What does the `Admin - Change repository blob store` task do?
5. Why does Sonatype recommend Nexus 3.58.0 or later for this task?
6. Does the task support OrientDB? Why must you check database type?
7. In which versions were proxy and group support added?
8. When moving a group repository, is member repository content moved?
9. When should you use a blob store group and the `Remove a member` task?
10. What conditions must destination storage meet before copying?
11. Why must read-only/write-freeze be enabled during a shared-storage move?
12. Why does cloud migration need a final sync after stopping Nexus?
13. Why must SQL configuration updates be run only under official procedures?
14. Which reports/metrics are affected by Node ID?
15. Which steps must complete prior to DNS/load balancer cutover?
16. Why is rollback complicated once the new host has accepted writes?
17. Which digests should be compared to verify migrated artifacts?
18. What checks must run post-migration beyond verifying UI access?

## 15. Official References

1. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html) — moving blob stores, blob store groups, and vendor migration tools.
2. [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html) — repository relocation task, supported databases/versions/formats, and rollback.
3. [Sonatype — Change Repository Blob Store Performance Testing](https://help.sonatype.com/en/change-repository-blob-store-task-performance-testing.html) — performance factors and testing limits.
4. [Sonatype — Migrating to Shared Blob Storage](https://help.sonatype.com/en/migrating-to-shared-blob-storage.html) — moving paths to shared network locations and read-only windows.
5. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html) — `Remove a member from a blob store group` and migration tasks.
6. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — database, blob store, data directory, and Node ID.
7. [Sonatype — Migrating to a Resilient Deployment](https://help.sonatype.com/en/migrating-to-a-resilient-deployment.html) — phased migration to PostgreSQL/blob storage/HA.
8. [Sonatype — Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html) — database migration and post-migration tasks.

> **Completion Criteria:** the migration method matches the change type, database, version, and storage backend; database/blob/config/Node ID backups are restorable; destination capacity/permissions are verified; cutover includes freeze/final sync and rollback; tasks/logs are monitored; repository mappings, artifact digests, client pipelines, TLS, metrics, and logs are all verified after moving.
