# Change Logs, Point-in-Time Recovery, and Per-System Support Conditions

A backup taken at 01:00 does not necessarily rescue data written at 13:45 if the database fails at 13:50. Conversely, having a **change stream**, **commit log**, **oplog**, **append-only file**, or **CDC** does not mean you can restore the database cleanly to 13:44:59 either. Those logs serve different purposes, retention scopes, orderings, and application mechanics.

**Point-in-time recovery (PITR)** is the ability to return data to a **chosen recovery point within a supported time window**, rather than only to the time of the most recent full backup. In practice, PITR usually depends on a combination of a **consistent base backup/snapshot + continuous replayable change history**, or a managed backup service providing an equivalent protocol. Even "point-in-time" must account for timestamp precision, transaction boundaries, cross-shard consistency, and *which data* can be restored.

This lesson belongs to the **Backup and Recovery** chapter of the **NoSQL Database** module. The focus is evaluating and operating PITR across several NoSQL families: MongoDB, Cassandra, DynamoDB, Redis, Elasticsearch/OpenSearch, and Azure Cosmos DB. Products, versions, editions, and deployment types can offer **vastly different capabilities**, so never assume PITR support just because you see a log file or a "Restore" button in a UI.

After this lesson, you will know how to:

1. Distinguish **backups, replicas, transaction/commit logs, CDC, event logs, and PITR**.
2. Identify the **mandatory preconditions** to restore to a valid point, including snapshots, log continuity, retention, consistency, schemas, and encryption keys.
3. Distinguish **RPO, RTO, recovery-point precision, and data consistency**.
4. Design a procedure to restore into an isolated environment, apply logs safely, verify results, and shift traffic under control.
5. Read each NoSQL system's limits accurately instead of applying another database's assumptions.
6. Design test cases and runbooks for accidental deletes, corruption, ransomware, replica outages, and disaster recovery.

> **Core principle:** Never advertise "PITR supported" based solely on the presence of an oplog/commitlog/CDC. You must prove **a valid baseline**, **every required change up to the target point**, **valid ordering and transaction boundaries**, **sufficient permissions/keys/configs to restore**, and **a successful restore in testing**.

---

## 1. Five Easily Confused Concepts

| Concept | Primary Purpose | What Is Not Guaranteed |
| --- | --- | --- |
| **Replica** | Availability, read scaling, or durability per protocol | Holding a pre-accidental-delete historical copy |
| **Snapshot/full backup** | Store one data state for recovery | Recovering every write after the snapshot |
| **Transaction/commit log, oplog, AOF** | Record operations/changes for durability or replication | Replaying to an arbitrary timestamp via a PITR API |
| **CDC/change stream** | Deliver changes to consumers and derived systems | Base snapshot, infinite log retention, multi-shard atomicity |
| **PITR** | Recover a chosen state within a supported window | Arbitrary timestamps, every region, or cross-service consistency |

### 1.1. Replication Does Not Replace Backups

If an application mistakenly deletes `order-1001`, that valid delete operation can replicate to every replica. A well-synchronized replica does not provide yesterday's state if historical data was not preserved.

### 1.2. A Backup Is Not Necessarily PITR

A daily snapshot allows restoring at discrete points. PITR requires additional points across a suitable window per product capability.

### 1.3. CDC Is Not Automatically a Backup

CDC may retain limited fields, lack before-images, lack initial state, or retain very short history. You cannot rebuild an entire database from an incomplete event stream.

---

## 2. Example: Accidental Delete in a Ride-Booking System

Suppose:

```text
00:00  Full snapshot S0
08:00  Booking A created
10:15  Booking A confirmed
13:40  Booking B created
13:45  Operator runs unintended delete
13:46  Error detected
```

Three options:

- **Restore S0**: loses valid changes from 00:00 to 13:45.
- **Restore latest data at 13:46**: the accidental delete may already be present in the restored state.
- **Restore to just before the delete**, if PITR supports the right point/precision: preserves far more valid changes.

### 2.1. Do Not Pick a Timestamp by Guesswork

If the delete committed inside a transaction from 13:44:59.990 to 13:45:00.150, you cannot assume restoring to `13:45:00` lands before or after the transaction. Understand the engine's timestamp/commit boundaries.

### 2.2. Full-DB Restore Can Lose Valid Post-Target Writes

Restoring everything to 13:44 may also drop bookings confirmed between 13:44 and 13:46. Plan **reconciliation, selective recovery, or business replay** for operations that must be kept.

---

## 3. What Makes PITR Possible?

A common model:

```text
Time  ---------------------------------------------------->

T0                   T1              T2              T3
|                    |               |               |
Full snapshot S0     log segment 1   log segment 2   Incident
|--------------------|---------------|---------------|
                   choose target T*

Restore S0 -> apply changes in correct order -> stop at T*
```

A managed system may implement this differently under the hood; the application only sees a point-in-time selection API. Even so, reasoning in terms of **base state + continuous changes + target point** remains valuable for evaluating service conditions.

### 3.1. You Need a Valid Baseline

The snapshot must be consistent within the promised scope (one item, collection, database, shard, or full cluster). Copying files while the database writes does not guarantee a restorable backup.

### 3.2. You Need Gap-Free History

If segments 1, 2, and 4 exist while 3 is missing, replaying to T3 can yield corrupted state even if the system throws no error.

### 3.3. You Need a Replayable Protocol

Logs must carry sufficient detail for the right engine/version/schema, including relevant operations and transaction boundaries. Not just any text file can be replayed.

---

## 4. Recovery Time Model

Distinguish:

1. **Event time:** when the business event occurred.
2. **Write/ack time:** when the client received acknowledgment.
3. **Commit order/sequence:** the authoritative ordering of mutations.
4. **Log append position:** position written into history.
5. **Capture/backup arrival time:** when the backup service received the change.
6. **Restore target time:** the point accepted by the PITR feature.
7. **Visibility time:** when data is queried on the restored instance.

### 4.1. Clocks Do Not Establish Global Total Order

Across shards/regions, an application-set `updatedAt` does not necessarily reflect commit order. Clock skew and concurrency mean two timestamps do not prove causal order.

### 4.2. Pick Targets per System Guarantees

Managed PITR typically exposes an API with defined bounds and granularity. Self-managed restores may rely on log positions/transaction boundaries rather than arbitrary milliseconds from `Date.now()`.

### 4.3. What Does "Restore to 12:00" Mean?

Ask: which timezone, inclusive or exclusive, which database/server clock, and how is a transaction straddling that boundary handled? Never use an ambiguous local timestamp.

---

## 5. RPO and RTO Are Different

**Recovery Point Objective (RPO)** is the maximum acceptable data loss measured in time.

**Recovery Time Objective (RTO)** is the maximum allowed time to restore service after an incident within a defined scope.

Illustrative internal SLO example:

```text
Target RPO: 5 minutes
Target RTO: 60 minutes
```

A system with daily backups and no continuous logs cannot meet a 5-minute RPO if the whole cluster is lost.

### 5.1. PITR Does Not Automatically Lower RTO

You might pick a target one second before the incident while restoring 20 TiB takes 8 hours. High recovery **precision** does not imply low downtime.

### 5.2. Replication RPO Differs from Backup RPO

Synchronous replicas reduce data loss on node failure, yet they do not protect against replicated logical deletes. Define RPO per **incident type**.

### 5.3. Where Is RPO Measured?

`Source commit -> log archived durably -> safely restorable` differs from `source commit -> replica apply`. Measure from the **actual latest recoverable point**, not merely the last captured change timestamp.

---

## 6. Four Bounds of a Recovery Window

A practical PITR window is constrained by:

- **Earliest point:** where base backups/log history remain complete.
- **Latest point:** changes durably stored by the backup service and restorable.
- **Time granularity:** resolution/transaction boundaries per product.
- **Resource scope:** table, cluster, account, collection, region, point-in-time consistency.

Example:

```text
Earliest restorable:  2026-11-01 00:00 UTC
Latest restorable:    2026-11-14 08:43 UTC
Requested target:     2026-11-14 08:40 UTC
```

This is **synthetic example data**, not any provider's live limit.

### 6.1. Latest Restorable Can Lag Behind Present Time

If the source sits at 08:50 while the archive pipeline has only persisted through 08:43, restoring to 08:49 is unsupported.

### 6.2. Gaps Fragment the Window

A missing log segment can render points after the gap unreliable to restore from that backup chain, even if the latest timestamp on a dashboard looks fresh.

---

## 7. Minimum Preconditions to Accept a PITR Request

A recovery plan should answer:

1. Which recognized and verified **base backup/snapshot** exists?
2. At what level does the snapshot guarantee consistency?
3. What log/sequence position is tied to the snapshot?
4. Are all subsequent log segments complete?
5. Are checksums/integrity and provenance present?
6. Are DDL/schemas/configurations and required metadata present?
7. Are encryption keys and restore permissions available?
8. Can the target engine/version read the data?
9. Does the target time fall within the supported window?
10. Is there multi-shard/region consistency or only per-resource?
11. Are sufficient disk/network/quotas ready for restore?
12. Does RTO budget data copy + replay + verification + cutover?
13. Is there a decision for events/writes after the target time?
14. Is an isolated environment available to test before replacing production?

If any condition is unmet, record a **risk or blocker** instead of declaring PITR guaranteed to succeed.

---

## 8. The Base Snapshot Must Be Consistent with Logs

Common pitfall:

```text
T0: Copy storage file X.
T1: Transaction writes X and Y.
T2: Copy storage file Y.
```

The copy may hold X pre-transaction and Y post-transaction. Without a proper snapshot/engine protocol, you cannot tell which logs to replay to build a valid state.

### 8.1. Quiesce or Snapshot Protocols

Options include:

- Engine-provided logically consistent snapshots.
- Filesystem snapshots coordinated with database flushes/locks/checkpoints per engine docs.
- Database-aware storage snapshots.
- Managed backup mechanisms.
- Transaction log coordinates recorded alongside base state.

