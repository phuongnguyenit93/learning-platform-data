# Distinguishing Backups, Replication, and High Availability

A live course-management system must protect enrollments, grades, and payment histories. If a database server suffers disk failure, if someone accidentally drops a table, or if a data center loses connectivity, the system needs different responses. **Backups, replication, and high availability (HA) are related, yet they solve different problems.**

Backups create recovery points to restore data after loss or corruption. Replication maintains a copy receiving changes from the primary system for read scaling, standby readiness, or recovery when the primary node fails. HA combines multiple components and procedures to detect faults and shift service to another node to minimize downtime. A replica does not replace a backup; a backup file does not create an HA system on its own.

This lesson belongs to the **Basic Operations** chapter of the `DATABASE_FUNDAMENTALS` module. It uses PostgreSQL as the primary example and compares mechanisms in MySQL, SQL Server, Oracle Database, and SQLite. The goal is to help you pick the right mechanism for recovery requirements, tolerable downtime, and acceptable data loss.

After this lesson, you can:

- Distinguish backup, replication, disaster recovery, and high availability.
- Explain RPO and RTO through operational scenarios.
- Compare logical backups, physical backups, full, incremental, snapshots, and point-in-time recovery.
- Describe synchronous and asynchronous replication, lag, and consistency limits.
- Explain failover, failback, quorum, and fencing.
- Understand why logic errors or delete commands propagate to replicas.
- Design retention, encryption, and protection strategies for backups.
- Verify integrity and drill recovery periodically.
- Monitor replication lag, backup health, and recoverability.
- Build incident-handling workflows aligned with service objectives.

## 1. Three Concepts, Three Goals

### 1.1. Backup

A backup is a copy of data saved at a point in time or across a series of points, enabling restoration when primary data is lost, corrupted, or altered unexpectedly.

Backups help when:

- A disk or server hosting the database fails.
- Someone accidentally runs `DELETE`, `UPDATE`, or `DROP`.
- An application release corrupts data in bulk.
- Data is encrypted or destroyed by malware.
- The database must be restored to a pre-incident timestamp.
- A test environment needs rebuilding or disaster recovery is triggered.

A backup holds operational value only when it can be read, verified, and restored within an appropriate duration.

### 1.2. Replication

Replication maintains one or more copies of data by streaming changes from a source to targets. In a primary/standby model, primary accepts writes and standby applies WAL or change logs.

Replication serves:

- Standby readiness if primary fails.
- Reporting queries on read replicas.
- Shifting workloads to another geographic region.
- Distributing data to analytics or integration systems.
- Reducing the time needed to bring up a replacement node.

Replicas usually follow current data closely. Thus, accidental deletes or bad data also propagate to replicas.

### 1.3. High Availability (HA)

HA is the architecture and set of procedures allowing a service to stay online or recover rapidly when a component fails.

An HA system may include:

- Multiple database nodes.
- Replication.
- Node fault detection.
- Cluster coordinator or manager.
- Quorum or mechanisms preventing two primaries from writing simultaneously.
- Proxies, DNS, or connection-routing endpoints.
- Failover and failback workflows.
- Monitoring, alerting, and operational runbooks.

HA is not simply having a replica. Without fault detection, promotion decisions, and application connection rerouting, a replica may exist while the service stays down for an extended period.

### Quick Comparison

| Criterion | Backup | Replication | HA |
| --- | --- | --- | --- |
| Primary goal | Recover data to a saved point. | Maintain a copy of changes. | Minimize service downtime. |
| Typical data state | Snapshot or time-series backup chain. | Near current data, possibly lagging. | Depends on architecture and replication. |
| Protection against accidental delete | Yes, if a copy prior to deletion is retained. | Usually no; deletes replicate. | Does not solve it automatically. |
| Protection against node failure | Yes, after restoring. | Can switch to replica. | Has failover workflow to shift service. |
| Historical recovery | Yes, across multiple backups/WAL. | Usually does not keep deep history like backups. | Not its primary goal. |
| Required components | Backup storage, catalog, and restore workflow. | Source, target, and change-shipping channel. | Multiple nodes, coordination, fencing, and endpoints. |

## 2. A Running Example

Suppose a system runs a database **training_db** with tables for students, courses, and enrollments.

A simple architecture:

- **db-primary**: handles primary read/write operations.
- **db-standby**: receives WAL from primary and can be promoted if primary fails.
- **backup-store**: stores periodic backups and WAL archives in an independent failure domain.
- **course-api**: connects via a managed endpoint or proxy.
- **monitoring**: tracks database, replica, backup, and application health.

Consider three distinct incidents:

1. **Primary loses its disk:** standby can restore service rapidly; backups provide a deeper rebuild or recovery path.
2. **Staff accidentally deletes all enrollments:** the replica may receive the delete; recovery requires backup/PITR or selective data restoration.
3. **An entire cloud region loses connectivity:** replicas and backups in that same region may both become unreachable; recovery requires copies in an independent region and a disaster recovery plan.

