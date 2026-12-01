# Preparing Backups and Rehearsing Recovery

## 1. Objectives and Context

Liquibase manages schema and data changes via changelogs, changesets, and deployment history. Even when migrations are thoroughly tested, incidents can still happen: deploying the wrong changeset, an application bug writing corrupt data, a DBA accidentally dropping a table, storage corruption, hardware failure, ransomware, or a cloud region outage. When that occurs, recoverability depends on whether the organization prepared appropriate backups and actually rehearsed restoring them.

A backup is only operationally valuable when it can be **successfully restored within the target time**, data meets an acceptable recovery point, and the application can resume operation. A backup command exiting with code 0 or a dump file existing is not enough to prove that.

This lesson belongs to the **Operations** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module's goal is mastering how to manage schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on **preparing backups and rehearsing recovery**, including data, schema, Liquibase history, changelog artifacts, and configurations required to rebuild the service.

After this lesson, you should be able to:

1. Define RPO, RTO, and the scope of data requiring protection.
2. Choose appropriate logical, physical, snapshot, full, incremental, or differential backups.
3. Understand the role of transaction consistency, WAL, binlogs, and log backups in point-in-time recovery.
4. Protect backups with encryption, access control, retention, and immutable copies.
5. Keep changelogs, artifacts, configuration, and version metadata synchronized with database backups.
6. Restore a database into an isolated environment and verify schema, data, and DATABASECHANGELOG.
7. Rehearse multiple scenarios, measure timings, and record evidence.
8. Build a recovery runbook with clear owners, cutover conditions, and completion criteria.

## 2. Distinguishing Backup, Restore, and Disaster Recovery

These concepts are related but distinct:

- **Backup** is a copy of database data or state created at a point in time or across a backup chain.
- **Restore** is the operation of loading a backup into a target database/instance.
- **Recovery** is the process of bringing a restored database to a consistent, usable state, which may include applying transaction logs/WAL/binlogs.
- **Disaster recovery (DR)** is the capability to restore an entire service after a major outage, encompassing database, application, networking, secrets, DNS, storage, personnel, and operational procedures.

Backups are one component of DR, not the entirety of DR. If you back up only the database without keeping application artifacts, changelogs, configurations, certificates, or secret-provisioning workflows, the team might recover the data yet still be unable to start the system.

A recovery procedure must cover both the **recovery point** and the **path back to live service**.

## 3. Defining RPO and RTO Before Choosing Technology

Two primary objectives guide backup design:

- **RPO (Recovery Point Objective):** the maximum acceptable data loss, usually expressed as a time interval.
- **RTO (Recovery Time Objective):** the maximum acceptable time to restore the service to an operational state.

For example, an order system sets targets of RPO 5 minutes and RTO 60 minutes:

| Target | Operational Meaning | Design Consequence |
|---|---|---|
| RPO 5 minutes | Accepts losing at most ~5 minutes of transactions in defined scenarios | Requires base backups combined with regularly archived and shipped transaction logs/WAL/binlogs |
| RTO 60 minutes | Service must be operational again within 60 minutes | Requires automation, standby infrastructure, runbooks, on-call staff, and sufficiently fast drills |

RPO/RTO must be agreed upon with product owners, operations, and data owners. Never pick numbers based solely on what a tool happens to support.

Clarify when the RTO clock starts: incident detection, incident declaration, or starting the restore command. Include time for decision-making, provisioning permissions, standing up instances, restoring, log replay, verification, and cutover; measuring only the restore command duration yields overly optimistic numbers.

### 3.1. RPO/RTO Differ by Data and Service

Not every table carries the same criticality:

- Orders, payments, and ledgers have very strict data-loss limits.
- Caches or derived reports can be rebuilt from upstream sources.
- Audit data may need long retention and strong integrity guarantees.
- Test data can be regenerated.
- DATABASECHANGELOG is schema-management history and must be recovered consistently with its corresponding schema.

Classify systems by business impact and assign RPO/RTO per database or data tier. Avoid applying one generic backup schedule to every system regardless of criticality.

## 4. Choosing a Backup Strategy

### 4.1. Logical Backup

Logical backups export data and structure into statements or logical formats that can be imported into a compatible database.

Example tools:

- PostgreSQL: `pg_dump`/`pg_restore`.
- MySQL/MariaDB: `mysqldump` or an appropriate logical dump tool.
- SQL Server: logical export/import or workload-appropriate tooling.
- Oracle: Data Pump export/import.

