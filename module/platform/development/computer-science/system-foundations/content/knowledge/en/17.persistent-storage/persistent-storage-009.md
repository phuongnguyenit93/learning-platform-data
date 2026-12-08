# Snapshots, Backups, and Replicas Serve Different Purposes

A storage system must keep data safe across many failure types: accidental deletion, faulty software updates, hardware failure, application bugs, ransomware, or loss of an entire data center. Three frequently mentioned techniques are **snapshots**, **backups**, and **replicas**. All three create some form of copy or revertible state, yet they solve different problems.

A **snapshot** records data state at a point in time so it can be inspected or rolled back quickly. A **backup** creates a managed copy for restoring data after the primary copy is lost, corrupted, or compromised. A **replica** maintains another copy updated from the source to boost availability, support failover, or scale reads. Snapshots are not automatically backups; replicas do not automatically protect against accidental deletion or corrupted data.

This lesson belongs to the **Persistent Storage** chapter of the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module. It connects filesystems, storage, databases, replication, and disaster recovery to select the right mechanism for each goal. A resilient design usually combines all three while testing restorability rather than merely counting existing copies.

After this lesson, you will be able to:

- Distinguish snapshots, backups, and replicas by purpose, timing, and failure domain.
- Explain copy-on-write and redirect-on-write snapshots along with consistency limits.
- Distinguish crash-consistent, filesystem-consistent, and application-consistent snapshots.
- Describe full, incremental, and differential backups and point-in-time recovery.
- Distinguish synchronous replication and asynchronous replication.
- Explain replication lag, failover, split-brain, and quorum conceptually.
- Define RPO and RTO from business requirements.
- Design retention, immutable/offline/offsite backups, and the 3-2-1-1-0 rule.
- Plan data recovery and run periodic restore tests.
- Choose how to combine snapshots, backups, and replicas for a given system.

## 1. Three Techniques, Three Goals

Snapshots, backups, and replicas all produce a second data state, yet differ in the question they answer.

| Technique | Core Question | Typical Goal |
| --- | --- | --- |
| Snapshot | Can we revert to the state at an earlier moment? | Fast rollback, checkpointing, inspecting changes |
| Backup | Can we restore after the primary copy or primary environment is lost? | Recovery from deletion, corruption, ransomware, or disaster |
| Replica | Is there an up-to-date copy ready to keep serving if the source fails? | Availability, failover, read load distribution |

### 1.1. Snapshots Capture a Point in Time

A snapshot represents the state of a volume, filesystem, virtual machine, database, or dataset at a specific moment. It is usually created quickly by recording metadata and retaining only changed blocks rather than immediately copying the full dataset.

Snapshots are useful before OS upgrades, schema migrations, application deployments, or risky operations. If a change fails, reverting to the prior state is much faster than restoring from a large backup.

### 1.2. Backups Are Copies for Recovery

A backup is a copy created, retained, and managed under a recovery policy. A sound backup can be restored even if the source system, storage pool, or source administrative account is compromised.

Backups require schedules, retention policies, integrity verification, separate access controls, and tested restore procedures. Merely copying a file without knowing how to decrypt it, lacking a catalog, or missing a dependency is not a reliable backup strategy.

### 1.3. Replicas Keep Up-to-Date Data Copies

A replica receives changes from a source synchronously or asynchronously. It can serve reads, become primary during failover, or keep a system running when a node or zone fails.

Replicas typically receive both valid changes and unwanted ones. If a user drops a table by mistake, an app writes bad data, or ransomware encrypts files, those changes can propagate to replicas.

### 1.4. One Copy Can Serve Multiple Goals, Yet Must Be Proven

Snapshots can serve as sources for creating backups. Replicas can be backed up independently. A snapshot shipped to separate storage can contribute to a recovery plan. Still, a label or having an extra copy does not automatically prove it is independent, consistent, or restorable.

## 2. How Do Snapshots Work?

Snapshots capture data state at a logical point in time. Implementation depends on the storage array, filesystem, volume manager, hypervisor, or database.

### 2.1. Copy-on-Write

With **copy-on-write (COW)**, a snapshot preserves old block contents before overwriting them. After creating a snapshot, when the source modifies a block:

1. The system reads or preserves the block's old contents.
2. Writes the old version to snapshot storage space.
3. Updates the live block.
4. Snapshot metadata keeps pointing to the old contents from capture time.