### 8.2. Never Copy Open Files Directly and Call It a PITR Backup

Running `cp -r data-directory` while the server writes can yield an inconsistent file image. Use an engine-supported method.

### 8.3. Snapshot Metadata Matters

Manifests must include ID, engine version, resource/shard scope, backup time, log position, checksums, and encryption metadata.

---

## 9. Log Chains: Continuity Is More Than File Count

A synthetic manifest:

```json
{
  "snapshotId": "base-20261114-0000",
  "stream": "shard-A",
  "baseSequenceExclusive": 1000,
  "segments": [
    {"firstSequence": 1001, "lastSequence": 1500},
    {"firstSequence": 1501, "lastSequence": 2000},
    {"firstSequence": 2001, "lastSequence": 2450}
  ],
  "targetSequence": 2200
}
```

This assumes sequences are **monotonic, gap-free, and meaningful within one stream**; in practice each engine uses different cursor/log formats.

### 9.1. Even a Small Gap Is Dangerous

If sequences 1501–1600 are missing, you cannot simply continue from 1601 and assume target data is right.

### 9.2. Overlapping Segments Can Be Handled with a Protocol

Segments may overlap during backup retries. The restore engine must handle deduplication, sequence comparison, transaction boundaries, and checksums.

### 9.3. A Log Position Is Not Automatically Global

In a sharded cluster, each shard may maintain its own sequence. `shard-A=2200` does not define shard-B's matching commit position.

---

## 10. How Do WAL, Oplog, Commitlog, and AOF Differ?

| Log Type | Common Role | Recovery Caveats |
| --- | --- | --- |
| Write-ahead/commit log | Record intent or mutations before storage updates | Depends on log format, checkpoints, replay protocol |
| MongoDB oplog | Replica set replication log | Finite retention; use matching backup/PITR tooling |
| Cassandra commitlog | Durability and recovery of writes prior to SSTable flush | Archiving/replay carries version/config and consistency limits |
| Redis AOF | Persist commands/mutations for restart recovery | Does not automatically offer arbitrary-timestamp or cluster-wide PITR |
| DynamoDB Streams | Stream item changes | Not a backup chain/PITR; separate retention |
| Cosmos DB change feed | Consumers read changes per supported mode | Not automatically continuous backup/restore |
| Kafka/outbox events | Stream domain events to consumers | May lack raw state, transactions, DDL, deletes |

### 10.1. Crash-Recovery Logs Are Not Always Historical-Recovery Logs

A log may be truncated/rotated as soon as a checkpoint finishes because its goal is recovering **the latest state**, not retaining days of history.

### 10.2. Internal Logs Do Not Always Have Public Replay APIs

Many managed services hide physical logs completely. When a provider offers PITR, use the **official API/feature** rather than speculating on internal logs.

---

## 11. CDC Is an Update Signal, Not a Default Backup Chain

Example change event:

```json
{
  "type": "ProductUpdated",
  "productId": "sku-42",
  "revision": 81,
  "changedFields": {"priceMinorUnits": 250000}
}
```

Rebuilding the full product store may still lack title, category, owner, schema history, and events prior to when the consumer started.

### 11.1. Delta-Only Needs a Baseline

A stream of `+1`, `-1` for a counter cannot determine the initial total if one event is missing.

### 11.2. Retention Can Be Short

Change streams/queues have finite retention distinct from backup retention. Never assume events remain replayable a month later.

### 11.3. Deletes and Expired Data

Not every CDC mode preserves full deletes or before-images. Reconstructing data from CDC can miss deletion logic, index changes, or multi-document transaction semantics.

### 11.4. Event Replay and Business PITR

With a **complete immutable event log** designed for event sourcing, state can be rebuilt to a point using projectors/version rules. That is a dedicated architecture, not something inferred from any CDC stream.

---

## 12. Replicas Can Be Logically Destroyed Together

A failed replica node can be replaced from a secondary. Yet if a valid `deleteMany()` or `FLUSHALL` replicates, all active replicas lose the same content.

### 12.1. Three Distinct Failure Types

| Incident | Replication Helps | Backup/PITR Helps |
| --- | --- | --- |
| Single node disk failure | Usually yes, depending on redundancy | Yes, protects against worse cases |
| Replicated logical delete/corruption | Usually does not restore history | Yes, if historical restore points exist |
| Full region loss | Depends on multi-region topology | Needs failure-domain-independent backups |

### 12.2. Replication Lag Is Not a Reliable Recovery Point

A lagging secondary may temporarily retain pre-delete data, yet it is not a stable PITR strategy: it can catch up automatically, have gaps, or be inconsistent.

---

# Part I — Consistency in Distributed Recovery

## 13. Point-in-Time for One Record, One Shard, and a Whole Cluster

Suppose a booking involves:

- Booking document on shard A.
- Payment capture on shard B.
- Seat reservation in service C.
- Caches/search in systems D/E.

A "13:44" recovery point per system **does not automatically return the entire workflow to a consistent business state**.

### 13.1. Consistency by Scope

- **Per-item:** one item is returned from a valid version.
- **Per-partition/shard:** mutations under one log/ownership scope apply consistently.
- **Per-database transaction:** no half-transactions recovered within engine guarantees.
- **Cross-shard/cluster:** restore has an engine/provider-supported consistent cut.
- **Cross-service:** requires business reconciliation/sagas/event authority beyond database restores.

### 13.2. A Global Timestamp Is Not Enough

Two databases in two regions with skewed clocks and async replication may land on different cuts. You need a **vector of log positions/consistent snapshot protocol** or business recovery design.

---

## 14. Transaction Boundaries During Log Replay

Suppose a transaction requires:

```text
1. Deduct balance from account A
2. Credit balance to account B
COMMIT
```

If replay stops after step 1 and before step 2 in a transaction the engine promises is atomic, the restored copy is wrong.

### 14.1. Restores Must Use Transaction-Aware Protocols

A proper PITR engine recovers per transaction commit semantics within supported scope. Never slice a log file at a text line near a timestamp and run commands manually.

### 14.2. Event Timestamp vs. Commit Timestamp

An event created before commit yet committed after the target time may **not** belong to the valid state at that point. Only the implementation/provider defines exact selection.

### 14.3. Cross-Shard Transactions

If the engine has distributed transactions, backup/restore must preserve appropriate commit decisions/metadata. Independent per-shard replay can split transactions without a coordination protocol.

---

## 15. DDL, Schema, and Index Changes

A restore point holds more than document payloads. Over history, changes can occur:

```text
10:00  Create index on email
10:30  Rename field userName -> displayName
11:00  Change TTL policy
12:00  Drop old collection/table
```

### 15.1. What Must Be Restored?

- Data and logical schemas.
- Collection/table definitions.
- Indexes and search mappings.
- Database users/roles per backup scope.
- Cluster topology metadata if required.
- Constraints, TTLs, and retention policies.
- Related feature flags/application versions.
- Encryption/KMS configurations.

### 15.2. What Is Excluded from Default Backups?

Managed table restores may not carry all IAM policies, tags, Streams, alarms, autoscaling, TTLs, or app configs identically. Build a **post-restore configuration checklist** for your exact product.

### 15.3. Never Start a New App on an Overly Old Schema

An app release with a newer data contract may write wrong shapes into a database restored to pre-migration state. Use a compatibility strategy or coordinated app/schema rollback.

---

## 16. Tombstones, Delete Retention, and Preventing "Resurrection"

Consider:

```text
v7: item exists
v8: item was deleted
v9: new item at another key
```

Recovering to before v8 restores the item **as intended PITR behavior**. However, restoring to after v8 and seeing v7 reappear due to missing tombstones or bad replay is a **resurrection bug**.

### 16.1. Distinguish Two Scenarios

- **Historical recovery prior to delete:** intentionally retrieving data, often to investigate or export a subset.
- **Current-state recovery after delete:** deletes must stay in effect so older logs do not resurrect items.

### 16.2. Cassandra and Delete Markers

In some LSM-based stores, tombstone retention ties to replica repair. Never lower grace/purge intervals prematurely just to save disk while offline replicas or older backup/log replays remain in use.

### 16.3. Privacy-Requested Deletes

PITR can restore data previously deleted for privacy compliance. Restore procedures must **reapply suppression/deletion policies** and review access controls before serving users.

---

## 17. Snapshot Consistency: Differences Between Logical and Physical Backups

| Type | Characteristics | Primary Risk |
| --- | --- | --- |
| Logical export | Exports records via schema/query APIs | Inconsistent scan while writes continue |
| Physical/database-aware snapshot | Backs up storage state via supported protocol | Depends on engine/checkpoint/file compatibility |
| Storage filesystem snapshot | Block/storage-layer snapshot | Needs database coordination for consistency |
| Managed continuous backup | Provider maintains history per service contract | Retention, supported scope, and target limits |
| Application event log backup | Stores domain events | Missing state/metadata if event contract is insufficient |

### 17.1. A Full Export Is Not Automatically a Point-in-Time Snapshot

If scanning a collection takes 5 hours, early and late records reflect different states unless snapshot semantics or a proper catch-up protocol are used.

### 17.2. Physical Snapshots Do Not Replace Log Archiving

Keeping only daily snapshots with no log segments still limits restores to snapshot timestamps.

---

## 18. Risks from Log Retention and Rotation

Different log sources retain history for different windows:

```text
Source replication log window:      W1
CDC broker retention:               W2
Backup continuous log retention:    W3
Base backup retention:              W4
Tombstone/idempotency retention:    W5
```

**Never assume W1 = W3**, and never guarantee PITR just because one of the five windows is long enough.

### 18.1. Oplog Window Shrinks Under Write Spikes

A fixed-size oplog holds less **wall-clock time** when write volume surges. Monitor actual history duration, not just log size.

### 18.2. Budget Maximum Catch-Up Time

If an initial backup takes 6 hours while logs retain only 2 hours, snapshot+log handoff risks falling out of history unless separate archiving is running.