Advantages:

- Can select specific databases, schemas, tables, or objects.
- Easier migration across compatible versions/instances.
- Inspectable content and partial recovery support.
- Useful for environment seeding or saving logical snapshots.

Limitations:

- Restoring large databases can be slow.
- Must account for owners, roles, grants, routines, triggers, sequences, and extensions.
- A single dump does not inherently include transaction logs for point-in-time recovery.
- Export options can omit objects or data if misconfigured.

Logical backups suit many use cases, but do not automatically replace physical backups and log archiving when strict RPO/RTO apply.

### 4.2. Physical Backup

Physical backups copy database data files or storage structures using engine-supported mechanisms.

Examples:

- PostgreSQL: base backup with WAL archiving.
- MySQL: physical backup via tools such as MySQL Enterprise Backup or Percona XtraBackup, depending on version/edition.
- SQL Server: database-level full/differential/log backups.
- Oracle: RMAN backups.

Advantages:

- Usually better suited for large databases.
- Can restore faster than logical exports depending on architecture.
- Combines with transaction logs for point-in-time recovery.

Limitations:

- Often tied to specific DBMS versions, architectures, storage layouts, and engine rules.
- Requires preserving complete backup/log chains and metadata.
- Never copy live database files using plain OS file copies without a DBMS-supported consistent snapshot/backup mechanism.

### 4.3. Storage/Cloud Snapshots

Snapshots create fast copies at the storage volume or managed database service layer. Verify whether a snapshot is application/database-consistent or merely crash-consistent.

For an actively writing database, multi-volume snapshots must capture all volumes at the exact same consistent point or rely on engine crash recovery. A single standalone volume snapshot does not guarantee a database can start cleanly.

Read vendor documentation and rehearse restoring snapshots to a separate instance. Never treat "snapshot completed" status as proof of successful restore.

### 4.4. Full, Incremental, and Differential

| Backup Type | Contents | Characteristics |
|---|---|---|
| Full | Entire selected data scope | Simple to restore, but consumes more time/storage |
| Incremental | Changes since the prior backup per tool rules | Saves space; requires the full unbroken chain |
| Differential | Changes since the most recent full backup per tool rules | Restore typically needs the latest full plus matching differential |
| Transaction log/WAL/binlog | Log of changes after a backup checkpoint | Enables replay or point-in-time recovery within supported bounds |

Terminology and incremental/differential semantics vary across tools. Understand the exact chain required to restore, the load order, and the bounds within which logs can replay.

## 5. Creating Consistent Backups

A backup taken while applications are writing must reflect a consistent point-in-time state. Otherwise, related tables could be captured at different moments, breaking foreign keys or business invariants.

Ways to ensure consistency:

- Consistent snapshot mechanisms provided by the DBMS.
- Transaction snapshots using appropriate isolation.
- Physical backups coordinated with the DBMS.
- Quiescing/pausing writes during a backup window if the system allows.
- Storage snapshots integrated with the database and transaction logs.

For example, PostgreSQL logical dumps typically use a tool-managed consistent snapshot. With MySQL, transaction-consistent dump flags like `--single-transaction` work well for transactional tables like InnoDB, but do not automatically guarantee consistency across all storage engines or concurrent DDL.

### 5.1. Concurrent DDL During Backups

Migrations may create/drop tables, alter columns, or modify indexes while a backup runs. Tools handle snapshots, metadata locks, and DDL in distinct ways. Verify:

- Do backups run concurrently with Liquibase updates?
- Does the tool guarantee a consistent schema/data snapshot?
- Could objects be created after the snapshot begins yet before metadata dumps?
- Do long transactions impact vacuum/undo/logs?
- Is a maintenance window or coordination with migration jobs required?

For major schema changes, schedule backups and migrations according to a tested runbook. Never assume backups and Liquibase updates can run concurrently with zero side effects.

## 6. Transaction Logs and Point-in-Time Recovery

A full backup alone only returns you to the state at backup time, unless paired with log backups or suitable replication/CDC mechanisms.

DBMS engines maintain their own transaction logs:

- PostgreSQL: WAL (Write-Ahead Logging) and archiving/streaming.
- MySQL/MariaDB: binary log (binlog), alongside storage-engine redo/undo logs.
- SQL Server: transaction log and log backups under an appropriate recovery model.
- Oracle: archived redo logs and RMAN recovery.

