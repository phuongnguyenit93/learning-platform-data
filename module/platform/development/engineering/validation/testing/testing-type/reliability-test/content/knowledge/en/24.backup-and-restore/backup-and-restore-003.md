# Full Backups, Incremental Backups, and Dependency Chains

Full backups and incremental backups are two ways of creating data copies with different storage costs, execution times, and recovery requirements. A full backup captures the entire selected data scope at a given point in time. An incremental backup records only the changes since a previous backup point according to the tool's rules. Because incrementals typically rely on a base backup and subsequent change sets, these backups form a **dependency chain**. A missing or corrupted link can render all subsequent recovery points impossible to reconstruct.

In reliability testing, a backup strategy cannot be evaluated solely by whether a job finishes successfully or storage consumption drops. You must verify the complete dependency chain, data consistency, decryption keys, and usability of the catalog, while also performing an actual restore to measure recovery time and recoverable data points against RTO/RPO.

## 1. Full Backups and Incremental Backups

A **full backup** creates a copy of the entire dataset within the selected scope. It serves as a logically independent baseline point for starting a recovery. Full backups generally consume more read time, bandwidth, and storage space than a single incremental run, but the recovery structure is simpler because it does not require assembling multiple prior change sets.

An **incremental backup** stores changes occurring after a reference backup point. In the common incremental model, each run captures changes since the most recent backup, whether full or incremental. Consequently, recovering to a newer point in time requires the base full backup and every relevant incremental in exact order.

| Characteristic | Full Backup | Incremental Backup |
| --- | --- | --- |
| Data scope | All selected data | Changes relative to a reference point |
| Creation time | Usually longer for large datasets | Usually shorter when change volume is small |
| Size per run | Usually larger | Usually smaller |
| Restore dependencies | Requires a valid full backup and related metadata | Requires the base backup and all mandatory incrementals in the chain |
| Recovery complexity | Usually simpler | Higher due to locating, verifying, and applying multiple parts in order |
| Typical risks | Inconsistent job, corrupted or inaccessible full backup | Missing, corrupted, out-of-order, or incompatible link |

The terms "full" and "incremental" may be implemented differently across products. Some tools track changes at the file, block, page, or transaction log level; others produce a synthetic full by merging existing data. When planning, rely on the tool's actual semantics and metadata rather than assuming every incremental is created or applied the same way.

### Distinguishing Incremental and Differential

A differential backup stores changes since the most recent full backup, whereas a common incremental stores changes since the immediately preceding backup. Given a sequence with a full backup on Sunday and daily backups:

- Incremental: Monday's copy contains changes after the full; Tuesday's contains changes after Monday's incremental; Wednesday's contains changes after Tuesday's incremental.
- Differential: Monday's, Tuesday's, and Wednesday's copies all contain changes since Sunday's full backup.

Therefore, restoring from incrementals generally requires applying every link in order; restoring from differentials generally requires the full backup and the latest differential. Differentials can grow larger over time, whereas incrementals can create longer chains. Confirm the product's exact definition before writing the restore procedure.

## 2. Dependency Chain of a Recovery Point

A recovery point from incrementals is not a single file. It is the collection of components needed to reconstruct data state at a point in time. A simple chain can be represented as follows:

    Full F0
      |
      +--> Incremental I1
              |
              +--> Incremental I2
                      |
                      +--> Incremental I3
                              |
                              +--> Incremental I4

In this example, the recovery point based on I4 requires F0 and every mandatory incremental from I1 through I4. If I2 is deleted, corrupted, or undecryptable, I3 and I4 may still exist yet be insufficient to rebuild state along that chain.

Some systems can create multiple backup branches from the same base full, create new fulls, or merge incrementals. Actual dependency relationships must therefore be read from the tool's catalog or manifest. Do not infer ordering solely from filenames or timestamps.

### Information Needed for Each Link

The catalog or manifest should store at a minimum:

