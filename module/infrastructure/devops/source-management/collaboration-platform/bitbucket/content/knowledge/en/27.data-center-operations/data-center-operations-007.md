# Scheduling Consistent Backups and Rehearsing Incident Recovery

Bitbucket Data Center stores Git source code on the filesystem, while many other critical states reside in the database: pull requests, comments, users, groups, permissions, and metadata. If you copy only repository directories or dump only the database, the organization may recover partial data yet end up with mismatched state: PRs shown as merged whose commits are absent on disk, repositories existing in the database without Git directories, or secrets failing decryption because encryption keys were lost.

A sound backup plan must keep the **database and filesystem at the same logical point in time**, while covering **shared home**, **each Mesh node's home if using Mesh**, critical encryption keys/configuration, and auxiliary data managed by plugins or infrastructure outside Bitbucket. Beyond backing up, operations must prove restorability in an isolated environment, verify repositories/PRs, measure recovery duration, and rehearse failover steps before a real incident strikes.

This lesson belongs to the **Data Center Operations** chapter of the **COLLABORATION_BITBUCKET** module. Content applies to self-managed Bitbucket Data Center, where teams manage Git repositories, branches, pull requests, code reviews, merge checks, Pipelines, webhooks, runners, and group permissions. The focus is consistent backup scheduling, controlled recovery, and disaster recovery (DR) drills.

> **Rule to remember:** A Bitbucket backup is a backup of **full application state**, not merely a copy of Git repositories. Filesystem and database snapshots must be coordinated; if using Mesh, include every Mesh home. A backup is trustworthy only once restored and verified against real checks.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish backup, restore, disaster recovery, high availability, and failover.
2. Define **RPO, RTO, and RCO** for the Bitbucket service.
3. Enumerate required backup sources: shared home, database, Mesh homes, and essential configs/keys.
4. Explain why the database and home directory must be captured at the same logical point in time.
5. Distinguish **Zero Downtime Backup**, **DIY Backup**, and full-cluster offline snapshots.
6. Understand when to use block-level snapshots, database snapshots, dump/restore, and point-in-time recovery (PITR).
7. Distinguish using `rsync` inside an application-locked DIY Backup from running `rsync` against a live filesystem for DR replication.
8. Schedule backups aligned with RPO, retention, offsite copies, and backup security policies.
9. Protect encryption keys, secured configuration, credentials, and backup artifacts.
10. Restore Bitbucket in a safe order and verify repositories, PRs, users, permissions, and Git operations.
11. Understand what Integrity Checker can and cannot do.
12. Design cold standby, replication, and failover/failback procedures.
13. Organize backup/restore and DR drills in an isolated environment without writing to production.
14. Document evidence, measured recovery times, data loss, and follow-up improvement actions after drills.

## 2. Backup, Restore, High Availability, and Disaster Recovery

### 2.1. Backup

A **backup** is a point-in-time copy of data and configuration stored where it remains accessible if the primary system fails, data is accidentally deleted, corrupted, or encrypted by ransomware.

Backups serve to:

- Recover data after hardware, storage, database, or administrative errors.
- Recover from failed application updates, upgrades, or configuration changes.
- Provide a safe fallback prior to major changes.
- Recover when neither primary nor standby remains in a trustworthy state.

### 2.2. Restore

A **restore** is the process of bringing backups back into a runnable Bitbucket environment. A restore spans multiple parts: database, shared home, Mesh homes, configuration, encryption keys, certificates, and related integrations.

A restore succeeds only when users can log in, browse projects/repositories, clone/push per permissions, view PRs/comments, and use critical service features.

### 2.3. High Availability (HA)

**High availability** focuses on minimizing service disruption, usually via multiple Bitbucket nodes in the same environment, load balancers, shared storage, database HA, and automated restarts/failover.

HA handles certain node or component failures, but does not replace backups. If someone deletes a repository or ransomware encrypts shared storage and synchronous replicas, HA may replicate that destructive change too.

### 2.4. Disaster Recovery (DR)

**Disaster recovery** focuses on restoring service at an alternate location when the primary data center becomes unavailable. DR typically includes standby infrastructure in another geographic region, database replicas, replicated shared home, and traffic cutover procedures.

### 2.5. Failover and Failback

- **Failover:** shifting service from primary to standby when primary can no longer serve.
- **Failback:** returning service to primary or transitioning to a new steady-state architecture after incident resolution.

Failover alters write authority across the database, filesystems, and nodes; it is never merely a DNS change. Failback requires synchronizing data created while standby operated and planning a clean cutover window.

~~~mermaid
flowchart LR
    A["Primary Bitbucket"] --> B["Backup / replication"]
    B --> C["Offsite backup or standby"]
    A --> D["Failure / disaster"]
    D --> E["Restore or failover"]
    C --> E
    E --> F["Validate Git, PR, users, permissions"]
    F --> G["Resume service"]
    G --> H["Failback or keep standby as primary"]
~~~

## 3. Setting RPO, RTO, and RCO Before Choosing a Schedule

Atlassian uses three objectives to frame DR requirements:

| Objective | Full Name | Question to Answer |
| --- | --- | --- |
| **RPO** | Recovery Point Objective | How much data/change window can we afford to lose at most? |
| **RTO** | Recovery Time Objective | After an incident, how quickly must the service resume? |
| **RCO** | Recovery Cost Objective | How much cost is the organization willing to accept for the recovery approach? |

### 3.1. RPO Example

If RPO is 1 hour, the organization targets losing no more than roughly one hour of changes upon recovering from backup/replica. This drives:

- Backup creation frequency.
- Database replication frequency.
- Shared home snapshot frequency.
- Skew between database and filesystem snapshots.
- Time to detect failed backups.

RPO is not simply the backup cron interval. If one component fails or goes uncaptured, effective RPO grows longer.

### 3.2. RTO Example

If RTO is 4 hours, the workflow must sum:

~~~text
Detect and confirm incident
  + decide restore/failover
  + grant access to backups
  + restore database and filesystem
  + configure Bitbucket/standby
  + start application and run integrity checks
  + test Git/PRs/permissions
  + cut over traffic and notify users
  = total time to service restoration
~~~

Never measure database restore time alone and claim RTO is met. Measure end-to-end from incident declaration until users complete critical workflows.

### 3.3. RCO and Trade-Offs

Lower RPO typically demands more frequent backups/replication, faster storage, and warmer standbys. Shorter RTO typically demands automation, runbooks, standby infrastructure, and trained on-call staff.

No single backup schedule fits every organization. Align RPO/RTO/RCO across service owners, security, database/storage teams, and Bitbucket users.

### 3.4. Drill Target Example

| Item | Illustrative Target | Notes |
| --- | --- | --- |
| Primary RPO | ≤ 1 hour | Illustrative value; requires organizational approval |
| Service RTO | ≤ 4 hours | Includes validation and traffic cutover |
| Full-state backup | At least daily | Matches Atlassian's minimum daily recommendation |
| Retention | 30 days | Atlassian recommends retaining at least one month |
| Offsite copy | Yes | Placed in an independent failure domain |
| Restore rehearsal | Monthly or per policy | Measures RTO and verifies data |

RPO/RTO values in the table are **hypothetical exercise assumptions**, not Atlassian default SLAs.

## 4. Components Comprising Bitbucket State