**Point-in-time recovery (PITR)** combines a base backup with continuous logs to recover to a supported timestamp or transaction boundary. It is invaluable for recovering right before an accidental delete or faulty migration.

PITR only achieves the desired RPO when logs are stored and shipped completely, in order, without gaps, and remain accessible during an incident. Monitor archive/log-shipping lag, capacity, and retention.

### 6.1. Choosing the Recovery Point

The recovery point must fall before the damaging event yet after legitimate transactions you want to keep. Determine it using:

- Migration start/end timestamps.
- Application deployment timestamps.
- Audit logs or business events.
- Transaction ID/LSN/SCN depending on the DBMS.
- Application logs and when anomalies were first observed.

If the exact incident timestamp is uncertain, restore to an isolated instance at several candidate points to inspect. Never replay logs past a point known to contain corrupted or destroyed data.

### 6.2. PITR Does Not Undo External Side Effects

A migration or application may have published messages, called external APIs, written to object storage, or triggered external payments outside the database. Restoring the database to the past does not automatically roll back those external actions.

Cross-check outboxes, event logs, payment providers, message brokers, and downstream systems. Compensation workflows, controlled replay, or business reconciliation may be needed.

## 7. What Must Be Protected Alongside the Database

To recover a Liquibase-managed system, preserve all related components:

| Component | Why Needed |
|---|---|
| Database data files/dumps | Business data and database objects |
| DATABASECHANGELOG | Shows which changesets were recorded |
| DATABASECHANGELOGLOCK | Coordination state; must be inspected on restore |
| Master and child changelogs | Source definitions describing migrations |
| Referenced SQL files | SQL content not embedded directly in YAML/XML |
| Release artifacts | Exact deployed changelog/application package |
| Liquibase and JDBC driver versions | Reproduces how the tool reads and runs changelogs |
| Non-secret configuration | Required URL/schema/context/label/parameters |
| Secrets and certificates | Reconnecting the service; store in a separate secret manager |
| Backup catalog/manifest | Identifies backup chain, timestamps, and file checksums |

If DATABASECHANGELOG resides in the same database and backup scope, it normally recovers alongside the database. If metadata lives in a separate database/schema, back up and restore them synchronously and track the consistency point between the two.

Never restore application schemas from one timestamp and DATABASECHANGELOG from a different timestamp without a reconciliation plan. Otherwise, history may claim a changeset ran when the object does not exist, or vice versa.

## 8. Designing Backups for Liquibase History

DATABASECHANGELOG is not a copy of changelogs in Git. It stores execution history, checksums, and metadata; it does not replace release artifacts. Conversely, changelogs in Git do not prove how far a database has migrated.

A complete recovery evidence bundle should contain:

1. Database backup at time T.
2. DATABASECHANGELOG captured in the same snapshot or consistently at T.
3. DATABASECHANGELOGLOCK and migration status at backup time.
4. Corresponding changelog commit/tag and artifact.
5. Liquibase/driver versions and deployment configuration.
6. Migration job logs around time T.

Before critical backups, avoid running concurrent migrations if your tooling cannot guarantee a consistent snapshot for your target. If migrations cannot pause, understand snapshot semantics thoroughly and inspect history/schema after restore.

### 8.1. Do Not Alter History to Force-Fit a Restore

After a restore, if DATABASECHANGELOG and schema disagree, never delete history rows or immediately run `changelogSync` to turn the pipeline green. First compare:

- The changelog artifact matching the backup timestamp.
- The last changeset in DATABASECHANGELOG.
- Actual schema and data.
- The chosen PITR point.
- Migrations or manual operations that occurred after that point.

Only reconcile history via a reviewed procedure after proving the database state matches. Never run `clear-checksums` to paper over discrepancies between a backup and a changelog.

## 9. Protecting Backups as Sensitive Assets

Backups typically contain the entire business dataset, sometimes including personal data, tokens, or sensitive records. Access to a backup can be equivalent to direct database read access.

Required safeguards:

- Encrypt in transit and at rest.
- Manage encryption keys separately from backup storage.
- Separate roles for creating, reading, deleting, and restoring backups.
- Restrict downloading backups to personal workstations.
- Audit all read, export, restore, and delete operations.
- Align retention with legal/business mandates.
- Maintain immutable copies or object locks preventing unauthorized deletion/tampering.
- Store copies in another account, region, or failure domain.
- Periodically review access permissions and credential lifecycles.

