# Distinguishing Replication, Snapshots, and Independent Backups

## 1. Three Copies of Data Are Not Necessarily a Backup

A company operates an ordering application built with Java and NoSQL. The database cluster has three replicas spread across three availability zones. The engineering team believes the data is safe because "there are still two copies if one node dies."

At 10:00, an accidental delete command targeting all orders belonging to tenant T17 is executed by an account with write permissions. The delete command is valid under the database protocol and replicates to all three replicas. By 10:02, all three copies respond that tenant T17's orders no longer exist.

The three replicas performed **their exact job**: keeping copies in sync and ensuring the application could continue reading/writing if a node failed. However, they did not preserve **the state prior to the accidental delete**.

A second scenario: the NoSQL cluster takes periodic snapshots on the same storage system. An administrative account is compromised, and the attacker deletes both the database and the snapshots. Snapshots existed, yet they were not isolated from the same failure domain and the same delete permissions.

These two incidents illustrate three very different mechanisms:

1. **Replication:** maintains live copies for availability, read scaling, and/or node fault tolerance.
2. **Snapshot:** records data or storage state at a specific point in time for recovery, cloning, or testing.
3. **Independent backup:** a copy with a recovery, retention, and isolation policy strong enough to remain usable when errors propagate or the source is compromised.

A snapshot can become part of an independent backup strategy, **but not every snapshot is independent**. A backup can be based on snapshots, logs/archives, or engine-specific exports, **but not every replica is a backup**.

This lesson, part of the **NoSQL Database** module under the **Backup and Recovery** chapter, explains these boundaries through practical examples, operational procedures, and design exercises.

### Learning Objectives

After this lesson, you can:

- Properly distinguish replication, snapshots, backups, and point-in-time recovery (PITR).
- Explain why replication propagates accidental deletes, corrupt data, and attacker mutations.
- Distinguish crash-consistent from application-consistent and transaction-consistent snapshots.
- Design backups that survive cluster failure domains, administrative account compromise, Region outages, and ransomware under a threat model.
- Calculate and apply RPO/RTO rather than merely looking at replica counts or snapshot frequency.
- Understand full/incremental/differential backups, WAL/oplog/commitlog archival, and retention.
- Know the limitations, selection criteria, and verification methods for backup features in MongoDB, Cassandra/ScyllaDB, DynamoDB, Redis, and Elasticsearch/OpenSearch.
- Build a restore runbook for a Java/NoSQL application with indexes, caches, search projections, CDC, and side effects.
- Measure success by **restoring accurate data, to the right point in time, within the required timeframe**, rather than merely seeing a backup job report success.

## 2. Concise Yet Precise Definitions

| Mechanism | What Does It Primarily Protect Against? | Retains History on Accidental Delete? | Independent from Source System? |
|---|---|---|---|
| Replication | Node/AZ failure, read availability, durability depending on acknowledgment mode | Usually not: valid deletes propagate | Not by default |
| Snapshot | State at a point in time or checkpoint | Yes, if a pre-error snapshot remains usable | Not by default |
| Independent backup | Recoverability when the source or shared admin credentials can no longer be trusted | Yes, if retention/coverage meet requirements | Must be explicitly designed and verified |
| PITR | Recovery to a valid point in time within a supported window | Yes, within the PITR window | Depends on where base backups and logs are stored |
| CDC/event log | Emits changes for consumers/projections | Can only assist if logs are complete and recovery is controlled | Not by default |
| Geo-replication | Maintains a copy in another geographic location | Accidental deletes can still propagate to the other Region | Different location does not guarantee different control plane/permissions |

"Not by default" is the core point. Depending on the system and configuration, a managed database may offer independent backups as a separate feature; read the exact contract and retention terms of that feature.

### 2.1. Replication Is Live State

Replicas typically receive or reach consensus on **new changes**. They keep the cluster serving requests when components fail; they are not designed by default as an immutable historical archive.

### 2.2. A Snapshot Is a Data Point in Time

A snapshot captures state that can be held at time t0. If stored durably and with proper consistency, it can be used to create a clone or serve as a restore baseline. However, snapshots on the same volume/account can be deleted or encrypted alongside the source by an attacker.

### 2.3. A Backup Is a Recovery Capability

A backup must include the data, metadata, required keys/dependencies, and a verified restore procedure. A copied file that exists on disk but cannot be decrypted, lacks schema context, or fails checksum verification does not meet the goal.

### 2.4. Recovery Is Not the Same as Failover

Failover shifts traffic to an available replica. Restore returns the system to a usable state from snapshots/backups/logs and usually requires deciding how to handle mutations that occurred after the recovery point.

## 3. Three-Layer Protection Diagram

~~~mermaid
flowchart TD
    A["Application / Java services"] --> P["NoSQL primary / partition leaders"]
    P --> R1["Replica 1 / AZ B"]
    P --> R2["Replica 2 / AZ C"]
    P --> S["Consistent snapshot at t0"]
    S --> B["Independent backup repository"]
    L["Write-ahead / operation logs"] --> B
    B --> V["Independent validation / restore environment"]
    V --> X["Recovered dataset"]
    N["Shared admin credentials"] -. risk .-> P
    N -. risk if not separated .-> S
~~~

The arrows represent a conceptual model; **they do not imply every engine has a single primary or that every snapshot reads directly from a primary**. DynamoDB is a managed service, and Cassandra uses a different replica/consistency model from MongoDB; specific strategies must follow the engine.

### 3.1. Three Layers Answer Three Questions

- Replica: "If a node/zone fails, who continues serving?"
- Snapshot: "What was the data at time t0?"
- Independent backup: "If the source, admin credentials, or location are lost or compromised, do we still have a trustworthy copy to recover from?"

### 3.2. A System May Need All Three

For critical business operations, replication provides day-to-day availability; snapshots/logs create recovery points; and permission- and location-isolated backups protect against correlated failures.

### 3.3. Not Necessarily Three Separate Products

A managed service may bundle several of these mechanisms under the hood. What matters is proving the protection objectives are met, not just counting feature names on a pricing page.

## 4. Incident Types to Distinguish

| Incident | Replication | In-Cluster Snapshot | Independent Backup |
|---|---|---|---|
| Single disk/node failure | Usually tolerates failure if enough replicas exist | May assist | Assists if rebuild is required |
| Loss of an availability zone | Depends on placement/quorum | Depends on snapshot storage | Depends on storage location |
| Accidental DELETE command | Usually propagates the delete | Helps only if a pre-delete point remains | Helps if an old-enough point exists |
| Bad UPDATE due to bug | Usually propagates the bad value | Can restore an earlier point | Can restore/reconcile |
| Ransomware with DB access | Replicas may be destroyed together | May be deleted with same credentials | Needs immutable/isolated policy |
| Admin account compromise | Replicas are not an IAM boundary | May be deleted together | Separating principals/accounts reduces risk |
| Region outage | Only if placed/replicated far enough | In-Region snapshots may be inaccessible | Cross-Region per required RTO |
| Faulty schema migration | Usually propagates | May have pre-migration snapshot | Backup + restore drill aids data rollback |
| Lost encryption key | Replicas still hold unreadable ciphertext | Same for snapshots | Backups need a key-access/retention plan |
| Storage/driver corruption | May or may not propagate depending on bug | Snapshot may already contain corruption | Needs multiple points + integrity checks |

**Never mark a cell as "guaranteed" without knowing the replication topology, consistency settings, snapshot semantics, retention, and delete permissions of your system.**

## 5. Why Doesn't Replication Replace Backups?

### 5.1. Replication Propagates Both Valid and Erroneous Writes

~~~text
t0: Order O101 exists.
t1: Admin script DELETEs O101 (by mistake).
t2: Replication applies the DELETE on replicas.
t3: Every replica agrees that O101 no longer exists.
~~~

This is not a replication bug. It is maintaining the cluster in a new state consistent with committed mutations.

### 5.2. Corrupted Application State Still Replicates

If code erroneously updates `priceMinor=0` for millions of products and commits successfully, replicas distribute the bad data very quickly. Replication "syncs mistakes" just as fast as valid changes.

### 5.3. Replication Lag Is Not a Backup Strategy

A replica lagging by a few seconds might accidentally still hold old data, but relying on it for recovery is risky: the replica can catch up at any moment, lacks a consistent snapshot, and may not preserve transaction boundaries.

### 5.4. Counting Replicas Does Not Measure Accidental-Delete Recoverability

`RF=3` describes three copies per the engine's placement/consistency rules; it does not mean you can rewind to 09:59 after a delete at 10:00.

### 5.5. Replication Improves Durability but Not Historical Protection

Quorum/majority acknowledgment can reduce certain write-loss risks on node failure, **but it is not a defense against valid-yet-mistaken delete commands**.

## 6. Synchronous, Asynchronous Replication, and Failure Scope

### 6.1. Synchronous/Quorum Acknowledgment

Clients may wait for a number of replicas/quorum to acknowledge per protocol. Once ACKed, durability against certain failures may exceed a single-node ACK, though exact guarantees depend on the engine.

### 6.2. Asynchronous Replication

Replicas receive writes after the primary; on failover there can be replication lag, and writes ACKed under weak settings may be lost or temporarily unseen.

### 6.3. Replication Can Span Regions

Geo-replication helps with Region failures, yet accidental deletes or attacker mutations can still propagate across Regions.

### 6.4. A Replica Is Not an Immutable Point-in-Time Copy

Replicas continuously receive writes. You cannot pick "the state at 09:45" on a live replica later in the day unless the system separately provides history/PITR.

### 6.5. Failure Domains

Two replicas on two nodes in the same rack do not survive a rack failure like two replicas in two AZs; two Regions in the same cloud account and IAM admin are likewise not independent for deletion permissions.

## 7. What Is a Snapshot—and What Is It Not?

A snapshot can be:

- **Storage-level snapshot:** copy-on-write or block/storage-level mechanism at a point in time.
- **Database-level snapshot:** the engine produces a consistent data image according to its mechanism.
- **Logical export/dump:** an export of records/schema in a re-importable format, which may not be "instantaneous" if reading takes time.
- **Managed point-in-time snapshot:** a service builds a copy at a selected point from a base + change logs.

Do not lump all of these together as "zipping the database folder."

### 7.1. Snapshots Are Not Automatically Independent

A snapshot in the same account/Region as the cluster can be deleted alongside the cluster if admin credentials are compromised, even if stored on separate storage.

### 7.2. Snapshots Can Be Cheap via Copy-on-Write

Some storage snapshots share blocks and only store changed blocks; a "100 GB snapshot" does not necessarily copy 100 GB immediately. However, as the source changes or deletes data, storage usage and costs grow.

### 7.3. Snapshots May Require Engine Coordination

Directly copying database files while the engine is writing can yield an inconsistent set of files unless an official snapshot/backup protocol is used.

### 7.4. "Snapshot Succeeded" Does Not Prove Restorability

