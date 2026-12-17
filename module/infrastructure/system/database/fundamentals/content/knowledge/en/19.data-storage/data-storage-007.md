# Checkpoints and Crash Recovery Overview

> **Chapter:** Data Storage  
> **Scope:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrency, indexing, and principles for selecting, connecting, and operating data warehouses.

## 1. Why Do Databases Need Checkpoints and Recovery?

An e-commerce application may be processing thousands of transactions when the server loses power or the DBMS process crashes unexpectedly. Some changes have been committed, some transactions are still in flight, and many modified data pages in memory have not yet been written down to primary data files.

When the system restarts, the DBMS must answer critical questions:

- Which changes were persisted durably enough to keep?
- Which changes existed only in memory and may not have reached data files?
- Where in the log should the DBMS begin inspecting and replaying records?
- How does the database return to a consistent state after an abrupt process stop?
- If a drive or database host fails, how do you restore from a backup?
- Can you recover to a point in time right before a user accidentally deleted data?

Two foundational concepts answer these questions:

1. **Checkpoint:** a milestone in the DBMS's storage/recovery operation, tied to flushing dirty data pages to persistent storage and recording a recovery position in the log.
2. **Recovery:** the process by which the DBMS or operators use logs, on-disk data, and backups to bring the system back to a usable, consistent state aligned with recovery goals.

Checkpoints limit how much work crash recovery must inspect. Backups and archived logs allow recovering when storage data is lost, corrupted, or must be rolled back to an earlier point in time.

**A checkpoint is not a backup.** A checkpoint does not produce an independent copy of the database and does not protect against hardware storage loss.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of buffer caches, dirty pages, transaction logs, and checkpoints.
2. Describe write-ahead logging (WAL) and why logs must be persisted before corresponding data pages.
3. Distinguish checkpoints from commits, backups, replication, and snapshots.
4. Describe crash recovery at a high level and the role of checkpoints.
5. Distinguish crash recovery from recovery after storage failure or data loss.
6. Understand physical backups, logical backups, WAL archiving, and point-in-time recovery (PITR).
7. Interpret RPO/RTO targets and map them to backup/restore strategies.
8. Recognize causes of data loss and steps in restore verification.
9. Understand why an untested backup cannot be considered a verified recovery plan.

## 2. Data in Memory vs. Data on Persistent Storage

A DBMS does not necessarily write every row modification straight down to data files the instant an SQL statement finishes. For performance, it commonly uses a memory cache (*buffer cache* or *buffer pool*) holding data pages currently being read and modified.

### 2.1. Pages as the Unit of Data Management

Databases generally divide data into **pages/blocks** of a DBMS-defined size. One page can hold multiple rows or portions of data structures. When an application reads a row, the DBMS may load the page holding that row into memory.

Conceptual illustration:

```text
Data file on disk
+----------------------+
| Page 1               |
| Page 2               |
| Page 3               |
| ...                  |
+----------------------+
          |
          | Read page
          v
Buffer cache in RAM
+----------------------+
| Page 1 (clean)       |
| Page 2 (dirty)       |
| Page 3 (clean)       |
+----------------------+
```

A page loaded into cache and unmodified is considered *clean*. When the DBMS alters a page's contents in memory, it becomes a **dirty page**, meaning the RAM copy differs from the version recorded in primary data storage.

### 2.2. A Dirty Page Does Not Mean Data Is Lost

Suppose a transaction updates an order status from `PENDING` to `PAID`. The DBMS may update the corresponding page in the buffer cache and mark it dirty. At that moment, the data file on disk may still show `PENDING`.

This does not automatically mean the committed transaction lacks durability. The DBMS can write required log records to durable storage before acknowledging the commit, allowing it to reconstruct the change after a crash.

### 2.3. Two Types of Data to Distinguish

- **Data pages:** table/index pages storing structural database state.
- **Transaction logs / WAL:** sequences of records describing changes needed to recover or replicate state.

Data pages can be written later than when a transaction commits. Logs are the critical component bridging recoverability during that interval.

## 3. Write-Ahead Logging (WAL): Logging Before Data

**Write-ahead logging (WAL)** is the rule requiring necessary log records to be persisted durably before corresponding modified data pages are written to primary storage.

In PostgreSQL, WAL (Write-Ahead Log) records changes required to recover the database after failures and supports replication/archiving.

### 3.1. Conceptual Sequence

An update flow can be understood as:

1. A transaction modifies a page in the buffer cache.
2. The DBMS creates WAL records describing the modification.
3. When commit confirmation is required, necessary WAL records are flushed to persistent storage per configured commit mode.
4. The DBMS can acknowledge the commit to the client.
5. Dirty data pages can be flushed to data files later, such as by a background writer or checkpoint.

```mermaid
sequenceDiagram
    participant App as Application
    participant DB as DBMS
    participant RAM as Buffer cache
    participant WAL as WAL on storage
    participant Data as Data files
    App->>DB: UPDATE / COMMIT
    DB->>RAM: Modify page, mark dirty
    DB->>WAL: Write WAL record
    WAL-->>DB: WAL flushed per config
    DB-->>App: Acknowledge COMMIT
    Note over DB,Data: Data page writes can occur later
    DB->>Data: Flush dirty pages
```

This diagram illustrates the general principle, not every internal detail of specific DBMSs or commit modes.

