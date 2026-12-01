# Distinguishing Replication from Recoverable Backups

A NoSQL system with three replicas across three servers can still lose data. If an application executes an accidental delete, all three replicas can receive and apply that exact same delete. The cluster remains healthy and replicas stay in sync, yet business data is gone.

This is why we must distinguish **replication** from **backups**:

- **Replication** maintains one or more live copies of **current state** for availability, node/zone fault tolerance, optional read scaling, and minimizing downtime.
- **Backups** preserve **recoverable historical states**, typically as point-in-time snapshots plus logs, to rescue data when current state is corrupted, accidentally deleted, or no longer trustworthy.

Replication and backups may both copy data, yet their purpose, retention duration, protected failure scopes, and recovery workflows differ. For true resilience, do not ask only "how many copies exist?"—ask "which valid historical state can we restore, how fast, and across which failures?"

This lesson belongs to the **Storage and Durability** chapter of **NoSQL Databases**. Examples come from MongoDB, Cassandra, DynamoDB, and Redis. Exact commands, backup tooling, retention, and PITR capabilities depend on product version, service tier, and topology.

## 1. What Problem Does Replication Solve?

Suppose a replica set has one primary and two secondaries:

~~~text
              Application
                   |
                   v
               Primary A
                 /   \
                v     v
        Secondary B  Secondary C
~~~

When one node fails, the database can fail over to a surviving node, elect a new leader, or keep serving under its configured quorum/failover protocol.

Replication typically helps with:

1. **Availability:** reduces downtime when one or a few nodes fail.
2. **Hardware fault tolerance:** avoids relying on a single disk or machine.
3. **Read scaling:** some systems allow reading from replicas, trading off freshness.
4. **Geographic placement:** mitigates zone or region loss per design.
5. **Preserving acknowledged writes:** write acknowledgments/quorums contribute to durability within a specific fault model.

However, replication generally **does not keep old state indefinitely after a valid mutation applies**. A replicated delete is just another system operation.

### Common Replication Models

| Model | Idea | What to check |
|---|---|---|
| Primary–secondary | One leader accepts writes; followers replicate | Failover, lag, rollbacks, write concern |
| Leaderless / quorum | Multiple replicas coordinate reads/writes | Consistency level, read repair, conflicts |
| Multi-writer | Multiple nodes accept writes simultaneously | Conflict resolution, ordering |
| Synchronous | Waits for replica confirmations before returning success | Latency, durability, and quorum scope |
| Asynchronous | Replicas receive changes afterward | Lag and recent writes lost on failover |
| Cross-region | Replicates to another geographic region | Latency, cost, and propagated logic bugs |

Replica count alone does not determine per-write safety. Read the DBMS's replication protocol and acknowledgment settings.

## 2. What Is a Backup?

A **backup** is a collection of data, snapshots, and supporting metadata retained to **reconstruct database state** after an incident. It can take forms such as:

- Full database snapshot at a supported consistent point.
- Incremental backup recording changes since the prior backup/checkpoint.
- Differential backup relative to the latest full backup.
- Continuous log stream replayable to a target timestamp.
- Logical export re-importable into a cluster.
- Physical backup of data files/blocks plus required metadata.
- Provider-managed backups with explicit restore APIs and recovery windows.

Backups generally do not serve live user queries directly. They require retention policies, deletion protection, integrity verification, and **tested restore procedures**.

### When Can You Say "The Backup Is Usable"?

Seeing "backup job succeeded" is not enough. Answer:

1. Does the backup include all collections/tables, schemas, and metadata?
2. Is it consistent across transactions or shards?
3. Can it be decrypted with still-accessible keys?
4. Does the backup survive if the production account or cluster is destroyed?
5. To which points in time can it restore?
6. Which software versions can read it?
7. Can the application start cleanly against restored data?
8. Can business correctness be reconciled after restore?
9. Does actual restore duration meet your target?

An existing file that won't open, lacks required logs, or lost its decryption key is not a viable recovery plan.

## 3. Replication vs. Backup Comparison Table

| Dimension | Replication | Backup |
|---|---|---|
| Goal | Availability and maintaining current state | Recovering state at a chosen point in time |
| Data copied | Live ongoing mutations | Historical snapshots/logs or recovery points |
| Accidental delete | Usually propagates the delete | Can roll back before the delete |
| Logic bug | Can replicate bad writes | Can preserve clean pre-bug state |
| Node failure | Can fail over quickly | Can restore, though slower |
| Direct read serving | Some replicas serve queries | Usually not on production read paths |
| Key latency metric | Replication lag, failover time | Backup lag, restore time |
| Fault isolation | Topology-dependent | Needs independent storage and identity |
| Historical retention | Not by default | Core purpose |
| Measurements | Health, lag, quorum, availability | RPO, RTO, restore success, retention |
| Substitutable? | No | No |

Replication keeps you **running** through many node failures. Backups let you **go back to known-good data** when live copies are no longer right.

## 4. Example: An Accidental Delete Replicated Perfectly

A company uses a three-member MongoDB replica set for an `orders` collection. At 15:00, a script accidentally deletes all Orders for tenant `shop-17`.

