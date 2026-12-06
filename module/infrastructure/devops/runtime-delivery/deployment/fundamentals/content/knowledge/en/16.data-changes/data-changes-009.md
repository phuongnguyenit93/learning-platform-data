# Why Having Backups Does Not Mean Instantaneous Rollback

A backup is a copy of data stored for recovery when original data is lost, corrupted, or no longer trustworthy. A rollback is the act of returning an application, configuration, or data state to an earlier state. The two concepts are related, yet not equivalent. Having a good backup does not mean operations teams can bring the system back to an old state instantaneously, nor does it guarantee every transaction occurring after the backup timestamp can be preserved.

Restoring from a backup typically requires provisioning a database or volume, loading data, replaying transaction logs, checking consistency, adjusting connections, and shifting traffic. This process can take minutes or hours depending on data volume, infrastructure, transfer speeds, and verification procedures. Meanwhile, rolling back an application release may only require routing traffic back to the previous version, yet remains unsafe if the new version altered schemas or wrote data in a format the old version cannot understand.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, backups should be treated as part of data recoverability and disaster recovery. Post-release rollback decisions must weigh application state, schema, written data, recovery points, and impact on user transactions. Never assume that redeploying an older version automatically undoes data changes.

## 1. Backups and Rollbacks Solve Different Problems

**Backup** creates a recovery point or set of recovery points. It helps restore data after incidents such as accidental deletion, hardware failure, data corruption, malware, or destructive migrations.

**Rollback** shifts live state back to a previously known version or state. In application deployments, rollback may involve:

- Routing traffic from the new version back to the previous version.
- Reverting configuration or feature flags.
- Redeploying a previously released artifact.
- Reversing a migration if it was designed to reverse safely.
- Restoring data from backups or point-in-time recovery when needed.

A rollback might not need a backup restore if data remains compatible and the bug sits solely in code or config. Conversely, if data was deleted or miswritten, shifting traffic back to old code cannot restore that data. A separate data recovery workflow is needed then.

| Aspect | Backup | Rollback |
|---|---|---|
| Goal | Provide a data source for recovery | Return to a previous version/state |
| Timing | Created before or during operations | Executed after deciding to revert |
| Inputs | Snapshots, dumps, transaction logs, metadata | Old artifacts, old configs, migrations, or data plans |
| Duration | Can be slow due to restore and verification | Can be fast if only changing traffic or artifacts |
| Data impact | Can replace current data with recovery-point data | May leave data unchanged or require separate data steps |
| Risks | Losing post-recovery-point changes, missing backups, or restore failures | Old version incompatible with new schema/data |

Backup is a recovery capability; rollback is a decision and a sequence of actions. Backups can support rollbacks, yet the backup file itself does not perform the reversal.

## 2. Why Is Restoring Not Instantaneous?

Backups are usually stored separately from the live serving system. To use one, the platform must perform several steps:

1. Identify the right backup and recovery point.
2. Verify the backup is complete, readable, and belongs to the correct database/volume.
3. Provision target infrastructure or storage capacity.
4. Create the recovery database, volume, or environment.
5. Transfer or decompress the data.
6. Load the snapshot or dump.
7. Replay transaction logs if needed to reach the target timestamp.
8. Verify integrity, schemas, and data constraints.
9. Verify permissions, encryption keys, secrets, and downstream connections.
10. Perform cutover, pointing applications to the recovered data.
11. Monitor errors and verify business behavior post-switch.

Restore duration depends on size, backup format, storage throughput, network speed, transaction log volume, compute provisioning speed, and verification time. A multi-terabyte database may take hours to reload even when the backup file is ready.

If backups reside in the same account, failure zone, or storage system as the original data, a broad outage can wipe out both. Having a copy does not mean it is accessible while the primary system is failing.

## 3. RPO and RTO: Measuring Acceptable Data Loss and Recovery Time

Two standard metrics in backup and disaster recovery planning:

- **RPO (Recovery Point Objective):** the maximum amount of data loss acceptable, measured as time between the recovery point and the incident.
- **RTO (Recovery Time Objective):** the target time to restore service to an acceptable operating level.

For example, an RPO of 15 minutes means the organization tolerates losing up to roughly 15 minutes of data under the defined scenario. An RTO of 2 hours means the goal is restoring service within 2 hours after incident confirmation. These are targets that must be proven via drills—not guarantees simply because backup schedules exist.