```text
Before snapshot:
  Volume: [A] [B] [C] [D]

Create snapshot S1:
  S1 references state [A] [B] [C] [D]

Application later writes block B:
  Snapshot S1:    [A] [B-old] [C] [D]
  Live volume:    [A] [B-new] [C] [D]
```

COW can add write overhead the first time a block changes after a snapshot, since the old version must be preserved first. Performance depends on metadata design, block size, snapshot count, and data churn rate.

### 2.2. Redirect-on-Write

With **redirect-on-write (ROW)**, the system does not overwrite the old block. Changes are written to a new block, and live metadata is updated to point to the new location while the snapshot still points to the old block.

```text
Initial state:
  Live metadata -> [A] [B] [C] [D]
  Snapshot S1   -> [A] [B] [C] [D]

Write new block B:
  Live metadata -> [A] [B-new] [C] [D]
  Snapshot S1   -> [A] [B-old] [C] [D]
```

ROW avoids copying the old block before writing, though it can create fragmentation or require more complex metadata. COW and ROW are two major families; concrete implementations may combine multiple mechanisms.

### 2.3. Snapshots Are Usually Not Fully Independent Copies

Many snapshots store only metadata and changed blocks inside the same storage pool or system as the source. If the device, pool, or admin account is lost, both the volume and its snapshots can be lost together.

Snapshots depend on:

- The storage pool or filesystem holding the blocks.
- Metadata and preceding snapshot chains.
- The snapshot control plane.
- Format readability and encryption keys.
- Administrative account permissions.

Therefore, local snapshots excel at rapid rollback but do not replace independent backups in a separate failure domain.

### 2.4. Snapshot Chains and Retention

Some systems store snapshots in chains or parent-child relationships. Deleting an old snapshot may force the system to merge blocks, update metadata, or retain data referenced by newer snapshots.

Never manually delete underlying files or backing blocks. Use the storage management interface and understand the impact of deleting, merging, or consolidating snapshots.

The longer snapshots are retained, the larger the delta of changed blocks can grow. Under high-churn workloads, long-lived snapshots can consume substantial capacity and add management overhead.

## 3. Snapshot Consistency

A snapshot at a physical instant is not automatically valid at the application layer. Identify at what level the snapshot was taken and how applications were prepared.

### 3.1. Crash-Consistent

A **crash-consistent snapshot** resembles the state left behind if a machine lost power abruptly at capture time. Blocks reflect roughly the same moment, yet applications may not have finished transactions or flushed all related data.

Filesystems or databases may require journal/WAL recovery on startup. That brings structures to a consistent state under their own rules, but does not guarantee the snapshot aligns with an application-chosen transaction boundary.

### 3.2. Filesystem-Consistent

A filesystem-consistent snapshot coordinates with the filesystem so data and metadata can be cleanly mounted or recovered under filesystem mechanisms. The filesystem may briefly be frozen/quiesced to create a consistent capture point.

Filesystem-consistent does not mean every application writing to the filesystem finished its transactions. Databases or custom apps may still require hooks or checkpoints.

### 3.3. Application-Consistent

An **application-consistent snapshot** is created after applications coordinate to reach a consistent point. Examples:

- Databases flush/checkpoint or invoke backup APIs.
- Applications briefly pause writes.
- Filesystems freeze after applications finish flushing.
- Related volumes are snapshotted atomically as a group where supported by the platform.

For databases, volume-level snapshots may still need WAL or transaction logs for clean recovery. Follow the database's documented backup/snapshot workflow rather than assuming snapshotting disks alone suffices.

### 3.4. Multi-Volume Snapshots

An application may store data files, logs, and metadata across multiple volumes. If individual volumes are snapshotted at different instants, the snapshot set may not match a single logical point in time.

Use platform-supported group snapshots or application quiescing, and verify how to restore the entire volume set together.

## 4. Backups: Copies for Recovery

Backups exist to restore data after source data is deleted, miswritten, corrupted, or becomes unreachable. Backups must be managed as independent assets.

### 4.1. Full Backups

A **full backup** copies the entire selected data scope at run time. Restores are usually simpler because multiple incremental layers do not need stitching together.

In exchange, full backups consume time, bandwidth, and storage. Many systems take periodic full backups interspersed with incremental or differential backups.

