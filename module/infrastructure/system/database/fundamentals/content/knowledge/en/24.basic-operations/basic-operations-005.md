# Data Recovery and Why Recoverability Must Be Verified

A database system can suffer incidents even while applications and servers appear healthy: a user accidentally deletes data, a buggy update overwrites rows in bulk, a disk fails, a server is encrypted by ransomware, or a deployment breaks the schema. When that happens, the critical question is not just "did we take a backup?" but **can we restore the right data, to the right point in time, within an acceptable duration?**

**Backup** creates a copy of data to use during an incident. **Restore** brings data from that copy back into a usable environment. **Recovery** restores operations and data state, which may include restoring, replaying transaction logs, checking consistency, and returning the application to service. These three concepts are related but not synonymous.

This lesson belongs to the **Basic Operations** chapter of **DATABASE_FUNDAMENTALS**. Learners will understand RPO/RTO objectives, backup types, backup consistency, point-in-time recovery (PITR), protecting and retaining copies, restore workflows, methods to verify recoverability, and the role of drills. Examples use PostgreSQL for illustration; exact commands, formats, and mechanics vary by DBMS and storage service.

## 1. How Do Backup, Restore, and Recovery Differ?

| Concept | Purpose | Example |
| --- | --- | --- |
| **Backup** | Create a copy of data usable later | Export a database to a file or create a physical copy |
| **Restore** | Read a copy and rebuild data in a target environment | Load a backup file into a new database |
| **Recovery** | Bring a database to a consistent state meeting recovery targets | Restore a base backup and replay WAL up to just before an accidental deletion |

The existence of a backup file does not prove data is recoverable. Files can be missing, corrupted, encrypted with a lost key, version-incompatible, or missing essential components. Only an actual restore proves critical steps of the procedure work.

### 1.1. Scenarios Requiring Recovery

- **Human error:** accidentally dropping a table, running an unfiltered UPDATE, or overwriting data.
- **Application bug:** a new release writes bad data or a migration alters structure unexpectedly.
- **Hardware/storage failure:** disk loss, filesystem corruption, or storage volume failure.
- **Infrastructure outage:** server, availability zone, or cloud account outage.
- **Attack:** ransomware deletes or encrypts both live data and accessible backups.
- **Late-detected data corruption:** need to return to a point before bad data appeared.

Each scenario can require a different recovery approach. Recovering one accidentally deleted table might only require extracting a subset of data from a backup into the live environment. Losing an entire server may require provisioning a new machine and restoring the database, configs, keys, and dependent services.

### 1.2. Backups Do Not Replace Change Controls

Backups help recover after an incident, but do not replace least-privilege access, SQL reviews, controlled migrations, application testing, monitoring, and approval workflows for risky actions. Those controls reduce the likelihood of needing a restore and limit the blast radius.

## 2. Two Core Objectives: RPO and RTO

When designing a recovery plan, agree on how much data loss and downtime the business can tolerate.

- **RPO (Recovery Point Objective):** the maximum acceptable amount of data loss, usually expressed as a time interval of data.
- **RTO (Recovery Time Objective):** the target duration to restore a service to a defined operational level.

For example, suppose a system sets an RPO of 15 minutes and an RTO of 2 hours:

- When an incident occurs, data is restored to a point no older than 15 minutes before the incident according to the agreed measurement method.
- The service must return to operation within at most 2 hours, including detection, decision-making, provisioning, restoring, verification, and application cutover.

RPO and RTO are **objectives to be verified**, not guarantees automatically achieved simply by turning on backups.

### 2.1. Distinguishing RPO from Backup Schedule

If only a daily full backup is taken, the potential data-loss window after an incident can be nearly a full day, depending on backup timing and log availability. Pairing a baseline backup with continuously archived WAL/logs allows recovering closer to the incident timestamp.

The backup schedule alone does not determine RPO. Consider backup frequency, transaction-log archival latency, point-in-time recoverability, backup completion time, and copy accessibility when the primary system fails.

### 2.2. RTO Encompasses Multiple Stages

RTO is not just how long the restore command runs. It can also include incident detection, scope assessment, infrastructure provisioning, retrieving credentials/keys, transferring backup files, replaying logs, validating data, updating connection config, and verifying application health.

