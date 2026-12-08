# Backup, binlog, and point-in-time database recovery on Alibaba Cloud

## 1. Context and learning objectives

A retail system written in Spring Boot runs on ECS or ACK, storing orders, payments, and inventory in **ApsaraDB RDS for MySQL**. At 10:15, an operational action mistakenly executes a query deleting order data; by 10:20 the error is detected. If only a backup from 02:00 exists, restoring from it would lose valid transactions created between 02:00 and just before the accidental deletion. With complete **data backups + log backups (binlogs)**, operations can restore to a point **immediately before the erroneous transaction**, verify the restored copy, and then merge valid data back into production according to plan.

The lesson **“Backup, binlog, and point-in-time database recovery on Alibaba Cloud”** belongs to the **Relational Databases** chapter, module **CLOUD_PROVIDERS_ALIBABA**. Learners apply knowledge of RDS, RAM/VPC, ECS/ACK, OSS, security, monitoring, and cost optimization to protect application data on Alibaba Cloud.

The focus is **ApsaraDB RDS for MySQL**, as the MySQL platform uses binary logs for Point-in-Time Recovery (PITR). Other engines such as **RDS PostgreSQL, SQL Server, and MariaDB** have different transaction log, backup, and restore mechanisms; do not apply MySQL commands or the retention limits in this lesson to other engines.

**Expected outcomes:**

1. Distinguish **full/snapshot/physical/logical** data backups, **local MySQL binlogs**, **RDS log backups**, and **PITR**.
2. Explain why PITR requires **a usable base data backup together with a continuous log chain** up to the target timestamp.
3. Read and configure RDS backup policies, including **backup cycle, retention, log backup, and Enhanced PITR**, and verify permissions and quotas.
4. Understand **Recovery Point Objective (RPO)**, **Recovery Time Objective (RTO)**, actual restoration time, and acceptable data loss.
5. Execute a full restore workflow to a **new instance**, verify results, and choose between individual table recovery or controlled reverse migration back into the source.
6. Properly handle incidents such as accidental table drops, corrupted updates, lost instances, broken log chains, or region unavailability.
7. Design **cross-region backup**, auditing, least-privilege RAM, drill schedules, and backup/restore budgets.
8. Practice in a sandbox without impacting production data and safely clean up test resources.

## 2. Why backup is a business requirement, not an optional operation

Data in RDS can be corrupted or lost due to operator mistakes, application logic bugs, malware, compromised accounts, unsafe schema changes, regional outages, or accidental instance deletion. High Availability, automatic failover, and replication protect against certain infrastructure failures, **not historical backup needs**.

For example, a **DELETE FROM orders** statement is validly executed by the application or a DBA on the primary. A replica accurately replicates that exact deletion. When the primary fails over to the standby, the data remains deleted. Dealing with such logical errors requires **point-in-time restoration prior to the mistake** or selective recovery from backups.

### 2.1. Different capabilities

| Mechanism | Addresses | Does not solve by default |
|---|---|---|
| RDS High Availability, primary/secondary | Primary/VM failure, failover | Accidental data deletion/updates that are replicated |
| Read-only replica | Scaling read traffic | Not an immutable historical copy |
| **Data backup** | Restoration to the time of the snapshot/backup | Changes occurring after the backup |
| **Local binlog** | Replication, data tracking, source for log backups | Does not guarantee long-term retention backup |
| **RDS log backup** | Stores change sequence for PITR replay | Cannot restore independently without a full data backup |
| **PITR** | Reconstructs DB state prior to an error within supported range | Does not automatically undo a single transaction in production |
| Cross-region backup | Protects backups if one region suffers an outage | Does not default to RPO = 0 or instant failover |
| Logical export, DBS/Data Disaster Recovery | Database/table-level backup, custom storage/restore | Does not replace RDS PITR policies unless configured accordingly |

### 2.2. Four questions to answer before purchasing infrastructure

- **Which data is critical?** Orders and payments differ from regenerable caches, sessions, or thumbnails.
- **How much data loss is acceptable?** Target RPO, such as at most 5 minutes; do not confuse this with 7-day retention.
- **How long can the service be down?** Target RTO, such as 60 minutes, verified during drills.
- **How long must data be kept for compliance?** 7/30/90 days or long-term retention requirements, factoring in cost and access permissions.

**No backup strategy is proven operational merely because an Enable toggle is turned on.** It must be proven through an actual data restore in a sandbox, logging outcomes, duration, and any data loss window.

## 3. Four recovery data layers in ApsaraDB RDS MySQL

~~~mermaid
flowchart TB
    APP["Spring Boot / ACK / ECS\nSQL transactions"] --> DB["RDS MySQL primary\nlive data + local binlogs"]
    DB --> FULL["Data backup / snapshot\nRDS backup storage"]
    DB --> LOG["Log backup\nbinlogs uploaded to backup storage"]
    FULL --> ENGINE["RDS restore engine"]
    LOG --> ENGINE
    ENGINE --> REC["Restored RDS instance\nstate at target time"]
    REC --> VERIFY["Schema/counts/checksums\nbusiness validation"]
    VERIFY --> CUT["Controlled cutover / selective migration"]
~~~

### 3.1. Data backup

RDS periodically creates **data backup sets**. The exact method depends on local disk vs cloud disk and configuration: physical backup or snapshot. RDS MySQL data backup is typically **enabled by default and cannot be disabled**; at least twice per week with a minimum baseline retention of 7 days, while editions/policies may offer higher frequencies.

A data backup is the **baseline milestone** for recovery. It holds a consistent state of the data at backup time per product mechanics. Increasing full backup frequency can shorten log replay time after an incident, while altering storage footprint, schedules, and costs.

### 3.2. Binlogs residing on the RDS instance

The **MySQL binary log** records data change events (DML/DDL depending on configuration) to support replication, data tracking, and recovery. On **ApsaraDB RDS for MySQL**, local binlogs are always enabled and cannot be turned off as on a typical self-managed MySQL server.

Binlogs can reside on the **RDS instance's local storage** and are governed by the **Local Log Retention Policy**. Purging old logs from instance disk once eligible **does not erase log backups already uploaded** to RDS backup storage.

### 3.3. Log backups stored outside instance storage

When **Log Backup** is enabled, Alibaba Cloud copies/uploads binlogs to **backup storage** to form log backup sets. These allow the restore engine to replay events occurring after a full backup up to a chosen point in time.

- **Local binlog:** used for replication/data tracking; consumes storage attached to the instance.
- **Log backup:** log archives in RDS backup storage, counted toward total backup usage and retention policy; used for PITR.
- **General log/slow query/error log:** used for diagnostics; **cannot replace the binary log chain** for PITR.

**Important:** turning off **RDS Log Backup** can automatically delete existing log backups within **1–3 minutes**, immediately destroying PITR capability. Do not disable it just to save storage without formal approval.

### 3.4. PITR is a recovery outcome, not a standalone file

**Point-in-Time Recovery** is the process of restoring **DB state at a specific timestamp** within the range confirmed by the Console/API. The platform selects a valid full data backup and replays the log chain up to the target time.

Having a DB backup + binlog is *not* enough if:

- The base full backup has been deleted or is unusable.
- The log chain has a gap between two timestamps.
- Log backup was not enabled prior to the incident.
- The desired recovery timestamp falls outside the **available recovery time range**.
- Storage, permission, region, or engine constraints are not satisfied.

## 4. Timeline illustrating how PITR works

~~~mermaid
flowchart LR
    B["02:00\nFull data backup"] --> A["09:40\nValid orders"]
    A --> C["10:14:58\nGood state"]
    C --> D["10:15:00\nAccidental DELETE"]
    D --> E["10:20\nIncident detected"]
    B -. "Base restore + replay logs" .-> R["PITR target\n10:14:59 UTC (assumed)"]
    R --> V["New instance\nverify orders"]
~~~

Simplified scenario: at **02:00 UTC** a data backup exists; log backups were continuously saved afterward; before **10:15 UTC** data is intact; at 10:15 an erroneous delete transaction commits; at 10:20 it is discovered.

Recovery steps:

1. Select a **target point of 10:14:59 UTC** (one second prior to the erroneous change, assuming that commit timestamp is verified).
2. RDS restores a suitable data backup from 02:00 or a closer snapshot.
3. The system applies binlog events **up to the target timestamp**.
4. Create an independent database copy for inspection instead of arbitrarily rolling back production.
5. Compare restored data against production and decide whether to **copy back only the lost rows** or cut over the entire workload to the new instance.

**Critical limitation:** if a valid transaction and an erroneous transaction commit **within the same second**, a second-precision timestamp cannot cleanly separate them. You must investigate transaction ordering/binlog positions or perform selective recovery afterward to avoid losing valid transactions. For payments/orders, choosing the target timestamp is a business decision that must be verified—do not pick 10:14:59 just because it looks neat.

