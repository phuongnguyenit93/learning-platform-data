# Retention Duration, Storage Placement, and Protecting Copies Outside the Failure Domain

A Java service stores orders in NoSQL with three data replicas across three nodes. The system also takes nightly snapshots and reports "backup succeeded." When a developer accidentally deletes millions of Orders, the delete propagates rapidly to all three nodes. The operations team tries to restore from the previous day's snapshot, only to discover the snapshot lived in the same storage account as the database and a compromised admin account deleted the snapshots too. The data was replicated multiple times, yet **no independent copy remained for recovery**.

That incident illustrates three mandatory decisions that must be separated:

1. **Retention:** how long must copies be kept, and at what recovery granularity, to survive late error discovery?
2. **Placement:** across which volumes, nodes, availability zones, geographic regions, accounts, and storage systems are copies placed to avoid shared faults?
3. **Protection:** who can read, modify, encrypt, or delete backups; how do you verify they remain intact, immutable per policy, and genuinely restorable?

Within the **Backup and Recovery** chapter of the **NoSQL Database** module, this lesson builds backup policies around business objectives and failure domains—distinguishing snapshots, replicas, backups, point-in-time recovery (PITR), independent storage zones, and immutable copies. Examples span self-managed clusters, object storage, managed NoSQL, multi-tenant SaaS, and recovery procedures requiring periodic testing.

> **Central principle:** The raw number of copies matters less than **what data each copy can recover, at which point in time, under which failure assumptions, and using which identities/access rights**. A copy holds value only when the recovery path from it remains intact and verified.

## 1. Concepts to Distinguish First

| Mechanism | Primary Goal | Protection Provided | Limitations |
|---|---|---|---|
| **Replication** | Availability and node fault tolerance | Surviving copy when a node fails | Accidental deletes/bad writes propagate |
| **Local snapshot** | Freeze state at a milestone | Rollback/backup staging depending on engine | Can be lost with the volume or admin |
| **Remote backup** | Store restorable copy in an independent target | Survives separated failure domains | Must verify uploads, consistency, keys |
| **Incremental backup** | Store changes after a baseline point | Lowers copy overhead | Depends on base/chain |
| **PITR** | Recover to a point within a window | Limits data loss between snapshots | Requires continuous log/change history |
| **Immutable backup** | Prevent edits/deletes before expiration | Defends against tampering/deletion within policy scope | Does not prevent key loss, unauthorized reads, or all outages |
| **Air-gapped/offline copy** | Cut continuous control-plane paths to backups | Limits blast radius if online systems are breached | Can raise RPO/RTO and operational complexity |
| **Restore test** | Prove copies actually work | Catches missing manifests/keys/recovery paths | Proves only the tested scenario |

### 1.1. Replicas Do Not Replace Backups

If a `deleteMany` command is mechanically valid yet wrong for business logic, the database syncs that operation to all replicas. Replication keeps nodes at the latest state—it does **not** preserve a pre-incident version to undo mistakes.

### 1.2. Snapshots Are Not Independent by Default

Hard-linked snapshots on the same data volume disappear when the volume is deleted. Cloud-provider volume snapshots stored off-volume survive some hardware faults, yet may still share account, region, admin permission, or key-management failure domains.

### 1.3. Backups Do Not Necessarily Recover Every Second

A 00:00 full backup restores only to 00:00 without transaction/change history to replay. PITR must be separately configured, maintained, and verified.

### 1.4. "Copied Files" Does Not Mean "Working Backup"

A copy inconsistent with write logs, missing index metadata, missing encryption keys, or built on an incompatible engine version may refuse to start. Know your product's official backup/restore procedures.

## 2. Retention, Frequency, and Recovery Granularity Differ

Three commonly confused questions:

~~~text
Backup frequency:
    How often is a restore point created?

Retention:
    How long is each restore point and history kept?

Recovery granularity:
    Which target points can be selected for recovery?
~~~

### 2.1. Example: Daily Snapshot, 30-Day Retention

A backup runs daily at 03:00, keeping the latest 30 copies. Daily points are selectable; yet if an error strikes at 14:00 without PITR, restoring 03:00 risks losing subsequent writes.

### 2.2. Example: Weekly Full and Daily Incrementals

This yields more restore points, yet incrementals depend on the base and mandatory history per backup technology. Retention must follow the dependency graph, never individual file age.

### 2.3. Example: 7-Day PITR Retention

From base snapshots plus continuous change logs, the system supports picking points across the last seven days per API. Measure the real **earliest restorable point** and chain health rather than merely reading a "7 days" setting.

### 2.4. Long Retention Does Not Guarantee Good RPO

Keeping five years of weekly backups helps roll back late-discovered bugs, yet does not shrink data loss from a node crash down to seconds. Capture frequency and durability determine RPO.

### 2.5. Many Backups Do Not Guarantee Good RTO

Hundreds of tiny incrementals can make restores painfully slow. RTO depends on download speeds, log replay, index rebuilds, networking, and validation.

## 3. RPO, RTO, and Error Detection Time

**RPO (Recovery Point Objective)** is the acceptable time-based data-loss limit. **RTO (Recovery Time Objective)** is the time limit to restore functionality. Both must be defined per failure type, not as one generic number across all tables.

### 3.1. RPO Is Not Strictly Equal to Backup Interval

With 24-hour snapshots, worst-case data gaps approach 24 hours under certain failure models, though checkpoint/transaction semantics or replication alter specifics. Never promise a 15-minute RPO with only daily snapshots and no matching log history.

### 3.2. RTO Includes Verification

~~~text
RTO =
  detect and declare incident
  + prepare clean environment
  + locate backup and keys
  + download/restore/replay
  + verify consistency and permissions
  + redirect traffic
~~~

Steps may overlap; the sum is an operational planning framework, not a rigid arithmetic identity across every scenario.

### 3.3. Detection Lag Dictates Minimum Retention

If corruption goes unnoticed for 20 days, retaining only 7 days of history leaves every restore point inside the window already corrupted. Retention must factor in **business error detection time**, not just system alert time.

### 3.4. There Is No Single RPO for Every Failure Type

Node loss may recover almost continuously from replicas; accidental deletion needs backups/PITR; account-destroying ransomware may require older immutable/offline copies. Write RPO/RTO per threat scenario.

### 3.5. Recovery Points Must Be Measured Against ACKed Writes

When saying "lost 5 minutes of data," identify which writes were acknowledged to callers yet absent post-restore. That ties directly to durability guarantees.

## 4. What Is a Failure Domain?

A **failure domain** is a group of components that can fail together due to a single event or shared control plane. Multiple copies placed inside **the same failure domain** can vanish together.

~~~mermaid
flowchart TD
    ORG["Organization / cloud control plane"] --> ACC1["Production account"]
    ORG --> ACC2["Backup security account"]
    ACC1 --> REG1["Region A"]
    ACC1 --> REG2["Region B"]
    REG1 --> AZ1["Availability Zone 1"]
    REG1 --> AZ2["Availability Zone 2"]
    AZ1 --> HOST["Host / node / volume"]
    ACC2 --> BACK["Protected backup repository"]
~~~

### 4.1. Physical Failure Domains

Disk, host, rack, power zone, availability zone, data center, region, and provider. Each tier carries a different blast radius.

### 4.2. Logical Failure Domains

Cloud account, IAM organization, admin identity, encryption key, backup scheduler, CI/CD secrets, API gateway, DNS, and management plane.

### 4.3. Multiple Regions Are Not Automatically Security-Independent

A backup in region B where the same credentials hold `DeleteObject` rights over both regions can be wiped simultaneously if credentials leak.

### 4.4. Multiple Accounts Are Not Automatically Key-Independent

If all copies depend on one key that can be disabled/deleted from the same admin role, backups still share a single point of failure for decryption.

### 4.5. "Offsite" Must Tie to Explicit Assumptions

Putting objects in another bucket inside the same account/region protects against source volume loss—not necessarily region outages or account compromises.

## 5. Incident and Protection-Domain Matrix

| Incident | Same-Cluster Replica | Same-Volume Snapshot | Cross-Region Backup | Cross-Account Delete-Protected Backup |
|---|---|---|---|---|
| Single disk/node failure | Usually helps if enough replicas exist | May be lost | Can help | Can help |
| Entire AZ failure | Depends on placement | May be lost | Can help | Can help |
| Region outage | No, if single-region | No | Can help | Can help |
| Replicated accidental delete | No automatic rollback | May hold older copy | May hold older copy | May hold older copy |
| Production credentials leaked | Can be impacted | Can be deleted | Can be deleted if shared IAM | Smaller blast radius if truly isolated |
| Backup account/key also breached | Does not help | Does not help | Can be impacted | Needs immutability/offline/independent controls |
| Bad data written weeks ago | Replicas carry same error | Depends on snapshot age | Depends on retention | Depends on retention |

This table describes protection capabilities, **not guarantees** that every cloud/service enforces these exact boundaries. Actual outcomes depend on deployment, configuration, permission policies, detection timing, and copy integrity.

## 6. The 3-2-1-1-0 Rule: A Useful Heuristic, Not a Proof