~~~javascript
// Dangerous illustrative scenario — DO NOT execute.
db.orders.deleteMany({ tenantId: "shop-17" });
~~~

Timeline:

~~~text
14:55  Clean recovery point exists before error
15:00  Primary accepts erroneous deleteMany
15:00+ Secondary B applies the deletion
15:00+ Secondary C applies the deletion
15:03  Operations discovers missing data
~~~

At 15:03, the cluster may still show:

- Three healthy nodes.
- Negligible replication lag.
- Configured write concern satisfied.
- Normal request serving.

Yet **all three copies hold the deleted state**. Failing over to B or C will not recover those Orders once the deletion replicated.

Backups/PITR can restore state prior to 15:00, provided a clean point remains inside the recovery window and artifacts are restorable.

### Lesson

Replication faithfully reproduces **whatever the database was told to do**, without checking whether every command matched human business intent. Backups provide **a way back from a bad decision**.

## 5. Threat Model: Which Incidents Does Each Protect Against?

| Incident | Replication | Backup | What to watch |
|---|---|---|---|
| Single drive failure | Usually helps | Helps | Replicas minimize downtime |
| Single node death | Usually helps | Helps | Failover is usually faster than restore |
| Availability zone outage | If multi-zone with quorum | If stored outside fault domain | Verify topology |
| Whole-region outage | Cross-region if designed | Cross-region backups | DR procedures need drills |
| Accidental collection drop | Usually no | Yes if clean point exists | May need selective restore |
| Bad data migration | Bad state propagates | Can roll back pre-migration | Data consistency |
| Silent bug corrupting data for days | No | Only if retention spans back far enough | Detection window |
| Ransomware | Replicas can be hit too | Only if isolated and protected | IAM, immutability |
| Compromised credentials | Can wipe all replicas | Can be wiped if same permissions | Control-plane isolation |
| Lost encryption key | Cannot decrypt affected data | Backups useless without keys | Key recovery |
| Search index corruption | Can rebuild | Can restore/rebuild | Projection RTO |
| Loss of cluster and backups in same account | No | No | Separate fault domains |

Design multiple defense layers per failure class rather than relying on slogans like "data is always safe."

## 6. Fault Domains and Correlated Failures

A **fault domain** is a blast radius that fails together: disk, node, rack, availability zone, region, cloud account, vendor, or control plane.

Three replicas on three hosts in one rack can lose power together. Three replicas across zones survive a single-zone outage better, yet still apply the same bad delete.

A backup stored inside the same admin account with unrestricted delete permissions can be wiped alongside production if that account is compromised.

Consider all domains:

- **Physical fault domain:** hardware, networking, location.
- **Logical fault domain:** application bugs, bad data, migrations.
- **Administrative fault domain:** accounts and deletion permissions.
- **Security fault domain:** credentials, keys, ransomware.
- **Operational fault domain:** automation scripts and human operators.

**Geographic distance helps against physical outages, not against logical errors or compromised credentials.**

## 7. Replication Lag Is Not Retention

Two numbers often confused:

~~~text
Replication lag: 2 seconds
Backup retention: 30 days
~~~

**Replication lag** measures how far behind a replica is from the primary/source per engine semantics.

**Backup retention** specifies how long historical recovery points or backup chains are kept.

Zero lag can simply mean every replica already applied a bad delete. Thirty-day retention preserves pre-error points, yet **does not promise a 2-second restore**.

For backups, also distinguish:

- Backup creation schedule.
- Latest recoverable point.
- Recovery window.
- Retention policy.
- Restore throughput.
- RPO and RTO.

## 8. Write Acknowledgments and Durability Are Not PITR

In NoSQL, settings like write concern, quorum, journaling, WAL/AOF, consistency levels, and replica counts govern when a write is acknowledged and how it survives crashes or failovers.

These settings matter, yet **differ from rolling back to older state**.

Suppose a buggy update runs:

~~~javascript
db.products.updateMany(
  { tenantId: "shop-17" },
  { $set: { status: "INACTIVE" } }
);
~~~

If acknowledged and persisted across replicas, that wrong update is now extremely durable. Durability **preserves writes**—it does not judge whether **a write was business-correct**.

Restoring pre-bug state requires backups, complete event/audit trails, and reliable rollback/reconciliation workflows.

## 9. Common Backup Types

### Full Backup

Captures a complete dataset at a supported consistent point. Usually serves as the base for incrementals or logs.

### Incremental Backup

Captures changes since the previous backup/checkpoint as defined by the tool.

~~~text
Sunday: Full F0
Monday: Incremental I1
Tuesday: Incremental I2
Wednesday: Incremental I3
~~~

Restoring Wednesday may require `F0 + I1 + I2 + I3`. If any link in the chain is missing or corrupt, final state may be unrecoverable.

### Differential Backup

Captures changes since the latest full backup:

~~~text
Sunday: Full F0
Monday: Differential D1 (since F0)
Tuesday: Differential D2 (since F0)
Wednesday: Differential D3 (since F0)
~~~

Restoring Wednesday uses `F0 + D3`. Differential size grows over time until the next full backup.

### Continuous Log Backup