### 4.1. PITR does not “undo” the production database in place

In the **full-instance restore** workflow of RDS MySQL, the safe and standard approach is **creating a new RDS instance** at the target timestamp, preserving the source for reconciliation. RDS provides **database/table restoration to an existing instance** under supported configurations, though this typically creates new databases/tables or suffixed names to **avoid overwriting** and carries storage-type restrictions.

**Do not confuse** “restoring a table into the original instance” with **rolling back the entire live instance receiving traffic**. Choose the restore operation based on the exact scope and destination shown in the Console.

## 5. RPO, RTO, retention, and recovery window: four distinct numbers

In a DR plan, these terms must be documented as measurable requirements:

| Concept | Question it answers | Example |
|---|---|---|
| **RPO** (Recovery Point Objective) | Maximum acceptable data loss? | 5 minutes |
| **RTO** (Recovery Time Objective) | Maximum acceptable service downtime? | 60 minutes |
| **Retention** | How many days are backups/logs kept? | 7 or 30 days |
| **Recovery window** | Which timestamps can actually be restored right now? | 2026-11-22 02:00 to 2026-11-29 09:59 UTC |
| **Recovery point (target)** | Exact timestamp to restore to? | 2026-11-29 09:40:00 UTC |
| **Restore duration** | How long do provisioning, log replay, validation, and cutover take? | Drill measurements |
| **Log backup lag** | How delayed is log delivery to backup storage? | Per-instance observed metric |
| **Maximum tolerable downtime** | Ultimate business outage ceiling? | Confirmed by system owner |

### 5.1. RPO does not equal log retention period

Configuring **30 days** of log backup retention aims to preserve 30 days of historical recoverability; **it does not mean maximum data loss is 30 days or 0 seconds** if a region suddenly fails. Actual RPO depends on log upload lag, backup chains, instance health, cross-region latency, and the latest available recovery point.

### 5.2. RTO does not equal clicking the Restore button

RTO spans **incident detection → triage → target selection → instance creation → log replay → data validation → application/endpoint update → smoke test**. Even if database restoration finishes in 15 minutes, if networking, cutover, and validation take 90 minutes, the true RTO exceeds 105 minutes.

### 5.3. Successful backups alone do not guarantee recoverability

A plan is only considered validated when:

1. Full backups have status **Completed/Successful**.
2. Log backups are continuous across the committed window, with a confirmed **available recovery range**.
3. A chosen backup can be restored to a valid destination.
4. Restored data passes schema, integrity, and business validation checks.
5. A safe cutover path exists and RTO/RPO have been measured via drills.

RDS MySQL documentation notes PITR granularity down to **the second** within retention; that describes **target point resolution**, not a guarantee that every DR scenario achieves **RPO = 0**.

## 6. Designing a data backup policy for RDS MySQL

### 6.1. Full backups: schedule and retention period

For RDS MySQL under basic backup policies:

- **Data backup is enabled by default and cannot be disabled.**
- **Minimum frequency is twice per week**; higher frequencies can be configured where supported.
- **Minimum retention is 7 days**, with longer options; documentation typically lists **7–730 days** for regular backups, plus **archived backups** when configured beyond 730 days on supported instance types.
- **Backup start time** should fall outside peak traffic hours where possible to avoid I/O contention and stability impacts.
- Available backup settings depend on **engine version, RDS edition, local SSD/cloud disk, region, and advanced backup policies**.

**Do not assume a snapshot every 15 minutes automatically gives PITR**: high-frequency snapshot/incremental backups are a separate feature and billing model from **binary log backups**. Verify exact enabled features, quotas, and policies.

### 6.2. Choosing cycles based on RTO and cost

| Application type | Suggested data backup cycle to evaluate | Log backup | Notes |
|---|---|---|---|
| Test sandbox | Service minimum | Depends on PITR/lab needs | Should not contain sensitive data |
| Small retail website | At least standard cycle, consider daily | **Enable** if PITR is needed | Simplifies recovering from logical data errors |
| Critical payments/orders | Periodic verified full backups | **Mandatory if RPO requires continuous history** | Add DR/HA and drill procedures |
| Large data / TB scale | Backups/snapshots sized to scale and RTO | Enable per RPO | Measure restore times and replay overhead |
| Long-term record retention | Regular + archive per compliance | Do not blindly extend logs for years | Establish a separate archival policy |

This table represents **design recommendations**, not Alibaba Cloud defaults or SLAs. Taking daily backups does not improve RPO if PITR itself is disabled.

### 6.3. Steps to inspect/configure in the Console

1. Log in to the **ApsaraDB RDS Console**, select the right **region** and instance.
2. Open **Backup and Restoration / Backup and Recovery** (labels may vary slightly in the UI).
3. Open **Backup Strategy/Backup Policy**.
4. Check whether **Basic Backup** or **Advanced Backup** policy is active; parameters share meaning though layout differs.
5. Inspect **Full Backup Start Time, Full Backup Cycle, Full Backup Retention Period, and Next Scheduled Backup Time**.
6. Choose schedules and retention matching RTO/compliance/quota; never reduce retention without discussing with the data owner.
7. Inspect the list of **data backup sets**, verifying the latest backup is **Success/Completed** and noting its size.
8. Record **before/after configuration, approver, and timestamp** in a change record.

### 6.4. Manual backups before risky changes

Before DDL migrations, application upgrades, bulk data imports, or cleanup jobs, consider taking a **manual data backup** for a nearby restore point. However, a manual backup **does not replace log backups**, and **initiating a backup request does not mean it has completed**.

Wait for the backup to report success, confirm the recovery window, and verify sufficient storage before deploying changes. On large datasets, running long DDL or heavy UPDATE jobs during backup windows can cause backups to fail or degrade performance; schedule appropriate maintenance windows.

## 7. Local binlogs vs log backups: different retention policies

### 7.1. What does a binlog contain?

MySQL binlogs record change events for replication and change tracking. Representation depends on **binlog_format** (`ROW`, `STATEMENT`, or `MIXED`) and engine/version/configuration. With `ROW`, logs capture row-level modifications; with `STATEMENT`, they contain SQL statements; do not assume every log segment appears as human-readable SQL.

On RDS MySQL, binlog access is typically role-restricted; root/SSH server access is not provided to inspect raw files. Inspect read-only variables if authorized:

~~~sql
-- Read-only queries, executed on an authorized RDS account.
SELECT @@version AS mysql_version;
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
~~~

**Never execute `PURGE BINARY LOGS` or tweak local log cleanup policies** in production as an ad-hoc exercise. Binlogs may be actively serving replication and backups; Alibaba Cloud enforces managed cleanup policies.

### 7.2. Local retention policy

2026 RDS MySQL documentation cites common defaults:

| Local binlog parameter | Reference default | Purpose |
|---|---:|---|
| Retention Period | **3 hours** | Maximum local retention duration once successfully backed up |
| Maximum Storage Space Usage | **30%** of instance storage | Prevents binlogs from consuming excessive disk space |
| Maximum Files to Retain | **60 files** | Caps the number of binlog files |
| Available Storage Space | Auto-delete option available | Cleans up logs under high storage usage / low free space |

These are **documented local log defaults** and can vary by engine/edition/region. RDS may automatically purge local logs when safety conditions are met (e.g., logs are already backed up). **Do not infer from a 3-hour local binlog retention that PITR only covers 3 hours**: PITR relies on **log backup storage**, typically retained for days.

### 7.3. Log backup retention and the risk of disabling it

For Standard Log Backup in RDS MySQL:

- **Enabled by default** in current product configurations; confirm on each specific instance.
- Typical retention is **7–730 days**, defaulting to **7 days**.
- Under basic policies, log backup retention **cannot exceed data backup retention**.
- Some **RDS MySQL 5.7 Basic Edition** instances fix log retention at 7 days.
- Disabling log backups can **delete existing log backup sets within 1–3 minutes**; once deleted, they cannot be recovered.

RDS documentation uses terms like **Log Backup**, **Point-in-time Restore/Recovery**, and newer policy interfaces. Turning off **Point-in-time Recovery** in the corresponding policy may also **disable Log Backup**, rendering PITR unavailable. Always read Console confirmation warnings carefully.

### 7.4. Continuous binlogs determine PITR viability

~~~mermaid
flowchart LR
    F["Full backup T0"] --> L1["binlog T0-T1"]
    L1 --> L2["binlog T1-T2"]
    L2 --> L3["binlog T2-T3"]
    L3 --> R["PITR at T3"]
    X["Missing log T1-T2"] -. "Chain broken" .-> L2
~~~

Suppose a full backup exists, but logs between 03:15 and 03:20 are missing. You cannot simply apply logs after 03:20 onto the 03:15 state and call it an accurate PITR at 04:00, because transactions in the gap would be lost. **Never promise recovery across a missing log gap** unless another valid backup mechanism exists.

