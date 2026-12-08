# Distinguishing Snapshot, Replication, and Independent Backup on Alibaba Cloud

## 1. Lesson Objectives and Operational Scenario

In the **CLOUD_PROVIDERS_ALIBABA** module, learners design and operate applications on Alibaba Cloud—from accounts, RAM, VPC, ECS, OSS, and databases to containers, serverless, events, monitoring, scalability, and cost control. This lesson belongs to the **Backup and Recovery** chapter and focuses on three techniques often used interchangeably when protecting data:

- **Snapshot**: captures the state of data at a single point in time.
- **Replication**: maintains one or more copies by synchronizing changes.
- **Independent backup**: creates recovery points whose history, management permissions, and storage lifecycle are designed separately from the production source, sufficiently isolated to survive defined failures.

After this lesson, learners will be able to:

1. Distinguish the goals, mechanisms, RPO/RTO, weaknesses, and costs of snapshots, replication, and independent backups.
2. Recognize the differences among **ECS disk snapshots**, **ECS asynchronous replication**, **OSS cross-region replication (CRR)**, **RDS data/log backups**, and **Cloud Backup**.
3. Explain why a **live synchronized replica** does not automatically recover data from before deletion, miswrites, or ransomware encryption.
4. Evaluate the **actual independence** of recovery data: delete permissions, KMS keys, account/region boundaries, backup vaults, retention policies, replication lag, and restore capability.
5. Select protection strategies based on **Recovery Point Objective (RPO)**, **Recovery Time Objective (RTO)**, incident types, and budget.
6. Design a plan combining backup policies, replication/DR, recovery testing, monitoring, and runbooks without relying on the assumption that "having a copy means being safe."

**Running scenario:** A retail system runs a Java Spring Boot `order-service` on ECS or ACK, stores orders in **ApsaraDB RDS MySQL**, invoices/product images in **Object Storage Service (OSS)**, and temporary processing files on an **ESSD cloud disk**. The organization faces three distinct incidents:

- 10:05: an employee accidentally deletes `invoice-123.pdf` from OSS.
- 10:07: an application bug overwrites a batch of order records.
- 10:09: a region becomes unavailable and services must fail over to another region.

A single mechanism rarely solves all three simultaneously. Selection must begin with **how failures propagate**, not with a product name.

## 2. Precise Definitions of the Three Mechanisms

### 2.1. Snapshot: State Image at Time T

A snapshot captures a **recovery point** of a resource at a specific moment. For ECS, snapshots are typically at the **block storage** level: they reflect blocks written to the cloud disk at snapshot creation time. The first snapshot can be a full baseline while subsequent snapshots use an incremental mechanism; each snapshot still represents a restorable state at that time.

```text
Timeline of an ECS disk
08:00 ---------- 09:00 ---------- 10:00 ---------- 11:00
    S1              S2              S3
                                     ^
                       restore to data state at 10:00
```

**Strengths:** creates recovery points relatively quickly; useful before patching, config changes, disk rollbacks, or creating test disks/instances. **Limitations:** snapshots do not automatically guarantee application-consistent data, do not protect against a full region outage if stored only in the source region, and do not replace copies with independent lifecycles and permissions.

**Crash-consistent** means data still buffered in RAM and not flushed to disk is excluded from the snapshot, similar to an abrupt power loss. For databases, **application-consistent snapshots** may be applied by pausing writes, flushing, coordinating application quiescing, or using platform-supported consistency features. A block-accurate snapshot may still contain a database requiring WAL/binlog/redo log recovery.

### 2.2. Replication: Synchronizing State or Changes

Replication maintains a copy in another location, typically a different zone/region or secondary system. Two general approaches exist:

- **Synchronous replication:** a write is considered complete only after synchronously committed members acknowledge it; minimizes data gap at the cost of latency and distance/availability constraints.
- **Asynchronous replication:** the source acknowledges writes first and transfers changes to the replica afterward; **replication lag** creates a window of unsynchronized data.

The Alibaba Cloud examples discussed in this lesson—**ECS disk asynchronous replication** and **OSS CRR**—are **asynchronous** mechanisms. Do not apply one product's RPO/RTO guarantees to another product.

```mermaid
sequenceDiagram
  participant App as order-service
  participant Primary as Primary DB / disk / bucket
  participant Replica as Secondary site
  App->>Primary: Write new state
  Primary-->>App: Acknowledge per source mechanism
  Primary-->>Replica: Sync changes (may lag)
  Note over Primary,Replica: If errors/deletes are replicated, the replica can also become corrupted
```

**Strengths:** copies are more ready for DR/failover, reducing time spent transferring/restoring large datasets in a regional disaster. **Limitations:** bad edits or accidental deletes can propagate to the destination; does not inherently provide multi-point history, long-term retention, or ransomware resistance.

### 2.3. Independent Backup: Recovery Points with Isolated Risk

In this lesson, **independent backup** is an **architectural objective**, not the name of a single Alibaba Cloud feature. "Independence" should be evaluated across at least four dimensions:

1. **Point-in-time recovery:** recovery points exist from before logical corruption, accidental deletion, or ransomware encryption—not only the latest copy.
2. **Lifecycle:** retention, deletion policies, immutable/WORM, or backup locks cannot be arbitrarily wiped by a routine production cleanup job.
3. **Permission boundary:** principals managing apps/DB/OSS do not automatically have permissions to alter/delete all backups; separate roles, approvals, and audits are used.
4. **Failure domain:** data is protected across the zone/region/account boundaries required by the business; backups must also have accessible keys and decrypt permissions to restore.

**Independence is a spectrum, not an on/off toggle.** For instance, Cloud Backup **ECS Instance Backup** manages instance-level recovery policies but **uses ECS snapshots underneath**; it should not be described as a physical backup completely decoupled from the snapshot service. Conversely, **ECS File Backup** and **OSS Backup** can store backup points in a backup vault with separate retention/lifecycle, yet still require checking permissions, region, keys, supported data types, and restore capability. To achieve independence against **compromise of the entire account**, a vault in the same account is insufficient if the same root principal can delete or disable all components.

### 2.4. Overview Comparison Table

| Criterion | Snapshot | Replication | Independent Backup |
| --- | --- | --- | --- |
| Primary goal | Return resource state to time T | Maintain a copy for continuity/DR | Keep multiple recovery points against deletion, corruption, attack |
| Mechanism | Periodic state capture | Continuous/periodic change transfer | Policy-driven backups storing history and retention |
| RPO usually depends on | Snapshot schedule and last successful capture | Replication lag, product commitments | Backup/log backup schedule and last recovery point |
| RTO usually depends on | Disk creation/restore speed and service startup | Failover, traffic cutover, data validation | Locating recovery point, downloading/restoring, log replay, app validation |
| Recovering an old logic error | Yes, if an older snapshot remains | **Uncertain**; error may have been replicated | Yes, if a pre-incident recovery point exists |
| Region outage protection | Not automatic if snapshot stays in source region | Yes, if secondary is in another region and failover tested | Yes, if backups/keys/restore sit in another failure domain |
| Deletion resistance if account compromised | Limited if under same delete permissions | Limited if deletes replicate or both ends share access | Stronger with proper privilege separation and immutability |
| Long-term backup history | Per snapshot retention | Usually not the goal | Core capability |
| Primary costs | Snapshot storage, cross-region copy | Target disks/buckets, transfer, replication service | Backup policy/vault/storage/restore/egress |
| Alibaba Cloud examples | ECS snapshots, RDS snapshot backups | ECS async disk replication, OSS CRR, DB read replicas | Cloud Backup file/OSS backup, backup vaults, RDS data+log backups with separate retention |

