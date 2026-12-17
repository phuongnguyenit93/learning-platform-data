# Logical Backups and Physical Backups: Scope and Purpose

An online store has a database storing customers, orders, payments, products, and inventory history. An employee accidentally drops the pricing table; a few days later, the storage server fails. Both incidents require data recovery, yet the recovery methods can differ dramatically.

If only a single table or subset of records needs to be brought back, a logical export is often convenient. If the entire database must be rebuilt after losing a server, a physical backup is usually better suited. If the system must be restored to its exact state just before the accidental deletion, a base backup combined with transaction logs for point-in-time recovery may be required.

**Logical backup** saves database structure and data as objects or statements that the DBMS can reinterpret. **Physical backup** saves the database's storage components in a format the engine can use to reconstruct the data state. The two approaches differ in scope, speed, portability, and recovery capabilities.

This lesson belongs to the **Basic Operations** chapter of the **DATABASE_FUNDAMENTALS** module. It helps learners understand database management systems, table structures, transactions, and data store operations principles. After this lesson, learners can:

1. Explain the difference between logical backups and physical backups.
2. Choose a backup type by goal: object recovery, data migration, full system recovery, or point-in-time recovery.
3. Identify essential components in a backup strategy such as schemas, data, roles, configuration, and transaction logs.
4. Understand the roles of consistency, RPO, RTO, retention, and restore testing.
5. Perform or read basic backup/restore examples across PostgreSQL, MySQL/InnoDB, SQL Server, and SQLite.

Command examples in this lesson illustrate workflows. Adjust databases, paths, privileges, versions, and retention policies for real environments; never run overwriting restore commands on production without an approved plan.

## 1. What Are Logical Backups and Physical Backups?

### 1.1. Logical Backup

A logical backup extracts database content into a logical representation, such as:

- Statements to create schemas, tables, views, indexes, constraints, functions, and tool-supported objects.
- Row data represented as `INSERT`, `COPY`, or tool-specific export formats.
- Metadata needed by the restore tool to rebuild objects.

When restoring, the DBMS reads the export and replays the object-creation and data-loading operations. Depending on the tool, the backup can typically be used to selectively restore a database, schema, table, or group of objects.

Example:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