## 8. Standard Log Backup vs Enhanced PITR

Alibaba Cloud has rolled out an enhanced **Point-in-Time Recovery (PITR) protection policy** for RDS MySQL in phases. Both approaches share the data backup + binlog foundation, differing in **retention management and recovery window guarantees**.

### 8.1. Traditional Standard Log Backup

With 7-day retention and full backups running a few times a week, the ability to pick an exact timestamp 7 days ago can fluctuate if the **dependent base full backup** expires or a backup was delayed. Consequently, configured 7-day retention may yield an actual **available recovery range** starting later than expected.

This is why you must check **Time Range of Specific Points in Time for Restoration** or the actual recovery range metadata rather than trusting the nominal retention number alone.

### 8.2. Enhanced PITR protecting the time window

Enhanced PITR retains **a valid full backup preceding the start of the protected window** along with all subsequent log backups to guarantee the recovery chain. For example, with a **7-day** window, the system may retain **7–9 days of backup data** or extra backup sets to cover the span prior to the 7-day mark.

Enhanced PITR is **only available in eligible regions/instances**. Alibaba Cloud documentation notes phased rollout by region, storage type, and version; newly created instances may take time before the new PITR capability appears.

| Criterion | Standard Log Backup | Enhanced PITR |
|---|---|---|
| Data source | Full data backup + log backup | Same |
| Retention management | Tied to traditional backup/log retention cycles | Retains additional dependent backups for the recovery window |
| Historical restore span | May fluctuate near retention boundaries | Designed to cover the full configured window |
| Configuration | Log Backup + retention | Enable Point-in-time Recovery + retention/window |
| Availability | Broad RDS MySQL support | Conditional rollout by region/instance |
| Cost | Backup storage exceeding free quota | May retain extra backups/logs and incur storage fees |

**Do not treat Enhanced PITR as a way to recover backups deleted before it was enabled.** Switching modes does not reconstruct lost history and only protects the window under current conditions.

### 8.3. Checking policies and recovery ranges

1. Go to **RDS → Backup and Restoration → Backup Strategy**.
2. Inspect **Log Backup**, **Point-in-time Recovery**, retention, and restore window in the Console.
3. If Enhanced PITR is available, check eligibility and configure per data policy.
4. Check **Time Range of Specific Points in Time for Restoration** or the corresponding recovery-time API to verify actual boundaries.
5. Record **date/time with timezone**, comparing against retention and RPO targets.
6. Set alerts if the range shrinks below policy or if log backups fail.
7. Practice restoring a timestamp near the start of the window to verify end-to-end validity.

Choosing **7 days** for a system where silent data corruption might go unnoticed for 3 weeks can be insufficient. Retention must reflect **detection lead time + compliance rules**, not just the default setting.

## 9. Full RDS MySQL PITR procedure to a new instance

**Scenario:** production RDS MySQL is still healthy, but an accidental delete removed data at 10:15 UTC. The data owner needs the pre-error state without overwriting the live instance immediately.

### 9.1. Mandatory preflight checks

| Check item | What to verify |
|---|---|
| Instance | Correct account, region, instance ID, engine version, edition |
| Incident | Detection time, confirming stakeholder, affected DB/table scope |
| Target time | Timestamp **before the erroneous commit**, explicitly converted by timezone |
| Backup foundation | Valid full backup before target + continuous log backups |
| Recovery range | Target falls inside the displayed **available recovery time range** |
| Billing | Authorization and budget to launch a new RDS instance |
| Network | VPC/vSwitch, Security Group, IP whitelist, endpoint, and test client |
| Accounts | DB read privileges post-restore, passwords/privileges, admin details |
| Integrity | Criteria for row counts, checksums, foreign keys, order numbers |
| Cutover | Plan for halting writes, selective sync, and rollback |
| Security | RAM authorization, audit logs, encryption, and data classification |

**Do not pick a timestamp by guesswork.** If a long transaction spanned 10:15, request start time differs from **commit** time. Correlate application logs, database audits, SQL Explorer, DMS data tracking, trace IDs, and change tickets to pinpoint the timestamp.

### 9.2. Restoring via Console

1. Sign in to the **ApsaraDB RDS Console**, select the source region and instance ID.
2. Open **Backup and Restoration**.
3. Choose **Restore Database/Restore Instance** or the corresponding backup restore action.
4. Select **Restore Mode: By Time / Point in Time**.
5. Pick the exact **Restoration Time** within the **available recovery range**.
6. Configure the **new instance**: allowed region/zone, billing method (e.g., pay-as-you-go for short drills), storage/compute, VPC/vSwitch, network access, and other Console-required settings.
7. Review estimated costs and launch the instance; **do not touch the source instance** during the full-instance restore.
8. Wait for restoration to complete and the new instance to reach **Running** status.
9. Connect to the new instance via its **private endpoint** and verify schema, data integrity, accounts, and permissions.
10. Document restoration duration, target timestamp, instance IDs, backup chain, and verification results; **do not update production connection strings** without formal approval.

Alibaba Cloud's full-data restore documentation describes this operation as **creating a new RDS MySQL instance**. Full-instance restoration does not copy a backup directly onto production to overwrite it. Metadata such as IP whitelists, backup settings, or certain account/parameter settings follow service inheritance rules, yet must still be **verified manually**.

### 9.3. Systematic post-restore verification

- **Source schema:** do all expected tables and indexes exist?
- **Critical orders:** are orders prior to the incident intact with accurate amounts and statuses?
- **Post-target transactions:** were valid transactions excluded from the restored instance? Prepare a merge/replay plan.
- **Foreign keys/unique constraints:** are references intact after restore?
- **Sequences/auto-increment:** could ID collisions happen if merging back into production?
- **Accounts/permissions:** enforce least privilege; never expose a public RDS endpoint just for testing.
- **Application:** run staging app read-only/smoke tests first.
- **Runtime:** compare MySQL version, character set, time zone, SQL mode, and stored procedures/triggers/events.

**Never repoint production immediately to the restored clone** if valid writes occurred after the target timestamp or external systems (Redis, OSS, Message Queue) hold post-target state. Perform business **reconciliation** first.

## 10. Restoring only one database or specific tables

Not every incident warrants restoring an entire RDS instance. If only the **orders** table was dropped accidentally, rolling back the whole instance to an earlier timestamp would lose valid subsequent updates to **customers, inventory, and payments**.

### 10.1. Scope-based decision guide

| Recovery scope needed | Suitable approach | Considerations |
|---|---|---|
| Entire instance at time T | Full PITR into a **new instance** | Must handle all valid writes after T |
| A few tables in a database | RDS **individual database/table restore** if supported | Edition, storage type, destination, and fee constraints |
| Specific deleted/corrupted rows | Restore clone before T → extract rows → controlled merge | Avoid overwriting rows validly updated after T |
| Single database export | Logical dump or Data Disaster Recovery/DBS | Verify consistency and separate binlog/PITR |
| Recovering a deleted server | Retained backups post-release / recycle bin / cross-region | Post-release backup retention policies |
| Cross-service state sync | Restore + reconciliation / outbox / compensation | Ensure end-to-end business consistency |

### 10.2. Conditions on RDS MySQL database/table restore

Alibaba Cloud documentation on restoring **individual databases and tables** notes:

- There are **standard restoration** and **fast restoration** modes with distinct limitations.
- With **Premium Local SSD**, standard restore may support **either the original instance or a new instance** depending on conditions.
- With **cloud disks**, standard database/table restore typically supports **only the original instance**.
- **Fast restoration** has constraints around storage type, destination, and free/paid tiers; do not assume every instance supports “Any Point in Time” granular restore.
- Restoring to the original instance may create tables with suffixes such as **_backup** to avoid overwriting live data.
- Newer capabilities may require **CDM/fast database-table restore** with separate billing methods and retention rules.

**Always inspect Capability/Available Methods in the Console for your exact instance.** Never write an assumption like “cloud disk instances can restore individual tables into a new instance” into a runbook if the product specs disallow it.

### 10.3. Safe individual table recovery workflow

1. Confirm whether **individual database/table restore** supports your engine/edition/storage type.
2. Select the target database/table and **pre-error PITR timestamp** or suitable backup set.
3. Choose a destination and target name **that do not collide with production names** where supported.
4. Wait for completion, then **compare column schemas, row counts, and relational keys**.
5. Before merging, identify rows validly modified after the incident.
6. Use a **staging table**, batched import, or reviewed SQL upsert keyed by business keys within transactions.
7. Throttle with appropriate QPS/lock timeouts and log audits per batch.
8. Mark completed only after reconciling with external system states and business owners.
9. Clean up **_backup** tables/clones after the rollback/audit retention window expires.

Never blindly run **REPLACE INTO** on critical tables without understanding cascades/foreign keys/triggers: `REPLACE INTO` performs delete-then-insert and can trigger unintended cascading side effects.