Captures ordered mutations after a base snapshot, enabling point-in-time recovery when tooling supports consistent replay.

**Terminology varies across products.** A managed backup service may store incremental blocks internally while presenting a continuous recovery timeline to users.

## 10. A Snapshot Is Not Automatically an Independent Backup

Snapshots can exist at multiple layers:

- Volume / virtual disk.
- Filesystem.
- Database engine.
- Managed cloud storage.
- Collection or logical export.
- Base snapshot for PITR.

A snapshot sitting in the same storage account, deletable by production credentials, or missing logs needed for database startup is not resilient enough.

Ask:

1. Is the snapshot **crash-consistent** or **transaction-consistent**?
2. Do all volumes/shards share the same checkpoint?
3. Are WAL/oplog/metadata included for recovery?
4. Can it restore if the source environment is completely gone?
5. Is it protected against accidental or malicious deletion?
6. Do decryption keys still exist?
7. Have we tested booting the engine from that snapshot?

### Crash-Consistent vs. Application-Consistent

A volume snapshot resembles the disk state right after sudden power loss. Databases can crash-recover if the snapshot meets engine requirements and includes needed files/logs.

**Application-consistent** further requires cross-collection or cross-service state not to break business invariants. Snapshotting the Order DB at 09:02 and the Payment DB at 09:00 does not automatically yield a logically consistent snapshot across the whole business flow.

Never copy a live database's open data directory ad hoc and assume you have a usable backup.

## 11. Point-in-Time Recovery (PITR)

**PITR** is the ability to recover to a chosen target time inside a recovery window supported by the service or tool.

Example:

~~~text
01:00  Base snapshot B0
01:00–08:42  Archived changes/logs
08:43  Accidental delete command
~~~

With a valid snapshot and unbroken log chain, the system can recover state **just before 08:43**, subject to the tool's supported granularity.

A PITR workflow typically requires:

1. Valid base backup.
2. Continuous log/change stream.
3. Checkpoint metadata and transaction ordering.
4. Accurate replay up to the target point.
5. Handling cross-shard consistency.
6. Post-restore database verification.

**PITR does not automatically support every exact millisecond in history.** Time bounds, granularity, and consistency follow the specific product's API.

## 12. Oplog, WAL, CDC, and Backup Logs Are Not Identical

| Mechanism | Primary purpose | Sufficient alone as long-term backup? |
|---|---|---|
| WAL/journal | Crash recovery, durability | No |
| MongoDB oplog | Replica set replication | No |
| CDC/change stream | Observing/shipping changes | No |
| Event bus | Service integration, event delivery | No |
| Audit log | Activity tracking and reconciliation | No |
| Archived log for PITR | Stores change history for restore | One component of PITR |

Oplogs and event streams have bounded retention, lack base state, or lack metadata/consistency required for database replay. You need **dedicated backup tooling that actively captures and protects** all required pieces.

An event bus carrying `OrderConfirmed` does not necessarily hold complete state for every Order to rebuild the database. Event sourcing can deliberately design replayability, yet it never appears automatically just because a system emits events.

## 13. What Is RPO?

**Recovery Point Objective (RPO)** is the maximum acceptable data-loss window when recovering under a defined fault scenario.

Examples:

- RPO = 15 minutes: aim to recover to a point no more than 15 minutes before the incident.
- RPO = 1 hour: up to one hour of recent valid mutations could be lost.
- Near-zero RPO: demands much stricter architecture and guarantees; weigh costs and risks explicitly.

With only a daily full backup at 00:00, an incident at 23:59 risks losing nearly 24 hours of valid changes.

A conceptual measurement:

\[
\text{Observed recovery gap}
=
\text{Failure time}
-
\text{Latest valid recoverable point}
\]

Notice the word **valid**. The newest backup might already contain bug-corrupted data, forcing you to step further back to the last clean point.

RPO is a **target**, not a guarantee achieved merely by turning backups on.

## 14. What Is RTO?

**Recovery Time Objective (RTO)** is the target duration to restore service to an acceptable operational state after an incident as defined by the organization.

It can include:

1. Incident detection and triage.
2. Stopping ongoing data destruction.
3. Selecting the restore point.
4. Provisioning a safe environment.
5. Downloading and decrypting backups.
6. Restoring base data and replaying logs.
7. Rebuilding required indexes and configs.
8. Verifying consistency and invariants.
9. Cutting over traffic.
10. Post-cutover monitoring.

For instance, a 5 TB backup may restore cleanly yet take 8 hours to rebuild. If RTO is 30 minutes, the system misses its objective even though all data eventually comes back.

### RPO and RTO Answer Two Different Questions

| Target | Question |
|---|---|
| RPO | How much recent data can be lost? |
| RTO | How long can the service stay down? |
| Retention | How far back in history can we recover? |
| Replication lag | How far behind source state is a replica? |

Low RPO **does not automatically** yield low RTO. Recovering right up to the failure second can still take hours to restore.

## 15. Example: Designing a Strategy Around RPO/RTO

An Order system has these targets:

~~~yaml
objectives:
  rpoMinutes: 15
  rtoMinutes: 240
  recoveryWindowDays: 30