You must test restoring into an independent environment and verify record counts, indexes, permissions, encryption keys, and application readability.

### 7.5. A Snapshot Can Be One Component of a Backup

When snapshots are exported/copied to a sufficiently isolated repository, kept across multiple versions, checksummed, and restore-tested, they become a vital part of a backup system.

## 8. Crash-Consistent, Application-Consistent, Transaction-Consistent

### 8.1. Crash-Consistent

An image equivalent to "the machine suddenly lost power at that instant"; after restore, the database relies on its journal/WAL/commitlog for recovery, **provided all required files and logs are included in the image**.

### 8.2. Application-Consistent

The application/database guarantees the data at the snapshot point is valid for business logic—for example, completing or quiescing certain writes, snapshotting across dependent stores, or recording checkpoints/watermarks.

### 8.3. Transaction-Consistent

No half-transaction states appear: a committed multi-document transaction is visible in full, and uncommitted transactions are absent. This capability must be guaranteed by the engine and snapshot mechanism.

### 8.4. Multi-Volume Crash Consistency

Snapshotting the data volume at 10:00:01 while snapshotting the journal volume at 09:59:59 can miss recovery records. If multiple volumes are involved, use a mechanism consistent across volumes or a supported quiesce procedure.

### 8.5. Cross-Service Consistency Is Even Harder

Order DB may contain `OrderCreated` while Inventory DB has not yet reserved stock at the snapshot point; an `IN_PROGRESS` Saga can be a valid state if the recovery workflow resumes it. Do not expect individual database snapshots to automatically form an ACID transaction across services.

## 9. Along Which Dimensions Is an Independent Backup Independent?

Independence means more than "storing in a different bucket."

### 9.1. Delete Permissions and Accounts

If the same principal can delete both source and backup, one credential compromise destroys both. Separate backup-writer, backup-reader, recovery-operator, and retention-manager roles.

### 9.2. Storage/Region

Place backups in separate storage/Regions when RTO/RPO and threat models require surviving Region outages. However, cross-Region copies may still share an organization admin or key hierarchy.

### 9.3. Immutable Retention

WORM/Object Lock or supported immutable retention mechanisms can prevent deleting or modifying backups during the lock period, even by highly privileged accounts. Effectiveness depends on mode, provider, policy, and whether retention policies can be shortened.

### 9.4. Credential Separation

Production applications only need to write or trigger backups, rarely to delete backup history. Recovery roles should be granted through a controlled workflow.

### 9.5. Logical Separation

Backups retain multiple historical points, carry manifests/checksums, and do not automatically propagate "deleted at source means immediately deleted from older copies" under replication semantics.

### 9.6. Key Independence

Encrypted backups need valid keys and a recovery plan when production IAM/key access is unavailable. A backup encryption key residing in the same compromised account can be a single point of failure.

### 9.7. Restore Independence

If restoring requires a service account or cluster that has been destroyed, the backup is not truly recoverable. Tests must demonstrate building a new environment using maintained permissions and tooling.

## 10. Data Layers to Include in a Backup Plan

A NoSQL system consists of more than documents:

~~~text
Canonical data
  + schema / table definitions / indexes
  + auth roles / ACL / grants (restored per policy)
  + write-ahead/change logs for PITR
  + database configurations/topology metadata
  + version/feature compatibility
  + encrypted data key references and recovery permissions
  + backup manifest / checkpoints
  + application state (idempotency, outbox, pending workflows)
~~~

### 10.1. Not Everything Should Be Restored Verbatim

Production users/passwords/ACLs may not be appropriate to restore into staging or DR environments. Plan to rebind identities, reissue credentials, and avoid overly broad post-restore permissions.

### 10.2. Indexes Can Be Rebuilt, but Must Count Toward RTO

Some backups preserve index files; others restore data and rebuild indexes. When sizing recovery time, include index builds, shard rebalancing, cache warm-up, and validation.

### 10.3. Search/Caches Are Typically Projections

Redis caches and search indexes can be rebuilt from source if the RTO/cost is acceptable. However, Redis may also hold sessions/queues/authoritative counters; never assume Redis is purely a cache.

### 10.4. Service Boundaries

Order DB, Payment ledger, Inventory reservations, and outbox may require distinct restore/reconciliation ordering; backing up each DB individually does not guarantee the business workflow operates correctly.

## 11. RPO and RTO: Turning "We Have Backups" into Measurable Requirements

**RPO (Recovery Point Objective)** is the maximum time-based data loss acceptable to the business, measured from the time of the incident back to the recoverable state.

**RTO (Recovery Time Objective)** is the target time to restore the service/business capability within a defined scope after an incident is declared/recovery is triggered.

Example:

~~~text
Target RPO: 5 minutes
Target RTO: 60 minutes
~~~

These figures are merely examples; a payment system may require stricter targets than a catalog.

### 11.1. RPO Is Not Mechanically Equal to Backup Frequency

Hourly snapshots without change logs generally cannot promise a 5-minute RPO in the worst case. Combining base snapshots + continuous log archival can recover closer to the failure point, subject to archive lag, gaps, and retention.

### 11.2. RTO Covers More Than File Copy Speed

\[
RTO_\text{end-to-end}
\approx T_\text{detect}+T_\text{decide}+T_\text{provision}
+T_\text{restore}+T_\text{replay}+T_\text{validate}+T_\text{cutover}
\]

Phases may overlap; the formula is a planning framework, not a strict equality across every architecture.

### 11.3. Targets Differ from Measured Results

RPO/RTO on paper does not mean the system actually achieves them. Drill, record actual recovery points, and measure elapsed recovery times per failure scenario.

### 11.4. Set the Timeline Accurately

If an accidental delete occurs at 10:00:00 and the latest backup holds state as of 09:45:00, the data-loss window from the recovery point is 15 minutes, not counting writes between those points that may need separate recovery.

### 11.5. RTO by Minimum Useful Capability

A database responding to pings while search indexes remain unbuilt or the API has not received traffic does not necessarily meet business RTO. Define "recovered" by concrete capabilities.

## 12. Example: Calculating RPO and Choosing a Backup Schedule

Suppose:

~~~text
Full snapshot:        00:00 daily.
Incremental snapshot: every 6 hours.
Change logs:          archived near-continuously, up to 2 minutes lag.
Incident:             14:35.
~~~

### 12.1. With Only Full Snapshots

The closest point is 00:00; data from 00:00 until the incident risks needing reconstruction. Effective RPO on a daily schedule can approach 24 hours.

### 12.2. With the Latest Incremental at 12:00

Recover to 12:00; risk losing 2 hours 35 minutes of data without log replay.

### 12.3. With Continuous Log Archive Through 14:33

You can replay up to 14:33 if the snapshot/log chain is consistent and tooling supports it, leaving a data-loss window of roughly 2 minutes. You must verify **the log tail actually archived and restorability**.

### 12.4. Accidental Delete at 14:35

To avoid the bad DELETE, restoring to just before the delete (e.g., 14:34:59) may be preferable to restoring to the latest time. Identify the bad mutation, time precision, transaction boundaries, and differences between wall clocks and commit timestamps.

### 12.5. Two Different Objectives

A Region outage may call for recovering the latest state; logical corruption calls for recovering a state **prior to the corruption**. Same backup system, different target replay point.

## 13. Full, Incremental, and Differential Backups

### 13.1. Full Backup

Stores the entire data scope at the chosen point. Restores can be more direct, at the cost of storage/bandwidth and creation/copy time.

### 13.2. Incremental Backup

Stores only changes since the prior backup point per engine/provider mechanism. Restoring may require base + incremental chain or automatic synthesis by the service; losing one link can render subsequent restore points unusable.

### 13.3. Differential Backup

Stores changes relative to the baseline full backup. Restoring typically requires the full + latest differential. Not every NoSQL provider uses the same differential terminology or offers this feature.

### 13.4. Continuous Log-Based Backup

Archives WAL/oplog/commitlog or equivalent mechanisms for PITR. Adds requirements for log ordering, durability, gap detection, and replay to an appropriate timestamp/sequence.

### 13.5. Provider "Incremental" Snapshots

A managed snapshot may store changed blocks under the hood; that does not necessarily mean users manually manage chains like traditional incremental files. Read the restore contract rather than inferring from the word "incremental."

### 13.6. Chain Retention

Deleting a full base while keeping dependent incrementals can cause restores to fail. Retention logic must understand the dependency graph or rely on a service that manages chains properly.

## 14. Point-in-Time Recovery Is Not Just Picking a Time in the UI

PITR requires:

1. A valid baseline state.
2. A complete stream of recorded/archived changes across the recovery window.
3. Replayable ordering and transaction boundaries.
4. Tooling and metadata to identify valid stop points.
5. An environment and keys sufficient to read the data.

### 14.1. Oplog, WAL, and Commitlog Are Not Automatically Independent Backups

MongoDB's oplog, engine WALs, or Cassandra's commitlog exist for replication/recovery by design, with distinct retention and usage characteristics. **Live log files residing on the cluster do not automatically constitute a durable PITR archive.**

### 14.2. Log Gap Detection Is Essential

If a log range is missing, even if the snapshot and remaining logs report "success," replaying across a gap cannot guarantee consistency. Track contiguous sequences/offsets/LSNs/timestamps using supported mechanisms.

### 14.3. RPO Is Bounded by Archive Lag

If logs ship every 10 minutes, do not promise a 30-second RPO just because the engine has a WAL. The actual archived/recoverable watermark is what matters.

### 14.4. Restoring "Just Before the Delete"

Locate the operation via accessible audit/oplog metadata and pinpoint the position before the bad transaction/mutation. Do not pick a timestamp from a user's laptop clock assuming exact alignment with the database commit clock.

### 14.5. PITR and Transaction Consistency

If recovering mid-way through an uncommitted multi-statement transaction, the system must discard/roll back uncommitted changes per restore semantics. Do not stop replay at an arbitrary byte offset if tooling does not support it.

## 15. Snapshot Consistency Across Shards and Partitions

A distributed NoSQL cluster has distinct shards/partitions:

~~~text
Shard A snapshot at 10:00:00.
Shard B snapshot at 10:00:20.
Shard C snapshot at 10:00:45.
~~~

Combining three independent snapshots can produce a state that never logically existed across the cluster.

### 15.1. Money Transfer Example

~~~text
Shard A: debit account A at 10:00:10.
Shard B: credit account B at 10:00:11.
~~~

If Shard A is snapshotted at 10:00:20 and Shard B at 10:00:00, the restored copy shows the debit without the credit unless coordinated transaction/replay mechanisms resolve it.

### 15.2. Engine Backup Protocols Are Needed

For sharded MongoDB, managed DynamoDB, or Cassandra, use snapshot/backup procedures supported for the topology, checkpoints, and consistency rather than grabbing files from nodes at random.

### 15.3. Application Consistency May Require a Write Barrier