## 11. Selecting target time by timezone and transaction ordering

### 11.1. Whose clock is it?

A system may display timestamps from multiple clocks:

- **User-facing time** in `Asia/Ho_Chi_Minh` (UTC+07:00).
- **Application logs** in UTC or container local timezone.
- **RDS/MySQL server `time_zone`** potentially differing from UTC.
- **Console restore time** displayed in the UI's active timezone.
- **Audit events** containing timestamps from varied log sources and precisions.

**Rule:** before entering a Restoration Time, normalize to one reference frame (UTC recommended) and confirm which timezone the Console expects. Never enter 10:14:59 Vietnam time as 10:14:59 UTC.

Example:

| Event | Ho Chi Minh time (UTC+7) | UTC |
|---|---|---|
| Illustrative full backup | 09:00, Nov 29, 2026 | 02:00, Nov 29, 2026 |
| Accidental DELETE commit | 17:15, Nov 29, 2026 | 10:15, Nov 29, 2026 |
| Planned target | 17:14:59, Nov 29, 2026 | 10:14:59, Nov 29, 2026 |
| Detection | 17:20, Nov 29, 2026 | 10:20, Nov 29, 2026 |

These timestamps are **illustrative examples**, not events from a real RDS instance.

### 11.2. Error commit time is more reliable than action start time

An operational event can unfold across multiple steps:

1. Operator opens the SQL console at 10:14:58.
2. Query begins executing at 10:15:01.
3. Transaction **COMMITs** at 10:15:07.
4. Application alert triggers at 10:15:15.

Picking 10:14:59 might discard valid transactions committed between 10:15:00 and 10:15:06. Restoring to 10:15:08 replays the accidental deletion. Analyze **transaction boundaries** and make a verified choice: restore prior to the bad commit and merge valid post-target transactions.

### 11.3. Risks with one-second precision

RDS MySQL PITR offers **second-level granularity** within range. When hundreds of transactions commit in the same second, a timestamp alone cannot always isolate a single transaction. When an exact transaction must be excluded, consider restoring a clone and performing **binlog event analysis, DMS data tracking, and selective row recovery** in isolation; do not apply reverse DML directly to production without thorough analysis.

## 12. MySQL binlogs: how to read and inspect safely

### 12.1. Binlog formats

| Format | Contains | When reading logs |
|---|---|---|
| `STATEMENT` | Replayable SQL statements | Readable syntax, but nondeterministic edge cases exist |
| `ROW` | Row-level change events | `mysqlbinlog` can decode event details |
| `MIXED` | Combination of `STATEMENT` and `ROW` | Must analyze event by event |

In RDS MySQL, the exact format depends on version and configuration; verify **`binlog_format`** rather than assuming. Standard `SELECT` statements that do not alter data do not generate data-recovery DML events.

### 12.2. Read-only configuration checks

~~~sql
-- Read-only; run when granted appropriate RDS privileges.
SELECT @@version AS mysql_version;
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
~~~

**Do not run `PURGE BINARY LOGS`**, alter replication settings, or disable binlogs in production. RDS MySQL manages binlogs for replication and backup. Viewing or downloading binlogs depends on privileges, engine version, Console features, and account audit policies.

### 12.3. Local binlogs vs downloadable log backup files

RDS manages local binlogs on the instance and **log backups** in backup storage. If authorized, users can download certain log backup files via Console/API per product rules; downloading may trigger processing/formatting tasks and network/conversion charges.

**Do not mistake a downloaded binlog file for a SQL dump.** Replaying it manually requires matching engine version, format, file sequence, GTIDs/positions, base backup, compression/encryption, timezone, and transaction boundaries. For routine RDS recovery, use **Restore By Time** in the Console so the service coordinates the chain automatically.

### 12.4. `mysqlbinlog` is only for self-managed/sandbox inspection

On **self-managed** MySQL or a restored clone detached from production, **`mysqlbinlog`** can decode binlog files:

~~~bash
# Decode a sample binlog file only; does not write to any database.
mysqlbinlog --verbose --base64-output=DECODE-ROWS \
  --start-datetime="2026-11-29 10:00:00" \
  --stop-datetime="2026-11-29 10:14:59" \
  ./binlog-demo.000001 > ./decoded-events.txt
~~~

**Note:** datetime filters are interpreted according to the environment/log source timezone; verify before use. The example above **only reads and outputs decoded text** without piping into a MySQL server. Binlogs may contain PII or sensitive data, so decoded outputs must be secured and governed by retention policies.

### 12.5. Dangerous mistakes to avoid

- **Never replay binlogs directly into production** by piping `mysqlbinlog` into `mysql` without proving transaction ordering and idempotency.
- **Never purge local binlogs to reduce backup fees**: backup storage billing is separate from local disk, and purging can disrupt replication.
- **Never store uncompressed/extracted binary logs in public-read OSS buckets.**
- **Never disable log backups** during an ongoing incident investigation; doing so can wipe out PITR history.
- **Never equate 3-hour local binlog retention with a 3-hour PITR recovery window**: log backups are stored separately.
- **Never assume a single SQL event found in a log proves all related tables can be safely inverted**: transactions may involve triggers, foreign keys, or multi-table updates.

## 13. When to use Data Disaster Recovery (DBS) or logical backups?

ApsaraDB RDS includes built-in backups, yet additional mechanisms may be required for **table subsets, cross-account isolation, extended retention, or specialized DR criteria**.

### 13.1. Evaluating the tools

| Tool | Best suited for | Limitations |
|---|---|---|
| **RDS full data + log backup** | Managed full-instance PITR | Base backups reside in same region; chain/retention bounds |
| **RDS individual table/database restore** | Restoring specific tables/DBs where engine supports | Storage/edition/destination limits, potential CDM fees |
| **RDS cross-region backup** | Backup copies in another region | Non-instant sync, fees, and restore constraints |
| **Data Disaster Recovery (DBS)** | DB/table backups, custom schedules, cross-account/OSS per plan | Separate billing, schedule and permission setup |
| **`mysqldump` or logical export** | Single-DB/table migration, schema inspection | No PITR unless managing a separate binlog chain |
| **DTS (Data Transmission Service)** | Migration and continuous CDC sync | **Not an immutable backup**; erroneous DML propagates |
| **Self-managed binlog replay** | Advanced recovery after full backup in sandbox | Requires deep expertise; risks further corruption |

**DBS/Data Disaster Recovery does not eliminate RDS data backup requirements.** If adding DBS, document exactly which tables are backed up, retention, target region/account, incremental log coverage, restore schedules, and budget.

### 13.2. Limitations of logical backups with `mysqldump`

- Dumping/importing multi-TB datasets can be extremely slow, failing RTO targets.
- Depending on engine/storage, **`--single-transaction`** provides a consistent snapshot for InnoDB when no concurrent DDL runs; it does not cover all table engines equally.
- Verify inclusion of **triggers, routines, events, user privileges, collations, and timezones**; defaults may omit components.
- Without a matching log chain, restoration is limited to **the time of the dump**.
- Plaintext SQL dumps require encryption, access control, retention rules, and read permissions on sensitive tables.

Example of a **read-only dump** command in an authorized sandbox:

~~~bash
# Run only on a demo database; do not pass passwords via CLI arguments.
mysqldump --single-transaction --quick \
  --routines --triggers --events \
  --databases pitr_lab > ./pitr_lab.sql
~~~

This exports data and metadata subject to permissions; **it does not create PITR capability**. Restore SQL files using isolated accounts and destinations. Never blindly import a dump file into production, as dump files may contain DDL/DML that drops existing data.

## 14. Recovering from accidental deletion: choosing by severity

### 14.1. Incident affecting only a few rows in `orders`

Order **O-1024** was deleted while production continues accepting valid orders. Preferred strategy:

1. **Leave production RDS intact** and limit blast radius: pause dangerous batch jobs, preserve audit trails.
2. Identify the bad commit timestamp, user/process, and affected rows.
3. Run PITR **to a new instance** at a timestamp just before the error.
4. Query the clone to extract target rows and dependent records (`order_items`, `payments`, `shipment` links).
5. Diff against current production: which rows already exist, were validly updated, or remain missing?
6. Approve **selective insert/upsert** within conditional transactions, protecting unique keys and avoiding unintended trigger/event side effects.
7. Log transaction IDs, before/after states, and a reconciliation report.
8. Retain the clone through the verification window, then clean up cleanly.

### 14.2. Entire schema DROPped or ransomware attack

If whole tables/databases were wiped, manual row merging may be impractical. Required actions may include:

- **Freeze writes** once the plan is approved to stop further source divergence.
- **Quarantine compromised credentials** and lock down access.
- Restore a **full clone prior to destruction**.
- Verify schemas, account permissions, business data, and malware/SQL injection root causes.
- If significant valid writes occurred between restore target and cutover, plan **data reconciliation** before switching endpoints.
- Execute DR cutover with a rollback plan: update connection strings/secrets/DNS/routes and wait for pools to reconnect to the new instance.