No single technology handles all three situations optimally.

## 3. RPO and RTO: Two Recovery Objectives

When designing backups and HA, quantify acceptable data loss and downtime.

### RPO — Recovery Point Objective

**RPO** is the maximum acceptable data loss, measured as the interval from an incident to the newest recoverable data point.

Examples:

- RPO 0: target of losing no confirmed transactions within committed guarantees.
- RPO 5 minutes: losing up to roughly 5 minutes of data is tolerable.
- RPO 24 hours: rolling back to the latest backup within a day is acceptable.

Lower RPO generally requires synchronous replication, continuous log shipping, or higher-frequency, higher-reliability backups/WAL archiving. Never infer RPO solely from backup schedules; check whether the latest backup is valid and how far continuous logs reach.

### RTO — Recovery Time Objective

**RTO** is the target duration to restore service to an acceptable operational state after an incident.

Examples:

- RTO 1 minute: rapid service switchover, typically automated or near-automated HA/failover.
- RTO 1 hour: time to provision a node, promote a replica, or perform a partial restore.
- RTO 1 day: restoring from a large backup via manual procedures.

RTO is not just restore command runtime. It also includes detection, decision-making, provisioning infrastructure, restoring data, validating correctness, switching endpoints, and confirming application functionality.

### Example Table

| Workload | Illustrative RPO | Illustrative RTO | Potentially Suitable Approach |
| --- | --- | --- | --- |
| Course enrollment API | 1–5 minutes | 5–15 minutes | Replication, continuous backups, and controlled failover. |
| Internal reporting | 1 hour | 4 hours | Read replica and scheduled backups. |
| Historical archive store | 24 hours | 1–2 days | Scheduled backups, long-term retention, and restore procedures. |

Values in this table are illustrative examples for requirements planning, not universal benchmarks. System owners determine RPO/RTO based on business impact and cost.

## 4. Choosing a Strategy by RPO/RTO

A high-level matrix can help:

| | Short RTO | Longer RTO |
| --- | --- | --- |
| **Very low RPO** | HA with synchronous replication or suitable write durability; backups still required. | Replication/DR with continuous logs and rehearsed restore workflows. |
| **Larger RPO** | Asynchronous replicas enable fast failover while tolerating lag/partial unshipped changes. | Periodic backups and recovery to saved checkpoints. |

Actual choices depend on network latency, geography, DBMS, workload, and permitted data loss.

**RPO 0 cannot be promised simply by flipping on a replication flag.** You must clarify which transactions count as committed, what WAL durability exists on which nodes, and how behavior changes when nodes lose communication.

## 5. Common Backup Types

### 5.1. Logical Backups

Logical backups save structure and content as SQL statements or a logical format generated by a DBMS tool.

PostgreSQL examples:

- **pg_dump** backs up one database.
- **pg_dumpall** can export multiple databases and cluster-wide objects like roles.
- **pg_restore** restores archives produced by `pg_dump` in supported formats.

Advantages:

- Can selectively restore individual tables or schemas.
- Can move data across compatible versions or environments.
- Easier to inspect logical contents than physical backups.
- Useful for export/import and creating test environments.

Trade-offs:

- Restoring large databases can take a long time.
- Must rebuild structure and data across many statements.
- Does not always preserve every physical file-level detail.
- Does not replace WAL archives for recovering to arbitrary timestamps.

### 5.2. Physical Backups

Physical backups save data files, page structures, and storage components needed to rebuild a cluster or database using DBMS mechanics.

In PostgreSQL, **pg_basebackup** creates a physical backup of a cluster. Physical backups are normally tied to the same major version family and server compatibility rules.

Advantages:

- Restoring large databases is usually faster than re-executing all SQL.
- Can pair with WAL archives for point-in-time recovery.
- Suitable for building standbys or recovering entire clusters.

Trade-offs:

- Less flexible when you only want one table.
- Requires managing versions, configs, tablespaces, and WAL.
- Requires larger storage capacity.
- Restore workflows require understanding cluster layout and state.

### 5.3. Full, Incremental, and Differential Backups

This classifies backups by how much data is saved:

- **Full backup:** saves a complete copy as defined by the tool.
- **Incremental backup:** saves changes since a prior backup, typically the latest backup or incremental checkpoint.
- **Differential backup:** saves changes since the baseline full backup.

Conceptual example:

| Time | Type | Contents |
| --- | --- | --- |
| Sunday | Full | Entire backup scope. |
| Monday | Incremental | Changes since the prior backup. |
| Tuesday | Incremental | Changes since Monday's backup. |
| Tuesday | Differential | If using differential, saves changes since Sunday's full. |

Incrementals save disk space and backup runtime, yet restores may require the complete, ordered backup chain. Exact mechanics depend on the tool; not every DBMS uses identical terms or models.