RPO and RTO differ:

| Metric | Question | Influencing Factors |
|---|---|---|
| RPO | How much data can be lost? | Backup frequency, transaction log shipping, replication, and detection time |
| RTO | How long can the service be down? | Restore speed, infrastructure capacity, verification procedures, and cutover |

Daily backups may meet a 24-hour RPO if backups succeed and restore to the exact point. They cannot meet a 15-minute RPO without transaction logs or supplementary recovery mechanisms.

A 5-hour restore procedure cannot meet a 1-hour RTO even if backups run every minute. Lowering RTO may require standby environments, fast-restore snapshots, automation, preloaded data, or failover architectures.

## 4. Backup Types and Their Limitations

### Full Backup

Backs up the entire selected data scope at execution time. Restoring is generally simpler because one complete copy exists, yet creating it consumes significant space and time.

### Incremental Backup

Stores only changes since the most recent backup per tool rules. Saves space and creation time, yet restoring may require the full backup plus the entire chain of incremental backups. If any link in the chain is missing or corrupt, recovery can fail.

### Differential Backup

Stores changes since the most recent full backup. Restoring usually requires the full backup and the corresponding differential. Differential size grows steadily until the next full backup.

### Snapshot

Captures the state of a volume, disk, or storage system at a point in time via platform mechanisms. Snapshots create quickly using copy-on-write or metadata, yet not all snapshots are fully independent of underlying storage. Some are merely references to shared data blocks.

### Transaction Log Backup / Continuous Archiving

Stores transaction logs or WAL/binlogs so changes can be replayed after a base backup. This enables point-in-time recovery, yet requires a continuous, properly ordered log chain.

Each type has distinct characteristics. Know clearly whether a backup covers databases, files, objects, configs, secret metadata, or just a single volume. A database backup does not automatically include user files in object storage; a disk snapshot does not automatically guarantee the database is in a business-consistent state.

## 5. Fast Snapshots Do Not Mean Fast Restores

Snapshots can complete in seconds or minutes because the system only saves metadata and changed blocks. Yet snapshot creation speed says nothing about recovery speed.

During a restore, the platform may need to:

- Provision a new volume from the snapshot.
- Hydrate data blocks via copy or lazy loading.
- Fetch blocks from remote storage while the application starts up.
- Replay filesystem or database recovery logs.
- Inspect and repair data structures.
- Attach volumes to new workloads and update access permissions.

Some systems support instant clones or rapid recovery to boot quickly from snapshots, yet initial performance can be degraded as blocks hydrate on demand. Test realistic workloads and determine when data is fully hydrated.

Furthermore, a snapshot taken while a database is running may only be crash-consistent. To achieve an application-consistent snapshot, the system must coordinate with the database or filesystem to flush buffers and bring transactions to a valid state. Understand the exact consistency level the provider guarantees.

## 6. Point-in-Time Recovery Is Not an Undo Button

Point-in-time recovery (PITR) lets you restore a database to a specific timestamp within the window covered by intact base backups and transaction logs.

For example, a migration runs at 14:05 and accidentally deletes data. If the system has a base backup and continuous transaction logs, you can spin up a recovered database at 14:04:59 or right before the faulty operation.

However, PITR typically creates a separate recovered database instance. The team must:

1. Pick the exact recovery timestamp.
2. Provision a new database/instance from the base backup.
3. Replay logs up to the chosen timestamp.
4. Verify data and constraints.
5. Compare against the current database to see what data would be lost.
6. Decide on cutover, extracting needed rows, or selective merging.

PITR does not automatically know which transactions were valid and which should be discarded. Restoring the whole database to before the migration also wipes out valid transactions committed after that timestamp. Those may need reconstruction from event logs, reconciliation, or business workflows.

Thus, PITR is a recovery-point selection tool; it does not automatically provide a safe undo transaction for all subsequent data.

## 7. Backups Must Be Data- and Time-Consistent

An application may write data across multiple systems: databases, object storage, message brokers, search indexes, and caches. Backing up only the database at one moment while files or messages are written at different moments can leave restored data mismatched.

For example:

- The database writes an order record.
- The application uploads an invoice to object storage.
- An event is published to a broker for another service to process.