Never store database passwords inside backup manifests or changelogs. Secrets should be restored via a secret manager and re-provisioning workflow rather than embedded in dumps.

### 9.1. Backups Must Not Be Deletable Alongside the Primary System

If an attacker or operational mistake can delete both the database and its backups within the same account or admin role, backups fail as defense against ransomware or sabotage.

Mitigations include:

- An isolated backup account.
- Separating delete permissions from write permissions.
- Retention locks/object locks.
- Replicating to an isolated region or environment.
- MFA/approval gates for deletion.
- Alerts whenever backups are deleted or retention policies change.

### 9.2. Retention and Sensitive Data

Retention must balance recoverability, cost, and data retention/erasure regulations. When personal data deletion requests apply, understand how old backups are handled, expiration timelines, and legal obligations. Never extend retention indefinitely without review.

Backups used for test restores must be protected like production data. Whenever possible, use anonymized data or strictly control permissions and lifetime of the recovery environment.

## 10. Verifying Backups After Creation

After every backup:

1. Check exit codes and tool logs.
2. Confirm files/objects completed with sensible sizes and timestamp metadata.
3. Compute and store checksums or manifests per tool.
4. Verify incremental/log chains are complete with zero gaps.
5. Confirm copies reached secondary storage locations.
6. Verify encryption and access controls.
7. Monitor storage usage, retention, and job errors.
8. Periodically test-restore to an isolated instance.

File checksums detect transit/storage corruption, not whether a database can actually restore. A dump missing objects due to wrong flags can still have a valid checksum.

## 11. Example Backup Commands by DBMS

The commands below illustrate common patterns only. Adapt them to your DBMS version, database size, privileges, secret policies, and official vendor documentation.

### 11.1. PostgreSQL Logical Dump

~~~bash
pg_dump --format=custom --file=orders.dump --dbname="$DATABASE_URL"
~~~

The custom format is typically restored with `pg_restore` and supports selective object restoration. Note:

- Dumping one database does not automatically include cluster-wide roles/tablespaces.
- If global objects are needed, evaluate `pg_dumpall` or separate provisioning.
- Ensure the dump role has read permission on all objects.
- Check extensions and server/client versions.
- Handle owner/grants per policy; `--no-owner` changes ownership on restore.

Restoring into a prepared target database:

~~~bash
pg_restore --dbname=orders_restore --no-owner orders.dump
~~~

Use `--no-owner` only when intentionally remapping objects to a new owner; to preserve ownership, pre-create matching roles and restore with appropriate privileges.

### 11.2. PostgreSQL Physical Backup and WAL

You can use `pg_basebackup` to take a base backup and configure `archive_command`/continuous archiving or suitable WAL shipping to retain WAL segments. PITR requires a valid base backup, unbroken WAL segments from start point to recovery target, and recovery settings matching your PostgreSQL version.

Never copy a live data directory using standard file copy utilities. Use PostgreSQL-supported backup tools or snapshots.

### 11.3. MySQL/MariaDB Logical Dump

Example for MySQL with InnoDB tables:

~~~bash
mysqldump --single-transaction --routines --triggers --events --databases orders > orders.sql
~~~

`--single-transaction` creates a consistent snapshot for transactional tables, but does not guarantee the same consistency across all storage engines or eliminate concurrent DDL hazards. Verify privileges, routines, triggers, events, character sets, and client/server versions.

For large databases or low RTO targets, evaluate physical backups and binlog retention. Retain sufficient binlogs from the backup checkpoint to recover to the desired timestamp.

### 11.4. SQL Server

SQL Server typically uses chains of full, differential, and transaction log backups according to the recovery model. Full backup example:

~~~sql
BACKUP DATABASE [Orders]
TO DISK = N'D:\SqlBackups\Orders_full.bak'
WITH CHECKSUM, COMPRESSION, INIT;
~~~

The path above is an example on the SQL Server host. Configure write permissions for the service account, copy backups to appropriate storage, and verify checksums. For PITR, maintain an unbroken log backup chain and restore sequentially using `NORECOVERY`/`RECOVERY` per procedure.

### 11.5. Oracle