**Never claim RPO = 0 when the clone lacks post-target transactions.** If writes continued on production, a clear reconciliation plan is required.

### 14.3. Instance deleted/released

Recovering a deleted instance differs from PITR on a running one. Options include:

- RDS **Recycle bin** within the retention window allowed by the product.
- **Deleted Instance Backups**, if post-release backup retention was enabled and eligible.
- **Cross-region backups** if configured prior to the incident.
- **DBS/self-managed dumps** if independent backups exist.

2026 Alibaba Cloud documentation specifies conditional recycle-bin windows based on release/overdue type and deletion time. **Do not treat this as permanent insurance**: verify exact durations, storage types, and policies *before* deletion. Only rely on recovery paths backed by existing data and permissions.

## 15. Cross-region backups and DR during a regional outage

### 15.1. Why same-region backups are not enough

Default RDS backups typically reside in the same region as the source instance. To survive a **full-region outage**, organizations must evaluate **Cross-Region Backup** or other DR topologies. Cross-region backups do not automatically spin up standby apps, networks, and databases during a disaster.

~~~mermaid
flowchart LR
    subgraph A["Region A: production"]
      APPA["ACK/ECS App"] --> RDSA["RDS MySQL"]
      RDSA --> BA["Full + log backups"]
    end
    BA -->|"Cross-region replication"| BB["Backup storage Region B"]
    BB --> RDSB["Restore new RDS Region B"]
    RDSB --> APPB["Standby app / DR runbook"]
    DNS["DNS / Traffic switch"] -. "Cutover after verification" .-> APPB
~~~

### 15.2. Multi-region recovery patterns

| Goal | Trade-offs |
|---|---|
| No Region B | Low cost, zero protection against region-level disasters |
| Cross-region backup | Backups stored in another region; must provision new RDS and launch app during DR |
| Cross-region data replication / DTS | Lower RTO if DR runtime is warm, but valid DML errors still replicate |
| Controlled active-passive DB DR | Requires networking, conflict policies, drills/cutovers, and baseline infrastructure cost |
| Cross-account hybrid backup | Improves blast-radius isolation when supported; increases IAM/retention governance |

RDS MySQL cross-region documentation notes **near-real-time log backup sync**, though replication lag remains due to scanning/transfer. For instance, documentation describes binlog change scanning roughly **every 2 seconds**; in a total region loss scenario, **recovery down to the very last second is not guaranteed**.

### 15.3. Constraints on cross-region restoration

- **Cross-region backup must be enabled before the incident.**
- Available **full + log backups** in the destination region determine whether By Time or only By Backup Set is offered.
- For **cloud disk RDS MySQL**, cross-region restore documentation restricts destinations: generally **restoring into a new instance** in the destination region.
- For **Premium Local SSD**, specific configurations may allow restoring databases/tables into an existing instance.
- Verify version/region support, encryption/KMS keys, RDS accounts, IP whitelists, latency, DNS, and cost.

Do not turn on cross-region backups and immediately declare multi-region HA. Drill **RDS restore → application connectivity → business transactions → traffic switch** to prove RTO/RPO.

## 16. Backup security and separation of duties

Backups can contain **full customer datasets**, including personal information, addresses, transaction histories, payment states, and internal records. Securing backups means protecting **copies and recovery paths**, not just the live database.

### 16.1. Distinct operational roles

| Role | Least-privilege responsibilities | Should not have |
|---|---|---|
| **Database operator** | Monitor instance/backup health, schedules, alerts | Unapproved retention reductions or backup deletions |
| **Backup administrator** | Manage backup policies, trigger backups, reconcile costs | Modifying business data unnecessarily |
| **Recovery operator** | Restore to sandbox/new clone under a change ticket | Arbitrarily pointing production apps to clones |
| **Application service account** | Query required DBs/tables | Managing RDS backups, deleting instances, accessing all backups |
| **Security/auditor** | Review audit events and compliance reports | Downloading full production backups onto personal laptops |

Use **RAM policies** to separate viewing backups, modifying retention, launching restored instances, and deleting instances. In DMS/SQL tools, scope access per database/table and enforce approval workflows for risky DDL/DML.

### 16.2. Least privilege and defense-in-depth

1. **RAM:** only authorized principals may disable Log Backup, shorten retention, create restores, or delete RDS instances; consider multi-person approval for destructive recovery-window changes.
2. **Database accounts:** applications never use privileged DBA accounts; split read/write/migration accounts; block un-scoped `DROP`/`TRUNCATE`/`DELETE` without `WHERE`.
3. **Networking:** keep restored clones inside a **private VPC** with Security Group whitelists; never expose public endpoints unnecessarily.
4. **Encryption:** enable encryption at rest/TDE/KMS where engine/edition supports it, TLS in transit, and manage KMS key lifecycles.
5. **Downloads:** if downloading backups, store them exclusively in approved encrypted buckets/storage with access logging, retention, and strict permissions; never allow public-read.
6. **Auditing:** log backup policy changes, backup creation/deletion, restores, key management, and high-risk SQL via platform audit tools.
7. **Recovery environments:** restored clones contain live production data and must inherit production security classification and retention—never treat them as harmless test data.
8. **Ransomware/insider protection:** evaluate supported cross-account/offsite backups, separation of duties, and delete protections rather than relying solely on same-account snapshots.

### 16.3. Deleting backups and lowering retention are destructive changes

Actions requiring change approval:

- **Disabling Log Backup / Enhanced PITR**: can delete all log backup sets within 1–3 minutes.
- **Reducing data backup retention**: older full backups expire and vanish, erasing recovery history.
- **Deleting manual backup sets**: removes manual recovery points; automated backups typically cannot be manually purged individually like manual ones.
- **Releasing an RDS instance**: post-release retention depends on storage type, purchase date, and policy; do not assume backups persist automatically.
- **Deleting/revoking KMS keys** used for backup encryption: can render backups undecryptable; manage key lifecycles explicitly.

Operations should enforce **dual approval**, check **backup dependencies**, and run a restore drill before reducing retention to cut costs.

### 16.4. Backups and compliance

If privacy policies require deleting PII after a fixed period, immutable/retained backups may still hold PII until expiration. Maintain a **data retention matrix** spanning production, RDS backups, archived backups, DBS, cross-region copies, downloaded archives, and restored clones. Never prematurely purge DR-critical backups without aligning legal and security stakeholders.

## 17. Cost of backups, binlogs, and restoration on Alibaba Cloud

### 17.1. Billable components

| Component | How costs arise |
|---|---|
| RDS data backups | Backup storage exceeding the free quota |
| RDS log backups | Shares backup quota with data backups; excess usage is billed |
| Local binary logs | Consumes instance storage space, not a separate backup storage line item |
| Manual/advanced/high-frequency backups | Can increase backup usage or carry feature fees per product terms |
| Archived backups > 730 days | Separate storage class and unit pricing, outside regular backup quota |
| Cross-region backups | Cross-region storage, replication, and traffic fees per plan/region |
| Backup downloads | Potential network egress and conversion/task fees by storage type |
| Data Disaster Recovery / DBS | Schedule, storage, data transfer fees per plan |
| Restored RDS clones | **New instance accrues compute/storage charges from creation** |
| HA/DR app stack | Standby ACK/ECS, ALB, NAT, networking, monitoring, auditing |

**Enabling Log Backup may carry no activation fee**, yet **log backup storage counts toward total backup usage**. Heavy DML churn can expand log backups rapidly even when primary table size barely grows.

### 17.2. Free backup quota

Per 2026 RDS MySQL backup usage/billing documentation, free quotas depend on disk type and storage compression:

| Storage type | Compression off | Compression on (if supported) |
|---|---:|---:|
| Cloud disk / Premium ESSD | **200%** of purchased storage | Up to **400%** |
| Premium Local SSD | **50%** of purchased storage | Up to **100%** |

Example **without compression**:

- RDS cloud disk purchased at **500 GB** yields a free backup quota of **1,000 GB**.
- Data backups consume **900 GB**, log backups **450 GB**; total **1,350 GB**.
- Billable overage = $\max(0, 1,350 - 1,000) = \mathbf{350\text{ GB}}$.
- Exact unit prices **vary by region, storage type, time, and billing policy**; calculate charges from Backup Usage and current pricing schedules.

Do not mistake the 200%/50% quota for *free extra database disk space*: it is strictly a **free backup storage threshold**, separate from primary RDS storage. Archived backups are billed separately and do not simply share the regular free quota.

### 17.3. Cost model equations

\[
U_{\mathrm{backup}}=U_{\mathrm{data}}+U_{\mathrm{log}}
\]

\[
U_{\mathrm{billable}}=\max(0,U_{\mathrm{backup}}-Q_{\mathrm{free}})
\]