### 18.3. Do Not Keep Only the Final File

Safe replay needs the entire chain from base state to target point—not just the log file created closest to the incident.

---

## 19. Monitoring Gaps, Losses, and Corruption in Log Segments

A backup pipeline should maintain a manifest:

```json
{
  "backupSet": "orders-prod-2026-11-14",
  "baseSnapshot": "snapshot-0001",
  "streams": [
    {
      "name": "shard-a",
      "lastArchivedOffset": "offset-A",
      "checksumsVerified": true
    },
    {
      "name": "shard-b",
      "lastArchivedOffset": "offset-B",
      "checksumsVerified": true
    }
  ],
  "encryptionKeyReference": "key-version-2026-11",
  "restoreTestStatus": "PASSED"
}
```

This is a **sample manifest**, not standard output from any product.

### 19.1. Issues to Detect

- Incomplete file uploads marked complete.
- Missing log segment in the middle.
- Checksum mismatches.
- Deleted/revoked encryption keys.
- Backup set missing a shard or account resource.
- Snapshot metadata/version mismatched with logs.
- Archive store deleted or altered.
- Expired restore permissions.

### 19.2. Last Archived Position Differs from Latest Restorable

One fast stream reaching a fresh offset does not mean every shard is safe up to the same global cut. Report **latest restorable time** only once the protocol verifies all required sources.

---

# Part II — PITR Workflow from Request to Cutover

## 20. Overall Workflow

```mermaid
flowchart TD
    A[Incident and recovery decision] --> B[Identify clean target point]
    B --> C[Validate backup scope and windows]
    C --> D[Provision isolated restore environment]
    D --> E[Restore base snapshot]
    E --> F[Replay supported logs to target]
    F --> G[Verify data integrity and transaction boundaries]
    G --> H[Rebuild / verify derived systems]
    H --> I[Business reconciliation and security review]
    I --> J{Ready for cutover?}
    J -->|No| K[Repair or choose another recovery point]
    K --> B
    J -->|Yes| L[Controlled traffic cutover]
    L --> M[Observe and preserve forensic evidence]
```

### 20.1. Never Overwrite Production Immediately

Stand up a new, isolated cluster/table/account to verify first. In-place restores can destroy forensic evidence, overwrite healthy data, and complicate rollbacks.

### 20.2. Quarantine the Write Stream

During accidental deletes or corruption, stop the offending job from continuing to write to source or target. Block the writer, disable a workflow, or set read-only at the right layer—never lower consistency blindly.

### 20.3. Choose a Clean Target

Pick a point before the bad operation while preserving as many valid writes as possible. Use audit trails, correlation IDs, and commit boundaries so you never slice mid-transaction.

---

## 21. Restoring into an Isolated Environment

A test recovery environment should:

- Have separate networking, IAM, and database roles.
- Receive no automatic production traffic.
- Trigger no unintended cron jobs or CDC producers.
- Send no real emails, payments, or webhooks during replay.
- Have properly scoped encryption keys and secrets.
- Never expose sensitive data to unauthorized networks/tools.
- Log manifests, versions, commands, and time windows.
- Have sufficient disk, network, and quotas to restore.
- Have rollback criteria and teardown policies.

### 21.1. Dangerous Application Side Effects

If a job replays 10,000 `OrderPaid` events and sends emails or charges cards via live consumers, data may look right while business outcomes break. Consumers in restore environments must be **isolated or run in verification-only mode**.

### 21.2. Backups Do Not Automatically Restore Integrated Systems

Caches, search indexes, read models, and analytics generally need rebuilding/reconciling from the recovered source. Never point them at the new cluster until revisions, freshness, and ACLs check out.

---

## 22. Integrity Checks Before Applications Read

A verification plan needs:

1. Readable data with matching engine/schema versions.
2. Collection/table/keyspace/partition coverage.
3. Record counts by partition/time/tenant—not totals alone.
4. Checksums or hashes over defined fields.
5. Transaction/invariant checks: no double bookings, no negative balances, no missing ledger entries.
6. Gap-free ordering/commit metadata.
7. Tombstones/deletes and TTL semantics.
8. Indexes/search mappings/constraints.
9. Matching users/roles/permissions.
10. Confirmation that the restore point falls before/after the incident as intended.
11. Application compatibility and read/write smoke tests.
12. Absence of malicious changes in the recovery target.

### 22.1. Matching Row Counts Do Not Prove Correctness

Two datasets of 1 million rows each with different missing and extra keys still report identical counts.

### 22.2. Data Correctness Differs from Business Correctness

A `CONFIRMED` booking without a captured payment may stem from two services restored to different timestamps. Dedicated business reconciliation is required.

---

## 23. Selective Restore vs. Full-Cluster Restore?

If only one customer record was accidentally deleted, a **full-cluster rollback** can erase hours of valid updates for other customers.

Options:

- Restore the entire cluster/table to target and cut over: simpler dataset, yet affects all post-target writes.
- Restore everything into a separate environment, **extract the needed records**, and perform a controlled merge into current production.
- Use versioned history/application event logs if designed for per-entity recovery.
- Rebuild a specific read model/index if the canonical source remains intact.

### 23.1. Merges Need a Conflict Policy

An older recovered record might reference a customer deleted afterward or a payment already refunded. Never upsert historical data directly without checking current state.

### 23.2. Do Not Assume PITR Supports Per-Document Restores

Many managed PITR APIs restore **an entire table/account/cluster into a new resource**, not a single document at an arbitrary timestamp. Selective recovery takes extra steps.

---

## 24. Cutover and Handling Writes After the Recovery Point

There are two timestamps:

```text
Recovery target T*  ----------- Incident detected T1
        |                                 |
  Restored clean data              Current production
```

Writes between T* and T1 may include:

- Bad operations to discard.
- Valid bookings/payments to keep.
- Changes that already propagated downstream.
- Events sent to customers or partners.

### 24.1. Decide per Business Category

- **Drop all writes after T***: simpler, but is the data loss acceptable?
- **Selectively replay valid writes**: requires audit logs, idempotency, and ordering.
- **Keep production and merge a subset**: shrinks blast radius, adds consistency complexity.
- **Compensate at business level**: issue refunds or adjust bookings instead of rewriting history.

### 24.2. Never Blindly Replay Payment Transactions

A payment capture at an external provider does not vanish when the database rolls back prior to capture. Reconcile with the provider using idempotency keys and audit trails.

---

## 25. CDC, Offsets, and Consumers After Restore

A source restored to the past may have a different revision, cluster identity, or log position from the old source. Consumers holding checkpoints from the old timeline may:

- Skip changes that need replaying.
- Re-read duplicate events.
- Regress search/cache/read models.
- Fail to resume due to invalid resume tokens/offsets.
- Recreate deleted records.

### 25.1. Options

- Rebuild derived stores from the new source.
- Create new consumer group/stream identities with a bootstrap protocol.
- Isolate traffic between the restored epoch and old epoch.
- Use source revisions + restore epoch/versioning guards.
- Reconcile projections before cutover.
- Reset checkpoints per the **new supported timeline**, never manually editing offsets without a protocol.

### 25.2. Data Generations (Epochs)

If a restored source reverts to an older revision, a sink enforcing "only accept higher versions" may reject all new updates. Design a **restore epoch/cutover namespace** or rebuild the sink—never bypass it by unconditionally disabling version guards.

---

# Part III — System-by-System NoSQL Comparison

## 26. Overview Matrix

| System | Change History | PITR Capabilities to Check | Notable Conditions/Limits |
| --- | --- | --- | --- |
| **MongoDB self-managed** | Replica set oplog | Suitable backup workflow + tool-supported log replay | Oplog window, consistency, sharded cluster complexity |
| **MongoDB Atlas** | Managed/continuous backup per tier/config | Continuous backup/PITR when enabled | Tier, project/region, retention, target bounds, restore resource |
| **Apache Cassandra** | Commitlog, SSTable snapshots, repair | Snapshot + commitlog archive/replay with config/version limits | Per-node consistency, commitlog retention, schema, multi-node restore |
| **DynamoDB** | Managed internal history; separate Streams | PITR if enabled and supported for table | Sliding retention, restores to new table, resource/config scope |
| **Redis** | RDB snapshots, AOF | No default arbitrary-time PITR | Persistence mode, AOF rewrites, replication, managed backup features |
| **Elasticsearch/OpenSearch** | Translog and snapshots | Primarily snapshot/restore; do not assume arbitrary-time PITR | Snapshot cadence, index/cluster state, managed-specific features |
| **Azure Cosmos DB** | Managed backup; separate change feed | Continuous backup mode if selected and supported by API/region | Backup mode/tier, restore scope, new account/resource behavior |
| **Couchbase & others** | DCP/change streams, backups | Depends on edition, managed service, and backup tooling | Do not assume DCP suffices for PITR |

**Note:** This is an architectural evaluation framework, not a substitute for official documentation of your exact **version, region, edition, and service tier**. Features, retention, and APIs can change.

---

## 27. MongoDB: What Is the Oplog?

In a replica set, the **oplog** is a capped collection recording operations for replication, traditionally in the internal `local.oplog.rs` namespace.

### 27.1. Role

- Secondaries read and apply writes from the primary per replication protocol.
- An offline node can catch up if sufficient history remains.
- Certain backup workflows coordinate with the oplog to produce consistent copies or replay to supported points.

### 27.2. The Oplog Is Not an Infinite Immutable Audit Log

History is bounded by size/retention policies and write rates. If an incident is discovered after needed positions were overwritten, **the remaining oplog alone cannot recover it**.

### 27.3. The Oplog Contains Internal Structures

Do not treat an oplog dump as a public event feed. Its format, versions, and semantics require appropriate MongoDB tooling.

---

## 28. Self-Managed MongoDB: Backups Plus Oplog Replay

A workflow can pair consistent logical/physical backups with oplog capture to recover to an eligible point per version/tooling support.

**Lab example** taking a full logical dump of a **replica set** when topology/tooling requirements are met:

```bash
mongodump \
  --uri="mongodb://backup-user@db-replica-internal:27017/?replicaSet=rs0" \
  --oplog \
  --out="./backup-lab"
```

Illustrative POSIX shell command; supply passwords via secure secret mechanisms, **never hardcoding them on the command line or in shell history**.

### 28.1. Meaning of `--oplog`

Under conditions supported by MongoDB Database Tools, `--oplog` captures operations occurring during the dump to achieve logical consistency when restoring the entire snapshot with the matching tool. It **does not automatically create** multi-day continuous log archives.

### 28.2. Do Not Apply This Example Blindly to Sharded Clusters

`mongodump --oplog` applies conditionally to replica sets and does not provide full sharded-cluster PITR simply by pointing at `mongos`. Sharded clusters need cluster-consistent snapshot/backup procedures and coordinated oplogs via supported tooling.

### 28.3. Restoring with `--oplogReplay`

`mongorestore` provides `--oplogReplay` for matching workflows on valid backup sets. Never use it on cobbled-together logs without checking versions, target constraints, and transaction semantics.

### 28.4. Do Not Treat Dumps Without Protocol as Consistent

Dumping collections individually while the application writes can read different points in time. Use `--oplog` under supported conditions, database-aware snapshots, or managed backups.

---

## 29. MongoDB Sharded Clusters: Consistent Cuts Are Harder

A cluster has:

```text
mongos router
   |
   +-- Shard A replica set
   +-- Shard B replica set
   +-- Config server replica set
```

Data writes and metadata can change across multiple shards mid-backup.

### 29.1. Risks

- Shard A backed up at T1, Shard B at T2.
- Range migrations occur mid-copy.
- Transactions span multiple shards.
- Config metadata/chunk placements fall out of sync with data snapshots.
- Oplog windows differ across replica sets.

### 29.2. PITR Requirements

A solution requires **cluster-aware consistent snapshots + log/transaction/metadata coordination**. Never manually assemble separate dumps and call it a cluster-wide point.

### 29.3. Options

Use MongoDB Atlas continuous backups or backup tooling/architectures supported for self-managed sharded deployments, verify version/topology/retention, and test restores on an independent cluster.

---

## 30. MongoDB Atlas: Continuous Backup and PITR

MongoDB Atlas offers backup options varying by **cluster type/tier and service configuration**. When continuous backup/PITR is available and enabled, operators select timestamps within the **restorable time window** via UI/API.

### 30.1. Questions to Confirm

- Does the cluster/tier support continuous cloud backup/PITR?
- Was the feature enabled before the incident?
- What are the earliest/latest restorable timestamps?
- How long is retention configured?
- Can restores target a new cluster or which destination?
- What are cross-region/cross-project requirements?
- Are encryption/KMS keys still accessible?
- Are there version, topology, shard count, or maintenance state limits?
- Have restore/cutover timings been measured in drills?

### 30.2. Do Not Assume "7/30 Days" Default Across All Atlas Clusters

Data retention, snapshots, and restore-point windows depend on tier/config and can change. Rely only on values confirmed by the API/console for **your exact cluster**.

### 30.3. Enabling Backups After an Incident Does Not Recover the Past

If continuous backup was enabled at 14:00, it creates no history for 13:00. Evaluate RPO using history that **already existed before** the incident.

---

## 31. Cassandra: What Is the Commitlog?

Apache Cassandra uses a **commit log** alongside memtables/SSTables on its write path. The commitlog provides durability/recovery for writes not yet flushed durably per protocol.

### 31.1. The Commitlog Is Not Automatically a Backup Archive

Older logs are recycled after flush/checkpoint conditions. Historical recovery requires pre-configured **archiving** or suitable backup mechanisms.

### 31.2. Snapshots Preserve SSTables

Cassandra snapshots provide node/table-level base state per engine mechanics. History beyond the snapshot requires supported backup/log archiving and restore policies.

### 31.3. Distributed Across Replicas

A multi-node cluster keeps commitlogs and SSTables per node; capturing nodes at different times does not form a global transaction-consistent snapshot.

---

## 32. Cassandra: Commitlog Archiving and Point-in-Time Restore

Some Cassandra deployments/versions support configuring commitlog archiving/replay via `commitlog_archiving.properties` or equivalent mechanisms.

Configuration groups to inspect for your exact version:

```text
archive command / destination
restore command / source
restore directories
restore point in time
timestamp precision
```

These are **configuration categories**, not a config file to paste straight into production.

### 32.1. Typical Conditions

1. Valid data snapshot prior to target.
2. Contiguous archived commitlog segments following the snapshot.
3. Restore commands can read logs, keys, and permissions.
4. Replay/target timestamps match engine clock/precision.
5. Compatible schema/keyspace/table definitions.
6. Planned per-node restore and cluster consistency steps.
7. Repair and tombstone/grace semantics prevent resurrecting old data.

### 32.2. Do Not Promise Cluster-Wide Transactions

Cassandra does not offer a global ACID transaction snapshot across all partitions like an arbitrary RDBMS. Replaying per-node commitlogs to a timestamp does not automatically yield a consistent cut across every partition/DC.

### 32.3. Node Replacement Differs from PITR

Rebuilding a replica from peers produces **current state**. Historical PITR requires dedicated backups/history—never use replica repair to "turn back time."

---

## 33. Cassandra: Specific Risks During Restore

### 33.1. Schema and Token/Ring Layout

Snapshots/commitlogs from an older cluster are not automatically compatible with newer topologies/versions. Check partitioners, schemas, token assignments, and documented restore strategies.

### 33.2. TTLs and Tombstones

TTLs expire, and tombstones carry retention and repair implications. Restoring into the past intentionally revives deleted records relative to that point, whereas restoring into a live cluster can conflict with newer markers.

### 33.3. Counters and Special Data Types

Some data types/operations carry different backup/replay semantics from immutable rows. Test counters, LWT/conditional writes, batches, secondary indexes, and materialized views specifically for your version.

### 33.4. Safe Approach

Restore into an isolated cluster with prepared topology/schema, validate per-table data and business invariants, and use controlled reconciliation instead of dropping SSTables arbitrarily onto live nodes.

---

## 34. DynamoDB PITR: Service-Managed History

Amazon DynamoDB offers **point-in-time recovery for supported tables when enabled in service configuration**. It restores table data to a point within the **restorable window** published by the service.

### 34.1. Key Characteristics

- PITR is an **independent feature** from DynamoDB Streams.
- Restores normally create a **new table** rather than overwriting the current table.
- Restore timestamps must fall within earliest/latest restorable bounds.
- Backups/restores incur time, cost, and service resource limits.
- Ancillary resource settings must be reconciled post-restore.

### 34.2. Retention

DynamoDB PITR is commonly described as offering a rolling recovery window up to **35 days** per service configuration and API capabilities; never treat that figure as a blanket promise for every table. Check `RecoveryPeriodInDays`, earliest/latest restorable timestamps, and PITR status **on the actual table**.

### 34.3. Restoring Does Not Rewind In-Place

If clients write to `OrdersProd`, restoring typically creates `OrdersRecovered` (illustrative name). Validate data first, then execute migration/cutover and handle post-target writes.

---

## 35. DynamoDB: APIs to Inspect PITR

In an authorized environment with the right region/table, AWS CLI can inspect status:

```bash
aws dynamodb describe-continuous-backups \
  --table-name OrdersProd \
  --region ap-southeast-1
```

Returned fields per API/version may include PITR enabled status and earliest/latest restorable timestamps.

Example **showing only the shape of a restore request**, not a command to run directly on production:

```json
{
  "SourceTableName": "OrdersProd",
  "TargetTableName": "OrdersRecovered",
  "RestoreDateTime": "2026-11-14T08:30:00Z"
}
```

### 35.1. Do Not Trigger Restores Before Confirming the Target Point

A real restore creates a large table, incurs cost, and exposes sensitive data. Verify IAM, region, KMS, target names, and quotas first.

### 35.2. Post-Restore Checklist

Verify:

- Key schemas, indexes, and table/data counts.
- Billing/capacity modes and autoscaling policies.
- TTL/Streams/PITR settings.
- Encryption/KMS, tags, and resource policies.
- CloudWatch alarms and Lambda/event-source mappings.
- Global table replication and region topology if applicable.
- Application IAM roles and API routing.
- Data consistency/business records.

Confirm via current API/documentation which properties restore automatically—never assume full infrastructure clones automatically.

---

## 36. DynamoDB Streams Is Not PITR

DynamoDB Streams retains item change sequences with its own retention/semantics and can emit keys and new/old images per config.

### 36.1. Different Goals

**Streams:** trigger Lambda/consumers, update search/read tables, and support audit-like processing within the supported retention window.

**PITR:** restore table data to a point within the managed service's backup window.

### 36.2. Why Not Replay Streams to Rewind an Entire Table?

- No initial dataset exists in the stream unless a backfill was designed.
- Image modes may omit needed before/after data.
- Retention is often shorter than backup history.
- Cross-item global transaction ordering differs from a database backup protocol.
- DDL/TTL/IAM/secondary configs are not necessarily reconstructed.

### 36.3. Consumers Need Bootstrapping Post-Restore

Stream/consumer offsets from the original table do not automatically carry over to the restored table. Use new configs/stream identities, rebuild derived stores, and verify replays.

---

## 37. Redis: RDB, AOF, and PITR Limitations

Redis provides persistence mechanisms per configuration:

- **RDB snapshots:** save dataset at snapshot time.
- **AOF (Append Only File):** logs mutating operations per persistence/rewrite protocol.
- **Replication:** replicates dataset/changes to replicas.
- **Managed backups:** snapshot/restore features depending on provider/tier.

### 37.1. RDB Is Not Arbitrary-Timestamp Restore

Having snapshots at 00:00 and 12:00 does not let you pick 11:45 from two RDB files alone.

### 37.2. AOF Does Not Automatically Promise PITR