Oracle typically uses RMAN to back up databases, control files, SPFILE, and archived redo logs per configuration. RMAN command example:

~~~sql
BACKUP DATABASE PLUS ARCHIVELOG;
~~~

This is a high-level example; retention policies, recovery catalogs, encryption, control file autobackup, and recovery strategy must be designed by a DBA. Use RMAN `VALIDATE`/`RESTORE VALIDATE` and rehearse in an appropriate environment.

## 12. Preparing the Restore Environment

Never attempt a first-time restore directly on production. Prepare an isolated environment with:

- Same DBMS version or a verified compatible version.
- Sufficient storage for data, logs, temporary space, and restore overhead.
- Restricted networking so it cannot accidentally send real emails/payments/messages.
- Dedicated secrets and credentials.
- Required application/changelog artifacts.
- Temporarily granted restore privileges.
- Monitoring and logging to measure duration.
- Teardown procedures after the drill per data policy.

If restoring a production backup containing sensitive data, apply appropriate access controls and masking. Never let a restored database open connections to live downstream systems without controls.

## 13. General Restore Workflow

A database recovery workflow should include these steps:

### Step 1. Activate Incident and Define Scope

Identify affected databases, clusters, schemas, and services. Record incident timestamp, corruption type, active writers, and acceptable data-loss bounds.

### Step 2. Stop or Isolate Writers

Prevent applications, batch jobs, consumers, and migration pipelines from continuing to write to the damaged database. If replication is active, identify primary/replica nodes and prevent unintended failover.

### Step 3. Preserve Evidence and Current State

Before modifying or restoring, capture snapshots/logs of the current state if possible. Save DATABASECHANGELOG, DATABASECHANGELOGLOCK, DBMS logs, pipeline runs, commits, and latest artifacts. Never delete half-finished objects before recording them.

### Step 4. Select Recovery Point and Backup Chain

Verify full/base backups, incrementals/differentials, and transaction logs/WAL/binlogs are complete. Choose a recovery target prior to the damaging event while assessing which valid transactions may be lost.

### Step 5. Restore to an Isolated Instance

Provision a fresh target database or isolated restore environment. Load backups in sequence, replay logs to the recovery target, and confirm the DBMS completes recovery.

### Step 6. Verify Integrity

Confirm the database opens, inspect catalogs, objects, constraints, key data, business-critical row counts, and core tables. Run DBMS-appropriate consistency checks.

### Step 7. Verify Liquibase History

Read DATABASECHANGELOG and DATABASECHANGELOGLOCK at the recovery point. Cross-check the last changeset, checksums, changelog artifact, and actual schema. Do not run `update` immediately before verifying.

### Step 8. Test Application and Data

Start an application version compatible with the restored schema. Run smoke tests, business queries, runtime permission checks, and critical read/write flows.

### Step 9. Cutover Decision

Switch traffic only when technical and business criteria pass, data is reconciled, endpoints and credentials are correct, downstream systems are ready, and authorized approvers sign off.

### Step 10. Post-Recovery Monitoring

Watch error rates, latency, replication lag, connection pools, background jobs, queues, and business metrics. Retain the old database or pre-recovery snapshot for the runbook's retention window to aid post-incident investigation.

## 14. Verifying Liquibase After Restore

Once a database is restored, Liquibase must see history matching the schema at that exact recovery point.

Verification steps:

1. Use the exact supported Liquibase and JDBC driver versions.
2. Use the exact master changelog and artifact matching or compatible with the recovery point.
3. Run `validate` to check changelog/checksums under the configuration.
4. Run `status` to see which changesets are pending.
5. Verify DATABASECHANGELOG fell inside the restore scope.
6. Inspect DATABASECHANGELOGLOCK and verify no stale job remains.
7. Compare actual schema against recorded changesets.
8. Only run `update` after confirming the plan to advance the database to the target release.

If restoring to before the latest migration, history usually reverts before that changeset too when metadata lives in the same database and was restored together. When re-running `update`, Liquibase can then apply the pending changeset. However, if metadata was backed up separately or restored under a different scope, reconcile carefully.

### 14.1. Never Mix History from Two Different Timestamps

Suppose the schema was restored to time T1 while DATABASECHANGELOG came from time T2 after migration T2 ran. Liquibase might skip needed changesets because history claims they already ran, even though the physical objects are missing.