- Unique backup ID and backup type (full, incremental, differential, or log).
- ID of the base backup and ID of the parent backup referenced by the incremental.
- Sequence or order number, start/end timestamps, and covered data point.
- Data scope, database/schema/volume, or object set backed up.
- Format, tool version, schema version, or restore compatibility information.
- Size, checksum or hash, and verification status.
- Encryption details, key version, or key identifier needed for decryption.
- Storage location, redundant copies, retention status, and relationships to other recovery points.

Metadata must be protected at the same level as backup data. Having data files without the catalog, manifest, or decryption keys can still render a backup unusable.

## 3. Identifying the Recovery Point and Application Order

To recover a point from an incremental chain, the general procedure includes:

1. Select the recovery point and identify a valid base backup.
2. Read the catalog to obtain the complete list of mandatory incrementals and log components.
3. Verify each link exists, has accurate parent/child relationships, matching scope, and proper order.
4. Check checksums, readability, access permissions, and decryption keys before starting the restore.
5. Restore the base full into a clean target environment or controlled recovery area.
6. Apply each incremental in the order required by the tool; verify results after each stage if supported by the tool.
7. Apply transaction logs or journals if the goal is to recover to a finer-grained point in time.
8. Complete recovery, bring up services in sequence, and verify data along with business invariants.

Application order is mandatory. Never skip an incremental merely because of small size or close timestamps. If a backup has an unknown status, investigate and re-verify the chain before using it as a recovery point.

For databases supporting point-in-time recovery (PITR), full and incremental backups may only be part of the chain. Continuous transaction logs, write-ahead logs, archive logs, or journals from the baseline point to the target timestamp are required. A single missing log segment can limit the recovery point even if both full and incrementals are readable. Verify log sequence rules, checkpoints, and continuity against the database management system's documentation.

## 4. Backup Consistency

Backups that read data while the application is still writing may capture different parts of the data at different moments. Therefore, a technically successful backup does not guarantee a business-consistent data point.

Common consistency levels:

- **Crash-consistent:** data equivalent to the state after a power loss or sudden halt; the target system may need to run log recovery at startup.
- **Application-consistent:** the application or related service is brought into a backup-ready state, such as flushing buffers, pausing writes, or invoking freeze/thaw mechanisms.
- **Transactionally consistent:** data is captured at a committed transaction boundary or consistent snapshot, ensuring transactions are fully reflected according to system rules.

Not every workload requires halting writes during backup. Databases may provide native snapshots or online backup mechanisms. What matters is understanding the consistency guarantees of the method in use and verifying the data after restore.

In distributed systems, components may be backed up at different times. Define consistency boundaries across databases, object storage, queues, and other services. If an order is saved in the database while its attachment or event message was not backed up at the same point, restore may produce an unsynchronized state. Coordinated snapshots, shared checkpoints, or post-recovery reconciliation procedures may be required.

## 5. Organizing the Full and Incremental Schedule

A backup schedule is a trade-off among backup creation time, storage capacity, chain length, and restore duration. A simple example creates periodic fulls with incrementals between them:

| Point | Backup | Dependencies |
| --- | --- | --- |
| Sunday 00:00 | Full F0 | No prior backup dependency |
| Monday 00:00 | Incremental I1 | F0 |
| Tuesday 00:00 | Incremental I2 | F0 and I1 |
| Wednesday 00:00 | Incremental I3 | F0, I1, and I2 |
| Thursday 00:00 | Incremental I4 | F0, I1, I2, and I3 |
| Next Sunday 00:00 | Full F1 | Establishes a new base for the next chain |

This is an illustrative example under a prior-run-dependent incremental model. Actual schedules must consider data change rate, backup windows, source load, network limits, and recovery objectives. Running fulls too often can impose heavy read load; running fulls too infrequently can create long incremental chains and lengthen restore times.

When choosing a schedule, consider:

- Hourly/daily data change rate and storage growth volume.
- Whether full and incremental backups can finish within allowed windows.
- What chain restoration and application times RTO permits.
- Required RPO and the interval between backups as well as log backups.
- Time needed to verify integrity, catalogs, and encryption keys.
- Retention duration and safe deletion of expired chains.

## 6. Retention Must Preserve Dependency Chains