### 4.2. Incremental Backups

An **incremental backup** stores changes since the previous backup—either the last full or last incremental, depending on the tool.

Advantages:

- Each run is typically smaller than a full backup.
- Reduces data transferred and stored for frequent schedules.

Drawbacks:

- Restores may require the full backup plus every incremental in the chain.
- A single missing or corrupted link can render later restore points unusable.
- Requires careful catalog and chain-order management.

### 4.3. Differential Backups

A **differential backup** stores all changes since the most recent full backup. Each subsequent differential grows until the next full backup.

Restores typically need only the full backup and the chosen differential, yielding fewer chain dependencies than consecutive incrementals. Conversely, differential sizes grow over the cycle.

### 4.4. Comparing Backup Types

| Type | Data Stored | Components Needed on Restore | Trade-Off |
| --- | --- | --- | --- |
| Full | Entire scope | One full set | Simpler restore, resource-intensive to create |
| Incremental | Changes since previous backup | Full + required incremental chain | Efficient backups, more complex restores |
| Differential | Changes since last full | Full + chosen differential | Fewer restore links, growing differentials |

Naming and change-tracking mechanics differ across products. Read tool documentation and test actual restore chains.

### 4.5. Logical vs. Physical Backups

For databases:

- **Logical backups** export schemas and data as logical objects or statements. They offer flexibility across versions or platforms, though large restores can be slow.
- **Physical backups** copy data files or blocks in the database engine's native format. They usually restore large systems faster, yet depend on engine versions, layouts, and procedures.

Some DBMSs support online backups and point-in-time recovery by combining full/base backups with transaction logs or WAL. Use native database tools to ensure consistency.

## 5. Point-in-Time Recovery

**Point-in-time recovery (PITR)** restores a system to a specific moment rather than only to the timestamp of the latest full backup.

### 5.1. How It Works Conceptually

A database PITR workflow typically combines:

1. A valid base/full backup.
2. Transaction logs or WAL generated after the base backup.
3. Restoring the base backup.
4. Replaying logs up to the target timestamp.
5. Opening the database at the chosen state and verifying data.

```mermaid
flowchart LR
    A["Full/base backup"] --> B["WAL / transaction logs"]
    B --> C["Restore base"]
    C --> D["Replay logs to time T"]
    D --> E["Database at T"]
```

PITR shines when an erroneous delete or update occurs at 14:35 and data must be recovered right before that event. Continuous, complete logs must be retained from the base backup through the target time.

### 5.2. Choosing the Recovery Point

Restoring an entire database to before an error can discard valid transactions that occurred afterward. In some cases, teams restore into a separate environment, extract affected records, and merge them back into production under business procedures.

Avoid replaying logs past the faulty transaction if the goal is to exclude that change. Identify exact timestamps and transaction boundaries.

### 5.3. PITR Does Not Replace Backups

Logs alone cannot recover if the base backup is corrupted or missing. Verify base backups, log chains, catalogs, keys, and tool versions together.

## 6. Replicas and Replication

**Replication** transmits changes from a source to one or more copies. Replicas may live on the same host, same rack, different zones, or different regions; placement dictates which failures they survive.

### 6.1. Purpose of Replicas

- Maintain service availability when the primary node fails.
- Increase availability via failover.
- Offload read queries to read replicas.
- Bring data geographically closer to users.
- Support maintenance or upgrades with reduced downtime.

Replicas are built to stay current with source data, so they generally do not keep independent history long enough to undo an old mistake.

### 6.2. Synchronous Replication

With **synchronous replication**, a write is acknowledged only after synchronization conditions are met on the replica or quorum as designed.

Advantages:

- Can reduce data loss when the primary fails abruptly.
- Can guarantee acknowledged writes exist on the required number of copies per system semantics.

Trade-offs:

- Adds network latency and acknowledgment wait time.
- If replicas or links are unavailable, writes may stall or availability may drop.
- Must define precisely where and on how many copies ack means data is durable.

Synchronous replication does not automatically guarantee zero data loss in every failure. Outcomes depend on quorum, failure domains, per-node durability, and split-brain handling.

### 6.3. Asynchronous Replication

With **asynchronous replication**, the primary can acknowledge writes before replicas receive or durably store those changes.

Advantages:

- Lowers write latency compared to waiting on remote replicas.
- Allows writes to proceed when replicas or links are temporarily slow.

Trade-offs:

- Replicas can fall behind (*replication lag*).
- If the primary is lost before logs ship, recent writes can be lost on replica promotion.
- Reads from replicas may return older data than the primary.

### 6.4. Comparison

| Characteristic | Synchronous | Asynchronous |
| --- | --- | --- |
| Write acknowledgment | Waits for replica/quorum condition | Can ack before replica catches up |
| Write latency | Typically higher | Typically lower |
| Risk of losing latest writes on primary failure | Can be lower per configured semantics | Can be higher due to replication lag |
| Availability on link/replica failure | Can be impacted | Primary can usually keep accepting writes |
| Read replicas | Closer to primary, yet system-dependent | Can serve stale reads due to lag |

### 6.5. Replication Lag

Replication lag is the delay between a change occurring at the source and the replica applying or exposing it. Lag can grow from network issues, write bursts, apply throughput limits, locks, or overloaded replicas.

If an application reads immediately after writing from an asynchronous replica, it may miss its own recent write. Applications need read-your-writes policies, sticky sessions, primary reads, or waiting for replica catch-up depending on consistency needs.

## 7. Failover, Quorum, and Split-Brain

Replicas aid availability during outages, yet failover must prevent two nodes from simultaneously acting as writable primaries.

### 7.1. Failover

**Failover** shifts the serving role from the primary node to a standby node when trigger conditions are met. It can be:

- Manual failover initiated by an operator.
- Automatic failover triggered when monitoring detects the primary is unavailable.

Failover requires checking whether the replica has sufficient data, how far logs applied, whether it can accept traffic, and whether it has enough capacity.

### 7.2. Failback

**Failback** returns the system to its original topology or node once the outage is resolved. This requires resynchronizing data in reverse, clarifying which node is the source of truth, and executing a controlled role switch.

Never simply restart an old primary and let it accept writes immediately; it may be stale relative to the new primary.

### 7.3. Quorum

In a multi-node cluster, **quorum** is the minimum number of votes needed to make a decision or confirm state under a protocol. Quorum prevents a minority partition from electing itself leader during network splits.

For example, a 3-node cluster might require 2 votes to elect a leader. If a network split creates groups of 2 and 1, the 2-node group holds quorum; the isolated node cannot legitimately elect a second leader under that rule.

Quorum is meaningful only within a properly designed protocol; having three copies does not automatically guarantee safety.

### 7.4. Split-Brain

**Split-brain** occurs when two nodes or groups both believe they are primary and accept independent writes. Once connectivity returns, data conflicts and is hard to reconcile.

Preventive measures include:

- Quorum/consensus to elect a single leader.
- Fencing or STONITH to stop old nodes from writing.
- Leases/epochs/terms to distinguish old and new leadership.
- Failover procedures that verify state and enforce fencing.

Fencing is vital in shared-storage systems: promote a new primary only after ensuring the old node can no longer write to shared storage.

## 8. Why Replicas Do Not Replace Backups

Replication prioritizes keeping copies close to current state. That helps failover, yet creates risk when bad changes propagate to copies.

### 8.1. Accidental Deletions Replicate

If an administrator drops a table on the primary, the drop can replicate almost instantly. Failing over to the replica still leaves the table deleted.

### 8.2. Logical Corruption Replicates

A bug writing corrupted values or a migration altering rows en masse replicates across all replicas. Replicas remain infrastructure-healthy while holding wrong data.

### 8.3. Ransomware and Compromised Credentials

If an attacker gains write/delete access on the source and replicas share the same permission domain, encryption or deletion can spread to replicas. Replicas under the same admin account or network zone may fail to stop credential compromise.

### 8.4. Failure Comparison Table

| Incident | Latest Snapshot | Independent Backup | Live Replica |
| --- | --- | --- | --- |
| Bad deployment needing fast rollback | Usually helpful | Can restore, though slower | Does not necessarily help |
| Accidental deletion discovered days later | Helpful if pre-delete snapshot still exists | Helpful if retention holds a clean copy | Usually already replicated the deletion |
| Total source storage failure | May be lost with source | Helpful if in another failure domain | Helpful if replica is independent and promotable |
| Ransomware with access to source and replica | May be deleted/encrypted with source | Can protect if immutable/offline with separate credentials | Risks receiving encrypted data |
| Sudden primary outage | Cannot automatically serve instead of primary | Used for restore | Supports failover |