### 5.4. Storage-Level Snapshots

A snapshot captures a volume or storage system at a point in time. Snapshots can be fast and space-efficient via copy-on-write or similar mechanisms.

However, a snapshot of an actively written volume is not automatically a consistent database backup. Coordinate with the DBMS, filesystem, or storage provider to ensure:

- Related files are captured consistently.
- Needed WAL/logs are preserved.
- No separate volumes or tablespaces are omitted.
- A restore and post-recovery verification workflow exists.

Snapshots are convenient, yet still require protection against deletion alongside primary systems, separate retention, and restore testing.

## 6. Hot Backups, Cold Backups, and Consistency

### Cold Backups

The database is stopped or put into a non-writing state while data files are copied. This simplifies consistency, at the cost of service downtime.

### Hot/Online Backups

Backups execute while the database continues serving queries and writes. The DBMS needs mechanisms to ensure consistency, such as transactional snapshots or combining data files with transaction logs/WAL.

Never arbitrarily copy an active data directory using normal file utilities and treat it as a valid physical backup. Files can change mid-copy, yielding an inconsistent file set.

For online backups, use DBMS-supported tools or documented snapshot mechanisms properly coordinated with logs.

## 7. Point-in-Time Recovery (PITR)

**PITR** allows recovering a database to a specific timestamp rather than only the most recent backup point.

General mechanics:

1. Have a valid physical base backup.
2. Continuously collect and store WAL segments after the backup point.
3. When recovery is needed, restore the base backup to a new location.
4. Continuously replay WAL up to the target timestamp or transaction.
5. Stop recovery at the desired point and open the database per DBMS procedure.

PITR is invaluable when an accidental delete occurs at 10:20. With a complete base backup and WAL, you can recover a separate database copy to just before that action and extract needed data.

### PITR Differs from Replicas

Replicas continuously apply the newest changes. PITR uses backups and historical logs to pick a recovery point. If an accidental deletion replicated, the current replica may have deleted the rows too; PITR can still restore a pre-incident copy if the backup/log chain is intact.

## 8. PostgreSQL: Creating Logical Backups with pg_dump

Example creating a custom-format backup:

```bash
pg_dump \
  --format=custom \
  --file=training_db_2026-12-15.dump \
  --host=db-primary.example.internal \
  --port=5432 \
  --username=backup_user \
  training_db
```

Custom format can be processed by **pg_restore**, supporting selective object restoration and parallel restore options.

Restoring into a created target database:

```bash
createdb \
  --host=db-restore.example.internal \
  --username=restore_admin \
  training_restore

pg_restore \
  --host=db-restore.example.internal \
  --username=restore_admin \
  --dbname=training_restore \
  --verbose \
  training_db_2026-12-15.dump
```

Hostnames, databases, and accounts are only examples. Never put plaintext passwords into command lines or shared scripts; use `.pgpass` with restrictive permissions, a secret manager, or managed authentication.

### Backing Up Roles and Cluster-Wide Objects

**pg_dump** backs up one database and does not automatically save all cluster-level roles and tablespaces. Export global objects with:

```bash
pg_dumpall \
  --globals-only \
  --host=db-primary.example.internal \
  --username=backup_user \
  > globals.sql
```

Protect `globals.sql` as a sensitive backup component: it contains role configs and may hold sensitive details depending on options/tools. Verify permissions and contents before storing or sharing.

### Verifying Logical Backups

- Check command exit codes and logs.
- Confirm file size is plausible.
- For custom archives, use `pg_restore --list` to inspect the catalog.
- Perform a test restore into a test database.
- Verify table counts, sample data, sequences, functions, privileges, and encoding.
- Record creation duration and tool versions.

File existence alone does not prove completeness or a successful restore.

## 9. PostgreSQL: Physical Backups with pg_basebackup

`pg_basebackup` creates a physical copy of a PostgreSQL cluster over the replication protocol.

Example:

```bash
pg_basebackup \
  --host=db-primary.example.internal \
  --port=5432 \
  --username=replication_backup \
  --pgdata=/backup/postgres/base_2026-12-15 \
  --format=plain \
  --wal-method=stream \
  --progress
```

Practical prerequisites include:

- The backup role has required replication privileges.
- `pg_hba.conf` allows replication connections from controlled sources.
- The server has appropriate WAL and replication settings.
- The target path has sufficient space and permissions.
- Tool version is compatible with the server.
- Backups are stored in a failure domain independent from primary.

`--write-recovery-conf` (`-R`) can be used when creating a standby; it writes connection config and the standby signal needed. Do not add it mechanically to every standalone restore backup.

### Physical Backups Are Not Arbitrary File Copies

Never manually copy a subset of files in the data directory while skipping WAL or tablespaces. Use `pg_basebackup` or a verified physical backup tool and follow PostgreSQL restore procedures.