Atlassian identifies three foundational data sources that must be backed up consistently:

1. **Bitbucket home/shared home** on the filesystem.
2. **The database** used by Bitbucket.
3. **Each Mesh node's home directory**, if Bitbucket Mesh manages repositories.

Additionally, retain encryption keys and secured configuration files; plugins may store data elsewhere and require separate vendor-guided backups.

| Component | Contents | Why Backup Is Required |
| --- | --- | --- |
| Shared home | Git repository data, logs, installed plugins, and related app data | Missing it can lose repositories or app configuration |
| Database | PRs, comments, users, groups, permissions, and metadata | Missing it loses collaboration state and access control |
| Each Mesh node home | Repository data and Mesh logs | Mesh repositories must recover synchronously |
| Encryption keys/config | Encryption keys and secured configuration | Losing keys can prevent decrypting secrets |
| Plugin/external data stores | Plugin or integration data outside shared home/database | Requires backup per plugin/vendor instructions |
| Search index | OpenSearch indexes | Rebuildable from database and repository data; search impacted during rebuild |
| External infra/config | TLS, proxy, DNS, DB connection, SSH config | Required to rebuild nodes and restore connectivity |

### 4.1. Shared Home

Shared home is shared across Bitbucket application nodes in a cluster. It holds critical persistent data, including repository data and numerous application files.

Exact paths depend on instance configuration; never assume every environment uses the same path. The backup inventory must document:

- Shared home path and filesystem/volume.
- Storage type, mount options, and snapshot capabilities.
- Owner/group and permissions.
- Vendor-specific snapshot/restore mechanics.
- Size, growth rate, and copy duration.

### 4.2. Database

The database holds collaboration and governance state such as:

- Pull requests and merge state.
- Comments, tasks, and activity metadata.
- Users, groups, and permissions.
- Repository/project metadata.
- Related application data.

Database snapshots must align with the backed-up filesystem state. A database copy even a few minutes newer than the repository snapshot may contain a merged PR whose merge commit is absent from the filesystem snapshot.

### 4.3. Mesh Home Directories

If Bitbucket uses Mesh, every Mesh node has its own home directory holding repository data and logs. Backups or DR replication must cover **each Mesh node home** matching the deployed architecture.

Do not back up only Bitbucket shared home and assume Mesh repository data is protected. Maintain an inventory with each node's ID, host, volume, standby mapping, and snapshot schedule.

### 4.4. Encryption Keys and Secured Configuration

Atlassian requires safeguarding the following paths in shared home:

~~~text
$BITBUCKET_HOME/shared/keys
$BITBUCKET_HOME/shared/secured
$BITBUCKET_HOME/shared/secrets-config.yaml
~~~

- **`shared/keys`:** contains encryption keys.
- **`shared/secured`:** contains additional secured configuration data.
- **`shared/secrets-config.yaml`:** contains configuration related to encrypted secrets.

Losing these files can leave Bitbucket unable to access encrypted secrets and unable to operate properly. Backups of these files require strict access controls, encrypted storage, and documented key recovery procedures.

### 4.5. OpenSearch / Search Indexes

If remote OpenSearch is used, search indexes can be rebuilt from the database and repository contents. Atlassian notes that including indexes in core backups is not strictly mandatory.

However:

- When indexes are lost or stale, search functionality degrades.
- Rebuilding can take significant time on large instances.
- Core Bitbucket functions remain operational when the search server is offline, though search results remain incomplete/stale until rebuilding finishes.

Classify search indexes as **rebuildable data**, while factoring rebuild duration into RTO and user communications.

### 4.6. Plugins and External Data

Shared home may hold installed plugins and plugin data, yet some plugins store data in separate databases, object storage, filesystems, or external services.

Maintain a plugin inventory:

- Plugin name/version/owner.
- Where persistent data lives.
- How to export/back up/restore.
- Associated credentials/API tokens.
- Compatibility with the restored Bitbucket version.

Atlassian notes that files added by plugins outside core data sources may require separate replication; contact plugin vendors for guidance.

### 4.7. Infrastructure Configuration to Store Separately

Application data backups do not replace infrastructure inventories. Store in a protected configuration repository:

- **`bitbucket.properties`** and required instance configurations.
- Database connection details (never write plaintext passwords into runbooks).
- TLS certificates and certificate chains.
- Reverse proxy/load balancer configuration.
- DNS records and base URL/context path.
- SSH server keys/configuration.
- License details and license re-issuance instructions.
- Service definitions, systemd/Windows service settings.
- Network/security rules and firewall routes.

While some mirrors or nodes can be rebuilt from primary, critical files like SSL certificates, `server.xml` on older versions, SSH server keys, and `bitbucket.properties` must still be preserved per applicable upgrade/backup guides.

## 5. Why Must the Database and Filesystem Be Backed Up Consistently?

Bitbucket continuously updates both the database and repository filesystems. Merging a PR updates Git refs on disk and PR state in the database. If the two sources are captured apart, backups reflect two different points in time.

### 5.1. Inconsistency Example

~~~text
10:00:00  Database snapshot
10:00:30  PR #42 is merged
10:01:00  Filesystem snapshot

Database backup:
  PR #42 = OPEN

Filesystem backup:
  main already contains the merge commit
~~~

Upon restore, Bitbucket sees mismatched database and repository states. Integrity Checker can detect and reconcile some inconsistencies, yet cannot restore data that was never backed up.

### 5.2. Logical Point-in-Time Snapshots

The goal is ensuring the database and filesystem reflect the exact same application state. Achieve this via:

- Atomic block-level snapshots coordinated with database snapshots.
- Database Point-in-Time Recovery to the exact timestamp of the filesystem snapshot.
- Short-term Bitbucket locking, draining/latching connections, then backing up DB and filesystem while writes are paused.
- Stopping all Bitbucket nodes before taking snapshots per supported procedures.

### 5.3. Window Between Two Snapshots

Even when two snapshots differ by only seconds, PRs/commits can mutate within that gap. Tightening the gap or using PITR to the exact timestamp reduces mismatch risk.

### 5.4. Do Not Equate "File Copy Finished" with "Consistent Backup"

A copy command exiting cleanly proves only that bytes moved. It does not prove:

- Database and filesystem represent the same point in time.
- Repository objects are intact.
- Mesh replicas are synchronized.
- Encryption keys remain usable.
- Backups are safe from simultaneous encryption/deletion with primary.
- The backup can restore into a working Bitbucket instance.

## 6. Choosing the Right Backup Strategy

Atlassian documents two primary strategies for Bitbucket Data Center: **Zero Downtime Backup** and **DIY Backup**. Alternatively, stop the entire cluster and snapshot shared home and database.

| Strategy | Mechanism | Downtime | Key Prerequisites | Best Fit When |
| --- | --- | --- | --- | --- |
| **Zero Downtime Backup** | Atomic block-level filesystem snapshots + point-in-time database snapshot/PITR | No application lock needed during backup | Atomic snapshot-capable filesystem and compatible DB snapshot/PITR | Large instances needing frequent backups without disruption |
| **DIY Backup** | Initial prep copy, brief Bitbucket lock, drain/latch connections, DB dump and consistent filesystem copy | Low; locked only during final consistent copy | Vendor-specific DB/filesystem scripts and tools | Desire customized workflows and can tolerate brief maintenance locks |
| **Stop-and-snapshot** | Stop all Bitbucket nodes, snapshot shared home and database | Higher, depends on stop duration | Maintenance window and verified snapshot/restore | Pre-upgrade or major-change backups |