This table describes **functional characteristics** and does not guarantee identical SLAs, replication modes, encryption scopes, or pricing across products.

## 3. RPO and RTO as the Two Decision Axes

**RPO (Recovery Point Objective)** is the tolerable data loss measured in time; it asks: *upon recovery, how recent must the data be?*

**RTO (Recovery Time Objective)** is the maximum acceptable time to restore service; it asks: *how soon must the service be back online?*

```text
Data restored up to          10:00
Incident occurs              10:17
Service resumes operations   10:49

Actual time-based data loss  ≈ 17 minutes
Actual service recovery time ≈ 32 minutes

Target RPO and target RTO are agreed thresholds that must be measured and tested.
```

These calculations are **illustrative**, not Alibaba Cloud commitments. In practice:

- Snapshots every 60 minutes can lose nearly an hour of data if an incident occurs right before the next snapshot; job duration and failures can widen the gap further.
- Async replication may have low lag normally, but network congestion/disruptions increase lag; you must measure the age of the last replicated point.
- RDS MySQL with **data backup + log backup/PITR** can restore to a specific timestamp within retention if the log chain is intact and the feature is supported; restore duration still depends on DB size, region, and configuration.
- Backups can achieve a good RPO yet poor RTO if restoring 5 TB of data and rebuilding indexes/infra takes hours.
- Replication offers low RTO after failover but cannot recover a data version prior to a propagated `DELETE` statement.

### 3.1. Choose by Business Need, Not Technology Name

| Data / Workload | Example Target RPO | Example Target RTO | Design Direction |
| --- | --- | --- | --- |
| Orders and payments | Very low, per business SLA | Tens of minutes to a few hours depending on target | Appropriate RDS HA/DR **and** backups + logs/PITR |
| OSS invoices | Depends on billing cycle and legal requirements | Per invoice-download SLO | OSS versioning/CRR **and** backup history/retention |
| Regenerable temporary files | Loss acceptable | Recover via reprocessing | Long-term backup may be unnecessary |
| App config / IaC | Per commit | Automatically redeployable | Protected Git, separate backups for secrets and state |
| ECS host boot disk | Per config change | Often needs quick restart | Golden images, snapshots, and recovery plan |
| Audit/compliance history | Zero loss of mandatory events | Recovery may be slower | Immutable retention, separate permissions, integrity checks |

Values in the table are **qualitative guidance** and must not be treated as default requirements. Businesses must define RPO/RTO per business flow, including consistency across DB, OSS, and event queues.

## 4. What Happens in Each Incident Type?

| Incident | Snapshot | Replica / CRR | Backup with Independent History |
| --- | --- | --- | --- |
| ECS disk logical corruption before patch | Pre-patch snapshot can roll back disk | Bad changes may propagate to secondary | Select pre-patch recovery point |
| Single OSS object deleted | ECS snapshot mechanism does not apply | If replication copies deletes, target deletes too | Restore pre-deletion version/backup |
| OSS object overwritten with ciphertext | No corresponding OSS snapshot | New ciphertext may propagate to destination | Choose pre-encryption version/clean backup |
| RDS database `DROP TABLE` | Pre-error snapshot/data backup can help | Replicas usually receive destructive DDL | Restore backup + logs to pre-incident point |
| Full Availability Zone loss | Snapshots remain available per service traits; compute must be rebuilt | Secondary in another zone can fail over | Restore in another zone once infra is ready |
| Full region loss | Snapshots in source region alone are insufficient | Cross-region replica can serve on failover | Cross-region backup + IAM/KMS + DR runbook |
| Cloud credentials compromised | Snapshots under same permissions may be deleted | Replicas under same principal may be deleted/altered | Reduce blast radius with separate accounts/roles/immutability |
| CMK disabled/deleted | Encrypted disks/snapshots may become unreadable | Encrypted replicas also require valid keys | Encrypted backups also require recoverable keys |

**Design takeaway:** to withstand both **regional disasters** and **logical corruption/ransomware**, you usually need **replication for availability** combined with **backups having independent recovery points, permissions, and retention**. Pre-release snapshots remain useful for rapid rollbacks, but cannot replace the other layers.

## 5. ECS Snapshots: A Fast Option for Disks and OS Changes

### 5.1. Mechanism and Scope

Alibaba Cloud **ECS Snapshots** create point-in-time captures for system disks or data disks. You can create **manual snapshots**, **automatic snapshot policies**, multi-disk consistency snapshot groups, and copy snapshots to another region.

ECS documentation updated **2026-10-29** notes that single-disk snapshots are **crash-consistent** by default: they include only data already written to disk and **exclude data remaining in memory**. If a database/filesystem requires application-layer consistency, use application-consistent snapshots or coordinate quiesce/flush as supported.

#### Example Before Updating Spring Boot

1. Confirm ECS instance, disk ID, region, environment, files/configs to preserve, and change window.
2. Check where the application writes: system disk, data disk, local disk, mounted NAS, or OSS.
3. For actively written data, coordinate flush/quiesce or snapshot consistency groups per supported capabilities.
4. In **ECS Console → Snapshots**, create snapshots for the relevant disks, recording snapshot IDs and completion timestamps.
5. Verify `Available` status before starting risky updates.
6. When rolling back, consider creating a **new disk from the snapshot** to validate first, or use direct rollback with planned downtime/backup for newer writes.

```mermaid
flowchart LR
  Disk["ECS system/data disk"] --> S0["Snapshot S0 before change"]
  Disk --> Patch["Patch / Deploy"]
  Patch -->|"Success"| Keep["Continue, keep S0 per retention"]
  Patch -->|"Failure"| Verify["Create test disk from S0 + verify"]
  Verify --> Recovery["Replace disk / controlled rollback"]
```

**Note:** disk snapshots do not capture data in RDS/OSS; taking an ECS snapshot before a release does not mean transactional DB data was captured at that exact moment. For multiple disks belonging to one application, use an appropriate snapshot-consistent group rather than capturing individual disks asynchronously.

### 5.2. Incremental Snapshots and History

ECS snapshots use incremental storage to optimize capacity and time. However, **deleting a snapshot requires understanding service-managed data dependencies**; do not infer from "incremental" that newer snapshots become unusable simply because an older snapshot is deleted. The snapshot service manages block relationships internally; users must follow retention policies and avoid deleting compliance-designated points.

Practices:

- Use **automatic snapshot policies** aligned with disk RPO rather than relying on operators remembering to click buttons.
- Configure retention per requirements; verify snapshots actually succeed rather than just checking that a policy is enabled.
- Consider protecting critical snapshots against accidental deletion with permission policies and supported features.
- Monitor snapshot storage costs; full, copy, and cross-region copy billing differ.

### 5.3. Copying a Snapshot to Another Region Does Not Automatically Make It Fully Independent