data:
  size: "2 TB"
  type: businessCritical
~~~

A strategy might include:

- Multi-availability-zone replicas for node/zone fault tolerance.
- Scheduled full/base backups.
- Continuous log capture or frequent incrementals to meet RPO.
- Storing backups in an isolated fault/control domain.
- Encryption, immutable retention, and tested key recovery.
- Automated infrastructure and data restore tooling.
- Periodic restore drills on the full 2 TB or validated representative scale.
- Tracking latest recoverable point and actual recovery duration.

You cannot prove from YAML alone that a schedule meets targets. Measure network throughput, restore speed, index rebuilds, log replay, and reconciliation in realistic environments.

## 16. Retention Must Account for Late-Discovered Bugs

Suppose a pricing bug starts writing bad prices on Nov 1 and is discovered on Nov 20. If backups retain only 7 days, every surviving recovery point already contains bad data.

Therefore retention must consider:

- Maximum time a silent bug might go undetected.
- Reconciliation and audit cycles.
- Privacy policies and deletion/anonymization obligations.
- Storage budget and cost.
- Historical transaction recovery needs.
- Migration rollback horizons.
- Continuity of base snapshots plus log chains.

**The newest backup is not always the best backup** for logical corruption. Identify the **last known-good point**.

## 17. 3-2-1-1-0 Is a Heuristic, Not a Guarantee

A widely cited reference heuristic for data protection:

- **3** copies of data under protection.
- **2** distinct media types or fault domains.
- **1** offsite copy.
- **1** immutable/offline or isolated copy immune to simultaneous deletion.
- **0** unverified errors thanks to testing/restore drills.

Never just count machines and declare safety. Three replicas receiving the same `DELETE` are not three historical recovery points. Three backups in the same account deletable by one credential still share a single failure mode.

What matters is **risk independence, historical depth, decryptability, recoverability, and verified drills**.

## 18. Isolating Backups from Production

A protection model:

~~~mermaid
flowchart TD
    A["Production NoSQL cluster"] --> B["Multi-AZ replicas"]
    A --> C["Backup job / CDC log archive"]
    C --> D["Separate recovery vault / account"]
    D --> E["Immutable retention"]
    D --> F["Isolated restore environment"]
~~~

Controls:

- Separate backup accounts/vaults from production application permissions.
- Use least-privilege IAM for backup writers.
- Strictly restrict accounts allowed to delete backups or shorten retention.
- Apply immutable/WORM policies where appropriate.
- Restrict access and audit all restore operations.
- Maintain tested, approved break-glass emergency access.
- Ensure no single leaked secret can wipe both production and backups.

**Object-storage versioning alone is not immutable backup** if a credential can delete versions or purge buckets.

## 19. Immutable Backups and Ransomware

Ransomware can encrypt or wipe live systems and hunt down backups. Properly configured immutable backups reduce the risk of premature deletion.

Remaining risks include:

- Backups taken after data was already corrupted.
- Lost encryption keys.
- Super-admin accounts able to bypass certain retention modes.
- Retention windows that are too short.
- Restoring into an environment that is still compromised.
- Copies holding personal data whose retention violates privacy rules.

Immutability is one layer—it does not replace **identifying a clean point and restoring safely**.

## 20. Encryption and Key Management

Backups can concentrate more sensitive data than any single API. Use:

- Encryption in transit and at rest.
- Least-privilege key access.
- Disciplined key rotation policies.
- Auditing of all backup and key access.
- Emergency key-recovery procedures.
- Testing decryption with the actual emergency workflow.
- Ensuring keys never live solely inside the production environment at risk.

A backup with valid checksums whose decryption key was permanently deleted **cannot be restored**. Key management is part of durability.

## 21. Backups Must Be Business-Consistent

Suppose there are three collections:

~~~text
orders
payments
inventoryReservations
~~~

Timeline:

~~~text
09:00:00  Payment = PENDING, Order = PENDING
09:00:01  Payment = SUCCEEDED
09:00:02  Order = CONFIRMED
~~~

If `orders` is backed up at 09:02 while `payments` was backed up at 09:00, restoring yields:

~~~text
Order = CONFIRMED
Payment = PENDING
~~~

Both files are readable and pass checksums, yet **the combined state is inconsistent**.

### Consistency Levels

| Level | Meaning |
|---|---|
| File-level | Files/blocks snapshotted per storage mechanics |
| Crash-consistent | Database can recover as if from a crash |
| Transaction-consistent | In-scope transactions are not torn mid-commit |
| Cross-shard consistent | Shards and routing metadata align at a supported state |
| Application-consistent | Invariants across collections/services are preserved or reconciled |

Never assume independent per-node or per-collection snapshots at different timestamps produce a consistent distributed restore.

## 22. Backing Up Sharded Clusters

A sharded NoSQL cluster splits data across shards plus routing metadata.

Backups must account for:

1. All participating shards.
2. Config/routing metadata.
3. In-flight transactions and range/chunk migrations.
4. Checkpoints and log ordering across shards.
5. Index definitions and schemas.
6. Supported configs/versions on restore.
7. Post-restore verification counts and invariants.

