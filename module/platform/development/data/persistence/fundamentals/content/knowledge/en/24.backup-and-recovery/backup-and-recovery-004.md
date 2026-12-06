# Full Backups and Incremental Backup Forms

> **Chapter:** Backup and Recovery  
> **Scope:** `DATA_PERSISTENCE_FUNDAMENTALS` — understanding durable data storage, schemas, queries, transactions, concurrency control, and persistence boundaries for Java; handling connection errors, data evolution, security, backup/restore, and efficient operations.

## Learning Objectives

After this lesson, learners can:

1. Distinguish **full backups**, **incremental backups**, and **differential backups** by comparison baseline, recovery chain, and storage cost.
2. Distinguish **physical** from **logical** backups, and explain the distinct roles of **WAL/continuous archiving** and **point-in-time recovery (PITR)** in PostgreSQL.
3. Build a backup schedule based on **RPO**, **RTO**, change volume, and retention period; recognize the risk of losing a link in the backup chain.
4. Describe how to create/restore base backups and incremental forms appropriate for the PostgreSQL version, without confusing file copying or replication with a consistent backup.
5. Design procedures for **verifying backup files, test-restoring, reconciling data, protecting encryption keys**, and testing the Java application post-restore.

## 1. Why not simply copy data once a day?

Suppose a Java order-management application uses PostgreSQL. The database holds millions of orders, payments, and inventory ledger entries. Each hour only a fraction of the data changes, yet transactions arrive continuously.

If a **full backup** is created every night, post-incident recovery can be straightforward because only one corresponding copy is needed. However, large full backups consume time, I/O, and storage. With only a 00:00 backup, a failure at 16:00 the next day risks losing changes after the backup point unless there is an additional mechanism capturing changes for recovery.

Incremental backup forms solve the problem of **not copying the entire dataset on every run**. In return, they introduce dependencies on earlier copies and require precise restore procedures.

**Core definition:** A backup is durably stored data sufficient to **restore a consistent state toward a defined objective**. A directory holding a few data files or a copy of a running replica does not necessarily satisfy that condition.

## 2. How do full, incremental, and differential backups differ?

The three terms describe the **data scope captured in each backup run**; how "changed data" is identified depends on the technology and tool.

| Type | What is backed up? | What is needed to restore? | Key trade-off |
| --- | --- | --- | --- |
| **Full** | All data within the backup scope at a consistent point. | One suitable full backup, plus logs to advance past the backup point. | Large and slower to create, yet more independent. |
| **Incremental** | Changes since the **most recent backup in the chain**, whether full or incremental. | The root full backup and **every** consecutive incremental up to the target point. | Smaller/faster backups when change rate is low; restore depends on multiple links. |
| **Differential** | Changes since the **most recent full backup**. | The root full backup and the appropriate latest differential. | Each differential tends to grow until the next full; restore usually needs fewer links than incremental. |

Example:

```text
Monday:      F0 = full backup
Tuesday:     I1 = changes from F0 to Tuesday
Wednesday:   I2 = changes from I1 to Wednesday
Thursday:    I3 = changes from I2 to Thursday

Restore to Thursday using incrementals:
    F0 -> I1 -> I2 -> I3

If using differentials:
Monday:      F0 = full backup
Tuesday:     D1 = changes since F0
Wednesday:   D2 = changes since F0
Thursday:    D3 = changes since F0

Restore to Thursday using differentials:
    F0 -> D3
```

This is a **conceptual model**. A specific tool may use block-level change tracking, WAL summaries, checksums, snapshots, or custom mechanisms to identify changes. Do not assume every database management system has a native command named `DIFFERENTIAL BACKUP`.

### 2.1. Does "changes" mean bytes, blocks, or records?

Updating a database row from `status='NEW'` to `'PAID'` does not mean the backup contains only a few bytes of the word `PAID`. At the physical level, the tool may have to back up **modified blocks/pages**. At the logical level, the tool must know exact row-level or event-level changes to reconstruct state; `pg_dump` by default does not track such deltas automatically.

