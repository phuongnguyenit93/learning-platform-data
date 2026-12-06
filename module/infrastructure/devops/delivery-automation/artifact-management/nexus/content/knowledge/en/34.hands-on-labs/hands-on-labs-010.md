# Designing Retention Policies Alongside Backup and Restore Plans

In operating Sonatype Nexus Repository, retention policies determine which artifacts remain in repositories; backup and restore plans protect the ability to recover metadata, configuration, and artifact content during an incident. These two must be designed together: if cleanup accidentally deletes a component or a backup does not contain the exact blob store matching the database, an organization can lose artifacts needed for builds and releases.

This hands-on lab walks learners through a simulated scenario: building retention policies for Maven SNAPSHOTs and proxy caches, protecting releases, assembling a backup set with a consistent recovery point, and then practicing a restore in an isolated environment. Learners will produce evidence via cleanup previews, backup manifests, restore results, and checksum verification.

This lab applies to self-hosted Sonatype Nexus Repository 3. UI steps, cleanup features, and task names may vary depending on version and entitlement. Check your lab's license/edition, database backend, and Nexus version before proceeding.

## 1. Objectives and Deliverables

After completing this lab, learners will be able to:

- Classify repositories by criticality and artifact retention requirements.
- Design separate cleanup policies for hosted SNAPSHOTs, proxy caches, and releases.
- Read previews to confirm policies select only the intended components.
- Distinguish soft delete from blob store compaction for reclaiming disk space.
- Define RPO, RTO, and the components required in a backup set.
- Plan consistent backups across the database, blob stores, and filesystem.
- Restore a Nexus copy in an isolated environment and verify artifacts post-restore.

**Lab deliverables to retain:**

1. Inventory table and retention matrix for the lab repositories.
2. Created cleanup policies, assigned repositories, and preview reports.
3. Backup runbook stating RPO/RTO, backup components, schedule, and storage location.
4. Backup manifest recording timestamps, sizes, checksums, and status of each part.
5. Restore drill report with actual timings, verification results, and remaining gaps.

## 2. Context and Environment Setup

### 2.1. Simulated scenario

A development team uses Nexus to manage artifacts for builds and releases. The environment includes the following repositories:

| Sample repository | Type | Contents | Criticality |
|---|---|---|---|
| **maven-releases** | Maven hosted | Tested internal releases used in production | Very high |
| **maven-snapshots** | Maven hosted | Development builds updated frequently | Medium |
| **maven-central-proxy** | Maven proxy | Dependencies cached from Maven Central | Medium |
| **maven-public** | Maven group | Unified read endpoint for developers and CI | High |
| **npm-hosted** | npm hosted | Internal packages | High |
| **docker-hosted** | Docker hosted | Published internal images | High |

Repository names are illustrative. Substitute the actual repositories in your lab and record which Blob Store each repository uses.

Simulated recovery objectives for the lab environment:

- **Target RPO: 24 hours.** Data generated after the latest recovery point may have to be recreated, up to this objective.
- **Target RTO: 4 hours.** Service must return to operation within this timeframe after recovery begins.

These are simulated numbers for practice, not Nexus defaults or guarantees. Production environments must define RPO/RTO based on business requirements, data volume, blob store transfer time, and actual restore speed.

### 2.2. Prerequisites

Prepare:

- A non-production self-hosted Nexus Repository 3 instance with required admin privileges.
- Permissions to edit repositories and manage tasks.
- Appropriate Cleanup Policies entitlement. Availability depends on edition/license; verify in your environment before starting.
- One Maven hosted repository for SNAPSHOTs, one Maven proxy, and one Maven hosted repository for releases.
- Read access to database backend information: PostgreSQL or H2.
- Access to the filesystem or object storage containing blob stores.
- A backup storage location independent of the Nexus server with read/write permissions.
- An isolated Nexus environment for restore drills, disconnected from production load balancers and CI.
- Sample components with sufficient age and download history to exercise cleanup preview.

Do not run cleanup, compaction, or restore on production repositories during this lab. If existing data is not yet old enough to trigger cleanup conditions, use a dedicated test repository and wait for test data to reach the required age; do not alter system clocks or edit blobs directly to fake data.