### 3.2. Why Must Logs Be Written First?

Suppose a DBMS wrote a modified data page to disk before its corresponding WAL records were persisted. If power failed at that instant, the database could contain the new page without the log history needed for recovery. The DBMS would lack the information needed to validate or reconstruct consistent state.

WAL reverses the risk order: logs are secured first; data pages can follow later. If a crash happens before the new page flushes, recovery replays the log to reconstruct the change.

### 3.3. WAL and Commit Confirmation

When a DBMS acknowledges a commit under its configured durability mode, required transaction logs have been flushed per system guarantees. This allows committed transactions to survive crashes even when some dirty pages have not yet reached data files.

Settings such as synchronous commit, synchronous replication, and flush policies affect confirmation scope. Do not assume all systems share identical settings or that all storage hardware offers identical power-loss guarantees.

### 3.4. WAL Is Not a Standalone Backup

WAL contains recovery metadata in a DBMS-specific format, yet a WAL slice alone cannot replace a base backup. If all data files are lost and no valid base backup exists, logs alone are generally insufficient to rebuild the database.

Recovering from device loss typically requires:
- A valid **base backup**.
- Continuous WAL segments starting from the backup's start point.
- Metadata/configuration telling the DBMS how to replay logs.
- Tested storage infrastructure and restore procedures.

## 4. What Is a Checkpoint?

A **checkpoint** is a recovery milestone recorded by the DBMS after synchronizing relevant dirty pages to persistent storage and writing a checkpoint record to the log per product mechanics.

In PostgreSQL, a checkpoint:
- Writes required dirty buffers out to data files.
- Writes a checkpoint record into WAL.
- Identifies the WAL position where recovery must begin redo per checkpoint metadata.
- Helps manage WAL lifecycles because older log segments may no longer be needed for local crash recovery once conditions are met (though they may still be needed for archiving, replication, or backups).

A checkpoint is an **internal recovery milestone**, not an export operation creating an independent backup.

### 4.1. Illustrating a Checkpoint Cycle

```text
Time --------------------------------------------------------->

WAL:  [records ... R1 ... R2 ... R3 ... CHECKPOINT C1 ... R4 ...]
Data: [old pages]   [dirty pages flushed up to state C1]
                         |
                         +-- Checkpoint C1 records recovery point
```

If a crash occurs after C1, the DBMS can use the latest valid checkpoint to find where to start reading/replaying WAL instead of scanning history all the way back to database creation.

### 4.2. Checkpoints Do Not Necessarily Halt All Applications

Many DBMSs perform checkpoints concurrently while transactions continue executing. Page writes and checkpoints coordinate with WAL, buffer management, and concurrency control.

Checkpoints generate extra I/O, though DBMSs usually pace writes over time to avoid sudden I/O spikes. Exact behavior depends on the system, settings, and workload.

### 4.3. Checkpoints Differ from Commits

| Concept | Scope | Meaning |
|---|---|---|
| `COMMIT` | One transaction | Confirms transaction changes |
| `ROLLBACK` | One transaction | Aborts uncommitted transaction changes |
| `CHECKPOINT` | DBMS recovery state | Syncs pages and records a recovery milestone |
| `BACKUP` | A backed-up dataset | Creates a copy usable for restoration |
| `REPLICATION` | Multiple database copies / change streams | Maintains copies on other nodes via replication |

A transaction commit does not imply a checkpoint runs immediately afterward. Nor does a checkpoint mean all open transactions have committed.

## 5. Why Are Checkpoints Necessary for Crash Recovery?

Without checkpoints, the DBMS might have to read and process an enormous WAL span to locate recovery starting points. Checkpoints establish bounds narrowing the log range that must be inspected.

### 5.1. Recovery Starts from a Suitable Checkpoint

Upon detecting an unclean shutdown, the DBMS can:
1. Read metadata/control files to inspect shutdown state and locate a suitable checkpoint.
2. Locate the redo start position recorded in the checkpoint.
3. Read WAL from the required position.
4. Replay necessary changes onto data files/buffers.
5. Restore the database to a consistent state ready for access.

In PostgreSQL, recovery relies on WAL and checkpoints; it should not be oversimplified as “reading all transactions from the start and undoing each one” as described in some other systems' generic models.

### 5.2. What About Uncommitted Transactions?

A transaction may have written WAL records and modified pages before a crash without committing. After recovery completes, changes from uncommitted transactions are never visible as valid committed data.

MVCC visibility and transaction status tracking determine which tuple versions take effect. Never confuse “WAL contains records for a transaction” with “that transaction definitely committed.”

### 5.3. Checkpoints Do Not Eliminate the Need for WAL

A checkpoint does not make WAL obsolete. New modifications continue after a checkpoint; if a crash occurs later, the DBMS needs post-checkpoint WAL to recover changes not yet flushed to data files.

### 5.4. Full-Page Writes and Partially Written Pages

Power loss can strike mid-page-write, leaving a page on disk with only part of its new content. This is the risk of a *torn page* or partial-page write.

PostgreSQL provides full-page writes in WAL to protect page recovery when needed—for instance, logging the full page image on the first modification after a checkpoint per configuration. This allows recovering pages intact if a physical write is interrupted.

Review exact mechanics, WAL overhead, and settings for your DBMS version. Disabling protective settings without understanding the risks can compromise crash recoverability.