Backup scope also includes metadata: chain info, version, checksums/manifests, related configurations, and required logs. If you keep only the changed-block payload while losing the manifest or root backup, the incremental may no longer be usable.

## 3. Is a full backup truly "complete"?

The word **full** is only meaningful once the **backup subject** is explicitly defined:

| Scope | May contain | May omit |
| --- | --- | --- |
| Full physical backup of a PostgreSQL cluster | Data files and components required for physical cluster recovery, when created with a valid tool. | Out-of-DB secrets, object storage, payment systems, certain configs/keys outside backup scope. |
| Full logical backup of **one database** (`pg_dump`) | Schema and data of that database per dump options. | Entire cluster, global users/roles, other databases, WAL logs for PITR. |
| Single-table backup | Table data per chosen method. | Foreign keys/sequences/triggers/roles/other relations needed by the full application. |
| Disk snapshot | Volume bytes at snapshot time per platform mechanism. | Transaction consistency if snapshot is uncoordinated with DB/WAL; other volumes. |

In Java systems, finishing a database restore while missing attachments in object storage can still render orders unusable. List **all components required for business consistency**: DB, schema migration config, blobs, encryption keys, outbox events, and systems holding independent data.

## 4. PostgreSQL: physical backup, logical backup, and WAL

### 4.1. Physical base backup

A **physical backup** stores data in PostgreSQL's storage layout. `pg_basebackup` creates a **consistent base backup** while the server is running (with appropriate replication privileges and configuration).

Illustrative example run from an authorized backup host into storage **separate from the running database volume**:

```bash
# Run in an operational environment configured with proper privileges/paths.
# Create a physical base backup in plain format.
pg_basebackup \
  --host=db-primary.example.internal \
  --username=backup_user \
  --pgdata=/backups/pg/full-2026-11-22 \
  --format=plain \
  --wal-method=stream \
  --progress
```

The `--wal-method=stream` option collects the WAL needed for base backup consistency during creation. This does not mean the system **automatically holds all WAL for subsequent days** to support PITR. To advance to a point after the backup, you must still continuously manage required WAL and recovery targets.

Never casually copy the data directory (`PGDATA`) with a file-copy command on a cluster accepting writes and call it a full backup. Uncoordinated copies can read files from different points in time; the cluster is not guaranteed to recover from such a file set.

### 4.2. Logical backup

A **logical backup** stores object definitions and data at a logical level, suited for moving data across environments, selecting tables/databases, or handling controlled migrations.

```bash
# Logical backup of one database in custom format.
pg_dump \
  --host=db-primary.example.internal \
  --username=backup_user \
  --format=custom \
  --file=/backups/pg/app-2026-11-22.dump \
  appdb

# Inspect the list of objects inside the dump.
pg_restore --list /backups/pg/app-2026-11-22.dump

# Extract globals (e.g., roles), if recovery scope requires them.
pg_dumpall \
  --host=db-primary.example.internal \
  --username=backup_user \
  --globals-only \
  --file=/backups/pg/globals-2026-11-22.sql
```

`pg_dump` normally takes a consistent logical snapshot of the database it reads within supported scope; however, dumping one database **does not automatically back up roles, tablespace definitions, other databases, or WAL**. A logical dump is not a WAL stream replayable to arbitrary timestamps. Use `pg_restore` matching the backup format, role privileges, and target database creation plan.

**Avoid a common misconception:** `pg_dump -t some_table` is not an incremental backup just because it is small. It is a **partial-scope** backup; it has no mechanism to automatically detect rows changed since a full backup. Writing a custom dump of rows with `updated_at > last_backup` also fails to be a proper incremental if it misses deletes, key changes, in-flight transactions, or clock skew.

### 4.3. WAL and continuous archiving

PostgreSQL writes the **write-ahead log (WAL)** for required changes before the corresponding data pages are durably written. In a backup/restore strategy, **WAL segments** can be archived continuously to combine with a base backup and recover to a point after the base backup.

```mermaid
flowchart LR
    B["Physical base backup F0"] --> R["Restore cluster"]
    W["Continuous WAL archive"] --> R
    R --> P["Replay WAL to recovery target"]
    P --> V["Verify and bring application into service"]
```