Copying files from one node per shard at arbitrary times **does not yield** a consistent cluster-wide backup. Use topology-aware backup and PITR tooling.

## 23. MongoDB Replica Sets and Backups

A MongoDB replica set replicates data across members and supports failover. Checking status:

~~~javascript
rs.status();
~~~

This inspects replica set health—**it does not create a backup**.

### Write Concern and Majority

Write concern such as `majority` governs acknowledgment count and durability per semantics/config. It handles certain node/leader failures, yet does not make an erroneous update automatically undoable.

### The Oplog Is Not Infinite History

MongoDB's oplog exists for replication. If backup tooling captures base snapshots plus full oplog slices, it can provide PITR within its supported window. **Merely running an oplog in a replica set does not give you long-term backups.**

### Logical vs. Physical Backups

- **Logical backup/export:** exports documents via appropriate tools; verify consistency while writes are occurring.
- **Physical backup:** copies data blocks/files per supported tools; requires matching logs, metadata, and versions.

Running a live export while production mutates does not automatically yield a transaction-consistent snapshot across all collections/shards. Use topology-supported backup procedures.

## 24. Is a Delayed Replica a Backup?

A replica configured with an intentional delay behind the primary provides extra time to spot an accidental delete before that replica applies it. It can serve as an extra safety net.

However, it **does not replace backups** because:

- Delay window and rescue horizon are bounded.
- It can share infrastructure/control-plane faults.
- If detected late, it applies the bad operation too.
- It does not offer multiple arbitrary restore points.
- It can fall behind oplog retention or suffer node failures.
- Extracting clean data requires care so bad writes don't keep replicating.

Never rely on a delayed replica as your sole protection against logical errors.

## 25. Cassandra: RF Differs from Snapshot Backups

In Cassandra, **replication factor (RF)** sets how many replicas store each partition per placement strategy. It is not the number of historical backups.

Consistency levels like `ONE`, `QUORUM`, and `ALL` govern API read/write guarantees, not rolling back an accidental `DELETE`.

Once a delete is accepted, tombstones and sync/repair converge replicas toward that deletion. **Repair is not an undo tool for deleted data.**

### Cassandra Snapshots and Restores

Cassandra supports SSTable snapshots (e.g., via `nodetool snapshot` in supported versions). Yet true DR requires:

- Capturing all token ranges/data per topology.
- Backing up schema/keyspace metadata and config.
- Understanding snapshot consistency across nodes.
- Shipping snapshots to independent storage.
- Documented full-cluster or table restore workflows.
- Handling tombstones, timestamps, and post-restore repairs per guidelines.
- Incremental backups if RPO demands them.

Uncoordinated per-node snapshots do not automatically form a cluster-consistent backup.

## 26. DynamoDB: Global Tables Differ from PITR

DynamoDB Global Tables replicate data across regions under supported architecture, aiding multi-region availability and locality.

Yet a valid delete replicates across regions too. **Cross-region replication does not recover deleted records.**

DynamoDB also provides managed on-demand backups and Point-in-Time Recovery (PITR) per tier/config/retention.

Remember:

- Global Tables is replication.
- On-demand backup is a saved restore point.
- PITR lets you pick a timestamp inside the supported window.
- Restores typically create a new table resource per service mechanics rather than rewinding a live production table in place.
- Post-restore, verify GSIs, streams, TTLs, policies, tags, and integrations per docs.
- Application cutover and data reconciliation remain separate operational tasks.

Never assume "Global Tables is enabled" means "we are protected from accidental deletes."

## 27. Redis: Replicas, Persistence, and Backups

Redis offers several state-protection mechanisms:

| Mechanism | Role |
|---|---|
| Replica | Live copy of active data |
| RDB snapshot | Point-in-time state dump |
| AOF | Append-only command persistence per Redis mechanics |
| Independent backup | Off-host RDB/AOF or artifacts with retention and restore workflow |

RDB/AOF help Redis recover from crashes/restarts, yet if files sit only on the lost host or share deletable credentials, they do not satisfy independent DR.

AOF is also not unlimited PITR history. Understand rewrite policies, `fsync` modes, and versioned backup storage.

### Is Redis a Cache or a Data Store?

If Redis can be rebuilt completely from an authoritative NoSQL source, losing Redis mainly hits performance/cold-start latency. If Redis holds sessions, queues, or unique state with no other source, RPO/RTO requirements change and demand dedicated backups.

Never assume every Redis instance is "just a cache."

## 28. Can Search Indexes and Read Models Simply Be Rebuilt?

In many architectures, search indexes, materialized views, and caches are derived data.

If the source remains intact, you can **rebuild** instead of restoring projection backups. Still ask:

1. Does the source contain enough data to rebuild everything?
2. Are required events/logs still retained?
3. How long does a full rebuild take?
4. Does rebuild speed satisfy RTO?
5. Can versions and document counts be reconciled?
6. Did the projection hold any fields missing from the source?

If a "read model" holds exclusive fields that cannot be regenerated, it has become a **source of truth needing backup protection**.

## 29. Don't Forget Dependencies Outside NoSQL

An Order system may span:

~~~text
NoSQL order document
  -> object storage attachments
  -> external payment provider
  -> email/notification system
  -> event broker
  -> authentication/tenant config
  -> encryption keys
  -> search projection
~~~

Backing up `orders` alone will not restore attachments, external payment state, or decryption keys. DR runbooks must map dependencies, authoritative sources, and restore order.

External services like payment providers have **real-world side effects**; never blindly replay all commands after a restore.

## 30. Post-Restore Event Replay Can Trigger Duplicate Side Effects

Suppose an Order was paid, yet the database restores to a moment before the consumer persisted its checkpoint. If the consumer re-reads the payment event and calls the provider again, duplicate charges can occur.

Define:

- Which events purely rebuild derived views.
- Which events trigger external side effects.
- Whether idempotency keys are stored accurately.
- Whether consumer offsets/checkpoints align with the restore point.
- Whether replay modes suppress emails and payment charges.
- What state external providers hold and how to reconcile them.

**A byte-perfect data restore can still break the business** if replays and side effects are uncontrolled.

## 31. Always Restore into an Isolated Environment First

Especially after deleting one tenant by mistake, never blindly overwrite production with an old backup. Doing so wipes valid transactions from all other tenants after the restore point.

Safe default:

1. Pick a clean pre-incident restore point.
2. Restore into an isolated environment with restricted network and permissions.
3. Disable automatic jobs with external side effects.
4. Check counts, IDs, statuses, and schemas.
5. Identify scope to recover: full system or a specific subset.
6. Reconcile valid changes that occurred after the restore point.
7. Choose full cutover or selective import/merge.
8. Reopen traffic only after core invariants pass verification.

**Selective restore** preserves other tenants' newer data, though unique keys, references, and linked state make it complex. No single method fits every incident.

## 32. Post-Restore Data Consistency Must Be Verified

Example checks for an order domain:

- `orderId` uniqueness.
- No invalid types or negative OrderLine quantities/prices violating rules.
- Totals match finalized snapshots.
- Payment records and Order statuses align.
- Inventory reservations are not double-applied.
- `productId` and `customerId` references stay within valid scopes.
- No cross-tenant data leakage.
- Events/outbox do not re-emit unauthorized side effects.
- Sensitive data honors retention/deletion policies.

Checksums verify byte integrity at one layer—they never prove business invariants.

## 33. Backup Testing Maturity Levels

| Level | Check | What it proves |
|---|---|---|
| 1 | Backup job runs and produces artifacts | Backup artifacts exist |
| 2 | Manifests/checksums pass | Artifacts are uncorrupted per check |
| 3 | Backups decrypt and open | Keys and tools still work |
| 4 | Database restore succeeds | Engine can load the data |
| 5 | Indexes/schemas/references valid | Structure is runnable |
| 6 | Application smoke tests pass | App can operate on restored data |
| 7 | Domain reconciliation passes | Data state satisfies business rules |
| 8 | Full DR drill and cutover | Real-world RPO/RTO readiness |

**Backup success does not equal restore success.** An organization that never runs restores may discover missing keys, incompatible tools, or excessive restore times only during an actual crisis.

## 34. What Must a Recovery Runbook Contain?

A runbook should include:

1. **Activation triggers:** node failure, logic corruption, region loss, breach.
2. **Roles and owners:** incident lead, DB operator, app owner, security.
3. **Containment:** stop bad scripts, revoke compromised credentials, pause risky consumers.
4. **Finding clean point:** audit/event logs, fault start time, restore point.
5. **Selecting artifacts:** base backups, incrementals, logs, and manifests.
6. **Provisioning infrastructure:** network, IAM, KMS, DB version, and topology.
7. **Restoring data:** via product-supported procedures.
8. **Verification:** types, indexes, schemas, transactions, domain invariants, permissions.
9. **Sync/reconcile:** valid changes occurring after the restore point.
10. **Cutover:** traffic routing and preventing split-brain.
11. **Post-cutover monitoring:** API errors, queues, index lag, consistency.
12. **Postmortem:** root cause, gaps, and remediation items.

Runbooks must remain accessible **even when primary production is down**, while staying protected from unauthorized access.

## 35. Restore Drills and Measuring RPO/RTO

Example drill specification:

~~~yaml
drill:
  scenario: "Restore tenant order data before logical deletion"
  objectives:
    rpoMinutes: 15
    rtoMinutes: 240
  target: "Isolated non-production environment"
  steps:
    - "Select valid restore point"
    - "Verify backup manifest and decryption keys"
    - "Provision isolated database"
    - "Restore base backup and required logs"
    - "Check indexes, schema and business invariants"
    - "Run application smoke tests"
    - "Measure data gap and recovery duration"
    - "Record findings and remediation"
  safety:
    overwriteProduction: false
    outboundPaymentsEnabled: false
    outboundNotificationsEnabled: false
~~~

This is a **template document**, not a runnable database configuration. Writing RPO/RTO in YAML proves nothing until measured against actual restore duration and recovery gaps in drills.

A drill report should log:

- Chosen backup/restore point.
- Actual recovery gap.
- Actual recovery duration.
- Manual steps and missing permissions encountered.
- Data loss or discrepancies discovered.
- Index rebuild duration.
- Failed API or domain checks.
- Action owners and next drill date.