## 3. Step 1 — Inventory and Data Classification

Before creating cleanup policies, document the data to protect and each repository's usage needs. Never apply the same retention period to every artifact type: production releases, SNAPSHOTs, and proxy caches have different lifecycles.

Fill in the following inventory table for your lab environment:

| Repository | Owner | Consumer | Blob Store | Data to retain | Deletion risk |
|---|---|---|---|---|---|
| **maven-releases** | Release team | Production, UAT | [blob-store-name] | Published releases and historical dependencies | Past builds/deployments cannot be reproduced |
| **maven-snapshots** | Development team | CI, integration tests | [blob-store-name] | SNAPSHOTs referenced by active branches | CI or test branches fail to resolve |
| **maven-central-proxy** | Platform team | Developers, CI | [blob-store-name] | Frequently used dependencies or offline build needs | Cache misses increase download time and upstream reliance |
| **maven-public** | Platform team | Maven clients | No dedicated blob if group-only | Endpoint and accurate membership | Clients cannot locate artifact sources |
| **npm-hosted** | Package owner | Application builds | [blob-store-name] | Internal packages referenced by applications | Application builds cannot install packages |
| **docker-hosted** | Container team | Runtime, CI | [blob-store-name] | Running images and rollback images | Cannot pull image to roll back |

For each repository, determine:

- Which artifacts must be kept because they run in production.
- Which artifacts can be regenerated from source or upstream.
- Which artifacts must be retained for audit, contractual, or support-window reasons.
- Who approves retention changes.
- Whether the repository is backed up in the same backup set or uses a separate snapshot/replication mechanism.
- Who is authorized to run cleanup, compaction, backup, and restore.

**Distinguish three data categories:**

- Published releases require strict protection policies. Do not use age- or usage-based cleanup without confirmed retention obligations.
- SNAPSHOTs are mutable development data and usually warrant shorter retention.
- Proxy caches can be re-fetched from upstream, but should be retained long enough to support repeatable builds, offline builds, or temporary upstream unavailability.

## 4. Step 2 — Design the Retention Matrix

Use the sample policies below as a starting point for the lab. The 30- and 120-day thresholds are practice assumptions; adjust them to match your team's release cadence, build frequency, and usage patterns.

| Data group | Sample policy | Target repository | Rationale |
|---|---|---|---|
| Maven SNAPSHOT | Delete SNAPSHOTs older than 30 days | **maven-snapshots** | Prune unused development builds |
| Maven proxy cache | Delete components not downloaded in 120 days | **maven-central-proxy** | Keep active cache and evict rarely accessed items |
| Maven release | No automated cleanup in the lab | **maven-releases** | Protect build reproducibility and rollback capability |
| npm hosted | Retain per package lifecycle and organizational deprecation policy | **npm-hosted** | Avoid deleting packages still referenced by apps |
| Docker hosted | Retain running images and approved rollback tags | **docker-hosted** | Ensure images remain pullable by tag/digest |

### 4.1. Understand cleanup criteria

Common criteria have distinct meanings:

- **Component Age (Days):** based on component age. For hosted repositories, age is measured from upload or update time; for proxy repositories, from first download.
- **Component Usage (Days):** based on last download time. If a component has never been downloaded, the publish or update date is used as the baseline.
- **Release Type:** distinguishes releases from prereleases per format. For Maven, versions containing **-SNAPSHOT** are treated as prereleases.
- **Retain Select Versions:** keeps the newest N versions for supported formats; availability depends on edition, database, and Nexus version.

Conditions within a single cleanup policy are combined with AND logic: a component must satisfy all selected criteria to be flagged for cleanup. Multiple policies can be assigned to a repository and may have overlapping conditions, so review the combined effect of all policies before applying.

### 4.2. Create a policy for Maven SNAPSHOTs

The goal is to select only SNAPSHOTs older than 30 days in **maven-snapshots**.

In Nexus:

1. Open **Settings → Cleanup Policies** in the newer UI. In Classic UI, open **Settings → Repository → Cleanup Policies**.
2. Click **Create Cleanup Policy**.
3. Name it **maven-snapshots-30d**.
4. Choose format **Maven**.
5. Set Release Type to **Pre-releases**.
6. Select criterion **Component Age (Days)** and enter **30**.
7. Save the policy.
8. Open **maven-snapshots**, go to **Cleanup**, assign the newly created policy, and save the repository.