A common mnemonic for backup strategy:

- **3** copies of data (typically including production).
- **2** distinct media types or storage/dependency planes.
- **1** copy off-site / outside the source failure domain.
- **1** copy offline, air-gapped, or immutable via supported mechanisms.
- **0** unverified errors during integrity checks and recovery drills.

### 6.1. Do Not Count Replicas as Three Independent Backups

Three synchronized copies on the same system can all receive an accidental delete together. Identify which copies preserve **historical pre-error points**.

### 6.2. "Two Media" Need Not Mean Tape and Disk

The goal is reducing **correlated failure**, such as pairing a backup repository with an independent control plane/permissions plus an offline or WORM copy. Two buckets in one account under the same role rarely suffice.

### 6.3. "Immutable" Does Not Mean Invulnerable to Everything

Immutability blocks edits/deletes within retention policy and API scope; it does not replace key protection, read controls, integrity checks, or account-lockdown policies.

### 6.4. The "0" Requires Restore Verification

Passing checksums is a good start, yet does not prove the application can restore and query accurately. "Zero unverified errors" is a verification target, never a claim that bugs are impossible.

### 6.5. Always Prioritize the Threat Model Over Slogans

Surviving region loss may call for two distinct regions; defending against ransomware requires account/role separation, WORM, and independent key provisioning. Copy count is only one piece.

## 7. Policies by Data Criticality

Not every data class needs identical retention and frequency:

| Data Group | Loss Risk | Guiding Approach |
|---|---|---|
| Orders/financials | Lost business, disputes | Short RPO, recovery history, immutable backups |
| User profiles | Lost info, PII exposure | Backups + access controls/erasure policies |
| Event/audit ledgers | Lost evidence, hard to reconstruct state | Integrity, separate retention, append-only controls |
| Search projections | Rebuildable from source | Backups or fast bootstrap strategy depending on RTO |
| Caches/derived recommendations | Regenerable | May skip durable backups if source suffices |
| Investigation logs | Traceability/accountability | Legal retention, audit permissions, separate keys |

### 7.1. Business Value of Data

Data regenerable from another authoritative source follows a different policy than un-replayable transaction records. Still, rebuilding a 10 TB search index can take days and violate RTO, so snapshots may still be worthwhile.

### 7.2. Logic-Error Time Windows

A wrong price written last week might only surface at month-end accounting close. Retention must span long enough to investigate—or an event ledger must preserve authoritative history.

### 7.3. Never Keep Everything Forever "Just in Case"

Overly long retention drives up costs, PII exposure risk, privacy obligations, and key-management complexity. Maintain protection policies, legal/business justifications, and expiration schedules.

### 7.4. Per-Tenant Policies

SaaS tenants may require specific storage regions, retention periods, or recovery tiers. You cannot throw everything into one infinite shared bucket and assume every contract is satisfied.

## 8. Building a Retention Schedule: Hourly, Daily, Weekly, Monthly

An **illustrative** schedule:

~~~text
Recent window:
    hourly restore points for 48 hours

Operational window:
    daily restore points for 30 days

Audit/long-tail window:
    weekly restore points for 12 weeks
    monthly restore points for 12 months
~~~

This is a learning example, not a universal NoSQL default. Exact retention must follow recovery goals, dependencies, and compliance.

### 8.1. Grandfather–Father–Son (GFS)

GFS keeps daily/weekly/monthly tiers rather than keeping every restore point at full frequency. It cuts long-term storage counts while coarsening granularity further back in time.

### 8.2. Keeping Multiple Schedules Does Not Create Independent Copies

30 daily backups in the same account/region still share one logical and physical failure domain. Retention scheduling and placement are two orthogonal dimensions.

### 8.3. Base Retention on Actual Completion and Consistency Times

A backup "scheduled at 02:00" may not finish until 04:00; retention and restore-point timestamps must distinguish schedule time, snapshot-consistent time, and durable upload-complete time.

### 8.4. Late Corruption Discovery

If corruption starts on day 1 yet surfaces on day 22, weekly/monthly backups predating day 1 become essential. Keep enough history and tooling to pinpoint clean states.

### 8.5. Never Use Object-Storage Lifecycles Deleting Blindly by `lastModified`

Incrementals and full baselines have dependencies. If a lifecycle rule deletes a base before its dependent incrementals expire, multiple restore points become useless.

## 9. Full, Incremental, and Differential Dependency Chains

~~~text
Sunday: Full F0
Monday: Incremental I1
Tuesday: Incremental I2
Wednesday: Incremental I3

To restore Wednesday:
    F0 + required I1/I2/I3 and metadata (implementation dependent)
~~~

### 9.1. Never Delete F0 While I3 Still Needs It

A full backup past nominal retention that still anchors an active incremental must be retained or consolidated using supported tooling.

### 9.2. Differentials Carry Different Semantics from Incrementals

In the common model, a differential holds changes since the latest full; restoring needs full + latest differential. Always verify your exact backup product's behavior.

### 9.3. Incrementals Save Bandwidth Yet Raise RTO

Many thin layers can require complex replay/merging. Capacity planning must measure restoring the full chain—not just uploading each incremental.

### 9.4. Synthetic Fulls and Chain Compaction

Some systems consolidate incrementals into a fresh baseline. That operation carries its own resource, consistency, and verification needs—never assume manual copying achieves the same result.

### 9.5. The Catalog Is the Source of Truth

The backup inventory must track `backupId`, `baseId`, parent dependencies, manifests, scope, data timestamps, and restore status. Never pick files solely by filename/date.

## 10. PITR: Minute-Level Recovery Requires Continuous Changes

Example:

~~~text
01:00  Consistent base snapshot S
01:00–18:00  Durable change history
13:45  Target point before accidental bulk deletion
14:00  Accidental deletion

PITR to 13:45 requires:
    S + applicable complete changes through 13:45
~~~

### 10.1. The Log Window Is Part of Retention

If base snapshots retain 30 days while change logs retain only three days, you cannot arbitrarily PITR to 20 days ago. Evaluate **contiguous restore chains**.

### 10.2. Backups and Logs Must Share a Consistency Protocol

A WAL/oplog/change stream cannot simply be grafted onto any arbitrary filesystem copy. Engine/backup tools need matching checkpoint, transaction boundary, ordering, and compatibility rules.

### 10.3. Multi-Shard Transactions

Per-shard streams may need coordination/watermarks to pick a consistent cut. Never grab arbitrary wall-clock timestamps and replay independently as if the cluster shared a single log.

### 10.4. Truncating Retention Too Early

Deleting a log segment still needed by a restore point breaks PITR. Cleanup policies must be dependency-aware.

### 10.5. Earliest Restorable Timestamp Must Be Measured

Dashboards should show `earliestRestorableAt`, `latestVerifiedRestorableAt`, gaps, and history-ingest health—not just a "PITR enabled" badge.

## 11. Consistent Snapshots Are the Prerequisite for Valuable Backups

In NoSQL, an application may update multiple documents or partitions across a transaction/workflow.

### 11.1. Crash-Consistent vs. Application-Consistent

A crash-consistent snapshot equates to power loss at capture time and requires WAL replay. Application-consistent snapshots typically require engine coordination to cut missing/misaligned state risks.

### 11.2. One Node Does Not Represent the Cluster

Snapshotting the primary's volume at 10:00 and a secondary's at 10:10 does not yield a globally consistent image. Multi-node/sharded cluster backups require vendor-specific procedures.

### 11.3. External Dependencies

An Order in NoSQL, an event in Kafka, and payment state in another service never sit in one physical snapshot. Recovering end-to-end workflows requires reconciling message offsets, idempotency records, and downstream projections.

### 11.4. Verify Checkpoints

Backup manifests should record source positions, consistent timestamps, or engine-provided API tokens—never fabricated from `System.currentTimeMillis()`.

### 11.5. Recovery Is More Than Copying Files Back

Schemas, indexes, encryption, service-account permissions, cluster metadata, and client routing must all be restored or safely reconfigured.

## 12. Physical Separation: Disk, Host, AZ, Region

### 12.1. Different Disk, Same Node

Protects against some volume faults, yet node loss or an admin wiping the host affects both.

### 12.2. Different Node, Same AZ

Survives single-host failures, yet still depends on zone power/networking and shared control planes.

### 12.3. Different AZ, Same Region

Reduces single-AZ correlated failures; still exposed to region-wide outages and account compromises.

### 12.4. Different Region

Mitigates single-region outages, yet demands checking data residency, encryption key availability, egress cost, restore speed, and cross-region copy support.

### 12.5. Different Provider or Offline

Reduces single-provider correlated risks at the cost of format compatibility, network transfers, keys, identities, and restore automation. Always test restores in practice.

## 13. Logical Separation: Account, Organization, and Identity

An illustrative model:

~~~mermaid
flowchart LR
    APP["Production service credentials"] --> PROD["Production DB/storage"]
    PROD --> BK["Approved backup export role"]
    BK --> REPO["Backup repository in separate account"]
    ADMIN["Backup security admins"] --> REPO
    REST["Scoped recovery operator"] --> REPO
~~~

### 13.1. Application Runtimes Should Not Delete Backups