A large backup can take hours to download and restore. When RTO is tight, measure times at near-production data volume, pre-stage infrastructure, and automate repeatable steps.

### 2.3. Sample Objective Selection

| System Type | Illustrative RPO/RTO | Operational Meaning |
| --- | --- | --- |
| Low-criticality internal tool | RPO 24 hours, RTO 1 day | Daily backups and manual restore procedures are acceptable |
| Retail storefront application | RPO 15 minutes, RTO 2 hours | Requires baseline backups, continuous logs, monitoring, and drills |
| Critical transaction system | RPO a few minutes or less, short RTO | Requires HA/DR architecture, continuous log shipping, automation, and rigorous testing |

These are only examples. Real targets must be set by system owners and business stakeholders based on acceptable loss, compliance requirements, cost, and operational capacity.

## 3. Common Backup Types

No single backup type is optimal for every database. Understand what data gets backed up, how it restores, and each type's limits.

### 3.1. Logical Backup

Logical backups export database objects at a logical level—such as schemas, tables, data, views, or routines—as SQL commands or a custom dump format.

PostgreSQL tool examples:

- `pg_dump` backs up a single database.
- `pg_dumpall` can export multiple databases and cluster-wide objects like roles/globals within supported scope.
- `pg_restore` restores archives produced by `pg_dump` in suitable formats.

Advantages:

- Can selectively restore databases, schemas, or tables as needed.
- Easier to move data across compatible versions/architectures than physical backups.
- Can extract subsets of data for selective recovery.
- Dump files can be inspected, stored, and handled as artifacts.

Limitations:

- Restoring large databases can be slow because objects must be created and rows loaded.
- Must account for roles, privileges, extensions, collations, and object dependencies.
- Not all cluster-level components live inside a single-database dump.
- Logical dumps do not necessarily preserve every physical layout detail or server setting.

### 3.2. Physical Backup

Physical backups copy the data files and physical components the DBMS needs to rebuild a database cluster or instance using a supported method.

Advantages:

- Suitable for large databases needing full recovery.
- Often restores faster than logical restores in many scenarios.
- Can pair with transaction logs to recover to a point in time.

Limitations:

- Typically tied to a specific DBMS, storage format, architecture, and version compatibility rules.
- Inconvenient for extracting a single table.
- Must be captured safely while running; never arbitrarily copy a live data directory.
- Requires managing logs, manifests, tablespaces, and recovery configuration.

### 3.3. Full, Incremental, and Differential Backups

| Type | Content | Typically Required for Restore |
| --- | --- | --- |
| **Full backup** | Complete copy of the selected scope | The full backup |
| **Incremental backup** | Changes since the previous backup in the incremental chain | The full backup and all related incrementals in exact order |
| **Differential backup** | Changes since the most recent full backup | The full backup and the needed differential backup |

Naming and implementation vary across tools. Some DBMSs have native incremental mechanisms; some external backup solutions construct incrementals using blocks or snapshots.

Incrementals save storage and backup time, yet dependency chains can complicate restores. If one link is missing, subsequent backups may not suffice to reconstruct the intended state. Therefore, test the entire backup chain rather than checking only the latest file.

### 3.4. Storage Snapshots

A snapshot is a point-in-time capture of a volume, filesystem, or storage service. Snapshots can be taken quickly and help clone volumes or recover environments.

However, a storage snapshot **does not automatically equal a consistent database backup**. Verify whether the snapshot is:

- **Crash-consistent:** equivalent to state after an abrupt power loss; the DBMS may need log recovery.
- **Application-consistent:** coordinated with the DBMS to establish a clean data point per DBMS or provider mechanisms.
- **Multi-volume consistent:** if data and WAL reside on separate volumes, snapshots must capture all volumes at a compatible point.

Never arbitrarily copy changing data files and treat them as a valid physical backup. Use DBMS-supported backup tools or snapshot procedures verified for your specific DBMS.

### 3.5. Backups and Transaction Logs

Many DBMSs record changes in a transaction log. PostgreSQL uses **WAL (Write-Ahead Log)**. Pairing a baseline backup with required WAL segments lets the system replay changes past the backup timestamp to reach a recovery point.