## 6. Checkpoints Too Frequent or Too Infrequent

Checkpoints incur I/O overhead. Poor tuning can raise write latency, storage pressure, or recovery duration.

### 6.1. Checkpoints Too Frequent

If checkpoints happen too often:
- The DBMS must flush dirty pages repeatedly.
- Creates I/O pressure and resource contention with active queries.
- Increases write traffic to data files.
- Can cause latency spikes under heavy write loads.
- Increases checkpoint processing overhead.

Frequent checkpoints do not automatically slow every system; actual impact depends on write speed, caches, storage hardware, and pacing.

### 6.2. Checkpoints Too Infrequent

If checkpoints are spaced too far apart:
- More WAL must be retained for crash recovery.
- Post-crash recovery must replay a longer WAL span.
- Startup recovery times lengthen.
- Required WAL disk space and storage pressure can increase depending on log management.

Longer checkpoint intervals reduce flush frequency at the trade-off of longer recovery work after a crash.

### 6.3. Common PostgreSQL Settings

Related parameters:
- `checkpoint_timeout`: maximum time between automatic checkpoints per configuration.
- `max_wal_size`: WAL threshold that can trigger earlier checkpoints under log growth pressure.
- `checkpoint_completion_target`: target fraction of the checkpoint interval over which to spread writes.
- `checkpoint_warning`: warns when checkpoints occur too frequently per configuration.

Parameter names, ranges, and defaults vary across versions. Consult documentation for your exact PostgreSQL version before changing settings.

Inspect current settings:

```sql
SHOW checkpoint_timeout;
SHOW max_wal_size;
SHOW checkpoint_completion_target;
```

Do not copy tuning snippets from blogs blindly onto every server. Measure IOPS, latency, WAL generation rate, capacity, recovery duration, and workload profiles.

### 6.4. Manual `CHECKPOINT` Command

PostgreSQL provides:

```sql
CHECKPOINT;
```

This requests an immediate checkpoint. It is useful in deliberate operational or testing procedures, not something to invoke routinely after every transaction. Forcing checkpoints continuously adds unnecessary I/O load.

## 7. Crash Recovery vs. Media Recovery

Distinguish two different recovery scenarios.

### 7.1. Crash Recovery: Unclean DBMS Stop

Examples:
- Host power loss.
- DBMS process killed.
- Sudden OS reboot.
- Container/VM terminated abnormally.

If data files and logs remain readable, the DBMS usually performs crash recovery automatically on startup:
1. Detects unclean shutdown.
2. Locates a suitable checkpoint.
3. Reads and replays necessary WAL.
4. Completes recovery.
5. Opens the database for connections.

This is why WAL and checkpoints are core pillars of crash recoverability.

### 7.2. Media Recovery: Storage Device or Data Files Lost/Corrupted

Examples:
- Disk holding data files fails.
- Database files accidentally deleted.
- Storage volume lost.
- Filesystem corrupted beyond readability.
- Administrative action wipes committed data.

In these scenarios, the DBMS cannot simply replay WAL over missing data files. You must restore from backups and apply intact logs per product procedures.

### 7.3. Comparison Table

| Criterion | Crash Recovery | Media Recovery |
|---|---|---|
| Cause | Process/host stopped abnormally | Lost/corrupted storage device or data files |
| Data files | Usually still intact | May be lost or corrupted |
| Primary mechanism | Existing WAL + checkpoints | Valid backup + required WAL/logs |
| Automatic on startup | Usually yes | Usually requires manual/orchestrated restore |
| Goal | Complete post-crash consistency | Rebuild database from backups and logs |
| Testing | Controlled restart/crash tests | Restore backups into an isolated environment |

### 7.4. Logical Errors Are Not Crashes

If a user runs:

```sql
DELETE FROM customers;
COMMIT;
```

and the transaction commits, crash recovery preserves the consistency of **committed state**—meaning the deleted data remains deleted as valid transaction history. Crash recovery has no way to know the user “didn't mean” to delete all customers.

Recovering from accidental committed deletes typically requires backups and PITR to before the mistake, or selective logical recovery from a restored copy.

## 8. Backups: Copies for Restoration

A **backup** is a data copy created and stored where it can restore a database when the primary database or storage fails.

A backup strategy must define:
- Scope of data protected.
- Backup frequency.
- Retention period.
- Storage destination.
- Encryption and access controls.
- Backup consistency.
- Restore feasibility and duration.
- How backups pair with logs for PITR.

### 8.1. Physical Backups

Physical backups copy data files, storage structures, and required components to restore a database/cluster in DBMS format.

In PostgreSQL, base backups can be created using tools like `pg_basebackup` or compatible physical backup solutions.

Characteristics:
- Suited for full-cluster restoration or supported physical scopes.
- Pairs with WAL for PITR.
- Typically tied to DBMS version, architecture, and binary/storage compatibility.
- May require substantial space and specialized restore workflows.

### 8.2. Logical Backups

Logical backups export objects and data in a format reproducible via SQL or logical dump formats.

PostgreSQL example:

```bash
pg_dump -Fc -d sales_db -f sales_db.dump
```

Restoration can use:

```bash
pg_restore -d sales_db_restore sales_db.dump
```