For Maven, Release Type Pre-releases selects versions containing **-SNAPSHOT**. Component Age on hosted repositories is measured from upload or update time. Thus, this policy targets SNAPSHOTs older than the configured threshold.

### 4.3. Create a policy for the Maven proxy cache

The goal is to flag proxy components not downloaded for 120 days.

1. Open **Settings → Cleanup Policies**.
2. Create a policy named **maven-proxy-unused-120d**.
3. Choose format **Maven**.
4. Select criterion **Component Usage (Days)** and enter **120**.
5. Leave Release Type unselected if the policy should apply to both releases and SNAPSHOTs in cache.
6. Save the policy.
7. Open **maven-central-proxy**, go to **Cleanup**, assign the policy, and save.

Component Usage uses the last download timestamp. For components never downloaded, the publish/update date serves as the baseline. Check download history of critical dependencies before applying this threshold.

### 4.4. Protect releases and production images

In the lab, assign no cleanup policy to **maven-releases**. Document this exception in the retention matrix and require separate approval if the organization later wishes to prune old releases.

For Docker, consider how tags and digests reference manifests/layers. Cleanup policies can target tags/manifests per format criteria; images pulled by digest that no longer carry a tag must be evaluated separately. Do not apply simple age-based deletion rules to production image repositories without understanding the impact on tags, manifests, and layers.

## 5. Step 3 — Preview and Approve Cleanup

Preview is a mandatory step in this lab before running cleanup on any repository containing data that may need to be kept.

For each policy:

1. Open the Cleanup Policies page and select the policy.
2. Select the target repository under **Preview Cleanup Policy Results**.
3. Generate the preview or CSV report depending on the UI.
4. Review the listed namespaces, component names, versions, and paths.
5. Cross-check selected components against your inventory and retained artifacts list.
6. Record the expected count, preview timestamp, and reviewer.
7. If any protected component is selected, adjust the policy or separate repositories/scopes before proceeding.

A preview is a point-in-time snapshot, not a static audit. New components can be published or downloaded between preview and actual cleanup execution; actual counts may differ from preview. On large repositories, preview queries may also take time.

**Approval check:**

| Policy | Repository | Projected components | Any protected component selected? | Decision |
|---|---|---:|---|---|
| **maven-snapshots-30d** | **maven-snapshots** | [fill from preview] | Yes/No | Approve/Revise |
| **maven-proxy-unused-120d** | **maven-central-proxy** | [fill from preview] | Yes/No | Approve/Revise |
| None applied | **maven-releases** | 0 | No | Excluded |

If preview returns no results, check whether the repository contains components meeting the age/usage criteria. Never lower thresholds on a real repository just to force preview results.

## 6. Step 4 — Run Cleanup and Understand Space Reclamation Timing

A cleanup policy does not delete binaries from the blob store immediately. Nexus uses staged tasks:

1. **Admin - Cleanup repositories using their associated policies** marks matching components as soft-deleted.
2. **Admin - Cleanup unused asset blobs** marks orphaned asset blobs no longer referenced by any component.
3. **Admin - Compact blob store** removes soft-deleted blobs from storage to reclaim disk space.

Soft delete removes components from the UI and allows recovery while the blob is still retained. Soft-deleted data still consumes disk space. Blob store compaction is the physical deletion step; once a blob is hard-deleted, recovery requires a backup or another valid copy.

In **Settings → Tasks**:

- Inspect the task **Admin - Cleanup repositories using their associated policies**.
- Inspect the task **Admin - Cleanup unused asset blobs** for the relevant formats.
- Inspect the task **Admin - Compact blob store** for each blob store needing space reclamation.
- Read status, run times, logs, and repository/blob store scope.
- With Compact Blob Store, consider configuring **Blobs Older Than** to retain soft-deleted blobs for a grace period before hard deletion. This property was introduced in Nexus Repository 3.80.0; verify the UI and behavior for your running version.