If the database backup occurred after writing the order while object storage backup lacked the invoice, the restored database contains orders pointing to missing files. If messages were already processed by consumers while the database restored to an earlier point, events may require replay or reconciliation.

Define the consistency level required:

- **Crash-consistent:** data matches the state after a sudden crash; database crash recovery may be needed.
- **Application-consistent:** application or database coordinates to capture a cleaner state.
- **Transaction-consistent:** transactions align to consistent boundaries.
- **Cross-system consistency:** multiple systems are snapshotted or checkpointed under a coordinated workflow.

Not every system supports simultaneous snapshots across multiple services. Write quiescing, checkpoints, event logs, or reconciliation workflows may be needed to restore business consistency.

## 8. Why Can't Backups Automatically Reverse Migrations?

Migrations can alter schemas and data:

- Dropping columns or tables.
- Merging multiple records.
- Normalizing or transforming values.
- Changing types, units, or encodings.
- Deriving values from old data.
- Deleting duplicate or invalid rows.

Once a migration runs and the application continues writing new data, restoring a pre-migration backup returns the database to its old state while wiping out valid data created after the backup. That is not "reversing only the migration"; it replaces current data state with an earlier snapshot.

For example, a backup runs at 10:00. The migration runs at 10:05. Users place 500 orders between 10:00 and 10:30. Restoring the whole database to 10:00 erases those 500 orders from the recovered copy. The team must determine whether they can be replayed, extracted, or recreated before cutting over.

For schema changes, prefer phased compatible migrations like expand-and-contract:

1. Add new structures while keeping old code operational.
2. Deploy code able to read both old and new structures.
3. Migrate data or dual-write under clear rules.
4. Verify all consumers use the new structure.
5. Stop using the old structure.
6. Drop the old structure in a separate release once the required rollback window expires.

This reduces the need to restore the entire database just to revert code.

## 9. Application Rollback Can Make New Data Unreadable

Suppose version 2 changes a field from a string to a JSON structure. After release, version 2 writes thousands of records in the new format. Rolling the binary back to version 1 can leave old code unable to read those records.

A successful artifact rollback does not mean the service works properly. Issues can include:

- Deserialization failures when reading new data.
- Old consumers failing to parse new events.
- Migrations having dropped fields required by old code.
- Old versions overwriting or stripping new information.
- Background jobs re-running and processing data under old assumptions.
- Caches holding incompatible formats.

Before deploying, verify rollback compatibility: can the old version run against the schema and data created by the new version? If not, prepare a forward-fix plan or a reverse migration tested on a data copy.

Safe rollbacks usually rely on preserving compatibility across the rollout and rollback window. Never treat retaining an old artifact as proof that it can run safely against current data.

## 10. Replication Is Not Backup

Replication maintains data copies across nodes or regions to boost availability and speed up failover. However, bad operations replicate straight to replicas.

Examples:

- An accidental `DELETE` replicates to standbys.
- A corrupting data migration propagates to replicas.
- Ransomware-encrypted files sync to the secondary region.
- A logic bug writing bad data replicates immediately.

Replication helps keep serving when a node fails, yet does not necessarily preserve pre-error data versions. Backups need history, retention, and the ability to recover to a point before the incident.

| Mechanism | Primary Goal | Limitations |
|---|---|---|
| Replication | Availability and failover | Also replicates deletions and corruption |
| Backup | Recovering data at a saved point | Restores can be slow and lose post-backup changes |
| Snapshots/versioning | Retaining storage states or versions | Depends on retention, consistency, and restore method |
| PITR | Recovering to a timestamp within log window | Requires continuous logs and cutover procedures |
| Export/archive | Storing data in an independent format | May require time to import and transform |

A sound recovery architecture combines replication for availability with independent backups to recover from logic errors or data loss.

## 11. Isolating Backups from the Same Failure Domain

Backups must be protected from incidents affecting the primary system:

- Store copies in a separate account, subscription, or project.
- Use a separate geographic region or failure domain when recovery requirements demand it.
- Enable immutability or retention locks where appropriate.
- Restrict permissions to delete or modify backups.
- Use a dedicated identity for backup jobs.
- Encrypt data and manage encryption keys independently, with key recovery procedures.
- Monitor backup jobs, storage usage, retention, and sync errors.
- Test backup accessibility under account-loss or region-loss scenarios.
- Protect catalogs, manifests, and metadata needed to locate the right backup.