INSERT INTO customers (customer_id, email)
VALUES (101, 'user-101@example.test');
```

This is a human-readable logical representation. Real logical backups may use compressed or binary formats rather than plain text SQL files.

### 1.2. Physical Backup

A physical backup saves the storage units used by the database engine, such as:

- Data files, pages/blocks, or datafiles.
- Control files, storage metadata, and structures needed to identify the database.
- Transaction logs, write-ahead logs (WAL), redo logs, or log backups needed for recovery.
- Associated tablespaces/filegroups and storage components.

When restoring, the engine restores the files/blocks in its own native format and then applies necessary logs to bring the database to a consistent state.

Physical backups are usually tightly coupled to the DBMS, engine, version, cluster architecture, and file layout. They are well suited for full database/instance recovery or disaster recovery, rather than acting as a universal data interchange format.

### 1.3. Do Not Equate Physical Backups with Arbitrary File Copying

Copying a database directory while the server is actively writing can produce an inconsistent set of files. A database spans multiple files updated at different moments; a filesystem copy uncoordinated with the transaction log can capture a mid-flight state.

A true physical backup must use a mechanism supported by the DBMS/engine, or a coordinated storage snapshot that guarantees consistency (e.g., freeze/quiesce, checkpoint, atomic snapshot per engine guidelines). **Simply copying data files does not produce a valid backup.**

## 2. Comparing Scope and Purpose

| Criterion | Logical Backup | Physical Backup |
| --- | --- | --- |
| Content | Schemas, data, and objects at a logical level. | Files/pages/blocks and logs in engine-native format. |
| Recovery unit | Can select databases, schemas, tables, or objects if supported by the tool. | Typically restores databases, tablespaces, filegroups, or instances; granular restore depends on engine. |
| Portability | Often easier to move data across compatible environments/versions. | Usually tied to engine, version, platform, and storage layout. |
| Backup/restore speed | Can be slow on large data since objects and rows must be read, parsed, and loaded individually. | Often faster on large databases because it works at the file/page and log level. |
| Size | Can be smaller or larger depending on data, format, compression, and objects. | Can be large; can leverage compression, incremental/differential backups depending on tool. |
| Point-in-time recovery | Not provided by a single export alone; requires log/change streams and extra workflow. | Commonly pairs a base backup with WAL/redo/binlog/log backups for PITR. |
| Single-table recovery | Usually more convenient. | Can be complex or require restoring to an auxiliary environment and extracting. |
| DBMS dependency | Depends on export syntax/format and compatibility. | Strongly dependent on engine and file/log format. |
| Typical use cases | Data migration, table/schema backup, inspection, object-level recovery. | Disaster recovery, large database recovery, instance rebuilds, and PITR. |

Neither type is universally better. The right question is: **what needs to be recovered, to what point in time, within how long, and on what platform?**

### 2.1. Selection Examples by Incident

| Incident | Common Appropriate Approach | Reason |
| --- | --- | --- |
| A configuration table was accidentally dropped | Logical backup of the schema/table or restore auxiliary copy and extract. | Only a small object is needed without replacing the entire live database. |
| Need to move a database to a new environment | Logical export/import or dedicated migration tool. | Needs to recreate objects and data in the target environment. |
| Total loss of volume containing datafiles | Physical backup and required logs. | Must rebuild files/cluster at the engine level. |
| Large database needs fast recovery | Physical full/base backup, incremental/differential, and transaction logs per engine. | Row-by-row logical restore takes too long. |
| Accidental deletion at 14:05, discovered at 14:20 | Pre-incident base backup + logs to PITR to just before the bad action; then extract needed data. | A single export file cannot reconstruct state at 14:04 without logs/change history. |
| Need just 20 customers for testing | Filtered and masked logical query/export. | Reduces data scope and applies purpose-built sanitization. |

### 2.2. Backups Are Not Replication or High Availability

Replication maintains a continuously updated copy to improve availability or offload reads. It does not protect against an erroneous operation that immediately replicates.

For instance, if an accidental `DELETE` is committed and replication is healthy, the deleted records may vanish from the replica too. Backups with history and retention allow returning to an earlier state; a replica alone may not.

| Mechanism | Primary Goal | Replaces Backups? |
| --- | --- | --- |
| Replication | Near-real-time copy, failover/read offloading. | No. Logical errors can propagate to replicas. |
| High availability/failover | Reduce downtime when a node fails. | No. Failover does not restore data validly deleted at the DBMS level. |
| Backup | Store historical state for recovery from loss/corruption. | Is the historical recovery mechanism; must be tested. |
| Archive/log retention | Retain change history for PITR/audit by design. | Does not replace base backups; usually combined with them. |

## 3. Choosing a Strategy by Recovery Requirements

Before selecting tools, clarify four requirements:

- **Scope:** one row, table, schema, database, cluster, or entire instance?
- **Recovery point:** latest snapshot or recovery to a specific point in time?
- **Recovery time:** how long can the system stay offline?
- **Target environment:** same DBMS/version, newer version, different platform, or isolated environment?

### 3.1. RPO — Recovery Point Objective

RPO is the maximum acceptable data loss, usually expressed in time. If RPO is 15 minutes, backups/log replication must be designed so that upon failure, unprotected data does not exceed that window.

Example: taking only a nightly logical backup could leave almost a full day of data exposed if the database fails right before the next backup. That schedule cannot meet a 15-minute RPO.

### 3.2. RTO — Recovery Time Objective

RTO is the target duration to bring the service back online after an incident. RTO includes detection time, recovery decision, infrastructure prep, restore, log replay, data verification, reopening access, and confirming application operation.

A small backup does not guarantee a short RTO if restoring is slow or configuration docs are missing. Actual recovery time must be measured, not just backup creation time.

### 3.3. RPO and RTO Drive Backup Schedules

| Example Requirement | Design Considerations |
| --- | --- |
| RPO 24 hours, RTO 8 hours | Daily full backup, logical/physical depending on size and scope; periodic restore tests. |
| RPO 1 hour, RTO 2 hours | More frequent base backups, retained transaction logs/WAL/binlog; automated restore and verification. |
| RPO a few minutes, RTO under 30 minutes | Engine-appropriate physical/base backup + continuous log archiving, standby recovery infrastructure, log monitoring, and failover/restore drills. |

These are illustrative examples, not universal templates. RPO/RTO must be approved by system owners and business stakeholders based on outage and data-loss impact.

## 4. Logical Backups: Tools and Workflows

Logical backups are convenient when choosing specific objects, migrating schemas/data, or creating datasets for other environments. Export tools can produce SQL text or custom archive formats.

### 4.1. PostgreSQL: pg_dump and pg_restore

```bash
# Export a database to a custom archive.
pg_dump -Fc -f appdb.dump appdb

# Inspect the list of objects in the archive.
pg_restore --list appdb.dump

# Create an empty target database (run under a role with appropriate privileges).
createdb appdb_restore

# Restore the archive into the target database.
pg_restore -d appdb_restore appdb.dump
```

`pg_dump` creates a logical dump of one database. Custom format `-Fc` allows `pg_restore` to select objects and supports parallel restore. Plain SQL format can be used if human readability or running via an SQL client is desired, though object selection and restore control differ.

Commonly used options:

| Option | Meaning |
| --- | --- |
| `-Fc` | Custom archive format. |
| `-Fp` | Plain SQL format. |
| `-s` | Export schema only, no data. |
| `-a` | Export data only, no schema. |
| `-t table_name` | Select a specific table (understand dependent object limits). |
| `-j N` of `pg_restore` | Parallel restore with N jobs when format/structure supports it. |

Schema-only export example:

```bash
pg_dump --schema-only -Fc -f appdb_schema.dump appdb
```

### 4.2. Logical Dumps Do Not Necessarily Include Cluster-Wide Settings

`pg_dump` backs up one database; cluster-wide objects such as roles and tablespace definitions are not included as a complete cluster backup. Globals can be exported separately with:

```bash
pg_dumpall --globals-only > cluster_globals.sql
```

When restoring, create roles/tablespaces and prepare privileges beforehand or follow an appropriate workflow. Never store role passwords/secrets in unprotected places.

### 4.3. MySQL: mysqldump

For InnoDB tables, `mysqldump --single-transaction` can create a consistent snapshot without locking all tables for writes throughout the dump, under supported conditions. Example:

```bash
mysqldump \
  --single-transaction \
  --routines \
  --events \
  --triggers \
  --databases appdb \
  > appdb.sql