This is the basis of **point-in-time recovery (PITR)**. The base backup supplies the initial state; transaction logs advance state to the target timestamp.

```mermaid
flowchart LR
    B["Base backup"] --> W1["WAL segment 1"]
    W1 --> W2["WAL segment 2"]
    W2 --> W3["WAL segment 3"]
    W3 --> T["Recovery target"]
    T --> R["Recovered database"]
```

If required WAL segments between the backup and target point are missing, continuous replay to that point cannot proceed. Thus, WAL archiving is an integral part of a backup/PITR plan, not an optional extra.

## 4. Backups Must Be Consistent with the Database

A database may be processing `INSERT`, `UPDATE`, and `DELETE` statements while a backup runs. The copy must represent a meaningful state under the DBMS's consistency rules.

### 4.1. Consistent Logical Snapshots

Logical backup tools typically use snapshot or transaction mechanisms to read a consistent state throughout the dump, as supported by the DBMS. This prevents dumping some tables before a transaction and others after it in an unsynchronized state.

If backing up multiple databases individually, do not assume those dumps share a single cluster-wide consistent timestamp. Databases can change between individual dump runs.

### 4.2. Online Physical Backups

Online physical backups must follow the DBMS backup protocol and typically rely on WAL/logs to reconcile changes occurring during the copy. Copying open data files directly can create an inconsistent file set.

Use native tools like `pg_basebackup` for PostgreSQL or the official online backup mechanism of your DBMS. Read the exact version documentation to understand prerequisites, required logs, and backup completion steps.

### 4.3. Accompanying Data and Configuration

A database can depend on components outside data files:

- Roles, users, privileges, and authentication configs.
- Extensions, plugins, and compatible versions.
- Tablespaces, storage paths, and filesystem permissions.
- Config parameters, encodings, and locales/collations.
- Certificates, secrets, or encryption keys.
- Jobs, schedulers, replication slots, or external integration configs.

Not everything resides inside one backup file. Inventory dependencies and store configurations/secrets via separate secure procedures. Never put decryption keys or plaintext passwords in the same location as encrypted backups.

## 5. Designing a Backup Policy

A backup policy must answer: what is backed up, when, where it is stored, how long it is kept, who has access, and how recoverability is verified.

### 5.1. Defining Scope

Classify data by criticality:

- Production databases and business schemas.
- Configuration or application metadata databases.
- Roles, privileges, and cluster-wide objects.
- Attachments or object storage linked to database rows.
- Deployment configs, migrations, and application versions.
- Transaction logs required for PITR.

If a database row points to a file in object storage, backing up only the database may not suffice to restore the full record. Coordinate backup points across the database and file storage.

### 5.2. Choosing Schedule and Retention

Illustrative policy example:

| Activity | Schedule | Goal |
| --- | --- | --- |
| Logical dump for medium databases | Daily | Selective recovery and environment portability |
| Physical base backup | Weekly | Full cluster recovery |
| Continuous WAL archiving | Per archive configuration | PITR between base backups |
| Manifest/checksum check | After every backup | Detect missing or corrupted files early |
| Test restore | Monthly | Prove the recovery workflow |
| Full-system DR drill | Quarterly or by risk level | Verify RTO, coordination, and runbooks |

Actual schedules must meet RPO/RTO and capacity limits. Retention defines how long backups, WAL, and snapshots are kept; account for storage growth over time and data-retention regulations.

### 5.3. The 3-2-1 Rule

A common guideline is the **3-2-1** rule:

- Keep at least 3 copies of data (including the live copy).
- Store on 2 different media types or independent failure domains.
- Keep at least 1 copy offsite/outside the primary system.

In modern environments, this is often extended to 3-2-1-1-0: adding one offline/immutable copy and zero unverified backup errors after testing. This is a mnemonic, not a substitute for risk assessment. Three copies inside the same cloud account under the same deletion permissions can still all be deleted simultaneously.

### 5.4. Offsite and Immutable Backups

- **Offsite:** store one copy in a separate region or account so a primary site outage does not destroy all copies.
- **Offline:** a copy not continuously connected to routine operational networks or accounts.
- **Immutable:** a storage policy preventing modification or deletion during a protection period even if operational credentials are compromised, subject to provider mechanisms and limits.