AOF aids persistence and restart recovery; across rewrites, historical logs compact into a base representation, losing individual old mutations needed to rewind arbitrarily.

### 37.3. Command-Level Restore Points Do Not Equal System-Wide Transactions

Even with a custom AOF archive design, slicing/replaying at command boundaries must preserve semantics of `MULTI/EXEC`, Lua, TTLs, and replication; Redis Cluster spans multiple nodes/slots with independent timelines.

### 37.4. Restoring Caches Differs from Primary Sources

If Redis is purely a derived cache, rebuilding from the canonical database beats attempting Redis PITR. If Redis holds authoritative data, build a serious recovery architecture: versioned backups, verified AOF archives, and restore drills.

---

## 38. Redis: Inspection Examples and Recovery Questions

In an environment with admin access:

```redis
INFO persistence
INFO replication
CONFIG GET appendonly
CONFIG GET save
```

These commands are solely for lab/authorized inspection—they do not imply PITR is configured.

### 38.1. Must Verify

- Which persistence modes are enabled?
- Are RDB/AOF files copied to a separate failure domain?
- What fsync policy and crash data-loss bounds apply?
- Do AOF rewrites/history retention align with recovery goals?
- Does Redis Cluster back up consistently across primaries?
- Are backups encrypted with access controls?
- Have restores been tested across hosts/regions?
- Is sufficient RAM/disk available to load the dataset during recovery?

### 38.2. Never Change Persistence Mid-Incident by Instinct

Enabling/disabling AOF, triggering rewrites, or taking large snapshots while a node lacks disk/RAM can worsen outages. Follow product runbooks.

---

## 39. Elasticsearch/OpenSearch: Snapshots and Translog

Elasticsearch/OpenSearch use mechanisms such as **translog**, index segments, shard recovery, snapshot repositories, and Index Lifecycle Management.

### 39.1. Translog Aids Durability/Recovery

It is not automatically a multi-day audit log allowing admins to pick arbitrary timestamps. Records are flushed/trimmed per engine lifecycle.

### 39.2. Snapshots Save Index State

Snapshots restore search indexes/cluster metadata within feature limits at recorded snapshot checkpoints. Snapshots generally do not provide continuous PITR to arbitrary transaction timestamps.

### 39.3. Search Indexes Can Be Derived Data

If canonical documents in MongoDB/DynamoDB remain intact, indexes can be **reindexed** instead of using snapshots to travel back in time. Rebuilding still requires source coverage, CDC catch-up, ACLs, and index mappings.

### 39.4. Never Treat Shard Replicas as Backups

If an index is wrongly deleted or modified, changes propagate to replicas. Independent snapshot repositories are a separate line of defense.

---

## 40. OpenSearch/Elasticsearch: Restore Conditions

Verify:

- Is a valid snapshot repository accessible with proper permissions?
- What is the actual snapshot cadence/RPO?
- Are engine versions and index formats compatible?
- Does the snapshot contain required index/feature states/metadata?
- Does the target search cluster have colliding index names or allocation conflicts?
- Are sufficient disk/shard capacity and recovery bandwidth available?
- Are security roles, aliases, and templates/ISM/ILM policies restored?
- Once restored, is the index searchable with accurate mappings?
- Are consumers/outbox/CDC ready to catch up post-snapshot changes?
- Is there risk of restoring search access to records whose permissions were revoked?

### 40.1. Managed Services Differ from Self-Managed

Amazon OpenSearch Service or Elastic Cloud offer automated backups/snapshots and distinct features. Never generalize one service's snapshot schedule to every deployment.

### 40.2. Targets Are Typically Snapshot Points

Without a product-provided continuous recovery mechanism, picking the nearest snapshot **differs** from selecting an arbitrary PITR timestamp.

---

## 41. Azure Cosmos DB: Continuous Backup and Periodic Backup

Azure Cosmos DB offers managed backup modes where **continuous backup** provides PITR within supported windows and scopes, while periodic backup captures scheduled recovery points.

### 41.1. What to Verify During Evaluation

- Does the account/API mode support continuous backup?
- Is the account configured for continuous or periodic mode?
- What backup tier/retention duration is active?
- Since when was the feature enabled?
- What regions and multi-region settings apply?
- What are earliest/latest restorable points and precision?
- What is restore scope: account/container/resource?
- Can restores target a new account or different destination?
- What quotas, encryption keys, network/private endpoints, and routing apply?

### 41.2. Cosmos Change Feed Does Not Replace Continuous Backup

Change feed supports downstream sync and update processing per mode; it does not retain complete history by default to restore the entire account at any timestamp. Understand delete and TTL behavior per API/feature mode.

### 41.3. Multi-Region

Continuous backups and regional restores may carry specific constraints. Never treat multi-region replication as proof that PITR is enabled.

---

## 42. Couchbase, ScyllaDB, and Other Systems

### 42.1. Couchbase

Couchbase provides backup/restore tooling and DCP streams for mutations. However, **DCP is not a complete backup by default**; point-in-time recovery depends on edition, deployment, backup chains, and managed services.

### 42.2. ScyllaDB

ScyllaDB uses an LSM/replication architecture with snapshot/CDC/backup features varying by version or cloud service. Verify supported historical restore mechanisms, commitlog/CDC retention, and cluster consistency—never assume CQL compatibility with Cassandra gives identical PITR features.

### 42.3. Other Document/Graph/Vector Systems

A vector database may support snapshots without continuous transaction log archiving. A graph database may support online backups and transaction log recovery only in specific editions. Check the **official feature matrix**: cluster version, paid edition, managed service, retention, API, and data scope.

---

# Part IV — Managing Backup Chains, Timing, and Cost

## 43. Full, Incremental, and Differential Backups

Three common strategies:

- **Full backup:** captures complete state within scope.
- **Incremental backup:** captures only changes since a supported prior backup/checkpoint.
- **Differential backup:** captures changes since a baseline full backup, if offered by tooling.

### 43.1. Incremental Backups Do Not Equal PITR

A chain of backups every 6 hours restores to those backup timestamps. Choosing arbitrary points in between requires continuous logs/history.

### 43.2. Chain Dependencies

```text
Full F0 -> Inc I1 -> Inc I2 -> Inc I3
```

If I2 is lost or corrupted, I3 may be unrestorable under chain protocol. Maintain continuous inventory and checksums.

### 43.3. Compacting Backup Metadata

Never delete full F0 just because incremental I3 was created if I3 still depends on F0. Lifecycle/retention policies must respect the backup dependency graph.

---

## 44. Retention Planning: A Simple Calculation

Assumptions:

```text
Full backup: 2 TiB
Daily logical change archive: 100 GiB/day
Retention: 14 days
```

Rough estimate excluding compression/dedupe/overlap:

\[
S_{\mathrm{backup}} \approx
2 \,\mathrm{TiB} + 14\times100\,\mathrm{GiB}
= 2\,\mathrm{TiB}+1400\,\mathrm{GiB}
\approx 3.37\,\mathrm{TiB}.
\]

### 44.1. Do Not Treat This Addition as an Exact Invoice

Incremental snapshots, deduplication, oplog truncation, backup metadata, compression, multi-region copies, and egress all change actual bills.

### 44.2. Recovery Retention Differs from Log Retention

A backup service may keep restore history longer than native oplog/stream retention via separate archiving. Conversely, retaining Kafka events for 30 days does not mean database backups retain 30 days.

### 44.3. Do Not Prune Baselines Too Early

A 14-day window is trustworthy only if every point inside the window still has an intact restore chain after lifecycle deletes old snapshots.

---

## 45. Actual RPO and Backup-Lag Budgets

Suppose:

```text
Source latest durable commit: 14:00
Latest fully archived log cut: 13:57
Last verified restore point:  13:55
RPO policy:                    5 minutes
```

Metric to observe:

\[
\mathrm{BackupLag}
=
t_{\mathrm{now}} - t_{\mathrm{latestRestorable}}.
\]

If current time is 14:00 and the latest verified point is 13:55, backup lag is 5 minutes.

### 45.1. Do Not Confuse Captured with Verified

An uploaded object with a failed checksum or missing partner shard is not yet a safe recovery point.

### 45.2. Clock Skew and Consistency

Computing backup lag across unsynchronized clocks introduces error. Prefer source/provider timestamps with clear contracts and measure per stream scope.

### 45.3. Track p99 Backup Lag

A 2-minute average that occasionally stalls for 2 hours fails a tight RPO. Track max/percentiles and alert.

---

## 46. RTO: Restore Time Has Many Components

Estimate:

\[
T_{\mathrm{RTO}} \approx
T_{\mathrm{provision}}
+
T_{\mathrm{copy}}
+
T_{\mathrm{logReplay}}
+
T_{\mathrm{verify}}
+
T_{\mathrm{rebuildDerived}}
+
T_{\mathrm{cutover}}.
\]

Phases can overlap somewhat, making this a **planning model** rather than a strict additive law.

### 46.1. Example

- Provision isolated cluster: 15 minutes.
- Restore base: 80 minutes.
- Apply logs: 40 minutes.
- Verify invariants: 20 minutes.
- Rebuild indexes: 70 minutes.
- Cutover: 15 minutes.

Run sequentially, that totals 240 minutes; a 60-minute RTO is infeasible under that plan. Optimize topology, data subsets, parallelism, pre-provisioning, or change recovery strategy.

### 46.2. Restore Bandwidth Does Not Equal User Traffic Bandwidth

Restores face bottlenecks from object storage, cross-region egress, read throttling, disk writes, index rebuilds, and encryption CPU. Measure in drills rather than guessing from advertised peak network speeds.

---

## 47. Backup Integrity and Failure-Domain Independence

A reliable backup should:

- Live outside the source's failure domain.
- Enforce encryption at rest and in transit.
- Maintain checksums/manifests.
- Use dedicated identities and permissions.
- Enforce immutable/versioned retention where risk demands.
- Enforce object/resource deletion controls.
- Never rely on a single admin account able to wipe both source and backup.
- Have measured restore drills.
- Trigger alarms when backup/archiving fails.
- Enforce lifecycle/retention cost controls.