Conversely, a schema holding T2 objects while history sits at T1 can cause `update` to try re-creating existing objects. Both indicate history/schema inconsistency.

Never manually edit DATABASECHANGELOG, run `clear-checksums`, or run `changelogSync` to hide the issue. First pinpoint the exact backup source and timestamp of each piece, then design a reviewed reconciliation plan.

### 14.2. DATABASECHANGELOGLOCK After Restore

A backup can be captured right while Liquibase held the lock. Upon restore, DATABASECHANGELOGLOCK may still reflect a locked state from snapshot time even though the old process does not exist in the restored environment.

Before releasing the lock:

- Confirm no active migration job/session exists.
- Identify when the backup was taken and who held the lock.
- Inspect the restored schema/history.
- Clear the stale lock only per runbook using the appropriate Liquibase command.

Never run `release-locks` automatically after every restore; a legitimate migration might already be running in the recovery environment.

## 15. Recovery Scope: Database, Schema, or Table?

Not every incident requires restoring an entire database.

| Scope | When to Consider | Risks to Evaluate |
|---|---|---|
| Entire instance/cluster | Storage failure or widespread outage | Impacts multiple databases and services |
| Single database | Data corruption or migration issue in one DB | Dependencies on cluster roles, logins, jobs, external objects |
| Single schema | One domain affected, DBMS supports schema restore | Cross-schema foreign keys, synonyms, routines, or dependencies |
| Single table | Accidental drop or narrow data corruption | Restored data may conflict with new writes and FKs |
| Subset of rows | Business error with clear identifying keys | Must determine before/after values and related integrity |

Logical export/import can be convenient for small object recovery. PITR typically restores a database/instance to a timestamp, extracts the needed data, and reconciles it into the live system.

Never restore a production table by blindly overwriting it if the table continued receiving transactions after the incident. Halt writes or design a merge/reconciliation process so new data is not lost.

## 16. Integrity Verification After Restore

Technical checks must pair with business checks.

### 16.1. Technical Checks

- Database opens and accepts connections.
- Catalog/object metadata is readable.
- Tables, indexes, sequences, views, functions, and triggers exist.
- Constraints are enabled and validated.
- Owners, grants, and role memberships are correct.
- No invalid objects or dangling transactions exist.
- DBMS logs report no critical recovery errors.

Use engine-native tools such as version-appropriate consistency checks or validation commands. Never substitute a simple row-count query for full integrity verification.

### 16.2. Business Checks

Choose key invariants:

- Order totals by status look reasonable.
- Payment totals reconcile with payment providers.
- No orphaned child records exist.
- Transaction volumes around recovery time match expectations.
- Reference data and business states are consistent.
- Unsent outbox/events are handled per policy.
- Replaying consumers or background jobs creates no duplicates.

Spot-checks and aggregate reconciliations catch discrepancies that database consistency checkers cannot see.

## 17. Protecting Data Written After the Recovery Point

PITR typically loses transactions committed after the recovery point in the restored database. Before cutover, assess:

- Do other logs/events/audits exist to reconstruct lost transactions?
- Which transactions were already transmitted to external systems?
- Can events be replayed without causing duplicate effects?
- Are idempotency keys or transaction ID reconciliations required?
- Must business owners be notified of the data-loss window?

If restoring the entire database to the past, valid transactions after that point can vanish. You may need to restore to a separate instance, extract preserved data, and reconcile with the live database before cutover.

Never blindly replay all messages after PITR if consumers are not idempotent. Replaying could double-charge payments, resend emails, or duplicate downstream commands.

## 18. Recovery Drills: Purpose and Cadence

Every backup plan requires a rehearsal schedule. Drills prove that:

- Backups are readable and restorable.
- Log chains have no missing links.
- Credentials and restore privileges work.
- Application/changelog artifacts can be retrieved.
- Operators know the runbook.
- Actual duration meets RTO.
- Recovered data meets RPO.
- Dependent systems can reconnect after cutover.

Cadence depends on criticality, rate of change, and organizational policy. Critical systems may drill restores monthly or upon major backup strategy changes; others may drill quarterly. What matters is a scheduled calendar with an owner, recorded evidence, and pass/fail criteria.

### 18.1. Drill Levels