Bitbucket Data Center 4.8+ supports Zero Downtime Backup and DIY Backup per Atlassian documentation; exact requirements vary by version and infrastructure.

## 7. Zero Downtime Backup

### 7.1. Prerequisites

Zero Downtime Backup requires:

1. Shared home on a filesystem volume supporting **atomic block-level snapshots**.
2. A database capable of atomic snapshots or restoring snapshots to the exact timestamp of the filesystem snapshot.
3. Vendor-specific scripts/tools to create and restore snapshots.

Examples of filesystem technologies supporting block-level snapshots:

- Amazon EBS snapshots.
- LVM.
- NetApp snapshots.
- XFS.
- ZFS.

Snapshot support depends on how volumes/filesystems are deployed; never assume every NFS/NAS appliance provides suitable atomic snapshots.

### 7.2. Database Snapshot or PITR

Two common approaches:

- **Database dump/snapshot:** take the database backup near-simultaneously with the filesystem snapshot.
- **Point-in-time recovery:** enable the database vendor's PITR capability so restores roll the database to the exact timestamp of the filesystem snapshot.

PITR reduces database dump work per backup cycle, but requires tested restore workflows and intact WAL/binlog/archive logs per vendor rules.

### 7.3. Conceptual Sequence

~~~mermaid
sequenceDiagram
    participant S as Backup scheduler
    participant F as Shared home filesystem
    participant D as Database
    participant M as Mesh nodes
    participant O as Offsite backup
    S->>F: Create atomic block snapshot
    S->>D: Snapshot or record PITR point
    S->>M: Snapshot each Mesh home
    S->>O: Transfer immutable backup set
    O-->>S: Verify manifest and completion
~~~

In practice, exact sequencing must synchronize DB/filesystem timestamps for your specific stack. Never treat this conceptual diagram as a production script.

### 7.4. Note on `rsync`

**Never use `rsync` to replicate a shared home continuously written by Bitbucket** for DR. Repositories can mutate mid-copy, leaving Git data on standby inconsistent. Atlassian recommends filesystem replication based on atomic snapshots.

Zero Downtime Backup also never uses `BACKUP_HOME_TYPE=rsync` as an atomic snapshot; Atlassian documentation explicitly states this is not a valid option for ZDB.

## 8. DIY Backup

### 8.1. Objective

DIY Backup lets organizations script workflows using vendor database/filesystem tools, minimizing downtime while still producing a consistent backup.

### 8.2. How It Works

A typical workflow:

1. **Prepare:** while Bitbucket runs, perform an initial/incremental backup to minimize data copied inside the maintenance window.
2. **Lock:** place Bitbucket into backup/maintenance lock mode.
3. **Drain/latch:** wait for database and filesystem connections to drain/latch, preventing new writes.
4. **Consistent backup:** dump the database and copy the filesystem while Bitbucket is locked.
5. **Mesh:** if using Mesh, back up each Mesh node per design.
6. **Unlock:** notify Bitbucket that backup finished and resume service.
7. **Archive/verify:** package, checksum, upload offsite, and verify results.

### 8.3. Example Tools

Atlassian illustrates tools such as:

| Component | Example Tools |
| --- | --- |
| PostgreSQL | `pg_dump`, `pg_restore` |
| Microsoft SQL Server | `sqlcmd` and corresponding backup tools |
| Filesystem | LVM/SAN snapshots or `rsync` during the locked Bitbucket phase |
| Archive | `tar` or format dictated by backup platform |
| REST coordination | Bitbucket REST API per DIY Backup instructions |

These tools are examples only. Use versions supported by your database/filesystem vendors and verify against your exact Bitbucket version.

### 8.4. `rsync` in DIY Backup Differs from `rsync` Replication

Two cases must be distinguished:

| Scenario | Use `rsync`? | Rationale |
| --- | --- | --- |
| Copy shared home while Bitbucket continues writing | No | Repositories can mutate mid-copy |
| Initial copy before lock, then final copy once app is locked/drained | Possible, within DIY workflow | Final copy is consistent while Bitbucket stops writing |
| Replicate live shared home to DR standby via periodic `rsync` | No | Does not guarantee atomic repository snapshots |
| Snapshot volume using atomic technology | Yes | Entire filesystem captured at one logical point |

DIY Backup uses `rsync` only because Bitbucket is locked and drained/latched before the final copy. Never extrapolate that detail to assume `rsync` is safe for live DR replication.

### 8.5. Referencing Atlassian Scripts

Atlassian provides the sample repository `atlassian-bitbucket-diy-backup`. It is a **starting point**, not a turnkey DR solution for every infrastructure.

~~~text
https://bitbucket.org/atlassianlabs/atlassian-bitbucket-diy-backup
~~~

Before using:

- Read the README and example variables files.
- Verify script compatibility with your Bitbucket/database versions.
- Implement custom snapshot/restore logic where vendor examples are absent.
- Never leave sample credentials from docs in place.
- Check file permissions and secret management.
- Run restore tests in a sandbox first.

## 9. Full-Cluster Offline Backups

With Bitbucket Data Center, you can stop all application nodes and snapshot shared home and the database.

Conceptual workflow:

1. Announce a maintenance window and block traffic at the load balancer.
2. Stop all Bitbucket application nodes.
3. If using Mesh, stop/quiesce Mesh nodes safely per corresponding runbooks.
4. Snapshot the shared home filesystem.
5. Snapshot the database or take a consistent dump.
6. Back up each Mesh home.
7. Back up encryption keys, secured configuration, and external configurations.
8. Generate manifests/checksums and copy offsite.
9. Verify backup completion before restarting the service.

This is straightforward for consistency, though downtime can be lengthy depending on data volume and snapshot/dump speed.

## 10. Scheduling Backups by RPO

### 10.1. Atlassian Minimum Recommendations

Atlassian's *Data Recovery and Backups* documentation recommends:

- Back up **at least daily**.
- Retain backups for **at least one month**.
- Store backups in an **offsite location**.
- Restore backups into staging regularly to prove the backup strategy works.
- If the strategy incurs downtime, schedule it off-peak to minimize user impact.

This is a baseline starting point. Organizations with sub-day RPOs require more frequent backup/replication schedules.

### 10.2. Sample Schedule by Target

| Task | Illustrative Schedule | Objective |
| --- | --- | --- |
| Zero Downtime Backup set | Hourly | Supports 1-hour RPO |
| Independent full backup | Daily | Clean, easily verifiable recovery points |
| Offsite immutable copy | After each successful backup | Protects against primary loss/ransomware |
| Manifest/checksum verification | After each backup | Detects missing files or transfer corruption |
| Restore to staging | Monthly | Measures RTO and validates data |
| DR failover exercise | Quarterly | Validates standby, DNS/proxy, and on-call readiness |
| Retention/restore catalog audit | Monthly | Ensures required recovery points remain intact |

The schedule above illustrates a service with moderate RPO/RTO needs; adjust to match approved targets.

### 10.3. RPO-Driven Scheduling