## 9. Failure Domains and Copy Placement

A copy protects only against failures from which it is independent of the source.

### 9.1. Failure Domains

A failure domain is the blast radius within which a single fault can affect multiple components at once. Examples:

- A single drive.
- A storage array or pool.
- A host or rack.
- An availability zone.
- A region or data center.
- A cloud account or administrative boundary.
- A credential set or identity provider.

Snapshots on the same storage array protect against application bugs, not array loss. Replicas in the same zone survive single-node loss, not zone-wide outages.

### 9.2. Offsite

Offsite backups sit in a different physical site or infrastructure region to reduce shared-loss risk. However, a different region sharing the same account and admin credentials can still be wiped during a security breach.

### 9.3. Offline and Immutable

- **Offline backup:** a copy disconnected from or inaccessible routinely from the source system.
- **Immutable backup:** a copy locked against modification or deletion for a configured retention period.

Immutability does not mean data can never be lost in any scenario. Protect permissions to alter retention, admin accounts, encryption keys, and post-expiration deletion workflows.

### 9.4. 3-2-1-1-0

A widely used guideline:

- 3 copies of data: primary plus at least two copies.
- 2 different media types or storage systems.
- 1 copy offsite.
- 1 copy offline or immutable.
- 0 undetected backup errors via verification and restore tests.

This is a design guideline, not an absolute guarantee. Adapt it to data criticality, budget, compliance, and recovery requirements.

## 10. RPO and RTO

Backups and replicas must be judged against recovery objectives, not merely capacity or copy counts.

### 10.1. RPO — Recovery Point Objective

**RPO** is the maximum data loss an organization accepts, usually expressed as the time between an outage and the most recent recoverable data point.

For example, a 15-minute RPO means the plan must allow recovering data with at most 15 minutes of data loss under defined scenarios.

RPO drives:

- Backup frequency.
- Replication frequency or mode.
- Transaction log archiving frequency.
- Continuous log retention capability.
- How replication lag is monitored.

### 10.2. RTO — Recovery Time Objective

**RTO** is the target maximum time to restore a service or business process after an outage.

RTO covers multiple steps: detection, decision-making, provisioning, restore or failover, validation, traffic cutover, and confirming application functionality.

Replicas can shorten RTO when automated failover is tested. Restoring large backups can take substantial time to transfer, decompress, replay logs, and validate.

### 10.3. Example Requirements

| System | Assumed RPO | Assumed RTO | Design Direction |
| --- | ---: | ---: | --- |
| Regenerable cache | 1 hour | 2 hours | On-demand snapshots, rebuild from source |
| Internal file shares | 4 hours | 8 hours | Periodic backups, offsite copy |
| Orders database | 5 minutes | 30 minutes | Backups + logs/PITR + replica |
| Payment transactions | Near 0 per defined requirement | Minutes | Suitable replication/quorum + independent backups + reconciliation workflow |

Values are illustrative. RPO/RTO must be agreed with business owners and validated through drills.

### 10.4. RPO/RTO Alone Do Not Prove Correctness

Restoring in 5 minutes only to bring back corrupted data is not a successful recovery. Recovery criteria must include integrity, consistency, access controls, and business continuity.

## 11. Backup Policies and Retention

A backup is only useful if it still exists when needed and remains accessible.

### 11.1. Backup Schedules

Choose schedules based on data churn and RPO:

- Daily/weekly full backups depending on size and operational window.
- Incremental or differential backups at shorter intervals.
- Continuous or frequent transaction log/WAL archiving for PITR.
- Short-term snapshots before major changes for fast rollback.

Avoid habitual schedules that fail to meet RPO. Fast-changing data may need continuous log shipping rather than nightly full backups alone.

### 11.2. Retention

Retention defines how long each copy tier is kept:

- Hourly/daily snapshots for near-term rollback.
- Daily/weekly backups for recovering recent incidents.
- Monthly/quarterly backups for audits or long-term needs.
- Archive copies for legal or business retention periods.

Too short a retention window leaves no clean copy when defects are discovered late. Too long a window raises cost and widens the sensitive data footprint requiring protection.

### 11.3. GFS Retention