Without a supported cluster-wide snapshot mechanism, you may need to quiesce writers, capture consistent checkpoints, export committed data, and replay logs. This impacts availability and RTO/RPO and must be planned.

### 15.4. One Transaction Across Two Databases

If Order DB and Inventory DB do not share a transaction manager, snapshotting both at "10:00" still does not guarantee every Saga completed. Business reconciliation, event ledgers, and cross-service checkpoints may be necessary.

### 15.5. Clocks Alone Are Not Enough

NTP helps compare timestamps, but it does not replace a distributed consistent snapshot protocol. Identical timestamp labels do not prove causal events were captured in order.

## 16. Checkpoints, Manifests, and Backup Evidence

A backup needs enough metadata to restore, for example:

~~~yaml
backupId: orders-2026-11-14T000000Z
source:
  engine: example-nosql
  engineVersion: example-version
  deploymentId: cluster-orders-prod
  namespace: orders
consistency:
  mode: engine-supported-consistent-snapshot
  checkpoint: opaque-source-watermark
contents:
  snapshotRef: immutable-object-location
  logArchiveFrom: source-sequence-A
  logArchiveTo: source-sequence-B
  schemaRef: schema-export-location
security:
  encryptionKeyRef: recovery-key-alias
  backupPolicyVersion: 4
integrity:
  manifestDigest: sha256-placeholder
  status: VERIFIED
~~~

This YAML illustrates proposed metadata, **not a standard manifest of any specific engine**. Values like key references, object locations, and deployment IDs may be sensitive metadata visible only to authorized roles.

### 16.1. Integrity

Checksums/hashes for backup objects, integrity-protected manifests, download verification, and restore testing.

### 16.2. Source Version/Features

A backup from a newer engine version may not restore onto an older version. Record engine version, format, feature flags, and tool version.

### 16.3. Schema and Indexes

A backup with rows but missing schema/index definitions or auth configuration may restore data while breaking the API. Document dependencies clearly.

### 16.4. Metadata Does Not Replace a Restore Test

Matching checksums prove bytes match a digest; they do not prove the snapshot is business-consistent or belongs to the right tenant. Semantic validation is required.

## 17. 3-2-1 and 3-2-1-1-0: Principles, Not Checkbox Counting

The 3-2-1 rule is commonly understood as:

- Three copies of data (including the source).
- Two independent media/storage types.
- One off-site copy.

The 3-2-1-1-0 variant typically adds one offline/immutable/air-gapped copy depending on implementation, plus the goal of **zero unverified errors** in backup/restore verification.

### 17.1. Three Replicas Do Not Equal Three Backups

If all three are updated by a logical DELETE within seconds, you do not have three independent restore points.

### 17.2. "Off-Site" Does Not Solve Shared IAM

A bucket in another Region where the same admin principal has permission to delete everything still shares a common administrative failure domain.

### 17.3. Immutable Does Not Mean Undeletable Under All Conditions

Object Lock has specific modes and configurations; retention policies can be misconfigured or omitted on some objects/versions. Verify actual policies and test deletion attempts in a test environment.

### 17.4. Air-Gapping Has Costs

Offline or network-isolated backups are strong against ransomware, yet struggle to achieve sub-minute RPO and incur transfer/restore time. Choose isolation levels based on threat model and objectives.

### 17.5. "Zero Errors" Must Be Verified

A "backup jobs successful" dashboard does not prove zero corruption. Integrity scans and periodic restore drills are essential.

## 18. Backup Immutability and Delete Permissions

An example policy:

~~~text
Production service:
  write operational data
  request backup creation
  no permission to delete protected backups

Backup operator:
  create/copy/verify backups
  cannot reduce immutable retention unilaterally

Recovery operator:
  read backup through approved emergency procedure
  restore to isolated account/environment

Security admin:
  reviews IAM, retention, access logs, key lifecycle
~~~

### 18.1. Least Privilege for Backup Writers

Do not grant an application permission to delete all historical snapshots simply because it needs to write new backups.

### 18.2. Separate Accounts and Credentials

A cross-account vault or storage target with dedicated policies reduces the chance that a compromised production credential destroys backups as well.

### 18.3. Retention Locks Must Be Applied on Time

If a backup object is uploaded before retention locking is enabled, an attacker could delete it during that window. Enforce locks from creation time or verify lock status before marking complete.

### 18.4. Backup Deletion Also Needs a Lifecycle

Keeping every backup forever raises costs, increases unnecessary PII exposure, and may violate retention policies. Maintain a deletion lifecycle that writers/attackers cannot easily shorten.

### 18.5. Legal Hold and Privacy

Personal data deletion requests can conflict with immutable backup retention. Handle this through legal policy, expiration windows, and restoration controls rather than arbitrarily modifying backups without authority.

## 19. Retention, Versioning, and Multi-Point Schedules

An independent backup is useful when **a point before the failure still exists**, not just the latest copy.

### 19.1. One Daily Snapshot Keeping Only the Latest Copy

Suppose a bug corrupts data on Monday, but users do not notice until Wednesday. If daily backups overwrite one another leaving only Wednesday's copy, the backup also contains corrupted data.

### 19.2. Retention Is the Distribution of Restore Points

An illustrative policy:

~~~text
Hourly recoverable points:  retain 48 hours
Daily backups:              retain 30 days
Weekly backups:             retain 12 weeks
Monthly backups:            retain 12 months
~~~

This is a sample schedule; actual policies must weigh RPO, late error discovery, sensitive data, cost, and legal requirements.

### 19.3. Grandfather-Father-Son

GFS typically refers to retaining short-, medium-, and long-term points on daily/weekly/monthly cycles. It lowers storage volume compared to keeping every snapshot forever, though it does not guarantee the data inside those points is error-free.

### 19.4. Backup Rotation Differs from Credential Rotation

"Rotation" in backups usually refers to cycling/culling stored copies per retention; it is completely different from rotating passwords or cryptographic keys. Use clear terminology so keys needed for restore are never accidentally deleted.

### 19.5. Retention Dependencies

When incremental backups depend on a base, cleanup policies must protect the required chain. Test restoring from older points, not just the latest incremental.

### 19.6. Detection Window

If corrupt data can go undetected for 45 days, keeping only 7 days of backups fails logical recovery scenarios. This is a business decision, not purely storage cost.

## 20. Restore the Whole Cluster, One Collection/Table, or a Few Records?

**Restore scope** strongly affects RTO and the risk of overwriting newer data.

### 20.1. Full-Cluster Disaster Recovery

Build a new cluster from backups, restore all required data, validate, and shift traffic. Fits total cluster loss, ransomware, or widespread storage failure.

### 20.2. Namespace/Collection Restore

Only a single MongoDB collection or DynamoDB table was accidentally deleted; you can restore into a new namespace from backup rather than overwriting the entire database.

### 20.3. Item-Level Logical Recovery

If only Order O101 was deleted, a full restore overwriting the system could wipe out thousands of valid writes after t0. It is usually safer to **restore into an isolated cluster and extract the specific record**, reconcile against current state, and apply a controlled repair command.

### 20.4. Restoring via Business Event Replay

With a reliable event-sourced canonical log, projections can be rebuilt. However, the event log must provide durability, retention, event versioning/schemas, and completeness; do not call any arbitrary Kafka topic/CDC queue a backup just because it contains events.

### 20.5. Recovery Boundaries

Know what needs restoring: primary data, outbox, idempotency state, inventory holds, search indexes, Redis keys, and external payment side effects do not share a single transaction.

### 20.6. Do Not Overwrite Production Before Inspecting Restored Data

Restoring into an isolated namespace/cluster, comparing results, and then deciding to merge/swap/cut over typically carries much less risk than irreversible in-place overwrites.

## 21. Restore Is Not a Simple "Undo"

Suppose t0=09:00 is a good snapshot, t1=10:00 an operator accidentally deletes customer records, and t2=10:10 sees 500 more valid writes.

### 21.1. Full Rollback to 09:00

Restoring everything to 09:00 also erases valid updates between 09:00 and 10:10. This may violate business contracts.

### 21.2. Selective Repair

Restore the snapshot to an isolated system, locate the mistakenly deleted records, compare ownership/versions with the current source, and recreate them selectively. Do not blindly insert everything, as some records may have been validly recreated.

### 21.3. PITR Before the Bad Mutation

Restoring the entire DB to 09:59:59 eliminates the bad delete, yet valid subsequent transactions still need handling. Sometimes **selective** replay from an authoritative event source is required; feasibility depends on the engine, application, and complexity.

### 21.4. Versioning and Idempotency

A repair write should carry an `operationId`, expected version/generation, and audit record. Otherwise, re-running a recovery script can create duplicates or overwrite a newer version.

### 21.5. External Systems

Restoring an old Order record does not reverse captured payments or sent emails. Reconcile side effects via domain owners and Saga state.

## 22. Restoring to an Isolated Environment for Verification

A safe recovery drill typically follows:

~~~text
Protected backup repository
    |
    v
Isolated restore account/network
    |
    +--> Restore database
    +--> Load schema/config metadata
    +--> Validate indexes/data counts
    +--> Test Java application read/write in restricted mode
    +--> Check security & encryption/decryption
    +--> Produce recovery evidence/report
~~~

### 22.1. Isolate Network and Identities

Prevent the recovered environment from sending real emails, charging cards, publishing production messages, or calling live webhooks. Use mock endpoints, egress deny rules, or integration stubs.

### 22.2. Protect Sensitive Data

Production backups may contain PII. Drill environments must enforce equivalent permissions, encryption, auditing, and data retention; never copy backups onto personal laptops.

### 22.3. Avoid Accidentally Writing to Production

A Java service running with copied configs might connect to real Redis, queues, or payment providers. Verify credentials and network destinations before running application smoke tests.

### 22.4. Health Checks Are Not Enough

A passing DB ping does not prove core queries or encryption key access work. Run representative read paths and non-side-effecting validations.

### 22.5. Restored Data Requires Access Control Review

Restoring roles/ACLs verbatim into DR may grant overly broad admin rights. Use an identity-rebinding plan and verify least privilege.

## 23. Verifying Backups vs. Verifying Restores

### 23.1. Verify Artifacts

Checksums/hashes, object counts, manifest consistency, storage availability, and retained locks. This answers "are the backup files intact?".

### 23.2. Verify Database

Restored engine starts cleanly, replays journals/logs, indexes are valid, collection/table counts match, and logical data is consistent.

### 23.3. Verify Application

Java queries work, encryption keys are usable, tenants/permissions are accurate, and representative business flows pass.

### 23.4. Verify Time Objectives

Measure from disaster declaration until business capabilities recover within RTO. Measuring only how fast a 100 GB file copies yields an overly optimistic RTO.

### 23.5. Verify Recoverable Point

Check actual watermarks/timestamps/sequences. A restore that succeeds but stops at yesterday's state misses a 5-minute RPO.