Review administrative privileges, retention locks, account deletion protections, and recovery access workflows if primary access is lost. Immutability will not help if decryption keys are missing or if data was already encrypted/corrupted before being backed up.

## 6. Protecting Backups and Access Control

Backups often contain the system's entire sensitive dataset. A backup file can be even riskier than a single record because it aggregates data across many users.

### 6.1. Encryption in Transit and at Rest

- Encrypt transit when uploading backups to storage repositories.
- Encrypt backups at rest according to security policy.
- Manage decryption keys separately from backup storage locations.
- Control key rotation, versioning, read access, and key recovery workflows.
- Test decryption during drills; an encrypted backup without its key is unusable.

### 6.2. Dedicated Accounts and Privileges

Use separate service identities for backup, restore, and administration. Restrict read/write/delete permissions by duty. Do not share the database superuser account and storage admin account across all tasks.

An attacker who compromises an application should not automatically hold permission to delete off-system backups. Separate accounts, MFA, approvals for destructive actions, and audit logging reduce risk.

### 6.3. Controlling Sensitive Information in Dump Files

Logical dumps can contain personal data, tokens, or secrets. Never send production dump files via email/chat or place them in public shared folders. When test data is needed, use synthetic data or controlled masking workflows.

## 7. Recovering to a Point in Time: Point-in-Time Recovery

PITR allows restoring a database to a timestamp after a baseline backup, provided all needed logs and proper recovery configuration are available.

For example, an accidental delete runs at 14:35. If the latest backup ran earlier and WAL was archived continuously, you can stand up a new database and replay logs up to just before the deletion.

### 7.1. Components of PITR

1. **Base backup:** the baseline physical copy.
2. **WAL archive:** a continuous log sequence starting from the required point.
3. **Recovery configuration:** tells the DBMS where to find WAL and where to stop.
4. **Recovery target:** a timestamp, transaction ID, named restore point, or other DBMS-supported target.

PITR cannot bridge a missing WAL gap. Monitor archive lag, upload errors, and WAL storage space; having only base backup files is not enough.

### 7.2. Conceptual PostgreSQL Workflow

A typical PITR workflow:

1. Select a valid base backup prior to the desired recovery point.
2. Provision a new, isolated data directory/instance.
3. Restore the base backup contents using the appropriate tool.
4. Configure the WAL archive location and WAL restore command.
5. Set the recovery target, such as just before the erroneous operation.
6. Create the recovery signal/configuration per your PostgreSQL version and start the instance.
7. Wait for recovery to complete and verify state.
8. Inspect business data before cutting application traffic over to the new instance.

Config filenames and recovery target syntax have changed across PostgreSQL versions. Follow the documentation for your exact version rather than copying old configs mechanically.

### 7.3. Which Timestamp Should You Recover To?

Do not blindly recover to the moment an incident was detected if data corruption started earlier. Determine when the erroneous action ran, when data first went bad, whether valid transactions occurred afterward that should be kept, and whether correct data can be extracted from the recovered copy and re-imported into production.

For accidental deletions, it is often safer to restore into an isolated instance, verify, and extract the needed subset rather than immediately replacing production with an entire old database. This reduces the risk of losing valid transactions committed after the recovery point.

## 8. PostgreSQL Backup and Restore Examples

The following examples illustrate logical backups. Run them using accounts with appropriate privileges, in approved environments, saving files to protected locations. Substitute host, database, user, and paths for your real environment; never put passwords directly into command history.

### 8.1. Creating a Custom-Format Logical Backup

```bash
pg_dump \
  --host=db-host \
  --username=backup_user \
  --format=custom \
  --file=shop_2026-12-15.dump \
  shop
```

Custom format works with `pg_restore` and supports object selection, ordering, or parallelism as supported by the tool. This file dumps only the specified database; it does not automatically include cluster-wide roles and settings.

### 8.2. Inspecting Archive Contents

```bash
pg_restore --list shop_2026-12-15.dump
```

The list command confirms the archive is readable and displays contained objects. This is a preliminary check, not proof of a full restore or valid business data.

### 8.3. Restoring into a New Test Database