An API injection flaw or leaked environment secret must never allow deleting the entire recovery history.

### 13.2. Separate Backup Writer and Deleter Privileges

A create/upload-only role limits deletion of older copies. Delete rights should be tightly restricted and policy-gated, with immutable locks adding another barrier.

### 13.3. Separating Accounts Is Insufficient with Shared Root Control

If one central admin role can assume into both production and backup accounts, it remains a single point of compromise. Threat models must inspect the entire IAM trust chain.

### 13.4. Enforce MFA, Break-Glass, and Change Approvals

Changing retention, deleting keys, disabling protections, or destroying repositories requires approvals and auditing. Never store break-glass credentials on production hosts.

### 13.5. Ensure Recovery Identities Survive Production Loss

During an account compromise or region outage, operators must access copies and keys **without depending on the compromised/lost system**.

## 14. Immutability, Object Lock, and WORM

**WORM (Write Once Read Many)** or immutable retention blocks editing or deleting copies for a configured duration.

### 14.1. Two Modes of "Undeletable"

Providers may offer a retention mode adjustable by privileged admins under policy and a stricter compliance mode that even admins cannot shorten before expiry. Exact semantics depend on provider and configuration.

### 14.2. Object Versioning Does Not Replace Immutability

Versioning preserves prior object versions across overwrites/delete markers, yet if the same credentials can permanently delete all versions, risk remains. Configure retention locks at the right scope.

### 14.3. Legal Hold Differs from Retention Period

Legal holds block deletion independently of retention expiration dates. Manage hold removal via separate privileges and audits.

### 14.4. Immutability Carries Cost Commitments

Locked backups cannot be purged early if bills climb, obligations end, or policies shift. Choose lock durations balancing compliance, privacy, and cost.

### 14.5. Does Not Block Unauthorized Reads

Immutable backups can still be **read** if roles/keys leak. Encryption, network restrictions, and least privilege remain mandatory.

## 15. Offline and Air-Gapped Copies: Avoiding Continuous Control Paths

### 15.1. Logical Air Gap

A backup repository accepting only scoped/controlled writes where production roles cannot delete or maintain standing access. This is logical separation, not always physically offline.

### 15.2. Physical Offline

Media disconnected from live networks lowers the risk of deletion via production credentials, while raising copy/restore latency, physical loss risks, and manual ops.

### 15.3. Offline Procedures Need Verification

Maintain media inventories, encryption, custody chains, periodic checks, rotation, transport, and restore tests. A tape sitting untested in a cabinet is not RTO evidence.

### 15.4. RPO Trade-Offs

Weekly offline copies protect against ransomware yet carry up to a one-week data gap. Pair them with fresher/faster layers elsewhere.

### 15.5. Do Not Call Every Remote Bucket an Air Gap

A bucket permanently mounted read-write using a production key is not air-gapped against compromise of that key.

## 16. Encryption in Transit and at Rest

### 16.1. In Transit

Enforce TLS and authenticated endpoints for backup transfers, restore APIs, object storage, and control planes. Never expose broad pre-signed URLs in logs.

### 16.2. At Rest

Use supported encryption: provider-managed, customer-managed keys, or client-side encryption per threat model. Record algorithms, key provenance, and rotations.

### 16.3. Encryption Does Not Replace Authentication

Anyone holding KMS decrypt and `GetObject` rights can read encrypted backups. IAM and separation of duties form part of protection.

### 16.4. Cross-Region Key Strategy

Backups copied across regions may need re-encryption or separate keys; never assume a key ID from region A decrypts in region B.

### 16.5. Keys Must Outlive Retention

A 7-year backup whose key is deleted after 1 year leaves unreadable bytes. Synchronize key lifecycles with backup lifecycles.

## 17. Key Management Is an Independent Failure Domain

### 17.1. Single-Key Failure

Every copy relying on one disabled/destroyed key becomes undecryptable—even across multiple regions.

### 17.2. Key Management Privileges

Restrict key disable, scheduled deletion, rotation, and decrypt permissions; enforce auditing and dual-control/break-glass per policy.

### 17.3. Never Store Raw Keys in Backup Manifests

Manifests record key references/algorithms/versions, never secret material. Restore docs should point to secure key retrieval paths.

### 17.4. Key Rotation

Rotation may use KMS auto-rotation or re-encryption; ensure older backups remain decryptable. Never assume "after rotating, delete the old key."

### 17.5. Account Loss and Recovery Keys

Drill recovering when the production account is unusable: backup admins must still authenticate and retrieve catalogs and keys in an independent domain.

## 18. Defending Against Ransomware and Mass Deletion

### 18.1. Ransomware Differs from Disk Failure

Malware can corrupt source data **and** hunt down backups. Synchronous replicas propagate encrypted/corrupt writes if the app issues valid writes.

### 18.2. Immutable Copies Reject Post-Lock Edits

Applying immutable retention on time blocks deleting or overwriting those copies. Still detect compromises early so subsequent restore points do not all contain corrupted data.

### 18.3. Recovery Must Be Clean

Restore into an isolated environment first and check credentials, malware, applications, and backup integrity—never restore a breached account while leaving backdoors intact.

### 18.4. Tamper-Evident Auditing

Store backup-admin and retention-change logs in an independent, verifiable store. A dashboard reporting green while logs were wiped leaves investigations blind.

### 18.5. Compromised Backup Identity

Maintain runbooks to revoke roles, rotate secrets, preserve evidence, and block destruction of remaining copies before beginning restores.

## 19. "Backup Success" Demands Multiple Proofs

A finished job may only mean the API accepted a request. Verification pipeline:

~~~text
Source consistent checkpoint established
    -> Data and metadata captured
    -> Remote upload completed
    -> Manifest and checksums validated
    -> Encryption/key references recorded
    -> Retention/immutability confirmed
    -> Catalog updated
    -> Periodic isolated restore verified
~~~

### 19.1. Prevent Partial Uploads

Never mark a backup usable while any segment/shard/object upload remains incomplete. Update catalog status only after manifests and all files are durably confirmed.

### 19.2. How Much Do Checksums Prove?

Checksums detect byte alterations relative to a prior digest; they do not prove consistency or malware freedom. A checksum computed after data corrupted still "matches" corrupted bytes.

### 19.3. Restore Is the Proof

Only real restores exercising the engine, indexes, permissions, keys, and sample invariants prove a recovery path works.

### 19.4. Backups Can Succeed Yet Violate RPO

If a backup finishes three hours late or a PITR connector lags, the newest copy may exceed RPO.

### 19.5. Backups Can Restore Yet Violate RTO

A multi-TB backup in a distant region downloading at 50 MB/s takes hours before index rebuilds even start. Measure end-to-end.

## 20. Backup Catalogs and Manifests

Every backup needs a stable identifier and enough metadata to answer: "To recover tenant T on date D, what must be retrieved?"

| Field | Meaning |
|---|---|
| `backupId` | Unique identifier in namespace |
| `sourceClusterId` | Source cluster/database |
| `sourceProductVersion` | Engine/version at creation |
| `consistentAt` | Recoverable data point |
| `createdAt`, `completedAt` | Actual processing times |
| `backupType` | Full, incremental, snapshot, PITR base |
| `parentBackupIds` | Dependencies |
| `manifestDigest` | Manifest hash/checksum |
| `encryptionKeyRef` | Key reference, not the key |
| `repository`, `region`, `account` | Storage domain |
| `retentionUntil` | Earliest expiry eligibility date |
| `legalHold`, `immutableUntil` | Deletion protections |
| `verificationStatus` | Upload, integrity, restore-test |
| `scope` | Collection/table/tenant/snapshot group |

### 20.1. Metadata Must Not Live Solely on Production

If production is lost, the catalog must recover from an independent domain. Co-protect catalogs, policies, and restore tooling.

### 20.2. Stable IDs Instead of Filenames

Never parse `backup-2026-11-14` folder names to infer base/full/region; APIs/catalogs must track formal relationships.

### 20.3. Never Store Credentials in Manifests

Manifests hold references, checksums, and data scope; manage secrets and encryption key material separately.

### 20.4. Catalog Consistency

If object uploads finish while catalog writes fail, use recovery/idempotency to reconcile orphans; if catalogs mark success before uploads finish, the backup is invalid.

## 21. Choosing Backup Destinations for NoSQL

### 21.1. Object Storage

Well-suited for long-term backups, offering versioning, lifecycles, encryption, and object locking depending on provider. Account for API costs, restore bandwidth, request quotas, and dependency-aware retention.

### 21.2. Block/Volume Snapshots

Useful for volume recovery, though consistency, retention limits, and portability depend on the storage backend. A single volume snapshot is not a cluster-wide backup.

### 21.3. Network File Storage

Convenient for certain tools, yet may share network/security failure domains; enforce tight permissions and throughput sizing.

### 21.4. Offline Media

Reduces online attack surface with different logistics and RTO. Typically serves as an extra tier rather than replacing near-line backups.

### 21.5. Multi-Cloud

Reduces single-provider correlated failures at higher complexity, format/cert/encryption compatibility risk, and cost. Test restores before treating it as real protection.