Alibaba Cloud supports **Copy Snapshot** within or across regions for out-of-region recovery. A copied snapshot gets a new ID; **source retention and tags are not automatically copied** and must be configured at the destination along with proper KMS permissions.

Official documentation updated **2026-10-23** notes that a copied snapshot **cannot be used directly to roll back the source disk**; instead, create a **disk** from the copy at the destination or follow an appropriate workflow. For encrypted snapshots, select an encrypted copy mechanism and valid key; someone lacking key decrypt permissions cannot recover simply because the snapshot was copied.

Independence checks still required:

- Is it in a **different region**?
- Is it managed by a **different principal/role**?
- Can the person who deletes the source snapshot also delete the destination snapshot?
- Can the copy's encryption key be deleted by the same person?
- Have you tested **create disk + mount + verify** in the DR environment?

### 5.4. Cases Where Snapshots Should Not Be the Sole Layer

- Transaction-heavy databases: crash-consistent snapshots do not replace DB backups with logs/PITR.
- Multiple ECS instances running the same service: snapshots do not replace HA/Auto Scaling architecture and deployment automation.
- Needing to restore **a single small file**: ECS File Backup offers much more convenient file-level restore.
- Protecting against account compromise: snapshots within the same account/key domain can be deleted.
- Multi-year compliance history: frequent snapshots in a single region alone do not provide desired compliance permissions/lifecycles.

## 6. ECS Asynchronous Replication: Reducing Recovery Time After Zone/Region Loss

**ECS Disk Disaster Recovery** provides **asynchronous replication** between primary ESSDs and secondary ESSDs in another zone or region. For multiple related disks, **replication pair-consistent groups** manage and synchronize pairs to a coordinated consistent point.

```mermaid
flowchart LR
  A["Primary ECS/disk – Zone A"] -->|"Asynchronous replication"| B["Secondary disk – Zone/Region B"]
  A -->|"Crash/region outage"| F["Failover decision"]
  F --> B
  B -->|"Attach / Recover service"| DR["DR ECS + app"]
  DR -->|"Once source stabilizes"| Reverse["Controlled reverse replication"]
```

ECS documentation from **2026-10-24** describes a **default 15-minute RPO** for async replication; treat this as the target/configuration of **that disk replication service**, not a 15-minute guarantee for the entire application or for OSS/RDS. System recovery also depends on starting ECS, syncing app configs, RDS/OSS/events, DNS, load balancers, and executing failover.

**Weaknesses compared to backup:**

- Corrupted writes are replicated; the secondary may contain the same logical bug.
- If the secondary holds only the latest state, you cannot pick a timestamp before the error.
- Switching both ends simultaneously or failing back without a procedure can cause **split-brain** (both sides accepting writes).
- A secondary disk does not prove that the Java app, DB, OSS, and external dependencies are compatible on the DR site.

**Minimum failover runbook:**

1. Confirm the source is unavailable and check the replica's last-synced timestamp; estimate potentially uncopied data.
2. Isolate or ensure the **primary can no longer accept writes** before enabling writes on the secondary to prevent split-brain.
3. Transition the secondary to read/write status per product procedure.
4. Attach disks to DR ECS instances and restore network config, IAM/RAM, secrets, and service discovery.
5. Run filesystem/application integrity checks, traffic smoke tests, and checks on data near the failover time.
6. Cut over ALB/DNS/traffic per runbook; measure actual RTO.
7. When the primary recovers, decide on reverse replication/failback only after establishing the **new source of truth** and reconciling writes created on the DR site.

Never perform failover drills while production is still writing to the primary without verifying service-supported isolation/DR testing mechanisms.

## 7. OSS CRR and Versioning: Data Copies vs. Historical Backups

### 7.1. How Does Cross-Region Replication Work?

**OSS Cross-Region Replication (CRR)** automatically and **asynchronously** synchronizes object operations from a source bucket to a destination bucket in another region, using a RAM role granting OSS permission to replicate. Depending on the rule, the system can replicate **creations, updates, and deletions**, or only **additions/modifications** to limit delete propagation.

```mermaid
flowchart LR
  App["App / uploader"] --> Src["OSS source bucket – Region A"]
  Src -->|"CRR async"| Dst["OSS destination bucket – Region B"]
  Dst --> Consumer["DR application / read access"]
  Src -. "Delete/overwrite per replication rule" .-> Dst
  Src --> Backup["Cloud Backup policy → backup vault"]
  Backup --> Hist["Historical recovery points + retention"]
```

Key distinctions:

- **CRR copies** keep the destination close to the source dataset, suitable for serving during a region outage.
- **OSS Versioning** retains multiple versions of the same object; deleting an object typically creates a **delete marker** when versioning is enabled, allowing older versions to be restored.
- **Cloud Backup OSS Backup** creates scheduled backup points under a separate policy (within supported storage classes).

### 7.2. Delete Propagation Is a Critical Setting

Per OSS documentation updated **2026-08-27**:

| Replication Setting | When Source Deletes `invoice-123.pdf` | Implication |
| --- | --- | --- |
| **Replicate delete operations: Yes** (versioning disabled) | Destination also deletes object | Keeps dataset identical, **does not protect against accidental deletion** |
| **Replicate delete operations: No** | Destination retains copied object | Prevents delete propagation, though bad updates can still propagate |
| **Replicate delete marker** (versioning enabled) | Destination receives delete marker, current GET returns 404 | Historical versions may remain if not permanently deleted |
| **Do not replicate delete markers** | Source performs logical delete, destination does not create that marker | Suits many DR scenarios; still check version history |
| **Replicate permanent version deletion** | Corresponding version at destination is permanently deleted | High risk if a user accidentally deletes a version |
| **Do not replicate permanent version deletion** | Destination version is not deleted by that action | Isolates version deletion risk, needs separate retention policy |

**Note:** versioning, historical replication, and delete markers have many combinations; do not look only at a single "Replication Enabled" flag. Before enabling CRR on existing data, decide whether to **replicate historical data**, as copying older objects can overwrite same-named objects at the destination; enable versioning on both buckets and check namespaces/owners.

Even with delete replication disabled, **malicious overwrites can still be replicated** because they are modify operations. Only backups with independent retention provide a recovery path to select a timestamp before the bad content was written.

### 7.3. Versioning Does Not Automatically Create an Isolation Boundary

With OSS Versioning, uploading to the same key creates a new version while retaining older ones; a standard delete request creates a delete marker. Recovery is possible by **copying a historical version to become the current version**, or handling delete markers appropriately.

However:

- Anyone with `oss:DeleteObjectVersion` permission can **permanently delete specific versions**.
- `NoncurrentVersionExpiration` lifecycle rules can purge older versions after the configured period.
- The same principal can alter policies/versioning or delete bulk data if permissions are overly broad.
- All versions remain within the same bucket/account/region scope and do not automatically protect against a region-wide outage.
- Every version incurs storage fees; long retention must balance compliance against cost.

For WORM-grade retention, evaluate **OSS Object Lock** or **Cloud Backup Immutable Backup** per each product's terms; do not treat OSS Versioning as an equivalent immutability mechanism.

### 7.4. Simulating Accidental Object Deletion

Suppose a source bucket holds `invoices/invoice-123.pdf`:

1. Enable versioning on a test bucket; enable CRR to a test bucket in another region with carefully reviewed rules.
2. Upload version A of a dummy file and confirm the destination receives it; record source/destination version IDs.
3. Upload version B and measure how long the destination takes to receive the update.
4. Delete the object **without specifying a version ID** in the test source bucket.
5. Inspect current GET behavior in both buckets, the list of delete markers/versions, and replication logs.
6. Restore version A by **copying the historical version** and verify checksums.
7. If Cloud Backup OSS is enabled, restore from a pre-deletion recovery point into a test prefix/bucket for comparison.

Run this only on test buckets you control. Never test by deleting real invoice versions to prove backups.

## 8. Cloud Backup: Policy-Managed Backups and Practical Limitations

**Alibaba Cloud Cloud Backup** is a backup and recovery service providing backup policies, backup vaults, recovery capabilities, and data governance across multiple sources including ECS files, ECS instances, NAS, OSS, self-managed databases, and other workloads.

### 8.1. Distinguishing Cloud Backup Modes

| Mode | Primary Protection Mechanism | Key Considerations |
| --- | --- | --- |
| **ECS File Backup** | Backs up files/folders via client to backup vault | File/recovery-point restore; software/storage fees and client requirements |
| **ECS Instance Backup** | Backs up instance **based on ECS snapshots** | Cloud Backup orchestrates policies and instance restore/clone; not completely separate from snapshot backend |
| **ECS Database Backup** | Backs up self-managed DB on ECS via supported mechanisms | Requires knowing engine/version, consistency, and log chain |
| **OSS Backup** | Backs up OSS objects in supported storage classes into a vault | Object class/ACL scope limits; verify actual backup points |
| **NAS/On-premises backup** | Backs up from other file/VM sources into vault | Agent, bandwidth, encryption, and restore capabilities vary |

**Critical warning:** `Cloud Backup ECS Instance Backup` **does not require creating a vault like file backup** in its current design; it uses the ECS Snapshot service and can incur both **Cloud Backup software usage fees** and **snapshot storage/replication fees**. Therefore, describe it accurately as **orchestrated backup** rather than assuming it is a "copy completely independent of snapshots."

ECS backup documentation updated **2026-08/10-11/14** notes point-in-time instance backup and full instance/disk restore capabilities, with exclusions for **local disks**. If data lives on local disks, use a separate file or database backup plan rather than expecting instance snapshots to include it.

### 8.2. OSS Backup Object Class Limitations

Per current **Cloud Backup OSS Backup** documentation:

- Cloud Backup supports buckets/objects only in **Standard** and **Infrequent Access (IA)** storage classes; Archive, Cold Archive, and Deep Cold Archive objects are not supported by this backup flow.
- When restoring an IA object, the object may be restored as **Standard**.
- **Object ACLs are not backed up/restored by Cloud Backup**; after restore, reapply bucket/object access policies per design.
- Free trial backup plans (if activated from console templates) may stop automatically when the trial ends; monitor schedule status and billing policies.

Never claim "OSS Backup is enabled so all buckets/versions/ACLs are safe" before auditing object classes, object counts, recovery points, and testing file download after restore.

### 8.3. Backup Vaults, Retention, and Immutability

For vault-based backup types, manage:

- **Backup policy:** target sources, schedule, retention, full/incremental, archive if needed.
- **Vault:** storage for recovery points, access permissions, vault type, region, encryption/keys, and cross-region copy support.
- **Restore permissions:** which roles may view/list/restore versus delete or modify policies.
- **Backup health:** latest successful backup, age of latest recovery point, failed jobs, capacity, cost, and restore tests.

**Cloud Backup Immutable Backup** follows **WORM (write once, read many)** principles. Documentation updated **2026-06-21** states that once enabled on a supported vault/policy type, backup points cannot be modified or deleted within retention, even by authorized users; the feature **cannot be disabled** once turned on.

Limitations to verify:

1. Not every vault or policy supports immutability; certain trial vaults/backup classes are excluded.
2. For **ECS Instance Backup Policy**, immutability applies to **new backup points**, not retroactively locking older points.
3. For eligible **general/database vaults**, enabling immutability can lock both existing and new points per documentation.
4. Choose retention carefully: locked backups cannot be deleted early to reduce costs, though they can still expire automatically once retention ends.
5. If using a customer-managed CMK for encryption, the key must remain available throughout retention and recovery.

**Immutability is not complete backup independence.** It reduces deletion/tampering risk, but does not prevent bad writes *before backup*, nor does it solve source misconfiguration, key loss, region outages, or missing restore pipelines.

## 9. RDS MySQL: Replication/HA vs. Data Backup, Log Backup, and PITR

### 9.1. HA and Read Replicas

An RDS MySQL instance may use **High-availability Edition**, replicas, or failover/read mechanisms depending on edition. **Database replicas** support high availability and read scaling. However, valid SQL such as:

```sql
-- Example of a mistake that can occur; DO NOT run on real data.
DELETE FROM shopdb.orders WHERE created_at < '2026-11-01';
```

can be propagated to replicas via replication. If the `WHERE` clause is wrong, replicas lose the data alongside the primary. **A DB replica is not a historical backup.**

### 9.2. Data Backup and Log Backup

ApsaraDB RDS for MySQL provides:

- **Data backup**: restores to a backup timestamp; depending on configuration, may be physical, logical, or snapshot-based.
- **Log backup**: preserves changes in the binlog/log chain to support **point-in-time recovery (PITR)** within the retention window, when engine and configuration qualify.
- **Manual backup**: creates checkpoints before migrations, major releases, or risky operations.
- **Cross-region backup**: copies backup datasets to another region where supported; does not replace source backup policies.

```mermaid
flowchart TD
  RDS["RDS MySQL primary"] --> Data["Full / data backup at T0"]
  RDS --> Logs["Continuous / incremental log backups"]
  Data --> Recovery["Restore to appropriate instance"]
  Logs --> Recovery
  Recovery --> Target["Recovery point T* between data backups"]
  Data --> Cross["Cross-region backup copy if enabled"]
  Logs --> Cross
```

Example:

```text
02:00        Data backup succeeds
02:00–10:04  Continuous log backups within retention
10:05        Accidental DROP TABLE
10:06        Incident detected

Desired recovery point: 10:04:59 (before DROP)
Method: restore data to an appropriate timestamp using data + logs/PITR
        into an isolated instance; verify and reconcile transactions.
```

This requires the log chain to be intact and PITR supported/enabled. With only a 02:00 data backup and no usable logs, effective RPO could lose all changes after 02:00.

**Do not treat restore as a database Undo button.** If customers placed new orders after 10:05, immediately promoting a pre-10:05 restored DB to production risks losing those new orders. Best practice is restoring to a **new/isolated instance**, identifying lost records, and **reconciling** them with valid post-incident changes.

### 9.3. Cross-Region Backup Is Not a DB Replica

Per RDS MySQL documentation updated **2026-09-16**, **cross-region backup**:

- Is not enabled by default; requires configuring source, target region, backup retention, and optional cross-region log backup.
- Copies backups produced by the default policy; **it does not create an independent data backup schedule**.
- Incurs transfer time, network lag, and inter-region route restrictions.
- Has differing restore procedures depending on instance type/cloud disk, edition, and TDE.
- Should not be treated as ready to serve traffic immediately; initializing/restoring the database, network, and application still takes time.