## 36. Monitoring Replication Differs from Monitoring Backups

### Replication Metrics

- Node/replica health.
- Replication lag.
- Leader elections and failovers.
- Write acknowledgment and quorum failures.
- Engine repair/compaction backlogs.
- Disk/network apply rates.
- Zone and region health.

### Backup Metrics

- Latest successful backup.
- Latest **valid recoverable point**.
- Remaining recovery window adequacy.
- Missing incremental or log segments.
- Checksum/manifest errors.
- Backup storage and retention compliance.
- Key access and decryption readiness.
- Restore drill pass rate.
- Actual measured RPO and RTO.
- Document/collection drift found during reconciliation.
- Ability to restore if the source environment is completely wiped.

A dashboard showing replication lag = 0 **tells you nothing** about whether last month's backup can actually restore.

## 37. RPO/RTO Can Differ by Data Class

| Data | Common protection approach |
|---|---|
| Orders / payments | Tight PITR/backups, reconciliation, idempotent replay |
| Inventory | Replication and recovery respecting inventory invariants |
| Customer profiles | Backups, privacy controls, encryption, retention |
| Product catalog | Replication + backups, group-level recovery |
| Search index | Rebuild or snapshot depending on RTO |
| Cache | Rebuild while primary source remains intact |
| Audit records | Integrity, access controls, immutability, clear retention |
| Ephemeral telemetry | Aligned with retention policy and budget |

This is guidance; individual systems may weigh criticality differently. Never give core business records cache-grade backup policies just because both live in NoSQL.

## 38. Costs of Replication and Backups

Replication consumes:

- Storage across replicas.
- CPU/network for applying writes.
- Coordination/quorum overhead.
- Multi-zone/multi-region network traffic.
- Failover monitoring and operations.

Backups consume:

- Storage for full, incremental, and log retention.
- Isolated vaults and cross-region transfer.
- Object lock / immutability controls.
- Key management.
- Restore bandwidth.
- Temporary recovery environments.
- Engineering time for restore drills.

An RF=3 cluster pays substantial replica storage yet still needs historical backups. Conversely, dirt-cheap object-storage backups that take a full day to restore may miss business RTO.

**The true cost of backups includes timely recoverability**, not just $/GB/month.

## 39. Failover and Restore Are Two Different Decisions

~~~mermaid
flowchart TD
    A["Incident"] --> B{"Is current data state still valid?"}
    B -->|Yes| C{"Are replicas/regions healthy?"}
    C -->|Yes| D["Fail over per protocol"]
    C -->|No| E["Restore backups + infrastructure"]
    B -->|No| F["Identify clean data point"]
    F --> G["Select backup / PITR"]
    G --> H["Restore isolated + verify"]
    H --> I["Selective recovery or cutover"]
~~~

When a single node dies while data remains valid and healthy replicas exist, failover beats restore in speed. When every replica holds corrupted logical state, failover solves nothing.

Classify incidents as **availability incidents** vs. **data integrity incidents** before choosing recovery paths.

## 40. Common Mistakes

**"Three replicas equal three backups."** All three can apply the same bad `DELETE`.

**"Multi-region means data can never be lost."** Logic bugs and compromised credentials propagate across regions too.

**"Strong write concern lets you undo updates."** It strengthens durability, not historical rollback.

**"Oplog/AOF/WAL gives infinite PITR."** They serve specific roles with bounded retention.

**"A snapshot is always a valid backup."** It may lack isolation, consistency, logs, or restorability.

**"RPO is how long the app takes to recover."** That is RTO; RPO measures data rollback gap.

**"Green backup jobs mean we can restore."** Unverified without proving keys, versions, indexes, and integrity.

**"Good checksums mean business state is valid."** Corrupt business data can have spotless checksums.

**"Snapshots taken across shards on the same day are consistent."** Requires coordinated checkpoints, logs, and protocol support.

**"A delayed replica replaces backups."** Its rescue window is limited and it can share infrastructure faults.

**"Cassandra repair restores accidental `DELETE`s."** Repair converges replicas toward current state, including deletions.

**"DynamoDB Global Tables is PITR."** Multi-region replication and historical backups are separate.

**"Redis AOF on the primary host is a DR backup."** Lost together with the machine or credentials.

**"After restoring the source, replay all events."** Risks duplicate payments and emails.

**"To rescue one tenant, overwrite all of production with an old backup."** Wipes valid updates for every other tenant.

**"Immutable backups always restore."** Keys can be lost, backups may already hold corrupted writes, or restores may take too long.

## 41. Hands-On Exercises

### Exercise A — Accidental Delete Across Three Replicas

A cluster has three replicas. A command deleting 10,000 Orders is acknowledged and replicated.

**Question:** will switching leaders bring the data back?

**Suggested answer:** no, if replicas already applied the delete. You need backups/PITR or a trusted historical source.

### Exercise B — Computing Data-Loss Exposure

Full backups run every 6 hours with no log backups. Latest backup was at 06:00; failure occurs at 11:59.

**Question:** does that schedule protect a 15-minute RPO?

**Answer:** no. The gap to the latest backup is nearly 6 hours.