# Restore to the target server/database per dump contents.
mysql < appdb.sql
```

Notes:

- `--single-transaction` suits transactional tables like InnoDB; it does not provide the same consistent snapshot for non-transactional storage engines.
- Avoid concurrent DDL such as `ALTER TABLE`, `DROP TABLE`, `RENAME TABLE` on tables being dumped; DDL can break snapshot assumptions.
- Check routines, events, triggers, users/grants, and required objects; do not assume all server-level metadata sits in a single database dump.
- Syntax, privileges, and compatibility depend on the MySQL/MariaDB version and client tools.

### 4.4. SQL Server: BACPAC and Logical Exports

SQL Server offers tools to export databases as BACPAC packages (schema and data) to move databases across supported environments/versions/services. A BACPAC is a logical package; it differs from native `.bak` backups used for SQL Server's native backup/restore mechanism.

BACPAC is useful for migrations or moving databases of suitable size and features. It does not replace a native full/differential/log backup strategy for disaster recovery and PITR.

### 4.5. SQLite: .dump

The SQLite CLI has a `.dump` command to export a database into replayable SQL statements:

```bash
sqlite3 app.db ".dump" > app.sql

# Create a target database from the dump.
sqlite3 restored.db < app.sql
```

This is a schema/data logical backup. For large databases or fast file-level copies, SQLite's backup API and `.backup` command are often better suited.

## 5. Physical Backups: Tools and Workflows

Physical backups operate on engine-format files/pages/logs. For a running database, use a supported online backup method or properly coordinated snapshots.

### 5.1. PostgreSQL: Base Backups and WAL

PostgreSQL uses WAL (Write-Ahead Logging) to record changes. A physical backup strategy typically combines:

1. **Base backup:** a consistent physical copy of the cluster at a point in time.
2. **WAL archive:** continuous WAL segments after the base backup point to replay during recovery.
3. **Recovery configuration:** instructions telling PostgreSQL where to fetch WAL and when to stop.

Example creating a base backup:

```bash
pg_basebackup \
  -D /backups/postgres/base_2026_12_15 \
  -Fp \
  -X stream \
  -P