### 23.6. Schedule Regular Restore Tests

Do not wait for a production incident to read the runbook for the first time. Drill frequency depends on criticality, rate of change, and cost; drilling after topology/engine/key/version changes is especially vital.

## 24. Verifying Data with Counts, Checksums, and Invariants

A restored environment should check:

~~~text
Expected collections/tables present?
Count by tenant/date/status plausible?
Source backup checkpoint reached?
Key queries return expected objects?
Indexes available/rebuilt?
Outbox/idempotency states recoverable?
Encrypted fields decrypt successfully?
~~~

### 24.1. Counts Alone Are Insufficient

Two datasets can both have 1 million records with completely different contents. Use sampled hashes, business aggregates, and invariants.

### 24.2. Per-Partition Checksums

Computing digests per tenant/time bucket or key range detects missing data at reasonable cost. Canonical serialization is needed for stable hashes, omitting irrelevant mutable metadata fields.

### 24.3. Business Invariants

Example:

~~~text
Each order has a valid tenant.
order.totalMinor matches the canonical pricing contract.
No duplicate idempotency operationId within scope.
Inventory reserved quantity obeys state rules.
~~~

Do not assert strict invariants across services if a snapshot was taken mid-eventual-workflow; a PENDING/reconciliation model may be needed.

### 24.4. Check for Silent Partial Losses

A restore missing 1% of cold data may not show up immediately in hot-key GETs. Sampling should span tenants, data ages, sizes, shards/partitions, and key versions.

### 24.5. Store Verification Evidence

Record `backupId`, restore duration, verification job version, counts/hashes/invariants, and anything unchecked. Never store plaintext PII or raw secrets in the report.

## 25. Backup Encryption and Key Retention Planning

An encrypted backup **without the key to decrypt it** is equivalent to having no backup.

### 25.1. Encryption at Rest

Backup repositories should use storage encryption, TLS in transit, and appropriate access policies. Application-level encrypted fields have their own key lifecycle.

### 25.2. KMS/DEK Dependencies

If source data uses envelope encryption, backups may hold ciphertext and wrapped DEKs. Restores need access to the KEKs/versions and any required AAD metadata.

### 25.3. KMS Region/Account

Copying backups to another Region/account does not guarantee keys can decrypt in the new location. Check provider re-encryption/cross-Region key policies, restore permissions, and disaster account plans.

### 25.4. Key Rotation

Do not delete old key versions simply because current backups use a new version. Historical backups may still depend on old key material and key policies.

### 25.5. Protecting Backup Credentials

Production identities should not be allowed to delete or shorten backup locks. Recovery credentials must be safeguarded, periodically tested, and isolated so a single secret compromise cannot ruin both source and backup.

### 25.6. Secrets in Manifests

Manifests may hold permitted key references/metadata—never plaintext data keys, passwords, access tokens, or URIs containing credentials.

## 26. Backup Chains, Integrity, and the "Latest Copy Is Corrupt" Problem

### 26.1. Silent Errors

A backup job writes an object with truncated bytes; the object still exists under the right name. Verify checksums and test restores.

### 26.2. Backup Degradation Over Time

Stored objects can become inaccessible due to misconfigured lifecycle policies, permission changes, or lost keys. Verify periodically, not only right after creation.

### 26.3. Incremental Chain Gaps

In a chain `A->B->C->D`, if `C` is lost, `D` may not be restorable under that mechanism. A backup catalog must track dependencies and only prune when active restore points remain intact.

### 26.4. Multiple Recovery Generations

Maintaining independent scheduled base backups limits blast radius if one chain fails. Base decisions on cost, RTO, and provider design.

### 26.5. Test Restores Across Multiple Generations

Do not always test only the newest backup. Restore an older backup to catch key retention, format upgrade, and catalog/incremental dependency issues.

## 27. Backups and Schema Evolution

### 27.1. Old Data Has Old Schemas

A backup from six months ago may contain fields, enum states, or ID formats that the current Java application no longer supports.

### 27.2. Compatible Engine Versions for Restore

A backup from engine version A must be restored on a supported version; major upgrades, storage engine formats, and feature flags can constrain restore paths.

### 27.3. Post-Restore Migrations

If restoring to a new cluster and running migrations, test migrations against older data; never run production migration tools against an unisolated backup.

### 27.4. Replaying Event Logs Requires Versioned Events

Event schemas evolve over time. Rebuilding projections from older logs requires compatible readers/upcasters.

### 27.5. Metadata and Configuration

Schema definitions, indexes, TTL policies, table capacity settings, partitioning logic, and feature flags govern post-restore behavior. Store them alongside backup snapshot/commit versions.

## 28. Backups and Indexes, TTL, Caches

### 28.1. MongoDB Indexes

Dump/restore tools may rebuild indexes from metadata rather than copying raw index structures. Index build time can dominate RTO.

### 28.2. Cassandra Tables/Secondary Structures

SSTable snapshot/restore requires matching schemas and documented maintenance. Materialized views/indexes and topology may need rebuilding or reconciliation.

### 28.3. DynamoDB Tables/GSIs

When restoring a table, verify GSI definitions, capacity modes, encryption, streams, TTL, PITR, and tags/permissions against actual service behavior. Do not assume every configuration carries over automatically.

### 28.4. Redis Cache

If Redis is strictly a derived cache, rebuilding is acceptable, though post-disaster cache stampedes and backend load must be factored into RTO. If Redis holds critical state, persistence/backups must match state semantics.

### 28.5. TTL After Restore

Records with past expiration timestamps may immediately expire upon restore or require engine cleanup. Know whether recovery requires historical data or only active records.

## 29. MongoDB: A Replica Set Does Not Replace Logical Backups

In a MongoDB replica set, the primary and secondaries handle replication and failover. If the application deletes a document via a committed mutation, that mutation is normally replicated.

### 29.1. Backups Must Account for Consistency

Options may include:

- Backup/snapshot mechanisms supported by a managed provider, optionally with PITR.
- Database-aware filesystem snapshots following proper procedures for the storage engine and topology.
- Logical backups using `mongodump`/`mongorestore` within the scope the tool supports.

Each carries different trade-offs in size, speed, and consistent capture under concurrent writes.

### 29.2. A Logical Dump Is Not Automatically Instantaneous

If a `mongodump` job runs from 12:00 to 12:20 while millions of writes proceed, different documents may be read at different points in time unless the tool/options/topology provide an appropriate consistency mechanism.

### 29.3. Oplog Supports Certain Backup Workflows

In supported scenarios and versions, `mongodump` provides oplog-related options to improve consistency on replica sets and `mongorestore` supports replay. Do not blindly apply a simple option to sharded clusters or assume it replaces provider PITR; verify limits for your version and topology.

### 29.4. Sharded Cluster Backups

Snapshotting shards independently without coordinating checkpoints and configuration state can produce an inconsistent cross-shard state. Use a supported sharded cluster backup procedure.

### 29.5. Restoring to an Isolated Namespace

If only the `orders` collection was accidentally deleted, one strategy is restoring the set or collection into a separate cluster, extracting records matching the target tenant/timeframe, and merging with version checks.

### 29.6. MongoDB Change Streams Are Not Backups

Change streams deliver updates to downstream consumers, but resume tokens/change history are bounded and do not survive cluster destruction independently. For PITR, use supported backup/log archival rather than a running consumer.

### 29.7. Indexes and Roles

Logical `mongodump` data/metadata does not imply all users, roles, cluster-level settings, or external secrets are restored automatically. Inventory them separately per tool and deployment.

### 29.8. Real Restore Testing Is Required

Verify post-restore: record counts, unique indexes, TTL indexes, sharding/tenant boundaries, Java driver compatibility, and read/write permissions under new roles.

## 30. DynamoDB: Multi-AZ, Global Tables, On-Demand Backups, and PITR Are Distinct Features

DynamoDB is a managed NoSQL service, so users do not snapshot node disks directly. Distinguish the features offered by the service.

### 30.1. Table Durability/Replication

DynamoDB manages underlying copies/infrastructure within service scope. That **does not automatically provide the ability to roll back an accidental DELETE** from the application.

### 30.2. Global Tables

Global Tables provide multi-Region replication per specific modes/capabilities. If a valid DELETE replicates, the other Region loses the item too; it is not an independent historical backup.

### 30.3. On-Demand Backups

An on-demand backup captures a table at a point in time and supports restore via the service API. Manage retention, permissions, encryption, and restore targets separately.

### 30.4. Point-in-Time Recovery

PITR is a separate feature offering a recoverable time window when enabled/supported. Exact windows and behavior can vary by configuration/service; never write "retained indefinitely." Check earliest/latest restorable times.

### 30.5. Restores Usually Create a New Table

Restore/cutover designs must prepare the new table name, IAM permissions, application configs, indexes/capacity/streams/TTL, and dependencies based on what metadata the service actually restores. Do not assume restores overwrite the active table in place or preserve every setting verbatim.

### 30.6. Greater Backup Independence Requires Explicit Policy

Built-in backup/restore does not automatically enforce cross-account copies, immutable retention, or separated delete permissions. If your threat model covers AWS account compromise or Region outage, design vault/copy/retention/key strategies using supported features.

### 30.7. Post-Restore Queries

GSIs or read models may be in a different state or still building during restoration. Test `GetItem` by PK, `Query` via GSIs, pagination, TTL behavior, and permissions—not merely `DescribeTable`.

### 30.8. DynamoDB Streams Are Not Infinite

Streams serve change processing with retention and delivery semantics distinct from backup/PITR. A consumer reading a stream does not replace an independent backup.

## 31. Cassandra/ScyllaDB: Replication Factor, SSTable Snapshots, and Commitlogs

Cassandra/ScyllaDB are wide-column/LSM distributed systems; replication factor defines copies per topology/consistency, not historical rollback points.

### 31.1. Tombstones Replicate Too

A DELETE creates a tombstone or deletion metadata per engine; replication and repair ensure replicas honor the delete. Increasing RF does not create the ability to revert before a delete.

### 31.2. SSTable Snapshots

Cassandra provides SSTable snapshotting, typically via administrative tools like `nodetool snapshot`. How hard links/files are managed depends on filesystem and version.

### 31.3. Per-Node Snapshots Are Not Off-Cluster Backups

If snapshots stay on node disks, losing the cluster or deleting files destroys them. Copy and verify to an independent repository along with topology, manifests, and schemas.

### 31.4. One Logical Table Spans Multiple Replica Files

Backing up/restoring across nodes requires knowing token ranges, replica placement, schemas, partitioners, compaction strategies, and compatible restore/streaming methods. Do not arbitrarily combine SSTables from different timestamps assuming a transaction-consistent cluster snapshot.

### 31.5. Incremental Backups

Some Cassandra deployments support saving newly flushed SSTables via incremental backups. Understand full baselines, SSTable coverage, compaction, and catalogs; isolated incremental files alone do not form complete PITR.