| Level | Scope | Evidence |
|---|---|---|
| Backup verification | Check files, checksums, manifests, logs, and retention | Backup job reports |
| Restore test | Restore to an isolated instance | Logs, duration, and consistency results |
| Application recovery | Boot application against restored database | Smoke tests, privileges, and business outcomes |
| PITR exercise | Recover to a specific timestamp | Recovery target, log chain, and reconciled data |
| Full DR exercise | Recover database, apps, secrets, network, and traffic | Measured RTO/RPO and drill report |

A test that merely checks whether a backup file exists is the lowest tier and never replaces an actual restore test.

## 19. Sample Drill Scenario: Recovering from a Faulty Migration

Suppose a release deployed a changeset that accidentally dropped a column still used by an older application version. The application begins throwing read/write errors.

### Phase A — Response

1. Halt rollout and block other migration pipelines.
2. Assess which applications still use the dropped column.
3. Isolate write paths that could worsen the state.
4. Preserve deploy logs, artifacts, DATABASECHANGELOG, and migration timestamps.
5. Determine whether a forward fix is viable or data recovery is required.

### Phase B — Test Restore

1. Select a recovery point prior to the faulty changeset.
2. Restore backup and logs to an isolated instance.
3. Verify the column, data, indexes/constraints, and DATABASECHANGELOG.
4. Run Liquibase `validate`/`status` with the recovery-point artifact.
5. Start the compatible application version.
6. Run smoke tests and data reconciliation.

### Phase C — Transaction Reconciliation

1. Identify transactions created after the recovery point.
2. Cross-check against event logs, payment providers, or business sources.
3. Reconstruct valid transactions via idempotent workflows if possible.
4. Confirm no unintended duplicates or data loss occur.

### Phase D — Cutover and Learning

1. DBA and incident commander confirm recovery criteria are met.
2. Point the application to the recovered instance.
3. Monitor error rates, latency, background jobs, and business reconciliation.
4. Record actual RPO/RTO.
5. Create action items to fix the changeset, add tests, and update the runbook.

Drills do not exist to prove every incident requires a rollback. They help teams learn when restoring is right and when a forward fix carries lower risk.

## 20. PITR Drill and RPO Verification

A PITR drill should establish identifiable transaction markers:

1. Write a set of test-ID transactions before the backup checkpoint.
2. Take a base backup.
3. Continue writing transactions with clear timestamps/IDs.
4. Wait for log archives/backups to ship to storage.
5. Introduce an intentional destructive change in the test environment.
6. Restore to the moment right before that change.
7. Verify pre-target transactions exist and post-target transactions are absent as expected.
8. Measure the data-loss window relative to the incident time and compare against RPO.

Use dedicated test data and an isolated environment. Never perform intentional destructive actions on production for a drill.

Actual RPO must be measured from the timestamp of the last recoverable transaction—not from when the backup job started or finished.

## 21. Measuring RTO and Bottlenecks

Actual RTO comprises multiple intervals:

| Phase | Example Bottlenecks |
|---|---|
| Detection and decision | Slow alerts, missing owner, unclear approval authority |
| Infrastructure provisioning | Insufficient quota, storage, networking, or instances |
| Backup retrieval | Backup in another region, blocked permissions, or network limits |
| Data restore | Huge database, slow I/O, lack of parallelism |
| Log replay/PITR | Long log chains, missing archives, or slow replay |
| Verification | Missing consistency scripts or business criteria |
| Cutover | DNS, connection pools, secrets, or replication |
| Service stabilization | Cache warm-up, background jobs, consumers, and monitoring |

Measure every phase to know where to optimize. If restoring takes 15 minutes while decision-making and permission grants take 90 minutes, buying faster storage will not fix RTO.

## 22. Managing the Backup Catalog and Evidence

Every backup should carry a manifest or metadata enabling operators to identify:

- Source database/cluster and environment.
- DBMS, version, and backup tool.
- Start/end timestamps and snapshot/LSN/SCN if available.
- Backup type and object scope.
- Backup chain/dependencies needed for restore.
- Checksum, size, and encryption status.
- Retention expiration and copy locations.
- Changelog commit/artifact nearest the backup time.
- Latest restore test result.

Never put secrets or credentials inside manifests. Protect manifests because they reveal backup locations and recovery architecture to attackers.

Store the catalog in a separate failure domain from the primary database. If the catalog is lost, the team still needs a way to locate backups and reconstruct log ordering from protected metadata.

## 23. Recovering When Backups Are Corrupted or Missing