Encrypting backups without recoverable encryption keys renders data unreadable. Store keys and emergency access procedures safely, separated from everyday operational privileges.

Immutability must also be verified against actual policies: lock durations, bypass permissions, account scope, and post-retention deletion behavior. Never assume an "immutable" label shields every copy from all administrative privileges.

## 12. Untested Backups Are Not Recovery Evidence

A backup job reporting success only proves backup creation met the tool's criteria. It does not prove the backup can restore cleanly or that restored data meets business requirements.

A restore testing program should:

1. Select representative backups across different days and backup types.
2. Spin up an isolated recovery environment.
3. Restore following the exact intended runbook.
4. Verify the database opens and log recovery finishes.
5. Check row counts, constraints, indexes, and schemas.
6. Run business queries or smoke tests.
7. Verify permissions, secrets, encryption keys, and connections.
8. Measure elapsed time from start until data is ready.
9. Record errors, manual steps, and bottlenecks.
10. Update actual RTO/RPO figures and runbooks.

Test full backups, incremental/differential backups, and PITR if those mechanisms are used. For multi-system data, rehearse coordinated recovery and cross-system reconciliation.

Restore tests must run in isolated environments so they never overwrite production databases or trigger real notifications, payments, or messages. Restored data must be protected with the same controls as production data.

## 13. Choosing Between Full Restore, Selective Recovery, and Forward-Fix

Not every data error requires restoring the whole database. Three options are commonly weighed:

| Option | When Appropriate | Risks / Effort |
|---|---|---|
| Full restore/PITR | Widespread corruption needing a clean consistent point | Loses post-recovery-point changes; requires cutover and reconciliation |
| Selective recovery | Only one table, record group, or object set affected | Requires careful merging without overwriting valid data |
| Forward-fix/compensation | Wrong state can be identified and fixed with new logic | Requires full impact understanding and tested compensating actions |

**Full restore** fits when the whole database is corrupted or untrustworthy. However, if only a subset of rows was misupdated, a full restore can wipe out many valid transactions.

**Selective recovery** restores backups into a temporary database, extracts needed rows, and merges them into production. This reduces data loss, yet requires careful handling of keys, relationships, conflicts, and transactions.

**Forward-fix** corrects current data via controlled migrations or repair commands. It fits when the scope of divergence is known and existing data remains trustworthy. Keep audit logs, test on copies, and ensure idempotency or reconciliation.

## 14. Compensating Transactions Differ from Backup Restores

In business systems, operations may have caused side effects outside the database: charging payments, sending emails, issuing invoices, or shipping goods. Restoring the database to before the operation does not reverse those side effects.

For example, the database restores to before payment, yet the payment gateway already captured the charge. The system shows an unpaid order while money was deducted. A compensating business action such as a refund or provider reconciliation is required.

A compensating transaction is a new business action designed to offset the impact of an earlier action. It is not always an exact mathematical inverse and may require approvals, audits, or user notifications.

A controlled compensation flow requires:

- Identifying the original transaction and its actual state in external systems.
- Using idempotency keys or reference IDs to prevent duplicate compensation.
- Executing compensation through official APIs/business flows.
- Linking the compensating transaction to the original transaction.
- Reconciling results with external systems.
- Never erasing history to pretend the original action never happened.

Backups recover stored data; compensating transactions resolve business consequences that already occurred.

## 15. Decision Flow When a Deployment Corrupts Data

When a post-release defect is found, do not rush to restore backups. First isolate and assess:

1. Is the defect in code, config, schema, or written data?
2. When did the affected window start?
3. Can bad writes be halted via feature flags, traffic switches, or pausing consumers?
4. Is the old version compatible with the current schema and data?
5. Is there a safe reverse migration, or is a forward-fix needed?
6. When was the last backup, and do PITR logs cover the target timestamp?
7. Which valid transactions would a restore discard?
8. Can selective recovery or event replay preserve new data?
9. Which external side effects need reconciliation or compensation?
10. Who approves cutover, and what are the post-recovery verification criteria?

A runbook may branch as follows:

- If the bug affects UI only or logic without mutating data, rolling back artifacts/flags may suffice.
- If the schema stays compatible and only part of the code broke, roll back code and forward-fix.
- If data was miswritten within an identifiable scope, prefer selective recovery or a data-repair migration.
- If data is widely corrupted, use PITR/restore to a chosen point, then reconcile and cut over.
- If external side effects occurred, execute separate compensation or reconciliation.