### 31.6. Commitlog

The commitlog provides node-level write durability/recovery. Commitlog-based PITR requires proper archival/replay tooling and gaplessness; do not assume enabling commitlog means any timestamp can be restored.

### 31.7. ScyllaDB Differs by Version/Managed Service

ScyllaDB has its own tools/backup services and storage formats/lifecycles per deployment. Do not apply a Cassandra `nodetool` command verbatim to any ScyllaDB version without checking product documentation.

### 31.8. Restore Verification

Verify keyspaces, table definitions, clustering order, partition widths, TTL/tombstone semantics, read CL, and read queries. Post-restore repair/bootstrap/streaming can elevate latency; factor that into RTO.

## 32. Redis: Replication and Persistence Serve Different Roles

Redis commonly appears as a cache, session store, queue, or operational data store. First determine whether Redis data can be rebuilt from another authority.

### 32.1. Redis Replication

Replicas support failover/read scalability depending on deployment. Valid `DEL`/`FLUSH` commands can propagate to replicas rather than preserving a "pre-delete copy" by default.

### 32.2. RDB Snapshots

RDB creates a point-in-time Redis data image per persistence configuration. It supports startup/recovery within limits, but if the file lives on the same server and is deleted or hit by ransomware, it is not independent.

### 32.3. AOF

Append Only File logs mutating commands per disk-sync policy. AOF reduces data loss between snapshots and assists restart/recovery, yet **a live AOF on the same machine is not an immutable backup**. A mistaken `DEL` also gets recorded in the AOF.

### 32.4. Choosing RDB/AOF by Durability

RDB intervals, AOF fsync policies, rewrites, and replication all trade off RPO, latency, disk, and recovery. Never call Redis "completely durable" just because it has replicas.

### 32.5. Pure Caches May Not Need Backups

If all Redis keys are rebuildable cache, independent Redis backups may not justify the cost; the canonical source needs backing up. Still factor cache warm-up time and stampede protection into RTO.

### 32.6. Redis Holding Authoritative State Is Different

If Redis is the sole holder of critical rate limits, non-reconstructible sessions, side-effecting queues/counters, or token blacklists, evaluate data loss on Redis failure and recovery workflows.

### 32.7. Avoid Destructive Restores

Restoring RDB/AOF should not overwrite live production Redis without a plan; newer keys/expirations outside the snapshot can be lost or behave differently.

## 33. Elasticsearch/OpenSearch: Snapshot Repositories vs. Replica Shards

Search clusters use primary/replica shards for availability and query throughput, yet faulty deletes/updates/reindexes reflect on both primaries and replicas.

### 33.1. Snapshot API/Repository

For Elasticsearch/OpenSearch, use the supported snapshot repository mechanism to back up cluster/index state; never copy raw index files from running nodes assuming a consistent backup.

### 33.2. Snapshots Only Protect Selected Scope

Select indexes/data streams and cluster state according to options, version, and repository semantics. If a critical index is excluded, a successful snapshot still lacks it.

### 33.3. Independent Repositories and Permissions

An object-storage repository may need cross-account access, locking, and separated roles. If the cluster holds permission to delete all snapshots in the same bucket, an attacker compromising cluster credentials can still wipe backups.

### 33.4. Search Is Often a Projection

If authoritative products live in MongoDB/DynamoDB, search can be rebuilt from source and event logs. However, reindexing terabytes can exceed RTO; search snapshots are often still needed to cut recovery time.

### 33.5. Index Aliases and Cutover

After restore, verify aliases, mappings, analyzers, index templates, security, shard allocation, and application query behavior; do not treat a green index alone as recovery complete.

### 33.6. Compatibility

Snapshots from one engine/index version may face constraints when restored to a different cluster version. Record versions and test upgrade paths before a disaster.

## 34. Event Logs, Kafka, Outbox, and CDC: When Are They Enough to Rebuild?

Suppose the canonical Order DB writes outbox events:

~~~text
OrderCreated(O101)
OrderConfirmed(O101)
OrderShipped(O101)
~~~

Consumers use these events to build a search read model.

### 34.1. Rebuilding Projections

If the event stream is complete within the window and handlers are idempotent, projections can be wiped and rebuilt; this is **derived-state recovery**, not necessarily restoring the canonical source.

### 34.2. Finite Retention

If a Kafka topic retains 7 days while the read model requires 3 years of history, replaying the 7-day topic alone cannot rebuild full state without a base snapshot/archive.

### 34.3. Event Schemas/Versioning

Replaying old events requires compatible handlers. Payload field or enum changes can break rebuilds on historical events.

### 34.4. Event Ordering and Duplicates

At-least-once delivery can redeliver events, and a single entity may carry event versions/ordering. Projectors must guard against duplicates and stale events, avoiding new business actions on replay.

### 34.5. Outbox Does Not Automatically Protect Canonical Writes

If an accidental delete commits as a valid event, event replay reproduces the deleted state. Rolling back a logical error requires a pre-error point and a policy governing which events apply.

### 34.6. Back Up the Event Archive

If the event log serves as a source of truth, it needs backups/retention/immutability, schema registry compatibility, keys, and restore drills just like a database.

## 35. Managed Backups Do Not Absolve Restore Responsibility

A managed NoSQL provider may run backups automatically. You still must know:

- Are backups enabled by default or opt-in?
- How long is retention?
- Is PITR supported, and over what window?
- Can restores target the same Region/account or a different one?
- Does restore create a new cluster/table or overwrite?
- What are the storage/recovery/transfer costs?
- Do backups include indexes/users/roles/streams/configs?
- Are keys, IAM, and networking usable if the source account/Region fails?
- Are immutable retention/cross-account copies available for your threat model?
- Is there evidence of a recent restore drill?

### 35.1. Provider SLAs Do Not Replace Business RTO

A provider commits to service uptime or backup operations per contract, yet application cutover, secrets, migrations, and validation can still prolong recovery.

### 35.2. Do Not Rely on Outdated Pricing Sheets

Storage tiers, PITR windows, and backup features change across providers and versions. This lesson describes general formulas and methods; verify against current documentation and configuration during implementation.

### 35.3. Disabled Features Reflect Reality

A system that supports PITR on paper while production tables have PITR disabled has no PITR capability simply because the feature exists in documentation.

## 36. Sample Architecture Combining Replication, PITR, and Independent Backups

Suppose Order Service runs on Java with a NoSQL canonical database and search projection:

~~~text
                             ┌────────────────────────────┐
                             │ Java Order Service         │
                             └────────────┬───────────────┘
                                          │
                     ┌────────────────────▼─────────────────────┐
                     │ NoSQL source / HA replicas (3 AZs)      │
                     │ Replication protects node/AZ failures   │
                     └───────────┬──────────────────┬───────────┘
                                 │                  │
                    Snapshot/log backup       Outbox / CDC
                                 │                  │
                    ┌────────────▼─────────┐        ▼
                    │ Backup account/vault │   Search projection
                    │ versioned + retained │   Rebuildable, lag measured
                    │ encryption + audit   │
                    └────────────┬─────────┘
                                 │
                           Restore drill
                                 │
                       Isolated recovery VPC
~~~

### 36.1. Failure Domain of Each Layer

- NoSQL replicas: node/AZ operations.
- PITR: temporal recovery from recent logical mistakes.
- Immutable vault: account/control-plane compromise and historical recovery.
- Isolated DR: recovery when the production cluster/identity cannot be trusted.

### 36.2. Write Policy

Java clients use write acknowledgments/consistency matching the durability contract. Applications still need idempotency and reconciliation to avoid duplicate effects on response timeouts.

### 36.3. Restore Policy

For a single mistakenly deleted record, perform an isolated restore and conditional merge; for total cluster loss, build a new cluster and cut over; for search lag, rebuild projections from source/outbox.

### 36.4. Avoid Introducing a New Single Point of Failure

The backup repository also needs IAM, key availability, versioning, and monitoring. Separating accounts without maintaining recovery keys or break-glass procedures can still fail.

## 37. What Should Be Observed for Backup Jobs?

A `SUCCESS` status is not enough. Suggested metrics:

| Metric | Operational Question |
|---|---|
| `backup_attempts_total` | How many backup creations were attempted? |
| `backup_failures_total{reason}` | Did failures stem from storage, auth, engine, timeout, or quota? |
| `backup_last_success_timestamp_seconds` | When was the most recent successful backup? |
| `backup_bytes_written_total` | How much volume was written? |
| `backup_duration_seconds` | How long did creating/copying the backup take? |
| `backup_objects_verified_total` | How many artifacts passed integrity checks? |
| `backup_manifest_validation_failures_total` | Is metadata/chain integrity missing? |
| `backup_restore_point_timestamp_seconds` | Up to what point in time can data be restored? |
| `backup_immutable_retention_violations_total` | Are any backups missing required retention locks? |
| `backup_key_access_failures_total` | Are there recovery key/IAM issues? |

Metric names in the table are application/collector suggestions, not default names from any provider.

### 37.1. Do Not Confuse "Job Finished" with "New Recoverable Point"

A backup job finishing at 11:00 may capture state only up to 10:53 due to pipeline lag. Alerts must evaluate the **latest verified recoverable point**, not merely process end time.

### 37.2. Alerting on Backup Age

~~~text
Now:                          12:00
Latest verified restore point:11:57
Recoverable lag:              3 minutes
~~~

If target RPO is 5 minutes, this currently looks within bounds. Still account for worst-case lag and restorability, not just a single sample.

### 37.3. Backup Storage Consumption

Monitor object counts, bytes, incremental retention costs, and approaching quotas. A full repository can halt jobs or block new restore points.

### 37.4. Some Metrics Need Authoritative Sources

Immutable retention permissions or Object Lock status cannot be inferred from an application's self-reported counter; verify authoritatively from the provider/control plane.

## 38. Recovery Metrics Matter Just as Much as Backup Metrics

Measure:

~~~text
restore_drills_total{result=...}
restore_duration_seconds{scope=...}
restore_bytes_read_total
restore_point_lag_seconds
restore_data_validation_failures_total
restore_key_unavailable_total
restore_indexes_build_duration_seconds
restore_application_readiness_seconds
~~~

### 38.1. Successful Restore Has Multiple Levels

A recovery can:

1. Download files successfully.
2. Start the database successfully.
3. Pass data verification.
4. Pass application smoke tests.
5. Complete business traffic cutover.

Explicitly define the "restored" milestone per SLO.

### 38.2. Measure Restores from Older Backups

If data was encrypted with key v1, a drill using only backup v3 fails to validate key retention for historical data.

### 38.3. RTO Scales with Size

Restoring a 100 GB cluster with small indexes does not represent a 20 TB cluster with 8 indexes and 20 million hot requests. Benchmarks/recovery plans need capacity forecasts.

### 38.4. Separate Manual Time