Documentation lists restore constraints depending on disk type, TDE, and region; before relying on cross-region copies for DR, **practice restoring with your exact instance combination**.

### 9.4. How to Make DB Backups More Independent

If the goal is reducing reliance on a single instance or admin privileges in the same environment, you can add:

- Database backups with separate schedules and retention managed by **Cloud Backup/Database Backup** for supported sources/engines.
- Logical exports such as `mysqldump` stored in a permission-separated destination, with controlled and tested import/consistency checks; select only when DB size and RPO permit.
- Cross-region or cross-account backup copies per policy and product capability, using separate permissions/keys.

A **logical dump** in OSS within the same account where bucket permissions allow broad deletion is **not independent enough** against compromise. A **cross-region backup** under the same policy reduces regional outage risk, but does not protect against the same administrator disabling all backups. You need permission architecture, retention, immutability, and drills.

## 10. Assessing Independence Across Failure Domains

### 10.1. Five Verification Dimensions

```text
Data has backups, but:
  [ ] Are copies in a different fault domain (AZ/region/account per target)?
  [ ] Can a source admin delete/disable the backups or KMS key?
  [ ] Do backups retain multiple points prior to a logical failure?
  [ ] Are destination accounts/regions/keys usable if the source is compromised or down?
  [ ] Have restore tests run all the way to verified working service and data?
```

If any answer is **no**, document the **residual risk** and mitigation plan. Never use the word "independent" as an absolute guarantee.

### 10.2. The 3-2-1-1-0 Model in the Cloud

A useful design principle is **3-2-1-1-0**:

- **3**: at least three copies/tiers of data for recovery within scope (including production data).
- **2**: two independent mechanisms or failure domains rather than every copy sharing a single deletion path.
- **1**: one copy outside the high-risk site/region.
- **1**: one **immutable** or offline/logically air-gapped copy per product capability.
- **0**: zero **unresolved errors in backup/restore verification results** (a control goal, not a claim that systems never fail).

In the cloud, the traditional "two media types" can be prudently interpreted as **two failure domains or recovery mechanisms**; never claim two objects in the same bucket satisfy this goal.

Example applied to `order-service`:

```mermaid
flowchart TB
  App["Spring Boot order-service"] --> RDS["RDS MySQL primary – Region A"]
  App --> OSS["OSS invoices – Region A"]
  App --> ECS["ECS app/data disk – Region A"]
  RDS --> HA["RDS HA/read replica per edition"]
  RDS --> RDSBackup["Data + log backups / PITR"]
  RDSBackup --> CR["Cross-region backup if supported"]
  OSS --> CRR["OSS CRR – Region B"]
  OSS --> OSSBackup["OSS Cloud Backup → vault/recovery points"]
  ECS --> Snap["ECS snapshots + copy Region B"]
  ECS --> FileBackup["ECS File Backup / vault if file-level restore needed"]
  OSSBackup --> Protect["Retention + IAM isolation + immutable if eligible"]
  FileBackup --> Protect
  CR --> DR["Isolated DR restore test"]
  CRR --> DR
  Protect --> DR
  Snap --> DR
```

This diagram shows complementary layers. You do not have to turn on every feature for every resource: choose based on data value, cost, and risk. Specifically, **RDS** cannot be protected solely by taking ECS snapshots of the app host; **OSS** is not protected by ECS snapshots.

## 11. Policy Design for Three Real-World Workloads

### 11.1. Workload A – Order Database Requiring PITR

**Sample requirement:** short maximum acceptable data loss (business-defined), recovery within a few hours, financial records retained per policy.

Suggested design:

1. Configure RDS MySQL data backups and log backups/PITR within an appropriate retention window.
2. Use RDS HA/replicas per SLA to improve continuity, never as a substitute for backups.
3. If out-of-region DR is needed, enable cross-region backup where supported by engine/region/edition; check cross-region log backup conditions.
4. Protect backup permissions, key management, audit logs, and backup retention.
5. Schedule **restore-to-new-instance drills** monthly/quarterly by criticality; use test data or legally masked data.
6. After restore, run consistency tests on data, order counts, payment events, and outbox records.

### 11.2. Workload B – OSS Invoices Requiring Accidental-Delete Protection

**Sample requirement:** fast customer access in region B during a region A outage, while still able to recover an invoice from before an overwrite.

Suggested design:

1. OSS bucket in region A with private access and versioning.
2. CRR to region B, choosing delete/delete-marker policies matching the threat model—do not unconditionally replicate permanent deletions.
3. Use Cloud Backup OSS Backup for supported object classes, retaining recovery points per compliance.
4. If immutability is required, use genuine WORM/immutable capabilities suited to the vault/bucket type and retention term.
5. Separate permissions: the app role can perform business uploads/downloads without permission to delete historical versions or vault backups.
6. Practice restoring an object from both an older version **and** a backup vault into a staging prefix/bucket, comparing checksums and ACLs afterward.

### 11.3. Workload C – Rebuildable ECS Application Server

**Sample requirement:** Java Spring Boot host storing no long-term customer data on local disk; redeployable from images and IaC.

Suggested design:

1. Store app artifacts and manifests in protected registries/Git, and secrets in an appropriate secret store.
2. Take ECS system/data disk snapshots before risky OS changes, or automatic snapshots if disk-level RPO requires.
3. If important state files exist, use **ECS File Backup** for file-level restore and a suitable vault.
4. If fast host-level DR is required, evaluate ECS async replication or Cloud Backup ECS Instance Backup, verifying cost and failure domains.
5. Provision KMS keys, RAM roles, network configs, and bootstrap scripts reproducibly in the DR region.

**When an app is stateless:** rebuilding fresh instances via IaC and restoring RDS/OSS is often a cleaner DR path than replicating entire disks. However, verify session files, uploaded files, scheduled jobs, and logs before labeling an app stateless.

### 11.4. Illustrative Policy Table

| Source | Fast Recovery | Historical Backup | Minimum Storage Scope | Verification |
| --- | --- | --- | --- | --- |
| RDS orders | Appropriate RDS HA/replica | Data+log/PITR, cross-region backup | Per RTO/RPO and data regulations | Restore to point right before simulated fault |
| OSS invoices | CRR to another region if needed | Versioning + Cloud Backup OSS (supported class) | Source region + appropriate DR region/vault | Restore old version, verify hash/ACL |
| ECS disk | Snapshot / instance backup | ECS File Backup if file-level needed | Snapshot region + offsite copy per risk | Create disk from snapshot; test file restore |
| IaC/secret metadata | Repo/registry redundancy | Repo/state backups, key escrow per policy | Separate failure domain when needed | Rebuild environment from scratch |
| Audit logs | Log service available | Immutable retention/archive per requirements | Separate deletion path from app | Query incident timeframes |

Options in the table must be tailored to **backup policy limits, key management, and regional availability** for each Alibaba Cloud account.

## 12. Backup/DR Implementation and Acceptance Process

### 12.1. Pre-Check: Build an Asset Inventory

Build a table from real resources:

| Field to Record | Example Entry |
| --- | --- |
| Asset ID | ECS DiskId / OSS bucket / RDS InstanceId |
| Account / Region / AZ | Prod account, Region A, Zone A |
| Owner and business function | order-service, invoices, finance |
| State type | transactional DB, immutable documents, regenerable cache |
| Target RPO / RTO | Approved by business owner |
| Mechanism | snapshot / CRR / vault backup / PITR |
| Last recovery point | Exact verified timestamp |
| Retention | Policy and actual retention duration |
| Keys and principals | KMS key ID, role permitted to restore |
| DR location and dependencies | Region B, VPC, DNS, registry, secrets |
| Latest restore test | Date, outcome, and recovery duration |

Never verify by checking "Enabled" once and forgetting it. Check **recovery point recency**, failed job counts, and backup resource existence nightly or weekly.

### 12.2. Acceptance Layers

1. **Policy check:** are real sources linked to the right backup/replication schedules?
2. **Recovery point check:** do backup points complete on time, cover all required data types, and have no unresolved errors?
3. **Integrity check:** checksums/file counts and decryptability using an authorized role.
4. **Restore check:** create a new test ECS disk, OSS file/bucket, or RDS instance and run functional checks.
5. **Security check:** production apps cannot delete backup vaults/immutable copies; IAM audits and KMS keys are healthy.
6. **DR switch check:** DNS, ALB, IAM, VPC, secrets, container registry, and service dependencies operate at the target site.
7. **Evidence:** retain ticket/restore IDs, SQL/HTTP results, timestamps, and actual recovery times.

**Final acceptance is the application restoring accurate data**, not merely a backup job returning `Success`. Database restore may finish while ALB routing, secrets, or payment APIs at the DR site fail, pushing RTO past target.

## 13. Recovery Runbooks by Incident Type

### 13.1. Accidental Deletion of an OSS Object

**Goal:** restore the deleted invoice without affecting other invoices.

1. Identify bucket, region, object key, deletion time, and whether version history exists.
2. If versioning is enabled: list versions/delete markers, inspect the pre-incident version, and **copy the historical version as a new version** in a test bucket/prefix.
3. If no version remains: locate the latest Cloud Backup OSS Backup recovery point (if configured) and confirm storage class support.
4. Restore to a **staging prefix/bucket** first; verify content/hash, encryption, ACLs, metadata, and access permissions.
5. Move the verified copy into production through an audited operation and confirm Spring Boot can download it.
6. Check whether CRR replicated the deletion; adjust delete policies if this reveals a design gap.

Do not delete delete markers or historical versions in production without understanding the consequences; restoring via copy is usually safer.

### 13.2. ECS Failure After Software Update

**Goal:** recover the disk/instance while minimizing loss of newer data.

1. Stop or isolate the broken instance if continued writes could worsen corruption; identify whether app state lives on disk or in RDS/OSS.
2. Select a pre-error ECS snapshot or Cloud Backup recovery point; record DiskId/SnapshotId and encryption status.
3. Prefer **creating a test disk/instance from the snapshot** and mounting read-only to inspect, rather than immediately rolling back over production data.
4. Inspect filesystem and app logs; if it is a stateless Java service, consider redeploying from an image rather than rolling back the entire OS.
5. Execute cutover or rollback per product procedure and monitor ALB health/ARMS 5xx rates.
6. Reconcile files/transactions created after the recovery point if any; save evidence of results.

**Caution:** rolling back a disk overwrites current disk contents when applied, potentially losing post-snapshot writes. Preserve the current state or take an extra snapshot if appropriate.

### 13.3. Accidental Data Deletion/Corruption in RDS

**Goal:** recover accurate tables/rows without losing valid newer transactions.

1. Record the fault timestamp and RDS engine/instance, stop the offending job, and preserve binlogs/log backups.
2. Identify a pre-fault recovery point and check PITR or the backup chain within retention.
3. Restore to an isolated **new instance** or suitable recovery target supported by RDS features.
4. Verify checksums, row counts, business records, primary/foreign keys, and schema.
5. If production continued accepting transactions after the error, plan a data **reconciliation**; never point the connection string straight to the older copy and drop newer orders.
6. Execute a controlled repair/forward fix or cutover, keep audit trails, and verify RPO/RTO.

RDS MySQL offers multiple restore methods by engine/disk; do not assume restoring overwrites the source instance when the product restore creates a new instance. Verify endpoints, accounts, timezones, and application compatibility after restore.

### 13.4. Region Outage and Failover to DR Site

**Goal:** keep service running in region B.

1. Confirm the incident and authoritative state; declare failover per owner/on-call without starting two writable databases lacking fencing.
2. Check the secondary's last-replicated time or off-region recovery points; calculate the **data loss window**.
3. Provision/restore RDS, OSS, and ECS/ACK services in region B in dependency order.
4. Establish RAM/KMS permissions and VPC/ALB/DNS/registry/secrets connectivity; verify external callbacks and payment webhooks.
5. Run functional smoke tests, reconcile order/invoice counts, and check p95/error-rate metrics.
6. Switch traffic, monitor, and update incident status.
7. Once region A stabilizes, establish a **failback plan** with reconciliation and split-brain prevention.

Having synced data on a secondary disk does not guarantee application-wide RTO if networks, clusters, databases, or integrations must still be built.

## 14. Recovery Testing: Lessons from a Concrete Timeline

Suppose:

```text
09:00  ECS snapshot S9, RDS data backup D9
09:50  OSS invoice A created
10:00  RDS log backups still active; OSS CRR has synced A
10:05  User deletes invoice A (under a policy that propagates deletes)
10:07  Bug corrupts 300 rows in RDS
10:09  Primary region becomes unreachable

Different goals:
- Recover invoice A: needs version/backup prior to 10:05
- Recover 300 valid rows: needs RDS PITR prior to 10:07, then reconciliation
- Launch app in region B: needs CRR/replica + infra/identity/routes
```

| Question | Design Answer |
| --- | --- |
| Can ECS S9 restore the OSS invoice? | No; ECS disk snapshots do not include objects stored in OSS |
| Is CRR in B guaranteed to still have A? | No, if deletes replicate and no suitable version/recovery point exists |
| Can an RDS replica recover the 300 rows? | Not guaranteed because bad updates may have replicated to it |
| Can RDS log backups help? | Yes, if PITR is enabled/supported, logs are intact, and you restore prior to the bug |
| Does losing region A make backups in B useless? | Not necessarily; backups, keys, permissions, and restore infra must exist in B |
| Can the entire system be restored from a single 09:00 snapshot? | Not guaranteed; DB/OSS/RDS/Events have distinct timestamps and mechanisms |

### 14.1. Mistake of Picking the "Latest Copy"

After ransomware or accidental deletion, the **latest copy may already be corrupted**. Prioritize identifying the **last known good recovery point** using evidence: timestamps, app logs, SQL consistency, checksums, object versions, and business samples.

A restore runbook should include:

- **Incident timestamp** in a fixed timezone (UTC).
- **Completion timestamps of recovery points**, not just backup start times.
- **Integrity check** results prior to promotion.
- Approvers when overwriting or losing transactions is a risk.
- Options for **partial recovery** of rows/objects rather than full-system restore where feasible.

## 15. Security and Anti-Ransomware in Backup Architecture

### 15.1. Separating Data Creation from Recovery Data Deletion

Apply RAM least privilege:

| Role | Needs | Must Not Be Allowed |
| --- | --- | --- |
| `order-service` | Read/write orders, upload/download OSS within prefix | Delete any snapshot/vault, `kms:ScheduleKeyDeletion`, manage backup policies |
| `backup-operator` | Create/inspect backup jobs and restore tests | Modify production application data unnecessarily |
| `security-auditor` | View configs/ActionTrail/logs | Overwrite or delete recovery points |
| `DR-operator` | Restore per runbook and change approval | Independently delete all backups to free cost |
| `key-admin` | Manage KMS lifecycle per process | Read plaintext of all business data by default |

**A common flaw:** source account root/administrators can alter backup policies, delete snapshots, shorten retention, and disable CMKs. Backups in another region under the same admin rights are **insufficient** against account compromise. Restrict admin powers, separate accounts/roles where supported, require MFA, approvals, and appropriate backup immutability.

### 15.2. Immutability and Retention

- **OSS Object Lock/WORM** applies to objects under OSS support conditions; retention policies must account for bucket type and versioning status.
- **Cloud Backup Immutable Backup** locks backup points in supported vaults/policies; scopes, existing vs. new points, and retention terms vary.
- Do not extend retention or enable immutability in production without cost forecasting, as some settings **cannot be turned off** during the lock period.
- Protect **KMS keys** longer than—or at least throughout—the lifetime any recovery point requires decryption; revoking keys can render entire backups unusable.

### 15.3. Observability and Alerting

Focus on actionable alerts:

- Failed backup jobs or **latest restore point age** exceeding the RPO threshold.
- CRR/async replication **lag** exceeding budget, or unhealthy source/destination.
- Backup policy or retention changes/suspensions outside maintenance windows.
- Snapshot/vault deletions, or Cloud Backup immutability not applied to new resources as expected.
- KMS key `Disabled/PendingDeletion` or `AccessDenied` errors during restore tests.
- CloudMonitor/ARMS showing restored traffic/data alongside abnormal 5xx or DB errors.

Use **ActionTrail** to investigate API calls, CloudMonitor/ARMS to measure impact, SLS/backup logs to track jobs, and a dedicated backup status dashboard. Do not just put a CPU alarm on an instance and assume data is protected.

## 16. Costs and Technical Trade-Offs

| Component | Primary Costs | Cost Control |
| --- | --- | --- |
| ECS snapshots | Snapshot storage size and retention duration | Incremental policies, tiered retention, archiving where suitable |
| Cross-region snapshot copy | Transfer + destination snapshot storage + KMS if CMK | Copy essential points only, manage destination lifecycle/costs separately |
| ECS async replication | Replication service, bandwidth/data volume, and secondary disks | Select only data truly needing rapid DR |
| OSS CRR | Requests, destination storage, transfer/acceleration | Scope filters, delete policies, lag monitoring |
| OSS versioning | Every version consumes storage | Appropriate lifecycle rules without deleting before retention |
| Cloud Backup ECS File/OSS | Software/vault storage, restore/traffic per feature | Data-aligned policies, storage tiers, and restore drills |
| Cloud Backup ECS Instance | Cloud Backup usage + ECS snapshot storage/replication | Avoid overlapping schedulers creating redundant snapshots |
| RDS data/log backup | Backup storage, cross-region transfer/storage, restore instances | Retention per RPO/compliance, optimize backup window |
| Immutable/WORM | Storage held through full retention, cannot delete early | Vet retention period before enabling, budget alerts |
| DR site | Standby or on-demand ECS/ACK/RDS/ALB/DNS/keys | Choose active-active, warm standby, or cold standby per RTO |

**Core cost difference:** replication maintains one near-latest state but keeps a live target running; backups store multiple timestamps whose storage grows with point count and retention. Do not drop all backups just because replicas exist, nor back up temporary files under the same policy as financial data.

Pricing changes by region, edition, and service type. Budget for **total cost including copies, cross-region traffic, KMS, backup vaults, restore duration, and test resources**—not just the cost of the initial snapshot.

## 17. Hands-on Exercise: Choosing the Right Mechanism Across Three Incidents

### 17.1. Lab Environment

Use **authorized test resources**:

- One Linux ECS with an ESSD data disk containing a dummy file `/data/orders-export.csv`.
- Two OSS buckets `shop-invoice-lab-a` and `shop-invoice-lab-b` in CRR-supported regions containing a dummy PDF.
- One **staging** RDS MySQL instance with a `shopdb.orders` table holding sample data only, with backups/data logs per permissions.
- Cloud Backup enabled for ECS File Backup or OSS Backup if tier/region permits.
- Test-environment RAM roles/KMS keys; never touch real customer assets.

Resource names are placeholders, not pre-created resources.

### 17.2. Part A – Distinguishing Snapshots and File Backup

1. Create a dummy file on the ECS disk; record its checksum, e.g., `sha256sum /data/orders-export.csv` on Linux.
2. Create ECS disk snapshot S1, wait for `Available`, and record timestamp/snapshot ID.
3. Modify the dummy file, then create snapshot S2 and record the new checksum.
4. Create test disks from S1/S2 per snapshot capabilities, mount them, and compare data at each point.
5. If using Cloud Backup ECS File Backup, create a short-retention lab policy and test restoring a **single file** into a test directory.
6. Compare **restore duration** for a single file via ECS File Backup versus creating a disk from a snapshot.

Never roll back a running disk just to "test," which risks losing post-S1 changes.

### 17.3. Part B – OSS CRR and Recovery Upon Deletion

1. Create test source/destination buckets in supported regions per permissions; enable versioning on source.
2. Configure CRR with documented delete-marker/version handling; decide whether to copy historical data.
3. Upload dummy file `invoice-123.pdf`, wait until the destination shows the object, and measure replication lag.
4. Modify and delete the source object via a test operation without specifying a version ID.
5. Inspect current objects, versions, and delete markers in both buckets; explain behavior based on the active rule.
6. Restore from the **historical version**; if OSS Backup is available, test restoring an independent recovery point into a staging bucket/prefix.
7. Compare the restored hash with the original; verify ACLs post-restore.

**Mandatory question:** if CRR replicates both deletes and permanent version deletions, can the copy in the other region recover data after an attacker deletes it at the source?

### 17.4. Part C – RDS Backup and PITR

1. Insert dummy records with `INSERT`; record UTC timestamp and row count.
2. Check the lab instance's data backup policy and log backup/PITR settings; confirm retention.
3. Create a manual data backup (if permitted) and wait for completion.
4. Insert more dummy rows and perform a simulated mistake in an authorized **test table**.
5. Restore to a **new/isolated instance** at a point before the mistake if PITR is supported.
6. Compare valid rows at the recovery point with newer rows in the lab primary; document reconciliation steps.
7. Estimate actual RPO/RTO, backup size, and restore instance cost.

Never run `DROP TABLE` or `DELETE` on a production database. Test only on dummy tables/instances created for the lab.

### 17.5. Part D – Integrated DR Design

Draw a diagram connecting:

- RDS HA/replication, data+log backups, and cross-region backups.
- OSS source/versioning/CRR and Cloud Backup OSS Backup.
- ECS snapshots + cross-region copy or async replication.
- Spring Boot app, ALB, DNS, VPC, RAM, KMS, and secret storage at the DR site.