### 47.1. Replicating Backups Is Not Automatically Independent

If source and backup share the same account/credentials and can be deleted with one token, cross-region replication does not fully stop operator errors or ransomware.

### 47.2. Encryption Keys Are Part of the Backup

An intact backup file whose KMS key no longer works is unrestorable. Test restores using the exact DR roles and KMS paths.

---

## 48. Security During Restore

Old restore points may contain sensitive data or revoked credentials. Require:

- Environments isolated from live traffic.
- Time-bounded access for operators.
- TLS and network policies.
- Properly scoped encryption keys.
- Masking/no raw exports to unauthorized teams.
- Auditing of all read/export actions.
- Preventing unintended CDC/webhook producers.
- Processing privacy deletion requests executed after the restore point.
- Secure teardown of recovery environments once unneeded.
- Retaining incident evidence per retention/forensics policies.

### 48.1. Never Restore Directly onto Personal Developer Machines

Production backup data generally carries sensitive scope. Use authorized recovery environments.

### 48.2. Retention Policies and Deletion Rights Can Conflict

Retention rules, legal holds, and data-deletion requests must be reconciled in security/legal policy rather than unilaterally ignoring one side.

---

# Part V — Java and Automating Restore Chain Checks

## 49. Why Do You Need a Manifest Before Restoring?

A restore orchestrator must know:

```text
Base snapshot ID
Source resource/engine version
Source checkpoint/log position
List of verified archived segments
Coverage per stream/shard
Requested recovery target
Encryption key and storage location
Target environment and credentials
Verification policy
```

**Never assume** that running `ls` and seeing date-named files proves the log chain is contiguous.

### 49.1. Hashes and Signatures

Checksums catch accidental corruption. When the threat model includes malicious backup tampering, use signed manifests, immutable storage, and key protection.

### 49.2. Chain Verification Must Follow the Exact Protocol

A log engine may allow overlapping segment boundaries, non-`+1` transaction sequences, or valid numbering gaps. Manifest validators must never enforce assumptions contradicting the real source.

---

## 50. Java 17: Checking Coverage of Log Segments

Standalone Java 17 example—**connects to no database and performs no restore**. It models a stream with contiguous sequence intervals `[fromInclusive, toExclusive)`. In real products, substitute engine-provided log positions and verify integrity/transaction metadata.

```java
import java.util.Comparator;
import java.util.List;

public final class LogChainPlanner {

    public record Segment(
        String id,
        long fromInclusive,
        long toExclusive,
        boolean checksumVerified
    ) {}

    public record RestorePlan(
        long snapshotNextPosition,
        long targetExclusivePosition,
        List<Segment> segments
    ) {}

    public static List<Segment> validate(RestorePlan plan) {
        if (plan.targetExclusivePosition()
                < plan.snapshotNextPosition()) {
            throw new IllegalArgumentException(
                "Target precedes base snapshot"
            );
        }

        List<Segment> ordered = plan.segments()
            .stream()
            .sorted(Comparator.comparingLong(
                Segment::fromInclusive
            ))
            .toList();

        long next = plan.snapshotNextPosition();

        for (Segment segment : ordered) {
            if (next >= plan.targetExclusivePosition()) {
                break;
            }

            if (!segment.checksumVerified()) {
                throw new IllegalStateException(
                    "Unverified segment " + segment.id()
                );
            }

            if (segment.fromInclusive() != next
                    || segment.toExclusive() <= next) {
                throw new IllegalStateException(
                    "Gap/overlap at " + next
                    + " before segment " + segment.id()
                );
            }

            next = segment.toExclusive();
        }

        if (next < plan.targetExclusivePosition()) {
            throw new IllegalStateException(
                "Missing history at " + next
            );
        }

        return ordered;
    }

    public static void main(String[] args) {
        var plan = new RestorePlan(
            1001,
            2300,
            List.of(
                new Segment("part-2", 1501, 2001, true),
                new Segment("part-1", 1001, 1501, true),
                new Segment("part-3", 2001, 2501, true)
            )
        );

        validate(plan);
        System.out.println("Covered target sequence");
    }
}
```

### 50.1. What the Example Accomplishes

- Rejects targets earlier than the snapshot.
- Sorts segments by start position.
- Detects gaps and overlaps under **its simplified model**.
- Requires verified checksum status.
- Confirms coverage through the target position.

### 50.2. What the Example Does Not Prove

- That segments actually contain events matching their declared sequences.
- That data hashes and signatures are valid.
- That replay does not slice mid-distributed-transaction.
- That a consistent cut exists across shards.
- That the target timestamp maps accurately to the position.
- That engine version/schema/key metadata are compatible.
- That the target has enough disk/quota and restores cleanly.
- That cutover and business invariants hold.

### 50.3. Deliberate Limitation

This code rejects overlapping segments even though real backup systems may support overlaps and deduplication. That is a **conservative example policy**, not a universal rule for every oplog/commitlog archive.

---

## 51. Restore Orchestration: Appropriate State Machine

```text
REQUESTED
   |
   v
AUTHORIZED
   |
   v
VALIDATING_SOURCE_AND_CHAIN
   |
   v
PROVISIONING_ISOLATED_TARGET
   |
   v
RESTORING_BASE
   |
   v
REPLAYING_HISTORY
   |
   v
VERIFYING_DATA
   |
   v
VERIFYING_BUSINESS_AND_SECURITY
   |
   v
READY_FOR_CUTOVER
   |
   v
CUTOVER_IN_PROGRESS
   |
   v
COMPLETED
```

Each stage needs:

- Durable job ID.
- Actor/approval ticket.
- Scope and source resource ID.
- Immutable backup manifest/target time.
- Current checkpoint/progress.
- Idempotency and timeouts/retries.
- Metrics and auditing.
- Cancel/rollback semantics.
- Postconditions.

### 51.1. Retrying a Restore Must Not Replay Side Effects

The restore tool may retry on timeout, yet it must never send extra emails, process payments, or issue external API mutations. Separation of concerns is mandatory.

### 51.2. Never Change Target Time Mid-Flight Without a New Plan

If an operator edits `13:44` to `13:45` while replay is underway, prior progress may become invalid. Create a versioned plan and require revalidation.

---

## 52. Verifying via Application-Level Invariants

A table may restore cleanly at the storage level while violating business rules. Ride-booking examples:

- Each vehicle cannot have two **active** bookings overlapping in time if invariants forbid it.
- `PAID` bookings have payment proof in the ledger/provider.
- One cancellation does not issue two refunds.
- Customer/tenant ownership is accurate.
- Search listings do not leak vehicles or bookings switched to private.
- Expired TTL sessions do not resurrect as active.
- CDC read tables do not hold versions older than the source.
- Retry requests with idempotency keys remain consistent.

### 52.1. External Service Audit Trails Must Be Checked

Restoring MongoDB booking records does not restore an external payment provider. Reconciliation and compensating actions are required.

### 52.2. Watch Current Time

A session valid at target T* yet expired by recovery time T1 should likely not be treated as active. Separate **historical data recovery** from **current authorization**.

---

# Part VI — Testing, Operations, and Incident Scenarios

## 53. Required PITR Test Cases

| Scenario | What Must Be Proven |
| --- | --- |
| Full snapshot restore | Database boots cleanly from baseline |
| Continuous log replay | Restores to post-snapshot point |
| Target outside window | API rejects properly |
| Missing log segment | Gap detected; never reports success |
| Bad checksum | Corrupted archive not applied |
| Revoked encryption key | Alert/blocker fires and DR path works |
| Crash mid-replay | Job resumes/stays idempotent |
| Transaction crossing target | No half-transactions created |
| Multi-shard changes | Consistent cut within supported scope |
| TTL/delete before target | State matches target point |
| Delete after target | Historical restore holds data and enforces privacy |
| Post-restore CDC | Consumers bootstrap on new epoch |
| Index/search mismatch | Rebuilt and visibility verified |
| Large dataset | RTO and storage headroom meet targets |
| Region failover | Independent backups and IAM/network valid |
| App schema changed | Version compatibility and rollback work |
| Ransomware/admin deletion | Immutable backups remain protected |
| Cross-service booking/payment | Business reconciliation succeeds |

### 53.1. Drills Must Measure, Not Just Read Instructions

A document never executed does not prove RPO/RTO. Schedule restore drills in authorized environments with **verifiable datasets**, recording actual timings and variances.

---

## 54. Runbook: Accidental Collection/Table Delete

**Scenario:** An operator accidentally drops the `Orders` collection at T1.

### Phase A — Contain the Damage

1. Stop the offending command/script from re-running.
2. Record incident time, command, actor, and target scope.
3. Preserve logs and backup manifests.
4. Identify affected data/tenants.
5. Throttle writes if continued writes complicate recovery.

### Phase B — Choose a Plan

6. Determine earliest/latest restorable times.
7. Pick a target prior to the delete per commit semantics.
8. Verify snapshot/log chains or managed PITR status.
9. Estimate RPO/RTO and valid post-target data that will be lost.
10. Decide between full-resource restore and selective merge.

### Phase C — Restore

11. Restore into a new/isolated resource.
12. Verify records, indexes, versions, permissions, and invariants.
13. Identify valid writes needing replay/merge.
14. Reconcile external systems/payments/providers.
15. Block consumers from emitting side effects during historical replay.
16. Test the application against the restored resource.

### Phase D — Cutover

17. Manage DNS/routing/table names/clients.
18. Reset/rebuild caches, CDC offsets, and derived indexes.
19. Monitor p95/p99, errors, and data correctness.
20. Retain the old copy for forensics/rollback per policy.
21. Report actual RPO/RTO and root cause.

---

## 55. Runbook: Gap in Backup Logs

Example:

```text
Base snapshot S0 = offset 1000
Segment A = 1001..2000
Segment B = missing
Segment C = 3001..4000
```

### 55.1. Never Skip a Gap