## 22. Offsite Copies Must Belong to a Verified Workflow

An illustrative pipeline:

~~~mermaid
flowchart TD
    DB["NoSQL source cluster"] --> SNAP["Engine-consistent snapshot"]
    SNAP --> LOCAL["Local staging with finite TTL"]
    LOCAL --> EXP["Backup exporter"]
    EXP --> REM["Remote protected repository"]
    REM --> VERIFY["Manifest + checksum + retention verification"]
    VERIFY --> CAT["Durable independent catalog"]
    CAT --> DRILL["Isolated restore test"]
    VERIFY --> CLEAN["Authorized local snapshot cleanup"]
~~~

### 22.1. Local Staging Must Not Accumulate Forever

Once the exporter verifies uploads, local snapshots can be cleaned via official tools per policy—never delete before upload verification.

### 22.2. Extended Backup Windows

A 10 TB backup can take hours or days to copy while source changes continue. Compute RPO from `consistentAt` and copy lag.

### 22.3. Partial Copies

Exporter retries need idempotent object tracking, stable IDs, and checksums. Never mark a backup usable in the catalog while any shard/segment is missing.

### 22.4. Networking and Egress

Cross-region transfers consume bandwidth, quotas, and budgets. If links drop, source snapshots/logs can back up and threaten disk capacity.

### 22.5. Destination Outside the Source's Blast Radius

If production holds unlimited write/delete rights on the remote repository, "offsite" addresses geography only. Add IAM separation and retention locks.

## 23. Cross-Region Replication Is Not Cross-Region Backup

### 23.1. Replicas Follow Current State

If an app writes bad data or an admin drops a table, replication syncs the mistake. No deep history remains to rewind without snapshots/PITR.

### 23.2. Region B Helps RTO

A replica/standby in region B can fail over faster than restoring from object storage. That is an **availability strategy**, not a replacement for historical backups.

### 23.3. Asynchronous Replication RPO

If region A vanishes, async replica B may trail by seconds or minutes; measure replication lag and confirmed write outcomes under the system's model.

### 23.4. Backups in Region B Still Need Restore Testing

Having bytes in B does not mean matching engine versions, keys, networks, identities, compute quotas, and automation exist to launch the service.

### 23.5. A Common Hybrid Strategy

Replicas/standbys serve rapid failover; immutable offsite backups and PITR serve accidental deletes, corruption, and compromises. They solve different failures.

## 24. Different Region, Same Account: What Risks Remain?

A database in region A and backup bucket in region B within one cloud account survive losing region A, yet:

- A leaked admin token can delete both.
- Billing/account suspension hits both at once.
- A bad account-wide policy hits both.
- A shared managed key gets disabled.
- Backup catalogs and restore automation live only in the source account.

### 24.1. Separate Accounts If Threat Models Demand It

A backup account with its own admin boundary, restricted trust policies, and separate key controls shrinks blast radius.

### 24.2. Minimize Cross-Account Trust

Source roles may upload/replicate into the repository without deleting locked copies or altering retention. Every grant needs a business justification.

### 24.3. Test Incident Access

Simulate losing the production account and verify recovery operators can still list, decrypt, and restore backups from an independent identity.

### 24.4. Do Not Separate by Bucket Name Alone

Two differently named buckets do not separate permissions, encryption keys, or regions.

## 25. Backups for MongoDB Replica Sets and Sharded Clusters

MongoDB replication/oplog, journaling, and backup capabilities vary by deployment and managed service.

### 25.1. Replicas Are Not History

Bad deletes replicate; snapshots/backups and sufficient change history for PITR are needed when required.

### 25.2. Oplog Windows

Backup/PITR workflows may use the oplog or service-managed history; retention must consider replication/CDC consumers and resumability. Never log onto hosts to delete oplog/journals for disk space.

### 25.3. Sharded Backup Consistency

Snapshotting shards independently without coordination fails to guarantee cluster consistency, especially across transactions/migrations. Use procedures/tools supported for your MongoDB deployment.

### 25.4. Offsite Placement

If backups stay inside the same provider account, evaluate account/region loss policies. Exporting/copying to an isolated protected repository may be needed depending on managed service features.

### 25.5. Restore Drills

Test restoring into a new cluster, checking users/roles/indexes/shard metadata, sample reads, and business writes/replay—not just storage size.

## 26. Backups for Cassandra/ScyllaDB

### 26.1. SSTable-Based Snapshots

In many versions, snapshots hard-link immutable SSTables. A node snapshot is a local file set for specific recovery—not automatically an offsite backup.

### 26.2. Multi-Node/Keyspace Consistency

Backups must track token ranges, schemas, replicas, snapshot timing, and consistency assumptions. Copying SSTables from one arbitrary node misses ranges or breaks cluster restores.

### 26.3. Incremental Backups and Commitlogs

Incremental/commitlog archiving carries distinct semantics. Never assume incremental SSTables + arbitrary commitlog segments yield complete PITR.

### 26.4. Offsite Storage

Upload snapshots and schemas/metadata to an independent target, verify manifests/checksums, and retain enough context to rebuild topology.

### 26.5. Retention with Hard Links

Old snapshots prevent compacted SSTables from reclaiming disk; clean up using supported tools only after verifying remote backups and chains.

## 27. Backups for Redis

### 27.1. RDB and AOF Are Not Two Offsite Copies

If `dump.rdb` and AOF sit on the same volume, losing that volume loses both. They are persistence/recovery mechanisms requiring safe off-host copying when data needs backups.

### 27.2. Snapshot Timing and Fork/CoW

Creating RDBs consumes RAM and temp disk under write load. Schedules must account for headroom, latency, and completion status.

### 27.3. AOF Rewrites

Never delete AOF files mid-rewrite or to free disk; let the engine manage chains. Backups must preserve consistent state and versioned metadata.

### 27.4. If Redis Is Purely a Cache

If caches regenerate from source within acceptable RTO, you may skip cache backups and maintain rebuild scripts/infra—proving source and rebuild capacity suffice.

### 27.5. If Redis Holds Unique State

Backup retention, encryption, restore tests, and write durability must match business impact; "Redis is just a cache" no longer applies.

## 28. Backups for DynamoDB

### 28.1. Service-Managed Backups/PITR

DynamoDB provides backups and point-in-time recovery per service config/capabilities. Verify retention windows, regionality, and restore behavior from APIs at deployment time.

### 28.2. On-Demand Backups Differ from PITR Windows

On-demand backups save state at one point; PITR recovers across a continuous range. Never assume an on-demand backup supports arbitrary-minute recovery.

### 28.3. Cross-Account/Region Controls

When independence against account compromise is needed, check supported copy/cross-account backup features and backup-service permissions. Never assume every backup type copies identically via the same API.

### 28.4. Restores Create New Resources

Recovery typically requires reconfiguring table identities, throughput/capacity, streams, IAM, TTLs, indexes, and app configs; restored tables do not auto-attach to production routing.

### 28.5. No Data Directory to Clean Up

In managed services, retention, TTLs, and backup lifecycles are governed through APIs/policies—not host file deletion.

## 29. Backups for Azure Cosmos DB for NoSQL

### 29.1. Backup Modes and Policies

Cosmos DB offers backup/recovery options varying by account type and configuration. Distinguish periodic vs. continuous modes and supported restore conditions for your version/account.

### 29.2. Region and Account Scope

Backup placement and independence follow service-managed backup architecture. Do not assume multiple read regions equal out-of-account/control-plane backups.

### 29.3. Logical Partitions and Restore Scope

Container/account restores may require mapping partition keys, indexing, TTLs, throughput, consistency, and routing. Tenant-level recovery may require custom export/rebuild workflows.

### 29.4. Data Residency

Cross-region backup/restore must obey tenant geographic rules. Never copy data outside contractual boundaries just because "offsite is safer."

### 29.5. Verify RTO/RPO via Exercises

Managed PITR cuts backup effort yet does not automatically guarantee end-to-end application recovery time, especially with downstream projections and external services.

## 30. Backups for Elasticsearch/OpenSearch

### 30.1. Snapshot Repositories

Snapshots typically store index segments/metadata in repositories using incremental/shared data. Never delete files inside a repository outside engine APIs.

### 30.2. Deletion Dependencies

Delete snapshots via supported APIs so catalogs/references update cleanly. Arbitrary object lifecycles can break multiple restore points.

### 30.3. Offsite Placement

Repositories on the same node/data volume perish with the cluster. Independent object storage with separated permissions provides stronger protection.

### 30.4. Restoring an Index Does Not Restore Everything

Security configs, templates, ingest pipelines, aliases, version compatibility, and external state may require separate recovery.

### 30.5. Can Search Projections Rebuild?

If the NoSQL source holds complete data and reindexing meets RTO, search backups optimize differently. If reindexing takes a week, snapshots remain high value.

## 31. CDC and Event Logs Are Not Backups by Default

### 31.1. Event Streams Have Finite Retention

Kafka/change feeds trim data by age/size, compaction, or TTLs. Never assume app history remains indefinitely to rebuild any state.

### 31.2. Domain Events May Lack Full Reconstruction State