```bash
createdb --host=db-test --username=restore_user shop_restore_test

pg_restore \
  --host=db-test \
  --username=restore_user \
  --dbname=shop_restore_test \
  --no-owner \
  shop_2026-12-15.dump
```

Use a dedicated test database or instance so production is never overwritten. Depending on the environment, roles, extensions, schemas, and privileges may need to be created before restoring. The `--no-owner` option changes how ownership is applied; use it only when required by target environment policy and when a proper privilege assignment plan is in place.

### 8.4. Verifying Data After Restore

After restoring, check specific conditions:

```sql
SELECT COUNT(*) FROM customers;
SELECT COUNT(*) FROM orders;
SELECT COUNT(*) FROM order_items;

SELECT COUNT(*)
FROM order_items oi
LEFT JOIN orders o ON o.id = oi.order_id
WHERE o.id IS NULL;
```

These queries are only examples. Row counts must be compared against baselines or authoritative reports; orphan-row checks must reflect the actual schema. Also run application smoke tests, constraint checks, critical queries, and privilege checks.

### 8.5. Dumping Roles/Global Objects

In PostgreSQL, cluster-wide roles and objects are not fully captured in a single-database `pg_dump`. Back up globals separately with an appropriate tool, such as `pg_dumpall` with its globals-only option. Handle this file carefully because it may contain role definitions and privilege details.

## 9. Controlled Restore Procedures

During an incident, recovery must execute as a structured procedure with clear owners, timestamps, and verifications.

### 9.1. Before Restoring

1. **Confirm the incident:** identify affected databases, tables, tenants, or clusters.
2. **Stop ongoing damage:** halt faulty jobs or write streams; isolate compromised accounts/hosts if breach is suspected.
3. **Preserve evidence:** capture logs, timestamps, query IDs, and incident details per procedure.
4. **Choose targets:** align RPO, RTO, and recovery point with business owners.
5. **Select backup sources:** verify base backup, WAL/logs, manifests, checksums, decryption keys, and access rights.
6. **Prepare target environment:** disk capacity, DBMS version, extensions, roles, networking, and security.

### 9.2. During Restore

- Use an isolated target environment with controlled access.
- Record the exact backup, log range, and recovery target used.
- Monitor progress, disk space, file read errors, decryption errors, and DBMS errors.
- Prevent production applications from writing to the recovering instance.
- If the restore fails, preserve logs and diagnose root cause before retrying with an adjusted plan.

### 9.3. After Restore

- Verify the DBMS starts cleanly and recovery has completed.
- Check schemas, constraints, indexes, extensions, roles, and privileges.
- Reconcile key data against trusted sources or baselines.
- Run critical queries and core business flows.
- Check related components such as file/object storage, queues, and dependent services.
- Obtain business sign-off on the recovered data state.
- Cut traffic over per plan, monitor closely, and log any discrepancies.
- Create a fresh backup once the system stabilizes per policy.

```mermaid
flowchart TD
    A["Detect incident"] --> B["Contain and stop bad writes"]
    B --> C["Choose RPO/RTO and recovery point"]
    C --> D["Verify backup, WAL, keys, and environment"]
    D --> E["Restore into isolated environment"]
    E --> F["Replay logs to recovery target"]
    F --> G["Verify DBMS, schema, and data"]
    G --> H{"Business confirms valid?"}
    H -->|No| I["Investigate / choose different recovery point"]
    I --> C
    H -->|Yes| J["Controlled traffic cutover"]
    J --> K["Monitor and record post-mortem"]
```

## 10. Verifying Backups and Restorability

Verification must happen across multiple layers. A backup that succeeds at file creation validates only part of the workflow.

### 10.1. Post-Backup Checks

- Backup command returned a success exit code.
- File or object exists with a plausible size.
- Manifest/checksum generated and validated.
- File is readable by the corresponding tool.
- Copy transferred to the expected storage repository.
- WAL/log archiving is continuous with no unexpected gaps.
- Alerts fire if a backup fails or becomes overdue.

Checksums detect unintended changes to file contents, yet do not prove the DBMS can restore that file into a working database.

### 10.2. Actual Restore Testing

A restore test requires at minimum:

1. Pulling the backup from the actual archive repository, not just a local file on the backup host.
2. Decrypting using the same key-retrieval workflow used during an incident.
3. Restoring into a clean, isolated environment.
4. Starting the DBMS and verifying recovery completion.
5. Inspecting schemas, data, constraints, and privileges.
6. Running representative business queries/flows.
7. Measuring each stage's duration and total time.
8. Recording results, errors, and remediation actions.

Merely listing an archive or verifying checksums is not a complete restore test.

### 10.3. Verifying Data After Recovery

Do not compare only total row counts. Two databases with identical row counts can still contain different data. Choose business-meaningful checks:

- Row counts broken down by status and time range.
- Monetary or quantity totals matching confirmed reports.
- Foreign-key integrity and orphan checks.
- Key business identifiers and ID ranges.
- Sample records cross-checked against trusted external records.
- Consistency between the database and linked file/object storage.

If valid changes could occur after the backup, comparisons must account for the recovery point and transactions lost within RPO.

### 10.4. Measuring Actual RTO and RPO

In each drill, record when the simulated incident was declared, when the restore could start, backup download/decryption time, restore and log replay time, verification and traffic cutover time, the latest recovered data timestamp, and the volume of lost or needing-reentry transactions.

From those measurements, compute actual outage duration and actual data loss. If targets are exceeded, adjust architecture or procedures and drill again.

## 11. Recovery Drills and Runbooks

A **runbook** is an actionable operational guide to follow during an incident. Good runbooks specify owners, preconditions, commands or actions, expected outputs, error handling, and exit criteria.

### 11.1. Essential Runbook Contents

- List of databases, business owners, and criticality tiers.
- Approved RPO/RTO targets.
- Locations of backups, WAL/logs, and manifests.
- Procedure to securely obtain credentials/decryption keys.
- DBMS version, extensions, and required setup configs.
- Restore steps and recovery target configuration.
- Methods to verify data and business workflows.
- Authority who approves traffic cutover.
- Contacts for application, DBA, infrastructure, and security teams.
- How to record incidents, timings, and drill outcomes.

Runbooks must have an accessible copy when primary systems are down. If instructions sit only inside the database or a wiki tied to a locked-out account, you may be unable to read them when a restore is needed.

### 11.2. Drilling by Tier

- **Table-level recovery:** selectively restoring a table or group of records.
- **Database-level recovery:** rebuilding a single database in a clean environment.
- **Point-in-time recovery:** recovering to a moment right before an erroneous action.
- **Instance/cluster recovery:** restoring an entire instance or cluster.
- **Disaster recovery:** rebuilding the service in another region or account when the primary environment is unusable.

Each tier tests a different set of dependencies. Successfully restoring one table does not prove an entire cluster can be rebuilt; a successful PITR on a test box does not prove traffic cutover and production RTO can be achieved.

### 11.3. Safe Drills

- Execute in an isolated environment.
- Never overwrite or delete production backups during drills.
- Prevent real applications from accidentally connecting to test databases.
- Use access-controlled data.
- Explicitly confirm start/end times and observers.
- Destroy the test environment per procedure after preserving evidence.

## 12. Backups Differ from Replication and High Availability

Replication and high availability (HA) keep services running when a node fails. They do not replace backups.

| Mechanism | Primary Goal | Limitation if Used Instead of Backups |
| --- | --- | --- |
| **Backup** | Maintain copies to recover data at saved points | Can take time to restore and lose data after the recovery point |
| **Replication** | Copy changes to other nodes | Accidental deletes/bad edits replicate to standby nodes |
| **HA/failover** | Shift service to a healthy node | Does not automatically revert to before data corruption |
| **Snapshot** | Record storage state at a point in time | May lack consistency or logs needed for recovery |

For example, a mistaken `DELETE` committed on primary replicates to standby. Failing over to standby still shows the data deleted. Only backups/PITR can return data to before that statement.

Sound designs combine backups, log archiving, replication/HA, and drills. Each mechanism addresses a distinct risk class.