If target RPO is 4 hours, schedule backup intervals shorter than 4 hours to leave buffer for a failed run. Running hourly yields more recovery points, provided backup lag is measured and all components complete together.

Never rely on the cron schedule alone to claim RPO compliance. Track:

- Last successful backup timestamp.
- Database snapshot/PITR marker.
- Shared home snapshot ID/time.
- Mesh snapshot time for each node.
- Offsite copy completion time.
- Checksum/manifest status.
- Backup restore test results.

### 10.4. Sample Operational Timeline

~~~text
01:00  Backup job starts
01:05  DB snapshot / PITR marker recorded
01:06  Shared home atomic snapshot completed
01:07  Mesh node A snapshot completed
01:08  Mesh node B snapshot completed
01:15  Backup manifest generated
01:25  Offsite transfer completed
01:30  Checksums verified
01:35  Backup catalog marked SUCCESS
~~~

Timings above are illustrative. If any single component fails, the backup set must not be marked `SUCCESS` even if other components succeeded.

## 11. Retention, Offsite Storage, and Backup Protection

### 11.1. Retention

A retention policy may include:

- Daily recovery points for 30 days.
- Weekly recovery points for longer periods per policy.
- Monthly/quarterly recovery points if required for audits.
- Legal hold when data preservation is mandated.

Never prune backups solely by age; confirm a newer verified recovery point exists before deleting older sets.

### 11.2. Offsite

Backups kept on the same storage, account, or site as primary can be lost simultaneously during:

- Storage or controller failures.
- Fires, floods, power loss, or data center disasters.
- Ransomware compromising backup credentials.
- Cloud/storage account hijacking.
- Accidental administrative deletion of volumes/snapshots.

Store offsite copies in an independent failure domain and verify access remains intact even if primary identity/networking disappears.

### 11.3. Immutable Backups

Where backup platforms support object lock/immutability or retention locks:

- Use a dedicated backup account separate from Bitbucket admin accounts.
- Restrict delete/overwrite permissions on backups.
- Enable immutable retention per policy.
- Encrypt data in transit and at rest.
- Maintain audit logs for create/delete/restore operations.
- Verify how encryption keys are recovered if primary key management is lost.

### 11.4. Separation of Duties

Never let a single account hold both Bitbucket administration rights and permission to delete all offsite backups. Separate roles:

| Role | Responsibilities |
| --- | --- |
| Bitbucket Admin | Confirms application health and coordinates backups |
| Database Admin | DB snapshots/dumps, PITR, and database restores |
| Storage Admin | Snapshots for shared home and Mesh volumes |
| Backup Admin | Catalog, retention, offsite, immutability, and restore access |
| DR Incident Lead | Declares DR, coordinates failover/failback |
| Application Owner | Signs off on validation results and notifies users |

### 11.5. Pre-Success Backup Verification

- Complete database backup or PITR marker present.
- Shared home snapshot present.
- All Mesh home snapshots present if using Mesh.
- Encryption keys and secured configuration present.
- Required plugin/external data backups present.
- Manifest records version, timestamps, snapshot IDs, checksums, and restore instructions.
- Offsite copy completed.
- Backup protected against accidental overwrite by subsequent jobs.

## 12. Manifest and Inventory per Backup Set

Each recovery point should carry an easily queryable manifest:

~~~yaml
backup_id: bb-prod-2026-12-15T010000Z
bitbucket_version: "11.0.x"
strategy: zero-downtime
created_at_utc: "2026-12-15T01:00:00Z"
database:
  engine: postgresql
  snapshot_id: db-snapshot-id
  point_in_time: "2026-12-15T01:06:00Z"
shared_home:
  snapshot_id: shared-home-snapshot-id
  snapshot_time: "2026-12-15T01:06:00Z"
mesh:
  - node: mesh-a
    snapshot_id: mesh-a-snapshot-id
  - node: mesh-b
    snapshot_id: mesh-b-snapshot-id
secrets:
  keys_included: true
  secured_config_included: true
offsite:
  copy_verified: true
checksums_verified: true
status: SUCCESS
~~~

IDs and timestamps in this example are synthetic. Real manifests must never contain passwords, private keys, database secrets, or tokens.

Manifests answer:

- Which backup belongs to which Bitbucket version?
- Do database and filesystem snapshots share aligned timestamps?
- Which Mesh nodes were backed up?
- Are encryption keys/configs included?
- Has the backup transferred offsite and passed verification?
- Who executed the job and who verified it?

## 13. Pre-Backup, During-Backup, and Post-Backup Workflow

### 13.1. Pre-Flight Checklist

1. Confirm Bitbucket cluster is healthy with no open database incidents.
2. Confirm shared home has sufficient free space and healthy filesystem status.
3. Confirm Mesh nodes are healthy without abnormal repository replication errors.
4. Check database replication/backup status.
5. Check the last backup run and any unresolved alerts.
6. Confirm backup targets and offsite credentials are ready.
7. Confirm snapshot/backup tool compatibility.
8. Record Bitbucket version, database engine, and backup script version.
9. Check retention and destination capacity.
10. For DIY Backup, verify lock/drain/unlock paths can complete cleanly.

### 13.2. During Backup

- Monitor Bitbucket lock/maintenance state if the strategy locks the app.
- Monitor DB snapshot/dump progress.
- Monitor filesystem snapshots/copies.
- Monitor each Mesh node backup independently.
- Never mark success if any single component fails.
- Record actual completion timestamps, not just scheduler start times.

### 13.3. Post-Backup

1. Confirm Bitbucket unlocked and serving requests normally.
2. Verify database dumps/snapshots are readable/restorable.
3. Verify snapshot IDs and filesystem mounts.
4. Generate checksums and manifest.
5. Copy offsite and verify immutability policies.
6. Alert immediately if any component is missing.
7. Update the backup catalog.

## 14. General Restore Workflow

Restores must occur in a prepared environment with approved access. Never overwrite a running primary just to test a backup.

### 14.1. Preparing the Recovery Environment

- Match the exact Bitbucket version compatible with the backup.
- Provision application nodes, shared filesystem, database, and Mesh nodes.
- Configure networking/infrastructure prerequisites.
- Define base URL, proxy, DNS, and alternate endpoints.
- Stage encryption keys, secured config, and credentials per procedure.
- Isolate the environment from production during restore drills.

### 14.2. Stopping Services Before Restore

Atlassian instructs that Zero Downtime Backup restores must run with Bitbucket stopped; in a cluster, stop all nodes. Stop search services per corresponding procedures as well.

~~~text
1. Block traffic at the load balancer.
2. Stop all Bitbucket application nodes.
3. Stop/prepare Mesh nodes per the restore plan.
4. Confirm no processes remain writing to the database/shared home.
5. Begin restoring database and filesystems from the same recovery point.
~~~

Never start Bitbucket mid-restore while the database is restored yet shared home is still being replaced.

### 14.3. Restoring Database and Filesystems

1. Restore the database snapshot/dump or PITR to the exact timestamp.
2. Restore the shared home snapshot.
3. Restore each Mesh node's home if using Mesh.
4. Restore encryption keys, secured config, and secrets config.
5. Restore plugin/external stores per vendor instructions.
6. Verify file permissions, owner/group, mount points, and disk space.
7. Verify `bitbucket.properties` points to the restore environment's database, search server, and nodes.

### 14.4. Startup and Verification