An `OrderStatusChanged` event carrying only the new status lacks customer/address/price snapshots needed to rebuild the source once base snapshots are gone.

### 31.3. Raw CDC Depends on Source Semantics

CDC records may be update deltas with per-partition tokens/ordering and bounded history. Never stitch arbitrary partitions into a consistent snapshot.

### 31.4. Event Replay Carries Side Effects

Replaying events to rebuild projections must never re-send payment charges or emails. Consumers must separate reducers/rebuilders from external side-effect protocols.

### 31.5. CDC Complements Backups

When designed properly, change history supports PITR/rebuilds. Base backups, verified schemas/manifests, and consistent watermarks remain mandatory.

## 32. Multi-Tenant SaaS: Protect Without Crossing Data Boundaries

### 32.1. Tenants Have Different Retention

Enterprise tenants may mandate 90-day recovery while trial tenants need 7 days. When tenants share physical snapshots, per-tenant deletion cannot operate file-by-file and requires data-governance workflows.

### 32.2. Data Residency

Tenants restricted to one country/region cannot copy backups to another geography. Achieve independence across AZs/accounts/physical locations **within permitted jurisdictions**.

### 32.3. Cross-Tenant Recovery

Rolling back an entire cluster to fix one tenant regresses other tenants. Restore into an isolated environment and perform selective merges preserving versions, authorization, and idempotency.

### 32.4. Encryption Isolation

Per-tenant keys or separate backup repositories shrink blast radius while increasing cost, catalog complexity, and key-availability overhead.

### 32.5. Never Pass Unauthenticated `tenantId` to Restore APIs

Restoring a tenant is highly privileged. Callers must be authorized and audited—never simply trust a `tenantId` parameter and return data.

## 33. Privacy, Data Deletion, and Legal Hold

### 33.1. Deleting at Primary Differs from Deleting in Backups

Deletes at the source replicate rapidly while older backups retain snapshots per policy. Publish and enforce policies aligned with applicable laws and contracts.

### 33.2. Immutable Retention Can Clash with Erasure Requests

WORM copies cannot be deleted early; establish legal bases, restricted access, expiration dates, and erasure workflows once locks/holds expire. Never assume technical locks automatically satisfy legal duties.

### 33.3. Dedicated Legal Holds

Investigations may require retaining data past normal expiration. Holds need defined scope, owners, review dates, and release privileges.

### 33.4. Restores Must Honor Deletion Tombstones

Restoring a backup predating a user erasure request can resurrect deleted data. Maintain **deletion ledgers/erasure replay** and permission checks before serving restored production data.

### 33.5. Keep PII Out of Manifests

Backup metadata, object key names, and logs can leak tenant/customer IDs. Design catalogs for manageability without needlessly scattering PII.

## 34. Permission-Independent Backups and Key Protection

A defense-in-depth architecture:

~~~text
Production role:
    read/write application data
    NO delete backup repository

Backup exporter role:
    create snapshots / upload objects
    NO shorten retention or delete locked objects

Backup security administrator:
    manage policy under approval
    NO unrestricted production application access

Recovery operator:
    read/restore approved backup scope
    NO blanket delete or permanent key destruction
~~~

### 34.1. No Single Token for Everything

If one production secret reads customer data, deletes backups, and deletes keys, leaking one secret destroys recovery.

### 34.2. Retention Changes Are Sensitive Events

Lowering retention from 90 days to 1 day destroys future recoverability. Gate changes with approvals, auditing, and policy protection.

### 34.3. Break-Glass

Emergency access must exist yet remain protected, logged, and periodically tested. Never store all recovery credentials inside the same compromised password manager/session without an independent path.

### 34.4. After Account Compromise

Revoke credentials, determine **when** the attacker gained access, inspect backup history/immutability, and only then trust clean restore points.

## 35. Backup Placement and Recovery Speed

Suppose 5 TB must download from a remote repository at 500 MB/s effective bandwidth under ideal conditions:

\[
T_{\text{download}}
\approx \frac{5{,}000{,}000\ \mathrm{MB}}{500\ \mathrm{MB/s}}
=10{,}000\ \mathrm{s}\approx2.78\ \mathrm{hours}.
\]

This uses decimal units and ignores overhead. Real timings can run far longer due to throttling, parallelism limits, network jitter, decryption, index rebuilds, and checks.

### 35.1. RTO Must Account for Data Volume

A distant backup may be safe yet miss a 30-minute RTO if restoring 5 TB crosses a constrained link.

### 35.2. Fast Local Recovery Tier

Pair nearby copies for rapid restores with independent immutable/offsite copies for disasters. Never rely on only one placement tier.

### 35.3. Data Transfer Costs

Cross-region replication/backups incur egress, API requests, storage tier fees, and restore charges. Budget **restore drills** too, not just storage bills.

### 35.4. Archive Storage Classes

Ultra-cheap archive tiers carry multi-hour retrieval delays or high thaw fees. Never rely solely on archive tiers for short-RTO assets without a fast tier alongside.

### 35.5. Concurrent Restore Contention

During a region outage, multiple clusters restore simultaneously, competing for bandwidth and API quotas. Test capacity under load rather than assuming single-test speeds scale across 100 tenants.

## 36. Conscious Retention Cost Modeling

Simple estimate:

\[
C_{\text{month}} \approx
S_{\text{stored}}\cdot P_{\text{GB-month}}
 + C_{\text{requests}}
 + C_{\text{transfer}}
 + C_{\text{keys}}
 + C_{\text{verification}}
 + C_{\text{restore exercises}}.
\]

### 36.1. Logical Backup Size Differs from Billable Size

Compression, deduplication, shared segments, and incrementals shrink bytes; versioning and immutable retention increase real footprint.

### 36.2. Retention Multiplied by Change Rate

A 1 TB logical DB mutating 200 GB/day has very different incremental history costs than a mostly static 1 TB DB.

### 36.3. Do Not Blindly Multiply "30 Snapshots × 1 TB"

Deduplicating backup tools store fewer physical bytes; standalone full copies approach the full product. Measure actual usage and understand tool semantics.

### 36.4. Cost Alone Must Never Dictate RPO/RTO

Cutting backups to save pennies when an incident loses days of transactions may be penny-wise and pound-foolish. Quantify loss scenarios and business needs first.

### 36.5. WORM Carries Financial Commitments

A 10-year retention lock blocks early deletion even on accidental uploads. Test policies with synthetic data and review governance before production rollout.

## 37. Designing Expiration Without Breaking Recovery Chains

A safe cleanup job must identify **restore points that are genuinely no longer needed**.

### 37.1. Never Rely Solely on File Age

A 35-day-old base full may anchor a 5-day-old incremental. `mtime` reveals nothing about dependencies.

### 37.2. Retention Eligibility

Snapshots must be past expiration, free of legal holds, free of immutability locks, not a required baseline, and not the last-known-good restore point.

### 37.3. Confirm Replacement Backups

If the latest upload failed, never delete the last good backup even if it passed nominal retention age.

### 37.4. Dry Runs and Approvals

Print backup ID, reason, `retentionUntil`, dependencies, location, and estimated reclaimable bytes. Require sign-off for exceptional deletions.

### 37.5. Delete Only via Supported APIs

Snapshot repositories track reference counts/metadata; use vendor/backup-tool APIs rather than deleting underlying object/block files and corrupting other restore points.

## 38. Pseudocode: Planning Backup Cleanup Without Deleting

~~~text
function planExpiry(catalog, policy, now):
    keepSet = catalog.findRequiredRestoreChains(policy)
    candidates = []

    for backup in catalog.listBackups():
        if backup.id in keepSet:
            continue
        if now < backup.retentionUntil:
            continue
        if backup.legalHold or backup.immutableUntil > now:
            continue
        if not backup.isVerified:
            continue  // investigate; do not hide failed state
        if backup.isLastKnownGoodForItsScope:
            continue
        if catalog.hasRetainedDependent(backup.id):
            continue

        candidates.add({
            backupId: backup.id,
            location: backup.repositoryId,
            reason: "policy-expired-and-unreferenced"
        })

    return candidates  // DRY RUN ONLY

function executeApproved(plan, approval, repositoryApi):
    require matching approval and operator authorization
    for candidate in plan:
        revalidate catalog, lock, dependencies, policy
        repositoryApi.deleteUsingSupportedOperation(candidate)
    reconcile catalog and test remaining restore chains
~~~

### 38.1. The Catalog Must Hold a Dependency Graph

Computing `backupAge` alone is insufficient; track fulls, incrementals, PITR bases, and history segments.

### 38.2. Race Conditions

A new incremental may start after planning, so revalidate before deleting. Never treat a dry-run list as permanent permission to delete.

### 38.3. Catalog Errors

If the catalog lacks records or shows inconsistent state, fail safe to **do not delete** until reconciled.

### 38.4. Storage-Enforced Immutability

The planner must never be the sole deletion guard; repository policies must reject deletes throughout the lock period.

## 39. Java: Typed Backup Manifest Model