## 10. PostgreSQL: WAL Archives and PITR

WAL (Write-Ahead Log) records changes required for recovery and replication. For PITR, continuously store WAL from after the base backup through the target recovery time.

Illustrative config in `postgresql.conf`:

```ini
archive_mode = on
archive_command = 'test -f /backup/wal/%f || cp %p /backup/wal/%f'
```

This is a simple test-environment example, not a complete production setup. In production, `archive_command` must ship files to durable storage, verify success, handle retries, and alert if archiving stalls. Return exit code 0 only once WAL is safely stored. Never delete needed WAL before retention and backup policies confirm removal is safe.

For PITR recovery, the high-level workflow is:

1. Stop the recovery instance and prepare an empty target data directory.
2. Restore the base backup.
3. Configure `restore_command` to fetch WAL from the archive.
4. Create `recovery.signal` per the procedure of your PostgreSQL version.
5. Set the recovery target, e.g., a timestamp before an accidental deletion.
6. Start PostgreSQL and monitor recovery logs.
7. Confirm the database stops at the exact point, data is valid, and no WAL is missing.
8. Only after verification, decide to promote or switch applications to the recovered instance.

Example recovery target config in a test environment:

```ini
restore_command = 'cp /backup/wal/%f %p'
recovery_target_time = '2026-12-15 10:19:59+07'
recovery_target_action = 'pause'
```

The timestamp is illustrative. Pick a point before the faulty transaction, verify the archive contains all WAL, and check logs confirming recovery paused at the intended target.

Recovery parameters and syntax can vary by version. Always follow official documentation for your exact PostgreSQL version and test in a separate recovery environment.

## 11. Physical Replication and Logical Replication

### Physical Replication

Physical replication streams WAL/block-level changes so a standby reproduces the physical state of the primary.

Characteristics:

- Typically used to create standbys that mirror the cluster.
- Can support failover.
- Replicas are normally read-only while running as hot standbys.
- Usually requires version compatibility and aligned cluster configs.
- Not designed for arbitrary per-row or per-table filtering the way logical replication is.

### Logical Replication

Logical replication streams logical changes for selected tables/objects, such as `INSERT`, `UPDATE`, and `DELETE` on published tables.

Characteristics:

- Can choose specific tables and data to sync.
- Useful for integration, upgrades, or data distribution.
- Can allow differing subscriber schemas within compatibility limits.
- Does not automatically sync all objects such as roles, functions, DDL, or sequences the same way physical replication does.
- Requires managing schemas and change ordering across publisher/subscriber.

Logical replication is not automatically a full HA standby replacement. Evaluate write capability, schema sync, lag, conflicts, and application cutover.

## 12. Synchronous and Asynchronous Replication

### Asynchronous Replication

Primary confirms commits without waiting for standby to acknowledge receiving or persisting WAL at a synchronous durability level.

Advantages:

- Lower write latency.
- Standbys can sit farther away geographically.
- Transactions do not block on standby network round trips.

Trade-offs:

- If primary fails suddenly, some acknowledged transactions may not have reached standby.
- Replica lag can spike when network or standby slows down.
- RPO on failover can exceed 0.

### Synchronous Replication

Primary waits for one or more standbys to confirm a configured WAL state before considering a commit complete.

Advantages:

- Can reduce or eliminate loss of acknowledged transactions within configured failure assumptions.
- Fits workloads requiring very low RPO.

Trade-offs:

- Write latency depends on network round trips and standby speed.
- Slow standbys or network glitches stall transactions.
- If no standby satisfies conditions, writes may stall or halt depending on config.

In PostgreSQL, `synchronous_commit` levels such as `remote_write`, `on`, and `remote_apply` differ on whether standby confirms writing, flushing WAL, or replaying changes. Read exact version semantics and `synchronous_standby_names` configuration.

**Synchronous replication does not replace backups.** It replicates erroneous actions or accidental deletes right after commit.

## 13. Replication Lag and Read Consistency

Asynchronous replicas can fall behind primary. Lag can arise from:

- Network bandwidth or latency limits.
- WAL generated faster than it can ship.
- Standby CPU or I/O bottlenecks.
- Long-running read queries on standby.
- Replay delayed by config or conflicts.
- Geographically distant replicas.

If an application writes an enrollment to primary and immediately reads from a replica, it might not yet see the newly created enrollment.

Strategies:

- Read recently written data from primary.
- Use read-after-write routing for a short window.
- Track replay position/LSN if the application needs explicit guarantees.
- Accept eventual consistency for reports not requiring instant freshness.
- Never assume replicas are always strictly synchronized.

### Monitoring PostgreSQL Replication

On primary:

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    write_lag,
    flush_lag,
    replay_lag
FROM pg_stat_replication;
```

On standby, inspect WAL receiver state:

```sql
SELECT
    status,
    receive_start_lsn,
    written_lsn,
    flushed_lsn,
    latest_end_lsn,
    latest_end_time