## 16. Example: Migration Accidentally Deletes Data

Suppose a migration at 14:05 deletes records deemed expired. Post-release, the team discovers a faulty filter deleted active customer data. The database has a 13:00 backup and continuous transaction logs up to the present.

A recovery workflow might be:

1. Stop jobs or code still deleting data.
2. Preserve the current database for investigation and evidence.
3. Spin up a separate recovered instance from the 13:00 backup and replay logs to 14:04:59.
4. Identify the erroneously deleted records in the recovered instance.
5. Check whether any of those records received valid updates after 14:05.
6. Extract the records needing restoration and their related rows.
7. Selectively merge into the live database via a transactional, audited, idempotent script.
8. Reconcile record counts, foreign keys, and business metrics.
9. Deploy a fixed migration filter and add regression tests.
10. Monitor afterward, document root cause, and update runbooks.

If selective recovery cannot be performed safely, the team may have to cut over to the PITR database and recreate valid post-recovery-point transactions from event logs, exports, or business reconciliation. This is data recovery work—not a simple rollback.

## 17. Designing Recoverable Migrations

Before deploying high-impact migrations, design detection and recovery upfront:

- Test the migration on representative data and measure duration.
- Estimate locks, I/O, transaction logs, and generated storage.
- Split large migrations into checkpointed batches.
- Use idempotent conditions to support resuming after interruption.
- Record pre/post row counts and appropriate checksums or statistics.
- Keep schemas compatible with old application versions during the rollback window.
- Align backup/PITR checkpoints with RPO/RTO and test restores.
- Prepare forward-fixes or compensating actions.
- Define abort thresholds if affected row counts exceed expectations.
- Plan write freezes or maintenance windows if the migration requires them.

A migration having a "down" method does not mean it can recover data. For instance, adding a column easily rolls back by dropping the column; yet if the migration already moved data there or dropped another column, dropping it loses new data. For destructive migrations, down scripts often cannot recover deleted or transformed information.

## 18. Pre-Release Backup and Recovery Checklist

Regarding backups:

- [ ] Identified what data needs protection: databases, files, objects, queues, configs, and metadata.
- [ ] Scheduled backups and retention match requirements.
- [ ] Transaction logs/PITR exist if required by RPO.
- [ ] Backups reside outside the primary failure domain as required.
- [ ] Immutability or deletion restrictions are enabled where needed.
- [ ] Encryption keys and backup catalogs remain accessible during an incident.
- [ ] Backup jobs have alerting and completeness checks.

Regarding restore capability:

- [ ] Restores have been rehearsed in an isolated environment.
- [ ] Actual RTO is measured and RPO is confirmed.
- [ ] Schemas, constraints, indexes, and business data are verified post-restore.
- [ ] Log recovery and PITR timestamp selection procedures exist.
- [ ] Cutover, cutover rollback, and routing verification plans exist.
- [ ] Potential loss of post-backup data is understood.
- [ ] Selective recovery or data reconstruction procedures exist when needed.

Regarding deployment and migration:

- [ ] Compatibility between old code and new schema/data is evaluated.
- [ ] Migrations are tested on representative data.
- [ ] Abort thresholds and affected row monitoring are in place.
- [ ] Forward-fix or compensating transactions exist when rollback is unsafe.
- [ ] External side effects needing reconciliation are identified.
- [ ] Designated owner approves restores/cutovers.
- [ ] Runbooks detail actions, ordering, and success criteria.

## Conclusion

Backups provide a data recovery point; they do not automatically undo a deployment, a migration, or transactions occurring after the backup timestamp. Restoring takes time, infrastructure, transaction logs, consistency checks, and cutover decisions. RPO measures acceptable data loss, while RTO sets the target duration to restore service. Replication supports availability yet can replicate mistakes; PITR selects a recovery point yet does not merge newer transactions; compensating transactions address business side effects that restores cannot undo.

Before releasing data changes, test backups and restores, maintain schema compatibility across the rollback window, measure RPO/RTO, and prepare selective recovery or forward-fix plans. When incidents strike, scope the affected data and weigh valid transactions that would be lost before choosing to restore.