In the lab, once the preview is approved, run the cleanup policy on the test repository. Confirm the target components are soft-deleted and no longer appear in Browse. Inspect logs and affected component counts.

If the objective is to practice restoring soft-deleted components, stop before the compaction step. If practicing space reclamation, run compaction only on the test blob store after confirming backups and soft-delete retention windows.

Do not conclude disk space has decreased simply because components vanished from the UI. Check storage metrics and blob store capacity after the corresponding tasks finish.

## 7. Step 5 — Define RPO, RTO, and the Backup Set

### 7.1. RPO and RTO

- **RPO (Recovery Point Objective):** maximum acceptable data loss, measured as the time span between an incident and the most recent recovery point.
- **RTO (Recovery Time Objective):** target duration to restore the service and return it to serving state.

Lab example:

| Metric | Simulated target | How to meet it |
|---|---|---|
| RPO | 24 hours | Back up database, blob stores, and filesystem at least daily at the same recovery point |
| RTO | 4 hours | Prepare runbooks, restore resources, access permissions, and conduct scheduled drills |
| Backup retention | 30 daily, 12 weekly, 12 monthly | Retain multiple checkpoints to recover prior to data corruption |
| Restore test | Quarterly | Restore into an isolated environment, measure timing, and verify artifacts |

Backup retention differs from component retention. Cleanup policies delete artifacts from live repositories, whereas backup retention governs how many historical points are available for recovery. Ensure backups can still restore artifacts mandated by retention policies.

### 7.2. Components requiring backup

Nexus stores repository content in blob stores, and metadata and configuration in the database. Backing up only the database or only the blob stores is insufficient.