Logical backups are useful when:
- Migrating data across compatible environments/versions.
- Selecting a specific database/schema/table.
- Inspecting or exporting/importing data.
- Restoring logical objects selectively.

However, logical backups do not fully replace base backups + WAL archives for full-cluster PITR. They generally do not allow simply “replaying WAL to an exact second” on top of a dump the way physical recovery workflows do.

### 8.3. Storage Snapshots

A snapshot captures volume or storage state at a point in time per platform capabilities. Snapshots can be fast for backups, provided you verify:
- Is the snapshot consistent with the DBMS?
- Is quiescing/freezing or backup mode coordination required?
- Are WAL and data files captured in a coherent logical state?
- Is the snapshot stored in the same failure domain or replicated elsewhere?
- Can you restore it and open the database cleanly?

A snapshot counts as a reliable backup only when creation and restoration procedures are properly designed for the DBMS.

## 9. Point-in-Time Recovery (PITR)

**Point-in-time recovery (PITR)** restores a database to a specific historical time or target, typically by:
1. Restoring a valid base backup.
2. Replaying archived WAL from the backup point up to the recovery target.
3. Stopping recovery at the chosen timestamp/transaction/LSN per DBMS capabilities.

For example, operators notice accidental data deletion at 14:35. With a base backup and continuous WAL covering that window, you can bring up a copy of the database as of 14:34:59 or another safe point.

### 9.1. Required Components

- A valid base backup.
- Complete WAL archives from the backup point through the target.
- Necessary metadata/control info.
- Configured restore command and archive read permissions.
- Clearly defined recovery target.
- Adequate storage capacity for the restored instance.
- Post-recovery data verification procedures.

Missing a single required WAL segment can prevent PITR from advancing to the desired target.

### 9.2. PITR Diagram

```mermaid
flowchart LR
    A["Base backup at T0"] --> B["Restore data files"]
    C["WAL archive T0 to T3"] --> D["Replay WAL"]
    B --> D
    D --> E{"Reached recovery target?"}
    E -->|No| D
    E -->|Yes| F["Open database at target time"]
```

### 9.3. PITR Is Not Rewinding a Live Database in Place

PITR typically builds a new database or separate restored instance from backups and WAL. It does not simply rewind changes on a running primary without service impact.

Typical operational workflow:
1. Determine the recovery target timestamp.
2. Provision an isolated restore environment.
3. Recover up to the target.
4. Verify data and integrity.
5. Decide whether to extract needed data or cut over services to the restored instance.
6. Execute cutover per plan with proper operational approvals.

If only a small set of rows was deleted by mistake, restoring to a secondary environment and extracting just those rows avoids rolling back the entire primary.

### 9.4. PITR Requires Time Synchronization and WAL Monitoring

When picking a target time, account for:
- Timezones and log timestamps.
- Server clock accuracy and skew.
- Transaction commit time, not merely when a user clicked a button.
- WAL archiving frequency and archive lag.
- Missing WAL segments or failed archive commands.

Never select a target time purely from browser wall-clock time without knowing how it maps to DBMS timestamps.

## 10. RPO and RTO: Two Recovery Objectives

Two standard metrics express recovery requirements:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, expressed as a time span or data scope.
- **RTO (Recovery Time Objective):** target maximum duration to restore service to an acceptable operating state.

For example, an internal reporting system might accept:
- RPO of 1 hour.
- RTO of 4 hours.

An order-processing or payment system may require near-zero RPO and far lower RTO, balancing criticality against cost.

### 10.1. Illustrative Example

Suppose the latest backup ran at 00:00 and an incident strikes at 10:00:
- With daily backups only, changes after 00:00 may be lost.
- With continuous, intact WAL archiving, PITR can recover close to the incident or right before a logical mistake.
- Actual time to restore files, replay WAL, verify data, and switch traffic determines RTO.

WAL archiving alone does not guarantee `RPO = 0` if archive lag or un-archived gaps exist. RPO depends on configuration and confirming logs reached independent storage.

### 10.2. RPO/RTO Have Costs

Lower RPO generally requires:
- More frequent backups and WAL archiving.
- Synchronous replication or stronger data protection.
- Durable storage across multiple failure domains.
- Monitoring and alerting.
- Fast, automated, rehearsed restore workflows.

Lower RTO generally requires:
- Rapidly accessible backups.
- Standby restore infrastructure.
- Clear runbooks.
- Automation.
- On-call staff and periodic drills.

Never set RPO/RTO purely by wishful thinking. Weigh risk, business impact, and budget.

## 11. Replication Is Not Backup

Replication maintains a live copy of data on another node or system. It supports high availability, read scaling, and disaster recovery, yet **does not replace backups**.

### 11.1. Why Do Replicas Replicate Logical Mistakes?

If a user accidentally deletes an entire table and commits, that deletion replicates to the replica. Both primary and replica then reflect the deletion.

Similarly:
- Ransomware or application bugs corrupting data propagate to replicas.
- A bad migration gets replayed.
- Accidental business deletions reach copies.

Backups with historical retention allow restoring to before the mistake; replicas generally track current replicated state.

### 11.2. Complementary Roles