A WAL archive **differs** from incremental snapshots in the F0 + I1 + I2 sense. WAL contains the history needed for redo/recovery, not merely a list of final changed blocks. Required WAL segments must be **continuous**, timeline-compatible, and retained per recovery targets; missing a single segment can stop recovery from reaching the target.

For `PITR` (*point-in-time recovery*), you need a suitable base backup, the required WAL from the backup point to the target, and recovery settings matching the PostgreSQL version. You cannot assume `pg_dump` alone enables PITR, nor does increasing full-backup frequency completely replace retaining WAL.

## 5. Incremental base backups in PostgreSQL: version-dependent

**PostgreSQL 17 onward** introduced **native incremental base backups** powered by WAL summaries, coordinating `pg_basebackup` and `pg_combinebackup`. This is distinct from simply archiving WAL.

Key design considerations:

1. The server must configure and run **WAL summarization** (e.g., `summarize_wal = on`) appropriately, retaining enough summary data for the incremental interval.
2. Each incremental run references the **backup manifest** of an earlier base backup in the chain to identify changed blocks to write.
3. Retain the **root full backup, related incrementals, and metadata/manifests** until they are no longer needed by any restore point still within retention.
4. When restoring, use `pg_combinebackup` to reconstruct a complete physical base backup from the valid chain, then start/recover the cluster per the version-appropriate procedure, WAL, and target.
5. Only after testing chain assembly and **actually starting the database and verifying the application** do you have proof the backup plan works.

**Illustrative command skeleton** for supported versions:

```bash
# Step 1: Full physical backup (after configuring WAL summarizer).
pg_basebackup -D /backups/full -Fp -Xs -P

# Step 2: Incremental based on the full backup's manifest.
pg_basebackup \
  --incremental=/backups/full/backup_manifest \
  -D /backups/inc-1 -Fp -Xs -P

# Step 3: Next incremental based on inc-1's manifest.
pg_basebackup \
  --incremental=/backups/inc-1/backup_manifest \
  -D /backups/inc-2 -Fp -Xs -P

# Step 4: Reconstruct a complete physical base backup.
pg_combinebackup \
  /backups/full /backups/inc-1 /backups/inc-2 \
  -o /restore/combined
```

This is not a one-click deployment script: you must configure connection/auth endpoints, pick non-existent or eligible paths, match binary versions, manage WAL retention, use independent storage, and prepare recovery conditions on an isolated host. Check the help/manual for your **exact PostgreSQL version** before running; on versions prior to PostgreSQL 17, do not assume `pg_basebackup` supports the incremental flags above.

Dedicated backup tools like **pgBackRest** or **Barman** also implement full/incremental/differential policies or delta storage strategies, depending on tool and version. Never mix formats or manifests across different tools and assume they can form a chain just because both are labeled "incremental."

## 6. The recovery chain is a risk requiring governance

### 6.1. Dependencies across copies

Suppose you have `F0` and three incrementals `I1, I2, I3`:

```text
F0 ---> I1 ---> I2 ---> I3
       ^       ^       ^
       |       |       |
   Full chain needed to reconstruct I3 point
```

If `I2` is lost or its manifest is incompatible, having `I3` still does not guarantee reconstructing the final point. With differential `D3`, restore usually needs `F0 + D3`, though `D3` can be larger than `I3` because it holds cumulative changes since `F0`.

| Risk | Incremental | Differential | Full |
| --- | --- | --- | --- |
| Losing a mid-chain copy | Can render dependent later points unrecoverable | Fewer dependencies as long as full and target differential remain | Each full backup is more independent |
| Processing steps at restore | Can be many | Usually fewer | Usually fewest |
| Backup size when changes are small | Usually small | Can grow until next full | Large |
| Ability to meet RTO | Depends on chain length and combine/replay speed | Often favorable with full + one diff | Simple chain, though full transfer volume remains large |