```

This illustrates a plain-format physical backup into a target directory. An empty directory, replication privileges, connection settings, and sufficient disk space are required. `-X stream` fetches WAL needed during the backup over a separate stream; continuous WAL archiving is still required for PITR after the base backup completes.

Physical backups generally must be restored using a compatible PostgreSQL version, normally the same major version; it is not a major-version upgrade method. When restoring to a different host, check tablespace paths and use appropriate tablespace mappings if storage locations differ. Configuration files such as `postgresql.conf`, `pg_hba.conf`, or `pg_ident.conf` may reside outside the data directory and must be managed/restored separately.

An archive configuration may use `archive_mode` and `archive_command`. Design an independent WAL archive repository, handle retries, and monitor for archiving failures; never delete WAL still needed by any unexpired backup.

### 5.2. PostgreSQL Point-in-Time Recovery (PITR)

For PITR, restore the base backup into a separate data directory, supply the needed WAL, and configure `restore_command` and the desired recovery target. On modern PostgreSQL, create a `recovery.signal` file inside the restored data directory to request recovery per configuration.

Conceptual configuration example:

```text
restore_command = 'cp /archive/%f %p'
recovery_target_time = '2026-12-15 14:04:59+07'
recovery_target_action = 'pause'
```

This is illustrative; the copy command must fit the OS and real archive store. Timestamp format, timezone, archive read permissions, and version settings must be verified carefully. Once recovered to the target point, inspect data before promoting/opening for application traffic.

### 5.3. Verifying PostgreSQL Backups

For backups created by `pg_basebackup` with a manifest, `pg_verifybackup` can verify file integrity against the manifest and required WAL depending on version capabilities. This check is useful, yet **does not replace a full test restore and application verification**.

```bash
pg_verifybackup /backups/postgres/base_2026_12_15
```

### 5.4. MySQL/InnoDB: Physical Backups

MySQL/InnoDB physical backups typically use engine-aware tools like MySQL Enterprise Backup or Percona XtraBackup, depending on version, edition, and environment. These tools can copy datafiles while the server runs and then apply redo logs to make the backup consistent per InnoDB mechanics.

General workflow:

1. Run the backup tool with an account holding required privileges.
2. Store the backup on separate storage.
3. Run the prepare/apply-log step per tool instructions.
4. Restore to the data directory or recovery server per version documentation.
5. Start the DBMS and verify consistency, schemas, data, and application behavior.

Never copy individual `.ibd` files or a live data directory and treat them as an independently restorable backup. Tablespace metadata, redo/undo logs, system tablespace, and related configuration must be handled according to the tool.

### 5.5. SQL Server: Native Backups

SQL Server native backups store data pages and required logs in the engine's backup format. Full database backup example:

```sql
BACKUP DATABASE Sales
TO DISK = 'D:\SqlBackups\Sales_full.bak'
WITH INIT, COMPRESSION, CHECKSUM, STATS = 10;
```

Native backups support full, differential, and transaction log backups depending on the recovery model. A `.bak` file is not simply a copy of MDF/LDF folders; SQL Server coordinates the backup process to build a restorable backup set.

### 5.6. SQLite: Online Backups and File Copies

SQLite supports a backup API to create a consistent database snapshot while the database is in use under the API's conditions. From the CLI:

```bash
sqlite3 app.db ".backup 'app-backup.db'"
```

If the database uses WAL mode, do not copy only the active `app.db` file while omitting `app.db-wal` and `app.db-shm`. The WAL may contain committed changes not yet checkpointed to the main file. Use the backup API/CLI or stop the application and follow SQLite's documented checkpoint/backup procedure.

## 6. Full, Differential, and Incremental: Another Classification Axis

Logical/physical describes **in what format the backup stores data**. Full/differential/incremental describes **how much data the backup includes relative to prior backups**. These are two independent classification axes.

| Backup Type | Contents | Typically Needed for Restore |
| --- | --- | --- |
| Full | Entire selected data scope at the time of backup. | The full backup, plus logs if recovering to a later point. |
| Differential | Changes since the most recent baseline full backup. | Latest baseline full + latest differential + required logs. |
| Incremental | Changes since the previous backup point (typically full or incremental). | Baseline full + entire ordered incremental chain + required logs. |

Not all DBMSs or tools use identical terminology. PostgreSQL commonly pairs base backups with WAL archiving; SQL Server has native full/differential/log backups; MySQL physical backup tools may support incrementals in tool-specific ways.

### 6.1. Full and Incremental Chain Example

Suppose:

- Sunday: full backup.
- Monday: incremental A.
- Tuesday: incremental B.
- Wednesday: incremental C.

To restore to end of Wednesday, you need Sunday's full backup and all incrementals A, B, and C in exact order. If incremental B is missing, you cannot simply apply C onto A and expect a complete state.

### 6.2. Differential vs. Incremental

Suppose there is a full backup on Sunday:

- Monday differential contains changes from Sunday to Monday.
- Tuesday differential contains changes from Sunday to Tuesday.
- Wednesday differential contains changes from Sunday to Wednesday.

To restore to Wednesday, you typically need only Sunday's full backup and Wednesday's differential (plus any required log backups). Differentials grow larger until a new full backup is taken.

### 6.3. SQL Server: Full, Differential, and Transaction Log

Example creating full, differential, and log backups:

```sql
BACKUP DATABASE Sales
TO DISK = 'D:\SqlBackups\Sales_full.bak'
WITH COMPRESSION, CHECKSUM;

BACKUP DATABASE Sales
TO DISK = 'D:\SqlBackups\Sales_diff.bak'
WITH DIFFERENTIAL, COMPRESSION, CHECKSUM;

BACKUP LOG Sales
TO DISK = 'D:\SqlBackups\Sales_log_1400.trn'
WITH COMPRESSION, CHECKSUM;
```

Log backups require an appropriate recovery model and log chain. Under the simple recovery model, SQL Server does not support log backups this way; under full or bulk-logged recovery models, the log backup chain must be maintained by design. Never arbitrarily switch recovery models or break the log chain when point-in-time recovery is required.

Illustrative restore sequence:

```sql
RESTORE DATABASE Sales
FROM DISK = 'D:\SqlBackups\Sales_full.bak'
WITH NORECOVERY;

RESTORE DATABASE Sales
FROM DISK = 'D:\SqlBackups\Sales_diff.bak'
WITH NORECOVERY;

RESTORE LOG Sales
FROM DISK = 'D:\SqlBackups\Sales_log_1400.trn'
WITH RECOVERY;
```

This assumes the differential was taken against the exact baseline full backup and the log backup is a valid continuation of the chain. If there are multiple log backups, restore all in sequence; use `WITH RECOVERY` only on the final step when no more logs will be applied. To stop before a bad operation, use an appropriate point-in-time option like `STOPAT` on the final log backup.

Example stopping log restore before an incident timestamp (illustrative time):

```sql
RESTORE LOG Sales
FROM DISK = 'D:\SqlBackups\Sales_log_1400.trn'
WITH STOPAT = '2026-12-15T14:04:59',
     RECOVERY;