Highlight two paths on the diagram: **fast failover** during a region outage, and **historical recovery point selection** during data corruption. Each path requires separate verification; a latest replica must never replace historical copies.

### 17.6. Completion Criteria

| Area | Passed When |
| --- | --- |
| Concepts | Accurately distinguishes snapshot, replication, independent backup, and RPO/RTO |
| ECS | Has S1/S2 snapshots or explains crash consistency and disk restore |
| OSS | Demonstrates delete propagation settings, historical versions, and recovery |
| RDS | Accurately explains data backups, logs/PITR, and differences from HA/read replicas |
| Independence | Identifies delete permissions, KMS keys, retention, and account/region boundaries of backups |
| Observability | Captures recovery point age, lag, failed backups, and restore test evidence |
| Incident scenarios | Picks DR path for outages and historical recovery path for logic errors |
| Cost | Distinguishes storage/transfer/vault/replication/restore costs |
| Post-check | Successfully downloads files/checksums and queries data after restore |

### 17.7. Self-Check Questions

1. How does a crash-consistent snapshot differ from an application-consistent snapshot?
2. Why doesn't an ECS system disk snapshot protect invoice objects stored in OSS?
3. What determines RPO for asynchronous replication? Why can a replica receive mistaken delete commands?
4. If OSS CRR **replicates delete markers**, what happens when an app sends GET for the object at the destination?
5. Does OSS Versioning strictly prevent a principal with `DeleteObjectVersion` from deleting data?
6. Why does Cloud Backup ECS Instance Backup still depend on the ECS Snapshot Service?
7. Which storage classes are unsupported by Cloud Backup OSS Backup per current documentation?
8. Does an immutable backup vault guarantee recovery if the CMK has been deleted?
9. Why does an RDS read replica not replace PITR during an accidental `DROP TABLE`?
10. Why is an RDS cross-region backup not equivalent to a traffic-ready secondary database?
11. If data backup ran at 02:00 but log backup stopped at 07:00, can you restore to 09:59?
12. Why can restoring the entire RDS instance to 10:04 lose valid transactions created after 10:04?
13. When failing over ECS disks across regions, how do you prevent split-brain?
14. If a snapshot copy in region B can still be deleted by an admin in the same account, what independence risk remains?
15. Is "Restore job completed" sufficient to prove `order-service` met its RTO?
16. When should you choose file-only backup instead of full-instance snapshots?
17. What are the benefits and costs of long retention with OSS Versioning and immutable backups?
18. To reduce ransomware risk against backups, which principals and permissions must be controlled?

## 18. Common Pitfalls

**Pitfall 1 – "Having a replica means having a backup."** Replicas sync changes, including accidental deletes or malicious ciphertext. Historical copies with retention are required.

**Pitfall 2 – "Hourly snapshots guarantee a 60-minute RPO."** Snapshots can fail or lag; crash consistency or data in external stores can alter the actual recovery point.

**Pitfall 3 – "Cross-region copies mean independence from all risks."** Shared account admins, KMS keys, or delete policies can still create a single point of failure.

**Pitfall 4 – "Cloud Backup always stores copies outside snapshots."** ECS Instance Backup uses the snapshot service; ECS File Backup and OSS Backup have their own vault mechanisms and limits.

**Pitfall 5 – "OSS versioning is WORM."** Principals able to delete specific versions or lifecycle rules purging noncurrent versions can erase history.

**Pitfall 6 – "Having RDS backups means recovering to any second."** Supported log backups/PITR within retention are required; a standalone data backup provides only that snapshot time.

**Pitfall 7 – "Backups are immutable, so we can delete the key to save cost."** When the KMS key needed for decryption is unavailable, encrypted backups can become unusable.

**Pitfall 8 – "Restore succeeded means the app is recovered."** You also need networking, DNS, IAM, ALB, SSL certificates, secrets, database grants, application validation, and downstream integrations.

**Pitfall 9 – "Every OSS object class works with Cloud Backup OSS Backup."** Storage class and ACL limitations apply; check supported scope carefully.

**Pitfall 10 – "Cut traffic over to secondary first and worry about fencing later."** Two writable sites cause split-brain and data conflicts.

**Pitfall 11 – "Increase retention without cost estimation."** Versions, snapshots, vaults, and DR replication all cost money; immutable locks can block early deletion.

**Pitfall 12 – "One restore script works for every region/engine."** RDS engines, disk types, KMS keys, cross-region paths, and editions each carry distinct constraints.

## 19. Official Alibaba Cloud References

The links below help verify product capabilities, regions, editions, and updated policies. Menu names and support conditions may change:

1. [ECS – Manually create a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot) – default crash-consistency, application consistency.
2. [ECS – Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview) – snapshot points, policies, copy, and pricing.
3. [ECS – Copy a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/copy-a-snapshot) – cross-region copy, encryption, limitations, and retention.
4. [ECS – Create an automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-automatic-snapshot-policy-1) – snapshot schedules.
5. [ECS – Disk disaster recovery overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-8/) – asynchronous replication, pair-consistent groups, RPO.
6. [ECS – Create replication pair](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-replication-pair) – primary/secondary disks and activation.
7. [OSS – Cross-region replication within same account](https://www.alibabacloud.com/help/en/oss/user-guide/cross-region-replication-with-the-same-account) – history, delete markers, and delete propagation.
8. [OSS – Versioning overview](https://www.alibabacloud.com/help/en/oss/user-guide/overview-78) – versioning, recovery, and lifecycle.
9. [OSS – Manage versioned objects](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket) – restoring historical versions and delete markers.
10. [OSS – Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview) – CRR, versioning, data protection.
11. [Cloud Backup – What is Cloud Backup?](https://www.alibabacloud.com/help/en/cloud-backup/product-overview/what-is-hbr) – backup vaults and data sources.
12. [Cloud Backup – ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview) – ECS instance/file/database modes.
13. [Cloud Backup – ECS Instance Backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances) – snapshot-based instance backups and fees.
14. [Cloud Backup – OSS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/oss-backup-overview) – storage class and ACL limits.
15. [Cloud Backup – Immutable backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/immutable-backup) – WORM, policies, and vault type restrictions.
16. [Cloud Backup – Manage backup vaults](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-storage-vaults) – retention, vault permissions, and lifecycle.
17. [RDS MySQL – Backup and restoration overview](https://www.alibabacloud.com/help/en/rds/support/backup-and-restoration-4) – data backups, log backups, and restoration.
18. [RDS MySQL – Log backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-log-backup-feature) – PITR and retention.
19. [RDS MySQL – Cross-region backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-cross-region-backup-feature-of-an-apsaradb-rds-for-mysql-instance) – cross-region backup copy and limitations.
20. [RDS MySQL – Restore data across regions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-the-data-of-an-apsaradb-rds-for-mysql-instance-across-regions) – restore prerequisites.
21. [RDS MySQL – Backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide) – logical, physical, and snapshot backups.

**Key takeaway:** **snapshots** capture state at time T, **replication** maintains copies for continuity/DR, while **independent backups** require multiple recovery points alongside boundaries for retention, permissions, regions/accounts, KMS, and restore verification. A solid design matches the right mechanism to each failure type and **regularly proves it through an actual restore**.