Java 17+ control-plane example—executes no deletions and reads no production data:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public record BackupManifest(
    String backupId,
    String sourceCluster,
    String repositoryId,
    Instant consistentAt,
    Instant completedAt,
    BackupKind kind,
    List<String> parentBackupIds,
    Instant retentionUntil,
    Instant immutableUntil,
    boolean legalHold,
    boolean uploadedAndVerified,
    boolean restoreTested
) {
    public enum BackupKind { FULL, INCREMENTAL, PITR_BASE }

    public BackupManifest {
        Objects.requireNonNull(backupId);
        Objects.requireNonNull(sourceCluster);
        Objects.requireNonNull(repositoryId);
        Objects.requireNonNull(consistentAt);
        Objects.requireNonNull(completedAt);
        Objects.requireNonNull(kind);
        Objects.requireNonNull(parentBackupIds);
        Objects.requireNonNull(retentionUntil);
        Objects.requireNonNull(immutableUntil);

        if (backupId.isBlank() || repositoryId.isBlank()
                || sourceCluster.isBlank()) {
            throw new IllegalArgumentException("identity required");
        }
        parentBackupIds = List.copyOf(parentBackupIds);
        if (completedAt.isBefore(consistentAt)) {
            throw new IllegalArgumentException(
                "completion before consistent point"
            );
        }
    }

    public boolean protectedAt(Instant now) {
        return legalHold
            || now.isBefore(retentionUntil)
            || now.isBefore(immutableUntil);
    }
}
~~~

### 39.1. `protectedAt` Is Only One Condition

Never delete merely because `protectedAt` returns false. Dependencies, last-known-good status, integrity, approvals, and vendor delete semantics also apply.

### 39.2. An Immutable Manifest Is Not an Immutable Backup

A Java `record` prevents mutating fields in memory; it does **not** protect object storage from deletion. Enforce immutability in the repository and IAM.

### 39.3. `restoreTested` Does Not Mean Every Timestamp Is Restorable

It merely records that a drill was logged. Track `lastRestoreVerifiedAt`, target scenario, hash/proof, and evidence expiration policies.

### 39.4. Versioned Metadata

In production systems, catalog/manifest schemas also need versioning, signatures/checksums, migrations, and metadata for engines, key refs, and scope/regions.

## 40. Java: Decision-Only Planner (Does Not Execute Deletes)

~~~java
import java.time.Instant;
import java.util.Set;

public enum ExpiryDecision {
    RETAIN_PROTECTED,
    RETAIN_DEPENDENCY,
    RETAIN_LAST_GOOD,
    INVESTIGATE_UNVERIFIED,
    ELIGIBLE_FOR_REVIEW
}

public final class RetentionPlanner {
    public ExpiryDecision evaluate(
            BackupManifest backup,
            Instant now,
            Set<String> requiredByRetainedRestorePoints,
            Set<String> lastKnownGoodBackupIds) {

        if (backup.protectedAt(now)) {
            return ExpiryDecision.RETAIN_PROTECTED;
        }
        if (!backup.uploadedAndVerified()) {
            return ExpiryDecision.INVESTIGATE_UNVERIFIED;
        }
        if (requiredByRetainedRestorePoints.contains(
                backup.backupId())) {
            return ExpiryDecision.RETAIN_DEPENDENCY;
        }
        if (lastKnownGoodBackupIds.contains(backup.backupId())) {
            return ExpiryDecision.RETAIN_LAST_GOOD;
        }
        return ExpiryDecision.ELIGIBLE_FOR_REVIEW;
    }
}
~~~

### 40.1. Dependency Sets Must Be Computed Accurately

`requiredByRetainedRestorePoints` must come from a catalog inspecting the full full/incremental/PITR graph. If the graph is wrong, this planner cannot detect missing protections on its own.

### 40.2. Intentionally Has No `delete` Method

This code deliberately omits deletion. Deletes require approvals, revalidation, IAM/repository guardrails, auditing, and vendor support.

### 40.3. Unknown State Must Fail Closed

In production implementations, if the catalog/dependency service is unreachable, abort cleanup planning—never treat unknown as dependency-free.

### 40.4. Retention and Immutability Are Two Layers

A backup may exceed nominal retention while still locked by storage immutability; cleanup policies must honor both.

## 41. JUnit: Guarding Retention and Dependencies

Illustrative unit tests for planner logic:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.time.Instant;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

final class RetentionPlannerTest {
    private final RetentionPlanner planner =
        new RetentionPlanner();
    private final Instant now =
        Instant.parse("2026-11-14T00:00:00Z");

    private BackupManifest backup(
            boolean legalHold, Instant immutableUntil) {
        return new BackupManifest(
            "full-100",
            "orders-cluster",
            "backup-repo-a",
            Instant.parse("2026-10-01T00:00:00Z"),
            Instant.parse("2026-10-01T01:00:00Z"),
            BackupManifest.BackupKind.FULL,
            List.of(),
            Instant.parse("2026-11-01T00:00:00Z"),
            immutableUntil,
            legalHold,
            true,
            true
        );
    }

    @Test
    void legalHoldPreventsExpiry() {
        var b = backup(true,
            Instant.parse("2026-10-01T00:00:00Z"));
        assertEquals(ExpiryDecision.RETAIN_PROTECTED,
            planner.evaluate(b, now, Set.of(), Set.of()));
    }

    @Test
    void retainedIncrementalKeepsItsBase() {
        var b = backup(false,
            Instant.parse("2026-10-01T00:00:00Z"));
        assertEquals(ExpiryDecision.RETAIN_DEPENDENCY,
            planner.evaluate(
                b, now, Set.of("full-100"), Set.of()
            ));
    }
}
~~~

### 41.1. These Are Unit Tests, Not Backup-System Verification

They test Java policy logic only; they do not verify Object Lock, chain metadata, or cloud restorability.

### 41.2. Test Repository Contracts

In an authorized test environment, verify production accounts **cannot delete** locked backups and only backup operators can read/restore within scope.

### 41.3. Test Races and Faults

Simulate unavailable catalogs, new incrementals starting mid-cleanup, lost ACKs after delete APIs, disabled keys, incomplete uploads, and restore timeouts.

## 42. Restore Drills: Simulate the Actual Disaster

A drill must begin with clear assumptions of "what was lost":

~~~text
Scenario:
    Production account unavailable.

Allowed:
    Recovery admin identity in separate account.
    Remote immutable backup repository.
    Independent backup catalog and encryption keys.

Not allowed:
    Existing production VMs, source volumes, source secrets.
~~~

### 42.1. Provision a Clean Environment

Provision clusters/VMs/networks/security in a permitted region without touching live serving infrastructure.

### 42.2. Select the Restore Point

Pick a timestamp prior to logical errors or fresh enough for RPO, based on verified manifests/earliest restorable timestamps.

### 42.3. Restore Metadata

Recreate/restore collections/tables, indexes, users/roles, encryption refs, TTL configs, service endpoints, schema versions, and replication topology.

### 42.4. Check Domain Correctness

Verify per-tenant Order counts, checksums, payment/idempotency records, and application-managed referential invariants—not just DB ping success.

### 42.5. Measure Real Elapsed Time

Record each milestone: detection, decision, download, replay, verification, traffic cutover, and user-facing functionality. Compare against RTO.

## 43. Cross-Tenant and Downstream Reconciliation During Restore

### 43.1. Source Recovery Point Mismatches Downstream

Kafka consumers, search projections, or payment services may have processed events **after** the NoSQL restore point. Launching the app immediately leaves divergent state.

### 43.2. Block Duplicate Side Effects

Restoring can resurface old outbox events; consumers need stable event IDs, idempotent effects, and replay policies to avoid double charges/emails.

### 43.3. Safe Per-Tenant Restores

Never replace an entire live cluster with an old snapshot just to fix one tenant. Restore in isolation, extract required data/versions, verify tenant scope, and merge under control.

### 43.4. Post-Restore-Point Deltas

If writes arrived after the backup point, decide whether to reconcile, replay, or run compensating workflows. A "technically valid" backup alone may not close business gaps.

### 43.5. Audit Decisions

Document which orders/payments were restored, discarded, replayed, compensated, and who approved them.

## 44. Runbook: Single Node Loss

### 44.1. Objective

Restore availability and replica counts without losing acknowledged writes per durability contract.

### 44.2. Inspect Surviving Sources

Check cluster quorum, leader elections, replica lag, backup state, and disk pressure; avoid hastily restoring old backups if replica repair suffices.

### 44.3. Engine-Specific Steps

Use supported node-replacement/replica-rebuild procedures. Never copy data directories from live nodes if the engine forbids it.

### 44.4. When Backups Are Needed

Select the right point, combine change history/replay, verify remote repository access, and confirm failover safety.

### 44.5. Takeaway

Replication handles rapid node-loss recovery, whereas offsite backups protect against larger correlated failures.

## 45. Runbook: Accidental Deletion of Millions of Records

### 45.1. Rapid Containment

Record the mistake timestamp, command IDs/query shapes, and affected collections/tenants; consider pausing further mutations via safe admission control.

### 45.2. Pick a Restore Point Before the Delete

Check earliest restorable points/PITR and consistency—never pick the "latest" copy if it already contains the delete.

### 45.3. Restore in Isolation First