If a backup is corrupted, missing files, or has a broken log chain:

1. Mark the backup ineligible for recovery.
2. Do not delete older valid backups.
3. Check copies in another region/account.
4. Identify the latest usable full/base backup.
5. Verify the log chain from that base to the recovery target.
6. If necessary, select an older recovery point and assess actual RPO.
7. Take a fresh backup once the service stabilizes.
8. Investigate the root cause of corruption/loss and fix monitoring/retention.

Never stitch logs from disjoint chains if the DBMS requires a contiguous sequence. Use the DBMS's native backup-chain verification and recovery catalog tools.

## 24. Concise Recovery Runbook

**Activation**
- Record incident ID, database, environment, and incident commander.
- Assess data/application impact.
- Halt writers and migration pipelines per plan.

**Select Recovery Source**
- Verify full/base backup.
- Verify incremental/differential and WAL/binlog/log backups.
- Choose recovery target and estimate RPO.
- Verify permissions, encryption keys, and catalog.

**Restore and Verify**
- Restore into an isolated instance.
- Replay logs to target.
- Run DBMS integrity checks.
- Inspect schema/data and DATABASECHANGELOG/LOCK.
- Use matching changelog artifact and run `validate`/`status`.
- Test application, roles, and business flows.

**Cutover**
- Reconcile transactions after the recovery point.
- Verify downstream systems and secrets.
- Approve traffic cutover.
- Monitor metrics/logs and retain the prior state per policy.

**Closure**
- Record actual RPO/RTO.
- Archive backup/restore evidence and decisions.
- Revoke temporary privileges.
- Update runbook and action items.

## 25. Backup Preparation and Drill Checklist

### Before Backup

- [ ] In-scope databases, schemas, clusters, and datasets identified.
- [ ] RPO/RTO agreed upon by business owners and operations.
- [ ] Backup type selected to match size, DBMS, and recovery targets.
- [ ] Consistent snapshot mechanism active while applications write.
- [ ] Concurrent DDL/migrations accounted for.
- [ ] Transaction logs/WAL/binlogs/archives enabled if PITR is required.
- [ ] Backups encrypted, least-privilege protected, and copied to another failure domain.
- [ ] Retention aligned with policy and data requirements.
- [ ] Manifest records DBMS/tool versions, timestamps, chain, and Liquibase artifact.
- [ ] Backup jobs have monitoring, alerts, and capacity checks.

### Before Restore

- [ ] Recovery point chosen with understood data-loss bounds.
- [ ] Full/base backup and entire log chain verified.
- [ ] Required encryption keys, catalog, permissions, and infrastructure ready.
- [ ] Restore environment isolated with zero unintended downstream effects.
- [ ] Pre-change state snapshot preserved where feasible.
- [ ] Matching changelog artifacts, SQL files, and Liquibase version ready.
- [ ] Plan in place for handling DATABASECHANGELOGLOCK and old sessions.

### After Restore

- [ ] DBMS completed recovery and passed integrity checks.
- [ ] Schema, data, owners, grants, and dependent objects verified.
- [ ] DATABASECHANGELOG matches schema at the recovery point.
- [ ] DATABASECHANGELOGLOCK verified, not blindly released.
- [ ] Liquibase `validate`/`status` executed with matching artifact.
- [ ] Application and critical business flows operational.
- [ ] Post-recovery-point transactions reconciled/replayed under control.
- [ ] Actual RPO/RTO recorded.
- [ ] Temporary credentials/privileges revoked.
- [ ] Drill report and action items archived.

## 26. Conclusion

Preparing backups and rehearsing recovery is a continuous operational capability. Teams must define RPO/RTO, choose suitable logical/physical/snapshot and log strategies, ensure consistent encrypted backups with isolated copies, and then test restores, measure duration, verify data, and prove applications can resume service.

With Liquibase, recovery must preserve consistency across **actual schema, DATABASECHANGELOG, DATABASECHANGELOGLOCK, and changelog artifacts** at the same recovery point. If these components drift to different timestamps, Liquibase may skip missing changes or attempt to re-run existing ones. Therefore, after any restore, reconcile history against schema/data before running `validate`, `status`, or `update`; never alter history to mask an inconsistent state.

Within the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, a rehearsed backup/restore workflow makes migrations recoverable, supports safe coordination across dev/test/production, and keeps services operating within committed RPO/RTO bounds.