1. Confirm all data stores are ready.
2. Start Bitbucket per runbook; in DR, start with one node first.
3. Monitor application logs.
4. Run integrity checks if needed.
5. Verify repository and PR states.
6. Reopen traffic only after application owner sign-off on validation.

## 15. Integrity Checker: Capabilities and Limits

### 15.1. Purpose

Bitbucket Data Center includes an **Integrity Checker** to scan for inconsistencies between the database and home directory, such as after restoring snapshots captured at slightly different times.

Integrity Checker can adjust certain states so database and filesystem align, for example:

- PR marked merged in the database while repository refs lack the merge commit.
- PR open in the database while filesystem state indicates it was merged.
- Database holds a repository record while the filesystem directory is missing.

### 15.2. Enabling Integrity Checks

Per Atlassian documentation, set the property in:

~~~text
$BITBUCKET_HOME/shared/bitbucket.properties
~~~

Property:

~~~properties
disaster.recovery=true
~~~

Then start Bitbucket. In a cluster, Integrity Checker runs on one node. It can run in the background while users log in and perform hosting operations.

Once restore and checks complete, turn it off again:

~~~properties
disaster.recovery=false
~~~

Do not leave the property set to `true` across routine restarts without deliberate checking intent.

### 15.3. Integrity Checker Does Not Replace Good Backups

Integrity Checker **does not**:

- Recover commits/PRs/comments lost after the recovery point.
- Detect every form of corruption inside the Git object database.
- Repair filesystem snapshots missing data outside its check scope.
- Replace Mesh replication/backups.
- Recreate lost encryption keys.

Atlassian states Integrity Checker detects mismatches between the database and home directory, not internal inconsistencies within a repository. If repository corruption is suspected, inspect separately with Git tooling such as `git fsck` and proper repository recovery procedures.

### 15.4. Reading Results

Integrity Checker may report states:

- Running, no inconsistencies detected yet.
- Running, inconsistencies detected.
- Complete, no inconsistencies detected.
- Complete, inconsistencies detected.

Inspect application logs for entries related to `DefaultIntegrityCheckReporter`. Reconciling PR states can generate activity/notifications; document all modifications made by Integrity Checker.

### 15.5. Data That Cannot Be Recreated

If backups run hourly, data created since the latest backup can lose up to one hour. If database and filesystem snapshots are one minute apart, PR updates inside that gap can be lost and Integrity Checker cannot recreate unbacked-up data.

Hence, best practice is capturing DB and filesystem as close together as possible or using database PITR to the exact filesystem snapshot timestamp.

## 16. Checking Git Repositories After Restore

Database–filesystem integrity does not guarantee every Git repository is completely healthy.

### 16.1. Checking the Repository Inventory

- Project/repository counts match inventory.
- Repository slugs/names and project keys are accurate.
- No repositories are unexpectedly empty or missing.
- Archived/visibility states remain accurate.
- LFS/object storage or external stores (if used) remain accessible.

### 16.2. Checking Git Refs

For test repositories, verify:

~~~bash
git ls-remote <repository-url>
git clone --mirror <repository-url> repo-validation.git
git -C repo-validation.git fsck --full
~~~

These commands are Git validation examples. Substitute sandbox/authorized repository URLs. For large instances, sample representative repositories and run deep checks by priority; avoid generating uncontrolled production load.

### 16.3. Checking PR and Collaboration State

- Open PRs retain source/destination refs.
- Merged PRs point to real merge commits.
- Comments, tasks, and activity are viewable.
- Reviewers/approvals and merge checks reflect expected states.
- Links to Jira/Confluence or application links point to environment-appropriate URLs.

### 16.4. Checking Permissions

- Users can log in.
- Global/project/repository permissions are intact.
- Branch permissions still protect `main` and `release/*`.
- SSH/HTTP access keys and tokens obey policy.
- Bot/service accounts retain proper scopes and expirations.

## 17. Post-Restore Service Testing

A smoke test should verify:

| Check | Expected Result |
| --- | --- |
| Open dashboard | HTTP/UI operational |
| Test user login | Succeeds |
| Open project and repository | Accurate permissions |
| Clone repository | Succeeds |
| Fetch branches/tags | Refs accurate |
| Push to sandbox feature branch | Succeeds per permissions |
| Push to protected `main` | Blocked per branch policy |
| Open PR | Metadata, comments, and diffs render |
| Review/comment on test PR | Activity persists cleanly |
| Merge test PR | Merge checks and permissions enforce properly |
| Test webhook | Endpoint receives events per policy |
| Pipeline/service integration | Runners/build agents connect properly |
| Search | Returns results once index is ready |
| Email/notifications | Mail server works in target environment |
| Audit log | Restore/validation events recorded |

Never reopen production traffic merely because the login page loads. Owners must validate critical development workflows.

## 18. Disaster Recovery Planning

### 18.1. Choosing a Standby Model

Atlassian describes cold standby for Bitbucket DR:

- A standby Bitbucket instance is installed, yet not routinely running.
- Standby shared file server and database remain active to receive replication.
- If using Mesh, a standby Mesh node is prepared for each primary Mesh node.
- During an incident, admins promote the database/filesystem, update configuration, and start standby.

Cold standby lowers cost relative to hot standby, yet requires manual steps at failover; RTO depends on fast, accurate execution.

### 18.2. DR Components

~~~mermaid
flowchart TD
    subgraph Primary["Primary site"]
      APP["Bitbucket cluster"]
      DB["Primary database"]
      SH["Shared home"]
      M1["Mesh node A"]
      M2["Mesh node B"]
      APP --> DB
      APP --> SH
      APP --> M1
      APP --> M2
    end
    subgraph Standby["Standby site - cold"]
      SAPP["Standby Bitbucket cluster"]
      SDB["Standby database"]
      SSH["Standby shared home"]
      SM1["Standby Mesh A"]
      SM2["Standby Mesh B"]
    end
    DB -->|"DB replication"| SDB
    SH -->|"Atomic snapshot replication"| SSH
    M1 -->|"Atomic snapshot replication"| SM1
    M2 -->|"Atomic snapshot replication"| SM2
    SAPP --> SDB
    SAPP --> SSH
    SAPP --> SM1
    SAPP --> SM2
~~~

### 18.3. Shared Home Replication

Standby shared home updates must be fast, reliable, and incremental. Replication technology must protect Git repository integrity.

Atlassian warns `rsync` fails live replication requirements for shared home because repositories can mutate mid-transfer, causing corruption. Suitable solutions use filesystems supporting atomic block-level snapshots, such as ZFS in Atlassian's worked example.

### 18.4. Database Replication

Database replicas must remain continuously updated to meet RPO. Use database-vendor-supported replication and monitor:

- Replication lag.
- Replica health.
- WAL/binlog/archive availability.
- Storage capacity.
- Ability to promote to a writable primary.
- Ability to recover to a specific timestamp.

### 18.5. Mesh Replication

If using Mesh, each node needs a corresponding standby and dedicated home directory replication. Per current DR guidance, standby Mesh nodes are not treated as auto-syncing hot multi-region Mesh replication; each Mesh home must be replicated via atomic filesystem snapshots and promoted on its counterpart node.

### 18.6. Search Server Replication