A common scheme is Grandfather-Father-Son (GFS):

- Son: daily backups.
- Father: weekly backups.
- Grandfather: monthly or yearly backups.

GFS retains multiple time granularities. Define schedules, expirations, which copies are immutable, and cost controls.

### 11.4. Encryption and Key Management

Backups often hold sensitive data. Encrypt in transit and at rest, restrict read/write permissions, audit access, and manage keys independently from backup storage.

If you have an encrypted backup yet lose the key, data cannot be recovered. If an attacker compromises both the source and backup keys, copies can be deleted or re-encrypted. Isolate keys, credentials, and retention policies in separate failure domains.

## 12. Restore Procedures and Testing

Untested backups only prove a write job ran; they do not prove the system can recover.

### 12.1. Integrity Verification

Checks may include:

- Checksums or hashes of files/segments.
- Backup catalogs and metadata.
- Decryption capability.
- Completeness of full/incremental/differential chains.
- Continuous WAL/transaction logs.
- Database engine and restore tool compatibility.

Checksums detect storage-level corruption yet do not prove database logic is valid or applications can run on the data.

### 12.2. Restore Tests

Restore into an isolated environment:

1. Select a specific recovery point.
2. Retrieve all required backups, logs, catalogs, and keys.
3. Restore onto target storage/hosts.
4. Replay logs if needed.
5. Verify filesystem/database consistency.
6. Run sample queries or business checks.
7. Measure restore duration and note gaps versus RTO.

### 12.3. Recovery Drills

A recovery drill simulates a realistic outage: volume loss, accidental deletion, database corruption, or zone loss. Drills require defined roles, checklists, access rights, action sequences, and exit criteria.

### 12.4. Selective and Full-System Restore Tests

- File-level restores test recovering individual files or directories.
- Database object restores test recovering tables/schemas or records per supported procedures.
- Full-system restores test rebuilding entire services along with dependencies.

A successful single-file restore does not guarantee a distributed system recovers cleanly. Test proportionally to system criticality.

## 13. Design Example: Orders Database

Suppose an order service has a primary database, a read replica, and targets of 5-minute RPO and 30-minute RTO. Operations also needs fast rollback before schema migrations.

### 13.1. Snapshots for Rollback

Before migrations, take an application-consistent snapshot using database/storage-supported procedures. Snapshots allow rolling back rapidly if a migration fails right after deployment.

These snapshots are kept short-term and are never treated as sole protection against storage loss or ransomware.

### 13.2. Backups for Data Recovery

- Periodic full/physical backups.
- Incremental or differential backups per policy.
- WAL/transaction logs archived frequently enough to meet RPO.
- Backup copies replicated to another failure domain with immutable retention.
- Catalogs, keys, and restore runbooks protected separately.

If recovery before a bad transaction is required, combine base backups and logs for PITR to the target instant.

### 13.3. Replicas for Availability

Read replicas offload read queries. A standby can serve failover under the chosen synchronous or asynchronous mode.

Operations monitors replication lag, log apply state, quorum, and promotion readiness. When the primary fails, failover selects a suitable node and fences the old primary from writing.

### 13.4. Three Complementary Mechanisms

```mermaid
flowchart TD
    P["Primary database"] --> S["Pre-change snapshot"]
    P --> B["Backup + WAL archive"]
    P --> R["Standby / read replica"]
    S --> RS["Fast rollback"]
    B --> RB["Restore / PITR after data loss or corruption"]
    R --> RF["Failover / read scaling"]
```

Verify each branch independently: are snapshots consistent, are backups restorable, and can replicas promote without split-brain?

## 14. Choosing Techniques by Scenario

| Scenario | Preferred Mechanism | Reason |
| --- | --- | --- |
| Need to revert before installing an update | Snapshot | Provides rapid rollback point |
| User deleted files discovered days later | Backup with suitable retention | Provides independent history |
| Database node fails and service must stay up | Replica + failover | Maintains up-to-date copy for role switch |
| Ransomware compromises source system | Immutable/offline backups, separate credentials | Prevents attackers altering/deleting all copies |
| Need database recovery right before a bad transaction | Backup + WAL/PITR | Selects exact recovery point |
| Need low-latency reads across regions | Read replica | Distributes read queries |
| Entire availability zone lost | Cross-zone/region replica/DR and independent backups | Separates failure domains |