## 13. Common Mistakes in Backup and Restore

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Backing up only to the same host | Losing the host can lose the backups too | Keep offsite copies or isolated accounts/regions |
| Not saving WAL/logs | Cannot perform PITR to desired point | Design continuous archiving and monitor gaps |
| Never test-restoring | Unknown whether copies actually work | Schedule documented restore tests |
| Backing up after data is already corrupted | New backups preserve bad data | Keep multiple historical points and monitor error times |
| Copying live DBMS data folders | Can produce an inconsistent copy | Use native backup tools or supported snapshots |
| Only checking file existence | Misses logical corruption or missing dependencies | Actually restore and verify business logic |
| Encrypting backups then losing keys | Unreadable backups | Back up key-management/recovery workflows |
| Same deletion permissions for backups and production | Attacks can delete both | Separate permissions, immutable/offline, MFA |
| Ignoring transfer/restore duration | Breaches RTO | Measure at realistic scale and automate |
| Omitting roles/extensions/config | Restored database fails to run apps | Inventory dependencies and back up globals/config |
| Cutting traffic over before verification | Serves wrong or missing data | Enforce business acceptance checks before cutover |
| Drilling only on tiny datasets | Cannot predict real RTO | Use near-production data volume and infrastructure |

## 14. Scenario Example: Accidental Order Deletion

Suppose an operator runs a delete orders statement without a filter condition. The system detects it minutes later.

A controlled response:

1. Halt the offending task or write permissions so deletions stop.
2. Record the timestamp and associated transaction from logs.
3. Choose a recovery point immediately before the erroneous action.
4. Restore the base backup and replay WAL up to that point in a separate instance.
5. Inspect affected orders and relationships with `order_items`, `payments`, and `shipment`.
6. Extract the exact rows needing recovery, identifying keys and dependent relationships.
7. Load verified data into production via a reviewed transaction and procedure.
8. Reconcile totals, statuses, and related systems.
9. Confirm with the business owner, then reopen write traffic.
10. Perform root-cause analysis and add preventive safeguards.

Replacing all of production with an old copy could discard valid orders placed after the recovery point. Hence, selective recovery from a dedicated PITR instance is often safer than replacing the entire database.

## 15. Backup Design and Operations Checklist

Before considering a system recoverable, verify:

- [ ] System owners and business stakeholders have defined RPO/RTO.
- [ ] Backup scope covers databases, globals/roles, configurations, and dependent data.
- [ ] Backup types fit data size and restore goals.
- [ ] Online backups respect DBMS consistency mechanisms.
- [ ] WAL/transaction logs are archived continuously if PITR is required.
- [ ] Exit codes, sizes, manifests/checksums, and archive lag are monitored.
- [ ] Offsite copies or isolated regions/accounts exist.
- [ ] Immutable/offline copies exist appropriate to the threat model.
- [ ] Backups are encrypted and keys have a separate recovery procedure.
- [ ] Backup/restore/delete permissions are separated and audited.
- [ ] Retention satisfies recovery needs and storage regulations.
- [ ] Periodic restore tests run in a clean environment.
- [ ] Schemas, constraints, data, and business flows are verified post-restore.
- [ ] Recovery duration and achieved data point are measured.
- [ ] Runbooks remain accessible if production is down.
- [ ] Table/database/PITR/DR drills match system criticality.
- [ ] Clear decision makers and cutover approvers are assigned.
- [ ] A new backup is taken and verified once the recovered system stabilizes.

## 16. Practice Exercises with Answers

### Exercise 1 — Distinguishing Backup and Restore

Does a completed backup mean the database has been successfully recovered?

**Answer:** No. Backup only creates a copy. You must restore into a suitable environment, start the DBMS, and verify data to prove recoverability.

### Exercise 2 — RPO and RTO

A service has an RPO of 30 minutes and an RTO of 3 hours. What do these two targets express?

**Answer:** Acceptable data loss does not exceed 30 minutes per the agreed measurement method; the service must resume operation within at most 3 hours after an incident is declared per procedure.

### Exercise 3 — Choosing Backup Types

A large database needs fast full recovery and the ability to roll back before an accidental deletion. What combination should be considered?

**Answer:** Physical base backups paired with continuous WAL/log archiving for PITR, plus periodic restore tests.

### Exercise 4 — Do Logical Backups Include All Roles?

Is a single-database `pg_dump` guaranteed to contain all PostgreSQL cluster-wide roles?

**Answer:** No. Globals/roles must be backed up separately using appropriate tools/options, while verifying privileges and dependencies.