If waiting for security approval averages 40 minutes and restore takes 10 minutes, end-to-end RTO is nearly 50 minutes plus remaining steps. Runbooks may need pre-approved break-glass protocols.

## 39. Java: Verifiable Backup Metadata Model

A Java service need not perform disk snapshots directly. It can act as a **backup coordinator** recording manifests and marking readiness only once the external backup service confirms.

~~~java
import java.time.Instant;
import java.util.List;

public record BackupArtifact(
        String objectRef,
        String checksumSha256,
        long sizeBytes
) {}

public record BackupManifest(
        String backupId,
        String engineVersion,
        Instant capturedAt,
        Instant recoverableUntil,
        String consistencyMode,
        String restorePointId,
        List<BackupArtifact> artifacts,
        String keyReference,
        boolean integrityVerified
) {}
~~~

### 39.1. Do Not Treat Boolean `integrityVerified` as Complete Proof

A field self-set to `true` by the writer does not replace storage checksum checks, chain completeness, and independent restores. Store evidence/hashes and signatures/policies when the threat model guards against manifest tampering.

### 39.2. Never Store Raw Keys in the Manifest

`keyReference` may be an authorized alias/key ID, never a plaintext DEK or KMS key material.

### 39.3. Manifest Schema Versioning

As backup formats evolve, manifest parsers need versioning/backward compatibility. Future restores must still parse metadata from older backups.

### 39.4. Checkpoints Are Not Self-Assigned Wall-Clock Times

`restorePointId` should come from the engine/provider, such as a valid checkpoint token/sequence. Do not call `Instant.now()` on an application server and treat it as a commit watermark.

### 39.5. Support Multiple Artifacts

A backup may span multiple objects per shard/table and log segments. If one object is missing, verification status must reflect it.

## 40. Java: Safe Restore Readiness Checks

A simple validator catches **obvious missing metadata** before calling a restore API:

~~~java
import java.time.Instant;

public final class BackupPolicyValidator {
    public static void validate(
            BackupManifest manifest,
            Instant targetPoint
    ) {
        if (manifest.artifacts() == null
                || manifest.artifacts().isEmpty()) {
            throw new IllegalArgumentException("No backup artifacts");
        }
        if (!manifest.integrityVerified()) {
            throw new IllegalStateException("Backup not verified");
        }
        if (manifest.keyReference() == null
                || manifest.keyReference().isBlank()) {
            throw new IllegalStateException("Recovery key unavailable");
        }
        if (targetPoint.isBefore(manifest.capturedAt())
                || targetPoint.isAfter(manifest.recoverableUntil())) {
            throw new IllegalArgumentException("Target outside declared window");
        }
    }
}
~~~

**This is only an illustrative metadata check**, not proof of restorability. `capturedAt`/`recoverableUntil` may not accurately model pure snapshots or engine-specific PITR; define real boundaries per provider and verify in practice.

### 40.1. Do Not Trust Unauthenticated Manifests

If an attacker can edit a manifest, they can set `integrityVerified=true` or alter `keyReference`. Backup catalogs need strict permissions, checksums/signatures/attestation as appropriate.

### 40.2. Validator Does Not Exercise the Recovery Key

Checking that a key reference exists is only a precondition; you must actually test KMS decrypt/unwrap using restore credentials in an isolated environment.

### 40.3. Do Not Print Full Manifests Indiscriminately

Object references, account IDs, and topologies can be sensitive metadata. Log `backupId`, status category, and approved hashes/aliases.

## 41. Restore Orchestration: What Happens Before Serving Traffic?

A full recovery workflow:

~~~mermaid
flowchart TD
    A["Declare incident / isolate compromised source"] --> B["Choose restore point and backup set"]
    B --> C["Provision isolated target with IAM, KMS, network"]
    C --> D["Restore base snapshot and logs"]
    D --> E["Database recovery, indexes and schema"]
    E --> F["Verify data counts, versions, invariants"]
    F --> G["Reconcile outbox, projections and external effects"]
    G --> H["Canary Java service with restricted egress"]
    H --> I{"RPO/RTO and correctness accepted?"}
    I -->|Yes| J["Controlled cutover and monitor"]
    I -->|No| K["Investigate alternate point / repair"]
    K --> B
~~~

### 41.1. Incident Declaration

If the source is hit by ransomware or credential compromise, do not let the recovery system access the source with the same broad privileges; isolate per incident runbook first.

### 41.2. Selecting the Restore Point

Determine whether the failure is a physical outage, logical corruption, or malicious change, then select the appropriate latest-good point and bounded data loss.

### 41.3. Pre-Cutover Validation

Run sample queries across tenants/tables, verify decryption, index/query shapes, uniqueness/invariants, and service health.

### 41.4. Reconciling with the External World

Restoring a database to the past does not undo payment captures or shipping webhooks that already fired. Obtain facts from authoritative owners and reconcile.

### 41.5. Conditional Cutover

Manage DNS/service discovery, client pools, token/cache invalidation, feature flags, and traffic ramping. Do not switch all traffic merely because the DB process started.

## 42. Runbook: Accidental Deletion of a Tenant in NoSQL

### Step 1 — Isolate the Mistake

Collect `tenantId`/collection, `operationId`, audit timestamp, and DELETE scope. Stop the offending job and prevent automatic retries.

### Step 2 — Assess the Live Source

Check how far deletes have replicated/committed. Do not "go hunt for a lagging replica" and treat it as a trustworthy backup.

### Step 3 — Identify a Good Restore Point

Consult the backup catalog/PITR window shortly before the bad mutation; verify recovery keys, artifact integrity, and immutability status.

### Step 4 — Restore Into an Isolated Environment

Do not overwrite all of production. Read restored records and build a list of resources needing repair.

### Step 5 — Compare Against Current Source

Some items may have been recreated or validly updated after deletion. Use versions/unique keys and a merge policy rather than blind inserts.

### Step 6 — Repair via Domain API/Commands

Execute conditional writes with `operationId`/auditing, rate limiting, and dry-runs to preserve invariants. For bulk repairs, track checkpoints/resumability.

### Step 7 — Rebuild Projections

Search/Redis caches may still be missing items; invalidate/reindex per source versions, avoiding replay of stale events.

### Step 8 — Verify

Reconcile item counts per tenant, sample values, business consistency, and user-visible GETs. Monitor p99, errors, and outbox lag post-repair.

### Step 9 — Prevent Recurrence

Tighten destructive operation approvals, IAM, soft deletes where appropriate, dry-runs, change reviews, and restore drills.

## 43. Runbook: Full Region Loss

### 43.1. Is There a Replica in Another Region?

If geo-replication meets the contract and retains sufficiently fresh data, failover may beat a full restore. Verify replication lag, conflict/fencing rules, and potential write loss under the acknowledgment mode.

### 43.2. When an Independent Restore Is Needed

Provision a new cluster from cross-Region backups, IAM/KMS/access, schemas/indexes, and DNS/config cutover. Do not assume backups inside the lost Region can still be downloaded immediately.

### 43.3. Prevent Split Brain

If the old primary recovers, prevent both clusters from accepting writes simultaneously without a fencing/ownership protocol. Reconcile before rejoining.

### 43.4. Verify Business Continuity

Order creation, inventory reservation, payment idempotency, user authentication, and search must all operate per RTO definition; a DB ping is insufficient.

### 43.5. Measure Actual Recovery

Record earliest unavailable time, declaration, provisioning, restore, validation, and cutover; compute actual RPO from the latest committed/recoverable source watermark.

## 44. Runbook: Ransomware or Admin Account Compromise

### 44.1. Do Not Reuse the Same Credentials

If an attacker holds production admin privileges, do not grant those same credentials access to the recovery vault/cluster. Separate recovery principals and incident approvals.

### 44.2. Identify Last Known Good

A recent snapshot may already contain malicious writes or tampered encryption logic. Choose the point based on audit/evidence; never assume the latest copy is clean.

### 44.3. Scan and Isolate

Procedures may involve forensics/malware scanning of hosts/images/configs, credential/key rotation, IAM audits, and restoring into a clean environment; do not simply import data back into an untrusted system.

### 44.4. Immutable Backups Limit Blast Radius

When retention/locks are active and delete permissions are separated, attackers struggle to destroy older copies. However, if key material is deleted or key access is compromised, recovery remains at risk.

### 44.5. Check for Pre-Incident Data Tampering

Attackers may silently alter business data for weeks beforehand. Multiple backup generations, anomaly/audit logs, and validation are needed—not just one recent point.

### 44.6. Rehearse Emergency Access

If nobody normally holds recovery privileges and break-glass procedures have never been tested, RTO can be breached simply because keys cannot be retrieved or roles granted in time.

## 45. Recovery Ordering Across Multiple Services and Projections

A commerce workflow includes:

~~~text
Order Source NoSQL
Payment Ledger
Inventory Reservation
Outbox / CDC
Search Index
Redis Cache
~~~

### 45.1. Do Not Restore Systems Independently and Enable All Consumers Immediately

If Order DB is restored to 09:00 while Payment Ledger holds 10:00 state, workers might see orders as unpaid and capture again. Freeze or gate consumers, then reconcile.

### 45.2. Distinguish Canonical vs. Derived

The source of truth for each fact (order, payment, inventory) must be clear. Search/Redis projections can rebuild afterward; application jobs must not trigger new side effects merely from observing stale source state.

### 45.3. Outbox Versions and Replay Watermarks

Restoring the outbox can re-emit events consumers already processed. Consumers must be idempotent, using `eventId`/version to block duplicate effects.

### 45.4. Inventory and Payments Require Reconciliation

Do not impose an arbitrary global rollback timestamp onto external providers outside the transaction scope. Query authoritative providers for captures/refunds/reservations and compensate as needed.

### 45.5. Caches May Hold Newer or Older State

After cutover, cache entries from the old cluster can mask restored data or retain stale user permissions. Invalidate or bump generations by scope to prevent cache poisoning.

## 46. Recovery When the Database Continued Receiving Writes

### 46.1. Restored Copy Forms a Divergent History Branch

If production accepted writes A, B, C after a snapshot, and you restore t0 and accept D, two state branches conflict. A clear ownership/merge decision is required.

### 46.2. Clean Traffic Cut Points

Pause writes or queue them where permitted, wait for active transactions to finish or reconcile outcomes, then pick an evidenced checkpoint/cutover.

### 46.3. Selective Replay

Replay only operations valid against the new state that carry stable `operationId`/versions. Blind replay causes double charges or duplicate orders.

### 46.4. Protect the Idempotency Ledger

If the restored source lacks an idempotency record for an already-captured payment, retries cause duplicate effects. Restore/reconcile the ledger against authoritative facts before reopening the API.

### 46.5. Source Versions After Restore

If restored versions are lower than old production versions, event consumers or caches may ignore updates as stale. A new generation/epoch and invalidation/rebuild process may be required.