Restore the backup to a separate cluster, inspect Orders needing rescue, and plan selective merges or cutover.

### 45.4. Do Not Forget Valid Post-Error Writes

Rolling back the entire database erases valid transactions confirmed after the event. Plan reconciliation/merging and get business sign-off.

### 45.5. Post-Incident Review

Harden bulk-delete guardrails, permissions, version checks, change reviews, and retention for late-discovered errors.

## 46. Runbook: Region Outage

### 46.1. Check Objectives and Scope

Region A is down—does data exist in region B? Are standby replicas, backup stores, and keys present? RPO/RTO for failover differ from restoring from scratch.

### 46.2. Switch Deployment Domain

Provision compute/DB/networking/identities in an authorized region; check DNS/routing and data residency before cutover.

### 46.3. Use Backups When Replicas Fall Short

If replicas are also lost or untrustworthy, restore from the offsite repository with manifests and log history.

### 46.4. Define Split-Brain Prevention

If A recovers while B is accepting writes, enforce authoritative ownership/fencing and conflict-resolution protocols. Backups do not resolve concurrent dual-region writes.

### 46.5. Test Ahead of Time

Measure network provisioning, retrieval, permission/key access, and rebuild durations—do not merely check that region B holds backup objects.

## 47. Runbook: Production Account Compromise

### 47.1. Distrust the Compromised Source

Attackers may alter data, disable monitoring, delete versions, or plant backdoors. Preserve evidence and operate solely from independent recovery identities.

### 47.2. Safeguard the Repository

Inspect immutable retention, legal holds, delete permissions, backup catalogs, and key management from a separate security domain.

### 47.3. Select a Clean Restore Point

Analyze from compromise time to detection time; the newest copy may already hold tampered data or backdoored code.

### 47.4. Restore in a Clean Account

Never carry over compromised credentials/IAM configs. Rotate secrets and verify application artifact integrity.

### 47.5. Rehearse Real Access

A "cross-account" copy fails if keys or catalogs still require authenticating through the locked-out production account.

## 48. Minimum Dashboard for Retention and Offsite Protection

| Metric | Question to Answer |
|---|---|
| `lastBackupCompletedAt` | When did the latest backup truly finish? |
| `latestConsistentDataAt` | What is the newest protected data point? |
| `earliestRestorableAt` | How far back can we roll back? |
| `backupUploadLag` | Have captures reached offsite storage? |
| `backupVerificationFailures` | Are manifests/checksums failing? |
| `lastRestoreTestAt` | When was the last restore test? |
| `restoreDurationP95` | Is practical RTO healthy? |
| `immutableProtectedCopies` | How many copies sit under locks? |
| `unprotectedCopyCount` | Are any copies easily deletable? |
| `backupCrossRegionAge` | How fresh is the cross-region copy? |
| `backupCrossAccountAge` | How fresh is the cross-account copy? |
| `retentionChainGaps` | Are required recovery chains missing links? |
| `keyAccessCheck` | Can recovery roles still decrypt? |
| `repositoryCost` | Capacity/cost per tier? |
| `snapshotLocalDiskBytes` | Is local staging piling up? |

### 48.1. Alert on Protected Data Freshness

If a job reports `SUCCESS` while cross-region copying failed, out-of-domain protection falls behind. Alert on `latestOffsiteVerifiedConsistentAt`.

### 48.2. Restore Test Age

Daily backups with 12 months since the last restore test leave a verification blind spot. Track every database/schema/region recovery path.

### 48.3. Destructive Privileges Are Metrics Too

Review identities able to delete, shorten retention, or disable keys. Permission drift can break your threat model without showing up in storage metrics.

### 48.4. Never Emit Unbounded `backupId` Metric Labels

Keep detailed IDs in catalogs/audits; aggregate metrics by product, repo, region, tier, and outcome.

## 49. Service-Level Policy as the Decision Source

A policy can be drafted in YAML for review/validation (**not a default cloud-provider format**):

~~~yaml
service: "order-service"
database: "nosql-order-store"
owner: "data-platform-team"

objectives:
  nodeFailure:
    rpo: "<approved target>"
    rto: "<approved target>"
  accidentalDeletion:
    rpo: "<approved target>"
    rto: "<approved target>"
    detectionWindow: "<days>"
  regionLoss:
    rpo: "<approved target>"
    rto: "<approved target>"
  accountCompromise:
    cleanRestoreRequired: true

retention:
  pitRWindow: "<supported verified window>"
  hourly: "<count/days>"
  daily: "<count/days>"
  weekly: "<count/weeks>"
  monthly: "<count/months>"
  legalHoldAware: true
  chainDependencyAware: true

placement:
  primaryRegion: "<region>"
  fastRestoreRepository: "<repository ID>"
  offsiteRegion: "<permitted region>"
  protectedBackupAccount: "<separate security boundary>"
  physicalOfflineCopy: "<if required>"
  requiredResidency: "<data residency rules>"

protection:
  immutableRetention: "<duration/mode>"
  encryptionAtRest: required
  encryptionInTransit: required
  keyReference: "<managed key identifier>"
  keyRecoveryIndependentOfProduction: true
  productionIdentityCanDeleteBackups: false
  adminChangesRequireApproval: true

verification:
  uploadManifest: required
  checksums: required
  catalogReplication: required
  restoreDrillFrequency: "<interval>"
  cleanAccountRestoreDrill: "<cadence>"
  assertBusinessInvariants: required

operations:
  cleanupMode: "dry-run then approved vendor API"
  alertOnOffsiteProtectionLag: true
  alertOnRestoreChainGaps: true
  alertOnMissingKeys: true
  auditChanges: true
~~~

### 49.1. Do Not Fill In Arbitrary Numbers

Objectives must be agreed upon across business, security, and operations, and measured on the exact product/version/topology.

### 49.2. RPO/RTO Should Vary by Failure Scenario

Node failover takes minutes; account compromise demands clean environments and identity resets, taking longer. Never apply one number to every failure.

### 49.3. Retention Is More Than One Setting

Base snapshots, incremental history, PITR logs, immutable backups, catalogs, and keys must align. A single `retentionDays` field in a cloud console is never enough.

## 50. Decision Review Matrix

| Need | With Local Snapshots Only | What Must Be Added |
|---|---|---|
| Defend accidental deletes | Can roll back if snapshot precedes error | PITR/retention covering detection window |
| Survive volume loss | Snapshot may be lost | Repository outside volume/node |
| Survive AZ loss | Can be lost together | Cross-AZ/region placement per policy |
| Survive region outage | Insufficient if same region | Cross-region copy/standby + tested restore |
| Survive account compromise | Shared IAM easily wiped | Cross-account IAM/immutability/offline |
| Survive key deletion | Undecryptable | Independent key lifecycle and recovery |
| Meet short RTO | Local restores can be fast | Fast tier, pre-provisioning, practiced runbooks |
| Recover data deleted 2 months ago | Impossible with 7-day retention | Long-tail points/event/audit strategy |
| Tenant data residency | Arbitrary offsite copies violate contracts | Permitted-domain/region-local independence |
| Prove backups work | Snapshot count is insufficient | End-to-end restore drills and invariants |

## 51. Common Mistakes

### "Three replicas equal three backups"

False. Replicas receive accidental deletes/corruption together and share account/region failures.

### "A snapshot on another disk is independent enough"

Not when the host, account, or region defines the target failure domain.

### "Backing up to another region stops ransomware"

Not if production credentials can delete across both regions.

### "Versioning means nobody can delete"

False if roles hold permanent-delete rights across versions or keys are destroyed.

### "Object Lock protects against unauthorized reads too"

No. You still need IAM, encryption, and key access controls.

### "90-day retention means 90-day PITR"

Not if restore points are sparse or log history has gaps.

### "Daily backups give a 15-minute RPO"

Not without durable change capture at the required granularity.

### "Green backup means restorable"

Not if manifests, encryption keys, engine compatibility, or restore tests are missing.

### "Immutable backups don't need restore tests"

False. You can immutably lock a corrupted or inconsistent copy.

### "Just delete full baselines older than 30 days"

Wrong if newer incrementals still depend on those bases.

### "Keep every backup forever"

Unsuitable for cost, privacy, legal-hold boundaries, and key management.

### "Deleting a user in primary automatically deletes them from all backups"

No. Erasure/retention policies and deletion replay at restore time are required.

### "A farther backup is always better"

Not if retrieval latency breaks RTO or violates data residency.

### "RPO/RTO are default properties of the database"

No. They are service/failure-scenario targets driven by backups, networks, apps, and operations.

### "One node's backup suffices for a sharded cluster"

Does not guarantee completeness and consistency across shards/transactions.

### "CDC/Kafka has every event, so no backups needed"

False when retention/compaction, event payloads, or global consistency cannot rebuild state.

### "A separate account guarantees total independence"

Not if a central admin, key, and recovery identity can be compromised together.

### "Cross-country backups are always best practice"

Not when contracts, laws, or residency forbid it. Separate failure domains within permitted boundaries.

### "Restoring the DB finishes recovery"

Not if indexes, outbox events, payment states, and downstream projections diverge.