### Exercise 5 — Why Not Copy Data Directories Arbitrarily?

The DBMS is running and writing data. Can you copy the live data directory and treat it as a valid physical backup?

**Answer:** No. Files can change mid-copy, creating an inconsistent state. Use native backup tools or DBMS-supported snapshots along with required logs.

### Exercise 6 — Missing WAL

You have a base backup, but a WAL segment is missing between the backup timestamp and the recovery target. Is PITR to the target guaranteed?

**Answer:** No. A continuous required log chain is needed; a gap can prevent recovery to the target.

### Exercise 7 — Snapshots and Backups

A volume snapshot is taken rapidly. What must be verified before treating it as a valid database backup?

**Answer:** Confirm whether the snapshot is crash-consistent or application-consistent, whether related volumes share the same point in time, which WAL the DBMS requires, and whether the restore procedure has been tested.

### Exercise 8 — Does Replication Replace Backups?

A standby receives all changes from primary. If a user accidentally drops a table and commits, can the standby lose the table too?

**Answer:** Yes. Bad changes replicate. Backups and PITR are needed to revert to before the mistake.

### Exercise 9 — Is Checksum Verification Enough?

The backup file's checksum matches. Can you conclude the application will work after a restore?

**Answer:** No. Checksums confirm the file has not changed relative to the checksum, not that the DBMS can restore it, dependencies are complete, or business data is valid. Perform a real restore and smoke test.

### Exercise 10 — Encrypted Backups

Backups are encrypted, but the decryption key is stored only on the production server. If the server is lost completely, what is the issue?

**Answer:** You can lose the key too and be unable to read the backup. Keys must be managed separately, protected, and have a disaster-access procedure.

### Exercise 11 — Restoring an Old Database Over Production

A PITR copy is recovered to just before an incident. Should you immediately replace production with it?

**Answer:** Not yet. Check valid transactions committed after the recovery point, assess extracting only the lost data, and cut over only after confirmation.

### Exercise 12 — Measuring RTO

A restore drill took 90 minutes, excluding 45 minutes to download the backup and 30 minutes to test the application. What is the actual total duration?

**Answer:** 90 + 45 + 30 = 165 minutes, or 2 hours 45 minutes. All stages defined in RTO must be counted.

### Exercise 13 — Incremental Backups

An incremental chain depends on a full backup and earlier incrementals. If one link is lost, what is the risk?

**Answer:** The chain may lack data needed to reconstruct the target state. Verify chain completeness and test restoring in exact sequence.

### Exercise 14 — Recovering Related Data

An `order` row was deleted while `order_items` and `payments` remained. What must be checked when recovering?

**Answer:** Identify foreign keys, business rules, payment/shipping statuses, and related data. Recovery must restore consistent relationships and business state, not merely reinsert one row.

### Exercise 15 — Meaningful Drills

A team runs backup commands successfully every day but has never restored. Can recoverability be considered verified?

**Answer:** No. Restore into a clean environment, inspect data/applications, measure RPO/RTO, and save drill evidence.

## 17. Summary

Data recovery is an operational capability that must be engineered and verified before an incident happens.

1. **Backup, restore, and recovery are distinct steps.** An existing backup file does not prove the database can resume operation.
2. **RPO and RTO define acceptable data loss and downtime.** Backup schedules, log archiving, and restore procedures must satisfy both targets.
3. **Logical, physical, full, incremental, differential, and snapshot backups have distinct traits.** Choose based on data scope, size, restore time, and DBMS capabilities.
4. **Transaction logs like WAL enable PITR.** Both a baseline backup and a continuous log chain to the recovery target are required.
5. **Backups must be protected and stored in an independent failure domain.** Encryption, key management, retention, offsite, immutable/offline storage, and least privilege reduce the risk of losing copies.
6. **Restore tests are the strongest proof of recoverability.** Verify the DBMS, schemas, data, dependencies, and applications while measuring RPO/RTO.
7. **Replication/HA does not replace backups.** They support availability but also propagate erroneous operations.

A system truly has a recovery plan only when operators can fetch the copy, decrypt it, rebuild the database, verify the data, and bring the application back within committed targets. Treat restore tests and drills as a regular part of database operations, not something done only after an incident strikes.