### Exercise C — Computing Recovery Time

Detection takes 20 min, backup download 30 min, restore 120 min, index rebuild 60 min, verification/cutover 45 min.

**Question:** is a 4-hour RTO met?

**Answer:** total is 275 minutes = 4 hours 35 minutes, exceeding 240 minutes.

### Exercise D — Late-Discovered Bug

A bug starts Nov 1 and is detected Nov 20; backup retention is 7 days.

**Question:** can you guarantee restoring pre-bug state?

**Answer:** no. Pre-Nov-1 points likely expired; investigate other sources/audit logs.

### Exercise E — Backup Missing Its Key

Backup files and checksums are intact, yet the encryption key is gone.

**Question:** can you restore?

**Answer:** no, unless decryption is possible. Key management is integral to DR.

### Exercise F — Skewed Collection Backups

Confirmed Orders were snapshotted at 09:02 while Pending Payments were snapshotted at 09:00.

**Question:** what is the issue?

**Answer:** restoring combines states violating business invariants. You need cross-collection consistency or reconciliation.

### Exercise G — Multi-Region Under One Delete Permission

Three regions share one admin account allowed to delete both clusters and backups.

**Question:** what major risk remains?

**Answer:** control-plane compromise. Separate accounts/permissions and enforce immutable retention.

### Exercise H — Event Replay

After restore, a broker replays `ChargePayment`, yet the payment provider already captured funds.

**Question:** how do you avoid double-charging?

**Answer:** check external state, idempotency keys, consumer checkpoints, and replay suppression modes.

### Exercise I — Cassandra RF=3

A wrong `DELETE` has been applied. Can `nodetool repair` recover the deleted rows?

**Answer:** no; repair is not a historical backup.

### Exercise J — DynamoDB Global Tables

A record is deleted in Region A and propagates to Region B.

**Question:** will failing over to B recover the row?

**Answer:** no. You need backups/PITR to a pre-error timestamp if supported.

### Exercise K — Redis AOF

Redis has AOF on the primary and one replica in the same rack. The entire rack fails.

**Question:** is DR protection sufficient?

**Answer:** no, unless independent backups or another authoritative rebuild source exist.

### Exercise L — Search Index After Restore

The source database restores to 10:00 while the search index still holds data from 11:00.

**Question:** can the search index act as the source of truth?

**Answer:** not by default. Rebuild or reconcile the projection against the restored source and manage freshness.

## 42. Checklist for Designing a NoSQL Backup Program

1. Classify source data, caches, projections, audit records, and sensitive fields.
2. Build a threat model: node, zone, region, bugs, accidental deletes, ransomware, credential compromise.
3. Define RPO, RTO, and recovery windows per data class.
4. Design replication for fault models and consistency requirements.
5. Choose full/incremental/log/PITR per engine and topology.
6. Ensure consistency across collections, shards, and metadata.
7. Store backups outside production's fault and control domains.
8. Design IAM, immutable retention, encryption, and key recovery.
9. Include external blobs, configs, schemas, indexes, and dependencies.
10. Build restore runbooks, selective recovery, and cutover procedures.
11. Guard event replays and external side effects.
12. Drill restores in isolated environments.
13. Measure latest recoverable point, actual RPO/RTO, and integrity.
14. Improve based on drill outcomes, not just job statuses.

Example contract:

~~~yaml
dataProtection:
  system: OrderNoSQL
  owner: OrderPlatform
  objectives:
    rpoMinutes: 15
    rtoMinutes: 240
    recoveryWindowDays: 30
  replication:
    purpose: highAvailability
    topology: multiAvailabilityZone
  backup:
    purpose: historicalRecovery
    baseSnapshot: scheduled
    changeCapture: continuousIfSupported
    pitr: required
    isolation:
      separateAccount: true
      immutableRetention: required
    encryptionKeyRecovery: documentedAndTested
  restore:
    target: isolatedEnvironmentFirst
    businessInvariantChecks: required
    externalSideEffects: disabledUntilReviewed
  drill:
    cadence: quarterly
    metrics:
      - latestValidRestorePoint
      - actualRecoveryDuration
      - consistencyResults
~~~

This is a **design documentation template**, not an executable NoSQL config. Objectives written here must be proven through real configuration and drills.

## 43. Conclusion

**Replication** maintains multiple copies of **current state**, keeping systems available across node, zone, or region failures per architecture. **Backups** preserve the ability to recover **valid past states**, defending against accidental deletes, bad writes, compromises, and total environment loss.

A system can have rock-solid replication yet still lose data to an erroneous `DELETE`; have frequent backups that restore too slowly; have immutable backups missing their decryption keys; or restore exact bytes only for uncontrolled replays to trigger duplicate external transactions.

The decisive question is not **"how many copies do we have?"** but:

> **If a specific incident strikes, what is the latest valid state we can recover, does that copy survive outside the blast radius, and how long until the application operates accurately again?**

A trustworthy NoSQL durability program combines **appropriate replication + independent backups + deliberate retention/PITR + tested restore procedures + measured RPO/RTO**. Only when a restore succeeds and recovered data passes business validation has a backup truly done its job.