\[
C_{\mathrm{backup}}=\int U_{\mathrm{billable}}(t)\cdot P_{\mathrm{GB/hour}}(t)\,dt
\]

This is a **conceptual cost model** using GB/time units aligned with billing sheets. Actual invoices measure usage over time intervals and storage tiers; never multiply a single snapshot list size by a price once and treat it as the entire monthly bill.

### 17.4. Reducing costs without breaking RPO

1. Inspect **data backup size** and **log backup size** separately in the RDS Console before touching PITR.
2. Investigate log-heavy DML: bulk UPDATE/DELETE jobs, BLOB rewrites, repeated imports, retry storms; optimize application behavior first.
3. Align full backup frequency and retention strictly with RPO/RTO/compliance needs.
4. Lower retention only after securing **approval, archival alignment, and a restore drill**.
5. Evaluate backup compression or advanced policies if supported; weigh savings against fees, CPU, and retention impacts.
6. Clean up **test RDS clones**, downloaded backup archives, and unused DBS schedules under clear ownership.
7. Monitor **cross-region backups, archived backups, and post-release retained backups**, as these can continue accruing charges after source deletion.
8. Do not expand primary disk solely to raise the free backup quota if the new disk cost exceeds backup overage fees.
9. Apply cost-center/project tags to RDS instances and DBS jobs.

**Warning:** turning off Log Backup to cut costs can wipe out PITR recoverability within minutes. That is a **data-loss risk decision**, not mere storage optimization.

## 18. Monitoring backups and running drills to verify recoverability

Monitoring CPU and connection counts while ignoring backup health omits essential operational safeguards.

### 18.1. Metrics and signals to track

| Metric / Condition | Why it matters | Suggested source |
|---|---|---|
| Last successful data backup | Without a base snapshot, PITR cannot run | RDS Backup and Restoration |
| Data backup frequency/retention | Meets policy/compliance? | Backup Strategy |
| Log Backup ON/OFF | Disabling is a severe risk | Backup Strategy + audit |
| Available PITR range start/end | Real restore span, beyond nominal retention | RDS UI/API recovery window |
| Log backup upload delay/gaps | Can degrade actual RPO | RDS log backup/monitoring features |
| Local binlog storage usage | Prevents disk full / instance locking | RDS Monitoring |
| Backup usage vs free quota | Cost overages | Basic Information / Billing |
| Backup job failed/delayed | Threatens recovery chain | Backup events, CloudMonitor |
| Cross-region backup lag/health | Regional disaster RPO | Cross-region backup console/metrics |
| Last restore drill result | Proves backups actually restore | DR runbook/acceptance reports |
| Restore time RTO percentile | Real end-to-end recovery duration | Restore exercise reports |

Not every item above maps directly to a built-in **CloudMonitor metric**. Aggregate signals via RDS Console/API, event notifications, SLS/ActionTrail, and dedicated read-only checks. Automated audit scripts must use a **read-only RAM role**, never creating or deleting backups.

### 18.2. Useful alerts

- **Log Backup switched OFF** outside a change window: high severity.
- **No successful data backup** within the agreed protection threshold.
- **PITR available range** starts later than the committed retention floor.
- **Log backup gaps/lag** exceeding RPO or absent new logs despite active source writes.
- **Local binlog storage** approaching limits; upload failures can block local purging.
- **Backup usage** climbing sharply above free quota and budget.
- **Cross-region backup delay** prolonged or replication failing.
- **Restore drill failure** missing RTO/RPO targets or business checksums.

### 18.3. Minimum quarterly drill runbook

1. Choose a **sandbox RDS instance** or authorized dataset in an isolated recovery environment.
2. Pick one timestamp **near the present** and one **near the start of the available recovery window**.
3. Restore to a **new RDS instance**, timing creation and restoration duration.
4. Validate schemas, row counts, checksums/business invariants, permissions, and private networking.
5. Point a **staging application** at the restored DB for read-only/isolated smoke tests.
6. Measure end-to-end RTO: detection → approval → restore → validation → simulated traffic switch.
7. Measure observed RPO: last recovered transaction relative to the simulated incident point.
8. Log manual steps, errors, and owners; schedule improvements.
9. **Clean up clones** and auxiliary fees after retaining audit evidence.

Drills must never touch production: never use live DNS/connection strings, never send real customer emails/payments, and never let staging workers publish events to production MQs.

## 19. Emergency runbook for data incidents

~~~mermaid
flowchart TD
    AL["Alert: deleted/corrupted data"] --> SCOPE["Scope: DB/table/transaction/time"]
    SCOPE --> HOLD["Contain harmful writes, preserve audits\nnever disable log backup"]
    HOLD --> RANGE{"Full backup + log backup\ncover range?"}
    RANGE -->|Yes| REST["Restore to new RDS instance\nprior to error"]
    RANGE -->|No| ALT["Check cross-region,\nDBS, archive, recycle bin"]
    REST --> V["Validate schema + rows + business"]
    V --> PLAN{"Only a few rows/tables\nor entire DB?"}
    PLAN -->|Partial| MERGE["Selective recovery + reconciliation"]
    PLAN -->|Whole DB| SWITCH["Controlled cutover\nwith rollback plan"]
    MERGE --> VERIFY["Smoke test, integrity, audit"]
    SWITCH --> VERIFY
    VERIFY --> CLOSE["Postmortem, measure RPO/RTO,\ncost, and policy updates"]
~~~

### 19.1. From minute one to recovery decision

1. **Identify** the incident source, impacted apps/instances, start time, and critical data.
2. **Isolate** the harmful feature/credential; pause faulty batch jobs without prematurely dropping the source database.
3. **Preserve evidence:** audits, logs, trace IDs, schemas, and current row snapshots where safe.
4. **Verify backup policy:** Log Backup ON, latest full backup, available recovery window, cross-region/DBS availability.
5. **Select target time** prior to the erroneous commit with explicit timezone conversion.
6. **Decide strategy:** full PITR clone, table-level restore, selective merge, or regional DR.
7. **Launch clone** using approved budget/permissions; never overwrite source.
8. **Validate** business invariants jointly with app owners and DBAs.
9. **Execute cutover/merge** under change approval; notify dependent services.
10. **Monitor post-recovery**, reconcile external side effects, and write the postmortem.

### 19.2. Role assignments

| Role | Decisions / Actions |
|---|---|
| Incident commander | Severity declaration, write freeze, recovery priority approval |
| DBA / Data owner | Target/chain verification, integrity checks, merge strategy |
| Platform / Cloud operator | Provision clone, configure VPC/RAM, decommission clone |
| Application owner | Graceful stop, DB endpoint config, smoke tests/idempotency |
| Security team | Audits, credential compromise review, data privacy, KMS |
| Finance / Compliance | Restore costs, retention, compliance evidence |
| Communication owner | Status updates to stakeholders |

**No single individual should unilaterally choose the target, launch the clone, swap the production endpoint, and declare recovery complete on a critical system** without proper approvals.

## 20. Common backup and PITR failure matrix

| Symptom | Hypothesis | How to check / resolve |
|---|---|---|
| Restore By Time option missing | Log Backup OFF, no full backup yet, unsupported instance | Backup policy, recovery range, engine/edition |
| Desired timestamp outside range | Backup/logs expired, incomplete chain | Check UI/API range, cross-region/DBS backups |
| Restore fails despite full backup | Missing logs, backend error, quota, permissions | Backup status, restore events, support ticket |
| PITR range shorter than expected 7 days | Standard retention/backup dependencies | Check Enhanced PITR eligibility |
| Toggled Log Backup off then back on | Old log sets purged, history gap | Cannot promise recovery over gap; escalate incident |
| Clone Running but unreachable | VPC/vSwitch, IP whitelist, endpoint, or account mismatch | RDS network, SG, credentials, DNS |
| Restored clone missing valid rows | Target precedes those rows' commits | Selective reconciliation from verified sources |
| Restored wrong table/schema name | Source/destination/mapping mistake | Verify row counts, checksums, mapping before merge |
| Have binlog file, replay fails | Missing base backup, log gap, format/position/GTID mismatch | Use managed RDS PITR or expert sandbox analysis |
| Local binlog fills instance disk | Write spike, backup lag, local retention rules | RDS monitoring, log backup health, disk capacity |
| Backup storage bill spikes | Heavy DML, raised retention/versions, archival | Inspect data/log usage, free quota, pricing |
| Billed after deleting RDS instance | Post-release backup retention, snapshots/DBS | Check Deleted Instance Backups policy and billing |
| Cross-region restore misses final seconds | Near-real-time log replication lag | Inspect available cross-region time/range |
| Restore takes too long | Large full backup, heavy log replay, small clone spec | Benchmark, adjust backup cadence/clone compute |
| App fails after cutover | Wrong DB secrets, network, schema, connection pool | Run smoke tests, check logs, compare RDS parameters |
| App rollback does not revert DB | DB schema/data already changed | Dedicated data rollback/reconciliation plan |