## 47. RTO Is Often Dominated by Bandwidth and Rebuilds

Suppose 3 TB of data must be downloaded at 300 MB/s effective transfer throughput:

\[
T_\text{transfer}
=\frac{3{,}000{,}000\text{ MB}}{300\text{ MB/s}}
=10{,}000\text{ s}\approx2.78\text{ hours}.
\]

This counts decimal transfer only, excluding provisioning, index builds, shard rebalancing, decryption, and validation.

### 47.1. Restore Performance Must Be Benchmarked

If RTO is 60 minutes while data transfer alone takes 2.78 hours, change the architecture: warm standby/replicas, parallel restore, locality, smaller scope, or an achievable RTO target.

### 47.2. Effective Throughput Differs from Link Speed

A "10 Gbps" network does not mean restores run at line rate, because source storage, object APIs, request rate limits, decompression, KMS calls, and destination disks all create bottlenecks.

### 47.3. Index Rebuilds

A DB may restore raw documents quickly yet spend hours rebuilding indexes, leaving list/search APIs unusable. That duration belongs in business RTO.

### 47.4. Staged Restores

You can prioritize essential tables, recent hot data, or critical customers if the data model/engine supports it and the business approves. However, partial readiness must be declared; never call the whole system recovered.

### 47.5. Do Not Ignore Cold Caches

Right after restore, page/cache working sets are cold; p99 spikes and stampedes occur when traffic resumes. Controlled warm-up or traffic ramping prevents overload.

## 48. Recovery Tests Must Measure Adverse Conditions, Not Just Ideal Ones

### 48.1. Same-Region vs. DR-Region Backups

Restoring near the source is usually faster than cross-Region restores. Drill over the actual network paths and accounts planned for disaster use.

### 48.2. Unavailable Encryption Keys

If backups depend on a KMS key in the lost Region, recovery can stall. Test emergency key access/rewrap policies without exporting raw keys.

### 48.3. Managed Service Quotas

Creating new tables/clusters, restore jobs, node capacity, I/O throughput, and API rate limits introduce delays. Never compute RTO from theoretical byte-copy rates while ignoring provider limits.

### 48.4. Incidents Coinciding with Traffic Peaks

Off-peak RTO does not reflect campaign traffic; you may need to throttle noncritical features and scale read paths before opening full traffic.

### 48.5. Small Restores Do Not Represent Large Restores

A 10 GB test finishing in 3 minutes does not prove a 10 TB restore finishes under 50 minutes. Test at representative data scale or use a validated capacity model.

## 49. RPO/RTO Are Cost and Risk Decisions

| Need | Potentially Suitable Architecture | Trade-Off |
|---|---|---|
RTO in seconds on node failure | HA replicas/automatic failover | No history against accidental DELETE |
RPO in minutes on accidental delete | PITR/log archival | Added storage cost, log completeness |
Recover data from a month ago | Versioned backups, multi-generation retention | Long storage and reading old schemas/keys |
Recover under admin compromise | Immutable/cross-account backups | Managing IAM, keys, and break-glass |
Very short RTO on Region outage | Geo-replication/warm standby | High operational cost, conflict/fencing |
Recover a single record | Isolated restore + selective merge | Requires repair logic/validation |

### 49.1. There Is No Universal "Best Backup"

A demo blog needing only daily backups may tolerate losing a few hours. An order/payment system may not. Set RPO/RTO from business impact first, then select mechanisms.

### 49.2. Data Criticality by Type

Catalog prices, user preferences, legal audit logs, inventory reservations, and payment ledgers vary in criticality. Not every table needs the same schedule, yet dependent workflows must align.

### 49.3. Cost of Lost Data

Cost is not just lost revenue: it includes reconciliation effort, contract breaches, audit/regulatory penalties, user trust, and manual repair.

### 49.4. Cost of Independent Isolation

Cross-Region/cross-account copies, immutable retention, recovery drills, and keys raise costs, yet they mitigate tail risks invisible in daily averages.

## 50. Common Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Replace With |
|---|---|---|
| "RF=3 so we don't need backups" | Accidental deletes/updates replicate to replicas | PITR and historical backups |
| "30s secondary lag is enough for rollback" | Lag is unstable and can catch up | Consistent snapshot/log points |
| Snapshots kept on the same disk, never copied off | Losing disk/cluster loses snapshots | Independent repository |
| Snapshots in same admin account and deletable | Admin compromise wipes source and backups | Separate roles/account + immutable retention |
| Keeping only the latest copy | Bugs discovered late | Multiple generations matching detection window |
| Arbitrarily copying live database files | Inconsistent blocks/logs | Engine-supported snapshot protocol |
| Using short-retention CDC/Kafka as backup | Missing history and baseline snapshot | Proper archive/checkpoint |
| "Green backup job" means restorable | Does not check schemas/keys/checksums | Periodic full restore drills |
| Assuming PITR is supported when disabled | No recoverable window exists | Verify table/cluster settings |
| Keeping incrementals while deleting full base | Restore chain breaks | Dependency-aware retention |
| Destroying old KEK after rotation | Historical backups cannot decrypt | Key retention/restore tests |
| Restoring directly over live production | Loses valid writes, hard to undo | Isolated restore + merge/cutover |
| Omitting index rebuilds from RTO | API stays slow/unusable | End-to-end recovery measurement |
| Not restoring idempotency/outbox | Duplicate effects on replay | Business state reconciliation |
| Re-enabling workers before reconciling | Double charges/shipments/replays | Controlled consumers/egress |
| No retention deletion plan | Cost/PII retention risk | Governed lifecycle policy |
| Calling a cross-Region replica an immutable backup | Deletes and shared IAM still propagate/attack | Independent historical copy |
| Measuring only mean restore time | Worst case breaches RTO | Drill multiple scenarios, p95/worst-case |
| Storing raw secrets in backup manifests | Credential/key leakage risk | Metadata references only |
| Restoring into test with live payment credentials | Triggers real side effects | Isolated account/network/stubs |

## 51. Checklist for Evaluating a Backup Strategy

### 51.1. Business Context

- Which datasets are canonical, and which are rebuildable?
- What are the RPO and RTO for each business capability?
- Do failure scenarios cover node, AZ, Region, accidental DELETE, ransomware, admin compromise, and logical corruption?
- Can new data continue arriving during recovery?

### 51.2. Replication and Snapshots

- Are replication factor, placement, acknowledgments, and failover behavior understood?
- Does the snapshot mechanism have accurate consistency semantics?
- Do you know where snapshots/logs reside and whether they share delete permissions?
- Are tables/shards/collections captured at a consistent point together?

### 51.3. Independent Backups

- Are cross-account/cross-Region copies configured per threat model?
- Are immutable retention/versioning and separated delete permissions enforced?
- Are encryption, KMS key retention, recovery credentials, and auditing in place?
- Does retention preserve points prior to late-discovered errors?
- Are full/incremental/log dependencies managed?

### 51.4. Recovery

- Does a runbook exist to stand up a new cluster/table without relying on the old source?
- Is there a plan to retrieve schemas, indexes, roles, configs, keys, and data logs?
- Are payment/notification/webhook consumers isolated?
- Are counts, sample hashes, business invariants, and permissions checked?
- Have actual RPO/RTO and key/cross-version restores been tested?
- Are owners, break-glass procedures, and recent drills established?

### 51.5. Observability

- Are latest verified recoverable point and backup age measured?
- Do job failures, integrity errors, and key failures trigger alerts?
- Are test restores scheduled with retained evidence?
- Are backup cost/storage growth and retention governed?

## 52. Exercise 1 — Is Replication a Backup?

A MongoDB replica set has three members across three AZs. An admin mistakenly runs DELETE on all orders for tenant T17; the command commits and replicates.

1. Draw the mutation timeline from primary to secondaries.
2. Why are the two secondaries not an "undeleted backup"?
3. If a secondary lags by 2 seconds, can you build a rollback strategy around catching data from it before it applies?
4. What restore points are needed to recover orders from before the DELETE?
5. Propose IAM/DB permissions to restrict bulk delete operations.

## 53. Exercise 2 — Distinguish the Three Mechanisms

Classify:

~~~text
A. DynamoDB Global Tables across two Regions.
B. Daily MongoDB storage snapshot, retaining 30 copies.
C. Cassandra SSTable snapshots on the same disks.
D. Verified copy to an object store in an independent account with immutable retention.
E. Continuously updated Redis replica.
F. PITR with a base backup and completely archived change logs.
~~~

1. Which mechanisms primarily serve HA?
2. Which mechanisms retain historical restore points?
3. Which mechanism exhibits clearer failure-domain independence?
4. What do B and C need to reduce common failure domains?
5. Does F still require key retention and restore testing?

## 54. Exercise 3 — RPO from a Snapshot Schedule

A system takes only 6-hour snapshots:

~~~text
00:00 snapshot
06:00 snapshot
12:00 snapshot
18:00 snapshot
14:35 incident
~~~

1. What is the closest restore point?
2. How much change time is at risk of loss?
3. What is the worst-case RPO under this schedule without log archival?
4. If business RPO=5 minutes, is this schedule sufficient?
5. Propose an alternative backup/PITR approach and how to measure the actual recoverable watermark.

## 55. Exercise 4 — RPO with Log Lag

A system has a 12:00 base snapshot and log archive from 12:00 to 14:33, with an incident at 14:35. The log archive is verified gap-free.

1. What is the latest recoverable point if the engine supports replay?
2. Approximately how wide is the data-loss window?
3. If log sequences from 14:10 to 14:12 were missing, how does the conclusion change?
4. If a bad DELETE occurred at 14:34, to what point should you recover?
5. Why is wall-clock time alone insufficient to confirm exact transaction boundaries?

## 56. Exercise 5 — End-to-End RTO Calculation

Disaster recovery takes:

~~~text
Detection/decision: 12 minutes
Provisioning:       18 minutes
Transfer:           70 minutes
Log replay:         25 minutes
Index rebuild:      35 minutes
Validation:         20 minutes
Cutover:            10 minutes
~~~

1. Calculate RTO if executed sequentially.
2. If some steps can run in parallel, how do you find the critical path?
3. Against a 90-minute RTO target, does the current plan pass?
4. If transfer is the bottleneck, propose warm standby/parallel transfer options.
5. Why does an API merely pinging the database before validation not count as recovered?

## 57. Exercise 6 — Independent Backups and Delete Permissions

The NoSQL source and all backups reside in one cloud account. The production admin role has permission to delete the cluster, snapshots, and bucket objects.

1. How does losing a single disk differ from compromising this role?
2. What four measures reduce the risk of destroying both source and backups together?
3. How should backup writer, recovery reader, and deletion admin be separated?
4. Does immutable retention require testing deletion behavior against the policy?
5. If the backup encryption key remains in the same compromised account, what risk stays?

## 58. Exercise 7 — Snapshot Consistency Across Shards