FROM pg_stat_wal_receiver;
```

Available columns and observability depend on PostgreSQL version. Time-based lag may not accurately reflect every case when the system is idle or timestamps stop updating; combine LSNs, WAL rates, and logs.

## 14. HA: Failover Is a Controlled Role Transition

**Failover** is the process of shifting the primary serving role from a failed node to a standby node.

A failover workflow may include:

1. Detecting primary is unresponsive.
2. Confirming a true failure rather than reacting to a transient network blip.
3. Preventing the old primary from accepting writes if it comes back.
4. Selecting a qualified standby with the freshest data per policy.
5. Promoting the standby to primary.
6. Updating endpoints/proxies/DNS or application configuration.
7. Verifying write access, data state, and service health.
8. Handling the old primary before reintroducing it to the cluster.

Failover can be automatic or require operator confirmation. Automation speeds reaction time, yet must include split-brain prevention.

### Failback

Failback returns the system to its original topology or primary region once the outage is resolved.

Never simply turn the old node back on and let it accept writes. The old node may have diverged from the new primary. Re-sync or rebuild the node according to DBMS/cluster manager procedures.

## 15. Split-Brain, Quorum, and Fencing

**Split-brain** occurs when two nodes both believe they are primary and independently accept writes. This can produce two divergent data branches that are extremely difficult to reconcile.

Preventive mechanisms:

- **Quorum:** requires sufficient votes from cluster members or a coordination service to decide which node may act as primary.
- **Fencing:** isolates or disables write capability on the old node before promoting a new one.
- **Lease/consensus:** uses time-bounded leases or consensus algorithms to establish role ownership.
- **Single-writer endpoint:** ensures applications send writes only to the confirmed primary.
- **STONITH or infrastructure fencing:** in some clusters, powers off or isolates the old host via power/virtualization controls.

Merely failing to ping the primary does not prove it is dead. One network link may be down while primary continues accepting writes from elsewhere.

An HA design must clearly specify who decides failover, how fencing works, how quorum loss behaves, and how dual primaries are prevented.

## 16. Why Replicas Are Not Backups

Consider these incidents:

| Incident | Can a Replica Help? | Can a Backup Help? |
| --- | --- | --- |
| Primary hardware failure | Can promote standby. | Can restore, usually slower. |
| User accidentally drops a table | Replica usually executes the drop. | Can recover to before the drop. |
| App runs a buggy bulk update | Bad data replicates. | Can restore an earlier state or extract valid rows. |
| Malware wipes primary and same-region replica | Both may be lost. | Independent/immutable backups may survive. |
| Storage failure on one node | Replica on separate storage can help. | Backup in another failure domain enables rebuild. |
| Need historical data query | Current replica normally lacks deep history. | Backups and WAL retention can support it. |

**Replication propagates changes; backups preserve recovery points.** Both mechanisms complement each other.

## 17. The 3-2-1 Backup Strategy and Immutable Copies

A common guideline is **3-2-1**:

- Keep at least 3 copies of data (including primary data and copies/backups as counted by policy).
- Store on at least 2 independent media types or storage domains.
- Keep at least 1 copy offsite or outside the primary failure zone.

Against ransomware or compromised admin accounts, extend to **3-2-1-1-0**:

- 3 copies of data.
- 2 media/storage domains.
- 1 offsite copy.
- 1 offline or immutable copy (cannot be modified/deleted during protection window).
- 0 unverified errors in tests/restores.

This is a planning guideline, not a rigid formula for every organization. The key goal is ensuring backups cannot be wiped simultaneously with the primary database by a single account or single outage.

### Immutable Backups

Immutable backups use retention locks, object locks, or write-once storage for a retention period to block modifications/deletions.

Key considerations:

- Backup-creation accounts and deletion accounts should be separated.
- Encryption keys must be managed independently.
- Retention locks must align with retention policies and legal mandates.
- Test restoring directly from immutable copies, not just checking metadata.
- Never store the sole backup inside the same cloud account and admin permissions as production.

## 18. Encrypting and Protecting Backups

Backups can contain all sensitive data in the system. If leaked, a backup can be worse than an exposed API because it holds broad historical datasets.

Safeguards:

- Encrypt in transit and at rest.
- Manage encryption keys separately from backup storage.
- Restrict read, write, delete, and restore permissions.
- Audit every access event.
- Keep secrets out of scripts and logs.
- Control backups downloaded to laptops or test environments.
- Mask/anonymize data when used for testing if required.
- Define retention periods and secure deletion procedures.
- Protect backup catalogs, manifests, and metadata.
- Practice recovery using the actual production keys and privileges expected in an emergency.

If encryption keys are lost, backups become unusable. Thus, key material backup and key recovery procedures are part of DR planning.

## 19. Retention: How Long Should Backups Be Kept?

Retention policy defines which backups are kept and for how long.

Illustrative example:

| Stored Item | Sample Policy | Goal |
| --- | --- | --- |
| Daily backups | Keep 14 days | Recover recent incidents. |
| Weekly backups | Keep 8 weeks | Recover late-detected issues. |
| Monthly backups | Keep 12 months | Long-term history or audit requirements. |
| WAL archive | Keep full chain covering PITR window and dependent backups | Point-in-time recovery. |
| Immutable copies | Keep per separate protection period | Anti-deletion/tampering protection. |

These durations are examples. Balance:

- Business and legal mandates.
- RPO/PITR windows.
- Storage capacity.
- Cost.
- Incident detection lag.
- Recoverability from each checkpoint.
- Personal data deletion policies.

Never delete WAL or incremental backups that another backup chain still depends on. Retention must respect dependencies among fulls, incrementals, log archives, and catalogs.

## 20. Restore Drills: Proof That Backups Work

**An untested backup is not proven recoverable.**

A drill workflow should:

1. Pick a random or scheduled backup.
2. Use designated accounts and keys to retrieve data.
3. Restore into an isolated environment.
4. Apply WAL/logs if testing PITR.
5. Verify schemas, row counts, and sample data.
6. Run critical business queries.
7. Verify roles, privileges, extensions, functions, and sequences.
8. Measure restore duration and validation duration.
9. Record actual RPO/RTO.
10. Update runbooks if steps were missing or flawed.

Checksums, manifests, or provider verification tools help, yet never replace an actual test restore.

### Verifying Business Logic

After restoring, do not run only trivial `SELECT` statements. Confirm:

- Students and enrollments have valid relationships.
- Total enrollments and financial totals match without unexpected drift.
- Unique constraints and foreign keys are valid.
- Sequences/identity columns continue issuing valid values.
- Required views, functions, and extensions operate.
- Runtime roles connect and operate within intended scope.
- Applications start and complete core business workflows.

## 21. Recovery Workflow After Accidental Deletion

Suppose a staff member accidentally runs a command deleting enrollments at 10:20.

A workflow could be:

1. Stop or restrict writers that may continue altering related data.
2. Record incident timestamp, statement, operator, and affected scope.
3. Do not promote the current replica expecting pre-deletion data to reappear.
4. Select a base backup and WAL archive able to recover to just before 10:20.
5. Restore into an isolated instance/database.
6. Verify the data needing recovery.
7. Extract affected rows or tables.
8. Reconcile keys, sequences, and relationships against live data.
9. Load data back under strict control or switch applications to the recovered instance if warranted.
10. Verify business operations and document root cause.

Rolling back the entire database to before the incident can erase valid transactions committed afterward. When only one table is dropped/deleted, restoring to an isolated environment and extracting the needed subset is often safer than overwriting all of production.

## 22. Failover Workflow When Primary Fails

A failover runbook needs clear steps:

1. Determine failure scope: process, host, network, storage, or entire region.
2. Confirm old primary can no longer accept writes or execute fencing.
3. Check health and freshness of standbys.
4. Choose a suitable standby per data policy and quorum.
5. Promote a single node.
6. Switch endpoints or proxies to the new primary.
7. Verify applications connect, read, and write successfully.
8. Check actual RPO and any potentially lost transactions.
9. Keep the old node isolated until a resync plan is ready.
10. Record detection, failover, recovery durations, and affected data.

If multiple standbys have different lag levels, picking solely by promotion speed can worsen data loss. Decisions must respect RPO policy and WAL state.

## 23. Failback and Resyncing the Old Node

Once the new primary is serving, the old node must not automatically resume acting as primary.

Typical steps include:

- Verify the old node accepts no writes.
- Identify the new primary's timeline/data branch.
- Use a proper resync tool or rebuild standby from the new primary.
- Check required WAL and rewind eligibility if supported by the DBMS.
- Confirm the node catches up and is healthy to rejoin the cluster.
- Switch roles back only with a formal plan and clear preconditions.

In PostgreSQL, **pg_rewind** can resync a diverged data directory when prerequisites are met and needed WAL remains available. Otherwise, rebuild standby from a backup/base backup. Never run `pg_rewind` without understanding cluster state and version requirements.

## 24. Comparing Backup and Replication Across DBMSs

| DBMS | Common Backup/Restore | Common Replication/HA |
| --- | --- | --- |
| PostgreSQL | `pg_dump`, `pg_basebackup`, WAL archive, PITR. | Streaming replication, synchronous standby, logical replication, cluster manager/proxy. |
| MySQL | Logical dump, InnoDB physical backup, binary logs for PITR. | Asynchronous/semi-synchronous replication, Group Replication, InnoDB Cluster. |
| SQL Server | Full, differential, transaction log backups; chained restores. | Always On Availability Groups, failover clustering, and log shipping depending on edition/architecture. |
| Oracle Database | RMAN backups, archived redo logs, PITR. | Data Guard, RAC, and related HA/DR mechanisms. |
| SQLite | Backup API, `VACUUM INTO`, or consistent snapshot/copy per guidelines. | No built-in server-side replication/HA equivalent to client-server DBMSs; typically relies on app/infra-level solutions. |

Product names and specific capabilities depend on edition, version, configuration, and licensing. Never apply PostgreSQL backup/restore commands to another DBMS.

### MySQL and Binary Logs

MySQL has a binary log recording changes for replication and point-in-time recovery. Physical/logical backups must coordinate with binlog positions or GTIDs per tool and workflow. Having only a dump file without retaining needed logs prevents recovering to arbitrary points after the dump.

### SQL Server and Transaction Logs

SQL Server uses full/differential/log backup chains for point-in-time recovery, given an appropriate recovery model and unbroken log chain. Losing part of the log backup chain can block restoring to desired points.

### Oracle and RMAN

RMAN manages database backups, archived redo logs, and restore/recovery processes. Preserve control files/catalogs and metadata needed to locate backups; copying datafiles alone does not replace a properly designed RMAN strategy.

## 25. Monitoring Backups and Replication

Maintain dedicated metrics and alerts for backups, replication, and HA.

### Backups

- Timestamp of latest successful backup.
- Backup duration and transfer throughput.
- Backup size.
- Remaining free space on backup storage.
- WAL/binlog/archive health.
- Recoverable PITR window.
- Latest test/restore result.
- Actual restore duration.
- Age of latest immutable/offsite copy.

### Replication

- Whether standbys are connected.
- WAL/transaction logs sent, received, flushed, and replayed.
- Replication lag in LSN/GTID and time.
- Retained WAL/binlog volume.
- Conflicts on read replicas.
- Synchronous state and selected sync standbys.

### HA

- Which node is currently primary.
- Member count/quorum health.
- Fencing status.
- Detection and failover duration.
- Active application endpoint.
- Role switch count.
- Proxy, load balancer, and DNS health.
- Post-failover node resync status.

PostgreSQL queries for replication sessions were shown earlier. For backups, integrate backup-tool logs and restore drill outcomes; PostgreSQL has no single view proving an entire external backup chain is safe.

## 26. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Treating a replica as a backup | Accidental deletes or bad data replicate. | Maintain independent backups and PITR. |
| Backing up only to the same host | Host loss destroys both data and backups. | Store outside host/failure zone, keep immutable copies. |
| Never testing restores | Discover corrupted backups only during an outage. | Run periodic restore drills. |
| Not retaining needed WAL/binlogs | Cannot recover to desired timestamp. | Monitor log continuity and retention. |
| Keeping only a single full backup | No historical recovery when errors are found late. | Set multi-point retention policies. |
| Promising RPO 0 on async replication | Committed transactions not yet on standby can be lost. | Choose proper sync mode and test it. |
| Sync replication without standby redundancy | Writes block when one node/network drops. | Design standby count and availability policies. |
| Auto-promoting on simple ping loss | Split-brain risk. | Enforce quorum, fencing, and clear coordination. |
| Letting old primary accept writes immediately | Two branches collide. | Isolate and resync before rejoining. |
| Measuring only restore command time | Ignores validation and app cutover. | Measure end-to-end RTO. |
| Unencrypted backups | Sensitive data exposure. | Encryption, key management, and access control. |
| Retention pruning WAL too early | Breaks PITR chain. | Manage dependencies between base backups and WAL. |
| Monitoring only primary | Blind to lagging replicas or failing backups. | Per-layer dashboards and alerts. |
| Missing runbooks | Slow and inconsistent incident response. | Drill procedures by role. |

## 27. Workflow for Designing a Backup, DR, and HA Plan

Start from business requirements rather than picking tools first.

1. **Classify data:** transactional data, history, logs, attachments, and data with special retention mandates.
2. **Determine criticality:** which services need fast recovery, and which data can be regenerated.
3. **Set RPO/RTO:** define maximum acceptable data loss and downtime.
4. **Choose backups:** logical, physical, full/incremental, snapshots, and PITR as appropriate.
5. **Choose replication:** physical/logical, sync/async, standby placement, and acceptable lag.
6. **Design HA:** fault detection, quorum, fencing, promotion, endpoints, and failback.
7. **Isolate failure domains:** offsite/immutable backups, independent credentials and keys.
8. **Configure retention:** retain enough base backups, incrementals, and logs for recovery windows.
9. **Automate and monitor:** check jobs, disk space, lag, and alerts.
10. **Drill restores/failovers:** measure actual RPO/RTO and refine runbooks.
11. **Review periodically:** update for data growth, workload shifts, and architectural changes.

### Pre-Production Checklist

- [ ] RPO and RTO confirmed by business owners.
- [ ] Appropriate logical or physical backups exist.
- [ ] WAL/binlog/transaction log archiving exists if PITR is required.
- [ ] Backups reside outside the primary database's failure domain.
- [ ] Immutable/offline copies exist if anti-tampering protection is needed.
- [ ] Backups and encryption keys are protected separately.
- [ ] Retention preserves complete backup and dependent log chains.
- [ ] Replication mode matches RPO and network latency.
- [ ] Replication lag is monitored.
- [ ] HA enforces quorum/fencing and a single primary.
- [ ] Failover and failback have documented runbooks.
- [ ] Restores have been drilled in an isolated environment.
- [ ] End-to-end recovery duration has been measured.
- [ ] Data and business workflows were verified post-restore.
- [ ] Owners and the next drill schedule are assigned.

## 28. Self-Check Exercises

### Exercise 1 — Backups and Replication

A DBA builds a standby receiving all changes from primary. Does that guarantee recovering data from before an accidental `DROP TABLE`?

**Hint:** No. `DROP` replicates. Backups or PITR to before the action are needed.

### Exercise 2 — RPO

A system only takes nightly backups, with the latest finishing at 01:00. An outage occurs at 18:00. Roughly how large can RPO be using backup data alone?

**Hint:** Nearly 17 hours, without logs or another mechanism to recover changes after 01:00.

### Exercise 3 — RTO

A database restore takes 45 minutes, data verification takes 20 minutes, and endpoint cutover takes 10 minutes. What is the minimum actual RTO to budget?

**Hint:** At least 75 minutes, excluding incident detection, decision-making, and extra steps.

### Exercise 4 — Logical vs. Physical Backups

When recovering a single table from a large database, which backup type is usually more convenient?

**Hint:** Logical dumps are usually more convenient for selective recovery. Physical backups primarily restore clusters/physical units, requiring extraction afterward if only one table is needed.

### Exercise 5 — PITR

Why are both a base backup and WAL archives needed to recover to a timestamp after the base backup?

**Hint:** Base backup provides a consistent starting point; WAL replays subsequent changes to the target timestamp.

### Exercise 6 — Asynchronous Replication

Primary confirms a commit, but standby has not yet received the WAL. If primary fails immediately afterward, what can happen?

**Hint:** The promoted standby may lack the newly confirmed transaction; this is the potential data-loss window of asynchronous replication.

### Exercise 7 — Synchronous Replication

What can enabling synchronous replication increase?

**Hint:** Commit latency due to waiting for standby confirmation; if standbys or networks become unresponsive, writes may stall depending on config.

### Exercise 8 — Split-Brain

A node cannot ping primary and promotes itself as the new primary. What risk must be prevented?

**Hint:** The old primary may still be alive and accepting writes over another network path. Quorum and fencing are needed to prevent two primaries writing simultaneously.

### Exercise 9 — Immutable Backups

Why might keeping backups in the same cloud account and deletion permissions as production be insufficient?

**Hint:** An attacker compromising admin credentials could delete both production and backups. Separate permissions/accounts, failure domains, and immutable/offline retention are needed.

### Exercise 10 — Restore Drills

A backup job reports success and the file size looks reasonable. Is that enough proof of recoverability?

**Hint:** Not yet. Test restoring, verify structure, data, privileges, and business flows, and measure duration.

### Exercise 11 — Failback

The old primary comes back online after standby was promoted. Should applications switch straight back to the old primary?

**Hint:** No. Isolate it, resync the old node onto the new timeline, and verify it is eligible to rejoin the cluster.

### Exercise 12 — Choosing a Strategy

A system tolerates at most 5 minutes of data loss and must recover within 10 minutes after a node failure. Will daily backups alone meet those goals?

**Hint:** Usually no. Replication/HA is needed to reduce RTO and backup/log archiving close enough to meet RPO; actual failover and restore must be tested.

### Exercise 13 — Logical Replication

Does PostgreSQL logical replication automatically copy all DDL, roles, and sequences like physical replication?

**Hint:** No. Logical replication focuses on data changes in published tables; schemas, roles, sequences, and other objects require separate handling depending on the case.

### Exercise 14 — Recovering from Accidental Deletion

A table was accidentally dropped while other tables continued receiving valid transactions. Why can restoring all of production to a pre-incident point cause problems?

**Hint:** It can lose valid transactions after the recovery point. Usually you restore to an isolated environment and extract the needed table or rows.

---

**Key Takeaway:** Backups preserve recovery points; replication maintains copies of changes; HA coordinates service switchover when a node fails. Replicas enable rapid failover yet also propagate deletes or bad data. Backups are only trustworthy when log chains and retention are protected, copies exist outside the primary failure domain, and restores have been tested. Set RPO/RTO by business requirements, engineer quorum/fencing to avoid split-brain, and drill both restores and failovers to measure real recovery durations and data loss.