## 21. Hands-on lab: recovering accidentally deleted orders to a pre-incident point in time

**Objective:** prove that **data backup + binlog/log backup** can reconstruct database state immediately prior to an erroneous operation. Designed **strictly for an RDS MySQL sandbox with explicit budget and authorization**. If no test instance is available, execute a **paper drill** and timeline simulation; never spin up unapproved instances or execute `DELETE` in production.

### 21.1. Preparation and safety guardrails

| Component | Requirement |
|---|---|
| Account | Authorized sandbox containing zero real customer data |
| Database | ApsaraDB RDS for MySQL with dedicated demo schema **`pitr_lab`** |
| Backup | Successful data backup and **Log Backup ON** |
| Recovery window | Test timestamp inside available recovery range |
| Network | Approved VPC/SG and database client |
| Identity | MySQL user scoped strictly to lab schema; separate RAM restore operator |
| Budget | Approved to create one **pay-as-you-go RDS clone** and release after testing |
| Audit | Record restore targets, IDs, costs, approver, and timestamps |
| Cleanup | Delete only lab resources after verification |

**Do not assume a newly provisioned RDS instance immediately has PITR available.** You may need to wait for the initial base backup and log backup preparation; under Enhanced PITR modes, additional propagation time may apply. Check the Console before testing.

### Part A — Verify backup policy

1. Go to **RDS → Instance → Backup and Restoration → Backup Strategy**.
2. Record Full Backup Start Time, Cycle, and Retention.
3. Confirm **Log Backup ON**, and note log retention and PITR toggles if present.
4. Check the backup sets list and latest backup status.
5. Inspect **Time Range of Specific Points in Time for Restoration** or available recovery range.
6. Note total data/log backup usage vs free quota; do not alter retention without approval.

**If no valid data backup exists yet, stop the restore execution part**, complete the design on paper, or reschedule the lab once backups complete. Never toggle log backup on/off on a shared instance.

### Part B — Create demo data

Execute on the **lab schema** after confirming endpoint, account, and instance:

~~~sql
-- Run ONLY on an authorized RDS SANDBOX.
CREATE DATABASE IF NOT EXISTS pitr_lab;
USE pitr_lab;