Replaying A then C drops updates/deletes from B. A restore throwing zero application-level errors can still be silently wrong.

### 55.2. Remediation Steps

1. Confirm the gap is real, not just stale metadata.
2. Search independent archives/replicas for segment B.
3. Verify checksums and provenance.
4. If absent, select a target **before the gap** or a newer base backup with an intact chain.
5. If lost history exceeds recovery capability, report RPO limitations/blockers.
6. Do not assume CDC can fill the gap without full baseline/history.
7. Fix archive lag and monitoring to prevent recurrence.

---

## 56. Runbook: Ransomware or Backup Deletion

When privileged credentials are compromised:

1. Isolate the source and halt destructive automation.
2. Safeguard unaffected recovery credentials and keys.
3. Use immutable/isolated backups created before the incident.
4. Verify backup manifests were not maliciously altered.
5. Restore into a separate controlled environment.
6. Verify software/configs are clean of malicious scripts.
7. Rotate credentials, certs, and IAM roles.
8. Rebuild source/derived systems under a fresh recovery epoch.
9. Cut over only after security review and data verification.
10. Record RPO/RTO and blast radius.

### 56.1. Same-Account Snapshots Do Not Always Stop Ransomware

If an attacker holds permissions to delete all backups, the newest non-immutable backup provides no recovery guarantee.

---

## 57. Monitoring to Know Whether PITR Is Actually Usable

| Metric | Purpose |
| --- | --- |
| `earliestRestorableTime` | Track oldest recoverable point |
| `latestRestorableTime` | Track newest recoverable point |
| `backupLagSeconds` | Measure lag behind source now |
| `baseSnapshotAgeSeconds` | Check if base is too old or nearing broken dependencies |
| `logArchiveGapCount` | Detect lost continuity |
| `logArchiveUploadErrors` | Detect backup pipeline failures |
| `checksumFailures` | Track archive integrity |
| `backupRetentionDays` | Verify policy window |
| `restoreDrillLastSuccess` | Confirm recent restore test |
| `restoreDrillDurationSeconds` | Validate realistic RTO |
| `restoreDrillMismatchCount` | Track data integrity |
| `backupStorageBytes` | Track cost/capacity |
| `replication/CDC lag` | Downstream risk, though not a PITR substitute |
| `KMSDecryptFailures` | Verify ability to restore |
| `unprotectedResourceCount` | Identify resources missing backup/PITR |
| `adminDelete/backupPolicyChanges` | Detect destructive access |
| `restoreWindowShrinkAlerts` | Detect narrowing earliest/latest restore bounds |

### 57.1. Alert on **Restorability**, Not Just "Backup Job Success"

A succeeded upload with a failing checksum or missing shard must never leave the dashboard green.

### 57.2. Keep Sensitive Data Out of Metrics

Backup paths, table IDs, KMS references, and log details require access controls; never put credentials or document payloads in metrics/logs.

---

## 58. When to Choose PITR, Snapshots, or Rebuilds?

| Requirement | Typical Suitable Choice | What to Verify |
| --- | --- | --- |
| Single node disk loss | Replica rebuild/failover | Redundancy and latest state |
| Accidental full-table delete | PITR or historical snapshot | Restore window, RPO, post-target writes |
| Accidental single-document delete | PITR into separate resource + selective merge | Conflicts/invariants |
| Corrupted search index | Reindex from canonical source | Mappings, CDC catch-up, ACLs |
| Lost Redis cache | Rewarm/repopulate | Origin capacity, cache consistency |
| Prolonged source data corruption | Snapshot/PITR to clean point | When corruption started |
| Region loss | Cross-region backup/DR | Independent failure domain, RTO |
| Ransomware | Immutable backup + clean restore | Backup/account/KMS isolation |
| Audit of all changes | Separate event audit log | Completeness, ordering, retention |
| Low replica lag | Replication monitoring/tuning | Does not replace backup/PITR |
| Multi-service rollback | Business recovery/reconciliation | No default cross-service global PITR |

### 58.1. Multiple Approaches May Be Combined

An accidental delete incident might start with PITR to retrieve historical source state, selectively merge records, rebuild search, and reconcile with the payment provider.

---

## 59. Common Misconceptions

### 59.1. "Having an oplog guarantees PITR"

No. The oplog has retention, protocol, and cluster consistency limits; supported backups/snapshots + log archiving are required.

### 59.2. "A three-member replica set means three backups"

No. Valid deletes and corruption replicate to all three.

### 59.3. "CDC is a complete copy of the transaction log"

Not by default. CDC can lack full state, before-images, DDL, and history outside retention.

### 59.4. "Having a 00:00 snapshot lets us restore to 13:45"

Only with valid change history between the snapshot and chosen point, or equivalent managed PITR.

### 59.5. "Last streamed timestamp equals latest restorable timestamp"

Not necessarily. All streams, base consistency, and integrity must be verified.

### 59.6. "Keeping 30 days of Kafka events equals 30-day database PITR"

Not if events lack source state, schemas, transactions, or deletes.

### 59.7. "Just truncate the AOF at the desired timestamp"

No universal guarantee exists across Redis deployments; transactions/TTLs/AOF rewrites and cluster ordering complicate this.

### 59.8. "DynamoDB Streams is the same as DynamoDB PITR"

No. They serve different goals with different retention.

### 59.9. "DynamoDB PITR restores over the active table"

Normally it restores to a **new table**; cutover requires separate steps.

### 59.10. "All Atlas clusters have continuous backup by default"

No. Tier/config and enabled status must be verified.

### 59.11. "Running `mongodump --oplog` via `mongos` is full-cluster PITR"

No. Sharded consistency needs appropriate backup tooling, not manual stitching.

### 59.12. "Cassandra repair can rewind data to yesterday"

No. Repair synchronizes replicas under current state, providing no historical snapshot.

### 59.13. "Lowering `gc_grace_seconds` has nothing to do with restores"

It affects tombstone safety and risks resurrecting old data.

### 59.14. "Search translog is a multi-day PITR timeline"

Not automatically. Translog primarily serves durability/recovery within its lifecycle.

### 59.15. "An index snapshot backs up the canonical source"

If the index is derived, it does not necessarily hold every field/invariant of the source.

### 59.16. "Matching timestamps across two shards form a consistent cut"

Not automatically; commit/transaction coordination is required.

### 59.17. "Restoring snapshot data means every app will run"

Not yet. Schemas, IAM, KMS, endpoints, CDC, indexes, and external services may differ.

### 59.18. "Having all log segment files means the chain is valid"

Checksums, continuity, and transaction compatibility are required—not just file counts.

### 59.19. "Encrypted backups are definitely restorable"

Not if the KMS key is gone or decrypt privileges are missing.

### 59.20. "Low-RPO PITR implies low RTO"

No. Restoring/copying/replaying/verifying can still take hours.

### 59.21. "Restoring the whole cluster before a delete loses no data"

It can drop all valid writes **after the target time**.

### 59.22. "Restoring bookings automatically restores external payments"

No. Payment providers and other services keep their own timelines.

### 59.23. "Old consumer offsets can always be reused after restore"

Not by default; log identities/epochs and snapshots may differ.

### 59.24. "Matching `COUNT(*)` proves a correct restore"

No. Keys, revisions, checksums, and business invariants are required.

### 59.25. "In-place production restore is always fastest"

It can destroy newer data and evidence; isolation and verification are usually safer.

### 59.26. "PITR has no privacy implications"

Historical backups may hold subsequently deleted data; suppression/deletion policies are needed on restore.

### 59.27. "In-cluster backups protect against region loss"

No. Separate failure domains and test restores in backup regions are required.

### 59.28. "A dashboard showing backup success proves DR"

Only restore drills and invariant checks prove RTO/RPO.

### 59.29. "Adding disk automatically extends the log window"

Retention also depends on write rate, rotation/GC policies, service limits, and archived history.

### 59.30. "PITR lets you pick any arbitrary microsecond"

Granularity, supported bounds, and transaction semantics are dictated by the engine/provider.

---

## 60. Practical Exercises

### Exercise 1 — Distinguish Mechanisms

A MongoDB system has three replicas and a daily backup. An operator accidentally drops a collection, and all replicas sync the delete.

**Question:** Why can't replication restore the pre-delete copy?

**Hint:** Replication propagates valid operations; historical snapshots/PITR are needed.

### Exercise 2 — Backup Point

Snapshot at 00:00, incident at 18:00, no log archiving.

**Question:** Can you pick an arbitrary target of 17:59 from the snapshot?

**Hint:** Insufficient history exists between the two points.

### Exercise 3 — Oplog Window

A MongoDB replica set has a 2-hour oplog history window; a node is offline for 5 hours.

**Question:** Is incremental catch-up guaranteed?

**Hint:** No; initial sync/resnapshot per protocol may be needed.

### Exercise 4 — PITR Target

Incident occurred at 13:45, latest restorable is 13:43, requested target is 13:44.

**Question:** Can you request a restore to that target under known bounds?

**Hint:** No; target exceeds latest restorable.

### Exercise 5 — Cross-Shard Cut

Shard A snapshot at 13:00, shard B snapshot at 13:10.

**Question:** Does that prove a cluster snapshot at 13:05?

**Hint:** No; a consistent-cut protocol is required.

### Exercise 6 — Transaction Boundary

A transfer transaction comprises a debit and a credit.

**Question:** Why must logs never be sliced between those two operations?

**Hint:** Atomic commit semantics must be preserved.

### Exercise 7 — DynamoDB

A table has PITR enabled, while an API consumer only reads DynamoDB Streams.

**Question:** Does the stream consumer replace table backups?

**Hint:** No; use PITR restore features for table history.

### Exercise 8 — DynamoDB Restore

You restore a table into a new resource.

**Question:** Which settings beyond records must be checked?

**Hint:** TTL, Streams, IAM/resource policies, autoscaling, alarms, KMS, global tables.

### Exercise 9 — Redis AOF

Redis enables AOF with daily rewrites.