| Mechanism | Primary Goal | Remaining Risk |
|---|---|---|
| Local checkpoint + WAL | Crash recovery | Complete storage loss/corruption |
| Physical backup | Restoring data files/clusters | Backup too old or fails to restore |
| WAL archive + PITR | Recovering to a historical point | Missing/corrupted WAL, wrong target |
| Replication | Redundancy/HA and near-current copy | Logical errors propagate to replicas |
| Snapshot | Point-in-time storage recovery | Inconsistency or shared failure domain |
| Logical backup | Migration/logical object restoration | Does not fully replace physical PITR |

A sound strategy combines backups, WAL archiving, replication, and restore drills aligned with business needs.

## 12. PostgreSQL Examples: Basic Observation and Operations

PostgreSQL is a relational DBMS using WAL, checkpoints, and startup recovery. The following examples are illustrative; parameter names, statistics views, and privileges vary by version.

### 12.1. Checking Checkpoint Configuration

```sql
SHOW checkpoint_timeout;
SHOW max_wal_size;
SHOW checkpoint_completion_target;
SHOW wal_level;
SHOW archive_mode;
SHOW archive_timeout;
```

These values help operators understand:
- Checkpoint frequency.
- WAL thresholds influencing checkpoint triggers.
- Checkpoint write pacing.
- WAL detail level configured for replication/logical decoding.
- Whether archiving is enabled.

Never assume `archive_mode = on` means archiving is succeeding continuously; inspect archive status and errors.

### 12.2. Inspecting Cluster Status and Backups

PostgreSQL tools include:
- `pg_controldata` to inspect control file, checkpoint, and shutdown state at cluster level (subject to privileges and environment).
- `pg_stat_checkpointer` on PostgreSQL versions supporting this view to observe checkpoint metrics.
- Version-appropriate WAL/replication statistics views.
- `pg_basebackup` to take base backups.
- `pg_verifybackup` to validate structure and checksums within supported backup capabilities.

View and column names change across versions; check docs for your exact version rather than copying monitoring queries from another release.

### 12.3. Creating a Base Backup with `pg_basebackup`

Illustrative command executed from a host with PostgreSQL client tools and appropriate privileges:

```bash
pg_basebackup \
  -h db-primary.example.internal \
  -U backup_user \
  -D /backups/base_2026_12_15 \
  -Fp \
  -Xs \
  -P
```

General meaning:
- Connect to the source server.
- Authenticate as an authorized backup role.
- Write the backup into the target directory.
- Use plain directory format per option.
- Stream required WAL alongside the backup.
- Show progress.

This is a syntax example; configure authentication, privileges, disk space, credential security, and retention policies before use. Never pass raw passwords into shell history.

### 12.4. WAL Archiving

PostgreSQL archives completed WAL segments using `archive_command` or platform equivalents.

A configuration snippet might look like:

```text
archive_mode = on
archive_command = '... copy WAL segment to durable archive ...'
```

Do not use the placeholder string above in production. Real commands must:
- Copy segments to durable storage, ideally in an independent failure domain.
- Avoid overwriting existing archives accidentally.
- Return a zero exit code only after durable storage succeeds.
- Be monitored for capacity and failures.
- Be tested end-to-end with restores.

If `archive_command` fails, unarchived WAL segments accumulate on the primary and create storage pressure. Alert on archive lag and rising disk usage.

### 12.5. Restore and Recovery Targets

PostgreSQL restores from a base backup and replays WAL using recovery settings such as:
- `restore_command`.
- `recovery_target_time`.
- `recovery_target_lsn`.
- `recovery_target_action`.

Exact settings depend on version and deployment workflow. A PITR environment needs:
1. Data directory restored from backup.
2. Access to required WAL segments.
3. Configured target and recovery settings.
4. Starting PostgreSQL in recovery mode.
5. Verifying recovery state and data.
6. Promoting/cutting over only after confirming the target state.

Never attempt a first-time restore directly on a production primary. Use an isolated environment and rehearsed runbooks.

## 13. Consistent Backups and Restores

A backup is useful only if it restores cleanly and yields consistent data.

### 13.1. Backing Up an Active Database

Many DBMSs support online backups by coordinating snapshots, logs, or backup modes. That does not mean arbitrarily copying files while the server runs produces a valid backup.

For PostgreSQL, `pg_basebackup` coordinates with the server's backup protocol and WAL to create a recoverable physical backup via supported procedures.

### 13.2. Verifying Backup Integrity

Verification steps may include:
- Files are complete and untruncated.
- Checksums/manifests pass.
- Required WAL segments are present.
- Backup metadata/labels are intact.
- DBMS version compatibility is confirmed.
- Roles, extensions, tablespaces, and configurations are documented.
- Performing a test restore into an isolated environment.
- Running schema, constraint, and business validation queries post-restore.

A job status reporting “backup succeeded” does not prove the full recovery workflow succeeds.

### 13.3. Storing Backups in Independent Failure Domains

If backups sit on the same physical disk, cloud account, or failure domain as the primary, one incident can destroy both. Consider:
- Separate accounts and access boundaries.
- Separate storage or geographic regions as required.
- Encryption in transit and at rest.
- Immutability / object lock or anti-deletion policies.
- Retention and lifecycle rules.
- Restricted backup deletion privileges.
- Periodic restore testing.

## 14. Incident Types and Recovery Approaches