No option is universally optimal. More frequent full backups shorten chains at higher I/O cost; incrementals shrink daily transfer volume while increasing chain dependencies; differentials balance chain length and size against restore goals. With block-level incrementals, the proportion of touched blocks also matters: workloads writing small data across many pages can yield larger backups than row-change counts suggest.

### 6.2. Retention rules must follow dependencies, not file age alone

A flawed rule is "delete all backup files older than 7 days" without checking chains. If you keep incremental `I8` yet delete full `F0` or an intermediate `I3` that `I8` depends on, the latest copy may become unrestorable.

A retention system must:

- Identify protected **restore points** and all dependencies of each restore point.
- Retain full backups along with required incrementals/differentials, manifests, WAL, and metadata for active points.
- Delete dependencies only when certain no remaining restore point requires them.
- Never apply object-storage lifecycle rules independently of backup-chain metadata.
- Keep copies off-host/off-region and consider immutable/WORM object storage when defending against ransomware.

## 7. RPO and RTO drive the backup schedule

**RPO (Recovery Point Objective)** is the maximum acceptable data loss measured by recovery point. **RTO (Recovery Time Objective)** is the target time to restore service after disruption.

Example of a system keeping only nightly full backups:

```text
Day 1, 00:00  Full backup succeeds
Day 1, 12:00  System continues recording normal orders
Day 1, 16:00  Server/storage fails and current data cannot be salvaged

Without WAL archiving or newer backups:
    Can potentially restore only to the 00:00 full point
    => Transactions after that point are at risk of loss.
```

With an appropriate backup chain and continuous WAL archiving, you can shrink the gap between the recovery point and the incident, depending on durably persisted WAL, timelines, and failure type. Never promise "at most 1 minute of data loss" merely because archiving is enabled: monitor **archive lag**, verify the latest truly safe WAL position, and test restores.

| Objective | Impact on design |
| --- | --- |
| Strict RPO | Requires WAL/replication/backup with measured lag and matching durability guarantees. |
| Short RTO | Requires bounding full download, incremental combine, WAL replay, verification, and traffic switchover time. |
| Very large database | Consider less frequent fulls + incremental/differential, bandwidth, dedup, restore staging. |
| High write load | Measure I/O/WAL, backup duration, and replication impact; consider offloading backups to standby per tool support. |
| Multi-year data retention | Retention, archives, ability to read old backups, metadata, and long-term encryption keys. |

**Do not use backup frequency as the sole proxy for safety.** A backup every 5 minutes sitting on the same failing disk as the primary can be wiped out completely. A backup chain with valid checksums that has never been test-restored does not prove RTO is met.

## 8. Backup consistency and transaction boundaries

### 8.1. Online backups must recover to a consistent state

While `pg_basebackup` runs, PostgreSQL can still serve many transactions. A valid physical backup relies on checkpoint/WAL/recovery mechanics to build a consistent state. It is not a "visually simultaneous copy of every file."

Upon recovery, uncommitted transactions at the recovery point must not become committed changes; committed changes within the target scope must be reconstructed according to DB guarantees and available WAL.

You cannot use a copy of the `orders` table alone to claim atomic recovery with `payments` and `order_lines`. You must evaluate **shared consistency points** or explicitly designed reconstruction/reconciliation mechanisms.

### 8.2. Multi-database and systems outside PostgreSQL

A PostgreSQL backup does not automatically form an atomic snapshot with:

- Object storage holding PDF invoices, images, uploaded files.
- Message brokers holding unconsumed or already-published events.
- Payment data at external providers.
- Another database also updated by the Java application.

System-wide recovery design must designate the **authoritative source for each data type**, how to rebuild read models/caches, reconcile events, and handle requests that committed in the DB while the HTTP response dropped. Transactional outbox and idempotency help handle reprocessing without duplicating side effects; DB backups alone do not solve every distributed-consistency case.

## 9. Verifying backups: file existence is not enough

A backup job returning exit code 0 is a necessary signal, not a sufficient one. Verification should span multiple layers:

| Verification level | What does it prove? | What does it NOT prove? |
| --- | --- | --- |
| Job check, size, duration, location | Artifact exists and schedule ran as configured | That the artifact is guaranteed restorable or business data is right |
| Checksum/manifest check | Detects many forms of byte loss/corruption within protected scope | Does not replace starting the DB and running business queries |
| Backup chain and WAL dependency check | Detects missing or incompatible links/manifests/WAL | Does not guarantee the Java application works post-restore |
| Restore into isolated environment | Proves DB can be assembled and started | Does not guarantee data/schema version matches the app |
| SQL integrity, business reconciliation, and Java smoke test | Proves data and expected business flows work | Does not replace measuring RTO/RPO and drilling real disaster scenarios |

For a physical base backup with a valid manifest, the corresponding PostgreSQL tool can be used:

```bash
# Verify a physical base backup via its manifest (per compatible version).
pg_verifybackup /backups/pg/full-2026-11-22
```

`pg_verifybackup` validates files/manifests according to tool functionality; it does not prove all logical data is correct. You must still test restorability, required WAL, extensions, roles, and schema migrations.

When using native incrementals, test **individual backups and the combine step** per the exact version's procedure; never verify a single incremental in isolation and assume the whole chain boots.

### 9.1. Checking the Java application after restore

A database that opens its port and answers `SELECT 1` can still miss schemas, accounts, or business records. Minimal JDBC smoke-check example:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import javax.sql.DataSource;

public final class RestoreSmokeCheck {
    private final DataSource restoredDatabase;

    public RestoreSmokeCheck(DataSource restoredDatabase) {
        this.restoredDatabase = restoredDatabase;
    }

    public long countPaidOrders(long tenantId) throws Exception {
        try (Connection connection = restoredDatabase.getConnection()) {
            connection.setReadOnly(true);

            try (PreparedStatement statement = connection.prepareStatement("""
                    SELECT COUNT(*)
                    FROM purchase_order
                    WHERE tenant_id = ? AND status = 'PAID'
                    """)) {
                statement.setLong(1, tenantId);
                try (ResultSet rows = statement.executeQuery()) {
                    rows.next();
                    return rows.getLong(1);
                }
            }
        }
    }
}
```

This is only **one measurement** in an isolated recovery environment, not a full integrity verdict. Results must be compared against the PITR/backup point and an appropriate reference; counting one table does not prove a specific order wasn't lost or duplicated. Check foreign keys, unique constraints, schema version, ledger balances, outbox status, and core service operations.

Do not run write smoke tests against a newly restored production database before capturing evidence and approving cutover; write tests should use a **disposable test clone** without mutating forensic data.

## 10. Recovery procedure during a real incident

A practical runbook should cover:

1. **Scope the incident**: host loss, storage corruption, accidental delete, ransomware, bad schema deploy, or failover. Do not overwrite the scene before collecting required evidence.
2. **Select the recovery target**: timestamp/transaction point and data scope to restore, factoring in RPO, transaction history, and PostgreSQL timelines.
3. **Select artifacts**: root full + consecutive incrementals or matching full + differential; add WAL for PITR if needed and supported by the tool.
4. **Verify chain integrity**: checksums, manifests, versions, encryption keys, continuous WAL, and sufficient target disk space.
5. **Restore into an isolated location**: combine chain / perform physical or logical restore with the right tool; use separate connections/credentials for the test environment.
6. **Start up and observe recovery**: check PostgreSQL logs, primary/standby role, data boundary, and accessibility.
7. **Verify data**: schemas, constraints, object counts, reconciliation of transaction IDs/entries, and recovery time boundaries.
8. **Test the Java application**: migration version, connections/pools, read transactions, key flows, authorization, and error handling.
9. **Cutover decision**: shift traffic only once responsible teams accept actual RPO/RTO and known discrepancies.
10. **Postmortem**: record incident timeline, data loss if any, restore duration, backup-chain issues, and update backup schedules and runbooks.

```mermaid
flowchart TD
    A["Incident / recovery request"] --> B["Choose target per RPO"]
    B --> C["Locate required full + delta + WAL"]
    C --> D{"Chain / manifest valid?"}
    D -- "No" --> E["Change recovery target or use fallback backup, escalate risk"]
    D -- "Yes" --> F["Isolated restore"]
    F --> G["Start PostgreSQL, check WAL/recovery"]
    G --> H["DB reconciliation + Java smoke test"]
    H --> I{"Cutover criteria met?"}
    I -- "Not yet" --> E
    I -- "Met" --> J["Cut over traffic and monitor"]