Retention policies cannot delete individual backup files independently if remaining files depend on them. For example, if I1, I2, and I3 all require F0, deleting F0 while keeping those incrementals creates unrecoverable recovery points.

Before deleting a backup, the system must determine:

1. Which recovery points still within retention use that backup as a base.
2. Whether a newer full or synthetic full replaces those dependencies.
3. Whether the catalog and metadata of the new chain have been verified before deleting the old chain.
4. Whether copies in other storage locations share the same dependency relationships and deletion policies.
5. Whether encryption keys are still required for retained backups.

A safe retention workflow can mark valid recovery points, traverse the dependency graph backward from those points to identify every component that must be kept, and delete only unreferenced objects. Cleanup must be idempotent and log deleted objects. If relationship metadata is missing or inconsistent, halt automatic deletion and require reconciliation.

## 7. Failures That Break a Backup Chain

A chain can be broken even when dashboards show the latest job succeeded. Scenarios to test include:

- An incremental is missing, accidentally deleted, or incompletely uploaded.
- Checksum mismatch due to storage errors, transit errors, or data corruption.
- Manifest points to the wrong parent backup or wrong data scope.
- Backup was created by a tool or schema version incompatible with the restore environment.
- Encryption key was lost, permissions expired, or rotation occurred without retaining older key versions.
- Catalog is corrupted or catalog replicas are out of sync with backup data.
- Transaction logs contain gaps, are out of order, or lack sufficient logs to reach the required recovery point.
- Retention deleted a base full or logs still depended on by retained recovery points.
- Backups exist only in the same failure domain as the source system or an administrative account is compromised.

Verify integrity using checksums, manifest validation, readability checks, and test restores. A valid checksum only proves data matches the recorded checksum; it does not prove backup contents are consistent or usable by the application after restore.

## 8. Testing Chain-Based Backups and Restores

A complete test must verify both backup creation and data reconstruction.

### Testing Backup Creation

1. Record the data scope, application version, source state, and start timestamp.
2. Take a full backup; confirm job completion, base ID in the catalog, and recorded checksums.
3. Generate identifiable data changes, including record inserts, updates, and deletes.
4. Take scheduled incrementals; verify each incremental references the exact preceding point per tool rules.
5. Generate additional changes across related data groups and continue backing up.
6. Verify the catalog, sizes, checksums, logs, access permissions, and decryption capability.
7. Simulate job failure or upload interruption in a test environment; verify incomplete backups are not marked as valid recovery points.

### Testing Restore

1. Select a specific recovery point and build the dependency list from the catalog.
2. Verify all required components and keys are accessible.
3. Restore the full backup into an independent environment without overwriting production data.
4. Apply incrementals in exact order; record duration and results at each stage.
5. Apply logs if recovery to a specific point in time is needed.
6. Run structural checks, record counts, checksums, and business invariants.
7. Start the application in test mode, run queries or test transactions, and verify required functions.
8. Record the timestamp when the service reaches serving state and the latest consistently recovered data point.

Never substitute a passing backup check for a restore test. Only an actual restore uncovers many issues with dependency chains, permissions, keys, formats, catalogs, and data usability.

## 9. Example: Recovering from Full and Incremental Backups

Suppose a system has full F0 on Sunday at 00:00 and incrementals I1, I2, I3, and I4 created at the start of each day from Monday through Thursday. The goal is to recover data to Thursday 15:00.

The procedure could be:

1. Check F0 and confirm the backup scope is accurate.
2. Verify I1 through I4 are present, have valid checksums, and link properly in the chain.
3. Restore F0.
4. Apply I1, I2, I3, and I4 in order.
5. If the system has continuous log backups, apply logs from the point after I4 up to 15:00 per DBMS rules.
6. Complete recovery and reconcile data at the target timestamp.

If I2 is missing or corrupted under a sequential incremental model, you cannot simply skip I2 and apply I3 and I4. You must locate an intact alternative chain, such as another full backup, a valid replica, or another verified recovery procedure. If none exists, Thursday's recovery point is unavailable, and an earlier point with a complete chain must be chosen.