```

In practice, verify server timezone/clock, log backup boundaries, and the exact timestamp of the erroneous transaction. Do not apply a `STOPAT` example if the backup chain or log file does not cover that point.

### 6.4. MySQL: Binary Logs and Point-in-Time Recovery

The MySQL binary log (binlog) records data-modification/DDL events according to replication format and settings. When enabled and retained properly, binlogs can be replayed after restoring a baseline backup to recover to a later point.

General workflow:

1. Take a baseline logical or physical backup recording the corresponding binlog position/GTID.
2. Protect and retain binlogs continuously after the backup point.
3. Restore the backup into a recovery environment.
4. Replay binlogs up to just before the incident time or up to the identified GTID.
5. Verify data before opening the application.

If binlogs are not continuously retained or the exact replay starting position is unknown, PITR may be impossible. A logical dump alone does not replace binlogs.

### 6.5. PostgreSQL: Base Backups + WAL Archives

PostgreSQL does not follow the exact same native differential/incremental model as SQL Server. The common model is a physical base backup plus continuous WAL archiving. WAL lets changes be replayed from the backup start point to a chosen recovery target, provided the required WAL chain is complete and valid.

A base backup without needed WAL can only restore to the state guaranteed by the backup itself. For PITR, verify continuous archiving, timelines, retention, and segment retrievability.

## 7. Consistency: Does the Backup Reflect a Valid State?

A useful backup must represent a consistent state of the database. Capturing data while transactions are mid-write without coordination can yield files or tables from different points in time.

### 7.1. Logical Backups and Consistent Snapshots

Logical dumps normally read tables using a consistent snapshot provided by the DBMS. For example, PostgreSQL `pg_dump` uses snapshot mechanisms to dump an active database without halting all writes.

In MySQL, `mysqldump --single-transaction` creates a consistent snapshot for InnoDB. However, concurrent DDL operations and non-transactional tables require separate handling.

### 7.2. Online Physical Backups Require Log Recovery

When a physical backup runs while a database is active, pages/files may be copied at different instants. The engine uses WAL/redo logs to bring the backup to a consistent state during recovery.

This is why you must use official backup tools or engine-certified snapshot procedures. Never assume a filesystem snapshot is valid just because all files were copied.

### 7.3. Cold, Warm, and Hot Backups

| Backup Approach | System State | Characteristics |
| --- | --- | --- |
| Cold/offline backup | Database cleanly stopped or shut down per instructions. | Simple consistency semantics, but requires downtime; file copies can work when the engine is cleanly stopped and all required files are preserved. |
| Hot/online backup | Database continues serving traffic during backup. | Minimizes downtime; requires engine snapshot/log/backup APIs to guarantee consistency. |
| Coordinated snapshot | Storage takes a snapshot inside a DBMS-supported workflow. | Can be fast, but must coordinate quiesce/checkpoint and capture all related volumes/files. |

"Warm backup" is used inconsistently across products; check the specific DBMS/tool documentation instead of assuming universal semantics.

### 7.4. Application-Consistent vs. Crash-Consistent

- **Crash-consistent snapshot:** equivalent to state right after a sudden power loss at a point in time; the DBMS requires log recovery on startup.
- **Application-consistent backup:** the application/DBMS coordinated to capture related components in a more business-consistent state, potentially involving flushes/checkpoints/quiesce.

In systems spanning multiple databases, queues, object storage, and external services, a consistent snapshot of one database alone does not guarantee a consistent snapshot of the entire business state. Synchronization points or workflow-level recovery must be designed.

## 8. Recovering a Single Object from a Backup

Logical backups are usually convenient when restoring a single table or schema. For physical backups, the safe approach is usually restoring into an auxiliary instance/database and extracting the needed object.

### 8.1. Restoring One PostgreSQL Table from a Custom Dump

Given an archive created with `pg_dump -Fc`:

```bash
# Inspect objects in the archive.
pg_restore --list appdb.dump

# Restore a single table into a prepared target database.
pg_restore \
  --dbname=appdb_restore \
  --table=public.price_rules \
  appdb.dump