### 14.1. Decision Questions

Before choosing, ask:

1. Do we need fast change rollback or recovery after data loss?
2. Which failures must we survive: process, host, storage, zone, region, or credential compromise?
3. What are our RPO and RTO?
4. Does data require application consistency?
5. Are copies independent from the source across storage, network, identity, and delete rights?
6. Can we restore or promote within target times?
7. Who can create, delete, and alter retention policies?

## 15. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "A snapshot is a backup." | Snapshots usually depend on source storage/metadata; backups require independent copies and recovery workflows. |
| "Replicas protect against accidental deletion." | Accidental deletions can propagate via replication to replicas. |
| "Three copies are enough for safety." | Must consider failure domains, access rights, consistency, retention, and restorability. |
| "Snapshots are always application-consistent." | They may only be crash-consistent; databases may need checkpoints, WAL, or quiescing. |
| "Synchronous replication never loses data." | Depends on quorum, durability, failure domains, and write-ack semantics. |
| "Asynchronous replicas can always promote immediately." | Lag may drop unshipped writes; evaluate the recovery point. |
| "A successful backup job means it can restore." | Must check chains, keys, catalogs, and run actual restore tests. |
| "Incremental backups only need the latest file." | Usually require the full/base backup plus the dependent incremental chain. |
| "Immutable backups need no account protection." | Credentials and retention-change permissions still need separation and control. |
| "Failover and backups solve the same problem." | Failover prioritizes availability; backups recover data after loss/corruption or bad changes. |
| "RPO is service recovery time." | RPO bounds acceptable data loss; RTO is target service recovery time. |
| "Restoring one file proves DR works." | Rehearse full systems and critical dependencies per scenarios. |

## 16. Self-Check Questions

**Question 1.** How do snapshots, backups, and replicas differ in purpose?

**Answer:** Snapshots capture state for fast rollback; backups provide independent recovery copies; replicas maintain up-to-date copies for availability, failover, or read scaling.

**Question 2.** Why are snapshots on the same storage array not enough to replace backups?

**Answer:** Array failure or admin-credential compromise can destroy both volumes and snapshots; snapshots are not inherently independent across failure domains.

**Question 3.** How does copy-on-write preserve old blocks?

**Answer:** Before overwriting a block after a snapshot, the system saves the old contents into snapshot space and only then updates the live block.

**Question 4.** Distinguish crash-consistent and application-consistent snapshots.

**Answer:** Crash-consistent resembles state after sudden power loss; application-consistent coordinates with applications to capture a cleaner logical boundary.

**Question 5.** How do incremental and differential backups differ?

**Answer:** Incremental saves changes since the previous backup; differential saves changes since the last full backup.

**Question 6.** How do synchronous and asynchronous replication differ on write acknowledgment?

**Answer:** Synchronous waits for replica/quorum conditions; asynchronous can ack before replicas apply changes, introducing replication lag.

**Question 7.** Why do replicas not protect well against ransomware or accidental deletion?

**Answer:** Because bad changes can replicate to replicas; versioned, immutable/offline backups with separate credentials are required.

**Question 8.** What are RPO and RTO?

**Answer:** RPO bounds acceptable data loss; RTO is the target time to restore a service or process.

**Question 9.** How does quorum curb split-brain?

**Answer:** Quorum requires enough votes to validate decisions or leaders, preventing a minority group of nodes from claiming independent write authority.

**Question 10.** What proves a backup is usable when an incident hits?

**Answer:** Accessible catalogs and keys, verified data, successful full restore in a test environment, consistency checks, and meeting RPO/RTO targets.

## Takeaways

Snapshots, backups, and replicas serve three distinct purposes. Snapshots create state checkpoints for fast rollback, yet may depend on source storage and require suitable consistency. Backups are copies managed under retention policies, isolated across failure domains, and backed by tested restore procedures. Replicas keep up-to-date data for failover or read scaling, yet can replicate accidental deletions and corrupted data.

Design around failure domains, consistency, RPO, and RTO. Combine short-term snapshots, independent backups with offline/immutable protection, and replicas matched to availability needs. Protect catalogs, keys, and credentials; monitor replication lag; use quorum/fencing to prevent split-brain; and run periodic restore tests and recovery drills. A system is truly resilient only when copies can restore valid data within committed timelines.