Search indexes are not primary source data; they can be left unreplicated or backed up less frequently. Upon standby startup, Bitbucket can rebuild indexes from the database and repository data.

If skipping search replication:

- Document that search will be incomplete during rebuild.
- Estimate index rebuild duration.
- Verify OpenSearch CPU/RAM/disk capacity.
- Do not mistake search unavailability for lost Git repositories.

### 18.7. Plugin Data and External Services

Atlassian's DR guide emphasizes that plugin data stored via mechanisms outside core sources must be handled separately. Contact plugin vendors to clarify:

- External databases/object storage.
- API credentials.
- Scheduled jobs.
- Webhook endpoints.
- License/server bindings.
- Restore/replication ordering.

## 19. Preparing Standby Before an Incident

### 19.1. Equivalent Setup

Standby should mirror primary components:

- Compatible Bitbucket version/build.
- Application node count and topology per DR design.
- Standby database.
- Standby shared home.
- Search server if used.
- Standby Mesh nodes if used.
- Proxy/load balancer/DNS routes.
- Certificates and keys/config.

### 19.2. Never Start Standby Outside Testing Procedures

Atlassian warns against starting standby Bitbucket prior to failover/testing. Standby replicates from primary, so its `bitbucket.properties` may still point to the primary database/search/nodes. Starting it prematurely can corrupt replication or write into production.

### 19.3. Standby Inventory

| Component | Information to Record |
| --- | --- |
| Standby app nodes | Hostnames, IPs, Bitbucket version, node IDs |
| Database | Endpoint, replica state, promotion procedure |
| Shared home | Snapshot target, mount path, snapshot timestamp |
| Mesh | Node mapping, home paths, Mesh URLs |
| Search | Standby URL or rebuild plan |
| Proxy/DNS | Change owner, TTL, health checks |
| Mail | Alternate SMTP relay if applicable |
| Secrets | Keys/config restore path and owner |

## 20. Rehearsing DR Safely

### 20.1. Biggest Testing Risk

Standby mirrors primary configuration, so `bitbucket.properties` may hold production endpoints. Booting standby while still connected to the production database or shared storage can:

- Write test data into the production database.
- Fire real emails or webhooks.
- Update Jira tickets through application links.
- Trigger Integrity Checker and alter live PR states.
- Break primary–standby replication.

### 20.2. Isolate Before Starting

Before running a DR drill:

1. Isolate standby from the production network as thoroughly as possible.
2. Pause database replication to standby.
3. Promote the standby database into a writable test database.
4. Pause filesystem replication and promote standby shared home.
5. Repeat for every Mesh home.
6. Edit standby `bitbucket.properties` to point to standby database/search/cluster endpoints.
7. Enable `disaster.recovery=true` if testing integrity checks.
8. Block or redirect SMTP/webhooks/application links away from production.
9. Start Mesh/Bitbucket only after isolation is verified.

### 20.3. Never Test by Pointing Standby at Primary

Never use test data to verify write capability against production. Use an isolated environment, dedicated database, dedicated shared home, distinct DNS/hostnames, and mock/test integrations wherever possible.

### 20.4. Post-Drill Cleanup

1. Stop standby Bitbucket and Mesh.
2. Collect logs, metrics, timestamps, and test results.
3. Review data modified in standby.
4. Reset standby database/filesystems/Mesh homes to a replicable state.
5. Resume replication per runbook.
6. Confirm standby catches up to primary.
7. Purge/retain test data per policy.
8. Disable `disaster.recovery=true` if no longer needed.

Atlassian notes that in some environments, rebuilding standby infrastructure can be simpler than resetting promoted components; define reset procedures before the drill.

## 21. Failover Procedure When Primary Fails

### 21.1. Confirm and Declare DR

- Confirm primary is unrecoverable/unavailable.
- Distinguish transient/HA faults from full site failure.
- Fence the old primary from accepting writes if possible.
- Declare DR per incident process.
- Select the recovery point and verify replication lag/RPO.
- Record who approved standby promotion.

### 21.2. Promote Data Stores

Per the DR guide, conceptual sequence:

1. Promote the standby database and guarantee it receives no further updates from primary.
2. Promote the standby shared home filesystem and block any primary writes.
3. For each Mesh node, promote its corresponding home, start Mesh, and update node URLs in the standby database if needed.
4. Update availability zone metadata if standby topology differs from primary.

Exact database/SQL/volume promotion commands are vendor-specific. Never paste commands from another environment directly into production.

### 21.3. Update Standby Configuration

Inspect `bitbucket.properties` on standby. Per Atlassian, verify at minimum:

~~~properties
disaster.recovery=true
jdbc.url=<URL of standby database>
plugin.search.config.baseurl=<URL of standby search server>
hazelcast.network.tcpip.members=<IPs of standby cluster nodes>
~~~

If using Mesh, confirm node URLs point to standby Mesh nodes. Inspect all other properties for references back to primary before startup.

### 21.4. Start Up and Verify

1. Start Bitbucket on one standby node.
2. Monitor logs and integrity checks.
3. Verify database connectivity, shared home mount, and Mesh nodes.
4. Once healthy, start remaining application nodes.
5. Check health checks/load balancer.
6. Cut over DNS, HTTP proxies, or frontend routes to standby.
7. Update mail server settings if standby uses a different SMTP relay.
8. Test Git pushes, PR operations, application links, and webhooks.

### 21.5. Mesh After Failover

Watch Mesh logs and push failures. Push failures can indicate inconsistent repository replicas. Atlassian notes pushing a new branch/tag to an affected repository can trigger repair in certain cases; follow runbooks on targeted repositories rather than automating blindly in bulk.

## 22. Failback to Primary

Failback typically requires an outage window and a clear synchronization plan. While standby operated, new data accrued on standby; you cannot simply turn the old primary back on and let both accept writes.

Two general approaches:

1. Schedule downtime, take full backups from standby (database, home, and Mesh homes), and restore onto primary.
2. Run replication/failover in reverse: standby serves as temporary primary while the old primary becomes standby until cutover.

Checklist:

- Ensure old primary is repaired with adequate capacity.
- Designate the recovery point/authoritative data source.
- Block writes during the cutover window.
- Back up standby state before switching.
- Synchronize database, shared home, and Mesh homes.
- Update `bitbucket.properties`, URLs, node membership, and proxy/DNS.
- Start one node, check logs/integrity, then open traffic.
- Monitor Git pushes, PRs, Mesh replicas, search, and application links.

Application links reside in the database; if the database replica is up to date, links may persist. However, hostnames/IPs on both ends must be checked. If endpoints change IPs post-failover, application links may require reconfiguration.

## 23. Backup Restore and DR Drills

### 23.1. Drill A: Monthly Backup Restore

**Objective:** prove the latest backup set restores cleanly.

1. Pick a verified backup set.
2. Build a staging network isolated from production.
3. Restore database, shared home, and Mesh homes.
4. Restore keys/config and plugin data.
5. Enable integrity checks if appropriate.
6. Start Bitbucket.
7. Run Git/PR/user/permission smoke tests.
8. Measure actual RTO and confirm recovery point.
9. Archive evidence and encountered issues.

### 23.2. Drill B: Simulated Primary Database Loss

**Objective:** test database replica promotion.