| Incident | Example | Typical Handling Direction |
|---|---|---|
| DB process crash | Process killed | Restart and allow crash recovery to run |
| OS/power failure | Host loses power | Crash recovery via WAL/checkpoints; inspect storage |
| Data file corruption | Corrupted page or file | Assess damage; use backup/PITR or DBMS repair mechanisms |
| Disk/volume loss | Storage hosting data files lost | Restore physical backup and WAL |
| Accidental DELETE/UPDATE | Committed accidental deletion | PITR prior to error or isolated restore and extract |
| Ransomware | Database/backup files encrypted | Independent immutable backup; rebuild on clean environment |
| Region failure | Data center outage | DR site/replica/backups per RPO/RTO |
| WAL archive gap | Missing required WAL segment | Locate alternate copy or accept an earlier recovery target |
| Corrupt backup | Restore fails | Use prior valid backup, fix pipeline, and enforce regular testing |

No single “recovery” command fits all incidents. First determine **scope of data loss**, storage state, remaining backups/WAL, and business objectives.

## 15. RPO, RTO, and Backup Strategy Design

### 15.1. RPO: How Much Data Can You Afford to Lose?

RPO answers: if an incident occurs, what is the maximum time span of data loss the organization accepts?

Examples:
- 24-hour RPO: daily backups may approach this if scheduled and tested properly, though not guaranteed if a backup fails.
- 1-hour RPO: may require more frequent backups plus continuous WAL archiving.
- Near-zero RPO: may require synchronous replication or stronger durable write mechanisms, while still analyzing failure modes and real guarantees.

### 15.2. RTO: How Long Can Recovery Take?

RTO includes:
- Incident detection and triage.
- Infrastructure provisioning.
- Retrieving backups.
- Restoring data files.
- Replaying WAL.
- Verifying data.
- Switching applications to the recovered system.
- Verifying dependent services.

A massive base backup taking 12 hours to download and restore cannot meet a 1-hour RTO.

### 15.3. Example Matrix

| System | Illustrative Target RPO | Illustrative Target RTO | Direction to Consider |
|---|---:|---:|---|
| Internal reporting warehouse | 24 hours | 1 day | Scheduled backups, restore tests |
| Operational CRM | 1 hour | 4 hours | Regular backups + WAL archiving |
| Online order processing | 5 minutes | 1 hour | WAL archiving/replication and DR plan |
| Financial ledger | Near 0 per approved requirements | Very low | Strong durability/replication, independent backups, business controls |

Figures are illustrative examples, not direct recommendations. RPO/RTO must be approved by system owners, business stakeholders, security, and operations.

## 16. General Recovery Runbook

A runbook should specify who does what, under which conditions, and how success is verified.

### 16.1. When the Database Crashes but Data Files Are Intact

1. Identify stop cause and storage health.
2. Inspect DBMS and OS logs.
3. Ensure no two instances mount the same data directory simultaneously.
4. Start the DBMS via standard procedures.
5. Monitor crash recovery / WAL replay.
6. Confirm the database accepts connections.
7. Verify critical tables and metrics.
8. Confirm replication, backups, and WAL archiving resume.
9. Document recovery duration and root cause.

Never delete WAL or manually edit control files simply because the database has not started immediately. Doing so can destroy data required for recovery.

### 16.2. When a Data Volume Is Lost

1. Isolate failed hardware/infrastructure.
2. Identify the latest usable backup.
3. Identify continuous WAL archives through the target.
4. Provision a separate recovery environment.
5. Restore the base backup.
6. Configure WAL replay and recovery target.
7. Execute recovery.
8. Validate schema, constraints, and business data.
9. Decide on cutover or data extraction.
10. Verify backups and replication once service resumes.

### 16.3. When Accidental Deletion Is Discovered

1. Pause or restrict operations that might overwrite or widen damage if appropriate.
2. Identify the commit timestamp of the erroneous transaction.
3. Preserve logs and relevant evidence.
4. Restore into an isolated environment to just before the error.
5. Extract the rows/tables needing restoration.
6. Reconcile keys, foreign keys, and valid changes made afterward.
7. Re-import data inside controlled transactions.
8. Test applications and reconcile balances/counts.
9. Record root cause and preventive controls.

Avoid PITR-rewinding the entire primary into the past if valid transactions after that timestamp must be kept; restore into a secondary environment to extract selectively.

## 17. Restore Drills and Recoverability Verification

**An untested backup is an unverified assumption.**

A backup plan requires restore drills:
- Pick an actual backup artifact.
- Restore into an isolated environment.
- Replay WAL if applicable.
- Measure completion duration.
- Verify data, schemas, and constraints.
- Test application connectivity and read/write behavior in test.
- Compare results against RPO/RTO targets.
- Log errors, timings, operators, and remediation actions.

### 17.1. Periodic Checks

Schedule checks for:
- Backup file presence and manifests.
- Checksum verification.
- Unbroken WAL archive continuity.
- Scheduled restore of a backup.
- Test PITR to a specific target.
- Backup/archive storage capacity.
- Access permissions and encryption keys.
- Failover/failback drills when replication/DR is used.

### 17.2. Measuring Actual Time

RTO should never be just a number in a document. Measure:
- Detection time.
- Decision time.
- Infrastructure provisioning time.
- Backup download/restore time.
- WAL replay time.
- Verification time.
- Application cutover time.

If a restore drill takes 6 hours against a 1-hour RTO, current architecture and procedures do not meet requirements.