**Question:** Why aren't all commands from 10 days ago guaranteed present?

**Hint:** AOF rewrites/retention do not promise arbitrary history.

### Exercise 10 — Redis as Cache

Redis cache is corrupted while canonical MongoDB stays healthy.

**Question:** Why is rebuilding the cache often preferable to Redis PITR?

**Hint:** Derived caches can regenerate under freshness/authorization contracts.

### Exercise 11 — Cassandra Snapshots

Per-node snapshots were taken at staggered times without cluster coordination.

**Question:** Can you promise global transaction-consistent PITR?

**Hint:** Unsubstantiated.

### Exercise 12 — Tombstones

One replica retains an old record while other replicas purge tombstones before it catches up.

**Question:** What is the risk?

**Hint:** Resurrection in protocols relying on delete marker retention/repair.

### Exercise 13 — OpenSearch

Search index snapshots run every 6 hours with no separate log archive.

**Question:** Is this arbitrary-point PITR?

**Hint:** Not by default; only snapshot restore points exist.

### Exercise 14 — Cosmos DB

An account uses periodic backup while operations assumed continuous backup was active.

**Question:** What must be confirmed before promising a 5-minute RPO?

**Hint:** Backup mode, tier/window, latest restorable time, and account/API support.

### Exercise 15 — CDC Gap

Archived log segments are `[1001,1500]` and `[1701,2000]`.

**Question:** Why can't the restore chain be marked valid through 1900?

**Hint:** Missing changes 1501–1700.

### Exercise 16 — Application Timestamps

An app writes `updatedAt` using local clocks on two services.

**Question:** Can that field serve as a global commit position?

**Hint:** No; clock skew and distributed ordering.

### Exercise 17 — RPO

Latest verified restorable point is 10:54; current time is 11:00.

**Question:** What is the backup lag? Is a 5-minute RPO met?

**Hint:** 6 minutes; not met.

### Exercise 18 — RTO

Base restore 50 minutes, logs 25 minutes, verify 15 minutes, cutover 10 minutes, sequential.

**Question:** Total time? Is a 60-minute RTO met?

**Hint:** 100 minutes; not met.

### Exercise 19 — Cross-Service Recovery

Booking source restores to 13:40; payment provider stays at 14:00.

**Question:** What workflow is required?

**Hint:** Business reconciliation, idempotency, compensating actions.

### Exercise 20 — Restore Epoch

Search index holds revision 200; DB restores to revision 180.

**Question:** Why might consumer version guards drop newer events?

**Hint:** Sink carries an older timeline; needs rebuild/epoch/new namespace.

### Exercise 21 — Encryption

Backup files are intact, yet the KMS key was deleted.

**Question:** Can recovery be declared successful?

**Hint:** No; needs decrypt/key recovery plan.

### Exercise 22 — Selective Restore

One document was accidentally deleted while the system accepted 1 million valid writes afterward.

**Question:** Why consider restoring into a new environment and merging a subset?

**Hint:** Avoids rolling back the entire cluster and losing valid writes.

### Exercise 23 — Privacy Deletion

A user's data was deleted at T1; PITR restores prior to T1.

**Question:** What measure is needed before cutover?

**Hint:** Re-apply deletion/suppression, access reviews, and backup retention policies.

### Exercise 24 — Audit Evidence

A dashboard reports backup `SUCCESS`, yet no restore drill has ever run.

**Question:** What evidence is missing?

**Hint:** Restore integrity, usable backups, RPO/RTO, network/IAM/KMS, and invariant checks.

### Exercise 25 — Capstone Design

A Java system uses a MongoDB sharded cluster, DynamoDB read table, Redis cache, OpenSearch, and a payment provider. An operator accidentally deletes 20,000 bookings at 14:12; valid bookings keep arriving until 14:20.

Design a report covering:

1. Incident timeline and data scope.
2. Sources of truth for bookings/payments.
3. Backup/PITR features enabled per system.
4. Earliest/latest restorable timestamps.
5. RPO/RTO objectives and recovery target.
6. MongoDB sharded consistent backup/restore.
7. Why Redis cache or search is not used as canonical source.
8. DynamoDB table restore and derived view rebuild.
9. Isolating replay side effects.
10. Choosing between full cutover and selective merge.
11. Schema/app version compatibility.
12. Log continuity and checksums.
13. Transaction/business invariants.
14. Reconciling the external payment provider.
15. CDC consumer offset/restore epoch plan.
16. Deletion/TTL/ACL and privacy policies.
17. RTO capacity, KMS, and network paths.
18. Pre-cutover verification.
19. Rollback plan and rollback window.
20. Postmortem, backup monitoring, and restore drills.

**Hint:** A proper plan shows **which data you recover, what evidence proves it is right, and how post-restore business state is handled**—not just restore commands.

---

## 61. PITR and Change Log Checklist

### A. Capability Classification

1. Identify sources of truth.
2. Distinguish replication, snapshots, logs, CDC, and managed PITR.
3. Record engine, version, edition, deployment tier/region.
4. Confirm features were enabled before any incident.
5. Define restore scope: item/table/cluster/account/region.
6. Document timestamp resolution and transaction semantics.

### B. Backup Chain

7. Maintain consistent base snapshots.
8. Maintain contiguous logs/history from base to target.
9. Maintain manifests, source positions, and checksums.
10. Maintain required schema/DDL/index/config metadata.
11. Maintain sufficient retention free of gaps.
12. Store log/backup archives outside the source failure domain.
13. Use immutable storage or controls matching the threat model.
14. Maintain encryption keys and restore IAM.

### C. RPO/RTO

15. Measure earliest/latest restorable points in practice.
16. Alert on backup/archive lag.
17. Define RPO and RTO per incident class.
18. Measure restore bandwidth/capacity.
19. Ensure sufficient disk/temporary storage.
20. Run restore drills on representative datasets.
21. Maintain fallback plans when gaps or key/backup loss occur.

### D. Recovery

22. Pick clean targets per commit/transaction boundaries.
23. Restore into isolated environments whenever possible.
24. Prevent external side effects during replay.
25. Verify key/row coverage and checksums.
26. Verify schema/app compatibility.
27. Verify business invariants and external systems.
28. Rebuild caches/indexes/CDC read models as needed.
29. Reset/rebootstrap consumer positions under the new epoch.
30. Cut over only once permissions, freshness, and correctness pass.

### E. Per-System Specifics

31. MongoDB: check oplog window and backup tooling for replica/sharded clusters.
32. MongoDB Atlas: confirm continuous backup/PITR tier and restorable window.
33. Cassandra: snapshot, commitlog archive/replay, and per-node consistency.
34. DynamoDB: enable PITR, check earliest/latest bounds, restore to new table.
35. Redis: understand RDB/AOF limits and managed backup features.
36. OpenSearch/Elasticsearch: snapshots/index recovery are not arbitrary-time PITR.
37. Cosmos DB: verify backup mode/continuous capability, region/API/restore scope.
38. Never apply one engine's retention/commands to another engine.

### F. Operations and Security

39. Enforce IAM/MFA/JIT and auditing for backup/restore.
40. Govern backup scope/destinations and encryption separately.
41. Maintain runbooks for accidental deletes, corruption, ransomware, and lost regions.
42. Enforce post-restore privacy-deletion/ACL policies.
43. Maintain canary cutovers/rollbacks.
44. Maintain dashboards for latest restorable point, gaps, and drill success.
45. Periodically compare real RPO/RTO against commitments.
46. Assign owners for every backup chain and alert.

### Remediation Selection Table

| Symptom | Appropriate Recovery Source | Warning |
| --- | --- | --- |
| Single replica dies | Replica catch-up/rebuild | Does not replace historical backups |
| Accidental delete after snapshot | PITR if continuous history exists | Target must precede the delete |
| Log archive missing segment | Earlier clean point or alternate chain | Never skip gaps |
| Sharded MongoDB cluster | Cluster-consistent backup/PITR tooling | Never stitch arbitrary dumps |
| Cassandra historical recovery | Supported snapshot + commitlog archive/replay | Do not assume global consistent cut |
| DynamoDB table deleted data | PITR restore to new table if enabled | Check ancillary configs |
| Redis used as cache | Rebuild from canonical source | Do not try guaranteeing arbitrary-time AOF |
| Search index corrupted | Snapshot or reindex from source | Translog is not PITR by default |
| Cosmos DB PITR needed | Continuous backup mode if supported/enabled | Check window/API/region |
| External payment already captured | Reconcile/compensate | DB rewind does not rewind provider |
| Source restored to older revision | New epoch/rebuild projections | Avoid stale consumer offsets |
| RTO too long | Selective restore, parallelism, pre-provisioning | Must measure via drills |
| Encrypted backup undecryptable | Key/permission recovery plan | Backup files alone are insufficient |
| Ransomware deleted backups | Isolated/immutable backups | Requires account/identity separation |
| Privacy delete occurred after target | Reapply suppression/deletions | Never expose restored PII publicly |
| User needs one old document | PITR to isolated resource then safe merge | Avoid rolling back whole DB unnecessarily |

**Conclusion:** **Change logs are an essential component of recovery, yet they do not create PITR on their own.** Trustworthy point-in-time recovery requires a **consistent baseline state**, complete and properly retained change history, a replay protocol preserving transaction/replica semantics, a **defined recovery window**, plus the permissions, keys, and infrastructure capacity to restore. MongoDB provides the oplog and topology-specific backup options; Cassandra requires understanding snapshots/commitlog archiving; DynamoDB and Cosmos DB provide configurable managed PITR; Redis AOF/RDB and search snapshots do not automatically allow selecting arbitrary timestamps. More important than "does the feature exist?" is **"is it enabled, what scope does it recover, up to what point, how long does it take, and has it been proven in a restore drill?"** In distributed NoSQL, also account for **consistent cuts, schemas, privacy deletions, read models, CDC epochs, and external business effects** so recovery is not merely readable, but **business-accurate and safe to return to user traffic**.