1. Use the staging DR environment.
2. Stop/simulate loss of primary DB.
3. Check replication lag and select promotion point.
4. Promote standby DB.
5. Verify corresponding shared home snapshot.
6. Start standby Bitbucket.
7. Verify PRs, comments, users, and permissions.
8. Record elapsed time from incident declaration to service ready.

### 23.3. Drill C: Simulated Full Primary Site Loss

**Objective:** practice full failover.

1. Isolate standby.
2. Stop replication.
3. Promote database/shared home/Mesh.
4. Edit `bitbucket.properties`.
5. Start one Bitbucket node.
6. Verify integrity and Git operations.
7. Start remaining nodes.
8. Cut over traffic/DNS.
9. Verify email, webhooks, application links, and search.
10. Measure RTO/RPO and file action items.

### 23.4. Drill D: Recovery from Accidental Repository Deletion

**Objective:** practice granular recovery.

- Identify the repository and deletion timestamp.
- Identify a pre-deletion backup point.
- Restore into a sandbox.
- Verify repository refs, PR metadata, permissions, and LFS/external data.
- Determine how to bring the repository back to production via an approved change process.

Do not restore an entire production database/home just to recover one repository without evaluating impact and appropriate export/import options.

## 24. Sample Backup and Drill Schedule

Reference operational schedule:

| Frequency | Task | Owner | Evidence |
| --- | --- | --- | --- |
| Hourly | Consistent snapshot/backup set per RPO | Backup + DB + Storage | Snapshot IDs, timestamps |
| Daily | Verify jobs, manifests, checksums, and offsite copies | Backup Admin | Job report |
| Weekly | Review failed jobs, replication lag, storage capacity | Operations | Weekly health report |
| Monthly | Full restore into staging | Bitbucket + DB + Storage | Restore test report |
| Quarterly | DR failover exercise | DR Incident Lead | RTO/RPO measurements |
| Semiannual/annual | Test failback and credential recovery | Application Owner + Security | DR review |
| Pre-upgrade | Full backup and restore/upgrade rehearsal | Bitbucket Admin | Change record |

Actual schedules must be tailored to policies, RPO/RTO, instance scale, and infrastructure capabilities.

## 25. Sample Drill Report Template

~~~yaml
exercise:
  id: BB-DR-EXERCISE-2026-12
  scenario: cold-standby-failover
  environment: isolated-staging
  date_utc: "2026-12-15"
  participants:
    incident_lead: team-operations
    bitbucket_admin: team-platform
    database_admin: team-database
    storage_admin: team-storage
  objectives:
    rpo_target_minutes: 60
    rto_target_minutes: 240
  results:
    backup_set_verified: true
    standby_isolated: true
    database_promoted: true
    shared_home_promoted: true
    mesh_nodes_ready: true
    integrity_check: passed
    git_validation: passed
    pull_request_validation: passed
    traffic_cutover: passed
    measured_rpo_minutes: 18
    measured_rto_minutes: 132
  follow_up:
    - owner: team-platform
      action: document application-link verification
      due: "2027-01-15"
~~~

Team names, targets, and results above are illustrative examples. Never include credentials or sensitive data in drill reports.

## 26. Troubleshooting: Backup and Restore Failures

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Backup job reports success yet repositories are missing | Backed up DB only or omitted shared home | Verify backup set includes DB + home + Mesh |
| PR state mismatches Git refs | DB/filesystem snapshots from different timestamps | Tighten snapshot gap or use PITR; run integrity checks |
| Zero downtime snapshot fails | Filesystem lacks atomic snapshots | Use vendor-supported snapshots or another backup strategy |
| DB snapshot timestamp misaligned | DB tool/PITR marker mismatches filesystem | Synchronize timestamps and test restore |
| DIY Backup lock drags on | Large final copy/dump or incomplete drain | Optimize initial copy, check DB/filesystem latency, audit scripts |
| Bitbucket still accepts writes during final copy | Broken lock/drain workflow | Discard that backup; fix script before next run |
| Mesh repositories missing post-restore | Omitted Mesh homes or node mappings | Restore every Mesh home and verify node URLs |
| Mesh pushes fail after failover | Unsynced replicas or skewed home snapshots | Check Mesh logs and repository replicas |
| Secrets fail to decrypt | Missing shared keys/secured/secrets-config | Restore matching keys/config from the same recovery set |
| Plugins lose data | Plugin stores data outside shared home/database | Follow vendor backup/restore instructions |
| Search returns empty results | OpenSearch index not yet rebuilt | Check search server and monitor index rebuild |
| Restore script rejects target | Target home non-empty or has non-whitelisted files | Prepare target per restore instructions |
| Integrity Checker generates PR activity | Detected and reconciled DB/filesystem mismatch | Inspect activity/logs and document changes |
| Integrity Checker does not fix Git corruption | Checker only validates DB/home alignment | Run `git fsck` and repository recovery steps |
| Standby starts yet connects to primary DB | `bitbucket.properties` unmodified | Stop standby, isolate, and fix endpoints before restarting |
| DR test sends real mail/webhooks | Standby integrations not isolated | Block SMTP/webhooks/application links in staging |
| Replication lag exceeds RPO | Slow DB/filesystem replication or failed job | Alert on lag, expand capacity, or revise RPO |
| Offsite backups unreachable | Credentials/identity/network depend on primary | Establish break-glass access and test restore credentials |
| Failback loses new data | Old primary turned back on before syncing standby | Pick one authoritative primary and sync before cutover |
| DNS switches yet users cannot connect | Proxy/cert/base URL/health checks outdated | Check DNS TTL, proxy, TLS, and application health |

### Diagnostic Order

~~~text
1. Confirm recovery point and Bitbucket version.
2. Check manifest: DB, shared home, Mesh, keys/config.
3. Verify checksums and offsite copy.
4. Verify restore target is clean with ample space.
5. Stop all application nodes prior to restore.
6. Restore DB/filesystem/Mesh to the same recovery point.
7. Inspect bitbucket.properties and external endpoints.
8. Start in runbook order and watch application logs.
9. Run integrity checks when needed.
10. Inspect individual Git repositories if corruption is suspected.
11. Verify PRs/users/permissions/integrations.
12. Reopen traffic only once owners sign off.
~~~

## 27. Self-Check Questions