```

Examine the table's dependencies such as sequences, types, functions, FKs, and referenced tables. Restoring a table in isolation may not recreate all dependent objects automatically as desired. Verify schemas, owners, grants, constraints, and data after restoring.

### 8.2. Why Restore Physical Backups to an Auxiliary Environment?

Suppose a dropped table needs to be recovered without rolling back the entire production database to an older timestamp. The workflow can be:

1. Restore the physical backup and replay WAL/logs into an isolated instance up to just before the incident.
2. Inspect the target table.
3. Logically export the table or selectively copy the data.
4. Reconcile keys, constraints, and data with current production.
5. Perform a controlled import into production or execute an approved data-repair plan.
6. Remove the recovery instance upon completion per policy.

This avoids overwriting valid transactions committed after the incident. However, ID collisions, schema changes, and dependent data must be handled.

### 8.3. Do Not Restore an Entire Old Database Over Production Just to Get One Table

Restoring a full backup replaces newer data, losing valid transactions committed after the backup timestamp. Restore to a separate environment, extract the required portion, and merge according to business rules.

## 9. Building a Backup Schedule and Retention Policy

No single backup schedule fits every system. Schedules should reflect RPO/RTO, rate of data change, database size, storage capacity, restore duration, and retention mandates.

### 9.1. Sample Schedule for a Transactional Database

| Component | Illustrative Schedule | Purpose |
| --- | --- | --- |
| Physical full/base backup | Daily or based on size/workload. | Baseline point to restore the entire database. |
| WAL/binlog/transaction log archive | Continuous or very short intervals. | Minimize data-loss window and support PITR. |
| Logical dump of critical schemas/objects | Daily or prior to major migrations. | Object recovery, migration, and inspection. |
| Configuration/roles export | On change and periodically. | Rebuild privileges, settings, and environment dependencies. |
| Restore drill | Monthly/quarterly or by risk level. | Measure RTO and validate actual recoverability. |

This is a sample for discussion, not a default template to apply blindly. A small, rarely changing database does not need the same schedule as a payment system with a few-minute RPO.

### 9.2. Retention and Dependency Chains

Retention defines how long backups/logs are kept before expiring and becoming eligible for deletion under policy. With incremental/differential backups or WAL/binlogs, a component cannot be deleted merely because it is old if active backups still depend on it.

For example, if Sunday's full backup is the base for Monday–Wednesday incrementals, deleting Sunday's full renders the entire incremental chain unrestorable. Likewise, deleting WAL required by a still-valid base backup breaks recovery to certain targets.

Use the backup tool's catalog/manifest to manage dependencies and retention. Never delete files manually based solely on filenames or creation dates.

### 9.3. Storing Backups Separately from the Source Server

If backups reside on the same volume or under the same administrative account as the database, storage failures, ransomware, or accidental deletion can destroy both data and backups.

Apply the 3-2-1 rule as a guideline:

- Keep at least three copies of data (primary and backups).
- Store on at least two independent media types/storage systems.
- Keep at least one copy offsite or offline/immutable.

In cloud environments, use separate object storage, versioning, retention locks/immutability, and an independent backup account. Verify permissions so database operators cannot arbitrarily delete all backups.

## 10. Protecting Backups

Backups typically contain nearly all critical system data. A dump file left on a laptop or in a publicly readable bucket can cause a worse incident than a breach of the source database.

### 10.1. Encryption in Transit and at Rest

- Use TLS or protected channels when transferring backups over a network.
- Encrypt backups at rest using a managed mechanism.
- Restrict who can decrypt and who can delete backups.
- Separate encryption keys from backup files; if keys are lost, encrypted backups become unusable.
- Maintain proper key rotation, backup, and recovery procedures.

Compression is not encryption. A gzipped file or an archive with a weak password does not replace properly managed encryption.

### 10.2. Least Privilege and Dedicated Backup Accounts

The account creating backups needs only the read/backup permissions required by the tool. Storage and restore accounts should be separated by duty. Never share a superuser account or application credentials across all tasks.

For the backup repository:

- Only the backup service can write to storage locations.
- Only recovery teams can read/restore.
- Application accounts have no permission to delete backups.
- Deletions, retention changes, decryptions, and downloads are audited.
- Secrets and credentials are never written to command history, logs, or open config files.

### 10.3. Immutable/Offline Copies

An immutable backup is protected from modification/deletion for a configured retention period per storage policy. Offline copies are disconnected from regular production networks, reducing the risk of malware or compromised accounts deleting both data and backups.

Immutability does not replace restore testing. A corrupted file or logically broken backup can still sit immutably in storage for months.

### 10.4. Backups Require Sensitive Data Controls Too

Logical dumps can contain SQL statements, text data, emails, financial records, and credentials. Physical backups contain storage-level data and carry the same sensitive information.

Never send real backups over email, chat, or unapproved sharing tools. When backups are needed for testing, restore them into a controlled staging area and run formal masking before handing access to developers/QA.

## 11. Controlled Restore Procedures

A backup is only valuable when it can be restored successfully. Recovery procedures should be prepared before an incident occurs.

### 11.1. General Recovery Steps

1. Identify the incident and blast radius: single object, database, instance, storage, or site.
2. Select the appropriate recovery point: which backup and log point meet RPO.
3. Prepare target infrastructure: DBMS version, storage capacity, network, privileges, and configuration.
4. Retrieve the backup and dependencies: full/base, differential/incremental, WAL/binlog/log backups, keys, and metadata.
5. Verify integrity before restoring if supported by the tool.
6. Restore into an isolated environment or approved target area.
7. Replay logs in exact order and stop at the selected recovery target.
8. Verify schemas, data, constraints, privileges, sequences, and dependencies.
9. Run application smoke tests and confirm with the data owner.
10. Switch traffic/reopen the application per plan; retain evidence and record actual duration.

### 11.2. Avoiding Overwriting Newer Data

If only one table needs recovery, restoring the entire database onto production can erase valid changes committed after the backup. Prefer restoring to an auxiliary environment, extracting the needed portion, and performing a controlled merge.

If the entire database must be replaced, clearly coordinate write cutoff times, handling of in-flight transactions, syncing of latest data, and a fallback plan if the restore fails.

### 11.3. Recovery Requires Configuration and Dependencies Too

A restored database missing roles, extensions, collations, encryption keys, certificates, external tables, file objects, or application config may fail to operate.

Inventory what lives outside the database backup:

- DBMS version, extensions/plugins, and critical settings.
- Roles, grants, ownership, tablespaces/filegroups.
- Secrets, keys, certificates, and connection details.
- Object storage, attachments, and coordinated messages/events.
- Job schedulers, replication slots/subscriptions, and integration configs.

Never store plaintext secrets alongside unprotected backups. Keep references and secret-recovery procedures in an appropriate secret management system.

## 12. Backup Verification and Restore Drills

A backup command exiting with code 0 only proves the tool did not report an error in what it checked. It does not prove the application can run on the restored data.

### 12.1. Three Verification Layers

| Verification Layer | Example | What Remains Unproven |
| --- | --- | --- |
| File/manifest check | Checksums, manifests, sizes, archive listing. | Does not prove DBMS restore or application operation. |
| Restore check | Restoring to a dedicated server/database, replaying logs. | Does not guarantee business logic and external integrations work. |
| Application/business check | Login tests, sample read/write, number reconciliation, FK checks, and reports. | Does not replace full DR workflow drills if external dependencies exist. |

### 12.2. Checking Logical Dumps

For PostgreSQL custom archives:

```bash
pg_restore --list appdb.dump
```

Listing the archive checks that its structure is readable. Perform a test restore into a dedicated database, checking object counts, row counts, sequences, constraints, ownership, and application behavior.

In SQL Server, `RESTORE VERIFYONLY` checks certain properties of a backup set and completeness, yet does not replace an actual restore and post-restore database checks.

### 12.3. Post-Restore Integrity Checks

Checks to perform:

- Database starts up without recovery errors.
- Counts of tables, indexes, views, functions, and schemas match expectations.
- Row counts or key business totals match the backup baseline.
- PK/FK/unique/check constraints are valid.
- Sequences/identity columns continue generating non-colliding values.
- Access privileges and roles are intact.
- The application can execute representative read/write operations.
- Data is recovered to the intended target point within RPO.

Never check only total row counts. A table with matching row counts can still contain wrong values or miss critical record subsets.

### 12.4. Periodic Restore Drills

Schedule restore drills based on risk. During each drill, record:

- Backup ID, timestamp, and files/logs used.
- Time spent provisioning infrastructure, restoring, and replaying logs.
- Actual recovery point and any lost data.
- Schema, data, and application test results.
- Issues with privileges, encryption keys, disk capacity, versions, or documentation.
- Remediation actions and owners.

Without a recent successful restore test, there is insufficient evidence to claim a backup strategy meets RTO.

## 13. Common Mistakes in Backup and Restore

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Only nightly logical backups when RPO is minutes | Loses too many changes since the last dump. | Pair with log archive/binlog/transaction logs or suited backup mechanism. |
| Copying live database files with normal OS commands | Files may be out of sync or missing WAL/redo. | Use online backup APIs/engine-aware tools or supported snapshots. |
| Treating a replica as a backup | Accidental deletes/bad logic replicate. | Maintain independent historical and immutable/offsite backups. |
| Having full backups without needed WAL/binlogs/logs | Cannot perform PITR or complete recovery. | Monitor continuous archiving and backup chain dependencies. |
| Deleting baseline fulls while incrementals depend on them | Incremental chain cannot be restored. | Retention-aware cleanup via catalog/manifest. |
| Backing up only schemas without data or vice versa | Restore misses objects or records. | Clarify scope and verify backup contents. |
| Forgetting roles/grants/config/keys | Restored database cannot be accessed or decrypted by apps. | Inventory off-DB components and safeguard keys. |
| Restoring directly over production to recover one table | Overwrites newer data. | Auxiliary restore, extract, and controlled merge. |
| Only checking that backup files exist | Files may be corrupted or unrestorable. | Verify, run restore drills, and smoke-test apps. |
| Not measuring restore time | RTO is merely an assumption. | Measure actual times via drills. |
| Storing backups on same host/credentials as database | Outages or ransomware can wipe both. | Separate sites, accounts, storage, and keep immutable/offline copies. |
| Losing encryption keys | Encrypted backups cannot be decrypted. | Manage and test key recovery independently. |
| Widely sharing dumps containing sensitive data | Data leak even if production is unbreached. | Least privilege, encryption, auditing, and masking before test use. |
| Not recording timestamps/timezones | PITR may stop at the wrong moment. | Use timezone-aware timestamps, synced clocks, and verified incident times. |

## 14. Applied Exercises with Solutions

### Exercise 1 — Distinguishing Backup Types

An SQL file containing `CREATE TABLE` and `INSERT` statements belongs to which backup type?

**Answer:** Logical backup, because contents are represented at the schema and row-data level for the DBMS to re-execute.

### Exercise 2 — Datafiles

An engine-aware tool copies data files and required logs to restore a database in DBMS format. Which backup type is this typically?

**Answer:** Physical backup, because it operates on files/pages/logs in the engine's native storage format.

### Exercise 3 — Copying a Live Database Directory

Why should you not simply copy the data directory while the DBMS is actively writing?

**Answer:** Files can be updated at different moments. Without coordinating with transaction logs or a backup API, the copy can be inconsistent and unrestorable.

### Exercise 4 — Choosing Backups for Environment Migration

A team needs to move a schema and its data to a new database on a compatible DBMS version. Which backup type should they consider first?

**Answer:** Logical export/import is usually convenient because you can select schemas/objects and rebuild data in the target environment. Check compatibility and dependencies.

### Exercise 5 — Choosing Backups After Losing an Entire Server

Both the database server and data volumes are lost. Which recovery path is typically appropriate?

**Answer:** Physical backup along with required logs to rebuild the cluster/database on new infrastructure. Configuration, roles, keys, and off-DB dependencies may also need restoring.

### Exercise 6 — RPO

A system runs only a logical dump every 24 hours. If the database fails just before the next dump, roughly what is the maximum potential RPO?

**Answer:** Nearly 24 hours, depending on the timing and success of the latest backup. This schedule cannot meet an RPO of a few minutes.

### Exercise 7 — RTO

A backup takes 5 minutes to create, but restoring, replaying logs, and testing the application take 3 hours. Can the actual RTO be 5 minutes?

**Answer:** No. RTO includes the entire time to bring the service back, not just backup creation time. In this example, actual recovery time is at least roughly 3 hours plus detection/prep/cutover steps.

### Exercise 8 — Full and Incremental

There is a Sunday full backup and Monday, Tuesday, and Wednesday incrementals. Which backups are needed to restore to Wednesday?

**Answer:** Sunday's full and all of Monday, Tuesday, and Wednesday incrementals in exact order, plus needed logs if recovering beyond the backup point.

### Exercise 9 — Full and Differential

There is a Sunday full backup and a Wednesday differential backup. What is typically required to restore to the Wednesday differential?

**Answer:** Sunday's full and the latest Wednesday differential, plus required transaction logs if advancing to a later point.

### Exercise 10 — PostgreSQL PITR

To recover PostgreSQL to 14:04 before a `DELETE` ran at 14:05, what components are needed?

**Answer:** A valid base backup taken prior to the incident, continuous and valid WAL archives from the base backup to the recovery target, and restore/PITR config with the right timezone. Restore to a separate environment and verify before opening to the application.

### Exercise 11 — MySQL Consistent Snapshot

Does `mysqldump --single-transaction` guarantee a consistent snapshot for every storage engine and concurrent DDL?

**Answer:** No. This option fits transactional tables like InnoDB. Non-transactional tables and concurrent DDL must be handled separately.

### Exercise 12 — SQL Server Log Chain

A database uses the full recovery model but does not save transaction log backups continuously. Can you assume PITR is always possible?

**Answer:** No. You must maintain a log backup chain and retain all required log files. Missing a link can prevent recovery to certain targets.

### Exercise 13 — Restoring a Single Table

A table was accidentally dropped while other tables continued receiving valid transactions after the backup. Why restore into an auxiliary instance and extract the table?

**Answer:** Restoring the whole database over production would overwrite newer data. An auxiliary restore lets you extract just the table, reconcile dependencies, and merge into current state.

### Exercise 14 — Verifying Backups

A backup tool's verify command succeeds. Is that sufficient proof that the application can run after a restore?

**Answer:** Not yet. You must perform an actual restore, verify schema/data/constraints/privileges, and run application smoke tests. File/manifest verification is only one layer.

### Exercise 15 — Backups and Replication

A database has a synchronous replica. Can backups be skipped because the replica always has the latest data?

**Answer:** No. Accidental deletes or bad data can be replicated. Independent historical backups, retention, and restore drills are still required.

## 15. Backup Strategy Design Checklist

Before signing off on a backup strategy:

1. **Scope:** identify which databases, clusters, roles, schemas, tables, files, and dependencies need backing up.
2. **Objectives:** define RPO, RTO, and incident recovery scenarios.
3. **Backup type:** choose logical, physical, or hybrid; distinguish full/differential/incremental from logical/physical.
4. **Consistency:** verify snapshot mechanisms, WAL/redo handling, and online/offline requirements.
5. **Logs:** retain continuous WAL/binlog/transaction logs if PITR is needed; monitor archive gaps.
6. **Retention:** protect dependency chains; never delete needed baseline/logs.
7. **Storage:** keep independent/offsite/immutable copies; separate privileges and accounts.
8. **Security:** encryption, key management, least privilege, and auditing.
9. **Verification:** checksums/manifests, test restores, and application smoke tests.
10. **Drills:** measure actual restore time, recovery points, and manual steps.
11. **Documentation:** record commands, versions, privileges, backup locations, dependencies, and owners.
12. **Review:** revisit after migrations, DBMS upgrades, schema changes, storage changes, or RPO/RTO updates.

## Key Takeaways

**Logical backups store the database at the object and data level; physical backups store storage components in engine-native format.** Logical backups are usually convenient for migrations or recovering schemas/tables. Physical backups are typically better suited for recovering large databases, rebuilding instances, and combining with transaction logs for point-in-time recovery.

Logical/physical is one classification axis; full/differential/incremental is another. A sound strategy defines scope, consistency, RPO, RTO, log archiving, retention, and off-DB recovery dependencies. Backups do not replace replication, and replicas do not replace historical backups.

Keep backups isolated from source systems, encrypt them, and restrict access. Most importantly, **perform regular restore tests** in an isolated environment, inspect the data, and run the application. Only when recovery procedures have been practiced and measured does an organization have evidence that its backups truly meet operational goals.