```

**A mistake to avoid:** attempting to restore from the latest incremental when the full or chain is incomplete, then declaring recovery succeeded because some files appeared on disk. The output must be **a bootable database with verified business data**.

## 11. Security and survivability of backups

Backups typically hold real data and can be even more sensitive than the production DB because more people/teams have access to storage files. You need:

- **Encryption at rest and in transit**; separate decryption key management with tested key recovery. Losing encryption keys can equal losing the backup.
- **Least-privilege access** for backup operators, restore operators, PostgreSQL accounts, and storage repositories; audit logs for read/delete/restore actions.
- **Multiple copies across independent failure domains**, such as out-of-region or separate-account copies as required; consider the 3-2-1 model and immutable storage where appropriate.
- **Controlled retention and deletion**, respecting data retention periods, legal compliance, and preserving full backup dependencies.
- **Never expose production data in insecure test environments**; during restore drills enforce network isolation and masking per policy.
- **Never store DB passwords in scripts, logs, or command history**; use proper secret managers/credential mechanisms.
- **Monitor backup lag, capacity, WAL archive errors, checksum failures, and RTO tests**, not just cron schedules.

Replication/standbys increase availability but **do not constitute independent backups**: accidental deletes, bad updates, or ransomware can propagate to standbys. An HA cluster protects access availability, not historical recovery with retention.

## 12. Choosing a full, differential, or incremental schedule

An example strategy for a continuously writing, large-data system:

| Component | Reference schedule | Rationale and conditions |
| --- | --- | --- |
| Full physical backup | Weekly or measured cycle | Limits chain length, establishes recovery anchor. |
| Incremental backup | Daily or more frequently | Shrinks transfer volume between fulls while preserving full chain. |
| Differential backup | Replaces certain incrementals where tool supports | Balances chain length and size by change ratio. |
| Continuous WAL archiving | Per system capability and configuration | Enables PITR between backups when WAL is complete. |
| Restore drill | Periodic, after major changes, before high-risk milestones | Verifies actual restorability and RTO compliance. |

This is an **example of planning**, not a universal SLA for every product. An application with a few-minute RPO cannot rely on daily incrementals alone; an analytical store may have different goals. Decisions must rest on **data churn, backup window, restore cost, WAL retention, and measured RPO/RTO**.

An important question when choosing a schedule: **If the most recent full backup is corrupt, is there another independent full backup?** Stacking many incrementals onto one full backup does not create multiple independent fallbacks against full-backup corruption.

## 13. Common misconceptions

| Misconception | Reality to remember |
| --- | --- |
| "Incremental backs up all changes since the full." | That is usually **differential**; incremental normally compares against the prior backup in the chain. |
| "WAL archiving is incremental backup." | WAL is a log for redo/PITR; not equivalent to changed-block snapshots across all tools. |
| "`pg_dump` of all of `appdb` is a full cluster backup." | It is a logical backup of the **selected database**, omitting globals and other DBs. |
| "Copying a running data directory is enough." | Uncoordinated copies can be inconsistent; use DB-protocol tools/snapshots. |
| "Only the latest incremental is needed." | Restore can require both the full and every preceding incremental. |
| "Deleting old backups by file creation date is safe." | May delete a dependency needed by a still-retained restore point. |
| "Having a read replica means having a backup." | Replicas can receive mistaken deletes/edits and do not allow arbitrary historical rollback. |
| "A green backup job means the system is recoverable." | Must verify manifests/chains, start the DB, and run business smoke tests. |
| "RPO equals full-backup frequency." | RPO depends on the actual safe data point, WAL/archive lag, and tested recovery mechanisms. |
| "Taking more frequent incrementals always reduces RTO." | Can increase chain links and combine/replay time; measure actual restores. |
| "DB backups protect all application files." | Object storage, roles/config, encryption keys, and external systems have separate scopes. |

## 14. Lab exercise: design backups and prove restore

**Context:** A Java application backed by PostgreSQL stores orders, ledger balances, and reconciliation data. The database is large, so running full backups multiple times daily is undesirable. Operations must recover from accidental deletion or server failure, even while the app continuously generates transactions.

**Tasks:**

1. Define the data scope requiring backup: PostgreSQL cluster, roles/permissions, schema migrations, out-of-DB files, keys, and recovery configuration.
2. Propose one `full + incremental` schedule and one `full + differential` schedule. Draw each schedule's dependency graph and identify which files must be kept to restore on the final day.
3. Add a WAL archiving/PITR strategy; explain what data point is reachable if archiving lags or loses a WAL segment.
4. Use PostgreSQL native incremental commands **only when version and WAL summarization support them**; otherwise choose an appropriate tool/method and document its limits.
5. Write backup manifest/checksum checks and practice restoring from a full backup. Then practice restoring via the chosen incremental or differential chain in an isolated environment.
6. Verify that orders committed before the recovery target are present and post-target operations follow policy; check child-table consistency, unique/FK constraints, and balances.
7. Run read-only Java smoke tests and limited write tests on a **disposable test copy**, verifying schema, account roles, and transactions.
8. Intentionally omit a mid-chain incremental or a required WAL segment, and record the failure behavior; do not patch around it with ad-hoc file edits.
9. Measure actual recovery duration and final data point against RTO/RPO targets; adjust retention, full cadence, and independent storage.
10. Write a short runbook: owners, cutover criteria, fallback if the full is corrupt, authorized restore accounts, and post-incident reporting steps.

**Verification table**

| Scenario | Expected outcome |
| --- | --- |
| Valid standalone full backup | Rebuilds database to the full point; application checks pass. |
| Full + complete incremental chain | Combines/restores to the target point without losing required objects. |
| Missing mandatory incremental | System detects broken chain; does not report false restore success. |
| Suitable full + differential | Does not require intermediate incrementals from another chain. |
| Complete WAL up to PITR target | Recovers to the appropriate target; post-target transactions handled per policy. |
| Broken WAL chain | Does not promise recovery beyond the safely replayable WAL span. |
| Valid backup missing auxiliary roles/schema | Restore test detects gaps and requires expanding backup scope. |
| Test dataset with multiple FKs/unique constraints | Reconciliation finds no half-transactions or broken relationships. |

**Self-check questions**

1. How do incrementals differ from differentials in **comparison baseline** and **links required at restore**?
2. Why can't the latest incremental usually be restored independently without the full and prior incrementals?
3. How do `pg_dump` and `pg_basebackup` differ in physical/logical format and data scope?
4. Why is WAL archiving necessary for PITR yet should not be equated with every form of incremental backup?
5. How does PostgreSQL 17+ support native incremental base backups, and what roles do WAL summaries and manifests play?
6. When a backup job succeeds without a restore drill, what remains unproven?
7. Can a cache or read replica replace backups with retention and historical rollback? Why?
8. In retention management, why must you not delete a full backup simply because it passed a day count if a restore point still depends on it?
9. How does the difference between RPO and RTO affect full cadence, WAL archiving, and chain length?
10. After restoring PostgreSQL, what else must the Java application check beyond `SELECT 1`?

## Key Takeaways

**Full backups** provide more independent anchors; **incrementals** store changes since the prior backup and require an intact chain; **differentials** store changes since the full and thus usually restore with fewer links. In PostgreSQL, distinguish physical backups, logical dumps, WAL archives, and PITR; native PostgreSQL incrementals only work on supported versions and configurations.

Design backups from **RPO/RTO and business data scope**, not merely file size. Protect fulls, deltas, manifests, WAL, encryption keys, and out-of-failure-domain copies; govern retention by dependency. The real value of a backup is proven when it **restores cleanly into an isolated environment, reconciles accurately, and runs the Java application within target objectives**—not just when the backup schedule reports success.