### "Deleting backups to cut costs is a simple storage task"

Not when dependency chains, WORM/legal holds, and last-known-good points exist.

## 52. Backup Policy Review Checklist

1. Is data classified by **business criticality**?
2. Are **RPO/RTO defined per failure type**?
3. Is **detection delay** factored in for logical corruption/deletion?
4. Does the backup schedule meet required recovery granularity?
5. Is PITR enabled with measured **earliest restorable points**?
6. Is the full/incremental/log dependency graph tracked?
7. Are base backups protected from deletion while dependents remain?
8. Do copies exist **outside volume/node/AZ/region** per threat model?
9. Do backup copies exist outside **production IAM/accounts** when needed?
10. Are production runtimes blocked from deleting backups?
11. Is there an immutable/offline tier with appropriate retention?
12. Are object versioning and object locks clearly distinguished?
13. Is encryption in transit/at rest configured and verified?
14. Are recovery keys independent of production failures?
15. Are inventories, manifests, checksums, and durable backup catalogs maintained?
16. Do backup targets obey permitted data residency?
17. Are tenant-specific retention and erasure requests handled?
18. Is local backup staging cleaned safely only after verification?
19. Are restores tested for sharded/multi-node topologies?
20. Are restores tested into **clean accounts/regions**?
21. Are data correctness, indexes, permissions, and keys verified?
22. Has **end-to-end RTO** been measured at realistic data volumes?
23. Are replay/outbox/downstream side effects handled on restore?
24. Do alerts fire when offsite copies or restore verifications go stale?
25. Are repository storage/costs and immutable retention forecasted?
26. Are dry runs, approvals, and supported cleanup APIs enforced?
27. Are legal holds and exception approvals tracked?
28. Are break-glass privileges drilled and audited?
29. Is there a contingency plan if backup jobs/metadata fail or keys are lost?
30. Does the policy have an owner, regular reviews, and post-incident updates?

## 53. Practical Exercises

### Exercise 1 — Replicas and Backups

A cluster has three replicas; an admin accidentally drops a collection and the command replicates. Why can't replicas roll it back? Design a time-independent backup copy.

### Exercise 2 — Retention Sizing

Data errors may go unnoticed for 21 days while the company keeps 7 days of backups. Identify the risk and choose minimum retention from the detection window.

### Exercise 3 — Frequency vs. Retention

Compare two policies: one snapshot/day kept 90 days vs. one snapshot/hour kept 48 hours. Which has finer recovery granularity? Which better handles late-discovered bugs?

### Exercise 4 — PITR

Snapshot at 01:00, complete log history through 16:00, need to restore 13:45. List consistency/chain conditions that must hold.

### Exercise 5 — RPO/RTO

Orders require a 15-minute RPO and 2-hour RTO. Design baseline snapshots/change history, offsite storage, and restore tests to prove objectives.

### Exercise 6 — Failure Domains

Do three backups on three disks of the same VM survive host loss, region outages, and admin compromise? Sketch the failure-domain hierarchy.

### Exercise 7 — Cross-Region, Same Account

Backups sit in region B while the same production IAM role holds delete rights. Analyze resilience against region outages vs. account compromise separately.

### Exercise 8 — Cross-Account

Design a backup account with writer/deleter/recovery roles and key permissions so production runtimes cannot delete backups.

### Exercise 9 — 3-2-1-1-0

Propose an architecture satisfying the heuristic for Order data, explaining which layer guards against node loss, region outages, ransomware, and restore failures.

### Exercise 10 — WORM

Compare object versioning, immutable retention, and legal holds. What operations do they block, and what risks remain?

### Exercise 11 — Key Loss

A backup is retained for 5 years while its key is deleted after 1 year. Why is the copy useless? Design a key-lifecycle policy.

### Exercise 12 — Offline Copies

An offline copy is produced weekly. Describe benefits, RPO trade-offs, key protection, and periodic verification.

### Exercise 13 — GFS

Design retention for 48-hour hourly, 30-day daily, 12-week weekly, and 12-month monthly tiers. Distinguish restore points from chain dependencies.

### Exercise 14 — Incremental Baselines

F0 is a 45-day-old full; I2 is a retained incremental. May F0 be deleted under a 30-day policy? What must the catalog prove?

### Exercise 15 — Synthetic Fulls

When chains grow too long and slow restores, explain creating a fresh base via supported tooling and what to verify before pruning the old chain.

### Exercise 16 — Manifests

Design a manifest schema containing ID, source version, `consistentAt`, `parentBackupIds`, checksums, repository/region, `retentionUntil`, `keyRef`, and verification status.

### Exercise 17 — Partial Uploads

A backup job uploads 99/100 objects, crashes, yet returns exit code 0. What must be verified before the catalog marks the backup usable?

### Exercise 18 — Restore Drills

Plan recovering NoSQL into a new region/account—covering keys, schemas, indexes, checksums, query accuracy, traffic cutover, and RTO measurement.

### Exercise 19 — Cross-Tenant Restores

Tenant A was mistakenly deleted while tenants B/C have valid new writes. Why does full-cluster rollback lose data? Design an isolated restore and selective merge.

### Exercise 20 — Erasure Requests

A user requests data erasure while immutable backups remain for 90 days. Distinguish privacy goals, legal retention, access restrictions, and deletion replay on restore.

### Exercise 21 — Residency

A tenant restricts data to one country. How do you design offsite placement outside the source failure domain **yet inside permitted borders**?

### Exercise 22 — MongoDB

A replica set has secondary lag, a short oplog window, and same-region backups. Design improvements for retention/PITR, replication catch-up, and offsite copies.

### Exercise 23 — Cassandra

Node hard-link snapshots failed to upload due to an exporter bug. Why is cleaning local snapshots before verified upload dangerous?

### Exercise 24 — Redis

Redis runs AOF and RDB on the same volume holding valuable session state. Does this satisfy offsite requirements? Propose a backup path.

### Exercise 25 — DynamoDB

Distinguish on-demand backups, PITR, and cross-region/account copies per service capabilities. List components beyond table items that must be restored.

### Exercise 26 — Cosmos DB

An account spans multiple read regions; an operator calls that a backup. Explain how replication and backups differ, reviewing supported continuous/periodic policies.

### Exercise 27 — Elasticsearch

A repository uses incremental shared segments; an admin plans a storage lifecycle deleting objects older than 30 days. Why can that break retained snapshots?

### Exercise 28 — CDC

A Kafka topic retains 7 days and events lack full documents. Can it act as a backup if the NoSQL source is lost after 30 days? Identify missing assumptions.

### Exercise 29 — Cost

Estimate costs for 5 TB of backups across two storage tiers, egress, retrieval, and restore drills. Explain why GB-month pricing alone is insufficient.

### Exercise 30 — Network RTO

5 TB must download over 500 MB/s effective bandwidth. Estimate download time, then list subsequent steps making actual RTO larger.

### Exercise 31 — Java Policy

Write JUnit tests for `RetentionPlanner` covering `legalHold`, `immutableUntil`, dependencies, `lastKnownGood`, and unverified upload states.

### Exercise 32 — Cleanup Race Conditions

A new incremental starts after a dry run and before deleting an old full. Design revalidation and appropriate locking/transactions.

### Exercise 33 — Account Compromise

Production is breached; backups sit in a separate account yet share a KMS key managed from production. Redesign key and admin trust.

### Exercise 34 — Region Outages

A cluster needs recovery within 2 hours while 10 TB sits in an archive class with 12-hour retrieval. Propose fast tiers/standbys or objective trade-offs.

### Exercise 35 — Deletion Replay

Restoring a 30-day-old snapshot brings back deleted users. Design a deletion ledger/reconciliation enforcing policy erasure post-restore.

### Exercise 36 — Dashboard

Choose 12 metrics catching expired backups, offsite lag, restore failures, key access issues, and retention chain gaps; assign alert owners.

### Exercise 37 — Flawed Policy Review

A policy states: "We have 3 replicas so we need no backups; snapshots stay 365 days in the production account and admins can delete any copy; no restore tests yet, though jobs report SUCCESS." Identify every flaw and rewrite it.

### Exercise 38 — Capstone Scenario

Design a policy for a Java order service using a MongoDB source, Kafka outbox, Redis cache, and object-storage backups: per-scenario RPO/RTO, full/incremental/PITR, physical and logical placement, IAM/keys, immutable retention, cleanup approvals, restore drills, and event-replay handling.

---

**Conclusion:** A NoSQL backup policy must jointly design **retention duration**, **storage placement**, and **copy protection**. Retention must reach past late error-discovery windows and keep full/incremental/PITR dependencies intact; backup frequency and recovery granularity must fit RPO, while restore processes and transfer speeds must meet RTO. Storing copies outside the failure domain means more than "another folder": separate volumes, nodes, AZs, regions, and—when needed—**accounts, IAM, encryption keys, backup catalogs, and control planes**. Replication provides availability rather than historical backups; immutability/WORM/offline copies curb destruction without replacing access controls, integrity verification, and restore drills. **Treat a backup as trustworthy protection only after defining which failures it survives, which point in time it recovers, and proving a restore procedure works.**