This example also shows that the most recent recovery point in time is not necessarily recoverable. RPO must be calculated from the latest consistent data point that can be successfully restored, not merely from the timestamp of the newest backup file.

## 10. Measuring RTO and RPO from Restore Results

**RTO (Recovery Time Objective)** is the maximum outage duration the organization targets for restoring a service to an acceptable operating level. **RPO (Recovery Point Objective)** is the maximum acceptable data loss, expressed as the time span from the incident timestamp to the latest consistent data point that can be recovered.

During a drill, record the following milestones:

- Timestamp of the simulated incident or requested recovery time.
- Timestamp when restore begins.
- Timestamp when the full and final incremental are applied.
- Timestamp when log recovery finishes.
- Timestamp when data and business invariant checks finish.
- Timestamp when the service meets serving-readiness criteria.

Example: an incident is simulated at 14:00. The latest consistent recoverable data point is 13:52; the service passes checks and is ready to serve at 14:35. Measured RPO is 8 minutes, and measured RTO is 35 minutes. If targets are RPO at most 10 minutes and RTO at most 45 minutes, the drill meets both targets when all data and functional checks pass.

Do not stop the RTO clock as soon as the restore command exits if the service cannot yet serve traffic. Time spent checking data, starting dependencies, syncing replicas, and verifying business functionality can all fall within recovery time as defined by the organization. Agree on start and end markers before the drill.

## 11. Protecting Backups and Independent Recoverability

Backups must remain usable when the source environment fails or is compromised. Evaluate:

- Whether copies exist in another failure domain, separate account, or administrative boundary.
- Whether backup delete and modify permissions are restricted; whether immutability or object lock mechanisms are in place if tamper/deletion protection is required.
- Whether data and catalogs are encrypted; whether keys and key recovery procedures are protected, backed up, and tested separately.
- Whether repository access credentials remain usable in a scenario where the identity system or source account is lost.
- Whether target bandwidth and capacity are sufficient to restore within RTO.
- Whether tool versions and procedure docs are available in a recovery environment independent of the source.

Storage or cloud snapshots can be helpful, but they are not automatically equivalent to an independent backup. If snapshots share the same account, failure domain, or delete permissions with the source, an administrative incident can impact both. Understand the exact independence and consistency guarantees of the snapshot method used.

## 12. Evidence to Retain

An auditable backup/restore report should include:

- Scope, data sources, application version, and backup tool.
- Backup IDs, backup types, parent/child relationships, and covered data points.
- Timestamps, durations, sizes, checksums, and verification results for every link.
- Catalog/manifest, encryption key status, and access permissions.
- Restore sequence, step timings, error logs, and retries.
- Structural, record count, checksum, and business invariant check results.
- Latest consistently recovered data point, measured RPO, and measured RTO.
- Missing/corrupted chains, recovery point limitations, and remediation actions.

Store evidence by Experiment ID or drill code to link backup jobs, restore jobs, logs, and reconciliation outputs. Avoid saving only dashboard screenshots or a "Success" status; retain metadata and reproducible verification results.

## 13. Full and Incremental Chain Testing Checklist

- [ ] Full backup has a clear scope, is consistent, and has a catalog/manifest.
- [ ] Each incremental references the proper parent backup or baseline per tool rules.
- [ ] The chain has all links in proper order for the chosen recovery point.
- [ ] Checksums, readability, access permissions, and decryption keys are verified.
- [ ] Associated transaction logs or journals have no gaps if PITR is required.
- [ ] Retention preserves all components still depended upon by valid recovery points.
- [ ] Actual restore into an independent environment was performed using the full and all required incrementals.
- [ ] Data, transactions, and business invariants were reconciled post-restore.
- [ ] RTO/RPO were measured against agreed start/end markers and consistent data points.
- [ ] Evidence is sufficient for another person to repeat the procedure and understand limitations.

Full backups provide a baseline for recovery; incrementals reduce the data volume backed up per run while creating dependency chains that must be preserved. A reliable strategy must properly manage relationships among backups, protect data and metadata, enforce chain-aware retention, and regularly execute real restores to prove recovery points are usable and meet RTO/RPO targets.