## 18. Common Misconceptions

**“A checkpoint is a backup.”** No. A checkpoint is an internal recovery milestone, not an independent copy of the database.

**“Transaction commit means data pages are immediately flushed to data files.”** Not necessarily. WAL is flushed per commit guarantees; dirty pages can flush later.

**“If a data page hasn't flushed, committed transactions might be lost.”** Under proper WAL and durability settings, durable logs allow reconstructing committed changes after a crash.

**“Rollback erases every trace of a transaction from all structures.”** No. Sequences and certain administrative/log states have distinct semantics; rolling back table changes does not reset every DB object.

**“The more frequent checkpoints are, the better.”** No. Too frequent adds I/O pressure; too infrequent lengthens recovery. Measure workload and tune accordingly.

**“Checkpoints pause all transactions.”** Not necessarily. Many DBMSs perform checkpoints concurrently while workloads continue with appropriate synchronization.

**“WAL is a complete backup.”** No. PITR typically needs a base backup plus continuous WAL; logs alone do not replace data files.

**“Crash recovery and disk-loss recovery are the same thing.”** No. Crash recovery uses existing data files and WAL; media recovery requires restoring backups and logs.

**“Replicas replace backups.”** No. Logical errors replicate to replicas. Independent historical backups are needed to revert before errors.

**“A successful backup job guarantees restore works.”** No. Verify completeness, WAL availability, permissions, configurations, and rehearse restores.

**“PITR rewinds the live database into the past without losing later transactions.”** No. Usually you restore a separate instance and decide between selective extraction or cutover; transactions after the target are absent from the restored instance.

**“RPO = 0 just requires turning on WAL archiving.”** No. Consider archive lag, durability settings, replication, failure domains, and unarchived log loss scenarios.

**“RTO is just how long the restore command runs.”** No. RTO covers detection, preparation, restoration, replay, verification, and bringing the service back online.

**“Keeping backups for years is enough.”** No. Enforce retention, anti-deletion/encryption protections, readability verification, and periodic restore tests.

## 19. Practice Exercises

### Exercise 1. Distinguishing Dirty Pages and WAL

A transaction updates an order. The buffer cache page is modified while the data file is untouched. WAL flushed prior to commit. If the server crashes, what does the DBMS rely on to recover?

*Answer:* Durable WAL allows the DBMS to replay required changes during crash recovery. An unflushed dirty page does not mean a committed transaction is lost.

### Exercise 2. Checkpoints and Commits

A transaction commits at 10:05. The latest checkpoint finished at 10:00. Must a new checkpoint run immediately at 10:05?

*Answer:* No. Commit and checkpoint are separate operations; WAL protects committed changes, while data pages can be flushed at later checkpoints or by background writers.

### Exercise 3. Why Write WAL Before Data Pages?

If a DBMS writes a modified data page to storage before its corresponding WAL reaches durable storage, what is the risk on power loss?

*Answer:* The page may reflect partial or new changes while recovery logs are missing; the DBMS lacks information needed to restore a consistent state.

### Exercise 4. Uncommitted Transactions

WAL contains records for a transaction that did not commit before a crash. Can its changes be treated as confirmed state?

*Answer:* No. Having WAL records does not mean the transaction committed. Recovery and transaction status checks ensure uncommitted changes are not exposed as valid committed data.

### Exercise 5. Checkpoints Too Frequent

A heavy-write server executes checkpoints continuously. Which metrics should be observed?

*Suggested answer:* IOPS, write latency, checkpoint duration, WAL generation, buffer writes, throughput, query latency, and recovery time. Tune based on workload rather than arbitrarily raising timeouts.

### Exercise 6. Checkpoints Too Infrequent

A system lowers checkpoint frequency to reduce I/O, yet post-crash recovery slows down substantially. Explain why.

*Answer:* Older checkpoint points force the DBMS to replay a longer WAL segment span. Lowering checkpoint overhead trades off against longer crash recovery times.

### Exercise 7. Crash or Media Recovery?

The DBMS process is killed, yet data files remain intact. Which mechanism usually runs on startup?

*Answer:* Crash recovery using checkpoints and existing WAL. If data files are lost or corrupted, media recovery from backups and logs is required.

### Exercise 8. Accidental Committed Deletion

A user drops/deletes the customers table and commits. Does restarting the DBMS restore the table?

*Answer:* No. Crash recovery preserves committed transaction state. Recovering from logical mistakes requires PITR or restoring a separate copy to extract data.

### Exercise 9. Replication and Logical Errors

An accidental `DELETE` commits on the primary and replicates to the replica. Does the replica still hold the deleted rows?

*Answer:* Usually no, because replicas apply replicated changes. Independent backups/PITR are required to recover prior to the mistake.

### Exercise 10. What Does PITR Need?

Besides WAL archives, what components does physical PITR typically require?

*Answer:* A valid base backup, continuous WAL from the backup point to the target, restore metadata/config, and an environment with sufficient capacity.

### Exercise 11. RPO and RTO

A system has an RPO of 15 minutes and an RTO of 2 hours. What do these two targets describe?

*Answer:* RPO is the maximum tolerable data loss equivalent to 15 minutes; RTO is the target recovery time to restore service within 2 hours.

### Exercise 12. Logical or Physical Backup?