A sharded NoSQL cluster has three shards, snapshotted at 10:00:00, 10:00:20, and 10:00:45 respectively. A transaction transfers value across shards at 10:00:10.

1. Why might the set of snapshot files not represent a consistent cut?
2. When do snapshots require engine-aware coordination?
3. Can a write barrier/quiesce help, and what availability trade-off does it carry?
4. Is NTP synchronization alone sufficient?
5. Propose a test to detect a "debit present, credit absent" state.

## 59. Exercise 8 — Broken Incremental Chain

A backup chain:

~~~text
Full F0 -> Incremental I1 -> Incremental I2 -> Incremental I3
~~~

`I2` is deleted due to a misconfigured lifecycle policy, leaving `F0`/`I1`/`I3`.

1. Can `I3` be reliably restored?
2. Why is checking that `I3` exists insufficient?
3. Which dependencies must the retention policy understand?
4. Propose integrity/catalog checks prior to pruning old backups.
5. What risk does a new independent full base mitigate?

## 60. Exercise 9 — MongoDB Logical Dump

A `mongodump` job reads 10 million documents over 45 minutes while the application continues writing orders.

1. Why might the dump fail to reflect a single point in time without a consistency mechanism?
2. How do `mongodump` and storage/database snapshots differ?
3. Which consistency workflows does the oplog support within engine limits?
4. Why should a replica-set oplog option not be assumed to solve sharded clusters generally?
5. Post-restore, how should indexes, roles, schemas, and application query behavior be verified?

## 61. Exercise 10 — DynamoDB Global Tables and PITR

A table uses Global Tables across Region A and B. An admin accidentally deletes an item in A, and the delete replicates to B.

1. Global Tables protect node/Region availability, yet which failure remains unaddressed?
2. How does PITR differ from Global Tables?
3. If restoring to a new table, which configs/permissions must the Java application update?
4. Can Streams substitute indefinitely for PITR?
5. If surviving account compromise is required, propose a backup isolation strategy.
6. Post-restore, how should GSIs, TTL, streams, capacity, and IAM be verified?

## 62. Exercise 11 — Cassandra On-Node Snapshots

A Cassandra cluster has `RF=3`, runs `nodetool snapshot` per node, and keeps SSTable snapshot files on local disks.

1. Why doesn't `RF=3` solve accidental deletes?
2. Why aren't local-disk snapshots independent of node failure?
3. How should schemas, token ranges, versions, and SSTable files be inventoried?
4. Propose copying/verifying to object storage with separated permissions and retention.
5. For commitlog-based PITR, what log archival and gap-detection conditions are needed?
6. Why can restoring from nodes at arbitrary timestamps be inconsistent?

## 63. Exercise 12 — Redis Replicas, RDB, and AOF

A Redis service holds session keys and several critical counters. It has a replica and AOF on the primary, without copying AOF/RDB off-host.

1. Replicas handle node failure, yet do they preserve history before an accidental `FLUSHALL`?
2. Can the AOF record `DEL`/`FLUSHALL` commands?
3. Under what conditions can RDB recover to an earlier point?
4. If the node's disk fails, does the local AOF survive?
5. If Redis were purely a rebuildable cache, how would backup requirements differ from authoritative counters?
6. How should sensitive session tokens inside RDB/AOF be protected?

## 64. Exercise 13 — OpenSearch Snapshots vs. Shard Replicas

A search index holds 300 million documents, three replica shards, and a snapshot repository in the same account. A new reindex script accidentally drops 30% of records, and replicas follow the new index.

1. Can replicas still recover the old index?
2. Which snapshot should be chosen to avoid the faulty reindex?
3. If the canonical MongoDB source remains accurate, can the index be rebuilt? What is the RTO trade-off?
4. What permissions and retention does the snapshot API repository need?
5. Post-restore, how should mappings, aliases, analyzers, index templates, and query result counts be checked?

## 65. Exercise 14 — Outbox/Kafka Is Not an Infinite Backup

A service retains Kafka events for 7 days; Orders have been created for 18 months. The team wants to rebuild the entire read model by replaying current Kafka.

1. Why is 7-day retention insufficient?
2. What kind of base snapshot or event archive is required?
3. How can replayed events duplicate or arrive out of order?
4. When an event triggers a payment side effect, should it be replayed to the payment provider?
5. How do you prove the event archive is independent of the source account and readable under old schemas?

## 66. Exercise 15 — Restoring One Record Without Rolling Back Everything

At 09:00 there is a snapshot. At 10:00 a user accidentally deletes O101. Between 10:00 and 10:10 the system receives 2,000 valid writes for other orders.

1. If doing a full restore to 09:00, which writes are lost?
2. How can you restore the snapshot to an isolated cluster and extract only O101?
3. If O101 was already recreated on the current source, what condition must the repair check?
4. Design `operationId`/`expectedVersion` for the repair command.
5. When search/cache still hold negative entries for O101, what post-repair step is needed?
6. What audit trail must be preserved?

## 67. Exercise 16 — Lost Encryption Key

An encrypted NoSQL backup is stored in a vault for 1 year. After rotating the KEK, the team deletes all old key versions. Restoring from a 6-month-old snapshot fails with a Decrypt error.

1. Are the backup files still intact?
2. Why is byte-level integrity insufficient for restorability?
3. What key retention and restore drills are required?
4. If key material is destroyed with no recovery path, can the old backup be decrypted?
5. Propose a policy linking backup retention to key lifecycle.
6. If backups are copied cross-account, what KMS/Region permissions must be reviewed?

## 68. Exercise 17 — Misleading Dashboard

A dashboard displays:

~~~text
Last backup job: SUCCESS, 2 minutes ago.
Last validated restore point: 3 hours ago.
Business RPO: 15 minutes.
Last restore drill: 11 months ago.
~~~

1. From these figures, can you claim a 15-minute RPO is met?
2. Why doesn't job success automatically make a new restore point verified?
3. Which alerts should fire immediately?
4. What must be considered when scheduling restore drills?
5. Which metrics prove backup immutable locks are applied?

## 69. Exercise 18 — RTO with 3 TB

You have 3 TB of data (decimal), effective download speed of 300 MB/s, plus 1.5 hours for index rebuild and 30 minutes for validation.

1. Calculate transfer time.
2. If steps are sequential, what is the minimum RTO from these parts?
3. If business RTO=2 hours, is the current plan feasible?
4. Which architectural changes reduce RTO: warm standby, partial restore, parallelism, colocated backups?
5. Why doesn't a 10 Gbps network guarantee corresponding restore throughput?

## 70. Exercise 19 — Designing a Multi-Layer Backup Plan

A multi-tenant SaaS uses:

~~~text
MongoDB: canonical orders
DynamoDB: idempotency ledger
Redis: cache and sessions
OpenSearch: catalog search
Kafka: outbox/event stream
KMS: application encryption keys
~~~

1. Classify canonical vs. derived data.
2. Write separate RPO/RTO targets for order creation, payment idempotency, search, and sessions.
3. Choose replication/HA, snapshots, PITR, and immutable backups per service.
4. Design backup IAM/account/Region isolation.
5. Design the restore ordering and side-effect reconciliation.
6. Propose how to prevent sending emails/charges during isolated DR tests.
7. Write a verification checklist covering counts, versions, indexes, keys, streams, and ACLs.
8. Propose metrics and drill frequency for each layer.

## 71. Exercise 20 — Combined Accidental Delete and Compromise Drill

Suppose:

~~~text
09:00: Latest good independent backup.
09:40: Admin credential exposed.
09:45: Attacker deletes many records and attempts to delete snapshots.
09:47: Deletes replicate across AZs.
10:00: Security detects the incident.
10:05: Production still receives some valid writes.
~~~

Requirements:

1. Immediately define the affected failure domains.
2. Explain why replicas are insufficient.
3. Verify whether the backup repository genuinely separates credentials/immutability.
4. Select the last known good restore point and bound potential data loss.
5. Design how to stop the attacker from reaching the recovery account.
6. Restore to an isolated environment and verify data was not tampered with prior to the incident.
7. Reconcile valid writes from 09:00 to 10:05 without reapplying malicious mutations.
8. Reconcile downstream orders/payments/notifications.
9. Design canary/cutover/fencing to avoid split brain.
10. Measure actual RPO/RTO and produce a post-incident report.

## 72. Summary: Replication to Keep Running, Snapshots for Checkpoints, Independent Backups for a Way Back

These three mechanisms can coexist in a NoSQL system, yet must never be conflated:

1. **Replication serves availability/durability per protocol.** It does not keep history by default and usually propagates accidental DELETEs/updates alongside valid writes.
2. **Snapshots preserve state at a point in time.** Recovery value depends on consistency, checkpoints, storage, and readability via supported tools.
3. **Independent backups protect against correlated failures.** Separate permissions, accounts/Regions/storage per threat model, with retention/immutability, encryption, and restore testing.
4. **PITR requires base data and complete change history.** Oplogs, WALs, commitlogs, CDC, or AOF are not automatically independent, indefinite PITR archives.
5. **RPO measures restore-point freshness; RTO measures time to restore business operation.** Neither can be inferred solely from snapshot frequency, replica counts, or file download speed.
6. **Snapshot consistency must match topology.** Combining files from arbitrary shards/nodes/times can create an invalid state that never existed.
7. **Retention must keep multiple generations.** The latest copy may already contain late-discovered corruption; incremental chains need complete dependencies.
8. **Backups are unusable without keys/schemas/tool compatibility.** Retain KMS references, data key versions, index metadata, and recovery identities, and test restoring historical backups.
9. **Isolating restores before cutover lowers risk.** Selective records can be recovered without rolling back thousands of valid post-snapshot writes.
10. **Multi-service systems need business reconciliation.** Restoring Order DB does not automatically reverse Payment captures, Inventory reservations, emails, or outbox events.
11. **NoSQL engines differ.** MongoDB replica sets and oplog, DynamoDB Global Tables/PITR, Cassandra SSTable snapshots, Redis RDB/AOF, and search repository snapshots each carry distinct contracts.
12. **Observe real recovery points.** Backup job `SUCCESS` does not prove the latest recoverable point advanced; integrity checks, key access, and restore drills are essential.
13. **Backup security is part of data security.** Immutable retention, IAM separation, vault policies, auditing, and privacy/retention controls reduce blast radius.
14. **Recovery must be rehearsed at realistic scale.** RTO can be dominated by data volume, networking, index rebuilds, cold caches, and approval latency.
15. **The ultimate goal is business correctness.** Record counts, checksums, tenant isolation, idempotency, and reconciliation matter just as much as starting the cluster.

When evaluating any claim that "we already have three copies of the data," ask:

> **"If an accidental delete or compromised admin account wipes out every replica right now, where can we retrieve a clean pre-error state, with which permissions and keys, and have we proven we can restore it accurately within RPO/RTO?"**