| Component | Contents | Protection method |
|---|---|---|
| Database | Component metadata, asset references, repository configurations, and security data | PostgreSQL-native backup or managed provider backup; H2 uses corresponding H2 procedure |
| File blob store | Binary artifacts in blob directories | Filesystem snapshot/backup |
| S3 or object storage | Blob artifacts in buckets | Snapshots, versioning/replication, and cloud provider backup mechanisms |
| Nexus data directory | Repository data and Nexus-managed state | Filesystem backup; exclude blobs directory if backed up separately |
| Node ID | Unique instance identifier | Preserve **$data-dir/keystores/node/** and restore to exact path |
| Application/configuration | Application directory, config files, plugins/capabilities, and required runtime settings | Back up configs and record version and deployment parameters |
| Secrets and certificates | Database credentials, object storage keys, TLS certs, external auth | Store in an encrypted secret manager/backup with restricted access |

The database holds references to the blob store. If the database and blob stores are backed up at mismatched times, metadata may point to missing blobs, or blobs may exist without database records.

Schedule database and repository data backups close together to minimize skew. For PostgreSQL-backed deployments, Nexus does not support a global read-only mode; even some download requests can update metadata. When maximum consistency between PostgreSQL and blob stores is needed, stop Nexus during the backup window per Sonatype guidance.

### 7.3. Schedule backups for PostgreSQL

For production, PostgreSQL is the recommended backend. PostgreSQL backups are performed outside Nexus using PostgreSQL tools or infrastructure backup capabilities.

Example using **pg_dump** in custom format:

~~~bash
pg_dump -h <db-host> -U <backup-user> -d <nexus-db> -Fc -f nexus-db-YYYYMMDD.dump
~~~

- Replace placeholders with your lab host, user, database, and backup path.
- Supply credentials securely via a secret manager or **.pgpass**; never embed passwords directly in command lines or committed scripts.
- Custom format is already compressed; additional gzip is unnecessary.
- Record start/end times, file size, exit code, and backup verification results.
- For large databases or PITR requirements, evaluate **pg_basebackup**, WAL archiving, and PostgreSQL/infrastructure provider workflows.

For strongest consistency, place Nexus in a maintenance window, stop the application, take the PostgreSQL backup and snapshot/copy the blob stores and filesystem data, and then start Nexus again. If using online backups, understand the consistency guarantees of your database and storage snapshots and record the recovery point of each component.

### 7.4. Back up blob stores and filesystem

For File blob stores, back up the blob directory; a common location is:

~~~text
$data-dir/blobs/
~~~

For S3 or cloud storage, use provider-supported backup/replication tools. If using S3 replication, enable versioning on both source and destination buckets as required by Sonatype.

When backing up the entire data directory and blob stores separately, exclude **$data-dir/blobs** from the data directory backup to avoid duplicating large binary data. At the same time, preserve:

~~~text
$data-dir/keystores/node/
~~~

When restoring or migrating an instance to another host, place the Node ID back into its exact path before Nexus starts.

Back up the application directory and configuration files needed to recreate the exact version, Java/runtime, plugins, certificates, and startup arguments. Secrets must be protected separately with restricted access.

### 7.5. H2 case

If the lab uses H2 instead of PostgreSQL:

- Sonatype recommends offline backup of **$data-dir/db** while Nexus is stopped.
- You can use the **Admin - Backup H2 Database** task; write access is temporarily suspended while the task runs, so schedule it during off-peak hours.
- Back up blob stores aligned with the same database backup timestamp.
- Preserve the Node ID and necessary filesystem data.
- During offline restore, restore all database files from the exact same checkpoint; never mix individual files from different backups.
- Restore the matching blob store before starting Nexus.

## 8. Step 6 — Create a Backup Manifest and Verify the Backup

A backup job reporting Success does not prove it can be restored. Create a manifest for each backup to identify components sharing the same recovery point.

Sample manifest:

~~~text
Backup ID: nexus-lab-2026-11-30T0200Z
Nexus version: <version>
Database type: PostgreSQL
Database recovery point: <timestamp>
Blob store snapshot: <snapshot-id-or-timestamp>
Filesystem backup: <backup-id-or-timestamp>
Node ID included: yes/no
Configuration backup: <backup-id>
Encryption: <method/key-reference>
RPO target: 24h
RTO target: 4h
Backup validation: pass/fail
Restore test date: <date>
Owner: <team-or-person>
~~~

Checks:

1. Database backup exists, has a reasonable size, and is readable by the corresponding verification tool.
2. Blob store snapshot/backup exists for every inventoried blob store.
3. Filesystem backup contains required configurations and Node ID.
4. Database and blob store timestamps align with the planned recovery point.
5. Backups are encrypted and key access/recovery is verified.
6. Backups are copied to an independent storage location with access controls.
7. Manifest, backup file checksums, and job logs are stored alongside the backup set.

Example generating SHA-256 for the dump file:

~~~bash
sha256sum nexus-db-YYYYMMDD.dump
~~~

Record the hash in the manifest or checksum file. Hashes detect corruption during storage or transfer; they do not replace restore testing.

## 9. Step 7 — Practice Restore in an Isolated Environment

The goal is to prove the backup can recreate a working Nexus instance with accurate repositories and artifacts. Use a separate restore target isolated from production load balancers, DNS, and CI.

### 9.1. Prepare the restore target

- Install the exact Nexus version compatible with the backup and supported upgrade path.
- Provision a compatible PostgreSQL instance if the backup uses PostgreSQL.
- Provision storage capacity for blob stores and filesystem.
- Prepare credentials, certificates, plugins, and required settings.
- Block production traffic and prevent CI/CD from auto-publishing to the restore target.
- Record the start time to measure RTO.

### 9.2. Restore a PostgreSQL-backed deployment

Following your chosen backup procedure, perform at a high level:

1. Stop Nexus on the restore target.
2. Restore the PostgreSQL database from the selected backup or recovery point.
3. Restore blob storage matching the same recovery point.
4. Restore necessary filesystem data, application/configuration, and Node ID.
5. Verify ownership, permissions, mounts, and storage/database credentials.
6. Start Nexus on the isolated network.
7. Inspect startup logs and database/blob store health.
8. Verify repositories, components, assets, and access permissions.

For File blob stores, restore the exact blob directories. For S3/object storage, point configuration to the restored bucket/prefix and verify credentials and versioning/replication state. Do not mix a blob store from a different recovery point with the database without assessing consistency.

### 9.3. Restore an H2-backed deployment

If using an H2 backup:

1. Stop Nexus.
2. Identify the H2 backup bundle and matching timestamp.
3. Restore all database files from the exact same timestamp into **$data-dir/db**.
4. Restore the blob store backed up at the same point in time.
5. Restore the Node ID into **$data-dir/keystores/node/**.
6. Verify permissions and configuration.
7. Start Nexus and inspect logs.

Never restore individual H2 files from different timestamps. If database and blob store timestamps diverge, evaluate an appropriate reconciliation procedure before opening the service.

### 9.4. Handle database and blob store desynchronization

If a restore shows blobs present without database records, or database references pointing to blobs missing from the blob store, halt traffic exposure and plan remediation.

Starting with Nexus Repository 3.84.0, UI task names include:

| Previous name | Name from 3.84.0 |
|---|---|
| Verify and Repair Data Consistency | Repair - Data Repair Plan |
| Execute Plan Data Repair | Repair - Execute Data Repair Plan |

Data Repair Plan generates a plan of reconciliation actions for review. Inspect plan details via the API before executing. **Do not execute merely to view the plan.**

When execution is genuinely needed:

1. Preserve pre-repair backups and logs.
2. Identify the blob store, repository, and time range to reconcile.
3. Choose the appropriate authoritative source (blob store vs. repository).
4. Generate a Data Repair Plan and review proposed actions.
5. Inspect items that recreate database records, metadata, or report missing binaries.
6. Conduct review and obtain approval.
7. Enable Recovery Mode as recommended by Sonatype when executing the reconciliation plan.
8. Run Repair - Execute Data Repair Plan and collect results.
9. Re-verify components and actually download artifacts.

Data Repair cannot recreate lost binaries if no valid copy remains. For database failures or major discrepancies, follow Sonatype Support guidance. Do not treat repair tasks as routine maintenance.

## 10. Step 8 — Verify Artifacts and Measure RTO/RPO

After Nexus starts, validate layer by layer.

### 10.1. Verify service and repositories

- Call the Status API to confirm Nexus can serve requests.
- Inspect startup logs, database connections, and blob store initialization.
- Open the UI and confirm critical repositories are in the expected state.
- Check group memberships and proxy Remote Storage URLs.
- Verify users, roles, and service accounts retain proper permissions.

Status API returning 200 proves only partial health. Execute real requests using test consumer and publisher accounts.

### 10.2. Verify sample artifacts

Select at least one representative component from each type:

| Format | Operation | Evidence |
|---|---|---|
| Maven | Download POM and JAR via hosted/group | Accurate GAV, valid file, SHA-256 matches |
| npm | Install package via npm group | Accurate package metadata and tarball |
| Docker | Pull image by tag or digest | Manifest and digest match |
| Proxy | Download component via proxy | Cache hit or upstream fetch succeeds |

Example SHA-256 check for Maven:

~~~bash
sha256sum payment-api-2.4.0.jar
~~~

Compare the hash against a pre-backup baseline or authoritative release source. For Docker, record the digest; for npm, compare integrity/tarball against lockfiles. If no baseline exists, explicitly document the verification limitation.

### 10.3. Measure actual RPO and RTO

Record:

- Database and blob store backup timestamps.
- Simulated incident timestamp.
- Selected recovery point.
- Time Nexus became ready for reads.
- Time repository/client smoke tests passed.
- Time service was certified fit for traffic.

Calculate:

- **Actual RPO:** elapsed time from the latest recoverable data to the simulated incident time.
- **Actual RTO:** elapsed time from starting recovery until mandatory checks pass and traffic can open per procedure.

If actual RPO exceeds 24 hours or actual RTO exceeds 4 hours in the lab scenario, recommend changes to backup frequency, storage snapshot methods, network bandwidth, restore compute resources, or runbook automation.

## 11. Lab Troubleshooting Table

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cleanup preview selects releases to keep | Policy applied to wrong repository or overly broad criteria | Remove policy from release repository, tighten criteria, and preview again |
| Component soft-deleted but disk usage unchanged | Blobs not yet compacted | Check cleanup unused asset blobs and Compact Blob Store |
| Compact task does not run | Missing permissions, task not configured for blob store, or storage error | Check task logs, permissions, and blob store state |
| Proxy cache pruned too aggressively | Component Usage threshold too short or infrequently fetched build dependency | Extend retention, add exceptions, or host critical components internally |
| Database backup succeeds but artifact download fails | Blob store from different recovery point or missing backup | Check manifest, snapshot timestamps, and storage restore |
| Nexus starts but components are missing | Database and blob store out of sync or missing metadata | Inspect logs and generate a Data Repair Plan |
| Restore reports blob store inaccessible | Wrong mount, bucket, credentials, or permissions | Check storage endpoint, secrets, ownership, and blob store config |
| Node ID metrics incorrect after restore | Missing or misplaced Node ID files | Restore **$data-dir/keystores/node/** to exact path before startup |
| RTO exceeds target | Large blob store, slow restore, under-provisioned host, or incomplete runbook | Measure DB, storage, startup, and validation phases separately; optimize bottlenecks |
| Backup cannot be decrypted or read | Missing key, checksum failure, or incomplete backup | Check secret/key escrow, backup manifest, and periodic restore tests |

## 12. Deliverables and Evaluation Criteria

Complete the lab report with the following items:

### A. Retention policy

- [ ] Inventory lists owner, consumer, blob store, and criticality.
- [ ] Retention matrix covers SNAPSHOTs, proxy caches, and releases.
- [ ] Created policy **maven-snapshots-30d**.
- [ ] Created policy **maven-proxy-unused-120d**.
- [ ] Policies assigned to the proper repositories.
- [ ] Preview reports saved and selected components reviewed.
- [ ] Production releases protected against unintended cleanup.
- [ ] Soft delete distinguished from hard delete/compaction.

### B. Backup and restore

- [ ] Target RPO/RTO defined.
- [ ] Database backend and backup method documented.
- [ ] All blob stores included in backup plan.
- [ ] Filesystem data and Node ID protected.
- [ ] Database and blob store backups share aligned recovery points.
- [ ] Backup manifest includes checksums and status of each component.
- [ ] Restored into an isolated environment.
- [ ] Verified Maven/npm/Docker artifacts for formats in use.
- [ ] Actual RPO/RTO measured.
- [ ] List of gaps, owners, and next actions recorded.

### C. Acceptance results template

| Metric | Lab result | Pass/Fail |
|---|---|---|
| Target RPO | 24 hours | — |
| Actual RPO | [fill in] | [fill in] |
| Target RTO | 4 hours | — |
| Actual RTO | [fill in] | [fill in] |
| Cleanup preview reviewed | [fill in] | [fill in] |
| Database restore | [fill in] | [fill in] |
| Blob store restore | [fill in] | [fill in] |
| Artifact checksum/digest | [fill in] | [fill in] |
| Client smoke tests | [fill in] | [fill in] |
| Open issues | [fill in] | [fill in] |

The lab passes when cleanup policies target only approved artifact groups, the backup set restores both database and blob stores, critical artifacts can be downloaded, and actual RPO/RTO are measured with evidence. A backup job reporting Success without ever being restore-tested is insufficient to declare a recovery plan ready.

## References

- [Sonatype: Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — creating/assigning policies, format-specific criteria, preview, soft delete, and blob store compaction.
- [Sonatype: Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — blob stores, Node ID, application/data directories, and database backups.
- [Sonatype: Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html) — backup/restore approaches by database and storage backend.
- [Sonatype: Backup and Restore a PostgreSQL-Backed Deployment](https://help.sonatype.com/en/back-up-and-restore-postgresql-backed-deployments.html) — coordinating PostgreSQL, blob stores, filesystem, and recovery points.
- [Sonatype: Backup and Restore H2 Database](https://help.sonatype.com/en/configure-and-run-the-backup-task.html) — offline backup, Backup H2 Database task, and restore.
- [Sonatype: Tasks](https://help.sonatype.com/en/tasks.html) — cleanup, blob store compaction, and maintenance tasks.
- [Sonatype: Data Repair Tasks](https://help.sonatype.com/en/verify-and-repair-data-consistency-tasks.html) — generating plans and executing reconciliation when database and blob stores are out of sync.
- [Sonatype: Backup/Same-Site Restore](https://help.sonatype.com/en/backup-same-site-restore.html) — RPO/RTO and recovery drill requirements.