You need to migrate one specific schema to another environment and pick certain tables. Which backup type may be convenient?

*Answer:* Logical backups such as `pg_dump` can fit well since they select databases/schemas/tables and recreate logical objects. Verify versions, extensions, and dependencies.

### Exercise 13. Backup Succeeded, Restore Failed

A backup job exits with code 0, yet a test restore fails to open the database. Can the system be considered to have reliable backups?

*Answer:* No. Find the root cause, fix the pipeline, and verify a clean restore; an unverified backup does not satisfy reliability requirements.

### Exercise 14. Missing WAL Segment in Archive

You have a base backup and many WAL segments, but one segment in the middle is missing. Can PITR reliably advance past the gap?

*Answer:* No. If that segment is needed for continuous replay, recovery cannot cross the gap; you must either locate another copy of the segment or target an earlier timestamp.

### Exercise 15. Restoring to Recover a Few Rows

Someone accidentally deleted 20 customers, while many valid new orders arrived afterward. Must you replace the entire primary with an older PITR copy?

*Answer:* No. Restore into a secondary environment to just before the error, extract the 20 customers, verify FKs/orders, and re-insert cleanly so valid subsequent transactions are preserved.

### Exercise 16. Full-Page Writes

Why might WAL log full page images after a checkpoint?

*Answer:* To restore pages intact if a crash interrupts a page write partway (torn page), under PostgreSQL's full-page writes mechanism.

### Exercise 17. Checking Realistic RTO

A runbook states an RTO of 1 hour, yet restoring a backup takes 3 hours. Does the system meet its target?

*Answer:* No. Measure the full end-to-end process and improve architecture/backups/compute or obtain approval for a realistic RTO.

### Exercise 18. Are Snapshots Valid Backups?

A storage snapshot is taken while the database is running. Can it automatically be assumed safe for restore?

*Answer:* No. Verify whether the snapshot is DBMS-consistent, whether WAL/control metadata are coherent, and validate via restore testing.

### Exercise 19. Manual Checkpoints

Should you run `CHECKPOINT` after every transaction to make data safer?

*Answer:* No. Commit durability is protected by WAL per configuration; checkpoints incur I/O cost and do not need to run after each transaction.

### Exercise 20. Recovery Planning

A system has a primary, an asynchronous replica, daily backups, and WAL archiving every 15 minutes. Name at least three questions to answer before committing to RPO/RTO targets.

*Suggested answer:* Is archiving continuous and what is actual lag? Do backups restore cleanly and how long does it take? What is replica lag and is it in an independent failure domain? Are WAL archives stored safely? Have PITR/cutover drills been tested? Who validates recovered data? RPO/RTO must reflect measured evidence and defined failure scenarios.

## 20. Checkpoint and Recovery Design Checklist

- [ ] Understood how the DBMS uses buffer caches and dirty pages.
- [ ] Understood the WAL principle: required logs must persist before corresponding data pages.
- [ ] Distinguished commits, checkpoints, backups, and replication.
- [ ] Tuned checkpoint settings appropriately for workload and storage.
- [ ] Monitored WAL generation, archive lag, checkpoint duration, and capacity.
- [ ] Configured physical/logical backups aligned with goals.
- [ ] Stored base backups and WAL archives in independent failure domains.
- [ ] Verified WAL archive continuity and alerted on failures.
- [ ] Established business-approved RPO/RTO targets.
- [ ] Maintained separate runbooks for crash recovery and media recovery.
- [ ] Defined clear PITR targets and timestamp/LSN identification procedures.
- [ ] Required isolated test restores before primary cutover.
- [ ] Enabled and verified backup checksums/manifests.
- [ ] Conducted periodic restore drills and measured actual timings.
- [ ] Monitored replication lag without treating replicas as backups.
- [ ] Defined workflows for recovering accidental deletes via selective extraction.
- [ ] Enforced permissions, encryption, retention, and anti-deletion protections for backups.
- [ ] Prohibited deleting WAL or manually editing control/data files outside approved runbooks.
- [ ] Maintained logging/correlation to trace incidents and document recovery outcomes.

## 21. Key Takeaways

- **Buffer caches** hold pages in RAM; modified pages become dirty pages and may not yet be flushed to data files.
- **WAL** records recovery data; the write-ahead rule requires needed log records to be persisted before corresponding data pages are written.
- **Checkpoints** flush required dirty pages and record recovery points, bounding how much WAL must be replayed after a crash.
- **Commit differs from checkpoint**: commit confirms one transaction; checkpoint manages DBMS recovery state.
- **Crash recovery** generally uses intact data files with checkpoints/WAL; **media recovery** requires backups and logs when data files are lost/corrupted.
- **Backups are not replication**; committed logical errors propagate to replicas.
- **PITR** generally needs a base backup and continuous WAL to recover to a historical target.
- **RPO** governs tolerable data loss; **RTO** governs target service restoration time.
- **Restore testing is operationally mandatory**: an untested backup is not verified usable.
- **A recovery strategy combines** checkpoints, WAL, backups, archiving, replication, monitoring, runbooks, and drills.

Checkpoints make crash recovery efficient; backups and WAL archives let operators recover when data is lost or must return to an earlier point in time. A dependable system knows **what is stored, how far it can recover, the maximum data loss window, how long restoration takes, and whether that workflow has been proven by actual restore tests**.