CREATE TABLE IF NOT EXISTS orders (
    order_id VARCHAR(32) PRIMARY KEY,
    total_amount DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

-- Use purely synthetic lab IDs with zero PII.
INSERT INTO orders (order_id, total_amount, status)
VALUES
    ('LAB-001', 100000.00, 'PAID'),
    ('LAB-002', 250000.00, 'PAID'),
    ('LAB-003', 75000.00, 'CREATED');

SELECT order_id, total_amount, status FROM orders ORDER BY order_id;
SELECT UTC_TIMESTAMP(6) AS before_accident_utc;
~~~

**If the table already contains rows from a previous run**, do not blindly overwrite them. Pick a newly approved schema/instance or clean up per lab procedure after verification.

Expect **3 rows** with IDs `LAB-001`, `LAB-002`, and `LAB-003`. Record the UTC timestamp and backup/recovery window status. Ensure log backups cover the test window.

### Part C — Simulate bounded accidental deletion

**Only inside the dedicated lab**, once full backup + log chain exist. Wait several seconds after `before_accident_utc` so timestamps clearly separate by second:

~~~sql
-- DO NOT run in production.
USE pitr_lab;

START TRANSACTION;
DELETE FROM orders WHERE order_id = 'LAB-002';
COMMIT;

SELECT UTC_TIMESTAMP(6) AS after_accident_utc;
SELECT order_id, total_amount, status FROM orders ORDER BY order_id;
~~~

After committing, the demo table has **2 rows**, missing **`LAB-002`**. Never use an un-filtered `DELETE` without `WHERE` for simulations, never touch other schemas, and never alter backup settings.

### Part D — Pick target time and run PITR

1. Locate a timestamp **prior to the DELETE commit** from lab logs and recorded SQL timestamps.
2. Pick a restoration time **after the successful INSERT and before the DELETE commit**, leaving enough margin to avoid same-second contention.
3. Verify the timestamp sits inside the **available recovery time range**.
4. In the RDS Console, select **Restore Database / Restore Instance → By Time**.
5. Launch a **new RDS instance** in the sandbox VPC using approved pay-as-you-go specs.
6. Wait for restoration to complete; log creation timestamp, restore duration, clone ID, and endpoint.
7. Inspect the clone with a read-only/lab user without running modifying SQL before comparison.

**If the Console disallows picking a timestamp before DELETE** due to incomplete retention/full backup coverage, **never substitute an arbitrary timestamp and claim PITR passed**. Stop and document the root cause; that itself is a critical lab finding.

### Part E — Reconcile data and explain recovery mechanics

On the **restored clone**:

~~~sql
-- Read-only checks on the restored RDS instance.
USE pitr_lab;

SELECT COUNT(*) AS restored_count FROM orders;

SELECT order_id, total_amount, status
FROM orders
ORDER BY order_id;

SELECT COUNT(*) AS recovered_target
FROM orders
WHERE order_id = 'LAB-002';
~~~

Expect **3 rows** and **`recovered_target = 1`** when the target is chosen properly. On the **source lab**, only 2 rows remain (barring other edits), proving full-instance recovery produces an **isolated copy** rather than overwriting the source.

Mandatory lab report items:

- Masked source/clone RDS instance IDs.
- UTC timestamps before/after incident, PITR target, and available recovery range.
- Latest full backup and Log Backup ON evidence.
- Verification showing source has 2 rows, clone has 3 rows, and `LAB-002` is recovered.
- Wall-clock restore duration and resource/billing details.
- Conceptual merge plan for `LAB-002` if this were production; **do not execute merges into other environments during the lab**.

### Part F — Paper-based negative test scenarios

| Case | Expected outcome |
|---|---|
| Target precedes the first full backup | Console offers no valid recovery point |
| Log Backup was disabled prior to incident | Unbacked changes cannot be replayed |
| Target falls after DELETE commit | Restored copy still lacks row `LAB-002` |
| Confusing local time with UTC | Restores hours off from intended state |
| Insufficient RAM rights to create RDS clone | Restore fails to launch |
| Source VPC/SG blocks lab client from clone | Clone is Running but SQL checks cannot connect |
| Valid data backup but broken log chain | Exact PITR target cannot be guaranteed |
| 1,000 valid transactions occurred after target | Clone does not automatically contain those transactions |
| Deleting clone while keeping archived backups | Certain storage classes continue incurring charges |

Never deliberately **disable log backups** or **delete backup files** just to trigger negative tests; doing so can break PITR chains. Model and explain their impacts on paper instead.

### Part G — Cleanup and reconciliation

1. Mark the lab complete only after report and evidence review.
2. Ensure test applications no longer point to the clone.
3. Confirm no background workers/consumers still connect to the clone.
4. **Release the pay-as-you-go RDS clone** only when authorized and after verifying data retention rules.
5. Check **backup retention after release**, DB snapshots, log retention, downloaded archives, and any OSS backups.
6. Retain or clean up the demo schema **strictly within the lab** per policy; never drop shared databases/tables.
7. Audit RDS, networking, backup storage, and cloud billing once invoices post.
8. Update runbooks with measured restore times, issues hit, and next drill steps.

**Passing criteria:** `LAB-002` is recovered on the restored instance at the target timestamp without overwriting the source, backed by data and billing evidence and a clear explanation of why Full Backup + Log Backup must coexist.

## 22. Real-world scenarios and response playbooks

### 22.1. Bulk accidental price `UPDATE`

**Context:** a job overwrote prices on 120,000 products over 10 minutes. Rolling back the entire DB to before the job would lose valid orders placed during that window.

**Approach:** run full PITR to a clone prior to the bug; extract product/price history tables; reconcile valid changes occurring after the target; construct conditional batched updates keyed by product ID and version; maintain audit trails. If business logic uses an **effective price timeline** or external caches, reconcile order pricing actually charged.

### 22.2. `DROP TABLE orders` right before peak hours

**Context:** the `orders` table was dropped, causing read/write API failures while the RDS instance stays healthy.

**Approach:** pinpoint commit time, halt harmful writes, restore a clone (or table-level restore if supported), inspect FKs/triggers, and recover under strict controls. Reconcile `orders` against `order_items`, payment statuses, and idempotency/outbox events; never declare recovery solely by checking `COUNT(*)`.

### 22.3. Primary RDS hardware failure while standby survives

**Context:** RDS High Availability failed over from primary to secondary due to host failure. No logical deletion happened.

**Approach:** let **HA failover** and application reconnect/pool retries recover availability instead of jumping to an older PITR point. Verify data consistency, replica lag, and application health. Backups remain essential for disasters or logical errors.

### 22.4. Application calculation bug without table loss

**Context:** a buggy release wrote wrong amounts on 20 orders over 10 minutes while all other orders remained valid.

**Approach:** restore a clone to inspect pre-bug state, without assuming PITR alone identifies which values are right; reconcile using order/payment events and business approvals. Patch selective rows/fields and record accounting adjustments where required.

### 22.5. Production region becomes unrecoverable

**Context:** a full-region outage renders source RDS and same-region backups unreachable.

**Approach:** use **pre-configured** RDS/DBS cross-region backups; pick the latest available recovery point in the DR region, restore RDS there, spin up standby apps, and update secrets/endpoints/routing in a controlled manner; calculate actual RPO from cross-region backup lag and align DR plans for dependent services (OSS, MQ, DNS, KMS).

## 23. Self-assessment questions

1. Why do RDS primary/secondary replicas fail to protect against an accidental DBA `DELETE`?
2. Distinguish **data backup**, **local binlog**, and **log backup storage**.
3. Why is a standalone binlog file insufficient to restore a complete MySQL database?
4. In RDS MySQL, are local binlogs enabled by default? Can they be arbitrarily disabled like self-managed MySQL?
5. Does a **3-hour** local binlog retention mean PITR only works back 3 hours?
6. What is the default log backup retention period and typical range?
7. Why does disabling Log Backup risk destroying historical recovery capability?
8. What time granularity does Console PITR offer, and what pitfall arises when many transactions commit within the same second?
9. What is the difference between **7-day retention**, **5-minute RPO**, and **60-minute RTO**?
10. Why can Standard Log Backup expose an available recovery window shorter than configured retention?
11. What extra backups does Enhanced PITR retain to protect the recovery window?
12. Why must you check the **available recovery range** instead of guessing an arbitrary timestamp?
13. When should you restore a full instance to a **new instance** instead of restoring a table into the source?
14. Is individual database/table restoration available for all RDS storage types and editions?
15. Why must you never manually concatenate binlog files and replay them into production?
16. What UTC time corresponds to 17:15 in Vietnam?
17. Why can restoring to right before a bad transaction miss valid subsequent transactions?
18. How does Data Disaster Recovery (DBS) differ in scope from built-in RDS backups?
19. Is DTS streaming replication an immutable backup history? Why or why not?
20. Does cross-region backup guarantee RPO = 0 down to the final second if a whole region fails?
21. With 500 GB purchased on a cloud-disk RDS instance and compression off, what is the typical free backup quota?
22. Which types of data changes make log backups grow rapidly?
23. Why must a restored clone enforce RAM/VPC/security policies equivalent to production?
24. Does deleting an RDS instance guarantee all backups vanish immediately with zero ongoing billing?
25. Which metrics/alerts prove backups are actually recoverable?
26. Why must the lab wait for a full backup to finish and log backups to span the test interval?
27. Once clone restoration completes, do applications automatically switch to the new DB?
28. If the clone has 3 rows while source has 2, what is the next practical step?
29. What approvals and checks are required before lowering backup retention to save costs?
30. Which time components must a restore drill measure to calculate true RTO?

**Answer hints:** (1) logical errors replicate; (2) base snapshot / local replication log / historical backup log; (3) requires base state plus continuous chain; (4) always enabled, managed by RDS; (5) no, PITR uses log backup storage; (6) typically 7 days default, 7–730 days per policy/edition; (7) log backups may purge in 1–3 minutes; (8) one-second granularity, cannot split same-second commits; (9) retention duration, max data loss, and max downtime are distinct; (10) full backup dependencies; (11) preceding base full backup and continuous logs; (12) only timestamps with intact chains; (13) avoid overwriting source and enable reconciliation; (14) no; (15) ordering errors, duplicates, corruption; (16) 10:15 UTC; (17) clone holds state at target, lacking post-target writes; (18) granular table schedules/cross-account/specialized features; (19) erroneous deletes also sync; (20) no, replication lag applies; (21) 1,000 GB; (22) bulk DML, BLOB updates; (23) clones hold sensitive production data; (24) depends on retention policies and may bill; (25) log chain/range/restore drills; (26) PITR fails without an intact chain; (27) no; (28) selective merge after business verification; (29) change approval, dependency check, restore test; (30) detection, triage, restore, validation, cutover, smoke test.

## 24. Official Alibaba Cloud documentation and further study

The following documentation was referenced while preparing this lesson, focusing on **ApsaraDB RDS for MySQL**. Most pages were updated in **2026**; Console terminology may vary between **Basic Backup** and **Advanced Backup** policies, regions, engines, and storage types. Links describe **product functionality** and do not replace verifying the exact capabilities of your active instance.

### 24.1. Backup and PITR

- [RDS MySQL backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide) — data backup, log backup, local binlogs, quotas, and backup usage.
- [Automatic and manual full data backups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup) — cycles, retention, backup policies, and schedules.
- [RDS MySQL log backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-log-backup-feature) — toggling log backups, 7–730 day retention, and deletion warnings when disabling.
- [Enhanced point-in-time recovery policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection) — protecting recovery windows via full backup dependencies.
- [Phased rollout of enhanced PITR](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-mysql-recovery-ability-gradually-upgrade-at-any-point-in-time-from-january-11-2024) — region/instance eligibility and rollout schedules.
- [Local binlog retention policies](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/view-and-delete-the-binary-log-files-of-an-apsaradb-rds-for-mysql-instance) — local binlogs, file cleanup, and storage limits.
- [Generation and purging of MySQL binlogs](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/generation-and-clearing-rules-of-mysql-binlogs) — distinguishing local binlogs from log backups.

### 24.2. Restoration

- [Restore full data of an RDS MySQL instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance) — launching a new instance from a backup set or point in time.
- [Restore individual databases and tables](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-individual-databases-and-tables-of-an-apsaradb-rds-for-mysql-instance) — local SSD/cloud disk constraints, free/paid fast restore, and destinations.
- [Data restoration methods overview](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restoration-1/) — selecting restore modes for deletions, lost instances, DB/tables, and self-managed targets.
- [Data restoration FAQ](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/faq-about-data-restoration) — full backup + log chains, backup suffixes on table restores.
- [Restore MySQL binlog to self-managed instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-the-data-of-an-apsaradb-rds-for-mysql-instance-from-a-specific-point-in-time-to-a-self-managed-database) — replaying binlogs **after** restoring a full backup into self-managed MySQL.

### 24.3. Cross-region, backup lifecycle, and billing

- [RDS MySQL cross-region backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-cross-region-backup-feature-of-an-apsaradb-rds-for-mysql-instance) — creating backup copies in another region.
- [Restore across regions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-the-data-of-an-apsaradb-rds-for-mysql-instance-across-regions) — cross-region RPO, cloud disk/local SSD restore limits.
- [Backup pricing and billable items](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/billable-items-billing-methods-and-pricing) — storage overage charges, backup retention, and clone costs.
- [Reduce or delete backup files](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/delete-the-backup-files-or-reduce-the-size-of-backup-files-of-an-apsaradb-rds-for-mysql-instance) — risks of erasing history when disabling log backups.
- [Backup retention after releasing instances](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-backup-retention-policies-for-released-instances) — post-release retention, billing, and storage type restrictions.
- [Download RDS backups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/download-the-backup-files-of-an-apsaradb-rds-for-mysql-instance-download-the-backup-files-of-an-apsaradb-rds-for-mysql-instance) — download, conversion, and network costs.
- [Default RDS backup vs Data Disaster Recovery](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/differences-between-default-rds-backups-and-data-disaster-recovery) — when to supplement with DBS.

### 24.4. Operational rules to remember

1. **Base backup + continuous log chain = core technical prerequisite for PITR.**
2. **Local binlog retention differs from log backup retention**; never conflate them when estimating recovery windows.
3. **RPO, RTO, and retention** must be defined, tracked, drilled, and reported separately.
4. **Restore to a new instance first**, validate data and application compatibility, and only then decide on cutover or selective merging.
5. **Never disable Log Backup or reduce retention** without an impact assessment and change approval.
6. **Cross-region backups do not guarantee zero data loss**; lag, restores, and cutovers must all be verified.
7. **Clone instance costs and post-release backup storage fees** must be managed alongside routine RDS costs.
8. **A successful backup run never replaces a successful restore test.**

**Conclusion:** on Alibaba Cloud, a relational database protection plan goes beyond toggling backup schedules in RDS. For **RDS MySQL**, a verifiable strategy combines **full data backups, log backups/PITR covering a valid recovery window, pre-error target selection, clone restoration, business validation, RAM/VPC controls, budgeting, and RPO/RTO drills**. When live data suffers accidental deletion or corruption, **restoring safely into an isolated environment and reconciling valid transactions** matters far more than hastily rolling back a production database.