1. **Which core data sources make up a consistent Bitbucket backup?** Shared home, database, and every Mesh home if using Mesh.
2. **What does the database hold?** PRs, comments, users, groups, permissions, and metadata.
3. **What does shared home hold?** Repository data, logs, plugins, and related application data.
4. **Why must Mesh homes be backed up separately?** Mesh nodes store dedicated repository data and logs.
5. **Which encryption files require backup?** `shared/keys`, `shared/secured`, `shared/secrets-config.yaml`.
6. **Are OpenSearch indexes core source data?** No; they can be rebuilt from DB and repository data, though search degrades during rebuild.
7. **What is RPO?** Maximum acceptable data/change-window loss.
8. **What is RTO?** Maximum acceptable time to restore service operation.
9. **What is RCO?** Acceptable organizational cost for the recovery solution.
10. **How frequently does Atlassian recommend backing up at minimum?** At least daily.
11. **What minimum retention does Atlassian recommend?** At least one month.
12. **Where should backups be stored?** An offsite location in a separate failure domain from primary.
13. **What does Zero Downtime Backup require?** Atomic block-level filesystem snapshots and simultaneous database snapshot/PITR.
14. **How does DIY Backup work?** Lock Bitbucket, drain/latch connections, take consistent DB/filesystem backups, then unlock.
15. **Can `rsync` replicate a live shared home for DR?** No; repositories can change mid-copy and corrupt.
16. **Why can `rsync` appear in DIY Backup?** The final copy runs while Bitbucket is locked and drained.
17. **What must happen in stop-and-snapshot?** Stop all application nodes, then snapshot shared home and database.
18. **What does Integrity Checker do?** Detects and reconciles certain mismatches between the database and home directory.
19. **Does Integrity Checker fix internal Git corruption?** No; `git fsck` and separate repository recovery may be required.
20. **Which property enables integrity checks?** `disaster.recovery=true` in shared `bitbucket.properties`.
21. **What must happen once integrity checks complete?** Disable `disaster.recovery` when no longer needed.
22. **What is cold standby?** A standby Bitbucket instance kept powered down during normal operations, requiring admin steps to start during DR.
23. **What must happen to the standby database before failover?** Promote it to writable and block further updates from primary.
24. **What does shared home DR replication require?** Filesystem replication based on atomic snapshots to protect Git data.
25. **If using Mesh, what must be prepared?** Standby Mesh nodes and replicated homes matching every primary Mesh node.
26. **Why never start standby casually?** Its config may still point to the production database/services, breaking replication or writing to production.
27. **What must be isolated before a DR test?** Database, shared filesystem, Mesh replication, integrations, and production endpoints.
28. **Is failover just a DNS switch?** No; you must promote DB/home/Mesh, update config, start the app, validate, and only then cut over traffic.
29. **What does failback require?** Syncing standby state back to primary or reversing replication during an outage window.
30. **When is a backup confirmed reliable?** Once manifests/checksums are verified and a restore test passes against essential data and workflows.

## 28. Backup Operations Checklist

**Design**

- [ ] RPO, RTO, and RCO approved by owners.
- [ ] Selected Zero Downtime, DIY, or stop-and-snapshot.
- [ ] Database and filesystem snapshots coordinated at the same logical point in time.
- [ ] Inventory covers shared home, DB, and all Mesh homes.
- [ ] `shared/keys`, `shared/secured`, and `shared/secrets-config.yaml` included in backup sets.
- [ ] Plugin/external data stores inventoried.
- [ ] Search indexes marked rebuildable with estimated rebuild time.

**Schedule and retention**

- [ ] Backups run at least daily per Atlassian recommendations.
- [ ] Retention at least one month or longer per policy.
- [ ] Backups stored offsite.
- [ ] Schedule leaves retry buffer if a job fails.
- [ ] Replication lag and backup completion monitored.
- [ ] Alerts fire if any component is missing.

**Protection**

- [ ] Backups encrypted in transit and at rest.
- [ ] Backup accounts separated from Bitbucket admins.
- [ ] Immutable retention or strict deletion controls enforced.
- [ ] Secure storage/recovery process exists for encryption keys.
- [ ] No plaintext credentials stored in manifests/runbooks.
- [ ] Offsite restore access tested independently of primary.

**Verification**

- [ ] Manifests include version, timestamps, snapshot IDs, and checksums.
- [ ] Periodic staging restore tests executed.
- [ ] Actual RTO/RPO measured.
- [ ] Git refs, PRs, users, permissions, and integrations verified.
- [ ] Logs and test evidence retained.

## 29. DR Drill Checklist

**Before the drill**

- [ ] Scenario and scope approved.
- [ ] Recovery point and RPO/RTO targets chosen.
- [ ] Incident commander, Bitbucket Admin, DB Admin, and Storage Admin assigned.
- [ ] Standby isolated from production.
- [ ] Database replication paused and standby DB promoted for testing.
- [ ] Shared home replication paused and standby filesystem promoted.
- [ ] Each Mesh home isolated/promoted if applicable.
- [ ] `bitbucket.properties` pointed to standby endpoints.
- [ ] Mail/webhooks/application links blocked or redirected to test targets.

**During the drill**

- [ ] Start standby in exact sequence.
- [ ] Inspect logs and integrity checks.
- [ ] Test Git clone/fetch/push.
- [ ] Test PRs/comments/merge states.
- [ ] Test users/groups/permissions.
- [ ] Test Mesh pushes and repository health.
- [ ] Test proxy/DNS/SSL and mail.
- [ ] Measure elapsed duration and any data loss.

**After the drill**

- [ ] Stop standby.
- [ ] Reset database/filesystem/Mesh so replication can resume.
- [ ] Resume replication and confirm standby catches up.
- [ ] Disable `disaster.recovery=true` if no longer needed.
- [ ] Archive logs, manifests, and drill report.
- [ ] Assign owners/deadlines to action items.
- [ ] Update runbooks and schedule the next drill.

## 30. Summary and Reference Documentation

A Bitbucket Data Center backup/DR plan must guarantee:

1. **Right data:** shared home, database, every Mesh home, and encryption keys/config.
2. **Right timing:** DB and filesystem represent the same logical state.
3. **Right schedule:** RPO-aligned backups, at least daily per Atlassian guidance, at least one month retention, and offsite copies.
4. **Right restore:** stop nodes, restore DB/home/Mesh, update configuration, and validate before opening traffic.
5. **Right expectations for Integrity Checker:** it resolves certain DB/home mismatches, not missing backups or every Git corruption.
6. **Right rehearsal:** standby isolated, promoted independently, endpoints updated, and replication reset post-test.
7. **Right evidence:** manifests, checksums, restore reports, RTO/RPO measurements, and action items.

### Official Atlassian Documentation Referenced

1. [Data recovery and backups — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html) — backup components, encryption keys, schedules/retention/offsite, and backup options.
2. [Bitbucket zero downtime backup — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-zero-downtime-backup-829920023.html) — atomic snapshots, database snapshot/PITR, prerequisites, and restore.
3. [Bitbucket DIY Backup — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/bitbucket-diy-backup-776640056.html) — lock/drain/latch, consistent database/filesystem copies, and Mesh backups.
4. [Running integrity checks in Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/running-integrity-checks-in-bitbucket-data-center-834210568.html) — `disaster.recovery`, capabilities, and limits of Integrity Checker.
5. [Disaster recovery guide for Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html) — cold standby, replication, DR testing, failover, and failback.
6. [High availability for Bitbucket — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver104/high-availability-for-bitbucket-1822591996.html) — distinguishing HA and DR, failover options.
7. [Bitbucket Data Center upgrade guide 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html) — pre-upgrade backups, cluster shutdown, and configuration protection.
8. [Atlassian DIY Backup scripts](https://bitbucket.org/atlassianlabs/atlassian-bitbucket-diy-backup) — worked examples for reference and customization.

*Version and operational note:* Content verified against current Atlassian documentation as of **December 15, 2026**: Disaster Recovery and Integrity Checks 11.0; Data Recovery/DIY Backup currently display 10.5 docs; Zero Downtime Backup 11.0. Exact scripts and snapshot technologies depend on vendor, filesystem, database engine, and deployed version. Never execute promote, restore, SQL, or filesystem snapshot commands in production solely from lesson examples. Before drills, isolate standby and verify no write path reaches production; all primary/standby changes require an incident/change owner, backup recovery point, and rollback plan.
